"""M5 National/Hoenn completion and item receipt regression tests."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.ds_to_gba.donor_items_m5 import BANKS, M164_FLAGS, M165_FLAGS, M166_FLAGS, reserved_flags
from tools.ds_to_gba.pokedex_m164 import FLAGS, FOSSILS, GIFTS, LABS, TRADES

ROOT = Path(__file__).resolve().parents[1]


class PokedexTests(unittest.TestCase):
    def test_flag_owners(self):
        used = reserved_flags()
        self.assertEqual(len(M164_FLAGS), len(FLAGS))
        self.assertEqual(len(FLAGS), 41)
        for region, bank in BANKS.items():
            source = ROOT / "tools/ds_to_gba" / f"{region}_m15_items.json"
            for _, _, _, raw in json.loads(source.read_text()):
                value = int(raw, 16)
                if value in bank:
                    self.assertNotIn(value, used)
                    used.add(value)
        self.assertEqual(sum(len(set(bank)-used) for bank in BANKS.values()), 370 - len(M165_FLAGS) - len(M166_FLAGS))

    def test_gift_roster(self):
        self.assertEqual(len(GIFTS), 12)
        self.assertEqual({name for _, _, name, level, _ in GIFTS.values() if not level}, {"Togepi", "Riolu"})
        self.assertEqual({name for _, name in FOSSILS.values()},
                         {"Omanyte", "Kabuto", "Aerodactyl", "Lileep", "Anorith", "Cranidos", "Shieldon"})
        self.assertEqual(len(TRADES), 6)
        starters = {name for _, _, group in LABS for name in group}
        self.assertEqual(len(starters), 12)
        self.assertTrue(starters | GIFTS.keys() | TRADES.keys() <= FLAGS.keys())

    def test_linked_162_starter_and_dojo_combinations(self):
        selected = os.environ.get("HORIZON_M164_BUNDLE")
        if selected:
            bundle = Path(selected)
        else:
            folder = Path(os.environ.get("HORIZON_GBA_WORK_ROOT", ROOT / ".local")) / "artifacts/gba"
            latest = folder / "latest.json"
            if not latest.is_file():
                self.skipTest("No local M5 release")
            bundle = folder / json.loads(latest.read_text())["path"]
            if "m186" not in json.loads((bundle/"receipt.json").read_text())["conversion"].get("m5_world", {}):
                self.skipTest("Latest local release predates the M18.6 quests")
        with tempfile.TemporaryDirectory() as out:
            result = subprocess.run([sys.executable, ROOT/"tools/gba_m164_verify.py", "--bundle", bundle,
                                     "--case", "audit", "--out", out], check=True, cwd=ROOT,
                                    stdout=subprocess.PIPE, text=True)
            self.assertIn("162/162 paths, 493/493 National, 211/211 Hoenn", result.stdout)


if __name__ == "__main__":
    unittest.main()
