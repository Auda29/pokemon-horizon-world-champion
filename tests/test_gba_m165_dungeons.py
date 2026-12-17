"""M5 header policy, puzzle geometry, flag ownership and linked cartridge."""

from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest

from tools.ds_to_gba.donor_items_m5 import BANKS, reserved_flags
from tools.ds_to_gba.dungeons_m165 import (BOULDERS, DARK, FLAGS, LEAGUE, LIFTS, SNOW, STOPS, headers,
                                            trigger, vermilion)
from tools.ds_to_gba.services_m163 import SHOPS

ROOT = Path(__file__).resolve().parents[1]


def converted(name, kind="INDOOR"):
    room = dict(map_type="MAP_TYPE_" + kind, show_map_name=False, requires_flash=False,
                battle_scene="MAP_BATTLE_SCENE_NORMAL", weather="WEATHER_NONE")
    headers(name, room)
    return room


class DungeonTests(unittest.TestCase):
    def test_darkness_and_caves(self):
        self.assertEqual(len(DARK), 7)
        for name in DARK:
            room = converted(name, "UNDERGROUND")
            self.assertTrue(room["requires_flash"] and room["show_map_name"])
        for name in ("Johto_IcePath_B1F", "Johto_TohjoFalls", "Sinnoh_VERITY_CAVERN", "Sinnoh_VALOR_CAVERN",
                     "Sinnoh_ACUITY_CAVERN", "Sinnoh_IRON_ISLAND_B1F_LEFT", "Sinnoh_MT_CORONET_B1F"):
            room = converted(name)
            self.assertEqual(room["map_type"], "MAP_TYPE_UNDERGROUND")
            self.assertTrue(room["show_map_name"])
            self.assertFalse(room["requires_flash"])

    def test_interiors_and_summit(self):
        for name in ("Route2_House_Frlg", "Johto_NewBarkTown_ElmLab", "Sinnoh_IRON_ISLAND_HOUSE"):
            room = converted(name)
            self.assertEqual(room["map_type"], "MAP_TYPE_INDOOR")
            self.assertFalse(room["show_map_name"] or room["requires_flash"])
        self.assertEqual(len(SNOW), 6)
        for name in SNOW:
            room = converted(name, "ROUTE")
            self.assertEqual(room["map_type"], "MAP_TYPE_ROUTE")
            self.assertEqual(room["weather"], "WEATHER_SNOW")
        for name in ("Sinnoh_TurnbackCave_Entrance", "Sinnoh_MT_CORONET_B1F",
                     *(f"Sinnoh_ROUTE_209_LOST_TOWER_{n}F" for n in range(3, 6))):
            self.assertEqual(converted(name)["weather"], "WEATHER_FOG_HORIZONTAL")
        self.assertEqual(converted("Sinnoh_ROUTE_209_LOST_TOWER_2F")["weather"], "WEATHER_NONE")
        self.assertEqual(converted("Sinnoh_Route228")["weather"], "WEATHER_SANDSTORM")
        for name in ("Sinnoh_Route227", "Sinnoh_StarkMountain"):
            self.assertEqual(converted(name)["weather"], "WEATHER_VOLCANIC_ASH")

    def test_gym_and_league_scenes(self):
        self.assertEqual(len(LEAGUE), 10)
        self.assertEqual(len(set(LEAGUE.values())), 5)
        for name in LEAGUE:
            self.assertNotEqual(converted(name)["battle_scene"], "MAP_BATTLE_SCENE_NORMAL")
        for name in ("Johto_AzaleaTown_GymArena", "Sinnoh_HEARTHOME_CITY_GYM_TRAINER_ROOM_2"):
            self.assertEqual(converted(name)["battle_scene"], "MAP_BATTLE_SCENE_GYM")

    def test_object_and_hole_owners_are_independent(self):
        self.assertEqual(len(set(FLAGS.values())), 20)
        self.assertTrue(set(FLAGS.values()) <= set(BANKS["johto"]) & reserved_flags())
        for first, locations in (("Boulder", BOULDERS), ("Drop", STOPS)):
            self.assertEqual(len(set(locations)), 4)
            self.assertEqual([FLAGS[first+str(i)] for i in range(4)], list(range(FLAGS[first+"0"], FLAGS[first+"0"]+4)))
        self.assertEqual(SHOPS["Stones"].split().count("PRISM_SCALE"), 1)

    def test_lifts_are_reversible_and_unambiguous(self):
        room = {"coord_events": []}
        for i, (a, b) in enumerate(LIFTS):
            self.assertNotEqual(a[0] == b[0], a[1] == b[1])
            for side, point in enumerate((a, b)):
                trigger(room, *point, f"Lift{i}_{side}")
        self.assertEqual(len({(e["x"], e["y"]) for e in room["coord_events"]}), 8)
        self.assertEqual(len({e["script"] for e in room["coord_events"]}), 8)

    def test_missing_can_rejected(self):
        room = {"bg_events": [dict(x=x, y=y) for y in (10, 12, 14) for x in range(1, 10, 2)][1:]}
        with self.assertRaisesRegex(ValueError, "bin grid"):
            vermilion(None, room, lambda *_: None, None)

    def test_linked_cartridge(self):
        bundle = os.environ.get("HORIZON_M165_BUNDLE")
        if not bundle:
            folder = Path(os.environ.get("HORIZON_GBA_WORK_ROOT", ROOT / ".local")) / "artifacts/gba"
            latest = folder / "latest.json"
            if not latest.is_file():
                self.skipTest("No local M5 release")
            bundle = folder / json.loads(latest.read_text())["path"]
            if "m165" not in json.loads((bundle/"receipt.json").read_text())["conversion"].get("m5_world", {}):
                self.skipTest("Latest local release predates M16.5")
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, ROOT/"tools/gba_m165_verify.py", "--bundle", bundle,
                            "--case", "audit", "--out", out], check=True, cwd=ROOT)


if __name__ == "__main__":
    unittest.main()
