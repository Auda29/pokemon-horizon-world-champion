#!/usr/bin/env python3
"""Deterministically apply l10n/<lang>/ text and graphics overlays onto a staged M5 tree.

Supports:
  - Default incremental mode: applies all translated entries present in l10n/<lang>/*.json.
  - --strict mode: fails if any active extracted key in the staged tree is missing/untranslated.
  - Source-drift protection: fails loudly if a catalog entry's recorded 'en' text no longer
    matches the staged tree (and is not already the applied translation on idempotent re-run).
  - Strict compiled-string validation: rejects raw newlines, unmapped escapes (\\", \\\\),
    unescaped quotes, stray C '$', and misplaced/internal ASM '$' terminators.
  - Graphics overlays: copies l10n/<lang>/graphics/** onto tree/graphics/**.
  - Title screen regeneration for the target language when graphics/horizon_title exists.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
import shutil
import sys
import unicodedata

if __package__:
    from . import l10n_extract
    from .ds_to_gba import l10n_species_m5, title_m8_m5
else:
    import l10n_extract
    from ds_to_gba import l10n_species_m5, title_m8_m5

ROOT = Path(__file__).resolve().parents[1]


class L10nApplyError(ValueError):
    """Raised when an overlay is malformed, references unknown keys, drifts, or fails --strict."""


@dataclass(frozen=True)
class OverlayEntry:
    tr: str
    en: str | None
    catalog: str


def load_overlays(lang_dir: Path) -> dict[str, OverlayEntry]:
    """Load all translated entries from l10n/<lang>/*.json.

    Returns {key: OverlayEntry(tr, en, catalog_filename)}.
    Skips glossary.json and manifest.json. Entries without 'tr' (or 'tr': null) are skipped.
    """
    if not lang_dir.is_dir():
        raise L10nApplyError(f"Missing localization directory: {lang_dir}")

    translations: dict[str, OverlayEntry] = {}
    for path in sorted(lang_dir.glob("*.json")):
        if path.name in ("glossary.json", "manifest.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        entries = data.get("entries", {})
        if not isinstance(entries, dict):
            raise L10nApplyError(f"{path}: 'entries' must be a JSON object")
        for key, value in entries.items():
            if isinstance(value, str):
                tr_text = value
                en_text = None
            elif isinstance(value, dict):
                tr_text = value.get("tr")
                if tr_text is None:
                    continue
                if not isinstance(tr_text, str):
                    raise L10nApplyError(f"{path}: key {key!r} has non-string 'tr'")
                raw_en = value.get("en")
                if raw_en is not None and not isinstance(raw_en, str):
                    raise L10nApplyError(f"{path}: key {key!r} has non-string 'en'")
                en_text = raw_en
            else:
                raise L10nApplyError(f"{path}: key {key!r} must be object or string")
            if key in translations:
                raise L10nApplyError(
                    f"Duplicate translation key {key!r} in {path.name} and {translations[key].catalog}"
                )
            translations[key] = OverlayEntry(tr=tr_text, en=en_text, catalog=path.name)
    return translations


def validate_compiled_string(key: str, value: str, *, kind: str, original_en: str) -> None:
    """Validate that value compiles cleanly in GBA preproc/C/ASM without corruption."""
    if any(ch in value for ch in ("\n", "\r", "\t")):
        raise L10nApplyError(
            f"Key {key!r}: raw newline/control character is forbidden (use \\\\n, \\\\l, or \\\\p escapes)"
        )
    if '"' in value:
        raise L10nApplyError(
            f"Key {key!r}: ASCII double quote '\"' (or '\\\"') is unmapped in charmap.txt (use „ / “ / ”)"
        )

    # Check every backslash escape: GBA charmap.txt only maps \n, \l, \p.
    i = 0
    n = len(value)
    while i < n:
        if value[i] == "\\":
            if i + 1 >= n:
                raise L10nApplyError(f"Key {key!r}: trailing unmapped backslash '\\\\'")
            nxt = value[i + 1]
            if nxt not in ("n", "l", "p"):
                raise L10nApplyError(
                    f"Key {key!r}: unmapped backslash escape '\\{nxt}' (only \\n, \\l, \\p are valid)"
                )
            i += 2
        else:
            i += 1

    # Terminator '$' placement validation
    if kind == "inc_string":
        if original_en.endswith("$") and not value.endswith("$"):
            raise L10nApplyError(f"Key {key!r}: ASM .string translation must end with '$' terminator")
        if "$" in value[:-1]:
            raise L10nApplyError(f"Key {key!r}: internal '$' terminator before end of ASM .string: {value!r}")
    elif kind == "party_trainer_name":
        if "$" in value:
            raise L10nApplyError(f"Key {key!r}: stray '$' in trainer/partner name: {value!r}")
    else:
        # C string macros & JSON mapsec automatically emit 0xFF EOS; forbid stray '$' unless in source.
        if "$" in value and "$" not in original_en:
            raise L10nApplyError(f"Key {key!r}: stray '$' terminator in {kind} string: {value!r}")


def _format_c_string_literal(value: str) -> str:
    """Format a validated GBA C string literal."""
    return f'"{value}"'


def _build_c_token_edits(sp: l10n_extract.ExtractedSpan, tr_text: str) -> list[tuple[int, int, str]]:
    """Build exact per-token replacement edits for a C string macro.

    Replaces ONLY active string literal spans (never touching #if/#elif/#else/#endif
    directives, inactive branches, or interleaved C comments). If a spliced macro like
    BINDING_TURNS is present and its expansion still occurs in tr_text, preserves the
    macro identifier in place; otherwise collapses it cleanly to "".
    """
    tokens = sp.token_spans
    if not tokens:
        return [(sp.span_start, sp.span_end, _format_c_string_literal(tr_text))]

    # Fast path: single literal token
    if len(tokens) == 1:
        _tk, start, end, _val = tokens[0]
        return [(start, end, _format_c_string_literal(tr_text))]

    # If a single spliced macro (e.g. BINDING_TURNS) appears and its expansion is retained in tr_text,
    # preserve the macro identifier in place and split tr_text around it.
    macro_indices = [idx for idx, (tk, _, _, _) in enumerate(tokens) if tk == "macro"]
    if len(macro_indices) == 1:
        m_idx = macro_indices[0]
        macro_val = tokens[m_idx][3]
        if macro_val and macro_val in tr_text:
            prefix, suffix = tr_text.split(macro_val, 1)
            edits: list[tuple[int, int, str]] = []
            # Put prefix in the first literal before m_idx (if any) and suffix in the first literal after m_idx.
            before_lits = [i for i in range(m_idx) if tokens[i][0] == "literal"]
            after_lits = [i for i in range(m_idx + 1, len(tokens)) if tokens[i][0] == "literal"]
            if (not prefix or before_lits) and (not suffix or after_lits):
                for idx, (tk, start, end, _val) in enumerate(tokens):
                    if idx == m_idx:
                        continue  # preserve macro identifier verbatim!
                    if before_lits and idx == before_lits[0]:
                        edits.append((start, end, _format_c_string_literal(prefix)))
                    elif after_lits and idx == after_lits[0]:
                        edits.append((start, end, _format_c_string_literal(suffix)))
                    else:
                        edits.append((start, end, '""'))
                return edits

    # General multi-token path (multi-line strings, interleaved comments, or active #if branches):
    # Put full translated text in the first active token and "" in each subsequent active token.
    edits = []
    for idx, (_tk, start, end, _val) in enumerate(tokens):
        repl = _format_c_string_literal(tr_text) if idx == 0 else '""'
        edits.append((start, end, repl))
    return edits


def _format_inc_string_block(value: str, indent: str, trailing_comments: list[str]) -> str:
    """Format an assembly .string block preserving indentation and any trailing '@' comments."""
    first_comment = trailing_comments[0] if trailing_comments else ""
    out = [f'{indent}.string "{value}"{first_comment}\n']
    for extra in trailing_comments[1:]:
        out.append(f"{indent}{extra.lstrip()}\n")
    return "".join(out)


def _build_inc_line_edits(sp: l10n_extract.ExtractedSpan, tr_text: str) -> list[tuple[int, int, str]]:
    """Build exact per-line edits for an ASM .string block.

    Replaces ONLY the active .string lines so interleaved conditional directives
    (.ifdef/.else/.endif, #if/#else/#endif) and inactive branches are preserved verbatim.
    """
    if not sp.line_spans:
        return [(sp.span_start, sp.span_end, _format_inc_string_block(tr_text, sp.indent, sp.trailing_comments))]
    edits: list[tuple[int, int, str]] = []
    for idx, (start, end, indent, comment) in enumerate(sp.line_spans):
        if idx == 0:
            edits.append((start, end, f'{indent}.string "{tr_text}"{comment}\n'))
        elif comment:
            edits.append((start, end, f"{indent}{comment.lstrip()}\n"))
        else:
            edits.append((start, end, ""))
    return edits


# Base-species fallback keys for multi-form or macro-defined Gen I-IV species.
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


def german_din5007_1_sort_key(name: str) -> str:
    """Return German DIN 5007-1 alphabetical sort key (Ä->A, Ö->O, Ü->U, ß->SS, ASCII alnum)."""
    folded = name.replace("ß", "SS").replace("ẞ", "SS")
    folded = unicodedata.normalize("NFKD", folded)
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return re.sub(r"[^A-Z0-9]", "", folded.upper())


def resolve_national_dex_species_name(
    dex_macro: str,
    translations: dict[str, OverlayEntry],
) -> OverlayEntry | None:
    """Resolve a NATIONAL_DEX_<STEM> macro to its localized speciesName OverlayEntry if present."""
    stem = dex_macro.removeprefix("NATIONAL_DEX_")
    direct_key = f"species:SPECIES_{stem}:speciesName"
    if direct_key in translations:
        return translations[direct_key]
    alias_key = NATIONAL_DEX_SPECIES_KEY_ALIASES.get(stem)
    if alias_key and alias_key in translations:
        return translations[alias_key]
    prefix = f"species:SPECIES_{stem}_"
    for key in sorted(translations):
        if key.startswith(prefix) and key.endswith(":speciesName"):
            return translations[key]
    return None


def _parse_national_dex_ids(tree: Path) -> dict[str, int]:
    """Parse NATIONAL_DEX_* -> integer National Dex number from include/constants/pokedex.h."""
    pokedex_h = tree / "include/constants/pokedex.h"
    if not pokedex_h.is_file():
        return {}
    text = pokedex_h.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"enum\s+NationalDexOrder\s*\{(.*?)\};", text, re.S)
    if not m:
        return {}
    ids: dict[str, int] = {}
    num = 0
    for line in m.group(1).splitlines():
        entry = re.match(r"^\s*(NATIONAL_DEX_[A-Z0-9_]+)\s*(?:=\s*([^,\s]+))?\s*,", line)
        if not entry:
            continue
        macro = entry.group(1)
        if macro == "NATIONAL_DEX_NONE":
            num = 0
            ids[macro] = 0
            continue
        num += 1
        ids[macro] = num
    return ids


def apply_pokedex_alphabetical_order(
    tree: Path,
    translations: dict[str, OverlayEntry],
) -> int:
    """Rewrite active base-species entries in gPokedexOrder_Alphabetical sorted by localized name.

    Uses German DIN 5007-1 collation (Ä->A, Ö->O, Ü->U, ß->SS, punctuation/spaces stripped)
    with National Dex ID as deterministic tie-breaker. Preserves all other order tables
    (Weight, Height), exact macro ID membership, and any preprocessor #if blocks verbatim.
    Returns the number of active entries sorted (0 if file not present or no species translations).
    """
    orders_path = tree / "src/data/pokemon/pokedex_orders.h"
    if not orders_path.is_file():
        return 0
    has_species = any(k.startswith("species:") and k.endswith(":speciesName") for k in translations)
    if not has_species:
        return 0

    source = orders_path.read_text(encoding="utf-8", errors="replace")
    match = re.search(
        r"(const\s+u16\s+gPokedexOrder_Alphabetical\[\]\s*=\s*\{\n)(.*?)(\n\};)",
        source,
        re.S,
    )
    if not match:
        return 0

    body = match.group(2)
    dex_ids = _parse_national_dex_ids(tree)
    entry_re = re.compile(r"^([ \t]*)(NATIONAL_DEX_[A-Z0-9_]+)(,.*)$")

    active_entries: list[tuple[str, str, str, int]] = []
    preserved_blocks: list[str] = []
    pp_depth = 0
    current_block: list[str] = []

    for orig_idx, line in enumerate(body.splitlines()):
        stripped = line.strip()
        if stripped.startswith("#"):
            if re.match(r"^#\s*if(?:def|ndef)?\b", stripped):
                pp_depth += 1
                current_block.append(line)
                continue
            if re.match(r"^#\s*(?:elif|else)\b", stripped):
                current_block.append(line)
                continue
            if re.match(r"^#\s*endif\b", stripped):
                current_block.append(line)
                pp_depth = max(0, pp_depth - 1)
                if pp_depth == 0:
                    preserved_blocks.append("\n".join(current_block))
                    current_block = []
                continue
        if pp_depth > 0:
            current_block.append(line)
            continue
        em = entry_re.match(line)
        if em:
            active_entries.append((em.group(1), em.group(2), em.group(3), orig_idx))
        elif stripped:
            # Preserve any stray non-empty comment lines cleanly at top/bottom.
            preserved_blocks.append(line)

    if current_block:
        preserved_blocks.append("\n".join(current_block))
    if not active_entries:
        return 0

    def _sort_key(item: tuple[str, str, str, int]) -> tuple[str, int, int]:
        _indent, macro, _tail, orig_idx = item
        overlay = resolve_national_dex_species_name(macro, translations)
        label = overlay.tr if overlay is not None else macro.removeprefix("NATIONAL_DEX_").replace("_", " ")
        return (german_din5007_1_sort_key(label), dex_ids.get(macro, 10000 + orig_idx), orig_idx)

    sorted_entries = sorted(active_entries, key=_sort_key)

    out_lines: list[str] = []
    prev_initial = ""
    for indent, macro, tail, _orig_idx in sorted_entries:
        overlay = resolve_national_dex_species_name(macro, translations)
        label = overlay.tr if overlay is not None else macro.removeprefix("NATIONAL_DEX_").replace("_", " ")
        key_str = german_din5007_1_sort_key(label)
        initial = key_str[:1] if key_str else ""
        if prev_initial and initial != prev_initial:
            out_lines.append("")
        prev_initial = initial
        out_lines.append(f"{indent}{macro}{tail}")

    if preserved_blocks:
        out_lines.append("")
        out_lines.extend(preserved_blocks)

    new_body = "\n".join(out_lines)
    new_source = source[:match.start(2)] + new_body + source[match.end(2):]
    orders_path.write_text(new_source, encoding="utf-8")
    return len(sorted_entries)


def apply_graphics_overlays(tree: Path, lang_dir: Path) -> list[str]:
    """Copy any localized assets from l10n/<lang>/graphics/ onto tree/graphics/."""
    gfx_src = lang_dir / "graphics"
    if not gfx_src.is_dir():
        return []
    copied: list[str] = []
    for src in sorted(gfx_src.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(gfx_src)
        dst = tree / "graphics" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        copied.append(rel.as_posix())
    return copied


def _build_span_index(tree: Path, lang: str) -> dict[str, l10n_extract.ExtractedSpan]:
    spans = l10n_extract.extract_all(tree, lang=lang)
    index: dict[str, l10n_extract.ExtractedSpan] = {}
    for sp in spans:
        key = sp.key
        if key in index:
            suffix = 1
            while f"{key}__dup{suffix}" in index:
                suffix += 1
            key = f"{key}__dup{suffix}"
            sp.key = key
        index[key] = sp
    return index


def verify_strict_coverage(
    tree: Path,
    lang: str,
    *,
    l10n_root: Path | None = None,
) -> dict[str, int]:
    """Verify without mutating files that every active extracted key has a non-empty translation."""
    if lang == "en":
        return {"total_extracted_keys": 0, "translated": 0}
    lang_dir = (l10n_root or (ROOT / "l10n")) / lang
    translations = load_overlays(lang_dir)
    index = _build_span_index(tree, lang)

    missing_by_bucket: dict[str, list[str]] = defaultdict(list)
    for key, sp in index.items():
        if not sp.en:
            continue
        entry = translations.get(key)
        if entry is None or not entry.tr:
            missing_by_bucket[sp.bucket].append(key)
    if missing_by_bucket:
        total_missing = sum(len(v) for v in missing_by_bucket.values())
        summary = ", ".join(f"{b}={len(v)}" for b, v in sorted(missing_by_bucket.items()))
        sample = ", ".join(k for vals in missing_by_bucket.values() for k in vals[:3])[:300]
        raise L10nApplyError(
            f"Strict l10n check failed for '{lang}': {total_missing} untranslated key(s) ({summary}); sample: {sample}"
        )
    return {"total_extracted_keys": len(index), "translated": len(translations)}


def apply_localization(
    tree: Path,
    lang: str,
    *,
    l10n_root: Path | None = None,
    strict: bool = False,
) -> dict:
    """Apply l10n/<lang>/ overlays onto a staged M5 tree before compilation (100% idempotent)."""
    if lang == "en":
        return {"lang": "en", "applied": 0, "strict": strict, "buckets": {}, "graphics": []}

    lang_dir = (l10n_root or (ROOT / "l10n")) / lang
    translations = load_overlays(lang_dir)

    # Extract all active spans from the live staged tree using target-language preprocessor defines.
    index = _build_span_index(tree, lang)

    # Verify no unknown/stale keys in overlay.
    unknown = sorted(k for k in translations if k not in index)
    if unknown:
        sample = ", ".join(unknown[:10])
        raise L10nApplyError(
            f"Overlay l10n/{lang}/ contains {len(unknown)} unknown key(s) not present in staged tree: {sample}"
        )

    # Validate compiled representation & check source drift (allowing idempotent re-run).
    for key, overlay in translations.items():
        sp = index[key]
        validate_compiled_string(key, overlay.tr, kind=sp.kind, original_en=overlay.en if overlay.en is not None else sp.en)
        if overlay.en is not None:
            if sp.en != overlay.en and sp.en != overlay.tr:
                raise L10nApplyError(
                    f"Source drift for key {key!r} ({overlay.catalog}): "
                    f"catalog expects {overlay.en!r}, staged tree has {sp.en!r}"
                )

    # Strict mode: fail if any active extracted key is missing or empty.
    if strict:
        missing_by_bucket: dict[str, list[str]] = defaultdict(list)
        for key, sp in index.items():
            if not sp.en:
                continue
            overlay = translations.get(key)
            if overlay is None or not overlay.tr:
                missing_by_bucket[sp.bucket].append(key)
        if missing_by_bucket:
            total_missing = sum(len(v) for v in missing_by_bucket.values())
            summary = ", ".join(f"{b}={len(v)}" for b, v in sorted(missing_by_bucket.items()))
            sample = ", ".join(k for vals in missing_by_bucket.values() for k in vals[:3])[:300]
            raise L10nApplyError(
                f"Strict l10n check failed for '{lang}': {total_missing} untranslated key(s) ({summary}); sample: {sample}"
            )

    # Group replacements by file and kind.
    text_edits: dict[str, list[tuple[int, int, str]]] = defaultdict(list)
    mapsec_edits: dict[str, dict[int, str]] = defaultdict(dict)
    applied_by_bucket: dict[str, int] = defaultdict(int)

    for key, overlay in translations.items():
        sp = index[key]
        tr_text = overlay.tr
        applied_by_bucket[sp.bucket] += 1
        if sp.kind == "json_mapsec":
            mapsec_edits[sp.file][sp.index] = tr_text
        elif sp.kind == "party_trainer_name":
            text_edits[sp.file].append((sp.span_start, sp.span_end, tr_text))
        elif sp.kind == "inc_string":
            text_edits[sp.file].extend(_build_inc_line_edits(sp, tr_text))
        else:
            # C string macro literal (c_symbol, c_field, c_enum, c_inline)
            text_edits[sp.file].extend(_build_c_token_edits(sp, tr_text))

    # Apply byte-offset edits back-to-front per file so spans never shift.
    for relpath, edits in sorted(text_edits.items()):
        path = tree / relpath
        source = path.read_text(encoding="utf-8", errors="replace")
        ordered = sorted(edits, key=lambda item: item[0], reverse=True)
        prev_start = len(source) + 1
        for start, end, repl in ordered:
            if start < 0 or end > len(source) or start > end or end > prev_start:
                raise L10nApplyError(f"Overlapping or invalid span in {relpath}: ({start}, {end})")
            source = source[:start] + repl + source[end:]
            prev_start = start
        path.write_text(source, encoding="utf-8")

    # Apply JSON mapsec edits cleanly.
    for relpath, updates in sorted(mapsec_edits.items()):
        path = tree / relpath
        data = json.loads(path.read_text(encoding="utf-8"))
        sections = data["map_sections"]
        for idx, new_name in updates.items():
            sections[idx]["name"] = new_name
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Regenerate gPokedexOrder_Alphabetical sorted by localized species names.
    pokedex_alpha_count = apply_pokedex_alphabetical_order(tree, translations)

    # Regenerate ROM-only alternate-language species lookup table for EvolutionRenameMon.
    alt_species_names = None
    species_catalog = (l10n_root or (ROOT / "l10n")) / "de" / "species.json"
    if (tree / "include/constants/pokedex.h").is_file() and (tree / "charmap.txt").is_file() and species_catalog.is_file():
        alt_species_names = l10n_species_m5.install(tree, lang=lang, l10n_root=l10n_root)

    # Apply localized PNG overlays (if any exist in l10n/<lang>/graphics/).
    graphics_applied = apply_graphics_overlays(tree, lang_dir)

    # Ensure localized title art matches the target language if M5 title art is present.
    title_counts = None
    if (tree / "graphics/horizon_title").is_dir():
        title_counts = title_m8_m5.install(tree, lang=lang)

    receipt = {
        "lang": lang,
        "strict": strict,
        "total_extracted_keys": len(index),
        "applied": sum(applied_by_bucket.values()),
        "buckets": dict(sorted(applied_by_bucket.items())),
        "graphics": graphics_applied,
        "title": title_counts,
        "pokedex_alphabetical_sorted": pokedex_alpha_count,
        "alt_species_names": alt_species_names,
    }
    (tree / "l10n-apply-receipt.json").write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return receipt


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="Staged M5 build tree")
    parser.add_argument("--lang", required=True, help="Target language code (e.g. de)")
    parser.add_argument("--l10n-root", type=Path, default=ROOT / "l10n", help="Root l10n directory")
    parser.add_argument("--strict", action="store_true", help="Fail if any active extracted key is untranslated")
    args = parser.parse_args(argv)

    try:
        receipt = apply_localization(args.tree, args.lang, l10n_root=args.l10n_root, strict=args.strict)
    except (L10nApplyError, OSError, ValueError) as exc:
        print(f"l10n_apply: {exc}", file=sys.stderr)
        return 1
    print(
        f"Applied {receipt['applied']:,}/{receipt['total_extracted_keys']:,} '{receipt['lang']}' "
        f"translations ({len(receipt['graphics'])} graphics overlays)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
