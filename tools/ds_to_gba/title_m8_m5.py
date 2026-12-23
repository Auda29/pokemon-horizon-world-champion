"""Original 240×160 title art, packed into two native 4bpp BGs."""

from struct import pack

SKY = (
    (16, 24, 45), (24, 32, 66), (40, 50, 86), (61, 67, 111),
    (85, 79, 125), (127, 99, 142), (182, 128, 148), (231, 160, 139),
    (255, 199, 144), (255, 239, 191), (24, 43, 82), (37, 64, 101),
    (51, 96, 123), (104, 151, 167), (255, 201, 140), (177, 191, 232),
)
INK = (
    (0, 0, 0), (12, 19, 40), (31, 40, 75), (31, 55, 134),
    (50, 94, 195), (112, 147, 226), (162, 188, 219), (231, 239, 245),
    (154, 77, 55), (203, 125, 53), (244, 166, 49), (255, 206, 61),
    (255, 226, 121), (255, 245, 191), (232, 120, 97), (255, 239, 190),
)

WATER_GLINT = 13
SUN_GLINT = 14
STAR_LIGHT = 15
START_INK = 15

# Letter silhouettes plotted in native pixels. The first path is the face and
# second cuts the counter. É has a separate accent path. Each word has its own cap height and weight.
H = (27, 0, (0,0,8,0,8,12,18,12,18,0,26,0,26,27,18,27,18,18,8,18,8,27,0,27))
O = (30, 0, (5,0,24,0,29,5,29,22,24,27,5,27,0,22,0,5),
     (10,6,19,6,21,8,21,19,19,21,10,21,8,19,8,8))
R = (30, 0, (0,0,23,0,28,5,28,12,26,15,21,17,29,27,19,27,11,18,8,18,8,27,0,27),
     (8,6,18,6,20,7,20,10,18,12,8,12))
I = (15, 0, (0,0,14,0,14,5,11,5,11,22,14,22,14,27,0,27,0,22,3,22,3,5,0,5))
Z = (28, 0, (1,0,27,0,27,5,10,21,27,21,27,27,0,27,0,22,17,6,1,6))
N = (30, 0, (0,0,7,0,22,16,22,0,29,0,29,27,22,27,7,11,7,27,0,27))
HORIZON = (H, O, R, I, Z, O, N)

ROUND_O = (17, 1, (4,0,12,0,16,4,16,13,12,17,4,17,0,13,0,4),
           (6,4,10,4,11,6,11,11,10,13,6,13,5,11,5,6))
POKEMON = (
    (17, 0, (0,2,12,0,16,3,16,9,13,12,6,13,7,17,2,18), (5,6,10,5,11,6,11,8,6,9)),
    ROUND_O,
    (17, 1, (0,1,5,0,5,7,11,0,16,0,10,8,16,16,10,17,5,11,5,17,0,17)),
    (14, 1, (0,0,13,0,13,4,5,4,5,7,12,7,12,11,5,11,5,13,13,13,13,17,0,17),
     (), (6,-3,9,-7,14,-7,10,-3)),
    (20, 1, (1,0,6,0,10,6,14,0,18,0,19,17,14,17,14,8,10,13,6,8,5,17,0,17)),
    ROUND_O,
    (17, 0, (2,0,7,1,12,10,12,2,16,3,16,18,11,18,6,9,5,18,0,17)),
)

CAPTIONS = {
    "A": (14, 17, 17, 31, 17, 17, 17),
    "C": (15, 16, 16, 16, 16, 16, 15),
    "D": (30, 17, 17, 17, 17, 17, 30),
    "E": (31, 16, 16, 30, 16, 16, 31),
    "H": (17, 17, 17, 31, 17, 17, 17),
    "I": (14, 4, 4, 4, 4, 4, 14),
    "K": (17, 18, 20, 24, 20, 18, 17),
    "L": (16, 16, 16, 16, 16, 16, 31),
    "M": (17, 27, 21, 21, 17, 17, 17),
    "N": (17, 25, 21, 21, 19, 17, 17),
    "O": (14, 17, 17, 17, 17, 17, 14),
    "P": (30, 17, 17, 30, 16, 16, 16),
    "R": (30, 17, 17, 30, 20, 18, 17),
    "S": (15, 16, 16, 14, 1, 1, 30),
    "T": (31, 4, 4, 4, 4, 4, 4),
    "U": (17, 17, 17, 17, 17, 17, 14),
    "Ü": (17, 17, 17, 17, 17, 17, 14),
    "W": (17, 17, 17, 21, 21, 27, 17),
}

CAPTION_ACCENTS = {
    "Ü": (-2, 10),
}

START_CAPTIONS = {
    "en": "PRESS START",
    "de": "DRÜCKE START",
}


def draw_caption(draw, text, center, top, color, spacing):
    left = center - (len(text) * (5 + spacing) - spacing) // 2
    for i, char in enumerate(text):
        x0 = left + i * (5 + spacing)
        for row, pattern in enumerate(CAPTIONS.get(char, ())):
            for col in range(5):
                if pattern & (16 >> col):
                    draw.point((x0 + col, top + row), fill=color)
        if char in CAPTION_ACCENTS:
            dy, pattern = CAPTION_ACCENTS[char]
            for col in range(5):
                if pattern & (16 >> col):
                    draw.point((x0 + col, top + dy), fill=color)


def draw_word(layer, glyphs, top, spacing, face_rows, bevel, edges):
    from PIL import Image, ImageChops, ImageDraw, ImageFilter

    width = sum(glyph[0] for glyph in glyphs) + spacing * (len(glyphs) - 1)
    left = (240 - width) // 2
    mask = Image.new("L", layer.size)
    draw = ImageDraw.Draw(mask)
    for width, drop, *paths in glyphs:
        for path, color in zip(paths, (255, 0, 255)):
            if path:
                points = [(left + x, top + drop + y)
                          for x, y in zip(path[::2], path[1::2], strict=True)]
                draw.polygon(points, fill=color)
        left += width + spacing

    inner = mask.filter(ImageFilter.MaxFilter(3))
    outer = inner.filter(ImageFilter.MaxFilter(3))
    shadow = ImageChops.offset(outer, 1, 3)
    layer.paste(edges[0], mask=shadow)
    layer.paste(edges[1], mask=outer)
    layer.paste(edges[2], mask=inner)
    face = Image.new("P", layer.size)
    draw = ImageDraw.Draw(face)
    for first, last, color in face_rows:
        draw.rectangle((0, top + first, 239, top + last), fill=color)
    layer.paste(face, mask=mask)
    layer.paste(bevel[0], mask=ImageChops.subtract(mask, ImageChops.offset(mask, 1, 1)))
    layer.paste(bevel[1], mask=ImageChops.subtract(mask, ImageChops.offset(mask, 0, -1)))


def spans(draw, color, rows):
    for y, start, end in rows:
        draw.line((start, y, end, y), fill=color)


def coast_art(sky):
    from PIL import ImageDraw

    d = ImageDraw.Draw(sky)
    for y, color in ((19, 2), (36, 3), (54, 4), (70, 5), (84, 6), (97, 7), (108, 8)):
        d.rectangle((0, y, 239, 116), fill=color)

    # Bank of clouds left of the island, lit from below through the inlets.
    d.polygon(((0,35),(5,35),(9,31),(16,30),(19,27),(24,26),(31,28),(33,32),
               (43,32),(48,35),(59,36),(64,40),(75,42),(57,46),(42,45),(33,48),
               (19,45),(9,46),(0,43)), fill=3)
    d.polygon(((0,37),(13,36),(18,33),(27,32),(33,36),(44,35),(50,39),(62,40),
               (65,42),(46,43),(37,46),(28,45),(24,42),(0,43)), fill=4)
    d.polygon(((0,55),(12,51),(19,51),(22,48),(31,47),(37,50),(44,50),(50,54),
               (64,55),(74,59),(86,61),(77,64),(56,65),(47,62),(36,66),(18,62),
               (8,64),(0,62)), fill=3)
    d.polygon(((0,57),(11,56),(20,58),(29,54),(35,54),(39,57),(48,56),(55,60),
               (72,60),(76,62),(59,63),(48,60),(41,64),(26,60),(18,61),(0,61)), fill=5)
    d.polygon(((0,80),(6,76),(17,76),(21,72),(25,70),(33,70),(39,73),(45,73),
               (54,79),(69,80),(76,84),(87,87),(73,92),(58,91),(39,94),(28,91),
               (18,93),(0,90)), fill=5)
    d.polygon(((0,84),(11,81),(19,83),(26,78),(34,77),(43,81),(53,81),(63,85),
               (77,85),(84,88),(72,91),(60,89),(46,92),(32,92),(24,88),(12,91),
               (0,89)), fill=6)
    d.polygon(((0,87),(13,86),(20,88),(30,84),(40,84),(45,87),(54,86),(68,89),
               (75,89),(65,91),(56,90),(46,93),(33,92),(25,89),(15,92),(0,89)), fill=7)
    spans(d, 8, ((89, 3, 10), (91, 13, 17), (89, 25, 30), (92, 35, 44), (90, 51, 54),
                 (90, 63, 67), (98, 11, 23), (99, 27, 33), (97, 47, 57), (98, 61, 65)))

    # Taller cloud shoulders to the east. Soft seams use a local 2×2 pattern.
    d.polygon(((239,29),(231,30),(227,26),(221,24),(216,26),(211,25),(205,27),
               (202,31),(197,32),(194,34),(182,35),(176,39),(195,41),(222,38),
               (233,40),(239,38)), fill=3)
    d.polygon(((239,34),(226,33),(221,29),(214,29),(206,33),(198,34),(192,38),
               (184,38),(190,41),(208,39),(221,36),(233,39),(239,37)), fill=4)
    d.polygon(((239,59),(231,54),(224,54),(220,50),(213,50),(208,52),(201,52),
               (197,55),(188,55),(181,59),(168,61),(164,65),(176,68),(195,65),
               (207,69),(220,66),(229,68),(239,66)), fill=4)
    d.polygon(((239,62),(231,59),(223,61),(217,56),(208,56),(202,59),(191,59),
               (184,63),(176,64),(169,64),(177,67),(195,64),(206,67),(220,64),
               (228,66),(239,64)), fill=5)
    d.polygon(((239,75),(232,72),(223,72),(216,67),(210,66),(203,68),(197,74),
               (185,77),(181,80),(170,80),(157,87),(163,91),(181,93),(197,87),
               (208,93),(224,91),(231,94),(239,91)), fill=5)
    d.polygon(((239,83),(231,79),(220,80),(215,76),(209,76),(203,81),(191,81),
               (185,85),(174,84),(164,88),(178,91),(187,89),(198,86),(206,90),
               (212,91),(223,88),(233,91),(239,89)), fill=6)
    d.polygon(((239,88),(232,85),(223,86),(216,83),(209,82),(201,85),(195,84),
               (188,89),(178,87),(165,89),(178,92),(197,89),(206,92),(222,90),
               (234,93),(239,91)), fill=7)
    spans(d, 8, ((90, 171, 179), (90, 188, 195), (91, 209, 218), (88, 225, 230), (92, 231, 236),
                 (99, 176, 184), (97, 194, 206), (98, 209, 213), (100, 236, 239)))
    for y, first, last in ((82, 9, 17), (83, 24, 37), (84, 33, 40), (85, 59, 68),
                           (84, 176, 183), (87, 181, 190), (84, 210, 218), (86, 223, 233)):
        for x in range(first + (first + y) % 2, last, 2):
            d.point((x, y), fill=7)

    # The low sun and two distinct chains of receding islands.
    d.ellipse((99, 80, 140, 121), fill=8)
    d.ellipse((103, 84, 136, 117), fill=9)
    spans(d, 8, ((101, 100, 123), (107, 111, 132), (112, 106, 127)))
    d.polygon(((0,104),(13,103),(25,98),(34,98),(43,101),(54,101),(65,105),
               (76,106),(85,110),(99,113),(0,118)), fill=5)
    d.polygon(((0,108),(10,106),(24,104),(34,104),(44,107),(56,106),(67,109),
               (78,110),(91,114),(0,118)), fill=3)
    d.polygon(((239,99),(228,97),(217,99),(207,97),(197,99),(190,103),(180,105),
               (171,108),(158,110),(142,114),(239,117)), fill=5)
    d.polygon(((239,105),(225,105),(218,103),(210,103),(200,106),(190,107),
               (182,110),(169,110),(152,114),(239,117)), fill=4)
    d.polygon(((239,109),(228,109),(215,107),(206,108),(197,111),(185,112),
               (174,114),(239,116)), fill=3)

    d.rectangle((0, 115, 239, 159), fill=11)
    d.polygon(((0,115),(239,115),(239,120),(198,122),(156,120),(124,123),
               (93,123),(65,121),(30,123),(0,121)), fill=12)
    d.polygon(((0,136),(32,137),(53,140),(82,138),(109,141),(141,140),(153,139),
               (185,140),(207,137),(239,137),(239,159),(0,159)), fill=10)
    spans(d, 12, ((125, 10, 29), (126, 35, 56), (128, 1, 13), (129, 25, 41),
                  (130, 62, 78), (135, 23, 45), (136, 48, 66), (140, 61, 78),
                  (123, 165, 183), (124, 191, 219), (126, 225, 239), (129, 178, 191),
                  (131, 197, 219), (134, 168, 180), (135, 184, 203), (141, 160, 177)))
    spans(d, 8, ((115, 103, 134), (116, 113, 127), (117, 110, 117), (118, 120, 130)))
    spans(d, SUN_GLINT, ((119, 106, 118), (119, 122, 129), (121, 112, 135), (122, 105, 117),
                        (124, 103, 124), (125, 112, 120), (126, 126, 141), (128, 100, 111),
                        (129, 108, 128), (131, 116, 141), (132, 96, 105), (133, 108, 117),
                        (135, 124, 140), (137, 96, 116)))
    spans(d, WATER_GLINT, ((117, 36, 48), (118, 68, 86), (119, 14, 24), (121, 50, 56),
                           (124, 15, 22), (125, 64, 78), (127, 44, 53), (130, 19, 28),
                           (133, 53, 65), (137, 74, 84), (118, 147, 168), (119, 197, 219),
                           (121, 168, 183), (123, 223, 230), (127, 153, 165), (127, 188, 198),
                           (131, 168, 181), (132, 215, 228), (136, 143, 166), (143, 162, 176),
                           (122, 129, 139), (123, 107, 121), (125, 98, 106), (129, 130, 144),
                           (133, 127, 146), (135, 97, 118), (137, 122, 151)))

    # Dark rocks and short grasses frame the bay without mirroring it.
    d.polygon(((0,132),(8,136),(16,136),(20,139),(28,140),(35,145),(45,147),
               (56,153),(65,154),(73,159),(0,159)), fill=0)
    d.polygon(((239,128),(231,130),(224,133),(219,132),(212,137),(203,138),
               (200,142),(190,145),(179,150),(175,154),(163,159),(239,159)), fill=0)
    spans(d, 11, ((137, 9, 15), (140, 19, 23), (144, 29, 33), (148, 40, 46), (152, 49, 53),
                  (132, 230, 235), (135, 221, 226), (139, 211, 217), (142, 204, 207), (150, 182, 188)))
    for x, y in ((5, 135), (14, 137), (24, 143), (41, 148), (56, 154),
                 (228, 134), (216, 138), (207, 142), (194, 146), (181, 151)):
        d.line((x - 3, y - 5, x, y - 1, x + 1, y - 6), fill=0)
        d.point((x + 3, y - 3), fill=0)
        d.point((x + 2, y - 2), fill=0)

    for x, y in ((9, 10), (24, 19), (54, 7), (75, 12), (104, 6), (131, 7),
                 (169, 11), (190, 9), (219, 10), (235, 16), (37, 34), (215, 42)):
        d.point((x, y), fill=STAR_LIGHT)
    for x, y in ((38, 15), (151, 5), (202, 18), (231, 5)):
        d.line((x, y - 2, x, y + 2), fill=4)
        d.line((x - 1, y, x + 1, y), fill=STAR_LIGHT)
        d.point((x, y - 1), fill=STAR_LIGHT)
        d.point((x, y + 1), fill=STAR_LIGHT)


def title_layers(lang="en"):
    from PIL import Image, ImageDraw

    start_caption = START_CAPTIONS.get(lang, START_CAPTIONS["en"])
    sky = Image.new("P", (240, 160), 1)
    sky.putpalette([c for rgb in SKY for c in rgb])
    coast_art(sky)

    logo = Image.new("P", sky.size)
    logo.putpalette([c for rgb in INK for c in rgb])
    draw_word(logo, POKEMON, 17, 2, ((-7, 4, 12), (5, 12, 11), (13, 19, 10)),
              (13, 9), (1, 3, 4))
    draw_word(logo, HORIZON, 43, 3, ((0, 4, 13), (5, 13, 12), (14, 20, 11), (21, 27, 10)),
              (13, 8), (1, 1, 2))
    d = ImageDraw.Draw(logo)
    d.polygon(((46,78),(196,78),(201,83),(196,95),(44,95),(39,89),(39,83)), fill=1)
    d.polygon(((46,77),(195,77),(199,81),(199,88),(194,93),(45,93),(40,88),(40,83)),
              fill=2, outline=9)
    d.line((50, 78, 193, 78), fill=12)
    d.line((56, 91, 189, 91), fill=3)
    draw_caption(d, "WORLD CHAMPION", 128, 82, 7, 2)

    # Enamel Poké Ball set into the banner's left clasp.
    d.ellipse((37, 75, 58, 96), fill=1)
    d.ellipse((38, 75, 57, 94), fill=9)
    d.arc((39, 76, 56, 93), 180, 328, fill=13)
    d.ellipse((41, 78, 54, 91), fill=2)
    d.ellipse((42, 79, 53, 90), fill=6)
    d.pieslice((42, 79, 53, 90), 180, 360, fill=14)
    spans(d, 1, ((84, 42, 53), (85, 42, 53)))
    d.ellipse((45, 82, 50, 87), fill=1)
    d.ellipse((46, 83, 49, 86), fill=13)
    d.point((45, 80), fill=13)
    d.point((47, 79), fill=13)
    d.polygon(((190,82),(192,85),(190,88),(188,85)), fill=10)
    d.point((190, 84), fill=13)

    d.polygon(((77,138),(162,138),(166,142),(166,151),(162,155),
               (77,155),(73,151),(73,142)), fill=1)
    d.line((79, 139, 160, 139), fill=5)
    d.line((79, 154, 160, 154), fill=3)
    d.point((76, 142), fill=6)
    d.point((163, 142), fill=6)
    draw_caption(d, start_caption, 120, 143, START_INK, 1)
    return sky, logo


def pack_layer(image, palette_slot):
    pixels = image.load()
    tiles = {bytes(32): 0}  # transparent tile for the offscreen map cells
    entries = [0] * (32 * 32)
    for row in range(20):
        for col in range(30):
            tile = bytes(pixels[col * 8 + x, row * 8 + y]
                         | (pixels[col * 8 + x + 1, row * 8 + y] << 4)
                         for y in range(8) for x in range(0, 8, 2))
            entries[row * 32 + col] = tiles.setdefault(tile, len(tiles)) | (palette_slot << 12)
    if len(tiles) > 512:
        raise ValueError(f"Title BG exceeds one 16 KiB character block: {len(tiles)} tiles")
    return b"".join(tiles), pack("<1024H", *entries)


def encode_color(rgb):
    r, g, b = rgb
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


def install(tree, lang="en"):
    directory = tree / "graphics/horizon_title"
    directory.mkdir(exist_ok=True)
    counts = {}
    for slot, (name, image) in enumerate(zip(("coast", "logo"), title_layers(lang=lang), strict=True)):
        tiles, tilemap = pack_layer(image, slot)
        if name == "coast" and (len(tiles) > 448 * 32 or len(tilemap) != 32 * 32 * 2):
            raise ValueError("Menu BG1 requires at most 448 coast tiles and a 32x32 map at screenblock 7")
        (directory / f"{name}.4bpp").write_bytes(tiles)
        (directory / f"{name}.bin").write_bytes(tilemap)
        counts[name] = len(tiles) // 32
    (directory / "colors.gbapal").write_bytes(pack("<32H", *(encode_color(rgb) for rgb in SKY + INK)))
    return counts
