#!/usr/bin/env python3
"""Deterministic generator for localized German GBA 4bpp UI graphics overlays.

Reads source English indexed-palette PNGs from a pokeemerald-expansion / staged
Horizon tree (e.g. ``/tmp/m19_1_r3/prep_en/graphics`` or
``.local/pokeemerald-expansion/graphics``) and writes pixel-accurate German UI
overlays to ``l10n/de/graphics/<rel_path>``.

Every output PNG preserves:
  - Exact ``"P"`` indexed palette mode
  - Exact ``(width, height)`` dimensions (8x8 GBA tile aligned)
  - Exact ``getpalette()`` RGB entries byte-for-byte (zero ``gbagfx`` palette drift)
  - Exact subpalette index ranges and transparent color index 0
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Callable

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "l10n" / "de" / "graphics"


# ---------------------------------------------------------------------------
# Hand-crafted GBA bitmap pixel fonts with full German umlaut support
# (Ä, Ö, Ü, ä, ö, ü, ß, é) — razor-sharp at native 1x GBA resolution.
# ---------------------------------------------------------------------------

# Compact 3x5 / 4x5 uppercase font (status badges, tiny labels, button legends).
FONT_3X5: dict[str, list[str]] = {
    " ": ["  ", "  ", "  ", "  ", "  "],
    ".": [" ", " ", " ", " ", "#"],
    "-": ["   ", "   ", "###", "   ", "   "],
    "?": ["###", "  #", " ##", "   ", " # "],
    "A": [" # ", "# #", "###", "# #", "# #"],
    "B": ["## ", "# #", "## ", "# #", "## "],
    "C": [" ##", "#  ", "#  ", "#  ", " ##"],
    "D": ["## ", "# #", "# #", "# #", "## "],
    "E": ["###", "#  ", "## ", "#  ", "###"],
    "F": ["###", "#  ", "## ", "#  ", "#  "],
    "G": [" ##", "#  ", "# #", "# #", " ##"],
    "H": ["# #", "# #", "###", "# #", "# #"],
    "I": ["###", " # ", " # ", " # ", "###"],
    "J": ["  #", "  #", "  #", "# #", " # "],
    "K": ["# #", "# #", "## ", "# #", "# #"],
    "L": ["#  ", "#  ", "#  ", "#  ", "###"],
    "M": ["#   #", "## ##", "# # #", "#   #", "#   #"],
    "N": ["#  #", "## #", "# ##", "#  #", "#  #"],
    "O": [" # ", "# #", "# #", "# #", " # "],
    "P": ["## ", "# #", "## ", "#  ", "#  "],
    "Q": [" # ", "# #", "# #", " ##", "  #"],
    "R": ["## ", "# #", "## ", "# #", "# #"],
    "S": [" ##", "#  ", " # ", "  #", "## "],
    "T": ["###", " # ", " # ", " # ", " # "],
    "U": ["# #", "# #", "# #", "# #", "###"],
    "V": ["# #", "# #", "# #", "# #", " # "],
    "W": ["#   #", "#   #", "# # #", "## ##", "#   #"],
    "X": ["# #", "# #", " # ", "# #", "# #"],
    "Y": ["# #", "# #", " # ", " # ", " # "],
    "Z": ["###", "  #", " # ", "#  ", "###"],
    # 5px umlauts: 2 distinct dots on row 0, crisp 4px letter body rows 1..4
    "Ä": ["# #", " # ", "###", "# #", "# #"],
    "Ö": ["# #", " # ", "# #", "# #", " # "],
    "Ü": ["# #", "   ", "# #", "# #", "###"],
}

# Status-icon 4x6 font (exact match to interface/status_icons.png & battle_interface/status*.png)
FONT_STATUS_4X6: dict[str, list[str]] = {
    "B": ["### ", "#  #", "#  #", "### ", "#  #", "### "],
    "F": ["####", "#   ", "#   ", "### ", "#   ", "#   "],
    "G": [" ## ", "#  #", "#   ", "# ##", "#  #", " ## "],
    "I": ["###", " # ", " # ", " # ", " # ", "###"],
    "K": ["#  #", "# # ", "##  ", "# # ", "#  #", "#  #"],
    "L": ["#   ", "#   ", "#   ", "#   ", "#   ", "####"],
    "N": ["#  #", "## #", "# ##", "#  #", "#  #", "#  #"],
    "P": ["### ", "#  #", "#  #", "### ", "#   ", "#   "],
    "R": ["### ", "#  #", "#  #", "### ", "# # ", "#  #"],
    "S": [" ## ", "#  #", " #  ", "  # ", "#  #", " ## "],
}

# Standard 4x7 GBA UI / Type-badge font (matches official pokeemerald types/*.png)
FONT_4X7: dict[str, list[str]] = {
    " ": ["  ", "  ", "  ", "  ", "  ", "  ", "  "],
    ".": ["  ", "  ", "  ", "  ", "  ", "  ", "# "],
    "-": ["   ", "   ", "   ", "###", "   ", "   ", "   "],
    ":": [" ", " ", "#", " ", " ", "#", " "],
    "?": [" ## ", "#  #", "   #", "  # ", "  # ", "    ", "  # "],
    "A": [" ## ", "#  #", "#  #", "####", "#  #", "#  #", "#  #"],
    "B": ["### ", "#  #", "#  #", "### ", "#  #", "#  #", "### "],
    "C": [" ## ", "#  #", "#   ", "#   ", "#   ", "#  #", " ## "],
    "D": ["### ", "#  #", "#  #", "#  #", "#  #", "#  #", "### "],
    "E": ["####", "#   ", "#   ", "### ", "#   ", "#   ", "####"],
    "F": ["####", "#   ", "#   ", "### ", "#   ", "#   ", "#   "],
    "G": [" ## ", "#  #", "#   ", "# ##", "#  #", "#  #", " ## "],
    "H": ["#  #", "#  #", "#  #", "####", "#  #", "#  #", "#  #"],
    "I": ["###", " # ", " # ", " # ", " # ", " # ", "###"],
    "J": ["  ##", "   #", "   #", "   #", "#  #", "#  #", " ## "],
    "K": ["#  #", "#  #", "# # ", "##  ", "# # ", "#  #", "#  #"],
    "L": ["#   ", "#   ", "#   ", "#   ", "#   ", "#   ", "####"],
    "M": ["#   #", "## ##", "# # #", "#   #", "#   #", "#   #", "#   #"],
    "N": ["#  #", "## #", "## #", "# ##", "# ##", "#  #", "#  #"],
    "O": [" ## ", "#  #", "#  #", "#  #", "#  #", "#  #", " ## "],
    "P": ["### ", "#  #", "#  #", "### ", "#   ", "#   ", "#   "],
    "Q": [" ## ", "#  #", "#  #", "#  #", "# ##", "#  #", " ###"],
    "R": ["### ", "#  #", "#  #", "### ", "# # ", "#  #", "#  #"],
    "S": [" ## ", "#  #", "#   ", " ## ", "   #", "#  #", " ## "],
    "T": ["###", " # ", " # ", " # ", " # ", " # ", " # "],
    "U": ["#  #", "#  #", "#  #", "#  #", "#  #", "#  #", " ## "],
    "V": ["#  #", "#  #", "#  #", "#  #", "#  #", " ## ", " ## "],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    "X": ["#  #", "#  #", " ## ", " ## ", " ## ", "#  #", "#  #"],
    "Y": ["#   #", "#   #", " # # ", "  #  ", "  #  ", "  #  ", "  #  "],
    "Z": ["####", "   #", "  # ", " #  ", "#   ", "#   ", "####"],
    # Umlauts: row 0 = two crisp dots, row 1 = clear 1px gap, rows 2..6 = full 5px uppercase body
    "Ä": ["#  #", "    ", " ## ", "#  #", "####", "#  #", "#  #"],
    "Ö": ["#  #", "    ", " ## ", "#  #", "#  #", "#  #", " ## "],
    "Ü": ["#  #", "    ", "#  #", "#  #", "#  #", "#  #", " ## "],
    # Lowercase for naming_screen (klein, etc.) and POKéDEX / POKéMON
    "a": ["    ", "    ", " ## ", "   #", " ###", "#  #", " ###"],
    "c": ["    ", "    ", " ###", "#   ", "#   ", "#   ", " ###"],
    "e": ["    ", "    ", " ## ", "#  #", "####", "#   ", " ###"],
    "é": ["  # ", " #  ", " ## ", "#  #", "####", "#   ", " ###"],
    "i": [" #", "  ", " #", " #", " #", " #", " #"],
    "k": ["#   ", "#   ", "#  #", "# # ", "##  ", "# # ", "#  #"],
    "l": ["##", " #", " #", " #", " #", " #", " #"],
    "n": ["    ", "    ", "### ", "#  #", "#  #", "#  #", "#  #"],
    "o": ["    ", "    ", " ## ", "#  #", "#  #", "#  #", " ## "],
    "r": ["    ", "    ", "# ##", "##  ", "#   ", "#   ", "#   "],
    "s": ["    ", "    ", " ###", "#   ", " ## ", "   #", "### "],
    "t": [" # ", " # ", "###", " # ", " # ", " # ", "  #"],
    "u": ["    ", "    ", "#  #", "#  #", "#  #", "#  #", " ###"],
    "ä": ["#  #", "    ", " ## ", "   #", " ###", "#  #", " ###"],
    "ö": ["#  #", "    ", " ## ", "#  #", "#  #", "#  #", " ## "],
    "ü": ["#  #", "    ", "#  #", "#  #", "#  #", "#  #", " ###"],
    "ß": [" ## ", "#  #", "# # ", "#  #", "#  #", "# # ", "#   "],
}

# Condensed 3x7 GBA Type-badge font for 7-letter German types
# (GESTEIN, PFLANZE, ELEKTRO, UNLICHT, STELLAR) so every word fits unabbreviated inside 32x16!
FONT_3X7: dict[str, list[str]] = {
    " ": ["  ", "  ", "  ", "  ", "  ", "  ", "  "],
    ".": [" ", " ", " ", " ", " ", " ", "#"],
    "-": ["  ", "  ", "  ", "##", "  ", "  ", "  "],
    "A": [" # ", "# #", "# #", "###", "# #", "# #", "# #"],
    "B": ["## ", "# #", "# #", "## ", "# #", "# #", "## "],
    "C": [" ##", "#  ", "#  ", "#  ", "#  ", "#  ", " ##"],
    "D": ["## ", "# #", "# #", "# #", "# #", "# #", "## "],
    "E": ["###", "#  ", "#  ", "## ", "#  ", "#  ", "###"],
    "F": ["###", "#  ", "#  ", "## ", "#  ", "#  ", "#  "],
    "G": [" ##", "#  ", "#  ", "# #", "# #", "# #", " ##"],
    "H": ["# #", "# #", "# #", "###", "# #", "# #", "# #"],
    "I": ["#", "#", "#", "#", "#", "#", "#"],
    "K": ["# #", "# #", "# #", "## ", "# #", "# #", "# #"],
    "L": ["#  ", "#  ", "#  ", "#  ", "#  ", "#  ", "###"],
    "M": ["#   #", "## ##", "# # #", "#   #", "#   #", "#   #", "#   #"],
    "N": ["#  #", "## #", "## #", "# ##", "# ##", "#  #", "#  #"],
    "O": [" # ", "# #", "# #", "# #", "# #", "# #", " # "],
    "P": ["## ", "# #", "# #", "## ", "#  ", "#  ", "#  "],
    "R": ["## ", "# #", "# #", "## ", "# #", "# #", "# #"],
    "S": [" ##", "#  ", "#  ", " # ", "  #", "  #", "## "],
    "T": ["###", " # ", " # ", " # ", " # ", " # ", " # "],
    "U": ["# #", "# #", "# #", "# #", "# #", "# #", "###"],
    "V": ["# #", "# #", "# #", "# #", "# #", "# #", " # "],
    "W": ["#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "#   #"],
    "X": ["# #", "# #", "# #", " # ", "# #", "# #", "# #"],
    "Y": ["# #", "# #", "# #", " # ", " # ", " # ", " # "],
    "Z": ["###", "  #", "  #", " # ", "#  ", "#  ", "###"],
    "Ä": ["# #", "   ", " # ", "# #", "###", "# #", "# #"],
    "Ö": ["# #", "   ", " # ", "# #", "# #", "# #", " # "],
    "Ü": ["# #", "   ", "# #", "# #", "# #", "# #", "###"],
}

# Tall 5x9 GBA PokeNav / Pokédex Menu font (exact proportions of pokenav/options & pokedex/menu)
FONT_5X9: dict[str, list[str]] = {
    " ": ["   "] * 9,
    ".": ["  ", "  ", "  ", "  ", "  ", "  ", "  ", "##", "##"],
    "-": ["   ", "   ", "   ", "   ", "###", "   ", "   ", "   ", "   "],
    "A": [
        " ### ",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#####",
        "#   #",
        "#   #",
        "#   #",
    ],
    "B": [
        "#### ",
        "#   #",
        "#   #",
        "#   #",
        "#### ",
        "#   #",
        "#   #",
        "#   #",
        "#### ",
    ],
    "C": [
        " ### ",
        "#   #",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#   #",
        " ### ",
    ],
    "D": [
        "#### ",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#### ",
    ],
    "E": [
        "#####",
        "#    ",
        "#    ",
        "#    ",
        "#### ",
        "#    ",
        "#    ",
        "#    ",
        "#####",
    ],
    "F": [
        "#####",
        "#    ",
        "#    ",
        "#    ",
        "#### ",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
    ],
    "G": [
        " ### ",
        "#   #",
        "#    ",
        "#    ",
        "# ###",
        "#   #",
        "#   #",
        "#   #",
        " ### ",
    ],
    "H": [
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#####",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
    ],
    "I": [
        "###",
        " # ",
        " # ",
        " # ",
        " # ",
        " # ",
        " # ",
        " # ",
        "###",
    ],
    "J": [
        "  ###",
        "    #",
        "    #",
        "    #",
        "    #",
        "    #",
        "#   #",
        "#   #",
        " ### ",
    ],
    "K": [
        "#   #",
        "#   #",
        "#  # ",
        "# #  ",
        "##   ",
        "# #  ",
        "#  # ",
        "#   #",
        "#   #",
    ],
    "L": [
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
        "#####",
    ],
    "M": [
        "#   #",
        "## ##",
        "## ##",
        "# # #",
        "# # #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
    ],
    "N": [
        "#   #",
        "##  #",
        "##  #",
        "# # #",
        "# # #",
        "#  ##",
        "#  ##",
        "#   #",
        "#   #",
    ],
    "O": [
        " ### ",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        " ### ",
    ],
    "P": [
        "#### ",
        "#   #",
        "#   #",
        "#   #",
        "#### ",
        "#    ",
        "#    ",
        "#    ",
        "#    ",
    ],
    "R": [
        "#### ",
        "#   #",
        "#   #",
        "#   #",
        "#### ",
        "# #  ",
        "#  # ",
        "#   #",
        "#   #",
    ],
    "S": [
        " ### ",
        "#   #",
        "#    ",
        "#    ",
        " ### ",
        "    #",
        "    #",
        "#   #",
        " ### ",
    ],
    "T": [
        "#####",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
    ],
    "U": [
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        " ### ",
    ],
    "V": [
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        " # # ",
        " # # ",
        "  #  ",
        "  #  ",
    ],
    "W": [
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "# # #",
        "# # #",
        "## ##",
        "## ##",
        "#   #",
    ],
    "X": [
        "#   #",
        "#   #",
        " # # ",
        " # # ",
        "  #  ",
        " # # ",
        " # # ",
        "#   #",
        "#   #",
    ],
    "Y": [
        "#   #",
        "#   #",
        "#   #",
        " # # ",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
        "  #  ",
    ],
    "Z": [
        "#####",
        "    #",
        "   # ",
        "   # ",
        "  #  ",
        " #   ",
        " #   ",
        "#    ",
        "#####",
    ],
    # Tall umlauts: crisp dots on row 0, clear gap row 1, full uppercase body rows 2..8
    "Ä": [
        " # # ",
        "     ",
        " ### ",
        "#   #",
        "#   #",
        "#####",
        "#   #",
        "#   #",
        "#   #",
    ],
    "Ö": [
        " # # ",
        "     ",
        " ### ",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        " ### ",
    ],
    "Ü": [
        " # # ",
        "     ",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        "#   #",
        " ### ",
    ],
    "é": [
        "   # ",
        "  #  ",
        "     ",
        " ### ",
        "#   #",
        "#####",
        "#    ",
        "#   #",
        " ### ",
    ],
}

# Condensed 4x9 variant for longer 10-12 char PokeNav/Pokédex labels (e.g. HOENN-KARTE, AUSSCHALTEN)
FONT_4X9: dict[str, list[str]] = {
    " ": ["  "] * 9,
    ".": [" ", " ", " ", " ", " ", " ", " ", "#", "#"],
    "-": ["   ", "   ", "   ", "   ", "###", "   ", "   ", "   ", "   "],
    "A": [" ## ", "#  #", "#  #", "#  #", "#  #", "####", "#  #", "#  #", "#  #"],
    "B": ["### ", "#  #", "#  #", "#  #", "### ", "#  #", "#  #", "#  #", "### "],
    "C": [" ## ", "#  #", "#   ", "#   ", "#   ", "#   ", "#   ", "#  #", " ## "],
    "D": ["### ", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", "### "],
    "E": ["####", "#   ", "#   ", "#   ", "### ", "#   ", "#   ", "#   ", "####"],
    "F": ["####", "#   ", "#   ", "#   ", "### ", "#   ", "#   ", "#   ", "#   "],
    "G": [" ## ", "#  #", "#   ", "#   ", "# ##", "#  #", "#  #", "#  #", " ## "],
    "H": ["#  #", "#  #", "#  #", "#  #", "####", "#  #", "#  #", "#  #", "#  #"],
    "I": ["##", "##", "##", "##", "##", "##", "##", "##", "##"],
    "J": ["  ##", "   #", "   #", "   #", "   #", "   #", "#  #", "#  #", " ## "],
    "K": ["#  #", "#  #", "# # ", "##  ", "##  ", "# # ", "#  #", "#  #", "#  #"],
    "L": ["#   ", "#   ", "#   ", "#   ", "#   ", "#   ", "#   ", "#   ", "####"],
    "M": ["#   #", "## ##", "# # #", "# # #", "#   #", "#   #", "#   #", "#   #", "#   #"],
    "N": ["#  #", "## #", "## #", "# ##", "# ##", "#  #", "#  #", "#  #", "#  #"],
    "O": [" ## ", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", " ## "],
    "P": ["### ", "#  #", "#  #", "#  #", "### ", "#   ", "#   ", "#   ", "#   "],
    "Q": [" ## ", "#  #", "#  #", "#  #", "#  #", "#  #", "# ##", "#  #", " ###"],
    "R": ["### ", "#  #", "#  #", "#  #", "### ", "# # ", "#  #", "#  #", "#  #"],
    "S": [" ## ", "#  #", "#   ", "#   ", " ## ", "   #", "   #", "#  #", " ## "],
    "T": ["###", " # ", " # ", " # ", " # ", " # ", " # ", " # ", " # "],
    "U": ["#  #", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", " ## "],
    "V": ["#  #", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", " ## ", " ## "],
    "W": ["#   #", "#   #", "#   #", "#   #", "# # #", "# # #", "## ##", "## ##", "#   #"],
    "X": ["#  #", "#  #", "#  #", " ## ", " ## ", " ## ", "#  #", "#  #", "#  #"],
    "Y": ["#  #", "#  #", "#  #", "#  #", " ## ", " ## ", " ## ", " ## ", " ## "],
    "Z": ["####", "   #", "   #", "  # ", " #  ", "#   ", "#   ", "#   ", "####"],
    "Ä": ["#  #", "    ", " ## ", "#  #", "#  #", "####", "#  #", "#  #", "#  #"],
    "Ö": ["#  #", "    ", " ## ", "#  #", "#  #", "#  #", "#  #", "#  #", " ## "],
    "Ü": ["#  #", "    ", "#  #", "#  #", "#  #", "#  #", "#  #", "#  #", " ## "],
    "é": ["  # ", " #  ", "    ", " ## ", "#  #", "####", "#   ", "#  #", " ###"],
}

# Bold 6x10 / 2px-stroke font for Trainer Card & Contest Category Banners
FONT_BOLD_10: dict[str, list[str]] = {
    " ": ["   "] * 10,
    ".": ["  ", "  ", "  ", "  ", "  ", "  ", "  ", "  ", "##", "##"],
    "A": [
        " #### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "######",
        "######",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
    ],
    "B": [
        "##### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##### ",
    ],
    "C": [
        " #### ",
        "##  ##",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##  ##",
        " #### ",
    ],
    "D": [
        "##### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##### ",
    ],
    "E": [
        "######",
        "##    ",
        "##    ",
        "##    ",
        "##### ",
        "##### ",
        "##    ",
        "##    ",
        "##    ",
        "######",
    ],
    "F": [
        "######",
        "##    ",
        "##    ",
        "##    ",
        "##### ",
        "##### ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
    ],
    "G": [
        " #### ",
        "##  ##",
        "##    ",
        "##    ",
        "## ###",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        " #### ",
    ],
    "H": [
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "######",
        "######",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
    ],
    "I": [
        "####",
        " ## ",
        " ## ",
        " ## ",
        " ## ",
        " ## ",
        " ## ",
        " ## ",
        " ## ",
        "####",
    ],
    "K": [
        "##  ##",
        "##  ##",
        "## ## ",
        "####  ",
        "###   ",
        "####  ",
        "## ## ",
        "##  ##",
        "##  ##",
        "##  ##",
    ],
    "L": [
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
        "######",
    ],
    "M": [
        "##   ##",
        "### ###",
        "#######",
        "## # ##",
        "## # ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
    ],
    "N": [
        "##  ##",
        "### ##",
        "### ##",
        "######",
        "######",
        "## ###",
        "## ###",
        "##  ##",
        "##  ##",
        "##  ##",
    ],
    "O": [
        " #### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        " #### ",
    ],
    "P": [
        "##### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##### ",
        "##### ",
        "##    ",
        "##    ",
        "##    ",
        "##    ",
    ],
    "R": [
        "##### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##### ",
        "####  ",
        "## ## ",
        "##  ##",
        "##  ##",
        "##  ##",
    ],
    "S": [
        " #### ",
        "##  ##",
        "##    ",
        "##    ",
        " #### ",
        "  ####",
        "    ##",
        "    ##",
        "##  ##",
        " #### ",
    ],
    "T": [
        "######",
        "######",
        "  ##  ",
        "  ##  ",
        "  ##  ",
        "  ##  ",
        "  ##  ",
        "  ##  ",
        "  ##  ",
        "  ##  ",
    ],
    "U": [
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        " #### ",
    ],
    "W": [
        "##   ##",
        "##   ##",
        "##   ##",
        "##   ##",
        "## # ##",
        "## # ##",
        "#######",
        "#######",
        "### ###",
        "##   ##",
    ],
    "Ö": [
        "##  ##",
        "      ",
        " #### ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        " #### ",
    ],
    "Ü": [
        "##  ##",
        "      ",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        "##  ##",
        " #### ",
    ],
}

# Bold 5x10 condensed for 7-8 char bold banners (MEISTER, WETTBEW., TRAINERPASS)
FONT_BOLD_5X10: dict[str, list[str]] = {
    " ": ["  "] * 10,
    ".": [" ", " ", " ", " ", " ", " ", " ", " ", "#", "#"],
    "A": [" ### ", "## ##", "## ##", "## ##", "#####", "#####", "## ##", "## ##", "## ##", "## ##"],
    "B": ["#### ", "## ##", "## ##", "## ##", "#### ", "## ##", "## ##", "## ##", "## ##", "#### "],
    "C": [" ### ", "## ##", "##   ", "##   ", "##   ", "##   ", "##   ", "##   ", "## ##", " ### "],
    "E": ["#####", "##   ", "##   ", "##   ", "#### ", "#### ", "##   ", "##   ", "##   ", "#####"],
    "G": [" ### ", "## ##", "##   ", "##   ", "## ##", "## ##", "## ##", "## ##", "## ##", " ### "],
    "H": ["## ##", "## ##", "## ##", "## ##", "#####", "#####", "## ##", "## ##", "## ##", "## ##"],
    "I": ["###", " # ", " # ", " # ", " # ", " # ", " # ", " # ", " # ", "###"],
    "K": ["## ##", "## ##", "#### ", "###  ", "###  ", "#### ", "## ##", "## ##", "## ##", "## ##"],
    "L": ["##   ", "##   ", "##   ", "##   ", "##   ", "##   ", "##   ", "##   ", "##   ", "#####"],
    "M": ["## ##", "#####", "#####", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##"],
    "N": ["## ##", "#####", "#####", "#####", "#####", "## ##", "## ##", "## ##", "## ##", "## ##"],
    "O": [" ### ", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", " ### "],
    "P": ["#### ", "## ##", "## ##", "## ##", "#### ", "#### ", "##   ", "##   ", "##   ", "##   "],
    "R": ["#### ", "## ##", "## ##", "## ##", "#### ", "###  ", "## ##", "## ##", "## ##", "## ##"],
    "S": [" ### ", "## ##", "##   ", "##   ", " ### ", "  ###", "   ##", "   ##", "## ##", " ### "],
    "T": ["####", "####", " ## ", " ## ", " ## ", " ## ", " ## ", " ## ", " ## ", " ## "],
    "U": ["## ##", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", " ### "],
    "W": ["## ##", "## ##", "## ##", "## ##", "## ##", "#####", "#####", "#####", "#####", "## ##"],
    "Ö": ["#   #", "     ", " ### ", "## ##", "## ##", "## ##", "## ##", "## ##", "## ##", " ### "],
}

# Bold 5x8 font for Trainer Card header (TRAINERPASS fits 90x10 pill with generous padding)
FONT_BOLD_5X8: dict[str, list[str]] = {
    " ": ["  "] * 8,
    "A": [" ### ", "## ##", "## ##", "#####", "#####", "## ##", "## ##", "## ##"],
    "E": ["#####", "##   ", "##   ", "#### ", "#### ", "##   ", "##   ", "#####"],
    "I": ["###", " # ", " # ", " # ", " # ", " # ", " # ", "###"],
    "N": ["## ##", "#####", "#####", "## ##", "## ##", "## ##", "## ##", "## ##"],
    "P": ["#### ", "## ##", "## ##", "#### ", "#### ", "##   ", "##   ", "##   "],
    "R": ["#### ", "## ##", "## ##", "#### ", "###  ", "## ##", "## ##", "## ##"],
    "S": [" ####", "##   ", "##   ", " ### ", "  ###", "   ##", "## ##", " ### "],
    "T": ["#####", "#####", "  #  ", "  #  ", "  #  ", "  #  ", "  #  ", "  #  "],
}


# ---------------------------------------------------------------------------
# Low-level indexed-pixel helpers
# ---------------------------------------------------------------------------

def load_indexed(path: Path) -> tuple[Image.Image, list[int], dict]:
    """Load an indexed PNG and return a writable copy, exact palette list, and save kwargs."""
    with Image.open(path) as src:
        if src.mode != "P":
            raise ValueError(f"Expected indexed 'P' PNG for {path}, got {src.mode!r}")
        pal = src.getpalette()
        if not pal:
            raise ValueError(f"Source PNG {path} has empty palette")
        dst = Image.new("P", src.size)
        dst.putpalette(pal)
        dst.paste(src)
        save_kwargs: dict = {"format": "PNG"}
        if "transparency" in src.info:
            save_kwargs["transparency"] = src.info["transparency"]
        return dst, pal, save_kwargs


def save_verified(
    im: Image.Image,
    out_path: Path,
    src_path: Path,
    expected_pal: list[int],
    save_kwargs: dict,
) -> None:
    """Write an indexed PNG and verify exact dimensions, mode, and palette RGB parity."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, **save_kwargs)
    with Image.open(out_path) as check, Image.open(src_path) as src:
        assert check.mode == "P", f"{out_path}: mode {check.mode} != P"
        assert check.size == src.size, f"{out_path}: size {check.size} != {src.size}"
        assert check.width % 8 == 0 and check.height % 8 == 0, f"{out_path}: non-8x8 size {check.size}"
        assert check.getpalette() == expected_pal, f"{out_path}: palette mismatch against {src_path}"
        max_idx = len(expected_pal) // 3 - 1
        lo, hi = check.getextrema()
        assert 0 <= lo and hi <= max_idx, f"{out_path}: pixel index out of bounds ({lo}, {hi}) vs {max_idx}"


def measure_text(text: str, font: dict[str, list[str]], spacing: int = 1) -> tuple[int, int]:
    """Return (width, height) of text rendered with `font`."""
    if not text:
        return 0, 0
    w = 0
    h = len(font[text[0]])
    for i, ch in enumerate(text):
        g = font[ch]
        w += len(g[0])
        if i + 1 < len(text):
            w += spacing
    return w, h


def draw_text(
    im: Image.Image,
    x0: int,
    y0: int,
    text: str,
    font: dict[str, list[str]],
    fg: int,
    *,
    shadow: int | None = None,
    shadow_offsets: tuple[tuple[int, int], ...] = ((1, 0), (0, 1), (1, 1)),
    outline: int | None = None,
    spacing: int = 1,
    clip: tuple[int, int, int, int] | None = None,
) -> int:
    """Render bitmap pixel text onto an indexed image. Returns final x cursor."""
    px = im.load()
    W, H = im.size
    cx0, cy0, cx1, cy1 = clip if clip is not None else (0, 0, W, H)

    def put(x: int, y: int, val: int) -> None:
        if cx0 <= x < cx1 and cy0 <= y < cy1:
            px[x, y] = val

    # Pass 1: optional full 1px outline (8-connected)
    if outline is not None:
        cx = x0
        for ch in text:
            g = font[ch]
            for gy, row in enumerate(g):
                for gx, c in enumerate(row):
                    if c == "#":
                        for oy in (-1, 0, 1):
                            for ox in (-1, 0, 1):
                                if ox != 0 or oy != 0:
                                    put(cx + gx + ox, y0 + gy + oy, outline)
            cx += len(g[0]) + spacing

    # Pass 2: optional drop shadow
    if shadow is not None:
        cx = x0
        for ch in text:
            g = font[ch]
            for gy, row in enumerate(g):
                for gx, c in enumerate(row):
                    if c == "#":
                        for ox, oy in shadow_offsets:
                            put(cx + gx + ox, y0 + gy + oy, shadow)
            cx += len(g[0]) + spacing

    # Pass 3: crisp foreground glyph pixels
    cx = x0
    for ch in text:
        g = font[ch]
        for gy, row in enumerate(g):
            for gx, c in enumerate(row):
                if c == "#":
                    put(cx + gx, y0 + gy, fg)
        cx += len(g[0]) + spacing
    return cx - spacing


def draw_centered(
    im: Image.Image,
    box: tuple[int, int, int, int],
    text: str,
    font: dict[str, list[str]],
    fg: int,
    *,
    shadow: int | None = None,
    shadow_offsets: tuple[tuple[int, int], ...] = ((1, 0), (0, 1), (1, 1)),
    outline: int | None = None,
    spacing: int = 1,
    dx: int = 0,
    dy: int = 0,
) -> None:
    """Center text inside (x0, y0, x1, y1) and draw it clipped to box."""
    x0, y0, x1, y1 = box
    tw, th = measure_text(text, font, spacing=spacing)
    extra_w = 1 if shadow is not None and any(ox > 0 for ox, _ in shadow_offsets) else 0
    extra_h = 1 if shadow is not None and any(oy > 0 for _, oy in shadow_offsets) else 0
    tx = x0 + (x1 - x0 - (tw + extra_w)) // 2 + dx
    ty = y0 + (y1 - y0 - (th + extra_h)) // 2 + dy
    draw_text(
        im,
        tx,
        ty,
        text,
        font,
        fg,
        shadow=shadow,
        shadow_offsets=shadow_offsets,
        outline=outline,
        spacing=spacing,
        clip=box,
    )


def fill_rect(im: Image.Image, box: tuple[int, int, int, int], color: int) -> None:
    px = im.load()
    x0, y0, x1, y1 = box
    for y in range(y0, y1):
        for x in range(x0, x1):
            px[x, y] = color


def stitch_blocks(im: Image.Image, bw: int, bh: int, count: int, start_block: int = 0) -> Image.Image:
    """Stitch `count` vertically stacked (bw x bh) OAM blocks horizontally into (count*bw x bh)."""
    canvas = Image.new("P", (bw * count, bh))
    canvas.putpalette(im.getpalette())
    for b in range(count):
        crop = im.crop((0, (start_block + b) * bh, bw, (start_block + b + 1) * bh))
        canvas.paste(crop, (b * bw, 0))
    return canvas


def unstitch_blocks(dst: Image.Image, canvas: Image.Image, bw: int, bh: int, count: int, start_block: int = 0) -> None:
    """Write a horizontally stitched (count*bw x bh) canvas back into vertically stacked OAM blocks."""
    for b in range(count):
        crop = canvas.crop((b * bw, 0, (b + 1) * bw, bh))
        dst.paste(crop, (0, (start_block + b) * bh))


def extract_tile_grid(im: Image.Image, tile_rows: list[list[int]]) -> Image.Image:
    """Assemble an arbitrary grid of 8x8 tile indices from `im` into a contiguous canvas."""
    tw = im.width // 8
    rows = len(tile_rows)
    cols = len(tile_rows[0])
    canvas = Image.new("P", (cols * 8, rows * 8))
    canvas.putpalette(im.getpalette())
    for r, row in enumerate(tile_rows):
        for c, tid in enumerate(row):
            sx = (tid % tw) * 8
            sy = (tid // tw) * 8
            canvas.paste(im.crop((sx, sy, sx + 8, sy + 8)), (c * 8, r * 8))
    return canvas


def write_tile_grid(dst: Image.Image, canvas: Image.Image, tile_rows: list[list[int]]) -> None:
    """Write a contiguous tile canvas back into `dst` at the exact 8x8 tile indices."""
    tw = dst.width // 8
    for r, row in enumerate(tile_rows):
        for c, tid in enumerate(row):
            dx = (tid % tw) * 8
            dy = (tid // tw) * 8
            dst.paste(canvas.crop((c * 8, r * 8, (c + 1) * 8, (r + 1) * 8)), (dx, dy))


# ---------------------------------------------------------------------------
# Category 1: Type & Contest badges (graphics/types/*.png)
# ---------------------------------------------------------------------------

TYPE_BADGE_LABELS: dict[str, str] = {
    "types/normal.png": "NORMAL",
    "types/fight.png": "KAMPF",
    "types/flying.png": "FLUG",
    "types/poison.png": "GIFT",
    "types/ground.png": "BODEN",
    "types/rock.png": "GESTEIN",
    "types/bug.png": "KÄFER",
    "types/ghost.png": "GEIST",
    "types/steel.png": "STAHL",
    "types/fire.png": "FEUER",
    "types/water.png": "WASSER",
    "types/grass.png": "PFLANZE",
    "types/electric.png": "ELEKTRO",
    "types/psychic.png": "PSYCHO",
    "types/ice.png": "EIS",
    "types/dragon.png": "DRACHE",
    "types/dark.png": "UNLICHT",
    "types/fairy.png": "FEE",
    "types/mystery.png": "???",
    "types/none.png": "???",
    "types/stellar.png": "STELLAR",
    "types/contest_cool.png": "COOL",
    "types/contest_beauty.png": "SCHÖN",
    "types/contest_cute.png": "ANMUT",
    "types/contest_smart.png": "KLUG",
    "types/contest_tough.png": "STARK",
}


def gen_type_badge(im: Image.Image, label: str) -> None:
    """Render a German type or contest badge onto a 32x16 source badge template."""
    px = im.load()
    # Preserve the exact per-row background fill (and border on rows 0..2, 13..15).
    bg = px[2, 3]
    fill_rect(im, (1, 3, 31, 13), bg)

    # Pick font that fits cleanly inside x=1..30 (30px including 1px right drop shadow).
    if measure_text(label, FONT_4X7, spacing=1)[0] + 1 <= 30:
        font = FONT_4X7
        spacing = 1
    else:
        font = FONT_3X7
        spacing = 1

    # Official GBA type badges have white (15) text with bottom-right shadow (14).
    # For umlauts (Ä/Ö/Ü), y=4..10 still has crisp dots at y=4 and body y=6..10,
    # keeping exact baseline y=10 and shadow y=11 inside rows 3..12!
    tw, _ = measure_text(label, font, spacing=spacing)
    x0 = (32 - (tw + 1)) // 2
    draw_text(
        im,
        x0,
        4,
        label,
        font,
        fg=15,
        shadow=14,
        shadow_offsets=((1, 0), (0, 1), (1, 1)),
        spacing=spacing,
        clip=(1, 3, 31, 13),
    )


# ---------------------------------------------------------------------------
# Category 2: Status icons & TM/HM Menu Info (graphics/interface/)
# ---------------------------------------------------------------------------

def gen_interface_status_icons(im: Image.Image) -> None:
    """Localize graphics/interface/status_icons.png (32x64, 8 rows of 8px)."""
    # Rows (each 8px tall): 0=PSN, 1=PAR, 2=SLP, 3=FRZ, 4=BRN, 5=PKRS, 6=FNT, 7=FRB
    replacements = {
        0: "GIF",  # PSN -> GIF (Vergiftet)
        2: "SLF",  # SLP -> SLF (Schlaf)
        3: "GFR",  # FRZ -> GFR (Gefroren)
        6: "BSG",  # FNT -> BSG (Besiegt)
    }
    px = im.load()
    for row_idx, label in replacements.items():
        y0 = row_idx * 8
        bg = px[10, y0]  # Main pill fill color index for this status row
        # Clear inner pill text area (x=8..23, y=y0+1..y0+6)
        fill_rect(im, (8, y0 + 1, 24, y0 + 7), bg)
        tw, _ = measure_text(label, FONT_STATUS_4X6, spacing=1)
        x0 = 6 + (20 - tw) // 2
        draw_text(im, x0, y0 + 1, label, FONT_STATUS_4X6, fg=2, spacing=1, clip=(7, y0 + 1, 25, y0 + 7))


def gen_interface_menu_info(im: Image.Image) -> None:
    """Localize graphics/interface/menu_info.png (128x128: TM/HM type badges & labels)."""
    px = im.load()
    # Type badges (32x12 each, two-tone horizontal split bg, outline=14, fg=15)
    type_cells = [
        ("FEE", 32, 0),
        ("NORMAL", 0, 16), ("FEUER", 32, 16), ("WASSER", 64, 16), ("PFLANZE", 96, 16),
        ("ELEKTRO", 0, 32), ("GESTEIN", 32, 32), ("BODEN", 64, 32), ("EIS", 96, 32),
        ("FLUG", 0, 48), ("KAMPF", 32, 48), ("GEIST", 64, 48), ("KÄFER", 96, 48),
        ("GIFT", 0, 64), ("PSYCHO", 32, 64), ("STAHL", 64, 64), ("UNLICHT", 96, 64),
        ("DRACHE", 0, 80),
    ]
    for label, x0, y0 in type_cells:
        top_bg = px[x0 + 2, y0 + 1]
        bot_bg = px[x0 + 2, y0 + 10]
        # Refill interior of 32x12 rounded pill preserving corner index 0
        for dy in range(12):
            fill_c = top_bg if dy < 6 else bot_bg
            x_start = 1 if dy in (0, 11) else 0
            x_end = 31 if dy in (0, 11) else 32
            for dx in range(x_start, x_end):
                px[x0 + dx, y0 + dy] = fill_c
        # Choose 4x7 or condensed 3x7 so text + 1px outline fits inside 30px
        if measure_text(label, FONT_4X7, spacing=1)[0] + 2 <= 30:
            font = FONT_4X7
        else:
            font = FONT_3X7
        tw, _ = measure_text(label, font, spacing=1)
        tx = x0 + (32 - tw) // 2
        draw_text(im, tx, y0 + 2, label, font, fg=15, outline=14, spacing=1, clip=(x0 + 1, y0, x0 + 31, y0 + 12))

    # Info pills (42x12, bg=0 outside, dark pill=14, text=15 with outline=14)
    info_pills = [
        ("TYP", 64, 80),
        ("STÄRKE", 0, 96),
        ("GENAU.", 64, 96),
        ("AP", 0, 112),
        ("EFFEKT", 64, 112),
    ]
    for label, x0, y0 in info_pills:
        # Rebuild clean 42x12 dark horizontal pill bar
        for dy in range(12):
            for dx in range(42):
                if 3 <= dy <= 8:
                    is_pill = (dx >= 1 and dx < 41) if dy in (3, 8) else True
                    px[x0 + dx, y0 + dy] = 14 if is_pill else 0
                else:
                    px[x0 + dx, y0 + dy] = 0
        font = FONT_4X7 if measure_text(label, FONT_4X7, spacing=1)[0] + 2 <= 38 else FONT_3X7
        tw, _ = measure_text(label, font, spacing=1)
        tx = x0 + (42 - tw) // 2
        draw_text(im, tx, y0 + 2, label, font, fg=15, outline=14, spacing=1, clip=(x0, y0, x0 + 42, y0 + 12))


# ---------------------------------------------------------------------------
# Category 3: Battle Interface (graphics/battle_interface/)
# ---------------------------------------------------------------------------

def gen_battle_hpbar(im: Image.Image) -> None:
    """Replace 'HP' with 'KP' on graphics/battle_interface/hpbar.png (96x8)."""
    px = im.load()
    # Original 'H' occupies x=11..15, y=2..5 with vertical gradient 7,7,8,9 on bg=6.
    # Replace 'H' with matching bold 5x4 'K' while keeping 'P' at x=17..21 untouched!
    k_rows = [
        (2, "77677"),
        (3, "77776"),
        (4, "88886"),
        (5, "99699"),
    ]
    for y, pat in k_rows:
        for dx, ch in enumerate(pat):
            px[11 + dx, y] = int(ch)


def gen_battle_healthbox_singles_player(im: Image.Image) -> None:
    """Replace 'EXP' with 'EP' on graphics/battle_interface/healthbox_singles_player.png (128x64)."""
    px = im.load()
    # Original 'EXP' sits at x=18..28, y=34..36 (top row idx 4, bottom two rows idx 9, bg idx 6).
    fill_rect(im, (18, 34, 30, 37), 6)
    # Right-aligned crisp 3px-tall 'EP' right next to the EXP bar (x=21..28):
    ep_rows = [
        (34, "4446444"),
        (35, "9966999"),
        (36, "9996966"),
    ]
    for y, pat in ep_rows:
        for dx, ch in enumerate(pat):
            px[22 + dx, y] = int(ch)


def gen_battle_status(im: Image.Image) -> None:
    """Localize graphics/battle_interface/status{,2,3,4}.png (24x48, 6 rows of 8px)."""
    # Rows (8px each): 0=PSN, 1=PAR, 2=SLP, 3=FRZ, 4=BRN, 5=FRB
    replacements = {
        0: "GIF",
        2: "SLF",
        3: "GFR",
    }
    px = im.load()
    for row_idx, label in replacements.items():
        y0 = row_idx * 8
        bg = px[5, y0]  # Exact subpalette pill color (e.g. 12, 28, 44, 60, 76)
        fill_rect(im, (2, y0 + 1, 18, y0 + 7), bg)
        tw, _ = measure_text(label, FONT_STATUS_4X6, spacing=1)
        x0 = (20 - tw) // 2
        draw_text(im, x0, y0 + 1, label, FONT_STATUS_4X6, fg=2, spacing=1, clip=(1, y0 + 1, 19, y0 + 7))


def gen_battle_move_info_window(im: Image.Image) -> None:
    """Localize graphics/battle_interface/move_info_window_{l,r}.png (32x32)."""
    # Inner button area below the L/R shoulder icon is x=3..28, y=10..22 (bg=13, text=5).
    fill_rect(im, (3, 10, 29, 23), 13)
    draw_centered(im, (3, 11, 29, 16), "ATT.", FONT_3X5, fg=5, spacing=1)
    draw_centered(im, (3, 17, 29, 22), "INFO", FONT_3X5, fg=5, spacing=1)


# ---------------------------------------------------------------------------
# Category 4: Naming Screen (graphics/naming_screen/)
# ---------------------------------------------------------------------------

def gen_naming_back_button(im: Image.Image) -> None:
    """Localize graphics/naming_screen/back_button.png (40x24): BACK->ZURÜCK, B BUTTON->B-KNOPF."""
    # Upper gold button pill interior: x=6..33, y=4..12.
    # In buttons.pal, 12=gold (189,164,32) and 14=dark charcoal (57,57,57) -> 4.67:1 contrast!
    # Keep y=4 and y=12 clean gold padding (except 1px umlaut dots on y=4) so text never
    # merges into the white button border at y=3.
    fill_rect(im, (6, 4, 34, 13), 12)
    draw_centered(
        im,
        (6, 5, 34, 12),
        "ZURÜCK",
        FONT_3X5,
        fg=14,
        spacing=1,
        dy=0,
    )
    # Lower bar: x=4..36, y=16..22 (dark bar=15, text=1, light trim=4)
    # Keep left B badge (x=4..9) untouched, replace "BUTTON" (x=10..36) with "-KNOPF"!
    px = im.load()
    fill_rect(im, (10, 16, 37, 23), 15)
    # Keep the 1px vertical separator col at x=9 (index 4)
    for y in range(16, 23):
        px[9, y] = 4
    draw_centered(im, (10, 17, 37, 22), "-KNOPF", FONT_3X5, fg=1, spacing=1)


def gen_naming_page_swap(im: Image.Image, label: str, fg: int, shadow: int, bg: int) -> None:
    """Localize graphics/naming_screen/page_swap_{upper,lower,others}.png (40x8, active 24x8)."""
    # Only x=0..23 (3 tiles = 24x8) is drawn on the button; x=24..39 stays transparent (0).
    fill_rect(im, (0, 0, 24, 8), bg)
    font = FONT_4X7 if measure_text(label, FONT_4X7, spacing=1)[0] <= 24 else FONT_3X7
    tw, _ = measure_text(label, font, spacing=1)
    x0 = max(0, (24 - tw) // 2)
    draw_text(
        im,
        x0,
        0,
        label,
        font,
        fg=fg,
        shadow=shadow,
        shadow_offsets=((1, 0), (0, 1), (1, 1)),
        spacing=1,
        clip=(0, 0, 24, 8),
    )


# ---------------------------------------------------------------------------
# Category 5: Party Menu, Summary Screen, Trainer Card, Bag, Shop, Storage
# ---------------------------------------------------------------------------

def gen_party_menu_bg(im: Image.Image) -> None:
    """Replace both 'HP' labels with 'KP' on graphics/party_menu/bg.png (64x64)."""
    px = im.load()
    # Both HP tiles use exact subpalette indices: bg=61, top gold=62, bottom coral=63.
    # Slot 1 'H' at (35..39, 49..53); Slot 2 'H' at (27..31, 58..62).
    k_pattern = [
        (0, (62, 62, 61, 62, 62)),
        (1, (62, 62, 61, 62, 61)),
        (2, (63, 63, 63, 63, 61)),
        (3, (63, 63, 61, 63, 63)),
        (4, (63, 63, 61, 63, 63)),
    ]
    for origin_x, origin_y in ((35, 49), (27, 58)):
        for dy, row_vals in k_pattern:
            for dx, val in enumerate(row_vals):
                px[origin_x + dx, origin_y + dy] = val


def gen_summary_screen_tiles(im: Image.Image) -> None:
    """Localize graphics/summary_screen/tiles.png (128x120)."""
    px = im.load()
    # 1. Small 'EXP' next to the EXP bar at (0..15, 48..55): bg=47, fg=39, shadow=40
    # Wait: let's sample actual indices from (0, 48) for bg and (2, 49) for fg/shadow
    exp_bg = px[0, 48]
    fill_rect(im, (1, 48, 15, 55), exp_bg)
    # Match original gold (39) + dark-gold shadow (40) 5px tall style for 'EP'
    draw_centered(
        im,
        (1, 48, 15, 55),
        "EP",
        FONT_3X5,
        fg=39,
        shadow=40,
        shadow_offsets=((0, 1),),
        spacing=2,
    )

    # 2. Section header labels (all use white fg=2, dark shadow=6, per-band bg):
    headers: list[tuple[tuple[int, int, int, int], str, int]] = [
        ((0, 64, 72, 72), "PROFIL", 7),
        ((0, 72, 72, 80), "FÄHIGKEIT", 7),
        ((0, 88, 72, 96), "STATUS", 7),
        ((0, 96, 72, 104), "ATTACKEN", 55),
        ((0, 104, 80, 112), "BESCHREIBUNG", 55),
        ((0, 112, 80, 120), "TRAINER-NOTIZ", 7),
        ((72, 72, 120, 80), "BÄNDER", 39),
        ((72, 80, 120, 88), "WERTE", 39),
        ((72, 88, 120, 96), "E.-PKT.", 39),
        ((80, 96, 128, 104), "EFFEKT", 55),
    ]
    for box, text, bg in headers:
        x0, y0, x1, y1 = box
        fill_rect(im, box, bg)
        avail = x1 - x0 - 2
        if measure_text(text, FONT_4X7, spacing=1)[0] + 1 <= avail:
            font = FONT_4X7
            spacing = 1
        else:
            font = FONT_3X7
            spacing = 1
        # Left-aligned with 2px left padding matching original GBA summary headers
        draw_text(
            im,
            x0 + 2,
            y0,
            text,
            font,
            fg=2,
            shadow=6,
            shadow_offsets=((1, 0), (0, 1), (1, 1)),
            spacing=spacing,
            clip=box,
        )


def gen_trainer_card_tiles(im: Image.Image) -> None:
    """Localize graphics/trainer_card/tiles.png (128x80): BADGES->ORDEN, TRAINER CARD->TRAINERPASS."""
    px = im.load()
    # 1. BADGES at (48..95, 0..7) on striped green background (even y=10, odd y=11), white text=1
    for y in range(0, 8):
        bg = 10 if (y % 2 == 0) else 11
        for x in range(48, 96):
            px[x, y] = bg
    draw_text(im, 50, 0, "ORDEN", FONT_4X7, fg=1, spacing=2, clip=(48, 0, 96, 8))

    # 2. TRAINER CARD pill at (0..91, 66..77): blue fill=13, text=15, drop shadow=8
    fill_rect(im, (1, 67, 91, 77), 13)
    draw_centered(
        im,
        (1, 67, 91, 77),
        "TRAINERPASS",
        FONT_BOLD_5X8,
        fg=15,
        shadow=8,
        shadow_offsets=((1, 1),),
        spacing=2,
    )


def gen_trainer_card_frlg_tiles(im: Image.Image) -> None:
    """Localize graphics/trainer_card/frlg/tiles.png (128x96): CARD->PASS, BADGES->ORDEN."""
    # 1. 'CARD' at (64..95, 42..53): medium blue bg=10, gold text=8, green shadow=9
    fill_rect(im, (64, 42, 96, 54), 10)
    draw_text(
        im,
        64,
        43,
        "PASS",
        FONT_BOLD_10,
        fg=8,
        shadow=9,
        shadow_offsets=((1, 1),),
        spacing=2,
        clip=(64, 42, 96, 54),
    )
    # 2. 'BADGES' at (96..127, 40..48): sky blue bg=15, white text=14
    fill_rect(im, (96, 40, 128, 49), 15)
    draw_centered(im, (96, 41, 128, 48), "ORDEN", FONT_4X7, fg=14, spacing=1)


def gen_bag_hm(im: Image.Image) -> None:
    """Replace 'HM' with 'VM' on graphics/bag/hm.png (16x16)."""
    px = im.load()
    # Original 'H' sits at x=2..7, y=5..10 (fg=15, shadow=11, bg=1). Keep 'M' at x=9..15 untouched!
    fill_rect(im, (2, 5, 8, 11), 1)
    v_glyph = [
        "#   #",
        "#   #",
        "#   #",
        " # # ",
        "  #  ",
    ]
    # Draw shadow first, then fg
    for gy, row in enumerate(v_glyph):
        for gx, ch in enumerate(row):
            if ch == "#":
                px[2 + gx + 1, 5 + gy + 1] = 11
                px[2 + gx + 1, 5 + gy] = 11
                px[2 + gx, 5 + gy + 1] = 11
    for gy, row in enumerate(v_glyph):
        for gx, ch in enumerate(row):
            if ch == "#":
                px[2 + gx, 5 + gy] = 15


def gen_bag_check_berry(im: Image.Image) -> None:
    """Localize berry flavors on graphics/bag/check_berry.png (80x72)."""
    # 10 tiles wide (80/8 = 10). Each flavor spans 5 contiguous tiles (40x8):
    # SPICY (t39..43) -> SCHARF, DRY (t44..48) -> TROCKEN,
    # SWEET (t49..53) -> SÜSS, BITTER (t54..58) -> BITTER, SOUR (t59..63) -> SAUER.
    flavors = [
        ([39, 40, 41, 42, 43], "SCHARF"),
        ([44, 45, 46, 47, 48], "TROCKEN"),
        ([49, 50, 51, 52, 53], "SÜSS"),
        ([59, 60, 61, 62, 63], "SAUER"),
    ]
    for tids, label in flavors:
        strip = extract_tile_grid(im, [tids])
        fill_rect(strip, (0, 0, 40, 8), 3)  # light mint bg=3, dark brown fg=8, pale green shadow=11
        font = FONT_4X7 if measure_text(label, FONT_4X7, spacing=1)[0] + 1 <= 38 else FONT_3X7
        draw_centered(
            strip,
            (0, 0, 40, 8),
            label,
            font,
            fg=8,
            shadow=11,
            shadow_offsets=((1, 0), (0, 1), (1, 1)),
            spacing=1,
        )
        write_tile_grid(im, strip, [tids])


def gen_shop_money(im: Image.Image) -> None:
    """Localize graphics/shop/money.png (32x16): MONEY -> GELD."""
    # Clear banner rows 3..9 to transparent (0), redraw crisp outlined purple-gold 'GELD'.
    fill_rect(im, (0, 2, 32, 11), 0)
    # Use outline=6, fg=14 (top) / 12 (mid) / 13 (bottom) matching source gradient!
    tw, _ = measure_text("GELD", FONT_4X7, spacing=2)
    x0 = (32 - tw) // 2
    draw_text(im, x0, 3, "GELD", FONT_4X7, fg=14, outline=6, spacing=2)
    px = im.load()
    for y in range(3, 10):
        for x in range(32):
            if px[x, y] == 14:
                if y in (6, 7):
                    px[x, y] = 12
                elif y >= 8:
                    px[x, y] = 13


def gen_pokemon_storage_menu(im: Image.Image) -> None:
    """Localize graphics/pokemon_storage/menu.png (128x72)."""
    # 1. PKMN DATA (tiles 1..8 / 17..24 -> 64x16)
    g_data = extract_tile_grid(im, [[1, 2, 3, 4, 5, 6, 7, 8], [17, 18, 19, 20, 21, 22, 23, 24]])
    fill_rect(g_data, (3, 3, 61, 13), 2)  # grey header bg=2
    draw_centered(g_data, (3, 3, 61, 13), "PKMN-DATEN", FONT_4X7, fg=14, shadow=1, shadow_offsets=((1, 1),), spacing=1)
    # Apply authentic gold bottom highlight (10) on lower 2 rows of white text (14)
    px_d = g_data.load()
    for y in range(9, 12):
        for x in range(3, 61):
            if px_d[x, y] == 14:
                px_d[x, y] = 10
    write_tile_grid(im, g_data, [[1, 2, 3, 4, 5, 6, 7, 8], [17, 18, 19, 20, 21, 22, 23, 24]])

    # 2. PARTY POKéMON (tiles 40..47,102 / 56..63,103 -> 72x16)
    party_rows = [[40, 41, 42, 43, 44, 45, 46, 47, 102], [56, 57, 58, 59, 60, 61, 62, 63, 103]]
    g_party = extract_tile_grid(im, party_rows)
    fill_rect(g_party, (4, 3, 68, 13), 19)  # lime green pill bg=19, white fg=24, green shadow=23
    draw_centered(
        g_party,
        (4, 3, 68, 13),
        "TEAM-POKéMON",
        FONT_4X7,
        fg=24,
        shadow=23,
        shadow_offsets=((1, 1),),
        spacing=1,
    )
    write_tile_grid(im, g_party, party_rows)

    # 3. CANCEL button (tiles 73,74,75,105 / 89,90,91,106 -> 32x16)
    cancel_rows = [[73, 74, 75, 105], [89, 90, 91, 106]]
    g_cancel = extract_tile_grid(im, cancel_rows)
    fill_rect(g_cancel, (1, 3, 31, 13), 22)  # mint pill bg=22, white fg=24, green shadow=23
    draw_centered(
        g_cancel,
        (1, 3, 31, 13),
        "ZURÜCK",
        FONT_3X7,
        fg=24,
        shadow=23,
        shadow_offsets=((1, 1),),
        spacing=1,
    )
    write_tile_grid(im, g_cancel, cancel_rows)

    # 4. CLOSE BOX (interface.pal bank 0: bg=9 sky blue (123,180,213), bg=8 pale blue (164,205,246),
    # 14=white (255,255,255), 3=dark slate (82,82,90), 7=black (0,0,0), 11=ice highlight (213,230,255)).
    # Normal state (shown in box view): crisp white fg=14 with dark slate outline=3 (7.64:1 fg/outline)
    # on sky-blue bg=9. Alternate flash state: dark slate fg=3 (4.66:1) with highlight shadow=11 on bg=8.
    close_sel_rows = [[76, 77, 78, 79, 112, 113, 114, 115, 116], [92, 93, 94, 95, 128, 129, 130, 131, 132]]
    g_csel = extract_tile_grid(im, close_sel_rows)
    fill_rect(g_csel, (5, 3, 67, 13), 9)
    draw_centered(
        g_csel,
        (5, 3, 67, 13),
        "SCHLIESSEN",
        FONT_4X7,
        fg=14,
        outline=3,
        spacing=1,
    )
    write_tile_grid(im, g_csel, close_sel_rows)

    close_unsel_rows = [[117, 118, 119, 120, 121, 122, 123, 124, 125], [133, 134, 135, 136, 137, 138, 139, 140, 141]]
    g_cunsel = extract_tile_grid(im, close_unsel_rows)
    fill_rect(g_cunsel, (5, 3, 67, 13), 8)
    draw_centered(
        g_cunsel,
        (5, 3, 67, 13),
        "SCHLIESSEN",
        FONT_4X7,
        fg=3,
        shadow=11,
        shadow_offsets=((1, 1),),
        spacing=1,
    )
    write_tile_grid(im, g_cunsel, close_unsel_rows)


# ---------------------------------------------------------------------------
# Category 6: Pokédex (graphics/pokedex/)
# ---------------------------------------------------------------------------

def gen_pokedex_area_unknown(im: Image.Image) -> None:
    """Localize graphics/pokedex/area_unknown.png (32x96 -> 3x 32x32 = 96x32)."""
    canvas = stitch_blocks(im, 32, 32, 3)
    # White interior box: x=6..80, y=6..25 (bg=10, fg=1, shadow=2)
    fill_rect(canvas, (6, 9, 81, 22), 10)
    draw_centered(
        canvas,
        (6, 9, 81, 22),
        "GEBIET UNBEKANNT",
        FONT_3X7,
        fg=1,
        shadow=2,
        shadow_offsets=((1, 0), (0, 1), (1, 1)),
        spacing=1,
    )
    unstitch_blocks(im, canvas, 32, 32, 3)


def gen_pokedex_interface(im: Image.Image) -> None:
    """Localize graphics/pokedex/interface.png (32x512): SEARCH->SUCHE, MENU->MENÜ, SEEN->GESEHEN, OWN->GEFANGEN."""
    # bg=0 (olive transparent), white text=1, black outline/shadow=15
    # 1. SEARCH (y=80..95, 32x16) -> SUCHE
    fill_rect(im, (0, 80, 32, 96), 0)
    draw_centered(im, (0, 81, 32, 94), "SUCHE", FONT_5X9, fg=1, outline=15, spacing=1)

    # 2. MENU (y=112..127, 32x16) -> MENÜ
    fill_rect(im, (0, 112, 32, 128), 0)
    draw_centered(im, (0, 113, 32, 126), "MENÜ", FONT_5X9, fg=1, outline=15, spacing=1)

    # 3. SEEN (64x16 stored as four 32x8 rows at y=128..159) -> GESEHEN
    # 4. OWN  (64x16 stored as four 32x8 rows at y=192..223) -> GEFANGEN
    for base_y, label in ((128, "GESEHEN"), (192, "GEFANGEN")):
        c = Image.new("P", (64, 16))
        c.putpalette(im.getpalette())
        fill_rect(c, (0, 0, 64, 16), 0)
        # Draw white underline along row 13-14 matching original Pokédex counter header
        fill_rect(c, (4, 13, 62, 14), 1)
        fill_rect(c, (5, 14, 63, 15), 15)
        draw_centered(c, (2, 1, 62, 13), label, FONT_4X7, fg=1, outline=15, spacing=1)
        # Slice 64x16 back into top-left, top-right, bottom-left, bottom-right 32x8 strips
        im.paste(c.crop((0, 0, 32, 8)), (0, base_y))
        im.paste(c.crop((32, 0, 64, 8)), (0, base_y + 8))
        im.paste(c.crop((0, 8, 32, 16)), (0, base_y + 16))
        im.paste(c.crop((32, 8, 64, 16)), (0, base_y + 24))


def gen_pokedex_menu(im: Image.Image) -> None:
    """Localize graphics/pokedex/menu.png (128x128)."""
    # 1. Green top bar buttons (y=16..31): AREA(8..47), CRY(48..87), SIZE(88..127)
    # Pill interior y=18..29, green bg=12, dark green shadow=13, black fg=6
    for (x0, x1), label in (((12, 46), "GEBIET"), ((52, 86), "RUF"), ((92, 126), "GRÖSSE")):
        fill_rect(im, (x0, 18, x1, 30), 12)
        draw_centered(
            im,
            (x0, 19, x1, 29),
            label,
            FONT_4X7,
            fg=6,
            shadow=13,
            shadow_offsets=((1, 1),),
            spacing=1,
        )

    # 2. (B) CANCEL (x=16..55, y=32..47): dark blue bg=7, white fg=5, grey shadow=9
    fill_rect(im, (17, 34, 56, 46), 7)
    draw_centered(
        im,
        (17, 35, 56, 45),
        "ZURÜCK",
        FONT_4X7,
        fg=5,
        shadow=9,
        shadow_offsets=((1, 1),),
        spacing=1,
    )

    # 3. Pink CANCEL pill (x=63..102, y=34..45): pink bg=11, red shadow=2, black fg=6
    fill_rect(im, (63, 34, 102, 46), 11)
    draw_centered(
        im,
        (63, 35, 102, 45),
        "ZURÜCK",
        FONT_4X7,
        fg=6,
        shadow=2,
        shadow_offsets=((1, 1),),
        spacing=1,
    )

    # 4. Green Start-Menu list entries (bg=13, white fg=5, grey shadow=9):
    list_rows = [
        ((0, 48, 72, 64), "ZUR LISTE"),
        ((0, 64, 72, 80), "LISTENANFANG"),
        ((0, 80, 72, 96), "LISTENENDE"),
        ((0, 96, 88, 112), "ZUM POKéDEX"),
        ((0, 112, 88, 128), "POKéDEX ZU"),
    ]
    for box, label in list_rows:
        x0, y0, x1, y1 = box
        fill_rect(im, box, 13)
        avail = x1 - x0 - 3
        if measure_text(label, FONT_5X9, spacing=1)[0] + 1 <= avail:
            font = FONT_5X9
        elif measure_text(label, FONT_4X9, spacing=1)[0] + 1 <= avail:
            font = FONT_4X9
        else:
            font = FONT_4X7
        tw, th = measure_text(label, font, spacing=1)
        ty = y0 + (y1 - y0 - th) // 2
        draw_text(
            im,
            x0 + 1,
            ty,
            label,
            font,
            fg=5,
            shadow=9,
            shadow_offsets=((1, 1),),
            spacing=1,
            clip=box,
        )


def gen_pokedex_search_menu(im: Image.Image) -> None:
    """Localize graphics/pokedex/search_menu.png (128x64)."""
    # Orange pills (bg=10, white fg=4, brown shadow=11):
    # MODE(4..35, 18..29), ORDER(44..75, 18..29), NAME(84..115, 18..29),
    # COLOR(4..35, 34..45), TYPE(44..75, 34..45)
    orange_pills = [
        ((5, 18, 35, 30), "MODUS"),
        ((45, 18, 75, 30), "FOLGE"),
        ((5, 34, 35, 46), "FARBE"),
        ((45, 34, 75, 46), "TYP"),
    ]
    for box, label in orange_pills:
        fill_rect(im, box, 10)
        font = FONT_4X9 if measure_text(label, FONT_4X9, spacing=1)[0] + 1 <= (box[2] - box[0]) else FONT_3X7
        draw_centered(im, box, label, font, fg=4, shadow=11, shadow_offsets=((1, 1),), spacing=1)

    # Lime green pills (bg=8, white fg=4, dark green shadow=9):
    # CANCEL(84..115, 34..45), SHIFT(44..75, 50..61), SEARCH(84..115, 50..61)
    green_pills = [
        ((85, 34, 115, 46), "ZURÜCK"),
        ((45, 50, 75, 62), "TAUSCH"),
        ((85, 50, 115, 62), "SUCHE"),
    ]
    for box, label in green_pills:
        fill_rect(im, box, 8)
        font = FONT_4X9 if measure_text(label, FONT_4X9, spacing=1)[0] + 1 <= (box[2] - box[0]) else FONT_3X7
        draw_centered(im, box, label, font, fg=4, shadow=9, shadow_offsets=((1, 1),), spacing=1)


# ---------------------------------------------------------------------------
# Category 7: PokéNav & Pokéblock (graphics/pokenav/ & graphics/pokeblock/)
# ---------------------------------------------------------------------------

def gen_pokenav_condition_cancel(im: Image.Image) -> None:
    """Localize graphics/pokenav/condition/cancel.png (32x16): CANCEL -> ZURÜCK."""
    # Inner dark pill box: x=3..23, y=4..10 (bg=2, white fg=15)
    fill_rect(im, (3, 4, 24, 11), 2)
    # 6 chars in 21px -> condensed 3px with 0/1px spacing -> use custom tight spacing
    # Actually x=3..24 is 21px; let's check: Z(3)+U(3)+R(3)+Ü(3)+C(3)+K(3) = 18px + 5*1 = 23px;
    # Wait: the pill border can cleanly extend 2px right to x=26 (still inside 32x16!) for razor-sharp spacing!
    px = im.load()
    for x in range(3, 28):
        px[x, 3] = 1
        px[x, 11] = 1
    fill_rect(im, (3, 4, 28, 11), 2)
    draw_centered(im, (3, 4, 28, 11), "ZURÜCK", FONT_3X5, fg=15, spacing=1)


def gen_condition_graph(im: Image.Image) -> None:
    """Localize pokenav/condition/graph.png & pokeblock/use_screen/graph.png (128x104)."""
    # Replace TOUGH->STARK, BEAUTY->SCHÖN, SMART->KLUG, CUTE->ANMUT (keep COOL!).
    # Restore clean sky-blue (3) and exact circular color dots behind erased text!
    px = im.load()

    def clear_label_region(x0: int, y0: int, x1: int, y1: int, circle: tuple[float, float, float, int] | None = None) -> None:
        for y in range(y0, y1):
            for x in range(x0, x1):
                if px[x, y] in (1, 4):
                    if circle is not None:
                        cx, cy, r, col = circle
                        if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                            px[x, y] = col
                            continue
                    px[x, y] = 3

    # Clear old labels while preserving underlying circle geometry & pentagon border
    # Blue circle center ~(98, 43) r=12 col=14; Yellow ~(36, 43) r=12 col=8;
    # Green ~(47, 79) r=12 col=10; Pink ~(87, 79) r=12 col=12.
    clear_label_region(12, 22, 46, 33, circle=(36.0, 43.0, 12.2, 8))
    clear_label_region(88, 22, 122, 33, circle=(98.0, 43.0, 12.2, 14))
    clear_label_region(20, 81, 56, 93, circle=(47.0, 79.0, 12.2, 10))
    clear_label_region(82, 81, 112, 93, circle=(87.0, 79.0, 12.2, 12))

    # Draw crisp German labels (fg=1 dark slate, white 1px halo outline=4)
    draw_centered(im, (12, 23, 46, 32), "STARK", FONT_4X7, fg=1, outline=4, spacing=1)
    draw_centered(im, (88, 23, 122, 32), "SCHÖN", FONT_4X7, fg=1, outline=4, spacing=1)
    draw_centered(im, (20, 82, 54, 91), "KLUG", FONT_4X7, fg=1, outline=4, spacing=1)
    draw_centered(im, (80, 82, 114, 91), "ANMUT", FONT_4X7, fg=1, outline=4, spacing=1)


def gen_pokenav_city_zoom_text(im: Image.Image) -> None:
    """Localize graphics/pokenav/region_map/city_zoom_text.png (64x64, five 96x8 entries)."""
    # 64x64 holds 16 blocks of 32x8 (2 cols x 8 rows). Each entry uses 3 consecutive 32x8 blocks = 96x8.
    entries = [
        (0, 3, "POKéMON-CENTER"),
        (3, 5, "SUPERMARKT"),
        (6, 15, "POKéMON-ARENA"),
        (9, 2, "KAMPFCAMP"),
        (12, 4, "WETTBEWERB"),
    ]
    for start_blk, color_idx, label in entries:
        strip = Image.new("P", (96, 8))
        strip.putpalette(im.getpalette())
        fill_rect(strip, (0, 0, 96, 8), 0)
        # Preserve the exact 6x6 color swatch square at x=7..12, y=1..6
        fill_rect(strip, (7, 1, 13, 7), color_idx)
        draw_text(strip, 14, 1, label, FONT_4X7, fg=color_idx, spacing=1, clip=(14, 0, 96, 8))
        # Write 3 blocks of 32x8 back into 64x64
        for offset in range(3):
            blk = start_blk + offset
            bx = (blk % 2) * 32
            by = (blk // 2) * 8
            im.paste(strip.crop((offset * 32, 0, (offset + 1) * 32, 8)), (bx, by))


POKENAV_SUBMENU_HEADERS: dict[str, str] = {
    "pokenav/left_headers/beauty.png": "SCHÖN",
    "pokenav/left_headers/cute.png": "ANMUT",
    "pokenav/left_headers/party.png": "TEAM",
    "pokenav/left_headers/search.png": "SUCHE",
    "pokenav/left_headers/smart.png": "KLUG",
    "pokenav/left_headers/tough.png": "STARK",
}

POKENAV_MAIN_HEADERS: dict[str, str] = {
    "pokenav/left_headers/condition.png": "ZUSTAND",
    "pokenav/left_headers/main_menu.png": "HAUPTMENÜ",
    "pokenav/left_headers/match_call.png": "TRAINER-RUF",
    "pokenav/left_headers/ribbons.png": "BÄNDER",
    "pokeblock/use_screen/condition.png": "ZUSTAND",
}

POKENAV_OPTIONS: dict[str, tuple[str, int]] = {
    # (German label, text_start_x — 16 if option has left icon square, 8 otherwise)
    "pokenav/options/hoenn_map.png": ("HOENN-KARTE", 16),
    "pokenav/options/condition.png": ("ZUSTAND", 16),
    "pokenav/options/match_call.png": ("TRAINER-RUF", 16),
    "pokenav/options/ribbons.png": ("BÄNDER", 16),
    "pokenav/options/switch_off.png": ("AUSSCHALTEN", 16),
    "pokenav/options/party.png": ("TEAM", 16),
    "pokenav/options/search.png": ("SUCHE", 16),
    "pokenav/options/beauty.png": ("SCHÖN", 8),
    "pokenav/options/cute.png": ("ANMUT", 8),
    "pokenav/options/smart.png": ("KLUG", 8),
    "pokenav/options/tough.png": ("STARK", 8),
    "pokenav/options/cancel.png": ("ZURÜCK", 16),
}


def gen_pokenav_submenu_header(im: Image.Image, label: str) -> None:
    """Localize a 32x64 PokeNav submenu left header (blocks 0..1 -> 64x16)."""
    canvas = stitch_blocks(im, 32, 16, 2, start_block=0)
    bg = canvas.getpixel((2, 6))
    bot_border = canvas.getpixel((2, 14))
    fill_rect(canvas, (2, 2, 62, 14), bg)
    # Also restore clean bottom border rows 14..15 (clears subscript PKMN on party.png)
    fill_rect(canvas, (2, 14, 62, 16), bot_border)
    font = FONT_5X9 if measure_text(label, FONT_5X9, spacing=1)[0] + 1 <= 56 else FONT_4X9
    draw_centered(
        canvas,
        (2, 3, 62, 14),
        label,
        font,
        fg=1,
        shadow=2,
        shadow_offsets=((1, 0), (0, 1), (1, 1)),
        spacing=1,
    )
    unstitch_blocks(im, canvas, 32, 16, 2, start_block=0)


def gen_pokenav_main_header(im: Image.Image, label: str) -> None:
    """Localize a 64x64 PokeNav main left header (blocks 0..1 -> 128x32)."""
    canvas = stitch_blocks(im, 64, 32, 2, start_block=0)
    bg = canvas.getpixel((4, 6))
    # Banner fill runs x=2..84, y=2..21
    fill_rect(canvas, (4, 4, 84, 20), bg)
    font = FONT_5X9 if measure_text(label, FONT_5X9, spacing=1)[0] + 1 <= 76 else FONT_4X9
    draw_centered(
        canvas,
        (4, 5, 84, 18),
        label,
        font,
        fg=1,
        shadow=2,
        shadow_offsets=((1, 0), (0, 1), (1, 1)),
        spacing=1,
    )
    unstitch_blocks(im, canvas, 64, 32, 2, start_block=0)


def gen_pokenav_hoenn_map_header(im: Image.Image) -> None:
    """Localize graphics/pokenav/left_headers/hoenn_map.png (64x96 = three 64x32 banners)."""
    banners = [
        (0, "HOENN-KARTE"),
        (1, "GANZE KARTE"),
        (2, "ZOOM-KARTE"),
    ]
    for blk, label in banners:
        y0 = blk * 32
        bg = im.getpixel((2, y0 + 6))
        fill_rect(im, (3, y0 + 5, 56, y0 + 19), bg)
        font = FONT_4X9 if measure_text(label, FONT_4X9, spacing=1)[0] + 1 <= 52 else FONT_3X7
        draw_centered(
            im,
            (3, y0 + 6, 56, y0 + 18),
            label,
            font,
            fg=1,
            shadow=2,
            shadow_offsets=((1, 0), (0, 1), (1, 1)),
            spacing=1,
        )


def gen_pokenav_option(im: Image.Image, label: str, start_x: int) -> None:
    """Localize a 32x64 PokeNav option button (4x 32x16 -> 128x16)."""
    canvas = stitch_blocks(im, 32, 16, 4, start_block=0)
    bg = canvas.getpixel((110, 6))
    bot_border = canvas.getpixel((110, 14))
    # Clear old text area while preserving any left-side square icon when start_x == 16
    clear_x0 = 15 if start_x >= 16 else 7
    fill_rect(canvas, (clear_x0, 2, 124, 14), bg)
    # Also restore clean bottom border rows 14..15 (clears subscript PKMN on party.png)
    fill_rect(canvas, (clear_x0, 14, 124, 16), bot_border)
    # Keep text neatly inside x=start_x..104 so it fits on the PokeNav option bar
    avail = 96 - start_x
    font = FONT_5X9 if measure_text(label, FONT_5X9, spacing=1)[0] + 1 <= avail else FONT_4X9
    draw_text(
        canvas,
        start_x,
        4,
        label,
        font,
        fg=1,
        shadow=2,
        shadow_offsets=((1, 0), (0, 1), (1, 1)),
        spacing=1,
        clip=(clear_x0, 2, 124, 14),
    )
    unstitch_blocks(im, canvas, 32, 16, 4, start_block=0)


def gen_pokeblock_updown(im: Image.Image) -> None:
    """Localize graphics/pokeblock/use_screen/updown.png (32x32): UP->HOCH, DOWN->TIEF."""
    # Top half (y=0..15): 'UP' (fg=1, outline=2, bg=0) -> 'HOCH'
    fill_rect(im, (0, 0, 32, 16), 0)
    draw_centered(im, (1, 2, 31, 14), "HOCH", FONT_5X9, fg=1, outline=2, spacing=1)
    # Bottom half (y=16..31): 'DOWN' (fg=1, outline=3, bg=0) -> 'TIEF'
    fill_rect(im, (0, 16, 32, 32), 0)
    draw_centered(im, (1, 18, 31, 30), "TIEF", FONT_5X9, fg=1, outline=3, spacing=1)


# ---------------------------------------------------------------------------
# Category 8: Contest UI (graphics/contest/)
# ---------------------------------------------------------------------------

def gen_contest_applause(im: Image.Image) -> None:
    """Localize graphics/contest/applause.png (64x32): APPLAUSE -> APPLAUS."""
    fill_rect(im, (7, 7, 50, 14), 4)  # cream interior bg=4, orange-red text=5
    draw_centered(im, (7, 7, 50, 14), "APPLAUS", FONT_4X7, fg=5, spacing=1)


def gen_contest_nextturn(im: Image.Image) -> None:
    """Localize graphics/contest/nextturn.png (64x8): NEXT TURN -> NÄ. RUNDE."""
    fill_rect(im, (1, 1, 57, 7), 8)  # dark bg=8, white fg=15
    draw_text(im, 3, 2, "NÄ. RUNDE", FONT_3X5, fg=15, spacing=1, clip=(1, 1, 57, 7))


def gen_contest_interface(im: Image.Image) -> None:
    """Localize graphics/contest/interface.png (128x128)."""
    # 1. APPEAL (72..103, 8..15) bg=33, fg=42 -> AUSDR.
    fill_rect(im, (72, 8, 104, 16), 33)
    draw_centered(im, (72, 9, 104, 15), "AUSDR.", FONT_3X5, fg=42, spacing=1)

    # 2. JAM (72..103, 16..23) bg=44, fg=42 -> STÖR.
    fill_rect(im, (72, 16, 104, 24), 44)
    draw_centered(im, (72, 17, 104, 23), "STÖR.", FONT_3X5, fg=42, spacing=1)

    # 3. Contest category banners (38x14 interiors; white fg=77, colored shadow, colored bg):
    banners = [
        ((41, 33, 79, 47), "SCHÖN", 69, 68),   # BEAUTY -> SCHÖN
        ((81, 33, 119, 47), "ANMUT", 72, 71),  # CUTE   -> ANMUT
        ((81, 49, 119, 63), "KLUG", 74, 73),   # SMART  -> KLUG
        ((81, 65, 119, 79), "STARK", 76, 75),  # TOUGH  -> STARK
    ]
    for box, label, bg, sh in banners:
        fill_rect(im, box, bg)
        font = FONT_BOLD_10 if measure_text(label, FONT_BOLD_10, spacing=1)[0] + 1 <= (box[2] - box[0] - 2) else FONT_BOLD_5X10
        draw_centered(im, box, label, font, fg=77, shadow=sh, shadow_offsets=((1, 1),), spacing=1)

    # 4. APPLAUSE (56..95, 80..87): yellow bg=54, orange fg=49 -> APPLAUS
    fill_rect(im, (56, 80, 96, 88), 54)
    draw_centered(im, (56, 80, 96, 88), "APPLAUS", FONT_4X7, fg=49, spacing=1)


def gen_contest_results_tiles(im: Image.Image) -> None:
    """Localize graphics/contest/results_screen/tiles.png (128x128)."""
    # Each 16-color subpalette uses: bg=base+8, shadow=base+9, white fg=base+1.
    banners = [
        ((80, 0, 120, 16), "MEISTER", 8, 1, 9),       # MASTER  -> MEISTER
        ((88, 48, 120, 64), "RANG", 8, 1, 9),         # RANK    -> RANG
        ((40, 96, 80, 112), "SCHÖN", 24, 17, 25),     # BEAUTY  -> SCHÖN
        ((80, 96, 120, 112), "ANMUT", 40, 33, 41),    # CUTE    -> ANMUT
        ((0, 112, 40, 128), "KLUG", 56, 49, 57),      # SMART   -> KLUG
        ((40, 112, 80, 128), "STARK", 72, 65, 73),    # TOUGH   -> STARK
        ((80, 112, 128, 128), "WETTBEW.", 8, 1, 9),   # CONTEST -> WETTBEW.
    ]
    for box, label, bg, fg, sh in banners:
        fill_rect(im, box, bg)
        avail = box[2] - box[0] - 2
        if measure_text(label, FONT_BOLD_10, spacing=1)[0] + 1 <= avail:
            font = FONT_BOLD_10
        elif measure_text(label, FONT_BOLD_5X10, spacing=1)[0] + 1 <= avail:
            font = FONT_BOLD_5X10
        else:
            font = FONT_4X9
        draw_centered(im, box, label, font, fg=fg, shadow=sh, shadow_offsets=((1, 1),), spacing=1)


# ---------------------------------------------------------------------------
# Master generation manifest
# ---------------------------------------------------------------------------

def build_manifest() -> list[tuple[str, Callable[[Image.Image], None]]]:
    """Return ordered list of (relative_png_path, transform_fn) for every German UI overlay."""
    tasks: list[tuple[str, Callable[[Image.Image], None]]] = []

    # 1. All Type & Contest badges (26)
    for rel, label in TYPE_BADGE_LABELS.items():
        tasks.append((rel, lambda im, lbl=label: gen_type_badge(im, lbl)))

    # 2. Interface (2)
    tasks.append(("interface/status_icons.png", gen_interface_status_icons))
    tasks.append(("interface/menu_info.png", gen_interface_menu_info))

    # 3. Battle Interface (8)
    tasks.append(("battle_interface/hpbar.png", gen_battle_hpbar))
    tasks.append(("battle_interface/healthbox_singles_player.png", gen_battle_healthbox_singles_player))
    for sname in ("status.png", "status2.png", "status3.png", "status4.png"):
        tasks.append((f"battle_interface/{sname}", gen_battle_status))
    tasks.append(("battle_interface/move_info_window_l.png", gen_battle_move_info_window))
    tasks.append(("battle_interface/move_info_window_r.png", gen_battle_move_info_window))

    # 4. Naming Screen (4)
    tasks.append(("naming_screen/back_button.png", gen_naming_back_button))
    tasks.append(("naming_screen/page_swap_upper.png", lambda im: gen_naming_page_swap(im, "GROSS", fg=1, shadow=6, bg=7)))
    tasks.append(("naming_screen/page_swap_lower.png", lambda im: gen_naming_page_swap(im, "klein", fg=1, shadow=8, bg=9)))
    tasks.append(("naming_screen/page_swap_others.png", lambda im: gen_naming_page_swap(im, "etc.", fg=1, shadow=10, bg=11)))

    # 5. Party Menu, Summary Screen, Trainer Card, Bag, Shop, Pokémon Storage (8)
    tasks.append(("party_menu/bg.png", gen_party_menu_bg))
    tasks.append(("summary_screen/tiles.png", gen_summary_screen_tiles))
    tasks.append(("trainer_card/tiles.png", gen_trainer_card_tiles))
    tasks.append(("trainer_card/frlg/tiles.png", gen_trainer_card_frlg_tiles))
    tasks.append(("bag/hm.png", gen_bag_hm))
    tasks.append(("bag/check_berry.png", gen_bag_check_berry))
    tasks.append(("shop/money.png", gen_shop_money))
    tasks.append(("pokemon_storage/menu.png", gen_pokemon_storage_menu))

    # 6. Pokédex (4)
    tasks.append(("pokedex/area_unknown.png", gen_pokedex_area_unknown))
    tasks.append(("pokedex/interface.png", gen_pokedex_interface))
    tasks.append(("pokedex/menu.png", gen_pokedex_menu))
    tasks.append(("pokedex/search_menu.png", gen_pokedex_search_menu))

    # 7. PokéNav & Pokéblock (28)
    tasks.append(("pokenav/condition/cancel.png", gen_pokenav_condition_cancel))
    tasks.append(("pokenav/condition/graph.png", gen_condition_graph))
    tasks.append(("pokenav/region_map/city_zoom_text.png", gen_pokenav_city_zoom_text))
    tasks.append(("pokenav/left_headers/hoenn_map.png", gen_pokenav_hoenn_map_header))
    for rel, label in POKENAV_SUBMENU_HEADERS.items():
        tasks.append((rel, lambda im, lbl=label: gen_pokenav_submenu_header(im, lbl)))
    for rel, label in POKENAV_MAIN_HEADERS.items():
        tasks.append((rel, lambda im, lbl=label: gen_pokenav_main_header(im, lbl)))
    for rel, (label, sx) in POKENAV_OPTIONS.items():
        tasks.append((rel, lambda im, lbl=label, x=sx: gen_pokenav_option(im, lbl, x)))
    tasks.append(("pokeblock/use_screen/graph.png", gen_condition_graph))
    tasks.append(("pokeblock/use_screen/updown.png", gen_pokeblock_updown))

    # 8. Contest (4)
    tasks.append(("contest/applause.png", gen_contest_applause))
    tasks.append(("contest/nextturn.png", gen_contest_nextturn))
    tasks.append(("contest/interface.png", gen_contest_interface))
    tasks.append(("contest/results_screen/tiles.png", gen_contest_results_tiles))

    return tasks


def render_contact_sheets(src_dir: Path, out_dir: Path, preview_dir: Path, rel_paths: list[str]) -> list[Path]:
    """Render enlarged 4x EN-vs-DE visual QA contact sheets into `preview_dir`."""
    preview_dir.mkdir(parents=True, exist_ok=True)
    groups: dict[str, list[str]] = {
        "01_types_badges": [r for r in rel_paths if r.startswith("types/")],
        "02_core_battle_naming_status": [
            r for r in rel_paths
            if r.startswith(("interface/", "battle_interface/", "naming_screen/", "party_menu/", "bag/", "shop/"))
        ],
        "03_summary_tc_storage_pokedex": [
            r for r in rel_paths
            if r.startswith(("summary_screen/", "trainer_card/", "pokemon_storage/", "pokedex/"))
        ],
        "04_pokenav_pokeblock_contest": [
            r for r in rel_paths
            if r.startswith(("pokenav/", "pokeblock/", "contest/"))
        ],
    }

    written: list[Path] = []
    for name, items in groups.items():
        if not items:
            continue
        scale = 4
        pad = 12
        label_h = 16
        pairs: list[tuple[str, Image.Image, Image.Image]] = []
        for rel in items:
            en_im = Image.open(src_dir / rel).convert("RGB")
            de_im = Image.open(out_dir / rel).convert("RGB")
            # For ultra-tall sprites like pokedex/interface.png, show stitched/cropped text strips
            if rel == "pokedex/interface.png":
                # Extract the 4 localized bands side-by-side for clean inspection
                en_strip = Image.new("RGB", (32 * 4, 32), (40, 44, 52))
                de_strip = Image.new("RGB", (32 * 4, 32), (40, 44, 52))
                for idx, (y0, h) in enumerate(((80, 16), (112, 16), (128, 32), (192, 32))):
                    en_strip.paste(en_im.crop((0, y0, 32, y0 + h)), (idx * 32, 0))
                    de_strip.paste(de_im.crop((0, y0, 32, y0 + h)), (idx * 32, 0))
                en_im, de_im = en_strip, de_strip
            # For stitched PokeNav options/headers, show them assembled horizontally as displayed in-game!
            elif rel.startswith("pokenav/options/"):
                en_im = stitch_blocks(Image.open(src_dir / rel), 32, 16, 4).convert("RGB")
                de_im = stitch_blocks(Image.open(out_dir / rel), 32, 16, 4).convert("RGB")
            elif rel.startswith("pokenav/left_headers/") and rel != "pokenav/left_headers/hoenn_map.png":
                raw_en = Image.open(src_dir / rel)
                raw_de = Image.open(out_dir / rel)
                if raw_en.size == (32, 64):
                    en_im = stitch_blocks(raw_en, 32, 16, 2).convert("RGB")
                    de_im = stitch_blocks(raw_de, 32, 16, 2).convert("RGB")
                elif raw_en.size == (64, 64):
                    en_im = stitch_blocks(raw_en, 64, 32, 2).convert("RGB")
                    de_im = stitch_blocks(raw_de, 64, 32, 2).convert("RGB")
            elif rel == "pokeblock/use_screen/condition.png":
                en_im = stitch_blocks(Image.open(src_dir / rel), 64, 32, 2).convert("RGB")
                de_im = stitch_blocks(Image.open(out_dir / rel), 64, 32, 2).convert("RGB")
            elif rel == "pokedex/area_unknown.png":
                en_im = stitch_blocks(Image.open(src_dir / rel), 32, 32, 3).convert("RGB")
                de_im = stitch_blocks(Image.open(out_dir / rel), 32, 32, 3).convert("RGB")
            pairs.append((rel, en_im, de_im))

        cols = 2 if name == "01_types_badges" else 1
        rows = [pairs[i : i + cols] for i in range(0, len(pairs), cols)]
        row_h = [max(im.height * scale + label_h for _, im, _ in r) for r in rows]
        row_w = [sum(max(im.width * scale * 2 + 12, 320) + pad for _, im, _ in r) + pad for r in rows]
        canvas = Image.new("RGB", (max(row_w), sum(h + pad for h in row_h) + pad), (32, 36, 44))
        draw = ImageDraw.Draw(canvas)
        y = pad
        for r, rh in zip(rows, row_h):
            x = pad
            for rel, en_im, de_im in r:
                cell_w = max(en_im.width * scale * 2 + 12, 320)
                draw.text((x, y), f"{rel}  [EN -> DE]", fill=(235, 240, 245))
                s_en = en_im.resize((en_im.width * scale, en_im.height * scale), Image.NEAREST)
                s_de = de_im.resize((de_im.width * scale, de_im.height * scale), Image.NEAREST)
                canvas.paste(s_en, (x, y + label_h))
                canvas.paste(s_de, (x + s_en.width + 12, y + label_h))
                draw.rectangle([x - 1, y + label_h - 1, x + s_en.width, y + label_h + s_en.height], outline=(90, 100, 120))
                dx = x + s_en.width + 12
                draw.rectangle([dx - 1, y + label_h - 1, dx + s_de.width, y + label_h + s_de.height], outline=(100, 200, 130))
                x += cell_w + pad
            y += rh + pad
        out_png = preview_dir / f"{name}.png"
        canvas.save(out_png)
        written.append(out_png)
    return written


def generate_all(src_dir: Path, out_dir: Path, preview_dir: Path | None = None) -> list[str]:
    """Generate all localized German GBA UI PNGs from `src_dir` into `out_dir`."""
    manifest = build_manifest()
    generated: list[str] = []
    for rel, fn in manifest:
        src_path = src_dir / rel
        if not src_path.is_file():
            raise FileNotFoundError(f"Missing source graphic: {src_path}")
        im, pal, save_kwargs = load_indexed(src_path)
        fn(im)
        out_path = out_dir / rel
        save_verified(im, out_path, src_path, pal, save_kwargs)
        generated.append(rel)

    if preview_dir is not None:
        render_contact_sheets(src_dir, out_dir, preview_dir, generated)
    return generated


def default_source_dir() -> Path:
    local = ROOT / ".local" / "pokeemerald-expansion" / "graphics"
    if local.is_dir():
        return local
    staged = Path("/tmp/m19_1_r3/prep_en/graphics")
    if staged.is_dir():
        return staged
    return local


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=default_source_dir(),
        help="Source graphics directory (pokeemerald-expansion/graphics or staged prep_en/graphics)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT,
        help="Output overlay directory (default: l10n/de/graphics)",
    )
    parser.add_argument(
        "--preview-dir",
        type=Path,
        default=None,
        help="Optional directory for 4x EN-vs-DE visual QA contact sheets",
    )
    args = parser.parse_args(argv)

    generated = generate_all(args.source_dir, args.out_dir, preview_dir=args.preview_dir)
    print(f"Generated {len(generated)} localized German GBA UI PNGs in {args.out_dir}")
    if args.preview_dir is not None:
        print(f"Rendered 4x EN-vs-DE contact sheets in {args.preview_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
