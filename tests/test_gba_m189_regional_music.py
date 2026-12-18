"""M18.9 contracts with an optional full pass over the private MIDI inputs."""

import re
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

from tools.ds_to_gba import regional_bgm_m5 as bgm, regional_music_m189 as music

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / ".local/pokeemerald-expansion"
PATCH = ROOT / "patches/gba/11_world_championship_m5.patch"


class SignaturePack(unittest.TestCase):
    def test_manifest(self):
        self.assertEqual(list(music.SONGS.values()), list(range(610, 641)))
        self.assertEqual(len(set(music.STEMS)), 31)
        self.assertEqual(set(music.SONGS), {music.symbol(s).upper() for s in music.STEMS})
        self.assertEqual(music.SONGS["MUS_HORIZON_VS_JOHTO_GYM"], 620)
        self.assertEqual(music.SONGS["MUS_HORIZON_VS_LANCE_RED"], 622)
        self.assertEqual(music.SONGS["MUS_HORIZON_ROUTE216"], 631)
        self.assertEqual(music.SONGS["MUS_HORIZON_HALL_OF_ORIGIN"], 640)
        self.assertEqual(len(music.FOLDS), 16)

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
        self.assertRaises(KeyError, music.instrument, "hg", 0, 99, 60)

    def test_fold_keeps_loop_and_drum_channel(self):
        conductor = [(0, b"\xff\x06\x01["), (480, b"\xff\x06\x01]"), (480, b"\xff\x2f\0")]
        data = struct.pack(">4sIHHH", b"MThd", 6, 1, 15, 480) + music.chunk(conductor)
        for i in range(14):
            program = 39 if i == 8 else 23
            pitch = 38 if i == 8 else 60+i
            data += music.chunk([(0, bytes([192, program])), (i, bytes([144, pitch, 100])),
                                 (240, bytes([128, pitch, 0])), (480, b"\xff\x2f\0")])
        result, stats = music.arrange("hg_route30", data)
        self.assertEqual((stats["original"], stats["tracks"]), (14, 10))
        self.assertEqual(music.arrange("hg_route30", data)[0], result)
        division, markers, parts = music.parse(result)
        self.assertEqual((division, markers, len(parts)), (480, conductor, 10))
        self.assertEqual(sum(m[0] >> 4 == 9 for _, part in parts for _, m in part), 14)
        self.assertIn((8, bytes([193, music.RS])), parts[1][1])
        self.assertRaises(ValueError, music.arrange, "hg_route30", data.replace(b"[", b"!"))

    def test_retrigger_cannot_be_cut_short_by_earlier_note_off(self):
        def phrase(start, end):
            return [(0, b"\xc0\x00"), (start, b"\x90\x3c\x50"), (end, b"\x80\x3c\x00")]

        part = music.render_part("hg", [(0, phrase(0, 120)), (1, phrase(60, 180))], 0, 240, 0)
        self.assertEqual([(t, m[0]) for t, m in part if m[0] != 192],
                         [(0, 144), (60, 128), (60, 144), (180, 128)])

    def test_special_areas_and_routes(self):
        for route, number in ((29, 616), (30, 617), (33, 617), (34, 618), (37, 618), (45, 618), (46, 618)):
            self.assertEqual(music.SONGS[bgm.track_for("Johto", f"Route{route}")], number)
        self.assertEqual(bgm.track_for("Johto", "Route38"), "MUS_GSC_ROUTE38")
        for name in ("LAKE_VERITY_LOW_WATER", "LakeValorDrained"):
            self.assertEqual(bgm.track_for("Sinnoh", name), "MUS_CAVE_OF_ORIGIN")
        self.assertEqual(bgm.track_for("Sinnoh", "Route209_LostTower_5F"), "MUS_RG_POKE_TOWER")
        self.assertEqual(bgm.track_for("Sinnoh", "Route209"), "MUS_HORIZON_ROUTE209")

    def test_night_guard_precedes_index(self):
        fn = PATCH.read_text().split("static u16 GetNightMusicFromTrack(u16 track)", 1)[1]
        self.assertIn("+#ifdef HORIZON_M5_WORLD\n+    if (track < START_MUS || track >= END_MUS)"
                      "\n+        return track;\n+#endif", fn.split("sNightMusicTable")[0])

    def test_battle_dispatch(self):
        code = PATCH.read_text().split("diff --git a/src/pokemon.c", 1)[1].split("diff --git", 1)[0]
        cases = {"SPECIES_HO_OH": "HO_OH", "SPECIES_LUGIA": "LUGIA", "SPECIES_DIALGA": "DIALGA_PALKIA",
                 "SPECIES_PALKIA": "DIALGA_PALKIA", "SPECIES_ARCEUS": "ARCEUS", "TRAINER_LANCE": "LANCE_RED",
                 "TRAINER_CLASS_TEAM_ROCKET_FRLG": "ROCKET", "TRAINER_CLASS_COMMANDER": "GALACTIC",
                 "TRAINER_HORIZON_SINNOH_CYRUS_HQ": "CYRUS", "TRAINER_HORIZON_WORLD_CYNTHIA": "CYNTHIA"}
        for case, cue in cases.items():
            self.assertRegex(code, rf"case {case}:(?:\s*\+\s*case \w+:)*\s*\+\s*return MUS_HORIZON_VS_{cue};")
        self.assertLess(code.index("switch (id)"), code.index("switch (trainerClass)"))
        self.assertIn("TRAINER_HORIZON_JOHTO_CLAIR_REMATCH", code)
        self.assertIn("CreateBattleStartTask(B_TRANSITION_BLUR, GetBattleBGM())", PATCH.read_text())

    def test_import_without_emulator(self):
        subprocess.run([sys.executable, "-S", "-c",
                        "import ctypes\ndef missing(*a): raise OSError('libmgba')\nctypes.CDLL = missing\n"
                        "import tools.gba_m189_music_verify"], cwd=ROOT, check=True)

    @unittest.skipUnless((BASE / "tools/mid2agb/mid2agb").is_file() and all(
        (ROOT / ".local" / donor / ".git").exists() for donor in ("pokehns-expansion", "sinnoh-pokeemerald-expansion")),
        "requires private GBA donors and mid2agb")
    def test_all_compiled_parts(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            for path in ("include/constants/songs.h", "sound/voice_groups.inc", "data/sound_data.s",
                         "sound/song_table.inc", "sound/songs/midi/midi.cfg"):
                (tree / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(BASE / path, tree / path)
            rows = music.install(tree)
            self.assertEqual(len(rows), 31)
            self.assertFalse(list(tree.rglob("*.wav")))
            self.assertEqual((tree / "sound/song_table.inc").read_text().count("\tsong "), 641)
            for name, row in rows.items():
                with self.subTest(name=name):
                    path = tree / "sound/songs/midi" / name
                    subprocess.run([BASE / "tools/mid2agb/mid2agb", path.with_suffix(".mid"),
                                    path.with_suffix(".s"), *music.FLAGS.split()], check=True)
                    asm = path.with_suffix(".s").read_text()
                    count = int(re.search(r"(\d+)\s+@ NumTrks", asm)[1])
                    self.assertTrue(1 <= count <= 10)
                    self.assertEqual(count, row["tracks"])
                    self.assertEqual(count, asm.count("GOTO"))
                    voices = [int(p) for p in re.findall(r"VOICE\s*,\s*(\d+)", asm)]
                    self.assertTrue(voices and max(voices) < 128)
                    self.assertIn("voicegroup_horizon_gm", asm)
