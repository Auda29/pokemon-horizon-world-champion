"""M4-only playable Platinum Gym adaptations and five persistent Barry duels.

The linked tile table is generated after native art packing. Dynamic cells use
those exact banks; collision, elevation and art are always written together.
"""
import json
import re
from dataclasses import replace
from . import pilot
from .m3 import object_event

PREFIX = 'HorizonSinnoh_'
GYMS = (
    ('Roark', 'ROARK', 'OREBURGH_CITY_GYM', 'STEALTH_ROCK', 'Coal', 'HIKER'),
    ('Gardenia', 'GARDENIA', 'ETERNA_CITY_GYM', 'GRASS_KNOT', 'Forest', 'WOMAN_1'),
    ('Fantina', 'FANTINA', 'HEARTHOME_CITY_GYM_LEADER_ROOM', 'SHADOW_CLAW', 'Relic', 'WOMAN_2'),
    ('Maylene', 'MAYLENE', 'VEILSTONE_CITY_GYM', 'DRAIN_PUNCH', 'Cobble', 'WOMAN_1'),
    ('Wake', 'WAKE', 'PASTORIA_CITY_GYM', 'BRINE', 'Fen', 'SAILOR'),
    ('Byron', 'BYRON', 'CANALAVE_CITY_GYM', 'FLASH_CANNON', 'Mine', 'MAN_2'),
    ('Candice', 'CANDICE', 'SNOWPOINT_CITY_GYM', 'AVALANCHE', 'Icicle', 'WOMAN_1'),
    ('Volkner', 'VOLKNER', 'SUNYSHORE_CITY_GYM_ROOM_3', 'CHARGE_BEAM', 'Beacon', 'MAN_2'),
)
FANTINA = ('HEARTHOME_CITY_GYM_ENTRANCE_ROOM', 'HEARTHOME_CITY_GYM_TRAINER_ROOM_1',
           'HEARTHOME_CITY_GYM_TRAINER_ROOM_2', 'HEARTHOME_CITY_GYM_LEADER_ROOM')
GEARS = tuple('SUNYSHORE_CITY_GYM_ROOM_' + str(i) for i in (1, 2, 3))
BARRY = (
    ('203', 'BARRY_203', 'ROUTE_203', (12, 12), 0),
    ('Hearthome', 'BARRY_HEARTHOME', 'HEARTHOME_CITY', (55, 53), 3),
    ('Pastoria', 'BARRY_PASTORIA', 'PASTORIA_CITY', (16, 29), 4),
    ('Canalave', 'BARRY_CANALAVE', 'CANALAVE_CITY', (15, 41), 5),
    ('League', 'BARRY_LEAGUE', 'POKEMON_LEAGUE_NORTH_POKECENTER_1F', (11, 12), 8),
)
# Index order is an ABI shared with the generated C table.
TILES = (
    ('floor', 'RUSTBORO_CITY_GYM', 0x201, 0),
    ('wall', 'RUSTBORO_CITY_GYM', 0x222, 0),
    ('arm', 'FORTREE_CITY_GYM', 0x226, 0),
    ('water', 'SOOTOPOLIS_CITY_GYM_1F', 0x206, 0),
    ('bridge', 'FORTREE_CITY_GYM', 0x224, 0),
    ('ice', 'SHOAL_CAVE_LOW_TIDE_ICE_ROOM', 0x38D, 0x20),
    ('snow', 'RUSTBORO_CITY', 0x111, 0),
    ('ball', 'RUSTBORO_CITY', 0x1EA, 0),
    ('tire', 'FORTREE_CITY_GYM', 0x220, 0),
    ('bag', 'DEWFORD_TOWN_GYM', 0x228, 0),
    ('node', 'MOSSDEEP_CITY_GYM', 0x274, 0),
    ('yellow', 'MOSSDEEP_CITY_GYM', 0x254, 0),
    ('green', 'MOSSDEEP_CITY_GYM', 0x264, 0),
    ('blue', 'MOSSDEEP_CITY_GYM', 0x25C, 0),
    ('lamp', 'DEWFORD_TOWN_GYM', 0x244, 0),
    ('symbol', 'MOSSDEEP_CITY_GYM', 0x258, 0),
)


ROOM_ART = {
    0: {'floor':('GRANITE_CAVE_1F',0x201), 'wall':('GRANITE_CAVE_1F',0x219), 'bridge':('GRANITE_CAVE_1F',0x205)},
    1: {'floor':('FORTREE_CITY_GYM',0x203), 'wall':('FORTREE_CITY_GYM',0x222)},
    2: {'floor':('DEWFORD_TOWN_GYM',0x201), 'wall':('DEWFORD_TOWN_GYM',0x203)},
    3: {'floor':('DEWFORD_TOWN_GYM',0x201), 'wall':('DEWFORD_TOWN_GYM',0x203)},
    4: {'floor':('SOOTOPOLIS_CITY_GYM_1F',0x201), 'wall':('SOOTOPOLIS_CITY_GYM_1F',0x21C)},
    5: {'floor':('MOSSDEEP_CITY_GYM',0x201), 'wall':('MOSSDEEP_CITY_GYM',0x206)},
    6: {'wall':('SHOAL_CAVE_LOW_TIDE_ICE_ROOM',0x378), 'ball':('SHOAL_CAVE_LOW_TIDE_ICE_ROOM',0x37D)},
    7: {'floor':('MOSSDEEP_CITY_GYM',0x203), 'wall':('MOSSDEEP_CITY_GYM',0x206)},
}


def actor_floor_states(m):
    """Potential live dry surfaces, matching GymLoad's clock/water/gear writes.

    Audit coherent orientations separately: a union of moving bridges would
    invent crossings that never exist. Other rooms' authored base geometry is
    their solved dry surface (bags and snowballs only remove obstacles).
    """
    gym=m.get('gym')
    if gym not in (1,4,7):return [m]
    result=[]
    for state in range(3 if gym==4 else 4):
        blocks=list(m['blocks']);w=m['width']
        def cell(x,y,solid=False,elevation=3):blocks[y*w+x]=elevation<<12 | (0x400 if solid else 0)
        if gym==1:
            for y in range(9,18):
                for x in range(8,17):cell(x,y,True)
            for y in range(12,15):
                for x in range(11,14):cell(x,y)
            for y in range(15,18):cell(11,y)
            for d,(dx,dy) in enumerate(((1,0),(0,1),(-1,0),(0,-1))):
                for radius in range(2,5):cell(12+dx*radius,13+dy*radius,d!=state)
            cell(12,8,state!=3)
        elif gym==4:
            shore=(12,10,8)[state];bridge=(5,12,19)[state]
            for y in range(8,17):
                for x in range(2,23):cell(x,y,y>=shore,1 if y>=shore else 3)
            for y in range(shore,17):cell(bridge,y)
            for x in range(2,23):cell(x,17)
            for x,y in ((5,19),(13,11),(20,9)):cell(x,y,True)
            for x,y in ((12,11),(19,9)):cell(x,y)
        else:
            part=m['gym_part'];exit_x=(12,16,8)[part]
            for y in range(8,15):
                for x in range(2,23):cell(x,y,True,1)
            for y in range(10,13):
                for x in range(11,14):cell(x,y)
            for y in range(13,16):cell(13,y,elevation=15)
            if part:
                for y in range(8,11):cell(exit_x,y,elevation=15)
            dx,dy=((0,1),(0,-1),(1,0),(-1,0))[state]
            for radius in range(2,5):cell(12+dx*radius,11+dy*radius,elevation=15)
            for x in range(2,23):cell(x,7,True)
            cell(exit_x,7,state!=part+1,15)
        result.append(dict(m,blocks=blocks))
    return result


class Gyms:
    def __init__(self, tree, maps, art):
        self.tree, self.maps, self.art = tree, maps, art
        self.by = {m['header']: m for m in maps}
        self.scripts, self.actors, self.rooms = [], {}, []

    def emit(self, label, body):
        self.scripts.append(f'{PREFIX}{label}::\n{body}')

    def say(self, label, text):
        self.emit(label + 'Text', f'\t.string "{text}$"\n')
        return f'\tmsgbox {PREFIX}{label}Text, MSGBOX_DEFAULT\n'

    def call(self, operation, value=0):
        return f'\tsetvar VAR_0x8004, {value}\n\tspecialvar VAR_RESULT, {PREFIX}{operation}\n'

    def actor(self, header, label, point, graphic, **fields):
        m = self.by[header]
        m['objects'] = [o for o in m['objects'] if (o['x'], o['y']) != point]
        m['objects'].append(object_event(*point, graphic, PREFIX + label) | fields)
        self.actors[label] = dict(map=m['id'], x=point[0], y=point[1], script=PREFIX+label)

    def sign(self, m, point, label):
        m['bgs'].append(dict(type='sign', x=point[0], y=point[1], elevation=0,
                             player_facing_dir='BG_EVENT_PLAYER_FACING_ANY', script=PREFIX+label))

    def cell(self, m, p, tile='floor', solid=False, elevation=3):
        _, layout, n, behavior = next(t for t in TILES if t[0] == tile)
        layout,n=ROOM_ART.get(m.get('gym'),{}).get(tile,(layout,n))
        self.art.cell(m, p, layout, n, behavior=behavior,
                      block=elevation*0x1000 + (0x400 if solid else 0))

    def room(self, header, gym, part=0):
        m = self.by[header]
        m.update(width=25, height=25, blocks=[0x3400]*625, raw=[0x8000]*625,
                 art={}, footprints={}, stamps=[], objects=[], bgs=[], gym=gym, gym_part=part)
        # A separate palette family per Gym keeps complete native assemblies
        # within the seven secondary palettes without changing source colors.
        m['theme'] = 'Gym' + str(gym)
        for y in range(25):
            for x in range(25):
                floor = 2 <= x <= 22 and 3 <= y <= 22
                self.cell(m, (x, y), ('snow' if gym==6 else 'floor') if floor else 'wall', not floor)
                if floor: m['raw'][y*25+x] = 0
        # Inaccessible prototypes allocate every runtime state in this bank.
        for x, tile in enumerate(TILES): self.cell(m, (x, 0), tile[0], True)
        m['source_floor'] = tuple(not b & 0xC00 for b in m['blocks'])
        self.rooms.append(m)
        return m

    def barrier(self, m, y, gaps=()):
        for x in range(2, 23): self.cell(m, (x,y), 'wall', x not in gaps)

    def gym_scripts(self):
        for badge, (name, code, header, tm, title, graphic) in enumerate(GYMS):
            actor = 'Leader' + name
            trainer = 'TRAINER_HORIZON_SINNOH_' + code
            intro = self.say(actor+'Intro', name.upper()+r': Show me your team!')
            defeat = self.say(actor+'Defeat', r'A superb battle!')
            self.emit(actor, '\tlock\n\tfaceplayer\n' + self.call('GymReady', badge)
                      + '\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_GymLocked\n'
                      + f'\tgoto_if_defeated {trainer}, {PREFIX}{actor}Reward\n' + intro
                      + f'\ttrainerbattle_no_intro {trainer}, {PREFIX}{actor}DefeatText\n'
                      + f'\tgoto {PREFIX}{actor}Reward\n')
            self.emit(actor+'Reward', self.call('GymReward', badge)
                      + '\tgoto_if_eq VAR_RESULT, 0, HorizonSinnoh_GymFull\n'
                      + f'\tgoto_if_eq VAR_RESULT, 3, {PREFIX}{actor}Rematch\n'
                      + self.say(actor+'Badge', f'The {title.upper()} BADGE is yours!\\nReceived TM {tm.replace("_", " ")}!')
                      + '\trelease\n\tend\n')
            self.emit(actor+'Rematch', self.say(actor+'Rematch', 'Would you like a rematch?').replace('MSGBOX_DEFAULT','MSGBOX_YESNO')
                      + '\tgoto_if_eq VAR_RESULT, NO, HorizonSinnoh_GymEnd\n'
                      # Preserve the career defeat bit during rematches. The
                      # no-intro command launches even an already won trainer.
                      + f'\ttrainerbattle_no_intro {trainer}, {PREFIX}{actor}DefeatText\n'
                      + '\trelease\n\tend\n')
            self.actor(header, actor, (12,5), graphic)
        self.emit('GymLocked', self.say('GymLocked', r'Finish the earlier SINNOH GYMS\nand the local Gym task first.')+'\trelease\n\tend\n')
        self.emit('GymFull', self.say('GymFull', r'Your BADGE is safe! The BAG is full.\nMake room for your TM and return.')+'\trelease\n\tend\n')
        self.emit('GymEnd','\trelease\n\tend\n')

    def introductions(self):
        self.emit('RoarkDemoRock',self.say('RoarkDemoRock',r'ROARK will demonstrate\nROCK SMASH here.')+'\tend\n')
        for label, header, point, gfx, bit, text in (
            ('MineRoark','OREBURGH_MINE_B2F',(12,12),'HIKER',128,r'ROARK: Watch ROCK SMASH!\nNow I will return to my GYM.'),
            ('ContestFantina','CONTEST_HALL_LOBBY',(6,6),'WOMAN_2',129,r'FANTINA: Follow the lamp symbols\nin my GYM. No FLASH is needed!'),
            ('Flint','SUNYSHORE_CITY',(36,38),'MAN_2',130,r'FLINT: VOLKNER is at the\nVISTA LIGHTHOUSE. Go meet him!'),
            ('LighthouseVolkner','VISTA_LIGHTHOUSE',(12,6),'MAN_2',131,r'VOLKNER: A challenger!\nI will see you at my GYM.'),
        ):
            self.actor_near(header,label,point,gfx)
            m=self.by[header]
            extra=''
            if label in ('MineRoark','ContestFantina','LighthouseVolkner'):
                mirror={'MineRoark':0x4E5,'ContestFantina':0x4E6,'LighthouseVolkner':0x4E7}[label]
                m['objects'][-1]['flag']=f'FLAG_HORIZON_SINNOH_MIRROR_{mirror:X}'
                extra='\tremoveobject VAR_LAST_TALKED\n'
            if label=='MineRoark':
                actor=m['objects'][-1];p=(actor['x']+1,actor['y'])
                blocked={(o['x'],o['y']) for o in m['objects']}|{(w['x'],w['y']) for w in m['warps']}
                if p not in blocked and not m['blocks'][p[1]*m['width']+p[0]]&0xC00:
                    m['objects'].append(object_event(*p,'BREAKABLE_ROCK','HorizonSinnoh_RoarkDemoRock')|{'flag':'FLAG_HORIZON_SINNOH_MIRROR_4E8'})

            self.emit(label,'\tlock\n\tfaceplayer\n'+self.call('MeetLeader',bit)
                      +'\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_GymLocked\n'+self.say(label,text)+extra+'\trelease\n\tend\n')

    def actor_near(self, header, label, point, gfx):
        from .sinnoh_runtime_maps import public_actor_floor
        m = self.by[header]
        occupied = {(o['x'],o['y']) for o in m['objects']} | {(w['x'],w['y']) for w in m['warps']}
        public = public_actor_floor(m,{room['id']:room for room in self.maps})
        candidates = [(x,y) for y in range(1,m['height']-1) for x in range(1,m['width']-1)
                      if (x,y) in public and (x,y) not in occupied and not m['blocks'][y*m['width']+x]&0xC00
                      and m['blocks'][y*m['width']+x]>>12==3
                      and any((x+dx,y+dy) in public and (x+dx,y+dy) not in occupied and not m['blocks'][(y+dy)*m['width']+x+dx]&0xC00
                              for dx,dy in ((0,1),(0,-1),(1,0),(-1,0)))]
        if not candidates:raise ValueError(f'{header}: no public actor placement for {label}; floor={len(public)}')
        p=min(candidates,key=lambda p:(abs(p[0]-point[0])+abs(p[1]-point[1]),p))
        self.actor(header,label,p,gfx)

    def install(self):
        path=self.tree/'include/constants/tms_hms.h'
        body=path.read_text()
        needle='#define HORIZON_JOHTO_TM(F) F(ROOST) F(U_TURN)'
        if body.count(needle)!=1: raise ValueError('Missing M4 TM append anchor')
        path.write_text(body.replace(needle,needle+' '+' '.join('F('+g[3]+')' for g in GYMS)))
        items=self.tree/'src/data/items.h'
        body=items.read_text()
        for i,g in enumerate(GYMS,53):
            pattern=rf'(\[ITEM_TM{i}\] =\s*\{{.*?\.description = )COMPOUND_STRING\(\"\?\?\?\?\?\"\), // Todo'
            body,count=re.subn(pattern,lambda m:m[1]+'COMPOUND_STRING(\"Teaches '+g[3].replace('_',' ').title()+'.\"),',body,flags=re.S)
            if count!=1: raise ValueError('Missing Sinnoh TM description slot')
        items.write_text(body)
        flags=self.tree/'include/constants/flags.h'
        body=flags.read_text()
        for f in range(0x4E5,0x4F0):
            body,count=re.subn(rf'^#define FLAG_UNUSED_0x{f:X}\s+0x{f:X}[^\n]*$',f'#define FLAG_HORIZON_SINNOH_MIRROR_{f:X} 0x{f:X}',body,flags=re.M)
            if count!=1: raise ValueError('Sinnoh puzzle mirror already occupied')
        flags.write_text(body)
        # Preserve exterior reciprocal destinations before remodeling the rooms.
        for badge, (_,_,header,*_) in enumerate(GYMS):
            if badge in (2,7): continue
            m=self.room(header,badge)
            m['warps'][0].update(x=12,y=22)
        for part, header in enumerate(FANTINA): self.room(header,2,part)
        for part, header in enumerate(GEARS): self.room(header,7,part)
        # Keep every existing event index valid for imported destination warps.
        # All old shortcut indices now land at a safe earlier landing.
        for part,header in enumerate(FANTINA):
            m=self.by[header]
            for i,w in enumerate(m['warps']):
                if w['dest_map']==self.by['HEARTHOME_CITY']['id']:
                    w.update(x=12,y=22)
                else:
                    w.update(x=4+3*i,y=3)
                    w.update(dest_map=self.by[FANTINA[max(0,part-1)]]['id'],dest_warp_id=0)
            # Index 0 is the return/arrival landing, except the entrance whose
            # city return is retained at its original index 3.
            if part:
                m['warps'][0].update(x=12,y=22,dest_map=self.by[FANTINA[part-1]]['id'],dest_warp_id=1)
            if part<3:
                m['warps'][1].update(x=6 if part%2 else 12,y=3,dest_map=self.by[FANTINA[part+1]]['id'],dest_warp_id=0)
            self.sign(m,(12,15),'Lamp'+str(part))
            self.cell(m,(12,15),'lamp')
            for x in (6,12,18): self.cell(m,(x,6),'symbol' if x==(12 if part%2==0 else 6) else 'node')
            self.emit('Lamp'+str(part),'\tlock\n'+self.call('GymSwitch',40+part)
                      +self.say('Lamp'+str(part),r'The lamp lights a four-tile radius.\nMatch the BLUE arrow above!')+'\trelease\n\tend\n')
        for part,header in enumerate(GEARS):
            m=self.by[header];m['warps'][0].update(x=12,y=22)
            if part<2:m['warps'][1].update(x=12,y=3)
            self.sign(m,(12,17),'Gear'+str(part));self.cell(m,(12,17),'node',True)
            self.emit('Gear'+str(part),'\tlock\n'+self.call('GymSwitch',70+part)+'\tspecial DrawWholeMapView\n\trelease\n\tend\n')
        roark=self.by[GYMS[0][2]]
        for y,gap in ((16,7),(11,17),(8,12)):self.barrier(roark,y,(gap,));self.cell(roark,(gap,y),'bridge')
        for i,p in enumerate(((6,18),(18,13))):
            label='TerraceTrainer'+str(i);symbol='TRAINER_HORIZON_SINNOH_TERRACE_'+str(i)
            self.actor(roark['header'],label,p,'HIKER')
            self.say(label+'Defeat','Rock-solid teamwork!')
            self.emit(label,'\tlock\n\tfaceplayer\n'+f'\tgoto_if_defeated {symbol}, HorizonSinnoh_GymEnd\n'
                      +f'\ttrainerbattle_no_intro {symbol}, {PREFIX}{label}DefeatText\n\trelease\n\tend\n')
        # Gardenia's four spokes terminate in trainers, then the leader lane.
        garden=self.by[GYMS[1][2]];self.barrier(garden,8,(12,))
        for p in ((4,10),(5,10),(20,10),(21,10),(4,16),(20,16)):
            self.art.cell(garden,p,'RUSTBORO_CITY',4,behavior=0,block=0x3000)
        for index,p in enumerate(((17,13),(14,18),(7,13))):
            label='ClockTrainer'+str(index);symbol='TRAINER_HORIZON_SINNOH_CLOCK_'+str(index)
            self.actor(garden['header'],label,p,'LASS')
            self.say(label+'Defeat','The clock turns!')
            self.emit(label,'\tlock\n\tfaceplayer\n'+f'\tgoto_if_defeated {symbol}, {PREFIX}{label}Won\n'
                      +f'\ttrainerbattle_no_intro {symbol}, {PREFIX}{label}DefeatText\n'
                      +f'\tgoto {PREFIX}{label}Won\n')
            self.emit(label+'Won',self.call('ClockWin',index)+'\tspecial DrawWholeMapView\n\trelease\n\tend\n')
        maylene=self.by[GYMS[3][2]];self.barrier(maylene,8,(8,16))
        for index,x in enumerate((8,16)):
            self.actor(maylene['header'],'Bag'+str(index),(x,16),'BIRCHS_BAG')
            self.emit('Bag'+str(index),'\tlock\n'+self.call('GymSwitch',30+index)+'\tspecial DrawWholeMapView\n\trelease\n\tend\n')
        wake=self.by[GYMS[4][2]]
        for i,p in enumerate(((5,19),(13,11),(20,9))):
            self.cell(wake,p,('yellow','green','blue')[i],True);self.sign(wake,p,'Water'+str(i))
            self.emit('Water'+str(i),'\tlock\n'+self.call('GymSwitch',50+i)
                      +'\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_WaterHint\n'
                      +'\tspecial DrawWholeMapView\n\trelease\n\tend\n')
        self.emit('WaterHint',self.say('WaterHint',r'Use the marked stair side.\nRaise GREEN before BLUE.')+'\trelease\n\tend\n')
        byron=self.by[GYMS[5][2]]
        for y in (16,8): self.barrier(byron,y)
        for y in range(9,16): self.cell(byron,(12,y),'wall',True)
        lifts=(((6,19),(6,12)),((18,19),(18,12)),((18,10),(12,6)))
        first=len(byron['warps'])
        for i,(a,b) in enumerate(lifts):
            for side,p in enumerate((a,b)):
                self.cell(byron,p,'node')
                byron['warps'].append(dict(x=p[0],y=p[1],elevation=0,dest_map=byron['id'],dest_warp_id=first+2*i+1-side))
        candice=self.by[GYMS[6][2]]
        self.barrier(candice,8,(8,16))
        for x in (8,16):
            # A legal side landing permits a wrong-side bump while its north
            # wall prevents bypassing the snowball's leader lane.
            self.cell(candice,(x-1,8),'snow')
            self.cell(candice,(x-1,7),'wall',True)
            for y in range(9,20):self.cell(candice,(x,y),'ice')
            self.cell(candice,(x,20),'snow')
        for m in self.rooms:
            for w in m['warps']:
                p=(w['x'],w['y'])
                m['blocks'][p[1]*m['width']+p[0]] &= ~0xC00
                m['art'][p]=replace(m['art'][p],behavior=0x61)  # MB_LADDER
            m['art']={p:replace(r,preserve_palette_indices=False) for p,r in m['art'].items()}
        self.gym_scripts();self.introductions()
        for i,(name,code,header,p,needs) in enumerate(BARRY):
            label='Barry'+name;symbol='TRAINER_HORIZON_SINNOH_'+code
            self.actor_near(header,label,p,'RIVAL_BRENDAN_NORMAL')
            self.say(label+'Defeat',r'BARRY: I will train even harder!')
            self.emit(label,'\tlock\n\tfaceplayer\n'+self.call('BarryReady',i)
                      +'\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_GymLocked\n'
                      +f'\tgoto_if_defeated {symbol}, {PREFIX}{label}Done\n'
                      +self.say(label+'Intro',r'BARRY: Let us see who is stronger!')
                      +f'\ttrainerbattle_no_intro {symbol}, {PREFIX}{label}DefeatText\n'
                      +f'\tgoto {PREFIX}{label}Done\n')
            self.emit(label+'Done',self.say(label+'Done',r'BARRY: Next time I will win!')+'\trelease\n\tend\n')
        self.emit('GymEnterScript', '\tspecial HorizonSinnoh_GymEnter\n\tend\n')
        self.emit('GymLoadScript', '\tspecial HorizonSinnoh_GymLoad\n\tend\n')
        (self.tree/'data/scripts/horizon_sinnoh_gyms.inc').write_text('\n'.join(self.scripts))
        pilot.append(self.tree/'data/event_scripts.s','\t.include "data/scripts/horizon_sinnoh_gyms.inc"')
        specials=('GymReady','GymReward','GymEnter','GymLoad','GymSwitch','ClockWin','MeetLeader','BarryReady')
        pilot.append(self.tree/'data/specials.inc','\n'.join('\tdef_special '+PREFIX+s for s in specials))
        parties=[]
        header=self.tree/'include/horizon_gba_trainer_ids.h'
        for i in range(5):
            symbol='TRAINER_HORIZON_SINNOH_'+('CLOCK_'+str(i) if i<3 else 'TERRACE_'+str(i-3))
            pilot.append(header,f'#define {symbol} {1967+i}')
            name,cls,gender,species=('Clock','Lass','Female','Budew') if i<3 else ('Terrace','Hiker','Male','Geodude')
            parties.append(f'\n=== {symbol} ===\nName: {name}\nClass: {cls}\nPic: {cls}\nGender: {gender}\nAI: Basic Trainer\n\n{species}\nLevel: 12\n')
        for path in ('src/data/trainers.party','test/battle/trainer_control.party'):pilot.append(self.tree/path,'\n'.join(parties))
        return self

    def finish(self):
        rows=[]
        for m in self.rooms:
            tiles=[m['blocks'][i]&1023 for i in range(len(TILES))]
            rows.append('    {0x%04X, %d, %d, {%s}},' % (m['packed'],m['gym'],m['gym_part'],','.join(map(str,tiles))))
        (self.tree/'include/horizon_sinnoh_gym_tiles.h').write_text(
            '/* Generated from packed native map banks. */\nstatic const struct SinnohGym sSinnohGyms[] = {\n'+'\n'.join(rows)+'\n};\n')
        registry_path=self.tree/'m4-sinnoh-campaign-registry.json'
        registry=json.loads(registry_path.read_text())
        registry.update(status='gyms_and_barry_implemented_pending_release',gym_actors=self.actors,
                        gyms=[dict(name=g[0],map=self.by[g[2]]['id'],badge=i,tm=g[3],tm_receipt=176+i) for i,g in enumerate(GYMS)],
                        puzzle_rooms=[dict(map=m['id'],gym=m['gym'],part=m['gym_part']) for m in self.rooms],
                        pending=['galactic_lakes_distortion','sinnoh_league_and_hall','campaign_release_verification'])
        pilot.write_json(registry_path,registry)
        return dict(actors=self.actors,gyms=registry['gyms'],rooms=registry['puzzle_rooms'])


def install(tree,maps,art):
    return Gyms(tree,maps,art).install()
