"""Append-only map suffixes, Berry capacity and M16.6 script transaction order."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.ds_to_gba import interiors_m166 as m
from tools.ds_to_gba.donor_items_m5 import BANKS, reserved_flags

ROOT = Path(__file__).resolve().parents[1]


class Interiors(unittest.TestCase):
    def test_map_suffixes(self):
        self.assertEqual(list(m.IDS.values()), [*range(0x4E4D, 0x4E5A), *range(0x5438, 0x543B)])
        self.assertEqual(m.IDS["MAP_JOHTO_SSAQUA_PLAYERS_ROOM"], 0x4E4D)
        self.assertEqual(m.IDS["MAP_SINNOH_MANIAC_TUNNEL"], 0x543A)
        self.assertEqual({n for _, _, n, _ in m.DOORS}, set(m.JOHTO + m.SINNOH))

    def test_unique_doorways(self):
        self.assertEqual(len({(src, xy) for src, xy, _, _ in m.DOORS}), 19)
        self.assertEqual(len({(dest, xy) for _, _, dest, xy in m.DOORS}), 19)
        self.assertEqual([xy for src, xy, _, _ in m.DOORS if src == m.SHIP], [(x, 10) for x in range(6, 27, 4)])
        self.assertEqual(sum(n == m.ALPH for _, _, n, _ in m.DOORS), 4)
        self.assertIn(("Sinnoh_OLD_CHATEAU", (16, 2), m.EAST, (4, 9)), m.DOORS)

    def test_tree_capacity(self):
        plots = [(name, x+dx, y) for name, rows in m.PLOTS.items() for x, y, size in rows for dx in range(size)]
        self.assertEqual(len(plots), 128-90)
        self.assertEqual(len(set(plots)), len(plots))
        self.assertEqual(len(m.PLOTS), 11)

    def test_receipt_ownership(self):
        self.assertEqual(set(m.FLAGS.values()), set(range(0x11C4, 0x11CE)))
        self.assertTrue(set(m.FLAGS.values()) <= set(BANKS["johto"]) & reserved_flags())

    def test_chambers(self):
        room = dict(name="Johto_"+m.ALPH, id=m.map_id(m.ALPH), warp_events=[], bg_events=[])
        scripts = "\n".join(m.chambers(room, Mock()))
        self.assertEqual(len(room["warp_events"]), 8)
        self.assertEqual(len(room["bg_events"]), 16)
        for i, (x, y, _, answer, item) in enumerate(m.PUZZLES):
            entry, exit_ = room["warp_events"][2*i:2*i+2]
            self.assertEqual(entry, dict(x=x+1, y=y-3, elevation=0, dest_map=room["id"], dest_warp_id=str(2*i+1)))
            self.assertEqual(exit_, dict(x=x, y=y+39, elevation=0, dest_map=room["id"], dest_warp_id=str(2*i)))
            self.assertEqual(scripts.count(f"setmetatile {x+1}, {y-3}, 0x308, FALSE"), 2, answer)
            self.assertIn(f"giveitem ITEM_{item}\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM166_Release"
                          f"\n\tsetflag {m.FLAGS[f'Reward{i}']}", scripts)

    def scripts(self):
        rooms = {n: dict(bg_events=[], object_events=[]) for n in m.JOHTO + m.SINNOH}
        with patch.object(m, "replace"):
            return "\n".join(m.services(ROOT, rooms, Mock(text=lambda label, value: label)))

    def test_kurt_transaction_order(self):
        scripts = self.scripts()
        self.assertEqual(dict(m.BALLS), dict(White="Fast", Red="Level", Blue="Lure", Black="Heavy",
                                             Pink="Love", Green="Friend", Yellow="Moon"))
        for color, ball in m.BALLS:
            nut = "ITEM_"+color.upper()+"_APRICORN"
            item = "ITEM_"+ball.upper()+"_BALL"
            branch = scripts.split("HorizonM166_Make"+color+"::")[1].split("goto HorizonM166_End")[0]
            self.assertLess(branch.index("checkitem "+nut), branch.index("checkitemspace "+item))
            self.assertLess(branch.index("checkitemspace "+item), branch.index("giveitem "+item))
            self.assertIn("giveitem "+item+"\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM166_End\n\tremoveitem "+nut, branch)

    def test_gifts_and_payment(self):
        scripts = self.scripts()
        self.assertEqual(scripts.count("checkitemspace ITEM_TM10"), 1)
        self.assertLess(scripts.index("msgbox HorizonM166_TMText"), scripts.index("giveitem ITEM_TM10"))
        self.assertLess(scripts.index("giveitem ITEM_TM10"), scripts.index("setflag 4549"))
        self.assertLess(scripts.index("removeitem ITEM_ORAN_BERRY"), scripts.index("setflag 4548"))
        for qty, cost in (("", 500), (", 12", 6000)):
            self.assertIn(f"giveitem ITEM_MOOMOO_MILK{qty}\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM166_SaleEnd"
                          f"\n\tremovemoney {cost}", scripts)

    def test_linked_cartridge(self):
        bundle = os.environ.get("HORIZON_M166_BUNDLE")
        if not bundle:
            folder = Path(os.environ.get("HORIZON_GBA_WORK_ROOT", ROOT / ".local")) / "artifacts/gba"
            latest = folder / "latest.json"
            if not latest.is_file():
                self.skipTest("No local M5 release")
            bundle = folder / json.loads(latest.read_text())["path"]
            if "m166" not in json.loads((bundle/"receipt.json").read_text())["conversion"].get("m5_world", {}):
                self.skipTest("Latest release predates M16.6")
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, ROOT/"tools/gba_m166_verify.py", "--bundle", bundle,
                            "--case", "audit", "--out", out], check=True, cwd=ROOT)


if __name__ == "__main__":
    unittest.main()
