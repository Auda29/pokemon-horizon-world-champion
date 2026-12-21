#!/usr/bin/env python3
"""Check M5 opening edge cases on the linked cartridge and in live mGBA."""

import argparse
import json
from pathlib import Path
import struct

from ds_to_gba.regional_dialogue_m5 import HOENN as HOENN_DIALOGUE
from gba_m3_verify import A, B, DOWN, HOENN, JOHTO, KANTO, LEFT, PROFESSORS, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import (BIRCH_LAB, GUEST_HOUSES, ROWAN_LAB, dialogue_bytes, dialogue_lines,
                           live_object, require, train, trainer_table_count)
from gba_m8_verify import (BALLS, LAKE_VERITY, M82_TEXT, ROUTE_201, SANDGEM, OpeningGame, assert_table,
                           capture_field_dialogue, capture_pages, ceremony, picture, silver_scene)
from gba_m86_verify import cartridge, script_text
from gba_m9_verify import load_bundle
from gba_m95_verify import expected_topology, topology

ROM = 0x08000000
ROUTE_22 = ("MAP_ROUTE22", 25, 5)
RIVALS = {
    "CHAMPION_RIVAL_FRLG": (888, 889, 1399, 2928),
    "HORIZON_SILVER": (855, 977, 978, 2970, 2971, 2972),
    "HORIZON_BARRY": (864, 1917, 1918, 1919, 1920, 1921),
}


def check_opening_scripts(data, ids):
    def plain(label):
        return b"\0".join(dialogue_lines(script_text(data, ids[label])))

    previews = [(f"HorizonM8_{name}Ball", dex, f"HorizonM8_Text_{name}")
                for table in BALLS.values() for name, _, _, dex in table]
    previews.append(("HorizonM8_LakePreview", 0x8008, "HorizonM8_Text_LakeConfirm"))
    for label, species, prompt in previews:
        # The picture must close before branching on Yes, No or B.
        start = ids[label] - ROM
        commands = struct.pack("<BHBBBHHBBIBBB", ids["SCR_OP_SHOWMONPIC"], species, 10, 3,
                               ids["SCR_OP_PLAYMONCRY"], species, 0, ids["SCR_OP_LOAD_WORD"], 0,
                               ids[prompt], ids["SCR_OP_CALL_STD"], ids["MSGBOX_YESNO"], ids["SCR_OP_HIDEMONPIC"])
        require(commands in data[start:start + 64], label + " preview, cry, confirmation or cleanup")

    for label, phrase in (
        ("HorizonM3_Text_ReceivedPass", "ferry ports"),
        ("HorizonM5_Text_PalletHomeWallSign", "WORLD MAP"),
        ("HorizonM102_TownMap_Text", "WORLD MAP"),
        ("HorizonM14_ROUTE2_VIRIDIAN_FOREST_NORTH_ENTRANCE_2_Text", "Cascade Badge"),
        ("HorizonM97_ElmRoostText", "Roost TM"),
        ("HorizonSinnoh_GateBikeText", "reopen the road"),
        ("HorizonSinnoh_BikeReceiptText", "Mach Bike"),
        ("HorizonM14_SINNOH_ROUTE_206_9_Intro", "quick battle"),
    ):
        require(dialogue_bytes(phrase) in plain(label), f"Missing {phrase} in {label}")
    for label in ("PickupCall", "AssistantWait"):
        require(dialogue_bytes("Pokégear") not in plain("HorizonM2b_Text_" + label), "Unintroduced phone")

    signs = [f"HorizonM83_ROUTE{route}_Sign1_Text" for route in (1, 5, 6, 11, 13, 19, 22)]
    signs += ["HorizonM83_PEWTER_CITY_Resident3_Text", "HorizonM84_JOHTO_ROUTE29_Sign1_Text",
              "HorizonM84_JOHTO_ROUTE30_Sign1_Text", "HorizonM84_JOHTO_ROUTE30_Sign2_Text"]
    for label in signs:
        text = script_text(data, ids[label])
        require(b"\xfb" not in text or b"\0" in text.rsplit(b"\xfb", 1)[1], label + " orphan page")

    # Each first award plays MUS_OBTAIN_ITEM directly before its own message.
    for label in ("HorizonM3_Text_ReceivedPass", "HorizonM3_Text_LakeReceived", "HorizonM2b_Text_MysteryEgg",
                  "HorizonM2b_Text_Pokedex", "HorizonM2b_Text_AssistantEgg", "HorizonM186_GiftText"):
        receipt = struct.pack("<BHBBI", ids["SCR_OP_PLAYFANFARE"], 370, ids["SCR_OP_LOAD_WORD"], 0, ids[label])
        require(receipt in data, label + " lacks its fanfare")
    start = ids["HorizonM84b_Route30"] - ROM
    end = ids["HorizonM84b_Route30Elm"] - ROM
    route = data[start:end]
    require(struct.pack("<H", ids["SPECIAL_HorizonM3_IsGuestHere"]) in route
            and route.count(struct.pack("<I", ids["HorizonM84b_Route30Elm"])) == 2,
            "Route 30 must send guests and Silver victors back to Elm")
    require("LittlerootTown_ProfessorBirchsLab_EventScript_DeclineSeeingRival" not in ids,
            "Birch's mandatory survey loop remains")


def audit(data, ids, world):
    check_opening_scripts(data, ids)
    labels = M82_TEXT | {"HorizonM3_Text_ReceivedPass"}
    for region in ("kanto_story", "johto_story"):
        labels.update(world[region]["text_labels"])
    labels.update(f"{room}_Text_{key}" for room, rows in HOENN_DIALOGUE.items() for key in rows)
    start = ids["gFontNormalLatinGlyphWidths"] - ROM
    widths = data[start:start + 256]
    player = bytes([max(range(0xBB, 0xEF), key=widths.__getitem__)]) * 7
    maxima = {}
    lines = 0
    for label in sorted(labels):
        text = script_text(data, ids[label]).replace(b"\xfd\x01", player)
        if b"\xfd\x02" in text:
            names = ("TREECKO", "TORCHIC", "MUDKIP") if "Birch" in label else ("BULBASAUR", "CHARMANDER", "SQUIRTLE")
            name = max(map(dialogue_bytes, names), key=lambda word: sum(widths[c] for c in word))
            for control in (2, 3, 4):
                text = text.replace(bytes([0xFD, control]), name)
        require(not any(c in text for c in (0xFC, 0xFD)), f"{label}: unmeasured control code")
        rows = dialogue_lines(text)
        lines += len(rows)
        maxima[label] = max(sum(widths[c] for c in row) for row in rows)
        require(maxima[label] <= 208, f"{label}: line is {maxima[label]} px")
    peak = max(maxima, key=maxima.get)
    print(f"{len(labels)} labels, {lines} lines, peak {maxima[peak]} px at {peak}")
    count = trainer_table_count(world)
    checked = {}
    for portrait, opponents in RIVALS.items():
        for opponent in opponents:
            rows = []
            for bank in range(3):
                start = ids["gTrainers"] - ROM + 52 * (bank * count + opponent)
                row = data[start:start + 52]
                if not any(row[8:12]):
                    continue
                title = "RIVAL" if portrait.startswith("HORIZON_") else ("CHAMPION" if opponent == 2928 else "LEADER")
                require(row[28] == ids["TRAINER_CLASS_" + title] and row[32] == ids["TRAINER_PIC_" + portrait],
                        f"Trainer {opponent}, bank {bank}: wrong class or portrait ({row[28]}, {row[32]})")
                rows.append(dict(bank=bank, title=title, portrait=portrait))
            require(rows, f"Trainer {opponent} is missing")
            checked[opponent] = rows
    return dict(lines=lines, peak=maxima[peak], widths=maxima, trainers=checked)


def border(game, shot, out, spot, name, label):
    room, x, y, direction = spot
    game.warp(room, x, y)
    capture_field_dialogue(game, shot, out, name, label, key=direction)
    require(game.map_is(room) and game.tile() == (x, y), f"{name}: player crossed the boundary")


def first_touch(game, home):
    """Use each ball as the first interaction on a fresh lab visit, then decline."""
    game.new_game(home)
    professor = "Oak" if home == KANTO else "Elm"
    welcome = game.symbols[f"HorizonM8_Text_{professor}Welcome"]
    prefix = game.gba.read(welcome, 16).split(b"\xfd", 1)[0]
    for name, x, _, species in BALLS[home]:
        game.at((PROFESSORS[home][0], x, 5, UP))
        game.gba.press(A)
        game.wait(lambda: game.task("Task_DrawFieldMessage") is not None
                  and game.gba.read(game.symbols["gStringVar4"], len(prefix)) == prefix,
                  name + " welcome", 600)
        speaker = dialogue_bytes(professor.upper() + ": ")
        game.wait(lambda: game.gba.read(game.symbols["gStringVar4"], len(speaker)) == speaker
                  and dialogue_bytes(BALLS[home][0][0]) in game.gba.read(game.symbols["gStringVar4"], 40),
                  name + " profiles", 3600, A)
        game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, name + " confirmation", 1800, A)
        preview = game.task("Task_PokemonPicWindow")
        require(preview is not None and game.read("gTasks", 16, preview + 10) == species and
                game.gba.read(game.symbols["gStringVar4"], len(name)) == dialogue_bytes(name),
                "Ball offered the wrong partner")
        if x == 9:
            game.gba.step(20)
            game.gba.press(DOWN)
            game.gba.press(A)
        else:
            game.yes("decline " + name, accept=False)
        game.settle("cancel " + name)
        require(game.task("Task_PokemonPicWindow") is None, "Preview survived cancellation")
        assert_table(game, home)
        require(not game.flag(home, 227) and not game.flag(home, 208 if home == KANTO else 219),
                "A declined offer granted a starter or triggered a theft")


def supplies(game, shot, out):
    from gba_m15_verify import count, fill

    game.new_game(KANTO)
    game.at(PROFESSORS[KANTO])
    _, original = fill(game, "POKE_BALLS", "ITEM_GREAT_BALL")
    game.starter_menu(KANTO, 2)
    require(not game.save_variable(0x408B) and not count(game, "ITEM_POKE_BALL", "POKE_BALLS"),
            "Full Bag marked Oak's supplies as delivered")
    game.walk_to((6, 10))
    game.gba.step(18, DOWN)
    capture_field_dialogue(game, shot, out, "oak-reminder", "HorizonM8_Text_OakReminder", key=0)
    # The door stays passable. Retry at the original aide after another visit.
    game.at((PROFESSORS[KANTO][0], 4, 11, LEFT))
    slots, _ = fill(game, "POKE_BALLS", "ITEM_GREAT_BALL")
    game.write(slots, original)
    for _ in range(2):
        game.gba.press(A)
        game.settle("Oak aide retry")
        require(game.save_variable(0x408B) and count(game, "ITEM_POKE_BALL", "POKE_BALLS") == 5,
                "Oak aide failed to grant five Balls exactly once")


def mystery_egg(game, shot, out):
    game.new_game(JOHTO)
    game.at(PROFESSORS[JOHTO])
    game.starter_menu(JOHTO, 0)
    game.at(("MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE", 5, 5, UP))
    game.write(game.symbols["gParties"] + 86, bytes([1, 0]))
    game.gba.press(A)
    capture_pages(game, shot, out, "mystery-egg", "HorizonM2b_Text_MysteryEgg")
    capture_pages(game, shot, out, "oak-dex", "HorizonM2b_Text_Pokedex", key=A)
    game.yes("rest before Silver", advance=True)
    game.settle("rest after Oak's award")
    require(struct.unpack_from("<H", game.party(), 86)[0] > 1, "First-visit heal failed")
    game.talk("HorizonM2b_Text_OakReturn", forbidden="HorizonM8_Text_Rest")


def kanto(game, shot, out):
    game.new_game(KANTO)
    for x in (12, 13):
        border(game, shot, out, ("MAP_PALLET_TOWN", x, 0, UP), f"pallet-north-{x}", "HorizonM8_Text_PalletGuard")
    game.warp(*ROUTE_22)
    require(not live_object(game, 1), "Blue appeared before the ceremony")
    picture(shot, out, "route22-before-oak")
    game.at(PROFESSORS[KANTO])
    game.gba.press(A)
    ceremony(game, shot, out, KANTO, "professor")
    game.settle("Oak directs the player to the table")
    require(game.task("Task_HandleMultichoiceInput") is None, "Oak still offers a menu")
    assert_table(game, KANTO)
    require(not game.flag(KANTO, 227) and not game.flag(KANTO, 208), "Cancellation committed story flags")
    name, x, _, _ = BALLS[KANTO][1]
    game.at((PROFESSORS[KANTO][0], x, 5, UP))
    game.gba.press(A)
    ceremony(game, shot, out, KANTO, "ball")
    capture_pages(game, shot, out, "starter-offer", "HorizonM8_Text_" + name)
    game.yes("choose partner")
    capture_pages(game, shot, out, "oak-receipt", "HorizonM3_Text_OakReceived")
    text = game.gba.read(game.symbols["gStringVar4"], 160).split(b"\xff", 1)[0]
    require(any(dialogue_bytes(word) in text for word in (name, name.upper())), "Missing species on receipt")
    game.gba.press(A)
    capture_pages(game, shot, out, "oak-handoff", "HorizonM8_Text_OakHomeHandoff")
    stolen, _ = silver_scene(game, shot, out, name)
    game.warp(*ROUTE_22)
    require(live_object(game, 1), "Blue stayed hidden after the ceremony")
    for badges, label, slug in ((0, "HorizonKanto_Text_OakBrock", "brock"),
                                (1, "HorizonKanto_Text_OakBadges", "badges"),
                                (4, "HorizonM3_Text_ReceivedPass", "pass"),
                                (4, "HorizonKanto_Text_OakRevisit", "harbor")):
        game.grant_campaign_badges(KANTO, badges)
        game.at(PROFESSORS[KANTO])
        assert_table(game, KANTO, (name, stolen))
        capture_field_dialogue(game, shot, out, "oak-" + slug, label)
        require(game.flag(KANTO, 248) == (badges >= 4), "Wrong Travel Pass eligibility")
    game.grant_campaign_badges(KANTO, 7)
    game.warp(*ROUTE_22)
    require(not live_object(game, 1), "Blue stayed on Route 22 with seven badges")
    picture(shot, out, "route22-seven-badges")


def sinnoh(game, shot, out):
    game.new_game(KANTO)
    game.at(PROFESSORS[KANTO])
    game.starter_menu(KANTO, 0)
    game.grant_campaign_badges(KANTO, 4)
    game.at(PROFESSORS[KANTO])
    game.grant_pass(KANTO)
    game.at(game.piers[KANTO])
    game.sail(KANTO, SINNOH, first=True)
    game.at(GUEST_HOUSES[SINNOH])
    capture_pages(game, shot, out, "twinleaf-before-tv", "HorizonM8_Text_TwinleafTV", key=A)
    game.yes("stay in Twinleaf", accept=False, advance=True)
    game.settle("host goodbye")
    barry, case = (LAKE_VERITY, 39, 39, UP), (LAKE_VERITY, 38, 37, UP)
    for spot, name in ((barry, "barry"), (case, "briefcase")):
        game.at(spot)
        capture_field_dialogue(game, shot, out, name + "-before-tv", "HorizonM3_Text_BarryNeedsTV")
    border(game, shot, out, (ROUTE_201, 63, 4, RIGHT), "201-before-tv", "HorizonM3_Text_BarryNeedsTV")
    game.watch_report()
    game.at(barry)
    capture_field_dialogue(game, shot, out, "barry-after-tv", "HorizonM3_Text_BarryWaiting")
    train(game)
    game.at(case)
    for row in (0, 2):
        game.choose(row, "open the field case")
        game.yes("cancel Lake Verity choice", accept=False)
        game.settle("close field case")
        require(not game.flag(SINNOH, 227) and game.task("Task_PokemonPicWindow") is None,
                "Lake Verity cancellation left a starter or preview")
    game.choose(1, "open the field case")
    game.yes("confirm Chimchar")
    game.wait(lambda: game.callback("CB2_InitBattle"), "Barry challenge", 1800, A)
    game.settle("first battle", 8000)
    require(game.flag(SINNOH, 235) and not game.flag(SINNOH, 228), "Debrief skipped")
    # Simulate a return after losing the first duel, with the case already empty.
    game.campaign_flag(SINNOH, 235, False)
    border(game, shot, out, (ROUTE_201, 63, 4, RIGHT), "201-retry", "HorizonM8_Text_BarryRetry")
    game.campaign_flag(SINNOH, 235, True)
    for spot, name in (((SANDGEM, 24, 0, UP), "sandgem"), (("MAP_SINNOH_ROUTE_202", 12, 0, UP), "202"),
                       (("MAP_SINNOH_JUBILIFE_CITY", 69, 20, RIGHT), "jubilife")):
        border(game, shot, out, spot, name + "-before-rowan", "HorizonM8_Text_RowanRedirect")
    game.at(("MAP_SINNOH_ROUTE_203", 9, 13, UP))
    capture_field_dialogue(game, shot, out, "203-before-rowan", "HorizonM8_Text_RowanRedirect")
    for room, x, y in (("MAP_SINNOH_OREBURGH_MINE_B2F", 27, 15), ("MAP_SINNOH_OREBURGH_CITY_GYM", 6, 5)):
        game.campaign_actor(dict(map=room, x=x, y=y))
        game.talk("HorizonM8_Text_RowanRedirect")
        require(not game.flag(SINNOH, 128), "Roark progressed before the debrief")
    game.at(ROWAN_LAB)
    capture_field_dialogue(game, shot, out, "rowan", "HorizonM3_Text_RowanDone")
    require(game.flag(SINNOH, 228), "Rowan did not release the north road")
    game.warp(SANDGEM, 24, 0)
    game.wait(lambda: game.map_is("MAP_SINNOH_ROUTE_202"), "Route 202 after Rowan", 120, UP)


def eterna(game, shot, out):
    from gba_m15_verify import count
    from gba_m162_verify import checkpoint

    game.new_game(KANTO)
    game.at(PROFESSORS[KANTO])
    game.starter_menu(KANTO, 0)
    game.grant_campaign_badges(SINNOH, 2)
    game.campaign_flag(SINNOH, 204, True)
    game.at(("MAP_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_4F", 7, 8, UP))
    ids = game.symbols
    game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETTRAINERFLAG"], 1924))
    reset = checkpoint(game)
    for bike in (None, "ITEM_MACH_BIKE", "ITEM_ACRO_BIKE"):
        reset()
        if bike:
            game.run_fixture(struct.pack("<BHH", ids["SCR_OP_ADDITEM"], ids[bike], 1))
            game.talk("HorizonSinnoh_EternaJupiterResultText", forbidden="HorizonSinnoh_BikeReceiptText")
        else:
            capture_pages(game, shot, out, "mach-bike", "HorizonSinnoh_BikeReceiptText", key=A)
            game.settle("bike shop owner reopens the road", 2400)
        require(game.flag(SINNOH, 137), "Jupiter did not reopen Cycling Road")
        for item in ("ITEM_MACH_BIKE", "ITEM_ACRO_BIKE"):
            require(count(game, item, "KEY_ITEMS") == int(item == (bike or "ITEM_MACH_BIKE")),
                    f"Eterna changed bike ownership for {bike}")


def hoenn_checkpoint(game):
    game.new_game(KANTO)
    game.at(PROFESSORS[KANTO])
    game.starter_menu(KANTO, 0)
    game.grant_campaign_badges(KANTO, 4)
    for bit in (224, 225, 227, 228, 234):
        game.campaign_flag(HOENN, bit, True)
    train(game)


def setup(game, variables, show):
    # Native Hoenn story states and object flags, set via the game's script commands.
    return (b"".join(struct.pack("<BHH", game.symbols["SCR_OP_SETVAR"], var, value)
                     for var, value in variables.items())
            + b"".join(struct.pack("<BH", game.symbols["SCR_OP_CLEARFLAG"], flag) for flag in show))


def route103(game, shot, out, *, gender=0, rustboro=False):
    hoenn_checkpoint(game)
    game.write(game.blocks()[1] + 8, bytes([gender]))
    name = "Brendan" if gender else "May"
    if rustboro:
        game.at(("MAP_RUSTBORO_CITY", 16, 51, UP), setup(game, {0x408D: 0}, [0x32E]))
        capture_pages(game, shot, out, "rustboro-" + name, "HorizonM8_Text_Meet" + name, key=A)
        return
    game.at(("MAP_ROUTE103", 10, 4, UP), setup(game, {0x4084: 3, 0x408D: 0}, [0x2D3]))
    capture_pages(game, shot, out, "103-" + name, "HorizonM8_Text_Meet" + name, key=A)
    capture_pages(game, shot, out, "103-" + name + "-challenge", "Route103_Text_" + name + "LetsBattle", key=A)
    game.wait(lambda: game.callback("CB2_InitBattle"), "Route 103 battle", 2400, A)
    game.settle("Route 103 return", 12000)
    require(game.read("gBattleOutcome", 8) == 1, "Route 103 victory missing")


def birch_supplies(game, shot, out):
    from gba_m15_verify import count, fill

    hoenn_checkpoint(game)
    ids = game.symbols
    for rival in ("May", "Brendan"):
        game.at(BIRCH_LAB, setup(game, {0x4084: 5}, [0x2D1]))
        slots, original = fill(game, "POKE_BALLS", "ITEM_GREAT_BALL")
        script = "LittlerootTown_ProfessorBirchsLab_EventScript_" + rival + "GivePokeBalls"
        game.start_fixture(struct.pack("<BBIB", ids["SCR_OP_LOCKALL"], ids["SCR_OP_CALL"],
                                       ids[script], ids["SCR_OP_RELEASEALL"]))
        capture_field_dialogue(game, shot, out, rival + "-pending", "HorizonM8_Text_BirchPending")
        require(game.save_variable(0x4091), "Full Bag lost the pending Ball gift")
        game.gba.press(A)
        game.settle("retry while full")
        require(game.save_variable(0x4091), "Failed retry consumed Birch's gift")
        game.write(slots, original)
        before = count(game, "ITEM_POKE_BALL", "POKE_BALLS")
        game.gba.press(A)
        game.settle("retry after making room")
        require(not game.save_variable(0x4091) and count(game, "ITEM_POKE_BALL", "POKE_BALLS") == before + 5,
                "Birch did not deliver the five pending Balls")


def reminders(game, shot, out):
    hoenn_checkpoint(game)
    for stage, reminder in ((3, "AfterRescue"), (4, "Lab"), (5, "Road")):
        game.at(("MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F", 2, 7, UP),
                setup(game, {0x4084: stage}, [0x2F6]))
        capture_pages(game, shot, out, f"host-{stage}", "HorizonM8_Text_HoennHost" + reminder, key=A)
        game.yes("decline return", accept=False, advance=True)
        game.settle("host farewell")
        if stage != 4:  # The lab's state 4 debrief is automatic.
            game.at(BIRCH_LAB, setup(game, {0x4084: stage}, [0x2D1]))
            label = ("LittlerootTown_ProfessorBirchsLab_Text_BirchRivalGoneHome" if stage == 3
                     else "HorizonM8_Text_BirchRoad")
            capture_pages(game, shot, out, f"birch-{stage}", label, key=A)
            if stage == 3:
                game.settle("lab farewell")


def norman(game, shot, out):
    hoenn_checkpoint(game)
    entrance = ("MAP_PETALBURG_CITY_GYM", 4, 108, UP)
    game.at(entrance, setup(game, {0x4085: 0}, [0x304]))
    capture_pages(game, shot, out, "norman-veteran", "HorizonM8_Text_NormanVeteran", key=A)
    capture_pages(game, shot, out, "norman-intro", "PetalburgCity_Gym_Text_NormanYoureHereWithYourPokemon", key=A)
    capture_pages(game, shot, out, "wally", "PetalburgCity_Gym_Text_WallyIdLikeAPokemon", key=A)
    game.wait(lambda: game.callback("CB2_InitBattle"), "Wally tutorial", 8000, A)
    game.gba.step(560)
    picture(shot, out, "wally-tutorial")
    label = "PetalburgCity_Gym_Text_NormanGoCollectBadges"
    game.wait(lambda: game.task("Task_DrawFieldMessage") is not None and game.message_is(label),
              "Wally returns with Ralts", 18000, A)
    capture_field_dialogue(game, shot, out, "norman-four", label, key=0)
    game.set_qualifications(1)
    game.at(entrance)
    capture_pages(game, shot, out, "norman-champion", "HorizonM8_Text_NormanChampion", key=A)
    capture_field_dialogue(game, shot, out, "norman-reminder", "PetalburgCity_Gym_Text_NormanGoToRustboro")


CASES = {"kanto": kanto, "sinnoh": sinnoh, "supplies": supplies, "egg": mystery_egg,
         "oak-balls": lambda game, *_: first_touch(game, KANTO),
         "elm-balls": lambda game, *_: first_touch(game, JOHTO),
         "eterna": eterna, "birch-supplies": birch_supplies, "may": route103,
         "brendan": lambda *args: route103(*args, gender=1),
         "rustboro": lambda *args: route103(*args, rustboro=True), "reminders": reminders, "norman": norman}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    results = audit(maps.rom, ids, receipt["conversion"]["m5_world"])
    results["topology_sha256"] = topology(maps)
    require(results["topology_sha256"] == expected_topology(ids), "Map, warp or flag owners changed")
    (args.out / "audit.json").write_text(json.dumps(results, indent=2) + "\n")
    for case in args.case or CASES:
        with cartridge(rom, ids, args.out, case, OpeningGame) as (game, shot, _):
            CASES[case](game, shot, args.out)
        print(f"PASS {case}", flush=True)


if __name__ == "__main__":
    main()
