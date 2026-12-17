"""M17.1 regression contracts, with a linked audit when an M5 bundle is supplied."""

import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from tools.ds_to_gba import johto_parity_m5, sinnoh_gyms_m5, sinnoh_parity_m5
from tools.ds_to_gba.services_m163 import SHOPS

ROOT = Path(__file__).resolve().parents[1]


class GameplayHardening(unittest.TestCase):
    def test_repeatable_breeding_items(self):
        items = SHOPS["Stones"].split()
        self.assertEqual(len(items), len(set(items)))
        self.assertIn("ICE_STONE", items)
        self.assertEqual({name for name in items if name.endswith("_INCENSE")},
                         {name+"_INCENSE" for name in "LUCK ODD ROCK SEA LAX ROSE PURE FULL WAVE".split()})

    def test_johto_after_battle_only(self):
        labels = Mock()
        labels.resolve.return_value = ["trainerbattle_single"]
        labels.battle.return_value = (None, ["intro", "defeat", "after"])
        labels.text.side_effect = lambda ref, _: ref
        for tid, expected in (("3151", "gentle LAPRAS"), ("3077", "fire act"), ("3076", "after")):
            writer = Mock()
            writer.render.side_effect = lambda label, value: value
            lines = johto_parity_m5.dialogue(writer, labels, "trainer", tid, "scene")
            self.assertEqual((lines["Intro"], lines["Defeat"]), ("intro", "defeat"))
            self.assertIn(expected, lines["After"])
            self.assertNotRegex(lines["After"], "week|Friday|radio")

    def test_patrol_and_rematch(self):
        for phase in ("Intro", "After"):
            line = sinnoh_parity_m5.ADAPT["Route212_North", 5, phase]
            self.assertIn("citizen", line)
            self.assertNotRegex(line, "night|late")
        text = sinnoh_gyms_m5.LEADERS["Fantina"].after_rematch
        self.assertIn("stage", text)
        self.assertNotIn("tomorrow", text)

    def test_bilingual_footers(self):
        def footer(page):
            html = (ROOT / "docs" / (page+".html")).read_text()
            return html.split("<footer", 1)[1].split("</footer>", 1)[0].split(">GitHub</a>", 1)[0]

        for home, suffix, license_name in (("index", "", "License"), ("de", "-de", "Lizenz")):
            self.assertIn('/LICENSE">'+license_name+"</a>", footer(home))
            for page in ("guide", "patcher"):
                self.assertEqual(footer(home), footer(page+suffix))

    def test_archive_navigation(self):
        doc = ROOT / "docs/build-and-release.md"
        targets = set(re.findall(r"\]\((\.\./[^)]+)\)", doc.read_text()))
        for path in ("config/release-alpha-2.2.0.json", "docker/Dockerfile.release", "config/gba-engine.lock.json",
                     "patcher/horizon-patcher.html", "CREDITS.md", "CHANGELOG.md"):
            self.assertIn("../"+path, targets)
            self.assertTrue((doc.parent / ".." / path).is_file())

    @unittest.skipUnless(os.environ.get("HORIZON_M171_BUNDLE"), "No M17.1 release specified")
    def test_linked_hardening(self):
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, ROOT/"tools/gba_m171_verify.py", "--case", "audit", "--out", out,
                            "--bundle", os.environ["HORIZON_M171_BUNDLE"]], check=True, cwd=ROOT)


if __name__ == "__main__":
    unittest.main()
