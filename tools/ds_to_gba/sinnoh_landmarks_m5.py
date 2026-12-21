"""Original terrain artwork laid over the M5 regional movement grid."""

from functools import cache

from .m55e_convergence_m5 import NORTH, edge_mask
from .sinnoh_polish_m5 import COLLISION, INK, MASK, STEEL, dress_puddles

WOOD = (159, 109, 71)
WOOD_EDGE = (101, 69, 59)
WOOD_LIGHT = (208, 167, 107)


def terrain_cells(map_, behavior, anchors, *, solid):
    points = set()
    for i, block in enumerate(map_.original):
        if bool(block & COLLISION) == solid and map_.attribute(block & MASK) & 0xFF == behavior:
            points.add(divmod(i, map_.width)[::-1])
    if not set(anchors) <= points or points & map_.warps.keys():
        raise ValueError(f"{map_.header}: changed terrain footprint for behavior {behavior:#x}")
    return points


def trail(map_, art):
    ground = art.render(map_.primary, map_.art.bank, 0x14)
    images = []
    for side in (-1, 1):
        image = ground.copy()
        d = art.draw(image)
        edge = ((4, 0), (3, 5), (5, 9), (4, 15))
        if side > 0:
            edge = tuple((15 - x, y) for x, y in edge)
        boundary = 15 if side < 0 else 0
        d.polygon((*edge, (boundary, 15), (boundary, 0)), fill=(191, 157, 111))
        d.line(edge, fill=(159, 124, 92))
        d.point(((8, 3), (11, 12), (13, 6)), (226, 198, 139))
        images.append(image)
    for y in range(26, 32):
        for side, x in enumerate((15, 16)):
            point = x, y
            if map_.block(point) != 0x3014 or point in map_.occupied:
                raise ValueError(f"{map_.header}: unexpected trail at {point}")
            map_.picture(point, images[side])
    return 12


def bike_ramps(map_, art, anchors):
    points = terrain_cells(map_, 0xD1, anchors, solid=False)
    base = art.render(map_.primary, map_.art.bank, 0x14)
    for x, y in sorted(points):
        image = base.copy()
        d = art.draw(image)
        top, bottom = (x, y - 1) not in points, (x, y + 1) not in points
        d.rectangle((1, 0, 14, 15), fill=WOOD_EDGE)
        d.rectangle((2, 0, 13, 15), fill=WOOD)
        for line in (3, 8, 13):
            d.line((2, line, 13, line), fill=WOOD_LIGHT)
            d.line((3, line + 1, 12, line + 1), fill=WOOD_EDGE)
        if top:
            d.line((1, 0, 14, 0), fill=WOOD_LIGHT)
        if bottom:
            d.line((1, 15, 14, 15), fill=WOOD_EDGE)
        map_.picture((x, y), image)
    return len(points)


def snow_bridge(map_, art):
    points = terrain_cells(map_, 0x78, ((46, 17),), solid=False)
    for x, y in sorted(points):
        image = art.image.new("RGBA", (16, 16), WOOD)
        d = art.draw(image)
        for line in (0, 4, 8, 12):
            d.line((0, line, 15, line), fill=WOOD_EDGE)
            d.line((0, line + 1, 15, line + 1), fill=WOOD_LIGHT)
        for neighbor, edge in ((x - 1, 0), (x + 1, 15)):
            if (neighbor, y) not in points:
                # The narrow irons are flush with the deck. Both halves remain walkable.
                inside = 1 if edge == 0 else 14
                d.line((edge, 0, edge, 15), fill=INK)
                d.line((inside, 0, inside, 15), fill=STEEL)
        map_.picture((x, y), image)
    return len(points)


def snow_climb(map_, art):
    points = terrain_cells(map_, 0xEF, ((35, 10), (35, 16)), solid=True)
    for point in sorted(points):
        image = art.render(map_.primary, map_.art.bank, map_.block(point) & MASK).copy()
        d = art.draw(image)
        d.polygon(((2, 0), (13, 0), (12, 4), (14, 9), (13, 15), (2, 15),
                   (4, 9), (3, 5)), fill=(106, 125, 139), outline=INK)
        for x, y in ((5, 2), (9, 6), (5, 11)):
            d.line((x, y, x + 3, y), fill=(215, 229, 232), width=2)
            d.line((x, y + 2, x + 3, y + 2), fill=INK)
        map_.picture(point, image)
    return len(points)


def convert(maps, art):
    findings = {
        "SIN-P2-001": ("ACUITY_LAKEFRONT", dress_puddles(maps["ACUITY_LAKEFRONT"], art, ((18, 21),))),
        "SIN-P2-150": ("ROUTE_201", trail(maps["ROUTE_201"], art)),
        "SIN-P2-155": ("ROUTE_207", bike_ramps(maps["ROUTE_207"], art, ((18, 14),))),
        "SIN-P2-160": ("ROUTE_209", bike_ramps(maps["ROUTE_209"], art, ((41, 7), (50, 19)))),
        "SIN-P2-165": ("ROUTE_210_SOUTH", bike_ramps(maps["ROUTE_210_SOUTH"], art, ((13, 73), (18, 81)))),
        "SIN-P2-172": ("ROUTE_216", snow_bridge(maps["ROUTE_216"], art)),
        "SIN-P2-173": ("ROUTE_216", snow_climb(maps["ROUTE_216"], art)),
    }
    return {key: dict(map=name, cells=count) for key, (name, count) in findings.items()}

# All art below is drawn at the GBA's native pixel scale. Existing source art,
# event templates, movement behaviors and puzzle metatile IDs remain stable.
from .scenery_m5 import (
    AMBER, BLUE, CREAM, CYAN, GREEN, PLUM, RUSSET, SILVER, TIMBER, WHITE, Scene, fixture, label, tile,
)
from .sinnoh_landmark_ledger_m5 import LANDMARKS


def turbine(art):
    im=art.image.new('RGBA',(32,48));d=art.draw(im)
    # Transparent overhangs retain the actual grass or solid boundary below.
    d.rectangle((12,17,19,43),fill=STEEL,outline=INK)
    d.line((14,18,14,42),fill=WHITE,width=2)
    d.polygon(((7,47),(10,41),(21,41),(24,47)),fill=SILVER,outline=INK)
    for points in (((15,17),(14,1),(18,1),(18,16)),
                   ((17,16),(30,24),(28,27),(16,19)),
                   ((15,18),(1,25),(0,21),(14,15))):
        d.polygon(points,fill=WHITE,outline=INK)
    d.ellipse((12,14,20,22),fill=SILVER,outline=INK)
    d.rectangle((14,16,17,19),fill=CYAN)
    return im


def fountain(art):
    im=art.image.new('RGBA',(64,64),STEEL);d=art.draw(im)
    d.ellipse((1,10,62,60),fill=INK,outline=CREAM,width=2)
    d.ellipse((5,11,58,54),fill=SILVER,outline=WHITE,width=2)
    d.ellipse((9,14,54,49),fill=BLUE,outline=INK)
    d.arc((12,17,51,46),0,160,fill=WHITE,width=2)
    d.ellipse((23,26,40,41),fill=STEEL,outline=INK)
    d.rectangle((28,14,35,34),fill=SILVER,outline=INK)
    d.ellipse((21,10,42,19),fill=CREAM,outline=INK)
    d.line((31,12,31,2),fill=CYAN,width=3)
    d.arc((15,1,47,26),180,360,fill=WHITE,width=2)
    return im


def monument(art):
    im=art.image.new('RGBA',(64,64),STEEL);d=art.draw(im)
    d.rectangle((4,48,59,61),fill=CREAM,outline=INK,width=2)
    d.rectangle((10,43,53,49),fill=SILVER,outline=INK)
    d.polygon(((17,44),(23,34),(21,18),(16,11),(28,14),(33,5),(39,15),
               (48,19),(43,25),(36,22),(35,34),(46,43)),fill=SILVER,outline=INK)
    d.line((25,19,28,34,22,42),fill=WHITE,width=2)
    d.line((35,16,39,18),fill=CYAN,width=2)
    d.rectangle((22,53,41,57),fill=INK);d.line((25,55,38,55),fill=AMBER)
    return im


def snowpoint_temple(art):
    im=art.image.new('RGBA',(96,96),STEEL);d=art.draw(im)
    d.polygon(((2,25),(47,1),(93,25)),fill=CREAM,outline=INK)
    d.polygon(((14,21),(47,6),(81,21)),fill=SILVER,outline=INK)
    d.rectangle((1,25,94,32),fill=CREAM,outline=INK,width=2)
    d.rectangle((7,33,88,84),fill=SILVER,outline=INK)
    for x in (11,27,61,77):
        d.rectangle((x,35,x+7,80),fill=CREAM,outline=INK)
        d.line((x+3,37,x+3,78),fill=STEEL)
    # A sealed portal marks the deliberately excluded postgame interior.
    d.rectangle((38,47,57,84),fill=INK,outline=CREAM,width=2)
    d.rectangle((41,50,54,81),fill=PLUM,outline=STEEL)
    d.polygon(((47,54),(52,62),(47,71),(43,62)),fill=CYAN,outline=INK)
    for y in (85,89,93):
        d.rectangle((0,y,95,y+2),fill=CREAM,outline=INK)
    return im


# Exact source wall footprints, anchored immediately above their real doors.
TOWN_FRONTAGES = {
    'FLOAROMA_TOWN': ((18,39), (5,4), ((20,43),), 'BLOOM'),
    'PASTORIA_CITY': ((32,5), (5,4), ((34,9),(35,9)), 'MARSH'),
    'SOLACEON_TOWN': ((6,3), (6,2), ((9,5),), 'DAY CARE'),
}


def frontage_image(art, width, height, word, door_columns=()):
    w,h=width*16,height*16
    im=art.image.new('RGBA',(w,h),STEEL);d=art.draw(im)
    roof=max(12,h//2-5)
    d.rectangle((2,roof,w-3,h-1),fill=CREAM,outline=INK)
    d.polygon(((0,roof),(7,0),(w-8,0),(w-1,roof)),fill=PLUM,outline=INK)
    for yy in range(4,roof,5):d.line((7,yy,w-8,yy),fill=SILVER)
    for xx in (7,w-20):
        d.rectangle((xx,roof+4,xx+12,h-5),fill=BLUE,outline=INK)
        d.line((xx+6,roof+4,xx+6,h-5),fill=STEEL)
    plaque=label(art,word,width)
    im.alpha_composite(plaque,(0,max(0,roof-7)))
    for column in door_columns:
        left=column*16
        d.rectangle((left,h-13,left+15,h-1),fill=INK,outline=STEEL)
        d.line((left+2,h-11,left+2,h-1),fill=AMBER)
    return im


def stamp_frontage(scene, origin, image, doors):
    """Validate the entire frontage before drawing a single tile."""
    m,a=scene.map,scene.art;x,y=origin
    cells={(x+dx,y+dy) for dx in range(image.width//16) for dy in range(image.height//16)}
    if not all(m.supports_fixture(p) for p in cells):
        raise ValueError(f'{m.header}: incomplete frontage footprint at {origin}')
    if not all(p in m.warps and not m.block(p)&COLLISION for p in doors):
        raise ValueError(f'{m.header}: frontage door is not an open warp')
    # The Marsh pavilion replaces a forest gate. Turn every affected complete
    # tree into solid stone buttresses so no half canopy survives at its sides.
    buttresses=set().union(*(tree-cells for tree in m.tree_footprints if tree&cells))
    if any(not m.supports_fixture(p) for p in buttresses):
        raise ValueError(f'{m.header}: frontage intersects an event tree')
    for p in sorted(buttresses):scene.stamp(*p,tile(a,'wall'))
    # All wall cells are already solid; validating the complete affected trees
    # above permits this one atomic frontage without a per-tile tree cut.
    count=scene.stamp(x,y,image)
    scene.solids.update(cells|buttresses)
    if count != len(cells):raise ValueError(f'{m.header}: truncated frontage')
    scene.fixtures.append(dict(kind='complete frontage',origin=origin,size=(image.width//16,image.height//16),
                               cells=sorted(cells),doors=doors))
    return count


def facade(scene, anchor, word):
    m,a=scene.map,scene.art
    if m.header in TOWN_FRONTAGES:
        origin,size,doors,word=TOWN_FRONTAGES[m.header]
        return stamp_frontage(scene,origin,frontage_image(a,*size,word,tuple(p[0]-origin[0] for p in doors)),doors)
    x,y=anchor
    nearby=sorted(m.warps,key=lambda p:abs(p[0]-x)+abs(p[1]-y))
    door=nearby[0] if nearby and abs(nearby[0][0]-x)+abs(nearby[0][1]-y)<12 else (x,y+3)
    # Keep the already-passed civic scenes unchanged.
    origin=(door[0]-2,door[1]-4)
    image=a.image.new('RGBA',(80,64),STEEL);d=a.draw(image)
    d.polygon(((0,25),(8,1),(71,1),(79,25)),fill=PLUM,outline=INK)
    for yy in (6,12,18):d.line((8,yy,71,yy),fill=SILVER)
    d.rectangle((3,26,76,63),fill=CREAM,outline=INK)
    d.rectangle((5,28,74,31),fill=STEEL)
    for xx in (8,57):
        d.rectangle((xx,38,xx+13,52),fill=INK,outline=STEEL)
        d.rectangle((xx+2,40,xx+11,49),fill=BLUE)
        d.line((xx+6,39,xx+6,51),fill=SILVER)
    image.alpha_composite(label(a,word,5),(0,16))
    trees=set().union(*m.tree_footprints) if m.tree_footprints else set()
    count=0
    for dx in range(5):
        for dy in range(4):
            p=origin[0]+dx,origin[1]+dy
            if m.supports_fixture(p) and p not in trees:
                count+=scene.stamp(*p,image.crop((dx*16,dy*16,dx*16+16,dy*16+16)),solid=True)
    if not count:scene.fixture((anchor[0],anchor[1]-2),label(a,word,5),word,radius=5)
    return count


def bridges(scene):
    m,a=scene.map,scene.art
    points={divmod(i,m.width)[::-1] for i,b in enumerate(m.blocks)
            if 0x70 <= m.attribute(b&MASK)&255 <= 0x7C and not b&COLLISION}
    for x,y in sorted(points):
        scene.stamp(x,y,tile(a,'panel' if m.header=='SUNYSHORE_CITY' else 'deck'),skip_events=False)
    # Full rails sit on solid banks beside the deck, never on a walkable cell.
    tree_cells=set().union(*m.tree_footprints) if m.tree_footprints else set()
    rails={(x,y+dy) for x,y in points for dy in (-1,1) if (x,y+dy) not in points}
    for p in sorted(rails):
        if m.supports_fixture(p) and p not in tree_cells:
            scene.stamp(*p,tile(a,'rail'),solid=True)
    if m.header != 'SUNYSHORE_CITY':
        bridge_ends(scene, points)
    return len(points)


def bridge_ends(scene, planks):
    """Cap each connected deck where its long axis meets ordinary ground."""
    m, art = scene.map, scene.art
    pending = set(planks)
    while pending:
        component = [min(pending)]
        pending.remove(component[0])
        for x, y in component:
            for p in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if p in pending:
                    pending.remove(p)
                    component.append(p)
        xs, ys = zip(*component)
        horizontal = max(xs) - min(xs) > max(ys) - min(ys)
        for x, y in component:
            for direction in (-1, 1):
                land = (x + direction, y) if horizontal else (x, y + direction)
                if (land in planks or not m.inside(land) or m.block(land) & COLLISION
                        or m.attribute(m.block(land) & MASK) & 0xFF not in (0, 2, 3, 0x38, 0x39, 0x3B)):
                    continue
                below = (x, y + 1) if horizontal else (x + 1, y)
                above = (x, y - 1) if horizontal else (x - 1, y)
                image = bridge_threshold(art, horizontal, direction, above not in planks, below not in planks)
                scene.stamp(x, y, image)


@cache
def bridge_threshold(art, horizontal, direction, left_post, right_post):
    overlay = art.image.new('RGBA', (16, 16))
    d = art.draw(overlay)
    d.rectangle((0, 0, 15, 2), fill=WOOD_EDGE)
    d.line((0, 1, 15, 1), fill=WOOD_LIGHT)
    for x, post in ((0, left_post), (12, right_post)):
        if post:
            d.rectangle((x, 0, x + 3, 9), fill=WOOD, outline=INK)
            d.line((x + 1, 1, x + 1, 7), fill=WOOD_LIGHT)
    angle = -90 * direction if horizontal else (180 if direction > 0 else 0)
    image = tile(art, 'deck').copy()
    image.alpha_composite(overlay.rotate(angle))
    return image


DISTORTION_COLORS = ((0, 0, 0), (33, 29, 49), (42, 37, 61), (52, 46, 74),
                     (62, 54, 87), (72, 64, 101), (83, 73, 113), (96, 84, 125),
                     (117, 101, 144), (48, 76, 101), (52, 114, 139), (56, 166, 181),
                     CYAN, (176, 247, 241), (142, 131, 167), (69, 54, 90))


@cache
def dimensional_stone(art, phase, edges, face=False, inlay=0):
    (_, black, dark, shadow, shale, stone, facet, light, lilac, teal_dark,
     teal, glow, cyan, white, _, violet) = DISTORTION_COLORS
    im = art.image.new('RGBA', (16, 16), shale)
    d = art.draw(im)
    if face:
        d.rectangle((0, 0, 15, 15), fill=black)
        if edges & NORTH:
            d.polygon(((0, 0), (15, 0), (15, 8), (12, 11), (8, 10), (6, 13), (0, 9)), fill=dark)
            d.line((0, 1, 15, 1), fill=teal)
            d.line((0, 0, 15, 0), fill=glow)
            d.line((3, 3, 5, 6, 5, 9), fill=shadow)
            d.line((11, 3, 10, 7), fill=teal_dark)
        return im

    if phase == 0:
        d.polygon(((0, 5), (5, 2), (12, 3), (15, 8), (12, 13), (4, 14), (0, 10)), fill=stone)
        d.line((0, 5, 5, 2, 12, 3, 15, 8), fill=facet)
        d.line((4, 14, 12, 13, 15, 8), fill=shadow)
        d.point((8, 6), light)
    elif phase == 1:
        d.polygon(((0, 0), (15, 0), (11, 5), (7, 7), (0, 5)), fill=shadow)
        d.polygon(((2, 13), (7, 9), (13, 11), (15, 15), (3, 15)), fill=facet)
        d.line((2, 13, 7, 9, 13, 11), fill=light)
    else:
        d.polygon(((0, 3), (7, 2), (10, 6), (7, 12), (0, 14)), fill=stone)
        d.line((7, 2, 10, 6, 7, 12, 0, 14), fill=shadow)
        d.line((11, 7, 14, 5, 15, 5), fill=violet)
        d.point((13, 8), lilac)

    if inlay:
        # A broken, off-axis lattice inside the platform. Keep the much
        # brighter cyan edge, round warp nodes and waterfall rings distinct.
        d.line((0, 7, 7, 14, 14, 7, 7, 0, 0, 7), fill=shadow, width=2)
        d.line((1, 7, 7, 13, 13, 7, 7, 1, 1, 7), fill=light)
        d.polygon(((4, 7), (7, 4), (10, 7), (7, 10)), fill=teal_dark, outline=shadow)
        d.line((6, 7, 8, 7), fill=glow if inlay == 2 else teal)
        if inlay == 2:
            d.point((7, 6), fill=lilac)
            d.point((7, 7), fill=cyan)
    if edges:
        edge = art.image.new('RGBA', (16, 16))
        d = art.draw(edge)
        d.rectangle((0, 0, 15, 4), fill=teal_dark)
        d.line((0, 0, 15, 0), fill=teal)
        d.line((0, 1, 15, 1), fill=cyan)
        d.line((3, 1, 7, 1), fill=white)
        d.line((0, 3, 15, 3), fill=glow)
        for side in range(4):
            if edges & (1 << side):
                im.alpha_composite(edge.rotate(-90 * side))
    return im


def distortion_platform(scene):
    m, art = scene.map, scene.art
    if DISTORTION_COLORS not in m.art.generated_palettes.values():
        m.art.add_palette(DISTORTION_COLORS)

    def platform(p):
        return m.inside(p) and not scene.before[m.index(p)] & COLLISION

    for y in range(m.height):
        for x in range(m.width):
            point = x, y
            word = scene.before[m.index(point)]
            number = word & MASK
            if number == 0x200 and not word & COLLISION and point not in m.warps:
                exposed = edge_mask(point, lambda p: not platform(p))
                inlay = 0
                if not exposed and point not in m.occupied:
                    if (x + 2 * y) % 6 == 1:
                        inlay = 1
                    if m.header == "DISTORTION_WORLD_B7F" and (abs(x - 12), y) in ((3, 5), (5, 7), (3, 9)):
                        inlay = 2
                scene.stamp(x, y, dimensional_stone(art, (x + 2 * y) % 3, exposed, inlay=inlay),
                            skip_events=False)
            elif number in (0x205, 0x200) and word & COLLISION and point not in m.occupied:
                north_face = edge_mask(point, platform) & NORTH
                im = dimensional_stone(art, 0, north_face, face=True) if north_face else tile(art, 'void')
                scene.stamp(x, y, im)


def floating_stage(scene):
    m,a=scene.map,scene.art
    if m.header != 'DISTORTION_WORLD_GIRATINA_ROOM':
        return distortion_platform(scene)
    for y in range(m.height):
        for x in range(m.width):
            p=x,y;b=m.block(p);number=b&MASK
            if number==0x200 and not b&COLLISION:  # Ordinary ground only.
                im=tile(a,'stone').copy();d=a.draw(im)
                distance=abs(x-12)+abs(y-10)
                if distance<=8:
                    d.rectangle((0,0,15,15),fill=PLUM)
                    d.line((0,15,15,15),fill=INK)
                    if distance==8:
                        d.rectangle((0,0,15,15),outline=CYAN,width=2)
                    elif distance<3:
                        d.line((0,7,15,7),fill=AMBER)
                elif x in (11,12,13):
                    d.line((6,0,6,15),fill=CYAN)
                for dx,dy,edge in ((0,-1,(0,0,15,2)),(0,1,(0,13,15,15)),
                                   (-1,0,(0,0,2,15)),(1,0,(13,0,15,15))):
                    q=x+dx,y+dy
                    if not m.inside(q) or m.block(q)&COLLISION:
                        d.rectangle(edge,fill=INK)
                scene.stamp(x,y,im,skip_events=False)
            elif number in (0x205,0x200) and b&COLLISION and p not in m.occupied:
                # Drop edges and distant void stay visibly darker than the stage.
                im=tile(a,'void').copy();d=a.draw(im)
                if m.inside((x,y-1)) and not m.block((x,y-1))&COLLISION:
                    d.line((0,0,15,0),fill=CREAM);d.line((2,2,2,8),fill=STEEL)
                scene.stamp(x,y,im,solid=True)


def summit(scene, distorted):
    m,a=scene.map,scene.art
    # Sixteen classical columns frame, rather than intersect, the story aisle.
    for x in (23,37):
        for y in (10,15,20,25,30,35,40,45):
            column=a.image.new('RGBA',(32,64),STEEL);d=a.draw(column)
            d.rectangle((3,1,28,8),fill=CREAM,outline=INK,width=2)
            d.rectangle((7,9,24,52),fill=SILVER,outline=INK,width=2)
            for xx in (11,16,21):d.line((xx,10,xx,51),fill=STEEL)
            d.line((9,10,9,50),fill=WHITE)
            d.rectangle((3,53,28,62),fill=CREAM,outline=INK,width=2)
            scene.fixture((x,y),column,'temple column',radius=3)
    for y in range(9,51):
        for x in range(25,36):
            p=x,y
            if p not in m.occupied and not m.block(p)&COLLISION:
                scene.stamp(x,y,tile(a,'stone'))
    if distorted:
        # A luminous ring in the floor; every story coordinate is retained.
        for y in range(23,28):
            for x in range(28,35):
                p=x,y
                if p not in m.occupied and not m.block(p)&COLLISION:
                    im=tile(a,'stone').copy();d=a.draw(im)
                    if y in (23,27) or x in (28,34):d.line((1,7,14,7),fill=CYAN,width=2)
                    scene.stamp(x,y,im)


def garden(scene, name, anchor):
    m,a=scene.map,scene.art
    if name in ('FLOAROMA_MEADOW','SENDOFF_SPRING'):
        for i,b in enumerate(m.blocks):
            p=divmod(i,m.width)[::-1];behavior=m.attribute(b&MASK)&255
            if not b&COLLISION and behavior in (0,2,3,8):
                scene.stamp(*p,tile(a,'flowers' if name=='FLOAROMA_MEADOW' and (p[0]//3+p[1]//3)%4==0
                                    else 'meadow'),skip_events=False)
            elif b&COLLISION and p not in m.occupied:
                # A continuous leafy boundary over the old rock faces.
                if any(m.inside(q) and not m.block(q)&COLLISION for q in
                       ((p[0]-1,p[1]),(p[0]+1,p[1]),(p[0],p[1]-1),(p[0],p[1]+1))):
                    im=tile(a,'meadow').copy();d=a.draw(im)
                    d.ellipse((0,0,15,15),fill=GREEN,outline=INK)
                    d.arc((2,2,13,13),180,330,fill=CREAM)
                    scene.stamp(*p,im,solid=True)
    else:
        cx,cy=anchor
        for y in range(max(1,cy-5),min(m.height-1,cy+6)):
            for x in range(max(1,cx-7),min(m.width-1,cx+8)):
                p=x,y;b=m.block(p)
                if p not in m.occupied and not b&COLLISION and m.attribute(b&MASK)&255 in (0,2,3):
                    if name=='TWINLEAF_TOWN':kind='dirt' if abs(x-cx)<3 else 'meadow'
                    elif name=='TROPHY_GARDEN':kind='stone' if x in (cx-5,cx+5) or y in (cy-4,cy+4) else 'flowers'
                    else:kind='flowers'
                    scene.stamp(x,y,tile(a,kind))


def lakebed(scene):
    m,a=scene.map,scene.art
    wet={divmod(i,m.width)[::-1] for i,b in enumerate(m.blocks)
         if not b&COLLISION and m.attribute(b&MASK)&255==0x16}
    for i,b in enumerate(tuple(m.blocks)):
        p=divmod(i,m.width)[::-1]
        if not b&COLLISION and p not in m.warps:
            behavior=m.attribute(b&MASK)&255
            if behavior in (0,2,3,8):
                scene.stamp(*p,tile(a,'mud'),skip_events=False)
            elif behavior==0x16:
                # Preserve the continuous shallow shore shape over muddy earth.
                x,y=p
                edges=tuple((x+dx,y+dy) in wet for dx,dy in ((0,-1),(-1,0),(1,0),(0,1)))
                north,west,east,south=edges
                corners=(north and west and (x-1,y-1) in wet,
                         north and east and (x+1,y-1) in wet,
                         south and west and (x-1,y+1) in wet,
                         south and east and (x+1,y+1) in wet)
                scene.stamp(*p,a.puddle(tile(a,'mud').tobytes(),edges+corners),skip_events=False)


def twinleaf(scene, anchor):
    m,a=scene.map,scene.art
    garden(scene,'TWINLEAF_TOWN',anchor)
    # Portal frontages can already have replaced complete source trees with
    # houses. Protect the surviving trees, while recoloring those new roofs too.
    trees=[tree for tree in m.tree_footprints
           if any(m.block(p)==m.original[m.index(p)] for p in tree)]
    tree_cells=set().union(*trees) if trees else set()
    roofs={(px,py) for dx,dy in m.warps for px in range(dx-2,dx+4) for py in range(dy-4,dy)}
    # Recolor only the existing house roof inks; walls, doors and trees retain
    # their original outlines and every movement attribute.
    for y in range(m.height):
        for x in range(m.width):
            p=x,y;b=m.block(p)
            if p not in roofs or p in tree_cells or p in m.occupied or not b&COLLISION:continue
            im=a.render(m.primary,m.art.bank,b&MASK).copy()
            pixels=list(im.getdata());changed=False
            for i,(r,g,bl,alpha) in enumerate(pixels):
                if alpha and r>g*1.25 and r>bl*1.3:
                    pixels[i]=(*((70,106,131) if r<160 else (105,155,166)),alpha);changed=True
            if changed:
                im.putdata(pixels);scene.stamp(x,y,im)
    # Fencing lies on the existing solid lane shoulders, with a frosted top.
    for y in range(0,4):
        for x in (*range(8,12),*range(20,24)):
            p=x,y
            if m.supports_fixture(p) and not any(p in t for t in m.tree_footprints):
                im=tile(a,'meadow').copy();d=a.draw(im)
                d.rectangle((2,0,5,15),fill=TIMBER,outline=INK)
                d.rectangle((0,4,15,7),fill=TIMBER,outline=INK)
                d.line((0,3,15,3),fill=WHITE)
                scene.stamp(x,y,im)
    for y in range(1,10):
        for x in (13,19):
            p=x,y
            if p not in m.occupied and not m.block(p)&COLLISION:
                im=tile(a,'meadow').copy();d=a.draw(im)
                d.line((1,2,6,2,8,4),fill=WHITE,width=2)
                d.point(((10,3),(3,7)),WHITE)
                scene.stamp(x,y,im)


def redraw(map_, art, number, image):
    """Change a puzzle graphic without changing its ID, attribute or C table."""
    bank=map_.art.bank
    index=number-512
    if not 0 <= index < bank.initial_size:return
    encoded=map_.art.picture(image,bank.attributes[index])-512
    old=(bank.cells[index],bank.attributes[index])
    if map_.art.cells.get(old)==number:del map_.art.cells[old]
    bank.cells[index]=bank.cells[encoded]
    map_.art.cells[(bank.cells[index],bank.attributes[index])]=number
    bank.dirty=True
    art.render.cache_clear()


def hearthome_shadow(maps, art):
    from .sinnoh_gyms import FANTINA

    # This bank's runtime G_WALL slot is the walkable unlit lamp pool.
    # Give static wall blocks their own graphic and keep the runtime slot.
    room = maps[FANTINA[0]]
    wall = 0x201
    ordinary = art.render(room.primary, room.art.bank, wall)
    static_wall = room.art.picture(ordinary, room.attribute(wall))
    for name in FANTINA:
        m = maps[name]
        for i, word in enumerate(m.blocks):
            if word & COLLISION and word & MASK == wall:
                m.put(divmod(i, m.width)[::-1], static_wall)
    shadow = art.image.new('RGBA', (16, 16), '#424059')
    d = art.draw(shadow)
    d.line((0, 15, 15, 15), fill='#2d2b40')
    d.line((15, 0, 15, 14), fill='#363349')
    d.line((1, 1, 9, 1), fill='#504f66')
    d.point((11, 9), fill='#363349')
    redraw(room, art, wall, shadow)


def gym_details(scene, name):
    m,a=scene.map,scene.art
    # Runtime-written cells keep their ABI IDs while receiving the same artwork
    # as the static floor. This also survives every rotation and cold Continue.
    for number,kind in ((0x200,'floor'),(0x211,'floor'),(0x201,'wall')):
        redraw(m,a,number,tile(a,kind))
    if name=='ETERNA_CITY_GYM':
        redraw(m,a,0x203,tile(a,'flowers'))
        redraw(m,a,0x202,tile(a,'deck'))
    elif 'SUNYSHORE' in name:
        redraw(m,a,0x203,tile(a,'void'))
        for number in (0x202,0x204):redraw(m,a,number,tile(a,'deck'))
        gear=tile(a,'panel').copy();d=a.draw(gear)
        d.ellipse((1,1,14,14),fill=AMBER,outline=INK,width=2)
        d.ellipse((5,5,10,10),fill=STEEL,outline=INK)
        for edge in ((6,0,9,2),(6,13,9,15),(0,6,2,9),(13,6,15,9)):
            d.rectangle(edge,fill=AMBER,outline=INK)
        redraw(m,a,0x206,gear)
    # Paint the immutable ordinary floor, leaving every dynamic puzzle cell and
    # switch index available for the runtime's unchanged refresh routines.
    for y in range(2,m.height-2):
        for x in range(2,m.width-2):
            p=x,y;b=m.block(p)
            if p in m.occupied or b&MASK not in (0x200,0x211) or b&COLLISION:continue
            im=tile(a,'panel' if 'SUNYSHORE' in name else 'stone').copy();d=a.draw(im)
            if name=='ETERNA_CITY_GYM':
                if x in (11,12) or y in (11,12):d.line((1,7,14,7),fill=AMBER,width=2)
                elif (x-12)**2+(y-12)**2 in range(35,65):im=tile(a,'flowers')
            elif name=='VEILSTONE_CITY_GYM':
                if x in (5,19) or y in (5,19):d.line((0,7,15,7),fill=RUSSET,width=2)
                if x in (6,18) and y in (6,18):d.rectangle((5,2,10,14),fill=CREAM,outline=INK)
            else:
                if (x-12)**2+(y-12)**2 in range(45,70):d.line((1,7,14,7),fill=AMBER,width=2)
            scene.stamp(x,y,im)


def p1_landmarks(maps, art):
    findings={}
    for finding,name,anchor in LANDMARKS:
        scene=Scene(maps[name],art)
        if name.startswith('DISTORTION_WORLD_'):floating_stage(scene)
        elif name.startswith('SPEAR_PILLAR'):summit(scene,name.endswith('DISTORTED'))
        elif name=='VALLEY_WINDWORKS_OUTSIDE':
            for p in ((6,11),(10,12),(14,12),(6,17),(10,17),(14,17),(6,22),(10,22),(20,21)):
                scene.fixture(p,turbine(art),'wind turbine',radius=4,solid_cells=((0,1),(1,1),(0,2),(1,2)),overlay=True)
        elif name in ('CANALAVE_CITY','ROUTE_206','SUNYSHORE_CITY'):bridges(scene)
        elif name=='ETERNA_CITY':scene.fixture((anchor[0]-1,anchor[1]-2),monument(art),'historic statue',radius=6)
        elif name=='JUBILIFE_CITY':
            for p in ((39,28),(18,51),(24,51)):
                scene.fixture((p[0]-1,p[1]-1),fountain(art),'fountain',radius=5)
        elif name=='SNOWPOINT_CITY':
            scene.fixture((12,0),snowpoint_temple(art),'sealed Snowpoint Temple',radius=0)
        elif name.endswith('_GYM') or 'GYM_ROOM' in name:gym_details(scene,name)
        elif name=='TWINLEAF_TOWN':twinleaf(scene,anchor)
        elif name in ('FLOAROMA_MEADOW','SENDOFF_SPRING','TROPHY_GARDEN'):garden(scene,name,anchor)
        elif name=='LAKE_VALOR_DRAINED':
            lakebed(scene)
            for p in ((16,12),(20,15),(24,18),(27,27),(14,33),(21,39),(33,35),(39,27),(42,39),(31,43),(10,22)):
                if maps[name].inside(p) and p not in maps[name].occupied and not maps[name].block(p)&COLLISION:
                    if scene.safe_solid((p,)):
                        scene.stamp(*p,tile(art,'crater'),solid=True)
        else:
            word={'FLOAROMA_TOWN':'BLOOM','HEARTHOME_CITY':'CONTEST','PASTORIA_CITY':'SAFARI',
                  'POKEMON_LEAGUE':'LEAGUE','SANDGEM_TOWN':'LAB','SNOWPOINT_CITY':'TEMPLE',
                  'SOLACEON_TOWN':'DAY CARE','VEILSTONE_CITY':'GALACTIC'}[name]
            facade(scene,anchor,word)
            if name=='FLOAROMA_TOWN':garden(scene,name,anchor)
        receipt=scene.receipt()
        if not receipt['cells']:raise ValueError(f'{finding}: empty landmark scene')
        findings[finding]=dict(category='landmark',anchor=anchor,**receipt)
    # The same deck vocabulary repairs all remaining Sinnoh picket bridges.
    extra={}
    for name,m in maps.items():
        if name in ('CANALAVE_CITY','ROUTE_206','SUNYSHORE_CITY','ROUTE_216'):continue
        if m.outside and any(0x70 <= m.attribute(b&MASK)&255 <= 0x7C for b in m.blocks):
            scene=Scene(m,art)
            if bridges(scene):extra[name]=scene.receipt()
    return findings,extra


terrain_convert = convert


def convert(maps, art):
    from .sinnoh_interiors_m5 import convert as interiors, furnish_secondary
    terrain=terrain_convert(maps,art)
    landmarks,bridges=p1_landmarks(maps,art)
    hearthome_shadow(maps, art)
    return dict(terrain=terrain, landmarks=landmarks, interiors=interiors(maps, art),
                bridges=bridges, secondary_interiors=furnish_secondary(maps, art))
