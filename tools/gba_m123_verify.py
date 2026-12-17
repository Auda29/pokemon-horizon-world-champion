#!/usr/bin/env python3
"""Verify M5 field objects, two-way Rock Climb and legacy player overlaps."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace

from ds_to_gba.field_obstacles_m5 import CUT, POOL, PUSH, SMASH, peak
from ds_to_gba.rock_climb_m5 import RUNS, course
from ds_to_gba.sinnoh_reach_m5 import TravelGraph, grid_tile, neighbors
from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import live_object, open_game, require
from gba_m9_verify import ARTIFACTS, LEGACY_10, LEGACY_11, RELEASE_SHA, ROOT, event_flag, latest_bundle, load_bundle, travel
from gba_m56_playtest import _set_hzsv_badges, _set_hzsv_field_actions
from gba_m83_verify import continue_overlap_save, write_overlap_save
from gba_m84_verify import clear_ordinary
from gba_m85_verify import clear_sinnoh, palette_count
from gba_m86_verify import cartridge
from gba_m121_verify import Game, WELL
from gba_save_restart_test import Game as SaveGame

CITY = "MAP_SINNOH_ETERNA_CITY"
ORE = "MAP_SINNOH_OREBURGH_GATE_1F"
ILEX = "MAP_JOHTO_ILEX_FOREST"
SEA = "MAP_JOHTO_ROUTE41"
GYM = "MAP_JOHTO_CIANWOOD_CITY_GYM"


def terrain(maps, name):
    grid = maps.grid(maps.ids[name])
    return SimpleNamespace(tiles={(x, y): grid_tile(grid, (x, y)) for x in range(grid[0]) for y in range(grid[1])},
                           warp_points={row[:2] for row in maps.rows(name)[1]})


def viewport(tiles, points):
    """Include the previous camera because spawning precedes despawning."""
    windows = {}
    for (x, y), (cell, _) in tiles.items():
        if cell & 0xC00:
            continue
        windows[x, y] = {i for i, (a, b) in enumerate(points)
                         if -9 <= a-x <= 10 and -7 <= b-y <= 9}
    return max(len(visible | windows.get(p, set())) for stand, visible in windows.items()
               for p in neighbors(stand))


def check_donors(maps, ids):
    """Compare final linked scripts and coordinates with the pinned map archive."""
    from ds_to_gba import sinnoh_morti_m5 as morti
    from ds_to_gba.field_obstacles_m5 import REPAIR

    paths = {n: f"data/maps/{morti.SINNOH_MORTI_MAPS[n]}/map.json" for n in REPAIR}
    actions = {ids[action]: action for action in (CUT, SMASH, PUSH)}
    with tempfile.TemporaryDirectory() as work:
        source = morti.extract_morti_archive(morti._locate_morti_donor_repo(ROOT), morti.MORTI_COMMIT,
                                             Path(work), sorted(paths.values()))
        for name, path in paths.items():
            events = json.loads((source / path).read_text())["object_events"]
            expected = Counter((o["script"], o["x"], o["y"]) for o in events if o["script"] in actions.values())
            rows = maps.rows("MAP_SINNOH_"+name)[0]
            actual = Counter((actions[o[-2]], *o[2:4]) for o in rows if o[-2] in actions)
            require(actual == expected, f"{name} donor delta {actual-expected}, missing {expected-actual}")
    for room, points in (("ROOM1", {(28, 8), (25, 7), (6, 12)}), ("ROOM2_WEST", {(32, 77)})):
        rows = maps.rows("MAP_SINNOH_STARK_MOUNTAIN_"+room)[0]
        require(points <= {o[2:4] for o in rows if o[-2] in actions}, room+" Stark choke points")
    for i, x in enumerate((8, 12, 16)):
        rock = maps.rows(f"MAP_SINNOH_DISTORTION_WORLD_B{i+3}F")[0][0]
        require(rock[2:4] == (x, 14) and rock[-2:] == (ids[f"HorizonSinnoh_Boulder{i}"], 0x4E5+i),
                "Distortion World boulder changed")
    demo = maps.rows("MAP_SINNOH_OREBURGH_MINE_B2F")[0][7]
    require(demo[-2:] == (ids["HorizonSinnoh_RoarkDemoRock"], 0x4E8), "Roark demonstration changed")
    print("PASS", len(paths), "Morti maps plus protected story obstacles", flush=True)


def audit(maps, ids, world, previous):
    from gba_m83_verify import before_items
    counts = Counter()
    check_donors(maps, ids)
    fields = world["field_obstacles"]
    regions = [world[key] for key in ("johto_parity", "sinnoh_parity")]
    revisions = {(a["map"], a["local_id"]): a for parity in regions for a in parity["actors"]}
    holes = {tuple(key) for parity in regions for key in parity["retired"]}
    relocations = {(a["map"], a["local_id"]): a for a in world["sinnoh_parity"]["moved"]}
    for name, changes in fields.items():
        objects, warps, coords, signs, _ = maps.rows(name)
        active = objects
        points = [o[2:4] for o in active if o[2:4] != (-128, -128)]
        objects = before_items(world, name, active, ids)
        limit = 12 if "TURNBACK_CAVE" in name else 14
        released = changes["prefix"] + sum(o["old"] is None for o in changes["objects"])
        require(all((name, o[0]) in revisions for o in objects[released:]), name+" unknown append")
        require(peak(points) <= limit and changes["peak"] <= limit and palette_count(maps.rom, ids, active) <= 14,
                name+" viewport/palette overflow")
        grid = maps.grid(maps.ids[name])
        if len(points) > limit:
            require(viewport(terrain(maps, name).tiles, points) <= limit, name+" camera step overflow")
        before = previous.rows(name)[0] if previous else []
        if not any((name, o[0]) in revisions or (name, o[0]) in holes for o in objects):
            require(peak([o[2:4] for o in objects]) == changes["peak"], name+" changed viewport")
        if previous:
            require(len(before) == changes["prefix"], name+" prefix changed")
            baseline = [before[i][2:4] if (name, o[0]) in relocations or (name, o[0]) in revisions or (name, o[0]) in holes else o[2:4]
                        for i, o in enumerate(objects[:released])]
            require(peak(baseline) == changes["peak"], name+" changed released viewport")
            for old, new in zip(before, objects):
                key = name, old[0]
                if key in revisions:
                    a = revisions[key]
                    require(not old[-1] and not new[-1] and new[0] == old[0] and new[-2] == ids[a["script"]],
                            name+" unverified regional revision")
                elif key in relocations:
                    a = relocations[key]
                    require(old[:2] == new[:2] and old[4:9] == new[4:9] and old[-1] == new[-1]
                            and new[2:4] == (a["x"], a["y"]) and new[-2] == ids[a["script"]], name+" relocation")
                elif key in holes:
                    require(not old[-1] and new[2:4] == (-128, -128) and not any(new[6:]), name+" retired actor")
                else:
                    require(old[:2] == new[:2] and old[7:9] == new[7:9], name+" changed local ID or role")
                if old[-1] >= 32:
                    require(old[-1] == new[-1], name+" persistent flag changed")
        for entry in changes["objects"]:
            lid = entry["local_id"]
            row = objects[lid-1]
            xy = row[2:4]
            require((row[0], xy, row[4], row[-2]) ==
                    (lid, (entry["x"], entry["y"]), entry["elevation"], ids[entry["script"]]), name+" field actor")
            require(points.count(xy) == 1 and all(r[:2] != xy for r in warps+coords+signs)
                    and not grid_tile(grid, xy)[0] & 0xC00, f"{name} overlap at {xy}")
            if entry["old"] is None:
                require(lid > changes["prefix"], name+" insertion")
                counts["appended"] += 1
            if row[-2] in (ids[CUT], ids[SMASH], ids[POOL], ids["HorizonM4_CutTree"]):
                require(0 < row[-1] < 32 and sum(o[-1] == row[-1] for o in objects) == 1, name+" temp flag")
            if row[-2] == ids[PUSH]:
                require(row[-1] == 0, name+" pushable consumes a flag")
            counts["changed"] += 1
    require(all(o[-1] == 0x10+i for i, o in enumerate(maps.rows(CITY)[0][7:11])), "Eterna flags")
    require(len(fields) == 52 and counts == {"changed": 248, "appended": 116}, str(counts))
    require([o[2:4] for o in maps.rows(CITY)[0][7:11]] == [(15, 8), (16, 8), (17, 8), (24, 3)],
            "Eterna Cut barrier")
    for name, start, target in ((CITY, (16, 9), (16, 6)), (ORE, (3, 19), (6, 18))):
        floor = terrain(maps, name)
        blocked = {o[2:4] for o in maps.rows(name)[0]}
        reach = TravelGraph(floor, blocked, False).reached(start)
        if name == CITY:
            require(target not in reach and (22, 44) in reach and neighbors((13, 48)) & reach
                    and target in TravelGraph(floor, blocked-{(16, 8)}, False).reached(start), "Cut bypass or gym lock")
        else:
            require(neighbors(target) & reach, "Rock Smash giver behind rock")
    require(maps.rows("MAP_SINNOH_TURNBACK_CAVE_ROOM2")[0][0][-1] == 0x3019, "Max Revive moved")
    require(maps.rows("MAP_JOHTO_ROUTE40")[0][2][-1] == 0x2A9, "Pearl moved")
    expected = {(19, 25), (17, 25), (12, 24)}
    require({o[2:4] for o in maps.rows("MAP_SINNOH_OREBURGH_MINE_B2F")[0]
             if o[1] == ids["OBJ_EVENT_GFX_BREAKABLE_ROCK"]} == expected, "Mine demo rock")
    runs = world["rock_climb"]["runs"]
    require(len(runs) == sum(map(len, RUNS.values())) == 49, "Missing climb")
    placed = set()
    for r in runs:
        name = r["map"]
        grid = maps.grid(maps.ids[name])
        cells = course(r["run"])
        objects, warps, _, signs, _ = maps.rows(name)
        occupied = {o[2:4] for o in objects} | {o[:2] for o in warps} | {o[:2] for o in signs if o[2] == 7}
        require(occupied.isdisjoint(cells), name+" blocked face")
        for i, p in enumerate(cells):
            block, behavior = grid_tile(grid, p)
            old = r["original"][i]
            if i in (0, len(cells)-1):
                require(old == block and not block & 0xC00 and block >> 12 not in (1, 15), name+" landing")
            else:
                require(behavior == 0xEF and block == (old & 0xFC00 | r["metatile"]) and old & 0xC00,
                        name+" cliff collision")
                placed.add((name, p))
    sinnoh_maps = [n for n in maps.ids if n.startswith("MAP_SINNOH_")]
    require(len(sinnoh_maps) == 411, "Incomplete Sinnoh roster")
    actual = {(n, (i % grid[0], i // grid[0])) for n in sinnoh_maps
              for grid in [maps.grid(maps.ids[n])] for behaviors in [grid[3]+grid[4]]
              for i, cell in enumerate(grid[2]) if behaviors[cell & 1023] == 0xEF}
    require(placed == actual, "Unregistered climb terrain")
    counts.update(climb_cells=len(placed), runs=len(runs), maps=len(fields))
    print("PASS linked field inventory", dict(counts), flush=True)
    return counts


def record(g, label):
    g.results.append(dict(case=label, map=g.map_id, position=g.tile()))
    print("PASS", label, flush=True)


def actors(g):
    g.begin(KANTO)
    train(g)
    for name, data in g.world["field_obstacles"].items():
        floor = terrain(g.maps, name)
        taken = {o[2:4] for o in g.maps.rows(name)[0]} | floor.warp_points
        pending = {e["local_id"]: (e["x"], e["y"]) for e in data["objects"]}
        while pending:
            x, y = next(iter(pending.values()))
            stands = [p for p, (v, b) in floor.tiles.items() if not v & 0xC00 and v >> 12 not in (1, 15)
                      and p not in taken and abs(p[0]-x) <= 7 and abs(p[1]-y) <= 6]
            require(stands, f"No dry spawn probe for {name} {x,y}")
            stand = min(stands, key=lambda p: abs(p[0]-x)+abs(p[1]-y))
            g.place(name, *stand)
            for lid, (i, j) in list(pending.items()):
                if abs(i-stand[0]) > 7 or abs(j-stand[1]) > 6:
                    continue
                require(g.object_tile(lid) == (i, j), f"{name} missing {lid} at {i,j}, got {g.object_tile(lid)}")
                del pending[lid]
        if "TURNBACK_CAVE" in name:
            g.place(name, 12, 11)
            events = g.gba.read(g.symbols["gObjectEvents"], 16*36)
            live = {events[i+8] for i in range(0, len(events), 36) if events[i] & 1}
            expected = {o[0] for o in g.maps.rows(name)[0]}
            require(expected <= live and len(live-{254, 255}) <= 12, name+" truncated center viewport")
        record(g, f"{name} {len(data['objects'])} live actors")


def climb(g):
    g.begin(KANTO)
    train(g)
    g.place("MAP_SINNOH_ROUTE_216", 35, 24, UP)
    clear_sinnoh(g)
    for badge, tool in ((0, 512), (64, 0)):
        _set_hzsv_badges(g, [0, 0, 0, badge])
        _set_hzsv_field_actions(g, tool)
        g.place("MAP_SINNOH_ROUTE_216", 35, 24, UP)
        g.gba.press(A)
        g.wait(lambda: g.task("Task_DrawFieldMessage") is not None, "climb denial", 600)
        require(g.task("Task_HandleYesNoInput") is None, "Unauthorized climb offered")
        g.settle("climb denial", 2400)
        require(g.tile() == (35, 24), "Unauthorized climb")
        record(g, "blocked without " + ("Icicle" if tool else "Rock Climb"))
    _set_hzsv_badges(g, [0, 0, 0, 64])
    _set_hzsv_field_actions(g, 512)
    samples = {"gTileset_SinnohMortiSnowpoint": "MAP_SINNOH_ROUTE_216",
               "gTileset_SinnohMortiLavaridge": "MAP_SINNOH_STARK_MOUNTAIN",
               "gTileset_SinnohMortiCave": "MAP_SINNOH_VICTORY_ROAD_1F"}
    captured = set()
    for r in g.world["rock_climb"]["runs"]:
        name = r["map"]
        x, y, a, b = r["run"]
        forward, back = (UP, DOWN) if x == a else (LEFT, RIGHT)
        g.place(name, a, b, forward, variables=((0x4021, 5000),))
        # Sample each bank, preferring the long Victory Road and snow runs.
        if r["tileset"] not in captured and samples.get(r["tileset"], name) == name:
            captured.add(r["tileset"])
            g.snap(name)
        for key, goal in ((forward, (x, y)), (back, (a, b))):
            g.face_for_step(key)
            g.gba.press(A)
            g.yes(f"{name} Rock Climb to {goal}", advance=True)
            g.settle("Rock Climb", 3000)
            require(g.map_is(name) and g.tile() == goal and g.field_state()["mode"] == 1
                    and g.field_state()["settled"], f"{name} missed {goal}: {g.field_state()}")
        record(g, f"{name} {r['run']} round trip")
    require(len(captured) == 9, "Did not capture every climb tileset")


def use(g, lid, label):
    obj = g.maps.rows(g.room)[0][lid-1]
    require(g.object_tile(lid) == obj[2:4], label+" missing actor")
    g.gba.press(A)
    g.yes(label, advance=True)
    g.settle(label, 3600)
    require(g.object_tile(lid) is None and event_flag(g, obj[-1]), label+" removal failed")


def sinnoh(g):
    g.begin(KANTO)
    train(g)
    g.place(ORE, 3, 19)
    clear_sinnoh(g)
    travel(g, g.maps, adjacent=(6, 18))
    require(g.object_tile(9) == (6, 18) and not g.record()[404] & 32, "Rock Smash giver")
    g.gba.press(A)
    g.settle("Rock Smash gift", 2400)
    require(g.record()[404] & 32, "Rock Smash not acquired")
    record(g, "Oreburgh Gate before Smash")
    g.campaign_flag(SINNOH, 136, True)  # Cheryl already crossed Eterna Forest.
    g.place(CITY, 16, 9, UP)
    g.snap("eterna-barrier")
    g.blocked_tree((16, 8), UP)
    g.walk((22, 45))
    # Approach Cynthia from the east. Game.walk replans if the school
    # kid patrolling (13..15, 45) moves onto the route during the walk.
    g.walk((14, 48))
    g.face_for_step(LEFT)
    require(g.object_tile(13) == (13, 48), "Cynthia pre-Cut")
    g.walk((16, 9))
    g.face_for_step(UP)
    _set_hzsv_field_actions(g, 1)
    g.gba.press(A)
    g.settle("Forest Badge refusal", 1800)
    require(g.object_tile(9) == (16, 8), "Badge bypass")
    g.grant_campaign_badges(SINNOH, 2)
    use(g, 9, "Eterna Cut")
    g.walk((16, 7))
    g.snap("eterna-open")
    g.through("MAP_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_1F")
    record(g, "Eterna gym, Cynthia and Galactic door")


def clear_sight(g, room):
    """Keep puzzle routes free of ordinary challenges without changing story progress."""
    opponents = {a["id"] for a in g.world["johto_living"]["trainers"] if a["map"] == room}
    clear_ordinary(g, opponents=sorted(opponents))


def johto(g):
    g.begin(JOHTO)
    train(g)
    g.place(WELL+"ENTRANCE", 24, 19)
    g.through(WELL+"B1F")
    require(not travel(g, g.maps, adjacent=(22, 10)) and not g.record()[404] & 4 and g.object_tile(1) == (22, 10),
            "Proton dry approach")
    record(g, "Proton before Surf")
    g.grant_campaign_badges(JOHTO, 2)
    _set_hzsv_field_actions(g, 1)
    g.campaign_flag(JOHTO, 197, True)
    g.place(ILEX, 32, 41, UP)
    use(g, 2, "Ilex Cut")
    g.walk((32, 40))
    g.walk((20, 38))
    travel(g, g.maps, goal=(32, 40))
    require(g.object_tile(2) is None, "Ilex respawned on scroll")
    clear_sight(g, GYM)
    g.place(GYM, 10, 14)
    require(not g.flag(JOHTO, 218), "Chuck switch already active")
    g.walk((9, 4))
    g.face_for_step(UP)
    g.gba.press(A)
    g.settle("waterfall switch")
    require(g.flag(JOHTO, 218), "Chuck switch blocked")
    g.walk((10, 3))
    require(g.object_tile(1) == (10, 2), "Chuck unreachable")
    record(g, "Cianwood waterfall and Chuck")
    g.place(ILEX, 32, 41, UP)
    require(g.object_tile(2) == (32, 40), "Ilex absent on re-entry")
    record(g, "Ilex temporary flag")
    g.grant_campaign_badges(JOHTO, 7)
    _set_hzsv_field_actions(g, 0x12D)
    clear_sight(g, SEA)
    g.place(SEA, 37, 13)
    travel(g, g.maps, adjacent=(13, 40), surf=True)
    g.snap("route41-whirlpool")
    use(g, 3, "Whirlpool")
    travel(g, g.maps, goal=(37, 13), surf=True)
    travel(g, g.maps, goal=(13, 40), surf=True)
    require(g.object_tile(3) is None, "Whirlpool returned after scrolling")
    g.place(ILEX, 32, 41)
    g.place(SEA, 37, 13)
    travel(g, g.maps, adjacent=(13, 40), surf=True)
    require(g.object_tile(3) == (13, 40), "Whirlpool absent on reload")
    record(g, "Route 41 scroll and reload")


def snow(g):
    g.begin(KANTO)
    train(g)
    g.grant_campaign_badges(SINNOH, 6)
    _set_hzsv_field_actions(g, 0)
    # Isolate field traversal from ordinary trainer battles.
    g.place("MAP_SINNOH_ROUTE_216", 87, 24)
    clear_sinnoh(g)
    for point, key, dest in (((14, 0), UP, "ROUTE_217"), ((24, 0), UP, "ACUITY_LAKEFRONT"),
                             ((63, 48), RIGHT, "SNOWPOINT_CITY")):
        travel(g, g.maps, goal=point, stairs=True)
        g.cross(key, "MAP_SINNOH_"+dest)
        record(g, dest+" without Rock Climb")
    g.through("MAP_SINNOH_SNOWPOINT_CITY_GYM")
    require(g.badges()[SINNOH] == 63 and not g.record()[405] & 2, "Premature Icicle or Rock Climb")
    record(g, "Snowpoint Gym without Rock Climb")


def puzzles(g):
    g.begin(JOHTO)
    train(g)
    _set_hzsv_field_actions(g, 0x28)
    clear_sight(g, GYM)
    g.place(GYM, 10, 14)
    require(not g.badges()[JOHTO], "Expected no Johto badges")
    g.walk((9, 4))
    g.walk((10, 14))
    record(g, "Cianwood before Zephyr and Plain")
    g.grant_campaign_badges(JOHTO, 3)
    g.walk((10, 6))
    g.face_for_step(LEFT)
    use(g, 6, "Gym Smash")
    g.walk((9, 8))
    g.face_for_step(LEFT)
    g.gba.press(A)
    g.yes("Gym Strength", advance=True)
    g.settle("Strength", 2400)
    g.walk_boulder_route("L")
    require(g.object_tile(2) == (7, 8) and g.tile() == (8, 8), "Gym boulder did not move")
    g.walk((9, 4))
    g.face_for_step(UP)
    g.gba.press(A)
    g.settle("waterfall switch")
    g.walk((10, 3))
    require(g.flag(JOHTO, 218) and g.object_tile(1) == (10, 2), "Gym HM actions broke Chuck's path")
    g.snap("chuck-switch")
    g.grant_campaign_badges(JOHTO, 7)
    g.campaign_flag(JOHTO, 211, True)
    _set_hzsv_field_actions(g, 0x104)
    den = "MAP_JOHTO_DRAGONS_DEN_"
    clear_sight(g, den+"1F")
    g.place(den+"1F", 31, 4)
    travel(g, g.maps, adjacent=(24, 22), surf=True)
    use(g, 2, "Den Whirlpool")
    travel(g, g.maps, goal=(31, 46), destination=den+"SHRINE", surf=True)
    g.arrived(den+"SHRINE")
    g.through(den+"1F")
    record(g, "Dragon's Den shrine and return")


def turnback(g):
    g.begin(KANTO)
    train(g)
    _set_hzsv_field_actions(g, 0)
    for i in (1, 2, 3):
        name = f"MAP_SINNOH_TURNBACK_CAVE_ROOM{i}"
        g.place(name, 12, 20)
        for point in ((3, 12), (21, 12), (12, 3)):
            g.walk(point)
        if i == 2:
            travel(g, g.maps, adjacent=(7, 11))
            g.snap("turnback-revive")
            g.gba.press(A)
            g.settle("Max Revive", 2000)
            require(event_flag(g, 0x3019), "Max Revive inaccessible")
        g.walk((12, 20))
        record(g, name+" four approaches without Smash")


def resave_overlap(private, ids, entry, snapshot, previous_pid):
    # alpha-1.3.0 already has the trees. Resume a genuine pre-tree save
    # and save again before moving, while the tree is still deferred.
    require(os.getpid() != previous_pid, "Overlap Continue reused the saving process")
    game, _ = open_game(private, ids)
    try:
        state = SaveGame.continue_game(game)
        require(game.map_is(entry["map"]) and game.tile() == (entry["x"], entry["y"])
                and state["hzsv"] == snapshot["hzsv"] and state["save_counter"] == snapshot["save_counter"]
                and not live_object(game, entry["local_id"]), "alpha-1.3.0 overlap was not deferred")
        return native_save(game), os.getpid()
    finally:
        game.gba.close()


def overlaps(rom, ids, old, old_ids, out, checks, release, *, resave=None):
    for name, lid, x, y, stand, slug in ((CITY, 9, 16, 8, (16, 9), "eterna"),
                                         ("MAP_JOHTO_ROUTE29", 5, 31, 23, (32, 23), "johto29")):
        slug = release+"-"+slug
        entry = dict(map=name, x=x, y=y, local_id=lid, approach=stand, graphics_id="OBJ_EVENT_GFX_CUTTABLE_TREE")
        with tempfile.TemporaryDirectory(dir=out) as d:
            private = Path(d) / "overlap.gba"
            shutil.copyfile(old, private)
            snapshot, pid = fresh_process(write_overlap_save, private, symbols(old) | old_ids, entry)
            if resave:
                source, source_ids = resave
                shutil.copyfile(source, private)
                snapshot, pid = fresh_process(resave_overlap, private, symbols(source) | source_ids,
                                              entry, snapshot, pid)
            shutil.copyfile(rom, private)
            fresh_process(continue_overlap_save, private, ids, entry, snapshot, pid, out, slug=slug)
        print("PASS", slug, "cold Continue", flush=True)
        checks.append(dict(case=slug+"-overlap", **entry))


def main():
    cases = (sinnoh, johto, puzzles, turnback, snow, climb, actors)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--alpha13-bundle", type=Path, help="Also test overlap saves from alpha-1.3.0")
    parser.add_argument("--alpha-bundle", type=Path, help="Also test overlap saves from alpha-1.1.0 and both stable releases")
    parser.add_argument("--out", type=Path, default=ARTIFACTS / "m12_3")
    parser.add_argument("--case", choices=["audit", "overlaps", *(f.__name__ for f in cases)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    ids = symbols(rom) | ids
    previous = None
    if args.previous:
        sha = json.loads((ROOT / "config/release-alpha-1.2.0.json").read_text())["rom"]["sha256"]
        old, _, old_ids, previous = load_bundle(args.previous, sha)
    if (args.case == "overlaps" or args.alpha13_bundle) and not previous:
        parser.error("--previous required for overlaps")
    world = receipt["conversion"]["m5_world"]
    checks = []
    if args.case in (None, "audit"):
        counts = audit(maps, ids, world, previous)
    for case in cases:
        if args.case in (None, case.__name__):
            with cartridge(rom, ids, args.out, case.__name__, Game) as (g, shot, _):
                g.out, g.shot, g.maps, g.results, g.world = args.out, shot, maps, checks, world
                case(g)
    if previous and args.case in (None, "overlaps"):
        overlaps(rom, ids, old, old_ids, args.out, checks, "alpha-1.2.0")
        if args.alpha13_bundle:
            digest = json.loads((ROOT / "config/release-alpha-1.3.0.json").read_text())["rom"]["sha256"]
            source, _, source_ids, _ = load_bundle(args.alpha13_bundle, digest)
            overlaps(rom, ids, old, old_ids, args.out, checks, "alpha-1.3.0", resave=(source, source_ids))
        if args.alpha_bundle:
            alpha = json.loads((ROOT / "config/release-alpha-1.1.0.json").read_text())["rom"]["sha256"]
            for version, path, digest in (("alpha-1.1.0", args.alpha_bundle, alpha),
                                          ("v1.0.0", LEGACY_10, RELEASE_SHA["v1.0.0"]),
                                          ("v1.1.0", LEGACY_11, RELEASE_SHA["v1.1.0"])):
                source, _, source_ids, _ = load_bundle(path, digest)
                overlaps(rom, ids, source, source_ids, args.out, checks, version)
    if args.case is None:
        (args.out/"m123.json").write_text(json.dumps(dict(sha256=receipt["sha256"], counts=counts, checks=checks), indent=2)+"\n")
        print(f"PASS {len(checks)} live checkpoints")


if __name__ == "__main__":
    main()
