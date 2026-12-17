"""Release-ROM physical input, puzzle saves, and Sinnoh Gym and Barry battles."""
from collections import deque
import json
from pathlib import Path
import shutil
import struct
import tempfile
from PIL import Image, ImageDraw

from gba_build import digest
from gba_m3_verify import A, UP, DOWN, LEFT, RIGHT, SINNOH, region_offset
from gba_m4_hoenn_verify import MGBA, ROM_NAME, require
from gba_m4_kanto_verify import frame_buffer, battery_receipt, fresh_process
from gba_m4_sinnoh_verify import SinnohRuntimeGame, capture_3x, d022_inventory
from gba_m4_sinnoh_battery import cold_pair, native_save as save_native
from gba_m2b_verify import unpack_mon, SECURE_OFFSET
from gba_save_restart_test import HZSV_OFFSET, FLASH_BYTES, SECTOR_BYTES, SECTORS_PER_SLOT, SECTOR_DATA_BYTES

DIRECTIONS = ((1,0,RIGHT),(-1,0,LEFT),(0,1,DOWN),(0,-1,UP))


def set_slot(game, slot, enabled):
    block,_=game.blocks(); off=896+slot//8; value=game.record()[off]; mask=1<<(slot%8)
    game.write(block+HZSV_OFFSET+off,bytes([value|mask if enabled else value&~mask]))


def won(game, slot): return bool(game.record()[896+slot//8] & (1<<(slot%8)))


def walk(game, target):
    """Plan against the live collision buffer, then press real direction keys."""
    target=tuple(target)
    current=(game.location()[0]<<8)|game.location()[1]
    map_key=next(k for k,v in game.symbols.items() if k.startswith('MAP_') and v==current)
    portals={(w['x'],w['y']) for w,_ in game.compiled_warps(map_key)}
    for _ in range(160):
        start=game.tile()
        if start==target:return
        occupied=({game.object_tile(i) for i in range(1,16)}|portals)-{None,target,start}
        queue=deque([start]); paths={start:[]}
        while queue and target not in paths:
            x,y=queue.popleft()
            for dx,dy,key in DIRECTIONS:
                p=x+dx,y+dy
                if p in paths or p in occupied or not(2<=p[0]<=22 and 3<=p[1]<=22):continue
                if game.map_entry(p)&0xC00:continue
                paths[p]=paths[x,y]+[key];queue.append(p)
        require(target in paths,f'No live floor route {start} -> {target}')
        key=paths[target][0]
        game.face_for_step(key)
        game.gba.press(key,8);game.gba.step(28)
        require(game.tile()!=start,f'Physical step toward {target} stopped at {start}')
    raise ValueError(f'Walk did not reach {target}')


def interact(game, point, facing=UP, *, checks=None, label=None):
    walk(game, point)
    game.face_for_step(facing)
    if checks is not None:
        before = game.physical_state()
        grid_before = game.viewport_words()
    game.gba.press(A)
    game.wait(game.field_control, 'Gym interaction', 1800, A)
    game.gba.step(16)
    if checks is not None:
        after = game.physical_state()
        for field in (before, after):
            game.assert_camera(field, label)
        for name in ('map_id', 'position', 'object_position', 'facing', 'mode', 'elevation', 'follower_position'):
            require(after[name] == before[name], f'{label} changed {name}')
        changes = [(i, old, new) for i, (old, new) in enumerate(zip(grid_before, game.viewport_words(), strict=True))
                   if old != new]
        checks.append(dict(case=label, result='pass', input=A, pressed_frames=2,
                           before=before, after=after, changed_viewport_words=changes))


def train(game):
    game.train_starter()
    mon=bytearray(game.party());pid,ot,data,growth,attacks,_,_=unpack_mon(mon)
    struct.pack_into('<H',data,attacks,58) # Ice Beam has no type immunity in these rosters.
    data[attacks+8]=99
    struct.pack_into('<H',mon,28,sum(struct.unpack('<24H',data))&65535)
    struct.pack_into('<12I',mon,SECURE_OFFSET,*(v^pid^ot for v in struct.unpack('<12I',data)))
    struct.pack_into('<7H',mon,86,*([999]*7))
    game.campaign_party=bytes(mon);game.prepare_campaign_party()


def battle(game,label, *, lose=False, after=None):
    game.prepare_campaign_party()
    if lose:game.write(game.symbols['gParties']+86,struct.pack('<7H',*([1]*7)))
    game.gba.press(A)
    game.wait(lambda:game.callback('CB2_InitBattle'),label+' real battle entry',1800,A)
    game.gba.step(50)
    team=[]
    for slot in range(6):
        mon=game.party(slot,enemy=True); species=unpack_mon(mon)[5]
        if species:team.append(dict(species=species,level=mon[84]))
    game.wait(game.field_control,label+' real battle return',25000,A)
    require(game.read('gBattleOutcome',8)==(2 if lose else 1),label+' wrong battle outcome')
    game.gba.step(48)
    if after:after()
    return team


def cold(private,ids,out,expected,cold_index):
    gba=MGBA(private)
    try:
        shot=frame_buffer(gba);gba.reset(gba.core);game=SinnohRuntimeGame(gba,ids)
        snapshot,_=game.continue_field(shot,out,'gyms-cold-'+str(cold_index))
        require(game.map_is(expected['map']) and game.tile()==tuple(expected['tile']),'Gym cold Continue moved the player')
        require(d022_inventory(game)==expected['inventory'],'Gym cold Continue changed inventory')
        game.require_cleared_map_view()
        for bit in expected['flags']:require(game.flag(SINNOH,bit),'Gym cold Continue lost a receipt')
        require(game.map_entry(tuple(expected['bridge']))==expected['entry'],'Puzzle state did not reconstruct on cold Continue')
        for local,p in expected.get('objects',[]):require(game.object_tile(local)==tuple(p),'Puzzle object did not reconstruct on cold Continue')
        game.gba.step(32)
        if cold_index==1: saved=save_native(game)
        else:saved=None
    finally:gba.close()
    result=dict(case='gym-cold-continue',index=cold_index,result='pass')
    if saved:result|=battery_receipt(private,saved,out,'gyms-cold-resaved')
    return result


def recover_cold(private,ids,runtime,out,expected,index):
    gba=MGBA(private)
    try:
        shot=frame_buffer(gba);gba.reset(gba.core);game=SinnohRuntimeGame(gba,ids)
        game.continue_field(shot,out,'recovery-'+expected['map'].lower()+('-surf' if expected['surf'] else '')
                            +('-viewport' if expected['viewport'] else '')+'-'+str(index))
        require(game.map_is(expected['map']) and game.tile()==(12,21),'Unsafe Gym save missed entrance landing')
        require(not game.map_entry(game.tile())&0xC00 and game.map_entry(game.tile())>>12==3,'Recovered Gym tile is not dry walkable floor')
        require(game.record()==expected['record'],'Recovery changed career progress')
        require(d022_inventory(game)==expected['inventory'],'Recovery changed inventory')
        if expected['viewport']:
            require(game.map_entry((12,21))==game.rom_map_entry((12,21)),'Legacy viewport reinstalled a wall at the safe landing')
        # Four independently measured D-pad inputs remain freely usable.
        for key,point in ((RIGHT,(13,21)),(UP,(13,20)),(LEFT,(12,20)),(DOWN,(12,21))):
            game.single_step([], 'recovered Gym D-pad',key,expected['map'],point,3)
        if index==2 and expected['eterna'] and not expected['surf']:
            train(game)
            for i in range(3):
                actor=runtime['gym_registry']['actors']['ClockTrainer'+str(i)]
                walk(game,(actor['x'],actor['y']+1));game.face_for_step(UP);battle(game,'recovered clock trainer '+str(i))
            walk(game,(12,6));game.face_for_step(UP);battle(game,'recovered Gardenia')
            require(game.badges()[SINNOH]&2,'Recovered Eterna traversal did not reach Gardenia')
            walk(game,(12,21))
        if index==1:save_native(game);game.gba.step(120)
    finally:gba.close()
    return dict(case='unsafe-puzzle-save-cold-continue',map=expected['map'],index=index,
                old_tile=expected['old_tile'],landing=[12,21],four_dpad_inputs=True,
                legacy_surf=expected['surf'],legacy_viewport=expected['viewport'],
                full_eterna_traversal=index==2 and expected['eterna'] and not expected['surf'],result='pass')


def verify_recovery(rom,ids,runtime,out):
    """Native FLASH saves model legacy coordinates in every rebuilt puzzle room."""
    checks=[]
    rooms=runtime['gym_registry']['rooms']
    fixtures=[dict(room,surf=False,viewport=False) for room in rooms]
    fixtures+=[dict(next(room for room in rooms if room['gym']==1),surf=True,viewport=False),
               dict(next(room for room in rooms if room['gym']==0),surf=False,viewport=True)]
    for room in fixtures:
        key=room['map'];eterna=room['gym']==1;point=(5,16) if room['viewport'] else (9,10) if eterna else (0,0)
        with tempfile.TemporaryDirectory(prefix='sinnoh-gym-recovery-') as tmp:
            private=Path(tmp)/ROM_NAME;shutil.copyfile(rom,private);gba=MGBA(private)
            try:
                shot=frame_buffer(gba);gba.reset(gba.core);game=SinnohRuntimeGame(gba,ids)
                game.johto_starter();game.grant_campaign_badges(SINNOH,1)
                game.campaign_flag(SINNOH,216,True) # Existing M4 shoreline migration receipt.
                game.repel_warp(key,*point);game.gba.step(32)
                require(game.tile()==point and game.map_entry(point)&0xC00,'Legacy invalid-position fixture was not saved on solid puzzle tile')
                if room['surf']:
                    # Locked Emerald graphics ABI: Brendan surfing = 2. The
                    # stale saved graphics must reconstruct an on-foot avatar.
                    player=game.gba.read(game.symbols['gPlayerAvatar'],7)[5]
                    game.write(game.symbols['gObjectEvents']+36*player+4,struct.pack('<H',2))
                if room['viewport']:
                    # Actual M4.4a Roark word at (12,21), covered by a legal
                    # old save at (5,16). It must not survive the room rebuild.
                    game.write(game.map_grid_address(12,21),struct.pack('<H',0x3604))
                saved=save_native(game);game.gba.step(120)
                expected=dict(map=key,eterna=eterna,surf=room['surf'],viewport=room['viewport'],old_tile=point,record=game.record(),inventory=d022_inventory(game))
            finally:gba.close()
            if room['viewport']:
                flash=private.with_suffix('.sav').read_bytes()[:FLASH_BYTES];counter=saved['save_counter'];slot=counter%2
                sections={}
                for sector in range(slot*SECTORS_PER_SLOT,(slot+1)*SECTORS_PER_SLOT):
                    offset=sector*SECTOR_BYTES
                    index,_,_,generation=struct.unpack_from('<HHII',flash,offset+SECTOR_BYTES-12)
                    if generation==counter:sections[index]=flash[offset:offset+SECTOR_DATA_BYTES]
                dx,dy=12+7-point[0],21+7-point[1]
                require(struct.unpack_from('<H',sections[1],0x34+2*(dy*15+dx))[0]==0x3604,
                        'Legacy wall was not captured in native FLASH viewport')
            for index in (1,2):checks.append(fresh_process(recover_cold,private,ids,runtime,out,expected,index))
        print(key+' legacy-coordinate recovery passed twice',flush=True)
    return checks


def verify(rom,ids,runtime,out):
    out.mkdir(parents=True,exist_ok=True)
    reg=runtime['gym_registry'];actors=reg['actors'];by={m['header']:key for key,m in runtime['maps'].items()}
    checks=[];frames=[]
    with tempfile.TemporaryDirectory(prefix='horizon-sinnoh-gyms-') as tmp:
        private=Path(tmp)/ROM_NAME;shutil.copyfile(rom,private)
        gba=MGBA(private)
        try:
            shot=frame_buffer(gba);gba.reset(gba.core);game=SinnohRuntimeGame(gba,ids)
            game.johto_starter();train(game)
            other_records=[game.record()[region_offset(r):region_offset(r)+96] for r in range(3)]
            other_banks=game.record()[512:896]
            # Starter selection is a labelled guest checkpoint; no extra starter is minted.
            game.campaign_flag(SINNOH,229,True);game.campaign_flag(SINNOH,230,False)
            for label in ('MineRoark','ContestFantina','Flint','LighthouseVolkner'):
                actor=actors[label];game.campaign_actor(actor);game.talk('HorizonSinnoh_'+label+'Text')
            require(all(game.flag(SINNOH,b) for b in range(128,132)),'Leader introductions not receipted')
            checks.append(dict(case='four-local-leader-introductions',result='pass'))
            for spec in reg['gyms']:
                badge=spec['badge'];name=spec['name'];key=spec['map']
                game.warp(key,5 if badge==4 else 18 if badge==5 else 12,11 if badge in (6,7) else 13);game.gba.step(32)
                capture_3x(shot,out,name.lower()+'-gym')
                game.warp(key,12,21);game.gba.step(32)
                if badge==0:
                    for i in range(2):
                        actor=actors['TerraceTrainer'+str(i)]
                        walk(game,(actor['x'],actor['y']+1));game.face_for_step(UP)
                        battle(game,'Roark terrace trainer '+str(i))
                        require(won(game,67+i),'Roark terrace trainer did not persist its defeat')
                    walk(game,(12,6))
                elif badge==1:
                    for i in range(3):
                        actor=actors['ClockTrainer'+str(i)]
                        # Travel around the flower rim to the current trainer.
                        walk(game,(actor['x'],actor['y']+1));game.face_for_step(UP)
                        battle(game,'Gardenia clock trainer '+str(i))
                        require(won(game,64+i),'Clock trainer victory not persisted')
                        require(game.map_entry((12,8))&0xC00 if i<2 else not game.map_entry((12,8))&0xC00,
                                'Clock end collision does not match the trainer victories')
                    walk(game,(12,9))
                    game.probe_step(checks, 'gardenia-clock-north-spoke', UP, key, (12,8), 3)
                    walk(game,(12,6))
                elif badge==2:
                    # Walk the whole entrance -> room 1 -> room 2 -> leader chain.
                    game.warp(by['HEARTHOME_CITY_GYM_ENTRANCE_ROOM'],12,20)
                    for part,header in enumerate(('HEARTHOME_CITY_GYM_ENTRANCE_ROOM','HEARTHOME_CITY_GYM_TRAINER_ROOM_1','HEARTHOME_CITY_GYM_TRAINER_ROOM_2')):
                        if part==0:
                            walk(game,(4,4))
                            game.probe_step(checks, 'fantina-dark-door-safe-return', UP, by[header],
                                            (12,22), 3, settle=100, follower=(12,22))
                        interact(game,(12,16),checks=checks,label=f'fantina-light-torch-{part+1}')
                        require(game.flag(SINNOH,152+part),'Lamp did not light')
                        x=6 if part%2 else 12
                        walk(game,(x,4))
                        expected=by[('HEARTHOME_CITY_GYM_TRAINER_ROOM_1','HEARTHOME_CITY_GYM_TRAINER_ROOM_2','HEARTHOME_CITY_GYM_LEADER_ROOM')[part]]
                        game.probe_step(checks, f'fantina-lit-door-{part+1}', UP, expected,
                                        (12,22), 3, settle=100, follower=(12,22))
                    walk(game,(12,6))
                elif badge==3:
                    interact(game,(7,16),RIGHT,checks=checks,label='maylene-wrong-side-rail-tap')
                    require(game.object_tile(1)==(8,16) and not game.flag(SINNOH,170),'Wrong-side bag push moved the bag')
                    # A second object occupies the next rail stop in this
                    # labelled collision checkpoint. The push still uses A.
                    game.run_fixture(struct.pack('<BHHH',0x57,2,8,14))
                    interact(game,(8,17))
                    require(game.object_tile(1)==(8,16),'A blocked rail stop accepted a bag push')
                    game.run_fixture(struct.pack('<BHHH',0x57,2,16,16))
                    interact(game,(8,17));require(game.object_tile(1)==(8,14),'Valid rail push failed')
                    game.warp(key,12,21)
                    require(game.object_tile(1)==(8,16),'Maylene re-entry did not reset the rail attempt')
                    for i,x in enumerate((8,16)):
                        for step in range(3):
                            interact(game,(x,17-2*step),checks=checks,label=f'maylene-rail-{i+1}-push-{step+1}')
                            require(game.object_tile(i+1)==(x,14-2*step),'Bag rail footprint disagrees with object')
                        require(not game.map_entry((x,8))&0xC00,'Tire barrier stayed solid')
                    checks.append(dict(case='maylene-wrong-side-and-six-rail-pushes',result='pass'))
                    walk(game,(12,13));capture_3x(shot,out,'maylene-punching-bags')
                    walk(game,(12,6))
                elif badge==4:
                    interact(game,(19,9),RIGHT)
                    require(not game.flag(SINNOH,168) and not game.flag(SINNOH,169),'Blue switch skipped the middle-level prerequisite')
                    for level,x in enumerate((5,12,19)):
                        point,facing=(((5,20),UP),((12,11),RIGHT),((19,9),RIGHT))[level]
                        interact(game,point,facing,checks=checks,label=f'wake-water-switch-{level}')
                        require(not game.map_entry((x,12))&0xC00,f'Selected raft crossing stayed solid: level={level}, tile={game.tile()}, flags={[game.flag(SINNOH,b) for b in (168,169)]}, entry={game.map_entry((x,12)):04x}')
                        other=5 if x!=5 else 19
                        require(game.map_entry((other,12))&0xC00,'Unselected water crossing stayed walkable')
                        require(bool(game.map_entry((other,11))&0xC00)==(level>0),'Water level did not flood/drain the middle shore')
                        require(bool(game.map_entry((other,9))&0xC00)==(level==2),'High water did not flood the upper shore')
                        walk(game,(x,9));walk(game,(x,11))
                        game.probe_step(checks, f'wake-raft-level-{level}', DOWN, key, (x,12), 3)
                        capture_3x(shot,out,'wake-water-'+str(level))
                        if level<2:
                            expected_level=dict(map=key,tile=game.tile(),inventory=d022_inventory(game),
                                flags=[168] if level==1 else [],bridge=(x,12),entry=game.map_entry((x,12)))
                            save_native(game);game.gba.step(120)
                            with tempfile.TemporaryDirectory(prefix='horizon-water-cold-') as cold_tmp:
                                cold_rom=Path(cold_tmp)/ROM_NAME;shutil.copyfile(private,cold_rom)
                                shutil.copyfile(private.with_suffix('.sav'),cold_rom.with_suffix('.sav'))
                                checks.append(fresh_process(cold,cold_rom,ids,out,expected_level,100+level))
                        walk(game,(x,18))
                    checks.append(dict(case='wake-all-three-levels-and-dry-return',result='pass'))
                    walk(game,(12,6))
                elif badge==5:
                    for label,start,arrival in (
                        ('wrong-branch',(6,20),(6,12)),('return',(6,13),(6,19)),
                        ('right-branch',(18,20),(18,12)),('leader',(18,11),(12,6)),
                    ):
                        walk(game, start)
                        game.probe_step(checks, 'byron-lift-'+label, UP, key, arrival, 3, settle=100, follower=arrival)
                        if label == 'wrong-branch':
                            require(all(game.map_entry((12,y))&0xC00 for y in range(9,16)),
                                    'Byron wrong branch bypasses the return lift')

                elif badge==6:
                    # Standing tap and a sideways approach do not acquire momentum.
                    game.warp(key,7,8)
                    game.probe_step(checks, 'candice-side-snowball-tap', RIGHT, key, (7,8), 3)
                    require(not game.flag(SINNOH,160),'Sideways snowball tap broke it')
                    game.warp(key,8,9)
                    interact(game,(8,9),checks=checks,label='candice-standing-snowball-tap')
                    require(not game.flag(SINNOH,160),'Standing snowball tap broke it')
                    game.warp(key,12,11);capture_3x(shot,out,'candice-ice-snowballs')
                    game.warp(key,12,21)
                    for i,x in enumerate((8,16)):
                        walk(game,(x,20))
                        game.probe_step(checks, f'candice-ice-momentum-ball-{i+1}', UP, key, (x,8), 3,
                                        settle=240, follower=(x,8))
                        require(game.flag(SINNOH,160+i),'Single press did not slide and clear the snowball')
                        require(game.attribute((x,12))&255==0x20,'Snow lane is not real MB_ICE')
                        walk(game,(12,7))
                        if i==0:
                            walk(game,(8,8))
                            game.probe_step(checks, 'candice-snow-stopping-pad', DOWN, key, (8,20), 3,
                                            settle=240, follower=(8,20))
                            # The slide sets the durable receipt immediately.
                            # On load, GymLoad rebuilds this cached word from it.
                            checks.append(cold_pair(game, private, ids, out, 'candice-snow-pad', key,
                                                    reload_puzzle_word=0x8601))
                            walk(game,(18,21))
                    capture_3x(shot,out,'candice-cleared-snowballs')
                    checks.append(dict(case='candice-native-ice-momentum-side-and-standing-taps',result='pass'))
                    walk(game,(12,6))
                elif badge==7:
                    game.warp(by['SUNYSHORE_CITY_GYM_ROOM_1'],12,21)
                    for part in range(3):
                        room=by['SUNYSHORE_CITY_GYM_ROOM_'+str(part+1)]
                        for rotation in range(part+1):
                            interact(game,(12,18),checks=checks,label=f'volkner-room-{part+1}-rotation-{rotation+1}')
                        x=(12,16,8)[part];require(not game.map_entry((x,7))&0xC00,'Gear exit did not rotate open')
                        walk(game,(x,11))
                        capture_3x(shot,out,'volkner-gears-'+str(part))
                        walk(game,(x,8))
                        game.probe_step(checks, f'volkner-room-{part+1}-gear-bridge', UP, room, (x,7), 3)
                        walk(game,(x,6))
                        if part<2:
                            walk(game,(12,4));game.face_for_step(UP);game.gba.press(UP,8)
                            expected=by['SUNYSHORE_CITY_GYM_ROOM_'+str(part+2)]
                            game.wait(lambda:game.map_is(expected) and game.field_control(),'Volkner next gear room',1800,A)
                            game.gba.step(20)
                    walk(game,(12,6))
                    checks.append(dict(case='volkner-three-room-gear-bridges',result='pass'))
                game.gba.step(32)
                frames.append((name+' Gym',name.lower()+'-gym-3x.png'))
                checks.append(cold_pair(game, private, ids, out, 'gym-'+name.lower()+'-puzzle', key,
                                        reload_puzzle_word=0x8603 if badge == 6 else None))
                # Refuse the TM with a full TM pocket, then free exactly one slot.
                slots,packed=struct.unpack('<IH',game.gba.read(ids['gBagPockets']+8*2,6));count=packed&1023
                original=game.gba.read(slots,count*4);_,b2=game.blocks();crypt=game.gba.read16(game.gba.core,b2+0x44)
                tm=struct.unpack('<8H',game.gba.read(ids['sSinnohGymTMs'],16))[badge]
                game.write(slots,struct.pack('<HH',tm,crypt^999)*count)
                game.face_for_step(UP);team=battle(game,name)
                roster=json.loads((Path(__file__).resolve().parents[1]/'content/rules/trainers.json').read_text())['sinnoh_trainers'][badge]
                tier=0 if badge<4 else 1
                require(len(team)==len(roster['teams'][tier]),name+' linked factory selected the wrong roster size')
                target=(5,9,13,17,21,25,29,33,37)[badge+1]+3
                require(team[-1]['level']==target,name+' prospective badge scaling differs')
                require(game.badges()[SINNOH]&(1<<badge) and won(game,badge+1),'Leader win missed badge/defeat receipt')
                require(not game.flag(SINNOH,176+badge),'Full TM pocket consumed receipt')
                slots=struct.unpack('<I',game.gba.read(ids['gBagPockets']+8*2,4))[0]
                _,current_b2=game.blocks();current_key=game.gba.read16(game.gba.core,current_b2+0x44)
                restored=b''.join(struct.pack('<HH',item,quantity^crypt^current_key) for item,quantity in struct.iter_unpack('<HH',original))
                game.write(slots,restored);game.face_for_step(UP);game.gba.step(32);game.talk('HorizonSinnoh_Leader'+name+'BadgeText')
                require(game.flag(SINNOH,176+badge) and game.item_count(2,tm)==1,f'TM retry failed: receipt={game.flag(SINNOH,176+badge)}, item={tm}, quantity={game.item_count(2,tm)}')
                before=game.badges(),game.item_count(2,tm)
                # Answer the native yes/no rematch prompt and play another duel.
                game.prepare_campaign_party();game.gba.press(A)
                game.wait(lambda:game.task('Task_HandleYesNoInput') is not None,'Gym rematch offer',1800,A)
                game.gba.step(12);game.gba.press(A)
                game.wait(lambda:game.callback('CB2_InitBattle'),'Gym rematch battle',1800,A)
                game.wait(game.field_control,'Gym rematch return',25000,A)
                require(game.read('gBattleOutcome',8)==1 and (game.badges(),game.item_count(2,tm))==before,'Rematch duplicated badge or TM')
                checks.append(dict(case='leader-victory-full-bag-retry-rematch',name=name,team=team,result='pass'))
                print(name+' Gym puzzle, leader, TM retry and rematch passed',flush=True)
            waterfall=runtime['gift_registry']['Waterfall']
            game.campaign_actor(waterfall);game.talk('HorizonSinnoh_GiftReceivedText')
            require(game.flag(SINNOH,191),'Beacon did not open Jasmine Waterfall delivery')
            checks.append(dict(case='beacon-opens-jasmine-waterfall',result='pass'))
            for index,name in enumerate(('203','Hearthome','Pastoria','Canalave','League')):
                actor=actors['Barry'+name];slot=14+index
                if index==4:
                    game.campaign_actor(actor);game.grant_campaign_badges(SINNOH,7)
                    game.talk('HorizonSinnoh_GymLockedText')
                    require(not won(game,18),'Seven Sinnoh badges opened the League Barry duel')
                    game.grant_campaign_badges(SINNOH,8)
                    checks.append(dict(case='league-barry-refuses-seven-local-badges',result='pass'))
                for choice in (1,2,3):
                    set_slot(game,slot,False)
                    game.campaign_flag(SINNOH,229,bool(choice&1));game.campaign_flag(SINNOH,230,bool(choice&2))
                    if choice==1:
                        game.campaign_actor(actor);battle(game,'Barry '+name+' loss',lose=True)
                        require(not won(game,slot),'Barry loss committed a defeat receipt')
                    game.campaign_actor(actor);team=battle(game,'Barry '+name)
                    require(won(game,slot),'Barry win did not set its dedicated encounter slot')
                    family=({390,391,392},{393,394,395},{387,388,389})[choice-1]
                    require(team and team[-1]['species'] in family,'Barry did not counter the saved starter')
                    require(game.record()[512:896]==other_banks,'Barry fight mutated another trainer bank')
                    checks.append(dict(case='barry-starter-variant-win-and-loss-retry',name=name,choice=choice,team=team,result='pass'))
                print('Barry '+name+' variants and loss/retry passed',flush=True)
            require(not won(game,864),'Post-opening Barry fights mutated legacy slot 864')
            require([game.record()[region_offset(r):region_offset(r)+96] for r in range(3)]==other_records,'Gyms mutated another regional record')
            key=by['SUNYSHORE_CITY_GYM_ROOM_3'];game.warp(key,12,18)
            expected=dict(map=key,tile=game.tile(),inventory=d022_inventory(game),flags=list(range(176,184)),bridge=(8,7),entry=game.map_entry((8,7)))
            saved=save_native(game)
        finally:gba.close()
        checks.append(battery_receipt(private,saved,out,'gyms-completed-saved'))
        for index in (1,2):checks.append(fresh_process(cold,private,ids,out,expected,index))
    checks.extend(verify_recovery(rom,ids,runtime,out))
    sheet=Image.new('RGB',(1440,480*4),'#171717');draw=ImageDraw.Draw(sheet)
    for i,(label,file) in enumerate(frames):
        with Image.open(out/file) as im:sheet.paste(im,(720*(i%2),480*(i//2)))
        draw.text((720*(i%2)+8,480*(i//2)+8),label,fill='white',stroke_width=2,stroke_fill='black')
    sheet.save(out/'sinnoh-gyms-3x.png')
    (out/'gyms-verification.json').write_text(json.dumps(dict(scope='M4.4b-2 release',rom_sha256=digest(rom),checks=checks),indent=2)+'\n')
    return checks
