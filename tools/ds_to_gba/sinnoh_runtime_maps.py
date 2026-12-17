"""M4-only Platinum mainland installation from the frozen 355-map ledger.

This pass owns its snapshots, map groups and emitted banks. The retained M3
converter is deliberately run first, so old profiles never consume this module.
"""
from collections import Counter, defaultdict, deque
from dataclasses import replace
from functools import cache
import hashlib
import json
from pathlib import Path
import re
from struct import iter_unpack, pack

from . import m3, pilot, sinnoh, sinnoh_m4, sinnoh_story, sinnoh_gyms, sinnoh_campaign
from .frlg_runtime import emerald_behaviors
from .frlg_adapter import FireRedSource
from .johto import constant
from .johto_art import write_bank
from .johto_native_slice import background
from .kanto_geometry import Footprint
from .native_assembly import (
    AnimationRange, DonorCell, GENERAL_ANIMATION_RANGES, NativeBank, NativeLayout,
    compile_assembly, replace_metatile_id,
)
from .tilesets import Metatile
from .platinum_adapter import translate_behavior
from .sinnoh_geometry import (
    DOOR, LADDER, SOUTH_ARROW, WATERFALL, PortalFloor, arrival_tile, audit_rock_climbs, audit_warp_landings,
    exterior_access_groups, field_move_edges, floor_component, has_public_access, neighbors, reachable_regions,
    rock_climb_runs, static_actors,
    validate_exterior_access,
    validate_geometry, validate_layout_size, warp_point,
)

# Frozen lossless allocation for the locked Emerald/FRLG mainland assemblies.
# Each opaque 8x8 source tile fits one palette without changing any RGB pixel.
# General animation palettes retain their original indices and DMA slots.
MAINLAND_PALETTES = tuple(
    ((0, 0, 0), *(tuple(bytes.fromhex(c)) for c in row.split())) for row in (
    '397bde 414a6a 5a5a73 629cee 7b7b83 9cacbd 9ccdf6 bdc5de c5944a d5bd6a decd7b dee6f6 e6de94 f6eec5 f6f6ff',
    '20ac62 397bde 3994f6 414a6a 52cd94 5a5a73 629cee 6ab4ff 7b7b83 8bc5ff 9ccdf6 b4deff bd624a c5944a f6a483',
    '414a6a 5a5a73 7b7b83 94a4b4 ac2029 acbdcd bdeed5 cd524a cddeee de6a62 ee9473 eeffff f6a483 f6f6ff ffcd8b',
    '20ac62 414a6a 52cd94 5a5a73 7b7b83 8b4152 9cacbd a45a6a bd624a bd7b83 bdc5de cd8b94 de8b6a f6a483 f6f6ff',
    '414a6a 62627b 734a39 83838b 8b949c 8bd5bd 946a5a 94debd 9cb4d5 ac8b6a acb4bd bdeed5 cdac7b dedede ffffff',
    '414a6a 62a4de 73bdf6 83838b 838b4a 9cd5ff acb47b bdbd83 cd524a cdb46a cdcda4 cdd5a4 cdd5e6 eeeed5 eef6bd',
    '29315a 414a6a 62627b 83838b 8bb4d5 9c9c7b ac9462 b4b494 bdac6a cdd5e6 d5d5bd ded5ac eee6bd eeeed5 ffffff',
))

DONOR_PATHS = (*sinnoh.DONOR_PATHS, *sinnoh_m4.AUDIT_DONOR_PATHS,
               'res/field/area_data', 'res/field/scripts', 'res/field/props',
               'src/overlay009/ov9_02249960.c')
FLY = ('TWINLEAF_TOWN', 'SANDGEM_TOWN', 'JUBILIFE_CITY', 'OREBURGH_CITY',
       'FLOAROMA_TOWN', 'ETERNA_CITY', 'HEARTHOME_CITY', 'SOLACEON_TOWN',
       'VEILSTONE_CITY', 'PASTORIA_CITY', 'CELESTIC_TOWN', 'CANALAVE_CITY',
       'SNOWPOINT_CITY', 'SUNYSHORE_CITY', 'POKEMON_LEAGUE')
FLY_GRID = ((5,12),(7,12),(7,10),(10,10),(7,7),(10,5),(14,9),(16,7),
            (20,6),(19,11),(14,5),(3,10),(13,1),(24,10),(25,5))
ELEVATORS = {
    'JUBILIFE_TV_ELEVATOR': tuple('JUBILIFE_TV_' + f'{n}F' for n in range(1,5)),
    'HEARTHOME_CITY_SOUTHEAST_HOUSE_ELEVATOR': tuple('HEARTHOME_CITY_SOUTHEAST_HOUSE_' + f'{n}F' for n in (1,2)),
    'HEARTHOME_CITY_NORTHEAST_HOUSE_ELEVATOR': tuple('HEARTHOME_CITY_NORTHEAST_HOUSE_' + f'{n}F' for n in (1,2)),
    'VEILSTONE_STORE_ELEVATOR': ('VEILSTONE_STORE_B1F', *(f'VEILSTONE_STORE_{n}F' for n in range(1,6))),
    'VISTA_LIGHTHOUSE_ELEVATOR': ('VISTA_LIGHTHOUSE','SUNYSHORE_CITY'),
}
STATE_PORTALS = {
    'VERITY_LAKEFRONT': ('HORIZON_SINNOH_VERITY_CRISIS', 'LAKE_VERITY', 'LAKE_VERITY_LOW_WATER', 2),
    'VALOR_LAKEFRONT': ('HORIZON_SINNOH_VALOR_CRISIS', 'LAKE_VALOR', 'LAKE_VALOR_DRAINED', 2),
    'VALOR_CAVERN': ('HORIZON_SINNOH_VALOR_CRISIS', 'LAKE_VALOR', 'LAKE_VALOR_DRAINED', 1),
    'ACUITY_LAKEFRONT': ('HORIZON_SINNOH_ACUITY_CRISIS', 'LAKE_ACUITY', 'LAKE_ACUITY_LOW_WATER', 2),
    'MT_CORONET_6F': ('HORIZON_SINNOH_DISTORTED_SUMMIT', 'SPEAR_PILLAR', 'SPEAR_PILLAR_DISTORTED', 1),
}
ANIMATED = {i:i for r in GENERAL_ANIMATION_RANGES for i in range(r.first_tile, r.first_tile+r.tile_count)}
WATER = {0x10,0x13,0x15}
BRIDGES = set(range(0x70,0x7D))
LEDGES = {0x38,0x39,0x3B,0x5A,0x5B,0x5C,0x5D}
SNOW = {0xA1,0xA2,0xA3,0xA8,0xA9}
EXTERIOR_CAVES = frozenset({'ETERNA_FOREST', 'LAKE_VERITY', 'LAKE_VERITY_LOW_WATER',
                          'LAKE_VALOR', 'LAKE_VALOR_DRAINED', 'LAKE_ACUITY',
                          'LAKE_ACUITY_LOW_WATER', 'IRON_ISLAND',
                          'SPEAR_PILLAR', 'SPEAR_PILLAR_DISTORTED'})
TREE = ((0x1D4, 0x1D5), (0x1DC, 0x1DD))
SNOW_GROUND = 0x111
# The League has distinct public terraces joined through Victory Road. The
# landing addresses are the cave's reciprocal portal groups on each terrace.
# Iron Island's upper terrace is the B3F exit, above two south-facing ledges.
EXTERIOR_APPROACHES = {'POKEMON_LEAGUE': ((19,53),(21,38),(15,15)), 'IRON_ISLAND': ((7,9),)}
# Restore short approaches whose original 3D grade or aperture contained no
# passable 2D collision cell. Points are distinct from source walking cells.
APPROACH_FLOOR = {
    'SUNYSHORE_CITY': ((54,36),),
    'FLOAROMA_TOWN': ((23,2),(24,2),(25,2),*((26,y) for y in range(28,32))),
    'MT_CORONET_OUTSIDE_NORTH': ((41,18),),
    'MT_CORONET_OUTSIDE_SOUTH': ((12,33),(12,34)),
    'LAKE_VALOR': ((51,9),(50,7),(50,8),(50,9)),
    'LAKE_ACUITY': ((13,50),(11,49),(12,49),(13,49)),
    'ROUTE_207': tuple((x,13) for x in range(55,59)),
    'ROUTE_213': ((69,14),),
}
# Acuity's story entrance and the Route 213 house need walking approaches
# around their restored cliffs. Keep a solid course between trails and faces.
# The lower Coronet dismount needs a standing tile and one free step.
CLIMB_WALKING_FLOOR = {
    'ACUITY_LAKEFRONT': tuple((20,y) for y in range(46,50)),
    'ROUTE_213': ((68,6),(69,6),(70,6)),
    'MT_CORONET_OUTSIDE_NORTH': ((31,53),(31,54)),
}


def read(path):
    return json.loads(path.read_text())


def words(path, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pack(f'<{len(values)}H', *values))


def read_maps(donor):
    """Keep matrix origin, raw source cells and event provenance together."""
    headers = {key:dict(re.findall(r'\.(\w+) = (\w+)',body)) for key,body in re.findall(
        r'\[MAP_HEADER_(\w+)\] = \{(.*?)\n    \}', (donor/'include/data/map_headers.h').read_text(), re.S)}
    result = []
    legacy_names = {header:name for name,header,_ in sinnoh.MAPS}
    for row in sinnoh_m4.ledger()['maps']:
        h = row['header']
        name = legacy_names.get(h, h)
        m = dict(row=row, name='Sinnoh_'+name, id=sinnoh.map_id(name), header=h,
                 packed=int(row['packed_id'],16), stable=int(row['stable_id'],16),
                 connections=[], warps=[], excluded=[], objects=[], bgs=[], stamps=[],
                 climb_runs=(), climb_protected=set(),
                 footprints={}, source_events=dict(warp_events=[],object_events=[],bg_events=[],coord_events=[]))
        if row['donor_id'] is None:
            m.update(width=40,height=32,origin=(0,0),raw=[0x8015]*1280,
                     fields={}, outside=True, encounter='ENCOUNTERS_NONE')
            result.append(m)
            continue
        fields = headers[h]
        matrix = read(donor/'res/field/matrices'/(fields['mapMatrixID']+'.json'))
        cells = [(x,y,model) for y,models in enumerate(matrix['maps']) for x,model in enumerate(models)
                 if model != 'MAP_NONE' and (not matrix['headers'] or matrix['headers'][y][x]=='MAP_HEADER_'+h)]
        x0,y0 = min(x for x,y,_ in cells)*32,min(y for x,y,_ in cells)*32
        width,height = row['source_size']
        raw = [0x8000]*(width*height)
        for x,y,model in cells:
            grid = sinnoh.read_land((donor/f'res/field/maps/data/map_data_{int(model[4:]):03}.bin').read_bytes())
            for yy in range(32):
                start = ((y*32-y0)+yy)*width+x*32-x0
                raw[start:start+32] = grid[yy*32:yy*32+32]
        events = read(donor/'res/field/events'/(fields['eventsArchiveID']+'.json'))
        source_origins = {kind:[(e['x']-x0,e['z']-y0) for e in entries] for kind,entries in events.items()}
        climbs = tuple(rock_climb_runs(width,height,raw))
        if m['packed']==sinnoh_m4.ETERNA_FOREST:
            crop=sinnoh_m4.ETERNA_CROP
            raw=[raw[(y+crop.y)*width+x+crop.x] for y in range(crop.height) for x in range(crop.width)]
            x0,y0=x0+crop.x,y0+crop.y
            width,height=crop.width,crop.height
            # Includes rectangle origins, actors, BG interactions and warp origins.
            for points in source_origins.values():
                for p in points:crop.project(p)
            climbs = tuple((tuple(map(crop.project,cells)), tuple(map(crop.project,ends)))
                           for cells,ends in climbs)
        m.update(width=width,height=height,origin=(x0,y0),raw=raw,fields=fields,cells=cells,
                 matrix=fields['mapMatrixID'],source_events=events,source_event_origins=source_origins,climb_runs=climbs,
                 outside=fields['mapType'] in ('MAP_TYPE_TOWN_CITY','MAP_TYPE_OUTDOORS') or h in EXTERIOR_CAVES,
                 encounter=fields['wildEncountersArchiveID'])
        validate_layout_size(width,height)
        result.append(m)
    for m in result:
        protected = m['climb_protected']
        protected.update(CLIMB_WALKING_FLOOR.get(m['header'], ()))
        for cells, landings in m['climb_runs']:
            protected.update(cells)
            for x, y in landings:
                if 0 <= x < m['width'] and 0 <= y < m['height']:
                    protected.add((x, y))
                    continue
                # The Route 213 north landing is inside the adjacent matrix
                # header. Reserve that cell before either map gains scenery.
                for target in result:
                    if target.get('matrix') != m['matrix']:
                        continue
                    a = x + m['origin'][0] - target['origin'][0]
                    b = y + m['origin'][1] - target['origin'][1]
                    if 0 <= a < target['width'] and 0 <= b < target['height']:
                        target['climb_protected'].add((a, b))
    return result


def project(m, event):
    x,y=event['x']-m['origin'][0],event['z']-m['origin'][1]
    # The five-cell native hotel house would cover the adjacent northeast
    # door's south approach. Move this complete frontage and its portal one
    # cell west; destination indices and the original event remain recorded.
    if m['header']=='ROUTE_213' and event.get('dest_header_id')=='MAP_HEADER_GRAND_LAKE_ROUTE_213_EAST_HOUSE':
        x-=1
    if not 0<=x<m['width'] or not 0<=y<m['height']:
        raise ValueError(f"{m['header']}: event outside final layout at {(x,y)}")
    return x,y


def native_theme(m):
    h=m['header']
    if h=='CANALAVE_HARBOR':return 'Harbor'
    if 'POKECENTER_1F' in h:return 'Center'
    if 'POKECENTER_2F' in h:return 'CenterUpper'
    if 'DISTORTION_WORLD' in h:return 'Distortion'
    if h.startswith(('SNOWPOINT','ROUTE_216','ROUTE_217','ACUITY','LAKE_ACUITY')) and m['outside']:return 'Snow'
    if not m['outside']:
        if 'ELEVATOR' in h:return 'Elevator'
        if m['fields'].get('mapType')=='MAP_TYPE_CAVE' or any(n in h for n in ('CAVERN','CORONET','OREBURGH_MINE','OREBURGH_GATE','WAYWARD','RAVAGED','VICTORY_ROAD','IRON_ISLAND_','SOLACEON_RUINS','CELESTIC_TOWN_CAVE')):return 'Cave'
        if 'GYM' in h:return 'Gym'
        if 'GALACTIC' in h or h.startswith(('POKETCH','JUBILIFE_TV','VEILSTONE_STORE','FUEGO')):return 'Office'
        if 'POKEMON_LEAGUE' in h:return 'League'
        if 'MART' in h:return 'Mart'
        if 'LAB' in h:return 'Lab'
        return 'Home'
    if h=='IRON_ISLAND' or h.startswith(('SPEAR_PILLAR','MT_CORONET_OUTSIDE')):return 'Summit'
    if h=='ETERNA_FOREST':return 'Forest'
    if 'PASTORIA' in h or h=='ROUTE_212_SOUTH':return 'Marsh'
    if h=='SUNYSHORE_CITY':return 'Solar'
    if h in ('TWINLEAF_TOWN','SANDGEM_TOWN'):return 'Village'+h.split('_')[0].title()
    return 'City' if h.endswith(('CITY','TOWN')) else 'Route'


class NativeArt:
    """Native cell selections and intact assemblies; never bitmap primitives."""
    def __init__(self, tree, firered=None):
        self.tree=tree
        self.firered=FireRedSource(firered) if firered is not None else None
        self.layouts={}
        self.behaviors=emerald_behaviors((tree/'include/constants/metatile_behaviors.h').read_text())
        self.prefix=[]
        self.prefix_keys={}
        self.requests=defaultdict(list)
        self.indices=defaultdict(dict)
        self.budgets={}
        self.sources={}
        self.tagged={}
        self.opaque_black=None
        self.active_headers={row['header'] for row in sinnoh_m4.ledger()['maps']}

    def black_request(self):
        """Keep the native interior blank black under a shared General backdrop.

        GBA palette index zero is transparent. Reindex the intact native blank
        cell to an opaque copy of its original black, without drawing new art.
        """
        if self.opaque_black is None:
            native=self.layout('POKEMON_CENTER_1F');cell=native.metatile(0)
            for ref in cell.tiles:
                _,bits,palette=native.tile(ref)
                if any(palette[i]!=(0,0,0) for i in bits):
                    raise ValueError('Native interior blank is not black')
            bank=NativeBank(native.primary.source,(bytes([1])*64,bytes(64)),
                            {0:((0,0,0),)*16},
                            (replace(cell,tiles=tuple(replace(ref,tile=0 if i<4 else 1,palette=0)
                                                      for i,ref in enumerate(cell.tiles))),))
            self.opaque_black=DonorCell(NativeLayout(1,1,(0,),bank,bank,False),0,True,0)
        return self.opaque_black

    def encounter_request(self,r):
        """Use explicit encounter attributes, independent of copied native art."""
        behavior=r.behavior if r.behavior is not None else r.layout.metatile(r.metatile_id).behavior
        land={self.behaviors[n] for n in ('MB_TALL_GRASS','MB_LONG_GRASS','MB_CAVE','MB_INDOOR_ENCOUNTER')}
        water={self.behaviors[n] for n in ('MB_POND_WATER','MB_OCEAN_WATER','MB_WATERFALL')}
        encounter=1 if behavior in land else 2 if behavior in water else 0
        key=id(r.layout),r.metatile_id,encounter
        if key not in self.tagged:
            l=r.layout;boundary=640 if l.frlg else 512
            bank=l.primary if r.metatile_id<boundary else l.secondary
            cells=list(bank.metatiles);index=r.metatile_id if r.metatile_id<boundary else r.metatile_id-boundary
            cells[index]=replace(cells[index],encounter_type=encounter)
            bank=replace(bank,metatiles=tuple(cells))
            self.tagged[key]=replace(l,primary=bank) if r.metatile_id<boundary else replace(l,secondary=bank)
        return replace(r,layout=self.tagged[key])

    def layout(self,name):
        if not name.startswith('LAYOUT_'):name='LAYOUT_'+name
        if name not in self.layouts:
            self.layouts[name]=(self.firered.layout(name) if name in {'LAYOUT_PALLET_TOWN','LAYOUT_SILPH_CO_ELEVATOR'} and self.firered is not None
                                else NativeLayout.read(self.tree,name))
        return self.layouts[name]

    def request(self,name,number,behavior=None,secondary=None):
        l=self.layout(name)
        if secondary is None:secondary=number>=(640 if l.frlg else 512)
        return DonorCell(l,number,secondary,behavior,
                         {r.tile:r.tile for r in l.metatile(number).tiles if r.tile in ANIMATED} if not l.frlg and '/primary/general/' in str(l.primary.source) else {},True)

    def cell(self,m,point,name,number,*,behavior=None,role=None,block=None,primary=False):
        req=self.request(name,number,behavior,False if primary else None)
        m['art'][point]=req
        if block is not None:m['blocks'][point[1]*m['width']+point[0]]=block
        if role:
            m['footprints'][point]=Footprint(role,(point,),self.source_id(name),(number,),
                                           m['blocks'][point[1]*m['width']+point[0]]>>12)
        else:m['footprints'].pop(point,None)

    @staticmethod
    def source_id(name):return name if name.startswith('LAYOUT_') else 'LAYOUT_'+name

    def stamp(self,m,name,box,dest,*,role='architecture',door=None):
        """Copy every native cell, flip and both layers at the original 16px scale."""
        l=self.layout(name)
        sx,sy,w,h=box;dx,dy=dest
        if min(dx,dy)<0 or dx+w>m['width'] or dy+h>m['height']:
            raise ValueError(f"{m['header']}: clipped {name} assembly {box} at {dest}")
        if any((x,y) in m['climb_protected'] for y in range(dy,dy+h) for x in range(dx,dx+w)):
            raise ValueError(f"{m['header']}: {name} assembly {box} at {dest} overlaps Rock Climb terrain")
        for y in range(h):
            for x in range(w):
                block=l.block_at(sx+x,sy+y);point=(dx+x,dy+y)
                n=block&1023
                solid=bool(block&0xC00)
                if role=='facade':solid=point!=door
                elevation=3 if role=='facade' else block>>12
                behavior=self.behaviors['MB_NON_ANIMATED_DOOR'] if point==door else None
                self.cell(m,point,name,n,behavior=behavior,role='wall' if solid else 'door',
                          block=(elevation<<12)|(0x400 if solid else 0))
                if role=='facade' and l.frlg:
                    # Preserve the native façade while matching its grass
                    # backing to the Emerald terrain at the assembly anchor.
                    self.art_ground(m,point)
        m['stamps'].append(dict(layout=self.source_id(name),source=list(box),destination=list(dest),role=role))

    def art_ground(self,m,point):
        request=m['art'][point]
        m['art'][point]=replace(background(request,self.request('RUSTBORO_CITY',1)),secondary=True,
                               preserve_palette_indices=False)

    def terrain(self,m):
        m['theme']=native_theme(m)
        m['art']={};m['blocks']=[];m['footprints']={};m['stamps']=[]
        for raw in m['raw']:
            behavior = raw & 255
            translate_behavior(behavior)
            # Native jump handling overrides collision on a ledge when the
            # direction matches. Solid tiles forbid walking back onto it.
            ledge = behavior in LEDGES and m['theme'] != 'Distortion'
            # The native waterfall callback sends a surfing avatar south;
            # a solid face would prevent descending from the upper pool.
            collision = ledge or bool(raw & 0x8000) and behavior not in BRIDGES | LEDGES | {WATERFALL}
            elevation = 1 if behavior in WATER else 15 if behavior in BRIDGES else 3
            m['blocks'].append((elevation << 12) | (0x400 if collision else 0))
        m['source_floor']=tuple(not block&0xC00 for block in m['blocks'])
        w,h=m['width'],m['height']
        for y in range(h):
            for x in range(w):
                raw=m['raw'][y*w+x];b=raw&255;solid=bool(m['blocks'][y*w+x]&0xC00)
                behavior=self.behaviors[translate_behavior(b).emerald]
                name,n='RUSTBORO_CITY',1
                theme=m['theme']
                if b in WATER:
                    n=0x170 if b!=0x13 else 0x134
                    if b!=0x13:
                        if y and m['raw'][(y-1)*w+x]&255 not in WATER:n=0x12C
                        elif x and m['raw'][y*w+x-1]&255 not in WATER:n=0x11D
                        elif x+1<w and m['raw'][y*w+x+1]&255 not in WATER:n=0x11B
                        elif y+1<h and m['raw'][(y+1)*w+x]&255 not in WATER:n=0x196
                elif theme in ('Cave','Distortion'):
                    name='GRANITE_CAVE_1F';n=0x211 if solid else 0x201
                    if solid:
                        below=y+1<h and not m['blocks'][(y+1)*w+x]&0xC00
                        n=0x219 if below else 0x211
                    if theme=='Distortion':
                        name,n='SKY_PILLAR_TOP',0x234
                        # Platinum's paired edge cells mark gravity changes.
                        # The native traversal treats the pair as level support.
                        if b in LEDGES:behavior=0
                        if solid:
                            # Preserve native two-course platform undersides;
                            # all remaining void is the donor's blank cell.
                            name,n='RUSTBORO_CITY',0
                            if y and not m['blocks'][(y-1)*w+x]&0xC00:name,n='SKY_PILLAR_TOP',0x227
                            elif y>1 and not m['blocks'][(y-2)*w+x]&0xC00:name,n='SKY_PILLAR_TOP',0x22F
                elif not m['outside']:
                    name='RUSTBORO_CITY_HOUSE';n=0x32C if not solid else 0x338
                    if theme=='Office':name,n='RUSTBORO_CITY_DEVON_CORP_1F',0x380 if not solid else 0x201
                    if theme=='Lab':name,n='LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB',0x202 if not solid else 0x208
                    if theme=='Gym':name,n='RUSTBORO_CITY_GYM',0x201 if not solid else 0x222
                    if theme=='League':name,n='EVER_GRANDE_CITY_CHAMPIONS_ROOM',0x313 if not solid else 0x2EA
                elif m['outside'] and (theme=='Snow' or b in SNOW):
                    name,n='RUSTBORO_CITY',0x1EA if solid else SNOW_GROUND
                elif m['header']=='IRON_ISLAND':
                    name,n='GRANITE_CAVE_1F',0x211 if solid else 0x209
                    if solid and y+1<h and not m['blocks'][(y+1)*w+x]&0xC00:n=0x219
                elif theme=='Summit':
                    name,n='SKY_PILLAR_TOP',0x235 if solid else 0x234
                    if solid and y+1<h and not m['blocks'][(y+1)*w+x]&0xC00:n=0x243
                elif b in (2,3):n=0x15 if b==2 else 0xD
                elif b in (0x21,0xA4,0xA5):n=0x121
                elif b in (0x16,0x17,0x1D):n=0x17A
                elif b in (0x38,0x39,0x3B):n={0x38:0xA5,0x39:0xA6,0x3B:0xA7}[b]
                elif b in (0x4B,0x4C):n=0x75
                elif b in BRIDGES:name,n='FORTREE_CITY',0x24E if y%2==0 else 0x24F
                elif solid:
                    n=0x15
                elif theme in ('City','Solar'):n=0x5E
                elif theme=='Marsh':name,n='SAFARI_ZONE_SOUTH',1
                # The common General terrain is allocated before every bank's
                # architecture, giving connected maps identical seam IDs.
                self.cell(m,(x,y),name,n,behavior=behavior,role='wall' if solid else None,
                          primary=name=='RUSTBORO_CITY' and n==0x2BB)
                if theme=='Distortion' and solid and name=='RUSTBORO_CITY' and n==0:
                    m['art'][x,y]=self.black_request()
        if not m['outside'] and m['theme'] in ('Home','Office','Gym','League','Lab'):
            bottom=max((i//w for i,block in enumerate(m['blocks']) if not block&0xC00),default=h-1)
            for y in range(bottom+1,h):
                for x in range(w):
                    self.cell(m,(x,y),'POKEMON_CENTER_1F',0,behavior=0,role='wall',block=0x3400)
                    m['art'][x,y]=self.black_request()
        for point in CLIMB_WALKING_FLOOR.get(m['header'], ()):
            if m['theme']=='Snow':name,n='RUSTBORO_CITY',SNOW_GROUND
            elif m['theme']=='Summit':name,n='SKY_PILLAR_TOP',0x234
            else:name,n='RUSTBORO_CITY',1
            self.cell(m,point,name,n,behavior=0,block=0x3000)
        if m['outside'] and m['header']!='CANALAVE_HARBOR':
            self.facades(m)
            if m['header'] in FLY and m['theme'] in ('City','Marsh','Solar'):
                self.neighborhood(m)
            if m['theme'] not in ('Summit','Harbor'):
                self.trees(m)
        if m['header']=='SUNYSHORE_CITY':self.solar_levels(m)
        if m['header'] in ('FLOAROMA_TOWN','FLOAROMA_MEADOW'):
            for y in range(2,h-2):
                for x in range(2,w-2):
                    p=x,y
                    if ((x+y)%7==0 and m['raw'][y*w+x]==0
                            and p not in m['footprints'] and p not in m['climb_protected']):
                        self.cell(m,p,'RUSTBORO_CITY',4,behavior=0)

    def solar_levels(self,m):
        """Native multi-level bridge cells retain the approaching elevation.

        The six Platinum BRIDGE_START pairs are stair transitions (0), followed
        by a raised landing (4). Lower streets approach the same crossing at 3.
        Native elevation 15 preserves either level and renders the lower player
        behind the Fortree deck, with no encounter surface on the upper lane.
        """
        w,h=m['width'],m['height']
        starts={(i%w,i//w) for i,r in enumerate(m['raw']) if r&255==0x70}
        for x,y in starts:
            at=y*w+x;m['blocks'][at]=0
            m['footprints'].pop((x,y),None)
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                a,b=x+dx,y+dy
                if 0<=a<w and 0<=b<h and m['raw'][b*w+a]&255 in (0x71,0x73):
                    m['blocks'][b*w+a]=0x4000

    def neighborhood(self,m):
        """Complete native masonry buildings fill the donor's occupied plots.

        DS scenery buildings without WarpEvents still have collision footprints.
        Their doors remain architectural details, with solid final collision.
        Seven-cell edge margins retain the shared native terrain bank.
        """
        w,h=m['width'],m['height']
        occupied=m['climb_protected']|{(x,y) for stamp in m['stamps'] for y in range(stamp['destination'][1],stamp['destination'][1]+stamp['source'][3])
                                       for x in range(stamp['destination'][0],stamp['destination'][0]+stamp['source'][2])}
        for y in range(7,h-11):
            for x in range(7,w-11):
                points={(xx,yy) for yy in range(y,y+5) for xx in range(x,x+5)}
                if points&occupied or any(not m['raw'][yy*w+xx]&0x8000 or m['raw'][yy*w+xx]&255 for xx,yy in points):continue
                self.stamp(m,'RUSTBORO_CITY',(31,15,5,5),(x,y),role='facade')
                occupied.update(points)

    def trees(self,m):
        """Fill solid vegetation plots with complete canopies and trunk courses."""
        w,h=m['width'],m['height']
        portals={project(m,event) for event in m['source_events']['warp_events']}
        available={(x,y) for (x,y),req in m['art'].items()
                   if req.layout is self.layout('RUSTBORO_CITY') and req.metatile_id in (0x15,0x1EA)
                   and m['blocks'][y*w+x]&0xC00 and (x,y) not in portals and (x,y) not in m['climb_protected']}
        for y in range(h-1):
            for x in range(w-1):
                points={(x,y),(x+1,y),(x,y+1),(x+1,y+1)}
                if not points<=available:continue
                for dy,row in enumerate(TREE):
                    for dx,n in enumerate(row):
                        p=x+dx,y+dy
                        self.cell(m,p,'RUSTBORO_CITY',n,behavior=0,role='wall')
                        if m['theme']=='Snow':m['art'][p]=self.snow_tree(n)
                available.difference_update(points)

    @cache
    def snow_tree(self,number):
        """Give native canopy pixels a single frosted palette."""
        layout=self.layout('RUSTBORO_CITY')
        cell=layout.metatile(number)
        palette=((0,0,0),(41,58,74),(66,91,107),(91,124,132),(148,173,181),
                 (181,206,214),(214,231,239),(239,247,255))+((0,0,0),)*8
        pixels=[]
        for ref in cell.tiles:
            _,bits,colors=layout.tile(ref)
            # Keep layer transparency and the original tile's shading order.
            pixels.append(bytes(0 if i==0 else 1+min(6,sum(colors[i])//100) for i in bits))
        bank=NativeBank(layout.primary.source,tuple(pixels),{6:palette},
                        (replace(cell,tiles=tuple(replace(ref,tile=512+i,palette=6) for i,ref in enumerate(cell.tiles))),))
        return DonorCell(NativeLayout(1,1,(512,),layout.primary,bank,False),512,True,0)

    def compact_frontage(self,width):
        """Use the native house edges and door with one fewer repeated course."""
        name=f'LAYOUT_SINNOH_COMPACT_FRONTAGE_{width}'
        if name not in self.layouts:
            layout=self.layout('RUSTBORO_CITY')
            columns=(0,1,2,4) if width==4 else range(5)
            cells=tuple(layout.block_at(31+x,15+y) for y in (0,1,2,4) for x in columns)
            self.layouts[name]=replace(layout,width=width,height=4,blocks=cells)
        return name

    def summit(self,m):
        """Use symmetrical stone columns on available plots around the terrace."""
        layout='SEVEN_ISLAND_TANOBY_RUINS_DILFORD_CHAMBER'
        for left,y in ((28,35),(29,40),(24,45)):
            for x in (left,64-left):
                if {(x,y),(x,y+1)} & m['climb_protected']:
                    continue
                for dy,n in enumerate((0x286,0x28D)):
                    p=x,y+dy
                    if not m['blocks'][(y+dy)*m['width']+x]&0xC00:
                        raise ValueError(f"{m['header']}: summit column at {p} covers a walking cell")
                    self.cell(m,p,layout,n,behavior=0,role='wall')

    def facades(self,m):
        """Attach complete donor frontages to physical source door anchors."""
        entries=m['source_events']['warp_events']
        portals={project(m,e) for e in entries}
        occupied=set(m['climb_protected'])
        used=set()
        for e in entries:
            dest=e['dest_header_id'].removeprefix('MAP_HEADER_')
            if dest not in self.active_headers:continue
            x,y=project(m,e)
            if (x,y) in used:continue
            used.add((x,y))
            if any(s in dest for s in ('CAVE','CORONET','MINE','RUINS','CAVERN','VICTORY_ROAD')):continue
            if 'IRON_ISLAND' in dest and dest!='IRON_ISLAND_HOUSE':continue
            if any(s in dest for s in ('LAKE','FOREST','PATH','ROUTE_')) and not any(s in dest for s in ('HOUSE','GATE','TOWER')):continue
            if 'POKECENTER' in dest:box=(15,35,4,4);anchor=(1,3)
            elif 'MART' in dest:box=(15,42,4,4);anchor=(1,3)
            elif 'GYM' in dest:box=(24,15,6,5);anchor=(3,4)
            elif any(s in dest for s in ('GALACTIC','POKETCH','TV','LIBRARY','STORE','LAB')):box=(7,7,10,9);anchor=(5,8)
            else:box=(31,15,5,5);anchor=(2,4)
            layout='RUSTBORO_CITY'
            if m['theme'].startswith('Village'):
                if 'LAB' in dest:layout='PALLET_TOWN';box=(13,9,7,5);anchor=(3,4)
                elif not any(s in dest for s in ('POKECENTER','MART')):
                    layout='PALLET_TOWN';box=(5,3,5,5);anchor=(1,4)
            choices=[(layout,box,anchor)]
            if any(s in dest for s in ('POKETCH','GALACTIC','STORE','LAB','HOUSE')):
                choices.extend((self.compact_frontage(w),(0,0,w,4),(2,3)) for w in (5,4))
            for layout,box,anchor in choices:
                dx,dy=x-anchor[0],y-anchor[1]
                if min(dx,dy)<0 or dx+box[2]>m['width'] or dy+box[3]>m['height']:continue
                points={(a,b) for b in range(dy,dy+box[3]) for a in range(dx,dx+box[2])}
                if occupied&points or (portals-{(x,y)})&points:continue
                if any(not m['blocks'][b*m['width']+a]&0xC00 or
                       m['raw'][b*m['width']+a]&255 in WATER for a,b in points-{(x,y)}):continue
                self.stamp(m,layout,box,(dx,dy),role='facade',door=(x,y))
                occupied.update(points)
                break

    def portal(self,m,w,*,excluded=False):
        p=w['x'],w['y'];at=p[1]*m['width']+p[0]
        if excluded:
            # Seal the aperture with the native wall/tree course. No retained
            # source warp behavior can trigger without an emitted WarpEvent.
            if m['fields'].get('mapType')=='MAP_TYPE_TOWN_CITY':
                name,n='RUSTBORO_CITY',0x231
            else:
                name,n=('RUSTBORO_CITY',0x79) if m['outside'] else ('RUSTBORO_CITY_HOUSE',0x209)
            self.cell(m,p,name,n,behavior=0,role='wall',block=0x3400)
        else:
            if 'legacy_metadata' in m and m['theme'] in ('Center','CenterUpper','Mart'):
                name='MART' if m['theme']=='Mart' else 'POKEMON_CENTER_2F' if m['theme']=='CenterUpper' else 'POKEMON_CENTER_1F'
                point=(3,7) if m['theme']=='Mart' else (1,6) if 'CENTER' in w['dest_map'] else (6,8)
                n=self.layout(name).block_at(*point)&1023
                self.cell(m,p,name,n,behavior=self.behaviors['MB_NON_ANIMATED_DOOR'],role='door',block=0x3000)
            elif m['outside'] or m['theme']=='Elevator' or 'center_portals' in m or 'service_portals' in m:
                # Preserve the frontage's actual door, replacing its behavior
                # only. Cave/outdoor gates get native stair/landing art.
                current=m['art'][p]
                footprint=m['footprints'].get(p)
                if m['header']=='IRON_ISLAND' and w['dest_map']!='MAP_SINNOH_IRON_ISLAND_HOUSE':
                    self.cell(m,p,'GRANITE_CAVE_1F',0x20C,behavior=self.behaviors['MB_NON_ANIMATED_DOOR'],
                              role='door',block=0x3000)
                elif m['outside'] and footprint is not None and footprint.role=='wall':
                    # A DS entrance can sit in a blocked source cell. Replace
                    # the art as well as collision; never open a tree or cliff.
                    name,n=('SLATEPORT_CITY',0x202) if m['theme']=='Harbor' else ('RUSTBORO_CITY',0x5E)
                    self.cell(m,p,name,n,behavior=self.behaviors['MB_NON_ANIMATED_DOOR'],role='door',block=0x3000)
                else:
                    name=(footprint.donor_layout if footprint is not None else
                          next(k for k,v in self.layouts.items() if v is current.layout))
                    n=footprint.donor_cells[0] if footprint is not None else current.metatile_id
                    m['art'][p]=replace(current,behavior=self.behaviors['MB_NON_ANIMATED_DOOR'])
                    m['blocks'][at]=0x3000
                    m['footprints'][p]=Footprint('door',(p,),name,(n,),3)
            else:
                name,n=('GRANITE_CAVE_1F',0x23F) if m['theme']=='Cave' else ('SKY_PILLAR_1F',0x244) if m['theme']=='Distortion' else ('LITTLEROOT_TOWN_BRENDANS_HOUSE_2F',0x211)
                self.cell(m,p,name,n,
                          behavior=self.behaviors['MB_NON_ANIMATED_DOOR'],role='door',block=0x3000)
            w['elevation']=0

    @staticmethod
    def allocate_native_palette(request, primary_palettes):
        """Reindex static native pixels exactly into the frozen seven-bank plan."""
        if not request.secondary or request.animated_tiles:
            return request
        layout=request.layout; original=layout.metatile(request.metatile_id)
        palettes=tuple(primary_palettes)+MAINLAND_PALETTES
        pixels=[];refs=[]
        for ref in original.tiles:
            _,bits,source=layout.tile(ref)
            needed={source[i] for i in bits if i}
            target=next((p for p in palettes if needed <= set(p[1:])),None)
            if target is None:
                raise ValueError(f'Native RGB palette plan does not cover {layout.primary.source}: {needed}')
            indexes={color:i for i,color in enumerate(target) if i}
            encoded=bytes(indexes[source[i]] if i else 0 for i in bits)
            if any((source[a] if a else None)!=(target[b] if b else None) for a,b in zip(bits,encoded)):
                raise ValueError('Lossless native palette reindex changed a pixel')
            pixels.append(encoded)
            refs.append(replace(ref,tile=len(pixels)-1,palette=palettes.index(target)))
        bank=NativeBank(layout.primary.source,tuple(pixels),dict(enumerate(palettes)),
                        (replace(original,tiles=tuple(refs)),))
        # Up to thirteen palettes are addressed by both native banks. Pixels
        # remain below 512; no source art, flip or layer is discarded.
        synthetic=NativeLayout(1,1,(0,),bank,bank,False)
        return replace(request,layout=synthetic,metatile_id=0,preserve_palette_indices=True)

    def compile(self,maps):
        """Pool complete biome banks, and store a shared primary bank once."""
        for m in maps:
            for p,r in m['art'].items():
                if not r.secondary and '/primary/general/' in str(r.layout.primary.source):
                    key=id(r.layout),r.metatile_id,r.behavior
                    if key not in self.prefix_keys:self.prefix_keys[key]=len(self.prefix);self.prefix.append(r)
        # All callbacks use General's fixed DMA ranges. Initial upload data for
        # every reserved slot is read from the native General graphics sheet.
        general=self.layout('RUSTBORO_CITY')
        initial={i:general.primary.pixels[i] for i in ANIMATED}
        bank_cache={}
        def family(m):
            return 'Mainland' if m['outside'] and m['theme'] not in ('Snow','Summit','Harbor') else m['theme']
        self.palette_policy={}
        for theme in sorted({family(m) for m in maps}):
            selected=[m for m in maps if family(m)==theme]
            requests=[];keys={};locations=[]
            for m in selected:
                for y in range(m['height']):
                    for x in range(m['width']):
                        r=m['art'][x,y];key=id(r.layout),r.metatile_id,r.behavior,r.secondary
                        if key not in keys:keys[key]=len(requests);requests.append(r)
                        locations.append((m,y*m['width']+x,keys[key]))
                if not m['outside']:
                    native_general=all(r.secondary or '/primary/general/' in str(r.layout.primary.source)
                                       for r in m['art'].values())
                    r=self.black_request() if native_general else self.request('POKEMON_CENTER_1F',0,0)
                    key=id(r.layout),r.metatile_id,r.behavior,r.secondary
                    if key not in keys:keys[key]=len(requests);requests.append(r)
                    locations.append((m,None,keys[key]))
            general=all(r.secondary or '/primary/general/' in str(r.layout.primary.source) for r in requests)
            prefix=self.prefix if general else []
            # FireRed façades use several partly occupied palettes. Lossless
            # color-index packing combines those sparse palettes; Emerald's
            # live animation indices and shared General prefix stay fixed.
            requests=[replace(r,preserve_palette_indices=False) if r.layout.frlg and not r.animated_tiles else r
                      for r in requests]
            if theme=='Mainland':
                primary_palettes=sorted({r.layout.tile(ref)[2] for r in prefix
                                         for ref in r.layout.metatile(r.metatile_id).tiles
                                         if any(r.layout.tile(ref)[1])})
                requests=[self.allocate_native_palette(r,primary_palettes) for r in requests]
            try:
                output=compile_assembly([self.encounter_request(r) for r in (*prefix,*requests)],prefix_count=len(prefix),
                                         animation_ranges=GENERAL_ANIMATION_RANGES if general else (),
                                         initial_animation_tiles=initial if general else {})
            except ValueError as exc:
                raise ValueError(f'Sinnoh {theme} native bank: {exc}') from exc
            else:self.palette_policy[theme]='native RGB colors; lossless palette-index packing'
            symbols=[]
            for role,encoded in (('primary',output.primary),('secondary',output.secondary)):
                key=hashlib.sha256(b''.join(data for _,data in sorted(encoded.files.items()))).hexdigest()
                if key not in bank_cache:
                    symbol,budget=write_bank(self.tree,role,'M4Sinnoh'+theme,encoded,
                                            'InitTilesetAnim_General' if role=='primary' and general else 'NULL')
                    bank_cache[key]=symbol;self.budgets[symbol]=budget
                symbols.append('gTileset_'+bank_cache[key])
            for m,at,index in locations:
                if at is None:m['border']=0x3400|output.cell_ids[len(prefix)+index]
                else:m['blocks'][at]=replace_metatile_id(m['blocks'][at],output.cell_ids[len(prefix)+index])
                m['tilesets']=symbols
            for m in selected:
                if m['outside']:m['border']=m['blocks'][0]|0x400
                validate_geometry(m['width'],m['height'],m['blocks'],m['footprints'].values(),source=Path(__file__).read_text())
        return self.budgets


def initialize_legacy(tree,donor,maps,art):
    """Keep old physical anchors and local IDs while replacing all fourteen banks."""
    legacy,_=m3.prepare_sinnoh(donor,retire_sinnoh_pier=True)
    semantic=(0,2,3,0x10,0x15,0x21,8,0,0x69,0x69,0x38,0x39,0x3B,0)
    by_header={m['header']:m for m in maps}
    for old in legacy:
        m=by_header[old['source'].removeprefix('MAP_HEADER_')]
        metadata=read(tree/'data/maps'/m['name']/'map.json')
        m.update(legacy_metadata=metadata,width=old['width'],height=old['height'],
                 outside=old['name'] in sinnoh.EXTERIORS,
                 raw=[semantic[b&1023]|(0x8000 if b&0xC00 else 0) for b in old['blocks']],
                 legacy_warps=old['warps'],old=old)
        art.terrain(m)
        if m['outside']:continue
        theme=old['theme']
        layout={'Home':'LITTLEROOT_TOWN_BRENDANS_HOUSE_2F','Center':'POKEMON_CENTER_1F',
                'Link':'POKEMON_CENTER_2F','Mart':'MART','Lab':'LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB'}[theme]
        # Original M3 fixtures already used whole native metatile courses. The
        # runtime pass retains those pixels without its generated art canvases.
        for y in range(m['height']):
            for x in range(m['width']):
                p=x,y;b=old['blocks'][y*m['width']+x]
                if p in old['fixtures']:
                    art.cell(m,p,layout,old['fixtures'][p],behavior=0x80 if p in {'Center':{(8,8)},'Link':{(4,7),(8,7),(12,7)},'Mart':{(3,6)}}.get(theme,set()) else 0,
                             role='wall',block=0x3400)
                elif p in old['floor']:
                    art.cell(m,p,layout,0x201 if theme in ('Home','Mart') else 0x202,behavior=0,block=0x3000)
                elif not (1<=x<m['width']-1 and old['wall_y']<=y<=old['wall_y']+1):
                    art.cell(m,p,layout,0,behavior=0,role='wall',block=0x3400)
        m['theme']={'Link':'CenterUpper'}.get(theme,theme)


def initialize_centers(maps,art):
    for m in maps:
        if m['theme'] not in ('Center','CenterUpper'):continue
        upper=m['theme']=='CenterUpper'
        if 'legacy_metadata' in m:
            m['remodeled_layout']='LAYOUT_'+constant(m['name'])+'_NATIVE'
        layout='POKEMON_CENTER_2F' if upper else 'POKEMON_CENTER_1F'
        l=art.layout(layout)
        # One solid black row below the native exit mat prevents an interior
        # wall from becoming a walkable continuation under the screen edge.
        m.update(width=l.width,height=l.height+1,blocks=[0x3400]*(l.width*(l.height+1)),art={},footprints={})
        art.stamp(m,layout,(0,0,l.width,l.height),(0,0),role='service_room')
        for x in range(l.width):art.cell(m,(x,l.height),layout,0,behavior=0,role='wall',block=0x3400)
        if upper:
            # Native online door hardware remains visible but solid; there is
            # no Union/trade warp, receptionist script or hidden return.
            for x in (5,9):art.cell(m,(x,1),layout,0x20B,behavior=0,role='wall',block=0x3400)
        m['center_portals']={}
        for i,e in enumerate(m['source_events']['warp_events']):
            dest=e['dest_header_id']
            if 'POKECENTER_' in dest:
                m['center_portals'][i]=(1,6)
            elif not upper:
                # The single Sandgem exit uses the native left door mat.
                m['center_portals'][i]=(6 if 'remodeled_layout' in m else 6+(i%2),8)


def initialize_elevators(maps,art):
    for m in maps:
        if m['header'] not in ELEVATORS:continue
        layout=art.layout('SILPH_CO_ELEVATOR')
        m.update(width=layout.width,height=layout.height+1,blocks=[0x3400]*(layout.width*(layout.height+1)),art={},footprints={})
        art.stamp(m,'SILPH_CO_ELEVATOR',(0,0,layout.width,layout.height),(0,0),role='lift_room')
        for x in range(layout.width):art.cell(m,(x,layout.height),'SILPH_CO_ELEVATOR',0,behavior=0,role='wall',block=0x3400)
        m['elevator_portals']={i:(2,5) for i in range(len(m['source_events']['warp_events']))}
        m['bgs']=[dict(type='sign',x=0,y=2,elevation=0,player_facing_dir='BG_EVENT_PLAYER_FACING_ANY',
                       script=m['name']+'_MapScripts_Choose')]


def initialize_shops(maps,art):
    for m in maps:
        if m['theme']!='Mart' or 'legacy_metadata' in m:continue
        layout=art.layout('MART')
        m.update(width=layout.width,height=layout.height+1,blocks=[0x3400]*(layout.width*(layout.height+1)),art={},footprints={})
        art.stamp(m,'MART',(0,0,layout.width,layout.height),(0,0),role='shop_room')
        for x in range(layout.width):art.cell(m,(x,layout.height),'MART',0,behavior=0,role='wall',block=0x3400)
        m['service_portals']={i:(3+i%2,7) for i in range(len(m['source_events']['warp_events']))}


def build_warps(maps,art):
    by_header={m['header']:m for m in maps};indices={};excluded=[]
    for m in maps:
        candidates=defaultdict(list)
        m['state_portals']=[]
        old_by_index={w['source_index']:w for w in m.get('legacy_warps',[])}
        for i,e in enumerate(m['source_events']['warp_events']):
            dest=e['dest_header_id'].removeprefix('MAP_HEADER_')
            if 'elevator_portals' in m:p=m['elevator_portals'][i]
            elif 'service_portals' in m:p=m['service_portals'][i]
            elif 'center_portals' in m and i in m['center_portals']:p=m['center_portals'][i]
            elif 'center_portals' in m:p=(5 if i%2 else 9,1)
            elif i in old_by_index:p=old_by_index[i]['x'],old_by_index[i]['y']
            else:p=project(m,e)
            if dest not in by_header and dest!='DYNAMIC':
                excluded.append(dict(map=m['id'],source_index=i,destination=dest,point=p))
                m['excluded'].append(p)
                continue
            candidates[p].append((i,dest,e['dest_warp_id']))
        # The unused side doors in Platinum's Hearthome Gym intro sit
        # behind the room's boundary. Put each doorway on its corridor.
        if m['header']=='HEARTHOME_CITY_GYM_ENTRANCE_ROOM':
            positions={(11,7):(9,5),(12,7):(10,5)}
            candidates={positions.get(p,p):entries for p,entries in candidates.items()}
        for p,entries in candidates.items():
            index=len(m['warps'])
            for i,_,_ in entries:indices[m['header'],i]=index
            if len(entries)>1:
                # The reverse warps for both physical destinations land at the
                # same canonical index. Only the normal WarpEvent is emitted.
                flag,normal,crisis,_=STATE_PORTALS.get(m['header'],(None,None,None,None))
                choices={dest:(i,target) for i,dest,target in entries}
                if len(entries)!=2 or set(choices)!={normal,crisis}:
                    raise ValueError(f"{m['header']}: competing static warps at {p}: {entries}")
                i,target=choices[normal]
                alternate,landing=choices[crisis]
                m['state_portals'].append(dict(index=index,point=p,flag=flag,dest_map=by_header[crisis]['id'],
                                               dest_warp_id=landing,source_index=alternate))
                dest=normal
            else:
                i,dest,target=entries[0]
            m['warps'].append(dict(x=p[0],y=p[1],elevation=0,dest_map='MAP_DYNAMIC' if dest=='DYNAMIC' else by_header[dest]['id'],
                                   dest_warp_id=str(target),source_index=i))
        expected=STATE_PORTALS.get(m['header'],(None,None,None,0))[3]
        if len(m['state_portals'])!=expected:
            raise ValueError(f"{m['header']}: expected {expected} state-routed portals")
    headers={m['id']:m['header'] for m in maps}
    for m in maps:
        active={(w['x'],w['y']) for w in m['warps']}
        for p in set(m['excluded'])-active:art.portal(m,dict(x=p[0],y=p[1]),excluded=True)
        for route in m['state_portals']:
            route['dest_warp_id']=indices[headers[route['dest_map']],route['dest_warp_id']]
        for w in m['warps']:
            e=m['source_events']['warp_events'][w['source_index']]
            dest=e['dest_header_id'].removeprefix('MAP_HEADER_')
            if dest=='DYNAMIC':
                if m['header'] not in ELEVATORS:raise ValueError('Unowned dynamic Sinnoh warp')
                w['dest_warp_id']='255'
            else:
                key=dest,e['dest_warp_id']
                if key not in indices:raise ValueError(f"{m['header']}: filtered target landing {key}")
                w['dest_warp_id']=str(indices[key])
            # Native reciprocal Center escalators keep their exact source
            # stairs/art/elevation; other apertures use standing door behavior.
            if 'center_portals' in m and (w['x'],w['y'])==(1,6):
                w['elevation']=4
                m['footprints'].pop((1,6),None)
            else:art.portal(m,w)
    if len(excluded)!=74:raise ValueError(f'Expected 74 excluded source warps, got {len(excluded)}')
    return excluded


def connect(a,b,pa,pb,art):
    ia,ib=len(a['warps']),len(b['warps'])
    for m,dest,p,i in ((a,b,pa,ib),(b,a,pb,ia)):
        w=dict(x=p[0],y=p[1],elevation=0,dest_map=dest['id'],dest_warp_id=str(i))
        m['warps'].append(w);art.portal(m,w)


def add_connections(maps):
    """Only join matrix boundaries containing a genuinely open pair of cells."""
    outside=[m for m in maps if m['outside'] and m.get('matrix')]
    for a in outside:
        ax,ay=a['origin'];aw,ah=a['width'],a['height']
        for b in outside:
            if a is b or a['matrix']!=b['matrix']:continue
            bx,by=b['origin'];bw,bh=b['width'],b['height']
            direction=None;pairs=[]
            if ax+aw==bx or bx+bw==ax:
                direction='right' if ax+aw==bx else 'left';offset=by-ay
                pairs=[((aw-1 if direction=='right' else 0,y-ay),(0 if direction=='right' else bw-1,y-by)) for y in range(max(ay,by),min(ay+ah,by+bh))]
            elif ay+ah==by or by+bh==ay:
                direction='down' if ay+ah==by else 'up';offset=bx-ax
                pairs=[((x-ax,ah-1 if direction=='down' else 0),(x-bx,0 if direction=='down' else bh-1)) for x in range(max(ax,bx),min(ax+aw,bx+bw))]
            if direction and any(not a['blocks'][p[1]*aw+p[0]]&0xC00 and not b['blocks'][q[1]*bw+q[0]]&0xC00 for p,q in pairs):
                a['connections'].append(dict(map=b['id'],direction=direction,offset=offset))
    # The retained opening has the lake's separate DS matrix and original
    # authored two-wide gate corridor, already qualified by the M3 release.
    by_header={m['header']:m for m in maps}
    for h in ('LAKE_VERITY','VERITY_LAKEFRONT'):
        m=by_header[h]
        for c in m.get('legacy_metadata',{}).get('connections') or []:
            if c not in m['connections']:m['connections'].append(c)


def seal_excluded_boundaries(maps,donor,art):
    excluded={r['header'] for r in sinnoh_m4.ledger()['excluded_headers']}
    matrices={};seals=[];by={m['id']:m for m in maps};protected=defaultdict(set)
    # Native connections can deliberately project a route across a DS matrix
    # boundary (notably the retained two-wide Verity gate). Protect only paired
    # open cells whose actual runtime destination is another in-scope header.
    for m in maps:
        w,h=m['width'],m['height']
        for connection in m['connections']:
            target=by[connection['map']];tw,th=target['width'],target['height'];offset=connection['offset'];direction=connection['direction']
            for value in range(w if direction in ('up','down') else h):
                x,y,tx,ty={'up':(value,0,value-offset,th-1),'down':(value,h-1,value-offset,0),
                            'left':(0,value,tw-1,value-offset),'right':(w-1,value,0,value-offset)}[direction]
                if 0<=tx<tw and 0<=ty<th and not (m['blocks'][y*w+x]|target['blocks'][ty*tw+tx])&0xC00:
                    protected[m['id']].add((x,y))
    for m in maps:
        if not m['outside'] or not m.get('matrix'):continue
        key=m['matrix']
        if key not in matrices:matrices[key]=read(donor/'res/field/matrices'/(key+'.json'))
        matrix=matrices[key];headers=matrix['headers']
        if not headers:continue
        w,h=m['width'],m['height'];ox,oy=m['origin']
        active={(e['x'],e['y']) for e in m['warps']}
        edges=[(x,0,0,-1) for x in range(w)]+[(x,h-1,0,1) for x in range(w)]
        edges += [(0,y,-1,0) for y in range(h)]+[(w-1,y,1,0) for y in range(h)]
        for x,y,dx,dy in edges:
            a,b=(ox+x+dx)//32,(oy+y+dy)//32
            if not (0<=b<len(headers) and 0<=a<len(headers[b])):continue
            neighbor=headers[b][a].removeprefix('MAP_HEADER_')
            if neighbor not in excluded or (x,y) in active|protected[m['id']] or m['blocks'][y*w+x]&0xC00:continue
            art.cell(m,(x,y),'RUSTBORO_CITY',0x79,behavior=0,role='wall',block=0x3400)
            seals.append(dict(map=m['id'],excluded_header=neighbor,point=(x,y)))
    return seals


def reachable_floor(m,preferred,*,occupied=()):
    px,py=preferred;w=m['width'];taken=set(occupied)
    candidates=[(i%w,i//w) for i,b in enumerate(m['blocks']) if not b&0xC00 and b>>12==3 and
                (i%w,i//w) not in taken and 0<i%w<min(w-1,128) and 0<i//w<min(m['height']-1,128)]
    if not candidates:raise ValueError('No safe floor on '+m['header'])
    return min(candidates,key=lambda p:(abs(p[0]-px)+abs(p[1]-py),p))


def install_harbor(maps,art):
    by={m['header']:m for m in maps};harbor=by['CANALAVE_HARBOR'];city=by['CANALAVE_CITY'];island=by['IRON_ISLAND']
    # Complete native Slateport quay and deck assemblies form the regional
    # terminal. The local Iron Island boat uses an independent script/landing.
    art.stamp(harbor,'SLATEPORT_CITY',(24,29,12,11),(4,2),role='quay')
    for y in range(13,25):
        art.stamp(harbor,'SLATEPORT_CITY',(27,34,4,1),(8,y),role='quay')
    if art.firered is not None:
        from .kanto_runtime_maps import stamp_ship
        ship,_=stamp_ship(art.firered,art.firered.runtime_layout('LAYOUT_SSANNE_EXTERIOR'))
        general=art.layout('RUSTBORO_CITY');cells=[];pixels=[];palettes={};occupied=[]
        for y in range(4):
            for x in range(9):
                cell=ship.metatile(ship.block_at(28+x,14+y)&1023);refs=[];opaque=False
                for ref in cell.tiles[4:]:
                    _,bits,colors=ship.tile(ref);opaque|=any(bits)
                    palette=next((i for i,p in palettes.items() if p==colors),6+len(palettes))
                    palettes[palette]=colors
                    refs.append(replace(ref,tile=512+len(pixels),palette=palette));pixels.append(bits)
                occupied.append(opaque)
                cells.append(Metatile(general.metatile(0x170).tiles[:4]+tuple(refs),0,1))
        bank=NativeBank(Path('native-firered-ss-anne'),tuple(pixels),palettes,tuple(cells))
        name='LAYOUT_HORIZON_CANALAVE_SHIP'
        art.layouts[name]=NativeLayout(9,4,tuple(512+i for i in range(36)),general.primary,bank,False)
        art.stamp(harbor,name,(0,0,9,4),(20,18),role='facade',door=(24,18))
        for i,opaque in enumerate(occupied):
            p=20+i%9,18+i//9
            if p==(24,18):continue
            if opaque:
                footprint=harbor['footprints'][p]
                harbor['footprints'][p]=replace(footprint,role='ship_hull')
            else:art.cell(harbor,p,'RUSTBORO_CITY',0x170,behavior=art.behaviors['MB_OCEAN_WATER'],block=0x1000)
        for y in (16,17):
            for x in range(8,26):art.cell(harbor,(x,y),'SLATEPORT_CITY',0x202,behavior=0,role='gangway',block=0x3000)
        art.cell(harbor,(24,18),'SLATEPORT_CITY',0x202,behavior=0,role='gangway',block=0x3000)
        harbor['stamps'][-1].update(role='ship',sprite='graphics/object_events/pics/misc/ss_anne.png',source_game='FireRed')
        for y in range(12,16):
            art.cell(harbor,(12,y),'SLATEPORT_CITY',0x202,behavior=0,role='gangway',block=0x3000)
    citypoint=reachable_floor(city,(45-city['origin'][0],750-city['origin'][1]),occupied={(w['x'],w['y']) for w in city['warps']})
    connect(city,harbor,citypoint,(10,4),art)
    # Freeze the D023 arrival/attendant anchors separately from the city exit.
    quay_cells=((10,5),(11,5),*((12,y) for y in range(5,11)),
                (10,9),(9,10),(10,10),(11,10),(10,11),(11,11),(10,12))
    for p in quay_cells:
        art.cell(harbor,p,'SLATEPORT_CITY',0x202,behavior=0,block=0x3000)
    harbor['objects']=[m3.object_event(10,9,'SAILOR','HorizonM3_Pier')]
    regional_arrival=(10,10)
    quay=floor_component(harbor['width'],harbor['height'],harbor['blocks'],regional_arrival,
                         occupied={(o['x'],o['y']) for o in harbor['objects']},elevations={3})
    if (10,4) not in quay:raise ValueError('Regional ferry arrival cannot walk to the city exit')
    city['boat_landing']=(10,47)
    city['boat_attendant']=(10,48)
    p=reachable_floor(island,(island['width']//2,island['height']-5),occupied={(w['x'],w['y']) for w in island['warps']})
    island['boat_landing']=p
    island['objects'].append(m3.object_event(p[0]-1,p[1],'SAILOR','HorizonSinnoh_CanalaveBoat'))
    return dict(city=citypoint,harbor=(10,4),regional_arrival=regional_arrival,
                local_city=city['boat_landing'],local_island=p)


def install_distortion(maps,donor,art):
    by={m['header']:m for m in maps}
    text=(donor/'src/overlay009/ov9_02249960.c').read_text()
    chain=re.findall(r'\.currID = MAP_HEADER_(DISTORTION_WORLD_\w+),\s*\.nextID = MAP_HEADER_(DISTORTION_WORLD_\w+)',text)
    if len(chain)!=7:raise ValueError('Distortion overlay connection chain changed')
    supports={}
    for m in maps:
        if m['theme']!='Distortion':continue
        remaining={(i%m['width'],i//m['width']) for i,b in enumerate(m['blocks']) if not b&0xC00 and b>>12 in (0,3)}
        components=[]
        while remaining:
            first=min(remaining);remaining.remove(first);component={first};queue=deque([first])
            while queue:
                x,y=queue.popleft()
                for p in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                    if p in remaining:remaining.remove(p);component.add(p);queue.append(p)
            components.append(component)
        supports[m['header']]=max(components,key=lambda c:(len(c),min(c)))
    def landing(m,preferred):
        occupied={(w['x'],w['y']) for w in m['warps']}
        if m['header'] not in supports:return reachable_floor(m,preferred,occupied=occupied)
        choices=supports[m['header']]-occupied
        return min(choices,key=lambda p:(abs(p[0]-preferred[0])+abs(p[1]-preferred[1]),p))
    for m in maps:
        if m['header'] not in supports:continue
        for portal in m['warps']:
            old=portal['x'],portal['y']
            if old in supports[m['header']]:continue
            point=landing(m,old)
            art.cell(m,old,'RUSTBORO_CITY',0,behavior=0,role='wall',block=0x3400)
            m['art'][old]=art.black_request()
            portal.update(x=point[0],y=point[1]);art.portal(m,portal)
            m.setdefault('portal_relocations',[]).append(dict(source=old,destination=point,reason='native connected support surface'))
    bindings=[]
    for a,b in chain+ [('DISTORTION_WORLD_B7F','DISTORTION_WORLD_GIRATINA_ROOM')]:
        left,right=by[a],by[b]
        # Floor landings are chosen from the donor's actual support surfaces,
        # with distinct return nodes. Puzzle acceptance remains closed in C.
        pa=landing(left,(left['width']-8,left['height']//2))
        pb=landing(right,(8,right['height']//2))
        connect(left,right,pa,pb,art);bindings.append(dict(source=a,destination=b,source_point=pa,destination_point=pb))
    # Donor scripts own the summit entry and final spring exit. Register their
    # paired native landings explicitly without importing any story bytecode.
    for a,b in (('SPEAR_PILLAR_DISTORTED','DISTORTION_WORLD_1F'),('DISTORTION_WORLD_GIRATINA_ROOM','SENDOFF_SPRING')):
        l,r=by[a],by[b]
        # Leave a platform tile between the paired Giratina Room exits.
        left=(15,20) if a=='DISTORTION_WORLD_GIRATINA_ROOM' else landing(l,(l['width']//2,l['height']//2))
        connect(l,r,left,landing(r,(r['width']//2,r['height']//2)),art)
    return bindings


def bind_portal_behaviors(maps):
    """Match the engine's arrival callback to each finished aperture."""
    by_id={m['id']:m for m in maps}
    standing=defaultdict(set)
    for m in maps:
        if m['theme']=='Distortion' or m['header']=='SPEAR_PILLAR_DISTORTED':
            standing[m['id']].update((w['x'],w['y']) for w in m['warps'])
        for route in m['state_portals']:
            standing[m['id']].add(route['point'])
            for dest in (m['warps'][route['index']],route):
                landing=by_id[dest['dest_map']]['warps'][int(dest['dest_warp_id'])]
                standing[dest['dest_map']].add((landing['x'],landing['y']))
    for m in maps:
        portal_points={warp_point(w) for w in m['warps']}
        surface=portal_floor(m)
        for point in portal_points:
            behavior=cell_behavior(m,point)
            south=arrival_tile(point,DOOR,DOOR)
            if behavior==DOOR and (not m['outside'] or point in standing[m['id']]
                                  or not surface.safe_arrival(point,south)):
                # An interior south-facing mat accepts Down from its own tile.
                # Other standing apertures (stairs, caves and story gates)
                # trigger when stepped on. Both keep control at the WarpEvent.
                x,y=point
                mat=(not m['outside'] and m['theme'] not in ('Cave','Distortion','Elevator')
                     and 'legacy_metadata' not in m
                     and (y==m['height']-2 if 'center_portals' in m or 'service_portals' in m
                          else m['raw'][y*m['width']+x]&255 in (0x65,0x6F))
                     and (x,y-1) in surface.approach(point) and south not in surface.approach(point))
                m['art'][point]=replace(m['art'][point],behavior=SOUTH_ARROW if mat else LADDER)


def cell_behavior(m, point):
    cell=m['art'][point]
    return cell.behavior if cell.behavior is not None else cell.layout.metatile(cell.metatile_id).behavior


def portal_floor(m, occupied=(), *, surf=True):
    return PortalFloor(m['width'],m['height'],m['blocks'],lambda point:cell_behavior(m,point),
                       (warp_point(w) for w in m['warps']),occupied,surf=surf)


def seal_empty_interiors(m, art):
    if m['outside'] or m['theme']=='Distortion' or any(k in m for k in ('center_portals','service_portals','elevator_portals')):
        return
    surface=portal_floor(m)
    width,height=m['width'],m['height']
    # Unused DS model padding can be raw zero (ordinary floor). A connected
    # zero-only region touching the outside edge is beyond the room's walls.
    regions=defaultdict(list)
    for point,region in surface.regions.items():
        regions[region].append(point)
    for points in regions.values():
        if not any(x in (0,width-1) or y in (0,height-1) for x,y in points):
            continue
        if any(m['raw'][y*width+x] for x,y in points):
            continue
        for point in points:
            art.cell(m,point,'POKEMON_CENTER_1F',0,behavior=0,role='wall',block=0x3400)
            m['art'][point]=art.black_request()


def seam_pairs(m, target, connection):
    width,height=m['width'],m['height']
    tw,th=target['width'],target['height']
    offset=connection['offset']
    direction=connection['direction']
    for i in range(width if direction in ('up','down') else height):
        point,other={
            'up':((i,0),(i-offset,th-1)), 'down':((i,height-1),(i-offset,0)),
            'left':((0,i),(tw-1,i-offset)), 'right':((width-1,i),(0,i-offset)),
        }[direction]
        x,y=other
        if 0<=x<tw and 0<=y<th:
            a=m['blocks'][point[1]*width+point[0]]
            b=target['blocks'][y*tw+x]
            if not (a|b)&0xC00 and a>>12==b>>12:
                yield point,other


def active_objects(m):
    if 'legacy_metadata' in m and 'remodeled_layout' not in m and not m.get('campaign_legacy'):
        return m['legacy_metadata']['object_events']
    return m['objects']


def actor_public_entries(maps):
    """External entries to the outdoor network used by the actor audit."""
    entries = {}
    for m in maps:
        if m['header'] in FLY:
            entries[m['id']] = (fly_landing(m),)
        elif m['header'] == 'CANALAVE_HARBOR':
            entries[m['id']] = ((10, 10),)
    return entries


def public_actor_floors(maps, public_entries, *, placing=False):
    """Flood linked walking components from public entries through usable departures."""
    by_id = {m['id']: m for m in maps}
    by_header = {m['header']: m['id'] for m in maps}
    surfaces = {}
    for m in maps:
        occupied = {warp_point(o) for o in static_actors(active_objects(m))
                    if not placing or o['script'] != 'HorizonSinnoh_Neutral'}
        # Authorized Surf can connect exterior approaches and cave levels.
        can_surf = m.get('outside') or m.get('theme') == 'Cave'
        surfaces[m['id']] = [portal_floor(state, occupied, surf=can_surf)
                             for state in sinnoh_gyms.actor_floor_states(m)]

    def nodes(key, point, cells):
        for state, floor in enumerate(surfaces[key]):
            yield from ((key, state, floor.regions[p]) for p in cells(floor, point))

    def standing(floor, point):
        return (point,) if point in floor.regions else ()

    edges = defaultdict(set)
    for m in maps:
        key = m['id']
        warps = m['warps']
        routes = list(enumerate(warps))
        routes.extend((route['index'], route) for route in m.get('state_portals', ()))
        for index, route in routes:
            start = warp_point(warps[index])
            sources = list(nodes(key, start, PortalFloor.approach))
            target = route['dest_map']
            if target == 'MAP_DYNAMIC':
                destinations = [(by_header[header], i)
                                for header in ELEVATORS[m['header']]
                                for i, w in enumerate(by_id[by_header[header]]['warps'])
                                if w['dest_map'] == key]
            else:
                destinations = [(target, int(route['dest_warp_id']))]
            source_behavior = cell_behavior(m, start)

            def arrival(floor, point):
                landing = arrival_tile(point, source_behavior, floor.behavior(point))
                return floor.departures(point) if landing == point else standing(floor, landing)

            for destination, i in destinations:
                point = warp_point(by_id[destination]['warps'][i])
                arrivals = list(nodes(destination, point, arrival))
                for source in sources:
                    edges[source].update(node for node in arrivals
                                         if key != destination or source[1] == node[1])

        for connection in m['connections']:
            destination = connection['map']
            for start, end in seam_pairs(m, by_id[destination], connection):
                for source in nodes(key, start, standing):
                    edges[source].update(nodes(destination, end, standing))

        for state, floor in enumerate(surfaces[key]):
            for first, last in field_move_edges(floor, m['width'], m['height']):
                edges[key, state, floor.regions[first]].add((key, state, floor.regions[last]))

    city = by_header.get('CANALAVE_CITY')
    island = by_header.get('IRON_ISLAND')
    if city and island:
        for source, target in ((city, island), (island, city)):
            departure = next((o for o in active_objects(by_id[source])
                              if o['script'] in ('HorizonSinnoh_IronBoat', 'HorizonSinnoh_CanalaveBoat')), None)
            landing = by_id[target].get('boat_landing')
            if departure and landing:
                arrivals = list(nodes(target, landing, standing))
                for point in neighbors(warp_point(departure)):
                    for node in nodes(source, point, standing):
                        edges[node].update(arrivals)

    entries = {node for key, points in public_entries.items() for point in points
               for node in nodes(key, point, standing)}
    reached = reachable_regions(edges, entries)
    return {key: {p for state, floor in enumerate(floors) for p, region in floor.regions.items()
                  if floor.floor[p] != 1 and (key, state, region) in reached}
            for key, floors in surfaces.items()}


def public_actor_floor(m, by_id):
    # Decorative actors may still be deferred by actor_access after placement.
    return public_actor_floors(by_id.values(), actor_public_entries(by_id.values()), placing=True)[m['id']]


def campaign_actor(actor):
    # Service staff use counter interactions; decorative public stand-ins and
    # field-move obstacles do not own campaign progression. All other authored
    # Sinnoh scripts are audited automatically, including future additions.
    service={'HorizonSinnoh_Neutral','HorizonSinnoh_Nurse','HorizonSinnoh_Mart','HorizonSinnoh_Offline'}
    return (actor['script'].startswith('HorizonSinnoh_') and actor['script'] not in service
            or actor['script'] in {'HorizonM3_TwinleafBarry','HorizonM3_LakeBarry','HorizonM3_LakeStarter','HorizonM3_Rowan','HorizonM3_Host'})


def audit_actor_reachability(maps, *, required_scripts=(), public_entries=None):
    """Audit all campaign/story/Gym/Barry/Galactic/D022 actors on all maps."""
    public = public_actor_floors(maps, actor_public_entries(maps) if public_entries is None else public_entries)
    rows=[];errors=[]
    for m in maps:
        floor = public[m['id']]
        for actor in active_objects(m):
            if not campaign_actor(actor) and actor['script'] not in required_scripts:continue
            x,y=warp_point(actor)
            adjacent={(x-1,y),(x+1,y),(x,y-1),(x,y+1)} & floor
            if not adjacent:
                errors.append(f"{m['header']}: unreachable actor {actor['script']} at {(x,y)} from public entrance")
                continue
            rows.append(dict(map=m['id'],script=actor['script'],actor=[x,y],interaction=list(min(adjacent))))
    if errors:raise ValueError('\n'.join(errors))
    return dict(map_count=len(maps),actor_count=len(rows),actors=rows)


def actor_access(m, by_id, *, adjust=False):
    # Potential occupancy is checked even when an actor has a hide flag.
    objects=active_objects(m)
    fixed=list(static_actors(objects))
    points={warp_point(w) for w in m['warps']}
    seams={point for c in m['connections'] for point,_ in seam_pairs(m,by_id[c['map']],c)}
    surface=portal_floor(m,surf=False)
    groups=exterior_access_groups(surface,points,seams)
    reserved=set(seams)
    for point in points:
        reserved.update(surface.approach(point))
    if m['outside']:
        # Retain both street connections to the lakes in every campaign state.
        for point in EXTERIOR_APPROACHES.get(m['header'],()):
            if point not in points:
                reserved.add(point)
    else:
        reserved={q for p in points for q in surface.approach(p)
                  if len(surface.approach(p))==1}
        reserved.update(arrival_tile(p,cell_behavior(m,p),cell_behavior(m,p)) for p in points)
    reserved.update(points)
    def accessible(occupied):
        floor=portal_floor(m,occupied,surf=False)
        return (not occupied & reserved and has_public_access(floor,groups,occupied)
                and all(floor.approach(p) for p in points))
    occupied={warp_point(o) for o in fixed}
    if len({warp_point(o) for o in objects})!=len(objects):
        raise ValueError(f"{m['header']}: overlapping static actors")
    if accessible(occupied):
        return
    if not adjust:
        raise ValueError(f"{m['header']}: static actors block a warp or public approach")
    neutral=[o for o in fixed if o['script']=='HorizonSinnoh_Neutral']
    occupied={warp_point(o) for o in fixed if o not in neutral}
    if not accessible(occupied):
        raise ValueError(f"{m['header']}: a fixed service actor or field obstacle blocks access")
    deferred=[]
    for o in neutral:
        candidate=occupied|{warp_point(o)}
        if accessible(candidate):
            occupied=candidate
        else:
            deferred.append(o)
    objects[:]=[o for o in objects if o not in deferred]


def export_map(m):
    if 'legacy_metadata' in m:
        metadata=dict(m['legacy_metadata'])
        if m.get('campaign_legacy'):
            metadata.update(object_events=m['objects'],bg_events=m['bgs'])
        if 'remodeled_layout' in m:
            metadata.update(layout=m['remodeled_layout'],object_events=m['objects'],bg_events=m['bgs'])
    else:
        metadata=dict(id=m['id'],name=m['name'],layout='LAYOUT_'+constant(m['name']),
                      music='MUS_ROUTE101' if m['outside'] else 'MUS_LITTLEROOT',region='REGION_SINNOH',
                      requires_flash=False,weather='WEATHER_SUNNY' if m['outside'] else 'WEATHER_NONE',
                      map_type='MAP_TYPE_ROUTE' if m['outside'] else 'MAP_TYPE_INDOOR',allow_cycling=m['outside'],
                      allow_escaping=m['theme']=='Cave',allow_running=True,show_map_name=m['outside'],
                      battle_scene='MAP_BATTLE_SCENE_NORMAL',object_events=m['objects'],bg_events=m['bgs'],coord_events=[])
    metadata.update(connections=m['connections'] or None,
                    warp_events=[{k:v for k,v in w.items() if k!='source_index'} for w in m['warps']])
    if m['outside']:
        weather=m['fields'].get('weather','OVERWORLD_WEATHER_CLEAR')
        metadata['weather']={
            'OVERWORLD_WEATHER_CLOUDY':'WEATHER_SHADE',
            'OVERWORLD_WEATHER_RAINING':'WEATHER_RAIN',
            'OVERWORLD_WEATHER_HEAVY_RAIN':'WEATHER_RAIN_THUNDERSTORM',
            'OVERWORLD_WEATHER_THUNDERSTORM':'WEATHER_RAIN_THUNDERSTORM',
            'OVERWORLD_WEATHER_FOG':'WEATHER_FOG_HORIZONTAL',
            'OVERWORLD_WEATHER_DEEP_FOG':'WEATHER_FOG_HORIZONTAL',
            'OVERWORLD_WEATHER_ROUTE_212_SOUTH':'WEATHER_RAIN',
            'OVERWORLD_WEATHER_SANDSTORM':'WEATHER_SANDSTORM',
        }.get(weather,'WEATHER_SUNNY')
        if m['theme']=='Snow':metadata['weather']='WEATHER_SNOW'
    metadata['region_map_section']=m['section']
    return metadata


def section_for(m):
    h=m['header']
    for town in FLY:
        if h.startswith(town+'_') or h==town:return town
    if h=='CANALAVE_HARBOR':return 'CANALAVE_CITY'
    # Keep one named section per route/cave family, shared by its floors.
    route=re.match(r'(ROUTE_\d+)',h)
    if route:return route[1]
    for family in ('MT_CORONET','SPEAR_PILLAR','SOLACEON_RUINS','VICTORY_ROAD','IRON_ISLAND','OLD_CHATEAU',
                   'GALACTIC_HQ','DISTORTION_WORLD','OREBURGH_MINE','OREBURGH_GATE','WAYWARD_CAVE',
                   'VALLEY_WINDWORKS','FUEGO_IRONWORKS','ETERNA_FOREST','FLOAROMA_MEADOW'):
        if h.startswith(family):return family
    return h


def configure_events(m,art):
    if 'legacy_metadata' in m and 'remodeled_layout' not in m:return
    if m['theme']=='Center':
        m['objects']=[m3.object_event(7,2,'NURSE','HorizonSinnoh_Nurse')]
    elif m['theme']=='Mart':
        clerk=m3.object_event(1,3,'MART_EMPLOYEE','HorizonSinnoh_Mart')
        clerk['movement_type']='MOVEMENT_TYPE_FACE_RIGHT'
        m['objects']=[clerk]
    elif m['theme']=='CenterUpper':
        counters=(1,7,11) if 'remodeled_layout' in m else (7,)
        m['objects']=[m3.object_event(x,2,'LINK_RECEPTIONIST','HorizonSinnoh_Offline') for x in counters]
    else:
        # Only ordinary public actors are active in this foundation. Trainer,
        # item and story identities are retained in provenance for M4.4b.
        occupied={(w['x'],w['y']) for w in m['warps']}|{(o['x'],o['y']) for o in m['objects']}
        if 'boat_attendant' in m:
            occupied.update((m['boat_attendant'],m['boat_landing']))
        obstacles = {
            'OBJ_EVENT_GFX_CUT_TREE': ('CUTTABLE_TREE', 'EventScript_CutTree'),
            'OBJ_EVENT_GFX_ROCK_SMASH': ('BREAKABLE_ROCK', 'EventScript_RockSmash'),
            'OBJ_EVENT_GFX_STRENGTH_BOULDER': ('PUSHABLE_BOULDER', 'EventScript_StrengthBoulder'),
        }
        field_count=0
        for original in m['source_events']['object_events']:
            if str(original['script']).startswith('TRAINER_') or 'TRAINER_TYPE_NONE'!=original['trainer_type']:continue
            gfx=original['graphics_id']
            if gfx in obstacles:
                p=project(m,original)
                if m['header']=='ROUTE_211_EAST' and gfx=='OBJ_EVENT_GFX_ROCK_SMASH' and p==(13,7):
                    # Three rocks surround the foot of the climb. Keep the
                    # west trail gated, with one free step off the landing.
                    p=(12,7)
                if p not in occupied and not m['blocks'][p[1]*m['width']+p[0]]&0xC00:
                    native, script = obstacles[gfx]
                    if field_count >= 16:
                        # Keep the native temporary flags unique per map.
                        m.setdefault('deferred_field_obstacles', []).append(dict(position=p, graphics=gfx))
                        continue
                    obstacle=m3.object_event(*p,native,script)
                    # RemoveObjectEvent sets the template flag. With flag 0,
                    # a cut tree respawns as soon as the player tries to move.
                    obstacle['flag']=f'FLAG_TEMP_{0x10+field_count:X}'
                    field_count+=1
                    m['objects'].append(obstacle);occupied.add(p)
                continue
            if any(s in gfx for s in ('ITEM','BALL','ROCK','BOULDER','LEGEND','GALACTIC','CYRUS','RIVAL','CYNTHIA','LEADER')):continue
            if any(s in gfx for s in ('TREE','SIGN','CHERYL','RILEY','GARDENIA','DAWN','LUCAS','ROWAN','ROARK','FANTINA','MAYLENE','VOLKNER','CANDICE','BYRON')):continue
            p=original['x']-m['origin'][0],original['z']-m['origin'][1]
            if not (0<=p[0]<m['width'] and 0<=p[1]<m['height']):
                # Shared DS archives include dormant actors placed in a sibling
                # matrix cell. Preserve the source in the manifest, not OAM.
                continue
            if p in occupied or p in m['climb_protected'] or m['blocks'][p[1]*m['width']+p[0]]&0xC00:continue
            neighbors=[(p[0]+dx,p[1]+dy) for dx,dy in ((1,0),(-1,0),(0,1),(0,-1))]
            if sum(0<=x<m['width'] and 0<=y<m['height'] and not m['blocks'][y*m['width']+x]&0xC00
                   for x,y in neighbors)<3:
                continue  # unimplemented story actors must not occupy a choke point
            native='WOMAN_1' if any(s in gfx for s in ('WOMAN','LASS','GIRL','BEAUTY')) else 'MAN_1'
            if 'NURSE' in gfx:native='NURSE'
            if 'CLERK' in gfx:native='MART_EMPLOYEE'
            script='HorizonSinnoh_Mart' if native=='MART_EMPLOYEE' else 'HorizonSinnoh_Neutral'
            # Generic town sprites extend above their tile. Two copies in
            # adjacent rows of the same column overlap in the field view.
            if m['outside'] and native in ('MAN_1','WOMAN_1'):
                if any(o['graphics_id'] in ('OBJ_EVENT_GFX_MAN_1','OBJ_EVENT_GFX_WOMAN_1') and o['x']==p[0] and abs(o['y']-p[1])==1
                       for o in m['objects']):continue
            m['objects'].append(m3.object_event(*p,native,script));occupied.add(p)
            if len(m['objects'])>=12:break
        if 'boat_attendant' in m:
            m['objects'].append(m3.object_event(*m['boat_attendant'],'SAILOR','HorizonSinnoh_IronBoat'))


def fly_landing(m):
    preferred = next(((w['x'], w['y'] + 1) for w in m['warps']
                      if 'POKECENTER_1F' in w['dest_map'] or 'POKEMON_CENTER_1F' in w['dest_map']),
                     (m['width'] // 2, m['height'] // 2))
    occupied = {warp_point(w) for w in m['warps']} | {warp_point(o) for o in active_objects(m)}
    return reachable_floor(m, preferred, occupied=occupied)


def install_fly(tree,maps,sections,heals):
    """Independent Sinnoh cursor, visits and fifteen byte-sized heal landings."""
    from PIL import Image,ImageDraw
    by={m['header']:m for m in maps};entries=[];cursor={};report=[]
    flags=tree/'include/constants/flags.h';body=flags.read_text()
    for index,(town,grid) in enumerate(zip(FLY,FLY_GRID,strict=True)):
        m=by[town];flag='FLAG_VISITED_SINNOH_'+town;value=0x4D3+index
        body,count=re.subn(rf'^#define FLAG_UNUSED_0x{value:X}\s+0x{value:X}[^\n]*$',f'#define {flag} 0x{value:X}',body,flags=re.M)
        if count!=1:raise ValueError(f'Sinnoh Fly flag occupied: {value:#x}')
        m['visit']=flag
        p=fly_landing(m)
        heal='HEAL_LOCATION_FLY_SINNOH_'+town
        heals.append(dict(id=heal,map=m['id'],x=p[0],y=p[1]))
        entries.append(f"    X({m['section']}, {flag}, {m['id']}, {heal})")
        cursor[grid]=m['section'];sections[m['section']].update(x=grid[0],y=grid[1])
        report.append(dict(header=town,map=m['packed'],flag=value,heal=heal,landing=p,grid=grid))
    flags.write_text(body)
    (tree/'include/horizon_sinnoh_fly.h').write_text('#define HORIZON_SINNOH_FLY_POINTS(X) \\\n'+' \\\n'.join(entries)+'\n')
    (tree/'src/data/region_map/sinnoh_fly_layout.h').write_text('static const mapsec_u16_t sSinnohFlyLayout[MAP_HEIGHT][MAP_WIDTH] = {\n'+''.join(
        '    {'+', '.join(cursor.get((x,y),'MAPSEC_NONE') for x in range(28))+'},\n' for y in range(15))+'};\n')
    # Native map UI palette; this schematic is separate from overworld art.
    folder=tree/'graphics/pokenav/region_map';palette=Image.open(folder/'map.png').getpalette()
    graphic=Image.new('P',(512,512));graphic.putpalette(palette);draw=ImageDraw.Draw(graphic)
    draw.rectangle((0,0,239,143),fill=0x71)
    draw.polygon(((22,91),(39,59),(77,35),(108,12),(140,20),(175,39),(207,45),(225,74),(219,113),(167,125),(67,124),(45,108)),fill=0x7A,outline=0x7D,width=2)
    for indexes in ((0,1,2,4,5,10,7,8,9,13,14),(2,3,6,7),(10,12),(2,11),(6,9)):
        draw.line([(12+FLY_GRID[i][0]*8,20+FLY_GRID[i][1]*8) for i in indexes],fill=0x7D,width=3)
    tiles={};indices=[]
    for y in range(0,512,8):
        for x in range(0,512,8):
            bits=graphic.crop((x,y,x+8,y+8)).tobytes();indices.append(tiles.setdefault(bits,len(tiles)))
    if len(tiles)>256:raise ValueError('Sinnoh Fly affine tile overflow')
    sheet=Image.frombytes('P',(8,len(tiles)*8),b''.join(tiles));sheet.putpalette(palette);sheet.save(folder/'map_sinnoh.png')
    (folder/'map_sinnoh.bin').write_bytes(bytes(indices))
    return report


def install_state_portals(tree,maps):
    """Resolve the reciprocal destination before native warp and escape setup."""
    routes=[]
    for m in maps:
        for route in m['state_portals']:
            routes.append(f'    {{ {m["id"]}, {route["index"]}, {route["flag"]}, '
                          f'{{ .mapGroup = MAP_GROUP({route["dest_map"]}), .mapNum = MAP_NUM({route["dest_map"]}), '
                          f'.warpId = {route["dest_warp_id"]} }} }},\n')
    path=tree/'src/field_control_avatar.c'
    body=path.read_text().replace('#include "global.h"','#include "global.h"\n#include "horizon_gba_m4.h"',1)
    marker='static void SetupWarp(struct MapHeader *unused, s8 warpEventId, struct MapPosition *position)\n{'
    selector='''static const struct
{
    u16 map;
    u8 index;
    u8 flag;
    struct WarpEvent alternate;
} sSinnohStoryWarps[] = {
'''+''.join(routes)+'''};

static const struct WarpEvent *ResolveSinnohStoryWarp(const struct WarpEvent *warp, u8 index)
{
    const struct WarpData *location = &gSaveBlock1Ptr->location;
    u16 map = HorizonWorld_PackMapId(location->mapGroup, location->mapNum);
    for (u32 i = 0; i < ARRAY_COUNT(sSinnohStoryWarps); i++)
    {
        if (sSinnohStoryWarps[i].map == map && sSinnohStoryWarps[i].index == index
         && HorizonSave_GetFlag(HORIZON_REGION_SINNOH, sSinnohStoryWarps[i].flag))
            return &sSinnohStoryWarps[i].alternate;
    }
    return warp;
}

'''
    body='#include \"horizon_gba_sinnoh_story.h\"\n'+body
    dynamic='    if (warpEvent->mapNum == MAP_NUM(MAP_DYNAMIC))'
    if body.count(marker)!=1 or body.count(dynamic)!=1:
        raise ValueError('Native warp setup changed')
    path.write_text(body.replace(marker,selector+marker).replace(
        dynamic,'    warpEvent = HorizonSinnoh_GymWarp(warpEvent, warpEventId);\n    warpEvent = ResolveSinnohStoryWarp(warpEvent, warpEventId);\n\n'+dynamic))


def install_engine_hooks(tree):
    # Legacy M3 sections and the new mainland sections are separated by the
    # append-only Johto section range. Classify exact sections, never intervals.
    sinnoh_sections=[s['id'] for s in read(tree/'src/data/region_map/region_map_sections.json')['map_sections']
                     if s['id'].startswith('MAPSEC_SINNOH_')]
    path=tree/'include/regions.h';body=path.read_text()
    marker='static inline enum Region GetRegionForSectionId(u32 sectionId)\n{'
    body=body.replace(marker,marker+'\n    switch (sectionId)\n    {\n'+''.join('    case '+s+':\n' for s in sinnoh_sections)+'        return REGION_SINNOH;\n    default: break;\n    }')
    path.write_text(body)

    # Offline Sinnoh Centers need the native resume sentinel for Save, but no
    # wireless scan task or Union Room heap allocation. Other regions keep
    # their existing InitUnionRoom behavior.
    path=tree/'src/union_room.c';body=path.read_text()
    body=body.replace('#include "global.h"','#include "global.h"\n#include "horizon_gba_m4.h"',1)
    marker='void InitUnionRoom(void)\n{'
    if body.count(marker)!=1:raise ValueError('Native Union Room initializer changed')
    body=body.replace(marker,marker+'\n    if (HorizonM4_IsSinnohMap((gSaveBlock1Ptr->location.mapGroup << 8) | (u8)gSaveBlock1Ptr->location.mapNum))\n    {\n        sUnionRoomPlayerName[0] = EOS;\n        return;\n    }\n')
    path.write_text(body)
    path=tree/'include/region_map.h';body=path.read_text().replace('    REGION_MAP_JOHTO,','    REGION_MAP_JOHTO,\n    REGION_MAP_SINNOH,');path.write_text(body)
    path=tree/'src/region_map.c';body=path.read_text()
    body=body.replace('#include "global.h"','#include "global.h"\n#include "horizon_gba_m4.h"',1)
    body=body.replace('#include "horizon_kanto_fly.h"','#include "horizon_kanto_fly.h"\n#include "horizon_sinnoh_fly.h"\n#include "data/region_map/sinnoh_fly_layout.h"')
    # Reuse the native region map renderer with its own graphic and cursor grid.
    marker='const struct RegionMapInfo gRegionMapInfos[] ='
    body=body.replace(marker,'static const u32 sSinnohFlyGfx[] = INCGFX_U32("graphics/pokenav/region_map/map_sinnoh.png", ".8bpp.smol");\nstatic const u32 sSinnohFlyTilemap[] = INCGFX_U32("graphics/pokenav/region_map/map_sinnoh.bin", ".smolTM");\n\n'+marker)
    body=body.replace(marker+'\n{',marker+'\n{\n    [REGION_MAP_SINNOH] = { .dexMapPalette = sRegionMapBg_Pal, .dexMapGfx = sSinnohFlyGfx, .dexMapTilemap = sSinnohFlyTilemap, .dexMapPaletteSize = sizeof(sRegionMapBg_Pal), .regionMapPalette = sRegionMapBg_Pal, .regionMapGfx = sSinnohFlyGfx, .regionMapTilemap = sSinnohFlyTilemap },')
    body=body.replace('enum RegionMapType GetRegionMapType(u32 mapSecId)\n{','enum RegionMapType GetRegionMapType(u32 mapSecId)\n{\n    if (GetRegionForSectionId(mapSecId) == REGION_SINNOH)\n        return REGION_MAP_SINNOH;')
    body=body.replace('    y -= MAPCURSOR_Y_MIN;','    y -= MAPCURSOR_Y_MIN;',1)
    marker='    x -= MAPCURSOR_X_MIN;'
    body=body.replace(marker,marker+'\n    if (GetRegionMapType(gMapHeader.regionMapSectionId) == REGION_MAP_SINNOH)\n        return sSinnohFlyLayout[y][x];',1)
    marker='    HORIZON_KANTO_FLY_POINTS(KANTO_FLY_HEAL)'
    body=body.replace(marker,marker+'\n    HORIZON_SINNOH_FLY_POINTS(KANTO_FLY_HEAL)')
    marker='    switch (mapSecId)\n    {'
    # GetMapsecType uses a section argument; these cases belong to that switch.
    start=body.index('static u8 GetMapsecType(') if 'static u8 GetMapsecType(' in body else -1
    # Insert alongside Johto's already scoped generated section cases.
    marker='    HORIZON_JOHTO_FLY_POINTS(JOHTO_FLY_TYPE)'
    body=body.replace(marker,marker+'\n#define SINNOH_FLY_TYPE(section, flag, map, heal) case section: return FlagGet(flag) && HorizonM4_CanFlySinnoh(map) ? MAPSECTYPE_CITY_CANFLY : MAPSECTYPE_CITY_CANTFLY;\n    HORIZON_SINNOH_FLY_POINTS(SINNOH_FLY_TYPE)\n#undef SINNOH_FLY_TYPE')
    marker='    HORIZON_JOHTO_FLY_POINTS(JOHTO_FLY_ICON)'
    body=body.replace(marker,marker+'\n#define SINNOH_FLY_ICON(section, visitedFlag, map, heal) {.regionMapType = REGION_MAP_SINNOH, .mapsec = section, .flag = visitedFlag},\n    HORIZON_SINNOH_FLY_POINTS(SINNOH_FLY_ICON)\n#undef SINNOH_FLY_ICON')
    path.write_text(body)


def install_saved_map_refresh(tree,maps):
    maps_to_refresh=[m['id'] for m in maps if m['theme']=='CenterUpper' or 'remodeled_layout' in m or 'gym' in m]
    (tree/'include/horizon_sinnoh_centers.h').write_text('#define HORIZON_SINNOH_REFRESH_CENTERS(X) \\\n'+
        ' \\\n'.join(f'    X({map_id})' for map_id in maps_to_refresh)+'\n')
    path=tree/'src/overworld.c';body=path.read_text()
    marker='    LoadSaveblockMapHeader();'
    if body.count(marker)!=1:raise ValueError('Native Continue layout load changed')
    body=body.replace(marker,marker+'\n    HorizonM4_SyncSinnohMapObjects();')
    marker='        InitMapFromSavedGame();'
    if body.count(marker)!=1:raise ValueError('Native Continue grid initialization changed')
    body=body.replace(marker,marker+'\n    HorizonM4_EnsureSinnohGymLanding();')
    path.write_text(body)


def map_scripts(tree,m,by_header):
    path=tree/'data/maps'/m['name']/'scripts.inc';label=m['name']+'_MapScripts'
    if 'legacy_metadata' in m:
        body=path.read_text()
        match=re.search(r'map_script MAP_SCRIPT_ON_TRANSITION, (\w+)',body)
        if match:
            body=re.sub(r'^'+re.escape(match[1])+r'(::?\n)',lambda hit:hit[0]+'\tspecial HorizonSinnoh_CampaignEnter\n',body,count=1,flags=re.M)
        if m['theme'] in ('Center','CenterUpper') and 'CableClub_OnResume' not in body:
            body=body.replace(label+'::',label+'::\n\tmap_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume')
        if m.get('visit'):
            transition=re.search(r'map_script MAP_SCRIPT_ON_TRANSITION, (\w+)',body)
            if transition:
                body=re.sub(r'^'+re.escape(transition[1])+r'(::?\n)',
                            lambda match:match[0]+f'\tsetflag {m["visit"]}\n',body,count=1,flags=re.M)
            else:
                hook=label+'_Visit'
                body=body.replace(label+'::',label+'::\n\tmap_script MAP_SCRIPT_ON_TRANSITION, '+hook)
                body+=f'\n{hook}:\n\tsetflag {m["visit"]}\n\tend\n'
        path.write_text(body)
        return
    hooks='\tmap_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume\n' if m['theme'] in ('Center','CenterUpper') else ''
    hooks+=f'\tmap_script MAP_SCRIPT_ON_TRANSITION, {label}_Enter\n'
    if 'campaign' in m or m['header']=='ETERNA_FOREST': hooks+='\tmap_script MAP_SCRIPT_ON_LOAD, HorizonSinnoh_CampaignLoadScript\n'
    if 'gym' in m: hooks+='\tmap_script MAP_SCRIPT_ON_LOAD, HorizonSinnoh_GymLoadScript\n'
    body=f'{label}::\n{hooks}\t.byte 0\n{label}_Enter:\n'
    body+='\tspecial HorizonSinnoh_CampaignEnter\n'
    if 'gym' in m:body+='\tspecial HorizonSinnoh_GymEnter\n'
    if m.get('heal'):body+=f'\tsetrespawn {m["heal"]}\n'
    if m.get('visit'):body+=f'\tsetflag {m["visit"]}\n'
    if m['header']=='SENDOFF_SPRING':
        dest=by_header['SPRING_PATH'];x,y=reachable_floor(dest,(dest['width']//2,dest['height']//2))
        body+=f'\tsetescapewarp {dest["id"]}, 255, {x}, {y}\n'
    for lift_index,(lift,floors) in enumerate(ELEVATORS.items()):
        if m['header'] in floors:
            index=floors.index(m['header']);target=by_header[lift]
            point=next(w for w in m['warps'] if w['dest_map']==target['id'])
            body+=f'\tsetvar VAR_HORIZON_SINNOH_LIFT, {1+lift_index*16+index}\n\tsetdynamicwarp {m["id"]}, 255, {point["x"]}, {point["y"]}\n'
    body+='\tend\n'
    if m['header'] in ELEVATORS:
        floors=[by_header[h] for h in ELEVATORS[m['header']]]
        # Dynamic return defaults to the first public floor even on a direct
        # debug entry. Each floor has its own explicit reciprocal return.
        lift_index=list(ELEVATORS).index(m['header'])
        dispatch=f'{label}_Enter:\n\tswitch VAR_HORIZON_SINNOH_LIFT\n'
        for i in range(len(floors)):dispatch+=f'\tcase {1+lift_index*16+i}, {label}_Return{i}\n'
        dispatch+=f'\tgoto {label}_Return0\n'
        for i,floor in enumerate(floors):
            landing=next(w for w in floor['warps'] if w['dest_map']==m['id'])
            dispatch+=f'{label}_Return{i}:\n\tsetdynamicwarp {floor["id"]}, 255, {landing["x"]}, {landing["y"]}\n\tend\n'
        body=body.replace(label+'_Enter:\n\tend\n',dispatch)
        body+=f'{label}_Choose::\n\tlock\n\tmultichoice 0, 0, MULTI_HORIZON_SINNOH_{m["header"]}, FALSE\n\tswitch VAR_RESULT\n'
        for i,floor in enumerate(floors):body+=f'\tcase {i}, {label}_Floor{i}\n'
        body+='\trelease\n\tend\n'
        for i,floor in enumerate(floors):
            landing=next(w for w in floor['warps'] if w['dest_map']==m['id'])
            body+=f'{label}_Floor{i}:\n\tsetvar VAR_HORIZON_SINNOH_LIFT, {1+lift_index*16+i}\n\tsetdynamicwarp {floor["id"]}, 255, {landing["x"]}, {landing["y"]}\n\trelease\n\tend\n'
    path.write_text(body)


def install_elevator_menus(tree):
    variables=tree/'include/constants/vars.h';body=variables.read_text()
    body,count=re.subn(r'^#define VAR_UNUSED_0x40DB[^\n]*$', '#define VAR_HORIZON_SINNOH_LIFT 0x40DB',body,flags=re.M)
    if count!=1:raise ValueError('Sinnoh elevator word is already allocated')
    variables.write_text(body)
    path=tree/'include/constants/script_menu.h';body=path.read_text();declarations=[];tables=[]
    for i,(name,floors) in enumerate(ELEVATORS.items()):
        symbol='MULTI_HORIZON_SINNOH_'+name
        declarations.append(f'    {symbol},')
        labels={'SUNYSHORE_CITY':'GROUND FLOOR','VISTA_LIGHTHOUSE':'LIGHTHOUSE'}
        labels=[labels.get(h,h.rsplit('_',1)[-1]) for h in floors]
        tables.append(f'static const struct MenuAction sSinnohLift{i}[] = {{'+', '.join(' {COMPOUND_STRING("'+s+'")}' for s in labels)+' };\n')
    anchor='    MULTI_HORIZON_SINNOH_STARTERS,'
    if body.count(anchor)!=1:raise ValueError('Missing Horizon multichoice allocation')
    body=body.replace(anchor,anchor+'\n'+'\n'.join(declarations));path.write_text(body)
    path=tree/'src/data/script_menu.h';body=path.read_text()
    marker='static const struct MultichoiceListStruct sMultichoiceLists'
    if marker not in body:raise ValueError('Missing native multichoice lists')
    body=body.replace(marker,''.join(tables)+'\n'+marker)
    marker='static const struct MultichoiceListStruct sMultichoiceLists[] =\n{'
    if marker not in body:raise ValueError('Native multichoice format changed')
    body=body.replace(marker,marker+'\n'+''.join(f'    [MULTI_HORIZON_SINNOH_{name}] = MULTICHOICE(sSinnohLift{i}),\n' for i,name in enumerate(ELEVATORS)))
    path.write_text(body)


def validate_graph(maps):
    by={m['id']:m for m in maps}
    for m in maps:
        points={(w['x'],w['y']) for w in m['warps']}
        if len(points)!=len(m['warps']):
            raise ValueError(f"{m['header']}: duplicate static warp coordinates")
        actor_access(m,by)
        if m['outside']:
            validate_exterior_access(m['header'],m['width'],m['height'],m['blocks'],m['source_floor'],
                                     m['stamps'],points,lambda p:cell_behavior(m,p),
                                     approaches=EXTERIOR_APPROACHES.get(m['header'],()),
                                     occupied={warp_point(o) for o in static_actors(active_objects(m))})
        for route in m['state_portals']:
            primary=m['warps'][route['index']]
            if (primary['x'],primary['y'])!=route['point'] or primary['dest_map']==route['dest_map']:
                raise ValueError(f"{m['header']}: invalid state dispatch {route}")
            if not 0<=route['dest_warp_id']<len(by[route['dest_map']]['warps']):
                raise ValueError(f"{m['header']}: dangling state destination {route}")
    visited={maps[0]['id']};queue=deque(visited)
    edges={m['id']:{w['dest_map'] for w in m['warps'] if w['dest_map'] in by}|{c['map'] for c in m['connections']} for m in maps}
    for m in maps:
        edges[m['id']].update(route['dest_map'] for route in m['state_portals'])
    # Dynamic elevator context and the local boat are explicit graph edges.
    headers={m['header']:m['id'] for m in maps}
    for lift,floors in ELEVATORS.items():edges[headers[lift]].update(headers[f] for f in floors)
    edges[headers['CANALAVE_HARBOR']].add(headers['IRON_ISLAND']);edges[headers['IRON_ISLAND']].add(headers['CANALAVE_HARBOR'])
    while queue:
        for dest in edges[queue.popleft()]-visited:visited.add(dest);queue.append(dest)
    return sorted(set(by)-visited)


def convert(tree,donor,firered=None):
    trainer_registry=sinnoh_story.register_trainers(tree)
    maps=read_maps(donor);by_header={m['header']:m for m in maps};art=NativeArt(tree,firered)
    for m in maps:art.terrain(m)
    initialize_legacy(tree,donor,maps,art)
    initialize_centers(maps,art)
    initialize_elevators(maps,art)
    initialize_shops(maps,art)
    for header,points in APPROACH_FLOOR.items():
        m=by_header[header]
        for point in points:
            if point in m['climb_protected']:
                continue
            if m['theme']=='Snow':name,n='RUSTBORO_CITY',SNOW_GROUND
            elif m['theme']=='Summit':name,n='SKY_PILLAR_TOP',0x234
            else:name,n='RUSTBORO_CITY',0x5E if m['theme'] in ('City','Solar') else 1
            art.cell(m,point,name,n,behavior=0,block=0x3000)
    for header in ('SPEAR_PILLAR','SPEAR_PILLAR_DISTORTED'):
        art.summit(by_header[header])
    excluded=build_warps(maps,art)
    add_connections(maps)
    sealed_boundaries=seal_excluded_boundaries(maps,donor,art)
    harbor=install_harbor(maps,art)
    distortion=install_distortion(maps,donor,art)
    for m in maps:seal_empty_interiors(m,art)
    bind_portal_behaviors(maps)
    by_id={m['id']:m for m in maps}
    for m in maps:
        configure_events(m,art)
    gifts=sinnoh_story.install_gifts(tree,maps)
    gyms=sinnoh_gyms.install(tree,maps,art)
    campaign=sinnoh_campaign.install(tree,maps,art)
    for m in maps:
        actor_access(m,by_id,adjust=True)
    unreachable=validate_graph(maps)
    required_scripts={a['script'] for registry in (gifts,gyms.actors,campaign.actors) for a in registry.values()}
    actor_audit=audit_actor_reachability(maps,required_scripts=required_scripts)
    surfaces={m['id']:portal_floor(m,{warp_point(o) for o in static_actors(active_objects(m))}) for m in maps}
    portal_audit=list(audit_warp_landings(by_id,surfaces,ELEVATORS))
    climb_audit=list(audit_rock_climbs(by_id,surfaces,{m['id']:m['climb_runs'] for m in maps},
                                     {m['id']:{warp_point(o) for o in active_objects(m)} for m in maps}))
    if unreachable:raise ValueError(f'Unreachable Sinnoh headers: {unreachable}')
    groups_path=tree/'data/maps/map_groups.json';groups=read(groups_path)
    if len(groups['group_order'])!=0x50:raise ValueError('Sinnoh groups must append after Kanto 0x4F')
    for group in range(0x50,0x53):
        name=f'gMapGroup_Sinnoh{group:02X}';groups['group_order'].append(name)
        groups[name]=[m['name'] for m in maps if m['packed']>>8==group]
    pilot.write_json(groups_path,groups)
    tool=tree/'tools/mapjson/mapjson.cpp';body=tool.read_text()
    marker='region != "REGION_HOENN"'
    body=body.replace(marker,marker+''.join(f' && map_name != "{m["name"]}"' for m in maps))
    tool.write_text(body)
    sections_path=tree/'src/data/region_map/region_map_sections.json';sections=read(sections_path)
    section_by_id={s['id']:s for s in sections['map_sections']}
    for m in maps:
        section='MAPSEC_SINNOH_'+section_for(m);m['section']=section
        if section not in section_by_id:
            record=dict(id=section,name=section.removeprefix('MAPSEC_SINNOH_').replace('_',' '),region='REGION_SINNOH',x=0,y=0,width=1,height=1)
            sections['map_sections'].append(record);section_by_id[section]=record
    heals_path=tree/'src/data/heal_locations.json';heals=read(heals_path)
    sandgem_heal=next(h for h in heals['heal_locations'] if h['id']=='HEAL_LOCATION_SINNOH_SANDGEM')
    sandgem_heal.update(x=7,y=4,respawn_x=7,respawn_y=4)
    for m in maps:
        if m['theme']=='Center' and 'legacy_metadata' not in m:
            heal='HEAL_LOCATION_SINNOH_'+m['header'].removesuffix('_POKECENTER_1F')
            m['heal']=heal
            heals['heal_locations'].append(dict(id=heal,map=m['id'],x=7,y=4,respawn_map=m['id'],respawn_npc='1',respawn_x=7,respawn_y=4))
    fly=install_fly(tree,maps,section_by_id,heals['heal_locations'])
    for m in maps:
        if m['theme'] in ('Center','CenterUpper'):
            town=next((town for town in FLY if m['header'].startswith(town+'_')),None)
            if town:m['visit']='FLAG_VISITED_SINNOH_'+town
    if len(heals['heal_locations'])>255:raise ValueError('Regional heal lookup exceeds serialized byte')
    pilot.write_json(heals_path,heals);pilot.write_json(sections_path,sections)
    install_elevator_menus(tree)
    install_engine_hooks(tree)
    avatar=tree/'src/field_player_avatar.c'
    body=avatar.read_text()
    body='#include \"horizon_gba_sinnoh_story.h\"\n'+body
    anchor='    collision = CheckForPlayerAvatarCollision(direction);'
    pos=body.index(anchor,body.index('static bool8 DoForcedMovement(enum Direction direction, void (*moveFunc)(enum Direction))\n{'))
    body=body[:pos]+'    HorizonSinnoh_IceStep(direction);\n'+body[pos:]
    avatar.write_text(body)
    install_state_portals(tree,maps)
    install_saved_map_refresh(tree,maps)
    layouts_path=tree/'data/layouts/layouts.json';layouts=read(layouts_path);by_layout={l['id']:l for l in layouts['layouts']}
    budgets=art.compile(maps)
    gym_registry=gyms.finish()
    campaign_registry=campaign.finish()
    forest=by_header['ETERNA_FOREST']
    if any(not raw&0x8000 and block&0xC00 for raw,block in zip(forest['raw'],forest['blocks'])):
        raise ValueError('Native art covered an Eterna Forest source walking cell')
    for m in maps:
        directory=tree/'data/maps'/m['name'];directory.mkdir(parents=True,exist_ok=True)
        if 'legacy_metadata' not in m:pilot.append(tree/'data/event_scripts.s',f'\t.include "data/maps/{m["name"]}/scripts.inc"')
        map_scripts(tree,m,by_header)
        metadata=export_map(m)
        pilot.write_json(directory/'map.json',metadata)
        layout_id=metadata['layout'];stem='data/layouts/'+m['name']
        suffix='_Native' if 'remodeled_layout' in m else ''
        stem+=suffix
        entry=dict(id=layout_id,name=m['name']+suffix+'_Layout',width=m['width'],height=m['height'],
                   primary_tileset=m['tilesets'][0],secondary_tileset=m['tilesets'][1],layout_version='emerald',
                   blockdata_filepath=stem+'/map.bin',border_filepath=stem+'/border.bin')
        if layout_id in by_layout:by_layout[layout_id].update(entry)
        else:layouts['layouts'].append(entry)
        words(tree/entry['blockdata_filepath'],m['blocks']);words(tree/entry['border_filepath'],[m['border']]*4)
    pilot.write_json(layouts_path,layouts)
    scripts='''HorizonSinnoh_Neutral::
\tmsgbox HorizonSinnoh_PublicText, MSGBOX_NPC
\tend
HorizonSinnoh_PublicText:
\t.string "Welcome to SINNOH!$"
HorizonSinnoh_Offline::
\tmsgbox HorizonSinnoh_OfflineText, MSGBOX_NPC
\tend
HorizonSinnoh_OfflineText:
\t.string "The link facilities are closed.$"
HorizonSinnoh_Nurse::
\tcopyvar VAR_0x800B, VAR_LAST_TALKED
\tcall Common_EventScript_PkmnCenterNurse
\twaitmessage
\twaitbuttonpress
\trelease
\tend
HorizonSinnoh_Mart::
\tlock
\tfaceplayer
\tpokemart HorizonSinnoh_Stock
\trelease
\tend
\t.align 2
HorizonSinnoh_Stock:
\t.2byte ITEM_POKE_BALL, ITEM_POTION, ITEM_ANTIDOTE, ITEM_PARALYZE_HEAL, ITEM_REPEL, ITEM_NONE
'''
    for label,header,destination in (('Iron','IRON_ISLAND','IRON ISLAND'),('Canalave','CANALAVE_CITY','CANALAVE CITY')):
        m=by_header[header];x,y=m['boat_landing']
        scripts+=f'''HorizonSinnoh_{label}Boat::
\tlock
\tfaceplayer
\tmsgbox HorizonSinnoh_{label}BoatText, MSGBOX_YESNO
\tgoto_if_eq VAR_RESULT, NO, HorizonSinnoh_BoatCancel
\twarp {m["id"]}, 255, {x}, {y}
\twaitstate
\trelease
\tend
HorizonSinnoh_{label}BoatText:
\t.string "Sail to {destination}?$"
'''
    scripts+='HorizonSinnoh_BoatCancel:\n\trelease\n\tend\n'
    (tree/'data/scripts/horizon_sinnoh.inc').write_text(scripts)
    pilot.append(tree/'data/event_scripts.s','\t.include "data/scripts/horizon_sinnoh.inc"')
    wild_path=tree/'src/data/wild_encounters.json';wild=read(wild_path);active={m['id'] for m in maps}
    for g in wild['wild_encounter_groups']:
        g['encounters']=[e for e in g.get('encounters',[]) if e.get('map') not in active]
    pilot.write_json(wild_path,wild)
    count=m3.install_encounters(tree,donor,[dict(name=m['name'].removeprefix('Sinnoh_'),encounter=m['encounter']) for m in maps])
    if count!=428:raise ValueError(f'Expected 107 timed wild headers, got {count//4}')
    report=dict(campaign_registry=campaign_registry,gym_registry=gym_registry,gift_registry=gifts,trainer_registry=trainer_registry,status='runtime_maps_installed',map_count=len(maps),legacy_count=14,excluded_header_count=239,
                excluded_warps=excluded,sealed_boundaries=sealed_boundaries,unreachable_maps=unreachable,
                tilesets=budgets,palette_policy=art.palette_policy,fly=fly,harbor=harbor,portal_audit=portal_audit,
                actor_audit=actor_audit,rock_climb_audit=climb_audit,
                distortion_connections=distortion,elevators=ELEVATORS,wild_header_count=count//4,
                heal_count=len(heals['heal_locations']),source_behavior_count=87,
                fishing_projection={'old_rod':[0,4],'good_rod':[0,2,4],'super_rod':[0,1,2,3,4],
                                    'native_rate':25,'source_rates':{m['id']:{rod:read(donor/f'res/field/encounters/{m["encounter"]}.json')[rod+'_rate']
                                                for rod in ('old_rod','good_rod','super_rod')} for m in maps if m['encounter']!='ENCOUNTERS_NONE'}},
                maps={m['id']:dict(packed_id=m['packed'],stable_id=m['stable'],header=m['header'],width=m['width'],height=m['height'],
                     deferred_field_obstacles=m.get('deferred_field_obstacles', []),
                     section=m['section'],theme=m['theme'],outside=m['outside'],tilesets=m['tilesets'],warps=m['warps'],connections=m['connections'],
                     state_portals=m['state_portals'],
                     stamps=m['stamps'],source_events=m['source_events'],origin=m['origin'],
                     object_events=export_map(m)['object_events']) for m in maps})
    pilot.write_json(tree/'m4-sinnoh-runtime-budget.json',report)
    return report


# Called only by the M5 final pass. Section keys and ordering are save ABI.
M5_SECTION_NAMES = {
    "JUBILIFE_TV_2F_GALLERY": "JUBILIFE TV GALLERY",
    "JUBILIFE_TV_ELEVATOR": "JUBILIFE TV LIFT",
    **{f"TEAM_GALACTIC_ETERNA_BUILDING_{i}F": f"ETERNA GALACTIC {i}F" for i in range(1, 5)},
    "VEILSTONE_STORE_ELEVATOR": "VEILSTONE LIFT",
    "GRAND_LAKE_VALOR_LAKEFRONT_EAST_HOUSE": "VALOR EAST HOUSE",
    "GRAND_LAKE_VALOR_LAKEFRONT_WEST_HOUSE": "VALOR WEST HOUSE",
    "POKEMON_MANSION_MAIDS_ROOM": "MANSION MAIDS' ROOM",
    "POKEMON_MANSION_OFFICE": "MANSION OFFICE",
    "GRAND_LAKE_ROUTE_213_LOBBY": "GRAND LAKE LOBBY",
    "GRAND_LAKE_ROUTE_213_EAST_HOUSE": "GRAND LAKE E HOUSE",
    "GRAND_LAKE_ROUTE_213_NORTHWEST_HOUSE": "GRAND LAKE NW HOUSE",
    "GRAND_LAKE_ROUTE_213_NORTHEAST_HOUSE": "GRAND LAKE NE HOUSE",
    "VISTA_LIGHTHOUSE_ELEVATOR": "VISTA LIGHT LIFT",
}
