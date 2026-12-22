#!/usr/bin/env python3
"""Validate retail dumps and create, inspect, or apply a Horizon HZMP1 patch."""

from __future__ import annotations

import argparse
import hashlib
import os
import stat
import sys
import time
from pathlib import Path

if __package__:
    from . import gba_release, hzmp
else:
    import gba_release
    import hzmp

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / "config" / "multirom-inputs.json"
LOCK_PATH = ROOT / "config" / "gba-engine.lock.json"
SLOTS = {
    "emerald": ("gba", "BPEE", 16 << 20),
    "firered": ("gba", "BPRE", 16 << 20),
    "heartgold": ("nds", "IPKE", 128 << 20),
    "platinum": ("nds", "CPUE", 128 << 20),
}
SLOT_FIELDS = ("id", "platform", "game_code", "revision")
RETAIL_SOURCE_FIELDS = SLOT_FIELDS + ("size_bytes", "sha1")


def read_pins(manifest: dict) -> list[dict]:
    if not isinstance(manifest, dict) or manifest.keys() != {
        "release_version", "target_rom_sha256", "target_rom_size_bytes", "sources",
    }:
        raise hzmp.HzmpError("Invalid multi-ROM pin manifest fields")
    if (not isinstance(manifest["release_version"], str) or not manifest["release_version"]
            or not hzmp.valid_hex(manifest["target_rom_sha256"], 64)
            or type(manifest["target_rom_size_bytes"]) is not int
            or not 1 <= manifest["target_rom_size_bytes"] <= hzmp.MAX_TARGET_BYTES):
        raise hzmp.HzmpError("Invalid multi-ROM release version or target pin")
    sources = manifest["sources"]
    if not isinstance(sources, list) or len(sources) != len(SLOTS):
        raise hzmp.HzmpError("Expected exactly four multi-ROM input slots")
    for slot, pin in zip(SLOTS, sources):
        hzmp.validate_source_pin(pin)
        platform, game_code, _ = SLOTS[slot]
        if (pin["id"], pin["platform"], pin["game_code"], pin["revision"]) != (slot, platform, game_code, 0):
            raise hzmp.HzmpError(f"Invalid multi-ROM input pin for {slot}")
        if pin["size_bytes"] <= hzmp.HEADER_OFFSETS[platform][1]:
            raise hzmp.HzmpError(f"{slot}: pinned size is too small for the cartridge header")
    return sources


def verify_pins(manifest: dict, lock: dict, release: dict) -> list[dict]:
    """Cross-check the official input manifest against the frozen release and engine."""
    sources = read_pins(manifest)
    en = gba_release.language_spec(release, "en")
    if (manifest["release_version"], manifest["target_rom_sha256"], manifest["target_rom_size_bytes"]) != (
        release["version"].removeprefix("v"), en["target_rom"]["sha256"], en["target_rom"]["size_bytes"],
    ):
        raise hzmp.HzmpError("Multi-ROM target pins differ from the release manifest")
    for pin in sources:
        if pin["size_bytes"] != SLOTS[pin["id"]][2]:
            raise hzmp.HzmpError(f"{pin['id']}: incorrect retail ROM size")
    emerald = sources[0]
    for base in (lock["retail_base_rom"], release["retail_base_rom"]):
        if (emerald["title"].replace("é", "e") != base["title"]
                or any(emerald[key] != base[key] for key in ("game_code", "revision", "size_bytes", "sha1"))):
            raise hzmp.HzmpError("Emerald input pins differ from the engine lock or release manifest")
    return sources


# DSi cartridge signature header slices zeroed in standard NTR decrypted dumps.
NDS_DSI_SIGNATURE_RANGES = ((0x033C, 0x0350), (0x0378, 0x03A0), (0x0F80, 0x1000))


def _strip_nds_dsi_signature(data: bytes) -> bytes:
    buf = bytearray(data)
    for start, end in NDS_DSI_SIGNATURE_RANGES:
        buf[start:end] = bytes(end - start)
    return bytes(buf)


def validate_rom(data: bytes, pin: dict, *, custom: bool = False) -> bytes:
    if not custom and len(data) != pin["size_bytes"]:
        raise hzmp.HzmpError(f"Size mismatch (expected {pin['size_bytes']:,} bytes, got {len(data):,})")
    code_offset, revision_offset = hzmp.HEADER_OFFSETS[pin["platform"]]
    if len(data) <= revision_offset:
        raise hzmp.HzmpError("Truncated cartridge header")
    actual_code = data[code_offset:code_offset + 4]
    if actual_code != pin["game_code"].encode("ascii"):
        raise hzmp.HzmpError(f"Game code mismatch (expected {pin['game_code']}, got {actual_code!r})")
    actual_revision = data[revision_offset]
    if actual_revision != pin["revision"]:
        raise hzmp.HzmpError(f"Revision mismatch (expected {pin['revision']}, got {actual_revision})")
    if not custom:
        actual = hashlib.sha1(data).hexdigest()
        if actual == pin["sha1"]:
            return data
        if pin["platform"] == "nds" and actual in pin.get("alt_sha1s", ()):
            normalized = _strip_nds_dsi_signature(data)
            if hashlib.sha1(normalized).hexdigest() == pin["sha1"]:
                return normalized
        raise hzmp.HzmpError(f"SHA-1 mismatch (expected {pin['sha1']}, got {actual})")
    return data


def _read_rom(path: Path, pin: dict, custom: bool) -> bytes:
    if not path.is_file():
        raise hzmp.HzmpError(f"ROM file missing or invalid: {path}")
    with path.open("rb") as stream:
        metadata = os.fstat(stream.fileno())
        if not stat.S_ISREG(metadata.st_mode):
            raise hzmp.HzmpError("ROM input must be a regular file")
        if not custom and metadata.st_size != pin["size_bytes"]:
            raise hzmp.HzmpError(f"Size mismatch (expected {pin['size_bytes']:,} bytes, got {metadata.st_size:,})")
        limit = SLOTS[pin["id"]][2] if custom else pin["size_bytes"]
        if metadata.st_size > limit:
            raise hzmp.HzmpError(f"Custom ROM exceeds {limit:,} bytes")
        data = stream.read(limit + 1)
    if custom and len(data) > limit:
        raise hzmp.HzmpError(f"Custom ROM exceeds {limit:,} bytes")
    return validate_rom(data, pin, custom=custom)


def _read_patch(path: Path) -> bytes:
    metadata = path.stat()
    if metadata.st_size > hzmp.MAX_PATCH_BYTES:
        raise hzmp.HzmpError("Patch exceeds the 64 MiB stored size limit")
    if not stat.S_ISREG(metadata.st_mode):
        raise hzmp.HzmpError("Patch input must be a regular file")
    with path.open("rb") as stream:
        patch = stream.read(metadata.st_size + 1)
    if len(patch) > metadata.st_size:
        raise hzmp.HzmpError("Patch size increased while reading")
    return patch


def _check_inputs(
    args: argparse.Namespace, pins: list[dict], *, official: bool, custom: bool = False,
) -> list[bytes] | None:
    if custom:
        success = "OK (custom test input)"
    elif official:
        success = "OK (official retail SHA-1 verified)"
    else:
        success = "OK (custom manifest SHA-1 verified)"
    print(f"{'Slot':<10}  {'Cartridge':<29}  Result")
    sources = []
    failed = False
    for pin in pins:
        path = getattr(args, pin["id"])
        try:
            data = _read_rom(path, pin, custom)
            if args.command != "validate-inputs":
                sources.append(data)
            result = success
        except (ValueError, OSError) as exc:
            result = f"FAIL ({exc})"
            failed = True
        print(f"{pin['id']:<10}  {pin['title']:<29}  {result}")
    return None if failed else sources


def verify_bundle_slots(bundle: dict, pins: list[dict], release: dict, lang: str | None = None) -> dict | None:
    if bundle["release_version"] != release["version"].removeprefix("v"):
        raise hzmp.HzmpError("HZMP1 bundle is for a different Horizon release")
    if len(bundle["sources"]) != len(pins):
        raise hzmp.HzmpError("Expected exactly four HZMP1 input slots")
    fields = SLOT_FIELDS if bundle["custom_inputs"] else RETAIL_SOURCE_FIELDS
    for declared, pin in zip(bundle["sources"], pins):
        if any(declared[field] != pin[field] for field in fields):
            raise hzmp.HzmpError(f"HZMP1 manifest does not match the {pin['id']} input slot")
    if not bundle["custom_inputs"]:
        target = bundle["target"]
        if lang is not None:
            candidates = [gba_release.language_spec(release, lang)]
        else:
            candidates = list(gba_release.manifest_languages(release).values())
        for spec in candidates:
            if (target["sha256"], target["size_bytes"], target["filename"]) == (
                spec["target_rom"]["sha256"], spec["target_rom"]["size_bytes"], spec["rom_filename"],
            ):
                return spec
        raise hzmp.HzmpError("HZMP1 target pins differ from the release manifest")
    return None


def _verify_wrong_bases(sources: list[bytes], pins: list[dict]) -> None:
    for source, pin in zip(sources, pins):
        altered = bytearray(source)
        altered[-1] ^= 1
        try:
            hzmp.verify_source(altered, pin)
        except hzmp.HzmpError:
            print(f"{pin['id']}: one-bit mutation rejected")
        else:
            raise hzmp.HzmpError(f"{pin['id']}: one-bit mutation unexpectedly passed")
        del altered


def _create(args: argparse.Namespace, sources: list[bytes], pins: list[dict], release: dict) -> None:
    lang = getattr(args, "lang", "en")
    spec = gba_release.language_spec(release, lang)
    with args.target_rom.open("rb") as stream:
        target = stream.read(hzmp.MAX_TARGET_BYTES + 1)
    if len(target) > hzmp.MAX_TARGET_BYTES:
        raise hzmp.HzmpError("Target ROM exceeds the 32 MiB HZMP1 limit")
    if not args.allow_custom_inputs:
        gba_release.validate_release_rom(target, release, lang=lang)
    else:
        print("Creating a custom-input bundle for testing.")
    start = time.perf_counter()
    patch = hzmp.create_hzmp(
        sources, target, pins, release_version=release["version"].removeprefix("v"),
        target_filename=args.target_rom.name if args.allow_custom_inputs else spec["rom_filename"],
        custom_inputs=args.allow_custom_inputs,
    )
    print(f"HZMP1 encode: {time.perf_counter() - start:.3f} s")
    if hzmp.apply_hzmp(sources, patch) != target:
        raise hzmp.HzmpError("HZMP1 verification did not reconstruct the exact target")
    _verify_wrong_bases(sources, hzmp.read_hzmp_manifest(patch)["sources"])
    gba_release.write_artifact(args.out, patch, args.target_rom, *(getattr(args, slot) for slot in SLOTS))
    print(f"Wrote {len(patch):,} bytes to {args.out}")


def _inspect(patch: bytes) -> None:
    info = hzmp.inspect_hzmp(patch)
    bundle = info.manifest
    if bundle["custom_inputs"]:
        kind = "custom inputs (non-official)"
    else:
        manifest = gba_release.read_json(MANIFEST_PATH)
        pins = read_pins(manifest)
        sources = bundle["sources"]
        allowed_targets = {manifest["target_rom_sha256"]}
        if gba_release.MANIFEST_PATH.is_file():
            release = gba_release.read_json(gba_release.MANIFEST_PATH)
            allowed_targets.update(
                spec["target_rom"]["sha256"] for spec in gba_release.manifest_languages(release).values()
            )
        if (len(sources) == len(pins)
                and all(declared[field] == pin[field]
                        for declared, pin in zip(sources, pins) for field in RETAIL_SOURCE_FIELDS)
                and bundle["target"]["sha256"] in allowed_targets):
            kind = "official retail pins matched"
        else:
            kind = "non-retail inputs (does not match shipped retail pins; manifest custom_inputs=false)"
    print(f"HZMP1 version {hzmp.VERSION} | Horizon {bundle['release_version']} | {kind}")
    for source, copied in zip(bundle["sources"], info.source_copy_bytes):
        print(f"{source['id']} ({source['title']}, {source['platform'].upper()} {source['game_code']} "
              f"rev {source['revision']}): {source['size_bytes']:,} input bytes, {copied:,} copied bytes")
        print(f"  SHA-1   {source['sha1']}")
        print(f"  SHA-256 {source['sha256']}")
        print(f"  CRC32   {source['crc32']:08x}")
    print(f"TargetCopy: {info.target_copy_bytes:,} bytes | TargetInsert: {info.insert_bytes:,} bytes")
    compression = "zlib" if info.compression == hzmp.ZLIB else "raw"
    print(f"Payload ({compression}): {info.payload_bytes:,} bytes from {info.action_bytes:,} action bytes")
    target = bundle["target"]
    print(f"Target: {target['filename']} ({target['size_bytes']:,} bytes)")
    print(f"Target SHA-256: {target['sha256']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate-inputs", help="check the four retail ROMs")
    validate.add_argument("--manifest", type=Path, help="override the default retail pin manifest")
    create = commands.add_parser("create", help="build and verify an HZMP1 patch")
    create.add_argument("--target-rom", type=Path, required=True)
    create.add_argument("--lang", choices=gba_release.SUPPORTED_LANGS, default="en",
                        help="target ROM language (default: en)")
    apply = commands.add_parser("apply", help="reconstruct a ROM from an HZMP1 patch")
    inspect = commands.add_parser("inspect", help="show HZMP1 input and target statistics")
    audit = commands.add_parser("audit-literals", help="find retail ROM matches within HZMP1 inserts")
    audit.add_argument("--min-bytes", type=int, default=24, help="minimum exact match length (default 24)")
    for command in (validate, create, apply, audit):
        for slot in SLOTS:
            command.add_argument(f"--{slot}", type=Path, required=True)
    for command in (create, apply):
        command.add_argument("--out", type=Path, required=True)
        command.add_argument("--allow-custom-inputs", action="store_true", help="enable custom test bundles")
    for command in (apply, inspect, audit):
        command.add_argument("--patch", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            _inspect(_read_patch(args.patch))
            return 0
        if args.command == "validate-inputs":
            path = (args.manifest or MANIFEST_PATH).resolve()
            print(f"Input pin manifest: {path}")
            manifest = gba_release.read_json(path)
            official = path == MANIFEST_PATH.resolve()
            if official:
                release = gba_release.read_json(gba_release.MANIFEST_PATH)
                pins = verify_pins(manifest, gba_release.read_json(LOCK_PATH), release)
            else:
                pins = read_pins(manifest)
            return int(_check_inputs(args, pins, official=official) is None)
        release = gba_release.read_json(gba_release.MANIFEST_PATH)
        pins = verify_pins(gba_release.read_json(MANIFEST_PATH), gba_release.read_json(LOCK_PATH), release)
        if args.command == "create":
            sources = _check_inputs(args, pins, official=True, custom=args.allow_custom_inputs)
            if sources is None:
                return 1
            _create(args, sources, pins, release)
            return 0

        patch = _read_patch(args.patch)
        if args.command == "audit-literals":
            sources = _check_inputs(args, pins, official=True)
            if sources is None:
                return 1
            matches = hzmp.audit_literals(patch, sources, args.min_bytes)
            for match in matches:
                print(f"{pins[match.slot]['id']} source={match.source_offset} "
                      f"target={match.target_offset} length={match.length}")
            print(f"TargetInsert matches >= {args.min_bytes} bytes: {len(matches)} "
                  f"(longest reported: {max((m.length for m in matches), default=0)})")
            return int(bool(matches))
        bundle = hzmp.read_hzmp_manifest(patch)
        custom = bundle["custom_inputs"]
        permitted = custom and args.allow_custom_inputs
        sources = _check_inputs(args, pins, official=True, custom=permitted)
        if custom and not permitted:
            raise hzmp.HzmpError("Custom-input bundle requires --allow-custom-inputs")
        if sources is None:
            return 1
        matched = verify_bundle_slots(bundle, pins, release)
        start = time.perf_counter()
        target = hzmp.apply_hzmp(sources, patch)
        print(f"HZMP1 decode: {time.perf_counter() - start:.3f} s")
        if not custom:
            gba_release.validate_release_rom(target, release, lang=(matched or {}).get("lang", "en"))
        gba_release.write_artifact(args.out, target, args.patch, *(getattr(args, slot) for slot in SLOTS))
        print(f"Wrote {len(target):,} bytes to {args.out}")
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print(f"Multi-ROM patcher: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
