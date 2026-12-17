#!/usr/bin/env python3
"""Capture all native Johto interiors and twelve real-DS benchmark pairs."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from PIL import Image, ImageDraw

from ds_to_gba.johto import map_id
from ds_to_gba.johto_native_interiors import MATERIALS
from gba_m3_verify import KANTO, PROFESSORS
from gba_m42d1_verify import player_visibility
from gba_m4_hoenn_verify import release_rom, require
from gba_m4_johto_preview import capture_game
from gba_m4_johto_verify import JohtoTravelGame, johto_symbols
from gba_save_restart_test import HZSV_OFFSET

PAIRS = (
    'BurnedTower_B1F', 'DragonsDen_Shrine', 'IndigoPlateau_LanceRoom',
    'GoldenrodCity_Gym', 'MahoganyTown_GymLeaderRoom', 'CianwoodCity_Gym',
    'BlackthornCity_Gym', 'RadioTower_ObservationDeck',
    'RocketHQ_B2F_generator_20', 'OlivineLighthouse_6F',
    'NationalPark_fountain', 'EcruteakCity_dance-theater',
)
LIVE_FLAGS = {
    'BurnedTower_B1F': {201}, 'OlivineLighthouse_6F': {205},
    'RocketHQ_B2F': {208, 209}, 'RadioTower_ObservationDeck': {210, 211},
}

FLOOR_WALKS = (
    ('lantern_north_aisle', 'OlivineLighthouse_6F', (4, 6), 'UU', ((4, 5), (4, 4))),
    ('shrine_west_aisle', 'DragonsDen_Shrine', (3, 10), 'DDDDD',
     ((3, 11), (3, 12), (3, 13), (3, 14), (3, 15))),
    ('shrine_east_aisle', 'DragonsDen_Shrine', (9, 10), 'DDDDD',
     ((9, 11), (9, 12), (9, 13), (9, 14), (9, 15))),
)
LANDMARK_ENTRANCES = (
    ('GoldenrodCity', (54, 30), 'RadioTower_1F'),
    ('OlivineCity', (45, 40), 'OlivineLighthouse_1F'),
    ('OlivineLighthouse_Exterior', (8, 13), 'OlivineLighthouse_3F'),
)


def movement_probes(game, snapshot, maps):
    from gba_m3_verify import UP

    results = {}
    for key,name,start,route,targets in FLOOR_WALKS:
        game.warp(map_id(name),*start)
        m = maps[name]
        for direction,(x,y) in zip(route,targets,strict=True):
            require(not m['collision'][y*m['width']+x],f'{name} {(x,y)} must be walkable')
            game.walk_opening(direction)
            require(game.map_is(map_id(name)) and game.tile()==(x,y),
                    f'{key}: expected {(x,y)}, got {game.tile()}')
            snapshot(f'{key}_{x}_{y}')
        results[key] = dict(map=name, start=start, inputs=route, walked=targets)
    for name,start,destination in LANDMARK_ENTRANCES:
        game.warp(map_id(name),*start)
        game.gba.step(18,UP)
        game.wait(lambda: game.map_is(map_id(destination)) and game.field_control(),
                  f'enter {destination} by controller',1200)
        results[name] = dict(start=start, inputs='U', arrived=destination, tile=game.tile())
    return results


def capture(rom, out, ds, metadata):
    native, enlarged = out / '1x', out / '3x'
    for folder in (native, enlarged):folder.mkdir(parents=True,exist_ok=True)
    references = {e['scene']:e for e in json.loads((ds / 'manifest.json').read_text())}
    maps = {m['name']:m for m in json.loads(metadata.read_text())}
    scenes = {}
    for scene in PAIRS:
        location = references[scene]['gba']
        scenes[scene] = dict(location)
    # The archived comparison centered on a solid rubble tile. Move the live
    # player to the adjoining clear apron without changing map geometry.
    scenes['BurnedTower_B1F']['checkpoint'] = [15, 18]
    for name,m in maps.items():
        if m['style'] not in MATERIALS or name in scenes:continue
        # One native gameplay frame for every additional room, centered on its
        # leader or reciprocal entrance. All checkpoints are floor squares.
        from ds_to_gba.johto_m4_rooms import LEADERS
        focus = LEADERS.get(name)
        if focus:
            x,y=focus[0],focus[1]+1
        else:
            warp=m['warps'][0];x,y=warp['x'],warp['y']-1
        # Semantic positions alone do not encode collision; use the canonical
        # room's entry or leader checkpoint and verify arrival in the emulator.
        if name.startswith('RadioTower_'):x,y=12,7
        elif name.startswith('OlivineLighthouse_'):x,y=8,6
        elif name=='RocketHQ_B1F':x,y=10,10
        elif name=='RocketHQ_B2F':x,y=41,14
        elif name=='IcePath_1F':x,y=47,9
        warps={(w['x'],w['y']) for w in m['warps']}
        floor=[(i%m['width'],i//m['width']) for i,c in enumerate(m['collision'])
               if not c and m['art_roles'][i] not in ('remote_floor','ice')
               and (i%m['width'],i//m['width']) not in warps]
        if (x,y) not in floor:
            x,y=min(floor,key=lambda p:(abs(p[0]-x)+abs(p[1]-y),p))
        scenes[name]=dict(map=name,checkpoint=[x,y],player_hidden=False)
    scenes.update({
        'BlackthornCity_Gym_crossing':dict(map='BlackthornCity_Gym',checkpoint=[12,16],player_hidden=False),
        'IndigoPlateau_LanceRoom_full':dict(map='IndigoPlateau_LanceRoom',checkpoint=[6,4],player_hidden=True),
        'EcruteakCity_theater_full':dict(map='EcruteakCity',checkpoint=[45,43],player_hidden=True),
        'EcruteakCity_burned_tower_full':dict(map='EcruteakCity',checkpoint=[24,17],player_hidden=True),
        'GoldenrodCity_radio_aerial':dict(map='GoldenrodCity',checkpoint=[54,23],player_hidden=True),
        'OlivineCity_beacon':dict(map='OlivineCity',checkpoint=[45,31],player_hidden=True),
        'OlivineLighthouse_Exterior_beacon':dict(map='OlivineLighthouse_Exterior',checkpoint=[8,5],player_hidden=True),
    })
    index={}
    effects={}
    with capture_game(rom,enlarged,JohtoTravelGame,('gSprites',)) as (game,snapshot):
        game.symbols.update(johto_symbols(rom))
        game.new_game(KANTO);game.at(PROFESSORS[KANTO]);game.starter_menu(KANTO,1)
        game.league_checkpoint();game.write(game.blocks()[0]+HZSV_OFFSET+16,b'\xff')
        for key,location in scenes.items():
            name=location['map'];x,y=location['checkpoint']
            for bit in (196,198,200,201,205,206,207,208,209,210,211):
                game.set_regional_flag(bit,bit not in LIVE_FLAGS.get(name,set()))
            game.set_regional_flag(218,False)
            if name=='IndigoPlateau_HallOfFame':
                from gba_m2a_verify import WARP, WAITSTATE
                group,number=divmod(game.symbols[map_id(name)],256)
                game.start_fixture(struct.pack('<BBBBhhB',WARP,group,number,255,x,y,WAITSTATE))
                # The award guard reports unfinished League work in this
                # art-only fixture. Dismiss it to expose the entire room.
                # Actual awards and the native Save prompt are verified live.
                from gba_m3_verify import A
                game.gba.step(320)
                game.wait(game.field_control,'dismiss Hall capture dialogue',900,A)
                game.gba.step(32)
                location['hall_entry_dialogue_dismissed']=True
            else:
                game.warp(map_id(name),x,y);game.gba.step(320)
            require(game.tile()==(x,y),f'{key}: expected {(x,y)}, got {game.tile()}')
            if name in maps and not location['player_hidden']:
                require(not maps[name]['collision'][y*maps[name]['width']+x],key+': capture must stand on real floor')
            player_visibility(game,location['player_hidden']);snapshot(key)
            Image.open(enlarged/(key+'.png')).resize((240,160),Image.Resampling.NEAREST).save(native/(key+'.png'))
            index[key]=location
            if key in ('CianwoodCity_Gym','BlackthornCity_Gym'):
                start,count=(496,6) if key=='CianwoodCity_Gym' else (672,4)
                frames=[];dma=[]
                player_visibility(game,True)
                for tick in range(0,257,16):
                    if tick:game.gba.step(16)
                    shot=f'effect_{key}_{tick:03}'
                    snapshot(shot)
                    frame=Image.open(enlarged/(shot+'.png')).resize((240,160),Image.Resampling.NEAREST)
                    frame.save(native/(shot+'.png'));frames.append(frame)
                    dma.append(hashlib.sha256(game.gba.read(0x6000000+start*32,count*32)).hexdigest())
                require(len(set(dma))==4 and dma[0]==dma[-1],key+': native animation must have four states and loop')
                effect,control=((112,0,128,48),(160,88,176,104)) if key=='CianwoodCity_Gym' else ((16,48,32,64),(112,136,128,152))
                def region_hashes(box):return [hashlib.sha256(f.crop(box).tobytes()).hexdigest() for f in frames]
                changing,static=region_hashes(effect),region_hashes(control)
                require(len(set(changing))==4 and changing[0]==changing[-1],key+': visible animation must loop through four states')
                require(len(set(static))==1,key+': adjacent static control must stay fixed')
                effects[key]=dict(first_tile=start,tile_count=count,distinct_dma_states=len(set(dma)),dma_sha256=dma,
                                  effect_roi=effect,static_roi=control,effect_sha256=changing,static_sha256=static)
                player_visibility(game,location['player_hidden'])
            if key=='CianwoodCity_Gym':
                game.set_regional_flag(218)
                game.warp(map_id(name),x,y);game.gba.step(320);snapshot('CianwoodCity_Gym_dry')
                Image.open(enlarged/'CianwoodCity_Gym_dry.png').resize((240,160),Image.Resampling.NEAREST).save(native/'CianwoodCity_Gym_dry.png')
                index['CianwoodCity_Gym_dry']=dict(location,state='switch stopped / ON_LOAD')
        def snapshot_movement(key):
            snapshot(key)
            Image.open(enlarged/(key+'.png')).resize((240,160),Image.Resampling.NEAREST).save(native/(key+'.png'))
        movement = movement_probes(game,snapshot_movement,maps)
    for key in PAIRS:
        retail=Image.open(ds/'ds'/(key+'.png')).convert('RGB')
        frame=Image.open(native/(key+'.png')).convert('RGB')
        for scale in (1,3):
            sheet=Image.new('RGB',(512*scale,224*scale),(25,29,32))
            sheet.paste(retail.resize((256*scale,192*scale),Image.Resampling.NEAREST),(0,24*scale))
            sheet.paste(frame.resize((240*scale,160*scale),Image.Resampling.NEAREST),(272*scale,40*scale))
            d=ImageDraw.Draw(sheet);d.text((4*scale,4*scale),'HeartGold US | real DS',fill='white')
            d.text((272*scale,4*scale),'M4.2d-2b | native GBA',fill='white')
            d.text((4*scale,216*scale),key,fill='#e0bd72')
            sheet.save(out/f'compare_{key}_{scale}x.png')
    for number,start in enumerate(range(0,len(PAIRS),3),1):
        for scale in (1,3):
            group=PAIRS[start:start+3];sheet=Image.new('RGB',(512*scale,224*scale*len(group)))
            for row,key in enumerate(group):sheet.paste(Image.open(out/f'compare_{key}_{scale}x.png'),(0,row*224*scale))
            sheet.save(out/f'compare_{number:02}_{scale}x.png')
    (out/'interior-effects.json').write_text(json.dumps(effects,indent=2)+'\n')
    (out/'capture-index.json').write_text(json.dumps(dict(rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest(),scenes=index,movement=movement),indent=2)+'\n')
    print(f'Captured {len(index)} native gameplay scenes; {len(PAIRS)} real-DS pairs')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=Path,required=True)
    p.add_argument('--metadata',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('/tmp/m42d2b-captures'))
    p.add_argument('--ds',type=Path,default=Path('/tmp/ds-vs-gba-johto'))
    args=p.parse_args();rom,_=release_rom(args.bundle)
    capture(rom,args.out,args.ds,args.metadata)
