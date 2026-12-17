"""M4-only native Johto outdoor rollout, retaining the authored geometry verbatim.

All selections are rectangles in the shipped Emerald/FireRed layouts. A regional
pair is compiled once for all its maps, with the General animation prefix shared
across connections. No raster drawing is used by this renderer.
"""
from collections import Counter, defaultdict
import colorsys
from dataclasses import replace

from .johto import BEHAVIORS
from .johto_art import write_bank
from .johto_exterior import neighbors, trace_streets
from .johto_m4_exterior import classify, MOUNTAIN, fit
from .johto_native_slice import (
    Slice, SLICE_MAPS, ANIMATED, background, compile_unique, normalize_primary,
    shared_prefix, water_metatile,
)
from .native_assembly import replace_metatile_id, NativeBank, NativeLayout, DonorCell, AnimationRange, GENERAL_ANIMATION_RANGES
from .tilesets import Metatile


CURRENT_ANIMATIONS = GENERAL_ANIMATION_RANGES + (
    AnimationRange('Pacifidlog log bridges', 976, 30),
    AnimationRange('Pacifidlog water currents', 1008, 8),
)

CURRENT_REGIONS = {'Coastal', 'TraditionalTowns'}

def region(name):
    if name == 'EcruteakCity':
        return 'EcruteakTraditional'
    if name in ('BlackthornCity', 'Route45', 'Route46', 'Route44', 'Route42', 'MahoganyTown'):
        return 'BlackthornHighland'
    if name == 'IndigoPlateau':
        return 'IndigoCeremonial'
    if name in ('CianwoodCity', 'Route40', 'Route41'):
        return 'Coastal'
    if name in ('VioletCity', 'AzaleaTown', 'NewBarkTown', 'Route29', 'Route27', 'CherrygroveCity', 'Route30', 'Route31'):
        return 'TraditionalTowns'
    return 'ParkLakeRural'


class Exterior(Slice):
    def __init__(self, tree, m):
        super().__init__(tree, m)
        self.terrain = {(i % m['width'], i // m['width']): b & 1023
                        for i, b in enumerate(m['blocks'])}
        self.materials = classify(m, self.terrain)
        self.ground = normalize_primary(self.donor('RUSTBORO_CITY',
            0x2BB if m['name'] == 'NationalPark' else 0x121 if m['name'] in MOUNTAIN or m['name'] == 'CianwoodCity' else 1, False),
            shared_prefix(tree)[2])
        self.unplaced = []
        self.effects = []

    def put(self, p, number, role, name='RUSTBORO_CITY', secondary=False):
        if p in self.terrain and not self.roles.get(p, '').startswith(('facade:', 'neighbor')):
            self.art[p] = self.donor(name, number, secondary)
            self.roles[p] = role

    def available(self, box, dest, columns=None, rows=None):
        dx, dy = dest
        width, height = len(columns) if columns else box[2], len(rows) if rows else box[3]
        entries = {(w['x'], w['y']) for w in self.m['warps']}
        return all((self.solid(x, y) or (x, y) in entries)
                   and not self.roles.get((x, y), '').startswith(('facade:', 'neighbor'))
                   for y in range(dy, dy+height) for x in range(dx, dx+width))

    def frontage(self, x, y, recipes, role):
        for name, box, door, columns, rows in recipes:
            h = len(rows) if rows else box[3]
            for base in (y-1, y):
                dest = x-door, base-h+1
                if self.available(box, dest, columns, rows):
                    self.stamp(name, box, dest, role, self.ground, columns, rows)
                    return True
        return False

    def stamp(self, name, box, dest, role='native_building', ground=None, columns=None, rows=None):
        super().stamp(name,box,dest,role,ground,columns,rows)
        if role not in ('facade:ruin','facade:timber') or self.m['name'] != 'EcruteakCity':
            return
        if role == 'facade:timber' and name == 'SAFFRON_CITY':
            # The dojo's round crest resembles a Ball after palette reduction.
            # Import an entire authored 2x2 plain doorway, including its lintel,
            # instead of painting over the sign or drawing replacement pixels.
            origin = dest[0]+3, dest[1]+2
            points = [(origin[0]+x,origin[1]+y) for y in range(2) for x in range(2)]
            saved_roles = {p:self.roles[p] for p in points}
            for p in points:self.roles[p] = 'native'
            super().stamp('LAVARIDGE_TOWN',(12,14,2,2),origin,'portal:plain_timber',ground)
            self.roles.update(saved_roles)
        floor=self.ground.layout.metatile(self.ground.metatile_id)
        ground_palettes={self.ground.layout.tile(r)[2] for r in floor.tiles[:4]}
        def tint(c):
            if role == 'facade:ruin':
                return tuple(round(v*.60) for v in c)
            if role == 'facade:timber' and y >= dest[1]+2:
                return c
            h,l,s = colorsys.rgb_to_hls(*(v/255 for v in c))
            return tuple(round(v*255) for v in colorsys.hls_to_rgb(.60,l,s*.75)) if .08<h<.20 and s>.25 else c
        for y in range(dest[1],dest[1]+(len(rows) if rows else box[3])):
            for x in range(dest[0],dest[0]+(len(columns) if columns else box[2])):
                request=self.art[x,y]
                l=request.layout
                def bank(b):
                    return replace(b,palettes={p:cs if cs in ground_palettes else tuple(tint(c) if i else c for i,c in enumerate(cs)) for p,cs in b.palettes.items()})
                self.art[x,y]=replace(request,layout=replace(l,primary=bank(l.primary),secondary=bank(l.secondary)))

    def architecture(self):
        name = self.m['name']
        house = ('PETALBURG_CITY', (10,16,4,4), 1, None, None)
        small = ('PETALBURG_CITY', (10,16,4,4), 1, (0,1,3), None)
        center = ('RUSTBORO_CITY', (15,35,4,4), 1, None, None)
        mart = ('RUSTBORO_CITY', (15,42,4,4), 1, None, None)
        gym = ('LAVARIDGE_TOWN', (2,11,6,5), 3, None, None)
        # Emerald's native Gym has two identical middle roof bays. Retain the
        # complete roof courses, sign, outside walls and centered two-cell porch.
        compact_gym = ('LAVARIDGE_TOWN', (2,11,6,5), 2, (0,2,3,5), None)
        traditional = ('LAVARIDGE_TOWN', (11,12,4,4), 1, None, None)
        thatch = ('FORTREE_CITY', (9,1,4,4), 1, None, None)
        doors = self.m['warps'] + self.m['closed_doors']
        seen = set()
        gatehouses = set()
        for door in doors:
            x, y, target = door['x'], door['y'], door['dest_map']
            if (x,y) in seen:
                continue
            seen.add((x,y))
            if any(word in target for word in ('CAVE','ICE_PATH','DRAGONS_DEN','MT_MORTAR','VICTORY_ROAD_3F')):
                self.cave(x,y, 'cave_ice' if 'ICE_PATH' in target else 'cave_den' if 'DRAGONS_DEN' in target else 'cave')
                continue
            if 'SLOWPOKE_WELL' in target:
                self.cave(x,y,'well')
                continue
            if 'VICTORY_ROAD_GATEHOUSE' in target and target in gatehouses:
                continue
            if 'GATEHOUSE' in target and 'VICTORY_ROAD_GATEHOUSE' not in target:
                # Side-facing DS gates have two adjacent warp tiles. Keep both
                # approaches open; native fences define their narrow entry.
                continue
            role = 'facade:house'
            choices = [traditional, house, small] if name in MOUNTAIN or name in ('EcruteakCity','AzaleaTown','VioletCity') else [house, small]
            if name == 'IndigoPlateau':
                role, choices = 'facade:league', [('INDIGO_PLATEAU_EXTERIOR',(6,0,12,7),4,(0,2,3,4,5,6,7,8,9,11),None)]
            elif 'VICTORY_ROAD_GATEHOUSE' in target:
                role,choices='facade:gate',[('CELADON_CITY',(8,26,8,5),2,(0,2,3,4,5,7),None)]
                gatehouses.add(target)
            elif 'POKEMON_CENTER' in target:
                role, choices = 'facade:clinic', [center]
            elif 'MART' in target:
                role, choices = 'facade:store', [mart]
            elif 'GYM' in target:
                role, choices = 'facade:arena', [gym, compact_gym]
            elif 'ELMS_LAB' in target:
                role, choices = 'facade:lab', [('PALLET_TOWN',(13,9,7,5),1,(0,3,6),None)]
            elif 'PLAYERS_HOUSE' in target:
                choices = [('PALLET_TOWN',(5,3,5,5),1,None,None), house]
            elif 'BURNED_TOWER' in target:
                role, choices = 'facade:ruin', [('CINNABAR_ISLAND',(5,0,7,5),2,(0,1,3,5,6),None)]
            elif 'DANCE_THEATER' in target:
                role, choices = 'facade:timber', [('SAFFRON_CITY',(37,9,6,4),3,None,None)]
            elif 'SPROUT_TOWER' in target:
                role, choices = 'facade:tower', [('CINNABAR_ISLAND',(5,0,7,5),2,(0,1,3,5,6),None)]
            elif 'SCHOOL' in target:
                role, choices = 'facade:school', [('RUSTBORO_CITY',(31,15,5,5),2,None,None)]
            elif 'HIDDEN_POWER_HOUSE' in target:
                choices = [('CELADON_CITY',(38,26,4,4),0,None,None)]
            elif 'DAY_CARE' in target:
                role, choices = 'facade:flowers', [('ROUTE104',(3,15,6,4),2,(0,2,3,5),None)]
            elif name == 'BlackthornCity':
                choices = [thatch,traditional,house,small]
            if not self.frontage(x,y,choices,role):
                self.unplaced.append(dict(point=[x,y],target=target,role=role))
        # HG's farm is scenery rather than an enterable room in this registry.
        if name == 'Route39':
            self.frontage(3,29,[('PETALBURG_CITY',(5,2,5,4),2,None,None)],'facade:timber')
            self.frontage(7,4,[('LAVARIDGE_TOWN',(11,12,8,4),3,None,None),traditional], 'facade:farmhouse')

    def cave(self,x,y,role):
        # General's complete open rock mouth has its own four-sided rim.
        # 1A0 is a CLOSED Secret Base door, not its upper arch.
        if self.solid(x,y-1):
            self.put((x,y-1),0x1A1,role)

    def terrain_art(self):
        name, terrain = self.m['name'], self.terrain
        streets = trace_streets(self.m, terrain)
        water_terrain = {p:(4 if 50<=p[0]<=52 and 31<=p[1]<=33 else t) for p,t in terrain.items()} if name=='NationalPark' else terrain
        for p,t in terrain.items():
            x,y = p
            role, detail = self.materials.get(p, ('native',0))
            n = 1
            if t in (3,4):
                n,role = water_metatile(water_terrain,x,y),'animated_water'
            elif t == 1:
                n,role = 0xD,'native'
            elif t == 2:
                n,role = 0x15,'native'
            elif t == 5 or name == 'BlackthornCity' and t not in (7,10,11,12):
                n,role = 0x121,'sand'
            elif t == 6:
                n = 0xA7
            elif t in (10,11,12):
                # Native complete cliff end caps and middle courses.
                if t == 12:
                    left,right = (terrain.get((x+dx,y)) == t for dx in (-1,1))
                    n = 0x6B if right and not left else 0x6D if left and not right else 0x6C
                else:
                    up,down = (terrain.get((x,y+dy)) == t for dy in (-1,1))
                    n = (0x68 if t==10 else 0x6A) if down and not up else (0x7B if t==10 else 0x7A) if up and not down else (0x75 if t==10 else 0x6B)
                role = 'cliff'
            elif t == 7:
                if role in ('cliff','terrace') or name == 'BlackthornCity':
                    down = terrain.get((x,y+1)) != 7
                    next_down = terrain.get((x,y+2)) != 7
                    n,role = (0x79 if down else 0x87 if next_down else 1),'cliff'
                elif name == 'IndigoPlateau':
                    n,role = 1,'forest'
                else:
                    n,role = 1,'forest'
            elif t in (8,9) or p in streets or role in ('stone','steps'):
                n,role = 0x121,'stone'
            if name == 'NationalPark' and t not in (1,2,3,4,7):
                n,role = 0x2BB,'stone'
            if name == 'LakeOfRage' and t == 0:
                # Keep earth edging within the water bank; Lance stands on grass.
                n,role = 1,'native'
            self.put(p,n,role)
        if name == 'NationalPark':
            # The donor's ledge semantics are retained for movement, but this
            # landscaped boundary uses the intact FRLG scalloped garden fence.
            for p,t in terrain.items():
                if t in (10,11,12):
                    cell = self.layout('CELADON_CITY').block_at(30,18) & 1023 if t in (10,11) else self.layout('CELADON_CITY').block_at(32,23) & 1023
                    self.put(p,cell,'fence','CELADON_CITY',True)
                    self.art[p] = background(self.art[p],self.ground)
        self.architecture()
        self.forest()
        self.features()
        if name == 'EcruteakCity':
            for p,role in self.roles.items():
                if role not in ('tree','tree_edge') or not (18 <= p[0] <= 32 and 12 <= p[1] <= 26):
                    continue
                request=self.art[p]
                grass_colors={}
                floor=self.ground.layout.metatile(self.ground.metatile_id)
                for original,normalized in zip(self.general.metatile(1).tiles[:4],floor.tiles[:4]):
                    _,raw,raw_palette=self.general.tile(original)
                    _,pixels,colors=self.ground.layout.tile(normalized)
                    grass_colors.update((raw_palette[a],colors[b]) for a,b in zip(raw,pixels) if a)
                def autumn(c):
                    if c in grass_colors:
                        return grass_colors[c]
                    h,l,s=colorsys.rgb_to_hls(*(v/255 for v in c))
                    return tuple(round(v*255) for v in colorsys.hls_to_rgb(.10,l,s*.8)) if .16<h<.48 else c
                l=request.layout
                b=replace(l.primary,palettes={k:tuple(autumn(c) if i else c for i,c in enumerate(cs)) for k,cs in l.primary.palettes.items()})
                self.art[p]=replace(request,layout=replace(l,primary=b),secondary=True)


    def forest(self):
        # Pack complete General 2x2 crowns, then the native overhanging edge
        # shrubs in narrow leftover strips. Architecture reserves its whole box.
        for y in range(self.m['height']-1):
            for x in range(self.m['width']-1):
                ps = ((x,y),(x+1,y),(x,y+1),(x+1,y+1))
                if all(self.roles.get(p) == 'forest' for p in ps):
                    for p,n in zip(ps,(0x1D4,0x1D5,0x1DC,0x1DD)):
                        self.put(p,n,'tree')
        for p,role in list(self.roles.items()):
            if role == 'forest':
                self.put(p,0x1CE if self.terrain.get((p[0],p[1]+1)) != 7 else 0x1CF,'tree_edge')

    def features(self):
        name, terrain = self.m['name'],self.terrain
        for prop in self.m['land_props']:
            x,y = prop.point
            if prop.model == 'uzushio':
                p = fit(terrain,(x,y),lambda p,t:all(terrain.get((p[0]+dx,p[1]+dy)) in (3,4)
                    for dx in (-1,0,1) for dy in (-1,0,1)),5)
                if p is None:
                    raise ValueError(f'{name}: no complete water footprint for whirlpool {(x,y)}')
                # A complete clockwise current ring surrounds the native impact
                # foam. All four directional courses are genuine Route 134 art.
                for dx,dy,n in ((-1,-1,0x284),(0,-1,0x284),(1,-1,0x28C),
                        (1,0,0x28C),(1,1,0x28B),(0,1,0x28B),(-1,1,0x283),(-1,0,0x283)):
                    q=p[0]+dx,p[1]+dy
                    request=self.donor('ROUTE134',n)
                    self.art[q]=replace(request,animated_tiles={i:i for i in range(1008,1016)},preserve_palette_indices=True)
                    self.roles[q]='vortex_current'
                self.put(p,0xC1,'whirlpool')
                self.effects.append(dict(kind='whirlpool',source=[x,y],center=list(p),size=[3,3]))
            elif prop.model == 'fall03_01':
                p = fit(terrain,(x,y),lambda p,t:t in (3,4),5)
                if p:
                    x,y = p
                    for dy,n in ((-2,0xB3),(-1,0xBB),(0,0xC1)):
                        if terrain.get((x,y+dy)) in (3,4):
                            self.put((x,y+dy),n,'waterfall' if dy==0 else 'cascade')
            elif prop.model == 'kk_bridge':
                # Both native bridge courses, including the four outside
                # corners. Copy whole Route 120 cap/span modules; never leave
                # a single top-log row masquerading as a bridge.
                if not all(terrain.get((x+dx,y+dy))==0 for dx in (-1,0,1) for dy in (0,1)):
                    raise ValueError(f'{name}: native bridge does not fit {(x,y)}')
                for dx,sx in ((-1,10),(0,17),(1,25)):
                    self.stamp('ROUTE120',(sx,15,1,2),(x+dx,y),'bridge')
            elif prop.model in ('en_light','kk_tourou','ko_light'):
                if self.available((19,15,1,2),(x,y-1)):
                    self.stamp('RUSTBORO_CITY',(19,15,1,2),(x,y-1),'lantern',self.ground)
        if name == 'NationalPark':
            # The complete native Celadon fountain replaces the square rocky
            # island. The existing surrounding lake cells use live General water.
            fountain_box = (12, 18, 3, 4)
            fountain_origin = (50, 30)
            self.stamp('CELADON_CITY', fountain_box, fountain_origin, 'fountain', self.ground)
            # Keep the native fountain's intact upper assembly over General's
            # live lower water layer, rather than a grass/sand island.
            source=self.layout('CELADON_CITY')
            water=self.general.metatile(0x170)
            sx, sy, width, height = fountain_box
            fx, fy = fountain_origin
            for dy in range(height):
                for dx in range(width):
                    tile=source.metatile(source.block_at(sx+dx,sy+dy)&1023)
                    refs, pixels, palettes=[],[],{}
                    for ref in tile.tiles[4:]:
                        _,bits,colors=source.tile(ref)
                        pid=next((k for k,v in palettes.items() if v==colors),6+len(palettes))
                        palettes[pid]=colors
                        pixels.append(bits)
                        refs.append(replace(ref,tile=512+len(pixels)-1,palette=pid))
                    bank=NativeBank(source.secondary.source,tuple(pixels),palettes,(Metatile(water.tiles[:4]+tuple(refs),layer_type=1),))
                    layout=NativeLayout(1,1,(512,),self.general.primary,bank,False)
                    self.art[fx+dx,fy+dy]=DonorCell(layout,512,True,animated_tiles=ANIMATED,preserve_palette_indices=True)
            for p,t in terrain.items():
                if 50<=p[0]<=52 and 31<=p[1]<=33 and self.roles[p]!='fountain':
                    self.put(p,0x170,'animated_water')
            for p,role in list(self.roles.items()):
                if terrain[p] == 7 and not (45<=p[0]<=58 and 25<=p[1]<=40) and role in ('tree','tree_edge') and any(terrain.get(q) in (0,1,2,5) for q in neighbors(*p)):
                    self.put(p,self.layout('CELADON_CITY').block_at(32,23)&1023,'fence','CELADON_CITY',True)
            for p,t in terrain.items():
                if t in (7,10,11,12) and 45<=p[0]<=58 and 25<=p[1]<=40 and not (50<=p[0]<=52 and 31<=p[1]<=33) and self.roles[p]!='fountain':
                    self.put(p,0x2BB,'stone')
            # Full native benches and flower borders frame the southern garden.
            for x,y in ((36,69),(57,62),(31,47),(62,47)):
                source=self.layout('SLATEPORT_CITY_POKEMON_FAN_CLUB')
                box=(5,4,4,2)
                dest=next(((xx,yy) for radius in range(5)
                    for yy in range(y-radius,y+radius+1) for xx in range(x-radius,x+radius+1)
                    if self.available(box,(xx,yy),(0,3))),None)
                if dest:
                    # The complete native green seat, with its repeated middle
                    # cushions omitted symmetrically, and its carpet replaced by
                    # the promenade. Preserve both armrests, feet and back.
                    self.stamp('SLATEPORT_CITY_POKEMON_FAN_CLUB',box,dest,'bench',columns=(0,3))
                    for dy in range(2):
                        for dx,sx in enumerate((5,8)):
                            original=source.metatile(source.block_at(sx,4+dy)&1023)
                            lower=self.ground.layout.metatile(self.ground.metatile_id)
                            pixels,palettes,refs=[],{},[]
                            for layout,ref in [(self.ground.layout,r) for r in lower.tiles[:4]]+[(source,r) for r in original.tiles[4:]]:
                                _,bits,colors=layout.tile(ref)
                                pid=next((k for k,v in palettes.items() if v==colors),len(palettes))
                                palettes[pid]=colors;pixels.append(bits)
                                refs.append(replace(ref,tile=len(pixels)-1,palette=pid))
                            cell=replace(original,tiles=tuple(refs))
                            bank=NativeBank(source.secondary.source,tuple(pixels),palettes,(cell,))
                            self.art[dest[0]+dx,dest[1]+dy]=DonorCell(NativeLayout(1,1,(0,),bank,bank,False),0,True)
            for x in (36,37,38,43,44,45):
                for y in (68,69,70):
                    if terrain.get((x,y)) == 0:
                        self.put((x,y),4,'animated_flowers')
                        self.art[x,y] = background(self.art[x,y],self.ground)
        # Genuine animated General blooms at native building approaches. Carry
        # the existing ground layer underneath so paving never turns into grass.
        flower_points={(w['x']+dx,w['y']+1) for w in self.m['warps']+self.m['closed_doors']
                       for dx in (-2,2)}
        if name == 'IndigoPlateau':
            flower_points.update((x,y) for x in (10,11,22,23) for y in range(2,11))
        for p in sorted(flower_points):
            if terrain.get(p)==0 and not self.roles[p].startswith(('facade:','neighbor')):
                floor=normalize_primary(self.art[p],shared_prefix(self.tree)[2])
                self.put(p,4,'animated_flowers')
                self.art[p]=background(self.art[p],floor)
        if name == 'Route36':
            # No flowers, sign-like shrubs or drawn ornament beside the event.
            for x in range(60,67):
                for y in range(19,26):
                    if terrain.get((x,y)) == 0:
                        self.put((x,y),1,'junction')
        if name == 'EcruteakCity':
            # Raised earthen tower apron, central native stairs, autumn trees.
            for x in range(22,27):
                if x == 24:
                    self.put((x,22),0xAF,'steps')
                elif self.solid(x,21):
                    self.put((x,21),0x79,'cliff')
        if name == 'IndigoPlateau':
            for y in (12,16,20):
                for x in range(13,20):
                    if not self.solid(x,y):
                        self.put((x,y),0xAF,'steps')
            for x,y in ((10,12),(22,12),(11,17),(21,17)):
                if self.solid(x,y):
                    self.put((x,y),0x2B6,'gatepost','INDIGO_PLATEAU_EXTERIOR',True)


def render_native_exteriors(tree, maps, budgets, exterior_names):
    groups = defaultdict(list)
    for m in maps:
        if m['name'] not in exterior_names or m['name'] in SLICE_MAPS:
            continue
        compiler = Exterior(tree,m)
        compiler.terrain_art()
        if compiler.unplaced:
            raise ValueError(f'{m["name"]}: missing complete native frontages: {compiler.unplaced}')
        for point, role in compiler.roles.items():
            if role == 'cliff' and not compiler.solid(*point):
                raise ValueError(f'{m["name"]}: cliff wall covers walkable {point}')
        groups[region(m['name'])].append(compiler)
    allowed = {}
    for bank, compilers in groups.items():
        requests, owners = [],[]
        for c in compilers:
            m = c.m
            for i,b in enumerate(m['blocks']):
                requests.append(replace(c.art[i%m['width'],i//m['width']],behavior=BEHAVIORS[b&1023]))
                owners.append((m,i))
            m['native_assembly'] = dict(donors=sorted(c.layouts),assemblies=c.assemblies,
                animation_callback='InitTilesetAnim_General', reserved_animation_slots=sorted(ANIMATED),
                region=bank, unplaced_doors=c.unplaced, effects=c.effects,
                secondary_animation_callback='InitTilesetAnim_Pacifidlog' if bank in CURRENT_REGIONS else 'NULL',
                secondary_reserved_animation_slots=list(range(976,1006))+list(range(1008,1016)) if bank in CURRENT_REGIONS else [])
            m['land_models'] = dict(Counter(p.model for p in m['land_props']))
            m['art_roles'] = [c.roles[i%m['width'],i//m['width']] for i in range(len(m['blocks']))]
            m['visual_blocks'] = list(m['blocks'])
            m['visual_style'] = 'Exterior'
            m['visual_tilesets'] = ['M4'+bank,'M4'+bank]
        compiled,seams = compile_unique(requests,tree=tree,animation_ranges=CURRENT_ANIMATIONS if bank in CURRENT_REGIONS else GENERAL_ANIMATION_RANGES)
        for (m,i),cell in zip(owners,compiled.cell_ids):
            m['visual_blocks'][i] = replace_metatile_id(m['blocks'][i],cell)
        for c in compilers:
            m=c.m
            m['seam_metatiles']=seams
            m['visual_border']=0x3400|seams[7]
            allowed[m['name']]=sorted({v&1023 for b,v in zip(m['blocks'],m['visual_blocks']) if not b&0xC00})
        for role,encoded in (('primary',compiled.primary),('secondary',compiled.secondary)):
            key,budget = write_bank(tree,role,'M4'+bank,encoded,'InitTilesetAnim_General' if role=='primary' else 'InitTilesetAnim_Pacifidlog' if bank in CURRENT_REGIONS else 'NULL')
            budgets[key]=budget
    return allowed
