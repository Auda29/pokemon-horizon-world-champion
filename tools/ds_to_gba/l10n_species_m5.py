"""Generate ROM-only alternate-language default species names for EvolutionRenameMon."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]

NATIONAL_DEX_SPECIES_KEY_ALIASES: dict[str, str] = {
    "UNOWN": "species:UNOWN_MISC_INFO:speciesName",
    "CASTFORM": "species:SPECIES_CASTFORM_NORMAL:speciesName",
    "DEOXYS": "species:SPECIES_DEOXYS_NORMAL:speciesName",
    "BURMY": "species:SPECIES_BURMY_PLANT:speciesName",
    "WORMADAM": "species:SPECIES_WORMADAM_PLANT:speciesName",
    "MOTHIM": "species:MOTHIM_SPECIES_INFO:speciesName",
    "CHERRIM": "species:SPECIES_CHERRIM_OVERCAST:speciesName",
    "SHELLOS": "species:SPECIES_SHELLOS_WEST:speciesName",
    "GASTRODON": "species:SPECIES_GASTRODON_WEST:speciesName",
    "GIRATINA": "species:SPECIES_GIRATINA_ALTERED:speciesName",
    "SHAYMIN": "species:SPECIES_SHAYMIN_LAND:speciesName",
    "ARCEUS": "species:ARCEUS_SPECIES_INFO:speciesName",
}


def _load_charmap(charmap_path: Path) -> dict[str, int]:
    text = charmap_path.read_text(encoding="utf-8")
    mapping: dict[str, int] = {}
    for raw_char, raw_hex in re.findall(
        r"^('(?:[^'\\]|\\.)')\s*=\s*([0-9A-Fa-f]{2})\s*(?:@.*)?$", text, re.M
    ):
        if raw_char in (r"'\n'", r"'\l'", r"'\p'"):
            continue
        mapping[ast.literal_eval(raw_char)] = int(raw_hex, 16)
    return mapping


def _encode_gba_string(text: str, charmap: dict[str, int]) -> list[int]:
    out: list[int] = []
    for ch in text:
        if ch not in charmap:
            raise ValueError(f"Unmapped character {ch!r} in species name {text!r}")
        out.append(charmap[ch])
    out.append(0xFF)
    return out


def _parse_gen14_national_dex(pokedex_h: Path) -> list[tuple[int, str]]:
    text = pokedex_h.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"enum\s+NationalDexOrder\s*\{(.*?)\};", text, re.S)
    if not match:
        raise ValueError(f"Missing NationalDexOrder enum in {pokedex_h}")
    entries: list[tuple[int, str]] = []
    num = 0
    for line in match.group(1).splitlines():
        m = re.match(r"^\s*(NATIONAL_DEX_[A-Z0-9_]+)\s*(?:=\s*[^,\s]+)?\s*,", line)
        if not m:
            continue
        macro = m.group(1)
        if macro == "NATIONAL_DEX_NONE":
            num = 0
            continue
        num += 1
        entries.append((num, macro))
        if macro == "NATIONAL_DEX_ARCEUS":
            break
    if not entries:
        raise ValueError(f"No National Dex entries found in {pokedex_h}")
    return entries


def _resolve_species_pair(dex_macro: str, species_entries: dict[str, dict]) -> tuple[str, str] | None:
    stem = dex_macro.removeprefix("NATIONAL_DEX_")
    key = f"species:SPECIES_{stem}:speciesName"
    entry = species_entries.get(key)
    if entry is None:
        alias = NATIONAL_DEX_SPECIES_KEY_ALIASES.get(stem)
        if alias:
            entry = species_entries.get(alias)
    if entry is None:
        prefix = f"species:SPECIES_{stem}_"
        for k in sorted(species_entries):
            if k.startswith(prefix) and k.endswith(":speciesName"):
                entry = species_entries[k]
                break
    if not isinstance(entry, dict):
        return None
    en_name = entry.get("en")
    de_name = entry.get("tr")
    if not isinstance(en_name, str) or not isinstance(de_name, str):
        return None
    return en_name, de_name


def install(tree: Path, *, lang: str = "en", l10n_root: Path | None = None) -> dict:
    """Emit include/horizon_alt_species_names.h with ROM-only alternate-language names.

    EN builds receive German default species names; DE builds receive English default
    species names. Species whose EN and DE names are identical are omitted (NULL)
    because GetSpeciesName(oldSpecies) already matches them.
    """
    species_path = (l10n_root or (ROOT / "l10n")) / "de" / "species.json"
    species_entries: dict[str, dict] = {}
    if species_path.is_file():
        species_entries = json.loads(species_path.read_text(encoding="utf-8")).get("entries", {})

    pokedex_h = tree / "include/constants/pokedex.h"
    charmap_txt = tree / "charmap.txt"
    alt_lang = "de" if lang == "en" else "en"

    dex_entries = _parse_gen14_national_dex(pokedex_h) if pokedex_h.is_file() else []
    charmap = _load_charmap(charmap_txt) if charmap_txt.is_file() else {}
    max_macro = dex_entries[-1][1] if dex_entries else "NATIONAL_DEX_ARCEUS"

    name_defs: list[str] = []
    table_rows: list[str] = []
    rom_bytes = 0
    for dex_num, dex_macro in dex_entries:
        pair = _resolve_species_pair(dex_macro, species_entries)
        if pair is None:
            continue
        en_name, de_name = pair
        primary, alt = (en_name, de_name) if lang == "en" else (de_name, en_name)
        if alt == primary:
            continue
        encoded = _encode_gba_string(alt, charmap)
        rom_bytes += len(encoded)
        sym = f"sHorizonAltSpeciesName_{dex_num:03d}"
        hex_bytes = ", ".join(f"0x{b:02X}" for b in encoded)
        name_defs.append(f"static const u8 {sym}[] = {{{hex_bytes}}};")
        table_rows.append(f"    [{dex_macro}] = {sym},")

    lines = [
        "#ifndef GUARD_HORIZON_ALT_SPECIES_NAMES_H",
        "#define GUARD_HORIZON_ALT_SPECIES_NAMES_H",
        "",
        '#include "global.h"',
        '#include "constants/pokedex.h"',
        "",
        f"// Auto-generated ROM-only alternate-language species names for EvolutionRenameMon.",
        f"// Build lang={lang}, alt_lang={alt_lang}, entries={len(table_rows)}/{len(dex_entries)}, "
        f"string_bytes={rom_bytes} (0 B IWRAM, 0 B EWRAM).",
        *name_defs,
        "",
        f"static const u8 *const sHorizonAltSpeciesNames[{max_macro} + 1] = {{",
        *table_rows,
        "};",
        "",
        "static inline const u8 *HorizonM5_GetAltSpeciesName(u16 dexNum)",
        "{",
        f"    if (dexNum == NATIONAL_DEX_NONE || dexNum > {max_macro})",
        "        return NULL;",
        "    return sHorizonAltSpeciesNames[dexNum];",
        "}",
        "",
        "#endif // GUARD_HORIZON_ALT_SPECIES_NAMES_H",
        "",
    ]
    out_path = tree / "include/horizon_alt_species_names.h"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")
    return {
        "lang": lang,
        "alt_lang": alt_lang,
        "entries": len(table_rows),
        "total_species": len(dex_entries),
        "string_bytes": rom_bytes,
    }
