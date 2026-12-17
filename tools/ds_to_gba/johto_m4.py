"""M4-only HGSS Johto/Indigo foundation; all assets are generated in staging.

The M2b converter runs unchanged first. This append-only pass runs after M3 so
neither old map IDs nor old region section IDs can move.
"""

from collections import deque
from dataclasses import replace
import json
from pathlib import Path
from struct import pack

from . import pilot
from .johto import (
    MAPS as LEGACY,
    EXTERIORS as OLD_EXTERIORS,
    constant,
    map_id,
    BEHAVIORS,
    encounter_table,
)
from .johto_art import ArtPair, NativeArt, write_art
from .johto_exterior import render_exterior, neighbors, FACADES, Facade, facade_kind, WATER
from .johto_interior import (
    center_emblem,
    render_interior,
    room_floor,
    room_kind,
    ROOMS,
    Room,
    exit_mat,
)
from .johto_gameplay import map_gameplay
from .johto_m4_exterior import COLORS, dress_den, ground, prepare_exterior, render_biome
from .johto_m4_land import ExteriorLand
from .johto_m4_pixels import IndexedArt
from .johto_m4_rooms import THEMES, puzzle_geometry, render_themed, room_theme
from .m3 import object_event

OLIVINE_FERRY = (27, 22)

TOWNS = (
    ('AzaleaTown', 'AZALEA'),
    ('GoldenrodCity', 'GOLDENROD'),
    ('EcruteakCity', 'ECRUTEAK'),
    ('OlivineCity', 'OLIVINE'),
    ('CianwoodCity', 'CIANWOOD'),
    ('MahoganyTown', 'MAHOGANY'),
    ('BlackthornCity', 'BLACKTHORN'),
)
ROUTES = tuple(range(32, 47)) + (27, 26)
EXTRA = [(f'Route{n}', f'ROUTE_{n}', f'ROUTE_{n}') for n in ROUTES]
EXTRA += [(name, source, constant(name)) for name, source in TOWNS]
EXTRA += [
    ('LakeOfRage', 'LAKE_OF_RAGE', 'LAKE_OF_RAGE'),
    ('IndigoPlateau', 'INDIGO_PLATEAU', 'INDIGO_PLATEAU'),
]
EXTERIORS = OLD_EXTERIORS | {m[0] for m in EXTRA}
for town, source in TOWNS:
    for suffix, donor in (
        ('PokemonCenter_1F', 'POKECENTER_1F'),
        ('PokemonCenter_2F', 'POKECENTER_B1F'),
    ):
        EXTRA.append((town + '_' + suffix, source + '_' + donor, constant(town)))
    if source not in ('CIANWOOD', 'MAHOGANY', 'GOLDENROD'):
        EXTRA.append((town + '_Mart', source + '_POKEMART', constant(town)))
    gym = {'AZALEA': 'AZALEA_GYM_ENTRANCE', 'MAHOGANY': 'MAHOGANY_GYM_ROOM_1'}.get(
        source, source + '_GYM'
    )
    EXTRA.append((town + '_Gym', gym, constant(town)))

# Explicit names are stable save-facing registry entries, never sorted by donor ID.
ROOM_DATA = '''
UnionCave_1F UNION_CAVE_1F UNION_CAVE
SlowpokeWell_Entrance SLOWPOKE_WELL_ENTRANCE SLOWPOKE_WELL
SlowpokeWell_B1F SLOWPOKE_WELL_B1F SLOWPOKE_WELL
AzaleaTown_KurtsHouse AZALEA_KURT_HOUSE AZALEA_TOWN
AzaleaTown_GymArena AZALEA_GYM AZALEA_TOWN
IlexForest ILEX_FOREST ILEX_FOREST
IlexForest_South_Gatehouse AZALEA_ILEX_FOREST_GATEHOUSE ILEX_FOREST
IlexForest_North_Gatehouse ROUTE_34_ILEX_FOREST_GATEHOUSE ILEX_FOREST
Route34_DayCare ROUTE_34_DAYCARE ROUTE_34
GoldenrodCity_Mart GOLDENROD_DEPARTMENT_STORE_1F GOLDENROD_CITY
GoldenrodCity_MagnetTrainStation GOLDENROD_MAGNET_TRAIN_STATION_1F GOLDENROD_CITY
Route35_Gatehouse ROUTE_35_GOLDENROD_GATEHOUSE ROUTE_35
NationalPark NATIONAL_PARK NATIONAL_PARK
NationalPark_South_Gatehouse ROUTE_35_NATIONAL_PARK_POKEATHALON_GATEHOUSE NATIONAL_PARK
NationalPark_East_Gatehouse ROUTE_36_NATIONAL_PARK_GATEHOUSE NATIONAL_PARK
VioletCity_West_Gatehouse VIOLET_ROUTE_36_GATEHOUSE VIOLET_CITY
Route29_North_Gatehouse ROUTE_29_ROUTE_46_GATEHOUSE ROUTE_29
Route38_Gatehouse ROUTE_38_ECRUTEAK_GATEHOUSE ROUTE_38
Route42_Gatehouse ROUTE_42_ECRUTEAK_GATEHOUSE ROUTE_42
BurnedTower_1F BURNED_TOWER_1F BURNED_TOWER
BurnedTower_B1F BURNED_TOWER_B1F BURNED_TOWER
EcruteakCity_DanceTheater ECRUTEAK_DANCE_THEATER ECRUTEAK_CITY
OlivineLighthouse_Exterior OLIVINE_LIGHTHOUSE_EXTERIOR OLIVINE_LIGHTHOUSE
OlivineLighthouse_6F OLIVINE_LIGHTHOUSE_LIGHT_ROOM OLIVINE_LIGHTHOUSE
OlivineHarbor_Gatehouse SS_AQUA_OLIVINE_PORT_INTERIOR OLIVINE_HARBOR
OlivineHarbor SS_AQUA_OLIVINE_PORT_EXTERIOR OLIVINE_HARBOR
CianwoodCity_Mart CIANWOOD_PHARMACY CIANWOOD_CITY
MtMortar_1F MOUNT_MORTAR_1F_ENTRANCE MT_MORTAR
MahoganyTown_Mart MAHOGANY_SOUVENIR_SHOP MAHOGANY_TOWN
MahoganyTown_GymRoom2 MAHOGANY_GYM_ROOM_2 MAHOGANY_TOWN
MahoganyTown_GymLeaderRoom MAHOGANY_GYM_LEADER_ROOM MAHOGANY_TOWN
Route43_South_Gatehouse ROUTE_43_MAHOGANY_GATEHOUSE ROUTE_43
Route43_North_Gatehouse ROUTE_43_GATEHOUSE ROUTE_43
DragonsDen_Entrance DRAGONS_DEN_ENTRANCE DRAGONS_DEN
DragonsDen_1F DRAGONS_DEN DRAGONS_DEN
DragonsDen_Shrine DRAGONS_DEN_SHRINE DRAGONS_DEN
BlackthornCity_MoveReminderHouse BLACKTHORN_MOVE_TUTOR_HOUSE BLACKTHORN_CITY
TohjoFalls TOHJO_FALLS TOHJO_FALLS
VictoryRoad_Gatehouse ROUTE_22_POKEMON_LEAGUE_RECEPTION_GATE VICTORY_ROAD
IndigoPlateau_PokemonCenter_1F POKEMON_LEAGUE_ENTRANCE INDIGO_PLATEAU
'''
EXTRA += [tuple(line.split()) for line in ROOM_DATA.splitlines() if line.strip()]
for prefix, donor, section, floors in (
    ('RadioTower', 'GOLDENROD_RADIO_TOWER', 'RADIO_TOWER', ('1F', '2F', '3F', '4F', '5F')),
    (
        'OlivineLighthouse',
        'OLIVINE_LIGHTHOUSE',
        'OLIVINE_LIGHTHOUSE',
        ('1F', '2F', '3F', '4F', '5F'),
    ),
    ('RocketHQ', 'TEAM_ROCKET_HEADQUARTERS', 'ROCKET_HQ', ('B1F', 'B2F', 'B3F')),
    ('IcePath', 'ICE_PATH', 'ICE_PATH', ('1F', 'B1F', 'B2F', 'B3F')),
    ('VictoryRoad', 'VICTORY_ROAD', 'VICTORY_ROAD', ('1F', '2F', '3F')),
):
    EXTRA += [(prefix + '_' + floor, donor + '_' + floor, section) for floor in floors]
for leader in ('Will', 'Koga', 'Bruno', 'Karen', 'Lance'):
    EXTRA.append(
        (
            'IndigoPlateau_' + leader + 'Room',
            'POKEMON_LEAGUE_' + leader.upper() + '_ROOM',
            'INDIGO_PLATEAU',
        )
    )
EXTRA.append(('IndigoPlateau_HallOfFame', 'POKEMON_LEAGUE_HALL_OF_FAME', 'INDIGO_PLATEAU'))
EXTRA += [
    ('Route32_PokemonCenter_1F', 'ROUTE_32_POKECENTER_1F', 'ROUTE_32'),
    ('Route32_PokemonCenter_2F', 'ROUTE_32_POKECENTER_B1F', 'ROUTE_32'),
]
EXTRA += [('RadioTower_ObservationDeck', 'GOLDENROD_RADIO_TOWER_OBSERVATION_DECK', 'RADIO_TOWER'),
          ('GoldenrodCity_FlowerShop', 'GOLDENROD_FLOWER_SHOP', 'GOLDENROD_CITY')]
MAPS = LEGACY + tuple(EXTRA)
EXTERIORS |= {'NationalPark', 'IlexForest', 'OlivineHarbor', 'OlivineLighthouse_Exterior'}
FIRST_GROUP_COUNT = 125
EXTERIOR_IDS = {map_id(name) for name in EXTERIORS}


# Section/landing map and its position on the Johto Fly map (28 by 15).
FLY_POINTS = {
    'NewBarkTown': (22, 11),
    'CherrygroveCity': (17, 11),
    'VioletCity': (14, 7),
    'AzaleaTown': (11, 12),
    'GoldenrodCity': (8, 9),
    'EcruteakCity': (11, 5),
    'OlivineCity': (5, 6),
    'CianwoodCity': (2, 10),
    'MahoganyTown': (16, 5),
    'LakeOfRage': (16, 2),
    'BlackthornCity': (21, 5),
    'IndigoPlateau': (25, 3),
    'Route32': (14, 10),
}


def fly_flag(name):
    return 'FLAG_VISITED_JOHTO_' + constant(name)


def add_visit_hook(scripts, label, destination, center):
    flag = fly_flag(destination)
    if center:
        return scripts.replace(
            f'{label}_SetRespawn:\n', f'{label}_SetRespawn:\n\tsetflag {flag}\n'
        ).replace(
            f'{label}_MapScripts::\n',
            f'{label}_MapScripts::\n\tmap_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume\n',
        )
    return (
        scripts.replace(
            f'{label}_MapScripts::\n',
            f'{label}_MapScripts::\n\tmap_script MAP_SCRIPT_ON_TRANSITION, {label}_MarkVisited\n',
        )
        + f'\n{label}_MarkVisited:\n\tsetflag {flag}\n\tend\n'
    )


def install_fly(tree, maps, sections, heals):
    from PIL import Image, ImageDraw

    by_name = {m['name']: m for m in maps}
    entries = []
    section_ids = {s['id']: s for s in sections}
    cursor = {}
    for index, (name, point) in enumerate(FLY_POINTS.items()):
        m = by_name[name]
        section = 'MAPSEC_JOHTO_' + m['section']
        flag = fly_flag(name)
        pilot.append(tree / 'include/constants/flags.h', f'#define {flag} 0x{0x493 + index:X}')
        heal = 'HEAL_LOCATION_FLY_JOHTO_' + constant(name)
        # A clear floor square next to the Center's exterior warp (or a town/route
        # entrance) provides the same landing spot regardless of the origin map.
        preferred = next(
            ((w['x'], w['y'] + 1) for w in m['warps'] if 'POKEMON_CENTER_1F' in w['dest_map']),
            (
                (*m['connection_anchors'][0],)
                if m['connection_anchors']
                else (m['width'] // 2, m['height'] // 2)
            ),
        )
        warps = {(w['x'], w['y']) for w in m['warps']}
        map_data = json.loads((tree / 'data/maps' / ('Johto_' + name) / 'map.json').read_text())
        occupied = warps | {(o['x'], o['y']) for o in map_data['object_events']}
        width = m['width']
        floor = {(i % width, i // width) for i, b in enumerate(m['blocks']) if walkable(b)}
        connected = room_floor(floor, warps | set(m['connection_anchors']))
        px, py = preferred
        x, y = min(
            (
                (x, y)
                for x, y in connected
                if (x, y) not in occupied
                # Emerald passes HealLocation coordinates through signed 8-bit warp arguments.
                and 0 < x < min(width - 1, 128)
                and 0 < y < min(m['height'] - 1, 128)
                and m['blocks'][y * width + x] & 1023 < 3
            ),
            key=lambda p: (abs(p[0] - px) + abs(p[1] - py), p),
        )
        heals.append(dict(id=heal, map=map_id(name), x=x, y=y))
        entries.append(f'    X({section}, {flag}, {map_id(name)}, {heal})')
        mx, my = point
        section_ids[section].update(x=mx, y=my)
        cursor[point] = section
    (tree / 'include/horizon_johto_fly.h').write_text(
        '#define HORIZON_JOHTO_FLY_POINTS(X)' + ' \\\n' + ' \\\n'.join(entries) + '\n'
    )
    (tree / 'src/data/region_map/johto_fly_layout.h').write_text(
        'static const mapsec_u16_t sJohtoFlyLayout[MAP_HEIGHT][MAP_WIDTH] = {\n'
        + ''.join(
            '    {' + ', '.join(cursor.get((x, y), 'MAPSEC_NONE') for x in range(28)) + '},\n'
            for y in range(15)
        )
        + '};\n'
    )

    # Native region-map background slots start at palette color 112. Build
    # an affine tilemap from a compact schematic with the same cursor grid.
    directory = tree / 'graphics/pokenav/region_map'
    palette = Image.open(directory / 'map.png').getpalette()
    # Emerald's BG2 uses screen size 2: 64 rows of 64 affine tiles.
    graphic = Image.new('P', (512, 512))
    graphic.putpalette(palette)
    draw = ImageDraw.Draw(graphic)
    draw.rectangle((0, 0, 239, 143), fill=0x71)
    draw.polygon(
        [
            (28, 37),
            (85, 26),
            (219, 24),
            (229, 59),
            (197, 115),
            (131, 126),
            (78, 124),
            (68, 94),
            (47, 88),
            (40, 75),
            (24, 68),
        ],
        fill=0x7A,
        outline=0x7D,
        width=2,
    )
    draw.ellipse((12, 86, 43, 117), fill=0x7A, outline=0x7D, width=2)
    links = (
        (
            'CianwoodCity',
            'OlivineCity',
            'EcruteakCity',
            'MahoganyTown',
            'BlackthornCity',
            'IndigoPlateau',
        ),
        ('LakeOfRage', 'MahoganyTown'),
        ('EcruteakCity', 'GoldenrodCity', 'AzaleaTown', 'Route32', 'VioletCity', 'EcruteakCity'),
        ('Route32', 'CherrygroveCity', 'NewBarkTown'),
    )
    for line in links:
        points = [(12 + FLY_POINTS[name][0] * 8, 20 + FLY_POINTS[name][1] * 8) for name in line]
        draw.line(points, fill=0x7D, width=3)
        draw.line(points, fill=0x82, width=1)
    tiles, indexes = {}, []
    for y in range(0, graphic.height, 8):
        for x in range(0, graphic.width, 8):
            tile = graphic.crop((x, y, x + 8, y + 8)).tobytes()
            indexes.append(tiles.setdefault(tile, len(tiles)))
    sheet = Image.frombytes('P', (8, len(tiles) * 8), b''.join(tiles))
    sheet.putpalette(palette)
    sheet.save(directory / 'map_johto.png')
    (directory / 'map_johto.bin').write_bytes(bytes(indexes))


def packed_id(index):
    return (
        (75 << 8 | index) if index < FIRST_GROUP_COUNT else (78 << 8 | (index - FIRST_GROUP_COUNT))
    )


def walkable(block):
    return not block & 0xC00


def repair_paths(m):
    """Replace DS-only puzzle obstacles along minimal paths between warp anchors.

    The foundation has no DS moving platforms, Strength boulders, jump scripts,
    or ice puzzle objects. Keep terrain elsewhere and record every carved cell.
    """
    anchors = [(w['x'], w['y']) for w in m['warps']] + m.get('connection_anchors', [])
    if not anchors:
        return []
    width, height = m['width'], m['height']
    connected = set()
    changed = []

    def flood(start):
        queue = deque([start])
        connected.add(start)
        while queue:
            for x, y in neighbors(*queue.popleft()):
                if (
                    0 <= x < width
                    and 0 <= y < height
                    and (x, y) not in connected
                    and walkable(m['blocks'][y * width + x])
                ):
                    connected.add((x, y))
                    queue.append((x, y))

    flood(anchors[0])
    import heapq

    for anchor in anchors[1:]:
        if anchor in connected:
            continue
        queue = [(0, anchor)]
        cost = {anchor: 0}
        parent = {anchor: None}
        while queue:
            distance, point = heapq.heappop(queue)
            if distance != cost[point]:
                continue
            if point in connected:
                while point is not None:
                    x, y = point
                    i = y * width + x
                    if not walkable(m['blocks'][i]):
                        m['blocks'][i] = 0x3000
                        changed.append(point)
                    point = parent[point]
                flood(anchor)
                break
            for p in neighbors(*point):
                x, y = p
                if not 0 <= x < width or not 0 <= y < height:
                    continue
                score = distance + (
                    1
                    if walkable(m['blocks'][y * width + x])
                    else 100000 if p in m.get('facades', {}) else 80
                )
                if score < cost.get(p, 10**9):
                    cost[p] = score
                    parent[p] = point
                    heapq.heappush(queue, (score, p))
    # At least one adjacent step must be available even for a sole entry.
    for x, y in anchors:
        if not any(
            0 <= a < width and 0 <= b < height and walkable(m['blocks'][b * width + a])
            for a, b in neighbors(x, y)
        ):
            m['blocks'][(y + 1) * width + x] = 0x3000
            changed.append((x, y + 1))
    return changed


def style_for(name):
    if name == 'DragonsDen_Shrine':
        return 'Shrine'
    if name.startswith('IcePath'):
        return 'Ice'
    if name.startswith(
        ('UnionCave', 'SlowpokeWell', 'MtMortar', 'DragonsDen', 'TohjoFalls', 'VictoryRoad_')
    ) and not name.endswith('Gatehouse'):
        return 'Cave'
    if name.startswith('IndigoPlateau_') and not 'PokemonCenter' in name:
        return 'League'
    if name.startswith('BurnedTower'):
        return 'Burned'
    if name.startswith('RadioTower'):
        return 'Radio'
    if name.startswith(('OlivineLighthouse', 'RocketHQ')):
        return 'Dungeon'
    if name.endswith('GymArena') or 'GymRoom' in name or name.endswith('GymLeaderRoom'):
        return 'Gym'
    return room_kind(name)


CENTER_FIXTURES = {
    (x, 12): number for x, number in enumerate((0x258, 0x221, 0x221, 0x205, 0x221, 0x221, 0x259), 5)
}
CENTER_FIXTURES.update(
    {
        (6, 10): 0x222,
        (7, 10): 0x223,
        (6, 11): 0x22A,
        (7, 11): 0x22B,
        (12, 10): 0x004,
        (2, 10): 0x211,
        (2, 13): 0x226,
        (2, 14): 0x234,
        (13, 15): 0x226,
        (13, 16): 0x234,
        (13, 17): 0x226,
    }
)
MART_FIXTURES = {(3, 5): 0x244, (1, 7): 0x2AC, (2, 7): 0x2A0, (3, 7): 0x2A0, (4, 7): 0x2AD}
MART_FIXTURES.update(
    {
        (x + dx, y + dy): number
        for x, y in ((7, 6), (11, 6))
        for dy, row in enumerate(((0x22B, 0x22C), (0x233, 0x234)))
        for dx, number in enumerate(row)
    }
)
HARBOR_FACADE = Facade(
    'slateport',
    2,
    (
        (0x240, 0x241, 0x241, 0x241, 0x242),
        (0x248, 0x249, 0x249, 0x249, 0x24A),
        (0x250, 0x251, 0x251, 0x251, 0x252),
        (0x258, 0x259, 0x25A, 0x25B, 0x25C),
    ),
)
LEAGUE_FIXTURES = {(2, 5): 0x20C, (10, 5): 0x20D}


def stamp_room(m, left, right, north, south, fixtures):
    width = m['width']
    m['blocks'] = [0x3407] * (width * m['height'])
    for y in range(north + 1, south):
        for x in range(left + 1, right):
            m['blocks'][y * width + x] = 0x3000
    for x, y in fixtures:
        m['blocks'][y * width + x] = 0x3407
    for w in m['warps']:
        m['blocks'][w['y'] * width + w['x']] = 0x3008
    m['room_edges'] = left, right, north, south


def service_geometry(m):
    kind = room_kind(m['name'])
    if kind == 'Center':
        indigo = m['name'] == 'IndigoPlateau_PokemonCenter_1F'
        if indigo:
            north_entry = next(w for w in m['warps'] if w['y'] == 7)
            north_entry.update(x=9, y=8)
        stamp_room(m, 0, 14, 8 if indigo else 9, 25 if indigo else 19, CENTER_FIXTURES)
    elif kind == 'Mart':
        exit_warp = next(w for w in m['warps'] if w['dest_map'] in EXTERIOR_IDS)
        for w in m['warps']:
            if w['y'] < 4:
                w['y'] = 4
        stamp_room(m, 0, 14, 4, exit_warp['y'], MART_FIXTURES)
    elif kind == 'Link':
        for x in (4, 8, 12):
            if not any((w['x'], w['y']) == (x, 7) for w in m['warps']):
                m['blocks'][7 * m['width'] + x] = 0x3407


def service_tile(m, kind, x, y):
    left, right, north, south = m['room_edges']
    if kind == 'Center':
        number = CENTER_FIXTURES.get((x, y))
        if number is not None:
            return number
        if y == north:
            return {left: 0x208, right: 0x20F, 1: 0x209, 12: 0x20C, 13: 0x20D}.get(x, 0x20B)
        return 0x220 if x == left else 0x227 if x == right else 0x202
    number = MART_FIXTURES.get((x, y))
    if number is not None:
        return number
    if y == north:
        return {left: 0x210, right: 0x215, 3: 0x222, 5: 0x223, 10: 0x224}.get(x, 0x213)
    return 0x20A if x == left else 0x20B if x == right else 0x202


def harbor_geometry(m):
    """The apron and main pier support the harbor offices and their entrances."""
    width = m['width']
    warps = {(w['x'], w['y']) for w in m['warps']}
    deck = (
        {
            (x, y)
            for top, bottom, left, right in ((0, 8, 13, 19), (8, 18, 8, 28), (18, 26, 10, 30))
            for y in range(top, bottom)
            for x in range(left, right)
        }
        | m['facades'].keys()
        | warps
    )
    for i in range(len(m['blocks'])):
        point = i % width, i // width
        m['blocks'][i] = (
            0x3008
            if point in warps
            else 0x3407 if point in m['facades'] else 0x300D if point in deck else 0x1004
        )
    m['deck'] = deck


def harbor_art(m, pair, point, block):
    if point in m['facades']:
        return pair.cell(*m['facades'][point], covered=True)
    if point not in m['deck']:
        return pair.cell(0x0A1, behavior=BEHAVIORS[4], covered=True)
    _, e, s, w = (p in m['deck'] for p in neighbors(*point))
    if not s:
        tile = 0x228 if not w else 0x22C if not e else 0x229
    else:
        tile = 0x220 if not w else 0x224 if not e else 0x221
    if block & 1023 == 8:
        # The native deck draws its boards over open water. Put the opaque
        # board course on the ground layer before applying the door mat.
        deck = pair.art(0x221, 'pacifidlog')
        return exit_mat(pair, replace(deck, tiles=deck.tiles[4:] + deck.tiles[:4]), BEHAVIORS[8])
    return pair.cell(tile, 'pacifidlog', covered=True)


def lake_geometry(m):
    """Keep the main basin and round off isolated holes and one-tile spurs."""
    width, height = m['width'], m['height']
    anchors = set(m['connection_anchors'])
    water = {(i % width, i // width) for i, b in enumerate(m['blocks']) if b & 1023 in WATER}
    basin = set()
    remaining = water
    while remaining:
        part = room_floor(remaining, [min(remaining)])
        if len(part) > len(basin):
            basin = part
        remaining -= part
    for _ in range(2):
        basin = {
            (x, y)
            for y in range(height)
            for x in range(width)
            if (x, y) not in anchors
            and (sum(p in basin for p in neighbors(x, y)) >= (2 if (x, y) in basin else 3))
        }
    for i, b in enumerate(m['blocks']):
        point = i % width, i // width
        if point in basin:
            m['blocks'][i] = 0x1004
        elif b & 1023 in WATER or (b & 1023 == 7 and any(p in basin for p in neighbors(*point))):
            m['blocks'][i] = 0x3000


def lake_bank(terrain, x, y, behavior, pair):
    """Compose the banks where land and water share an edge."""

    def land(dx, dy):
        return terrain.get((x + dx, y + dy), 4) not in WATER

    base = pair.art(0x0A1)
    lower, upper = list(base.tiles[:4]), list(base.tiles[4:])
    for i, (dx, dy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        h, v = land(dx, 0), land(0, dy)
        if h and v:
            tile = (0x0C8, 0x0CA, 0x0D8, 0x0DA)[i]
        elif h:
            tile = 0x0D0 if dx < 0 else 0x0D2
        elif v:
            tile = 0x0C9 if dy < 0 else 0x0D9
        else:
            continue
        native = pair.art(tile)
        lower[i], upper[i] = native.tiles[i], native.tiles[4 + i]
    return pair.register(replace(base, tiles=tuple(lower + upper), behavior=behavior, layer_type=1))


def render(tree, maps):
    native = NativeArt(tree)
    pairs = {}
    budgets = {}
    allow = {}
    artists = {}
    rooms = dict(
        ROOMS,
        Cave=Room('cave', 0x211, (0x208, 0x210), (0x208, 0x210)),
    )
    from .johto_native_slice import SLICE_MAPS, render_native_slice, repack_outdoors, reconcile_connections
    from .johto_native_exteriors import render_native_exteriors
    from .johto_native_interiors import render_native_interior
    allow.update(render_native_exteriors(tree, maps, budgets, EXTERIORS))
    for m in maps:
        if m["name"] in EXTERIORS and m["name"] not in SLICE_MAPS:
            continue
        if m["name"] in SLICE_MAPS:
            allow[m["name"]] = render_native_slice(tree, m, budgets)
            continue
        if room_theme(m['name']):
            allow[m['name']] = render_native_interior(tree, m, budgets)
            continue
        kind = (
            'Harbor'
            if m['name'] == 'OlivineHarbor'
            else 'Exterior' if m['name'] in EXTERIORS else room_theme(m['name']) or style_for(m['name'])
        )
        # Independent banks per style avoid mixing incompatible secondary palettes.
        pair = pairs.setdefault(
            kind,
            ArtPair(
                native,
                'general' if kind in ('Exterior', 'Harbor', 'Cave') else 'building',
                style='outdoor' if kind in ('Exterior', 'Harbor') else '',
            ),
        )
        width = m['width']
        blocks = m['blocks']
        points = [(i % width, i // width) for i in range(len(blocks))]
        warps = {(w['x'], w['y']): w for w in m['warps']}
        if kind in THEMES:
            if kind not in artists:
                artists[kind] = IndexedArt(pair, THEMES[kind].colors, secondary_only=True)
            cells, m['art_roles'] = render_themed(m, kind, artists[kind])
        elif kind == 'Harbor':
            cells = [harbor_art(m, pair, p, b) for p, b in zip(points, blocks, strict=True)]
        elif kind == 'Exterior':
            raise AssertionError(f'{m["name"]}: exterior missed the native compiler')
        elif kind in ('Center', 'Mart'):
            left, right, north, south = m['room_edges']
            cells = [pair.black] * len(blocks)
            for i, (x, y) in enumerate(points):
                if left <= x <= right and north <= y <= south:
                    if walkable(blocks[i]):
                        continue
                    number = service_tile(m, kind, x, y)
                    if number is not None:
                        cells[i] = pair.cell(number, rooms[kind].source, covered=True)
        elif kind == 'Cave':
            room = rooms[kind]
            cells = [
                pair.cell(room.floor if walkable(b) else 0x219, room.source, covered=True)
                for b in blocks
            ]
        else:
            cells = list(render_interior(m, kind, pair))
        for i, b in enumerate(blocks):
            if not walkable(b):
                continue
            semantic = b & 1023
            behavior = BEHAVIORS[semantic]
            x, y = points[i]
            if kind == 'Exterior' and semantic in (8, 9):
                cells[i] = exit_mat(pair, pair.art(0x121, 'petalburg'), behavior)
            elif kind not in ('Exterior', 'Harbor') and kind not in THEMES:
                room = rooms[kind]
                base = pair.art(room.floor, room.source, room.style)
                if not any(r.tile for r in base.tiles[:4]):
                    base = replace(base, tiles=base.tiles[4:] + base.tiles[:4])
                if kind == 'Cave' and semantic in WATER:
                    base = pair.art(0x0A1)
                if (x, y) in warps:
                    cells[i] = exit_mat(pair, base, behavior)
                elif kind == 'Center' and 7 <= x <= 9 and 14 <= y <= 16:
                    cells[i] = center_emblem(pair, base, x - 7, y - 14)
                else:
                    cells[i] = pair.register(replace(base, behavior=behavior, layer_type=1))
        if kind in ('Exterior', 'Harbor'):
            if kind not in artists:
                artists[kind] = IndexedArt(pair, COLORS)
            cells, m['art_roles'], m['land_models'] = render_biome(m, artists[kind], cells)
        elif m['name'] == 'DragonsDen_1F':
            m['art_roles'] = dress_den(m, IndexedArt(pair, COLORS), cells)
        safe = {cell for block, cell in zip(blocks, cells, strict=True) if walkable(block)}
        # Explicit compiled service behaviors apply only to blocked geometry.
        service = room_kind(m['name'])
        if service in ('Center', 'Link', 'Mart'):
            points = (
                [(x, 12) for x in range(5, 12)]
                if service == 'Center'
                else [(x, 7) for x in ((4, 8, 12) if service == 'Link' else range(1, 5))]
            )
            for x, y in points:
                i = y * m['width'] + x
                if m['blocks'][i] & 0xC00:
                    cell = cells[i]
                    bank = pair.primary if cell < 512 else pair.secondary
                    cells[i] = pair.register(replace(bank.cells[cell & 511], behavior=0x80))
        m['visual_blocks'] = [(b & 0xFC00) | c for b, c in zip(m['blocks'], cells, strict=True)]
        m['visual_border'] = 0x3400 | (
            pair.cell(0x202, 'petalburg')
            if kind == 'Exterior'
            else pair.cell(0x0A1) if kind == 'Harbor' else pair.black
        )
        if m['name'] == 'GoldenrodCity':
            m['visual_border'] = 0x3400 | artists[kind].cell(ground('wall'))
        m['visual_tilesets'] = ['M4' + kind, 'M4' + kind]
        m['visual_style'] = kind
        allow[m['name']] = sorted(safe)
    for kind, pair in pairs.items():
        if kind == "Exterior":
            repack_outdoors(tree, pair, maps, budgets)
            for m in maps:
                if m.get("visual_style") == "Exterior" and m["name"] not in SLICE_MAPS:
                    allow[m["name"]] = sorted({v & 1023 for b, v in zip(m["blocks"], m["visual_blocks"]) if walkable(b)})
            continue
        for bank in (pair.primary, pair.secondary):
            if not bank.palettes:
                bank.palettes.append(((0, 0, 0),) * 16)
        try:
            write_art(tree, pair, 'M4' + kind, 'M4' + kind, budgets)
        except ValueError as error:
            raise ValueError(
                f'{kind}: {len(pair.primary.tiles)}/{len(pair.primary.palettes)} primary; {len(pair.secondary.tiles)}/{len(pair.secondary.palettes)} secondary: {error}'
            ) from error
    seam_maps = reconcile_connections(maps)
    for m in maps:
        if m["name"] in seam_maps:
            allow[m["name"]] = sorted({v & 1023 for b,v in zip(m["blocks"],m["visual_blocks"]) if walkable(b)})
    return budgets, allow


def wire(maps):
    by_source = {m['source']: m for m in maps}
    excluded = []
    lookup = {}
    for m in maps:
        m['closed_doors'] = []
        for i, event in enumerate(m['events'].get('warps', [])):
            if not pilot.event_inside(m, event):
                continue
            x, y = pilot.local_position(m, event)
            if event['header'] not in by_source:
                excluded.append(
                    dict(map=m['name'], source_index=i, destination=event['header'], x=x, y=y)
                )
                m['closed_doors'].append(dict(x=x, y=y, dest_map=event['header']))
                m['blocks'][y * m['width'] + x] = 0x3407
                continue
            lookup[m['source'], i] = len(m['warps'])
            m['warps'].append(
                dict(
                    x=x,
                    y=y,
                    elevation=0,
                    dest_map=map_id(by_source[event['header']]['name']),
                    dest_warp_id='0',
                    source_index=i,
                )
            )
            m['blocks'][y * m['width'] + x] = 0x3008
    for m in maps:
        for i, w in enumerate(m['warps']):
            event = m['events']['warps'][w['source_index']]
            target = by_source[event['header']]
            anchor = event['anchor']
            if (target['source'], anchor) not in lookup:
                raise ValueError(f"Missing anchor {m['name']} -> {target['name']}:{anchor}")
            w['dest_warp_id'] = str(lookup[target['source'], anchor])
    # HGSS has many-to-one double doors, drop holes and one-way League exits.
    # GBA foundations use explicit reciprocal anchors for safe backtracking.
    by_id = {map_id(m['name']): m for m in maps}
    paired = set()
    originals = [(m, i, w) for m in maps for i, w in enumerate(m['warps'])]
    for m, i, w in originals:
        key = (m['name'], i)
        if key in paired:
            continue
        target = by_id[w['dest_map']]
        j = int(w['dest_warp_id'])
        reverse = target['warps'][j]
        if (target['name'], j) in paired or reverse['dest_map'] != map_id(m['name']):
            occupied = {(v['x'], v['y']) for v in target['warps']}
            ax, ay = reverse['x'], reverse['y']
            options = [
                (abs(x - ax) + abs(y - ay), y, x)
                for y in range(1, target['height'] - 1)
                for x in range(1, target['width'] - 1)
                if (x, y) not in occupied and walkable(target['blocks'][y * target['width'] + x])
            ]
            _, y, x = min(options)
            j = len(target['warps'])
            reverse = dict(
                x=x,
                y=y,
                elevation=0,
                dest_map=map_id(m['name']),
                dest_warp_id=str(i),
                source_index=-1,
            )
            target['warps'].append(reverse)
            target['blocks'][y * target['width'] + x] = 0x3008
            w['dest_warp_id'] = str(j)
        reverse['dest_warp_id'] = str(i)
        paired.add(key)
        paired.add((target['name'], j))
    return excluded


def connect_approaches(maps):
    by_id = {map_id(m['name']): m for m in maps}
    for m in maps:
        m['connection_anchors'] = []
    for a in maps:
        for c in a['connections']:
            b = by_id[c['map']]
            if a['name'] > b['name']:
                continue
            direction = c['direction']
            offset = c['offset']
            options = []
            for k in range(a['height'] if direction in ('left', 'right') else a['width']):
                if direction in ('left', 'right'):
                    p = (0 if direction == 'left' else a['width'] - 1, k)
                    q = (b['width'] - 1 if direction == 'left' else 0, k - offset)
                else:
                    p = (k, 0 if direction == 'up' else a['height'] - 1)
                    q = (k - offset, b['height'] - 1 if direction == 'up' else 0)
                if not 0 <= q[0] < b['width'] or not 0 <= q[1] < b['height']:
                    continue
                score = sum(
                    not walkable(m['blocks'][y * m['width'] + x]) for m, (x, y) in ((a, p), (b, q))
                )
                options.append(
                    (
                        score,
                        abs(
                            k - (a['height'] if direction in ('left', 'right') else a['width']) // 2
                        ),
                        p,
                        q,
                    )
                )
            _, _, p, q = min(options)
            for m, (x, y) in ((a, p), (b, q)):
                m['connection_anchors'].append((x, y))
                if not walkable(m['blocks'][y * m['width'] + x]):
                    m['blocks'][y * m['width'] + x] = 0x3000


def convert(tree, donor):
    maps = pilot.read_maps(donor, MAPS)
    # Emerald's padded map buffer is 10,240 metatiles. HGSS National Park's
    # 96x96 outer matrix includes unused margins; retain its complete central
    # park and all four gate anchors in an 80x80 GBA footprint (8,930 padded).
    park = next(m for m in maps if m['name'] == 'NationalPark')
    for key in ('raw', 'blocks'):
        park[key] = [park[key][y * 96 + x] for y in range(8, 88) for x in range(80)]
    park['width'] = park['height'] = 80
    park['origin'] = (park['origin'][0], park['origin'][1] + 8)
    for m in maps:
        if (m['width'] + 15) * (m['height'] + 14) > 10240:
            raise ValueError(f"Emerald map buffer exceeded: {m['name']}")
    # pilot's connection finder deliberately uses only its frozen M2b exterior set.
    exterior = [m for m in maps if m['name'] in EXTERIORS]
    for a in exterior:
        ax, ay = a['origin']
        for b in exterior:
            if a is b:
                continue
            bx, by = b['origin']
            direction = None
            if max(ay, by) < min(ay + a['height'], by + b['height']):
                if ax + a['width'] == bx:
                    direction, offset = 'right', by - ay
                elif bx + b['width'] == ax:
                    direction, offset = 'left', by - ay
            if max(ax, bx) < min(ax + a['width'], bx + b['width']):
                if ay + a['height'] == by:
                    direction, offset = 'down', bx - ax
                elif by + b['height'] == ay:
                    direction, offset = 'up', bx - ax
            # Only the shared outdoor matrix is eligible for seamless connections.
            if (
                direction
                and a['name']
                not in {'IlexForest', 'NationalPark', 'OlivineHarbor', 'OlivineLighthouse_Exterior'}
                and b['name']
                not in {'IlexForest', 'NationalPark', 'OlivineHarbor', 'OlivineLighthouse_Exterior'}
            ):
                a['connections'].append(
                    dict(map=map_id(b['name']), direction=direction, offset=offset)
                )
    excluded = wire(maps)
    # HGSS routes the deck through a separate elevator map. Retain both donor
    # landings and connect them directly; no existing warp indices change.
    fifth = next(m for m in maps if m['name'] == 'RadioTower_5F')
    deck = next(m for m in maps if m['name'] == 'RadioTower_ObservationDeck')
    for a, b, x, y in ((fifth, deck, 13, 2), (deck, fifth, 8, 12)):
        a['warps'].append(dict(x=x, y=y, elevation=0, dest_map=map_id(b['name']),
                               dest_warp_id=str(len(b['warps']) - (b is fifth)), source_index=-1))
        a['closed_doors'] = [w for w in a['closed_doors'] if (w['x'], w['y']) != (x, y)]
        a['blocks'][y * a['width'] + x] = 0x3008
    fifth['warps'][-1]['dest_warp_id'] = str(len(deck['warps']) - 1)
    deck['warps'][-1]['dest_warp_id'] = str(len(fifth['warps']) - 1)
    excluded = [w for w in excluded if not (w['map'] in ('RadioTower_5F', 'RadioTower_ObservationDeck')
                and w['destination'] == 'MAP_GOLDENROD_RADIO_TOWER_ELEVATOR')]
    route36 = next(m for m in maps if m['name'] == 'Route36')
    # HGSS has two vertical door tiles. Stamp their shared gatehouse once;
    # stamping it a second time covers the donor dry approach at (94,22).
    route36['shared_facade_landings'] = {(95, 23)}
    route42 = next(m for m in maps if m['name'] == 'Route42')
    # The donor hiker spawns on the cave warp before walking out. Separate the
    # stationary native handoff from the door, retaining the same warp index.
    door = next(w for w in route42['warps'] if (w['x'], w['y']) == (20, 11))
    door['x'] = 19
    route42['blocks'][11 * route42['width'] + 20] = 0x3000
    route42['blocks'][11 * route42['width'] + 19] = 0x3008
    for m in maps:
        anchors = {(w['x'], w['y']) for w in m['warps']}
        for i, b in enumerate(m['blocks']):
            if b & 1023 in (8, 9) and (i % m['width'], i // m['width']) not in anchors:
                m['blocks'][i] = 0x3407
    for m in maps:
        if m['name'] in EXTERIORS:
            normalize_facades(m)
    connect_approaches(maps)
    repairs = {}
    for m in maps:
        service_geometry(m)
        kind = style_for(m['name'])
        if kind == 'League':
            league_geometry(m)
        elif m['name'] == 'OlivineHarbor':
            harbor_geometry(m)
        elif m['name'] == 'LakeOfRage':
            lake_geometry(m)
        repairs[m['name']] = repair_paths(m)
        if kind in ('Ice', 'Radio'):
            width = m['width']
            floor = {(i % width, i // width) for i, b in enumerate(m['blocks']) if walkable(b)}
            connected = room_floor(floor, [(w['x'], w['y']) for w in m['warps']])
            for x, y in floor - connected:
                m['blocks'][y * width + x] = 0x3407
    from .johto_actors import ACTORS, repair_scene_geometry
    repair_scene_geometry(maps, repairs)
    for m in maps:
        puzzle_geometry(m)
    exterior_land = ExteriorLand(donor)
    for m in exterior:
        exterior_land.apply(m)
        protected = {(a['x'], a['y']) for a in ACTORS.values() if a['map'] == m['name']}
        if m['name'] == 'OlivineHarbor':
            protected.add(OLIVINE_FERRY)
        prepare_exterior(m, protected)
    budgets, allow = render(tree, maps)
    groups_path = tree / 'data/maps/map_groups.json'
    groups = json.loads(groups_path.read_text())
    assert len(groups['group_order']) == 78
    assert groups['gMapGroup_Johto'] == ['Johto_' + m[0] for m in LEGACY]
    groups['gMapGroup_Johto'] = ['Johto_' + m['name'] for m in maps[:FIRST_GROUP_COUNT]]
    groups['group_order'].append('gMapGroup_Johto2')
    groups['gMapGroup_Johto2'] = ['Johto_' + m['name'] for m in maps[FIRST_GROUP_COUNT:]]
    assert all(len(groups[g]) <= 126 for g in groups['group_order'])
    pilot.write_json(groups_path, groups)
    layouts_path = tree / 'data/layouts/layouts.json'
    layouts = json.loads(layouts_path.read_text())
    existing = {x['id']: x for x in layouts['layouts']}
    metadata = []
    center_names = []
    for index, m in enumerate(maps):
        name = 'Johto_' + m['name']
        symbol = constant(name)
        directory = tree / 'data/maps' / name
        directory.mkdir(exist_ok=True)
        layout = dict(
            id='LAYOUT_' + symbol,
            name=name + '_Layout',
            width=m['width'],
            height=m['height'],
            primary_tileset='gTileset_Johto' + m['visual_tilesets'][0] + 'Primary',
            secondary_tileset='gTileset_Johto' + m['visual_tilesets'][1] + 'Secondary',
            border_filepath=f'data/layouts/{name}/border.bin',
            blockdata_filepath=f'data/layouts/{name}/map.bin',
            layout_version='emerald',
        )
        if layout['id'] in existing:
            existing[layout['id']].update(layout)
        else:
            layouts['layouts'].append(layout)
        d = tree / 'data/layouts' / name
        d.mkdir(exist_ok=True)
        (d / 'map.bin').write_bytes(pack(f"<{len(m['visual_blocks'])}H", *m['visual_blocks']))
        (d / 'border.bin').write_bytes(pack('<4H', *([m['visual_border']] * 4)))
        is_exterior = m['name'] in EXTERIORS
        # Reuse the authored M2b scripts and NPCs, including Violet’s story arrival.
        # Apply the M4 visit and service hooks after the maps are loaded here.
        if index < len(LEGACY):
            data = json.loads((directory / 'map.json').read_text())
            if m['name'] == 'NewBarkTown':
                data['object_events'] = [
                    obj for obj in data['object_events'] if obj['script'] != 'HorizonM2b_Pier'
                ]
        else:
            data = dict(
                id=map_id(m['name']),
                name=name,
                layout=layout['id'],
                music='MUS_ROUTE101' if is_exterior else 'MUS_PETALBURG_WOODS',
                region='REGION_JOHTO',
                region_map_section='MAPSEC_JOHTO_' + m['section'],
                requires_flash=False,
                weather='WEATHER_SUNNY',
                map_type='MAP_TYPE_ROUTE' if is_exterior else 'MAP_TYPE_INDOOR',
                allow_cycling=is_exterior,
                allow_escaping=False,
                allow_running=True,
                show_map_name=is_exterior,
                battle_scene='MAP_BATTLE_SCENE_NORMAL',
                object_events=[],
                coord_events=[],
                bg_events=[],
            )
            # Reuse production nurse and storage scripts, with map-specific heals.
            kind = room_kind(m['name'])
            if kind == 'Center':
                center_names.append(m['name'].removesuffix('_PokemonCenter_1F'))
            objects, bgs, scripts, music = map_gameplay(m, set())
            if m['name'] == 'OlivineHarbor':
                objects.append(object_event(*OLIVINE_FERRY, 'SAILOR', 'HorizonM3_Pier'))
            if kind in ('Center', 'Link', 'Mart'):
                points = (
                    [(8, 11, 'NURSE', name + '_Nurse')]
                    if kind == 'Center'
                    else (
                        [(x, 6, 'NURSE', 'HorizonM2b_LinkClosed') for x in (4, 8, 12)]
                        if kind == 'Link'
                        else [(3, 8, 'MAN_1', 'HorizonM2b_Clerk')]
                    )
                )
                for x, y, graphic, script in points:
                    objects.append(
                        dict(
                            graphics_id='OBJ_EVENT_GFX_' + graphic,
                            x=x,
                            y=y,
                            elevation=3,
                            movement_type='MOVEMENT_TYPE_FACE_DOWN',
                            movement_range_x=0,
                            movement_range_y=0,
                            trainer_type='TRAINER_TYPE_NONE',
                            trainer_sight_or_berry_tree_id='0',
                            script=script,
                            flag='0',
                        )
                    )
                if kind == 'Center':
                    bgs.append(
                        dict(
                            type='sign',
                            x=12,
                            y=10,
                            elevation=0,
                            player_facing_dir='BG_EVENT_PLAYER_FACING_ANY',
                            script='HorizonM2b_Storage',
                        )
                    )
            # Solid frontier anchors remain inspectable signs.
            for closed in m['closed_doors']:
                bgs.append(
                    dict(
                        type='sign',
                        x=closed['x'],
                        y=closed['y'],
                        elevation=0,
                        player_facing_dir='BG_EVENT_PLAYER_FACING_ANY',
                        script='HorizonM4Johto_Frontier',
                    )
                )
            data.update(object_events=objects, bg_events=bgs, music=music)
            if m['name'] == 'LakeOfRage':
                data['weather'] = 'WEATHER_RAIN'
            (directory / 'scripts.inc').write_text(scripts)
            pilot.append(
                tree / 'data/event_scripts.s', f'\t.include "data/maps/{name}/scripts.inc"'
            )
        center = room_kind(m['name']) == 'Center'
        destination = m['name'].removesuffix('_PokemonCenter_1F')
        if destination in FLY_POINTS:
            script_path = directory / 'scripts.inc'
            script_path.write_text(
                add_visit_hook(script_path.read_text(), name, destination, center)
            )
        if room_kind(m['name']) == 'Mart':
            for obj in data['object_events']:
                if obj['script'] == 'HorizonM2b_Clerk':
                    obj['y'] = 6  # Behind the solid row-7 service counter.
        data.update(
            warp_events=[{k: v for k, v in w.items() if k != 'source_index'} for w in m['warps']],
            connections=m['connections'] or None,
        )
        pilot.write_json(directory / 'map.json', data)
        metadata.append(
            dict(
                name=m['name'],
                id=packed_id(index),
                source=m['source'],
                width=m['width'],
                height=m['height'],
                origin=m['origin'],
                warps=m['warps'],
                connections=m['connections'],
                allowlist=allow[m['name']],
                semantics=[b & 1023 for b in m['blocks']],
                collision=[(b >> 10) & 3 for b in m['blocks']],
                style=m['visual_style'],
                art_roles=m.get('art_roles'),
                land_models=m.get('land_models'),
                frontages=m.get('frontages'),
                native_assembly=m.get('native_assembly'),
                seam_metatiles=m.get('seam_metatiles'),
                repairs=repairs[m['name']],
            )
        )
    pilot.write_json(layouts_path, layouts)
    sections_path = tree / 'src/data/region_map/region_map_sections.json'
    sections = json.loads(sections_path.read_text())
    ids = {s['id'] for s in sections['map_sections']}
    for m in maps:
        key = 'MAPSEC_JOHTO_' + m['section']
        if key not in ids:
            sections['map_sections'].append(dict(id=key, name=m['section'].replace('_', ' ')))
            ids.add(key)
    pilot.append(
        tree / 'data/event_scripts.s',
        'HorizonM4Johto_Frontier::\n\tmsgbox HorizonM4Johto_FrontierText, MSGBOX_SIGN\n\tend\nHorizonM4Johto_FrontierText:\n\t.string "The route ahead is being prepared.\\nPlease return another day.$"',
    )
    pilot.append(
        tree / 'data/event_scripts.s',
        r'''HorizonM4_IndigoGateRefusal::
	msgbox HorizonM4_Text_IndigoGateRefusal, MSGBOX_SIGN
	end
HorizonM4_Text_IndigoGateRefusal::
	.string "Show all eight JOHTO BADGES or\n"
	.string "all eight KANTO BADGES to pass.$"''',
    )
    path = tree / 'include/horizon_johto_maps.h'
    path.write_text(
        '#ifndef HORIZON_JOHTO_MAP_LIST\n#define HORIZON_JOHTO_MAP_LIST(X) \\\n'
        + ' \\\n'.join(
            f'    X({map_id(m["name"])}, {0x01000100+i}u)' for i, m in enumerate(maps) if i > 1
        )
        + '\n#endif\n'
    )
    heals_path = tree / 'src/data/heal_locations.json'
    heals = json.loads(heals_path.read_text())
    for town in center_names:
        name = town + '_PokemonCenter_1F'
        key = map_id(name)
        heals['heal_locations'].append(
            dict(
                id='HEAL_LOCATION_JOHTO_' + constant(town),
                map=key,
                x=8,
                y=13,
                respawn_map=key,
                respawn_npc='1',
                respawn_x=8,
                respawn_y=13,
            )
        )
    install_fly(tree, maps, sections['map_sections'], heals['heal_locations'])
    pilot.write_json(sections_path, sections)
    pilot.write_json(heals_path, heals)
    encounters = install_encounters(tree, donor, maps[len(LEGACY) :])
    pilot.write_json(tree / 'm4-johto-conversion-maps.json', metadata)
    report = dict(
        route36_navigation={
            'floor': [(i % m['width'], i // m['width']) for m in maps if m['name'] == 'Route36'
                      for i, b in enumerate(m['blocks']) if walkable(b) and b & 1023 not in (3, 4)],
            'warps': [(w['x'], w['y']) for m in maps if m['name'] == 'Route36' for w in m['warps']],
        },
        converted_map_count=len(maps),
        new_map_count=len(EXTRA),
        warp_count=sum(len(m['warps']) for m in maps),
        connection_count=sum(len(m['connections']) for m in maps),
        tilesets=budgets,
        excluded_warps=excluded,
        repair_count=sum(map(len, repairs.values())),
        **encounters,
    )
    pilot.write_json(tree / 'm4-johto-conversion-budget.json', report)
    from .johto_story import install
    report["story_actors"] = install(tree, maps)
    from .johto_actors import validate_manifest
    report['actor_manifest'] = validate_manifest(tree, donor, maps)
    return report


def install_encounters(tree, donor, maps):
    import re

    allowed = {
        name
        for name, n in re.findall(
            r'#define (SPECIES_\w+)\s+(\d+)', (donor / 'include/constants/species.h').read_text()
        )
        if 1 <= int(n) <= 493
    }
    entries = {
        e['map']: e
        for e in json.loads((donor / 'files/fielddata/encountdata/gs_enc_data.json').read_text())[
            'encounters'
        ]
    }

    def resolve(v, time):
        if isinstance(v, list):
            return [resolve(a, time) for a in v]
        if not isinstance(v, dict):
            return v
        if 'SOULSILVER' in v:
            return resolve(v['SOULSILVER'], time)
        if time in v:
            return resolve(v[time], time)
        return {k: resolve(a, time) for k, a in v.items()}

    path = tree / 'src/data/wild_encounters.json'
    wild = json.loads(path.read_text())
    converted = []
    for m in maps:
        key = Path(m['events']['header']).stem.removeprefix('event_')
        if key not in entries:
            continue
        for time, label in (
            ('morn', 'Morning'),
            ('day', 'Day'),
            ('day', 'Evening'),
            ('nite', 'Night'),
        ):
            tables = encounter_table(resolve(entries[key], time), allowed, time)
            # HGSS Rock Smash uses 60/40 across two slots. Emerald uses five
            # weights (60/30/5/4/1), so repeat the second species in slots 1–4.
            if 'rock_smash_mons' in tables:
                rock = tables['rock_smash_mons']['mons']
                if len(rock) != 2:
                    raise ValueError(f'Unexpected HGSS Rock Smash slots: {key}')
                tables['rock_smash_mons']['mons'] = [rock[i] for i in (0, 1, 1, 1, 1)]
            if tables:
                converted.append(
                    dict(
                        map=map_id(m['name']),
                        base_label='gJohto' + m['name'] + '_' + label,
                        **tables,
                    )
                )
    wild['wild_encounter_groups'][0]['encounters'].extend(converted)
    pilot.write_json(path, wild)
    return dict(
        encounter_table_count=len(converted),
        encounter_count=sum(
            len(v['mons']) for e in converted for k, v in e.items() if k.endswith('_mons')
        ),
    )


def normalize_facades(m):
    """Native GBA footprints replace DS building meshes, with complete facades.

    Cave/forest mouths remain landscape portals; only buildings receive roofs.
    The walkable exit square is a mat immediately in front of its facade.
    """
    anchors = {(w['x'], w['y']) for w in m['warps']}
    m['facades'] = {}
    cave_words = (
        'UNION_CAVE',
        'SLOWPOKE_WELL',
        'MT_MORTAR',
        'ICE_PATH',
        'DRAGONS_DEN',
        'TOHJO_FALLS',
        'VICTORY_ROAD_1F',
        'ILEX_FOREST',
        'WHIRL_ISLANDS',
        'DARK_CAVE',
        'MOUNT_SILVER_CAVE',
    )
    for w in [w for w in m['warps'] if w['source_index'] >= 0] + m['closed_doors']:
        if (w['x'], w['y']) in m.get('shared_facade_landings', set()):
            continue
        dest = w['dest_map']
        if any(word in dest for word in cave_words) and 'GATEHOUSE' not in dest:
            for dx in (-1, 0, 1):
                x, y = w['x'] + dx, w['y'] - 1
                if 0 <= x < m['width'] and 0 <= y < m['height'] and (x, y) not in anchors:
                    m['facades'][x, y] = (0x079, None)
                    m['blocks'][y * m['width'] + x] = 0x3407
            continue
        facade = HARBOR_FACADE if m['name'] == 'OlivineHarbor' else FACADES[facade_kind(dest)]
        # One full facade stands north of the entrance mat; the native door
        # course remains solid and the mat dispatches the entry in front of it.
        for dy, row in enumerate(facade.rows):
            for dx, number in enumerate(row):
                x = w['x'] + dx - facade.door_column
                y = w['y'] + dy - len(facade.rows)
                if (
                    number is None
                    or not 0 <= x < m['width']
                    or not 0 <= y < m['height']
                    or (x, y) in anchors
                ):
                    continue
                m['facades'][x, y] = (number, facade.source)
                m['blocks'][y * m['width'] + x] = 0x3407
        if w in m['closed_doors']:
            x, y = w['x'], w['y']
            m['facades'][x, y] = (0x121, 'petalburg')


def league_geometry(m):
    """Move each existing portal index into one of two framed doorways."""
    north = [w for w in m['warps'] if w['y'] < 10]
    south = [w for w in m['warps'] if w['y'] >= 10]
    for w, (x, y) in zip(north, ((6, 2), (5, 2), (7, 2))):
        w.update(x=x, y=y)
    south_y = 28 if m['name'] == 'IndigoPlateau_LanceRoom' else 22 if m['name'].endswith('Room') else 10
    for w, (x, y) in zip(south, ((6, south_y), (7, south_y), (5, south_y), (8, south_y))):
        w.update(x=x, y=y)
    stamp_room(m, 0, 12, 2, south_y, LEAGUE_FIXTURES)
