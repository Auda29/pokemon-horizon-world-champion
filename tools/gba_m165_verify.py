#!/usr/bin/env python3
"""M16.5 linked header, puzzle, field, battle and cold Continue checks."""

import argparse
from collections import Counter, deque
from pathlib import Path
import struct

from ds_to_gba.donor_items_m5 import BANKS, reserved_flags
from ds_to_gba.donor_placement_m5 import viewport
from ds_to_gba.dungeons_m165 import (BOULDERS, CAVES, DARK, FLAGS, LANDMARKS, LEAGUE, LIFTS,
                                    SNOW, STOPS, WEATHER)
from ds_to_gba.pokedex_m164 import FLAGS as GIFTS, LABS
from ds_to_gba.services_m163 import SHOPS
from ds_to_gba.sinnoh_reach_m5 import grid_tile
from gba_m2a_verify import WAITSTATE, WARP
from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import FOLLOWER, dialogue_bytes, dialogue_lines, linked_trainer_count
from gba_m8_verify import picture
from gba_m4_sinnoh_campaign_verify import train
from gba_m9_verify import audit_budgets, event_flag, linked_header_names, load_bundle, read, require
from gba_m15_verify import count, fill, linked_objects
from gba_m56_playtest import (_elf_symbols, _live_map_popup, _set_hzsv_badges, _set_hzsv_field_actions,
                              parse_all_elf_map_symbols)
from gba_m83_verify import before_items
from gba_m84_verify import set_flags
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge, script_text
from gba_m95_verify import GAME_CLEAR, expected_topology, topology
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m161_verify import names_and_landings, save
from gba_m162_verify import checkpoint
from gba_m163_verify import buy, lead, sellers, talk
from gba_m164_verify import add_item, check_mon, encounters, message, speak
from gba_save_restart_test import Game as Restart, HZSV_OFFSET

ICE1, ICE2 = "MAP_JOHTO_ICE_PATH_B1F", "MAP_JOHTO_ICE_PATH_B2F"
STEEL = "MAP_SINNOH_CANALAVE_CITY_GYM"
SURGE = "MAP_VERMILION_CITY_GYM"
HEARTH = "MAP_SINNOH_HEARTHOME_CITY_GYM_"
DIRECTIONS = ((1, 0, RIGHT), (-1, 0, LEFT), (0, 1, DOWN), (0, -1, UP))
RESERVED = (17, 113, 209, 305, *range(277, 304), 406, 407, *range(479, 512))
WATER = {"Johto_DragonsDen_1F", "Johto_TohjoFalls", "Sinnoh_MT_CORONET_1F_SOUTH",
         "Sinnoh_MT_CORONET_4F_ROOMS_1_AND_2", "Sinnoh_MT_CORONET_B1F", "Sinnoh_VICTORY_ROAD_B1F",
         "Sinnoh_RAVAGED_PATH", "Sinnoh_OREBURGH_GATE_B1F", "Sinnoh_SENDOFF_SPRING"}


def environment(maps, ids, key):
    # ARM BattleEnvironment has 4 graphics pointers, palette and intro task.
    entry = ids["gBattleEnvironmentInfo"] + 64 * ids["BATTLE_ENVIRONMENT_" + key]
    pointers = read(maps.rom, "<6I", entry + 40)
    require(all(0x08000000 <= p < 0x09E00000 for p in pointers), (key, pointers))
    return read(maps.rom, "<96s", pointers[4])[0]


def reachable(cells, start, ice=()):
    queue = deque([start])
    paths = {start: []}
    while queue:
        x, y = queue.popleft()
        for dx, dy, key in DIRECTIONS:
            a, b = x + dx, y + dy
            if (a, b) not in cells:
                continue
            while (a, b) in ice and (a+dx, b+dy) in cells:
                a, b = a+dx, b+dy
            if (a, b) not in paths:
                paths[a, b] = paths[x, y] + [key]
                queue.append((a, b))
    return paths


def terrain(grid):
    return {(x, y) for y in range(grid[1]) for x in range(grid[0]) if not grid[2][y*grid[0]+x] & 0xC00}


def ice_audit(maps):
    upper = terrain(maps.grid(maps.ids[ICE1]))
    above = [w[:2] for w in maps.rows(ICE1)[1]]
    require(len(above) == 8, "B1F warp count")
    for mask in range(16):
        blocked = {point for i, rock in enumerate(BOULDERS) if not mask & 1 << i for point in (rock, above[4+i])}
        paths = reachable(upper - blocked, above[0])
        require(above[2] in paths, f"B2F ladder blocked for mask {mask}")
        for i, ((x, y), (a, b)) in enumerate(zip(BOULDERS, above[4:], strict=True)):
            if mask & 1 << i:
                continue
            distance = abs(a-x) + abs(b-y)
            dx, dy = (a-x)//distance, (b-y)//distance
            require((x-dx, y-dy) in paths and all((x+dx*j, y+dy*j) in paths for j in range(1, distance)),
                    f"Cannot push rock {i} for mask {mask}")
    grid = maps.grid(maps.ids[ICE2])
    cells = terrain(grid)
    ice = {p for p in cells if grid_tile(grid, p)[1] == 0x20}
    objects, exits, *_ = maps.rows(ICE2)
    balls = [obj[2:4] for obj in objects if obj[2:4] in cells]
    warps = [w[:2] for w in exits]
    require(set(STOPS) <= ice and len(warps) == 6 and len(balls) == 3, "B2F layout")
    for mask in range(128):
        walk = cells - {p for i, p in enumerate((*STOPS, *balls)) if mask & 1 << i}
        paths = reachable(walk, warps[0], ice)
        require((warps[1] in paths) == (mask & 15 == 15), f"Ice Path ladder mask {mask}")
        for p in set(paths) | {p for i, p in enumerate(warps[2:]) if not mask & 1 << i}:
            require(warps[0] in reachable(walk, p, ice), f"Trapped at {p}, mask {mask}")
    passed("Ice Path 16 upper and 128 lower states, exits from each open hole, four drops required")


def lift_audit(maps):
    cells = terrain(maps.grid(maps.ids[STEEL]))
    objects, exits, events, *_ = maps.rows(STEEL)
    pads = {p for pair in LIFTS for p in pair}
    require(pads <= cells and pads <= {e[:2] for e in events}, "Lift trigger missing")
    for actors in (set(), {o[2:4] for o in objects}):
        walk = cells - actors - pads
        pos = exits[0][:2]
        for i, (start, end) in enumerate(LIFTS):
            paths = reachable(walk | {start}, pos)
            accessible = {pad for pad in pads if pad in reachable(walk | {pad}, pos)}
            expected = {start} if not i else {start, pos}
            require(start in paths and (2, 3) not in paths and accessible == expected,
                    f"Bypass or broken lift {i}: {accessible}")
            pos = end
        require((2, 3) in reachable(walk, pos), "Disconnected leader platform")
    passed("Four Canalave lift platforms and leader approach")


def audit(receipt, ids, maps):
    world = receipt["conversion"]["m5_world"]
    measured = receipt["measured"]
    audit_budgets(receipt, [])
    sizes = {k: size for k, _, size, _ in _elf_symbols(maps.elf) if k in ("gTrainers", "gBattleEnvironmentInfo")}
    require(sizes == {"gTrainers": linked_trainer_count(ids)*3*52, "gBattleEnvironmentInfo": 35*64}, sizes)
    require(measured["save_block1_bytes"] == 14144 and measured["hzsv_v3_trainer_defeat_bits"] == 4096
            and HZSV_OFFSET == 0x3340 and ids["MAPSEC_NONE"] == 440, measured)
    require(topology(maps) == expected_topology(ids), "World topology and flag owners")
    lengths = names_and_landings(ids, maps)
    tables = encounters(maps, ids)
    headers = linked_header_names(maps)
    names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items()}
    counts = Counter()
    seen = set()
    peaks = (0, 0, 0)
    for packed, name in headers.items():
        if not (name.startswith(("Johto_", "Sinnoh_")) or name.endswith("_Frlg")):
            continue
        key = names[packed]
        section, weather, kind, flags, scene = read(maps.rom, "<H2xBBxBB", maps.header(key)+20)
        if CAVES.fullmatch(name):
            require(kind == 4, name + " cave")
            counts["caves"] += 1
        if name in WATER:
            require(kind in (3, 4) and (0, 1) in tables[packed], name + " water")
            seen.add(name)
        if (kind == 4 or name.startswith(LANDMARKS)) and key not in world.get("m166", {}).get("maps", {}):
            require(flags & 8 and section in lengths and lengths[section][0] <= 19, name + " banner")
            counts["banners"] += 1
        if name in DARK:
            require(flags & 32 and kind == 4, name + " Flash")
            seen.add(name)
        if name in WEATHER or name.startswith("Sinnoh_TurnbackCave_"):
            require(weather == ids["WEATHER_" + WEATHER.get(name, "FOG_HORIZONTAL")], name + " weather")
            counts["weather"] += 1
            seen.add(name)
        if name in LEAGUE:
            require(scene == ids["MAP_BATTLE_SCENE_" + LEAGUE[name]] != 0, name + " League")
            seen.add(name)
        if "_Gym" in name and name.startswith("Johto_") or "_GYM" in name and name.startswith("Sinnoh_"):
            require(scene == ids["MAP_BATTLE_SCENE_GYM"], name)
            counts[name.split("_")[0]] += 1
        for prefix, section_id in (("Sinnoh_DISTORTION_WORLD_", "DISTORTION_WORLD"), ("Sinnoh_SPEAR_PILLAR", "SPEAR_PILLAR")):
            if name.startswith(prefix):
                require(section == ids["MAPSEC_SINNOH_" + section_id], name)
                counts[section_id] += 1
        objects = maps.rows(key)[0]
        values = palette_count(maps.rom, ids, objects), viewport(list(linked_objects(objects, ids))), len(objects)
        require(all(v <= limit for v, limit in zip(values, (14, 16, 64))), (name, values))
        peaks = tuple(map(max, peaks, values))
    require(DARK | WATER | set(LEAGUE) | set(WEATHER) <= seen, ("Missing", (DARK | WATER | set(LEAGUE) | set(WEATHER)) - seen, counts))
    require((counts["Johto"], counts["Sinnoh"], counts["DISTORTION_WORLD"], counts["SPEAR_PILLAR"])
            == (11, 13, 9, 2) and counts["caves"] == 59 and counts["weather"] == 21, dict(counts))
    require(not read(maps.rom, "<B", maps.header("MAP_ROUTE2_HOUSE")+27)[0] & 8, "House popup")
    require(len({environment(maps, ids, key) for key in ("SNOW", "SPACE", "DISTORTION_WORLD", "CAVE", "WATER")})
            == 5, "Indistinguishable battle palettes")
    passed("Linked map headers", dict(counts), "9 water tables, 7 Flash, 10 League rooms", peaks)
    before_items(world, ICE1, maps.rows(ICE1)[0], ids)
    ice_audit(maps)
    lift_audit(maps)
    owners = [r["flag_id"] for region in BANKS for kind in ("visible", "hidden")
              for r in world[region+"_items"][kind] if 0x1000 <= r["flag_id"] < 0x14C0]
    require(len(set(owners)) == len(owners) == 794 and not set(owners) & reserved_flags(), "Flag collision")
    require(set(world["m165"]["flags"].values()) == set(FLAGS.values()), "Puzzle receipt mismatch")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    peak = max(sum(widths[c] for c in line) for key in ids if key.startswith("HorizonM165_")
               and key.endswith("Text") for line in dialogue_lines(script_text(maps.rom, ids[key])))
    require(peak == world["m165"]["max_px"] <= 208, peak)
    stock = read(maps.rom, f"<{len(SHOPS['Stones'].split())+1}H", ids["HorizonM163_StockStones"])
    require(ids["ITEM_PRISM_SCALE"] in stock and stock[-1] == 0, "Prism Scale")
    require(dialogue_bytes("trade an Abra") in script_text(maps.rom, ids["HorizonM164_MimeText"]), "Abra article")
    passed("Stones, an Abra, script widths", peak, "free flags", 1216-len(owners)-len(reserved_flags()), measured)


def abi(g):
    data = g.record()
    require(len(data) == 1024 and struct.unpack_from("<4sHH", data) == (b"HZSV", 3, 1024)
            and data[14:16] == b"\1\0" and len(RESERVED) == 66 and not any(data[i] for i in RESERVED), "HZSV v3")


def floor(g, room, water=False):
    grid = g.maps.grid(g.symbols[room])
    objects, warps, coords, signs, _ = g.maps.rows(room)
    busy = {row[2:4] for row in objects} | {r[:2] for r in warps+coords+signs}
    allowed = (16, 17, 18, 20, 21) if water else (0, 2, 8, 11)
    for y in range(2, grid[1]-1):
        for x in range(2, grid[0]-1):
            if all(p not in busy and not grid_tile(grid, p)[0] & 0xC00 and grid_tile(grid, p)[1] in allowed
                   for p in ((x, y), (x, y+1))):
                return x, y
    raise ValueError(room + " has no clear approach")


def banners(g, reset):
    reset()
    section = g.symbols["MAPSEC_JOHTO_ICE_PATH"]
    text, = read(g.maps.rom, "<I", g.symbols["gRegionMapEntries"] + 8*section + 4)
    _live_map_popup(g, ICE1, (15, 5), script_text(g.maps.rom, text), section)
    picture(g.shot, g.out, "ice-path-banner")
    g.arrived(ICE1)
    task = "Task_MapNamePopUpWindow"
    g.wait(lambda: g.task(task) is None, "banner close", 300)
    # Enter the next floor through the normal warp callback and watch the
    # whole transition, so even a short-lived duplicate fails this check.
    group, number = divmod(g.symbols[ICE2], 256)
    g.start_fixture(struct.pack("<BBBBhhB", WARP, group, number, 0xFF, 26, 6, WAITSTATE))
    for _ in range(420):
        g.gba.step()
        require(g.task(task) is None, "Duplicate banner on an internal staircase")
    require(g.map_is(ICE2) and g.field_control(), "B2F arrival")
    passed("Ice Path first-entry popup pixels and VRAM, no internal repeat")


def visibility(g, reset):
    names = {p: n for n, p in parse_all_elf_map_symbols(g.maps.elf).items()}
    targets = {names[p]: name not in DARK for p, name in linked_header_names(g.maps).items()
               if name in DARK or name.startswith("Sinnoh_") and
               read(g.maps.rom, "<B", g.maps.header(names[p])+24)[0] in
               (g.symbols["WEATHER_FOG_HORIZONTAL"], g.symbols["WEATHER_FOG_DIAGONAL"])}
    require(sum(targets.values()) == 13 and len(targets) - sum(targets.values()) == 7, targets)
    for room, fog in targets.items():
        reset()
        _set_hzsv_badges(g, [1, 1, 2, 7])
        _set_hzsv_field_actions(g, (1 << 10) | (1 << 4))
        point = floor(g, room)
        g.place(room, *point)
        if room == "MAP_SINNOH_TURNBACK_CAVE_PILLAR1":
            step(g, DOWN, (point[0], point[1]+1))
            g.visible_actor(FOLLOWER, point)
        g.gba.step(120)
        def level():
            if fog:
                return g.read("gWeather", 8, 528)
            return g.gba.read(g.blocks()[0]+0x30, 1)[0]
        before = level()
        require(before in (g.symbols["WEATHER_FOG_HORIZONTAL"], g.symbols["WEATHER_FOG_DIAGONAL"])
                if fog else before == 7, (room, before))
        g.gba.press(A)
        g.wait(lambda: level() == int(not fog), room + " illuminate", 2400, A)
        g.settle(room, 2400)
        require(level() == int(not fog), "Lighting reverted")
        passed(room, "Defog" if fog else "Flash", before, level())


def follower(g, reset):
    reset()
    lead(g, "STEELIX")
    g.place(ICE1, 15, 5, RIGHT)
    g.gba.press(RIGHT, 5)
    g.gba.step(45)
    g.visible_actor(FOLLOWER, (15, 5))
    g.place("MAP_ROUTE2_HOUSE", *floor(g, "MAP_ROUTE2_HOUSE"))
    require(g.object_tile(FOLLOWER) is None, "Large follower in house")
    passed("Steelix visible in Ice Path and suppressed indoors")


def battles(g, reset):
    ids = g.symbols
    for name, key in (("JOHTO_ICE_PATH_B1F", "CAVE"), ("SINNOH_OREBURGH_GATE_B1F", "WATER"),
                      ("SINNOH_ROUTE_217", "SNOW"), ("SINNOH_DISTORTION_WORLD_1F", "DISTORTION_WORLD"),
                      ("SINNOH_SPEAR_PILLAR", "SPACE"), ("JOHTO_AZALEA_TOWN_GYM", "GYM"),
                      ("SINNOH_CANALAVE_CITY_GYM", "GYM"), ("SINNOH_POKEMON_LEAGUE_AARON_ROOM", "SIDNEY")):
        reset()
        room = "MAP_" + name
        g.place(room, *floor(g, room, key == "WATER"))
        if key == "WATER":
            require(g.field_state()["mode"] & 8, "Surf")
        g.start_fixture(struct.pack("<BHBH5xB", ids["SCR_OP_SETWILDBATTLE"], 41, 5, 0, ids["SCR_OP_DOWILDBATTLE"]))
        g.wait(lambda: g.callback("CB2_InitBattle"), room + " battle", 1200, A)
        expected = environment(g.maps, ids, key)
        g.wait(lambda: g.gba.read(ids["gPlttBufferUnfaded"]+64, 96) == expected, room + " palette", 1200)
        if key not in ("GYM", "SIDNEY"):
            require(g.read("gBattleEnvironment", 8) == ids["BATTLE_ENVIRONMENT_"+key], room)
        g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in ids["battle_action_handlers"],
               room + " action menu", 3600, A)
        picture(g.shot, g.out, "battle-" + name)
        passed("Battle", name, key)


def step(g, button, point=None):
    start = g.tile()
    g.gba.step(1, button)
    g.gba.step(18)
    if g.tile() == start and g.field_control():
        g.gba.press(button, 3)
    g.gba.step(36)
    g.wait(lambda: g.field_control() and g.field_state()["settled"], f"step to {point}", 900)
    if point is not None:
        require(g.tile() == point, f"Expected {point}, got {g.tile()}")


def clear_sight(g, room):
    for obj in g.maps.rows(room)[0]:
        if obj[7] == 1:
            raw = read(g.maps.rom, "<6s", obj[-2])[0]
            require(raw[0] == g.symbols["SCR_OP_TRAINERBATTLE"], (room, obj))
            g.run_fixture(struct.pack("<BH", g.symbols["SCR_OP_SETTRAINERFLAG"], struct.unpack_from("<H", raw, 3)[0]))


def hearthome(g, reset):
    reset()
    rooms = [HEARTH + n for n in ("ENTRANCE_ROOM", "TRAINER_ROOM_1", "TRAINER_ROOM_2", "LEADER_ROOM")]
    g.place(rooms[0], 5, 6, UP)
    for i, name in enumerate(rooms[:-1]):
        clear_sight(g, name)
        g.walk((5, 6))
        g.face_for_step(UP)
        pads = [(x, 2) for x in (3, 5, 7)]
        require(all(g.map_entry(p) == 0x322B for p in pads), "Premature blue symbol")
        picture(g.shot, g.out, f"lamp-{i}-before")
        g.gba.press(A)
        g.settle(name)
        picture(g.shot, g.out, f"lamp-{i}-after")
        forward = g.maps.rows(name)[1][1][:2]
        require([p for p in pads if g.map_entry(p) == 0x322A] == [forward], name + " blue pad")
        g.walk((4, 6))
        g.walk((4, 4))
        g.walk((forward[0], 3))
        g.cross(UP, rooms[i+1])
        passed("Lamp", i, forward, "to", rooms[i+1])
    require(g.object_tile(1) == (5, 3), "Fantina absent")


def canalave(g, reset):
    reset()
    g.place(STEEL, 17, 21)
    clear_sight(g, STEEL)
    for source, target in (*LIFTS, *((end, start) for start, end in reversed(LIFTS))):
        x, y = source
        if g.tile() == source:
            g.walk((x+1, y))
        occupied = {g.object_tile(i) for i in range(1, 9)}
        pads = {p for pair in LIFTS for p in pair}
        cells = {(u, v) for u in range(20) for v in range(2, 23)
                 if not g.map_entry((u, v)) & 0xC00 and (u, v) not in pads | occupied}
        path = reachable(cells | {source}, g.tile()).get(source)
        require(path, f"Unreachable lift {source} from {g.tile()}")
        for key in path[:-1]:
            step(g, key)
        step(g, path[-1], target)
        require(g.field_state()["object_position"] == target and g.field_state()["elevation"] == 3, "Lift landing")
        picture(g.shot, g.out, f"lift-{x}-{y}")
        passed("Steel lift", source, target)
        if target == (3, 3):
            g.walk((2, 3))
            require(g.object_tile(1) == (2, 2), "Byron absent")
    g.walk((17, 21))
    passed("Byron and return to exit")


def vermilion(g, reset):
    reset()
    g.place(SURGE, 5, 16)
    clear_sight(g, SURGE)
    def can(n):
        pos = (1 + 2*((n-1) % 5), 11 + 2*((n-1)//5))
        g.walk(pos)
        g.face_for_step(UP)
        g.gba.press(A)
        g.settle("bin " + str(n))
    def first():
        can(1)
        n = g.save_variable(0x400C)
        require(1 <= n <= 15, f"First switch {n}")
        if n != 1:
            can(n)
        second = g.save_variable(0x400D)
        a, b = divmod(n-1, 5), divmod(second-1, 5)
        require(1 <= second <= 15 and sum(abs(x-y) for x, y in zip(a, b)) == 1, (n, second))
        return n, second
    def closed():
        return sum(bool(g.map_entry((x, y)) & 0xC00) for x in (4, 5, 6) for y in (6, 7))
    n, second = first()
    can(next(i for i in range(1, 16) if i not in (n, second)))
    require(closed() == 6 and not g.save_variable(0x400C) and not g.save_variable(0x400D), "No reset")
    n, second = first()
    can(second)
    require(not closed() and g.flag(KANTO, 212), "Locks")
    g.place(SURGE, 5, 16)
    require(not closed(), "Relocked")
    reset()
    g.grant_campaign_badges(KANTO, 3)
    g.place(SURGE, 5, 16)
    require(not closed() and g.flag(KANTO, 212), "Badge rescue")
    passed("Surge wrong reset, adjacent pair", n, second, "reload and Thunder Badge")


def ice(g, reset):
    reset()
    train(g)
    holes = [w[:2] for w in g.maps.rows(ICE1)[1][4:]]
    # An undropped rock resets on a fresh entry.
    g.place(ICE1, 20, 6, LEFT, variables=((0x4021, 2000),))
    set_flags(g, [0x889], True)
    g.gba.step(12, LEFT)
    g.gba.step(70)
    require(g.object_tile(6) == (18, 6), "Partial Strength push")
    g.place(ICE2, 26, 6)
    require(not any(g.map_entry(p) & 0xC00 for p in STOPS), "False stopper on partial push")
    for i, ((x, y), (a, b)) in enumerate(zip(BOULDERS, holes, strict=True)):
        dx, dy, key = next((dx, dy, k) for dx, dy, k in DIRECTIONS if dx*(a-x)+dy*(b-y) > 0)
        g.place(ICE1, x-dx, y-dy, key)
        g.run_fixture(struct.pack("<BHH", g.symbols["SCR_OP_SETVAR"], 0x4021, 2000))
        set_flags(g, [0x889], True)
        require(g.object_tile(i+4) == (x, y), "B1F rock missing")
        for j in range(abs(x-a)+abs(y-b)):
            if j:
                step(g, key, (x + (j-1)*dx, y + (j-1)*dy))
            g.gba.step(12, key)
            g.gba.step(70)
        require(g.object_tile(i+4) is None and event_flag(g, FLAGS[f"Boulder{i}"])
                and event_flag(g, FLAGS[f"Drop{i}"]), f"Rock {i} stopped at {g.object_tile(i+4)}")
        g.place(ICE2, 26, 6)
        require([p for p in STOPS if g.map_entry(p) & 0xC00] == list(STOPS[:i+1]), "Wrong stopper")
        passed("Strength", (x, y), "hole", (a, b), "stopper", STOPS[i])
    # Ride the solved slide course with all three item balls still present.
    g.run_fixture(struct.pack("<BHH", g.symbols["SCR_OP_SETVAR"], 0x4021, 2000))
    for key, landing in zip((DOWN, LEFT, LEFT, LEFT, LEFT, DOWN, LEFT, UP, RIGHT, DOWN, DOWN),
                            ((26, 7), (25, 7), (24, 7), (23, 7), (19, 7), (19, 17), (13, 17),
                             (13, 13), (15, 13), (15, 14), (15, 15)), strict=True):
        step(g, key)
        g.gba.step(160)
        require(g.tile() == landing, f"Slide landed at {g.tile()} instead of {landing}")
    g.cross(RIGHT, "MAP_JOHTO_ICE_PATH_B3F")
    passed("B2F four stoppers to center ladder and B3F")
    g.place(ICE1, 9, 20)
    require(all(g.map_entry(p) & 1023 == 0x281 for p in holes), "Holes reopened")


def cycling(g, reset):
    for gate, pos, key, dest in (
        ("ROUTE16_NORTH_ENTRANCE_1F", (1, 12), LEFT, "ROUTE16"),
        ("ROUTE18_EAST_ENTRANCE_1F", (1, 6), LEFT, "ROUTE18"),
        ("SINNOH_ROUTE_206_CYCLING_ROAD_NORTH_GATE", (4, 9), DOWN, "SINNOH_ROUTE_206"),
        ("SINNOH_ROUTE_206_CYCLING_ROAD_SOUTH_GATE", (4, 2), UP, "SINNOH_ROUTE_206"),
    ):
        for bike, mode in ((None, 1), ("MACH_BIKE", 2), ("ACRO_BIKE", 4)):
            reset()
            if bike:
                add_item(g, bike)
            g.place("MAP_" + gate, *pos, key)
            g.gba.step(32, key)
            if not bike:
                g.wait(lambda: g.literal_message_is("HorizonM165_BikeText"), "Bike guard " + gate, 600)
                g.settle(gate)
                require(g.map_is("MAP_" + gate), gate + " bypass")
            else:
                g.arrived("MAP_" + dest)
                require(g.field_state()["mode"] == mode and event_flag(g, 0x88B), (gate, bike, g.field_state()))
        passed(gate, "no bike, Mach Bike and Acro Bike")


def johto(g, reset):
    reset()
    tunnel = "MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL"
    switches = "MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_SWITCHES"
    g.place(tunnel, 12, 11, UP)
    g.gba.step(14, UP)
    g.wait(lambda: g.literal_message_is("HorizonM165_LockedText"), "locked basement", 500)
    g.settle("locked basement")
    require(g.map_is(tunnel), "Key bypass")
    g.place("MAP_JOHTO_RADIO_TOWER_1F", 9, 8, DOWN)
    g.gba.step(12, DOWN)
    g.wait(lambda: event_flag(g, FLAGS["BasementKey"]), "key", 500)
    g.settle("key")
    g.place(tunnel, 12, 11, UP)
    g.gba.step(14, UP)
    g.arrived(switches)
    require(all(g.map_entry((x, 12)) & 0xC00 for x in (30, 31)), "Premature shutter")
    clear_sight(g, switches)
    for i, x in enumerate((5, 22, 13, 5)):
        g.walk((x, 2))
        g.face_for_step(UP)
        g.gba.press(A)
        g.settle("switch")
        require(g.save_variable(0x400C) == i, f"Switch {x} order")
    require(event_flag(g, FLAGS["Shutter"]) and not any(g.map_entry((x, 12)) & 0xC00 for x in (30, 31)),
            "Shutter blocked")
    g.through("MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_STORAGE")
    passed("Basement Key, wrong switch reset, three correct switches and warehouse")

    reset()
    room = "MAP_JOHTO_ROCKET_HQ_B1F"
    g.place(room, 46, 3, LEFT)
    g.gba.step(12, LEFT)
    g.wait(lambda: event_flag(g, FLAGS["Alarm1"]), "Persian alarm", 600)
    g.wait(lambda: g.tile() == (48, 3) and g.field_control(), "guard escort", 1800, A)
    g.gba.step(30)
    g.place(room, 31, 12, UP)
    g.gba.press(A)
    g.settle("cameras off")
    require(event_flag(g, FLAGS["Cameras"]), "Console")
    g.place(room, 46, 8, LEFT)
    step(g, LEFT, (45, 8))
    require(not event_flag(g, FLAGS["Alarm0"]), "Active after disarm")
    passed("Persian alarm, guard escort, camera cutoff")

    for name, x, ys in (("AZALEA_TOWN", 11, (38, 22)), ("BLACKTHORN_CITY", 20, (47, 11))):
        reset()
        room = "MAP_JOHTO_" + name + "_GYM"
        for y in ys:
            g.place(room, x, y+1, UP)
            require(g.map_entry((x, y)) & 0xC00, "Gap already bridged")
            g.gba.press(A)
            g.settle("bridge")
            require(not g.map_entry((x, y)) & 0xC00, "Bridge locked")
            step(g, UP, (x, y))
        g.place(room, x, ys[0]+1)
        require(not any(g.map_entry((x, y)) & 0xC00 for y in ys), "Bridge reload")
        passed(name, "two working bridges and reload")


def mahogany(g, reset):
    reset()
    room = "MAP_JOHTO_MAHOGANY_TOWN_GYM"
    start, pryce = (12, 27), (12, 5)
    grid = g.maps.grid(g.symbols[room])
    objects, exits, *_ = g.maps.rows(room)
    cells = terrain(grid) - {o[2:4] for o in objects} - {w[:2] for w in exits}
    ice = {p for p in cells if grid_tile(grid, p)[1] == 0x20}
    g.place(room, *start)
    clear_sight(g, room)
    for goal in (pryce, start):
        path = reachable(cells, g.tile(), ice)[goal]
        slides = 0
        for button in path:
            x, y = g.tile()
            step(g, button)
            g.gba.step(120)
            u, v = g.tile()
            slides += abs(x-u) + abs(y-v) > 1
        require(slides and g.tile() == goal, f"Mahogany slide to {goal} failed at {g.tile()}")
        passed("Mahogany ice course", goal, slides, "slides")


def polish(g, reset):
    reset()
    block1, block2 = g.blocks()
    code = g.gba.read32(g.gba.core, block2+0x44)
    g.write(block1+0x490, struct.pack("<I", code ^ 100000))
    room, lid, shop, stand = next(row for row in sellers() if row[2] == "Stones")
    talk(g, room, lid, stand)
    buy(g, "HorizonM163_StockStones", SHOPS[shop].split(), "PRISM_SCALE")
    passed("Bought Prism Scale", room)
    reset()
    speak(g, "Mime")
    message(g, "Mime")
    require(dialogue_bytes("trade an Abra") in g.gba.read(g.symbols["gStringVar4"], 160), "Trade article")
    g.yes("decline trade", accept=False, advance=True)
    g.settle("no trade")
    passed("Route 2 an Abra")
    reset()
    add_item(g, "HELIX_FOSSIL")
    add_item(g, "DOME_FOSSIL")
    speak(g, "Pewter")
    message(g, "ReviveHelix")
    g.yes("skip Helix", accept=False, advance=True)
    message(g, "ReviveDome")
    g.yes("Dome", advance=True)
    g.settle("revival")
    check_mon(g, g.party(1), "Kabuto", 20)
    require(count(g, "ITEM_HELIX_FOSSIL") == 1 and not count(g, "ITEM_DOME_FOSSIL"), "Wrong fossil")
    passed("Declined Helix, revived Dome")
    add_item(g, "DOME_FOSSIL")
    speak(g, "Oreburgh")
    for fossil in ("Helix", "Dome"):
        message(g, "Revive"+fossil)
        g.yes(fossil, accept=False, advance=True)
    g.settle("all fossils declined")
    require(all(count(g, "ITEM_"+key+"_FOSSIL") == 1 for key in ("HELIX", "DOME")), "Refused fossil removed")
    passed("Declining all fossils preserves both")
    for region, (_, _, names) in enumerate(LABS):
        reset()
        g.campaign_flag(region, 229, True)
        g.campaign_flag(region, 230, False)
        g.grant_campaign_badges(region, 8)
        if region in (JOHTO, KANTO):
            g.campaign_flag(JOHTO, 212, True)
        elif region == SINNOH:
            g.campaign_flag(SINNOH, 203, True)
        else:
            g.run_fixture(struct.pack("<BHH", g.symbols["SCR_OP_SETVAR"], 0x4085, 7))
            set_flags(g, [GAME_CLEAR], True)
        speak(g, f"Lab{region}")
        for name in names[1:]:
            message(g, name)
            g.yes(name, accept=False, advance=True)
        g.wait(lambda: g.task("Task_DrawFieldMessage") is not None and not any(
            g.literal_message_is("HorizonM164_"+n+"Text") for n in names), "Professor dialogue", 2400)
        require(not any(event_flag(g, GIFTS[n]) for n in names), "Refusal consumed gift")
        passed("Lab", region, "both declined, normal dialogue")
    reset()
    fill(g, "ITEMS", "ITEM_POTION")
    speak(g, "Helix")
    message(g, "Helix")
    message(g, "BagFull")
    boxes = 1
    previous = True
    for frame in range(1800):
        if g.field_control():
            break
        showing = g.task("Task_DrawFieldMessage") is not None
        if showing and not previous:
            boxes += 1
        previous = showing
        g.gba.step(keys=A if frame % 12 < 2 else 0)
    require(boxes == 1, "Second refusal box")
    require(g.field_control() and not event_flag(g, GIFTS["Helix"]), "Full Bag")
    passed("Single full-Bag notice and no flag")


def legacy(rom, ids, maps, out, previous):
    old, _, prior, original = load_bundle(previous)
    require("HorizonM164_Wayward" in prior and "HorizonM165_Ice0" not in prior, "Expected M16.4")
    for room, stand in ((ICE1, (10, 9, DOWN)), (SURGE, (5, 16, UP)),
                        ("MAP_JOHTO_DARK_CAVE_SOUTH_SIDE", (10, 4, RIGHT))):
        with cartridge(old, symbols(old) | prior, out, "old-"+room, Game) as (g, _, private):
            g.maps = original
            g.begin(KANTO)
            g.place(room, *stand)
            flash = save(g, private)
        with cartridge(rom, ids, out, "new-"+room, Game, flash=flash) as (g, _, _):
            g.maps = maps
            Restart.continue_game(g)
            g.gba.step(60)
            abi(g)
            require(g.map_is(room) and g.tile() == stand[:2] and g.field_control(), room + " Continue")
            if room == ICE1:
                require(g.object_tile(4) == BOULDERS[0], "Cold boulder restore")
            if "DARK_CAVE" in room:
                require(g.gba.read(g.blocks()[0]+0x30, 1)[0] > 1, "Old dark cave remained unlit at level zero")
            passed("M16.4 cold Continue", room)


CASES = (banners, visibility, follower, battles, hearthome, canalave, vermilion, ice, cycling, johto, mahogany, polish)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path, help="M16.4 cartridge for cold Continue")
    parser.add_argument("--case", choices=["audit", "legacy", *(fn.__name__ for fn in CASES)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    if args.case in (None, "audit"):
        audit(receipt, ids, maps)
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    if args.case == "legacy" and not args.previous:
        parser.error("--case legacy requires --previous")
    if args.previous and args.case in (None, "legacy"):
        legacy(rom, ids, maps, args.out, args.previous)
    if args.case == "legacy":
        return
    with cartridge(rom, ids, args.out, "m165", Game) as (g, shot, _):
        g.shot, g.out = shot, args.out
        g.maps = maps
        g.world = receipt["conversion"]["m5_world"]
        g.begin(KANTO)
        _set_hzsv_badges(g, [0]*4)
        abi(g)
        reset = checkpoint(g)
        for fn in CASES:
            if args.case in (None, fn.__name__):
                fn(g, reset)


if __name__ == "__main__":
    main()
