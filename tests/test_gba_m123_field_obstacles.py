"""Asset-free regression tests for M5 field placement."""
import unittest

from tools.ds_to_gba.field_obstacles_m5 import CUT, PUSH, SMASH, TURNBACK, match_legacy, peak
from tools.ds_to_gba.rock_climb_m5 import RUNS, course


class FieldObstacles(unittest.TestCase):
    def test_match_by_action_and_donor_order(self):
        actions = ["HorizonM85_Resident", SMASH, CUT, "Common_EventScript_FindItem", SMASH]
        events = [dict(script=s, x=i, y=0) for i, s in enumerate(actions)]
        donor = dict(object_events=[
            dict(script="HoneyTree", graphics_id="OBJ_EVENT_GFX_CUTTABLE_TREE", x=1, y=1),
            dict(script=CUT, x=15, y=8), dict(script=SMASH, x=5, y=19),
            dict(script=PUSH, x=3, y=9), dict(script=SMASH, x=5, y=12),
        ])
        self.assertEqual(match_legacy("test", events, donor), [
            (3, CUT, 15, 8), (2, SMASH, 5, 19), (None, PUSH, 3, 9), (5, SMASH, 5, 12)])
        self.assertEqual([o["script"] for o in events], actions)

    def test_never_repurpose_surplus_local_ids(self):
        with self.assertRaisesRegex(ValueError, "unmatched original obstacle"):
            match_legacy("test", [dict(script=CUT)], dict(object_events=[dict(script=PUSH, x=2, y=1)]))

    def test_viewport_includes_both_edges(self):
        self.assertEqual(peak([(0, 0), (19, 16), (20, 17), (0, 16)]), 3)
        self.assertEqual(peak([(0, 0), (20, 0), (0, 17), (20, 17)]), 1)
        self.assertNotIn((7, 11), TURNBACK["TurnbackCave_Room2"])
        self.assertEqual(peak([*TURNBACK["TurnbackCave_Room2"], (7, 11)]), 12)
        self.assertEqual(peak(TURNBACK["TurnbackCave_Room3"]), 12)

    def test_cliffs_are_straight_and_landings_clear(self):
        self.assertEqual(sum(map(len, RUNS.values())), 49)
        for name, routes in RUNS.items():
            cells = [p for route in routes for p in course(route)[1:-1]]
            self.assertEqual(len(set(cells)), len(cells), name)
            for route in routes:
                track = course(route)
                self.assertGreaterEqual(len(track), 3)
                self.assertTrue({track[0], track[-1]}.isdisjoint(cells), name)
                for a, b in zip(track, track[1:]):
                    self.assertEqual(sum(abs(i-j) for i, j in zip(a, b)), 1)
        for invalid in ((0, 0, 0, 0), (1, 0, 0, 0), (0, 0, 2, 1)):
            with self.assertRaises(ValueError):
                course(invalid)
