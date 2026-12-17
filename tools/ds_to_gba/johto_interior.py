"""Dress the existing room footprints with native Emerald interiors."""

from collections import deque
from dataclasses import dataclass, replace

from .johto import CENTER_PC, EXTERIORS, interior_behavior, map_id
from .johto_exterior import CARDINAL, neighbors
from .johto_gameplay import OBJECTS
from .tilesets import Metatile


@dataclass(frozen=True)
class Room:
    source: str
    floor: int
    wall: tuple[int, int]
    feature: tuple[int, int]
    style: str = ''


EXTERIOR_IDS = {map_id(name) for name in EXTERIORS}
CENTER_RED = ((213, 73, 65), (136, 67, 68), (255, 241, 204))


ROOMS = {
    'Home': Room('brendans_mays_house', 0x201, (0x209, 0x212), (0x254, 0x25C), 'cedar'),
    'Lab': Room('lab', 0x202, (0x208, 0x211), (0x219, 0x235)),
    'Center': Room('pokemon_center', 0x202, (0x20B, 0x213), (0x20E, 0x216)),
    'Link': Room('cable_club', 0x202, (0x235, 0x245), (0x235, 0x245)),
    'Mart': Room('shop', 0x202, (0x211, 0x223), (0x211, 0x223)),
    'Gate': Room('pokemon_school', 0x202, (0x209, 0x219), (0x211, 0x219)),
    'School': Room('pokemon_school', 0x203, (0x209, 0x219), (0x228, 0x229)),
    'Gym': Room('petalburg_gym', 0x201, (0x203, 0x218), (0x21C, 0x230)),
    'Tower': Room('petalburg_gym', 0x201, (0x203, 0x218), (0x20C, 0x21B), 'cedar'),
}


def room_kind(name):
    if name.startswith('SproutTower'):
        return 'Tower'
    for suffix, kind in (('_ElmsLab', 'Lab'), ('_PokemonCenter_1F', 'Center'),
                         ('_PokemonCenter_2F', 'Link'), ('_Mart', 'Mart'),
                         ('_Gatehouse', 'Gate'), ('_School', 'School'), ('_Gym', 'Gym')):
        if name.endswith(suffix):
            return kind
    return 'Home'


def room_floor(open_tiles, entrances):
    """Find the complete walkable components of all warp and booth entrances."""
    floor = set(entrances) & open_tiles
    queue = deque(sorted(floor))
    while queue:
        for point in neighbors(*queue.popleft()):
            if point in open_tiles and point not in floor:
                floor.add(point)
                queue.append(point)
    return floor


def north_walls(terrain, floor, kind, name):
    """Return solid wall courses along the first visible floor in each column."""
    fixed = {
        'Lab': (1, 12, 2), 'Gym': (8, 22, 2), 'Link': (2, 15, 4),
        'Center': (1, 14, 4),
        'School': (2, 15, 1),
        'NewBarkTown_PlayersHouse_1F': (1, 11, 1),
        'NewBarkTown_PlayersHouse_2F': (1, 11, 2),
        'SproutTower_1F': (5, 25, 6),
        'SproutTower_2F': (5, 25, 6),
        'SproutTower_3F': (10, 21, 6),
    }
    frontage = fixed.get(name, fixed.get(kind))
    if frontage:
        left, right, y = frontage
        return {(x, y + course): course for x in range(left, right + 1) for course in (0, 1)
                if terrain.get((x, y + course)) == 7 or
                (kind in ('Link', 'Center') and (x, y + course) not in floor)}

    first_floor = {}
    for x, y in sorted(floor, key=lambda point: point[1]):
        first_floor.setdefault(x, y)
    return {(x, y - 2 + course): course for x, y in first_floor.items()
            for course in (0, 1) if terrain.get((x, y - 2 + course)) == 7
            and terrain.get((x, y - 1)) == 7}


def colored_overlay(art, base, paint, colors, behavior=0):
    """Stamp a 16×16 floor mark or trim over unscaled native floorboards."""
    palette = ((0, 0, 0), *colors) + ((0, 0, 0),) * (15 - len(colors))
    upper = tuple(art.secondary.tile(bytes(paint(x + dx, y + dy) for y in range(8)
                                           for x in range(8)), palette)
                  for dy, dx in ((0, 0), (0, 8), (8, 0), (8, 8)))
    return art.register(Metatile(base.tiles[:4] + upper, behavior, layer_type=1))


def center_emblem(art, base, column, row):
    def paint(x, y):
        dx, dy = 2 * (x + 16 * column) - 47, 2 * (y + 16 * row) - 47
        distance = dx * dx + dy * dy
        if distance > 37 ** 2:
            return 0
        if distance > 33 ** 2 or abs(dy) <= 3:
            return 2 if distance > 8 ** 2 else 3
        if dx * dx + dy * dy <= 8 ** 2:
            return 3
        return 1 if dy < 0 else 3

    return colored_overlay(art, base, paint, CENTER_RED)


def furniture(m, kind, terrain, corners):
    """Decorate only existing solid footprints, apart from the scripted PC signpost."""
    name = m['name']
    stamps = {}

    def stamp(x, y, *rows):
        """Place complete native furnishings on their existing donor footprints."""
        stamps.update({(x + dx, y + dy): number for dy, row in enumerate(rows)
                       for dx, number in enumerate(row)})

    if kind == 'Lab':
        stamp(1, 8, (0x22C, 0x22D), (0x234, 0x235))
        stamp(7, 4, (0x233, 0x234, 0x235))
        stamp(7, 8, (0x293, 0x294, 0x295), (0x29B, 0x29C, 0x29D))
        stamp(10, 8, (0x22C, 0x22D, 0x22C, 0x22D), (0x234, 0x235, 0x234, 0x235))
        stamp(7, 10, (0x23F, 0x23F, 0x23F, 0x23F, 0x23F, 0x23F))
    elif kind == 'Center':
        stamp(6, 10, (0x222, 0x223), (0x22A, 0x22B))
        stamp(5, 12, (0x258, 0x221, 0x221, 0x205, 0x221, 0x221, 0x259))
        stamps[CENTER_PC] = 0x004
        stamps[5, 11] = 0x211
        # A narrow row of individual seats and end planters occupies the
        # existing divider without reading as a wall strip across the floor.
        for y, number in enumerate((0x211, 0x234, 0x226, 0x234, 0x226, 0x234, 0x211), 8):
            stamps[3, y] = number
    elif kind == 'Link':
        for x in (4, 8, 12):
            stamp(x - 1, 5, (0x2C8, 0x2C9, 0x2CA))
        stamp(2, 8, (0x2B4, 0x2B5), (0x2BC, 0x2BD))
        stamps[4, 11] = 0x227
        stamps[12, 11] = 0x227
    elif kind == 'Mart':
        stamp(1, 7, (0x241, 0x242, 0x242))
        stamp(3, 4, (0x225,), (0x22D,))
        for x, y in ((6, 6), (9, 6), (8, 9)):
            stamp(x, y, (0x22B, 0x22C), (0x233, 0x234))
    elif kind == 'School':
        stamp(4, 2, (0x228, 0x229, 0x22A, 0x22B))
        for x, y in ((5, 4), (3, 6), (7, 6), (3, 8), (7, 8)):
            stamp(x, y, (0x214, 0x215, 0x216))
    elif kind == 'Gate':
        stamps = {(x, 5): 0x224 if x == 4 else 0x225 for x in range(4, 8)}
    elif kind == 'Gym':
        stamps = {(12, 25): 0x21E, (18, 25): 0x21E, (12, 26): 0x226, (18, 26): 0x226}
    elif kind == 'Tower':
        stamps = {}
    elif name.endswith('PlayersHouse_2F'):
        stamp(7, 4, (0x004, 0x23C, 0x002))
        stamps[2, 8] = 0x258
        stamps[2, 10] = 0x25F
    elif name.endswith('PlayersHouse_1F'):
        stamp(7, 7, (0x21A, 0x21B), (0x222, 0x223))
        # Fill the recess between the base of the back wall and the TV.
        stamp(5, 3, (0x204, 0x205, 0x205, 0x205, 0x205, 0x205, 0x207))
        stamps[7, 5] = 0x201
        stamps[7, 4] = 0x002
        stamps[8, 5] = 0x23C
    else:
        stamps = {point: (0x25F if point[0] % 3 == 0 else 0x23C) for point in corners}
    return {p: cell for p, cell in stamps.items() if terrain.get(p) == 7}


def gym_chasm(point, semantic):
    x, y = point
    return semantic == 7 and 8 <= x <= 22 and 4 <= y <= 23


def exit_mat(art, base, behavior):
    def paint(px, py):
        if not (1 <= px <= 14 and 3 <= py <= 12):
            return 0
        return 2 if px in (1, 14) or py in (3, 12) else 1

    return colored_overlay(art, base, paint, CENTER_RED, behavior)


def gym_walkway(art, base, point, behavior, chasm):
    x, y = point
    rail = {(dx, dy) for dx, dy in CARDINAL if (x + dx, y + dy) in chasm}
    if not rail:
        return art.register(replace(base, behavior=behavior, layer_type=1))

    def edge(px, py):
        for delta, position in (((-1, 0), px), ((1, 0), 15 - px),
                                ((0, -1), py), ((0, 1), 15 - py)):
            if delta in rail and position < 3:
                return 2 if position == 0 else 1
        return 0

    return colored_overlay(art, base, edge, ((240, 232, 194), (138, 115, 101)), behavior)


def walkable_metatile(art, kind, point, behavior, destination, chasm):
    room = ROOMS[kind]
    base = art.art(room.floor, room.source, room.style)
    x, y = point
    if destination in EXTERIOR_IDS:
        return exit_mat(art, base, behavior)
    if destination is not None:
        return art.cell(0x211, 'brendans_mays_house', behavior=behavior, style=room.style, covered=True)
    if kind == 'Center' and 7 <= x <= 9 and 15 <= y <= 17:
        return center_emblem(art, base, x - 7, y - 15)
    if kind == 'Gym':
        return gym_walkway(art, base, point, behavior, chasm)
    return art.register(replace(base, behavior=behavior, layer_type=1))


def render_interior(m, kind, art, pillar=None):
    room = ROOMS[kind]
    width = m['width']
    terrain = {(i % width, i // width): block & 1023 for i, block in enumerate(m['blocks'])}
    warp_destinations = {(w['x'], w['y']): w['dest_map'] for w in m['warps']}
    open_tiles = {(i % width, i // width) for i, block in enumerate(m['blocks']) if not block & 0xC00}
    entrances = set(warp_destinations)
    entrances.update((x, y) for x, y, _, _ in OBJECTS.get(m['name'], ()))
    floor = room_floor(open_tiles, entrances)
    walls = north_walls(terrain, floor, kind, m['name'])
    chasm = {p for p, tile in terrain.items() if kind == 'Gym' and gym_chasm(p, tile)}
    # Solids inside the room envelope can be benches, platforms or equipment.
    spans = {}
    for x, y in sorted(floor):
        first, last = spans.get(y, (x, x))
        spans[y] = min(x, first), max(x, last)
    room_solids = {p for p, tile in terrain.items() if tile == 7 and p[1] in spans
                   and spans[p[1]][0] < p[0] < spans[p[1]][1]}
    corners = {p for p in room_solids if any(n in floor for n in neighbors(*p))}
    fixtures = furniture(m, kind, terrain, corners)
    art_floor = art.art(room.floor, room.source, room.style)
    blank = art.primary.cells[art.black].tiles[0]

    def cell(number, *, behavior=0, source=room.source):
        return art.cell(number, source, behavior=behavior, style=room.style, covered=True)

    # The donor bedroom has a two-cell bed footprint. Trim the native
    # three-cell bed's outer floor quadrants, leaving all of its bedding.
    bed = {}
    if m['name'].endswith('PlayersHouse_2F'):
        for y, start in ((9, 0x283), (10, 0x28B)):
            halves = [art.art(start + i, room.source, room.style).tiles for i in range(3)]
            for x in range(2):
                refs = tuple(halves[x + offset][layer + row + side]
                             for layer in (0, 4) for row in (0, 2)
                             for offset, side in ((0, 1), (1, 0)))
                bed[10 + x, y] = art.register(Metatile(refs, layer_type=1))

    air = colored_overlay(art, art_floor, lambda px, py: 1, ((53, 73, 140),)) if chasm else None

    for (x, y), tile in terrain.items():
        point = (x, y)
        behavior = interior_behavior(m['name'], point, tile)
        if point in floor:
            yield walkable_metatile(art, kind, point, behavior, warp_destinations.get(point), chasm)
        elif pillar is not None and tile == 7 and 14 <= x <= 16 and 17 <= y <= 19:
            yield pillar[(y - 17) * 3 + x - 14]
        elif point in bed and tile == 7:
            yield bed[point]
        elif point in fixtures:
            source = 'rustboro_gym' if kind == 'Gym' else room.source
            yield cell(fixtures[point], behavior=behavior, source=source)
        elif point in walls:
            # Special frontages must be continuous even when the floor recesses.
            pair = room.feature if kind not in ('Center', 'Link', 'Tower') and x % 5 == 2 else room.wall
            yield cell(pair[walls[point]], behavior=behavior)
        elif point in chasm:
            yield air
        elif tile == 7 and kind in ('Center', 'Link') and (
                point in room_solids or kind == 'Center' and 4 <= x <= 12 and 8 <= y <= 12):
            # Close solid runs behind the nurse and the cable attendants with
            # continuous native service panels rather than exposing the backdrop.
            yield cell(room.wall[1])
        elif point in corners and kind == 'Tower':
            yield cell(0x20B)
        elif tile == 7 and any(p in floor for p in neighbors(x, y)):
            # One 8-pixel strip of the floor finishes side/south walls against
            # opaque black. Both native layers are masked at the same edge.
            near = ((x, y + 1) in floor, (x - 1, y) in floor,
                    (x, y - 1) in floor, (x + 1, y) in floor)
            keep = tuple((near[0] if i >= 2 else near[2]) or
                         (near[1] if i % 2 == 0 else near[3]) for i in range(4))
            lower = tuple(ref if keep[i] else blank for i, ref in enumerate(art_floor.tiles[:4]))
            upper = tuple(ref if keep[i] else blank
                          for i, ref in enumerate(art_floor.tiles[4:]))
            yield art.register(Metatile(lower + upper, layer_type=1))
        else:
            yield art.register(replace(art.primary.cells[art.black], behavior=behavior))
