"""Exercise the M3 policy with the real engine and packed map IDs."""
import ctypes as c
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import gba_build

ROOT = gba_build.ROOT
ENGINE = ROOT / "engine/gba"
ARRIVAL = (0x4B00, 0x4C00, 0x1928, 0x4D00)
PIER = (0x4B01, 0x2500, 0x0013, 0x4D01)
MAPS = ((0x4B00, 0x4B01, 0x4B02), (0x2500, 0x2603, 0x4C01), (0x0013, 0x1928), (0x4D00, 0x4D01, 0x4D0A))
AUTHORIZED, PROLOGUE, PASS = 224, 228, 248


class FourRegionPolicy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory(prefix="m3-policy-") as tmp:
            stage = Path(tmp)
            # The m3 world table uses the generated map macros. Use the compiled
            # IDs checked independently by the native map suite.
            (stage / "horizon_m3_maps.h").write_text(
                "#define HORIZON_M3_KANTO_MAP_LIST(X) X(0x2603, 0x02000103) X(0x4C01, 0x02000104)\n"
                "#define HORIZON_M3_SINNOH_MAP_LIST(X) X(0x4D0A, 0x0400010A)\n"
            )
            (stage / "horizon_johto_maps.h").write_text(
                "#define HORIZON_JOHTO_MAP_LIST(X) X(0x4B02, 0x01000100)\n"
            )
            lib = stage / "m3.so"
            subprocess.run([os.environ.get("CC", "cc"), "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
                            "-DHORIZON_HOST_TEST", "-DHORIZON_M3_HUB", "-DHORIZON_JOHTO_MAPS",
                            "-I", ENGINE / "include", "-I", stage,
                            *(ENGINE / f"horizon_gba_{name}.c" for name in
                              ("m3", "world", "save", "entry", "field_actions")), "-o", lib], check=True)
            cls.core = c.CDLL(str(lib))
            cls.core.HorizonM3_MenuDestination.restype = c.c_uint8

    def start(self, home):
        self.core.HorizonSave_InitNewGame(home)
        self.assertTrue(self.core.HorizonEntry_InitFresh())
        self.assertTrue(self.core.HorizonEntry_Arrive(ARRIVAL[home]))
        self.assertTrue(self.core.HorizonEntry_DiscoverPier(PIER[home]))

    def badges(self, region, count):
        for badge in range(count):
            self.assertTrue(self.core.HorizonSave_GrantBadge(region, badge))

    def test_pass_requires_four_badges_and_home_professor(self):
        for home, away in ((0, 1), (1, 0)):
            with self.subTest(home=home):
                self.start(home)
                self.badges(home, 3)
                self.assertFalse(self.core.HorizonM3_GrantPass(home))
                self.assertEqual(self.core.HorizonEntry_Check(PIER[home], ARRIVAL[away]), 2)
                self.badges(home, 4)
                self.assertFalse(self.core.HorizonM3_GrantPass(away))
                self.assertEqual(self.core.HorizonEntry_Check(PIER[home], ARRIVAL[away]), 2)
                self.assertTrue(self.core.HorizonM3_GrantPass(home))
                self.assertTrue(self.core.HorizonSave_GetFlag(home, PASS))
                for region in range(4):
                    self.assertTrue(self.core.HorizonSave_GetFlag(region, AUTHORIZED))
                self.assertEqual(self.core.HorizonEntry_Check(PIER[home], ARRIVAL[away]), 0)

    def test_twelve_pairs_use_arrival_then_pier(self):
        for origin in range(4):
            for choice, destination in enumerate(r for r in range(4) if r != origin):
                with self.subTest(origin=origin, destination=destination):
                    self.start(1 if destination == 0 else 0)
                    home = self.core.HorizonSave_GetStartRegion()
                    self.badges(home, 4)
                    self.assertTrue(self.core.HorizonM3_GrantPass(home))
                    self.assertEqual(self.core.HorizonM3_MenuDestination(origin, choice), destination)
                    self.assertEqual(self.core.HorizonM3_MenuDestination(origin, 3), 255)
                    self.assertTrue(self.core.HorizonEntry_Arrive(ARRIVAL[origin]))
                    self.core.HorizonSave_SetFlag(origin, PROLOGUE, 1)
                    self.assertTrue(self.core.HorizonEntry_DiscoverPier(PIER[origin]))
                    self.assertEqual(self.core.HorizonEntry_RegionalDestination(destination), ARRIVAL[destination])
                    self.assertEqual(self.core.HorizonEntry_Check(PIER[origin], ARRIVAL[destination]), 0)
                    self.assertTrue(self.core.HorizonEntry_Arrive(ARRIVAL[destination]))
                    if destination in (2, 3):
                        self.assertFalse(self.core.HorizonEntry_DiscoverPier(PIER[destination]))
                    self.core.HorizonSave_SetFlag(destination, PROLOGUE, 1)
                    self.assertTrue(self.core.HorizonEntry_DiscoverPier(PIER[destination]))
                    self.assertEqual(self.core.HorizonEntry_RegionalDestination(destination), PIER[destination])
                    self.assertEqual(self.core.HorizonEntry_Check(PIER[origin], PIER[destination]), 0)

    def test_guest_can_return_without_pass_or_local_pier(self):
        for guest in range(4):
            home = 1 if guest == 0 else 0
            with self.subTest(guest=guest):
                self.start(home)
                self.core.HorizonSave_SetFlag(guest, AUTHORIZED, 1)
                self.assertTrue(self.core.HorizonEntry_Arrive(ARRIVAL[guest]))
                self.core.HorizonSave_SetFlag(guest, AUTHORIZED, 0)
                self.assertEqual(self.core.HorizonEntry_CheckReturn(ARRIVAL[guest], PIER[home]), 0)
                self.assertEqual(self.core.HorizonEntry_CheckReturn(ARRIVAL[guest], ARRIVAL[3 if guest != 3 else 2]), 3)
                self.assertEqual(self.core.HorizonEntry_RegionalDestination(guest), ARRIVAL[guest])

    def test_global_cut_without_local_badge_is_denied_on_compiled_maps(self):
        for owner, badge in enumerate((1, 1, 0, 1)):
            self.start(0)
            self.assertTrue(self.core.HorizonSave_GrantBadge(owner, badge))
            for packed in MAPS[owner]:
                self.assertFalse(self.core.HorizonField_CanUseActionInMap(0, packed >> 8, packed & 0xFF))
            self.core.HorizonSave_GrantFieldAction(0)
            for region, maps in enumerate(MAPS):
                for packed in maps:
                    with self.subTest(owner=owner, region=region, map=f"{packed:04X}"):
                        self.assertEqual(self.core.HorizonField_CanUseActionInMap(0, packed >> 8, packed & 0xFF),
                                         region == owner)

    def test_all_field_actions_match_badge_banks(self):
        # Cut, Fly, Surf, Strength, Flash, Rock Smash, Waterfall, Dive,
        # Whirlpool, Rock Climb, and Defog. None denotes an unsupported action.
        badges = (
            (1, 4, 3, 2, None, 0, 7, None, 6, None, None),
            (1, 2, 4, 3, None, 0, 6, None, 5, 7, None),
            (0, 5, 4, 3, 1, 2, 7, 6, None, None, None),
            (1, 3, 4, 5, None, 0, 7, None, None, 6, 2),
        )
        for owner in range(4):
            for earned in range(8):
                self.start(0)
                self.assertTrue(self.core.HorizonSave_GrantBadge(owner, earned))
                for action in range(11):
                    self.core.HorizonSave_GrantFieldAction(action)
                    for region, maps in enumerate(MAPS):
                        # Earth authorizes Rock Climb in both Kanto and Johto.
                        authorized = (region == owner and badges[region][action] == earned
                                      or (region, owner, action, earned) == (0, 1, 9, 7))
                        for packed in maps:
                            with self.subTest(owner=owner, earned=earned, action=action, map=f"{packed:04X}"):
                                self.assertEqual(self.core.HorizonField_CanUseActionInMap(
                                    action, packed >> 8, packed & 0xFF), authorized)

    def test_ordered_m3_patch_stack(self):
        lock = json.loads((ROOT / "config/gba-engine.lock.json").read_text())["base_engine"]
        upstream, _ = gba_build.private_paths(ROOT, lock)
        if not upstream.is_dir():
            self.skipTest("Private pinned engine unavailable")
        patches = sorted((ROOT / "patches/gba").glob("0[0-7]_*.patch"))
        self.assertEqual([p.name[:2] for p in patches], [f"{i:02}" for i in range(8)])
        gba_build.verify_upstream(upstream, lock["commit"])
        with tempfile.TemporaryDirectory(prefix="m3-patches-") as tmp:
            gba_build.prepare_tree(Path(tmp), upstream, lock["commit"], patches, {})
