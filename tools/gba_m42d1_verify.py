#!/usr/bin/env python3
"""Native slice frames, DS comparisons and live General-animation cycle proof."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw
from gba_m4_johto_preview import capture_game
from gba_m4_johto_verify import JohtoTravelGame, johto_symbols
from gba_m4_hoenn_verify import release_rom, require
from gba_m3_verify import UP, DOWN
from ds_to_gba.johto import map_id

SCENES = (
    ('GoldenrodCity_center', 'GoldenrodCity', 68, 47, False),
    ('GoldenrodCity_store', 'GoldenrodCity', 77, 46, True),
    ('GoldenrodCity_radio', 'GoldenrodCity', 54, 26, True),
    ('GoldenrodCity_station', 'GoldenrodCity', 60, 28, True),
    ('GoldenrodCity_flower', 'GoldenrodCity', 83, 13, False),
    ('GoldenrodCity_game', 'GoldenrodCity', 63, 40, True),
    ('OlivineCity_lighthouse', 'OlivineCity', 45, 35, True),
    ('OlivineCity_quay', 'OlivineCity', 23, 52, False),
    ('OlivineHarbor_aqua', 'OlivineHarbor', 33, 22, True),
)


def player_visibility(game, hidden):
    objects = game.gba.read(game.symbols['gObjectEvents'], 16 * 36)
    for i in range(16):
        if objects[i * 36] & 1 and objects[i * 36 + 8] >= 253:
            value = objects[i * 36 + 1]
            game.write(
                game.symbols['gObjectEvents'] + i * 36 + 1,
                bytes([value | 0x20 if hidden else value & ~0x20]),
            )
            sprites = [objects[i * 36 + 35]]
            if objects[i * 36 + 2] & 1 and game.read('gPlayerAvatar', 8) & 8:
                sprites.append(objects[i * 36 + 26])
            for sprite in sprites:
                if sprite < 64:
                    address = game.symbols['gSprites'] + sprite * 68 + 0x3E
                    value = game.gba.read(address, 1)[0]
                    game.write(address, bytes([value | 4 if hidden else value & ~4]))
    game.gba.step(4)


def verify(rom, out, ds):
    out.mkdir(parents=True, exist_ok=True)
    native = out / '1x'
    native.mkdir(exist_ok=True)
    index = {}
    with capture_game(rom, out, JohtoTravelGame, ('gSprites',)) as (game, snapshot):
        game.symbols.update(johto_symbols(rom))
        game.johto_starter()
        for key, name, x, y, hidden in SCENES:
            game.warp(map_id(name), x, y)
            game.gba.step(256)
            player_visibility(game, hidden)
            snapshot(key)
            frame = Image.open(out / (key + '.png')).resize((240, 160), Image.Resampling.NEAREST)
            frame.save(native / (key + '.png'))
            index[key] = {'map': name, 'checkpoint': [x, y], 'player_hidden': hidden}
        animation = {}
        for key, name, x, y, water, static in (
            ('harbor', 'OlivineHarbor', 33, 22, (200, 8, 232, 24), (8, 96, 40, 120)),
            ('goldenrod', 'GoldenrodCity', 49, 28, (8, 24, 40, 56), (136, 120, 168, 152)),
        ):
            game.warp(map_id(name), x, y)
            game.gba.step(256)
            player_visibility(game, True)
            frames = []
            for tick in range(0, 257, 16):
                if tick:
                    game.gba.step(16)
                filename = f'animation_{key}_{tick:03}'
                snapshot(filename)
                frames.append(
                    Image.open(out / (filename + '.png')).resize(
                        (240, 160), Image.Resampling.NEAREST
                    )
                )
            hashes = lambda box: [
                hashlib.sha256(im.crop(box).tobytes()).hexdigest() for im in frames
            ]
            wet, dry = hashes(water), hashes(static)
            require(
                len(frames[0].crop(static).getcolors(10000)) >= 2,
                f'{name}: static control needs visible texture',
            )
            annotated = frames[0].resize((720, 480), Image.Resampling.NEAREST)
            draw = ImageDraw.Draw(annotated)
            for region, color in ((water, 'cyan'), (static, 'yellow')):
                draw.rectangle(tuple(v * 3 for v in region), outline=color, width=2)
            annotated.save(out / f'animation_regions_{key}.png')
            require(len(set(wet)) > 1, f'{name}: water pixels never changed')
            require(len(set(dry)) == 1, f'{name}: adjacent static pixels changed')
            require(wet[0] == wet[-1], f'{name}: full 256-frame cycle did not close')
            animation[key] = {
                'frames': list(range(0, 257, 16)),
                'water_roi': water,
                'static_roi': static,
                'water_sha256': wet,
                'static_sha256': dry,
                'distinct_water_frames': len(set(wet)),
            }
        (out / 'animation-proof.json').write_text(json.dumps(animation, indent=2) + '\n')
        # Confirm that the flower top animates independently of its static sidewalk.
        game.warp(map_id('GoldenrodCity'), 83, 13)
        game.gba.step(256)
        player_visibility(game, True)
        flowers, controls = [], []
        for tick in range(0, 257, 16):
            if tick:
                game.gba.step(16)
            key = f'animation_flowers_{tick:03}'
            snapshot(key)
            frame = Image.open(out / (key + '.png')).resize(
                (240, 160), Image.Resampling.NEAREST
            )
            flowers.append(hashlib.sha256(frame.crop((144, 72, 160, 88)).tobytes()).hexdigest())
            controls.append(hashlib.sha256(frame.crop((160, 72, 176, 88)).tobytes()).hexdigest())
        require(len(set(flowers)) > 1, 'Flower Shop: blossoms never changed')
        require(len(set(controls)) == 1, 'Flower Shop: static sidewalk changed')
        require(flowers[0] == flowers[-1], 'Flower Shop: full animation cycle did not close')
        (out / 'flower-proof.json').write_text(
            json.dumps(
                {
                    'frames': list(range(0, 257, 16)),
                    'flower_roi': [144, 72, 160, 88],
                    'static_roi': [160, 72, 176, 88],
                    'flower_sha256': flowers,
                    'static_sha256': controls,
                    'distinct_flower_frames': len(set(flowers)),
                },
                indent=2,
            ) + '\n'
        )
        # The podium comparison crops the tall tower; inspect its lantern too.
        game.warp(map_id('OlivineCity'), 45, 30)
        game.gba.step(256)
        player_visibility(game, True)
        snapshot('OlivineCity_lighthouse_lantern')
        Image.open(out / 'OlivineCity_lighthouse_lantern.png').resize(
            (240, 160), Image.Resampling.NEAREST
        ).save(native / 'OlivineCity_lighthouse_lantern.png')
        # Capture real movement through the two Goldenrod connections and the
        # Olivine north connection. Repel prevents an incidental wild battle.
        game.run_fixture(bytes.fromhex('162140fa00'))
        seam_proof = {}
        for key, name, x, y, direction, target in (
            ('goldenrod_north', 'GoldenrodCity', 75, 1, UP, 'Route35'),
            ('goldenrod_south', 'GoldenrodCity', 64, 62, DOWN, 'Route34'),
            ('olivine_north', 'OlivineCity', 25, 1, UP, 'Route39'),
        ):
            game.warp(map_id(name), x, y)
            game.gba.step(256)
            player_visibility(game, False)
            snapshot('seam_' + key + '_before')
            game.gba.step(48, keys=direction)
            game.gba.step(256)
            require(
                game.map_is(map_id(target)), f'{key}: connection movement did not reach {target}'
            )
            snapshot('seam_' + key + '_after')
            for suffix in ('before', 'after'):
                image = Image.open(out / f'seam_{key}_{suffix}.png')
                image.resize((240, 160), Image.Resampling.NEAREST).save(
                    native / f'seam_{key}_{suffix}.png'
                )
            seam_proof[key] = {
                'source': name,
                'start': [x, y],
                'destination': target,
                'arrival': game.tile(),
            }
        (out / 'seam-proof.json').write_text(json.dumps(seam_proof, indent=2) + '\n')
        # The pinned engine's native Rustboro field is the pixel-technique donor
        # reference (group 0, map 3), captured from the same release emulator.
        game.symbols['MAP_RUSTBORO_CITY'] = 3
        game.warp('MAP_RUSTBORO_CITY', 16, 39)
        game.gba.step(256)
        player_visibility(game, False)
        snapshot('donor_rustboro_center')
        Image.open(out / 'donor_rustboro_center.png').resize(
            (240, 160), Image.Resampling.NEAREST
        ).save(native / 'donor_rustboro_center.png')

    for key, *_ in SCENES:
        reference = Image.open(ds / (key + '.png')).convert('RGB')
        candidate = Image.open(native / (key + '.png')).convert('RGB')
        for scale in (1, 3):
            sheet = Image.new('RGB', (512 * scale, 224 * scale), (25, 29, 32))
            sheet.paste(
                reference.resize((256 * scale, 192 * scale), Image.Resampling.NEAREST),
                (0, 24 * scale),
            )
            sheet.paste(
                candidate.resize((240 * scale, 160 * scale), Image.Resampling.NEAREST),
                (272 * scale, 40 * scale),
            )
            draw = ImageDraw.Draw(sheet)
            draw.text((4 * scale, 4 * scale), 'HeartGold US | real DS', fill='white')
            draw.text((272 * scale, 4 * scale), 'M4.2d-1 | native GBA', fill='white')
            sheet.save(out / f'compare_d1_{key}_{scale}x.png')
    for number in range(3):
        for scale in (1, 3):
            sheet = Image.new('RGB', (512 * scale, 3 * 224 * scale), (25, 29, 32))
            for row, (key, *_) in enumerate(SCENES[number * 3 : number * 3 + 3]):
                sheet.paste(
                    Image.open(out / f'compare_d1_{key}_{scale}x.png'), (0, row * 224 * scale)
                )
            sheet.save(out / f'compare_d1_{number+1:02}_{scale}x.png')
    (out / 'build-proof.json').write_text(
        json.dumps(
            {'rom_sha256': hashlib.sha256(rom.read_bytes()).hexdigest(), 'bundle': str(rom.parent)},
            indent=2,
        )
        + '\n'
    )
    (out / 'index.json').write_text(json.dumps(index, indent=2) + '\n')
    print('PASS: nine 1x/3x scene pairs; live water and flower cycles with static controls; three map connections')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=Path('/tmp/m42d1-captures'))
    parser.add_argument('--ds', type=Path, default=Path('/tmp/ds-vs-gba-johto/ds'))
    args = parser.parse_args()
    rom, _ = release_rom(args.bundle)
    verify(rom, args.out, args.ds)
