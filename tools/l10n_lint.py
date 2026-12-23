#!/usr/bin/env python3
"""Automated localization linter for Pokémon Horizon GBA catalogs.

Validates:
  1. Every character & escape maps cleanly in charmap.txt (including '„' at 0x18),
     rejecting raw newlines, unmapped escapes (\\", \\\\), and stray/internal '$' terminators.
  2. Multi-font pixel-width ceilings per UI container using src/fonts.c tables.
  3. Exact struct byte caps (Species, Category, Move, Ability, Item, Berry, Decor,
     Type, Trainer Class, Trainer Name, World Map/Career lines).
  4. Full assembled-buffer byte ceilings & combined World Map row pixel ceilings.
  5. Exact placeholder & control-code multiset parity.
  6. Optional glossary consistency against l10n/<lang>/glossary.json (--strict-glossary
     promotes glossary drift to errors in both directory and single-file modes).
"""

from __future__ import annotations

import argparse
import ast
from collections import Counter
from dataclasses import dataclass
import itertools
import json
from pathlib import Path
import re
import sys
from typing import Iterable

if __package__:
    from . import l10n_extract
    from .ds_to_gba import l10n_fonts_m5
else:
    import l10n_extract
    from ds_to_gba import l10n_fonts_m5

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
    "move_desc": ("FONT_NORMAL", 154),
    "ability_desc": ("FONT_NORMAL", 208),
    "item_desc": ("FONT_NORMAL", 208),
    "mapsec": ("FONT_SHORT_NARROW", 104),
    "regional_banner": ("FONT_SHORT_NARROW", 54),
    "career_label": ("FONT_NORMAL", 96),
    "career_value": ("FONT_NORMAL", 60),
    "career_header": ("FONT_SMALL", 111),
    "career_hint": ("FONT_SMALL", 216),
    # PrintCareerGuide screen coordinates, with four pixels before the
    # next field, the cup at x=112 or the inside edge at x=224.
    "guide_heading": ("FONT_NORMAL", 146 - 4 - 20),
    "guide_back": ("FONT_SMALL", 220 - 146),
    "guide_seal": ("FONT_SMALL", 220 - 36),
    "guide_ribbon": ("FONT_SMALL", 112 - 4 - 36),
    "guide_cup": ("FONT_SMALL", 220 - 132),
    "guide_footer": ("FONT_SMALL", 220 - 20),
    "world_map_row": ("FONT_NORMAL", 218),
    "world_map_left": ("FONT_NORMAL", 218),
    "world_map_right": ("FONT_SMALL", 218),
    "journal_status": ("FONT_SMALL", 218),
    "journal_next": ("FONT_SMALL", 218),
}

# Container -> exact max encoded GBA bytes (excluding trailing 0xFF EOS)
CONTAINER_BYTE_CAPS: dict[str, int] = {
    "species_name": 10,
    "species_category": 12,
    "move_name": 16,
    "ability_name": 16,
    "item_name": 20,        # include/constants/global.h:156 (ITEM_NAME_LENGTH = 20)
    "item_plural_name": 22, # include/constants/global.h:157 (ITEM_NAME_PLURAL_LENGTH = 22)
    "berry_name": 6,       # include/global.berry.h:6 (BERRY_NAME_LENGTH = 6)
    "decor_name": 15,      # include/decoration.h:52 (u8 name[16])
    "type_name": 8,
    "trainer_class": 12,   # include/data.h:152 (u8 name[13])
    "trainer_name": 10,
    "world_map_line": 31,  # include/horizon_gba_m5.h:90 (u8 title[32], detail[32])
    "career_line": 31,     # include/horizon_gba_m5.h:113 (HORIZON_M5_CAREER_LINE_LENGTH = 32)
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

# Conservative pixel bounds for runtime-expanded placeholders in FONT_NORMAL (scaled for other fonts).
PLACEHOLDER_PIXEL_WIDTHS: dict[str, int] = {
    "PKMN": 11,
    "PK": 6,
    "LV": 10,
    "POKEBLOCK": 36,
    "PLAYER": 42,                        # 7-char player name
    "RIVAL": 42,                         # 7-char rival name
    "REGION": 78,                        # "WORLD STADIUM" / "WELTSTADION" / "INDIGO-PLATEAU"
    # Generic string variables (can hold 20-char items, 16-char moves/abilities, or 104 px mapsecs)
    "STR_VAR_1": 120,
    "STR_VAR_2": 120,
    "STR_VAR_3": 120,
    "B_COPY_VAR_1": 120,
    "B_COPY_VAR_2": 120,
    "B_COPY_VAR_3": 120,
    "B_BUFF1": 120,
    "B_BUFF2": 120,
    "B_BUFF3": 120,
    # Moves (16-char max = 96 px)
    "B_CURRENT_MOVE": 96,
    "B_LAST_MOVE": 96,
    # Items (20-char max = 120 px; covers "Unremarkable Teacup" 107 px + max 20-char German items)
    "B_LAST_ITEM": 120,
    # Abilities (16-char max = 96 px; covers "Compound Eyes" 75 px + max 16-char German abilities)
    "B_LAST_ABILITY": 96,
    "B_SCR_ABILITY": 96,
    "B_SCR_ACTIVE_ABILITY": 96,
    "B_ATK_ABILITY": 96,
    "B_DEF_ABILITY": 96,
    "B_EFF_ABILITY": 96,
    # Trainer class + space + trainer name (12-char class 72 px + space 3 px + 10-char name 60 px = 135 px+)
    "B_TRAINER1_NAME_WITH_CLASS": 138,
    "B_TRAINER2_NAME_WITH_CLASS": 138,
    "B_PARTNER_NAME_WITH_CLASS": 138,
    "B_ATK_TRAINER_NAME_WITH_CLASS": 138,
    # Trainer class alone (12-char max = 72 px)
    "B_TRAINER1_CLASS": 72,
    "B_TRAINER2_CLASS": 72,
    "B_PARTNER_CLASS": 72,
    "B_ATK_TRAINER_CLASS": 72,
    # Trainer / player names
    "B_TRAINER1_NAME": 60,
    "B_TRAINER2_NAME": 60,
    "B_PARTNER_NAME": 60,
    "B_ATK_TRAINER_NAME": 60,
    "B_PLAYER_NAME": 42,
    "B_LINK_PLAYER_NAME": 42,
    "B_LINK_PARTNER_NAME": 42,
    "B_LINK_OPPONENT1_NAME": 42,
    "B_LINK_OPPONENT2_NAME": 42,
    "B_LINK_SCR_TRAINER_NAME": 42,
    # Mon name with prefix ("The opposing " 70 px + 12-char mon 72 px = 142+ px)
    "B_ATK_NAME_WITH_PREFIX": 144,
    "B_ATK_NAME_WITH_PREFIX_MON1": 144,
    "B_ATK_NAME_WITH_PREFIX2": 144,
    "B_DEF_NAME_WITH_PREFIX": 144,
    "B_DEF_NAME_WITH_PREFIX2": 144,
    "B_EFF_NAME_WITH_PREFIX": 144,
    "B_EFF_NAME_WITH_PREFIX2": 144,
    "B_SCR_NAME_WITH_PREFIX": 144,
    "B_SCR_NAME_WITH_PREFIX2": 144,
    # Mon name without prefix (12-char POKEMON_NAME_LENGTH = 72 px)
    "B_PLAYER_MON1_NAME": 72,
    "B_OPPONENT_MON1_NAME": 72,
    "B_PLAYER_MON2_NAME": 72,
    "B_OPPONENT_MON2_NAME": 72,
    "B_LINK_PLAYER_MON1_NAME": 72,
    "B_LINK_OPPONENT_MON1_NAME": 72,
    "B_LINK_PLAYER_MON2_NAME": 72,
    "B_LINK_OPPONENT_MON2_NAME": 72,
    "B_DEF_NAME": 72,
    "B_ATK_PARTNER_NAME": 72,
    "B_DEF_PARTNER_NAME": 72,
    # Battle prefixes / team descriptors / PC creator
    "B_ATK_PREFIX1": 72,
    "B_DEF_PREFIX1": 72,
    "B_ATK_PREFIX2": 72,
    "B_DEF_PREFIX2": 72,
    "B_ATK_PREFIX3": 72,
    "B_DEF_PREFIX3": 72,
    "B_ATK_TEAM1": 72,
    "B_ATK_TEAM2": 72,
    "B_DEF_TEAM1": 72,
    "B_DEF_TEAM2": 72,
    "B_EFF_TEAM1": 72,
    "B_EFF_TEAM2": 72,
    "B_PC_CREATOR_NAME": 54,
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

# Tokenize {PLACEHOLDER}, \X (any backslash escape), $, or any single char (including raw newlines!).
TOKEN_RE = re.compile(r"(\{[^{}]+\}|\\.|\\|\$|.)", re.S)

# Compact built-in Latin charmap + (FONT_NORMAL, FONT_SMALL, FONT_SHORT_NARROW) widths
# matching pokeemerald-expansion + Horizon's '„' (0x18), so bare lint works asset-free.
_BUILTIN_LATIN_SPECS: tuple[tuple[int, str, int, int, int], ...] = (
    (0x00, " ", 3, 3, 3), (0x01, "À", 6, 5, 5), (0x02, "Á", 6, 5, 5), (0x03, "Â", 6, 5, 5),
    (0x04, "Ç", 6, 5, 5), (0x05, "È", 6, 5, 5), (0x06, "É", 6, 5, 5), (0x07, "Ê", 6, 5, 5),
    (0x08, "Ë", 6, 5, 5), (0x09, "Ì", 6, 4, 4), (0x0B, "Î", 6, 4, 4), (0x0C, "Ï", 6, 4, 4),
    (0x0D, "Ò", 6, 5, 5), (0x0E, "Ó", 6, 5, 5), (0x0F, "Ô", 6, 5, 5), (0x10, "Œ", 8, 5, 8),
    (0x11, "Ù", 6, 5, 5), (0x12, "Ú", 6, 5, 5), (0x13, "Û", 6, 5, 5), (0x14, "Ñ", 6, 5, 5),
    (0x15, "ß", 6, 5, 6), (0x16, "à", 6, 5, 5), (0x17, "á", 6, 5, 5),
    (0x18, l10n_fonts_m5.GERMAN_OPEN_QUOTE, 6, 5, 6),
    (0x19, "ç", 6, 5, 5), (0x1A, "è", 6, 5, 5), (0x1B, "é", 6, 5, 5), (0x1C, "ê", 6, 5, 5),
    (0x1D, "ë", 6, 5, 5), (0x1E, "ì", 6, 4, 4), (0x20, "î", 6, 4, 4), (0x21, "ï", 6, 4, 4),
    (0x22, "ò", 6, 5, 5), (0x23, "ó", 6, 5, 5), (0x24, "ô", 6, 5, 5), (0x25, "œ", 8, 6, 8),
    (0x26, "ù", 6, 5, 5), (0x27, "ú", 6, 5, 5), (0x28, "û", 6, 5, 5), (0x29, "ñ", 6, 5, 5),
    (0x2A, "º", 6, 5, 6), (0x2B, "ª", 6, 5, 6), (0x2D, "&", 7, 7, 6), (0x2E, "+", 6, 8, 6),
    (0x35, "=", 8, 8, 8), (0x36, ";", 3, 7, 5), (0x39, "~", 3, 3, 3), (0x51, "¿", 6, 5, 6),
    (0x52, "¡", 4, 5, 6), (0x5A, "Í", 6, 4, 6), (0x5B, "%", 6, 7, 8), (0x5C, "(", 4, 5, 5),
    (0x5D, ")", 4, 5, 5), (0x68, "â", 6, 5, 5), (0x6F, "í", 6, 4, 6), (0x85, "<", 6, 7, 8),
    (0x86, ">", 6, 7, 8), (0xA1, "0", 6, 5, 5), (0xA2, "1", 6, 5, 5), (0xA3, "2", 6, 5, 5),
    (0xA4, "3", 6, 5, 5), (0xA5, "4", 6, 5, 5), (0xA6, "5", 6, 5, 5), (0xA7, "6", 6, 5, 5),
    (0xA8, "7", 6, 5, 5), (0xA9, "8", 6, 5, 5), (0xAA, "9", 6, 5, 5), (0xAB, "!", 4, 4, 6),
    (0xAC, "?", 6, 5, 6), (0xAD, ".", 3, 5, 5), (0xAE, "-", 6, 5, 5), (0xAF, "·", 3, 5, 5),
    (0xB0, "…", 6, 5, 6), (0xB1, "“", 6, 5, 6), (0xB2, "”", 6, 5, 6), (0xB3, "‘", 3, 5, 3),
    (0xB4, "’", 3, 5, 3), (0xB4, "'", 3, 5, 3), (0xB5, "♂", 6, 5, 6), (0xB6, "♀", 6, 5, 6),
    (0xB7, "¥", 6, 8, 8), (0xB8, ",", 3, 5, 5), (0xB9, "×", 7, 8, 9), (0xBA, "/", 6, 5, 6),
    (0xBB, "A", 6, 5, 5), (0xBC, "B", 6, 5, 5), (0xBD, "C", 6, 5, 5), (0xBE, "D", 6, 5, 5),
    (0xBF, "E", 6, 5, 5), (0xC0, "F", 6, 5, 5), (0xC1, "G", 6, 5, 5), (0xC2, "H", 6, 5, 5),
    (0xC3, "I", 6, 4, 4), (0xC4, "J", 6, 5, 5), (0xC5, "K", 6, 5, 5), (0xC6, "L", 6, 5, 5),
    (0xC7, "M", 6, 5, 5), (0xC8, "N", 6, 5, 5), (0xC9, "O", 6, 5, 5), (0xCA, "P", 6, 5, 5),
    (0xCB, "Q", 6, 5, 5), (0xCC, "R", 6, 5, 5), (0xCD, "S", 6, 5, 5), (0xCE, "T", 6, 4, 4),
    (0xCF, "U", 6, 5, 5), (0xD0, "V", 6, 5, 5), (0xD1, "W", 6, 5, 5), (0xD2, "X", 6, 5, 4),
    (0xD3, "Y", 6, 4, 4), (0xD4, "Z", 6, 5, 5), (0xD5, "a", 6, 5, 5), (0xD6, "b", 6, 5, 5),
    (0xD7, "c", 6, 5, 5), (0xD8, "d", 6, 5, 5), (0xD9, "e", 6, 5, 5), (0xDA, "f", 6, 5, 5),
    (0xDB, "g", 6, 5, 5), (0xDC, "h", 6, 5, 5), (0xDD, "i", 4, 4, 4), (0xDE, "j", 5, 5, 5),
    (0xDF, "k", 6, 5, 5), (0xE0, "l", 4, 5, 4), (0xE1, "m", 6, 5, 6), (0xE2, "n", 6, 5, 5),
    (0xE3, "o", 6, 5, 5), (0xE4, "p", 6, 5, 5), (0xE5, "q", 6, 5, 5), (0xE6, "r", 5, 5, 5),
    (0xE7, "s", 6, 5, 5), (0xE8, "t", 6, 5, 4), (0xE9, "u", 6, 5, 5), (0xEA, "v", 6, 5, 5),
    (0xEB, "w", 6, 5, 6), (0xEC, "x", 6, 5, 4), (0xED, "y", 6, 5, 5), (0xEE, "z", 6, 5, 5),
    (0xEF, "▶", 8, 8, 8), (0xF0, ":", 3, 7, 5), (0xF1, "Ä", 6, 5, 5), (0xF2, "Ö", 6, 5, 5),
    (0xF3, "Ü", 6, 5, 5), (0xF4, "ä", 6, 5, 5), (0xF5, "ö", 6, 5, 5), (0xF6, "ü", 6, 5, 5),
    (0xFF, "$", 3, 3, 3),
)

_BUILTIN_NAMED_TOKENS: frozenset[str] = frozenset({
    "PLAYER", "RIVAL", "STR_VAR_1", "STR_VAR_2", "STR_VAR_3", "PKMN", "PK", "LV",
    "LV_2", "ID", "NO", "PP", "POKEBLOCK", "REGION", "KUN", "CHAN", "VERSION",
    "AQUA", "MAGMA", "ARCHIE", "MAXIE", "KYOGRE", "GROUDON", "COLOR", "BACKGROUND",
    "TEXT_COLORS", "HIGHLIGHT", "SHADOW", "PAUSE", "PAUSE_UNTIL_PRESS", "CLEAR",
    "CLEAR_TO", "PLAY_BGM", "PLAY_SE", "WAIT_SE", "MUS_LEVEL_UP",
    "MUS_RG_ENCOUNTER_GYM_LEADER", "ACCENT", "CIRCLE_1", "CIRCLE_2", "CIRCLE_3",
    "CIRCLE_HOLLOW", "STAR", "TRIANGLE", "TRIANGLE_UPSIDE_DOWN", "UP_ARROW_2",
    "A_BUTTON", "B_BUTTON", "L_BUTTON", "R_BUTTON", "START_BUTTON", "SELECT_BUTTON",
})

# Standard Gen III charmap.txt non-Latin glyphs (Kana + full-width punctuation + '_')
# needed for asset-free linting of upstream gJPText_* and menu strings without .local/.
_BUILTIN_EXTRA_CHARMAP: tuple[tuple[int, str], ...] = (
    (0x00, "\u3000"),
    (0x01, "あ"), (0x02, "い"), (0x03, "う"), (0x04, "え"), (0x05, "お"),
    (0x06, "か"), (0x07, "き"), (0x08, "く"), (0x09, "け"), (0x0A, "こ"),
    (0x0B, "さ"), (0x0C, "し"), (0x0D, "す"), (0x0E, "せ"), (0x0F, "そ"),
    (0x10, "た"), (0x11, "ち"), (0x12, "つ"), (0x13, "て"), (0x14, "と"),
    (0x15, "な"), (0x16, "に"), (0x17, "ぬ"), (0x18, "ね"), (0x19, "の"),
    (0x1A, "は"), (0x1B, "ひ"), (0x1C, "ふ"), (0x1D, "へ"), (0x1E, "ほ"),
    (0x1F, "ま"), (0x20, "み"), (0x21, "む"), (0x22, "め"), (0x23, "も"),
    (0x24, "や"), (0x25, "ゆ"), (0x26, "よ"), (0x27, "ら"), (0x28, "り"),
    (0x29, "る"), (0x2A, "れ"), (0x2B, "ろ"), (0x2C, "わ"), (0x2D, "を"),
    (0x2E, "ん"), (0x2F, "ぁ"), (0x30, "ぃ"), (0x31, "ぅ"), (0x32, "ぇ"),
    (0x33, "ぉ"), (0x34, "ゃ"), (0x35, "ゅ"), (0x36, "ょ"), (0x37, "が"),
    (0x38, "ぎ"), (0x39, "ぐ"), (0x3A, "げ"), (0x3B, "ご"), (0x3C, "ざ"),
    (0x3D, "じ"), (0x3E, "ず"), (0x3F, "ぜ"), (0x40, "ぞ"), (0x41, "だ"),
    (0x42, "ぢ"), (0x43, "づ"), (0x44, "で"), (0x45, "ど"), (0x46, "ば"),
    (0x47, "び"), (0x48, "ぶ"), (0x49, "べ"), (0x4A, "ぼ"), (0x4B, "ぱ"),
    (0x4C, "ぴ"), (0x4D, "ぷ"), (0x4E, "ぺ"), (0x4F, "ぽ"), (0x50, "っ"),
    (0x51, "ア"), (0x52, "イ"), (0x53, "ウ"), (0x54, "エ"), (0x55, "オ"),
    (0x56, "カ"), (0x57, "キ"), (0x58, "ク"), (0x59, "ケ"), (0x5A, "コ"),
    (0x5B, "サ"), (0x5C, "シ"), (0x5D, "ス"), (0x5E, "セ"), (0x5F, "ソ"),
    (0x60, "タ"), (0x61, "チ"), (0x62, "ツ"), (0x63, "テ"), (0x64, "ト"),
    (0x65, "ナ"), (0x66, "ニ"), (0x67, "ヌ"), (0x68, "ネ"), (0x69, "ノ"),
    (0x6A, "ハ"), (0x6B, "ヒ"), (0x6C, "フ"), (0x6D, "ヘ"), (0x6E, "ホ"),
    (0x6F, "マ"), (0x70, "ミ"), (0x71, "ム"), (0x72, "メ"), (0x73, "モ"),
    (0x74, "ヤ"), (0x75, "ユ"), (0x76, "ヨ"), (0x77, "ラ"), (0x78, "リ"),
    (0x79, "ル"), (0x7A, "レ"), (0x7B, "ロ"), (0x7C, "ワ"), (0x7D, "ヲ"),
    (0x7E, "ン"), (0x7F, "ァ"), (0x80, "ィ"), (0x81, "ゥ"), (0x82, "ェ"),
    (0x83, "ォ"), (0x84, "ャ"), (0x85, "ュ"), (0x86, "ョ"), (0x87, "ガ"),
    (0x88, "ギ"), (0x89, "グ"), (0x8A, "ゲ"), (0x8B, "ゴ"), (0x8C, "ザ"),
    (0x8D, "ジ"), (0x8E, "ズ"), (0x8F, "ゼ"), (0x90, "ゾ"), (0x91, "ダ"),
    (0x92, "ヂ"), (0x93, "ヅ"), (0x94, "デ"), (0x95, "ド"), (0x96, "バ"),
    (0x97, "ビ"), (0x98, "ブ"), (0x99, "ベ"), (0x9A, "ボ"), (0x9B, "パ"),
    (0x9C, "ピ"), (0x9D, "プ"), (0x9E, "ペ"), (0x9F, "ポ"), (0xA0, "ッ"),
    (0xAB, "！"), (0xAC, "？"), (0xAE, "_"), (0xAE, "ー"),
)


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


def default_font_env() -> FontEnv:
    """Return a built-in Latin FontEnv (including '„' at 0x18) when no engine tree is present."""
    charmap: dict[str, int] = {ch: code for code, ch in _BUILTIN_EXTRA_CHARMAP}
    w_normal = [6] * 256
    w_small = [5] * 256
    w_short_narrow = [5] * 256
    for code, ch, wn, ws, wsn in _BUILTIN_LATIN_SPECS:
        charmap[ch] = code
        w_normal[code] = wn
        w_small[code] = ws
        w_short_narrow[code] = wsn
    widths = {
        "FONT_NORMAL": list(w_normal),
        "FONT_SMALL": list(w_small),
        "FONT_SHORT": list(w_normal),
        "FONT_SHORT_NARROW": list(w_short_narrow),
        "FONT_NARROW": list(w_small),
        "FONT_NARROWER": [max(1, v - 1) for v in w_small],
        "FONT_SMALL_NARROW": list(w_small),
        "FONT_SMALL_NARROWER": [max(1, v - 1) for v in w_small],
        "FONT_SHORT_NARROWER": [max(1, v - 1) for v in w_short_narrow],
    }
    return FontEnv(charmap=charmap, named_tokens=set(_BUILTIN_NAMED_TOKENS), widths=widths)


def load_font_env(tree: Path) -> FontEnv:
    """Parse charmap.txt and all Latin width arrays from src/fonts.c.

    Automatically injects Horizon's German low double quote ('„' at 0x18, width copied
    from 0xB2 per l10n_fonts_m5.py) when reading an unpatched upstream tree.
    """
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

    # Ensure '„' (0x18) is known even when linting against an unpatched upstream tree.
    q_char = l10n_fonts_m5.GERMAN_OPEN_QUOTE
    q_code = l10n_fonts_m5.GERMAN_OPEN_QUOTE_CODE
    close_code = l10n_fonts_m5.CLOSE_QUOTE_CODE
    if q_char not in charmap:
        charmap[q_char] = q_code
        for table in widths.values():
            if len(table) > close_code:
                table[q_code] = table[close_code]

    return FontEnv(charmap=charmap, named_tokens=named_tokens, widths=widths)


# Keyed English-only ligature glyph substitutions (e.g. exact leading {PP} -> AP on summary PP layout).
KEYED_GLYPH_SUBSTITUTIONS: dict[str, tuple[str, str]] = {
    "c_sym:src/pokemon_summary_screen.c:sMovesPPLayout": ("{PP}", "AP"),
}

# Context-scoped placeholder width overrides for battle strings whose generic
# buffer ({B_BUFF1}/{B_BUFF2}) is populated via B_BUFF_MON_NICK_WITH_PREFIX
# ("Gegnerisches " 72 px + 12-char nickname 72 px = 144 px).
KEYED_PLACEHOLDER_WIDTH_OVERRIDES: dict[str, dict[str, int]] = {
    "c_inline:src/battle_message.c:STRINGID_COUNT:135": {"B_BUFF1": 144},
    "c_sym:src/battle_message.c:gText_PkmnsXPreventsSwitching": {"B_BUFF1": 144, "B_BUFF2": 144},
}


def extract_placeholders(text: str) -> Counter[str]:
    """Return exact multiset of placeholders, control codes, and '$' terminators."""
    counts: Counter[str] = Counter()
    for token in re.findall(r"\{[^{}]+\}", text):
        counts[token] += 1
    if "$" in text:
        counts["$"] += text.count("$")
    return counts


def validate_charmap(text: str, env: FontEnv) -> list[str]:
    """Return list of unmapped characters/escapes/tokens in text.

    Strictly rejects raw newlines/tabs, unmapped backslash escapes (\\", \\\\, etc.),
    and unmapped characters not present in charmap.txt.
    """
    unmapped: list[str] = []
    for match in TOKEN_RE.finditer(text):
        tok = match.group(1)
        if tok == "$":
            continue
        if tok in (r"\n", r"\l", r"\p"):
            continue
        if tok.startswith("\\"):
            # GBA charmap.txt ONLY maps \n, \l, \p; reject \", \\, \t, trailing \, etc.
            unmapped.append(tok)
            continue
        if tok in ("\n", "\r", "\t"):
            unmapped.append(repr(tok))
            continue
        if tok.startswith("{") and tok.endswith("}"):
            inner = tok[1:-1]
            if (inner in env.named_tokens
                    or inner in PLACEHOLDER_PIXEL_WIDTHS
                    or inner.startswith("B_")
                    or inner.startswith("CLEAR ")
                    or inner.startswith("CLEAR_TO ")
                    or inner.startswith(ZERO_WIDTH_PREFIXES)
                    or ICON_TOKEN_RE.match(inner)
                    or re.fullmatch(r"(?:0[xX])?[0-9A-Fa-f]{2}", inner)):
                continue
            head = inner.split()[0]
            if head in env.named_tokens:
                continue
            unmapped.append(tok)
            continue
        if tok not in env.charmap:
            unmapped.append(tok)
    return unmapped


def validate_terminators(key: str, text: str, *, kind: str = "", en_text: str = "") -> list[LintIssue]:
    """Enforce exact '$' EOS placement for ASM .string vs C/JSON/party strings."""
    issues: list[LintIssue] = []
    is_inc = kind == "inc_string" or (not kind and en_text.endswith("$"))
    if is_inc:
        if (kind == "inc_string" or en_text.endswith("$")) and not text.endswith("$"):
            issues.append(LintIssue(
                "error",
                "terminator_error",
                key,
                f"ASM .string must end with '$' terminator: {text!r}",
            ))
        if "$" in text[:-1]:
            issues.append(LintIssue(
                "error",
                "terminator_error",
                key,
                f"Internal '$' terminator before end of ASM .string truncates compiled output: {text!r}",
            ))
    else:
        # C macros, JSON mapsec, and .party names auto-append 0xFF; forbid stray '$' unless in source.
        if "$" in text and "$" not in en_text:
            issues.append(LintIssue(
                "error",
                "terminator_error",
                key,
                f"Stray '$' terminator in {kind or 'C'} string (not present in source): {text!r}",
            ))
    return issues


def encoded_byte_length(text: str, env: FontEnv) -> int:
    """Estimate compiled GBA byte length excluding the trailing 0xFF EOS."""
    stripped = text[:-1] if text.endswith("$") else text
    total = 0
    for match in TOKEN_RE.finditer(stripped):
        tok = match.group(1)
        if tok in (r"\n", r"\l", r"\p"):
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
            total += 1
        else:
            total += 1
    return total


def measure_line_px(
    line: str,
    font: str,
    env: FontEnv,
    placeholder_overrides: dict[str, int] | None = None,
) -> int:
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
            elif placeholder_overrides and inner in placeholder_overrides:
                w_px = table[env.charmap["W"]]
                base_w = env.widths["FONT_NORMAL"][env.charmap["W"]] or 6
                x += (placeholder_overrides[inner] * w_px + base_w - 1) // base_w
            elif inner in PLACEHOLDER_PIXEL_WIDTHS:
                if inner in ("PKMN", "PK", "LV", "POKEBLOCK"):
                    x += PLACEHOLDER_PIXEL_WIDTHS[inner]
                else:
                    w_px = table[env.charmap["W"]]
                    base_w = env.widths["FONT_NORMAL"][env.charmap["W"]] or 6
                    x += (PLACEHOLDER_PIXEL_WIDTHS[inner] * w_px + base_w - 1) // base_w
            elif inner.startswith("B_"):
                # Conservative 16-char fallback for any other battle placeholder.
                x += 16 * table[env.charmap["W"]]
            elif ICON_TOKEN_RE.match(inner):
                x += 12
            continue
        if tok in env.charmap:
            x += table[env.charmap[tok]]
    return x


def measure_max_line_px(
    text: str,
    font: str,
    env: FontEnv,
    placeholder_overrides: dict[str, int] | None = None,
) -> tuple[int, str]:
    """Return (max_px, widest_line) across all lines split by \\n, \\l, \\p."""
    stripped = text[:-1] if text.endswith("$") else text
    lines = re.split(r"\\[nlp]|\n", stripped)
    widest_px = 0
    widest_line = ""
    for line in lines:
        w = measure_line_px(line, font, env, placeholder_overrides=placeholder_overrides)
        if w > widest_px:
            widest_px = w
            widest_line = line
    return widest_px, widest_line


def _resolve_part_choices(
    part: dict,
    entries: dict[str, dict],
    missing_keys: list[str] | None = None,
) -> list[str]:
    """Expand a rule part ({literal}, {key}, or {any_of}) into candidate text strings."""
    if "literal" in part:
        return [str(part["literal"])]
    if "key" in part:
        k = part["key"]
        entry = entries.get(k)
        if isinstance(entry, dict):
            val = entry.get("tr")
            if val is None:
                val = entry.get("en", "")
            return [str(val)]
        if isinstance(entry, str):
            return [entry]
        if missing_keys is not None:
            missing_keys.append(str(k))
        return [""]
    if "any_of" in part:
        out: list[str] = []
        for sub in part["any_of"]:
            out.extend(_resolve_part_choices(sub, entries, missing_keys))
        return out or [""]
    return [""]


def _expand_assembled_candidates(
    parts: list[dict],
    entries: dict[str, dict],
    missing_keys: list[str] | None = None,
) -> list[str]:
    """Return all concrete worst-case assembled strings from a list of rule parts."""
    choice_lists = [_resolve_part_choices(part, entries, missing_keys) for part in parts]
    return ["".join(combo) for combo in itertools.product(*choice_lists)]


def lint_assembled_buffers(
    rules: Iterable[dict],
    entries: dict[str, dict],
    env: FontEnv,
) -> list[LintIssue]:
    """Validate complete assembled buffer strings (e.g. World Map 31 B, Career 31 B) + EOS."""
    issues: list[LintIssue] = []
    for rule in rules:
        name = rule.get("name", "assembled_buffer")
        max_bytes = int(rule.get("max_bytes", 31))
        parts = rule.get("parts", [])
        missing: list[str] = []
        candidates = _expand_assembled_candidates(parts, entries, missing)
        if missing:
            issues.append(LintIssue(
                "error",
                "unresolved_rule_key",
                name,
                f"Assembled buffer rule references missing translation key(s): {sorted(set(missing))}",
            ))
            continue
        worst_len = -1
        worst_text = ""
        for candidate in candidates:
            blen = encoded_byte_length(candidate, env)
            if blen > worst_len:
                worst_len = blen
                worst_text = candidate
        if worst_len > max_bytes:
            issues.append(LintIssue(
                "error",
                "assembled_byte_overflow",
                name,
                f"Assembled buffer {worst_len} B > {max_bytes} B cap (excluding EOS) on {worst_text!r}",
            ))
    return issues


def load_glossary_terms(glossary_path: Path) -> dict[str, str]:
    """Flatten glossary.json into an {en_term: target_term} dict for drift checks."""
    data = json.loads(glossary_path.read_text(encoding="utf-8"))
    flat: dict[str, str] = {}
    for section_key, value in data.items():
        if section_key in ("schema_version", "lang", "notes", "style", "exceptions"):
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
    # Match longer multi-word glossary phrases first so canonical compounds like
    # "Adamant Orb" -> "Adamant-Orb" are not flagged by shorter single-word terms ("Adamant" -> "Hart").
    # Strip GBA {...} control tokens (e.g. {COLOR BLUE}) before matching natural-language glossary words.
    covered_tr = re.sub(r"\{[^{}]+\}", " ", tr_text)
    covered_en = re.sub(r"\{[^{}]+\}", " ", en_text)
    for en_term, tr_term in sorted(glossary.items(), key=lambda kv: len(kv[0]), reverse=True):
        if len(en_term) < 4:
            continue
        if re.search(rf"\b{re.escape(en_term)}\b", covered_en, re.I):
            if tr_term.lower() in covered_tr.lower():
                covered_en = re.sub(rf"\b{re.escape(en_term)}\b", "", covered_en, flags=re.I)
                covered_tr = re.sub(re.escape(tr_term), "", covered_tr, flags=re.I)
                continue
            if en_term.lower() == tr_term.lower():
                continue
            if re.search(rf"\b{re.escape(en_term)}\b", covered_tr, re.I):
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
    # The guide has fixed single-line slots. Check both ROM languages
    # even when the catalog contains a complete translation.
    if entry.get("container", "").startswith("guide_"):
        if tr_text is not None:
            issues.extend(lint_entry(key, {**entry, "tr": None}, env, check_source=True))
        check_source = True
        line = tr_text if tr_text is not None else en_text
        if isinstance(line, str) and any(c in line for c in (r"\n", r"\l", r"\p", "\n")):
            issues.append(LintIssue("error", "guide_line_break", key, "Expected one line"))
    if tr_text is None:
        if not check_source:
            return issues
        text = en_text
    else:
        text = tr_text

    if not isinstance(text, str):
        return [LintIssue("error", "invalid_type", key, f"Expected string value, got {type(text).__name__}")]

    # 1. Charmap & compiled-escape validation
    unmapped = validate_charmap(text, env)
    if unmapped:
        issues.append(LintIssue(
            "error",
            "unmapped_char",
            key,
            f"Unmapped character(s)/escape(s) not in charmap.txt: {sorted(set(unmapped))}",
        ))

    # 2. Exact terminator placement validation
    kind = entry.get("kind", "")
    issues.extend(validate_terminators(key, text, kind=kind, en_text=en_text if isinstance(en_text, str) else ""))

    # 3. Placeholder & terminator parity (only when comparing translation vs source EN)
    if tr_text is not None and isinstance(en_text, str) and en_text:
        en_ph = extract_placeholders(en_text)
        tr_ph = extract_placeholders(tr_text)
        sub = KEYED_GLYPH_SUBSTITUTIONS.get(key)
        sub_error: str | None = None
        if sub is not None:
            src_tok, repl_literal = sub
            if en_text.startswith(src_tok) and en_ph[src_tok] == 1:
                expected_rest = en_text[len(src_tok):]
                if tr_ph[src_tok] == 0:
                    if (
                        tr_text.startswith(repl_literal)
                        and tr_text.count(repl_literal) == 1
                        and tr_text[len(repl_literal):] == expected_rest
                    ):
                        del en_ph[src_tok]
                    else:
                        sub_error = (
                            f"Invalid {src_tok} -> {repl_literal} substitution: "
                            f"expected {repl_literal + expected_rest!r}, got {tr_text!r}"
                        )
                elif repl_literal in tr_text:
                    sub_error = (
                        f"Retained {src_tok} alongside {repl_literal!r} in {tr_text!r}"
                    )
        if sub_error is not None:
            issues.append(LintIssue("error", "placeholder_mismatch", key, sub_error))
        elif en_ph != tr_ph:
            missing = list((en_ph - tr_ph).elements())
            extra = list((tr_ph - en_ph).elements())
            issues.append(LintIssue(
                "error",
                "placeholder_mismatch",
                key,
                f"Placeholder/control mismatch: missing={missing}, extra={extra}",
            ))

    # 4. Container pixel width check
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
        overrides = KEYED_PLACEHOLDER_WIDTH_OVERRIDES.get(key)
        measured, widest = measure_max_line_px(text, font, env, placeholder_overrides=overrides)
        if measured > max_px:
            issues.append(LintIssue(
                "error",
                "pixel_overflow",
                key,
                f"{container or font}: {measured} px > {max_px} px limit on {widest!r}",
            ))

    # 5. Struct byte cap check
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

    # 6. Optional glossary consistency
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
    """Verify combined left + right World Map status rows satisfy width(left)+width(right)+gap <= max_px."""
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


def _promote_strict_glossary(issues: list[LintIssue], strict_glossary: bool) -> list[LintIssue]:
    if not strict_glossary:
        return issues
    return [
        LintIssue("error", i.code, i.key, i.message) if i.code == "glossary_drift" else i
        for i in issues
    ]


def lint_catalog_file(
    catalog_path: Path,
    env: FontEnv,
    *,
    glossary: dict[str, str] | None = None,
    check_source: bool = False,
    strict_glossary: bool = False,
) -> tuple[int, list[LintIssue]]:
    """Lint every entry and assembled-buffer / World Map row rule in a JSON catalog file."""
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    entries = data.get("entries", {})
    issues: list[LintIssue] = []
    checked = 0
    normalized_entries: dict[str, dict] = {}
    for key, entry in entries.items():
        if isinstance(entry, str):
            entry = {"tr": entry}
        if not isinstance(entry, dict):
            issues.append(LintIssue("error", "invalid_entry", key, "Catalog entry must be object or string"))
            continue
        normalized_entries[key] = entry
        if entry.get("tr") is not None or check_source:
            checked += 1
        issues.extend(lint_entry(key, entry, env, glossary=glossary, check_source=check_source))

    # Help uses ROM pointers and a separate right-aligned START label.
    # Measure both languages even when a translated catalog is supplied.
    journal = {key: e for key, e in normalized_entries.items()
               if e.get("container") in ("journal_status", "journal_next")}
    if journal:
        back = next((e for e in normalized_entries.values() if e.get("symbol") == "DrawWorldMapStatus"
                     and e.get("en") == "START: BACK"), None)
        if back is None:
            issues.append(LintIssue("error", "unresolved_rule_key", "journal", "Missing START: BACK"))
        else:
            for field in ("en", "tr"):
                for key, entry in journal.items():
                    line = entry.get(field)
                    if line is None:
                        continue
                    if any(c in line for c in (r"\n", r"\l", r"\p", "\n")):
                        issues.append(LintIssue("error", "journal_line_break", key, "Expected one line"))
                    top = entry["container"] == "journal_status"
                    if entry.get("symbol") == "sJournalStatusTitles":
                        line += "255"
                    right = (back.get(field) or back["en"]) if top else ""
                    issues.extend(lint_world_map_pairs([(key, line, right)], env,
                                                       left_font="FONT_SMALL", gap_px=4 if top else 0))

    # Assembled buffer checks (from catalog metadata, or synthesized automatically for Horizon M5 keys)
    assembled_rules = data.get("assembled_buffers")
    wm_rows = data.get("world_map_rows")
    if assembled_rules is None and wm_rows is None and data.get("bucket") == "ui_horizon":
        try:
            auto_meta = l10n_extract.build_ui_horizon_metadata(normalized_entries)
        except ValueError as exc:
            issues.append(LintIssue("error", "unresolved_rule_key", "ui_horizon", str(exc)))
            auto_meta = {}
        assembled_rules = auto_meta.get("assembled_buffers", [])
        wm_rows = auto_meta.get("world_map_rows", [])

    if assembled_rules:
        issues.extend(lint_assembled_buffers(assembled_rules, normalized_entries, env))

    # Combined World Map row checks (supports both simple {left, right} and assembled {left_parts, right_parts})
    if wm_rows:
        for idx, row in enumerate(wm_rows):
            label = row.get("name", f"world_map_row[{idx}]")
            left_font = row.get("left_font", "FONT_NORMAL")
            right_font = row.get("right_font", "FONT_SMALL")
            gap_px = int(row.get("gap_px", 6))
            max_px = int(row.get("max_px", 218))
            if "left_parts" in row and "right_parts" in row:
                missing_row_keys: list[str] = []
                left_cands = _expand_assembled_candidates(row["left_parts"], normalized_entries, missing_row_keys)
                right_cands = _expand_assembled_candidates(row["right_parts"], normalized_entries, missing_row_keys)
                if missing_row_keys:
                    issues.append(LintIssue(
                        "error",
                        "unresolved_rule_key",
                        label,
                        f"World Map row rule references missing translation key(s): {sorted(set(missing_row_keys))}",
                    ))
                    continue
                worst_left = max(left_cands, key=lambda s: measure_line_px(s, left_font, env))
                worst_right = max(right_cands, key=lambda s: measure_line_px(s, right_font, env))
                issues.extend(lint_world_map_pairs(
                    [(label, worst_left, worst_right)],
                    env,
                    left_font=left_font,
                    right_font=right_font,
                    gap_px=gap_px,
                    max_px=max_px,
                ))
            else:
                left_key, right_key = row["left"], row["right"]
                missing_pair = [k for k in (left_key, right_key) if k not in normalized_entries]
                if missing_pair:
                    issues.append(LintIssue(
                        "error",
                        "unresolved_rule_key",
                        label,
                        f"World Map row rule references missing translation key(s): {sorted(set(missing_pair))}",
                    ))
                    continue
                left_val = normalized_entries[left_key].get("tr") or normalized_entries[left_key].get("en", "")
                right_val = normalized_entries[right_key].get("tr") or normalized_entries[right_key].get("en", "")
                issues.extend(lint_world_map_pairs(
                    [(label, left_val, right_val)],
                    env,
                    left_font=left_font,
                    right_font=right_font,
                    gap_px=gap_px,
                    max_px=max_px,
                ))

    return checked, _promote_strict_glossary(issues, strict_glossary)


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
        checked, issues = lint_catalog_file(
            path,
            env,
            glossary=glossary,
            check_source=check_source,
            strict_glossary=strict_glossary,
        )
        total_checked += checked
        for issue in issues:
            all_issues.append(LintIssue(issue.severity, issue.code, f"{path.name}:{issue.key}", issue.message))
    return total_checked, all_issues


def default_engine_tree(root: Path = ROOT) -> Path | None:
    candidate = root / ".local/pokeemerald-expansion"
    if candidate.is_dir():
        return candidate
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="Catalog JSON file or l10n/<lang> directory")
    parser.add_argument("--tree", type=Path, help="Prepared M5 source tree containing charmap.txt and src/fonts.c")
    parser.add_argument("--glossary", type=Path, help="Optional glossary.json path for consistency checks")
    parser.add_argument("--check-source", action="store_true", help="Lint 'en' source entries when 'tr' is absent")
    parser.add_argument("--strict-glossary", action="store_true", help="Treat glossary drift warnings as errors")
    args = parser.parse_args(argv)

    tree = args.tree or default_engine_tree()
    env = load_font_env(tree) if tree is not None else default_font_env()

    if args.target.is_dir():
        checked, issues = lint_directory(
            args.target,
            env,
            glossary_path=args.glossary,
            check_source=args.check_source,
            strict_glossary=args.strict_glossary,
        )
    else:
        glossary_path = args.glossary
        if glossary_path is None:
            sibling = args.target.parent / "glossary.json"
            if sibling.is_file():
                glossary_path = sibling
        glossary = load_glossary_terms(glossary_path) if glossary_path and glossary_path.is_file() else None
        checked, issues = lint_catalog_file(
            args.target,
            env,
            glossary=glossary,
            check_source=args.check_source,
            strict_glossary=args.strict_glossary,
        )

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]
    for issue in issues:
        print(f"[{issue.severity.upper()}] {issue.code} {issue.key}: {issue.message}", file=sys.stderr)
    print(f"L10n lint: checked {checked} entries, {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
