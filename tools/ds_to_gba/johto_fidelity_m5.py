"""Original Johto scenery and ice runs on the existing M5 layouts."""

from collections import deque
from itertools import product
import re

from .formats import narc_members, read_land, read_matrix
from .johto import project_terrain
from .johto_landmarks_m5 import (
    COLLISION, CREAM, GLASS, GLASS_DARK, GLINT, GOLD, INK, MOSS, SHADOW,
    STONE, STONE_LIGHT, WOOD, WOOD_DARK, WOOD_LIGHT, Scene, add_palettes, pattern, seam_cells,
)
from .m55e_convergence_m5 import (
    CARDINAL, EAST, ICE_LIPS, NORTH, QUADRANTS, SOUTH, WEST, edge_mask, ice_boulder, ice_ridge,
)

MASK = 0x3FF
MB_ICE = 0x20
WATER = frozenset((0x10, 0x15))
EXIT_MATS = {"RadioTower_1F": (2, 14), "OlivineLighthouse_1F": (8, 17)}
PAGODA_EAVES = ("#76628a", "#514463", "#b99bb2")
PAGODA_PALETTE = (*PAGODA_EAVES, INK, SHADOW, STONE, STONE_LIGHT, GLINT, CREAM, WOOD,
                  WOOD_DARK, WOOD_LIGHT, MOSS, GOLD, "#a78398")
STANDARD_CANOPY = (0x118, 0x123, 0x12E, 0x139)

# Each vertex is a traction point. The intervening straight runs are ice.
# The longer path links the two isolated galleries on 1F. The short eastern
# links preserve the existing return stairs from the basement galleries.
ICE_RUNS = {
    "IcePath_1F": (
        ((29, 12), (21, 12)),
        ((29, 13), (29, 36), (21, 36), (21, 43), (15, 43), (15, 46), (16, 46)),
        ((56, 14), (56, 13), (57, 13), (57, 10)),
        ((57, 22), (57, 37)),
    ),
    "IcePath_B1F": (
        ((8, 43), (12, 43)),
        ((16, 43), (21, 43)),
    ),
    "IcePath_B2F": (
        ((46, 18), (45, 18), (45, 20), (44, 20)),
    ),
}
ICE_RINK = (21, 9, 28, 12)
ICE_MATERIALS = {
    "IcePath_1F": (0x201, 0x202, 0x203, 0x20A),
    "IcePath_B1F": (),
    "IcePath_B2F": (0x202, 0x20A),
}


def rectangle(left, top, right, bottom):
    return product(range(left, right + 1), range(top, bottom + 1))


def ice_course(runs):
    ice = set()
    stops = set()
    for path in runs:
        stops.update(path)
        for (x, y), (end_x, end_y) in zip(path, path[1:]):
            if x != end_x and y != end_y:
                raise ValueError("An ice run must follow a cardinal direction")
            dx, dy = (end_x > x) - (end_x < x), (end_y > y) - (end_y < y)
            ice.update((x + i * dx, y + i * dy)
                       for i in range(1, abs(end_x - x) + abs(end_y - y)))
    return ice - stops, stops


class FidelityScene(Scene):
    """Use the current staged banks and keep paint clear of connection strips."""

    def metatile(self, point):
        return self.map.metatile(point)

    def supports_fixture(self, point):
        return self.solid(point) and point not in self.map.occupied

    def stamp(self, x, y, image, *, where=None, **options):
        def safe(point):
            return point not in self.seam_cells and (where is None or where(point))

        super().stamp(x, y, image, where=safe, **options)

    def paint(self, point, image, **options):
        self.stamp(*point, image, **options)

    def backing(self, point):
        return self.original(self.metatile(point)).copy()

    def replace_canopy(self, x, y, image):
        footprint = tuple((x + dx, y + dy) for dx, dy in QUADRANTS)
        if all(point not in self.seam_cells and self.supports_fixture(point)
               and self.metatile(point) == quadrant
               for point, quadrant in zip(footprint, STANDARD_CANOPY, strict=True)):
            self.stamp(x, y, image)

    def wet(self, point):
        x, y = point
        return (0 <= x < self.map.width and 0 <= y < self.map.height
                and self.map.attr(self.metatile(point)) & 0xFF in WATER)


def ice_surface(s):
    image = s.canvas(1, 1, "#9cd9e5")
    d = s.draw.Draw(image)
    for x, y, length in ((-3, 5, 6), (0, 13, 8), (6, 9, 7), (10, 16, 9), (12, 4, 6)):
        d.line((x, y, x + length, y - length), fill="#72bccf", width=2)
        d.line((x + 1, y + 1, x + length, y - length + 2), fill="#d0f0ef")
    return image


def borders_cave_void(m, point):
    x, y = point
    for dx, dy in CARDINAL:
        px, py = x + dx, y + dy
        if (0 <= px < m.width and 0 <= py < m.height
                and m.original[m.index((px, py))] & (MASK | COLLISION) == 0x200):
            return True
    return False


ICE_DONOR_MAPS = {
    "IcePath_1F": "MAP_ICE_PATH_1F",
    "IcePath_B1F": "MAP_ICE_PATH_B1F",
    "IcePath_B2F": "MAP_ICE_PATH_B2F",
}
ICE_B2F_BOULDERS = ((12, 13), (11, 21), (19, 10), (20, 22))


def donor_ice_layout(heartgold, source, width, height):
    """Read raw donor terrain attributes for one Ice Path floor."""
    headers = (heartgold / "src/data/map_headers.h").read_text()
    numbers = {k: int(v) for k, v in re.findall(
        r"#define (MAP_\w+)\s+(\d+)", (heartgold / "include/constants/maps.h").read_text())}
    header = re.search(r"\[" + source + r"\] = \{(.*?)\},", headers, re.S)[1]
    matrix_name = re.search(r"matrixId = NARC_map_matrix_(.*?)_bin", header)[1]
    matrix = read_matrix(
        (heartgold / f"files/fielddata/mapmatrix/map_matrix/{matrix_name}.bin").read_bytes(),
        numbers[source],
    )
    cells = [(i % matrix.width, i // matrix.width, model)
             for i, model in enumerate(matrix.models)
             if matrix.headers[i] == numbers[source] and model != 0xFFFF]
    x0, y0 = min(c[0] for c in cells), min(c[1] for c in cells)
    land = narc_members((heartgold / "files/a/0/6/5").read_bytes())
    raw = [0x8000] * (width * height)
    for cx, cy, model in cells:
        grid = read_land(land[model])
        ox, oy = (cx - x0) * 32, (cy - y0) * 32
        for row in range(32):
            start = (oy + row) * width + ox
            raw[start:start + 32] = grid[row * 32:row * 32 + 32]
    return raw


def ice_path(s, name, heartgold=None):
    m = s.map
    existing = {divmod(i, m.width)[::-1] for i, word in enumerate(m.blocks)
                if not word & COLLISION and m.attr(word & MASK) & 0xFF == MB_ICE}
    surface = ice_surface(s)
    dry = pattern(s, "paving", "#a9b5b4", "#dce9ec", "#758496")
    if heartgold is not None and name in ICE_DONOR_MAPS:
        raw = donor_ice_layout(heartgold, ICE_DONOR_MAPS[name], m.width, m.height)
        boulders = set(ICE_B2F_BOULDERS) if name == "IcePath_B2F" else set()
        open_ice = {(i % m.width, i // m.width) for i, attr in enumerate(raw)
                    if (attr & 0xFF) == MB_ICE and not (attr & 0x8000)}

        def donor_open(p):
            x, y = p
            if not (0 <= x < m.width and 0 <= y < m.height) or p in boulders:
                return False
            if p in m.warps:
                return True
            attr = raw[y * m.width + x]
            if attr & 0x8000:
                return False
            return (attr & 0xFF) == MB_ICE or not (project_terrain(attr) & COLLISION)

        playable = set(m.warps)
        queue = deque(m.warps)
        while queue:
            x, y = queue.popleft()
            for dx, dy in CARDINAL:
                np = (x + dx, y + dy)
                if np not in playable and donor_open(np):
                    playable.add(np)
                    queue.append(np)

        for point in sorted(playable | open_ice | existing):
            if point in m.occupied or point in m.warps or point in boulders:
                continue
            i = m.index(point)
            if point in open_ice:
                m.blocks[i] &= ~COLLISION
                s.paint(point, surface, behavior=MB_ICE)
            elif s.solid(point) or point in existing:
                m.blocks[i] &= ~COLLISION
                s.paint(point, dry, behavior=0)

        for y in range(m.height):
            for x in range(m.width):
                point = (x, y)
                if point in m.warps or point in m.occupied:
                    continue
                i = y * m.width + x
                if (raw[i] & 0x8000) and not s.solid(point):
                    sides = edge_mask(point, playable.__contains__)
                    wall = ice_ridge(s.image, s.draw.Draw, sides) if sides else s.canvas(1, 1, "#22344b")
                    s.paint(point, wall, solid=True, behavior=0)

        lips = frozenset((0x200, *ICE_LIPS.get(name, ())))
        for y in range(m.height):
            for x in range(m.width):
                point = (x, y)
                if point in playable or point in m.warps or point in m.occupied or point in boulders:
                    continue
                if s.solid(point) and (m.blocks[y * m.width + x] & MASK) in lips:
                    sides = edge_mask(point, playable.__contains__)
                    if sides:
                        s.paint(point, ice_ridge(s.image, s.draw.Draw, sides), behavior=0)

        if name == "IcePath_B2F":
            rock = ice_boulder(dry.copy(), s.draw.Draw)
            for point in ICE_B2F_BOULDERS:
                if point not in m.occupied and point not in m.warps:
                    s.paint(point, rock, solid=True, behavior=0)
        return
    ice, stops = ice_course(ICE_RUNS[name])
    if name == "IcePath_1F":
        ice.update(p for p in rectangle(*ICE_RINK) if p not in stops)
    for point in sorted(ice | stops | existing):
        if point in m.occupied:
            continue
        i = m.index(point)
        if s.solid(point):
            if m.original[i] & MASK not in ICE_MATERIALS[name]:
                if point == (28, 12) and name == "IcePath_1F":
                    raise ValueError("Ice Path slide entry no longer borders the rink")
                continue
            if borders_cave_void(m, point):
                raise ValueError(f"{name}: ice run at {point} would open into cave padding")
            m.blocks[i] &= ~COLLISION
        elif s.metatile(point) == 0x200:
            # The blank space in these banks is outside the playable footprint.
            continue
        sliding = point not in stops
        s.paint(point, surface if sliding else dry, behavior=MB_ICE if sliding else 0)


def roof(s, width, height, colors, *, curved=False):
    image = s.canvas(width, height, (0, 0, 0, 0))
    d = s.draw.Draw(image)
    face, shade, light = colors
    end = image.width - 1
    base = image.height - 4
    shoulders = 14 if curved else 7
    d.polygon(((0, base - 4), (shoulders, 3), (shoulders + 4, 1), (end - shoulders - 4, 1),
               (end - shoulders, 3), (end, base - 4), (end, base), (0, base)),
              fill=face, outline=INK)
    for y in range(8, base - 1, 8):
        taper = max(3, shoulders * (base - y) // base)
        d.line((taper, y, end - taper, y), fill=shade)
        for x in range(8 + (4 if y % 16 else 0), end - 7, 8):
            if taper + 1 < x < end - taper:
                d.line((x, y - 4, x, y), fill=shade)
    d.line((shoulders + 4, 2, end - shoulders - 4, 2), fill=light)
    d.rectangle((0, base - 2, end, base + 2), fill=shade, outline=INK)
    d.line((2, base - 1, end - 2, base - 1), fill=light)
    return image


def crown(s, colors, *, dense=True):
    shade, face, light = colors
    image = s.canvas(2, 2, shade if dense else (0, 0, 0, 0))
    d = s.draw.Draw(image)
    d.rectangle((13, 19, 17, 31), fill=WOOD_DARK)
    for x, y, w, h in ((1, 9, 18, 19), (11, 5, 20, 20), (3, 1, 22, 21)):
        d.ellipse((x, y, x + w - 1, y + h - 1), fill=face, outline=shade)
        d.arc((x + 2, y + 2, x + w - 3, y + h - 4), 195, 295, fill=light, width=2)
    for x, y in ((5, 13), (12, 5), (18, 10), (6, 21), (24, 17)):
        d.line((x, y, x + 2, y - 1), fill=light)
    return image


def bell_gate(s):
    image = s.canvas(4, 4, INK)
    d = s.draw.Draw(image)
    d.rectangle((0, 27, 63, 63), fill=WOOD_DARK)
    d.rectangle((19, 41, 44, 63), fill=INK)
    for x in (4, 49):
        d.rectangle((x, 21, x + 10, 62), fill=WOOD, outline=INK, width=2)
        d.line((x + 3, 26, x + 3, 57), fill=WOOD_LIGHT, width=2)
        d.rectangle((x - 1, 56, x + 11, 63), fill=STONE, outline=SHADOW)
    for x in (19, 41):
        d.line((x, 37, 31, 47), fill=WOOD_LIGHT, width=3)
    d.rectangle((0, 24, 63, 34), fill=WOOD, outline=INK, width=2)
    d.line((3, 28, 60, 28), fill=GOLD)
    image.alpha_composite(roof(s, 4, 2, ("#b86a4b", WOOD_DARK, GOLD)), (0, -6))
    s.stamp(39, 22, image, where=s.supports_fixture)
    leaves = crown(s, ("#614737", "#bc6741", "#e7bb83"))
    mirrored = leaves.transpose(s.image.Transpose.FLIP_LEFT_RIGHT)
    for x in (33, 35, 37, 43, 45):
        s.replace_canopy(x, 22, leaves)
        s.replace_canopy(x, 24, mirrored)


def lantern(s, *, candle=False):
    image = s.canvas(1, 1, INK if candle else MOSS)
    d = s.draw.Draw(image)
    d.ellipse((1, 11, 14, 15), fill=SHADOW)
    d.rectangle((3, 12, 12, 14), fill=STONE, outline=INK)
    d.rectangle((6, 7, 9, 12), fill=STONE_LIGHT, outline=SHADOW)
    d.rectangle((4, 4, 11, 9), fill=GOLD, outline=WOOD_DARK)
    d.line((7, 5, 7, 8), fill=CREAM, width=2)
    d.polygon(((2, 4), (6, 1), (9, 1), (13, 4), (13, 5), (2, 5)),
              fill=STONE_LIGHT, outline=SHADOW)
    if candle:
        d.line((5, 11, 10, 11), fill=GOLD)
    return image


def violet(s):
    for x, y, width in ((38, 0, 3), (37, 1, 5), (37, 2, 5)):
        s.stamp(x, y, roof(s, width, 1, PAGODA_EAVES), over=True, where=s.supports_fixture)
    deck = pattern(s, "paving", "#b5b4a1", GLINT, "#7b8990")
    for y in (*range(10, 15), *range(21, 26)):
        for x in (38, 39, 40):
            if not s.solid((x, y)) and not s.wet((x, y)):
                s.paint((x, y), deck)
    lamp = lantern(s)
    for x, y in product((37, 41), (7, 15, 26)):
        s.paint((x, y), lamp, where=s.supports_fixture)


def reef_rock(s):
    image = s.canvas(1, 1)
    d = s.draw.Draw(image)
    d.ellipse((0, 9, 15, 15), fill="#6a92c3")
    d.polygon(((0, 12), (2, 5), (7, 2), (12, 4), (15, 10), (12, 14), (3, 14)),
              fill=STONE, outline=SHADOW)
    d.polygon(((2, 9), (4, 5), (8, 3), (12, 5), (13, 8), (7, 7)), fill=CREAM)
    d.line((1, 13, 6, 14, 12, 14, 15, 12), fill=GLINT)
    return image


def shore(s, edges):
    image = s.canvas(1, 1, "#e8d7a7")
    d = s.draw.Draw(image)
    for x, y in ((2, 4), (7, 10), (13, 2), (2, 13)):
        d.line((x, y, x + 1, y), fill="#c6a579")
    for direction, box, line in (
        (NORTH, (0, 0, 15, 2), (0, 3, 15, 3)),
        (EAST, (13, 0, 15, 15), (12, 0, 12, 15)),
        (SOUTH, (0, 13, 15, 15), (0, 12, 15, 12)),
        (WEST, (0, 0, 2, 15), (3, 0, 3, 15)),
    ):
        if edges & direction:
            d.rectangle(box, fill="#c2afa0")
            d.line(line, fill=GLINT)
    return image


def whirl_islands(s):
    rock = reef_rock(s)
    sand = shore(s, 0)

    def bare_rock(point):
        return s.supports_fixture(point) and s.metatile(point) not in STANDARD_CANOPY

    for x, y in ((16, 21), (19, 50), (45, 20), (49, 52)):
        for px, py in rectangle(x - 4, y - 6, x + 5, y + 3):
            point = px, py
            if point in s.map.occupied or abs(px - x) <= 2 and y - 4 <= py <= y:
                continue
            if bare_rock(point) and edge_mask(point, s.wet):
                s.paint(point, rock, water=True)
            elif not s.solid(point) and not s.wet(point):
                s.paint(point, sand)
        # A low chalk headland frames the currently closed cave.
        headland = s.canvas(4, 4, "#d0bd9b")
        d = s.draw.Draw(headland)
        d.polygon(((0, 52), (4, 26), (10, 16), (21, 12), (31, 5), (49, 9),
                   (61, 21), (63, 53), (55, 62), (8, 62)),
                  fill="#aa9b90", outline=SHADOW, width=2)
        d.line((3, 37, 10, 21, 23, 16, 32, 9, 48, 13, 60, 25), fill=CREAM, width=3)
        d.line((5, 47, 21, 38, 38, 39, 55, 33, 61, 39), fill=STONE, width=2)
        d.line((11, 33, 18, 30, 28, 29, 34, 24, 45, 25), fill=GLINT, width=2)
        d.polygon(((16, 62), (18, 48), (22, 43), (30, 42), (35, 49), (37, 62)),
                  fill=INK, outline=STONE_LIGHT, width=2)
        for sx, sy in ((17, 58), (23, 55), (29, 57), (34, 55)):
            d.ellipse((sx, sy, sx + 5, sy + 4), fill=STONE, outline=SHADOW)
        s.stamp(x - 1, y - 3, headland, where=bare_rock)


def cianwood(s):
    beach = {}
    for point in rectangle(18, 28, 30, 44):
        if point in s.map.occupied or s.solid(point) or s.metatile(point) != 0x074:
            continue
        edges = edge_mask(point, s.wet)
        if edges not in beach:
            beach[edges] = shore(s, edges)
        s.paint(point, beach[edges])
    for y in (30, 38):
        s.stamp(20, y, roof(s, 3, 2, ("#526da9", "#2f496e", "#8fbfc7")),
                ground=0x074, where=s.supports_fixture)
    rack = s.canvas(1, 1)
    d = s.draw.Draw(rack)
    d.rectangle((1, 10, 14, 14), fill="#c6a579")
    for x in (2, 12):
        d.rectangle((x, 5, x + 1, 13), fill=WOOD_DARK)
    for y in (4, 7):
        d.rectangle((1, y, 14, y + 1), fill=WOOD, outline=WOOD_DARK)
    d.line((1, 4, 14, 4), fill=WOOD_LIGHT)
    d.rectangle((6, 6, 9, 10), fill=GLASS)
    for y in (33, 36, 39):
        point = 24, y
        if (s.map.original[s.map.index(point)] & MASK == 0x074
                and point not in s.map.occupied and not s.solid(point)):
            s.paint(point, rack, over=True)
    for y in (31, 38, 40):
        s.paint((31, y), reef_rock(s), water=True, where=s.supports_fixture)


def ilex(s):
    shade = crown(s, ("#344d39", "#4d7850", "#78a35c"))
    for x in (12, 14, 16, 18, 20):
        s.replace_canopy(x, 49, shade)
    for x, y in product((19, 21), (51, 53)):
        s.replace_canopy(x, y, shade)
    s.stamp(15, 53, roof(s, 3, 2, ("#b46c42", "#754b3c", "#e6b374")),
            over=True, where=s.supports_fixture)


def goldenrod(s):
    metal = roof(s, 5, 2, ("#78939c", "#465768", "#b8d3d5"), curved=True)
    s.stamp(58, 24, metal, ground=0x071, where=s.supports_fixture)
    brick = pattern(s, "paving", "#ae785d", "#d7a882", "#82594b")
    for point in rectangle(56, 30, 62, 32):
        if not s.solid(point) and s.metatile(point) in (0x184, 0x194, 0x197):
            s.paint(point, brick)
    tower = s.canvas(5, 5)
    d = s.draw.Draw(tower)
    d.polygon(((0, 79), (0, 26), (10, 15), (69, 15), (79, 26), (79, 79)),
              fill="#476d82", outline=INK)
    for y in (28, 44, 60):
        for x in range(8, 72, 8):
            d.rectangle((x, y, x + 6, y + 13), fill=GLASS_DARK)
            d.line((x + 1, y + 1, x + 1, y + 12), fill=GLASS)
            d.line((x + 2, y + 8, x + 5, y + 4), fill=STONE_LIGHT)
        d.line((5, y + 14, 74, y + 14), fill=INK)
    d.line((3, 27, 11, 18, 68, 18, 76, 27), fill=GLINT, width=2)
    d.line((3, 77, 76, 77), fill=GLINT, width=2)
    d.line((39, 2, 39, 15), fill=INK, width=3)
    d.line((27, 5, 34, 8, 45, 8, 52, 5), fill=STONE_LIGHT, width=2)
    d.line((33, 11, 45, 11), fill=STONE, width=2)
    d.point((39, 1), fill=GOLD)
    s.stamp(52, 22, tower, ground=0x071, where=s.supports_fixture)
    # Clear the stock mast from the paving above the new silhouette.
    for point in rectangle(53, 20, 55, 21):
        if point not in s.seam_cells and s.supports_fixture(point):
            s.map.put(point, 0x071)
            s.changed.add(point)


def guardian(s):
    image = s.canvas(1, 1, "#293952")
    d = s.draw.Draw(image)
    d.polygon(((2, 12), (4, 9), (5, 4), (9, 1), (10, 4), (14, 6),
               (12, 9), (9, 8), (8, 11), (12, 12), (13, 14), (3, 14)),
              fill="#5b83aa", outline=INK)
    d.line((3, 12, 5, 9, 6, 5, 9, 3), fill="#91bdd0")
    d.point((10, 6), fill=GOLD)
    d.line((2, 15, 13, 15), fill=STONE)
    return image


def dragon_shrine(s):
    dark_boards = pattern(s, "plank", WOOD_DARK, WOOD, INK)
    for x, y in product((4, 8), range(9, 17)):
        if not s.solid((x, y)) and (x, y) not in s.map.occupied:
            s.paint((x, y), dark_boards)
    dragon = guardian(s)
    for y in (9, 16):
        for x, image in ((4, dragon), (8, dragon.transpose(s.image.Transpose.FLIP_LEFT_RIGHT))):
            s.paint((x, y), image, where=s.supports_fixture)
    for x in (3, 9):
        s.paint((x, 8), lantern(s, candle=True), where=s.supports_fixture)


def entrance_mat(s, point):
    if s.map.attr(s.metatile(point)) & 0xFF != 0x61 or point not in s.map.warps:
        raise ValueError(f"{s.map.event_path}: expected a threshold warp at {point}")
    image = s.backing(point)
    d = s.draw.Draw(image)
    d.rectangle((0, 7, 15, 13), fill=INK)
    d.rectangle((1, 8, 14, 12), fill=GLASS_DARK)
    d.line((1, 8, 14, 8), fill=GLINT)
    for x in (2, 5, 8, 11, 14):
        d.line((x, 10, x, 12), fill=GLASS)
    s.paint(point, image)


def mahogany(s):
    s.stamp(15, 10, roof(s, 4, 2, ("#ab5548", "#673d41", "#e2a36e")),
            ground=0x07B, where=s.supports_fixture)
    facade = pattern(s, "plank", WOOD_DARK, WOOD, INK)
    for point in ((15, 13), (17, 13), (18, 13)):
        s.paint(point, facade, where=s.supports_fixture)
    door = facade.copy()
    d = s.draw.Draw(door)
    d.rectangle((1, 0, 14, 15), fill=INK, outline=STONE)
    d.rectangle((3, 2, 12, 13), fill=GLASS_DARK)
    d.line((4, 3, 4, 11), fill=GLASS, width=2)
    d.point((11, 8), fill=GOLD)
    d.line((1, 15, 14, 15), fill=STONE_LIGHT)
    s.paint((16, 13), door, where=s.supports_fixture)
    image = crown(s, ("#344d39", "#4d7850", "#78a35c"), dense=False)
    d = s.draw.Draw(image)
    d.line((15, 1, 15, 19), fill=INK, width=2)
    d.line((7, 4, 23, 4), fill=STONE_LIGHT)
    d.line((11, 8, 19, 8), fill=STONE)
    s.stamp(19, 12, image, over=True, where=s.supports_fixture)


def olivine(s):
    stone = pattern(s, "paving", "#8faab0", "#c5d5cd", "#51647d")
    blue = pattern(s, "plank", "#486989", "#769bb3", "#2f496e")
    for y in range(32, 39):
        for x in range(43, 48):
            if (x, y) == (45, 38):
                continue
            s.paint((x, y), blue if x in (43, 47) or y == 36 else stone, where=s.supports_fixture)
    door = stone.copy()
    d = s.draw.Draw(door)
    arch = ((0, 15), (0, 7), (3, 2), (7, 0), (8, 0), (12, 2), (15, 7), (15, 15))
    d.polygon(arch, fill=INK, outline=STONE_LIGHT)
    d.rectangle((2, 7, 6, 14), fill=GLASS_DARK)
    d.rectangle((9, 7, 13, 14), fill=GLASS_DARK)
    d.point((5, 11), fill=GOLD)
    d.point((10, 11), fill=GOLD)
    d.line((1, 15, 14, 15), fill=GOLD)
    s.paint((45, 38), door, where=s.supports_fixture)
    cupola = s.canvas(5, 3)
    d = s.draw.Draw(cupola)
    d.line((39, 1, 39, 8), fill=INK, width=3)
    d.point((39, 1), fill=GOLD)
    d.polygon(((9, 22), (17, 14), (32, 8), (47, 8), (62, 14), (70, 22)),
              fill=GLASS_DARK, outline=INK)
    d.line((13, 20, 20, 15, 33, 10, 46, 10, 60, 16), fill=GLINT, width=2)
    d.rectangle((13, 22, 66, 40), fill=INK)
    for x in (16, 28, 40, 52):
        d.rectangle((x, 24, x + 10, 36), fill=GLASS_DARK)
        d.line((x + 3, 25, x + 3, 35), fill=GOLD, width=2)
        d.line((x + 4, 26, x + 4, 32), fill=CREAM)
    d.polygon(((9, 39), (70, 39), (79, 45), (79, 47), (0, 47), (0, 45)),
              fill=GLASS_DARK, outline=INK)
    d.line((2, 45, 77, 45), fill=GLINT, width=2)
    s.stamp(43, 29, cupola, ground=0x07B, where=s.supports_fixture)
    s.stamp(21, 48, roof(s, 5, 2, ("#526da9", "#2f496e", "#84c4d2")),
            over=True, where=s.supports_fixture)
    for x in (17, 28):
        for point in rectangle(x, 49, x + 1, 51):
            if s.supports_fixture(point):
                image = s.backing(point)
                s.draw.Draw(image).line((3, 10, 10, 3), fill=GLINT)
                s.paint(point, image, water=True)


def alph(s, x, y, *, east=False):
    def gate_surface(point):
        # A background sign can share the facade without changing its script.
        return s.solid(point) and point not in s.map.warps

    s.stamp(x, y, roof(s, 3, 1, ("#5c7975", SHADOW, "#b2b18c")),
            ground=0x07B, where=s.supports_fixture)
    jamb = s.canvas(1, 1, SHADOW)
    d = s.draw.Draw(jamb)
    d.rectangle((0, 0, 14, 14), fill=STONE, outline=INK)
    d.line((2, 2, 2, 13), fill=STONE_LIGHT, width=2)
    d.polygon(((6, 5), (10, 3), (12, 8), (9, 11), (6, 9)), fill=WOOD_DARK)
    d.line((6, 5, 10, 3, 12, 8), fill=CREAM)
    s.paint((x, y + 1), jamb, where=s.supports_fixture)
    s.paint((x + 2, y + 1), jamb.transpose(s.image.Transpose.FLIP_LEFT_RIGHT),
            where=s.supports_fixture)
    hatch = pattern(s, "plank", WOOD_DARK, WOOD, INK)
    s.paint((x + 1, y + 1), hatch, where=gate_surface if east else s.supports_fixture)
    if east:
        s.paint((x, y + 2), s.original(0x07B), where=gate_surface)
        sill = s.original(0x07B).copy()
        d = s.draw.Draw(sill)
        d.rectangle((0, 0, 15, 4), fill=STONE, outline=SHADOW)
        d.line((1, 1, 14, 1), fill=STONE_LIGHT)
        s.paint((x + 1, y + 2), sill, where=gate_surface)


def retaining_face(s, *, snow=False):
    stone = ("#60788f", "#89a2b3", "#c5dbe2") if snow else (SHADOW, STONE, STONE_LIGHT)
    return pattern(s, "paving", stone[1], stone[2], stone[0])


def summit(s):
    ledge = retaining_face(s, snow=True)
    d = s.draw.Draw(ledge)
    d.line((0, 1, 3, 0, 11, 0, 15, 1), fill="#f6f9ee", width=3)
    for y, start, end in ((8, 3, 16), (9, 3, 16), (12, 3, 16)):
        for x in range(start, end + 1):
            s.paint((x, y), ledge, where=s.supports_fixture)
    stair = pattern(s, "paving", "#a8c0ce", "#f6f9ee", "#60788f")
    for point in ((10, 8), (10, 10)):
        if not s.solid(point) and point not in s.map.occupied:
            s.paint(point, stair)
    # Keep the face and its field-move trigger between the two stair landings.
    climb = ledge.copy()
    d = s.draw.Draw(climb)
    d.line((6, 15, 6, 8, 9, 8, 9, 0), fill=SHADOW, width=4)
    for x, y in ((5, 12), (6, 8), (8, 4), (8, 1)):
        d.line((x - 1, y, x + 3, y), fill=GLINT, width=2)
    s.paint((10, 9), climb, where=s.supports_fixture)


def fountain(s):
    rim = s.canvas(1, 1, "#547695")
    d = s.draw.Draw(rim)
    d.rectangle((0, 1, 15, 6), fill=STONE, outline=SHADOW)
    d.line((0, 2, 15, 2), fill=CREAM, width=2)
    d.line((0, 0, 15, 0), fill=GLINT)
    d.line((0, 7, 15, 7), fill="#82bcc5")
    d.arc((2, 8, 13, 15), 15, 155, fill="#82bcc5")
    vertical = rim.transpose(s.image.Transpose.ROTATE_90)
    for point in rectangle(45, 26, 57, 38):
        if not s.supports_fixture(point):
            continue
        x, y = point
        if y in (26, 38):
            s.paint(point, rim if y == 26 else rim.transpose(s.image.Transpose.FLIP_TOP_BOTTOM))
        elif x in (45, 46, 47, 54, 55, 56, 57) and edge_mask(point, s.wet):
            s.paint(point, vertical if x > 51 else vertical.transpose(s.image.Transpose.FLIP_LEFT_RIGHT))
    mist = s.canvas(1, 1)
    d = s.draw.Draw(mist)
    d.arc((0, 2, 15, 14), 13, 167, fill=GLINT)
    d.arc((2, 1, 12, 11), 193, 340, fill="#b9dddc")
    d.point((7, 4), fill=CREAM)
    for point in ((49, 31), (53, 31), (49, 33), (53, 33)):
        if s.wet(point) and not s.solid(point):
            s.paint(point, mist, water=True)


def lake(s):
    ripple = s.canvas(1, 1)
    d = s.draw.Draw(ripple)
    d.line((0, 8, 5, 8, 8, 6, 12, 6, 15, 4), fill="#365b88", width=3)
    d.line((1, 2, 5, 2, 8, 0, 15, 0), fill="#365b88", width=2)
    d.line((0, 14, 5, 14, 9, 11, 15, 11), fill="#527eab", width=2)
    d.line((7, 12, 10, 12, 13, 10, 15, 10), fill="#679bb4")
    edge = s.canvas(1, 1)
    d = s.draw.Draw(edge)
    d.line((0, 13, 5, 12, 10, 13, 15, 12), fill=MOSS, width=2)
    d.line((0, 11, 5, 10, 10, 11, 15, 10), fill="#a5bb98")
    for point in product(range(s.map.width), range(s.map.height)):
        if s.solid(point) or not s.wet(point):
            continue
        if s.metatile(point) == 1:
            s.paint(point, ripple, water=True)
        elif edge_mask(point, s.wet) == NORTH | EAST | WEST:
            s.paint(point, edge, water=True)


def blackthorn(s):
    s.stamp(25, 18, roof(s, 6, 2, ("#985645", "#603d3e", "#d89969")),
            ground=0x074, where=s.supports_fixture)
    ledge = retaining_face(s)
    for point in (*rectangle(25, 22, 31, 23), (26, 25)):
        if point[1] == 22 and 26 <= point[0] <= 30:
            continue
        s.paint(point, ledge, where=s.supports_fixture)


def azalea(s):
    s.stamp(14, 2, roof(s, 4, 2, ("#b77d45", "#72503e", "#edbc74")),
            ground=0x07B, where=s.supports_fixture)
    pile = s.canvas(1, 1)
    d = s.draw.Draw(pile)
    for x, y in ((1, 8), (6, 8), (4, 4)):
        d.rectangle((x, y, x + 6, y + 4), fill=WOOD_DARK)
        d.ellipse((x + 3, y, x + 7, y + 4), fill=WOOD_LIGHT, outline=WOOD)
        d.point((x + 5, y + 2), fill=CREAM)
    s.paint((14, 6), pile, over=True, where=s.supports_fixture)


def sprout_pillar(s):
    image = s.canvas(3, 3, WOOD_DARK)
    d = s.draw.Draw(image)
    d.rectangle((0, 0, 47, 47), fill=INK)
    for x in range(1, 47, 6):
        d.line((x, 39, x, 46), fill=WOOD)
    d.polygon(((3, 34), (11, 28), (36, 28), (44, 34), (44, 44), (3, 44)),
              fill=WOOD_DARK, outline=INK, width=2)
    d.rectangle((12, 2, 35, 36), fill=WOOD, outline=INK, width=2)
    d.rectangle((15, 3, 18, 35), fill=WOOD_LIGHT)
    d.line((32, 5, 32, 33), fill=WOOD_DARK, width=3)
    for y in (8, 29, 38):
        d.rectangle((8, y, 39, y + 3), fill=WOOD_DARK, outline=INK)
        d.line((10, y + 1, 37, y + 1), fill=GOLD)
    s.stamp(14, 17, image, where=s.supports_fixture)
    for x in (9, 15, 21):
        if s.metatile((x, 7)) == 0x201:
            s.paint((x, 7), lantern(s, candle=True), where=s.supports_fixture)


def gym(s):
    plinth = lantern(s, candle=True)
    trim = pattern(s, "paving", "#2b344b", "#616478", INK)
    for point in rectangle(11, 35, 21, 53):
        if s.metatile(point) in (0x201, 0x202, 0x204):
            s.paint(point, trim, where=s.supports_fixture)
    for x, y in ((13, 51), (19, 51), (14, 49), (18, 49)):
        s.paint((x, y), plinth, where=s.supports_fixture)


def elm(s):
    s.stamp(11, 4, roof(s, 3, 3, ("#57805c", "#395b4d", "#abbd84")),
            ground=0x07B, where=s.supports_fixture)
    sign = s.backing((13, 8))
    d = s.draw.Draw(sign)
    d.rectangle((2, 5, 13, 12), fill=CREAM, outline=WOOD_DARK)
    d.line((5, 8, 10, 8), fill=GLASS_DARK)
    s.paint((13, 8), sign, where=s.supports_fixture)


def flowers(s):
    m = s.map
    flower = next(number for number, refs in enumerate(m.primary.cells)
                  if m.attr(number) & 0xFF == 0 and any(508 <= ref & MASK <= 511 for ref in refs))
    for point in ((54, 8), (54, 9), (54, 10), (54, 11), (54, 12), (54, 13)):
        if (point not in s.seam_cells and point not in m.occupied and not s.solid(point)
                and s.metatile(point) in (0x075, 0x07B, 0x200)):
            m.put(point, flower)
            s.changed.add(point)


def dress_fidelity(maps, Image, ImageDraw, render, put, heartgold=None):
    add_palettes(maps, {"VioletCity": ("pagoda",)}, {"pagoda": PAGODA_PALETTE})
    by_id = {m.events["id"]: m for m in maps.values()}
    report = {}

    def scene(finding, name, decorate, *, shared=False):
        m = maps[name]

        def paint(m, point, image, *, common=False, **options):
            put(m, point, image, common=common or shared, reuse_flips=True, **options)

        # Shared stamps use the same primary indices and palette on both
        # sides of a connection. Route 32's stone gate sits in this margin.
        protected = set() if shared else seam_cells(m, by_id)
        s = FidelityScene(m, Image, ImageDraw, paint, lambda n: render(m, n), protected)
        decorate(s)
        if not s.changed:
            raise ValueError(f"{finding}: no staging changes for {name}")
        report.setdefault(finding, {})[name] = len(s.changed)

    for name in ICE_RUNS:
        scene("JF-01", name, lambda s, floor=name: ice_path(s, floor, heartgold=heartgold))
    for finding, name, decorate, shared in (
        ("JF-02", "Route41", whirl_islands, False),
        ("JF-03", "EcruteakCity", bell_gate, False),
        ("JF-04", "VioletCity", violet, False),
        ("JF-05", "CianwoodCity", cianwood, False),
        ("JF-06", "IlexForest", ilex, True),
        ("JF-07", "GoldenrodCity", goldenrod, False),
        ("JF-08", "DragonsDen_Shrine", dragon_shrine, False),
        ("JF-11", "MahoganyTown", mahogany, False),
        ("JF-12", "OlivineCity", olivine, False),
        ("JF-13", "Route32", lambda s: alph(s, 5, 4, east=True), True),
        ("JF-13", "Route36", lambda s: alph(s, 77, 27), True),
        ("JF-14", "MtSilverSummit", summit, False),
        ("JF-15", "NationalPark", fountain, False),
        ("JF-16", "LakeOfRage", lake, False),
        ("JF-17", "BlackthornCity", blackthorn, False),
        ("JF-18", "AzaleaTown", azalea, False),
        ("JF-20", "EcruteakCity_Gym", gym, False),
        ("JF-21", "NewBarkTown", elm, False),
        ("JF-22", "CherrygroveCity", flowers, False),
    ):
        scene(finding, name, decorate, shared=shared)
    for name, point in EXIT_MATS.items():
        scene("JF-10", name, lambda s: entrance_mat(s, point))
    for floor in range(1, 4):
        scene("JF-19", f"SproutTower_{floor}F", sprout_pillar)
    return report
