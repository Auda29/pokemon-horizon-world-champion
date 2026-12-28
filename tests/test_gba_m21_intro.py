"""No ROM, donor assets or native toolchain required."""

import struct
import tempfile
import unittest
from pathlib import Path

from tools.ds_to_gba import intro_m21_m5 as intro


class IntroAssets(unittest.TestCase):
    def generate(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            (tree / "graphics").mkdir()
            intro.install(tree)
            return {p.name: p.read_bytes() for p in (tree / "graphics/horizon_intro").iterdir()}

    def test_assets_and_vram(self):
        files = self.generate()
        self.assertEqual(self.generate(), files)
        self.assertEqual(len(files["spark.4bpp"]), 3 * 4 * 32)
        for scene, banks, screens in (("ocean", 3, 2), ("flight", 1, 4), ("stadium", 5, 4)):
            with self.subTest(scene=scene):
                tiles = files[scene + ".4bpp"]
                maps = files[scene + ".bin"]
                pal = files[scene + ".gbapal"]
                self.assertEqual(len(pal), 32 * banks * (4 if scene == "flight" else 1))
                self.assertLessEqual(len(pal), 512)
                self.assertTrue(all(c < 0x8000 for c, in struct.iter_unpack("<H", pal)))
                self.assertEqual(len(maps), screens * 2048)
                self.assertLessEqual(28 * 2048 + len(maps), 65536)
                self.assertLessEqual(len(tiles), 2 * 16384)
                for screen in range(screens):
                    atlas = tiles
                    if scene == "stadium" and screen == 3:
                        atlas = files["arena.4bpp"]
                        self.assertLessEqual(len(atlas), 16384)
                        self.assertLessEqual(2 * 16384 + len(atlas), 28 * 2048)
                    self.assertEqual(atlas[:32], bytes(32))
                    self.assertEqual(len(atlas) % 32, 0)
                    page = maps[2048 * screen:2048 * (screen + 1)]
                    for entry, in struct.iter_unpack("<H", page):
                        self.assertLess(entry & 1023, len(atlas) // 32)
                        self.assertLess(entry >> 12, banks)
                if scene == "stadium":
                    left, right = (struct.unpack_from("<1024H", maps, i * 2048) for i in (1, 2))
                    self.assertEqual(right, tuple(left[i ^ 31] ^ 0x400 for i in range(1024)))

    def test_invalid_inputs(self):
        image = intro.canvas()
        with self.assertRaises(ValueError):
            intro.pack_layers([(image, 16)])
        image.putpixel((0, 0), 16)
        with self.assertRaises(ValueError):
            intro.pack_layers([(image, 0)])
        with self.assertRaises(ValueError):
            intro.palette([(0, 0, 0)] * 16)
        with self.assertRaises(ValueError):
            intro.palette(*([[]] * 17))
        # One distinct asymmetric tile per cell, plus the reserved blank.
        for n in range(1024):
            x, y = (n % 32) * 8, (n // 32) * 8
            for i in range(3):
                image.putpixel((x + i, y), (n >> (4 * i)) & 15)
            image.putpixel((x, y + 1), 1)
        with self.assertRaisesRegex(ValueError, "tile overflow"):
            intro.pack_layers([(image, 0)])


if __name__ == "__main__":
    unittest.main()
