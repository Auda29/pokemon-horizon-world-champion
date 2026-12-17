"""M4 Kanto compiler probes. Passing these does NOT qualify runtime maps."""
from collections import defaultdict
from dataclasses import replace
import ctypes
import json
from pathlib import Path
import re
import shutil
from struct import pack, unpack_from
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from ds_to_gba.frlg_adapter import FireRedSource, pack_pair
from ds_to_gba.frlg_runtime import (
    BehaviorTranslator, ENGINE_ADAPTERS, GENERAL, SECONDARY, animation_plan,
    emerald_behaviors, pack_animated_pair, reserved_ranges, write_animation_callback,
)
from ds_to_gba.kanto_m4 import ledger, translation_probe
from ds_to_gba.native_assembly import GENERAL_ANIMATION_RANGES, NativeBank, NativeLayout
from ds_to_gba.tilesets import BLANK_TILE, Metatile, TileRef, read_native_sheet


def attributes(output, cell):
    bank, index = divmod(cell, 512)
    return unpack_from('<H', (output.primary, output.secondary)[bank].files[
        'metatile_attributes.bin'], index * 2)[0]


class BehaviorSafetyTest(unittest.TestCase):
    def test_renamed_behaviors_and_unknowns_fail_closed(self):
        t = BehaviorTranslator('#define MB_WARP_DOOR 0x69\n#define MB_NORMAL 0x00\n'
                               '#define MB_SAND_CAVE 0x2B\n',
                               'enum { MB_NORMAL, MB_ANIMATED_DOOR, MB_CAVE, NUM_METATILE_BEHAVIORS };')
        self.assertEqual(t(0x69), 1)
        self.assertEqual(t(0), 0)
        with self.assertRaisesRegex(ValueError, 'Unknown FireRed'):
            t(0x1FF)
        self.assertEqual(t(0x2B), 2)
        for text in ('enum { MB_NORMAL = 7, NUM_METATILE_BEHAVIORS };',
                     'enum { MB_NORMAL, MB_NORMAL, NUM_METATILE_BEHAVIORS };', 'invalid'):
            with self.assertRaises(ValueError):
                emerald_behaviors(text)

    def test_encounters_remain_distinct_even_with_identical_art_behavior_and_layer(self):
        refs = (TileRef(1, 0),) * 8
        primary = NativeBank(Path('synthetic.png'), (BLANK_TILE, bytes([1] * 64)),
                             {0: tuple((n * 8,) * 3 for n in range(16))},
                             tuple(Metatile(refs, 0x39, 2, encounter) for encounter in (None, 0, 1, 2)))
        secondary = NativeBank(Path('empty.png'), (), {}, ())
        layout = NativeLayout(4, 1, (0, 1, 2, 3), primary, secondary, True)
        output = pack_pair(layout, range(4))
        self.assertEqual(len(set(output.cell_ids)), 4)
        self.assertEqual([attributes(output, c) for c in output.cell_ids],
                         [0x2039, 0x2839, 0x2939, 0x2A39])
        invalid = replace(layout, primary=replace(primary, metatiles=(replace(primary.metatiles[0], encounter_type=3),)))
        with self.assertRaisesRegex(ValueError, 'encounter type'):
            pack_pair(invalid, [0])

    def test_animation_reservations_include_all_60_emerald_and_70_firered_slots(self):
        ranges = reserved_ranges(GENERAL)
        slots = {i for r in ranges for i in range(r.first_tile, r.first_tile + r.tile_count)}
        self.assertEqual(len(slots), 84)
        emerald = {i for r in GENERAL_ANIMATION_RANGES for i in range(r.first_tile, r.first_tile + r.tile_count)}
        firered = set(range(416, 482)) | set(range(508, 512))
        self.assertEqual(len(emerald), 60)
        self.assertEqual(len(firered), 70)
        self.assertTrue(emerald <= slots and firered <= slots)
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            reserved_ranges((GENERAL[0], GENERAL[0]))
        for a in (replace(GENERAL[0], first_tile=500), replace(GENERAL[0], phase=16),
                  replace(GENERAL[0], period=0), replace(GENERAL[0], frame_order=())):
            with self.assertRaisesRegex(ValueError, 'invalid animation'):
                reserved_ranges((a,))


@unittest.skipUnless((ROOT / '.local/pokefirered').is_dir() and
                     (ROOT / '.local/pokeemerald-expansion').is_dir(), 'private donors unavailable')
class PinnedRuntimeCompilerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gba_build as build
        cls.donor = ROOT / '.local/pokefirered'
        cls.engine = ROOT / '.local/pokeemerald-expansion'
        lock = json.loads((ROOT / 'config/gba-engine.lock.json').read_text())
        build.verify_upstream(cls.donor, lock['donors']['kanto']['commit'])
        build.verify_upstream(cls.engine, lock['base_engine']['commit'])
        cls.source = FireRedSource(cls.donor)
        cls.translator = BehaviorTranslator((cls.donor / 'include/constants/metatile_behaviors.h').read_text(),
                                           (cls.engine / 'include/constants/metatile_behaviors.h').read_text())
        cls.groups = defaultdict(list)
        for row in ledger()['maps']:
            if row['disposition'] in {'import', 'retain_m3'}:
                cls.groups[row['primary'], row['secondary']].append(row)

    def test_gameplay_surfaces_have_explicit_emerald_ids_without_neutralization(self):
        # Numeric oracles are frozen independently of the parser and rename table.
        expected = {0x02: 0x02, 0x08: 0x08, 0x10: 0x10, 0x11: 0x2C, 0x13: 0x13,
                    0x20: 0x23, 0x23: 0x20, 0x2A: 0x4F,
                    0x38: 0x38, 0x39: 0x39, 0x3B: 0x3B,
                    0x54: 0x54, 0x55: 0x55, 0x56: 0x56, 0x57: 0x57, 0x58: 0x58,
                    0x60: 0x60, 0x61: 0x61, 0x66: 0x0F, 0x67: 0x67, 0x69: 0x69,
                    0x6C: 0xEB, 0x6D: 0xEC, 0x6E: 0xED, 0x6F: 0xEE,
                    0x80: 0x80, 0x81: 0xE1, 0x82: 0xE5, 0x84: 0x1D,
                    0x87: 0x1E, 0x88: 0x1F, 0x9A: 0xE4, 0xD0: 0xC8, 0xD1: 0xC9}
        for source, target in expected.items():
            self.assertEqual(self.translator(source), target, hex(source))
        for name in ('MB_SAND_CAVE',):
            value = next(n for n, s in self.translator.source.items() if s == name)
            self.assertEqual(self.translator(value), 8)
        # The full Emerald table has FRLG entries near its end. Do not infer
        # incompatibility from the original RSE portion of that table alone.
        donor = (self.donor / 'src/metatile_behavior.c').read_text()
        engine = (self.engine / 'src/metatile_behavior.c').read_text()
        self.assertRegex(donor, r'\[MB_FAST_WATER\]\s*= TRUE')
        self.assertRegex(engine, r'\[MB_FAST_WATER\]\s*=.*TILE_FLAG_SURFABLE')

    def test_every_packable_pair_preserves_behavior_encounters_layers_flips_and_dynamic_pixels(self):
        checked, blocked, animated_refs = 0, [], 0
        for (p, q), rows in sorted(self.groups.items()):
            numbers = set()
            for row in rows:
                layout = self.source.runtime_layout(row['layout'])
                numbers.update(b & 1023 for b in layout.blocks)
                numbers.update(b & 1023 for b in self.source.words(
                    self.source.layouts[row['layout']]['border_filepath']))
            numbers = sorted(numbers)
            if any(self.translator.name(layout.metatile(n).behavior) in ENGINE_ADAPTERS for n in numbers):
                blocked.append(q)
                continue
            animations = animation_plan(p, q)
            output = pack_animated_pair(layout, numbers, animations, self.translator)
            self.assertEqual(output, pack_animated_pair(layout, numbers, animations, self.translator))
            sheets = [read_native_sheet(bank.files['tiles.png']) for bank in (output.primary, output.secondary)]
            palettes = {int(Path(name).stem): tuple(tuple(map(int, line.split())) for line in data.splitlines()[3:])
                        for bank in (output.primary, output.secondary) for name, data in bank.files.items()
                        if name.startswith('palettes/')}
            dynamic = {n: (a, i) for a in animations for i, n in enumerate(
                range(a.first_tile, a.first_tile + a.tile_count))}
            for bank, cap in ((output.primary, 6), (output.secondary, 7)):
                self.assertLessEqual(bank.budget['tile_count'], 512)
                self.assertLessEqual(bank.budget['static_tile_count'] + bank.budget['reserved_animation_tiles'], 512)
                self.assertLessEqual(bank.budget['metatile_count'], 512)
                self.assertLessEqual(bank.budget['palette_count'], cap)
            frames = {a.name: a.frames(self.donor) for a in animations}
            for n, dest in zip(numbers, output.cell_ids, strict=True):
                cell = layout.metatile(n)
                attr = attributes(output, dest)
                self.assertEqual(attr & 255, self.translator(cell.behavior))
                self.assertEqual(attr >> 12, cell.layer_type)
                self.assertEqual(attr & 0x800, 0x800)
                self.assertEqual((attr >> 8) & 3, cell.encounter_type)
                bank, index = divmod(dest, 512)
                words = unpack_from('<8H', (output.primary, output.secondary)[bank].files['metatiles.bin'], index * 16)
                for ref, word in zip(cell.tiles, words, strict=True):
                    _, tile, colors = layout.tile(ref)
                    dest_tile, dest_palette = word & 1023, word >> 12
                    if ref.tile in dynamic:
                        animation, offset = dynamic[ref.tile]
                        self.assertEqual(dest_tile, ref.tile)  # Exact DMA destination, never canonicalized.
                        self.assertEqual((bool(word & 1024), bool(word & 2048)), (ref.hflip, ref.vflip))
                        for frame in frames[animation.name]:
                            self.assertEqual(tuple(colors[i] if i else None for i in frame[offset]),
                                             tuple(palettes[dest_palette][i] if i else None for i in frame[offset]))
                        animated_refs += 1
                    else:
                        # Full static pixels (including transparency) stay unchanged.
                        from test_gba_m4_kanto_adapter import pixels
                        b, t = divmod(dest_tile, 512)
                        self.assertEqual(pixels(tile, colors, ref.hflip, ref.vflip),
                                         pixels(sheets[b][t], palettes[dest_palette], word & 1024, word & 2048))
            checked += 1
        self.assertEqual(checked, 44)
        self.assertEqual(blocked, [])
        self.assertGreater(animated_refs, 500)

    def test_legacy_layout_reader_is_untagged_and_probe_does_not_claim_runtime(self):
        key = 'LAYOUT_MT_MOON_1F'
        original = self.source.layout(key)
        runtime = self.source.runtime_layout(key)
        self.assertTrue(all(c.encounter_type is None for c in original.primary.metatiles))
        with self.assertRaisesRegex(ValueError, 'explicit source encounter'):
            pack_animated_pair(original, [0], GENERAL, self.translator)
        # Native cave normal tiles and encounter-bearing directional tiles need
        # separate eligibility; replacing everything with MB_CAVE is not valid.
        flags = {(c.behavior, c.encounter_type) for c in runtime.primary.metatiles + runtime.secondary.metatiles}
        self.assertIn((0x2B, 1), flags)
        report = translation_probe(self.source, self.engine, self.groups)
        self.assertFalse(report['runtime_maps_installed'])
        self.assertFalse(report['engine_encounter_consumer_installed'])
        self.assertEqual(report['pending_engine_predicates'], ['MB_CYCLING_ROAD_WATER reflection'])
        self.assertEqual(len(report['tilesets']), 44)
        self.assertEqual(len(report['blocked_pairs']), 0)

    @unittest.skipUnless(shutil.which('cc'), 'host C compiler unavailable')
    def test_generated_c_callbacks_complete_two_cycles_without_touching_static_vram(self):
        # Execute actual emitted C, with the engine's private DMA queue replaced
        # by an in-memory copy. This checks callback cadence, frame indexing,
        # wraparound and every destination byte, not just emitted source text.
        for animations in (GENERAL, *SECONDARY.values()):
            secondary = animations[0].secondary
            with self.subTest(callback=animations[0].name), TemporaryDirectory() as tmp:
                tree = Path(tmp)
                (tree / 'src').mkdir()
                (tree / 'include').mkdir()
                code_path = tree / 'src/tileset_anims.c'
                code_path.touch()
                symbol = 'InitKantoProbe'
                receipt = write_animation_callback(tree, self.donor, animations, symbol, secondary=secondary)
                body = code_path.read_text()
                def inline(match):
                    data = (tree / match[1]).read_bytes()
                    return '{' + ','.join(str(unpack_from('<H', data, i)[0]) for i in range(0, len(data), 2)) + '}'
                body = re.sub(r'INCBIN_U16\("([^"]+)"\)', inline, body)
                bank = 'Secondary' if secondary else 'Primary'
                code_path.write_text('''#include <stdint.h>
#include <string.h>
typedef uint16_t u16;
unsigned char vram[32768];
#define BG_VRAM vram
#define TILE_OFFSET_4BPP(n) ((n) * 32)
static u16 sPrimaryTilesetAnimCounter, sPrimaryTilesetAnimCounterMax;
static u16 sSecondaryTilesetAnimCounter, sSecondaryTilesetAnimCounterMax;
static void (*sPrimaryTilesetAnimCallback)(u16);
static void (*sSecondaryTilesetAnimCallback)(u16);
static void AppendTilesetAnimToBuffer(const u16 *src, u16 *dest, u16 bytes) { memcpy(dest, src, bytes); }
''' + body + f'''
void tick(void) {{
    if (++s{bank}TilesetAnimCounter >= s{bank}TilesetAnimCounterMax) s{bank}TilesetAnimCounter = 0;
    s{bank}TilesetAnimCallback(s{bank}TilesetAnimCounter);
}}
''')
                subprocess.run(['cc', '-shared', '-fPIC', '-o', str(tree / 'callback.so'), str(code_path)],
                               capture_output=True, check=True)
                library = ctypes.CDLL(str(tree / 'callback.so'))
                vram = (ctypes.c_ubyte * 32768).in_dll(library, 'vram')
                ctypes.memset(vram, 0xA5, 32768)
                getattr(library, symbol)()
                expected = bytearray([0xA5] * 32768)
                for step in range(1, receipt['cycle'] * 2 + 1):
                    timer = step % receipt['cycle']
                    for a in animations:
                        if a.frame_at(timer) is not None:
                            frame = a.frames(self.donor)[a.frame_at(timer)]
                            data = b''.join(bytes(tile[i] | tile[i + 1] << 4 for i in range(0, 64, 2)) for tile in frame)
                            start = a.first_tile * 32
                            expected[start:start + len(data)] = data
                    library.tick()
                    self.assertEqual(bytes(vram), expected, (animations[0].name, step))


if __name__ == '__main__':
    unittest.main()
