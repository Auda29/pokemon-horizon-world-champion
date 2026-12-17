"""Host checks for the Johto alpha's save and patch contracts."""

import json
import os
from pathlib import Path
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
#include "horizon_gba_m2b.h"

static bool8 Deliver(u16 species, void *context)
{
    return species == *(const u16 *)context;
}

int main(void)
{
    const u16 starters[] = {152, 155, 158};
    const u16 rivals[] = {155, 158, 152};
    const u8 completionFlags[] = {
        HORIZON_M2B_FLAG_TM51, HORIZON_M2B_FLAG_PICKUP_CALL,
        HORIZON_M2B_FLAG_TOGEPI_EGG, HORIZON_M2B_FLAG_POST_HANDOFF
    };

    for (u8 choice = 1; choice <= 3; choice++)
    {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        assert(HorizonM2b_IsFrontierActive());
        assert(HorizonEntry_InitFresh());
        assert(HorizonEntry_Arrive(HORIZON_MAP_JOHTO_NEW_BARK_ROOM));
        assert(HorizonM2b_CheckNewBarkPier() == HORIZON_ENTRY_UNREACHED);
        assert(HorizonEntry_RegionalDestination(HORIZON_REGION_JOHTO) == HORIZON_MAP_JOHTO_NEW_BARK_ROOM);
        assert(HorizonM2b_Counterstarter() == 0);
        assert(HorizonEntry_Choose(HORIZON_REGION_JOHTO, choice));
        assert(HorizonM2b_Counterstarter() == rivals[choice - 1]);
        assert(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_INTRO, 1));
        u16 starter = starters[choice - 1];
        assert(HorizonEntry_ReceiveStarter(HORIZON_REGION_JOHTO, Deliver, &starter));
        assert(HorizonEntry_CompletePrologue(HORIZON_REGION_JOHTO));
        assert(HorizonM2b_CheckNewBarkPier() == HORIZON_ENTRY_LOCKED);
        assert(HorizonEntry_RegionalDestination(HORIZON_REGION_JOHTO) == HORIZON_MAP_JOHTO_NEW_BARK);

        for (u8 i = 0; i < sizeof completionFlags; i++)
            assert(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, completionFlags[i], 1));
        assert(!HorizonM2b_TryAnnounceCompletion());
        assert(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 0));
        assert(HorizonM2b_CheckNewBarkPier() == HORIZON_ENTRY_LOCKED);
        for (u8 i = 0; i < sizeof completionFlags; i++)
        {
            assert(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, completionFlags[i], 0));
            assert(!HorizonM2b_TryAnnounceCompletion());
            assert(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, completionFlags[i], 1));
        }
        assert(HorizonM2b_TryAnnounceCompletion());
        assert(!HorizonM2b_TryAnnounceCompletion());
        HorizonSave_PrepareForCommit();
        assert(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
        assert(!HorizonM2b_TryAnnounceCompletion());
        assert(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_COMPLETION_ANNOUNCED));
    }

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    assert(!HorizonM2b_IsFrontierActive());
    assert(!HorizonM2b_TryAnnounceCompletion());
    return 0;
}
"""


class JohtoAlphaTest(unittest.TestCase):
    def test_story_and_pier_policy(self):
        with tempfile.TemporaryDirectory() as workspace:
            binary = Path(workspace) / "m2b"
            subprocess.run(
                [os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                 "-DHORIZON_HOST_TEST", "-I", ENGINE / "include",
                 *(ENGINE / f"horizon_gba_{name}.c" for name in ("entry", "m2b", "save", "world")),
                 "-x", "c", "-", "-o", binary],
                input=HOST_TEST, text=True, check=True,
            )
            subprocess.run([binary], check=True)

    def test_patch_stack(self):
        base = json.loads((ROOT / "config/gba-engine.lock.json").read_text())["base_engine"]
        upstream, _ = gba_build.private_paths(ROOT, base)
        if not upstream.is_dir():
            self.skipTest("Private pinned engine unavailable")
        pin = "79dd436920845ebc145577649de624f65298c209"
        self.assertEqual(base["commit"], pin)
        patches = sorted((ROOT / "patches/gba").glob("0[0-6]_*.patch"))
        self.assertEqual([path.name[:2] for path in patches], [f"{number:02}" for number in range(7)])
        gba_build.verify_upstream(upstream, pin)
        with tempfile.TemporaryDirectory() as workspace:
            gba_build.prepare_tree(Path(workspace), upstream, pin, patches, {})
