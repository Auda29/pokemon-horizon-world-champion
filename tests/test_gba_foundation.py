"""Host verification tests for Pokémon Horizon's GBA foundation and portable C rules core."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class GbaFoundationTests(unittest.TestCase):
    def test_engine_lock_budgets_and_m0_gates(self) -> None:
        lock = json.loads((ROOT / "config" / "gba-engine.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["platform"], "gba")
        self.assertEqual(lock["base_engine"]["tag"], "expansion/1.17.2")
        self.assertEqual(lock["base_engine"]["visual_strategy"], "option-2a-region-authentic-converter")
        self.assertEqual(lock["horizon_profile"]["national_dex_count"], 493)
        self.assertEqual(lock["horizon_profile"]["field_moves_mode"], "team-slot-free-global-plus-regional-badge")
        self.assertEqual(len(lock["horizon_profile"]["field_actions"]), 11)

        m0 = lock["m0_verified"]
        budgets = lock["budgets"]
        self.assertTrue(m0["horizon_m0_reproducible"])
        self.assertLess(m0["horizon_m0_rom_used_bytes"], 24 * 1024 * 1024)
        self.assertGreaterEqual(
            m0["horizon_m0_save_block1_free_bytes"] - budgets["hzsv_v3_bytes"],
            budgets["save_block1_min_headroom_after_hzsv_bytes"],
        )

    def test_portable_horizon_rules_c_core(self) -> None:
        """Compile and run engine/horizon_rules.c directly on the host across all 132 T inputs."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Minimal host shim for global.h types used by portable horizon_rules.c
            (tmp_path / "global.h").write_text(
                "#ifndef TEST_GLOBAL_H\n"
                "#define TEST_GLOBAL_H\n"
                "#include <stdint.h>\n"
                "typedef uint8_t u8;\n"
                "typedef uint16_t u16;\n"
                "typedef uint32_t u32;\n"
                "typedef int32_t s32;\n"
                "typedef int BOOL;\n"
                "#define TRUE 1\n"
                "#define FALSE 0\n"
                "#endif\n",
                encoding="utf-8",
            )
            harness = tmp_path / "harness.c"
            harness.write_text(
                '#include <assert.h>\n'
                '#include <stdio.h>\n'
                '#include "horizon_rules.h"\n'
                'int main(void) {\n'
                '    /* Verify anchor T values across 0..32 badges and 0..3 qualifications */\n'
                '    assert(HorizonRules_Target(0, 0) == 5);\n'
                '    assert(HorizonRules_Target(1, 0) == 9);\n'
                '    assert(HorizonRules_Target(8, 0) == 37);\n'
                '    assert(HorizonRules_Target(16, 0) == 47);\n'
                '    assert(HorizonRules_Target(24, 0) == 53);\n'
                '    assert(HorizonRules_Target(32, 0) == 57);\n'
                '    assert(HorizonRules_Target(8, 1) == 39);\n'
                '    assert(HorizonRules_Target(32, 2) == 61);\n'
                '    for (u32 b = 0; b <= 32; b++) {\n'
                '        assert(HorizonRules_Target(b, 3) == 78);\n'
                '        for (u32 q = 0; q <= 2; q++) {\n'
                '            u32 t = HorizonRules_Target(b, q);\n'
                '            assert(t >= 5 && t <= 61);\n'
                '            if (b > 0) assert(t >= HorizonRules_Target(b - 1, q));\n'
                '        }\n'
                '    }\n'
                '    assert(HorizonRules_Target(33, 0) == HORIZON_RULES_INVALID);\n'
                '    assert(HorizonRules_Target(0, 4) == HORIZON_RULES_INVALID);\n'
                '    /* Prospective Gym Leader caps at 60 */\n'
                '    assert(HorizonRules_OpponentLevel(0, 0, HORIZON_OPPONENT_GYM, TRUE, 0) == 12);\n'
                '    assert(HorizonRules_OpponentLevel(31, 0, HORIZON_OPPONENT_GYM, TRUE, 0) == 60);\n'
                '    assert(HorizonRules_OpponentLevel(32, 2, HORIZON_OPPONENT_GYM, FALSE, 0) == 60);\n'
                '    /* EXP catch-up & damping multipliers in quarters */\n'
                '    assert(HorizonRules_ExpQuarters(10, 30) == 12); /* x3 */\n'
                '    assert(HorizonRules_ExpQuarters(20, 30) == 8);  /* x2 */\n'
                '    assert(HorizonRules_ExpQuarters(28, 30) == 6);  /* x1.5 */\n'
                '    assert(HorizonRules_ExpQuarters(30, 30) == 4);  /* x1 */\n'
                '    assert(HorizonRules_ExpQuarters(34, 30) == 2);  /* x0.5 */\n'
                '    assert(HorizonRules_ExpQuarters(38, 30) == 1);  /* x0.25 */\n'
                '    /* Daycare step periods */\n'
                '    assert(HorizonRules_DaycarePeriod(7, FALSE) == 0);\n'
                '    assert(HorizonRules_DaycarePeriod(8, TRUE) == 200);\n'
                '    assert(HorizonRules_DaycarePeriod(16, TRUE) == 120);\n'
                '    assert(HorizonRules_DaycarePeriod(24, TRUE) == 80);\n'
                '    assert(HorizonRules_DaycarePeriod(32, TRUE) == 50);\n'
                '    puts("PORTABLE_RULES_OK");\n'
                '    return 0;\n'
                '}\n',
                encoding="utf-8",
            )
            exe = tmp_path / "harness"
            cc = os.environ.get("CC", "cc")
            subprocess.run(
                [
                    cc,
                    "-Wall",
                    "-Wextra",
                    "-Werror",
                    f"-I{tmp_path}",
                    f"-I{ROOT / 'engine' / 'include'}",
                    str(ROOT / "engine" / "horizon_rules.c"),
                    str(harness),
                    "-o",
                    str(exe),
                ],
                check=True,
            )
            out = subprocess.check_output([str(exe)], text=True).strip()
            self.assertEqual(out, "PORTABLE_RULES_OK")


if __name__ == "__main__":
    unittest.main()
