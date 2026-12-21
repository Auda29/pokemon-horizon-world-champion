"""M18.9 contracts with an optional full pass over the private MIDI inputs."""

import json
import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from tools.ds_to_gba import nitro_m189 as nitro, regional_bgm_m5 as bgm, regional_music_m189 as music
from tools.gba_m189_music_verify import (battle_intro, budgets, check_polyphony, decode_part, has_voice, is_sample,
                                         observe_controls, track_position)

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".local/pokeemerald-expansion"
PATCH = ROOT / "patches/gba/11_world_championship_m5.patch"


def loop_ticks(asm, name, count):
    """Follow mid2agb's pattern calls and total the waits before each GOTO."""
    lines = asm.splitlines()
    labels = {line[:-1]: i for i, line in enumerate(lines) if line.endswith(":")}
    for channel in range(1, count+1):
        part = f"{name}_{channel}"
        loop = part + "_B1"
        pc, ticks, intro = labels[part], 0, None
        stack = []
        for _ in range(50 * len(lines)):
            if pc == labels[loop]:
                intro = ticks
            row = lines[pc].split()
            pc += 1
            if not row or row[0] != ".byte":
                continue
            op = row[1]
            if re.fullmatch(r"W\d+", op):
                ticks += int(op[1:])
            elif op == "PATT":
                stack.append(pc+1)
                pc = labels[lines[pc].split()[1]]
            elif op == "PEND" and stack:
                pc = stack.pop()
            elif op == "GOTO":
                yield lines[pc].split()[1] == loop, intro, ticks
                break
        else:
            raise AssertionError(f"{part} failed to loop")


class RegionalSoundtrack(unittest.TestCase):
    def test_expanded_score_preserves_integrated_ram_and_save_budgets(self):
        measured = json.loads((ROOT / "config/release-beta-3.0.0.json").read_text())["measured"]
        measured.update(ewram_used_bytes=223774, iwram_used_bytes=27996)
        budgets(measured)
        budgets({**measured, "ewram_used_bytes": measured["ewram_used_bytes"] - 4,
                 "iwram_used_bytes": measured["iwram_used_bytes"] - 4})
        for key in ("ewram_used_bytes", "iwram_used_bytes", "save_block1_bytes", "save_block2_bytes",
                    "save_block3_bytes", "hzsv_v3_bytes", "save_block1_headroom_after_hzsv_bytes"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, key):
                budgets({**measured, key: measured[key] + 1})
        with self.assertRaisesRegex(ValueError, "ROM"):
            budgets({**measured, "rom_used_bytes": 25 * 1024 * 1024})

    def test_manifest(self):
        self.assertEqual(list(music.SONGS.values()), list(range(610, 778)))
        self.assertEqual(len(set(music.STEMS)), 168)
        self.assertEqual(music.SONGS["MUS_HORIZON_JOHTO_CAUGHT"], 777)
        self.assertEqual(set(music.SONGS), {music.symbol(s).upper() for s in music.STEMS})
        self.assertEqual(music.SONGS["MUS_HORIZON_VS_JOHTO_GYM"], 620)
        self.assertEqual(music.SONGS["MUS_HORIZON_VS_LANCE_RED"], 622)
        self.assertEqual(music.SONGS["MUS_HORIZON_ROUTE216"], 631)
        self.assertEqual(music.SONGS["MUS_HORIZON_HALL_OF_ORIGIN"], 640)
        self.assertEqual(len(music.FOLDS), 49)
        self.assertEqual(len(music.PLATINUM), 56)
        self.assertEqual(len([s for s in music.SONGS if s.endswith("_NIGHT")]), 25)
        for stem, sequence in (("pl_vs_sinnoh_gym", "BATTLE_GYM_LEADER"), ("pl_vs_giratina", "BATTLE_GIRATINA"),
                               ("pl_distortion_world", "SEQ_PL_D_GIRATINA")):
            self.assertEqual(music.PLATINUM[stem], sequence)

    def test_nitro_subroutine_after_end_keeps_gate_across_return(self):
        def op(text):
            return b"\xff\x01" + music.vlq(len(text)) + text

        # A twelve-tick note in an eight-tick pattern. Its note-off lives
        # past RETURN, so copying just the bytes before FD would hang it.
        track = [(0, b"\xff\x51\x03\x07\xa1\x20"), (0, b"\xc0\x02"),
                 (4, op(b"LABELloop")), (4, op(b"CALLphrase")), (4, op(b"CALLphrase")),
                 (8, op(b"JUMPloop")), (8, nitro.END), (8, op(b"LABELphrase")),
                 (8, b"\x90\x3c\x50"), (16, nitro.RETURN), (20, b"\x80\x3c\0")]
        raw = struct.pack(">4sIHHH", b"MThd", 6, 1, 1, 48) + music.chunk(track)
        _, conductor, parts = music.parse(raw, nitro=True)
        self.assertEqual([(t, m[3:]) for t, m in conductor if m[1] == 6], [(4, b"["), (24, b"]")])
        self.assertEqual([(t, m[0]) for t, m in parts[0][1] if m[0] != 192],
                         [(4, 144), (12, 144), (16, 128), (24, 128)])
        data, stats = music.arrange("pl_vs_sinnoh_gym", raw, set())
        self.assertEqual(stats["loop"], [4, 24])
        self.assertNotIn(b"CALL", data)
        self.assertNotIn(b"LABEL", data)
        self.assertNotIn(b"JUMP", data)
        self.assertRaisesRegex(ValueError, "CALL", music.parse, raw.replace(b"CALLphrase", b"CALLabsent"), True)
        self.assertRaisesRegex(ValueError, "loop target", music.parse, raw.replace(b"JUMPloop", b"JUMPgone"), True)
        self.assertRaisesRegex(ValueError, "unsynchronized", nitro.score, [track, [(t+1, e) for t, e in track]])
        recursive = track[:8] + [(8, op(b"CALLphrase"))] + track[8:]
        self.assertRaisesRegex(ValueError, "recursive", nitro.expand, recursive)

    def test_only_effective_nitro_tempo_must_fit_the_native_byte(self):
        setup = b"\xff\x51\x03" + (117187).to_bytes(3, "big")  # 512 BPM
        normal = b"\xff\x51\x03" + (576923).to_bytes(3, "big")  # 104 BPM
        loop = [(0, b"\xff\x01\x06LABELx"), (48, b"\xff\x01\x05JUMPx")]
        conductor, _ = nitro.score([[(0, setup), (0, normal), *loop]])
        self.assertEqual([(t, m) for t, m in conductor if m[1] == 81], [(0, normal)])
        self.assertRaisesRegex(ValueError, "tempo", nitro.score, [[(0, normal), (0, setup), *loop]])

    def test_controls_cannot_become_memory_commands(self):
        part = [(0, b"\xb0\x0e\x01"), (0, b"\xb0\x07\x40"), (0, b"\xb0\x0b\x40"),
                (0, b"\x90\x3c\x60"), (24, b"\x80\x3c\0")]
        rows = music.render_part("dpp", [(0, part)], 0, 24, 0)
        self.assertIn((0, b"\xc0\0"), rows)
        self.assertIn((0, b"\xb0\x07\x20"), rows)
        self.assertNotIn((0, part[0][1]), rows)

    def test_fade_to_zero_resets_expression_and_other_loop_controls(self):
        part = [(0, b"\xb0\x07\x64"), (2, b"\xb0\x0b\x40"), (3, b"\xb0\x0a\x2c"),
                (24, b"\x90\x3c\x60"), (44, b"\x80\x3c\x00"), (45, b"\xb0\x0b\x00"),
                (46, b"\xb0\x0a\x50"), (46, b"\xb0\x01\x40"), (47, b"\xe0\x00\x50")]
        rendered = music.render_part("dpp", [(0, part)], 24, 48, 0)
        boundary = [msg for tick, msg in rendered if tick == 24]
        self.assertEqual(boundary[:4], [b"\xb0\x07\x32", b"\xb0\x0a\x2c", b"\xb0\x01\x00", b"\xe0\x00\x40"])
        self.assertEqual(boundary[-1], part[3][1])
        self.assertIn((45, b"\xb0\x07\x00"), rendered)

    def test_loop_at_zero_has_explicit_defaults_and_keeps_boundary_events(self):
        notes = [(0, b"\x90\x3c\x60"), (24, b"\x80\x3c\0"), (47, b"\xb0\x07\0")]
        rows = music.render_part("dpp", [(0, notes)], 0, 48, 0)
        self.assertEqual(rows[0], (0, b"\xb0\x07\x7f"))
        cc = [(0, b"\xb0\x07\x50"), (0, b"\xb0\x0b\x40"), (0, b"\xb0\x0a\x30")]
        rows = music.render_part("dpp", [(0, cc + notes)], 0, 48, 0)
        self.assertEqual([msg for tick, msg in rows if tick == 0 and msg[0] == 176],
                         [cc[0][1], b"\xb0\x07\x28", cc[2][1]])

    def test_linked_repeat_detects_missing_vol_and_changed_pan_bend_mod_or_tempo(self):
        def decode(boundary, tail):
            # One two-tick phrase with an end fade, followed by a real
            # GOTO back to its tick-zero controller commands.
            start = 0x08000000
            body = bytes([*boundary, 0xD0, 60, 90, 0x81, *tail, 0x81]) + struct.pack("<BI", 0xB2, start)
            return decode_part(body, tuple(range(49)), start, start, start+len(body), 0, 2, "fixture")

        attacks, _, _ = decode([0xBE, 90], [0xBE, 0])
        self.assertEqual((len(attacks), attacks[0][:4]), (1, (0, 60, 90, 1)))
        with self.assertRaisesRegex(ValueError, "first attack precedes loop VOL"):
            decode([], [0xBE, 0])
        for command in (0xBF, 0xC0, 0xC4, 0xBB):
            with self.subTest(command=command):
                with self.assertRaisesRegex(ValueError, "attack at"):
                    decode([0xBE, 90], [command, 15])
                decode([0xBE, 90, command, 64], [command, 15])

    def test_oreburgh_and_floaroma_live_regression_ticks(self):
        game = Mock()
        controls = (75, 0, 90, 64, 64, 2, 22, 0, 0, 0, 64)
        reference = [([0], [controls])]*8
        for number, length in ((686, 5952), (687, 6144)):
            with self.subTest(number=number), patch("tools.gba_m189_music_verify.live_controls",
                                                     return_value=controls[1:]):
                snapshots = {}
                previous = [None]*8
                game.read.side_effect = lambda name, *args: 150 if name == "gMPlayInfo_BGM" else 90
                for tick in (220, 5500, 220+length, 5500+length):
                    observe_controls(game, number, tick, 0, length, reference, previous, snapshots)
                self.assertEqual(len(snapshots), 4)
                game.read.side_effect = lambda *args: 0
                with self.assertRaisesRegex(ValueError, "volume dropout"):
                    observe_controls(game, number, 5500+length, 0, length, reference, previous, snapshots)

    def test_live_one_bar_loop_can_keep_the_same_outer_cursor(self):
        # Legend Appears ends with either W96 or a call to a single bar.
        def position(wait, inner=None):
            registers = {1: wait, 2: int(inner is not None), 64: inner or 300, 68: 300}
            game = Mock()
            game.read.side_effect = lambda name, bits, offset: registers[offset]
            return track_position(game, 0, 300)

        self.assertLess(position(95), position(2))
        self.assertLess(position(95, 140), position(2, 140))
        self.assertLess(position(1, 140), position(45, 154))

    def test_battle_intro_only_credits_the_active_opponent_score(self):
        game = Mock()
        frame = game.gba.run_frame
        game.gba.read8.return_value = 2
        # Song-table header, then map BGM, paused battle, live battle.
        game.read.side_effect = [0x8001000, 0x8002000, 0x8001000, 0, 0x8001000, 3]
        with patch("tools.gba_m189_music_verify.has_voice", side_effect=[False, True]):
            with battle_intro(game, 621) as heard:
                game.gba.run_frame(None)
                game.gba.run_frame(None)
                self.assertEqual(heard, set())
                game.gba.run_frame(None)
                self.assertEqual(heard, {1})
        self.assertIs(game.gba.run_frame, frame)
        self.assertEqual(frame.call_count, 3)

    def test_running_track_needs_an_active_owned_voice(self):
        game = Mock()
        game.symbols = {"gMPlayTrack_BGM": 0x3003000}
        game.read.return_value = 0x3004000
        game.gba.read32.return_value = game.symbols["gMPlayTrack_BGM"] + 80
        game.gba.read8.return_value = 1
        game.gba.read16.return_value = 0x7200
        self.assertTrue(has_voice(game, 1))
        self.assertFalse(has_voice(game, 0))
        game.gba.read16.return_value = 0
        self.assertFalse(has_voice(game, 1))
        game.gba.read16.return_value = 0x5800
        game.gba.read8.return_value = 0x10  # LOOP alone is not an active envelope.
        self.assertFalse(has_voice(game, 1))

    def test_bank_and_percussion(self):
        voices = music.voicegroup().splitlines()[1:-1]
        self.assertEqual(len(voices), 128)
        self.assertIn("piano_keysplit", voices[0])
        self.assertNotRegex(music.voicegroup(), r"wind|\.wav|\.incbin|WaveData_(hg|dp|pl)_")
        for table in music.BANKS.values():
            self.assertTrue(all(0 <= p < 128 for p in table.values()))
        self.assertEqual(music.instrument("dpp", 0, 0, 60), (0, 60))
        self.assertEqual(music.instrument("dpp", 9, 0, 42), (music.RS, 42))
        self.assertEqual(music.instrument("hg", 8, 39, 35), (music.RS, 36))
        self.assertEqual(music.instrument("dp", 10, 6, 49), (music.FRLG, 49))
        self.assertEqual(music.HG[80], 0)
        self.assertEqual(music.HG[82], 56)
        self.assertEqual(music.DP[77], 52)
        self.assertEqual([music.instrument("pl", c, 70, 53) for c in (2, 3, 4)],
                         [(80, 53), (84, 53), (81, 53)])
        self.assertIn("voice_square_1 ", voices[80])
        self.assertIn("voice_square_2 ", voices[84])
        self.assertIn("voice_programmable_wave_alt ", voices[81])
        self.assertRaises(KeyError, music.instrument, "hg", 0, 99, 60)

    def test_fold_keeps_loop_and_drum_channel(self):
        conductor = [(0, b"\xff\x06\x01["), (480, b"\xff\x06\x01]"), (480, b"\xff\x2f\0")]
        data = struct.pack(">4sIHHH", b"MThd", 6, 1, 15, 480) + music.chunk(conductor)
        for i in range(14):
            program = 39 if i == 8 else 23
            pitch = 38 if i == 8 else 60+i
            data += music.chunk([(0, bytes([192, program])), (i, bytes([144, pitch, 100])),
                                 (240, bytes([128, pitch, 0])), (480, b"\xff\x2f\0")])
        result, stats = music.arrange("hg_route30", data, set())
        self.assertEqual((stats["original"], stats["tracks"]), (14, 10))
        self.assertEqual(music.arrange("hg_route30", data, set())[0], result)
        division, markers, parts = music.parse(result)
        self.assertEqual((division, markers, len(parts)), (480, conductor, 10))
        self.assertEqual(sum(m[0] >> 4 == 9 for _, part in parts for _, m in part), 14)
        self.assertIn((8, bytes([193, music.RS])), parts[1][1])
        self.assertRaises(ValueError, music.arrange, "hg_route30", data.replace(b"[", b"!"), set())

    def test_retrigger_cannot_be_cut_short_by_earlier_note_off(self):
        def phrase(start, end):
            return [(0, b"\xc0\x00"), (start, b"\x90\x3c\x50"), (end, b"\x80\x3c\x00")]

        part = music.render_part("hg", [(0, phrase(0, 120)), (1, phrase(60, 180))], 0, 240, 0)
        self.assertEqual([(t, m[0]) for t, m in part if m[0] >> 4 in (8, 9)],
                         [(0, 144), (60, 128), (60, 144), (180, 128)])

    def test_instrument_changes_respect_native_tick_resolution(self):
        hits = [(0, music.RS, 42, 100, 8), (1, music.FRLG, 49, 80, 10)]
        self.assertEqual(list(music.schedule_voices(hits, 48, 0)),
                         [(0, music.MIXED, 42, 100, 8), (1, music.MIXED, 49, 80, 10)])
        chord = [(0, 48, 63, 90, 8), (1, 73, 72, 50, 9)]
        self.assertEqual(list(music.schedule_voices(chord, 48, 0)),
                         [(0, 48, 63, 90, 8), (2, 73, 72, 50, 9)])
        with self.assertRaisesRegex(ValueError, "voice collision"):
            list(music.schedule_voices(chord, 48, 2))

    def test_native_tick_budget_keeps_lead_bass_harmony_and_matching_releases(self):
        # A soft lead and bass, four distinct supporting tones, loud doubles
        # a half tick later, then an independent retrigger of the cut pitch.
        score = [([(0, v, k, vel, 12)], []) for v, k, vel in
                 [(73, 72, 10), (32, 36, 20), (4, 52, 70), (4, 55, 74), (4, 58, 75), (4, 62, 70)]]
        score.extend([([(1, 73, 72, 127, 3), (4, 73, 72, 80, 8)], []), ([(1, 4, 55, 127, 12)], [])])
        for voice in (0, 80, music.MIXED):
            score.append(([(0, voice, 60, 127, 12)], []))
        direct = {(v, k) for notes, _ in score for _, v, k, *_ in notes if v != 80}
        self.assertEqual(music.thin_direct_samples(score, 48, direct), 4)
        self.assertEqual([len(notes) for notes, _ in score], [1]*5 + [0, 1, 0, 0, 1, 1])
        self.assertEqual([(t, m[0] >> 4) for t, m in music.encode_part(*score[6], 0, 6)],
                         [(4, 12), (4, 9), (8, 8)])
        self.assertEqual(music.thin_direct_samples(score, 48, direct), 0)

    def test_linked_direct_attack_cap_counts_intro_and_ties_once(self):
        start = 0x08000000
        intro = bytes([0xBD, 73, 0xBE, 0, 0xCF, 60, 90, 0x81])
        loop = bytes([0xBE, 90, 0xD0, 72, 80, 0x81]) + struct.pack("<BI", 0xB2, start+len(intro))
        events = []
        decode_part(intro+loop, tuple(range(49)), start, start+len(intro), start+len(intro+loop),
                    1, 2, "fixture", first_pass=events)
        self.assertEqual(events, [(1, 73, 72)])  # Intro TIE has zero track volume.
        direct = lambda program, key: program == 73
        self.assertEqual(check_polyphony(events*6 + [(1, 80, 72)], direct, "fixture"), 6)
        with self.assertRaisesRegex(ValueError, "7 direct-sample attacks at tick 1"):
            check_polyphony(events*7, direct, "fixture")

    def test_arranger_follows_split_boundaries_and_kit_key_bias(self):
        with tempfile.TemporaryDirectory() as work:
            sound = Path(work) / "sound"
            groups = sound / "voicegroups"
            (groups / "keysplits").mkdir(parents=True)
            (groups / "drumsets").mkdir()
            (sound / "keysplit_tables.inc").write_text("keysplit piano, 36\nsplit 1, 60\nsplit 0, 108\n")
            (groups / "keysplits/piano.inc").write_text(
                "voice_group piano_keysplit\nvoice_square_1 60\nvoice_directsound 60\n")
            for kit in ("rs", "frlg"):
                (groups / f"drumsets/{kit}.inc").write_text(
                    f"voice_group {kit}_drumset, 36\nvoice_directsound_no_resample 60\nvoice_square_1 60\n")
            with patch.object(music, "voice_slots", return_value=[
                    "voice_keysplit voicegroup_piano_keysplit, keysplit_piano",
                    "voice_keysplit_all voicegroup_rs_drumset"]), patch.object(music, "drumset", return_value=""):
                samples = music.sample_keys(Path(work))
            self.assertIn((0, 59), samples)
            self.assertNotIn((0, 60), samples)
            self.assertIn((1, 36), samples)
            self.assertNotIn((1, 37), samples)

    def test_zero_volume_and_velocity_do_not_cost_an_attack(self):
        score = [([(0, 0, 60, 127, 12)], []) for _ in range(6)]
        score.extend([([(0, 0, 60, 0, 12)], []), ([(0, 0, 60, 90, 12)], [(0, bytes([176, 7, 0]))])])
        self.assertEqual(music.thin_direct_samples(score, 24, {(0, 60)}), 0)

    def test_resolved_key_split_and_drum_attacks_share_the_native_budget(self):
        base = 0x08000000
        rom = bytearray(1024)
        struct.pack_into("<B3xII", rom, 0, 64, base + 48, base + 800)
        struct.pack_into("<B3xI", rom, 12, 128, base + 96)
        rom[800 + 60] = 1
        rom[48], rom[60] = 2, 8
        rom[96 + 36*12], rom[96 + 37*12] = 0, 1
        direct = lambda program, key: is_sample(rom, base, program, key)
        hits = [(0, 0, 60), (0, 1, 36), (0, 2, 72)] * 2
        self.assertEqual(check_polyphony(hits + [(0, 0, 61), (0, 1, 37)], direct, "fixture"), 6)
        with self.assertRaisesRegex(ValueError, "7 direct-sample"):
            check_polyphony(hits + [(0, 0, 60)], direct, "fixture")

    def test_special_areas_and_routes(self):
        for route, number in ((29, 616), (30, 617), (33, 617), (34, 618), (37, 618), (45, 618), (46, 618)):
            self.assertEqual(music.SONGS[bgm.track_for("Johto", f"Route{route}")], number)
        self.assertEqual(bgm.track_for("Johto", "Route38"), "MUS_HORIZON_ROUTE38")
        self.assertEqual(bgm.track_for("Sinnoh", "LAKE_VERITY_LOW_WATER"), "MUS_HORIZON_LAKE")
        self.assertEqual(bgm.track_for("Sinnoh", "LakeValorDrained"), "MUS_HORIZON_GALACTIC_LOBBY")
        self.assertEqual(bgm.track_for("Sinnoh", "Route209_LostTower_5F"), "MUS_HORIZON_ETERNA_FOREST")
        self.assertEqual(bgm.track_for("Sinnoh", "MT_CORONET_1F_TUNNEL_ROOM"), "MUS_HORIZON_MT_CORONET")
        self.assertEqual(bgm.track_for("Sinnoh", "MT_CORONET_1F_SOUTH"), "MUS_HORIZON_CAVE")
        for name in ("DISTORTION_WORLD_1F", "DistortionWorld_B7F", "DistortionWorld_GiratinaRoom"):
            self.assertEqual(bgm.track_for("Sinnoh", name), "MUS_HORIZON_DISTORTION_WORLD")
        self.assertEqual(bgm.track_for("Sinnoh", "Route209"), "MUS_HORIZON_ROUTE209")

    def test_night_guard_precedes_index(self):
        fn = PATCH.read_text().split("static u16 GetNightMusicFromTrack(u16 track)", 1)[1]
        self.assertIn("+    track = HorizonM5_RegionalMusic(track);\n+    if (track < START_MUS || track >= END_MUS)"
                      "\n+        return track;\n+#endif", fn.split("sNightMusicTable")[0])

    def test_battle_dispatch(self):
        code = PATCH.read_text().split("diff --git a/src/pokemon.c", 1)[1].split("diff --git", 1)[0]
        cases = {"SPECIES_HO_OH": "HO_OH", "SPECIES_LUGIA": "LUGIA", "SPECIES_DIALGA": "DIALGA_PALKIA",
                 "SPECIES_PALKIA": "DIALGA_PALKIA", "SPECIES_ARCEUS": "ARCEUS", "TRAINER_LANCE": "LANCE_RED",
                 "TRAINER_CLASS_TEAM_ROCKET_FRLG": "ROCKET", "TRAINER_CLASS_COMMANDER": "COMMANDER",
                 "SPECIES_GIRATINA": "GIRATINA", "SPECIES_GIRATINA_ORIGIN": "GIRATINA",
                 "SPECIES_RAIKOU": "RAIKOU", "SPECIES_ENTEI": "ENTEI", "SPECIES_SUICUNE": "SUICUNE",
                 "SPECIES_HEATRAN": "SINNOH_LEGENDARY", "SPECIES_UXIE": "LAKE_GUARDIAN",
                 "TRAINER_HORIZON_SINNOH_CYRUS_HQ": "CYRUS", "TRAINER_HORIZON_WORLD_CYNTHIA": "CYNTHIA"}
        for case, cue in cases.items():
            self.assertRegex(code, rf"case {case}:(?:\s*\+\s*case \w+:)*\s*\+\s*return MUS_HORIZON_VS_{cue};")
        self.assertLess(code.index("switch (id)"), code.index("switch (trainerClass)"))
        self.assertIn("TRAINER_HORIZON_JOHTO_CLAIR_REMATCH", code)
        for theme in ("JOHTO_TRAINER", "SINNOH_TRAINER", "JOHTO_RIVAL", "SINNOH_RIVAL", "SINNOH_GYM",
                      "SINNOH_ELITE", "GALACTIC", "COMMANDER", "GIRATINA"):
            self.assertIn("return MUS_HORIZON_VS_" + theme + ";", code)
        self.assertIn("CreateBattleStartTask(B_TRANSITION_BLUR, GetBattleBGM())", PATCH.read_text())

    def test_import_without_emulator(self):
        subprocess.run([sys.executable, "-S", "-c",
                        "import ctypes\ndef missing(*a): raise OSError('libmgba')\nctypes.CDLL = missing\n"
                        "import tools.gba_m189_music_verify"], cwd=ROOT, check=True)

    @unittest.skipUnless((BASE / "tools/mid2agb/mid2agb").is_file() and all(
        (ROOT / ".local" / donor / ".git").exists() for donor in ("pokehns-expansion", "sinnoh-pokeemerald-expansion", "pokeplatinum")),
        "requires private GBA donors and mid2agb")
    def test_all_compiled_parts(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            for path in ("include/constants/songs.h", "sound/voice_groups.inc", "data/sound_data.s",
                         "sound/voicegroups/drumsets/rs.inc", "sound/voicegroups/drumsets/frlg.inc",
                         "sound/song_table.inc", "sound/songs/midi/midi.cfg"):
                (tree / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(BASE / path, tree / path)
            shutil.copyfile(BASE / "sound/keysplit_tables.inc", tree / "sound/keysplit_tables.inc")
            shutil.copytree(BASE / "sound/voicegroups/keysplits", tree / "sound/voicegroups/keysplits")
            direct = music.sample_keys(tree)
            rows = music.install(tree)
            self.assertEqual(len(rows), len(music.STEMS))
            # The Johto capture message skips the wild victory introduction.
            caught = rows["mus_horizon_johto_caught"]
            victory = rows["mus_horizon_johto_victory_wild"]
            self.assertEqual((caught["division"], caught["loop"]), (960, [0, 30720]))
            self.assertEqual((victory["division"], victory["loop"]), (960, [3840, 34560]))
            # Independent reference timings prevent an early RETURN or a
            # skipped phrase changing both the receipt and generated MIDI.
            for name, original, loop in (("vs_sinnoh_gym", 9, [1920, 13248]),
                                         ("vs_giratina", 11, [1536, 16896]),
                                         ("distortion_world", 10, [5952, 13440]),
                                         ("pastoria", 10, [192, 3456]),
                                         ("sandgem", 9, [384, 5184])):
                row = rows["mus_horizon_" + name]
                self.assertEqual((row["division"], row["original"], row["tracks"], row["loop"]),
                                 (48, original, min(original, 10), loop))
            self.assertFalse(list(tree.rglob("*.wav")))
            self.assertEqual((tree / "sound/song_table.inc").read_text().count("\tsong "), 610+len(music.STEMS))
            assembler = shutil.which("arm-none-eabi-as")
            for name, row in rows.items():
                with self.subTest(name=name):
                    self.assertEqual(sorted(i for group in row["groups"] for i in group), list(range(row["original"])))
                    self.assertEqual(len(row["groups"]), row["tracks"])
                    path = tree / "sound/songs/midi" / name
                    division, conductor, parts = music.parse(path.with_suffix(".mid").read_bytes())
                    self.assertEqual(len(parts), row["tracks"])
                    self.assertEqual(division, row["division"])
                    self.assertEqual([t for t, m in conductor if m[1] == 6 and m[3:] in (b"[", b"]")], row["loop"])
                    hits = []
                    for _, part in parts:
                        playing = {}
                        patch = None
                        volume = 127
                        for t, msg in part:
                            if msg[0] >> 4 == 11 and msg[1] == 7:
                                volume = msg[2]
                            if msg[0] >> 4 == 12:
                                patch = msg[1]
                            elif msg[0] >> 4 == 9 and msg[2]:
                                self.assertIsNotNone(patch)
                                self.assertEqual(playing.setdefault(t*24 // division, patch), patch)
                                if volume:
                                    hits.append((t*24 // division, patch, msg[1]))
                                if patch == music.MIXED:
                                    self.assertIn(msg[1], music.RS_KEYS + music.FRLG_KEYS)
                    check_polyphony(hits, lambda v, k: (v, k) in direct, name)
                    if row["donor"] == "sinnoh":
                        self.assertTrue(row["path"].startswith("res/sound/SEQ/"))
                        self.assertTrue(all(m[1] in (6, 47, 81) for _, m in conductor))
                    subprocess.run([BASE / "tools/mid2agb/mid2agb", path.with_suffix(".mid"),
                                    path.with_suffix(".s"), *music.FLAGS.split()], check=True)
                    if assembler:
                        # mid2agb can succeed even when a parameter would be
                        # truncated in the final .byte encoding.
                        subprocess.run([assembler, "--fatal-warnings", "-mcpu=arm7tdmi", "-I", BASE / "sound",
                                        "-o", path.with_suffix(".o"), path.with_suffix(".s")], check=True)
                    asm = path.with_suffix(".s").read_text()
                    count = int(re.search(r"(\d+)\s+@ NumTrks", asm)[1])
                    self.assertTrue(1 <= count <= 10)
                    self.assertEqual(count, row["tracks"])
                    self.assertEqual(count, asm.count("GOTO"))
                    intro, end = (t*24 // division for t in row["loop"])
                    self.assertEqual(list(loop_ticks(asm, name, count)), [(True, intro, end)]*count)
                    self.assertNotIn("MEMACC", asm)
                    tempos = [int(t) for t in re.findall(r"TEMPO\s*,\s*(\d+)", asm)]
                    self.assertTrue(tempos and all(1 <= t // 2 <= 255 for t in tempos))
                    voices = [int(p) for p in re.findall(r"VOICE\s*,\s*(\d+)", asm)]
                    self.assertTrue(voices and max(voices) < 128)
                    if name in ("mus_horizon_sandgem", "mus_horizon_pastoria"):
                        # MIXED dispatches drum keys to RS and FRLG. It is not a third kit.
                        self.assertEqual((row["id"], Path(row["path"]).stem, len(set(voices) - {music.MIXED})),
                                         (684, "SEQ_TOWN02_D", 9) if name.endswith("sandgem")
                                         else (688, "SEQ_CITY06_D", 11))
                    self.assertIn("voicegroup_horizon_gm", asm)
