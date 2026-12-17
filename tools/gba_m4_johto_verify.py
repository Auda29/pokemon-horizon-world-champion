#!/usr/bin/env python3
"""Verify Johto gameplay, travel, and cold Continue in a release ROM."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import struct
from gba_save_restart_test import HZSV_OFFSET
from ds_to_gba.johto_m4 import MAPS, packed_id
from ds_to_gba.johto import map_id
from ds_to_gba.johto_m4_rooms import CIANWOOD_FALL, CIANWOOD_SWITCH
from gba_m4_hoenn_verify import TARGETS

from gba_m3_verify import A, ARRIVALS, DOWN, Game, HOENN, JOHTO, KANTO, PROFESSORS, RIGHT, SINNOH, UP, LEFT, verify
from gba_m4_hoenn_verify import HoennGame, MGBA, OLIVINE, ROM_NAME, release_rom, require, symbols_for_rom

GUEST_HOUSES = {
    KANTO: ('MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F', 5, 8, UP),
    JOHTO: ("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F", 6, 8, UP),
    HOENN: ("MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F", 2, 7, UP),
}
CASES = {"indigo-league": "league", "wild-encounters": "encounters", "outcome-continuations": "outcomes", "scene-approaches": "scenes", "harbor-discovery": None, "save-johto": JOHTO, "save-kanto": KANTO,
         "save-hoenn": HOENN, "save-sinnoh": SINNOH, "mahogany-ice": "ice", "cianwood-waterfall": "waterfall",
         "aqua-hull": "hull", "mahogany-ice-continue": "ice-continue", "aqua-hull-continue": "hull-continue",
         "route36-legacy-uncleared": "route36", "route36-legacy-cleared": "route36"}
INDIGO_CENTER = "MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F"
MAHOGANY_GYM = "MAP_JOHTO_MAHOGANY_TOWN_GYM"
OLIVINE_HARBOR = "MAP_JOHTO_OLIVINE_HARBOR"
CIANWOOD_GYM = "MAP_JOHTO_CIANWOOD_CITY_GYM"
ROUTE36 = "MAP_JOHTO_ROUTE36"
ROUTE36_LEGACY = {"RockSmash": (48, 12), "Sudowoodo": (47, 12)}
MAP_OFFSET = 7
MAP_VIEW_WIDTH = 2 * MAP_OFFSET + 1
MAP_VIEW_HEIGHT = 2 * MAP_OFFSET
MAP_VIEW_OFFSET = 0x34
MAP_VIEW_BYTES = 0x200
VIEWPORT_SYMBOLS = ("gBackupMapLayout", "gPlayerAvatar", "SPECIAL_ForcePlayerToStartSurfing",
                    "HorizonM4_Surf", "EventScript_UseSurf")


def johto_symbols(rom, extra=()):
    extra = set(extra) | {"HorizonM4_Text_" + n for n in ("Will", "Koga", "Bruno", "Karen", "Lance", "IndigoHall", "Archer", "Clair", "ElderQuestion", "RageDone")}
    extra.update(VIEWPORT_SYMBOLS)
    extra.update(("SaveGameTask", "SaveConfirmInputCallback", "gBattle_BG0_Y", "HorizonM4_SudowoodoAfterBattle", "HorizonM4_RageAfterBattle"))
    extra.update(("gMapHeader", "HorizonM4_Text_ChuckWaterfall",
                  "HorizonM4_Text_CianwoodSwitchStopped", "HorizonM4_Text_Pryce",
                  "HorizonM4_RockSmash", "HorizonM4_Sudowoodo"))
    receipt = json.loads(rom.with_name("receipt.json").read_text())
    actors = receipt['conversion']['m4_johto']['story_actors']
    for bank in receipt['conversion']['m4_johto']['actor_manifest']['banks'].values():
        for entry in bank.values():
            if 'interaction_path' in entry:
                actors[entry['actor']] = entry | {'map': map_id(entry['map'])}
    return symbols_for_rom(rom, extra_symbols=extra) | {map_id(n): packed_id(i) for i, (n, _, _) in enumerate(MAPS)} | {"story_actors": actors, "route36_navigation": receipt["conversion"]["m4_johto"]["route36_navigation"]}


class JohtoTravelGame(HoennGame):
    def walk_opening(self, route):
        for direction in route:
            super().walk_opening(direction)
            self.wait(lambda: not self.read('gPlayerAvatar', 8) & 0x40,
                      'forced ice movement to finish', 120)

    def start_fixture(self, script):
        require(self.field_control(), "Scene checkpoint needs free controls")
        scratch = self.symbols["gStringVar4"] + 512
        self.write(scratch, script + b"\x02")
        self.write(self.symbols["sGlobalScriptContext"], struct.pack("<BB2xII", 0, 1, 0, scratch))
        self.write(self.symbols["sGlobalScriptContextStatus"], b"\x00")
        self.gba.step()

    def set_regional_flag(self, bit, value=True):
        block, _ = self.blocks()
        offset = 16 + 4 + bit // 8
        self.write(block + HZSV_OFFSET + offset, bytes([(self.record()[offset] | (1 << (bit % 8))) if value else (self.record()[offset] & ~(1 << (bit % 8)))]))

    def actor(self, name):
        actor = self.symbols["story_actors"][name]
        point = actor.get('reachable_approaches', [(actor['x'], actor['y'] + 1)])
        x, y = min(point, key=lambda p: abs(p[0]-actor['x']) + abs(p[1]-actor['y']-1))
        facing = UP if y > actor['y'] else DOWN if y < actor['y'] else LEFT if x > actor['x'] else RIGHT
        self.at((actor['map'] if actor['map'].startswith('MAP_') else map_id(actor['map']), x, y, facing))

    def assert_actor_hidden(self, name, actor=None):
        actor = self.symbols['story_actors'][name] if actor is None else actor
        require(self.map_is(actor['map']), f'{name} hide check is on the wrong map')
        objects = self.gba.read(self.symbols['gObjectEvents'], 16 * 36)
        require(not any(objects[i*36] & 1 and objects[i*36+8] < 253 and struct.unpack_from('<hh', objects, i*36+16)
                        == (actor['x'] + 7, actor['y'] + 7) for i in range(16)),
                f'{name} is still standing after completion/reload')

    def surf_checkpoint(self):
        self.run_fixture(struct.pack('<BH', 0x25, self.symbols['SPECIAL_ForcePlayerToStartSurfing']))
        self.gba.step(60)

    def surf_from_shore(self, shore=('MAP_JOHTO_LAKE_OF_RAGE', 45, 50, UP), arrival=(45, 49)):
        from gba_m2b_verify import SECURE_OFFSET, unpack_mon
        original = self.party()
        mon = bytearray(original)
        pid, ot, data, _, attacks, _, _ = unpack_mon(mon)
        struct.pack_into('<H', data, attacks, 57)  # Surf setup checkpoint.
        data[attacks + 8] = 15
        struct.pack_into('<H', mon, 28, sum(struct.unpack('<24H', data)) & 0xffff)
        struct.pack_into('<12I', mon, SECURE_OFFSET, *(word ^ pid ^ ot for word in struct.unpack('<12I', data)))
        self.write(self.symbols['gParties'], mon)
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + 16, bytes([self.record()[16] | 8]))
        self.start_fixture(b'\x05' + struct.pack('<I', self.symbols['HorizonM4_Surf']))
        self.wait(self.field_control, 'receive Surf checkpoint', 1800, A)
        self.at(shore)
        self.start_fixture(b'\x05' + struct.pack('<I', self.symbols['EventScript_UseSurf']))
        self.wait(self.field_control, 'Surf from the shore', 2400, A)
        require(self.tile() == arrival, 'Native Surf did not launch from shore')
        self.write(self.symbols['gParties'], original)

    def johto_starter(self):
        self.new_game(JOHTO)
        self.at(PROFESSORS[JOHTO])
        self.starter_menu(JOHTO, 1)

    def mahogany_slide(self, capture, suffix=''):
        require(self.map_is(MAHOGANY_GYM) and self.tile() == (5, 19), 'Expected Mahogany entrance pad')
        # Hold only until the first step starts, then release for the entire slide.
        for _ in range(35):
            self.gba.step(keys=UP)
            if self.tile() == (5, 18):
                break
        else:
            raise ValueError('Mahogany ice did not accept the first Up press')
        self.wait(lambda: self.tile() == (5, 17), 'second tile without input', 90)
        self.gba.step(3)
        capture('MahoganyTown_Gym_mid_slide' + suffix)
        self.gba.step(90)
        require(self.tile() == (5, 16), 'One Up press did not stop immediately below the blocker')
        capture('MahoganyTown_Gym_stopped' + suffix)

    def mahogany_ice(self, capture):
        self.johto_starter()
        self.league_checkpoint()
        self.set_regional_flag(209)  # Rocket HQ transmitter checkpoint.
        room2 = 'MAP_JOHTO_MAHOGANY_TOWN_GYM_ROOM2'
        leader = 'MAP_JOHTO_MAHOGANY_TOWN_GYM_LEADER_ROOM'
        self.warp(MAHOGANY_GYM, 4, 19)
        self.walk_opening('R')
        self.mahogany_slide(capture)
        for steps, room, stop in (
            ('RULUU', room2, (6, 15)),
            ('RRULURU', leader, (5, 19)),
            ('UURU', leader, (7, 5)),
        ):
            self.walk_opening(steps)
            require(self.map_is(room) and self.tile() == stop, f'Mahogany forward route stalled before {room} {stop}')
        capture('MahoganyTown_GymLeaderRoom_pryce_approach')
        self.gba.press(A)
        self.wait(lambda: self.message_is('HorizonM4_Text_Pryce'), 'Pryce at (7, 4)', 1200)
        self.wait(lambda: self.callback('CB2_InitBattle'), 'Pryce battle', 1800, A)
        self.wait(self.field_control, 'Pryce battle and reward', 9000, A)
        require(self.read('gBattleOutcome', 8) == 1 and self.badges()[JOHTO] & 64,
                'Pryce did not award the Glacier Badge')
        for steps, room in (('DLDD', room2), ('DLDRDLL', MAHOGANY_GYM), ('DDRDLDL', 'MAP_JOHTO_MAHOGANY_TOWN')):
            self.walk_opening(steps)
            require(self.map_is(room), f'Mahogany return route stalled before {room}')
        return self.save_snapshot()

    def map_grid_address(self, x, y):
        layout = self.read('gBackupMapLayout', offset=8)
        width = self.read('gBackupMapLayout')
        return layout + 2 * ((y + MAP_OFFSET) * width + x + MAP_OFFSET)

    def map_entry(self, point):
        return self.gba.read16(self.gba.core, self.map_grid_address(*point))

    def rom_map_entry(self, point):
        x, y = point
        # MapHeader starts with the MapLayout pointer. Its block data pointer is at 0x0c.
        layout = self.read('gMapHeader')
        width = self.gba.read32(self.gba.core, layout)
        tiles = self.gba.read32(self.gba.core, layout + 0x0c)
        return self.gba.read16(self.gba.core, tiles + 2 * (y * width + x))

    def saved_map_view(self):
        block, _ = self.blocks()
        return self.gba.read(block + MAP_VIEW_OFFSET, MAP_VIEW_BYTES)

    def require_cleared_map_view(self):
        require(not any(self.saved_map_view()), 'Cold Continue left stale entries in SaveBlock1.mapView')

    def save_with_view(self, entries):
        x, y = self.tile()
        for (tx, ty), entry in entries.items():
            self.write(self.map_grid_address(tx, ty), struct.pack('<H', entry))
        snapshot = self.save_snapshot()
        view = self.saved_map_view()
        for (tx, ty), entry in entries.items():
            dx, dy = tx + MAP_OFFSET - x, ty + MAP_OFFSET - y
            require(0 <= dx < MAP_VIEW_WIDTH and 0 <= dy < MAP_VIEW_HEIGHT, 'Fixture is outside saved mapView')
            require(struct.unpack_from('<H', view, 2 * (dy * MAP_VIEW_WIDTH + dx))[0] == entry,
                    f'Save did not capture mapView entry at {(tx, ty)}')
        return snapshot

    def mahogany_continue_save(self, capture, legacy):
        self.johto_starter()
        self.set_regional_flag(209)
        self.warp(MAHOGANY_GYM, 4, 19)
        self.walk_opening('R')
        require(self.tile() == (5, 19), 'Expected Mahogany entrance pad')
        capture('MahoganyTown_Gym_before_cold_continue')
        point = (5, 18)
        floor = self.map_entry(point if legacy else (5, 19))
        if not legacy:
            require(self.map_entry(point) != floor, 'Mahogany fixture needs different dry and ice tiles')
        return self.save_with_view({point: floor})

    def aqua_continue_save(self, capture, legacy):
        self.johto_starter()
        self.surf_from_shore((OLIVINE_HARBOR, 29, 25, RIGHT), (30, 25))
        self.walk_opening('U')
        require(self.tile() == (30, 24) and self.read('gPlayerAvatar', 8) & 8,
                'Expected Surf at the Aqua west edge')
        capture('OlivineHarbor_aqua_before_cold_continue')
        points = [(x, 24) for x in range(31, 36)]
        water = self.map_entry((30, 24))
        entries = {p: self.map_entry(p) if legacy else water for p in points}
        require(all(not entry & 0xc00 for entry in entries.values()), 'Legacy Aqua route is not open water')
        return self.save_with_view(entries)

    def aqua_continue(self, capture):
        require(self.map_is(OLIVINE_HARBOR) and self.tile() == (30, 24)
                and self.read('gPlayerAvatar', 8) & 8, 'Cold Continue lost the Aqua Surf checkpoint')
        points = [(x, 24) for x in range(31, 36)]
        expected = [self.rom_map_entry(p) for p in points]
        require(expected[0] & 0xc00 and [self.map_entry(p) for p in points] == expected,
                'Cold Continue did not restore the authored Aqua hull metatiles')
        self.gba.step(180)  # Let the harbor's map name banner clear.
        capture('OlivineHarbor_aqua_after_cold_continue')
        self.gba.step(48, RIGHT)
        self.gba.step(24)
        require(self.tile() == (30, 24) and self.read('gPlayerAvatar', 8) & 8,
                'Cold Continue let Surf enter the Aqua hull')
        capture('OlivineHarbor_aqua_cold_continue_blocked')

    def gym_waterfall_tiles(self):
        return [self.map_entry(p) for p in (*CIANWOOD_FALL, CIANWOOD_SWITCH)]

    def cianwood_waterfall_save(self, capture):
        self.johto_starter()
        self.league_checkpoint()
        self.warp(CIANWOOD_GYM, 13, 19)
        self.walk_opening('U' * 8)
        require(self.tile() == (13, 11), 'Cannot approach Chuck before the switch')
        before = self.gym_waterfall_tiles()
        capture('CianwoodCity_Gym_waterfall_before')
        self.talk('HorizonM4_Text_ChuckWaterfall')
        require(not self.flag(JOHTO, 218) and not self.badges()[JOHTO] & 16
                and self.read('gBattleOutcome', 8) == 0, 'Chuck battled before the waterfall was stopped')
        self.walk_opening('D' * 5 + 'L' * 11 + 'U' * 11 + 'R' * 10)
        require(self.tile() == (12, 5), 'Upper terrace switch approach failed')
        self.gba.step(18, UP)
        self.gba.step(15)
        self.talk('HorizonM4_Text_CianwoodSwitchStopped')
        after = self.gym_waterfall_tiles()
        require(self.flag(JOHTO, 218) and all((a ^ b) & 1023 and a >> 12 == b >> 12
                and bool(a & 0xc00) == bool(b & 0xc00) for a, b in zip(before, after, strict=True)),
                'Cianwood switch did not replace the waterfall and lever art with equivalent collision')
        capture('CianwoodCity_Gym_upper_switch')
        self.walk_opening('L' * 10 + 'D' * 11 + 'R' * 11 + 'U' * 5)
        require(self.tile() == (13, 11), 'Upper terrace return to Chuck failed')
        capture('CianwoodCity_Gym_waterfall_after')
        stale = dict(zip((*CIANWOOD_FALL, CIANWOOD_SWITCH), before, strict=True))
        return self.save_with_view(stale) | {'waterfall': after}

    def cianwood_continue(self, capture):
        require(self.map_is(CIANWOOD_GYM) and self.tile() == (13, 11) and self.flag(JOHTO, 218),
                'Cold Continue lost the stopped waterfall checkpoint')
        after = self.gym_waterfall_tiles()
        require(all(entry != self.rom_map_entry(p)
                    for p, entry in zip((*CIANWOOD_FALL, CIANWOOD_SWITCH), after, strict=True)),
                'Cianwood on-load script did not restore the dry channel and lever')
        self.gba.step(24)
        capture('CianwoodCity_Gym_waterfall_after_cold_continue')
        self.gba.press(A)
        self.wait(lambda: self.callback('CB2_InitBattle'), 'Chuck battle after the switch', 1800, A)
        self.wait(self.field_control, 'Chuck battle and Storm Badge', 9000, A)
        require(self.read('gBattleOutcome', 8) == 1 and self.badges()[JOHTO] & 16, 'Chuck did not award the Storm Badge')
        require(self.gym_waterfall_tiles() == after, 'Returning from battle restored the running waterfall')
        return after

    def aqua_hull(self, capture):
        self.johto_starter()
        self.surf_from_shore((OLIVINE_HARBOR, 29, 25, RIGHT), (30, 25))
        self.walk_opening('U')
        for direction, edge, shot in (
            (RIGHT, (30, 24), 'west'),
            (LEFT, (40, 23), 'east'),
            (UP, (34, 25), 'south'),
        ):
            if shot == 'east':
                self.walk_opening('D' + 'R' * 12 + 'UU')
            elif shot == 'south':
                self.walk_opening('DD' + 'L' * 6)
            self.gba.step(48, direction)
            self.gba.step(24)
            require(self.tile() == edge and self.read('gPlayerAvatar', 8) & 8,
                    f'Surf entered the Aqua hull or left the water on the {shot} side')
            capture('OlivineHarbor_aqua_surf_' + shot)
        self.at(OLIVINE)
        return self.save_snapshot()

    def route36_template(self, name):
        block, _ = self.blocks()
        # Match the script field inside SaveBlock1.objectEventTemplates.
        # The offsets within each 24-byte Emerald template are stable.
        script = struct.pack('<I', self.symbols['HorizonM4_' + name])
        data = self.gba.read(block, HZSV_OFFSET)
        offset = data.find(script)
        require(offset >= 16 and data.count(script) == 1, f'Cannot locate saved Route 36 template for {name}')
        return block + offset - 16

    def route36_actor(self, local_id):
        data = self.gba.read(self.symbols['gObjectEvents'], 16 * 36)
        for offset in range(0, len(data), 36):
            if data[offset] & 1 and data[offset + 8] == local_id:
                return tuple(v - 7 for v in struct.unpack_from('<hh', data, offset + 16))
        return None

    def route36_legacy_save(self, cleared, actual_legacy):
        self.johto_starter()
        self.warp(ROUTE36, *(48, 13) if actual_legacy else (68, 22))
        self.set_regional_flag(199, cleared)
        for local_id, (name, xy) in enumerate(ROUTE36_LEGACY.items(), 1):
            if not actual_legacy:
                address = self.route36_template(name)
                self.write(address + 4, struct.pack('<hh', *xy))
                self.write(address + 20, b'\x00\x00')
                # Move the live object as well, as it would be in a save from 6ec83cd.
                self.run_fixture(struct.pack('<BHHH', 0x57, local_id, *xy))
            require(self.route36_actor(local_id) == xy, f'Legacy fixture lacks live {name} at {xy}')
        return self.save_snapshot()

    def route36_check_continue(self, cleared):
        require(self.map_is(ROUTE36) and self.flag(JOHTO, 199) == cleared, 'Legacy Route 36 save receipt changed')
        for local_id, name in enumerate(ROUTE36_LEGACY, 1):
            xy = (74, 22) if name == 'RockSmash' else (63, 22)
            hide = 0 if name == 'RockSmash' else 0x265
            addr = self.route36_template(name)
            saved = self.gba.read(addr, 24)
            require(struct.unpack_from('<hh', saved, 4) == xy and struct.unpack_from('<H', saved, 20)[0] == hide,
                    f'Cold Continue did not rewrite the saved {name} template')
            expected = None if name == 'Sudowoodo' and cleared else xy
            require(self.route36_actor(local_id) == expected, f'Cold Continue did not move/hide live {name}')

    def outcome_continuations(self):
        self.new_game(JOHTO)
        self.at(PROFESSORS[JOHTO])
        self.starter_menu(JOHTO, 1)
        for name, flag, native in (('Rage', 206, 0x267), ('Sudowoodo', 199, 0x265)):
            for outcome in (2, 4, 1, 7):
                self.set_regional_flag(flag, False)
                self.run_fixture(struct.pack('<BH', 0x2a, native))
                self.actor(name)
                if name == 'Rage':
                    self.surf_checkpoint()
                self.write(self.symbols['gBattleOutcome'], bytes([outcome]))
                self.run_fixture(b'\x05' + struct.pack('<I', self.symbols['HorizonM4_' + name + 'AfterBattle']))
                require(self.flag(JOHTO, flag) == (outcome in (1, 7)), f'{name} incorrectly handles outcome {outcome}')
                if name == 'Sudowoodo':
                    self.check_tree_tile(blocked=outcome not in (1, 7))
            # Legacy receipt with a missing native flag must migrate on entry.
            self.run_fixture(struct.pack('<BH', 0x2a, native))
            self.warp('MAP_JOHTO_NEW_BARK_TOWN', 26, 17)
            self.actor(name)
        self.check_tree_tile(blocked=False)
        tree = self.symbols['story_actors']['Sudowoodo']
        self.warp(tree['map'], tree['x'], tree['y'] + 1)
        return self.save_snapshot()

    def scene_approaches(self):
        self.new_game(JOHTO)
        self.at(PROFESSORS[JOHTO])
        self.starter_menu(JOHTO, 1)
        self.league_checkpoint()
        self.run_fixture(struct.pack('<BHH', 0x16, 0x4021, 32767))
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + 16, b'\xff')
        for bit in (196, 198, 199, 200, 201, 205, 206, 207, 208, 209, 210, 211):
            self.set_regional_flag(bit)
        for name in ('Bugsy', 'Whitney', 'Morty', 'Chuck', 'Jasmine', 'Pryce', 'Clair',
                     'Petrel', 'Ariana', 'Whirlpool', 'Electrode1', 'Electrode2', 'Electrode3',
                     'Electrode4', 'Electrode5', 'Electrode6', 'Archer', 'Waterfall', 'Suicune', 'Raikou', 'Entei'):
            if name == 'Petrel':
                self.set_regional_flag(209, False)
            if name == 'Archer':
                self.set_regional_flag(209)
            if name == 'Suicune':
                self.set_regional_flag(201, False)
            actor = self.symbols['story_actors'][name]
            path = actor['interaction_path']
            self.warp(actor['map'], *path[0])
            step = 0
            while step < len(path) - 1:
                x, y = path[step]
                tx, ty = path[step + 1]
                self.walk_opening('R' if tx > x else 'L' if tx < x else 'D' if ty > y else 'U')
                require(list(self.tile()) in path[step + 1:], f'{name} left its approach path at {self.tile()}')
                step = path.index(list(self.tile()), step + 1)
            require(self.map_is(actor['map']) and self.tile() == tuple(path[-1]), f'{name} ordinary movement approach failed')
            objects = self.gba.read(self.symbols['gObjectEvents'], 16 * 36)
            visible = []
            for i in range(16):
                obj = objects[i*36:(i+1)*36]
                if obj[0] & 1 and obj[8] < 253 and struct.unpack_from('<hh', obj, 16) == (actor['x'] + 7, actor['y'] + 7):
                    visible.append(not obj[1] & 0x60)
            require(any(visible), f'{name} sprite is absent, invisible or offscreen at its interaction square')
        return self.save_snapshot()

    def check_tree_tile(self, blocked):
        tree = self.symbols["story_actors"]["Sudowoodo"]
        if blocked:
            self.gba.step(20, UP)
            self.gba.step(20)
        else:
            self.walk_opening("U")
        require(self.map_is(tree["map"]) and self.tile() == (tree["x"], tree["y"] + blocked),
                "Route 36 tree collision disagrees with the battle result")

    def route36_walk(self, start=(26, 31), target=(22, 14), adjacent=True):
        from collections import deque
        nav = self.symbols['route36_navigation']
        floor = set(map(tuple, nav['floor'])) - set(map(tuple, nav['warps'])) - {(63, 22), (74, 22)}
        floor.add(start)
        queue, parent = deque([start]), {start: None}
        endpoint = None
        while queue:
            x, y = queue.popleft()
            if (adjacent and abs(x-target[0]) + abs(y-target[1]) == 1) or (not adjacent and (x, y) == target):
                endpoint = (x, y)
                break
            for point in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
                if point in floor and point not in parent:
                    parent[point] = (x, y)
                    queue.append(point)
        require(endpoint is not None, 'Route 36 intended approach is disconnected')
        route = []
        while endpoint != start:
            before = parent[endpoint]
            route.append('R' if endpoint[0] > before[0] else 'L' if endpoint[0] < before[0] else 'D' if endpoint[1] > before[1] else 'U')
            endpoint = before
        self.warp('MAP_JOHTO_ROUTE36', *start)
        self.walk_opening(''.join(route[::-1]))
        require(self.map_is('MAP_JOHTO_ROUTE36'), 'Route 36 approach changed maps early')
        if adjacent:
            x, y = self.tile()
            self.walk_opening('R' if target[0] > x else 'L' if target[0] < x else 'D' if target[1] > y else 'U')
            require(self.map_is('MAP_JOHTO_NATIONAL_PARK_EAST_GATEHOUSE'), 'Goldenrod-side Park door did not open')

    def wild_encounters_save(self):
        self.new_game(JOHTO)
        self.at(PROFESSORS[JOHTO])
        self.starter_menu(JOHTO, 1)
        self.league_checkpoint()
        self.run_fixture(struct.pack('<BHH', 0x16, 0x4021, 32767))
        self.set_regional_flag(198)  # SquirtBottle checkpoint.
        self.route36_walk()
        # Live collision on the Violet side, backed by the full static graph.
        self.route36_walk(start=(95, 22), target=(64, 22), adjacent=False)
        self.gba.step(40, LEFT)
        self.gba.step(30)
        require(self.tile() == (64, 22), 'Sudowoodo did not block the Violet approach')

        for name, flag in (("Rage", 206), ("Sudowoodo", 199)):
            if name == 'Rage':
                self.surf_from_shore()
                self.walk_opening('U' * 9)
            else:
                self.actor(name)
            self.gba.press(A)
            self.wait(lambda: self.callback("CB2_InitBattle"), f"{name} wild battle", 1800, A)
            # The player controller scrolls BG0 down by one screen on the action menu.
            self.wait(lambda: self.read("gBattle_BG0_Y", 16) == 160,
                      f"{name} battle action menu", 1800, A)
            self.gba.press(DOWN)
            self.gba.press(RIGHT)
            self.gba.press(A)
            self.wait(self.field_control, f"flee {name}", 4500, A)
            require(self.read("gBattleOutcome", 8) == 4 and not self.flag(JOHTO, flag),
                    f"Fleeing {name} advanced its story receipt")
            if name == "Sudowoodo":
                self.check_tree_tile(blocked=True)

            self.gba.press(A)
            self.wait(lambda: self.callback("CB2_InitBattle"), f"{name} rematch", 1800, A)
            self.wait(self.field_control, f"defeat {name}", 5000, A)
            require(self.read("gBattleOutcome", 8) == 1 and self.flag(JOHTO, flag),
                    f"Winning against {name} did not record completion")
            if name == 'Rage':
                self.assert_actor_hidden(name)
                self.actor('RageLance')
                self.gba.press(A)
                self.wait(lambda: self.message_is('HorizonM4_Text_RageDone'), 'Lance Rocket HQ hook', 1200)
                self.wait(self.field_control, 'Lance releases control', 1200, A)

        self.check_tree_tile(blocked=False)
        tree = self.symbols["story_actors"]["Sudowoodo"]
        self.warp("MAP_JOHTO_NEW_BARK_TOWN", 26, 17)
        self.warp(tree["map"], tree["x"], tree["y"] + 1)
        self.check_tree_tile(blocked=False)
        self.warp(tree["map"], tree["x"], tree["y"] + 1)
        return self.save_snapshot()

    def wait_indigo_save_prompt(self):
        self.wait(lambda: self.task("SaveGameTask") is not None
                  and self.read("sSaveDialogCallback") & ~1 == self.symbols["SaveConfirmInputCallback"],
                  "native Indigo Hall of Fame Save prompt", 3000, A)
        require(self.map_is(INDIGO_CENTER) and self.tile() == (8, 13),
                "Hall of Fame opened Save outside Indigo Center")

    def check_indigo_center_idle(self, counter):
        self.gba.step(120)
        require(self.map_is(INDIGO_CENTER) and self.field_control()
                and self.task("SaveGameTask") is None and self.read("gSaveCounter") == counter,
                "Indigo Center did not return to field control or repeated the Save prompt")

    def indigo_run(self):
        # Exercise each northern portal through controller input after its battle.
        counter = self.read("gSaveCounter")
        self.warp("MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM", 6, 21)
        for index, name in enumerate(("Will", "Koga", "Bruno", "Karen", "Lance")):
            actor = self.symbols['story_actors'][name]
            x, y = self.tile()
            if x != 6 and y >= 22:
                self.walk_opening('U')  # Leave the paired return-warp row first.
                x, y = self.tile()
            self.walk_opening(('L' * max(0, x - 6)) + ('R' * max(0, 6 - x)))
            self.walk_opening('U' * (y - actor['y'] - 1))
            self.gba.press(UP, 16)
            self.gba.press(A)
            self.wait(lambda: self.callback("CB2_InitBattle"), f"{name} battle", 1800, A)
            self.gba.step(40)
            # Actual authored team size is measured from the enemy party.
            sizes = [self.party(i, enemy=True)[84] for i in range(6)]
            count = sum(bool(level) for level in sizes)
            expect = TARGETS[sum(mask.bit_count() for mask in self.badges())] + 2 * self.record()[13].bit_count()
            require(sizes[count - 1] == expect + (11 if name == "Lance" else 7), f"{name} ace scaling: {sizes}")
            self.wait(self.field_control, f"defeat {name}", 18000, A)
            require(self.read("gBattleOutcome", 8) == 1, f"{name} battle was not won")
            require(self.record()[512 + (876 + index) // 8] & (1 << ((876 + index) % 8)), f"{name} did not record a regional trainer flag")
            # Walk around the trainer and through the framed north doorway.
            self.walk_opening('R' + 'U' * (self.tile()[1] - 3) + 'L')
            self.gba.step(18, UP)
            if name != "Lance":
                next_room = ("Koga", "Bruno", "Karen", "Lance")[index]
                self.wait(lambda: self.field_control() and self.map_is("MAP_JOHTO_INDIGO_PLATEAU_" + next_room.upper() + "_ROOM"), f"door after {name}", 1200)
        self.wait(lambda: self.message_is("HorizonM4_Text_IndigoHall"), "Indigo Hall of Fame", 1800)
        require(self.flag(JOHTO, 212) and self.record()[13] == 2, "Indigo victory or qualification policy failed")
        self.wait_indigo_save_prompt()
        require(self.read("gSaveCounter") == counter, "Indigo saved before confirmation")
        self.gba.step(2)
        self.gba.press(A)
        self.wait(self.field_control, "finish the confirmed Indigo Hall of Fame Save", 1800, A)
        self.check_indigo_center_idle(counter + 1)
        require(all(not self.record()[512 + trainer // 8] & (1 << (trainer % 8))
                    for trainer in range(876, 881)), "Indigo did not reset the gauntlet for a rematch")

    def indigo_save(self):
        self.visit_all_regions(JOHTO, JOHTO)
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + 16, b"\xff")
        self.write(block + HZSV_OFFSET + 13, b"\x02")  # An existing Hoenn qualification must survive.
        before = self.record()
        self.league_checkpoint()  # Train the first party member for the release-ROM battle run.
        self.write(block + HZSV_OFFSET + 16 + 96*HOENN, bytes([before[16 + 96*HOENN]]))
        mon = bytearray(self.party())
        from gba_m2b_verify import SECURE_OFFSET, unpack_mon
        pid, ot, data, growth, attacks, _, _ = unpack_mon(mon)
        struct.pack_into("<H", data, attacks, 337)  # Dragon Claw hits every Gen IV type.
        data[attacks + 8] = 99
        struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 0xffff)
        struct.pack_into("<12I", mon, SECURE_OFFSET, *(word ^ pid ^ ot for word in struct.unpack("<12I", data)))
        self.warp(INDIGO_CENTER, 8, 13)
        self.check_indigo_center_idle(0)
        for _ in range(2):
            self.write(self.symbols["gParties"], mon)
            self.indigo_run()
        for r in (KANTO, HOENN, SINNOH):
            offset = 16 + 96*r
            require(self.record()[offset:offset+96] == before[offset:offset+96], "Indigo changed another region")
        require(self.record()[12:14] == bytes([JOHTO, 2]), "Indigo changed home or granted Red")
        require(self.badges() == [255, 0, 0, 0], "Indigo changed the eight-badge checkpoint")
        require(all(self.discovered(r) == (r != SINNOH or not self.symbols["sinnoh_pier_retired"])
                    for r in range(4)), "Indigo changed a harbor receipt")
        story = bytearray(self.record()[20:52])
        story[212 // 8] &= ~(1 << (212 % 8))
        require(story == before[20:52], "Indigo reset Johto's earlier story")
        snapshot = self.snapshot()
        require(snapshot["save_counter"] == 2 and snapshot["indigo_win"],
                "The two Hall of Fame prompts did not each produce one save")
        require(snapshot["species"] == [155, 1, 255, 393], "Indigo changed the career party")
        self.warp("MAP_JOHTO_INDIGO_PLATEAU", 16, 9)
        self.warp(INDIGO_CENTER, 8, 13)
        self.check_indigo_center_idle(snapshot["save_counter"])
        return snapshot

    def snapshot(self):
        return super().snapshot() | {"indigo_win": self.flag(JOHTO, 212)}

    def start_kanto_travel(self):
        self.new_game(KANTO)
        self.at(PROFESSORS[KANTO])
        self.starter_menu(KANTO, 1)
        self.train_starter()
        self.qualify(KANTO)
        self.at(PROFESSORS[KANTO])
        self.grant_pass(KANTO)

    def emergency_return(self, guest, home):
        self.at(GUEST_HOUSES[guest])
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HandleYesNoInput") is not None,
                  "home crossing offer", 1200, A)
        self.gba.step(12)
        self.gba.press(A)
        self.wait(lambda: self.field_control() and self.map_is(self.piers[home][0]),
                  "emergency crossing home", 1200, A)
        require(not self.discovered(guest), "Emergency return discovered the guest ferry")

    def harbor_redirect(self, guest, opened=None):
        self.at(GUEST_HOUSES[guest])
        self.gba.press(A)
        self.wait(lambda: self.message_is("HorizonM4_Text_GuestUseHarbor"),
                  "guest-house ferry redirect", 1200, A)
        if opened is not None:
            opened()
        for _ in range(180):
            require(self.task("Task_HandleYesNoInput") is None
                    and self.task("Task_HandleMultichoiceInput") is None,
                    "Guest host offered travel after harbor discovery")
            if self.field_control():
                break
            self.gba.step(12, A)
            self.gba.step(1)
        require(self.field_control() and self.map_is(GUEST_HOUSES[guest][0]),
                "Guest host left the house or failed to release controls")

    def verify_harbor_discovery(self):
        home = KANTO
        self.start_kanto_travel()
        self.at(self.piers[home])
        self.sail(home, JOHTO, first=True)
        self.emergency_return(JOHTO, home)
        self.at(self.piers[home])
        self.sail(home, JOHTO, first=True)
        require(self.map_is(ARRIVALS[JOHTO]), "Early Johto re-entry did not return to the guest house")
        self.at(PROFESSORS[JOHTO])
        self.starter_menu(JOHTO, 0)
        self.at(OLIVINE)
        require(self.discovered(JOHTO), "Entering Olivine Harbor did not register it")
        self.harbor_redirect(JOHTO)

        self.at(OLIVINE)
        self.sail(JOHTO, HOENN, first=True)
        self.visit_hoenn()
        self.emergency_return(HOENN, home)
        self.at(self.piers[home])
        self.sail(home, HOENN, first=True)
        self.at(self.piers[HOENN])
        require(self.discovered(HOENN), "Entering Slateport Harbor did not register it")
        self.harbor_redirect(HOENN)
        self.harbor_round_trip()
        require(self.map_is(self.piers[HOENN][0]), "Crossing failed to dock at Slateport")
        require(self.badges() == [0, 15, 0, 0], "Travel changed career badges")
        return self.save_snapshot()


def worker(phase, case):
    symbols = json.load(sys.stdin)
    path = Path(ROM_NAME).resolve()
    region = CASES[case]
    legacy = symbols.get('legacy') if phase == 'save' and region in ('route36', 'ice-continue', 'hull-continue') else None
    if legacy:
        path = path.parent / 'legacy' / path.name
        path.parent.mkdir()
        shutil.copyfile(legacy['rom'], path)
    gba = MGBA(path)
    try:
        game = JohtoTravelGame(gba, legacy['symbols'] if legacy else symbols)
        def capture(_name):
            pass
        live_captures = phase == 'save' and region in ('ice', 'hull')
        if (live_captures or region in ('waterfall', 'ice-continue', 'hull-continue')) and symbols.get('captures'):
            from gba_m4_johto_preview import capture_frames
            capture = capture_frames(gba, Path(symbols['captures']))
            gba.reset(gba.core)
        if phase == "continue":
            snapshot = Game.continue_game(game)
            if region == "league":
                game.check_indigo_center_idle(2)
                require(game.tile() == (8, 13) and snapshot["indigo_win"],
                        "Cold Continue lost the Indigo Hall of Fame save location or story bit")
            elif region in ("encounters", "outcomes"):
                require(game.flag(JOHTO, 199) and game.flag(JOHTO, 206), "Cold Continue lost an encounter receipt")
                game.check_tree_tile(blocked=False)
                rage = game.symbols['story_actors']['Rage']
                game.warp(rage['map'], rage['x'], rage['y'] + 1)
                game.assert_actor_hidden('Rage')
            elif region == "waterfall":
                game.require_cleared_map_view()
                snapshot['waterfall'] = game.cianwood_continue(capture)
            elif region == "ice-continue":
                game.require_cleared_map_view()
                game.mahogany_slide(capture, '_cold_continue')
            elif region == "hull-continue":
                game.require_cleared_map_view()
                game.aqua_continue(capture)
            elif region == "route36":
                game.route36_check_continue(case == 'route36-legacy-cleared')
        elif region == "outcomes":
            snapshot = game.outcome_continuations()
        elif region == "scenes":
            snapshot = game.scene_approaches()
        elif region == "league":
            snapshot = game.indigo_save()
        elif region == "encounters":
            snapshot = game.wild_encounters_save()
        elif region == "ice":
            snapshot = game.mahogany_ice(capture)
        elif region == "waterfall":
            snapshot = game.cianwood_waterfall_save(capture)
        elif region == "hull":
            snapshot = game.aqua_hull(capture)
        elif region == "ice-continue":
            snapshot = game.mahogany_continue_save(capture, bool(legacy))
        elif region == "hull-continue":
            snapshot = game.aqua_continue_save(capture, bool(legacy))
        elif region == "route36":
            snapshot = game.route36_legacy_save(case == 'route36-legacy-cleared', bool(legacy))
        elif region is None:
            snapshot = game.verify_harbor_discovery()
        else:
            snapshot = game.all_regions(JOHTO if region == JOHTO else KANTO, region)
    finally:
        gba.close()
    if legacy:
        shutil.move(path.with_suffix('.sav'), path.parent.parent / path.with_suffix('.sav').name)
    Path(f"{phase}.json").write_text(json.dumps(snapshot | {"pid": os.getpid(), "mgba": gba.version}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="Published M4 bundle (defaults to latest)")
    parser.add_argument("--case", choices=CASES, help="Run one named case (defaults to all)")
    parser.add_argument("--captures", type=Path, help="Capture the live Gym and Surf checkpoints as 720×480 PNGs")
    parser.add_argument("--legacy-bundle", type=Path, help="M4 release from 6ec83cd to generate the Route 36, ice and hull saves")
    parser.add_argument("--worker", nargs=2, metavar=("PHASE", "CASE"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(*args.worker)
        return
    rom, sha256 = release_rom(args.bundle)
    symbols = johto_symbols(rom)
    if args.captures:
        symbols['captures'] = str(args.captures.resolve())
    if args.legacy_bundle:
        legacy_rom, _ = release_rom(args.legacy_bundle.resolve())
        actors = json.loads(legacy_rom.with_name('receipt.json').read_text())['conversion']['m4_johto']['story_actors']
        require(all((actors[name]['x'], actors[name]['y']) == xy for name, xy in ROUTE36_LEGACY.items()),
                'Legacy bundle does not have the two pre-M4.2c Route 36 actors')
        legacy_maps = {name: symbols[name] for name in (ROUTE36, MAHOGANY_GYM, OLIVINE_HARBOR)}
        symbols['legacy'] = {'rom': str(legacy_rom),
                             'symbols': symbols_for_rom(legacy_rom, extra_symbols=VIEWPORT_SYMBOLS) | legacy_maps}
    print(f"M4 release ROM SHA-256 {sha256}", flush=True)
    for case in (args.case,) if args.case else CASES:
        verify(rom, sha256, symbols, case, worker_path=Path(__file__).resolve(), rtc_footer_bytes=16)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"M4 Johto verification failed: {error}")
