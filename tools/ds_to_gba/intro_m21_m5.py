"""Original 256px Mode 0 backgrounds for the Horizon opening.

Blocks 0 and 1 share a 10-bit atlas. The stadium facade lives in block 2.
Screenblocks 28..31 hold the maps in back-to-front order.
"""

from math import isqrt
from random import Random
from struct import pack, unpack

from .title_m8_m5 import encode_color


def canvas():
    from PIL import Image
    return Image.new("L", (256, 256))


def pen(image):
    from PIL import ImageDraw
    return ImageDraw.Draw(image)


def colors(hexes):
    return [tuple(bytes.fromhex(value)) for value in hexes.split()]


def palette(*banks):
    result = []
    for bank in banks:
        if len(bank) > 15:
            raise ValueError("4bpp bank needs a transparent entry")
        result.extend([0] + [encode_color(c) for c in bank] + [0] * (15 - len(bank)))
    if len(result) > 256:
        raise ValueError("BG palette overflow")
    return pack(f"<{len(result)}H", *result)


def pack_layers(layers):
    tiles = {bytes(32): 0}
    maps = bytearray()
    for image, banks in layers:
        if image.size != (256, 256) or image.getextrema()[1] > 15:
            raise ValueError("Expected a 256-square 4bpp layer")
        pixels = image.load()
        for row in range(32):
            bank = banks[row] if isinstance(banks, list) else banks
            if not 0 <= bank < 16:
                raise ValueError("Invalid palette bank")
            for col in range(32):
                tile = bytes(pixels[col * 8 + x, row * 8 + y]
                             | pixels[col * 8 + x + 1, row * 8 + y] << 4
                             for y in range(8) for x in range(0, 8, 2))
                # Keep symmetric architecture and both searchlights in one atlas.
                flip = 0
                if tile not in tiles:
                    mirror = bytes((tile[y * 4 + x] >> 4) | ((tile[y * 4 + x] & 15) << 4)
                                   for y in range(8) for x in reversed(range(4)))
                    if mirror in tiles:
                        tile, flip = mirror, 0x400
                index = tiles.setdefault(tile, len(tiles))
                if index >= 1024:
                    raise ValueError("BG tile overflow")
                maps.extend(pack("<H", index | flip | bank << 12))
    if len(maps) > 8192:
        raise ValueError("Screenblock overflow")
    return b"".join(tiles), maps


# Entries 13..15 are phased independently for stars and wavelets.
STARS = colors("6078b8 a0d8ff fffff0")
SEA = colors("101838 182048 202858 283868 384880 506098 6868a0 9878a8 "
             "d88098 ff9858 ffdf88 ffffd0 7098d8 ffb870 384888")
NIGHT = colors("080820 081028 101030 101838 101840 182050 182858 203060 "
               "283868 304878 385088 486098") + STARS
DUSK = colors("304080 404888 505098 605898 805898 986098 b86898 d87890 "
              "f88880 ffa070 ffc878 fff098") + STARS
STONE = colors("101838 202858 384880 5878a8 80b0d0 b8e0f0 ffffe8 "
               "b86038 ffa030 ffe860 ffffb0 f84848 28e098 50e8ff ffffff")


def starfield(d, rng, height):
    for _ in range(height * 2):
        x, y = rng.randrange(256), rng.randrange(height)
        d.point((x, y), rng.choice((13, 13, 14, 15)))
    for x, y in [(33, 24), (94, 58), (210, 41), (158, 12), (181, 108), (51, 91)]:
        if y < height:
            d.line((x - 1, y, x + 1, y), 14)
            d.line((x, y - 2, x, y + 2), 14)
            d.point((x, y), 15)


def water(d, rng, top, bottom):
    for y in range(top, bottom):
        depth = (y - top) * 48 // (bottom - top)
        tone = 7 - isqrt(depth)
        d.line((0, y, 255, y), tone)
        for _ in range(20):
            x = rng.randrange(256)
            length = rng.randrange(2, 8 + depth // 4)
            d.line((x, y, x + length, y), rng.choice((tone + 1, tone - 1, 15, 13)))
        for _ in range(5):
            x = 120 + rng.randint(-7 - depth, 7 + depth)
            d.line((x, y, x + rng.randrange(1, 14), y), rng.choice((9, 10, 11, 12, 14)))


def clouds(d, rng, x, y, size, shades):
    """Sunlit contours, flat shadow shelves and long trailing wisps."""
    for dy, ink in enumerate(shades):
        for i, radius in enumerate((3, 5, 9, 7, 4)):
            r = radius * size // 4
            cx = x + (i - 2) * size * 2 + dy
            cy = y - r // 2 + dy * 2
            d.ellipse((cx - r * 2, cy - r, cx + r * 2, cy + r), ink)
        d.rectangle((x - size * 5, y + dy, x + size * 5, y + size * 2), ink)
    for _ in range(9):
        xx, yy = x + rng.randrange(-8, 6) * size, y + rng.randrange(2 * size)
        d.line((xx, yy, xx + rng.randrange(2, 6 * size), yy), shades[-1])


def ocean():
    rng = Random(21)
    sky, waves = canvas(), canvas()
    d = pen(sky)
    for y in range(104):
        d.line((0, y, 255, y), 1 + (y // 6 if y < 64 else (y - 64) * 12 // 40))
    starfield(d, rng, 62)
    for x, y, size in [(9, 85, 6), (64, 91, 3), (204, 83, 4), (240, 76, 5)]:
        clouds(d, rng, x, y, size, (9, 5, 3))
    d.rectangle((0, 98, 255, 103), 10)
    for r, ink in [(24, 10), (18, 11), (11, 12)]:
        d.ellipse((120 - r * 2, 104 - r // 2, 120 + r * 2, 104 + r // 2), ink)
    water(d, rng, 104, 160)
    w = pen(waves)
    for _ in range(90):
        x, y = rng.randrange(256), rng.randrange(106, 160)
        w.line((x, y, x + rng.randrange(2, 13), y), rng.choice((2, 4, 5, 13)))
    return [(sky, [0]*8 + [1]*5 + [2]*19), (waves, 2)], palette(NIGHT, DUSK, SEA)


def stadium():
    rng = Random(1996)
    sky, beams, arena = canvas(), canvas(), canvas()
    d = pen(sky)
    for y in range(208):
        tone = y // 9 if y < 96 else min(11, (y - 96) // 8)
        d.line((0, y, 255, y), 1 + tone)
    starfield(d, rng, 126)
    # A thin crescent above the bay.
    d.ellipse((169, 40, 191, 62), 15)
    for y in range(37, 60):
        for x in range(165, 188):
            if (x - 176)**2 + (y - 48)**2 <= 124:
                d.point((x, y), 1 + y // 9)
    for x, y, size in [(32, 153, 5), (10, 159, 9), (195, 141, 3), (232, 150, 6),
                       (67, 133, 2), (224, 172, 5), (14, 187, 6)]:
        clouds(d, rng, x, y, size, (10, 6, 4))
    for _ in range(32):
        x, y = rng.randrange(240), rng.randrange(145, 186)
        d.line((x, y, x + rng.randrange(3, 26), y), rng.choice((7, 9, 11)))
    # Headlands and distant marina.
    d.polygon([(0, 177), (24, 192), (49, 184), (138, 197), (178, 191),
               (207, 181), (226, 181), (255, 168), (255, 208), (0, 208)], 3)
    for x in range(0, 256, 4):
        y = rng.randrange(189, 206)
        d.rectangle((x, y, x + 3, 207), 1)
        for yy in range(y + 2, 207, 3):
            d.point((x + 1, yy), rng.choice((3, 4, 10, 12)))
    water(d, rng, 208, 256)
    for xc, ink in [(31, 9), (66, 14), (86, 10), (154, 13), (175, 13), (209, 10)]:
        for i in range(22):
            y = 222 + i
            x = xc + rng.randint(-3 - i // 2, 3 + i // 2)
            d.line((x, y, x + rng.randrange(2, 9), y), rng.choice((5, 7, ink)))
    # Paired fans mirrored through the map flip bit, translated in counterphase.
    b = pen(beams)
    for x, end in [(68, -16), (76, 160)]:
        for width, ink in [(21, 1), (14, 2), (7, 3)]:
            b.polygon([(x - 2, 168), (end - width, 0), (end + width, 0), (x + 2, 168)], ink)
    d = pen(arena)
    # Oval breakwater with a gold-lit promenade and trees.
    for y, rx, ry, ink in [(214, 113, 12, 1), (211, 110, 12, 3), (210, 110, 11, 10),
                           (209, 110, 11, 2), (208, 106, 10, 4)]:
        d.ellipse((120-rx, y-ry, 120+rx, y+ry), ink)
    for side in (-1, 1):
        for i in range(46):
            x = 120 + side * rng.randrange(51, 107)
            y = rng.randrange(201, 213)
            r = rng.randrange(2, 6)
            d.ellipse((x-r, y-r, x+r, y+r), rng.choice((1, 2, 3)))
        for i in range(11):
            x, y = 120 + side * (40 + 6*i), 218 - i*i//15
            d.line((x, y-3, x, y), 1)
            d.point((x, y-4), 11)

    # The facade is built in curved courses. Radial mullions on recessed glass.
    for x in range(-88, 89):
        a = abs(x)
        depth = isqrt(88**2 - x*x)
        lip = 166 + depth * 21 // 88
        foot = 192 + depth * 22 // 88
        xx = 120 + x
        for y in range(lip, foot + 1):
            t = y - lip
            col = (a * 126 // max(50, depth + 42) + t // 5) % 12
            ink = 2 if col < 2 else 3 if col < 6 else 4
            if col >= 9:
                ink = (5, 6, 7)[col-9]
            elif t % 5 == 2:
                ink = 14 if col in (3, 5, 7) else 1
            if t in (0, 1, 2, 10, 11, 12, 13, 23, 24, 25, 26, 27):
                ink = {0: 8, 1: 10, 2: 1, 10: 1, 11: 6, 12: 7, 13: 9,
                       23: 2, 24: 9, 25: 10, 26: 4, 27: 1}[t]
            d.point((xx, y), ink)
    # White cantilevered roof, glazed cutout and hot inner rim.
    def oval(rx, ry, y, ink):
        d.ellipse((120-rx, y-ry, 120+rx, y+ry), ink)
    for args in [(93, 24, 165, 1), (93, 24, 164, 8), (92, 24, 163, 10),
                 (92, 24, 161, 7), (90, 23, 161, 6), (86, 22, 160, 7)]:
        oval(*args)
    for x in range(-84, 85, 7):
        h = isqrt(85**2 - x*x)
        for side in (-1, 1):
            y = 161 + side * (h*22//85)
            d.line((120+x, y, 120+x*2//3, 159 + side * (h*12//85)), 5)
    for args in [(71, 16, 158, 8), (70, 15, 158, 10), (68, 14, 158, 11),
                 (66, 13, 158, 3), (64, 12, 159, 2), (61, 10, 161, 9),
                 (58, 9, 162, 11), (56, 8, 163, 7)]:
        oval(*args)
    for x in range(-60, 61, 3):
        y = 159 - isqrt(62**2-x*x)*11//62
        d.line((120+x, y, 120+x, y+2), 15)

    for side in (-1, 1):
        # Canted pylons and twin banks of floodlights.
        def shape(points, ink):
            d.polygon([(120 + side*x, y) for x, y in points], ink)
        for a, y in ((81, 137), (49, 129)):
            shape([(a-8, 163), (a+1, y), (a+5, y), (a+1, 166)], 2)
            shape([(a-7, 163), (a+2, y), (a+3, y), (a-3, 163)], 6)
            shape([(a-7, y), (a+9, y-5), (a+10, y+4), (a-6, y+9)], 1)
            for i in range(5):
                x = 120 + side * (a-5 + 3*i)
                for j in (1, 4):
                    d.rectangle((x, y+j-i, x+1, y+j+1-i), 15)
        # Winged gold crown flanking the entrance.
        for i in range(3):
            x, y = 42 - i*5, 158 + i*10
            shape([(8, y+15), (x, y), (x-7, y+14), (8, y+25)], 1)
            shape([(8, y+16), (x-2, y+2), (x-8, y+12), (8, y+22)], 9)
            shape([(8, y+16), (x-2, y+2), (x-8, y+8), (8, y+19)], 11)
        for a, y, ink in [(69, 173, 10 if side < 0 else 14), (47, 180, 12 if side < 0 else 13)]:
            x = 120 + side*a
            for pad, color in [(7, 1), (6, 7), (5, ink)]:
                d.polygon([(x-pad, y), (x+pad, y), (x+pad, y+19),
                           (x, y+19+pad), (x-pad, y+19)], color)
            d.rectangle((x-7, y-1, x+7, y), 10)
            d.polygon([(x, y+5), (x+3, y+10), (x, y+15), (x-3, y+10)], 7)
            d.point((x, y+10), ink)
    for r, ink in [(21, 1), (19, 9), (17, 11), (15, 4), (13, 1), (10, 14), (8, 7)]:
        d.rectangle((120-r, 188, 120+r, 214), ink)
    for i in range(6):
        w = 12 + i*3
        d.rectangle((120-w, 214+i*2, 120+w, 215+i*2), 6 if i%2 else 7)
        d.line((120-w, 215+i*2, 120+w, 215+i*2), 4)
        d.line((114-i, 214+i*2, 126+i, 214+i*2), 12)
    for r, ink in [(20, 1), (19, 9), (17, 11), (16, 1), (14, 6)]:
        oval(r, r, 181, ink)
    d.pieslice((106, 167, 134, 195), 180, 360, 12)
    d.rectangle((106, 180, 134, 182), 1)
    for r, ink in [(6, 1), (4, 7), (2, 10)]:
        oval(r, r, 181, ink)
    d.line((112, 174, 116, 171), 7)
    layers = [(sky, [0]*12 + [1]*14 + [2]*6), (beams, 4), (arena, 3)]
    return layers, palette(NIGHT, DUSK, SEA, STONE, colors("4878b0 80b0d8 b0e8ff"))


# Sky, cloud highlights/shadows, mountain ridges and foreground spray.
FLIGHT = (
    "882850 c84848 f07838 ffa848 ffd868 fff098 fffff0 fff8b0 ffc858 f08840 "
    "b84850 783050 402848 fff088 d86048",
    "502068 983860 d83850 ff5850 ff8860 ffb078 fff8d8 ffd8a8 ff9060 f05050 "
    "a02850 682050 281848 ffc090 b83858",
    "081840 103868 105068 108080 28b898 80f8b8 d8fff0 98ffd8 40c8b0 308898 "
    "286078 203868 101838 60e8d0 184860",
    "181030 302068 503898 7858c8 a090e8 d0c0ff ffffff e0e8ff a8b0ff 7060c0 "
    "583890 382868 181838 a0e0ff 484088",
)


def flight():
    sky, mist, ridge, front = (canvas() for _ in range(4))
    rng = Random(4)
    d = pen(sky)
    for y in range(160):
        d.line((0, y, 255, y), min(6, y//17 + 1))
    for r, ink in [(30, 5), (26, 6), (22, 7)]:
        d.ellipse((118-r, 68-r, 118+r, 68+r), ink)
    for _ in range(32):
        x, y = rng.randrange(256), rng.randrange(4, 105)
        d.line((x, y, x + rng.randrange(4, 34), y), min(6, y//17 + 2))
    # Draw every feature across both edges of the scroll wrap. Reuse its
    # local seed so even the narrow wisps align at the 255 -> 0 boundary.
    for x, y, size in [(7, 68, 6), (59, 76, 5), (112, 90, 6), (178, 73, 7), (214, 52, 4)]:
        for xx in (x-256, x, x+256):
            clouds(pen(mist), Random(x), xx, y, size, (7, 8, 9, 10))
    d = pen(ridge)
    for layer in range(2):
        d.rectangle((0, 115+layer*16, 255, 159), 11+layer)
        for peak in range(0, 256, 32):
            y = rng.randrange(79, 103) + layer*19
            w = rng.randrange(30, 50)
            for x in (peak-256, peak, peak+256):
                d.polygon([(x-w, y+33), (x-9, y+8), (x-6, y+8), (x, y),
                           (x+13, y+12), (x+16, y+12), (x+w, y+32),
                           (x+w, 159), (x-w, 159)], 11+layer)
                d.polygon([(x-w, y+33), (x-9, y+8), (x-6, y+8), (x, y),
                           (x-2, y+7), (x-9, y+12), (x-6, y+12),
                           (x-13, y+19)], 9+layer)
                d.line((x, y, x+5, y+5), 8+layer)
    d = pen(front)
    for x, y, size in [(7, 127, 5), (44, 140, 7), (91, 128, 4), (122, 138, 5),
                       (165, 128, 6), (201, 140, 7), (230, 119, 4)]:
        for xx in (x-256, x, x+256):
            clouds(d, Random(x), xx, y, size, (8, 14, 15, 13))
    d.rectangle((0, 144, 255, 159), 13)
    for _ in range(22):
        x, y = rng.randrange(220), rng.randrange(114, 157)
        d.line((x, y, x+rng.randrange(4, 24), y), rng.choice((14, 15)))
    return [(image, 0) for image in (sky, mist, ridge, front)], b"".join(
        palette(colors(bank)) for bank in FLIGHT)


def spark(radius):
    image = canvas()
    d = pen(image)
    for r, ink in [(radius, 1), (max(1, radius-2), 2), (max(1, radius-4), 3)]:
        d.polygon([(8-r, 8), (7, 7), (8, 8-r), (9, 7), (8+r, 8), (9, 9),
                   (8, 8+r), (7, 9)], ink)
    if radius > 2:
        d.rectangle((7, 7, 9, 9), 3)
    p = image.load()
    return bytes(p[x, y] | p[x+1, y] << 4 for top in (0, 8) for left in (0, 8)
                 for y in range(top, top+8) for x in range(left, left+8, 2))


def install(tree):
    directory = tree / "graphics/horizon_intro"
    directory.mkdir(exist_ok=True)
    counts = {}
    for scene in (ocean, flight, stadium):
        name = scene.__name__
        layers, pal = scene()
        if scene is stadium:
            facade, front = pack_layers(layers[-1:])
            if len(facade) > 16384:
                raise ValueError("Stadium facade exceeds character block 2")
            (directory / "arena.4bpp").write_bytes(facade)
            counts["arena"] = len(facade)//32
            tiles, maps = pack_layers(layers[:-1])
            beam = unpack("<1024H", maps[2048:])
            maps.extend(pack("<1024H", *(beam[i ^ 31] ^ 0x400 for i in range(1024))))
            maps.extend(front)
            if len(maps) > 8192:
                raise ValueError("Screenblock overflow")
        else:
            tiles, maps = pack_layers(layers)
        counts[name] = len(tiles)//32
        (directory / f"{name}.4bpp").write_bytes(tiles)
        (directory / f"{name}.bin").write_bytes(maps)
        (directory / f"{name}.gbapal").write_bytes(pal)
    (directory / "spark.4bpp").write_bytes(b"".join(spark(r) for r in (7, 4, 2)))
    return counts
