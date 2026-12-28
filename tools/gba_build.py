#!/usr/bin/env python3
"""Build and audit the pinned Emerald expansion in an isolated source tree."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

if __package__:
    from .gba_release import IWRAM_STATIC_CEILING
    from .ds_to_gba.pilot import convert as convert_johto
    from .ds_to_gba.m3 import convert as convert_m3
    from .ds_to_gba.sinnoh import DONOR_PATHS as SINNOH_DONOR_PATHS
else:
    from gba_release import IWRAM_STATIC_CEILING
    from ds_to_gba.pilot import convert as convert_johto
    from ds_to_gba.m3 import convert as convert_m3
    from ds_to_gba.sinnoh import DONOR_PATHS as SINNOH_DONOR_PATHS

ROOT = Path(__file__).resolve().parents[1]
ROM_NAME = "pokeemerald-release"
STAGING_SENTINEL = ".horizon-staging-dir"
# Extensible language registry (future "ja" can set GAME_LANGUAGE=LANGUAGE_JAPANESE).
LANGUAGE_CONFIG: dict[str, dict[str, object]] = {
    "en": {"cpp_defines": (), "game_language": "LANGUAGE_ENGLISH"},
    "de": {"cpp_defines": ("-DHORIZON_LANG_DE=1",), "game_language": "LANGUAGE_ENGLISH"},
}
SUPPORTED_LANGS = tuple(LANGUAGE_CONFIG)
JOHTO_DONOR_PATHS = (
    "src/data/map_headers.h", "include/constants/maps.h", "include/constants/species.h",
    "files/a/0/6/5", "files/fielddata/mapmatrix/map_matrix",
    "files/fielddata/eventdata/zone_event", "files/fielddata/encountdata/gs_enc_data.json",
)


class BuildError(Exception):
    pass


def capture(cwd: Path, *command: str) -> str:
    return subprocess.check_output(command, cwd=cwd, text=True).strip()


def git(cwd: Path, *args: str) -> str:
    return capture(cwd, "git", "--no-optional-locks", *args)


def private_paths(root: Path, base: dict) -> tuple[Path, Path]:
    upstream = root / base["local_path"]
    if upstream.is_dir():
        return upstream, Path(os.environ.get("HORIZON_GBA_WORK_ROOT", str(upstream.parent)))
    common_git = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    upstream = Path(common_git).parent / base["local_path"]
    return upstream, Path(os.environ.get("HORIZON_GBA_WORK_ROOT", str(upstream.parent)))


def verify_upstream(upstream: Path, commit: str) -> None:
    if not upstream.is_dir() or not (upstream / ".git").exists():
        raise BuildError(f"Missing pinned checkout at {upstream}")
    if git(upstream, "rev-parse", "HEAD") != commit:
        raise BuildError(f"Upstream must be checked out at {commit}: {upstream}")
    dirty = git(upstream, "status", "--porcelain=v1", "--untracked-files=all")
    if dirty:
        raise BuildError(f"Refusing dirty upstream checkout at {upstream}\n{dirty}")


def apply_patches(tree: Path, patches: list[Path]) -> None:
    if not patches:
        raise BuildError("No GBA patches found")

    # Use separate Git metadata so apply sees the staging root, even inside .local.
    with tempfile.TemporaryDirectory(prefix="horizon-patch-git-") as metadata:
        subprocess.run(["git", "init", "-q", "--bare", metadata], check=True)
        command = ["git", "--git-dir", metadata, "--work-tree", str(tree.resolve()), "apply"]
        for patch in patches:
            for mode in ("--numstat", "--check", "--apply"):
                result = subprocess.run([*command, "--verbose", mode, patch.resolve()],
                                        cwd=tree, capture_output=True, text=True)
                if result.returncode or "Skipped patch" in result.stderr:
                    raise BuildError(f"{patch.name} ({mode}): {result.stderr.strip()}")
                if mode == "--numstat" and not result.stdout.strip():
                    raise BuildError(f"{patch.name}: no file changes")


@contextmanager
def build_lock(local: Path):
    with (local / "gba-build.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def build_inputs(root: Path, args: argparse.Namespace) -> dict[Path, Path]:
    source = root / "engine" / "gba"
    groups = [(source / "include", "*.h", Path("include")),
              (source, "*.c", Path("src/horizon"))]
    if args.command == "test":
        groups.append((root / "tests" / "gba_native", "*.c", Path("test/horizon")))
    return {target / file.name: file
            for directory, pattern, target in groups
            for file in sorted(directory.glob(pattern))
            if (args.profile in {"m2b", "m3", "m4", "m5"} or file.stem not in {"horizon_gba_m2b", "test_horizon_m2b"})
            and (args.profile in {"m3", "m4", "m5"} or file.stem not in {
                "horizon_gba_m3", "test_horizon_m3_maps", "test_horizon_m3_hub"})
            and (args.profile in {"m4", "m5"} or file.stem not in {
                "horizon_gba_m4", "horizon_gba_kanto_story", "horizon_gba_trainer_ids", "test_horizon_m4_hoenn",
                "horizon_gba_sinnoh_maps", "horizon_gba_sinnoh_story",
                "test_horizon_m4_johto_maps", "test_horizon_m4_johto", "test_horizon_m4_kanto",
                "test_horizon_m4_sinnoh"})
            and (args.profile == "m5" or file.stem not in {
                "horizon_gba_m5", "horizon_gba_m5_data", "horizon_gba_intro", "test_horizon_m5_world"})}


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def extract_commit(upstream: Path, commit: str, destination: Path, paths: tuple[str, ...] = ()) -> None:
    with tempfile.TemporaryFile() as archive:
        subprocess.run(["git", "--no-optional-locks", "archive", commit, "--", *paths],
                       cwd=upstream, stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as bundle:
            bundle.extractall(destination, filter="data")


def convert_johto_commit(tree: Path, donor: Path, commit: str) -> dict:
    # Read blobs from the locked commit, never from the mutable donor worktree.
    with tempfile.TemporaryDirectory(prefix="horizon-johto-donor-") as work:
        snapshot = Path(work)
        extract_commit(donor, commit, snapshot, JOHTO_DONOR_PATHS)
        return convert_johto(tree, snapshot)


def convert_profile(tree: Path, local: Path, lock: dict, profile: str, root: Path = ROOT,
                    lang: str = "en") -> dict:
    m5 = profile == "m5"
    if m5:
        profile = "m4"
    report = convert_johto_commit(tree, local / "pokeheartgold", lock["donors"]["johto"]["commit"])
    if profile in {"m3", "m4"}:
        with tempfile.TemporaryDirectory(prefix="horizon-m3-donors-") as work:
            stage = Path(work)
            extract_commit(local / "pokefirered", lock["donors"]["kanto"]["commit"], stage / "firered",
                           ("data/layouts/PalletTown/map.bin",
                            "graphics/trainers/front_pics/professor_oak_front_pic.png",
                            "graphics/trainers/palettes/professor_oak.pal"))
            extract_commit(local / "pokeplatinum", lock["donors"]["sinnoh"]["commit"], stage / "platinum", SINNOH_DONOR_PATHS)
            report = {"johto": report, "m3": convert_m3(
                tree, stage / "firered", stage / "platinum", retire_sinnoh_pier=profile == "m4")}
    if profile == "m4":
        if __package__:
            from .ds_to_gba.johto_m4 import convert as convert_johto_m4
            from .ds_to_gba.johto_m4_land import FIELD_MODELS
        else:
            from ds_to_gba.johto_m4 import convert as convert_johto_m4
            from ds_to_gba.johto_m4_land import FIELD_MODELS
        with tempfile.TemporaryDirectory(prefix="horizon-m4-johto-donor-") as work:
            snapshot = Path(work)
            extract_commit(local / "pokeheartgold", lock["donors"]["johto"]["commit"], snapshot, (*JOHTO_DONOR_PATHS, FIELD_MODELS))
            report["m4_johto"] = convert_johto_m4(tree, snapshot)
            (tree / "m4-johto-runtime-receipt.json").write_text(
                json.dumps(report["m4_johto"], indent=2, sort_keys=True) + "\n")
        # Runtime activation is an M4-only pass after the retained Pallet/Johto maps.
        if __package__:
            from .ds_to_gba.kanto_m4 import preflight as preflight_kanto_m4, ledger as kanto_ledger
            from .ds_to_gba.kanto_runtime_maps import convert as convert_kanto_m4
            from .ds_to_gba.frlg_adapter import DONOR_PATHS as KANTO_DONOR_PATHS, DONOR_COMMIT as KANTO_DONOR_COMMIT
            from .ds_to_gba import sinnoh_m4
            from .ds_to_gba import sinnoh_runtime_maps
        else:
            from ds_to_gba.kanto_m4 import preflight as preflight_kanto_m4, ledger as kanto_ledger
            from ds_to_gba.kanto_runtime_maps import convert as convert_kanto_m4
            from ds_to_gba.frlg_adapter import DONOR_PATHS as KANTO_DONOR_PATHS, DONOR_COMMIT as KANTO_DONOR_COMMIT
            from ds_to_gba import sinnoh_m4
            from ds_to_gba import sinnoh_runtime_maps
        if lock["donors"]["kanto"]["commit"] != KANTO_DONOR_COMMIT:
            raise BuildError("Kanto packing adapter requires its reviewed FireRed commit")
        with tempfile.TemporaryDirectory(prefix="horizon-m4-kanto-donor-") as work:
            snapshot = Path(work)
            extract_commit(local / "pokefirered", lock["donors"]["kanto"]["commit"], snapshot, KANTO_DONOR_PATHS)
            report["m4_kanto_preflight"] = preflight_kanto_m4(snapshot, engine=tree)
            (tree / "m4-kanto-preflight-budget.json").write_text(
                json.dumps(report["m4_kanto_preflight"], indent=2, sort_keys=True) + "\n")
            report["m4_kanto"] = convert_kanto_m4(tree, snapshot, kanto_ledger())
        if lock["donors"]["sinnoh"]["commit"] != sinnoh_m4.platinum.DONOR_COMMIT:
            raise BuildError("Sinnoh foundation requires its reviewed Platinum commit")
        with tempfile.TemporaryDirectory(prefix="horizon-m4-sinnoh-audit-") as work:
            snapshot = Path(work)
            extract_commit(local / "pokeplatinum", sinnoh_m4.platinum.DONOR_COMMIT,
                           snapshot, sinnoh_runtime_maps.DONOR_PATHS)
            report["m4_sinnoh_foundation"] = sinnoh_m4.preflight(tree, snapshot)
            (tree / "m4-sinnoh-foundation-budget.json").write_text(
                json.dumps(report["m4_sinnoh_foundation"], indent=2, sort_keys=True) + "\n")
            # Kanto has already repacked its staged Pallet bank. Sinnoh's native
            # village assemblies must read the locked original FireRed pixels.
            extract_commit(local / "pokefirered", KANTO_DONOR_COMMIT,
                           snapshot / "firered", KANTO_DONOR_PATHS)
            report["m4_sinnoh_runtime"] = sinnoh_runtime_maps.convert(tree, snapshot, snapshot / "firered")
        sinnoh_m4.register_defog(tree)
        sinnoh_runtime_maps.sinnoh_campaign.register_keys(tree)
    if m5:
        if __package__:
            from . import gba_gen_m5
            from .ds_to_gba import world_championship_m5
        else:
            import gba_gen_m5
            from ds_to_gba import world_championship_m5
        gba_gen_m5.emit_world_trainers_party(tree, root)
        with tempfile.TemporaryDirectory(prefix="horizon-m5-platinum-donor-") as work:
            snapshot = Path(work)
            extract_commit(local / "pokeplatinum", lock["donors"]["sinnoh"]["commit"],
                           snapshot, world_championship_m5.DONOR_PATHS)
            report["m5_world"] = world_championship_m5.convert(tree, snapshot, lang=lang)
    return report


def prepare_tree(tree: Path, upstream: Path, commit: str, patches: list[Path],
                 inputs: dict[Path, Path]) -> None:
    extract_commit(upstream, commit, tree)
    # Upstream's make rules recognize .histignore for exported source trees.
    (tree / ".histignore").touch()
    for relative, source in inputs.items():
        target = tree / relative
        if target.exists() or target.is_symlink():
            raise BuildError(f"Overlay would overwrite an upstream file: {relative}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    apply_patches(tree, patches)


def arm_tool(tool: str) -> str:
    tool = f"arm-none-eabi-{tool}"
    sdk = os.environ.get("DEVKITARM")
    if sdk and (candidate := Path(sdk) / "bin" / tool).is_file():
        return str(candidate.resolve())
    return tool


def read_nm(cwd: Path, file: Path) -> dict[str, list[int]]:
    output = capture(cwd, arm_tool("nm"), "--defined-only", "--format=posix", "--print-size", str(file))
    return {name: [int(value, 16) for value in values[:2]]
            for name, _kind, *values in map(str.split, output.splitlines())
            if values}


def compile_size_probe(tree: Path) -> dict[str, int]:
    structures = {
        "save_block1_bytes": "struct SaveBlock1",
        "save_block2_bytes": "struct SaveBlock2",
        "save_block3_bytes": "struct SaveBlock3",
        "pokemon_storage_bytes": "struct PokemonStorage",
        "box_pokemon_bytes": "struct BoxPokemon",
        "save_block1_aslr_bytes": "struct SaveBlock1ASLR",
        "save_block2_aslr_bytes": "struct SaveBlock2ASLR",
        "pokemon_storage_aslr_bytes": "struct PokemonStorageASLR",
    }
    source = ('#include "global.h"\n#include "load_save.h"\n#include "pokemon_storage_system.h"\n'
              '#include "horizon_gba_save.h"\n'
              + "".join(f"char {name}[sizeof({struct})];\n" for name, struct in structures.items())
              + "char hzsv_v3_bytes[sizeof(((struct SaveBlock1 *)0)->horizonSave)];\n"
              + "char hzsv_v3_trainer_defeat_bits[HORIZON_SAVE_TOTAL_TRAINER_SLOTS];\n")
    with tempfile.TemporaryDirectory(prefix="horizon-size-") as work:
        output = Path(work) / "sizes.o"
        subprocess.run([arm_tool("gcc"), "-mthumb", "-mabi=apcs-gnu", "-march=armv4t",
                        "-DMODERN=1", "-DTESTING=0", "-DRELEASE", "-DEMERALD",
                        "-std=gnu17", "-iquote", "include", "-x", "c", "-c", "-o", output, "-"],
                       input=source, text=True, cwd=tree, check=True)
        return {name: values[1] for name, values in read_nm(tree, output).items()}


def audit(tree: Path, budgets: dict) -> dict:
    symbols = read_nm(tree, tree / f"{ROM_NAME}.elf")
    map_text = (tree / f"{ROM_NAME}.map").read_text()
    sizes = compile_size_probe(tree)
    size_symbols = {
        "gSaveblock1": "save_block1_aslr_bytes",
        "gSaveblock2": "save_block2_aslr_bytes",
        "gSaveblock3": "save_block3_bytes",
        "gPokemonStorage": "pokemon_storage_aslr_bytes",
    }
    for symbol, size in size_symbols.items():
        if symbols[symbol][1] != sizes[size]:
            raise BuildError(f"ELF size for {symbol} disagrees with compiler size probe")

    rom_start = 0x08000000
    rom_bytes = symbols["__rom_end"][0] - rom_start
    rom_file_bytes = (tree / f"{ROM_NAME}.gba").stat().st_size
    map_rom_end = re.search(r"^\s*(0x[0-9a-fA-F]+)\s+__rom_end\s*=", map_text, re.MULTILINE)
    if not map_rom_end or int(map_rom_end[1], 16) - rom_start != rom_bytes:
        raise BuildError("ELF and linker map disagree on the ROM end")
    if not 0 < rom_bytes <= budgets["rom_hardware_max_bytes"]:
        raise BuildError(f"Invalid linked ROM size: {rom_bytes} bytes")
    expected_padded_size = 1 << (rom_bytes - 1).bit_length()
    if rom_file_bytes != expected_padded_size:
        raise BuildError(f"Unexpected ROM file size {rom_file_bytes} for {rom_bytes} linked bytes")

    measured = {name: value for name, value in sizes.items() if "_aslr_" not in name}
    measured["rom_used_bytes"] = rom_bytes
    measured["rom_file_bytes"] = rom_file_bytes
    for ram, origin, capacity in [("ewram", 0x02000000, 256 * 1024),
                                  ("iwram", 0x03000000, IWRAM_STATIC_CEILING)]:
        map_sections = re.findall(
            rf"^\.{ram}(?:\.\w+)?\s+(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)",
            map_text, re.MULTILINE,
        )
        if not map_sections:
            raise BuildError(f"Missing {ram.upper()} sections from the linker map")
        used = max(int(address, 16) + int(size, 16) for address, size in map_sections) - origin
        if not 0 < used <= capacity:
            raise BuildError(f"Invalid {ram.upper()} usage: {used} bytes (static limit {capacity})")
        measured[f"{ram}_used_bytes"] = used

    ceilings = {
        "rom_used_bytes": min(budgets["rom_ci_ceiling_bytes"],
                              budgets["rom_hardware_max_bytes"] - budgets["rom_reserve_bytes"]),
        **{f"{name}_bytes": budgets[f"{name}_ceiling_bytes"]
           for name in ("save_block1", "save_block2", "save_block3", "pokemon_storage")},
    }
    for key, ceiling in ceilings.items():
        if not 0 < measured[key] <= ceiling:
            raise BuildError(f"{key}: {measured[key]} exceeds the {ceiling}-byte budget")
    for key, expected in (("box_pokemon_bytes", 80),
                          ("hzsv_v3_bytes", budgets["hzsv_v3_bytes"]),
                          ("hzsv_v3_trainer_defeat_bits", budgets["hzsv_v3_trainer_defeat_bits"])):
        if measured[key] != expected:
            raise BuildError(f"{key}: expected {expected}, measured {measured[key]}")

    headroom = budgets["save_block1_ceiling_bytes"] - sizes["save_block1_bytes"]
    if headroom < budgets["save_block1_min_headroom_after_hzsv_bytes"]:
        raise BuildError(f"SaveBlock1 headroom after HZSV is only {headroom} bytes")
    measured["save_block1_headroom_after_hzsv_bytes"] = headroom
    return measured


def publish(tree: Path, local: Path, manifest: dict, budgets: dict) -> None:
    measured = audit(tree, budgets)
    artifacts = local / "artifacts" / "gba"
    builds = artifacts / "builds"
    builds.mkdir(parents=True, exist_ok=True)
    build_id = uuid.uuid4().hex
    destination = builds / build_id
    names = [f"{ROM_NAME}.{suffix}" for suffix in ("gba", "elf", "map")]
    receipt = {
        **manifest,
        "measured": measured,
        "budgets": budgets,
        "sha256": {name: digest(tree / name) for name in names},
    }
    with tempfile.TemporaryDirectory(prefix="publish-", dir=artifacts) as temporary:
        stage = Path(temporary) / "build"
        stage.mkdir()
        for name, expected in receipt["sha256"].items():
            artifact = stage / name
            shutil.copyfile(tree / name, artifact)
            if digest(artifact) != expected:
                raise BuildError(f"Staged artifact checksum mismatch: {name}")
        receipt_text = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        (stage / "receipt.json").write_text(receipt_text)
        if (stage / "receipt.json").read_text() != receipt_text:
            raise BuildError("Staged receipt verification failed")

        latest = Path(temporary) / "latest.json"
        latest.write_text(json.dumps({
            "build_id": build_id,
            "path": destination.relative_to(artifacts).as_posix(),
        }) + "\n")
        os.replace(stage, destination)
        os.replace(latest, artifacts / "latest.json")
    print(f"Audited {measured['rom_used_bytes']:,} ROM bytes and wrote artifacts to {destination}")


def l10n_inputs(root: Path, lang: str) -> dict[str, str]:
    """Hash tools/l10n_*.py and l10n/<lang>/** for deterministic build fingerprints."""
    hashes: dict[str, str] = {}
    for tool in sorted((root / "tools").glob("l10n_*.py")):
        hashes[tool.relative_to(root).as_posix()] = digest(tool)
    if lang == "en":
        de_species = root / "l10n" / "de" / "species.json"
        if de_species.is_file():
            hashes[de_species.relative_to(root).as_posix()] = digest(de_species)
    lang_dir = root / "l10n" / lang
    if lang != "en" and lang_dir.is_dir():
        for path in sorted(lang_dir.rglob("*")):
            if path.is_file():
                hashes[path.relative_to(root).as_posix()] = digest(path)
    return hashes


def apply_lang_overlay(tree: Path, root: Path, lang: str, *, strict: bool = False) -> dict | None:
    if lang == "en":
        return None
    if __package__:
        from . import l10n_apply
    else:
        import l10n_apply
    return l10n_apply.apply_localization(tree, lang, l10n_root=root / "l10n", strict=strict)


def verify_lang_strict(tree: Path, root: Path, lang: str) -> None:
    if lang == "en":
        return
    if __package__:
        from . import l10n_apply
    else:
        import l10n_apply
    receipt_path = tree / "l10n-apply-receipt.json"
    if not receipt_path.is_file():
        raise BuildError(f"Strict l10n check failed: missing {receipt_path.name} in cached tree")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if not receipt.get("strict"):
        raise BuildError("Strict l10n check failed: cached tree was prepared without --strict-l10n")
    l10n_apply.verify_strict_coverage(tree, lang, l10n_root=root / "l10n")


def validate_prepare_target(
    target: Path,
    *,
    root: Path,
    local: Path,
    upstream: Path,
    force: bool,
) -> None:
    """Guard `prepare --force` against deleting repo/system/non-staging directories."""
    if target.is_symlink():
        raise BuildError(f"Refusing symlinked prepare output: {target}")
    resolved = target.resolve()
    root_res = root.resolve()
    local_res = local.resolve()
    upstream_res = upstream.resolve()
    home_res = Path.home().resolve()
    tmp_res = Path(tempfile.gettempdir()).resolve()

    protected_roots = {Path("/"), home_res, tmp_res, root_res, local_res, upstream_res}
    for repo in ("pokeheartgold", "pokefirered", "pokeplatinum"):
        protected_roots.add((local_res / repo).resolve())

    if (
        resolved in protected_roots
        or root_res.is_relative_to(resolved)
        or local_res.is_relative_to(resolved)
        or upstream_res.is_relative_to(resolved)
        or resolved.is_relative_to(upstream_res)
        or (resolved / ".git").exists()
    ):
        raise BuildError(f"Refusing protected prepare output directory: {target} ({resolved})")

    if target.exists():
        if not force:
            raise BuildError(f"Prepare output already exists: {target} (pass --force to replace)")
        if not target.is_dir():
            raise BuildError(f"Prepare output exists and is not a directory: {target}")
        has_sentinel = (resolved / STAGING_SENTINEL).is_file()
        is_empty = not any(resolved.iterdir())
        if not has_sentinel and not is_empty:
            raise BuildError(
                f"Refusing prepare --force on non-staging directory without {STAGING_SENTINEL}: {target}"
            )


def run_make(tree: Path, args: argparse.Namespace) -> None:
    lang = getattr(args, "lang", "en")
    game_language = str(LANGUAGE_CONFIG[lang]["game_language"])
    jobs = len(os.sched_getaffinity(0))
    cpp = "CPP=arm-none-eabi-cpp -DHORIZON_GBA_NATIVE=1"
    if args.profile in {"m4", "m5"}:
        cpp += (" -DHORIZON_M4_HOENN=1 -DHORIZON_M4_JOHTO_MAPS=1 -DHORIZON_M4_KANTO_MAPS=1"
                " -DHORIZON_M4_SINNOH_FOUNDATION=1")
    if args.profile == "m5":
        cpp += f" -DHORIZON_M5_WORLD=1 -DGAME_LANGUAGE={game_language}"
    elif game_language != "LANGUAGE_ENGLISH":
        cpp += f" -DGAME_LANGUAGE={game_language}"
    for define in LANGUAGE_CONFIG[lang]["cpp_defines"]:
        cpp += f" {define}"
    command = ["make", f"-j{jobs}", "release" if args.command == "build" else "check",
               f"GAME_LANGUAGE={game_language}", cpp]
    if args.command == "test" and args.filter:
        command.append(f"TESTS={args.filter}")
    env = os.environ.copy()
    for key in ("MAKEFLAGS", "MFLAGS", "MAKEOVERRIDES"):
        env.pop(key, None)
    subprocess.run(command, cwd=tree, env=env, check=True)


def build(root: Path, args: argparse.Namespace) -> None:
    args.profile = getattr(args, "profile", "m2a")
    args.lang = getattr(args, "lang", "en")
    args.strict_l10n = getattr(args, "strict_l10n", False)
    if args.lang not in LANGUAGE_CONFIG:
        raise BuildError(f"Unsupported language {args.lang!r} (expected one of {', '.join(SUPPORTED_LANGS)})")
    m4_or_later = args.profile in {"m4", "m5"}
    m3_or_later = args.profile == "m3" or m4_or_later
    has_donors = args.profile == "m2b" or m3_or_later
    lock = json.loads((root / "config" / "gba-engine.lock.json").read_text())
    commit = lock["base_engine"]["commit"]
    upstream, local = private_paths(root, lock["base_engine"])
    patches = sorted((root / "patches" / "gba").glob("*.patch"))
    if os.environ.get("HORIZON_GBA_WORK_ROOT"):
        local.mkdir(parents=True, exist_ok=True)
        for repo in ("pokeheartgold", "pokefirered", "pokeplatinum"):
            link = local / repo
            if not link.exists():
                link.symlink_to(upstream.parent / repo, target_is_directory=True)
    if not local.is_dir():
        raise BuildError(f"Missing private setup at {local}")

    if args.check_patches:
        verify_upstream(upstream, commit)
        with tempfile.TemporaryDirectory(prefix="gba-patch-check-", dir=local) as isolated:
            prepare_tree(Path(isolated), upstream, commit, patches,
                         build_inputs(root, argparse.Namespace(profile="m5", command="build")))
        print(f"Checked {len(patches)} ordered patches against {commit}")
        return

    if args.profile != "m5":
        patches = [patch for patch in patches if patch.name != "11_world_championship_m5.patch"]
    if not m4_or_later:
        patches = [patch for patch in patches if patch.name not in {
            "08_hoenn_m4_full.patch", "09_m4_trainer_slots.patch", "10_kanto_m4_runtime.patch"}]
    if not m3_or_later:
        patches = [patch for patch in patches if patch.name != "07_four_region_m3_hub.patch"]
    if args.profile == "m2a":
        patches = [patch for patch in patches if patch.name != "06_johto_m2b_alpha.patch"]
    donor = local / "pokeheartgold"
    with build_lock(local):
        verify_upstream(upstream, commit)
        if has_donors:
            verify_upstream(donor, lock["donors"]["johto"]["commit"])
        if m3_or_later:
            for region, repo in (("kanto", "pokefirered"), ("sinnoh", "pokeplatinum")):
                verify_upstream(local / repo, lock["donors"][region]["commit"])
        inputs = build_inputs(root, args)
        for name in ("horizon_gba_save.h", "horizon_gba_world.h"):
            if Path("include") / name not in inputs:
                raise BuildError(f"Missing M1.1 dependency engine/gba/include/{name}")
        manifest = {
            "profile": args.profile,
            "lang": args.lang,
            "strict_l10n": bool(args.strict_l10n),
            "upstream_commit": commit,
            "runner_sha256": digest(Path(__file__)),
            "compiler": capture(root, arm_tool("gcc"), "--version").splitlines()[0],
            "patches": {patch.name: digest(patch) for patch in patches},
            "overlay": {str(dest): digest(src) for dest, src in inputs.items()},
            "l10n": l10n_inputs(root, args.lang),
        }
        if has_donors:
            manifest["donor_commits"] = {r: d["commit"] for r, d in lock["donors"].items()} if m3_or_later else {}
            manifest["donor_commit"] = lock["donors"]["johto"]["commit"]
            manifest["converter"] = {p.name: digest(p) for p in sorted((root / "tools/ds_to_gba").iterdir())
                                     if p.suffix in {".py", ".inc", ".json"}
                                     and (args.profile == "m5" or p.stem != "world_championship_m5")
                                     and (m4_or_later or p.name != "sinnoh_runtime_maps.py")}
        if args.profile == "m5":
            if __package__:
                from . import gba_gen_m5
            else:
                import gba_gen_m5
            world, hoenn = gba_gen_m5.read_data(root)
            if (root / gba_gen_m5.OUTPUT).read_bytes() != gba_gen_m5.render(world, hoenn).encode("utf-8"):
                raise BuildError("Run tools/gba_gen_m5.py to regenerate the M5 trainer header")
            manifest["m5_data"] = {str(path): digest(root / path) for path in
                                   (gba_gen_m5.WORLD, gba_gen_m5.HOENN, gba_gen_m5.CAMPAIGN,
                                    Path("tools/gba_gen_m5.py"))}
        if args.command == "prepare":
            target = Path(args.output)
            validate_prepare_target(target, root=root, local=local, upstream=upstream, force=args.force)
            if target.exists():
                shutil.rmtree(target)
            target.mkdir(parents=True)
            (target / STAGING_SENTINEL).write_text("pokemon-horizon-staging\n", encoding="utf-8")
            prepare_tree(target, upstream, commit, patches, inputs)
            if has_donors:
                manifest["conversion"] = convert_profile(target, local, lock, args.profile, root, lang=args.lang)
            if args.lang != "en":
                manifest["l10n_apply"] = apply_lang_overlay(target, root, args.lang, strict=args.strict_l10n)
            (target / "horizon-prepare-manifest.json").write_text(
                json.dumps(manifest, indent=2, sort_keys=True) + "\n"
            )
            print(f"Prepared {args.profile} ({args.lang}) source tree in {target}")
            return
        if args.command == "build" and args.reuse:
            cache = local / f"gba-build-cache-{args.lang}"
            if cache.is_symlink():
                raise BuildError(f"Refusing symlinked build cache: {cache}")
            stamp = cache / "inputs.json"
            fingerprint = json.dumps(manifest, sort_keys=True)
            try:
                if not stamp.is_file() or stamp.read_text() != fingerprint:
                    if cache.exists():
                        shutil.rmtree(cache)
                    cache.mkdir()
                    prepare_tree(cache / "source", upstream, commit, patches, inputs)
                    if has_donors:
                        convert_profile(cache / "source", local, lock, args.profile, root, lang=args.lang)
                    if args.lang != "en":
                        apply_lang_overlay(cache / "source", root, args.lang, strict=args.strict_l10n)
                    stamp.write_text(fingerprint)
                elif args.lang != "en" and args.strict_l10n:
                    # Independently enforce strict coverage even on cache hits.
                    verify_lang_strict(cache / "source", root, args.lang)
                if has_donors:
                    manifest["conversion"] = json.loads((cache / "source/johto-conversion-budget.json").read_text())
                    if m3_or_later:
                        manifest["m3_conversion"] = json.loads((cache / "source/m3-conversion-budget.json").read_text())
                    if m4_or_later:
                        manifest["conversion"]["m4_johto"] = json.loads(
                            (cache / "source/m4-johto-runtime-receipt.json").read_text())
                        manifest["conversion"]["m4_kanto_preflight"] = json.loads((cache / "source/m4-kanto-preflight-budget.json").read_text())
                        manifest["conversion"]["m4_kanto"] = json.loads((cache / "source/m4-kanto-runtime-budget.json").read_text())
                        manifest["conversion"]["m4_sinnoh_foundation"] = json.loads(
                            (cache / "source/m4-sinnoh-foundation-budget.json").read_text())
                        manifest["conversion"]["m4_sinnoh_runtime"] = json.loads(
                            (cache / "source/m4-sinnoh-runtime-budget.json").read_text())
                    if args.profile == "m5":
                        manifest["conversion"]["m5_world"] = json.loads(
                            (cache / "source/m5-world-championship-receipt.json").read_text())
                if args.lang != "en" and (cache / "source/l10n-apply-receipt.json").is_file():
                    manifest["l10n_apply"] = json.loads((cache / "source/l10n-apply-receipt.json").read_text())
                run_make(cache / "source", args)
                publish(cache / "source", local, manifest, lock["budgets"])
            except BaseException:
                shutil.rmtree(cache, ignore_errors=True)
                raise
        else:
            with tempfile.TemporaryDirectory(prefix=f"gba-build-{args.lang}-", dir=local) as isolated:
                tree = Path(isolated)
                prepare_tree(tree, upstream, commit, patches, inputs)
                if has_donors:
                    manifest["conversion"] = convert_profile(tree, local, lock, args.profile, root, lang=args.lang)
                if args.lang != "en":
                    manifest["l10n_apply"] = apply_lang_overlay(tree, root, args.lang, strict=args.strict_l10n)
                run_make(tree, args)
                if args.command == "build":
                    publish(tree, local, manifest, lock["budgets"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-patches", action="store_true", help="verify the pin and patch applicability")
    commands = parser.add_subparsers(dest="command")
    release = commands.add_parser("build", help="build and audit a release ROM")
    mode = release.add_mutually_exclusive_group()
    mode.add_argument("--clean", action="store_true", help="start in a clean tree (the default)")
    mode.add_argument("--reuse", action="store_true", help="reuse build products for identical inputs")
    prep = commands.add_parser("prepare", help="stage and convert a source tree without compiling")
    prep.add_argument("-o", "--output", required=True, help="destination directory for the prepared source tree")
    prep.add_argument("--force", action="store_true", help="replace an existing output directory")
    tests = commands.add_parser("test", help="run native mGBA tests")
    tests.add_argument("--filter", metavar="PREFIX", help="run test names beginning with PREFIX")
    for command in (release, prep):
        command.add_argument("--lang", choices=SUPPORTED_LANGS, default="en",
                             help="target ROM language (default: en)")
        command.add_argument("--strict-l10n", action="store_true",
                             help="fail build if any active extracted key is missing from l10n/<lang>/")
    for command in (release, prep, tests):
        command.add_argument("--profile", choices=("m2a", "m2b", "m3", "m4", "m5"), default="m2a")
    args = parser.parse_args()
    if args.check_patches == (args.command is not None):
        parser.error("choose --check-patches, build, prepare, or test")
    if args.command == "test" and args.filter is not None:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _./+-]{0,252}", args.filter):
            parser.error("--filter requires a plain-text test name prefix")

    try:
        build(ROOT, args)
    except (BuildError, OSError, subprocess.CalledProcessError, KeyError, ValueError) as exc:
        print(f"GBA build: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
