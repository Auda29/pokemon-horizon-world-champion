"""Asset-free host coverage for the beta-3.5.0 release wrapper and BPS codec."""

import copy
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from tools import bps, gba_release, release_ci


def checksummed(data):
    return data + struct.pack("<I", zlib.crc32(data))


def fixture_patch(source, target, actions):
    fields = b"".join(bps.encode_vlu(size) for size in (len(source), len(target), 0))
    checksums = struct.pack("<II", zlib.crc32(source), zlib.crc32(target))
    return checksummed(b"BPS1" + fields + actions + checksums)


def patch_actions(patch_bytes):
    cursor = 4
    end = len(patch_bytes) - 12
    for _ in range(3):
        size, cursor = bps.decode_vlu(patch_bytes, cursor, end)
    cursor += size
    while cursor < end:
        command, cursor = bps.decode_vlu(patch_bytes, cursor, end)
        action = command & 3
        yield action
        if action == bps.TARGET_READ:
            cursor += (command >> 2) + 1
        elif action in (bps.SOURCE_COPY, bps.TARGET_COPY):
            _, cursor = bps.decode_vlu(patch_bytes, cursor, end)


class BpsTests(unittest.TestCase):
    def test_integer_vectors(self):
        for number, encoded in [(0, "80"), (127, "ff"), (128, "0080"), (255, "7f80"), (256, "0081"),
                                (16511, "7fff"), (16512, "000080"), (2**64 - 1, "7f7e7e7e7e7e7e7e7e80")]:
            with self.subTest(number=number):
                expected = bytes.fromhex(encoded)
                self.assertEqual(bps.encode_vlu(number), expected)
                self.assertEqual(bps.decode_vlu(b"X" + expected + b"Y", 1), (number, 1 + len(expected)))

    def test_invalid_integer(self):
        for invalid in (-1, 2**64):
            with self.assertRaises(bps.BpsError):
                bps.encode_vlu(invalid)
        with self.assertRaisesRegex(bps.BpsError, "Truncated"):
            bps.decode_vlu(b"\x00\x80", 0, 1)
        with self.assertRaisesRegex(bps.BpsError, "Truncated"):
            bps.decode_vlu(b"\x80", 1)
        with self.assertRaisesRegex(bps.BpsError, "exceeds"):
            bps.decode_vlu(b"\x00" * 10 + b"\x80")

    def test_round_trips(self):
        for source, target in (
            (b"", b""),
            (b"x", b""),
            (b"", b"x" * 2048),
            (b"equal", b"equal"),
            (b"base", b"base and more"),
            (b"base and more", b"base"),
            (b"abc" * 99, b"XYZ" * 300 + b"abc" * 40 + b"XYZ" * 200),
            (b"old header" + bytes(range(256)) * 300, b"new" + bytes(range(256)) * 600),
        ):
            with self.subTest(source_size=len(source), target_size=len(target)):
                patch_bytes = bps.create_bps(source, target)
                self.assertEqual(bps.apply_bps(source, patch_bytes), target)

    def test_encoder_uses_each_action(self):
        source = b"same header; original padding; SOURCE FROM ELSEWHERE"
        target = b"same header; MORE LITERAL; SOURCE FROM ELSEWHERE" + b"abc" * 60
        patch_bytes = bps.create_bps(source, target)
        self.assertEqual(set(patch_actions(patch_bytes)), set(range(4)))
        self.assertEqual(bps.apply_bps(source, patch_bytes), target)

    def test_signed_offsets_and_overlapping_copy(self):
        source = b"abcdef"
        target = b"efabefabefefab"
        # SourceCopy(4, 2), SourceCopy(-6, 2), TargetCopy(0, 6), TargetCopy(-6, 4)
        actions = bytes.fromhex("8688868d97808f8d")
        self.assertEqual(bps.apply_bps(source, fixture_patch(source, target, actions)), target)

    def test_metadata_and_crc_trailer(self):
        source, target = b"source", b"target"
        metadata = "Pokémon Horizon".encode("utf-8")
        patch_bytes = bps.create_bps(source, target, metadata)
        self.assertEqual(bps.inspect_bps(patch_bytes), bps.BpsInfo(
            len(source), len(target), metadata, zlib.crc32(source), zlib.crc32(target),
            zlib.crc32(patch_bytes[:-4]),
        ))
        self.assertEqual(bps.create_bps(source, target, metadata), patch_bytes)

    def test_rejects_bad_magic_truncation_and_bad_patch_crc(self):
        patch_bytes = bps.create_bps(b"a", b"output")
        with self.assertRaisesRegex(bps.BpsError, "magic"):
            bps.apply_bps(b"a", b"IPS1" + patch_bytes[4:])
        with self.assertRaisesRegex(bps.BpsError, "Truncated"):
            bps.apply_bps(b"a", patch_bytes[:10])
        with self.assertRaisesRegex(bps.BpsError, "Patch CRC32"):
            bps.inspect_bps(patch_bytes[:-1] + bytes([patch_bytes[-1] ^ 1]))
        with self.assertRaisesRegex(bps.BpsError, "Truncated"):
            bps.apply_bps(b"a", fixture_patch(b"a", b"ab", b"\x85a"))

    def test_rejects_bad_source_and_target_checksums(self):
        patch_bytes = bps.create_bps(b"source", b"x")
        with self.assertRaisesRegex(bps.BpsError, "Source size"):
            bps.apply_bps(b"too short or too long", patch_bytes)
        with self.assertRaisesRegex(bps.BpsError, "Source CRC32"):
            bps.apply_bps(b"sourcd", patch_bytes)
        with self.assertRaisesRegex(bps.BpsError, "Target CRC32"):
            bps.apply_bps(b"source", fixture_patch(b"source", b"x", b"\x81y"))

    def test_rejects_invalid_action_bounds(self):
        for actions, error in (
            (b"", "Target size mismatch"),
            (b"\x84", "exceeds target size"),
            (b"\x82\x86", "SourceCopy exceeds source bounds"),
            (b"\x82\x83", "SourceCopy exceeds source bounds"),
            (b"\x83\x80", "TargetCopy starts outside"),
        ):
            with self.subTest(actions=actions), self.assertRaisesRegex(bps.BpsError, error):
                bps.apply_bps(b"a", fixture_patch(b"a", b"x", actions))
        with self.assertRaisesRegex(bps.BpsError, "SourceRead exceeds source size"):
            bps.apply_bps(b"a", fixture_patch(b"a", b"ab", b"\x84"))


class ManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = gba_release.read_json(gba_release.MANIFEST_PATH)
        cls.lock = gba_release.read_json(gba_release.LOCK_PATH)

    def test_manifest_matches_lock_and_release_pins(self):
        gba_release.verify_manifest(self.manifest, self.lock)
        self.assertEqual(self.manifest["version"], "beta-3.5.0")
        self.assertEqual(self.manifest["source_commit"], "552927b396d50cd0e89ca44267077588203a48f1")
        self.assertEqual(self.manifest["source_sha"], self.manifest["source_commit"])
        self.assertEqual(self.manifest["languages"]["en"]["elf_size_bytes"], 35248372)
        self.assertEqual(self.manifest["languages"]["de"]["elf_size_bytes"], 35346480)
        self.assertEqual(self.manifest["release_date"], "2027-01-01")
        self.assertEqual(len(self.manifest["donor_commits"]), 5)
        self.assertEqual(self.manifest["rom"]["sha256"],
                         "148690e0297a216a4807945cdf3c394536f50b784796755bdd7d073a1b1bec34")
        self.assertEqual(self.manifest["elf"]["sha256"],
                         "e707feb743ec9d61488289ff540570162bd77caaa96a03980e74e7c25d4f3e91")
        self.assertEqual(self.manifest["patch"]["size_bytes"], 9877895)
        self.assertEqual(self.manifest["patch"]["sha256"],
                         "0d665ae62bcb5f84e0c0c4c44c26eb63b6b748b24a022e27209d66b52de8af3a")
        self.assertEqual(self.manifest["languages"]["de"]["target_rom"]["sha256"],
                         "c1281116a56ef780c791541a7018d7a7fa14e3db33711bcedcc65da3b3317486")
        self.assertEqual(self.manifest["languages"]["de"]["elf_sha256"],
                         "20da39e30e5c8c3ccfabe37d1728c9414eceb45c7a4facfaff8ceb37fbcfad05")
        self.assertEqual(self.manifest["languages"]["de"]["multirom_patch"]["size_bytes"], 10347344)
        self.assertEqual(self.manifest["languages"]["de"]["multirom_patch"]["sha256"],
                         "504df14122afc3add6a4df414cc00168708264ed97dd1209d46edfd040a0af72")
        self.assertEqual(self.manifest["docker_image"]["id"],
                         "sha256:6ac8513845e053b622a455ad9287cafae2b3b4ec0f25678019e8338e585e1c52")
        self.assertEqual(self.manifest["frozen_m4"]["rom_sha256"],
                         "d4a399fdb9ab133496b041dc6205de79963f24dabfcd3e9b3e4de975c167b4f1")
        self.assertEqual(self.manifest["frozen_m4"]["rom_used_bytes"], 20597820)
        self.assertEqual(self.manifest["retail_base_rom"]["sha1"], "f3ae088181bf583e55daf962a92bb46f4f1d07b7")
        measured = self.manifest["measured"]
        self.assertEqual((measured["rom_used_bytes"], measured["rom_file_bytes"]), (23303992, 33554432))
        self.assertEqual((measured["ewram_used_bytes"], measured["iwram_used_bytes"]), (224534, 27240))
        self.assertEqual((measured["save_block1_bytes"], measured["save_block2_bytes"],
                          measured["save_block3_bytes"], measured["pokemon_storage_bytes"]),
                         (14144, 2544, 4, 34144))
        self.assertEqual((measured["hzsv_v3_bytes"], measured["save_block1_headroom_after_hzsv_bytes"]), (1024, 1728))

    def test_manifest_rejects_invalid_parity_and_budget(self):
        for group, key, value, diagnostic in (
            ("donor_commits", "johto", "a" * 40, "Donor commits"),
            ("retail_base_rom", "revision", 1, "Retail base ROM differs"),
            ("ram_budgets", "ewram_ceiling_bytes", 262145, "RAM budgets"),
            ("measured", "iwram_used_bytes", 32769, "iwram_used_bytes"),
            ("measured", "save_block1_headroom_after_hzsv_bytes", 1729, "headroom"),
            ("measured", "rom_file_bytes", 16777216, "Padded ROM"),
            ("rom", "sha256", "invalid", "Top-level rom differs"),
            ("patch", "size_bytes", 0, "Top-level patch differs"),
            ("patch", "sha256", "invalid", "Top-level patch differs"),
            ("docker_image", "id", "invalid", "Docker image pin"),
        ):
            with self.subTest(group=group, key=key):
                altered = copy.deepcopy(self.manifest)
                altered[group][key] = value
                with self.assertRaisesRegex(gba_release.ReleaseError, diagnostic):
                    gba_release.verify_manifest(altered, self.lock)


class PublicationTests(unittest.TestCase):
    def test_hash_pinned_linux_wheels_required_in_both_jobs(self):
        requirements = (gba_release.ROOT / "config/ci-requirements.txt").read_text()
        pins = " ".join(line.split("#")[0].strip().rstrip("\\") for line in requirements.splitlines()).split()
        self.assertEqual(pins[0], "Pillow==11.1.0")
        self.assertCountEqual(pins[1:], [
            "--hash=sha256:7fdadc077553621911f27ce206ffcbec7d3f8d7b50e0da39f10997e8e2bb7f6a",
            "--hash=sha256:9aa9aeddeed452b2f616ff5507459e7bab436916ccb10961c4a382cd3e03f47f",
        ])
        for name in ("check.yml", "release.yml"):
            workflow = (gba_release.ROOT / ".github/workflows" / name).read_text()
            self.assertIn("ubuntu-24.04", workflow)
            self.assertIn("python-version: '3.12'", workflow)
            # The colon followed by a space in :all: is invalid in a plain YAML scalar.
            self.assertIn("run: |\n          python3 -m pip install --no-cache-dir "
                          "--only-binary=:all: --require-hashes -r config/ci-requirements.txt", workflow)
            self.assertNotIn("Pillow==", workflow)

    @unittest.skipUnless(shutil.which("jq") and shutil.which("bash"), "requires the release runner's Bash and jq")
    def test_gate_requires_tag_on_main_and_row_for_same_successful_check(self):
        workflow = (gba_release.ROOT / ".github/workflows/release.yml").read_text()
        gate = workflow.split("\n  verify-source:\n", 1)[1].split("\n  publish:\n", 1)[0]
        script = textwrap.dedent(gate.split("        run: |\n", 1)[1])
        # Only the GitHub API is stubbed. Execute the precise Actions code against
        # a real repository with an annotated ancestor tag and a divergent tag.
        stub = """
gh() {
  if [[ "$*" == "api --method GET repos/test/project/environments/release" ]]; then
    printf '%s' "$DEPLOYMENT_ENVIRONMENT"
    return "$ENVIRONMENT_STATUS"
  fi
  [[ "$*" == "api --method GET repos/test/project/actions/workflows/check.yml/runs -f head_sha=$TAG_COMMIT -f event=push -f branch=main -f status=success -F per_page=1" ]] || return 2
  printf '%s' "$RESPONSE"
  return "$API_STATUS"
}
"""
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            repo = root / "test/project.git"
            repo.mkdir(parents=True)

            def git(*args):
                return subprocess.check_output(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
                    cwd=repo, text=True,
                ).strip()

            git("init", "--quiet", "-b", "main")
            git("commit", "--quiet", "--allow-empty", "-m", "Checked commit")
            sha = git("rev-parse", "HEAD")
            git("tag", "-a", "beta-1.0.0", "-m", "Checked")
            git("commit", "--quiet", "--allow-empty", "-m", "Advance main")
            head = git("rev-parse", "HEAD")
            git("checkout", "--quiet", "-b", "side", sha)
            git("commit", "--quiet", "--allow-empty", "-m", "Unmerged")
            git("tag", "beta-2.0.0")
            side = git("rev-parse", "HEAD")
            row = {"id": 123, "head_sha": sha, "head_branch": "main", "event": "push",
                   "path": ".github/workflows/check.yml", "head_repository": {"full_name": "test/project"},
                   "status": "completed", "conclusion": "success"}

            reviewer = {"type": "User", "reviewer": {"id": 71}}
            rule = {"type": "required_reviewers", "id": 17, "reviewers": [reviewer]}
            protected = {"name": "release", "protection_rules": [rule]}

            def run(rows, *, tag="beta-1.0.0", commit=sha, status=0, environment=protected,
                    env_status=0, success=False):
                with tempfile.TemporaryDirectory(dir=root) as runner:
                    summary = Path(runner) / "summary"
                    env = dict(os.environ, GITHUB_SERVER_URL=root.as_uri(), GH_REPO="test/project",
                               TAG_COMMIT=commit, RELEASE_TAG=tag, RESPONSE=json.dumps({"workflow_runs": rows}),
                               DEPLOYMENT_ENVIRONMENT=json.dumps(environment), ENVIRONMENT_STATUS=str(env_status),
                               API_STATUS=str(status), GITHUB_STEP_SUMMARY=str(summary))
                    result = subprocess.run(["bash", "-c", stub + script], cwd=runner,
                                            capture_output=True, text=True, env=env, timeout=15)
                    if success:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertIn(sha, summary.read_text())
                        self.assertIn("/actions/runs/123", summary.read_text())
                    else:
                        self.assertNotEqual(result.returncode, 0, rows)
                        self.assertFalse(summary.exists())

            run([row], success=True)
            run([row], env_status=1)
            branch = {"type": "branch_policy", "id": 18}
            team = dict(rule, reviewers=[dict(reviewer, type="Team")])
            run([row], environment=dict(protected, protection_rules=[branch, team]), success=True)
            for rules in ([branch], [dict(rule, reviewers=[])], [dict(rule, reviewers=[{}])],
                          [dict(rule, reviewers=None)], [branch, dict(rule, reviewers=[{"type": "User"}])]):
                run([row], environment=dict(protected, protection_rules=rules))
            for environment in (None, {}, dict(protected, name="other"),
                                dict(protected, protection_rules=[]), dict(protected, protection_rules=[{}])):
                with self.subTest(environment=environment):
                    run([row], environment=environment)
            run([])
            run([row], status=1)
            run([dict(row, head_sha=head)], commit=head)  # Tag drift
            run([dict(row, head_sha=side)], tag="beta-2.0.0", commit=side)
            for change in ({"head_sha": head}, {"head_branch": "side"}, {"event": "pull_request"},
                           {"status": "in_progress"}, {"conclusion": "failure"}, {"id": None},
                           {"path": ".github/workflows/other.yml"}, {"head_repository": {"full_name": "fork/project"}}):
                with self.subTest(change=change):
                    run([dict(row, **change)])

    def test_verification_summary_only_exposes_reviewed_fields(self):
        names = (release_ci.RELEASE_MANIFEST, release_ci.INPUT_MANIFEST, release_ci.EVIDENCE,
                 release_ci.HOSTED_PATCH)
        members = {name: (gba_release.ROOT / name).read_bytes() for name in names}
        evidence = members[release_ci.EVIDENCE]
        marker = b'"game_source_sha":'
        self.assertEqual(evidence.count(marker), 1)
        members[release_ci.EVIDENCE] = evidence.replace(marker, b'"private": "/secret/save.sav", ' + marker)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "private.log"
            path.write_text("/secret/test.sav\nRan 73 tests in 0.015s\n\nOK (skipped=5)\n")
            raw = release_ci.verification_summary(members, path)
            self.assertNotIn(b"/secret", raw)
            self.assertNotIn(str(path).encode(), raw)
            summary = json.loads(raw)
            self.assertEqual(summary["public_tests"], {"total": 73, "passed": 68, "skipped": 5})
            self.assertEqual(summary["native_checks"]["native_arm_tests"], 278)
            self.assertEqual(summary["native_checks"]["reconstructions"], 16)
            self.assertEqual(summary["native_checks"]["tamper_rejections"], 72)
            self.assertEqual(summary["native_checks"]["cold_continues"], 18)
            self.assertEqual(summary["native_checks"]["advanced_continues"], 12)
            self.assertEqual(summary["native_checks"]["advanced_fallback"], 6)
            self.assertEqual(summary["native_checks"]["ferry_departures"], 48)
            self.assertEqual(summary["native_checks"]["post_recovery_departures"], 24)
            self.assertEqual(summary["native_checks"]["save_inspections"], 50)
            self.assertEqual(summary["native_checks"]["stack_probes"], 48)
            self.assertEqual(summary["native_checks"]["minimum_stack_margin_bytes"], 2196)
            self.assertEqual(summary["native_checks"]["stack_guard_bytes"], 1024)
            self.assertEqual(summary["native_checks"]["stack_top_offset_bytes"], 32320)
            self.assertEqual(summary["native_checks"]["maximum_stack_depth_bytes"], 2884)
            self.assertEqual(summary["native_checks"]["map_layout_probes"], 95)
            self.assertEqual(summary["native_checks"]["battery_images"], 289)
            self.assertEqual(summary["native_checks"]["music_tracks"], 168)
            for bad in ("", "OK", "Ran 10 tests in 0.1s\n\nFAILED (errors=1)",
                        "Ran 1 test in 0.1s\n\nOK (skipped=2)", "Ran 1 test in 0.1s\n\nOK\nFAILED"):
                path.write_text(bad)
                with self.assertRaises(gba_release.ReleaseError):
                    release_ci.verification_summary(members, path)
            path.write_text("Ran 1 test in 0.001s\n\nOK\n")
            self.assertEqual(release_ci.public_test_counts(path), {"total": 1, "passed": 1, "skipped": 0})

        for key, value in (("elf_sha256", "0" * 64), ("rom_sha256", "1" * 64), ("patch_sha256", "2" * 64),
                           ("game_source_sha", "a" * 40), ("native_arm_tests", 251), ("reconstructions", False),
                           ("resolved_sample_peak", 7), ("music_loops", 1), ("music_tracks", 167),
                           ("tamper_rejections", -1), ("cold_continues", 0),
                           ("advanced_continues", 0), ("advanced_fallback", 13), ("save_inspections", False),
                           ("sinjoh_continues", 3), ("sinjoh_inspections", 7),
                           ("m23_checks_en", 16), ("m23_checks_de", 16),
                           ("ferry_departures", 47), ("post_recovery_departures", 48),
                           ("minimum_stack_margin_bytes", 1023), ("battery_images", False),
                           ("stack_guard_bytes", 1), ("literal_minimum_bytes", 64),
                           ("three_way_build_match", False), ("iwram_static_limit", 32768),
                           ("maximum_stack_depth_bytes", 32000), ("stack_top_offset_bytes", 32768),
                           ("game_source_sha", "/secret/private.git"), ("literal_matches", 1)):
            with self.subTest(field=key):
                before, body = evidence.split(b"```json\n")
                data, after = body.split(b"\n```", 1)
                record = json.loads(data)
                record[key] = value
                members[release_ci.EVIDENCE] = before + b"```json\n" + json.dumps(record).encode() + b"\n```" + after
                with self.assertRaises(gba_release.ReleaseError):
                    release_ci.verification_summary(members, None)


class RetailBaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected = gba_release.read_json(gba_release.LOCK_PATH)["retail_base_rom"]
        cls.base = bytearray(cls.expected["size_bytes"])
        cls.base[0xAC:0xB0] = b"BPEE"

    def test_rejects_wrong_size(self):
        with self.assertRaisesRegex(gba_release.ReleaseError, "size"):
            gba_release.validate_base_rom(self.base[:-1], self.expected)

    def test_rejects_wrong_game_code(self):
        other = self.base.copy()
        other[0xAC:0xB0] = b"BPRE"
        with self.assertRaisesRegex(gba_release.ReleaseError, "game code"):
            gba_release.validate_base_rom(other, self.expected)

    def test_rejects_wrong_revision(self):
        other = self.base.copy()
        other[0xBC] = 1
        with self.assertRaisesRegex(gba_release.ReleaseError, "revision"):
            gba_release.validate_base_rom(other, self.expected)

    def test_rejects_wrong_sha1_even_with_correct_header(self):
        with self.assertRaisesRegex(gba_release.ReleaseError, "SHA-1"):
            gba_release.validate_base_rom(self.base, self.expected)

    def test_accepts_exact_checksum_and_header(self):
        expected = {**self.expected, "sha1": hashlib.sha1(self.base).hexdigest()}
        gba_release.validate_base_rom(self.base, expected)


class DonorTests(unittest.TestCase):
    def test_fetch_pinned_commit_and_refuse_dirty_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary)
            upstream = work / "upstream"
            upstream.mkdir()
            gba_release.git(upstream, "init", "--quiet")
            (upstream / "donor.txt").write_text("pinned\n")
            gba_release.git(upstream, "add", "donor.txt")
            gba_release.git(upstream, "-c", "user.name=Horizon Tests", "-c", "user.email=horizon@example.test",
                            "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "Pinned donor")
            commit = gba_release.git(upstream, "rev-parse", "HEAD")
            checkout = work / "local" / "donor"
            with patch.object(gba_release, "pinned_repositories", return_value=[(checkout, str(upstream), commit)]):
                with self.assertRaisesRegex(gba_release.ReleaseError, "Missing pinned checkout"):
                    gba_release.fetch_donors({}, check_only=True)
                self.assertFalse(checkout.parent.exists())
                gba_release.fetch_donors({}, check_only=False)
                gba_release.fetch_donors({}, check_only=True)
                self.assertEqual(gba_release.git(checkout, "rev-parse", "HEAD"), commit)
                (checkout / "donor.txt").write_text("local edits\n")
                with self.assertRaisesRegex(gba_release.ReleaseError, "local changes"):
                    gba_release.fetch_donors({}, check_only=False)
                self.assertEqual((checkout / "donor.txt").read_text(), "local edits\n")


class ReleaseCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name)

    def run_cli(self, *args, succeeds=True):
        result = subprocess.run(
            [sys.executable, "-B", "-S", str(gba_release.ROOT / "tools/gba_release.py"), *map(str, args)],
            cwd=self.work, capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode == 0, succeeds, result.stdout + result.stderr)
        return result

    def test_help(self):
        result = self.run_cli("--help")
        self.assertIn("verify-manifest", result.stdout)

    def test_verify_manifest(self):
        result = self.run_cli("verify-manifest")
        self.assertIn("Verified beta-3.5.0 manifest", result.stdout)
        wrong = self.work / "wrong.gba"
        wrong.write_bytes(b"fake ROM")
        self.assertIn("Release ROM size", self.run_cli("verify-manifest", "--rom", wrong, succeeds=False).stderr)

    def test_custom_base_round_trip_and_default_strict_rejection(self):
        base, target = self.work / "base.gba", self.work / "target.gba"
        patch_file, out = self.work / "out.bps", self.work / "out.gba"
        retail_size = gba_release.read_json(gba_release.LOCK_PATH)["retail_base_rom"]["size_bytes"]
        base.write_bytes(b"x" * retail_size)
        target.write_bytes(b"golden target" * 100)
        patch_args = ("patch", "--base-rom", base, "--target-rom", target, "--out", patch_file)
        apply_args = ("apply", "--base-rom", base, "--patch", patch_file, "--out", out)

        self.assertIn("game code", self.run_cli(*patch_args, succeeds=False).stderr)
        self.assertFalse(patch_file.exists())
        result = self.run_cli(*patch_args, "--allow-custom-base")
        self.assertIn("Non-official test mode", result.stdout)
        self.assertIn("one-bit change", result.stdout)
        self.assertIn(b"NON-OFFICIAL TEST ONLY", bps.inspect_bps(patch_file.read_bytes()).metadata)
        self.assertIn("game code", self.run_cli(*apply_args, succeeds=False).stderr)
        self.assertFalse(out.exists())
        self.run_cli(*apply_args, "--allow-custom-base")
        self.assertEqual(out.read_bytes(), target.read_bytes())

        base.write_bytes(bytes([ord("x") ^ 1]) + b"x" * (retail_size - 1))
        self.assertIn("Source CRC32 mismatch", self.run_cli(*apply_args, "--allow-custom-base", succeeds=False).stderr)
        self.assertEqual(out.read_bytes(), target.read_bytes())


if __name__ == "__main__":
    unittest.main()
