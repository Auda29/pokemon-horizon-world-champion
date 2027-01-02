"""Asset-free tests for dual-language (en/de) release manifests, CLI flags, and packaging."""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import re
import subprocess
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from tools import gba_check, gba_release, hzmp, multirom_patcher, release_ci

ROOT = Path(__file__).resolve().parents[1]
LOCK = gba_release.read_json(gba_release.LOCK_PATH)
BASE_MANIFEST = gba_release.read_json(gba_release.MANIFEST_PATH)
BASE_INPUTS = gba_release.read_json(multirom_patcher.MANIFEST_PATH)


def make_fixture_rom(pin: dict, size: int = 512) -> bytes:
    data = bytearray(hashlib.shake_256(pin["id"].encode()).digest(size))
    code_off, rev_off = (0xAC, 0xBC) if pin["platform"] == "gba" else (0x0C, 0x1E)
    data[code_off:code_off + 4] = pin["game_code"].encode("ascii")
    data[rev_off] = pin["revision"]
    return bytes(data)


def make_target_rom(seed: bytes, size: int = 4096) -> bytes:
    data = bytearray(hashlib.shake_256(seed).digest(size))
    data[0xAC:0xB0] = b"BPEE"
    data[0xBC] = 0
    return bytes(data)


def make_dual_manifest(tag: str = "beta-3.6.0", *, rom_size: int | None = None,
                       en_rom: bytes | None = None, de_rom: bytes | None = None,
                       en_patch: bytes | None = None, de_patch: bytes | None = None) -> dict:
    manifest = copy.deepcopy(BASE_MANIFEST)
    manifest["version"] = tag
    manifest["release_date"] = "2027-01-02"
    stem = f"pokemon-horizon-world-champion-{tag}"
    target_size = rom_size if rom_size is not None else manifest["measured"]["rom_file_bytes"]
    en_sha = hashlib.sha256(en_rom).hexdigest() if en_rom is not None else "1" * 64
    de_sha = hashlib.sha256(de_rom).hexdigest() if de_rom is not None else "2" * 64
    en_elf = "3" * 64
    de_elf = "4" * 64
    en_patch_size = len(en_patch) if en_patch is not None else 9_100_000
    de_patch_size = len(de_patch) if de_patch is not None else 9_250_000
    en_patch_sha = hashlib.sha256(en_patch).hexdigest() if en_patch is not None else "5" * 64
    de_patch_sha = hashlib.sha256(de_patch).hexdigest() if de_patch is not None else "6" * 64

    manifest["languages"] = {
        "en": {
            "lang": "en",
            "label_en": "English ROM",
            "label_de": "Englische ROM",
            "rom_filename": f"{stem}-en.gba",
            "target_rom": {
                "size_bytes": target_size,
                "sha256": en_sha,
                "game_code": "BPEE",
                "revision": 0,
            },
            "elf_sha256": en_elf,
            "multirom_patch": {
                "filename": f"{stem}-en.hzmp",
                "size_bytes": en_patch_size,
                "sha256": en_patch_sha,
                "literal_audit_min_bytes": 16,
                "literal_audit_matches": 0,
            },
        },
        "de": {
            "lang": "de",
            "label_en": "German ROM",
            "label_de": "Deutsche ROM",
            "rom_filename": f"{stem}-de.gba",
            "target_rom": {
                "size_bytes": target_size,
                "sha256": de_sha,
                "game_code": "BPEE",
                "revision": 0,
            },
            "elf_sha256": de_elf,
            "multirom_patch": {
                "filename": f"{stem}-de.hzmp",
                "size_bytes": de_patch_size,
                "sha256": de_patch_sha,
                "literal_audit_min_bytes": 16,
                "literal_audit_matches": 0,
            },
        },
    }
    manifest["rom"] = {
        "filename": f"{stem}-en.gba",
        "sha256": en_sha,
        "game_code": "BPEE",
        "revision": 0,
    }
    manifest["elf"] = {"sha256": en_elf}
    manifest["patch"] = {
        "filename": f"{stem}-en.hzmp",
        "size_bytes": en_patch_size,
        "sha256": en_patch_sha,
    }
    return manifest


class DualLanguageManifestTests(unittest.TestCase):
    def test_valid_dual_language_manifest_passes_release_and_gba_check(self):
        manifest = make_dual_manifest("beta-3.6.0")
        gba_release.verify_manifest(manifest, LOCK, expected_version="beta-3.6.0")
        gba_check.check_release_manifest(manifest, LOCK, expected_version="beta-3.6.0")
        self.assertEqual(
            gba_release.hosted_patches_for_manifest(manifest),
            {
                "en": "docs/patches/pokemon-horizon-world-champion-beta-3.6.0-en.hzmp",
                "de": "docs/patches/pokemon-horizon-world-champion-beta-3.6.0-de.hzmp",
            },
        )
        # Top-level legacy mirrors are optional when languages is defined.
        minimal = copy.deepcopy(manifest)
        for key in ("rom", "elf", "patch"):
            del minimal[key]
        gba_release.verify_manifest(minimal, LOCK, expected_version="beta-3.6.0")

    def test_dual_language_manifest_rejects_missing_keys_bad_digests_and_duplicates(self):
        base = make_dual_manifest("beta-3.6.0")

        cases = [
            ("missing_key", lambda m: m["languages"]["de"].pop("label_de"), "missing required keys"),
            ("nonzero_audit", lambda m: m["languages"]["de"]["multirom_patch"].__setitem__("literal_audit_matches", 1),
             "zero literal_audit_matches"),
            ("bad_audit_min", lambda m: m["languages"]["de"]["multirom_patch"].__setitem__("literal_audit_min_bytes", 24),
             "literal_audit_min_bytes"),
            ("bad_rom_sha", lambda m: m["languages"]["de"]["target_rom"].__setitem__("sha256", "xyz"),
             "target_rom SHA-256"),
            ("bad_elf_sha", lambda m: m["languages"]["de"].__setitem__("elf_sha256", "bad"),
             "elf_sha256"),
            ("bad_patch_sha", lambda m: m["languages"]["de"]["multirom_patch"].__setitem__("sha256", "bad"),
             "multirom_patch SHA-256"),
            ("dup_rom_sha", lambda m: m["languages"]["de"]["target_rom"].__setitem__(
                "sha256", m["languages"]["en"]["target_rom"]["sha256"]), "Duplicate target_rom SHA-256"),
            ("dup_elf_sha", lambda m: m["languages"]["de"].__setitem__(
                "elf_sha256", m["languages"]["en"]["elf_sha256"]), "Duplicate elf_sha256"),
            ("dup_patch_sha", lambda m: m["languages"]["de"]["multirom_patch"].__setitem__(
                "sha256", m["languages"]["en"]["multirom_patch"]["sha256"]), "Duplicate multirom_patch SHA-256"),
            ("bad_de_filename", lambda m: m["languages"]["de"].__setitem__(
                "rom_filename", m["languages"]["en"]["rom_filename"]), "invalid rom_filename"),
            ("mirror_mismatch", lambda m: m["rom"].__setitem__("sha256", "9" * 64),
             "Top-level rom differs"),
        ]
        for label, mutate, pattern in cases:
            with self.subTest(case=label):
                altered = copy.deepcopy(base)
                mutate(altered)
                with self.assertRaisesRegex(gba_release.ReleaseError, pattern):
                    gba_check.check_release_manifest(altered, LOCK, expected_version="beta-3.6.0")

    def test_legacy_manifest_rejects_unconfigured_de_language(self):
        legacy = gba_release.read_json(ROOT / "config/release-beta-3.1.1.json")
        self.assertEqual(gba_release.language_spec(legacy, "en")["rom_filename"],
                         "pokemon-horizon-world-champion-beta-3.1.1.gba")
        with self.assertRaisesRegex(gba_release.ReleaseError, "Language 'de' is not defined"):
            gba_release.language_spec(legacy, "de")

    def test_build_command_plumbs_strict_l10n_for_non_english(self):
        en_cmd = gba_release.build_command("m5", "en")
        de_cmd = gba_release.build_command("m5", "de")
        self.assertNotIn("--strict-l10n", en_cmd)
        self.assertNotIn("--lang", en_cmd)
        self.assertEqual(de_cmd[-3:], ["--lang", "de", "--strict-l10n"])

    def test_clean_build_and_verify_rom_for_de_language(self):
        en_rom = make_target_rom(b"en-rom", size=4096)
        de_rom = make_target_rom(b"de-rom", size=4096)
        de_elf = b"ELF-DE-FIXTURE"
        manifest = make_dual_manifest("beta-3.6.0", rom_size=4096, en_rom=en_rom, de_rom=de_rom)
        manifest["languages"]["de"]["elf_sha256"] = hashlib.sha256(de_elf).hexdigest()

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "build-de"
            seen_cmd: list[str] = []

            def fake_run(cmd, cwd, env, check):
                seen_cmd.extend(cmd)
                bundle = Path(env["HORIZON_GBA_WORK_ROOT"]) / "artifacts/gba/builds/fake"
                bundle.mkdir(parents=True)
                (bundle / "pokeemerald-release.gba").write_bytes(de_rom)
                (bundle / "pokeemerald-release.elf").write_bytes(de_elf)
                receipt = {
                    "profile": manifest["profile"],
                    "compiler": manifest["compiler"],
                    "upstream_commit": manifest["upstream_commit"],
                    "donor_commits": manifest["donor_commits"],
                    "budgets": manifest["budgets"],
                    "measured": manifest["measured"],
                    "sha256": {
                        "pokeemerald-release.gba": hashlib.sha256(de_rom).hexdigest(),
                        "pokeemerald-release.elf": hashlib.sha256(de_elf).hexdigest(),
                    },
                }
                (bundle / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
                (bundle.parent.parent / "latest.json").write_text(
                    json.dumps({"path": "builds/fake"}), encoding="utf-8"
                )
                return subprocess.CompletedProcess(cmd, 0)

            with mock.patch.object(gba_release.subprocess, "run", side_effect=fake_run):
                _, hashes = gba_release.clean_build(work, manifest, lang="de")

            self.assertEqual(seen_cmd[-3:], ["--lang", "de", "--strict-l10n"])
            self.assertEqual(hashes["rom"], manifest["languages"]["de"]["target_rom"]["sha256"])
            self.assertEqual(hashes["elf"], manifest["languages"]["de"]["elf_sha256"])

            # validate_release_rom accepts exact language ROM and rejects the other language's ROM.
            gba_release.validate_release_rom(en_rom, manifest, lang="en")
            gba_release.validate_release_rom(de_rom, manifest, lang="de")
            with self.assertRaisesRegex(gba_release.ReleaseError, "SHA-256"):
                gba_release.validate_release_rom(en_rom, manifest, lang="de")


class DualLanguagePackagingTests(unittest.TestCase):
    def test_release_ci_dual_language_prepare_and_9_asset_package(self):
        tag = "beta-3.6.0"
        stem = f"pokemon-horizon-world-champion-{tag}"
        sources = [make_fixture_rom(pin, size=512) for pin in BASE_INPUTS["sources"]]
        en_rom = make_target_rom(b"horizon-en-beta-3.6.0", size=4096)
        de_rom = make_target_rom(b"horizon-de-beta-3.6.0", size=4096)
        # Include copied slices from each retail source so HZMP bundles are realistic.
        en_rom = en_rom[:256] + b"".join(s[32:128] for s in sources) + en_rom[256 + 4 * 96:]
        de_rom = de_rom[:256] + b"".join(s[48:144] for s in sources) + de_rom[256 + 4 * 96:]

        custom_sources = [
            {
                "id": pin["id"],
                "title": pin["title"],
                "platform": pin["platform"],
                "game_code": pin["game_code"],
                "revision": pin["revision"],
                "size_bytes": len(data),
                "sha1": hashlib.sha1(data).hexdigest(),
            }
            for pin, data in zip(BASE_INPUTS["sources"], sources)
        ]
        en_patch = hzmp.create_hzmp(
            sources, en_rom, custom_sources, release_version=tag,
            target_filename=f"{stem}-en.gba", custom_inputs=False,
        )
        de_patch = hzmp.create_hzmp(
            sources, de_rom, custom_sources, release_version=tag,
            target_filename=f"{stem}-de.gba", custom_inputs=False,
        )
        manifest = make_dual_manifest(
            tag, rom_size=len(en_rom), en_rom=en_rom, de_rom=de_rom,
            en_patch=en_patch, de_patch=de_patch,
        )
        manifest["retail_inputs"] = custom_sources
        manifest["measured"]["rom_file_bytes"] = len(en_rom)
        manifest["measured"]["rom_used_bytes"] = 3000
        manifest["frozen_m4"]["rom_used_bytes"] = 2000
        # Align lock & retail base ROM sizes for the synthetic fixture.
        lock = copy.deepcopy(LOCK)
        lock["retail_base_rom"] = {
            **lock["retail_base_rom"],
            "size_bytes": len(sources[0]),
            "sha1": custom_sources[0]["sha1"],
        }
        manifest["retail_base_rom"] = copy.deepcopy(lock["retail_base_rom"])
        inputs = {
            "release_version": tag,
            "target_rom_sha256": hashlib.sha256(en_rom).hexdigest(),
            "target_rom_size_bytes": len(en_rom),
            "sources": custom_sources,
        }
        hosted_patches_js = {
            lang: {
                "lang": lang,
                "label_en": spec["label_en"],
                "label_de": spec["label_de"],
                "rom_filename": spec["rom_filename"],
                "target_rom_sha256": spec["target_rom"]["sha256"],
                "target_rom_size_bytes": spec["target_rom"]["size_bytes"],
                "url": f"./patches/{spec['multirom_patch']['filename']}",
                "filename": spec["multirom_patch"]["filename"],
                "size_bytes": spec["multirom_patch"]["size_bytes"],
                "sha256": spec["multirom_patch"]["sha256"],
            }
            for lang, spec in manifest["languages"].items()
        }
        hosted_en_legacy = {
            k: hosted_patches_js["en"][k] for k in ("url", "filename", "size_bytes", "sha256")
        }

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "config").mkdir()
            (root / "docs/patches").mkdir(parents=True)
            (root / "patcher").mkdir()

            manifest_rel = f"config/release-{tag}.json"
            inputs_rel = "config/multirom-inputs.json"
            evidence_rel = f"docs/gba-{tag.replace('.', '-')}-release-evidence.md"
            (root / manifest_rel).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            (root / inputs_rel).write_text(json.dumps(inputs, indent=2), encoding="utf-8")
            (root / "config/gba-engine.lock.json").write_text(json.dumps(lock, indent=2), encoding="utf-8")
            (root / f"docs/patches/{stem}-en.hzmp").write_bytes(en_patch)
            (root / f"docs/patches/{stem}-de.hzmp").write_bytes(de_patch)

            native_checks = {
                "rom_sha256": manifest["languages"]["en"]["target_rom"]["sha256"],
                "elf_sha256": manifest["languages"]["en"]["elf_sha256"],
                "patch_sha256": manifest["languages"]["en"]["multirom_patch"]["sha256"],
                "native_arm_tests": 253,
                "reconstructions": 8,
                "tamper_rejections": 32,
                "cold_continues": 5,
                "advanced_continues": 12,
                "advanced_fallback": 6,
                "save_inspections": 72,
                "sinjoh_continues": 4,
                "sinjoh_inspections": 8,
                "m23_checks_en": 17,
                "m23_checks_de": 17,
                "m24_checks_en": 24,
                "m24_checks_de": 24,
                "m24_same_language_continues": 10,
                "m24_swaps": 10,
                "m24_followers": 20,
                "m24_inspections": 20,
                "ferry_departures": 48,
                "post_recovery_departures": 24,
                "stack_probes": 23,
                "stack_top_offset_bytes": gba_release.SP_INITIAL,
                "maximum_stack_depth_bytes": 2884,
                "stack_guard_bytes": 1024,
                "minimum_stack_margin_bytes": 1440,
                "battery_images": 296,
                "map_layout_probes": 2277792,
                "saved_music_ids": 20,
                "music_tracks": 168,
                "resolved_sample_peak": 6,
                "music_loops": 2,
                "literal_minimum_bytes": 16,
                "literal_matches": 0,
                "three_way_build_match": True,
                "iwram_static_limit": gba_release.IWRAM_STATIC_CEILING,
                "game_source_sha": manifest["source_commit"],
                "libmgba_version": "0.10.3",
                "languages": {
                    "en": {
                        "rom_sha256": manifest["languages"]["en"]["target_rom"]["sha256"],
                        "elf_sha256": manifest["languages"]["en"]["elf_sha256"],
                        "patch_sha256": manifest["languages"]["en"]["multirom_patch"]["sha256"],
                        "iwram_used_bytes": manifest["measured"]["iwram_used_bytes"],
                    },
                    "de": {
                        "rom_sha256": manifest["languages"]["de"]["target_rom"]["sha256"],
                        "elf_sha256": manifest["languages"]["de"]["elf_sha256"],
                        "patch_sha256": manifest["languages"]["de"]["multirom_patch"]["sha256"],
                        "iwram_used_bytes": manifest["measured"]["iwram_used_bytes"],
                    },
                },
            }
            (root / evidence_rel).write_text(
                f"# Evidence\n\n## Recorded native checks\n\n```json\n{json.dumps(native_checks, indent=2)}\n```\n",
                encoding="utf-8",
            )
            app_js = (
                f"export const PINS = {json.dumps(inputs, indent=2)};\n"
                f'export const OUTPUT_FILENAME = "{stem}-en.gba";\n'
                f"export const HOSTED_HZMP_PATCH = {json.dumps(hosted_en_legacy, indent=2)};\n"
                f"export const HOSTED_HZMP_PATCHES = {json.dumps(hosted_patches_js, indent=2)};\n"
            )
            (root / "docs/patcher-app.js").write_text(app_js, encoding="utf-8")
            offline_url = f"{release_ci.REPOSITORY}/releases/download/{tag}/horizon-patcher.html"
            for page in ("docs/patcher.html", "docs/patcher-de.html"):
                (root / page).write_text(
                    f'<script type="module" src="patcher-app.js"></script><a href="{offline_url}">offline</a>\n',
                    encoding="utf-8",
                )
            offline_html = (
                '<script id="horizon-bundle" type="application/octet-stream"></script>\n'
                f'<script id="horizon-pins" type="application/json">{json.dumps(inputs, indent=2)}</script>\n'
                '<script id="horizon-codecs">\n'
                f'const OUTPUT_FILENAME = "{stem}-en.gba";\n'
                f"const HOSTED_HZMP_PATCH = {json.dumps(hosted_en_legacy, indent=2)};\n"
                f"const HOSTED_HZMP_PATCHES = {json.dumps(hosted_patches_js, indent=2)};\n"
                "</script>\n"
            )
            (root / "patcher/horizon-patcher.html").write_text(offline_html, encoding="utf-8")

            synthetic_slots = {
                pin["id"]: (pin["platform"], pin["game_code"], pin["size_bytes"])
                for pin in custom_sources
            }
            out_dir = root / "release-kit"
            archive_files = (
                "config/gba-engine.lock.json",
                inputs_rel,
                manifest_rel,
                evidence_rel,
                "patcher/horizon-patcher.html",
            )

            with (
                mock.patch.object(release_ci, "ROOT", root),
                mock.patch.object(release_ci, "RELEASE_NOTES_TAG", tag),
                mock.patch.object(release_ci, "RELEASE_MANIFEST", manifest_rel),
                mock.patch.object(release_ci, "INPUT_MANIFEST", inputs_rel),
                mock.patch.object(release_ci, "EVIDENCE", evidence_rel),
                mock.patch.object(release_ci, "ARCHIVE_FILES", archive_files),
                mock.patch.object(gba_release, "MANIFEST_PATH", root / manifest_rel),
                mock.patch.object(gba_release, "LOCK_PATH", root / "config/gba-engine.lock.json"),
                mock.patch.object(multirom_patcher, "MANIFEST_PATH", root / inputs_rel),
                mock.patch.object(multirom_patcher, "SLOTS", synthetic_slots),
                mock.patch.object(
                    gba_release, "verify_manifest",
                    side_effect=lambda m, l, expected_version=None: gba_release.verify_languages(m, l),
                ),
            ):
                # Corrupting the DE patch must fail verify_web_patcher / prepare!
                (root / f"docs/patches/{stem}-de.hzmp").write_bytes(de_patch[:-1] + bytes([de_patch[-1] ^ 1]))
                with self.assertRaisesRegex(gba_release.ReleaseError, "does not match HOSTED_HZMP_PATCH"):
                    release_ci.prepare(tag)
                (root / f"docs/patches/{stem}-de.hzmp").write_bytes(de_patch)

                metadata = release_ci.package(tag, out_dir)

                # Negative T2 checks: mismatched DE digests, missing language, or bad DE IWRAM must fail packaging.
                def mutate_evidence(mutator):
                    altered = copy.deepcopy(native_checks)
                    mutator(altered)
                    (root / evidence_rel).write_text(
                        f"# Evidence\n\n## Recorded native checks\n\n```json\n{json.dumps(altered, indent=2)}\n```\n",
                        encoding="utf-8",
                    )

                neg_cases = (
                    ("de_rom_mismatch", lambda n: n["languages"]["de"].__setitem__("rom_sha256", "a" * 64), "does not match release outputs"),
                    ("de_elf_mismatch", lambda n: n["languages"]["de"].__setitem__("elf_sha256", "b" * 64), "does not match release outputs"),
                    ("de_patch_mismatch", lambda n: n["languages"]["de"].__setitem__("patch_sha256", "c" * 64), "does not match release outputs"),
                    ("missing_de_lang", lambda n: n["languages"].pop("de"), "languages do not match"),
                    ("extra_lang", lambda n: n["languages"].__setitem__("fr", copy.deepcopy(n["languages"]["de"])), "languages do not match"),
                    ("de_iwram_stack_overflow", lambda n: n["languages"]["de"].__setitem__("iwram_used_bytes", gba_release.IWRAM_STATIC_CEILING), "Invalid native IWRAM"),
                )
                for label, mutator, pattern in neg_cases:
                    with self.subTest(t2_negative=label):
                        mutate_evidence(mutator)
                        with self.assertRaisesRegex(gba_release.ReleaseError, pattern):
                            release_ci.package(tag, root / f"bad-{label}")

                # Restore valid evidence and test T3 parity both WITH and WITHOUT test_log / Git SHA.
                mutate_evidence(lambda _: None)
                test_log = root / "public-tests.log"
                test_log.write_text("Ran 827 tests in 12.345s\n\nOK (skipped=16)\n", encoding="utf-8")
                with mock.patch.object(gba_release, "git", return_value="d" * 40):
                    (root / ".git").mkdir()
                    try:
                        out_with_log = root / "kit-with-log"
                        release_ci.package(tag, out_with_log, test_log=test_log)
                        with zipfile.ZipFile(out_with_log / f"{stem}-tools.zip") as zf_log:
                            summary_with_log = json.loads(zf_log.read("verification-summary.json"))
                        ver_with_log = (out_with_log / "VERIFICATION.txt").read_text(encoding="utf-8")
                        self.assertIn(f"Source SHA:   {summary_with_log['source_sha']}", ver_with_log)
                        pt = summary_with_log["public_tests"]
                        self.assertIn(
                            f"Public tests: {pt['total']} total, {pt['passed']} passed, {pt['skipped']} skipped",
                            ver_with_log,
                        )
                    finally:
                        (root / ".git").rmdir()

            self.assertEqual(set(metadata["languages"].keys()), {"en", "de"})

            expected_hashed_assets = {
                f"{stem}-en.hzmp",
                f"{stem}-de.hzmp",
                "horizon-patcher.html",
                f"{stem}-tools.tar.gz",
                f"{stem}-tools.zip",
                f"release-{tag}.json",
                "multirom-inputs.json",
                "VERIFICATION.txt",
                "RELEASE_NOTES.md",
            }
            self.assertEqual(len(expected_hashed_assets), 9)
            self.assertEqual({p.name for p in out_dir.iterdir()}, expected_hashed_assets | {"SHA256SUMS.txt"})

            sums = (out_dir / "SHA256SUMS.txt").read_text(encoding="ascii").splitlines()
            self.assertEqual(len(sums), 9)
            for line in sums:
                digest_hex, asset_name = line.split("  ", 1)
                self.assertIn(asset_name, expected_hashed_assets)
                self.assertEqual(hashlib.sha256((out_dir / asset_name).read_bytes()).hexdigest(), digest_hex)

            # Both .hzmp patches match verbatim, and standalone embeds EN patch.
            self.assertEqual((out_dir / f"{stem}-en.hzmp").read_bytes(), en_patch)
            self.assertEqual((out_dir / f"{stem}-de.hzmp").read_bytes(), de_patch)
            standalone = (out_dir / "horizon-patcher.html").read_bytes()
            embedded = re.search(rb'<script id="horizon-bundle" [^>]+>([^<]+)</script>', standalone)[1]
            self.assertEqual(base64.b64decode(embedded, validate=True), en_patch)

            # Both tools archives contain both EN and DE .hzmp patches plus verification-summary.json.
            with zipfile.ZipFile(out_dir / f"{stem}-tools.zip") as zf:
                names = set(zf.namelist())
                self.assertIn(f"docs/patches/{stem}-en.hzmp", names)
                self.assertIn(f"docs/patches/{stem}-de.hzmp", names)
                summary = json.loads(zf.read("verification-summary.json"))
                self.assertEqual(set(summary["languages"].keys()), {"en", "de"})
            with tarfile.open(out_dir / f"{stem}-tools.tar.gz", "r:gz") as tf:
                self.assertEqual(set(tf.getnames()), names)

            # RELEASE_NOTES.md and VERIFICATION.txt list EN & DE ROM/patch hashes and literal audit results.
            notes = (out_dir / "RELEASE_NOTES.md").read_text(encoding="utf-8")
            verification = (out_dir / "VERIFICATION.txt").read_text(encoding="utf-8")
            # Outside Git and without --test-log, VERIFICATION.txt prints unavailable matching null summary fields.
            self.assertIsNone(summary["source_sha"])
            self.assertIsNone(summary["public_tests"])
            self.assertIn("Source SHA:   unavailable", verification)
            self.assertIn("Public tests: unavailable", verification)
            for doc in (notes, verification):
                for lang in ("en", "de"):
                    info = metadata["languages"][lang]
                    self.assertIn(info["rom_filename"], doc)
                    self.assertIn(info["rom_sha256"], doc)
                    self.assertIn(info["patch_filename"], doc)
                    self.assertIn(info["patch_sha256"], doc)
                self.assertRegex(doc, r"`?0`? matches >= 16 bytes")


if __name__ == "__main__":
    unittest.main()
