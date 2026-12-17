"""CI-safe unit tests for Milestone M5.6 playtest helpers."""

from __future__ import annotations

from pathlib import Path
import struct
import subprocess
import sys
import unittest

from tools import gba_m56_playtest as m56


class M56PlaytestHelpersTest(unittest.TestCase):
    def test_help_with_stdlib_only(self):
        script = Path(m56.__file__).resolve()
        result = subprocess.run([sys.executable, "-B", "-S", str(script), "--help"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--bundle", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_field_actions_catalog_and_oracle(self):
        self.assertEqual(len(m56.FIELD_ACTIONS), 11)
        names = [a[0] for a in m56.FIELD_ACTIONS]
        self.assertEqual(
            names,
            [
                "Cut", "Fly", "Surf", "Strength", "Flash",
                "Rock Smash", "Waterfall", "Dive", "Whirlpool",
                "Rock Climb", "Defog",
            ],
        )
        # Unacquired is always denied even with 32 badges.
        self.assertFalse(m56.expected_field_action_allowed("Cut", 0, m56.JOHTO, (0xFF, 0xFF, 0xFF, 0xFF)))
        # Acquired with wrong region's badges is denied; with local badge is allowed.
        self.assertFalse(m56.expected_field_action_allowed("Cut", 1 << 0, m56.JOHTO, (0x00, 0xFF, 0xFF, 0xFF)))
        self.assertTrue(m56.expected_field_action_allowed("Cut", 1 << 0, m56.JOHTO, (1 << 1, 0, 0, 0)))
        # Johto Rock Climb requires Kanto Earth Badge (bit 7).
        self.assertFalse(m56.expected_field_action_allowed("Rock Climb", 1 << 9, m56.JOHTO, (0xFF, 0x7F, 0xFF, 0xFF)))
        self.assertTrue(m56.expected_field_action_allowed("Rock Climb", 1 << 9, m56.JOHTO, (0, 1 << 7, 0, 0)))
        # Defog requires Sinnoh Relic Badge (bit 2).
        self.assertFalse(m56.expected_field_action_allowed("Defog", 1 << 10, m56.SINNOH, (0xFF, 0xFF, 0xFF, 0xFB)))
        self.assertTrue(m56.expected_field_action_allowed("Defog", 1 << 10, m56.SINNOH, (0, 0, 0, 1 << 2)))

    def test_stratified_sampling_is_deterministic_and_includes_distortion(self):
        pools = {
            "johto": [f"MAP_JOHTO_M{i}" for i in range(20)],
            "sinnoh": [f"MAP_SINNOH_M{i}" for i in range(18)] + [
                "MAP_SINNOH_DISTORTION_WORLD_1F",
                "MAP_SINNOH_DISTORTION_WORLD_B7F",
            ],
            "kanto": [f"MAP_KANTO_M{i}" for i in range(20)],
            "hoenn": [f"MAP_HOENN_M{i}" for i in range(20)],
            "stadium": ["MAP_HORIZON_WORLD_STADIUM_LOBBY", "MAP_HORIZON_WORLD_STADIUM_PLAZA"],
        }
        s1 = m56.select_stratified_maps(pools)
        s2 = m56.select_stratified_maps(pools)
        self.assertEqual(s1, s2)
        self.assertEqual(len(s1), 40)
        self.assertEqual(len({m for _, m in s1}), 40)
        counts = {}
        for st, _ in s1:
            counts[st] = counts.get(st, 0) + 1
        self.assertEqual(counts, m56.STRATIFIED_QUOTAS)
        sinnoh_picked = [m for st, m in s1 if st == "sinnoh"]
        self.assertTrue(any("DISTORTION_WORLD" in m for m in sinnoh_picked))

    def test_classify_region_map_and_exclusions(self):
        kanto_names = {"MAP_PALLET_TOWN", "MAP_VERMILION_CITY"}
        sinnoh_names = {"MAP_SINNOH_JUBILIFE_CITY", "MAP_SINNOH_DISTORTION_WORLD_1F"}
        self.assertEqual(m56.classify_region_map("MAP_JOHTO_NEW_BARK_TOWN", 0x4B01, kanto_names, sinnoh_names), "johto")
        self.assertEqual(m56.classify_region_map("MAP_PALLET_TOWN", 0x2500, kanto_names, sinnoh_names), "kanto")
        self.assertEqual(m56.classify_region_map("MAP_LITTLEROOT_TOWN", 0x0009, kanto_names, sinnoh_names), "hoenn")
        self.assertEqual(m56.classify_region_map("MAP_SINNOH_JUBILIFE_CITY", 0x5000, kanto_names, sinnoh_names), "sinnoh")
        self.assertEqual(m56.classify_region_map("MAP_HORIZON_WORLD_STADIUM_PLAZA", 0x5306, kanto_names, sinnoh_names), "stadium")
        self.assertIsNone(m56.classify_region_map("MAP_HORIZON_WORLD_STADIUM_FINAL", 0x5303, kanto_names, sinnoh_names))
        self.assertIsNone(m56.classify_region_map("MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME", 0x4E10, kanto_names, sinnoh_names))
        self.assertIsNone(m56.classify_region_map("MAP_UNDERWATER_ROUTE124", 0x0030, kanto_names, sinnoh_names))

    def test_grid_walkable_spawn_and_bfs(self):
        # 5x5 grid: outer border solid (coll=1), interior 3x3 open (coll=0, elev=3), one object at (2, 2).
        w, h = 5, 5
        cells = []
        for y in range(h):
            for x in range(w):
                coll = 1 if (x in (0, 4) or y in (0, 4)) else 0
                cells.append((3 << 12) | (coll << 10) | 1)
        pri_behs = tuple([0] * 512)
        sec_behs = tuple([0] * 512)
        grid = (w, h, tuple(cells), pri_behs, sec_behs, 512, frozenset({(2, 2)}), frozenset({(3, 3)}), frozenset())
        spawn = m56.find_walkable_spawn(grid, min_component=4)
        self.assertIsNotNone(spawn)
        self.assertNotIn(spawn, {(2, 2), (3, 3)})
        path = m56.bfs_grid_path(grid, (1, 1), (3, 3), allow_goal_warp=True)
        self.assertEqual(len(path), 4)

    def test_analyze_frame_and_palettes(self):
        bg = struct.pack("<256H", *([0x1234] * 16 + [0] * 240))
        obj = struct.pack("<256H", *([0x5678] * 16 + [0] * 240))
        blank = bytes([0] * (240 * 160 * 3))
        ok, _ = m56.analyze_frame_and_palettes(blank, bg, obj)
        self.assertFalse(ok)
        # Synthesize a colorful patterned 240x160 RGB frame.
        buf = bytearray(240 * 160 * 3)
        for y in range(160):
            for x in range(240):
                off = (y * 240 + x) * 3
                buf[off] = (x * 3) & 0xFF
                buf[off + 1] = (y * 5) & 0xFF
                buf[off + 2] = ((x + y) * 7) & 0xFF
        ok, _ = m56.analyze_frame_and_palettes(bytes(buf), bg, obj)
        self.assertTrue(ok)
        empty_pal = bytes(512)
        ok_bad_pal, _ = m56.analyze_frame_and_palettes(bytes(buf), empty_pal, obj)
        self.assertFalse(ok_bad_pal)

    def test_showcase_and_music_targets_complete(self):
        self.assertEqual(len(m56.SHOWCASE_SCENES), 16)
        self.assertEqual(len(m56.MUSIC_POPUP_TARGETS), 10)
        self.assertEqual(m56.decode_gba_string(bytes([0xC8, 0xD9, 0xEB, 0x00, 0xBC, 0xD5, 0xE6, 0xDF, 0xFF])), "New Bark")


if __name__ == "__main__":
    unittest.main()
