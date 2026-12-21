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
RELEASE_VERSION = "beta-3.1.0"
MANIFEST_PATH = ROOT / f"config/release-{RELEASE_VERSION}.json"
DEFAULT_OUT = ROOT / "dist" / RELEASE_VERSION
RELEASE_STEM = f"pokemon-horizon-world-champion-{RELEASE_VERSION}"
ROM_FILENAME = f"{RELEASE_STEM}.gba"
HOSTED_PATCH = f"docs/patches/{RELEASE_STEM}.hzmp"
BUILD_FILENAMES = {"rom": "pokeemerald-release.gba", "elf": "pokeemerald-release.elf"}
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


def verify_manifest(manifest: dict, lock: dict) -> None:
    require(type(manifest["schema_version"]) is int and manifest["schema_version"] == 1
            and manifest["version"] == RELEASE_VERSION and manifest["profile"] == "m5",
            "Unsupported release manifest schema, version or profile")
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
    rom = manifest["rom"]
    require(rom["filename"] == ROM_FILENAME and rom["game_code"] == base["game_code"]
            and type(rom["revision"]) is int and rom["revision"] == base["revision"],
            "Invalid release ROM filename or header specification")
    for artifact in ("rom", "elf"):
        require(valid_hex(manifest[artifact]["sha256"], 64), f"Invalid {artifact.upper()} SHA-256")

    patch = manifest["patch"]
    require(patch["filename"] == Path(HOSTED_PATCH).name and valid_hex(patch["sha256"], 64)
            and type(patch["size_bytes"]) is int and 0 < patch["size_bytes"] <= 64 * 1024**2,
            "Invalid release patch specification")
    image = manifest["docker_image"]
    require(image["tag"] == "horizon-release:v1.1.0"
            and re.fullmatch(r"sha256:[0-9a-f]{64}", image["id"]), "Invalid Docker image pin")

    budgets, measured, ram = manifest["budgets"], manifest["measured"], manifest["ram_budgets"]
    require(budgets == lock["budgets"], "Release budgets differ from lock")
    require(ram == {"ewram_ceiling_bytes": 256 * 1024, "iwram_ceiling_bytes": 32 * 1024},
            "Release RAM budgets differ from GBA hardware limits")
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
    frozen = manifest["frozen_m4"]
    require(frozen["profile"] == "m4" and valid_hex(frozen["rom_sha256"], 64)
            and frozen["rom_sha256"] != rom["sha256"]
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


def validate_release_rom(rom: bytes, manifest: dict) -> None:
    expected = manifest["rom"]
    size = manifest["measured"]["rom_file_bytes"]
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


def clean_build(work: Path, manifest: dict) -> tuple[Path, dict]:
    work.mkdir()
    env = {**os.environ, "HORIZON_GBA_WORK_ROOT": str(work), "PYTHONDONTWRITEBYTECODE": "1"}
    print(f"Starting clean {manifest['profile']} build in {work}", flush=True)
    subprocess.run(
        [sys.executable, "-B", ROOT / "tools/gba_build.py", "build", "--profile", manifest["profile"], "--clean"],
        cwd=ROOT, env=env, check=True,
    )
    return verify_build(work, manifest)


def verify_build(work: Path, manifest: dict) -> tuple[Path, dict]:
    artifacts = work / "artifacts/gba"
    latest = read_json(artifacts / "latest.json")
    bundle = artifacts / latest["path"]
    receipt = read_json(bundle / "receipt.json")
    for key in ("profile", "compiler", "upstream_commit", "donor_commits", "budgets", "measured"):
        require(receipt[key] == manifest[key],
                f"{work.name}: build {key} differs from release manifest (measured {receipt[key]!r})")
    hashes = {}
    for kind, filename in BUILD_FILENAMES.items():
        actual = file_sha256(bundle / filename)
        expected = manifest[kind]["sha256"]
        require(receipt["sha256"][filename] == actual == expected,
                f"{work.name}: {kind.upper()} SHA-256 expected {expected}, got {actual}")
        hashes[kind] = actual
    validate_release_rom((bundle / BUILD_FILENAMES["rom"]).read_bytes(), manifest)
    print(f"{work.name}: ROM SHA-256 {hashes['rom']}", flush=True)
    print(f"{work.name}: ELF SHA-256 {hashes['elf']}", flush=True)
    return bundle, hashes


def write_release(work: Path, out_dir: Path, manifest: dict, verify_reproducible: bool) -> None:
    first, first_hashes = clean_build(work / "build-a", manifest)
    hashes = [first_hashes]
    if verify_reproducible:
        second, second_hashes = clean_build(work / "build-b", manifest)
        for filename in BUILD_FILENAMES.values():
            require(filecmp.cmp(first / filename, second / filename, shallow=False),
                    f"Clean builds are not byte-identical: {filename}")
        hashes.append(second_hashes)
        print("Both clean builds produced byte-identical ROM and ELF files.")

    out_dir.mkdir(parents=True, exist_ok=True)
    receipt = {**manifest, "clean_builds": hashes, "verified_reproducible": verify_reproducible}
    with tempfile.TemporaryDirectory(prefix=".release-", dir=out_dir) as temporary:
        stage = Path(temporary)
        shutil.copyfile(first / BUILD_FILENAMES["rom"], stage / ROM_FILENAME)
        require(file_sha256(stage / ROM_FILENAME) == first_hashes["rom"], "Staged release ROM SHA-256 mismatch")
        (stage / "SHA256SUMS.txt").write_text(f"{first_hashes['rom']}  {ROM_FILENAME}\n", encoding="ascii")
        (stage / "release-receipt.json").write_text(json_text(receipt), encoding="utf-8")
        for filename in (ROM_FILENAME, "SHA256SUMS.txt", "release-receipt.json"):
            (stage / filename).replace(out_dir / filename)
    print(f"Wrote {manifest['version']} release files to {out_dir}")


def build_release(args: argparse.Namespace, manifest: dict, lock: dict) -> None:
    fetch_donors(lock, check_only=True)
    if args.work_root is None:
        with tempfile.TemporaryDirectory(prefix="horizon-release-") as work:
            write_release(Path(work), args.out_dir, manifest, args.verify_reproducible)
    else:
        args.work_root.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="release-", dir=args.work_root.resolve()))
        write_release(work, args.out_dir, manifest, args.verify_reproducible)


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

    size_limit = manifest["budgets"]["rom_hardware_max_bytes"]
    if args.command == "patch":
        target = args.target_rom.read_bytes()
        require(len(target) <= size_limit, "Target ROM exceeds the GBA hardware size limit")
        if not args.allow_custom_base:
            validate_release_rom(target, manifest)
        label = "NON-OFFICIAL TEST ONLY" if args.allow_custom_base else "Official base and target"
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
        out = args.out or DEFAULT_OUT / ROM_FILENAME.replace(".gba", suffix)
        write_artifact(out, patch, args.base_rom, args.target_rom)
        print(f"Wrote {len(patch):,} bytes to {out} (encoded in {encode_seconds:.3f} s)")
        print(f"Verified reconstructed SHA-256 {expected.hex()}")
        if base:
            print("Confirmed rejection of a one-bit change in the base.")
    else:
        patch = args.patch.read_bytes()
        info = inspect_bps(patch)
        require(info.target_size <= size_limit, "BPS target exceeds the GBA hardware size limit")
        if not args.allow_custom_base:
            require(info.target_size == manifest["measured"]["rom_file_bytes"],
                    "BPS target size differs from the release ROM size")
        started = perf_counter()
        target = apply_bps(base, patch)
        decode_seconds = perf_counter() - started
        if not args.allow_custom_base:
            validate_release_rom(target, manifest)
        write_artifact(args.out, target, args.base_rom, args.patch)
        print(f"Wrote {len(target):,} bytes to {args.out} (decoded in {decode_seconds:.3f} s)")
        print(f"Reconstructed SHA-256 {hashlib.sha256(target).hexdigest()}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    donors = commands.add_parser("fetch-donors", help="fetch and verify the six pinned checkouts")
    donors.add_argument("--check-only", action="store_true", help="verify the checkouts without writing")
    build = commands.add_parser("build", help=f"build and verify the {RELEASE_VERSION} release")
    build.add_argument("--verify-reproducible", action="store_true", help="compare two independent clean builds")
    build.add_argument("--out-dir", type=Path, default=DEFAULT_OUT)
    build.add_argument("--work-root", type=Path, help="retain clean build receipts and artifacts here")
    patch = commands.add_parser("patch", help="create and test a local BPS patch")
    patch.add_argument("--target-rom", type=Path, default=DEFAULT_OUT / ROM_FILENAME)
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
    args = parser.parse_args()
    try:
        manifest, lock = read_json(MANIFEST_PATH), read_json(LOCK_PATH)
        verify_manifest(manifest, lock)
        if args.command == "fetch-donors":
            fetch_donors(lock, check_only=args.check_only)
        elif args.command == "build":
            build_release(args, manifest, lock)
        elif args.command == "verify-manifest":
            if args.rom:
                validate_release_rom(args.rom.read_bytes(), manifest)
                print(f"Verified {RELEASE_VERSION} ROM {manifest['rom']['sha256']}")
            print(f"Verified {manifest['version']} manifest against the engine lock.")
        else:
            patch_or_apply(args, manifest, lock)
    except (ValueError, KeyError, TypeError, OSError, subprocess.CalledProcessError) as exc:
        print(f"GBA release: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
