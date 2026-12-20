#!/usr/bin/env python3
"""Audit the linked M5 Sinnoh story and play it in libmGBA at 3× scale."""

import argparse
import json
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba.pokedex_m164 import LABS
from ds_to_gba.sinnoh_campaign import DW, EVENTS, LEAGUE
from ds_to_gba.sinnoh_gyms import BARRY, GYMS, PREFIX
from ds_to_gba.sinnoh_story import GIFTS
from ds_to_gba.sinnoh_story_m5 import RETIRED
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m4_sinnoh_gyms_verify import set_slot, won
from gba_m4_sinnoh_verify import d022_inventory
from gba_m5_verify import (
    EXTRA, PROFESSORS, REGIONAL_CHAMPION_INTROS, SPEAR_PILLAR, add, assert_hall_caption,
    approach_gym_trainer, enter_canalave_gym, live_object, morti_gym_interact, morti_gym_walk, morti_sinnoh_actor,
    linked_world_totals, open_game, release, require, train, trainer_table_count,
)
from gba_m56_playtest import _elf_symbols, _read_flag, _set_hzsv_field_actions, parse_all_elf_map_symbols
from gba_m83_verify import GLYPHS, ROM_START, position_for
from gba_m83b_verify import StoryGame
from gba_m84_verify import linked_pickup_counts, palette_updates, set_flags
from gba_m84b_verify import battle_score, career_tier
from gba_m85_verify import LinkedMaps, audit_text, linked_text, palette_count
from gba_m8_verify import SYMBOLS, capture_pages, object_gfx, picture
from gba_save_restart_test import Game, HZSV_OFFSET, elf_symbols


OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m8_5b"
CORONET_6F = "MAP_SINNOH_MT_CORONET_6F"
DISTORTED_SUMMIT = "MAP_SINNOH_SPEAR_PILLAR_DISTORTED"
LEGENDARIES = ("BoundDialga", "BoundPalkia")
SUMMIT_HIDE_FLAG = 7  # FLAG_TEMP_7
MUS_OBTAIN_BADGE = 369
GIFT_ACTIONS = (5, 0, 10, 1, 2, 3, 9, 6)
SUPPORT = (
    "LibraryBarry", "LibraryAssistant", "AcuityBarry", "WindworksFamily", "SpearBarry",
    "SpearCynthia", "BoundDialga", "BoundPalkia", "GiratinaIntervention", "GravityCynthia",
    "LakeCue0", "LakeCue1", "LakeCue2", "BoulderReset0", "BoulderReset1", "BoulderReset2",
    "GravityWaterfall", "RockClimbHikerLost", "RockClimbHikerFound",
    "LibraryBarryBefore", "LibraryAssistantBefore", "LibraryBarryAfter", "LibraryAssistantAfter",
    "AcuityBarryBefore", "AcuityBarryAfter", "SpearBarryBefore", "SpearBarryAfter", "SpearBarrySafe",
    "SpearCynthiaAfter", "SpearPortalDirections",
)
LEADER_APPROACH = ((6, 6), (6, 5), (5, 4), (4, 4), (8, 6), (2, 3), (8, 3), (5, 3))
INTRO_SCENES = {
    "JubilifeTag": (("JubilifeAssistant", ((0, "WOMAN_1"),)),),
    "Library": (("LibraryBarry", ("LibraryBarry",)), ("LibraryQuake", ()),
                ("LibraryAssistant", ("LibraryAssistant",))),
    "AcuityWitness": (("AcuityBarryScene", ("AcuityBarry",)),),
    "Assembly": (("AssemblyCyrus", ((0, "HORIZON_CYRUS"),)),),
    "SummitGrunts": (("SummitBarry", ((0, "HORIZON_BARRY"),)),),
    "SpearTag": (("SpearJupiter", ("SpearJupiter",)), ("SpearBarry", ("SpearBarry",))),
}
AFTER_SCENES = {
    "EternaJupiter": (("EternaBikeOwner", ((0, "MAN_2"),)),),
    "VeilstoneTag": (("VeilstoneLooker", ((0, "HORIZON_LOOKER"),)),),
    "ReleaseTrio": (("ReleaseTrioFlight", ((0, "SPECIES(UXIE)"), (1, "SPECIES(MESPRIT)"),
                                         (2, "SPECIES(AZELF)"))),),
    "DistortionCyrus": (("DistortionCynthiaArrival", ("DistortionCynthia",)),),
}


def label(suffix):
    return PREFIX + suffix + "Text"


def raw_at(rom, address, size):
    start = address - ROM_START
    require(0 <= start <= len(rom) - size, f"Unlinked ROM address {address:#x}")
    return rom[start:start + size]


def expected_labels():
    suffixes = set(SUPPORT) | {
        "MineRoark", "ContestFantina", "Flint", "LighthouseVolkner", "Giratina", "GiratinaLocked",
        "GiratinaDone", "LeagueEntry", "LeagueEntryLocked", "HallOfFame", "HallOfFameLocked",
        "GymRegionalGreeting", "GymWorldGreeting", "LeagueCynthiaRegionalChampion",
        "LeagueCynthiaWorldChampion",
    }
    for name, _, _, _, _, _, _, a, b, _, _ in EVENTS:
        suffixes.update(name + kind for kind in ("Intro", "Result", "Locked", "Done"))
        if a:
            suffixes.add(name + "Defeat")
        if b:
            suffixes.add(name + "DefeatB")
    for name, *_ in GIFTS:
        suffixes.update("Gift" + name + branch for branch in ("First", "Candy", "Locked", "Done", "Full"))
    for name, *_ in GYMS:
        suffixes.update("Leader" + name + branch for branch in (
            "Intro", "Defeat", "Badge", "TM", "Rematch", "RematchDefeat", "AfterRematch", "Revisit", "Locked",
        ))
    for name, *_ in BARRY:
        suffixes.update("Barry" + name + branch for branch in ("Intro", "Defeat", "Done"))
    for name in LEAGUE:
        suffixes.update("League" + name + branch for branch in ("Intro", "Defeat", "Won", "Locked", "Done"))
    return {label(suffix) for suffix in suffixes}


def audit(rom, elf, ids, receipt, checks):
    world = receipt["conversion"]["m5_world"]
    living = world["sinnoh_living"]
    measured = receipt["measured"]
    story = world["sinnoh_story"]
    require(len(rom) == measured["rom_file_bytes"]
            and ids["__rom_end"] - ROM_START == measured["rom_used_bytes"] < 30 * 1024**2
            and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["hzsv_v3_bytes"] == 1024, "Linked ROM or SaveBlock1 budget changed")
    add(checks, "Linked ROM and SaveBlock1 hardware budgets", **measured)

    if "m165" in world:
        # The lit pads in M16.5 replaced doors after the living-world census.
        from ds_to_gba.sinnoh_gyms_m5 import LAMP_TEXT
        lamp = "HorizonSinnoh_Lamp0Text"
        rows = linked_text(rom, ids, lamp)
        require(" ".join("".join(GLYPHS[c] for c in row) for row in rows)
                == LAMP_TEXT[0].replace("above one door.", "on one pad."), "Hearthome lamp directions")
        living = living | {"legacy_widths": living["legacy_widths"] | {lamp: 178}}
    audit_text(rom, ids, living, checks)
    # Audit every Sinnoh script text symbol as well as the map and opening
    # dialogues identified by M8.5a, including local assembler labels.
    checked = set(living["legacy_widths"]) | set(living["text_labels"])
    emitted = {name for name in ids if name.startswith(PREFIX) and (name.endswith("Text")
                                                                  or name.endswith("_Text"))}
    require(expected_labels() <= emitted <= checked,
            f"Missing or unaudited story texts: {sorted((expected_labels() - emitted) | (emitted - checked))}")
    glyphs = GLYPHS | {0x06: "É", 0xB0: "…"}
    for symbol in sorted(checked):
        rows = linked_text(rom, ids, symbol)
        decoded = " ".join("{STR_VAR_1}".join("".join(glyphs.get(c, " ") for c in part)
                                            for part in row.split(b"\xfd\x02")) for row in rows)
        normalized = " ".join(decoded.casefold().split())
        require(not any(stub.casefold() in normalized for stub in RETIRED), f"{symbol}: retired story text")
    require("HorizonSinnoh_GiftReceivedText" not in emitted, "Shared pre-M5 reward text is still linked")
    add(checks, "All Sinnoh campaign, Gym, Barry, gift, support and League text links with zero retired stubs",
        labels=len(checked), story_labels=len(emitted), retired_instances=sum(story["retired"].values()),
        retired_patterns=len(RETIRED), remaining_stubs=0,
        max_line_px=living["max_line_px"])

    maps = LinkedMaps(rom, elf, ids)
    map_flags, count = linked_pickup_counts(rom, elf, ids)
    if "sinnoh_items" in world:
        virtual = [r["flag_id"] for region in ("kanto", "johto", "sinnoh")
                   for kind in ("visible", "hidden") for r in world[region + "_items"][kind]
                   if 0x1000 <= r["flag_id"] < 0x14C0]
        require(len(virtual) == len(set(virtual)) == 794 and all(map_flags[f] == 1 for f in virtual)
                and not map_flags[0x10FF] and SUMMIT_HIDE_FLAG not in virtual, "M15 item flag collision")
    require(count == linked_world_totals(world)[0], "Sinnoh campaign map roster differs from the receipt")
    require(not map_flags[SUMMIT_HIDE_FLAG], "The summit hide flag aliases a linked map event")
    add(checks, "Spear Pillar's temporary hide flag is unused by every linked map template", maps=count)
    latest = palette_updates(world)
    palettes = {k: latest.get(k, v) for k, v in living["obj_palettes"].items()}
    require(len(palettes) == 355, "Expected the complete Sinnoh map palette census")
    for name, staged in palettes.items():
        actual = palette_count(rom, ids, maps.rows(name)[0])
        require(actual == staged <= 14, f"{name}: linked palette count {actual}, staged {staged}")
    for phase, size in (("sinnoh_m94a", 16), ("sinnoh_m94b", 40)):
        if phase not in world:
            continue
        expanded = {k: latest.get(k, v) for k, v in world[phase]["obj_palettes"].items()}
        require(len(expanded.keys() - palettes.keys()) == size,
                "Incomplete Sinnoh expansion palette census")
        for name, staged in expanded.items():
            require(palette_count(rom, ids, maps.rows(name)[0]) == staged <= 14, f"{name}: OBJ palette mismatch")
        palettes = palettes | expanded
    for phase, size in (("m166", 3), ("m186", 3)):
        if phase not in world:
            continue
        additions = {k: latest[k] for k in world[phase]["palettes"]
                     if k.startswith("MAP_SINNOH_") and k not in palettes}
        require(len(additions) == size, f"Incomplete {phase} palette census")
        for name, staged in additions.items():
            require(palette_count(rom, ids, maps.rows(name)[0]) == staged <= 14, f"{name}: OBJ palette mismatch")
        palettes.update(additions)
    cuts = story["scene_obj_palettes"]
    require(cuts and cuts.keys() <= palettes.keys() and max(cuts.values()) <= 14,
            "Sinnoh scene palettes exceed 14")
    add(checks, f"All {len(palettes)} linked Sinnoh maps and authored scene casts stay within the OBJ palette cap",
        maximum=max(max(palettes.values()), max(cuts.values())), scene_maps=len(cuts))
    require(world["sinnoh_polish"]["retained_horizon_maps"] == 21,
            "The complete set of 21 Platinum special maps was not retained")
    add(checks, "All 21 Platinum special maps are retained")

    # Confirm that every reward entry uses the native result item to branch,
    # and verify that no rematch body clears the leader's original victory.
    compare_candy = struct.pack("<BHH", ids["SCR_OP_COMPARE_VAR_TO_VALUE"], 0x8005, ids["ITEM_RARE_CANDY"])
    script_addresses = sorted(set(ids[name] for name in ids if name.startswith(PREFIX) and ids[name] >= ROM_START))

    def script(name):
        start = ids[PREFIX + name]
        end = next(address for address in script_addresses if address > start)
        return raw_at(rom, start, end - start)

    for name, *_ in GIFTS:
        require(compare_candy in script("Gift" + name), f"{name}: gift never compares VAR_0x8005 to Rare Candy")
    for index, (name, *_) in enumerate(GYMS):
        clear = struct.pack("<BH", ids["SCR_OP_CLEARTRAINERFLAG"], 1904 + index)
        require(clear not in script("Leader" + name + "Rematch"), f"{name}: rematch clears an earlier victory")
    add(checks, "All eight linked field gifts branch on the delivered item and Gym rematches preserve career wins")
    return maps


class SinnohStoryGame(StoryGame):
    def page(self, shot, out, file, suffix, *, key=0, frames=3600):
        text = label(suffix)
        self.wait(lambda: self.task("Task_DrawFieldMessage") is not None and self.literal_message_is(text),
                  file, frames, key)
        return capture_pages(self, shot, out, file, text)

    def visit(self, shot, out, entry, file, suffix):
        self.campaign_actor(entry)
        self.page(shot, out, file, suffix, key=A)
        self.settle(file, 3600)

    def prepare(self):
        self.prepare_campaign_party()
        self.set_fixture_moves((406, 0, 0, 0))  # Dragon Pulse has no Gen IV type immunity.

    def speaker(self, entry):
        lid = entry["local_id"]
        point = self.object_tile(lid)
        require(point is not None, f"{entry['script']} is missing while speaking")
        actor = self.visible_actor(lid, point)
        require(object_gfx(actor) == entry["gfx"], f"{entry['script']} is using the wrong field graphics")
        sprite = self.gba.read(self.symbols["gSprites"] + 68 * actor[35], 68)
        x, y, dx, dy, left, top = struct.unpack_from("<hhhhbb", sprite, 0x20)
        if sprite[62] & 2:
            dx += struct.unpack("<h", self.gba.read(self.symbols["gSpriteCoordOffsetX"], 2))[0]
            dy += struct.unpack("<h", self.gba.read(self.symbols["gSpriteCoordOffsetY"], 2))[0]
        require(0 <= x + dx + left < x + dx - left <= 240 and 0 <= y + dy + top < y + dy - top <= 112,
                f"{entry['script']} is off screen or obscured by the dialogue box")

    def staged(self, slot, graphic):
        prefix = "OBJ_EVENT_GFX_"
        gfx = (0x4000 | self.symbols["SPECIES_" + graphic[8:-1]] if graphic.startswith("SPECIES(")
               else self.symbols[prefix + graphic])
        self.speaker(dict(local_id=224 + slot, gfx=gfx, script=graphic))

    def badge_fanfare(self, suffix):
        music = self.gba.read(self.symbols["gSongTable"] + MUS_OBTAIN_BADGE * 8, 8)
        song, player, _ = struct.unpack("<IHH", music)
        music_info = self.gba.read32(self.gba.core, self.symbols["gMPlayTable"] + player * 12)
        self.wait(lambda: self.task("Task_Fanfare") is not None and self.literal_message_is(label(suffix))
                  and self.gba.read32(self.gba.core, music_info) == song, "native MUS_OBTAIN_BADGE", 24000, A)


def linked_actor(entry, conversion, maps, ids):
    entry = morti_sinnoh_actor(entry, conversion)
    if entry["script"].startswith(("HorizonSinnoh_ClockTrainer", "HorizonSinnoh_TerraceTrainer")):
        actor, = (a for a in conversion["m5_world"]["sinnoh_parity"]["actors"]
                  if a["map"] == entry["map"] and (a["x"], a["y"]) == (entry["x"], entry["y"]))
        entry = entry | actor
    candidates = [row for row in maps.rows(entry["map"])[0] if row[-2] == ids[entry["script"]]]
    if len(candidates) > 1:
        candidates = [row for row in candidates if (row[2], row[3]) == (entry["x"], entry["y"])]
    require(len(candidates) == 1, f"{entry['map']}: expected one actor for {entry['script']}, got {len(candidates)}")
    lid, gfx, x, y, *_ = candidates[0]
    return entry | dict(local_id=lid, gfx=gfx, x=x, y=y)


def registries(conversion, maps, ids):
    runtime = conversion["m4_sinnoh_runtime"]
    campaign = runtime["campaign_registry"]["actors"]
    # M8.5a routed the debrief through the permanent Rowan after the prologue.
    campaign = campaign | {
        "RowanDebrief": campaign["RowanDebrief"] | {"script": "HorizonM3_Rowan"},
        "VerityMarsLow": campaign["VerityMarsLow"] | {"script": PREFIX + "VerityMars"},
    }
    gyms = runtime["gym_registry"]["actors"]
    gyms = gyms | {"RoarkDemoRock": {"map": gyms["MineRoark"]["map"], "script": PREFIX + "RoarkDemoRock"}}
    sets = (campaign, gyms, runtime["gift_registry"])
    campaign, gyms, gifts = ({name: linked_actor(entry, conversion, maps, ids) for name, entry in entries.items()}
                             for entries in sets)
    spear = campaign["SpearTag"]
    jupiter, = (row for row in maps.rows(spear["map"])[0] if row[1] == ids["OBJ_EVENT_GFX_HORIZON_JUPITER"]
                and row[-2] == ids[spear["script"]])
    campaign["SpearJupiter"] = dict(spear, script="HorizonSinnoh_SpearTag (Jupiter)", local_id=jupiter[0],
                                   gfx=jupiter[1], x=jupiter[2], y=jupiter[3])
    return campaign, gyms, gifts


def guest(game, home=KANTO, *, before_departure=None):
    game.begin(home, starter=1)
    game.qualify(home)
    if home == JOHTO:
        game.qualify_johto_checkpoint()
    game.at(PROFESSORS[home])
    game.grant_pass(home)
    if before_departure is not None:
        before_departure()
    game.at(game.piers[home])
    game.sail(home, SINNOH, first=True)
    game.visit_sinnoh()
    train(game)
    from gba_m85_verify import clear_sinnoh
    clear_sinnoh(game)


def gym_introduction(game, shot, out, actors, checks, name, bit):
    entry = actors[name]
    game.campaign_actor(entry)
    game.page(shot, out, name.lower(), name, key=A)
    game.speaker(entry)
    if name == "MineRoark":
        rock = actors["RoarkDemoRock"]
        game.page(shot, out, "mine-roark-rock-smash", "MineRoarkDemo", key=A)
        game.speaker(rock)
        game.page(shot, out, "mine-roark-departure", "MineRoarkDeparture", key=A)
        game.speaker(entry)
        require(not live_object(game, rock["local_id"]), "Roark's demonstration did not remove the rock")
    elif name == "LighthouseVolkner":
        game.page(shot, out, "lighthouse-volkner-challenge", "LighthouseVolknerChallenge", key=A)
        game.speaker(entry)
    game.settle(name, 3600)
    require(game.flag(SINNOH, bit), f"{name}: meeting receipt missing")
    if name != "Flint":
        require(not live_object(game, entry["local_id"]), f"{name}: actor did not leave")
    add(checks, f"Native {name} meeting records its own Sinnoh story receipt", receipt=bit)


def solve_gym(game, room, badge, gym_actors, shot, out, conversion):
    if badge in (0, 1):
        game.warp(room, 6, 13 if badge == 0 else 17)
        prefix, count, first_id = ("TerraceTrainer", 2, 1970) if badge == 0 else ("ClockTrainer", 3, 1967)
        for i in range(count):
            name = prefix + str(i)
            actor = gym_actors[name]
            game.prepare()
            key = approach_gym_trainer(game, actor, first_id+i)
            capture_pages(game, shot, out, name.lower(), actor["script"] + "_Intro", key=key)
            game.start_trainer(shot, out, name.lower(), first_id + i)
            game.battle_win(name)
            require(won(game, first_id + i - 1903), f"{name}: victory did not persist")
    elif badge == 2:
        rooms = ("MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM", "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
                 "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_2", room)
        game.warp(rooms[0], 5, 6)
        for i, destination in enumerate(rooms[1:]):
            morti_gym_interact(game, (5, 6))
            x = 3 if i == 1 else 5
            morti_gym_walk(game, (x, 3))
            game.probe_step([], f"Fantina lit door {i + 1}", UP, destination, (5, 7), 0,
                            facing=DOWN, settle=180)
    elif badge == 3:
        game.warp(room, 5, 26)
        for x in (8, 11):
            for y in (17, 15, 13):
                morti_gym_interact(game, (x, y))
    elif badge == 4:
        game.warp(room, 8, 17)
        for point, facing, x in (((3, 17), UP, 3), ((8, 11), RIGHT, 8), ((13, 9), RIGHT, 13)):
            morti_gym_interact(game, point, facing)
            if game.tile() != (x, 9):
                morti_gym_walk(game, (x, 9))
    elif badge == 5:
        enter_canalave_gym(game, conversion)
    elif badge == 6:
        game.warp(room, 8, 24)
        for i, x in enumerate((6, 10)):
            morti_gym_walk(game, (x, 20))
            game.probe_step([], f"Candice snowball {i + 1}", UP, room, (x, 8), 3, settle=240)
            if i == 0:
                game.probe_step([], "Candice return slide", DOWN, room, (x, 20), 3, settle=240)
    elif badge == 7:
        rooms = [f"MAP_SINNOH_SUNYSHORE_CITY_GYM_ROOM_{i}" for i in (1, 2, 3)]
        game.warp(rooms[0], 4, 19)
        for i, x in enumerate((4, 7, 1)):
            for _ in range(i + 1):
                morti_gym_interact(game, (5, 17))
            morti_gym_walk(game, (x, 8))
            game.probe_step([], f"Volkner gear bridge {i + 1}", UP, rooms[i], (x, 7), 3)
            if i < 2:
                morti_gym_walk(game, (4, 3))
                game.face_for_step(UP)
                game.gba.press(UP, 8)
                game.wait(lambda: game.map_is(rooms[i + 1]) and game.field_control(), "next gear room", 1800)


def gym(game, shot, out, actors, checks, badge, conversion):
    name, _, _, tm, _, _ = GYMS[badge]
    suffix = "Leader" + name
    entry = actors[suffix]
    file = name.lower()
    before = game.badges()[SINNOH]
    solve_gym(game, entry["map"], badge, actors, shot, out, conversion)
    morti_gym_walk(game, LEADER_APPROACH[badge])
    game.face_for_step(UP)
    game.prepare()
    game.page(shot, out, file + "-gym-intro", suffix + "Intro", key=A)
    game.speaker(entry)
    game.start_trainer(shot, out, file + "-gym", 1904 + badge)
    battle_score(game, checks, name, "SINNOH_GYM")
    game.badge_fanfare(suffix + "Badge")
    game.page(shot, out, file + "-badge-fanfare", suffix + "Badge")
    game.page(shot, out, file + "-tm", suffix + "TM", key=A)
    game.battle_win(name)
    require(game.badges()[SINNOH] == before | (1 << badge) and game.flag(SINNOH, 176 + badge)
            and won(game, badge + 1) and game.item_count(2, game.symbols["ITEM_TM_" + tm]) == 1,
            f"{name}: native Gym win did not record its badge and TM")
    add(checks, f"{name}: native puzzle, battle, badge fanfare and TM explanation", trainer=1904 + badge, tm=tm)


def rematch(game, shot, out, actor, checks):
    badge_mask = game.badges()[SINNOH]
    slot, trainer = 1, 1904
    require(won(game, slot), "Roark's first win is missing before the revisit")
    game.campaign_actor(actor)
    game.page(shot, out, "roark-revisit", "LeaderRoarkRevisit", key=A)
    game.yes("Decline the first Roark rematch offer", accept=False, advance=True)
    game.settle("Roark revisit")
    for tier, greeting, accept in ((1, "Regional", True), (2, "World", False)):
        career_tier(game, tier)
        game.campaign_actor(actor)
        game.prepare()
        game.page(shot, out, f"roark-{greeting.lower()}-champion", "Gym" + greeting + "Greeting", key=A)
        game.page(shot, out, f"roark-{greeting.lower()}-rematch-prompt", "LeaderRoarkRematch", key=A)
        game.yes("Roark rematch", accept=accept, advance=True)
        if accept:
            game.start_trainer(shot, out, "roark-rematch", trainer)
            game.page(shot, out, "roark-rematch-victory", "LeaderRoarkAfterRematch", key=A, frames=24000)
            game.battle_win("Roark rematch")
        else:
            game.settle("decline World Champion rematch")
    career_tier(game, 0)
    game.campaign_actor(actor)
    game.prepare()
    game.set_fixture_moves((153, 0, 0, 0))  # Explosion creates a native rematch loss.
    party = game.symbols["gParties"]
    game.write(party + 86, struct.pack("<7H", *([1] * 7)))
    for i in range(1, 6):
        game.write(party + 100 * i + 86, b"\x00\x00")
    game.page(shot, out, "roark-second-rematch-prompt", "LeaderRoarkRematch", key=A)
    game.yes("Roark second rematch", advance=True)

    def launched():
        require(won(game, slot), "Roark's career victory disappeared during a repeat rematch")
        return game.callback("CB2_InitBattle")

    game.wait(launched, "Roark second rematch entry", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == trainer, "Repeat rematch changed opponent")
    game.settle("Roark rematch loss", 24000)
    require(game.read("gBattleOutcome", 8) == 2 and won(game, slot) and game.badges()[SINNOH] == badge_mask
            and game.item_count(2, game.symbols["ITEM_TM_STEALTH_ROCK"]) == 1,
            "Roark's repeated rematch changed his career outcome or duplicated the reward")
    add(checks, "Repeat Roark rematches acknowledge both Champion titles and preserve the original win through a loss")


def barry(game, shot, out, entry, checks, stage):
    name = "Barry" + BARRY[stage][0]
    file = "barry-" + BARRY[stage][0].lower()
    trainer = 1917 + stage
    game.campaign_actor(entry)
    game.prepare()
    game.page(shot, out, file + "-intro", name + "Intro", key=A)
    game.speaker(entry)
    game.start_trainer(shot, out, file, trainer, portrait=True)
    battle_score(game, checks, name, "SINNOH_RIVAL")
    game.page(shot, out, file + "-reflection", name + "Done", key=A, frames=24000)
    game.battle_win(name)
    require(won(game, trainer - 1903), f"{name}: career defeat bit missing")
    add(checks, f"Barry {BARRY[stage][0]}: visible rival, native duel and individual reflection", trainer=trainer)


def gift(game, shot, out, actors, checks, name, *, repeat=False):
    index = next(i for i, row in enumerate(GIFTS) if row[0] == name)
    entry = actors[name]
    bit = 1 << GIFT_ACTIONS[index]
    mask = struct.unpack_from("<H", game.record(), 404)[0]
    require(bool(mask & bit) == repeat and not game.flag(SINNOH, entry["receipt"]), f"{name}: wrong gift fixture")
    candy = game.symbols["ITEM_RARE_CANDY"]
    gift_entry = struct.Struct("<HHB3x")
    _, normal_item, action = gift_entry.unpack(game.gba.read(
        game.symbols["sSinnohGifts"] + index * gift_entry.size, gift_entry.size))
    require(action == GIFT_ACTIONS[index], f"{name}: linked field action is incorrect")
    delivered = candy if repeat else normal_item
    before = dict(d022_inventory(game))
    moves = [unpack_mon(game.party(i))[-1] for i in range(6)]
    game.campaign_actor(entry)
    branch = "Candy" if repeat else "First"
    game.page(shot, out, f"gift-{name.lower()}-{branch.lower()}", "Gift" + name + branch, key=A)
    if entry["mirror"] is None:
        game.speaker(entry)
    require(game.read("gSpecialVar_0x8005", 16) == delivered, f"{name}: dialogue does not match delivered item")
    game.settle(name)
    before[delivered] = before.get(delivered, 0) + 1
    require(dict(d022_inventory(game)) == before
            and struct.unpack_from("<H", game.record(), 404)[0] == mask | bit
            and game.flag(SINNOH, entry["receipt"]) and moves == [unpack_mon(game.party(i))[-1] for i in range(6)],
            f"{name}: wrong inventory, acquisition receipt, or team slots changed")
    if entry["mirror"] is not None:
        require(not live_object(game, entry["local_id"]), f"{name}: collected item ball stayed live")
    add(checks, f"{name}: {'pre-learned action earns a Rare Candy' if repeat else 'new field action needs no team move'}",
        item=delivered, receipt=entry["receipt"])


def phases(game, shot, out, cast, scenes):
    for suffix, speakers in scenes:
        game.page(shot, out, "scene-" + suffix.lower(), suffix, key=A, frames=8000)
        for speaker in speakers:
            if isinstance(speaker, str):
                game.speaker(cast[speaker])
            else:
                game.staged(*speaker)


def spear_scene(game, shot, out, cast, *, suffix=""):
    game.page(shot, out, "scene-spear-cyrus" + suffix, "SpearCyrus", key=A, frames=26000)
    game.staged(0, "HORIZON_CYRUS")
    require(game.physical_state()["camera_position"][1] == 7, "The Spear Pillar camera missed the altar")
    game.page(shot, out, "story-speartag-resolution" + suffix, "SpearTagResult", key=A, frames=26000)
    game.speaker(cast["BoundDialga"])
    require(not live_object(game, cast["BoundPalkia"]["local_id"]), "Palkia loaded during Dialga's shot")
    game.page(shot, out, "scene-spear-palkia" + suffix, "BoundPalkia", key=A)
    game.speaker(cast["BoundPalkia"])
    require(not live_object(game, cast["BoundDialga"]["local_id"]), "Dialga loaded during Palkia's shot")
    game.page(shot, out, "scene-spearrift" + suffix, "SpearRift", key=A)
    game.staged(1, "SPECIES(GIRATINA_ORIGIN)")
    game.staged(0, "HORIZON_CYRUS")
    require(not any(live_object(game, cast[name]["local_id"]) for name in LEGENDARIES),
            "A released legendary loaded during Giratina's shot")
    game.page(shot, out, "scene-spear-portal-directions" + suffix, "SpearPortalDirections", key=A, frames=8000)


def assert_cleared_altar(game, cast):
    require(game.map_is(SPEAR_PILLAR) and game.tile() == (14, 9) and game.flag(SINNOH, 175),
            "The player did not reach the resolved Spear Pillar altar")
    require(_read_flag(game, SUMMIT_HIDE_FLAG) and
            all(live_object(game, cast[name]["local_id"]) is None for name in LEGENDARIES),
            "A released legendary reappeared at the altar")


def continue_at_cleared_altar(private, ids, out, cast, before):
    game, shot = open_game(private, ids, SinnohStoryGame)
    checks = []
    try:
        require(Game.continue_game(game) == before, "Cold Continue lost the saved altar position or story state")
        game.gba.step(32)
        assert_cleared_altar(game, cast)
        picture(shot, out, "spear-pillar-cleared-altar-cold-continue")
        add(checks, "Cold Continue derives the altar hide state from receipt 175 even with the temporary flag cleared")
        rowan_revisit(game, shot, out, cast["RowanDebrief"], checks, "world", "HorizonM5_Text_ProfessorWorldChampion")
        career_tier(game, 1)
        if "HorizonM97_RowanLeagueText" in ids:
            game.campaign_flag(SINNOH, 203, True)
        rowan_revisit(game, shot, out, cast["RowanDebrief"], checks, "regional", "HorizonM5_Text_ProfessorChampion")
    finally:
        game.gba.close()
    return checks


def save_at_old_charm_placement(private, ids, actor):
    game, _ = open_game(private, ids, SinnohStoryGame)
    try:
        guest(game)
        game.campaign_flag(SINNOH, 142, True)
        game.at((actor["map"], 26, 64, UP))
        require(game.object_tile(actor["local_id"]) == (26, 63), "Cynthia's clear-path save fixture failed to load")
        # Restore the previous active-object coordinates before writing the battery save.
        game.run_fixture(struct.pack("<BHHH", ids["SCR_OP_SETOBJECTXY"], actor["local_id"], 25, 63))
        require(game.object_tile(actor["local_id"]) == (25, 63), "Failed to seed Cynthia's original grass position")
        return native_save(game)
    finally:
        game.gba.close()


def continue_at_old_charm_placement(private, ids, out, actor, saved):
    game, shot = open_game(private, ids, SinnohStoryGame)
    checks = []
    try:
        require(Game.continue_game(game) == saved, "Continue lost the pre-handoff Route 210 position or state")
        require(game.object_tile(actor["local_id"]) == (26, 63), "Continue left Cynthia on the old long-grass tile")
        game.page(shot, out, "story-oldcharm-legacy-continue-intro", "OldCharmIntro", key=A)
        game.speaker(actor)
        game.settle("Old Charm after Continue")
        require(game.flag(SINNOH, 143), "Cynthia did not deliver the Old Charm after Continue")
        add(checks, "A cold Continue puts the saved Route 210 Cynthia on the clear path for the handoff")
    finally:
        game.gba.close()
    return checks


def summit_passage(game, shot, out, cast, checks):
    morti_gym_walk(game, (14, 9))
    assert_cleared_altar(game, cast)
    picture(shot, out, "spear-pillar-cleared-altar")
    add(checks, "Walking back to the altar after the rift finds Dialga and Palkia gone")

    morti_gym_walk(game, (14, 48))
    game.face_for_step(DOWN)
    game.wait(lambda: game.map_is(CORONET_6F) and game.field_control(), "return down to Coronet 6F", 1800, DOWN)
    require(not _read_flag(game, SUMMIT_HIDE_FLAG), "Spear Pillar hide flag leaked out of the map")
    morti_gym_walk(game, (6, 4))
    game.face_for_step(UP)
    game.wait(lambda: game.map_is(DISTORTED_SUMMIT) and game.field_control(), "re-enter at the distorted summit", 1800, UP)
    morti_gym_walk(game, (cast["SpearCynthia"]["x"], cast["SpearCynthia"]["y"] + 1))
    game.face_for_step(UP)
    game.page(shot, out, "story-spear-cynthia", "SpearCynthia", key=A)
    game.speaker(cast["SpearCynthia"])
    game.settle("Cynthia by the distorted portal")
    add(checks, "The same Coronet 6F door leads back up to Cynthia at the distorted summit")


def library_visits(game, shot, out, actors, checks, phase, suffix):
    crisis = game.flag(SINNOH, 147)
    resolved = game.flag(SINNOH, 198) or game.flag(SINNOH, 199)
    require(suffix == ("After" if resolved else "" if crisis else "Before"), "Wrong library story checkpoint")
    for name in ("LibraryBarry", "LibraryAssistant"):
        actor = actors[name]
        game.campaign_actor(actor)
        game.page(shot, out, "library-" + name.removeprefix("Library").lower() + "-" + phase, name + suffix, key=A)
        game.speaker(actor)
        game.settle(name)
    add(checks, f"Barry and the Assistant use their {phase} Library 3F dialogue",
        meeting=crisis, spring=game.flag(SINNOH, 198), debrief=game.flag(SINNOH, 199))


def rowan_revisit(game, shot, out, actor, checks, title, greeting):
    require(game.flag(SINNOH, 199), "Rowan's lab revisit requires the recorded debrief")
    game.campaign_actor(actor)
    game.gba.press(A)
    game.wait(lambda: game.task("Task_DrawFieldMessage") is not None, "Rowan's first lab dialogue", 1800)
    if game.flag(SINNOH, 203) and "HorizonM164_TurtwigText" in game.symbols:
        # After graduation the two remaining starters are offered first.
        # Decline both with B to reach Rowan's title-specific dialogue.
        choice = int(game.flag(SINNOH, 229)) + 2 * int(game.flag(SINNOH, 230))
        require(1 <= choice <= 3, "Missing original Sinnoh starter")
        for index, name in enumerate(LABS[SINNOH][2], 1):
            if index == choice:
                continue
            prompt = "HorizonM164_" + name + "Text"
            require(game.literal_message_is(prompt), f"Missing Rowan starter offer: {name}")
            game.yes(name, accept=False, advance=True)
            game.wait(lambda: game.task("Task_DrawFieldMessage") is not None, "Rowan follow-up", 1800)
        add(checks, "Declining both of Rowan's graduate starters returns to the Champion greeting")
    require(game.literal_message_is(greeting), f"Rowan did not greet the {title} Champion before his debrief follow-up")
    capture_pages(game, shot, out, f"rowan-{title}-champion-post-debrief-greeting", greeting)
    game.speaker(actor)
    follow_up = label("RowanDebriefDone")
    if "HorizonM97_RowanLeagueText" in game.symbols:
        require(game.badges()[SINNOH] == 0xFF, "Expected the Beacon Badge on Rowan's revisit")
        follow_up = "HorizonM97_RowanLeagueText" if game.flag(SINNOH, 203) else "HorizonM97_RowanBeaconText"
    capture_pages(game, shot, out, f"rowan-{title}-champion-post-debrief-revisit", follow_up, key=A)
    game.speaker(actor)
    game.settle("Rowan lab revisit")
    add(checks, f"Rowan greets the {title} Champion before his post-debrief lab dialogue")


def event(game, shot, out, actors, world, checks, name, *, visible=()):
    _, _, _, _, receipt, _, _, a, b, partner, _ = next(row for row in EVENTS if row[0] == name)
    entry = actors["VerityMarsLow" if name == "VerityMars" else name]
    require(not game.flag(SINNOH, receipt), f"{name}: story receipt was already set")
    file = "story-" + name.lower()
    if name == "ReleaseTrio":
        # Approach from the east after moving north, so a follower can
        # occupy Uxie's other nearby staging tile behind the player.
        game.warp(entry["map"], 14, 6)
        morti_gym_walk(game, (14, 5))
        game.face_for_step(LEFT)
    else:
        game.campaign_actor(entry)
    approach = game.tile()
    if a:
        game.prepare()
        if name == "SpearTag":
            # The A-only driver cannot pick a replacement if the lead
            # faints. Swift hits both commanders' leads before either
            # Golbat can confuse the fixture or disrupt its targeting.
            game.set_fixture_moves((129, 0, 0, 0))
    game.page(shot, out, file + "-intro", name + "Intro", key=A)
    for speaker in visible:
        game.speaker(actors[speaker])
    if name == "OldCharm":
        entry = actors[name]
        point = game.object_tile(entry["local_id"])
        require(point == (entry["x"], entry["y"]) and game.attribute(point) & 0xFF == 0,
                "Cynthia's Old Charm handoff tile is off the clear path")
        game.speaker(entry)
        require((out / f"{file}-intro-p1.png").is_file(), "Missing the first page of Cynthia's handoff")
        add(checks, "Cynthia is fully visible on the clear path during her Old Charm handoff", tile=point)
    if name == "VeilstoneTag":
        game.staged(0, "HORIZON_GALACTIC_GRUNT_M")
        game.staged(1, "HORIZON_GALACTIC_GRUNT_F")
    phases(game, shot, out, actors, INTRO_SCENES.get(name, ()))
    if a:
        game.start_trainer(shot, out, file, a)
        params = game.gba.read(game.symbols["gTrainerBattleParameter"], 40)
        if b:
            partner_index = {"ASSISTANT": 2, "BARRY": 3}[partner]
            require(game.read("gBattleTypeFlags") & 0x400000
                    and game.read("gPartnerTrainerId", 16) == trainer_table_count(world) + partner_index
                    and struct.unpack_from("<H", params, 17)[0] == b,
                    f"{name}: wrong linked tag partner or second opponent")
        require(struct.unpack_from("<I", params, 8)[0] == game.symbols[label(name + "Defeat")]
                and (not b or struct.unpack_from("<I", params, 23)[0] == game.symbols[label(name + "DefeatB")]),
                f"{name}: battle uses the wrong personalized defeat dialogue")
    if name == "SpearTag":
        spear_scene(game, shot, out, actors)
    else:
        game.page(shot, out, file + "-resolution", name + "Result", key=A, frames=26000)
        if name == "ReleaseTrio":
            for slot, species in enumerate(("UXIE", "MESPRIT", "AZELF")):
                game.staged(slot, f"SPECIES({species})")
        phases(game, shot, out, actors, AFTER_SCENES.get(name, ()))
    game.settle(name, 6000)
    if name == "SpearTag":
        game.assert_camera(game.physical_state(), "Spear Pillar battle approach")
        require(game.tile() == approach, "Spear Pillar moved the player during the altar pan")
    if a:
        require(game.read("gBattleOutcome", 8) == 1 and won(game, a - 1903)
                and (not b or won(game, b - 1903)), f"{name}: villain defeat was not recorded")
    require(game.flag(SINNOH, receipt), f"{name}: native script did not commit its story receipt")
    require(all(live_object(game, slot) is None for slot in range(224, 228)), f"{name}: staged actors stayed live")
    add(checks, f"{name}: scene and native progression", receipt=receipt, opponents=[n for n in (a, b) if n])


def distortion(game, shot, out, conversion, actors, checks):
    rooms = conversion["m4_sinnoh_runtime"]["maps"]
    by_header = {row["header"]: key for key, row in rooms.items()}
    morti_gym_walk(game, (14, 16))
    game.face_for_step(UP)
    game.wait(lambda: game.map_is(by_header[DW[0]]) and game.field_control(), "distorted summit portal", 1800, UP)
    game.campaign_actor(actors["GravityCynthia"])
    game.page(shot, out, "distortion-gravity-cynthia", "GravityCynthia", key=A)
    game.staged(0, "HORIZON_CYNTHIA")
    game.settle("Distortion World guidance")
    for index, header in enumerate(DW[:-2]):
        source, target = by_header[header], by_header[DW[index + 1]]
        # Traverse the same native gravity node the scene points out.
        game.portal(source, rooms[source]["warps"][1], target)
        if 3 <= index + 1 <= 5:
            i = index - 2
            cue = "LakeCue" + str(i)
            game.visit(shot, out, actors[cue], f"distortion-lake-cue-{i + 1}", cue)
            x, hole = ((8, 6), (12, 12), (16, 18))[i]
            game.warp(target, x, 15)
            for y in range(15, 11, -1):
                morti_gym_interact(game, (x, y))
            if hole < x:
                for step in range(x - hole):
                    morti_gym_interact(game, (x + 1 - step, 10), LEFT)
            elif hole > x:
                for step in range(hole - x):
                    morti_gym_interact(game, (x - 1 + step, 10), RIGHT)
            require(game.flag(SINNOH, 192 + i), f"Distortion World boulder {i + 1} was not accepted")
    world = conversion["m5_world"]
    event(game, shot, out, actors, world, checks, "DistortionCyrus", visible=("DistortionCyrus",))
    event(game, shot, out, actors, world, checks, "DistortionCynthia", visible=("DistortionCynthia",))
    entry = actors["Giratina"]
    game.portal(by_header[DW[-2]], rooms[by_header[DW[-2]]]["warps"][1], entry["map"])
    game.campaign_actor(entry)
    game.prepare()
    game.page(shot, out, "distortion-origin-giratina", "Giratina", key=A)
    game.speaker(entry)
    game.wait(lambda: game.callback("CB2_InitBattle"), "Origin Forme Giratina battle", 3600, A)
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "Origin Forme Giratina action menu", 4800, A)
    require(unpack_mon(game.party(0, enemy=True))[5] == game.symbols["SPECIES_GIRATINA_ORIGIN"],
            "Distortion encounter did not load Giratina in Origin Forme")
    picture(shot, out, "distortion-origin-giratina-battle")
    game.battle_win("Origin Forme Giratina")
    require(game.flag(SINNOH, 197), "The Giratina battle did not resolve the Distortion World")
    add(checks, "Nine Distortion stages, all three Lake Trio boulders and the native Origin Forme encounter")


def league(game, shot, out, campaign, checks):
    entry = campaign["LeagueEntry"]
    game.visit(shot, out, entry, "league-registration", "LeagueEntry")
    require(game.save_variable(0x40DC) == 0x100, "Sinnoh League did not open its first round")
    previous = entry["map"]
    for index, name in enumerate(LEAGUE):
        suffix = "League" + name
        actor = campaign[suffix]
        lift = f"MAP_SINNOH_POKEMON_LEAGUE_ELEVATOR_TO_{'CHAMPION' if name == 'Cynthia' else name.upper()}_ROOM"
        game.campaign_portal(previous, lift)
        game.campaign_portal(lift, actor["map"])
        game.campaign_actor(actor)
        game.prepare()
        game.page(shot, out, "league-" + name.lower() + "-intro", suffix + "Intro", key=A)
        game.speaker(actor)
        game.start_trainer(shot, out, "league-" + name.lower(), 1912 + index)
        battle_score(game, checks, name, "CYNTHIA" if name == "Cynthia" else "SINNOH_ELITE")
        game.page(shot, out, "league-" + name.lower() + "-reflection", suffix + "Won", key=A, frames=26000)
        game.battle_win(name)
        require(game.save_variable(0x40DC) == (0x8105 if name == "Cynthia" else 0x101 + index),
                f"Sinnoh League did not advance after {name}")
        previous = actor["map"]
        add(checks, f"{name}: native Sinnoh League battle and reflection", trainer=1912 + index)
    require(not game.record()[13] & 4, "Cynthia granted qualification before the regional Hall")
    hallway = "MAP_SINNOH_POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME"
    hall = campaign["HallOfFame"]
    game.campaign_portal(previous, hallway)
    game.campaign_portal(hallway, hall["map"])
    game.campaign_actor(hall)
    game.page(shot, out, "sinnoh-hall-ceremony", "HallOfFame", key=A)
    game.speaker(hall)
    game.wait(lambda: game.callback("CB2_DoHallOfFameScreen"), "Sinnoh Hall of Fame", 3600, A)
    require(game.record()[13] & 4 and game.flag(SINNOH, 203), "Hall did not commit Sinnoh qualification")
    game.wait(lambda: game.task("Task_Hof_DisplayPlayer") is not None, "Sinnoh Hall team presentation", 8000, A)
    game.gba.step(320)
    frame = picture(shot, out, "sinnoh-hall-of-fame")
    assert_hall_caption(game, frame, world=False)
    add(checks, "Hall of Fame displays native League Champion celebration and commits qualification")


def play_campaign(private, ids, out, conversion, campaign, gyms, gifts):
    game, shot = open_game(private, ids, SinnohStoryGame)
    checks = []
    world = conversion["m5_world"]

    def story(name, *visible):
        event(game, shot, out, campaign, world, checks, name, visible=visible)

    def leader(badge):
        gym(game, shot, out, gyms, checks, badge, conversion)

    def duel(stage):
        barry(game, shot, out, gyms["Barry" + BARRY[stage][0]], checks, stage)

    def skill(name):
        gift(game, shot, out, gifts, checks, name)

    try:
        guest(game)
        add(checks, "A Kanto career sails to Sinnoh and completes the existing Twinleaf, Verity and Rowan guest opening")
        game.visit(shot, out, gyms["LeaderRoark"], "roark-mine-prerequisite", "LeaderRoarkLocked")
        game.visit(shot, out, gyms["BarryHearthome"], "barry-hearthome-prerequisite", "BarryNeedBadge0")
        game.visit(shot, out, campaign["VeilstoneTag"], "veilstone-rescue-prerequisite", "VeilstoneTagLocked")
        game.visit(shot, out, campaign["LeagueEntry"], "league-entry-prerequisite", "LeagueEntryLocked")
        add(checks, "Native progress refusals point to the missing Mine visit, badge, rescue and League duel")
        duel(0)
        gym_introduction(game, shot, out, gyms, checks, "MineRoark", 128)
        skill("RockSmash")
        leader(0)
        for name in ("JubilifeTag", "MeadowGrunt", "WorksKey", "WindworksMars", "Cheryl"):
            story(name, name)
        game.campaign_actor(campaign["WindworksFamily"])
        game.page(shot, out, "windworks-family-reunion", "WindworksFamily", key=A)
        game.speaker(campaign["WindworksFamily"])
        phases(game, shot, out, campaign, (("WindworksFather", ((0, "SCIENTIST_1"),)),))
        game.settle("Windworks family reunion")
        add(checks, "Windworks daughter and father appear in the native reunion")
        game.warp(campaign["Cheryl"]["map"], 69, 27)
        game.face_for_step(RIGHT)
        game.gba.step(45, RIGHT)
        game.wait(lambda: game.map_is("MAP_SINNOH_ROUTE_205_NORTH") and game.field_control(), "Cheryl's forest exit", 1200)
        require(game.flag(SINNOH, 204), "Cheryl escort did not end at the north exit")
        skill("Cut")
        leader(1)
        story("EternaJupiter", "EternaJupiter")
        gym_introduction(game, shot, out, gyms, checks, "ContestFantina", 129)
        leader(2)
        duel(1)
        skill("Defog")
        leader(3)
        story("VeilstoneTag", "VeilstoneTag")
        skill("Fly")
        duel(2)
        leader(4)
        for name in ("MarshBomb", "Chase213", "SecretPotion", "Psyduck", "OldCharm", "CelesticGrunt", "Mural",
                     "CelesticCyrus"):
            story(name, name)
        skill("Surf")
        skill("Strength")
        leader(5)
        duel(3)
        library_visits(game, shot, out, campaign, checks, "before", "Before")
        story("Library", "Library", "LibraryBarry", "LibraryAssistant")
        library_visits(game, shot, out, campaign, checks, "crisis", "")
        for name in ("ValorSaturn", "VerityMars"):
            story(name, "VerityMarsLow" if name == "VerityMars" else name)
        skill("RockClimb")
        leader(6)
        story("AcuityWitness", "AcuityWitness", "AcuityBarry")
        game.visit(shot, out, campaign["AcuityBarry"], "lake-acuity-barry", "AcuityBarry")
        for name in ("StorageKey", "GalacticKey", "Assembly", "HQCyrus", "HQSaturn", "ReleaseTrio",
                     "SummitGrunts", "SpearTag"):
            visible = () if name == "GalacticKey" else (name,)
            if name == "SpearTag":
                visible += ("SpearBarry",)
            story(name, *visible)
        require(game.flag(SINNOH, 175) and not game.flag(SINNOH, 218) and not game.flag(SINNOH, 219),
                "Lake water or distorted summit selection did not advance")
        summit_passage(game, shot, out, campaign, checks)
        game.visit(shot, out, campaign["GiratinaIntervention"], "spear-pillar-distortion-rift", "GiratinaIntervention")
        distortion(game, shot, out, conversion, campaign, checks)
        story("SpringCynthia", "SpringCynthia")
        library_visits(game, shot, out, campaign, checks, "after-spring", "After")
        story("RowanDebrief", "RowanDebrief")
        library_visits(game, shot, out, campaign, checks, "after-debrief", "After")
        gym_introduction(game, shot, out, gyms, checks, "Flint", 130)
        gym_introduction(game, shot, out, gyms, checks, "LighthouseVolkner", 131)
        leader(7)
        skill("Waterfall")
        rematch(game, shot, out, gyms["LeaderRoark"], checks)
        duel(4)
        league(game, shot, out, campaign, checks)
    except (ValueError, KeyError):
        shot().resize((720, 480), resample=0).save(out / "campaign-last-frame.png")
        raise
    finally:
        game.gba.close()
    return checks


def repeat_and_titles(private, ids, out, campaign, gifts, johto_cut):
    game, shot = open_game(private, ids, SinnohStoryGame)
    checks = []
    try:
        def claim_johto_cut():
            if "approach" in johto_cut:
                position_for(game, johto_cut)
            else:
                game.campaign_actor(johto_cut)
            capture_pages(game, shot, out, "gift-cut-earned-in-johto", "HorizonM4_Text_CutGift", key=A)
            game.settle("Johto Cut")
            require(game.flag(JOHTO, 197) and game.record()[404] & 1, "The Johto giver did not teach Cut")

        guest(game, JOHTO, before_departure=claim_johto_cut)
        # Imported-career checkpoint. The character grants and reward branches
        # are real; the pre-existing skills, badges and story gates are fixtures.
        _set_hzsv_field_actions(game, sum(1 << index for index in GIFT_ACTIONS))
        game.grant_campaign_badges(SINNOH, 8)
        game.campaign_flag(SINNOH, 138, True)  # Fly requires the recovered Pokédex.
        block, _ = game.blocks()
        cyrus_bank = 896 + (1927 - 1903) // 8  # Surf requires the Celestic Cyrus win.
        mask = 1 << ((1927 - 1903) % 8)
        game.write(block + HZSV_OFFSET + cyrus_bank, bytes([game.record()[cyrus_bank] | mask]))
        for name, *_ in GIFTS:
            gift(game, shot, out, gifts, checks, name, repeat=True)
        actor = campaign["LeagueCynthia"]
        for tier, title in ((1, "regional"), (2, "world")):
            career_tier(game, tier)
            game.campaign_actor(actor)
            # This checkpoint starts the final round without replaying the four
            # Elite battles already exercised by the continuous guest career.
            game.run_fixture(struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x40DC, 0x104))
            game.prepare()
            text = REGIONAL_CHAMPION_INTROS["Cynthia"][tier]
            game.page(shot, out, f"cynthia-{title}-champion", text[len(PREFIX):-4], key=A)
            game.speaker(actor)
            game.start_trainer(shot, out, f"cynthia-{title}-champion", 1916)
            game.battle_win("Cynthia Champion recognition")
            require(game.save_variable(0x40DC) == 0x8105, f"Cynthia's {title} title branch skipped the live battle")
            add(checks, f"Cynthia's {title} Champion introduction reaches the native championship battle")
        # A saved tag victory can finish the scene from any approach to the
        # commanders. Resume that state from the other two camera distances.
        for bit in (159, 174):
            game.campaign_flag(SINNOH, bit, True)
        for opponent in (1930, 1931):
            set_slot(game, opponent - 1903, True)
        for side, tile, facing in (("north", (14, 21), DOWN), ("east", (16, 22), LEFT)):
            game.campaign_flag(SINNOH, 175, False)
            game.at((campaign["SpearTag"]["map"], *tile, facing))
            game.page(shot, out, f"speartag-{side}-approach", "SpearTagIntro", key=A)
            spear_scene(game, shot, out, campaign, suffix="-" + side)
            game.settle(f"Spear Pillar {side} approach", 6000)
            game.assert_camera(game.physical_state(), f"Spear Pillar {side} approach")
            require(game.tile() == tile and game.flag(SINNOH, 175), f"Spear Pillar did not restore the {side} approach")
            add(checks, f"Spear Pillar frames the altar from the {side} and returns the camera to the player")
        game.campaign_flag(SINNOH, 199, True)
        library_visits(game, shot, out, campaign, checks, "debrief-only", "After")
        game.warp(SPEAR_PILLAR, 14, 9)
        assert_cleared_altar(game, campaign)
        picture(shot, out, "spear-pillar-cleared-altar-reload")
        add(checks, "Reloading the resolved Spear Pillar map keeps both altar objects hidden")
        set_flags(game, {SUMMIT_HIDE_FLAG}, False)
        career_tier(game, 2)
        before = native_save(game)
    except (ValueError, KeyError):
        shot().resize((720, 480), resample=0).save(out / "repeat-last-frame.png")
        raise
    finally:
        game.gba.close()
    return checks, before


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()

    rom, receipt = release(args.bundle, "m5")
    conversion = receipt["conversion"]
    world = conversion["m5_world"]
    living = world["sinnoh_living"]
    elf = rom.with_suffix(".elf").read_bytes()
    sinnoh_symbols = {name for name, value, _, section in _elf_symbols(elf)
                      if section not in (0, 0xFFF1) and value >= ROM_START and name.startswith(PREFIX)}
    needed = EXTRA | SYMBOLS | sinnoh_symbols | set(living["text_labels"]) | set(living["legacy_widths"]) | {
        "gSongTable", "gMPlayTable", "Task_Fanfare", "ITEM_RARE_CANDY", "SPECIES_GIRATINA_ORIGIN",
        "gObjectEventGraphicsInfoPointers", "OBJ_EVENT_GFX_HORIZON_CYNTHIA", "sSinnohGifts",
        "SCR_OP_CLEARTRAINERFLAG", "SCR_OP_COMPARE_VAR_TO_VALUE", "SCR_OP_SETVAR", "HorizonM3_Rowan", "__rom_end",
        "HorizonM4_Text_CutGift", world["johto_story"]["actors"]["Cut"]["map"],
        "gSpecialVar_0x8005", "SPECIES_UXIE", "SPECIES_MESPRIT", "SPECIES_AZELF",
        "SCR_OP_CLEARFLAG", "SCR_OP_SETOBJECTXY", "HorizonM5_Text_ProfessorChampion", "HorizonM5_Text_ProfessorWorldChampion",
        "gFieldCamera", "sFieldCameraOffset",
        "OBJ_EVENT_GFX_WOMAN_1", "OBJ_EVENT_GFX_MAN_2", "OBJ_EVENT_GFX_SCIENTIST_1",
        "OBJ_EVENT_GFX_HORIZON_LOOKER", "OBJ_EVENT_GFX_HORIZON_CYRUS", "OBJ_EVENT_GFX_HORIZON_BARRY",
        "OBJ_EVENT_GFX_HORIZON_JUPITER", "OBJ_EVENT_GFX_HORIZON_GALACTIC_GRUNT_M", "OBJ_EVENT_GFX_HORIZON_GALACTIC_GRUNT_F",
        *("ITEM_TM_" + row[3] for row in GYMS),
    }
    needed.add("SCR_OP_SETTRAINERFLAG")
    for actor in world["sinnoh_parity"]["actors"]:
        if actor.get("id") in range(1967, 1972):
            needed.update((actor["script"], actor["script"]+"_Intro"))
    if "m164" in world:
        needed.update("HorizonM164_" + name + "Text" for name in LABS[SINNOH][2])
    if b"HorizonM97_RowanLeagueText\0" in elf:
        needed.update({"HorizonM97_RowanLeagueText", "HorizonM97_RowanBeaconText"})
    ids = symbols(rom) | elf_symbols(elf, needed) | parse_all_elf_map_symbols(elf) | world["maps"]
    ids.update({cue.upper(): row["id"] for cue, row in world.get("regional_music", {}).items()})
    checks = []
    maps = audit(rom.read_bytes(), elf, ids, receipt, checks)
    if not args.audit_only:
        args.out.mkdir(parents=True, exist_ok=True)
        campaign, gyms, gifts = registries(conversion, maps, ids)
        with tempfile.TemporaryDirectory(prefix="horizon-m85b-") as temporary:
            for name in ("campaign", "repeat"):
                private = Path(temporary) / f"{name}.gba"
                shutil.copyfile(rom, private)
                if name == "campaign":
                    checks.extend(fresh_process(play_campaign, private, ids, args.out, conversion, campaign, gyms, gifts))
                else:
                    cut_actor = world["johto_story"]["actors"]["Cut"]
                    repeat, before = fresh_process(repeat_and_titles, private, ids, args.out, campaign, gifts, cut_actor)
                    checks.extend(repeat)
                    checks.extend(fresh_process(continue_at_cleared_altar, private, ids, args.out, campaign, before))
            private = Path(temporary) / "old-charm-continue.gba"
            shutil.copyfile(rom, private)
            actor = campaign["OldCharm"]
            saved = fresh_process(save_at_old_charm_placement, private, ids, actor)
            checks.extend(fresh_process(continue_at_old_charm_placement, private, ids, args.out, actor, saved))
        for name in ("campaign-last-frame", "repeat-last-frame"):
            (args.out / f"{name}.png").unlink(missing_ok=True)
        (args.out / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
        (args.out / "screenshots.txt").write_text("".join(path.name + "\n" for path in sorted(args.out.glob("*.png"))))
    print(f"M8.5b: {len(checks)} passed, 0 skipped, 0 failed" + (" (linked audit only)" if args.audit_only else ""),
          flush=True)


if __name__ == "__main__":
    main()
