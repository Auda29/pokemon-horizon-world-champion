"""Release campaign probes: native scripts/battles, FLASH and cold Continue.

Opening badge/action checkpoints are explicit. Story receipts and current-run
League wins are earned by actors and battles, never seeded in the campaign.
"""
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile
from PIL import Image, ImageDraw, ImageFont
from gba_build import digest
from gba_m3_verify import A,B,UP,DOWN,LEFT,RIGHT,SINNOH,JOHTO,KANTO,PROFESSORS
from gba_m4_hoenn_verify import MGBA,ROM_NAME,require
from gba_m4_kanto_verify import DIRECTIONS,frame_buffer,fresh_process
from gba_m4_sinnoh_verify import (SinnohRuntimeGame,capture_3x,linked_mainland,seam_fixtures,
    floor_path,walk_route,route_blockers,traverse_portal,walk_off_portal,approach_from_route,STEP)
from gba_m4_sinnoh_battery import (
    archive_flash, cold_pair, continuation_step, initial_state, native_save, resume, sector_sizes,
)
from gba_m4_sinnoh_gyms_verify import train as gym_train,walk,interact,save_native,won
from gba_m2b_verify import unpack_mon,SECURE_OFFSET
from gba_m2a_verify import SETVAR
from gba_save_restart_test import FLASH_BYTES,HZSV_OFFSET,flash_hzsv
from ds_to_gba.sinnoh_campaign import EVENTS


def train(game):
    gym_train(game)
    mon=bytearray(game.party());pid,ot,data,growth,attacks,_,_=unpack_mon(mon)
    # Keep the labelled combat fixture above the earned EXP cap. A level-up
    # would recalculate its diagnostic stats during a long sequential run.
    old=struct.unpack_from('<I',data,growth+4)[0]
    struct.pack_into('<I',data,growth+4,(old&~0x1FFFFF)|1059860)
    mon[84]=100
    struct.pack_into('<H',mon,28,sum(struct.unpack('<24H',data))&65535)
    struct.pack_into('<12I',mon,SECURE_OFFSET,*(v^pid^ot for v in struct.unpack('<12I',data)))
    game.campaign_party=bytes(mon);game.prepare_campaign_party()


def word(game):
    game.run_fixture(struct.pack('<BHH',0x19,0x8005,0x40DC))
    return game.read('gSpecialVar_0x8005',16)


def cold_hall(private, ids, out, center):
    gba = MGBA(private)
    try:
        shot = frame_buffer(gba)
        gba.reset(gba.core)
        game = SinnohRuntimeGame(gba, ids)
        _, frame = game.continue_field(shot, out, 'hall-qualification-cold-1')
        require(game.map_is(center) and game.save_variable(0x40DC) == 0, 'Hall Continue did not reset the current League run')
        require(game.flag(SINNOH, 203) and game.flag(SINNOH, 197) and game.record()[13] == 7,
                'Hall Continue lost Sinnoh or an existing qualification')
        initial = initial_state(game)
        snapshot = game.snapshot()
        disk = private.with_suffix('.sav').read_bytes()[:FLASH_BYTES]
        record = flash_hzsv(disk, snapshot['save_counter'])
        require(record[13] == 7, 'Native Hall save did not retain all three qualifications')
        source = archive_flash(private, snapshot | {'hzsv': record.hex()}, out, 'native-hall-save', sector_sizes(game))
        direction = next(key for key, facing in DIRECTIONS.items() if facing == initial['field']['facing'])
        first, second = continuation_step(game, center, first_direction=direction)
        checks = []
        game.probe_step(checks, 'hall-first-continue-input', **first, stage=False)
        game.face_for_step(second['direction'])
        state = initial_state(game)
        snapshot = native_save(game)
        sizes = sector_sizes(game)
    finally:
        gba.close()
    return dict(case='hall-qualification-cold-1', result='pass', qualification=7, pid=os.getpid(),
                first_field_sha256=frame, source=source, initial=initial, movements=checks,
                resave=archive_flash(private, snapshot, out, 'hall-qualification-resaved', sizes)), state, snapshot, second


def checkpoint(game,private,ids,out,label,checks,retry_actor=None):
    key = game.physical_state()['map_id']
    map_name = next(name for name, value in ids.items() if name.startswith('MAP_') and value == key)
    objects = ()
    if retry_actor is not None:
        point = game.object_tile(retry_actor)
        require(point is not None, f'{label} retry actor missing before Save')
        objects = ((retry_actor, point),)
    checks.append(cold_pair(game, private, ids, out, label, map_name, objects=objects))


def fight(game,shot,out,label,lose=False):
    game.prepare_campaign_party()
    if lose:game.write(game.symbols['gParties']+86,struct.pack('<7H',*([1]*7)))
    game.gba.press(A);game.wait(lambda:game.callback('CB2_InitBattle'),label+' battle entry',1800,A)
    game.wait(lambda:game.read('gBattle_BG0_Y',16)==160,label+' action menu',4000,A)
    capture_3x(shot,out,label)
    flags=game.read('gBattleTypeFlags');partner=game.read('gPartnerTrainerId',16)
    team=[dict(species=unpack_mon(game.party(i,enemy=True))[5],level=game.party(i,enemy=True)[84]) for i in range(6) if unpack_mon(game.party(i,enemy=True))[5]]
    game.wait(game.field_control,label+' battle result',30000,A);game.gba.step(50)
    actual=game.read('gBattleOutcome',8)
    if actual!=(2 if lose else 1):
        capture_3x(shot,out,label+'-unexpected-result')
        raise ValueError(f'{label} battle outcome {actual}, party={game.party().hex()}')
    return dict(team=team,battle_flags=flags,partner=partner)


def scene(game,actor):
    game.campaign_actor(actor);game.gba.press(A);game.wait(game.field_control,actor['script']+' scene',2500,A);game.gba.step(40)


def refresh_repel(game):
    # These multi-map routes exceed one ordinary Repel. Keep the existing
    # encounter fixture alive without warping or changing story progress.
    game.run_fixture(struct.pack('<BHH',SETVAR,0x4021,10000))


def walk_actor(game,runtime,actor):
    """Approach an actor from the current real entrance using physical inputs."""
    maps=runtime['maps'];linked=runtime['_linked_layouts'];key=actor['map']
    refresh_repel(game)
    require(game.map_is(key),'Actor approach changed maps')
    x,y=actor['x'],actor['y'];options=[]
    for dx,dy in STEP:
        point=x+dx,y+dy
        if point in route_blockers(maps,key):continue
        try:path=floor_path(linked[key],game.tile(),point,route_blockers(maps,key),jump_ledges=True)
        except ValueError:continue
        options.append((len(path),point,STEP[-dx,-dy]))
    require(options,'No public physical approach to '+actor['script'])
    _,point,facing=min(options)
    steps=walk_route(game,linked,maps,key,point) if game.tile()!=point else 0
    game.face_for_step(facing)
    return steps


def walk_portal(game,runtime,source,target):
    maps=runtime['maps'];linked=runtime['_linked_layouts'];options=[]
    refresh_repel(game)
    before=game.tile();walk_off_portal(game,linked,maps,source)
    departure_steps=int(game.tile()!=before)
    alternates={w['index'] for w in maps[source]['state_portals'] if w['dest_map']==target}
    for i,w in enumerate(maps[source]['warps']):
        if w['dest_map']!=target and i not in alternates:continue
        point=w['x'],w['y']
        try:path=floor_path(linked[source],game.tile(),point,route_blockers(maps,source)-{point},jump_ledges=True)
        except ValueError:continue
        options.append((len(path),w))
    require(options,f'No physical portal approach {source} -> {target}')
    w=min(options,key=lambda row:row[0])[1]
    return departure_steps+traverse_portal(game,linked,maps,source,target,w)


def walk_seam(game,runtime,source,target):
    maps=runtime['maps'];linked=runtime['_linked_layouts']
    refresh_repel(game)
    seam=next(f for f in seam_fixtures(linked,maps) if f['source']==source and f['target']==target)
    steps=walk_route(game,linked,maps,source,seam['start']) if game.tile()!=seam['start'] else 0
    game.single_step([],f'{source} to {target}',seam['key'],target,seam['end'],3)
    return steps+1


def verify_home(rom,ids,runtime,out,home):
    out.mkdir(parents=True,exist_ok=True)
    reg=runtime['campaign_registry'];actors=reg['actors'];by={m['header']:key for key,m in runtime['maps'].items()};checks=[]
    with tempfile.TemporaryDirectory(prefix='sinnoh-story-') as tmp:
        private=Path(tmp)/ROM_NAME;shutil.copyfile(rom,private)
        gba=MGBA(private)
        try:
            shot=frame_buffer(gba);gba.reset(gba.core);game=SinnohRuntimeGame(gba,ids)
            game.new_game(home);game.at(PROFESSORS[home]);game.starter_menu(home,1);train(game)
            # Earn the pass and actually sail from the requested home career.
            game.qualify(home)
            if home==JOHTO:game.qualify_johto_checkpoint()
            game.at(PROFESSORS[home]);game.grant_pass(home);game.at(game.piers[home]);game.sail(home,SINNOH,first=True)
            before=game.record();protected=before[16:16+96*3]+before[512:896]
            # Existing qualifications are deliberate regression sentinels.
            block,_=game.blocks();game.write(block+HZSV_OFFSET+13,b'\x03')
            # Local HMs are separately verified by D022. Use their earned-action
            # checkpoint here to focus on story order, with no Waterfall bit.
            game.write(block+HZSV_OFFSET+404,struct.pack('<H',(1<<3)|(1<<9)))
            for label,header,p,gfx,bit,pre,badge,a,b,partner,text in EVENTS:
                if label=='DistortionCyrus':break
                if badge!=255:game.grant_campaign_badges(SINNOH,badge+1)
                if label=='EternaJupiter':
                    # Walk out through the forest's actual north exit with Cheryl.
                    game.campaign_actor(actors['Cheryl']);game.portal(by['ETERNA_FOREST'],next(w for w in runtime['maps'][by['ETERNA_FOREST']]['warps'] if w['dest_map']==by['ROUTE_205_NORTH']),by['ROUTE_205_NORTH'])
                    require(game.flag(SINNOH,204),'Cheryl escort did not end at north exit')
                actor=actors[label]
                if label=='ValorSaturn':
                    front=by['VALOR_LAKEFRONT'];drained=by['LAKE_VALOR_DRAINED']
                    portal=next(w for w in runtime['maps'][front]['warps'] if w['dest_map']==by['LAKE_VALOR'])
                    game.portal(front,portal,drained)
                    capture_3x(shot,out,'valor-drained-lake')
                    checks.append(dict(case='library-routes-valor-to-drained-lake',result='pass',home=home))
                if label=='WindworksMars':
                    # Begin on Floaroma's ordinary Fly landing, with Works Key
                    # earned by the preceding real battle and no Mars receipt.
                    require(game.flag(SINNOH,134) and not game.flag(SINNOH,135),'Windworks prerequisite fixture')
                    landing=next(f['landing'] for f in runtime['fly'] if f['header']=='FLOAROMA_TOWN')
                    game.repel_warp(by['FLOAROMA_TOWN'],*landing)
                    steps=walk_seam(game,runtime,by['FLOAROMA_TOWN'],by['ROUTE_205_SOUTH'])
                    steps+=walk_seam(game,runtime,by['ROUTE_205_SOUTH'],by['VALLEY_WINDWORKS_OUTSIDE'])
                    steps+=walk_portal(game,runtime,by['VALLEY_WINDWORKS_OUTSIDE'],actor['map'])
                    steps+=walk_actor(game,runtime,actor)
                    checks.append(dict(case='works-key-floaroma-windworks-on-foot',start=landing,steps=steps,result='pass',home=home))
                elif label=='SecretPotion':
                    approach=approach_from_route(game,runtime['_linked_layouts'],runtime['maps'],by['ROUTE_213'],actor['map'])
                    steps=walk_actor(game,runtime,actor)
                    # The reviewed key enum appends Works Key, SecretPotion
                    # immediately after the retained native Defog item.
                    defog=struct.unpack('<HHB3x',game.gba.read(ids['sSinnohGifts']+16,8))[1]
                    secret_item=defog+2
                    require(game.item_count(4,secret_item)==0,'SecretPotion fixture already carried the remedy')
                    checks.append(dict(case='route-213-cynthia-secretpotion-on-foot',steps=steps,**approach,result='pass',home=home))
                elif label=='SummitGrunts':
                    # Enter 6F at its genuine arrival from 5F, then keep field
                    # control through the summit's entrance and both tag fights.
                    key=by['MT_CORONET_6F'];w=next(w for w in runtime['maps'][key]['warps'] if w['dest_map']==by['MT_CORONET_5F'])
                    game.repel_warp(key,w['x'],w['y']);walk_off_portal(game,runtime['_linked_layouts'],runtime['maps'],key)
                    steps=walk_portal(game,runtime,key,actor['map'])+walk_actor(game,runtime,actor)
                    checks.append(dict(case='coronet-6f-entrance-summit-grunts-on-foot',entrance_map=key,
                                       entrance=[w['x'],w['y']],steps=steps,result='pass',home=home))
                elif label=='SpearTag':
                    steps=walk_actor(game,runtime,actor)
                    checks.append(dict(case='spear-pillar-commanders-barry-on-foot',steps=steps,result='pass',home=home))
                elif label=='AcuityWitness':
                    # Barry occupies the commander's south approach. Use
                    # the open east side so both participants stay visible.
                    game.warp(actor['map'],actor['x']+1,actor['y']);game.gba.press(LEFT,8);game.gba.step(30)
                else:game.campaign_actor(actor)
                if label in ('AcuityWitness','Library'):capture_3x(shot,out,label.lower())
                if label=='SpearTag':capture_3x(shot,out,'spear-pillar')
                if a:
                    if label in ('ValorSaturn','VerityMars'):
                        fight(game,shot,out,label.lower()+'-loss',lose=True)
                        require(not game.flag(SINNOH,bit) and not won(game,a-1903),label+' loss committed a victory')
                        require(game.flag(SINNOH,218) and game.flag(SINNOH,219),label+' loss cleared the lake crisis')
                        game.campaign_actor(actor)
                        objects=runtime['maps'][actor['map']]['object_events']
                        local=next(i+1 for i,obj in enumerate(objects) if obj['script']==actor['script'])
                        require(game.object_tile(local) is not None,label+' actor missing after blackout')
                        checkpoint(game,private,ids,out,label.lower()+'-loss-retry',checks,retry_actor=local)
                        checks.append(dict(case=label+'-blackout-preserves-actor-and-water',result='pass',home=home))
                    result=fight(game,shot,out,label.lower())
                    for n in (a,b):
                        if n:require(won(game,n-1903),label+' career win missing')
                    if b:require(result['battle_flags']&0x400000 and result['partner']>=2927,label+' lost real tag partner')
                else:
                    game.gba.press(A);game.wait(game.field_control,label+' scene',2500,A);game.gba.step(40);result={}

                require(game.flag(SINNOH,bit),label+' receipt missing')
                if label=='SecretPotion':
                    require(game.item_count(4,secret_item)==1,'Cynthia did not deliver the physical SecretPotion')
                    result.update(item=secret_item,quantity=1)
                print(f'home {home}: {label} passed',flush=True)
                checks.append(dict(case=label,result='pass',home=home,receipt=bit,**result))
                if label=='WindworksMars':
                    steps=walk_portal(game,runtime,actor['map'],by['VALLEY_WINDWORKS_OUTSIDE'])
                    steps+=walk_seam(game,runtime,by['VALLEY_WINDWORKS_OUTSIDE'],by['ROUTE_205_SOUTH'])
                    steps+=walk_portal(game,runtime,by['ROUTE_205_SOUTH'],by['ETERNA_FOREST'])
                    checks.append(dict(case='mars-victory-opens-north-forest-on-foot',steps=steps,result='pass',home=home))
                if label in ('WindworksMars','ValorSaturn','AcuityWitness','HQCyrus','ReleaseTrio'):checkpoint(game,private,ids,out,label.lower(),checks)
            require(not game.flag(SINNOH,218) and not game.flag(SINNOH,219),'Lake water state did not recover after trio release')
            # The restored summit is a state alternate. Walk back through
            # its real Coronet exit and re-enter to load the distorted summit.
            steps=walk_portal(game,runtime,by['SPEAR_PILLAR'],by['MT_CORONET_6F'])
            steps+=walk_portal(game,runtime,by['MT_CORONET_6F'],by['SPEAR_PILLAR_DISTORTED'])
            steps+=walk_portal(game,runtime,by['SPEAR_PILLAR_DISTORTED'],by['DISTORTION_WORLD_1F'])
            checks.append(dict(case='spear-tag-distortion-portal-on-foot',steps=steps,result='pass',home=home))
            for stage in range(1,8):
                source=by['DISTORTION_WORLD_1F' if stage==1 else f'DISTORTION_WORLD_B{stage-1}F'];target=by[f'DISTORTION_WORLD_B{stage}F']
                game.portal(source,runtime['maps'][source]['warps'][1],target)
                checks.append(dict(case='gravity-stage-'+str(stage),map=target,result='pass'))
                if stage==2:
                    require(not game.record()[404]&(1<<6),'Waterfall was accidentally unlocked')
                    walk(game, (8,17))
                    game.probe_step(checks, 'distortion-gravity-waterfall-up', UP, target, (8,9), 3,
                                    settle=100, follower=(8,9))
                    walk(game, (8,8))
                    game.probe_step(checks, 'distortion-gravity-waterfall-down', DOWN, target, (8,16), 3,
                                    settle=100, follower=(8,16))
                if stage in (3,4,5):
                    i=stage-3;x=(8,12,16)[i];hole=(6,12,18)[i]
                    walk(game,(x,15));capture_3x(shot,out,'distortion-boulder-'+str(i))
                    # Wrong side is a legal misplaced attempt, then reset locally.
                    walk(game,(x-1,14))
                    game.probe_step(checks, f'distortion-boulder-{i+1}-blocks-direct-walking',
                                    RIGHT, target, (x-1,14), 3)
                    interact(game,(x-1,14),RIGHT,checks=checks,label=f'distortion-boulder-{i+1}-wrong-side-push')
                    require(game.object_tile(1)==(x+1,14),'Misplaced boulder did not move')
                    interact(game,(5,20),checks=checks,label=f'distortion-boulder-{i+1}-local-reset')
                    walk(game,(x,15));require(game.object_tile(1)==(x,14),'Local boulder reset failed')
                    for old in range(i):require(game.flag(SINNOH,192+old),'Local reset cleared an accepted pit')
                    for y in range(15,11,-1):
                        interact(game,(x,y),UP,checks=checks,label=f'distortion-boulder-{i+1}-north-{y}')
                    # Boulder now at y10. Shift its distinct lane to its own pit.
                    if hole<x:
                        for n in range(x-hole):interact(game,(x+1-n,10),LEFT)
                    elif hole>x:
                        for n in range(hole-x):interact(game,(x-1+n,10),RIGHT)
                    require(game.flag(SINNOH,192+i),'Boulder delivery not receipted')
                    for old in range(i):require(game.flag(SINNOH,192+old),'Local reset cleared an accepted pit')
                    capture_3x(shot,out,'distortion-boulder-'+str(i)+'-solved');checks.append(dict(case='distinct-boulder-delivery-'+str(i),result='pass'))
                    checkpoint(game,private,ids,out,f'distortion-boulder-{i+1}-delivered',checks)
                if stage==6:
                    walk_off_portal(game, runtime['_linked_layouts'], runtime['maps'], target)
                    require(all(game.flag(SINNOH, bit) for bit in (192,193,194)), 'B6F forgot a solved pit')
                    checkpoint(game,private,ids,out,'distortion-b6f-three-solved-pits',checks)
            # Pre-Cyrus chamber door is refused even from the reverse spring end.
            game.portal(by['DISTORTION_WORLD_B7F'],runtime['maps'][by['DISTORTION_WORLD_B7F']]['warps'][1],by['DISTORTION_WORLD_GIRATINA_ROOM'],blocked=True)
            game.portal(by['SENDOFF_SPRING'],next(w for w in runtime['maps'][by['SENDOFF_SPRING']]['warps'] if w['dest_map']==by['DISTORTION_WORLD_GIRATINA_ROOM']),by['DISTORTION_WORLD_GIRATINA_ROOM'],blocked=True)
            checks.append(dict(case='early-chamber-forward-and-reverse-refusal',result='pass'))
            game.campaign_actor(actors['DistortionCyrus']);fight(game,shot,out,'distortion-cyrus')
            require(game.flag(SINNOH,195),'B7F Cyrus receipt missing')
            scene(game,actors['DistortionCynthia']);require(game.flag(SINNOH,200),'Cynthia chamber introduction missing')
            game.portal(by['DISTORTION_WORLD_B7F'],runtime['maps'][by['DISTORTION_WORLD_B7F']]['warps'][1],by['DISTORTION_WORLD_GIRATINA_ROOM'])
            game.campaign_actor(actors['Giratina']);save_native(game);game.gba.step(120)
            seed=out/'giratina-ready.sav';shutil.copyfile(private.with_suffix('.sav'),seed)
            require(game.record()[16:16+96*3]+game.record()[512:896]==protected,'Story campaign changed another regional bank')
        finally:gba.close()
        for outcome in ('loss','capture','defeat','flee','storage-full'):
            shutil.copyfile(seed,private.with_suffix('.sav'))
            checks.extend(fresh_process(giratina,private,ids,runtime,out,outcome,home))
    (out/'story-verification.json').write_text(json.dumps(dict(home=home,rom_sha256=digest(rom),checks=checks),indent=2)+'\n')
    return checks


def road(game,shot,out,private,ids,runtime,blocked):
    layout=runtime['_linked_layouts']
    fixture=next(f for f in seam_fixtures(layout,runtime['maps']) if f['source']=='MAP_SINNOH_VALOR_LAKEFRONT' and f['target']=='MAP_SINNOH_ROUTE_222')
    game.repel_warp(fixture['source'],*fixture['start'])
    if blocked:
        game.gba.step(50);game.gba.press(fixture['key'],20)
        game.wait(lambda:game.message_is('HorizonKanto_Text_BorderRefusal'),'Valor Lakefront refusal message',1800)
        game.wait(game.field_control,'Valor Lakefront roadblock',1800,A)
        require(game.map_is(fixture['source']) and game.tile()==fixture['start'],'Sunyshore road opened before Rowan')
    else:game.cross_seam(fixture,shot,out,[],'rowan-open-route-222')


def giratina(private,ids,runtime,out,outcome,home):
    checks=[];actors=runtime['campaign_registry']['actors'];by={m['header']:key for key,m in runtime['maps'].items()}
    gba=MGBA(private)
    try:
        shot=frame_buffer(gba);gba.reset(gba.core);game=SinnohRuntimeGame(gba,ids);game.continue_field(shot,out,'giratina-'+outcome+'-entry');train(game)
        actor=actors['Giratina'];game.campaign_actor(actor)
        if outcome in ('capture','storage-full'):
            # Six legitimate party slots send the real capture to native PC storage.
            mon=game.party()
            game.write(ids['gParties'],mon*6);game.write(ids['gPartiesCount'],b'\x06')
            if outcome=='storage-full':game.write(game.read('gPokemonStoragePtr')+4,mon[:80]*420)
            game.run_fixture(struct.pack('<BHH',0x44,4,1));game.write(ids['gBagPosition']+5,b'\x01')
        if outcome=='loss':game.write(ids['gParties']+86,struct.pack('<7H',*([1]*7)))
        game.gba.press(A);game.wait(lambda:game.callback('CB2_InitBattle'),'Giratina Origin battle entry',1800,A)
        game.wait(lambda:game.read('gBattle_BG0_Y',16)==160,'Giratina action menu',4000,A)
        require(game.party(0,enemy=True)[84]==47,'Giratina static level was scaled')
        # Locked expansion species ABI: Origin=1071, Altered=487. This
        # checks the live enemy, after native held-item form construction.
        require(unpack_mon(game.party(0,enemy=True))[5]==1071,'Giratina reverted from Origin Form')
        capture_3x(shot,out,'giratina-'+outcome)
        if outcome=='flee':
            for key in (DOWN,RIGHT,A):game.gba.press(key)
        elif outcome in ('capture','storage-full'):
            game.gba.press(RIGHT);game.gba.press(A);game.wait(lambda:game.callback('CB2_BagMenuRun'),'Giratina capture Bag',900);game.gba.press(A)
            if outcome=='storage-full':
                try:game.wait(lambda:game.message_is('gText_BoxFull'),'native full-PC ball refusal',1800,A)
                except Exception:
                    capture_3x(shot,out,'full-pc-refusal-debug')
                    print('full-PC debug',game.read('gBattleOutcome',8),game.gba.read(ids['gStringVar4'],100).hex(),game.gba.read(ids['gText_BoxFull'],100).hex(),flush=True)
                    raise
                require(not game.flag(SINNOH,196) and not game.flag(SINNOH,197),'Full PC minted an encounter receipt')
                require(game.item_count(1,4)==1,'Full PC consumed the Master Ball')
                for _ in range(10):
                    if not game.callback('CB2_BagMenuRun'):break
                    game.gba.press(B);game.gba.step(20)
                game.wait(lambda:not game.callback('CB2_BagMenuRun') and game.read('gBattle_BG0_Y',16)==160,'return from full-PC refusal',1800)
                for key in (UP,LEFT,DOWN,RIGHT,A):game.gba.press(key)
                checks.append(dict(case='full-party-and-PC-native-ball-refusal',result='pass'))
        game.wait(game.field_control,'Giratina '+outcome+' result',30000,A);game.gba.step(60)
        expected={'loss':2,'capture':7,'defeat':1,'flee':4,'storage-full':4}[outcome]
        require(game.read('gBattleOutcome',8)==expected,'Wrong Giratina '+outcome+' result')
        require(game.flag(SINNOH,196)==(outcome=='capture') and game.flag(SINNOH,197)==(outcome!='loss'),'Giratina outcome receipts')
        checks.append(dict(case='giratina-'+outcome,home=home,result='pass',caught=game.flag(SINNOH,196),resolved=game.flag(SINNOH,197)))
        if outcome=='loss':
            require(not game.map_is(actor['map']),'Giratina loss did not black out')
            game.campaign_actor(actor);require(game.object_tile(1) is not None,'Giratina not present for retry')
            checkpoint(game,private,ids,out,'giratina-loss-retry',checks)
            train(game);game.campaign_actor(actor);fight(game,shot,out,'giratina-loss-then-win')
            require(game.flag(SINNOH,197),'Retry after loss did not resolve Giratina')
            checks.append(dict(case='giratina-real-loss-then-retry-win',result='pass'))
            return checks
        checkpoint(game,private,ids,out,'giratina-'+outcome,checks)
        # Resolved actor stays absent across re-entry; spring exit is physical.
        game.warp(actor['map'],12,12);require(game.object_tile(1) is None,'Duplicate Giratina after resolution')
        game.portal(actor['map'],runtime['maps'][actor['map']]['warps'][1],by['SENDOFF_SPRING'])
        game.campaign_actor(actors['SpringCynthia']);capture_3x(shot,out,'sendoff-spring-'+outcome);scene(game,actors['SpringCynthia'])
        require(game.flag(SINNOH,198) and not game.flag(SINNOH,199),'Cynthia bypassed Rowan debrief')
        if outcome=='capture':
            storage=game.read('gPokemonStoragePtr');species=unpack_mon(game.gba.read(storage+4,80)+bytes(20))[5]
            require(species==487,'Captured PC Giratina did not normalize on exit')
        road(game,shot,out,private,ids,runtime,True)
        game.campaign_actor(actors['RowanDebrief']);capture_3x(shot,out,'rowan-debrief-'+outcome)
        scene(game,actors['RowanDebrief']);require(game.flag(SINNOH,199),'Rowan did not open Sunyshore')
        road(game,shot,out,private,ids,runtime,False)
        checkpoint(game,private,ids,out,'rowan-'+outcome,checks)
        checks.append(dict(case='rowan-road-opening-'+outcome,result='pass'))
        if outcome=='defeat':checks.extend(league(game,shot,private,ids,runtime,out))
    finally:gba.close()
    return checks


def league(game,shot,private,ids,runtime,out):
    actors=runtime['campaign_registry']['actors'];by={m['header']:key for key,m in runtime['maps'].items()};checks=[]
    center=by['POKEMON_LEAGUE_NORTH_POKECENTER_1F']
    # Four local plus four imported badges cannot open any entry/League Fly.
    game.grant_campaign_badges(SINNOH,4)
    block,_=game.blocks();game.write(block+HZSV_OFFSET+404,bytes([game.record()[404]|2]))
    game.run_fixture(struct.pack('<BH',0x29,0x4E1))
    game.warp(by['VEILSTONE_CITY'],17,15)
    league_fly=next(f for f in runtime['fly'] if f['header']=='POKEMON_LEAGUE')
    game.fly_to(by['POKEMON_LEAGUE'],league_fly['grid'],out,shot,blocked=True)
    checks.append(dict(case='four-local-plus-four-imported-League-Fly-refusal',result='pass'))
    game.campaign_portal(center,by['POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM'],blocked=True)
    game.grant_campaign_badges(SINNOH,8)
    # Barry's separate encounter is earned before starting the League run.
    game.campaign_actor(runtime['gym_registry']['actors']['BarryLeague']);fight(game,shot,out,'barry-league-story')
    game.at((center, 7, 4, UP))
    game.write(ids['gParties'] + 86, struct.pack('<H', 1))
    game.gba.press(A)
    game.wait(lambda: struct.unpack_from('<H', game.party(), 86)[0] > 1, 'League Center nurse before run', 3000, A)
    game.wait(game.field_control, 'League Center nurse release', 1200, A)
    scene(game,actors['LeagueEntry']);require(word(game)==0x100,'League run did not start')
    game.campaign_portal(center,by['POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM'])
    game.campaign_portal(by['POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM'],actors['LeagueAaron']['map'])
    for i,name in enumerate(('Aaron','Bertha','Flint','Lucian','Cynthia')):
        actor=actors['League'+name]
        # A career win does not satisfy this run. Try the successor door first.
        if i<4:
            game.campaign_portal(actor['map'],by['POKEMON_LEAGUE_ELEVATOR_TO_'+('CHAMPION_ROOM' if i==3 else ('BERTHA_ROOM','FLINT_ROOM','LUCIAN_ROOM')[i])],blocked=True)
        game.campaign_actor(actor)
        if i==4:
            fight(game,shot,out,'cynthia-loss',True)
            require(word(game)==0 and game.record()[13]==3,'Cynthia loss committed qualification or retained run')
            require(game.map_is(center), 'Cynthia loss did not return to the League Center')
            checkpoint(game,private,ids,out,'cynthia-blackout',checks)
            checks.append(dict(case='cynthia-loss-resets-run',result='pass'))
            scene(game,actors['LeagueEntry'])
            for j,earlier in enumerate(('Aaron','Bertha','Flint','Lucian')):
                game.campaign_actor(actors['League'+earlier]);fight(game,shot,out,'league-retry-'+earlier.lower());require(word(game)==0x101+j,'Career wins bypassed retry run')
            game.campaign_actor(actor)
        fight(game,shot,out,'league-'+name.lower())
        require(word(game)==(0x8105 if i==4 else 0x101+i),'Wrong current-run League stage')
        checks.append(dict(case='sequential-league-'+name,result='pass',word=word(game)))
        if i<4:
            next_name=('Aaron','Bertha','Flint','Lucian','Cynthia')[i+1]
            lift=by['POKEMON_LEAGUE_ELEVATOR_TO_'+('CHAMPION_ROOM' if i==3 else next_name.upper()+'_ROOM')]
            game.campaign_portal(actor['map'],lift)
            game.campaign_portal(lift,actors['League'+next_name]['map'])
        if i==1:checkpoint(game,private,ids,out,'league-mid-run',checks)
    require(game.record()[13]==3,'Cynthia actor committed qualification before Hall')
    game.campaign_portal(by['POKEMON_LEAGUE_CHAMPION_ROOM'],by['POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME'])
    game.campaign_portal(by['POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME'],by['POKEMON_LEAGUE_HALL_OF_FAME'])
    game.campaign_actor(actors['HallOfFame']);game.gba.press(A)
    game.wait(lambda:game.callback('CB2_DoHallOfFameScreen'),'Sinnoh native Hall entry',2000,A)
    capture_3x(shot,out,'hall-of-fame')
    game.wait(lambda:game.task('Task_Hof_DisplayPlayer') is not None,'native Hall player presentation',8000,A)
    # Emerald and FRLG have identically named local exit callbacks. Let
    # the unique Emerald player presentation settle without pressing A.
    game.gba.step(320)
    capture_3x(shot,out,'hall-of-fame')
    game.wait(lambda:game.task('Task_CreditsTheEnd6') is not None,'native Hall credits',40000,A)
    require(game.record()[13]==7,'Sinnoh qualification did not preserve Hoenn and Red')
    game.gba.step(120)
    checks.append(dict(case='native-hall-credits-qualification',result='pass',qualification=7))
    # Cold Continue from the Hall FLASH save must use the reachable North Center.
    with tempfile.TemporaryDirectory(prefix='sinnoh-hall-cold-') as tmp:
        copy=Path(tmp)/ROM_NAME;shutil.copyfile(private,copy);shutil.copyfile(private.with_suffix('.sav'),copy.with_suffix('.sav'))
        first, state, saved, step = fresh_process(cold_hall, copy, ids, out, center)
        second = fresh_process(resume, copy, ids, out, 'hall-qualification-cold-2',
                               state, saved, step, resave=False)
        require(len({os.getpid(), first['pid'], second['pid']}) == 3, 'Hall requires independent Continue processes')
        require(second['qualification'] == 7, 'Second Hall Continue lost qualification')
        checks.extend((first, second))
    return checks


def verify(rom,ids,runtime,out):
    runtime=dict(runtime,_linked_layouts=linked_mainland(rom,runtime))
    results=[]
    for home in (JOHTO,KANTO):results.extend(fresh_process(verify_home,rom,ids,runtime,out/('johto-home' if home==JOHTO else 'kanto-home'),home))
    frames=[]
    preferred=('windworksmars','eternajupiter','valor-drained-lake','valorsaturn','acuitywitness','spear-pillar','speartag','distortion-boulder-0','distortion-cyrus','giratina-capture','sendoff-spring-defeat','rowan-debrief-defeat','league-aaron','league-bertha','league-flint','league-lucian','league-cynthia','hall-of-fame')
    folder=out/'johto-home'
    for name in preferred:
        path=folder/(name+'-3x.png')
        if path.exists():frames.append((name,path))
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',18)
    sheet=Image.new('RGB',(3*720,((len(frames)+2)//3)*510),(14,20,25));draw=ImageDraw.Draw(sheet)
    for i,(name,path) in enumerate(frames):
        x,y=(i%3)*720,(i//3)*510;draw.text((x+12,y+3),name.upper(),fill='white',font=font)
        with Image.open(path) as frame:sheet.paste(frame.resize((720,480),Image.Resampling.NEAREST),(x,y+25))
    sheet.save(out/'sinnoh-story-league-3x.png')
    (out/'verification.json').write_text(json.dumps(dict(rom_sha256=digest(rom),checks=results,scope='Full M4.4b Galactic through Sinnoh League release probes'),indent=2)+'\n')
    return results
