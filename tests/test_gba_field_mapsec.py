import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import gba_build


ROOT = Path(__file__).resolve().parents[1]
NATIVE = ROOT / "engine" / "gba"

HOST_TEST = r"""
#include <assert.h>
#include "horizon_gba_field_actions.h"
#include "horizon_gba_mapsec.h"

static u8 badges[4];
static u16 acquired;

bool8 HorizonSave_HasBadge(u8 region, u8 badgeIdx)
{
    assert(region < 4 && badgeIdx < 8);
    return (badges[region] >> badgeIdx) & 1;
}

bool8 HorizonSave_HasFieldAction(u8 actionId)
{
    assert(actionId < HORIZON_ACTION_COUNT);
    return (acquired >> actionId) & 1;
}

u8 HorizonWorld_GetRegionForMap(u8 group, u8 map)
{
    return map == 0 ? group : 255;
}

bool8 HorizonWorld_IsJohtoKantoBorder(u8 group, u8 map)
{
    return group < 2 && map == 1;
}

static void TestFieldActions(void)
{
    // Required badge index in action-ID order, independently specified.
    static const int expected[4][11] = {
        {1, 4, 3, 2, -1, 0, 7, -1, 6, -1, -1},
        {1, 2, 4, 3, -1, 0, 6, -1, 5, 7, -1},
        {0, 5, 4, 3, 1, 2, 7, 6, -1, -1, -1},
        {1, 3, 4, 5, -1, 0, 7, -1, -1, 6, 2},
    };
    _Static_assert(HORIZON_ACTION_CUT == 0 && HORIZON_ACTION_FLY == 1
                && HORIZON_ACTION_SURF == 2 && HORIZON_ACTION_STRENGTH == 3
                && HORIZON_ACTION_FLASH == 4 && HORIZON_ACTION_ROCK_SMASH == 5
                && HORIZON_ACTION_WATERFALL == 6 && HORIZON_ACTION_DIVE == 7
                && HORIZON_ACTION_WHIRLPOOL == 8 && HORIZON_ACTION_ROCK_CLIMB == 9
                && HORIZON_ACTION_DEFOG == 10 && HORIZON_ACTION_COUNT == 11,
                   "Field action save IDs must remain stable");

    for (u8 action = 0; action < HORIZON_ACTION_COUNT; action++)
    {
        acquired = 1 << action;
        for (u8 region = 0; region < 4; region++)
            assert(!HorizonField_CanUseActionInMap(action, region, 0));
        assert(!HorizonField_CanUseActionInMap(action, 0, 1));
        assert(!HorizonField_CanUseActionInMap(action, 1, 1));
        assert(!HorizonField_CanUseActionInMap(action, 255, 0));

        for (u8 badgeRegion = 0; badgeRegion < 4; badgeRegion++)
        {
            for (u8 badge = 0; badge < 8; badge++)
            {
                badges[badgeRegion] = 1 << badge;
                for (u8 region = 0; region < 4; region++)
                {
                    bool8 johtoClimb = region == 0 && action == HORIZON_ACTION_ROCK_CLIMB
                                      && badgeRegion == 1 && badge == 7;
                    bool8 authorized = johtoClimb || (badgeRegion == region
                                                      && expected[region][action] == badge);
                    assert(HorizonField_CanUseActionInMap(action, region, 0) == authorized);
                }
                bool8 border = badgeRegion < 2 && expected[badgeRegion][action] == badge;
                assert(HorizonField_CanUseActionInMap(action, 0, 1) == border);
                assert(HorizonField_CanUseActionInMap(action, 1, 1) == border);
                badges[badgeRegion] = 0;
            }
        }

        acquired = 0;
        for (u8 region = 0; region < 4; region++)
            badges[region] = 0xFF;
        for (u8 region = 0; region < 4; region++)
        {
            assert(!HorizonField_CanUseActionInMap(action, region, 0));
            badges[region] = 0;
        }
    }

    assert(!HorizonField_CanUseActionInMap(HORIZON_ACTION_COUNT, 0, 0));
    assert(!HorizonField_CanUseActionInMap(255, 0, 0));
}

static void TestMetLocations(void)
{
    const u16 mapsecNone = 0x200;
    u8 low, high;
    for (u16 loc = 0; loc <= HORIZON_MAPSEC_MAX; loc++)
    {
        HorizonMapsec_EncodeMetLocation(loc, &low, &high);
        assert(low == (loc & 0xFF));
        assert(high == (loc >> 8));
        assert(HorizonMapsec_DecodeMetLocation(low, high) == loc);
    }
    for (u16 sentinel = 0xFD; sentinel <= 0xFF; sentinel++)
    {
        assert(HorizonMapsec_DecodeMetLocation(sentinel, 0) == sentinel);
        assert(HorizonMapsec_DecodeMetLocation(sentinel, 1) == 256 + sentinel);
        assert(!HorizonMapsec_IsNamedLocationBelow(sentinel, mapsecNone));
    }
    assert(HorizonMapsec_IsNamedLocationBelow(0xFC, mapsecNone));
    assert(HorizonMapsec_IsNamedLocationBelow(0x100, mapsecNone));
    assert(HorizonMapsec_IsNamedLocationBelow(0x1FF, mapsecNone));
    assert(!HorizonMapsec_IsNamedLocationBelow(mapsecNone, mapsecNone));
    assert(!HorizonMapsec_IsNamedLocationBelow(HORIZON_MET_LOCATION_INVALID, mapsecNone));
    for (u16 loc = 4093; loc != 0; loc++)
    {
        HorizonMapsec_EncodeMetLocation(loc, &low, &high);
        assert(HorizonMapsec_DecodeMetLocation(low, high) == HORIZON_MET_LOCATION_INVALID);
    }
}

int main(void)
{
    TestFieldActions();
    TestMetLocations();
}
"""


class FieldMapsecTest(unittest.TestCase):
    def test_host_c(self):
        cc = shutil.which("cc")
        if cc is None:
            self.skipTest("host C compiler unavailable")
        with tempfile.TemporaryDirectory() as workspace:
            binary = Path(workspace) / "test"
            subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic",
                 "-I", NATIVE / "include", NATIVE / "horizon_gba_field_actions.c",
                 NATIVE / "horizon_gba_mapsec.c", "-x", "c", "-", "-o", binary],
                input=HOST_TEST, text=True, check=True,
            )
            subprocess.run([binary], check=True)

    def test_patches_against_pinned_upstream(self):
        base = json.loads((ROOT / "config/gba-engine.lock.json").read_text())["base_engine"]
        upstream, _ = gba_build.private_paths(ROOT, base)
        if not upstream.is_dir():
            self.skipTest("private pinned engine unavailable")
        gba_build.verify_upstream(upstream, base["commit"])
        with tempfile.TemporaryDirectory() as workspace:
            patches = sorted((ROOT / "patches/gba").glob("0[0-7]_*.patch"))
            gba_build.prepare_tree(Path(workspace), upstream, base["commit"], patches, {})


class BuildRunnerTest(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, ROOT / "tools/gba_build.py", *args],
                              capture_output=True, text=True)

    def test_cli_rejects_ambiguous_modes_and_make_syntax(self):
        for args in ((), ("--check-patches", "build"), ("build", "--clean", "--reuse"),
                     ("test", "--filter", 'Horizon"; touch stray')):
            with self.subTest(args=args):
                self.assertEqual(self.cli(*args).returncode, 2)

    def make_fixture(self, root):
        upstream = root / ".local" / "pokeemerald-expansion"
        upstream.mkdir(parents=True)
        gba_build.git(upstream, "init", "-q")
        (upstream / "source.txt").write_text("pristine\n")
        gba_build.git(upstream, "add", "source.txt")
        gba_build.git(upstream, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                      "commit", "-qm", "Fixture")
        commit = gba_build.git(upstream, "rev-parse", "HEAD")
        (root / "config").mkdir()
        (root / "config/gba-engine.lock.json").write_text(json.dumps({
            "base_engine": {"commit": commit, "local_path": ".local/pokeemerald-expansion"},
        }))
        patches = root / "patches/gba"
        patches.mkdir(parents=True)
        (patches / "00.patch").write_text(
            "diff --git a/source.txt b/source.txt\n"
            "--- a/source.txt\n+++ b/source.txt\n@@ -1 +1 @@\n-pristine\n+overlaid\n"
        )
        headers = root / "engine/gba/include"
        headers.mkdir(parents=True)
        for name in ("horizon_gba_save.h", "horizon_gba_world.h"):
            (headers / name).touch()
        return upstream, commit

    def test_rejects_wrong_pin_modified_and_untracked_upstream(self):
        with tempfile.TemporaryDirectory() as workspace:
            upstream, commit = self.make_fixture(Path(workspace))
            with self.assertRaisesRegex(gba_build.BuildError, "checked out at"):
                gba_build.verify_upstream(upstream, "0" * 40)
            (upstream / "stray.h").touch()
            with self.assertRaisesRegex(gba_build.BuildError, "dirty"):
                gba_build.verify_upstream(upstream, commit)
            (upstream / "stray.h").unlink()
            (upstream / "source.txt").write_text("edited\n")
            with self.assertRaisesRegex(gba_build.BuildError, "dirty"):
                gba_build.verify_upstream(upstream, commit)

    def test_applies_ordered_patches_in_staging_nested_in_parent_repo(self):
        with tempfile.TemporaryDirectory() as workspace:
            root = Path(workspace)
            gba_build.git(root, "init", "-q")
            upstream, commit = self.make_fixture(root)
            patches = root / "patches/gba"
            (patches / "01.patch").write_text(
                "diff --git a/source.txt b/source.txt\n"
                "--- a/source.txt\n+++ b/source.txt\n@@ -1 +1 @@\n-overlaid\n+patched twice\n"
            )
            stage = root / ".local" / "stage"
            gba_build.prepare_tree(stage, upstream, commit, sorted(patches.glob("*.patch")), {})
            self.assertEqual((stage / "source.txt").read_text(), "patched twice\n")
            self.assertEqual((upstream / "source.txt").read_text(), "pristine\n")

    def test_donor_conversion_exports_only_locked_commit_inputs(self):
        with tempfile.TemporaryDirectory() as workspace:
            root = Path(workspace)
            donor = root / "donor"
            donor.mkdir()
            gba_build.git(donor, "init", "-q")
            paths = [path + "/probe.bin" if path.endswith(("map_matrix", "zone_event")) else path
                     for path in gba_build.JOHTO_DONOR_PATHS]
            for relative in [*paths, "unrelated.txt"]:
                target = donor / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text("locked input\n")
            gba_build.git(donor, "add", ".")
            gba_build.git(donor, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                          "commit", "-qm", "Locked donor")
            commit = gba_build.git(donor, "rev-parse", "HEAD")
            gba_build.verify_upstream(donor, commit)
            # Simulate a worktree edit after verification, before conversion.
            (donor / paths[0]).write_text("racing worktree edit\n")
            (donor / "untracked.txt").touch()
            snapshots = []

            def inspect_snapshot(tree, snapshot):
                snapshots.append(snapshot)
                self.assertEqual(tree, root / "engine-stage")
                self.assertNotEqual(snapshot, donor)
                self.assertFalse((snapshot / ".git").exists())
                self.assertEqual({p.relative_to(snapshot).as_posix() for p in snapshot.rglob("*") if p.is_file()},
                                 set(paths))
                for relative in paths:
                    self.assertEqual((snapshot / relative).read_text(), "locked input\n")
                return {"converted": True}

            with patch.object(gba_build, "convert_johto", side_effect=inspect_snapshot):
                self.assertEqual(gba_build.convert_johto_commit(root / "engine-stage", donor, commit),
                                 {"converted": True})
            self.assertFalse(snapshots[0].exists())
            self.assertEqual((donor / paths[0]).read_text(), "racing worktree edit\n")

    def test_publish_updates_latest_only_after_all_artifacts_verify(self):
        with tempfile.TemporaryDirectory() as workspace:
            local = Path(workspace)
            tree = local / "tree"
            tree.mkdir()
            artifacts = local / "artifacts/gba"
            latest = artifacts / "latest.json"
            names = [f"{gba_build.ROM_NAME}.{suffix}" for suffix in ("gba", "elf", "map")]
            for name in names:
                (tree / name).write_text(name)

            def read_latest():
                pointer = json.loads(latest.read_text())
                self.assertEqual(pointer["path"], f"builds/{pointer['build_id']}")
                build = artifacts / pointer["path"]
                receipt = json.loads((build / "receipt.json").read_text())
                self.assertEqual(set(receipt["sha256"]), set(names))
                self.assertEqual(receipt["sha256"], {name: gba_build.digest(build / name) for name in names})
                return build

            with patch.object(gba_build, "audit", return_value={"rom_used_bytes": 1}):
                gba_build.publish(tree, local, {}, {})
                first = read_latest()
                (tree / names[0]).write_text("updated ROM")
                original_copy = shutil.copyfile

                def corrupt_last_copy(source, target):
                    if source.name == names[-1]:
                        target.write_text("corrupt")
                    else:
                        original_copy(source, target)

                with patch.object(gba_build.shutil, "copyfile", side_effect=corrupt_last_copy):
                    with self.assertRaisesRegex(gba_build.BuildError, "checksum mismatch"):
                        gba_build.publish(tree, local, {}, {})
                self.assertEqual(read_latest(), first)
                self.assertEqual(list((artifacts / "builds").iterdir()), [first])
                self.assertEqual(list(artifacts.glob("publish-*")), [])

                gba_build.publish(tree, local, {}, {})
                second = read_latest()
                self.assertNotEqual(second, first)
                self.assertEqual((first / names[0]).read_text(), names[0])
                self.assertEqual((second / names[0]).read_text(), "updated ROM")

    def test_audit_uses_linked_rom_size_and_enforces_save_headroom(self):
        budgets = json.loads((ROOT / "config" / "gba-engine.lock.json").read_text())["budgets"]
        sizes = {
            "save_block1_bytes": 14144,
            "save_block2_bytes": 2544,
            "save_block3_bytes": 4,
            "pokemon_storage_bytes": 34144,
            "box_pokemon_bytes": 80,
            "hzsv_v3_bytes": 1024,
            "hzsv_v3_trainer_defeat_bits": 4096,
            "save_block1_aslr_bytes": 14272,
            "save_block2_aslr_bytes": 2672,
            "pokemon_storage_aslr_bytes": 34272,
        }
        symbols = {
            "gSaveblock1": [0x02000000, 14272],
            "gSaveblock2": [0x02004000, 2672],
            "gSaveblock3": [0x02005000, 4],
            "gPokemonStorage": [0x02006000, 34272],
            "__rom_end": [0x08000700],
        }
        with tempfile.TemporaryDirectory() as workspace:
            tree = Path(workspace)
            name = gba_build.ROM_NAME
            (tree / f"{name}.gba").write_bytes(bytes(0x800))
            (tree / f"{name}.map").write_text(
                ".ewram 0x02000000 0x4\n.ewram.sbss 0x02000004 0x1000\n"
                ".iwram 0x03000000 0x4\n.iwram.bss 0x03000004 0x100\n"
                "  0x08000700 __rom_end = .\n"
            )
            with patch.object(gba_build, "read_nm", return_value=symbols), \
                 patch.object(gba_build, "compile_size_probe", return_value=sizes):
                measured = gba_build.audit(tree, budgets)
                self.assertEqual(measured["rom_used_bytes"], 0x700)
                self.assertEqual(measured["rom_file_bytes"], 0x800)
                self.assertEqual(measured["ewram_used_bytes"], 0x1004)
                self.assertEqual(measured["save_block1_headroom_after_hzsv_bytes"], 1728)
                with self.assertRaisesRegex(gba_build.BuildError, "headroom"):
                    gba_build.audit(tree, {**budgets, "save_block1_min_headroom_after_hzsv_bytes": 1729})
                link_map = tree / f"{name}.map"
                original = link_map.read_text()
                limit = gba_build.IWRAM_STATIC_CEILING
                for used in (limit, limit + 1, 32768):
                    with self.subTest(iwram=used):
                        link_map.write_text(original.replace("0x03000004 0x100", f"0x03000004 {used-4:#x}"))
                        if used == limit:
                            self.assertEqual(gba_build.audit(tree, budgets)["iwram_used_bytes"], used)
                        else:
                            with self.assertRaisesRegex(gba_build.BuildError, "IWRAM.*static limit"):
                                gba_build.audit(tree, budgets)

    @patch.dict(os.environ)
    def test_failure_discards_overlay_and_keeps_checkout_pristine(self):
        # A simulated failed --reuse build removes its cache. Never let it
        # acquire the real build lock or discard the developer's work tree.
        os.environ.pop("HORIZON_GBA_WORK_ROOT", None)
        with tempfile.TemporaryDirectory() as workspace:
            root = Path(workspace)
            upstream, commit = self.make_fixture(root)

            def fail_make(tree, _args):
                self.assertNotEqual(tree, upstream)
                self.assertEqual((tree / "source.txt").read_text(), "overlaid\n")
                self.assertTrue((tree / "include/horizon_gba_save.h").is_file())
                self.assertEqual((upstream / "source.txt").read_text(), "pristine\n")
                raise subprocess.CalledProcessError(2, "make")

            capture = gba_build.capture

            def fake_compiler_version(cwd, *command):
                if command[-1] == "--version":
                    return "test compiler"
                return capture(cwd, *command)

            with patch.object(gba_build, "run_make", side_effect=fail_make), \
                 patch.object(gba_build, "capture", side_effect=fake_compiler_version):
                for reuse in (False, True):
                    args = argparse.Namespace(command="build", check_patches=False, reuse=reuse)
                    with self.assertRaises(subprocess.CalledProcessError):
                        gba_build.build(root, args)
                    self.assertEqual(sorted(p.name for p in upstream.parent.iterdir()),
                                     ["gba-build.lock", "pokeemerald-expansion"])
                    gba_build.verify_upstream(upstream, commit)


if __name__ == "__main__":
    unittest.main()
