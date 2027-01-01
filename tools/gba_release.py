#!/usr/bin/env python3
"""Build, verify and patch the pinned Pokémon Horizon GBA release."""

from __future__ import annotations

import argparse
import filecmp
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "config/gba-engine.lock.json"
RELEASE_VERSION = "beta-3.4.2"
MANIFEST_PATH = ROOT / f"config/release-{RELEASE_VERSION}.json"
DEFAULT_OUT = ROOT / "dist" / RELEASE_VERSION
RELEASE_STEM = f"pokemon-horizon-world-champion-{RELEASE_VERSION}"
ROM_FILENAME = f"{RELEASE_STEM}-en.gba"
HOSTED_PATCH = f"docs/patches/{RELEASE_STEM}-en.hzmp"
BUILD_FILENAMES = {"rom": "pokeemerald-release.gba", "elf": "pokeemerald-release.elf"}
SUPPORTED_LANGS = ("en", "de")
# The BIOS and exception stacks live above the initial system SP. Reserve
# another 4 KiB below it for the game stack, including the 1 KiB probe guard.
SP_INITIAL = 0x7E40
MIN_STACK_BUDGET = 4 * 1024
IWRAM_STATIC_CEILING = SP_INITIAL - MIN_STACK_BUDGET
DONOR_NAMES = {
    "kanto": "pokefirered",
    "johto": "pokeheartgold",
    "johto_gba": "pokehns-expansion",
    "sinnoh": "pokeplatinum",
    "sinnoh_gba": "sinnoh-pokeemerald-expansion",
}


class ReleaseError(ValueError):
    """Invalid release inputs or verification failure."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ReleaseError(message)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def json_text(data: dict) -> str:
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def valid_hex(value: object, width: int) -> bool:
    return isinstance(value, str) and re.fullmatch(rf"[0-9a-f]{{{width}}}", value) is not None


def _verify_measured_budgets(measured: dict, budgets: dict, ram: dict) -> tuple[int, int]:
    require(all(type(value) is int and value > 0 for value in (*budgets.values(), *measured.values(), *ram.values())),
            "Expected positive integer budget and measurement values")
    linked, padded = measured["rom_used_bytes"], measured["rom_file_bytes"]
    ceilings = {
        "rom_used_bytes": min(budgets["rom_ci_ceiling_bytes"],
                              budgets["rom_hardware_max_bytes"] - budgets["rom_reserve_bytes"]),
        "ewram_used_bytes": ram["ewram_ceiling_bytes"],
        "iwram_used_bytes": IWRAM_STATIC_CEILING,
        **{f"{name}_bytes": budgets[f"{name}_ceiling_bytes"]
           for name in ("save_block1", "save_block2", "save_block3", "pokemon_storage")},
    }
    for key, ceiling in ceilings.items():
        require(measured[key] <= ceiling, f"{key} exceeds its {ceiling}-byte budget")
    require(padded == 1 << (linked - 1).bit_length() and padded <= budgets["rom_hardware_max_bytes"],
            "Padded ROM size disagrees with linked size or hardware limit")
    for key in ("hzsv_v3_bytes", "hzsv_v3_trainer_defeat_bits"):
        require(measured[key] == budgets[key], f"{key} differs from its budget")
    require(measured["box_pokemon_bytes"] == 80, "Unexpected BoxPokemon size")
    headroom = budgets["save_block1_ceiling_bytes"] - measured["save_block1_bytes"]
    require(measured["save_block1_headroom_after_hzsv_bytes"] == headroom
            and headroom >= budgets["save_block1_min_headroom_after_hzsv_bytes"],
            "Invalid SaveBlock1 headroom")
    return linked, padded


def manifest_languages(manifest: dict) -> dict[str, dict]:
    """Return per-language specs for dual-language manifests or synthesize 'en' for legacy manifests."""
    languages = manifest.get("languages")
    if isinstance(languages, dict):
        return languages
    rom_obj = manifest.get("rom") or manifest.get("target_rom")
    patch_obj = manifest.get("patch") or manifest.get("multirom_patch")
    require(isinstance(rom_obj, dict) and isinstance(patch_obj, dict),
            "Release manifest must define either 'languages' or top-level ROM and patch specs")
    elf_sha = manifest["elf"]["sha256"] if "elf" in manifest else manifest["elf_sha256"]
    rom_filename = rom_obj.get("filename") or manifest.get("rom_filename") or (
        f"pokemon-horizon-world-champion-{manifest['version']}.gba"
    )
    rom_size = rom_obj.get("size_bytes", manifest["measured"]["rom_file_bytes"])
    return {
        "en": {
            "lang": "en",
            "label_en": "English ROM",
            "label_de": "Englische ROM",
            "rom_filename": rom_filename,
            "target_rom": {
                "size_bytes": rom_size,
                "sha256": rom_obj["sha256"],
                "game_code": rom_obj["game_code"],
                "revision": rom_obj["revision"],
            },
            "elf_sha256": elf_sha,
            "multirom_patch": {
                "filename": patch_obj["filename"],
                "size_bytes": patch_obj["size_bytes"],
                "sha256": patch_obj["sha256"],
                "literal_audit_min_bytes": patch_obj.get("literal_audit_min_bytes", 16),
                "literal_audit_matches": patch_obj.get("literal_audit_matches", 0),
            },
        }
    }


def language_spec(manifest: dict, lang: str = "en") -> dict:
    languages = manifest_languages(manifest)
    require(lang in languages, f"Language {lang!r} is not defined in release manifest {manifest.get('version')}")
    return languages[lang]


def hosted_patches_for_manifest(manifest: dict) -> dict[str, str]:
    return {
        lang: f"docs/patches/{spec['multirom_patch']['filename']}"
        for lang, spec in manifest_languages(manifest).items()
    }


def verify_languages(manifest: dict, lock: dict | None = None) -> None:
    if "languages" not in manifest:
        return
    languages = manifest["languages"]
    require(isinstance(languages, dict) and len(languages) >= 1 and "en" in languages,
            "Release manifest languages must be a non-empty mapping containing 'en'")
    version = manifest["version"]
    stem = f"pokemon-horizon-world-champion-{version}"
    base = manifest["retail_base_rom"]
    budgets = manifest["budgets"]
    ram = manifest["ram_budgets"]
    frozen_sha = manifest["frozen_m4"]["rom_sha256"]

    seen_rom_names: set[str] = set()
    seen_rom_hashes: set[str] = set()
    seen_elf_hashes: set[str] = set()
    seen_patch_names: set[str] = set()
    seen_patch_hashes: set[str] = set()

    required_keys = {"lang", "label_en", "label_de", "rom_filename", "target_rom", "elf_sha256", "multirom_patch"}
    for key, entry in languages.items():
        require(isinstance(key, str) and re.fullmatch(r"[a-z]{2,8}", key) is not None,
                f"Invalid language key: {key!r}")
        require(isinstance(entry, dict), f"Language entry {key!r} must be an object")
        missing = required_keys - set(entry.keys())
        require(not missing, f"Language entry {key!r} missing required keys: {', '.join(sorted(missing))}")
        extra = set(entry.keys()) - (required_keys | {"measured", "elf_size_bytes"})
        require(not extra, f"Language entry {key!r} has unexpected keys: {', '.join(sorted(extra))}")
        require(entry["lang"] == key, f"Language entry {key!r} has mismatched lang field {entry['lang']!r}")
        for label_key in ("label_en", "label_de"):
            require(isinstance(entry[label_key], str) and bool(entry[label_key].strip()),
                    f"Language {key!r} requires non-empty {label_key}")

        allowed_rom_names = {f"{stem}-{key}.gba"}
        allowed_patch_names = {f"{stem}-{key}.hzmp"}
        if key == "en" and len(languages) == 1:
            allowed_rom_names.add(f"{stem}.gba")
            allowed_patch_names.add(f"{stem}.hzmp")
        require(entry["rom_filename"] in allowed_rom_names,
                f"Language {key!r} has invalid rom_filename {entry['rom_filename']!r}")

        entry_measured = entry.get("measured", manifest["measured"])
        if "measured" in entry:
            require(isinstance(entry_measured, dict), f"Language {key!r} measured must be an object")
            _verify_measured_budgets(entry_measured, budgets, ram)

        target_rom = entry["target_rom"]
        require(isinstance(target_rom, dict)
                and set(target_rom.keys()) == {"size_bytes", "sha256", "game_code", "revision"},
                f"Language {key!r} has invalid target_rom fields")
        require(type(target_rom["size_bytes"]) is int
                and target_rom["size_bytes"] == entry_measured["rom_file_bytes"]
                and 0 < target_rom["size_bytes"] <= budgets["rom_hardware_max_bytes"],
                f"Language {key!r} has invalid target_rom size_bytes")
        require(valid_hex(target_rom["sha256"], 64), f"Language {key!r} has invalid target_rom SHA-256")
        require(target_rom["sha256"] != frozen_sha, f"Language {key!r} target_rom SHA-256 matches frozen M4 ROM")
        require(target_rom["game_code"] == base["game_code"]
                and type(target_rom["revision"]) is int and target_rom["revision"] == base["revision"],
                f"Language {key!r} target_rom header differs from retail base ROM")
        if "elf_size_bytes" in entry:
            require(type(entry["elf_size_bytes"]) is int and entry["elf_size_bytes"] > 0,
                    f"Language {key!r} has invalid ELF size")
        require(valid_hex(entry["elf_sha256"], 64), f"Language {key!r} has invalid elf_sha256")

        patch = entry["multirom_patch"]
        require(isinstance(patch, dict)
                and set(patch.keys()) == {"filename", "size_bytes", "sha256",
                                          "literal_audit_min_bytes", "literal_audit_matches"},
                f"Language {key!r} has invalid multirom_patch fields")
        require(patch["filename"] in allowed_patch_names,
                f"Language {key!r} has invalid multirom_patch filename {patch['filename']!r}")
        require(type(patch["size_bytes"]) is int and 0 < patch["size_bytes"] <= 64 * 1024**2,
                f"Language {key!r} has invalid multirom_patch size_bytes")
        require(valid_hex(patch["sha256"], 64), f"Language {key!r} has invalid multirom_patch SHA-256")
        require(type(patch["literal_audit_min_bytes"]) is int and 1 <= patch["literal_audit_min_bytes"] <= 16,
                f"Language {key!r} has invalid literal_audit_min_bytes")
        require(type(patch["literal_audit_matches"]) is int and patch["literal_audit_matches"] == 0,
                f"Language {key!r} must have zero literal_audit_matches")

        require(entry["rom_filename"] not in seen_rom_names,
                f"Duplicate rom_filename across languages: {entry['rom_filename']}")
        require(target_rom["sha256"] not in seen_rom_hashes,
                f"Duplicate target_rom SHA-256 across languages: {target_rom['sha256']}")
        require(entry["elf_sha256"] not in seen_elf_hashes,
                f"Duplicate elf_sha256 across languages: {entry['elf_sha256']}")
        require(patch["filename"] not in seen_patch_names,
                f"Duplicate multirom_patch filename across languages: {patch['filename']}")
        require(patch["sha256"] not in seen_patch_hashes,
                f"Duplicate multirom_patch SHA-256 across languages: {patch['sha256']}")
        seen_rom_names.add(entry["rom_filename"])
        seen_rom_hashes.add(target_rom["sha256"])
        seen_elf_hashes.add(entry["elf_sha256"])
        seen_patch_names.add(patch["filename"])
        seen_patch_hashes.add(patch["sha256"])

    en = languages["en"]
    if "rom" in manifest:
        rom = manifest["rom"]
        require(rom["filename"] == en["rom_filename"]
                and rom["sha256"] == en["target_rom"]["sha256"]
                and rom["game_code"] == en["target_rom"]["game_code"]
                and type(rom["revision"]) is int and rom["revision"] == en["target_rom"]["revision"],
                "Top-level rom differs from languages.en")
    if "target_rom" in manifest:
        require(manifest["target_rom"] == en["target_rom"], "Top-level target_rom differs from languages.en")
    if "elf" in manifest:
        require(manifest["elf"]["sha256"] == en["elf_sha256"], "Top-level elf differs from languages.en")
    if "patch" in manifest:
        require(manifest["patch"] == {k: en["multirom_patch"][k] for k in ("filename", "size_bytes", "sha256")},
                "Top-level patch differs from languages.en")
    if "multirom_patch" in manifest:
        require(manifest["multirom_patch"] == en["multirom_patch"],
                "Top-level multirom_patch differs from languages.en")


def verify_manifest(manifest: dict, lock: dict, *, expected_version: str | None = None) -> None:
    target_version = RELEASE_VERSION if expected_version is None else expected_version
    require(type(manifest["schema_version"]) is int and manifest["schema_version"] == 1
            and manifest["version"] == target_version and manifest["profile"] == "m5",
            "Unsupported release manifest schema, version or profile")
    if target_version == RELEASE_VERSION:
        require(valid_hex(manifest.get("source_commit", ""), 40), "Invalid release source commit")
    if "source_sha" in manifest:
        require(manifest["source_sha"] == manifest["source_commit"], "Release source pins disagree")
    release_date = date.fromisoformat(manifest["release_date"])
    require(release_date.isoformat() == manifest["release_date"], "Expected an ISO release date")
    require(manifest["upstream_commit"] == lock["base_engine"]["commit"], "Engine commit differs from lock")
    require(set(lock["donors"]) == set(DONOR_NAMES), "Unexpected donor repositories in lock")
    expected = {name: item["commit"] for name, item in lock["donors"].items()}
    require(manifest["donor_commits"] == expected, "Donor commits differ from lock")
    require(all(valid_hex(pin, 40) for pin in (manifest["upstream_commit"], *expected.values())),
            "Invalid pinned Git commit")
    require(manifest["compiler"] == lock["m0_verified"]["compiler"], "Compiler differs from lock")

    base = manifest["retail_base_rom"]
    require(base == lock["retail_base_rom"], "Retail base ROM differs from lock")
    require(base["size_bytes"] == 16 * 1024**2 and base["game_code"] == "BPEE"
            and type(base["revision"]) is int and base["revision"] == 0
            and valid_hex(base["sha1"], 40), "Invalid retail base ROM specification")

    image = manifest["docker_image"]
    require(image["tag"] == "horizon-release:v1.1.0"
            and re.fullmatch(r"sha256:[0-9a-f]{64}", image["id"]), "Invalid Docker image pin")

    budgets, measured, ram = manifest["budgets"], manifest["measured"], manifest["ram_budgets"]
    require(budgets == lock["budgets"], "Release budgets differ from lock")
    require(ram == {"ewram_ceiling_bytes": 256 * 1024, "iwram_ceiling_bytes": 32 * 1024},
            "Release RAM budgets differ from GBA hardware limits")
    linked, _ = _verify_measured_budgets(measured, budgets, ram)

    if "languages" in manifest:
        verify_languages(manifest, lock)
        en = manifest["languages"]["en"]
        primary_rom_sha = en["target_rom"]["sha256"]
    else:
        stem = f"pokemon-horizon-world-champion-{target_version}"
        expected_rom_name = f"{stem}.gba"
        expected_patch_name = f"{stem}.hzmp"
        rom = manifest.get("rom") or manifest.get("target_rom")
        require(isinstance(rom, dict), "Missing release ROM specification")
        rom_name = rom.get("filename") or manifest.get("rom_filename") or expected_rom_name
        require(rom_name == expected_rom_name and rom["game_code"] == base["game_code"]
                and type(rom["revision"]) is int and rom["revision"] == base["revision"],
                "Invalid release ROM filename or header specification")
        require(valid_hex(rom["sha256"], 64), "Invalid ROM SHA-256")
        elf_sha = manifest["elf"]["sha256"] if "elf" in manifest else manifest.get("elf_sha256")
        require(valid_hex(elf_sha, 64), "Invalid ELF SHA-256")
        patch = manifest.get("patch") or manifest.get("multirom_patch")
        require(isinstance(patch, dict) and patch["filename"] == expected_patch_name
                and valid_hex(patch["sha256"], 64)
                and type(patch["size_bytes"]) is int and 0 < patch["size_bytes"] <= 64 * 1024**2,
                "Invalid release patch specification")
        primary_rom_sha = rom["sha256"]

    frozen = manifest["frozen_m4"]
    require(frozen["profile"] == "m4" and valid_hex(frozen["rom_sha256"], 64)
            and frozen["rom_sha256"] != primary_rom_sha
            and type(frozen["rom_used_bytes"]) is int and 0 < frozen["rom_used_bytes"] < linked,
            "Invalid frozen M4 reference")


def validate_header(rom: bytes, game_code: str, revision: int, label: str) -> None:
    actual = rom[0xAC:0xB0]
    require(actual == game_code.encode("ascii"), f"{label} game code: expected {game_code}, got {actual!r}")
    require(len(rom) > 0xBC, f"{label} header is truncated")
    require(rom[0xBC] == revision, f"{label} revision: expected {revision}, got {rom[0xBC]}")


def validate_base_rom(rom: bytes, expected: dict) -> None:
    label = "Retail base ROM"
    size = expected["size_bytes"]
    require(len(rom) == size, f"{label} size: expected {size:,} bytes, got {len(rom):,}")
    validate_header(rom, expected["game_code"], expected["revision"], label)
    actual = hashlib.sha1(rom).hexdigest()
    require(actual == expected["sha1"], f"{label} SHA-1: expected {expected['sha1']}, got {actual}")


def validate_release_rom(rom: bytes, manifest: dict, lang: str = "en") -> None:
    spec = language_spec(manifest, lang)
    expected = spec["target_rom"]
    size = expected["size_bytes"]
    require(len(rom) == size, f"Release ROM size: expected {size:,} bytes, got {len(rom):,}")
    validate_header(rom, expected["game_code"], expected["revision"], "Release ROM")
    actual = hashlib.sha256(rom).hexdigest()
    require(actual == expected["sha256"], f"Release ROM SHA-256: expected {expected['sha256']}, got {actual}")


def git(directory: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "--no-optional-locks", "-C", directory, *args], text=True,
    ).strip()


def pinned_repositories(lock: dict) -> list[tuple[Path, str, str]]:
    engine = lock["base_engine"]
    relative = Path(engine["local_path"])
    require(relative == Path(".local/pokeemerald-expansion"), "Unexpected local engine path in lock")
    engine_path = ROOT / relative
    if not engine_path.is_dir():
        git_dir = Path(git(ROOT, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        shared = git_dir.parent / relative
        if shared.is_dir():
            engine_path = shared
    repositories = [(engine_path, engine["repository"], engine["commit"])]
    for name, directory in DONOR_NAMES.items():
        donor = lock["donors"][name]
        repositories.append((engine_path.parent / directory, donor.get("repository") or donor["repo"],
                             donor["commit"]))
    return repositories


def verify_checkout(path: Path, commit: str) -> None:
    require((path / ".git").exists(), f"Missing pinned checkout at {path}. Run fetch-donors.")
    actual = git(path, "rev-parse", "HEAD")
    require(actual == commit, f"{path}: expected commit {commit}, got {actual}")
    require(not git(path, "status", "--porcelain=v1", "--untracked-files=all"),
            f"{path}: checkout has local changes")


def fetch_donors(lock: dict, *, check_only: bool) -> None:
    for path, repository, commit in pinned_repositories(lock):
        if not check_only and not path.exists() and not path.is_symlink():
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(prefix=f".{path.name}-", dir=path.parent) as temp:
                staged = Path(temp) / "checkout"
                git(Path(temp), "init", "--quiet", str(staged))
                git(staged, "remote", "add", "origin", repository)
                git(staged, "fetch", "--quiet", "--depth=1", "origin", commit)
                git(staged, "checkout", "--quiet", "--detach", commit)
                verify_checkout(staged, commit)
                staged.rename(path)
        verify_checkout(path, commit)
        print(f"Verified {path.name} at {commit}")


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build_command(profile: str, lang: str = "en") -> list[str]:
    command = [sys.executable, "-B", str(ROOT / "tools/gba_build.py"), "build", "--profile", profile, "--clean"]
    if lang != "en":
        command.extend(["--lang", lang, "--strict-l10n"])
    return command


def clean_build(work: Path, manifest: dict, lang: str = "en") -> tuple[Path, dict]:
    language_spec(manifest, lang)
    work.mkdir()
    env = {**os.environ, "HORIZON_GBA_WORK_ROOT": str(work), "PYTHONDONTWRITEBYTECODE": "1"}
    print(f"Starting clean {manifest['profile']} ({lang}) build in {work}", flush=True)
    subprocess.run(
        build_command(manifest["profile"], lang),
        cwd=ROOT, env=env, check=True,
    )
    return verify_build(work, manifest, lang=lang)


def verify_build(work: Path, manifest: dict, lang: str = "en") -> tuple[Path, dict]:
    spec = language_spec(manifest, lang)
    artifacts = work / "artifacts/gba"
    latest = read_json(artifacts / "latest.json")
    bundle = artifacts / latest["path"]
    receipt = read_json(bundle / "receipt.json")
    expected_measured = spec.get("measured", manifest["measured"])
    for key in ("profile", "compiler", "upstream_commit", "donor_commits", "budgets"):
        require(receipt[key] == manifest[key],
                f"{work.name}: build {key} differs from release manifest (measured {receipt[key]!r})")
    require(receipt["measured"] == expected_measured,
            f"{work.name}: build measured differs from release manifest (measured {receipt['measured']!r})")
    expected_hashes = {"rom": spec["target_rom"]["sha256"], "elf": spec["elf_sha256"]}
    hashes = {}
    for kind, filename in BUILD_FILENAMES.items():
        if kind == "elf" and "elf_size_bytes" in spec:
            require((bundle / filename).stat().st_size == spec["elf_size_bytes"], "ELF size mismatch")
        actual = file_sha256(bundle / filename)
        expected = expected_hashes[kind]
        require(receipt["sha256"][filename] == actual == expected,
                f"{work.name}: {kind.upper()} SHA-256 expected {expected}, got {actual}")
        hashes[kind] = actual
    validate_release_rom((bundle / BUILD_FILENAMES["rom"]).read_bytes(), manifest, lang=lang)
    print(f"{work.name} ({lang}): ROM SHA-256 {hashes['rom']}", flush=True)
    print(f"{work.name} ({lang}): ELF SHA-256 {hashes['elf']}", flush=True)
    return bundle, hashes


def write_release(work: Path, out_dir: Path, manifest: dict, verify_reproducible: bool,
                  lang: str = "en") -> None:
    spec = language_spec(manifest, lang)
    rom_filename = spec["rom_filename"]
    first, first_hashes = clean_build(work / "build-a", manifest, lang=lang)
    hashes = [first_hashes]
    if verify_reproducible:
        second, second_hashes = clean_build(work / "build-b", manifest, lang=lang)
        for filename in BUILD_FILENAMES.values():
            require(filecmp.cmp(first / filename, second / filename, shallow=False),
                    f"Clean builds are not byte-identical: {filename}")
        hashes.append(second_hashes)
        print("Both clean builds produced byte-identical ROM and ELF files.")

    out_dir.mkdir(parents=True, exist_ok=True)
    receipt = {**manifest, "lang": lang, "clean_builds": hashes, "verified_reproducible": verify_reproducible}
    with tempfile.TemporaryDirectory(prefix=".release-", dir=out_dir) as temporary:
        stage = Path(temporary)
        shutil.copyfile(first / BUILD_FILENAMES["rom"], stage / rom_filename)
        require(file_sha256(stage / rom_filename) == first_hashes["rom"], "Staged release ROM SHA-256 mismatch")
        (stage / "SHA256SUMS.txt").write_text(f"{first_hashes['rom']}  {rom_filename}\n", encoding="ascii")
        (stage / "release-receipt.json").write_text(json_text(receipt), encoding="utf-8")
        for filename in (rom_filename, "SHA256SUMS.txt", "release-receipt.json"):
            (stage / filename).replace(out_dir / filename)
    print(f"Wrote {manifest['version']} ({lang}) release files to {out_dir}")


def build_release(args: argparse.Namespace, manifest: dict, lock: dict) -> None:
    lang = getattr(args, "lang", "en")
    language_spec(manifest, lang)
    fetch_donors(lock, check_only=True)
    if args.work_root is None:
        with tempfile.TemporaryDirectory(prefix="horizon-release-") as work:
            write_release(Path(work), args.out_dir, manifest, args.verify_reproducible, lang=lang)
    else:
        args.work_root.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="release-", dir=args.work_root.resolve()))
        write_release(work, args.out_dir, manifest, args.verify_reproducible, lang=lang)


def write_artifact(path: Path, data: bytes, *inputs: Path) -> None:
    require(all(path.resolve() != item.resolve() for item in inputs),
            f"Output would overwrite an input: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".release-", dir=path.parent) as temporary:
        staged = Path(temporary) / path.name
        staged.write_bytes(data)
        staged.replace(path)


def patch_or_apply(args: argparse.Namespace, manifest: dict, lock: dict) -> None:
    if __package__:
        from .bps import BpsError, apply_bps, create_bps, inspect_bps
    else:
        from bps import BpsError, apply_bps, create_bps, inspect_bps

    base = args.base_rom.read_bytes()
    if args.allow_custom_base:
        print("Non-official test mode (--allow-custom-base).")
    else:
        validate_base_rom(base, lock["retail_base_rom"])

    lang = getattr(args, "lang", "en")
    spec = language_spec(manifest, lang)
    rom_filename = spec["rom_filename"]
    size_limit = manifest["budgets"]["rom_hardware_max_bytes"]
    if args.command == "patch":
        target_rom = args.target_rom or (DEFAULT_OUT / rom_filename)
        target = target_rom.read_bytes()
        require(len(target) <= size_limit, "Target ROM exceeds the GBA hardware size limit")
        if not args.allow_custom_base:
            validate_release_rom(target, manifest, lang=lang)
        label = "NON-OFFICIAL TEST ONLY" if args.allow_custom_base else f"Official base and target ({lang})"
        metadata = f"Pokemon Horizon World Champion {manifest['version']}\n{label}\n".encode("utf-8")
        started = perf_counter()
        patch = create_bps(base, target, metadata)
        encode_seconds = perf_counter() - started
        expected = hashlib.sha256(target).digest()
        require(hashlib.sha256(apply_bps(base, patch)).digest() == expected,
                "BPS round-trip SHA-256 mismatch")
        if base:
            wrong_base = bytes([base[0] ^ 1]) + base[1:]
            try:
                apply_bps(wrong_base, patch)
            except BpsError as exc:
                require("Source CRC32 mismatch" in str(exc), f"Wrong-base check failed: {exc}")
            else:
                raise ReleaseError("BPS accepted a base ROM with one bit flipped")
        suffix = "-non-official-test.bps" if args.allow_custom_base else ".bps"
        out = args.out or DEFAULT_OUT / rom_filename.replace(".gba", suffix)
        write_artifact(out, patch, args.base_rom, target_rom)
        print(f"Wrote {len(patch):,} bytes to {out} (encoded in {encode_seconds:.3f} s)")
        print(f"Verified reconstructed SHA-256 {expected.hex()}")
        if base:
            print("Confirmed rejection of a one-bit change in the base.")
    else:
        patch = args.patch.read_bytes()
        info = inspect_bps(patch)
        require(info.target_size <= size_limit, "BPS target exceeds the GBA hardware size limit")
        if not args.allow_custom_base:
            require(info.target_size == spec["target_rom"]["size_bytes"],
                    "BPS target size differs from the release ROM size")
        started = perf_counter()
        target = apply_bps(base, patch)
        decode_seconds = perf_counter() - started
        if not args.allow_custom_base:
            validate_release_rom(target, manifest, lang=lang)
        write_artifact(args.out, target, args.base_rom, args.patch)
        print(f"Wrote {len(target):,} bytes to {args.out} (decoded in {decode_seconds:.3f} s)")
        print(f"Reconstructed SHA-256 {hashlib.sha256(target).hexdigest()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    donors = commands.add_parser("fetch-donors", help="fetch and verify the six pinned checkouts")
    donors.add_argument("--check-only", action="store_true", help="verify the checkouts without writing")
    build = commands.add_parser("build", help=f"build and verify the {RELEASE_VERSION} release")
    build.add_argument("--verify-reproducible", action="store_true", help="compare two independent clean builds")
    build.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    build.add_argument("--work-root", type=Path, help="retain clean build receipts and artifacts here")
    patch = commands.add_parser("patch", help="create and test a local BPS patch")
    patch.add_argument("--target-rom", type=Path)
    patch.add_argument("--out", type=Path)
    apply = commands.add_parser("apply", help="apply and verify a local BPS patch")
    apply.add_argument("--patch", type=Path, required=True)
    apply.add_argument("--out", type=Path, required=True)
    for command in (patch, apply):
        command.add_argument("--base-rom", type=Path, required=True)
        command.add_argument("--allow-custom-base", action="store_true",
                             help="non-official test mode for arbitrary input and output ROMs")
    verify = commands.add_parser("verify-manifest", help="verify the release manifest and optionally a ROM")
    verify.add_argument("--rom", type=Path)
    verify_rom = commands.add_parser("verify-rom", help="verify a built release ROM against the pinned manifest")
    verify_rom.add_argument("--rom", type=Path, required=True)
    for command in (build, patch, apply, verify, verify_rom):
        command.add_argument("--lang", choices=SUPPORTED_LANGS, default="en",
                             help="target ROM language (default: en)")
    args = parser.parse_args(argv)
    try:
        manifest, lock = read_json(MANIFEST_PATH), read_json(LOCK_PATH)
        verify_manifest(manifest, lock)
        if args.command == "fetch-donors":
            fetch_donors(lock, check_only=args.check_only)
        elif args.command == "build":
            build_release(args, manifest, lock)
        elif args.command in ("verify-manifest", "verify-rom"):
            if args.rom:
                spec = language_spec(manifest, args.lang)
                validate_release_rom(args.rom.read_bytes(), manifest, lang=args.lang)
                print(f"Verified {manifest['version']} ({args.lang}) ROM {spec['target_rom']['sha256']}")
            if args.command == "verify-manifest":
                print(f"Verified {manifest['version']} manifest against the engine lock.")
        else:
            patch_or_apply(args, manifest, lock)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"GBA release: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
