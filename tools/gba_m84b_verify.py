#!/usr/bin/env python3
"""Verify the linked M5 Johto campaign and capture native 3× frames."""

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba.johto_story import ELITE, GYMS, PICKUPS
from ds_to_gba.johto_story_m5 import ALPHA, PREFIX, STORY, audit_text
from gba_m2a_verify import WARP, WAITSTATE
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, HOENN, JOHTO, KANTO, RIGHT, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m5_verify import EXTRA, TARGETS, PROFESSORS, ROM_NAME, add, dialogue_lines, live_object, open_game, release, require
from gba_m5_verify import train, trainer_table_count
from gba_m56_playtest import grid_step_ok
from gba_m83_verify import GLYPHS, ROM_START, map_events, native_flag, position_for
from gba_m83b_verify import StoryGame
from gba_m8_verify import LEGACY_SHA, SYMBOLS, OpeningGame, capture_pages, cross_into, descend, grid_for
from gba_m8_verify import leave_house, object_gfx, opening, picture, starter_and_city, verify_bedroom
from gba_m84_verify import audit_palettes, clear_ordinary, linked_pickup_counts, palette_updates
from gba_save_restart_test import Game, elf_symbols

OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m8_4b"
MUS_OBTAIN_BADGE = 369
MYSTERY_EGG, TOGEPI_EGG, FLASH = 188, 191, 195
GLYPHS = GLYPHS | {0xB0: '…'}
SILPH_FIRST, RADIO_FIRST, OAK_THEFT, ELM_THEFT = 200, 201, 208, 219
GYM_IDS = (856, *range(865, 872))
EXECUTIVE_BITS = dict(Proton=196, Petrel=207, Ariana=208, Archer=210)
EXECUTIVE_IDS = dict(zip(("Proton", "Petrel", "Ariana", "Archer"), range(872, 876), strict=True))
CHERRY = "MAP_JOHTO_CHERRYGROVE_CITY"
ROUTE29, ROUTE30 = "MAP_JOHTO_ROUTE29", "MAP_JOHTO_ROUTE30"
ACTIONS = {"Cut": 0, "Fly": 1, "Surf": 2, "Strength": 3, "RockSmash": 5, "Waterfall": 6, "Whirlpool": 8}
KANTO_CUT_ROOM = "MAP_SSANNE_CAPTAINS_OFFICE"


def text(name, prefix=PREFIX):
    return prefix + "Text_" + name


def audit(rom, elf, ids, receipt, checks):
    world = receipt["conversion"]["m5_world"]
    story = world["johto_story"]
    measured = receipt["measured"]
    require(measured["rom_used_bytes"] < 30 * 1024**2
            and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["hzsv_v3_bytes"] == 1024, "ROM or SaveBlock1 budget changed")
    add(checks, "Linked ROM and HZSV v3 hardware budgets", **measured)

    widths_start = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    widths = rom[widths_start:widths_start + 256]
    maxima = {}
    labels = set(story["text_labels"]) | set(world["johto_living"]["text_labels"])
    for label in sorted(labels):
        start = ids[label] - ROM_START
        raw, eos, _ = rom[start:start + 1024].partition(b"\xff")
        rows = dialogue_lines(raw)
        require(eos and all(row and all(glyph in GLYPHS for glyph in row) for row in rows),
                f"{label}: invalid linked dialogue")
        audit_text(label, " ".join("".join(GLYPHS[glyph] for glyph in row) for row in rows))
        maxima[label] = max(sum(widths[glyph] for glyph in row) for row in rows)
        require(maxima[label] <= 208, f"{label}: {maxima[label]} pixel line")
    widest = max(maxima, key=maxima.get)
    add(checks, "Linked Johto story and living-world text passes the font and retired-stub audits",
        labels=len(labels), max_line_px=maxima[widest], widest_label=widest, remaining_stubs=0)

    latest = palette_updates(world)
    palettes = {k: latest.get(k, v) for k, v in story["obj_palettes"].items()}
    require(len(palettes) == 151, "Missing linked Johto palette entries")
    events = {name: map_events(rom, ids, name) for name in palettes}
    audit_palettes(rom, ids, palettes, events)
    add(checks, "Johto story maps are inside the OBJ palette cap", maps=len(palettes), maximum=max(palettes.values()))

    for name in ("CherrySilver", "AzaleaSilver", "BurnedSilver", "RoadSilver"):
        entry = story["actors"][name]
        trainer = story["trainers"][name]
        obj = events[entry["map"]][0][entry["local_id"] - 1]
        require(obj[1] == ids["OBJ_EVENT_GFX_HORIZON_SILVER"] and obj[-2] == ids[entry["script"]],
                f"{name}: linked Silver sprite or script mismatch")
        index = trainer_table_count(world) + trainer["id"]
        row = ids["gTrainers"] - ROM_START + index * 52
        require(rom[row + 32] == ids["TRAINER_PIC_HORIZON_SILVER"], f"{name}: wrong linked portrait")
    add(checks, "All four Johto Silver duels link the existing Silver sprite and portrait",
        trainers=[story["trainers"][name]["id"] for name in ("CherrySilver", "AzaleaSilver", "BurnedSilver", "RoadSilver")])

    for name in ("GoldenrodSilver", "Eusine", "DenClair"):
        entry = story["actors"][name]
        obj = events[entry["map"]][0][entry["local_id"] - 1]
        require(obj[1] == ids[entry["graphics_id"]] and obj[-2] == ids[entry["script"]],
                f"{name}: linked cameo sprite or script mismatch")
    clair = story["actors"]["DenClair"]
    require(clair["graphics_id"] == story["actors"]["Clair"]["graphics_id"]
            and events[clair["map"]][0][clair["local_id"] - 1][-1] == 1,
            "The shrine Clair must match the Gym sprite and be gated by FLAG_TEMP_1")

    counts, _ = linked_pickup_counts(rom, elf, ids)
    virtual = [r["flag_id"] for key in ("kanto_items", "johto_items") if key in world
               for r in world[key]["visible"] + world[key]["hidden"] if r["flag_id"] >= 0x1000]
    require(len(virtual) == len(set(virtual)) and all(counts[f] == 1 for f in virtual)
            and not counts[0x10FF], "M15 pickup or Itemfinder flag collision")
    for name, rocket in story["executives"].items():
        entry = story["actors"][name]
        obj = events[entry["map"]][0][entry["local_id"] - 1]
        require(obj[-1] == rocket["flag_id"] and counts[rocket["flag_id"]] == 1, f"{name}: hide flag reused")
    add(checks, "Four Johto executive hide flags have unique linked owners")


class JohtoStoryGame(OpeningGame, StoryGame):
    def position(self, actor):
        if "approach" in actor:
            position_for(self, actor)
        else:
            self.campaign_actor(actor)
        require(live_object(self, actor["local_id"]), f"{actor['script']}: actor did not spawn")

    def page(self, shot, out, file, label, *, key=0):
        capture_pages(self, shot, out, file, label, key=key)

    def after(self, shot, out, file, label):
        self.wait(lambda: self.task("Task_DrawFieldMessage") is not None
                  and self.message_is(label), file, 18000, A)
        self.page(shot, out, file, label)

    def visit(self, shot, out, entry, file, label):
        self.position(entry)
        self.page(shot, out, file, label, key=A)
        self.settle(file, 3600)

    def prepare(self):
        self.prepare_campaign_party()
        self.set_fixture_moves((406, 0, 0, 0))  # Dragon Pulse has no Gen IV type immunity.

    def start_fight(self, shot, out, file, entry, label, trainer=None, *, portrait=False):
        self.prepare()
        self.position(entry)
        self.page(shot, out, file + "-intro", label, key=A)
        if trainer is None:
            self.wait(lambda: self.callback("CB2_InitBattle"), file + " battle", 3600, A)
            self.wait(lambda: self.read("gBattle_BG0_Y", 16) == 160, file + " action menu", 4800, A)
            picture(shot, out, file + "-battle")
        else:
            self.start_trainer(shot, out, file, trainer, portrait=portrait)

    def require_badge_fanfare(self, label):
        song, player, _ = struct.unpack("<IHH", self.gba.read(self.symbols["gSongTable"] + MUS_OBTAIN_BADGE * 8, 8))
        info = self.gba.read32(self.gba.core, self.symbols["gMPlayTable"] + player * 12)
        self.wait(lambda: self.task("Task_Fanfare") is not None
                  and self.message_is(label) and self.gba.read32(self.gba.core, info) == song,
                  "native MUS_OBTAIN_BADGE", 18000, A)

    def is_defeated(self, slot):
        offset = 512 + 128 * JOHTO + slot // 8
        return bool(self.record()[offset] & (1 << (slot % 8)))

    def dialogue_actor(self, entry, position, graphics):
        actor = self.visible_actor(entry["local_id"], position)
        require(object_gfx(actor) == self.symbols["OBJ_EVENT_GFX_" + graphics],
                f"{entry['script']}: wrong live overworld sprite")
        sprite = self.gba.read(self.symbols["gSprites"] + 68 * actor[35], 68)
        x, y, dx, dy, left, top = struct.unpack_from("<hhhhbb", sprite, 0x20)
        x, y = x + dx, y + dy
        if sprite[62] & 2:
            x += struct.unpack("<h", self.gba.read(self.symbols["gSpriteCoordOffsetX"], 2))[0]
            y += struct.unpack("<h", self.gba.read(self.symbols["gSpriteCoordOffsetY"], 2))[0]
        require(0 <= x + left < x - left <= 240 and 0 <= y + top < y - top <= 112,
                f"{entry['script']}: sprite at ({x}, {y}) overlaps the dialogue box or screen edge")
        return actor


def play_opening(game, rom, shot, out, home, actors, checks):
    opening(game, shot, out, home, checks)
    verify_bedroom(game, rom, shot, out, home, checks)
    descend(game, rom, home)
    leave_house(game, rom, home)
    starter_and_city(game, rom, shot, out, home, checks)

    guest = home == KANTO
    slug = "kanto-guest" if guest else "johto-home"
    if guest:
        require(game.flag(KANTO, OAK_THEFT), "Pallet starter ceremony did not record Oak's theft")
        game.at((KANTO_CUT_ROOM, 5, 5, UP))
        game.page(shot, out, "kanto-captain-cut-guide", text("Cut", "HorizonKanto_"), key=A)
        game.settle("Captain's Cut gift")
        game.qualify(KANTO)
        game.at(PROFESSORS[KANTO])
        game.grant_pass(KANTO)
        game.at(game.piers[KANTO])
        game.sail(KANTO, JOHTO, first=True)
        # Match the zero-badge opening level checkpoint after the real ferry crossing.
        game.grant_campaign_badges(KANTO, 0)
        game.at(PROFESSORS[JOHTO])
        game.starter_menu(JOHTO, 0)
    else:
        cross_into(game, rom, CHERRY, ROUTE30)
    train(game)
    clear_ordinary(game)

    waiting = "CherryWaitingGuest" if guest else "CherryWaiting"
    game.visit(shot, out, actors["CherrySilver"], slug + "-silver-before-egg", text(waiting))
    require(not game.flag(JOHTO, ELM_THEFT) and not game.is_defeated(855),
            "Meeting Silver early committed the Johto theft or duel")
    game.position(actors["MrPokemon"])
    game.page(shot, out, slug + "-mr-pokemon", text("MysteryEgg", ALPHA), key=A)
    oak = text("OakGuest") if guest else text("Pokedex", ALPHA)
    game.page(shot, out, slug + "-oak-cameo", oak, key=A)
    game.settle("Oak conversation")
    require(game.flag(JOHTO, MYSTERY_EGG) and native_flag(game, 0x861),
            "Mr. Pokémon or Oak did not leave the egg and global Pokédex available")

    cherry_silver = actors["CherrySilver"]
    if guest:
        game.start_fight(shot, out, slug + "-cherrygrove-silver", cherry_silver, text("SilverGuest"), 855,
                         portrait=True)
        require(game.object_tile(cherry_silver["local_id"]) == (cherry_silver["x"], cherry_silver["y"]),
                "Talking directly to Silver started the automatic approach")
    else:
        game.prepare()
        game.warp(CHERRY, 62, 9)
        require(game.object_tile(cherry_silver["local_id"]) == (60, 11),
                "Silver must begin below the road before the return trigger")
        game.page(shot, out, slug + "-cherrygrove-silver-intro", text("SilverChallenge", ALPHA), key=RIGHT)
        silver = game.dialogue_actor(cherry_silver, (61, 9), "HORIZON_SILVER")
        require(game.tile() == (64, 9) and silver[0x18] & 15 == 4,
                "Silver did not approach and face the eastbound player")
        game.start_trainer(shot, out, slug + "-cherrygrove-silver", 855, portrait=True)
        add(checks, "Eastbound Cherrygrove movement triggers Silver's fully visible approach before the duel")
    battle_score(game, checks, "Cherrygrove Silver", "JOHTO_RIVAL")
    require(unpack_mon(game.party(0, enemy=True))[5] == (7 if guest else 158)
            and game.party(0, enemy=True)[84] == 7, "Cherrygrove used the wrong stolen ace or level")
    game.after(shot, out, slug + "-cherrygrove-silver-after", text("SilverAfter", ALPHA))
    game.battle_win("Cherrygrove Silver")
    require(game.is_defeated(855) and bool(game.flag(JOHTO, ELM_THEFT)) == (not guest)
            and bool(game.flag(KANTO, OAK_THEFT)) == guest, "Opening recorded the wrong theft")
    returned = text("ElmGuestEgg") if guest else text("ReturnedEgg", ALPHA)
    game.visit(shot, out, actors["Elm"], slug + "-elm-egg-return", returned)
    require(game.flag(JOHTO, 228), "Elm did not finish the local prologue")
    tower = text("TowerSilverGuest") if guest else text("TowerSilver", ALPHA)
    game.visit(shot, out, actors["TowerSilver"], slug + "-sprout-tower-silver", tower)
    add(checks, f"{slug} Mystery Egg, Oak, Silver and Elm retain a single home theft")


def battle_score(game, checks, scene, theme):
    """Check the BGM reached by the real story script, including guest careers."""
    from gba_m162_verify import playing
    if "MUS_HORIZON_VS_SINNOH_GYM" not in game.symbols:
        return  # Historical bundles predate the full regional score.
    number = game.symbols["MUS_HORIZON_VS_" + theme]
    require(playing(game, number), f"{scene}: expected {theme} during the action menu")
    add(checks, f"{scene} battle music {theme}", song=number)


def gym(game, shot, out, story, checks, index):
    name, _, tm, _, _ = GYMS[index]
    slug = name.lower()
    entry = story["actors"][name]
    intro = text("FalknerChallenge", ALPHA) if index == 0 else text(name, STORY)
    before = game.badges()[JOHTO]
    game.start_fight(shot, out, slug, entry, intro, GYM_IDS[index])
    battle_score(game, checks, name, "JOHTO_GYM")
    if name == "Whitney":
        game.after(shot, out, "whitney-holds-back-tears", text("WhitneyTears"))
        game.page(shot, out, "whitney-composes-herself", text("WhitneyReady"), key=A)
    if name == "Clair":
        game.after(shot, out, "clair-refuses-rising-badge", text("ClairRefuses"))
        game.battle_win("Clair")
        require(game.badges()[JOHTO] == before and game.flag(JOHTO, 211), "Clair bypassed the Den trial")
        game.position(story["actors"]["Elder"])
        clair = story["actors"]["DenClair"]
        require(not live_object(game, clair["local_id"]) and native_flag(game, 1),
                "Clair appeared in the shrine before the trial")
        question = text("ElderQuestion", STORY)
        game.page(shot, out, "dragons-den-first-question", question, key=A)
        game.yes("Decline the first Dragon's Den question", accept=False)
        game.page(shot, out, "dragons-den-reflection", text("DenTryAgain"))
        game.settle("Dragon's Den declined trial")
        require(game.badges()[JOHTO] == before and not live_object(game, clair["local_id"]),
                "A rejected Den answer showed Clair or awarded the Rising Badge")
        game.gba.press(A)
        for label in (question, text("DenRespect"), text("DenTrust")):
            game.page(shot, out, "dragons-den-" + label.split("_")[-1].lower(), label)
            game.yes("Answer the Dragon's Den Elder")
        game.page(shot, out, "dragons-den-clair-recognition", text("DenRecognition"))
        game.dialogue_actor(clair, (clair["x"] - 1, clair["y"]), "HORIZON_CLAIR")
        badge = text("ElderBadge", STORY)
        tm_line = text("ClairTM")
    else:
        badge = text("ZephyrBadge", ALPHA) if index == 0 else text(name + "Badge", STORY)
        tm_line = text("FalknerRoost", ALPHA) if index == 0 else text(name + "TM")
    game.require_badge_fanfare(badge)
    game.page(shot, out, slug + "-badge", badge)
    game.page(shot, out, slug + "-tm", tm_line, key=A)
    if name == "Clair":
        game.dialogue_actor(clair, (clair["x"] - 1, clair["y"]), "HORIZON_CLAIR")
    game.settle(slug + " reward", 4800)
    if name == "Clair":
        require(not live_object(game, clair["local_id"]) and native_flag(game, 1),
                "Clair stayed in the shrine after giving Dragon Claw")
        game.warp(clair["map"], *game.tile())
        require(not live_object(game, clair["local_id"]), "Clair reappeared on a shrine revisitation")
        add(checks, "Clair enters the shrine for recognition and Dragon Claw, then leaves and stays hidden")
    require(game.badges()[JOHTO] == before | (1 << index)
            and game.flag(JOHTO, 189 if index == 0 else 176 + index)
            and game.item_count(2, game.symbols["ITEM_TM_" + tm]) == 1, f"{name}: wrong badge or TM")
    add(checks, f"{name}: native Gym battle, badge fanfare and TM", trainer=GYM_IDS[index])


def rematch(game, shot, out, story, checks):
    name = "Whitney"
    actor = story["actors"][name]
    rematch_entry = story["trainers"][name + "Rematch"]
    before = game.badges()
    game.set_qualifications(1)
    game.prepare()
    game.position(actor)
    game.page(shot, out, "whitney-regional-champion-rematch", text("RegionalGreeting"), key=A)
    game.page(shot, out, "whitney-rematch-offer", text("WhitneyRematch"), key=A)
    game.yes("Whitney rematch")
    game.start_trainer(shot, out, "whitney-rematch", rematch_entry["id"])
    game.after(shot, out, "whitney-rematch-after", text("WhitneyAfterRematch"))
    game.battle_win("Whitney rematch")
    require(game.is_defeated(rematch_entry["slot"]) and game.badges() == before
            and game.item_count(2, game.symbols["ITEM_TM_ATTRACT"]) == 1, "Rematch repeated a badge or TM")
    career_tier(game, 2)
    game.position(actor)
    game.page(shot, out, "whitney-world-champion-rematch", text("WorldGreeting"), key=A)
    game.page(shot, out, "whitney-world-rematch-offer", text("WhitneyRematch"), key=A)
    game.yes("Decline the World Champion rematch", accept=False)
    game.settle("Whitney World Champion recognition")

    game.prepare()
    game.set_fixture_moves((153, 0, 0, 0))  # Explosion makes the second battle a native loss.
    party = game.symbols["gParties"]
    game.write(party + 86, struct.pack("<7H", *([1] * 7)))
    for slot in range(1, 6):
        game.write(party + 100 * slot + 86, b"\0\0")
    game.position(actor)
    game.page(shot, out, "whitney-second-rematch-offer", text("WhitneyRematch"), key=A)
    slot = rematch_entry["slot"]
    require(slot == 942 and game.is_defeated(slot), "Whitney's recorded rematch victory disappeared before accepting")
    game.yes("Accept the second Whitney rematch")

    def battle_started():
        require(game.is_defeated(slot), "Whitney's prior victory bit cleared during the second rematch's launch")
        return game.callback("CB2_InitBattle")

    game.wait(battle_started, "Whitney's second rematch", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == rematch_entry["id"], "Wrong second rematch opponent")
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "Whitney second rematch action menu", 4800, A)
    picture(shot, out, "whitney-second-rematch-battle")
    game.settle("Whitney second rematch blackout", 18000)
    require(game.read("gBattleOutcome", 8) == 2 and game.is_defeated(slot),
            "Losing Whitney's second rematch did not preserve the first victory")
    add(checks, "Whitney's HZSV defeat bit survives the second rematch launch and subsequent loss", slot=slot)
    career_tier(game, 0)
    add(checks, "Gym rematch uses a distinct trainer slot and recognizes both Champion titles")


def rival(game, shot, out, story, name, checks):
    entry = story["actors"][name]
    trainer = story["trainers"][name]
    label = text(name, STORY if name == "BurnedSilver" else PREFIX)
    file = {"AzaleaSilver": "azalea-silver", "BurnedSilver": "burned-tower-silver", "RoadSilver": "victory-road-silver"}[name]
    game.start_fight(shot, out, file, entry, label, trainer["id"], portrait=True)
    battle_score(game, checks, name, "JOHTO_RIVAL")
    require(object_gfx(live_object(game, entry["local_id"])) == game.symbols["OBJ_EVENT_GFX_HORIZON_SILVER"],
            f"{name}: wrong overworld sprite")
    party = [mon for slot in range(6) if (mon := game.party(slot, enemy=True))[19] & 2]
    badges = sum(mask.bit_count() for mask in game.badges())
    ace = TARGETS[badges] + 2
    expected = 160 if ace >= 30 else 159 if ace >= 18 else 158
    require([mon[84] for mon in party] == [ace - min(3, offset) for offset in range(len(party) - 1, -1, -1)]
            and unpack_mon(party[-1])[5] == expected, f"{name}: wrong rival scaling or counter-starter")
    game.after(shot, out, file + "-reflection", text(name + "After"))
    game.battle_win(name)
    require(game.is_defeated(trainer["slot"]), f"{name}: missing individual HZSV slot")
    add(checks, f"{name}: T+2 stolen counter-starter and distinct defeat slot", ace=ace, species=expected)


def hidden(game, entry, rocket):
    require(game.map_is(entry["map"]) and not live_object(game, entry["local_id"])
            and native_flag(game, rocket["flag_id"]), f"{entry['script']}: executive was restored")


def executive(game, shot, out, story, name, checks, *, silph_first=False):
    entry = story["actors"][name]
    rocket = story["executives"][name]
    label = text(name, STORY) if not silph_first else text("ArcherSilphFirst")
    slug = "archer-post-silph" if silph_first else "archer-radio-first" if name == "Archer" else name.lower()
    game.start_fight(shot, out, slug, entry, label, EXECUTIVE_IDS[name])
    battle_score(game, checks, name, "ROCKET")
    game.after(shot, out, slug + "-retreat", text(name + "After", STORY))
    game.battle_win(slug)
    require(game.flag(JOHTO, EXECUTIVE_BITS[name]),
            f"{name}: missing HZSV campaign receipt")
    hidden(game, entry, rocket)
    pos = game.tile()
    game.warp(entry["map"], *pos)
    hidden(game, entry, rocket)
    picture(shot, out, slug + "-permanently-removed")
    if name == "Archer":
        require(bool(game.flag(KANTO, RADIO_FIRST)) != silph_first
                and bool(game.flag(KANTO, SILPH_FIRST)) == silph_first, "Archer revised the first climax")
        game.visit(shot, out, story["actors"]["RadioDirector"], slug + "-director", text("RadioDirectorFree"))
    add(checks, f"{slug}: executive battle, retreat and permanent removal on re-entry")


def gift(game, shot, out, story, name, checks):
    entry = story["actors"][name]
    game.visit(shot, out, entry, "field-action-" + name.lower(), text(name + "Gift", STORY))
    receipt = next(row[3] for row in PICKUPS if row[0] == name)
    flag = {"CUT": 197, "SURF": 202, "FLY": 213, "STRENGTH": 214, "SMASH": 215, "WHIRLPOOL": 216, "WATERFALL": 217}[receipt]
    actions, = struct.unpack_from("<H", game.record(), 404)
    require(game.flag(JOHTO, flag) and actions & (1 << ACTIONS[name]), f"{name}: missing field action or receipt")
    add(checks, f"{name} has a distinct native team-slot-free gift")


def repeat_cut_gift(game, shot, out, entry, checks):
    rare_candy = game.symbols["ITEM_RARE_CANDY"]
    before = game.item_count(0, rare_candy)
    require(game.flag(KANTO, 184) and game.record()[404] & 1 and not game.flag(JOHTO, 197),
            "The Kanto captain must have taught Cut before the Ilex Forest gift")
    game.visit(shot, out, entry, "ilex-forest-cut-repeat-rare-candy", text("CutCandy"))
    require(game.item_count(0, rare_candy) == before + 1 and game.flag(JOHTO, 197) and game.record()[404] & 1,
            "The Ilex gift did not give one Rare Candy and preserve Cut")
    game.visit(shot, out, entry, "ilex-forest-cut-after-rare-candy", text("CutDone", STORY))
    require(game.item_count(0, rare_candy) == before + 1, "The Ilex giver repeated its Rare Candy reward")
    add(checks, "Ilex Forest acknowledges Kanto Cut and awards exactly one Rare Candy")


def goldenrod_silver(game, shot, out, entry, branch, checks):
    file = "goldenrod-radio-tower-silver-" + branch.lower()
    game.position(entry)
    game.page(shot, out, file, text("GoldenrodSilver" + branch), key=A)
    game.dialogue_actor(entry, (entry["x"], entry["y"]), "HORIZON_SILVER")
    game.settle(file)
    add(checks, f"Goldenrod's Silver appears in the Radio Tower for the {branch.lower()} dialogue")


def career_tier(game, tier):
    game.set_qualifications((0, 1, 7)[tier])
    game.campaign_flag(HOENN, 200, tier == 2)
    game.campaign_flag(HOENN, 208, tier == 2)


def indigo(game, shot, out, story, checks):
    for trainer, name in enumerate(ELITE, 876):
        entry = story["actors"][name]
        game.start_fight(shot, out, "indigo-" + name.lower(), entry, text(name, STORY), trainer)
        battle_score(game, checks, name, "LANCE_RED" if name == "Lance" else "JOHTO_GYM")
        game.after(shot, out, "indigo-" + name.lower() + "-after", text(name + "Done", STORY))
        game.battle_win(name)
        require(game.is_defeated(trainer), f"{name} did not record the Indigo win")
        add(checks, f"Indigo {name}: native battle and individual dialogue")
    # Call the native map arrival with the real warp command, leaving the
    # script active so we can inspect it before the reception Save prompt.
    hall = game.symbols["MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME"]
    before = game.read("gSaveCounter")
    qualifications = game.record()[13]
    game.start_fixture(struct.pack("<BBBBhhB", WARP, hall >> 8, hall & 255, 255, 6, 8, WAITSTATE))
    game.page(shot, out, "indigo-hall-of-fame", text("IndigoHall", STORY), key=A)
    game.wait_indigo_save_prompt()
    game.gba.step(2)
    game.gba.press(A)
    game.settle("Indigo reception confirmed save", 4800)
    game.check_indigo_center_idle(before + 1)
    require(game.flag(JOHTO, 212) and game.record()[13] == qualifications,
            "The Hall of Fame did not preserve the Indigo victory and existing career qualifications")
    add(checks, "Indigo Hall of Fame recognizes the team and saves at League reception")

    for tier, suffix in ((1, "RegionalChampion"), (2, "WorldChampion")):
        career_tier(game, tier)
        game.prepare()
        game.position(story["actors"]["Lance"])
        game.page(shot, out, f"lance-{suffix.lower()}", text("Lance" + suffix, STORY), key=A)
        game.start_trainer(shot, out, "lance-" + suffix.lower(), 880)
        game.battle_win("Lance " + suffix)
        # Re-enter the actual reception to reset the Indigo gauntlet.
        game.warp("MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F", 8, 13)
        add(checks, f"Lance recognizes the {suffix.removesuffix('Champion')} Champion before battle")


def travel_hubs(game, rom, shot, out, actors, checks):
    game.visit(shot, out, actors["Bill"], "goldenrod-bill", text("Bill"))
    game.visit(shot, out, actors["AquaHarbor"], "olivine-s-s-aqua", actors["AquaHarbor"]["script"] + "_Text")
    station = "MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION"
    script = "HorizonKanto_TrainFromGoldenrod"
    objects = map_events(rom, game.symbols, station)[0]
    (actor,) = (obj for obj in objects if obj[-2] == game.symbols[script])
    # Post-Power Plant, after Copycat gave the train pass and the player visited Kanto.
    game.campaign_flag(KANTO, 204, True)
    game.campaign_flag(KANTO, 207, True)
    game.arrived(KANTO)
    game.position(dict(map=station, local_id=actor[0], x=actor[2], y=actor[3], script=script))
    game.page(shot, out, "goldenrod-magnet-train", "HorizonKanto_Text_TrainGoldenrod", key=A)
    game.yes("Board the Goldenrod Magnet Train")
    game.settle("Magnet Train to Saffron", 2400)
    require(game.map_is("MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F"), "Magnet Train failed to arrive")
    add(checks, "Bill, the Olivine Harbor attendant and a native Magnet Train crossing connect the two regions")


def play_campaign(private, ids, out, story, *, home):
    game, shot = open_game(private, ids, JohtoStoryGame)
    checks = []
    actors = story["actors"]
    try:
        rom = private.read_bytes()
        play_opening(game, rom, shot, out, home, actors, checks)
        if home == KANTO:
            repeat_cut_gift(game, shot, out, actors["Cut"], checks)
            # Exercise the radio branch after the Silph ordering receipt.
            game.campaign_flag(KANTO, SILPH_FIRST, True)
            game.campaign_flag(JOHTO, 209, True)
            game.grant_campaign_badges(JOHTO, 7)
            goldenrod_silver(game, shot, out, actors["GoldenrodSilver"], "Guest", checks)
            executive(game, shot, out, story, "Archer", checks, silph_first=True)
            return checks

        game.visit(shot, out, actors["Falkner"], "falkner-sprout-tower-gate", text("FalknerLocked"))
        game.start_fight(shot, out, "elder-li", actors["ElderLi"], text("ElderLiIntro"), 857)
        game.after(shot, out, "elder-li-flash", text("ElderAdvice", ALPHA))
        game.battle_win("Elder Li")
        require(game.flag(JOHTO, FLASH), "Elder Li did not grant Flash")
        add(checks, "Sprout Tower Elder Li teaches Flash as a field action and recommends Falkner")
        gym(game, shot, out, story, checks, 0)

        violet = ids["MAP_JOHTO_VIOLET_CITY"]
        game.start_fixture(struct.pack("<BBBBhhB", WARP, violet >> 8, violet & 255, 255, 30, 25, WAITSTATE))
        game.page(shot, out, "elm-pokegear-egg-call", text("PickupCall", ALPHA), key=A)
        game.settle("Elm called on the Pokégear")
        game.visit(shot, out, actors["Assistant"], "violet-aide-togepi-egg", text("AssistantEgg", ALPHA))
        require(game.flag(JOHTO, TOGEPI_EGG), "Violet Aide did not deliver the Togepi Egg")
        game.start_fixture(struct.pack("<BBBBhhB", WARP, violet >> 8, violet & 255, 255, 30, 25, WAITSTATE))
        game.page(shot, out, "violet-onward-to-azalea", text("Complete", ALPHA), key=A)
        game.settle("Violet story onward direction")
        add(checks, "Elm's Pokégear call and the Aide's Togepi handoff point to Azalea")

        game.visit(shot, out, actors["Kurt"], "kurt-slowpoke-well", actors["Kurt"]["script"] + "_Text")
        executive(game, shot, out, story, "Proton", checks)
        gym(game, shot, out, story, checks, 1)
        rival(game, shot, out, story, "AzaleaSilver", checks)
        gift(game, shot, out, story, "Cut", checks)
        gym(game, shot, out, story, checks, 2)
        game.visit(shot, out, actors["Florist"], "goldenrod-florist-squirtbottle", text("FloristGift", STORY))
        game.start_fight(shot, out, "route36-sudowoodo", actors["Sudowoodo"], text("Sudowoodo", STORY))
        game.battle_win("Route 36 Sudowoodo")
        require(game.flag(JOHTO, 199), "Sudowoodo did not clear the road")
        gift(game, shot, out, story, "RockSmash", checks)
        add(checks, "Goldenrod Florist and Sudowoodo clear the road with the SquirtBottle")

        rival(game, shot, out, story, "BurnedSilver", checks)
        game.position(actors["Suicune"])
        for i, label in enumerate((text("Beasts", STORY), text("EnteiLeaps"),
                                   text("SuicuneLeaps"), text("EusineAwakening"))):
            game.page(shot, out, "burned-tower-" + label.split("_")[-1].lower(), label, key=A)
            if i == 0:
                require(all(live_object(game, actors[name]["local_id"]) for name in ("Raikou", "Entei", "Suicune")),
                        "The three beasts did not appear before awakening")
        game.settle("Burned Tower awakening")
        require(game.flag(JOHTO, 201) and all(not live_object(game, actors[name]["local_id"])
                for name in ("Raikou", "Entei", "Suicune")), "The beasts did not leave Burned Tower")
        eusine = actors["Eusine"]
        game.position(eusine)
        game.page(shot, out, "burned-tower-eusine-cameo", text("BeastsDone", STORY), key=A)
        game.dialogue_actor(eusine, (eusine["x"], eusine["y"]), eusine["graphics_id"].removeprefix("OBJ_EVENT_GFX_"))
        game.settle("Eusine cameo")
        add(checks, "Eusine is fully visible during his Burned Tower cameo", graphics=eusine["graphics_id"])
        goldenrod_silver(game, shot, out, actors["GoldenrodSilver"], "Before", checks)
        add(checks, "Three beasts awaken and depart in sequence with Eusine witnessing Suicune")
        gym(game, shot, out, story, checks, 3)
        game.visit(shot, out, actors["KimonoLore"], "dance-theater-kimono-lore", actors["KimonoLore"]["script"] + "_Text")
        gift(game, shot, out, story, "Surf", checks)
        gift(game, shot, out, story, "Strength", checks)
        game.visit(shot, out, actors["Amphy"], "jasmine-watches-amphy", text("Amphy", STORY))
        game.visit(shot, out, actors["Pharmacy"], "cianwood-secretpotion", text("SecretPotion"))
        game.visit(shot, out, actors["Amphy"], "lighthouse-amphy-cure", text("AmphyCure", STORY))
        require(game.flag(JOHTO, 205), "Amphy did not recover")
        add(checks, "Amphy's illness, pharmacy handoff and lighthouse cure unlock Jasmine")
        require(game.flag(JOHTO, 204), "Post-cure branch needs the existing SecretPotion receipt")
        game.visit(shot, out, actors["Pharmacy"], "cianwood-pharmacist-after-amphy", text("PharmacyRecovered"))
        add(checks, "Cianwood's pharmacist recognizes Amphy's recovery and Jasmine's return to the Gym")
        game.at(("MAP_JOHTO_CIANWOOD_CITY_GYM", 9, 4, UP))
        game.page(shot, out, "cianwood-waterfall-switch", text("CianwoodSwitchStopped", STORY), key=A)
        game.settle("Chuck's waterfall switch")
        gym(game, shot, out, story, checks, 4)
        gift(game, shot, out, story, "Fly", checks)
        gym(game, shot, out, story, checks, 5)

        game.visit(shot, out, actors["RageLance"], "lake-of-rage-lance-briefing", text("RageLance", STORY))
        game.prepare()
        game.repel_warp("MAP_JOHTO_LAKE_OF_RAGE", 32, 35)
        game.face_for_step(UP)
        game.gba.press(A)
        game.yes("Surf on the Lake of Rage", advance=True)
        game.settle("Surf to the Lake of Rage")
        game.walk_opening("U" * 5)
        game.page(shot, out, "red-gyarados-signal", text("Rage", STORY), key=A)
        game.wait(lambda: game.callback("CB2_InitBattle"), "shiny Gyarados battle", 3600, A)
        game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "shiny Gyarados action menu", 4800, A)
        gyarados = game.party(0, enemy=True)
        pid, ot, _, _, _, species, _ = unpack_mon(gyarados)
        shiny_value = (pid >> 16) ^ (pid & 65535) ^ (ot >> 16) ^ (ot & 65535)
        # Expansion stores the scripted shiny override beside hpLost.
        shiny_modifier = bool(gyarados[31] & 0x40)
        require(species == 130 and ((shiny_value < 8) ^ shiny_modifier),
                "The Lake of Rage encounter was not a shiny Gyarados")
        picture(shot, out, "lake-of-rage-red-gyarados")
        game.battle_win("Red Gyarados")
        game.visit(shot, out, actors["RageLance"], "lake-of-rage-mahogany-stair", text("RageDone", STORY))
        add(checks, "Lance connects the native shiny Gyarados battle to Mahogany's hidden HQ")

        for name in ("Petrel", "Ariana"):
            executive(game, shot, out, story, name, checks)
        for index in range(1, 7):
            game.prepare()
            game.position(actors[f"Electrode{index}"])
            game.gba.press(A)
            game.wait(lambda: game.callback("CB2_InitBattle"), f"Electrode {index} battle", 3200, A)
            if index < 6:
                game.battle_win(f"Electrode {index}")
        game.after(shot, out, "mahogany-signal-shutdown", text("Signal", STORY))
        game.battle_win("Last Electrode")
        require(game.flag(JOHTO, 209), "Six Electrodes did not shut down the transmitter")
        gift(game, shot, out, story, "Whirlpool", checks)
        add(checks, "All six Electrodes clear the signal and Lance awards Whirlpool")

        gym(game, shot, out, story, checks, 6)
        goldenrod_silver(game, shot, out, actors["GoldenrodSilver"], "Home", checks)
        executive(game, shot, out, story, "Archer", checks)
        goldenrod_silver(game, shot, out, actors["GoldenrodSilver"], "After", checks)
        gym(game, shot, out, story, checks, 7)
        gift(game, shot, out, story, "Waterfall", checks)
        rival(game, shot, out, story, "RoadSilver", checks)
        rematch(game, shot, out, story, checks)
        indigo(game, shot, out, story, checks)
        travel_hubs(game, rom, shot, out, actors, checks)
        return checks
    except ValueError as error:
        picture(shot, out, ("johto" if home == JOHTO else "kanto") + "-last-frame")
        raise ValueError(f"{error} (map {game.map_id:#06x}, player {game.tile()})") from error
    finally:
        game.gba.close()


def old_executive_save(private, ids, entry, name, legacy_lid):
    game, _ = open_game(private, ids, JohtoStoryGame)
    try:
        game.new_game(JOHTO)
        game.at(PROFESSORS[JOHTO])
        game.starter_menu(JOHTO, 1)
        game.campaign_flag(JOHTO, EXECUTIVE_BITS[name], True)
        game.campaign_actor(entry)
        require(live_object(game, legacy_lid), f"Legacy {name} has no active object to remove on Continue")
        return game.save_snapshot(), os.getpid(), game.tile()
    finally:
        game.gba.close()


def continue_executive(private, ids, story, name, snapshot, previous_pid, pos, out):
    require(os.getpid() != previous_pid, "Legacy Continue must run in a cold process")
    game, shot = open_game(private, ids, JohtoStoryGame)
    entry, rocket = story["actors"][name], story["executives"][name]
    try:
        state = Game.continue_game(game)
        require(game.map_is(entry["map"]) and game.tile() == pos and state["hzsv"] == snapshot["hzsv"]
                and state["save_counter"] == snapshot["save_counter"], f"{name}: Continue changed the native save")
        hidden(game, entry, rocket)
        picture(shot, out, name.lower() + "-hidden-on-v1.0.0-continue")
        grid = grid_for(game, private.read_bytes(), entry["map"])
        x, y = pos
        outward, back, step = next((outward, back, (x + dx, y + dy))
                                  for dx, dy, outward, back in ((0, 1, "D", "U"), (0, -1, "U", "D"),
                                                                (1, 0, "R", "L"), (-1, 0, "L", "R"))
                                  if grid_step_ok(grid, x, y, x + dx, y + dy))
        game.field_step(outward, None)
        require(game.tile() == step, f"{name}: camera update did not move")
        hidden(game, entry, rocket)
        game.field_step(back, None)
        require(game.tile() == pos, f"{name}: return step failed")
        hidden(game, entry, rocket)
    finally:
        game.gba.close()


def legacy_executives(rom, ids, legacy, out, story, checks, work):
    legacy_ids = symbols(legacy)
    legacy_rom = legacy.read_bytes()
    for name in EXECUTIVE_IDS:
        entry = story["actors"][name]
        events = map_events(legacy_rom, legacy_ids, entry["map"])[0]
        (old,) = (obj for obj in events if obj[2:4] == (entry["x"], entry["y"]) and obj[-1] == 0)
        private = work / (name.lower() + ".gba")
        shutil.copyfile(legacy, private)
        snapshot = fresh_process(old_executive_save, private, legacy_ids, entry, name, old[0])
        shutil.copyfile(rom, private)
        fresh_process(continue_executive, private, ids, story, name, *snapshot, out)
        add(checks, f"{name} stays hidden through a v1.0.0 cold Continue and camera movement")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--legacy-bundle", type=Path)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if not args.audit_only and args.legacy_bundle is None:
        parser.error("--legacy-bundle is required for live cold Continue checks")

    rom, receipt = release(args.bundle, "m5")
    world = receipt["conversion"]["m5_world"]
    story = world["johto_story"]
    elf = rom.with_suffix(".elf").read_bytes()
    needed = EXTRA | SYMBOLS | set(story["text_labels"]) | set(world["johto_living"]["text_labels"])
    needed |= set(story["obj_palettes"]) | {
        value for row in story["actors"].values() for key, value in row.items()
        if key in ("map", "script")
    } | {"gSongTable", "gMPlayTable", "gTrainers", "OBJ_EVENT_GFX_HORIZON_SILVER",
         "TRAINER_PIC_HORIZON_SILVER", "MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME",
         "HorizonKanto_TrainFromGoldenrod", "gObjectEventGraphicsInfoPointers", "OBJ_EVENT_GFX_HORIZON_CYNTHIA",
         "Task_Fanfare", "SCR_OP_CHECKFLAG", "SCR_OP_GOTO_IF", "SCR_OP_SETVAR", "SCR_OP_SETTRAINERFLAG", "SCR_OP_END",
         "gSpecialVar_Result", "ITEM_RARE_CANDY", "gSpriteCoordOffsetX", "gSpriteCoordOffsetY",
         story["actors"]["Eusine"]["graphics_id"], "OBJ_EVENT_GFX_HORIZON_CLAIR",
         KANTO_CUT_ROOM, text("Cut", "HorizonKanto_")} | {
        "ITEM_TM_" + row[2] for row in GYMS
    }
    ids = symbols(rom) | elf_symbols(elf, needed) | world["maps"]
    ids.update({cue.upper(): row["id"] for cue, row in world.get("regional_music", {}).items()})
    checks = []
    audit(rom.read_bytes(), elf, ids, receipt, checks)
    if not args.audit_only:
        legacy, release_info = release(args.legacy_bundle, "m5")
        require(release_info["sha256"][ROM_NAME] == LEGACY_SHA, "Expected the published v1.0.0 linked ROM")
        args.out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="horizon-m84b-") as directory:
            work = Path(directory)
            for home, label in ((JOHTO, "johto"), (KANTO, "kanto")):
                private = work / (label + ".gba")
                shutil.copyfile(rom, private)
                checks.extend(fresh_process(play_campaign, private, ids, args.out, story, home=home))
            legacy_executives(rom, ids, legacy, args.out, story, checks, work)
        for label in ("johto", "kanto"):
            (args.out / f"{label}-last-frame.png").unlink(missing_ok=True)
        (args.out / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
        (args.out / "screenshots.txt").write_text("".join(path.name + "\n" for path in sorted(args.out.glob("*.png"))))
    print(f"M8.4b: {len(checks)} passed, 0 failed", flush=True)


if __name__ == "__main__":
    main()
