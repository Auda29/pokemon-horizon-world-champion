#!/usr/bin/env python3
"""Assemble release captures and locally recorded Platinum top screens."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import random
import shutil
import tempfile

from PIL import Image, ImageDraw, ImageFont

from gba_build import digest
from gba_m3_verify import SINNOH, elf_symbols
from gba_m4_hoenn_verify import MGBA, ROM_NAME, release_rom, require
from gba_m4_kanto_verify import frame_buffer, symbols
from gba_m4_sinnoh_verify import SinnohRuntimeGame

CAPTION_FONT = ImageFont.truetype('DejaVuSans.ttf', 17)

PLATINUM_SHA256 = '67de86a1bc8e7eb6479dbbbd6e8f5edfc2fa160576a38e40e06d2180ed63b110'
PLATINUM_SCENES = (
    ('twinleaf-bedroom', 'TWINLEAF_TOWN_PLAYER_HOUSE_2F', 'Twinleaf guest bedroom',
     'Camera centered at the television approach', (7, 5)),
    ('twinleaf-house-1f', 'TWINLEAF_TOWN_PLAYER_HOUSE_1F', 'Twinleaf guest house, ground floor',
     'Camera follows the arrival on the upper stair mat', (11, 4)),
    ('twinleaf-town', 'TWINLEAF_TOWN', 'Twinleaf player-house frontage',
     'Camera centered on the street below the player-house door', (20, 22)),
    ('twinleaf-north-lane', 'TWINLEAF_TOWN', 'Twinleaf north lane',
     'Camera centered on the north lane below the Route 201 entrance', (16, 5)),
    ('twinleaf-rival-frontage', 'TWINLEAF_TOWN', 'Twinleaf rival-house frontage',
     'Camera centered below the rival-house door', (9, 13)),
    ('twinleaf-rival-house', 'TWINLEAF_TOWN_RIVAL_HOUSE_1F', 'Twinleaf rival-house interior',
     'Camera on the entrance approach facing the rug and rival’s mother', (6, 10)),
    ('twinleaf-rival-bedroom', 'TWINLEAF_TOWN_RIVAL_HOUSE_2F', 'Twinleaf rival bedroom',
     'Camera centered at the stair arrival during the rival’s dialogue', (11, 4)),
    ('route-201-entrance', 'ROUTE_201', 'Route 201 from Twinleaf',
     'Camera follows the northbound player between the tree rows', (16, 28)),
    ('route-201-crossing', 'ROUTE_201', 'Route 201 crossing',
     'Camera follows the player at the path and tall grass junction', (15, 20)),
    ('sandgem-town', 'SANDGEM_TOWN', 'Sandgem street',
     'Camera follows the player near Rowan’s lab', (8, 12)),
)


INTERIOR_CAMERAS = {
    'TWINLEAF_TOWN_PLAYER_HOUSE_1F', 'TWINLEAF_TOWN_PLAYER_HOUSE_2F',
    'TWINLEAF_TOWN_RIVAL_HOUSE_1F', 'TWINLEAF_TOWN_RIVAL_HOUSE_2F',
}

WORLD = (
    ('Twinleaf Town', 'twinleaf_town'), ('Sandgem Town', 'sandgem_town'),
    ('Jubilife City', 'jubilife_city'), ('Oreburgh City', 'oreburgh_city'),
    ('Floaroma Town', 'floaroma_town'), ('Eterna Forest', 'eterna_forest'),
    ('Eterna City', 'eterna_city'), ('Hearthome City', 'hearthome_city'),
    ('Veilstone City', 'veilstone_city'), ('Pastoria City', 'pastoria_city'),
    ('Celestic Town', 'celestic_town'), ('Canalave City', 'canalave_city'),
    ('Canalave Harbor (0x5256)', 'canalave_harbor'), ('Iron Island', 'iron_island'),
    ('Snowpoint City', 'snowpoint_city'), ('Route 217', 'route_217'),
    ('Spear Pillar', 'spear_pillar'), ('Distortion World', 'distortion_world_1f'),
    ('Sunyshore lower street', 'sunyshore-underpass'), ('Sunyshore solar walkway', 'sunyshore-overpass'),
    ('Pokémon League', 'pokemon_league'),
)

WORLD_VIEWS = {
    'TWINLEAF_TOWN': (20, 23),             # Player house
    'SANDGEM_TOWN': (8, 12),               # Rowan's lab
    'JUBILIFE_CITY': (15, 17),             # Pokétch Company
    'OREBURGH_CITY': (47, 57),             # Mine entrance
    'FLOAROMA_TOWN': (20, 45),             # Flower shop
    'ETERNA_FOREST': (64, 10),             # Old Chateau approach
    'ETERNA_CITY': (17, 10),               # Galactic building
    'HEARTHOME_CITY': (31, 21),            # Contest Hall
    'VEILSTONE_CITY': (45, 15),            # Galactic HQ
    'PASTORIA_CITY': (34, 11),             # Great Marsh entry
    'CELESTIC_TOWN': (15, 13),             # Ruins
    'CANALAVE_CITY': (5, 16),              # Library
    'SNOWPOINT_CITY': (14, 6),             # Temple approach
    'ROUTE_217': (8, 51),                  # West house and trail
    'POKEMON_LEAGUE': (15, 23),            # Waterfall headwaters
}

GYMS = ('Roark', 'Gardenia', 'Fantina', 'Maylene', 'Wake', 'Byron', 'Candice', 'Volkner')
STORY = (
    ('Mars at Valley Windworks', 'windworksmars'), ('Jupiter at Eterna', 'eternajupiter'),
    ('Saturn at drained Lake Valor', 'valorsaturn'), ('Cyrus at Galactic HQ', 'hqcyrus'),
    ('Barry and Jupiter at Lake Acuity', 'acuitywitness'), ('Spear Pillar tag battle', 'speartag'),
    ('Origin Giratina', 'giratina-defeat'), ('Champion Cynthia', 'league-cynthia'),
    ('Hall of Fame', 'hall-of-fame'),
)


def frame_hash(path):
    with Image.open(path) as frame:
        return sha256(frame.convert('RGB').tobytes()).hexdigest()


def contact_sheet(panels, destination, columns, panel_size):
    width, height = panel_size
    stride = height+28
    sheet = Image.new('RGB', (columns*width, stride*((len(panels)+columns-1)//columns)), '#18212b')
    draw = ImageDraw.Draw(sheet)
    for i, (caption, path) in enumerate(panels):
        x, y = width*(i%columns), stride*(i//columns)
        with Image.open(path) as image:
            frame = image.convert('RGB')
            require(frame.width * height == frame.height * width, f'Unexpected capture ratio in {path}')
            sheet.paste(frame.resize(panel_size, Image.Resampling.NEAREST), (x, y+28))
        draw.text((x+10, y+7), caption, fill='#fff', font=CAPTION_FONT)
    sheet.save(destination)


def capture_comparisons(rom, rom_sha, runtime, out, *, world=False):
    ids = symbols(rom) | elf_symbols(rom.with_suffix('.elf').read_bytes(),
                                    {'gFieldCamera', 'sFieldCameraOffset',
                                     'gTotalCameraPixelOffsetX', 'gTotalCameraPixelOffsetY', 'gSprites'})
    ids.update({key: row['packed_id'] for key, row in runtime['maps'].items()})
    by = {row['header']: key for key, row in runtime['maps'].items()}
    captures = out/'platinum'
    reference = captures/'live'
    candidate = captures/'horizon'
    candidate.mkdir(parents=True, exist_ok=True)
    require((captures/'rom.sha256').read_text().split()[0] == PLATINUM_SHA256, 'Platinum ROM pin changed')
    panels = []
    views = []
    with tempfile.TemporaryDirectory(prefix='sinnoh-visual-pairs-') as tmp:
        private = Path(tmp)/ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            shot = frame_buffer(gba)
            gba.reset(gba.core)
            game = SinnohRuntimeGame(gba, ids)
            game.johto_starter()
            game.campaign_flag(SINNOH, 225, True)
            for slug, header, title, camera, point in PLATINUM_SCENES:
                original = reference/(slug+'.png')
                if not original.is_file():
                    continue
                with Image.open(original) as image:
                    require(image.size == (256, 192), f'{original} is not a native DS top screen')
                key = by[header]
                game.repel_warp(key, *point)
                game.gba.step(240)
                scene = shot()
                require(scene.getbbox() and game.map_is(key), f'{title} did not render on the candidate')
                paired = candidate/(slug+'.png')
                scene.save(paired)
                panels.append((title, original, paired))
                preset = 'CAMERA_TYPE_INTERIOR_ORTHOGRAPHIC' if header in INTERIOR_CAMERAS else 'CAMERA_TYPE_DEFAULT'
                views.append(dict(scene=title, ds_header=header, ds_camera_anchor=camera,
                                  ds_donor_camera_preset=preset,
                                  ds_crop=[0, 19, 256, 192], ds_png=str(original.relative_to(out)),
                                  ds_png_sha256=digest(original), ds_rgb_sha256=frame_hash(original),
                                  gba_header=key, gba_field=game.physical_state(),
                                  gba_png=str(paired.relative_to(out)), gba_sha256=frame_hash(paired)))
            if world:
                capture_world_views(game, shot, by, out, rom_sha)
        finally:
            gba.close()
    require(panels, 'No live Platinum reference captures were supplied')
    width, height = (256+240)*3, 192*3
    sheet = Image.new('RGB', (width, (height+28)*len(panels)), '#18212b')
    draw = ImageDraw.Draw(sheet)
    for i, (name, original, paired) in enumerate(panels):
        y = (height+28)*i
        draw.text((9, y+7), 'Platinum | '+name, fill='white', font=CAPTION_FONT)
        draw.text((256*3+9, y+7), 'Horizon | '+name, fill='white', font=CAPTION_FONT)
        for x, scale, path in ((0, (768, 576), original), (768, (720, 480), paired)):
            with Image.open(path) as frame:
                sheet.paste(frame.resize(scale, Image.Resampling.NEAREST), (x, y+28))
    sheet.save(out/'platinum-comparisons-3x.png')
    (captures/'frame-index.json').write_text(json.dumps(
        dict(ds_rom_sha256=PLATINUM_SHA256, ds_title='POKEMON PL', ds_game_code='CPUE',
             ds_emulator='melonDS 1.1 under Xvfb', ds_play='New Game and physical controller inputs',
             ds_camera_receipt='Visible landmark and exact top-screen crop',
             gba_rom_sha256=rom_sha, frames=views), indent=2)+'\n')


def capture_world_views(game, shot, by, out, rom_sha):
    destination = out/'world'
    destination.mkdir(exist_ok=True)
    game.grant_campaign_badges(SINNOH, 8)
    frames = []
    for header, point in WORLD_VIEWS.items():
        key = by[header]
        game.repel_warp(key, *point)
        if header == 'POKEMON_LEAGUE':
            game.surf_checkpoint()
        game.gba.step(240)
        require(game.map_is(key) and game.tile() == point, f'{header} showcase camera missed its anchor')
        path = destination/(header.lower()+'.png')
        shot().save(path)
        frames.append(dict(map=key, field=game.physical_state(), png=str(path.relative_to(out)),
                           rgb_sha256=frame_hash(path)))
    (destination/'frame-index.json').write_text(json.dumps(dict(gba_rom_sha256=rom_sha, frames=frames), indent=2)+'\n')


def assemble_showcase(out):
    world = []
    for caption, stem in WORLD:
        if stem.upper() in WORLD_VIEWS:
            path = out/'world'/(stem+'.png')
        else:
            prefix = '' if stem.startswith('sunyshore-') else 'mainland-'
            path = out/'mainland'/(prefix+stem+'.png')
        world.append((caption, path))
    story_dir = out/'story'/'johto-home'
    campaign = [(name+' Gym', out/'gyms'/(name.lower()+'-gym-3x.png')) for name in GYMS]
    campaign += [(caption, story_dir/(stem+'-3x.png')) for caption, stem in STORY]
    campaign += [(f'Lake Valor | {state}', out/'mainland'/f'lake-valor-{state}-cold-1.png')
                 for state in ('full', 'drained')]
    contact_sheet(world, out/'sinnoh-world-showcase-3x.png', 3, (720, 480))
    contact_sheet(campaign, out/'sinnoh-campaign-showcase-3x.png', 4, (720, 480))
    shutil.copyfile(out/'seams'/'seam-review.png', out/'seam-review.png')
    batch = out/'blind-batch'
    batch.mkdir(exist_ok=True)
    selection = [world[i] for i in (0, 4, 6, 10, 12, 13, 14, 15, 16, 17, 19, 20)]
    selection += [campaign[i] for i in (0, 1, 3, 6, 13, 14)]
    require(len(selection) == 18, 'The independent batch needs 18 frames')
    random.Random(44).shuffle(selection)
    key = {}
    for i, (caption, path) in enumerate(selection, 1):
        filename = f'{i:02}.png'
        with Image.open(path) as frame:
            frame.resize((240, 160), Image.Resampling.NEAREST).save(batch/filename)
        key[filename] = dict(scene=caption, source=str(path.relative_to(out)),
                             rgb_sha256=frame_hash(batch/filename))
    (out/'blind-key.json').write_text(json.dumps(key, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--captures', required=True, type=Path)
    parser.add_argument('--comparisons-only', action='store_true')
    args = parser.parse_args()
    rom, sha = release_rom(args.bundle)
    runtime = json.loads((args.bundle/'receipt.json').read_text())['conversion']['m4_sinnoh_runtime']
    capture_comparisons(rom, sha, runtime, args.captures, world=not args.comparisons_only)
    if not args.comparisons_only:
        assemble_showcase(args.captures)
