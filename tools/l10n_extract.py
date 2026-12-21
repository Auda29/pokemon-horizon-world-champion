#!/usr/bin/env python3
"""Deterministically extract all translatable catalogs from a prepared M5 GBA build tree.

Organizes every active player-facing text surface across 4 buckets (19 catalogs):
  Bucket 1 (Database):
    species, moves, abilities, items, types_natures, trainer_classes,
    mapsec, berries_decor, hoenn_trainers
  Bucket 2 (Engine & Horizon C UI):
    ui_engine, battle_messages, text_tables, ui_horizon
  Bucket 3 (Horizon Campaign & M14 Donor Parity):
    campaign_inc, campaign_py, m14_parity
  Bucket 4 (Vanilla Hoenn Maps, Text & Scripts):
    hoenn_maps, hoenn_text, hoenn_scripts
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]

BUCKETS: tuple[tuple[str, str], ...] = (
    # Bucket 1 — Core Pokémon Database
    ("species", "bucket1"),
    ("moves", "bucket1"),
    ("abilities", "bucket1"),
    ("items", "bucket1"),
    ("types_natures", "bucket1"),
    ("trainer_classes", "bucket1"),
    ("mapsec", "bucket1"),
    ("berries_decor", "bucket1"),
    ("hoenn_trainers", "bucket1"),
    # Bucket 2 — Core Engine UI & Horizon C UI
    ("ui_engine", "bucket2"),
    ("battle_messages", "bucket2"),
    ("text_tables", "bucket2"),
    ("ui_horizon", "bucket2"),
    # Bucket 3 — Horizon Campaign, Living-World & M14 Parity
    ("campaign_inc", "bucket3"),
    ("campaign_py", "bucket3"),
    ("m14_parity", "bucket3"),
    # Bucket 4 — Vanilla Hoenn Map Scripts & Events
    ("hoenn_maps", "bucket4"),
    ("hoenn_text", "bucket4"),
    ("hoenn_scripts", "bucket4"),
)

# C files skipped from ui_engine (debug/visualizer/FRLG-unused or handled by another bucket).
EXCLUDED_ENGINE_C_FILES = frozenset({
    "src/battle_message.c",
    "src/berry.c",
    "src/debug.c",
    "src/battle_debug.c",
    "src/pokemon_sprite_visualizer.c",
    "src/credits_frlg.c",
    "src/text_input_strings.c",
})

# Static .inc scripts copied directly from tools/ds_to_gba/*.inc into data/scripts/.
STATIC_CAMPAIGN_INC_FILES = frozenset({
    "data/scripts/horizon_opening_m8.inc",
    "data/scripts/horizon_world_championship.inc",
    "data/scripts/horizon_johto_alpha.inc",
    "data/scripts/horizon_m3.inc",
    "data/scripts/horizon_legendary_m5.inc",
    "data/scripts/horizon_legendaries.inc",
    "data/scripts/horizon_interiors_m166.inc",
    "data/scripts/horizon_services_m163.inc",
    "data/scripts/horizon_sinnoh_m94_quests.inc",
})

# Preprocessor guards in gen_1..4_families.h that are disabled by 00_horizon_config.patch.
DISABLED_SPECIES_GUARDS = (
    "P_MEGA_EVOLUTIONS",
    "P_PRIMAL_REVERSIONS",
    "P_ALOLAN_FORMS",
    "P_GALARIAN_FORMS",
    "P_HISUIAN_FORMS",
    "P_PALDEAN_FORMS",
    "P_GIGANTAMAX_FORMS",
    "P_COSPLAY_PIKACHU",
    "P_CAP_PIKACHU",
    "P_PARTNER_PIKACHU",
    "P_PIKACHU_EXTRA_FORMS",
    "P_GEN_5_POKEMON",
    "P_GEN_6_POKEMON",
    "P_GEN_7_POKEMON",
    "P_GEN_8_POKEMON",
    "P_GEN_9_POKEMON",
)

# Horizon-owned C symbols/functions inside patched engine source files -> ui_horizon bucket.
HORIZON_C_FILES_SYMBOLS: dict[str, tuple[str, ...]] = {
    "src/main_menu.c": (
        "gHorizonM3Text_",
        "sHorizonText_",
        "sHorizonStart",
        "Task_HorizonChooseStartRegion",
        "NewGameBirchSpeech_",
    ),
    "src/option_menu.c": (
        "DrawCareerOptions",
        "SwitchOptionsPage",
        "DrawHeaderText",
    ),
    "src/trainer_card.c": (
        "PrintHorizonCareerSummary",
    ),
    "src/region_map.c": (
        "DrawM5RegionalStatus",
        "DrawHorizonRegion",
        "sHorizonRegion",
        "sM5Region",
    ),
    "src/start_menu.c": (
        "sStartMenuItems",
    ),
    "src/hall_of_fame.c": (
        "Task_Hof_DisplayMon",
        "Task_Hof_WaitToDisplayMon",
        "Task_Hof_SetMonDisplay",
        "DisplayChampionText",
        "HorizonM5_IsWorldHallOfFame",
    ),
    "src/pokemon_storage_system.c": (
        "Horizon",
    ),
}

# Known string macros spliced into C string literals (e.g. moves_info.h).
KNOWN_C_STRING_MACROS = {
    "BINDING_TURNS": "2 to 5",
}

STRING_MACROS = frozenset({"_", "COMPOUND_STRING", "ITEM_NAME", "ITEM_PLURAL_NAME", "COMPOUND_STRING_SIZE_LIMIT"})


@dataclass
class ExtractedSpan:
    key: str
    bucket: str
    file: str
    kind: str
    container: str
    en: str
    span_start: int = -1
    span_end: int = -1
    symbol: str = ""
    field: str = ""
    macro: str = ""
    indent: str = ""
    index: int = 0

    def to_catalog_entry(self) -> dict:
        out: dict = {
            "file": self.file,
            "kind": self.kind,
            "container": self.container,
            "en": self.en,
        }
        if self.symbol:
            out["symbol"] = self.symbol
        if self.field:
            out["field"] = self.field
        return out


def _short_hash(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def _scan_c_string_macros(
    text: str,
    *,
    skip_disabled_species: bool = False,
) -> list[dict]:
    """Token-aware scanner finding all _(...), COMPOUND_STRING(...), ITEM_NAME(...), etc.

    Tracks enclosing C function/variable symbol, struct entry [ENUM_ID], and .field name,
    plus exact character offsets (span_start, span_end) of the inner string literal region.
    """
    results: list[dict] = []
    n = len(text)
    i = 0
    brace_depth = 0
    paren_depth = 0
    current_decl = ""
    current_enum = ""
    current_enum_depth = -1
    current_field = ""
    pending_ident = ""
    # Track preprocessor branches disabled in an active M5 English source tree.
    pp_state_stack: list[str] = []  # "active", "inactive", "neutral"
    disabled_count = 0

    def _eval_pp_if(directive: str) -> str:
        # Language-specific branches handled natively in C (skip DE-only branch during EN extraction)
        if re.search(r"#\s*ifdef\s+HORIZON_LANG_DE\b", directive) or re.search(r"defined\s*\(\s*HORIZON_LANG_DE\s*\)", directive):
            return "inactive"
        if re.search(r"#\s*ifndef\s+HORIZON_LANG_DE\b", directive):
            return "active"
        # M5 is active in M5 builds; skip the non-M5 legacy #else branch
        if re.search(r"#\s*ifdef\s+HORIZON_M5_WORLD\b", directive):
            return "active"
        if re.search(r"#\s*ifndef\s+HORIZON_M5_WORLD\b", directive):
            return "inactive"
        if skip_disabled_species and any(re.search(rf"\b{guard}\b", directive) for guard in DISABLED_SPECIES_GUARDS):
            return "inactive"
        return "neutral"

    while i < n:
        ch = text[i]

        # Preprocessor directives at start of line (skipping leading whitespace)
        if ch == "#" and (i == 0 or text[i - 1] == "\n" or text[text.rfind("\n", 0, i) + 1:i].strip() == ""):
            line_end = text.find("\n", i)
            if line_end == -1:
                line_end = n
            directive = text[i:line_end].strip()
            if directive.startswith("#if"):
                state = _eval_pp_if(directive)
                pp_state_stack.append(state)
                if state == "inactive":
                    disabled_count += 1
            elif directive.startswith("#elif"):
                if pp_state_stack:
                    prev = pp_state_stack[-1]
                    if prev == "inactive":
                        disabled_count -= 1
                    state = "inactive" if prev == "active" else _eval_pp_if(directive)
                    pp_state_stack[-1] = state
                    if state == "inactive":
                        disabled_count += 1
            elif directive.startswith("#else"):
                if pp_state_stack:
                    prev = pp_state_stack[-1]
                    if prev == "inactive":
                        disabled_count -= 1
                        pp_state_stack[-1] = "active"
                    elif prev == "active":
                        pp_state_stack[-1] = "inactive"
                        disabled_count += 1
            elif directive.startswith("#endif"):
                if pp_state_stack:
                    if pp_state_stack.pop() == "inactive":
                        disabled_count -= 1
            i = line_end + 1
            continue

        # Line comment
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            nl = text.find("\n", i + 2)
            i = n if nl == -1 else nl + 1
            continue

        # Block comment
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue

        # Raw string literal outside known macros (skip cleanly)
        if ch == '"':
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                elif text[i] == '"':
                    i += 1
                    break
                else:
                    i += 1
            continue

        # Char literal
        if ch == "'":
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                elif text[i] == "'":
                    i += 1
                    break
                else:
                    i += 1
            continue

        if ch == "(":
            paren_depth += 1
            i += 1
            continue

        if ch == ")":
            paren_depth = max(0, paren_depth - 1)
            i += 1
            continue

        if ch == "{":
            brace_depth += 1
            if brace_depth == 1 and pending_ident:
                current_decl = pending_ident
            i += 1
            continue

        if ch == "}":
            if brace_depth <= current_enum_depth:
                current_enum = ""
                current_enum_depth = -1
            brace_depth = max(0, brace_depth - 1)
            if brace_depth == 0:
                current_decl = ""
                current_field = ""
            i += 1
            continue

        if ch == ";" or ch == ",":
            current_field = ""
            if current_enum and brace_depth < current_enum_depth:
                current_enum = ""
                current_enum_depth = -1
            if ch == ";" and brace_depth == 0:
                current_decl = ""
                pending_ident = ""
            i += 1
            continue

        # Designated array entry: [ENUM_ID] =
        if ch == "[":
            close = text.find("]", i + 1)
            if close != -1:
                inner = text[i + 1:close].strip()
                if re.fullmatch(r"[A-Z][A-Z0-9_]*", inner):
                    after = text[close + 1:close + 16].lstrip()
                    if after.startswith("="):
                        current_enum = inner
                        current_enum_depth = brace_depth + 1
                        current_field = ""
            i += 1
            continue

        # Designated struct field: .field =
        if ch == "." and i + 1 < n and (text[i + 1].isalpha() or text[i + 1] == "_"):
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            after = text[j:j + 16].lstrip()
            if after.startswith("="):
                current_field = text[i + 1:j]
            i = j
            continue

        # Identifier (possible string macro or declaration/function name)
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            ident = text[i:j]

            # Check if this identifier is a GBA string macro call
            k = j
            while k < n and text[k] in " \t\r\n":
                k += 1
            if ident in STRING_MACROS and k < n and text[k] == "(":
                # Parse arguments inside (...)
                arg_start = k + 1
                pos = arg_start
                parts: list[str] = []
                span_start = -1
                span_end = -1
                valid_literal = True
                while pos < n:
                    while pos < n and text[pos] in " \t\r\n":
                        pos += 1
                    if pos >= n:
                        valid_literal = False
                        break
                    # Skip comments inside macro invocation
                    if text[pos] == "/" and pos + 1 < n and text[pos + 1] == "/":
                        nl = text.find("\n", pos + 2)
                        pos = n if nl == -1 else nl + 1
                        continue
                    if text[pos] == "/" and pos + 1 < n and text[pos + 1] == "*":
                        end = text.find("*/", pos + 2)
                        pos = n if end == -1 else end + 2
                        continue
                    if text[pos] == '"':
                        if span_start == -1:
                            span_start = pos
                        pos += 1
                        lit_start = pos
                        while pos < n:
                            if text[pos] == "\\":
                                pos += 2
                            elif text[pos] == '"':
                                parts.append(text[lit_start:pos])
                                pos += 1
                                span_end = pos
                                break
                            else:
                                pos += 1
                        continue
                    if text[pos] == ")" or (ident == "COMPOUND_STRING_SIZE_LIMIT" and text[pos] == ","):
                        # Consume closing paren for COMPOUND_STRING_SIZE_LIMIT too
                        if text[pos] == ",":
                            close_p = text.find(")", pos + 1)
                            pos = n if close_p == -1 else close_p + 1
                        else:
                            pos += 1
                        break
                    # Check known spliced string macros like BINDING_TURNS
                    if text[pos].isalpha() or text[pos] == "_":
                        m_end = pos + 1
                        while m_end < n and (text[m_end].isalnum() or text[m_end] == "_"):
                            m_end += 1
                        macro_tok = text[pos:m_end]
                        if macro_tok in KNOWN_C_STRING_MACROS:
                            if span_start == -1:
                                span_start = pos
                            parts.append(KNOWN_C_STRING_MACROS[macro_tok])
                            pos = m_end
                            span_end = pos
                            continue
                    valid_literal = False
                    break

                if valid_literal and span_start != -1 and span_end != -1 and disabled_count == 0:
                    # Determine direct symbol name if this is `const u8 sym[] = _(...)`
                    direct_sym = ""
                    if brace_depth == 0:
                        direct_sym = pending_ident
                    elif current_field == "" and pending_ident and text[max(0, i - 40):i].rstrip().endswith("="):
                        direct_sym = pending_ident
                    results.append({
                        "macro": ident,
                        "en": "".join(parts),
                        "span_start": span_start,
                        "span_end": span_end,
                        "decl": current_decl,
                        "direct_sym": direct_sym,
                        "enum": current_enum,
                        "field": current_field,
                        "brace_depth": brace_depth,
                    })
                i = pos
                continue

            # Track top-level symbol / function names (ignore parameter names inside (...))
            if ident not in ("const", "static", "extern", "struct", "enum", "union",
                             "u8", "u16", "u32", "s8", "s16", "s32", "bool8", "void",
                             "ALIGNED", "EWRAM_DATA", "IWRAM_DATA", "INCBIN_U8", "return",
                             "if", "else", "for", "while", "switch", "case", "break"):
                if brace_depth == 0 and paren_depth == 0:
                    pending_ident = ident
                elif k < n and text[k] == "[":
                    # Local `static const u8 sFoo[] = _("...")` inside a function
                    close_b = text.find("]", k + 1)
                    if close_b != -1 and text[close_b + 1:close_b + 12].lstrip().startswith("="):
                        pending_ident = ident
            i = j
            continue

        i += 1

    return results


def _parse_enum_ids_before_sentinel(header_path: Path, sentinel: str, prefix: str) -> set[str]:
    """Parse active Gen I-IV enum identifiers appearing before a sentinel (e.g. MOVES_COUNT_GEN4)."""
    if not header_path.is_file():
        return set()
    text = header_path.read_text(encoding="utf-8")
    idx = text.find(sentinel)
    if idx != -1:
        text = text[:idx]
    return set(re.findall(rf"\b({prefix}[A-Z0-9_]+)\b", text))


def _scan_inc_file(tree: Path, relpath: str, bucket: str, container: str = "dialogue") -> list[ExtractedSpan]:
    """Extract all labeled .string blocks from a GBA assembly .inc file with exact offsets."""
    path = tree / relpath
    text = path.read_text(encoding="utf-8", errors="replace")
    spans: list[ExtractedSpan] = []

    label_re = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)::?(?:\s*@.*)?$")
    str_re = re.compile(r'^([ \t]+)\.string\s+"((?:[^"\\]|\\.)*)"(?:\s*@.*)?$')

    lines = text.splitlines(keepends=True)
    offsets: list[int] = []
    pos = 0
    for ln in lines:
        offsets.append(pos)
        pos += len(ln)

    current_label = ""
    label_counts: dict[str, int] = {}
    idx = 0
    total = len(lines)

    while idx < total:
        raw = lines[idx].rstrip("\r\n")
        lm = label_re.match(raw)
        if lm:
            current_label = lm.group(1)
            idx += 1
            continue
        sm = str_re.match(raw)
        if sm and current_label:
            indent = sm.group(1)
            block_start = offsets[idx]
            parts = [sm.group(2)]
            block_end = offsets[idx] + len(lines[idx])
            idx += 1
            while not parts[-1].endswith("$") and idx < total:
                next_raw = lines[idx].rstrip("\r\n")
                nsm = str_re.match(next_raw)
                if not nsm:
                    break
                parts.append(nsm.group(2))
                block_end = offsets[idx] + len(lines[idx])
                idx += 1
            en_val = "".join(parts)
            count = label_counts.get(current_label, 0)
            label_counts[current_label] = count + 1
            suffix = f"#{count}" if count else ""
            key = f"inc:{relpath}:{current_label}{suffix}"
            spans.append(ExtractedSpan(
                key=key,
                bucket=bucket,
                file=relpath,
                kind="inc_string",
                container=container,
                en=en_val,
                span_start=block_start,
                span_end=block_end,
                symbol=current_label,
                indent=indent,
                index=count,
            ))
            continue
        idx += 1

    return spans


def _classify_horizon_container(relpath: str, symbol: str, en_text: str) -> str:
    """Assign exact UI container budget for Horizon C UI strings."""
    if relpath == "src/option_menu.c":
        if en_text in ("DIFFICULTY", "EXP. SHARE", "FOLLOWER", "DONE", "CAREER"):
            return "career_label"
        if en_text in ("ON", "OFF", "LOCKED", "NORMAL", "STORY", "HARD", "EXPERT"):
            return "career_value"
        if en_text.startswith("SELECT:"):
            return "career_header"
        if en_text.startswith("T ") or "LEFT/RIGHT:" in en_text or "." in en_text:
            return "career_hint"
    if relpath == "src/horizon/horizon_gba_m5.c":
        if en_text in ("NORMAL", "STORY", "HARD", "EXPERT"):
            return "career_value"
        if len(en_text) <= 31 and "\n" not in en_text and r"\n" not in en_text:
            return "world_map_line"
    if relpath == "src/region_map.c":
        if en_text in ("JOHTO MAP", "KANTO MAP", "HOENN MAP", "SINNOH MAP", "JOHTO", "KANTO", "HOENN", "SINNOH"):
            return "regional_banner"
    if relpath == "src/main_menu.c":
        if en_text.endswith((r"\p", r"\n")) or len(en_text) > 20:
            return "dialogue"
    if relpath == "src/trainer_card.c":
        if len(en_text) <= 31:
            return "career_line"
    return "dialogue"


def _is_horizon_c_hit(relpath: str, hit: dict) -> bool:
    """Return True if a C string hit inside a patched engine file belongs to ui_horizon."""
    prefixes = HORIZON_C_FILES_SYMBOLS.get(relpath)
    if not prefixes:
        return False
    decl = hit["decl"]
    sym = hit["direct_sym"]
    en = hit["en"]
    if relpath == "src/start_menu.c":
        return en == "WORLD MAP"
    if relpath == "src/hall_of_fame.c":
        return "WORLD CHAMPION" in en
    if relpath == "src/option_menu.c":
        return decl in ("DrawCareerOptions", "SwitchOptionsPage", "DrawHeaderText")
    if relpath == "src/trainer_card.c":
        return decl == "PrintHorizonCareerSummary"
    if relpath == "src/region_map.c":
        return "M5" in decl or "Horizon" in decl or en in ("JOHTO MAP", "KANTO MAP", "SINNOH MAP", "FLY", "L/R REGION  B BACK", "{SELECT_BUTTON} WORLD MAP")
    if relpath == "src/pokemon_storage_system.c":
        return "Horizon" in decl or "Horizon" in sym or "starter" in en.lower() or "champion" in en.lower()
    return any(sym.startswith(p) or decl.startswith(p) for p in prefixes)


def _extract_c_file_generic(
    tree: Path,
    relpath: str,
    bucket: str,
    *,
    default_container: str = "dialogue",
    split_horizon: bool = False,
    skip_enums: set[str] | None = None,
    only_enums: set[str] | None = None,
    only_fields: set[str] | None = None,
    field_containers: dict[str, str] | None = None,
    key_prefix: str | None = None,
    skip_disabled_species: bool = False,
) -> list[ExtractedSpan]:
    """Extract C string macro occurrences from a single C or header file."""
    path = tree / relpath
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    hits = _scan_c_string_macros(text, skip_disabled_species=skip_disabled_species)

    spans: list[ExtractedSpan] = []
    seen_keys: dict[str, int] = {}

    for hit in hits:
        enum_id = hit["enum"]
        field = hit["field"]
        direct_sym = hit["direct_sym"]
        decl = hit["decl"]
        en = hit["en"]

        if only_enums is not None:
            if enum_id and enum_id not in only_enums:
                continue
        if skip_enums is not None and enum_id in skip_enums:
            continue
        if only_fields is not None and field and field not in only_fields:
            continue

        target_bucket = bucket
        if split_horizon and _is_horizon_c_hit(relpath, hit):
            target_bucket = "ui_horizon"

        if field_containers and field in field_containers:
            container = field_containers[field]
        elif target_bucket == "ui_horizon":
            container = _classify_horizon_container(relpath, direct_sym or decl, en)
        else:
            container = default_container

        if key_prefix and enum_id and field:
            base_key = f"{key_prefix}:{enum_id}:{field}"
            kind = "c_field"
            symbol = enum_id
        elif key_prefix and enum_id:
            base_key = f"{key_prefix}:{enum_id}"
            kind = "c_enum"
            symbol = enum_id
        elif direct_sym and hit["brace_depth"] == 0:
            base_key = f"c_sym:{relpath}:{direct_sym}"
            kind = "c_symbol"
            symbol = direct_sym
        elif enum_id and field:
            base_key = f"c_field:{relpath}:{enum_id}:{field}"
            kind = "c_field"
            symbol = enum_id
        elif enum_id:
            base_key = f"c_enum:{relpath}:{enum_id}"
            kind = "c_enum"
            symbol = enum_id
        else:
            scope = direct_sym or decl or "file"
            base_key = f"c_inline:{relpath}:{scope}:{_short_hash(en)}"
            kind = "c_inline"
            symbol = scope

        count = seen_keys.get(base_key, 0)
        seen_keys[base_key] = count + 1
        key = f"{base_key}#{count}" if count else base_key

        spans.append(ExtractedSpan(
            key=key,
            bucket=target_bucket,
            file=relpath,
            kind=kind,
            container=container,
            en=en,
            span_start=hit["span_start"],
            span_end=hit["span_end"],
            symbol=symbol,
            field=field,
            macro=hit["macro"],
            index=count,
        ))
    return spans


def extract_bucket1(tree: Path) -> list[ExtractedSpan]:
    """Bucket 1: Core Pokémon Database (9 catalogs)."""
    spans: list[ExtractedSpan] = []

    # 1. species (Gen 1-4 active + shared_dex_text.h)
    for gen in range(1, 5):
        rel = f"src/data/pokemon/species_info/gen_{gen}_families.h"
        spans.extend(_extract_c_file_generic(
            tree,
            rel,
            "species",
            only_fields={"speciesName", "categoryName", "description"},
            field_containers={
                "speciesName": "species_name",
                "categoryName": "species_category",
                "description": "pokedex_desc",
            },
            key_prefix="species",
            skip_disabled_species=True,
        ))
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/pokemon/species_info/shared_dex_text.h",
        "species",
        default_container="pokedex_desc",
    ))

    # 2. moves (Gen 1-4 active)
    gen4_moves = _parse_enum_ids_before_sentinel(tree / "include/constants/moves.h", "MOVES_COUNT_GEN4", "MOVE_")
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/moves_info.h",
        "moves",
        only_enums=gen4_moves or None,
        only_fields={"name", "description"},
        field_containers={"name": "move_name", "description": "move_desc"},
        key_prefix="move",
    ))

    # 3. abilities (Gen 1-4 active)
    gen4_abilities = _parse_enum_ids_before_sentinel(
        tree / "include/constants/abilities.h", "ABILITIES_COUNT_GEN4", "ABILITY_"
    )
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/abilities.h",
        "abilities",
        only_enums=gen4_abilities or None,
        only_fields={"name", "description"},
        field_containers={"name": "ability_name", "description": "ability_desc"},
        key_prefix="ability",
    ))

    # 4. items
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/items.h",
        "items",
        only_fields={"name", "pluralName", "description"},
        field_containers={"name": "item_name", "pluralName": "item_name", "description": "item_desc"},
        key_prefix="item",
    ))

    # 5. types_natures
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/types_info.h",
        "types_natures",
        default_container="type_name",
        field_containers={"name": "type_name"},
        key_prefix="type",
    ))
    # Natures live in src/pokemon.c inside gNaturesInfo ([NATURE_*])
    pokemon_c = tree / "src/pokemon.c"
    if pokemon_c.is_file():
        for sp in _extract_c_file_generic(
            tree,
            "src/pokemon.c",
            "types_natures",
            field_containers={"name": "nature_name"},
            key_prefix="nature",
        ):
            if sp.symbol.startswith("NATURE_"):
                spans.append(sp)

    # 6. trainer_classes (gTrainerClasses in src/battle_main.c)
    battle_main = tree / "src/battle_main.c"
    if battle_main.is_file():
        for sp in _extract_c_file_generic(
            tree,
            "src/battle_main.c",
            "trainer_classes",
            default_container="trainer_class",
            key_prefix="trainer_class",
        ):
            if sp.symbol.startswith("TRAINER_CLASS_"):
                spans.append(sp)

    # 7. mapsec (src/data/region_map/region_map_sections.json)
    mapsec_rel = "src/data/region_map/region_map_sections.json"
    mapsec_path = tree / mapsec_rel
    if mapsec_path.is_file():
        data = json.loads(mapsec_path.read_text(encoding="utf-8"))
        seen_ids: dict[str, int] = {}
        for idx, section in enumerate(data.get("map_sections", [])):
            name = section.get("name")
            if not isinstance(name, str):
                continue
            sec_id = section.get("id", f"INDEX_{idx}")
            count = seen_ids.get(sec_id, 0)
            seen_ids[sec_id] = count + 1
            key = f"mapsec:{sec_id}#{count}" if count else f"mapsec:{sec_id}"
            spans.append(ExtractedSpan(
                key=key,
                bucket="mapsec",
                file=mapsec_rel,
                kind="json_mapsec",
                container="mapsec",
                en=name,
                symbol=sec_id,
                index=idx,
            ))

    # 8. berries_decor
    spans.extend(_extract_c_file_generic(
        tree,
        "src/berry.c",
        "berries_decor",
        default_container="dialogue",
        field_containers={"name": "item_name"},
        key_prefix="berry",
    ))
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/decoration/header.h",
        "berries_decor",
        only_fields={"name", "description"},
        field_containers={"name": "item_name", "description": "item_desc"},
        key_prefix="decor",
    ))

    # 9. hoenn_trainers (src/data/trainers.party)
    party_rel = "src/data/trainers.party"
    party_path = tree / party_rel
    if party_path.is_file():
        party_text = party_path.read_text(encoding="utf-8", errors="replace")
        current_trainer = ""
        pos = 0
        for line in party_text.splitlines(keepends=True):
            header = re.match(r"^===\s+(TRAINER_[A-Z0-9_]+)\s+===", line)
            if header:
                current_trainer = header.group(1)
            elif current_trainer and line.startswith("Name: "):
                val_start = pos + len("Name: ")
                val = line[len("Name: "):].rstrip("\r\n")
                val_end = val_start + len(val)
                spans.append(ExtractedSpan(
                    key=f"trainer:{current_trainer}:name",
                    bucket="hoenn_trainers",
                    file=party_rel,
                    kind="party_trainer_name",
                    container="trainer_name",
                    en=val,
                    span_start=val_start,
                    span_end=val_end,
                    symbol=current_trainer,
                ))
            pos += len(line)

    return spans


def extract_bucket2(tree: Path) -> list[ExtractedSpan]:
    """Bucket 2: Core Engine UI, Battle Messages, Text Tables & Horizon C UI (4 catalogs)."""
    spans: list[ExtractedSpan] = []

    # 11. battle_messages (src/battle_message.c) — split Horizon Spear/Rival lines to ui_horizon
    bm_path = tree / "src/battle_message.c"
    if bm_path.is_file():
        for sp in _extract_c_file_generic(tree, "src/battle_message.c", "battle_messages", default_container="battle_message"):
            if sp.symbol in ("sText_SpearCommandersChallenge", "sRival") or "Spear" in sp.symbol:
                sp.bucket = "ui_horizon"
            spans.append(sp)

    # 12. text_tables (src/data/text/*.h + src/data auxiliary tables)
    data_dir = tree / "src/data"
    if data_dir.is_dir():
        table_files: list[Path] = []
        text_dir = data_dir / "text"
        if text_dir.is_dir():
            table_files.extend(sorted(text_dir.glob("*.h")))
        for subdir in ("battle_frontier", "easy_chat"):
            sub = data_dir / subdir
            if sub.is_dir():
                table_files.extend(sorted(sub.glob("*.h")))
        for name in (
            "script_menu.h",
            "credits.h",
            "contest_text_tables.h",
            "contest_moves.h",
            "contest_opponents.h",
            "union_room.h",
            "trade.h",
            "battle_environment.h",
            "party_menu.h",
            "lilycove_lady.h",
        ):
            cand = data_dir / name
            if cand.is_file():
                table_files.append(cand)
        seen_tables: set[Path] = set()
        for path in table_files:
            if path in seen_tables:
                continue
            seen_tables.add(path)
            rel = path.relative_to(tree).as_posix()
            spans.extend(_extract_c_file_generic(tree, rel, "text_tables", default_container="dialogue"))

    # 13. ui_horizon (src/horizon/*.c)
    horizon_dir = tree / "src/horizon"
    if horizon_dir.is_dir():
        for path in sorted(horizon_dir.glob("*.c")):
            rel = path.relative_to(tree).as_posix()
            spans.extend(_extract_c_file_generic(tree, rel, "ui_horizon", default_container="dialogue"))

    # 10. ui_engine (src/strings.c + remaining src/*.c, splitting Horizon hunks into ui_horizon)
    src_dir = tree / "src"
    if src_dir.is_dir():
        for path in sorted(src_dir.glob("*.c")):
            rel = path.relative_to(tree).as_posix()
            if rel in EXCLUDED_ENGINE_C_FILES:
                continue
            file_spans = _extract_c_file_generic(
                tree,
                rel,
                "ui_engine",
                default_container="dialogue",
                split_horizon=(rel in HORIZON_C_FILES_SYMBOLS),
            )
            # Avoid duplicating NATURE_* from src/pokemon.c or TRAINER_CLASS_* from src/battle_main.c
            for sp in file_spans:
                if rel == "src/pokemon.c" and sp.symbol.startswith("NATURE_"):
                    continue
                if rel == "src/battle_main.c" and sp.symbol.startswith("TRAINER_CLASS_"):
                    continue
                spans.append(sp)

    return spans


def extract_buckets_3_and_4(tree: Path) -> list[ExtractedSpan]:
    """Buckets 3 & 4: Horizon Campaign/M14 Parity + Vanilla Hoenn Maps/Text/Scripts (6 catalogs)."""
    spans: list[ExtractedSpan] = []

    # data/scripts/*.inc -> m14_parity | campaign_inc | campaign_py | hoenn_scripts
    scripts_dir = tree / "data/scripts"
    if scripts_dir.is_dir():
        for path in sorted(scripts_dir.glob("*.inc")):
            rel = path.relative_to(tree).as_posix()
            if rel == "data/scripts/horizon_m14.inc":
                bucket = "m14_parity"
            elif rel in STATIC_CAMPAIGN_INC_FILES:
                bucket = "campaign_inc"
            elif path.name.startswith("horizon_"):
                bucket = "campaign_py"
            else:
                bucket = "hoenn_scripts"
            spans.extend(_scan_inc_file(tree, rel, bucket))

    # data/text/*.inc -> hoenn_text
    text_dir = tree / "data/text"
    if text_dir.is_dir():
        for path in sorted(text_dir.glob("*.inc")):
            rel = path.relative_to(tree).as_posix()
            spans.extend(_scan_inc_file(tree, rel, "hoenn_text"))

    # data/maps/*/*.inc -> campaign_py (Kanto/Johto/Sinnoh/Horizon custom) | hoenn_maps (vanilla)
    maps_dir = tree / "data/maps"
    if maps_dir.is_dir():
        for map_dir in sorted(p for p in maps_dir.iterdir() if p.is_dir()):
            name = map_dir.name
            is_horizon_map = (
                name.startswith(("Kanto_", "Johto_", "Sinnoh_", "Horizon"))
                or name.endswith("_Frlg")
            )
            bucket = "campaign_py" if is_horizon_map else "hoenn_maps"
            for inc in sorted(map_dir.glob("*.inc")):
                rel = inc.relative_to(tree).as_posix()
                spans.extend(_scan_inc_file(tree, rel, bucket))

    return spans


def extract_all(tree: Path) -> list[ExtractedSpan]:
    """Extract all translatable spans across all 19 buckets deterministically."""
    spans: list[ExtractedSpan] = []
    spans.extend(extract_bucket1(tree))
    spans.extend(extract_bucket2(tree))
    spans.extend(extract_buckets_3_and_4(tree))
    return spans


def write_catalogs(tree: Path, out_dir: Path) -> dict:
    """Extract and write all 19 bucket JSON catalogs + manifest.json to out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    spans = extract_all(tree)
    by_bucket: dict[str, dict[str, dict]] = {name: {} for name, _ in BUCKETS}
    group_map = dict(BUCKETS)

    for sp in spans:
        bucket_dict = by_bucket[sp.bucket]
        if sp.key in bucket_dict:
            # Guarantee deterministic uniqueness even if two files share a key
            suffix = 1
            while f"{sp.key}__dup{suffix}" in bucket_dict:
                suffix += 1
            sp.key = f"{sp.key}__dup{suffix}"
        bucket_dict[sp.key] = sp.to_catalog_entry()

    counts: dict[str, int] = {}
    group_totals: dict[str, int] = {"bucket1": 0, "bucket2": 0, "bucket3": 0, "bucket4": 0}
    for bucket_name, group_name in BUCKETS:
        entries = by_bucket[bucket_name]
        counts[bucket_name] = len(entries)
        group_totals[group_name] += len(entries)
        payload = {
            "schema_version": 1,
            "bucket": bucket_name,
            "group": group_name,
            "count": len(entries),
            "entries": entries,
        }
        (out_dir / f"{bucket_name}.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    manifest = {
        "schema_version": 1,
        "total_keys": sum(counts.values()),
        "groups": group_totals,
        "buckets": counts,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="Prepared/converted M5 build source tree")
    parser.add_argument("-o", "--output", type=Path, required=True, help="Output directory for extracted JSON catalogs")
    args = parser.parse_args(argv)

    if not args.tree.is_dir():
        print(f"l10n_extract: missing source tree {args.tree}", file=sys.stderr)
        return 1
    manifest = write_catalogs(args.tree, args.output)
    print(f"Extracted {manifest['total_keys']:,} keys across {len(BUCKETS)} catalogs into {args.output}")
    for group_name, total in manifest["groups"].items():
        print(f"  {group_name}: {total:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
