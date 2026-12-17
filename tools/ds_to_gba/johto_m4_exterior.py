"""Classify outdoor ground separately from collision and draw M4 landmarks."""

from collections import Counter
from functools import lru_cache

from .johto import BEHAVIORS
from .johto_exterior import WATER, neighbors, trace_streets
from .johto_m4_land import cell_materials
from .johto_m4_pixels import Art, Canvas, palette

COLORS = palette('29303c', '464d59', '676e73', '8a8d87', 'ada99a',
                 'd5c7aa', 'f1dec0', '205a7b', '337d9a', '73bfbd',
                 '385744', '68935e', '894b43', 'c5775d', 'ffe487')

COAST = {'OlivineCity', 'OlivineHarbor', 'OlivineLighthouse_Exterior',
         'CianwoodCity', 'CherrygroveCity', 'Route27', 'Route40', 'Route41'}
MOUNTAIN = {'BlackthornCity', 'MahoganyTown', 'Route32', 'Route33',
            'Route42', 'Route44', 'Route45'}
TRADITIONAL = {'EcruteakCity', 'VioletCity', 'AzaleaTown', 'Route26'}

# Frontage width, height, wall, roof, architectural treatment.
FRONTS = {
    'RADIO_TOWER_1F': (5, 8, 4, 2, 'radio'),
    'GOLDENROD_CITY_MART': (7, 6, 6, 8, 'store'),
    'GOLDENROD_CITY_MAGNET_TRAIN_STATION': (7, 5, 5, 8, 'station'),
    'GOLDENROD_CITY_GAME_CORNER': (7, 5, 13, 1, 'game'),
    'GOLDENROD_CITY_GYM': (7, 5, 7, 13, 'arena'),
    'GOLDENROD_CITY_FLOWER_SHOP': (3, 4, 6, 11, 'flowers'),
    'GOLDENROD_CITY_POKEMON_CENTER_1F': (5, 6, 7, 13, 'clinic'),
    'INDIGO_PLATEAU_POKEMON_CENTER_1F': (11, 8, 6, 2, 'league'),
    'OLIVINE_LIGHTHOUSE_1F': (5, 10, 7, 13, 'beacon'),
    'OLIVINE_LIGHTHOUSE_3F': (7, 11, 7, 13, 'beacon'),
    'OLIVINE_HARBOR_GATEHOUSE': (5, 4, 6, 8, 'station'),
    'BLACKTHORN_CITY_GYM': (7, 5, 4, 2, 'arena'),
    'BURNED_TOWER_1F': (5, 8, 2, 1, 'ruin'),
    'ECRUTEAK_CITY_DANCE_THEATER': (7, 6, 13, 2, 'timber'),
    'ECRUTEAK_CITY_GYM': (7, 5, 5, 13, 'timber'),
    'SPROUT_TOWER_1F': (5, 5, 6, 11, 'timber'),
    'VIOLET_CITY_SCHOOL': (5, 5, 7, 8, 'school'),
    'CIANWOOD_CITY_MART': (5, 4, 7, 11, 'clinic'),
    'AZALEA_TOWN_KURTS_HOUSE': (5, 4, 13, 2, 'timber'),
    'MAHOGANY_TOWN_MART': (5, 4, 5, 13, 'store'),
    'MAHOGANY_TOWN_GYM': (5, 4, 7, 9, 'arena'),
    'CHERRYGROVE_CITY_HOUSE2': (5, 4, 6, 8, 'school'),
    'NEW_BARK_TOWN_PLAYERS_HOUSE_1F': (5, 5, 6, 13, 'timber'),
    'NEW_BARK_TOWN_NEIGHBORS_HOUSE': (3, 4, 6, 11, 'timber'),
    'ROUTE34_DAY_CARE': (5, 4, 7, 11, 'flowers'),
    'VICTORY_ROAD_GATEHOUSE': (7, 5, 5, 2, 'league'),
}

PROPS = {
    'ko_light': 'lamp', 'en_light': 'lantern', 'kk_tourou': 'lantern',
    'ko_flag': 'flag', 'as_hata': 'flag', 'as_bench': 'bench',
    'hw_maki': 'logs', 'pke_obj01': 'obelisk', 'wind': 'windmill',
    'uzushio': 'whirlpool', 'fall03_01': 'waterfall',
    'ko_funsui': 'fountain', 'd22_funsui': 'fountain',
    'kk_bridge': 'bridge', 'r39_naya': 'barn', 'r39_moumou': 'farmhouse',
    'ko_game': 'game', 'ko_seimei': 'closed_store', 'ko_wifi': 'closed_store',
    'antena_tree': 'antenna',
}


@lru_cache(maxsize=None)
def ground(role, detail=0):
    c = Canvas()
    color = {'asphalt': 3, 'curb': 5, 'stone': 5, 'steps': 5, 'sand': 6,
             'cliff': 3, 'wall': 4, 'terrace': 3, 'garden': 11, 'quay': 5,
             'shallow': 9, 'sea': 9, 'surf': 9, 'deck': 6, 'rail': 6, 'ramp': 5,
             'bridge': 6, 'fence': 12}[role]
    c.rect(0, 0, 16, 16, color)
    if role == 'asphalt':
        c.rect(5, 4, 2, 1, 4)
        c.rect(11, 11, 1, 1, 2)
        if detail == 1:
            c.rect(3, 7, 10, 2, 7)
        if detail == 2:
            c.rect(7, 3, 2, 10, 7)
    elif role in ('stone', 'curb', 'quay', 'wall', 'steps'):
        c.rect(0, 0, 16, 1, 6)
        c.rect(0, 7, 16, 1, 4)
        c.rect(0, 15, 16, 1, 4)
        if role in ('stone', 'quay', 'wall'):
            c.rect(7, 1, 1, 6, 4)
            c.rect(14, 8, 1, 7, 4)
        if role == 'curb':
            for direction in range(4):
                if detail & (1 << direction):
                    band = ((0, 0, 16, 3), (13, 0, 3, 16), (0, 13, 16, 3), (0, 0, 3, 16))
                    c.rect(*band[direction], 7)
        if role in ('steps', 'quay', 'wall'):
            c.rect(0, 11, 16, 2, 3)
            c.rect(0, 13, 16, 1, 6)
    elif role == 'terrace':
        c.rect(2, 2, 5, 2, 4)
        c.rect(9, 10, 5, 2, 2)
        c.rect(10, 6, 2, 1, 4)
    elif role == 'cliff':
        c.rect(0, 0, 16, 3, 4)
        c.rect(0, 3, 16, 2, 5)
        c.rect(0, 14, 16, 2, 2)
        c.line(4, 5, 2, 11, 2)
        c.line(11, 5, 13, 14, 2)
        c.line(8, 7, 7, 12, 4)
    elif role in ('deck', 'rail', 'ramp', 'bridge'):
        for y in (0, 5, 10, 15):
            c.rect(0, y, 16, 1, 4)
        c.rect(3, 1, 1, 4, 5)
        c.rect(12, 6, 1, 4, 5)
        if role in ('rail', 'bridge'):
            c.rect(0, 1, 16, 2, 2)
            c.rect(0, 12, 16, 2, 2)
            c.rect(1, 0, 2, 5, 7)
            c.rect(1, 11, 2, 5, 7)
            c.rect(13, 0, 2, 5, 7)
            c.rect(13, 11, 2, 5, 7)
    elif role in ('shallow', 'sea', 'surf'):
        for direction, band in enumerate(((0, 0, 16, 4), (12, 0, 4, 16),
                                           (0, 12, 16, 4), (0, 0, 4, 16))):
            if detail & (1 << direction):
                c.rect(*band, 10)
        c.line(3, 6, 7, 6, 10)
        c.line(8, 12, 12, 12, 8)
    elif role == 'sand':
        for x, y in ((1, 5), (6, 11), (14, 2), (13, 14), (9, 6)):
            c.rect(x, y, 2, 1, 5)
    elif role == 'garden':
        c.rect(1, 2, 14, 13, 5)
        c.rect(2, 3, 12, 10, 11)
        c.rect(4, 4, 8, 8, 12)
        for x, y in ((4, 5), (8, 8), (11, 4), (5, 11)):
            c.rect(x, y, 2, 2, 14)
            c.rect(x + 1, y, 1, 1, 15)
    elif role == 'fence':
        c.rect(0, 4, 16, 2, 7)
        c.rect(0, 10, 16, 2, 5)
        for x in (2, 8, 14):
            c.rect(x, 2, 2, 12, 2)
            c.rect(x, 2, 1, 11, 7)
    return c.cell()


@lru_cache(maxsize=None)
def facade_cell(width, col, row, height, wall, roof, motif, closed, door_column=None):
    c = Canvas(color=wall)
    center = width // 2
    door_column = center if door_column is None else door_column
    edge = col in (0, width - 1)
    cap = 0
    if motif in ('league', 'ruin', 'radio'):
        cap = 0 if abs(col - center) <= 1 else 1 + (motif == 'league' and edge)
    if motif == 'beacon':
        cap = 0 if abs(col - center) <= 1 else 6
    if row < cap:
        return None
    if row <= cap + (motif in ('timber', 'league', 'ruin', 'beacon', 'arena')):
        c.rect(0, 0, 16, 16, roof)
        for y in (2, 7, 12):
            c.rect(0, y, 16, 1, wall if y == 2 else 2)
            c.rect(4, y + 1, 1, 3, 1)
            c.rect(12, y + 1, 1, 3, 1)
        c.rect(0, 14, 16, 2, 1)
        if row == 0 and col == center and motif in ('radio', 'beacon', 'ruin'):
            c.rect(0, 0, 16, 4, 2)
            c.rect(7, 0, 2, 12, 15 if motif == 'beacon' else 14)
            c.rect(3, 5, 10, 2, 6)
        return c.cell()

    c.rect(0, 0, 16, 2, 6 if wall != 2 else 3)
    c.rect(0, 14, 16, 2, 2)
    if motif == 'league' and not col % 2 or motif == 'beacon' and row % 3 == 1:
        c.rect(2, 0, 12, 16, roof)
        c.rect(3, 0, 2, 16, 6)
        c.rect(11, 0, 2, 16, 2)
    if motif in ('league', 'timber', 'station') or edge:
        c.rect(1, 2, 3, 12, 2)
        c.rect(1, 2, 1, 12, 5)
    if row == height - 1:
        if col == door_column:
            c.rect(2, 2, 12, 14, roof)
            c.rect(4, 4, 8, 12, 3 if closed else 1)
            if closed:
                for y in (5, 8, 11, 14):
                    c.rect(4, y, 8, 1, 6)
            else:
                c.rect(10, 9, 1, 2, 15)
            return c.cell()
        if motif == 'flowers':
            c.rect(4, 9, 11, 4, 11)
            c.rect(5, 7, 3, 3, 14)
            c.rect(10, 6, 3, 4, 15)
            return c.cell()
    if row == height - 2 and col == door_column:
        c.rect(2, 2, 12, 12, roof)
        if motif == 'clinic':
            c.rect(6, 3, 4, 10, 7)
            c.rect(3, 6, 10, 4, 7)
        elif motif == 'ruin':
            c.line(4, 4, 12, 12, 5)
            c.line(11, 2, 5, 10, 1)
        else:
            c.oval(8, 7, 4, 4, 15)
            c.rect(7, 5, 3, 5, 13)
    elif motif == 'beacon' and row == 2:
        c.rect(2, 2, 12, 12, 1)
        c.rect(3, 3, 10, 10, 15)
        c.rect(7, 3, 2, 10, 7)
    else:
        c.rect(5, 3, 8, 10, 1)
        c.rect(6, 4, 6, 8, 2 if motif in ('ruin', 'timber') else 9)
        c.rect(6, 4, 6, 2, 5 if motif in ('ruin', 'timber') else 10)
        c.rect(9, 4, 1, 8, 1)
        if motif in ('store', 'station', 'game'):
            c.rect(3, 12, 12, 2, 15 if motif == 'game' else 7)
        if motif == 'ruin':
            c.line(5, 3, 13, 12, 1)
        if motif == 'radio' and col == center:
            c.rect(3, 1, 10, 14, 2)
            c.rect(7, 1, 2, 14, 4)
            c.line(4, 13, 11, 3, 14)
        if motif == 'station' and row == height - 2:
            c.rect(1, 11, 14, 4, 8)
            c.rect(1, 11, 14, 1, 10)
    return c.cell()


@lru_cache(maxsize=None)
def feature(kind, base):
    c = Canvas(color=4)
    c.pixels = [bytearray(base[y:y + 16]) for y in range(0, 256, 16)]
    if kind in ('lamp', 'lantern', 'flag', 'obelisk', 'antenna'):
        c.oval(8, 13, 5, 2, 3)
        c.rect(7, 3, 2, 11, 1)
        c.rect(7, 4, 1, 8, 5)
        c.rect(5, 12, 6, 2, 2)
        if kind == 'flag':
            c.rect(8, 2, 7, 5, 13)
            c.line(8, 2, 14, 2, 15)
        elif kind == 'antenna':
            c.rect(3, 3, 10, 1, 1)
            c.rect(5, 1, 6, 1, 15)
        elif kind == 'obelisk':
            c.rect(5, 4, 6, 8, 6)
            c.rect(10, 3, 2, 10, 2)
            c.rect(4, 10, 9, 3, 5)
        else:
            c.rect(4, 2, 8, 5, 1)
            c.rect(5, 3, 6, 3, 15)
            c.rect(6, 3, 4, 1, 7)
            if kind == 'lantern':
                c.rect(3, 1, 10, 2, 13)
    elif kind in ('bench', 'logs'):
        c.rect(3, 4, 10, 8, 2)
        for y in (4, 7, 10):
            c.rect(3, y, 10, 2, 13)
            c.rect(11, y, 2, 2, 6)
    elif kind in ('fountain', 'well'):
        c.oval(8, 8, 7, 6, 2)
        c.oval(8, 7, 7, 5, 7)
        c.oval(8, 7, 5, 3, 9 if kind == 'fountain' else 1)
        if kind == 'fountain':
            c.line(8, 1, 8, 8, 10)
            c.line(8, 2, 4, 7, 10)
            c.line(8, 2, 12, 7, 10)
            c.rect(8, 1, 1, 2, 7)
    elif kind in ('whirlpool', 'waterfall'):
        if kind == 'whirlpool':
            c.oval(8, 8, 7, 6, 8)
            c.oval(8, 7, 7, 5, 10)
            c.oval(9, 7, 5, 4, 9)
            c.oval(9, 8, 3, 2, 8)
            c.line(2, 11, 8, 12, 10)
            c.line(8, 5, 11, 7, 7)
        else:
            c.rect(2, 0, 12, 16, 8)
            c.rect(3, 0, 10, 15, 9)
            c.line(5, 0, 5, 12, 10)
            c.line(9, 1, 9, 13, 10)
            c.oval(8, 13, 7, 2, 10)
            c.line(3, 13, 12, 13, 7)
    elif kind.startswith('cave'):
        c.oval(8, 11, 7, 9, 10 if kind == 'cave_ice' else 5)
        c.oval(8, 12, 5, 7, 2)
        c.rect(3, 12, 11, 4, 1)
        c.rect(5, 13, 7, 3, 3)
        if kind == 'cave_den':
            c.rect(1, 3, 2, 8, 13)
            c.rect(13, 3, 2, 8, 13)
    elif kind == 'entry':
        c.rect(3, 1, 10, 5, 2)
        c.rect(4, 2, 8, 3, 14)
        c.rect(2, 6, 12, 1, 6)
    elif kind == 'windmill':
        c.rect(6, 5, 5, 10, 2)
        c.rect(7, 4, 3, 10, 7)
        c.line(2, 1, 14, 10, 1)
        c.line(3, 10, 13, 0, 1)
        c.line(2, 2, 14, 11, 6)
        c.line(3, 11, 13, 1, 6)
        c.rect(7, 4, 3, 3, 15)
    return c.cell()


def frontage(terrain, output, x, y, recipe, closed=False):
    width, height, wall, roof, motif = recipe
    for row in range(height):
        for col in range(width):
            point = x + col - width // 2, y + 1 - height + row
            if terrain.get(point) != 7:
                continue
            pixels = facade_cell(width, col, row, height, wall, roof, motif, closed)
            if pixels is not None:
                output[point] = Art(pixels, f'facade:{motif}')
    # A step-warp occupies the pavement at the base, so put the actual
    # open door on the wall course above it.
    if not closed and terrain.get((x, y)) in (8, 9) and terrain.get((x, y - 1)) == 7:
        pixels = facade_cell(width, width // 2, height - 1, height, wall, roof, motif, False)
        output[x, y - 1] = Art(pixels, f'facade:{motif}')


def prepare_exterior(m, protected):
    """Retain the approved M4.2c collision footprints, without drawing facades.

    Native exteriors own every visible pixel. The old facade silhouette mask
    remains save/actor-facing geometry, independent of the selected donor art.
    """
    width, height = m['width'], m['height']
    blocks = m['blocks']
    doors = m['warps'] + m['closed_doors']
    entries = {(w['x'], w['y']) for w in m['warps']}
    reserved = protected | set(m['connection_anchors']) | {
        (x, y + 1) for x, y in entries if y + 1 < height and not blocks[(y + 1) * width + x] & 0xC00
    }
    m['frontages'] = []
    m['frontage_art'] = output = {}
    m['frontage_trim'] = trim = set()

    def stamp(x, y, recipe, closed, left=None):
        span, stories, wall, roof, motif = recipe
        left = min(max(x - span // 2, 0), width - span) if left is None else left
        top = max(0, y + 1 - stories)
        art = {}
        for row, py in enumerate(range(top, y + 1), stories - (y + 1 - top)):
            for col, px in enumerate(range(left, left + span)):
                p = px, py
                if p in entries:
                    if py != y:
                        return
                    continue
                # Put the open door immediately above the step warp.
                course = stories - 1 if (x, y) in entries and px == x and py == y - 1 else row
                cap = 0
                if motif in ('league','ruin','radio') and abs(col-span//2)>1:
                    cap = 1 + (motif=='league' and col in (0,span-1))
                if motif=='beacon' and abs(col-span//2)>1:
                    cap = 6
                if course >= cap:
                    art[p] = Art((), f'facade:{motif}')
        if art.keys() & (reserved | output.keys()):
            return
        for px, py in art:
            blocks[py * width + px] = 0x3407
        trim.update((px, py) for py in range(top, y + 1) for px in range(left, left + span)
                    if (px, py) not in art and (px, py) in m['facades'])
        output.update(art)
        m['frontages'].append(dict(left=left, top=top, base=y, width=span, height=stories,
                                  motif=motif, entries=sorted(entries & {(px, y) for px in range(left, left + span)})))

    for door in doors:
        x, y = door['x'], door['y']
        dest = door['dest_map'].removeprefix('MAP_JOHTO_')
        if dest in FRONTS:
            if m['name'] == 'OlivineCity' and dest == 'OLIVINE_HARBOR_GATEHOUSE':
                y -= 1  # The wharf approaches this door along the same row as the mat.
            stamp(x, y, FRONTS[dest], door in m['closed_doors'], x - 2 if dest == 'GOLDENROD_CITY_MART' else None)
    for prop in m['land_props']:
        kind = PROPS.get(prop.model)
        if kind in ('barn', 'farmhouse', 'game', 'closed_store'):
            x, y = prop.point
            span = 5 if kind == 'barn' else 7
            if 0 <= x < width and 0 <= y + 1 < height:
                stamp(x, y + 1, (span, 5, 13, 2, 'game' if kind == 'game' else 'timber'), True)
    if m['name'] == 'OlivineHarbor':
        aqua = next(p for p in m['land_props'] if p.model == 'aqua_go')
        x, y = aqua.point
        # Frozen approved hull footprint: six native map rows. This only
        # preserves collision; the complete SS Anne graphic supplies the art.
        masks = (56,252,252,1023,1023,510)
        for dy,mask in enumerate(masks):
            for dx in range(10):
                px,py = x+3+dx,y+dy
                i = py*width+px
                if mask & (1<<dx) and blocks[i]&1023 in WATER:
                    blocks[i] |= 0xC00



def fit(terrain, origin, predicate, radius):
    x, y = origin
    return next((p for distance in range(radius + 1)
                 for dx in range(-distance, distance + 1)
                 for dy in sorted({distance - abs(dx), abs(dx) - distance})
                 if predicate(p := (x + dx, y + dy), terrain.get(p))), None)


def ship(x, y):
    """Draw a broadside hull east of the pier with an aft gangway."""
    c = Canvas(16 * 10, 16 * 6, 9)
    c.oval(76, 67, 75, 19, 8)
    c.oval(76, 64, 72, 18, 1)
    c.oval(77, 60, 70, 16, 7)
    c.rect(19, 55, 111, 12, 7)
    c.rect(18, 69, 116, 5, 13)
    c.rect(34, 34, 75, 26, 2)
    c.rect(37, 37, 70, 20, 6)
    c.rect(45, 27, 52, 12, 7)
    for i in range(45, 101, 10):
        c.rect(i, 43, 6, 5, 8)
        c.rect(i, 43, 6, 1, 10)
    for i in (54, 78):
        c.rect(i, 14, 10, 15, 13)
        c.rect(i, 12, 11, 5, 1)
    c.line(109, 25, 109, 53, 1)
    c.rect(110, 26, 12, 5, 14)
    c.rect(0, 52, 22, 10, 2)
    c.rect(0, 54, 22, 6, 5)
    output = {}
    for dy in range(6):
        for dx in range(10):
            pixels = c.cell(dx, dy)
            if any(pixel != 9 for pixel in pixels):
                output[x + dx, y + dy] = Art(pixels, 'ship')
    c.line(5, 84, 145, 84, 10)
    for dx in range(10):
        p = x + dx, y + 5
        output[p] = Art(c.cell(dx, 5), output[p].role if p in output else 'wake')
    return output


def classify(m, terrain):
    """Project cell material inventories onto Horizon's collision and local paths."""
    name = m['name']
    streets = trace_streets(m, terrain)
    materials = {}
    for p, tile in terrain.items():
        x, y = p
        near = neighbors(*p)
        tags = cell_materials(m, *p)
        shore = sum((1 << i) for i, q in enumerate(near)
                    if q in terrain and terrain[q] not in WATER)
        role, detail = None, 0
        if tile in (1, 2, 6, 10, 11, 12):
            # Preserve encounters, cave conduct and directional ledges.
            if name == 'GoldenrodCity' and tile in (1, 2):
                role = 'garden'
        elif tile in WATER:
            if name in COAST:
                role, detail = ('shallow', shore) if shore and tags & {'sand', 'quay', 'water'} else ('sea', 0)
            elif name in ('GoldenrodCity', 'BlackthornCity'):
                role = 'sea'
        elif tile == 13:
            role = 'rail' if any(terrain.get(q) in WATER for q in near) else 'deck'
        elif name == 'GoldenrodCity':
            if tile == 7:
                exposed = any(terrain.get(q) == 0 for q in near)
                if exposed and 'garden' in tags and (2 * x + y) % 11 == 0:
                    role = 'garden'
                else:
                    role = 'wall' if exposed else 'terrace'
            elif p in streets and 'street' in tags:
                role = 'asphalt'
                if x % 4 == 0 and all(terrain.get(q) == 0 for q in (near[1], near[3])):
                    detail = 1
                elif y % 4 == 0 and all(terrain.get(q) == 0 for q in (near[0], near[2])):
                    detail = 2
            elif any(q in streets for q in near):
                role, detail = 'curb', sum(1 << i for i, q in enumerate(near) if q in streets)
            else:
                role = 'stone' if x >= 49 or 'curb' in tags else 'asphalt'
        elif name == 'IndigoPlateau':
            role = 'wall' if tile == 7 else 'steps' if 12 <= x <= 20 and y in (12, 16, 20) else 'stone'
        elif name == 'NationalPark':
            if tile == 7:
                role = 'fence' if any(terrain.get(q) != 7 for q in near if q in terrain) else None
            elif p in streets or 17 <= y <= 66 and (x in (32, 33, 61, 62) or y in (28, 29, 47, 48)):
                role = 'stone'
        elif name in COAST:
            if tile == 5 or tile == 0 and any(terrain.get(q) in WATER for q in near):
                role = 'quay' if 'quay' in tags and name in ('OlivineHarbor', 'OlivineCity') else 'sand'
            elif name == 'CianwoodCity' and x < 14 and tile == 7:
                role = 'cliff' if any(terrain.get(q) != 7 for q in near) else 'terrace'
            elif (p in streets or name == 'OlivineLighthouse_Exterior' and tile == 0
                  or name == 'OlivineCity' and tile == 0 and 10 <= x <= 50 and 26 <= y <= 52):
                role = 'stone'
            elif name == 'CherrygroveCity' and tile == 7 and any(terrain.get(q) in WATER for q in near):
                role = 'cliff'
        elif name in MOUNTAIN:
            if tile == 7 and 'cliff' in tags:
                role = 'cliff' if any(terrain.get(q) != 7 for q in near) else 'terrace'
            elif p in streets or name == 'BlackthornCity' and tile == 0:
                role = 'stone'
        elif name in TRADITIONAL and (p in streets or name == 'Route26' and y < 16 and tile == 0):
            role = 'stone'
        elif name == 'IlexForest' and tile == 0 and (
                abs(x - 16) + abs(y - 62) <= 3 or abs(x - 11) + abs(y - 75) <= 4):
            role = 'stone'
        elif name == 'LakeOfRage' and tile == 0 and any(terrain.get(q) in WATER for q in near):
            role = 'stone' if 44 <= x <= 49 and 48 <= y <= 52 else 'sand'
        if role:
            materials[p] = role, detail
    return materials


def stamp_park_fountain(terrain, output, x, y):
    basin = Canvas(48, 48, 9)
    basin.oval(23, 24, 22, 18, 8)
    basin.oval(23, 23, 21, 16, 6)
    basin.oval(23, 22, 18, 13, 10)
    basin.oval(23, 22, 16, 11, 9)
    basin.oval(23, 23, 8, 5, 6)
    basin.oval(23, 22, 6, 3, 8)
    basin.line(23, 12, 23, 24, 7)
    basin.line(23, 13, 16, 24, 10)
    basin.line(23, 13, 30, 24, 10)
    for dy in range(3):
        for dx in range(3):
            p = x + dx - 1, y + dy - 1
            if terrain.get(p) in (*WATER, 7):
                output[p] = Art(basin.cell(dx, dy), 'fountain' if dx == dy == 1 else 'basin')


def landmarks(m, terrain, materials):
    output = m['frontage_art'].copy()
    name = m['name']
    doors = m['warps'] + m['closed_doors']
    for w in doors:
        x, y = w['x'], w['y']
        dest = w['dest_map'].removeprefix('MAP_JOHTO_')
        if 'SLOWPOKE_WELL' in dest:
            p = x, y - 1
            if terrain.get(p) == 7:
                output[p] = Art(feature('well', ground('stone')), 'well')
        elif any(word in dest for word in ('UNION_CAVE', 'ICE_PATH', 'DRAGONS_DEN', 'MT_MORTAR')):
            p = x, y - 1
            if terrain.get(p) == 7:
                kind = 'cave_ice' if 'ICE_PATH' in dest else 'cave_den' if 'DRAGONS_DEN' in dest else 'cave'
                output[p] = Art(feature(kind, ground('cliff')), kind)
    for prop in m['land_props']:
        kind = PROPS.get(prop.model)
        if kind in ('whirlpool', 'waterfall'):
            p = fit(terrain, prop.point, lambda p, t: t in WATER and p not in output, 5)
            if p is not None:
                output[p] = Art(feature(kind, ground('shallow')), kind)
                if kind == 'waterfall':
                    x, y = p
                    for q in ((x, y - 2), (x, y - 1)):
                        if terrain.get(q) in WATER:
                            output[q] = Art(feature(kind, ground('shallow')), 'cascade')
        elif kind in ('barn', 'farmhouse', 'game', 'closed_store'):
            continue
        elif kind == 'bridge':
            x, y = prop.point
            for dx in (-1, 0, 1):
                p = x + dx, y
                if terrain.get(p) == 0:
                    output[p] = Art(ground('bridge'), 'bridge')
        elif kind == 'fountain':
            p = fit(terrain, prop.point, lambda p, t: t in (*WATER, 7) and p not in output, 6)
            if p:
                if name == 'NationalPark':
                    stamp_park_fountain(terrain, output, *p)
                    continue
                for q in neighbors(*p):
                    if terrain.get(q) == 0:
                        materials[q] = 'stone', 0
                output[p] = Art(feature(kind, ground('stone')), kind)
        elif kind:
            p = fit(terrain, prop.point, lambda p, t: t == 7 and p not in output and p not in m['facades'], 3)
            if p is not None:
                output[p] = Art(feature(kind, ground(materials.get(p, ('garden', 0))[0])), kind)

    if name == 'OlivineHarbor':
        aqua = next(p for p in m['land_props'] if p.model == 'aqua_go')
        x, y = aqua.point
        for x in range(26, 30):
            if terrain.get((x, y + 3)) == 13:
                materials[x, y + 3] = 'ramp', 0
    if name == 'OlivineHarbor':
        for x in range(8, 28):
            if terrain.get((x, 17)) == 13:
                materials[x, 17] = 'quay', 0
    if name == 'GoldenrodCity':
        # The railway corridor is a roofline over the station's solid footprint.
        for y in (20, 21):
            for x in range(55, 71):
                if terrain.get((x, y)) == 7 and (x, y) not in output:
                    output[x, y] = Art(ground('rail'), 'overpass')
    if name == 'IndigoPlateau':
        for x, y in ((10, 12), (22, 12), (11, 17), (21, 17)):
            if terrain.get((x, y)) == 7:
                output[x, y] = Art(feature('obelisk', ground('wall')), 'gatepost')
    if name == 'NationalPark':
        for x, y in ((36, 69), (57, 62), (31, 47), (62, 47)):
            p = fit(terrain, (x, y), lambda p, t: t == 7 and p not in output, 4)
            if p:
                output[p] = Art(feature('bench', ground('stone')), 'bench')
    if name in ('Route36', 'IlexForest'):
        anchors = ((63, 22),) if name == 'Route36' else ((16, 62), (11, 75))
        for x, y in anchors:
            for p in neighbors(x, y):
                if terrain.get(p) == 7:
                    materials[p] = 'garden', 0
    return output


def render_biome(m, paint, fallback):
    width = m['width']
    terrain = {(i % width, i // width): b & 1023 for i, b in enumerate(m['blocks'])}
    materials = classify(m, terrain)
    props = landmarks(m, terrain, materials)
    roles, cells = [], []
    for p, default in zip(terrain, fallback, strict=True):
        tile = terrain[p]
        if p in props:
            role = props[p].role
            cell = paint.cell(props[p].pixels, BEHAVIORS[tile])
        elif tile in (8, 9) and p in materials:
            role = 'portal'
            cell = paint.cell(feature('entry', ground(materials[p][0])), BEHAVIORS[tile])
        elif p in m['frontage_trim']:
            role = 'wall'
            cell = paint.cell(ground(role))
        elif p in materials and (p not in m['facades'] or m['name'] == 'GoldenrodCity'):
            role, detail = materials[p]
            cell = paint.cell(ground(role, detail), BEHAVIORS[tile])
        else:
            role = 'native_facade' if p in m['facades'] else 'native'
            cell = default
        roles.append(role)
        cells.append(cell)
    return cells, roles, dict(Counter(p.model for p in m['land_props']))


def dress_den(m, paint, cells):
    """Keep the cavern floor and water, framing the shrine and its whirlpool."""
    width = m['width']
    terrain = {(i % width, i // width): b & 1023 for i, b in enumerate(m['blocks'])}
    shrine = next(w for w in m['warps'] if w['dest_map'] == 'MAP_JOHTO_DRAGONS_DEN_SHRINE')
    output = {}
    frontage(terrain, output, shrine['x'], shrine['y'], (5, 4, 13, 2, 'timber'))
    vortex = {(i % width, i // width) for i, raw in enumerate(m['raw']) if raw & 255 == 0x11}
    left, top = min(x for x, _ in vortex), min(y for _, y in vortex)
    water = Canvas(48, 48, 9)
    water.oval(23, 23, 22, 17, 8)
    water.oval(23, 22, 21, 14, 10)
    water.oval(25, 22, 17, 11, 9)
    water.oval(26, 23, 11, 7, 8)
    water.line(4, 31, 19, 35, 10)
    water.line(22, 18, 31, 20, 7)
    for x, y in vortex:
        output[x, y] = Art(water.cell(x - left, y - top), 'whirlpool')
    roles = ['native'] * len(cells)
    for (x, y), art in sorted(output.items()):
        index = y * width + x
        cells[index] = paint.cell(art.pixels, BEHAVIORS[terrain[x, y]])
        roles[index] = art.role
    return roles
