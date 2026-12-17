#!/usr/bin/env python3
"""Verify Johto story checkpoints and FLASH1M persistence on the M2b release ROM.

The fresh case starts with an unmodified New Game. Cyndaquil walks the full
story route, and the other two starters use checkpoint warps after Elm. All
three use a trained starter to skip grinding. Production scripts, battles,
Save and Continue establish the story and save state.
"""
import argparse
import os
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

import gba_build
from ds_to_gba.johto import MAPS, map_id
from gba_m2a_verify import M2aGame
from gba_save_restart_test import (
    A, DOWN, Game, HZSV_BYTES, HZSV_OFFSET, MGBA, RIGHT, ROM_NAME, SAVE_STATUS_EMPTY,
    START, SYMBOLS, elf_symbols, flash_hzsv, require, validate_hzsv,
)

MAP_IDS = {map_id(name): (75 << 8) | i for i, (name, _, _) in enumerate(MAPS)}
STARTERS = {"chikorita": (0, 152, 155), "cyndaquil": (1, 155, 158), "totodile": (2, 158, 152)}
SILVER, FALKNER, ELDER_LI, SAGE_CHOW, SAGE_NICO, SAGE_JIN = range(855, 861)
TRAINERS = (SILVER, ELDER_LI, FALKNER)
SAGES = (SAGE_NICO, SAGE_CHOW, SAGE_JIN)  # Order along the tower stair route.
B, LEFT, UP = 0x002, 0x020, 0x040
MON_SIZE, PARTY_SIZE = 100, 6
SECURE_OFFSET = 32
# The pinned expansion BoxPokemon stores its four encrypted substructures in a PID permutation.
MON_OFFSETS = (
    (0, 0, 0, 0, 0, 0, 1, 1, 2, 3, 2, 3, 1, 1, 2, 3, 2, 3, 1, 1, 2, 3, 2, 3),
    (1, 1, 2, 3, 2, 3, 0, 0, 0, 0, 0, 0, 2, 3, 1, 1, 3, 2, 2, 3, 1, 1, 3, 2),
)
CHECKPOINT_SYMBOLS = frozenset("""
    sGlobalScriptContext sGlobalScriptContextStatus CB2_InitBattle gBattleOutcome
    gBagPockets gParties gObjectEvents Task_HandleMultichoiceInput
    gBattleTypeFlags gActionSelectionCursor HorizonM2b_Text_TowerSilver
    HorizonM2b_Text_PickupCall HorizonM2b_Text_Complete HorizonM2b_Text_PierLocked
    HorizonM2b_Text_Frontier HorizonM2b_Text_FalknerRoost
    HorizonM2b_Text_AssistantRevisit
""".split())
FRONTIERS = (
    ("ROUTE29", 50, 6, UP), ("ROUTE31", 53, 14, UP),
    ("VIOLET_CITY", 7, 22, LEFT), ("VIOLET_CITY", 23, 63, DOWN),
    ("NEW_BARK_TOWN", 28, 14, RIGHT), ("NEW_BARK_TOWN", 31, 17, RIGHT),
)


def unpack_mon(mon):
    pid, ot_id = struct.unpack_from("<II", mon)
    words = struct.unpack_from("<12I", mon, SECURE_OFFSET)
    secure = bytearray(struct.pack("<12I", *(word ^ pid ^ ot_id for word in words)))
    require(sum(struct.unpack("<24H", secure)) & 0xFFFF == struct.unpack_from("<H", mon, 28)[0],
            "Party Pokémon checksum mismatch")
    growth, attacks = (row[pid % 24] * 12 for row in MON_OFFSETS)
    species = struct.unpack_from("<H", secure, growth)[0] & 0x7FF
    moves = tuple(move & 0x7FF for move in struct.unpack_from("<4H", secure, attacks))
    return pid, ot_id, secure, growth, attacks, species, moves


class JohtoGame(M2aGame):
    def field_control(self):
        # A warp fade can release the field lock while an arrival script is still active.
        return super().field_control() and self.read("sGlobalScriptContextStatus", 8) == 2

    def new_game(self):
        self.main_menu(SAVE_STATUS_EMPTY)
        self.wait(lambda: self.callback("CB2_LoadNamingScreen"), "intro naming screen", 3600, A)
        self.gba.step(100)
        self.gba.press(A, 60)
        self.gba.press(START, 10)
        self.gba.press(A)
        self.wait(self.field_control, "New Bark room", 3000, A)
        require(self.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"), "New Game did not start in New Bark")
        require(self.tile() == (5, 6), "New Game landed on the wrong tile")

    def warp(self, name, x, y, setup=b""):
        require(self.starter != "cyndaquil", "Checkpoint warp used in the continuous route")
        super().warp(name, x, y, setup)

    def checkpoint(self, suffix, x, y, facing=None):
        self.warp("MAP_JOHTO_" + suffix, x, y)
        if facing:
            self.gba.press(facing, 16)
            require(self.tile() == (x, y), f"Unexpected movement at {suffix} ({x}, {y})")

    def party(self, slot=0, enemy=False):
        address = self.symbols["gParties"] + (slot + (PARTY_SIZE if enemy else 0)) * MON_SIZE
        return self.gba.read(address, MON_SIZE)

    def follower(self):
        # Active ObjectEvent with OBJ_EVENT_ID_FOLLOWER. The object may initially
        # share the player's tile and becomes visible following the next steps.
        objects = self.gba.read(self.symbols["gObjectEvents"], 16 * 36)
        followers = [int.from_bytes(obj[4:6], "little") & 0x8FFF
                     for i in range(0, len(objects), 36)
                     if (obj := objects[i:i + 36])[0] & 1 and obj[8] == 0xFE]
        require(len(followers) <= 1, "Multiple following Pokémon")
        return followers[0] if followers else 0

    def walk_opening(self, route):
        buttons = {"U": UP, "D": DOWN, "L": LEFT, "R": RIGHT}
        for direction in route:
            before = self.location()[:2], self.tile()
            for _ in range(35):
                self.gba.step(keys=buttons[direction])
                if (self.location()[:2], self.tile()) != before:
                    break
            else:
                raise ValueError(f"Opening walk stalled at {before} facing {direction}")
            self.gba.step(30)
            self.wait(self.field_control, "opening step or door transition", 300)

    def choose_starter(self, selection, species):
        self.walk_opening("UULL")  # Bedroom stairs.
        require(self.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F"), "The bedroom stairs did not lead to Mom")
        self.walk_opening("DDDDDRRR")
        self.gba.press(UP, 16)
        self.gba.press(A)
        require(not self.field_control(), "Mom did not respond")
        self.wait(self.field_control, "Mom's greeting", 900, A)
        self.walk_opening("DDLLL")
        require(self.map_is("MAP_JOHTO_NEW_BARK_TOWN"), "The player house did not exit to New Bark")
        self.walk_opening("DLLLUUULLLLLLLLU")
        require(self.map_is("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB"), "The lab door did not lead to Elm")
        self.walk_opening("UUUUUUUURR")
        self.gba.press(UP, 16)
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HandleMultichoiceInput") is not None, "Elm's starter menu", 600)
        self.gba.step(30)
        for _ in range(selection):
            self.gba.press(DOWN)
        self.gba.press(A)
        self.wait(self.field_control, "Elm's starter handoff", 900, A)
        mon = self.party()
        require(unpack_mon(mon)[5] == species and mon[84] == 5, "Elm delivered the wrong starter")
        require(self.follower() == species, "Starter did not become the follower")

    def starter_dex_flags(self, species):
        block1, _ = self.blocks()
        index, bit = divmod(species - 1, 8)
        # SaveBlock1.dexSeen and dexCaught in the audited expansion layout.
        return [bool(self.gba.read8(self.gba.core, block1 + offset + index) & (1 << bit))
                for offset in (0x316C, 0x31AA)]

    def check_national_dex(self, species):
        block1, block2 = self.blocks()
        # Mirror IsNationalPokedexEnabled, then check the selected mode and flags.
        mode, magic = self.gba.read(block2 + 0x19, 2)
        national_var = self.gba.read16(self.gba.core, block1 + 0x13F4)
        flags = block1 + 0x123C
        for flag, name in ((0x861, "Pokédex"), (0x896, "National Dex")):
            require(self.gba.read8(self.gba.core, flags + flag // 8) & (1 << (flag % 8)),
                    f"{name} flag is missing")
        require((mode, magic, national_var) == (1, 0xDA, 0x302), "Expected enabled National Dex mode")
        require(self.starter_dex_flags(species) == [True, True], "National Dex starter is not seen and caught")
        return [mode, magic, national_var, *self.starter_dex_flags(species)]

    def train_starter(self):
        mon = bytearray(self.party())
        pid, ot_id, data, growth, attacks, _, _ = unpack_mon(mon)
        _, block2 = self.blocks()
        self.write(block2 + 0x14, struct.pack("<H", 2 | (1 << 9) | (1 << 10)))
        level = 45
        xp = 6 * level ** 3 // 5 - 15 * level ** 2 + 100 * level - 140
        old_xp = struct.unpack_from("<I", data, growth + 4)[0]
        struct.pack_into("<I", data, growth + 4, (old_xp & ~0x1FFFFF) | xp)
        struct.pack_into("<H", data, attacks, 70)  # Strength gives all three a neutral test attack.
        data[attacks + 8] = 15
        struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 0xFFFF)
        struct.pack_into("<12I", mon, SECURE_OFFSET, *(word ^ pid ^ ot_id for word in struct.unpack("<12I", data)))
        mon[84] = level
        struct.pack_into("<7H", mon, 86, 120, 120, 90, 90, 90, 90, 90)
        self.write(self.symbols["gParties"], mon)

    def record(self):
        block1, _ = self.blocks()
        return self.gba.read(block1 + HZSV_OFFSET, HZSV_BYTES)

    def johto_flag(self, flag):
        return bool(self.record()[20 + flag // 8] & (1 << (flag % 8)))

    def trainer_won(self, trainer):
        return bool(self.record()[512 + trainer // 8] & (1 << (trainer % 8)))

    def fight(self, button, trainer, expected):
        require(not self.trainer_won(trainer), "Trainer battle was already complete")
        self.gba.press(button)
        self.wait(lambda: self.callback("CB2_InitBattle"), f"trainer {trainer} battle entry", 1200, A)
        self.gba.step(40)
        for slot, (species, level, move) in enumerate(expected):
            mon = self.party(slot, enemy=True)
            _, _, _, _, _, actual_species, moves = unpack_mon(mon)
            require((actual_species, mon[84]) == (species, level),
                    f"Trainer {trainer} slot {slot} species or level mismatch")
            require(move is None or move in moves, f"Trainer {trainer} slot {slot} is missing its ace move")
        self.wait(self.field_control, f"trainer {trainer} battle and reward scripts", 10000, A)
        require(self.read("gBattleOutcome", 8) == 1 and self.trainer_won(trainer),
                f"Trainer {trainer} was not defeated through battle")

    def finish_dialogue(self, expected, reject=None):
        seen = False
        for frame in range(1800):
            if self.field_control():
                require(seen, f"Expected dialogue {expected}")
                return
            seen |= self.message_is(expected)
            require(reject is None or not self.message_is(reject), f"Repeated {reject}")
            self.gba.step(keys=A if frame % 8 == 0 else 0)
        raise ValueError(f"Timed out clearing {expected}")

    def item_count(self, pocket_id, item_id):
        block1, block2 = self.blocks()
        pocket = self.symbols["gBagPockets"] + 8 * pocket_id
        slots, packed = struct.unpack("<IH", self.gba.read(pocket, 6))
        capacity = packed & 0x3FF
        require(block1 <= slots and slots + capacity * 4 <= block1 + HZSV_OFFSET and capacity > 0,
                "Bag pocket is outside SaveBlock1")
        key = self.gba.read16(self.gba.core, block2 + 0x44)
        return sum(count ^ key for item, count in struct.iter_unpack("<HH", self.gba.read(slots, capacity * 4))
                   if item == item_id)

    def reward_state(self):
        record = self.record()
        egg = self.party(1)
        egg_species = unpack_mon(egg)[5] if egg[19] & 4 else 0
        return {
            "badge": struct.unpack_from("<H", record, 16)[0],
            "tm51": self.item_count(2, 632),  # TM/HM pocket, TM51 Roost.
            "egg": egg_species,
            "pier": 0x01000002 in struct.unpack_from("<8I", record, 52),
            "flags": [self.johto_flag(i) for i in (189, 190, 191, 193, 194)],
            "wins": [self.trainer_won(i) for i in TRAINERS],
        }

    def check_rewards(self):
        require(self.reward_state() == {"badge": 1, "tm51": 1, "egg": 175, "pier": True,
                                        "flags": [True] * 5, "wins": [True] * 3},
                f"Unexpected Johto endpoint state: {self.reward_state()}")

    def check_pier(self):
        self.talk("HorizonM2b_Text_PierLocked")
        require(self.map_is("MAP_JOHTO_NEW_BARK_TOWN"), "Pier left New Bark Town")

    def leave(self, source, key, destination, message):
        self.warp("MAP_JOHTO_" + source, *key[:2])
        self.gba.step(24, key[2])
        self.wait(lambda: self.map_is("MAP_JOHTO_" + destination), f"{source} exit", 600)
        self.wait(lambda: self.message_is(message), f"{source} exit dialogue", 900, A)
        self.finish_dialogue(message)

    def flee_wild_battle(self):
        require(not self.read("gBattleTypeFlags") & (1 << 3), "Unexpected trainer during field walking")
        # Move from Fight to Bag to Run. Wait for the cursor to respond so the
        # presses reach the battle menu after the encounter animation.
        self.wait(lambda: self.read("gActionSelectionCursor", 8) == 1, "wild battle action menu", 1200, RIGHT | B)
        self.gba.press(DOWN)
        require(self.read("gActionSelectionCursor", 8) == 3, "Could not select Run")
        self.gba.press(A)
        self.wait(self.field_control, "return to field after fleeing", 1200, B)
        require(self.read("gBattleOutcome", 8) == 4, "Wild encounter did not end by fleeing")

    def field_step(self, direction, message):
        buttons = {"U": UP, "D": DOWN, "L": LEFT, "R": RIGHT}
        before = self.location()[:2], self.tile()
        # A wild encounter can interrupt the next input before movement starts.
        for _ in range(3):
            for _ in range(35):
                self.gba.step(keys=buttons[direction])
                if not self.field_control() or (self.location()[:2], self.tile()) != before:
                    break
            else:
                raise ValueError(f"Walk stalled heading {direction} at {before}")

            self.gba.step(30)
            if message:
                self.wait(lambda: not self.field_control() and self.message_is(message), message, 900, A)
                self.finish_dialogue(message)
            else:
                self.wait(lambda: self.field_control() or self.callback("CB2_InitBattle"),
                          f"field step from {before}", 600)
                if self.callback("CB2_InitBattle"):
                    self.flee_wild_battle()
            if (self.location()[:2], self.tile()) != before:
                return
        raise ValueError(f"Walk repeatedly interrupted heading {direction} at {before}")

    def walk(self, moves, destination, tile, message=None):
        route = "".join(run[0] * int(run[1:] or 1) for run in moves.split())
        initial_map = self.location()[:2]
        for index, direction in enumerate(route):
            last = index == len(route) - 1
            self.field_step(direction, message if last else None)
            if not last:
                require(self.location()[:2] == initial_map, f"Unexpected transition during {moves} at {self.tile()}")
        require(self.map_is("MAP_JOHTO_" + destination) and self.tile() == tile,
                f"Walk {moves} ended at {self.location()[:2]} {self.tile()}, expected {destination} {tile}")

    def interact_north(self, label):
        self.gba.press(UP, 16)
        self.gba.press(A)
        require(not self.field_control(), f"{label} interaction did not start")
        self.wait(self.field_control, label, 1500, A)

    def west_to_route30(self):
        self.walk("D5 L13", "ROUTE29", (95, 14))
        self.walk("D4 L6 D4 L8 D2 L2 D2 L6 D L12 U3 L4 U2 L13 U4 L23 U4 L20", "CHERRYGROVE_CITY", (63, 14))
        self.walk("L U L9 U5 L14 U4 L U4 L2 U", "ROUTE30", (4, 95))

    def east_to_new_bark(self):
        self.walk("D4 R6 D2 R24 D3 R26 U6 R12 U4 R27", "NEW_BARK_TOWN", (0, 14))

    def walk_story(self, species, counter):
        self.walk("D7 R3", "NEW_BARK_TOWN_ELMS_LAB", (9, 13))
        self.interact_north("Elm's aide")
        require(self.item_count(1, 1) == 5 and self.item_count(0, 28) == 3, "Aide supplies are missing")
        self.walk("D L5", "NEW_BARK_TOWN", (12, 9))
        self.west_to_route30()
        self.walk("U9 R9 U5 R U16 R U24 R2 U R4 U11 R2 U6 R4 U8 L U8 L2 U", "ROUTE30_MR_POKEMONS_HOUSE", (4, 9))
        self.walk("U R5", "ROUTE30_MR_POKEMONS_HOUSE", (9, 8))
        self.interact_north("Mystery Egg and Pokédex handoff")
        require(self.johto_flag(188), "Mr. Pokémon did not hand over the Mystery Egg")
        self.check_national_dex(species)

        self.walk("D L5", "ROUTE30", (24, 6))
        self.walk("D L9 D L6 D24 L D2 L D14 L D42 L2 D", "CHERRYGROVE_CITY", (36, 0))
        self.walk("D10 R2 D R5 D R6 D2 R14", "CHERRYGROVE_CITY", (63, 14))
        self.fight(RIGHT, SILVER, [(counter, 7, None)])
        self.walk("R", "ROUTE29", (0, 14))
        self.east_to_new_bark()
        self.walk("U2 R8 U R U R3 U", "NEW_BARK_TOWN_ELMS_LAB", (4, 14))
        self.walk("U8 R2", "NEW_BARK_TOWN_ELMS_LAB", (6, 6))
        self.interact_north("return the Mystery Egg to Elm")
        require(self.johto_flag(228), "Johto prologue did not complete")

        self.walk("D8 L2", "NEW_BARK_TOWN", (12, 9))
        self.west_to_route30()
        self.walk("U9 R9 U5 R U16 R U20 L3 U2 L2 U2 L2 U3 L U11 L3 U11 L U6 R U2 R2 U3 R3 U3 L U3",
                  "ROUTE31", (40, 31))
        self.walk("U15 L7 U L3 U2 L5 U L5 D L14", "ROUTE31_GATEHOUSE", (10, 7))
        self.walk("L9", "VIOLET_CITY", (63, 45))
        self.walk("L D3 L D L8 U L7 U14 L4 U6 L U L U22 L U", "SPROUT_TOWER_1F", (15, 28))
        self.walk_tower()

        self.walk("D30 L8 U", "VIOLET_CITY_GYM", (15, 28))
        self.walk("U13 R3 U2 L6 U2 R3 U6", "VIOLET_CITY_GYM", (15, 5))
        self.fight_north(FALKNER, [(16, 11, None), (17, 12, 355)])
        self.walk("D6 L3 D2 L3 D10 R5 D5 R", "VIOLET_CITY", (31, 33), "HorizonM2b_Text_PickupCall")
        self.walk("D L10 U", "VIOLET_CITY_MART", (4, 11))
        self.walk("U2 R2", "VIOLET_CITY_MART", (6, 9))
        self.interact_north("Assistant's Egg handoff")
        require(self.johto_flag(191) and not self.johto_flag(193), "Egg handoff sequence is out of order")
        self.walk("D2 L2", "VIOLET_CITY", (21, 33), "HorizonM2b_Text_Complete")
        self.walk("D U", "VIOLET_CITY_MART", (4, 11))
        self.walk("U D", "VIOLET_CITY", (21, 33))  # The announcement should stay silent.

        self.walk("D7 R19 D9 R15 U4 R8", "ROUTE31_GATEHOUSE", (1, 7))
        self.walk("R9", "ROUTE31", (6, 13))
        self.walk("R D3 R D R15 D R16 D14", "ROUTE30", (8, 0))
        self.walk("D33 L D14 L D42 L2 D", "CHERRYGROVE_CITY", (36, 0))
        self.walk("D10 R2 D R5 D R6 D2 R15", "ROUTE29", (0, 14))
        self.east_to_new_bark()
        self.walk("D2 R10 D R16", "NEW_BARK_TOWN", (26, 17))
        self.gba.press(UP, 16)

    def fight_north(self, trainer, party=()):
        self.gba.press(UP, 16)
        self.fight(A, trainer, party)

    def walk_tower(self):
        # The middle, east, and west staircases connect disjoint parts of 1F/2F.
        self.walk("U8 L2 U5 L3", "SPROUT_TOWER_2F", (11, 14))
        self.walk("U R7 D R2", "SPROUT_TOWER_2F", (20, 14))
        self.fight_north(SAGE_NICO)
        self.walk("R U R2 U4 R", "SPROUT_TOWER_1F", (24, 9))
        self.walk("D L17 D L2", "SPROUT_TOWER_1F", (5, 11))
        self.fight_north(SAGE_CHOW)
        self.walk("D5 R", "SPROUT_TOWER_2F", (6, 16))
        self.walk("D11 R9", "SPROUT_TOWER_3F", (15, 27))
        self.walk("U R3", "SPROUT_TOWER_3F", (18, 26))
        self.fight_north(SAGE_JIN)
        self.walk("L U13 L5", "SPROUT_TOWER_3F", (12, 13))
        self.gba.press(UP, 16)
        self.talk("HorizonM2b_Text_TowerSilver")
        require(self.johto_flag(187), "Silver's tower scene did not complete")
        self.walk("L U3 R", "SPROUT_TOWER_3F", (12, 10))
        self.fight_north(ELDER_LI)
        require(self.johto_flag(195) and self.item_count(2, 686) == 1, "Elder Li did not award HM05 Flash")
        self.walk("D R D16 R2", "SPROUT_TOWER_2F", (15, 27))
        self.walk("L8 U11 L", "SPROUT_TOWER_1F", (6, 16))
        self.walk("R U7 R17", "SPROUT_TOWER_2F", (24, 9))
        self.walk("D5 L5 U L7 D L", "SPROUT_TOWER_1F", (10, 15))
        self.walk("D9 R3 D4 R2", "VIOLET_CITY", (39, 4))

    def checkpoint_story(self, species, counter):
        self.checkpoint("ROUTE30_MR_POKEMONS_HOUSE", 9, 8, UP)
        self.interact_north("Mystery Egg and Pokédex handoff")
        require(self.johto_flag(188), "Mr. Pokémon did not hand over the Mystery Egg")
        self.check_national_dex(species)

        self.warp("MAP_JOHTO_CHERRYGROVE_CITY", 63, 14)
        self.fight(RIGHT, SILVER, [(counter, 7, None)])
        self.checkpoint("NEW_BARK_TOWN_ELMS_LAB", 6, 6, UP)
        self.interact_north("return the Mystery Egg to Elm")
        require(self.johto_flag(228), "Johto prologue did not complete")
        self.checkpoint("SPROUT_TOWER_3F", 12, 10, UP)
        self.fight(A, ELDER_LI, [])
        self.checkpoint("VIOLET_CITY_GYM", 15, 5, UP)
        self.fight(A, FALKNER, [(16, 11, None), (17, 12, 355)])
        self.leave("VIOLET_CITY_GYM", (15, 27, DOWN), "VIOLET_CITY", "HorizonM2b_Text_PickupCall")

        self.checkpoint("VIOLET_CITY_MART", 6, 9, UP)
        self.interact_north("Assistant's Egg handoff")
        require(self.johto_flag(191) and not self.johto_flag(193), "Egg handoff sequence is out of order")
        self.leave("VIOLET_CITY_MART", (4, 10, DOWN), "VIOLET_CITY", "HorizonM2b_Text_Complete")
        self.checkpoint("NEW_BARK_TOWN", 26, 17, UP)

    def new_game_and_save(self):
        self.new_game()
        if self.starter == "fresh":
            require(self.follower() == 0, "A new game should have no follower before Elm")
            return self.save_game(2)

        selection, species, counter = STARTERS[self.starter]
        self.choose_starter(selection, species)
        require(self.starter_dex_flags(species) == [True, True], "Elm's starter is missing its Dex flags")
        self.train_starter()
        if self.starter == "cyndaquil":
            self.walk_story(species, counter)
        else:
            self.checkpoint_story(species, counter)
        self.check_pier()
        self.check_rewards()
        require(self.follower() == species, "Starter follower did not survive map transitions")
        return self.save_game(4)

    def check_continue_state(self):
        if self.starter == "fresh":
            require(self.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F") and self.follower() == 0,
                    "Fresh Continue changed the New Bark opening")
            return

        require(self.map_is("MAP_JOHTO_NEW_BARK_TOWN"), "Continue did not return to New Bark")
        _, species, _ = STARTERS[self.starter]
        require(self.follower() == species, "Continue did not restore the starter follower")
        # Continue need not restore the direction the player was facing.
        self.gba.press(UP, 16)
        self.check_pier()
        self.check_rewards()
        if self.starter == "cyndaquil":
            require(all(self.trainer_won(sage) for sage in SAGES) and self.item_count(2, 686) == 1,
                    "Continue lost Sage wins or HM05 Flash")
            return

        self.checkpoint("VIOLET_CITY_GYM", 15, 5, UP)
        self.talk("HorizonM2b_Text_FalknerRoost", forbidden="HorizonM2b_Text_Complete")
        self.checkpoint("VIOLET_CITY_MART", 6, 9, UP)
        self.talk("HorizonM2b_Text_AssistantRevisit", forbidden="HorizonM2b_Text_Complete")
        self.leave_without_announcement()
        for map_name, x, y, button in FRONTIERS:
            self.warp("MAP_JOHTO_" + map_name, x, y)
            self.gba.step(16, button)
            require(not self.field_control(), f"No frontier scene at {map_name} ({x}, {y})")
            self.finish_dialogue("HorizonM2b_Text_Frontier")
            require(self.tile() == (x, y) and self.map_is("MAP_JOHTO_" + map_name),
                    f"Frontier allowed departure at {map_name} ({x}, {y})")
        for town in ("CHERRYGROVE_CITY", "VIOLET_CITY"):
            self.checkpoint(town + "_POKEMON_CENTER_2F", 8, 7, UP)
            self.talk("HorizonM2b_Text_Frontier")
        require(self.read("gSaveCounter") == 1, "Revisits or link reception saved unexpectedly")
        self.check_rewards()

    def leave_without_announcement(self):
        self.warp("MAP_JOHTO_VIOLET_CITY_MART", 4, 10)
        self.gba.step(24, DOWN)
        self.wait(lambda: self.map_is("MAP_JOHTO_VIOLET_CITY") and self.field_control(),
                  "Violet return without completion message", 900)
        self.gba.step(45)
        require(self.field_control() and not self.message_is("HorizonM2b_Text_Complete"),
                "Violet City announced completion again")


def worker(phase, starter):
    directory = Path.cwd()
    require(directory.parent == Path("/tmp") and directory.name.startswith("gba-m2b-verify-")
            and phase in ("save", "continue") and starter in ("fresh", *STARTERS), "Invalid M2b verifier worker")
    rom = directory / ROM_NAME
    require(rom.with_suffix(".sav").exists() == (phase == "continue"), "Incorrect worker save state")
    gba = MGBA(rom)
    try:
        game = JohtoGame(gba, json.load(sys.stdin), starter)
        if phase == "save":
            snapshot = game.new_game_and_save()
            snapshot["follower"] = game.follower()
            if starter != "fresh":
                snapshot["rewards"] = game.reward_state()
                snapshot["party"] = [game.party(i).hex() for i in range(2)]
                snapshot["national_dex"] = game.check_national_dex(STARTERS[starter][1])
        else:
            # Snapshot the exact restored state before advancing field controls.
            snapshot = Game.continue_game(game)
            snapshot["follower"] = game.follower()
            if starter != "fresh":
                snapshot["rewards"] = game.reward_state()
                snapshot["party"] = [game.party(i).hex() for i in range(2)]
                snapshot["national_dex"] = game.check_national_dex(STARTERS[starter][1])
            game.check_continue_state()
    finally:
        gba.close()
    snapshot |= {"pid": os.getpid(), "mgba": gba.version}
    Path(f"{phase}.json").write_text(json.dumps(snapshot), encoding="utf-8")


def verify(rom, sha256, symbols, starter):
    with tempfile.TemporaryDirectory(prefix="gba-m2b-verify-", dir="/tmp") as temporary:
        directory = Path(temporary)
        shutil.copyfile(rom, directory / ROM_NAME)
        require(gba_build.digest(directory / ROM_NAME) == sha256, "ROM copy checksum mismatch")

        def run(phase):
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), "--worker", phase, starter],
                cwd=directory, input=json.dumps(symbols), text=True, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE, timeout=150,
            )
            require(result.returncode == 0, f"{starter} {phase} worker failed:\n{result.stderr}")
            return json.loads((directory / f"{phase}.json").read_text())

        saved = run("save")
        battery = (directory / ROM_NAME).with_suffix(".sav").read_bytes()
        record = flash_hzsv(battery, saved["save_counter"])
        require(record.hex() == saved["hzsv"], "FLASH1M HZSV differs from live HZSV")
        restored = run("continue")
        save_pid, restore_pid = saved.pop("pid"), restored.pop("pid")
        require(save_pid != restore_pid, "Save and Continue used the same process")
        for field, value in saved.items():
            require(restored[field] == value, f"Continue changed {field}")
        route = " (continuous field route, zero checkpoint warps)" if starter == "cyndaquil" else ""
        print(f"{starter}{route}: PASS mGBA {saved['mgba']} processes {save_pid} → {restore_pid}, "
              f"FLASH1M {len(battery):,} B, HZSV {len(record):,} B CRC32 {validate_hzsv(record):08x}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="published M2b bundle (defaults to the latest build)")
    parser.add_argument("--starter", choices=("all", "fresh", *STARTERS), default="all")
    parser.add_argument("--worker", nargs=2, metavar=("PHASE", "STARTER"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(*args.worker)
        return
    bundle = args.bundle
    if bundle is None:
        lock = json.loads((gba_build.ROOT / "config/gba-engine.lock.json").read_text())
        _, local = gba_build.private_paths(gba_build.ROOT, lock["base_engine"])
        artifacts = local / "artifacts/gba"
        bundle = artifacts / json.loads((artifacts / "latest.json").read_text())["path"]
    receipt = json.loads((bundle / "receipt.json").read_text())
    require(receipt["profile"] == "m2b", "Select a published M2b release bundle")
    rom = bundle / ROM_NAME
    elf = rom.with_suffix(".elf")
    sha256 = gba_build.digest(rom)
    require(sha256 == receipt["sha256"][rom.name] and gba_build.digest(elf) == receipt["sha256"][elf.name],
            "Release ROM or ELF differs from its build receipt")
    symbols = elf_symbols(elf.read_bytes(), SYMBOLS | CHECKPOINT_SYMBOLS) | MAP_IDS
    print(f"M2b release ROM SHA-256 {sha256}", flush=True)
    for starter in ("fresh", *STARTERS) if args.starter == "all" else (args.starter,):
        verify(rom, sha256, symbols, starter)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"M2b verification: {error}")
