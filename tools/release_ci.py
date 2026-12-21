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
RELEASE_NOTES_TAG = "beta-3.1.1"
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


def verify_web_patcher(inputs: dict, release: dict) -> dict:
    app = (ROOT / WEB_PATCHER_APP).read_text(encoding="utf-8")
    pins = re.search(r"^export const PINS = (\{.*?^\});$", app, re.MULTILINE | re.DOTALL)
    filename = re.search(r'^export const OUTPUT_FILENAME = ("[^"]+");$', app, re.MULTILINE)
    hosted = re.search(r"^export const HOSTED_HZMP_PATCH = (\{.*?^\});$", app, re.MULTILINE | re.DOTALL)
    gba_release.require(pins is not None and json.loads(pins[1]) == inputs,
                        f"{WEB_PATCHER_APP} input and target pins differ from the multi-ROM manifest")
    gba_release.require(filename is not None and json.loads(filename[1]) == release["rom"]["filename"],
                        f"{WEB_PATCHER_APP} output filename differs from the release manifest")
    gba_release.require(hosted is not None, f"{WEB_PATCHER_APP} is missing HOSTED_HZMP_PATCH")
    hosted_spec = json.loads(re.sub(r",(\s*\})", r"\1", hosted[1]))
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
    for path in WEB_PATCHER_PAGES:
        page = (ROOT / path).read_text(encoding="utf-8")
        gba_release.require(f'<script type="module" src="{Path(WEB_PATCHER_APP).name}"></script>' in page,
                            f"{path} does not load the pinned patcher module")
        gba_release.require(f'href="{OFFLINE_PATCHER_URL}"' in page,
                            f"{path} does not link to the matching standalone patcher")
    gba_release.require((ROOT / PATCHER).is_file(), f"Missing standalone patcher: {PATCHER}")
    offline = (ROOT / PATCHER).read_text(encoding="utf-8")
    embedded = re.search(r'<script id="horizon-pins" type="application/json">(.*?)</script>', offline, re.S)
    gba_release.require(embedded is not None and json.loads(embedded[1]) == inputs
                        and filename[0].removeprefix("export ") in offline
                        and hosted[0].removeprefix("export ") in offline,
                        f"{PATCHER} release pins differ from the hosted patcher")
    return hosted_spec


def verify_hosted_patch(data: bytes, size: int, sha256: str) -> None:
    gba_release.require(len(data) == size and hashlib.sha256(data).hexdigest() == sha256,
                        f"Hosted Multi-ROM patch {HOSTED_PATCH} does not match HOSTED_HZMP_PATCH pins")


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
    gba_release.require(RELEASE_MANIFEST == f"config/release-{tag}.json"
                        and HOSTED_PATCH == f"docs/patches/{stem}.hzmp"
                        and manifest["patch"]["filename"] == f"{stem}.hzmp"
                        and manifest["rom"]["filename"] == f"{stem}.gba",
                        f"Release filenames do not match tag {tag}")
    # verify_pins and verify_bundle_slots compare both internal versions
    # (without the stable 'v' prefix) and the target pins against this manifest.
    gba_release.verify_manifest(manifest, lock)
    multirom_patcher.verify_pins(inputs, lock, manifest)
    hosted = verify_web_patcher(inputs, manifest)
    return {
        "release_tag": tag,
        "rom_version": manifest["version"].removeprefix("v"),
        "rom_release_date": manifest["release_date"],
        "rom_filename": manifest["rom"]["filename"],
        "rom_sha256": manifest["rom"]["sha256"],
        "elf_sha256": manifest["elf"]["sha256"],
        "patch_filename": hosted["filename"],
        "patch_size_bytes": hosted["size_bytes"],
        "patch_sha256": hosted["sha256"],
    }


def release_notes(metadata: dict) -> str:
    tag = metadata["release_tag"]
    site = WEB_PATCHER_URL.rsplit("/", 1)[0]
    source = f"{REPOSITORY}/blob/{tag}"
    archive = f"pokemon-horizon-world-champion-{tag}-tools"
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

- **Regional music** · Hear 168 authentic tracks across all 634 maps in Johto and Sinnoh. Johto has 63 tracks and Sinnoh has 105. Listen for the Sinnoh Gym Leader theme and Platinum’s daytime music in Sandgem and Pastoria. Occupied towns change music as the story progresses.
- **The final stretch** · First-clear Gym levels rise more gradually at 20–24 badges. The island sailor previews the exact encounter level. Wild Mythicals and the three Johto Beasts scale with base progress on every difficulty.
- **Continue** · The game and both save inspectors check the map and layout together, your position, four warp destinations and party size. An invalid music override reverts to the map theme in memory.
- **Bilingual offline patcher** · Switch between English and German for controls, diagnostics and the save inspector. Both patchers read cartridge files one at a time.
- **Complete the Pokédex solo** · All 493/493 Gen I–IV species and 211/211 Hoenn entries are available on one save across 1,358 maps. Find all nine Mythicals at your own pace. The [quest tracker]({site}/guide.html#mythicals) lets you check off each species and reveal just its hint.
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


def archive_members() -> dict[str, bytes]:
    members = {}
    for name in sorted(ARCHIVE_FILES):
        relative = Path(name)
        path = ROOT / relative
        gba_release.require(not relative.is_absolute() and ".." not in relative.parts
                            and path.resolve() == path and path.is_file()
                            and (name in {HOSTED_PATCH, "LICENSE", CI_REQUIREMENTS} or (
                                relative.suffix.lower() in PUBLIC_SUFFIXES
                                and not (set(Path(name.lower()).suffixes) & FORBIDDEN_SUFFIXES)))
                            and (name == CHECK_WORKFLOW or not any(part.startswith(".") for part in relative.parts)),
                            f"Unsafe or missing release input: {name}")
        content = path.read_bytes()
        if name != HOSTED_PATCH:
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
    bundle = hzmp.read_hzmp_manifest(members[HOSTED_PATCH])
    blocks = re.findall(r"^## Recorded native checks\n\n```json\n(.*?)\n```$",
                        members[EVIDENCE].decode("utf-8"), re.MULTILINE | re.DOTALL)
    gba_release.require(len(blocks) == 1, "Expected one recorded native verification summary")
    native = json.loads(blocks[0])
    outputs = {key + "_sha256": manifest[key]["sha256"] for key in ("rom", "elf", "patch")}
    gba_release.require(all(native[key] == value for key, value in outputs.items()),
                        "Native verification does not match release outputs")
    counts = ("native_arm_tests", "reconstructions", "tamper_rejections", "cold_continues",
              "stack_probes", "stack_top_offset_bytes", "maximum_stack_depth_bytes",
              "stack_guard_bytes", "minimum_stack_margin_bytes",
              "battery_images", "map_layout_probes", "saved_music_ids", "music_tracks",
              "resolved_sample_peak", "music_loops", "literal_minimum_bytes")
    gba_release.require(all(type(native[key]) is int and native[key] > 0 for key in counts)
                        and type(native["literal_matches"]) is int and native["literal_matches"] == 0
                        and native["native_arm_tests"] >= 252 and native["stack_probes"] >= 23
                        and native["reconstructions"] >= 8 and native["tamper_rejections"] >= 32
                        and native["cold_continues"] >= 5 and native["music_tracks"] == 168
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
                        and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", native["libmgba_version"]),
                        "Invalid native verification measurements")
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
    gba_release.require(not out_dir.is_symlink(), f"Output directory is a symbolic link: {out_dir}")
    out_dir = out_dir.resolve()
    if out_dir.exists():
        gba_release.require(out_dir.is_dir(), f"Output path is not a directory: {out_dir}")
        gba_release.require(clean or not any(out_dir.iterdir()),
                            f"Output directory is not empty: {out_dir}. Pass --clean to replace it.")
    if clean:
        gba_release.require(not ROOT.is_relative_to(out_dir),
                            f"Cannot clean a directory containing the checkout: {out_dir}")

    members = archive_members()
    verify_hosted_patch(members[HOSTED_PATCH], metadata["patch_size_bytes"], metadata["patch_sha256"])
    members[SUMMARY] = verification_summary(members, test_log)
    out_dir.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".release-kit-", dir=out_dir.parent) as work_dir:
        staging = Path(work_dir) / "kit"
        staging.mkdir()
        # Only the single-file download embeds the bundle. Keep archive sources
        # byte-identical to the checkout, with the separate patch in docs/patches.
        marker = b'<script id="horizon-bundle" type="application/octet-stream">'
        gba_release.require(members[PATCHER].count(marker + b"</script>") == 1,
                            "Missing standalone bundle slot")
        standalone = members[PATCHER].replace(marker, marker + base64.b64encode(members[HOSTED_PATCH]))
        (staging / Path(PATCHER).name).write_bytes(standalone)
        for name in (RELEASE_MANIFEST, INPUT_MANIFEST, HOSTED_PATCH):
            (staging / Path(name).name).write_bytes(members[name])
        (staging / "RELEASE_NOTES.md").write_bytes(release_notes(metadata).encode("utf-8"))
        write_archives(staging, f"pokemon-horizon-world-champion-{metadata['release_tag']}-tools",
                       dict(sorted(members.items())))
        assets = sorted(staging.iterdir())
        checksums = staging / "SHA256SUMS.txt"
        checksums.write_text(
            "".join(f"{hashlib.sha256(asset.read_bytes()).hexdigest()}  {asset.name}\n" for asset in assets),
            encoding="ascii",
            newline="\n",
        )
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
