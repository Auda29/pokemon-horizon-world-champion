"""Asset-free regressions for M5 dialogue bindings and the linked bytecode reader."""

from pathlib import Path
import struct
import sys
import unittest

from tools.ds_to_gba import johto_m84a_content as johto, johto_m84b_dialogue as reception
from tools.ds_to_gba import kanto_m83a_content as kanto, sinnoh_m85a_content as sinnoh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    import gba_m104_verify as verify
finally:
    sys.path.pop(0)


BASE = verify.ROM_START
OPS = {"SCR_OP_" + key: value for key, value in {
    "END": 2, "RETURN": 3, "CALL": 4, "GOTO": 5, "GOTO_IF": 6, "CALL_STD": 9,
    "LOAD_WORD": 15, "TRAINERBATTLE": 92,
}.items()}


class LinkedScripts(unittest.TestCase):
    def setUp(self):
        self.data = bytearray(512)
        self.scripts = verify.Scripts(self.data, OPS)

    def put(self, offset, fmt, *values):
        struct.pack_into("<" + fmt, self.data, offset, *values)

    def message(self, offset, text):
        self.put(offset, "BBIBBB", 15, 0, BASE + text, 9, 2, 2)

    def test_branch_override_call_return_and_alias(self):
        self.put(0, "BI", 5, BASE + 16)
        self.put(16, "BI", 4, BASE + 64)
        self.message(21, 256)
        self.put(64, "BBIB", 6, 1, BASE + 80, 3)
        self.put(80, "BI", 5, BASE + 96)
        self.message(96, 300)
        self.assertEqual(self.scripts.messages(BASE), [BASE + 300, BASE + 256])

    def test_cycle_and_invalid_target_fail_closed(self):
        for addr in (BASE, BASE + 512):
            self.put(0, "BI", 5, addr)
            with self.assertRaises(ValueError):
                self.scripts.messages(BASE)
        self.put(0, "B", 255)
        with self.assertRaisesRegex(ValueError, "Unknown dialogue"):
            self.scripts.messages(BASE)

    def test_battle_uses_real_revisit_even_if_symbol_is_different(self):
        self.put(16, "BBBHII", 92, 0x24, 0, 863, BASE + 256, BASE + 300)
        self.put(16 + 41, "BI", 5, BASE + 96)
        self.message(96, 400)
        for start, text in ((256, b"\xbb\xff"), (300, b"\xbc\xfe\xbd\xff"), (400, b"\xbc\x00\xbd\xff")):
            self.data[start:start + len(text)] = text
        tid, pointers = self.scripts.battle(BASE + 16)
        self.assertEqual((tid, pointers), (863, (BASE + 256, BASE + 300, BASE + 400)))
        seen = {}
        with self.assertRaisesRegex(ValueError, "Duplicate dialogue"):
            for ptr in pointers:
                lines = verify.dialogue_lines(self.data[ptr - BASE:])
                text = b" ".join(lines).replace(b"\0", b" ").decode("latin-1")
                verify.register(seen, text, ptr)

    def test_double_refusal_is_required_and_follows_revisit(self):
        self.put(0, "BBBHII", 92, 0x25, 0, 1162, BASE + 200, BASE + 240)
        self.message(41, 280)
        with self.assertRaises(ValueError):
            self.scripts.battle(BASE)
        self.put(36, "I", BASE + 320)
        self.assertEqual(self.scripts.battle(BASE), (1162, tuple(BASE + i for i in (200, 240, 280, 320))))
        self.put(1, "B", 0x24)
        with self.assertRaises(ValueError):
            self.scripts.battle(BASE)

    def test_linked_font_width_and_controls(self):
        font = bytes([8] * 256)
        self.assertEqual(verify.measure(b"\xbb" * 26 + b"\xfb\xbc", font, "fits"), [208, 8])
        for bad in (b"\xbb" * 27, b"\xbb\xfa", b"\xfd\x01", b"\xfc"):
            with self.assertRaises(ValueError):
                verify.measure(bad, font, "overflow")


class DialogueContent(unittest.TestCase):
    def test_sibling_residents_do_not_share_a_script(self):
        seen = {}
        for room, lines in kanto.INDOOR_RESIDENTS.items():
            if any(name in room for name in ("Condominiums", "SSAnne", "SafariZone", "PokemonCenter", "Mart", "MtMoon")):
                for text in lines:
                    verify.register(seen, text, room)
        self.assertEqual(len(seen), 118)
        self.assertEqual(set(sinnoh.MINE_MACHOP), {4, 5, 6})
        for lid, text in sinnoh.MINE_MACHOP.items():
            verify.register(seen, text, lid)
        with self.assertRaisesRegex(ValueError, "Duplicate dialogue"):
            verify.register(seen, text.upper().replace(" ", "\n"), "rewrapped")

    def test_all_ordinary_trainers_have_three_individual_lines(self):
        seen = {}
        for region, content in (("Johto", johto), ("Kanto", kanto), ("Sinnoh", sinnoh)):
            if region == "Kanto":
                self.assertEqual(content.TRAINER_LINES.keys(), set(range(940, 977)))
                self.assertEqual(verify.TRAINERS[region], set(range(979, 1201)))
            elif region == "Johto":
                self.assertEqual(content.TRAINER_LINES.keys(), {*range(858, 864), *range(2933, 2970), *range(2982, 2989)})
                self.assertEqual(verify.TRAINERS[region], {*range(858, 864), *range(2982, 3152)})
            else:
                self.assertEqual(content.TRAINER_LINES.keys(), set(range(1972, 2028)))
                self.assertEqual(verify.TRAINERS[region], {*range(1967, 1972), *range(2028, 2371)})
                self.assertTrue(verify.TRAINERS[region].isdisjoint(content.TRAINER_LINES))
            for tid, lines in content.TRAINER_LINES.items():
                self.assertEqual(len(lines), 3)
                for text in lines:
                    verify.register(seen, text, tid)
        self.assertEqual(len(seen), 429)

    def test_only_kanto_theft_allows_a_missing_ball(self):
        seen = {}
        for aide, states in kanto.OAK_AIDES.items():
            self.assertEqual(set(states), {"Guest", "Before", "Partner", "Theft"})
            for state, words in states.items():
                verify.register(seen, words, (aide, state))
                self.assertEqual("missing" in words.lower(), (aide, state) == (3, "Theft"))
        self.assertEqual(len(seen), 12)

    def test_desk_roles_coverage_and_no_trail_directions(self):
        seen = {}
        for town, desks in reception.RECEPTION.items():
            self.assertEqual(len(desks), 3)
            for i, words in enumerate(desks):
                verify.check_desk(words, i)
                verify.register(seen, words, town)
        self.assertEqual(len(seen), 30)
        for room, desks in sinnoh.RECEPTION.items():
            self.assertEqual(len(desks), 3 if room.startswith("Sandgem") else 1)
            for words in desks:
                verify.check_service(words)
                verify.register(seen, words, room)
        self.assertEqual(len(seen), 50)
        with self.assertRaises(ValueError):
            verify.check_service("The link facilities are closed.")
        for text in ("The trail ends here.", "Trade Club. Follow the main road.", "Battle Colosseum"):
            with self.assertRaises(ValueError):
                verify.check_desk(text, 0)
