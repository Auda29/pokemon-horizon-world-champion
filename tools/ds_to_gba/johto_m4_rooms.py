"""Draw wall faces, route surfaces, and fixtures from M4 room geometry."""

from dataclasses import dataclass
from functools import lru_cache

from .johto import BEHAVIORS
from .johto_exterior import neighbors
from .johto_interior import room_floor
from .johto_m4_pixels import Canvas, palette


@dataclass(frozen=True)
class Theme:
    colors: tuple
    floor: str
    wall: str
    fixture: str
    backdrop: str = 'void'


def theme(colors, floor, wall, fixture, backdrop='void'):
    # Palette slots: depth, outline, surface, shade, edge, face, trim,
    # accent, light, highlight, dark accent, mid accent, bright accent.
    colors = palette(*colors.split())
    accent = tuple((a + b) // 2 for a, b in zip(colors[10], colors[13], strict=True))
    return Theme((*colors, accent), floor, wall, fixture, backdrop)


THEMES = {
    'SkyGym': theme('597da0 324967 809fb6 657e9b abc4d4 506d88 e4eef1 345d8c 83c9e6 f6fbef 3b6387 6c94b2 cadbed',
                    'stone', 'rail', 'beacon', 'sky'),
    'BugGym': theme('142923 27372b 9d8057 775a44 bab07a 4c5835 d5ace4 58734a 8bac65 e9dbbd 334761 5c6751 9fa97b',
                    'wood', 'wood', 'web', 'canopy'),
    'FloralGym': theme('473e52 484653 d6b5ae b78e97 e6d1ba 8d6784 f2eade 777c4e 80ac78 f5dade 875282 bd6998 eb8caa',
                      'stone', 'rail', 'flowers'),
    'GhostGym': theme('171627 272338 55496a 41354d 86728a 352b48 c9a694 7f613f dfa360 ffdea2 483257 6d427b e296b1',
                      'carpet', 'rail', 'lamp', 'shadow'),
    'WaterGym': theme('244457 263a46 747e77 53625e a8ada0 435c65 dbe6cd 346480 71bbb8 eaeee1 203f65 478da7 acdcd1',
                      'stone', 'rock', 'cascade', 'pool'),
    'SteelGym': theme('223041 344554 8b9aa5 6b7b89 cad6d9 587288 f0f2e9 2d6c7c 86cbd1 f4e8b4 374d60 6595a8 a1dce4',
                     'steel', 'steel', 'pillar'),
    'IceGym': theme('24394d 2e4a6d 83b5cd 5f9cbc c6e3ec 4b7399 eef6f2 346383 8dd0dc f9fffa 3d6780 668fa4 abdce5',
                    'stone', 'ice', 'boulder'),
    'LavaGym': theme('512545 2b2738 626275 494957 99919a 493e53 c1b7b2 a1383d f17a45 ffd581 702733 d6523b ffad51',
                     'stone', 'rock', 'vent', 'magma'),
    'Rocket': theme('111a28 27364a 647781 4c5f6b 8f9d9f 394c5c b9c9be 285c56 7ecba0 daebbf 593e54 a75066 e77d72',
                    'steel', 'steel', 'console'),
    'RadioLobby': theme('182431 374257 99adab 798f90 c5cfbe 5b758a e8ece0 1e6c66 82baa4 f3e1a6 623857 aa6d7e d7a5a7',
                        'stone', 'steel', 'reception'),
    'RadioStudio': theme('171e32 30354f 77809b 626988 a7aec0 465374 d0dbe5 2d5b78 70bcc6 f7e6ae 633d58 9b5e77 e3a57b',
                         'steel', 'steel', 'console'),
    'RadioOffice': theme('222433 3d3948 aa8e77 8a6d67 c6ac90 6e5558 e9d3ad 4a6673 7ba9a5 f3d995 653d50 a36671 d28e83',
                         'wood', 'wood', 'reception'),
    'Observation': theme('638da5 344c62 869faa 607e91 b3c7ce 4e6f83 e0e9e4 356580 75b4c7 fbebcd 514762 996e79 d78872',
                          'steel', 'rail', 'transmitter', 'sky'),
    'Lighthouse': theme('263749 3a4a60 9a9890 7e8488 c4c6ba 657f95 eddec2 336583 82b4bf ffe5a1 674a55 976963 d1a280',
                        'stone', 'stone', 'window'),
    'LanternRoom': theme('283e4e 3c535e b6a488 938b78 d8cdb0 697f83 f2e9cd 3e7788 86c1bf fff0a0 815954 c28e68 ecb86b',
                         'stone', 'stone', 'beacon'),
    'Shrine': theme('211d2b 4f3438 a27554 795344 c49a69 65433c f6dca5 736a47 9d9a64 fde3a1 673444 a35b57 da9075',
                    'wood', 'wood', 'shrine'),
    'Burned': theme('201c24 322833 6d5650 4c3f45 967463 4c3c42 b39173 774545 ae6a57 f3b875 433242 6d4b56 c78065',
                    'wood', 'rock', 'rubble', 'shadow'),
    'Well': theme('242433 453845 8e766a 6e585a b3997b 66505c dcc6a1 455a74 6092a3 eedda8 654950 927061 b08168',
                  'stone', 'rock', 'rubble'),
    'IcePath': theme('22344b 31445f 8398aa 647e94 b4c7cf 516c83 dce9ec 4a83a1 8fcddf f4ffff 39516c 769eb4 b6e5ed',
                     'stone', 'ice', 'boulder'),
    'Victory': theme('2d2733 433846 9d836e 795f59 c4a98c 665463 e4c7a1 675047 aa835d f1d199 57434e 876655 cc946a',
                     'stone', 'rock', 'rubble'),
    'Checkpoint': theme('262e3a 3c485a 9c9c89 7e8b82 c4c1a7 617585 e6debf 396d6d 89b3a2 f5dc91 6e4b52 a87067 d19880',
                        'stone', 'steel', 'reception'),
    'Florist': theme('353743 584a5c b7a595 9a887f d8c6ad 89777f f0e0c5 45645a 87ae79 ffe2a9 673f62 b66884 ef9ba2',
                    'wood', 'wood', 'flowers'),
    'Will': theme('28223f 423259 82729e 64547c a592bd 57476e dec7ec 644888 a779be f9d6ed 4b3c70 8a5795 db8bb8',
                 'steel', 'stone', 'orb'),
    'Koga': theme('202b2d 303b3e 8c8166 70664f af9e79 50564a d6c79c 3d7767 7bac8c eee0ac 554051 8d576d b8817d',
                 'wood', 'wood', 'screen'),
    'Bruno': theme('2c2832 493b43 a18265 81654f c1a181 6d574d e0c49b 6e5645 c49164 f3d9aa 673f47 a85d52 d68d6e',
                  'stone', 'rock', 'pillar'),
    'Karen': theme('191e38 303556 716f96 52577f 959ac0 4c537e c9cce7 444a85 8790c8 f7edcd 513b6d 79598f c29ccb',
                  'carpet', 'stone', 'moon'),
    'Lance': theme('242535 453949 8e8891 6a6576 c0b7b4 554960 e8d8bd 795151 d79372 ffe2a9 653546 a65360 df8180',
                  'stone', 'stone', 'crest'),
    'Record': theme('233141 355166 8aabaf 678b96 b6cdcb 4a7389 e4e8d1 33717d 7bc6c7 f9efb4 65566e 9b7f97 d5afba',
                   'steel', 'steel', 'recorder'),
}

GYMS = {
    'VioletCity': 'SkyGym', 'AzaleaTown': 'BugGym', 'GoldenrodCity': 'FloralGym',
    'EcruteakCity': 'GhostGym', 'CianwoodCity': 'WaterGym', 'OlivineCity': 'SteelGym',
    'MahoganyTown': 'IceGym', 'BlackthornCity': 'LavaGym',
}
EXACT = {
    'DragonsDen_Shrine': 'Shrine', 'VictoryRoad_Gatehouse': 'Checkpoint',
    'GoldenrodCity_FlowerShop': 'Florist', 'SlowpokeWell_B1F': 'Well',
    'RadioTower_1F': 'RadioLobby', 'RadioTower_5F': 'RadioOffice',
    'RadioTower_ObservationDeck': 'Observation', 'OlivineLighthouse_6F': 'LanternRoom',
    'IndigoPlateau_HallOfFame': 'Record',
}
LEADERS = {
    'VioletCity_Gym': (15, 4), 'AzaleaTown_GymArena': (9, 5),
    'GoldenrodCity_Gym': (13, 4), 'EcruteakCity_Gym': (10, 8),
    'CianwoodCity_Gym': (13, 10), 'OlivineCity_Gym': (6, 5),
    'MahoganyTown_GymLeaderRoom': (7, 4), 'BlackthornCity_Gym': (12, 3),
    'RocketHQ_B3F': (21, 7), 'RadioTower_ObservationDeck': (8, 3),
    'OlivineLighthouse_6F': (7, 8), 'DragonsDen_Shrine': (6, 9),
    'BurnedTower_1F': (23, 14), 'BurnedTower_B1F': (15, 16),
    'SlowpokeWell_B1F': (27, 3), 'IcePath_1F': (47, 10),
    'VictoryRoad_Gatehouse': (11, 9), 'GoldenrodCity_FlowerShop': (3, 5),
    'IndigoPlateau_WillRoom': (6, 10), 'IndigoPlateau_KogaRoom': (6, 11),
    'IndigoPlateau_BrunoRoom': (6, 10), 'IndigoPlateau_KarenRoom': (6, 10),
    'IndigoPlateau_LanceRoom': (6, 6), 'IndigoPlateau_HallOfFame': (6, 5),
}
BACKDROPS = {'canopy', 'shadow', 'sky', 'pool', 'magma'}

MB_ICE = 0x20
# Dry tiles at both ends let the player and follower finish sliding before a warp.
ICE_RUNS = {
    'MahoganyTown_Gym': ((5, 19), (5, 16), (8, 16), (8, 7), (3, 7), (3, 3)),
    'MahoganyTown_GymRoom2': ((7, 15), (10, 15), (10, 10), (2, 10), (2, 3), (6, 3)),
    'MahoganyTown_GymLeaderRoom': ((5, 18), (5, 17), (7, 17), (7, 5)),
}
CIANWOOD_SWITCH = (12, 4)
CIANWOOD_STAIRS = {(2, y) for y in (6, 8, 10, 11, 12, 13, 14)}
# Source, channel, splash on Chuck's tile, and the runoff at his feet.
CIANWOOD_FALL = {(13, y): y - 7 for y in range(7, 12)}


def puzzle_geometry(m):
    name, width = m['name'], m['width']
    if name in ICE_RUNS:
        stops = ICE_RUNS[name]
        lanes = set()
        for (x, y), (tx, ty) in zip(stops, stops[1:]):
            dx, dy = (tx > x) - (tx < x), (ty > y) - (ty < y)
            while (x + dx, y + dy) != (tx, ty):
                x, y = x + dx, y + dy
                lanes.add((x, y))
        m['ice_lanes'] = lanes
        warps = {(w['x'], w['y']) for w in m['warps']}
        floor = lanes | set(stops)
        if name == 'MahoganyTown_GymLeaderRoom':
            floor.update((x, y) for x in range(6, 9) for y in (3, 4, 5))
        for i in range(len(m['blocks'])):
            p = i % width, i // width
            if p not in warps:
                m['blocks'][i] = 0x3000 if p in floor else 0x3407
    elif name == 'CianwoodCity_Gym':
        for x, y in CIANWOOD_STAIRS:
            m['blocks'][y * width + x] = 0x3000


def room_theme(name):
    town, _, room = name.partition('_')
    if name in EXACT:
        return EXACT[name]
    if room.startswith('Gym'):
        return GYMS[town]
    if town == 'IndigoPlateau' and room.endswith('Room'):
        return room.removesuffix('Room')
    return {'RocketHQ': 'Rocket', 'RadioTower': 'RadioStudio', 'OlivineLighthouse': 'Lighthouse',
            'BurnedTower': 'Burned', 'IcePath': 'IcePath', 'VictoryRoad': 'Victory'}.get(town)


def wall_edges(p, floor):
    return sum(1 << i for i, q in enumerate(neighbors(*p)) if q in floor)


def route_role(m, kind, p, tile, active, focus, warps):
    x, y = p
    if tile in (3, 4):
        return 'water'
    if p in warps:
        if kind == 'Victory':
            return 'ladder'
        if kind in ('Lighthouse', 'LanternRoom', 'IcePath', 'IceGym'):
            return 'stairs'
        if y <= 5 or kind in ('Rocket', 'RadioStudio', 'RadioOffice'):
            return 'door'
        return 'landing'
    if p not in active:
        return 'remote_floor'
    if tile in (10, 11, 12):
        return 'ledge'
    if kind == 'IcePath':
        if (p == (17, 46) and m['name'] == 'IcePath_1F') or any(q in warps for q in neighbors(*p)):
            return 'landing'
        if any(0 <= qx < m['width'] and 0 <= qy < m['height']
               and m['raw'][qy * m['width'] + qx] & 255 == 32
               for qx, qy in (p, *neighbors(*p))):
            return 'ice'
    if kind == 'IceGym':
        if p in m['ice_lanes']:
            return 'ice'
        if p in ICE_RUNS[m['name']]:
            return 'landing'
    if kind == 'WaterGym' and p in CIANWOOD_STAIRS:
        return 'stairs'
    if kind in ('SkyGym', 'BugGym', 'LavaGym') and (
            ((x - 1, y) not in active and (x + 1, y) not in active)
            or ((x, y - 1) not in active and (x, y + 1) not in active)):
        return 'bridge'
    if kind == 'GhostGym' and (y % 8 < 2 or x in (10, 16) and y % 5 == 0):
        return 'light_pool'
    if kind == 'SkyGym' and 14 <= x <= 16 and 25 <= y <= 27:
        return 'lift'
    if kind in ('FloralGym', 'WaterGym', 'SteelGym') and y in ({
            'FloralGym': (7, 10, 20), 'WaterGym': (9, 14, 17), 'SteelGym': (7, 15),
            }[kind]) and wall_edges(p, active):
        return 'steps'
    if kind == 'Rocket' and m['name'] == 'RocketHQ_B2F' and 11 <= y <= 17 and (
            19 <= x <= 22 or 39 <= x <= 42):
        return 'circuit'
    if kind == 'Shrine' and 5 <= x <= 7 or kind == 'Checkpoint' and 9 <= x <= 13:
        return 'aisle'
    if kind in ('Will', 'Koga', 'Bruno', 'Karen', 'Lance', 'Record'):
        if focus and abs(y - focus[1]) <= 2 and x in (3, 4, 8, 9):
            return 'arena_inset'
        if 5 <= x <= 7:
            return 'aisle'
    if focus and abs(x - focus[0]) <= 2 and abs(y - focus[1]) <= 1:
        return 'dais'
    return 'floor'


def room_roles(m, kind):
    style = THEMES[kind]
    width = m['width']
    points = {(i % width, i // width): b for i, b in enumerate(m['blocks'])}
    floor = {p for p, b in points.items() if not b & 0xC00}
    warps = {(w['x'], w['y']) for w in m['warps']}
    focus = LEADERS.get(m['name'])
    active = room_floor(floor, warps | ({focus} if focus else set()))
    solids = points.keys() - floor
    # Scenery inside a floating or sunken puzzle has a boundary but no full wall.
    rails = style.wall == 'rail' or kind in ('BugGym', 'LavaGym', 'WaterGym')
    for p, block in points.items():
        x, y = p
        tile = block & 1023
        if kind == 'WaterGym' and p in CIANWOOD_FALL:
            yield 'falling_water', CIANWOOD_FALL[p]
            continue
        if kind == 'WaterGym' and p == CIANWOOD_SWITCH:
            yield 'water_switch', 0
            continue
        has_backdrop = style.backdrop in BACKDROPS and not (
            style.backdrop == 'sky' and (x > 25 or y > 29 and kind == 'Observation'))
        if p in floor:
            role = route_role(m, kind, p, tile, active, focus, warps)
            if role == 'remote_floor':
                yield role, (x + y) % 4 if has_backdrop else 4
            else:
                yield role, wall_edges(p, solids) if rails and p in active else 0
            continue
        edge = wall_edges(p, active)
        ahead = (x, y + 2) in active
        if kind == 'Observation' and 0 <= y <= 2 and 6 <= x <= 10:
            yield 'mast', y * 5 + x - 6
        elif kind == 'Record' and y in (1, 2) and 4 <= x <= 8:
            yield 'recording_unit', (y - 1) * 5 + x - 4
        elif kind == 'LanternRoom' and 5 <= x <= 10 and 5 <= y <= 8 and edge:
            yield 'beacon', (x + y) % 3
        elif kind == 'IcePath' and m['raw'][y * width + x] & 255 == 32 and edge:
            yield 'ice_bank', edge
        elif focus and y in (focus[1] - 1, focus[1] - 2) and abs(x - focus[0]) <= 1:
            yield style.fixture, (x - focus[0]) % 3
        elif kind == 'Rocket' and m['name'] == 'RocketHQ_B2F' and 11 <= y <= 17 and (
                16 <= x <= 24 or 37 <= x <= 44) and edge:
            yield ('generator' if y % 2 == 0 and x in (19, 22, 39, 42) else 'boundary'), (
                y % 2 if y % 2 == 0 and x in (19, 22, 39, 42) else edge)
        elif kind == 'IceGym' and p == (5, 15) and m['name'] == 'MahoganyTown_Gym':
            yield 'boulder', 0
        elif kind in ('IceGym', 'IcePath') and edge == 15:
            yield 'boulder', 0
        elif kind in ('Burned', 'Victory', 'IcePath') and edge.bit_count() >= 3:
            yield 'hole', 0
        elif edge & 4 and not rails:
            yield (style.fixture if (x + 2 * y) % 7 == 0 else 'wall_face'), x % 4 == 0
        elif edge and rails:
            if kind in ('WaterGym', 'FloralGym', 'GhostGym') and (x + y) % 5 == 0:
                yield style.fixture, 0
            else:
                yield 'boundary', edge
        elif edge:
            yield 'boundary', edge
        elif ahead and not rails:
            yield 'wall_cap', 0
        elif has_backdrop:
            yield style.backdrop, (x + y) % 4
        else:
            yield 'void', 0


def inset(c, color, high=5, dark=2):
    c.rect(1, 2, 14, 12, dark)
    c.rect(2, 2, 12, 11, high)
    c.rect(2, 3, 12, 9, color)


def floor_texture(c, material):
    if material == 'wood':
        for y in (0, 5, 10, 15):
            c.rect(0, y, 16, 1, 4)
        c.rect(6, 1, 1, 4, 5)
        c.rect(12, 6, 1, 4, 4)
        c.rect(3, 11, 1, 4, 5)
    elif material == 'steel':
        c.rect(0, 0, 16, 1, 5)
        c.rect(0, 15, 16, 1, 4)
        c.rect(15, 0, 1, 16, 4)
        for x, y in ((2, 2), (13, 2), (2, 13), (13, 13)):
            c.rect(x, y, 1, 1, 4)
    elif material == 'ice':
        c.rect(0, 0, 16, 16, 9)
        c.line(2, 12, 10, 4, 7)
        c.line(8, 14, 13, 9, 5)
    elif material == 'carpet':
        c.rect(0, 0, 16, 1, 4)
        c.rect(3, 4, 1, 1, 5)
        c.rect(11, 12, 1, 1, 5)
    else:
        c.rect(0, 0, 16, 1, 5)
        c.rect(0, 15, 16, 1, 4)
        c.rect(0, 4, 1, 11, 4)
        c.rect(7, 1, 4, 1, 5)
        c.rect(10, 12, 4, 1, 4)


def draw_fixture(c, role, detail):
    if role in ('console', 'generator', 'recorder', 'reception'):
        inset(c, 2, 5)
        c.rect(3, 3, 10, 5, 11 if role == 'generator' else 9)
        c.rect(3, 3, 10, 1, 10)
        c.rect(4, 10, 8, 1, 6)
        c.rect(4 + 3 * detail, 10, 2, 1, 14)
        if role in ('generator', 'recorder'):
            c.rect(0, 12, 16, 2, 8)
            c.line(7, 6, 10, 4, 7)
    elif role in ('window', 'beacon', 'moon', 'orb'):
        c.oval(8, 8, 7, 7, 2)
        c.oval(8, 7, 5, 5, 9 if role == 'window' else 10)
        c.oval(7, 6, 3, 3, 7)
        if role in ('window', 'beacon'):
            c.rect(7, 2, 2, 10, 6)
            c.rect(3, 7, 10, 1, 6)
        if role == 'moon':
            c.oval(10, 5, 3, 4, 2)
    elif role in ('flowers', 'rubble', 'boulder'):
        c.oval(8, 11, 7, 4, 2)
        if role == 'flowers':
            c.rect(2, 10, 12, 4, 4)
            for x, y in ((4, 7), (8, 5), (12, 7)):
                c.line(x, y, x, 11, 9)
                c.oval(x, y, 2, 2, 13 + x % 2)
                c.rect(x, y, 1, 1, 10)
        else:
            c.oval(8, 8, 6, 5, 5)
            c.oval(7, 7, 4, 3, 7 if role == 'boulder' else 4)
            c.line(9, 7, 12, 11, 6)
    elif role == 'cascade':
        c.rect(1, 0, 14, 16, 8)
        c.rect(3, 0, 10, 16, 9)
        c.rect(5, 1, 1, 11, 7)
        c.rect(10, 3, 1, 8, 10)
        c.oval(8, 13, 7, 2, 13)
    elif role == 'web':
        for x in (0, 7, 15):
            c.line(0, 0, x, 15, 5)
        c.line(0, 8, 8, 7, 7)
        c.line(0, 12, 12, 11, 7)
    elif role == 'transmitter':
        c.rect(7, 0, 2, 16, 2)
        c.rect(2, 4, 12, 2, 6)
        c.rect(4, 9, 8, 2, 2)
        c.line(6, 1, 3, 12, 7)
        c.line(9, 1, 12, 12, 7)
        c.rect(7, 1, 2, 2, 14)
    elif role in ('vent', 'lamp', 'pillar', 'shrine', 'screen', 'crest'):
        inset(c, 6)
        if role == 'pillar':
            c.rect(4, 2, 2, 10, 7)
            c.rect(10, 2, 2, 10, 4)
        elif role == 'screen':
            for x in (4, 7, 10):
                c.rect(x, 3, 1, 9, 11)
        else:
            c.oval(8, 7, 4, 4, 9)
            c.oval(8, 7, 2, 3, 10)
            c.rect(2, 12, 12, 2, 7)
            if role == 'crest':
                c.line(3, 4, 12, 10, 14)
                c.line(3, 10, 12, 4, 14)


@lru_cache(maxsize=None)
def deck_mast(detail):
    c = Canvas(80, 48, 1)
    for x in (37, 42):
        c.line(x, 1, 23 if x < 40 else 56, 45, 2)
        c.line(x + 1, 1, 24 if x < 40 else 57, 45, 7)
    for y, width in ((7, 32), (19, 48), (31, 66)):
        c.rect(40 - width // 2, y, width, 2, 2)
        c.rect(40 - width // 2, y, width, 1, 7)
        c.rect(40 + width // 2 - 2, y - 1, 3, 3, 14)
    c.rect(38, 0, 4, 4, 10)
    c.rect(21, 43, 38, 4, 6)
    return c.cell(detail % 5, detail // 5)


@lru_cache(maxsize=None)
def recording_unit(detail):
    c = Canvas(80, 32, 6)
    c.rect(5, 3, 70, 29, 2)
    c.rect(7, 5, 66, 25, 4)
    c.rect(14, 7, 52, 17, 11)
    c.rect(17, 9, 46, 13, 8)
    for x, y in ((23, 14), (36, 12), (48, 14)):
        c.rect(x, y, 6, 4, 9)
        c.rect(x, y, 6, 1, 10)
    c.rect(21, 27, 38, 2, 7)
    return c.cell(detail % 5, detail // 5)


@lru_cache(maxsize=None)
def draw_room(kind, role, detail):
    t = THEMES[kind]
    if role == 'void':
        return None
    if role == 'remote_floor':
        if t.backdrop in BACKDROPS and detail < 4:
            return draw_room(kind, t.backdrop, detail)
        # Emit a real opaque tile even where an unconnected floor component
        # lies behind the room's visible walls.
        return Canvas(color=15).cell()
    if role == 'mast':
        return deck_mast(detail)
    if role == 'recording_unit':
        return recording_unit(detail)
    if role == 'ice_bank':
        c = Canvas(color=8)
        c.rect(0, 0, 16, 3, 10)
        c.line(1, 13, 11, 3, 9)
        c.line(11, 12, 14, 7, 7)
        c.rect(0, 13, 16, 3, 6)
        return c.cell()
    if role in BACKDROPS:
        c = Canvas(color=1 if role in ('sky', 'shadow', 'canopy') else 11)
        if role == 'sky' and detail in (2, 3):
            c.rect(1, 12, 10, 2, 12)
            c.rect(4, 10, 11, 2, 12)
        if role == 'canopy' and detail == 0:
            c.oval(8, 9, 7, 5, 12)
            c.oval(6, 8, 4, 3, 6)
        if role == 'pool':
            c.rect(3, 7, 6, 1, 8)
            c.rect(9, 12, 5, 1, 9)
        if role == 'magma':
            c.line(2, 5, 7, 8, 12)
            c.line(7, 8, 14, 7, 13)
            if detail == 1:
                c.rect(5, 12, 4, 2, 14)
        return c.cell()
    if role in ('boundary', 'wall_face', 'wall_cap'):
        c = Canvas(color=1 if role == 'boundary' else 6)
        if role == 'boundary':
            for i, band in enumerate(((0, 0, 16, 5), (11, 0, 5, 16),
                                      (0, 9, 16, 7), (0, 0, 5, 16))):
                if detail & (1 << i):
                    c.rect(*band, 6)
                    x, y, w, h = band
                    c.rect(x, y, w if w == 16 else 1, h if w != 16 else 1, 5)
                    c.rect(x + w - 1, y + h - 1, 1, 1, 7)
        else:
            c.rect(0, 0, 16, 2, 5)
            c.rect(0, 13, 16, 1, 4)
            c.rect(0, 14, 16, 2, 2)
            if t.wall in ('wood', 'steel'):
                c.rect(0, 2, 2, 11, 2)
                c.rect(8, 2, 1, 11, 4)
            else:
                c.rect(0, 7, 16, 1, 4)
                c.line(4, 2, 6, 6, 4)
                c.line(10, 8, 9, 13, 2)
            if detail:
                c.rect(12, 2, 2, 11, 5)
        return c.cell()
    if role in ('falling_water', 'dry_channel'):
        c = Canvas(color=4)
        floor_texture(c, 'stone')
        c.rect(2, 0, 12, 16, 2)
        if role == 'dry_channel':
            c.rect(4, 0, 8, 16, 5)
            c.rect(4, 6, 8, 1, 3)
            c.rect(7, 9, 1, 7, 4)
        else:
            c.rect(3, 0, 10, 16, 8)
            c.rect(5, 0, 6, 16, 12)
            c.rect(5 + detail % 3, 0, 1, 12, 14)
            c.rect(9, 4, 1, 12, 10)
            if detail == 0:
                c.rect(1, 0, 14, 4, 6)
                c.rect(3, 4, 10, 3, 2)
            elif detail == 4:
                c.oval(8, 12, 7, 3, 9)
                c.line(3, 12, 12, 12, 10)
        return c.cell()
    if role == 'water_switch':
        c = Canvas(color=4)
        floor_texture(c, 'stone')
        c.rect(3, 3, 10, 10, 2)
        c.rect(4, 4, 8, 8, 6)
        c.line(8, 8, 5 if detail else 10, 5, 1)
        c.rect(4 if detail else 9, 4, 3, 2, 9 if detail else 10)
        return c.cell()
    if role == 'water':
        c = Canvas(color=8)
        c.rect(1, 4, 8, 1, 9)
        c.rect(7, 12, 7, 1, 9)
        return c.cell()
    if role in ('floor', 'remote_floor', 'ice', 'bridge', 'steps', 'stairs', 'landing', 'door',
                'ladder', 'light_pool', 'lift', 'circuit', 'aisle', 'dais', 'ledge', 'arena_inset'):
        c = Canvas(color=3)
        floor_texture(c, 'ice' if role == 'ice' else 'wood' if role == 'bridge' else t.floor)
        if role in ('steps', 'stairs', 'ledge'):
            for y in (3, 7, 11, 15):
                c.rect(0, y, 16, 1, 7 if role == 'stairs' else 5)
                c.rect(0, y + 1, 16, 1, 4)
        elif role == 'ladder':
            c.rect(3, 2, 10, 14, 2)
            for y in (4, 8, 12, 15):
                c.rect(5, y, 6, 2, 7)
        elif role in ('door', 'landing', 'lift'):
            inset(c, 8, 7)
            c.rect(5, 7, 6, 2, 10)
            c.line(6, 6, 8, 4, 7)
            c.line(8, 4, 10, 6, 7)
        elif role == 'arena_inset':
            inset(c, 11 if kind in ('Karen', 'Will', 'Lance') else 8)
            draw_fixture(c, t.fixture, 0)
        elif role in ('dais', 'aisle', 'circuit', 'light_pool'):
            if role == 'light_pool':
                c.oval(8, 8, 6, 6, 8)
                c.oval(8, 8, 4, 4, 9)
            elif role == 'aisle':
                c.rect(0, 0, 16, 16, 11)
                c.rect(1, 0, 1, 16, 12)
                c.rect(14, 0, 1, 16, 12)
                if kind in ('Bruno', 'Checkpoint'):
                    c.rect(0, 7, 16, 2, 12)
                elif kind in ('Koga', 'Shrine'):
                    c.rect(3, 0, 1, 16, 13)
                    c.rect(12, 0, 1, 16, 13)
                elif kind in ('Will', 'Karen'):
                    c.line(6, 8, 8, 5, 13)
                    c.line(8, 5, 10, 8, 13)
                    c.line(10, 8, 8, 11, 13)
                    c.line(8, 11, 6, 8, 13)
                else:
                    c.oval(8, 8, 2, 2, 13)
            elif role == 'circuit':
                c.rect(0, 7, 16, 2, 9)
                c.rect(7, 0, 2, 16, 9)
                c.rect(7, 7, 2, 2, 10)
            else:
                inset(c, 12)
                c.oval(8, 8, 2, 2, 14)
        for i, band in enumerate(((0, 0, 16, 2), (14, 0, 2, 16),
                                  (0, 14, 16, 2), (0, 0, 2, 16))):
            if detail & (1 << i):
                c.rect(*band, 2)
                x, y, w, h = band
                c.rect(x, y, min(2, w), min(2, h), 7)
                c.rect(x + w - 2, y + h - 2, 2, 2, 5)
        return c.cell()
    c = Canvas(color=6)
    if role == 'hole':
        c.oval(8, 8, 7, 6, 4)
        c.oval(8, 8, 6, 5, 2)
        c.oval(8, 8, 5, 4, 1)
    else:
        draw_fixture(c, role, detail)
    return c.cell()


def render_themed(m, kind, paint):
    cells, roles = [], []
    for (role, detail), block in zip(room_roles(m, kind), m['blocks'], strict=True):
        pixels = draw_room(kind, role, detail)
        behavior = MB_ICE if role == 'ice' else BEHAVIORS[block & 1023]
        cells.append(paint.cell(pixels, behavior) if pixels else paint.pair.black)
        roles.append(role)
    if kind == 'WaterGym':
        m['stopped_waterfall'] = {}
        for (x, y), role, detail in [
            *((p, 'dry_channel', detail) for p, detail in CIANWOOD_FALL.items()),
            (CIANWOOD_SWITCH, 'water_switch', 1),
        ]:
            block = m['blocks'][y * m['width'] + x]
            cell = paint.cell(draw_room(kind, role, detail), BEHAVIORS[block & 1023])
            m['stopped_waterfall'][x, y] = cell, int(bool(block & 0xC00))
    return cells, roles
