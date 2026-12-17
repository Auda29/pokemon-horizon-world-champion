"""Original 16-bit pixel scenery for the existing M5 Johto layouts."""

from functools import cache
from itertools import product

from .johto import MB_COUNTER
from .m3 import object_event

SUPPLEMENTAL = ("MtSilverSummit", "Route28_Link")
COLLISION = 0xC00

INK = "#263447"
SHADOW = "#39495c"
STONE = "#758496"
STONE_LIGHT = "#a9b5b4"
CREAM = "#f4e3b2"
GLINT = "#eff8ec"
GLASS = "#68aeb8"
GLASS_DARK = "#3e7887"
WOOD = "#a76c47"
WOOD_DARK = "#674a3a"
WOOD_LIGHT = "#d4a36a"
MOSS = "#659363"
GREEN = "#9bbd73"
GOLD = "#e9c366"
RED = "#b9584b"

PALETTES = {
    "timber": (INK, SHADOW, WOOD_DARK, WOOD, WOOD_LIGHT, CREAM, GOLD, RED, "#844549",
               "#5b473c", "#e7bb83", "#423835", "#a47859", STONE, GLINT),
    "coast": (INK, SHADOW, STONE, STONE_LIGHT, GLINT, GLASS, GLASS_DARK, "#526da9",
              "#84c4d2", "#2f496e", "#6a92c3", CREAM, WOOD_DARK, WOOD, MOSS),
    "land": (INK, WOOD_DARK, WOOD, WOOD_LIGHT, CREAM, GOLD, GREEN, MOSS, "#416c4d",
             "#a4c994", RED, SHADOW, STONE, STONE_LIGHT, GLINT),
    "station": (INK, SHADOW, STONE, STONE_LIGHT, GLINT, GLASS, GLASS_DARK, CREAM,
                GOLD, WOOD_DARK, WOOD, WOOD_LIGHT, "#bec9ce", "#6c8088", RED),
    "snow": (INK, SHADOW, "#60788f", "#89a2b3", "#a8c0ce", "#c5dbe2", "#e0edf0",
             "#f6f9ee", "#d4e4e6", "#9eb5bf", "#b4cbd2", "#547389", "#668989", STONE_LIGHT, GLASS),
    "woodland": ("#88c98e", "#b9d9af", "#56b86d", "#334629", "#3e6330", "#66883d",
                 "#91ab51", "#536f39", "#4a7948", "#695342", "#a58661", WOOD_DARK, CREAM, STONE, INK),
    "lava": (INK, SHADOW, "#554650", "#79514e", "#783833", "#a94136", "#cd4b32",
             "#e56135", "#f18235", "#ffae42", "#ffc956", "#ffe394", "#f8f6cd", WOOD_DARK, STONE),
}

THEMES = {
    "EcruteakCity": ("timber", "station"),
    "Route32": ("timber", "land"), "Route36": ("land",), "Route41": ("coast", "land"),
    "Route39": ("land", "timber"), "Route27": ("coast",), "IlexForest": ("land", "timber"),
    "GoldenrodCity": ("station",), "Route34": ("land", "station"),
    "OlivineCity": ("coast", "station"), "BlackthornCity": ("land", "coast"),
    "EcruteakCity_DanceTheater": ("timber",), "GoldenrodCity_MagnetTrainStation": ("station",),
    "GoldenrodCity_Mart": ("station",), "Route34_DayCare": ("station", "land"),
    "SproutTower_1F": ("timber",), "SproutTower_2F": ("timber",), "SproutTower_3F": ("timber",),
    "VioletCity_Gym": ("station", "timber"), "AzaleaTown_GymArena": ("land", "timber"),
    "BlackthornCity_Gym": ("lava",), "BurnedTower_1F": ("timber",),
    "RadioTower_ObservationDeck": ("coast", "station"), "OlivineLighthouse_6F": ("coast",),
    "MtSilverSummit": ("snow",), "Route28_Link": ("woodland", "coast"),
    "NationalPark": ("coast",), "TohjoFalls": ("coast",), "DragonsDen_1F": ("coast", "timber"),
    "NewBarkTown_ElmsLab": ("station",), "IndigoPlateau_PokemonCenter_1F": ("station",),
    "OlivineLighthouse_Exterior": ("coast", "station"),
}


def add_palettes(maps, themes=THEMES, palettes=PALETTES):
    """Fill unused palette slots without changing the existing cells' colors."""
    installed = set()
    for name, names in themes.items():
        m = maps[name]
        bank = m.secondary
        for theme in names:
            if (bank, theme) in installed:
                continue
            used = {ref >> 12 for other in maps.values() if other.secondary is bank
                    for source in (other.primary, bank) for cell in source.cells for ref in cell}
            slot = next((i for i, palette in sorted(bank.palettes.items())
                         if i not in used and len(set(palette)) == 1), None)
            if slot is None:
                continue
            # Hold the slot while other themes for the same bank are installed.
            colors = ((0, 0, 0), *[tuple(bytes.fromhex(color[1:])) for color in palettes[theme]])
            bank.palettes[slot] = colors
            path = bank.source.parent / "palettes" / f"{slot:02d}.pal"
            lines = ["JASC-PAL", "0100", "16", *[" ".join(map(str, rgb)) for rgb in colors]]
            path.write_text("\n".join(lines) + "\n")
            installed.add((bank, theme))


class Scene:
    """Paint artwork over existing map words, with explicit collision for obstacles."""

    def __init__(self, m, image, draw, put, original, seam_cells):
        self.map = m
        self.image = image
        self.draw = draw
        self.put = put
        self.original = original
        self.seam_cells = seam_cells
        self.changed = set()
        self.actors = []

    def canvas(self, width, height, color=None):
        return self.image.new("RGBA", (16 * width, 16 * height), color)

    def stamp(self, x, y, image, *, over=False, ground=None, water=False, where=None,
              solid=False, behavior=None):
        for dy, dx in product(range(image.height // 16), range(image.width // 16)):
            point = (x + dx, y + dy)
            if where and not where(point):
                continue
            cell = image.crop((16 * dx, 16 * dy, 16 * dx + 16, 16 * dy + 16))
            if cell.getbbox() is None and ground is None:
                continue
            if over or ground is not None:
                backing = self.original(self.metatile(point) if ground is None else ground).copy()
                backing.alpha_composite(cell)
                cell = backing
            if solid:
                self.block(point)
            self.put(self.map, point, cell, common=point in self.seam_cells, water=water,
                     behavior=behavior)
            self.changed.add(point)

    def fill(self, bounds, cell, predicate):
        left, top, right, bottom = bounds
        for y in range(top, bottom + 1):
            for x in range(left, right + 1):
                point = x, y
                if point not in self.map.warps and predicate(point):
                    self.stamp(x, y, cell)

    def solid(self, point):
        return bool(self.map.blocks[self.map.index(point)] & COLLISION)

    def block(self, point):
        if point in self.map.occupied:
            raise ValueError(f"{self.map.event_path}: obstacle would cover an event at {point}")
        self.map.blocks[self.map.index(point)] |= COLLISION

    def metatile(self, point):
        return self.map.original[self.map.index(point)] & 0x3FF

    def actor(self, x, y, graphics, *, face="DOWN"):
        point = x, y
        if point in self.map.occupied or self.solid(point):
            raise ValueError(f"{self.map.event_path}: decorative actor would occupy {point}")
        event = object_event(x, y, graphics, "0x0")
        event["elevation"] = self.map.blocks[self.map.index(point)] >> 12
        event["movement_type"] = "MOVEMENT_TYPE_FACE_" + face
        self.map.events["object_events"].append(event)
        self.map.occupied.add(point)
        self.map.events_dirty = True
        self.actors.append(dict(x=x, y=y, graphics_id=event["graphics_id"]))


def seam_cells(m, maps_by_id):
    """The eight-column east margin is included in Emerald's connection copy."""
    points = set()
    for seam in m.evidence.get("connections", ()):
        direction, offset = seam["direction"], seam["offset"]
        other = maps_by_id[seam["map"]]
        if direction in ("left", "right"):
            depth = min(m.width, 8 if direction == "left" else 7)
            xs = range(depth) if direction == "left" else range(m.width - depth, m.width)
            ys = range(max(0, offset - 7), min(m.height, offset + other.height + 7))
        else:
            depth = min(m.height, 7)
            xs = range(max(0, offset - 8), min(m.width, offset + other.width + 7))
            ys = range(depth) if direction == "up" else range(m.height - depth, m.height)
        points.update(product(xs, ys))
    return points


def pattern(s, style, base, light, dark):
    im = s.canvas(1, 1, base)
    d = s.draw.Draw(im)
    if style == "plank":
        for y in (3, 7, 11, 15):
            d.line((0, y, 15, y), fill=dark)
            d.line((0, y - 2, 15, y - 2), fill=light)
            x = 3 if y % 8 == 3 else 11
            d.line((x, y - 3, x, y - 1), fill=dark)
    elif style == "paving":
        d.line((0, 7, 15, 7), fill=dark)
        d.line((0, 15, 15, 15), fill=dark)
        d.line((7, 0, 7, 7), fill=dark)
        d.line((0, 8, 0, 15), fill=dark)
        d.line((0, 0, 15, 0), fill=light)
        d.line((1, 8, 15, 8), fill=light)
    else:
        d.line((2, 3, 4, 3), fill=light)
        d.line((9, 10, 11, 10), fill=light)
        d.point((6, 13), fill=dark)
        d.point((14, 6), fill=dark)
    return im


def plaque(d, x, y, word, *, color=INK):
    """One short, readable sign at native resolution."""
    d.rectangle((x, y, x + 7 + len(word) * 6, y + 13), fill=color, outline=CREAM)
    d.text((x + 4, y + 1), word, fill=GLINT)


def fence(s, width, *, post=WOOD_DARK, rail=WOOD_LIGHT):
    im = s.canvas(width, 1)
    d = s.draw.Draw(im)
    for y in (5, 10):
        d.rectangle((0, y, im.width - 1, y + 2), fill=post)
        d.line((0, y, im.width - 1, y), fill=rail)
    for x in range(2, im.width, 16):
        d.rectangle((x, 2, x + 2, 15), fill=post)
        d.line((x, 2, x, 12), fill=rail)
    return im


def building(s, x, y, width, height, door, label, style, *, solid=False):
    """Frontages share a silhouette language, with distinct roofs and windows."""
    im = s.canvas(width, height)
    d = s.draw.Draw(im)
    w, h = im.size
    door = door * 16
    roof = {"timber": RED, "theater": "#426d98", "station": GLASS_DARK, "yard": MOSS}[style]
    wall = {"station": STONE_LIGHT, "yard": CREAM, "theater": WOOD_LIGHT, "timber": WOOD_LIGHT}[style]
    eave = 17 if height < 4 else 26
    d.rectangle((0, eave, w - 1, h - 1), fill=wall, outline=INK, width=2)
    d.rectangle((2, h - 6, w - 3, h - 1), fill=WOOD_DARK if style in ("theater", "timber") else SHADOW)
    d.polygon(((0, eave), (7, 2), (w - 8, 2), (w - 1, eave), (w - 1, eave + 4), (0, eave + 4)),
              fill=roof, outline=INK, width=2)
    for yy in range(7, eave + 2, 5):
        d.line((5, yy, w - 6, yy), fill=SHADOW)
        for xx in range(9 + 3 * (yy % 2), w - 7, 8):
            d.line((xx, yy - 3, xx, yy), fill=SHADOW)
    d.line((8, 4, w - 9, 4), fill=STONE_LIGHT)
    d.line((0, eave + 2, w - 1, eave + 2), fill=CREAM, width=2)
    for xx in range(7, w - 10, 16):
        if door - 12 <= xx <= door + 17:
            continue
        d.rectangle((xx, eave + 9, xx + 9, h - 9), fill=GLASS_DARK, outline=INK)
        d.line((xx + 1, eave + 11, xx + 7, eave + 11), fill=GLASS)
        d.line((xx + 5, eave + 10, xx + 5, h - 10), fill=CREAM)
    d.rectangle((door - 3, h - 22, door + 18, h - 2), fill=SHADOW, outline=INK, width=2)
    d.rectangle((door, h - 17, door + 15, h - 1), fill=INK)
    d.line((door + 4, h - 16, door + 4, h - 4), fill=GLASS)
    d.line((door + 11, h - 16, door + 11, h - 4), fill=GLASS)
    d.line((door, h - 1, door + 15, h - 1), fill=CREAM)
    plaque(d, (w - 8 - len(label) * 6) // 2, eave - 6, label)
    if style == "station":
        ground = 0x197 if s.map.evidence["name"] == "GoldenrodCity" else 0x192
    else:
        ground = 0x07B
    s.stamp(x, y, im, ground=ground, solid=solid)


def rock_entry(s, x, y, width, height, mouth, *, shore=False):
    im = s.canvas(width, height, MOSS if shore else "#60788f")
    d = s.draw.Draw(im)
    w, h = im.size
    peak = min(22, w // 3)
    d.polygon(((0, h - 4), (0, 20), (8, 12), (peak, 10), (peak + 3, 4), (w - 14, 1),
               (w - 1, 16), (w - 1, h - 4)), fill=STONE, outline=SHADOW, width=2)
    for i, yy in enumerate(range(14, h - 8, 10)):
        middle = w // 2 + (7 if i % 2 else -7)
        edge = ((2, yy + 4), (middle - 9, yy + 3), (middle, yy - 2),
                (middle + 7, yy - 2), (w - 2, yy + 2))
        d.line(edge, fill=STONE_LIGHT, width=2)
        d.line([(px, py + 2) for px, py in edge], fill=SHADOW, width=2)
        d.line((middle, yy + 1, middle - 4, yy + 8), fill=SHADOW)
    d.line((0, h - 4, w - 1, h - 4), fill=SHADOW, width=2)
    d.polygon(((mouth - 7, h - 1), (mouth - 6, h - 21), (mouth, h - 29),
               (mouth + 15, h - 29), (mouth + 21, h - 21), (mouth + 22, h - 1)),
              fill=SHADOW, outline=STONE_LIGHT, width=2)
    d.polygon(((mouth, h - 2), (mouth, h - 20), (mouth + 5, h - 24), (mouth + 10, h - 24),
               (mouth + 15, h - 20), (mouth + 15, h - 2)), fill=INK)
    d.line((mouth + 1, h - 1, mouth + 14, h - 1), fill=CREAM if shore else STONE_LIGHT)
    if shore:
        for xx in range(0, w - 5, 10):
            if not mouth - 7 < xx < mouth + 22:
                d.line((xx, h - 5, xx + 5, h - 5), fill=MOSS)
        # Rubble marks the closed mouth without modifying its approach or the sea.
        for dx, dy in ((-3, 5), (3, 9), (9, 6), (14, 8)):
            px, py = mouth + dx, h - dy
            d.polygon(((px, py + 4), (px, py + 1), (px + 3, py - 1), (px + 6, py + 1),
                       (px + 6, py + 4)), fill=STONE, outline=SHADOW)
            d.line((px + 2, py, px + 4, py), fill=STONE_LIGHT)
    s.stamp(x, y, im)


def stone_gate(s, x, y, *, east=False):
    im = s.canvas(3, 2)
    d = s.draw.Draw(im)
    d.polygon(((0, 30), (0, 11), (8, 7), (15, 0), (32, 0), (39, 7), (47, 11), (47, 30),
               (36, 30), (36, 19), (31, 14), (16, 14), (11, 19), (11, 30)),
              fill=STONE, outline=INK, width=2)
    d.line((2, 12, 12, 12, 17, 4, 30, 4, 35, 12, 45, 12), fill=STONE_LIGHT, width=2)
    d.line((0, 24, 10, 24), fill=SHADOW, width=2)
    d.line((37, 24, 46, 24), fill=SHADOW, width=2)
    if east:
        im = im.transpose(s.image.Transpose.ROTATE_270)
        plaque(s.draw.Draw(im), 0, 15, "ALPH")
    else:
        plaque(d, 7, 5, "ALPH")
    s.stamp(x, y, im, ground=0x07B)


def moomoo_farm(s):
    for x, y in ((8, 15), (16, 17), (6, 21), (12, 18)):
        s.actor(x, y, "SPECIES(MILTANK)")
    # Keep openings to the north route and to the barn below the pasture.
    for x, y, width in ((5, 12, 2), (9, 12, 8), (5, 23, 4), (14, 23, 6)):
        s.stamp(x, y, fence(s, width), over=True, solid=True)
    for x, y in ((4, 13), (18, 19)):
        s.stamp(x, y, fence(s, 7).transpose(s.image.Transpose.ROTATE_90), over=True, solid=True)
    building(s, 1, 25, 5, 4, 2, "DAIRY", "timber")


def ilex_shrine(s):
    earth = pattern(s, "earth", "#a47859", WOOD_LIGHT, WOOD_DARK)
    s.fill((9, 48, 23, 61), earth, lambda p: s.metatile(p) == 0x075)
    s.fill((14, 52, 18, 57), earth, lambda p: not s.solid(p))
    building(s, 15, 53, 3, 3, 1, "ILEX", "timber", solid=True)


def olivine_harbor(s):
    building(s, 21, 48, 5, 4, 2, "PORT", "station")
    im = s.canvas(2, 3)
    d = s.draw.Draw(im)
    d.ellipse((2, 1, 28, 44), fill=GLASS_DARK)
    d.polygon(((14, 2), (25, 13), (26, 34), (22, 42), (6, 42), (4, 34), (4, 13)),
              fill=CREAM, outline=INK, width=2)
    d.polygon(((14, 6), (21, 14), (22, 33), (19, 38), (8, 38), (7, 33), (8, 14)),
              fill=WOOD_LIGHT, outline=STONE_LIGHT, width=2)
    d.rectangle((8, 17, 21, 21), fill=SHADOW)
    d.rectangle((8, 29, 21, 32), fill=SHADOW)
    d.line((14, 42, 19, 47), fill=CREAM)
    for x in (17, 28):
        s.stamp(x, 49, im, water=True, solid=True)
    for x in (20, 25):
        s.stamp(x, 54, chair(s, WOOD_LIGHT), over=True, where=s.solid)


def outdoor_landmarks(scenes):
    with scenes(73, "EcruteakCity") as s:
        gate = s.canvas(4, 5)
        d = s.draw.Draw(gate)
        d.polygon(((0, 31), (11, 27), (18, 19), (45, 19), (52, 27), (63, 31), (59, 39), (4, 39)),
                  fill=SHADOW, outline=INK, width=2)
        d.polygon(((8, 22), (17, 18), (23, 12), (40, 12), (46, 18), (55, 22), (52, 27), (11, 27)),
                  fill=RED, outline=WOOD_DARK, width=2)
        d.line((2, 33, 61, 33), fill=GOLD)
        d.line((12, 24, 51, 24), fill=CREAM)
        d.rectangle((13, 39, 49, 73), fill=WOOD_DARK, outline=INK)
        for x in (9, 44):
            d.rectangle((x, 38, x + 10, 73), fill=RED, outline=WOOD_DARK, width=2)
            d.line((x + 2, 41, x + 2, 70), fill=WOOD_LIGHT)
        plaque(d, 16, 34, "BELL")
        d.rectangle((14, 61, 48, 65), fill=RED, outline=WOOD_DARK)
        d.line((15, 61, 47, 61), fill=GOLD)
        d.rectangle((9, 73, 54, 77), fill=STONE, outline=SHADOW)
        s.stamp(39, 21, gate, ground=0x07B)
    with scenes(74, "Route32") as s:
        stone_gate(s, 5, 4, east=True)
    with scenes(75, "Route36") as s:
        stone_gate(s, 77, 27)
    with scenes(76, "Route41") as s:
        for x, y in ((16, 21), (19, 50), (45, 20), (49, 52)):
            rock_entry(s, x - 1, y - 4, 4, 5, 16, shore=True)
    with scenes(77, "Route32") as s:
        boards = pattern(s, "plank", WOOD, WOOD_LIGHT, WOOD_DARK)
        s.fill((13, 84, 23, 106), boards, lambda p: s.metatile(p) == 0x7B and not s.solid(p))
        for x, y in ((13, 86), (15, 88), (20, 99)):
            s.actor(x, y, "FISHERMAN", face="LEFT")
        pile = s.canvas(1, 1)
        d = s.draw.Draw(pile)
        d.rectangle((4, 0, 7, 9), fill=WOOD_DARK)
        d.rectangle((4, 0, 5, 6), fill=WOOD_LIGHT)
        d.arc((1, 6, 11, 13), 5, 180, fill=GLINT)
        for x, y in ((13, 89), (15, 89), (18, 96), (19, 105)):
            s.stamp(x, y, pile, water=True, where=lambda p: s.metatile(p) in (1, 0x3C, 0x52, 0x5D))
    with scenes(78, "Route39") as s:
        moomoo_farm(s)
    with scenes(82, "GoldenrodCity") as s:
        building(s, 58, 24, 5, 5, 2, "TRAIN", "station")
        im = pattern(s, "paving", STONE_LIGHT, GLINT, STONE)
        s.stamp(60, 29, im)
    with scenes(83, "EcruteakCity") as s:
        building(s, 42, 41, 6, 4, 3, "DANCE", "theater")
        s.stamp(45, 45, pattern(s, "paving", WOOD_LIGHT, CREAM, WOOD))
    with scenes(84, "Route27") as s:
        for x, y in ((36, 12), (51, 10)):
            rock_entry(s, x - 1, y - 4, 4, 5, 16)
    with scenes(92, "IlexForest") as s:
        ilex_shrine(s)
    with scenes(94, "Route34") as s:
        building(s, 14, 23, 4, 4, 2, "CARE", "yard")
        s.actor(13, 26, "POKEFAN_F")
        s.stamp(10, 23, fence(s, 4), over=True, solid=True)
        # Begin the lower rail on the bank, leaving the shore water open.
        s.stamp(11, 28, fence(s, 2), over=True, solid=True)
        s.stamp(10, 24, fence(s, 4).transpose(s.image.Transpose.ROTATE_90), over=True, solid=True)
    with scenes(97, "OlivineCity") as s:
        olivine_harbor(s)
    with scenes(116, "BlackthornCity") as s:
        terrace = pattern(s, "paving", STONE, STONE_LIGHT, SHADOW)
        for y in (23, 25):
            s.fill((25, y, 31, y), terrace, s.solid)
        for y, width in ((24, 3), (25, 3), (26, 5)):
            im = s.canvas(width, 1, STONE_LIGHT)
            d = s.draw.Draw(im)
            for yy in (3, 8, 13):
                d.line((0, yy, im.width - 1, yy), fill=STONE if y == 25 else SHADOW)
                d.line((0, yy - 1, im.width - 1, yy - 1), fill=GLINT)
            s.stamp(28 - width // 2, y, im, where=lambda p: not s.solid(p))


def counter(s, width, *, wood=False):
    im = s.canvas(width, 1)
    d = s.draw.Draw(im)
    d.rectangle((0, 3, im.width - 1, 15), fill=WOOD_DARK if wood else SHADOW, outline=INK)
    d.rounded_rectangle((0, 0, im.width - 1, 10), radius=3,
                        fill=WOOD_LIGHT if wood else STONE_LIGHT, outline=INK)
    d.line((2, 1, im.width - 3, 1), fill=CREAM)
    for x in range(3, im.width - 4, 16):
        d.line((x, 12, x, 14), fill=GOLD if wood else STONE)
    return im


def chair(s, color):
    im = s.canvas(1, 1)
    d = s.draw.Draw(im)
    d.rectangle((1, 11, 14, 15), fill=WOOD_DARK, outline=INK)
    d.rounded_rectangle((2, 3, 13, 12), radius=2, fill=color, outline=INK)
    d.line((4, 4, 11, 4), fill=CREAM)
    d.line((3, 9, 12, 9), fill=WOOD_DARK)
    return im


def theater(s):
    curtain = s.canvas(11, 1, "#844549")
    d = s.draw.Draw(curtain)
    for x in range(0, curtain.width, 8):
        d.rectangle((x, 3, x + 2, 15), fill=RED)
        d.line((x + 5, 5, x + 5, 15), fill=WOOD_DARK)
    d.line((0, 1, curtain.width - 1, 1), fill=GOLD, width=2)
    plaque(d, 64, 1, "STAGE")
    s.stamp(2, 4, curtain)
    parquet = pattern(s, "plank", WOOD_LIGHT, CREAM, WOOD)
    s.fill((2, 5, 12, 7), parquet, lambda p: not s.solid(p))
    apron = s.canvas(11, 1, WOOD_DARK)
    d = s.draw.Draw(apron)
    d.line((0, 1, apron.width - 1, 1), fill=GOLD, width=2)
    d.line((0, 8, apron.width - 1, 8), fill=WOOD)
    for x in (4, 35, 67, 99, 131, 163):
        d.ellipse((x, 4, x + 3, 7), fill=GLINT)
    s.stamp(2, 8, apron, where=lambda p: p[0] not in (3, 11))
    for x, gfx in ((4, "BEAUTY"), (7, "WOMAN_4"), (10, "LASS")):
        s.actor(x, 6, gfx)
    for x, y in ((2, 9), (2, 10), (6, 10), (7, 10), (2, 11), (2, 12)):
        s.stamp(x, y, chair(s, RED), over=True, where=s.solid)


def station(s):
    from .m55e_convergence_m5 import edge_mask, station_edge

    concourse = pattern(s, "paving", "#bec9ce", GLINT, STONE_LIGHT)
    platform_edge = (7, 6)
    gate_cells = ((9, 11), (9, 12), (12, 13), (12, 14), (9, 15), (9, 16))
    fixture_cells = (
        {(x, y) for x in range(6, 16) for y in range(8, 10)}
        | set(gate_cells)
        | {(3, 16), (4, 16)}
    )
    if not s.solid(platform_edge) or s.metatile(platform_edge) != 0x20C:
        raise ValueError("Magnet Train Station platform edge moved")
    open_at = lambda p: 0 <= p[0] < s.map.width and 0 <= p[1] < s.map.height and not s.solid(p)
    solid_concourse = [
        (x, y) for y in range(s.map.height) for x in range(s.map.width)
        if s.solid((x, y)) and (x, y) not in fixture_cells and (x, y) not in s.map.warps
        and s.metatile((x, y)) in (0x20A, 0x20C, 0x211)
    ]
    s.fill((0, 0, 31, 31), concourse,
           lambda p: (not s.solid(p) or p in fixture_cells) and s.metatile(p) in (0x20A, 0x20C, 0x211))
    for p in solid_concourse:
        sides = edge_mask(p, open_at)
        if sides:
            s.stamp(*p, station_edge(concourse.copy(), s.draw.Draw, sides))
        else:
            s.map.put(p, 0)
    platform = s.canvas(10, 2, SHADOW)
    d = s.draw.Draw(platform)
    d.rectangle((0, 4, platform.width - 1, 16), fill=STONE)
    for x in range(0, platform.width, 12):
        d.line((x, 18, x + 6, 18), fill=CREAM, width=2)
        d.line((x, 29, x + 6, 29), fill=GLINT)
    d.line((0, 21, platform.width - 1, 21), fill=GOLD, width=2)
    plaque(d, 4, 0, "PLATFORM")
    d.ellipse((123, 2, 146, 23), fill=GLINT, outline=INK, width=2)
    d.line((134, 5, 134, 12, 141, 13), fill=INK, width=2)
    s.stamp(6, 8, platform)
    for x, y in gate_cells:
        gate = s.canvas(1, 1)
        d = s.draw.Draw(gate)
        d.rectangle((3, 2, 12, 15), fill=GLASS_DARK, outline=INK)
        d.polygon(((2, 5), (5, 1), (12, 1), (14, 5)), fill=GLASS, outline=INK)
        d.point((7, 3), fill=GLINT)
        d.line((5, 8, 10, 8), fill=GOLD)
        s.stamp(x, y, gate, over=True, where=s.solid)
    desk = counter(s, 2)
    s.stamp(3, 16, desk, over=True, where=s.solid)


def department_store(s):
    fascia = s.canvas(7, 2, STONE_LIGHT)
    d = s.draw.Draw(fascia)
    d.rectangle((2, 2, fascia.width - 3, 30), fill=SHADOW, outline=INK)
    plaque(d, 3, 1, "FLOOR")
    for y, color in ((16, GOLD), (21, GLASS), (26, STONE_LIGHT)):
        d.line((8, y, 34, y), fill=color, width=2)
    d.rectangle((43, 4, 68, 31), fill=STONE, outline=CREAM, width=2)
    d.line((56, 6, 56, 31), fill=SHADOW, width=2)
    d.rectangle((70, 18, 74, 25), fill=GOLD, outline=INK)
    d.rectangle((80, 6, 106, 31), fill=WOOD_DARK, outline=INK)
    for y in range(9, 30, 5):
        d.line((82, y, 104, y), fill=CREAM)
    s.stamp(8, 3, fascia)
    for x in (7, 11):
        s.stamp(x, 6, counter(s, 2), over=True, where=s.solid)


def tower(s):
    post = s.canvas(3, 3, WOOD_DARK)
    d = s.draw.Draw(post)
    d.rectangle((2, 1, 45, 46), fill="#a47859", outline=INK, width=2)
    d.rectangle((11, 3, 36, 44), fill=WOOD, outline=WOOD_DARK, width=2)
    d.rectangle((17, 0, 30, 45), fill=WOOD_LIGHT, outline=WOOD_DARK, width=2)
    d.line((20, 2, 20, 40), fill=CREAM)
    d.line((27, 4, 27, 42), fill=WOOD)
    for y in (2, 26, 42):
        d.rectangle((14, y, 33, y + 3), fill=WOOD_DARK, outline=INK)
        d.line((16, y, 31, y), fill=GOLD)
    s.stamp(14, 17, post, where=s.solid)
    sill = pattern(s, "plank", WOOD_DARK, WOOD_LIGHT, INK)
    s.fill((5, 11, 25, 23), sill, lambda p: s.metatile(p) == 0x207 and p not in s.changed)


def stairs(s, floor):
    for (x, y), event in s.map.warps.items():
        dest = event["dest_map"]
        if not dest.startswith("MAP_JOHTO_SPROUT_TOWER_"):
            continue
        if (x, y - 1) in s.map.warps:
            continue
        paired = (x, y + 1) in s.map.warps
        up = int(dest[-2]) > floor
        im = s.canvas(1, 2 if paired else 1, WOOD_DARK)
        d = s.draw.Draw(im)
        d.rectangle((2, 0, 13, im.height - 1), fill=WOOD if up else INK)
        for t in range(3, im.height, 4):
            inset = (im.height - t if up else t) // 9
            d.line((3 + inset, t, 12 - inset, t), fill=CREAM if up else WOOD_LIGHT)
        d.line((1, 0, 1, im.height - 1), fill=GOLD)
        d.line((14, 0, 14, im.height - 1), fill=WOOD)
        edge = im.height - 1 if up else 0
        d.line((2, edge, 13, edge), fill=CREAM, width=2)
        s.stamp(x, y, im)


def violet_gym(s):
    deck = pattern(s, "plank", "#a47859", CREAM, WOOD_DARK)
    s.fill((4, 4, 26, 27), deck, lambda p: not s.solid(p))
    lift = s.canvas(3, 3, STONE)
    d = s.draw.Draw(lift)
    d.rounded_rectangle((1, 1, 46, 46), radius=6, fill=STONE_LIGHT, outline=INK, width=2)
    d.rounded_rectangle((5, 5, 42, 42), radius=6, fill=SHADOW, outline=GOLD, width=2)
    d.polygon(((24, 12), (34, 24), (28, 24), (28, 35), (20, 35), (20, 24), (14, 24)), fill=GLINT)
    s.stamp(14, 18, lift, where=lambda p: not s.solid(p))
    gap = pattern(s, "earth", "#39495c", "#60788f", INK)
    s.fill((4, 4, 26, 27), gap, lambda p: s.metatile(p) in (0x201, 0x202, 0))
    rail = fence(s, 1, post=SHADOW, rail=CREAM)
    for y in (16, 17):
        s.fill((10, y, 20, y), rail, s.solid)


def spider_arena(s):
    arena = pattern(s, "earth", "#659363", "#9bbd73", "#416c4d")
    s.fill((2, 6, 16, 36), arena, lambda p: s.metatile(p) == 0x200 and not s.solid(p))
    web = s.canvas(2, 2, "#416c4d")
    d = s.draw.Draw(web)
    lines = ((0, 0, 31, 31), (0, 31, 31, 0), (0, 16, 31, 16), (16, 0, 16, 31))
    for line in lines:
        d.line(line, fill=CREAM)
    for rad in (5, 10, 15):
        d.regular_polygon((16, 16, rad), n_sides=8, outline="#a4c994")
    d.ellipse((12, 12, 20, 20), fill=WOOD_DARK, outline=CREAM)
    for x, y in ((8, 18), (8, 20), (8, 22), (3, 18), (13, 18), (8, 28), (8, 30)):
        s.stamp(x, y, web, where=lambda p: s.metatile(p) == 0x200 and not s.solid(p))
    plank = pattern(s, "plank", WOOD_LIGHT, CREAM, WOOD_DARK)
    s.fill((2, 6, 16, 36), plank, lambda p: s.metatile(p) == 0x206)
    rail = fence(s, 1)
    s.fill((2, 13, 16, 35), rail, lambda p: s.metatile(p) in (0x202, 0x203, 0x204))


def lava(s):
    im = s.canvas(4, 4, "#a94136")
    d = s.draw.Draw(im)
    for y in (0, 32, 64):
        for x in (-64, 0, 64):
            flow = [(x, y + 4), (x + 10, y + 5), (x + 23, y + 14),
                    (x + 36, y + 14), (x + 49, y + 1), (x + 64, y + 4)]
            d.line(flow, fill="#783833", width=12, joint="curve")
            d.line(flow, fill="#e56135", width=8, joint="curve")
            d.line(flow, fill="#f18235", width=5, joint="curve")
            d.line(flow, fill="#ffae42", width=2, joint="curve")
            d.line(((x + 22, y + 14), (x + 32, y + 22), (x + 41, y + 28),
                    (x + 47, y + 32)), fill="#cd4b32", width=2)
    for y in range(4, 84, 4):
        for x in range(2, 26, 4):
            course = im if (y // 4) % 2 else im.transpose(s.image.Transpose.FLIP_LEFT_RIGHT)
            s.stamp(x, y, course, where=lambda p: s.metatile(p) == 0x200)
    crust = pattern(s, "earth", "#554650", "#79514e", INK)
    s.fill((2, 4, 25, 83), crust, lambda p: s.metatile(p) in (0x201, 0x202, 0x205, 0x206))


def burned(s):
    boards = pattern(s, "plank", "#5b473c", "#a47859", "#423835")
    s.fill((5, 20, 25, 26), boards, lambda p: s.metatile(p) == 0x206)
    for x, y in ((12, 23), (20, 23), (12, 25), (19, 26)):
        im = s.canvas(1, 2, "#423835")
        d = s.draw.Draw(im)
        d.polygon(((3, 29), (3, 3), (6, 5), (8, 0), (12, 3), (12, 29), (15, 31), (0, 31)),
                  fill=INK, outline=WOOD_DARK)
        d.line((6, 8, 6, 27), fill="#a47859")
        s.stamp(x, y, im, where=s.solid)


def day_care(s):
    s.actor(3, 8, "POKEFAN_F")
    s.stamp(1, 9, counter(s, 3, wood=True), over=True, solid=True, behavior=MB_COUNTER)
    s.stamp(5, 10, chair(s, GLASS), over=True)
    yard = s.canvas(4, 1, SHADOW)
    d = s.draw.Draw(yard)
    d.rectangle((2, 2, 61, 11), fill=GLASS, outline=INK)
    d.rectangle((4, 7, 59, 11), fill=MOSS)
    d.line((4, 8, 59, 8), fill=CREAM)
    for x in (4, 14, 24, 34, 44, 54):
        d.line((x, 7, x, 10), fill=WOOD_LIGHT)
    for x in (21, 41):
        d.line((x, 2, x, 12), fill=SHADOW, width=2)
    s.stamp(2, 6, yard, where=s.solid)
    plank = pattern(s, "plank", WOOD_LIGHT, CREAM, WOOD)
    s.fill((1, 10, 5, 12), plank, lambda p: not s.solid(p) and p not in s.changed)


def glass_tile(s, style):
    im = s.canvas(1, 1, SHADOW)
    d = s.draw.Draw(im)
    d.rectangle((1, 1, 14, 12), fill=GLASS, outline=INK)
    d.line((2, 10, 10, 2), fill=GLINT)
    d.line((7, 11, 14, 4), fill=STONE_LIGHT)
    d.line((0, 0, 15, 0), fill=GLINT)
    d.line((0, 13, 15, 13), fill=CREAM if style == "lantern" else STONE_LIGHT, width=2)
    return im


def observation_deck(s):
    glass = glass_tile(s, "windows")
    s.fill((0, 1, 16, 12), glass,
           lambda p: s.metatile(p) in (0x208, 0x207, 0x20C) and p[0] not in range(6, 11) or
           p[1] <= 4 and s.solid(p) and s.metatile(p) != 0 and p != (8, 2))
    instruments = s.canvas(5, 5, SHADOW)
    d = s.draw.Draw(instruments)
    d.rounded_rectangle((1, 1, 78, 78), radius=8, fill=STONE, outline=INK, width=2)
    d.rounded_rectangle((4, 4, 75, 38), radius=5, fill=GLASS_DARK, outline=CREAM, width=2)
    d.rounded_rectangle((9, 14, 70, 35), radius=4, fill=INK, outline=STONE_LIGHT)
    for x in range(12, 67, 7):
        d.point((x, 27), fill=GLINT)
        d.line((x, 42, x, 46), fill=GOLD)
    d.line((12, 56, 66, 56), fill=GLASS, width=2)
    d.line((13, 66, 65, 66), fill=INK)
    s.stamp(6, 7, instruments, where=s.solid)


def lantern(s):
    floor = pattern(s, "paving", "#9c8bbe", "#bdbdf6", "#62628b")
    s.fill((2, 3, 14, 13), floor, lambda p: s.metatile(p) == 0x202)
    pane = glass_tile(s, "lantern")
    s.fill((4, 6, 11, 12), pane, s.solid)
    inner = pattern(s, "paving", "#293f67", "#60788f", INK)
    s.fill((7, 8, 9, 12), inner, lambda p: not s.solid(p))


def interiors(scenes):
    for number, name, draw in (
        (79, "EcruteakCity_DanceTheater", theater),
        (80, "GoldenrodCity_MagnetTrainStation", station),
        (81, "GoldenrodCity_Mart", department_store),
        (88, "VioletCity_Gym", violet_gym),
        (89, "AzaleaTown_GymArena", spider_arena),
        (90, "BlackthornCity_Gym", lava),
        (91, "BurnedTower_1F", burned),
        (93, "Route34_DayCare", day_care),
        (95, "RadioTower_ObservationDeck", observation_deck),
        (96, "OlivineLighthouse_6F", lantern),
    ):
        with scenes(number, name) as s:
            draw(s)
    for level in (1, 2, 3):
        name = f"SproutTower_{level}F"
        with scenes(84 + level, name) as s:
            tower(s)
            if level == 3:
                stairs(s, level)
        if level < 3:
            with scenes(104 + level, name) as s:
                stairs(s, level)


def mountain_maps(scenes, native):
    with scenes(98, "MtSilverSummit") as s:
        snow = pattern(s, "earth", "#e0edf0", "#f6f9ee", "#b4cbd2")
        ridge = s.canvas(1, 1, "#60788f")
        d = s.draw.Draw(ridge)
        d.polygon(((0, 11), (4, 2), (7, 0), (12, 1), (15, 10), (15, 15), (0, 15)), fill="#a8c0ce")
        d.polygon(((1, 9), (4, 3), (7, 1), (11, 1), (14, 6), (9, 6), (6, 9)), fill="#e0edf0")
        d.line((6, 15, 10, 8, 13, 9), fill="#89a2b3")
        s.fill((0, 0, 19, 16), ridge, s.solid)
        s.fill((0, 0, 19, 16), snow, lambda p: not s.solid(p))
        skyline = s.canvas(20, 3, "#c5dbe2")
        d = s.draw.Draw(skyline)
        d.polygon(((0, 47), (0, 27), (24, 9), (43, 29), (68, 18), (93, 36),
                   (121, 21), (158, 17), (186, 36), (221, 12), (255, 24), (279, 9),
                   (319, 30), (319, 47)), fill="#89a2b3")
        d.polygon(((0, 47), (0, 41), (39, 39), (73, 23), (109, 39), (129, 39),
                   (163, 9), (191, 23), (214, 37), (265, 26), (319, 39), (319, 47)),
                  fill="#60788f")
        d.polygon(((143, 28), (163, 9), (185, 21), (189, 29), (171, 24), (158, 32), (161, 21)), fill="#e0edf0")
        s.stamp(0, 0, skyline, where=s.solid)
        climb = ridge.copy()
        d = s.draw.Draw(climb)
        d.line((2, 15, 5, 11, 4, 7, 7, 4, 8, 0), fill=SHADOW, width=3)
        for x, y in ((4, 12), (5, 8), (6, 5), (8, 1)):
            d.line((x - 1, y, x + 3, y), fill=GLINT, width=2)
        s.stamp(10, 9, climb)
        s.stamp(10, 15, pattern(s, "paving", "#b4cbd2", "#e0edf0", "#60788f"))
        s.map.border = [s.map.blocks[s.map.index(p)] for p in ((0, 4), (1, 4), (0, 5), (1, 5))]
    with scenes(99, "Route28_Link") as s:
        from .m55e_convergence_m5 import shrub

        grass = native("RUSTBORO_CITY", 1).copy()
        greens = {(115, 197, 164): (136, 201, 142), (164, 213, 197): (185, 217, 175),
                  (65, 180, 131): (86, 184, 109)}
        grass.putdata([(*greens.get(p[:3], p[:3]), p[3]) for p in grass.getdata()])
        path = native("RUSTBORO_CITY", 0x121)
        rock = native("GRANITE_CAVE_1F", 0x219)
        tree = s.canvas(2, 2)
        for dx, dy in product(range(2), repeat=2):
            tree.paste(grass, (16 * dx, 16 * dy))
        d = s.draw.Draw(tree)
        d.ellipse((2, 22, 30, 30), fill="#4a7948")
        d.rectangle((13, 20, 18, 29), fill="#695342")
        d.line((14, 26, 14, 29), fill="#a58661")
        for y, span in ((12, 7), (18, 11), (25, 15)):
            d.polygon(((16, y-11), (19, y-7), (19, y-5), (24, y-3), (16+span, y),
                       (13+span, y+2), (20, y+1), (16, y+3), (11, y+1),
                       (3+15-span, y+2), (16-span, y), (13, y-5)),
                      fill="#3e6330", outline="#334629")
            d.polygon(((16, y-9), (18, y-5), (22, y-3), (14, y-3), (10, y)),
                      fill="#66883d")
            d.line((16, y-7, 15, y-4, 12, y-2), fill="#91ab51")
            d.line((19, y-1, 24, y), fill="#536f39")
        brush = shrub(grass.copy(), s.draw.Draw)
        s.fill((0, 0, 15, 15), brush, s.solid)
        for y in range(4, 16, 2):
            for x in range(0, 16, 2):
                if all(s.solid((x + dx, y + dy)) for dx, dy in product(range(2), repeat=2)):
                    s.stamp(x, y, tree)
        s.fill((0, 0, 15, 0), rock, s.solid)
        s.fill((0, 0, 15, 15), grass, lambda p: not s.solid(p))
        s.fill((5, 2, 8, 13), path, lambda p: not s.solid(p))
        s.fill((8, 12, 12, 14), path, lambda p: not s.solid(p))
        for x, y in ((2, 4), (2, 10), (9, 1), (8, 15)):
            s.stamp(x, y, fence(s, 3), over=True, where=s.solid)
        route28_cave_arch(s)
        s.stamp(12, 14, pattern(s, "paving", STONE_LIGHT, CREAM, STONE))
        s.map.border = [s.map.blocks[s.map.index(p)] for p in ((0, 4), (1, 4), (0, 5), (1, 5))]


def route28_cave_arch(s):
    rock_entry(s, 3, 0, 3, 2, 16)
    for point in ((3, 1), (5, 1)):
        s.block(point)


def fountain(s):
    im = s.canvas(5, 5)
    d = s.draw.Draw(im)
    d.ellipse((4, 8, 75, 74), fill=SHADOW, outline=INK, width=2)
    d.ellipse((4, 5, 75, 70), fill=STONE_LIGHT, outline=CREAM, width=3)
    d.ellipse((12, 12, 67, 63), fill=GLASS_DARK, outline=STONE, width=2)
    d.ellipse((16, 15, 63, 59), fill=GLASS)
    for radius in (13, 20, 26):
        d.arc((39 - radius, 32 - radius // 2, 39 + radius, 47 + radius // 2),
              start=10, end=168, fill=GLINT, width=2)
    d.ellipse((29, 34, 50, 49), fill="#526da9", outline=STONE_LIGHT, width=2)
    d.polygon(((35, 40), (36, 24), (38, 17), (41, 17), (44, 24), (45, 40)), fill=GLINT)
    d.arc((24, 21, 39, 43), 180, 277, fill=GLINT, width=2)
    d.arc((42, 21, 56, 43), 263, 355, fill=GLINT, width=2)
    rim = s.canvas(5, 5, "#526da9")
    rim.alpha_composite(im)
    s.stamp(49, 30, rim, where=s.solid)
    s.stamp(49, 30, im, water=True, where=lambda p: not s.solid(p))


def cave_shore(s, bounds):
    """Use the existing shoreline to select each face and each wet edge."""
    def water(p):
        return s.metatile(p) == 1 and not s.solid(p)

    bank = s.canvas(1, 1, SHADOW)
    draw = s.draw.Draw(bank)
    draw.line((0, 3, 4, 2, 10, 4, 15, 3), fill=STONE, width=2)
    draw.line((0, 5, 4, 4, 10, 6, 15, 5), fill=INK, width=2)
    draw.line((0, 12, 6, 10, 9, 10, 15, 12), fill=INK, width=2)
    draw.line((7, 9, 10, 9, 13, 10), fill=STONE)
    left, top, right, bottom = bounds
    for x, y in product(range(left, right + 1), range(top, bottom + 1)):
        point = x, y
        adjacent = ((x - 1, y), (x, y - 1), (x + 1, y), (x, y + 1))
        if point in s.map.warps:
            continue
        if not water(point):
            if s.solid(point) and s.metatile(point) == 0x200:
                ledge = bank.copy()
                if water(adjacent[3]):
                    s.draw.Draw(ledge).line((0, 15, 15, 15), fill=GLASS_DARK)
                s.stamp(x, y, ledge)
            continue
        # The water behavior and collision stay as read from the native tile.
        wet = pattern(s, "earth", "#2f496e", "#6a92c3", "#526da9")
        draw = s.draw.Draw(wet)
        for neighbor, edge in zip(adjacent, ((0, 0, 0, 15), (0, 0, 15, 0),
                                            (15, 0, 15, 15), (0, 15, 15, 15)), strict=True):
            if not water(neighbor):
                draw.line(edge, fill="#84c4d2", width=2)
        s.stamp(x, y, wet)


def classroom(s):
    # The seated figures share the existing desks' occupied cells.
    for x, y, jumper in ((3, 6, "#5685b0"), (5, 6, RED), (8, 6, MOSS),
                         (4, 8, MOSS), (7, 8, "#5685b0"), (9, 8, RED)):
        im = s.canvas(1, 1)
        d = s.draw.Draw(im)
        d.ellipse((4, 0, 11, 8), fill=WOOD_DARK, outline=INK)
        d.ellipse((5, 3, 10, 8), fill=WOOD_LIGHT)
        d.rounded_rectangle((3, 8, 12, 12), radius=2, fill=jumper, outline=INK)
        d.rectangle((1, 10, 14, 14), fill=WOOD_LIGHT, outline=WOOD_DARK)
        d.rectangle((5, 10, 10, 12), fill=GLINT)
        d.point((7, 11), fill=STONE)
        s.stamp(x, y, im, over=True, where=s.solid)


def starter_display(s):
    im = s.canvas(3, 2, STONE_LIGHT)
    d = s.draw.Draw(im)
    d.rounded_rectangle((1, 1, 46, 30), radius=5, fill=SHADOW, outline=INK, width=2)
    d.rectangle((3, 4, 44, 17), fill=GLASS_DARK, outline=GLINT)
    for x in (9, 23, 37):
        d.ellipse((x - 4, 6, x + 4, 14), fill=RED, outline=INK)
        d.pieslice((x - 3, 7, x + 3, 13), 0, 180, fill=GLINT)
        d.line((x - 3, 10, x + 3, 10), fill=INK)
        d.point((x, 10), fill=GLINT)
    d.rectangle((9, 20, 37, 25), fill=STONE, outline=INK)
    d.line((11, 22, 32, 22), fill=GLASS)
    s.stamp(7, 8, im, where=s.solid)
    shelves = counter(s, 4)
    d = s.draw.Draw(shelves)
    for x in range(3, 61, 4):
        d.rectangle((x, 1, x + 1, 7), fill=(RED, GLASS, GOLD)[x % 3])
    s.stamp(8, 3, shelves, where=s.solid)


def league_threshold(s):
    im = s.canvas(4, 2)
    d = s.draw.Draw(im)
    d.polygon(((0, 31), (0, 10), (6, 3), (16, 1), (47, 1), (57, 3), (63, 10), (63, 31)),
              fill=STONE, outline=INK, width=2)
    d.polygon(((4, 30), (4, 13), (11, 7), (52, 7), (59, 13), (59, 30)),
              fill=INK, outline=GOLD, width=2)
    plaque(d, 9, 6, "LEAGUE")
    d.line((5, 28, 58, 28), fill=STONE_LIGHT, width=2)
    d.line((2, 31, 61, 31), fill=CREAM, width=2)
    s.stamp(9, 7, im, over=True)


def whirlpool(s):
    im = s.canvas(4, 4)
    d = s.draw.Draw(im)
    for size, color, start in ((52, "#526da9", 0), (42, "#6a92c3", 35),
                               (33, GLASS, 60), (25, "#84c4d2", 90), (15, GLINT, 130)):
        # Broken concentric arcs expose the animated native underlay.
        x, y = 24 - size // 2, 25 - size // 2
        d.arc((x, y, x + size, y + size), start, start + 295, fill=color, width=2)
        d.arc((x + 2, y + 1, x + size - 2, y + size - 1), start + 40, start + 188, fill=color)
    d.ellipse((22, 23, 26, 27), fill="#2f496e")
    s.stamp(22, 8, im, water=True, where=lambda p: not s.solid(p) and
            s.metatile(p) in (1, 0x28, 0x201, 0x202, 0x203, 0x204))


def lighthouse_balcony(s):
    deck = pattern(s, "paving", STONE_LIGHT, GLINT, STONE)
    s.fill((3, 13, 13, 15), deck, lambda p: not s.solid(p))
    s.stamp(2, 16, fence(s, 13, post=SHADOW, rail=GLINT), over=True, solid=True)
    upright = fence(s, 4, post=SHADOW, rail=GLINT).transpose(s.image.Transpose.ROTATE_90)
    for x in (2, 14):
        s.stamp(x, 12, upright, over=True, solid=True)
    for x in (3, 12):
        s.stamp(x, 12, fence(s, 2, post=SHADOW, rail=GLINT), over=True, solid=True)
    s.stamp(7, 13, pattern(s, "paving", "#a9b5b4", CREAM, SHADOW))
    s.stamp(8, 13, pattern(s, "paving", "#a9b5b4", CREAM, SHADOW))
    s.stamp(9, 13, pattern(s, "paving", "#a9b5b4", CREAM, SHADOW))


def finish_details(scenes):
    with scenes(100, "NationalPark") as s:
        fountain(s)
    with scenes(101, "TohjoFalls") as s:
        cave_shore(s, (14, 15, 44, 25))
    with scenes(102, "DragonsDen_1F") as s:
        cave_shore(s, (19, 44, 38, 54))
        apron = pattern(s, "plank", WOOD_DARK, WOOD_LIGHT, INK)
        s.fill((25, 45, 32, 51), apron, lambda p: s.metatile(p) == 0x201)
    for number, name, draw in (
        (103, "VioletCity_School", classroom),
        (104, "NewBarkTown_ElmsLab", starter_display),
        (107, "IndigoPlateau_PokemonCenter_1F", league_threshold),
        (108, "Route41", whirlpool),
        (117, "OlivineLighthouse_Exterior", lighthouse_balcony),
    ):
        with scenes(number, name) as s:
            draw(s)


def dress_landmarks(maps, original, render_native, put, report, native):
    from contextlib import contextmanager

    from PIL import Image, ImageDraw

    add_palettes(maps)
    by_id = {m.events["id"]: m for m in maps.values()}

    @cache
    def seam(name):
        return seam_cells(maps[name], by_id)

    @cache
    def background(name, number):
        return render_native(Image, original(name), number)

    @contextmanager
    def scenes(number, name):
        m = maps[name]
        scene = Scene(m, Image, ImageDraw, put, lambda n: background(name, n), seam(name))
        yield scene
        points = [p for p in sorted(scene.changed) if m.blocks[m.index(p)] != m.original[m.index(p)]]
        if not points and not scene.actors:
            raise ValueError(f"{name}: J-{number:03} has no changed artwork")
        report(number, name, points, actors=scene.actors)

    outdoor_landmarks(scenes)
    interiors(scenes)
    mountain_maps(scenes, native)
    finish_details(scenes)
