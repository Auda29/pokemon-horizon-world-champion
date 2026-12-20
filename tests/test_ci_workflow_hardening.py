"""Run the actual publication shell offline, including its failure paths."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import textwrap
import unittest

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github/workflows"
# Verified against each release's action.yml (runs.using: node24). setup-node's
# node-version selects the project test runtime, independently of this list.
NODE24 = {
    "checkout": ("3d3c42e5aac5ba805825da76410c181273ba90b1", "v7.0.1"),
    "setup-python": ("6d4fd22b20465ccc0f7354476588e8df7c9ca0e0", "v7.1.0"),
    "setup-node": ("8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce", "v7.2.0"),
    "upload-artifact": ("cf430e030ddbb5b0abf93d22962f4752f3646cd9", "v7.0.2"),
    "download-artifact": ("9000827ccba6bdab643e8b6fd33ac0654aef8333", "v8.0.2"),
}
RELEASE = (WORKFLOWS / "release.yml").read_text()
TAG = "beta-3.1.0"


class WorkflowTests(unittest.TestCase):
    def test_only_reviewed_node24_pins_and_no_persisted_checkout_credentials(self):
        for name, actions in (("check", list(NODE24)[:3]), ("release", list(NODE24))):
            source = (WORKFLOWS / f"{name}.yml").read_text()
            steps = re.findall(r"(?m)^\s*(?:- )?uses: (.*)$", source)
            self.assertEqual(steps, [f"actions/{action}@{NODE24[action][0]} # {NODE24[action][1]}"
                                     for action in actions])
            checkout = source.split("uses: actions/checkout@", 1)[1].split("\n      - ", 1)[0]
            self.assertEqual(re.findall(r"(?m)^          persist-credentials: (.*)$", checkout), ["false"])
        self.assertNotIn("actions/checkout", RELEASE.split("\n  publish:\n")[1])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        stem = f"pokemon-horizon-world-champion-{TAG}"
        names = sorted(["horizon-patcher.html", "multirom-inputs.json", "RELEASE_NOTES.md",
                        f"{stem}-tools.tar.gz", f"{stem}-tools.zip", f"{stem}.hzmp", f"release-{TAG}.json"])
        digests = {name: hashlib.sha256(name.encode()).hexdigest() for name in names}
        for name in names:
            (self.root / name).write_text(name)
        sums = "".join(f"{digest}  {name}\n" for name, digest in digests.items())
        (self.root / "SHA256SUMS.txt").write_text(sums)
        self.sums = digests["SHA256SUMS.txt"] = hashlib.sha256(sums.encode()).hexdigest()
        self.draft = {"tag_name": TAG, "draft": True, "assets": [
            {"name": name, "digest": "sha256:" + digest, "state": "uploaded"}
            for name, digest in reversed(digests.items())]}

    def publish(self, damage="", success=False, fault=""):
        script = textwrap.dedent(RELEASE.split("\n  publish:\n")[1].split("        run: |\n")[1])
        # Only the actual workflow can mark the stub draft published. Exercise
        # sha256sum, loops, pipefail and the inline verifier without a token.
        stubs = r"""
git() {
    [[ "$1" == ls-remote ]] || return 1
    if [[ -f downloaded && "$FAULT" == tag-moved ]]; then echo "stale refs/tags/$RELEASE_TAG"; return; fi
    printf '%s\trefs/tags/%s\n' "$PACKAGE_SHA" "$RELEASE_TAG"
}
gh() {
    case "$1 $2" in
        "release view")
            [[ -f created && "$4" == --json && "$5" == apiUrl && "$6" == --jq && "$7" == .apiUrl ]] || return 1
            echo draft-api ;;
        "release create") [[ " $* " == *" --draft "* ]] && touch created ;;
        "api draft-api")
            if [[ "$FAULT" == unavailable ]]; then return 1; fi
            if [[ -f downloaded && "$FAULT" == changed ]]; then cat changed.json; else cat draft.json; fi ;;
        "release download")
            [[ "$3" == "$RELEASE_TAG" && "$4" == --dir ]] || return 1
            touch downloaded
            cp "${assets[@]}" "$5/"
            if [[ -n "$DAMAGE" ]]; then echo tampered >> "$5/$DAMAGE"; fi ;;
        "release edit") [[ "$3" == "$RELEASE_TAG" && "$4" == --draft=false ]] && touch published ;;
        *) return 1 ;;
    esac
}
"""
        for marker in ("created", "downloaded", "published"):
            (self.root / marker).unlink(missing_ok=True)
        (self.root / "draft.json").write_text(json.dumps(self.draft))
        (self.root / "changed.json").write_text(json.dumps(dict(self.draft, assets=self.draft["assets"][:-1])))
        result = subprocess.run(["bash", "-ec", stubs + script], cwd=self.root, capture_output=True,
                                text=True, env={"PATH": os.environ["PATH"], "TMPDIR": str(self.root),
                                                "DAMAGE": damage, "FAULT": fault, "GH_REPO": "test/example",
                                                "GITHUB_SERVER_URL": "https://example.invalid",
                                                "RELEASE_TAG": TAG, "PACKAGE_SHA": "1" * 40, "SUMS_SHA": self.sums})
        self.assertTrue((self.root / "created").exists(), result.stderr)
        self.assertEqual((self.root / "downloaded").exists(), success or bool(damage) or fault in ("changed", "tag-moved"),
                         result.stderr)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        self.assertEqual((self.root / "published").exists(), success, result.stderr)

    def test_exact_draft_can_publish(self):
        self.publish(success=True)

    def test_wrong_tag_or_non_draft_cannot_publish(self):
        for field, value in (("draft", False), ("tag_name", "v1.0.0")):
            with self.subTest(field=field):
                previous = self.draft[field]
                self.draft[field] = value
                self.publish()
                self.draft[field] = previous

    def test_api_failure_or_change_during_download_cannot_publish(self):
        for fault in ("unavailable", "changed", "tag-moved"):
            with self.subTest(fault=fault):
                self.publish(fault=fault)

    def test_remote_inventory_must_match_including_checksum_asset(self):
        assets = self.draft["assets"]
        for wrong in (assets[:-1], assets + [assets[-1]], assets[:-1] + [assets[0]],
                      [dict(assets[0], digest=None)] + assets[1:],
                      [dict(assets[0], digest="sha256:" + "0" * 64)] + assets[1:],
                      assets[:-1] + [dict(assets[-1], digest="sha256:" + "0" * 64)],
                      assets[:-1] + [dict(assets[-1], state="starter")]):
            with self.subTest(assets=wrong):
                self.draft["assets"] = wrong
                self.publish()

    def test_matching_metadata_cannot_hide_bad_downloaded_bytes(self):
        for name in ("SHA256SUMS.txt", "RELEASE_NOTES.md"):
            with self.subTest(name=name):
                self.publish(damage=name)
