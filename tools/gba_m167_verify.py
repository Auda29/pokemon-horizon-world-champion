#!/usr/bin/env python3
"""Verify the M5 Stadium finale. Pass --previous M16.6 and --alpha alpha-1.5.0 for compatibility checks."""
import argparse
import json
from pathlib import Path
import re
import struct

from ds_to_gba import world_championship_m5 as stadium, interiors_m166 as interiors
from ds_to_gba.donor_placement_m5 import viewport
from ds_to_gba.pokedex_m164 import FLAGS, LABS
from ds_to_gba.regional_music_m189 import SONGS
from ds_to_gba.sinnoh_reach_m5 import grid_tile
from gba_m3_verify import A, B, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import (CANONICAL, CHALLENGER, CONTENDERS, FOLLOWER, GRAND, HALL, HOENN,
                           LOBBY, PLAZA, QUARTER, SEED, STATE, dialogue_bytes, encoded, linked_trainer_count)
from gba_m8_verify import capture_pages, picture
from gba_m9_verify import event_flag, linked_header_names, load_bundle, read, require
from gba_m15_verify import count, fill, linked_objects, pocket
from gba_m56_playtest import _elf_symbols, parse_all_elf_map_symbols
from gba_m84_verify import set_flags
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge, script_text, text_width
from gba_m95_verify import GAME_CLEAR
from gba_m121_verify import Game
from gba_m132_verify import passed, playing as effect
from gba_m161_verify import released_prefixes, save
from gba_m162_verify import checkpoint, playing
from gba_m163_verify import talk
from gba_m164_verify import message
from gba_m165_verify import abi
from gba_m166_verify import audit as world_audit, room_id
from gba_save_restart_test import Game as Restart, HZSV_OFFSET

# Pinned Emerald constants (songs.h macros do not appear in the ELF).
ARENAS = ((429, "GLACIA"), (507, "DRAKE"), (450, "PHOEBE"), (454, "FRONTIER"))
HALL_THEME, CHAMPION, VICTORY, PIN, DOOR = 436, 478, 355, 21, 8
JOHTO_FINAL = (SONGS["MUS_HORIZON_VS_LANCE_RED"], SONGS["MUS_HORIZON_JOHTO_VICTORY_GYM_LEADER"])
SINNOH_FINAL = (SONGS["MUS_HORIZON_VS_CYNTHIA"], SONGS["MUS_HORIZON_VICTORY_CHAMPION"])


def compare_world(maps, old):
    headers = linked_header_names(maps)
    require(headers == linked_header_names(old) and len(headers) == 1354, "M16.6 map IDs")
    names = {p: n for n, p in parse_all_elf_map_symbols(old.elf).items() if p in headers}
    warps = objects = 0
    for packed, room in names.items():
        current, exits, *_ = maps.rows(room)
        prior, old_exits, *_ = old.rows(room)
        require(maps.ids[room] == packed and exits == old_exits, room+" warps")
        require(len(current) == len(prior) + (4 if room == HALL else 0), room+" append count")
        for a, b in zip(prior, current):
            require(a[:-2] == b[:-2] and a[-1] == b[-1], room+" object prefix")
        require(read(maps.rom, "<HH", maps.header(room)+18) == read(old.rom, "<HH", old.header(room)+18),
                room+" layout and section")
        warps += len(exits)
        objects += len(prior)
    require(len(names) == 1354 and warps == 3876, "M16.6 totals")
    passed("M16.6", len(names), "maps,", warps, "warps,", objects, "object slots preserved")


def check_final_door(maps):
    """Red opens the door with setmetatile, so the closed layout alone cannot prove the bank is safe."""
    assets = {name: (address, size) for name, address, size, _ in _elf_symbols(maps.elf)
              if name.startswith(("gMetatiles_", "gMetatileAttributes_"))}
    for array, stride in (("gMetatiles_", 16), ("gMetatileAttributes_", 2)):
        native, _ = assets[array+"EliteFour"]
        local, size = assets[array+"HorizonWorldFinal"]
        offset = (0x346 - 0x200) * stride
        require(size >= offset + 2*stride, array.rstrip("_")+" too short for Red's exit")
        fmt = f"<{2*stride}s"
        require(read(maps.rom, fmt, native+offset) == read(maps.rom, fmt, local+offset),
                "Grand Final lost the Champion door frame or opening")
    passed("Grand Final retains both scripted door metatiles and their attributes")


def audit(rom, receipt, ids, maps, alpha=None):
    world_audit(rom, receipt, ids, maps)
    if alpha:
        manifest = Path(__file__).resolve().parents[1] / "config/release-alpha-1.5.0.json"
        released_prefixes(maps, load_bundle(alpha, json.loads(manifest.read_text())["rom"]["sha256"])[3], ids)
    world = receipt["conversion"]["m5_world"]
    if "scene_details" in world:
        check_final_door(maps)
    fonts = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    source = stadium.stadium_common_scripts() + stadium.tutor_scripts() + "".join(
        stadium.arena_scripts(i, row[1:]) for i, row in enumerate(stadium.ARENAS, 1))
    labels = set(re.findall(r"^(\w+)::?\n[ \t]+\.string ", source, re.M))
    require(labels == set(world["stadium_widths"]), "Missing dialogue width")
    widths = {}
    for label in labels:
        require(label in ids and script_text(maps.rom, ids[label]), "Missing "+label)
        widths[label] = text_width(maps.rom, fonts, ids, label)
        require(0 < widths[label] <= 208 and 0 < world["stadium_widths"][label] <= 208, label)
    require(len({script_text(maps.rom, ids[f"HorizonWorld_{s}ChampionText"])
                 for _, _, _, s in stadium.PLAZA_ACTORS[1:]}) == 4, "Shared spectator lines")
    require(struct.pack("<I", ids["HorizonWorld_GiftsText"]) in
            maps.rom[ids["HorizonWorld_Gifts"]-0x8000000:ids["HorizonWorld_Record"]-0x8000000],
            "Gifts must be announced before delivery")
    require(ids["HorizonWorld_Record"] < ids["HorizonWorld_FirstReward"], "Premature reward cue")
    passed(len(labels), "linked dialogue labels, peak", max(world["stadium_widths"].values()), "px, gifts announced")
    for room, (music, scene) in zip(stadium.MAP_IDS[1:5], ARENAS, strict=True):
        require(read(maps.rom, "<H10xB", maps.header(room)+16) ==
                (music, ids["MAP_BATTLE_SCENE_"+scene]), room+" scene/audio")
    require(read(maps.rom, "<H", maps.header(HALL)+16) == (HALL_THEME,), "Hall music")
    for trainer, *_ in CONTENDERS.values():
        for bank in range(3):
            entry = ids["gTrainers"] + (bank*linked_trainer_count(ids)+trainer)*52
            # Unspecified alternate difficulties use the normal party.
            if bank != 1 and read(maps.rom, "<I", entry+8) == (0,):
                continue
            require(read(maps.rom, "<B", entry+28) == (ids["TRAINER_CLASS_CHAMPION"],),
                    f"Trainer {trainer}, bank {bank} lacks Champion battle and victory music")
    passed("Four arena headers, six Champion trainers and Hall of Fame theme")
    actors = maps.rows(HALL)[0]
    expected = [(1, "EXPERT_F", 7, 5, "Ceremony"),
                *((i, gfx, x, y, prof) for i, (prof, gfx, x, y, *_) in enumerate(stadium.PROFESSORS, 2))]
    require(len(actors) == len(expected), "Hall actor count")
    for obj, (lid, gfx, x, y, script) in zip(actors, expected):
        require(obj[:4] == (lid, ids["OBJ_EVENT_GFX_"+gfx], x, y) and
                obj[-2:] == (ids["HorizonWorld_"+script], 0), script+" slot")
    grid = maps.grid(ids[HALL])
    floor = {(x, y) for x in range(grid[0]) for y in range(grid[1]) if not grid_tile(grid, (x, y))[0] & 0xC00}
    busy = {row[2:4] for row in actors}
    require(busy <= floor and {(7, y) for y in range(6, 13)} <= floor-busy, "Blocked carpet")
    for _, _, x, y, *_ in stadium.PROFESSORS:
        require({(u, y) for u in range(min(7, x)+1, max(7, x))} <= floor-busy, "Blocked tribute")
    palettes = palette_count(maps.rom, ids, actors)
    live = viewport(list(linked_objects(actors, ids)))
    require(palettes == world["stadium_obj_palettes"][HALL] <= 14 and live <= 16, "Hall budget")
    passed("Hall actor slots, interactions and center aisle,", palettes, "palettes,", live, "viewport actors")


class Finale(Game):
    """Reuse the M5 native trainer driver, observing field and audio transitions."""
    contender = None

    def snap_frame(self, label):
        picture(self.shot, self.out, label)

    def pages(self, label):
        capture_pages(self, self.shot, self.out, label, "HorizonWorld_"+label, key=A)

    def podium(self):
        require(self.map_is(HALL) and self.save_variable(STATE) == 5 and playing(self, HALL_THEME), "Hall entry")
        self.face_actor(7, 5)
        self.visible_actor(1, (7, 5))
        for lid, (prof, gfx, x, y, *_) in enumerate(stadium.PROFESSORS, 2):
            actor = self.visible_actor(lid, (x, y))
            require(struct.unpack_from("<H", actor, 4)[0] == self.symbols["OBJ_EVENT_GFX_"+gfx], prof)
            sprite = self.symbols["gSprites"]+68*actor[35]
            pal = self.gba.read(sprite+5, 1)[0] >> 4
            colors = self.gba.read(0x05000200 + pal*32, 32)
            require(len(set(struct.unpack("<16H", colors))) > 4, prof+" blank palette")
        self.snap_frame("hall-professors")

    def stadium_intro(self, name, shot, out):
        self.gba.press(A)
        self.wait(lambda: effect(self, PIN), name+" recognition cue", 480)
        self.gba.step(16)
        self.snap_frame(name+"-emote")
        label = "HorizonWorld_"+name.upper()+("DefenseIntro" if self.titles() else "Intro")
        self.wait(lambda: self.literal_message_is(label), name+" introduction", 600)
        self.gba.step(120)
        self.snap_frame(label)

    def settle(self, name, frames=1200):
        if self.contender and name == self.contender+" battle result":
            who = self.contender
            song, victory = {"Lance": JOHTO_FINAL, "Red": JOHTO_FINAL, "Cynthia": SINNOH_FINAL}.get(
                who, (CHAMPION, VICTORY))
            self.wait(lambda: playing(self, song), who+" Champion theme", 120)
            self.wait(lambda: self.read("gBattlerControllerFuncs") & ~1 in self.symbols["battle_action_handlers"],
                      who+" command menu", 2400, A)
            label = "sHorizonFinalPalette" if who == "Red" else "gBattleEnvironmentPalette_StadiumWallace"
            palette = self.gba.read(self.symbols[label], 96)
            require(self.gba.read(self.symbols["gPlttBufferUnfaded"]+64, 96) == palette, who+" Champion background")
            self.snap_frame(who+"-battle")
            self.wait(lambda: playing(self, victory), who+" League victory theme", frames, A)
            self.wait(lambda: effect(self, DOOR), who+" gate cue", 3600, A)
            self.pages(who.upper()+("DefenseRespect" if self.titles() else "Respect"))
            if who == "Red":
                require(self.object_tile(1) in ((6, 5), (8, 5)), "Red did not step off the carpet")
                require(tuple(self.map_entry((7, y)) & 0xFFF for y in (1, 2)) == (0x346, 0x347),
                        "Red's exit does not show both open Champion door tiles")
                self.snap_frame("red-aside")
                self.pages("TriumphText")
            require(not self.map_entry((7, 2)) & 0xC00, "Gate did not open")
            passed(who, "recognition, Champion arena, battle and victory themes, reaction and open gate")
        super().settle(name, frames)

    def bracket(self, names):
        for who, room, (music, _) in zip(names, stadium.MAP_IDS[1:5], ARENAS, strict=True):
            require(playing(self, music), who+" arena theme")
            self.contender = who
            self.round(who, room, self.shot, self.out)
            self.contender = None
        self.podium()

    def defer(self):
        for lid, (prof, _, x, y, *_) in enumerate(stadium.PROFESSORS, 2):
            self.face_actor(x, y, (x + (1 if x < 7 else -1), y))
            self.talk("HorizonWorld_"+prof+"Greeting")
        self.face_actor(7, 5)
        # The player can still step out before speaking to the attendant.
        self.walk_to((7, 11))
        self.face_for_step(DOWN)
        self.gba.step(24, DOWN)
        self.wait(lambda: self.map_is(LOBBY) and self.field_control(), "Hall south door", 1800)
        require(self.save_variable(STATE) == 5, "Lost pending title")
        self.face_actor(8, 3)
        self.gba.press(A)
        self.menu(0, "Resume Bracket")
        self.settle("Hall resume")
        self.podium()
        fill(self, "ITEMS", "ITEM_POTION")
        fill(self, "POKE_BALLS", "ITEM_POKE_BALL")
        passed("All four greetings, south exit, resume and fill both pockets")

    def crown(self, title, *, pending=False):
        before, counter = self.rewards(), self.read("gSaveCounter")
        self.gba.press(A)
        self.pages("CeremonyText")
        self.wait(lambda: effect(self, PIN), "Professor salute", 480, A)
        self.gba.step(16)
        self.snap_frame(f"salute-{title}")
        if title == 1:
            for prof, *_ in stadium.PROFESSORS:
                self.pages(prof+"Speech")
            self.pages("ElmCrown")
            self.visible_actor(3, (9, 6))
            self.snap_frame("home-tribute")
            self.pages("GiftsText")
            require(self.rewards() == before and not self.titles(), "Prizes preceded gift announcement")
            self.pages("RewardFullText" if pending else "FirstRewardText")
        else:
            self.pages("DefenseCeremonyText")
        self.pages("CrownText")
        require(self.read("gStringVar1", 8) == encoded(str(title))[0], "Wrong title count")
        self.finish_ceremony(self.shot, self.out, title, before, counter, pending=pending)
        if pending:
            self.free_prize_slot(self.symbols["POCKET_ITEMS"])
            self.face_actor(8, 3)
            self.gba.press(A)
            self.pages("RewardFullText")
            self.menu(3, "defer gifts with full Ball pocket", advance=True)
            self.settle("return after deferral")
            require(self.rewards() == before and not self.flag(HOENN, 201), "Partial delivery")
            self.free_prize_slot(self.symbols["POCKET_POKE_BALLS"])
            self.claim_prizes(before)
            passed("Both gifts held through Hall save, one pocket still full, then exactly one claim")
        abi(self)
        self.walk_to((8, 7))
        self.visible_actor(FOLLOWER, self.object_tile(FOLLOWER))
        passed("World title", title, "recorded team, exact prizes, Lobby and follower")

    def plaza(self):
        self.leave_lobby()
        self.face_actor(*stadium.PLAZA_PLAQUE)
        self.gba.press(A)
        self.pages("PlazaChampionInscription")
        self.settle("Monument")
        self.plaza_monument(2)
        for i, (x, y, _, label) in enumerate(stadium.PLAZA_ACTORS[1:], 1):
            self.face_actor(x, y, (x, y-1 if i <= 2 else y+1))
            self.gba.press(A)
            self.pages(label+"ChampionText")
            expected = script_text(self.maps.rom, self.symbols["HorizonWorld_"+label+"ChampionText"])
            name = self.gba.read(self.blocks()[1], 8).split(b"\xff")[0]
            text = expected.replace(b"\xfd\x01", name)+b"\xff"
            require(self.gba.read(self.symbols["gStringVar4"], len(text)) == text, label)
            self.settle(label)
        passed("Monument and four distinct post-title spectators")


def tributes(g):
    reset = checkpoint(g)
    for region, (prof, lid, home) in enumerate((("Elm", 3, (9, 6)), ("Oak", 2, (5, 6)),
                                                ("Birch", 4, (5, 8)), ("Rowan", 5, (9, 8)))):
        reset()
        # Stage a different HZSV origin and starter. set_qualifications refreshes the CRC.
        g.write(g.blocks()[0]+HZSV_OFFSET+12, bytes([region]))
        g.campaign_flag(region, 229, True)
        g.campaign_flag(region, 230, False)
        g.set_qualifications(7)
        g.place(HALL, 7, 6, UP, variables=((STATE, 5),))
        fill(g, "POKE_BALLS", "ITEM_POKE_BALL")
        before = g.rewards()
        g.gba.press(A)
        g.pages(prof+"Crown")
        g.visible_actor(lid, home)
        starter = LABS[region][2][0]
        species = g.gba.read(g.symbols["gStringVar1"], 16).split(b"\xff", 1)[0]
        require(species in (dialogue_bytes(starter), dialogue_bytes(starter.upper())), prof+" starter")
        g.pages("RewardFullText")
        g.pages("CrownText")
        require(g.rewards() == before and g.titles() == 1 and g.save_variable(STATE) == 0
                and g.flag(HOENN, 200) and not g.flag(HOENN, 201),
                "A full Ball pocket lost the prize")
        g.visible_actor(lid, (home[0]+(1 if home[0] > 7 else -1), home[1]))
        passed(prof, "steps forward and returns, remembers", starter, "full Ball pocket")


def labs(g):
    g.campaign_flag(HOENN, 200, True)
    g.campaign_flag(HOENN, 208, True)
    g.campaign_flag(JOHTO, 212, True)
    g.campaign_flag(SINNOH, 203, True)
    g.campaign_flag(SINNOH, 235, True)
    set_flags(g, [GAME_CLEAR], True)
    for region, (_, lid, group) in enumerate(LABS):
        prof = ("Elm", "Oak", "Birch", "Rowan")[region]
        for flag in (225, 227, 228, 229):
            g.campaign_flag(region, flag, True)
        g.campaign_flag(region, 230, False)
        if region == HOENN:
            g.run_fixture(struct.pack("<BHHBHHBHBHBH", 0x16, 0x4085, 7, 0x16, 0x4084, 5,
                                      0x2A, 0x12F, 0x29, 0x380, 0x2A, 0x2D1))
        room = g.world["m164"]["actors"][f"Lab{region}"]["map"]
        set_flags(g, [FLAGS[group[1]]], True)
        talk(g, room, lid)
        message(g, group[2])
        g.yes("Decline adoption", accept=False, advance=True)
        g.pages(prof+"LabText")
        g.settle(prof+" ordinary lab dialogue", 2400)
        require(not event_flag(g, FLAGS[group[2]]), "Decline consumed a starter")
        set_flags(g, [FLAGS[group[2]]], True)
        talk(g, room, lid)
        g.pages(prof+"LabText")
        g.settle(prof+" repeat visit", 2400)
        passed(prof, "adoption precedes recognition, decline and completed-adoption revisits")


def cosmetics(g):
    def menu_open():
        return any(g.task(task) is not None for task in (
            "Task_HandleMultichoiceInput", "Task_HandleScrollingMultichoiceInput"))

    for i, (x, y, *_) in enumerate(interiors.PUZZLES):
        g.place(room_id(interiors.ALPH), x, y+1, UP)
        g.gba.press(A)
        g.wait(menu_open, "Alph menu", 1200, A)
        g.gba.step(20)
        g.gba.press(B)
        g.wait(g.field_control, "silent B cancel", 90)
        require(not g.literal_message_is("HorizonM166_WrongText") and
                not event_flag(g, interiors.FLAGS[f"Puzzle{i}"]), "B submitted a wrong answer")
    passed("Four silent Ruins of Alph cancels")
    g.place(room_id(interiors.HOUSE), 4, 5, UP, flags=(interiors.FLAGS["Miltank"],))
    g.run_fixture(struct.pack("<BI", g.symbols["SCR_OP_ADDMONEY"], 10000-g.money()))
    for action in ("cancel", "one", "dozen", "poor", "full"):
        if action == "full":
            fill(g, "ITEMS", "ITEM_POTION")
        before, milk = g.money(), count(g, "ITEM_MOOMOO_MILK")
        g.gba.press(A)
        g.wait(menu_open, "Milk menu", 600)
        g.gba.step(25)
        window = g.symbols["gWindows"] + 12*g.read("sMoneyBoxWindowId", 8)
        require(g.gba.read(window, 5) == bytes([0, 1, 1, 10, 2]), "Money window missing")
        if action == "cancel":
            g.snap_frame("milk-menu")
            g.gba.press(B)
        else:
            if action in ("dozen", "poor"):
                g.gba.press(DOWN)
            g.gba.press(A)
        qty = {"one": 1, "dozen": 12}.get(action, 0)
        if qty:
            g.wait(lambda: g.money() == before-500*qty, "Milk debit", 1800, A)
            g.gba.step(8)
            require(g.gba.read(window, 1) == b"\0", "Balance hidden prematurely")
            g.snap_frame("milk-paid-"+action)
        g.settle("Milk "+action, 2400)
        require(g.gba.read(window, 1) == b"\xff" and g.money() == before-500*qty and
                count(g, "ITEM_MOOMOO_MILK") == milk+qty, action+" HUD cleanup")
    passed("Milk balance and cleanup for cancel, single, dozen, insufficient money and full Bag")


def losses(g):
    for state, (room, who) in enumerate(zip(stadium.MAP_IDS[1:5], CANONICAL, strict=True), 1):
        for lose in (False, True):
            south = g.maps.rows(room)[1][0][1]
            g.place(room, 7, south, DOWN, variables=((STATE, state), (SEED, 0)))
            if lose:
                g.round(who, room, g.shot, g.out, lose=True, screenshot=False)
            else:
                g.write(g.symbols["gParties"]+86, b"\1\0")
                g.gba.press(DOWN, 2)
                g.yes("south exit")
                g.settle("forfeit")
            hp, maximum = struct.unpack_from("<HH", g.party(), 86)
            require(g.map_is(LOBBY) and hp == maximum > 1 and not g.save_variable(STATE)
                    and not g.save_variable(SEED) and not g.titles() and not g.read("sSpecialFlags", 8) & 32,
                    (state, "failure recovery"))
            g.register()
            g.walk_to((7, 8))
            g.visible_actor(FOLLOWER, (7, 9))
            passed(who, "whiteout" if lose else "forfeit", "healed Lobby and immediate re-entry")


def championship(g):
    reset = checkpoint(g)
    envoys = g.world["envoys"]
    for row in envoys[1:]:
        g.board(row)
        reset()
    g.board(envoys[0])
    g.walk_to((14, 21))
    g.visible_actor(FOLLOWER, (14, 22))
    g.snap_frame("plaza-boarding")
    g.enter_lobby()
    passed("32 badges and all three qualifications board at five Envoys, follower, Plaza and Lobby")
    for title, names in enumerate((CANONICAL, CHALLENGER), 1):
        g.register(None if title == 1 else 1)
        g.bracket(names)
        if title == 1:
            g.defer()
        g.crown(title, pending=title == 1)
    g.plaza()


def prepare(g, shot, maps, world, out):
    g.maps, g.world, g.shot, g.out = maps, world, shot, out
    g.init_career(JOHTO)
    g.set_qualifications(7)
    abi(g)
    require(g.badges() == [255]*4 and g.record()[13] == 7, "Career setup")


def legacy(rom, ids, maps, out, previous):
    old, receipt, prior, original = load_bundle(previous)
    require("HorizonM166_Kurt" in prior and "HorizonWorld_OakTribute" not in prior, "Expected M16.6")
    compare_world(maps, original)
    for room, state, xy in ((GRAND, 5, (7, 6)), (HALL, 5, (7, 6)), (HALL, 5, (4, 6)),
                            (LOBBY, 1, (8, 7)), (PLAZA, 0, (14, 21))):
        with cartridge(old, symbols(old) | prior, out, "old", Finale) as (g, shot, private):
            prepare(g, shot, original, receipt["conversion"]["m5_world"], out)
            g.place(room, *xy, UP, variables=((STATE, state),))
            flash = save(g, private)
            record = g.record()
        with cartridge(rom, ids, out, "new", Finale, flash=flash) as (g, shot, _):
            g.maps, g.shot, g.out = maps, shot, out
            Restart.continue_game(g)
            g.gba.step(90)
            abi(g)
            require(g.map_is(room) and g.field_control() and g.tile() == xy and g.record() == record and
                    g.save_variable(STATE) == state, "Stadium Continue")
            if room == GRAND:
                require(g.object_tile(1) in ((6, 5), (8, 5)) and not g.map_entry((7, 2)) & 0xC00, "Cold Red")
                g.walk_to((7, 3))
                g.snap_frame("cold-red")
            if room == HALL:
                g.podium()
                g.snap_frame("cold-hall-attendant" if xy == (7, 6) else "cold-hall-professor")
            passed("M16.6 cold Continue", room, xy)


CASES = championship, losses, labs, cosmetics, tributes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--alpha", type=Path)
    parser.add_argument("--case", choices=["audit", "legacy", *(fn.__name__ for fn in CASES)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    world = receipt["conversion"]["m5_world"]
    if args.case in (None, "audit"):
        audit(rom, receipt, ids, maps, args.alpha)
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    ids["cynthia_battle_pixels_sha256"] = world["cynthia"]["battle"]["pixels_sha256"]
    if args.case == "legacy" and not args.previous:
        parser.error("--case legacy needs --previous")
    if args.previous and args.case in (None, "legacy"):
        legacy(rom, ids, maps, args.out, args.previous)
    for fn in CASES:
        if args.case in (None, fn.__name__):
            with cartridge(rom, ids, args.out, fn.__name__, Finale) as (g, shot, _):
                prepare(g, shot, maps, world, args.out)
                fn(g)


if __name__ == "__main__":
    main()
