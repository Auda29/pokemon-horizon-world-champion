"""Asset-free checks for advanced save corruption and release/language coverage."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    import gba_m22_verify as probe
finally:
    sys.path.pop(0)


class AdvancedSaveTests(unittest.TestCase):
    def test_damage_only_changes_rotated_generation_two_party_payload(self):
        battery = bytearray(probe.FLASH_BYTES)
        for rotation in range(14):
            with self.subTest(rotation=rotation):
                for i in range(28):
                    struct.pack_into("<HHII", battery, i * 4096 + 4084,
                                     (i - rotation) % 14, 0, 0x08012025, 2 if i < 14 else 1)
                original = bytes(battery)
                damaged = probe.damage_newest(battery)
                self.assertEqual(original, battery)
                expected = bytearray(original)
                expected[((rotation + 1) % 14) * 4096 + 0x238] ^= 1
                self.assertEqual(damaged, expected)
        with self.assertRaisesRegex(ValueError, "generation 2"):
            probe.damage_newest(bytes(probe.FLASH_BYTES))

    def test_each_upgrade_and_both_current_swaps_load_good_and_recovered_saves(self):
        with tempfile.TemporaryDirectory() as work:
            roms = [Path(work) / f"{version}-{lang}.gba" for version in ("old", "new") for lang in ("en", "de")]
            for rom in roms:
                rom.with_suffix(".elf").touch()
            previous, current = roms[:2], roms[2:]
            reads = []
            battery = bytearray(probe.FLASH_BYTES)
            struct.pack_into("<HHII", battery, 4084, 1, 0, 0x08012025, 2)

            def run(action, rom, ids, out, *args):
                if action == probe.write_career:
                    return battery, {1: (rom, 1), 2: (rom, 2)}
                self.assertIs(action, probe.cold_load)
                data, (writer, generation) = args
                self.assertEqual(data == battery, generation == 2)
                reads.append((writer, rom, generation))

            with patch.object(probe, "elf_symbols"), patch.object(probe, "check_inspectors"), \
                    patch.object(probe, "fresh_process", run), patch("builtins.print"):
                probe.verify(previous, current)
            self.assertCountEqual(reads, [(writer, reader, generation)
                                          for writer in roms for reader in current if writer != reader
                                          for generation in (1, 2)])
