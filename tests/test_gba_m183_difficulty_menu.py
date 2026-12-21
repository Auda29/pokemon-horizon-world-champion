"""M5 target, party offsets, caps and option independence with a live host HZSV."""

import ctypes
from pathlib import Path
import subprocess
import tempfile
import unittest

GBA = Path(__file__).resolve().parents[1] / "engine/gba"
BASE = (5, 9, 13, 17, 21, 25, 29, 33, 37, 38, 39, 40, 42, 43, 44, 45, 47,
        48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 62, 63, 64, 66)
DELTAS = (0, -3, 4, 8)


class Difficulty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        library = Path(directory.name) / "difficulty.so"
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                        "-DHORIZON_HOST_TEST", "-DHORIZON_M5_WORLD", "-I", GBA, "-I", GBA / "include",
                        *(GBA / f"horizon_gba_{name}.c" for name in ("rules", "world", "save", "m5")),
                        "-o", library], check=True)
        cls.lib = ctypes.CDLL(str(library))
        for name in ("HorizonSave_GetDifficulty", "HorizonSave_SetDifficulty", "HorizonSave_GetFollowerHidden",
                     "HorizonSave_GetExpShareEnabled", "HorizonM5_WorldTrainerLevel"):
            getattr(cls.lib, name).restype = ctypes.c_uint8

    def setUp(self):
        self.lib.HorizonSave_InitNewGame(1)

    def test_all_targets_and_parties(self):
        level = self.lib.HorizonRules_OpponentLevel
        for mode, delta in enumerate(DELTAS):
            self.assertTrue(self.lib.HorizonSave_SetDifficulty(mode))
            bonus = max(0, delta)
            for b in range(33):
                for q in range(4):
                    with self.subTest(mode=mode, badges=b, qualifications=q):
                        t, preview = (max(5, (78 if q == 3 else BASE[i]+4*q) + delta)
                                      for i in (b, min(b+1, 32)))
                        if b >= 24:
                            preview = min(preview, t+1)
                        self.assertEqual(self.lib.HorizonRules_Target(b, q), t)
                        cap = min(72, 60 + 3*max(0, b-19)) + bonus
                        aces = (t, min(76+bonus, t+3), t+7, min(85+bonus, t+11), min(80+bonus, t+15), t+2)
                        for distance in range(4):
                            for role, ace in enumerate(aces):
                                self.assertEqual(level(b, q, role, 0, distance), ace-distance)
                            self.assertEqual(level(b, q, 1, 1, distance), min(cap, preview+3)-distance)
                        for distance in range(11):
                            self.assertEqual(level(b, q, 6, 0, distance), 90+delta-distance)
                        legendary = self.lib.HorizonRules_LegendaryLevel
                        self.assertEqual(legendary(b, q, 47, 6, 85), min(85, max(47, t+6)))
                        self.assertEqual(legendary(b, q, 1, 0xffffffff, 0xffffffff), 100)
            self.assertEqual(self.lib.HorizonRules_Target(33, 0), -1)
            self.assertEqual(level(32, 3, 6, 0, 11), -1)

    def test_first_clear_transition(self):
        for mode, delta in enumerate(DELTAS):
            self.lib.HorizonSave_SetDifficulty(mode)
            for q in range(4):
                levels = [self.lib.HorizonRules_OpponentLevel(b, q, 1, 1, 0) for b in range(19, 26)]
                self.assertTrue(all(0 <= y-x <= 3 for x, y in zip(levels, levels[1:])), (mode, q, levels))
                if q == 2:
                    self.assertEqual(levels, [min(60+max(0, delta), 62+delta)]
                                     + [base+delta for base in (63, 65, 66, 67, 68, 69)])

    def test_permanent_rewards_use_unmodified_career_progress(self):
        from tools.ds_to_gba.johto_m93_legendaries import BOX_ENCOUNTERS
        from tools.ds_to_gba.kanto_legendaries_m5 import ENCOUNTERS
        from tools.ds_to_gba.regional_services_m5 import MART_TIERS

        rules = self.lib
        starter = rules.HorizonRules_StarterLevel
        starter.restype = ctypes.c_uint8
        for mode in range(4):
            rules.HorizonSave_SetDifficulty(mode)
            for badges in range(33):
                for seals in range(4):
                    base = 78 if seals == 3 else BASE[badges] + 4*seals
                    target = rules.HorizonRules_BaseTarget(badges, seals)
                    self.assertEqual(target, base)
                    self.assertEqual(starter(badges, seals, False), 5)
                    self.assertEqual(starter(badges, seals, True), max(5, min(30, base-20)))
                    for row, floor, offset in ((BOX_ENCOUNTERS[1], 45, 5), (ENCOUNTERS[0], 53, 6)):
                        self.assertEqual(rules.HorizonRules_BoundedLevel(target, *row.tier),
                                         min(70, max(floor, base+offset)))
            for badges, unlocked in ((2, False), (3, False), (4, True)):
                target = rules.HorizonRules_BaseTarget(badges, 0)
                self.assertEqual(any("LINKING_CORD" in stock for tier, stock in MART_TIERS.items()
                                     if tier <= target), unlocked)
            target = rules.HorizonRules_BaseTarget(32, 3)
            growth = (ctypes.c_uint32 * 101)(*(i**3 for i in range(101)))
            credit = ctypes.c_uint32(49)
            self.assertEqual(rules.HorizonRules_DaycareGain(78**3, 78, target, 50, ctypes.byref(credit), growth), 1)
            self.assertEqual(credit.value, 0)
        self.assertEqual(rules.HorizonRules_BaseTarget(33, 0), -1)
        self.assertEqual(rules.HorizonRules_BaseTarget(32, 4), -1)

    def test_world_rosters(self):
        def bracket():
            return [self.lib.HorizonM5_WorldTrainerLevel(tid, slot, 6)
                    for tid in range(2927, 2933) for slot in range(6)]
        normal = bracket()
        self.assertEqual((min(normal), max(normal)), (80, 90))
        for mode, delta in enumerate(DELTAS):
            self.lib.HorizonSave_SetDifficulty(mode)
            self.assertEqual(bracket(), [level+delta for level in normal])

    def test_legacy_defaults_and_persistence(self):
        save = self.lib
        self.assertEqual((save.HorizonSave_GetDifficulty(), save.HorizonSave_GetFollowerHidden()), (0, 0))
        save.HorizonSave_SetExpShareEnabled(1)
        for mode in range(4):
            for hidden in (1, 0):
                save.HorizonSave_SetFollowerHidden(hidden)
                self.assertTrue(save.HorizonSave_SetDifficulty(mode))
                self.assertFalse(save.HorizonSave_SetDifficulty(4))
                save.HorizonSave_PrepareForCommit()
                self.assertEqual(save.HorizonSave_ValidateLoaded(), 0)
                self.assertEqual(save.HorizonSave_GetDifficulty(), mode)
                self.assertEqual(save.HorizonSave_GetFollowerHidden(), hidden)
                self.assertEqual(save.HorizonSave_GetExpShareEnabled(), 1)
