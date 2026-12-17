#!/usr/bin/env python3
"""Release-ROM Kanto campaign checks and original-FireRed comparison sheets.

Runs actual field, input, Start-menu Save and cold Continue in libmGBA. Fixtures
only skip training and position the player; they do not substitute map geometry,
collision, scripts, animation callbacks or the engine's Continue implementation.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import ctypes
from hashlib import sha256
import json
from multiprocessing import get_context
import os
from pathlib import Path
from random import SystemRandom
import shutil
import struct
import tempfile

from PIL import Image, ImageDraw
from ds_to_gba.frlg_runtime import GENERAL, SECONDARY
from ds_to_gba.kanto_m4 import ledger
from ds_to_gba.johto import constant
from gba_m2a_verify import SETVAR
from gba_m2b_verify import SECURE_OFFSET, unpack_mon
from gba_m3_verify import (A, B, JOHTO, KANTO, PROFESSORS, SINNOH, UP, DOWN, LEFT, RIGHT, Game, START,
                           HubGame, M3_MAP_IDS, M3_SYMBOLS, elf_symbols, region_offset)
from gba_save_restart_test import FLASH_BYTES, HZSV_OFFSET, flash_hzsv
from gba_m4_hoenn_verify import HoennGame, MGBA, ROM_NAME, SINNOH_SHORE_MIGRATED, release_rom, require, symbols_for_rom
from gba_m4_johto_verify import JohtoTravelGame, johto_symbols

# Suppress libmGBA's per-DMA debug trace; verification uses explicit state checks.
_LOG_CALLBACK = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p)(lambda *_: None)
class _Logger(ctypes.Structure):
    _fields_ = [('log', ctypes.c_void_p), ('filter', ctypes.c_void_p)]
_LOGGER = _Logger(ctypes.cast(_LOG_CALLBACK, ctypes.c_void_p).value, None)
_lib = ctypes.CDLL('libmgba.so.0.10')
_lib.mLogSetDefaultLogger.argtypes = [ctypes.c_void_p]
_lib.mLogSetDefaultLogger.restype = None
_lib.mLogSetDefaultLogger(ctypes.byref(_LOGGER))

CENTERS = ('ViridianCity', 'PewterCity', 'CeruleanCity', 'VermilionCity', 'LavenderTown',
           'CeladonCity', 'FuchsiaCity', 'SaffronCity', 'CinnabarIsland', 'Route4', 'Route10')
LOBBIES = {
    'Saffron-station-interior': 'MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F',
    'Vermilion-harbor-gate': 'MAP_KANTO_VERMILION_CITY_HARBOR_GATE',
    'Lavender-radio-interior': 'MAP_KANTO_LAVENDER_TOWN_RADIO_TOWER_1F',
}
ARCHIVES = Path('/tmp/m43b-archives')
M43B_ROM_SHA256 = 'b24d8208334268a6985e1c81da34bf4fb259faa914866e337c5495238eaf7f5d'
GUEST_ARCHIVE_ROM = {
    'm3-johto-guest': 'd5f321c2c0fe70637eb7a9c9c9bb291ba82e7caaf7bfa991d655b8edbdfa9a98',
    'm4.2-johto-guest': '8a41f24498a431108769250ba4636610c43378d86f7a319ff86220a70abe6f1d',
}
SEAFOAM = 'MAP_SEAFOAM_ISLANDS_'
INDIGO_GATEHOUSE = 'MAP_JOHTO_VICTORY_ROAD_GATEHOUSE'
MT_SILVER = 'MAP_JOHTO_MT_SILVER_SUMMIT'
DIRECTIONS = {DOWN: 1, UP: 2, LEFT: 3, RIGHT: 4}
OPPOSITE = {DOWN: UP, UP: DOWN, LEFT: RIGHT, RIGHT: LEFT}
ON_FOOT, ACRO_BIKE, SURFING = 1, 4, 8
VRAM, BG_PALETTE = 0x06000000, 0x05000000
ANIMATION_CALLBACKS = {'InitKantoGeneral'} | {'InitKanto' + bank.removeprefix('gTileset_') for bank in SECONDARY}


def frame_buffer(gba):
    pixels = (ctypes.c_uint32 * (240 * 160))()
    address = ctypes.c_void_p.from_address(gba.core + 4912).value
    ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t)(address)(gba.core, pixels, 240)
    return lambda: Image.frombytes('RGB', (240, 160), bytes(pixels), 'raw', 'RGBX')


def capture(screenshot, out, name):
    shot = screenshot()
    require(shot.getbbox() is not None, name + ' produced an empty video frame')
    shot.save(out / (name + '.png'))
    shot.resize((720, 480), Image.Resampling.NEAREST).save(out / (name + '-3x.png'))
    return shot


def campaign_contact_sheet(out):
    panels = (
        ('Pallet shoreline', 'Pallet-retired-pier-shoreline'),
        ('Vermilion Harbor', 'Vermilion-harbor-gate'),
        ('S.S. Aqua', 'Vermilion-S-S-Aqua'),
        ('Saffron station', 'Saffron-station-interior'),
        ('Lavender Radio', 'Lavender-radio-interior'),
        ('Cerulean Cave', 'Cerulean-Cave-Guard'),
        ('Seafoam Waterfall', 'waterfall-animation-first'),
        ('Blaine at Seafoam', 'Blaine-Seafoam-B4F'),
        ('Mt. Silver cliff', 'Mt-Silver-RockClimb'),
        ('Red at the summit', 'Mt-Silver-Red'),
        ('Snorlax asleep', 'Snorlax-asleep'),
        ('Snorlax defeated', 'Snorlax-defeated'),
    )
    columns = 4
    sheet = Image.new('RGB', (240 * columns, 180 * (len(panels) // columns)), '#171717')
    draw = ImageDraw.Draw(sheet)
    for index, (label, name) in enumerate(panels):
        x, y = 240 * (index % columns), 180 * (index // columns)
        with Image.open(out / (name + '.png')) as frame:
            sheet.paste(frame, (x, y + 20))
        draw.text((x + 4, y + 4), label, fill='white')
    sheet.save(out / 'campaign-contact-sheet.png')


def comparison_sheets(out, comparisons):
    require(len(comparisons) == 41, f'Expected 41 indexed comparisons, got {len(comparisons)}')
    for number, start in enumerate(range(0, len(comparisons), 9), 1):
        sheet = Image.new('RGB', (1440, 540), '#171717')
        for index, row in enumerate(comparisons[start:start + 9]):
            with Image.open(out / row['pair_native']) as pair:
                sheet.paste(pair, (480 * (index % 3), 180 * (index // 3)))
        sheet.save(out / f'review-{number}.png')


def blind_batch(out, comparisons):
    landmark_files = (
        'PalletTown', 'ViridianCity', 'PewterCity', 'PewterCity_Gym', 'ViridianForest',
        'MtMoon_1F', 'CeruleanCity', 'VermilionCity', 'SSAnne_Exterior', 'RockTunnel_1F',
        'LavenderTown', 'CeladonCity', 'RocketHideout_B4F', 'SaffronCity', 'SilphCo_1F',
        'FuchsiaCity', 'CinnabarIsland', 'SeafoamIslands_1F',
    )
    selected = [row for row in comparisons if row['original'] in {name + '.png' for name in landmark_files}]
    require(len(selected) == len(landmark_files), 'Blind review is missing a landmark')
    SystemRandom().shuffle(selected)
    batch = out / 'blind-batch'
    batch.mkdir(exist_ok=True)
    answer_key = {}
    for index, row in enumerate(selected, 1):
        filename = f'blind_{index:02}.png'
        with Image.open(out / row['pair_native']) as pair:
            pair.crop((240, 20, 480, 180)).save(batch / filename)
        answer_key[filename] = {key: row[key] for key in ('map', 'original', 'candidate_position')}
    (out / 'blind-key.json').write_text(json.dumps(answer_key, indent=2) + '\n')


def symbols(rom):
    result = johto_symbols(rom, extra={
        'CB2_WhiteOut', 'gRngValue', 'gMapGroups', 'OBJ_EVENT_GFX_LINK_RECEPTIONIST',
        'PokemonCenter_1F_FRLG_Layout', 'PokemonCenter_2F_FRLG_Layout',
        'HorizonKanto_SnorlaxAfterBattle', 'HorizonKanto_Poster', 'HorizonKanto_SurgeSwitch',
        'HorizonKanto_MachinePart', 'HorizonKanto_Text_MentorGuest', 'HorizonKanto_Text_OakSilver',
        'HorizonKanto_Text_BorderRefusal', 'HorizonKanto_Text_TrainClosed',
        'HorizonKanto_Text_SilphHoldouts', 'HorizonKanto_Text_SilphNeutral', 'HorizonKanto_Text_RadioRetreat',
        'gBagPosition', 'CB2_BagMenuRun',
        'sPrimaryTilesetAnimCounter', 'sSecondaryTilesetAnimCounter',
        'sPrimaryTilesetAnimCounterMax', 'sSecondaryTilesetAnimCounterMax',
        'CableClub_OnResume', 'gPaletteFade', 'SPECIAL_ForcePlayerOntoBike',

    } | ANIMATION_CALLBACKS)
    result.update({key: int(row['base_hex'], 16) for row in ledger()['maps']
                   for key in ['MAP_' + constant(row['name'])]})
    # Source spelling SSAnne is SSANNE in native constants.
    result['MAP_SSANNE_EXTERIOR'] = 0x2304
    result.update(MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F=0x4F00,
                  MAP_KANTO_VERMILION_CITY_HARBOR_GATE=0x4F02, MAP_KANTO_LAVENDER_TOWN_RADIO_TOWER_1F=0x4F03,
                  MAP_KANTO_ROUTE28_LINK=0x4F04, MAP_JOHTO_MT_SILVER_SUMMIT=0x4B7E)
    return result


class KantoGame(JohtoTravelGame):
    def field_state(self):
        avatar = self.gba.read(self.symbols['gPlayerAvatar'], 7)
        player = self.gba.read(self.symbols['gObjectEvents'] + avatar[5] * 36, 36)
        return dict(map_id=(self.location()[0] << 8) | self.location()[1],
                    position=self.tile(), object_position=tuple(v - 7 for v in struct.unpack_from('<hh', player, 16)),
                    facing=player[24] & 15, elevation=player[11] & 15,
                    mode=avatar[0] & 0x1F, settled=not (avatar[0] & 0x40 or avatar[3] or avatar[6]))

    def assert_field_state(self, label, key, point, facing, elevation, mode=ON_FOOT):
        expected = dict(map_id=self.symbols[key], position=point, object_position=point, facing=DIRECTIONS[facing],
                        elevation=elevation, mode=mode, settled=True)
        actual = self.field_state()
        require(actual == expected, f'{label}: got {actual}, expected {expected}')
        return actual

    def face_for_step(self, key):
        # A facing change on foot plays a turn in place before walking. Stage
        # that turn separately so the measured press starts already facing.
        start = self.tile()
        if self.field_state()['facing'] != DIRECTIONS[key]:
            self.gba.step(1, key)
            self.gba.step(12)
        require(self.tile() == start and self.field_state()['facing'] == DIRECTIONS[key],
                f'Could not stage facing at {start}')

    def single_step(self, checks, label, direction, key, point, elevation, *, facing=None, mode=ON_FOOT):
        self.wait(lambda: self.field_control() and self.field_state()['settled'], label + ' approach', 180)
        self.face_for_step(direction)
        before = self.field_state()
        self.gba.press(direction, 2)
        self.gba.step(32)
        self.wait(lambda: self.field_control() and self.field_state()['settled'], label, 900)
        after = self.assert_field_state(label, key, point, facing or direction, elevation, mode)
        checks.append(dict(case=label, result='pass', input=direction, pressed_frames=2,
                           before=before, after=after))

    def continue_field(self, screenshot, out, label):
        state = Game.continue_game(self)
        # A map can release its lock while still fading in. Wait only for
        # the video fade and send no input before recording the field.
        self.wait(lambda: not self.read('gPaletteFade', 8, 15) & 0x80,
                  label + ' field fade', 180)
        first = screenshot()
        require(first.getbbox() is not None, label + ' no visible field after Continue')
        player = self.field_state()
        require(player['position'] == player['object_position'] == state['position'],
                f'{label} saved camera and player disagree before input: {player}')
        first.save(out / (label + '.png'))
        return state, sha256(first.tobytes()).hexdigest()

    def require_resume_hook(self, key):
        scripts = self.gba.read32(self.gba.core, self.compiled_header(key) + 8)
        for offset in range(0, 40, 5):
            kind, script = struct.unpack('<BI', self.gba.read(scripts + offset, 5))
            if kind == 5:
                require(script == self.symbols['CableClub_OnResume'], key + ' has the wrong OnResume script')
                return
            if kind == 0:
                break
        raise ValueError(key + ' missing MAP_SCRIPT_ON_RESUME')

    def grant_campaign_badges(self, region, count):
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + region_offset(region), bytes([(1 << count) - 1]))

    def campaign_flag(self, region, bit, enabled):
        block, _ = self.blocks()
        offset = region_offset(region) + 4 + bit // 8
        value = self.record()[offset]
        mask = 1 << (bit % 8)
        self.write(block + HZSV_OFFSET + offset, bytes([value | mask if enabled else value & ~mask]))

    def campaign_portal(self, source, destination, *, blocked=False):
        warp = next(w for w, selected in self.compiled_warps(source) if selected == self.symbols[destination])
        self.portal(source, warp, destination, blocked=blocked)

    def campaign_bag_full(self):
        _, block2 = self.blocks()
        slots, packed = struct.unpack('<IH', self.gba.read(self.symbols['gBagPockets'], 6))
        capacity = packed & 0x3FF
        original = self.gba.read(slots, capacity * 4)
        key = self.gba.read16(self.gba.core, block2 + 0x44)
        self.write(slots, struct.pack('<HH', 28, key ^ 1) * capacity)
        return slots, original

    def campaign_duplicate_gift(self, name, receipt):
        self.campaign_flag(KANTO, receipt, False)
        candy = self.item_count(0, 102)
        bag, original = self.campaign_bag_full()
        self.gba.press(A)
        self.wait(self.field_control, name + ' duplicate with a full bag', 1800, A)
        require(not self.flag(KANTO, receipt), name + ' consumed the receipt with a full bag')
        self.write(bag, original)
        for _ in range(2):
            self.gba.press(A)
            self.wait(self.field_control, name + ' duplicate after freeing space', 1800, A)
            require(self.flag(KANTO, receipt) and self.item_count(0, 102) == candy + 1,
                    name + ' duplicate did not give exactly one Rare Candy')

    def campaign_actor(self, entry):
        name, x, y = entry['map'], entry['x'], entry['y']
        for dx, dy, facing in ((0, 1, UP), (0, -1, DOWN), (1, 0, LEFT), (-1, 0, RIGHT)):
            self.warp(name, x + dx, y + dy)
            tile = self.rom_map_entry((x + dx, y + dy))
            elevation = self.rom_map_entry((x, y)) >> 12
            if tile & 0xC00 or self.attribute((x + dx, y + dy)) & 0x300 == 0x200:
                continue
            if elevation not in (0, 15) and tile >> 12 not in (0, 15, elevation):
                continue
            self.gba.press(facing, 8)
            if self.tile() == (x + dx, y + dy):
                return
        raise ValueError(f"No usable approach to {entry}")

    def campaign_interact(self, spot, label):
        self.at(spot)
        self.gba.press(A)
        self.wait(self.field_control, label + ' dialogue and return', 1800, A)

    def prepare_campaign_party(self):
        # Reset PP and HP of the already-trained fixture before each fight.
        # The battle and its rewards still execute the release code.
        self.write(self.symbols['gParties'], self.campaign_party)
        _, block2 = self.blocks()
        self.write(block2 + 0x14, struct.pack('<H', 2 | (1 << 9) | (1 << 10)))

    def campaign_battle(self, actor, intro=None):
        self.prepare_campaign_party()
        self.campaign_actor(actor)
        self.win_campaign_battle(actor['script'], intro)

    def win_campaign_battle(self, label, intro=None):
        self.gba.press(A)
        if intro:
            self.wait(lambda: self.message_is(intro), label + ' introduction', 1200)
        self.wait(lambda: self.callback('CB2_InitBattle'), label + ' battle', 1800, A)
        self.wait(self.field_control, label + ' victory and return', 15000, A)
        require(self.read('gBattleOutcome', 8) == 1, label + ' did not end in victory')

    def campaign_blackout(self, actor):
        self.prepare_campaign_party()
        self.campaign_actor(actor)
        self.write(self.symbols['gParties'] + 86, struct.pack('<7H', *([1] * 7)))
        self.gba.press(A)
        self.wait(lambda: self.callback('CB2_InitBattle'), actor['script'] + ' loss battle', 1800, A)
        self.wait(self.field_control, actor['script'] + ' blackout and return', 15000, A)
        require(self.read('gBattleOutcome', 8) == 2, actor['script'] + ' did not end in a loss')

    def campaign_trade(self, label):
        self.gba.press(A)
        self.wait(lambda: self.task('Task_HandleYesNoInput') is not None, label + ' offer', 1200, A)
        self.gba.step(12)
        self.gba.press(A)
        self.wait(self.field_control, label + ' completion', 1800, A)

    def compiled_header(self, key):
        group, index = divmod(self.symbols[key], 256)
        read32 = self.gba.read32
        core = self.gba.core
        group_table = read32(core, self.symbols['gMapGroups'] + 4 * group)
        return read32(core, group_table + 4 * index)

    def compiled_warps(self, key):
        events = self.gba.read32(self.gba.core, self.compiled_header(key) + 4)
        count = self.gba.read(events + 1, 1)[0]
        warps = self.gba.read32(self.gba.core, events + 8)
        return [(dict(x=x, y=y), (group << 8) | number)
                for x, y, number, group in struct.iter_unpack('<hh2xBB', self.gba.read(warps, 8 * count))]

    def center_stairs(self, key, runtime, screenshot, out):
        upstairs = key.removesuffix('_1F') + '_2F'
        for room, floor in ((key, 1), (upstairs, 2)):
            header = self.compiled_header(room)
            layout = self.gba.read32(self.gba.core, header)
            require(layout == self.symbols[f'PokemonCenter_{floor}F_FRLG_Layout'],
                    f'{room} compiled layout disagrees with declared floor')

        ascent = next(w for w in runtime[key]['warp_events'] if w['dest_map'] == upstairs)
        descent = next(w for w in runtime[upstairs]['warp_events'] if w['dest_map'] == key)
        self.portal(key, ascent, upstairs)
        require(self.attribute((1, 6)) & 255 == 0x6B, upstairs + ' has the wrong stair behavior')
        self.warp(upstairs, 7, 4)
        self.gba.step(100)
        events = self.gba.read32(self.gba.core, self.compiled_header(upstairs) + 4)
        count = self.gba.read(events, 1)[0]
        objects = self.gba.read32(self.gba.core, events + 4)
        attendants = set()
        for offset in range(0, count * 24, 24):
            template = self.gba.read(objects + offset, 9)
            gfx, x, y, level = struct.unpack_from('<HxhhB', template, 1)
            if gfx != self.symbols['OBJ_EVENT_GFX_LINK_RECEPTIONIST']:
                continue
            attendants.add((x, y, level))
            require(self.object_tile(template[0]) == (x, y), upstairs + ' missing live attendant')
            require(self.rom_map_entry((x, y)) & 0xFC00 == 0x3000 and
                    self.rom_map_entry((x, y + 1)) & 0xC00 and self.attribute((x, y + 1)) & 255 == 0x80,
                    upstairs + ' attendant is outside the counter')
        require(attendants == {(2, 2, 3), (6, 2, 3), (10, 2, 3)}, upstairs + ' attendant placement')
        if 'LAVENDER' in key:
            capture(screenshot, out, 'LavenderTown-center-2f')
        self.portal(upstairs, descent, key)
        require(self.attribute((1, 6)) & 255 == 0x6A, key + ' has the wrong stair behavior')

    def object_tile(self, local_id):
        objects = self.gba.read(self.symbols['gObjectEvents'], 16 * 36)
        for offset in range(0, len(objects), 36):
            if objects[offset] & 1 and objects[offset + 8] == local_id:
                x, y = struct.unpack_from('<hh', objects, offset + 16)
                return x - 7, y - 7
        return None

    def authorize_strength(self):
        block, _ = self.blocks()
        badge = region_offset(KANTO)
        self.write(block + HZSV_OFFSET + badge, bytes([self.record()[badge] | 8]))
        # HZSV v3's global field action mask. The A-button script still has to
        # check both receipts, ask permission and execute its native animation.
        self.write(block + HZSV_OFFSET + 404, bytes([self.record()[404] | 8]))

    def use_strength(self):
        self.gba.press(A)
        self.wait(lambda: self.task('Task_HandleYesNoInput') is not None, 'Strength offer', 1200, A)
        self.gba.step(12)
        self.gba.press(A)
        self.wait(self.field_control, 'native Strength activation', 1800, A)

    def repel_warp(self, map_name, x, y):
        self.warp(map_name, x, y, struct.pack('<BHH', SETVAR, 0x4021, 250))

    def walk_boulder_route(self, route):
        directions = {'U': UP, 'D': DOWN, 'L': LEFT, 'R': RIGHT}
        for direction in route:
            start = self.tile()
            # The boulder moves first while the player walks in place. Hold
            # the direction until the player steps into the vacated tile.
            for _ in range(120):
                self.gba.step(keys=directions[direction])
                if self.tile() != start:
                    break
            else:
                raise ValueError(f'Seafoam walk stalled at {start} facing {direction}')
            self.gba.step(30)
            self.wait(self.field_control, 'finish Seafoam push or step', 180)

    def surf_from_shore(self, shore, arrival):
        require(all(57 not in unpack_mon(self.party(slot))[-1] for slot in range(6)),
                'Surf fixture must demonstrate authorization without a party Surf move')
        self.start_fixture(b'\x05' + struct.pack('<I', self.symbols['HorizonM4_Surf']))
        self.wait(self.field_control, 'Surf acquisition checkpoint', 1800, A)
        self.at(shore)
        self.gba.press(A)
        self.gba.step(20)
        self.wait(lambda: self.field_control() and self.read('gPlayerAvatar', 8) & 8,
                  'A-button native Surf interaction and confirmation', 2400, A)
        require(self.tile() == arrival, 'A-button Surf did not launch from shore')

    def save_game(self, menu_steps, keys=START):
        expected = self.read('gSaveCounter') + 1
        self.wait(lambda: self.task('Task_ShowStartMenu') is not None, 'Start menu', 1800, keys)
        self.gba.step(4)
        for _ in range(menu_steps):
            self.gba.press(DOWN)
        self.gba.press(A)
        self.wait(lambda: self.read('sSaveDialogCallback') != 0, 'save confirmation', 120)
        _, block2 = self.blocks()
        player = self.gba.read(block2, 8).split(b'\xff', 1)[0]
        template = self.gba.read(self.symbols['gText_PlayerSavedGame'], 64).split(b'\xff', 1)[0]
        success = player + template[2:] + b'\xff'
        self.wait(lambda: self.gba.read(self.symbols['gStringVar4'], len(success)) == success,
                  'native save success', 1800, A)
        require(self.read('gSaveCounter') == expected, 'Save did not increment the counter exactly once')
        return self.snapshot()

    def attribute(self, point):
        block = self.rom_map_entry(point)
        layout = self.read('gMapHeader')
        tileset = self.gba.read32(self.gba.core, layout + (16 if block & 1023 < 512 else 20))
        attributes = self.gba.read32(self.gba.core, tileset + 16)
        return self.gba.read16(self.gba.core, attributes + 2 * (block & 511))

    def portal(self, source, warp, destination, *, blocked=False):
        self.warp(source, warp['x'], warp['y'])
        behavior = self.attribute((warp['x'], warp['y'])) & 255
        # A wide native aperture can have arrival-only warp indices on its
        # ordinary floor. Walk through its adjacent functional exit cell.
        if behavior == 0:
            candidates = [(warp['x'] + dx, warp['y'] + dy) for distance in (1, 2)
                          for dx, dy in ((distance, 0), (-distance, 0), (0, distance), (0, -distance))]
            layout = self.read('gMapHeader')
            width = self.gba.read32(self.gba.core, layout)
            height = self.gba.read32(self.gba.core, layout + 4)
            point = next(((x, y) for x, y in candidates if 0 <= x < width and 0 <= y < height
                          and 0x60 <= self.attribute((x, y)) & 255 <= 0x6F
                          and not self.rom_map_entry((x, y)) & 0xC00), None)
            require(point is not None, source + ' has no functional aperture beside arrival warp')
            warp = dict(warp, x=point[0], y=point[1])
            behavior = self.attribute(point) & 255
        dx, dy, key = {0x65: (0, -1, DOWN), 0x64: (0, 1, UP),
                       0x63: (1, 0, LEFT), 0x62: (-1, 0, RIGHT)}.get(behavior, (0, 1, UP))
        approaches = [(dx, dy, key)]
        if behavior not in (0x62, 0x63, 0x64, 0x65):
            approaches += [(0, -1, DOWN), (-1, 0, RIGHT), (1, 0, LEFT)]
        layout = self.read('gMapHeader')
        width = self.gba.read32(self.gba.core, layout)
        height = self.gba.read32(self.gba.core, layout + 4)
        for dx, dy, key in approaches:
            start = warp['x'] + dx, warp['y'] + dy
            if not (0 <= start[0] < width and 0 <= start[1] < height) or self.rom_map_entry(start) & 0xC00:
                continue
            self.warp(source, *start)
            self.gba.step(70)
            self.gba.step(45, key)
            for frame in range(600):
                if blocked and self.message_is('HorizonKanto_Text_BorderRefusal'):
                    self.wait(self.field_control, source + ' refusal to finish', 900, A)
                    require(self.map_is(source), source + ' gate still warped the player')
                    return
                if self.map_is(destination) and self.field_control():
                    require(not blocked, source + ' unexpectedly let the player through')
                    self.gba.step(60)
                    print(source + ' -> ' + destination + ' PASS', flush=True)
                    return
                if frame > 60 and self.map_is(source) and self.field_control():
                    break
                self.gba.step()
        raise ValueError('No native input aperture from ' + source + ' to ' + destination)

    def captain_foot_route(self, registry, checks):
        path = ('MAP_VERMILION_CITY', 'MAP_KANTO_VERMILION_CITY_HARBOR_GATE',
                'MAP_SSANNE_EXTERIOR', 'MAP_SSANNE_1F_CORRIDOR', 'MAP_SSANNE_2F_CORRIDOR')
        require(not self.flag(self.record()[12], 248), 'Captain probe already has a Travel Pass')
        for source, target in zip(path, path[1:]):
            self.campaign_portal(source, target)
        self.warp(path[-1], 30, 3)
        self.walk_opening('U')
        require(self.tile() == (30, 2), 'Captain stair has no step-on approach')
        self.gba.step(45, RIGHT)
        self.wait(lambda: self.map_is('MAP_SSANNE_CAPTAINS_OFFICE') and self.field_control(),
                  'right-facing captain stair', 1200)
        self.campaign_actor(registry['actors']['Cut'])
        self.gba.press(A)
        self.wait(self.field_control, 'Captain Cut handoff before ferry unlock', 1800, A)
        require(self.flag(KANTO, registry['flags']['GIFT_BASE']), 'Captain did not grant Cut')
        checks.append(dict(case='aqua-captain-on-foot-before-ferry-unlock', result='pass'))

    def input_probes(self, registry, checks):
        ship = 'MAP_SSANNE_EXTERIOR'
        self.warp(ship, 32, 11)
        self.gba.step(80)
        self.single_step(checks, 'aqua-gangway-single-input', DOWN, ship, (32, 12), 3)
        self.warp(ship, 32, 13)
        self.gba.step(80)
        self.single_step(checks, 'aqua-boarding-single-input', DOWN, 'MAP_SSANNE_1F_CORRIDOR', (19, 2), 3)
        self.ledge_probes(checks)
        self.warp('MAP_PALLET_TOWN', 8, 15)
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + 16 + 96, bytes([16]))  # Soul Badge authorizes Kanto Surf.
        for bit in (224, 225, 227, 228):
            offset = 16 + 96 + 4 + bit // 8
            self.write(block + HZSV_OFFSET + offset, bytes([self.record()[offset] | 1 << (bit % 8)]))
        shore = next(((x, y) for y in range(12, 19) for x in range(6, 10)
                      if not self.rom_map_entry((x, y)) & 0xC00 and self.rom_map_entry((x, y)) >> 12 == 3
                      and self.attribute((x, y)) & 0x300 != 0x200
                      and self.attribute((x, y + 1)) & 0x300 == 0x200), None)
        require(shore, 'Pallet has no native Surf shore')
        x, y = shore
        self.surf_from_shore(('MAP_PALLET_TOWN', x, y, DOWN), (x, y + 1))
        self.gba.step(32)
        after = self.assert_field_state('surf-embark', 'MAP_PALLET_TOWN', (x, y + 1), DOWN, 1, SURFING)
        checks.append(dict(case='surf-embark-a-button', result='pass', after=after))
        self.single_step(checks, 'surf-disembark-single-input', UP, 'MAP_PALLET_TOWN', shore, 3)
        for side, start, direction, hull in (
                ('south', (31, 18), UP, (31, 17)), ('west', (27, 16), RIGHT, (28, 16)),
                ('east', (37, 16), LEFT, (36, 16))):
            self.warp(ship, *start)
            self.surf_checkpoint()
            require(self.map_entry(hull) & 0xC00, f'Aqua {side} hull lacks solid terrain')
            self.single_step(checks, 'aqua-solid-hull-' + side, direction, ship, start, 1, mode=SURFING)

        for flag in ('POSTER', 'HIDEOUT', 'SILPH'):
            self.campaign_flag(KANTO, registry['flags'][flag], True)
        for floor, expected in ((1, 0), (2, 42), (3, 16), (4, 0)):
            map_key = f'MAP_ROCKET_HIDEOUT_B{floor}F'
            self.warp(map_key, 0, 0)
            layout = self.read('gMapHeader')
            width, height = struct.unpack('<II', self.gba.read(layout, 8))
            count = sum(0x54 <= (self.attribute((x, y)) & 255) <= 0x57
                        for y in range(height) for x in range(width))
            require(count == expected, map_key + ' spin tile inventory changed')
            checks.append(dict(case=map_key + '-spin-tile-inventory', result='pass', count=count))
        surfaces = (
            ('hideout-b2f-spin', 'MAP_ROCKET_HIDEOUT_B2F', (12, 6), DOWN, (12, 7), 0x54,
             'MAP_ROCKET_HIDEOUT_B2F', (13, 7), RIGHT, 3),
            ('hideout-b2f-spin-west', 'MAP_ROCKET_HIDEOUT_B2F', (2, 4), RIGHT, (3, 4), 0x55,
             'MAP_ROCKET_HIDEOUT_B2F', (1, 4), LEFT, 3),
            ('hideout-b2f-spin-north', 'MAP_ROCKET_HIDEOUT_B2F', (7, 8), UP, (7, 7), 0x56,
             'MAP_ROCKET_HIDEOUT_B2F', (7, 6), UP, 3),
            ('hideout-b2f-spin-south', 'MAP_ROCKET_HIDEOUT_B2F', (7, 9), RIGHT, (8, 9), 0x57,
             'MAP_ROCKET_HIDEOUT_B2F', (8, 11), DOWN, 3),
            ('hideout-b3f-spin', 'MAP_ROCKET_HIDEOUT_B3F', (7, 9), LEFT, (6, 9), 0x54,
             'MAP_ROCKET_HIDEOUT_B3F', (8, 9), RIGHT, 3),
            ('hideout-b3f-spin-west', 'MAP_ROCKET_HIDEOUT_B3F', (3, 9), RIGHT, (4, 9), 0x55,
             'MAP_ROCKET_HIDEOUT_B3F', (2, 9), LEFT, 3),
            ('hideout-b3f-spin-north', 'MAP_ROCKET_HIDEOUT_B3F', (10, 15), UP, (10, 14), 0x56,
             'MAP_ROCKET_HIDEOUT_B3F', (10, 13), UP, 3),
            ('hideout-b3f-spin-south', 'MAP_ROCKET_HIDEOUT_B3F', (6, 16), RIGHT, (7, 16), 0x57,
             'MAP_ROCKET_HIDEOUT_B3F', (7, 20), DOWN, 3),
            ('silph-teleport-pad', 'MAP_SILPH_CO_3F', (4, 5), DOWN, (4, 6), 0x67,
             'MAP_SILPH_CO_5F', (15, 7), DOWN, 0),
            ('sabrina-teleport-pad', 'MAP_SAFFRON_CITY_GYM', (18, 19), DOWN, (18, 20), 0x67,
             'MAP_SAFFRON_CITY_GYM', (28, 23), DOWN, 0),
        )
        for label, source, start, key, surface, behavior, dest, finish, facing, elevation in surfaces:
            self.warp(source, *start)
            self.gba.step(70)
            require(self.attribute(surface) & 255 == behavior and not self.rom_map_entry(start) & 0xC00,
                    label + ' fixture terrain changed')
            self.single_step(checks, label, key, dest, finish, elevation, facing=facing)

    def ledge_probes(self, checks):
        for label, key, behavior, dx, dy, forward, reverse in (
                ('south', 'MAP_ROUTE1', 0x3B, 0, 1, DOWN, UP),
                ('east', 'MAP_FUCHSIA_CITY', 0x38, 1, 0, RIGHT, LEFT),
                ('west', 'MAP_FUCHSIA_CITY', 0x39, -1, 0, LEFT, RIGHT)):
            self.warp(key, 0, 0)
            layout = self.read('gMapHeader')
            width, height = struct.unpack('<II', self.gba.read(layout, 8))
            for y in range(1, height - 1):
                for x in range(1, width - 1):
                    if self.attribute((x, y)) & 255 != behavior:
                        continue
                    approach, landing = (x - dx, y - dy), (x + dx, y + dy)
                    if all(self.rom_map_entry(point) & 0xFC00 == 0x3000
                           and not self.attribute(point) & 0x300 for point in (approach, landing)):
                        break
                else:
                    continue
                break
            else:
                raise ValueError(f'{key} has no open approach and landing for a {label} ledge')
            self.warp(key, *approach)
            self.gba.step(70)
            self.single_step(checks, f'ledge-{label}-jump', forward, key, landing, 3)
            self.single_step(checks, f'ledge-{label}-reverse-block', reverse, key, landing, 3)

    def barrier_probes(self, checks):
        self.train_starter()
        for label, source, local_id, target, approaches, action, badge in (
                ('vermilion-cut-tree', 'MAP_VERMILION_CITY', 7, (18, 23),
                 (((18, 22), DOWN), ((19, 23), LEFT)), 0, 1),
                ('rock-tunnel-rock-smash', 'MAP_ROCK_TUNNEL_B1F', 7, (42, 26),
                 (((41, 26), RIGHT), ((43, 26), LEFT)), 5, 0)):
            self.grant_campaign_badges(KANTO, 0)
            block, _ = self.blocks()
            self.write(block + HZSV_OFFSET + 404, bytes(2))
            start, key = approaches[0]
            self.repel_warp(source, *start)
            self.gba.step(70)
            require(self.object_tile(local_id) == target, label + ' object missing on entry')
            self.single_step(checks, label + '-unauthorized-block', key, source, start, 3)
            self.gba.press(A)
            self.gba.step(90)
            require(self.task('Task_HandleYesNoInput') is None and self.object_tile(local_id) == target,
                    label + ' offered the field action or removed the object without authorization')
            self.wait(self.field_control, label + ' unauthorized dialogue', 900, A)
            block, _ = self.blocks()
            self.write(block + HZSV_OFFSET + 404, struct.pack('<H', 1 << action))
            self.write(block + HZSV_OFFSET + region_offset(KANTO), bytes([1 << badge]))
            self.gba.press(A)
            self.wait(lambda: self.task('Task_HandleYesNoInput') is not None, label + ' offer', 1200, A)
            self.gba.step(12)
            self.gba.press(A)
            self.wait(self.field_control, label + ' clearance', 2400, A)
            require(self.object_tile(local_id) is None, label + ' object remained after confirmation')
            for index, (point, direction) in enumerate(approaches):
                if index:
                    self.single_step(checks, label + '-walk-through', RIGHT, source, point, 3)
                self.single_step(checks, f'{label}-cleared-approach-{index + 1}', direction, source, target, 3)

    def slope_and_waterfall(self, checks):
        route = 'MAP_ROUTE17'
        for mode, finish in ((ON_FOOT, (12, 81)), (ACRO_BIKE, (12, 82))):
            self.repel_warp(route, 12, 80)
            self.gba.step(70)
            require(self.attribute((12, 80)) & 255 == 0xC8, 'Route 17 approach lost its downhill behavior')
            if mode == ACRO_BIKE:
                # Use the native field special to equip a bike at the checkpoint.
                self.run_fixture(struct.pack('<BH', 0x25, self.symbols['SPECIAL_ForcePlayerOntoBike']))
            self.single_step(checks, f'route17-slope-mode-{mode}', DOWN, route, finish, 3, mode=mode)

        third = SEAFOAM + 'B3F'
        self.repel_warp(third, 19, 7)
        self.gba.step(70)
        self.single_step(checks, 'seafoam-waterfall-dry-ledge-block', UP, third, (19, 7), 4)
        # Stage the two arrivals from B2F. Seafoam's separate campaign probe
        # exercises the native Strength drops and subsequent layout selection.
        self.run_fixture(struct.pack('<BHBH', 0x2A, 0x4C7, 0x2A, 0x4C8))
        self.repel_warp(third, 19, 5)
        self.surf_checkpoint()
        self.single_step(checks, 'seafoam-wet-waterfall-base', UP, third, (19, 4), 1, mode=SURFING)
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + 404, bytes(2))
        self.gba.press(A)
        self.gba.step(90)
        require(self.task('Task_HandleYesNoInput') is None, 'Waterfall offered ascent without authorization')
        self.wait(self.field_control, 'unauthorized Waterfall message', 900, A)
        self.write(block + HZSV_OFFSET + 404, struct.pack('<H', 1 << 6))
        self.write(block + HZSV_OFFSET + region_offset(KANTO), bytes([1 << 6]))
        self.gba.press(A)
        self.wait(lambda: self.task('Task_HandleYesNoInput') is not None, 'Waterfall offer', 1200, A)
        self.gba.step(12)
        self.gba.press(A)
        self.wait(self.field_control, 'Waterfall ascent', 2400, A)
        self.gba.step(30)
        after = self.assert_field_state('Waterfall ascent', third, (19, 0), UP, 0, SURFING)
        checks.append(dict(case='seafoam-waterfall-authorized-a-button-ascent', result='pass', after=after))
        self.single_step(checks, 'seafoam-waterfall-single-input-descent', DOWN, third, (19, 4), 1, mode=SURFING)

    def grass_probe(self, checks):
        for seed in (1, 2, 3, 4, 5, 0x12345678):
            self.warp('MAP_ROUTE1', 10, 6, struct.pack('<BHH', SETVAR, 0x4021, 0))
            self.gba.step(70)
            require(self.attribute((10, 6)) & 0xB00 == 0x900, 'grass encounter tag missing')
            self.write(self.symbols['gRngValue'], struct.pack('<I', seed))
            for _ in range(240):
                self.gba.step(keys=RIGHT)
                if not self.field_control():
                    break
            if not self.field_control():
                self.wait(lambda: self.callback('CB2_InitBattle'), 'native grass battle transition', 600)
                break
        else:
            raise ValueError('No grass encounter during six held Right traversal probes')
        checks.append(dict(case='wild-grass-traversal', result='pass', rng_seed=seed))

    def foundation_traversal(self, maps, shared, checks):
        # Each probe uses native controller input across the actual portal.
        routes = [('MAP_SAFFRON_CITY', gate) for gate in
                  ('MAP_ROUTE5_SOUTH_ENTRANCE', 'MAP_ROUTE6_NORTH_ENTRANCE',
                   'MAP_ROUTE7_EAST_ENTRANCE', 'MAP_ROUTE8_WEST_ENTRANCE')]
        routes += [('MAP_CELADON_CITY_DEPARTMENT_STORE_1F', 'MAP_CELADON_CITY_DEPARTMENT_STORE_2F'),
                   ('MAP_ROCK_TUNNEL_1F', 'MAP_ROCK_TUNNEL_B1F'),
                   ('MAP_SEAFOAM_ISLANDS_1F', 'MAP_SEAFOAM_ISLANDS_B1F'),
                   ('MAP_SEAFOAM_ISLANDS_B1F', 'MAP_SEAFOAM_ISLANDS_B2F'),
                   ('MAP_SEAFOAM_ISLANDS_B2F', 'MAP_SEAFOAM_ISLANDS_B3F'),
                   ('MAP_SEAFOAM_ISLANDS_B3F', 'MAP_SEAFOAM_ISLANDS_B4F'),
                   ('MAP_ROUTE23', 'MAP_JOHTO_VICTORY_ROAD_1F'),
                   ('MAP_ROUTE23', 'MAP_JOHTO_VICTORY_ROAD_2F'),
                   ('MAP_ROUTE23', 'MAP_JOHTO_INDIGO_PLATEAU')]
        self.grant_campaign_badges(JOHTO, 8)
        for source, target in routes:
            for a, b in ((source, target), (target, source)):
                warps = maps[a]['warp_events'] if a in maps else shared[a]
                warp = next(w for w in warps if w['dest_map'] == b)
                self.portal(a, warp, b)
            checks.append(dict(case=source + '-reciprocal-' + target, result='pass'))
        floor = 'MAP_CELADON_CITY_DEPARTMENT_STORE_1F'
        lift = 'MAP_CELADON_CITY_DEPARTMENT_STORE_ELEVATOR'
        self.portal(floor, next(w for w in maps[floor]['warp_events'] if w['dest_map'] == lift), lift)
        # The native wall panel selects 5F, then the native door uses dynamic warp.
        self.warp(lift, 1, 2)
        self.gba.press(LEFT, 10); self.gba.press(A)
        self.wait(lambda: self.task('Task_HandleMultichoiceInput') is not None, 'department elevator menu', 600)
        self.gba.press(A)
        self.wait(self.field_control, 'elevator panel release', 600, A)
        self.portal(lift, maps[lift]['warp_events'][0], 'MAP_CELADON_CITY_DEPARTMENT_STORE_5F')
        checks.append(dict(case='department-elevator-1f-to-5f', result='pass'))

    def seam_fixtures(self, maps):
        for source, direction in [('MAP_PALLET_TOWN', 'up'), ('MAP_PALLET_TOWN', 'down'),
                                  ('MAP_VIRIDIAN_CITY', 'up'), ('MAP_VIRIDIAN_CITY', 'left'),
                                  ('MAP_PEWTER_CITY', 'right'), ('MAP_CERULEAN_CITY', 'up'),
                                  ('MAP_VERMILION_CITY', 'up'), ('MAP_CELADON_CITY', 'right')]:
            connection = next(c for c in maps[source]['connections'] if c['direction'] == direction)
            target, offset = connection['map'], connection['offset']
            self.warp(target, 0, 0)
            tw, th = maps[target]['width'], maps[target]['height']
            edge = {(x, y): (self.rom_map_entry((x, y)), self.attribute((x, y))) for y in range(th) for x in range(tw)
                    if x in (0, tw - 1) or y in (0, th - 1)}
            self.warp(source, 0, 0)
            width, height = maps[source]['width'], maps[source]['height']
            options, expected_terrain = [], 0x200 if source == 'MAP_PALLET_TOWN' and direction == 'down' else 0
            for value in range(width if direction in ('up', 'down') else height):
                x, y, tx, ty, key = {'up': (value, 0, value - offset, th - 1, UP),
                                      'down': (value, height - 1, value - offset, 0, DOWN),
                                      'left': (0, value, tw - 1, value - offset, LEFT),
                                      'right': (width - 1, value, 0, value - offset, RIGHT)}[direction]
                a = self.rom_map_entry((x, y))
                b, other = edge.get((tx, ty), (0xC00, 0))
                attrs = self.attribute((x, y))
                walkable = (attrs & 0x200 == other & 0x200 == expected_terrain
                            and all(not 0x38 <= (a & 255) <= 0x3F for a in (attrs, other)))
                if not (a | b) & 0xC00 and a >> 12 == b >> 12 and walkable:
                    options.append(((x, y), (tx, ty), key, a, b))
            require(options, source + ' has no traversable ' + direction + ' seam')
            start, end, key, a, b = options[0]
            yield dict(source=source, target=target, start=start, end=end, key=key,
                       source_word=a, target_word=b, mode=SURFING if expected_terrain else ON_FOOT)

    def cross_seam(self, fixture, screenshot, out, checks, label):
        source, target = fixture['source'], fixture['target']
        start, end, key = fixture['start'], fixture['end'], fixture['key']
        dx, dy = {UP: (0, -1), DOWN: (0, 1), LEFT: (-1, 0), RIGHT: (1, 0)}[key]
        a, b = fixture['source_word'], fixture['target_word']
        require(self.map_is(source) and self.tile() == start, label + ' wrong seam approach')
        require(self.map_entry((start[0] + dx, start[1] + dy)) == b, label + ' wrong connected metatile at edge')
        capture(screenshot, out, label + '-before')
        self.single_step(checks, label, key, target, end, b >> 12, mode=fixture['mode'])
        require(self.map_entry((end[0] - dx, end[1] - dy)) == a, label + ' wrong reciprocal edge metatile')
        capture(screenshot, out, label + '-after')

    def animations(self, screenshot, out, checks, callbacks):
        water, sand, flower = GENERAL
        probes = (
            ('water', 'MAP_PALLET_TOWN', (8, 16), water, (112, 112, 144, 144), (0, 24, 32, 48)),
            ('flower', 'MAP_VIRIDIAN_CITY', (39, 15), flower, (96, 41, 160, 69), (160, 20, 192, 60)),
            ('waterfall', SEAFOAM + 'B3F', (19, 7), water, (96, 8, 144, 32), (0, 0, 32, 32)),
            ('shoreline', 'MAP_PALLET_TOWN', (8, 16), sand, (99, 91, 157, 112), (0, 24, 32, 48)),
            ('celadon-fountain', 'MAP_CELADON_CITY', (13, 17), SECONDARY['gTileset_CeladonCity'][0],
             (110, 108, 130, 131), (0, 24, 32, 48)),
            ('silph-fountain', 'MAP_SILPH_CO_1F', (17, 12), SECONDARY['gTileset_SilphCo'][0],
             (64, 41, 88, 64), (0, 24, 32, 48)),
            ('vermilion-gym-door', 'MAP_VERMILION_CITY_GYM', (5, 9), SECONDARY['gTileset_VermilionGym'][0],
             (88, 29, 152, 50), (0, 24, 24, 48)),
            ('celadon-gym-flowers', 'MAP_CELADON_CITY_GYM', (6, 8), SECONDARY['gTileset_CeladonGym'][0],
             (81, 25, 159, 53), (0, 24, 16, 48)),
        )
        traces = {}
        covered = set()
        for name, key, start, animation, animated, static in probes:
            self.warp(key, *start)
            self.gba.step(250)
            bank = 'Secondary' if animation.secondary else 'Primary'
            counter = f's{bank}TilesetAnimCounter'
            cycle = self.read(counter + 'Max', 16)
            read32 = self.gba.read32
            layout = self.read('gMapHeader')
            tileset = read32(self.gba.core, layout + (20 if animation.secondary else 16))
            callback_address = read32(self.gba.core, tileset + 20) & ~1
            callback = next((name for name in callbacks if self.symbols[name] == callback_address), None)
            require(callback is not None and cycle == callbacks[callback]['cycle'],
                    f'{name}: unexpected {bank} callback {callback} or cycle {cycle}')
            covered.add(callback)
            address, length = VRAM + 32 * animation.first_tile, 32 * animation.tile_count
            ticks = []
            first = screenshot()
            first.save(out / f'{name}-animation-first.png')
            for frame in range(cycle + 1):
                shot = screenshot()
                ticks.append(dict(counter=self.read(counter, 16),
                                  roi=sha256(shot.crop(animated).tobytes()).hexdigest(),
                                  vram=sha256(self.gba.read(address, length)).hexdigest(),
                                  palette=sha256(self.gba.read(BG_PALETTE, 512)).hexdigest(),
                                  control=sha256(shot.crop(static).tobytes()).hexdigest()))
                if frame:
                    require(ticks[-1]['counter'] == (ticks[-2]['counter'] + 1) % cycle,
                            f'{name}: callback did not advance one tick at frame {frame}')
                if frame < cycle:
                    self.gba.step()
            values = {field: len({tick[field] for tick in ticks}) for field in ticks[0]}
            require(ticks[0] == ticks[-1], f'{name}: callback cycle did not close')
            require(values['roi'] > 1 and values['vram'] == len(set(animation.frame_order)),
                    f'{name}: missing visible or VRAM animation {values}')
            require(values['control'] == 1, f'{name}: nearby static ROI changed')
            traces[name] = dict(callback=callback, animated_roi=animated, static_roi=static,
                                vram_address=address, vram_bytes=length, ticks=ticks)
            checks.append(dict(case=name + '-animation-cycle', result='pass', frames=cycle,
                               unique_hashes=values))
        require(covered == set(callbacks), 'At least one linked Kanto animation callback was not exercised')
        (out / 'animation-ticks.json').write_text(json.dumps(traces, indent=2) + '\n')


def battery_receipt(private, snapshot, out, label):
    data = private.with_suffix('.sav').read_bytes()[:FLASH_BYTES]
    require(flash_hzsv(data, snapshot['save_counter']).hex() == snapshot['hzsv'],
            label + ' battery did not contain the saved HZSV')
    fixtures = out / 'battery'
    fixtures.mkdir(exist_ok=True)
    path = fixtures / (label + '.sav')
    path.write_bytes(data)
    return dict(battery_file=str(path.relative_to(out)), battery_sha256=sha256(data).hexdigest(),
                save_counter=snapshot['save_counter'])


def cold_replay(private, ids, out, label, key, position, *, steps=(), transition=None, seam=None,
                viewport=None, restore_viewport=False, regional_flags=(), objects=(), resave=False):
    """Boot a fresh mGBA process on a file-backed FLASH1M save."""
    gba = MGBA(private)
    try:
        screenshot = frame_buffer(gba)
        gba.reset(gba.core)
        game = KantoGame(gba, ids)
        snapshot, first_hash = game.continue_field(screenshot, out, label)
        require(game.map_is(key) and game.tile() == position, label + ' resumed at wrong map or position')
        game.require_cleared_map_view()
        if viewport is not None:
            point, block = viewport
            if restore_viewport:
                require(game.map_entry(point) == game.rom_map_entry(point) != block,
                        label + ' retained the obsolete Sinnoh viewport metatile')
            else:
                require(game.map_entry(point) == block, label + ' skipped the saved viewport metatile')
        for region, bit, expected in regional_flags:
            require(game.flag(region, bit) == expected, label + f' changed regional receipt {region}/{bit}')
        for local_id, point in objects:
            require(game.object_tile(local_id) == point, label + f' moved or hid object {local_id}')
        checks = []
        if seam is not None:
            game.cross_seam(seam, screenshot, out, checks, label + '-crossing')
        for direction, point, elevation in steps:
            game.single_step(checks, label + '-move', direction, key, point, elevation)
        if transition:
            game.single_step(checks, label + '-transition', *transition)
        saved = game.save_snapshot() if resave else None
    finally:
        gba.close()
    result = dict(case=label, result='pass', first_field_sha256=first_hash, position=position,
                  map_id=ids[key], boot_save_counter=snapshot['save_counter'], movement=checks,
                  pid=os.getpid(), mgba=gba.version)
    if saved:
        result.update(battery_receipt(private, saved, out, label + '-resaved'))
    return result


def fresh_process(action, *args, **kwargs):
    with ProcessPoolExecutor(max_workers=1, mp_context=get_context('spawn')) as process:
        return process.submit(action, *args, **kwargs).result()


def aqua_cold_boarding(rom, ids, out, checks):
    ship, corridor = 'MAP_SSANNE_EXTERIOR', 'MAP_SSANNE_1F_CORRIDOR'
    with tempfile.TemporaryDirectory(prefix='m43c-aqua-') as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            game = KantoGame(gba, ids)
            game.johto_starter()
            game.warp(ship, 32, 11)
            seed = game.save_snapshot()
        finally:
            gba.close()
        fixture = battery_receipt(private, seed, out, 'aqua-gangway-seed')
        checks.append(fresh_process(cold_replay, private, ids, out, 'aqua-gangway-cold-1', ship, (32, 11),
                                    steps=((DOWN, (32, 12), 3), (DOWN, (32, 13), 3)),
                                    transition=(DOWN, corridor, (19, 2), 3), resave=True)
                      | {'input_save': fixture})
        checks.append(fresh_process(cold_replay, private, ids, out, 'aqua-corridor-cold-2', corridor, (19, 2),
                                    steps=((DOWN, (19, 3), 3),)))


def seam_matrix(rom, ids, maps, out, checks):
    with tempfile.TemporaryDirectory(prefix='m43c-seams-') as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            screenshot = frame_buffer(gba)
            gba.reset(gba.core)
            game = KantoGame(gba, ids)
            game.johto_starter()
            fixtures = tuple(game.seam_fixtures(maps))
        finally:
            gba.close()

        for fixture in fixtures:
            source, target, start, end = (fixture[key] for key in ('source', 'target', 'start', 'end'))
            label = 'seam-' + source.removeprefix('MAP_').lower() + '-' + target.removeprefix('MAP_').lower()
            reverse = dict(source=target, target=source, start=end, end=start, key=OPPOSITE[fixture['key']],
                           source_word=fixture['target_word'], target_word=fixture['source_word'],
                           mode=fixture['mode'])
            private.with_suffix('.sav').unlink(missing_ok=True)
            gba = MGBA(private)
            try:
                screenshot = frame_buffer(gba)
                gba.reset(gba.core)
                game = KantoGame(gba, ids)
                game.johto_starter()

                def approach():
                    game.warp(source, *start)
                    gba.step(70)
                    if fixture['mode'] == SURFING:
                        game.surf_checkpoint()

                approach()
                game.cross_seam(fixture, screenshot, out, checks, label + '-warm')
                game.cross_seam(reverse, screenshot, out, checks, label + '-warm-reverse')
                approach()
                saved = game.save_snapshot()
            finally:
                gba.close()
            checks[-1].update(battery_receipt(private, saved, out, label + '-saved'))
            checks.append(fresh_process(cold_replay, private, ids, out, label + '-cold-1', source, start,
                                        seam=fixture, resave=True))
            checks.append(fresh_process(cold_replay, private, ids, out, label + '-cold-2', target, end, seam=reverse))


def viewport_controls(rom, ids, baseline, out, checks):
    prior, digest = release_rom(baseline)
    require(digest == M43B_ROM_SHA256, 'Hoenn/Sinnoh controls require the frozen M4.3b bundle')
    prior_ids = symbols(prior)
    native_sinnoh = json.loads(rom.with_name('receipt.json').read_text())['conversion'].get('m4_sinnoh_runtime', {})
    for label, key, start in (
            ('hoenn-fallarbor-center', 'MAP_FALLARBOR_TOWN_POKEMON_CENTER_1F', (7, 4)),
            ('sinnoh-sandgem-center', 'MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F', (8, 9))):
        x, y = start
        sandgem = label == 'sinnoh-sandgem-center'
        remodeled = sandgem and native_sinnoh.get('maps', {}).get(key, {}).get('height') == 10
        point = (6, 6) if remodeled else (x - 2, y + 1)
        with tempfile.TemporaryDirectory(prefix='m43c-viewport-') as tmp:
            root = Path(tmp)
            private = root / ROM_NAME
            shutil.copyfile(prior, private)
            gba = MGBA(private)
            try:
                game = KantoGame(gba, prior_ids)
                game.johto_starter()
                game.warp(key, *start)
                gba.step(70)
                existing = game.rom_map_entry(point)
                # Put a legal, distinct compiled block in the viewport so a
                # caller-wide viewport bypass cannot pass this control.
                marker = next(game.rom_map_entry(p) for p in ((0, 0), (1, 0), (x, 0), (x, 1))
                              if game.rom_map_entry(p) != existing)
                steps = ((RIGHT, (x + 1, y), game.rom_map_entry((x + 1, y)) >> 12),)
                snapshot = game.save_with_view({point: marker})
            finally:
                gba.close()
            seed = battery_receipt(private, snapshot, out, label + '-m43b-seed')
            old = fresh_process(cold_replay, private, prior_ids, out, label + '-m43b', key, start,
                                viewport=(point, marker), steps=steps)
            shutil.copyfile(rom, private)
            shutil.copyfile(out / seed['battery_file'], private.with_suffix('.sav'))
            restore = bool(native_sinnoh) and sandgem
            new_start = (7, 4) if remodeled else start
            new_steps = ((RIGHT, (8, 4), 3),) if remodeled else steps
            new = fresh_process(cold_replay, private, ids, out, label + '-cold-1', key, new_start,
                                viewport=(point, marker), restore_viewport=restore, steps=new_steps, resave=True)
            if remodeled:
                # The old room resumes at the new nurse aisle. Each cold
                # replay still verifies the exact on-foot rightward move.
                for field in ('map_id', 'mode', 'facing', 'elevation', 'settled'):
                    require(old['movement'][0]['after'][field] == new['movement'][0]['after'][field],
                            label + ' migrated movement changed ' + field)
            else:
                require(old['movement'][0]['after'] == new['movement'][0]['after'],
                        label + ' the M4.3b movement controls changed')
            if not restore:
                require(old['first_field_sha256'] == new['first_field_sha256'],
                        label + ' the M4.3b frame changed')
            new['viewport_policy'] = 'restore-native-sinnoh' if restore else 'preserve-saved-view'
            checks.extend((old | seed, new))
            checks.append(fresh_process(cold_replay, private, ids, out, label + '-cold-2', key,
                                        new_steps[0][1], viewport=(point, marker), restore_viewport=restore))


def campaign_save_matrix(rom, ids, baseline, registry, out, checks):
    prior, digest = release_rom(baseline)
    require(digest == M43B_ROM_SHA256, 'Campaign migration requires the frozen M4.3b bundle')
    prior_ids = symbols(prior)
    flags, actors = registry['flags'], registry['actors']
    for label in ('power-plant-repaired', 'indigo-shared-border', 'mt-silver-stranded-legacy'):
        with tempfile.TemporaryDirectory(prefix='m43c-campaign-save-') as tmp:
            private = Path(tmp) / ROM_NAME
            shutil.copyfile(prior, private)
            gba = MGBA(private)
            regional_flags = ()
            try:
                game = KantoGame(gba, prior_ids)
                game.new_game(KANTO)
                game.at(PROFESSORS[KANTO])
                game.starter_menu(KANTO, 0)
                if label == 'power-plant-repaired':
                    director = actors['Director']
                    game.campaign_actor(director)
                    gba.press(A)
                    game.wait(game.field_control, 'start Machine Part quest', 1800, A)
                    game.campaign_interact(('MAP_CERULEAN_CITY_GYM', 5, 10, UP), 'collect Machine Part')
                    game.campaign_actor(director)
                    gba.press(A)
                    game.wait(game.field_control, 'restore Power Plant', 1800, A)
                    require(game.flag(KANTO, flags['POWER']), 'Power Plant battery fixture is unrepaired')
                    key, start = director['map'], game.tile()
                    regional_flags = ((KANTO, flags['POWER'], True),)
                elif label == 'indigo-shared-border':
                    game.grant_campaign_badges(KANTO, 8)
                    game.campaign_flag(JOHTO, 225, True)
                    game.campaign_portal('MAP_ROUTE22', INDIGO_GATEHOUSE)
                    key, start = INDIGO_GATEHOUSE, game.tile()
                    regional_flags = ((JOHTO, 225, True),)
                else:
                    key, start = MT_SILVER, (10, 10)
                    require(not any(game.record()[404:406]), 'Legacy stranded fixture already has field actions')
                    game.warp(MT_SILVER, 10, 5)
                x, y = start
                # Pick a compiled, ordinary interior floor adjacent to the
                # checkpoint. The measured press runs after the cold boot.
                for direction, point in ((DOWN, (x, y + 1)), (RIGHT, (x + 1, y)),
                                         (LEFT, (x - 1, y)), (UP, (x, y - 1))):
                    word = game.rom_map_entry(point)
                    if not word & 0xC00 and word >> 12 == 3 and game.attribute(point) & 0xFF in (0, 8):
                        break
                else:
                    raise ValueError(f'{label} has no ordinary floor beside its resume point')
                snapshot = game.save_snapshot()
            finally:
                gba.close()
            seed = battery_receipt(private, snapshot, out, label + '-m43b-seed') | {'rom_sha256': digest}
            shutil.copyfile(rom, private)
            checks.append(fresh_process(cold_replay, private, ids, out, label + '-cold-1', key, start,
                                        steps=((direction, point, 3),), regional_flags=regional_flags,
                                        resave=True) | {'input_save': seed})
            checks.append(fresh_process(cold_replay, private, ids, out, label + '-cold-2', key, point,
                                        regional_flags=regional_flags))


def seafoam(rom, ids, boulders, out, checks):
    first, below, third, bottom = (SEAFOAM + floor for floor in ('1F', 'B1F', 'B3F', 'B4F'))
    rock = boulders[first][0]['local_id']
    received = boulders[below][0]['local_id']
    lower_rocks = [b['local_id'] for b in boulders[bottom]]
    with tempfile.TemporaryDirectory(prefix='m43a-seafoam-') as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            shot = frame_buffer(gba)
            gba.reset(gba.core)
            game = KantoGame(gba, ids)
            game.johto_starter()
            game.repel_warp(below, 22, 7)
            require(game.object_tile(received) is None, 'Receiving rock visible before the drop')
            game.repel_warp(first, 21, 12)
            require(game.object_tile(rock) == (22, 12), 'Missing first Seafoam boulder')
            game.single_step(checks, 'seafoam-1f-unauthorized-right-input-blocked', RIGHT, first, (21, 12), 3)
            require(game.object_tile(rock) == (22, 12), 'Right input moved the boulder without Strength and Rainbow Badge')
            gba.step(150)
            capture(shot, out, 'Seafoam-unauthorized-push')

            # A level-five lead does not repel the cave's higher-level wild
            # encounters. Use the existing trained-party checkpoint for the route.
            game.train_starter()
            game.authorize_strength()
            game.use_strength()
            game.walk_boulder_route('DR')
            game.single_step(checks, 'seafoam-1f-first-authorized-push', UP, first, (22, 13), 3)
            require(game.object_tile(rock) == (22, 11), 'One Up input did not push the boulder exactly once')
            game.walk_boulder_route('UUUURUL')
            require(game.tile() == (22, 8) and game.object_tile(rock) is None, 'Strength did not drop the boulder')
            capture(shot, out, 'Seafoam-1f-hole-after-drop')
            game.repel_warp(below, 22, 7)
            require(game.object_tile(received) == (22, 8), 'B1F did not receive the dropped boulder')
            capture(shot, out, 'Seafoam-b1f-received-boulder')
            received_save = game.save_snapshot()
        finally:
            gba.close()

        seed = battery_receipt(private, received_save, out, 'seafoam-b1f-received-saved')
        checks.append(fresh_process(cold_replay, private, ids, out, 'seafoam-b1f-cold-1', below, (22, 7),
                                    steps=((DOWN, (22, 7), 3),), objects=((received, (22, 8)),),
                                    resave=True) | {'input_save': seed})
        checks.append(fresh_process(cold_replay, private, ids, out, 'seafoam-b1f-cold-2', below, (22, 7),
                                    objects=((received, (22, 8)),)))
        gba = MGBA(private)
        try:
            shot = frame_buffer(gba)
            gba.reset(gba.core)
            game = KantoGame(gba, ids)
            Game.continue_game(game)
            require(game.map_is(below) and game.tile() == (22, 7) and game.object_tile(received) == (22, 8),
                    'Cold Continue lost the receiving B1F boulder')
            capture(shot, out, 'Seafoam-b1f-boulder-cold-continue')
            game.repel_warp(first, 22, 11)
            require(game.object_tile(rock) is None, 'Source boulder reappeared after Save and cold Continue')
            checks.append(dict(case='seafoam-1f-authorized-hole-drop-b1f-cold-continue', result='pass'))

            game.repel_warp(bottom, 11, 18)
            current = game.read('gMapHeader')
            require(game.attribute((8, 17)) & 255 == 0x52 and
                    all(game.object_tile(local_id) is None for local_id in lower_rocks), 'B4F must start with a current')
            for index, (start, route) in enumerate((((6, 16), 'D'), ((12, 15), 'DDLDDRUURUULDRDLLLULD'))):
                game.repel_warp(third, *start)
                gba.step(25, DOWN)
                require(game.tile() == start, 'Strength unexpectedly carried across a map transition')
                game.use_strength()
                game.walk_boulder_route(route)
                game.repel_warp(bottom, 11, 18)
                require(game.object_tile(lower_rocks[index]) == (8 + index, 18), 'B4F receiving boulder missing')
                if index == 0:
                    require(game.read('gMapHeader') == current and game.object_tile(lower_rocks[1]) is None,
                            'One boulder stopped the current prematurely')
            calm = game.read('gMapHeader')
            require(calm != current and game.attribute((8, 17)) & 255 == 0x15, 'Two boulders did not calm B4F')
            calm_entry = game.map_entry((8, 17))
            capture(shot, out, 'Seafoam-b4f-current-stopped')
            calm_save = game.save_snapshot()
        finally:
            gba.close()

        seed = battery_receipt(private, calm_save, out, 'seafoam-b4f-calm-saved')
        checks.append(fresh_process(cold_replay, private, ids, out, 'seafoam-b4f-cold-1', bottom, (11, 18),
                                    steps=((RIGHT, (12, 18), 4),), viewport=((8, 17), calm_entry),
                                    objects=tuple(zip(lower_rocks, ((8, 18), (9, 18)), strict=True)), resave=True)
                      | {'input_save': seed})
        checks.append(fresh_process(cold_replay, private, ids, out, 'seafoam-b4f-cold-2', bottom, (12, 18),
                                    viewport=((8, 17), calm_entry),
                                    objects=tuple(zip(lower_rocks, ((8, 18), (9, 18)), strict=True))))
        gba = MGBA(private)
        try:
            game = KantoGame(gba, ids)
            Game.continue_game(game)
            require(game.map_is(bottom) and game.read('gMapHeader') == calm and
                    [game.object_tile(local_id) for local_id in lower_rocks] == [(8, 18), (9, 18)],
                    'Cold Continue lost the stopped current or its boulders')
            checks.append(dict(case='seafoam-b3f-two-drops-stop-b4f-current-cold-continue', result='pass'))
        finally:
            gba.close()


def archive_guest(archives, source_bundle):
    """Create a native battery fixture on a frozen pre-Vermilion build."""
    rom = source_bundle / ROM_NAME
    sha = sha256(rom.read_bytes()).hexdigest()
    profile = next((name for name, expected in GUEST_ARCHIVE_ROM.items() if expected == sha), None)
    require(profile is not None, 'Guest archive requires a frozen M3 or M4.2 ROM')
    archive = archives / profile / 'archived-pallet.sav'
    if profile == 'm3-johto-guest':
        ids = elf_symbols(rom.with_suffix('.elf').read_bytes(), M3_SYMBOLS) | M3_MAP_IDS
        game_type = HubGame
    else:
        class M42ArchiveGame(HoennGame):
            piers = tuple(spot if r != KANTO else HubGame.piers[KANTO] for r, spot in enumerate(HoennGame.piers))
            pier_ids = tuple(value if r != KANTO else HubGame.pier_ids[KANTO] for r, value in enumerate(HoennGame.pier_ids))

        ids = symbols_for_rom(rom)
        game_type = M42ArchiveGame
    with tempfile.TemporaryDirectory(prefix='m43b-archive-guest-') as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            game = game_type(gba, ids)
            game.new_game(JOHTO)
            game.at(PROFESSORS[JOHTO])
            game.starter_menu(JOHTO, 1)
            game.qualify(JOHTO)
            game.qualify_johto_checkpoint()
            game.at(PROFESSORS[JOHTO])
            game.grant_pass(JOHTO)
            game.at(game.piers[JOHTO])
            game.sail(JOHTO, KANTO, first=True)
            game.at(PROFESSORS[KANTO])
            game.starter_menu(KANTO, 0)
            game.at(game.piers[KANTO])
            gba.press(A)
            game.wait(lambda: game.task('Task_HandleMultichoiceInput') is not None, 'legacy Pallet pier discovery', 1200, A)
            gba.step(12)
            gba.press(B)
            game.wait(game.field_control, 'close archived pier menu', 900, A)
            game.warp('MAP_PALLET_TOWN', 10, 20)
            snapshot = game.save_snapshot()
        finally:
            gba.close()
        flash = private.with_suffix('.sav').read_bytes()[:FLASH_BYTES]
        require(flash_hzsv(flash, snapshot['save_counter']).hex() == snapshot['hzsv'],
                'Archived guest snapshot disagrees with written flash')
    archive.parent.mkdir(parents=True, exist_ok=True)
    archive.write_bytes(flash)
    snapshot.update(rom_sha256=sha, battery_sha256=sha256(flash).hexdigest())
    (archive.parent / 'save.json').write_text(json.dumps(snapshot, indent=2) + '\n')


def replay_legacy_pallet(private, ids, out, profile, before, cold, first_record=None):
    gba = MGBA(private)
    try:
        screenshot = frame_buffer(gba)
        gba.reset(gba.core)
        game = KantoGame(gba, ids)
        label = f'{profile}-legacy-pallet-cold-{cold}'
        current, frame_hash = game.continue_field(screenshot, out, label)
        game.require_cleared_map_view()
        town, shore = 'MAP_PALLET_TOWN', (6, 15)
        require(game.map_is(town) and game.tile() == shore, profile + ' pier migration landing')
        require(not game.map_entry(shore) & 0xC00 and game.map_entry(shore) == game.rom_map_entry(shore),
                profile + ' migration did not land on the restored shoreline')
        require(all(game.map_entry((x, y)) == game.rom_map_entry((x, y))
                    for y in range(10, 20) for x in range(14)),
                profile + ' restored a stale Pallet viewport before the first move')
        require(game.field_state()['elevation'] == 3, profile + ' retained the old pier elevation')
        require(not game.discovered(KANTO), profile + ' old Pallet flag discovered Vermilion')
        old, new = bytearray.fromhex(before['hzsv']), bytearray(game.record())
        markers = [(KANTO, 219), (KANTO, 220)]
        if ids['sinnoh_pier_retired']:
            markers.append((SINNOH, SINNOH_SHORE_MIGRATED))
        for region, marker in markers:
            offset = region_offset(region) + 4 + marker // 8
            require(new[offset] & (1 << (marker % 8)), 'migration marker missing')
            new[offset] &= ~(1 << (marker % 8))
            old[offset] &= ~(1 << (marker % 8))
        old[8:12] = new[8:12] = bytes(4)
        require(old == new, profile + ' migration changed career receipts')
        for field in ('player_name', 'party', 'species', 'badges', 'starter_flags'):
            require(current[field] == before[field], profile + ' migration changed ' + field)
        if 'potions' in before:
            require(game.item_count(0, 28) == before['potions'], profile + ' migration changed Potion count')
        record = game.record()
        if first_record is not None:
            require(first_record == record, profile + ' second Continue changed HZSV')
        checks = [dict(case=label, result='pass', first_field_sha256=frame_hash, position=shore,
                       pid=os.getpid(), mgba=gba.version)]
        saved = None
        if cold == 1:
            game.single_step(checks, label + '-movement-out', RIGHT, town, (7, 15), 3)
            game.single_step(checks, label + '-movement-back', LEFT, town, shore, 3)
            saved = game.save_snapshot()
        if profile in GUEST_ARCHIVE_ROM:
            game.wait(game.field_control, 'resume movement after save', 900, A)
            game.campaign_flag(JOHTO, 248, False)
            game.campaign_flag(KANTO, 224, False)
            game.at(('MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F', 5, 8, UP))
            game.gba.press(A)
            game.wait(lambda: game.task('Task_HandleYesNoInput') is not None,
                      'Pallet host emergency return offer', 1200, A)
            game.gba.step(12)
            game.gba.press(A)
            target = game.piers[JOHTO][0] if game.discovered(JOHTO) else 'MAP_JOHTO_NEW_BARK_TOWN'
            landing = (27, 23) if game.discovered(JOHTO) else (23, 13)
            game.wait(lambda: game.field_control() and game.map_is(target),
                      'Pallet host crossing to Johto home', 1800, A)
            offset = region_offset(KANTO) + 36
            require(game.tile() == landing and not game.discovered(KANTO)
                    and game.record()[offset:offset + 32] == record[offset:offset + 32],
                    'Emergency return changed the home landing or historical Pallet receipts')
            checks.append(dict(case=label + '-guest-emergency-return', result='pass', position=landing))
    finally:
        gba.close()
    if saved is not None:
        checks[0].update(battery_receipt(private, saved, out, label + '-resaved'))
    return record, checks


def legacy_pallet(rom, ids, out, checks, archives):
    for profile in ('m3', 'm4.2', *GUEST_ARCHIVE_ROM):
        archive = archives / profile / 'archived-pallet.sav'
        require(archive.is_file(), 'Missing archived ' + profile + ' Pallet save')
        before = json.loads((archive.parent / 'save.json').read_text())
        data = archive.read_bytes()
        original = flash_hzsv(data[:FLASH_BYTES], before['save_counter'])
        digest = sha256(data[:FLASH_BYTES]).hexdigest()
        require(original.hex() == before['hzsv'], profile + ' archive HZSV differs from its manifest')
        receipts = struct.unpack_from('<8I', original, region_offset(KANTO) + 36)
        require(0x02000002 in receipts and 0x02012304 not in receipts,
                profile + ' archive lacks the retired Pallet receipt or has discovered the new harbor')
        if profile in GUEST_ARCHIVE_ROM:
            require(before['rom_sha256'] == GUEST_ARCHIVE_ROM[profile] and digest == before['battery_sha256']
                    and original[12] == JOHTO, profile + ' guest archive identity changed')
        else:
            require(original[12] == KANTO, profile + ' archive is not the Kanto-home career')
        with tempfile.TemporaryDirectory(prefix='m43c-legacy-pallet-') as tmp:
            private = Path(tmp) / ROM_NAME
            shutil.copyfile(rom, private)
            shutil.copyfile(archive, private.with_suffix('.sav'))
            first_record = None
            for cold in (1, 2):
                first_record, passed = fresh_process(replay_legacy_pallet, private, ids, out, profile,
                                                     before, cold, first_record)
                passed[0]['archived_battery_sha256'] = digest
                checks.extend(passed)


def verify_gym_rematch_tiers(game, brock):
    source = Path(__file__).resolve().parents[1] / 'content/rules/trainers.json'
    rosters = json.loads(source.read_text())
    teams = next(entry['teams'] for entry in rosters['trainers'] if entry['name'] == 'Brock')
    original = game.badges()
    record = game.record()
    untouched = record[512:640] + record[768:1024]
    for total, team in zip(rosters['tier_badges'], teams, strict=True):
        plan = [min(max(total - i * 8, 0), 8) for i in range(4)]
        for region, count in enumerate(plan):
            game.grant_campaign_badges(region, count)
        expected_badges = game.badges()
        game.prepare_campaign_party()
        game.campaign_actor(brock)
        game.gba.press(A)
        game.wait(lambda: game.task('Task_HandleYesNoInput') is not None, 'Brock rematch offer', 1200, A)
        game.gba.step(12)
        game.gba.press(A)
        game.wait(lambda: game.callback('CB2_InitBattle'), f'Brock tier {total} rematch', 1800, A)
        game.gba.step(45)
        actual = [unpack_mon(game.party(slot, enemy=True))[5] for slot in range(6)]
        require([species for species in actual if species] == team, f'Brock tier {total} roster mismatch: {actual}')
        game.wait(game.field_control, f'Brock tier {total} victory and return', 15000, A)
        require(game.badges() == expected_badges and game.read('gBattleOutcome', 8) == 1,
                'Brock rematch failed or awarded a badge')
    for region, mask in enumerate(original):
        block, _ = game.blocks()
        game.write(block + HZSV_OFFSET + region_offset(region), bytes([mask]))
    record = game.record()
    require(record[512:640] + record[768:1024] == untouched, 'Kanto rematch wrote a different region trainer bank')


def indigo_first_entry(rom, ids, checks):
    sides = {JOHTO: 'MAP_JOHTO_ROUTE26', KANTO: 'MAP_ROUTE22'}
    for home, guest in ((JOHTO, KANTO), (KANTO, JOHTO)):
        with tempfile.TemporaryDirectory(prefix='m43b-indigo-') as folder:
            private = Path(folder) / ROM_NAME
            shutil.copyfile(rom, private)
            gba = MGBA(private)
            try:
                game = KantoGame(gba, ids)
                gba.reset(gba.core)
                game.new_game(home)
                game.at(PROFESSORS[home])
                game.starter_menu(home, 0)
                if home == JOHTO:
                    game.qualify_johto_checkpoint()
                game.grant_campaign_badges(home, 8)
                require(not game.flag(home, 248) and not game.flag(guest, 224) and not game.flag(guest, 225),
                        'Expected a pre-pass career with an unentered guest region')
                game.campaign_portal(sides[home], INDIGO_GATEHOUSE)
                # Exercise every exit for the other region, including duplicate south mats.
                for warp, target in game.compiled_warps(INDIGO_GATEHOUSE):
                    if target == ids[sides[guest]]:
                        game.portal(INDIGO_GATEHOUSE, warp, sides[guest], blocked=True)
                game.campaign_portal(INDIGO_GATEHOUSE, 'MAP_JOHTO_VICTORY_ROAD_1F')
                require(not game.flag(guest, 224) and not game.flag(guest, 225),
                        'Indigo entry granted guest-region access')
                game.at(PROFESSORS[home])
                game.grant_pass(home)
                game.campaign_portal(INDIGO_GATEHOUSE, sides[guest], blocked=True)
                game.at(game.piers[home])
                game.sail(home, guest, first=True)
                game.at(PROFESSORS[guest])
                game.starter_menu(guest, 1)
                for source, target, route in ((JOHTO, KANTO, 'RUULLD'), (KANTO, JOHTO, 'URD')):
                    game.campaign_portal(sides[source], INDIGO_GATEHOUSE)
                    game.walk_opening(route)
                    require(game.map_is(sides[target]), 'Could not cross the Indigo Gatehouse after both first arrivals')
                game.grant_campaign_badges(guest, 8)
                game.campaign_flag(JOHTO, 212, True)
                game.campaign_portal(INDIGO_GATEHOUSE, 'MAP_KANTO_ROUTE28_LINK')
                game.campaign_portal('MAP_KANTO_ROUTE28_LINK', MT_SILVER)
                checks.append(dict(case=f'indigo-{"johto" if home == JOHTO else "kanto"}-home-first-entry-and-west-route',
                                   result='pass'))
            finally:
                gba.close()


def snorlax_campaign(rom, ids, registry, out, checks):
    actor, flags = registry['actors']['Snorlax'], registry['flags']
    cave = 'MAP_DIGLETTS_CAVE_SOUTH_ENTRANCE'
    for outcome, battle_result in (('loss', 2), ('flee', 4), ('defeat', 1), ('capture', 7)):
        with tempfile.TemporaryDirectory(prefix=f'm43b-snorlax-{outcome}-') as folder:
            private = Path(folder) / ROM_NAME
            shutil.copyfile(rom, private)
            gba = MGBA(private)
            cleared = outcome in ('defeat', 'capture')
            approach = (actor['x'], actor['y'] + 1)
            try:
                game = KantoGame(gba, ids)
                screenshot = frame_buffer(gba)
                gba.reset(gba.core)
                game.new_game(KANTO)
                game.at(PROFESSORS[KANTO])
                game.starter_menu(KANTO, 0)
                game.league_checkpoint()
                game.campaign_party = game.party()
                if outcome == 'loss':
                    game.campaign_actor(actor)
                    capture(screenshot, out, 'Snorlax-asleep')
                game.campaign_flag(KANTO, flags['EXPANSION'], True)
                if outcome == 'loss':
                    game.campaign_blackout(actor)
                    game.warp(actor['map'], *approach)
                elif outcome == 'defeat':
                    game.campaign_battle(actor)
                else:
                    if outcome == 'capture':
                        game.run_fixture(struct.pack('<BHH', 0x44, 4, 1))  # Master Ball.
                        game.write(ids['gBagPosition'] + 5, bytes([1]))  # Poké Ball pocket.
                    game.prepare_campaign_party()
                    game.campaign_actor(actor)
                    gba.press(A)
                    game.wait(lambda: game.callback('CB2_InitBattle'), 'Snorlax wake-up', 1800, A)
                    game.wait(lambda: game.read('gBattle_BG0_Y', 16) == 160, 'Snorlax action menu', 2400, A)
                    if outcome == 'flee':
                        for key in (DOWN, RIGHT, A):
                            gba.press(key)
                    else:
                        gba.press(RIGHT)
                        gba.press(A)
                        game.wait(lambda: game.callback('CB2_BagMenuRun'), 'battle Bag', 900)
                        gba.press(A)
                    game.wait(game.field_control, f'Snorlax {outcome} and return', 10000, A)
                require(game.read('gBattleOutcome', 8) == battle_result, f'Expected a real Snorlax {outcome}')
                require(game.flag(KANTO, flags['SNORLAX']) == cleared, f'Wrong receipt after Snorlax {outcome}')
                require(game.map_is(actor['map']) and game.tile() == approach, 'Save must be beside Snorlax on Route 11')
                saved = game.save_snapshot()
            finally:
                gba.close()

            label = 'snorlax-' + outcome
            seed = battery_receipt(private, saved, out, label + '-saved')
            gba = MGBA(private)
            try:
                screenshot = frame_buffer(gba)
                gba.reset(gba.core)
                game = KantoGame(gba, ids)
                _, first_hash = game.continue_field(screenshot, out, label + '-cold-1')
                require(game.map_is(actor['map']) and game.tile() == approach, 'Continue changed the Route 11 position')
                require(game.flag(KANTO, flags['SNORLAX']) == cleared, f'Continue changed the {outcome} receipt')
                game.require_cleared_map_view()
                if cleared:
                    game.assert_actor_hidden('Snorlax', actor)
                    if outcome == 'defeat':
                        capture(screenshot, out, 'Snorlax-defeated')
                    gba.step(45, UP)
                    game.wait(lambda: game.map_is(cave) and game.field_control(), 'Diglett’s Cave entrance after Continue', 900)
                    resume = cave
                else:
                    objects = gba.read(ids['gObjectEvents'], 16 * 36)
                    actors = [objects[i:i + 36] for i in range(0, len(objects), 36)]
                    require(any(obj[0] & 1 and not obj[1] & 0x60 and obj[8] < 253
                                and struct.unpack_from('<hh', obj, 16) == (actor['x'] + 7, actor['y'] + 7)
                                for obj in actors),
                            f'Snorlax is missing or invisible after {outcome} and Continue')
                    game.single_step(checks, label + '-still-blocks-after-continue', UP, actor['map'], approach, 3)
                    resume = actor['map']
                require(game.flag(KANTO, flags['SNORLAX']) == cleared, 'Retry changed Snorlax completion')
                second = game.save_snapshot()
                if not cleared:
                    game.wait(game.field_control, 'Route 11 control after resaving', 900, A)
                    gba.press(A)
                    game.wait(lambda: game.callback('CB2_InitBattle'), 'A restarts the Snorlax encounter', 1800, A)
                checks.append(dict(case=label + '-save-cold-continue', result='pass',
                                   first_field_sha256=first_hash) | seed)
            finally:
                gba.close()
            receipt = battery_receipt(private, second, out, label + '-resaved')
            checks.append(fresh_process(cold_replay, private, ids, out, label + '-cold-2', resume, second['position'],
                                        regional_flags=((KANTO, flags['SNORLAX'], cleared),)) | receipt)


def climb_silver(game, direction, landing, checks):
    game.face_for_step(direction)
    game.gba.press(A)
    game.wait(lambda: game.task('Task_HandleYesNoInput') is not None, 'native Rock Climb offer', 1200, A)
    game.gba.step(12)
    game.gba.press(A)
    game.wait(lambda: game.tile() == landing and game.field_control(), 'native Rock Climb landing', 2400, A)
    game.wait(lambda: game.field_state()['settled'], 'native Rock Climb movement to settle', 180)
    after = game.assert_field_state('native Rock Climb landing', MT_SILVER, landing, direction, 3)
    checks.append(dict(case='mt-silver-rock-climb-' + ('up' if direction == UP else 'down'), result='pass', after=after))


def campaign(rom, ids, registry, out, checks):
    actors, flags = registry['actors'], registry['flags']
    with tempfile.TemporaryDirectory(prefix='m43b-campaign-') as folder:
        private = Path(folder) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            game = KantoGame(gba, ids)
            screenshot = frame_buffer(gba)
            gba.reset(gba.core)
            game.new_game(KANTO)
            game.at(PROFESSORS[KANTO])
            game.starter_menu(KANTO, 0)
            require(game.flag(KANTO, flags['SILVER_THEFT']), 'Oak starter did not trigger the Kanto theft')
            checks.append(dict(case='kanto-home-oak-silver-theft', result='pass'))
            game.league_checkpoint()
            game.grant_campaign_badges(2, 0)
            game.campaign_party = game.party()
            game.campaign_battle(actors['Mentor'])
            require(game.flag(KANTO, flags['MENTOR']) and game.badges()[KANTO] == 0,
                    'Mentor fight granted an Earth Badge')
            checks.append(dict(case='route22-blue-mentor-independent-of-earth', result='pass'))

            # No badge or Travel Pass is required to interact with the captain.
            pickups = ('Cut', 'RockSmash', 'Strength', 'Fly', 'Surf', 'Waterfall')
            actions = (0, 5, 3, 1, 2, 6)
            for name, action in zip(pickups, actions, strict=True):
                if name == 'Waterfall':
                    seafoam = SEAFOAM + '1F'
                    require(ids[seafoam] == 0x2353 and actors[name]['map'] == seafoam,
                            'Waterfall pickup must be inside Seafoam Islands 1F (0x2353)')
                    require(not game.record()[404] & (1 << action), 'Expected to approach Seafoam without Waterfall')
                    game.run_fixture(struct.pack('<BHH', SETVAR, 0x4021, 250))
                    game.campaign_portal('MAP_ROUTE20', seafoam)
                    require(game.tile() == (6, 21), 'Expected the west Seafoam entrance from Route 20')
                    game.walk_opening('UURR')
                    require(game.map_is(seafoam) and game.tile() == (8, 19), 'Could not reach the sailor on foot')
                    gba.press(UP, 8)
                    capture(screenshot, out, 'Seafoam-Waterfall-NPC')
                else:
                    game.campaign_actor(actors[name])
                game.gba.press(A)
                game.wait(game.field_control, name + ' field gift', 1800, A)
                require(struct.unpack_from('<H', game.record(), 404)[0] & (1 << action)
                        and game.flag(KANTO, flags['GIFT_BASE'] + action), name + ' gift missing')
                checks.append(dict(case='d022-' + name, result='pass'))
            require(not game.flag(KANTO, 248), 'Captain or local handoff authorized ferry travel')
            game.campaign_duplicate_gift('Waterfall', flags['GIFT_BASE'] + 6)
            checks.append(dict(case='d022-seafoam-waterfall-duplicate-bag-full-retry-once', result='pass'))
            game.campaign_actor(actors['Cut'])
            game.campaign_duplicate_gift('Cut', flags['GIFT_BASE'])
            checks.append(dict(case='d022-cut-duplicate-bag-full-retry-once', result='pass'))
            game.campaign_interact(('MAP_VERMILION_CITY_GYM', 5, 11, UP), 'Surge circuit breaker')

            game.campaign_battle(actors['MoonRocket'])
            require(game.flag(KANTO, flags['MOON']), 'Mt. Moon receipt missing')
            game.campaign_interact(('MAP_CELADON_CITY_GAME_CORNER', 11, 2, UP), 'Rocket poster')
            game.campaign_actor(actors['LiftKey'])
            gba.press(A)
            game.wait(game.field_control, 'Lift Key handoff', 1800, A)
            game.campaign_portal('MAP_ROCKET_HIDEOUT_B1F', 'MAP_ROCKET_HIDEOUT_ELEVATOR')
            require(not game.flag(KANTO, flags['HIDEOUT']), 'Elevator entry advanced the Hideout')
            game.campaign_blackout(actors['HideoutBoss'])
            game.campaign_portal('MAP_SAFFRON_CITY', 'MAP_SILPH_CO_1F', blocked=True)
            require(not game.flag(KANTO, flags['HIDEOUT']), 'Blackout or leaving the city advanced the Hideout')
            checks.append(dict(case='rocket-lift-blackout-and-city-revisit-no-advance', result='pass'))
            game.campaign_battle(actors['HideoutBoss'])
            require(game.flag(KANTO, flags['HIDEOUT']), 'Hideout receipt missing')
            game.campaign_actor(actors['CardKey'])
            gba.press(A)
            game.wait(game.field_control, 'Card Key handoff', 1800, A)
            game.campaign_battle(actors['SilphBoss'], intro='HorizonKanto_Text_SilphNeutral')
            require(game.flag(KANTO, flags['SILPH_FIRST']), 'Silph-first receipt missing')
            checks.append(dict(case='kanto-rocket-three-battles-silph-first', result='pass'))

            for badge, name in enumerate(('Brock', 'Misty', 'Surge', 'Erika', 'Janine', 'Sabrina', 'Blaine', 'Blue')):
                if name == 'Blaine':
                    game.grant_campaign_badges(JOHTO, 8)
                    game.campaign_portal('MAP_VIRIDIAN_CITY', 'MAP_VIRIDIAN_CITY_GYM', blocked=True)
                    game.grant_campaign_badges(JOHTO, 0)
                    game.campaign_actor(actors[name])
                    capture(screenshot, out, 'Blaine-Seafoam-B4F')
                if name == 'Blue':
                    game.campaign_portal('MAP_VIRIDIAN_CITY', 'MAP_VIRIDIAN_CITY_GYM')
                    checks.append(dict(case='viridian-six-plus-eight-fails-seven-local-opens', result='pass'))
                game.campaign_battle(actors[name])
                require(game.badges()[KANTO] == (1 << (badge + 1)) - 1, name + ' Kanto badge missing')
                require(game.flag(KANTO, flags['TM_BASE'] + badge), name + ' TM receipt missing')
                checks.append(dict(case='kanto-gym-' + name, result='pass'))
            verify_gym_rematch_tiers(game, actors['Brock'])
            checks.append(dict(case='gym-five-roster-tiers-and-rematch-no-badge-or-cross-bank-writes', result='pass'))
            game.at(PROFESSORS[KANTO])
            gba.press(A)
            game.wait(game.field_control, 'Oak Rock Climb', 2400, A)
            require(struct.unpack_from('<H', game.record(), 404)[0] & (1 << 9), 'Oak did not unlock Rock Climb')
            checks.append(dict(case='d022-oak-rock-climb-eight-kanto-badges', result='pass'))

            game.campaign_actor(actors['Director'])
            gba.press(A)
            game.wait(game.field_control, 'Power Plant theft', 1800, A)
            game.campaign_interact(('MAP_CERULEAN_CITY_GYM', 5, 10, UP), 'Machine Part pickup')
            game.campaign_actor(actors['Director'])
            gba.press(A)
            game.wait(game.field_control, 'Power Plant repair', 1800, A)
            require(game.flag(KANTO, flags['POWER']), 'Power Plant repair was not recorded')
            game.campaign_actor(actors['Radio'])
            gba.press(A)
            game.wait(game.field_control, 'Radio Expansion Card', 1800, A)
            require(game.flag(KANTO, flags['EXPANSION']), 'Radio Expansion Card was not recorded')
            capture(screenshot, out, 'Lavender-Radio-Expansion')
            checks.append(dict(case='power-plant-repair-lavender-radio', result='pass'))

            game.at((actors['DollMart']['map'], 3, 11, DOWN))
            gba.press(A)
            game.wait(lambda: game.item_count(0, 129) > 0, 'buy Poké Doll in Celadon', 4800, A)
            game.wait(game.field_control, 'close Celadon shop', 2400, B)
            game.campaign_actor(actors['Copycat'])
            game.campaign_trade('Copycat')
            require(game.flag(KANTO, flags['TRAIN_PASS']) and game.item_count(0, 129) == 0,
                    'Copycat did not exchange the Celadon Poké Doll for a Train Pass')
            checks.append(dict(case='celadon-poke-doll-purchase-and-copycat-train-pass', result='pass'))
            reg = [(KANTO, flags['POWER']), (KANTO, flags['TRAIN_PASS']), (KANTO, 225), (JOHTO, 225)]
            expected_harbors = tuple(game.discovered(r) for r in (KANTO, JOHTO))
            for mask in range(15):
                for i, (region, bit) in enumerate(reg):
                    game.campaign_flag(region, bit, bool(mask & (1 << i)))
                game.campaign_actor(actors['TrainFromSaffron'])
                game.talk('HorizonKanto_Text_TrainClosed')
            for region, bit in reg:
                game.campaign_flag(region, bit, True)
            game.campaign_actor(actors['TrainFromSaffron'])
            game.campaign_trade('Saffron-to-Goldenrod')
            require(game.map_is('MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION'), 'Train did not reach Goldenrod')
            game.campaign_actor(registry['actors']['TrainFromGoldenrod'])
            game.campaign_trade('Goldenrod-to-Saffron')
            require(game.map_is('MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F'), 'Train did not reach Saffron')
            require(tuple(game.discovered(r) for r in (KANTO, JOHTO)) == expected_harbors,
                    'Train travel changed harbor discovery')
            checks.append(dict(case='train-prerequisite-matrix-and-both-directions', result='pass'))

            for johto, kanto in ((8, 0), (0, 8), (4, 4)):
                game.grant_campaign_badges(JOHTO, johto)
                game.grant_campaign_badges(KANTO, kanto)
                game.campaign_portal('MAP_ROUTE23', 'MAP_JOHTO_INDIGO_PLATEAU', blocked=johto == 4)
            checks.append(dict(case='indigo-eight-single-region-or-four-plus-four', result='pass'))
            game.grant_campaign_badges(KANTO, 8)
            game.grant_campaign_badges(JOHTO, 7)
            game.campaign_flag(JOHTO, 212, True)
            game.campaign_actor(actors['CaveGuard'])
            capture(screenshot, out, 'Cerulean-Cave-Guard')
            game.campaign_portal('MAP_CERULEAN_CITY', 'MAP_CERULEAN_CAVE_1F', blocked=True)
            game.campaign_portal('MAP_KANTO_ROUTE28_LINK', MT_SILVER, blocked=True)
            game.grant_campaign_badges(JOHTO, 8)
            game.campaign_portal('MAP_CERULEAN_CITY', 'MAP_CERULEAN_CAVE_1F')
            game.campaign_flag(JOHTO, 212, False)
            game.campaign_portal('MAP_KANTO_ROUTE28_LINK', MT_SILVER, blocked=True)
            game.campaign_flag(JOHTO, 212, True)
            game.set_regional_flag(209)
            game.prepare_campaign_party()
            game.actor('Archer')
            gba.press(A)
            game.wait(lambda: game.message_is('HorizonKanto_Text_RadioRetreat'), 'Silph retreat dialogue at Radio', 1200)
            game.wait(lambda: game.callback('CB2_InitBattle'), 'Radio climax after Silph', 1800, A)
            game.wait(game.field_control, 'Radio victory after Silph', 15000, A)
            require(game.flag(JOHTO, 210) and game.flag(KANTO, flags['SILPH_FIRST'])
                    and not game.flag(KANTO, flags['RADIO_FIRST']),
                    'Radio victory changed the first Silph climax')
            checks.append(dict(case='silph-first-retreat-and-radio-climax', result='pass'))
            game.campaign_portal('MAP_KANTO_ROUTE28_LINK', MT_SILVER)
            checks.append(dict(case='cerulean-15-16-and-mt-silver-gate-matrix', result='pass'))
            require(game.tile() == (10, 15), 'Mt. Silver must start below the cliff')
            game.walk_opening('UUUUU')
            require(game.tile() == (10, 10), 'Mt. Silver lower approach')
            block, _ = game.blocks()
            field_actions = block + HZSV_OFFSET + 404
            game.write(field_actions, b'\0\0')
            require(game.record()[404:406] == b'\0\0', 'Expected no global field actions')
            require(all(game.rom_map_entry((x, 9)) & 0xC00 for x in range(20)),
                    'Mt. Silver cliff has a walk-around gap')
            game.single_step(checks, 'mt-silver-cliff-single-input-block', UP, MT_SILVER, (10, 10), 3)
            gba.press(A)
            gba.step(90)
            require(game.field_control() and game.tile() == (10, 10) and game.task('Task_HandleYesNoInput') is None,
                    'Mt. Silver offered Rock Climb without acquiring it')
            capture(screenshot, out, 'Mt-Silver-RockClimb')
            checks.append(dict(case='mt-silver-cliff-blocks-with-zero-global-field-actions', result='pass'))

            # Enable only the Rock Climb action already acquired from Oak. The
            # combat fixture uses Body Slam and has no HM moves.
            game.write(field_actions, struct.pack('<H', 1 << 9))
            mon = bytearray(game.campaign_party)
            pid, ot, data, _, attacks, _, _ = unpack_mon(mon)
            struct.pack_into('<4H4B', data, attacks, 34, 0, 0, 0, 15, 0, 0, 0)
            struct.pack_into('<H', mon, 28, sum(struct.unpack('<24H', data)) & 0xffff)
            struct.pack_into('<12I', mon, SECURE_OFFSET, *(word ^ pid ^ ot for word in struct.unpack('<12I', data)))
            game.campaign_party = bytes(mon)
            game.prepare_campaign_party()
            climb_silver(game, UP, (10, 8), checks)
            game.walk_opening('UUU')
            require(game.tile() == (10, 5), 'Rock Climb did not reach Red')
            gba.press(UP, 8)
            capture(screenshot, out, 'Mt-Silver-Red')
            game.win_campaign_battle(actors['Red']['script'])
            require(game.record()[13] & 1, 'Red did not set the career qualification')
            game.save_snapshot()
        finally:
            gba.close()
        gba = MGBA(private)
        try:
            game = KantoGame(gba, ids)
            Game.continue_game(game)
            require(game.record()[13] & 1 and game.flag(KANTO, flags['POWER']),
                    'Cold Continue lost Red qualification or the Power Plant repair')
            require(game.map_is(MT_SILVER) and game.tile() == (10, 5), 'Cold Continue changed the summit position')
            game.walk_opening('DDD')
            climb_silver(game, DOWN, (10, 10), checks)
            game.walk_opening('DDDDD')
            game.wait(lambda: game.map_is('MAP_KANTO_ROUTE28_LINK') and game.field_control(),
                      'Mt. Silver return to Route 28', 1200)
            checks.append(dict(case='mt-silver-climb-red-qualification-cold-continue-and-descent', result='pass'))
        finally:
            gba.close()


def guest_campaign(rom, ids, registry, checks):
    actors, flags = registry['actors'], registry['flags']
    with tempfile.TemporaryDirectory(prefix='m43b-guest-campaign-') as folder:
        private = Path(folder) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            game = KantoGame(gba, ids)
            game.johto_starter()
            game.qualify_johto_checkpoint()
            game.grant_campaign_badges(JOHTO, 7)
            game.at(PROFESSORS[JOHTO])
            game.grant_pass(JOHTO)
            game.at(game.piers[JOHTO])
            game.sail(JOHTO, KANTO, first=True)
            game.at(PROFESSORS[KANTO])
            game.starter_menu(KANTO, 1)
            require(not game.flag(KANTO, flags['SILVER_THEFT']), 'Guest starter triggered the Oak theft')
            game.campaign_actor(actors['Mentor'])
            game.talk('HorizonKanto_Text_MentorGuest')
            require(not game.flag(KANTO, flags['MENTOR']), 'Guest dialogue set the mentor receipt')
            checks.append(dict(case='johto-home-kanto-guest-starter-and-blue-dialogue', result='pass'))

            game.league_checkpoint()
            game.grant_campaign_badges(2, 0)
            game.campaign_party = game.party()
            game.campaign_battle(actors['MoonRocket'])
            game.campaign_interact(('MAP_CELADON_CITY_GAME_CORNER', 11, 2, UP), 'Rocket poster')
            game.campaign_portal('MAP_SAFFRON_CITY', 'MAP_SILPH_CO_1F', blocked=True)
            game.set_regional_flag(209)  # Johto Radio Tower transmitter checkpoint.
            game.prepare_campaign_party()
            game.actor('Archer')
            gba.press(A)
            game.wait(lambda: game.callback('CB2_InitBattle'), 'Johto Radio climax', 1800, A)
            game.wait(game.field_control, 'Archer victory', 12000, A)
            require(game.flag(KANTO, flags['RADIO_FIRST']), 'Johto-first climax was not recorded in Kanto')
            require(not game.flag(KANTO, flags['HIDEOUT']), 'Johto climax advanced the Kanto hideout')

            for key, boss in (('LiftKey', 'HideoutBoss'), ('CardKey', 'SilphBoss')):
                game.campaign_actor(actors[key])
                gba.press(A)
                game.wait(game.field_control, key + ' handoff', 1800, A)
                if boss == 'SilphBoss':
                    game.prepare_campaign_party()
                    game.campaign_actor(actors[boss])
                    gba.press(A)
                    game.wait(lambda: game.message_is('HorizonKanto_Text_SilphHoldouts'),
                              'Kanto holdouts dialogue', 1200)
                    game.wait(lambda: game.callback('CB2_InitBattle'), 'Silph climax', 1800, A)
                    game.wait(game.field_control, 'Silph victory', 12000, A)
                else:
                    game.campaign_battle(actors[boss])
            require(game.flag(KANTO, flags['RADIO_FIRST']) and game.flag(KANTO, flags['SILPH'])
                    and not game.flag(KANTO, flags['SILPH_FIRST']), 'Silph victory changed the first climax')
            checks.append(dict(case='interleaved-kanto-rocket-and-johto-radio-first', result='pass'))
            require(not game.discovered(KANTO), 'Inland campaign advanced harbor discovery')
            game.campaign_actor(actors['Harbor'])
            require(game.discovered(KANTO), 'Entering the Vermilion gate did not discover the harbor')
            game.harbor_redirect(KANTO)
            game.at(game.piers[KANTO])
            game.sail(KANTO, JOHTO, first=False)
            game.at(game.piers[JOHTO])
            game.sail(JOHTO, KANTO, first=False)
            checks.append(dict(case='d023-guest-redirect-and-direct-vermilion-dock-after-discovery', result='pass'))
        finally:
            gba.close()

def run(bundle, out, originals, archives=ARCHIVES, baseline=None):
    rom, sha = release_rom(bundle)
    receipt = json.loads((bundle / 'receipt.json').read_text())
    runtime = receipt['conversion']['m4_kanto']
    ids = symbols(rom)
    maps = runtime['maps']
    checks = []
    comparisons = []
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='m43a-release-') as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        # Each Center gets a fresh career and a real battery-save cold boot.
        for town in CENTERS:
            private.with_suffix('.sav').unlink(missing_ok=True)
            gba = MGBA(private)
            key = 'MAP_' + constant(town + '_PokemonCenter_1F')
            try:
                screenshot = frame_buffer(gba)
                gba.reset(gba.core)
                game = KantoGame(gba, ids)
                game.johto_starter()
                game.require_resume_hook(key)
                game.warp(key, 7, 4)
                gba.step(90)
                game.gba.press(UP, 12)
                game.write(ids['gParties'] + 86, struct.pack('<H', 1))
                maximum = struct.unpack_from('<H', game.party(), 88)[0]
                game.gba.press(A)
                try:
                    game.wait(lambda: struct.unpack_from('<H', game.party(), 86)[0] == maximum,
                              town + ' actual nurse healing', 3000, A)
                except Exception:
                    screenshot().save(out / (town + '-heal-failure.png'))
                    print(town, game.tile(), 'hp', struct.unpack_from('<H', game.party(), 86)[0], 'max', maximum,
                          'message', gba.read(ids['gStringVar4'], 120).hex(), flush=True)
                    raise
                game.wait(game.field_control, town + ' nurse release', 1200, A)
                saved = game.save_snapshot()
            finally:
                gba.close()
            label = town + '-center'
            seed = battery_receipt(private, saved, out, label + '-saved')
            gba = MGBA(private)
            try:
                screenshot = frame_buffer(gba)
                gba.reset(gba.core)
                game = KantoGame(gba, ids)
                continued, first_hash = game.continue_field(screenshot, out, label + '-cold-1')
                require(game.map_is(key), town + ' cold Continue changed Center')
                require(continued['position'] == saved['position'], town + ' cold Continue changed position')
                require(game.field_control(), town + ' cold Continue left controls locked')
                game.require_cleared_map_view()
                game.single_step(checks, label + '-immediate-movement', RIGHT, key, (8, 4), 3)
                gba.step(90)
                shot = screenshot()
                require(shot.getbbox() is not None, town + ' empty video frame')
                shot.save(out / (town + '-center.png'))
                game.write(ids['gParties'] + 86, bytes(2))
                game.write(ids['gBattleOutcome'], bytes([2]))
                game.write(ids['gMain'], bytes(4))
                game.write(ids['gMain'] + 4, struct.pack('<I', ids['CB2_WhiteOut'] | 1))
                game.write(ids['gMain'] + 0x438, bytes([0]))
                game.wait(game.field_control, town + ' actual whiteout recovery', 3000, A)
                require(game.map_is(key) and game.tile() == (7, 4), town + ' whiteout changed Center landing')
                require(struct.unpack_from('<H', game.party(), 86)[0] == struct.unpack_from('<H', game.party(), 88)[0],
                        town + ' whiteout did not heal the party')
                checks.append(dict(case=label + '-save-heal-cold-continue-whiteout', result='pass',
                                   first_field_sha256=first_hash) | seed)
                second = game.save_snapshot()
                game.wait(game.field_control, label + ' resume after second save', 900, A)
                game.center_stairs(key, maps, screenshot, out)
                checks.append(dict(case=town + '-center-layout-attendants-and-reciprocal-stairs', result='pass'))
                print(town + ' Center PASS', flush=True)
            finally:
                gba.close()
            receipt = battery_receipt(private, second, out, label + '-resaved')
            checks.append(fresh_process(cold_replay, private, ids, out, label + '-cold-2', key, (7, 4),
                                        steps=((RIGHT, (8, 4), 3),)) | receipt)
        private.with_suffix('.sav').unlink(missing_ok=True)
        gba = MGBA(private)
        try:
            screenshot = frame_buffer(gba)
            gba.reset(gba.core)
            game = KantoGame(gba, ids)
            game.johto_starter()
            # The original audit frames pin camera positions and source names.
            frames = json.loads((originals.parent / 'frames.json').read_text())
            for name, _, _, x, y, filename, _ in frames:
                original_position = (x, y)
                key = next((key for key, meta in maps.items() if meta['name'] == name + '_Frlg'), None)
                if key is None:
                    alias = {'IndigoPlateau_Exterior': ('MAP_JOHTO_INDIGO_PLATEAU', 16, 9),
                             'VictoryRoad_1F': ('MAP_JOHTO_VICTORY_ROAD_1F', 46, 58),
                             'PokemonTower_1F': (LOBBIES['Lavender-radio-interior'], 7, 4)}.get(name)
                    if alias is None:
                        continue
                    key, x, y = alias
                game.warp(key, x, y)
                gba.step(250)
                port = screenshot()
                if key == 'MAP_SSANNE_EXTERIOR':
                    capture(screenshot, out, 'Vermilion-S-S-Aqua')
                with Image.open(originals / filename) as frame:
                    original = frame.convert('RGB')
                require(original.size == port.size == (240, 160), filename + ' native frame size')
                sheet = Image.new('RGB', (480, 180), '#171717')
                sheet.paste(original, (0, 20)); sheet.paste(port, (240, 20))
                d = ImageDraw.Draw(sheet)
                label = filename.removesuffix('.png') + ' / FireRed'
                if d.textlength(label) > 230:
                    while d.textlength(label + '…') > 230:
                        label = label[:-1]
                    label += '…'
                d.text((5, 4), label, fill='white')
                d.text((245, 4), 'Horizon M4.3c', fill='white')
                stem = filename.removesuffix('.png') + '-comparison'
                native, large = stem + '-1x.png', stem + '-3x.png'
                sheet.save(out / native)
                sheet.resize((1440, 540), Image.Resampling.NEAREST).save(out / large)
                comparisons.append(dict(map=key, original=filename, original_position=original_position,
                                        candidate_position=game.tile(), pair_native=native, pair_3x=large,
                                        original_frame_sha256=sha256(original.tobytes()).hexdigest(),
                                        candidate_frame_sha256=sha256(port.tobytes()).hexdigest()))
            extra = Image.new('RGB', (480, 360), '#171717')
            draw = ImageDraw.Draw(extra)
            for i, (name, key, x, y) in enumerate((
                    ('Pallet-retired-pier-shoreline', 'MAP_PALLET_TOWN', 11, 17),
                    ('Saffron-station-interior', LOBBIES['Saffron-station-interior'], 7, 7),
                    ('Vermilion-harbor-gate', LOBBIES['Vermilion-harbor-gate'], 7, 7),
                    ('Lavender-radio-interior', LOBBIES['Lavender-radio-interior'], 7, 7))):
                game.warp(key, x, y)
                require(not game.rom_map_entry((x, y)) & 0xC00, name + ' camera starts on a solid cell')
                gba.step(250)
                panel = capture(screenshot, out, name)
                if key in LOBBIES.values():
                    require(panel.crop((0, 130, 240, 160)).getbbox() is None,
                            name + ' has visible pixels in the south border')
                    checks.append(dict(case=name + '-black-south-border', result='pass'))
                xy = i % 2 * 240, i // 2 * 180
                draw.text((xy[0] + 4, xy[1] + 4), name, fill='white')
                extra.paste(panel, (xy[0], xy[1] + 20))
            extra.save(out / 'extra-review.png')
            comparison_sheets(out, comparisons)
            blind_batch(out, comparisons)
            (out / 'comparison-index.json').write_text(
                json.dumps(dict(rom_sha256=sha, frames=comparisons), indent=2) + '\n')
            # Major native doors, gates, caves, services and HGSS lobbies.
            samples = [('MAP_PALLET_TOWN', 'MAP_PALLET_TOWN_PLAYERS_HOUSE_1F'),
                       ('MAP_VIRIDIAN_CITY', 'MAP_VIRIDIAN_CITY_POKEMON_CENTER_1F'),
                       ('MAP_PEWTER_CITY', 'MAP_PEWTER_CITY_MUSEUM_1F'),
                       ('MAP_CERULEAN_CITY', 'MAP_CERULEAN_CITY_BIKE_SHOP'),
                       ('MAP_LAVENDER_TOWN', 'MAP_KANTO_LAVENDER_TOWN_RADIO_TOWER_1F'),
                       ('MAP_SAFFRON_CITY', 'MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F'),
                       ('MAP_VERMILION_CITY', 'MAP_KANTO_VERMILION_CITY_HARBOR_GATE'),
                       ('MAP_CELADON_CITY', 'MAP_CELADON_CITY_DEPARTMENT_STORE_1F'),
                       ('MAP_FUCHSIA_CITY', 'MAP_FUCHSIA_CITY_SAFARI_ZONE_ENTRANCE'),
                       ('MAP_CINNABAR_ISLAND', 'MAP_CINNABAR_ISLAND_POKEMON_CENTER_1F'),
                       ('MAP_ROUTE10', 'MAP_ROCK_TUNNEL_1F'),
                       ('MAP_ROUTE20', 'MAP_SEAFOAM_ISLANDS_1F')]
            for source, target in samples:
                warp = next(w for w in maps[source]['warp_events'] if w['dest_map'] == target)
                game.portal(source, warp, target)
                checks.append(dict(case=source + '-to-' + target, result='pass'))
            for lobby, targets in (
                    (LOBBIES['Saffron-station-interior'], ('MAP_SAFFRON_CITY',)),
                    (LOBBIES['Vermilion-harbor-gate'], ('MAP_VERMILION_CITY', 'MAP_SSANNE_EXTERIOR')),
                    (LOBBIES['Lavender-radio-interior'], ('MAP_LAVENDER_TOWN',))):
                warps = game.compiled_warps(lobby)
                for target in targets:
                    exits = [w for w, map_id in warps if map_id == ids[target]]
                    require(len(exits) == 2, lobby + ' requires a two-tile exit for ' + target)
                    for warp in exits:
                        game.portal(lobby, warp, target)
                checks.append(dict(case=lobby + '-both-mats-per-exit', result='pass'))
            ship = 'MAP_SSANNE_EXTERIOR'
            harbor = LOBBIES['Vermilion-harbor-gate']
            game.portal(ship, next(w for w in maps[ship]['warp_events'] if w['dest_map'] == harbor), harbor)
            checks.append(dict(case='ship-pier-to-vermilion-harbor-gate', result='pass'))
            game.captain_foot_route(runtime['campaign'], checks)
            game.input_probes(runtime['campaign'], checks)
            game.barrier_probes(checks)
            game.slope_and_waterfall(checks)
            game.foundation_traversal(maps, runtime['shared_portals'], checks)
            game.animations(screenshot, out, checks, runtime['animation_callbacks'])
            game.grass_probe(checks)
        finally:
            gba.close()
    seam_matrix(rom, ids, maps, out, checks)
    aqua_cold_boarding(rom, ids, out, checks)
    if baseline is not None:
        viewport_controls(rom, ids, baseline, out, checks)
        campaign_save_matrix(rom, ids, baseline, runtime['campaign'], out, checks)
    seafoam(rom, ids, runtime['boulders'], out, checks)
    legacy_pallet(rom, ids, out, checks, archives)
    indigo_first_entry(rom, ids, checks)
    snorlax_campaign(rom, ids, runtime['campaign'], out, checks)
    campaign(rom, ids, runtime['campaign'], out, checks)
    guest_campaign(rom, ids, runtime['campaign'], checks)
    campaign_contact_sheet(out)
    result = dict(rom_sha256=sha, checks=checks, status='pass' if baseline is not None else 'partial',
                  m43b_viewport_controls=baseline is not None)
    (out / 'campaign-registry.json').write_text(json.dumps(runtime['campaign'], indent=2, sort_keys=True) + '\n')
    (out / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--out', type=Path, default=Path('/tmp/m43c-captures'))
    parser.add_argument('--originals', type=Path, default=Path('/tmp/kanto-audit/original-captures'))
    parser.add_argument('--archives', type=Path, default=ARCHIVES)
    parser.add_argument('--archive-guest-from', type=Path, metavar='FROZEN_LEGACY_BUNDLE')
    parser.add_argument('--baseline', type=Path, metavar='FROZEN_M43B_BUNDLE',
                        help='Required for full qualification, including M4.3b save and viewport controls')
    args = parser.parse_args()
    if args.archive_guest_from:
        archive_guest(args.archives, args.archive_guest_from)
    run(args.bundle, args.out, args.originals, args.archives, args.baseline)
