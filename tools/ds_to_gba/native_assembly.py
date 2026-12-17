"""Compile selected native GBA metatiles into one Emerald-format tileset pair."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from json import loads
from pathlib import Path
import re
from struct import iter_unpack

from .tilesets import (
    BLANK_PALETTE, BLANK_TILE, PALETTE_SIZE, PRIMARY_PALETTES, SECONDARY_PALETTES,
    TILE_SIZE, TILES_PER_BANK, EncodedTileset, Metatile, Palette, TileRef, Tileset,
    encode_emerald_tilesets, read_native_sheet,
)


METATILE_MASK = 0x3FF
TOTAL_PALETTES = PRIMARY_PALETTES + SECONDARY_PALETTES
FRLG_PRIMARY_TILES = 640
FRLG_PRIMARY_PALETTES = 7


@dataclass(frozen=True)
class NativeBank:
    source: Path
    pixels: tuple[bytes, ...]
    palettes: dict[int, Palette]
    metatiles: tuple[Metatile, ...]

    @classmethod
    def read(cls, graphics: Path, *, frlg: bool, tile_count: int | None = None,
             metatiles_path: Path | None = None, attributes_path: Path | None = None,
             read_sheet=read_native_sheet):
        directory = graphics.parent
        data = graphics.read_bytes()
        if graphics.suffix == '.4bpp':
            if len(data) % 32:
                raise ValueError(f'{graphics}: incomplete 4bpp tile')
            pixels = tuple(bytes(index for byte in data[i:i + 32]
                                 for index in (byte & 15, byte >> 4))
                           for i in range(0, len(data), 32))
        else:
            pixels = read_sheet(data)
        if tile_count is not None:
            if not 0 < tile_count <= len(pixels):
                raise ValueError(f'{graphics}: invalid declared tile count {tile_count}')
            pixels = pixels[:tile_count]

        palettes = {}
        for path in (directory / 'palettes').glob('*.pal'):
            header, *body = path.read_text().splitlines()
            colors = tuple(tuple(map(int, row.split())) for row in body[2:])
            if (header != 'JASC-PAL' or body[:2] != ['0100', '16'] or len(colors) != PALETTE_SIZE
                    or any(len(color) != 3 or any(not 0 <= channel <= 255 for channel in color)
                           for color in colors)):
                raise ValueError(f'{path}: invalid 16-color JASC palette')
            palettes[int(path.stem)] = colors

        words = tuple(iter_unpack('<8H', (metatiles_path or directory / 'metatiles.bin').read_bytes()))
        attributes = tuple(value for value, in iter_unpack(
            '<I' if frlg else '<H', (attributes_path or directory / 'metatile_attributes.bin').read_bytes()))
        if len(words) != len(attributes):
            raise ValueError(f'{directory}: metatile and attribute counts differ')
        return cls(graphics, pixels, palettes, tuple(
            Metatile(tuple(TileRef(word & METATILE_MASK, word >> 12,
                                   bool(word & 0x400), bool(word & 0x800)) for word in refs),
                     attribute & (0x1FF if frlg else 0xFF),
                     (attribute >> 29) & 3 if frlg else attribute >> 12)
            for refs, attribute in zip(words, attributes)
        ))


@dataclass(frozen=True)
class NativeLayout:
    width: int
    height: int
    blocks: tuple[int, ...]
    primary: NativeBank
    secondary: NativeBank
    frlg: bool

    @classmethod
    def read(cls, tree: Path, layout: str, *, read_sheet=read_native_sheet):
        """Load using the layout ID and its declared version and tileset symbols."""
        manifest = loads((tree / 'data/layouts/layouts.json').read_text())
        matches = [entry for entry in manifest['layouts'] if entry['id'] == layout]
        if len(matches) != 1:
            raise ValueError(f'Expected one layout with ID {layout}, found {len(matches)}')
        entry = matches[0]
        version = entry.get('layout_version')
        if version not in {'emerald', 'frlg'}:
            raise ValueError(f'{layout}: unsupported layout version {version}')
        width, height = entry['width'], entry['height']
        blocks = tuple(word for word, in iter_unpack(
            '<H', (tree / entry['blockdata_filepath']).read_bytes()))
        if width < 1 or height < 1 or len(blocks) != width * height:
            raise ValueError(f'{layout}: invalid map.bin dimensions')

        declarations = tree / 'src/data/tilesets'
        headers = (declarations / 'headers.h').read_text()
        graphics = (declarations / 'graphics.h').read_text()
        shared_graphics = tree / 'src/graphics.c'
        if shared_graphics.is_file():
            graphics += '\n' + shared_graphics.read_text()

        def bank(role):
            symbol = entry[f'{role}_tileset']
            header = re.search(rf'\b{re.escape(symbol)}\s*=\s*\{{([^}}]+)\}}', headers)
            tiles = re.search(r'\.tiles\s*=\s*(\w+)', header[1]) if header else None
            declaration = re.search(
                rf'\b{re.escape(tiles[1])}\s*\[\s*\]\s*=\s*[^;]*?"([^"]+)"([^;]*);',
                graphics) if tiles else None
            if not declaration:
                raise ValueError(f'{layout}: missing graphics declaration for {symbol}')
            count = re.search(r'-num_tiles\s+(\d+)', declaration[2])
            # Some native banks share pixels/palettes but have their own metatiles
            # (Silph Co uses Condominiums graphics). Resolve each declared asset.
            metatiles = declarations / 'metatiles.h'
            definitions = metatiles.read_text() if metatiles.is_file() else ''
            def asset(field):
                reference = re.search(rf'\.{field}\s*=\s*(\w+)', header[1])
                path = re.search(rf'\b{reference[1]}\s*\[\s*\]\s*=\s*[^;]*?"([^"]+)"',
                                 definitions) if reference else None
                return tree / path[1] if path else None
            return NativeBank.read(tree / declaration[1], frlg=version == 'frlg',
                                   tile_count=int(count[1]) if count else None,
                                   metatiles_path=asset('metatiles'),
                                   attributes_path=asset('metatileAttributes'), read_sheet=read_sheet)

        return cls(width, height, blocks, bank('primary'), bank('secondary'), version == 'frlg')

    def block_at(self, x: int, y: int) -> int:
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError(f'Map coordinates ({x}, {y}) outside the layout')
        return self.blocks[y * self.width + x]

    def _resolve(self, number: int, boundary: int):
        if number < boundary:
            return self.primary, number
        return self.secondary, number - boundary

    def metatile(self, number: int) -> Metatile:
        bank, index = self._resolve(number, FRLG_PRIMARY_TILES if self.frlg else TILES_PER_BANK)
        if not 0 <= number <= METATILE_MASK or index >= len(bank.metatiles):
            raise ValueError(f'{bank.source}: unresolved metatile ID {number:#05x}')
        return bank.metatiles[index]

    def tile(self, ref: TileRef) -> tuple[Path, bytes, Palette]:
        bank, index = self._resolve(ref.tile, FRLG_PRIMARY_TILES if self.frlg else TILES_PER_BANK)
        if not 0 <= ref.tile <= METATILE_MASK or index >= len(bank.pixels):
            raise ValueError(f'{bank.source}: unresolved tile ID {ref.tile:#05x}')
        palettes, _ = self._resolve(ref.palette, FRLG_PRIMARY_PALETTES if self.frlg else PRIMARY_PALETTES)
        if not 0 <= ref.palette < TOTAL_PALETTES or ref.palette not in palettes.palettes:
            raise ValueError(f'{palettes.source}: unresolved palette ID {ref.palette}')
        return bank.source, bank.pixels[index], palettes.palettes[ref.palette]


@dataclass(frozen=True)
class AnimationRange:
    name: str
    first_tile: int
    tile_count: int


# Tile slots written by the engine's General animation callback.
GENERAL_ANIMATION_RANGES = (
    AnimationRange('water', 432, 30),
    AnimationRange('sand-water edge', 464, 10),
    AnimationRange('land-water edge', 480, 10),
    AnimationRange('waterfall', 496, 6),
    AnimationRange('flowers', 508, 4),
)


@dataclass(frozen=True)
class DonorCell:
    layout: NativeLayout
    metatile_id: int
    secondary: bool
    behavior: int | None = None
    # Combined source tile ID -> combined destination slot. The frame keeps its
    # original palette indices so later uploads can use the same encoding.
    animated_tiles: Mapping[int, int] = field(default_factory=dict)
    preserve_palette_indices: bool = False


@dataclass(frozen=True)
class CompiledAssembly:
    cell_ids: tuple[int, ...]
    primary: EncodedTileset
    secondary: EncodedTileset


def replace_metatile_id(block: int, metatile_id: int) -> int:
    """Stamp art into a destination map block while retaining collision and elevation."""
    if not 0 <= block <= 0xFFFF or not 0 <= metatile_id <= METATILE_MASK:
        raise ValueError('Invalid map block or metatile ID')
    return (block & ~METATILE_MASK) | metatile_id


def _tile_variants(pixels):
    rows = [pixels[i:i + TILE_SIZE] for i in range(0, len(pixels), TILE_SIZE)]
    yield pixels, False, False
    yield b''.join(row[::-1] for row in rows), True, False
    yield b''.join(reversed(rows)), False, True
    yield b''.join(row[::-1] for row in reversed(rows)), True, True


class _PackedBank:
    def __init__(self, secondary: bool, reserved: set[int]):
        self.tile_base = TILES_PER_BANK if secondary else 0
        self.palette_base = PRIMARY_PALETTES if secondary else 0
        self.palette_limit = SECONDARY_PALETTES if secondary else PRIMARY_PALETTES
        self.name = 'secondary' if secondary else 'primary'
        self.reserved = {slot for slot in reserved
                         if self.tile_base <= slot < self.tile_base + TILES_PER_BANK}
        self.tiles = dict.fromkeys(self.reserved, BLANK_TILE)
        self.free_tiles = iter(slot for slot in range(self.tile_base, self.tile_base + TILES_PER_BANK)
                               if slot not in self.reserved)
        self.static = {}
        self.palettes = []
        self.cells = {}

    def static_tile(self, canonical):
        if canonical not in self.static:
            slot = next(self.free_tiles, None)
            if slot is None:
                raise ValueError(f'{self.name} tile overflow including animation reservations')
            self.tiles[slot] = canonical
            self.static[canonical] = slot
        return self.static[canonical]

    def palette(self, pixels, colors, *, preserve_indices=False):
        if preserve_indices:
            for index, palette in enumerate(self.palettes):
                if palette[1:] == list(colors[1:]):
                    return index + self.palette_base, pixels
            slot = self._add_palette(list(colors))
            return slot + self.palette_base, pixels

        # Choose the palette requiring the fewest added colors. Append new
        # colors so earlier tiles retain their already assigned indices.
        needed = list(dict.fromkeys(colors[index] for index in sorted(set(pixels) - {0})))
        candidates = []
        for index, palette in enumerate(self.palettes):
            missing = [color for color in needed if color not in palette[1:]]
            if len(palette) + len(missing) <= PALETTE_SIZE:
                candidates.append((len(missing), index, missing))
        if candidates:
            _, index, missing = min(candidates)
            self.palettes[index].extend(missing)
        else:
            index = self._add_palette([colors[0], *needed])
        palette = self.palettes[index]
        target_indices = {color: i for i, color in enumerate(palette) if i != 0}
        return index + self.palette_base, bytes(target_indices[colors[i]] if i else 0 for i in pixels)

    def _add_palette(self, palette):
        if len(self.palettes) == self.palette_limit:
            raise ValueError(f'{self.name} palette overflow ({self.palette_limit} slots)')
        self.palettes.append(palette)
        return len(self.palettes) - 1

    def cell(self, metatile):
        if metatile not in self.cells:
            if len(self.cells) == TILES_PER_BANK:
                raise ValueError(f'{self.name} metatile overflow ({TILES_PER_BANK} slots)')
            self.cells[metatile] = self.tile_base + len(self.cells)
        return self.cells[metatile]

    def tileset(self):
        return Tileset(
            tuple(self.tiles.get(slot, BLANK_TILE) for slot in
                  range(self.tile_base, max(self.tiles, default=self.tile_base) + 1)),
            tuple(tuple(palette) + BLANK_PALETTE[len(palette):] for palette in self.palettes)
            or (BLANK_PALETTE,),
            tuple(self.cells) or (Metatile((TileRef(0, 0),) * 8),),
        )


def compile_assembly(cells: Iterable[DonorCell], *,
                     animation_ranges: Iterable[AnimationRange] = (),
                     prefix_count: int = 0,
                     initial_animation_tiles: Mapping[int, bytes] | None = None) -> CompiledAssembly:
    """Repack the requested cells, with primary dependencies allocated before secondary art.

    Palette packing is deterministic and greedy. Animation uploads are supplied
    by the caller's runtime, and each bound slot starts with its source sheet data.
    """
    reserved = {}
    for animation in animation_ranges:
        start, count = animation.first_tile, animation.tile_count
        end = start + count
        if not 0 < start < end <= 2 * TILES_PER_BANK or start // TILES_PER_BANK != (end - 1) // TILES_PER_BANK:
            raise ValueError(f'{animation.name}: animation range must fit one bank and avoid blank tile 0')
        for slot in range(start, end):
            if slot in reserved:
                raise ValueError(f'{animation.name} overlaps {reserved[slot]} at animation tile {slot}')
            reserved[slot] = animation.name

    primary = _PackedBank(False, reserved)
    secondary = _PackedBank(True, reserved)
    primary.static_tile(BLANK_TILE)
    for slot, pixels in (initial_animation_tiles or {}).items():
        if slot not in reserved or len(pixels) != 64 or max(pixels) > 15:
            raise ValueError('Invalid initial animation tile')
        (primary if slot < TILES_PER_BANK else secondary).tiles[slot] = pixels
    animated_sources = {}
    requests = tuple(cells)
    if not 0 <= prefix_count <= len(requests) or any(r.secondary for r in requests[:prefix_count]):
        raise ValueError('Shared prefix must contain only primary requests')
    cell_ids = [0] * len(requests)
    # Process animation-bearing cells first in each bank to allocate their fixed
    # palettes early. Secondary cells can reuse primary tile data.
    order = sorted(range(len(requests)), key=lambda i: (i >= prefix_count, requests[i].secondary,
                                                        not requests[i].animated_tiles))
    for index in order:
        request = requests[index]
        bank = secondary if request.secondary else primary
        metatile = request.layout.metatile(request.metatile_id)
        refs = [TileRef(0, 0)] * len(metatile.tiles)
        ref_order = sorted(range(len(refs)), key=lambda i: metatile.tiles[i].tile not in request.animated_tiles)
        for ref_index in ref_order:
            ref = metatile.tiles[ref_index]
            source, pixels, palette = request.layout.tile(ref)
            if ref.tile in request.animated_tiles:
                slot = request.animated_tiles[ref.tile]
                if slot not in reserved or (not request.secondary and slot >= TILES_PER_BANK):
                    raise ValueError(f'Invalid reserved destination for animation tile {slot}')
                origin = source, ref.tile, pixels
                if animated_sources.setdefault(slot, origin) != origin:
                    raise ValueError(f'Conflicting source tiles for animation tile {slot}')
                tile_bank = primary if slot < TILES_PER_BANK else secondary
                tile_bank.tiles[slot] = pixels
                palette_bank = primary if request.secondary and any(
                    p[1:] == list(palette[1:]) for p in primary.palettes) else bank
                palette_id, _ = palette_bank.palette(pixels, palette, preserve_indices=True)
                refs[ref_index] = replace(ref, tile=slot, palette=palette_id)
            elif pixels != BLANK_TILE:
                palette_bank = bank
                # Portable primary palette dependencies can be reused by secondary
                # cells just like already packed primary pixel tiles.
                if request.secondary and request.preserve_palette_indices and any(
                        p[1:] == list(palette[1:]) for p in primary.palettes):
                    palette_bank = primary
                palette_id, pixels = palette_bank.palette(
                    pixels, palette, preserve_indices=request.preserve_palette_indices)
                canonical, horizontal, vertical = min(_tile_variants(pixels))
                slot = primary.static.get(canonical)
                if slot is None:
                    slot = bank.static_tile(canonical)
                refs[ref_index] = TileRef(slot, palette_id, ref.hflip ^ horizontal, ref.vflip ^ vertical)
        metatile = replace(metatile, tiles=tuple(refs),
                           behavior=metatile.behavior if request.behavior is None else request.behavior)
        cell_ids[index] = bank.cell(metatile)
    output = encode_emerald_tilesets(primary.tileset(), secondary.tileset())
    for bank, encoded in zip((primary, secondary), output):
        encoded.budget.update(static_tile_count=len(bank.static),
                              reserved_animation_tiles=len(bank.reserved))
    return CompiledAssembly(tuple(cell_ids), *output)
