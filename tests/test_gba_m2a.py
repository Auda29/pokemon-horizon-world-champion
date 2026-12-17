"""Host checks for the Hoenn alpha's HZSV state and layered integration."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine/gba"
sys.path.insert(0, str(ROOT / "tools"))
import gba_build


HOST_TEST = r"""
#include <assert.h>
#include "horizon_gba_entry.h"
#include "horizon_gba_m2a.h"

static bool8 Deliver(u16 species, void *unused)
{
    (void)unused;
    return species == 252;
}

int main(void)
{
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    assert(HorizonM2a_IsFrontierActive());
    assert(HorizonEntry_InitFresh());
    assert(HorizonEntry_Arrive(HORIZON_MAP_HOENN_TRUCK));
    assert(HorizonEntry_CheckHoennDock() == HORIZON_ENTRY_UNREACHED);
    assert(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN) == HORIZON_MAP_HOENN_TRUCK);
    assert(!HorizonEntry_DiscoverPier(HORIZON_MAP_HOENN_ROUTE104));
    assert(HorizonEntry_FinishTruck());
    assert(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_INTRO, 1));
    assert(HorizonEntry_Choose(HORIZON_REGION_HOENN, 1));
    assert(HorizonEntry_ReceiveStarter(HORIZON_REGION_HOENN, Deliver, 0));
    assert(HorizonEntry_RescueBirch());
    assert(HorizonEntry_CompletePrologue(HORIZON_REGION_HOENN));
    assert(HorizonEntry_CheckHoennDock() == HORIZON_ENTRY_LOCKED);
    assert(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN) == HORIZON_MAP_HOENN_ROUTE104);

    assert(!HorizonM2a_TryAnnounceCompletion(1));
    assert(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0));
    assert(HorizonEntry_CheckHoennDock() == HORIZON_ENTRY_LOCKED);
    assert(!HorizonM2a_TryAnnounceCompletion(0));
    assert(HorizonM2a_TryAnnounceCompletion(1));
    assert(!HorizonM2a_TryAnnounceCompletion(1));
    HorizonSave_PrepareForCommit();
    assert(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
    assert(HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED));
    assert(!HorizonM2a_TryAnnounceCompletion(1));

    for (u8 badge = 1; badge < 4; badge++)
        assert(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, badge));
    assert(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_AUTHORIZED, 1));
    assert(HorizonEntry_CheckHoennDock() == HORIZON_ENTRY_LOCKED);
    assert(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_PASS, 1));
    assert(HorizonEntry_CheckHoennDock() == HORIZON_ENTRY_OK);

    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
    {
        HorizonSave_InitNewGame(region);
        assert(HorizonM2a_IsFrontierActive() == (region == HORIZON_REGION_HOENN));
        assert(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0));
        assert(HorizonM2a_TryAnnounceCompletion(1) == (region == HORIZON_REGION_HOENN));
    }
    return 0;
}
"""


class HoennAlphaTest(unittest.TestCase):
    def test_host_state_and_travel_policy(self):
        with tempfile.TemporaryDirectory() as workspace:
            binary = Path(workspace) / "m2a"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                 "-DHORIZON_HOST_TEST", "-I", ENGINE / "include",
                 *(ENGINE / f"horizon_gba_{name}.c" for name in ("entry", "m2a", "save", "world")),
                 "-x", "c", "-", "-o", binary],
                input=HOST_TEST, text=True, check=True,
            )
            subprocess.run([binary], check=True)

    def test_patch_against_pinned_upstream(self):
        base = json.loads((ROOT / "config/gba-engine.lock.json").read_text())["base_engine"]
        upstream, _ = gba_build.private_paths(ROOT, base)
        if not upstream.is_dir():
            self.skipTest("Private pinned engine unavailable")
        pin = "79dd436920845ebc145577649de624f65298c209"
        self.assertEqual(base["commit"], pin)
        gba_build.verify_upstream(upstream, pin)
        directory = ROOT / "patches/gba"
        earlier = [next(directory.glob(f"{number:02}_*.patch")) for number in range(4)]
        with tempfile.TemporaryDirectory() as workspace:
            tree = Path(workspace)
            gba_build.prepare_tree(tree, upstream, pin, earlier, {})
            gba_build.apply_patches(tree, [directory / "04_hoenn_m2a_alpha.patch"])
            def dialogue(name):
                script = (tree / f"data/maps/{name}/scripts.inc").read_text()
                lines = re.findall(r'^\s*\.string "(.*)"', script, re.M)
                return re.sub(r"\s+", " ", re.sub(r"\\[nlp]|\$", " ", " ".join(lines))).lower()

            norman = dialogue("PetalburgCity_Gym")
            self.assertIn("four gym badges", norman)
            for phrase in ("dad:", "your father", "own child", "parent and child"):
                self.assertNotIn(phrase, norman)
            for house in ("Brendans", "Mays"):
                for floor in ("1F", "2F"):
                    name = f"LittlerootTown_{house}House_{floor}"
                    with self.subTest(map=name):
                        messages = dialogue(name)
                        for phrase in ("gym leader's", "your father", "your dad", "norman's child"):
                            self.assertNotIn(phrase, messages)

            route = dialogue("Route104")
            self.assertIn("reuse this one to teach bullet seed", route)
            self.assertIn("use this tm again", dialogue("RustboroCity_Gym"))
            for phrase in ("one-time use", "only once", "once you use it", "it's gone", "disappears"):
                self.assertNotIn(phrase, route)
