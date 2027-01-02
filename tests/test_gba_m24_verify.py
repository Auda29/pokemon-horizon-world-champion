"""Fault injection for the M24 libmGBA checks, without ROMs or private assets."""
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    import gba_m24_verify as probe
    import gba_m95_verify as world
finally:
    sys.path.pop(0)


class PostgameVerifier(unittest.TestCase):
    def test_battle_zone_flag_owners_have_their_own_topology_pin(self):
        johto = {"HorizonM23_Silver": 1}
        sinnoh = johto | {"HorizonM24_Barry": 1}
        self.assertEqual(world.world_totals(sinnoh), world.world_totals(johto))
        self.assertEqual(world.expected_topology(johto), world.M23_TOPOLOGY)
        self.assertNotEqual(world.M23_TOPOLOGY, world.M24_TOPOLOGY)
        self.assertEqual(world.expected_topology(sinnoh), world.M24_TOPOLOGY)

    def test_tag_requires_both_opponents_partner_flags_and_playing_song(self):
        for fault in (None, "opponent", "other", "team", "partner", "partner party", "multi", "music"):
            with self.subTest(fault=fault):
                g = Mock(symbols={"HorizonM24_Barry": 1, "gTrainerBattleParameter": 0x02000400})
                flags = 0x408049
                fields = dict(gTrainerBattleParameter=3156 if fault == "opponent" else 3159,
                              gBattleTypeFlags=flags ^ (1 if fault == "multi" else 0),
                              gPartnerTrainerId=3172 if fault == "partner" else 3173)
                g.read.side_effect = lambda field, *args: fields[field]
                g.gba.read.return_value = struct.pack("<H", 3157 if fault == "other" else 3160)
                teams = {6: (437, 42, 432), 18: (437, 42, 435), 12: (344, 213, 324)}
                if fault == "team":
                    teams[18] = teams[6]
                if fault == "partner party":
                    teams[12] = (398, 214, 395)
                with patch.object(probe, "roster", side_effect=lambda game, start: teams[start]), \
                        patch.object(probe, "playing", return_value=fault != "music") as playing:
                    if fault:
                        self.assertRaises(ValueError, probe.opponents, g, 3159)
                    else:
                        probe.opponents(g, 3159)
                        playing.assert_called_once_with(g, 725)
                        g.gba.read.assert_called_once_with(0x02000411, 2)

    def test_partner_rejects_placeholder_bad_position_pixels_or_palette(self):
        for fault in (None, "image", "position", "pixels", "palette"):
            with self.subTest(fault=fault):
                g = Mock(symbols={"gTrainerBackPic_HorizonBuck": 0x08001000,
                                  "gTrainerBackPicPalette_HorizonBuck": 0x08004000,
                                  "gSprites": 0x02004000})
                sprite = bytearray(68)
                sprite[62] = 1
                struct.pack_into("<H", sprite, 4, 0x3008)
                struct.pack_into("<I", sprite, 12, 0x08000090)
                struct.pack_into("<hh", sprite, 32, 0 if fault == "position" else 90, 80)
                mem = {(0x02004000, 68): sprite,
                       (0x08000090, 4): struct.pack("<I", 0 if fault == "image" else 0x08001000),
                       (0x08002800, 2048): b"x"*2048, (0x08004002, 30): b"p"*30,
                       (0x06010100, 2048): bytes(2048) if fault == "pixels" else b"x"*2048,
                       (0x05000262, 30): bytes(30) if fault == "palette" else b"p"*30}
                g.gba.read.side_effect = lambda addr, size: mem.get((addr, size), bytes(size))
                if fault:
                    self.assertRaises(ValueError, probe.partner_sprite, g, "Buck")
                else:
                    probe.partner_sprite(g, "Buck")

    def test_heatran_needs_actual_object_and_cleanup_in_current_room(self):
        for fault in (None, "missing", "looker", "hidden", "ledger", "sprite"):
            with self.subTest(fault=fault):
                g = Mock()
                obj = bytearray(36)
                struct.pack_into("<H", obj, 4, 485 if fault == "sprite" else 0x4000 | 485)
                struct.pack_into("<hh", obj, 12, 13, 11)
                g.visible_actor.return_value = obj
                if fault == "missing":
                    g.visible_actor.side_effect = ValueError("No Heatran")
                g.object_tile.side_effect = lambda lid: (7, 5) if lid == 8 and fault == "looker" else None
                with patch.object(probe, "event_flag", return_value=fault == "hidden"), \
                        patch.object(probe, "ledger", return_value=0 if fault == "ledger" else 1 << 20):
                    if fault:
                        self.assertRaises(ValueError, probe.heatran, g, True)
                    else:
                        probe.heatran(g, True)
                        g.visible_actor.assert_called_with(2, (6, 4))
                        g.place.assert_not_called()

    def test_continue_rejects_a_stale_origin_even_at_the_right_current_tile(self):
        g = Mock()
        obj = bytearray(36)
        struct.pack_into("<hh", obj, 16, 22, 27)
        g.visible_actor.return_value = obj
        with self.assertRaisesRegex(ValueError, "stale origin"):
            probe.actors(g, probe.SURVIVAL, (6,))
        struct.pack_into("<hh", obj, 12, 22, 27)
        probe.actors(g, probe.SURVIVAL, (6,))

    def test_german_names_in_both_banks_and_expanded_classes(self):
        start = 0x08000000
        ids = {"HorizonM24_Barry": start, "gTrainers": start, "gBattlePartners": start+330000}
        rom = bytearray(332000)
        for bank, stride, slot, names in (("gTrainers", 3166, 3156, probe.DE[:10]),
                                          ("gBattlePartners", 8, 6, ("Barry", "Avenaro"))):
            for i, name in enumerate(names, slot):
                pos = ids[bank]-start + 52*(stride+i) + 33
                raw = probe.dialogue_bytes(name) + b"\xff"
                rom[pos:pos+len(raw)] = raw
        probe.audit_names(ids, rom, probe.DE)
        for offset, leak in ((52*(3166+3156)+33, "Flint"), (330000+52*15+33, "Buck")):
            broken = rom.copy()
            bad = probe.dialogue_bytes(leak) + b"\xff"
            broken[offset:offset+len(bad)] = bad
            self.assertRaises(ValueError, probe.audit_names, ids, broken, probe.DE)
        self.assertEqual(probe.challenge_text(3156, probe.DE),
                         probe.dialogue_bytes("Top Vier Ignaz und Arenaleiter Volkner möchten kämpfen!"))
        self.assertEqual(probe.challenge_text(3158, probe.DE), probe.dialogue_bytes("RIVALE Barry möchte kämpfen!"))

    def test_linked_dialogue_requires_exact_language_width_and_memory(self):
        for fault in (None, "memory", "mask", "width", "hint", "missing"):
            with self.subTest(fault=fault):
                masks = {probe.FIGHT: 0x7000, probe.SURVIVAL: 0x20, probe.CLUB: 0xF2, probe.CHAMBER: 0xF3}
                if fault == "mask":
                    masks[probe.CHAMBER] &= ~2
                receipt = dict(lang="de", measured=dict(probe.BASELINE),
                               conversion={"m5_world": {"m24": {"continue_masks": masks}}})
                if fault == "memory":
                    receipt["measured"]["ewram_used_bytes"] += 4
                ids = {"gFontNormalLatinGlyphWidths": 0x08000000}
                rom = bytearray([10 if fault == "width" else 4]*256)
                for key, raw in probe.catalog_dialogue("de"):
                    if key == "HorizonM94_BuckText" and fault == "hint":
                        raw = probe.dialogue_bytes("BUCK: Magma Stone!")
                    if key == "HorizonM24_ArrestText" and fault == "missing":
                        continue
                    ids[key] = 0x08000000 + len(rom)
                    rom.extend(raw+b"\xff")
                with patch.object(probe, "audit_names"), patch("builtins.print"):
                    if fault:
                        self.assertRaises(ValueError, probe.audit, receipt, ids, Mock(rom=rom))
                    else:
                        probe.audit(receipt, ids, Mock(rom=rom))

    def test_continue_rejects_source_language_pointer_even_for_hidden_looker(self):
        g = Mock()
        g.blocks.return_value = (0x02001000, 0)
        g.read.return_value = 0x08000800
        g.gba.read32.return_value = 0x08001000
        saved = 0x02001000 + probe.OBJECT_TEMPLATES_OFFSET
        memory = {}
        for lid in (1, 2, 5, 6, 7, 8):
            row = struct.pack("<B15xI4x", lid, 0x08003400+lid)
            offset = 24*(lid-1)
            memory[saved+offset] = memory[0x08001000+offset] = row
        g.gba.read.side_effect = lambda addr, size: memory[addr]
        probe.templates(g, probe.CHAMBER)
        memory[saved+7*24] = struct.pack("<B15xI4x", 8, 0x08001200)
        with self.assertRaisesRegex(ValueError, "#8 stale"):
            probe.templates(g, probe.CHAMBER)

    def test_cold_continue_rejects_changed_party_or_wrong_follower(self):
        for fault in (None, "party", "location", "follower", "spacing"):
            with self.subTest(fault=fault):
                g = Mock()
                ids = {"gParties": 0x02001000}
                g.gba.read.return_value = b"bad" if fault == "party" else b"party"
                g.tile.side_effect = [(16, 21) if fault == "location" else (15, 21),
                                      (16, 21) if fault == "spacing" else (17, 21)]
                g.follower.return_value = 4 if fault == "follower" else 1
                args = "de.gba", ids, None, probe.SURVIVAL, "swap-de", (6,), (15, 21), b"flash", {}, b"party"
                with patch.object(probe, "cartridge") as cartridge, patch.object(probe, "actors"), \
                        patch.object(probe.SaveGame, "continue_game", return_value={}), \
                        patch.object(probe, "templates"), patch.object(probe, "picture"), \
                        patch.object(probe, "unpack_mon", return_value=(0, 0, 0, 0, 0, 1)), patch("builtins.print"):
                    cartridge.return_value.__enter__.return_value = g, None, None
                    if fault:
                        self.assertRaises(ValueError, probe.resume, *args)
                    else:
                        probe.resume(*args)
                        g.visible_actor.assert_called_once_with(0xFE, (16, 21))

    def test_full_run_replays_every_save_on_both_cartridges(self):
        g, out = Mock(), Mock()
        bundles = [("en.gba", {"lang": "en"}, {}, None), ("de.gba", {"lang": "de"}, {}, None)]
        rooms = (probe.FIGHT, probe.SURVIVAL, probe.CHAMBER, probe.CLUB)

        def prepare(game):
            for i, room in enumerate(rooms):
                game.saves.append((room, str(i), (), (1, 2), bytes([i]), {}, b"party"))

        with patch.object(probe, "load_bundle", side_effect=bundles), patch.object(probe, "audit"), \
                patch.object(probe, "symbols", return_value={}), patch.object(probe, "checkpoint"), \
                patch.object(probe, "cartridge") as cartridge, patch.object(probe, "fight", side_effect=prepare), \
                patch.object(probe, "stark") as stark, patch.object(probe, "club"), \
                patch.object(probe, "fresh_process") as cold, patch("builtins.print"):
            cartridge.return_value.__enter__.return_value = g, None, None
            probe.verify(None, out, swap_bundle="de")
            self.assertEqual([call.kwargs for call in stark.call_args_list],
                             [{}, dict(legacy=True, caught=False), dict(legacy=True, caught=True)])
            self.assertEqual([(c.args[1], c.args[4], c.args[8]) for c in cold.call_args_list],
                             [(rom, room, bytes([i])) for rom in ("en.gba", "de.gba") for i, room in enumerate(rooms)])
