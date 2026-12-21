from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools import gba_check


class MarkdownLinkTests(unittest.TestCase):
    def test_private_paths_are_rejected_even_when_the_file_exists(self):
        with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryDirectory(dir='/tmp') as private:
            root = Path(temp)
            artifact = Path(private) / 'receipt.json'
            artifact.touch()
            readme = root / 'README.md'
            with patch.object(gba_check, 'ROOT', root):
                readme.write_text(f'Receipt `{artifact}`\n')
                self.assertEqual(gba_check.check_markdown_links(), (1, 0))
                readme.write_text(f'[receipt]({artifact})\n\n[home]: </home/builder/receipt.json>\n')
                with self.assertRaises(SystemExit) as failure:
                    gba_check.check_markdown_links()
            self.assertIn(f"private filesystem link '{artifact}'", str(failure.exception))
            self.assertIn("private filesystem link '/home/builder/receipt.json'", str(failure.exception))

    def test_archived_patch_citation_is_limited_to_its_original_report_and_pin(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "config").mkdir()
            (root / "docs").mkdir()
            evidence = Path("docs/gba-beta-3-0-0-release-evidence.md")
            manifest = Path("config/release-beta-3.0.0.json")
            (root / manifest).write_bytes((gba_check.ROOT / manifest).read_bytes())
            text = (gba_check.ROOT / evidence).read_text()
            citation = next(line for line in text.splitlines() if "[official beta-3.0.0 patch]" in line)
            report = root / evidence
            report.write_text(citation)
            gba_check.check_markdown_files(root, [report])
            report.write_text(citation.replace("SHA-256 `", "SHA-256 `0"))
            with self.assertRaisesRegex(SystemExit, "incorrect historical patch citation"):
                gba_check.check_markdown_files(root, [report])
            active = root / "README.md"
            active.write_text(citation.replace("https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.0.0/docs/", ""))
            with self.assertRaisesRegex(SystemExit, "missing link target"):
                gba_check.check_markdown_files(root, [active])
