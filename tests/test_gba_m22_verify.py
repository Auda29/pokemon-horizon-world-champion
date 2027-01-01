"""Asset-free checks for advanced save corruption and release/language coverage."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch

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

    def test_seed_finishes_the_prologue_in_every_region(self):
        game = Mock(pier_ids=probe.WorldGame.pier_ids, symbols={"ScrCmd_createmon": 0})
        game.record.return_value = bytes(1024)
        game.blocks.return_value = (0, 0)
        probe.seed_career(game)
        record = game.write.call_args.args[1]
        for region in range(4):
            self.assertTrue(record[probe.region_offset(region) + 4 + 228 // 8] & (1 << (228 % 8)))

    def test_cold_and_recovered_careers_board_at_each_captain(self):
        for generation, status in ((2, 1), (1, 255)):
            with self.subTest(generation=generation), patch.object(probe, "cartridge") as cartridge, \
                    patch.object(probe, "menu_status", return_value=(status, generation)), \
                    patch.object(probe, "continue_recovery") as recover, patch.object(probe, "progress") as progress:
                game = Mock(piers=probe.WorldGame.piers)
                game.record.return_value = b"save"
                private = Mock()
                private.with_suffix.return_value.read_bytes.return_value = b"battery"
                cartridge.return_value.__enter__.return_value = (game, None, private)
                progress.return_value = {"hzsv": b"save".hex(), "save_counter": generation}
                probe.cold_load(None, {}, None, b"battery", progress.return_value)
                if generation == 1:
                    recover.assert_called_once_with(game, 1)
                else:
                    game.gba.press.assert_called_once_with(probe.A)
                crossings = [(probe.JOHTO, probe.KANTO), (probe.KANTO, probe.HOENN),
                             (probe.HOENN, probe.SINNOH), (probe.SINNOH, probe.JOHTO)]
                self.assertEqual([c for c in game.mock_calls if c[0] in ("at", "sail")],
                                 [action for a, b in crossings for action in
                                  (call.at(game.piers[a]), call.sail(a, b, first=False))])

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
