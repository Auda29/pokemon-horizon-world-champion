#!/usr/bin/env python3
"""Verify the journal and the independent Oak and laboratory shortcuts in mGBA."""
import argparse
from pathlib import Path
import struct
import zlib

from gba_m3_verify import A, B, JOHTO, KANTO, RIGHT, SINNOH, START, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import (ATLAS_CYCLE, GUEST_HOUSES, MAP_L, MAP_R, MAP_SELECT, MENU_WORLD_MAP,
                           WorldMapGame, require)
from gba_m8_verify import (BALLS, LABS, OpeningGame, assert_table, face_target, inspect_starters,
                           opening, picture, unpack_mon)
from gba_m9_verify import event_flag, load_bundle
from gba_m86_verify import cartridge
from gba_m162_verify import checkpoint
from gba_save_restart_test import HZSV_OFFSET


def verify_openings(rom, ids, lang, out):
    """Both homes x three partners x independent speech and lab choices."""
    data = rom.read_bytes()
    for home in (KANTO, JOHTO):
        expected = {}
        for speech in (False, True):
            with cartridge(rom, ids, out, "opening", OpeningGame) as (g, shot, _):
                g.lang = lang
                directory = out / f"home-{home}-speech-{int(speech)}"
                directory.mkdir(exist_ok=True)
                opening(g, shot, directory, home, [], short=speech)
                g.wait(g.field_control, "bedroom", 1800, A)
                require(g.record()[12] == home and g.flag(home, 225), "Wrong home after naming")
                g.warp(LABS[home], 9, 6)
                g.gba.step(40)
                reset = checkpoint(g)
                for short in (False, True):
                    for index, (chosen, _, _, _) in enumerate(BALLS[home]):
                        reset()
                        case = directory / f"lab-{int(short)}-{chosen}"
                        case.mkdir(exist_ok=True)
                        dex = inspect_starters(g, data, shot, case, home, chosen,
                                               short=short, cancel=not short and index == 1)
                        g.settle("starter and rival handoff", 6000)
                        require(g.read("gPartiesCount", 8) == 1 and unpack_mon(g.party())[5] == dex
                                and g.flag(home, 227), "Wrong starter or duplicate delivery")
                        if home == JOHTO:
                            assert_table(g, home, (chosen,))
                            face_target(g, data, LABS[home], (3, 10))
                            g.gba.press(A)
                            g.settle("Elm supplies", 2400)
                            g.warp("MAP_JOHTO_CHERRYGROVE_CITY", 57, 9)
                            face_target(g, data, "MAP_JOHTO_CHERRYGROVE_CITY", (57, 8))
                        else:
                            stolen = BALLS[home][(index + 1) % 3][0]
                            require(g.flag(home, 208), "Silver did not take a starter")
                            assert_table(g, home, (chosen, stolen))
                            g.at(GUEST_HOUSES[home])
                        g.gba.press(A)
                        g.settle("Running Shoes", 2400)
                        shoes, pokedex = event_flag(g, 0x8C0), event_flag(g, 0x861)
                        balls = g.item_count(ids["POCKET_POKE_BALLS"], ids["ITEM_POKE_BALL"])
                        potions = g.item_count(ids["POCKET_ITEMS"], ids["ITEM_POTION"])
                        require(shoes and pokedex == (home == KANTO) and balls == 5
                                and potions == (3 if home == JOHTO else 0),
                                ("Missing supplies", shoes, balls, potions))
                        # Compare all four HZSV flag banks, excluding time, RNG and party personality.
                        record = g.record()
                        flags = tuple(record[start:start+32] for start in range(20, 404, 96))
                        result = dex, flags, pokedex, shoes, balls, potions
                        require(result == expected.setdefault(chosen, result), "Shortcut changed postconditions")
                        print("PASS", lang, chosen, "Oak short", speech, "lab short", short,
                              "Pokédex/Shoes/balls/potions", result[2:], flush=True)


def verify_map(rom, ids, lang, out):
    with cartridge(rom, ids, out, "journal", WorldMapGame) as (g, shot, _):
        g.lang = lang
        g.new_game(JOHTO)
        g.warp("MAP_JOHTO_NEW_BARK_TOWN", 20, 12)
        g.gba.step(60)
        address = g.blocks()[0] + HZSV_OFFSET
        record = bytearray(g.record())
        for region in range(4):
            record[16 + 96*region] = (7, 31, 15, 127)[region]
            record[20 + 96*region + 225//8] |= 1 << (225 % 8)
        for region, flags in ((KANTO, (202, 203)),
                              (SINNOH, (138, 145, 150, 151, 156, 201, 157, 158, 159, 174, 175,
                                        192, 193, 194, 195))):
            for bit in flags:
                record[20 + 96*region + bit//8] |= 1 << (bit % 8)
        struct.pack_into("<I", record, 8, zlib.crc32(record[:8] + record[12:]))
        g.write(address, record)
        g.open_start_action(MENU_WORLD_MAP)
        g.map_screen()
        g.assert_map_status(JOHTO)
        g.gba.press(START, 12)
        for choice in ATLAS_CYCLE:
            g.choose_landmark(choice)
            g.gba.step(12)
            require(g.read("sWorldMapAction", 8) == 1, "Shoulder key closed journal")
            picture(shot, out, f"journal-{choice}")
        g.gba.press(A, 10)
        require(g.callback("CB2_WorldMap"), "Stadium opened regional map")
        g.gba.press(MAP_R, 8)
        g.gba.press(RIGHT, 8)
        require(g.read("sWorldMapLandmark", 8) == 4 and g.read("sWorldMapAction", 8) == 1,
                "D-pad lost journal")
        g.gba.press(MAP_L, 8)
        require(g.read("sWorldMapLandmark", 8) == JOHTO and g.read("sWorldMapAction", 8) == 1,
                "L lost journal")
        g.gba.press(START, 8)
        g.assert_map_status(JOHTO)
        require(g.record() == record, "Journal wrote to HZSV")
        g.gba.press(START, 8)
        g.gba.press(A)
        g.map_screen(browse=True)
        g.gba.press(B)
        g.map_screen()
        g.gba.press(START, 10)
        g.gba.press(MAP_SELECT)
        g.wait(g.field_control, "SELECT from journal", 600)
        # Exercise the separate three-digit printer and the widest DE hint.
        # Returning to the field can relocate SaveBlock1. Refresh both the pointer and snapshot.
        address = g.blocks()[0] + HZSV_OFFSET
        record = bytearray(g.record())
        record[13] = 7
        record[16 + 96*2 + 4 + 200//8] |= 3
        record[16 + 96*2 + 4 + 208//8] = 255
        record[16 + 96*SINNOH] = 31
        record[16 + 96*SINNOH + 4 + 203//8] &= ~(1 << (203 % 8))
        for bit in range(139, 147):
            record[20 + 96*SINNOH + bit//8] |= 1 << (bit % 8)
        struct.pack_into("<I", record, 8, zlib.crc32(record[:8] + record[12:]))
        g.write(address, record)
        g.gba.step(30)
        g.open_start_action(MENU_WORLD_MAP)
        g.map_screen()
        g.choose_landmark(5)
        g.gba.press(START, 12)
        picture(shot, out, "journal-titles-255")
        require(g.record() == record, "Journal changed title progress")
        # A Sinnoh seal takes precedence over the Celestic Surf hint.
        record[13] &= ~(1 << 2)
        struct.pack_into("<I", record, 8, zlib.crc32(record[:8] + record[12:]))
        g.write(address, record)
        g.choose_landmark(SINNOH)
        g.gba.step(12)
        picture(shot, out, "journal-surf")
        g.gba.press(B)
        g.wait(g.field_control, "B from journal", 600)
        require(g.record() == record, "Journal exit changed progress")
        print("PASS", lang, "World Map journal, regional map, SELECT, B and 255 titles", flush=True)

        for name, x, y in (("JOHTO_ROUTE29", 24, 11), ("JOHTO_ROUTE30", 21, 10),
                           ("ROUTE5", 16, 5), ("ROUTE5", 32, 23), ("ROUTE5", 17, 16),
                           ("ROUTE17", 4, 75), ("SINNOH_ROUTE201", 38, 15), ("SINNOH_ROUTE_202", 12, 20),
                           ("SINNOH_ROUTE_202", 10, 27)):
            g.warp("MAP_" + name, x, y)
            g.gba.step(240)
            picture(shot, out, f"{name}-{x}-{y}")
            print("PASS", lang, name, g.tile(), flush=True)


def compare_routes(previous, current):
    """Independently compare linked travel graphs, including every directed edge."""
    from types import SimpleNamespace
    from ds_to_gba.johto_living_m5 import grid_tile
    from ds_to_gba.route_accents_m5 import ROUTES
    from ds_to_gba.sinnoh_reach_m5 import TravelGraph
    from gba_m9_verify import read

    def snapshot(maps, name):
        header = maps.header(name)
        layout, = read(maps.rom, "<I", header)
        w, h, border, _, primary, secondary = read(maps.rom, "<6I", layout)
        grid = maps.grid(maps.ids[name])
        limit = grid[5]
        stride, fmt = (4, "<I") if limit == 640 else (2, "<H")
        tables = [read(maps.rom, "<I", bank + 16)[0] for bank in (primary, secondary)]
        raw = []
        for word in grid[2]:
            bank, index = divmod(word & 1023, limit)
            raw.append(read(maps.rom, fmt, tables[bank] + index * stride)[0])
        objects, warps, coords, signs, connections = maps.rows(name)
        # Script pointers relocate on link. The converter separately checks
        # byte-identical map.json (including script labels) before compilation.
        geometry = (w, h, limit, read(maps.rom, "<4H", border), read(maps.rom, "<12B", header + 16),
                    [row[:9] + row[10:] for row in objects], warps, coords,
                    [row[:3] for row in signs], connections)
        tiles = {(x, y): grid_tile(grid, (x, y)) for y in range(h) for x in range(w)}
        terrain = SimpleNamespace(tiles=tiles, warp_points={row[:2] for row in warps})
        graphs = [TravelGraph(terrain, set(), enabled).outgoing for enabled in (False, True)]
        return geometry, graphs, raw, grid[2]

    for route, (_, _, accents) in ROUTES.items():
        name = "MAP_" + route.upper().removesuffix("_FRLG")
        before, paths, attrs, words = snapshot(previous, name)
        after, new_paths, new_attrs, edits = snapshot(current, name)
        require(before == after, f"{route}: geometry, header, border or events changed")
        require(paths == new_paths and attrs == new_attrs, f"{route}: travel or raw attribute change")
        expected = {y * before[0] + x: mt for mt, _, points in accents for x, y in points}
        changed = {}
        for i, (old, new) in enumerate(zip(words, edits, strict=True)):
            if old != new:
                require(not (old ^ new) & 0xFC00 and (old & 1023) != 0x00D, f"{route}: collision/grass")
                if route == "Route17_Frlg":
                    require(attrs[i] & 255 == 200, "Lost cycling road pull")
                changed[i] = old & 1023
        require(changed == expected, f"{route}: unexpected accent coordinates")
        print("PASS", route, len(changed), "accent cells,", len(words), "raw attributes,",
              sum(len(edges) for graph in paths for edges in graph.values()), "directed edges")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", choices=("map", "opening", "routes"))
    parser.add_argument("--previous", type=Path, help="Pre-polish M5 bundle for linked route comparison")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    if args.previous:
        compare_routes(load_bundle(args.previous)[3], maps)
    if args.case == "routes":
        if not args.previous:
            parser.error("--case routes requires --previous")
        return
    ids = symbols(rom) | ids
    ids["CB_HandleM5RegionalInput"] &= ~1  # Compare against a normalized Thumb pointer.
    if args.case != "opening":
        verify_map(rom, ids, receipt["lang"], args.out)
    if args.case != "map":
        verify_openings(rom, ids, receipt["lang"], args.out)


if __name__ == "__main__":
    main()
