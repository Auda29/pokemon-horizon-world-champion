"""Asset-free checks for late Gyms, first-title delivery and M5 art."""
import ctypes
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.ds_to_gba import dungeons_m165 as art, world_championship_m5 as stadium

ROOT = Path(__file__).resolve().parents[1]
GBA = ROOT / "engine/gba"


class LateGame(unittest.TestCase):
    def test_badges_before_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp) / "rules.so"
            subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                            "-DHORIZON_HOST_TEST", "-DHORIZON_M5_WORLD", "-I", GBA, "-I", GBA / "include",
                            *(GBA / f"horizon_gba_{name}.c" for name in ("rules", "world", "save", "m5")),
                            "-o", lib], check=True)
            rules = ctypes.CDLL(str(lib))
            rules.HorizonSave_InitNewGame(1)
            level = rules.HorizonRules_OpponentLevel
            for badges, seals, target, ace in ((23, 2, 63, 67), (24, 0, 56, 60), (24, 2, 64, 68),
                                                (31, 0, 64, 68), (31, 2, 72, 72)):
                self.assertEqual(rules.HorizonRules_Target(badges, seals), target)
                self.assertEqual(level(badges, seals, 1, 1, 0), ace)
            self.assertEqual(level(32, 2, 1, 0, 0), 76)
            for mode, bonus in ((0, 0), (2, 4), (3, 8)):
                rules.HorizonSave_SetDifficulty(mode)
                self.assertEqual([level(n, 2, 1, 1, 0) for n in range(19, 25)],
                                 [n + bonus for n in (60, 63, 65, 66, 67, 68)])
            for mode, first, last in ((1, 65, 72), (2, 72, 76), (3, 76, 80)):
                rules.HorizonSave_SetDifficulty(mode)
                self.assertEqual(level(24, 2, 1, 1, 0), first)
                self.assertEqual(level(31, 2, 1, 1, 0), last)

    def test_receipt_and_ceremony(self):
        script = stadium.stadium_common_scripts()
        record = script.split("HorizonWorld_Record:")[1].split("HorizonWorld_DefenseCeremony:")[0]
        self.assertLess(record.index("SpecialPrepareHall"), record.index("call_if_eq VAR_RESULT, 1, HorizonWorld_ClaimGifts"))
        self.assertLess(record.index("CrownText"), record.index("SpecialPlayHall"))
        self.assertNotIn("RewardFull", record)
        claim = script.split("HorizonWorld_ClaimGifts:")[1].split("HorizonWorld_CheerRight:")[0]
        self.assertIn("SpecialClaimGifts", claim)
        self.assertIn("RewardFullText", claim)
        self.assertNotIn("SpecialPrepareHall", claim)
        self.assertNotIn("HorizonWorld_Close", claim)

    def test_palette_contrast(self):
        for colors in (art.RIFT, art.FINAL):
            self.assertEqual(len(colors), 16)
            self.assertTrue(all(0 <= c < 32 for rgb in colors for c in rgb))
            self.assertLess(sum(colors[15]), 25)
            self.assertGreater(sum(colors[3]), 55)
        self.assertGreater(art.RIFT[3][2], art.RIFT[3][0])
        self.assertGreater(art.FINAL[3][0], art.FINAL[3][2])

    def test_seal_and_tactics(self):
        source = stadium.stadium_common_scripts()
        self.assertIn("HorizonM5_GetMissingQualificationMask", source)
        self.assertIn("HorizonWorld_SealGreeting", source)
        self.assertIn("HorizonWorld_ChampionBoard", source)
        for word in ("held items", "status", "hazards", "switching"):
            self.assertIn(word, stadium.STADIUM_COHESION_TEXT["HorizonWorld_RulesText"])
