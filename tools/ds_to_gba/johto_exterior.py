"""Choose outdoor metatiles from donor collision, water and entrance geometry."""

from collections import deque
from dataclasses import dataclass

from .johto import BEHAVIORS, constant

CARDINAL = ((0, -1), (1, 0), (0, 1), (-1, 0))
WATER = (3, 4)


def neighbors(x, y):
    return tuple((x + dx, y + dy) for dx, dy in CARDINAL)


@dataclass(frozen=True)
class Facade:
    source: str
    door_column: int
    rows: tuple[tuple[int | None, ...], ...]


# Each row is a native roof/wall course. A 2xx entry uses the named secondary.
FACADES = {
    'PlayersHouse': Facade('petalburg', 1, (
        (0x208, 0x209, 0x209, 0x209, 0x20A),
        (0x210, 0x211, 0x211, 0x211, 0x212),
        (0x218, 0x219, 0x219, 0x219, 0x21A),
        (0x220, 0x240, 0x231, 0x232, 0x223),
        (0x228, 0x248, 0x239, 0x23A, 0x22B),
    )),
    'House': Facade('petalburg', 1, (
        (0x26C, 0x26D, 0x26D, 0x26E),
        (0x274, 0x275, 0x275, 0x276),
        (0x27C, 0x27F, 0x27D, 0x27E),
        (0x284, 0x287, 0x28F, 0x286),
    )),
    'SmallHouse': Facade('petalburg', 1, (
        (0x26C, 0x26D, 0x26E),
        (0x274, 0x275, 0x276),
        (0x27C, 0x27F, 0x27E),
        (0x284, 0x287, 0x286),
    )),
    'ElmsLab': Facade('petalburg', 1, (
        (0x20C, 0x20D, 0x20E),
        (0x214, 0x242, 0x243),
        (0x214, 0x24A, 0x24B),
        (0x21E, 0x241, 0x21F),
        (0x226, 0x249, 0x227),
    )),
    'PokemonCenter': Facade('petalburg', 1, (
        (0x048, 0x049, 0x04A, 0x04B),
        (0x050, 0x051, 0x052, 0x053),
        (0x058, 0x059, 0x05A, 0x05B),
        (0x060, 0x061, 0x062, 0x063),
    )),
    'Mart': Facade('petalburg', 1, (
        (0x028, 0x029, 0x029, 0x02B),
        (0x030, 0x031, 0x032, 0x033),
        (0x038, 0x039, 0x03A, 0x03B),
        (0x060, 0x041, 0x042, 0x043),
    )),
    'Gym': Facade('petalburg', 3, (
        (0x1AA, 0x1AB, 0x1AB, 0x1AB, 0x1AB, 0x1AC),
        (0x1B2, 0x1B3, 0x1B3, 0x1B3, 0x1B3, 0x1B4),
        (0x1B8, 0x1B9, 0x1BA, 0x1B3, 0x1BB, 0x1BC),
        (0x1C0, 0x1C1, 0x1C2, 0x1C5, 0x1C3, 0x1C4),
        (0x1C8, 0x1C9, 0x1CA, 0x1CD, 0x1CB, 0x1CC),
    )),
    'Tower': Facade('petalburg', 3, (
        (None, None, 0x208, 0x209, 0x20A, None, None),
        (None, 0x208, 0x218, 0x219, 0x21A, 0x20A, None),
        (0x208, 0x218, 0x209, 0x209, 0x209, 0x21A, 0x20A),
        (0x218, 0x219, 0x219, 0x219, 0x219, 0x219, 0x21A),
        (0x226, 0x22A, 0x23A, 0x248, 0x23A, 0x22B, 0x227),
    )),
    'School': Facade('petalburg', 2, (
        (0x008, 0x009, 0x009, 0x009, 0x00A),
        (0x010, 0x011, 0x011, 0x011, 0x012),
        (0x018, 0x00B, 0x019, 0x00B, 0x01A),
        (0x020, 0x013, 0x021, 0x013, 0x022),
    )),
}


def facade_kind(destination):
    for key in ('PlayersHouse', 'ElmsLab', 'PokemonCenter', 'Mart', 'Gym', 'School'):
        if constant(key) in destination:
            return key
    return 'Tower' if 'SPROUT_TOWER' in destination else 'House'


def stamp_facades(m, terrain, art):
    """Fit frontage against the actual footprint. Save doors and approach squares."""
    tiles = {}
    warp_points = {(w['x'], w['y']) for w in m['warps']}
    gate = [warp for warp in m['warps'] if warp['dest_map'].endswith('GATEHOUSE')]
    if gate:
        x, y = gate[0]['x'], gate[0]['y']
        side = 1 if m['name'] == 'VioletCity' else -1
        # Two adjacent step-entry anchors share a side-facing gate.
        for row, numbers in enumerate(((0x26C, 0x26D, 0x26E), (0x274, 0x275, 0x276),
                                       (0x27C, 0x27D, 0x27E), (0x284, 0x28F, 0x286)), y - 1):
            for col, number in enumerate(numbers, x + (1 if side == 1 else -3)):
                if terrain.get((col, row)) == 7:
                    tiles[col, row] = art.cell(number, 'petalburg')
    for warp in m['warps']:
        x, y = warp['x'], warp['y']
        if warp['dest_map'].endswith('GATEHOUSE'):
            tiles[x, y] = art.cell(0x121, behavior=BEHAVIORS[8])
            continue
        kind = facade_kind(warp['dest_map'])
        choices = (FACADES[kind], FACADES['SmallHouse']) if kind == 'House' else (FACADES[kind],)
        for facade in choices:
            pattern = {(x + i - facade.door_column, y + j - len(facade.rows) + 1): number
                       for j, row in enumerate(facade.rows) for i, number in enumerate(row) if number is not None}
            if all(point == (x, y) or (terrain.get(point) == 7 and point not in tiles)
                   for point in pattern):
                break
        for point, number in pattern.items():
            if point == (x, y) or (terrain.get(point) == 7 and point not in tiles):
                tiles[point] = art.cell(number, facade.source,
                                        behavior=BEHAVIORS[8] if point == (x, y) else 0)
    return tiles


def trace_streets(m, terrain):
    """Join door approaches and connected town boundaries through open ground."""
    ground = {point for point, tile in terrain.items() if tile == 0}
    targets = []
    for warp in m['warps']:
        x, y = warp['x'], warp['y']
        for point in ((x, y + 1), (x - 1, y), (x + 1, y), (x, y - 1)):
            if point in ground:
                targets.append(point)
                break
    if m['name'].startswith('Route'):
        return set(targets)
    for connection in m['connections']:
        direction = connection['direction']
        edge = sorted(point for point in ground if
                      {'left': point[0] == 0, 'right': point[0] == m['width'] - 1,
                       'up': point[1] == 0, 'down': point[1] == m['height'] - 1}[direction])
        if edge:
            targets.append(edge[len(edge) // 2])
    if not targets:
        return set()
    street = {targets[0]}
    for start in targets[1:]:
        parent = {start: None}
        queue = deque([start])
        while queue:
            point = queue.popleft()
            if point in street:
                while point is not None:
                    street.add(point)
                    point = parent[point]
                break
            for neighbor in neighbors(*point):
                if neighbor in ground and neighbor not in parent:
                    parent[neighbor] = point
                    queue.append(neighbor)
    # Widen streets into adjacent clear ground where there is room, without
    # swallowing the grassy margins of narrow source corridors.
    widened = {point for x, y in street for point in ((x, y + 1), (x + 1, y))
               if point in ground and all(n in ground for n in neighbors(*point))}
    return street | widened


def shoreline(near, coastal):
    n, e, s, w = near
    if coastal:
        if n:
            return 0x0C8 if w else 0x0CA if e else 0x0C9
        if s:
            return 0x0D8 if w else 0x0DA if e else 0x0D9
        return 0x0D0 if w else 0x0D2 if e else 0x0A1
    if n:
        return 0x0B0 if w else 0x0B2 if e else 0x0B1
    if s:
        return 0x0D0 if w else 0x0D2 if e else 0x0D1
    return 0x0B8 if w else 0x0BA if e else 0x0A1


def street_tile(near):
    n, e, s, w = near
    if not any(near):
        return 0x201  # Single native dirt patch.
    if not n and s:
        return 0x118 if not w and e else 0x11A if w and not e else 0x119
    if not s and n:
        return 0x128 if not w and e else 0x12A if w and not e else 0x129
    return 0x120 if not w and e else 0x122 if w and not e else 0x121


def tree_cover(m, terrain, facade, art, clearance=()):
    """Pack complete native trees, with overlapping canopy pieces in dense woods."""
    forest = {point for point, tile in terrain.items() if tile == 7 and point not in facade}
    coastal = m['name'] in ('CherrygroveCity', 'NewBarkTown')
    bank = {p for p in forest if coastal and any(terrain.get(n) in WATER for n in neighbors(*p))}
    forest -= bank
    reserved = set(clearance)
    cover = {}
    crowns = set()
    # Select complete 2x2 footprints before resolving the overlapping tree bases.
    for y in range(m['height'] - 1):
        for x in range(m['width'] - 1):
            left, right = (x, y), (x + 1, y)
            bottom = ((x, y + 1), (x + 1, y + 1))
            footprint = (left, right, *bottom)
            if all(p in forest and p not in reserved and p not in cover for p in footprint):
                crowns.add(left)
                for p, number in zip(footprint, (0x1D4, 0x1D5, 0x1DC, 0x1DD)):
                    cover[p] = number
    for x, y in crowns:
        if (x, y + 2) in crowns:
            cover[x, y + 1], cover[x + 1, y + 1] = 0x1E4, 0x1E5
    for x, y in forest - cover.keys():
        if (x, y) not in reserved and any(terrain.get(p) in WATER for p in neighbors(x, y)):
            cover[x, y] = 0x079
        else:
            cover[x, y] = 0x202
    trees = {point: art.cell(cover[point], 'petalburg') for point in sorted(cover)}
    trees.update({point: art.cell(street_tile(tuple(terrain.get(n) in (5, 7) for n in neighbors(*point))))
                  for point in sorted(bank)})
    return trees


def render_exterior(m, art, water_cell=None, facade_override=None, tree_clearance=()):
    width = m['width']
    terrain = {(i % width, i // width): block & 1023 for i, block in enumerate(m['blocks'])}
    facade = stamp_facades(m, terrain, art) if facade_override is None else facade_override
    woods = tree_cover(m, terrain, facade, art, tree_clearance)
    streets = trace_streets(m, terrain)
    for (x, y), tile in terrain.items():
        point = (x, y)
        adjacent = neighbors(x, y)
        behavior = BEHAVIORS[tile]
        if point in facade:
            yield facade[point]
        elif point in woods:
            yield woods[point]
        elif point in streets:
            yield art.cell(street_tile(tuple(p in streets for p in adjacent)), 'petalburg')
        elif tile in WATER:
            if water_cell is not None:
                yield water_cell(terrain, x, y, behavior)
                continue
            near = tuple(p in terrain and terrain[p] not in WATER and terrain[p] != 13 for p in adjacent)
            number = shoreline(near, m['name'] in ('CherrygroveCity', 'NewBarkTown'))
            yield art.cell(number, behavior=behavior, covered=True)
        elif tile == 13:
            # Solid native board courses run the full length of the pier.
            yield art.cell(0x221, 'pacifidlog', covered=True)
        elif tile in (10, 11, 12):
            if tile == 12:
                west, east = (terrain.get((x + dx, y)) == tile for dx in (-1, 1))
                number = 0x06B if east and not west else 0x06D if west and not east else 0x06C
            else:
                north, south = (terrain.get((x, y + dy)) == tile for dy in (-1, 1))
                end_caps = (0x068, 0x07B) if tile == 10 else (0x06A, 0x07A)
                number = end_caps[0] if south and not north else end_caps[1] if north and not south else (
                    0x075 if tile == 10 else 0x06B)
            yield art.cell(number, behavior=behavior)
        elif tile == 0:
            flower = (x * 7 + y * 13) % 41 < 2 and any(p in woods for p in adjacent)
            yield art.cell(0x004 if flower else 0x001, covered=True)
        else:
            number = {1: 0x00D, 2: 0x015, 5: 0x121, 6: 0x0A7, 8: 0x021, 9: 0x021}[tile]
            yield art.cell(number, behavior=behavior)
