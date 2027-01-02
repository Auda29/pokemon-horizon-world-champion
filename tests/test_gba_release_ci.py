"""Public beta release checks that do not require private cartridges."""

import json
import re
import unittest

from tools import release_ci


class ReleaseEvidenceTests(unittest.TestCase):
    def test_site_media_stays_out_of_tools_archives(self):
        for path in release_ci.ARCHIVE_FILES:
            self.assertFalse(path.startswith("docs/media/"), path)

    def test_release_evidence_covers_both_languages_and_all_legacy_saves(self):
        evidence = (release_ci.ROOT / release_ci.EVIDENCE).read_text(encoding="utf-8")
        [block] = re.findall(r"## Recorded native checks\n\n```json\n(.*?)\n```", evidence, re.S)
        checks = json.loads(block)
        self.assertEqual(set(checks["languages"]), {"en", "de"})
        self.assertEqual(checks["native_arm_tests"], 281)
        self.assertEqual(checks["cold_continues"], 20)
        self.assertEqual(checks["sinjoh_continues"], 4)
        self.assertEqual(checks["sinjoh_inspections"], 8)
        self.assertEqual(checks["m23_checks_en"], 17)
        self.assertEqual(checks["m23_checks_de"], 17)
        self.assertEqual(checks["m24_checks_en"], 24)
        self.assertEqual(checks["m24_checks_de"], 24)
        self.assertEqual(checks["m24_same_language_continues"], 10)
        self.assertEqual(checks["m24_swaps"], 10)
        self.assertEqual(checks["m24_followers"], 20)
        self.assertEqual(checks["m24_inspections"], 20)
        self.assertEqual(checks["advanced_continues"], 12)
        self.assertEqual(checks["advanced_fallback"], 6)
        self.assertEqual(checks["save_inspections"], 72)
        self.assertEqual(checks["ferry_departures"], 48)
        self.assertEqual(checks["post_recovery_departures"], 24)
        self.assertEqual(checks["tamper_rejections"], 72)
        self.assertEqual(checks["language_swaps"], 3)
        self.assertEqual(checks["player_checks"], 4)
        self.assertEqual(checks["title_options_checks"], 4)
        for lang in checks["languages"]:
            self.assertIn(f"| beta-3.5.0 | {release_ci.RELEASE_NOTES_TAG}-{lang} |", evidence)
            self.assertIn(f"| beta-3.4.2 | {release_ci.RELEASE_NOTES_TAG}-{lang} |", evidence)
            self.assertIn(f"| beta-3.4.1 | {release_ci.RELEASE_NOTES_TAG}-{lang} |", evidence)
            self.assertIn(f"| beta-3.4.0 | {release_ci.RELEASE_NOTES_TAG}-{lang} |", evidence)
            self.assertIn(f"| beta-3.3.0 | {release_ci.RELEASE_NOTES_TAG}-{lang} |", evidence)
