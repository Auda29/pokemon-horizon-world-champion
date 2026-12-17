"""Audit the linked Kanto story and capture its scenes from live mGBA."""

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba.kanto_story import GIFTS, GYMS
from ds_to_gba.kanto_story_m5 import audit_text
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, DOWN, HOENN, JOHTO, KANTO, RIGHT, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m5_verify import EXTRA, TARGETS, PROFESSORS, ROM_NAME, WorldGame, add, dialogue_bytes, dialogue_lines, live_object
from gba_m5_verify import open_game, release, require, train, trainer_table_count
from gba_m56_playtest import grid_step_ok
from gba_m83_verify import clear_gym_floor, continue_overlap_save, defeated, map_events, native_flag, position_for, write_overlap_save
from gba_m8_verify import SYMBOLS, capture_pages, grid_for, picture
from gba_save_restart_test import Game, HZSV_OFFSET, elf_symbols

OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m8_3b"
ROM_START = 0x08000000
GLYPHS = {dialogue_bytes(c)[0]: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz é…!?.',:"}
GLYPHS.update({0xA1 + number: str(number) for number in range(10)})
GLYPHS[0xAE] = "-"
OPENING_TEXT = {"HorizonKanto_Text_OakSilver", "HorizonKanto_Text_OakAfterSilver"}
POSTER = "MAP_CELADON_CITY_GAME_CORNER", 11, 2, UP
POOL = "MAP_CERULEAN_CITY_GYM", 5, 10, UP
BREAKER = "MAP_VERMILION_CITY_GYM", 5, 11, UP
LIFT_PANEL = "MAP_ROCKET_HIDEOUT_ELEVATOR", 0, 3, UP
EXECUTIVES = (("MoonRocket", "MOON", "proton-mt-moon"), ("HideoutBoss", "HIDEOUT", "petrel-hideout"))
FLAG_TEMP_1 = 1
# Starter menu row, expected stolen starter at the Cape (0 badges), and its
# final evolution on the Indigo road (8 badges).
SILVER_FIXTURES = {KANTO: (2, 1, 3), JOHTO: (1, 158, 160)}


def audit(rom, ids, story, checks):
    widths_at = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    widths = rom[widths_at:widths_at + 256]
    max_line = 0
    widest = ""
    for label in sorted(set(story["text_labels"]) | OPENING_TEXT):
        start = ids[label] - ROM_START
        value, eos, _ = rom[start:start + 1024].partition(b"\xff")
        require(eos and value, f"No text at linked label {label}")
        if label == "HorizonKanto_Text_OakSilver":
            # The three possible stolen starters come from the production theft special.
            names = ("BULBASAUR", "CHARMANDER", "SQUIRTLE")
            longest = max(names, key=lambda name: sum(widths[c] for c in dialogue_bytes(name)))
            value = value.replace(b"\xfd\x02", dialogue_bytes(longest))
        rows = dialogue_lines(value)
        require(all(row and all(c in GLYPHS for c in row) for row in rows), f"Invalid linked glyphs in {label}")
        audit_text(label, " ".join("".join(GLYPHS[c] for c in row) for row in rows))
        measured = max(sum(widths[c] for c in row) for row in rows)
        require(measured <= 208, f"{label} has a {measured}px line")
        if measured > max_line:
            max_line, widest = measured, label
    add(checks, "All linked Kanto story strings pass the canon and placeholder audits",
        labels=len(story["text_labels"]) + len(OPENING_TEXT), max_line_px=max_line,
        widest_label=widest, remaining_stubs=0)


def audit_review_fixes(rom, ids, story, world, registry, checks):
    slots = {row["global_id"] for row in registry["trainer_slots"].values()}
    slots.update(row["id"] for row in world["kanto_living"]["trainers"])
    for name, entry in story["silver_encounters"].items():
        opponent = entry["trainer_id"]
        require(881 <= opponent <= 1903 and opponent not in slots, f"{name}: trainer slot collision")
        slots.add(opponent)
        obj = map_events(rom, ids, entry["map"])[0][entry["local_id"] - 1]
        require(obj[1] == ids["OBJ_EVENT_GFX_HORIZON_SILVER"] and obj[7] == 0
                and obj[-2] == ids[entry["script"]], f"{name}: wrong linked object, sprite or script")
        # The Normal difficulty trainer row has a 52-byte ABI and a u8 portrait at +32.
        row = ids["gTrainers"] - ROM_START + (trainer_table_count(world) + opponent) * 52
        require(rom[row + 32] == ids["TRAINER_PIC_HORIZON_SILVER"], f"{name}: wrong linked battle portrait")
        require(world["kanto_polish_obj_palette_budget"][entry["map"]] <= 14, f"{name}: OBJ palette overflow")
    add(checks, "Both linked Silver encounters use distinct Kanto trainer slots and the existing Silver graphics",
        trainer_ids=[entry["trainer_id"] for entry in story["silver_encounters"].values()])

    lift, x, y, _ = LIFT_PANEL
    begin = map_events(rom, ids, lift)[2][x, y - 1] - ROM_START
    # The last floor handler consists of setdynamicwarp (eight bytes), release and end.
    end = ids["RocketHideout_Elevator_Frlg_MapScripts_Floor2"] - ROM_START + 10
    lift_code = rom[begin:end]
    require(len(lift_code) > 0 and struct.pack("<I", ids["HorizonKanto_LiftPanelLocked"]) in lift_code
            and struct.pack("<I", ids["HorizonKanto_BorderRefusal"]) not in lift_code,
            "Linked Rocket Hideout lift still uses the border refusal")
    add(checks, "Rocket Hideout elevator links its dedicated Lift Key prompt", border_refusal_references=0)


class StoryGame(WorldGame):
    def begin(self, home, starter=0):
        self.new_game(home)
        self.at(PROFESSORS[home])
        self.starter_menu(home, starter)
        train(self)

    def view(self, shot, out, name, text, *, key=A):
        return capture_pages(self, shot, out, name, "HorizonKanto_Text_" + text, key=key)

    def converse(self, shot, out, name, text, actor=None):
        if actor is not None:
            self.campaign_actor(actor)
        self.view(shot, out, name, text)
        self.settle(name, 2400)

    def reaction(self, shot, out, name, *, start=True):
        if start:
            self.gba.press(A)
        # Native field effect 0 is the exclamation. An empty entry is 0xFF.
        self.wait(lambda: 0 in self.gba.read(self.symbols["sActiveList"], 32), name, 900)
        self.gba.step(10)
        picture(shot, out, name)

    def start_trainer(self, shot, out, name, trainer, *, portrait=False):
        self.wait(lambda: self.callback("CB2_InitBattle"), name + " battle entry", 2400, A)
        require(self.read("gTrainerBattleParameter", 16, 2) == trainer, f"{name}: wrong opponent")
        if portrait:
            buff = self.symbols["gDisplayedStringBattle"]
            identity = "LEADER Blue" if trainer == 889 else "RIVAL Barry" if 1917 <= trainer <= 1921 else "RIVAL Silver"
            # The battle font separates trainer class and name with CHAR_NBSP.
            expected = dialogue_bytes(identity).replace(b"\x00", b"\x39")
            self.wait(lambda: expected in self.gba.read(buff, 160).split(b"\xff", 1)[0],
                      name + " trainer introduction", 4800)
            self.gba.step(100)
            picture(shot, out, name + "-portrait")
        self.wait(lambda: self.read("gBattle_BG0_Y", 16) == 160, name + " action menu", 4800, A)
        picture(shot, out, name + "-battle")

    def after_battle(self, shot, out, name, text):
        self.wait(lambda: self.task("Task_DrawFieldMessage") is not None
                  and self.message_is("HorizonKanto_Text_" + text), name, 18000, A)
        return self.view(shot, out, name, text, key=0)

    def battle_win(self, name):
        self.settle(name + " battle return", 18000)
        require(self.read("gBattleOutcome", 8) == 1, f"{name}: expected a victory")

    def flag_is(self, flags, flag, expected=True):
        require(bool(self.flag(KANTO, flags[flag])) == expected, f"{flag}: unexpected Kanto receipt")

    def give(self, item):
        self.run_fixture(struct.pack("<BHH", 0x44, self.symbols["ITEM_" + item], 1))

    def arrived(self, region):
        self.campaign_flag(region, 225, True)

    def qualified_red_checkpoint(self):
        self.grant_campaign_badges(JOHTO, 8)
        self.set_regional_flag(212)
        # Other regions have already qualified in this summit checkpoint.
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + 13, b"\x06")
        self.prepare_campaign_party()
        self.set_fixture_moves((396, 0, 0, 0))  # Aura Sphere covers Red's Thick Fat lead.


def trainer_id(registry, key):
    return registry["trainer_slots"]["TRAINER_HORIZON_KANTO_" + key]["global_id"]


def silver_battle(game, shot, out, entry, name, role, checks, *, guest):
    game.prepare_campaign_party()
    # Give the fixture a neutral high-power move against Silver's Steel and Ice types.
    game.set_fixture_moves((406, 0, 0, 0))
    place = position_for if "approach" in entry else StoryGame.campaign_actor
    place(game, entry)
    actor = live_object(game, entry["local_id"])
    require(actor and struct.unpack_from("<H", actor, 4)[0] == game.symbols["OBJ_EVENT_GFX_HORIZON_SILVER"],
            f"{name}: live Silver sprite missing")
    opponent = entry["trainer_id"]
    require(not defeated(game, opponent), f"{name}: defeat receipt was set before the battle")
    game.view(shot, out, name + "-intro", role + ("Guest" if guest else ""))
    game.start_trainer(shot, out, name, opponent, portrait=True)
    party = [mon for i in range(6) if (mon := game.party(i, enemy=True))[19] & 2]
    require(len(party) == len(entry["team"]), f"{name}: unexpected party size {len(party)}")
    species = [unpack_mon(mon)[5] for mon in party]
    levels = [mon[84] for mon in party]
    badges = sum(mask.bit_count() for mask in game.badges())
    road = role == "SilverRoad"
    home = JOHTO if guest else KANTO
    starter, cape_ace, road_ace = SILVER_FIXTURES[home]
    require(badges == (8 if road else 0), f"{name}: unexpected badge count {badges}")
    ace_level = 39 if road else 7
    require(ace_level == TARGETS[badges] + 2, f"{name}: incorrect rival level fixture")
    expected = [ace_level - min(3, offset) for offset in range(len(party) - 1, -1, -1)]
    require(levels == expected, f"{name}: scaled to {levels}, expected {expected}")
    require(species[-1] == (road_ace if road else cape_ace), f"{name}: wrong counter-starter {species[-1]}")
    # The rules engine can evolve ordinary roster members at their scaled levels.
    require(all(1 <= value <= 493 for value in species), f"{name}: out-of-profile species {species}")
    if road:
        # Battler 1 is the opponent in these singles. Advance to its ace's turn.
        game.wait(lambda: game.read("gBattlerPartyIndexes", 16, 2) == len(party) - 1
                  and game.read("gBattle_BG0_Y", 16) == 160, name + " ace action menu", 18000, A)
        game.gba.step(4)
        picture(shot, out, name + "-counter-starter-ace")
    game.after_battle(shot, out, name + "-reflection", role + "Won")
    game.battle_win(name)
    require(defeated(game, opponent), f"{name}: native Kanto defeat receipt missing")
    game.at(PROFESSORS[KANTO])
    place(game, entry)
    game.converse(shot, out, name + "-revisit", role + "Revisit")
    require(defeated(game, opponent), f"{name}: map reload lost the defeat receipt")
    add(checks, f"{role} {'Johto guest' if guest else 'Kanto start'} battle, reflection and revisit",
        trainer_id=opponent, badges=badges, target=TARGETS[badges], levels=levels, species=species,
        starter_row=starter, counter_starter_ace=species[-1], rival_ace_level=ace_level)


def blue_earth(game, shot, out, registry, checks, *, guest):
    actors = registry["actors"]
    if guest:
        game.grant_campaign_badges(KANTO, 7)
        game.campaign_actor(actors["Blue"])
        game.battle("guest Viridian Gym Earth Badge", trainer_id(registry, "BLUE"))
    require(game.badges()[KANTO] & 0x80, "Blue's native Viridian Gym battle did not grant the Earth Badge")
    game.warp(actors["Mentor"]["map"], 25, 5)
    require(not live_object(game, 1), "Blue returned to Route 22 after the Earth Badge")
    game.flag_is(registry["flags"], "MENTOR", not guest)
    add(checks, f"Blue remains at Viridian Gym after the Earth Badge for a {'Johto guest' if guest else 'Kanto start'}")


def gyms(game, shot, out, registry, checks):
    actors, flags = registry["actors"], registry["flags"]
    town, gym = "MAP_VIRIDIAN_CITY", actors["Blue"]["map"]
    door = next(warp for warp, destination in game.compiled_warps(town)
                if destination == game.symbols[gym])
    game.warp(town, door["x"], door["y"] + 1)
    game.gba.step(30, UP)
    game.view(shot, out, "blue-gym-door-refusal", "BlueLocked", key=0)
    game.settle("Viridian Gym door refusal")
    require(game.map_is(town), "Blue's Gym door warped a trainer with too few badges")
    game.converse(shot, out, "blue-seven-badge-refusal", "BlueInside", actors["Blue"])
    require(game.badges()[KANTO] == 0, "Blue's refusal changed the badge set")
    add(checks, "Blue asks the challenger to prove themselves at the seven other Kanto Gyms")
    for index, (name, code, _, _, _, tm, _) in enumerate(GYMS):
        title = name.lower()
        if name == "Blue":
            require(game.badges()[KANTO] == 127, "Expected exactly seven Kanto Badges")
            game.warp(actors["Mentor"]["map"], 25, 5)
            require(not live_object(game, 1), "Mentor still present after seven badges")
            picture(shot, out, "blue-route22-seven-badges")
        if name == "Surge":
            game.converse(shot, out, "surge-locked-shutters", "SurgeLocked", actors[name])
            game.at(BREAKER)
            shutters = ((4, 6), (5, 6), (6, 6), (4, 7), (5, 7), (6, 7))
            before = [game.map_entry(point) for point in shutters]
            game.converse(shot, out, "surge-breaker-opens-shutters", "SurgeSwitch")
            require(before != [game.map_entry(point) for point in shutters], "The breaker did not move the shutters")
            game.flag_is(flags, "SURGE_SWITCH")
            add(checks, "Vermilion circuit breaker opens the six shutter tiles")
        game.prepare_campaign_party()
        game.campaign_actor(actors[name])
        game.view(shot, out, title + "-challenge", name)
        game.start_trainer(shot, out, title, trainer_id(registry, code))
        game.wait(lambda: game.task("Task_Fanfare") is not None and game.message_is(
            "HorizonKanto_Text_" + name + "Badge"), title + " badge fanfare", 18000, A)
        game.view(shot, out, title + "-badge", name + "Badge", key=0)
        game.view(shot, out, title + "-tm", name + "TM")
        game.battle_win(title)
        require(game.badges()[KANTO] == (1 << (index + 1)) - 1, f"{name} advanced the wrong badge")
        require(game.flag(KANTO, flags["TM_BASE"] + index)
                and game.item_count(2, game.symbols["ITEM_TM_" + tm]) == 1, f"{name} TM receipt or item missing")

        game.prepare_campaign_party()
        game.campaign_actor(actors[name])
        game.view(shot, out, title + "-rematch-offer", name + "Rematch")
        game.yes(title + " rematch")
        game.start_trainer(shot, out, title + "-rematch", trainer_id(registry, code + "_REMATCH"))
        game.after_battle(shot, out, title + "-rematch-win", name + "AfterRematch")
        game.battle_win(title + " rematch")
        require(game.badges()[KANTO] == (1 << (index + 1)) - 1
                and game.item_count(2, game.symbols["ITEM_TM_" + tm]) == 1, f"{name} rematch repeated a reward")
        add(checks, f"{name} native Gym battle, fanfare, TM, and distinct rematch")


def rocket_hidden(game, entry, name):
    game.assert_actor_hidden(name, entry)
    require(not live_object(game, entry["local_id"]) and native_flag(game, FLAG_TEMP_1),
            f"{name}: actor is active or its map-local hide flag is clear")


def executive_revisits(game, shot, out, registry, checks, approaches):
    for actor, receipt, name in EXECUTIVES:
        entry = registry["actors"][actor]
        game.warp(entry["map"], *approaches[actor])
        rocket_hidden(game, entry, name)
        game.flag_is(registry["flags"], receipt)
        picture(shot, out, name + "-hidden-on-revisit")
        add(checks, f"{name} remains hidden on map reload after the Silph climax")


def rocket_campaign(game, shot, out, registry, checks, *, radio_first):
    actors, flags = registry["actors"], registry["flags"]
    approaches = {}
    if not radio_first:
        game.at(POSTER)
        game.converse(shot, out, "poster-before-mt-moon", "PosterLocked")
        game.flag_is(flags, "POSTER", False)
        game.converse(shot, out, "nugget-bridge-rocket-lookout", "Bridge", actors["Bridge"])
        game.converse(shot, out, "bill-at-the-cape", "Bill", actors["Bill"])
    for actor, code, name in EXECUTIVES:
        game.prepare_campaign_party()
        game.campaign_actor(actors[actor])
        approaches[actor] = game.tile()
        game.reaction(shot, out, name + "-reaction")
        game.view(shot, out, name + "-confrontation", actor, key=0)
        game.start_trainer(shot, out, name, trainer_id(registry, code))
        game.after_battle(shot, out, name + "-retreat", actor + "Retreat")
        game.battle_win(name)
        game.flag_is(flags, code)
        rocket_hidden(game, actors[actor], name)
        picture(shot, out, name + "-after-departure")
        if code == "MOON":
            game.at(POSTER)
            game.converse(shot, out, "poster-switch-reveal", "Poster")
            game.flag_is(flags, "POSTER")
            game.at(LIFT_PANEL)
            game.converse(shot, out, "rocket-hideout-lift-panel-locked", "LiftPanelLocked")
            game.flag_is(flags, "LIFT_KEY", False)
            add(checks, "Rocket Hideout lift panel asks for the Lift Key before opening its floor menu")
            game.converse(shot, out, "rocket-hideout-lift-key", "LiftKeyFound", actors["LiftKey"])
            game.flag_is(flags, "LIFT_KEY")
        add(checks, f"{name} reaction, battle, and retreat advance the existing story receipt")

    game.converse(shot, out, "silph-executive-floor-locked", "SilphLocked", actors["SilphBoss"])
    game.converse(shot, out, "silph-card-key-discovery", "CardKeyFound", actors["CardKey"])
    game.flag_is(flags, "CARD_KEY")
    game.prepare_campaign_party()
    game.campaign_actor(actors["SilphBoss"])
    name = "silph-radio-first" if radio_first else "silph-silph-first"
    intro, retreat = ("SilphHoldouts", "SilphEnd") if radio_first else ("SilphNeutral", "SilphRetreat")
    game.reaction(shot, out, name + "-reaction")
    game.view(shot, out, name + "-confrontation", intro, key=0)
    game.start_trainer(shot, out, name, trainer_id(registry, "SILPH"))
    game.after_battle(shot, out, name + "-retreat", retreat)
    game.view(shot, out, name + "-president", "SilphPresident")
    game.battle_win(name)
    for receipt, expected in (("SILPH", True), ("RADIO_FIRST", radio_first), ("SILPH_FIRST", not radio_first)):
        game.flag_is(flags, receipt, expected)
    game.converse(shot, out, name + "-president-revisit", "SilphPresident", actors["SilphPresident"])
    game.assert_actor_hidden("Ariana", actors["SilphBoss"])
    add(checks, f"{name} resolves the two-way Rocket bridge with the correct climax and revisit")
    executive_revisits(game, shot, out, registry, checks, approaches)


def power(game, shot, out, actors, flags, checks):
    game.converse(shot, out, "lavender-tower-off-air", "RadioLocked", actors["Radio"])
    game.campaign_actor(actors["Snorlax"])
    game.converse(shot, out, "snorlax-asleep", "SnorlaxAsleep")
    game.converse(shot, out, "director-stolen-part-briefing", "PowerTheft", actors["Director"])
    game.flag_is(flags, "THEFT")
    game.campaign_actor(actors["Misty"])
    game.view(shot, out, "misty-machine-part-hint", "MistyPool")
    game.yes("Misty's rematch after the pool hint", accept=False, advance=True)
    game.settle("Misty pool hint")
    game.at(POOL)
    game.converse(shot, out, "cerulean-pool-part-discovery", "PartFound")
    game.flag_is(flags, "PART")
    game.converse(shot, out, "director-generator-restored", "PowerRestored", actors["Director"])
    game.flag_is(flags, "POWER")
    game.campaign_actor(actors["Radio"])
    game.view(shot, out, "lavender-radio-card", "RadioReceived")
    game.view(shot, out, "lavender-poke-flute-station", "RadioDone")
    game.settle("Radio Expansion Card")
    game.flag_is(flags, "EXPANSION")
    add(checks, "The Machine Part restores the generator and Lavender hands over its Radio Expansion Card")

    actor = actors["Snorlax"]
    game.campaign_blackout(actor)
    game.flag_is(flags, "SNORLAX", False)
    add(checks, "Losing to Snorlax leaves the Route 11 encounter available")
    for result in ("flee", "defeat"):
        game.prepare_campaign_party()
        game.campaign_actor(actor)
        if result == "flee":
            game.view(shot, out, "snorlax-poke-flute", "SnorlaxTune")
            game.gba.press(A)
            game.wait(lambda: game.task("Task_ShakeCamera") is not None, "Snorlax rumble", 900)
            game.reaction(shot, out, "snorlax-wake-exclamation", start=False)
            game.view(shot, out, "snorlax-wakes", "SnorlaxWake", key=0)
        else:
            game.gba.press(A)
        game.wait(lambda: game.callback("CB2_InitBattle"), "Snorlax wild battle", 2400, A)
        game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "Snorlax action menu", 4800, A)
        require(game.party(0, enemy=True)[84] == 50, "Expected level 50 Snorlax")
        if result == "flee":
            picture(shot, out, "snorlax-level-50")
            for key in (DOWN, RIGHT, A):
                game.gba.press(key)
            game.after_battle(shot, out, "snorlax-flee-allows-retry", "SnorlaxRetry")
            game.settle("return after fleeing Snorlax")
            require(game.read("gBattleOutcome", 8) == 4, "Expected a real escape")
            game.flag_is(flags, "SNORLAX", False)
        else:
            game.after_battle(shot, out, "snorlax-defeat-clears-road", "SnorlaxCleared")
            game.battle_win("Snorlax")
            game.flag_is(flags, "SNORLAX")
            game.assert_actor_hidden("Snorlax", actor)
        add(checks, f"Native level 50 Snorlax {result} leaves the correct Route 11 state")



def catch_snorlax(game, shot, out, actors, flags, checks):
    actor = actors["Snorlax"]
    game.campaign_flag(KANTO, flags["EXPANSION"], True)
    game.give("MASTER_BALL")
    game.write(game.symbols["gBagPosition"] + 5, b"\x01")  # Poké Ball pocket
    game.prepare_campaign_party()
    game.campaign_actor(actor)
    game.gba.press(A)
    game.wait(lambda: game.callback("CB2_InitBattle"), "Snorlax capture battle", 2400, A)
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "Snorlax capture action menu", 4800, A)
    game.gba.press(RIGHT)
    game.gba.press(A)
    game.wait(lambda: game.callback("CB2_BagMenuRun"), "open battle Bag", 900)
    game.gba.press(A)
    game.after_battle(shot, out, "snorlax-caught-clears-road", "SnorlaxCleared")
    game.settle("Snorlax was caught", 10000)
    require(game.read("gBattleOutcome", 8) == 7, "Expected Snorlax capture")
    game.flag_is(flags, "SNORLAX")
    game.assert_actor_hidden("Snorlax", actor)
    add(checks, "Catching Snorlax grants its original clearance receipt")

def gifts_and_travel(game, shot, out, registry, checks):
    actors, flags = registry["actors"], registry["flags"]
    for name, action, _, _, _ in GIFTS:
        if name == "RockClimb":
            game.at(PROFESSORS[KANTO])
        else:
            game.campaign_actor(actors[name])
        game.view(shot, out, "gift-" + name.lower(), name)
        game.settle(name + " field action", 2400)
        require(game.flag(KANTO, flags["GIFT_BASE"] + min(action, 7)), f"{name}: no gift receipt")
        require(struct.unpack_from("<H", game.record(), 404)[0] & (1 << action), f"{name}: no field action")
    require(game.flag(KANTO, 248), "An eight-badge first visit to Oak skipped the Travel Pass")
    add(checks, "Late Travel Pass authorization and all seven field-action gifts grant their original receipts")
    game.converse(shot, out, "vermilion-harbor-ss-aqua", "HarborInfo", actors["Harbor"])
    game.converse(shot, out, "copycat-clefairy-doll", "DollMissing", actors["Copycat"])
    game.give("POKE_DOLL")
    game.campaign_actor(actors["Copycat"])
    game.view(shot, out, "copycat-trade-offer", "DollTrade")
    game.yes("Copycat trade")
    game.view(shot, out, "copycat-magnet-train-pass", "TrainPassReceived")
    game.settle("Copycat trade receipt")
    game.flag_is(flags, "TRAIN_PASS")
    game.converse(shot, out, "copycat-pass-revisit", "TrainPassDone", actors["Copycat"])
    game.arrived(JOHTO)
    game.campaign_actor(actors["TrainFromSaffron"])
    game.view(shot, out, "saffron-magnet-train-boarding", "TrainSaffron")
    game.yes("Magnet Train boarding")
    game.settle("Magnet Train crossing", 2400)
    require(game.map_is(actors["TrainFromGoldenrod"]["map"]), "Saffron train did not arrive in Goldenrod")
    add(checks, "S.S. Aqua attendant, Copycat trade and revisit, and actual Magnet Train boarding")


def summit(game, shot, out, registry, checks):
    actors = registry["actors"]
    game.converse(shot, out, "cerulean-cave-badge-gate", "CaveGuard", actors["CaveGuard"])
    def rematch_greeting(title):
        game.campaign_actor(actors["Blue"])
        game.view(shot, out, "blue-gym-" + title.lower(), "Blue" + title)
        game.yes("decline Viridian rematch", accept=False, advance=True)
        game.settle("Viridian rematch declined")

    game.qualified_red_checkpoint()
    rematch_greeting("Champion")
    game.converse(shot, out, "cerulean-cave-access", "CaveGuardOpen", actors["CaveGuard"])
    game.campaign_actor(actors["Red"])
    game.view(shot, out, "mt-silver-wind", "RedWind")
    game.view(shot, out, "mt-silver-red-confrontation", "Red")
    game.start_trainer(shot, out, "mt-silver-red", trainer_id(registry, "RED"))
    game.after_battle(shot, out, "mt-silver-indigo-qualification", "RedVictory")
    game.view(shot, out, "mt-silver-world-championship-eligibility", "RedEligible")
    game.battle_win("Red")
    require(game.record()[13] == 7, "Red did not grant the remaining Indigo qualification")
    game.converse(shot, out, "mt-silver-red-revisit", "RedDone", actors["Red"])
    rematch_greeting("Red")
    game.campaign_flag(HOENN, 200, True)
    rematch_greeting("WorldChampion")
    add(checks, "Blue recognizes the Indigo win, Red qualification and World title at Viridian Gym")
    add(checks, "Red's summit battle records the Indigo qualification and unlocks World Championship entry")


def capture_story(private, ids, out, registry, *, guest=False):
    game, shot = open_game(private, ids, StoryGame)
    checks = []
    actors, flags = registry["actors"], registry["flags"]
    try:
        home = JOHTO if guest else KANTO
        game.begin(home, SILVER_FIXTURES[home][0])
        if guest:
            game.campaign_flag(KANTO, 225, True)
            game.at(PROFESSORS[KANTO])
            game.starter_menu(KANTO, 0)
            require(not game.flag(KANTO, 208), "Oak replayed the theft for a guest")
        game.campaign_actor(actors["Mentor"])
        if guest:
            game.converse(shot, out, "blue-route22-johto-guest", "MentorGuest")
            game.flag_is(flags, "MENTOR", False)
            add(checks, "Route 22 Blue recognizes a Johto guest without starting the mentor battle")
        else:
            require(game.badges()[KANTO] == 0, "Pre-Boulder mentor fixture already has a Kanto badge")
            game.view(shot, out, "blue-route22-pallet-mentor", "Mentor")
            game.yes("decline mentor practice", accept=False)
            game.view(shot, out, "blue-route22-decline", "MentorLater", key=0)
            game.settle("decline mentor practice")
            game.flag_is(flags, "MENTOR", False)
            game.view(shot, out, "blue-route22-practice", "Mentor")
            game.yes("accept mentor practice")
            game.start_trainer(shot, out, "blue-route22-mentor", trainer_id(registry, "MENTOR"), portrait=True)
            game.after_battle(shot, out, "blue-route22-mentor-advice", "MentorAdvice")
            game.battle_win("Blue mentor")
            game.flag_is(flags, "MENTOR")
            game.converse(shot, out, "blue-route22-mentor-revisit", "MentorDone", actors["Mentor"])
            add(checks, "Blue's Pallet mentor fight recommends Brock before the Boulder Badge")

        road = actors["SilverRoad"]
        if not guest:
            position_for(game, road)
            game.converse(shot, out, "silver-indigo-road-before-cape", "SilverRoadWaiting")
            require(not defeated(game, road["trainer_id"]), "Silver's Indigo road battle skipped the Cape encounter")
            add(checks, "Silver's second battle stays gated until the Cape victory")
        silver_battle(game, shot, out, actors["SilverCape"], "silver-cerulean-cape", "SilverCape", checks, guest=guest)
        if guest:
            # Climax completed in Johto with no Kanto ordering receipt, as on old saves.
            game.set_regional_flag(210)
            rocket_campaign(game, shot, out, registry, checks, radio_first=True)
            catch_snorlax(game, shot, out, actors, flags, checks)
        else:
            game.converse(shot, out, "copycat-train-without-power", "CopycatLocked", actors["Copycat"])
            rocket_campaign(game, shot, out, registry, checks, radio_first=False)
            clear_gym_floor(game, registry["ordinary"])
            gyms(game, shot, out, registry, checks)
        blue_earth(game, shot, out, registry, checks, guest=guest)
        silver_battle(game, shot, out, road, "silver-indigo-road", "SilverRoad", checks, guest=guest)
        if not guest:
            power(game, shot, out, actors, flags, checks)
            gifts_and_travel(game, shot, out, registry, checks)
            summit(game, shot, out, registry, checks)
        return checks
    finally:
        game.gba.close()


def capture_post_boulder(private, ids, out, registry):
    game, shot = open_game(private, ids, StoryGame)
    actors, flags = registry["actors"], registry["flags"]
    try:
        game.begin(KANTO)
        game.campaign_actor(actors["Brock"])
        game.battle("Pewter Gym Boulder Badge", trainer_id(registry, "BROCK"))
        require(game.badges()[KANTO] == 1, "Brock did not grant the Boulder Badge")
        game.flag_is(flags, "MENTOR", False)
        game.campaign_actor(actors["Mentor"])
        game.view(shot, out, "blue-route22-post-boulder-intro", "Mentor")
        game.yes("accept post-Boulder mentor practice")
        game.start_trainer(shot, out, "blue-route22-post-boulder", trainer_id(registry, "MENTOR"))
        game.after_battle(shot, out, "blue-route22-post-boulder-advice", "MentorAfterBoulder")
        game.battle_win("Blue mentor after Boulder Badge")
        game.flag_is(flags, "MENTOR")
        checks = []
        add(checks, "Route 22 Blue recognizes the Boulder Badge after a first mentor battle")
        return checks
    finally:
        game.gba.close()


def write_executive_save(private, ids, entry, flags):
    game, _ = open_game(private, ids)
    try:
        game.new_game(KANTO)
        game.at(PROFESSORS[KANTO])
        game.starter_menu(KANTO, 0)
        for flag in ("MOON", "POSTER", "LIFT_KEY", "HIDEOUT", "CARD_KEY", "SILPH"):
            game.campaign_flag(KANTO, flags[flag], True)
        game.campaign_actor(entry)
        require(live_object(game, entry["local_id"]), "v1.0.0 fixture must contain the old active executive")
        return game.save_snapshot(), os.getpid(), game.tile()
    finally:
        game.gba.close()


def continue_executive_save(private, ids, entry, flags, snapshot, previous_pid, pos, out, name):
    require(os.getpid() != previous_pid, "Executive Continue reused the v1.0.0 process")
    game, shot = open_game(private, ids, StoryGame)
    try:
        state = Game.continue_game(game)
        require(game.map_is(entry["map"]) and game.tile() == pos and state["hzsv"] == snapshot["hzsv"]
                and state["save_counter"] == snapshot["save_counter"], f"{name}: Continue changed the native save")
        for flag in ("MOON", "HIDEOUT", "SILPH"):
            game.flag_is(flags, flag)
        rocket_hidden(game, entry, name)
        picture(shot, out, name + "-hidden-on-v1.0.0-continue")
        grid = grid_for(game, private.read_bytes(), entry["map"])
        x, y = pos
        outward, back, step = next((outward, back, (x + dx, y + dy))
                                   for dx, dy, outward, back in ((0, 1, "D", "U"), (0, -1, "U", "D"),
                                                                 (1, 0, "R", "L"), (-1, 0, "L", "R"))
                                   if grid_step_ok(grid, x, y, x + dx, y + dy))
        game.field_step(outward, None)
        require(game.tile() == step, f"{name}: could not move the camera after Continue")
        rocket_hidden(game, entry, name)
        game.field_step(back, None)
        require(game.tile() == pos, f"{name}: return step failed after Continue")
        rocket_hidden(game, entry, name)
    finally:
        game.gba.close()


def legacy_review_fixes(rom, ids, legacy, out, registry, checks):
    out.mkdir(exist_ok=True)
    legacy_ids = symbols(legacy)
    legacy_data = legacy.read_bytes()
    with tempfile.TemporaryDirectory(prefix="horizon-m83b-legacy-") as temporary:
        for actor, _, name in EXECUTIVES:
            private = Path(temporary) / f"{actor}.gba"
            entry = registry["actors"][actor]
            old = map_events(legacy_data, legacy_ids, entry["map"])[0][entry["local_id"] - 1]
            require(old[2:4] == (entry["x"], entry["y"]) and old[-1] == 0,
                    f"{name}: expected the original v1.0.0 object without a hide flag")
            shutil.copyfile(legacy, private)
            snapshot = fresh_process(write_executive_save, private, legacy_ids, entry, registry["flags"])
            shutil.copyfile(rom, private)
            fresh_process(continue_executive_save, private, ids, entry, registry["flags"], *snapshot, out, name)
            add(checks, f"{name} remains hidden through a completed v1.0.0 cold Continue and camera movement")

        road = registry["actors"]["SilverRoad"]
        private = Path(temporary) / "silver-road.gba"
        shutil.copyfile(legacy, private)
        snapshot, pid = fresh_process(write_overlap_save, private, legacy_ids, road)
        shutil.copyfile(rom, private)
        fresh_process(continue_overlap_save, private, ids, road | {"id": road["trainer_id"]}, snapshot, pid, out,
                      slug="silver-indigo-road")
        add(checks, "Route 23 Silver spawns safely after moving off his tile on a v1.0.0 cold Continue")


def run(rom, receipt, out, *, audit_only=False, legacy_bundle=None):
    world = receipt["conversion"]["m5_world"]
    story = world["kanto_story"]
    registry = receipt["conversion"]["m4_kanto"]["campaign"]
    actors = registry["actors"].copy()
    actors["Red"] = next(entry for entry in world["overworld_actors"]
                         if entry["script"] == "HorizonKanto_Red")
    for entry in world["kanto_living"]["actors"]:
        role = {
            "HorizonM83_SILPH_CO_11F_Resident1": "SilphPresident",
            "HorizonM83_ROUTE25_SEA_COTTAGE_Resident1": "Bill",
            "HorizonM83_ROUTE24_Resident1": "Bridge",
        }.get(entry["script"])
        if role:
            actors[role] = entry
    actors.update(story["silver_encounters"])
    required = EXTRA | SYMBOLS | set(story["text_labels"]) | OPENING_TEXT | {
        "Task_Fanfare", "Task_ShakeCamera", "sActiveList", "ITEM_POKE_DOLL", "ITEM_MASTER_BALL",
        "HorizonKanto_LiftPanelLocked", "HorizonKanto_BorderRefusal", "RocketHideout_Elevator_Frlg_MapScripts_Floor2",
        "OBJ_EVENT_GFX_HORIZON_SILVER", "TRAINER_PIC_HORIZON_SILVER",
        "SCR_OP_SETTRAINERFLAG", "SCR_OP_CHECKFLAG", "SCR_OP_GOTO_IF", "SCR_OP_SETVAR", "SCR_OP_END",
        "gSpecialVar_Result", "gBattlerPartyIndexes", *(row["script"] for row in story["silver_encounters"].values()),
        *(actors[name]["script"] for name, _, _ in EXECUTIVES),
        *(f"ITEM_TM_{tm}" for _, _, _, _, _, tm, _ in GYMS),
    }
    ids = symbols(rom) | elf_symbols(rom.with_suffix(".elf").read_bytes(), required)
    rom_data = rom.read_bytes()
    checks = []
    out.mkdir(parents=True, exist_ok=True)
    try:
        for actor, _, name in EXECUTIVES:
            entry = actors[actor]
            (obj,) = (obj for obj in map_events(rom_data, ids, entry["map"])[0]
                      if obj[-2] == ids[entry["script"]])
            require(obj[2:4] == (entry["x"], entry["y"]) and obj[-1] == FLAG_TEMP_1,
                    f"{name}: wrong linked object position or hide flag")
            actors[actor] = entry | {"local_id": obj[0]}
        registry = registry | {"actors": actors, "ordinary": world["kanto_living"]["trainers"]}
        audit(rom_data, ids, story, checks)
        audit_review_fixes(rom_data, ids, story, world, registry, checks)
        if legacy_bundle:
            prior = json.loads((legacy_bundle / "receipt.json").read_text())["conversion"]["m4_kanto"]["campaign"]
            for field in ("flags", "tm_receipts", "gift_receipts", "native_flags", "trainer_slots"):
                require(registry[field] == prior[field], f"Kanto save contract changed in {field}")
            add(checks, "All persistent Kanto campaign IDs and receipts match the published v1.0.0 build")
        if not audit_only:
            with tempfile.TemporaryDirectory(prefix="horizon-m83b-verify-") as directory:
                private = Path(directory) / ROM_NAME
                shutil.copyfile(rom, private)
                for guest, subdir in ((False, "kanto-start"), (True, "johto-start")):
                    private.with_suffix(".sav").unlink(missing_ok=True)
                    scenes = out / subdir
                    scenes.mkdir(exist_ok=True)
                    checks.extend(fresh_process(capture_story, private, ids, scenes, registry, guest=guest))
                private.with_suffix(".sav").unlink(missing_ok=True)
                checks.extend(fresh_process(capture_post_boulder, private, ids, out / "kanto-start", registry))
            if legacy_bundle:
                legacy_review_fixes(rom, ids, legacy_bundle / ROM_NAME, out / "v1.0.0-continue", registry, checks)
    finally:
        (out / "story-verification.json").write_text(json.dumps(checks, indent=2) + "\n")
        (out / "screenshots.txt").write_text("".join(
            str(path.relative_to(out)) + "\n"
            for folder in ("kanto-start", "johto-start", "v1.0.0-continue")
            for path in sorted((out / folder).glob("*.png"))
        ))
    print(f"M8.3b: {len(checks)} passed, 0 failed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--legacy-bundle", type=Path)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if not args.audit_only and args.legacy_bundle is None:
        parser.error("--legacy-bundle is required for live cold Continue checks")
    run(*release(args.bundle, "m5"), args.out, audit_only=args.audit_only, legacy_bundle=args.legacy_bundle)
