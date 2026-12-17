#!/usr/bin/env python3
"""Verify the native Sinnoh mainland and FLASH1M compatibility in an M4 ROM."""

import argparse
from collections import deque
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from PIL import Image, ImageDraw

from ds_to_gba.sinnoh_geometry import (
    LEDGE_DIRECTION, SOUTH_ARROW, PortalFloor, arrival_tile, audit_rock_climbs, audit_warp_landings, neighbors,
    static_actors, warp_point,
)
from gba_build import digest
from gba_m3_verify import (
    A, ARRIVALS, B, DOWN, JOHTO, KANTO, LEFT, M3_MAP_IDS, M3_SYMBOLS, PROFESSORS,
    RIGHT, SINNOH, UP, HubGame, elf_symbols, region_offset,
)
from gba_m4_hoenn_verify import MGBA, ROM_NAME, SINNOH_SHORE_MIGRATED, release_rom, require
from gba_m4_kanto_verify import (
    DIRECTIONS, ON_FOOT, SURFING, KantoGame, battery_receipt, capture,
    frame_buffer, fresh_process, symbols,
)
from gba_save_restart_test import FLASH_BYTES, HZSV_OFFSET

LEGACY_ROMS = {
    'm3': 'd5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98',
    'm4.1': '92ba52f66db82f1b76107b1ed3e85f9b408b7cc3ce8daf808fb69b214684a9e5',
    'm4.2': '8a41f24498a431108769250ba4636610c43378d86f7a319ff86220a70abe6f1d',
    'm4.3c': 'c3c7e396139f32e86b47a1da1333555bd63df3d87265a8bd90631f0915412fa9',
}
ROUTE219 = 'MAP_SINNOH_ROUTE219'
FALLARBOR = 'MAP_FALLARBOR_TOWN_POKEMON_CENTER_1F'
TWINLEAF = ARRIVALS[SINNOH]
TWINLEAF_1F = 'MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F'
HISTORICAL_PIER = 0x04000002
RESERVED_HARBOR = 0x04015256
STORAGE_BYTES = 34144
STORY_BITS = {
    'HORIZON_SINNOH_VERITY_CRISIS': 217,
    'HORIZON_SINNOH_VALOR_CRISIS': 218,
    'HORIZON_SINNOH_ACUITY_CRISIS': 219,
    'HORIZON_SINNOH_DISTORTED_SUMMIT': 220,
}
STEP = {(1, 0): RIGHT, (-1, 0): LEFT, (0, 1): DOWN, (0, -1): UP}


def linked_viewports(rom):
    """Fingerprint the map words and metatile references loaded by legacy viewports."""
    data = rom.read_bytes()
    ids = elf_symbols(rom.with_suffix('.elf').read_bytes(), {'gMapGroups', 'sSinnohStoryWarps'})
    rom_base = 0x08000000

    def unpack(fmt, address):
        return struct.unpack_from(fmt, data, address - rom_base)

    group, = unpack('<I', ids['gMapGroups'] + 4 * 0x4D)
    fingerprints = {}
    for index, header in enumerate(unpack('<14I', group)):
        if index == 1:  # Route 219 is rebuilt from the new geometry.
            continue
        layout, = unpack('<I', header)
        width, height, border, blocks, primary, secondary = unpack('<6I', layout)
        map_words = unpack(f'<{width * height}H', blocks) + unpack('<4H', border)
        fingerprint = sha256(struct.pack(f'<{len(map_words)}H', *map_words))
        for metatile in sorted({word & 1023 for word in map_words}):
            bank = secondary if metatile >= 512 else primary
            art, attrs = unpack('<2I', bank + 12)
            slot = metatile % 512
            refs = unpack('<8H', art + 16 * slot)
            attributes, = unpack('<H', attrs + 2 * slot)
            fingerprint.update(struct.pack('<9H', *refs, attributes))
        fingerprints[f'0x4D{index:02X}'] = fingerprint.hexdigest()
    return fingerprints


def storage_hash(game):
    return sha256(game.gba.read(game.read('gPokemonStoragePtr'), STORAGE_BYTES)).hexdigest()


def seed_guest(game, home=JOHTO, stage='complete', discover=True):
    game.new_game(home)
    game.at(PROFESSORS[home])
    game.starter_menu(home, 1)
    game.train_starter()
    game.qualify(home)
    if home == JOHTO:
        game.qualify_johto_checkpoint()
    game.at(PROFESSORS[home])
    game.grant_pass(home)
    game.at(game.piers[home])
    game.sail(home, SINNOH, first=True)
    if stage == 'complete':
        game.visit_sinnoh(from_left=home == KANTO)
    elif stage != 'unplayed':
        game.watch_report(from_left=home == KANTO)
        game.at(('MAP_SINNOH_TWINLEAF_TOWN_RIVAL_HOUSE_1F', 5, 8, UP))
        game.talk('HorizonM3_Text_BarryVisit')
        if stage == 'delivered':
            game.at(('MAP_SINNOH_LAKE_VERITY', 45, 48, UP))
            game.starter_menu(SINNOH, 2)
        elif stage == 'chosen':
            # Exercise this interrupted transaction with an explicitly staged
            # choice in the source ROM. Normal dialogue commits delivery too.
            game.campaign_flag(SINNOH, 230, True)
            require(not game.flag(SINNOH, 227), 'Interrupted starter fixture already delivered')
    if discover:
        game.at(game.piers[SINNOH])
        game.gba.press(A)
        game.wait(lambda: game.task('Task_HandleMultichoiceInput') is not None, 'old sailor pier discovery', 1200, A)
        game.gba.step(12)
        game.gba.press(B)
        game.wait(game.field_control, 'close old sailor menu', 900, A)
    require(game.discovered(SINNOH) == discover, 'Unexpected historical pier discovery receipt')



class LegacyGuestGame(KantoGame):
    piers = HubGame.piers
    pier_ids = HubGame.pier_ids


class M42GuestGame(LegacyGuestGame):
    piers = KantoGame.piers[:1] + LegacyGuestGame.piers[1:]
    pier_ids = KantoGame.pier_ids[:1] + LegacyGuestGame.pier_ids[1:]


def archive(rom, profile, scenario, out, *, home=JOHTO, stage='complete', discover=True):
    from gba_m4_sinnoh_battery import archive_flash, sector_sizes

    case = scenario if home == JOHTO and discover else f'{scenario}-home-{home}' + ('' if discover else '-undiscovered')
    if stage != 'complete':
        case += '-' + stage
    label = f'{profile}-{case}-legacy'
    if profile in ('m3', 'm4.1', 'm4.2'):
        ids = elf_symbols(rom.with_suffix('.elf').read_bytes(),
                          M3_SYMBOLS | {'gPokemonStoragePtr', 'sSaveSlotLayout', 'gPlayerAvatar'}) | M3_MAP_IDS
        game_type = LegacyGuestGame
        if profile == 'm4.2':
            from gba_m4_hoenn_verify import M4_MAP_IDS
            ids.update(M4_MAP_IDS)
            game_type = M42GuestGame
    else:
        ids = symbols(rom) | elf_symbols(rom.with_suffix('.elf').read_bytes(),
                                        {'gPokemonStoragePtr', 'sSaveSlotLayout'})
        game_type = KantoGame
    with tempfile.TemporaryDirectory(prefix='horizon-sinnoh-archive-') as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            screenshot = frame_buffer(gba)
            gba.reset(gba.core)
            game = game_type(gba, ids)
            if scenario != 'fallarbor':
                seed_guest(game, home, stage=stage, discover=discover)

            marker = None
            if scenario in ('shore', 'root'):
                game.warp(ROUTE219, *( (13, 19) if scenario == 'shore' else (12, 14) ))
            elif scenario == 'surf':
                game.warp(ROUTE219, 14, 18)
            elif scenario == 'twinleaf':
                game.warp(TWINLEAF, 6, 7)
            elif scenario in ('twinleaf-1f', 'cached-shore-return'):
                setup = b''
                if scenario == 'cached-shore-return':
                    # Use the old ROM's setdynamicwarp script command to save
                    # the retired pier as a pending return from elsewhere.
                    setup = struct.pack('<BBBBhh', 0x3F, 0x4D, 1, 0xFF, 13, 19)
                game.warp(TWINLEAF_1F, 5, 8, setup)
                if scenario == 'cached-shore-return':
                    block1, _ = game.blocks()
                    require(struct.unpack('<BBBxhh', game.gba.read(block1+0x14, 8)) == (0x4D, 1, 255, 13, 19),
                            'Historical save lacks the pending pier return')
            elif scenario.startswith('sandgem-'):
                floor = 1 if scenario.endswith('1f') else 2
                game.warp(f'MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_{floor}F', 14, 7)
            else:
                game.johto_starter()
                game.warp(FALLARBOR, 7, 4)
                point = (5, 5)
                original = game.rom_map_entry(point)
                replacement = next(game.rom_map_entry(p) for p in ((0, 0), (1, 0), (7, 0), (7, 1))
                                   if game.rom_map_entry(p) != original)
                marker = (point, replacement)
            game.wait(game.field_control, 'legacy field before battery Save', 900)
            gba.step(32)
            facing = UP if scenario in ('shore', 'root') else DOWN if scenario == 'surf' else RIGHT
            game.face_for_step(facing)
            if scenario == 'surf':
                require(game.field_state()['mode'] == SURFING and game.field_state()['elevation'] == 1,
                        'The historical Route 219 checkpoint did not activate native Surf')
            capture(screenshot, out, label)
            storage = storage_hash(game)
            snapshot = game.save_snapshot() if marker is None else game.save_with_view({point: replacement})
            sizes = sector_sizes(game)
        finally:
            gba.close()
        return snapshot | archive_flash(private, snapshot, out, label, sizes) | {
            'case': case, 'home': home, 'stage': stage, 'discovered': discover and scenario != 'fallarbor',
            'storage_sha256': storage, 'rom_sha256': digest(rom), 'viewport': marker, 'pid': os.getpid(),
        }


def check_record(game, before, profile, scenario):
    old, new = bytearray.fromhex(before['hzsv']), bytearray(game.record())
    marker = region_offset(SINNOH) + 4 + SINNOH_SHORE_MIGRATED // 8
    mask = 1 << (SINNOH_SHORE_MIGRATED % 8)
    require(new[marker] & mask, 'Sinnoh migration bit was not set')
    old[marker] &= ~mask
    new[marker] &= ~mask
    if profile in ('m3', 'm4.1', 'm4.2'):
        # These profiles predate M4.3's existing Pallet migrations.
        marker = region_offset(KANTO) + 4 + 219 // 8
        old[marker] &= ~0x18
        new[marker] &= ~0x18
    old[8:12] = new[8:12] = bytes(4)
    require(old == new, 'Migration changed the HZSV career record')
    transfers = struct.unpack_from('<8I', game.record(), region_offset(SINNOH) + 36)
    require((HISTORICAL_PIER in transfers) == before['discovered'],
            'Migration changed the historical Route 219 transfer')
    require(RESERVED_HARBOR not in transfers, 'Migration discovered the reserved harbor')


def replay(private, ids, profile, scenario, before, cold, out):
    from gba_m4_sinnoh_battery import archive_flash, decode_flash, sector_sizes
    label = f'{profile}-{before["case"]}-cold-{cold}'
    points = {
        'shore': (ROUTE219, (12, 14), (12, 13), UP, (11, 13), LEFT, 3, ON_FOOT),
        'surf': (ROUTE219, (14, 18), (14, 19), DOWN, (14, 20), DOWN, 1, SURFING),
        'twinleaf': (TWINLEAF, (6, 7), (7, 7), RIGHT, (8, 7), RIGHT, 3, ON_FOOT),
        'twinleaf-1f': (TWINLEAF_1F, (5, 8), (6, 8), RIGHT, (7, 8), RIGHT, 3, ON_FOOT),
        'cached-shore-return': (TWINLEAF_1F, (5, 8), (6, 8), RIGHT, (7, 8), RIGHT, 3, ON_FOOT),
        'fallarbor': (FALLARBOR, (7, 4), (8, 4), RIGHT, (7, 4), LEFT, 3, ON_FOOT),
        'sandgem-1f': ('MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F', (7, 4), (8, 4), RIGHT, (7, 4), LEFT, 3, ON_FOOT),
        'sandgem-2f': ('MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F', (7, 7), (8, 7), RIGHT, (7, 7), LEFT, 3, ON_FOOT),
    }
    key, start, first, first_key, second, second_key, elevation, mode = points['shore' if scenario == 'root' else scenario]
    gba = MGBA(private)
    saved = None
    try:
        screenshot = frame_buffer(gba)
        gba.reset(gba.core)
        game = SinnohRuntimeGame(gba, ids)
        snapshot, frame = game.continue_field(screenshot, out, label)
        sizes = sector_sizes(game)
        flash = decode_flash(private.with_suffix('.sav').read_bytes()[:FLASH_BYTES], snapshot['save_counter'], sizes)
        first_field = game.physical_state()
        grid = game.viewport_words()
        if scenario == 'cached-shore-return':
            block1, _ = game.blocks()
            require(struct.unpack('<BBBxhh', game.gba.read(block1+0x14, 8)) == (0x4D, 1, 255, 12, 14),
                    f'{label} did not repair the saved return warp')
        tile = start if cold == 1 else first
        field = game.field_state()
        require(game.map_is(key) and field['position'] == field['object_position'] == tile,
                f'{label} resumed at {field}')
        require(field['mode'] == mode and field['elevation'] == elevation, f'{label} resumed in the wrong mode')
        game.require_cleared_map_view()
        check_record(game, before, profile, scenario)
        for field_name in ('player_name', 'party', 'species', 'badges', 'starter_flags'):
            require(snapshot[field_name] == before[field_name], f'{label} changed {field_name}')
        require(storage_hash(game) == before['storage_sha256'], f'{label} changed Pokémon Storage')
        if scenario in ('shore', 'root'):
            if cold == 1:
                require(field['facing'] == DIRECTIONS[UP], f'{label} did not face north')
            require(game.object_tile(1) is None, f'{label} loaded the retired sailor')
            require(game.map_entry((13, 19)) == game.rom_map_entry((13, 19))
                    and game.map_entry((13, 19)) >> 12 == 1, f'{label} restored the old pier viewport')
            require(game.object_tile(0xFE) == (tile if cold == 1 else start),
                    f'{label} loaded the follower off the shoreline')
        if before['viewport'] is not None:
            point, block = before['viewport']
            require(game.map_entry(point) == block, f'{label} discarded the Fallarbor viewport')
        movements = []
        if cold == 1:
            game.probe_step(movements, label + '-move', first_key, key, first, elevation, mode=mode, stage=False)
            if scenario in ('shore', 'root'):
                require(game.object_tile(0xFE) == start, f'{label} follower could not take the first step')
            game.face_for_step(second_key)
            saved = game.save_snapshot()
        else:
            game.probe_step(movements, label + '-move', second_key, key, second, elevation, mode=mode, stage=False)
        if cold == 2 and scenario in ('twinleaf', 'twinleaf-1f'):
            home = before['home']
            game.campaign_flag(home, 248, False)
            game.campaign_flag(SINNOH, 224, False)
            game.return_from_twinleaf(home)
            require(game.record()[12] == home, 'Twinleaf emergency return changed the home career')
            if home == JOHTO:
                expected_home = (27, 23) if game.discovered(JOHTO) else (23, 13)
                require(game.tile() == expected_home, 'Twinleaf host missed the expected Johto return landing')
    finally:
        gba.close()
    receipt = dict(case=label, position=tile, first_field_sha256=frame, movement=movements,
                   first_field=first_field, metatile_grid=grid,
                   boot_save_counter=snapshot['save_counter'], mgba=gba.version, pid=os.getpid(), **flash)
    if saved is not None:
        receipt['resaved'] = archive_flash(private, saved, out, label + '-resaved', sizes)
    return receipt


def contact_sheet(out):
    panels = [
        ('M3 Route 219 before migration', 'm3-shore-legacy'),
        ('M4 Route 219 after cold Continue', 'm3-shore-cold-1'),
        ('M4.3c Route 219 before migration', 'm4.3c-shore-legacy'),
        ('M4 Route 219 after the second Continue', 'm4.3c-shore-cold-2'),
    ]
    sheet = Image.new('RGB', (960, 696), '#171e25')
    draw = ImageDraw.Draw(sheet)
    for i, (caption, stem) in enumerate(panels):
        x, y = 480 * (i % 2), 348 * (i // 2)
        draw.text((x + 8, y + 7), caption, fill='white')
        with Image.open(out / (stem + '.png')) as frame:
            sheet.paste(frame.resize((480, 320), Image.Resampling.NEAREST), (x, y + 24))
    sheet.save(out / 'route219-contact-sheet.png')


class SinnohRuntimeGame(KantoGame):
    piers = KantoGame.piers[:3] + (('MAP_SINNOH_CANALAVE_HARBOR', 10, 10, UP),)
    pier_ids = KantoGame.pier_ids[:3] + (RESERVED_HARBOR,)

    def message_is(self,name):
        if name=='HorizonKanto_Text_BorderRefusal':
            for label in ('HorizonSinnoh_GateRefusalText','HorizonM3_Text_Frontier'):
                if label in self.symbols and super().message_is(label):return True
        return super().message_is(name)

    def physical_state(self):
        field = self.field_state()
        follower = self.object_tile(0xFE)
        callback, tracker, dx, dy, x, y = struct.unpack('<II4i', self.gba.read(self.symbols['gFieldCamera'], 24))
        # Native CameraObject uses an invisible tracker sprite, separate from
        # the avatar. Its first data word identifies the sprite it follows.
        player_sprite = self.read('gPlayerAvatar', 8, 4)
        sprites = self.symbols['gSprites']
        tracked = self.gba.read(sprites + tracker * 0x44, 0x44)
        player_pixels = struct.unpack('<hh', self.gba.read(sprites + player_sprite * 0x44 + 0x20, 4))
        camera_offsets = tuple(self.gba.read(self.symbols['sFieldCameraOffset'], 4))
        pixel_offset = tuple(struct.unpack('<h', self.gba.read(self.symbols[name], 2))[0]
                             for name in ('gTotalCameraPixelOffsetX', 'gTotalCameraPixelOffsetY'))
        # GetCameraCoords uses this native SaveBlock1 field origin, which is
        # maintained by CameraMove independently of the object coordinates.
        block, _ = self.blocks()
        return field | dict(follower_position=follower, camera_position=struct.unpack('<hh', self.gba.read(block, 4)),
                            camera_callback=callback, camera_tracker=tracker, camera_target=int.from_bytes(tracked[0x2E:0x30], 'little'),
                            camera_tracker_pixels=struct.unpack_from('<hh', tracked, 0x20),
                            player_sprite=player_sprite, player_sprite_pixels=player_pixels,
                            camera_tile_offset=camera_offsets[2:], camera_scroll_in_tile=camera_offsets[:2],
                            camera_pixel_offset=pixel_offset, camera_speed=(dx, dy), camera_subtile_position=(x, y))

    @staticmethod
    def assert_camera(state, label):
        require(state['camera_callback'] and state['camera_tracker']
                and state['camera_target'] == state['player_sprite']
                and state['camera_position'] == state['object_position']
                and state['camera_tracker_pixels'] == state['player_sprite_pixels']
                and state['camera_speed'] == (0, 0), f'{label} camera did not settle with the player: {state}')

    def save_variable(self, variable):
        block1, _ = self.blocks()
        # The release engine frees legacy SaveBlock fields. Its vars array
        # starts at 0x1368, as observed from native VarSet during a gear turn.
        return self.gba.read16(self.gba.core, block1 + 0x1368 + 2 * (variable - 0x4000))

    def live_behavior(self, point):
        number = self.map_entry(point) & 1023
        layout = self.read('gMapHeader')
        tileset = self.gba.read32(self.gba.core, layout + (16 if number < 512 else 20))
        attributes = self.gba.read32(self.gba.core, tileset + 16)
        return self.gba.read16(self.gba.core, attributes + 2 * (number & 511)) & 255

    def viewport_words(self):
        x, y = self.tile()
        return [self.map_entry((tx, ty)) for ty in range(y - 7, y + 7) for tx in range(x - 7, x + 8)]

    def probe_step(self, checks, label, direction, key, point, elevation, *,
                   facing=None, mode=ON_FOOT, stage=True, settle=32, follower=None):
        self.wait(lambda: self.field_control() and self.field_state()['settled'], label + ' approach', 900)
        if stage:
            self.face_for_step(direction)
        before = self.physical_state()
        self.gba.press(direction)
        self.gba.step(settle)
        self.wait(lambda: self.field_control() and self.field_state()['settled'], label, 900)
        self.assert_field_state(label, key, point, facing or direction, elevation, mode)
        after = self.physical_state()
        for state in (before, after):
            self.assert_camera(state, label)
        if (follower is None and before['follower_position'] is not None
                and before['map_id'] == after['map_id'] and before['mode'] == mode == ON_FOOT):
            start = before['object_position']
            distance = sum(abs(a - b) for a, b in zip(start, point, strict=True))
            if distance <= 1:
                follower = start if distance else before['follower_position']
        if follower is not None:
            require(after['follower_position'] == follower, f'{label} follower did not settle at {follower}: {after}')
        checks.append(dict(case=label, result='pass', input=direction, pressed_frames=2,
                           before=before, after=after))

    def arrival_warp(self):
        block, _ = self.blocks()
        return self.gba.read(block + 6, 1)[0]

    def fly_to(self, destination, grid, out, screenshot, *, blocked=False):
        self.wait(lambda: self.task('Task_ShowStartMenu') is not None, 'native Fly Start menu', 900, 8)
        self.gba.step(20)
        actions = self.gba.read(self.symbols['sCurrentStartMenuActions'], self.read('sNumStartMenuActions', 8))
        require(15 in actions, 'Native Start menu omitted Fly without a learned move')
        target = actions.index(15)
        current = self.read('sStartMenuCursorPos', 8)
        for _ in range(abs(target-current)):
            self.gba.press(DOWN if target>current else UP)
        self.gba.press(A)
        self.wait(lambda:self.read('sFlyMap') and self.gba.read32(self.gba.core,self.read('sFlyMap'))==(self.symbols['CB_HandleFlyMapInput']|1),
                  'Sinnoh Fly cursor ready',1800)
        pointer=self.read('sFlyMap')
        for offset,target in ((0x5C,grid[0]+1),(0x5E,grid[1]+2)):
            current=struct.unpack('<H',self.gba.read(pointer+offset,2))[0]
            key=RIGHT if offset==0x5C and target>current else LEFT if offset==0x5C else DOWN if target>current else UP
            for _ in range(abs(target-current)):
                self.gba.press(key,2);self.gba.step(12)
        expected=self.gba.read(self.compiled_header(destination)+20,2)
        require(self.gba.read(pointer+8,2)==expected,'Sinnoh Fly cursor selected the wrong section')
        capture(screenshot,out,'fly-'+destination)
        self.gba.press(A)
        if blocked:
            self.gba.step(120)
            require(not self.map_is(destination) and self.read('sFlyMap')==pointer,'League Fly accepted four local plus four imported Badges')
            self.gba.press(B)
            self.wait(self.field_control,'refused Fly cancellation',1800,B)
            return
        self.wait(lambda:self.map_is(destination) and self.field_control(), 'native Fly arrival '+destination,3000)
        self.gba.step(40)


def legacy_dimensions(rom):
    data = rom.read_bytes()
    ids = elf_symbols(rom.with_suffix('.elf').read_bytes(), {'gMapGroups'})
    group, = struct.unpack_from('<I', data, ids['gMapGroups'] - 0x08000000 + 4 * 0x4D)
    headers = struct.unpack_from('<14I', data, group - 0x08000000)
    return [struct.unpack_from('<2I', data, struct.unpack_from('<I', data, h - 0x08000000)[0] - 0x08000000) for h in headers]


def linked_mainland(rom, runtime):
    data = rom.read_bytes()
    ids = elf_symbols(rom.with_suffix('.elf').read_bytes(), {'gMapGroups', 'sSinnohStoryWarps'})
    def unpack(fmt, address):
        return struct.unpack_from(fmt, data, address - 0x08000000)
    result = {}
    story_index = 0
    for key, row in sorted(runtime['maps'].items(), key=lambda item: item[1]['packed_id']):
        packed = row['packed_id']
        group, = unpack('<I', ids['gMapGroups'] + 4 * (packed >> 8))
        header, = unpack('<I', group + 4 * (packed & 255))
        require(0x08000000 <= header < 0x0A000000, key + ' has no linked header')
        layout, events = unpack('<2I', header)
        width, height, border, blocks, primary, secondary = unpack('<6I', layout)
        require((width, height) == (row['width'], row['height']), key + ' layout mismatch')
        require((width + 15) * (height + 14) <= 10240, key + ' map buffer overflow')
        words = unpack(f'<{width * height}H', blocks)
        actor_count, count = unpack('<BB', events)
        require(count == len(row['warps']), key + ' linked warp count mismatch')
        actor_table, warp_table = unpack('<2I', events + 4)
        actor_points = [unpack('<hh', actor_table + 24 * i + 4) for i in range(actor_count)]
        require(actor_points == [(o['x'], o['y']) for o in row['object_events']],
                key + ' linked actor positions differ from the build receipt')
        require(len(set(actor_points)) == len(actor_points), key + ' has stacked NPCs')
        if row.get('outside'):
            generic = {warp_point(o) for o in row['object_events']
                       if o['graphics_id'] in ('OBJ_EVENT_GFX_MAN_1', 'OBJ_EVENT_GFX_WOMAN_1')}
            require(not any((x, y + 1) in generic for x, y in generic),
                    key + ' has overlapping generic NPC sprites')
        coordinates = set()
        for i, expected in enumerate(row['warps']):
            x, y, elevation, warp_id, dest_num, dest_group = unpack('<hhBBBB', warp_table + 8 * i)
            require((x, y) not in coordinates, key + ' has competing linked warps')
            coordinates.add((x, y))
            dest_map = 0x7F7F if expected['dest_map'] == 'MAP_DYNAMIC' else runtime['maps'][expected['dest_map']]['packed_id']
            require((x, y, elevation, warp_id, (dest_group << 8) | dest_num) ==
                    (expected['x'], expected['y'], expected['elevation'], int(expected['dest_warp_id']), dest_map),
                    f'{key} linked warp {i} does not match the compiled route')
        for route in row['state_portals']:
            address = ids['sSinnohStoryWarps'] + 12 * story_index
            source, index, flag, warp_id, dest_num, dest_group = unpack('<HBB5xBBB', address)
            require((source, index, flag, warp_id, (dest_group << 8) | dest_num) ==
                    (packed, route['index'], STORY_BITS[route['flag']], route['dest_warp_id'],
                     runtime['maps'][route['dest_map']]['packed_id']),
                    key + ' linked story dispatch differs from the build receipt')
            story_index += 1
        attributes={}
        for number in {word&1023 for word in words}:
            bank=secondary if number>=512 else primary
            pointer,=unpack('<I',bank+16)
            attributes[number],=unpack('<H',pointer+2*(number&511))
        result[key] = dict(width=width, height=height, blocks=words, primary=primary, secondary=secondary,attributes=attributes)
    require(len(result) == 355, 'Expected exactly 355 active Sinnoh headers')
    require((result['MAP_SINNOH_ETERNA_FOREST']['width'], result['MAP_SINNOH_ETERNA_FOREST']['height']) == (80, 84), 'Eterna crop not linked')
    return result


def linked_banks(rom, runtime, layouts):
    """Measure the emitted arrays, rather than trusting converter estimates."""
    elf=rom.with_suffix('.elf').read_bytes(); data=rom.read_bytes()
    offset=struct.unpack_from('<I',elf,32)[0]; count=struct.unpack_from('<H',elf,48)[0]
    sections=list(struct.iter_unpack('<10I',elf[offset:offset+40*count])); symbols={}
    for section in sections:
        if section[1]!=2:continue
        strings,size=sections[section[6]][4:6]; names=elf[strings:strings+size]
        start,length=section[4:6]
        for index,address,size,info,_,definition in struct.iter_unpack('<IIIBBH',elf[start:start+length]):
            if definition:
                name=names[index:names.find(b'\0',index)].decode('ascii').split('.lto_priv.')[0]
                symbols[name]=(address,size)
    result={}
    for name,budget in runtime['tilesets'].items():
        header,_=symbols['gTileset_'+name]
        pixels,palettes,metatiles,attributes,callback=struct.unpack_from('<5I',data,header-0x08000000+4)
        meta_size=symbols['gMetatiles_'+name][1];attr_size=symbols['gMetatileAttributes_'+name][1]
        require(meta_size%16==0 and attr_size==meta_size//8,name+' linked attribute extent')
        metas=meta_size//16
        stored_palettes=symbols['gTilesetPalettes_'+name][1]//32-(6 if name.endswith('Secondary') else 0)
        compressed=data[pixels-0x08000000:pixels-0x08000000+4]
        require(compressed[0]==0x10,name+' graphics are not native GBA LZ77')
        tiles=int.from_bytes(compressed[1:],'little')//32
        require(tiles<=512 and metas<=512,name+' exceeds GBA bank capacity')
        require(metas==budget['metatile_count'],name+' linked metatile budget differs')
        result[name]=dict(address=header,tiles=tiles,metatiles=metas,
                          palettes=budget['palette_count'],callback=callback,
                          stored_palettes=stored_palettes,
                          animation_reservations=budget['reserved_animation_tiles'])
        require(budget['palette_count'] <= (6 if name.endswith('Primary') else 7),name+' palette overflow')
        require(stored_palettes==(6 if name.endswith('Primary') else 7),name+' linked palette storage differs')
        require(not budget['reserved_animation_tiles'] or callback,name+' has no live native animation callback')
    addresses={row['address'] for row in result.values()}
    require(all(v['primary'] in addresses and v['secondary'] in addresses for v in layouts.values()),
            'Sinnoh header links an unaccounted art bank')
    by_address={v['address']:v for v in result.values()};tiles_used={a:set() for a in addresses};palettes_used={a:set() for a in addresses}
    for primary,secondary in {(v['primary'],v['secondary']) for v in layouts.values()}:
        for address in (primary,secondary):
            metatiles,=struct.unpack_from('<I',data,address-0x08000000+12)
            refs=struct.unpack_from('<'+str(by_address[address]['metatiles']*8)+'H',data,metatiles-0x08000000)
            for ref in refs:
                tile,palette=ref&1023,ref>>12
                require(palette<13,'Linked Sinnoh metatile has an invalid palette')
                tiles_used[primary if tile<512 else secondary].add(tile%512)
                palettes_used[primary if palette<6 else secondary].add(palette)
    for address,row in by_address.items():
        row['referenced_tiles']=len(tiles_used[address]);row['referenced_palette_ids']=sorted(palettes_used[address])
    for key,layout in layouts.items():
        require(all((word&511)<by_address[layout['secondary'] if word&512 else layout['primary']]['metatiles']
                    for word in layout['blocks']),key+' references a missing native metatile')
    return result


def seam_fixtures(layouts, registry, *, turning_room=False):
    for source,row in registry.items():
        a=layouts[source];w,h=a['width'],a['height']
        occupied={(o['x'],o['y']) for o in row['object_events']}
        for connection in row['connections']:
            target=connection['map'];b=layouts[target];tw,th=b['width'],b['height']
            require((a['primary'],a['secondary'])==(b['primary'],b['secondary']),
                    source+' connected seam has incompatible native banks')
            direction=connection['direction'];offset=connection['offset'];land=[];water=[]
            reserved = route_blockers(registry, source) if turning_room else occupied
            target_reserved = route_blockers(registry, target) if turning_room else set()
            for value in range(w if direction in ('up','down') else h):
                x,y,tx,ty,key={'up':(value,0,value-offset,th-1,UP),
                               'down':(value,h-1,value-offset,0,DOWN),
                               'left':(0,value,tw-1,value-offset,LEFT),
                               'right':(w-1,value,0,value-offset,RIGHT)}[direction]
                if not (0<=tx<tw and 0<=ty<th) or (x,y) in occupied:continue
                first,second=a['blocks'][y*w+x],b['blocks'][ty*tw+tx]
                if (first|second)&0xC00:continue
                if turning_room:
                    dx, dy = next(step for step, button in STEP.items() if button == key)
                    sx, sy, ix, iy = x-dx, y-dy, tx+dx, ty+dy
                    if ((x,y) in reserved or (tx,ty) in target_reserved
                            or (sx,sy) in reserved or (ix,iy) in target_reserved
                            or not (0 <= sx < w and 0 <= sy < h and 0 <= ix < tw and 0 <= iy < th)
                            or any(word & 0xFC00 != 0x3000
                                   for word in (first,second,a['blocks'][sy*w+sx],b['blocks'][iy*tw+ix]))):
                        continue
                fixture=dict(source=source,target=target,start=(x,y),end=(tx,ty),key=key,
                             source_word=first,target_word=second,mode=ON_FOOT)
                if first>>12==second>>12==3:land.append(fixture)
                if first>>12==second>>12==1 and all(layout['attributes'][word&1023]>>8&3==2 for layout,word in ((a,first),(b,second))):
                    water.append(fixture|dict(mode=SURFING))
            options=land or water
            if turning_room and not options:
                continue
            require(options,source+' has no traversable native seam to '+target)
            yield options[len(options)//2]


def cell_behavior(layout, point):
    x, y = point
    return layout['attributes'][layout['blocks'][y * layout['width'] + x] & 1023] & 255


def floor_path(layout, start, end, occupied=(), *, jump_ledges=False, surf=False):
    w, h = layout['width'], layout['height']
    blocks = layout['blocks']
    occupied = set(occupied)
    queue = deque([start]); previous = {start: None}
    while queue and end not in previous:
        x, y = queue.popleft()
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
            p = x + dx, y + dy
            if not (0 <= p[0] < w and 0 <= p[1] < h) or p in occupied:
                continue
            b = blocks[p[1] * w + p[0]]
            ledge = LEDGE_DIRECTION.get(layout['attributes'][b & 1023] & 255)
            if jump_ledges and ledge == (dx, dy):
                p = p[0] + dx, p[1] + dy
                if not (0 <= p[0] < w and 0 <= p[1] < h) or p in occupied:
                    continue
                b = blocks[p[1] * w + p[0]]
            prior = blocks[y * w + x] >> 12
            elevation = b >> 12
            if (p in previous or b & 0xC00 or (elevation == 1 and not surf)
                    or (prior != elevation and not {prior, elevation} & {0, 15}
                        and not (surf and {prior, elevation} == {1, 3}))):
                continue
            previous[p] = (x,y); queue.append(p)
    require(end in previous, f'No physical floor route {start} -> {end}')
    path = [end]
    while previous[path[-1]] is not None:
        path.append(previous[path[-1]])
    return path[::-1]


def sinnoh_contact_sheets(out, frames):
    for number, start in enumerate(range(0, len(frames), 12), 1):
        panels = frames[start:start + 12]
        sheet = Image.new('RGB', (960, 180 * ((len(panels) + 3) // 4)), '#171e25')
        draw = ImageDraw.Draw(sheet)
        for index, (caption, filename) in enumerate(panels):
            x, y = (index % 4) * 240, (index // 4) * 180
            with Image.open(out / (filename + '.png')) as frame:
                sheet.paste(frame, (x, y + 20))
            draw.text((x + 4, y + 4), caption, fill='white')
        sheet.resize((sheet.width * 3, sheet.height * 3), Image.Resampling.NEAREST).save(out / f'mainland-contact-{number}-3x.png')


def capture_3x(screenshot, out, name):
    frame = screenshot()
    frame.resize((frame.width * 3, frame.height * 3), Image.Resampling.NEAREST).save(out / (name + '-3x.png'))


def route_blockers(registry, source, cleared=()):
    row = registry[source]
    return ({warp_point(o) for o in row['object_events']} - set(cleared)
            | {warp_point(w) for w in row['warps']})


def walk_route(game, linked, registry, source, end, *, destination=None, landing_index=None,
               surf=False, cleared=()):
    """Keep control from the current real landing to the next requested tile."""
    require(game.map_is(source), f'Expected to walk from {source}')
    layout = linked[source]
    blocked = route_blockers(registry, source, cleared) - {end}
    path = floor_path(layout, game.tile(), end, blocked, jump_ledges=True, surf=surf)
    require(len(path) > 1, f'{source} needs an on-foot approach to {end}')
    for first, second in zip(path, path[1:]):
        dx, dy = second[0] - first[0], second[1] - first[1]
        distance = abs(dx) + abs(dy)
        key = STEP[dx // distance, dy // distance]
        elevation = layout['blocks'][second[1] * layout['width'] + second[0]] >> 12
        if destination and second == end:
            target = warp_point(registry[destination]['warps'][landing_index])
            arrival = arrival_tile(target, cell_behavior(layout, end), cell_behavior(linked[destination], target))
            if cell_behavior(layout, end) == SOUTH_ARROW:
                game.single_step([], f'{source} exit mat', key, source, end, elevation)
                game.gba.step(20, DOWN)
            else:
                game.face_for_step(key)
                game.gba.press(key, 2)
            game.wait(lambda: game.map_is(destination) and game.field_control() and game.field_state()['settled'],
                      f'physical {source} entry into {destination}', 1200)
            state = game.field_state()
            require(game.arrival_warp() == landing_index and state['position'] == state['object_position'] == arrival
                    and state['mode'] == ON_FOOT,
                    f'{destination} expected warp {landing_index} on foot at {arrival}, got {state}')
        elif elevation == 1 and game.field_state()['mode'] != SURFING:
            game.face_for_step(key)
            game.gba.press(A)
            game.gba.step(20)
            game.wait(lambda: game.field_control() and game.field_state()['mode'] == SURFING
                      and game.field_state()['settled'], f'{source} native A-button Surf', 2400, A)
            require(game.tile() == second, f'{source} launched Surf from the wrong shoreline')
        else:
            # Native multi-level bridges preserve the actor's current elevation.
            actor_elevation = game.field_state()['elevation'] if elevation == 15 else elevation
            game.single_step([], f'{source} path {first} to {second}', key, source, second, actor_elevation,
                             mode=SURFING if elevation == 1 else ON_FOOT)
    return len(path) - 1


def traverse_portal(game, linked, registry, source, target, warp, *, target_warp=None, surf=False, cleared=()):
    index = int(warp['dest_warp_id']) if target_warp is None else target_warp
    return walk_route(game, linked, registry, source, warp_point(warp),
                      destination=target, landing_index=index, surf=surf, cleared=cleared)


def walk_off_portal(game, linked, registry, key):
    """Leave a standing arrival under player control before trying its exit."""
    point = game.tile()
    layout = linked[key]
    w, h = layout['width'], layout['height']
    blocked = route_blockers(registry, key)
    if point not in blocked:
        return
    for x, y in neighbors(point):
        if cell_behavior(layout, point) == SOUTH_ARROW and y > point[1]:
            continue
        if 0 <= x < w and 0 <= y < h and (x, y) not in blocked:
            block = layout['blocks'][y * w + x]
            if not block & 0xC00 and block >> 12 in (0, 3) and cell_behavior(layout, (x, y)) not in LEDGE_DIRECTION:
                walk_route(game, linked, registry, key, (x, y))
                return
    raise ValueError(f'{key} cannot step from its landing {point} onto playable floor')


def route_checkpoint(layout, end, occupied):
    """Choose ordinary floor several tiles before a seam or stair."""
    ex, ey = end
    width, height = layout['width'], layout['height']
    candidates = [(x, y) for y in range(max(0, ey-14), min(height, ey+15))
                  for x in range(max(0, ex-14), min(width, ex+15))
                  if 8 <= abs(ex-x)+abs(ey-y) <= 14 and (x, y) not in occupied
                  and layout['blocks'][y * width + x] & 0xFC00 == 0x3000
                  and cell_behavior(layout, (x, y)) not in LEDGE_DIRECTION]
    for point in sorted(candidates, key=lambda p: (abs(ex-p[0])+abs(ey-p[1]), p)):
        try:
            floor_path(layout, point, end, occupied - {end}, jump_ledges=True)
        except ValueError:
            continue
        return point
    raise ValueError(f'No public approach at least eight tiles before {end}')


def portal_to(registry, source, target):
    return next(w for w in registry[source]['warps'] if w['dest_map'] == target)


def approach_from_route(game, linked, registry, route, target):
    seam = next(f for f in seam_fixtures(linked, registry)
                if f['source'] == route and f['target'] == target)
    require(seam['mode'] == ON_FOOT, 'Expected a public walking seam')
    start = route_checkpoint(linked[route], seam['start'], route_blockers(registry, route))
    game.repel_warp(route, *start)
    steps = walk_route(game, linked, registry, route, seam['start'])
    game.single_step([], f'{route} seam to {target}', seam['key'], target, seam['end'], 3)
    return dict(approach=route, start=start, seam=seam['end'], approach_steps=steps+1)


def verify_story_routes(game, linked, registry, by_header, checks, out, screenshot, private, ids):
    from gba_m4_sinnoh_battery import cold_pair

    public_routes = (
        ('VERITY_LAKEFRONT', ((48,43,'ROUTE_201'), (49,43,'ROUTE_201')),
         'LAKE_VERITY', 'LAKE_VERITY_LOW_WATER'),
        ('VALOR_LAKEFRONT', ((45,24,'ROUTE_214'), (45,25,'ROUTE_213')),
         'LAKE_VALOR', 'LAKE_VALOR_DRAINED'),
        ('ACUITY_LAKEFRONT', ((20,37,'ROUTE_217'), (21,37,'SNOWPOINT_CITY')),
         'LAKE_ACUITY', 'LAKE_ACUITY_LOW_WATER'),
    )
    block, _ = game.blocks()
    game.write(block+HZSV_OFFSET+404, bytes([game.record()[404] | 4]))
    for header, entrances, normal, alternate in public_routes:
        source = by_header[header]
        row = registry[source]
        variants = (by_header[normal], by_header[alternate])
        by_point = {tuple(r['point']): r for r in row['state_portals']}
        require(set(by_point) == {(x, y) for x, y, _ in entrances}, header + ' lost a native entrance')
        for x, y, approach in entrances:
            story = by_point[x, y]
            portal = row['warps'][story['index']]
            require((portal['dest_map'], story['dest_map']) == variants, header + ' variant routing changed')
            for enabled, target in enumerate(variants):
                game.campaign_flag(SINNOH,147,True)
                game.campaign_flag(SINNOH,159,not bool(enabled))
                game.campaign_flag(SINNOH, STORY_BITS[story['flag']], bool(enabled))
                public = approach_from_route(game, linked, registry, by_header[approach], source)
                if header == 'VALOR_LAKEFRONT':
                    walk_route(game, linked, registry, source, (47, y))
                    capture_3x(screenshot, out, f'valor-lakefront-{y}-{enabled}')
                index = story['dest_warp_id'] if enabled else int(portal['dest_warp_id'])
                steps = traverse_portal(game, linked, registry, source, target, portal, target_warp=index)
                landing = game.tile()
                back = registry[target]['warps'][index]
                if header == 'VALOR_LAKEFRONT' and y == 24:
                    cave = by_header['VALOR_CAVERN']
                    cave_door = portal_to(registry, target, cave)
                    cave_steps = traverse_portal(game, linked, registry, target, cave, cave_door, surf=True)
                    cave_landing = game.tile()
                    walk_route(game, linked, registry, cave, (14, 24))
                    cave_exit = portal_to(registry, cave, variants[0])
                    route = registry[cave]['state_portals'][0]
                    target_index = route['dest_warp_id'] if enabled else int(cave_exit['dest_warp_id'])
                    traverse_portal(game, linked, registry, cave, target, cave_exit, target_warp=target_index)
                    checks.append(dict(case='valor-cavern-story-return', enabled=bool(enabled), destination=target,
                                       landing=cave_landing, steps=cave_steps, result='pass', **public))
                if header == 'ACUITY_LAKEFRONT' and x == 20 and not enabled:
                    cave = by_header['ACUITY_CAVERN']
                    cave_steps = traverse_portal(game, linked, registry, target, cave,
                                                 portal_to(registry, target, cave), surf=True)
                    cave_landing = game.tile()
                    capture_3x(screenshot, out, 'acuity-cavern-arrival')
                    interior = walk_route(game, linked, registry, cave, (14, 24))
                    capture_3x(screenshot, out, 'acuity-cavern-interior')
                    traverse_portal(game, linked, registry, cave, target, portal_to(registry, cave, target))
                    checks.append(dict(case='acuity-cavern-from-public-route', landing=cave_landing,
                                       shore_to_cavern=cave_steps, interior_steps=interior, result='pass', **public))
                walk_off_portal(game, linked, registry, target)
                if header == 'VALOR_LAKEFRONT' and y == 24:
                    checks.append(cold_pair(game, private, ids, out, 'lake-valor-'+('drained' if enabled else 'full'), target))
                traverse_portal(game, linked, registry, target, source, back, surf=True)
                checks.append(dict(case='story-portal-from-public-route', source=source, point=(x, y),
                                   flag=story['flag'], enabled=bool(enabled), destination=target,
                                   landing=landing, steps=steps, result='pass', **public))
    coronet = by_header['MT_CORONET_6F']
    previous = by_header['MT_CORONET_5F']
    stairs = portal_to(registry, previous, coronet)
    start = route_checkpoint(linked[previous], warp_point(stairs), route_blockers(registry, previous))
    gate = registry[coronet]['state_portals'][0]
    summit_door = registry[coronet]['warps'][gate['index']]
    summit = by_header['SPEAR_PILLAR_DISTORTED']
    for enabled in (False, True):
        game.campaign_flag(SINNOH,159,True)
        game.campaign_flag(SINNOH,175,enabled)
        game.campaign_flag(SINNOH, STORY_BITS[gate['flag']], enabled)
        game.repel_warp(previous, *start)
        approach = traverse_portal(game, linked, registry, previous, coronet, stairs)
        destination = summit if enabled else by_header['SPEAR_PILLAR']
        index = gate['dest_warp_id'] if enabled else int(summit_door['dest_warp_id'])
        steps = traverse_portal(game, linked, registry, coronet, destination, summit_door, target_warp=index)
        checks.append(dict(case='story-portal-from-public-route', source=coronet, point=gate['point'],
                           enabled=enabled, destination=destination, landing=game.tile(),
                           approach=previous, start=start, approach_steps=approach, steps=steps, result='pass'))
        walk_off_portal(game, linked, registry, destination)
        traverse_portal(game, linked, registry, destination, coronet, registry[destination]['warps'][index])
        if enabled:
            walk_off_portal(game, linked, registry, coronet)
            traverse_portal(game, linked, registry, coronet, summit, summit_door, target_warp=index)
    for bit in (159,175,192,193,194,195,200):game.campaign_flag(SINNOH,bit,True)
    # The long Distortion traversal continues from the physical summit entry.
    game.run_fixture(struct.pack('<BHHB', 0x16, 0x4021, 2000, 0x02))
    chain = [summit, by_header['DISTORTION_WORLD_1F'],
             *(by_header[f'DISTORTION_WORLD_B{n}F'] for n in range(1,8)),
             by_header['DISTORTION_WORLD_GIRATINA_ROOM']]
    for source, target in zip(chain, chain[1:]):
        steps = traverse_portal(game, linked, registry, source, target, portal_to(registry, source, target))
        checks.append(dict(case='distortion-chain-on-foot', source=source, destination=target, steps=steps, result='pass'))
    game.campaign_flag(SINNOH, STORY_BITS['HORIZON_SINNOH_DISTORTED_SUMMIT'], False)


def verify_room_entries(game, linked, registry, by_header, runtime, checks, out, screenshot):
    cases = (
        ('VEILSTONE_CITY', 'VEILSTONE_CITY_GALACTIC_WAREHOUSE', 'GALACTIC_HQ_B2F', None),
        ('JUBILIFE_CITY', 'POKETCH_CO_1F', 'POKETCH_CO_2F', None),
        ('ETERNA_CITY', 'TEAM_GALACTIC_ETERNA_BUILDING_1F', 'TEAM_GALACTIC_ETERNA_BUILDING_2F', None),
        ('JUBILIFE_CITY', 'JUBILIFE_CITY_SOUTH_HOUSE_1F', 'JUBILIFE_CITY_SOUTH_HOUSE_2F', None),
        ('JUBILIFE_CITY', 'JUBILIFE_CITY_MART', None, (4, 4)),
        ('OREBURGH_CITY', 'OREBURGH_CITY_GYM', None, (5, 21)),
        ('CELESTIC_TOWN', 'CELESTIC_TOWN_CAVE', None, (10, 17)),
        ('VEILSTONE_CITY', 'ROUTE_214_GATE_TO_VEILSTONE_CITY', 'ROUTE_214', None),
    )
    street = {row['header']: tuple(row['landing']) for row in runtime['fly']}
    block, _ = game.blocks()
    game.write(block+HZSV_OFFSET+404, bytes([game.record()[404] | 1]))
    for town, room, onward, goal in cases:
        source, destination = by_header[town], by_header[room]
        entrances = [w for w in registry[source]['warps'] if w['dest_map'] == destination]
        if room == 'POKETCH_CO_1F':
            require(len(entrances) == 2, 'Expected both Pokétch Co. entrances')
        cleared = ()
        for entry in entrances:
            door = warp_point(entry)
            start = street[town]
            game.repel_warp(source, *start)
            if room == 'VEILSTONE_CITY_GALACTIC_WAREHOUSE':
                require(door == (29, 15), 'Warehouse street door moved')
            steps = 0
            if room == 'TEAM_GALACTIC_ETERNA_BUILDING_1F':
                steps = walk_route(game, linked, registry, source, (17,10))
                game.face_for_step(UP)
                game.gba.press(A); game.gba.step(20)
                game.wait(lambda: game.task('Task_HandleYesNoInput') is not None, 'Galactic Eterna Cut prompt', 1200, A)
                game.gba.step(20); game.gba.press(A)
                game.wait(game.field_control, 'Galactic Eterna Cut completes', 2400, A)
                cleared = ((17,9),)
            steps += traverse_portal(game, linked, registry, source, destination, entry, cleared=cleared)
            landing = game.tile()
            capture_name = room.lower() + f'-{entry["dest_warp_id"]}'
            capture_3x(screenshot, out, capture_name + '-arrival')
            room_steps = 0
            if goal is not None:
                room_steps = walk_route(game, linked, registry, destination, goal)
                capture_3x(screenshot, out, capture_name + '-interior')
            else:
                target = by_header[onward]
                stairs = portal_to(registry, destination, target)
                inside = floor_path(linked[destination], landing, warp_point(stairs),
                                    route_blockers(registry, destination) - {warp_point(stairs)}, jump_ledges=True)
                require(len(inside) > 2, room + ' needs a physical interior approach')
                room_steps = walk_route(game, linked, registry, destination, inside[-2])
                capture_3x(screenshot, out, capture_name + '-interior')
                traverse_portal(game, linked, registry, destination, target, stairs)
                index = int(stairs['dest_warp_id'])
                walk_off_portal(game, linked, registry, target)
                traverse_portal(game, linked, registry, target, destination, registry[target]['warps'][index])
            back = registry[destination]['warps'][int(entry['dest_warp_id'])]
            traverse_portal(game, linked, registry, destination, source, back)
            checks.append(dict(case='street-to-playable-room-and-back', map=destination, door=door,
                               approach=source, start=street[town], approach_steps=steps,
                               landing=landing, interior_steps=room_steps, onward=onward, result='pass'))


def verify_transport(game, linked, registry, by_header, runtime, checks, out, screenshot):
    harbor = by_header['CANALAVE_HARBOR']
    city = by_header['CANALAVE_CITY']
    portal = next(w for w in registry[city]['warps'] if w['dest_map'] == harbor)
    island = by_header['IRON_ISLAND']
    quay = tuple(runtime['harbor']['local_city'])
    iron = tuple(runtime['harbor']['local_island'])
    require(not game.flag(JOHTO, 248) and not game.record()[404] & (1 << 3)
            and not game.discovered(SINNOH), 'Local boat test requires an undiscovered harbor, no pass or Strength')
    street = next(f['landing'] for f in runtime['fly'] if f['header'] == 'CANALAVE_CITY')
    game.repel_warp(city, *street)
    steps_to_boat = walk_route(game, linked, registry, city, quay)
    for source, point, facing, destination, arrival in ((city, quay, DOWN, island, iron), (island, iron, LEFT, city, quay)):
        require(game.map_is(source) and game.tile() == point, 'Boat approach must follow the actual arrival')
        game.face_for_step(facing)
        before = game.physical_state()
        game.gba.press(A)
        game.wait(lambda: game.task('Task_HandleYesNoInput') is not None, 'local Iron Island boat', 1200, A)
        game.gba.step(20)
        if source == city:
            capture_3x(screenshot, out, 'canalave-local-boat')
        game.gba.press(A)
        game.wait(lambda: game.map_is(destination) and game.field_control(), 'local boat arrival', 1800)
        game.assert_field_state('Iron Island boat', destination, arrival, DOWN, 3)
        after = game.physical_state()
        for field in (before, after):
            game.assert_camera(field, 'Iron Island boat')
        require(after['follower_position'] == arrival, 'Local boat stranded the follower')
        require(not game.discovered(SINNOH), 'Local boat silently discovered Canalave Harbor')
        checks.append(dict(case='local-iron-island-boat', result='pass', input=A, pressed_frames=2,
                           before=before, after=after))
    checks.append(dict(case='local-iron-island-boat-roundtrip',quay=quay,iron=iron,
                       steps_to_boat=steps_to_boat,result='pass'))
    steps_to_harbor = traverse_portal(game, linked, registry, city, harbor, portal)
    require(game.discovered(SINNOH), 'Physical harbor entry did not discover the terminal')
    arrival = tuple(runtime['harbor']['regional_arrival'])
    walk_route(game, linked, registry, harbor, arrival)
    game.face_for_step(UP)
    game.gba.press(A)
    game.wait(lambda: game.task('Task_HandleMultichoiceInput') is not None, 'regional ferry menu', 1200, A)
    game.gba.step(20)
    capture_3x(screenshot,out,'canalave-regional-ferry')
    game.gba.press(B)
    game.wait(game.field_control, 'regional ferry menu cancel', 900)
    exit_warp = next(w for w in registry[harbor]['warps'] if w['dest_map'] == city)
    steps_to_city = traverse_portal(game, linked, registry, harbor, city, exit_warp)
    checks.append(dict(case='harbor-entry-discovery-boundary',steps_to_harbor=steps_to_harbor,
                       steps_to_city=steps_to_city,result='pass'))



def verify_d022_pickups(game, linked, registry, runtime, checks, out, screenshot):
    """Real release interactions at explicitly seeded local story checkpoints.

    This is a D022 transaction probe. It does not claim that the Galactic
    battles preceding Fly and Surf have been played by this fixture.
    """
    if 'gift_registry' not in runtime:
        return
    specs = list(struct.iter_unpack('<HHB3x', game.gba.read(game.symbols['sSinnohGifts'], 64)))
    require(len(specs) == 8, 'Expected eight linked Sinnoh pickup transactions')
    untouched = {r: game.record()[region_offset(r):region_offset(r)+96] for r in range(3)}
    before_discovery = game.discovered(SINNOH)
    frames = []
    for index, (name, actor) in enumerate(runtime['gift_registry'].items()):
        # JSON objects in receipts are sorted by key. Use the fixed receipt,
        # never serialization order, to resolve the action transaction.
        index = actor['receipt'] - 184
        packed, item, action = specs[index]
        key = actor['map']
        require(packed == registry[key]['packed_id'], name + ' linked giver map differs from its registry')
        block, _ = game.blocks()
        global_offset = 404 + action // 8
        mask = 1 << (action % 8)
        game.write(block+HZSV_OFFSET+global_offset, bytes([game.record()[global_offset] & ~mask]))
        game.campaign_flag(SINNOH, actor['receipt'], False)
        if index == 3:
            game.campaign_flag(SINNOH, 138, True)  # Pokédex recovery checkpoint.
        if index == 4:
            # Defeat slot 24 is Cyrus at Celestic; this is a labelled setup,
            # not a diagnostic outcome substituted for a played battle.
            offset = 896 + 24 // 8
            game.write(block+HZSV_OFFSET+offset, bytes([game.record()[offset] | (1 << (24 % 8))]))
        x,y = actor['x'],actor['y']
        occupied = {(o['x'],o['y']) for o in registry[key]['object_events']}
        approaches = [(x,y+1,UP),(x,y-1,DOWN),(x-1,y,RIGHT),(x+1,y,LEFT)]
        possible = [(xx,yy,facing) for xx,yy,facing in approaches
                    if (xx,yy) not in occupied and 0<=xx<linked[key]['width'] and 0<=yy<linked[key]['height']
                    and not linked[key]['blocks'][yy*linked[key]['width']+xx]&0xC00
                    and linked[key]['blocks'][yy*linked[key]['width']+xx]>>12==3]
        require(possible, name + ' has no on-foot interaction approach')
        xx,yy,facing = possible[0]
        actor['verified_approach'] = [xx,yy,facing]
        game.at((key,xx,yy,facing))
        game.gba.step(160)  # Let the native map-name banner leave the capture.
        capture_3x(screenshot,out,'d022-'+name.lower()+'-approach')
        frames.append(('D022 '+name, 'd022-'+name.lower()+'-approach-3x.png'))
        game.talk('HorizonSinnoh_GiftReceivedText')
        require(game.flag(SINNOH,actor['receipt']), name + ' did not commit its local receipt')
        require(game.record()[global_offset]&mask, name + ' did not grant global acquisition')
        if actor['mirror'] is None:
            game.talk('HorizonSinnoh_GiftDoneText')
        require(game.discovered(SINNOH)==before_discovery, name + ' changed harbor discovery')
        checks.append(dict(case='d022-release-pickup', name=name, map=key, position=[xx,yy],
                           receipt=actor['receipt'], checkpoint='seeded-local-prerequisite', result='pass'))
    for region, saved in untouched.items():
        require(game.record()[region_offset(region):region_offset(region)+96] == saved,
                'Sinnoh pickups mutated another regional record')
    sheet = Image.new('RGB',(1440,480*((len(frames)+1)//2)), '#171717')
    draw = ImageDraw.Draw(sheet)
    for i,(label,filename) in enumerate(frames):
        with Image.open(out/filename) as frame:
            sheet.paste(frame,(720*(i%2),480*(i//2)))
        draw.text((720*(i%2)+8,480*(i//2)+8), label, fill='white', stroke_width=2, stroke_fill='black')
    sheet.save(out/'d022-pickups-3x.png')



def d022_inventory(game):
    slots_all = []
    for pocket in range(5):
        slots, descriptor = struct.unpack('<IH', game.gba.read(game.symbols['gBagPockets']+pocket*8,6))
        count = descriptor & 1023
        require(0 < count < 1024, 'Invalid native bag pocket capacity')
        slots_all.extend(struct.iter_unpack('<HH', game.gba.read(slots,count*4)))
    # The native encryption key changes on Continue. Empty slots encode zero
    # quantity XOR that same key, so compare decoded logical inventory.
    keys = {quantity for item,quantity in slots_all if item == 0}
    require(len(keys) == 1, 'Native empty bag slots disagree on their XOR key')
    key = keys.pop()
    items = {}
    for item,quantity in slots_all:
        if item:
            quantity ^= key
            require(1 <= quantity <= 999, 'Invalid decoded native item quantity')
            items[item] = items.get(item,0) + quantity
    return sorted(items.items())


def cold_d022(private, ids, runtime, out, cold, expected_inventory):
    gba = MGBA(private)
    try:
        screenshot = frame_buffer(gba); gba.reset(gba.core)
        game = SinnohRuntimeGame(gba,ids)
        game.continue_field(screenshot,out,f'd022-cold-{cold}')
        require(d022_inventory(game)==expected_inventory, f'Cold Continue changed D022 inventory: {d022_inventory(game)} != {expected_inventory}')
        for _,_,action in struct.iter_unpack('<HHB3x', game.gba.read(ids['sSinnohGifts'],64)):
            require(game.record()[404+action//8] & (1 << (action%8)), 'Cold Continue lost global field acquisition')
        for name,actor in runtime['gift_registry'].items():
            require(game.flag(SINNOH,actor['receipt']), name+' lost its receipt on cold Continue')
            key=actor['map']
            # Reuse the producer's verified on-foot approach.
            point=tuple(actor['verified_approach'])
            game.at((key,*point))
            if actor['mirror'] is None:
                game.talk('HorizonSinnoh_GiftDoneText')
            else:
                local=next(i for i,o in enumerate(runtime['maps'][key]['object_events'],1) if o['script']==actor['script'])
                require(game.object_tile(local) is None,name+' pickup ball respawned after Continue')
        require(d022_inventory(game)==expected_inventory, 'A receipted giver minted another item after Continue')
        game.warp('MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F',7,4)
        saved=game.save_snapshot()
    finally:
        gba.close()
    receipt=battery_receipt(private,saved,out,f'd022-cold-{cold}-resaved')
    return dict(case='d022-cold-continue',cold=cold,result='pass',pid=os.getpid(),**receipt)

def verify_d022_release(rom, ids, runtime, out):
    linked = linked_mainland(rom, runtime)
    registry = runtime['maps']
    checks = []
    with tempfile.TemporaryDirectory(prefix='horizon-sinnoh-d022-') as work:
        private = Path(work) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            screenshot = frame_buffer(gba)
            gba.reset(gba.core)
            game = SinnohRuntimeGame(gba, ids)
            game.johto_starter()
            game.grant_campaign_badges(SINNOH, 8)
            verify_d022_pickups(game, linked, registry, runtime, checks, out, screenshot)
            inventory=d022_inventory(game)
            game.warp('MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F',7,4)
            saved=game.save_snapshot()
        finally:
            gba.close()
        seed=battery_receipt(private,saved,out,'d022-all-pickups-saved')
        for cold in (1,2):
            checks.append(fresh_process(cold_d022,private,ids,runtime,out,cold,inventory))
    return checks

def verify_mainland(rom, ids, runtime, out):
    from gba_m4_sinnoh_battery import cold_pair
    linked = linked_mainland(rom, runtime)
    banks = linked_banks(rom, runtime, linked)
    registry = dict(sorted(runtime['maps'].items(), key=lambda item: item[1]['packed_id']))
    floors = {
        key: PortalFloor(layout['width'], layout['height'], layout['blocks'],
                         lambda point, layout=layout: cell_behavior(layout, point),
                         (warp_point(w) for w in registry[key]['warps']),
                         (warp_point(o) for o in static_actors(registry[key]['object_events'])))
        for key, layout in linked.items()
    }
    landings = list(audit_warp_landings(registry, floors, runtime['elevators']))
    require(len(landings) >= 823 and landings == runtime['portal_audit'],
            'Linked warp landing audit differs from the converter audit')
    checks = [dict(case='linked-warp-landing', result='pass', **landing) for landing in landings]
    if 'rock_climb_audit' in runtime:
        runs = {key: [] for key in registry}
        occupied = {key: {warp_point(o) for o in row['object_events']} for key, row in registry.items()}
        for row in runtime['rock_climb_audit']:
            runs[row['map']].append((tuple(map(tuple, row['cells'])), tuple(map(tuple, row['endpoints']))))
        climbs = list(audit_rock_climbs(registry, floors, runs, occupied))
        require(climbs == runtime['rock_climb_audit'], 'Linked Rock Climb audit differs from the converter audit')
        checks.extend(dict(case='linked-rock-climb', result='pass', **climb) for climb in climbs)
    frames = []
    by_header = {row['header']: key for key, row in registry.items()}
    with tempfile.TemporaryDirectory(prefix='horizon-sinnoh-mainland-') as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            screenshot = frame_buffer(gba); gba.reset(gba.core)
            game = SinnohRuntimeGame(gba, ids); game.johto_starter()
            # Geometry checks use a completed-story checkpoint; the separate
            # campaign verifier earns every receipt through native actors.
            from ds_to_gba.sinnoh_campaign import EVENTS
            for bit in (*[e[4] for e in EVENTS],192,193,194,204):game.campaign_flag(SINNOH,bit,True)
            untrained_starter = game.party()
            game.train_starter()
            for key, row in registry.items():
                layout = linked[key]
                floor = [(i % layout['width'], i // layout['width']) for i,b in enumerate(layout['blocks']) if not b & 0xC00 and b >> 12 == 3]
                require(floor, key + ' has no standing floor')
                # This is explicitly a direct-header diagnostic. Traversal is
                # tested separately with real input and reciprocal portal entry.
                point = min(floor, key=lambda p: abs(p[0]-layout['width']//2)+abs(p[1]-layout['height']//2))
                game.warp(key, *point); gba.step(50)
                require(game.map_is(key) and game.field_control(), key + ' failed field activation')
                checks.append(dict(case='header', map=key, position=point, result='pass'))
            for header in ('TWINLEAF_TOWN','SANDGEM_TOWN','JUBILIFE_CITY','OREBURGH_CITY','FLOAROMA_TOWN','ETERNA_FOREST','ETERNA_CITY',
                           'HEARTHOME_CITY','VEILSTONE_CITY','PASTORIA_CITY','CELESTIC_TOWN','CANALAVE_CITY','CANALAVE_HARBOR','IRON_ISLAND',
                           'SNOWPOINT_CITY','ROUTE_217','MT_CORONET_2F','SPEAR_PILLAR','DISTORTION_WORLD_1F','SUNYSHORE_CITY','POKEMON_LEAGUE',
                           'SANDGEM_TOWN_POKECENTER_1F','JUBILIFE_CITY_POKECENTER_1F','JUBILIFE_CITY_POKECENTER_2F','ROUTE_219'):
                key = by_header[header]; row = registry[key]; layout = linked[key]
                point = next((tuple(f['landing']) for f in runtime['fly'] if f['header'] == header), None)
                if point is None:
                    floor = [(i%layout['width'],i//layout['width']) for i,b in enumerate(layout['blocks']) if not b&0xC00 and b>>12==3]
                    point = min(floor, key=lambda p: abs(p[0]-layout['width']//2)+abs(p[1]-layout['height']//2))
                if header=='CANALAVE_HARBOR':point=(24,17)
                if header=='SPEAR_PILLAR':point=(32,37)
                if header=='IRON_ISLAND':point=(21,12)
                game.warp(key,*point);gba.step(220)
                name='mainland-'+header.lower();capture(screenshot,out,name);frames.append((header.replace('_',' '),name))
            for name,header,point in (
                    ('poketch','JUBILIFE_CITY',(15,16)),
                    ('galactic-eterna','ETERNA_CITY',(17,8)),
                    ('snowpoint-sealed-temple','SNOWPOINT_CITY',(14,6)),
                    ('jubilife-sealed-door','JUBILIFE_CITY',(21,43)),
                    ('veilstone-sealed-door','VEILSTONE_CITY',(34,48)),
                    ('sandgem-center-1f','SANDGEM_TOWN_POKECENTER_1F',(7,4)),
                    ('jubilife-center-2f','JUBILIFE_CITY_POKECENTER_2F',(7,5))):
                game.warp(by_header[header],*point)
                gba.step(220)
                capture_3x(screenshot,out,name)
            # Native routes, with one two-frame directional press per step.
            for header in ('ETERNA_FOREST','ROUTE_217'):
                key=by_header[header];layout=linked[key];w=layout['width']
                occupied={(o['x'],o['y']) for o in registry[key].get('object_events',[])} | {(v['x'],v['y']) for v in registry[key]['warps']}
                floor=[(i%w,i//w) for i,b in enumerate(layout['blocks']) if not b&0xC00 and b>>12==3 and (i%w,i//w) not in occupied]
                if header=='ETERNA_FOREST':
                    start,end=(18,78),(75,29)
                else:
                    remaining=set(floor);components=[]
                    while remaining:
                        component={min(remaining)};queue=deque(component);remaining-=component
                        while queue:
                            x,y=queue.popleft()
                            for point in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                                if point in remaining:
                                    remaining.remove(point);component.add(point);queue.append(point)
                        components.append(component)
                    route=max(components,key=lambda c:(max(y for x,y in c)-min(y for x,y in c),len(c)))
                    start=min(route,key=lambda p:(p[1],p[0]));end=max(route,key=lambda p:(p[1],p[0]))
                    require(end[1]-start[1]>=120,'Route 217 lacks a continuous long snow path')
                path=floor_path(layout,start,end,occupied)
                game.repel_warp(key,*start)
                for step,(a,b) in enumerate(zip(path,path[1:])):
                    if step and step % 150 == 0:
                        game.run_fixture(struct.pack("<BHHB", 0x16, 0x4021, 250, 0x02))
                    direction={(1,0):RIGHT,(-1,0):LEFT,(0,1):DOWN,(0,-1):UP}[b[0]-a[0],b[1]-a[1]]
                    game.single_step(checks,header+'-traversal',direction,key,b,3)
            solar=by_header['SUNYSHORE_CITY']
            game.repel_warp(solar,23,13)
            for point in ((23,14),(23,15),(23,16)):
                game.single_step(checks,'Sunyshore-underpass',DOWN,solar,point,3)
                if point==(23,14):capture(screenshot,out,'sunyshore-underpass')
            frames.append(('SUNYSHORE LOWER STREET','sunyshore-underpass'))
            game.repel_warp(solar,15,14)
            game.single_step(checks,'Sunyshore-stair',RIGHT,solar,(16,14),0)
            game.single_step(checks,'Sunyshore-upper-landing',RIGHT,solar,(17,14),4)
            for x in range(18,25):
                game.single_step(checks,'Sunyshore-overpass',RIGHT,solar,(x,14),4)
            capture(screenshot,out,'sunyshore-overpass')
            frames.append(('SUNYSHORE SOLAR WALKWAY','sunyshore-overpass'))
            game.grant_campaign_badges(SINNOH,8)
            for fixture in seam_fixtures(linked,registry):
                game.repel_warp(fixture['source'],*fixture['start'])
                if fixture['mode']==SURFING:game.surf_checkpoint()
                game.cross_seam(fixture,screenshot,out,checks,'sinnoh-seam-'+fixture['source']+'-'+fixture['target'])
            # Read actual VRAM over a full General cycle. Animation DMA must
            # change water/shore/flowers/waterfall slots without touching a
            # neighboring static tile. The same callback is shared by every
            # exterior bank, including snow weather maps.
            game.repel_warp(by_header['FLOAROMA_TOWN'],*next(f['landing'] for f in runtime['fly'] if f['header']=='FLOAROMA_TOWN'))
            gba.step(250);ticks=[]
            for frame in range(257):
                ticks.append({str(first):sha256(gba.read(0x06000000+first*32,length*32)).hexdigest()
                              for first,length in ((432,30),(464,10),(480,10),(496,6),(508,4),(1,1))})
                gba.step()
            for first in (432,464,480,496,508):
                require(len({t[str(first)] for t in ticks})>1,'Native General DMA did not animate '+str(first))
            require(len({t['1'] for t in ticks})==1,'Native animation overwrote static art')
            require(ticks[0]==ticks[-1],'Native General animation did not close its 256-frame cycle')
            (out/'native-animation-vram.json').write_text(json.dumps(ticks,indent=2)+'\n')
            checks.append(dict(case='native-general-animation-vram',frames=257,result='pass'))
            for header,floors in runtime['elevators'].items():
                lift=by_header[header]
                for index,floor_header in enumerate(floors):
                    floor=by_header[floor_header]
                    game.at((lift,0,3,UP));game.gba.press(A)
                    game.wait(lambda:game.task('Task_HandleMultichoiceInput') is not None,header+' floor console',1200,A)
                    game.gba.step(20)
                    for _ in range(index):game.gba.press(DOWN,2);game.gba.step(12)
                    game.gba.press(A);game.wait(game.field_control,header+' floor selection',900)
                    if index == len(floors)-1:
                        checks.append(cold_pair(game, private, ids, out, header.lower()+'-selected-floor', lift))
                    exit_warp=next(w for w in registry[lift]['warps'] if w['dest_map']=='MAP_DYNAMIC')
                    game.portal(lift,exit_warp,floor)
                    entrance=portal_to(registry,floor,lift)
                    lift_point, floor_point = warp_point(exit_warp), warp_point(entrance)
                    expected = arrival_tile(floor_point, cell_behavior(linked[lift], lift_point),
                                            cell_behavior(linked[floor], floor_point))
                    require(game.tile()==expected, floor_header+' elevator selected an unsafe arrival')
                    game.portal(floor,entrance,lift)
                    game.at((lift,0,3,UP));game.gba.press(A)
                    game.wait(lambda:game.task('Task_HandleMultichoiceInput') is not None,header+' cancel console',1200,A)
                    game.gba.step(20);game.gba.press(B)
                    game.wait(game.field_control,header+' cancel selection',900)
                    game.portal(lift,exit_warp,floor)
                    require(game.tile()==expected, floor_header+' elevator Cancel changed the arrival')
                    game.portal(floor,entrance,lift)
                    checks.append(dict(case='elevator-floor-roundtrip',elevator=header,floor=floor_header,
                                       landing=expected,result='pass'))
            # Every pair of Distortion landings lies on one actual support
            # component. Normal campaign entry into Giratina's room stays shut.
            for header,key in by_header.items():
                if not header.startswith('DISTORTION_WORLD_'):continue
                portals=registry[key]['warps']
                for first,second in zip(portals,portals[1:]):
                    path=floor_path(linked[key],(first['x'],first['y']),(second['x'],second['y']))
                    require(len(path)>1,header+' has overlapping floor landings')
                    checks.append(dict(case='distortion-support-path',map=key,steps=len(path)-1,result='pass'))
            for connection in runtime['distortion_connections']:
                source,target=by_header[connection['source']],by_header[connection['destination']]
                if connection['destination']=='DISTORTION_WORLD_GIRATINA_ROOM':continue
                for a,b in ((source,target),(target,source)):
                    portal=next(w for w in registry[a]['warps'] if w['dest_map']==b)
                    game.portal(a,portal,b)
                    checks.append(dict(case='distortion-native-landing',source=a,destination=b,result='pass'))
            route=by_header['ROUTE_213']
            for header in ('GRAND_LAKE_ROUTE_213_EAST_HOUSE','GRAND_LAKE_ROUTE_213_NORTHEAST_HOUSE'):
                destination=by_header[header]
                portal=next(w for w in registry[route]['warps'] if w['dest_map']==destination)
                game.portal(route,portal,destination)
                game.portal(destination,next(w for w in registry[destination]['warps'] if w['dest_map']==route),route)
                checks.append(dict(case='route-213-hotel-approach',destination=destination,result='pass'))
            verify_room_entries(game,linked,registry,by_header,runtime,checks,out,screenshot)
            verify_story_routes(game,linked,registry,by_header,checks,out,screenshot,private,ids)
            veilstone = by_header['VEILSTONE_CITY']
            street = next(f['landing'] for f in runtime['fly'] if f['header'] == 'VEILSTONE_CITY')
            game.repel_warp(veilstone, *street)
            # Exercise the actual Start-menu command and Sinnoh cursor with no
            # learned Fly move. Authority is an explicitly seeded checkpoint.
            game.campaign_flag(SINNOH, 225, True)
            game.campaign_flag(SINNOH, 228, True)
            game.grant_campaign_badges(SINNOH,8)
            block,_=game.blocks()
            game.write(block+HZSV_OFFSET+404,bytes([game.record()[404] | 2]))
            flags=b''.join(struct.pack('<BH',0x29,fly['flag']) for fly in runtime['fly'])+bytes([2])
            game.run_fixture(flags)
            for fly in runtime['fly']:
                key=by_header[fly['header']]
                game.fly_to(key,fly['grid'],out,screenshot)
                require(game.tile()==tuple(fly['landing']), 'Invalid Sinnoh Fly landing')
                require(not game.discovered(SINNOH), 'City Fly silently discovered Canalave Harbor')
                checks.append(dict(case='native-fly',header=fly['header'],result='pass'))
            game.write(ids['gParties'], untrained_starter)
            verify_transport(game, linked, registry, by_header, runtime, checks, out, screenshot)
            verify_d022_pickups(game, linked, registry, runtime, checks, out, screenshot)
        finally:
            gba.close()
        # Every service floor has a native OnResume and reciprocal stair path.
        centers=[key for key,row in registry.items() if row['theme']=='Center']
        upper_floors={key for key,row in registry.items() if row['theme']=='CenterUpper'}
        require(len(centers)==len(upper_floors)==15,'Expected fifteen Centers on each floor')
        native_rooms = (linked[by_header['JUBILIFE_CITY_POKECENTER_1F']],
                        linked[by_header['JUBILIFE_CITY_POKECENTER_2F']])
        for key in centers:
            private.with_suffix('.sav').unlink(missing_ok=True)
            row=registry[key]
            upper=next(w['dest_map'] for w in row['warps'] if registry[w['dest_map']]['theme']=='CenterUpper')
            upper_floors.remove(upper)
            for floor, dimensions, reference in zip((key,upper),((14,10),(14,11)),native_rooms,strict=True):
                layout=linked[floor]
                require((layout['width'],layout['height'])==dimensions,floor+' is missing the native layout')
                require(all(word&0xC00 for word in layout['blocks'][-14:]),floor+' has an open interior border')
                different = {i for i, (actual, native) in enumerate(zip(layout['blocks'],reference['blocks'],strict=True))
                             if actual != native}
                exit_mats = {8 * 14 + 6, 8 * 14 + 7} if floor == key else set()
                require(different <= exit_mats,floor+' has changed the native room outside the exit mats')
            counters=[(o['x'],o['y']) for o in registry[upper]['object_events']]
            require(counters and len(counters)==len(set(counters)),upper+' missing or stacked attendants')
            gba=MGBA(private)
            try:
                screenshot=frame_buffer(gba);gba.reset(gba.core)
                game=SinnohRuntimeGame(gba,ids);game.johto_starter()
                if key == by_header['POKEMON_LEAGUE_NORTH_POKECENTER_1F']:
                    game.grant_campaign_badges(SINNOH, 8)
                game.require_resume_hook(key);game.require_resume_hook(upper)
                ascent=next(w for w in row['warps'] if w['dest_map']==upper)
                descent=next(w for w in registry[upper]['warps'] if w['dest_map']==key)
                require((ascent['x'],ascent['y'],ascent['elevation'])==(1,6,4)
                        and (descent['x'],descent['y'],descent['elevation'])==(1,6,4)
                        and registry[upper]['warps'][int(ascent['dest_warp_id'])]==descent
                        and row['warps'][int(descent['dest_warp_id'])]==ascent,
                        key+' stairs are not reciprocal')
                game.portal(key,ascent,upper)
                require(game.tile()==(2,6), upper+' escalator did not step east onto the landing')
                game.warp(upper,7,5)
                gba.step(80)
                for local,(x,y) in enumerate(counters,1):
                    require(y==2 and game.object_tile(local)==(x,y) and
                            not game.rom_map_entry((x,y))&0xC00 and
                            game.attribute((x,y+1))&255==0x80 and game.rom_map_entry((x,y+1))&0xC00 and
                            not game.rom_map_entry((x,y+2))&0xC00,
                            upper+' attendant is not behind a functional counter')
                game.portal(upper,descent,key)
                require(game.tile()==(2,6), key+' escalator did not step east onto the landing')
                pc=(10,2)
                game.at((key,*pc,UP));game.gba.press(A)
                game.wait(lambda:game.task('Task_HandleMultichoiceInput') is not None or game.task('Task_PCMainMenu') is not None,
                          key+' native PC',1800,A)
                game.gba.step(20);game.gba.press(B)
                game.wait(game.field_control,key+' PC release',1800,B)
                point=(7,4)
                game.warp(key,*point);gba.step(80)
                game.gba.press(UP,12)
                game.write(ids['gParties']+86,struct.pack('<H',1))
                maximum=struct.unpack_from('<H',game.party(),88)[0]
                game.gba.press(A)
                game.wait(lambda:struct.unpack_from('<H',game.party(),86)[0]==maximum,key+' nurse',3000,A)
                game.wait(game.field_control,key+' nurse release',1200,A)
                game.warp(key,*point)
                gba.step(40)
                checks.append(cold_pair(game, private, ids, out, key+'-center', key))
                game.write(ids['gParties']+86,bytes(2))
                game.write(ids['gBattleOutcome'],bytes([2]))
                game.write(ids['gMain'],bytes(4))
                game.write(ids['gMain']+4,struct.pack('<I',ids['CB2_WhiteOut']|1))
                game.write(ids['gMain']+0x438,bytes([0]))
                game.wait(game.field_control,key+' whiteout recovery',3000,A)
                require(game.map_is(key) and game.tile()==point,key+' whiteout changed Center')
                checks.append(dict(case='center', map=key, stairs='both directions', pc='native console',
                                   nurse='healed', save='native FLASH1M', whiteout='native callback', result='pass'))
                game.warp(upper,7,5)
                gba.step(40)
                checks.append(cold_pair(game, private, ids, out, upper+'-center', upper,
                                        objects=tuple(enumerate(counters, 1))))
            finally:
                gba.close()
        require(not upper_floors,'An upstairs floor was not paired with a Center')
    sinnoh_contact_sheets(out,frames)
    return dict(checks=checks,header_count=len(linked),center_count=len(centers),fly_count=len(runtime['fly']),linked_banks=banks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', required=True, type=Path)
    parser.add_argument('--m3-bundle', type=Path)
    parser.add_argument('--m43-bundle', type=Path)
    parser.add_argument('--m42-bundle', type=Path)
    parser.add_argument('--m41-bundle', type=Path)
    parser.add_argument('--mainland-only', action='store_true', help='run linked world and services without old ROMs')
    parser.add_argument('--archives-only', action='store_true', help='run historical FLASH1M upgrades only')
    parser.add_argument('--m44a-bundle', type=Path, help='archived M4.4a cartridge for Gym and Center upgrades')
    parser.add_argument('--m44a-eterna-save', type=Path, help='optional M4.4a Eterna (9,10) FLASH1M fixture')
    parser.add_argument('--story-only', action='store_true', help='run Galactic, lakes, Distortion/Giratina and League release probes')
    parser.add_argument('--gyms-only', action='store_true', help='run Gym, puzzle and Barry release probes')
    parser.add_argument('--d022-only', action='store_true', help='run labelled pickup transaction checkpoints only')
    parser.add_argument('--fidelity', choices=('all', 'terrain', 'seams', 'animation', 'battery'),
                        help='run the release physical surface and connected bank probes')
    parser.add_argument('--captures', type=Path, default=Path('/tmp/m44c-captures'))
    args = parser.parse_args()
    archives = {profile: bundle for profile, bundle in (
        ('m3', args.m3_bundle), ('m4.1', args.m41_bundle), ('m4.2', args.m42_bundle), ('m4.3c', args.m43_bundle),
    ) if bundle is not None}
    if args.archives_only and not (archives or args.m44a_bundle):
        parser.error('historical verification needs at least one source bundle')
    if not any((args.story_only, args.d022_only, args.gyms_only, args.fidelity, args.mainland_only,
                args.archives_only)) and not {'m3', 'm4.3c'} <= archives.keys():
        parser.error('full mainland verification requires --m3-bundle and --m43-bundle')
    rom, rom_sha = release_rom(args.bundle)
    out = args.captures.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ids = symbols(rom) | elf_symbols(rom.with_suffix('.elf').read_bytes(), {'gPokemonStoragePtr'})
    require(ids['sinnoh_pier_retired'], 'Expected an M4 shoreline retirement bundle')
    viewports = linked_viewports(rom)
    metadata = json.loads((args.bundle / 'receipt.json').read_text())
    runtime = metadata['conversion']['m4_sinnoh_runtime']
    ids.update(elf_symbols(rom.with_suffix('.elf').read_bytes(), {
        'HorizonM3_Text_Frontier', 'sSinnohGifts', 'gBagPockets', 'HorizonSinnoh_GiftReceivedText', 'HorizonSinnoh_GiftDoneText',
        'HorizonSinnoh_GiftFullText', 'HorizonSinnoh_GiftLockedText'}))
    ids.update({key: row['packed_id'] for key, row in runtime['maps'].items()})
    ids.update(elf_symbols(rom.with_suffix('.elf').read_bytes(), {'sCurrentStartMenuActions','sNumStartMenuActions','sStartMenuCursorPos','sFlyMap','CB_HandleFlyMapInput','Task_HandleYesNoInput','Task_PCMainMenu'}))
    elf_data=rom.with_suffix('.elf').read_bytes()
    ids.update(elf_symbols(elf_data, {'gFieldCamera', 'sFieldCameraOffset', 'gTotalCameraPixelOffsetX',
                                      'gTotalCameraPixelOffsetY', 'sSaveSlotLayout', 'gSprites'}))
    if b'HorizonSinnoh_GateRefusalText\0' in elf_data:
        ids.update(elf_symbols(elf_data,{'HorizonSinnoh_GateRefusalText'}))
    if args.fidelity:
        from gba_m4_sinnoh_fidelity import verify
        ids.update(elf_symbols(elf_data, {'gWeather', 'TilesetAnim_General', 'sPrimaryTilesetAnimCallback',
                                          'UpdateSnowflakeSprite', 'sTilesetDMA3TransferBuffer',
                                          'gPlttBufferFaded', 'gTimeBlend'}))
        checks = fresh_process(verify, rom, ids, runtime, out, args.fidelity)
        print(f'{len(checks)} Sinnoh {args.fidelity} release checks passed', flush=True)
        return
    if args.story_only:
        from gba_m4_sinnoh_campaign_verify import verify
        extra={'gText_BoxFull','gSpecialVar_0x8005','gPartiesCount','gBattleTypeFlags','gPartnerTrainerId','gBattle_BG0_Y','Task_Hof_DisplayPlayer','Task_CreditsTheEnd6','CB2_DoHallOfFameScreen'}
        ids.update(elf_symbols(rom.with_suffix('.elf').read_bytes(),extra))
        checks=fresh_process(verify,rom,ids,runtime,out)
        print(f'{len(checks)} Galactic/Distortion/League release checks passed',flush=True)
        return
    if args.gyms_only:
        from gba_m4_sinnoh_gyms_verify import verify
        extra={'sSinnohGymTMs','HorizonSinnoh_GymLockedText'} | {'HorizonSinnoh_'+s+'Text' for s in (
            'MineRoark','ContestFantina','Flint','LighthouseVolkner',
            *('Leader'+g['name']+'Badge' for g in runtime['gym_registry']['gyms']))}
        ids.update(elf_symbols(rom.with_suffix('.elf').read_bytes(),extra))
        checks=fresh_process(verify,rom,ids,runtime,out)
        print(f'{len(checks)} Gym and Barry release checks passed',flush=True)
        return
    if args.d022_only:
        checks = fresh_process(verify_d022_release, rom, ids, runtime, out)
        (out / 'd022-verification.json').write_text(json.dumps(
            dict(scope='D022 pickup transaction checkpoints; complete campaign probes use --story-only',
                 rom_sha256=rom_sha, checks=checks), indent=2) + '\n')
        print(f'{len(checks)} D022 release pickup and cold Continue checks passed', flush=True)
        return
    mainland = None if args.archives_only else fresh_process(verify_mainland, rom, ids, runtime, out)
    if args.mainland_only:
        (out/'verification.json').write_text(json.dumps(dict(rom_sha256=rom_sha, upgraded_viewports=viewports,
                                                             mainland=mainland), indent=2)+'\n')
        print(f'{len(mainland["checks"])} Sinnoh mainland release checks passed', flush=True)
        return
    results = []

    def publish_archive_receipt():
        (out/'verification.json').write_text(json.dumps(
            dict(rom_sha256=rom_sha, checks=results, upgraded_viewports=viewports, mainland=mainland), indent=2)+'\n')

    for profile, bundle in archives.items():
        source = bundle / ROM_NAME
        metadata = json.loads((bundle / 'receipt.json').read_text())
        require(digest(source) == LEGACY_ROMS[profile]
                and digest(source.with_suffix('.elf')) == metadata['sha256'][source.with_suffix('.elf').name],
                f'{profile} bundle does not match the frozen release')
        old_sizes,new_sizes=legacy_dimensions(source),legacy_dimensions(rom)
        require([i for i,(old,new) in enumerate(zip(old_sizes,new_sizes)) if old!=new]==[0x0B,0x0C],
                f'{profile} a legacy layout outside Sandgem Center changed dimensions')
        scenarios = ('shore', 'root', 'twinleaf', 'surf', 'sandgem-1f', 'sandgem-2f')
        if profile == 'm4.3c':
            scenarios += ('fallarbor',)
        cases = [(scenario, JOHTO, 'complete', True) for scenario in scenarios]
        cases += [
            ('shore', KANTO, 'complete', True), ('root', KANTO, 'complete', False),
            ('surf', KANTO, 'complete', True),
            ('twinleaf', KANTO, 'unplayed', False), ('twinleaf-1f', KANTO, 'barry', False),
            ('twinleaf-1f', JOHTO, 'delivered', False), ('twinleaf', JOHTO, 'chosen', False),
            ('cached-shore-return', JOHTO, 'complete', True),
        ]
        for scenario, home, stage, discover in cases:
            before = fresh_process(archive, source, profile, scenario, out, home=home, stage=stage, discover=discover)
            with tempfile.TemporaryDirectory(prefix='horizon-sinnoh-replay-') as tmp:
                private = Path(tmp) / ROM_NAME
                shutil.copyfile(rom, private)
                battery = private.with_suffix('.sav')
                shutil.copyfile(out / before['battery_file'], battery)
                first = fresh_process(replay, private, ids, profile, scenario, before, 1, out)
                flash = battery.read_bytes()[:FLASH_BYTES]
                second = fresh_process(replay, private, ids, profile, scenario, before, 2, out)
                require(battery.read_bytes()[:FLASH_BYTES] == flash, 'Read-only Continue changed FLASH1M')
                require(len({before['pid'], first['pid'], second['pid']}) == 3, 'Expected three mGBA processes')
            results.append(dict(source=before, first=first, second=second))
            print(f'{profile} {before["case"]} passed two cold Continues', flush=True)
        publish_archive_receipt()
    if args.m44a_bundle:
        from gba_m4_sinnoh_battery import legacy_m44a
        results.extend(legacy_m44a(rom, ids, args.m44a_bundle, args.m44a_eterna_save, out))
        publish_archive_receipt()
    if {'m3', 'm4.3c'} <= archives.keys():
        contact_sheet(out)
    print(f'{len(results)} historical FLASH1M cases passed two cold Continues each', flush=True)


if __name__ == '__main__':
    main()
