"""Host regressions for the linked Continue tables and instruction-level stack guard."""

import contextlib
import ctypes
import io
import json
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]


class ContinueProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import gba_m182_verify
            cls.probe = gba_m182_verify
        finally:
            sys.path.pop(0)

    def test_map_geometry_and_scripted_layouts_agree_in_both_inspectors(self):
        def table(path):
            src = (ROOT / path).read_text()
            literal, = re.findall(r"const continueMaps = (\[.*?\]);", src, re.DOTALL)
            off_map, = re.findall(r"const offMapWarpEvents = (\[.*?\]);", src)
            self.assertEqual(tuple(map(tuple, json.loads(off_map))), self.probe.OFF_MAP_EVENTS)
            return json.loads(literal)

        maps = table("docs/patcher-app.js")
        self.assertEqual(maps, table("patcher/horizon-patcher.html"))
        self.assertEqual(len(maps), 85)
        live = {(g, n): row for g, group in enumerate(maps) for n, row in enumerate(group) if row}
        self.assertEqual(len(live), 1358)
        self.assertEqual(sum(group.count(None) for group in maps), 226)
        self.assertTrue(all(len(group) <= 128 for group in maps))
        for default, warps, width, height, *extra in live.values():
            self.assertTrue(0 <= warps <= 128 and width > 0 and height > 0)
            self.assertTrue(all(0 < layout <= 1435 for layout in [default, *extra]))
            self.assertNotIn(default, extra)
        variants = tuple((g, n, layout) for (g, n), row in live.items() for layout in row[4:])
        self.assertEqual(variants, self.probe.LAYOUT_VARIANTS)

    def rotated_flash(self):
        p = self.probe
        flash = bytearray(p.FLASH_BYTES)
        for index in range(14):
            offset = ((index + 3) % 14 + 14)*4096
            sector = memoryview(flash)[offset:offset+4096]
            if index == 1:
                # Petalburg, layout 1, all auxiliary warps inactive.
                struct.pack_into("<H", sector, 0x32, 1)
            elif index == 4:
                record = sector[0x3340 - 3*3968:2240]
                struct.pack_into("<4sHHIBBH", record, 0, b"HZSV", 3, 1024, 0, 1, 0, 1)
                for bank in range(4):
                    start = 16 + bank*96 + 36
                    record[start:start+32] = b"\xff" * 32
                struct.pack_into("<I", record, 8, zlib.crc32(record[:8].tobytes() + record[12:].tobytes()))
            # Unused tails are zero in this synthetic, rotated generation.
            total = sum(struct.unpack_from("<992I", sector)) & 0xffffffff
            struct.pack_into("<HHII", sector, 4084, index, (total + (total >> 16)) & 65535, 0x08012025, 1)
        return flash

    @unittest.skipUnless(shutil.which("node"), "Node is required for the two save inspectors")
    def test_both_inspectors_select_the_expected_generation_for_every_native_fixture(self):
        p = self.probe
        flash = self.rotated_flash()
        labels = {1: "horizon", 2: "invalid", 3: "unsupported", 255: "horizon"}
        cases = [(str(edit), p.candidate(flash, **edit).hex(), labels[status], counter)
                 for edit, status, counter in p.slot_cases(34*256, 451, 1435)]
        with contextlib.redirect_stdout(io.StringIO()):
            p.check_inspectors(cases)

    def test_rotated_corruption_fixtures_preserve_the_good_slot_and_checksums(self):
        p = self.probe
        flash = self.rotated_flash()
        original = bytes(flash)
        for edit, status, counter in p.slot_cases(34*256, 451, 1435):
            with self.subTest(edit=edit):
                result = p.candidate(flash, **edit)
                self.assertEqual(flash, original)
                self.assertEqual(result[28*4096:], original[28*4096:])
                older = result[14*4096:28*4096]
                if edit.get("single"):
                    self.assertEqual((status, counter), (3, 2) if "version" in edit else (2, 0))
                    self.assertEqual(older, b"\xff" * len(older))
                else:
                    self.assertEqual(older, original[14*4096:28*4096])
                for index, length in ((1, 3968), (4, 2240)):
                    sector = result[(index+3)*4096:(index+4)*4096]
                    total = sum(struct.unpack(f"<{length//4}I", sector[:length])) & 0xffffffff
                    checksum = (total + (total >> 16)) & 65535
                    self.assertEqual(struct.unpack_from("<HHII", sector, 4084),
                                     (index, checksum, 0x08012025, edit.get("generation", 2)))
                record = sector[0x3340 - 3*3968:2240]
                version, size, crc = struct.unpack_from("<HHI", record, 4)
                self.assertEqual(version, edit.get("version", 3))
                self.assertEqual(size, edit.get("record_length", 1024))
                self.assertEqual(crc == zlib.crc32(record[:8] + record[12:size]), not edit.get("bad_crc"))

    def test_sentinel_starts_after_allocated_iwram_only_and_rejects_stale_receipts(self):
        p = self.probe
        elf = bytearray(52 + 4*40)
        elf[:6] = b"\x7fELF\x01\x01"
        struct.pack_into("<I", elf, 32, 52)
        struct.pack_into("<HH", elf, 46, 40, 4)
        # Two live IWRAM sections, a non-allocated section and a ROM section.
        for i, (flags, address, length) in enumerate(((2, 0x03000000, 256), (2, 0x03000100, 512),
                                                      (0, 0x03007000, 2048), (2, 0x08000000, 8192))):
            struct.pack_into("<IIII", elf, 52 + i*40 + 8, flags, address, 0, length)
        self.assertEqual(p.stack_start(elf, 768), 0x03000300)
        for reported in (764, 772):
            with self.assertRaisesRegex(ValueError, "stale receipt"):
                p.stack_start(elf, reported)
        used = p.SP - 0x03000000 - 1023
        struct.pack_into("<I", elf, 52 + 40 + 20, used - 256)
        with self.assertRaisesRegex(ValueError, "Unsafe IWRAM"):
            p.stack_start(elf, used)

    def test_native_monitor_captures_transient_system_and_banked_lows_separately(self):
        p = self.probe
        with tempfile.TemporaryDirectory() as directory:
            monitor = p.build_monitor(Path(directory))
            for mode, ahead in ((0x1f, 4), (0x3f, 2)):
                with self.subTest(mode=mode):
                    regs = (ctypes.c_uint32 * 17)()
                    sample = (ctypes.c_uint32 * len(p.EMPTY_SAMPLE))(*p.EMPTY_SAMPLE)
                    trace = [(0x12, p.IRQ_SP-88), (0x13, p.IRQ_SP+32), (mode, p.SP-64), (mode, p.SP-4),
                             (0x12, p.IRQ_SP), (0x13, p.IRQ_SP+64)]
                    pos = 0

                    @ctypes.CFUNCTYPE(None, ctypes.c_void_p)
                    def step(_):
                        nonlocal pos
                        regs[16], regs[13] = trace[pos]
                        regs[14], regs[15] = 0x08001111 + pos, 0x08002000 + pos*4 + ahead
                        pos += 1

                    @ctypes.CFUNCTYPE(ctypes.c_uint32, ctypes.c_void_p)
                    def frame(_):
                        return int(pos == len(trace))

                    monitor(None, regs, step, frame, sample)
                    self.assertEqual(tuple(sample), (p.SP-64, 0x08002008, 0x08001113, p.IRQ_SP-88, p.IRQ_SP+32))

    def test_stack_guard_checks_both_watermarks_and_keeps_the_boot_sentinel(self):
        p = self.probe
        stack = p.Stack.__new__(p.Stack)
        stack.start = p.SP - 4096
        stack.paint = bytes(4096)
        memory = bytearray(stack.paint)
        stack.gba = SimpleNamespace(read=lambda address, size: bytes(memory))
        stack.sample = (ctypes.c_uint32 * len(p.EMPTY_SAMPLE))(stack.start+1024, 1, 2, p.IRQ_SP-88, p.IRQ_SP+32)
        memory[1024] = 1
        with contextlib.redirect_stdout(io.StringIO()):
            stack.check("exact threshold")
        self.assertEqual(tuple(stack.sample), p.EMPTY_SAMPLE)
        self.assertEqual(memory[1024], 1)
        for irq, svc in ((p.SP-4, p.IRQ_SP+32), (p.IRQ_SP, p.IRQ_SP-4),
                         (p.IWRAM_END, p.IRQ_SP+32), (p.IRQ_SP, p.IWRAM_END)):
            with self.subTest(irq=irq, svc=svc):
                stack.sample[:] = stack.start+1024, 1, 2, irq, svc
                with self.assertRaisesRegex(ValueError, "Banked stack guard failed"):
                    stack.check("overlap or missing sample")
        for gap, untouched in ((4096, 1024), (1023, 1024), (2048, 1023)):
            with self.subTest(gap=gap, untouched=untouched):
                stack.sample[0] = stack.start + gap
                memory[untouched] = 1
                with self.assertRaisesRegex(ValueError, "Stack guard failed"):
                    stack.check("unmeasured or unsafe")
