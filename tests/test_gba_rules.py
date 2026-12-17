import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "engine/gba"
PIN = json.loads((ROOT / "config/gba-engine.lock.json").read_text())["base_engine"]["commit"]
UPSTREAM = Path(
    os.environ.get(
        "HORIZON_GBA_UPSTREAM",
        ROOT / ".local/pokeemerald-expansion",
    )
)
if not UPSTREAM.is_dir() and "HORIZON_GBA_UPSTREAM" not in os.environ:
    UPSTREAM = Path.home() / "Projects/pokemon-horizon-world-champion/.local/pokeemerald-expansion"


class GbaRulesTests(unittest.TestCase):
    def test_host_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = Path(tmp) / "test_horizon_rules"
            flags = [os.environ.get("CC", "cc"), "-std=c99", "-Wall", "-Wextra", "-Werror",
                     "-pedantic", "-I", str(RULES / "include")]
            subprocess.run(
                [*flags, "-c", RULES / "horizon_gba_rules.c", "-o", Path(tmp) / "rules.o"],
                check=True,
            )
            subprocess.run(
                [*flags, ROOT / "tests/gba_native/test_horizon_rules.c", "-o", executable],
                check=True,
            )
            subprocess.run([executable], check=True)

    def test_trainer_generator_is_deterministic(self):
        generator = ROOT / "tools/gba_gen_trainers.py"
        generated = RULES / "include/horizon_gba_trainers_data.h"
        subprocess.run([sys.executable, generator, "--check"], check=True)

        # Regenerate in an isolated copy so the test cannot repair a stale tracked file.
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            for original in [generator, ROOT / "content/rules/trainers.json", generated]:
                destination = temp / original.relative_to(ROOT)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(original.read_bytes())
            copy = temp / generated.relative_to(ROOT)
            copy.unlink()
            for _ in range(2):
                subprocess.run([sys.executable, temp / generator.relative_to(ROOT)], check=True)
                self.assertEqual(copy.read_bytes(), generated.read_bytes())

    def test_patch_contract(self):
        def touched_paths(patch):
            return {
                line.split(" ", 3)[2][2:]
                for line in patch.read_text().splitlines() if line.startswith("diff --git ")
            }

        patch = ROOT / "patches/gba/02_progression_rules.patch"
        paths = touched_paths(patch)
        self.assertEqual(paths, {
            "include/battle_util.h",
            "include/constants/move_relearner.h",
            "src/battle_controller_player.c",
            "src/battle_setup.c",
            "src/battle_script_commands.c",
            "src/battle_util.c",
            "src/daycare.c",
            "src/data/gimmicks.h",
            "src/data/pokemon/form_change_tables.h",
            "src/evolution_scene.c",
            "src/item_use.c",
            "src/move_relearner.c",
            "src/party_menu.c",
            "test/battle/trainer_control.party",
        })
        save_paths = touched_paths(patch.with_name("01_save_and_world.patch"))
        self.assertEqual(paths & save_paths, {"src/battle_setup.c"})
        if not UPSTREAM.is_dir():
            self.skipTest("Pinned upstream checkout unavailable")
        head = subprocess.check_output(["git", "-C", UPSTREAM, "rev-parse", "HEAD"], text=True)
        self.assertEqual(head.strip(), PIN)
        subprocess.run(["git", "-C", UPSTREAM, "apply", "--check", patch], check=True)


if __name__ == "__main__":
    unittest.main()
