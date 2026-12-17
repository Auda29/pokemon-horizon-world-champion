"""Frame-by-frame visual receipts for Sinnoh's native overworld callbacks."""

from hashlib import sha256
from math import gcd, lcm
import struct

from ds_to_gba.native_assembly import GENERAL_ANIMATION_RANGES
from gba_m3_verify import A, UP
from gba_m4_hoenn_verify import require
from gba_m4_kanto_verify import BG_PALETTE, VRAM, capture
from gba_m4_sinnoh_fidelity import authorize
from gba_m4_sinnoh_gyms_verify import walk

BG_TILE_BYTES = 1024 * 32
BG_SCREEN_BLOCKS = 0xC000
BG_SCREEN_BYTES = 0x4000
FIELD_BG_SCREEN = 0xE000  # The three terrain layers use screen blocks 28–30.
FIELD_BG_BYTES = 0x1800
SNOWFLAKE_COUNT = 16


def fingerprint(data):
    return sha256(data).hexdigest()


def general_cycle(game, shot, out, label, key, point, animated_roi, control_roi):
    game.repel_warp(key, *point)
    game.gba.step(280)
    callback = game.read('sPrimaryTilesetAnimCallback') & ~1
    cycle = game.read('sPrimaryTilesetAnimCounterMax', 16)
    require(callback == game.symbols['TilesetAnim_General'] and cycle == 256,
            f'{key} missing native General animation callback')
    counter = lambda: game.read('sPrimaryTilesetAnimCounter', 16)
    game.wait(lambda: counter() == 0, label+' first callback tick', cycle)
    background = lambda: game.gba.read(VRAM + BG_SCREEN_BLOCKS, BG_SCREEN_BYTES)
    palette = lambda: game.gba.read(BG_PALETTE, 512)
    char = lambda: game.gba.read(VRAM, BG_TILE_BYTES)
    ranges = {r.name: (r.first_tile * 32, r.tile_count * 32) for r in GENERAL_ANIMATION_RANGES}
    allowed = {i for r in GENERAL_ANIMATION_RANGES
               for i in range(r.first_tile, r.first_tile+r.tile_count)}
    values = {name: set() for name in ranges}
    differences = {}
    previous = char()
    initial = (previous, palette(), background())
    hashes = []
    control = fingerprint(shot().crop(control_roi).tobytes())
    phases = ('flowers', 'water', 'sand-water edge', 'waterfall', 'land-water edge')
    for frame in range(cycle+1):
        require(counter() == frame % cycle, label+' callback skipped a tick')
        dma = game.gba.read(game.symbols['sTilesetDMA3TransferBuffer'], 20*12)
        scheduled = [(source, address, length) for source, address, length
                     in struct.iter_unpack('<IIH2x', dma) if address]
        phase = frame % 16
        expected = [ranges[phases[phase]]] if phase < len(phases) else []
        require([(address - VRAM, length) for _, address, length in scheduled] == expected,
                f'{label} unexpected scheduled DMA at callback tick {frame}: {scheduled}')
        tiles, colors, screen = char(), palette(), background()
        require(colors == initial[1] and screen == initial[2],
                f'{label} unexpected BG palette or tilemap write at {frame}')
        for name, (offset, size) in ranges.items():
            values[name].add(fingerprint(tiles[offset:offset+size]))
        changed = []
        if tiles != previous:
            changed = [i for i in range(1024)
                       if tiles[i*32:(i+1)*32] != previous[i*32:(i+1)*32]]
            require(set(changed) <= allowed, f'{label} tile write outside General slots at {frame}: {changed}')
            differences[frame] = changed
        image = shot()
        require(fingerprint(image.crop(control_roi).tobytes()) == control,
                f'{label} static screen control changed at frame {frame}')
        if frame in (0, 16, 32, 48, cycle):
            capture(shot, out, f'{label}-frame-{frame:03}')
        hashes.append(dict(counter=counter(), frame_sha256=fingerprint(image.tobytes()),
                           animated_roi_sha256=fingerprint(image.crop(animated_roi).tobytes()),
                           animated_tiles={name: fingerprint(tiles[offset:offset+size])
                                           for name, (offset, size) in ranges.items()},
                           static_tile_sha256=fingerprint(tiles[32:64]),
                           changed_tiles=changed,
                           scheduled_dma=[dict(source=hex(address), destination=hex(destination), bytes=length)
                                          for address, destination, length in scheduled]))
        previous = tiles
        if frame < cycle:
            game.gba.step()
    actual = {name: len(states) for name, states in values.items()}
    require(tuple(actual.values()) == (8, 7, 4, 4, 3), f'{label} missing native DMA frames: {actual}')
    roi_frames = len({tick['animated_roi_sha256'] for tick in hashes})
    require(roi_frames > 1, label+' animated surface did not change on screen')
    require((tiles, colors, screen) == initial, label+' BG cycle failed to wrap')
    return dict(case=label, map=key, position=point, result='pass', callback='TilesetAnim_General',
                ticks=hashes, states=actual, tile_vram=hex(VRAM), bg_tilemaps=hex(VRAM+BG_SCREEN_BLOCKS),
                tilemap_sha256=fingerprint(screen), bg_palette=hex(BG_PALETTE),
                bg_palette_sha256=fingerprint(colors), changed_frame_count=len(differences),
                static_control_roi=control_roi, static_control_sha256=control,
                animated_roi=animated_roi, animated_roi_states=roi_frames)


def snow_cycle(game, shot, out, label, key, point):
    game.repel_warp(key, *point)
    game.gba.step(280)
    require(game.read('gWeather', 8, 528) == 4, label+' has no native snow weather')
    # Weather.sprites.s1 starts with MAX_RAIN_SPRITES=24 pointers, then snow.
    pointers = struct.unpack('<16I', game.gba.read(game.symbols['gWeather']+24*4, SNOWFLAKE_COUNT*4))
    callback = game.symbols['UpdateSnowflakeSprite']
    require(len(set(pointers)) == SNOWFLAKE_COUNT and all(0x02000000 <= p < 0x03008000 for p in pointers),
            label+' invalid snowflake sprite array')
    require(all(game.gba.read32(game.gba.core, p+0x1C) & ~1 == callback for p in pointers),
            label+' weather did not install each native snowflake callback')

    def sprite_data():
        return [tuple(game.gba.read16(game.gba.core, p+offset) for offset in range(0x2E, 0x36, 2))
                for p in pointers]

    first = sprite_data()
    periods = [lcm(65536 // gcd(65536, fall), 256 // gcd(256, sway))
               for _, fall, sway, _ in first]
    cycle = lcm(*periods)
    capture_ticks = {0, 1, 16, 64, 128, 256, 512, 1024, cycle//2, cycle}
    trace = sha256()
    samples = []
    palette_changes = []
    previous_palette = None
    for at in range(cycle+1):
        data = sprite_data()
        for (vertical, fall, sway, phase), actual in zip(first, data, strict=True):
            expected = ((vertical + at*fall) & 0xFFFF, fall, sway, (phase + at*sway) & 0xFF)
            require(actual == expected, f'{label} snowflake callback at {at}: {actual} vs {expected}')
            trace.update(struct.pack('<4H', *actual))
        # A complete snow period spans many native clock updates. Track the
        # separate day/night palette transfers while the snow sprites wrap.
        palette = tuple(game.gba.read32(game.gba.core, BG_PALETTE+offset) for offset in range(0, 1024, 4))
        if palette != previous_palette:
            data_bytes = struct.pack('<256I', *palette)
            native = game.gba.read(game.symbols['gPlttBufferFaded'], 1024)
            require(data_bytes == native, f'{label} palette change outside the native fade buffer at frame {at}')
            words = [(hex(BG_PALETTE+4*i), value) for i, value in enumerate(palette)
                     if previous_palette is None or value != previous_palette[i]]
            palette_changes.append(dict(frame=at, words=words, faded_palette_sha256=fingerprint(native),
                                        time_blend=game.gba.read(game.symbols['gTimeBlend'], 12).hex()))
            previous_palette = palette
        if at in capture_ticks:
            capture(shot, out, f'{label}-frame-{at:05}')
            samples.append(dict(frame=at, sprites=data, frame_sha256=fingerprint(shot().tobytes()),
                                oam_sha256=fingerprint(game.gba.read(0x07000000, 1024)),
                                obj_palette_sha256=fingerprint(game.gba.read(BG_PALETTE+512, 512)),
                                bg_palette_sha256=fingerprint(game.gba.read(BG_PALETTE, 512)),
                                bg_tilemap_sha256=fingerprint(game.gba.read(VRAM+BG_SCREEN_BLOCKS, BG_SCREEN_BYTES)),
                                static_bg_tile_sha256=fingerprint(game.gba.read(VRAM+32, 32))))
        if at < cycle:
            game.gba.step()
    require(samples[0]['sprites'] == samples[-1]['sprites'], label+' snow callback did not wrap')
    for field in ('static_bg_tile_sha256', 'bg_tilemap_sha256'):
        require(len({sample[field] for sample in samples}) == 1, f'{label} overwrote {field}')
    require(len({sample['oam_sha256'] for sample in samples}) > 1, label+' snow did not animate OAM')
    return dict(case=label, map=key, position=point, result='pass', callback='UpdateSnowflakeSprite',
                cycle_frames=cycle, individual_periods=periods, callback_trace_sha256=trace.hexdigest(),
                palette_changes=palette_changes, samples=samples)


def gears(game, shot, out, key):
    # The puzzle switch redraws BG tilemaps. Each of four deliberate native
    # interactions advances one state and the fourth restores the start.
    game.repel_warp(key, 12, 21)
    walk(game, (12, 18))
    game.face_for_step(UP)
    game.gba.step(80)
    initial = game.save_variable(0x40DB) & 3
    states = []
    static_tile = game.gba.read(VRAM+32, 32)
    palette = game.gba.read(BG_PALETTE, 512)
    for index in range(5):
        presses = 0
        if index:
            game.face_for_step(UP)
            expected = (initial+index) & 3
            previous = states[-1]['phase']
            for presses in range(1, 4):
                game.gba.press(A)
                game.gba.step(60)
                game.wait(game.field_control, f'{key} gear switch release', 180)
                phase = game.save_variable(0x40DB) & 3
                if phase != previous:
                    break
            require(phase == expected, f'{key} gear switch advanced from {previous} to {phase}, expected {expected}')
            require(game.tile() == (12, 18) and game.physical_state()['object_position'] == (12, 18),
                    'Gear switch displaced the player')
        require(game.gba.read(VRAM+32, 32) == static_tile and game.gba.read(BG_PALETTE, 512) == palette,
                'Gear switch changed the static tile or BG palette')
        capture(shot, out, f'volkner-{key[-1]}-gear-cycle-{index}')
        states.append(dict(index=index, phase=game.save_variable(0x40DB) & 3, physical_a_presses=presses,
                           grid=game.viewport_words(), bg_palette_sha256=fingerprint(palette),
                           bg_tilemap_sha256=fingerprint(game.gba.read(VRAM+FIELD_BG_SCREEN, FIELD_BG_BYTES)),
                           ui_tilemap_sha256=fingerprint(game.gba.read(VRAM+0xF800, 0x800)),
                           frame_sha256=fingerprint(shot().tobytes()), field=game.physical_state()))
    require(states[0]['grid'] == states[-1]['grid'] and
            states[0]['bg_tilemap_sha256'] == states[-1]['bg_tilemap_sha256'], f'{key} gear phase did not wrap')
    require(len({state['bg_tilemap_sha256'] for state in states}) == 4, f'{key} lacks four distinct gear layouts')
    return dict(case=f'volkner-{key[-1]}-gear-switch-cycle', map=key, result='pass', states=states)


def verify_animation(game, by, shot, out):
    checks = [
        general_cycle(game, shot, out, 'canalave-water-shore', by['CANALAVE_HARBOR'], (24, 17), (8, 8, 24, 24), (16, 62, 32, 72)),
        general_cycle(game, shot, out, 'floaroma-flowers', by['FLOAROMA_TOWN'], (17, 15), (0, 8, 16, 24), (84, 0, 96, 12)),
        general_cycle(game, shot, out, 'league-waterfall', by['POKEMON_LEAGUE'], (15, 27), (112, 48, 128, 64), (4, 8, 16, 20)),
        snow_cycle(game, shot, out, 'route-217-snow', by['ROUTE_217'], (14, 13)),
        snow_cycle(game, shot, out, 'snowpoint-snow', by['SNOWPOINT_CITY'], (13, 7)),
    ]
    authorize(game, 0, 0xFF)
    for room in range(1, 4):
        checks.append(gears(game, shot, out, by[f'SUNYSHORE_CITY_GYM_ROOM_{room}']))
    return checks
