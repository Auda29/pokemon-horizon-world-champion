"""Host contracts for the M4 Hoenn profile and its pinned native map groups."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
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
#include "horizon_gba_m4.h"
#include "horizon_gba_m3.h"
#include "horizon_gba_rules.h"

int main(void)
{
    u32 harborId = HorizonWorld_GetStableIdForMap(9, 9);
    const u16 harbor = HORIZON_MAP_HOENN_SLATEPORT_HARBOR;
    const u16 newBark = HORIZON_MAP_JOHTO_NEW_BARK;

    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    assert(HorizonEntry_InitFresh());
    assert(HorizonEntry_Arrive(HORIZON_MAP_JOHTO_NEW_BARK_ROOM));
    assert(HorizonEntry_DiscoverPier(newBark));
    for (u8 badge = 0; badge < 8; badge++)
        assert(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, badge));
    assert(HorizonM3_GrantPass(HORIZON_REGION_JOHTO));
    assert(HorizonM4_CountHoennBadges() == 0);
    assert(!HorizonM4_HasLeagueBadges());

    assert(HorizonEntry_Check(newBark, harbor) == HORIZON_ENTRY_UNREACHED);
    assert(!HorizonEntry_DiscoverPier(harbor));
    assert(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN) == HORIZON_MAP_HOENN_TRUCK);
    assert(HorizonEntry_Arrive(HORIZON_MAP_HOENN_TRUCK));
    assert(!HorizonEntry_DiscoverPier(harbor));
    assert(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_PROLOGUE, 1));
    assert(HorizonEntry_DiscoverPier(harbor));
    assert(HorizonEntry_DiscoverPier(harbor));
    assert(HorizonSave_HasReachedTransfer(HORIZON_REGION_HOENN, harborId));
    assert(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN) == harbor);
    assert(HorizonEntry_Check(newBark, harbor) == HORIZON_ENTRY_OK);
    assert(HorizonEntry_CheckReturn(harbor, newBark) == HORIZON_ENTRY_INVALID);

    for (u8 badge = 0; badge < 8; badge++)
    {
        assert(!HorizonM4_HasLeagueBadges());
        assert(HorizonM4_CountHoennBadges() == badge);
        assert(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, badge));
    }
    assert(HorizonM4_HasLeagueBadges());
    u8 badges = HorizonSave_GetTotalBadges();
    u32 target = HorizonRules_Target(badges, 0);
    assert(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN));
    assert(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN));
    assert(HorizonSave_GetQualificationCount() == 1);
    assert(HorizonRules_Target(badges, HorizonSave_GetQualificationCount()) == target + 2);
    assert(HorizonRules_DaycarePeriod(8, 1) == 200);
    assert(HorizonSave_GetStartRegion() == HORIZON_REGION_JOHTO);
    assert(HorizonSave_GetBadges(HORIZON_REGION_JOHTO) == 255);
    assert(HorizonSave_GetBadges(HORIZON_REGION_HOENN) == 255);
    assert(HorizonSave_HasReachedTransfer(HORIZON_REGION_HOENN, harborId));
    HorizonSave_PrepareForCommit();
    assert(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
    return 0;
}
"""


class HoennRolloutTest(unittest.TestCase):
    def test_m4_host_state_and_transfer_contract(self):
        with tempfile.TemporaryDirectory() as workspace:
            stage = Path(workspace)
            binary = stage / "m4"
            (stage / "horizon_m3_maps.h").write_text(
                "#define HORIZON_M3_KANTO_MAP_LIST(X)\n#define HORIZON_M3_SINNOH_MAP_LIST(X)\n"
            )
            patched = stage / "src/horizon"
            patched.mkdir(parents=True)
            sources = ("entry", "save", "world", "rules", "m3", "m4", "m2a")
            for name in sources:
                shutil.copyfile(ENGINE / f"horizon_gba_{name}.c", patched / f"horizon_gba_{name}.c")
            subprocess.run(["git", "apply", "--include=src/horizon/*",
                            ROOT / "patches/gba/08_hoenn_m4_full.patch"], cwd=stage, check=True)
            subprocess.run([
                os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                "-DHORIZON_HOST_TEST", "-DHORIZON_M3_HUB=1", "-DHORIZON_M4_HOENN=1", "-I", ENGINE / "include", "-I", stage,
                *(patched / f"horizon_gba_{name}.c" for name in sources),
                "-x", "c", "-", "-o", binary,
            ], input=HOST_TEST, text=True, check=True)
            subprocess.run([binary], check=True)

    def test_m4_sources_are_profile_local(self):
        for profile in ("m2a", "m2b", "m3", "m4"):
            inputs = gba_build.build_inputs(ROOT, argparse.Namespace(profile=profile, command="test"))
            for file in ("horizon_gba_m4.c", "horizon_gba_m4.h", "horizon_gba_trainer_ids.h", "test_horizon_m4_hoenn.c"):
                self.assertEqual(any(path.name == file for path in inputs), profile == "m4", (profile, file))

    def test_map_table_matches_pinned_native_groups(self):
        lock = json.loads((ROOT / "config/gba-engine.lock.json").read_text())
        upstream, _ = gba_build.private_paths(ROOT, lock["base_engine"])
        if not upstream.is_dir():
            self.skipTest("Private pinned engine unavailable")
        groups = json.loads(gba_build.git(upstream, "show",
                            f'{lock["base_engine"]["commit"]}:data/maps/map_groups.json'))
        native = [groups[name] for name in groups["group_order"][:34]]
        world = (ENGINE / "horizon_gba_world.c").read_text()
        counts = re.search(r"sHoennGroupSizes\[\]\s*=\s*\{([^}]+)\}", world)[1]
        self.assertEqual(list(map(int, re.findall(r"\d+", counts))), list(map(len, native)))
        self.assertEqual(native[9][9], "SlateportCity_Harbor")
        self.assertEqual(groups[groups["group_order"][37]][0], "PalletTown_Frlg")

    def test_production_script_hooks(self):
        patch = (ROOT / "patches/gba/08_hoenn_m4_full.patch").read_text()
        additions = "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+"))
        self.assertEqual(additions.count("call HorizonM4_GiveHoennFieldGift"), 8)
        self.assertIn("specialvar VAR_RESULT, HorizonM4_CountHoennBadges", additions)
        self.assertIn("goto_if_lt VAR_RESULT, 4, HorizonM4_NormanNeedsHoennBadges", additions)
        self.assertIn("specialvar VAR_RESULT, HorizonM4_HasLeagueBadges", additions)
        self.assertIn("HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN)", additions)
        self.assertIn("SetLastHealLocationWarp(HEAL_LOCATION_EVER_GRANDE_CITY)", additions)
        self.assertIn("SetWhiteoutRespawnWarpAndHealerNPC(&gSaveBlock1Ptr->continueGameWarp)", additions)
        self.assertIn("removemoney HorizonM4TutorPrice", additions)
        self.assertNotRegex(additions, r'(?i)\.string "[^"]*(your father|dad:)')
