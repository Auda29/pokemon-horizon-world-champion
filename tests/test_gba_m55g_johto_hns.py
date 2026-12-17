"""Tests for Milestone M5.5g (Johto Native GBA Overhaul via pokehns-expansion)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import shutil
from struct import iter_unpack, pack, unpack_from
import subprocess
import tempfile
import unittest

from tools.ds_to_gba import johto_m4
from tools.ds_to_gba.johto_hns_m5 import (
    HNS_ACTOR_EXPLICIT_COORDS,
    HNS_ANIM_CALLBACK_NAMES,
    HNS_BEHAVIOR_NAME_ADAPTERS,
    HNS_COMMIT,
    HNS_LAYOUT_CROPS,
    HNS_SHARED_SCRIPT_COORDS,
    HNS_UNUSED_SCRATCH_IDS,
    LEGACY_FALLBACK_MAPS,
    PRIMARY_METATILE_LIMIT,
    PRIMARY_TILE_LIMIT,
    RETAINED_EMERALD_2F_MAPS,
    SECONDARY_METATILE_LIMIT,
    SECONDARY_TILE_LIMIT,
    TOTAL_PAL_SLOTS,
    _apply_gym_reachability_bridges,
    _bfs_walkable,
    _counter_actor_accessible,
    _elevations_compatible,
    allow_hns_frlg_layouts,
    build_hns_behavior_table,
    crop_map_blockdata,
    emerald_attrs_to_frlg,
    extract_hns_archive,
    load_hns_lock_commit,
    load_metatile_behavior_names,
    load_valid_1172_behaviors,
    required_hns_paths,
    stage_hns_tilesets,
    validate_johto_hns_conversion,
)
from tools.ds_to_gba.johto_hns_map import (
    EXPECTED_HORIZON_JOHTO_MAPS,
    JOHTO_HNS_MAPS,
    SHARED_HNS_ROOM_PLANS,
    SUPPLEMENTAL_JOHTO_MAPS,
    validate_manifest,
)

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "config" / "gba-engine.lock.json"
HNS_DONOR = ROOT / ".local" / "pokehns-expansion"
EMERALD_BASE = ROOT / ".local" / "pokeemerald-expansion"

_MAPJSON_SNIPPET = """
#include <string>
#include <vector>
#include <algorithm>
using std::string; using std::vector;

string generate_layout_headers_text(Json layouts_data) {
    for (auto &layout : layouts_data["layouts"].array_items()) {
        string layout_version = json_to_string(layout, "layout_version", true);
        if ((version == "emerald" && layout_version != "emerald")
         || (version == "firered" && layout_version != "frlg"))
            continue;
        if (layout_version == "frlg")
            text << "\\t.byte TRUE\\n";
        if (layout_version == "frlg")
        {
            text << "\\t.byte " << json_to_string(layout, "border_width") << "\\n"
                 << "\\t.byte " << json_to_string(layout, "border_height") << "\\n"
                 << "\\t.byte 0\\n";
        }
    }
}

string generate_layouts_table_text(Json layouts_data) {
    for (auto &layout : layouts_data["layouts"].array_items()) {
        string layout_version = json_to_string(layout, "layout_version", true);
        if ((version == "emerald" && layout_version != "emerald") || (version == "firered" && layout_version != "frlg")) {
            text << "\\t.4byte NULL\\n";
        }
    }
}
"""


class JohtoHnsPureTests(unittest.TestCase):
    """Asset-free unit tests that always run in public CI without .local/."""

    def test_lockfile_has_johto_gba_donor_and_preserves_johto(self) -> None:
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        donors = lock["donors"]
        self.assertIn("johto", donors)
        self.assertEqual(donors["johto"]["repository"], "https://github.com/pret/pokeheartgold.git")
        self.assertEqual(donors["johto"]["commit"], "708163e10169173d2bbab252538231721d983155")
        self.assertIn("johto_gba", donors)
        self.assertEqual(
            donors["johto_gba"]["repository"],
            "https://github.com/PokemonHnS-Development/pokehns-expansion.git",
        )
        self.assertEqual(load_hns_lock_commit(), donors["johto_gba"]["commit"])
        self.assertEqual(HNS_COMMIT, donors["johto_gba"]["commit"])
        self.assertIn("D024", donors["johto_gba"]["role"])

    def test_extract_hns_archive_rejects_unpinned_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                extract_hns_archive(
                    Path(tmp),
                    "0" * 40,
                    Path(tmp) / "out",
                    ["data/layouts/layouts.json"],
                )

    def test_manifest_covers_151_maps_onto_131_unique_hns_donors(self) -> None:
        expected = [name for name, _, _ in johto_m4.MAPS] + list(SUPPLEMENTAL_JOHTO_MAPS)
        self.assertEqual(len(expected), 151)
        self.assertEqual(len(set(expected)), 151)
        self.assertEqual(len(EXPECTED_HORIZON_JOHTO_MAPS), 151)
        self.assertEqual(len(JOHTO_HNS_MAPS), 151)
        self.assertEqual(set(JOHTO_HNS_MAPS.keys()), set(expected))
        self.assertEqual(len(set(JOHTO_HNS_MAPS.values())), 131)
        for hz_name, hns_dir in JOHTO_HNS_MAPS.items():
            self.assertIsInstance(hns_dir, str)
            self.assertTrue(hns_dir.endswith("_hns"), f"{hz_name} -> {hns_dir} must end with _hns")
            self.assertNotIn("/", hns_dir)

        # Every shared (many-to-one) HnS donor and explicit placeholder must be documented.
        counts: dict[str, int] = {}
        for hns_dir in JOHTO_HNS_MAPS.values():
            counts[hns_dir] = counts.get(hns_dir, 0) + 1
        shared_donors = {d for d, c in counts.items() if c > 1}
        planned_donors = {plan["hns_map"] for plan in SHARED_HNS_ROOM_PLANS.values()}
        self.assertTrue(shared_donors.issubset(planned_donors))
        self.assertEqual(SHARED_HNS_ROOM_PLANS["*_PokemonCenter_2F"]["status"], "retained_emerald_2f")
        self.assertEqual(SHARED_HNS_ROOM_PLANS["RadioTower_ObservationDeck"]["status"], "placeholder")

    def test_build_hns_behavior_table_name_strictness_and_adapters(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hns_h = Path(tmp) / "hns_mb.h"
            tgt_h = Path(tmp) / "tgt_mb.h"

            # Matching names + explicit adapter + scratch IDs succeed
            hns_h.write_text(
                "enum {\n"
                "  MB_NORMAL,\n"
                "  MB_CAVE,\n"
                "  MB_MOUNTAIN_TOP,\n"
                "  MB_BOOKSHELF,\n"
                "  MB_BOOKSHELF_GREEN,\n"
                "  MB_WATER_DOOR,\n"
                "  MB_WATER_NORTH_ARROW_WARP,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            tgt_h.write_text(
                "enum {\n"
                "  MB_NORMAL,\n"
                "  MB_CAVE,\n"
                "  MB_MOUNTAIN_TOP,\n"
                "  MB_BOOKSHELF,\n"
                "  MB_UNUSED_04,\n"
                "  MB_WATER_DOOR,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            table = build_hns_behavior_table(hns_h, tgt_h)
            self.assertEqual(table[0], 0)  # MB_NORMAL
            self.assertEqual(table[2], 1)  # MB_MOUNTAIN_TOP -> MB_CAVE
            self.assertEqual(table[4], 3)  # MB_BOOKSHELF_GREEN -> MB_BOOKSHELF
            self.assertEqual(table[6], 5)  # MB_WATER_NORTH_ARROW_WARP -> MB_WATER_DOOR
            for scratch_id in HNS_UNUSED_SCRATCH_IDS:
                self.assertEqual(table[scratch_id], 0)

            # ANY unadapted behavior name mismatch at the same numeric ID MUST raise ValueError
            hns_h.write_text(
                "enum {\n"
                "  MB_NORMAL,\n"
                "  MB_SECRET_UNADAPTED,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            tgt_h.write_text(
                "enum {\n"
                "  MB_NORMAL,\n"
                "  MB_UNUSED_01,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                build_hns_behavior_table(hns_h, tgt_h)

            # Removing an explicit adapter for a renamed behavior MUST raise ValueError
            hns_h.write_text(
                "enum {\n"
                "  MB_NORMAL,\n"
                "  MB_BOOKSHELF_GREEN,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                build_hns_behavior_table(hns_h, tgt_h, name_adapters={})

            # Missing adapter target in 1.17.2 MUST raise ValueError
            with self.assertRaises(ValueError):
                build_hns_behavior_table(
                    hns_h,
                    tgt_h,
                    name_adapters={"MB_BOOKSHELF_GREEN": "MB_DOES_NOT_EXIST"},
                )

    def test_emerald_attrs_to_frlg_bit_packing_and_validation(self) -> None:
        # Pack (behavior, bits_8_11, layer_type_bits_12_15) into u16 Emerald attrs
        samples = [
            (0x00, 0, 0),
            (0x02, 0, 1),
            (0x10, 0x5, 2),
            (0x64, 0xF, 3),
            (0xEF, 0x1, 3),
        ]
        raw = b"".join(pack("<H", b | (mid << 8) | (layer << 12)) for b, mid, layer in samples)
        converted = emerald_attrs_to_frlg(raw)
        self.assertEqual(len(converted), len(samples) * 4)
        unpacked = [v for (v,) in iter_unpack("<I", converted)]
        expected = [
            0x00 | (0 << 29),
            0x02 | (1 << 29),
            0x10 | (2 << 29),
            0x64 | (3 << 29),
            0xEF | (3 << 29),
        ]
        self.assertEqual(unpacked, expected)

        # Non-zero bits 14..15 (layer_type > 3) MUST raise ValueError instead of silently masking
        for invalid_layer in (4, 5, 7, 0xF):
            with self.assertRaises(ValueError):
                emerald_attrs_to_frlg(pack("<H", 0x00 | (invalid_layer << 12)))

        # Odd byte length must fail
        with self.assertRaises(ValueError):
            emerald_attrs_to_frlg(b"\x00\x01\x02")

        # Out-of-1.17.2 behavior (>= 0xF0) must fail without translation table
        with self.assertRaises(ValueError):
            emerald_attrs_to_frlg(pack("<H", 0x00F0))
        with self.assertRaises(ValueError):
            emerald_attrs_to_frlg(pack("<H", 0x10FF))

        # Strict behavior_table translates adapted behaviors while preserving layer type
        table = {0x0C: 0x08, 0xF0: 0x00, 0xF1: 0x6C, 0xF2: 0x00}
        remapped = emerald_attrs_to_frlg(
            pack("<HHHH", 0x000C, 0x20F0, 0x10F1, 0x00F2),
            behavior_table=table,
        )
        self.assertEqual(
            [v for (v,) in iter_unpack("<I", remapped)],
            [0x08 | (0 << 29), 0x00 | (2 << 29), 0x6C | (1 << 29), 0x00 | (0 << 29)],
        )

        # Unmapped behavior under strict behavior_table must fail
        with self.assertRaises(ValueError):
            emerald_attrs_to_frlg(pack("<H", 0x0001), behavior_table=table)

    def test_allow_hns_frlg_layouts_transform_vanilla_and_post_m3(self) -> None:
        for variant in ("vanilla", "post_m3"):
            with tempfile.TemporaryDirectory() as tmp:
                tree = Path(tmp)
                cpp_path = tree / "tools" / "mapjson" / "mapjson.cpp"
                cpp_path.parent.mkdir(parents=True)
                snippet = _MAPJSON_SNIPPET
                if variant == "post_m3":
                    snippet = snippet.replace(
                        'version == "emerald" && layout_version != "emerald"',
                        'version == "emerald" && layout_version != "emerald" && json_to_string(layout, "id").rfind("LAYOUT_PALLET_TOWN_", 0) != 0',
                    )
                cpp_path.write_text(snippet, encoding="utf-8")

                allow_hns_frlg_layouts(tree, ["LAYOUT_JOHTO_VIOLET_CITY", "LAYOUT_JOHTO_NEW_BARK_TOWN"])
                patched = cpp_path.read_text(encoding="utf-8")

                self.assertIn("static bool is_allowed_hns_frlg_layout(const string &id)", patched)
                # Sorted lexicographical order for std::binary_search
                self.assertLess(
                    patched.index('"LAYOUT_JOHTO_NEW_BARK_TOWN"'),
                    patched.index('"LAYOUT_JOHTO_VIOLET_CITY"'),
                )
                self.assertEqual(
                    patched.count('!is_allowed_hns_frlg_layout(json_to_string(layout, "id", true))'),
                    2,
                )
                self.assertEqual(
                    patched.count(
                        'if ((layout_version == "hns" || layout_version == "firered") && is_allowed_hns_frlg_layout'
                    ),
                    2,
                )
                self.assertIn('bw.empty() ? "2" : bw', patched)

                # Double patch must raise
                with self.assertRaises(ValueError):
                    allow_hns_frlg_layouts(tree, ["LAYOUT_JOHTO_NEW_BARK_TOWN"])

        # Empty or malformed layout IDs must raise
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            cpp_path = tree / "tools" / "mapjson" / "mapjson.cpp"
            cpp_path.parent.mkdir(parents=True)
            cpp_path.write_text(_MAPJSON_SNIPPET, encoding="utf-8")
            with self.assertRaises(ValueError):
                allow_hns_frlg_layouts(tree, [])
            with self.assertRaises(ValueError):
                allow_hns_frlg_layouts(tree, ["bad-layout-id"])

    def test_required_hns_paths_static(self) -> None:
        paths = required_hns_paths()
        self.assertEqual(paths, sorted(set(paths)))
        self.assertIn("data/layouts/layouts.json", paths)
        self.assertIn("src/data/tilesets/headers.h", paths)
        self.assertIn("include/constants/metatile_behaviors.h", paths)
        self.assertIn("data/maps/NewBarkTown_hns", paths)
        self.assertIn("data/maps/MtSilver_SummitDay_hns", paths)

    def test_crop_map_blockdata_extracts_exact_subrect_and_validates_bounds(self) -> None:
        src_w, src_h = 6, 4
        grid = [y * 100 + x for y in range(src_h) for x in range(src_w)]
        raw = b"".join(pack("<H", v) for v in grid)
        cropped = crop_map_blockdata(raw, src_w, src_h, 2, 1, 3, 2)
        values = [v for (v,) in iter_unpack("<H", cropped)]
        self.assertEqual(values, [102, 103, 104, 202, 203, 204])

        with self.assertRaises(ValueError):
            crop_map_blockdata(raw, src_w, src_h, 4, 0, 3, 2)
        with self.assertRaises(ValueError):
            crop_map_blockdata(raw, src_w, src_h, -1, 0, 2, 2)
        with self.assertRaises(ValueError):
            crop_map_blockdata(raw[:-2], src_w, src_h, 0, 0, 2, 2)

    def test_slice2_crop_and_retained_2f_specs(self) -> None:
        self.assertEqual(len(RETAINED_EMERALD_2F_MAPS), 10)
        self.assertTrue(RETAINED_EMERALD_2F_MAPS.issubset(set(EXPECTED_HORIZON_JOHTO_MAPS)))
        self.assertTrue(set(HNS_LAYOUT_CROPS).issubset(set(EXPECTED_HORIZON_JOHTO_MAPS)))
        self.assertTrue(LEGACY_FALLBACK_MAPS.issubset(set(EXPECTED_HORIZON_JOHTO_MAPS)))
        # Lighthouse 1F..6F crops must be strictly non-overlapping horizontal slices
        lh_slices = [HNS_LAYOUT_CROPS[f"OlivineLighthouse_{f}F"] for f in range(1, 7)]
        for (x0, _, w0, _), (x1, _, _, _) in zip(lh_slices, lh_slices[1:]):
            self.assertLessEqual(x0 + w0, x1)
        # National Park South & East gatehouse crops must be non-overlapping
        sx, _, sw, _ = HNS_LAYOUT_CROPS["NationalPark_South_Gatehouse"]
        ex, _, _, _ = HNS_LAYOUT_CROPS["NationalPark_East_Gatehouse"]
        self.assertLessEqual(sx + sw, ex)

    def test_apply_gym_reachability_bridges(self) -> None:
        azalea = [0x06F5] * (24 * 60)
        patched_az = _apply_gym_reachability_bridges("AzaleaTown_Gym", azalea, 24)
        self.assertEqual(patched_az, 4)
        for y in (12, 22, 28, 38):
            self.assertEqual(azalea[y * 24 + 11], 0x3305)
            self.assertEqual((azalea[y * 24 + 11] >> 10) & 3, 0)

        blackthorn = [0x0779] * (41 * 60)
        patched_bt = _apply_gym_reachability_bridges("BlackthornCity_Gym", blackthorn, 41)
        self.assertGreater(patched_bt, 0)
        for y in (12, 20, 26, 35, 50):
            self.assertEqual(blackthorn[y * 41 + 20], 0x0329)
            self.assertEqual((blackthorn[y * 41 + 20] >> 10) & 3, 0)
            self.assertEqual((blackthorn[y * 41 + 20] >> 12) & 0xF, 0)

        ice_b2f = [0x334B] * (34 * 28)
        self.assertEqual(_apply_gym_reachability_bridges("IcePath_B2F", ice_b2f, 34), 4)
        for x, y in ((18, 7), (19, 18), (12, 17), (13, 12)):
            self.assertEqual(ice_b2f[y * 34 + x], 0x073F)
            self.assertEqual((ice_b2f[y * 34 + x] >> 10) & 3, 1)

        mahogany = [0x3280] * (25 * 30)
        self.assertEqual(_apply_gym_reachability_bridges("MahoganyTown_Gym", mahogany, 25), 5)
        for x, y in ((5, 8), (8, 3), (12, 11), (17, 9), (17, 23)):
            self.assertEqual(mahogany[y * 25 + x], 0x06A8)
            self.assertEqual((mahogany[y * 25 + x] >> 10) & 3, 1)

        rocket = [0x05B4] * (38 * 30)
        self.assertEqual(_apply_gym_reachability_bridges("RocketHQ_B2F", rocket, 38), 6)
        for x in (14, 15, 16):
            for y in (19, 20):
                self.assertEqual((rocket[y * 38 + x] >> 10) & 3, 0)
                self.assertEqual((rocket[y * 38 + x] >> 12) & 0xF, 3)

        burned = [0x06E4] * (28 * 19)
        self.assertEqual(_apply_gym_reachability_bridges("BurnedTower_B1F", burned, 28), 3)
        for x in (15, 16, 17):
            self.assertEqual(burned[10 * 28 + x], 0x02E6)
            self.assertEqual((burned[10 * 28 + x] >> 10) & 3, 0)
            self.assertEqual((burned[10 * 28 + x] >> 12) & 0xF, 0)

    def test_elevation_ice_sliding_and_counter_helpers(self) -> None:
        # 1. Elevation compatibility matches pokeemerald AreElevationsCompatible
        self.assertTrue(_elevations_compatible(3, 3))
        self.assertTrue(_elevations_compatible(3, 0))
        self.assertTrue(_elevations_compatible(0, 2))
        self.assertFalse(_elevations_compatible(3, 2))
        self.assertFalse(_elevations_compatible(3, 4))

        # 3x1 strip: elev=3 -> elev=2 blocked; elev=3 -> elev=0 -> elev=2 passes
        blocked_strip = [0x3000, 0x2000, 0x2000]
        self.assertEqual(_bfs_walkable(blocked_strip, 3, 1, [(0, 0)]), {(0, 0)})
        bridged_strip = [0x3000, 0x0000, 0x2000]
        self.assertEqual(_bfs_walkable(bridged_strip, 3, 1, [(0, 0)]), {(0, 0), (1, 0), (2, 0)})

        # 2. MB_ICE sliding skips intermediate ice tiles and stops against solid stoppers
        # 5x1 strip: (0,0) normal, (1..3,0) MB_ICE (mt=1), (4,0) normal
        pri_behs = [0x00, 0x20, 0x80, 0xE5]  # 0=NORMAL, 1=MB_ICE(0x20), 2=MB_COUNTER(0x80), 3=MB_SHOP_SHELF(0xE5)
        ice_strip = [0x3000, 0x3001, 0x3001, 0x3001, 0x3000]
        reached_no_stopper = _bfs_walkable(
            ice_strip, 5, 1, [(0, 0)], pri_behs=pri_behs, sec_behs=[], is_frlg=True, ice_beh=0x20
        )
        self.assertNotIn((2, 0), reached_no_stopper)
        self.assertIn((4, 0), reached_no_stopper)
        # Adding a solid stopper at (3,0) lets player stop at (2,0)
        ice_stopped = [0x3000, 0x3001, 0x3001, 0x0401, 0x3000]
        reached_with_stopper = _bfs_walkable(
            ice_stopped, 5, 1, [(0, 0)], pri_behs=pri_behs, sec_behs=[], is_frlg=True, ice_beh=0x20
        )
        self.assertIn((2, 0), reached_with_stopper)
        self.assertNotIn((4, 0), reached_with_stopper)

        # 3. Distance-2 counter check requires intervening MB_COUNTER (rejects MB_SHOP_SHELF)
        # 1x3 vertical column: actor at (0,0), middle tile (0,1), reachable player at (0,2)
        reach = {(0, 2)}
        counter_col = [0x3000, 0x0402, 0x3000]  # middle mt=2 -> MB_COUNTER (0x80)
        shelf_col = [0x3000, 0x0403, 0x3000]    # middle mt=3 -> MB_SHOP_SHELF (0xE5)
        self.assertTrue(
            _counter_actor_accessible(0, 0, 3, reach, counter_col, 1, 3, pri_behs, [], True, 0x80)
        )
        self.assertFalse(
            _counter_actor_accessible(0, 0, 3, reach, shelf_col, 1, 3, pri_behs, [], True, 0x80)
        )
        # Elevation mismatch between actor (elev=4) and player (elev=3) must fail
        self.assertFalse(
            _counter_actor_accessible(0, 0, 4, reach, counter_col, 1, 3, pri_behs, [], True, 0x80)
        )

    def test_explicit_actor_coords_updated_for_m55g3_fixes(self) -> None:
        self.assertEqual(HNS_ACTOR_EXPLICIT_COORDS[("CianwoodCity_Mart", "HorizonM2b_Clerk")], (7, 7))
        self.assertEqual(HNS_ACTOR_EXPLICIT_COORDS[("RadioTower_ObservationDeck", "HorizonM4_Archer")], (16, 9))
        self.assertEqual(HNS_SHARED_SCRIPT_COORDS[("VictoryRoad_Gatehouse", "HorizonM4_Guard")][0], (9, 14))

    def test_validate_johto_hns_conversion_fall_hole_bg_event_and_elevation_checks(self) -> None:
        from unittest import mock

        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "include/constants").mkdir(parents=True)
            (tree / "include/constants/metatile_behaviors.h").write_text(
                "enum {\n"
                "  MB_NORMAL = 0x00,\n"
                "  MB_MT_PYRE_HOLE = 0x0F,\n"
                "  MB_ICE = 0x20,\n"
                "  MB_LADDER = 0x61,\n"
                "  MB_COUNTER = 0x80,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            (tree / "src/data/tilesets").mkdir(parents=True)
            (tree / "src/data/tilesets/metatiles.h").write_text("", encoding="utf-8")
            (tree / "src/data/tilesets/headers.h").write_text("", encoding="utf-8")
            ts_dir = tree / "data/tilesets/primary/hns_test"
            ts_dir.mkdir(parents=True)
            # mt 0: MB_NORMAL, mt 1: MB_MT_PYRE_HOLE, mt 2: MB_LADDER
            (ts_dir / "metatile_attributes.bin").write_bytes(pack("<III", 0x00, 0x0F, 0x61))
            (tree / "data/layouts/room").mkdir(parents=True)
            # 8x8 room: all walkable elev=3 (0x3000), hole at (4,6) -> mt=1, landing at (2,2) -> mt=0,
            # solid wall at (3,2) for bg_event with facing NORTH from walkable (3,3)
            cells = [0x3000] * (8 * 8)
            cells[6 * 8 + 4] = 0x3001  # MB_MT_PYRE_HOLE at (4, 6)
            cells[2 * 8 + 3] = 0x0400  # solid wall at (3, 2)
            (tree / "data/layouts/room/map.bin").write_bytes(pack("<64H", *cells))
            (tree / "data/layouts/layouts.json").write_text(
                json.dumps(
                    {
                        "layouts": [
                            {
                                "id": "LAYOUT_TEST_ROOM",
                                "width": 8,
                                "height": 8,
                                "primary_tileset": "gTileset_HnsTest",
                                "secondary_tileset": "gTileset_HnsTest",
                                "blockdata_filepath": "data/layouts/room/map.bin",
                                "layout_version": "frlg",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            (tree / "data/maps/Johto_NewBarkTown_PlayersHouse_2F").mkdir(parents=True)
            (tree / "data/maps/map_groups.json").write_text(
                json.dumps({"group_order": ["g0"], "g0": ["Johto_NewBarkTown_PlayersHouse_2F"]}),
                encoding="utf-8",
            )
            map_path = tree / "data/maps/Johto_NewBarkTown_PlayersHouse_2F/map.json"

            def write_room(warps, bgs):
                map_path.write_text(
                    json.dumps(
                        {
                            "id": "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F",
                            "layout": "LAYOUT_TEST_ROOM",
                            "connections": None,
                            "warp_events": warps,
                            "object_events": [],
                            "bg_events": bgs,
                        }
                    ),
                    encoding="utf-8",
                )

            good_warps = [
                # warp 0: destination-only fall landing on MB_NORMAL (coll=0) targeted by warp 1!
                {"x": 2, "y": 2, "elevation": 0, "dest_map": "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F", "dest_warp_id": "0"},
                # warp 1: fall hole (MB_MT_PYRE_HOLE) targeting warp 0
                {"x": 4, "y": 6, "elevation": 0, "dest_map": "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F", "dest_warp_id": "0"},
            ]
            good_bg = [
                {"type": "sign", "x": 3, "y": 2, "elevation": 0, "player_facing_dir": "BG_EVENT_PLAYER_FACING_NORTH", "script": "TestSign"}
            ]
            write_room(good_warps, good_bg)

            with (
                mock.patch("tools.ds_to_gba.johto_hns_m5.EXPECTED_HORIZON_JOHTO_MAPS", ("NewBarkTown_PlayersHouse_2F",)),
                mock.patch("tools.ds_to_gba.johto_hns_m5.LEGACY_FALLBACK_MAPS", frozenset()),
                mock.patch("tools.ds_to_gba.johto_hns_m5.RETAINED_EMERALD_2F_MAPS", frozenset()),
            ):
                # Skip Ice Path / Mahogany Gym explicit puzzle check by omitting MB_ICE in this 1-map fixture
                (tree / "include/constants/metatile_behaviors.h").write_text(
                    "enum {\n"
                    "  MB_NORMAL = 0x00,\n"
                    "  MB_MT_PYRE_HOLE = 0x0F,\n"
                    "  MB_LADDER = 0x61,\n"
                    "  MB_COUNTER = 0x80,\n"
                    "  NUM_METATILE_BEHAVIORS\n"
                    "};\n",
                    encoding="utf-8",
                )
                res = validate_johto_hns_conversion(
                    tree,
                    expected_map_ids={"NewBarkTown_PlayersHouse_2F": "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"},
                    staged_dir_by_symbol={"gTileset_HnsTest": "data/tilesets/primary/hns_test"},
                )
                self.assertEqual(res["fall_hole_landings_verified"], 1)
                self.assertEqual(res["bg_events_verified"], 1)

                # Unreferenced non-warp tile (removing the fall hole) MUST fail
                write_room([good_warps[0]], good_bg)
                with self.assertRaisesRegex(ValueError, "non-warp behavior"):
                    validate_johto_hns_conversion(
                        tree,
                        expected_map_ids={"NewBarkTown_PlayersHouse_2F": "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"},
                        staged_dir_by_symbol={"gTileset_HnsTest": "data/tilesets/primary/hns_test"},
                    )

                # bg_event requiring BG_EVENT_PLAYER_FACING_NORTH when south tile (3,3) is solid MUST fail
                cells_blocked = list(cells)
                cells_blocked[3 * 8 + 3] = 0x0400  # block (3, 3)
                (tree / "data/layouts/room/map.bin").write_bytes(pack("<64H", *cells_blocked))
                write_room(good_warps, good_bg)
                with self.assertRaisesRegex(ValueError, "no reachable interaction tile"):
                    validate_johto_hns_conversion(
                        tree,
                        expected_map_ids={"NewBarkTown_PlayersHouse_2F": "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"},
                        staged_dir_by_symbol={"gTileset_HnsTest": "data/tilesets/primary/hns_test"},
                    )

    def test_m5_patch_and_world_driver_use_hns_and_guard_1172_frlg_fixes(self) -> None:
        patch_text = (ROOT / "patches/gba/11_world_championship_m5.patch").read_text(encoding="utf-8")
        self.assertIn("diff --git a/src/field_specials.c b/src/field_specials.c", patch_text)
        self.assertIn("MapGridGetMetatileBehaviorAt(x, y)", patch_text)
        self.assertIn("diff --git a/src/field_door.c b/src/field_door.c", patch_text)
        self.assertIn("diff --git a/src/shop.c b/src/shop.c", patch_text)
        self.assertIn("gTileset_HnsJohtoMart ? 10", patch_text)

        driver_text = (ROOT / "tools/ds_to_gba/world_championship_m5.py").read_text(encoding="utf-8")
        self.assertIn("from .johto_hns_m5 import convert_johto_hns", driver_text)
        self.assertIn('report["johto_polish"] = convert_johto_hns(tree)', driver_text)
        self.assertNotIn("polish_johto(", driver_text)


@unittest.skipUnless(HNS_DONOR.is_dir(), "private pinned pokehns-expansion donor unavailable")
class JohtoHnsDonorTests(unittest.TestCase):
    """Integration tests backed by the pinned local pokehns-expansion checkout."""

    def test_validate_manifest_full_151_maps(self) -> None:
        info = validate_manifest(HNS_DONOR)
        self.assertEqual(info["map_count"], 151)
        self.assertEqual(len(info["unique_hns_maps"]), 131)
        self.assertEqual(len(info["maps"]), 151)
        self.assertEqual(len(info["primary_tilesets"]), 6)
        self.assertEqual(len(info["secondary_tilesets"]), 51)
        self.assertEqual(set(info["unique_callbacks"]), set(HNS_ANIM_CALLBACK_NAMES.keys()))
        for horizon_name, meta in info["maps"].items():
            self.assertEqual(meta["layout_version"], "hns", horizon_name)
            self.assertGreater(meta["width"], 0)
            self.assertGreater(meta["height"], 0)

    def test_extract_hns_archive_pinned_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = extract_hns_archive(
                HNS_DONOR,
                load_hns_lock_commit(),
                Path(tmp) / "hns",
                ["data/layouts/layouts.json", "data/maps/NewBarkTown_hns"],
            )
            self.assertTrue((dest / "data/layouts/layouts.json").is_file())
            self.assertTrue((dest / "data/maps/NewBarkTown_hns/map.json").is_file())

    def test_required_hns_paths_resolved(self) -> None:
        paths = required_hns_paths(HNS_DONOR)
        self.assertEqual(paths, sorted(set(paths)))
        for p in paths:
            self.assertTrue((HNS_DONOR / p).exists(), f"Missing resolved donor path {p}")

    def test_crop_rectangles_fit_donor_dimensions_and_isolate_rooms(self) -> None:
        info = validate_manifest(HNS_DONOR)
        for hname, (cx, cy, cw, ch) in HNS_LAYOUT_CROPS.items():
            meta = info["maps"][hname]
            self.assertLessEqual(cx + cw, meta["width"], hname)
            self.assertLessEqual(cy + ch, meta["height"], hname)
            raw = (HNS_DONOR / meta["blockdata_filepath"]).read_bytes()
            cropped = crop_map_blockdata(raw, meta["width"], meta["height"], cx, cy, cw, ch)
            self.assertEqual(len(cropped), cw * ch * 2, hname)

    @unittest.skipUnless(
        EMERALD_BASE.is_dir(),
        "private pinned pokeemerald-expansion 1.17.2 checkout unavailable",
    )
    def test_stage_hns_tilesets_full_dry_run_against_1172(self) -> None:
        if importlib.util.find_spec("PIL") is None:
            self.skipTest("Pillow unavailable for tileset PNG cropping")
        target_mb_header = EMERALD_BASE / "include/constants/metatile_behaviors.h"
        valid_1172 = load_valid_1172_behaviors(target_mb_header)
        target_names = load_metatile_behavior_names(target_mb_header)
        self.assertEqual(len(valid_1172), 0xF0)

        # Inspect 1.17.2 sTileBitAttributes to confirm surfable 0xF1 target and encounter-enabled 0x0C target
        mb_c_text = (EMERALD_BASE / "src/metatile_behavior.c").read_text(encoding="utf-8")
        mb_attr_match = re.search(
            r"sTileBitAttributes\[NUM_METATILE_BEHAVIORS\]\s*=\s*\{(.*?)\};",
            mb_c_text,
            re.S,
        )
        self.assertIsNotNone(mb_attr_match)
        tile_bit_attrs: dict[str, str] = {}
        for line in mb_attr_match.group(1).splitlines():
            clean = re.sub(r"//.*", "", line).strip()
            m = re.match(r"\[(\w+)\]\s*=\s*(.+?),?$", clean)
            if m:
                tile_bit_attrs[m.group(1)] = m.group(2).strip().rstrip(",")

        with tempfile.TemporaryDirectory() as tmp:
            # Extract pinned HnS snapshot via git archive (never stage directly from .local working tree)
            archived_hns = extract_hns_archive(
                HNS_DONOR,
                load_hns_lock_commit(),
                Path(tmp) / "hns_archive",
                required_hns_paths(),
            )
            info = validate_manifest(archived_hns)
            hns_mb_header = archived_hns / "include/constants/metatile_behaviors.h"

            # Strict name-based translation table must succeed against real headers and verify 0x0C & 0xF1
            behavior_table = build_hns_behavior_table(hns_mb_header, target_mb_header)
            ice_target = target_names[behavior_table[0x0C]]
            water_warp_target = target_names[behavior_table[0xF1]]
            self.assertEqual(ice_target, "MB_CAVE")
            self.assertIn("TILE_FLAG_HAS_ENCOUNTERS", tile_bit_attrs[ice_target])
            self.assertEqual(water_warp_target, "MB_WATER_DOOR")
            self.assertIn("TILE_FLAG_SURFABLE", tile_bit_attrs[water_warp_target])
            # Verify all 9 explicit name adapters resolved to valid 1.17.2 names
            self.assertEqual(len(HNS_BEHAVIOR_NAME_ADAPTERS), 9)
            self.assertEqual(target_names[behavior_table[0x81]], "MB_BOOKSHELF")
            self.assertEqual(target_names[behavior_table[0x82]], "MB_SHOP_SHELF")
            self.assertEqual(target_names[behavior_table[0x9F]], "MB_SHOP_SHELF")
            self.assertEqual(target_names[behavior_table[0xD7]], "MB_IMPASSABLE_NORTH")
            self.assertEqual(target_names[behavior_table[0xD8]], "MB_IMPASSABLE_NORTH")
            self.assertEqual(target_names[behavior_table[0xF0]], "MB_NORMAL")
            self.assertEqual(target_names[behavior_table[0xF2]], "MB_NORMAL")
            # Confirm none of HNS_UNUSED_SCRATCH_IDS or 0xD7/0xF2 are placed on any of the 151 mapped maps.
            placed_behaviors: set[int] = set()
            ts_attrs_cache: dict[str, tuple[int, ...]] = {}
            from tools.ds_to_gba.johto_hns_m5 import (
                HNS_UNUSED_SCRATCH_IDS,
                PRIMARY_METATILE_LIMIT,
                _parse_donor_tileset_tables,
                _resolve_donor_tileset_assets,
            )
            donor_tables = _parse_donor_tileset_tables(archived_hns)
            for sym in (*info["primary_tilesets"], *info["secondary_tilesets"]):
                a_info = _resolve_donor_tileset_assets(archived_hns, donor_tables, sym)
                raw_a = (archived_hns / a_info["attributes_rel"]).read_bytes()
                ts_attrs_cache[sym] = tuple(v & 0xFF for (v,) in __import__("struct").iter_unpack("<H", raw_a))
            for meta in info["maps"].values():
                p_attrs = ts_attrs_cache[meta["primary_tileset"]]
                s_attrs = ts_attrs_cache[meta["secondary_tileset"]]
                raw_b = (archived_hns / meta["blockdata_filepath"]).read_bytes()
                for (word,) in __import__("struct").iter_unpack("<H", raw_b):
                    mt = word & 0x3FF
                    if mt < PRIMARY_METATILE_LIMIT:
                        if mt < len(p_attrs):
                            placed_behaviors.add(p_attrs[mt])
                    else:
                        idx = mt - PRIMARY_METATILE_LIMIT
                        if idx < len(s_attrs):
                            placed_behaviors.add(s_attrs[idx])
            self.assertEqual(placed_behaviors & set(HNS_UNUSED_SCRATCH_IDS), set())
            self.assertNotIn(0xD7, placed_behaviors)
            self.assertNotIn(0xF2, placed_behaviors)

            tree = Path(tmp) / "stage"
            # Copy the real 1.17.2 header/source/tool targets needed for staging dry-run
            files_to_copy = [
                "src/data/tilesets/graphics.h",
                "src/data/tilesets/metatiles.h",
                "src/data/tilesets/headers.h",
                "include/tilesets.h",
                "src/tileset_anims.c",
                "include/tileset_anims.h",
                "include/constants/metatile_behaviors.h",
                "tools/mapjson/mapjson.cpp",
                "tools/mapjson/mapjson.h",
                "tools/mapjson/json11.h",
                "tools/mapjson/json11.cpp",
            ]
            for rel in files_to_copy:
                dst = tree / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(EMERALD_BASE / rel, dst)

            report = stage_hns_tilesets(tree, archived_hns, info)
            self.assertEqual(report["primary_count"], 6)
            self.assertEqual(report["secondary_count"], 51)
            self.assertEqual(report["total_tilesets"], 57)
            self.assertEqual(len(report["callback_map"]), 5)
            self.assertEqual(report["staged_anim_frames"], 44)
            self.assertEqual(report["cropped_tilesets"], ["gTileset_SootopolisGym_Hns"])
            self.assertEqual(
                report["dir_map"]["gTileset_Johto_General_Hns"],
                "data/tilesets/primary/hns_johto_general",
            )

            # Verify every staged tileset meets hardware limits, clean hns_ naming, and exact u32 attributes
            for donor_sym, ts in report["tilesets"].items():
                role = ts["role"]
                tile_lim = PRIMARY_TILE_LIMIT if role == "primary" else SECONDARY_TILE_LIMIT
                meta_lim = PRIMARY_METATILE_LIMIT if role == "primary" else SECONDARY_METATILE_LIMIT
                self.assertLessEqual(ts["staged_tiles"], tile_lim, donor_sym)
                self.assertLessEqual(ts["metatiles"], meta_lim, donor_sym)
                self.assertEqual(ts["attribute_bytes"], ts["metatiles"] * 4, donor_sym)
                self.assertEqual(ts["staged_palettes"], TOTAL_PAL_SLOTS, donor_sym)
                self.assertFalse(
                    ts["staged_dir"].endswith("_hns"),
                    f"{donor_sym}: doubled hns prefix/suffix in {ts['staged_dir']}",
                )

                staged_dir = tree / ts["staged_dir"]
                # Verify PNG on disk is <= tile_lim
                png_bytes = (staged_dir / "tiles.png").read_bytes()
                w, h = unpack_from(">II", png_bytes, 16)
                self.assertLessEqual((w // 8) * (h // 8), tile_lim, donor_sym)

                # Verify every converted u32 attribute has valid 1.17.2 behavior & layer type
                attr_bytes = (staged_dir / "metatile_attributes.bin").read_bytes()
                self.assertEqual(len(attr_bytes), ts["metatiles"] * 4, donor_sym)
                for (val,) in iter_unpack("<I", attr_bytes):
                    behavior = val & 0x1FF
                    layer = (val >> 29) & 0x3
                    self.assertIn(behavior, valid_1172, f"{donor_sym}: invalid behavior 0x{behavior:X}")
                    self.assertIn(layer, (0, 1, 2, 3))
                    self.assertEqual(val & ~(0xFF | (0x3 << 29)), 0)

                # Verify 00..15.pal all exist
                for slot in range(TOTAL_PAL_SLOTS):
                    self.assertTrue((staged_dir / "palettes" / f"{slot:02d}.pal").is_file())

            # Spot-check Ice Path (0x0C -> MB_CAVE 0x08) and Cianwood/Route 41 (0xF1 -> MB_WATER_DOOR 0x6C)
            ice_staged = tree / report["dir_map"]["gTileset_Cave_Ice_Hns"] / "metatile_attributes.bin"
            ice_behaviors = [v & 0xFF for (v,) in iter_unpack("<I", ice_staged.read_bytes())]
            self.assertNotIn(0x0C, ice_behaviors)
            self.assertIn(0x08, ice_behaviors)

            cianwood_staged = tree / report["dir_map"]["gTileset_CianwoodCity_Hns"] / "metatile_attributes.bin"
            cianwood_behaviors = [v & 0xFF for (v,) in iter_unpack("<I", cianwood_staged.read_bytes())]
            self.assertIn(0x6C, cianwood_behaviors)

            # Verify zero duplicate Hns symbols and every INCBIN/INCGFX path exists on disk
            for rel, sym_re in (
                ("src/data/tilesets/graphics.h", r"\b(gTileset(?:Tiles|Palettes)_Hns\w+)\["),
                ("src/data/tilesets/metatiles.h", r"\b(gMetatile(?:s|Attributes)_Hns\w+)\["),
                ("src/data/tilesets/headers.h", r"const struct Tileset (gTileset_Hns\w+)\s*="),
            ):
                txt = (tree / rel).read_text(encoding="utf-8")
                self.assertIn("#ifdef HORIZON_M5_WORLD", txt)
                syms = re.findall(sym_re, txt)
                self.assertEqual(len(syms), len(set(syms)), f"Duplicate symbols in {rel}")
                m5_block = txt.split("#ifdef HORIZON_M5_WORLD", 1)[1]
                for inc_path in re.findall(r'INC(?:BIN|GFX)_U\d+\("([^"]+)"', m5_block):
                    self.assertTrue((tree / inc_path).is_file(), f"Missing asset {inc_path} from {rel}")

            # Verify every referenced callback is defined in src/tileset_anims.c & declared in include/tileset_anims.h
            headers_m5 = (tree / "src/data/tilesets/headers.h").read_text(encoding="utf-8").split(
                "#ifdef HORIZON_M5_WORLD", 1
            )[1]
            anims_c = (tree / "src/tileset_anims.c").read_text(encoding="utf-8")
            anims_h = (tree / "include/tileset_anims.h").read_text(encoding="utf-8")
            anims_c_m5 = anims_c.split("#ifdef HORIZON_M5_WORLD", 1)[1]
            for inc_path in re.findall(r'INCGFX_U16\("([^"]+)"', anims_c_m5):
                self.assertTrue((tree / inc_path).is_file(), f"Missing anim frame {inc_path}")
            self.assertIn("QueueAnimTiles_HnsJohtoGeneral_LandWaterEdge(timer >> 4);", anims_c_m5)
            self.assertIn("static void QueueAnimTiles_HnsJohtoGeneral_LandWaterEdge(u16 timer)", anims_c_m5)

            referenced_cbs = {
                cb for cb in re.findall(r"\.callback\s*=\s*(\w+),", headers_m5) if cb != "NULL"
            }
            self.assertEqual(referenced_cbs, set(HNS_ANIM_CALLBACK_NAMES.values()))
            endif_pos = anims_h.rfind("#endif")
            for cb in referenced_cbs:
                self.assertEqual(anims_c.count(f"void {cb}(void)"), 1, f"Definition count mismatch for {cb}")
                decl = f"void {cb}(void);"
                self.assertEqual(anims_h.count(decl), 1, f"Declaration count mismatch for {cb}")
                self.assertLess(anims_h.index(decl), endif_pos, f"{cb} declared outside include guard")

            # Verify allow_hns_frlg_layouts patches real 1.17.2 mapjson.cpp, compiles, and normalizes "hns" -> "frlg"
            layout_ids = sorted({meta["layout_id"] for meta in info["maps"].values()})
            allow_hns_frlg_layouts(tree, layout_ids)
            cxx = shutil.which("g++") or shutil.which("c++")
            if cxx:
                mapjson_bin = Path(tmp) / "mapjson"
                subprocess.run(
                    [
                        cxx,
                        "-std=c++17",
                        f"-I{tree / 'tools/mapjson'}",
                        str(tree / "tools/mapjson/json11.cpp"),
                        str(tree / "tools/mapjson/mapjson.cpp"),
                        "-o",
                        str(mapjson_bin),
                    ],
                    check=True,
                )

                # Run compiled mapjson on a mini layouts.json to prove "hns" normalizes to "frlg" (.isFrlg = TRUE)
                run_dir = Path(tmp) / "mapjson_run"
                (run_dir / "tools/mapjson").mkdir(parents=True)
                (run_dir / "tools/mapjson/required_map_defines.json").write_text(
                    json.dumps({"required_maps": [], "required_layouts": []}),
                    encoding="utf-8",
                )
                (run_dir / "data/layouts/allowed_hns").mkdir(parents=True)
                (run_dir / "data/layouts/allowed_fr").mkdir(parents=True)
                (run_dir / "data/layouts/blocked_hns").mkdir(parents=True)
                (run_dir / "data/layouts/std_emerald").mkdir(parents=True)
                for sub in ("allowed_hns", "allowed_fr", "blocked_hns", "std_emerald"):
                    (run_dir / f"data/layouts/{sub}/border.bin").write_bytes(b"\x00" * 8)
                    (run_dir / f"data/layouts/{sub}/map.bin").write_bytes(b"\x00" * 8)

                layouts_json = run_dir / "data/layouts/layouts.json"
                layouts_json.write_text(
                    json.dumps(
                        {
                            "layouts_table_label": "gMapLayouts",
                            "layouts": [
                                {
                                    "id": layout_ids[0],
                                    "name": "AllowedHns_Layout",
                                    "width": 2,
                                    "height": 2,
                                    "primary_tileset": "gTileset_HnsJohto_General",
                                    "secondary_tileset": "gTileset_HnsNewBarkTown",
                                    "border_filepath": "data/layouts/allowed_hns/border.bin",
                                    "blockdata_filepath": "data/layouts/allowed_hns/map.bin",
                                    "layout_version": "hns",
                                },
                                {
                                    "id": layout_ids[1],
                                    "name": "AllowedFirered_Layout",
                                    "width": 2,
                                    "height": 2,
                                    "primary_tileset": "gTileset_HnsJohto_General",
                                    "secondary_tileset": "gTileset_HnsNewBarkTown",
                                    "border_filepath": "data/layouts/allowed_fr/border.bin",
                                    "blockdata_filepath": "data/layouts/allowed_fr/map.bin",
                                    "border_width": 2,
                                    "border_height": 2,
                                    "layout_version": "firered",
                                },
                                {
                                    "id": "LAYOUT_UNLISTED_HNS",
                                    "name": "BlockedHns_Layout",
                                    "width": 2,
                                    "height": 2,
                                    "primary_tileset": "gTileset_HnsJohto_General",
                                    "secondary_tileset": "gTileset_HnsNewBarkTown",
                                    "border_filepath": "data/layouts/blocked_hns/border.bin",
                                    "blockdata_filepath": "data/layouts/blocked_hns/map.bin",
                                    "layout_version": "hns",
                                },
                                {
                                    "id": "LAYOUT_STANDARD_EMERALD",
                                    "name": "StdEmerald_Layout",
                                    "width": 2,
                                    "height": 2,
                                    "primary_tileset": "gTileset_General",
                                    "secondary_tileset": "gTileset_Petalburg",
                                    "border_filepath": "data/layouts/std_emerald/border.bin",
                                    "blockdata_filepath": "data/layouts/std_emerald/map.bin",
                                    "layout_version": "emerald",
                                },
                            ],
                        }
                    ),
                    encoding="utf-8",
                )
                out_asm = run_dir / "out_asm"
                out_c = run_dir / "out_c"
                out_asm.mkdir()
                out_c.mkdir()
                subprocess.run(
                    [str(mapjson_bin), "layouts", "emerald", str(layouts_json), str(out_asm), str(out_c)],
                    cwd=run_dir,
                    check=True,
                )
                headers_inc = (out_asm / "layouts.inc").read_text(encoding="utf-8")
                table_inc = (out_asm / "layouts_table.inc").read_text(encoding="utf-8")

                # Allowed "hns" layout emitted with .byte TRUE (.isFrlg = TRUE) and default 2x2 border
                hns_section = headers_inc.split("AllowedHns_Layout::", 1)[1].split("\n\n", 1)[0]
                self.assertIn("\t.byte TRUE\n\t.byte 2\n\t.byte 2\n\t.byte 0", hns_section)
                self.assertIn("\t.4byte AllowedHns_Layout\n", table_inc)

                # Allowed "firered" layout emitted with .byte TRUE
                fr_section = headers_inc.split("AllowedFirered_Layout::", 1)[1].split("\n\n", 1)[0]
                self.assertIn("\t.byte TRUE\n\t.byte 2\n\t.byte 2\n\t.byte 0", fr_section)
                self.assertIn("\t.4byte AllowedFirered_Layout\n", table_inc)

                # Unlisted "hns" layout stays excluded (NULL in table)
                self.assertNotIn("BlockedHns_Layout::", headers_inc)
                self.assertIn("\t.4byte NULL\n", table_inc)

                # Standard Emerald layout remains .byte FALSE (.isFrlg = FALSE)
                em_section = headers_inc.split("StdEmerald_Layout::", 1)[1].split("\n\n", 1)[0]
                self.assertIn("\t.byte FALSE\n", em_section)
                self.assertIn("\t.4byte StdEmerald_Layout\n", table_inc)


if __name__ == "__main__":
    unittest.main()
