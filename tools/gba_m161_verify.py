#!/usr/bin/env python3
"""Audit the linked M5 cartridge and exercise M16.1 with libmGBA and native Flash saves."""

import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

from ds_to_gba.career_m5 import HOENN, M161_FLAGS, SITES
from gba_m3_verify import A, B, DOWN, JOHTO, KANTO, LEFT, PROFESSORS, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_battery import native_save
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import MENU_FLY, WorldMapGame, regional_pixel
from gba_m9_verify import ROOT, linked_header_names, load_bundle, read, require
from gba_m14_verify import start_region, victory
from gba_m15_verify import count, fill
from gba_m56_playtest import _set_hzsv_field_actions, parse_all_elf_map_symbols
from gba_m83_verify import native_flag
from gba_m84_verify import set_flags
from gba_m86_verify import cartridge
from gba_m95_verify import open_floor, setvar
from gba_save_restart_test import FLASH_BYTES, Game, flash_hzsv

CLOCK, SHOES, DAILY = 0x895, 0x8C0, 0x921
RECEIPTS = dict(OLD_ROD=0x101, GOOD_ROD=0xE3, SUPER_ROD=0x98, EXP_SHARE=0x110)
HOENN_SCRIPTS = dict(OLD_ROD="DewfordTown_EventScript_OldRodFisherman",
                     GOOD_ROD="Route118_EventScript_GoodRodFisherman",
                     SUPER_ROD="MossdeepCity_House3_EventScript_SuperRodFisherman",
                     EXP_SHARE="RustboroCity_DevonCorp_3F_EventScript_MrStone")


def names_and_landings(ids, maps):
    headers = linked_header_names(maps)
    names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items() if p in headers}
    from gba_m95_verify import world_totals
    totals = world_totals(ids) if "HorizonM163_League" in ids else (1331, 3807)
    require(len(names) == totals[0] and ids["MAPSEC_NONE"] == 440, "Map ID budget")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    lengths = {}
    warps = 0
    for name in names.values():
        header = maps.header(name)
        events, = read(maps.rom, "<I", header + 4)
        warps += read(maps.rom, "<B", events + 1)[0]
        section, = read(maps.rom, "<H", header + 20)
        if section == ids["MAPSEC_NONE"]:
            continue
        ptr, = read(maps.rom, "<I", ids["gRegionMapEntries"] + 8*section + 4)
        raw, eos, _ = read(maps.rom, "<32s", ptr)[0].partition(b"\xff")
        px = sum(widths[c] for c in raw)
        require(eos and px <= 112, f"{name} section {section}: {len(raw)} bytes, {px} px")
        lengths[section] = (len(raw), px)
    require(warps == totals[1], "Warp count")
    print(f"PASS {len(names)} maps, {warps} warps,", len(lengths), "named sections, maximum",
          max(n for n, _ in lengths.values()), "bytes,", max(px for _, px in lengths.values()), "px")
    for heal, (key, header, _, x, y) in enumerate(SITES, 128):
        group, num, hx, hy = read(maps.rom, "<BBHH", ids["sHealLocations"] + 8*(heal-1))
        packed = group*256 + num
        require(headers[packed] == header and (x, y) == (hx, hy), key)
        w, h, blocks = maps.grid(packed)[:3]
        objects, exits, coords, signs, _ = maps.rows(names[packed])
        require(0 <= x < w and 0 <= y < h and not blocks[y*w+x] & 0xC00
                and all(o[2:4] != (x, y) for o in objects)
                and all(row[:2] != (x, y) for row in exits + coords + signs), key + " unsafe landing")
    print("PASS 5 exterior Fly IDs, no object, collision, warp or trigger conflicts")
    return lengths


def save(game, private):
    snapshot = native_save(game)
    flash = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
    require(flash_hzsv(flash, snapshot["save_counter"]).hex() == snapshot["hzsv"], "Flash mismatch")
    return flash


def run_label(game, label):
    game.start_fixture(struct.pack("<BI", game.symbols["SCR_OP_GOTO"], game.symbols[label]))
    game.settle(label, 4800)


def clock_day(game):
    day = game.save_variable(0x4040)
    # The compressed M5 SaveBlock2 stores localTimeOffset at 0x30, lastBerryTreeUpdate at 0x38.
    berry, = struct.unpack("<h", game.gba.read(game.blocks()[1] + 0x38, 2))
    require(native_flag(game, CLOCK) and day == berry == game.read("gLocalTime", 16),
            f"Clock baseline {day}, berry {berry}, local {game.read('gLocalTime', 16)}")
    return day


def shoe_handoffs(rom, ids, out):
    from gba_m5_verify import GUEST_HOUSES
    from gba_m8_verify import capture_pages

    for home, donor, slug in ((JOHTO, ("MAP_JOHTO_CHERRYGROVE_CITY", 57, 9, UP), "cherrygrove"),
                              (KANTO, GUEST_HOUSES[KANTO], "pallet")):
        with cartridge(rom, ids, out, slug) as (game, _, private):
            game.new_game(home)
            game.at(PROFESSORS[home])
            game.starter_menu(home, 0)
            require(not native_flag(game, SHOES), "Starter granted shoes")
            flash = save(game, private)
        with cartridge(rom, ids, out, slug + "-pending", flash=flash) as (game, shot, private):
            Game.continue_game(game)
            game.gba.step(60)
            require(not native_flag(game, SHOES), "Continue bypassed handoff")
            game.at(donor)
            game.gba.press(A)
            capture_pages(game, shot, out, slug + "-shoes", "HorizonM8_Text_Shoes", key=A)
            game.settle("directions or healing")
            require(native_flag(game, SHOES), "Shoes missing after gift")
            flash = save(game, private)
        with cartridge(rom, ids, out, slug + "-owned", flash=flash) as (game, _, _):
            Game.continue_game(game)
            game.gba.step(60)
            require(native_flag(game, SHOES), "Continue lost shoes")
            game.at(donor)
            repeat = ("HorizonM84_JOHTO_CHERRYGROVE_CITY_Resident1_Text" if home == JOHTO
                      else "HorizonM8_Text_KantoMomRest")
            game.talk(repeat, forbidden="HorizonM8_Text_Shoes")
        print("PASS", slug, "one-time Running Shoes and cold Continue before and after the handoff")


def calendar(rom, ids, maps, out):
    with cartridge(rom, ids, out, "clock") as (game, _, _):
        game.new_game(JOHTO)
        require(not native_flag(game, SHOES), "Shoes before starter")
        clock_day(game)
        game.at(PROFESSORS[JOHTO])
        game.starter_menu(JOHTO, 0)
        require(not native_flag(game, SHOES), "Johto starter bypassed the Guide Gent")
        today = clock_day(game)
        offset = game.blocks()[1] + 0x30
        original, = struct.unpack("<h", game.gba.read(offset, 2))
        for delta in (1, 0, 1):
            set_flags(game, [DAILY], True)
            game.write(game.blocks()[1] + 0x30, struct.pack("<h", original-delta))
            game.warp("MAP_JOHTO_NEW_BARK_TOWN", 20, 20)
            day, daily = clock_day(game), native_flag(game, DAILY)
            require(day == today+delta and daily == (delta == 0),
                    f"RTC baseline {today}, delta {delta}, current {day}, daily {daily}")
        print("PASS Johto starter, fresh clock, 24-hour advance, rollback and resumed daily reset")
        house = "MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_2F"
        game.warp(house, 5, 2)
        game.run_fixture(setvar(ids, 0x4092, 9))
        set_flags(game, [0x51], False)
        game.face_for_step(UP)
        game.gba.press(A)
        game.wait(lambda: game.task("Task_ViewClock_WaitFadeIn") is not None, "clock viewer", 600)
        game.gba.step(80)
        game.wait(game.field_control, "wall clock return", 1800, B)
        require(game.save_variable(0x4092) == 9, "Littleroot intro replayed")
        print("PASS wall clock inspection preserved Littleroot intro state")


def expected_warp_prefix(name, exits, ids):
    """Only slot 6's target changes when the east Chateau room is available."""
    if name != "MAP_SINNOH_OLD_CHATEAU" or "HorizonM166_Kurt" not in ids:
        return exits
    require(exits[6] == (16, 2, 0, 0, 0x52, 0x51), "Unexpected released east door")
    require(ids["MAP_SINNOH_OLD_CHATEAU_SIDE_ROOM_2"] == 0x5438, "Moved east room")
    return [*exits[:6], (*exits[6][:4], 0x38, 0x54), *exits[7:]]


# M18.6 repurposed these existing object slots. Pin the complete replacement
# templates (excluding the relocatable script pointer), just like the originals.
M186_OBJECTS = {
    ("MAP_BIRTH_ISLAND_EXTERIOR", 1): (1, 233, 15, 12, 3, 8, 17, 0, 0, 15),
    ("MAP_BIRTH_ISLAND_EXTERIOR", 2): (2, 16770, 15, 12, 0, 8, 0, 0, 0, 31),
    ("MAP_BIRTH_ISLAND_HARBOR", 1): (1, 49, 8, 5, 0, 8, 0, 0, 0, 0),
    ("MAP_FARAWAY_ISLAND_ENTRANCE", 1): (1, 49, 13, 39, 3, 8, 0, 0, 0, 0),
    ("MAP_FARAWAY_ISLAND_INTERIOR", 1): (1, 16535, 14, 17, 3, 8, 0, 0, 1, 31),
    ("MAP_JOHTO_AZALEA_TOWN_KURTS_HOUSE", 2): (2, 29, 3, 6, 3, 8, 0, 0, 0, 0),
    ("MAP_LILYCOVE_CITY_HARBOR", 3): (3, 49, 3, 13, 3, 8, 0, 0, 0, 0),
    ("MAP_MOSSDEEP_CITY_SPACE_CENTER_1F", 2): (2, 46, 2, 2, 3, 8, 0, 0, 0, 0),
    ("MAP_SINNOH_SNOWPOINT_CITY", 5): (5, 55, 18, 8, 3, 9, 0, 0, 0, 0),
}


def released_prefixes(maps, old, ids):
    headers = linked_header_names(maps)
    from ds_to_gba.department_stores_m5 import NEW, header
    released = linked_header_names(old)
    stores = {0x4E46+i: header(n) for i, n in enumerate(NEW)} if 0x4E46 in headers else {}
    from ds_to_gba.interiors_m166 import BARN, DOORS, EAST, JOHTO, SINNOH
    interiors = {}
    if "HorizonM166_Kurt" in ids:
        interiors.update({0x4E4D+i: "Johto_"+n for i, n in enumerate(JOHTO)})
        interiors.update({0x5438+i: "Sinnoh_"+n for i, n in enumerate(SINNOH)})
    replacements = {}
    if "HorizonM186_Kurt" in ids:
        from ds_to_gba.mythicals_m186 import MANSION, NEW as mythical_rooms
        interiors[0x4F05] = MANSION
        interiors.update({0x543B+i: "Sinnoh_"+n for i, n in enumerate(mythical_rooms)})
        replacements = M186_OBJECTS
    if "HorizonM23_Silver" in ids:
        from ds_to_gba.hgss_postgame_m23 import EXTERIOR, STAGE
        interiors.update({0x4E5A: header(EXTERIOR), 0x4E5B: header(STAGE)})
    require(headers == released | stores | interiors, "Released map headers")
    extra = {"MAP_JOHTO_GOLDENROD_CITY_MART": 2, "MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_STORAGE": 1} if stores else {}
    if interiors:
        constants = {headers[p]: n for n, p in parse_all_elf_map_symbols(maps.elf).items() if p in headers}
        for source, _, dest, _ in DOORS:
            key = constants[source]
            extra[key] = extra.get(key, 0) + (2 if dest == BARN else int(dest != EAST))
    additions = prefix = 0
    for name in set(parse_all_elf_map_symbols(old.elf)) & set(parse_all_elf_map_symbols(maps.elf)):
        if old.ids[name] not in headers:
            continue
        require(maps.ids[name] == old.ids[name], name + " map ID")
        require(read(maps.rom, "<H", maps.header(name) + 20) == read(old.rom, "<H", old.header(name) + 20),
                name + " met location")
        objects, warps, *_ = maps.rows(name)
        prior, exits, *_ = old.rows(name)
        exits = expected_warp_prefix(name, exits, ids)
        require(exits == warps[:len(exits)] and len(warps) == len(exits) + extra.get(name, 0)
                and len(prior) <= len(objects), name + " warps or object count")
        require(read(maps.rom, "<H", maps.header(name) + 18) == read(old.rom, "<H", old.header(name) + 18),
                name + " layout ID")
        for a, b in zip(prior, objects):
            expected = replacements.get((name, a[0]), a[:-2] + a[-1:])
            require(b[:-2] + b[-1:] == expected, name + " object prefix")
        additions += len(objects) - len(prior)
        prefix += len(prior)
    suffix = 4 if "HorizonM164_Wayward" in ids else 0
    if interiors:
        suffix += 38
    if "HorizonM165_Ice0" in ids:
        suffix += 4
    if "HorizonWorld_OakTribute" in ids:
        suffix += 4
        require(prefix == 6427, "Released alpha-1.5.0 object slots")
    if replacements:
        suffix += 3
    if "HorizonM23_Silver" in ids:
        suffix += 6
    require(additions == (14 if stores else 8) + suffix, "Unexpected gift or clerk appends")
    print("PASS alpha-1.5.0 map IDs, sections, warps,", prefix, "object slots and", additions, "appends")


def legacy(rom, ids, maps, out, previous):
    expected = json.loads((ROOT / "config/release-alpha-1.5.0.json").read_text())["rom"]["sha256"]
    old, _, previous_ids, previous_maps = load_bundle(previous, expected)
    released_prefixes(maps, previous_maps, ids)
    previous_ids = symbols(old) | previous_ids
    for i, (key, _, center, _, _) in enumerate(SITES):
        with cartridge(old, previous_ids, out, "old-"+key) as (game, _, private):
            game.new_game(JOHTO)
            if i:
                game.at(PROFESSORS[JOHTO])
                game.starter_menu(JOHTO, 0)
            require(not native_flag(game, SHOES) and not native_flag(game, CLOCK), "Expected unmigrated career")
            game.run_fixture(struct.pack("<BH", previous_ids["SCR_OP_SETRESPAWN"], center))
            set_flags(game, [DAILY], True)
            # Corrupt both native targets for Silver, leaving the regional
            # receipt. For the other cases keep the cross-border last heal.
            block, _ = game.blocks()
            warp = struct.Struct("<bbbxhh")  # byte 3 is alignment padding
            recovery = warp.unpack(game.gba.read(block + 0x1C, warp.size))
            game.write(block + 0x24, b"\xff" * 8)
            if not i:
                game.write(block + 0x1C, b"\xff" * 8)
            flash = save(game, private)
        with cartridge(rom, ids, out, "new-"+key, flash=flash) as (game, _, private):
            Game.continue_game(game)
            game.gba.step(60)
            clock_day(game)
            block, _ = game.blocks()
            targets = list(warp.iter_unpack(game.gba.read(block + 0x1C, 2 * warp.size)))
            require(targets == [recovery, recovery], f"{key} recovery {targets}, expected {recovery}")
            require(native_flag(game, SHOES) == bool(i) and native_flag(game, DAILY), "Legacy clock or shoes")
            for site, *_ in SITES:
                require(native_flag(game, M161_FLAGS[site]) == (site == key), "Non-conservative backfill " + site)
            save(game, private)
            print("PASS alpha-1.5.0 Continue, clock, shoes, backfill", center, key)


def gifts(rom, ids, maps, out, world):
    sources = {}
    for row in world["m161"]["gifts"]:
        obj = maps.rows(row["map"])[0][row["local_id"]-1]
        require(obj[0] == row["local_id"] and obj[-2] == ids[row["script"]], row)
        sources.setdefault(row["item"], []).append(row["script"])
    for item, script in HOENN_SCRIPTS.items():
        sources[item].append(script)
    with cartridge(rom, ids, out, "equipment") as (game, _, _):
        start_region(game, KANTO)
        clock_day(game)
        game.grant_campaign_badges(JOHTO, 4)
        set_flags(game, [0xBD], True)  # Steven's letter delivered.
        for item, scripts in sources.items():
            name = "ITEM_" + item
            pocket = "KEY_ITEMS" if item in HOENN else "ITEMS"
            toggle = game.record()[400]
            for i, script in enumerate(scripts):
                if item in HOENN:
                    flag = RECEIPTS[item]
                else:
                    row = next(r for r in world["m161"]["gifts"] if r["script"] == script)
                    flag = M161_FLAGS[row["receipt"].removeprefix("FLAG_GIFT_")]
                set_flags(game, [flag], False)
                pc = game.blocks()[0] + 0x498
                stored = game.gba.read(pc, 4)
                game.write(pc, struct.pack("<HH", ids[name], 1))
                run_label(game, script)
                require(not count(game, name, pocket), "Duplicate from PC " + script)
                game.write(pc, stored)
                slots, original = fill(game, pocket, "ITEM_ITEMFINDER" if item in HOENN else "ITEM_POTION")
                run_label(game, script)
                require(not native_flag(game, flag) and not count(game, name, pocket), "Full bag " + script)
                game.write(slots, original)
                run_label(game, script)
                require(native_flag(game, flag) and count(game, name, pocket) == 1, "Retry " + script)
                other = scripts[(i+1) % len(scripts)]
                run_label(game, other)
                require(count(game, name, pocket) == 1 and game.record()[400] == toggle, "Duplicate " + other)
                game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids[name], 1))
                run_label(game, other if item in HOENN else script)
                require(not count(game, name, pocket), "Lost receipt " + script)
            print("PASS", item, len(scripts), "linked grants, PC, full Bag, retry and duplicate protection")


def rematches(rom, ids, out):
    with cartridge(rom, ids, out, "rematches") as (game, _, private):
        start_region(game, KANTO)
        train(game)
        game.grant_campaign_badges(KANTO, 8)
        leaders = ("Brock", "Misty", "Surge", "Erika", "Janine", "Sabrina", "Blaine", "Blue")
        for tid, leader in enumerate(leaders, 1392):
            require(not victory(game, tid), leader + " already defeated")
            for loss in (False, True):
                game.prepare_campaign_party()
                if loss:
                    game.write(ids["gParties"]+86, struct.pack("<7H", *([1]*7)))
                game.start_fixture(struct.pack("<BBI", ids["SCR_OP_LOCKALL"], ids["SCR_OP_GOTO"],
                                               ids["HorizonKanto_"+leader+"Rematch"]))
                game.wait(lambda: game.callback("CB2_InitBattle"), leader + " rematch", 3600, A)
                require(game.read("gTrainerBattleParameter", 16, 2) == tid, "Wrong rematch " + leader)
                game.settle(leader, 24000)
                require(game.read("gBattleOutcome", 8) == (2 if loss else 1) and victory(game, tid),
                        f"{leader} loss={loss}, outcome={game.read('gBattleOutcome', 8)}")
            print("PASS rematch win and repeat loss", tid, leader)
        flash = save(game, private)
    with cartridge(rom, ids, out, "rematch-resume", flash=flash) as (game, _, _):
        Game.continue_game(game)
        require(all(victory(game, tid) for tid in range(1392, 1400)), "Continue erased rematches")
        print("PASS 8 rematches after native save and Continue")


def fly_arrivals(rom, ids, out):
    league = "MAP_SINNOH_POKEMON_LEAGUE"
    north = M161_FLAGS["SINNOH_LEAGUE_NORTH"]
    with cartridge(rom, ids, out, "fly-arrivals") as (game, _, private):
        start_region(game, KANTO)
        game.grant_campaign_badges(SINNOH, 8)
        for route, start, direction, site, landing in (
            (225, (31, 15), RIGHT, "SINNOH_SURVIVAL_AREA", (0, 15)),
            (226, (0, 18), LEFT, "SINNOH_SURVIVAL_AREA", (31, 18)),
            (229, (34, 29), DOWN, "SINNOH_RESORT_AREA", (4, 0)),
        ):
            flag = M161_FLAGS[site]
            set_flags(game, [flag], False)
            game.warp(f"MAP_SINNOH_ROUTE{route}", *start)
            require(not native_flag(game, flag), f"Route {route} unlocked {site} before crossing")
            game.single_step([], site, direction, "MAP_" + site, landing, 3)
            require(native_flag(game, flag), f"Route {route} crossing did not unlock {site}")
            print("PASS seamless Fly discovery from Route", route, "into", site)

        game.warp(league, 11, 59)
        require(game.tile() == (11, 59) and not native_flag(game, north), "South unlocked North")
        print("PASS League south (11, 59) leaves north locked")
        game.warp("MAP_SINNOH_VICTORY_ROAD_1F", 30, 6)
        require(not native_flag(game, north), "Victory Road unlocked North before the exit")
        game.wait(lambda: game.map_is(league), "Victory Road north exit", 600, DOWN)
        # The exit automatically steps south before field control returns.
        require(game.tile() == (23, 41), "Unexpected Victory Road exit tile")
        game.wait(game.field_control, "League north arrival", 600)
        require(native_flag(game, north), "Victory Road exit did not unlock North")
        print("PASS Victory Road exit (23, 41) unlocks League north")

        game.warp(league, 19, 47)
        set_flags(game, [north], False)  # Simulate a pre-discovery save on the flower path.
        require(not native_flag(game, north), "League north already unlocked before save")
        flash = save(game, private)
    with cartridge(rom, ids, out, "fly-resume", flash=flash) as (game, _, _):
        Game.continue_game(game)
        require(game.map_is(league) and game.tile() == (19, 47) and native_flag(game, north),
                "Continue on the northern plateau did not unlock North")
        print("PASS League north discovery on Continue at (19, 47)")


def fly(rom, ids, maps, out, world):
    by_header = {header: packed for packed, header in linked_header_names(maps).items()}
    constants = {v: k for k, v in parse_all_elf_map_symbols(maps.elf).items()}

    def select(cell, *, locked, foreign=None):
        game.open_start_action(MENU_FLY)
        game.map_screen(False)
        game.move_regional_cursor(cell)
        if foreign is not None:
            # Exercise the native final gate even for a forged foreign selection.
            game.write(game.read("sRegionMap"), struct.pack("<H", foreign))
        elif not locked:
            require(regional_pixel(cell) in [p[:2] for p in game.map_sprites("SpriteCB_FlyDestIcon")],
                    f"Missing Fly overlay at {cell}")
        game.gba.press(A, 30)
        if locked:
            require(game.callback("CB2_FlyMap"), f"Unexpected Fly acceptance at {cell}")
            game.gba.press(B)
            game.wait(lambda: game.task("Task_ShowStartMenu") is not None, "Fly cancellation", 300)
            game.gba.step(20)
            game.gba.press(B)
            game.wait(game.field_control, "resume from Start", 300)
        else:
            game.wait(game.field_control, "Fly landing", 1800, A)

    with cartridge(rom, ids, out, "fly", WorldMapGame) as (game, _, _):
        start_region(game, KANTO)
        _set_hzsv_field_actions(game, 2)
        game.grant_campaign_badges(KANTO, 8)
        for key, header, _, x, y in SITES:
            johto = key.startswith("JOHTO")
            region = JOHTO if johto else SINNOH
            origin = "MAP_JOHTO_NEW_BARK_TOWN" if johto else "MAP_SINNOH_JUBILIFE_CITY"
            destination = constants[by_header[header]]
            cell = ((21, 6) if key == "SINNOH_LEAGUE_NORTH" else
                    world["regional_maps"][key.split("_")[0].lower()]["points"][key.split("_", 1)[1]])
            game.grant_campaign_badges(region, 5)
            game.campaign_flag(region, 212 if johto else 203, False)
            game.warp(origin, *open_floor(maps, origin))
            require(not native_flag(game, M161_FLAGS[key]), key + " prematurely visited")
            select(cell, locked=True)
            game.warp(destination, x, y)
            require(native_flag(game, M161_FLAGS[key]), key + " visit")
            game.warp(origin, *open_floor(maps, origin))
            select(cell, locked=True)
            game.grant_campaign_badges(region, 8)
            game.campaign_flag(region, 212 if johto else 203, True)
            select(cell, locked=False)
            require(game.map_is(destination) and game.tile() == (x, y), key + " landing")
            game.warp("MAP_PALLET_TOWN", 11, 8)
            section, = read(maps.rom, "<H", maps.header(destination) + 20)
            select((2, 6) if key == "SINNOH_LEAGUE_NORTH" else (2, 3), locked=True, foreign=section)
            print("PASS Fly visit, progression, overlay, landing and border", key)
        game.warp(origin, *open_floor(maps, origin))
        select((21, 7), locked=False)
        require(game.map_is(destination) and game.tile() == (11, 59), "South League landing changed")
        print("PASS original League south landing")


def hatch(rom, ids, maps, out):
    for suffix in ("GRAND_LAKE_VALOR_LAKEFRONT_EAST_HOUSE", "TEAM_GALACTIC_ETERNA_BUILDING_1F"):
        with cartridge(rom, ids, out, suffix) as (game, shot, _):
            start_region(game, KANTO)
            name = "MAP_SINNOH_" + suffix
            game.warp(name, *open_floor(maps, name))
            game.run_fixture(struct.pack("<BH", ids["SCR_OP_GIVEEGG"], 25))
            require(game.party(1)[19] & 4, "Missing egg")
            game.run_fixture(setvar(ids, 0x8004, 1) + struct.pack("<BH", ids["SCR_OP_SPECIAL"],
                                                                  ids["SPECIAL_ScriptHatchMon"]))
            require(not game.party(1)[19] & 4, "Egg did not hatch")
            before = game.party(1)
            section, = read(maps.rom, "<H", maps.header(name) + 20)
            ptr, = read(maps.rom, "<I", ids["gRegionMapEntries"] + 8*section + 4)
            expected = read(maps.rom, "<32s", ptr)[0].split(b"\xff")[0]
            game.open_start_action(1)
            game.gba.step(130)
            game.gba.press(DOWN, 25)
            game.gba.press(A, 40)
            game.gba.press(A, 160)
            require(game.read("sMonSummaryScreen") and expected in game.gba.read(ids["gStringVar4"], 256),
                    "Missing location in hatched memo " + suffix)
            shot().save(out / (suffix + ".png"))
            game.wait(game.field_control, "leave Summary", 1800, B)
            require(game.party(1) == before and game.map_is(name), "Summary corrupted party or return map")
            print("PASS egg hatch, Summary memo and intact party", suffix)


def habitats(rom, ids, maps, out):
    tables = {}
    for i in range(1500):
        group, num, *fields = read(maps.rom, "<BB2x20I", ids["gWildMonHeaders"] + i*84)
        if group == num == 255:
            break
        tables[group*256 + num] = fields
    for label, example, origin in (("Hoenn", "MAP_ROUTE101", "MAP_ROUTE104"),
                                   ("Kanto", "MAP_ROUTE1", "MAP_PALLET_TOWN"),
                                   ("Route28", "MAP_KANTO_ROUTE28_LINK", "MAP_PALLET_TOWN")):
        group = ids[example] // 256
        candidates = [m for m, f in tables.items() if m//256 == group and f[0]
                      and (not any(f[5:]) if label != "Route28" else m == ids[example])]
        require(candidates, "No habitat fixture " + label)
        target = candidates[0]
        with cartridge(rom, ids, out, "dex-"+label, WorldMapGame) as (game, _, _):
            start_region(game, KANTO)
            game.warp(origin, *open_floor(maps, origin))
            set_flags(game, [0x861], True)
            game.open_start_action(0)
            game.wait(lambda: game.task("Task_HandlePokedexInput") is not None, "Dex", 600)
            game.gba.step(60)
            game.gba.press(A)
            game.wait(lambda: game.task("Task_HandleInfoScreenInput") is not None, "Dex info", 600)
            game.gba.step(60)
            game.gba.press(A)
            for time in (1, 3):
                game.wait(lambda: game.task("Task_ShowPokedexAreaScreen") is not None
                          or game.task("Task_UpdatePokedexAreaScreen") is not None, "Area load", 600)
                area = game.read("sPokedexAreaScreen")
                table = tables[target][5*time] or tables[target][0]
                mons, = read(maps.rom, "<I", table+4)
                species, = read(maps.rom, "<H", mons+2)
                game.write(area + 14, struct.pack("<H", species))
                game.write(ids["gAreaTimeOfDay"], bytes([time]))
                game.wait(lambda: game.task("Task_HandlePokedexAreaScreenInput") is not None, "Area", 600)
                game.gba.step(80)
                total = game.gba.read16(game.gba.core, area+0x110)
                rows = struct.iter_unpack("<BBH", game.gba.read(area+16, total*4))
                require(0 < total <= 64 and any(g*256+n == target for g, n, _ in rows),
                        f"{label} habitat missing {target:#x}, species {species}, time {time}")
                if time == 1:
                    game.gba.press(DOWN)
            print("PASS day and night habitat", label, hex(target))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--names-only", action="store_true")
    args = parser.parse_args()
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    for callback in ("CB_HandleFlyMapInput", "SpriteCB_FlyDestIcon"):
        ids[callback] &= ~1
    names_and_landings(ids, maps)
    if args.names_only:
        return
    if not args.previous or not args.out:
        parser.error("--previous alpha-1.5.0 and --out are required for live tests")
    args.out.mkdir(parents=True, exist_ok=True)
    world = receipt["conversion"]["m5_world"]
    shoe_handoffs(rom, ids, args.out)
    calendar(rom, ids, maps, args.out)
    legacy(rom, ids, maps, args.out, args.previous)
    gifts(rom, ids, maps, args.out, world)
    fly_arrivals(rom, ids, args.out)
    fly(rom, ids, maps, args.out, world)
    hatch(rom, ids, maps, args.out)
    habitats(rom, ids, maps, args.out)
    rematches(rom, ids, args.out)
    subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p",
                    "test_gba_m7_multirom_patcher.py", "-k", "test_flash_slots_checksums"], cwd=ROOT, check=True)
    print("PASS both inspectors, 1216 item bits, 66 reserved bytes and both Flash lengths")


if __name__ == "__main__":
    main()
