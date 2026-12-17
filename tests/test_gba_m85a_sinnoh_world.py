"""Contracts for M5 Sinnoh content, persistent allocations and directed placement."""

from collections import Counter
import json
import os
from pathlib import Path
import re
import unittest

from tools.ds_to_gba import sinnoh_m85a_content as content
from tools.ds_to_gba.sinnoh_living_m5 import BLOCKED_TEXT, FIRST_PERSON_SIGN, SWIMMERS, SinnohFloor
from tools.ds_to_gba.sinnoh_morti_map import EXPECTED_HORIZON_SINNOH_MAPS
from tools.ds_to_gba.sinnoh_reach_m5 import EntranceAudit, TravelGraph, border_entries, cleared_flag_sets

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = os.environ.get("HORIZON_M85_BUNDLE")


def grid(rows):
    blocks = {"#": 0x3400, ".": 0x3000, "L": 0x3438, "D": 0x3460, "W": 0x1015,
              "I": 0x3020, "C": 0x34EF, "H": 0x4000, "F": 0x1013, "K": 0x3480}
    width, height = len(rows[0]), len(rows)
    return width, height, tuple(blocks[ch] for row in rows for ch in row), tuple(range(512)), (), 512


class DirectedPlacementTests(unittest.TestCase):
    def test_one_way_ledge_preserves_each_source_independently(self):
        layout = grid(("#####", "..L..", "#####"))
        a, b = (0, 1), (4, 1)
        audit = EntranceAudit(layout, [a, b], [], {}, [])
        self.assertEqual(audit.stats["directed_pairs"], 1)
        self.assertIn(b, audit.reachable)
        self.assertEqual(audit.compare({(3, 1)})[1], (("warp", 0, a), ("warp", 1, b)))

    def test_duplicate_warp_coordinates_preserve_individual_indices(self):
        layout = grid((".....", ".....", "....."))
        audit = EntranceAudit(layout, [(0, 1), (0, 1), (4, 1)], [], {}, [])
        self.assertEqual(audit.stats["entrances"], 3)
        self.assertEqual(audit.stats["directed_pairs"], 6)
        self.assertIsNone(audit.compare({(2, 1)})[1])

    def test_connected_border_tests_each_passable_edge(self):
        layout = grid(("....", "....", "...."))
        target = grid(("#..#", "....", "...."))
        starts = dict(border_entries(layout, [("down", 0, target)]))
        self.assertEqual(set(starts.values()), {(1, 2), (2, 2)})
        self.assertEqual(EntranceAudit(layout, [], [("down", 0, target)], {}, []).stats["directed_pairs"], 2)

    def test_door_is_a_terminal_target_but_valid_arrival_source(self):
        layout = grid((".D.", "###", "..."))
        audit = EntranceAudit(layout, [(0, 0), (1, 0), (2, 0)], [], {}, [])
        self.assertEqual(audit.stats["directed_pairs"], 4)
        self.assertEqual(audit.compare({(0, 0)})[1][0], ("warp", 0, (0, 0)))

    def test_open_sea_does_not_replace_a_walkable_land_crossing(self):
        layout = grid(("WWWWW", ".....", "#####"))
        a, b = (0, 1), (4, 1)
        audit = EntranceAudit(layout, [a, b], [], {}, [])
        self.assertEqual(audit.stats["directed_pairs"], 2)
        self.assertIsNotNone(audit.compare({(2, 1)})[1])

    def test_surf_cannot_dismount_onto_elevation_four(self):
        layout = grid((".WH", "F##"))
        shore, sea, cliff, waterfall = (0, 0), (1, 0), (2, 0), (0, 1)
        audit = EntranceAudit(layout, [shore, cliff], [], {}, [])
        graph = TravelGraph(audit, set(), field_actions=True)
        self.assertIn(shore, graph.outgoing[sea])
        self.assertIn(sea, graph.outgoing[shore])
        self.assertNotIn(cliff, graph.outgoing[sea])
        self.assertNotIn(sea, graph.outgoing[cliff])
        self.assertNotIn(waterfall, graph.outgoing[shore])
        self.assertEqual(audit.stats["directed_pairs"], 0)

    def test_removing_story_actor_preserves_newly_open_corridor(self):
        layout = grid(("#####", ".....", "#####"))
        a, b = (0, 1), (4, 1)
        audit = EntranceAudit(layout, [a, b], [], {1: {(2, 1)}}, [], flags={1: 1})
        self.assertEqual(audit.stats["directed_pairs"], 0)
        self.assertIsNotNone(audit.compare({(3, 1)})[1])

    def test_independently_cleared_gate_exposes_blocked_connecting_path(self):
        layout = grid(("#######", "#...###", "#.#K###", ".......", ".#####.", ".......", "#######"))
        a, b = (0, 3), (6, 3)
        gates = {1: {(3, 3)}, 2: {(3, 5)}}
        added = {(2, 3)}
        # The upper gate stays interactable via the counter when both gates
        # are closed. The lower corridor is a bypass when both are open.
        for objects in (gates, {}):
            self.assertIsNone(EntranceAudit(layout, [a, b], [], objects, []).compare(added)[1])
        audit = EntranceAudit(layout, [a, b], [], gates, [], flags={1: 10, 2: 20})
        self.assertEqual(audit.stats["obstacle_states"], 4)
        self.assertEqual(audit.compare(added)[1], (("warp", 0, a), ("warp", 1, b)))
        shared = EntranceAudit(layout, [a, b], [], gates, [], flags={1: 10, 2: 10})
        self.assertEqual(shared.stats["obstacle_states"], 2)
        self.assertIsNone(shared.compare(added)[1])

    def test_large_flag_sets_check_individual_flags_pairs_and_extremes(self):
        flags = range(7)
        subsets = set(cleared_flag_sets(flags))
        self.assertEqual(len(set(cleared_flag_sets(range(6)))), 64)
        self.assertEqual(len(subsets), 30)
        self.assertIn((), subsets)
        self.assertIn((6,), subsets)
        self.assertIn((0, 6), subsets)
        self.assertIn(tuple(flags), subsets)

    def test_strength_reserves_standing_tiles_and_multi_step_destinations(self):
        layout = grid(("#######", ".......", "#######"))
        boulder = (3, 1)
        audit = EntranceAudit(layout, [(0, 1)], [], {1: {boulder}}, [], flags={1: 1}, boulders={boulder})
        self.assertIn(boulder, audit.strength_tiles)
        self.assertIn((2, 1), audit.strength_tiles)
        self.assertIn((6, 1), audit.strength_tiles)
        self.assertEqual(audit.compare({(6, 1)})[1], ("Strength corridor", (6, 1)))

    def test_directional_sign_approach_is_a_baseline_interaction(self):
        layout = grid((".....", ".....", "..#..", "....."))
        audit = EntranceAudit(layout, [(0, 0), (4, 0)], [], {}, [((2, 2), "UP")])
        self.assertEqual(audit.stats["baseline_interactions"], 2)
        self.assertEqual(audit.compare({(2, 3)})[1][1], ("sign", 0))

    def test_full_wander_range_is_checked_together(self):
        room = dict(id="MAP_TEST", object_events=[], bg_events=[], coord_events=[],
                    warp_events=[dict(x=0, y=2), dict(x=8, y=2)])
        terrain = grid(("#########", ".........", ".........", ".........", "#########"))
        floor = SinnohFloor(room, terrain, [])
        p, approach, _, motion, rx, ry = floor.place_object((4, 2), move=True)
        self.assertEqual(p, (4, 2))
        self.assertEqual((motion, rx, ry), ("WANDER_LEFT_AND_RIGHT", 1, 0))
        self.assertIn(approach, floor.reachable)
        self.assertIsNone(floor.audit.compare(floor.added)[1])


class SinnohContentTests(unittest.TestCase):
    def test_all_authored_maps_are_linked(self):
        names = set(EXPECTED_HORIZON_SINNOH_MAPS)
        self.assertEqual(len(names), 355)
        used = content.RESIDENTS.keys() | content.NEW_RESIDENTS.keys() | content.STORY_RESIDENTS.keys() | content.SIGNS.keys()
        used |= {row[1] for row in (*content.TRAINERS, *content.PICKUPS)}
        self.assertLessEqual(used, names)
        self.assertFalse(any(name.startswith("DISTORTION_WORLD_") for name in used))

    def test_residents_are_local_and_canon_consistent(self):
        lines = [text for rows in content.RESIDENTS.values() for text in rows]
        lines.extend(text for rows in content.NEW_RESIDENTS.values() for _, _, _, text in rows)
        lines.extend(text for _, rows in content.STORY_RESIDENTS.values() for pair in rows for text in pair)
        self.assertEqual(len(lines), len(set(lines)))
        for text in lines:
            self.assertIsNone(BLOCKED_TEXT.search(text), text)
        self.assertEqual(set(content.STORY_RESIDENTS).intersection({"LAKE_VALOR_DRAINED", "SPEAR_PILLAR"}),
                         {"LAKE_VALOR_DRAINED", "SPEAR_PILLAR"})
        self.assertNotEqual(*content.WINDWORKS_FAMILY)

    def test_sign_language_is_separate_from_resident_language(self):
        signs = [text for rows in content.SIGNS.values() for _, _, _, text in rows]
        self.assertGreaterEqual(len(signs), 80)
        for text in signs:
            self.assertIsNone(FIRST_PERSON_SIGN.search(text), text)
        for utterance in ("I'll check the gate", "The gate is mine", "Our Gym", "Come with us"):
            self.assertIsNotNone(FIRST_PERSON_SIGN.search(utterance), utterance)

    def test_route_trainers_reserve_story_gym_and_legacy_slots(self):
        trainer_ids = [row[0] for row in content.TRAINERS]
        self.assertEqual(trainer_ids, list(range(1972, 2020)))
        self.assertFalse(set(trainer_ids) & (set(range(1904, 1946)) | set(range(1967, 1972)) | {2767}))
        self.assertEqual([tid - 1904 + 1 for tid in (trainer_ids[0], trainer_ids[-1])], [69, 116])
        swimmers = {row[1] for row in content.TRAINERS if content.ROLES[row[3]][0] in SWIMMERS}
        self.assertEqual(swimmers, {"Route219", "ROUTE_220", "ROUTE_223"})
        routes = {int(match[1]) for row in content.TRAINERS if (match := re.match(r"(?:Route|ROUTE_)(\d+)", row[1]))}
        self.assertEqual(routes, set(range(201, 224)))

    def test_pickups_reserve_permanent_unique_flags(self):
        flags = [row[0] for row in content.PICKUPS]
        self.assertEqual(flags, list(range(0x8E5, 0x917)))
        self.assertEqual(len(flags), 50)
        self.assertTrue(all(flag < 0x920 for flag in flags))

    def test_installation_runs_after_opening_and_existing_regions(self):
        source = (ROOT / "tools/ds_to_gba/world_championship_m5.py").read_text()
        self.assertLess(source.index("    install_opening(tree)"), source.index("    report[\"sinnoh_living\"]"))
        self.assertLess(source.index("johto_parity_m5.install("), source.index("sinnoh_parity_m5.install("))
        native = (ROOT / "engine/gba/horizon_gba_m5.c").read_text()
        self.assertLess(native.index("#ifdef HORIZON_M5_WORLD"), native.index("horizon_m85_sinnoh_objects.h"))

    @unittest.skipUnless(BUNDLE, "set HORIZON_M85_BUNDLE to audit the built M5 receipt")
    def test_published_receipt_covers_all_maps_and_roles(self):
        receipt = json.loads((Path(BUNDLE) / "receipt.json").read_text())
        result = receipt["conversion"]["m5_world"]["sinnoh_living"]
        self.assertEqual((result["map_count"], result["retired"]), (355, 596))
        projection = receipt["conversion"]["m5_world"]["sinnoh_parity"]
        self.assertEqual(len(projection["moved"]), 5)
        self.assertEqual(len(projection["retired"]), 7)
        self.assertEqual(len(projection["actors"]), 647)
        self.assertLessEqual(projection["viewport_peak"], 16)
        self.assertLessEqual(projection["palette_peak"], 14)
        self.assertGreater(projection["directed_pairs"], 13000)
        self.assertLessEqual(projection["max_line_px"], 208)
        humans = result["actors"]
        self.assertEqual(len([row for row in humans if "baseline_range" in row]) + len(result["pokemon"]), 596)
        self.assertEqual(result["sprite_counts"], Counter(row["graphics_id"] for row in humans))
        self.assertEqual(result["wanderers"], sum("WANDER" in row["movement_type"] for row in humans))
        self.assertEqual(set(result["reach"]), set(result["obj_palettes"]))
        self.assertLessEqual(max(result["obj_palettes"].values()), 14)
        self.assertLessEqual(result["max_line_px"], 208)
        self.assertEqual(receipt["measured"]["save_block1_headroom_after_hzsv_bytes"], 1728)


if __name__ == "__main__":
    unittest.main()
