#!/usr/bin/env python3
"""Automated localization linter for Pokémon Horizon GBA catalogs.

Validates:
  1. Every character maps cleanly in charmap.txt (including '„' at 0x18).
  2. Multi-font pixel-width ceilings per UI container using src/fonts.c tables.
  3. Struct byte caps (Species, Category, Move, Ability, Item, Type, Trainer, World Map/Career).
  4. Exact placeholder & control-code multiset parity ({PLAYER}, {STR_VAR_*}, {B_*}, {COLOR ...}, {PAUSE ...}, $).
  5. Optional glossary consistency against l10n/<lang>/glossary.json.
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]

FONT_TABLES = {
    "FONT_NORMAL": "gFontNormalLatinGlyphWidths",
    "FONT_SMALL": "gFontSmallLatinGlyphWidths",
    "FONT_SHORT": "gFontShortLatinGlyphWidths",
    "FONT_SHORT_NARROW": "gFontShortNarrowLatinGlyphWidths",
    "FONT_NARROW": "gFontNarrowLatinGlyphWidths",
    "FONT_NARROWER": "gFontNarrowerLatinGlyphWidths",
    "FONT_SMALL_NARROW": "gFontSmallNarrowLatinGlyphWidths",
    "FONT_SMALL_NARROWER": "gFontSmallNarrowerLatinGlyphWidths",
    "FONT_SHORT_NARROWER": "gFontShortNarrowerLatinGlyphWidths",
}

# Container -> (font_name, max_px_per_line)
CONTAINER_PIXEL_LIMITS: dict[str, tuple[str, int]] = {
    "dialogue": ("FONT_NORMAL", 208),
    "battle_message": ("FONT_NORMAL", 208),
    "pokedex_desc": ("FONT_NORMAL", 216),
    "move_desc": ("FONT_NORMAL", 208),
    "ability_desc": ("FONT_NORMAL", 208),
    "item_desc": ("FONT_NORMAL", 208),
    "mapsec": ("FONT_SHORT_NARROW", 104),
    "regional_banner": ("FONT_SHORT_NARROW", 54),
    "career_label": ("FONT_NORMAL", 96),
    "career_value": ("FONT_NORMAL", 60),
    "career_header": ("FONT_SMALL", 111),
    "career_hint": ("FONT_SMALL", 216),
    "world_map_row": ("FONT_NORMAL", 218),
    "world_map_left": ("FONT_NORMAL", 218),
    "world_map_right": ("FONT_SMALL", 218),
}

# Container -> max encoded GBA bytes (excluding trailing 0xFF EOS)
CONTAINER_BYTE_CAPS: dict[str, int] = {
    "species_name": 10,
    "species_category": 12,
    "move_name": 16,
    "ability_name": 16,
    "item_name": 20,
    "type_name": 8,
    "trainer_name": 10,
    "world_map_line": 31,
    "career_line": 31,
}

# Non-printable control tags that take 0 horizontal pixels.
ZERO_WIDTH_PREFIXES = (
    "COLOR ",
    "HIGHLIGHT ",
    "SHADOW ",
    "COLOR_HIGHLIGHT_SHADOW ",
    "PALETTE ",
    "FONT_",
    "FONT ",
    "PAUSE ",
    "PAUSE_UNTIL_PRESS",
    "WAIT_SE",
    "PLAY_BGM ",
    "PLAY_SE ",
    "PLAY_FANFARE ",
    "ESCAPE ",
    "SHIFT_RIGHT ",
    "SHIFT_DOWN ",
    "FILL_WINDOW",
    "TEXT_SPEED ",
    "MUSIC ",
    "PAUSE_MUSIC",
    "RESUME_MUSIC",
    "DYNAMIC ",
    "NO_HIGHLIGHT",
    "JPN",
    "ENG",
)

# Conservative pixel bounds for runtime-expanded placeholders.
PLACEHOLDER_PIXEL_WIDTHS: dict[str, int] = {
    "PKMN": 11,
    "PK": 6,
    "LV": 10,
    "POKEBLOCK": 36,
    "PLAYER": 42,
    "RIVAL": 42,
    "REGION": 36,
    "STR_VAR_1": 60,
    "STR_VAR_2": 60,
    "STR_VAR_3": 60,
    "KUN": 0,
    "CHAN": 0,
    "VERSION": 42,
    "AQUA": 24,
    "MAGMA": 30,
    "ARCHIE": 36,
    "MAXIE": 30,
    "KYOGRE": 36,
    "GROUDON": 42,
}

# Byte lengths in compiled GBA string encoding for known multi-byte tokens.
TOKEN_BYTE_LENGTHS: dict[str, int] = {
    "PKMN": 2,
    "PK": 1,
    "LV": 1,
    "POKEBLOCK": 5,
    "PLAYER": 2,
    "RIVAL": 2,
    "STR_VAR_1": 2,
    "STR_VAR_2": 2,
    "STR_VAR_3": 2,
    "SUPER_ER": 1,
    "SUPER_E": 1,
    "SUPER_RE": 1,
    "UP_ARROW": 1,
    "DOWN_ARROW": 1,
    "LEFT_ARROW": 1,
    "RIGHT_ARROW": 1,
    "NBSP": 1,
    "ZWS": 1,
}

# Known non-control button / icon glyphs (~12 px wide).
ICON_TOKEN_RE = re.compile(
    r"^(?:[ABLR]_BUTTON|START_BUTTON|SELECT_BUTTON|DPAD_\w+|EMOJI_\w+|EXTRA_SYMBOL_\w+|"
    r"UP_ARROW|DOWN_ARROW|LEFT_ARROW|RIGHT_ARROW|PLUS|LV|SUPER_\w+|UNK_SPACER|NBSP|ZWS|"
    r"CIRCLE_DOT|BIG_MULT_X|V_D_ARROW|TRIPLE_DOT|HYPHEN|UNDERSCORE)$"
)

TOKEN_RE = re.compile(r"(\{[^{}]+\}|\\(?:[nlp\"\\])|\$|.)")


@dataclass(frozen=True)
class LintIssue:
    severity: str  # "error" or "warning"
    code: str
    key: str
    message: str


@dataclass
class FontEnv:
    charmap: dict[str, int]
    named_tokens: set[str]
    widths: dict[str, list[int]]

    def glyph_width(self, font: str, char: str) -> int:
        return self.widths[font][self.charmap[char]]


def load_font_env(tree: Path) -> FontEnv:
    """Parse charmap.txt and all Latin width arrays from src/fonts.c."""
    charmap_text = (tree / "charmap.txt").read_text(encoding="utf-8")
    charmap: dict[str, int] = {}
    for raw_char, raw_hex in re.findall(r"^('(?:[^'\\]|\\.)')\s*=\s*([0-9A-Fa-f]{2})\s*(?:@.*)?$", charmap_text, re.M):
        if raw_char in (r"'\n'", r"'\l'", r"'\p'"):
            continue
        charmap[ast.literal_eval(raw_char)] = int(raw_hex, 16)
    named_tokens = set(re.findall(r"^([A-Z][A-Z0-9_]*)\s*=", charmap_text, re.M))

    fonts_text = (tree / "src/fonts.c").read_text(encoding="utf-8")
    widths: dict[str, list[int]] = {}
    for font_name, symbol in FONT_TABLES.items():
        match = re.search(rf"{symbol}\[\]\s*=\s*\{{([^}}]+)\}}", fonts_text)
        if not match:
            raise ValueError(f"Missing width table {symbol} in {tree / 'src/fonts.c'}")
        widths[font_name] = [int(v) for v in re.findall(r"\d+", match.group(1))]
    return FontEnv(charmap=charmap, named_tokens=named_tokens, widths=widths)


def extract_placeholders(text: str) -> Counter[str]:
    """Return multiset of placeholders, control codes, and '$' terminators."""
    counts: Counter[str] = Counter()
    for token in re.findall(r"\{[^{}]+\}", text):
        inner = token[1:-1]
        # Skip layout spacing directives like {CLEAR 6} when comparing pure prose placeholders?
        # Keep all control codes & placeholders so parity is strictly verified.
        counts[token] += 1
        _ = inner
    if text.endswith("$"):
        counts["$"] += 1
    elif "$" in text:
        counts["$"] += text.count("$")
    return counts


def validate_charmap(text: str, env: FontEnv) -> list[str]:
    """Return list of unmapped characters/tokens in text."""
    unmapped: list[str] = []
    # Strip trailing/inline $ terminator and escape sequences (\n, \l, \p, \", \\).
    for match in TOKEN_RE.finditer(text):
        tok = match.group(1)
        if tok == "$" or tok in (r"\n", r"\l", r"\p", r"\\", r"\""):
            continue
        if tok.startswith("{") and tok.endswith("}"):
            inner = tok[1:-1]
            if (inner in env.named_tokens
                    or inner in PLACEHOLDER_PIXEL_WIDTHS
                    or inner.startswith("B_")
                    or inner.startswith("CLEAR ")
                    or inner.startswith("CLEAR_TO ")
                    or inner.startswith(ZERO_WIDTH_PREFIXES)
                    or ICON_TOKEN_RE.match(inner)):
                continue
            # Also allow valid hex/macro control codes like {STR_VAR_1} or {COLOR RED}
            head = inner.split()[0]
            if head in env.named_tokens:
                continue
            unmapped.append(tok)
            continue
        if tok == "\n":
            continue
        if tok not in env.charmap:
            unmapped.append(tok)
    return unmapped


def encoded_byte_length(text: str, env: FontEnv) -> int:
    """Estimate compiled GBA byte length excluding the trailing 0xFF EOS."""
    stripped = text[:-1] if text.endswith("$") else text
    total = 0
    for match in TOKEN_RE.finditer(stripped):
        tok = match.group(1)
        if tok in (r"\n", r"\l", r"\p"):
            total += 1
        elif tok in (r"\"", r"\\"):
            total += 1
        elif tok.startswith("{") and tok.endswith("}"):
            inner = tok[1:-1]
            if inner in TOKEN_BYTE_LENGTHS:
                total += TOKEN_BYTE_LENGTHS[inner]
            elif inner.startswith("B_"):
                total += 2
            elif inner.startswith(ZERO_WIDTH_PREFIXES) or inner.startswith(("CLEAR ", "CLEAR_TO ")):
                total += 3
            else:
                total += 2
        elif tok == "$":
            continue
        else:
            total += 1
    return total


def measure_line_px(line: str, font: str, env: FontEnv) -> int:
    """Measure rendered pixel width of a single line in the given GBA font."""
    table = env.widths[font]
    x = 0
    for match in TOKEN_RE.finditer(line):
        tok = match.group(1)
        if tok in ("$", r"\n", r"\l", r"\p", "\n"):
            continue
        if tok.startswith("{") and tok.endswith("}"):
            inner = tok[1:-1]
            if inner.startswith("CLEAR "):
                try:
                    x += int(inner.split()[1])
                except (IndexError, ValueError):
                    pass
            elif inner.startswith("CLEAR_TO "):
                try:
                    x = max(x, int(inner.split()[1]))
                except (IndexError, ValueError):
                    pass
            elif inner.startswith(ZERO_WIDTH_PREFIXES):
                continue
            elif inner in PLACEHOLDER_PIXEL_WIDTHS:
                # Scale conservative placeholder width proportionally to font's 'W' width.
                if inner in ("PKMN", "PK", "LV", "POKEBLOCK"):
                    x += PLACEHOLDER_PIXEL_WIDTHS[inner]
                else:
                    w_px = table[env.charmap["W"]]
                    base_w = env.widths["FONT_NORMAL"][env.charmap["W"]] or 6
                    x += (PLACEHOLDER_PIXEL_WIDTHS[inner] * w_px + base_w - 1) // base_w
            elif inner.startswith("B_"):
                # Battle placeholders (mon/move/trainer/item names): conservative 10 chars.
                x += 10 * table[env.charmap["W"]]
            elif ICON_TOKEN_RE.match(inner):
                x += 12
            continue
        if tok in (r"\"", r"\\"):
            ch = tok[1]
            if ch in env.charmap:
                x += table[env.charmap[ch]]
            continue
        if tok in env.charmap:
            x += table[env.charmap[tok]]
    return x


def measure_max_line_px(text: str, font: str, env: FontEnv) -> tuple[int, str]:
    """Return (max_px, widest_line) across all lines split by \\n, \\l, \\p."""
    stripped = text[:-1] if text.endswith("$") else text
    lines = re.split(r"\\[nlp]|\n", stripped)
    widest_px = 0
    widest_line = ""
    for line in lines:
        w = measure_line_px(line, font, env)
        if w > widest_px:
            widest_px = w
            widest_line = line
    return widest_px, widest_line


def load_glossary_terms(glossary_path: Path) -> dict[str, str]:
    """Flatten glossary.json into an {en_term: target_term} dict for drift checks."""
    data = json.loads(glossary_path.read_text(encoding="utf-8"))
    flat: dict[str, str] = {}
    for section_key, value in data.items():
        if section_key in ("schema_version", "lang", "notes", "style"):
            continue
        if isinstance(value, dict):
            for k, v in value.items():
                if isinstance(v, str) and k and v:
                    flat[k] = v
                elif isinstance(v, dict) and isinstance(v.get("de"), str):
                    flat[k] = v["de"]
    return flat


def check_glossary_consistency(
    key: str,
    en_text: str,
    tr_text: str,
    glossary: dict[str, str],
) -> list[LintIssue]:
    """Flag untranslated English glossary terms that appear in both EN and target text."""
    issues: list[LintIssue] = []
    for en_term, tr_term in glossary.items():
        if len(en_term) < 4 or en_term.lower() == tr_term.lower():
            continue
        if re.search(rf"\b{re.escape(en_term)}\b", en_text, re.I):
            if re.search(rf"\b{re.escape(en_term)}\b", tr_text, re.I) and tr_term.lower() not in tr_text.lower():
                issues.append(LintIssue(
                    severity="warning",
                    code="glossary_drift",
                    key=key,
                    message=f"English term {en_term!r} appears untranslated (expected {tr_term!r})",
                ))
    return issues


def lint_entry(
    key: str,
    entry: dict,
    env: FontEnv,
    *,
    glossary: dict[str, str] | None = None,
    check_source: bool = False,
) -> list[LintIssue]:
    """Lint a single catalog entry."""
    issues: list[LintIssue] = []
    en_text = entry.get("en", "")
    tr_text = entry.get("tr")
    if tr_text is None:
        if not check_source:
            return issues
        text = en_text
    else:
        text = tr_text

    if not isinstance(text, str):
        return [LintIssue("error", "invalid_type", key, f"Expected string value, got {type(text).__name__}")]

    # 1. Charmap validation
    unmapped = validate_charmap(text, env)
    if unmapped:
        issues.append(LintIssue(
            "error",
            "unmapped_char",
            key,
            f"Unmapped character(s) not in charmap.txt: {sorted(set(unmapped))}",
        ))

    # 2. Placeholder & terminator parity (only when comparing translation vs source EN)
    if tr_text is not None and isinstance(en_text, str) and en_text:
        en_ph = extract_placeholders(en_text)
        tr_ph = extract_placeholders(tr_text)
        if en_ph != tr_ph:
            missing = list((en_ph - tr_ph).elements())
            extra = list((tr_ph - en_ph).elements())
            issues.append(LintIssue(
                "error",
                "placeholder_mismatch",
                key,
                f"Placeholder/control mismatch: missing={missing}, extra={extra}",
            ))

    # 3. Container pixel width check
    container = entry.get("container", "")
    explicit_max_px = entry.get("max_px")
    explicit_font = entry.get("font")
    if explicit_max_px is not None:
        font = explicit_font or CONTAINER_PIXEL_LIMITS.get(container, ("FONT_NORMAL", 208))[0]
        max_px = int(explicit_max_px)
    elif container in CONTAINER_PIXEL_LIMITS:
        font, max_px = CONTAINER_PIXEL_LIMITS[container]
    else:
        font, max_px = None, None

    if font is not None and max_px is not None and not unmapped:
        measured, widest = measure_max_line_px(text, font, env)
        if measured > max_px:
            issues.append(LintIssue(
                "error",
                "pixel_overflow",
                key,
                f"{container or font}: {measured} px > {max_px} px limit on {widest!r}",
            ))

    # 4. Struct byte cap check
    explicit_max_bytes = entry.get("max_bytes")
    max_bytes = int(explicit_max_bytes) if explicit_max_bytes is not None else CONTAINER_BYTE_CAPS.get(container)
    if max_bytes is not None:
        byte_len = encoded_byte_length(text, env)
        if byte_len > max_bytes:
            issues.append(LintIssue(
                "error",
                "byte_overflow",
                key,
                f"{container}: {byte_len} B > {max_bytes} B struct cap ({text!r})",
            ))

    # 5. Optional glossary consistency
    if glossary and tr_text is not None and en_text:
        issues.extend(check_glossary_consistency(key, en_text, tr_text, glossary))

    return issues


def lint_world_map_pairs(
    pairs: Iterable[tuple[str, str, str]],
    env: FontEnv,
    *,
    left_font: str = "FONT_NORMAL",
    right_font: str = "FONT_SMALL",
    gap_px: int = 6,
    max_px: int = 218,
) -> list[LintIssue]:
    """Verify combined left + right World Map status rows satisfy width(left)+width(right)+6 <= 218 px."""
    issues: list[LintIssue] = []
    for label, left_text, right_text in pairs:
        lw = measure_line_px(left_text, left_font, env)
        rw = measure_line_px(right_text, right_font, env)
        total = lw + rw + gap_px
        if total > max_px:
            issues.append(LintIssue(
                "error",
                "world_map_row_overflow",
                label,
                f"Combined World Map row {lw} + {rw} + {gap_px} = {total} px > {max_px} px ({left_text!r} | {right_text!r})",
            ))
    return issues


def lint_catalog_file(
    catalog_path: Path,
    env: FontEnv,
    *,
    glossary: dict[str, str] | None = None,
    check_source: bool = False,
) -> tuple[int, list[LintIssue]]:
    """Lint every entry in a JSON catalog file."""
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    entries = data.get("entries", {})
    issues: list[LintIssue] = []
    checked = 0
    for key, entry in entries.items():
        if isinstance(entry, str):
            entry = {"tr": entry}
        if not isinstance(entry, dict):
            issues.append(LintIssue("error", "invalid_entry", key, "Catalog entry must be object or string"))
            continue
        if entry.get("tr") is not None or check_source:
            checked += 1
        issues.extend(lint_entry(key, entry, env, glossary=glossary, check_source=check_source))

    # Optional combined World Map row checks embedded in catalog metadata
    wm_rows = data.get("world_map_rows", [])
    if wm_rows:
        pairs = []
        for idx, row in enumerate(wm_rows):
            left_key, right_key = row["left"], row["right"]
            left_val = entries.get(left_key, {}).get("tr") or entries.get(left_key, {}).get("en", left_key)
            right_val = entries.get(right_key, {}).get("tr") or entries.get(right_key, {}).get("en", right_key)
            pairs.append((row.get("name", f"world_map_row[{idx}]"), left_val, right_val))
        issues.extend(lint_world_map_pairs(pairs, env))

    return checked, issues


def lint_directory(
    catalog_dir: Path,
    env: FontEnv,
    *,
    glossary_path: Path | None = None,
    check_source: bool = False,
    strict_glossary: bool = False,
) -> tuple[int, list[LintIssue]]:
    """Lint all catalog JSON files in a localization directory."""
    if glossary_path is None:
        candidate = catalog_dir / "glossary.json"
        if candidate.is_file():
            glossary_path = candidate
    glossary = load_glossary_terms(glossary_path) if glossary_path and glossary_path.is_file() else None

    total_checked = 0
    all_issues: list[LintIssue] = []
    for path in sorted(catalog_dir.glob("*.json")):
        if path.name in ("glossary.json", "manifest.json"):
            continue
        checked, issues = lint_catalog_file(path, env, glossary=glossary, check_source=check_source)
        total_checked += checked
        for issue in issues:
            if strict_glossary and issue.code == "glossary_drift":
                all_issues.append(LintIssue("error", issue.code, f"{path.name}:{issue.key}", issue.message))
            else:
                all_issues.append(LintIssue(issue.severity, issue.code, f"{path.name}:{issue.key}", issue.message))
    return total_checked, all_issues


def default_engine_tree(root: Path = ROOT) -> Path:
    candidate = root / ".local/pokeemerald-expansion"
    if candidate.is_dir():
        return candidate
    raise FileNotFoundError(f"Specify --tree pointing to a prepared M5 tree (missing {candidate})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="Catalog JSON file or l10n/<lang> directory")
    parser.add_argument("--tree", type=Path, help="Prepared M5 source tree containing charmap.txt and src/fonts.c")
    parser.add_argument("--glossary", type=Path, help="Optional glossary.json path for consistency checks")
    parser.add_argument("--check-source", action="store_true", help="Lint 'en' source entries when 'tr' is absent")
    parser.add_argument("--strict-glossary", action="store_true", help="Treat glossary drift warnings as errors")
    args = parser.parse_args(argv)

    tree = args.tree or default_engine_tree()
    env = load_font_env(tree)
    if args.target.is_dir():
        checked, issues = lint_directory(
            args.target,
            env,
            glossary_path=args.glossary,
            check_source=args.check_source,
            strict_glossary=args.strict_glossary,
        )
    else:
        glossary = load_glossary_terms(args.glossary) if args.glossary and args.glossary.is_file() else None
        checked, issues = lint_catalog_file(args.target, env, glossary=glossary, check_source=args.check_source)

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]
    for issue in issues:
        print(f"[{issue.severity.upper()}] {issue.code} {issue.key}: {issue.message}", file=sys.stderr)
    print(f"L10n lint: checked {checked} entries, {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
