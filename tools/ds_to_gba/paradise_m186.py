"""A warm limestone dais and stepping stones on Flower Paradise's meadow."""

from struct import iter_unpack, unpack_from

from .department_stores_m5 import edit_cells
from .pilot import append
from .tilesets import read_native_sheet


def paving(x, y):
    """Layer a two-step oval over the original grass. Keep its center quiet."""
    u, v = abs(2*x - 79), 2*y - 43
    # Squared diameters avoid floating point variation at the tile boundaries.
    def inside(radius, drop=0):
        return 4*u*u + 9*(v-2*drop)**2 <= 16*radius*radius

    if not inside(32):
        if not inside(32, 4):
            return 0
        return 1 if not inside(32, 3) else 2 if not inside(32, 2) else 3
    if not inside(31):
        return 2
    if not inside(29):
        return 7 if v < 0 else 4
    if not inside(27):
        return 3
    if not inside(25):
        return 5
    # Four small inlaid diamonds on the rim, clear of the encounter sprite.
    d = abs(u-39) + abs(abs(v)-13)
    if d <= 6:
        return 8 if d > 3 else 9
    return 7 if (x + 5*y) % 47 == 0 else 6


def stepping_stone(x, y):
    u, v = abs(2*x-15), abs(2*y-15)
    if u > 13 or v > 9 or u+v > 18:
        return 0
    if u > 11 or v > 7 or u+v > 16:
        return 2 if y > 7 else 4
    return 3 if y >= 10 else 7 if y < 6 else 5


def install(tree, layout):
    # Only four secondary blocks are used by the donor meadow. Keep the
    # original flower animation destinations at 96..159 and palettes 8/9.
    source = tree / "data/tilesets/secondary/morti_mauville"
    meadow = read_native_sheet((source / "tiles.png").read_bytes())
    original = (source / "metatiles.bin").read_bytes()
    path = tree / layout["blockdata_filepath"]
    used = {c & 511 for c, in iter_unpack("<H", path.read_bytes()) if c & 512}
    if used != {8, 9, 16, 17} or layout["secondary_tileset"] != "gTileset_SinnohMortiMauville":
        raise ValueError("Flower Paradise secondary tiles changed")
    blocks = [0] * (18 * 8)
    tiles = {}
    for block in sorted(used):
        words = unpack_from("<8H", original, block * 16)
        blocks[block*8:block*8+8] = words
        for word in words[:4]:
            index = word & 511
            tiles[index] = meadow[index]

    first_paving = len(blocks)//8

    def block(fn, x, y):
        # Morti General grass 0x001 beneath transparent corners.
        index = 4*(len(blocks)//8 - first_paving)
        blocks.extend((0x2002, 0x2003, 0x2003, 0x2002))
        for dx, dy in ((0, 0), (8, 0), (0, 8), (8, 8)):
            pixels = bytes(fn(16*x+dx+i, 16*y+dy+j) for j in range(8) for i in range(8))
            if index >= 96:
                raise ValueError("Paving overlaps the flower animation")
            tiles[index] = pixels
            blocks.append(0x6200 + index)
            index += 1
        return 0x3200 + len(blocks)//8 - 1

    cells = {(13+x, 12+y): block(paving, x, y) for y in range(3) for x in range(5)}
    stone = block(stepping_stone, 0, 0)
    # Keep one full row clear between the last stone and the pedestal.
    for y in range(15, 20):
        cells[15, y] = 0x3001 if y == 15 else stone
        if y < 17:
            cells[14, y] = cells[16, y] = 0x3001
    cells[16, 19] = 0x3210
    edit_cells(tree, layout, cells)

    colors = ((0, 0, 0), (12, 12, 11), (20, 13, 12), (25, 17, 15), (29, 21, 17),
              (31, 26, 20), (31, 29, 23), (31, 31, 28), (26, 12, 15), (31, 19, 20))
    palette = [r | g << 5 | b << 10 for r, g, b in colors]
    rows = []
    for index, tile in sorted(tiles.items()):
        words = [sum(tile[y*8+x] << (4*x) for x in range(8)) for y in range(8)]
        rows.append(f"[{index*8}] = " + ",".join(map(str, words)))
    layout["secondary_tileset"] = "gTileset_HorizonParadise"
    append(tree / "src/data/tilesets/headers.h", f"""#ifdef HORIZON_M5_WORLD
static const u32 sParadiseTiles[512*8] = {{{','.join(rows)}}};
static const u16 sParadisePalettes[13][16] ALIGNED(4) = {{
    [6] = {{{','.join(map(str, palette))}}},
    [8] = INCGFX_U16("data/tilesets/secondary/morti_mauville/palettes/08.pal", ".gbapal"),
    [9] = INCGFX_U16("data/tilesets/secondary/morti_mauville/palettes/09.pal", ".gbapal"),
}};
static const u16 sParadiseBlocks[] = {{{','.join(map(str, blocks))}}};
static const u16 sParadiseAttributes[{len(blocks)//8}] = {{
    // Both paving layers must be below Shaymin and the approaching player.
    [{first_paving} ... {len(blocks)//8-1}] = METATILE_LAYER_TYPE_COVERED << METATILE_ATTR_LAYER_SHIFT,
}};
const struct Tileset gTileset_HorizonParadise =
{{
    .isSecondary = TRUE,
    .tiles = sParadiseTiles,
    .palettes = sParadisePalettes,
    .metatiles = sParadiseBlocks,
    .metatileAttributes = sParadiseAttributes,
    .callback = InitTilesetAnim_SinnohMortiMauville,
}};
#endif""")
