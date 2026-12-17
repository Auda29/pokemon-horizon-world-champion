"""Original furnishings for Sinnoh interiors in the M5 profile."""

from collections import Counter
from functools import cache

from .m55e_convergence_m5 import EAST, NORTH, SOUTH, WEST, edge_mask
from .scenery_m5 import Scene, fixture, label, tile, INK, AMBER, CREAM, CYAN, PLUM, WHITE
from .sinnoh_interior_ledger_m5 import FURNISHINGS
from .sinnoh_polish_m5 import COLLISION, MASK, NEIGHBORS, SILVER, STEEL

HOME_WALLS = frozenset((0x200, 0x20F, 0x213, 0x214, 0x215, 0x216, 0x217, 0x218, 0x21A))
HOME_FLOORS = frozenset((0x201, 0x210, 0x219, 0x21B, 0x21C, 0x21D))
HOME_COLORS = ((0, 0, 0), (219, 188, 146), (180, 143, 103), (163, 121, 85), (239, 225, 191),
               (135, 95, 70), (231, 200, 159), (105, 74, 57), (111, 71, 66), (220, 195, 141),
               (162, 84, 72), (84, 120, 83), (130, 157, 111), (222, 222, 183), (97, 122, 114),
               (52, 48, 64))

# The native Mart layout uses three shelf-face shapes across four positions.
MART_SHELF_FACES = frozenset((0x21C, 0x21D, 0x21E))
COLLISION_IMPASSABLE = 0x400

FOREST_STONE = ((65, 110, 82), (73, 118, 90), (81, 126, 98), (57, 101, 74))
FOREST_BACKING = ((32, 57, 49), (40, 73, 57), (49, 90, 65), (65, 101, 65))
FOREST_WEAVE = ((65, 93, 65), (81, 111, 73), (98, 127, 81), (115, 143, 90))
FOREST_LEAF = ((131, 151, 98), (164, 176, 115), (205, 203, 148))
FOREST_COLORS = ((0, 0, 0), *FOREST_STONE, *FOREST_BACKING, *FOREST_WEAVE, *FOREST_LEAF)

GALACTIC_COLORS = ((0, 0, 0), (41, 47, 68), (48, 62, 84), (61, 78, 100),
                   (72, 91, 111), (91, 112, 132), (112, 134, 153), (137, 161, 180),
                   (164, 186, 202), (201, 221, 227), (50, 106, 126), (84, 166, 175),
                   CYAN, (79, 57, 110), (149, 115, 194), (222, 245, 249))


# Original wood, worn burgundy, tarnished brass, and cool shadows for the
# entire mansion. The cave bank also serves non-mansion rooms.
CHATEAU_COLORS = (
    (0, 0, 0), (26, 22, 32), (38, 29, 38), (53, 37, 42),
    (69, 46, 45), (88, 59, 49), (107, 73, 56), (129, 90, 65),
    (149, 109, 77), (181, 139, 94), (210, 178, 126), (107, 46, 58),
    (142, 62, 70), (84, 89, 90), (135, 141, 130), (221, 204, 163),
)


@cache
def chateau_tile(art, kind, edges=0):
    (_, void, shadow, deep, joint, grain, timber, light, wax, brass, gold,
     burgundy, red, slate, mist, linen) = CHATEAU_COLORS
    im = art.image.new('RGBA', (16, 16), grain)
    d = art.draw(im)
    if kind == 'floor':
        for y, x, grain_start in ((0, 4, 8), (5, 12, 2), (10, 7, 9)):
            d.line((0, y, 15, y), fill=deep)
            d.line((0, y + 1, 15, y + 1), fill=timber)
            d.line((x, y + 1, x, y + 4), fill=joint)
            d.line((grain_start, y + 3, grain_start + 4, y + 3), fill=joint)
    elif kind in ('wall', 'frame', 'pillar', 'shelf'):
        d.rectangle((0, 0, 15, 15), fill=shadow)
        d.rectangle((0, 4, 15, 12), fill=joint)
        d.line((0, 4, 15, 4), fill=light)
        d.rectangle((2, 6, 13, 11), fill=grain, outline=deep)
        d.line((0, 13, 15, 13), fill=timber)
        d.line((0, 14, 15, 14), fill=deep)
        if kind == 'frame':
            d.polygon(((4, 12), (4, 5), (7, 1), (8, 1), (11, 5), (11, 12)), fill=brass)
            d.polygon(((5, 11), (5, 5), (7, 3), (10, 5), (10, 11)), fill=void)
            d.ellipse((6, 5, 9, 9), fill=slate)
            d.point((8, 6), fill=mist)
        if kind == 'pillar':
            d.rectangle((2, 1, 13, 14), fill=deep, outline=shadow)
            d.rectangle((1, 1, 14, 3), fill=light)
            d.rectangle((1, 12, 14, 14), fill=joint)
            d.line((4, 4, 4, 11), fill=brass)
            d.line((7, 4, 7, 11), fill=grain)
            d.line((10, 4, 10, 11), fill=grain)
        if kind == 'shelf':
            d.rectangle((1, 0, 14, 15), fill=deep, outline=joint)
            for y in (1, 8):
                d.line((1, y + 5, 14, y + 5), fill=light)
                for x, color, height in ((3, burgundy, 4), (6, slate, 5), (10, wax, 4)):
                    d.rectangle((x, y + 5 - height, x + 1, y + 4), fill=color)
        if edges in (EAST, WEST, NORTH):
            im = im.rotate({EAST: 90, WEST: 270, NORTH: 180}[edges])
    elif kind == 'void':
        d.rectangle((0, 0, 15, 15), fill=void)
    else:
        im = chateau_tile(art, 'floor').copy()
        d = art.draw(im)
        if kind in ('runner', 'threshold'):
            left, right = (0 if edges & WEST else 2), (15 if edges & EAST else 13)
            top, bottom = (0 if edges & NORTH else 2), (15 if edges & SOUTH else 13)
            d.rectangle((left, top, right, bottom), fill=burgundy)
            for side, line in ((NORTH, (left, top, right, top)), (EAST, (right, top, right, bottom)),
                               (SOUTH, (left, bottom, right, bottom)), (WEST, (left, top, left, bottom))):
                if not edges & side:
                    d.line(line, fill=brass)
            d.line((6, 7, 9, 7), fill=red)
        elif kind == 'stair':
            d.polygon(((3, 0), (12, 0), (15, 15), (0, 15)), fill=shadow)
            for y, inset in ((2, 3), (5, 3), (8, 2), (11, 1), (14, 1)):
                d.line((inset, y, 15 - inset, y), fill=brass if y == 14 else wax)
                d.line((inset, y + 1, 15 - inset, y + 1), fill=timber)
            d.line((3, 0, 0, 15), fill=brass)
            d.line((12, 0, 15, 15), fill=brass)
            im = im.rotate({NORTH: 180, EAST: 90, SOUTH: 0, WEST: 270}[edges])
        elif kind == 'chair':
            d.ellipse((2, 9, 13, 15), fill=shadow)
            d.rectangle((4, 2, 11, 13), fill=grain, outline=deep)
            d.rectangle((4, 2, 11, 4), fill=light, outline=joint)
            d.rectangle((5, 6, 10, 10), fill=burgundy)
            d.line((4, 12, 11, 12), fill=light)
            if edges == NORTH:
                im = im.rotate(180)
    return im


@cache
def banquet_tile(art, edges, place_setting):
    (_, _, shadow, deep, joint, grain, timber, light, wax, brass, gold,
     burgundy, red, slate, mist, linen) = CHATEAU_COLORS
    im = chateau_tile(art, 'floor').copy()
    d = art.draw(im)
    left, right = (2 if edges & WEST else 0), (13 if edges & EAST else 15)
    top, bottom = (2 if edges & NORTH else 0), (12 if edges & SOUTH else 15)
    d.rectangle((left, top + 2, right, min(15, bottom + 3)), fill=shadow)
    d.rectangle((left, top, right, bottom), fill=light)
    d.line((left, top, right, top), fill=brass if edges & NORTH else grain)
    d.line((left, bottom, right, bottom), fill=joint)
    if edges & WEST:
        d.line((left, top, left, bottom), fill=wax)
    if edges & EAST:
        d.line((right, top, right, bottom), fill=joint)
    if edges & SOUTH:
        d.rectangle((left + 1, bottom + 1, right - 1, bottom + 2), fill=grain)
    y = 11 if edges & NORTH else 0
    d.rectangle((left + bool(edges & WEST), y, right - bool(edges & EAST), y + 4), fill=burgundy)
    d.line((left + bool(edges & WEST), y + 1, right - bool(edges & EAST), y + 1), fill=red)
    if place_setting:
        y = 4 if edges & NORTH else 6
        d.ellipse((5, y, 10, y + 3), fill=mist, outline=joint)
        d.line((6, y + 1, 9, y + 1), fill=linen)
    else:
        d.line((5, 8, 9, 8), fill=timber)
    return im


def banquet_footprint(m, open_at):
    """Fit the table and seating inside the existing freestanding solid island."""
    best = []
    for y in range(1, m.height - 4):
        run = []
        for x in range(m.width):
            if (open_at((x, y - 1)) and open_at((x, y + 4))
                    and all(m.supports_fixture((x, y + dy)) for dy in range(4))):
                run.append((x, y))
                if len(run) > len(best):
                    best = run.copy()
            else:
                run.clear()
    if len(best) < 4:
        return {}
    return {(x, y + dy): (dy, i, len(best)) for i, (x, y) in enumerate(best) for dy in range(4)}


def chateau_scenery(m, art):
    if CHATEAU_COLORS not in m.art.generated_palettes.values():
        m.art.add_palette(CHATEAU_COLORS)
    before = tuple(m.blocks)
    main = m.header == 'OLD_CHATEAU'
    dining = m.header == 'OLD_CHATEAU_DINING_AREA'
    entrance = max(m.warps, key=lambda p: (p[1], -p[0])) if main else None
    counts = Counter()

    def open_at(p):
        return m.inside(p) and not before[m.index(p)] & COLLISION

    def plain_floor(p):
        return open_at(p) and p not in m.warps

    runner = {p for i, word in enumerate(before) if not word & COLLISION and entrance
              and (p := (i % m.width, i // m.width)) not in m.warps and abs(p[0] - entrance[0]) <= 1}
    table = banquet_footprint(m, open_at) if dining else {}
    for i, word in enumerate(before):
        point = i % m.width, i // m.width
        x, y = point
        native = m.original[i] & MASK
        edges = edge_mask(point, open_at)
        if point in table:
            row, col, width = table[point]
            if row in (1, 2):
                rim = (NORTH if row == 1 else SOUTH) | (WEST if col == 0 else EAST if col == width - 1 else 0)
                tile = banquet_tile(art, rim, col % 2 == 0)
                counts['chateau_banquet_table'] += 1
            else:
                tile = chateau_tile(art, 'chair', NORTH if row == 0 else SOUTH)
                counts['chateau_banquet_chairs'] += 1
        elif point in m.warps and not word & COLLISION:
            approaches = edge_mask(point, plain_floor)
            if point == entrance:
                kind, rim = 'threshold', 0
            else:
                kind = 'stair'
                rim = next((side for side in (SOUTH, EAST, WEST, NORTH) if approaches & side), SOUTH)
            tile = chateau_tile(art, kind, rim)
            counts['chateau_warp_art'] += 1
        elif not word & COLLISION:
            tile = (chateau_tile(art, 'runner', edge_mask(point, runner.__contains__))
                    if point in runner else chateau_tile(art, 'floor'))
            counts['chateau_floor'] += 1
        elif point in m.occupied:
            continue
        elif native in (0x227, 0x228):
            tile = chateau_tile(art, 'shelf')
            counts['chateau_furniture'] += 1
        elif edges:
            if dining and native == 0x220:
                kind = 'chair'
            elif native >= 0x221 and native != 0x226:
                kind = 'shelf'
            elif main and (native == 0x200 or word & MASK != native and native == 0x201) and x % 4 == 0:
                kind = 'pillar'
            elif edges & SOUTH and x % 4 == 2:
                kind = 'frame'
            else:
                kind = 'wall'
            tile = chateau_tile(art, kind, edges)
            counts['chateau_wainscoting'] += 1
            counts['chateau_furniture'] += kind in ('chair', 'shelf', 'frame', 'pillar')
        elif native in (0x200, 0x201) and word & MASK != 0x207:
            tile = chateau_tile(art, 'void')
        else:
            continue
        m.picture(point, tile)
    counts['chateau_rooms'] = 1
    return counts


@cache
def galactic_surface(art, wall, edges, service_panel):
    _, ink, dark, shadow, base, joint, slate, light, silver, _, conduit, glow, *_ = GALACTIC_COLORS
    im = art.image.new('RGBA', (16, 16), base if not wall else dark)
    d = art.draw(im)
    if wall:
        d.rectangle((0, 2, 15, 4), fill=light)
        d.line((0, 5, 15, 5), fill=ink)
        d.rectangle((1, 7, 14, 12), fill=joint, outline=shadow)
        d.line((0, 14, 15, 14), fill=conduit)
        d.line((0, 15, 15, 15), fill=ink)
        if service_panel:
            d.line((5, 9, 10, 9), fill=glow, width=2)
    else:
        d.line((0, 0, 15, 0), fill=joint)
        d.line((0, 15, 15, 15), fill=shadow)
        d.line((15, 1, 15, 14), fill=shadow)
        d.line((1, 2, 5, 2), fill=slate)
        if service_panel:
            d.line((5, 7, 10, 7), fill=joint)
            d.line((5, 9, 10, 9), fill=joint)
        strip = art.image.new('RGBA', (16, 16))
        d = art.draw(strip)
        d.line((0, 1, 15, 1), fill=ink)
        d.line((0, 2, 15, 2), fill=conduit)
        d.line((5, 2, 10, 2), fill=glow)
        if service_panel:
            d.point(((3, 2), (12, 2)), silver)
        for side in range(4):
            if edges & (1 << side):
                im.alpha_composite(strip.rotate(-90 * side))
    return im


def galactic_corridors(scene):
    m, art = scene.map, scene.art

    def hard_edge(p):
        return not m.inside(p) or bool(scene.before[m.index(p)] & COLLISION)

    def open_at(p):
        return not hard_edge(p)

    for i, word in enumerate(scene.before):
        point = x, y = divmod(i, m.width)[::-1]
        if point in m.warps:
            continue
        if not word & COLLISION and m.attribute(word & MASK) & 0xFF in (0, 8, 0xB, 0x2B):
            scene.stamp(x, y, galactic_surface(art, False, edge_mask(point, hard_edge), (x + y) % 4 == 0),
                        skip_events=False)
        elif (word & COLLISION and point not in m.occupied
              and edge_mask(point, open_at) & (EAST | SOUTH | WEST)):
            scene.stamp(x, y, galactic_surface(art, True, 0, (x + y) % 3 == 0))


@cache
def elevator_surface(art, kind, side=0):
    im = art.image.new('RGBA', (16, 16), '#71869a')
    d = art.draw(im)
    if kind in ('deck', 'indicator'):
        d.rectangle((0, 0, 15, 15), fill='#604a83')
        d.line((0, 0, 15, 0), fill='#9b87b6')
        d.line((0, 15, 15, 15), fill=INK)
        if side:
            d.rectangle((0, 0, 2, 15), fill='#42365e')
            d.line((2, 0, 2, 15), fill='#b9abc7')
        if kind == 'indicator':
            d.rounded_rectangle((2, 3, 13, 12), radius=2, fill=INK, outline='#b9abc7')
            d.line((5, 9, 7, 6, 10, 9), fill=CYAN)
    elif kind == 'rail':
        d.rectangle((0, 0, 15, 15), fill='#526379')
        d.rectangle((3, 0, 12, 15), fill=INK)
        d.line((5, 0, 5, 15), fill=SILVER, width=2)
        d.line((10, 0, 10, 15), fill=STEEL, width=2)
        d.rectangle((3, 6, 12, 8), fill=STEEL, outline=INK)
        d.line((5, 7, 10, 7), fill=SILVER)
    else:
        d.line((0, 0, 15, 0), fill='#8da6b6')
        d.line((0, 15, 15, 15), fill='#526379')
        if kind == 'track':
            d.rectangle((5, 0, 9, 15), fill='#526379')
            d.line((6, 0, 6, 15), fill=SILVER)
            d.line((8, 0, 8, 15), fill=INK)
            d.line((5, 7, 9, 7), fill='#8da6b6')
        elif kind == 'sill':
            d.rectangle((0, 4, 15, 11), fill=INK)
            d.line((0, 5, 15, 5), fill=SILVER)
            d.line((0, 10, 15, 10), fill=STEEL)
    return im.transpose(art.image.Transpose.FLIP_LEFT_RIGHT) if side > 0 else im


def league_elevator(scene):
    m, art = scene.map, scene.art
    center, lower_y = max(m.warps, key=lambda p: p[1])
    upper_y = min(y for _, y in m.warps)
    for i, word in enumerate(scene.before):
        point = x, y = divmod(i, m.width)[::-1]
        offset = x - center
        number = word & MASK
        if point == (center, lower_y):
            kind, side = 'indicator', 0
        elif point in m.occupied or point in scene.fixture_cells:
            continue
        elif not word & COLLISION and number == 0x214:
            if abs(offset) <= 1 and lower_y - 2 <= y <= lower_y:
                kind, side = 'deck', offset
            else:
                kind, side = ('track' if abs(offset) == 2 else 'floor'), 0
        elif word & COLLISION and abs(offset) == 4 and number == 0x211 and upper_y < y <= lower_y:
            kind, side = 'rail', offset
        elif word & COLLISION and number == 0x211 and y == lower_y + 1:
            kind, side = 'sill', 0
        else:
            continue
        scene.stamp(x, y, elevator_surface(art, kind, side), skip_events=False)


def room_kind(name, prop):
    if name=='MINING_MUSEUM': return 'exhibit'
    if name=='OLD_CHATEAU': return 'statue'
    if name=='FLOWER_SHOP': return 'sink'
    if 'LIBRARY' in name or 'SCHOOL' in name: return 'shelf'
    if 'CYCLE_SHOP' in name: return 'bicycle'
    if 'LIGHTHOUSE' in name: return 'scope'
    if 'LEAGUE' in name: return 'console' if 'HALL_OF_FAME' in name else 'column'
    if 'GALACTIC' in name or 'IRONWORKS' in name or 'WINDWORKS' in name: return 'machine'
    if 'STORE' in name or 'shelf' in prop: return 'shelf'
    if 'tv' in prop: return 'screen'
    if 'plant' in prop: return 'plant'
    if 'chair' in prop or 'table' in prop: return 'desk'
    return 'console'


# Theme names are tied to map IDs, independent of the audit's numeric ordering.
LEAGUE_THEMES = {
    'POKEMON_LEAGUE_AARON_ROOM': ('forest',FOREST_STONE[1],FOREST_BACKING[1]),
    'POKEMON_LEAGUE_BERTHA_ROOM': ('sand',(184,139,71),(236,199,124)),
    'POKEMON_LEAGUE_FLINT_ROOM': ('fire',(106,43,48),(231,128,60)),
    'POKEMON_LEAGUE_LUCIAN_ROOM': ('psychic',(61,57,109),(151,127,184)),
    'POKEMON_LEAGUE_CHAMPION_ROOM': ('regal',(48,55,77),(197,165,94)),
}


@cache
def forest_surface(art, kind, edges=0, phase=0):
    if kind == 'backing':
        dark, base, face, coping = FOREST_BACKING
        im = art.image.new('RGBA', (16, 16), dark)
        rim = art.image.new('RGBA', (16, 16))
        d = art.draw(rim)
        d.rectangle((0, 0, 15, 5), fill=base)
        d.line((0, 1, 15, 1), fill=face)
        d.line((0, 0, 15, 0), fill=coping)
        for side in range(4):
            if edges & (1 << side):
                im.alpha_composite(rim.rotate(-90 * side))
        return im

    shade, base, light, joint = FOREST_STONE
    im = art.image.new('RGBA', (16, 16), base if not phase else shade)
    d = art.draw(im)
    joint_x = 15 if not phase else 7
    d.line((0, 15, 15, 15), fill=joint)
    d.line((joint_x, 0, joint_x, 14), fill=joint)
    d.line((2, 1, 5, 1), fill=light)
    d.point(((4, 10), (12, 4)), fill=light)
    return im


@cache
def forest_runner(art, edges, ornament, phase):
    im = forest_surface(art, 'stone', phase=phase).copy()
    d = art.draw(im)
    binding, ground, weave, border = FOREST_WEAVE
    leaf, light, trim = FOREST_LEAF
    north = 2 if edges & NORTH else 0
    south = 13 if edges & SOUTH else 15
    west = 2 if edges & WEST else 0
    east = 13 if edges & EAST else 15
    d.rectangle((west, north, east, south), fill=binding)
    d.rectangle((west + bool(edges & WEST), north + bool(edges & NORTH),
                 east - bool(edges & EAST), south - bool(edges & SOUTH)), fill=ground)
    d.point(((6, 6), (11, 11)), fill=weave)
    if edges & NORTH:
        d.line((west + 1, 4, east - 1, 4), fill=trim)
    if edges & SOUTH:
        d.line((west + 1, 11, east - 1, 11), fill=trim)
    for side, x in ((WEST, 4), (EAST, 11)):
        if edges & side:
            d.line((x, north + bool(edges & NORTH), x, south - bool(edges & SOUTH)), fill=trim)
            if ornament:
                dx = 1 if side == WEST else -1
                d.line((x, 13, x+3*dx, 9, x+6*dx, 4), fill=border)
                d.polygon(((x+2*dx, 10), (x+2*dx, 6), (x+4*dx, 7), (x+4*dx, 9)), fill=leaf)
                d.polygon(((x+4*dx, 8), (x+6*dx, 7), (x+8*dx, 7), (x+6*dx, 9)), fill=leaf)
                d.point((x+6*dx, 6), fill=light)
    return im


def league_tile(art, theme, kind):
    name,base,accent=theme
    im=art.image.new('RGBA',(16,16),base);d=art.draw(im)
    if kind=='wall':
        d.rectangle((1,2,14,12),fill=accent,outline=INK)
        d.line((0,0,15,0),fill=CREAM);d.line((0,15,15,15),fill=INK)
    elif name=='sand':
        d.line((0,15,15,15),fill=INK)
        d.line((15,0,15,15),fill=accent)
        d.point(((3,3),(10,9),(5,12)),accent)
    elif name=='fire':
        d.line((0,12,5,9,9,10,15,5),fill=accent)
        d.line((7,0,5,4,6,9),fill=INK)
    elif name=='psychic':
        d.rectangle((0,0,15,15),outline=accent)
        d.polygon(((8,3),(12,8),(8,12),(3,8)),outline=accent)
        d.point((8,8),CYAN)
    else:
        d.line((0,15,15,15),fill=INK)
        d.line((15,0,15,15),fill=INK)
        d.polygon(((8,5),(11,8),(8,11),(5,8)),outline=accent)
    return im


def league_column(art, theme):
    name,base,accent=theme
    im=art.image.new('RGBA',(32,32),base);d=art.draw(im)
    d.rectangle((3,2,28,6),fill=accent,outline=INK)
    d.rectangle((7,7,24,25),fill=accent,outline=INK)
    d.rectangle((3,26,28,31),fill=accent,outline=INK)
    for x in (11,16,21):d.line((x,8,x,24),fill=base)
    if name=='forest':
        for x,y in ((4,3),(21,4),(6,15),(22,18)):
            d.ellipse((x,y,x+6,y+5),fill=FOREST_LEAF[0],outline=FOREST_BACKING[0])
    elif name=='fire':
        d.rectangle((4,2,27,9),fill=INK,outline=accent)
        for x in (9,17,23):
            d.polygon(((x-3,7),(x-2,2),(x,4),(x+1,0),(x+3,7)),fill=AMBER)
        d.line((7,7,25,7),fill=CREAM)
    elif name=='psychic':
        d.polygon(((16,0),(24,9),(16,19),(8,9)),fill=PLUM,outline=CYAN)
        d.line((16,1,16,17),fill=WHITE)
    return im


def league_room(scene, name, anchor):
    m,a=scene.map,scene.art;theme=LEAGUE_THEMES[name]
    forest = theme[0] == 'forest'
    if forest:
        m.art.add_palette(FOREST_COLORS)
        open_at = lambda p: m.inside(p) and not scene.before[m.index(p)] & COLLISION
        runner = {(x, y) for x in range(6, 10) for y in range(4, 11) if open_at((x, y))}
    for y in range(m.height):
        for x in range(m.width):
            p=x,y;b=m.block(p)
            if p in m.warps:continue
            if not b&COLLISION and m.attribute(b&MASK)&255 in (0,8,0xB,0x2B):
                phase = (x + y) % 2
                if forest and p in runner:
                    edges = edge_mask(p, lambda q: q not in runner)
                    floor = forest_runner(a, edges, y % 2 == 1, phase)
                elif forest:
                    floor = forest_surface(a, 'stone', phase=phase)
                else:
                    floor = league_tile(a, theme, 'floor')
                scene.stamp(x,y,floor,skip_events=False)
            elif p not in m.occupied and b&COLLISION:
                wall = (forest_surface(a, 'backing', edge_mask(p, open_at)) if forest
                        else league_tile(a, theme, 'wall'))
                scene.stamp(x,y,wall)
    # Symmetric ceremonial columns leave the battle lane and both exits open.
    for x in (3,12):
        scene.fixture((x,7),league_column(a,theme),'themed column',radius=3)
    if theme[0]=='regal':
        for y in range(3,19):
            for x in range(6,10):
                p=x,y
                if m.inside(p) and not m.block(p)&COLLISION:
                    im=tile(a,'rug').copy();d=a.draw(im)
                    if x in (6,9):d.line((2 if x==6 else 13,0,2 if x==6 else 13,15),fill=AMBER,width=2)
                    scene.stamp(x,y,im,skip_events=False)
        # A continuous raised platform surrounds Cynthia at her unchanged (7,5).
        for y in range(3,8):
            for x in range(5,11):
                p=x,y
                if m.inside(p) and not m.block(p)&COLLISION and p not in m.warps:
                    im=league_tile(a,theme,'floor').copy();d=a.draw(im)
                    if x in (5,10):d.rectangle((0 if x==5 else 13,0,2 if x==5 else 15,15),fill=AMBER)
                    if y==3:d.rectangle((0,0,15,2),fill=AMBER)
                    if y==7:
                        for line in (1,6,11):
                            d.line((0,line,15,line),fill=CREAM);d.line((0,line+2,15,line+2),fill=INK)
                    scene.stamp(x,y,im,skip_events=False)
        # Entrance lift: retain both warp and arrival behavior on every cell.
        for y in (17,18):
            for x in (7,8,9):
                p=x,y
                if m.inside(p) and not m.block(p)&COLLISION:
                    im=league_tile(a,theme,'wall').copy();d=a.draw(im)
                    d.rectangle((1,1,14,14),outline=AMBER,width=2)
                    d.line((4,8,8,4,12,8),fill=CYAN,width=2)
                    scene.stamp(x,y,im,skip_events=False)
    return scene.receipt()


def furnish(scene, name, anchor, prop):
    m,a = scene.map,scene.art
    if name in LEAGUE_THEMES:return league_room(scene,name,anchor)
    # Replace the prototype checkerboards and stripe walls, with behavior intact.
    if name.startswith('GALACTIC_HQ_'):
        galactic_corridors(scene)
    else:
        for y in range(m.height):
            for x in range(m.width):
                point=x,y;word=m.block(point)
                if point in m.warps: continue
                behavior=m.attribute(word&MASK)&255
                if not word & COLLISION and behavior in (0,8,0xB,0x2B):
                    scene.stamp(x,y,tile(a,'floor'),skip_events=False)
                elif point not in m.occupied and word & COLLISION and any(m.inside(p) and not m.block(p)&COLLISION
                                             for p in ((x,y+1),(x-1,y),(x+1,y))):
                    image=tile(a,'wall')
                    if 'LIBRARY' in name and y>3:
                        image=fixture(a,'shelf',1).crop((0,16,16,32))
                    scene.stamp(x,y,image)
    kind=room_kind(name,prop)
    width=4 if name=='POKEMON_LEAGUE_HALL_OF_FAME' else 2
    x,y=scene.fixture(anchor,fixture(a,kind,width),kind,radius=5)
    # Equipment is grouped beside the documented fixture, leaving the central
    # aisle and every original actor/trigger approach connected.
    companions=('desk','shelf')
    if kind=='machine': companions=('console','machine')
    elif kind=='bicycle': companions=('bicycle','desk')
    elif kind=='scope': companions=('scope','desk')
    elif 'LEAGUE' in name: companions=('column','column')
    elif kind=='plant': companions=('desk','screen')
    elif kind=='sink': companions=('plant','plant')
    elif kind=='exhibit': companions=('exhibit','exhibit')
    for dx,detail in zip((-5,5),companions):
        scene.fixture((x+dx,y),fixture(a,detail),detail,radius=5)
    if 'LEAGUE' in name:
        for yy in range(y+2,min(m.height-1,y+7)):
            for xx in range(max(1,x),min(m.width-1,x+width)):
                point=xx,yy
                if point not in m.occupied and not m.block(point)&COLLISION:
                    scene.stamp(xx,yy,tile(a,'rug'))
    if name=='POKEMON_LEAGUE_HALL_OF_FAME':
        # The recording machine occupies the solid north alcove and retains its
        # existing behavior, which is used by the Hall of Fame interaction.
        for point in ((8,3),(8,4)):
            if m.inside(point) and m.block(point)&COLLISION:
                scene.stamp(*point,fixture(a,'console',1).crop((0,0 if point[1]==3 else 16,16,16 if point[1]==3 else 32)),solid=True)
    if name.startswith('POKEMON_LEAGUE_ELEVATOR_'):
        league_elevator(scene)
    return scene.receipt()


def solid_mart_shelves(m, art):
    points = {divmod(i, m.width)[::-1] for i, word in enumerate(m.blocks)
              if not word & COLLISION and word & MASK in MART_SHELF_FACES}
    if not points:
        return 0

    def open_neighbors(point):
        x, y = point
        return {p for dx, dy in NEIGHBORS if m.inside(p := (x + dx, y + dy))
                and not m.block(p) & COLLISION}

    # The wall-side pocket beyond the last shelf was entered through the shelves.
    # Check aisle and event connectivity with that dead end excluded.
    pockets = {p for point in points for p in open_neighbors(point) - points
               if p[0] in (0, m.width - 1) and open_neighbors(p) <= points}
    if not Scene(m, art).safe_solid(points | pockets):
        raise ValueError(f'{m.header}: shelf faces would obstruct a shop approach')
    for point in points:
        m.blocks[m.index(point)] |= COLLISION_IMPASSABLE
    m.new_solids.update(points)
    return len(points)


def convert(maps, art):
    findings={}
    galactic_banks = set()
    for finding,name,anchor,prop in FURNISHINGS:
        m = maps[name]
        if name.startswith('GALACTIC_HQ_') and m.art not in galactic_banks:
            m.art.add_palette(GALACTIC_COLORS)
            galactic_banks.add(m.art)
        evidence=furnish(Scene(m,art),name,anchor,prop)
        findings[finding]=dict(category='interior furnishings',anchor=anchor,**evidence)
    return findings


@cache
def secondary_surface(art, theme, kind):
    styles = {
        'house': ('#dbbc92', '#b48f67', '#a37955', '#efe1bf', '#875f46'),
        'gate': ('#b1bdbe', '#94a1a1', '#667a7f', '#d2ded7', '#45616f'),
        'tower': ('#81899a', '#636d80', '#454c62', '#a9acb8', '#555c70'),
    }
    floor, joint, base, plaster, trim = styles[theme]
    im = art.image.new('RGBA', (16, 16), floor)
    d = art.draw(im)
    if kind in ('floor', 'runner'):
        for y in (7, 15):
            d.line((0, y, 15, y), fill=joint)
            x = 5 if y == 7 else 12
            d.line((x, y - 7, x, y), fill=joint)
        if theme == 'house':
            d.line((3, 3, 9, 3), fill='#e7c89f')
            d.line((8, 11, 12, 11), fill='#e7c89f')
        elif kind == 'runner':
            d.rectangle((0, 0, 15, 15), fill='#527891')
            d.line((1, 0, 1, 15), fill='#bbd5d8')
            d.line((14, 0, 14, 15), fill='#bbd5d8')
            d.line((6, 8, 8, 5, 10, 8), fill='#d2ded7')
    elif kind == 'wall':
        d.rectangle((0, 0, 15, 15), fill=plaster)
        d.rectangle((0, 10, 15, 15), fill=base)
        d.line((0, 9, 15, 9), fill=trim)
        d.line((0, 15, 15, 15), fill=trim)
        if theme == 'tower':
            d.line((0, 4, 15, 4), fill=trim)
            d.line((8, 0, 8, 4), fill=trim)
            d.line((3, 5, 3, 9), fill=trim)
    elif kind == 'cap':
        d.rectangle((0, 0, 15, 15), fill=base)
        d.line((0, 0, 15, 0), fill=plaster)
        d.line((0, 2, 15, 2), fill=trim)
        d.line((0, 15, 15, 15), fill=trim)
    elif kind == 'memorial':
        im = secondary_surface(art, theme, 'floor').copy()
        d = art.draw(im)
        d.rectangle((2, 11, 13, 14), fill=base, outline='#404455')
        d.rounded_rectangle((4, 1, 11, 12), 2, fill='#9a9daf', outline='#404455')
        d.line((6, 3, 9, 3), fill='#d5cccb')
        d.line((6, 7, 9, 7), fill=trim)
        d.line((6, 9, 9, 9), fill=trim)
    elif kind == 'sign':
        im = secondary_surface(art, theme, 'wall').copy()
        d = art.draw(im)
        d.rectangle((1, 0, 14, 9), fill='#527891', outline='#45616f')
        d.ellipse((2, 4, 6, 8), outline='#d2ded7')
        d.ellipse((9, 4, 13, 8), outline='#d2ded7')
        d.line((4, 6, 7, 3, 10, 6, 6, 6, 7, 3), fill='#d2ded7')
    return im


def small_fixture(scene, candidates, kind, image):
    for x, y in candidates:
        cells = {(x + dx, y + dy) for dx in range(image.width // 16)
                 for dy in range(image.height // 16)}
        if cells & scene.fixture_cells or not scene.safe_solid(cells):
            continue
        scene.stamp(x, y, image, solid=True)
        scene.fixture_cells.update(cells)
        scene.fixtures.append(dict(kind=kind, origin=(x, y), cells=sorted(cells)))
        return True
    return False


def secondary_room(scene, theme):
    m, art = scene.map, scene.art
    floors = {divmod(i, m.width)[::-1] for i, word in enumerate(scene.before)
              if not word & COLLISION and word & MASK in HOME_FLOORS}
    if not floors:
        return
    walls = {divmod(i, m.width)[::-1] for i, word in enumerate(scene.before)
             if word & COLLISION and word & MASK in HOME_WALLS}
    x_mid = sorted(x for x, _ in m.warps)[len(m.warps) // 2] if m.warps else m.width // 2
    for x, y in sorted(floors - m.warps.keys()):
        kind = 'runner' if theme == 'gate' and x == x_mid else 'floor'
        scene.stamp(x, y, secondary_surface(art, theme, kind), skip_events=False)
    for point in sorted(walls - m.occupied):
        x, y = point
        exposed = edge_mask(point, floors.__contains__)
        if theme == 'tower' and exposed.bit_count() >= 3:
            scene.stamp(x, y, secondary_surface(art, theme, 'memorial'), solid=True)
        else:
            kind = 'wall' if exposed & 4 else 'cap'
            scene.stamp(x, y, secondary_surface(art, theme, kind))

    north = sorted((p for p in walls - m.occupied if (p[0], p[1] + 1) in floors),
                   key=lambda p: (p[1], abs(p[0] - x_mid), p[0]))
    if theme == 'gate':
        if north:
            scene.stamp(*north[0], secondary_surface(art, theme, 'sign'))
        counters = sorted((divmod(i, m.width)[::-1] for i, word in enumerate(scene.before)
                           if m.attribute(word & MASK) & 0xFF == 0x80 and word & COLLISION),
                          key=lambda p: (abs(p[0] - x_mid) + abs(p[1] - 5), p))
        station = next((p for p in counters if edge_mask(p, floors.__contains__) and p not in m.occupied), None)
        if station is not None:
            x, y = station
            for point in (station, (x, y + 1)):
                if point in counters and point not in m.occupied:
                    scene.stamp(*point, fixture(art, 'desk', 1))
    elif theme == 'tower':
        # Leave stair landings and all approaches exactly as staged.
        front = [p for p in north if p[1] > min(y for _, y in floors)]
        for point in front[::5]:
            scene.stamp(*point, secondary_surface(art, theme, 'memorial'))
    else:
        # Put the desk on an existing partition when one is available.
        usable = walls | floors
        anchors = [p for p in sorted(usable) if (p[0], p[1] + 1) in floors]
        anchors.sort(key=lambda p: (p not in walls, p[1], abs(p[0] - x_mid), p[0]))
        for kind in ('desk', 'shelf', 'plant'):
            im = fixture(art, kind, 2 if kind == 'desk' else 1)
            candidates = [(x, y) for x, y in anchors
                          if all((x + dx, y + dy) in usable for dx in range(im.width // 16)
                                 for dy in range(im.height // 16))
                          and (x, y) in walls]
            if kind == 'desk':
                candidates.sort(key=lambda p: not edge_mask((p[0], p[1] - 1), floors.__contains__))
            small_fixture(scene, candidates, kind, im)
        rugs = [p for p in sorted(floors - m.occupied) if edge_mask(p, floors.__contains__) == 15
                and not m.block(p) & COLLISION]
        if rugs:
            point = min(rugs, key=lambda p: (abs(p[0] - x_mid), -p[1], p[0]))
            scene.stamp(*point, tile(art, 'rug'))
    return scene.receipt()


def furnish_secondary(maps, art):
    already_furnished = {name for _, name, _, _ in FURNISHINGS}
    findings = {}
    for name, m in maps.items():
        if m.theme != 'Home' or m.outside or name in already_furnished:
            continue
        if not m.art.generated_palettes:
            m.art.add_palette(HOME_COLORS)
        theme = ('tower' if name.startswith('ROUTE_209_LOST_TOWER_')
                 else 'gate' if name.startswith('ROUTE_206_CYCLING_ROAD_') else 'house')
        result = secondary_room(Scene(m, art), theme)
        if result:
            findings[name] = dict(theme=theme, **result)
    return findings
