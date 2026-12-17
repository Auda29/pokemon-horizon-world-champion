"""Asset-free checks for M5 door frames, scratch selection and tread packing."""

from importlib.util import find_spec
from pathlib import Path
from struct import pack, unpack_from
import tempfile
import unittest

from tools.ds_to_gba import doors_m5 as fx


class DoorFrames(unittest.TestCase):
    def test_scratch_must_be_contiguous_and_disjoint(self):
        for blocked, expected in ((set(), 1016), (set(range(1020, 1024)), 1012),
                                  (set(range(544, 1024)), 536), ({1017, 1010}, 1002)):
            self.assertEqual(fx.scratch(blocked), expected)
        with self.assertRaises(ValueError):
            fx.scratch(set(range(512, 1024, 8)))

    def test_panels_keep_jambs_and_clear_both_layers(self):
        tiles = [bytes([v]) * 64 for v in (1, 2, 1, 2, 4, 5, 4, 5)]
        for sliding in (True, False):
            with self.subTest(sliding=sliding):
                data = fx.door_frames(tiles, (2, 1, 14, 14), sliding, [9]*4 + [0]*4)
                self.assertEqual(len(data), 3 * 256)
                previous = 0
                for start in range(0, 768, 256):
                    frame = data[start:start+256]
                    def pixel(x, y, layer):
                        tile = layer * 4 + y // 8 * 2 + x // 8
                        byte = frame[32 * tile + y % 8 * 4 + x % 8 // 2]
                        return byte >> (4 * (x % 2)) & 15
                    gaps = [x for x in range(16) if pixel(x, 5, 0) == 9]
                    self.assertGreater(len(gaps), previous)
                    previous = len(gaps)
                    self.assertEqual(gaps, [x for x in range(16) if pixel(x, 5, 1) == 0])
                    self.assertEqual(gaps[0] + gaps[-1] == 15, sliding or start == 512)
                    for x, y in ((1, 7), (14, 7), (7, 0), (8, 14)):
                        self.assertEqual(pixel(x, y, 1), 4 + x // 8)
                self.assertEqual(previous, 12)

    def test_shutter_moves_up_without_replacing_the_floor(self):
        tiles = [bytes([2])*64]*4 + [bytes(range(1, 9))[i:i+1]*64 for i in range(4)]
        frames = fx.door_frames(tiles, (0, 0, 16, 3), True, [1]*4 + [0]*4, True)
        for phase in range(3):
            foreground = frames[phase*256+128:phase*256+160]
            self.assertEqual(foreground.count(0), (phase+1)*4)
            self.assertEqual(foreground[-20:], bytes([17])*20)

    def test_static_frames_are_rejected(self):
        with self.assertRaises(ValueError):
            fx.door_frames([bytes(64)]*8, (1, 1, 15, 14), True, [0]*8)


@unittest.skipUnless(find_spec("PIL"), "Pillow required for tile conversion")
class EscalatorPacking(unittest.TestCase):
    def test_flip_bits_and_bank_boundary(self):
        from PIL import Image
        image = Image.new("P", (128, 8))
        image.putpixel((0, 0), 9)
        for flip, index in ((0, 0), (1024, 7), (2048, 56), (3072, 63)):
            self.assertEqual(fx.tile_pixels(image, 640 | flip, 640)[index], 9)
        with self.assertRaises(ValueError):
            fx.tile_pixels(image, 639, 640)

    def test_append_treads_preserves_original_bank_and_warp_attributes(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            (tree / "include").mkdir()
            root = tree / "data/tilesets/secondary"
            primary = root.parent / "primary/johto_kanto15"
            primary.mkdir(parents=True)
            (primary / "metatiles.bin").write_bytes(bytes(16))
            dst, src = root / "johto_kanto15", root / "pokemon_center_frlg"
            for bank, size in ((dst, 512), (src, 384)):
                bank.mkdir(parents=True)
                image = Image.new("P", (128, size // 2))
                image.putpalette([v for i in range(16) for v in (i, i, i)])
                for n in range(3):
                    image.paste(n+1, (n*8, 0, n*8+8, 8))
                image.save(bank / "tiles.png", bits=4)
            cells = pack("<8H", *([0x8200]*4 + [0xB200]*4)) * 100
            attrs = bytes(range(200))
            (dst / "metatiles.bin").write_bytes(cells)
            (dst / "metatile_attributes.bin").write_bytes(attrs)
            data = bytearray(384 * 16)
            for _, *phases in fx.TREADS:
                for i, index in enumerate(phases):
                    offset = (index - 640) * 16 + 8
                    data[offset:offset+8] = pack("<4H", *([640+i]*4))
            (src / "metatiles.bin").write_bytes(data)
            fx.install_treads(tree)
            result = (dst / "metatiles.bin").read_bytes()
            extended = (dst / "metatile_attributes.bin").read_bytes()
            self.assertEqual(result[:len(cells)], cells)
            self.assertEqual(extended[:len(attrs)], attrs)
            self.assertEqual(len(result), len(cells) + 14 * 16)
            for i, (idle, *_) in enumerate(fx.TREADS):
                offset = (idle - 512) * 2
                self.assertEqual(extended[200+i*4:204+i*4], attrs[offset:offset+2]*2)
                for phase in range(2):
                    refs = unpack_from("<8H", result, len(cells) + i*32 + phase*16)
                    self.assertEqual(refs[:4], (0x8200,)*4)
                    self.assertEqual(refs[4:], (0xB201 + phase,)*4)
