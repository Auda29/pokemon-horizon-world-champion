"""Asset-free checks for the M5 progression split and the frozen profiles."""

import ctypes
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.gba_gen_m5 import campaign_rosters

ROOT = Path(__file__).resolve().parents[1]
GBA = ROOT / "engine/gba"
RULES = json.loads((ROOT / "content/rules/trainers.json").read_text())
EARLY = [5, 9, 13, 17, 21, 25, 29, 33, 37, 38, 39, 40, 42, 43, 44, 45, 47]
M5 = EARLY + [48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 62, 63, 64, 66]
FROZEN = EARLY + [47, 48, 49, 50, 50, 51, 52, 53, 53, 54, 54, 55, 55, 56, 56, 57]


class Balance(unittest.TestCase):
    def check_rules(self, m5):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp) / "rules.so"
            flags = ["-DHORIZON_M5_WORLD"] if m5 else []
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                            "-DHORIZON_HOST_TEST", *flags, "-I", GBA, "-I", GBA / "include",
                            GBA / "horizon_gba_rules.c", "-o", lib], check=True)
            rules = ctypes.CDLL(str(lib))
            target = rules.HorizonRules_Target
            level = rules.HorizonRules_OpponentLevel
            target.restype = level.restype = ctypes.c_uint32
            base, step = (M5, 4) if m5 else (FROZEN, 2)
            for b in range(33):
                for q in range(4):
                    with self.subTest(badges=b, qualifications=q):
                        t = 78 if q == 3 else base[b] + step*q
                        preview = 78 if q == 3 else base[min(b+1, 32)] + step*q
                        if m5 and b >= 24:
                            preview = min(preview, t+1)
                        cap = 60 if not m5 else min(72, 60 + 3*max(0, b-19))
                        self.assertEqual(target(b, q), t)
                        for distance in range(4):
                            for role, ace in enumerate((t, min(76 if m5 else 60, t+3), t+7,
                                                        min(85 if m5 else 100, t+11), min(80, t+15), t+2)):
                                self.assertEqual(level(b, q, role, False, distance), ace-distance)
                            self.assertEqual(level(b, q, 1, True, distance), min(cap, preview+3)-distance)
                        if m5:
                            for floor, cap in ((45, 80), (70, 85)):
                                self.assertEqual(rules.HorizonRules_LegendaryLevel(b, q, floor, 6, cap),
                                                 min(cap, max(floor, t+6)))
            self.assertEqual(target(33, 0), 0xFFFFFFFF)
            self.assertEqual(target(0, 4), 0xFFFFFFFF)

    def test_m5_rules(self):
        self.assertEqual(RULES["m5"], dict(target_by_badges=M5, qualification_step=4,
                                           gym_cap=60, gym_cap_badges_20_to_23=[63, 66, 69, 72],
                                           gym_cap_from_24_badges=72, gym_preview_step_from_24_badges=1,
                                           gym_rematch_cap=76, champion_cap=85))
        self.assertTrue(all(1 <= y-x <= 4 for x, y in zip(M5, M5[1:])))
        self.check_rules(True)

    def test_frozen_rules(self):
        self.assertEqual(RULES["qualification_step"], 2)
        self.assertEqual(RULES["target_anchors"], [[b, FROZEN[b]] for b in (0, 1, 8, 16, 24, 32)])
        self.check_rules(False)

    def test_galactic_teams(self):
        original = {t["global_id"]: t["teams"] for t in RULES["sinnoh_trainers"]}
        teams = {t["global_id"]: t["teams"] for t in campaign_rosters()["sinnoh_trainers"]}
        for tid, ace in ((1922, 432), (1924, 435)):
            self.assertEqual(teams[tid][:2], original[tid][:2])
            self.assertEqual(len(teams[tid]), 5)
            for team in teams[tid]:
                self.assertEqual(team[-1], ace)
                self.assertEqual(len(team), len(set(team)))
                self.assertTrue(all(1 <= species <= 493 for species in team))
