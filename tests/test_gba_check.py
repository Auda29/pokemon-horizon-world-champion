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
