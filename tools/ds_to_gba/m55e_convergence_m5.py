"""Terrain topology and collision-readable scenery for the M5 profile."""

from collections import Counter
from functools import cache

MASK = 0x3FF
COLLISION = 0xC00
CARDINAL = ((0, -1), (1, 0), (0, 1), (-1, 0))
QUADRANTS = ((0, 0), (1, 0), (0, 1), (1, 1))
NORTH, EAST, SOUTH, WEST = (1 << side for side in range(4))

# Native Johto banks pack their metatiles independently, even when the art
# matches. These are the two shaded floor shapes in each affected bank.
OFFICE_EDGES = {
    'RadioTower_1F': (0x206, 0x207), 'RadioTower_2F': (0x206, 0x207),
    'RadioTower_3F': (0x206, 0x207), 'RadioTower_4F': (0x204, 0x207),
    'RadioTower_5F': (0x205, 0x207), 'RocketHQ_B1F': (0x203, 0x206),
    'RocketHQ_B2F': (0x204, 0x206), 'RocketHQ_B3F': (0x209, 0x20A),
    'VictoryRoad_Gatehouse': (0x202, 0x206),
}
ICE_FACES = {
    'IcePath_1F': (0x205, (0x200, 0x207, 0x208, 0x20B)),
    'IcePath_B1F': (0x205, (0x200, 0x207, 0x208, 0x20A)),
    'IcePath_B2F': (0x205, (0x200, 0x206, 0x207, 0x20B)),
    'IcePath_B3F': (0x202, (0x204, 0x207)),
}

# The two flecked variants share the Johto outdoor primary atlas. Ice Path
# floors pack their pale lips separately, including B3F's duplicate lip.
GRASS_EDGES = frozenset((0x144, 0x14F))
ICE_LIPS = {
    'IcePath_1F': (0x201, 0x202, 0x203, 0x20A),
    'IcePath_B1F': (0x201, 0x202, 0x204, 0x20B),
    'IcePath_B2F': (0x201, 0x202, 0x203, 0x20A),
    'IcePath_B3F': (0x200, 0x205, 0x206, 0x209),
}
SERVICE_FLOORS = {
    '_Mart': (0x206, 0x208, 0x210),
    '_PokemonCenter_1F': (0x206, 0x20A, 0x213),
    '_PokemonCenter_2F': (0x202, 0x20C),
}

# Round 2 probes for fixtures and ledges that are unique to their layouts.
JOHTO_PROBE_EDGES = {
    'NewBarkTown': {0x20B: ((20, 19), (20, 20))},
    'Route30': {0x144: ((8, 67),)},
    'Route35': {0x144: ((18, 35), (11, 52))},
    'Route36': {0x14F: ((16, 16), (16, 17), (16, 21))},
    'Route39': {0x144: ((4, 11),)},
    'VioletCity': {0x144: ((27, 33), (33, 33), (34, 33))},
    'CianwoodCity': {
        0x144: ((28, 42), (29, 42)),
        0x14F: ((31, 42), (31, 43), (28, 44)),
    },
    'NewBarkTown_PlayersHouse_1F': {0x214: ((5, 3),), 0x215: ((6, 3),), 0x20A: ((7, 5),)},
    'GoldenrodCity_MagnetTrainStation': {0x21B: ((3, 6),)},
}

# Metatiles differ between the native house and tower banks.
WOODEN_ROOM_FLOORS = {
    'SproutTower_1F': (0x203, 0x204), 'SproutTower_2F': (0x203, 0x204),
    'SproutTower_3F': (0x203, 0x204),
    **dict.fromkeys((
        'BlackthornCity_MoveReminderHouse', 'NewBarkTown_PlayersHouse_2F',
        'NewBarkTown_ElmsHouse', 'NewBarkTown_NeighborsHouse',
        'CherrygroveCity_House1', 'CherrygroveCity_House2', 'VioletCity_House1',
        'EcruteakCity_DanceTheater',
    ), (0x20A,)),
    'DragonsDen_Shrine': (0x202, 0x205),
}


def edge_mask(point, matches):
    x, y = point
    return sum(1 << i for i, (dx, dy) in enumerate(CARDINAL) if matches((x + dx, y + dy)))


def clipped_canopies(width, height, blocks, canopy, clipped):
    """Find surviving quadrants of trees cut by the supplied terrain predicate."""
    offsets = dict(zip(canopy, QUADRANTS, strict=True))
    for i, word in enumerate(blocks):
        number = word & MASK
        if number not in offsets:
            continue
        x, y = i % width, i // width
        dx, dy = offsets[number]
        for expected, (qx, qy) in zip(canopy, QUADRANTS, strict=True):
            a, b = x - dx + qx, y - dy + qy
            inside = 0 <= a < width and 0 <= b < height
            if (not inside or blocks[b * width + a] & MASK != expected) and clipped((a, b), inside):
                yield x, y
                break


def incomplete_canopies(width, height, blocks, canopy, alternatives=()):
    """Find surviving quadrants of in-bounds 2x2 canopies missing any non-alternative quadrant."""
    offsets = dict(zip(canopy, QUADRANTS, strict=True))
    allowed = tuple({expected, *extra} for expected, extra in zip(
        canopy, alternatives or ((),) * 4, strict=True))
    for i, word in enumerate(blocks):
        number = word & MASK
        if number not in offsets:
            continue
        x, y = i % width, i // width
        dx, dy = offsets[number]
        ox, oy = x - dx, y - dy
        if not (0 <= ox < width - 1 and 0 <= oy < height - 1):
            continue
        for valid, (qx, qy) in zip(allowed, QUADRANTS, strict=True):
            if blocks[(oy + qy) * width + ox + qx] & MASK not in valid:
                yield x, y
                break


def join_coastal_pairs(wet):
    """Use one border material per two cells so the sea cannot cut a canopy in half."""
    result = []
    for i in range(0, len(wet), 2):
        pair = wet[i:i + 2]
        result.extend([any(pair)] * len(pair))
    return result


def shrub(image, draw):
    d = draw(image)
    d.ellipse((1, 10, 14, 14), fill='#42694a')
    d.polygon(((0, 10), (2, 6), (5, 6), (6, 3), (10, 2), (12, 4), (14, 7),
               (15, 11), (12, 13), (4, 13)), fill='#364b2b')
    for box, color in (((2, 6, 8, 11), '#6e9138'), ((6, 3, 12, 9), '#8da947'),
                       ((9, 6, 14, 11), '#5a7936'), ((3, 7, 6, 8), '#b9c769'),
                       ((7, 4, 10, 5), '#b9c769')):
        d.ellipse(box, fill=color)
    return image


def snow_shrub(image, draw):
    d = draw(image)
    d.ellipse((1, 10, 14, 14), fill='#6b7f93')
    d.polygon(((0, 10), (2, 6), (5, 6), (6, 3), (10, 2), (12, 4), (14, 7),
               (15, 11), (12, 13), (4, 13)), fill='#2b3a4a')
    for box, color in (((2, 6, 8, 11), '#4c6278'), ((6, 3, 12, 9), '#8aa2b8'),
                       ((9, 6, 14, 11), '#3f5368'), ((2, 5, 7, 8), '#c8dce8'),
                       ((6, 3, 12, 6), '#d6e6f1'), ((7, 3, 10, 4), '#fbfdff')):
        d.ellipse(box, fill=color)
    return image


def boulder(image, draw):
    d = draw(image)
    d.ellipse((1, 10, 15, 14), fill='#645747')
    d.polygon(((1, 10), (4, 5), (8, 3), (13, 5), (15, 10), (12, 13), (4, 13)),
              fill='#796b61', outline='#4f4140')
    d.polygon(((3, 9), (5, 5), (9, 4), (12, 6), (9, 9), (5, 10)), fill='#b3a28c')
    d.line((5, 6, 8, 5, 10, 5), fill='#d7bd99')
    return image


def connected_obstacle(image, draw, material, joins):
    """Draw a low curb or hedge whose branches meet at tile boundaries."""
    d = draw(image)
    if material == 'grass':
        shadow, side, top, light = '#2c4a31', '#416933', '#638e3c', '#9eb955'
    else:
        shadow, side, top, light = '#514b55', '#776c71', '#ada196', '#e3d3b5'

    left, right = (0 if joins & WEST else 3), (15 if joins & EAST else 12)
    upper, lower = (0 if joins & NORTH else 4), (15 if joins & SOUTH else 12)
    d.rectangle((left, 4, right, 12), fill=shadow)
    d.rectangle((3, upper, 12, lower), fill=shadow)
    d.rectangle((left, 5, right, 10), fill=side)
    d.rectangle((4, upper, 11, lower), fill=side)
    d.rectangle((left, 5, right, 8), fill=top)
    d.rectangle((5, upper, 10, lower), fill=top)
    d.line((left, 5, right, 5), fill=light)
    d.line((5, upper, 5, lower), fill=light)
    if material == 'grass':
        d.point(((7, 7), (10, 6), (8, 10)), fill=light)
        if joins & (EAST | WEST):
            d.point(((left + 1, 8), (right - 1, 7)), fill=side)
    else:
        d.line((left, 9, right, 9), fill=light)
        d.point(((6, 6), (9, 8), (11, 6)), fill=side)
    return image


def connected_obstacles(obstacles):
    """A material change gets two end caps. Corners keep both joins."""
    return {point: edge_mask(point, lambda p: obstacles.get(p) == material)
            for point, material in obstacles.items() if material != 'sand'}


def stone_edge(image, draw, edges, colors):
    """Paint a broken stone lip on every selected edge of one native-sized cell."""
    strip = image.copy()
    strip.paste((0, 0, 0, 0), (0, 0, 16, 16))
    d = draw(strip)
    shade, stone, light = colors
    d.polygon(((0, 0), (15, 0), (15, 3), (12, 4), (9, 3), (6, 4), (3, 3), (0, 3)), fill=shade)
    d.line((0, 1, 3, 1, 6, 2, 9, 1, 12, 2, 15, 1), fill=stone)
    d.line((1, 0, 5, 0), fill=light)
    d.line((10, 0, 13, 0), fill=light)
    for side in range(4):
        if edges & (1 << side):
            image.alpha_composite(strip.rotate(-90 * side))
    return image


def probe_edges(name, m, render, put, draw, shared):
    probes = {point: number for number, points in JOHTO_PROBE_EDGES[name].items() for point in points}
    before = tuple(m.blocks)

    def open_at(p):
        x, y = p
        return 0 <= x < m.width and 0 <= y < m.height and not before[m.index(p)] & COLLISION

    for point, number in probes.items():
        word = before[m.index(point)]
        sides = edge_mask(point, open_at)
        if not (word & COLLISION and sides) or point in m.occupied:
            raise ValueError(f'{name}: expected an exposed solid probe at {point}')
        if word & MASK != number:
            raise ValueError(f'{name}: native probe artwork changed at {point}')
        base = render(name, number).copy()
        if name == 'NewBarkTown':
            graphic = stone_edge(base, draw, WEST, ('#705b4a', '#a38a65', '#d2ba92'))
        elif number in (0x144, 0x14F):
            joins = edge_mask(point, lambda p: probes.get(p) in (0x144, 0x14F))
            graphic = connected_obstacle(base, draw, 'grass', joins) if joins else shrub(base, draw)
        elif name == 'GoldenrodCity_MagnetTrainStation':
            graphic = station_edge(base, draw, sides)
        else:
            graphic = timber_edge(base, draw, sides)
        put(m, point, graphic, common=point in shared)
    return len(probes)


def station_edge(image, draw, sides):
    return stone_edge(image, draw, sides, ('#414f64', '#78909b', '#d0d5c6'))


def johto_terrain(maps, outdoor, original, put, art, seam_cells, image, image_draw):
    from .johto_polish_m5 import floor_number, gate_art, neighbors, render_native

    counts = Counter()
    draw = image_draw.Draw
    stone = ((74, 59, 57), (133, 111, 93), (188, 162, 119))

    @cache
    def render(name, number):
        return render_native(image, original(name), number)

    @cache
    def rock_at(name, number):
        return boulder(render(name, number).copy(), draw)

    @cache
    def obstacle(name, number, material, joins=0):
        floor = render(name, number).copy()
        if joins:
            return connected_obstacle(floor, draw, material, joins)
        if material == 'grass':
            return shrub(floor, draw)
        if material == 'sand':
            return boulder(floor, draw)
        d = draw(floor)
        d.rounded_rectangle((1, 3, 14, 13), 2, fill='#6e6264', outline='#504950')
        d.rounded_rectangle((1, 2, 14, 10), 2, fill='#a69a92', outline='#ddd1ba')
        d.rectangle((3, 4, 12, 8), fill='#52674e')
        d.line((4, 6, 7, 4, 10, 6, 12, 5), fill='#8aab61', width=2)
        return floor

    @cache
    def cave_water(edges):
        water = image.new('RGBA', (16, 16), '#42698e')
        d = draw(water)
        for y in (1, 6, 11):
            x = (y * 3) % 8
            d.line((x, y, x + 3, y, x + 5, y + 1, x + 8, y + 1), fill='#6596b9')
            d.line((x + 2, y + 2, x + 6, y + 2), fill='#35587b')
        return stone_edge(water, draw, edges, stone)

    @cache
    def forest_path():
        ground = render('IlexForest', 0x7B).copy()
        colors = {
            (136, 201, 142): (129, 158, 111),
            (185, 217, 175): (168, 183, 128),
            (86, 184, 109): (100, 129, 86),
        }
        ground.putdata([(*colors.get(p[:3], p[:3]), p[3]) for p in ground.getdata()])
        d = draw(ground)
        d.line((2, 6, 4, 6, 6, 5), fill='#a1ae76')
        d.point(((9, 12), (13, 3), (6, 9)), fill='#6d8256')
        return ground

    by_id = {m.events['id']: m for m in maps.values()}
    for name in JOHTO_PROBE_EDGES:
        m = maps[name]
        shared = seam_cells(m, by_id) if m in outdoor else ()
        counts['audited_solid_edges'] += probe_edges(name, m, render, put, draw, shared)
    for m in outdoor:
        name = m.evidence['name']
        shared = seam_cells(m, by_id)
        snapshot = tuple(m.blocks)
        point_at = lambda p: snapshot[p[1] * m.width + p[0]]
        inside = lambda p: 0 <= p[0] < m.width and 0 <= p[1] < m.height
        wet = lambda p: m.evidence['semantics'][m.index(p)] in (3, 4)
        plain = dict.fromkeys((0x7B, *sorted(GRASS_EDGES)), 'grass')
        plain[0x71] = 'paving'
        theme = m.secondary.source.parent.name
        plain.update({
            'johto_m4parklakerural': {0x22F: 'paving'},
            'johto_m4coastal': {0x212: 'sand'},
            'johto_m4nativeolivinecity': {0x192: 'paving', 0x1BE: 'paving'},
            'johto_m4nativeolivineharbor': {0x190: 'paving'},
        }.get(theme, {}))

        def dry_open(p):
            return inside(p) and not point_at(p) & COLLISION and not wet(p)

        def coast_water(p, is_inside):
            if is_inside:
                return wet(p)
            if len(m.border) == 4:
                return False
            x, y = p
            if y < 0 or y >= m.height:
                column = min(max(x, 0), m.width - 1)
                idx = 4 + 2 * ((0 if y < 0 else m.width) + column) + (y & 1)
            else:
                idx = 4 + 2 * (2 * m.width + (0 if x < 0 else m.height) + y) + (x & 1)
            return m.attr(m.border[idx] & MASK) & 0xFF in (0x10, 0x15)

        obstacles = {
            point: plain[number] for point, number, _ in exposed_solids(
                m, snapshot, plain, lambda p: inside(p) and not point_at(p) & COLLISION)
            if m.attr(number) & 0xFF == 0
        }
        joins = connected_obstacles(obstacles)

        for i, word in enumerate(snapshot):
            point = i % m.width, i // m.width
            number = word & MASK
            if point in m.warps:
                continue
            if word & COLLISION:
                sides = edge_mask(point, dry_open)
                adjacent = [point_at(p) for p in neighbors(*point)] if sides == 15 else []
                elevation = word >> 12
                if (number in (0x76, 0x144, 0x14F) and adjacent
                        and all(elevation in (0, 15, other >> 12) or other >> 12 in (0, 15)
                                for other in adjacent)):
                    ground = Counter(other & MASK for other in adjacent).most_common(1)[0][0]
                    put(m, point, rock_at(name, ground), common=point in shared)
                    counts['isolated_cliffs'] += 1
                elif point in obstacles:
                    linked = joins.get(point, 0)
                    ground = 0x7B if number in GRASS_EDGES else number
                    put(m, point, obstacle(name, ground, obstacles[point], linked), common=point in shared)
                    counts['outdoor_obstacles'] += 1
                    counts['connected_outdoor_obstacles'] += bool(linked)
                if number in GRASS_EDGES and point in obstacles:
                    counts['grass_edge_flecks'] += 1
            elif name == 'IlexForest' and number == 0x75:
                put(m, point, forest_path(), common=point in shared)
                counts['ilex_path'] += 1
        for point in clipped_canopies(m.width, m.height, snapshot, (0x118, 0x123, 0x12E, 0x139), coast_water):
            if point not in m.occupied:
                put(m, point, obstacle(name, 0x7B, 'grass'), common=point in shared)
                counts['shoreline_trees'] += 1
        if name == 'Route30':
            for i, word in enumerate(snapshot):
                point = i % m.width, i // m.width
                if word & MASK != 0x5C or not wet(point) or not inside((point[0], point[1] + 1)):
                    continue
                if not wet((point[0], point[1] + 1)):
                    bank = image.new('RGBA', (16, 16))
                    d = draw(bank)
                    d.polygon(((0, 12), (4, 11), (9, 12), (13, 10), (15, 11), (15, 15), (0, 15)),
                              fill='#b39663')
                    d.line((0, 11, 4, 10, 9, 11, 13, 9, 15, 10), fill='#b1c7d7')
                    d.line((0, 14, 5, 13, 10, 14, 14, 12, 15, 13), fill='#91ac6b', width=2)
                    put(m, point, bank, common=point in shared, water=True)
                    counts['inland_water_caps'] += 1

    for name, m in maps.items():
        if name in OFFICE_EDGES or name == 'OlivineCity_Gym':
            counts.update(johto_partitions(name, m, render, put, image, draw))
        if name == 'GoldenrodCity_Gym':
            counts['goldenrod_gym_backing'] += goldenrod_partitions(m, put, image, draw)
        if name in WOODEN_ROOM_FLOORS:
            counts.update(wooden_room(name, m, render, put, draw))
        if name in ICE_FACES:
            cliff, ground = ICE_FACES[name]
            for point, number in ice_stubs(m.width, m.height, tuple(m.blocks), cliff, ground, m.occupied):
                put(m, point, ice_boulder(render(name, number).copy(), draw))
                counts['ice_boulders'] += 1
            counts['ice_lips'] += ice_rims(m, ICE_LIPS[name], put, image, draw)
        if name.startswith(('DragonsDen_', 'MtMortar_', 'TohjoFalls', 'UnionCave_')):
            wet_cells = {divmod(i, m.width)[::-1] for i, word in enumerate(m.blocks)
                         if m.attr(word & MASK) & 0xFF in (0x10, 0x15)}
            for point in sorted(wet_cells - m.warps.keys()):
                def bank(p):
                    x, y = p
                    return (0 <= x < m.width and 0 <= y < m.height and p not in wet_cells)

                edges = edge_mask(point, bank)
                put(m, point, cave_water(edges))
                counts['cave_water'] += 1
                counts['cave_shore'] += bool(edges)
            continue
        for suffix, floors in SERVICE_FLOORS.items():
            if name.endswith(suffix):
                counts.update(service_room(m, floors, suffix.endswith('2F'), put, image, draw))

    route = maps['Route26']
    gate = maps['VictoryRoad_Gatehouse']
    approach = gate_art(image, image_draw, art, 'N')
    for i, point in enumerate(sorted(p for p, w in route.warps.items() if 'VICTORY_ROAD_GATEHOUSE' in w['dest_map'])):
        route.require_warp(point)
        put(route, point, approach.crop((16 * i, 0, 16 * (i + 1), 16)))
        counts['gate_warps'] += 1
    for point, warp in gate.warps.items():
        if warp['dest_map'] != route.events['id']:
            continue
        gate.require_warp(point)
        floor = render('VictoryRoad_Gatehouse', floor_number(gate, point)).copy()
        d = draw(floor)
        d.rounded_rectangle((0, 4, 15, 13), 2, fill='#694642', outline='#e3c698')
        d.rectangle((3, 6, 12, 11), fill='#a0634b')
        d.polygon(((5, 7), (10, 7), (7, 10)), fill='#efdcb2')
        put(gate, point, floor)
        counts['gate_warps'] += 1
    for name, m in maps.items():
        if name.endswith('_Gatehouse'):
            counts.update(gatehouse(m, render, put, image, draw))
    return dict(counts)


def wall_slots(width, height, void, occupied):
    """Find narrow solid gaps bracketed by the room along either axis."""
    slots = {}
    for columns in (False, True):
        length, lines = (height, width) if columns else (width, height)
        for line in range(lines):
            points = [(line, step) if columns else (step, line) for step in range(length)]
            previous = None
            for step, point in enumerate(points):
                if point in void:
                    continue
                if previous is not None and 1 < step - previous <= 5:
                    gap = points[previous + 1:step]
                    donors = points[previous], point
                    for cell in gap:
                        if cell not in occupied:
                            slots.setdefault(cell, donors)
                previous = step
    return slots


def enclosed_void(width, height, void):
    """Keep only void cutouts that cannot touch the exterior of the layout."""
    enclosed = set(void)
    edge = [p for p in enclosed if p[0] in (0, width - 1) or p[1] in (0, height - 1)]
    enclosed.difference_update(edge)
    while edge:
        x, y = edge.pop()
        for dx, dy in CARDINAL:
            p = x + dx, y + dy
            if p in enclosed:
                enclosed.remove(p)
                edge.append(p)
    return enclosed


def partition_tile(image, draw, edges, gym=False):
    """Solid backing with a bevel on the side facing the walking surface."""
    dark, side, top, light = (('#514638', '#846e57', '#a28e70', '#cbba92') if gym else
                             ('#3f475e', '#68748b', '#a5b2bb', '#dedcd5'))
    im = image.new('RGBA', (16, 16), side)
    d = draw(im)
    d.rectangle((0, 0, 15, 15), fill=top)
    d.line((1, 5, 14, 5), fill=light)
    d.line((1, 10, 14, 10), fill=side)
    rim = image.new('RGBA', (16, 16))
    d = draw(rim)
    d.rectangle((0, 0, 15, 3), fill=dark)
    d.line((0, 3, 15, 3), fill=light)
    for side in range(4):
        if edges & (1 << side):
            im.alpha_composite(rim.rotate(-90 * side))
    return im


def johto_partitions(name, m, render, put, image, draw):
    before = tuple(m.blocks)
    inside = lambda p: 0 <= p[0] < m.width and 0 <= p[1] < m.height
    word_at = lambda p: before[p[1] * m.width + p[0]]
    open_at = lambda p: inside(p) and not word_at(p) & COLLISION
    counts = Counter()
    gym = name == 'OlivineCity_Gym'
    edge_numbers = OFFICE_EDGES.get(name, ())
    for i, word in enumerate(before):
        point = divmod(i, m.width)[::-1]
        if word & COLLISION and word & MASK in edge_numbers and point not in m.warps:
            put(m, point, partition_tile(image, draw, edge_mask(point, open_at)))
            counts['office_partitions'] += 1

    if gym or name.startswith('RadioTower_'):
        void_numbers = (0x200, 0x201) if gym else (0x200,)
        void = {divmod(i, m.width)[::-1] for i, word in enumerate(before)
                if word & COLLISION and word & MASK in void_numbers}
        wall_caps = (0x203, 0x204) if gym else (0x201,)
        wall_face = 0x203 if name == 'RadioTower_1F' else 0x202
        for point, donors in wall_slots(m.width, m.height, void, m.occupied).items():
            if gym and point[0] in (0, m.width - 1):
                continue
            sides = edge_mask(point, open_at)
            materials = [word_at(p) & MASK for p in donors if word_at(p) & COLLISION]
            caps = [number for number in materials if number in wall_caps]
            if caps and all(n == caps[0] for n in caps):
                backing = render(name, caps[0])
            elif not gym and sides & SOUTH:
                backing = render(name, wall_face)
            else:
                backing = partition_tile(image, draw, sides, gym)
            put(m, point, backing)
            counts['indoor_wall_slots'] += 1
    if gym:
        counts['olivine_backing'] += olivine_backing(m, render, put, image, draw, open_at)
    return counts


def olivine_backing(m, render, put, image, draw, open_at):
    """Close the backing at 8-pixel granularity after the full wall slots."""
    native = {number: render('OlivineCity_Gym', number) for number in (0x200, 0x201)}
    void_quadrants = {
        number: [p for p in QUADRANTS
                 if all(not a or max(r, g, b) <= 8
                        for r, g, b, a in graphic.crop(quadrant_box(*p)).getdata())]
        for number, graphic in native.items()
    }
    void = set()
    for i, word in enumerate(m.blocks):
        if word & COLLISION:
            x, y = i % m.width, i // m.width
            void.update((2 * x + dx, 2 * y + dy) for dx, dy in void_quadrants.get(word & MASK, ()))
    cutouts = {}
    for x, y in sorted(enclosed_void(2 * m.width, 2 * m.height, void)):
        cutouts.setdefault((x // 2, y // 2), []).append((x % 2, y % 2))
    for point, quadrants in cutouts.items():
        if point in m.occupied:
            raise ValueError(f'Olivine Gym wall backing overlaps an event at {point}')
        picture = native[m.blocks[m.index(point)] & MASK].copy()
        backing = partition_tile(image, draw, edge_mask(point, open_at), gym=True)
        for quadrant in quadrants:
            box = quadrant_box(*quadrant)
            picture.paste(backing.crop(box), box)
        put(m, point, picture)
    return len(cutouts)


def quadrant_box(x, y):
    return 8 * x, 8 * y, 8 * x + 8, 8 * y + 8


def goldenrod_partitions(m, put, image, draw):
    """Use a continuous cream coping and pink molding across the maze walls."""
    before = tuple(m.blocks)

    def open_at(p):
        x, y = p
        return 0 <= x < m.width and 0 <= y < m.height and not before[m.index(p)] & COLLISION

    @cache
    def panel(edges):
        im = image.new('RGBA', (16, 16), '#d8e0d8')
        rim = image.new('RGBA', (16, 16))
        d = draw(rim)
        d.rectangle((0, 0, 15, 5), fill='#735a62')
        d.rectangle((0, 1, 15, 5), fill='#bd7383')
        d.line((0, 5, 15, 5), fill='#eeeeff')
        for side in range(4):
            if edges & (1 << side):
                im.alpha_composite(rim.rotate(-90 * side))
        return im

    count = 0
    for i, word in enumerate(before):
        if word & COLLISION and word & MASK == 0x20A:
            point = divmod(i, m.width)[::-1]
            if point not in m.occupied:
                put(m, point, panel(edge_mask(point, open_at)))
                count += 1
    return count


def timber_edge(image, draw, edges):
    rim = image.copy()
    rim.paste((0, 0, 0, 0), (0, 0, 16, 16))
    d = draw(rim)
    d.rectangle((0, 0, 15, 4), fill='#52372d')
    d.line((0, 2, 15, 2), fill='#79543d')
    d.line((0, 4, 15, 4), fill='#ac7d56')
    for side in range(4):
        if edges & (1 << side):
            image.alpha_composite(rim.rotate(-90 * side))
    return image


def wooden_room(name, m, render, put, draw):
    from .johto_polish_m5 import floor_component

    before = tuple(m.blocks)
    reachable = floor_component(m.width, before, m.occupied)
    floors = WOODEN_ROOM_FLOORS[name]
    void = {divmod(i, m.width)[::-1] for i, word in enumerate(before) if word & MASK == 0}
    slabs = {divmod(i, m.width)[::-1] for i, word in enumerate(before) if word & MASK in floors}
    detached = {p for p in slabs - reachable - m.occupied
                if not edge_mask(p, reachable.__contains__)}
    for point in sorted(detached):
        # Native void carries the same movement behavior as the loose boards.
        if m.attr(before[m.index(point)] & MASK) & 0xFFF == m.attr(0) & 0xFFF:
            m.put(point, 0)
            void.add(point)
    wall_edges = {divmod(i, m.width)[::-1] for i, word in enumerate(before)
                  if word & COLLISION and word & MASK and word == m.original[i]
                  and edge_mask(divmod(i, m.width)[::-1], reachable.__contains__)}
    trims = 0
    for point in sorted(((slabs & reachable) | wall_edges) - m.occupied):
        sides = edge_mask(point, void.__contains__)
        if sides:
            base = render(name, before[m.index(point)] & MASK).copy()
            put(m, point, timber_edge(base, draw, sides))
            trims += 1
    return {'detached_planks': len(detached & void), 'timber_edges': trims}


def ice_stubs(width, height, blocks, cliff, ground, occupied):
    def level(word, other):
        z, neighbor_z = word >> 12, other >> 12
        return z == neighbor_z or z in (0, 15) or neighbor_z in (0, 15)

    for y in range(1, height - 1):
        for x in range(1, width - 1):
            point = x, y
            i = y * width + x
            word = blocks[i]
            if point in occupied or not word & COLLISION or word & MASK != cliff:
                continue
            vertical = (blocks[i - width], blocks[i + width])
            horizontal = (blocks[i - 1], blocks[i + 1])
            if (all(not v & COLLISION and v & MASK in ground and level(word, v) for v in vertical)
                    and any(v & MASK == cliff or not v & COLLISION and v & MASK in ground
                            and level(word, v) for v in horizontal)):
                yield point, vertical[1] & MASK


def ice_boulder(image, draw):
    d = draw(image)
    d.ellipse((1, 10, 15, 14), fill='#8eafc5')
    d.polygon(((2, 9), (4, 4), (9, 2), (13, 5), (15, 9), (12, 13), (5, 13)),
              fill='#50749a', outline='#395875')
    d.polygon(((3, 9), (5, 5), (9, 3), (12, 5), (8, 9), (6, 11)), fill='#a4d5e7')
    d.polygon(((9, 9), (13, 6), (14, 9), (11, 12), (7, 12)), fill='#6d9fc6')
    d.line((5, 7, 8, 5, 10, 5), fill='#e8f4f4')
    return image


def exposed_solids(m, blocks, numbers, open_at):
    """Find solid instances of these metatiles with a walkable side."""
    for i, word in enumerate(blocks):
        number = word & MASK
        point = i % m.width, i // m.width
        if word & COLLISION and number in numbers and point not in m.warps:
            edges = edge_mask(point, open_at)
            if edges:
                yield point, number, edges


def ice_ridge(image, draw, edges):
    ridge = image.new('RGBA', (16, 16), '#314a69')
    d = draw(ridge)
    d.polygon(((0, 4), (7, 1), (12, 3), (15, 2), (15, 9), (8, 11), (4, 9), (0, 12)),
              fill='#50749a')
    d.line((1, 10, 4, 8, 7, 9, 12, 6, 14, 6), fill='#6d9fc6')
    d.line((4, 14, 7, 12, 11, 12, 14, 10), fill='#26384f')
    return stone_edge(ridge, draw, edges, ('#3d5d7e', '#93bed7', '#ddf4f4'))


def ice_rims(m, lips, put, image, draw):
    before = tuple(m.blocks)

    def open_at(p):
        x, y = p
        return 0 <= x < m.width and 0 <= y < m.height and not before[m.index(p)] & COLLISION

    rims = tuple(exposed_solids(m, before, lips, open_at))
    for point, _, edges in rims:
        put(m, point, ice_ridge(image, draw, edges))
    return len(rims)


def room_trim(image, draw, edges, style):
    dark, side, cap, light = {
        'service': ('#484f4c', '#6d776f', '#9ba79d', '#d2dbbf'),
        'deck': ('#303a53', '#465b72', '#607c8a', '#a8bbc2'),
        'gate': ('#41404a', '#636571', '#8a8b89', '#c4c6ae'),
    }[style]
    face = image.new('RGBA', (16, 16), dark)
    d = draw(face)
    d.rectangle((1, 1, 14, 14), fill=side)
    d.rectangle((3, 5, 12, 10), fill=dark)
    d.line((4, 6, 11, 6), fill=cap)
    return stone_edge(face, draw, edges, (dark, cap, light))


def clear_detached_floor(m, before, number, reachable, put, image):
    """Blank the donor floor that lies beyond the warp-connected deck."""
    count = 0
    void = m.border[0] & MASK
    for i, word in enumerate(before):
        point = i % m.width, i // m.width
        if word & MASK != number or point in reachable or point in m.occupied:
            continue
        if edge_mask(point, reachable.__contains__):
            continue
        if m.attr(number) & 0xFFF == m.attr(void) & 0xFFF:
            m.put(point, void)
        else:
            put(m, point, image.new('RGBA', (16, 16)))
        count += 1
    return count


def service_room(m, floors, upstairs, put, image, draw):
    from .johto_polish_m5 import floor_component

    before = tuple(m.blocks)
    reachable = floor_component(m.width, before, m.warps.keys() | m.occupied)
    counts = Counter()
    if upstairs:
        counts['center_upstairs_padding'] = clear_detached_floor(m, before, floors[0], reachable, put, image)
        # A few shaped blue tiles mix void and floor at the deck corners.
        floors = (*floors, 0, 0x200, 0x201, 0x207, 0x20F)
    trim = {point: sides for point, _, sides in exposed_solids(m, before, floors, reachable.__contains__)
            if point not in m.occupied}
    if not upstairs:
        # Close convex corners where two trim runs meet diagonally around the floor.
        trim_edges = frozenset(trim)
        for point, _, sides in exposed_solids(m, before, floors, trim_edges.__contains__):
            if point not in m.occupied and sides & (NORTH | SOUTH) and sides & (EAST | WEST):
                trim.setdefault(point, sides)
    for point, sides in trim.items():
        put(m, point, room_trim(image, draw, sides, 'deck' if upstairs else 'service'))
        counts['center_upstairs_trim' if upstairs else 'service_room_trim'] += 1
    return counts


def gate_desk(image, draw, edges):
    desk = room_trim(image, draw, edges, 'gate')
    d = draw(desk)
    d.rectangle((1, 4, 14, 13), fill='#504050', outline='#393749')
    d.rectangle((1, 3, 14, 8), fill='#ab8869', outline='#d7bd99')
    d.line((3, 9, 12, 9), fill='#765a50')
    d.rectangle((8, 4, 11, 6), fill='#495d64')
    d.line((9, 4, 11, 4), fill='#cedcc6')
    return desk


def gate_mat(floor, draw, joins):
    d = draw(floor)
    bounds = (0 if joins & WEST else 1, 0 if joins & NORTH else 1,
              15 if joins & EAST else 14, 15 if joins & SOUTH else 14)
    left, top, right, bottom = bounds
    d.rectangle(bounds, fill='#d54941')
    for side, line in ((NORTH, (left, top, right, top)), (EAST, (right, top, right, bottom)),
                       (SOUTH, (left, bottom, right, bottom)), (WEST, (left, top, left, bottom))):
        if not joins & side:
            d.line(line, fill='#884344')
    d.line((6, 7, 9, 7), fill='#fff1cc')
    return floor


def gatehouse(m, render, put, image, draw):
    from .johto_polish_m5 import floor_component

    name = m.evidence['name']
    native_gate = name != 'VictoryRoad_Gatehouse'
    floor = 0x204 if native_gate else 0x203
    before = tuple(m.blocks)
    reachable = floor_component(m.width, before, m.warps.keys() | m.occupied)
    padding = clear_detached_floor(m, before, floor, reachable, put, image)
    # Keep the Victory Road checkpoint's existing building and wall fixtures.
    walls = {point: sides for point, _, sides in exposed_solids(
        m, before, set(word & MASK for word in before) if native_gate else {0x200, 0x201},
        reachable.__contains__) if point not in m.occupied}
    desk = max(walls, key=lambda p: (
        walls[p] in (EAST, WEST),
        min(abs(p[0] - x) + abs(p[1] - y) for x, y in m.warps),
        -p[1], -p[0]), default=None)
    for point, edges in walls.items():
        graphic = gate_desk(image, draw, edges) if point == desk else room_trim(image, draw, edges, 'gate')
        put(m, point, graphic)

    exits = {p: w['dest_map'] for p, w in m.warps.items()}
    for point, destination in exits.items():
        joins = edge_mask(point, lambda p: exits.get(p) == destination)
        put(m, point, gate_mat(render(name, floor).copy(), draw, joins))
    return dict(gatehouse_padding=padding, gatehouse_walls=len(walls),
                gatehouse_desks=int(desk is not None), gatehouse_mat_triggers=len(exits))
