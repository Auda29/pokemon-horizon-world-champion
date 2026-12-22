#!/usr/bin/env python3
"""Asset-free verification tests for M19.2D German GBA 4bpp UI graphics overlays."""

from __future__ import annotations

import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import l10n_gen_de_graphics  # noqa: E402

DE_GFX_DIR = ROOT / "l10n" / "de" / "graphics"
LOCAL_SOURCE_GFX_DIR = ROOT / ".local" / "pokeemerald-expansion" / "graphics"

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

REQUIRED_OVERLAYS = (
    # All 18 German Type badges + mystery/none/stellar + 5 Contest badges
    "types/normal.png",
    "types/fight.png",
    "types/flying.png",
    "types/poison.png",
    "types/ground.png",
    "types/rock.png",
    "types/bug.png",
    "types/ghost.png",
    "types/steel.png",
    "types/fire.png",
    "types/water.png",
    "types/grass.png",
    "types/electric.png",
    "types/psychic.png",
    "types/ice.png",
    "types/dragon.png",
    "types/dark.png",
    "types/fairy.png",
    "types/mystery.png",
    "types/none.png",
    "types/stellar.png",
    "types/contest_cool.png",
    "types/contest_beauty.png",
    "types/contest_cute.png",
    "types/contest_smart.png",
    "types/contest_tough.png",
    # Core status icons & TM/HM menu info
    "interface/status_icons.png",
    "interface/menu_info.png",
    # Battle HP/EXP & status sheets
    "battle_interface/hpbar.png",
    "battle_interface/healthbox_singles_player.png",
    "battle_interface/status.png",
    "battle_interface/status2.png",
    "battle_interface/status3.png",
    "battle_interface/status4.png",
    "battle_interface/move_info_window_l.png",
    "battle_interface/move_info_window_r.png",
    # Naming screen buttons
    "naming_screen/back_button.png",
    "naming_screen/page_swap_upper.png",
    "naming_screen/page_swap_lower.png",
    "naming_screen/page_swap_others.png",
    # Party, Summary, Trainer Card, Bag, Shop, Storage
    "party_menu/bg.png",
    "summary_screen/tiles.png",
    "trainer_card/tiles.png",
    "trainer_card/frlg/tiles.png",
    "bag/hm.png",
    "bag/check_berry.png",
    "shop/money.png",
    "pokemon_storage/menu.png",
    # Pokédex
    "pokedex/area_unknown.png",
    "pokedex/interface.png",
    "pokedex/menu.png",
    "pokedex/search_menu.png",
    # PokéNav & Pokéblock
    "pokenav/condition/cancel.png",
    "pokenav/condition/graph.png",
    "pokenav/region_map/city_zoom_text.png",
    "pokenav/left_headers/hoenn_map.png",
    "pokenav/left_headers/condition.png",
    "pokenav/left_headers/beauty.png",
    "pokenav/left_headers/cute.png",
    "pokenav/left_headers/smart.png",
    "pokenav/left_headers/tough.png",
    "pokenav/options/cancel.png",
    "pokenav/options/condition.png",
    "pokeblock/use_screen/condition.png",
    "pokeblock/use_screen/graph.png",
    "pokeblock/use_screen/updown.png",
    # Contest
    "contest/applause.png",
    "contest/nextturn.png",
    "contest/interface.png",
    "contest/results_screen/tiles.png",
)


def _read_png_ihdr(path: Path) -> tuple[int, int, int, int]:
    """Return (width, height, bit_depth, color_type) directly from a PNG's IHDR chunk."""
    raw = path.read_bytes()
    if not raw.startswith(PNG_SIGNATURE):
        raise AssertionError(f"{path}: invalid PNG signature")
    length, chunk_type = struct.unpack(">I4s", raw[8:16])
    if chunk_type != b"IHDR" or length != 13:
        raise AssertionError(f"{path}: malformed IHDR chunk ({chunk_type!r}, len={length})")
    width, height, bit_depth, color_type = struct.unpack(">IIBB", raw[16:26])
    return width, height, bit_depth, color_type


class TestL10nDeGraphics(unittest.TestCase):
    def setUp(self) -> None:
        self.assertTrue(DE_GFX_DIR.is_dir(), f"Missing localized graphics directory: {DE_GFX_DIR}")
        self.pngs = sorted(DE_GFX_DIR.rglob("*.png"))
        self.assertGreater(len(self.pngs), 0, "Expected localized PNG overlays under l10n/de/graphics/")

    def test_no_non_png_stray_files(self) -> None:
        all_files = sorted(p for p in DE_GFX_DIR.rglob("*") if p.is_file())
        non_png = [p.relative_to(DE_GFX_DIR).as_posix() for p in all_files if p.suffix.lower() != ".png"]
        self.assertEqual(non_png, [], f"Unexpected non-PNG files under l10n/de/graphics/: {non_png}")

    def test_required_overlays_present_and_match_generator_manifest(self) -> None:
        actual = {p.relative_to(DE_GFX_DIR).as_posix() for p in self.pngs}
        missing = [rel for rel in REQUIRED_OVERLAYS if rel not in actual]
        self.assertEqual(missing, [], f"Missing required German UI graphics: {missing}")

        manifest_paths = {rel for rel, _ in l10n_gen_de_graphics.build_manifest()}
        self.assertEqual(
            actual,
            manifest_paths,
            "Committed PNGs under l10n/de/graphics/ must match l10n_gen_de_graphics.build_manifest() exactly",
        )

    def test_every_png_is_valid_gba_indexed_4bpp_compatible(self) -> None:
        for path in self.pngs:
            rel = path.relative_to(DE_GFX_DIR).as_posix()
            with self.subTest(asset=rel):
                self.assertGreater(path.stat().st_size, 0, f"{rel}: empty file")

                ihdr_w, ihdr_h, bit_depth, color_type = _read_png_ihdr(path)
                # gbagfx requires indexed palette (color_type == 3) and bit_depth in {1, 2, 4, 8}.
                self.assertEqual(color_type, 3, f"{rel}: PNG color_type={color_type}, expected 3 (indexed palette)")
                self.assertIn(bit_depth, (1, 2, 4, 8), f"{rel}: unsupported gbagfx bit_depth={bit_depth}")

                with Image.open(path) as im:
                    self.assertEqual(im.mode, "P", f"{rel}: expected mode 'P', got {im.mode!r}")
                    self.assertEqual(im.size, (ihdr_w, ihdr_h))
                    w, h = im.size
                    self.assertGreater(w, 0)
                    self.assertGreater(h, 0)
                    self.assertEqual(w % 8, 0, f"{rel}: width {w} is not a multiple of 8px GBA tile size")
                    self.assertEqual(h % 8, 0, f"{rel}: height {h} is not a multiple of 8px GBA tile size")

                    pal = im.getpalette()
                    self.assertIsNotNone(pal, f"{rel}: missing palette")
                    assert pal is not None
                    self.assertEqual(len(pal) % 3, 0)
                    num_colors = len(pal) // 3
                    self.assertGreaterEqual(num_colors, 2, f"{rel}: palette has <2 colors")
                    self.assertLessEqual(num_colors, 256, f"{rel}: palette has >256 colors")

                    lo, hi = im.getextrema()
                    self.assertGreaterEqual(lo, 0)
                    self.assertLess(hi, num_colors, f"{rel}: pixel index {hi} exceeds palette size {num_colors}")
                    self.assertNotEqual(lo, hi, f"{rel}: image has uniform single color index ({lo})")

    def test_type_badges_exact_gba_dimensions_and_16_color_palette(self) -> None:
        for rel in l10n_gen_de_graphics.TYPE_BADGE_LABELS:
            path = DE_GFX_DIR / rel
            with self.subTest(badge=rel):
                self.assertTrue(path.is_file(), f"Missing type badge {rel}")
                with Image.open(path) as im:
                    self.assertEqual(im.mode, "P")
                    self.assertEqual(im.size, (32, 16), f"{rel}: expected 32x16 GBA type badge")
                    pal = im.getpalette()
                    self.assertIsNotNone(pal)
                    assert pal is not None
                    self.assertEqual(len(pal) // 3, 16, f"{rel}: expected 16-color 4bpp palette")
                    # Top/bottom transparent framing rows use index 0
                    px = im.load()
                    self.assertEqual(px[0, 0], 0)
                    self.assertEqual(px[31, 0], 0)
                    self.assertEqual(px[0, 15], 0)
                    self.assertEqual(px[31, 15], 0)

    def test_generator_fonts_well_formed_and_cover_german_umlauts(self) -> None:
        fonts = (
            ("FONT_3X5", l10n_gen_de_graphics.FONT_3X5, 5, ("Ä", "Ö", "Ü")),
            ("FONT_4X7", l10n_gen_de_graphics.FONT_4X7, 7, ("Ä", "Ö", "Ü", "ä", "ö", "ü", "ß", "é")),
            ("FONT_3X7", l10n_gen_de_graphics.FONT_3X7, 7, ("Ä", "Ö", "Ü")),
            ("FONT_5X9", l10n_gen_de_graphics.FONT_5X9, 9, ("Ä", "Ö", "Ü", "é")),
            ("FONT_4X9", l10n_gen_de_graphics.FONT_4X9, 9, ("Ä", "Ö", "Ü", "é")),
        )
        for name, font, expected_h, required_chars in fonts:
            with self.subTest(font=name):
                for ch in required_chars:
                    self.assertIn(ch, font, f"{name} missing German character {ch!r}")
                for ch, rows in font.items():
                    self.assertEqual(len(rows), expected_h, f"{name}[{ch!r}] height {len(rows)} != {expected_h}")
                    widths = {len(r) for r in rows}
                    self.assertEqual(len(widths), 1, f"{name}[{ch!r}] inconsistent row widths: {widths}")

    def test_default_source_dir_has_no_hardcoded_tmp_fallback(self) -> None:
        self.assertEqual(l10n_gen_de_graphics.default_source_dir(), LOCAL_SOURCE_GFX_DIR)
        source = (ROOT / "tools" / "l10n_gen_de_graphics.py").read_text(encoding="utf-8")
        self.assertNotIn("/tmp/", source)

    def test_matches_local_source_dimensions_palette_and_generator_determinism(self) -> None:
        """When .local/pokeemerald-expansion/graphics exists, verify byte-exact palette & determinism."""
        if not LOCAL_SOURCE_GFX_DIR.is_dir():
            self.skipTest("Asset-free CI environment (.local/pokeemerald-expansion/graphics not present)")

        for path in self.pngs:
            rel = path.relative_to(DE_GFX_DIR).as_posix()
            src_path = LOCAL_SOURCE_GFX_DIR / rel
            with self.subTest(asset=rel):
                self.assertTrue(src_path.is_file(), f"Overlay {rel} has no matching source PNG at {src_path}")
                with Image.open(src_path) as src, Image.open(path) as dst:
                    self.assertEqual(dst.mode, src.mode, f"{rel}: mode mismatch")
                    self.assertEqual(dst.size, src.size, f"{rel}: dimension mismatch")
                    self.assertEqual(
                        dst.getpalette(),
                        src.getpalette(),
                        f"{rel}: palette RGB entries must match source PNG byte-for-byte",
                    )

        with tempfile.TemporaryDirectory() as tmp:
            tmp_out = Path(tmp) / "de_gfx"
            generated = l10n_gen_de_graphics.generate_all(LOCAL_SOURCE_GFX_DIR, tmp_out)
            self.assertEqual(len(generated), len(self.pngs))
            for rel in generated:
                committed_sha = hashlib.sha256((DE_GFX_DIR / rel).read_bytes()).hexdigest()
                rebuilt_sha = hashlib.sha256((tmp_out / rel).read_bytes()).hexdigest()
                self.assertEqual(committed_sha, rebuilt_sha, f"{rel}: non-deterministic generator output")


if __name__ == "__main__":
    unittest.main()
