"""Generate the Hall's small secondary tile bank and walkable sky stair."""

from math import hypot
from struct import pack

from .pilot import append


def hall(tree, layout):
    # Palette 6. The cloud bank tiles seamlessly every 64 by 48 pixels.
    colors = (0, 0x7EAC, 0x7F30, 0x7F93, 0x7FD7, 0x7FFC, 0x7FFF,
              0x1DB9, 0x2A7F, 0x437F, 0x5FDF, 0x73FF, 0x4ADC, 0x35D3, 0x7F44, 0x71E5)
    clouds = ((3, 18, 12), (16, 14, 14), (29, 19, 9), (32, 43, 13), (47, 38, 12), (58, 44, 8))

    def sky(x, y):
        edge = min(hypot((x-a+32) % 64-32, ((y-b+24) % 48-24)*1.3)-r for a, b, r in clouds)
        if edge < 0:
            return 6 if edge > -2 else 5 if edge > -5 else 4
        if (x + 3*y) % 53 == 2 and y % 13 == 4:
            return 6
        return 2 if edge < 4 else 1

    def platform(x, y):
        # Concentric gold rings and eight rays around the point of arrival.
        u, v = abs(x-72), abs(y-72)
        r = hypot(u, v)
        if r > 71:
            return sky(x, y)
        if r > 66 or 52 < r < 55 or 29 < r < 32:
            return (7, 8, 9, 6)[int(r) % 4]
        if min(u, v, abs(u-v)) <= 1 or abs((u+v) % 24-12) + abs((u-v) % 24-12) < 4:
            return 9 if r > 32 else 6
        return (10 if (x+y) % 16 == 0 or (x-y) % 16 == 0 else 11) if r > 32 else 10

    def step(x, y):
        if x < 3 or x >= 45:
            return (7, 8, 9)[min(x, 47-x)]
        return (6, 11, 11, 10, 9, 8, 7, 12)[y % 8]

    tiles, blocks = {}, []

    def block(fn, x, y):
        for dx, dy in ((0, 0), (8, 0), (0, 8), (8, 8)):
            rows = tuple(sum(fn(x*16+dx+i, y*16+dy+j) << (4*i) for i in range(8)) for j in range(8))
            blocks.append(0x6200 + tiles.setdefault(rows, len(tiles)))
        blocks.extend([0]*4)
        return 0x200 + len(blocks)//8 - 1

    sky_tiles = [[block(sky, x, y) for x in range(4)] for y in range(3)]
    stairs = [block(step, x, 0) for x in range(3)]
    cells = []
    for y in range(35):
        for x in range(17):
            tile = 0x400 | sky_tiles[y % 3][x % 4]
            if 3 <= y <= 11 and 4 <= x <= 12:
                tile = block(platform, x-4, y-3)
                if hypot(x-8, y-7) > 4:
                    tile |= 0x400
            if 11 <= y <= 29 and 7 <= x <= 9:
                tile = stairs[x-7]
            cells.append(0x3000 | tile)
    assert len(tiles) <= 512
    (tree / layout["blockdata_filepath"]).write_bytes(pack("<595H", *cells))
    (tree / layout["border_filepath"]).write_bytes(pack("<4H", *(0x600+i for i in (0, 1, 4, 5))))
    layout["secondary_tileset"] = "gTileset_HorizonOrigin"
    append(tree / "src/data/tilesets/headers.h", f"""#ifdef HORIZON_M5_WORLD
static const u32 sOriginTiles[512*8] = {{{','.join(str(v) for tile in tiles for v in tile)}}};
static const u16 sOriginPalettes[13][16] ALIGNED(4) = {{[6] = {{{','.join(map(str, colors))}}}}};
static const u16 sOriginBlocks[] = {{{','.join(map(str, blocks))}}};
static const u16 sOriginAttributes[{len(blocks)//8}] = {{0}};
const struct Tileset gTileset_HorizonOrigin =
{{
    .isSecondary = TRUE,
    .tiles = sOriginTiles,
    .palettes = sOriginPalettes,
    .metatiles = sOriginBlocks,
    .metatileAttributes = sOriginAttributes,
}};
#endif""")
