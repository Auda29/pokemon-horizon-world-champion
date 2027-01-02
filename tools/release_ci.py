#!/usr/bin/env python3
"""Verify release pins and package the public tools and official HZMP1 patch."""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import io
import json
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

if __package__:
    from . import gba_release, hzmp, multirom_patcher
else:
    import gba_release
    import hzmp
    import multirom_patcher

ROOT = gba_release.ROOT
# Update only when the hand-written release notes below have been reviewed.
RELEASE_NOTES_TAG = "beta-3.6.0"
PATCHER = "patcher/horizon-patcher.html"
HOSTED_PATCH = gba_release.HOSTED_PATCH
RELEASE_MANIFEST = gba_release.MANIFEST_PATH.relative_to(ROOT).as_posix()
INPUT_MANIFEST = multirom_patcher.MANIFEST_PATH.relative_to(ROOT).as_posix()
WEB_PATCHER_APP = "docs/patcher-app.js"
WEB_PATCHER_PAGES = ("docs/patcher.html", "docs/patcher-de.html")
CHECK_WORKFLOW = ".github/workflows/check.yml"
CI_REQUIREMENTS = "config/ci-requirements.txt"
EVIDENCE = f"docs/gba-{RELEASE_NOTES_TAG.replace('.', '-')}-release-evidence.md"
SUMMARY = "verification-summary.json"
# Keep the guides and their local link targets together without including an entire checkout.
ARCHIVE_FILES = (
    CHECK_WORKFLOW,
    CI_REQUIREMENTS,
    "CHANGELOG.md",
    "CREDITS.md",
    "LICENSE",
    "config/gba-engine.lock.json",
    INPUT_MANIFEST,
    "config/release-v1.0.0.json",
    "config/release-v1.1.0.json",
    "config/release-alpha-1.1.0.json",
    "config/release-alpha-1.2.0.json",
    "config/release-alpha-1.3.0.json",
    "config/release-alpha-1.4.0.json",
    "config/release-alpha-1.5.0.json",
    "config/release-alpha-2.0.0.json",
    "config/release-alpha-2.1.0.json",
    "config/release-alpha-2.2.0.json",
    "config/release-beta-3.0.0.json",
    "config/release-beta-3.1.0.json",
    "config/release-beta-3.1.1.json",
    "config/release-beta-3.2.0.json",
    "config/release-beta-3.3.0.json",
    "config/release-beta-3.4.0.json",
    "config/release-beta-3.4.1.json",
    "config/release-beta-3.4.2.json",
    "config/release-beta-3.5.0.json",
    RELEASE_MANIFEST,
    "content/rules/hoenn_trainers.json",
    "content/rules/trainers.json",
    "content/rules/world_championship.json",
    "docker/Dockerfile.release",
    "docs/build-and-release.md",
    "docs/decisions.md",
    "docs/game-design.md",
    "docs/gba-m0-evidence.md",
    "docs/gba-m1-evidence.md",
    "docs/gba-m2a-evidence.md",
    "docs/gba-m2b-evidence.md",
    "docs/gba-m3-evidence.md",
    "docs/gba-m3.md",
    "docs/gba-m4-hoenn-evidence.md",
    "docs/gba-m4-johto-evidence.md",
    "docs/gba-m4-johto-maps.md",
    "docs/gba-m4-kanto-evidence.md",
    "docs/gba-m4-kanto-maps.md",
    "docs/gba-m4-sinnoh-evidence.md",
    "docs/gba-m4-sinnoh-maps.md",
    "docs/gba-m5-5-johto-audit.md",
    "docs/gba-m5-5-sinnoh-kanto-audit.md",
    "docs/gba-m5-6-playtest-evidence.md",
    "docs/gba-m5-7-visual-cohesion-evidence.md",
    "docs/gba-m5-8-horizon-audit-evidence.md",
    "docs/gba-m5-9-gold-master-evidence.md",
    "docs/gba-m5-world-evidence.md",
    "docs/gba-m6-release-evidence.md",
    "docs/gba-m7-patcher-evidence.md",
    "docs/gba-m8-opening-evidence.md",
    "docs/gba-m8-3a-kanto-world-evidence.md",
    "docs/gba-m8-3b-kanto-story-evidence.md",
    "docs/gba-m8-4a-johto-world-evidence.md",
    "docs/gba-m8-4b-johto-story-evidence.md",
    "docs/gba-m8-5a-sinnoh-world-evidence.md",
    "docs/gba-m8-5b-sinnoh-story-evidence.md",
    "docs/gba-m8-6-cohesion-signoff-evidence.md",
    "docs/gba-m9-m11-world-expansion-plan.md",
    "docs/gba-m9-world-expansion-evidence.md",
    "docs/gba-m9-7-consistency-evidence.md",
    "docs/gba-alpha-1-2-0-release-evidence.md",
    "docs/gba-alpha-1-3-0-release-evidence.md",
    "docs/gba-alpha-1-4-0-release-evidence.md",
    "docs/gba-alpha-1-5-0-release-evidence.md",
    "docs/gba-alpha-2-0-0-release-evidence.md",
    "docs/gba-alpha-2-1-0-release-evidence.md",
    "docs/gba-alpha-2-2-0-release-evidence.md",
    "docs/gba-beta-3-0-0-release-evidence.md",
    "docs/gba-beta-3-1-0-release-evidence.md",
    "docs/gba-beta-3-1-1-release-evidence.md",
    "docs/gba-beta-3-2-0-release-evidence.md",
    "docs/gba-beta-3-3-0-release-evidence.md",
    "docs/gba-beta-3-4-0-release-evidence.md",
    "docs/gba-beta-3-4-1-release-evidence.md",
    "docs/gba-beta-3-4-2-release-evidence.md",
    "docs/gba-beta-3-5-0-release-evidence.md",
    EVIDENCE,
    "docs/gba-m10-playtest-evidence.md",
    "docs/gba-m11-release-evidence.md",
    "docs/gba-m12-playtest-polish-evidence.md",
    "docs/gba-m13-playtest-polish-evidence.md",
    "docs/gba-m14-donor-parity-evidence.md",
    "docs/gba-m15-donor-items-evidence.md",
    "docs/gba-m16-parity-evidence.md",
    "docs/gba-migration-plan.md",
    "docs/gba-v1-1-playability-plan.md",
    "docs/milestones.md",
    "docs/multirom-patcher.md",
    HOSTED_PATCH,
    "docs/player-guide.md",
    "docs/progression-rules.md",
    "docs/regional-entry-points.md",
    "docs/regional-systems.md",
    "docs/save-compatibility.md",
    "engine/gba/horizon_gba_field_actions.c",
    "engine/gba/horizon_gba_kanto_story.c",
    "engine/gba/horizon_gba_m2b.c",
    "engine/gba/horizon_gba_m3.c",
    "engine/gba/horizon_gba_m4.c",
    "engine/gba/horizon_gba_m5.c",
    "engine/gba/include/horizon_gba_field_actions.h",
    "engine/gba/include/horizon_gba_m5.h",
    "engine/horizon_entry.c",
    "engine/horizon_rules.c",
    "engine/horizon_save.c",
    "engine/horizon_world.c",
    PATCHER,
    "patches/gba/08_hoenn_m4_full.patch",
    "patches/gba/11_world_championship_m5.patch",
    "tests/gba_native/test_horizon_field_mapsec.c",
    "tests/gba_native/test_horizon_m2b.c",
    "tests/test_gba_m55g_johto_hns.py",
    "tests/test_gba_m56_playtest.py",
    "tests/test_gba_m57_visual_cohesion.py",
    "tests/test_gba_m58_horizon_polish.py",
    "tests/test_gba_m59_gold_master.py",
    "tests/test_gba_m5_world.py",
    "tests/test_gba_m7_multirom_patcher.py",
    "tools/bps.py",
    "tools/ds_to_gba/department_stores_m5.py",
    "tools/ds_to_gba/interiors_m166.py",
    "tools/ds_to_gba/frlg_adapter.py",
    "tools/ds_to_gba/frlg_runtime.py",
    "tools/ds_to_gba/johto_items_m5.py",
    "tools/ds_to_gba/johto_m15_items.json",
    "tools/ds_to_gba/kanto_geometry.py",
    "tools/ds_to_gba/kanto_items_m5.py",
    "tools/ds_to_gba/kanto_m15_items.json",
    "tools/ds_to_gba/kanto_m4_ledger.json",
    "tools/ds_to_gba/kanto_polish_m5.py",
    "tools/ds_to_gba/native_assembly.py",
    "tools/ds_to_gba/nitro_m189.py",
    "tools/ds_to_gba/paradise_m186.py",
    "tools/ds_to_gba/pilot.py",
    "tools/ds_to_gba/regional_bgm_m5.py",
    "tools/ds_to_gba/regional_music_m189.py",
    "tools/ds_to_gba/sinnoh_items_m5.py",
    "tools/ds_to_gba/sinnoh_m14_actors.json",
    "tools/ds_to_gba/sinnoh_m15_items.json",
    "tools/ds_to_gba/sinnoh_landmarks_m5.py",
    "tools/ds_to_gba/sinnoh_m4_ledger.json",
    "tools/ds_to_gba/sinnoh_morti_m5.py",
    "tools/ds_to_gba/sinnoh_runtime_maps.py",
    "tools/ds_to_gba/visual_cohesion_m5.py",
    "tools/ds_to_gba/world_championship_m5.inc",
    "tools/ds_to_gba/world_championship_m5.py",
    "tools/gba_build.py",
    "tools/gba_gen_m5.py",
    "tools/gba_m14_verify.py",
    "tools/gba_m15_verify.py",
    "tools/gba_m161_verify.py",
    "tools/gba_m162_verify.py",
    "tools/gba_m163_verify.py",
    "tools/gba_m164_verify.py",
    "tools/gba_m165_verify.py",
    "tools/gba_m166_verify.py",
    "tools/gba_m167_verify.py",
    "tools/gba_m97_verify.py",
    "tools/gba_m2b_verify.py",
    "tools/gba_m4_hoenn_verify.py",
    "tools/gba_m56_playtest.py",
    "tools/gba_m5_verify.py",
    "tools/gba_release.py",
    "tools/gba_save_restart_test.py",
    "tools/hzmp.py",
    "tools/multirom_patcher.py",
)
PUBLIC_SUFFIXES = {".c", ".h", ".html", ".inc", ".json", ".md", ".patch", ".py", ".release", ".yml"}
FORBIDDEN_SUFFIXES = {".gba", ".elf", ".nds", ".bps", ".hzmp", ".sav", ".srm", ".xdelta"}
REPOSITORY = "https://github.com/Auda29/pokemon-horizon-world-champion"
OFFLINE_PATCHER_URL = f"{REPOSITORY}/releases/download/{RELEASE_NOTES_TAG}/{Path(PATCHER).name}"
WEB_PATCHER_URL = "https://auda29.github.io/pokemon-horizon-world-champion/patcher.html"


def _parse_js_object(raw: str) -> dict:
    return json.loads(re.sub(r",(\s*[}\]])", r"\1", raw))


def _offline_patcher_url(tag: str) -> str:
    return f"{REPOSITORY}/releases/download/{tag}/{Path(PATCHER).name}"


def verify_web_patcher(inputs: dict, release: dict) -> dict:
    app = (ROOT / WEB_PATCHER_APP).read_text(encoding="utf-8")
    pins = re.search(r"^export const PINS = (\{.*?^\});$", app, re.MULTILINE | re.DOTALL)
    filename = re.search(r'^export const OUTPUT_FILENAME = ("[^"]+");$', app, re.MULTILINE)
    hosted = re.search(r"^export const HOSTED_HZMP_PATCH = (\{.*?^\});$", app, re.MULTILINE | re.DOTALL)
    hosted_map_match = re.search(r"^export const HOSTED_HZMP_PATCHES = (\{.*?^\});$", app, re.MULTILINE | re.DOTALL)
    en_spec = gba_release.language_spec(release, "en")
    gba_release.require(pins is not None and json.loads(pins[1]) == inputs,
                        f"{WEB_PATCHER_APP} input and target pins differ from the multi-ROM manifest")
    gba_release.require(filename is not None and json.loads(filename[1]) == en_spec["rom_filename"],
                        f"{WEB_PATCHER_APP} output filename differs from the release manifest")

    if "languages" in release:
        gba_release.require(hosted_map_match is not None,
                            f"{WEB_PATCHER_APP} is missing HOSTED_HZMP_PATCHES for multi-language release")
        hosted_patches = _parse_js_object(hosted_map_match[1])
        expected_langs = release["languages"]
        gba_release.require(isinstance(hosted_patches, dict) and set(hosted_patches.keys()) == set(expected_langs.keys()),
                            f"{WEB_PATCHER_APP} HOSTED_HZMP_PATCHES languages differ from the release manifest")
        for lang, spec in expected_langs.items():
            entry = hosted_patches[lang]
            patch_rel = f"docs/patches/{spec['multirom_patch']['filename']}"
            gba_release.require(
                isinstance(entry, dict)
                and entry.get("lang") == lang
                and entry.get("label_en") == spec["label_en"]
                and entry.get("label_de") == spec["label_de"]
                and entry.get("rom_filename") == spec["rom_filename"]
                and entry.get("target_rom_sha256") == spec["target_rom"]["sha256"]
                and entry.get("target_rom_size_bytes") == spec["target_rom"]["size_bytes"]
                and entry.get("url") == "./" + Path(patch_rel).relative_to("docs").as_posix()
                and entry.get("filename") == spec["multirom_patch"]["filename"]
                and entry.get("size_bytes") == spec["multirom_patch"]["size_bytes"]
                and entry.get("sha256") == spec["multirom_patch"]["sha256"],
                f"{WEB_PATCHER_APP} HOSTED_HZMP_PATCHES[{lang!r}] differs from release manifest",
            )
            patch_path = ROOT / patch_rel
            gba_release.require(patch_path.is_file() and patch_path.resolve() == patch_path,
                                f"Missing or unsafe hosted Multi-ROM patch: {patch_path}")
            patch_data = patch_path.read_bytes()
            verify_hosted_patch(patch_data, entry["size_bytes"], entry["sha256"], patch_rel)
            bundle = hzmp.read_hzmp_manifest(patch_data)
            gba_release.require(not bundle["custom_inputs"],
                                "Hosted Multi-ROM patch must use official retail inputs")
            multirom_patcher.verify_bundle_slots(bundle, inputs["sources"], release, lang=lang)
        hosted_spec = hosted_patches["en"]
        if hosted is not None:
            legacy_spec = _parse_js_object(hosted[1])
            gba_release.require(
                {k: legacy_spec[k] for k in ("url", "filename", "size_bytes", "sha256")}
                == {k: hosted_spec[k] for k in ("url", "filename", "size_bytes", "sha256")},
                f"{WEB_PATCHER_APP} HOSTED_HZMP_PATCH must mirror HOSTED_HZMP_PATCHES.en",
            )
    else:
        gba_release.require(hosted is not None, f"{WEB_PATCHER_APP} is missing HOSTED_HZMP_PATCH")
        hosted_spec = _parse_js_object(hosted[1])
        patch_path = ROOT / HOSTED_PATCH
        gba_release.require(hosted_spec["url"] == "./" + Path(HOSTED_PATCH).relative_to("docs").as_posix()
                            and hosted_spec["filename"] == patch_path.name,
                            f"{WEB_PATCHER_APP} must load {HOSTED_PATCH}")
        gba_release.require(patch_path.is_file() and patch_path.resolve() == patch_path,
                            f"Missing or unsafe hosted Multi-ROM patch: {patch_path}")
        patch_data = patch_path.read_bytes()
        verify_hosted_patch(patch_data, hosted_spec["size_bytes"], hosted_spec["sha256"])
        gba_release.require(release["patch"] == {key: hosted_spec[key] for key in ("filename", "size_bytes", "sha256")},
                            "Hosted patch differs from release manifest")
        bundle = hzmp.read_hzmp_manifest(patch_data)
        gba_release.require(not bundle["custom_inputs"], "Hosted Multi-ROM patch must use official retail inputs")
        multirom_patcher.verify_bundle_slots(bundle, inputs["sources"], release)
        if hosted_map_match is not None:
            hosted_patches = _parse_js_object(hosted_map_match[1])
            gba_release.require(
                isinstance(hosted_patches, dict) and list(hosted_patches.keys()) == ["en"]
                and hosted_patches["en"].get("lang") == "en"
                and hosted_patches["en"].get("rom_filename") == en_spec["rom_filename"]
                and hosted_patches["en"].get("target_rom_sha256") == en_spec["target_rom"]["sha256"]
                and hosted_patches["en"].get("target_rom_size_bytes") == en_spec["target_rom"]["size_bytes"]
                and {k: hosted_patches["en"][k] for k in ("url", "filename", "size_bytes", "sha256")} == hosted_spec,
                f"{WEB_PATCHER_APP} HOSTED_HZMP_PATCHES.en differs from HOSTED_HZMP_PATCH or release manifest",
            )

    offline_url = _offline_patcher_url(release["version"])
    for path in WEB_PATCHER_PAGES:
        page = (ROOT / path).read_text(encoding="utf-8")
        gba_release.require(f'<script type="module" src="{Path(WEB_PATCHER_APP).name}"></script>' in page,
                            f"{path} does not load the pinned patcher module")
        gba_release.require(f'href="{offline_url}"' in page,
                            f"{path} does not link to the matching standalone patcher")
    gba_release.require((ROOT / PATCHER).is_file(), f"Missing standalone patcher: {PATCHER}")
    offline = (ROOT / PATCHER).read_text(encoding="utf-8")
    embedded = re.search(r'<script id="horizon-pins" type="application/json">(.*?)</script>', offline, re.S)
    offline_ok = (embedded is not None and json.loads(embedded[1]) == inputs
                  and filename[0].removeprefix("export ") in offline)
    if hosted is not None:
        offline_ok = offline_ok and hosted[0].removeprefix("export ") in offline
    if hosted_map_match is not None:
        offline_ok = offline_ok and hosted_map_match[0].removeprefix("export ") in offline
    gba_release.require(offline_ok, f"{PATCHER} release pins differ from the hosted patcher")
    return hosted_spec


def verify_hosted_patch(data: bytes, size: int, sha256: str, label: str | None = None) -> None:
    target_label = label or HOSTED_PATCH
    gba_release.require(len(data) == size and hashlib.sha256(data).hexdigest() == sha256,
                        f"Hosted Multi-ROM patch {target_label} does not match HOSTED_HZMP_PATCH pins")


def prepare(tag: str) -> dict:
    gba_release.require(re.fullmatch(r"(?:v|alpha-|beta-)(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", tag) is not None,
                        "Expected a release tag in vX.Y.Z format or a prerelease in alpha-X.Y.Z or beta-X.Y.Z format")
    manifest = gba_release.read_json(gba_release.MANIFEST_PATH)
    lock = gba_release.read_json(gba_release.LOCK_PATH)
    inputs = gba_release.read_json(multirom_patcher.MANIFEST_PATH)
    gba_release.require(tag == manifest["version"],
                        f"Tag {tag} does not match release manifest {manifest['version']}")
    gba_release.require(tag == RELEASE_NOTES_TAG, f"Release notes target {RELEASE_NOTES_TAG}, requested {tag}")
    stem = f"pokemon-horizon-world-champion-{tag}"
    gba_release.require(RELEASE_MANIFEST == f"config/release-{tag}.json",
                        f"Release filenames do not match tag {tag}")
    if "languages" in manifest:
        for lang, spec in manifest["languages"].items():
            gba_release.require(
                spec["rom_filename"] == f"{stem}-{lang}.gba"
                and spec["multirom_patch"]["filename"] == f"{stem}-{lang}.hzmp",
                f"Release filenames for {lang!r} do not match tag {tag}",
            )
    else:
        gba_release.require(HOSTED_PATCH == f"docs/patches/{stem}.hzmp"
                            and manifest["patch"]["filename"] == f"{stem}.hzmp"
                            and manifest["rom"]["filename"] == f"{stem}.gba",
                            f"Release filenames do not match tag {tag}")
    # verify_pins and verify_bundle_slots compare both internal versions
    # (without the stable 'v' prefix) and the target pins against this manifest.
    gba_release.verify_manifest(manifest, lock, expected_version=tag)
    multirom_patcher.verify_pins(inputs, lock, manifest)
    gba_release.require(manifest.get("retail_inputs") == inputs["sources"], "Release cartridge pins differ")
    hosted = verify_web_patcher(inputs, manifest)
    en_spec = gba_release.language_spec(manifest, "en")
    result = {
        "release_tag": tag,
        "rom_version": manifest["version"].removeprefix("v"),
        "rom_release_date": manifest["release_date"],
        "rom_filename": en_spec["rom_filename"],
        "rom_sha256": en_spec["target_rom"]["sha256"],
        "elf_sha256": en_spec["elf_sha256"],
        "patch_filename": hosted["filename"],
        "patch_size_bytes": hosted["size_bytes"],
        "patch_sha256": hosted["sha256"],
    }
    if "languages" in manifest:
        result["languages"] = {
            lang: {
                "lang": lang,
                "label_en": spec["label_en"],
                "label_de": spec["label_de"],
                "rom_filename": spec["rom_filename"],
                "rom_size_bytes": spec["target_rom"]["size_bytes"],
                "rom_sha256": spec["target_rom"]["sha256"],
                "elf_sha256": spec["elf_sha256"],
                "patch_filename": spec["multirom_patch"]["filename"],
                "patch_size_bytes": spec["multirom_patch"]["size_bytes"],
                "patch_sha256": spec["multirom_patch"]["sha256"],
                "literal_audit_min_bytes": spec["multirom_patch"]["literal_audit_min_bytes"],
                "literal_audit_matches": spec["multirom_patch"]["literal_audit_matches"],
            }
            for lang, spec in manifest["languages"].items()
        }
    return result


def verification_text(metadata: dict, summary: dict | None = None) -> str:
    tag = metadata["release_tag"]
    source_sha = summary.get("source_sha") if isinstance(summary, dict) else None
    public_tests = summary.get("public_tests") if isinstance(summary, dict) else None
    if isinstance(public_tests, dict):
        tests_line = (
            f"{public_tests['total']} total, {public_tests['passed']} passed, {public_tests['skipped']} skipped"
        )
    else:
        tests_line = "unavailable"
    lines = [
        f"Pokemon Horizon: World Champion — {tag} Verification Summary",
        f"Release date: {metadata['rom_release_date']}",
        f"Source SHA:   {source_sha or 'unavailable'}",
        f"Public tests: {tests_line}",
        "",
    ]
    languages = metadata.get("languages")
    if languages:
        for lang, info in languages.items():
            lines.extend([
                f"[{lang}] {info['label_en']} / {info['label_de']}",
                f"  ROM filename:   {info['rom_filename']} ({info['rom_size_bytes']:,} bytes)",
                f"  ROM SHA-256:    {info['rom_sha256']}",
                f"  ELF SHA-256:    {info['elf_sha256']}",
                f"  Patch filename: {info['patch_filename']} ({info['patch_size_bytes']:,} bytes)",
                f"  Patch SHA-256:  {info['patch_sha256']}",
                f"  Literal audit:  {info['literal_audit_matches']} matches >= {info['literal_audit_min_bytes']} bytes",
                "",
            ])
    else:
        lines.extend([
            f"ROM filename:   {metadata['rom_filename']}",
            f"ROM SHA-256:    {metadata['rom_sha256']}",
            f"ELF SHA-256:    {metadata['elf_sha256']}",
            f"Patch filename: {metadata['patch_filename']} ({metadata['patch_size_bytes']:,} bytes)",
            f"Patch SHA-256:  {metadata['patch_sha256']}",
            "Literal audit:  0 matches >= 16 bytes",
            "",
        ])
    return "\n".join(lines)


def release_notes(metadata: dict) -> str:
    tag = metadata["release_tag"]
    site = WEB_PATCHER_URL.rsplit("/", 1)[0]
    source = f"{REPOSITORY}/blob/{tag}"
    archive = f"pokemon-horizon-world-champion-{tag}-tools"
    offline_url = _offline_patcher_url(tag)
    languages = metadata.get("languages")
    if languages:
        hash_rows = []
        patch_asset_rows = []
        audit_notes = []
        for lang, info in languages.items():
            hash_rows.append(f"| `{info['rom_filename']}` ({info['label_en']}) | `{info['rom_sha256']}` |")
            hash_rows.append(f"| Build ELF ({lang.upper()}) | `{info['elf_sha256']}` |")
            hash_rows.append(
                f"| `{info['patch_filename']}` ({info['patch_size_bytes']:,} bytes) | `{info['patch_sha256']}` |"
            )
            patch_asset_rows.append(
                f"| `{info['patch_filename']}` | Standalone {info['label_en']} patch for the offline patcher or CLI. |"
            )
            audit_notes.append(
                f"`{lang}`: `{info['literal_audit_matches']}` matches >= {info['literal_audit_min_bytes']} bytes"
            )
        hash_table = "\n".join(hash_rows)
        patch_assets = "\n".join(patch_asset_rows)
        audit_summary = "; ".join(audit_notes)
        return f"""**Four regions. One team. 32 badges.**<br>
Start in Kanto or Johto, take your first partner across Hoenn and Sinnoh and compete for the world title in this English and German Public Beta.

## How to play

1. **Prepare four US Rev 0 ROMs.** Unzip your own Emerald and FireRed (`.gba`) dumps plus full, untrimmed HeartGold and Platinum (`.nds`) dumps. All four stay on your device. The same 4 US Rev 0 cartridges build both English and German ROMs, and `.sav` files are 100% shared between languages.
2. **Build in your browser.** Select all four files in a desktop browser and download the verified 32 MiB `.gba`.
   - In the [Web Patcher]({WEB_PATCHER_URL}) ([Deutsch]({site}/patcher-de.html)), choose your ROM language (**English ROM** or **German ROM**), then select **Build my GBA game** and **Download verified .gba**.
   - In the [{tag} offline download]({offline_url}), the English ROM patch is embedded; choose **Build my GBA game**, then **Download verified .gba**. For the German ROM offline, also download [`pokemon-horizon-world-champion-{tag}-de.hzmp`]({REPOSITORY}/releases/download/{tag}/pokemon-horizon-world-champion-{tag}-de.hzmp), open **Use a separate patch** → **Choose patch** to select the DE file (leave **Custom HZMP** unchecked), then choose **Build my GBA game**.
3. **Play in your emulator.** Open `{metadata['rom_filename']}` (or `pokemon-horizon-world-champion-{tag}-de.gba`) in **mGBA** (tested), Delta on iOS or RetroArch with the mGBA core. Choose **New Game / NEUES SPIEL** and save in-game (**SAVE / SICHERN**).

**Already playing Horizon?** Save in-game (**START → SAVE / SICHERN**), close the emulator and back up your `.sav` or `.srm`. Use the [Web Patcher’s save inspector]({WEB_PATCHER_URL}#saves) or the offline inspector. If a warning names an older save, compare its progress with your backup. Import the unchanged copy matching your ROM basename (`-en.sav` or `-de.sav`), choose **Continue / WEITER** and check your party and badges before saving again. You can swap the same `.sav` freely between English and German ROMs.

[Report a bug]({REPOSITORY}/issues/new?template=bug_report.yml) · [Player guide]({site}/guide.html)

## What’s new in {tag}

- **Four Platinum stories in Sinnoh** · After the League, take the ferry from Snowpoint City. Pick three Pokémon to team up with a familiar rival in a 2v2 battle.
- **A mountain mystery** · Join an old friend to stop a final scheme deep inside the volcano. If you already finished the earlier quest, you can still play the new ending.
- **Six repeatable battles** · Face your rival and five former partners as often as you like. Bring your full team.
- **Keep your team** · English and German battery saves remain 100% compatible. Back up your in-game save from any release from v1.0.0 through beta-3.5.0 before opening it in {tag}.
- **German edition** · The German edition now has 33,906 translated strings. Both versions add 0 B of static RAM.

## Returning features

- **Flight over four regions** · Fly across the mountains at sunset and watch the World Stadium light up on the coast. Press **A**, **B**, **START** or **SELECT** to skip straight to the title screen. Leave the title screen idle to replay the intro.
- **World Stadium Plaza** · Walk under either side of the arch when you arrive by ship. Stand in front of the central plaque and press **A** to read it.
- **Adventure Journal** · Press **START** on the World Map to see where you left off and what to do next in each region. Press **START** again to return.
- **Trainer Card** · Flip the card with **A** and press **SELECT** for **Seals & Guide**. The guide shows the redesigned Red Seal, Emerald Seal and Platinum Seal alongside their qualification goals.
- **Title-Screen Career Options** · Open **OPTION** and press **SELECT** before New Game or Continue to set your difficulty and follower. Save in-game to keep your choices.
- **Horizon Sunset** · A sunset over the water frames the main menu. Look for scenery on six routes.
- **Optional Short Intro** · Hold **R** when Oak introduces Pikachu. At your home lab you can also choose the short introduction before picking a partner.
- **Save recovery** · Continue and both save inspectors check the player name and gender in each slot. If the newest slot fails, they can recover an older valid save. Check the selected progress against your backup before saving again.

Both versions use the same four US Rev 0 cartridges. The German translation covers 33,906 strings and 85 graphics. Save files work in either language.

## Public Beta features

- **Regional music** · Hear 168 authentic tracks across all 636 maps in Johto and Sinnoh. Johto has 63 tracks and Sinnoh has 105.
- **The final stretch** · First-clear Gym levels rise more gradually at 20–24 badges. Wild Mythicals and the three Johto Beasts scale with base progress on every difficulty.
- **Complete the Pokédex solo** · All 493/493 Gen I–IV species and 211/211 Hoenn entries are available on one save across 1,360 maps, including all nine Mythicals. Track hints in the [quest tracker]({site}/guide.html#mythicals).
- **Career Options** · Press SELECT in **START → OPTION / OPTIONEN** to choose Story, Normal, **Hard / SCHWER** or **Expert / EXPERTE**, toggle Exp. Share All and show or hide your follower.
- **Shopping and storage** · There are 36 adjusted prices (45 audited total). The PC checks 27 families before release, and Aerodactyl is a family of one.
- **First steps & save recovery** · Preview starters on the lab table, pick up Running Shoes from Mom in Pallet Town or the Guide Gent in Cherrygrove City, and inspect saves locally without uploading them.

## Verification and audit

ROM version `{tag}`. [Pinned release manifest]({source}/{RELEASE_MANIFEST}) · [Technical verification (late-game spoilers)]({source}/{EVIDENCE})

Every HZMP1 patch uses `SourceCopy` references to your cartridges. Literal audit results: {audit_summary}. Both tools archives include `verification-summary.json` with source revisions, cartridge and output hashes, memory limits and test counts.

| File | SHA-256 |
| --- | --- |
{hash_table}

## Which files do I need?

| File | Who needs it |
| --- | --- |
| [`horizon-patcher.html`]({offline_url}) | Offline players. Bilingual patcher with embedded English patch and auto-detection for all language patches. |
{patch_assets}
| `{archive}.zip` | CLI users who prefer ZIP. Includes tools, guides and language patches. |
| `{archive}.tar.gz` | Same kit for tar users. Pick one archive. |
| `{Path(INPUT_MANIFEST).name}` | Developers checking the four cartridge inputs. |
| `{Path(RELEASE_MANIFEST).name}` | Anyone checking the outputs against the release pins. |
| `VERIFICATION.txt` | Plain-text source revision, public test counts, ROM, ELF, patch SHA-256 and literal-audit summary for every language. |
| `RELEASE_NOTES.md` | Readers who want the packaged notes offline. |
| `SHA256SUMS.txt` | Run `sha256sum -c SHA256SUMS.txt` alongside the other release files to verify them. |

## Links

[Player guide at release]({source}/docs/player-guide.md) · [Emulator setup]({site}/guide.html#emulator) · [Save compatibility]({source}/docs/save-compatibility.md) · [CLI]({source}/docs/multirom-patcher.md) · [Source builds]({source}/docs/build-and-release.md) · [Credits]({source}/CREDITS.md) · [License]({source}/LICENSE)

This is an unofficial, non-commercial fan project. Keep ROMs, extracted game assets, local BPS patches and personal saves private.
"""
    return f"""**Four regions. One team. 32 badges.**<br>
Start in Kanto or Johto, take your first partner across Hoenn and Sinnoh and compete for the world title in this English-language Public Beta.

## How to play

1. **Prepare four US Rev 0 ROMs.** Unzip your own Emerald and FireRed (`.gba`) dumps plus full, untrimmed HeartGold and Platinum (`.nds`) dumps. All four stay on your device.
2. **Build in your browser.** Select all four files in a desktop browser and download the verified 32 MiB `.gba`.
   - In the [Web Patcher]({WEB_PATCHER_URL}) ([Deutsch]({site}/patcher-de.html)), choose **Build my GBA game**, then **Download verified .gba**.
   - In the [{tag} offline download]({OFFLINE_PATCHER_URL}), choose **Build my GBA game**, then **Download verified .gba**. The patch is included.
3. **Play in your emulator.** Open `{metadata['rom_filename']}` in **mGBA** (tested), Delta on iOS or RetroArch with the mGBA core. Choose **New Game** and save in-game.

**Already playing Horizon?** Save in-game, close the emulator and back up your `.sav` or `.srm`. Use the [Web Patcher’s save inspector]({WEB_PATCHER_URL}#saves) or the offline inspector. If a warning names an older save, compare its progress with your backup. Import the unchanged copy, choose **Continue** and check your party and badges before saving again.

[Report a bug]({REPOSITORY}/issues/new?template=bug_report.yml) · [Player guide]({site}/guide.html)

## What’s new in {tag}

- **First steps** · Inspect the Poké Balls on the lab table to preview each partner before choosing. Get Running Shoes from Mom in Pallet Town or the Guide Gent in Cherrygrove City. Hold B while moving to run.
- **Supplies and gifts** · Oak’s aide offers five Poké Balls. Return to the lab if your Bag was full. Look for a PC transfer message when you receive a Pokémon with a full team.
- **New partners** · Your first partner starts at Lv. 5. Starters you meet in other regions can join at up to Lv. 30, depending on your badges and seals. Changing difficulty leaves their levels alone.
- **League battles** · Expect more varied moves and held items. Two returning opponents change tactics when you defend your title.
- **On screen** · Oak’s greeting clears the region menu. The World Map, Trainer Card and battle prompts are easier to read. Look for new scenery in Sinnoh and at the Stadium.
- **Sound** · Busy arrangements give melody, bass and rhythm priority across six sample channels.
- **Save recovery** · Both inspectors tell you when they had to fall back to an older save. Compare the counters and check your backup before playing on.

## Public Beta features

- **Regional music** · Hear 168 authentic tracks across all 636 maps in Johto and Sinnoh. Johto has 63 tracks and Sinnoh has 105. Listen for the Sinnoh Gym Leader theme and Platinum’s daytime music in Sandgem and Pastoria. Occupied towns change music as the story progresses.
- **The final stretch** · First-clear Gym levels rise more gradually at 20–24 badges. The island sailor previews the exact encounter level. Wild Mythicals and the three Johto Beasts scale with base progress on every difficulty.
- **Continue** · The game and both save inspectors check the map and layout together, your position, four warp destinations and party size. An invalid music override reverts to the map theme in memory.
- **Bilingual offline patcher** · Switch between English and German for controls, diagnostics and the save inspector. Both patchers read cartridge files one at a time.
- **Complete the Pokédex solo** · All 493/493 Gen I–IV species and 211/211 Hoenn entries are available on one save across 1,360 maps. Find all nine Mythicals at your own pace. The [quest tracker]({site}/guide.html#mythicals) lets you check off each species and reveal just its hint.
- **Career Options** · Press SELECT in START → OPTION to choose Story, Normal, Hard or Expert, toggle Exp. Share All after obtaining it and show or hide your follower. Saves through alpha-2.2.0 start on Normal with the follower on. Saves from beta-3.0.0 and beta-3.1.0 retain your choices.
- **Shopping and storage** · There are 36 adjusted prices (45 audited total). The nine Incenses still cost ₽9,600 each. The PC checks 27 families before release. Aerodactyl is a family of one, so you can release your only one after reviving it.
- **Championship** · A full Bag no longer holds up your victory.
- **Patch and save checks** · Both patchers verify the official bundle and the output ROM by default. The offline patcher marks custom patches that skip the bundle check. Inspect your battery save without uploading it or selecting a ROM.

## Verification and audit

ROM version `{tag}`. [Pinned release manifest]({source}/{RELEASE_MANIFEST}) · [Technical verification (late-game spoilers)]({source}/{EVIDENCE})

The HZMP1 patch uses `SourceCopy` references to your cartridges. The audit found
zero matches of 16 bytes or longer inside individual `TargetInsert` literals
across the four verified dumps. Shorter matches and adapted assets remain
possible. The music tests did not assess the mix by ear. A full human playthrough across all four regions is still pending.

| File | SHA-256 |
| --- | --- |
| `{metadata['rom_filename']}` | `{metadata['rom_sha256']}` |
| Build ELF | `{metadata['elf_sha256']}` |
| `{metadata['patch_filename']}` ({metadata['patch_size_bytes']:,} bytes) | `{metadata['patch_sha256']}` |

## Which files do I need?

The Web Patcher fetches the patch for you. For offline use, download just the first file.
Both tools archives include `verification-summary.json` with the source revision, cartridge and output hashes, memory limits and test counts.

| File | Who needs it |
| --- | --- |
| [`horizon-patcher.html`]({OFFLINE_PATCHER_URL}) | Offline players. The bilingual download includes the patch. |
| `{archive}.zip` | CLI users who prefer ZIP. Includes the tools, guides and separate patch. |
| `{archive}.tar.gz` | Same kit for tar users. Pick one archive. |
| `{metadata['patch_filename']}` | Users of the checkout patcher or CLI who need just the patch. |
| `{Path(INPUT_MANIFEST).name}` | Developers checking the four cartridge inputs. |
| `{Path(RELEASE_MANIFEST).name}` | Anyone checking the output against the release pins. |
| `SHA256SUMS.txt` | Run `sha256sum -c SHA256SUMS.txt` alongside the other seven files to verify them. |
| `RELEASE_NOTES.md` | Readers who want the packaged notes offline. |

## Links

[Player guide at release]({source}/docs/player-guide.md) · [Emulator setup]({site}/guide.html#emulator) · [Save compatibility]({source}/docs/save-compatibility.md) · [CLI]({source}/docs/multirom-patcher.md) · [Source builds]({source}/docs/build-and-release.md) · [Credits]({source}/CREDITS.md) · [License]({source}/LICENSE)

This is an unofficial, non-commercial fan project. Keep ROMs, extracted game assets, local BPS patches and personal saves private.
"""


def archive_members(manifest: dict | None = None) -> dict[str, bytes]:
    hosted_paths = (
        set(gba_release.hosted_patches_for_manifest(manifest).values())
        if manifest is not None
        else {HOSTED_PATCH}
    )
    file_set = set(ARCHIVE_FILES)
    if manifest is not None and "languages" in manifest:
        file_set.discard(HOSTED_PATCH)
        file_set.update(hosted_paths)
        file_set.add(RELEASE_MANIFEST)
        file_set.add(EVIDENCE)
    members = {}
    for name in sorted(file_set):
        relative = Path(name)
        path = ROOT / relative
        is_hosted_patch = name in hosted_paths
        gba_release.require(not relative.is_absolute() and ".." not in relative.parts
                            and path.resolve() == path and path.is_file()
                            and (is_hosted_patch or name in {"LICENSE", CI_REQUIREMENTS} or (
                                relative.suffix.lower() in PUBLIC_SUFFIXES
                                and not (set(Path(name.lower()).suffixes) & FORBIDDEN_SUFFIXES)))
                            and (name == CHECK_WORKFLOW or not any(part.startswith(".") for part in relative.parts)),
                            f"Unsafe or missing release input: {name}")
        content = path.read_bytes()
        if not is_hosted_patch:
            content.decode("utf-8")
            gba_release.require(b"\0" not in content, f"Binary data in release input: {name}")
        members[name] = content
    return members


def public_test_counts(log: Path) -> dict[str, int]:
    # Only read counts from a successful unittest footer. Runner paths, test names,
    # diagnostics and timings must never become part of a public archive.
    result = re.search(r"^Ran ([1-9][0-9]*) tests? in [0-9]+(?:\.[0-9]+)?s\s+"
                       r"OK(?: \(skipped=([0-9]+)\))?\s*\Z", log.read_text(encoding="utf-8"), re.MULTILINE)
    gba_release.require(result is not None, "Expected a successful unittest summary")
    total, skipped = int(result[1]), int(result[2] or 0)
    gba_release.require(skipped < total, "Expected at least one passing public test")
    return {"total": total, "passed": total - skipped, "skipped": skipped}


def verification_summary(members: dict[str, bytes], test_log: Path | None) -> bytes:
    """Bind the reviewed native measurements to the artifacts being packaged."""
    manifest = json.loads(members[RELEASE_MANIFEST])
    sources = multirom_patcher.read_pins(json.loads(members[INPUT_MANIFEST]))
    en_spec = gba_release.language_spec(manifest, "en")
    en_patch_rel = f"docs/patches/{en_spec['multirom_patch']['filename']}"
    bundle = hzmp.read_hzmp_manifest(members[en_patch_rel])
    blocks = re.findall(r"^## Recorded native checks\n\n```json\n(.*?)\n```$",
                        members[EVIDENCE].decode("utf-8"), re.MULTILINE | re.DOTALL)
    gba_release.require(len(blocks) == 1, "Expected one recorded native verification summary")
    native = json.loads(blocks[0])
    outputs = {
        "rom_sha256": en_spec["target_rom"]["sha256"],
        "elf_sha256": en_spec["elf_sha256"],
        "patch_sha256": en_spec["multirom_patch"]["sha256"],
    }
    gba_release.require(all(native[key] == value for key, value in outputs.items()),
                        "Native verification does not match release outputs")
    counts = ("native_arm_tests", "reconstructions", "tamper_rejections", "cold_continues",
              "advanced_continues", "advanced_fallback", "save_inspections",
              "ferry_departures", "post_recovery_departures",
              "sinjoh_continues", "sinjoh_inspections", "m23_checks_en", "m23_checks_de",
              "m24_checks_en", "m24_checks_de", "m24_same_language_continues", "m24_swaps",
              "m24_followers", "m24_inspections",
              "stack_probes", "stack_top_offset_bytes", "maximum_stack_depth_bytes",
              "stack_guard_bytes", "minimum_stack_margin_bytes",
              "battery_images", "map_layout_probes", "saved_music_ids", "music_tracks",
              "resolved_sample_peak", "music_loops", "literal_minimum_bytes")
    gba_release.require(all(type(native[key]) is int and native[key] > 0 for key in counts)
                        and type(native["literal_matches"]) is int and native["literal_matches"] == 0
                        and native["native_arm_tests"] >= 252 and native["stack_probes"] >= 23
                        and native["reconstructions"] >= 8 and native["tamper_rejections"] >= 32
                        and native["cold_continues"] >= 5 and native["music_tracks"] == 168
                        and native["advanced_fallback"] <= native["advanced_continues"]
                        and native["ferry_departures"] == 4 * native["advanced_continues"]
                        and native["post_recovery_departures"] == 4 * native["advanced_fallback"]
                        and native["sinjoh_continues"] == 4
                        and native["sinjoh_inspections"] == 2 * native["sinjoh_continues"]
                        and native["m23_checks_en"] == native["m23_checks_de"] == 17
                        and native["m24_checks_en"] == native["m24_checks_de"] == 24
                        and native["m24_same_language_continues"] == native["m24_swaps"] == 10
                        and native["m24_followers"] == native["m24_inspections"] == 20
                        and native["resolved_sample_peak"] <= 6 and native["music_loops"] >= 2
                        and native["minimum_stack_margin_bytes"] >= native["stack_guard_bytes"] >= 1024
                        and native["stack_top_offset_bytes"] == gba_release.SP_INITIAL
                        and manifest["measured"]["iwram_used_bytes"] + native["maximum_stack_depth_bytes"]
                        + native["minimum_stack_margin_bytes"] <= native["stack_top_offset_bytes"]
                        and native["literal_minimum_bytes"] == 16
                        and native["three_way_build_match"] is True
                        and type(native["iwram_static_limit"]) is int
                        and native["iwram_static_limit"] == gba_release.IWRAM_STATIC_CEILING
                        and gba_release.valid_hex(native["game_source_sha"], 40)
                        and native["game_source_sha"] == manifest.get("source_commit")
                        and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", native["libmgba_version"]),
                        "Invalid native verification measurements")
    if "languages" in manifest:
        native_langs = native.get("languages")
        gba_release.require(
            isinstance(native_langs, dict) and set(native_langs.keys()) == set(manifest["languages"].keys()),
            "Native verification languages do not match release manifest",
        )
        for lang, spec in manifest["languages"].items():
            entry = native_langs[lang]
            gba_release.require(isinstance(entry, dict), f"Invalid native verification entry for {lang!r}")
            expected_lang = {
                "rom_sha256": spec["target_rom"]["sha256"],
                "elf_sha256": spec["elf_sha256"],
                "patch_sha256": spec["multirom_patch"]["sha256"],
            }
            gba_release.require(
                all(entry.get(key) == value for key, value in expected_lang.items()),
                f"Native verification for {lang!r} does not match release outputs",
            )
            iwram_used = entry.get("iwram_used_bytes")
            gba_release.require(
                type(iwram_used) is int and 0 < iwram_used <= gba_release.IWRAM_STATIC_CEILING
                and iwram_used + native["maximum_stack_depth_bytes"]
                + native["minimum_stack_margin_bytes"] <= native["stack_top_offset_bytes"],
                f"Invalid native IWRAM measurement for {lang!r}",
            )
            if "measured" in spec and "iwram_used_bytes" in spec["measured"]:
                gba_release.require(
                    iwram_used == spec["measured"]["iwram_used_bytes"],
                    f"Native IWRAM for {lang!r} does not match release manifest",
                )
    revision = gba_release.git(ROOT, "rev-parse", "HEAD") if (ROOT / ".git").exists() else None
    gba_release.require(revision is None or gba_release.valid_hex(revision, 40), "Invalid package revision")
    gba_release.require(re.fullmatch(r"arm-none-eabi-gcc [A-Za-z0-9 .:()+-]+", manifest["compiler"]),
                        "Unexpected toolchain version")
    # Use an allowlist even for reviewed data, never copy a receipt or a log.
    summary = {
        "schema_version": 1,
        "release_tag": manifest["version"],
        "source_sha": revision,
        "compiler": manifest["compiler"],
        "docker_image_id": manifest["docker_image"]["id"],
        "engine_commit": manifest["upstream_commit"],
        "donor_commits": manifest["donor_commits"],
        "cartridge_sha1": {entry["id"]: [entry["sha1"], *entry.get("alt_sha1s", [])] for entry in sources},
        "normalized_cartridge_sha256": {entry["id"]: entry["sha256"] for entry in bundle["sources"]},
        "outputs": outputs,
        "static_limits_bytes": {
            "rom": manifest["budgets"]["rom_ci_ceiling_bytes"],
            "ewram": manifest["ram_budgets"]["ewram_ceiling_bytes"],
            "iwram": gba_release.IWRAM_STATIC_CEILING,
            **{name: manifest["budgets"][name + "_ceiling_bytes"]
               for name in ("save_block1", "save_block2", "save_block3", "pokemon_storage")},
        },
        "static_used_bytes": {
            **{name: manifest["measured"][name + "_used_bytes"] for name in ("rom", "ewram", "iwram")},
            **{name: manifest["measured"][name + "_bytes"]
               for name in ("save_block1", "save_block2", "save_block3", "pokemon_storage")},
        },
        "native_checks": {key: native[key] for key in (*counts, "game_source_sha", "libmgba_version",
                                                       "literal_matches", "three_way_build_match")},
        "public_tests": public_test_counts(test_log) if test_log else None,
    }
    if "languages" in manifest:
        summary["languages"] = {
            lang: {
                "rom_sha256": spec["target_rom"]["sha256"],
                "elf_sha256": spec["elf_sha256"],
                "patch_sha256": spec["multirom_patch"]["sha256"],
                "iwram_used_bytes": native["languages"][lang]["iwram_used_bytes"],
                "literal_audit_min_bytes": spec["multirom_patch"]["literal_audit_min_bytes"],
                "literal_audit_matches": spec["multirom_patch"]["literal_audit_matches"],
            }
            for lang, spec in manifest["languages"].items()
        }
    return gba_release.json_text(summary).encode("utf-8")


def write_archives(directory: Path, stem: str, members: dict[str, bytes]) -> None:
    with (directory / f"{stem}.tar.gz").open("wb") as stream:
        with gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as zipped:
            with tarfile.open(fileobj=zipped, mode="w", format=tarfile.USTAR_FORMAT) as archive:
                for name, content in members.items():
                    info = tarfile.TarInfo(name)
                    info.mode = 0o644
                    info.size = len(content)
                    archive.addfile(info, io.BytesIO(content))

    with zipfile.ZipFile(directory / f"{stem}.zip", "w") as archive:
        for name, content in members.items():
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def package(tag: str, out_dir: Path, *, clean: bool = False, test_log: Path | None = None) -> dict:
    metadata = prepare(tag)
    manifest = gba_release.read_json(gba_release.MANIFEST_PATH)
    gba_release.require(not out_dir.is_symlink(), f"Output directory is a symbolic link: {out_dir}")
    out_dir = out_dir.resolve()
    if out_dir.exists():
        gba_release.require(out_dir.is_dir(), f"Output path is not a directory: {out_dir}")
        gba_release.require(clean or not any(out_dir.iterdir()),
                            f"Output directory is not empty: {out_dir}. Pass --clean to replace it.")
    if clean:
        gba_release.require(not ROOT.is_relative_to(out_dir),
                            f"Cannot clean a directory containing the checkout: {out_dir}")

    members = archive_members(manifest)
    hosted_map = gba_release.hosted_patches_for_manifest(manifest)
    for lang, rel_path in hosted_map.items():
        spec = gba_release.language_spec(manifest, lang)["multirom_patch"]
        verify_hosted_patch(members[rel_path], spec["size_bytes"], spec["sha256"], rel_path)
    summary_bytes = verification_summary(members, test_log)
    members[SUMMARY] = summary_bytes
    summary_data = json.loads(summary_bytes.decode("utf-8"))
    en_patch_rel = hosted_map["en"]
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".release-kit-", dir=out_dir.parent) as work_dir:
        staging = Path(work_dir) / "kit"
        staging.mkdir()
        # Only the single-file download embeds the default EN bundle. Keep archive sources
        # byte-identical to the checkout, with the separate language patches in docs/patches.
        marker = b'<script id="horizon-bundle" type="application/octet-stream">'
        gba_release.require(members[PATCHER].count(marker + b"</script>") == 1,
                            "Missing standalone bundle slot")
        standalone = members[PATCHER].replace(marker, marker + base64.b64encode(members[en_patch_rel]))
        (staging / Path(PATCHER).name).write_bytes(standalone)
        for name in (RELEASE_MANIFEST, INPUT_MANIFEST, *sorted(hosted_map.values())):
            (staging / Path(name).name).write_bytes(members[name])
        (staging / "RELEASE_NOTES.md").write_bytes(release_notes(metadata).encode("utf-8"))
        if "languages" in manifest:
            (staging / "VERIFICATION.txt").write_bytes(
                verification_text(metadata, summary_data).encode("utf-8")
            )
        write_archives(staging, f"pokemon-horizon-world-champion-{metadata['release_tag']}-tools",
                       dict(sorted(members.items())))
        assets = sorted(staging.iterdir())
        checksum_lines = [
            f"{hashlib.sha256(asset.read_bytes()).hexdigest()}  {asset.name}"
            for asset in assets
        ]
        checksums = staging / "SHA256SUMS.txt"
        checksums.write_text("\n".join(checksum_lines) + "\n", encoding="ascii", newline="\n")
        for line in checksums.read_text(encoding="ascii").splitlines():
            expected_digest, asset_name = line.split("  ", 1)
            actual_digest = hashlib.sha256((staging / asset_name).read_bytes()).hexdigest()
            gba_release.require(actual_digest == expected_digest,
                                f"Staged release asset checksum mismatch: {asset_name}")
        if out_dir.is_dir():
            if clean:
                shutil.rmtree(out_dir)
            else:
                out_dir.rmdir()
        staging.rename(out_dir)
    return metadata


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("prepare", help="validate release metadata").add_argument("--tag", required=True)
    packaging = commands.add_parser("package", help="create the public release downloads")
    packaging.add_argument("--tag", required=True)
    packaging.add_argument("--out-dir", required=True, type=Path)
    packaging.add_argument("--test-log", type=Path, help="include counts from a successful unittest log")
    packaging.add_argument("--clean", action="store_true", help="replace an existing output directory")
    args = parser.parse_args()
    try:
        if args.command == "package":
            metadata = package(args.tag, args.out_dir, clean=args.clean, test_log=args.test_log)
        else:
            metadata = prepare(args.tag)
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Release validation failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(metadata, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
