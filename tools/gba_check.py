#!/usr/bin/env python3
"""Public asset-free validation for Pokémon Horizon (GBA foundation)."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

if __package__:
    from . import gba_release, multirom_patcher
else:
    import gba_release
    import multirom_patcher

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "config" / "gba-engine.lock.json"
TRAINERS_PATH = ROOT / "content" / "rules" / "trainers.json"
REGIONS_PATH = ROOT / "content" / "world" / "regions.json"
RELEASE_DOCS = ("CREDITS.md", "CHANGELOG.md")

LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
REFERENCE_LINK_RE = re.compile(r"^ {0,3}\[[^\]\n]+\]:[ \t]*([^\n]+)", re.MULTILINE)
CODE_SPAN_RE = re.compile(r"(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)", re.S)
LINK_DESTINATION_RE = re.compile(r"<([^>]+)>|(\S+)")
HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$", re.MULTILINE)
FORBIDDEN_SUFFIXES = (".gba", ".elf", ".nds", ".sav", ".srm", ".bps", ".xdelta", ".hzmp")
ALLOWED_PUBLIC_PATCHES = frozenset({gba_release.HOSTED_PATCH})


def slugify_heading(text: str) -> str:
    cleaned = re.sub(r"`([^`]*)`", r"\1", text.strip().lower())
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"[^\w\s-]", "", cleaned, flags=re.UNICODE)
    # Match GitHub-flavored Markdown heading slugs: each space becomes a hyphen,
    # preserving double hyphens when punctuation between spaces is stripped.
    cleaned = re.sub(r"\s", "-", cleaned.strip())
    return cleaned


def collect_anchors(path: Path) -> set[str]:
    counts: dict[str, int] = {}
    anchors: set[str] = set()
    for match in HEADING_RE.finditer(path.read_text(encoding="utf-8")):
        base = slugify_heading(match.group(1))
        if not base:
            continue
        idx = counts.get(base, 0)
        counts[base] = idx + 1
        anchors.add(base if idx == 0 else f"{base}-{idx}")
    return anchors


def check_markdown_links() -> tuple[int, int]:
    md_files = sorted(
        p for p in [ROOT / "README.md", *(ROOT / name for name in RELEASE_DOCS),
                    *(ROOT / "docs").rglob("*.md")] if p.is_file()
    )
    return check_markdown_files(ROOT, md_files)


def check_markdown_files(root: Path, md_files: list[Path]) -> tuple[int, int]:
    anchor_cache = {p.resolve(): collect_anchors(p) for p in md_files}
    checked_links = 0
    errors: list[str] = []

    historical = {
        "gba-beta-3-3-0-release-evidence.md": "beta-3.3.0",
        "gba-beta-3-4-0-release-evidence.md": "beta-3.4.0",
        "gba-beta-3-4-1-release-evidence.md": "beta-3.4.1",
        "gba-beta-3-4-2-release-evidence.md": "beta-3.4.2",
        "gba-beta-3-5-0-release-evidence.md": "beta-3.5.0",
    }
    for md in md_files:
        text = md.read_text(encoding="utf-8")
        # This immutable report links to its own tag's bundle. Only the current
        # bundle ships. Verify the historical citation against the archived pin.
        if md == root / "docs/gba-beta-3-0-0-release-evidence.md":
            patch = json.loads((root / "config/release-beta-3.0.0.json").read_text())["patch"]
            citation = f"[official beta-3.0.0 patch](https://github.com/Auda29/pokemon-horizon-world-champion/blob/beta-3.0.0/docs/patches/{patch['filename']}) is {patch['size_bytes']:,} bytes. SHA-256 `{patch['sha256']}`"
            if citation not in text:
                errors.append(f"{md.relative_to(root)}: incorrect historical patch citation")
            text = text.replace(citation, "", 1)
        if md.parent == root / "docs" and md.name in historical:
            tag = historical[md.name]
            archive = json.loads((root / f"config/release-{tag}.json").read_text())
            for language in archive["languages"].values():
                patch = language["multirom_patch"]
                name = patch["filename"]
                url = f"https://github.com/Auda29/pokemon-horizon-world-champion/blob/{tag}/docs/patches/{name}"
                citation = f"[{name}]({url}) | {patch['size_bytes']:,} | `{patch['sha256']}`"
                if citation not in text:
                    errors.append(f"{md.relative_to(root)}: incorrect historical patch citation for {name}")
        # Evidence can cite local artifacts as code without turning them into links.
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        text = CODE_SPAN_RE.sub("", text)
        destinations = [m.group(1) for pattern in (LINK_RE, REFERENCE_LINK_RE) for m in pattern.finditer(text)]
        for destination in destinations:
            match = LINK_DESTINATION_RE.match(destination.lstrip())
            if not match:
                continue
            raw_target = match.group(1) or match.group(2)
            if raw_target.startswith(("http://", "https://", "mailto:")):
                continue
            checked_links += 1
            if raw_target.startswith(("/", "~/", "file:")):
                errors.append(f"{md.relative_to(root)}: private filesystem link '{raw_target}' must be an inline code span")
                continue
            path_part, _, frag = raw_target.partition("#")
            target = (md.parent / path_part).resolve() if path_part else md.resolve()
            if not target.is_relative_to(root) or not target.exists():
                errors.append(f"{md.relative_to(root)}: missing link target '{raw_target}'")
                continue
            if frag and target.suffix == ".md":
                anchors = anchor_cache.get(target)
                if anchors is None:
                    anchors = collect_anchors(target)
                    anchor_cache[target] = anchors
                if frag not in anchors:
                    errors.append(
                        f"{md.relative_to(root)}: missing anchor '#{frag}' in {target.relative_to(root)}"
                    )

    if errors:
        raise SystemExit("Markdown link check failed:\n  " + "\n  ".join(errors))
    return len(md_files), checked_links


def allowed_public_patches() -> frozenset[str]:
    try:
        manifest = gba_release.read_json(gba_release.MANIFEST_PATH)
        return frozenset(gba_release.hosted_patches_for_manifest(manifest).values())
    except (ValueError, KeyError, TypeError, OSError):
        return ALLOWED_PUBLIC_PATCHES


def removed_release_patch(name: str) -> bool:
    """During an unstaged cutover, verify the retired index blob and its replacement."""
    match = re.fullmatch(
        r"docs/patches/pokemon-horizon-world-champion-(beta-\d+\.\d+\.\d+)(?:-(en|de))?\.hzmp",
        name,
    )
    path = ROOT / name
    if not match or path.exists() or path.is_symlink():
        return False
    archive = ROOT / f"config/release-{match[1]}.json"
    if not archive.is_file():
        return False
    old_manifest = gba_release.read_json(archive)
    old_lang = match[2] or "en"
    if "languages" in old_manifest:
        if old_lang not in old_manifest["languages"]:
            return False
        old = old_manifest["languages"][old_lang]["multirom_patch"]
    else:
        old = old_manifest["patch"]
    new_manifest = gba_release.read_json(gba_release.MANIFEST_PATH)
    if "languages" in new_manifest:
        new_lang = old_lang if old_lang in new_manifest["languages"] else "en"
        if new_lang not in new_manifest["languages"]:
            return False
        new_spec = new_manifest["languages"][new_lang]["multirom_patch"]
        current = ROOT / "docs/patches" / new_spec["filename"]
    else:
        new_spec = new_manifest["patch"]
        current = ROOT / gba_release.HOSTED_PATCH
    if not current.is_file() or current.is_symlink():
        return False
    indexed = subprocess.check_output(["git", "show", ":" + name], cwd=ROOT)
    return (path.name == old["filename"] and hashlib.sha256(indexed).hexdigest() == old["sha256"]
            and current.name == new_spec["filename"] and gba_release.file_sha256(current) == new_spec["sha256"])


def check_tracked_hygiene() -> int:
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    tracked = [x.decode("utf-8") for x in raw.split(b"\0") if x]
    allowed = allowed_public_patches()
    bad = [
        f
        for f in tracked
        if f.startswith(".local/") or (f.lower().endswith(FORBIDDEN_SUFFIXES)
                                       and f not in allowed and not removed_release_patch(f))
    ]
    if bad:
        raise SystemExit("Forbidden private/binary files tracked in git:\n  " + "\n  ".join(bad))
    return len(tracked)


def check_release_manifest(release: dict, lock: dict, *, expected_version: str | None = None) -> None:
    """Validate the active release manifest, including any multi-language entries."""
    gba_release.verify_manifest(release, lock, expected_version=expected_version)
    if "languages" in release:
        gba_release.verify_languages(release, lock)


def check_locks_and_data() -> None:
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    base = lock["base_engine"]
    assert re.fullmatch(r"[0-9a-f]{40}", base["commit"]), "base_engine.commit must be 40-hex SHA"
    assert lock["retail_base_rom"]["game_code"] == "BPEE"
    assert re.fullmatch(r"[0-9a-f]{40}", lock["retail_base_rom"]["sha1"])
    assert lock["horizon_profile"]["national_dex_count"] == 493
    assert len(lock["horizon_profile"]["field_actions"]) == 11

    budgets = lock["budgets"]
    m0 = lock["m0_verified"]
    assert m0["horizon_m0_reproducible"] is True
    assert m0["horizon_m0_national_dex_covered"] == 493
    assert m0["horizon_m0_rom_used_bytes"] < budgets["rom_ci_ceiling_bytes"]
    assert (
        m0["horizon_m0_save_block1_free_bytes"] - budgets["hzsv_v3_bytes"]
        >= budgets["save_block1_min_headroom_after_hzsv_bytes"]
    )

    trainers = json.loads(TRAINERS_PATH.read_text(encoding="utf-8"))
    assert len(trainers.get("trainers", [])) == 28, "Expected 28 authored key trainer archetypes"

    regions = json.loads(REGIONS_PATH.read_text(encoding="utf-8"))
    assert len(regions.get("regions", [])) == 4, "Expected 4 regions"


def main() -> int:
    for name in RELEASE_DOCS:
        if not (ROOT / name).is_file():
            raise SystemExit(f"Release documentation missing: {name}")
    md_count, link_count = check_markdown_links()
    tracked_count = check_tracked_hygiene()
    check_locks_and_data()
    try:
        release = gba_release.read_json(gba_release.MANIFEST_PATH)
        lock = gba_release.read_json(LOCK_PATH)
        check_release_manifest(release, lock)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise SystemExit(f"Release manifest check failed: {exc}") from exc
    try:
        multirom_patcher.verify_pins(gba_release.read_json(multirom_patcher.MANIFEST_PATH), lock, release)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise SystemExit(f"Multi-ROM input manifest check failed: {exc}") from exc
    subprocess.run([sys.executable, "-B", "-S", ROOT / "tools/gba_gen_m5.py", "--check"], cwd=ROOT, check=True)
    print(
        f"Validated {md_count} Markdown files, {link_count} local links, "
        f"{tracked_count} tracked files, GBA lock/budgets, 4 regions, 28 trainer archetypes, "
        f"M5 World Championship and Hoenn rosters, the {gba_release.RELEASE_VERSION} release manifest, "
        "and multi-ROM pins."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
