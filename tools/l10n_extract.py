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
from dataclasses import dataclass, field as dataclass_field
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

# Preprocessor guards in include/config/species_enabled.h disabled by 00_horizon_config.patch.
DISABLED_SPECIES_GUARDS = frozenset({
    "P_MEGA_EVOLUTIONS",
    "P_GEN_9_MEGA_EVOLUTIONS",
    "P_PRIMAL_REVERSIONS",
    "P_ULTRA_BURST_FORMS",
    "P_GIGANTAMAX_FORMS",
    "P_TERA_FORMS",
    "P_FUSION_FORMS",
    "P_REGIONAL_FORMS",
    "P_ALOLAN_FORMS",
    "P_GALARIAN_FORMS",
    "P_HISUIAN_FORMS",
    "P_PALDEAN_FORMS",
    "P_PIKACHU_EXTRA_FORMS",
    "P_COSPLAY_PIKACHU_FORMS",
    "P_CAP_PIKACHU_FORMS",
    "P_COSPLAY_PIKACHU",
    "P_CAP_PIKACHU",
    "P_PARTNER_PIKACHU",
    "P_GEN_5_POKEMON",
    "P_GEN_6_POKEMON",
    "P_GEN_7_POKEMON",
    "P_GEN_8_POKEMON",
    "P_GEN_9_POKEMON",
    "P_GEN_6_CROSS_EVOS",
    "P_GEN_8_CROSS_EVOS",
    "P_GEN_9_CROSS_EVOS",
    "OW_BATTLE_ONLY_FORMS",
})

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
        "PrintCareerGuide",
        "sGuide",
    ),
    "src/pokenav_main_menu.c": (
        "DrawM5RegionMapHeader",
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

STRING_MACROS = frozenset({"_", "COMPOUND_STRING", "ITEM_NAME", "ITEM_PLURAL_NAME", "COMPOUND_STRING_SIZE_LIMIT"})

# Config prefixes whose identifiers are always resolved against M5 preprocessor defines.
CONFIG_IDENT_PREFIXES = ("P_", "B_", "I_", "OW_", "C_", "FREE_", "GEN_", "HORIZON_")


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
    # Ordered active token spans for C string macros: (tok_kind, start, end, value)
    # where tok_kind is "literal" (quoted span incl. quotes) or "macro" (e.g. BINDING_TURNS).
    token_spans: list[tuple[str, int, int, str]] = dataclass_field(default_factory=list)
    # Trailing ASM '@' comments captured on .string lines so l10n_apply preserves them.
    trailing_comments: list[str] = dataclass_field(default_factory=list)
    # Ordered active ASM .string line spans: (start, end, indent, trailing_comment).
    line_spans: list[tuple[int, int, str, str]] = dataclass_field(default_factory=list)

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


# ---------------------------------------------------------------------------
# Lightweight C preprocessor config loader & integer/boolean expression engine
# ---------------------------------------------------------------------------

_PP_TOK_RE = re.compile(
    r"\s*(?:"
    r"(0[xX][0-9A-Fa-f]+|\d+)[uUlL]*|"
    r"(==|!=|<=|>=|&&|\|\||[()!~+\-*<>])|"
    r"([A-Za-z_][A-Za-z0-9_]*)"
    r")"
)


def _strip_c_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return text


class _PPExprParser:
    """Safe recursive-descent evaluator for C #if / #elif constant expressions."""

    def __init__(
        self,
        tokens: list[tuple[str, str]],
        defines: dict[str, int],
        known_undefined: set[str],
    ) -> None:
        self.tokens = tokens
        self.pos = 0
        self.defines = defines
        self.known_undefined = known_undefined
        self.unknown = False

    def peek(self) -> tuple[str, str] | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def take(self) -> tuple[str, str]:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def parse(self) -> int | None:
        if not self.tokens:
            return None
        val = self.parse_or()
        if self.unknown or self.pos != len(self.tokens):
            return None
        return val

    def parse_or(self) -> int:
        left = self.parse_and()
        while (tok := self.peek()) and tok == ("op", "||"):
            self.take()
            # Short-circuit: if left is known True, right isn't needed even if unknown
            saved_unknown = self.unknown
            if not saved_unknown and left:
                self.parse_and()
                self.unknown = False
                left = 1
            else:
                right = self.parse_and()
                left = 1 if (left or right) else 0
        return left

    def parse_and(self) -> int:
        left = self.parse_eq()
        while (tok := self.peek()) and tok == ("op", "&&"):
            self.take()
            saved_unknown = self.unknown
            if not saved_unknown and not left:
                self.parse_eq()
                self.unknown = False
                left = 0
            else:
                right = self.parse_eq()
                left = 1 if (left and right) else 0
        return left

    def parse_eq(self) -> int:
        left = self.parse_rel()
        while (tok := self.peek()) and tok[0] == "op" and tok[1] in ("==", "!="):
            op = self.take()[1]
            right = self.parse_rel()
            left = int(left == right) if op == "==" else int(left != right)
        return left

    def parse_rel(self) -> int:
        left = self.parse_add()
        while (tok := self.peek()) and tok[0] == "op" and tok[1] in ("<", "<=", ">", ">="):
            op = self.take()[1]
            right = self.parse_add()
            if op == "<":
                left = int(left < right)
            elif op == "<=":
                left = int(left <= right)
            elif op == ">":
                left = int(left > right)
            else:
                left = int(left >= right)
        return left

    def parse_add(self) -> int:
        left = self.parse_mul()
        while (tok := self.peek()) and tok[0] == "op" and tok[1] in ("+", "-"):
            op = self.take()[1]
            right = self.parse_mul()
            left = left + right if op == "+" else left - right
        return left

    def parse_mul(self) -> int:
        left = self.parse_unary()
        while (tok := self.peek()) and tok == ("op", "*"):
            self.take()
            right = self.parse_unary()
            left = left * right
        return left

    def parse_unary(self) -> int:
        tok = self.peek()
        if tok and tok[0] == "op" and tok[1] in ("!", "+", "-", "~"):
            op = self.take()[1]
            val = self.parse_unary()
            if op == "!":
                return int(not val)
            if op == "-":
                return -val
            if op == "~":
                return ~val
            return val
        return self.parse_primary()

    def parse_primary(self) -> int:
        tok = self.peek()
        if tok is None:
            self.unknown = True
            return 0
        kind, text = self.take()
        if kind == "num":
            return int(text, 0)
        if kind == "op" and text == "(":
            val = self.parse_or()
            if self.peek() == ("op", ")"):
                self.take()
            else:
                self.unknown = True
            return val
        if kind == "id" and text == "defined":
            if self.peek() == ("op", "("):
                self.take()
                id_tok = self.peek()
                if id_tok and id_tok[0] == "id":
                    name = self.take()[1]
                else:
                    self.unknown = True
                    return 0
                if self.peek() == ("op", ")"):
                    self.take()
                else:
                    self.unknown = True
                    return 0
            else:
                id_tok = self.peek()
                if id_tok and id_tok[0] == "id":
                    name = self.take()[1]
                else:
                    self.unknown = True
                    return 0
            if name in self.defines:
                return 1
            if name in self.known_undefined or name.startswith("HORIZON_LANG_"):
                return 0
            self.unknown = True
            return 0
        if kind == "id":
            if text in self.defines:
                return self.defines[text]
            if text in self.known_undefined or text in DISABLED_SPECIES_GUARDS:
                return 0
            self.unknown = True
            return 0
        self.unknown = True
        return 0


def _tokenize_pp_expr(expr: str) -> list[tuple[str, str]] | None:
    tokens: list[tuple[str, str]] = []
    pos = 0
    n = len(expr)
    while pos < n:
        if expr[pos].isspace():
            pos += 1
            continue
        m = _PP_TOK_RE.match(expr, pos)
        if not m or m.end() == pos:
            return None
        if m.group(1) is not None:
            tokens.append(("num", m.group(1)))
        elif m.group(2) is not None:
            tokens.append(("op", m.group(2)))
        else:
            tokens.append(("id", m.group(3)))
        pos = m.end()
    return tokens


def _eval_pp_expr(expr: str, defines: dict[str, int], known_undefined: set[str]) -> int | None:
    expr = _strip_c_comments(expr).strip()
    tokens = _tokenize_pp_expr(expr)
    if tokens is None:
        return None
    return _PPExprParser(tokens, defines, known_undefined).parse()


def load_pp_defines(tree: Path, lang: str = "en") -> tuple[dict[str, int], set[str]]:
    """Build effective M5 preprocessor define table from tree/include/config/*.h + target lang."""
    defines: dict[str, int] = {
        "TRUE": 1,
        "FALSE": 0,
        "GEN_1": 0,
        "GEN_2": 1,
        "GEN_3": 2,
        "GEN_4": 3,
        "GEN_5": 4,
        "GEN_6": 5,
        "GEN_7": 6,
        "GEN_8": 7,
        "GEN_9": 8,
        "GEN_CHAMPIONS": 9,
        "GEN_COUNT": 10,
        "GEN_LATEST": 3,  # GEN_4 under 00_horizon_config.patch
        # M5 build flags
        "HORIZON_GBA_NATIVE": 1,
        "HORIZON_M3_HUB": 1,
        "HORIZON_M4_HOENN": 1,
        "HORIZON_M4_JOHTO_MAPS": 1,
        "HORIZON_M4_KANTO_MAPS": 1,
        "HORIZON_M4_SINNOH_FOUNDATION": 1,
        "HORIZON_M5_WORLD": 1,
        "HorizonM3Enabled": 1,
        "HorizonM4Enabled": 1,
        "HorizonM5Enabled": 1,
        "BUGFIX": 1,
        "UBFIX": 1,
        "EMERALD": 1,
        "IS_FRLG": 0,
        "MODERN": 1,
        "RELEASE": 1,
        "TESTING": 0,
        # Default M5 battle/item/overworld values (overridden by tree/include/config/*.h when present)
        "B_ICE_WEATHER_BOTH": 0,
        "B_ICE_WEATHER_HAIL": 1,
        "B_ICE_WEATHER_SNOW": 2,
        "B_PREFERRED_ICE_WEATHER": 0,
        "B_USE_FROSTBITE": 0,
        "B_UPDATED_MOVE_DATA": 3,
        "B_BINDING_TURNS": 3,
        "B_DISABLE_TURNS": 3,
        "B_ENCORE_TURNS": 3,
        "B_TAUNT_TURNS": 3,
        "B_OBLIVIOUS_TAUNT": 3,
        "B_DIVE_BALL_MODIFIER": 3,
        "B_DREAM_BALL_MODIFIER": 3,
        "B_REDIRECT_ABILITY_IMMUNITY": 3,
        "B_POWDER_OVERCOAT": 3,
        "B_SKIP_RECHARGE": 3,
        "I_HEALTH_RECOVERY": 3,
        "I_EXP_SHARE_ITEM": 5,  # GEN_6
        "I_USE_EVO_HELD_ITEMS_FROM_BAG": 1,
        "I_REUSABLE_TMS": 1,
        "I_VS_SEEKER_CHARGING": 0,
        "OW_BERRY_MULCH_USAGE": 0,
        "OW_DEFOG_FIELD_MOVE": 1,
        "OW_ROCK_CLIMB_FIELD_MOVE": 1,
        "OW_FOLLOWERS_ENABLED": 1,
        "P_GEN_1_POKEMON": 1,
        "P_GEN_2_POKEMON": 1,
        "P_GEN_3_POKEMON": 1,
        "P_GEN_4_POKEMON": 1,
        "P_CROSS_GENERATION_EVOS": 1,
        "P_GEN_2_CROSS_EVOS": 1,
        "P_GEN_3_CROSS_EVOS": 1,
        "P_GEN_4_CROSS_EVOS": 1,
    }
    for guard in DISABLED_SPECIES_GUARDS:
        defines[guard] = 0

    known_undefined: set[str] = {
        "__INTELLISENSE__",
        "FIRERED",
        "LEAFGREEN",
        "DEBUG",
    }

    # Parse actual config headers from the staged tree if present.
    config_dir = tree / "include/config"
    if config_dir.is_dir():
        priority = ["general.h", "species_enabled.h", "battle.h", "item.h", "overworld.h", "pokemon.h", "save.h"]
        ordered_files: list[Path] = []
        seen: set[Path] = set()
        for name in priority:
            p = config_dir / name
            if p.is_file():
                ordered_files.append(p)
                seen.add(p)
        # Skip test.h / debug.h (only active under TESTING / DEBUG) and honor #if/#ifdef guards.
        skip_cfg = {"test.h", "debug.h"}
        for p in sorted(config_dir.glob("*.h")):
            if p not in seen and p.name not in skip_cfg:
                ordered_files.append(p)

        raw_macros: dict[str, str] = {}
        define_re = re.compile(r"^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+(.*))?$")
        for cfg in ordered_files:
            cleaned = _strip_c_comments(cfg.read_text(encoding="utf-8", errors="replace"))
            # Join backslash-continued lines
            cleaned = re.sub(r"\\\r?\n", " ", cleaned)
            cfg_pp: list[tuple[str, bool]] = []
            cfg_disabled = 0
            for line in cleaned.splitlines():
                stripped = line.strip()
                if stripped.startswith("#"):
                    if re.match(r"^#\s*if(?:def|ndef)?\b", stripped):
                        st = _eval_pp_directive(stripped, defines, known_undefined)
                        cfg_pp.append((st, st == "active"))
                        if st == "inactive":
                            cfg_disabled += 1
                        continue
                    if re.match(r"^#\s*elif\b", stripped) and cfg_pp:
                        prev_st, taken = cfg_pp[-1]
                        if prev_st == "inactive":
                            cfg_disabled -= 1
                        st = "inactive" if taken else _eval_pp_directive(stripped, defines, known_undefined)
                        cfg_pp[-1] = (st, taken or st == "active")
                        if st == "inactive":
                            cfg_disabled += 1
                        continue
                    if re.match(r"^#\s*else\b", stripped) and cfg_pp:
                        prev_st, taken = cfg_pp[-1]
                        if prev_st == "inactive":
                            cfg_disabled -= 1
                        st = "inactive" if taken else ("active" if prev_st == "inactive" else "neutral")
                        cfg_pp[-1] = (st, True)
                        if st == "inactive":
                            cfg_disabled += 1
                        continue
                    if re.match(r"^#\s*endif\b", stripped) and cfg_pp:
                        prev_st, _ = cfg_pp.pop()
                        if prev_st == "inactive":
                            cfg_disabled -= 1
                        continue
                if cfg_disabled > 0:
                    continue
                # Skip function-like macros: #define FOO(x) ...
                if re.match(r"^\s*#\s*define\s+[A-Za-z_][A-Za-z0-9_]*\(", line):
                    continue
                m = define_re.match(line)
                if not m:
                    continue
                name = m.group(1)
                rhs = (m.group(2) or "1").strip()
                raw_macros[name] = rhs

        # Iteratively resolve symbolic config definitions to integer values.
        for _ in range(10):
            changed = False
            for name, rhs in raw_macros.items():
                val = _eval_pp_expr(rhs, defines, known_undefined)
                if val is not None and defines.get(name) != val:
                    defines[name] = val
                    changed = True
            if not changed:
                break

    # Parse active GAS .set / .equ flags (e.g. HorizonM3Enabled/M4Enabled/M5Enabled) from data/event_scripts.s.
    event_scripts = tree / "data/event_scripts.s"
    if event_scripts.is_file():
        set_re = re.compile(r"^\s*\.(?:set|equ)\s+([A-Za-z_][A-Za-z0-9_]*)\s*,\s*([^@\r\n]+)")
        for line in event_scripts.read_text(encoding="utf-8", errors="replace").splitlines():
            m = set_re.match(line)
            if not m:
                continue
            val = _eval_pp_expr(m.group(2).strip(), defines, known_undefined)
            if val is not None:
                defines[m.group(1)] = val

    # Apply target language defines last so they always win.
    if lang == "de":
        defines["HORIZON_LANG_DE"] = 1
        known_undefined.discard("HORIZON_LANG_DE")
    else:
        defines.pop("HORIZON_LANG_DE", None)
        known_undefined.add("HORIZON_LANG_DE")

    return defines, known_undefined


def _eval_pp_directive(
    directive: str,
    defines: dict[str, int],
    known_undefined: set[str],
    *,
    skip_disabled_species: bool = False,
) -> str:
    """Evaluate a #if / #elif / #ifdef / #ifndef directive to 'active', 'inactive', or 'neutral'."""
    m = re.match(r"^#\s*(ifdef|ifndef|if|elif)\b(.*)$", directive)
    if not m:
        return "neutral"
    kind = m.group(1)
    arg = m.group(2).strip()
    if kind in ("ifdef", "ifndef"):
        sym = arg.split()[0] if arg else ""
        if not sym:
            return "neutral"
        if sym in defines:
            is_def = True
        elif sym in known_undefined or sym.startswith("HORIZON_LANG_"):
            is_def = False
        else:
            return "neutral"
        cond = is_def if kind == "ifdef" else not is_def
        return "active" if cond else "inactive"

    # #if or #elif
    val = _eval_pp_expr(arg, defines, known_undefined)
    if val is not None:
        return "active" if val != 0 else "inactive"
    if skip_disabled_species and any(re.search(rf"\b{guard}\b", arg) for guard in DISABLED_SPECIES_GUARDS):
        return "inactive"
    return "neutral"


def _read_pp_directive(text: str, start: int) -> tuple[str, int]:
    """Read a preprocessor directive starting at text[start] == '#', honoring '\\' continuations."""
    n = len(text)
    pos = start
    parts: list[str] = []
    while pos < n:
        nl = text.find("\n", pos)
        if nl == -1:
            parts.append(text[pos:n])
            pos = n
            break
        line = text[pos:nl].rstrip("\r")
        pos = nl + 1
        if line.endswith("\\"):
            parts.append(line[:-1] + " ")
        else:
            parts.append(line)
            break
    return "".join(parts).strip(), pos


def _scan_macro_def_fields(
    text: str,
    start: int,
    end: int,
    macro_name: str,
    known_c_string_macros: dict[str, str],
) -> list[dict]:
    """Scan a #define struct-template body for designated field string macros with exact source offsets."""
    results: list[dict] = []
    pos = start
    paren_depth = 0
    current_field = ""

    def _skip_ws_and_cont(p: int) -> int:
        while p < end:
            if text[p] in " \t\r\n":
                p += 1
            elif text[p] == "\\":
                q = p + 1
                while q < end and text[q] in " \t":
                    q += 1
                if q < end and text[q] == "\r":
                    q += 1
                if q < end and text[q] == "\n":
                    p = q + 1
                else:
                    break
            elif text[p] == "/" and p + 1 < end and text[p + 1] == "/":
                nl = text.find("\n", p + 2, end)
                p = end if nl == -1 else nl + 1
            elif text[p] == "/" and p + 1 < end and text[p + 1] == "*":
                close = text.find("*/", p + 2, end)
                p = end if close == -1 else close + 2
            else:
                break
        return p

    while pos < end:
        pos = _skip_ws_and_cont(pos)
        if pos >= end:
            break
        ch = text[pos]

        if ch == '"':
            pos += 1
            while pos < end:
                if text[pos] == "\\":
                    pos += 2
                elif text[pos] == '"':
                    pos += 1
                    break
                else:
                    pos += 1
            continue

        if ch == "'":
            pos += 1
            while pos < end:
                if text[pos] == "\\":
                    pos += 2
                elif text[pos] == "'":
                    pos += 1
                    break
                else:
                    pos += 1
            continue

        if ch == "(":
            paren_depth += 1
            pos += 1
            continue

        if ch == ")":
            paren_depth = max(0, paren_depth - 1)
            pos += 1
            continue

        if ch == "," or ch == ";":
            if paren_depth == 0:
                current_field = ""
            pos += 1
            continue

        # Designated struct field: .field =
        if ch == "." and pos + 1 < end and (text[pos + 1].isalpha() or text[pos + 1] == "_"):
            j = pos + 1
            while j < end and (text[j].isalnum() or text[j] == "_"):
                j += 1
            after = text[_skip_ws_and_cont(j):min(end, _skip_ws_and_cont(j) + 4)]
            if after.startswith("="):
                current_field = text[pos + 1:j]
            pos = j
            continue

        if ch.isalpha() or ch == "_":
            j = pos + 1
            while j < end and (text[j].isalnum() or text[j] == "_"):
                j += 1
            ident = text[pos:j]
            k = _skip_ws_and_cont(j)
            if current_field and ident in STRING_MACROS and k < end and text[k] == "(":
                p = k + 1
                token_spans: list[tuple[str, int, int, str]] = []
                valid_literal = True
                closed = False
                while p < end:
                    p = _skip_ws_and_cont(p)
                    if p >= end:
                        valid_literal = False
                        break
                    if text[p] == '"':
                        tok_start = p
                        p += 1
                        lit_start = p
                        while p < end:
                            if text[p] == "\\":
                                p += 2
                            elif text[p] == '"':
                                lit_val = text[lit_start:p]
                                p += 1
                                token_spans.append(("literal", tok_start, p, lit_val))
                                break
                            else:
                                p += 1
                        continue
                    if text[p] == ")" or (ident == "COMPOUND_STRING_SIZE_LIMIT" and text[p] == ","):
                        if text[p] == ",":
                            close_p = text.find(")", p + 1, end)
                            p = end if close_p == -1 else close_p + 1
                        else:
                            p += 1
                        closed = True
                        break
                    if text[p].isalpha() or text[p] == "_":
                        m_end = p + 1
                        while m_end < end and (text[m_end].isalnum() or text[m_end] == "_"):
                            m_end += 1
                        macro_tok = text[p:m_end]
                        if macro_tok in known_c_string_macros:
                            token_spans.append(("macro", p, m_end, known_c_string_macros[macro_tok]))
                            p = m_end
                            continue
                    valid_literal = False
                    break

                if valid_literal and closed and token_spans:
                    results.append({
                        "macro": ident,
                        "en": "".join(val for _, _, _, val in token_spans),
                        "span_start": token_spans[0][1],
                        "span_end": token_spans[-1][2],
                        "token_spans": token_spans,
                        "decl": macro_name,
                        "direct_sym": "",
                        "enum": macro_name,
                        "field": current_field,
                        "brace_depth": 1,
                    })
                pos = p
                continue
            pos = j
            continue

        pos += 1

    return results


def _scan_c_string_macros(
    text: str,
    *,
    skip_disabled_species: bool = False,
    extract_macro_defs: bool = False,
    defines: dict[str, int] | None = None,
    known_undefined: set[str] | None = None,
) -> list[dict]:
    """Token-aware scanner finding all _(...), COMPOUND_STRING(...), ITEM_NAME(...), etc.

    Evaluates C preprocessor conditionals (#if/#elif/#else/#ifdef/#ifndef) both around AND
    inside string macro calls using M5 config flags + target language defines, recording
    exact active token spans so l10n_apply replaces ONLY active string literals while
    preserving inactive branches, preprocessor directives, and interleaved comments.
    """
    if defines is None:
        defines, known_undefined = load_pp_defines(ROOT, "en")
    if known_undefined is None:
        known_undefined = set()

    binding_turns_val = "4 or 5" if defines.get("B_BINDING_TURNS", 3) >= 4 else "2 to 5"
    known_c_string_macros = {"BINDING_TURNS": binding_turns_val}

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
    # Outer preprocessor stack: list of (state, any_taken) where state in {"active", "inactive", "neutral"}
    pp_stack: list[tuple[str, bool]] = []
    disabled_count = 0

    def _is_line_start(idx: int) -> bool:
        if idx == 0:
            return True
        prev_nl = text.rfind("\n", 0, idx)
        return text[prev_nl + 1:idx].strip() == ""

    while i < n:
        ch = text[i]

        # Preprocessor directives at start of line
        if ch == "#" and _is_line_start(i):
            directive, next_i = _read_pp_directive(text, i)
            if re.match(r"^#\s*if(?:def|ndef)?\b", directive):
                state = _eval_pp_directive(
                    directive, defines, known_undefined, skip_disabled_species=skip_disabled_species
                )
                pp_stack.append((state, state == "active"))
                if state == "inactive":
                    disabled_count += 1
            elif re.match(r"^#\s*elif\b", directive):
                if pp_stack:
                    prev_state, any_taken = pp_stack[-1]
                    if prev_state == "inactive":
                        disabled_count -= 1
                    if any_taken:
                        new_state = "inactive"
                    else:
                        new_state = _eval_pp_directive(
                            directive, defines, known_undefined, skip_disabled_species=skip_disabled_species
                        )
                    pp_stack[-1] = (new_state, any_taken or new_state == "active")
                    if new_state == "inactive":
                        disabled_count += 1
            elif re.match(r"^#\s*else\b", directive):
                if pp_stack:
                    prev_state, any_taken = pp_stack[-1]
                    if prev_state == "inactive":
                        disabled_count -= 1
                    if any_taken:
                        new_state = "inactive"
                    elif prev_state == "inactive":
                        new_state = "active"
                    else:
                        new_state = "neutral"
                    pp_stack[-1] = (new_state, True)
                    if new_state == "inactive":
                        disabled_count += 1
            elif re.match(r"^#\s*endif\b", directive):
                if pp_stack:
                    prev_state, _ = pp_stack.pop()
                    if prev_state == "inactive":
                        disabled_count -= 1
            elif extract_macro_defs and disabled_count == 0:
                m_def = re.match(r"^#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)", text[i:next_i])
                if m_def:
                    macro_name = m_def.group(1)
                    body_start = i + m_def.end()
                    # Function-like macro: '(' immediately follows macro name with no whitespace.
                    if body_start < next_i and text[body_start] == "(":
                        p_depth = 1
                        body_start += 1
                        while body_start < next_i and p_depth > 0:
                            if text[body_start] == "(":
                                p_depth += 1
                            elif text[body_start] == ")":
                                p_depth -= 1
                            body_start += 1
                    results.extend(
                        _scan_macro_def_fields(text, body_start, next_i, macro_name, known_c_string_macros)
                    )
            i = next_i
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

        # Inside an inactive preprocessor branch, do NOT mutate braces/enums/fields/pending_ident.
        if disabled_count > 0:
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
            pending_ident = ""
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
            pending_ident = ""
            i += 1
            continue

        if ch == ";":
            current_field = ""
            if paren_depth == 0:
                pending_ident = ""
            if current_enum and brace_depth < current_enum_depth:
                current_enum = ""
                current_enum_depth = -1
            if brace_depth == 0:
                current_decl = ""
            i += 1
            continue

        if ch == ",":
            if paren_depth == 0:
                current_field = ""
                pending_ident = ""
                if current_enum and brace_depth < current_enum_depth:
                    current_enum = ""
                    current_enum_depth = -1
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
                pos = k + 1
                token_spans: list[tuple[str, int, int, str]] = []
                valid_literal = True
                closed_in_active = False
                saw_outer_sep = False
                # Inner preprocessor stack for #if/#elif/#else/#endif inside macro args:
                # list of (branch_active: bool, any_taken: bool)
                inner_pp: list[tuple[bool, bool]] = []

                while pos < n:
                    while pos < n and text[pos] in " \t\r\n":
                        pos += 1
                    if pos >= n:
                        valid_literal = False
                        break

                    # Preprocessor directive inside macro arguments
                    if text[pos] == "#" and _is_line_start(pos):
                        directive, next_pos = _read_pp_directive(text, pos)
                        if re.match(r"^#\s*if(?:def|ndef)?\b", directive):
                            state = _eval_pp_directive(
                                directive, defines, known_undefined, skip_disabled_species=skip_disabled_species
                            )
                            if state == "neutral":
                                valid_literal = False
                                pos = next_pos
                                break
                            active_branch = state == "active"
                            inner_pp.append((active_branch, active_branch))
                        elif re.match(r"^#\s*elif\b", directive):
                            if not inner_pp:
                                valid_literal = False
                                pos = next_pos
                                break
                            _prev_active, any_taken = inner_pp[-1]
                            if any_taken:
                                inner_pp[-1] = (False, True)
                            else:
                                state = _eval_pp_directive(
                                    directive, defines, known_undefined, skip_disabled_species=skip_disabled_species
                                )
                                if state == "neutral":
                                    valid_literal = False
                                    pos = next_pos
                                    break
                                active_branch = state == "active"
                                inner_pp[-1] = (active_branch, active_branch)
                        elif re.match(r"^#\s*else\b", directive):
                            if not inner_pp:
                                valid_literal = False
                                pos = next_pos
                                break
                            _prev_active, any_taken = inner_pp[-1]
                            inner_pp[-1] = (not any_taken, True)
                        elif re.match(r"^#\s*endif\b", directive):
                            if not inner_pp:
                                valid_literal = False
                                pos = next_pos
                                break
                            inner_pp.pop()
                            if not inner_pp and closed_in_active:
                                pos = next_pos
                                break
                        pos = next_pos
                        continue

                    # Skip C comments inside macro invocation (preserved verbatim by l10n_apply)
                    if text[pos] == "/" and pos + 1 < n and text[pos + 1] == "/":
                        nl = text.find("\n", pos + 2)
                        pos = n if nl == -1 else nl + 1
                        continue
                    if text[pos] == "/" and pos + 1 < n and text[pos + 1] == "*":
                        end = text.find("*/", pos + 2)
                        pos = n if end == -1 else end + 2
                        continue

                    in_active_branch = all(active for active, _ in inner_pp)

                    # Skip inactive preprocessor branch tokens cleanly up to next line/directive
                    if not in_active_branch:
                        if text[pos] == '"':
                            pos += 1
                            while pos < n:
                                if text[pos] == "\\":
                                    pos += 2
                                elif text[pos] == '"':
                                    pos += 1
                                    break
                                else:
                                    pos += 1
                        elif text[pos] == "'":
                            pos += 1
                            while pos < n:
                                if text[pos] == "\\":
                                    pos += 2
                                elif text[pos] == "'":
                                    pos += 1
                                    break
                                else:
                                    pos += 1
                        else:
                            pos += 1
                        continue

                    # If active branch already saw closing ')', allow trailing ',' or ';' before #else/#endif
                    if closed_in_active:
                        if text[pos] in (",", ";"):
                            saw_outer_sep = True
                            pos += 1
                            continue
                        valid_literal = False
                        break

                    if text[pos] == '"':
                        tok_start = pos
                        pos += 1
                        lit_start = pos
                        while pos < n:
                            if text[pos] == "\\":
                                pos += 2
                            elif text[pos] == '"':
                                lit_val = text[lit_start:pos]
                                pos += 1
                                token_spans.append(("literal", tok_start, pos, lit_val))
                                break
                            else:
                                pos += 1
                        continue

                    if text[pos] == ")" or (ident == "COMPOUND_STRING_SIZE_LIMIT" and text[pos] == ","):
                        if text[pos] == ",":
                            close_p = text.find(")", pos + 1)
                            pos = n if close_p == -1 else close_p + 1
                        else:
                            pos += 1
                        closed_in_active = True
                        if not inner_pp:
                            break
                        continue

                    # Check known spliced string macros like BINDING_TURNS
                    if text[pos].isalpha() or text[pos] == "_":
                        m_end = pos + 1
                        while m_end < n and (text[m_end].isalnum() or text[m_end] == "_"):
                            m_end += 1
                        macro_tok = text[pos:m_end]
                        if macro_tok in known_c_string_macros:
                            token_spans.append(("macro", pos, m_end, known_c_string_macros[macro_tok]))
                            pos = m_end
                            continue

                    valid_literal = False
                    break

                if valid_literal and closed_in_active and token_spans and disabled_count == 0:
                    direct_sym = pending_ident if brace_depth == 0 else ""
                    results.append({
                        "macro": ident,
                        "en": "".join(val for _, _, _, val in token_spans),
                        "span_start": token_spans[0][1],
                        "span_end": token_spans[-1][2],
                        "token_spans": token_spans,
                        "decl": current_decl,
                        "direct_sym": direct_sym,
                        "enum": current_enum,
                        "field": current_field,
                        "brace_depth": brace_depth,
                    })
                if saw_outer_sep:
                    current_field = ""
                    pending_ident = ""
                i = pos
                continue

            # Track top-level symbol / function names (ignore parameter names inside (...))
            if ident not in ("const", "static", "extern", "struct", "enum", "union",
                             "u8", "u16", "u32", "s8", "s16", "s32", "bool8", "void",
                             "ALIGNED", "EWRAM_DATA", "IWRAM_DATA", "INCBIN_U8", "return",
                             "if", "else", "for", "while", "switch", "case", "break"):
                if brace_depth == 0 and paren_depth == 0:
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


def _scan_inc_file(
    tree: Path,
    relpath: str,
    bucket: str,
    container: str = "dialogue",
    *,
    defines: dict[str, int] | None = None,
    known_undefined: set[str] | None = None,
) -> list[ExtractedSpan]:
    """Extract all active labeled .string blocks from a GBA assembly .inc file with exact offsets.

    Evaluates both GAS (.ifdef/.ifndef/.if/.elseif/.elif/.else/.endif) and C preprocessor
    (#ifdef/#ifndef/#if/#elif/#else/#endif) conditionals against active M5 defines so
    interleaved conditionals inside a .string sequence keep the logical '$'-terminated string
    intact while excluding inactive branches and recording per-line spans for safe apply.
    """
    if defines is None:
        defines, known_undefined = load_pp_defines(tree, "en")
    if known_undefined is None:
        known_undefined = set()

    path = tree / relpath
    text = path.read_text(encoding="utf-8", errors="replace")
    spans: list[ExtractedSpan] = []

    label_re = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)::?(?:\s*@.*)?$")
    str_re = re.compile(r'^([ \t]+)\.string\s+"((?:[^"\\]|\\.)*)"([ \t]*@.*)?$')
    cond_re = re.compile(r"^[ \t]*([.#])[ \t]*(ifdef|ifndef|if|elseif|elif|else|endif)\b(.*)$")

    lines = text.splitlines(keepends=True)
    offsets: list[int] = []
    pos = 0
    for ln in lines:
        offsets.append(pos)
        pos += len(ln)

    pp_stack: list[tuple[str, bool]] = []
    disabled_count = 0

    def _consume_cond(raw_line: str) -> bool:
        nonlocal disabled_count
        cm = cond_re.match(raw_line)
        if not cm:
            return False
        kind = cm.group(2)
        if kind == "elseif":
            kind = "elif"
        arg = re.sub(r"@.*$", "", cm.group(3)).strip()
        if kind in ("ifdef", "ifndef", "if"):
            state = _eval_pp_directive(f"#{kind} {arg}", defines, known_undefined)
            pp_stack.append((state, state == "active"))
            if state == "inactive":
                disabled_count += 1
        elif kind == "elif":
            if pp_stack:
                prev_state, any_taken = pp_stack[-1]
                if prev_state == "inactive":
                    disabled_count -= 1
                if any_taken:
                    new_state = "inactive"
                else:
                    new_state = _eval_pp_directive(f"#elif {arg}", defines, known_undefined)
                pp_stack[-1] = (new_state, any_taken or new_state == "active")
                if new_state == "inactive":
                    disabled_count += 1
        elif kind == "else":
            if pp_stack:
                prev_state, any_taken = pp_stack[-1]
                if prev_state == "inactive":
                    disabled_count -= 1
                if any_taken:
                    new_state = "inactive"
                elif prev_state == "inactive":
                    new_state = "active"
                else:
                    new_state = "neutral"
                pp_stack[-1] = (new_state, True)
                if new_state == "inactive":
                    disabled_count += 1
        elif kind == "endif":
            if pp_stack:
                prev_state, _ = pp_stack.pop()
                if prev_state == "inactive":
                    disabled_count -= 1
        return True

    current_label = ""
    label_counts: dict[str, int] = {}
    idx = 0
    total = len(lines)

    while idx < total:
        raw = lines[idx].rstrip("\r\n")
        if _consume_cond(raw):
            idx += 1
            continue
        if disabled_count > 0:
            idx += 1
            continue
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
            comments = [sm.group(3)] if sm.group(3) else []
            line_spans: list[tuple[int, int, str, str]] = [
                (offsets[idx], offsets[idx] + len(lines[idx]), indent, sm.group(3) or "")
            ]
            block_end = offsets[idx] + len(lines[idx])
            idx += 1
            while not parts[-1].endswith("$") and idx < total:
                next_raw = lines[idx].rstrip("\r\n")
                if _consume_cond(next_raw):
                    idx += 1
                    continue
                if disabled_count > 0:
                    idx += 1
                    continue
                if next_raw.lstrip().startswith("@"):
                    idx += 1
                    continue
                nsm = str_re.match(next_raw)
                if not nsm:
                    break
                parts.append(nsm.group(2))
                if nsm.group(3):
                    comments.append(nsm.group(3))
                line_spans.append(
                    (offsets[idx], offsets[idx] + len(lines[idx]), nsm.group(1), nsm.group(3) or "")
                )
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
                trailing_comments=comments,
                line_spans=line_spans,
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
        if symbol.startswith("sJournalStatus"):
            return "journal_status"
        if symbol.startswith("sJournalNext"):
            return "journal_next"
        if symbol == "DrawWorldMapStatus":
            return "world_map_right"
        if symbol in ("HorizonM5_FormatCareerBadges", "HorizonM5_FormatCareerSummary"):
            return "career_line"
        if symbol in ("sWorldLandmarkNames", "HorizonM5_FormatWorldMapStatus") or symbol.startswith(
            ("HORIZON_M5_LANDMARK_", "HORIZON_REGION_")
        ):
            return "world_map_line"
        if len(en_text) <= 31 and "\n" not in en_text and r"\n" not in en_text:
            return "world_map_line"
    if relpath == "src/pokenav_main_menu.c" and symbol == "DrawM5RegionMapHeader":
        return "regional_banner"
    if relpath == "src/region_map.c":
        if en_text in ("JOHTO MAP", "KANTO MAP", "HOENN MAP", "SINNOH MAP", "JOHTO", "KANTO", "HOENN", "SINNOH"):
            return "regional_banner"
    if relpath == "src/main_menu.c":
        if en_text.endswith((r"\p", r"\n")) or len(en_text) > 20:
            return "dialogue"
    if relpath == "src/trainer_card.c":
        if symbol == "PrintCareerGuide":
            return "guide_seal"
        if symbol.startswith("sGuide"):
            return "guide_" + symbol.removeprefix("sGuide").lower()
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
        return decl in prefixes or sym.startswith("sGuide")
    if relpath == "src/pokenav_main_menu.c":
        return decl == "DrawM5RegionMapHeader"
    if relpath == "src/region_map.c":
        return (
            "M5" in decl
            or "Horizon" in decl
            or en in ("JOHTO MAP", "KANTO MAP", "SINNOH MAP", "FLY", "L/R REGION  B BACK", "{SELECT_BUTTON} WORLD MAP")
        )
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
    extract_macro_defs: bool = False,
    defines: dict[str, int] | None = None,
    known_undefined: set[str] | None = None,
) -> list[ExtractedSpan]:
    """Extract C string macro occurrences from a single C or header file using stable structural keys."""
    path = tree / relpath
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    hits = _scan_c_string_macros(
        text,
        skip_disabled_species=skip_disabled_species,
        extract_macro_defs=extract_macro_defs,
        defines=defines,
        known_undefined=known_undefined,
    )

    spans: list[ExtractedSpan] = []
    seen_keys: dict[str, int] = {}
    inline_ordinals: dict[str, int] = {}

    for hit in hits:
        enum_id = hit["enum"]
        field_name = hit["field"]
        direct_sym = hit["direct_sym"]
        decl = hit["decl"]
        en = hit["en"]

        if only_enums is not None:
            if enum_id and enum_id not in only_enums:
                continue
        if skip_enums is not None and enum_id in skip_enums:
            continue
        if only_fields is not None and field_name and field_name not in only_fields:
            continue

        target_bucket = bucket
        if split_horizon and _is_horizon_c_hit(relpath, hit):
            target_bucket = "ui_horizon"

        if field_containers and field_name in field_containers:
            container = field_containers[field_name]
        elif relpath == "src/berry.c" and direct_sym.startswith("sBerryName_"):
            container = "berry_name"
        elif target_bucket == "ui_horizon":
            container = _classify_horizon_container(relpath, direct_sym or decl or enum_id, en)
        else:
            container = default_container

        if key_prefix and enum_id and field_name:
            base_key = f"{key_prefix}:{enum_id}:{field_name}"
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
        elif enum_id and field_name:
            base_key = f"c_field:{relpath}:{enum_id}:{field_name}"
            kind = "c_field"
            symbol = enum_id
        elif enum_id:
            base_key = f"c_enum:{relpath}:{enum_id}"
            kind = "c_enum"
            symbol = enum_id
        else:
            # Stable structural identity independent of string text (100% idempotent on re-apply)
            scope = decl or "file"
            ordinal = inline_ordinals.get(scope, 0)
            inline_ordinals[scope] = ordinal + 1
            base_key = f"c_inline:{relpath}:{scope}:{ordinal}"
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
            field=field_name,
            macro=hit["macro"],
            index=count,
            token_spans=hit["token_spans"],
        ))
    return spans


def _extract_party_file(
    tree: Path,
    relpath: str,
    header_prefix: str,
    key_prefix: str,
    bucket: str = "hoenn_trainers",
) -> list[ExtractedSpan]:
    """Extract non-empty trainer/partner names from a .party file with exact byte offsets."""
    party_path = tree / relpath
    if not party_path.is_file():
        return []
    party_text = party_path.read_text(encoding="utf-8", errors="replace")
    header_re = re.compile(rf"^===\s+({header_prefix}[A-Z0-9_]+)\s+===")
    spans: list[ExtractedSpan] = []
    current_id = ""
    pos = 0
    for line in party_text.splitlines(keepends=True):
        header = header_re.match(line)
        if header:
            current_id = header.group(1)
        elif current_id and line.startswith("Name:"):
            raw_after = line[len("Name:"):].rstrip("\r\n")
            if raw_after.startswith(" "):
                val_start = pos + len("Name: ")
                val = raw_after[1:]
            else:
                val_start = pos + len("Name:")
                val = raw_after
            val_end = val_start + len(val)
            if val:
                spans.append(ExtractedSpan(
                    key=f"{key_prefix}:{current_id}:name",
                    bucket=bucket,
                    file=relpath,
                    kind="party_trainer_name",
                    container="trainer_name",
                    en=val,
                    span_start=val_start,
                    span_end=val_end,
                    symbol=current_id,
                ))
        pos += len(line)
    return spans


def extract_bucket1(
    tree: Path,
    *,
    defines: dict[str, int] | None = None,
    known_undefined: set[str] | None = None,
) -> list[ExtractedSpan]:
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
            extract_macro_defs=True,
            defines=defines,
            known_undefined=known_undefined,
        ))
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/pokemon/species_info/shared_dex_text.h",
        "species",
        default_container="pokedex_desc",
        defines=defines,
        known_undefined=known_undefined,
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
        defines=defines,
        known_undefined=known_undefined,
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
        defines=defines,
        known_undefined=known_undefined,
    ))

    # 4. items
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/items.h",
        "items",
        only_fields={"name", "pluralName", "description"},
        field_containers={"name": "item_name", "pluralName": "item_plural_name", "description": "item_desc"},
        key_prefix="item",
        defines=defines,
        known_undefined=known_undefined,
    ))

    # 5. types_natures
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/types_info.h",
        "types_natures",
        default_container="type_name",
        field_containers={"name": "type_name"},
        key_prefix="type",
        defines=defines,
        known_undefined=known_undefined,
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
            defines=defines,
            known_undefined=known_undefined,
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
            defines=defines,
            known_undefined=known_undefined,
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

    # 8. berries_decor (exact struct byte caps: berry_name=6 B, decor_name=15 B)
    spans.extend(_extract_c_file_generic(
        tree,
        "src/berry.c",
        "berries_decor",
        default_container="dialogue",
        field_containers={"name": "berry_name"},
        key_prefix="berry",
        defines=defines,
        known_undefined=known_undefined,
    ))
    spans.extend(_extract_c_file_generic(
        tree,
        "src/data/decoration/header.h",
        "berries_decor",
        only_fields={"name", "description"},
        field_containers={"name": "decor_name", "description": "item_desc"},
        key_prefix="decor",
        defines=defines,
        known_undefined=known_undefined,
    ))

    # 9. hoenn_trainers (src/data/trainers.party + src/data/battle_partners.party)
    spans.extend(_extract_party_file(tree, "src/data/trainers.party", "TRAINER_", "trainer"))
    spans.extend(_extract_party_file(tree, "src/data/battle_partners.party", "PARTNER_", "partner"))

    return spans


def extract_bucket2(
    tree: Path,
    *,
    defines: dict[str, int] | None = None,
    known_undefined: set[str] | None = None,
) -> list[ExtractedSpan]:
    """Bucket 2: Core Engine UI, Battle Messages, Text Tables & Horizon C UI (4 catalogs)."""
    spans: list[ExtractedSpan] = []

    # 11. battle_messages (src/battle_message.c) — split Horizon Spear/Rival lines to ui_horizon
    bm_path = tree / "src/battle_message.c"
    if bm_path.is_file():
        for sp in _extract_c_file_generic(
            tree,
            "src/battle_message.c",
            "battle_messages",
            default_container="battle_message",
            defines=defines,
            known_undefined=known_undefined,
        ):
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
            spans.extend(_extract_c_file_generic(
                tree,
                rel,
                "text_tables",
                default_container="dialogue",
                defines=defines,
                known_undefined=known_undefined,
            ))

    # 13. ui_horizon (src/horizon/*.c)
    horizon_dir = tree / "src/horizon"
    if horizon_dir.is_dir():
        for path in sorted(horizon_dir.glob("*.c")):
            rel = path.relative_to(tree).as_posix()
            spans.extend(_extract_c_file_generic(
                tree,
                rel,
                "ui_horizon",
                default_container="dialogue",
                defines=defines,
                known_undefined=known_undefined,
            ))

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
                defines=defines,
                known_undefined=known_undefined,
            )
            # Avoid duplicating NATURE_* from src/pokemon.c or TRAINER_CLASS_* from src/battle_main.c
            for sp in file_spans:
                if rel == "src/pokemon.c" and sp.symbol.startswith("NATURE_"):
                    continue
                if rel == "src/battle_main.c" and sp.symbol.startswith("TRAINER_CLASS_"):
                    continue
                spans.append(sp)

    return spans


def extract_buckets_3_and_4(
    tree: Path,
    *,
    defines: dict[str, int] | None = None,
    known_undefined: set[str] | None = None,
) -> list[ExtractedSpan]:
    """Buckets 3 & 4: Horizon Campaign/M14 Parity + Vanilla Hoenn Maps/Text/Scripts (6 catalogs)."""
    if defines is None:
        defines, known_undefined = load_pp_defines(tree, lang="en")
    spans: list[ExtractedSpan] = []

    # data/event_scripts.s -> inline labels (Horizon* -> campaign_py, vanilla -> hoenn_scripts)
    event_scripts = tree / "data/event_scripts.s"
    if event_scripts.is_file():
        for sp in _scan_inc_file(
            tree,
            "data/event_scripts.s",
            "hoenn_scripts",
            defines=defines,
            known_undefined=known_undefined,
        ):
            if sp.symbol.startswith("Horizon"):
                sp.bucket = "campaign_py"
            spans.append(sp)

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
            spans.extend(_scan_inc_file(tree, rel, bucket, defines=defines, known_undefined=known_undefined))

    # data/text/*.inc -> hoenn_text
    text_dir = tree / "data/text"
    if text_dir.is_dir():
        for path in sorted(text_dir.glob("*.inc")):
            rel = path.relative_to(tree).as_posix()
            spans.extend(_scan_inc_file(tree, rel, "hoenn_text", defines=defines, known_undefined=known_undefined))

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
                spans.extend(_scan_inc_file(tree, rel, bucket, defines=defines, known_undefined=known_undefined))

    return spans


def build_ui_horizon_metadata(entries: dict[str, dict]) -> dict[str, list[dict]]:
    """Build assembled-buffer & combined World Map row rules for ui_horizon.json.

    Matches HorizonM5_FormatWorldMapStatus (32-byte title/detail buffers),
    DrawWorldMapStatus (left+right <= 218 px), and HorizonM5_FormatCareerSummary
    (HORIZON_M5_CAREER_LINE_LENGTH = 32 bytes) with worst-case numeric expansions.
    Raises ValueError if any required translation key cannot be resolved.
    """
    m5 = "src/horizon/horizon_gba_m5.c"
    assembled_buffers: list[dict] = []
    world_map_rows: list[dict] = []
    missing_keys: list[str] = []

    def _find_key(symbol: str, default_en: str, *, occurrence: int = 0) -> str:
        matches: list[tuple[int, str]] = []
        prefix = f"c_inline:{m5}:{symbol}:"
        for k, entry in entries.items():
            if entry.get("file") == m5 and entry.get("symbol") == symbol and entry.get("en") == default_en:
                if k.startswith(prefix):
                    tail = k[len(prefix):].split("#", 1)[0]
                    ord_num = int(tail) if tail.isdigit() else len(matches)
                else:
                    ord_num = len(matches)
                matches.append((ord_num, k))
        matches.sort(key=lambda item: item[0])
        if occurrence >= len(matches):
            missing_keys.append(f"{symbol}:{default_en!r}[occurrence={occurrence}]")
            return ""
        return matches[occurrence][1]

    def _require_key(key: str) -> dict:
        if not key or key not in entries:
            if key:
                missing_keys.append(key)
            return {"key": key}
        return {"key": key}

    # --- World Map Status assembled buffers (u8 title[32], u8 detail[32] -> 31 B max + EOS) ---
    wm_landmarks = {
        "JOHTO": f"c_enum:{m5}:HORIZON_M5_LANDMARK_JOHTO",
        "KANTO": f"c_enum:{m5}:HORIZON_M5_LANDMARK_KANTO",
        "HOENN": f"c_enum:{m5}:HORIZON_M5_LANDMARK_HOENN",
        "SINNOH": f"c_enum:{m5}:HORIZON_M5_LANDMARK_SINNOH",
        "INDIGO": f"c_enum:{m5}:HORIZON_M5_LANDMARK_INDIGO",
        "STADIUM": f"c_enum:{m5}:HORIZON_M5_LANDMARK_STADIUM",
    }
    wm_harbors = {
        "JOHTO": f"c_enum:{m5}:HORIZON_REGION_JOHTO",
        "KANTO": f"c_enum:{m5}:HORIZON_REGION_KANTO",
        "HOENN": f"c_enum:{m5}:HORIZON_REGION_HOENN",
        "SINNOH": f"c_enum:{m5}:HORIZON_REGION_SINNOH",
    }
    has_wm = any(k in entries for k in wm_landmarks.values()) or any(
        e.get("file") == m5 and e.get("symbol") in ("HorizonM5_FormatWorldMapStatus", "DrawWorldMapStatus")
        for e in entries.values()
    )
    if has_wm:
        k_ok = _find_key("HorizonM5_FormatWorldMapStatus", " OK")
        k_missing = _find_key("HorizonM5_FormatWorldMapStatus", " --")
        k_jk = _find_key("HorizonM5_FormatWorldMapStatus", "  J+K ")
        k_16 = _find_key("HorizonM5_FormatWorldMapStatus", "/16")
        k_red = _find_key("HorizonM5_FormatWorldMapStatus", "RED")
        k_open = _find_key("HorizonM5_FormatWorldMapStatus", "  OPEN")
        k_locked = _find_key("HorizonM5_FormatWorldMapStatus", "  LOCKED")
        k_quals = _find_key("HorizonM5_FormatWorldMapStatus", "QUALS ")
        k_titles = _find_key("HorizonM5_FormatWorldMapStatus", "/3  TITLES ")
        k_badges = _find_key("HorizonM5_FormatWorldMapStatus", "  BADGES ")
        k_8 = _find_key("HorizonM5_FormatWorldMapStatus", "/8")
        k_harbor = _find_key("HorizonM5_FormatWorldMapStatus", "HARBOR")
        k_sep = _find_key("HorizonM5_FormatWorldMapStatus", "  ")
        k_cycle = _find_key("DrawWorldMapStatus", "L/R   START: HELP")
        k_back = _find_key("DrawWorldMapStatus", "B: BACK")
        k_map_back = _find_key("DrawWorldMapStatus", "A: MAP   B: BACK")

        ok_or_missing = {"any_of": [_require_key(k_ok), _require_key(k_missing)]}
        open_or_locked = {"any_of": [_require_key(k_open), _require_key(k_locked)]}

        # Indigo title & detail
        indigo_title = [_require_key(wm_landmarks["INDIGO"]), _require_key(k_jk), {"literal": "16"}, _require_key(k_16)]
        indigo_detail = [_require_key(k_red), ok_or_missing]
        assembled_buffers.append({"name": "world_map.title.INDIGO", "max_bytes": 31, "parts": indigo_title})
        assembled_buffers.append({"name": "world_map.detail.INDIGO", "max_bytes": 31, "parts": indigo_detail})
        world_map_rows.append({
            "name": "world_map.row.INDIGO.title",
            "left_parts": indigo_title,
            "right_parts": [_require_key(k_cycle)],
            "left_font": "FONT_NORMAL",
            "right_font": "FONT_SMALL",
            "gap_px": 6,
            "max_px": 218,
        })
        world_map_rows.append({
            "name": "world_map.row.INDIGO.detail",
            "left_parts": indigo_detail,
            "right_parts": [_require_key(k_map_back)],
            "left_font": "FONT_SMALL",
            "right_font": "FONT_SMALL",
            "gap_px": 6,
            "max_px": 218,
        })

        # Stadium title & detail
        stadium_title = [_require_key(wm_landmarks["STADIUM"]), open_or_locked]
        stadium_detail = [_require_key(k_quals), {"literal": "3"}, _require_key(k_titles), {"literal": "255"}]
        assembled_buffers.append({"name": "world_map.title.STADIUM", "max_bytes": 31, "parts": stadium_title})
        assembled_buffers.append({"name": "world_map.detail.STADIUM", "max_bytes": 31, "parts": stadium_detail})
        world_map_rows.append({
            "name": "world_map.row.STADIUM.title",
            "left_parts": stadium_title,
            "right_parts": [_require_key(k_cycle)],
            "left_font": "FONT_NORMAL",
            "right_font": "FONT_SMALL",
            "gap_px": 6,
            "max_px": 218,
        })
        world_map_rows.append({
            "name": "world_map.row.STADIUM.detail",
            "left_parts": stadium_detail,
            "right_parts": [_require_key(k_back)],
            "left_font": "FONT_SMALL",
            "right_font": "FONT_SMALL",
            "gap_px": 6,
            "max_px": 218,
        })

        # 4 regional landmarks (Johto, Kanto, Hoenn, Sinnoh)
        for region in ("JOHTO", "KANTO", "HOENN", "SINNOH"):
            r_title = [_require_key(wm_landmarks[region]), _require_key(k_badges), {"literal": "8"}, _require_key(k_8)]
            assembled_buffers.append({"name": f"world_map.title.{region}", "max_bytes": 31, "parts": r_title})
            world_map_rows.append({
                "name": f"world_map.row.{region}.title",
                "left_parts": r_title,
                "right_parts": [_require_key(k_cycle)],
                "left_font": "FONT_NORMAL",
                "right_font": "FONT_SMALL",
                "gap_px": 6,
                "max_px": 218,
            })

            if region == "JOHTO":
                r_detail = [
                    {"any_of": [_require_key(k_harbor), _require_key(wm_harbors[region])]},
                    ok_or_missing,
                ]
            elif region == "KANTO":
                r_detail = [_require_key(wm_harbors[region]), ok_or_missing]
            else:
                r_detail = [
                    _require_key(wm_harbors[region]),
                    ok_or_missing,
                    _require_key(k_sep),
                    _require_key(wm_landmarks[region]),
                    ok_or_missing,
                ]
            assembled_buffers.append({"name": f"world_map.detail.{region}", "max_bytes": 31, "parts": r_detail})
            world_map_rows.append({
                "name": f"world_map.row.{region}.detail",
                "left_parts": r_detail,
                "right_parts": [_require_key(k_map_back)],
                "left_font": "FONT_SMALL",
                "right_font": "FONT_SMALL",
                "gap_px": 6,
                "max_px": 218,
            })

    # --- Career Summary assembled buffers (HORIZON_M5_CAREER_LINE_LENGTH = 32 -> 31 B max + EOS) ---
    has_career = any(
        e.get("file") == m5 and e.get("symbol") in ("HorizonM5_FormatCareerBadges", "HorizonM5_FormatCareerSummary")
        for e in entries.values()
    )
    if has_career:
        c_badges = _find_key("HorizonM5_FormatCareerBadges", "BADGES  ")
        c_32 = _find_key("HorizonM5_FormatCareerBadges", "/32")
        c_8 = _find_key("HorizonM5_FormatCareerSummary", "/8")
        c_ok = _find_key("HorizonM5_FormatCareerSummary", "OK")
        c_missing = _find_key("HorizonM5_FormatCareerSummary", "--")
        c_johto = _find_key("HorizonM5_FormatCareerSummary", "JOHTO ")
        c_kanto = _find_key("HorizonM5_FormatCareerSummary", "   KANTO ")
        c_hoenn = _find_key("HorizonM5_FormatCareerSummary", "HOENN ")
        c_sinnoh_badges = _find_key("HorizonM5_FormatCareerSummary", "   SINNOH ", occurrence=0)
        c_target = _find_key("HorizonM5_FormatCareerSummary", "TARGET LEVEL   T = ")
        c_quals = _find_key("HorizonM5_FormatCareerSummary", "QUALIFICATIONS  ")
        c_3 = _find_key("HorizonM5_FormatCareerSummary", "/3")
        c_red = _find_key("HorizonM5_FormatCareerSummary", "RED ")
        c_hoenn2 = _find_key("HorizonM5_FormatCareerSummary", "   HOENN ")
        c_sinnoh_earned = _find_key("HorizonM5_FormatCareerSummary", "   SINNOH ", occurrence=1)
        c_titles = _find_key("HorizonM5_FormatCareerSummary", "WORLD TITLES  ")
        c_exp = _find_key("HorizonM5_FormatCareerSummary", "EXP. SHARE  ")
        c_locked = _find_key("HorizonM5_FormatCareerSummary", "LOCKED")
        c_on = _find_key("HorizonM5_FormatCareerSummary", "ON")
        c_off = _find_key("HorizonM5_FormatCareerSummary", "OFF")

        c_status = {"any_of": [_require_key(c_ok), _require_key(c_missing)]}
        c_exp_val = {"any_of": [_require_key(c_locked), _require_key(c_on), _require_key(c_off)]}

        assembled_buffers.extend([
            {"name": "career.BADGES", "max_bytes": 31, "parts": [_require_key(c_badges), {"literal": "32"}, _require_key(c_32)]},
            {"name": "career.JOHTO_KANTO", "max_bytes": 31, "parts": [
                _require_key(c_johto), {"literal": "8"}, _require_key(c_8),
                _require_key(c_kanto), {"literal": "8"}, _require_key(c_8),
            ]},
            {"name": "career.HOENN_SINNOH", "max_bytes": 31, "parts": [
                _require_key(c_hoenn), {"literal": "8"}, _require_key(c_8),
                _require_key(c_sinnoh_badges), {"literal": "8"}, _require_key(c_8),
            ]},
            {"name": "career.TARGET", "max_bytes": 31, "parts": [_require_key(c_target), {"literal": "99"}]},
            {"name": "career.QUALIFICATIONS", "max_bytes": 31, "parts": [_require_key(c_quals), {"literal": "3"}, _require_key(c_3)]},
            {"name": "career.EARNED", "max_bytes": 31, "parts": [
                _require_key(c_red), c_status,
                _require_key(c_hoenn2), c_status,
                _require_key(c_sinnoh_earned), c_status,
            ]},
            {"name": "career.WORLD_TITLES", "max_bytes": 31, "parts": [_require_key(c_titles), {"literal": "255"}]},
            {"name": "career.EXP_SHARE", "max_bytes": 31, "parts": [_require_key(c_exp), c_exp_val]},
        ])

    if missing_keys:
        raise ValueError(
            f"Unresolved ui_horizon assembled-buffer/world-map rule key(s): {', '.join(dict.fromkeys(missing_keys))}"
        )

    meta: dict[str, list[dict]] = {}
    if assembled_buffers:
        meta["assembled_buffers"] = assembled_buffers
    if world_map_rows:
        meta["world_map_rows"] = world_map_rows
    return meta


def extract_all(tree: Path, *, lang: str = "en") -> list[ExtractedSpan]:
    """Extract all translatable spans across all 19 buckets deterministically."""
    defines, known_undefined = load_pp_defines(tree, lang=lang)
    spans: list[ExtractedSpan] = []
    spans.extend(extract_bucket1(tree, defines=defines, known_undefined=known_undefined))
    spans.extend(extract_bucket2(tree, defines=defines, known_undefined=known_undefined))
    spans.extend(extract_buckets_3_and_4(tree, defines=defines, known_undefined=known_undefined))
    return spans


def write_catalogs(tree: Path, out_dir: Path, *, lang: str = "en") -> dict:
    """Extract and write all 19 bucket JSON catalogs + manifest.json to out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    spans = extract_all(tree, lang=lang)
    by_bucket: dict[str, dict[str, dict]] = {name: {} for name, _ in BUCKETS}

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
        payload: dict = {
            "schema_version": 1,
            "lang": lang,
            "bucket": bucket_name,
            "group": group_name,
            "count": len(entries),
            "entries": entries,
        }
        if bucket_name == "ui_horizon":
            payload.update(build_ui_horizon_metadata(entries))
        (out_dir / f"{bucket_name}.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    manifest = {
        "schema_version": 1,
        "lang": lang,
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
    parser.add_argument("--lang", default="en", help="Target language for preprocessor branch evaluation (default: en)")
    args = parser.parse_args(argv)

    if not args.tree.is_dir():
        print(f"l10n_extract: missing source tree {args.tree}", file=sys.stderr)
        return 1
    manifest = write_catalogs(args.tree, args.output, lang=args.lang)
    print(f"Extracted {manifest['total_keys']:,} keys ({manifest['lang']}) across {len(BUCKETS)} catalogs into {args.output}")
    for group_name, total in manifest["groups"].items():
        print(f"  {group_name}: {total:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
