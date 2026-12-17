"""Native Sinnoh FLASH1M receipts and independent two-Continue checkpoints."""

from hashlib import sha256
import os
from pathlib import Path
import shutil
import struct
import tempfile

from gba_m3_verify import A, DOWN, KANTO, SINNOH, START, UP, region_offset
from gba_m4_hoenn_verify import MGBA, ROM_NAME, require
from gba_m4_kanto_verify import DIRECTIONS, ON_FOOT, battery_receipt, frame_buffer, fresh_process
from gba_save_restart_test import FLASH_BYTES, SECTOR_BYTES, SECTORS_PER_SLOT, flash_hzsv


def native_save(game):
    game.wait(game.field_control, 'field before native Save', 1200, A)
    game.wait(lambda: game.task('Task_ShowStartMenu') is not None, 'native Save Start menu', 1200, START)
    game.gba.step(20)
    actions = game.gba.read(game.symbols['sCurrentStartMenuActions'], game.read('sNumStartMenuActions', 8))
    target, cursor = actions.index(5), game.read('sStartMenuCursorPos', 8)
    for _ in range(abs(target-cursor)):
        game.gba.press(DOWN if target > cursor else UP)
    snapshot = game.save_game(0, keys=0)
    game.wait(game.field_control, 'dismiss completed native Save', 1200, A)
    game.gba.step(60)
    return snapshot


def archive_flash(private, snapshot, out, label, sizes):
    receipt = battery_receipt(private, snapshot, out, label)
    flash = (out / receipt['battery_file']).read_bytes()
    return receipt | decode_flash(flash, snapshot['save_counter'], sizes)


def decode_flash(flash, generation, sizes):
    record = flash_hzsv(flash, generation)
    first = (generation % 2) * SECTORS_PER_SLOT
    sectors = []
    for sector in range(first, first + SECTORS_PER_SLOT):
        offset = sector * SECTOR_BYTES
        index, checksum = struct.unpack_from('<HH', flash, offset + SECTOR_BYTES - 12)
        length = sizes[index] // 4 * 4
        words = struct.iter_unpack('<I', flash[offset:offset + length])
        total = sum(word for word, in words) & 0xFFFFFFFF
        require(((total >> 16) + total) & 0xFFFF == checksum, f'FLASH checksum mismatch for sector {sector}')
        sectors.append(dict(physical_sector=sector, section=index, checksum=f'{checksum:04x}'))
    return dict(hzsv_crc=f'{int.from_bytes(record[8:12], "little"):08x}',
                flash_bytes=len(flash), active_sectors=sectors)


def sector_sizes(game):
    table = game.gba.read(game.symbols['sSaveSlotLayout'], SECTORS_PER_SLOT * 4)
    return tuple(size for _, size in struct.iter_unpack('<HH', table))


def initial_state(game):
    from gba_m4_sinnoh_verify import storage_hash

    return dict(field=game.physical_state(), grid=game.viewport_words(),
                storage_sha256=storage_hash(game),
                puzzle_word=game.save_variable(0x40DB), league_word=game.save_variable(0x40DC))


def continuation_step(game, key, *, first_direction=None):
    """Choose two known dry moves for a live checkpoint with stable scenery."""
    from gba_m4_sinnoh_verify import STEP

    start = game.tile()
    elevation = game.field_state()['elevation']
    width, height = (game.gba.read32(game.gba.core, game.read('gMapHeader') + offset) for offset in (0, 4))
    occupied = {game.object_tile(i) for i in range(1, 16)}
    occupied.update((w['x'], w['y']) for w, _ in game.compiled_warps(key))
    def candidates(point):
        for (dx, dy), direction in STEP.items():
            x, y = end = point[0]+dx, point[1]+dy
            if (0 <= x < width and 0 <= y < height and end not in occupied
                    and game.map_entry(end) & 0xFC00 == elevation << 12
                    and game.live_behavior(end) in (0, 2, 6, 0x25, 0x80)):
                yield dict(direction=direction, key=key, point=end, elevation=elevation)

    for step in candidates(start):
        if first_direction is not None and step['direction'] != first_direction:
            continue
        next_step = next(candidates(step['point']), None)
        if next_step:
            return step, next_step

    raise ValueError(f'{key} {start}: no two dry Continue steps')


def resume(private, ids, out, label, expected, snapshot, probe, *, resave, seam=None, next_direction=None, objects=()):
    """One real process through Continue, one measured press, optional native Save."""
    from gba_m4_sinnoh_verify import SinnohRuntimeGame

    gba = MGBA(private)
    try:
        shot = frame_buffer(gba)
        gba.reset(gba.core)
        game = SinnohRuntimeGame(gba, ids)
        _, pixels = game.continue_field(shot, out, label)
        actual = initial_state(game)
        field = actual['field']
        require(field['settled'], f'{label} Continue field is still moving')
        game.assert_camera(field, label)
        for local_id, point in objects:
            require(game.object_tile(local_id) == point, f'{label} failed to restore object {local_id}')
        for field_name in ('map_id', 'position', 'object_position', 'facing', 'mode', 'elevation'):
            require(field[field_name] == expected['field'][field_name],
                    f'{label} cold Continue changed {field_name}: {field} vs {expected["field"]}')
        require(actual['grid'] == expected['grid'], f'{label} first field restored a different metatile grid')
        for name in ('storage_sha256', 'puzzle_word', 'league_word'):
            require(actual[name] == expected[name],
                    f'{label} cold Continue changed {name}: got {actual[name]}, expected {expected[name]}')
        live = game.snapshot()
        for name in ('player_name', 'party', 'badges', 'starter_flags', 'save_counter'):
            require(live[name] == snapshot[name], f'{label} cold Continue changed {name}')
        source_record, loaded_record = bytearray.fromhex(snapshot['hzsv']), bytearray.fromhex(live['hzsv'])
        migrations = []
        for region, bit in ((KANTO, 219), (KANTO, 220), (SINNOH, 216)):
            offset = region_offset(region) + 4 + bit//8
            mask = 1 << (bit%8)
            if not source_record[offset] & mask and loaded_record[offset] & mask:
                migrations.append((region, bit))
                source_record[offset] |= mask
        source_record[8:12] = loaded_record[8:12]
        require(source_record == loaded_record, f'{label} changed the saved HZSV career')
        input_flash = private.with_suffix('.sav').read_bytes()[:FLASH_BYTES]
        flash = decode_flash(input_flash, live['save_counter'], sector_sizes(game))
        require(field['facing'] == DIRECTIONS[probe['direction']], f'{label} facing cannot take the first press')
        movements = []
        game.probe_step(movements, label + '-first-input', **probe, stage=False)
        if seam:
            shot().save(out / (label + '-crossed.png'))
            seam_return(game, movements, label, seam)
        if resave:
            game.face_for_step(next_direction)
            state = initial_state(game)
            saved = native_save(game)
            sizes = sector_sizes(game)
    finally:
        gba.close()
    result = dict(case=label, result='pass', pid=os.getpid(), mgba=gba.version,
                  boot_save_counter=live['save_counter'], input_battery_sha256=sha256(input_flash).hexdigest(),
                  first_field_sha256=pixels, initial=actual, movements=movements,
                  qualification=loaded_record[13], migrations=migrations,
                  loaded_hzsv_crc=f'{int.from_bytes(loaded_record[8:12], "little"):08x}', **flash)
    if resave:
        result['resave'] = archive_flash(private, saved, out, label + '-resaved', sizes)
        return result, state, saved
    require(private.with_suffix('.sav').read_bytes()[:FLASH_BYTES] == input_flash,
            f'{label} read-only Continue changed FLASH1M')
    return result



def seam_return(game, checks, label, seam):
    direction, reverse = seam['key'], seam['reverse']
    source, target = seam['source'], seam['target']
    se, te = seam['source_word'] >> 12, seam['target_word'] >> 12
    mode = seam['mode']
    # Turn at an interior tile. The engine can process a connected edge
    # immediately even when a test is trying to stage a turn there.
    game.probe_step(checks, label+'-follow-through', direction, target, seam['target_inner'], te, mode=mode)
    game.probe_step(checks, label+'-reverse-to-edge', reverse, target, seam['end'], te, mode=mode)
    game.probe_step(checks, label+'-return', reverse, source, seam['start'], se, mode=mode, stage=False)
    require(game.map_entry(seam['padded_neighbor']) == seam['target_word'], label+' wrong reciprocal edge')
    game.probe_step(checks, label+'-return-to-interior', reverse, source, seam['source_inner'], se, mode=mode)
    game.probe_step(checks, label+'-restore-edge-facing', direction, source, seam['start'], se, mode=mode)

def cold_pair(game, private, ids, out, label, key, *, steps=None, seam=None, objects=(), reload_puzzle_word=None):
    """Save a live candidate checkpoint, replay twice, and retain both generations."""
    steps = steps or continuation_step(game, key)
    original_facing = game.field_state()['facing']
    game.face_for_step(steps[0]['direction'])
    expected = initial_state(game)
    snapshot = native_save(game)
    source = archive_flash(private, snapshot, out, label + '-saved', sector_sizes(game))
    source['puzzle_word'] = expected['puzzle_word']
    source['league_word'] = expected['league_word']
    if reload_puzzle_word is not None:
        expected['puzzle_word'] = reload_puzzle_word
    if original_facing != expected['field']['facing']:
        original_direction = next(key for key, facing in DIRECTIONS.items() if facing == original_facing)
        game.face_for_step(original_direction)
    with tempfile.TemporaryDirectory(prefix='sinnoh-continue-') as tmp:
        rom = Path(tmp) / ROM_NAME
        shutil.copyfile(private, rom)
        shutil.copyfile(out / source['battery_file'], rom.with_suffix('.sav'))
        first, expected, saved = fresh_process(resume, rom, ids, out, label+'-cold-1',
                                               expected, snapshot, steps[0], resave=True, seam=seam,
                                               next_direction=steps[1]['direction'], objects=objects)
        second = fresh_process(resume, rom, ids, out, label+'-cold-2',
                               expected, saved, steps[1], resave=False, seam=seam, objects=objects)
    require(len({os.getpid(), first['pid'], second['pid']}) == 3, label+' requires independent processes')
    return dict(case=label, result='pass', source=source, first=first, second=second)


def legacy_m44a(candidate, ids, bundle, archived_eterna, out):
    """Create Center saves in the historical ROM and upgrade them with the Gym fixture."""
    from gba_m3_verify import elf_symbols
    from gba_m4_hoenn_verify import release_rom
    from gba_m4_kanto_verify import symbols

    source, source_hash = release_rom(bundle)
    require(source_hash == '8c0d52e2cc4c3add7298d302dcb3a669f27cb67b87635c7b307ee32100e93d56',
            'M4.4a source does not match the retained Round 2 release')
    extra = {'gFieldCamera', 'sFieldCameraOffset', 'gTotalCameraPixelOffsetX',
             'gTotalCameraPixelOffsetY', 'sSaveSlotLayout', 'gPokemonStoragePtr', 'gSprites',
             'sStartMenuCursorPos'}
    old_ids = symbols(source) | elf_symbols(source.with_suffix('.elf').read_bytes(), extra)
    checks = []
    for label, key, saved_point, arrival in (
        ('eterna-gym', 'MAP_SINNOH_ETERNA_CITY_GYM', (9, 10), (12, 21)),
        ('sandgem-center-1f', 'MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F', (7, 4), (7, 4)),
        ('sandgem-center-2f', 'MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F', (7, 7), (7, 7)),
    ):
        old_ids[key] = ids[key]
        with tempfile.TemporaryDirectory(prefix='sinnoh-m44a-battery-') as tmp:
            private = Path(tmp) / ROM_NAME
            shutil.copyfile(source, private)
            original = archived_eterna if label == 'eterna-gym' else None
            before = fresh_process(m44a_origin, private, old_ids, out, label, key, saved_point, original)
            shutil.copyfile(candidate, private)
            first, state, saved, second_step = fresh_process(
                m44a_upgrade, private, ids, out, label, key, saved_point, arrival, before)
            second = fresh_process(resume, private, ids, out, 'm44a-'+label+'-cold-2',
                                   state, saved, second_step, resave=False)
            require(len({before['pid'], first['pid'], second['pid']}) == 3, label+' did not boot independently')
            checks.append(dict(case='m44a-'+label, source_rom_sha256=source_hash, source=before,
                               first=first, second=second, result='pass'))
    return checks


def m44a_origin(private, ids, out, label, key, point, archive):
    from gba_m3_verify import RIGHT
    from gba_m4_sinnoh_verify import SinnohRuntimeGame

    battery = private.with_suffix('.sav')
    if archive:
        shutil.copyfile(archive, battery)
    gba = MGBA(private)
    try:
        shot = frame_buffer(gba)
        gba.reset(gba.core)
        game = SinnohRuntimeGame(gba, ids)
        if archive:
            game.continue_field(shot, out, 'm44a-'+label+'-legacy')
        else:
            game.johto_starter()
            game.repel_warp(key, *point)
            game.gba.step(40)
            game.face_for_step(RIGHT)
            shot().save(out / ('m44a-'+label+'-legacy.png'))
            native_save(game)
        require(game.map_is(key) and game.tile() == point, f'M4.4a {label} wrong native Save position')
        require(not game.map_entry(point) & 0xC00, f'M4.4a {label} was not saved on ordinary floor')
        state, snapshot, sizes = initial_state(game), game.snapshot(), sector_sizes(game)
    finally:
        gba.close()
    if archive:
        data = battery.read_bytes()[:FLASH_BYTES]
        saved_record = flash_hzsv(data, snapshot['save_counter'])
        snapshot['hzsv'] = saved_record.hex()
    return dict(pid=os.getpid(), initial=state, snapshot=snapshot,
                **archive_flash(private, snapshot, out, 'm44a-'+label+'-legacy', sizes))


def m44a_upgrade(private, ids, out, label, key, old_point, point, before):
    from gba_m3_verify import RIGHT
    from gba_m4_sinnoh_verify import SinnohRuntimeGame

    gba = MGBA(private)
    try:
        shot = frame_buffer(gba)
        gba.reset(gba.core)
        game = SinnohRuntimeGame(gba, ids)
        _, frame = game.continue_field(shot, out, 'm44a-'+label+'-cold-1')
        actual = initial_state(game)
        require(game.map_is(key) and game.tile() == point, f'M4.4a {label} failed legacy recovery')
        require(actual['field']['object_position'] == point and actual['field']['mode'] == ON_FOOT
                and actual['field']['elevation'] == 3, f'M4.4a {label} player and camera disagree')
        if old_point != point:
            require(actual['field']['follower_position'] == point, f'M4.4a {label} follower was stranded')
        for field in ('player_name', 'party', 'badges', 'starter_flags'):
            require(game.snapshot()[field] == before['snapshot'][field], f'M4.4a {label} changed {field}')
        require(actual['storage_sha256'] == before['initial']['storage_sha256'], f'M4.4a {label} changed PC storage')
        movements = []
        direction, end = (UP, (point[0], point[1]-1)) if old_point != point else (RIGHT, (point[0]+1, point[1]))
        game.probe_step(movements, label+'-first-continue-input', direction, key, end, 3, stage=False)
        second_step = continuation_step(game, key)[0]
        game.face_for_step(second_step['direction'])
        state, snapshot, sizes = initial_state(game), native_save(game), sector_sizes(game)
    finally:
        gba.close()
    return dict(case='m44a-'+label+'-cold-1', pid=os.getpid(), result='pass', initial=actual,
                first_field_sha256=frame, movements=movements,
                resave=archive_flash(private, snapshot, out, 'm44a-'+label+'-resaved', sizes)), state, snapshot, second_step
