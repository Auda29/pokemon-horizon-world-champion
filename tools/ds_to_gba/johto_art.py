"""Import the pinned Emerald metatile art and pack the art used by Johto."""

from dataclasses import replace
from pathlib import Path
from struct import iter_unpack

from .tilesets import (BLANK_TILE, Metatile, TileRef, Tileset,
                       encode_emerald_tilesets, read_native_sheet)


class NativeArt:
    def __init__(self, tree: Path):
        self.root = tree / 'data/tilesets'
        self.banks = {}

    def bank(self, name):
        if name not in self.banks:
            path, = self.root.glob(f'*/{name}')
            tiles = read_native_sheet((path / 'tiles.png').read_bytes())
            palettes = {int(p.stem): tuple(tuple(map(int, line.split()))
                                           for line in p.read_text().splitlines()[3:])
                        for p in sorted((path / 'palettes').glob('*.pal'))}
            cells = tuple(iter_unpack('<8H', (path / 'metatiles.bin').read_bytes()))
            layers = tuple(value >> 12 for value, in iter_unpack(
                '<H', (path / 'metatile_attributes.bin').read_bytes()))
            self.banks[name] = tiles, palettes, cells, layers
        return self.banks[name]


def warm(color, style):
    r, g, b = color
    if style == 'outdoor':
        if g > r + 10 and g > b + 7:
            # Shift Hoenn's cool mint grass and foliage toward golden greens.
            return min(255, r + 21), min(255, g + 4), max(0, b - 22)
        if r > g + 10 and g > b:
            return min(255, r + 8), g, max(0, b - 5)
    if style == 'charred':
        return r * 3 // 5, g // 2, b // 2
    if style == 'cedar' and r > b + 12 and g > b + 5:
        return r, max(0, g - 20), max(0, b - 10)
    return color


class ArtBank:
    def __init__(self, tile_base=0, palette_base=0):
        self.tile_base = tile_base
        self.palette_base = palette_base
        self.tiles = [BLANK_TILE]
        self.palettes = []
        self.cells = []
        self.cell_ids = {}

    def tile(self, pixels, palette):
        if pixels not in self.tiles:
            self.tiles.append(pixels)
        if palette not in self.palettes:
            self.palettes.append(palette)
        return TileRef(self.tile_base + self.tiles.index(pixels),
                       self.palette_base + self.palettes.index(palette))

    def cell(self, metatile):
        if metatile not in self.cell_ids:
            self.cell_ids[metatile] = self.tile_base + len(self.cells)
            self.cells.append(metatile)
        return self.cell_ids[metatile]

    def tileset(self):
        return Tileset(tuple(self.tiles), tuple(self.palettes), tuple(self.cells))


class ArtPair:
    def __init__(self, native, primary_name, primary=None, style=''):
        self.native = native
        self.primary_name = primary_name
        self.primary = primary if primary is not None else ArtBank()
        self.secondary = ArtBank(512, 6)
        self.style = style
        self.metatiles = {}
        # Covered layers clear the top BG and leave Emerald's black backdrop
        # visible through the two transparent art layers.
        self.black = self.primary.cell(Metatile((TileRef(0, 0),) * 8, layer_type=1))

    def art(self, number, secondary=None, style=None):
        """Resolve native tile/palette indices into this pair without resampling."""
        style = self.style if style is None else style
        key = number, secondary, style
        if key not in self.metatiles:
            primary = self.native.bank(self.primary_name)
            source = primary if number < 512 else self.native.bank(secondary)
            index = number & 511
            refs = []
            for word in source[2][index]:
                tile, palette = word & 1023, word >> 12
                tile_source = primary if tile < 512 else self.native.bank(secondary)
                pixels = tile_source[0][tile & 511] if (tile & 511) < len(tile_source[0]) else BLANK_TILE
                if pixels == BLANK_TILE:
                    refs.append(TileRef(0, 0))
                    continue
                palette_source = primary if palette < 6 else self.native.bank(secondary)
                # Key palettes by their colors as well as source, so maps can
                # share repeated native art across several recipes.
                colors = palette_source[1][palette]
                colors = (colors[0], *(warm(color, style) for color in colors[1:]))
                bank = self.primary if palette < 6 else self.secondary
                ref = bank.tile(pixels, colors)
                refs.append(replace(ref, hflip=bool(word & 1024), vflip=bool(word & 2048)))
            self.metatiles[key] = Metatile(tuple(refs), layer_type=source[3][index])
        return self.metatiles[key]

    def cell(self, number, secondary=None, *, behavior=0, style=None, covered=False):
        art = self.art(number, secondary, style)
        return self.register(replace(art, behavior=behavior, layer_type=1 if covered else art.layer_type))

    def register(self, art):
        bank = self.primary if all(ref.tile < 512 for ref in art.tiles) else self.secondary
        return bank.cell(art)

    def composite(self, base, overlay, *, behavior=0):
        """Place the visible art layer of a native prop over another metatile's ground."""
        return self.register(Metatile(base.tiles[:4] + overlay.tiles[4:], behavior, layer_type=1))

    def behavior(self, cell):
        bank = self.primary if cell < 512 else self.secondary
        return bank.cells[cell & 511].behavior


def write_bank(tree, role, kind, encoded, callback='NULL'):
    symbol = f'Johto{kind}{role.title()}'
    directory = f'data/tilesets/{role}/johto_{kind.lower()}'
    for name, data in encoded.files.items():
        target = tree / directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    palettes = range(6) if role == 'primary' else range(6, 13)
    declarations = '\n'.join(
        f'    [{i}] = INCGFX_U16("{directory}/palettes/{i:02}.pal", ".gbapal"),'
        for i in palettes)
    definitions = {
        'src/data/tilesets/graphics.h':
            f'const u32 gTilesetTiles_{symbol}[] = INCGFX_U32("{directory}/tiles.png", ".4bpp.lz");\n'
            f'ALIGNED(4) const u16 gTilesetPalettes_{symbol}[][16] =\n{{\n{declarations}\n}};',
        'src/data/tilesets/metatiles.h':
            f'const u16 gMetatiles_{symbol}[] = INCBIN_U16("{directory}/metatiles.bin");\n'
            f'const u16 gMetatileAttributes_{symbol}[] = INCBIN_U16("{directory}/metatile_attributes.bin");',
        'src/data/tilesets/headers.h':
            f'const struct Tileset gTileset_{symbol} =\n{{\n'
            f'    .isCompressed = TRUE, .isSecondary = {"TRUE" if role == "secondary" else "FALSE"},\n'
            f'    .tiles = gTilesetTiles_{symbol}, .palettes = gTilesetPalettes_{symbol},\n'
            f'    .metatiles = gMetatiles_{symbol}, .metatileAttributes = gMetatileAttributes_{symbol},\n'
            f'    .callback = {callback},\n}};',
        'include/tilesets.h': f'extern const struct Tileset gTileset_{symbol};',
    }
    for path, definition in definitions.items():
        with (tree / path).open('a') as stream:
            stream.write(f'\n{definition}\n')
    return symbol, encoded.budget


def write_art(tree, pair, primary_kind, secondary_kind, budgets, callback='NULL'):
    primary, secondary = encode_emerald_tilesets(pair.primary.tileset(), pair.secondary.tileset())
    if f'Johto{primary_kind}Primary' not in budgets:
        name, budget = write_bank(tree, 'primary', primary_kind, primary)
        budgets[name] = budget
    name, budget = write_bank(tree, 'secondary', secondary_kind, secondary, callback)
    budgets[name] = budget


def swaying_pillar(art):
    """Reserve contiguous animation tiles and bend the original wood grain by a few pixels."""
    sides = [art.art(number, 'petalburg_gym', 'cedar').tiles[:4] for number in (0x20A, 0x20B, 0x20C)]

    def row_pixels(ref, y):
        pixels = art.secondary.tiles[ref.tile - 512]
        y = 7 - y if ref.vflip else y
        row = pixels[y * 8:y * 8 + 8]
        return row[::-1] if ref.hflip else row

    rows = [b''.join(row_pixels(ref, y % 8) for side in sides
                     for ref in side[(y % 16 // 8) * 2:][:2]) for y in range(48)]
    frames = []
    for direction in (0, 1, 0, -1):
        frame = [bytes(row[max(0, min(47, x + direction * ((47 - y) // 16)))]
                       for x in range(48)) for y, row in enumerate(rows)]
        frames.append([b''.join(frame[y + dy + j][x + dx:x + dx + 8] for j in range(8))
                       for y in range(0, 48, 16) for x in range(0, 48, 16)
                       for dy, dx in ((0, 0), (0, 8), (8, 0), (8, 8))])
    first = 512 + len(art.secondary.tiles)
    art.secondary.tiles.extend(frames[0])
    palette = sides[0][0].palette
    blank = (TileRef(0, 0),) * 4
    cells = tuple(art.register(Metatile(tuple(TileRef(first + index + i, palette) for i in range(4)) +
                                       blank, layer_type=1)) for index in range(0, len(frames[0]), 4))
    data = b''.join(bytes(tile[i] | (tile[i + 1] << 4) for i in range(0, 64, 2))
                    for frame in frames for tile in frame)
    return cells, first, data


def write_pillar_animation(tree, first, frames):
    directory = 'data/tilesets/secondary/johto_tower'
    file = f'{directory}/pillar.4bpp'
    (tree / file).write_bytes(frames)
    with (tree / 'src/tileset_anims.c').open('a') as stream:
        stream.write(f'''
static const u16 sJohtoPillarFrames[] = INCBIN_U16("{file}");
#define JOHTO_PILLAR_FRAME_WORDS {len(frames) // 8}

static void TilesetAnim_JohtoTower(u16 timer)
{{
    if (timer % 16 == 0)
        AppendTilesetAnimToBuffer(&sJohtoPillarFrames[(timer / 16) * JOHTO_PILLAR_FRAME_WORDS],
                                  (u16 *)(BG_VRAM + TILE_OFFSET_4BPP({first})),
                                  JOHTO_PILLAR_FRAME_WORDS * sizeof(u16));
}}

void TilesetCB_JohtoTower(void)
{{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = 64;
    sSecondaryTilesetAnimCallback = TilesetAnim_JohtoTower;
}}
''')
    with (tree / 'include/tileset_anims.h').open('a') as stream:
        stream.write('\nvoid TilesetCB_JohtoTower(void);\n')
