#!/usr/bin/env python3
"""M12.1 linked inventory, controller crossings, floor behavior and old-save probes.

Use --bundle for an audited M5 release directory and --previous for alpha-1.2.0.
Initial map, badge and party checkpoints are staged. Travel, field actions,
battle, entry refusals and return routes run on the linked cartridge.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
import struct
import tempfile
from types import SimpleNamespace

from ds_to_gba.sinnoh_reach_m5 import TravelGraph, grid_tile
from gba_m2a_verify import WAITSTATE, WARP
from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import live_object, require, verify_gold_master_warp_collision
from gba_m8_verify import no_fade, picture
from gba_m9_verify import ARTIFACTS, ROOT, event_flag, latest_bundle, load_bundle, travel
from gba_m56_playtest import _set_hzsv_field_actions
from gba_m83_verify import RETIRED_PLATFORM, continue_overlap_save, write_overlap_save
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge
from gba_m95_verify import enter_origin_rift
from gba_m103_verify import Gates, GATEHOUSE, J, K, S, SILVER

R2 = "MAP_ROUTE2"
GYM = "MAP_CELADON_CITY_GYM"
PIER = "MAP_SSANNE_EXTERIOR"
SHIP = "MAP_SSANNE_1F_CORRIDOR"
WELL = "MAP_JOHTO_SLOWPOKE_WELL_"
TOWN = "MAP_JOHTO_AZALEA_TOWN"
OBS = "MAP_SINNOH_PASTORIA_CITY_OBSERVATORY_GATE_"
CORONET = "MAP_SINNOH_MT_CORONET_1F_NORTH_ROOM_1"
CAVE = "MAP_SINNOH_TURNBACK_CAVE_"
DIGLETT = "MAP_DIGLETTS_CAVE_"
LANDINGS = {1: ((11, 9),), 2: ((10, 12), (6, 12)), 3: ((9, 10), (1, 12)), 4: ((12, 10), (12, 12))}
# Last released local ID, then the physical objects in donor order.
TREES = {
    "MAP_VIRIDIAN_CITY": (6, ((11, 24), (18, 5))),
    "MAP_PEWTER_CITY": (8, ((30, 5),)),
    "MAP_CERULEAN_CITY": (7, ((26, 32),)),
    "MAP_CELADON_CITY": (8, ((52, 22), (40, 35))),
    "MAP_FUCHSIA_CITY": (8, ((30, 10), (21, 13), (32, 16), (24, 22))),
    R2: (2, ((16, 62), (15, 69), (11, 13), (18, 26))),
    "MAP_ROUTE8": (2, ((33, 15), (47, 12))),
    "MAP_ROUTE9": (2, ((2, 8),)),
    "MAP_ROUTE10": (2, ((10, 20), (10, 22), (10, 24), (10, 26))),
    "MAP_ROUTE12": (2, ((11, 100), (12, 111))),
    "MAP_ROUTE13": (2, ((44, 5),)),
    "MAP_ROUTE14": (2, ((7, 26), (12, 35), (1, 47))),
    "MAP_ROUTE16": (2, ((41, 11),)),
    "MAP_ROUTE25": (4, ((30, 3),)),
    GYM: (1, ((6, 8), (3, 5), (9, 6))),
}


def inventory(rom, receipt, ids, maps, previous):
    from gba_m83_verify import MOVEMENT, before_items
    from gba_m85_verify import pre_projection

    world = receipt["conversion"]["m5_world"]
    donors = {(r["map"], r["local_id"]): r for r in world.get("kanto_parity", {}).get("actors", [])}
    doors, = verify_gold_master_warp_collision(rom, maps.elf, maps.groups, world)
    require((doors["maps"], doors["warp_records"]) == (1338, 3827), "Map topology changed")
    if previous:
        for room in (WELL + "ENTRANCE", WELL + "B1F", GATEHOUSE, "MAP_JOHTO_INDIGO_PLATEAU",
                     "MAP_JOHTO_ICE_PATH_1F", "MAP_JOHTO_ROUTE34_DAY_CARE", PIER, OBS + "1F", OBS + "2F",
                     *(f"MAP_SINNOH_ROUTE_209_LOST_TOWER_{i}F" for i in LANDINGS)):
            old, linked = previous.rows(room)[0], maps.rows(room)
            current = before_items(world, room, linked[0], ids)
            if room == "MAP_JOHTO_ICE_PATH_1F" and "johto_parity" in world:
                require(old[1][2:4] == (16, 21) and old[1][7:] == (1, 1, old[1][-2], 0)
                        and current[1] == old[1][:2] + (-128, -128) + old[1][4:7] + (0, 0, 0, 0),
                        "Ice Path retired trainer changed")
                current = [current[0], old[1], *current[2:]]
            if room.startswith("MAP_SINNOH_") and "sinnoh_parity" in world:
                current = pre_projection(maps.rom, room, (current, *linked[1:]), ids, world["sinnoh_parity"])[0]
            require([o[:-2] + o[-1:] for o in old] ==
                    [o[:-2] + o[-1:] for o in current], room + " released actors changed")
    counts = Counter()
    graphics = {ids["OBJ_EVENT_GFX_" + name]: name for name in
                ("CUTTABLE_TREE", "BREAKABLE_ROCK", "PUSHABLE_BOULDER")}
    for room, budget in world["kanto_polish_obj_palette_budget"].items():
        if room == RETIRED_PLATFORM:
            continue
        objects, warps, coords, signs, _ = maps.rows(room)
        require(palette_count(maps.rom, ids, objects) == budget <= 14, room + " OBJ palettes")
        if room in TREES:
            objects = before_items(world, room, objects, ids)
            first, points = TREES[room]
            end = first + len(points)
            require(tuple(o[2:4] for o in objects[first:end]) == points, room + " append order")
            for i, row in enumerate(objects, 1):
                entry = donors.get((room, i))
                if i > end:
                    require(entry and "id" in entry, room + " unexpected actor after trees")
                if entry:
                    radius = entry["movement_range_x"] | entry["movement_range_y"] << 4
                    require(not first < i <= end and row == (
                        i, ids[entry["graphics_id"]], entry["x"], entry["y"], entry["elevation"],
                        MOVEMENT[entry["movement_type"]], radius, int("id" in entry),
                        int(entry["trainer_sight_or_berry_tree_id"]), ids[entry["script"]], 0),
                        f"{room} #{i} donor binding")
            if previous:
                old = previous.rows(room)[0]
                require(len(old) == first, room + " released prefix length")
                for i, row in enumerate(old, 1):
                    now = objects[i-1]
                    require((row[0], row[-1]) == (now[0], now[-1]), room + " released ID or flag changed")
                    if (room, i) in donors:
                        require(not row[-1] and row[7] == now[7], room + " changed donor role")
                    elif room == R2 and i == 1 and donors:
                        require(row[7] == 1 and now[2:4] == (-128, -128) and not any(now[6:]),
                                "Route 2 retired trainer changed")
                    else:
                        require(row[:-2] == now[:-2], room + " released actors changed")
        for i, obj in enumerate(objects, 1):
            lid, gfx, x, y, elevation, _, radius, *_, script, flag = obj
            if gfx not in graphics:
                continue
            counts[graphics[gfx]] += 1
            require(sum(o[2:4] == (x, y) for o in objects) == 1
                    and not any(o[:2] == (x, y) for o in warps + coords + signs), room + " overlap")
            if graphics[gfx] != "CUTTABLE_TREE":
                continue
            require(lid == i and (elevation, radius, script) == (3, 0, ids["EventScript_CutTree"]),
                    f"{room} invalid tree {obj}")
            require(0 < flag < 32 and sum(o[-1] == flag for o in objects) == 1, room + " flag collision")
    require(counts == {"CUTTABLE_TREE": 33, "BREAKABLE_ROCK": 40, "PUSHABLE_BOULDER": 15}, str(counts))
    for room, start, target in ((R2, (10, 79), (18, 47)), (GYM, (6, 17), (6, 5))):
        grid = maps.grid(maps.ids[room])
        tiles = {(x, y): grid_tile(grid, (x, y)) for y in range(grid[1]) for x in range(grid[0])}
        terrain = SimpleNamespace(tiles=tiles, warp_points={w[:2] for w in maps.rows(room)[1]})
        trees = set(TREES[room][1])
        require(target not in TravelGraph(terrain, trees, False).reached(start)
                and target in TravelGraph(terrain, set(), False).reached(start), room + " Cut bypass")
    print("PASS linked Kanto obstacles", counts, flush=True)
    return dict(obstacles=counts, doors=doors, measured=receipt["measured"], sha256=receipt["sha256"])


class Game(Gates):
    def snap(self, slug):
        self.wait(lambda: self.field_control() and no_fade(self) and self.field_state()["settled"], slug, 900)
        self.gba.step(165)
        picture(self.shot, self.out, slug)
        self.results.append(dict(case=slug, state=self.field_state()))
        print("PASS", slug, self.tile(), flush=True)

    def dry_walk(self, point, dest=None):
        # A wandering resident can move onto a planned step. Replan from
        # the live position, with a bound so a real obstruction still fails.
        for attempt in range(4):
            try:
                require(not travel(self, self.maps, goal=point, destination=dest), "Unexpected Surf")
                return
            except ValueError as exc:
                if " landed on " not in str(exc) or attempt == 3:
                    raise
                self.gba.step(45)

    def walk(self, point):
        self.dry_walk(point)
        require(self.tile() == point, f"Dry walk to {point}")

    def through(self, dest, point=None):
        if point is None:
            point, = [r[:2] for r in self.maps.rows(self.room)[1] if r[5]*256 + r[4] == self.maps.ids[dest]]
        behavior = self.attribute(point) & 255
        if behavior in (0xEB, 0xEC, 0xED, 0xEE):
            self.walk(point)
            self.gba.step(22, RIGHT if behavior in (0xEB, 0xED) else LEFT)
        else:
            self.dry_walk(point, dest)
        self.arrived(dest)

    def arrived(self, dest):
        self.wait(lambda: self.map_is(dest) and self.field_control() and no_fade(self)
                  and self.field_state()["settled"], "enter " + dest, 1200)
        self.gba.step(24)
        require(self.map_is(dest) and self.field_control() and not self.map_entry(self.tile()) & 0xC00,
                f"Unsafe arrival at {dest} {self.tile()}")

    def cross(self, key, dest):
        self.face_for_step(key)
        self.gba.press(key)
        self.arrived(dest)

    def blocked_tree(self, point, direction):
        lid = next(o[0] for o in self.maps.rows(self.room)[0] if o[2:4] == point)
        require(self.object_tile(lid) == point, f"Missing live tree {point}")
        start = self.tile()
        self.face_for_step(direction)
        self.gba.step(30, direction)
        self.gba.step(20)
        require(self.tile() == start and not self.record()[404] & 1, "Passed a tree without Cut")
        self.gba.press(A)
        self.wait(lambda: self.literal_message_is("Text_CantCut"), "Cut refusal", 900)
        self.settle("tree refusal")

    @property
    def room(self):
        return next(name for name, value in self.maps.ids.items() if value == self.map_id)

    def cut(self, point):
        obj = next(o for o in self.maps.rows(self.room)[0] if o[2:4] == point)
        require(self.object_tile(obj[0]) == point and self.record()[404] & 1 and self.badges()[KANTO] & 2,
                f"Missing tree or Cut authorization at {point}")
        self.gba.press(A)
        self.yes("Use Cut", advance=True)
        self.settle("Cut animation", 3000)
        require(self.object_tile(obj[0]) is None and event_flag(self, obj[-1]), "Cut did not remove the tree")
        self.walk(point)


def well(g):
    g.begin(JOHTO)
    g.grant_campaign_badges(JOHTO, 1)
    train(g)
    g.set_fixture_moves((406, 0, 0, 0))
    require(g.badges() == [1, 0, 0, 0] and not g.record()[404] & 4 and not g.flag(JOHTO, 196), "Johto setup")
    g.gate("bugsy-closed", TOWN, 23, 25, J + "BugsyDoor")
    g.through(WELL + "ENTRANCE")
    g.walk((24, 19))
    g.snap("well-upper-path")
    g.through(WELL + "B1F")
    g.snap("well-ladder")
    require(not travel(g, g.maps, adjacent=(22, 10)), "Proton required Surf")
    require(g.object_tile(1) == (22, 10) and not g.field_state()["mode"] & 8, "Proton approach")
    g.snap("well-proton")
    g.gba.press(A)
    g.wait(lambda: g.callback("CB2_InitBattle"), "Proton intro", 3000, A)
    require(g.read("gTrainerBattleParameter", 16, 2) == 872, "Wrong trainer")
    g.wait(lambda: g.read("gBattle_BG0_Y", 16) == 160, "Proton battle menu", 4800, A)
    picture(g.shot, g.out, "well-battle")
    g.settle("Proton victory", 18000)
    require(g.read("gBattleOutcome", 8) == 1 and g.flag(JOHTO, 196), "Proton victory did not register")
    g.through(WELL + "ENTRANCE")
    g.through(TOWN)
    g.walk((31, 19))
    g.through(TOWN + "_GYM")
    require(g.badges()[JOHTO] == 1 and not g.record()[404] & 4, "Unexpected Surf or badge")
    g.snap("bugsy-open")


def floors(g):
    g.begin(KANTO)
    g.grant_campaign_badges(KANTO, 8)
    for room, x, floor, mat in (
        (GATEHOUSE, 20, (0x3281, 0x3281), (0x32C3, 0x337F)),
        ("MAP_JOHTO_INDIGO_PLATEAU", 10, (0x32D5, 0x32D6, 0x32D7), (0x32E6,) * 3),
    ):
        y = 8 if room == GATEHOUSE else 18
        g.place(room, x + 1, y, DOWN)
        for j, row in enumerate((floor, mat)):
            require(tuple(g.map_entry((x + i, y + j)) for i in range(len(row))) == row, room + " floor")
        g.snap("indigo-gatehouse-east" if room == GATEHOUSE else "indigo-plateau")
        sign, name = ((18, 6), "VictoryRoad_Gatehouse") if room == GATEHOUSE else ((9, 14), "IndigoPlateau")
        script = "HorizonM57_" + name + "_Directions"
        require(any(row[:2] == sign and row[-1] == g.symbols[script] for row in g.maps.rows(room)[3]),
                room + " missing route sign")
        if room == GATEHOUSE:
            g.through("MAP_ROUTE23", (21, 9))
    g.place("MAP_JOHTO_ICE_PATH_1F", 14, 23, LEFT)
    g.walk((13, 23))
    require(g.map_entry(g.tile()) == 0x32D9 and g.attribute(g.tile()) & 255 == 8, "Ice Path exit")
    g.snap("ice-path")
    g.place("MAP_JOHTO_ROUTE34_DAY_CARE", 3, 9)
    for x in range(2, 5):
        require((g.map_entry((x, 9)), g.map_entry((x, 10))) == (0x3287, 0x408), "Day Care mat")
    g.snap("day-care")
    g.place(OBS + "1F", 4, 3, UP)
    require(g.map_entry((4, 1)) == 0x321C, "Observatory up stair")
    g.snap("pastoria-1f")
    g.through(OBS + "2F")
    require([g.map_entry((4, y)) for y in (0, 1, 9)] == [0x601, 0x600, 0x3204], "Observatory wall/stair")
    g.walk((4, 4))
    g.snap("pastoria-2f")
    g.through(OBS + "1F")
    g.walk((4, 6))
    for floor, points in LANDINGS.items():
        room = f"MAP_SINNOH_ROUTE_209_LOST_TOWER_{floor}F"
        for x, y in points:
            grid = g.maps.grid(g.maps.ids[room])
            start = next(p for p in ((x, y - 1), (x - 1, y), (x + 1, y), (x, y + 1))
                         if (tile := grid_tile(grid, p)) and not tile[0] & 0xC00 and tile[1] == 8)
            g.place(room, *start, variables=((0x4021, 2000),))
            require(g.map_entry((x, y)) == 0x32E6 and g.attribute((x, y)) & 255 == 8, "Lost Tower floor")
            g.walk((x, y))
            require(g.map_is(room), "Landing triggered an upward warp")
            g.snap(f"lost-tower-{floor}f-{x}-{y}")
            g.walk(start)


def gates(g):
    g.begin(KANTO)
    g.gate("route28", GATEHOUSE, 1, 8, K + "SilverBoth", DOWN)
    g.place(SILVER, 53, 13, UP)
    g.through(GATEHOUSE)
    for region in (JOHTO, KANTO):
        g.grant_campaign_badges(region, 8)
    g.campaign_flag(JOHTO, 212, True)
    g.through(SILVER, (1, 9))
    g.gate("diglett-north", R2, 17, 12, K + "SnorlaxDoor")
    g.gate("diglett-south", DIGLETT + "SOUTH_ENTRANCE", 4, 5, K + "SnorlaxDoor", DOWN)
    g.place(DIGLETT + "B1F", 3, 4)
    g.through(DIGLETT + "NORTH_ENTRANCE")
    g.through(R2)
    g.campaign_flag(KANTO, 206, True)
    g.through(DIGLETT + "NORTH_ENTRANCE")
    # The encounter sets both the story bit and the native hide flag.
    snorlax = g.maps.rows("MAP_ROUTE11")[0][0]
    require(snorlax[2:4] == (6, 8) and snorlax[-1], "Snorlax obstruction moved")
    g.place(DIGLETT + "SOUTH_ENTRANCE", 4, 5, flags=(snorlax[-1],))
    g.through("MAP_ROUTE11")
    require(g.tile() == (6, 8) and not live_object(g, snorlax[0]), "Snorlax still obstructs arrival")
    g.snap("snorlax-cleared")
    g.campaign_flag(JOHTO, 209, True)
    g.gate("blackthorn", "MAP_JOHTO_ROUTE45", 26, 0, J + "IceDoor")
    g.campaign_flag(JOHTO, 210, True)
    g.cross(UP, "MAP_JOHTO_BLACKTHORN_CITY")
    g.campaign_flag(JOHTO, 210, False)
    g.cross(DOWN, "MAP_JOHTO_ROUTE45")
    g.snap("route45-return")

    # Foreign badges cannot authorize Sinnoh field actions.
    _set_hzsv_field_actions(g, 4 | 8)
    g.gate("route218", "MAP_SINNOH_ROUTE_218_GATE_TO_JUBILIFE_CITY", 2, 5, S + "SurfText", LEFT)
    g.grant_campaign_badges(SINNOH, 5)
    g.through("MAP_SINNOH_ROUTE_218")
    g.grant_campaign_badges(SINNOH, 0)
    g.through("MAP_SINNOH_ROUTE_218_GATE_TO_JUBILIFE_CITY")
    for room, x, y in (("ETERNA_FOREST", 69, 26), ("ETERNA_FOREST_OUTSIDE", 43, 18)):
        g.campaign_flag(SINNOH, 136, False)
        g.gate(room.lower(), "MAP_SINNOH_" + room, x, y, S + "CherylText", RIGHT)
        g.campaign_flag(SINNOH, 136, True)
        if room == "ETERNA_FOREST":
            g.through("MAP_SINNOH_ROUTE_205_NORTH", (70, 26))
        else:
            g.cross(RIGHT, "MAP_SINNOH_ROUTE_205_NORTH")
    for x, y, key, label, dest, bit in (
        (32, 32, DOWN, "Charm", "ROUTE_211_EAST", 143),
        (8, 5, UP, "Strength", "MT_CORONET_B1F", None),
        (21, 47, DOWN, "Trio", "MT_CORONET_1F_TUNNEL_ROOM", 159),
    ):
        g.gate("coronet-" + label.lower(), CORONET, x, y, S + label + "Text", key)
        if bit:
            g.campaign_flag(SINNOH, bit, True)
        else:
            g.grant_campaign_badges(SINNOH, 6)
        g.through("MAP_SINNOH_" + dest)
        if bit:
            g.campaign_flag(SINNOH, bit, False)
        else:
            g.grant_campaign_badges(SINNOH, 0)
        g.through(CORONET)
    g.gate("route224", "MAP_SINNOH_VICTORY_ROAD_1F", 43, 33, S + "ChampionText")
    g.campaign_flag(SINNOH, 203, True)
    g.through("MAP_SINNOH_ROUTE224")
    g.campaign_flag(SINNOH, 203, False)
    g.through("MAP_SINNOH_VICTORY_ROAD_1F")
    g.snap("route224-return")
    g.gate("turnback", CAVE + "ENTRANCE", 12, 3, S + "ChampionText")
    g.campaign_flag(SINNOH, 203, True)
    g.through(CAVE + "ROOM1", (12, 2))
    g.campaign_flag(SINNOH, 203, False)
    g.through(CAVE + "ENTRANCE", (12, 21))
    for bit in (159, 174, 175, 192, 193, 194, 195, 197, 198, 199, 200):
        g.campaign_flag(SINNOH, bit, True)
    g.place("MAP_SINNOH_SENDOFF_SPRING", 23, 12)
    enter_origin_rift(g, g.maps)
    g.walk((12, 9))
    require(g.object_tile(1) == (12, 10) and not g.flag(SINNOH, 203), "Pre-Champion Origin rematch")
    g.snap("origin-rematch")


def pier(g):
    g.begin(KANTO)
    for x in (32, 33):
        g.place(PIER, x, 13, DOWN)
        require(g.map_entry((x, 14)) == 0x32AC, "Boarding ramp graphic")
        g.through(SHIP, (x, 14))
        if x == 32:
            g.through(PIER, (19, 1))
        else:
            # Both corridor exits occupy (19,1). Select the shadowed
            # second warp explicitly to exercise its real arrival step.
            group, number = divmod(g.maps.ids[PIER], 256)
            g.run_fixture(struct.pack("<BBBBhhB", WARP, group, number, 3, 0, 0, WAITSTATE))
            g.arrived(PIER)
        require(g.tile() == (x, 13), "Disembarked on the hull")
        g.snap(f"pier-disembark-{x}")
        for point in ((32, 12), (32, 13), (33, 13), (32, 13), (32, 7)):
            g.walk(point)


def cleared_route(g, rooms):
    # Keep every actor and its collision. These fixtures test field actions
    # on routes where the player already defeated the ordinary challengers.
    for tid in sorted({r["id"] for r in g.ordinary if r["map"] in rooms}):
        require(979 <= tid <= 1200, "Invalid ordinary trainer")
        g.run_fixture(struct.pack("<BH", g.symbols["SCR_OP_SETTRAINERFLAG"], tid))


def tree_spawns(g):
    g.begin(KANTO)
    cleared_route(g, TREES)
    count = 0
    for room in (*TREES, "MAP_VERMILION_CITY"):
        objects, warps, coords, signs, _ = g.maps.rows(room)
        taken = {o[2:4] for o in objects} | {w[:2] for w in warps + coords + signs}
        grid = g.maps.grid(g.maps.ids[room])
        for local_id, gfx, x, y, *_ in objects:
            if gfx != g.symbols["OBJ_EVENT_GFX_CUTTABLE_TREE"]:
                continue
            stand = next(p for p in ((x, y + 1), (x, y - 1), (x - 1, y), (x + 1, y))
                         if p not in taken and (tile := grid_tile(grid, p))
                         and not tile[0] & 0xC00 and tile[0] >> 12 in (0, 3))
            g.place(room, *stand)
            actor = live_object(g, local_id)
            require(actor and struct.unpack_from("<H", actor, 4)[0] == gfx and g.object_tile(local_id) == (x, y),
                    f"Missing Cut tree on {room} at {(x, y)}")
            count += 1
    require(count == 33, "Incomplete live Cut inventory")
    g.results.append(dict(case="native-tree-spawns", trees=count))


def trees(g):
    g.begin(KANTO)
    cleared_route(g, (GYM, "MAP_VIRIDIAN_FOREST"))
    train(g)
    g.place(R2, 14, 69, RIGHT)
    g.snap("route2-trees")
    g.blocked_tree((15, 69), RIGHT)
    g.through("MAP_ROUTE2_VIRIDIAN_FOREST_SOUTH_ENTRANCE", (5, 51))
    g.through("MAP_VIRIDIAN_FOREST")
    g.snap("forest-open")
    g.place(GYM, 6, 9, UP)
    g.snap("celadon-trees")
    g.blocked_tree((6, 8), UP)
    g.grant_campaign_badges(KANTO, 2)
    _set_hzsv_field_actions(g, 1)
    g.cut((6, 8))
    g.walk((6, 5))
    require(g.object_tile(1) == (6, 4), "Erika is inaccessible")
    g.snap("celadon-erika")
    g.place(R2, 14, 69, RIGHT)
    g.cut((15, 69))
    g.walk((17, 69))
    g.snap("route2-cut")


def captain(g):
    g.begin(KANTO)
    cleared_route(g, ("MAP_ROUTE6",))
    train(g)
    g.grant_campaign_badges(KANTO, 2)
    g.place("MAP_CERULEAN_CITY", 31, 22)
    g.through("MAP_CERULEAN_CITY_HOUSE2", (30, 11))
    g.through("MAP_CERULEAN_CITY", (4, 1))
    g.walk((30, 39))
    g.cross(DOWN, "MAP_ROUTE5")
    g.through("MAP_UNDERGROUND_PATH_NORTH_ENTRANCE")
    g.through("MAP_UNDERGROUND_PATH_NORTH_SOUTH_TUNNEL")
    g.through("MAP_UNDERGROUND_PATH_SOUTH_ENTRANCE")
    g.through("MAP_ROUTE6", (6, 8))
    g.walk((12, 39))
    g.cross(DOWN, "MAP_VERMILION_CITY")
    g.through("MAP_KANTO_VERMILION_CITY_HARBOR_GATE", (23, 34))
    g.through(PIER, (10, 9))
    g.through(SHIP, (32, 14))
    g.walk((20, 7))
    g.walk((20, 9))
    g.walk((16, 9))
    g.walk((16, 8))
    g.through("MAP_SSANNE_2F_CORRIDOR")
    g.through("MAP_SSANNE_CAPTAINS_OFFICE")
    g.walk((5, 5))
    g.face_for_step(UP)
    require(not g.record()[404] & 1 and g.object_tile(1) == (5, 4), "Captain required Cut")
    g.snap("captain-before-cut")
    g.gba.press(A)
    g.settle("Captain's gift", 3600)
    require(g.record()[404] & 1, "Captain did not grant Cut")


def overlap(rom, ids, old, out, checks):
    for room, index, stand, slug in ((R2, 1, (14, 69), "route2"), (GYM, 0, (6, 9), "celadon")):
        first, points = TREES[room]
        x, y = points[index]
        entry = dict(map=room, x=x, y=y, local_id=first + index + 1, approach=stand,
                     graphics_id="OBJ_EVENT_GFX_CUTTABLE_TREE")
        with tempfile.TemporaryDirectory(dir=out) as directory:
            private = Path(directory) / "overlap.gba"
            shutil.copyfile(old, private)
            snapshot, pid = fresh_process(write_overlap_save, private, symbols(old), entry)
            shutil.copyfile(rom, private)
            fresh_process(continue_overlap_save, private, ids, entry, snapshot, pid, out, slug=slug)
        print("PASS", slug, "alpha-1.2.0 Continue on new tree tile", flush=True)
        checks.append(dict(case=slug + "-overlap", **entry))


CASES = (well, floors, pier, trees, captain, gates, tree_spawns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", type=Path, default=ARTIFACTS / "m12_1")
    parser.add_argument("--case", choices=["inventory", "overlap", *(case.__name__ for case in CASES)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    ids = symbols(rom) | ids
    results = {}
    previous = None
    if args.case == "overlap" and not args.previous:
        parser.error("--case overlap requires --previous")
    if args.previous and args.case in (None, "inventory", "overlap"):
        sha = json.loads((ROOT / "config/release-alpha-1.2.0.json").read_text())["rom"]["sha256"]
        old, _, _, previous = load_bundle(args.previous, sha)
    if args.case in (None, "inventory"):
        results = inventory(rom, receipt, ids, maps, previous)
    checks = []
    for case in CASES:
        if args.case in (None, case.__name__):
            with cartridge(rom, ids, args.out, case.__name__, Game) as (game, shot, _):
                game.out, game.shot, game.maps, game.results = args.out, shot, maps, checks
                game.ordinary = [a for a in receipt["conversion"]["m5_world"].get("kanto_parity", {}).get("actors", [])
                                 if "id" in a]
                case(game)
            print("PASS", case.__name__, flush=True)
    if previous and args.case in (None, "overlap"):
        overlap(rom, ids, old, args.out, checks)
    if args.case is None:
        (args.out / "m121.json").write_text(json.dumps(dict(results, live=checks), indent=2) + "\n")
        print(f"PASS {len(CASES)} controller scenarios, {len(checks)} checkpoints")


if __name__ == "__main__":
    main()
