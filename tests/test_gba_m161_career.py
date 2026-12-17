"""M5 career identities and independent linked map-name width checks."""

from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from tools.ds_to_gba import career_m5 as career
from tools.ds_to_gba.donor_items_m5 import M161_FLAGS, M164_FLAGS, M165_FLAGS, M166_FLAGS, reserved_flags
from tools.ds_to_gba.sinnoh_runtime_maps import M5_SECTION_NAMES

ROOT = Path(__file__).resolve().parents[1]


class CareerTests(unittest.TestCase):
    def test_permanent_fly_order_and_receipts(self):
        sites = career.SITES
        self.assertEqual([row[2] for row in sites], [124, 125, 126, 127, 104])
        self.assertEqual([M161_FLAGS[row[0]] for row in sites], [0x11A2, *range(0x140D, 0x1411)])
        self.assertEqual(len(set(row[1] for row in sites)), 5)
        self.assertEqual(len(reserved_flags()), 11 + len(M164_FLAGS) + len(M165_FLAGS) + len(M166_FLAGS))
        self.assertEqual(len(M5_SECTION_NAMES), 16)
        self.assertEqual(len(set(M5_SECTION_NAMES.values())), 16)
        self.assertTrue(all(0 < len(s) <= 31 for s in M5_SECTION_NAMES.values()))

    def test_gift_coverage_and_receipts(self):
        owners = Counter((region, item) for region, item, *_ in career.GIFTS)
        self.assertEqual(len(owners), 17)
        for region in ("JOHTO", "KANTO", "SINNOH"):
            for item in ("OLD_ROD", "GOOD_ROD", "SUPER_ROD", "EXP_SHARE"):
                self.assertIn(item, career.HOENN)
                self.assertEqual(owners[region, item], 1)
        for key, item in owners:
            if item not in career.HOENN:
                self.assertIn(key + "_" + item, M161_FLAGS)

    def test_linked_font_and_map_names(self):
        selected = os.environ.get("HORIZON_M161_BUNDLE")
        if selected:
            bundle = Path(selected)
        else:
            directory = Path(os.environ.get("HORIZON_GBA_WORK_ROOT", ROOT / ".local")) / "artifacts/gba"
            latest = directory / "latest.json"
            if not latest.is_file():
                self.skipTest("No private M5 build")
            bundle = directory / json.loads(latest.read_text())["path"]
            if "m161" not in json.loads((bundle / "receipt.json").read_text()).get("conversion", {}).get("m5_world", {}):
                self.skipTest("No M16.1 build selected")
        subprocess.run([sys.executable, "tools/gba_m161_verify.py", "--bundle", bundle, "--names-only"],
                       check=True, cwd=ROOT)
