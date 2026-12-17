"""Original 4bpp scenery for the M5 Sinnoh maps.

Metatile crops reuse a small set of indexed pieces. A zero ink is transparent
on the upper layer, so a roof eave or fixture can retain the floor beneath it.
"""

from collections import Counter
from functools import cached_property
from math import cos, pi, sin

from .sinnoh import read_land
from .sinnoh_polish_m5 import COLLISION, COVERED, MASK, SNOW_FOREST
from .tilesets import BLANK_PALETTE, BLANK_TILE, TILES_PER_BANK

MUD_LAND_PATHS = tuple(f"res/field/maps/data/map_data_{member:03}.bin" for member in range(88, 92))
QUADRANTS = ((0, 0), (8, 0), (0, 8), (8, 8))
EMPTY = (0,) * 4
HFLIP = 0x400
VFLIP = 0x800
PALETTE_MASK = 0xF000
GYMS = (
    "OREBURGH_CITY_GYM", "ETERNA_CITY_GYM", "HEARTHOME_CITY_GYM_LEADER_ROOM",
    "VEILSTONE_CITY_GYM", "PASTORIA_CITY_GYM", "CANALAVE_CITY_GYM",
    "SNOWPOINT_CITY_GYM", "SUNYSHORE_CITY_GYM_ROOM_3",
)


def rectangle(left, top, right, bottom):
    return ((x, y) for y in range(top, bottom) for x in range(left, right))


def recolor(ref, palette):
    return (ref & ~PALETTE_MASK) | (palette << 12) if ref & MASK else 0


def palette(editor, colors):
    """Claim a blank usable BG slot, including an unused optional accent slot."""
    slot = next((i for i in (*editor.spare_palettes, editor.accent_slot)
                 if i is not None and editor.bank.palettes[i] == BLANK_PALETTE), None)
    if slot is None:
        raise ValueError(f"{editor.bank.source}: no spare palette for Sinnoh fidelity")
    editor.palettes[slot] = editor.bank.palettes[slot] = tuple(colors)
    editor.generated_palettes[slot] = editor.palettes[slot]
    return slot


class Scene:
    def __init__(self, map_, art):
        self.map, self.art, self.editor = map_, art, map_.art
        self.before = tuple(map_.blocks)
        self.changed = set()

    @cached_property
    def trees(self):
        m = self.map
        intact = (tree for tree in m.tree_footprints
                  if any(m.block(p) == m.original[m.index(p)] for p in tree))
        return set().union(*intact)

    def number(self, p):
        return self.before[self.map.index(p)] & MASK

    def refs(self, number):
        bank = self.editor.bank if number >= TILES_PER_BANK else self.map.primary
        return bank.cells[number % TILES_PER_BANK]

    def canvas(self, size=(8, 8), background=0):
        image = self.art.image.new("L", size, background)
        return image, self.art.draw(image)

    def piece(self, image, slot):
        pixels = image.tobytes()
        if pixels == BLANK_TILE:
            return 0
        editor = self.editor
        if pixels not in editor.pixels:
            tile = next(editor.free, None)
            if tile is None:
                editor.pixels[pixels] = editor.overflow.tile(pixels)
            else:
                editor.bank.tiles[tile] = pixels
                editor.index_tile(pixels, tile + TILES_PER_BANK)
                editor.bank.dirty = True
        return editor.pixels[pixels] | (slot << 12)

    def pieces(self, image, slot):
        return tuple(self.piece(image.crop((x, y, x + 8, y + 8)), slot) for x, y in QUADRANTS)

    def put(self, p, refs, *, under_event=False):
        if p in self.trees or p in self.map.occupied and not under_event:
            raise ValueError(f"{self.map.header}: scenery would cover tree or event at {p}")
        attr = (self.map.attribute(self.number(p)) & 0xFFF) | COVERED
        number = self.editor.metatile(refs, attr)
        self.map.put(p, number)
        self.changed.add(p)

    def paint(self, p, image, slot, *, base=None, under_event=False):
        pieces = self.pieces(image, slot)
        refs = pieces + EMPTY if base is None else self.refs(base)[:4] + pieces
        self.put(p, refs, under_event=under_event)

    def overlay(self, p, pieces, *, base=None, under_event=False):
        base = self.number(p) if base is None else base
        self.put(p, self.refs(base)[:4] + tuple(pieces), under_event=under_event)

    def open(self, p, behaviors=(0,)):
        return (self.map.inside(p) and p not in self.map.occupied and p not in self.trees
                and not self.before[self.map.index(p)] & COLLISION
                and self.map.attribute(self.number(p)) & 0xFF in behaviors)

    def solid(self, p):
        return (self.map.inside(p) and p not in self.map.occupied and p not in self.trees
                and self.before[self.map.index(p)] & COLLISION)

    def replace_canopies(self, points):
        footprint = set(points)
        for tree in self.map.tree_footprints:
            if tree & footprint and tree & self.trees:
                footprint.update(tree)
        if any(not self.before[self.map.index(p)] & COLLISION or p in self.map.occupied for p in footprint):
            raise ValueError(f"{self.map.header}: scenery would cover an opening or floor")
        self.trees.difference_update(footprint)
        return footprint

    def ground(self, p, number):
        # Use the requested picture, retaining the point's movement attributes.
        self.put(p, self.refs(number))

    def region(self, left, top, right, bottom, *, number=None):
        for p in rectangle(left, top, right, bottom):
            if self.map.inside(p) and (number is None or self.number(p) == number):
                yield p


def mine(scene):
    rail, d = scene.canvas()
    d.rectangle((0, 1, 7, 3), fill=3)
    d.line((0, 1, 7, 1), fill=13)
    d.line((2, 0, 2, 7), fill=2, width=3)
    d.line((2, 0, 2, 7), fill=14)
    d.point((2, 2), 15)
    rail = scene.piece(rail, 6)
    for x in (45, 47):
        for y in range(53, 59):
            if scene.open((x, y)):
                scene.overlay((x, y), (rail, rail ^ HFLIP, rail, rail ^ HFLIP))

    machine, d = scene.canvas((16, 16))
    d.polygon(((2, 9), (5, 5), (11, 5), (12, 1), (15, 1), (13, 9)), fill=9, outline=2)
    d.rectangle((4, 6, 9, 8), fill=14)
    d.rounded_rectangle((1, 10, 14, 15), radius=2, fill=2, outline=3)
    for x in (3, 7, 11):
        d.point((x, 12), 8)
    d.line((2, 10, 13, 10), fill=10)

    rock, d = scene.canvas((16, 16), 13)
    d.polygon(((0, 1), (6, 0), (10, 2), (15, 1), (15, 7), (10, 9), (4, 7), (0, 9)),
              fill=11)
    d.line((0, 2, 6, 1, 10, 3, 15, 2), fill=10)
    d.line((0, 9, 4, 7, 10, 9, 15, 7), fill=14)
    d.line((3, 15, 5, 11, 11, 11, 13, 9), fill=12)
    machines = ((40, 56), (51, 53))
    for p in ((39, 52), (44, 55), (44, 56), (52, 55), (52, 56), (54, 53), (43, 58), (51, 58)):
        if scene.solid(p):
            scene.paint(p, rock, 3)
    for p in sorted(scene.replace_canopies(machines) - set(machines)):
        scene.paint(p, rock, 3)
    for p in machines:
        scene.paint(p, machine, 9, base=0x2F)


MEADOW_COLORS = (
    (0, 0, 0), (43, 66, 45), (67, 115, 59), (117, 165, 75),
    (110, 53, 45), (172, 69, 34), (215, 104, 49), (244, 154, 66),
    (253, 213, 122), (246, 232, 183), (193, 148, 105), (59, 39, 46),
    (238, 92, 161), (137, 187, 241), (215, 58, 68), (250, 220, 86),
)


def meadow(scene):
    slot = palette(scene.editor, MEADOW_COLORS)
    roof, d = scene.canvas((48, 32))
    d.rectangle((2, 18, 45, 31), fill=9, outline=4)
    d.polygon(((0, 19), (11, 4), (16, 1), (31, 1), (36, 4), (47, 19),
               (43, 22), (4, 22)), fill=5, outline=4)
    d.polygon(((3, 18), (14, 5), (18, 3), (29, 3), (33, 5), (44, 18)), fill=6)
    for inset, y in ((16, 6), (12, 10), (8, 14), (4, 18)):
        d.line((inset, y, 47 - inset, y), fill=7)
    d.line((5, 21, 42, 21), fill=8)
    d.line((4, 31, 43, 31), fill=10)
    for x in (7, 34):
        d.rectangle((x, 24, x+6, 29), fill=11)
        d.line((x+1, 25, x+5, 25), fill=13)
    for y in range(2):
        for x in range(3):
            p = 38+x, 43+y
            scene.paint(p, roof.crop((16*x, 16*y, 16*x+16, 16*y+16)), slot, base=0x22D)
    jamb, d = scene.canvas((16, 16), 9)
    d.rectangle((0, 12, 15, 15), fill=10)
    d.rectangle((1, 0, 3, 11), fill=10)
    d.rectangle((12, 0, 14, 11), fill=10)
    d.rectangle((5, 2, 10, 10), fill=4)
    d.rectangle((6, 3, 9, 7), fill=13)
    scene.paint((38, 45), jamb, slot)
    scene.paint((40, 45), jamb, slot)
    door, d = scene.canvas((16, 16), 9)
    d.rounded_rectangle((1, 0, 14, 15), radius=3, fill=4)
    d.rectangle((3, 3, 12, 15), fill=11)
    d.line((1, 14, 14, 14), fill=10)
    d.line((4, 15, 11, 15), fill=8)
    scene.paint((39, 45), door, slot, under_event=True)

    for ink, x in enumerate((33, 35, 42, 44), start=12):
        bloom, d = scene.canvas()
        for u, v in ((2, 2), (6, 5)):
            d.line((u, v+1, u-1, v+3), fill=2)
            d.line((u-1, v, u+1, v), fill=ink)
            d.line((u, v-1, u, v+1), fill=ink)
            d.point((u, v), 9)
        petals = scene.piece(bloom, slot)
        for p in scene.region(x, 45, x+2, 48, number=0x22D):
            scene.overlay(p, (petals, petals ^ HFLIP, petals ^ HFLIP, petals), base=0x22D)


SUMMIT_COLORS = (
    (0, 0, 0), (58, 53, 57), (91, 73, 72), (121, 92, 82),
    (149, 115, 96), (177, 139, 107), (195, 157, 121), (211, 176, 138),
    (230, 194, 155), (245, 215, 178), (255, 232, 199), (113, 108, 91),
    (145, 141, 101), (168, 164, 119), (196, 180, 138), (235, 206, 166),
)


def column_court(scene):
    slot = palette(scene.editor, SUMMIT_COLORS)
    paving, d = scene.canvas((16, 16), 7)
    d.line((0, 7, 15, 7), fill=6)
    d.line((0, 8, 15, 8), fill=8)
    d.line((12, 0, 12, 6), fill=5)
    d.line((5, 9, 5, 15), fill=6)
    d.point(((2, 3), (14, 11), (8, 13)), 9)
    paving = scene.pieces(paving, slot)
    slab, d = scene.canvas((16, 16), 5)
    d.polygon(((0, 1), (10, 0), (15, 3), (14, 12), (9, 15), (0, 13)), fill=4)
    d.line((0, 2, 10, 1, 15, 4), fill=7)
    d.line((0, 13, 9, 15, 14, 12), fill=3)
    slab = scene.pieces(slab, slot)
    for p in scene.region(25, 30, 37, 51):
        if scene.open(p):
            scene.put(p, paving + EMPTY)
        elif scene.solid(p):
            scene.put(p, slab + EMPTY)

    for broken, p in ((False, (29, 40)), (True, (34, 40)), (True, (27, 43)), (False, (35, 46))):
        if not scene.solid(p):
            continue
        drum, d = scene.canvas((16, 16))
        d.ellipse((0, 9, 15, 15), fill=2)
        top = 6 if broken else 1
        d.rounded_rectangle((2, top, 13, 13), radius=3, fill=8, outline=2)
        for x in (4, 7, 10):
            d.line((x, top+3, x, 11), fill=6)
            d.line((x+1, top+3, x+1, 11), fill=9)
        d.ellipse((2, top, 13, top+4), fill=10, outline=3)
        if broken:
            d.line((3, 7, 6, 6, 8, 8, 10, 6, 12, 7), fill=2)
        d.arc((2, 8, 13, 13), 0, 160, fill=10)
        d.point(((1, 12), (14, 13), (11, 15)), 6)
        scene.overlay(p, scene.pieces(drum, slot))


VOID_COLORS = (
    (0, 0, 0), (16, 20, 45), (23, 30, 64), (35, 47, 94), (55, 55, 108),
    (67, 68, 128), (85, 99, 155), (113, 132, 185), (124, 96, 188),
    (174, 122, 224), (86, 190, 219), (148, 227, 236), (224, 245, 254),
    (46, 34, 82), (72, 49, 117), (214, 172, 253),
)


def distortion(scene):
    slot = palette(scene.editor, VOID_COLORS)
    void, d = scene.canvas(background=1)
    d.point(((1, 3), (6, 6)), 2)
    plain = scene.piece(void, slot)
    d.point((5, 2), 5)
    star = scene.piece(void, slot)
    face, d = scene.canvas((16, 16), 1)
    d.polygon(((0, 0), (15, 0), (15, 5), (10, 8), (7, 7), (4, 12), (0, 9)), fill=13)
    d.line((0, 0, 15, 0), fill=8)
    d.line((0, 1, 15, 1), fill=10)
    d.line((0, 3, 6, 5, 9, 3, 15, 4), fill=14)
    ledge = scene.pieces(face, slot)
    for x, y in scene.region(0, 0, scene.map.width, scene.map.height):
        if scene.solid((x, y)):
            refs = ledge if y and not scene.before[scene.map.index((x, y-1))] & COLLISION else (
                plain, plain ^ HFLIP, plain ^ VFLIP, star if (3*x+y)%9 == 0 else plain,
            )
            scene.put((x, y), refs + EMPTY)
    portal, d = scene.canvas((16, 16))
    d.ellipse((0, 1, 15, 15), fill=13, outline=8)
    d.ellipse((1, 2, 14, 13), fill=3, outline=10)
    d.ellipse((3, 4, 12, 11), fill=1, outline=15)
    d.arc((2, 3, 13, 12), 170, 345, fill=12, width=2)
    d.point(((7, 8), (9, 7), (4, 5), (11, 4)), 11)
    scene.overlay((12, 21), scene.pieces(portal, slot), base=scene.number((11, 21)), under_event=True)


def lantern(scene, slot):
    image, d = scene.canvas()
    d.rectangle((3, 3, 4, 7), fill=2)
    d.rounded_rectangle((1, 0, 7, 5), radius=1, fill=10, outline=5)
    d.line((2, 1, 5, 1), fill=13)
    d.line((3, 3, 6, 3), fill=15)
    return scene.piece(image, slot)


def civic_fronts(scenes):
    hall, hq, office = scenes
    cornice, d = hall.canvas()
    d.polygon(((0, 7), (0, 5), (2, 2), (5, 0), (7, 0), (7, 7)), fill=9)
    d.line((0, 5, 2, 2, 5, 0, 7, 0), fill=14)
    d.line((1, 7, 7, 7), fill=2)
    curved = hall.piece(cornice, 6)
    band, d = hall.canvas(background=9)
    d.line((0, 0, 7, 0), fill=14)
    d.line((0, 6, 7, 6), fill=11)
    d.line((0, 7, 7, 7), fill=2)
    straight = hall.piece(band, 6)
    glass, d = hall.canvas(background=9)
    d.rectangle((0, 1, 7, 7), fill=2)
    d.rectangle((1, 2, 6, 6), fill=5)
    d.line((1, 2, 5, 2), fill=11)
    d.line((2, 3, 5, 6), fill=6)
    window = hall.piece(glass, 6)
    lamp = lantern(hall, 6)
    plaza, d = hall.canvas()
    d.line((0, 7, 7, 7), fill=10)
    d.line((0, 0, 7, 0), fill=14)
    d.line((4, 1, 4, 6), fill=13)
    setts = hall.piece(plaza, 6)

    for x in range(29, 34):
        left = curved if x == 29 else straight
        right = curved ^ HFLIP if x == 33 else straight
        hall.overlay((x, 15), (left, right, straight, straight), base=0x14)
        hall.put((x, 17), (window, window ^ HFLIP, straight, straight) + EMPTY)
    for x in (29, 33):
        hall.overlay((x, 19), (0, 0, lamp, lamp ^ HFLIP), base=0x224)
    for p in hall.region(29, 20, 34, 24):
        if hall.open(p):
            hall.overlay(p, (setts, setts, setts ^ HFLIP, setts ^ HFLIP))

    hq_band, hq_glass = recolor(straight, 9), recolor(window, 9)
    for x in range(43, 48):
        hq.put((x, 10), (hq_band, hq_band, hq_glass, hq_glass ^ HFLIP) + EMPTY)
        hq.put((x, 11), (hq_glass, hq_glass ^ HFLIP, hq_band, hq_band) + EMPTY)
    for x in (42, 45, 48):
        # Put the lit header immediately above each opening.
        hq.overlay((x, 12), (0, 0, lamp, lamp ^ HFLIP), base=0x224)
    for p in hq.region(42, 14, 49, 16):
        if hq.open(p):
            hq.overlay(p, (0, 0, setts, setts))

    screen, fascia = recolor(window, 1), recolor(straight, 1)
    for x in range(11, 20):
        office.put((x, 13), (fascia, fascia, screen, screen ^ HFLIP) + EMPTY)
    for x in (13, 17):
        office.put((x, 14), (screen, screen ^ HFLIP, lamp, lamp ^ HFLIP) + EMPTY)
    for p in office.region(11, 16, 20, 19):
        if office.open(p) and (p[0] in (13, 17) or p[1] == 17):
            office.overlay(p, (setts ^ VFLIP, setts, setts, setts ^ VFLIP))


CORONET_COLORS = (
    (0, 0, 0), (31, 33, 59), (46, 47, 86), (55, 60, 106), (66, 75, 120),
    (79, 91, 135), (101, 105, 154), (127, 131, 175), (151, 158, 191),
    (168, 181, 207), (202, 203, 222), (40, 42, 74), (89, 84, 125),
    (109, 110, 150), (146, 141, 174), (189, 184, 209),
)


def coronet(scene):
    slot = palette(scene.editor, CORONET_COLORS)
    wall, d = scene.canvas((16, 16), 3)
    d.polygon(((0, 4), (5, 3), (10, 5), (15, 4), (15, 10), (11, 12), (6, 10), (0, 11)),
              fill=4)
    d.line((0, 3, 5, 2, 10, 4, 15, 3), fill=5)
    d.line((0, 11, 6, 10, 11, 12, 15, 10), fill=2)
    d.line((7, 10, 8, 7, 11, 6), fill=2)
    stone = scene.pieces(wall, slot)
    d.polygon(((0, 9), (4, 10), (10, 8), (15, 9), (15, 15), (0, 15)), fill=1)
    d.line((0, 8, 4, 9, 10, 7, 15, 8), fill=6)
    d.line((0, 12, 6, 13, 10, 11, 15, 11), fill=2)
    recess = scene.pieces(wall, slot)
    floor, d = scene.canvas((16, 16), 2)
    d.rectangle((0, 0, 15, 15), fill=3)
    for x, y in ((2, 3), (9, 2), (13, 6), (5, 9), (11, 12), (3, 14)):
        d.line((x, y, x + 2, y), fill=4)
    for x, y in ((1, 6), (8, 7), (12, 10), (4, 12), (14, 2)):
        d.point((x, y), 2)
    d.line((0, 8, 5, 7, 11, 9, 15, 8), fill=2)
    cavern_floor = scene.pieces(floor, slot)
    for p in scene.region(0, 0, scene.map.width, scene.map.height):
        number = scene.number(p)
        if scene.solid(p) and scene.map.attribute(number) & 0xFF == 0:
            refs = stone if number == 0x200 else recess
            scene.put(p, refs + EMPTY)
        elif number == 0x203 and not scene.before[scene.map.index(p)] & COLLISION:
            scene.put(p, cavern_floor + EMPTY, under_event=True)


def mud_footprint(platinum):
    for chunk, path in enumerate(MUD_LAND_PATHS):
        for index, word in enumerate(read_land((platinum / path).read_bytes())):
            if word & 255 in (0xA4, 0xA5):
                yield (32 * chunk + index % 32, index // 32), word & 255


def bog(scene, platinum):
    mire, d = scene.canvas(background=2)
    d.line((1, 6, 3, 5, 5, 5), fill=4)
    d.point((6, 2), 1)
    deep = scene.piece(mire, 11)
    d.line((0, 7, 2, 7, 4, 6, 5, 6), fill=1)
    d.point((4, 5), 3)
    shallow = scene.piece(mire, 11)
    top_edge, d = scene.canvas(background=2)
    d.rectangle((0, 0, 7, 1), fill=1)
    d.line((0, 2, 2, 2, 4, 3, 6, 2, 7, 2), fill=1)
    d.line((1, 3, 3, 3, 5, 4, 7, 3), fill=4)
    d.point((2, 6), 3)
    bank_h = scene.piece(top_edge, 11)
    left_edge, d = scene.canvas(background=2)
    d.rectangle((0, 0, 1, 7), fill=1)
    d.line((2, 0, 2, 2, 3, 4, 2, 6, 2, 7), fill=1)
    d.line((3, 1, 3, 3, 4, 5, 3, 7), fill=4)
    d.point((6, 2), 3)
    bank_v = scene.piece(left_edge, 11)
    corner, d = scene.canvas(background=2)
    d.rectangle((0, 0, 7, 1), fill=1)
    d.rectangle((0, 0, 1, 7), fill=1)
    d.polygon(((2, 2), (5, 2), (2, 5)), fill=1)
    d.line((2, 6, 3, 4, 4, 3, 6, 2), fill=4)
    bank_c = scene.piece(corner, 11)
    reed, d = scene.canvas(background=3)
    d.line((0, 4, 2, 6, 4, 4, 6, 6, 7, 5), fill=2)
    d.line((1, 5, 2, 1), fill=1)
    d.line((5, 5, 4, 2), fill=1)
    d.line((0, 7, 7, 7), fill=4)
    reeds = scene.piece(reed, 2)
    cells = dict(mud_footprint(platinum))
    if Counter(cells.values()) != {0xA4: 236, 0xA5: 137}:
        raise ValueError("Route 212 South's checked mud footprint changed")
    for p, depth in cells.items():
        attr = scene.map.attribute(scene.number(p)) & 255
        if scene.solid(p):
            scene.put(p, (reeds, reeds ^ HFLIP, bank_h ^ VFLIP, bank_h ^ HFLIP ^ VFLIP) + EMPTY)
        elif (depth == 0xA5 and attr == 0x06) or (depth == 0xA4 and attr == 0x25):
            base = deep if depth == 0xA5 else shallow
            x, y = p
            n = (x, y - 1) not in cells
            e = (x + 1, y) not in cells
            s = (x, y + 1) not in cells
            w = (x - 1, y) not in cells
            if not (n or e or s or w) and depth == 0xA5:
                scene.put(p, (deep ^ VFLIP, deep, deep ^ HFLIP, deep) + EMPTY, under_event=True)
            else:
                tl = bank_c if (n and w) else (bank_h if n else (bank_v if w else base))
                tr = (bank_c if (n and e) else (bank_h if n else (bank_v if e else base))) ^ HFLIP
                bl = (bank_c if (s and w) else (bank_h if s else (bank_v if w else base))) ^ VFLIP
                br = (bank_c if (s and e) else (bank_h if s else (bank_v if e else base))) ^ HFLIP ^ VFLIP
                scene.put(p, (tl, tr, bl, br) + EMPTY, under_event=True)
        else:
            raise ValueError(f"Route 212 South mud behavior changed at {p}")


def rotor_frames(scene):
    """Eight evenly spaced silhouettes over a 120-degree rotor cycle."""
    for frame in range(8):
        image, d = scene.canvas((16, 16))
        for blade in range(3):
            angle = 2*pi*(frame/24 + blade/3) - pi/2
            direction = cos(angle), sin(angle)
            normal = -direction[1], direction[0]
            points = tuple((round(7.5+r*direction[0]+w*normal[0]),
                            round(7.5+r*direction[1]+w*normal[1]))
                           for r, w in ((1, -1), (6, -1), (7.5, 0), (6.5, 1), (2, 2)))
            d.polygon(points, fill=14, outline=2)
            d.line((points[0], points[1], points[2]), fill=15)
        d.ellipse((6, 6, 9, 9), fill=9, outline=2)
        d.point((7, 7), 15)
        yield tuple(image.crop((x, y, x+8, y+8)).tobytes() for x, y in QUADRANTS)


def windworks(tree, scene, fixtures, maps):
    frames = tuple(rotor_frames(scene))
    slots = tuple(scene.editor.overflow.reserve(tile) for tile in frames[0])
    if slots != tuple(range(slots[0], slots[0]+4)):
        raise ValueError("Windworks requires four contiguous shared primary animation slots")
    refs = tuple(recolor(slot, 6) for slot in slots)
    # The mast tiles are shared between the nine fixtures. The 16x16 rotor
    # crosses the central seam of the two-cell-wide mast, eight pixels down.
    first_x, first_y = fixtures[0]["origin"]
    mast = [scene.refs(scene.number((first_x + dx, first_y + 2)))[:2] * 2 for dx in (0, 1)]
    replacements = {}
    points = set()
    for fixture in fixtures:
        x, y = fixture["origin"]

        def ground(p):
            grass = 0x18 if scene.map.attribute(scene.number(p)) & 255 == 2 else 0x14
            return scene.refs(grass)[:4]

        for p, cell in (
            ((x, y), ground((x, y)) + (0, 0, 0, refs[0])),
            ((x+1, y), ground((x+1, y)) + (0, 0, refs[1], 0)),
            ((x, y+1), mast[0] + (0, refs[2], 0, 0)),
            ((x+1, y+1), mast[1] + (refs[3], 0, 0, 0)),
        ):
            number = scene.number(p)
            if number < TILES_PER_BANK or replacements.setdefault(number, cell) != cell:
                raise ValueError(f"Windworks rotor uses an unexpected metatile at {p}")
            points.add(p)
    if len(fixtures) != 9 or len(points) != 36:
        raise ValueError("Windworks requires nine complete rotor footprints")
    bank = scene.editor.bank
    for m in maps.values():
        if m.art.bank is bank and any(word & MASK in replacements and (
                m is not scene.map or divmod(i, m.width)[::-1] not in points)
                for i, word in enumerate((*m.blocks, *m.border))):
            raise ValueError(f"Windworks rotor replacement would affect {m.header}")
    for number, cell in replacements.items():
        i = number - TILES_PER_BANK
        old = bank.cells[i], bank.attributes[i]
        if scene.editor.cells.get(old) == number:
            del scene.editor.cells[old]
        bank.cells[i] = cell
        scene.editor.cells.setdefault((cell, bank.attributes[i]), number)
    bank.dirty = True
    scene.changed.update(points)

    # The engine consumes packed 4bpp native tile rows over its existing DMA queue.
    lines = ["/* Generated by sinnoh_fidelity_m5.py during M5 staging. */",
             f"#define HORIZON_M5_WINDWORKS_FIRST_TILE {slots[0]}",
             "static const u16 sWindworksRotorFrames[][64] = {"]
    for frame in frames:
        lines.append("    {")
        for tile in frame:
            packed = [sum(tile[i + j] << (4*j) for j in range(4)) for i in range(0, 64, 4)]
            lines.append("        " + ", ".join(f"0x{value:04x}" for value in packed) + ",")
        lines.append("    },")
    lines.append("};")
    (tree / "include/horizon_gba_m5_windworks.h").write_text("\n".join(lines) + "\n")
    return slots


def league_front(scene):
    cap, d = scene.canvas(background=4)
    d.rectangle((0, 0, 7, 1), fill=7)
    d.line((0, 2, 7, 2), fill=2)
    d.line((0, 5, 7, 5), fill=11)
    d.line((0, 7, 7, 7), fill=2)
    cap = scene.piece(cap, 6)
    arch, d = scene.canvas(background=11)
    d.polygon(((2, 7), (2, 5), (4, 2), (7, 1), (7, 7)), fill=2, outline=14)
    d.line((4, 7, 4, 5, 7, 3), fill=1)
    arch = scene.piece(arch, 6)
    shaft, d = scene.canvas(background=11)
    d.rectangle((1, 0, 5, 7), fill=2)
    d.line((1, 0, 1, 7), fill=14)
    d.line((3, 0, 3, 7), fill=5)
    d.line((6, 0, 6, 7), fill=4)
    shaft = scene.piece(shaft, 6)
    recess, d = scene.canvas(background=2)
    d.line((0, 1, 7, 1), fill=4)
    d.line((0, 6, 7, 6), fill=1)
    recess = scene.piece(recess, 6)
    step, d = scene.canvas(background=11)
    d.line((0, 0, 7, 0), fill=14)
    d.line((0, 4, 7, 4), fill=14)
    d.line((0, 7, 7, 7), fill=4)
    step = scene.piece(step, 6)
    # The wings occupy full existing tree footprints in the blocked facade
    # row. Both complete canopies are replaced by stonework as units.
    body = scene.replace_canopies(rectangle(12, 11, 20, 15))
    for x, y in sorted(body):
        if y <= 11:
            refs = cap, cap, cap, cap
        elif y in (12, 13) and x in (14, 15, 16, 17):
            refs = shaft, recess, recess, shaft ^ HFLIP
        elif y == 12:
            refs = arch, arch ^ HFLIP, shaft, shaft ^ HFLIP
        elif y == 13:
            refs = shaft, shaft ^ HFLIP, shaft, shaft ^ HFLIP
        else:
            refs = step, step, step, step
        scene.put((x, y), refs + EMPTY)
    for x in (14, 16, 17):
        scene.put((x, 15), (shaft, shaft ^ HFLIP, step, step) + EMPTY)


def town_grounds(scenes):
    celestic, solaceon, pastoria = scenes
    stone, d = celestic.canvas(background=11)
    d.line((0, 0, 7, 0), fill=14)
    d.line((0, 7, 7, 7), fill=4)
    d.line((4, 2, 2, 4, 4, 5, 6, 3, 4, 2), fill=2)
    d.point((4, 3), 15)
    carving = celestic.piece(stone, 6)
    for p in ((14, 8), (16, 8), (13, 9), (17, 9)):
        celestic.put(p, (carving, carving ^ HFLIP, carving, carving ^ HFLIP) + EMPTY)
    for p in celestic.region(9, 10, 22, 18, number=0x2F):
        x, y = p
        if celestic.open(p) and (y in (10, 12) or abs(x-15) >= 3):
            celestic.ground(p, 0x14)

    lane, d = solaceon.canvas(background=13)
    d.point(((0, 2), (3, 5), (7, 1)), 10)
    d.line((0, 7, 3, 7), fill=10)
    dirt = solaceon.piece(lane, 6)
    fence, d = solaceon.canvas()
    d.rectangle((0, 2, 7, 4), fill=3)
    d.line((0, 2, 7, 2), fill=13)
    d.rectangle((1, 0, 2, 7), fill=7)
    d.line((1, 0, 2, 0), fill=13)
    rail = solaceon.piece(fence, 6)
    for p in solaceon.region(16, 17, 29, 22, number=0x2F):
        x, y = p
        if solaceon.open(p):
            if y in (18, 19) or y == 17 and x in (22, 27):
                solaceon.put(p, (dirt, dirt, dirt ^ HFLIP, dirt) + EMPTY)
            else:
                solaceon.ground(p, 0x14)
                if (y == 17 and x < 20) or (y == 20 and x in (21, 22, 23, 24, 25)):
                    solaceon.overlay(p, (0, 0, rail, rail), base=0x14)

    crest, d = pastoria.canvas()
    d.polygon(((0, 7), (2, 3), (4, 1), (7, 0), (7, 7)), fill=5, outline=2)
    d.line((1, 7, 3, 4, 5, 2, 7, 2), fill=14)
    dome = pastoria.piece(crest, 11)
    for x in range(32, 37):
        a = dome if x == 32 else carving
        b = dome ^ HFLIP if x == 36 else carving ^ HFLIP
        pastoria.overlay((x, 5), (a, b, carving, carving ^ HFLIP), base=0x14)

    flower, d = pastoria.canvas()
    d.line((1, 7, 4, 3, 6, 6), fill=3)
    d.point(((2, 3), (3, 2), (4, 3), (3, 4), (6, 4)), 10)
    d.point((3, 3), 15)
    blooms = pastoria.piece(flower, 2)
    for p in ((32, 10), (33, 10), (36, 10), (37, 10), (7, 53), (8, 54), (8, 55)):
        if pastoria.open(p):
            pastoria.overlay(p, (0, blooms, blooms ^ HFLIP, 0), base=0x14)


def gyms(scenes):
    for index, scene in enumerate(scenes):
        plinth, d = scene.canvas((16, 16))
        d.ellipse((1, 9, 14, 15), fill=7)
        d.rounded_rectangle((3, 3, 12, 12), radius=2, fill=5, outline=7)
        d.rounded_rectangle((3, 2, 12, 7), radius=2, fill=3, outline=6)
        d.line((5, 3, 10, 3), fill=2)
        d.line((4, 9, 11, 9), fill=4)
        piece = scene.pieces(plinth, 1)
        for x in (9, 15):
            scene.overlay((x, 21), piece)
        trim, d = scene.canvas()
        if index == 3:  # Timber ring and a cream rope woven between posts.
            d.rectangle((0, 2, 7, 7), fill=13)
            d.line((0, 1, 7, 1), fill=11)
            d.line((0, 4, 7, 4), fill=7)
            d.line((1, 0, 1, 7), fill=14, width=2)
        elif index == 4:  # Water pressure channel and a cyan lip.
            d.rectangle((0, 2, 7, 7), fill=8)
            d.line((0, 3, 7, 3), fill=9)
            d.line((0, 5, 7, 5), fill=10)
        elif index == 7:
            d.line((1, 1, 6, 4, 1, 7), fill=7, width=3)
            d.line((1, 1, 6, 4, 1, 7), fill=11, width=2)
        else:
            accent = (14, 15, 3, 0, 0, 6, 9)[index]
            d.polygon(((0, 6), (0, 2), (3, 1), (7, 4), (7, 7)), fill=7)
            d.line((0, 2, 3, 1, 7, 4), fill=accent)
        rail = scene.piece(trim, 1)
        for x in (9, 10, 14, 15):
            scene.overlay((x, 20), (rail, rail ^ HFLIP, 0, 0))


HQ_COLORS = (
    (0, 0, 0), (44, 44, 68), (70, 55, 60), (106, 79, 70), (139, 103, 77),
    (170, 127, 89), (197, 154, 111), (222, 181, 133), (245, 204, 148),
    (250, 223, 185), (88, 124, 149), (75, 186, 218), (134, 223, 230),
    (225, 251, 242), (249, 119, 68), (247, 214, 88),
)


def hq_lobby(scene):
    slot = palette(scene.editor, HQ_COLORS)
    floor, d = scene.canvas(background=6)
    d.rectangle((1, 1, 7, 7), fill=7)
    d.line((0, 0, 7, 0), fill=4)
    d.line((1, 1, 7, 1), fill=9)
    d.line((0, 0, 0, 7), fill=5)
    d.point((2, 4), 8)
    panel = scene.piece(floor, slot)
    for p in scene.region(19, 14, 26, 16):
        if scene.open(p):
            scene.put(p, (panel, panel ^ HFLIP, panel ^ VFLIP, panel ^ HFLIP ^ VFLIP) + EMPTY)
    reader, d = scene.canvas((16, 16))
    d.rounded_rectangle((2, 2, 13, 13), radius=2, fill=2, outline=10)
    d.rectangle((4, 4, 11, 7), fill=11)
    d.line((5, 4, 10, 4), fill=13)
    d.line((5, 10, 10, 10), fill=15)
    d.point((11, 11), 14)
    scene.overlay((18, 14), scene.pieces(reader, slot))


def snow(scenes):
    temple, route = scenes
    colors = list(temple.editor.bank.palettes[6])
    for i, (r, g, b) in enumerate(colors[1:], 1):
        if r >= 140 and b >= 150 and abs(r-g) < 38:
            colors[i] = min(r+28, 255), min(g+26, 255), min(b+22, 255)
    colors[11] = (192, 210, 224)
    colors[14] = (214, 230, 241)
    colors[15] = (251, 254, 255)
    slot = palette(temple.editor, colors)
    bank = temple.editor.bank
    # Keep all four original snow-tree metatiles and their layering. Relight
    # the complete canopy by selecting the brighter palette in each quadrant.
    for number in SNOW_FOREST:
        i = number - TILES_PER_BANK
        bank.cells[i] = tuple(recolor(ref, slot) for ref in bank.cells[i])
    bank.dirty = True

    drift, d = route.canvas(background=14)
    d.line((0, 5, 2, 4, 5, 3, 7, 3), fill=14)
    d.line((2, 5, 5, 4, 7, 4), fill=15)
    d.point((6, 6), 15)
    white = route.piece(drift, slot)
    for scene in scenes:
        for x, y in scene.region(1, 1, scene.map.width-1, scene.map.height-1):
            p = x, y
            if (7*x + 11*y) % 17 < 3 and scene.number(p) == 0x43 and scene.open(p, (6,)):
                scene.put(p, (white, white ^ HFLIP, white ^ VFLIP, white) + EMPTY)
    chisel, d = temple.canvas()
    d.rectangle((3, 0, 7, 7), fill=5)
    d.line((3, 0, 3, 7), fill=14)
    d.line((5, 0, 5, 7), fill=4)
    d.line((7, 0, 7, 7), fill=11)
    pilaster = temple.piece(chisel, slot)
    for x in (13, 16):
        temple.overlay((x, 3), (0, pilaster, 0, pilaster))
    roof, d = route.canvas()
    d.polygon(((0, 1), (7, 0), (7, 4), (4, 4), (3, 6), (0, 5)), fill=15)
    d.line((0, 5, 3, 6, 4, 4, 7, 4), fill=14)
    cornice = route.piece(roof, slot)
    for x in range(4, 8):
        p = x, 53
        if route.solid(p):
            route.overlay(p, (cornice, cornice ^ HFLIP, 0, 0))


def thresholds(scenes, dirt_lane):
    canalave, lake, lakefront = scenes
    plank, d = canalave.canvas(background=13)
    d.line((0, 0, 7, 0), fill=7)
    d.line((0, 1, 7, 1), fill=10)
    d.line((2, 5, 6, 5), fill=10)
    board = canalave.piece(plank, 6)
    guide, d = canalave.canvas(background=13)
    d.line((0, 0, 7, 0), fill=7)
    d.line((2, 2, 5, 2, 3, 5, 2, 2), fill=14)
    d.point((3, 3), 3)
    arrow = canalave.piece(guide, 6)
    for p in ((11, 46), (11, 47)):
        canalave.put(p, (board, board ^ HFLIP, arrow, arrow ^ HFLIP) + EMPTY, under_event=p in canalave.map.warps)
    path, d = lake.canvas(background=13)
    d.line((0, 0, 2, 1, 1, 4, 3, 5, 2, 7, 0, 7, 0, 0), fill=2, width=2)
    d.point(((5, 2), (6, 6)), 10)
    margin = lake.piece(path, 6)
    sand = lake.refs(dirt_lane)[0]
    for scene, x, y in ((lake, 46, 54), (lakefront, 48, 43)):
        for dy in (-1, 0, 1):
            for dx in (0, 1):
                p = x+dx, y+dy
                if p in scene.map.warps:
                    outer = margin ^ (HFLIP if dx else 0)
                    upper = (sand, outer) if dx else (outer, sand)
                    lower = (sand, outer ^ VFLIP) if dx else (outer ^ VFLIP, sand)
                    scene.put(p, upper + lower + EMPTY, under_event=True)
                elif scene.open(p):
                    scene.ground(p, dirt_lane)


def coastal_walks(scenes):
    canalave, solar = scenes
    bracing, d = canalave.canvas()
    d.line((0, 6, 7, 0), fill=1, width=3)
    d.line((0, 5, 7, 0), fill=11, width=2)
    d.line((0, 7, 7, 7), fill=3)
    d.point((1, 5), 14)
    truss = canalave.piece(bracing, 6)
    for x, y, facing in ((12, 19, 0), (12, 22, 0), (17, 19, HFLIP), (17, 22, HFLIP)):
        canalave.overlay((x, y), (truss ^ facing, truss ^ facing ^ HFLIP, 0, 0), base=0x314)
    panel, d = solar.canvas(background=8)
    d.rectangle((0, 1, 7, 6), fill=7, outline=8)
    d.line((0, 2, 7, 2), fill=4)
    d.line((3, 3, 3, 5), fill=10)
    d.line((0, 7, 7, 7), fill=6)
    blue = solar.piece(panel, 1)
    for p in solar.region(0, 0, solar.map.width, solar.map.height):
        if (not solar.solid(p) and p not in solar.map.warps
                and solar.map.attribute(solar.number(p)) & 0xFF in (0x70, 0x78)):
            solar.put(p, (blue, blue, blue, blue) + EMPTY, under_event=True)
    for x in range(26, 37):
        p = x, 28
        if solar.solid(p):
            solar.put(p, solar.refs(0x315)[:2] + (blue, blue) + EMPTY)


def beginnings(scenes, dirt_lane, maps):
    twinleaf, sandgem = scenes
    # These two roof courses are unique to Twinleaf's two houses. Select the
    # same teal ramp through the top, main slope and eave.
    bank = twinleaf.editor.bank
    for x, y, start, end in ((21, 17, 2, 4), (21, 19, 0, 2), (23, 17, 2, 4),
                              (23, 18, 0, 4), (23, 19, 0, 2)):
        number = twinleaf.number((x, y))
        if any(m is not twinleaf.map and m.art.bank is bank and any(
                word & MASK == number for word in (*m.blocks, *m.border)) for m in maps.values()):
            raise ValueError(f"Twinleaf roof metatile {number:#x} is shared with another map")
        refs = twinleaf.refs(number)
        bank.cells[number-TILES_PER_BANK] = refs[:start] + tuple(
            recolor(ref, 10) for ref in refs[start:end]) + refs[end:]
        twinleaf.changed.update(p for p in twinleaf.region(
            0, 0, twinleaf.map.width, twinleaf.map.height, number=number))
    for x in (20, 21, 22):
        p = x, 18
        twinleaf.put(p, tuple(recolor(ref, 10) for ref in twinleaf.refs(twinleaf.number(p))))
    for x in (7, 8, 9):
        p = x, 6
        refs = sandgem.refs(sandgem.number(p))
        sandgem.put(p, tuple(recolor(ref, 10) for ref in refs[:4]) + refs[4:])
    # The small amber lantern also reads as red enamel in the house palette.
    deck = twinleaf.refs(0x314)[0]
    twinleaf.overlay((18, 22), (0, lantern(twinleaf, 7), 0, 0))
    for p in ((20, 22), (20, 23), (20, 24)):
        if twinleaf.open(p):
            twinleaf.ground(p, dirt_lane)
    p = 10, 9
    refs = sandgem.refs(sandgem.number(p))
    sandgem.put(p, refs[:2] + (deck, deck) + EMPTY)


# Each ceiling is shared tiles, local tiles, secondary metatiles, and BG
# palettes per bank. Map membership also defines the scope of each edit.
FINDINGS = (
    ("SF-01", ("OREBURGH_CITY",), (10, 0, 3, 0)),
    ("SF-02", ("FLOAROMA_MEADOW",), (0, 22, 12, 1)),
    ("SF-03", ("SPEAR_PILLAR",), (0, 22, 12, 1)),
    ("SF-04", ("DISTORTION_WORLD_1F",), (0, 24, 12, 1)),
    ("SF-05", ("HEARTHOME_CITY", "VEILSTONE_CITY", "JUBILIFE_CITY"), (12, 0, 13, 0)),
    ("SF-06", ("MT_CORONET_2F",), (0, 18, 12, 1)),
    ("SF-07", ("ROUTE_212_SOUTH",), (6, 0, 14, 0)),
    ("SF-08", ("VALLEY_WINDWORKS_OUTSIDE",), (4, 0, 0, 0)),
    ("SF-09", ("POKEMON_LEAGUE",), (7, 0, 7, 0)),
    ("SF-10", ("CELESTIC_TOWN", "SOLACEON_TOWN", "PASTORIA_CITY"), (5, 0, 9, 0)),
    ("SF-11", GYMS, (0, 8, 4, 0)),
    ("SF-12", ("GALACTIC_HQ_1F",), (0, 12, 8, 1)),
    ("SF-13", ("SNOWPOINT_CITY", "ROUTE_217"), (0, 16, 8, 1)),
    ("SF-14", ("CANALAVE_CITY", "LAKE_VERITY", "VERITY_LAKEFRONT"), (3, 0, 5, 0)),
    ("SF-15", ("CANALAVE_CITY", "SUNYSHORE_CITY"), (2, 0, 5, 0)),
    ("SF-16", ("TWINLEAF_TOWN", "SANDGEM_TOWN"), (0, 0, 4, 0)),
)


def budget(editor):
    return sum(tile != BLANK_TILE for tile in editor.bank.tiles), len(editor.bank.cells), sum(
        6 <= slot < 13 and colors != BLANK_PALETTE for slot, colors in editor.bank.palettes.items())


def wrote_tiles(overflow):
    primary = overflow.banks[0]
    return sum(tile != BLANK_TILE for tile in primary.tiles)


def convert(tree, maps, art, platinum, landmarks):
    wind_fixtures = next(item["fixtures"] for item in landmarks.values()
                         if item["map"] == "VALLEY_WINDWORKS_OUTSIDE")
    overflow = maps["OREBURGH_CITY"].art.overflow
    original_shared = wrote_tiles(overflow)
    mainland = maps["OREBURGH_CITY"].art.bank
    original_mainland = len(mainland.cells)
    report = {}
    actions = (
        lambda scenes: mine(scenes[0]), lambda scenes: meadow(scenes[0]),
        lambda scenes: column_court(scenes[0]), lambda scenes: distortion(scenes[0]), civic_fronts,
        lambda scenes: coronet(scenes[0]), lambda scenes: bog(scenes[0], platinum),
        lambda scenes: windworks(tree, scenes[0], wind_fixtures, maps),
        lambda scenes: league_front(scenes[0]), town_grounds, gyms,
        lambda scenes: hq_lobby(scenes[0]), snow,
        lambda scenes: thresholds(scenes, maps["SOLACEON_TOWN"].block((22, 18)) & MASK), coastal_walks,
        lambda scenes: beginnings(scenes, maps["SOLACEON_TOWN"].block((22, 18)) & MASK, maps),
    )
    for (finding, names, limits), decorate in zip(FINDINGS, actions, strict=True):
        scenes = [Scene(maps[name], art) for name in names]
        editors = {scene.editor for scene in scenes}
        start = {editor: budget(editor) for editor in editors}
        before = wrote_tiles(overflow)
        result = decorate(scenes)
        shared = wrote_tiles(overflow) - before
        banks = {editor.bank.source.parent.name: (shared, *(end - old for end, old in zip(
            budget(editor), start[editor], strict=True))) for editor in editors}
        if any(used > limit for counts in banks.values() for used, limit in zip(counts, limits, strict=True)):
            raise ValueError(f"{finding}: exceeded Sinnoh fidelity allocation {limits}: {banks}")
        if any(not scene.changed for scene in scenes):
            raise ValueError(f"{finding}: missing Sinnoh fidelity placements")
        report[finding] = dict(maps={scene.map.header: sorted(scene.changed) for scene in scenes}, banks=banks)
        if finding == "SF-08":
            report[finding]["rotor_tiles"] = result
    shared = wrote_tiles(overflow) - original_shared
    metatiles = len(mainland.cells) - original_mainland
    if shared > 49 or metatiles > 60:
        raise ValueError(f"Sinnoh fidelity exceeded shared allocation: {shared} tiles, {metatiles} metatiles")
    return dict(findings=report, shared_primary_tiles=shared, mainland_metatiles=metatiles)
