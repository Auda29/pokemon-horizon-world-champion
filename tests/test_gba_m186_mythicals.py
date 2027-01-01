"""Asset-free checks for the M18.6 ledger, quest tiers and append-only suffix."""

import ctypes
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

from tools.ds_to_gba import mythicals_m186 as quests
from tools.ds_to_gba.interiors_m166 import IDS as PREVIOUS

GBA = Path(__file__).resolve().parents[1] / "engine/gba"


class Mythicals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        library = Path(temp.name) / "mythicals.so"
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                        "-DHORIZON_HOST_TEST", "-DHORIZON_M5_WORLD", "-I", GBA, "-I", GBA / "include",
                        *(GBA / f"horizon_gba_{name}.c" for name in ("rules", "world", "m5")),
                        "-x", "c", "-", "-o", library], check=True, text=True,
                       input='#include "horizon_gba_save.c"\nconst u8 *record(void) { return LiveBuffer(); }')
        cls.lib = ctypes.CDLL(str(library))
        cls.lib.record.restype = ctypes.POINTER(ctypes.c_ubyte)
        cls.lib.HorizonSave_GetMythicalFlag.restype = ctypes.c_ubyte
        cls.lib.HorizonSave_SetMythicalFlag.restype = ctypes.c_ubyte

    def test_receipts_and_reserved_bytes(self):
        names = "MEW CELEBI JIRACHI DEOXYS MANAPHY DARKRAI SHAYMIN ARCEUS".split()
        keys = names + [s+"_UNLOCKED" for s in names if s != "MANAPHY"]
        keys += ["DRAGONS_DEN_TAG", "GIOVANNI_TIME_TRAVEL", "SINJOH_CREATION", "SPIKY_EARED_PICHU"]
        keys += ["FIGHT_AREA_TAG", "STARK_EPILOGUE"]
        header = (GBA / "include/horizon_gba_save.h").read_text()
        self.assertEqual(re.findall(r"HORIZON_MYTHICAL_(\w+) = (\d+),", header),
                         [(name, str(i)) for i, name in enumerate(keys)])
        save = self.lib
        save.HorizonSave_InitNewGame(1)
        raw = save.record()
        self.assertEqual(raw[479:483], [0]*4)
        for i in range(len(keys)):
            self.assertTrue(save.HorizonSave_SetMythicalFlag(i, 1))
            save.HorizonSave_PrepareForCommit()
            self.assertEqual(save.HorizonSave_ValidateLoaded(), 0)
            self.assertEqual(int.from_bytes(raw[479:483], "little"), (2 << i)-1)
            self.assertTrue(save.HorizonSave_GetMythicalFlag(i))
        reserved = [17, 113, 209, 305, 407, *range(277, 304), *range(483, 512)]
        self.assertEqual([raw[i] for i in reserved], [0]*61)
        self.assertFalse(save.HorizonSave_SetMythicalFlag(32, 1))

    def test_all_tiers_and_modes(self):
        self.assertEqual(set(quests.WILD), {"Mew", "Celebi", "Jirachi", "Deoxys", "Darkrai", "Shaymin", "Arceus"})
        tiers = {"Darkrai": (60, 5, 84), "Deoxys": (52, 6, 70), "Arceus": (80, 10, 90)}
        self.lib.HorizonSave_InitNewGame(0)
        for name, (_, _, tier, _) in quests.WILD.items():
            self.assertEqual(tier, tiers.get(name, (50, 3, 82)))
            floor, offset, cap = tier
            for mode in range(4):
                for badges in range(33):
                    for qualifications in range(4):
                        self.lib.HorizonSave_SetDifficulty(0)
                        base = self.lib.HorizonRules_Target(badges, qualifications)
                        self.lib.HorizonSave_SetDifficulty(mode)
                        actual = self.lib.HorizonRules_MythicalLevel(badges, qualifications, *tier)
                        self.assertEqual(actual, min(cap, max(floor, base+offset)))

    def test_map_suffix(self):
        self.assertEqual(max(PREVIOUS.values())+1, 0x543B)
        self.assertEqual(quests.IDS, {"MAP_KANTO_CINNABAR_MANSION_1F": 0x4F05,
                                      "MAP_SINNOH_NEWMOON_ISLAND_FOREST": 0x543B,
                                      "MAP_SINNOH_FLOWER_PARADISE": 0x543C,
                                      "MAP_SINNOH_HALL_OF_ORIGIN": 0x543D})
        for _, arrival, exits, _back, _prompt in quests.PATHS.values():
            self.assertIn(arrival[0], exits)
