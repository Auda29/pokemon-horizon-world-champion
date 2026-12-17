"""Original GBA pixel fixtures and collision-checked M5 scene placement."""

from collections import deque
from functools import cache

from .sinnoh_polish_m5 import (
    AMBER, COLLISION, CREAM, CYAN, INK, MASK, PLUM, RUSSET, RUST, SILVER, STEEL, TIMBER,
)

GREEN = (103, 180, 118)
BLUE = (142, 183, 197)
WHITE = (222, 245, 249)


class Scene:
    def __init__(self, map_, art):
        self.map, self.art = map_, art
        self.before = tuple(map_.blocks)
        self.changed = set()
        self.solids = set()
        self.fixtures = []
        self.fixture_cells = set()
        self.actor_cells = set()

    def canvas(self, w, h, color=None):
        return self.art.image.new('RGBA', (16 * w, 16 * h), color)

    def safe_solid(self, points):
        m = self.map
        points = set(points)
        if any(not m.inside(p) or p in m.occupied for p in points):
            return False
        approaches = {(x+dx,y+dy) for x,y in m.occupied
                      for dx,dy in ((0,-1),(0,1),(-1,0),(1,0))}
        if any(p in approaches and not m.block(p) & COLLISION for p in points):
            return False
        # Never cover a special movement cell, a warp approach, or a partial tree.
        if any(not m.block(p) & COLLISION and m.attribute(m.block(p) & MASK) & 255 not in (0, 2, 3, 8, 0xB, 0x2B)
               for p in points):
            return False
        if any(0 < len(tree & points) < len(tree) for tree in m.tree_footprints):
            return False
        return self.connected(points)

    def connected(self, added=()):
        """No remaining floor component or usable event approach may be cut off."""
        m = self.map
        blocked = set(added)
        old_open = {divmod(i, m.width)[::-1] for i, word in enumerate(self.before) if not word & COLLISION}
        current_open = {p for p in old_open if not m.block(p) & COLLISION and p not in blocked}
        pending = set(old_open)
        while pending:
            start = next(iter(pending))
            old = {start}; q = [start]
            for x, y in q:
                for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                    if p in pending and p not in old:
                        old.add(p); q.append(p)
            pending.difference_update(old)
            remaining = old & current_open
            if not remaining:
                if len(old) == 1 and not (old & set(m.occupied)):
                    continue
                return False
            visited = {next(iter(remaining))}; q = list(visited)
            for x, y in q:
                for p in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
                    if p in remaining and p not in visited:
                        visited.add(p); q.append(p)
            if visited != remaining:
                return False
        for x, y in m.occupied:
            neighbors = {(x-1,y),(x+1,y),(x,y-1),(x,y+1)}
            if neighbors & old_open and not neighbors & current_open:
                return False
        return True

    def stamp(self, x, y, image, *, solid=False, overlay=False, skip_events=True):
        m = self.map
        parts = []
        for dy in range(image.height // 16):
            for dx in range(image.width // 16):
                point = x+dx, y+dy
                cell = image.crop((16*dx,16*dy,16*(dx+1),16*(dy+1)))
                if cell.getbbox() and m.inside(point) and (not skip_events or point not in m.occupied):
                    parts.append((point,cell))
        if solid and (len(parts) != image.width*image.height//256 or not self.safe_solid(p for p,_ in parts)):
            raise ValueError(f'{m.header}: unsafe fixture at {(x,y)}')
        for point, image in parts:
            if overlay:
                base = self.art.render(m.primary,m.art.bank,m.block(point)&MASK).copy()
                base.alpha_composite(image); image = base
            m.picture(point, image)
            if solid:
                if not m.block(point) & COLLISION:
                    m.new_solids.add(point)
                m.blocks[m.index(point)] |= 0x400
                self.solids.add(point)
            self.changed.add(point)
        return len(parts)

    def fixture(self, point, image, label, *, radius=4, solid_cells=None, overlay=False):
        x,y = point
        # Closest valid complete footprint, with source position preferred.
        candidates = sorted(((x+dx,y+dy) for dx in range(-radius,radius+1)
                             for dy in range(-radius,radius+1)),
                            key=lambda p:(abs(p[0]-x)+abs(p[1]-y),p[1],p[0]))
        for a,b in candidates:
            cells = {(a+dx,b+dy) for dx in range(image.width//16) for dy in range(image.height//16)}
            edge = {(x+dx,y+dy) for x,y in cells for dx,dy in ((0,-1),(0,1),(-1,0),(1,0))} - cells
            accessible = any(self.map.inside(p) and p not in self.map.occupied
                             and not self.map.block(p) & COLLISION for p in edge)
            overhang = cells - {(a+dx,b+dy) for dx,dy in solid_cells} if solid_cells is not None else set()
            clear_overhang = all(self.map.inside(p) and not self.map.block(p)&COLLISION for p in overhang)
            physical = cells if solid_cells is None else {(a+dx,b+dy) for dx,dy in solid_cells}
            complete = all(self.map.inside(p) and p not in self.map.occupied for p in cells)
            if solid_cells is not None:
                complete = complete and not any(tree & cells for tree in self.map.tree_footprints)
            if accessible and complete and clear_overhang and not cells & self.fixture_cells and self.safe_solid(physical):
                if solid_cells is None:
                    self.stamp(a,b,image,solid=True)
                else:
                    self.stamp(a,b,image,overlay=overlay)
                    # The complete physical footprint was validated together.
                    for p in physical:
                        if not self.map.block(p)&COLLISION:self.map.new_solids.add(p)
                        self.map.blocks[self.map.index(p)] |= 0x400
                        self.solids.add(p)
                self.fixture_cells.update(cells)
                self.fixtures.append(dict(kind=label,anchor=point,origin=(a,b),cells=sorted(cells)))
                return a,b
        raise ValueError(f'{self.map.header}: no reachable footprint for {label} at {point}')

    def receipt(self):
        if not self.connected(self.actor_cells):
            raise ValueError(f'{self.map.header}: scene disconnected a walkable component')
        return dict(map=self.map.header,cells=len(self.changed),solids=sorted(self.solids),fixtures=self.fixtures)


@cache
def tile(art, kind):
    im = art.image.new('RGBA',(16,16))
    d=art.draw(im)
    if kind in ('floor','stone','rug','meadow','void','panel','deck','rail'):
        color={'floor':CREAM,'stone':STEEL,'rug':PLUM,'meadow':GREEN,'void':INK,
               'panel':BLUE,'deck':TIMBER,'rail':TIMBER}[kind]
        d.rectangle((0,0,15,15),fill=color)
        if kind=='void':
            d.point(((3,4),(12,11)),PLUM)
        elif kind=='meadow':
            d.line((2,11,3,9,4,11),fill=BLUE); d.point((11,3),CREAM)
        elif kind in ('deck','rail'):
            for y in (0,4,8,12):
                d.line((0,y,15,y),fill=RUST); d.line((0,y+1,15,y+1),fill=AMBER)
            if kind=='rail':
                d.rectangle((0,1,15,3),fill=INK);d.line((0,1,15,1),fill=SILVER)
                d.rectangle((2,0,3,7),fill=STEEL);d.rectangle((12,0,13,7),fill=STEEL)
        else:
            d.line((0,15,15,15),fill=BLUE if kind=='floor' else INK)
            d.line((15,0,15,15),fill=BLUE if kind=='floor' else INK)
            d.line((1,1,5,1),fill=WHITE if kind!='rug' else AMBER)
    elif kind in ('dirt','mud'):
        d.rectangle((0,0,15,15),fill=(160,123,83) if kind=='mud' else (195,167,119))
        d.point(((3,4),(12,10),(7,13)),(116,84,66))
        d.line((1,9,4,9),fill=(210,180,130))
        if kind=='mud':
            d.line((9,0,8,4,11,6),fill=(116,84,66))
            d.line((8,4,5,5),fill=(116,84,66))
    elif kind=='flowers':
        im=tile(art,'meadow').copy();d=art.draw(im)
        for x,y,col in ((3,4,RUSSET),(11,10,PLUM),(4,13,CREAM),(12,2,RUSSET)):
            d.line((x,y,x,y+2),fill=INK)
            d.rectangle((x-1,y-1,x+1,y+1),fill=col);d.point((x,y),CREAM)
    elif kind=='wall':
        d.rectangle((0,0,15,15),fill=STEEL)
        d.line((0,0,15,0),fill=WHITE);d.line((0,4,15,4),fill=INK)
        d.rectangle((1,6,14,13),fill=BLUE);d.line((0,15,15,15),fill=INK)
    elif kind=='crater':
        im=tile(art,'stone').copy();d=art.draw(im)
        d.ellipse((1,4,14,12),fill=INK,outline=AMBER)
        d.arc((3,5,12,10),0,180,fill=RUST);d.line((1,3,0,1),fill=INK)
    return im


@cache
def fixture(art, kind, width=2):
    """Small original furniture, with a top face and a readable front face."""
    h=2 if kind in ('shelf','machine','console','bed','plant','bicycle','statue','column','scope','screen','exhibit','sink') else 1
    im=art.image.new('RGBA',(16*width,16*h),INK);d=art.draw(im)
    w=im.width; b=im.height
    d.rectangle((1,1,w-2,b-2),fill=STEEL if kind not in ('shelf','desk','bed') else TIMBER)
    d.line((1,1,w-2,1),fill=WHITE)
    if kind=='shelf':
        for y in (5,17):
            d.rectangle((2,y,w-3,y+8),fill=RUST)
            for x in range(3,w-3,4):
                color=(AMBER,BLUE,RUSSET,CREAM)[(x//4)%4]
                d.rectangle((x,y+1,x+2,y+7),fill=color);d.point((x+1,y+2),WHITE)
            d.line((1,y+9,w-2,y+9),fill=AMBER)
    elif kind in ('machine','console','screen'):
        d.rectangle((3,3,w-4,17),fill=INK,outline=SILVER)
        d.rectangle((5,5,w-6,14),fill=PLUM)
        d.line((6,12,10,8,14,11,18,6,w-7,8),fill=CYAN)
        d.rectangle((3,20,w-4,25),fill=BLUE,outline=INK)
        for x in range(5,w-4,5):d.point((x,22),CREAM)
        for x in range(4,w-2,4):d.line((x,28,x+1,28),fill=INK)
    elif kind=='desk':
        d.rectangle((1,2,w-2,10),fill=AMBER,outline=CREAM)
        d.rectangle((3,4,10,8),fill=WHITE); d.line((4,5,9,5),fill=STEEL)
        d.rectangle((w-10,3,w-5,8),fill=INK);d.rectangle((w-9,4,w-6,6),fill=CYAN)
        d.line((1,12,w-2,12),fill=RUST)
    elif kind in ('turnstile','barrier'):
        d.rectangle((0,0,w-1,b-1),fill=BLUE)
        d.rectangle((1,2,6,14),fill=STEEL,outline=INK)
        d.rectangle((w-7,2,w-2,14),fill=STEEL,outline=INK)
        d.line((5,4,w-6,4),fill=SILVER,width=2)
        d.line((5,10,w-6,10),fill=INK,width=2)
        if kind=='turnstile':
            d.rectangle((2,3,5,6),fill=INK)
            d.point((3,4),CYAN)
            d.line((w//2,5,w//2+6,10,w//2,5,w//2-6,11),fill=CREAM,width=2)
    elif kind=='bed':
        d.rectangle((2,2,w-3,7),fill=CREAM,outline=AMBER)
        d.rectangle((2,9,w-3,b-4),fill=PLUM,outline=BLUE)
        d.line((3,14,w-4,14),fill=CREAM)
    elif kind=='plant':
        d.rectangle((0,0,w-1,b-1),fill=CREAM)
        d.ellipse((2,1,w-3,21),fill=GREEN,outline=INK)
        d.line((w//2,20,w//2,5,w-5,3),fill=CREAM)
        d.polygon(((4,20),(w-5,20),(w-7,29),(6,29)),fill=RUSSET,outline=INK)
        d.line((5,22,w-6,22),fill=AMBER)
    elif kind=='bicycle':
        d.rectangle((0,0,w-1,b-1),fill=CREAM)
        d.line((1,28,w-2,28),fill=STEEL,width=2)
        for x in (7,w-8):d.ellipse((x-6,16,x+6,28),fill=BLUE,outline=INK)
        d.line((7,22,12,13,18,22,7,22,22,13,w-8,22),fill=RUSSET,width=2)
        d.line((19,10,24,10,22,13),fill=INK,width=2)
    elif kind=='statue':
        d.rectangle((0,0,w-1,b-1),fill=STEEL)
        d.rectangle((3,24,w-4,30),fill=CREAM,outline=INK)
        d.rectangle((w//2-3,15,w//2+2,24),fill=SILVER,outline=INK)
        d.ellipse((2,1,w-3,18),fill=CREAM,outline=INK)
        d.pieslice((2,1,w-3,18),180,360,fill=RUSSET,outline=INK)
        d.line((3,9,w-4,9),fill=INK,width=2)
        d.ellipse((w//2-3,6,w//2+2,12),fill=WHITE,outline=INK)
    elif kind=='exhibit':
        d.rectangle((2,2,w-3,22),fill=BLUE,outline=WHITE)
        d.ellipse((5,5,w-6,19),fill=AMBER,outline=INK)
        d.arc((8,7,w-9,17),30,320,fill=TIMBER,width=2)
        d.point((w//2,11),CREAM)
        d.rectangle((2,24,w-3,29),fill=TIMBER,outline=INK)
        d.rectangle((w//2-5,25,w//2+4,27),fill=CREAM)
    elif kind=='sink':
        d.rectangle((2,3,w-3,20),fill=SILVER,outline=WHITE)
        d.ellipse((5,7,w-6,17),fill=INK)
        d.ellipse((7,9,w-8,16),fill=BLUE)
        d.line((w//2,9,w//2,2,w//2+4,2),fill=STEEL,width=2)
        d.line((2,23,w-3,23),fill=INK)
        d.rectangle((4,25,w-5,29),fill=BLUE,outline=INK)
    elif kind=='column':
        d.rectangle((0,0,w-1,b-1),fill=STEEL)
        d.rectangle((2,0,w-3,4),fill=CREAM,outline=INK)
        d.rectangle((5,5,w-6,b-7),fill=SILVER,outline=INK)
        for x in range(8,w-5,5):d.line((x,6,x,b-8),fill=STEEL)
        d.rectangle((2,b-6,w-3,b-2),fill=CREAM,outline=INK)
    elif kind=='scope':
        d.rectangle((0,0,w-1,b-1),fill=CREAM)
        d.line((w//2,11,w//2,24,5,30,w//2,24,w-5,30),fill=INK,width=2)
        d.polygon(((3,8),(w-5,2),(w-2,8),(6,14)),fill=STEEL,outline=INK)
        d.line((w-5,3,w-3,7),fill=CYAN,width=2)
    return im


def label(art, word, width=3):
    im=art.image.new('RGBA',(16*width,16),INK);d=art.draw(im)
    d.rectangle((1,1,im.width-2,13),fill=CREAM,outline=STEEL)
    # Compact bitmap font, the same native-resolution convention as the Johto art.
    from .johto_landmarks_m5 import plaque
    plaque(d,3,3,word,color=INK)
    return im
