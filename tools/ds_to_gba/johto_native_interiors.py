"""M4-only native interior assemblies; the M4.2c geometry owns all movement.

Every visible cell is imported from a declared Emerald/FRLG layout. Native
corners, layers and flips survive compilation. Room-specific donor rectangles
are recorded alongside the existing semantic roles for independent inspection.
"""
from dataclasses import replace
from functools import cache
from hashlib import sha256
from struct import pack
from pathlib import Path
try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None

from .johto import BEHAVIORS
from .johto_art import write_bank
from .johto_m4_rooms import (room_theme, room_roles, MB_ICE, CIANWOOD_FALL,
                             CIANWOOD_SWITCH, LEADERS)
from .johto_native_slice import Slice, ANIMATED, harmonize
from .native_assembly import (DonorCell, NativeLayout, NativeBank, compile_assembly,
                              replace_metatile_id, GENERAL_ANIMATION_RANGES, AnimationRange)

from .tilesets import Metatile, TileRef, BLANK_TILE

CAVE = 'GRANITE_CAVE_1F'
ICE = 'SEAFOAM_ISLANDS_B1F'
OFFICE = 'SILPH_CO_1F'
LEAGUE = 'POKEMON_LEAGUE_LANCES_ROOM'
TOWER = 'POKEMON_TOWER_1F'
WOOD = 'PETALBURG_CITY_GYM'

# Main material, walkable floor, north wall crown, north face, side courses.
MATERIALS = {
    'SkyGym': ('FORTREE_CITY_GYM', 0x201, 0x208, 0x210, 0x218, 0x21A),
    'BugGym': ('CELADON_CITY_GYM', 0x281, 0x283, 0x28B, 0x2A0, 0x2A0),
    'FloralGym': ('CELADON_CITY_GYM', 0x281, 0x283, 0x28B, 0x2A0, 0x2A0),
    'GhostGym': ('SAFFRON_CITY_GYM', 0x281, 0x283, 0x28B, 0x280, 0x280),
    'SteelGym': ('PEWTER_CITY_GYM', 0x281, 0x283, 0x28B, 0x280, 0x280),
    'IceGym': (ICE, 0x281, 0x299, 0x2A9, 0x2D0, 0x2D2),
    'IcePath': (ICE, 0x281, 0x299, 0x2A9, 0x2D0, 0x2D2),
    'WaterGym': (CAVE, 0x211, 0x2D1, 0x2E1, 0x307, 0x317),
    'LavaGym': (CAVE, 0x211, 0x208, 0x210, 0x220, 0x222),
    'Burned': (CAVE, 0x211, 0x2D1, 0x2E1, 0x307, 0x317),
    'Well': (CAVE, 0x211, 0x208, 0x210, 0x220, 0x222),
    'Victory': (CAVE, 0x211, 0x208, 0x210, 0x220, 0x222),
    'Shrine': (TOWER, 0x282, 0x298, 0x2A0, 0x285, 0x285),
    'Rocket': (OFFICE, 0x281, 0x330, 0x338, 0x336, 0x33C),
    'RadioLobby': (OFFICE, 0x334, 0x330, 0x338, 0x336, 0x33C),
    'RadioStudio': (OFFICE, 0x334, 0x330, 0x338, 0x336, 0x33C),
    'RadioOffice': (OFFICE, 0x334, 0x330, 0x338, 0x336, 0x33C),
    'Observation': (OFFICE, 0x334, 0x2E8, 0x2F0, 0x336, 0x33C),
    'Lighthouse': (TOWER, 0x282, 0x298, 0x2A0, 0x285, 0x285),
    'LanternRoom': (OFFICE, 0x334, 0x2E8, 0x2F0, 0x336, 0x33C),
    'Checkpoint': (OFFICE, 0x334, 0x330, 0x338, 0x336, 0x33C),
    'Florist': ('ROUTE104_PRETTY_PETAL_FLOWER_SHOP', 0x201, 0x213, 0x21B, 0x220, 0x222),
    'Will': ('SAFFRON_CITY_GYM', 0x281, 0x283, 0x28B, 0x280, 0x280),
    'Koga': ('FUCHSIA_CITY_GYM', 0x281, 0x283, 0x28B, 0x280, 0x280),
    'Bruno': ('PEWTER_CITY_GYM', 0x281, 0x283, 0x28B, 0x280, 0x280),
    'Karen': ('POKEMON_LEAGUE_AGATHAS_ROOM', 0x2E7, 0x283, 0x284, 0x2F9, 0x2FA),
    'Lance': (LEAGUE, 0x310, 0x283, 0x284, 0x2F9, 0x2FA),
    'Record': ('POKEMON_LEAGUE_HALL_OF_FAME', 0x2B0, 0x282, 0x28A, 0x2AB, 0x2AC),
}


class Interior(Slice):
    def __init__(self, tree, m):
        super().__init__(tree, m)
        self.kind = room_theme(m['name'])
        self.material, self.floor, self.cap, self.face, self.left, self.right = MATERIALS[self.kind]
        self.geometry = tuple(m['blocks'])
        self.dry = {}
        self.object_assemblies = []
        self.portal_palette = None
        self.floor_features = set()
        self.thresholds = {(w['x'], w['y']) for w in m['warps']}

    def donor(self, name, number, secondary=True):
        if name == 'RUSTBORO_CITY':
            return super().donor(name, number, secondary)
        return self.cell(name, number)

    @cache
    def cell(self, name, number):
        # Static interiors use their own palette pool. Only General's live DMA
        # cells are primary, keeping all FRLG source offsets out of Emerald VRAM.
        return DonorCell(self.layout(name), number, True)

    @cache
    def glass(self, horizontal=False, vertical=False):
        # The uninterrupted native Silph glass pane (343) excludes the chair
        # cells beside it. Mirror the entire two-layer pane into a closed bay.
        request = self.cell(OFFICE, 0x343)
        layout = request.layout
        cell = layout.metatile(0x343)
        order = [((i//4)*4 + ((i%4//2) ^ vertical)*2 + ((i%2) ^ horizontal)) for i in range(8)]
        refs = tuple(replace(cell.tiles[i],hflip=cell.tiles[i].hflip ^ horizontal,
                             vflip=cell.tiles[i].vflip ^ vertical) for i in order)
        cells = list(layout.secondary.metatiles)
        cells[0x343-640] = replace(cell,tiles=refs)
        return replace(request,layout=replace(layout,secondary=replace(layout.secondary,metatiles=tuple(cells))))

    def champion_portal(self):
        # Emerald overlays closed doors as native door-animation graphics.
        # Keep the complete first 16x32 frame, including both door leaves.
        path = Path('graphics/door_anims/gym.png')
        door = Image.open(self.tree/path)
        raw = door.crop((0,0,16,32))
        palette = door.getpalette()
        def violet(c):
            r,g,b=c
            return ((r+b)//2,g*3//4,b) if b>r+16 and b>g+8 else c
        colors=tuple(violet(tuple(palette[i:i+3])) for i in range(0,48,3))
        self.portal_palette=colors
        tiles=[BLANK_TILE];cells=[];palettes={0:colors}
        wall=self.layout(LEAGUE)
        for y in range(2):
            refs=[]
            for ref in wall.metatile(0x284).tiles[:4]:
                _,bits,wall_colors=wall.tile(ref)
                pid=next((i for i,pal in palettes.items() if pal==wall_colors),len(palettes))
                palettes[pid]=wall_colors;tiles.append(bits)
                refs.append(replace(ref,tile=len(tiles)-1,palette=pid))
            for dx,dy in ((0,0),(8,0),(0,8),(8,8)):
                tiles.append(raw.crop((dx,y*16+dy,dx+8,y*16+dy+8)).tobytes())
                refs.append(TileRef(len(tiles)-1,0))
            cells.append(Metatile(tuple(refs),layer_type=1))
        bank=NativeBank(path,tuple(tiles),palettes,tuple(cells))
        layout=NativeLayout(1,2,(0,1),bank,bank,False)
        for y in range(2):
            self.foreground((6,1+y), DonorCell(layout,y,True,preserve_palette_indices=True),
                            threshold=True)
        self.object_assemblies.append(dict(source=str(path),frame=[0,0,16,32],destination=[6,1],role='complete_closed_double_door'))

    def put(self, p, n, name=None):
        self.art[p] = self.cell(name or self.material, n)

    def solid(self, x, y):
        return 0 <= x < self.m['width'] and 0 <= y < self.m['height'] and bool(self.m['blocks'][y*self.m['width']+x] & 0xC00)

    def require_foreground(self, p, *, threshold=False):
        if not self.solid(*p) and not (threshold and p in self.thresholds):
            raise ValueError(f'{self.m["name"]}: interior foreground covers walkable {p}')

    def foreground(self, p, request, *, threshold=False):
        self.require_foreground(p, threshold=threshold)
        if not self.solid(*p):
            self.floor_features.add(p)
        self.art[p] = request

    def floor_feature(self, p, request):
        self.floor_features.add(p)
        self.art[p] = request

    def native_stamp(self, name, box, dest, role='interior_assembly', *,
                     columns=None, floor=False, thresholds=False):
        # Slice writes exact source/destination previews. Retain the semantic
        # role array: ice and switch scripts depend on those roles, not artwork.
        x, y = dest
        width = box[2] if columns is None else len(columns)
        for yy in range(y, y + box[3]):
            for xx in range(x, x + width):
                p = xx, yy
                if not floor:
                    self.require_foreground(p, threshold=thresholds)
                if not self.solid(*p):
                    self.floor_features.add(p)
        roles = self.roles.copy()
        super().stamp(name, box, dest, role, columns=columns)
        self.roles.update(roles)

    def base(self):
        m, kind = self.m, self.kind
        roles = list(room_roles(m,kind))
        for i, (role, detail) in enumerate(roles):
            x, y = p = i % m['width'], i // m['width']
            self.roles[p] = role
            if not self.solid(x,y):
                self.put(p,self.floor)
                if role == 'ice':
                    self.put(p,0x20E,'SOOTOPOLIS_CITY_GYM_1F')
                elif role in ('stairs','steps','landing','ladder'):
                    if kind in ('IceGym','IcePath'):
                        self.put(p,0x207 if role=='stairs' else 0x201,'SOOTOPOLIS_CITY_GYM_1F')
                    elif kind in ('Victory','Well'):
                        self.put(p,0x233,CAVE)
                elif role == 'bridge' and kind in ('SkyGym','BugGym'):
                    self.put(p,0x201,WOOD)
                if kind == 'SkyGym': self.put(p,0x201,WOOD)
                if kind == 'WaterGym' and y >= 12:
                    self.put(p,0x201,WOOD)
                if kind == 'FloralGym':
                    self.put(p,0x281+(x+y)%2)
                if kind in ('Will','Koga','Bruno','Karen','Lance') and 5 <= x <= 7:
                    self.put(p,0x2E7 if kind != 'Lance' else 0x2FF,LEAGUE)
                if kind == 'Shrine': self.put(p,0x201,WOOD)
                if kind == 'Shrine' and 5<=x<=7:
                    self.put(p,0x2FF,LEAGUE)
                continue
            # Select native corners by the existing collision contour. Two
            # courses above a floor retain the original wall cap and its face.
            below = not self.solid(x,y+1) and y+1<m['height']
            ahead = not self.solid(x,y+2) and y+2<m['height']
            west = x>0 and not self.solid(x-1,y)
            east = x+1<m['width'] and not self.solid(x+1,y)
            if below:
                self.put(p,self.face)
            elif ahead:
                self.put(p,self.cap)
            elif west or east or kind in ('RadioLobby','RadioStudio','RadioOffice') and y>0 and not self.solid(x,y-1):
                self.put(p,self.right if west else self.left)
            elif kind in ('IceGym','IcePath'):
                self.put(p,8,LEAGUE) if kind=='IceGym' else self.put(p,0x291,ICE)
            elif kind in ('Burned','WaterGym','Well','Victory'):
                self.put(p,0x208,CAVE)
            elif kind == 'LavaGym':
                self.art[p]=replace(self.cell('LAVARIDGE_TOWN',0x21C), animated_tiles={i:i for i in range(672,676)},preserve_palette_indices=True)
            else:
                self.put(p,8,LEAGUE)
            if kind in ('IceGym','IcePath') and role == 'boulder':
                self.put(p,0x2A5,ICE)
            if kind in ('Burned','Victory','Well') and role in ('rubble','hole'):
                self.put(p,0x359 if (x+y)%2 else 0x35B,CAVE)
            if kind in ('FloralGym','BugGym') and role in ('flowers','web'):
                self.put(p,0x295 if y%2 else 0x28D,'CELADON_CITY_GYM')
        # General water keeps its original palette indices and animation slots.
        for i,b in enumerate(m['blocks']):
            if b&1023 in (3,4):
                p=i%m['width'],i//m['width']
                self.art[p]=replace(self.donor('RUSTBORO_CITY',0x170,False),preserve_palette_indices=True)

    def features(self):
        m,kind=self.m,self.kind
        if kind in ('Lance','Will','Koga','Bruno','Karen'):
            # Full three-piece wall/door, contiguous native columns and statues.
            self.native_stamp(LEAGUE,(0,3,13,3),(0,0),thresholds=True)
            for x,sx in ((0,2),(12,10)):
                self.native_stamp(LEAGUE,(sx,5,1,8),(x,3))
            if kind=='Lance':
                self.native_stamp(LEAGUE,(4,7,5,6),(4,5),floor=True)
                self.champion_portal()
            if kind=='Bruno':
                for y in (7,13):
                    for x in (0,12):
                        self.foreground((x,y),self.cell(CAVE,0x359))
        elif kind=='Record':
            self.native_stamp('POKEMON_LEAGUE_HALL_OF_FAME',(0,0,11,3),(1,0))
            self.native_stamp('POKEMON_LEAGUE_HALL_OF_FAME',(4,3,3,2),(5,1))
            for x in (0,12):
                self.native_stamp('POKEMON_LEAGUE_HALL_OF_FAME',(2,3,1,9),(x,4))
        elif kind=='Shrine':
            # Altar behind the Elder, guardian dragons and timber side borders.
            self.native_stamp(LEAGUE,(5,3,3,3),(5,5),'shrine')
            for x,sx in ((3,2),(9,10)):
                self.native_stamp(LEAGUE,(sx,5,1,3),(x,6))
            for y in (11,14):
                for x in (2,10): self.native_stamp('DEWFORD_TOWN_GYM',(4,23,1,2),(x,y))
        elif kind=='FloralGym':
            # Preserve the DS mint and pink maze outline, with native floral beds.
            self.native_stamp('CELADON_CITY_GYM',(4,0,5,3),(11,0))
            for x in (10,16):
                self.native_stamp('CELADON_CITY_GYM',(5,5,1,3),(x,3))
            for x,n in ((12,0x210),(14,0x211)):
                self.foreground((x,7),self.cell(WOOD,n))
        elif kind in ('IceGym','IcePath'):
            # Complete icicles and two-piece luminous rock columns at solid bays.
            for p,role in list(self.roles.items()):
                if role in ('boulder','ice_bank') and self.solid(*p):
                    self.put(p,0x2A5 if role=='boulder' else 0x2A3,ICE)
        elif kind=='WaterGym':
            for y in (6,8):
                for x in range(3,25):
                    if x!=13 and self.solid(x,y):self.put((x,y),0x2D1,CAVE)
                    if x!=13 and self.solid(x,y+1):self.put((x,y+1),0x2E1,CAVE)
            for x in (10,16):self.native_stamp('DEWFORD_TOWN_GYM',(4,23,1,2),(x,13))
            for p,d in CIANWOOD_FALL.items():
                self.floor_feature(p,replace(self.donor('RUSTBORO_CITY',0xB3 if d==0 else 0xC1 if d==4 else 0xBB,False),preserve_palette_indices=True))
                self.dry[p]=self.cell(CAVE,0x2E1 if d==0 else 0x211)
            self.floor_feature(CIANWOOD_SWITCH,self.cell('MOSSDEEP_CITY_GYM',0x220))
            self.dry[CIANWOOD_SWITCH]=self.cell('MOSSDEEP_CITY_GYM',0x221)
        elif kind=='LavaGym':
            # Native volcanic floor remains below intact directional platform rims.
            for p,r in self.roles.items():
                if r=='bridge' and p[1]%6==0:
                    self.floor_feature(p,self.cell('MOSSDEEP_CITY_GYM',0x250))
            for x in (9,15):
                self.foreground((x,2),self.cell('LAVARIDGE_TOWN_GYM_1F',0x20E))
        elif kind in ('Observation','LanternRoom'):
            # Wrap the room in the genuine two-course panoramic glass assembly.
            top=0 if kind=='Observation' else 1
            for x in range(2,15):
                self.glass_bay(x,top)
            if kind=='Observation':
                for dy,row in enumerate(((0x305,0x306,0x307),(0x30D,0x30E,0x30F))):
                    for dx,n in enumerate(row): self.foreground((7+dx,1+dy),self.cell(OFFICE,n))
                for x in (4,12):self.foreground((x,3),self.cell(OFFICE,0x307))
            else:
                # Native blue glass corners and narrow entrance gap surround Amphy.
                for x in range(7,10):
                    self.glass_bay(x,6)
                for y in range(8,11):
                    self.foreground((5,y),self.glass(False,bool(y%2)))
                    self.foreground((10,y),self.glass(True,bool(y%2)))
        elif kind=='Rocket':
            if m['name']=='RocketHQ_B2F':
                for monitors, turbine in ((22,25),(37,34)):
                    # Whole bolted turbine + three intact monitor/channel banks.
                    self.native_stamp('POWER_PLANT',(7,9,3,4),(turbine,11))
                    for y in (12,14,16):
                        self.native_stamp('POWER_PLANT',(26,3,3,2),(monitors,y-1))
                for y in (12,14,16):
                    self.floor_feature((18,y),self.cell(OFFICE,0x2E5))
                    self.floor_feature((19,y),self.cell(OFFICE,0x281))
            else:
                focus=LEADERS.get(m['name'],(10,8));x,y=focus
                destination = (x-3,1) if m['name']=='RocketHQ_B3F' else (max(1,x-3),max(1,y-3))
                self.native_stamp('POWER_PLANT',(27,14,3,2),destination)
        elif kind in ('RadioLobby','RadioStudio','RadioOffice','Lighthouse'):
            # Distinct office floors and native wall/window/console ensembles.
            f=int(m['name'].rsplit('_',1)[1][0])
            if kind=='Lighthouse':
                for x in range(3,min(m['width']-3,17),3):
                    if self.solid(x,3) and self.solid(x,4):
                        self.glass_bay(x,3,mirror=False)
            else:
                for p in self.art:
                    x,y=p
                    if self.solid(x,y) and not self.solid(x,y+1) and y+1<m['height'] and x%5==2:
                        self.put(p,0x305 if f%2 else 0x307,OFFICE)
                    elif not self.solid(x,y) and f%2==0:
                        self.floor_feature(p,self.cell(OFFICE,0x281))
        elif kind=='Florist':
            # Retain both outside wall corners while omitting repeated stock
            # display bays. Native pots sit on existing solid counters, leaving
            # the canonical florist (3,5) and approach (3,6) unobstructed.
            self.native_stamp('ROUTE104_PRETTY_PETAL_FLOWER_SHOP',(0,0,15,3),(0,0),
                              columns=(*range(11),14))
            self.native_stamp('ROUTE104_PRETTY_PETAL_FLOWER_SHOP',(6,6,3,2),(6,5))
            for x in (0,11):self.native_stamp('ROUTE104_PRETTY_PETAL_FLOWER_SHOP',(12,6,1,2),(x,4))

    def glass_bay(self, x, y, *, mirror=None):
        if mirror is None:
            mirror = bool(x % 2)
        self.foreground((x,y),self.glass(mirror))
        self.foreground((x,y+1),self.glass(mirror,True))

    def build(self):
        self.base()
        floor = {p: request for p, request in self.art.items() if not self.solid(*p)}
        self.features()
        for p, request in floor.items():
            if p not in self.floor_features and self.art[p] != request:
                self.require_foreground(p)
        # Native void cells never replace a standing square or a visible rim.
        for p,r in list(self.art.items()):
            if not self.solid(*p) or self.roles[p] in ('boundary','wall_face'):
                if not any(any(r.layout.tile(ref)[1]) for ref in r.layout.metatile(r.metatile_id).tiles):
                    self.put(p,self.floor if not self.solid(*p) else self.face)
        # Material tints alter only native colors; never redraw texture pixels.
        if self.kind=='Burned':
            def soot(c):
                light=round(sum(c)*.16)
                return (light,light,min(255,light+4))
            self.tint(soot)
        elif self.kind=='Shrine':
            def timber(c):
                r,g,b=c
                if b>r*1.15 and b>g: return (max(88,b),max(24,r//2),max(32,g//2))
                if g>r+12 and g>b+8: return (min(176,g),max(56,r),max(32,b//2))
                return c
            self.tint(timber)
        elif self.kind in ('LanternRoom','Observation'):
            def glazed(c):
                r,g,b=c
                if g>r+12 and b>r+8: return (max(72,r),max(88,g-32),min(224,b+16))
                return c
            self.tint(glazed)
        elif self.kind=='FloralGym':
            def mint(c):
                r,g,b=c
                if r>g+10 and g>b+10: return (min(216,b+112),min(224,g+48),min(216,g+32))
                return c
            self.tint(mint)
            def rose(c):
                r,g,b=c
                if g>r+12 and g>b+8:
                    light=round(.299*r+.587*g+.114*b)
                    return (min(240,light+44),min(224,light+8),min(232,light+32))
                return c
            self.tint(rose,lambda p,r: not self.solid(*p) and r.metatile_id in (0x281,0x282))
        elif self.kind=='LavaGym':
            def basalt(c):
                r,g,b=c;light=round((r+g+b)/4)
                return (light,min(255,light+3),min(255,light+12))
            self.tint(basalt,lambda p,r: r.layout.secondary.source==self.layout(CAVE).secondary.source)
        elif self.kind=='Lance':
            def royal(c):
                r,g,b=c
                if g>r*1.15 and b>r*1.15 or b>r*1.15 and b>g:
                    light=max(g,b)
                    return (max(64,light*3//4),max(16,r//3),max(20,r//4))
                if r>g+12 and g>b+12:return (min(248,r+16),min(224,g+32),max(24,b//2))
                return c
            league_source=self.layout(LEAGUE).secondary.source
            self.tint(royal,lambda p,r:r.layout.secondary.source==league_source)
            def gilt(c):
                light=round(sum(c)/3)
                return (min(248,light+64),min(224,light+24),max(24,light//3))
            # Gold only on the complete central emblem and column courses;
            # the Champion's genuine Elite Four double doors remain purple.
            self.tint(gilt,lambda p,r:r.layout.secondary.source==league_source and (
                0x320<=r.metatile_id<=0x32D or p[0] in (0,12) and 3<=p[1]<=10))
        requests=[]
        for i,b in enumerate(self.m['blocks']):
            p=i%self.m['width'],i//self.m['width']
            behavior=MB_ICE if self.roles[p]=='ice' else BEHAVIORS[b&1023]
            requests.append(replace(self.art[p],behavior=behavior))
        dry_points=list(self.dry)
        for x,y in dry_points:
            b=self.m['blocks'][y*self.m['width']+x]
            requests.append(replace(self.dry[x,y],behavior=BEHAVIORS[b&1023]))
        # Deduplicate before harmonization, retaining palette fidelity wherever
        # the room fits seven secondary palettes without quantization.
        unique=[];indices=[];seen={}
        for r in requests:
            key=(id(r.layout),r.metatile_id,r.secondary,r.behavior,tuple(r.animated_tiles.items()))
            if key not in seen:seen[key]=len(unique);unique.append(r)
            indices.append(seen[key])
        unique=harmonize(unique,pinned_palettes=(self.portal_palette,) if self.portal_palette else ())
        ranges=GENERAL_ANIMATION_RANGES
        if self.kind=='LavaGym':
            ranges += (AnimationRange('Lavaridge lava',672,4), AnimationRange('Lavaridge steam',800,8))
        compiled=compile_assembly(unique,animation_ranges=ranges)
        ids=[compiled.cell_ids[i] for i in indices]
        count=len(self.m['blocks'])
        self.m['visual_blocks']=[replace_metatile_id(b,c) for b,c in zip(self.m['blocks'],ids)]
        self.m['visual_border']=0x3400|ids[0]
        self.m['art_roles']=[self.roles[i%self.m['width'],i//self.m['width']] for i in range(count)]
        self.m['visual_style']=self.kind
        self.m['visual_tilesets']=['M4Native'+self.m['name']]*2
        self.m['native_assembly']=dict(donors=sorted(self.layouts),assemblies=self.assemblies,
            animation_callback='InitTilesetAnim_General',reserved_animation_slots=sorted(ANIMATED),interior=True,object_assemblies=self.object_assemblies,
            geometry_before_sha256=sha256(pack('<'+'H'*len(self.geometry),*(b&0xFC00 for b in self.geometry))).hexdigest(),
            geometry_after_sha256=sha256(pack('<'+'H'*len(self.geometry),*(b&0xFC00 for b in self.m['visual_blocks']))).hexdigest())
        if dry_points:
            self.m['stopped_waterfall']={p:(c,int(self.solid(*p))) for p,c in zip(dry_points,ids[count:])}
        assert tuple(self.m['blocks'])==self.geometry
        return compiled

    def tint(self, transform, predicate=None):
        layouts={}
        for p,r in self.art.items():
            if r.animated_tiles or predicate is not None and not predicate(p,r):continue
            if id(r.layout) not in layouts:
                def bank(b):return replace(b,palettes={p:tuple(transform(c) if i else c for i,c in enumerate(cs)) for p,cs in b.palettes.items()})
                layouts[id(r.layout)]=replace(r.layout,primary=bank(r.layout.primary),secondary=bank(r.layout.secondary))
            self.art[p]=replace(r,layout=layouts[id(r.layout)])


def render_native_interior(tree,m,budgets):
    compiler=Interior(tree,m)
    try:compiled=compiler.build()
    except ValueError as error:raise ValueError(f'{m["name"]}: {error}') from error
    for role,encoded in (('primary',compiled.primary),('secondary',compiled.secondary)):
        name,budget=write_bank(tree,role,m['visual_tilesets'][0],encoded,
                              'InitTilesetAnim_General' if role=='primary' else
                              'InitTilesetAnim_Lavaridge' if compiler.kind=='LavaGym' else 'NULL')
        budgets[name]=budget
    return sorted({v&1023 for b,v in zip(m['blocks'],m['visual_blocks']) if not b&0xC00})
