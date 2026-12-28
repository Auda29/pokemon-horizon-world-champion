"""Host verification of the GBA save ABI, regional progress and entry rules."""

from __future__ import annotations

import ctypes
import os
import struct
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GBA = ROOT / "engine/gba"
# The pre-title renderer depends on the GBA engine and has no host implementation.
HOST_SOURCES = sorted(p for p in GBA.glob("horizon_gba_*.c") if p.name != "horizon_gba_intro.c")
PATCH = ROOT / "patches/gba/01_save_and_world.patch"
RECORD_BYTES = 1024
Record = ctypes.c_uint8 * RECORD_BYTES


def compile_c(*args: str | Path) -> None:
    subprocess.run(
        [os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
         f"-I{GBA / 'include'}", *args],
        check=True,
    )


def seal_record(data: bytearray) -> None:
    struct.pack_into("<I", data, 8, zlib.crc32(data[:8] + data[12:]))


class GbaSaveWorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.temp = Path(temp.name)
        library = cls.temp / "horizon_save.so"
        compile_c("-shared", "-fPIC", GBA / "horizon_gba_save.c", GBA / "horizon_gba_world.c",
                  "-o", library)
        cls.codec = ctypes.CDLL(str(library))
        cls.codec.HorizonSave_InitBuffer.argtypes = [ctypes.POINTER(ctypes.c_uint8), ctypes.c_uint8]
        cls.codec.HorizonSave_InitBuffer.restype = None
        cls.codec.HorizonSave_ValidateBuffer.argtypes = [ctypes.POINTER(ctypes.c_uint8)]
        cls.codec.HorizonSave_ValidateBuffer.restype = ctypes.c_int
        cls.codec.HorizonSave_UpdateCrc.argtypes = [ctypes.POINTER(ctypes.c_uint8)]
        cls.codec.HorizonSave_UpdateCrc.restype = None

    def init_record(self, region: int = 2) -> bytearray:
        data = bytearray(RECORD_BYTES)
        self.codec.HorizonSave_InitBuffer(Record.from_buffer(data), region)
        return data

    def validate(self, data: bytearray) -> int:
        return self.codec.HorizonSave_ValidateBuffer(Record.from_buffer(data))

    def test_exact_little_endian_abi_and_ieee_crc32(self) -> None:
        for region in range(4):
            with self.subTest(region=region):
                expected = bytearray(RECORD_BYTES)
                struct.pack_into("<4sHHIBBH", expected, 0, b"HZSV", 3, RECORD_BYTES, 0, region, 0, 1)
                for row in range(4):
                    start = 16 + 96 * row + 36
                    expected[start:start + 32] = b"\xff" * 32
                seal_record(expected)
                self.assertEqual(self.init_record(region), expected)
                self.assertEqual(self.validate(expected), 0)

        data = self.init_record()
        data[1023] = 0x80
        self.assertEqual(self.validate(data), -4)
        expected = data.copy()
        seal_record(expected)
        self.codec.HorizonSave_UpdateCrc(Record.from_buffer(data))
        self.assertEqual(data, expected)
        self.assertEqual(self.validate(data), 0)

    def test_validation_distinguishes_corruption_and_incompatible_version(self) -> None:
        for offset, value, seal, result in (
            (0, 0, False, -1),
            (4, 4, False, -4),
            (4, 4, True, -2),
            (6, 1, True, -3),
            (8, self.init_record()[8] ^ 1, False, -4),
            (12, 4, True, -5),
            (13, 8, True, -5),
            (14, 2, True, -5),
            (17, 1, True, -5),
            (16 + 96 * 3 + 68, 1, True, -5),
            (400, 2, True, -5),
            (405, 8, True, -5),
            (406, 1, True, -5),
            (511, 1, True, -5),
        ):
            with self.subTest(offset=offset, value=value, seal=seal):
                data = self.init_record()
                data[offset] = value
                if seal:
                    seal_record(data)
                self.assertEqual(self.validate(data), result)

        data = self.init_record()
        struct.pack_into("<I", data, 52, 0x03000001)  # Hoenn truck in the Johto bank.
        seal_record(data)
        self.assertEqual(self.validate(data), -5)
        data = self.init_record()
        struct.pack_into("<II", data, 244, 0x03000001, 0x03000001)
        seal_record(data)
        self.assertEqual(self.validate(data), -5)

    def test_unknown_versions_use_both_bytes_and_require_a_valid_envelope(self) -> None:
        for version in (0, 1, 2, 4, 0x103, 0xffff):
            with self.subTest(version=version):
                data = self.init_record()
                struct.pack_into("<H", data, 4, version)
                data[12] = 255  # Unknown payloads must not be interpreted as version 3.
                self.assertEqual(self.validate(data), -4)
                seal_record(data)
                self.assertEqual(self.validate(data), -2)
                data[-1] ^= 1
                self.assertEqual(self.validate(data), -4)

    def test_sealed_v2_envelope_is_protected(self) -> None:
        legacy = self.init_record()[:512]
        struct.pack_into("<HH", legacy, 4, 2, len(legacy))
        struct.pack_into("<H", legacy, 14, 0)  # v2 reserved these bytes.
        seal_record(legacy)
        self.assertEqual(struct.unpack_from("<I", legacy, 8)[0], 0x39137F69)
        data = legacy + bytearray(b"\xA5" * 512)
        self.assertEqual(self.validate(data), -2)
        data[511] ^= 1
        self.assertEqual(self.validate(data), -4)

        for length in (12, 510, 1028):
            with self.subTest(length=length):
                struct.pack_into("<H", data, 6, length)
                self.assertEqual(self.validate(data), -3)

        struct.pack_into("<H", legacy, 4, 3)
        seal_record(legacy)
        self.assertEqual(self.validate(legacy + bytearray(512)), -3)

    def test_live_save_world_and_entry_core(self) -> None:
        harness = self.temp / "horizon_save_test"
        compile_c("-DHORIZON_HOST_TEST", *HOST_SOURCES,
                  ROOT / "tests/gba_native/test_horizon_save.c", "-o", harness)
        subprocess.run([harness], check=True)

    def test_m5_party_bounds_and_v3_ledger(self):
        bridge = self.temp / "save_bridge.c"
        bridge.write_text('#include "horizon_gba_save.c"\nu8 *TestSaveBytes(void) { return sHostSave; }\n')
        harness = self.temp / "m5_safety"
        compile_c("-DHORIZON_HOST_TEST", "-DHORIZON_M5_WORLD", f"-I{GBA}", bridge,
                  *(p for p in HOST_SOURCES if p.name != "horizon_gba_save.c"),
                  ROOT / "tests/gba_native/test_horizon_save.c", "-o", harness)
        subprocess.run([harness], check=True)

    def test_patch_stays_within_upstream_file_contract(self) -> None:
        output = subprocess.check_output(["git", "apply", "--numstat", PATCH], cwd=ROOT, text=True)
        self.assertEqual(
            sorted(line.split("\t")[2] for line in output.splitlines()),
            [
                "include/battle_setup.h", "include/global.h", "include/save.h",
                "src/battle_setup.c", "src/debug.c", "src/event_data.c",
                "src/gym_leader_rematch.c", "src/hall_of_fame.c",
                "src/main_menu.c", "src/match_call.c", "src/new_game.c",
                "src/reload_save.c", "src/save.c", "src/title_screen.c", "src/trade.c",
                "src/vs_seeker.c",
            ],
        )


if __name__ == "__main__":
    unittest.main()
