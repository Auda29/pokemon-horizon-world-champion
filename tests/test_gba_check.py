from pathlib import Path
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch

from tools import gba_check


class MarkdownLinkTests(unittest.TestCase):
    def test_slugify_heading_matches_github_punctuation_between_spaces(self):
        self.assertEqual(
            gba_check.slugify_heading("Dual-language (EN + DE) localization checks"),
            "dual-language-en--de-localization-checks",
        )
        self.assertEqual(
            gba_check.slugify_heading("Dual-language (EN and DE) localization checks"),
            "dual-language-en-and-de-localization-checks",
        )
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target = root / "evidence.md"
            target.write_text("## Dual-language (EN + DE) localization checks\n", encoding="utf-8")
            doc = root / "guide.md"
            doc.write_text("[bad](evidence.md#dual-language-en-de-localization-checks)\n", encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "missing anchor"):
                gba_check.check_markdown_files(root, [target, doc])
            doc.write_text("[ok](evidence.md#dual-language-en--de-localization-checks)\n", encoding="utf-8")
            self.assertEqual(gba_check.check_markdown_files(root, [target, doc]), (2, 1))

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


class ReleasePatchTests(unittest.TestCase):
    def test_only_a_deleted_pinned_bundle_with_verified_replacement_is_retired(self):
        with tempfile.TemporaryDirectory() as work, patch.object(gba_check, "ROOT", Path(work)):
            root = Path(work)
            (root / "config").mkdir()
            (root / "docs/patches").mkdir(parents=True)
            old = "docs/patches/pokemon-horizon-world-champion-beta-3.1.1.hzmp"
            current = root / gba_check.gba_release.HOSTED_PATCH
            manifest = root / "config/release-beta-3.3.0.json"
            for version, path, data in (("3.1.1", root / old, b"old"), ("3.3.0", current, b"new")):
                pin = {"filename": path.name, "sha256": hashlib.sha256(data).hexdigest()}
                (root / f"config/release-beta-{version}.json").write_text(json.dumps({"patch": pin}))
            with patch.object(gba_check.gba_release, "MANIFEST_PATH", manifest), \
                    patch.object(gba_check.subprocess, "check_output", return_value=b"old") as git:
                self.assertFalse(gba_check.removed_release_patch(old))
                current.write_bytes(b"new")
                self.assertTrue(gba_check.removed_release_patch(old))
                git.return_value = b"changed index"
                self.assertFalse(gba_check.removed_release_patch(old))
                git.return_value = b"old"
                current.write_bytes(b"wrong patch")
                self.assertFalse(gba_check.removed_release_patch(old))
                current.write_bytes(b"new")
                (root / old).write_bytes(b"old")
                self.assertFalse(gba_check.removed_release_patch(old))

    def test_retired_german_bundle_requires_its_own_replacement(self):
        with tempfile.TemporaryDirectory() as work, patch.object(gba_check, "ROOT", Path(work)):
            root = Path(work)
            (root / "config").mkdir()
            (root / "docs/patches").mkdir(parents=True)
            for tag in ("beta-3.2.0", "beta-3.3.0"):
                languages = {}
                for lang in ("en", "de"):
                    filename = f"pokemon-horizon-world-champion-{tag}-{lang}.hzmp"
                    digest = hashlib.sha256(filename.encode()).hexdigest()
                    languages[lang] = {"multirom_patch": {"filename": filename, "sha256": digest}}
                manifest = root / f"config/release-{tag}.json"
                manifest.write_text(json.dumps({"languages": languages}))
            old = "docs/patches/pokemon-horizon-world-champion-beta-3.2.0-de.hzmp"
            with patch.object(gba_check.gba_release, "MANIFEST_PATH", manifest), \
                    patch.object(gba_check.subprocess, "check_output", return_value=Path(old).name.encode()):
                for lang in ("en", "de"):
                    name = languages[lang]["multirom_patch"]["filename"]
                    (root / "docs/patches" / name).write_bytes(name.encode())
                    self.assertEqual(gba_check.removed_release_patch(old), lang == "de")
