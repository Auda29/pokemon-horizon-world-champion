"""Asset-free checks for M5 Johto event placement and save allocations."""

import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from tools.ds_to_gba import johto_m84a_content as content
from tools.ds_to_gba.johto_hns_map import EXPECTED_HORIZON_JOHTO_MAPS
from tools.ds_to_gba.johto_living_m5 import (
    EntranceReach, JOHTO_LAND, JohtoFloor, flag_name, footprint, linked_pickup_owners, validate_text,
)
from tools.ds_to_gba.kanto_living_m5 import FIRST_PERSON_SIGN, neighbors

ROOT = Path(__file__).resolve().parents[1]


def floor_for(surfaces, *, warps=(), edge=0x400):
    width, height = len(surfaces[0]), len(surfaces)
    tiles = {"#": edge, "L": 0, "S": 0x20, "W": 0x15, "R": 0x4F, "J": 0x438}
    blocks = tuple(0x3000 | tiles[char]
                   for row in surfaces for char in row)
    return JohtoFloor(dict(id="MAP_TEST", object_events=[], coord_events=[], bg_events=[],
                           warp_events=[dict(x=x, y=y) for x, y in warps]),
                      SimpleNamespace(width=width, height=height, blocks=blocks,
                                      metatile=lambda number: SimpleNamespace(behavior=number)))


def travel_grid(floor):
    return floor.width, floor.height, floor.blocks, tuple(range(640)), (), 640


class JohtoLivingTests(unittest.TestCase):
    def test_map_targets_and_protected_content(self):
        maps = set(EXPECTED_HORIZON_JOHTO_MAPS)
        self.assertEqual(len(maps), 151)
        targets = set(content.RESIDENTS) | set(content.SIGNS)
        targets.update(row[1] for row in (*content.TRAINERS, *content.PICKUPS))
        self.assertLessEqual(targets, maps)
        self.assertTrue(targets.isdisjoint(content.CAMPAIGN_ONLY))
        self.assertTrue(all(not name.startswith("NewBarkTown") for name in targets))
        self.assertTrue({f"Route{route}" for route in range(29, 47)} <= {row[1] for row in content.TRAINERS})
        self.assertTrue(all(name in content.RESIDENTS for name in (
            "Route34_DayCare", "GoldenrodCity_Mart", "VioletCity_School", "CianwoodCity_Mart",
        )))

    def test_ids_keep_native_and_world_allocations_disjoint(self):
        header = (ROOT / "engine/gba/include/horizon_gba_trainer_ids.h").read_text()
        ids = [row[0] for row in content.TRAINERS]
        self.assertEqual(ids, list(range(2933, 2970)))
        self.assertIn("#define TRAINER_HORIZON_WORLD_LAST 2932", header)
        self.assertIn(f"#define TRAINER_HORIZON_JOHTO_M5_FIRST {ids[0]}", header)
        self.assertIn(f"#define TRAINER_HORIZON_JOHTO_M5_LAST {ids[-1]}", header)
        self.assertIn("#define TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST 900", header)
        self.assertLess(900 + len(ids) - 1, 1024)
        picks = [row[0] for row in content.PICKUPS]
        self.assertEqual(len(set(picks)), len(picks))
        self.assertTrue(set(picks).isdisjoint(range(0x270, 0x29D)))
        self.assertTrue(set(picks).isdisjoint({0x8A8, 0x8B4, *range(0x493, 0x4A0)}))

    def test_signs_and_residents_have_distinct_canon_checked_copy(self):
        for map_name, signs in content.SIGNS.items():
            locations = {(x, y) for x, y, _, _ in signs}
            self.assertEqual(len(locations), len(signs), map_name)
            for _, _, _, line in signs:
                self.assertIsNone(FIRST_PERSON_SIGN.search(line), map_name)
                validate_text(map_name, line)
        residents = [line for rows in content.RESIDENTS.values() for _, _, _, line in rows]
        residents += list(content.LEGACY_RESIDENTS.values())
        self.assertEqual(len(residents), len(set(residents)))
        for text in residents:
            validate_text("resident", text)
        for text in ("Welcome to JOHTO!", "Use HM01 here.", "Teach Cut to your partner.",
                     "The S.S. Anne is ready.", "Giovanni leads them.", "Your father awaits.",
                     "Play Voltorb Flip upstairs."):
            with self.subTest(text=text), self.assertRaises(ValueError):
                validate_text("invalid", text)

    def test_object_and_whole_movement_range_leave_warp_approaches_clear(self):
        floor = floor_for(["LLLLLLLLL"] * 9, warps=((4, 4),))
        p, q, _, motion, rx, ry = floor.place_event((4, 4), move=True)
        self.assertTrue(motion.startswith("WANDER"))
        area = footprint(p, rx, ry)
        self.assertTrue(area.isdisjoint({(4, 4)} | neighbors((4, 4))))
        p2, _, *_ = floor.place_event(q)
        self.assertTrue(all(p2 not in neighbors(tile) | {tile} for tile in area))

    def test_water_trainers_do_not_fall_back_to_land_and_ice_is_excluded(self):
        floor = floor_for(["LLLLWWWWW"] * 7)
        p, q, *_ = floor.place_event((1, 3), trainer=True, water=True)
        self.assertEqual({floor.behavior(p), floor.behavior(q)}, {0x15})
        floor = floor_for(["SSSSSSSSS"] * 7)
        self.assertNotIn(0x20, JOHTO_LAND)
        with self.assertRaisesRegex(ValueError, "no safe land"):
            floor.place_event((4, 3), trainer=True)

    def test_trainer_cannot_block_a_one_tile_bridge(self):
        floor = floor_for(["#########", "#LL###LL#", "#LLLLLLL#", "#LL###LL#", "#########"])
        p, *_ = floor.place_event((4, 2), trainer=True)
        self.assertNotIn(p[0], (3, 4, 5))

    def test_preferred_anchor_cannot_place_an_object_in_an_unreachable_pocket(self):
        floor = floor_for(["LLLL#LLLL"] * 9)
        floor.reachable = {p for p in floor.land if p[0] < 4}
        p, approach, *_ = floor.place_event((6, 4))
        self.assertLess(p[0], 4)
        self.assertIn(approach, floor.reachable)

    def test_local_bypass_does_not_make_it_safe_to_cut_off_a_rock_stair(self):
        floor = floor_for(["LLLL#LLLL"] * 4 + ["LLLLRLLLL"] + ["LLLL#LLLL"] * 4, warps=((1, 4),))
        floor.travel = EntranceReach(travel_grid(floor), floor.warps, (), {}, {})
        floor.reachable = floor.travel.reachable
        point = (5, 4)
        self.assertTrue(floor.can_bypass(point, {point}, floor.land))
        self.assertIsNone(floor.reach_with({point}))
        placed, *_ = floor.place_event(point)
        self.assertNotEqual(placed, point)

    def test_two_entrances_do_not_hide_a_severed_bridge(self):
        public, door, bridge = (1, 2), (7, 2), (4, 2)
        floor = floor_for(["#########", "#LL###LL#", "#LLLLLLL#", "#LL###LL#", "#########"],
                          warps=(public, door))
        floor.travel = EntranceReach(travel_grid(floor), floor.warps, (), {}, {})
        floor.reachable = floor.travel.reachable
        after = set().union(*(floor.travel.walk(source, {bridge}) for source in floor.warps))
        self.assertEqual(after, floor.reachable - {bridge})
        self.assertIn(("entrance", door), floor.travel.baseline[public])
        self.assertEqual(floor.travel.compare({bridge})[1], (public, ("entrance", door)))
        self.assertIsNone(floor.reach_with({bridge}))

    def test_warp_adjoining_candidate_stays_in_bypass_perimeter(self):
        floor = floor_for(["#####", "##L##", "##L##", "#LLL#", "#####"], warps=((2, 1),))
        self.assertFalse(floor.can_bypass((2, 2), {(2, 2)}, floor.land))

    def test_one_way_ledge_keeps_the_baseline_pair_directed(self):
        west, east = (1, 1), (5, 1)
        floor = floor_for(["#######", "#LLJLL#", "#######"], warps=(west, east))
        travel = EntranceReach(travel_grid(floor), floor.warps, (), {}, {})
        self.assertIn(("entrance", east), travel.baseline[west])
        self.assertNotIn(("entrance", west), travel.baseline[east])
        self.assertEqual(travel.compare({(4, 1)})[1], (west, ("entrance", east)))

    def test_full_movement_footprint_cannot_disconnect_border_and_stair(self):
        floor = floor_for(["########", "LLLLLLLL", "LLLLLLLL", "########"], warps=((7, 2),))
        grid = travel_grid(floor)
        travel = EntranceReach(grid, floor.warps, [("left", 0, grid)], {}, {})
        stair = (7, 2)
        for source in ((0, 1), (0, 2)):
            self.assertIn(("entrance", stair), travel.baseline[source])
        for p in ((4, 1), (4, 2)):
            self.assertIsNone(travel.compare({p})[1])
        self.assertEqual(travel.compare(footprint((4, 1), 0, 1))[1], ((0, 1), ("entrance", stair)))

    def test_an_entrance_must_keep_access_to_baseline_objects_and_facing_signs(self):
        floor = floor_for(["#######", "#LLLLL#", "#######"], warps=((1, 1),))
        grid = travel_grid(floor)
        loss = (1, 1), ("object", 1)
        travel = EntranceReach(grid, floor.warps, (), {1: {(5, 1)}}, {})
        self.assertEqual(travel.compare({(4, 1)})[1], loss)
        travel = EntranceReach(grid, floor.warps, (), {}, {(4, 0): "UP"})
        self.assertEqual(travel.compare({(4, 1)})[1], ((1, 1), ("bg_event", (4, 0))))

    def test_global_audit_resolves_other_maps_numeric_aliases_and_hidden_items(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            maps = tree / "data/maps"
            flags = tree / "include/constants/flags.h"
            flags.parent.mkdir(parents=True)
            selected = 0x29D
            flags.write_text(f"#define {flag_name(selected)} 0x29D\n#define FLAG_ALIAS ({flag_name(selected)})\n")
            for name in ("Johto", "Other"):
                (maps / name).mkdir(parents=True)
            (maps / "map_groups.json").write_text(json.dumps(dict(group_order=["Group"], Group=["Johto", "Other"])))
            ball = dict(x=1, y=2, flag=flag_name(selected), script="Common_EventScript_FindItem")
            (maps / "Johto/map.json").write_text(json.dumps(dict(id="MAP_JOHTO", object_events=[ball])))
            other = maps / "Other/map.json"
            other.write_text(json.dumps(dict(id="MAP_OTHER")))
            receipt = [dict(map="MAP_JOHTO", flag_id=selected, x=1, y=2)]
            linked_pickup_owners(tree, receipt)
            for event_key, event in (("object_events", dict(ball, flag="0x29d")),
                                     ("bg_events", dict(x=9, y=9, flag="FLAG_ALIAS", type="hidden_item"))):
                other.write_text(json.dumps(dict(id="MAP_OTHER", **{event_key: [event]})))
                with self.assertRaisesRegex(ValueError, "Duplicate or missing Johto pickup flag"):
                    linked_pickup_owners(tree, receipt)
