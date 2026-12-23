"""Original 4bpp enamel pins, packed in regional grant-bit order for BG3."""
from struct import pack

from PIL import Image, ImageDraw

from .title_m8_m5 import encode_color

# Each contour occupies a 14x14 grid. Coordinates use hexadecimal x,y pairs.
# Ink, gold, white and laurel green are shared, followed by four enamel pairs.
COMMON = "000000 292442 904324 fba82c fff190 ffffff 196344 71e855"
PALETTES = (
    "23659e 57d9fa c04632 ff8961 71389e d697ff 168555 7cf79a",
    "545379 bfbce4 1162ac 51caff c72b47 ff7791 248046 87ee4e",
    "724230 ee9559 216e87 63e9ce b82828 ff6240 3c54af 9fbeff",
    "485788 9aa7cf 177251 79e574 713694 c179fd 0c7fb4 6deaff",
)
MUTED = "000000 566077 6d7990 e9eef2 aebac6 c2cbd2 748196 909baa " + "7a899c 9eaaba " * 4

# The number picks an enamel pair. Johto (Falkner to Clair), Kanto (Brock
# to Blue), Hoenn (Roxanne to Juan), Sinnoh (Fantina third, Wake fifth).
BADGES = (
    ((0, "0a 21 d0 b4 74 a6 68 89 3c 0c"),  # wing
     (3, "06 21 55 60 80 95 c1 d6 aa 7d 4b"),
     (1, "20 b0 d2 db bd 2d 0b 02"),
     (2, "50 90 a3 d5 ca 8a 7d 3b 07 33"),
     (1, "10 54 93 d0 ca 8d 64 4d 1b"),
     (0, "40 90 d5 ac 6d 2c 05"),
     (0, "50 80 85 c3 d6 98 cb 9d 67 4d 1b 48 06 13 55"),
     (2, "02 61 90 dc 99 7d 4b 61 1a 33")),
    ((0, "40 91 d5 cc 5d 09 04"),
     (1, "60 81 d8 bb 8d 4d 1b 08"),
     (2, "60 93 d1 b6 d9 9a 8d 6a 2d 38 06 43 31"),
     (3, "50 80 94 c3 d7 99 bb 7d 69 3d 1b 39 06 13 44"),
     (2, "03 30 63 a0 d2 d6 6d 07"),
     (0, "40 90 d4 d9 9d 4d 09 04"),  # Marsh, with an inset amber cabochon
     (2, "09 34 37 60 94 a7 c5 db 8d 4d"),
     (3, "0b 25 62 d0 c8 8c 3c 1d")),
    ((0, "03 60 d3 d6 89 8d 5d 59 06"),
     (1, "00 51 65 80 d1 c8 8c 4d 19"),
     (0, "60 d0 87 d6 3d 57 07"),
     (2, "0a 23 56 70 a6 c2 db 8d 5c 3d"),
     (0, "05 33 51 b1 d5 d8 bb 9d 5b 3d 0a"),
     (3, "01 33 68 a3 d1 d6 7d 6d 06"),
     (3, "03 51 65 a0 d3 d8 8c 69 3d 08"),
     (1, "06 30 75 b2 d6 ba 7d 4a 1c")),
    ((0, "90 d3 9a 5d 1c 08 44"),
     (1, "06 40 77 b0 d3 d8 8c 6d 29"),
     (2, "02 40 65 90 d2 cb 8a 6d 49 1b"),
     (0, "00 50 55 85 80 d0 dc 9d 98 48 4d 0c"),
     (3, "00 43 82 d0 c8 8b 6d 29"),
     (0, "20 b0 d2 c8 6d 18 02"),
     (3, "60 93 86 d5 dc 8a 6d 49 0c 05 55 33"),
     (3, "40 60 64 94 90 b0 b5 d5 da 9a 8d 5d 4a 0a 05 25 20")),
)
# One hex digit per pixel, in banks 11, 13 and 14 respectively.
SEALS = (
    (  # Crimson cap over the gold and silver slopes of Mt. Silver
        ".....111111.....",
        "...11bbbbba11...",
        "..1bbbaaaaaaa1..",
        "..1baaa11aaaa1..",
        ".1baa115511aaa1.",
        ".15551555515551.",
        ".1aaa115511aaa1.",
        "..1aaaa11aaaa1..",
        "...1111551111...",
        "..143155551591..",
        ".14515555881991.",
        ".14315455891891.",
        ".12144358899181.",
        ".11143359988111.",
        "....12339881....",
        ".....111111.....",
    ),
    (  # Emerald, cut corners and a stepped gold bezel
        "....11111111....",
        "...1544444331...",
        "..141111111131..",
        ".14155bbb776131.",
        "1415577777666131",
        "141b5b7777666121",
        "131bb77bb766a121",
        "1317767b6766a131",
        "13177676676aa131",
        "13167666676aa131",
        "1216677776abb131",
        "12166666aabb7131",
        ".13166aaaab7131.",
        "..131111111131..",
        "...1233333321...",
        "....11111111....",
    ),
    (  # Crown prongs, platinum shield and an icy crystal
        ".......11.......",
        "..11..1441..11..",
        "..141.1331.141..",
        "..143143341341..",
        ".11533344333311.",
        ".15911111111951.",
        ".1518cc11cc8151.",
        ".1518c1ff1c8191.",
        ".159815ffe18991.",
        ".15981ffee18981.",
        "..15981fe18981..",
        "..159981189981..",
        "...1599889981...",
        "....15999981....",
        ".....118811.....",
        ".......11.......",
    ),
)
# 1 ink, 3 gold, 4 glint, 6 green, 8 deep enamel, 9 light enamel.
RIBBONS = (
    ("....1331", "..134691", ".1496961", "13996631", "1696631.", "136331..", ".131....", "11......"),
    ("13333331", "14444441", ".18..81.", "13999931", ".18..81.", ".18..81.", ".13..31.", "131..131"),
    ("..13331.", ".149991.", "1398131.", "1981....", "19881331", "13999931", ".133331.", "...11..."),
    ("...11...", "..1441..", ".139931.", "13988931", "13899831", ".138831.", "..1331..", "...11..."),
)


def enamel(pair, path):
    image = Image.new("P", (16, 16))
    mask = Image.new("1", image.size)
    ImageDraw.Draw(mask).polygon([(int(x, 16) + 1, int(y, 16) + 1) for x, y in path.split()], 1)
    for y in range(1, 15):
        for x in range(1, 15):
            if not mask.getpixel((x, y)):
                continue
            if not all(mask.getpixel(p) for p in ((x-1, y), (x+1, y), (x, y-1), (x, y+1))):
                color = 1
            elif not mask.getpixel((x-1, y-1)) or not mask.getpixel((x, y-2)):
                color = 5
            else:
                color = 8 + 2 * pair + (x + y < 16)
            image.putpixel((x, y), color)
    d = ImageDraw.Draw(image)
    for x, y in ((5, 6), (6, 5)):
        if image.getpixel((x, y)) >= 8:
            d.point((x, y), 5)
    return image


def pixel_art(rows, size):
    if len(rows) != size or any(len(row) != size for row in rows):
        raise ValueError(f"Expected {size}×{size} career icon")
    image = Image.new("P", (size, size))
    image.putdata([int(c, 16) if c != "." else 0 for row in rows for c in row])
    return image


def cup(laurels):
    image = Image.new("P", (16, 16))
    d = ImageDraw.Draw(image)
    d.rounded_rectangle((2, 3, 13, 8), 2, outline=2)
    d.rectangle((6, 8, 9, 12), 3, 1)
    d.rectangle((4, 12, 11, 14), 3, 1)
    d.polygon([(3, 1), (12, 1), (10, 8), (8, 10), (6, 10), (4, 7)], 3, 1)
    d.line((4, 2, 11, 2), 4)
    d.line((5, 3, 6, 6), 5)
    d.line((9, 7, 10, 3), 2)
    if laurels:
        for x, y in ((0, 5), (0, 8), (1, 11), (3, 13)):
            for a, step in ((x, 1), (15-x, -1)):
                d.line((a, y, a + step, y + 2), 6)
                d.point((a + step, y), 7)
    return image


def tiles(image):
    p = image.load()
    return bytes(p[x+i, y+j] | p[x+i+1, y+j] << 4
                 for y in range(0, image.height, 8) for x in range(0, image.width, 8)
                 for j in range(8) for i in range(0, 8, 2))


def install(tree):
    directory = tree / "graphics/horizon_career"
    directory.mkdir(exist_ok=True)
    pins = [enamel(*pin) for row in BADGES for pin in row]
    # Inner facets distinguish the two Kanto stones and the petals of Rainbow.
    ImageDraw.Draw(pins[13]).ellipse((4, 4, 11, 11), 3, 1)
    ImageDraw.Draw(pins[13]).line((6, 5, 8, 5), 4)
    d = ImageDraw.Draw(pins[11])
    d.ellipse((5, 5, 10, 10), 4, 1)
    for x, y, color in ((7, 3, 13), (11, 6, 11), (4, 8, 9)):
        d.rectangle((x, y, x + 1, y + 1), color)
    badges = [tiles(pin) for pin in pins]
    if len(set(badges)) != 32:
        raise ValueError("Expected 32 distinct badge pins")
    socket = Image.new("P", (16, 16))
    d = ImageDraw.Draw(socket)
    d.rounded_rectangle((2, 2, 13, 13), 4, 0, 5)
    d.rounded_rectangle((2, 2, 13, 12), 4, 0, 8)
    d.line((5, 3, 10, 3), 4)
    atlas = b"".join(badges) + b"".join(tiles(pixel_art(rows, 16)) for rows in SEALS)
    atlas += tiles(cup(False)) + tiles(socket)
    atlas += b"".join(tiles(pixel_art(rows, 8)) for rows in RIBBONS)
    atlas += tiles(cup(True))
    if len(atlas) != 156 * 32:
        raise ValueError("Career atlas must occupy BG tiles 352–507")
    colors = [COMMON + " " + row for row in PALETTES] + [MUTED]
    palette = pack("<80H", *(encode_color(bytes.fromhex(c)) for row in colors for c in row.split()))
    (directory / "pins.4bpp").write_bytes(atlas)
    (directory / "pins.gbapal").write_bytes(palette)
