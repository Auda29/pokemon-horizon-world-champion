#!/usr/bin/env python3
"""M4.2d-2a native exteriors: live capture, effect regions, real-DS sheets."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw
from gba_m4_johto_preview import capture_game
from gba_m4_johto_verify import JohtoTravelGame, johto_symbols
from gba_m4_hoenn_verify import release_rom, require
from gba_m42d1_verify import SCENES as APPROVED, player_visibility
from ds_to_gba.johto import map_id

SCENES = (
    ('Route36_sudowoodo','Route36',62,23,False),
    ('NationalPark_fountain','NationalPark',51,32,True),
    ('NationalPark_entrance','NationalPark',41,71,False),
    ('EcruteakCity_burned-tower','EcruteakCity',24,19,True),
    ('EcruteakCity_dance-theater','EcruteakCity',45,46,False),
    ('BlackthornCity_gym','BlackthornCity',28,24,False),
    ('BlackthornCity_stone_terraces','BlackthornCity',44,41,False),
    ('IndigoPlateau_facade','IndigoPlateau',16,5,True),
    ('LakeOfRage_gyarados','LakeOfRage',45,40,False),
    ('LakeOfRage_lance','LakeOfRage',47,52,False),
    *APPROVED,
    ('BlackthornCity_gym_roof','BlackthornCity',28,21,True),
    ('BlackthornCity_terrace_house_full','BlackthornCity',44,38,True),
    ('EcruteakCity_theater_full','EcruteakCity',45,43,True),
    ('EcruteakCity_burned_tower_full','EcruteakCity',24,17,True),
    ('OlivineCity_lighthouse_lantern','OlivineCity',45,30,True),
    ('OlivineHarbor_aqua_full','OlivineHarbor',35,20,True),
    ('IndigoPlateau_approach','IndigoPlateau',16,10,False),
    ('NewBarkTown_lab','NewBarkTown',12,10,False),
    ('NewBarkTown_home','NewBarkTown',23,13,False),
    ('CherrygroveCity_center','CherrygroveCity',52,8,False),
    ('VioletCity_tower','VioletCity',39,6,False),
    ('VioletCity_school','VioletCity',47,34,False),
    ('VioletCity_bridges','VioletCity',39,20,False),
    ('VioletCity_bridge_north','VioletCity',39,13,True),
    ('VioletCity_bridge_south','VioletCity',39,24,True),
    ('AzaleaTown_workshop','AzaleaTown',15,7,False),
    ('AzaleaTown_well','AzaleaTown',49,7,False),
    ('AzaleaTown_gym','AzaleaTown',21,24,False),
    ('CianwoodCity_pharmacy','CianwoodCity',19,51,False),
    ('CianwoodCity_gym','CianwoodCity',12,38,False),
    ('CianwoodCity_coast','CianwoodCity',26,30,False),
    ('MahoganyTown_shop','MahoganyTown',16,15,False),
    ('MahoganyTown_gym','MahoganyTown',11,24,False),
    ('BlackthornCity_houses','BlackthornCity',20,38,False),
    ('BlackthornCity_icepath','BlackthornCity',57,17,False),
    ('BlackthornCity_den','BlackthornCity',32,5,False),
    ('Route34_daycare','Route34',16,27,False),
    ('Route39_barn','Route39',3,30,False),
    ('Route39_farm','Route39',9,5,False),
    ('Route40_shore','Route40',18,20,False),
    ('Route42_tunnel','Route42',19,12,False),
    ('Route26_approach','Route26',13,9,False),
    ('Route26_gate','Route26',13,7,True),
    ('Route44_icepath','Route44',89,10,False),
    ('Route27_shore','Route27',22,12,False),
    ('Route32_cliffs','Route32',14,143,False),
    ('Route33_cliffs','Route33',19,14,False),
    ('Route44_lake','Route44',61,13,False),
)


def position_capture(game, name, x, y):
    # Native SetWarpDestination takes signed-byte coordinates. Reach the
    # southern Union Cave approach by controller from a valid checkpoint.
    if name == 'Route32' and (x,y) == (14,143):
        game.warp(map_id(name),17,126)
        game.gba.step(320)
        game.walk_opening('DDDDDDDRDDDDDDDDDDDDDLLLUUUL')
    else:
        game.warp(map_id(name),x,y)
    game.gba.step(320)
    require(game.tile()==(x,y), f'{name}: capture expected {(x,y)}, got {game.tile()}')


def capture(rom,out,ds):
    out.mkdir(parents=True,exist_ok=True)
    native=out/'1x';native.mkdir(exist_ok=True)
    index={}
    with capture_game(rom,out,JohtoTravelGame,('gSprites','gWeatherPtr')) as (game,snapshot):
        game.symbols.update(johto_symbols(rom))
        game.johto_starter()
        for key,name,x,y,hidden in SCENES:
            position_capture(game,name,x,y)
            player_visibility(game,hidden)
            snapshot(key)
            Image.open(out/(key+'.png')).resize((240,160),Image.Resampling.NEAREST).save(native/(key+'.png'))
            index[key]=dict(map=name,checkpoint=[x,y],player_hidden=hidden)
        for key,name,x,y in (
                ('Route41_whirlpool1','Route41',23,9),
                ('Route41_whirlpool2','Route41',56,24),
                ('Route41_whirlpool3','Route41',9,41),
                ('Route41_whirlpool4','Route41',39,52),
                ('Route45_waterfall1','Route45',13,56),
                ('Route45_waterfall2','Route45',12,97),
                ('Route45_waterfall3','Route45',14,124)):
            position_capture(game,name,x,y);player_visibility(game,True);snapshot(key)
            Image.open(out/(key+'.png')).resize((240,160),Image.Resampling.NEAREST).save(native/(key+'.png'))
            index[key]=dict(map=name,checkpoint=[x,y],player_hidden=True)
        bridges={}
        for label,start,finish in (('north',(39,11),(39,15)),('south',(39,22),(39,26))):
            position_capture(game,'VioletCity',*start)
            player_visibility(game,False)
            snapshot('bridge_'+label+'_before')
            game.walk_opening('DD')
            snapshot('bridge_'+label+'_on_deck')
            game.walk_opening('DD')
            require(game.tile()==finish,f'Violet {label}: native bridge traversal failed')
            snapshot('bridge_'+label+'_after')
            bridges[label]=dict(start=start,arrival=game.tile())
            for suffix in ('before','on_deck','after'):
                key='bridge_'+label+'_'+suffix
                Image.open(out/(key+'.png')).resize((240,160),Image.Resampling.NEAREST).save(native/(key+'.png'))
        (out/'bridge-proof.json').write_text(json.dumps(bridges,indent=2)+'\n')
        # A full General cycle, sampled every sixteen VBlanks, with a stationary
        # camera. Rain is a separate overlay and is explicitly excluded from the
        # Park/waterfall static-control checks.
        effects={}
        for key,name,x,y in (
                ('park_water','NationalPark',51,32),
                ('park_flowers','NationalPark',41,71),
                ('rage_rain_water','LakeOfRage',45,40),
                ('waterfall','Route45',13,56),
                ('waterfall2','Route45',12,97),('waterfall3','Route45',14,124),
                ('whirlpool1','Route41',23,9),('whirlpool2','Route41',56,24),
                ('whirlpool3','Route41',9,41),('whirlpool4','Route41',39,52)):
            position_capture(game,name,x,y);player_visibility(game,True)
            frames=[]
            dma={'water':[],'flowers':[],'waterfall':[]}
            if name=='Route41':dma['currents']=[]
            if name=='LakeOfRage':
                weather=game.read('gWeatherPtr')
                current=game.gba.read(weather+0x210,1)[0]
                require(current==3,f'Lake of Rage: expected native WEATHER_RAIN (3), got {current}')
                effects['weather']=dict(current=current,pointer=weather)

            for tick in range(0,257,16):
                if tick:game.gba.step(16)
                shot=f'effect_{key}_{tick:03}';snapshot(shot)
                frame=Image.open(out/(shot+'.png')).resize((240,160),Image.Resampling.NEAREST)
                frame.save(native/(shot+'.png'));frames.append(frame)
                for effect,start,count in (('water',432,30),('flowers',508,4),('waterfall',496,6)):
                    dma[effect].append(hashlib.sha256(game.gba.read(0x6000000+start*32,count*32)).hexdigest())
                if name=='Route41':dma['currents'].append(hashlib.sha256(game.gba.read(0x6000000+1008*32,8*32)).hexdigest())
            expected={'water':8,'flowers':3,'waterfall':4,'currents':8}
            for effect,hashes in dma.items():
                require(len(set(hashes))==expected[effect],f'{key}: wrong {effect} DMA states: {len(set(hashes))}')
                require(hashes[0]==hashes[-1],f'{key}: {effect} DMA cycle does not close')
            rois={
                'park_water':((160,40,176,56),(16,120,32,136)),
                'park_flowers':((144,24,160,40),(112,104,128,120)),
                'waterfall':((112,40,128,88),(160,104,176,120)),
            }
            pixel_proof={}
            if key in rois:
                effect,control=rois[key]
                hashes=lambda box:[hashlib.sha256(im.crop(box).tobytes()).hexdigest() for im in frames]
                wet,dry=hashes(effect),hashes(control)
                require(len(set(wet))>1,f'{key}: visible effect never changes')
                require(len(set(dry))==1,f'{key}: static control changes')
                require(wet[0]==wet[-1],f'{key}: visible cycle does not close')
                pixel_proof=dict(effect_roi=effect,static_roi=control,distinct_effect_states=len(set(wet)),effect_sha256=wet,static_sha256=dry)
            if name=='Route41':
                roi=(96,56,144,104)
                wet=[hashlib.sha256(im.crop(roi).tobytes()).hexdigest() for im in frames]
                require(len(set(wet))>1 and wet[0]==wet[-1],f'{key}: visible vortex must animate and loop')
                pixel_proof=dict(effect_roi=roi,distinct_effect_states=len(set(wet)),effect_sha256=wet)
            if key in ('waterfall2','waterfall3'):
                roi=(112,40,128,88)
                wet=[hashlib.sha256(im.crop(roi).tobytes()).hexdigest() for im in frames]
                require(len(set(wet))>1 and wet[0]==wet[-1],f'{key}: visible waterfall must animate and loop')
                pixel_proof=dict(effect_roi=roi,distinct_effect_states=len(set(wet)),effect_sha256=wet)
            effects[key]=dict(dma=dma,dma_states={k:len(set(v)) for k,v in dma.items()},pixels=pixel_proof,frames=list(range(0,257,16)),full_frame_sha256=[hashlib.sha256(im.tobytes()).hexdigest() for im in frames])
        (out/'effects.json').write_text(json.dumps(effects,indent=2)+'\n')
    # Preserve each native screen's aspect ratio and actual emulator camera.
    pairs=[]
    for key in index:
        if not (ds/(key+'.png')).is_file():continue
        pairs.append(key)
        for scale in (1,3):
            sheet=Image.new('RGB',(512*scale,224*scale),(25,29,32))
            sheet.paste(Image.open(ds/(key+'.png')).convert('RGB').resize((256*scale,192*scale),Image.Resampling.NEAREST),(0,24*scale))
            sheet.paste(Image.open(native/(key+'.png')).resize((240*scale,160*scale),Image.Resampling.NEAREST),(272*scale,40*scale))
            d=ImageDraw.Draw(sheet);d.text((4*scale,4*scale),'HeartGold US | real DS',fill='white');d.text((272*scale,4*scale),'M4.2d-2a | native GBA',fill='white')
            sheet.save(out/f'compare_d2a_{key}_{scale}x.png')
    for number,start in enumerate(range(0,len(pairs),3),1):
        for scale in (1,3):
            sheet=Image.new('RGB',(512*scale,224*scale*len(pairs[start:start+3])),(25,29,32))
            for row,key in enumerate(pairs[start:start+3]):sheet.paste(Image.open(out/f'compare_d2a_{key}_{scale}x.png'),(0,row*224*scale))
            sheet.save(out/f'compare_d2a_{number:02}_{scale}x.png')
    (out/'index.json').write_text(json.dumps(index,indent=2)+'\n')
    (out/'build-proof.json').write_text(json.dumps(dict(bundle=str(rom.parent),rom_sha256=hashlib.sha256(rom.read_bytes()).hexdigest()),indent=2)+'\n')
    print(f'Captured {len(index)} scenes and {len(pairs)} real DS pairs')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',type=Path,required=True);p.add_argument('--out',type=Path,default=Path('/tmp/m42d2a-captures'))
    p.add_argument('--ds',type=Path,default=Path('/tmp/ds-vs-gba-johto/ds'))
    args=p.parse_args();rom,_=release_rom(args.bundle);capture(rom,args.out,args.ds)
