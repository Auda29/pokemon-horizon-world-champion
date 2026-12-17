"""Original M5 fixtures for Kanto's adapted facilities."""

from .johto_polish_m5 import Bank, write_words
from .m3 import object_event, write_json
from .native_assembly import NativeLayout
from .scenery_m5 import Scene, fixture, label, tile
from .sinnoh_polish_m5 import COLLISION, CREAM, INK, MASK, RUSSET, Artwork, PrimaryOverflow, SecondaryArt, StagedMap, read

ADAPTED = (
    ('KAN-P1-001','FuchsiaCity_Gym_Frlg',(7,13)),
    ('KAN-P1-002','Kanto_LavenderTown_RadioTower_1F',(7,4)),
    ('KAN-P1-003','Kanto_SaffronCity_MagnetTrainStation_1F',(7,4)),
    ('KAN-P1-004','SeafoamIslands_B4F_Frlg',(15,11)),
    ('KAN-P2-003','PowerPlant_Frlg',(5,35)),
    ('KAN-P2-004','Kanto_VermilionCity_HarborGate',(7,4)),
)


def actor(scene, point, graphics, label_):
    m=scene.map;x,y=point
    candidates=sorted(((x+dx,y+dy) for dx in range(-4,5) for dy in range(-4,5)),
                      key=lambda p:(abs(p[0]-x)+abs(p[1]-y),p[1],p[0]))
    for p in candidates:
        if (m.inside(p) and not m.block(p)&COLLISION and p not in m.occupied
                and scene.safe_solid((p,)) and scene.connected(scene.actor_cells | {p})):
            elevation=m.block(p)>>12
            obj=object_event(*p,graphics,'HorizonKanto_Neutral')
            obj['elevation']=elevation
            m.events['object_events'].append(obj);m.occupied.add(p)
            scene.actor_cells.add(p)
            scene.fixtures.append(dict(kind=label_,local_id=len(m.events['object_events']),position=p))
            return p
    raise ValueError(f'{m.header}: no safe place for {label_}')


def adapted_scene(scene, name):
    m,a=scene.map,scene.art
    if name=='FuchsiaCity_Gym_Frlg':
        leader, = (event for event in m.events['object_events']
                   if event['script']=='HorizonKanto_Janine')
        disguise=leader['graphics_id'].removeprefix('OBJ_EVENT_GFX_')
        for p in ((3,6),(11,6),(3,15),(11,15)):
            actor(scene,p,disguise,'Janine disguise')
    elif name=='Kanto_LavenderTown_RadioTower_1F':
        scene.fixture((3,4),fixture(a,'desk',3),'broadcast desk')
        scene.fixture((11,3),fixture(a,'machine'),'equipment rack')
        scene.fixture((11,6),label(a,'STAFF',3),'restricted stair barrier')
        actor(scene,(10,6),'MAN_1','security guard')
        # A staircase behind the guard, explicitly inside the restricted area.
        scene.fixture((12,2),fixture(a,'column',1),'stair tower',radius=2)
    elif name=='Kanto_SaffronCity_MagnetTrainStation_1F':
        for p in ((4,5),(10,5)):
            scene.fixture(p,fixture(a,'turnstile',2),'ticket turnstile',radius=2)
        scene.fixture((10,3),label(a,'TRAIN',3),'platform direction sign',radius=2)
        from .johto_landmarks_m5 import GOLD
        from .visual_cohesion_m5 import lane_arrow

        stripe = a.image.new("RGBA", (16, 16))
        draw = a.draw(stripe)
        draw.line((0, 10, 15, 10), fill=INK, width=4)
        draw.line((0, 11, 15, 11), fill=GOLD, width=2)
        draw.line((1, 8, 8, 8), fill=CREAM)
        for x in range(5, 11):
            scene.stamp(x, 4, stripe, overlay=True, skip_events=False)
        marker = lane_arrow(a, a.image.new("RGBA", (16, 16)), GOLD).rotate(180)
        for x in (7, 8):
            scene.stamp(x, 5, marker, overlay=True)
    elif name=='SeafoamIslands_B4F_Frlg':
        for y in range(7,13):
            for x in range(11,22):
                p=x,y;b=m.block(p)
                if p not in m.warps and not b&COLLISION and m.attribute(b&MASK)&255 in (0,8):
                    scene.stamp(x,y,tile(a,'rug'),skip_events=False)
        insignia=tile(a,'rug').copy();d=a.draw(insignia)
        d.ellipse((1,1,14,14),fill=CREAM,outline=INK)
        d.pieslice((1,1,14,14),180,360,fill=RUSSET,outline=INK)
        d.line((2,7,13,7),fill=INK,width=2)
        d.ellipse((5,5,10,10),fill=CREAM,outline=INK)
        scene.stamp(15,10,insignia)
        for p in ((11,7),(20,7),(11,11),(20,11)):
            scene.fixture(p,fixture(a,'column',1),'Gym stone pillar',radius=2)
        for p in ((13,10),(18,10)):
            scene.fixture(p,fixture(a,'statue',1),'Gym statue',radius=2)
        actor(scene,(17,11),'MAN_1','Gym guide')
        actor(scene,(12,9),'MAN_1','Gym attendant')
    elif name=='PowerPlant_Frlg':
        scene.fixture((3,33),fixture(a,'console'),'operating generator console',radius=3)
        scene.fixture((8,33),fixture(a,'desk'),'repair bench',radius=3)
        actor(scene,(8,35),'SCIENTIST_1','repair technician')
    elif name=='Kanto_VermilionCity_HarborGate':
        scene.fixture((4,4),fixture(a,'barrier',2),'boarding barrier',radius=2)
        scene.fixture((10,4),fixture(a,'barrier',2),'boarding barrier',radius=2)
        for y in range(2,7):
            for x in (7,8):
                p=x,y
                if p not in m.warps and not m.block(p)&COLLISION:
                    scene.stamp(x,y,tile(a,'deck'),skip_events=False)
        scene.fixture((10,2),label(a,'FERRY',3),'boarding sign',radius=2)
    result=scene.receipt()
    result['actors_added']=sum('local_id' in row for row in scene.fixtures)
    if name=='FuchsiaCity_Gym_Frlg':result['cells']=0
    return result


def convert(tree):
    findings={}
    entries={e['id']:e for e in read(tree/'data/layouts/layouts.json')['layouts']}
    banks={};metadata=[]
    for finding,name,anchor in ADAPTED:
        path=tree/'data/maps'/name/'map.json';events=read(path);entry=entries[events['layout']]
        native=NativeLayout.read(tree,entry['id'])
        for bank in (native.primary,native.secondary):
            if bank.source not in banks:banks[bank.source]=Bank(bank.source)
        metadata.append((finding,name,anchor,path,events,entry,native))
    primaries=list(dict.fromkeys(banks[row[-1].primary.source] for row in metadata))
    overflow=PrimaryOverflow(primaries,banks.values())
    pairs={}
    for *_,native in metadata:
        pairs.setdefault(native.secondary.source,[])
        primary=banks[native.primary.source]
        if primary not in pairs[native.secondary.source]:pairs[native.secondary.source].append(primary)
    editors={path:SecondaryArt(banks[path],ps,overflow) for path,ps in pairs.items()}
    art=Artwork()
    for finding,name,anchor,path,events,entry,native in metadata:
        m=StagedMap(tree,entry,events,dict(header=name,theme='House',outside=False),
                    banks[native.primary.source],editors[native.secondary.source])
        findings[finding]=dict(anchor=anchor,**adapted_scene(Scene(m,art),name))
        findings[finding]['map']=events['id']
        write_words(m.path,m.blocks);write_json(path,events)
    for editor in editors.values():editor.save()
    for bank in banks.values():bank.save()
    return findings
