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
RELEASE_NOTES_TAG = "beta-3.1.0"
PATCHER = "patcher/horizon-patcher.html"
HOSTED_PATCH = gba_release.HOSTED_PATCH
RELEASE_MANIFEST = gba_release.MANIFEST_PATH.relative_to(ROOT).as_posix()
INPUT_MANIFEST = multirom_patcher.MANIFEST_PATH.relative_to(ROOT).as_posix()
WEB_PATCHER_APP = "docs/patcher-app.js"
WEB_PATCHER_PAGES = ("docs/patcher.html", "docs/patcher-de.html")
CHECK_WORKFLOW = ".github/workflows/check.yml"
# Keep the guides and their local link targets together without including an entire checkout.
ARCHIVE_FILES = (
    CHECK_WORKFLOW,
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

**Already playing Horizon?** Save in-game, close the emulator and back up your `.sav` or `.srm`. Use the [Web Patcher’s save inspector]({WEB_PATCHER_URL}#saves) or the offline inspector. Import the unchanged copy, choose **Continue** and check your party and badges before saving again.

[Report a bug]({REPOSITORY}/issues/new?template=bug_report.yml) · [Player guide]({site}/guide.html)

## What’s new in {tag}

- **Regional music** · Hear 168 authentic Johto and Sinnoh tracks across all 634 regional maps. Johto has 63 tracks and Sinnoh has 105. Listen for the Sinnoh Gym Leader theme and Platinum’s daytime music in Sandgem and Pastoria. Occupied towns change music as the story progresses.
- **The final stretch** · First-clear Gym levels rise more gradually at 20–24 badges. A late-game island encounter now shows the exact level for your difficulty.
- **Continue** · The game and both save inspectors check the map and layout together, your position, four warp destinations and party size. An invalid music override reverts to the map theme in memory.
- **Bilingual offline patcher** · Switch between English and German for controls, diagnostics and the save inspector. Both patchers read cartridge files one at a time.

## Public Beta features

- **Complete the Pokédex solo (M18.6)** · All 493/493 Gen I–IV species and 211/211 Hoenn entries are available on one save across 1,358 maps. Find all nine Mythicals at your own pace. The [quest tracker]({site}/guide.html#mythicals) keeps clues hidden until you open it.
- **Career Options (M18.3)** · Press SELECT in START → OPTION to choose Story, Normal, Hard or Expert, toggle Exp. Share All after obtaining it and show or hide your follower. Saves through alpha-2.2.0 start on Normal with the follower on. Saves from beta-3.0.0 retain your choices.
- **Shopping and storage (M18.4)** · The beta adjusts 45 prices for special items and TMs. The PC protects 27 families from accidental release, including a special safeguard for one Mythical quest.
- **Championship (M18.5)** · A full Bag no longer holds up your victory.
- **Patch and save checks (M18.1–M18.2)** · Both patchers verify the official bundle and the output ROM. Inspect your battery save without uploading it or selecting a ROM.

## Verification and audit

ROM version `{tag}`. [Pinned release manifest]({source}/{RELEASE_MANIFEST}) · [Verification evidence]({source}/docs/gba-beta-3-1-0-release-evidence.md)

M17.4 uses more HZMP1 `SourceCopy` references to your cartridges. The audit found
zero matches of 16 bytes or longer inside individual `TargetInsert` literals
across the four verified dumps. Shorter matches and adapted assets remain
possible. A full human playthrough across all four regions is still pending.

| File | SHA-256 |
| --- | --- |
| `{metadata['rom_filename']}` | `{metadata['rom_sha256']}` |
| Build ELF | `{metadata['elf_sha256']}` |
| `{metadata['patch_filename']}` ({metadata['patch_size_bytes']:,} bytes) | `{metadata['patch_sha256']}` |

## Which files do I need?

The Web Patcher fetches the patch for you. For offline use, download just the first file.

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
                            and (name in {HOSTED_PATCH, "LICENSE"} or (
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


def package(tag: str, out_dir: Path, *, clean: bool = False) -> dict:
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
        write_archives(staging, f"pokemon-horizon-world-champion-{metadata['release_tag']}-tools", members)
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
    packaging.add_argument("--clean", action="store_true", help="replace an existing output directory")
    args = parser.parse_args()
    try:
        if args.command == "package":
            metadata = package(args.tag, args.out_dir, clean=args.clean)
        else:
            metadata = prepare(args.tag)
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Release validation failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(metadata, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
