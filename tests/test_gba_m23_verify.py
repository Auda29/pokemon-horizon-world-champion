"""Asset-free regression tests for M23 cartridge checks."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, call, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    import gba_m23_verify as probe
finally:
    sys.path.pop(0)


class PostgameVerifier(unittest.TestCase):
    def test_linked_guard_must_be_adjacent_and_target_father(self):
        for local_id, gap in ((0, b""), (2, b""), (9, b""), (4, b"\0")):
            with self.subTest(local_id=local_id, gap=gap):
                script = struct.pack("<BHH", 22, 0x800F, local_id) + gap + struct.pack("<BBBH", 92, 0x54, 0, 3155)
                ids = dict(HorizonM23_Past=0x08000000, HorizonM23_Return=0x08000000+len(script),
                           SCR_OP_SETVAR=22, SCR_OP_TRAINERBATTLE=92)
                with self.assertRaisesRegex(ValueError, "VAR_LAST_TALKED"):
                    probe.audit(ids, Mock(rom=script), "en")

    def test_reveal_checks_both_ewram_targets_for_each_stale_id(self):
        for stale in (0, 2, 9):
            for fault in (None, "alias", "sprite", "movement"):
                with self.subTest(stale=stale, fault=fault):
                    ids = dict(gObjectEvents=0x02000DC0, gSprites=0x0201E60C, EventSnippet_RevealTrainer=0x08001200)
                    game = Mock(symbols=ids)
                    game.visible_actor.return_value = bytes(36)
                    game.object_tile.return_value = None
                    before = bytes(32) + b"\x91\x00\x00\xd5"
                    after = bytes(33) + before[33:] if fault == "alias" else before
                    sprite = b"\x8a" * 7
                    game.gba.read.side_effect = [before, sprite, after, bytes(7) if fault == "sprite" else sprite]
                    game.read.side_effect = [stale, 0x0800120A, 4, stale if fault == "movement" else 4]
                    game.wait.side_effect = lambda condition, *args: self.assertTrue(condition())
                    if fault:
                        with self.assertRaisesRegex(ValueError, "stale local ID|outside the array"):
                            probe.check_reveal(game, stale)
                    else:
                        probe.check_reveal(game, stale)
                        self.assertEqual(game.gba.read.call_args_list, [
                            call(0x02001000, 36), call(ids["gSprites"] + 213*68 + 43, 7)] * 2)

    def test_pichu_gift_rejects_male_wrong_move_empty_pp_or_item(self):
        ids = {"SPECIES_PICHU_SPIKY_EARED": 1023, "ITEM_ZAP_PLATE": 252}
        ids.update({"MOVE_"+name: i for i, name in enumerate(probe.MOVES, 1)})
        for fault in (None, "male", "moves", "pp", "item", "level"):
            with self.subTest(fault=fault):
                data = bytearray(48)
                struct.pack_into("<H", data, 2, 0 if fault == "item" else 252)
                data[20:24] = bytes([1, 2, 3, 0 if fault == "pp" else 4])
                raw = bytearray(100)
                raw[84] = 29 if fault == "level" else 30
                moves = (1, 2, 4, 3) if fault == "moves" else (1, 2, 3, 4)
                mon = (127 if fault == "male" else 126, 0, data, 0, 12, 1023, moves)
                with patch.object(probe, "unpack_mon", return_value=mon):
                    args = raw, ids, "PICHU_SPIKY_EARED", "ZAP_PLATE", 30
                    if fault:
                        self.assertRaises(ValueError, probe.gift, *args)
                    else:
                        probe.gift(*args)

    def test_full_run_uses_all_stale_values_and_cold_native_save(self):
        game, private, out, rom = Mock(), Mock(), Mock(), Mock()
        saved = (b"flash", {"position": (18, 25)}, b"party")
        with patch.object(probe, "load_bundle", return_value=(rom, {"lang": "de"}, {}, None)), \
                patch.object(probe, "audit"), patch.object(probe, "symbols", return_value={}), \
                patch.object(probe, "cartridge") as cartridge, patch.object(probe, "checkpoint"), \
                patch.object(probe, "silver") as silver, patch.object(probe, "time_hint") as hint, \
                patch.object(probe, "past") as past, patch.object(probe, "pichu") as pichu, \
                patch.object(probe, "sinjoh", return_value=saved), patch.object(probe, "fresh_process") as cold, \
                patch("builtins.print"):
            cartridge.return_value.__enter__.return_value = game, None, private
            probe.verify(None, out)
            silver.assert_called_once_with(game)
            hint.assert_called_once_with(game)
            pichu.assert_called_once_with(game)
            self.assertEqual(past.call_args_list, [call(game, 0, win=False), call(game, 2, win=False),
                                                    call(game, 9, win=True)])
            cold.assert_called_once_with(probe.continue_johto_checkpoint, rom, {}, out, "sinjoh-continue",
                                         probe.STAGE, (18, 25), *saved)
