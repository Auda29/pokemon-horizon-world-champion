"""Synthetic coverage for native metatile assembly and Emerald VRAM budgets."""

from dataclasses import replace
import json
from pathlib import Path
from struct import pack, unpack_from
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from ds_to_gba.native_assembly import (
    GENERAL_ANIMATION_RANGES, AnimationRange, DonorCell, NativeBank, NativeLayout,
    compile_assembly, replace_metatile_id,
)
from ds_to_gba.tilesets import BLANK_TILE, Metatile, TileRef, read_native_sheet


ASYMMETRIC = bytes([2, 1, 2, 0, 0, 0, 0, 0]) + bytes(54) + b'\x03\x01'
COLORS = tuple((i * 8, (15 - i) * 8, i * 8) for i in range(16))
OTHER = (COLORS[0], COLORS[3], COLORS[2], COLORS[1], *COLORS[4:])
BLANK_REFS = (TileRef(0, 0),) * 8


def mirror(tile):
    return b''.join(tile[i:i + 8][::-1] for i in range(0, 64, 8))


def colored_tile(tile, palette, hflip=False, vflip=False):
    if hflip:
        tile = mirror(tile)
    if vflip:
        tile = b''.join(tile[i:i + 8] for i in range(56, -1, -8))
    return tuple(palette[index] if index else None for index in tile)


def output_art(pair, cell):
    bank, index = divmod(cell, 512)
    files = (pair.primary.files, pair.secondary.files)
    tiles = tuple(read_native_sheet(bank_files['tiles.png']) for bank_files in files)
    words = unpack_from('<8H', files[bank]['metatiles.bin'], index * 16)
    refs = []
    for word in words:
        tile_bank, tile = divmod(word & 1023, 512)
        palette = word >> 12
        lines = files[palette >= 6][f'palettes/{palette:02}.pal'].splitlines()[3:]
        colors = tuple(tuple(map(int, line.split())) for line in lines)
        refs.append(colored_tile(tiles[tile_bank][tile], colors, word & 1024, word & 2048))
    return refs, words, unpack_from('<H', files[bank]['metatile_attributes.bin'], index * 2)[0]


def write_bank(path, tiles, palettes, metatiles, attributes, frlg):
    path.mkdir(parents=True)
    with (path / 'tiles.4bpp').open('wb') as stream:
        for tile in tiles:
            stream.write(bytes(tile[i] | (tile[i + 1] << 4) for i in range(0, 64, 2)))
    (path / 'palettes').mkdir()
    for number, palette in palettes.items():
        rows = '\n'.join(' '.join(map(str, color)) for color in palette)
        (path / 'palettes' / f'{number:02}.pal').write_text(f'JASC-PAL\n0100\n16\n{rows}\n')
    (path / 'metatiles.bin').write_bytes(b''.join(pack('<8H', *words) for words in metatiles))
    (path / 'metatile_attributes.bin').write_bytes(
        b''.join(pack('<I' if frlg else '<H', value) for value in attributes))


class NativeAssemblyTest(unittest.TestCase):
    def test_shared_graphics_resolve_independent_metatile_declarations(self):
        with TemporaryDirectory() as tmp:
            tree = Path(tmp)
            metadata = tree / 'src/data/tilesets'
            metadata.mkdir(parents=True)
            graphics = Path('data/tilesets/primary/shared')
            write_bank(tree / graphics, (BLANK_TILE, ASYMMETRIC), {0: COLORS},
                       ((0,) * 8,), (0,), False)
            own = tree / 'data/tilesets/secondary/own'
            own.mkdir(parents=True)
            (own / 'metatiles.bin').write_bytes(pack('<8H', 1, *([0] * 7)))
            (own / 'metatile_attributes.bin').write_bytes(pack('<H', 0x1033))
            (metadata / 'headers.h').write_text(
                'const struct Tileset gBase = { .tiles = gPixels };\n'
                'const struct Tileset gOwn = { .tiles = gPixels, .metatiles = gOwnCells, '
                '.metatileAttributes = gOwnAttrs };\n')
            (metadata / 'graphics.h').write_text(
                f'const u32 gPixels[] = INCBIN_U32("{graphics}/tiles.4bpp");\n')
            (metadata / 'metatiles.h').write_text(
                'const u16 gOwnCells[] = INCBIN_U16("data/tilesets/secondary/own/metatiles.bin");\n'
                'const u16 gOwnAttrs[] = INCBIN_U16("data/tilesets/secondary/own/metatile_attributes.bin");\n')
            (tree / 'data/layouts').mkdir(parents=True)
            (tree / 'data/layouts/map.bin').write_bytes(pack('<H', 512))
            (tree / 'data/layouts/layouts.json').write_text(json.dumps({'layouts': [{
                'id': 'LAYOUT_SHARED', 'width': 1, 'height': 1,
                'layout_version': 'emerald', 'primary_tileset': 'gBase',
                'secondary_tileset': 'gOwn', 'blockdata_filepath': 'data/layouts/map.bin',
            }]}))
            layout = NativeLayout.read(tree, 'LAYOUT_SHARED')
            self.assertEqual(layout.metatile(512).behavior, 0x33)
            self.assertEqual(layout.metatile(512).layer_type, 1)
            self.assertEqual(layout.tile(layout.metatile(512).tiles[0])[1], ASYMMETRIC)
            self.assertEqual(layout.metatile(0).tiles[0].tile, 0)

    def test_reads_layout_partition_and_reproduces_both_layers(self):
        for frlg, boundary, palette_start in ((False, 512, 6), (True, 640, 7)):
            with self.subTest(frlg=frlg), TemporaryDirectory() as tmp:
                tree = Path(tmp)
                primary = Path('data/tilesets/primary/base')
                secondary = Path('data/tilesets/secondary/detailed')
                metadata = tree / 'src/data/tilesets'
                metadata.mkdir(parents=True)
                (metadata / 'headers.h').write_text(
                    'const struct Tileset gTileset_Base = { .tiles = gTilesetTiles_X };\n'
                    'const struct Tileset gTileset_Detail = { .tiles = gTilesetTiles_Y };\n')
                # The pinned engine puts some primary declarations in shared graphics.c.
                (tree / 'src/graphics.c').write_text(
                    f'const u32 gTilesetTiles_X[] = INCBIN_U32("{primary}/tiles.4bpp");\n')
                (metadata / 'graphics.h').write_text(
                    f'const u32 gTilesetTiles_Y[] = INCBIN_U32("{secondary}/tiles.4bpp");\n')
                tile_id = boundary - 1
                primary_palette = palette_start - 1
                first_layer = (tile_id | primary_palette << 12 | 0x800, boundary | palette_start << 12, 0, 0)
                second_layer = (boundary + 1 | primary_palette << 12 | 0x400, 0, 0, 0)
                primary_words = (tile_id | primary_palette << 12,) + (0,) * 7
                layer_shift = 29 if frlg else 12
                donor_behavior = 0x133 if frlg else 0x33
                write_bank(tree / primary, (BLANK_TILE,) * tile_id + (ASYMMETRIC,),
                           {0: COLORS, primary_palette: COLORS}, (primary_words,), (0,), frlg)
                write_bank(tree / secondary, (mirror(ASYMMETRIC), ASYMMETRIC),
                           {palette_start: OTHER}, (first_layer + second_layer,),
                           (2 << layer_shift | donor_behavior,), frlg)
                layout_dir = tree / 'data/layouts/Example'
                layout_dir.mkdir(parents=True)
                (layout_dir / 'map.bin').write_bytes(pack('<2H', 0x3000, 0x4C00 | boundary))
                (layout_dir.parent / 'layouts.json').write_text(json.dumps({'layouts': [{
                    'id': 'LAYOUT_EXAMPLE', 'width': 2, 'height': 1,
                    'layout_version': 'frlg' if frlg else 'emerald',
                    'primary_tileset': 'gTileset_Base', 'secondary_tileset': 'gTileset_Detail',
                    'blockdata_filepath': 'data/layouts/Example/map.bin',
                }]}))

                layout = NativeLayout.read(tree, 'LAYOUT_EXAMPLE')
                block = layout.block_at(1, 0)
                self.assertEqual(block >> 10, 0x4C00 >> 10)
                self.assertEqual(layout.metatile(block & 1023).behavior, donor_behavior)
                requests = (DonorCell(layout, block & 1023, True, behavior=0x42),
                            DonorCell(layout, layout.block_at(0, 0) & 1023, False))
                output = compile_assembly(requests)
                self.assertEqual(output, compile_assembly(requests))
                self.assertEqual(output.cell_ids, (512, 0))
                self.assertEqual(replace_metatile_id(block, output.cell_ids[0]), 0x4E00)
                art, words, attributes = output_art(output, output.cell_ids[0])
                self.assertEqual(attributes, 0x2042)
                self.assertEqual(art[0], colored_tile(ASYMMETRIC, COLORS, vflip=True))
                self.assertEqual(art[1], colored_tile(mirror(ASYMMETRIC), OTHER))
                self.assertEqual(art[4], colored_tile(ASYMMETRIC, COLORS, hflip=True))
                self.assertEqual(words[0] & 1023, words[4] & 1023)
                self.assertEqual(words[0] >> 12, 6)
                self.assertEqual(art[7], (None,) * 64)
                if frlg:
                    with self.assertRaisesRegex(ValueError, 'behavior'):
                        compile_assembly((replace(requests[0], behavior=None),))

    def test_reserves_slots_even_if_frame_zero_matches_static_art(self):
        layout = self.layout(
            (BLANK_TILE, ASYMMETRIC, ASYMMETRIC, mirror(ASYMMETRIC)),
            (Metatile((TileRef(1, 0), TileRef(2, 0), TileRef(3, 0)) + BLANK_REFS[:5]),))
        source = DonorCell(layout, 0, False, animated_tiles={1: 432})
        output = compile_assembly((source,), animation_ranges=GENERAL_ANIMATION_RANGES)
        art, words, _ = output_art(output, 0)
        self.assertEqual(art[0], art[1])
        self.assertEqual(words[0] & 1023, 432)
        self.assertEqual(words[1] & 1023, words[2] & 1023)
        self.assertNotEqual(words[1] & 1023, 432)
        self.assertEqual(output.primary.budget['tile_count'], 512)
        self.assertEqual(output.primary.budget['static_tile_count'], 2)
        self.assertEqual(output.primary.budget['reserved_animation_tiles'], 60)
        with self.assertRaisesRegex(ValueError, 'overlaps water'):
            compile_assembly((), animation_ranges=(*GENERAL_ANIMATION_RANGES, AnimationRange('bad', 461, 4)))
        with self.assertRaisesRegex(ValueError, 'fit one bank'):
            compile_assembly((), animation_ranges=(AnimationRange('split', 511, 2),))
        with self.assertRaisesRegex(ValueError, 'Invalid reserved destination'):
            compile_assembly((source,))
        with self.assertRaisesRegex(ValueError, 'Conflicting source'):
            compile_assembly((replace(source, animated_tiles={1: 432, 2: 432}),),
                             animation_ranges=GENERAL_ANIMATION_RANGES)

    def test_secondary_animation_reuses_the_exact_primary_palette(self):
        layout=self.layout((BLANK_TILE,ASYMMETRIC),
                           (Metatile((TileRef(1,0),)+BLANK_REFS[:7]),))
        requests=(DonorCell(layout,0,False,preserve_palette_indices=True),
                  DonorCell(layout,0,True,animated_tiles={1:432},preserve_palette_indices=True))
        output=compile_assembly(requests,animation_ranges=GENERAL_ANIMATION_RANGES)
        _,words,_=output_art(output,output.cell_ids[1])
        self.assertEqual(words[0]&1023,432)
        self.assertEqual(words[0]>>12,0)
        self.assertEqual(output.primary.budget['palette_count'],1)
        self.assertEqual(output.secondary.budget['palette_count'],1) # padded blank palette

    def test_shared_prefix_is_stable_before_local_animated_material(self):
        layout=self.layout((BLANK_TILE,ASYMMETRIC),
                           (Metatile((TileRef(1,0),)+BLANK_REFS[:7]),))
        first=DonorCell(layout,0,False,behavior=1,preserve_palette_indices=True)
        second=replace(first,behavior=2)
        local=replace(first,behavior=3,animated_tiles={1:432})
        a=compile_assembly((first,second),animation_ranges=GENERAL_ANIMATION_RANGES,prefix_count=2)
        b=compile_assembly((first,second,local),animation_ranges=GENERAL_ANIMATION_RANGES,prefix_count=2)
        self.assertEqual(a.cell_ids,b.cell_ids[:2])
        self.assertEqual(a.primary.files['metatiles.bin'],b.primary.files['metatiles.bin'][:32])
        with self.assertRaisesRegex(ValueError,'only primary'):
            compile_assembly((replace(first,secondary=True),),prefix_count=1)

    def test_unknown_tiles_metatiles_and_palettes_fail(self):
        for ref, message in ((TileRef(2, 0), 'tile ID'), (TileRef(1, 13), 'palette ID')):
            with self.subTest(ref=ref), self.assertRaisesRegex(ValueError, message):
                layout = self.layout((BLANK_TILE, ASYMMETRIC), (Metatile((ref,) + BLANK_REFS[:7]),))
                compile_assembly((DonorCell(layout, 0, False),))
        with self.assertRaisesRegex(ValueError, 'metatile ID'):
            compile_assembly((DonorCell(self.layout((), ()), 0, False),))

    def test_keeps_opaque_pixels_that_match_the_transparent_rgb_color(self):
        palette = (COLORS[0], COLORS[0], *COLORS[2:])
        layout = self.layout((BLANK_TILE, ASYMMETRIC),
                             (Metatile((TileRef(1, 0),) + BLANK_REFS[:7]),), palette)
        art, _, _ = output_art(compile_assembly((DonorCell(layout, 0, False),)), 0)
        self.assertEqual(art[0][1], COLORS[0])
        self.assertIsNone(art[0][3])

    def test_pair_tile_limits_include_reserved_slots(self):
        for secondary in (False, True):
            with self.subTest(secondary=secondary):
                base = 512 if secondary else 0
                first_slot = base + 510
                reservation = AnimationRange('test', first_slot, 2)
                used_slots = 510 if secondary else 509
                # Distinct positions anchored against reflection and remapping.
                tiles = tuple(bytes([1, 2, 3, 4, i // 256, i // 16 % 16, i % 16]) + bytes(57)
                              for i in range(used_slots + 1))
                cells = tuple(Metatile((TileRef(i + 1, 0),) + BLANK_REFS[:7])
                              for i in range(len(tiles)))
                layout = self.layout((BLANK_TILE, *tiles), cells)
                requests = tuple(DonorCell(layout, i, secondary) for i in range(len(tiles)))
                output = compile_assembly(requests[:-1], animation_ranges=(reservation,))
                packed = output.secondary if secondary else output.primary
                self.assertEqual(packed.budget['tile_count'], 512)
                self.assertEqual(packed.budget['reserved_animation_tiles'], 2)
                with self.assertRaisesRegex(ValueError, 'tile overflow'):
                    compile_assembly(requests, animation_ranges=(reservation,))

    def test_pair_metatile_and_palette_limits(self):
        for secondary in (False, True):
            with self.subTest(secondary=secondary):
                cells = tuple(Metatile(BLANK_REFS, i % 256, i // 256) for i in range(513))
                layout = self.layout((BLANK_TILE,), cells[:512])
                extra = self.layout((BLANK_TILE,), cells[512:])
                requests = tuple(DonorCell(layout, i, secondary) for i in range(512))
                output = compile_assembly(requests)
                packed = output.secondary if secondary else output.primary
                self.assertEqual(packed.budget['metatile_count'], 512)
                with self.assertRaisesRegex(ValueError, 'metatile overflow'):
                    compile_assembly((*requests, DonorCell(extra, 0, secondary)))

                limit = 7 if secondary else 6
                full_tile = bytes(range(16)) * 4
                requests = tuple(DonorCell(
                    self.layout((BLANK_TILE, full_tile),
                                (Metatile((TileRef(1, 0),) + BLANK_REFS[:7]),),
                                tuple((i * 8, channel * 8, 0) for channel in range(16))),
                    0, secondary) for i in range(limit + 1))
                output = compile_assembly(requests[:-1])
                packed = output.secondary if secondary else output.primary
                self.assertEqual(packed.budget['palette_count'], limit)
                with self.assertRaisesRegex(ValueError, 'palette overflow'):
                    compile_assembly(requests)

    @staticmethod
    def layout(tiles, cells, palette=COLORS):
        empty = NativeBank(Path('secondary.4bpp'), (), {}, ())
        primary = NativeBank(Path('primary.4bpp'), tiles, {0: palette}, cells)
        return NativeLayout(1, 1, (0,), primary, empty, False)
