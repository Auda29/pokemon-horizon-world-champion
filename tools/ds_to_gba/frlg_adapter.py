"""Pinned FireRed source reader and lossless Emerald bank planner (M4 only).

Never builds in, pads, or edits the donor. All graphics declarations are resolved
back to checked-in indexed PNGs, including Silph's shared Condominiums sheet.
"""
from dataclasses import replace
import json
from pathlib import Path
import re
from struct import iter_unpack

from .native_assembly import (NativeBank, NativeLayout, DonorCell, compile_assembly,
                              GENERAL_ANIMATION_RANGES)

DONOR_COMMIT = 'ce6406d8c2eaf46d543c8a2606de0c3cb1951982'
DONOR_PATHS = ('data/layouts', 'data/maps', 'data/tilesets',
               'include/constants/metatile_behaviors.h',
               'src/data/tilesets', 'src/data/wild_encounters.json',
               'graphics/object_events/pics/misc/ss_anne.png', 'graphics/object_events/palettes/ss_anne.pal',
               'src/graphics.c', 'src/tileset_anims.c', 'src/new_menu_helpers.c', 'src/fieldmap.c')


class FireRedSource:
    def __init__(self, tree: Path):
        self.tree = tree
        self.layouts = {e['id']: e for e in json.loads(
            (tree / 'data/layouts/layouts.json').read_text())['layouts'] if 'id' in e}
        self.headers = (tree / 'src/data/tilesets/headers.h').read_text()
        self.graphics = (tree / 'src/data/tilesets/graphics.h').read_text()
        self.graphics += '\n' + (tree / 'src/graphics.c').read_text()
        self.definitions = (tree / 'src/data/tilesets/metatiles.h').read_text()
        self.banks = {}
        self.attributes = {}
        self.repairs = []

    def bank(self, symbol):
        if symbol in self.banks:
            return self.banks[symbol]
        header = re.search(rf'\b{re.escape(symbol)}\s*=\s*\{{([^}}]+)', self.headers)
        if not header:
            raise ValueError(f'Unknown FireRed tileset {symbol}')

        def asset(field, declarations):
            ref = re.search(rf'\.{field}\s*=\s*(\w+)', header[1])
            match = re.search(rf'\b{ref[1]}\s*\[\s*\]\s*=\s*[^;]*?"([^"]+)"', declarations) if ref else None
            if not match:
                raise ValueError(f'{symbol}: unresolved {field}')
            return self.tree / match[1]

        # .4bpp.lz is a generated product. Use the original PNG, with all
        # indexed pixels and palette numbers, instead of requiring a donor build.
        graphics = asset('tiles', self.graphics)
        if str(graphics).endswith('.4bpp.lz'):
            graphics = Path(str(graphics)[:-8] + '.png')
        bank = NativeBank.read(graphics, frlg=True,
                               metatiles_path=asset('metatiles', self.definitions),
                               attributes_path=asset('metatileAttributes', self.definitions))
        self.attributes[symbol] = tuple(v for v, in iter_unpack(
            '<I', asset('metatileAttributes', self.definitions).read_bytes()))
        if symbol == 'gTileset_School':
            bank = self._school(bank)
        self.banks[symbol] = bank
        return bank

    def _school(self, bank):
        # FRLG's compressed loader copies min(decompressedSize, bankSize),
        # not bankSize. 0x2C0 (secondary index 64) is genuinely outside the
        # 64-tile PNG (the generated sheet trims further to 50 tiles). It can
        # contain stale VRAM. Its only uses are lower-layer quadrants 2/3 of
        # metatiles 27/28; both are completely occluded by opaque Building art.
        # Explicitly alias to existing solid school tile 0x2B0; no missing art
        # is replaced with a blank, and visible pixels are provably identical.
        primary = self.bank('gTileset_Building')
        cells = list(bank.metatiles)
        repairs = []
        for number, cell in enumerate(cells):
            refs = list(cell.tiles)
            for quadrant, ref in enumerate(refs):
                if ref.tile != 0x2C0:
                    continue
                if number not in (27, 28) or quadrant not in (2, 3):
                    raise ValueError('School stale-VRAM reference moved from reviewed quadrants')
                cover = refs[quadrant + 4]
                if cover.tile >= 640 or 0 in primary.pixels[cover.tile]:
                    raise ValueError('School stale-VRAM repair is no longer fully occluded')
                if len(bank.pixels) != 64 or set(bank.pixels[48]) != {6}:
                    raise ValueError('School reviewed solid backing tile changed')
                refs[quadrant] = replace(ref, tile=0x2B0)
                repairs.append(dict(metatile=number, quadrant=quadrant,
                                    source_tile=0x2C0, backing_tile=0x2B0,
                                    opaque_cover_tile=cover.tile))
            cells[number] = replace(cell, tiles=tuple(refs))
        if len(repairs) != 4:
            raise ValueError('Expected four fully occluded School stale-VRAM references')
        self.repairs.extend(repairs)
        return replace(bank, metatiles=tuple(cells))

    def layout(self, key):
        e = self.layouts[key]
        blocks = self.words(e['blockdata_filepath'])
        if len(blocks) != e['width'] * e['height']:
            raise ValueError(f'{key}: invalid block dimensions')
        return NativeLayout(e['width'], e['height'], blocks,
                            self.bank(e['primary_tileset']), self.bank(e['secondary_tileset']), True)

    def words(self, path):
        return tuple(v for v, in iter_unpack('<H', (self.tree / path).read_bytes()))

    def runtime_layout(self, key):
        """Opt into encounter metadata; translate behaviors at pack time.

        Translation is deliberately restricted to requested cells. Unused donor
        cells can contain unsupported behaviors from excluded campaigns.
        """
        layout = self.layout(key)
        entry = self.layouts[key]

        def translated(role):
            symbol = entry[role + '_tileset']
            bank = self.bank(symbol)
            return replace(bank, metatiles=tuple(
                replace(cell, encounter_type=(attributes >> 24) & 7)
                for cell, attributes in zip(bank.metatiles, self.attributes[symbol], strict=True)))

        return replace(layout, primary=translated('primary'), secondary=translated('secondary'))


def pack_pair(layout, numbers, *, animated_tiles=None, animation_ranges=(), behavior=None, initial_animation_tiles=None):
    """Move intact palette-6 assemblies into secondary, retaining source colors.

    Six primary palettes stay portable. Secondary cells may refer to those
    palettes/tiles; palette 6 and city-local dependencies occupy secondary slots.
    No color quantization, tile dropping or fallback-to-blank is permitted.
    """
    requests = tuple(DonorCell(layout, n, n >= 640 or any(
        r.palette >= 6 for r in layout.metatile(n).tiles),
        behavior=behavior(layout.metatile(n).behavior) if behavior else None,
        preserve_palette_indices=True, animated_tiles=animated_tiles or {}) for n in numbers)
    output = compile_assembly(requests, animation_ranges=animation_ranges,
                              initial_animation_tiles=initial_animation_tiles)
    return output
