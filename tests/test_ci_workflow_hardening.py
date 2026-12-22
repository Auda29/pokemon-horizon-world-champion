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

from tools import release_ci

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
TAG = "beta-3.3.0"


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

    def test_workflow_timeouts_cover_full_test_suite(self):
        check_yml = (WORKFLOWS / "check.yml").read_text()
        self.assertIn("timeout-minutes: 15", check_yml)
        package_job = RELEASE.split("\n  package:\n", 1)[1].split("\n  verify-source:\n", 1)[0]
        self.assertIn("timeout-minutes: 20", package_job)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.stage_release(TAG)

    def stage_release(self, tag, *, extra=(), omit=()):
        self.tag = tag
        stem = f"pokemon-horizon-world-champion-{tag}"
        names = [
            "RELEASE_NOTES.md",
            "VERIFICATION.txt",
            "horizon-patcher.html",
            "multirom-inputs.json",
            f"{stem}-de.hzmp",
            f"{stem}-en.hzmp",
            f"{stem}-tools.tar.gz",
            f"{stem}-tools.zip",
            f"release-{tag}.json",
        ]
        names = sorted([n for n in names if n not in set(omit)] + list(extra))
        digests = {name: hashlib.sha256(name.encode()).hexdigest() for name in names}
        for name in names:
            (self.root / name).write_text(name)
        sums = "".join(f"{digest}  {name}\n" for name, digest in digests.items())
        (self.root / "SHA256SUMS.txt").write_text(sums)
        self.sums = digests["SHA256SUMS.txt"] = hashlib.sha256(sums.encode()).hexdigest()
        self.draft = {"id": 41, "url": "https://api.github.com/repos/test/example/releases/41",
                      "tag_name": tag, "draft": True, "prerelease": tag.startswith(("alpha-", "beta-")), "assets": [
            {"id": i, "name": name, "digest": "sha256:" + digest, "state": "uploaded"}
            for i, (name, digest) in enumerate(reversed(digests.items()), 101)]}

    def publish(self, damage="", success=False, fault="", created=None, published=None, expect_remote=True):
        script = textwrap.dedent(RELEASE.split("\n  publish:\n")[1].split("        run: |\n")[1])
        # Serve the REST resources by their immutable IDs. Unknown endpoints
        # (including any tag-based publication) cannot mark the test a success.
        stubs = r"""
git() {
    printf 'git %s\n' "$*" >> remote_called
    [[ "$1" == ls-remote ]] || return 1
    if [[ -f downloaded && "$FAULT" == tag-moved ]]; then echo "stale refs/tags/$RELEASE_TAG"; return; fi
    printf '%s\trefs/tags/%s\n' "$PACKAGE_SHA" "$RELEASE_TAG"
}
gh() {
    printf 'gh %s\n' "$*" >> remote_called
    [[ "$1" == api ]] || return 1
    local repo="repos/test/example/releases" method=GET
    shift
    if [[ "$1" == --method ]]; then method=$2; shift 2; fi
    case "$method $1" in
        "GET --paginate")
            [[ "$2" == "$repo?per_page=100" ]] || return 1
            case "$FAULT" in
                empty) return 0 ;;
                malformed) echo '{"message":"unavailable"}'; return ;;
                truncated) echo '[{"tag_name":"older"}]'; printf '[{"tag_name":'; return ;;
                lookup) echo '[]'; return 1 ;;
                exists) echo '[{"tag_name":"older"}]'; printf '[{"tag_name":"%s"}]' "$RELEASE_TAG"; return ;;
            esac
            echo '[{"tag_name":"older"}]'; echo '[]' ;;
        "POST $repo")
            touch created
            [[ " $* " == *" -f tag_name=$RELEASE_TAG "* && " $* " == *" -F body=@RELEASE_NOTES.md "* &&
               " $* " == *" -F draft=true -F prerelease=$EXPECTED_PRERELEASE "* ]] || return 1
            cat created.json
            [[ "$FAULT" != creation ]] ;;
        "POST https://uploads.github.com/$repo/41/assets?name="*)
            [[ "$2" == -H && "$3" == "Content-Type: application/octet-stream" &&
               "$4" == --input && "$5" == "${1##*=}" && -f "$5" ]] || return 1
            echo "$5" >> uploads
            [[ "$FAULT" != upload ]] ;;
        "GET $repo/41")
            diff -u <(printf '%s\n' "${assets[@]}" | sort) <(sort uploads) || return 1
            if [[ "$FAULT" == unavailable ]]; then return 1; fi
            if [[ -f downloaded && "$FAULT" == changed ]]; then cat changed.json
            elif [[ -f downloaded && "$FAULT" == replacement ]]; then cat replacement.json
            elif [[ -f downloaded && "$FAULT" == missing ]]; then return 1
            elif [[ -f downloaded && "$FAULT" == swapped ]]; then cat swapped.json
            else cat draft.json; fi ;;
        "GET $repo/assets/"*)
            [[ "$2" == -H && "$3" == "Accept: application/octet-stream" ]] || return 1
            local file
            file=$(cat "asset-${1##*/}") || return 1
            touch downloaded
            cat "$file"
            if [[ "$DAMAGE" == "$file" ]]; then echo tampered; fi
            [[ "$FAULT" != download ]] ;;
        "PATCH $repo/41")
            [[ "$2" == -F && "$3" == draft=false && -f downloaded ]] || return 1
            touch attempted
            cat published.json
            [[ "$FAULT" != finalize ]] ;;
        *) echo "Unexpected API request $method $*" >&2; return 1 ;;
    esac
}
"""
        for marker in ("remote_called", "created", "uploads", "downloaded", "attempted"):
            (self.root / marker).unlink(missing_ok=True)
        for asset in self.draft["assets"]:
            (self.root / f'asset-{asset["id"]}').write_text(asset["name"])
        replacement = dict(self.draft, id=42, url=self.draft["url"].replace("/41", "/42"))
        swapped = [dict(a, id=a["id"] + 20) for a in self.draft["assets"]]
        for name, response in (
            ("created", {**self.draft, "assets": [], **(created or {})}),
            ("draft", self.draft), ("changed", dict(self.draft, assets=self.draft["assets"][:-1])),
            ("swapped", dict(self.draft, assets=swapped)), ("replacement", replacement),
            ("published", {**self.draft, "draft": False, **(published or {})}),
        ):
            (self.root / f"{name}.json").write_text(json.dumps(response))
        result = subprocess.run(["bash", "-ec", stubs + script], cwd=self.root, capture_output=True,
                                text=True, env={"PATH": os.environ["PATH"], "TMPDIR": str(self.root),
                                                "DAMAGE": damage, "FAULT": fault, "GH_REPO": "test/example",
                                                "GITHUB_SERVER_URL": "https://example.invalid",
                                                "EXPECTED_PRERELEASE": str(self.tag.startswith(("alpha-", "beta-"))).lower(),
                                                "RELEASE_TAG": self.tag, "PACKAGE_SHA": "1" * 40, "SUMS_SHA": self.sums})
        self.assertEqual((self.root / "remote_called").exists(), expect_remote, result.stderr)
        lookup_failed = fault in ("lookup", "empty", "exists", "malformed", "truncated")
        finalized = expect_remote and (success or published is not None or fault == "finalize")
        downloaded = expect_remote and (finalized or bool(damage) or fault in (
            "changed", "tag-moved", "replacement", "missing", "swapped", "download"))
        self.assertEqual((self.root / "created").exists(), expect_remote and not lookup_failed, result.stderr)
        self.assertEqual((self.root / "downloaded").exists(), downloaded, result.stderr)
        self.assertEqual((self.root / "attempted").exists(), finalized, result.stderr)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        if not expect_remote or created is not None or lookup_failed or fault == "creation":
            self.assertFalse((self.root / "uploads").exists(), result.stderr)
        return result

    def test_exact_draft_can_publish(self):
        for tag in (TAG, "alpha-1.0.0", "v3.1.0"):
            with self.subTest(tag=tag):
                self.stage_release(tag)
                self.publish(success=True)
                uploaded = (self.root / "uploads").read_text().splitlines()
                self.assertEqual(len(uploaded), 10)
                self.assertIn("SHA256SUMS.txt", uploaded)
                self.assertIn("VERIFICATION.txt", uploaded)
                self.assertIn(f"pokemon-horizon-world-champion-{tag}-en.hzmp", uploaded)
                self.assertIn(f"pokemon-horizon-world-champion-{tag}-de.hzmp", uploaded)

    def test_dual_language_inventory_enforces_mandatory_assets_and_rejects_extras(self):
        stem = f"pokemon-horizon-world-champion-{TAG}"
        cases = (
            ("missing_manifest", {"omit": (f"release-{TAG}.json",)}, (f"-release-{TAG}.json",)),
            ("missing_en_patch", {"omit": (f"{stem}-en.hzmp",)}, (f"-{stem}-en.hzmp",)),
            ("missing_de_patch", {"omit": (f"{stem}-de.hzmp",)}, (f"-{stem}-de.hzmp",)),
            ("missing_verification_txt", {"omit": ("VERIFICATION.txt",)}, ("-VERIFICATION.txt",)),
            ("extra_unexpected_file", {"extra": ("unexpected.txt",)}, ("+unexpected.txt",)),
            (
                "legacy_unsuffixed_patch",
                {"omit": (f"{stem}-en.hzmp", f"{stem}-de.hzmp", "VERIFICATION.txt"),
                 "extra": (f"{stem}.hzmp",)},
                (f"-{stem}-en.hzmp", f"-{stem}-de.hzmp", "-VERIFICATION.txt", f"+{stem}.hzmp"),
            ),
        )
        for label, kwargs, expected_diffs in cases:
            with self.subTest(case=label):
                with tempfile.TemporaryDirectory() as tmp:
                    prev_root = self.root
                    self.root = Path(tmp)
                    try:
                        self.stage_release(TAG, **kwargs)
                        # Inventory diff fails BEFORE any remote stub (`git ls-remote` or `gh api`) is entered.
                        result = self.publish(fault="lookup", success=False, expect_remote=False)
                        self.assertFalse((self.root / "remote_called").exists())
                        self.assertFalse((self.root / "created").exists())
                        self.assertFalse((self.root / "uploads").exists())
                        output = result.stdout + result.stderr
                        for diff_line in expected_diffs:
                            self.assertIn(diff_line, output)
                    finally:
                        self.root = prev_root

    def test_real_release_ci_package_inventory_passes_publish_shell(self):
        with tempfile.TemporaryDirectory() as tmp:
            kit_dir = Path(tmp) / "kit"
            release_ci.package(TAG, kit_dir)
            prev_root, prev_sums, prev_draft = self.root, self.sums, self.draft
            try:
                self.root = kit_dir
                self.tag = TAG
                sums_bytes = (kit_dir / "SHA256SUMS.txt").read_bytes()
                self.sums = hashlib.sha256(sums_bytes).hexdigest()
                digests = {}
                for line in sums_bytes.decode("ascii").splitlines():
                    digest, name = line.split("  ", 1)
                    digests[name] = digest
                self.assertEqual(len(digests), 9)
                digests["SHA256SUMS.txt"] = self.sums
                self.draft = {
                    "id": 41,
                    "url": "https://api.github.com/repos/test/example/releases/41",
                    "tag_name": TAG,
                    "draft": True,
                    "prerelease": True,
                    "assets": [
                        {"id": i, "name": name, "digest": "sha256:" + digest, "state": "uploaded"}
                        for i, (name, digest) in enumerate(sorted(digests.items()), 101)
                    ],
                }
                self.publish(success=True)
                uploaded = (self.root / "uploads").read_text().splitlines()
                self.assertEqual(len(uploaded), 10)
                self.assertEqual(set(uploaded), set(digests.keys()))
            finally:
                self.root, self.sums, self.draft = prev_root, prev_sums, prev_draft

    def test_existing_draft_or_failed_lookup_prevents_creation(self):
        for fault in ("lookup", "empty", "malformed", "truncated", "exists"):
            with self.subTest(fault=fault):
                self.publish(fault=fault)

    def test_creation_response_must_identify_the_requested_empty_draft(self):
        for field, value in (("id", True), ("id", 0), ("url", "https://api.github.com/repos/other/repo/releases/41"),
                             ("tag_name", "v1.0.0"), ("draft", False), ("prerelease", False),
                             ("assets", self.draft["assets"])):
            with self.subTest(field=field):
                self.publish(created={field: value})

    def test_replacement_draft_or_asset_cannot_publish(self):
        for fault in ("replacement", "missing", "swapped"):
            with self.subTest(fault=fault):
                self.publish(fault=fault)

    def test_failed_or_wrong_finalization_is_not_success(self):
        self.publish(fault="finalize")
        assets = self.draft["assets"]
        for field, value in (("draft", True), ("id", 42), ("prerelease", False), ("tag_name", "wrong"),
                             ("url", "https://api.github.com/repos/other/repo/releases/41"),
                             ("assets", assets[:-1]), ("assets", [dict(assets[0], id=999)] + assets[1:]),
                             ("assets", [dict(assets[0], state="starter")] + assets[1:]),
                             ("assets", [dict(assets[0], digest=None)] + assets[1:])):
            with self.subTest(field=field):
                self.publish(published={field: value})

    def test_wrong_tag_or_non_draft_cannot_publish(self):
        for field, value in (("draft", False), ("tag_name", "v1.0.0")):
            with self.subTest(field=field):
                previous = self.draft[field]
                self.draft[field] = value
                self.publish()
                self.draft[field] = previous

    def test_api_failure_or_change_during_download_cannot_publish(self):
        for fault in ("creation", "upload", "unavailable", "download", "changed", "tag-moved"):
            with self.subTest(fault=fault):
                self.publish(fault=fault)

    def test_remote_inventory_must_match_including_checksum_asset(self):
        assets = self.draft["assets"]
        for wrong in (assets[:-1], assets + [assets[-1]], assets[:-1] + [assets[0]],
                      [dict(assets[0], id=assets[1]["id"])] + assets[1:],
                      [dict(assets[0], id=False)] + assets[1:],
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
