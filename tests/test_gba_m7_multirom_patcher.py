"""Asset-free codec, CLI and browser parity tests for the standalone patcher."""

from __future__ import annotations

import copy
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zlib

from tools import bps, gba_release, hzmp, multirom_patcher as cli

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "patcher/horizon-patcher.html"
NODE = shutil.which("node")
PINS = gba_release.read_json(cli.MANIFEST_PATH)


def fixture_rom(pin: dict) -> bytes:
    data = bytearray(hashlib.shake_256(pin["id"].encode()).digest(512))
    code, revision = (0xAC, 0xBC) if pin["platform"] == "gba" else (0x0C, 0x1E)
    data[code:code + 4] = pin["game_code"].encode("ascii")
    data[revision] = pin["revision"]
    return bytes(data)


SOURCES = tuple(fixture_rom(pin) for pin in PINS["sources"])
TARGET = b"literal!" + b"".join(source[33:209] + b"|" for source in SOURCES) + b"Q!" * 350


def create(compression: int = hzmp.ZLIB, *, custom: bool = True) -> bytes:
    return hzmp.create_hzmp(
        SOURCES, TARGET, PINS["sources"], release_version=PINS["release_version"],
        target_filename="fixture.gba", custom_inputs=custom, compression=compression,
    )


def with_trailer(body: bytes) -> bytes:
    through_crc = body + struct.pack("<I", zlib.crc32(body))
    return through_crc + hashlib.sha256(through_crc).digest()


def wire(manifest: dict | bytes, payload: bytes, compression: int = 0) -> bytes:
    if isinstance(manifest, dict):
        manifest = hzmp.canonical_json(manifest)
    body = struct.pack("<6sHI", b"HZMP1\0", 1 | (compression << 8), len(manifest))
    return with_trailer(body + manifest + struct.pack("<I", len(payload)) + payload)


def parts(patch: bytes) -> tuple[dict, bytes]:
    manifest_size, = struct.unpack_from("<I", patch, 8)
    return json.loads(patch[12:12 + manifest_size]), patch[16 + manifest_size:-36]


def action(opcode: int, *fields: int) -> bytes:
    return bytes([opcode]) + b"".join(hzmp.encode_varint(field) for field in fields)


def changed(source: bytes, offset: int) -> bytes:
    data = bytearray(source)
    data[offset] ^= 1
    return bytes(data)


class HzmpCodecTests(unittest.TestCase):
    def assert_rejected(self, patch: bytes, error: str) -> None:
        for reader in (hzmp.inspect_hzmp, lambda bundle: hzmp.apply_hzmp(SOURCES, bundle)):
            with self.assertRaisesRegex(hzmp.HzmpError, error):
                reader(patch)

    def test_round_trip_four_source_attribution_and_determinism(self):
        for compression in (hzmp.RAW, hzmp.ZLIB):
            with self.subTest(compression=compression):
                patch = create(compression)
                self.assertEqual(patch, create(compression))
                self.assertEqual(struct.unpack_from("<H", patch, 6)[0], 1 | (compression << 8))
                info = hzmp.inspect_hzmp(patch)
                self.assertEqual(info.compression, compression)
                self.assertEqual(info.manifest["target"]["sha256"], hashlib.sha256(TARGET).hexdigest())
                self.assertEqual(info.manifest["custom_inputs"], True)
                self.assertTrue(all(length >= 176 for length in info.source_copy_bytes))
                self.assertGreater(info.insert_bytes, 0)
                self.assertGreater(info.target_copy_bytes, 600)
                self.assertEqual(info.insert_bytes + info.target_copy_bytes + sum(info.source_copy_bytes), len(TARGET))
                self.assertEqual(hzmp.apply_hzmp(SOURCES, patch), TARGET)
                if compression == hzmp.RAW:
                    self.assertEqual(info.payload_bytes, info.action_bytes)
                else:
                    self.assertLess(info.payload_bytes, info.action_bytes)

    def test_unaligned_retail_spans_and_duplicate_prefixes(self):
        lengths = (216, 221, 31, 16)
        spans = [data[:n] for data, n in zip(SOURCES, lengths)]
        # Keep each span strictly between old 256/2048-byte samples.
        # Both surrounding decoys have the same aligned 12-byte prefix.
        donors = []
        for span in spans:
            decoy = span[7:19].ljust(12, b"!") + b"!" * 4
            donors.append(decoy + b"?" + span + bytes(256 - 17 - len(span)) + decoy)
        target = b"|".join(spans)

        def encode():
            return hzmp.create_hzmp(donors, target, PINS["sources"], release_version="test",
                                    target_filename="fixture.gba")

        patch = encode()
        self.assertEqual(patch, encode())
        self.assertEqual(hzmp.inspect_hzmp(patch).source_copy_bytes, lengths)
        self.assertEqual(hzmp.apply_hzmp(donors, patch), target)
        self.assertEqual(hzmp.audit_literals(patch, donors, 16), [])

    def test_all_seed_alignments_and_source_priority(self):
        for start in range(8):
            with self.subTest(start=start):
                span = SOURCES[0][start:start + 16]
                patch = hzmp.create_hzmp(SOURCES, span, PINS["sources"], release_version="test",
                                         target_filename="fixture.gba")
                self.assertEqual(hzmp.inspect_hzmp(patch).source_copy_bytes, (16, 0, 0, 0))
        repeated = SOURCES[0][:64] * 2
        patch = hzmp.create_hzmp(SOURCES, repeated, PINS["sources"], release_version="test",
                                 target_filename="fixture.gba")
        self.assertEqual(hzmp.inspect_hzmp(patch).source_copy_bytes, (128, 0, 0, 0))

    def test_short_repeats_reuse_a_source_copy_and_audit_exhausts_decoys(self):
        span = SOURCES[0][:16]
        patch = hzmp.create_hzmp(SOURCES, span * 3, PINS["sources"], release_version="test",
                                 target_filename="fixture.gba")
        info = hzmp.inspect_hzmp(patch)
        self.assertEqual((info.source_copy_bytes[0], info.target_copy_bytes, info.insert_bytes), (16, 32, 0))
        self.assertEqual(hzmp.apply_hzmp(SOURCES, patch), span * 3)
        manifest, _ = parts(patch)
        literal = wire(manifest, action(hzmp.INSERT, 48) + span * 3)
        decoys = (span[:12] + bytes(3)) * 20
        self.assertEqual(hzmp.audit_literals(literal, [span + bytes(4) + decoys], 16),
                         [hzmp.LiteralMatch(0, 0, pos, 16) for pos in (0, 16, 32)])

    def test_audit_reports_maximal_literal_intervals_and_respects_boundaries(self):
        manifest, _ = parts(create())
        span = SOURCES[1][17:238]
        # Include both copy opcodes and split a second match between two inserts.
        actions = (action(hzmp.SOURCE_COPY, 0, 0, 12) + action(hzmp.TARGET_COPY, 12, 4)
                   + action(hzmp.INSERT, len(span) + 1) + b"!" + span
                   + action(hzmp.INSERT, 12) + span[:12] + action(hzmp.INSERT, 12) + span[12:24])
        target = SOURCES[0][:12] + SOURCES[0][:4] + b"!" + span + span[:24]
        manifest["target"].update(size_bytes=len(target), sha256=hashlib.sha256(target).hexdigest(),
                                  crc32=zlib.crc32(target))
        patch = wire(manifest, actions)
        self.assertEqual(hzmp.apply_hzmp(SOURCES, patch), target)
        self.assertEqual(hzmp.audit_literals(patch, SOURCES), [hzmp.LiteralMatch(1, 17, 17, 221)])
        self.assertEqual(hzmp.audit_literals(patch, SOURCES, 222), [])
        with self.assertRaises(ValueError):
            hzmp.audit_literals(patch, SOURCES, 0)

    def test_hand_written_overlapping_target_copy(self):
        target = b"abc" * 59 + b"a"
        manifest, _ = parts(create())
        manifest["target"].update(
            size_bytes=len(target), crc32=zlib.crc32(target), sha256=hashlib.sha256(target).hexdigest(),
        )
        patch = wire(manifest, b"\x00\x03abc\x02\x03\xaf\x01")
        self.assertEqual(hzmp.apply_hzmp(SOURCES, patch), target)
        self.assertEqual(hzmp.inspect_hzmp(patch).target_copy_bytes, 175)

    def test_empty_target(self):
        for compression in (hzmp.RAW, hzmp.ZLIB):
            patch = hzmp.create_hzmp(SOURCES, b"", PINS["sources"], release_version="test",
                                     target_filename="empty.gba", compression=compression)
            self.assertEqual(hzmp.apply_hzmp(SOURCES, patch), b"")

    def test_patch_checksums(self):
        patch = create()
        self.assert_rejected(changed(patch, -36), "Patch CRC32")
        self.assert_rejected(changed(patch, -32), "Patch SHA-256")
        self.assert_rejected(changed(patch, 0), "magic")

    def test_container_limits(self):
        patch = create()
        for malformed, error in (
            (patch[:10], "Truncated HZMP1 container"),
            (patch[:-1], "payload length mismatch"),
            (patch + b"extra", "payload length mismatch"),
            (patch[:6] + b"\x02\x01" + patch[8:], "Unsupported"),
            (patch[:6] + b"\x01\x02" + patch[8:], "Unsupported"),
            (patch[:8] + struct.pack("<I", 2 ** 20 + 1) + patch[12:], "manifest length"),
        ):
            with self.subTest(error=error):
                self.assert_rejected(malformed, error)

    def test_oversized_buffer_is_rejected_before_parsing(self):
        patch = mock.MagicMock(spec=bytes)
        patch.__len__.return_value = hzmp.MAX_PATCH_BYTES + 1
        self.assert_rejected(patch, "exceeds the 64 MiB stored size limit")
        self.assertEqual(patch.mock_calls, [mock.call.__len__(), mock.call.__len__()])

    def test_manifest_validation(self):
        manifest, payload = parts(create(hzmp.RAW))
        self.assert_rejected(wire(json.dumps(manifest, indent=2).encode(), payload), "Noncanonical")
        encoded = hzmp.canonical_json(manifest)
        self.assert_rejected(wire(b'{"format":"HZMP1",' + encoded[1:], payload), "Noncanonical")
        self.assert_rejected(wire(b"\xff", payload), "manifest JSON")
        malformed = copy.deepcopy(manifest)
        malformed["sources"][1]["id"] = malformed["sources"][0]["id"]
        self.assert_rejected(wire(malformed, payload), "Duplicate")
        for size in (True, -1, 32 * 2 ** 20 + 1):
            malformed = copy.deepcopy(manifest)
            malformed["target"]["size_bytes"] = size
            self.assert_rejected(wire(malformed, payload), "target size")

    def test_invalid_zlib_streams(self):
        manifest, payload = parts(create())
        for malformed in (payload[:-1], payload + b"junk", payload + payload, b"not zlib"):
            with self.subTest(malformed=malformed[:8]):
                self.assert_rejected(wire(manifest, malformed, hzmp.ZLIB), "zlib")
        self.assert_rejected(
            wire(manifest, zlib.compress(bytes(9 * len(TARGET) + 1)), hzmp.ZLIB), "size limit",
        )

    def test_opcode_boundaries(self):
        manifest, _ = parts(create())
        for payload, error in (
            (b"\x03", "Unknown HZMP1 opcode"),
            (b"\x00\x80", "Truncated HZMP1 integer"),
            (b"\x00\x81\x00", "noncanonical"),
            (b"\x00\xff\xff\xff\xff\x10", "noncanonical"),
            (b"\x00" + b"\xff" * 5 + b"\x01", "noncanonical"),
            (action(hzmp.INSERT, 0), "action length"),
            (action(hzmp.INSERT, 2) + b"x", "Truncated HZMP1 TargetInsert"),
            (action(hzmp.INSERT, len(TARGET) + 1), "action length"),
            (action(hzmp.SOURCE_COPY, len(SOURCES), 0, 1), "SourceCopy exceeds"),
            (action(hzmp.SOURCE_COPY, 0, len(SOURCES[0]) - 1, 2), "SourceCopy exceeds"),
            (action(hzmp.TARGET_COPY, 1, 4), "TargetCopy distance"),
            (action(hzmp.INSERT, 1) + b"x" + action(hzmp.TARGET_COPY, 0, 4), "TargetCopy distance"),
            (action(hzmp.INSERT, 1) + b"x", "target size mismatch"),
        ):
            with self.subTest(payload=payload, error=error):
                self.assert_rejected(wire(manifest, payload), error)

    def test_source_count_and_each_slot_size_and_hash(self):
        patch = create()
        with self.assertRaisesRegex(hzmp.HzmpError, "source count"):
            hzmp.apply_hzmp(SOURCES[:-1], patch)
        for slot, pin in enumerate(PINS["sources"]):
            for altered, reason in ((SOURCES[slot][:-1], "size"), (changed(SOURCES[slot], -1), "SHA-1")):
                with self.subTest(slot=pin["id"], reason=reason):
                    inputs = list(SOURCES)
                    inputs[slot] = altered
                    with self.assertRaisesRegex(hzmp.HzmpError, pin["id"] + ": " + reason):
                        hzmp.apply_hzmp(inputs, patch)

    def test_bundle_sources_are_checked_before_actions(self):
        manifest, payload = parts(create(hzmp.RAW))
        for slot, pin in enumerate(manifest["sources"]):
            for field, altered, error in (("sha256", "0" * 64, "SHA-256"), ("crc32", 0, "CRC32")):
                with self.subTest(slot=slot, field=field):
                    forged = copy.deepcopy(manifest)
                    forged["sources"][slot][field] = altered
                    with self.assertRaisesRegex(hzmp.HzmpError, pin["id"] + ": " + error):
                        hzmp.apply_hzmp(SOURCES, wire(forged, b"\xff" + payload))

    def test_target_checksums(self):
        manifest, payload = parts(create(hzmp.RAW))
        for field, altered, error in (("crc32", 0, "CRC32"), ("sha256", "0" * 64, "SHA-256")):
            with self.subTest(field=field):
                forged = copy.deepcopy(manifest)
                forged["target"][field] = altered
                patch = wire(forged, payload)
                hzmp.inspect_hzmp(patch)
                with self.assertRaisesRegex(hzmp.HzmpError, "Target " + error):
                    hzmp.apply_hzmp(SOURCES, patch)


class RetailPinTests(unittest.TestCase):
    def test_manifest_agrees_with_lock_release_and_browser(self):
        lock = gba_release.read_json(cli.LOCK_PATH)
        release = gba_release.read_json(gba_release.MANIFEST_PATH)
        cli.verify_pins(PINS, lock, release)
        html = HTML.read_text(encoding="utf-8")
        embedded = re.search(r'<script id="horizon-pins" type="application/json">(.*?)</script>', html, re.S)
        self.assertEqual(json.loads(embedded[1]), PINS)
        patch = release["patch"]
        self.assertIn(f'{patch["size_bytes"]:,} bytes', html)
        self.assertIn(f'{patch["size_bytes"]:,} Byte'.replace(",", "."), html)
        self.assertIn(f'<code>{patch["sha256"]}</code>', html)
        self.assertIn(f'const OUTPUT_FILENAME = "{release["rom"]["filename"]}";', html)
        self.assertEqual(tuple(pin["sha1"] for pin in PINS["sources"]), (
            "f3ae088181bf583e55daf962a92bb46f4f1d07b7",
            "41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc",
            "30793e274fb4c7ba070ae226edbdfe355504b1f5",
            "c5072bf51a5ecc51ade99d3506c023f5bac3eeb3",
        ))
        self.assertEqual(tuple(pin.get("alt_sha1s") for pin in PINS["sources"]), (
            None,
            None,
            ["4fcded0e2713dc03929845de631d0932ea2b5a37"],
            ["ce81046eda7d232513069519cb2085349896dec7"],
        ))
        for field, value in (("release_version", "0.9.9"), ("target_rom_size_bytes", 12), ("target_rom_sha256", "a" * 64)):
            altered = dict(PINS, **{field: value})
            with self.subTest(field=field), self.assertRaisesRegex(hzmp.HzmpError, "target pins"):
                cli.verify_pins(altered, lock, release)
        altered = copy.deepcopy(PINS)
        altered["sources"][0]["sha1"] = "0" * 40
        with self.assertRaisesRegex(hzmp.HzmpError, "Emerald input pins"):
            cli.verify_pins(altered, lock, release)

    def test_nds_dsi_signature_normalization_accepts_pinned_alt_and_rejects_mutations(self):
        base = bytearray(4096)
        base[0x0C:0x10] = b"CPUE"
        base[0x1E] = 0
        base[0x1000 - 1] = 0  # inside RSA signature slice
        canonical = bytes(base)
        dsi_signed = bytearray(base)
        for start, end in cli.NDS_DSI_SIGNATURE_RANGES:
            dsi_signed[start:end] = bytes((i & 0xFF) or 1 for i in range(end - start))
        dsi_bytes = bytes(dsi_signed)
        pin = {
            **PINS["sources"][3],
            "size_bytes": len(canonical),
            "sha1": hashlib.sha1(canonical).hexdigest(),
            "alt_sha1s": [hashlib.sha1(dsi_bytes).hexdigest()],
        }
        self.assertEqual(cli.validate_rom(canonical, pin), canonical)
        self.assertEqual(cli.validate_rom(dsi_bytes, pin), canonical)
        with self.assertRaisesRegex(hzmp.HzmpError, "SHA-1 mismatch"):
            cli.validate_rom(changed(dsi_bytes, 0x33C), pin)
        with self.assertRaisesRegex(hzmp.HzmpError, "SHA-1 mismatch"):
            cli.validate_rom(changed(canonical, 0x200), pin)

    def test_all_slots_reject_wrong_size_game_code_revision_and_sha1(self):
        for pin, source in zip(PINS["sources"], SOURCES):
            expected = dict(pin, size_bytes=len(source), sha1=hashlib.sha1(source).hexdigest())
            cli.validate_rom(source, expected)
            code, revision = {"gba": (0xAC, 0xBC), "nds": (0x0C, 0x1E)}[pin["platform"]]
            for data, error in (
                (source[:-1], "Size mismatch"),
                (changed(source, code), "Game code mismatch"),
                (changed(source, revision), "Revision mismatch"),
                (changed(source, -1), "SHA-1 mismatch"),
            ):
                with self.subTest(slot=pin["id"], reason=error), self.assertRaisesRegex(hzmp.HzmpError, error):
                    cli.validate_rom(data, expected)
            with self.subTest(slot=pin["id"]), self.assertRaisesRegex(hzmp.HzmpError, "Truncated"):
                cli.validate_rom(source[:revision], pin, custom=True)


class PatcherCliTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.temp = Path(temporary.name)
        self.roms = []
        self.slots = []
        for source, pin in zip(SOURCES, PINS["sources"]):
            path = self.temp / (pin["id"] + ".rom")
            path.write_bytes(source)
            self.roms.append(path)
            self.slots += ["--" + pin["id"], str(path)]
        self.target = self.temp / "target.gba"
        self.target.write_bytes(TARGET)
        self.out = self.temp / "result.gba"
        self.patch = self.temp / "bundle.hzmp"

    def run_cli(self, *args, with_slots=True, status=0):
        result = subprocess.run(
            [sys.executable, "-B", "-S", str(ROOT / "tools/multirom_patcher.py"),
             *map(str, args), *(self.slots if with_slots else [])],
            cwd=self.temp, capture_output=True, text=True, timeout=30,
        )
        combined = result.stdout + result.stderr
        self.assertEqual(result.returncode, status, combined)
        return combined

    def test_audit_cli_checks_independent_retail_inputs_and_fails_on_a_match(self):
        self.patch.write_bytes(create())
        args = ["audit-literals", "--patch", str(self.patch), *self.slots]
        output = io.StringIO()
        with mock.patch.object(cli, "_read_rom", side_effect=SOURCES * 2), redirect_stdout(output):
            self.assertEqual(cli.main(args), 0)
            manifest, _ = parts(create())
            self.patch.write_bytes(wire(manifest, action(hzmp.INSERT, len(TARGET)) + TARGET))
            self.assertEqual(cli.main(args), 1)
        self.assertIn("emerald source=33 target=8 length=176", output.getvalue())
        self.assertIn("TargetInsert matches >= 24 bytes: 4", output.getvalue())

    def test_validate_override_success_and_all_missing_slots(self):
        manifest = dict(PINS, sources=[
            dict(pin, size_bytes=len(data), sha1=hashlib.sha1(data).hexdigest())
            for pin, data in zip(PINS["sources"], SOURCES)
        ])
        pins_path = self.temp / "pins.json"
        pins_path.write_text(json.dumps(manifest), encoding="utf-8")
        result = self.run_cli("validate-inputs", "--manifest", pins_path)
        self.assertIn(f"Input pin manifest: {pins_path.resolve()}", result)
        self.assertEqual(result.count("OK (custom manifest SHA-1 verified)"), 4)
        self.assertNotIn("official retail", result)
        for path in self.roms:
            path.unlink()
        result = self.run_cli("validate-inputs", "--manifest", pins_path, status=1)
        self.assertEqual(result.count("ROM file missing or invalid"), 4)
        for pin in PINS["sources"]:
            self.assertIn(pin["id"], result)

    def test_validate_official_label_requires_shipped_manifest_path(self):
        copied_manifest = self.temp / "copied-pins.json"
        shutil.copyfile(cli.MANIFEST_PATH, copied_manifest)
        for path, label in (
            (cli.MANIFEST_PATH, "official retail"),
            (copied_manifest, "custom manifest"),
        ):
            with self.subTest(path=path), mock.patch.object(cli, "_read_rom"), redirect_stdout(io.StringIO()) as output:
                status = cli.main(["validate-inputs", "--manifest", str(path), *self.slots])
                self.assertEqual(status, 0)
                self.assertIn(f"Input pin manifest: {path.resolve()}", output.getvalue())
                self.assertEqual(output.getvalue().count(f"OK ({label} SHA-1 verified)"), 4)

    def test_oversized_patch_file_is_rejected_before_reading(self):
        with self.patch.open("wb") as stream:
            stream.truncate(hzmp.MAX_PATCH_BYTES + 1)
        open_path = Path.open

        def guarded_open(path, *args, **kwargs):
            self.assertNotEqual(path, self.patch, "Oversized patch was opened for reading")
            return open_path(path, *args, **kwargs)

        for command, args in (
            ("inspect", []),
            ("apply", ["--out", str(self.out), "--allow-custom-inputs", *self.slots]),
        ):
            with self.subTest(command=command), mock.patch.object(Path, "open", guarded_open):
                with redirect_stderr(io.StringIO()) as errors:
                    self.assertEqual(cli.main([command, "--patch", str(self.patch), *args]), 1)
                self.assertIn("Patch exceeds the 64 MiB stored size limit", errors.getvalue())
        self.assertFalse(self.out.exists())

    def test_custom_create_inspect_apply(self):
        result = self.run_cli("create", "--target-rom", self.target, "--out", self.patch, "--allow-custom-inputs")
        self.assertEqual(result.count("one-bit mutation rejected"), 4)
        result = self.run_cli("inspect", "--patch", self.patch, with_slots=False)
        self.assertIn("HZMP1 version 1", result)
        self.assertIn("custom inputs (non-official)", result)
        self.assertIn("Payload (zlib)", result)
        self.assertIn(hashlib.sha256(TARGET).hexdigest(), result)
        self.run_cli("apply", "--patch", self.patch, "--out", self.out, "--allow-custom-inputs")
        self.assertEqual(self.out.read_bytes(), TARGET)

    def test_inspect_checks_declared_retail_source_and_target_pins(self):
        def inspect(manifest, actions):
            self.patch.write_bytes(wire(manifest, actions))
            return self.run_cli("inspect", "--patch", self.patch, with_slots=False).splitlines()[0]

        nonretail = "non-retail inputs (does not match shipped retail pins; manifest custom_inputs=false)"
        manifest, actions = parts(create(hzmp.RAW, custom=False))
        self.assertIn(nonretail, inspect(manifest, actions))

        for declared, pin in zip(manifest["sources"], PINS["sources"]):
            declared.update({k: v for k, v in pin.items() if k != "alt_sha1s"})
        size = PINS["target_rom_size_bytes"]
        manifest["target"].update(size_bytes=size, sha256=PINS["target_rom_sha256"])
        actions = action(hzmp.INSERT, 1) + b"x" + action(hzmp.TARGET_COPY, 1, size - 1)
        self.assertIn("official retail pins matched", inspect(manifest, actions))
        self.assertIn("custom inputs (non-official)", inspect(dict(manifest, custom_inputs=True), actions))
        self.assertIn(nonretail, inspect(dict(manifest, sources=manifest["sources"][:-1]), actions))
        self.assertIn(nonretail, inspect(dict(manifest, target=dict(manifest["target"], sha256="0" * 64)), actions))
        for field, altered in (
            ("id", "other"), ("platform", "nds"), ("game_code", "TEST"), ("revision", 1),
            ("size_bytes", 512), ("sha1", "0" * 40),
        ):
            with self.subTest(field=field):
                forged = copy.deepcopy(manifest)
                forged["sources"][0][field] = altered
                self.assertIn(nonretail, inspect(forged, actions))

    def test_default_cli_rejects_all_four_nonretail_sources_and_custom_bundle(self):
        self.assertEqual(self.run_cli("validate-inputs", status=1).count("FAIL (Size mismatch"), 4)
        result = self.run_cli("create", "--target-rom", self.target, "--out", self.patch, status=1)
        self.assertEqual(result.count("FAIL (Size mismatch"), 4)
        self.assertFalse(self.patch.exists())
        self.patch.write_bytes(create())
        result = self.run_cli("apply", "--patch", self.patch, "--out", self.out, status=1)
        self.assertEqual(result.count("FAIL (Size mismatch"), 4)
        self.assertIn("Custom-input bundle requires --allow-custom-inputs", result)
        self.assertFalse(self.out.exists())

    def test_each_wrong_base_keeps_output_absent_and_preserves_existing_file(self):
        self.patch.write_bytes(create())
        for pin, path, source in zip(PINS["sources"], self.roms, SOURCES):
            path.write_bytes(changed(source, -1))
            try:
                with self.subTest(slot=pin["id"]):
                    result = self.run_cli("apply", "--patch", self.patch, "--out", self.out,
                                          "--allow-custom-inputs", status=1)
                    self.assertIn(pin["id"] + ": SHA-1 mismatch", result)
                    self.assertFalse(self.out.exists())
                    self.out.write_bytes(b"previous")
                    self.run_cli("apply", "--patch", self.patch, "--out", self.out, "--allow-custom-inputs", status=1)
                    self.assertEqual(self.out.read_bytes(), b"previous")
                    self.out.unlink()
            finally:
                path.write_bytes(source)

    def test_apply_cannot_overwrite_input(self):
        self.patch.write_bytes(create())
        self.run_cli("apply", "--patch", self.patch, "--out", self.roms[0], "--allow-custom-inputs", status=1)
        self.assertEqual(self.roms[0].read_bytes(), SOURCES[0])

    def test_custom_flag_cannot_bypass_retail_policy_for_official_label(self):
        self.patch.write_bytes(create(custom=False))
        result = self.run_cli("apply", "--patch", self.patch, "--out", self.out, "--allow-custom-inputs", status=1)
        self.assertEqual(result.count("FAIL (Size mismatch"), 4)
        self.assertFalse(self.out.exists())


def signed_bps_fixture() -> tuple[bytes, bytes, bytes]:
    source = b"abcdefghij"
    prefix = b"abXYhijcdXYhijc"
    target = prefix + (prefix[2:] * 2)[:20]

    def command(opcode, length):
        return bps.encode_vlu((length - 1) * 4 + opcode)

    def offset(delta):
        return bps.encode_vlu(abs(delta) * 2 + (delta < 0))

    patch = (b"BPS1" + bps.encode_vlu(len(source)) + bps.encode_vlu(len(target))
             + bps.encode_vlu(2) + b"m7"
             + command(0, 2) + command(1, 2) + b"XY"
             + command(2, 3) + offset(7) + command(2, 2) + offset(-8)
             + command(3, 6) + offset(2) + command(3, 20) + offset(-6)
             + struct.pack("<II", zlib.crc32(source), zlib.crc32(target)))
    return source, target, patch + struct.pack("<I", zlib.crc32(patch))


@unittest.skipUnless(NODE, "Node.js is unavailable")
class BrowserCodecTests(unittest.TestCase):
    def run_inspection(self, script, fixtures):
        harness = r"""
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createHash, webcrypto } from "node:crypto";
import { runInThisContext } from "node:vm";
import * as hosted from "./docs/patcher-app.js";
globalThis.crypto ??= webcrypto;
const html = readFileSync("patcher/horizon-patcher.html", "utf8");
const offline = runInThisContext(html.match(/<script id="horizon-codecs">([\s\S]*?)<\/script>/)[1] + "\nHorizonCodecs");
const fixtures = JSON.parse(readFileSync(0, "utf8"));
function reportElement() {
    return {
        dataset: {},
        ownerDocument: {createElement: tag => ({tag})},
        replaceChildren(banner, body) {
            assert.equal(banner.tag, "strong");
            this.banner = banner.textContent;
            this.textContent = this.banner + body;
        }
    };
}
for (const api of [hosted, offline]) {
"""
        result = subprocess.run([NODE, "--input-type=module", "--eval", harness + script + "\n}"],
                                input=json.dumps(fixtures), cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_hzmp_container_preflight_matches_python_in_both_patchers(self):
        bundle = create()
        manifest_size, = struct.unpack_from("<I", bundle, 8)
        payload_start = 16 + manifest_size
        samples = {
            **{f"{n} bytes": bundle[:n] for n in (6, 12, 52, 53)},
            "mid-manifest": bundle[:12 + manifest_size // 2],
            "mid-payload": bundle[:(payload_start + len(bundle) - 36) // 2],
            "one byte short": bundle[:-1],
            "trailing byte": bundle + b"x",
            "bad magic": changed(bundle, 0),
            "bad version": changed(bundle, 6),
            "bad compression": bundle[:7] + b"\x02" + bundle[8:],
            "empty manifest": bundle[:8] + bytes(4) + bundle[12:],
            "oversized manifest": bundle[:8] + struct.pack("<I", 2**20 + 1) + bundle[12:],
        }
        self.assertEqual(hzmp.apply_hzmp(SOURCES, bundle), TARGET)
        for label, sample in samples.items():
            with self.subTest(label=label), self.assertRaises(hzmp.HzmpError):
                hzmp.inspect_hzmp(sample)
        self.run_inspection(r"""
const check = hex => api.checkPatchFile(new Blob([Buffer.from(hex, "hex")]), "hzmp");
await check(fixtures.valid);
for (const [label, hex] of Object.entries(fixtures.invalid)) {
    await assert.rejects(check(hex), {code: api === hosted ? "patchFormat" : "invalidHzmp"}, label);
}
""", {"valid": bundle.hex(), "invalid": {key: data.hex() for key, data in samples.items()}})

    def test_zip_wrong_slot_and_trimmed_nds_hints(self):
        self.run_inspection(r"""
for (const magic of ["504b0304", "504b0506", "504b0708"]) {
    const bytes = Buffer.from(magic, "hex");
    const file = new Blob([bytes]);
    file.arrayBuffer = () => assert.fail("ZIP read in full");
    const pin = hosted.PINS.sources[2];
    await assert.rejects(api.validateRomFile(file, pin), {code: "romZip"});
    for (const de of [true, false]) {
        const expected = de ? "Entpacke zuerst die ZIP-Datei. Wähle die .gba- oder .nds-Datei." :
            "Extract the ZIP first. Choose the .gba or .nds file.";
        assert.equal(await api.diagnoseRom(bytes, pin, de), expected);
        assert.equal(await api.diagnoseFile(file, pin, de), expected);
    }
}
for (const [i, pin] of hosted.PINS.sources.entries()) {
    const bytes = Buffer.from(fixtures[i], "hex");
    for (const other of hosted.PINS.sources.filter(p => p !== pin)) {
        for (const de of [true, false]) {
            const hint = await api.diagnoseFile(new Blob([bytes]), other, de);
            assert.ok(hint.includes(pin.game_code) && hint.includes(pin.title.split(" (")[0]));
            assert.ok(hint.includes(de ? "Steckplatz" : "slot"));
        }
    }
    if (pin.platform === "nds") {
        assert.match(await api.diagnoseRom(bytes, pin), /Redump.*untrimmed 128 MiB/);
        assert.match(await api.diagnoseRom(bytes, pin, true), /erneut.*ungekürzte 128-MiB/);
    }
}
""", [s.hex() for s in SOURCES])

    def test_sequential_files_overlap_replay_and_private_normalization(self):
        sources = list(SOURCES)
        sources[3] += bytes(4096 - len(sources[3]))
        alternate = changed(sources[3], 0x33c)
        manifest, _ = parts(hzmp.create_hzmp(
            sources, TARGET, PINS["sources"], release_version=PINS["release_version"],
            target_filename="fixture.gba", custom_inputs=False))
        # Unordered, adjacent, nested and disjoint spans, with an overlapping repeat.
        runs = [(3, 826, 8), (0, 100, 8), (1, 21, 1), (0, 12, 4), (0, 15, 5),
                (2, 0, 3), (0, 20, 2), (0, 16, 2)]
        actions = b"".join(action(1, *run) for run in runs) + action(0, 2) + b"ab" + action(2, 2, 86)
        target = b"".join(sources[i][pos:pos+n] for i, pos, n in runs) + b"ab" * 44
        manifest["target"].update(size_bytes=len(target), sha256=hashlib.sha256(target).hexdigest(),
                                  crc32=zlib.crc32(target))
        bundle = wire(manifest, zlib.compress(actions), hzmp.ZLIB)
        self.assertEqual(hzmp.apply_hzmp(sources, bundle), target)
        sources[3] = alternate
        self.run_inspection(r"""
const patch = Buffer.from(fixtures.bundle, "hex");
const inputs = fixtures.sources.map(s => Uint8Array.from(Buffer.from(s, "hex")));
const pins = {...hosted.PINS, sources: fixtures.manifest.sources,
    target_rom_size_bytes: fixtures.manifest.target.size_bytes,
    target_rom_sha256: fixtures.manifest.target.sha256};
pins.sources[3].alt_sha1s = [createHash("sha1").update(inputs[3]).digest("hex")];
const apply = (files, data = patch) => api.applyCustom("hzmp", files, data, pins, "fixture.gba");
const expected = Buffer.from(fixtures.target, "hex");
assert.deepEqual(Buffer.from(await apply(inputs)), expected);
assert.deepEqual(inputs.map(s => Buffer.from(s).toString("hex")), fixtures.sources);
let active = 0, peak = 0, previous;
const order = [];
const files = inputs.map((bytes, slot) => ({
    size: bytes.length,
    slice: (a, b) => new Blob([bytes.slice(a, b)]),
    async arrayBuffer() {
        order.push(slot);
        peak = Math.max(peak, ++active);
        // Invalidate the previous donor. Replay must use private extracted bytes.
        previous?.fill(0);
        await new Promise(resolve => setImmediate(resolve));
        active--;
        previous = bytes.slice();
        return previous.buffer;
    }
}));
await assert.rejects(apply(files, Buffer.from(fixtures.bad, "hex")), /SourceCopy exceeds/);
assert.deepEqual(order, []);
assert.deepEqual(Buffer.from(await apply(files)), expected);
assert.deepEqual(order, [0, 1, 2, 3]);
assert.equal(peak, 1);
assert.equal(previous[0x33c], 0);
order.length = 0;
const checks = files.map((file, i) => api.validateSelection(file, pins.sources[i], false, () => true));
checks.push(api.validateSelection(files[3], pins.sources[3], false, () => false));
await Promise.all(checks);
assert.equal(peak, 1);
assert.deepEqual(order, [0, 1, 2, 3]);
""", dict(sources=[s.hex() for s in sources], manifest=manifest, bundle=bundle.hex(), target=target.hex(),
          bad=wire(manifest, action(1, 4, 0, 1)).hex()))

    def test_bilingual_diagnostics_on_both_platforms(self):
        cases = []
        for index, (pin, original) in enumerate(zip(PINS["sources"], SOURCES, strict=True)):
            code, revision = (0xac, 0xbc) if pin["platform"] == "gba" else (0x0c, 0x1e)
            for problem, en, de in (
                ("D", "Wrong region (DE)", "Falsche Region (DE)"),
                ("P", "Wrong region (EU)", "Falsche Region (EU)"),
                ("game", "Wrong game", "Falsches Spiel"),
                ("revision", "Wrong revision", "Falsche Revision"),
                ("trim", "trimmed", "gekürzt"),
                ("over", "overdump", "Overdump"),
                ("bit", "corrupt", "beschädigt"),
            ):
                data = bytearray(original)
                if len(problem) == 1:
                    data[code + 3] = ord(problem)
                elif problem == "game":
                    data[code] = ord("X")
                elif problem == "revision":
                    data[revision] = 1
                elif problem == "trim":
                    data.pop()
                elif problem == "over":
                    data.append(0)
                else:
                    data[-1] ^= 1
                cases.append([index, data.hex(), data[code:code+4].decode(), data[revision],
                              hashlib.sha1(data).hexdigest(), f"{zlib.crc32(data):08x}", en, de])
        self.run_inspection(r"""
for (const [index, raw, code, rev, sha1, crc, en, de] of fixtures) {
    const data = Buffer.from(raw, "hex");
    const pin = hosted.PINS.sources[index];
    const spec = api.dumpSpec(pin);
    for (const value of [pin.game_code, "Rev 0", pin.size_bytes / 2**20 + " MiB", pin.sha1, ...(pin.alt_sha1s ?? [])])
        assert.ok(spec.includes(value));
    for (const german of [false, true]) {
        const message = await api.diagnoseRom(data, {...pin, size_bytes: 512}, german);
        for (const value of [german ? de : en, data.length, code, "Rev " + rev, sha1, crc])
            assert.ok(message.includes(value), message);
    }
}
assert.match(await api.diagnoseRom(new Uint8Array(), hosted.PINS.sources[0]), /unreadable header/);
""", cases)

    def test_oversized_diagnostics_hash_slices_across_sha1_padding_boundaries(self):
        cases = []
        for length in (512, 567, 568, 575, 576, 2**20, 2**20 + 59):
            data = bytes([0xab]) * length
            cases.append([length, hashlib.sha1(data).hexdigest(), f"{zlib.crc32(data):08x}"])
        self.run_inspection(r"""
for (const [length, sha1, crc] of fixtures) {
    const file = new Blob([Buffer.alloc(length, 0xab)]);
    file.arrayBuffer = () => assert.fail("overdump read in full");
    const pin = {...hosted.PINS.sources[0], size_bytes: 256};
    const message = await api.diagnoseFile(file, pin, false);
    for (const part of [length, sha1, crc, "overdump"]) assert.ok(message.includes(part), message);
}
""", cases)

    def test_official_hash_stream_cap_and_localized_failures(self):
        self.run_inspection(r"""
const patch = Buffer.from("HZMP1\0fixture");
await assert.rejects(api.applyOfficial("hzmp", [], patch, hosted.PINS, "renamed.hzmp"), {code:"patchHash"});
await assert.rejects(api.fileBytes({arrayBuffer() { throw new Error("offline"); }}), {code:"readError"});
for (const code of ["transport", "oversized", "patchSize", "readError", "patchHash", "resource"]) {
    assert.ok(api.patchDiagnostic({code}, false));
    assert.notEqual(api.patchDiagnostic({code}, false), api.patchDiagnostic({code}, true));
}
assert.match(api.patchDiagnostic(new RangeError(), true), /Speicher/);
const exhausted = new DOMException("quota", "QuotaExceededError");
const unreadable = {slice() {throw exhausted;}};
await assert.rejects(api.validateSelection(unreadable, hosted.PINS.sources[0], true, () => true),
    error => error === exhausted);
assert.match(await api.diagnoseFile(unreadable, hosted.PINS.sources[0], true), /Speicher/);
if (api === hosted) {
    const spec = {url:"./patches/test.hzmp", size_bytes:patch.length,
        sha256:createHash("sha256").update(patch).digest("hex")};
    const validShaped = new Uint8Array(53);
    validShaped.set(Buffer.from("HZMP1\0"), 0);
    validShaped[6] = 1;
    validShaped[8] = 1;
    validShaped[12] = 0x7b;
    const renamed = Object.assign(new Blob([validShaped]), {name:"renamed.hzmp"});
    await assert.rejects(api.applyPatchFiles("hzmp", Array(4), renamed), {code:"patchHash"});
    await assert.rejects(api.applyPatchFiles("hzmp", Array(4), Object.assign(new Blob([patch]), {name:"trunc.hzmp"})),
        {code:"patchFormat"});
    const load = response => api.loadHostedHzmpPatch(async () => response, spec);
    for (const declared of [undefined, "1", "99999"]) {
        let cancelled = false, reads = 0;
        const body = new ReadableStream({
            pull(controller) {
                if (++reads > 2) throw new Error("read past cap");
                controller.enqueue(reads === 1 ? patch : Uint8Array.of(0));
            },
            cancel() { cancelled = true; }
        }, {highWaterMark:0});
        await assert.rejects(load(new Response(body, {headers:declared ? {"Content-Length":declared} : {}})),
            {code:"oversized"});
        assert.equal(cancelled, true);
        assert.equal(reads, declared === "99999" ? 0 : 2);
    }
    await assert.rejects(load(new Response(patch.subarray(1))), {code:"transport"});
    await assert.rejects(load(new Response(new ReadableStream({pull() {throw new Error("reset");}}))), {code:"transport"});
    await assert.rejects(load(new Response(Buffer.from("HZMP1\0fixturE"))), {code:"patchHash"});
}
""", {})

    @staticmethod
    def flash_fixtures():
        # Independent writer for rotated sectors, including Emerald's different
        # final chunk lengths. Keep every generated byte in memory.
        def slot(counter, *, retail=False, change=None, bad_crc=False, version=3, length=1024):
            lengths = (0xf2c, 0x3d88, 0x83d0) if retail else (2544, 14144, 34144)
            blocks = [bytearray([i+1]) * size for i, size in enumerate(lengths)]
            blocks[0][:2] = b"\xbb\xff"
            blocks[1][:0x2c] = bytes(44)  # Valid position and unused warps, including padding.
            blocks[1][4:6] = bytes([83, 6])
            struct.pack_into("<H", blocks[1], 0x32, 1307)
            if not retail:
                record = bytearray(1024)
                struct.pack_into("<4sHHIBBH", record, 0, b"HZSV", version, length, 0, 1, 7, 1)
                for bank in range(4):
                    start = 16 + bank * 96
                    record[start] = 255
                    record[start+36:start+68] = b"\xff" * 32
                record[237:239] = bytes([1, 3])
                if change:
                    record[change[0]] = change[1]
                crc = zlib.crc32(record[:8] + record[12:length])
                struct.pack_into("<I", record, 8, crc ^ bad_crc)
                blocks[1][0x3340:] = record
            chunks = [block[i:i+3968] for block in blocks for i in range(0, len(block), 3968)]
            result = bytearray(14 * 4096)
            for index, chunk in enumerate(chunks):
                offset = (index + 3) % 14 * 4096
                result[offset:offset+len(chunk)] = chunk
                value = sum(v for v, in struct.iter_unpack("<I", chunk)) & 0xffffffff
                struct.pack_into("<HHII", result, offset+4084, index, (value + (value >> 16)) & 65535,
                                 0x08012025, counter)
            return result.hex()

        return dict(newer=slot(8), older=slot(7), next=slot(9), zero=slot(0), last=slot(0xffffffff),
                    retail=slot(6, retail=True), one=slot(1), unsupported1=slot(1, version=4),
                    retail0=slot(0, retail=True), retail1=slot(1, retail=True), retail2=slot(2, retail=True),
                    retail9=slot(9, retail=True), retailLast=slot(0xffffffff, retail=True),
                    unknown=[slot(8, version=v, length=512 if v == 2 else 1024) for v in (0, 1, 2, 4, 0x103, 65535)],
                    bad=[slot(8, bad_crc=True), slot(8, version=0x103, bad_crc=True)] + [slot(8, change=pair) for pair in (
                        (0, 0), (7, 3), (12, 4), (13, 8), (14, 2), (17, 1), (52, 1), (84, 23),
                        (277, 1), (400, 2), (405, 8), (406, 8))])

    def test_flash_slots_checksums_and_untouched_download(self):
        self.run_inspection(r"""
const flash = (first, second) => Buffer.concat([Buffer.from(first, "hex"), Buffer.from(second ?? "", "hex")], 131072);
const original = flash(fixtures.newer, fixtures.older);
const save = api.inspectSave(original);
assert.equal(save.status, "horizon");
assert.equal(save.counter, 8);
function editContinue(first, update) {
    const bytes = flash(first);
    const sector = bytes.subarray(4*4096, 5*4096);
    update(sector);
    let sum = 0;
    for (let i = 0; i < 3968; i += 4) sum = (sum + sector.readUInt32LE(i)) >>> 0;
    sector.writeUInt16LE((sum + (sum >>> 16)) & 65535, 4086);
    return bytes;
}
for (const [group, number, layout, count, region] of [
    [83,6,1307,6,"World Stadium"], [0,56,411,0,"Hoenn"], [83,7,1,0], [0,57,1,0], [84,59,1433,1,"Sinnoh"],
    [84,60,1434,1,"Sinnoh"], [84,61,1435,1,"Sinnoh"], [84,62,1,0],
    [79,5,195,0,"Kanto"], [79,6,1,0], [79,5,1,0], [83,6,411,6], [0,56,1307,0],
    [24,46,164,1,"Hoenn"], [24,46,168,1,"Hoenn"], [24,46,169,1],
    [24,79,433,1,"Hoenn"], [24,79,434,1], [35,87,681,1,"Kanto"],
    [77,11,827,1,"Sinnoh"], [77,12,828,1,"Sinnoh"], [77,11,828,1],
    [34,0,1,1], [255,0,1,0], [0,0,0,0], [0,0,451,0], [0,0,1436,0], [0,0,65535,0], [0,0,1,7], [0,0,1,255]
]) {
    const bytes = editContinue(fixtures.newer, sector => {
        sector.set([group,number], 4);
        sector.writeUInt16LE(layout, 0x32);
        sector[0x234] = count;
    });
    const result = api.inspectSave(bytes);
    if (region) {
        assert.equal(result.current, region);
        assert.match(api.saveReport(result), /Checked map, layout, position bounds/);
    } else {
        assert.equal(result.status, "invalid");
        assert.match(api.saveReport(result), /integrity passed.*Continue unverified/);
        assert.match(api.saveReport(result, true), /HZSV v3 intakt.*nicht bestätigt/);
        assert.doesNotMatch(api.saveReport(result), /Compatible/);
        bytes.set(Buffer.from(fixtures.older, "hex"), 14*4096);
        assert.equal(api.inspectSave(bytes).counter, 7);
        assert.match(api.saveReport(api.inspectSave(bytes)), /Warning: .*counter 8.*counter 7.*\n.*Continue unverified.*\nValid Horizon/);
    }
}
for (const offset of [0x0c, 0x14, 0x1c, 0x24]) {
    const repairable = offset === 0x1c || offset === 0x24;
    for (const [group, number, id, x, y, valid] of [
        [0,0,0,0,0,true], [0,0,255,29,29,true], [0,0,255,30,29,false], [0,0,255,29,30,false],
        [0,0,255,-1,0,false], [0,0,255,0,-1,false], [0,0,5,-1,-1,!repairable], [0,0,6,0,0,false],
        [0,0,254,1,1,false], [79,5,0,0,0,false], [83,6,0,0,0,!repairable], [83,6,1,0,0,false],
        [0,1,8,-1,-1,!repairable], [0,1,9,1,1,false], [0,1,10,-1,-1,!repairable],
        [9,9,1,-1,-1,!repairable], [9,9,2,1,1,false], [9,9,3,1,1,false],
        [26,19,0,1,1,false], [26,19,1,1,1,false], [26,20,0,1,1,false], [26,20,1,1,1,false],
        [255,0,255,1,1,false], [34,0,255,1,1,false], [83,7,255,1,1,false],
        [255,255,255,-1,-1,repairable], [255,255,255,1,-1,false],
        [77,11,255,8,9,offset === 0x1c], [77,11,255,7,9,false],
        [37,9,255,11,7,offset === 0x1c], [37,9,255,11,8,false],
        [37,42,255,8,154,true], [37,42,255,8,-102,offset === 0x24], [37,42,255,8,-358,false]
    ]) {
        const label = [offset, group, number, id, x, y].join("/");
        const bytes = editContinue(fixtures.newer, sector => {
            sector.set([group,number,id,0xa5], offset); // Padding is not a field.
            sector.writeInt16LE(x, offset+4);
            sector.writeInt16LE(y, offset+6);
        });
        const single = api.inspectSave(bytes);
        assert.equal(single.status, valid ? "horizon" : "invalid", label);
        bytes.set(Buffer.from(fixtures.older, "hex"), 14*4096);
        const recovered = api.inspectSave(bytes);
        assert.equal(recovered.counter, valid ? 8 : 7, label);
        assert.equal(recovered.recovered?.counter, valid ? undefined : 8, label);
        if (!valid) {
            assert.match(api.saveReport(single), /warp destination/);
            assert.match(api.saveReport(single, true), /Zielposition/);
        }
    }
}
assert.equal(save.home, "Kanto");
assert.equal(save.current, "World Stadium");
assert.equal(save.total, 32);
assert.equal(save.titles, 3);
assert.equal(save.champion, true);
assert.equal(save.qualifications, 7);
assert.match(api.saveReport(save), /World Champion · Titles 3/);
assert.match(api.saveReport(save, true), /Weltmeister · Titel 3/);
assert.equal(api.inspectSave(flash(fixtures.newer, fixtures.next)).counter, 9);
assert.equal(api.inspectSave(flash(fixtures.zero, fixtures.last)).counter, 0);
assert.equal(api.inspectSave(flash(fixtures.retail)).status, "emerald");
for (const [first, second, status, counter] of [
    [fixtures.retail2, fixtures.one, "horizon", 1],
    [fixtures.zero, fixtures.retail1, "horizon", 0],
    [fixtures.retail0, fixtures.last, "horizon", 0xffffffff],
    [fixtures.zero, fixtures.retailLast, "horizon", 0],
    [fixtures.retail2, fixtures.unsupported1, "unsupported", 1],
    [fixtures.unknown[0], fixtures.retail9, "unsupported", 8],
    [fixtures.retail2, fixtures.retail1, "emerald", 2],
]) {
    const mixed = api.inspectSave(flash(first, second));
    assert.equal(mixed.status, status);
    assert.equal(mixed.counter, counter);
    assert.equal(mixed.conflict, undefined);
}
for (const [group, number, layout, x, y, valid] of [
    [0,9,10,0,0,true], [0,9,10,19,19,true], [0,9,10,-1,0,false], [0,9,10,0,-1,false],
    [0,9,10,20,19,false], [0,9,10,19,20,false], [0,9,10,-32768,32767,false],
    [77,11,827,19,19,true], [77,12,828,19,19,true], [77,11,827,20,19,false], [77,12,828,19,20,false],
    [77,11,958,13,8,true], [77,11,958,13,9,false], [77,12,959,13,9,true], [77,12,959,14,9,false],
    [76,0,814,6,10,true], [76,1,815,12,10,true], [76,0,814,7,9,false], [76,1,815,15,12,false],
    [37,0,481,10,20,true], [37,0,481,11,24,true], [37,0,481,10,25,false], [37,0,481,9,20,false],
]) {
    const bytes = editContinue(fixtures.newer, sector => {
        sector.set([group,number], 4);
        sector.writeUInt16LE(layout, 0x32);
        sector.writeInt16LE(x, 0);
        sector.writeInt16LE(y, 2);
        assert.ok(sector.subarray(0x34, 0x234).some(Boolean));
    });
    const single = api.inspectSave(bytes);
    assert.equal(single.status, valid ? "horizon" : "invalid", [group,number,layout,x,y].join("/"));
    bytes.set(Buffer.from(fixtures.older, "hex"), 14*4096);
    const both = api.inspectSave(bytes);
    assert.equal(both.counter, valid ? 8 : 7);
    assert.equal(Boolean(both.recovered), !valid);
}
for (const offset of [0, 4084, 4086, 4088, 4092]) {
    const damaged = Buffer.from(original);
    damaged[offset] ^= 1;
    assert.equal(api.inspectSave(damaged).counter, 7);
    damaged[14*4096 + offset] ^= 1;
    assert.equal(api.inspectSave(damaged).status, "invalid");
}
for (const bad of fixtures.bad) {
    assert.equal(api.inspectSave(flash(bad)).status, "invalid");
    assert.equal(api.inspectSave(flash(bad, fixtures.older)).counter, 7);
}
for (const unknown of fixtures.unknown) {
    const bytes = editContinue(unknown, sector => {
        sector[0x234] = 255;
        sector.writeUInt16LE(411, 0x32);
        sector.fill(255, 0x14, 0x1c);
    });
    for (const second of [null, fixtures.older, fixtures.next]) {
        if (second) bytes.set(Buffer.from(second, "hex"), 14*4096);
        const result = api.inspectSave(bytes);
        assert.equal(result.status, second === fixtures.next ? "horizon" : "unsupported");
        assert.equal(result.counter, second === fixtures.next ? 9 : 8);
    }
}
assert.equal(api.inspectSave(flash(fixtures.older, fixtures.newer)).status, "invalid");
for (const size of [0, 65536, 131071, 131073, 131089])
    assert.equal(api.inspectSave(Buffer.alloc(size)).status, "invalid");
// Sector 4 is rotated to physical slot 7. Repair both checksums after
// each isolated edit, so the reserved-byte tests reach field validation.
const span = (start, end) => Array.from({length: end-start}, (_, i) => start+i);
const banks = [...span(85,112), ...span(181,208), ...span(373,400), ...span(408,479)];
const reserved = [17,113,209,305, ...span(277,304), 407, ...span(483,512)];
assert.equal(banks.length * 8, 1216);
assert.equal(reserved.length, 61);
for (const length of [131072, 131088]) {
    const bytes = Buffer.concat([original], length);
    const sector = bytes.subarray(7*4096, 8*4096);
    const record = sector.subarray(0x3340 - 3*3968, 14144 - 3*3968);
    function probe(offset, mask, valid, badCRC = false) {
        record[offset] = mask;
        let crc = -1;
        for (let i = 0; i < record.length; i++) {
            if (i >= 8 && i < 12) continue;
            crc ^= record[i];
            for (let b = 0; b < 8; b++) crc = (crc >>> 1) ^ ((crc & 1) ? 0xedb88320 : 0);
        }
        record.writeUInt32LE((~crc ^ Number(badCRC)) >>> 0, 8);
        let sum = 0;
        for (let i = 0; i < 14144 - 3*3968; i += 4) sum = (sum + sector.readUInt32LE(i)) >>> 0;
        sector.writeUInt16LE((sum + (sum >>> 16)) & 65535, 4086);
        const result = api.inspectSave(bytes);
        assert.equal(result.counter, valid ? 8 : 7, length + "/" + offset + "/" + mask);
        if (valid && (offset === 406 || (offset >= 479 && offset < 483))) {
            assert.equal(result.extended, true);
            assert.match(api.saveReport(result), /Compatible with beta-3\.6\.0 via Continue\nContains beta data/);
            assert.match(api.saveReport(result, true), /Kompatibel mit beta-3\.6\.0 über WEITER \(Continue\)\nEnthält Beta-Daten/);
        }
        record[offset] = 0;
    }
    for (const pos of banks) for (let bit = 1; bit <= 128; bit *= 2) probe(pos, bit, true);
    for (const pos of span(479,483)) probe(pos, 255, true);
    for (const bit of [1,2,4,8,16,32,64,128]) probe(406, bit, bit < 8);
    for (const pos of reserved) probe(pos, 1, false);
    probe(85, 1, false, true);
    probe(84, 128, true);
    for (let id = 129; id <= 132; id++) probe(372, id, true);
    probe(372, 133, false);
    probe(84, 129, false);
    const location = bytes.subarray(4*4096, 5*4096);
    function move(group, number, layout) {
        location[4] = group;
        location[5] = number;
        location.writeUInt16LE(layout, 0x32);
        let sum = 0;
        for (let i = 0; i < 3968; i += 4) sum = (sum + location.readUInt32LE(i)) >>> 0;
        location.writeUInt16LE((sum + (sum >>> 16)) & 65535, 4086);
    }
    for (const [region, group, start, end, offset, base, layouts] of [
        ["Johto", 78, 0x45, 0x59, 52, 0x01024e00, [1353, ...span(1410, 1430)]],
        ["Kanto", 79, 5, 5, 148, 0x02014f00, [195]],
        ["Sinnoh", 84, 0x37, 0x3d, 340, 0x04025400, [1409, ...span(1430, 1436)]],
    ]) {
        record.writeUInt32LE(base, offset);
        for (let id = start; id <= end; id++) {
            move(group, id, layouts[id-start]);
            probe(offset, id, true);
            record[offset] = id;
            assert.equal(api.inspectSave(bytes).current, region);
        }
        probe(offset, end+1, false);
        move(group, end+1, layouts.at(-1));
        probe(offset, end, false);
        record.writeUInt32LE(0xffffffff, offset);
    }
}
let change;
const input = {addEventListener: (event, fn) => { change = fn; }};
const report = reportElement();
const link = {hidden: true, removeAttribute: key => delete link[key]};
const elements = {"#save-file": input, "#save-report": report, "#save-download": link};
api.bindInspector({querySelector: id => elements[id]}, hosted.OUTPUT_FILENAME, () => false);
for (const edit of [
    sector => sector.writeUInt16LE(411, 0x32),  // live, wrong map
    sector => sector.writeInt16LE(-1, 0),
    sector => { sector.set([0,0,255], 0x14); sector.writeInt16LE(30, 0x18); },
]) {
    const bytes = editContinue(fixtures.newer, edit);
    for (const fallback of [false, true]) {
        if (fallback) bytes.set(Buffer.from(fixtures.older, "hex"), 14*4096);
        const save = api.inspectSave(bytes);
        assert.equal(save.status, fallback ? "horizon" : "invalid");
        assert.equal(save.counter, fallback ? 7 : 8);
        assert.equal((save.recovered ?? save).nativeInvalid, true);
        for (const de of [true, false]) {
            const text = api.saveReport(save, de);
            assert.match(text, de ? /Continue nicht bestätigt/ : /Continue unverified/);
            assert.equal(/Compatible with beta|Kompatibel mit beta/.test(text), fallback);
            if (fallback) assert.match(text, de ? /^Warnung: .*ältere/ : /^Warning: .*older save/);
        }
        input.files = [new Blob([bytes])];
        await change();
        assert.equal(report.dataset.state, fallback ? "warning" : "error");
        assert.equal(link.hidden, !fallback);
        if (fallback) assert.deepEqual(Buffer.from(await (await fetch(link.href)).arrayBuffer()), bytes);
    }
}
for (const music of [0, 1, 367, 403, 420, 558, 559, 609, 610, 640, 641, 777, 778, 0x7fff, 0xbeef, 0xffff]) {
    const bytes = editContinue(fixtures.newer, sector => sector.writeUInt16LE(music, 0x2c));
    const safe = [0, 403, 420, 558, 610, 640, 641, 777, 0x7fff, 0xffff].includes(music);
    const save = api.inspectSave(bytes);
    assert.equal(save.status, "horizon");
    assert.equal(save.counter, 8);
    assert.equal(save.musicRepair, safe ? undefined : music);
    for (const de of [true, false]) {
        const text = api.saveReport(save, de);
        assert.match(text, /Compatible with beta|Kompatibel mit beta/);
        if (!safe) assert.ok(text.includes((de ? "Musik-ID " : "saved music ID ") + music));
    }
    input.files = [new Blob([bytes])];
    await change();
    assert.equal(report.dataset.state, "ok");
    assert.equal(link.hidden, false);
    assert.deepEqual(Buffer.from(await (await fetch(link.href)).arrayBuffer()), bytes);
}
for (const bytes of [original, Buffer.concat([original, Buffer.alloc(16, 0xa5)])]) {
    for (const ext of ["sav", "srm"]) {
        const file = Object.assign(new Blob([bytes]), {name: "battery." + ext});
        for (let attempt = 0; attempt < 2; attempt++) {
            input.files = [file];
            input.value = file.name;
            await change();
            assert.equal(input.value, "");
            assert.equal(report.dataset.state, "ok");
            assert.deepEqual(Buffer.from(await (await fetch(link.href)).arrayBuffer()), bytes);
        }
    }
    assert.equal(link.hidden, false);
    assert.equal(link.download, "pokemon-horizon-world-champion-beta-3.6.0-en.sav");
    assert.deepEqual(Buffer.from(await (await fetch(link.href)).arrayBuffer()), bytes);
    input.files = [{size: 923456, name: "emulator.state", arrayBuffer: () => assert.fail("read state")}];
    await change();
    assert.match(report.textContent, /923,456.*131,072.*131,088.*raw battery.*save states/);
    assert.equal(link.hidden, true);
    assert.equal(report.dataset.state, "error");
    input.files = [new Blob([flash(fixtures.retail)])];
    await change();
    assert.equal(link.hidden, true);
    assert.equal(link.href, undefined);
    assert.match(report.textContent, /Non-Horizon Emerald/);
}
""", self.flash_fixtures())

    def test_save_inspector_warns_before_fallback_and_preserves_every_byte(self):
        self.run_inspection(r"""
const slotSize = 14 * 4096;
const older = Buffer.from(fixtures.older, "hex");
const party = Buffer.from(fixtures.newer, "hex");
const sector = party.subarray(4*4096, 5*4096);
sector[0x234] = 7;
let sum = 0;
for (let i = 0; i < 3968; i += 4) sum = (sum + sector.readUInt32LE(i)) >>> 0;
sector.writeUInt16LE((sum + (sum >>> 16)) & 65535, 4086);
const crc = Buffer.from(fixtures.bad[0], "hex");
const payload = Buffer.from(fixtures.bad.at(-1), "hex");
const damaged = Buffer.from(fixtures.newer, "hex");
damaged[4086] ^= 1;
let change, de = false;
const report = reportElement();
const input = {addEventListener: (_, fn) => { change = fn; }};
const link = {hidden:true, removeAttribute: key => delete link[key]};
const elements = {"#save-file": input, "#save-report": report, "#save-download": link};
const refresh = api.bindInspector({querySelector: id => elements[id]}, hosted.OUTPUT_FILENAME, () => de);
for (const footer of [0, 16]) {
    for (const [first, warn] of [[crc,true], [payload,true], [party,true], [damaged,true],
                                 [Buffer.alloc(slotSize),false], [Buffer.alloc(slotSize,255),false]]) {
        const bytes = Buffer.concat([first, older, Buffer.alloc(131072 - 2*slotSize), Buffer.alloc(footer, 0x7d)]);
        const save = api.inspectSave(bytes);
        assert.equal(save.status, "horizon");
        assert.equal(save.counter, 7);
        assert.equal(save.recovered?.counter, warn ? 8 : undefined);
        input.files = [Object.assign(new Blob([bytes]), {name:"/private/folder\\backup.srm"})];
        await change();
        for (de of [false,true]) {
            refresh();
            const text = report.textContent;
            assert.equal(report.dataset.state, warn ? "warning" : "ok");
            assert.doesNotMatch(text, /private|folder/);
            assert.ok(text.includes("backup.srm · " + bytes.length.toLocaleString(de ? "de-DE" : "en-US") +
                (de ? " Byte" : " bytes")));
            const compatible = text.indexOf(de ? "Kompatibel mit" : "Compatible with");
            assert.ok(compatible > 0);
            if (warn) {
                assert.match(report.banner, de ?
                    /^Warnung: .*neuere.*Speicherzähler 8.*ältere.*Speicherzähler 7.*Sicherung.*bevor du im Spiel speicherst/ :
                    /^Warning: .*newer save.*counter 8.*older save.*counter 7.*backup before saving in-game/);
                assert.ok(text.startsWith(report.banner) && compatible > report.banner.length);
                assert.ok(api.saveReport(save, de).startsWith(report.banner));
            } else {
                assert.doesNotMatch(text, /Warning|Warnung/);
            }
        }
        assert.equal(link.hidden, false);
        assert.deepEqual(Buffer.from(await (await fetch(link.href)).arrayBuffer()), bytes);
    }
}
// Inconsistent counters must not imply which generation came first.
const mixed = Buffer.concat([crc, older], 131072);
mixed.writeUInt32LE(6, 4092);
assert.match(api.saveReport(api.inspectSave(mixed)), /age is unknown.*counter 7/);
assert.match(api.saveReport(api.inspectSave(mixed), true), /Reihenfolge ist unklar/);
// Counter zero follows UINT32_MAX. A damaged older generation needs no alert.
const wrapped = Buffer.from(crc);
for (let i = 0; i < 14; i++) wrapped.writeUInt32LE(0, 4096*i+4092);
const rollover = api.inspectSave(Buffer.concat([wrapped, Buffer.from(fixtures.last, "hex")], 131072));
assert.equal(rollover.recovered.counter, 0);
assert.equal(rollover.counter, 0xffffffff);
assert.equal(api.inspectSave(Buffer.concat([crc, Buffer.from(fixtures.next, "hex")], 131072)).recovered, undefined);
""", self.flash_fixtures())

    def test_save_inspector_read_failure_language_switch_and_recovery(self):
        self.run_inspection(r"""
const bytes = Buffer.concat([Buffer.from(fixtures, "hex")], 131072);
const valid = Object.assign(new Blob([bytes]), {name: "valid.sav"});
let change, de = false;
const input = {addEventListener: (event, fn) => { change = fn; }};
const report = reportElement();
const link = {hidden: true, removeAttribute: key => delete link[key]};
const elements = {"#save-file": input, "#save-report": report, "#save-download": link};
const refresh = api.bindInspector({querySelector: id => elements[id]}, hosted.OUTPUT_FILENAME, () => de);
function select(file) {
    input.files = [file];
    return change();
}
function checkSuccess() {
    assert.equal(report.dataset.state, "ok");
    assert.equal(report.textContent, (de ? "valid.sav · 131.072 Byte\n" : "valid.sav · 131,072 bytes\n") +
        api.saveReport(api.inspectSave(bytes), de));
    assert.equal(link.hidden, false);
    assert.ok(link.href);
}
function checkFailure() {
    assert.equal(report.dataset.state, "error");
    assert.equal(report.textContent, de ? "lost.sav · 131.072 Byte\nLesefehler. Wähle die Datei erneut." :
        "lost.sav · 131,072 bytes\nCould not read the file. Select it again.");
    assert.equal(link.hidden, true);
    assert.equal(link.href, undefined);
}
await select(valid);
checkSuccess();
for (const nextLanguage of [true, false]) {
    const pending = select({name:"lost.sav", size: valid.size, async arrayBuffer() { throw new Error("read failed"); }});
    refresh();
    assert.equal(report.textContent, "");
    assert.equal(report.dataset.state, undefined);
    assert.equal(link.hidden, true);
    await pending;
    checkFailure();
    de = nextLanguage;
    refresh();
    checkFailure();
    const recovery = select(valid);
    refresh();
    assert.equal(report.textContent, "");
    assert.equal(report.dataset.state, undefined);
    await recovery;
    checkSuccess();
    assert.deepEqual(Buffer.from(await (await fetch(link.href)).arrayBuffer()), bytes);
}
let rejectRead;
const stale = select({size: valid.size, arrayBuffer() {
    return new Promise((resolve, reject) => { rejectRead = reject; });
}});
await select(valid);
const current = link.href;
rejectRead(new Error("late read failure"));
await stale;
refresh();
checkSuccess();
assert.equal(link.href, current);
URL.revokeObjectURL(current);
""", self.flash_fixtures()["newer"])

    def test_real_mgba_legacy_batteries(self):
        regions = ("Johto", "Kanto", "Hoenn", "Sinnoh")
        cases = []
        if folder := os.environ.get("HORIZON_RELEASE_SAVES"):
            # Johto batteries from the ten release upgrade paths.
            for version in ("alpha-2.2.0", "beta-3.0.0", "beta-3.1.0", "beta-3.1.1", "beta-3.2.0", "beta-3.3.0", "beta-3.4.0", "beta-3.4.1", "beta-3.4.2", "beta-3.5.0"):
                cases.append((Path(folder) / f"{version}-johto.sav", "Johto", 0, 0))
        for directory in (os.environ.get("HORIZON_LEGACY_SAVES", "m11_alpha/release/smoke/saves"), "m9_5/saves"):
            base = ROOT / ".local/artifacts" / directory
            legacy = [(base / f"{version}-{region.lower()}.sav", region, bank + 1, 1 << (bank % 3))
                      for version in ("v1.0.0", "v1.1.0") for bank, region in enumerate(regions)]
            if all(path.is_file() for path, *_ in legacy):
                cases.extend(legacy)
                break
        if not cases:
            self.skipTest("Private mGBA legacy save fixtures are unavailable")
        self.run_inspection(r"""
for (const [raw, region, badges, qualifications] of fixtures) {
    const bytes = Buffer.from(raw, "hex");
    const save = api.inspectSave(bytes);
    assert.equal(save.status, "horizon");
    assert.equal(save.home, region);
    assert.equal(save.current, region);
    assert.equal(save.counter, 1);
    assert.equal(save.badges[region], badges);
    assert.equal(save.total, badges);
    assert.equal(save.qualifications, qualifications);
    assert.deepEqual(api.inspectSave(Buffer.concat([bytes, Buffer.alloc(16, 0x77)])), save);
    assert.match(api.saveReport(save), /Compatible with beta-3.6.0 via Continue/);
    assert.match(api.saveReport(save, true), /Kompatibel mit beta-3.6.0 über WEITER \(Continue\)/);
}
""", [[path.read_bytes().hex(), *expected] for path, *expected in cases])

    def run_standalone_dom(self, checks, fixtures=None, *, before_load=""):
        html = HTML.read_text(encoding="utf-8")
        self.assertRegex(html, r'<p id="result"[^>]*tabindex="-1"')
        codecs = re.search(r'<script id="horizon-codecs">(.*?)</script>', html, re.S)[1]
        ui = re.search(r'<script>(.*?)</script>', html, re.S)[1]
        dom = r"""
const assert = require("node:assert/strict");
class Element {
    constructor() {
        this.children = new Map();
        this.dataset = {};
        this.handlers = {};
    }
    querySelector(selector) {
        if (!this.children.has(selector)) this.children.set(selector, new Element());
        return this.children.get(selector);
    }
    addEventListener(event, handler) { this.handlers[event] = handler; }
    focus() { document.activeElement = this; }
    append() {}
    removeAttribute() {}
    setAttribute() {}
}
const page = new Element();
const radios = ["hzmp", "bps"].map(value => Object.assign(new Element(), {value}));
const document = {
    querySelector: selector => page.querySelector(selector),
    querySelectorAll: selector => selector === 'input[name="mode"]' ? radios : [],
    createElement: () => new Element()
};
document.querySelector("#horizon-pins").textContent = PINS_JSON;
const {File} = require("node:buffer");
globalThis.crypto ??= require("node:crypto").webcrypto;
document.querySelector("#horizon-bundle").textContent = "SFpNUDE=";
function choose(input, file) {
    input.files = [file];
    return input.handlers.change();
}
function switchLanguage(lang) {
    language.value = lang;
    language.handlers.change();
}
async function verifyFixtures() {
    for (const [i, pin] of pins.sources.entries()) {
        const data = Buffer.from(fixtures.sources[i], "hex");
        pin.size_bytes = data.length;
        pin.sha1 = require("node:crypto").createHash("sha1").update(data).digest("hex");
        await roms.get(pin.id).check(new File([data], pin.id + "." + pin.platform));
    }
    assert.equal(assemble.disabled, false);
}
"""
        fixtures = {"sources": [data.hex() for data in SOURCES], **(fixtures or {})}
        script = "\n".join((codecs, f"const PINS_JSON = {json.dumps(json.dumps(PINS))};", dom, before_load, ui,
                            f"const fixtures = {json.dumps(fixtures)};", "(async () => {", checks,
                            "})().catch(error => { console.error(error); process.exitCode = 1; });"))
        result = subprocess.run([NODE, "-"], input=script, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_standalone_rom_errors_follow_language_and_mode(self):
        self.run_standalone_dom(r"""
    const emerald = roms.get("emerald");
    const fire = roms.get("firered");
    const verification = entry => entry.row.querySelector(".verification");
    switchLanguage("de");
    assert.equal(verification(emerald).textContent ?? "", "");
    assert.equal(verification(fire).dataset.state ?? "", "");
    switchLanguage("en");
    await verifyFixtures();
    function checkError(entry, pattern) {
        assert.match(verification(entry).textContent, pattern);
        assert.equal(verification(entry).dataset.state, "error");
        assert.equal(assemble.disabled, true);
    }
    async function replace(entry, valid) {
        await entry.check(valid);
        for (const lang of ["en", "de", "en"]) {
            switchLanguage(lang);
            assert.equal(verification(entry).textContent, (lang === "de" ? "Geprüft · " : "Verified · ") + valid.name);
            assert.equal(verification(entry).dataset.state, "ok");
            assert.equal(assemble.disabled, false);
        }
    }
    for (const files of [[emerald.file, fire.file], []]) {
        const valid = emerald.file;
        const pending = emerald.check(valid);
        emerald.row.handlers.drop({preventDefault() {}, dataTransfer: {files}});
        await pending;
        assert.equal(emerald.file, null);
        checkError(emerald, /Drop one file per slot/);
        switchLanguage("de");
        checkError(emerald, /Lege eine Datei pro Feld ab/);
        switchLanguage("en");
        checkError(emerald, /Drop one file per slot/);
        await replace(emerald, valid);
    }
    for (const [invalid, en, de] of [
        [new File([Buffer.from("504b0304", "hex")], "archive.zip"), /Extract the ZIP first/, /Entpacke zuerst die ZIP-Datei/],
        [new File(["x"], "short.gba"), /Too small.*trimmed[\s\S]*1 bytes/, /Zu klein.*gekürzt[\s\S]*1 Byte/],
        [{name: "lost.gba", slice() { throw new Error("offline"); }}, /lost.gba — Could not read/, /lost.gba — Lesefehler/],
    ]) {
        const valid = fire.file;
        await fire.check(invalid);
        checkError(fire, en);
        const selection = fire.selection;
        for (const [lang, pattern] of [["de", de], ["en", en]]) {
            radios[1].handlers.change();
            assert.equal(fire.row.hidden, true);
            switchLanguage(lang);
            assert.match(verification(fire).textContent, pattern);
            radios[0].handlers.change();
            assert.equal(fire.row.hidden, false);
            checkError(fire, pattern);
            assert.equal(fire.selection, selection);
        }
        await replace(fire, valid);
    }
    const pending = fire.check(new File(["x"], "pending.gba"));
    switchLanguage("de");
    assert.match(verification(fire).textContent, /Prüfe pending.gba/);
    await pending;
    checkError(fire, /Zu klein/);
""")

    def test_standalone_crypto_and_initial_language(self):
        self.run_standalone_dom(r"""
assert.equal(language.value, "de");
assert.equal(document.querySelector("html").lang, "de");
assert.equal(document.querySelector("#patcher-unsupported").hidden, false);
assert.equal(document.querySelector("#patcher").hidden, true);
assert.equal(assemble.disabled, true);
assert.equal(includedPatch, undefined);
assert.equal(typeof inspector.querySelector("#save-file").handlers.change, "function");
assert.equal(inspector.querySelector("#save-file").disabled, false);
switchLanguage("en");
assert.equal(document.querySelector("html").lang, "en");
""", before_load=r"""
Object.defineProperty(globalThis, "navigator", {value: {language:"de-AT"}});
Object.defineProperty(globalThis, "crypto", {value: undefined});
""")

    def test_standalone_rejects_bad_headers_and_restores_included_patch(self):
        self.run_standalone_dom(r"""
await verifyFixtures();
const original = patches.get("hzmp");
const valid = new File([Buffer.from(fixtures.hzmp, "hex")], "other.hzmp");
assert.equal(useIncluded.hidden, true);
for (const radio of radios) {
    radio.handlers.change();
    const previous = patches.get(mode);
    for (const bad of ["", "junk", "BPS1", "HZMP1\0", Buffer.alloc(60),
                       Buffer.concat([Buffer.from(mode === "hzmp" ? "HZMP1\0" : "BPS1"), Buffer.alloc(60)])]) {
        await choose(patchInput, new File([bad], "bad." + mode));
        assert.equal(patches.get(mode), previous);
        assert.equal(assemble.disabled, true);
        assert.equal(useIncluded.hidden, false);
        for (const lang of ["en", "de"]) {
            switchLanguage(lang);
            assert.equal(patchStatus.dataset.state, "error");
            assert.match(patchStatus.textContent, lang === "en" ? /invalid or damaged/ : /ungültig oder beschädigt/);
        }
    }
}
useIncluded.handlers.click();
assert.equal(mode, "hzmp");
assert.equal(radios[0].checked, true);
assert.equal(patchStatus.textContent, "Enthalten · Englische ROM");
assert.equal(assemble.disabled, false);
await choose(patchInput, valid);
assert.equal(patches.get("hzmp"), valid);
assert.equal(useIncluded.hidden, false);
const badge = document.querySelector("#custom-status");
assert.equal(badge.hidden, true);
customPatch.checked = true;
customPatch.handlers.change();
assert.equal(badge.hidden, false);
assert.match(badge.textContent, /Paketprüfsumme übersprungen/);
switchLanguage("en");
assert.match(badge.textContent, /Package hash skipped/);
assert.doesNotMatch(badge.textContent, /Target ROM verified/);
const custom = HorizonCodecs.applyCustom;
HorizonCodecs.applyCustom = async () => Uint8Array.of(1,2,3);
await assemble.handlers.click();
assert.match(badge.textContent, /Target ROM verified/);
switchLanguage("de");
assert.match(badge.textContent, /Ziel-ROM geprüft/);
HorizonCodecs.applyCustom = custom;
useIncluded.handlers.click();
assert.equal(badge.hidden, true);
assert.equal(badge.textContent, "");
assert.equal(customPatch.checked, false);
assert.equal(patches.get("hzmp"), original);
assert.equal(assemble.disabled, false);
let finish;
const pending = choose(patchInput, {size: valid.size, slice: (start, end) => start ? valid.slice(start, end) : {
    arrayBuffer: () => new Promise(resolve => {finish = resolve;})
}});
assert.equal(assemble.disabled, true);
useIncluded.handlers.click();
finish(await valid.slice(0, 12).arrayBuffer());
await pending;
assert.equal(patches.get("hzmp"), original);
assert.equal(patchStatus.dataset.state, "ok");
assert.equal(useIncluded.hidden, true);
assert.equal(assemble.disabled, false);
""", {"hzmp": create().hex()})

    def test_standalone_malformed_patches_follow_language(self):
        manifest, actions = parts(create(hzmp.RAW, custom=False))
        manifest["target"]["filename"] = gba_release.ROM_FILENAME
        self.run_standalone_dom(r"""
    await verifyFixtures();
    pins.target_rom_size_bytes = fixtures.size;
    pins.target_rom_sha256 = fixtures.sha256;
    async function checkFailure(radio, data, en, de) {
        radio.handlers.change();
        customPatch.checked = mode === "hzmp";
        await choose(patchInput, new File([data], "broken." + mode));
        function check(message) {
            assert.equal(result.textContent, message);
            assert.equal(result.dataset.state, "error");
            assert.equal(document.activeElement, result);
            assert.equal(download.hidden, true);
        }
        for (const initial of ["en", "de"]) {
            switchLanguage(initial);
            assemble.focus();
            await assemble.handlers.click();
            check(initial === "en" ? en : de);
            switchLanguage(initial === "en" ? "de" : "en");
            check(initial === "en" ? de : en);
            switchLanguage(initial);
            check(initial === "en" ? en : de);
        }
    }
    await checkFailure(radios[0], Buffer.from(fixtures.badStream, "hex"),
        "The HZMP patch is invalid or damaged. Select an intact .hzmp file for beta-3.6.0.",
        "Der HZMP-Patch ist ungültig oder beschädigt. Wähle eine intakte .hzmp-Datei für beta-3.6.0.");
    const broken = Buffer.from(fixtures.bps, "hex");
    broken[broken.length - 1] ^= 1;
    await checkFailure(radios[1], broken,
        "The BPS patch is invalid or damaged. Select an intact .bps file for beta-3.6.0.",
        "Der BPS-Patch ist ungültig oder beschädigt. Wähle eine intakte .bps-Datei für beta-3.6.0.");
    pins.target_rom_sha256 = "0".repeat(64);
    await checkFailure(radios[1], Buffer.from(fixtures.bps, "hex"),
        "The patch target does not match beta-3.6.0. Select the patch for this release.",
        "Das Patch-Ziel stimmt nicht mit beta-3.6.0 überein. Wähle den Patch für diese Version.");
""", {
            "size": len(TARGET),
            "sha256": hashlib.sha256(TARGET).hexdigest(),
            "badStream": wire(manifest, zlib.compress(actions)[:-1], hzmp.ZLIB).hex(),
            "bps": bps.create_bps(SOURCES[0], TARGET).hex(),
        })

    def test_browser_rejects_oversized_files_before_array_buffer(self):
        self.run_standalone_dom(r"""
const limit = 64 * 2 ** 20;
const noRead = () => { throw new Error("arrayBuffer() was called"); };
const sizeError = /Patch exceeds the 64 MiB stored size limit/;
function checkSelectionError(en, de) {
    for (const lang of ["en", "de", "en"]) {
        language.value = lang;
        language.handlers.change();
        assert.match(patchStatus.textContent, lang === "de" ? de : en);
        assert.equal(patchStatus.dataset.state, "error");
        assert.equal(assemble.disabled, true);
    }
}
    assert.equal(patches.get("hzmp").name, HOSTED_HZMP_PATCH.filename);
    assert.equal(await patches.get("hzmp").text(), "HZMP1");
    assert.equal(document.querySelector("#horizon-bundle").textContent, "");
    assert.equal(patchStatus.textContent, "Included · English ROM");
    assert.equal(patchStatus.dataset.state, "ok");
    for (const entry of roms.values()) {
        entry.verified = true;
        entry.file = new File(["fixture"], "fixture.gba");
    }
    const sample = format => Buffer.from(fixtures[format], "hex");
    await choose(patchInput, new File([sample("hzmp")], "renamed.hzmp"));
    await assemble.handlers.click();
    assert.match(result.textContent, /Official bundle SHA-256 mismatch/);
    assert.equal(document.activeElement, result);
    assert.equal(assemble.disabled, false);
    language.value = "de";
    language.handlers.change();
    assert.match(result.textContent, /Prüfsumme/);
    assert.equal(result.dataset.state, "error");
    language.value = "en";
    language.handlers.change();
    assert.match(result.textContent, /Official bundle SHA-256 mismatch/);
    const official = HorizonCodecs.applyOfficial;
    HorizonCodecs.applyOfficial = async () => Uint8Array.of(1,2,3);
    assemble.focus();
    await assemble.handlers.click();
    assert.equal(document.activeElement, download);
    assert.equal(result.dataset.state, "ok");
    language.handlers.change();
    assert.equal(result.dataset.state, "ok");
    HorizonCodecs.applyOfficial = official;
    customPatch.checked = true;
    await assemble.handlers.click();
    assert.doesNotMatch(result.textContent, /Official bundle/);
    assert.equal(result.dataset.state, "error");
    customPatch.checked = false;
    for (const radio of radios) {
        radio.handlers.change();
        const header = sample(radio.value);
        if (radio.value === "hzmp") {
            // Model a full 64 MiB container without allocating or reading its payload.
            const manifestEnd = 12 + header.readUInt32LE(8);
            header.writeUInt32LE(limit - manifestEnd - 4 - 36, manifestEnd);
        }
        const file = {name: "patch." + radio.value, size: limit, arrayBuffer: noRead,
            slice: (start, end) => new Blob([header.subarray(start, end)])};
        for (const entry of roms.values()) entry.verified = true;
        await choose(patchInput, file);
        assert.equal(assemble.disabled, false);
        file.size++;
        await assemble.handlers.click();
        assert.match(result.textContent, sizeError);
        assert.equal(result.dataset.state, "error");
        await choose(patchInput, file);
        assert.match(patchStatus.textContent, sizeError);
        assert.equal(patchStatus.dataset.state, "error");
        assert.equal(assemble.disabled, true);
        checkSelectionError(sizeError, /Der Patch ist größer als 64 MiB/);
        await choose(patchInput, {...file, size: limit});
        language.handlers.change();
        assert.equal(patchStatus.textContent, file.name);
        assert.equal(patchStatus.dataset.state, radio.value === "hzmp" ? "ok" : "");
        assert.equal(assemble.disabled, false);
    }
    // Keep distinct errors in the two modes, then replace each independently.
    radios[0].handlers.change();
    await choose(patchInput, {name: "large.hzmp", size: limit + 1, arrayBuffer: noRead});
    radios[1].handlers.change();
    assert.equal(patchStatus.textContent, "patch.bps");
    assert.equal(assemble.disabled, false);
    document.querySelector("#patch-slot").handlers.drop({preventDefault() {}, dataTransfer: {files: [{}, {}]}});
    for (const radio of radios) {
        radio.handlers.change();
        if (radio.value === "hzmp") checkSelectionError(sizeError, /größer als 64 MiB/);
        else checkSelectionError(/Drop one patch at a time/, /Lege nur einen Patch ab/);
        const replacement = new File([sample(radio.value)], "replacement." + radio.value);
        await choose(patchInput, replacement);
        assert.equal(patchStatus.textContent, replacement.name);
        assert.equal(patchStatus.dataset.state, radio.value === "hzmp" ? "ok" : "");
        assert.equal(assemble.disabled, false);
    }
    let rejectRead;
    await choose(patchInput, {name: "pending.bps", size: 1024, slice: () => new Blob([sample("bps")]), arrayBuffer() {
        return new Promise((resolve, reject) => { rejectRead = reject; });
    }});
    const pending = assemble.handlers.click();
    assert.equal(language.disabled, true);
    assert.equal(progress.hidden, false);
    assert.equal(useIncluded.disabled, true);
    const rom = roms.get("emerald");
    const check = rom.check;
    rom.file = {};
    rom.verified = false;
    rom.check = () => assert.fail("Language change restarted verification during assembly");
    language.handlers.change();
    rejectRead(new Error("Read interrupted"));
    await pending;
    assert.match(result.textContent, /Could not read the file/);
    assert.equal(language.disabled, false);
    assert.equal(progress.hidden, true);
    assert.equal(useIncluded.disabled, false);
    rom.check = check;
    const zip = new File([Buffer.from("504b0304", "hex")], "archive.zip");
    zip.arrayBuffer = noRead;
    await rom.check(zip);
    assert.match(rom.row.querySelector(".verification").textContent, /Extract the ZIP first/);
    assert.equal(rom.verified, false);
""", {"hzmp": create().hex(), "bps": bps.create_bps(SOURCES[0], TARGET).hex()})

    def test_extracted_browser_codecs_match_python_and_reject_wrong_inputs(self):
        html = HTML.read_text(encoding="utf-8")
        codecs = re.search(r'<script id="horizon-codecs">(.*?)</script>', html, re.S)[1]
        source, target, signed = signed_bps_fixture()
        self.assertEqual(bps.apply_bps(source, signed), target)
        manifest, actions = parts(create(hzmp.RAW))
        fixture = {
            "sources": [data.hex() for data in SOURCES],
            "target": TARGET.hex(),
            "raw": create(hzmp.RAW).hex(),
            "compressed": create().hex(),
            "retail_branch": create(custom=False).hex(),
            "bad_trailer": changed(create(), -1).hex(),
            "bad_actions": wire(manifest, action(hzmp.SOURCE_COPY, 4, 0, 1) + actions).hex(),
            "bad_zlib": wire(manifest, zlib.compress(actions)[:-1], hzmp.ZLIB).hex(),
            "bps": bps.create_bps(SOURCES[0], TARGET, b"browser parity").hex(),
            "signed_source": source.hex(),
            "signed_target": target.hex(),
            "signed_patch": signed.hex(),
            "pins": PINS,
        }
        script = codecs + r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
if (!globalThis.crypto) globalThis.crypto = require("node:crypto").webcrypto;
const fixtures = JSON.parse(fs.readFileSync(0, "utf8"));
const bytes = text => Buffer.from(text, "hex");
const inputs = fixtures.sources.map(bytes);
const target = bytes(fixtures.target);
const { applyHzmp, applyBps, applyCustom } = HorizonCodecs;
(async () => {
    for (const name of ["raw", "compressed"]) {
        const bundle = bytes(fixtures[name]);
        assert.deepEqual(Buffer.from(await applyHzmp(inputs, bundle)), target);
        for (const [slot, rom] of inputs.entries()) {
            const wrong = [...inputs];
            wrong[slot] = Buffer.from(rom);
            wrong[slot][rom.length - 1] ^= 1;
            await assert.rejects(applyHzmp(wrong, bundle), /SHA-1 mismatch/);
        }
    }
    await assert.rejects(applyHzmp(inputs, bytes(fixtures.bad_trailer)), /Patch SHA-256/);
    await assert.rejects(applyHzmp(inputs, bytes(fixtures.bad_actions)), /SourceCopy exceeds/);
    await assert.rejects(applyHzmp(inputs, bytes(fixtures.bad_zlib)), /zlib stream/);
    assert.deepEqual(Buffer.from(applyBps(inputs[0], bytes(fixtures.bps))), target);
    assert.deepEqual(Buffer.from(applyBps(bytes(fixtures.signed_source), bytes(fixtures.signed_patch))),
        bytes(fixtures.signed_target));
    const wrong = Buffer.from(inputs[0]);
    wrong[wrong.length - 1] ^= 1;
    assert.throws(() => applyBps(wrong, bytes(fixtures.bps)), /source CRC32 mismatch/);
    await assert.rejects(applyCustom("hzmp", inputs, bytes(fixtures.compressed), fixtures.pins, "fixture.gba"),
        /custom test inputs/);
    await assert.rejects(applyCustom("bps", [inputs[0]], bytes(fixtures.bps), fixtures.pins, "fixture.gba"),
        /wrong size/);
    // Exercise both successful policy paths with local fixture pins.
    const crypto = require("node:crypto");
    const checksum = (algorithm, data) => crypto.createHash(algorithm).update(data).digest("hex");
    const testPins = {
        ...fixtures.pins,
        target_rom_size_bytes: target.length,
        target_rom_sha256: checksum("sha256", target),
        sources: fixtures.pins.sources.map((pin, index) => ({
            ...pin, size_bytes: inputs[index].length, sha1: checksum("sha1", inputs[index])
        }))
    };
    assert.deepEqual(Buffer.from(await applyCustom("hzmp", inputs, bytes(fixtures.retail_branch),
        testPins, "fixture.gba")), target);
    assert.deepEqual(Buffer.from(await applyCustom("bps", [inputs[0]], bytes(fixtures.bps),
        testPins, "fixture.gba")), target);
    testPins.target_rom_sha256 = "0".repeat(64);
    await assert.rejects(applyCustom("hzmp", inputs, bytes(fixtures.retail_branch), testPins, "fixture.gba"),
        /target differs/);
    await assert.rejects(applyCustom("bps", [inputs[0]], bytes(fixtures.bps), testPins, "fixture.gba"),
        /does not match the beta-3.6.0 SHA-256/);
})().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
"""
        with tempfile.TemporaryDirectory() as temporary:
            entry = Path(temporary) / "browser-parity.cjs"
            entry.write_text(script, encoding="utf-8")
            result = subprocess.run([NODE, str(entry)], input=json.dumps(fixture), capture_output=True,
                                    text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_patcher_mjs_dual_language_dom_suite(self):
        result = subprocess.run(
            [NODE, str(ROOT / "patcher/test_patcher.mjs")],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("all dual-language web & offline DOM tests passed", result.stdout)


if __name__ == "__main__":
    unittest.main()
