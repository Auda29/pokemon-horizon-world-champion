"""Tests for Milestone M5.5h (Sinnoh Native GBA Overhaul Slices 1–3)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
from struct import iter_unpack, pack, unpack_from
import tempfile
import unittest
from unittest import mock
import zlib

from tools.ds_to_gba import sinnoh, sinnoh_m4
from tools.ds_to_gba.sinnoh_morti_m5 import (
    MORTI_BUILTIN_1172_CALLBACKS,
    MORTI_COMMIT,
    MORTI_CUSTOM_ANIM_CALLBACK_NAMES,
    MORTI_LAYOUT_CROPS,
    MORTI_UNUSED_SCRATCH_ATTRS,
    PRIMARY_METATILE_LIMIT,
    PRIMARY_TILE_LIMIT,
    SECONDARY_METATILE_LIMIT,
    SECONDARY_TILE_LIMIT,
    SINNOH_ACTOR_EXPLICIT_COORDS,
    SINNOH_BG_EXPLICIT_COORDS,
    TOTAL_PAL_SLOTS,
    VALID_EMERALD_LAYER_TYPES,
    WINDWORKS_ROTOR_FIRST_SECONDARY_TILE,
    WINDWORKS_ROTOR_FIRST_VRAM_TILE,
    _clone_emerald_secondary_metatile,
    _generate_windworks_rotor_frames,
    _resolve_old_chateau_2f_room,
    crop_morti_blockdata,
    extract_morti_archive,
    load_metatile_behavior_names,
    load_morti_lock_commit,
    load_sinnoh_gym_tiles,
    morti_symbol_stem,
    required_morti_paths,
    simulate_morti_gym_load_overlay,
    sinnoh_horizon_dir_name,
    stage_morti_tilesets,
    validate_emerald_metatile_attributes,
    validate_sinnoh_morti_conversion,
    verify_morti_behaviors,
    verify_placed_map_behaviors,
)
from tools.ds_to_gba.sinnoh_morti_map import (
    EXPECTED_HORIZON_SINNOH_MAPS,
    GYM_COMPATIBILITY_NOTES,
    RETAINED_HORIZON_SINNOH_MAPS,
    RETAINED_HORIZON_SINNOH_REASONS,
    SHARED_MORTI_ROOM_PLANS,
    SINNOH_MORTI_MAPS,
    WINDWORKS_ROTOR_PLAN,
    validate_manifest,
)

ROOT = Path(__file__).resolve().parent.parent
LOCK_PATH = ROOT / "config" / "gba-engine.lock.json"
LOCAL_MORTI = ROOT / ".local" / "sinnoh-pokeemerald-expansion"
LOCAL_EMERALD = ROOT / ".local" / "pokeemerald-expansion"
HAS_PIL = importlib.util.find_spec("PIL") is not None

_PINNED_MORTI_COMMIT = "762efac5eda195c59af3962cb39043c899720dc3"


def _make_indexed_png(width: int, height: int) -> bytes:
    """Create a valid minimal 4-bit indexed PNG (color_type=3) without external deps."""
    def _chunk(tag: bytes, payload: bytes) -> bytes:
        return pack(">I", len(payload)) + tag + payload + pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = pack(">IIBBBBB", width, height, 4, 3, 0, 0, 0)
    plte = bytes([0, 0, 0] * 16)
    row_bytes = (width + 1) // 2
    raw_scanlines = b"".join(b"\x00" + (b"\x00" * row_bytes) for _ in range(height))
    idat = zlib.compress(raw_scanlines)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"PLTE", plte) + _chunk(b"IDAT", idat) + _chunk(b"IEND", b"")


def _make_jasc_pal(color_count: int = 16) -> bytes:
    lines = ["JASC-PAL", "0100", str(color_count), *(f"{i * 10} {i * 5} {i * 3}" for i in range(color_count))]
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


class SinnohMortiPureTests(unittest.TestCase):
    """Asset-free unit tests that always run in public CI without .local/."""

    def test_lockfile_pins_sinnoh_gba_and_preserves_sinnoh_platinum(self) -> None:
        lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
        donors = lock["donors"]
        # Frozen M3/M4 Platinum donor must remain untouched
        self.assertIn("sinnoh", donors)
        self.assertEqual(donors["sinnoh"]["repository"], "https://github.com/pret/pokeplatinum.git")
        self.assertEqual(donors["sinnoh"]["commit"], "1dc13dcea40c04ab53f1f607de46023dc409ef20")
        # M5.5h Morti donor must be pinned accurately
        self.assertIn("sinnoh_gba", donors)
        self.assertEqual(
            donors["sinnoh_gba"]["repo"],
            "https://github.com/LiderMorti00/Sinnoh-pokeemerald-expansion",
        )
        self.assertEqual(donors["sinnoh_gba"]["commit"], _PINNED_MORTI_COMMIT)
        self.assertEqual(donors["sinnoh_gba"]["local_path"], ".local/sinnoh-pokeemerald-expansion")
        self.assertEqual(load_morti_lock_commit(), _PINNED_MORTI_COMMIT)
        self.assertEqual(MORTI_COMMIT, _PINNED_MORTI_COMMIT)

    def test_extract_morti_archive_rejects_unpinned_commit_and_empty_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                extract_morti_archive(
                    Path(tmp),
                    "0" * 40,
                    Path(tmp) / "out",
                    ["data/layouts/layouts.json"],
                )
            with self.assertRaises(ValueError):
                extract_morti_archive(
                    Path(tmp),
                    _PINNED_MORTI_COMMIT,
                    Path(tmp) / "out",
                    [],
                )

    def test_manifest_covers_all_355_maps_disjointly_and_retains_distortion_and_harbor(self) -> None:
        legacy_names = {header: name for name, header, _ in sinnoh.MAPS}
        expected = [legacy_names.get(row["header"], row["header"]) for row in sinnoh_m4.ledger()["maps"]]
        self.assertEqual(len(expected), 355)
        self.assertEqual(len(set(expected)), 355)
        self.assertEqual(EXPECTED_HORIZON_SINNOH_MAPS, tuple(expected))

        mapped_keys = set(SINNOH_MORTI_MAPS.keys())
        retained_keys = set(RETAINED_HORIZON_SINNOH_MAPS)
        self.assertEqual(mapped_keys & retained_keys, set())
        self.assertEqual(mapped_keys | retained_keys, set(expected))
        self.assertEqual(len(retained_keys), 21)
        self.assertEqual(len(mapped_keys), 334)
        self.assertEqual(len(set(SINNOH_MORTI_MAPS.values())), 318)
        self.assertEqual(set(RETAINED_HORIZON_SINNOH_REASONS.keys()), retained_keys)

        # All 9 Distortion World stages + Canalave Harbor MUST be retained
        distortion_maps = {m for m in expected if m.startswith("DISTORTION_WORLD_")}
        self.assertEqual(len(distortion_maps), 9)
        self.assertTrue(distortion_maps.issubset(retained_keys))
        self.assertEqual(distortion_maps & mapped_keys, set())
        self.assertIn("CANALAVE_HARBOR", retained_keys)
        self.assertNotIn("CANALAVE_HARBOR", mapped_keys)

        # Every Morti map dir name must be a plain directory name (no slashes)
        for hz_name, morti_dir in SINNOH_MORTI_MAPS.items():
            self.assertIsInstance(morti_dir, str)
            self.assertTrue(morti_dir)
            self.assertNotIn("/", morti_dir, f"{hz_name} -> {morti_dir}")

        # Every shared (many-to-one) Morti target must be documented in SHARED_MORTI_ROOM_PLANS
        counts: dict[str, int] = {}
        for morti_dir in SINNOH_MORTI_MAPS.values():
            counts[morti_dir] = counts.get(morti_dir, 0) + 1
        shared_targets = {d for d, c in counts.items() if c > 1}
        planned_targets = {plan["morti_map"] for plan in SHARED_MORTI_ROOM_PLANS.values()}
        self.assertTrue(shared_targets.issubset(planned_targets), f"Undocumented shared targets: {shared_targets - planned_targets}")

        # Valley Windworks rotor plan & all 8 Sinnoh Gyms (13 maps) documented for Slice 2
        self.assertEqual(WINDWORKS_ROTOR_PLAN["horizon_map"], "VALLEY_WINDWORKS_OUTSIDE")
        self.assertEqual(WINDWORKS_ROTOR_PLAN["morti_map"], "ValleyWindworks")
        self.assertEqual(len(GYM_COMPATIBILITY_NOTES), 8)
        gym_maps_documented = {
            hm for entry in GYM_COMPATIBILITY_NOTES.values() for hm in entry["horizon_maps"]
        }
        self.assertEqual(len(gym_maps_documented), 13)
        self.assertTrue(gym_maps_documented.issubset(mapped_keys))

    def test_required_morti_paths_static(self) -> None:
        paths = required_morti_paths()
        self.assertEqual(paths, sorted(set(paths)))
        self.assertIn("data/layouts/layouts.json", paths)
        self.assertIn("src/data/tilesets/headers.h", paths)
        self.assertIn("src/data/tilesets/graphics.h", paths)
        self.assertIn("src/data/tilesets/metatiles.h", paths)
        self.assertIn("src/graphics.c", paths)
        self.assertIn("include/constants/metatile_behaviors.h", paths)
        self.assertIn("data/tilesets/secondary/celadon_gym_frlg/anim/flowers", paths)
        self.assertIn("data/maps/TwinleafTown", paths)
        self.assertIn("data/maps/PokmonLeague", paths)
        self.assertIn("data/maps/ValleyWindworks", paths)

    def test_verify_morti_behaviors_strict_equality_and_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            morti_h = Path(tmp) / "morti_mb.h"
            target_h = Path(tmp) / "target_mb.h"

            enum_ok = (
                "enum {\n"
                "  MB_NORMAL,\n"
                "  MB_SECRET_BASE_WALL,\n"
                "  MB_TALL_GRASS,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n"
            )
            morti_h.write_text(enum_ok, encoding="utf-8")
            target_h.write_text(enum_ok, encoding="utf-8")
            table = verify_morti_behaviors(morti_h, target_h)
            self.assertEqual(table, {0: 0, 1: 1, 2: 2})

            # Name mismatch at same numeric ID MUST raise ValueError
            morti_h.write_text(
                "enum {\n  MB_NORMAL,\n  MB_CUSTOM_SINNOH_SLIDE,\n  NUM_METATILE_BEHAVIORS\n};\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                verify_morti_behaviors(morti_h, target_h)

            # Extra Morti behavior ID not present in 1.17.2 MUST raise ValueError
            morti_h.write_text(
                "enum {\n  MB_NORMAL,\n  MB_SECRET_BASE_WALL,\n  MB_TALL_GRASS,\n  MB_EXTRA_SINNOH,\n  NUM_METATILE_BEHAVIORS\n};\n",
                encoding="utf-8",
            )
            with self.assertRaises(ValueError):
                verify_morti_behaviors(morti_h, target_h)

            # Explicit adapter with unknown target name MUST raise ValueError
            with self.assertRaises(ValueError):
                verify_morti_behaviors(
                    morti_h,
                    target_h,
                    name_adapters={"MB_EXTRA_SINNOH": "MB_NO_SUCH_TARGET"},
                )

    def test_validate_emerald_metatile_attributes_layers_behaviors_and_scratch(self) -> None:
        table = {0x00: 0x00, 0x02: 0x02, 0x10: 0x10}
        valid = set(table.values())

        # Valid 2-byte attrs (layers 0, 1, 2) + explicit scratch 0x30FF -> 0x0000
        raw = pack("<HHHH", 0x0000, 0x1002, 0x2010, 0x30FF)
        staged = validate_emerald_metatile_attributes(
            raw,
            behavior_table=table,
            valid_behaviors=valid,
            tileset_name="gTileset_Test",
        )
        self.assertEqual(
            [v for (v,) in iter_unpack("<H", staged)],
            [0x0000, 0x1002, 0x2010, 0x0000],
        )

        # Layer type 3 (non-scratch) or > 3 MUST fail
        for bad_layer in (3, 4, 7, 15):
            with self.assertRaises(ValueError):
                validate_emerald_metatile_attributes(
                    pack("<H", 0x00 | (bad_layer << 12)),
                    behavior_table=table,
                    valid_behaviors=valid,
                )

        # Unknown behavior ID MUST fail
        with self.assertRaises(ValueError):
            validate_emerald_metatile_attributes(
                pack("<H", 0x0055),
                behavior_table=table,
                valid_behaviors=valid,
            )

        # Odd byte length MUST fail
        with self.assertRaises(ValueError):
            validate_emerald_metatile_attributes(
                b"\x00\x01\x02",
                behavior_table=table,
                valid_behaviors=valid,
            )

    def test_synthetic_staging_and_frlg_rejection_and_slice1_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            morti = root / "morti"
            tree = root / "tree"

            mb_text = "enum {\n  MB_NORMAL = 0x00,\n  MB_TALL_GRASS = 0x02,\n  NUM_METATILE_BEHAVIORS\n};\n"
            for base in (morti, tree):
                (base / "include/constants").mkdir(parents=True)
                (base / "include/constants/metatile_behaviors.h").write_text(mb_text, encoding="utf-8")

            # Build synthetic Morti primary (General) + secondary (EternaGym) tilesets & 1 map
            pri_dir = morti / "data/tilesets/primary/general"
            sec_dir = morti / "data/tilesets/secondary/eterna_gym"
            anim_dir = morti / "data/tilesets/secondary/celadon_gym_frlg/anim/flowers"
            for d in (pri_dir / "palettes", sec_dir / "palettes", anim_dir):
                d.mkdir(parents=True)
            (pri_dir / "tiles.png").write_bytes(_make_indexed_png(128, 32))  # 64 tiles
            (pri_dir / "metatiles.bin").write_bytes(pack("<8H", 0, 1, 2, 3, 4, 5, 6, 7))
            (pri_dir / "metatile_attributes.bin").write_bytes(pack("<H", 0x0002))
            for slot in range(6):
                (pri_dir / "palettes" / f"{slot:02d}.pal").write_bytes(_make_jasc_pal(16))

            (sec_dir / "tiles.png").write_bytes(_make_indexed_png(128, 16))  # 32 tiles
            (sec_dir / "metatiles.bin").write_bytes(pack("<16H", 512, 513, 514, 515, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
            (sec_dir / "metatile_attributes.bin").write_bytes(pack("<HH", 0x1000, 0x30FF))
            for slot in range(6, 13):
                (sec_dir / "palettes" / f"{slot:02d}.pal").write_bytes(_make_jasc_pal(16))

            for i in range(3):
                (anim_dir / f"{i}.png").write_bytes(_make_indexed_png(16, 16))  # 4 tiles

            (morti / "src/data/tilesets").mkdir(parents=True)
            (morti / "src/data/tilesets/headers.h").write_text(
                "const struct Tileset gTileset_General = {\n"
                "  .isCompressed = TRUE, .isSecondary = FALSE,\n"
                "  .tiles = gTilesetTiles_General, .palettes = gTilesetPalettes_General,\n"
                "  .metatiles = gMetatiles_General, .metatileAttributes = gMetatileAttributes_General,\n"
                "  .callback = InitTilesetAnim_General,\n};\n"
                "const struct Tileset gTileset_EternaGym = {\n"
                "  .isCompressed = TRUE, .isSecondary = TRUE,\n"
                "  .tiles = gTilesetTiles_EternaGym, .palettes = gTilesetPalettes_EternaGym,\n"
                "  .metatiles = gMetatiles_EternaGym, .metatileAttributes = gMetatileAttributes_EternaGym,\n"
                "  .callback = InitTilesetAnim_EternaGym,\n};\n",
                encoding="utf-8",
            )
            (morti / "src/graphics.c").write_text(
                'const u32 gTilesetTiles_General[] = INCGFX_U32("data/tilesets/primary/general/tiles.png", ".4bpp.smol");\n',
                encoding="utf-8",
            )
            pri_pal_decls = ", ".join(
                f'INCGFX_U16("data/tilesets/primary/general/palettes/{slot:02d}.pal", ".gbapal")'
                for slot in range(16)
            )
            sec_pal_decls = ", ".join(
                f'INCGFX_U16("data/tilesets/secondary/eterna_gym/palettes/{slot:02d}.pal", ".gbapal")'
                for slot in range(16)
            )
            (morti / "src/data/tilesets/graphics.h").write_text(
                f'const u16 gTilesetPalettes_General[][16] = {{ {pri_pal_decls} }};\n'
                f'const u32 gTilesetTiles_EternaGym[] = INCGFX_U32("data/tilesets/secondary/eterna_gym/tiles.png", ".4bpp.smol");\n'
                f'const u16 gTilesetPalettes_EternaGym[][16] = {{ {sec_pal_decls} }};\n',
                encoding="utf-8",
            )
            (morti / "src/data/tilesets/metatiles.h").write_text(
                'const u16 gMetatiles_General[] = INCBIN_U16("data/tilesets/primary/general/metatiles.bin");\n'
                'const u16 gMetatileAttributes_General[] = INCBIN_U16("data/tilesets/primary/general/metatile_attributes.bin");\n'
                'const u16 gMetatiles_EternaGym[] = INCBIN_U16("data/tilesets/secondary/eterna_gym/metatiles.bin");\n'
                'const u16 gMetatileAttributes_EternaGym[] = INCBIN_U16("data/tilesets/secondary/eterna_gym/metatile_attributes.bin");\n',
                encoding="utf-8",
            )
            # Synthetic map & layout for validate_manifest frlg rejection test
            (morti / "data/maps/EternaCity_Gym").mkdir(parents=True)
            (morti / "data/maps/EternaCity_Gym/map.json").write_text(
                json.dumps({"id": "MAP_ETERNA_CITY_GYM", "layout": "LAYOUT_ETERNA_CITY_GYM"}),
                encoding="utf-8",
            )
            (morti / "data/layouts/EternaCity_Gym").mkdir(parents=True)
            (morti / "data/layouts/EternaCity_Gym/map.bin").write_bytes(pack("<4H", 0, 0, 512, 512))
            (morti / "data/layouts/EternaCity_Gym/border.bin").write_bytes(pack("<4H", 0, 0, 0, 0))
            layouts_path = morti / "data/layouts/layouts.json"

            # Reject layout_version == "frlg"
            layouts_path.write_text(
                json.dumps(
                    {
                        "layouts": [
                            {
                                "id": "LAYOUT_ETERNA_CITY_GYM",
                                "name": "EternaCity_Gym_Layout",
                                "width": 2,
                                "height": 2,
                                "primary_tileset": "gTileset_General",
                                "secondary_tileset": "gTileset_EternaGym",
                                "blockdata_filepath": "data/layouts/EternaCity_Gym/map.bin",
                                "border_filepath": "data/layouts/EternaCity_Gym/border.bin",
                                "layout_version": "frlg",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            with (
                mock.patch("tools.ds_to_gba.sinnoh_morti_map.EXPECTED_HORIZON_SINNOH_MAPS", ("ETERNA_CITY_GYM",)),
                mock.patch("tools.ds_to_gba.sinnoh_morti_map.SINNOH_MORTI_MAPS", {"ETERNA_CITY_GYM": "EternaCity_Gym"}),
                mock.patch("tools.ds_to_gba.sinnoh_morti_map.RETAINED_HORIZON_SINNOH_MAPS", frozenset()),
            ):
                with self.assertRaisesRegex(ValueError, "standard Emerald layout_version"):
                    validate_manifest(morti)

                # Switch to standard Emerald layout_version (absent) -> passes
                lay_data = json.loads(layouts_path.read_text(encoding="utf-8"))
                del lay_data["layouts"][0]["layout_version"]
                layouts_path.write_text(json.dumps(lay_data), encoding="utf-8")
                info = validate_manifest(morti)
                self.assertEqual(info["mapped_count"], 1)
                self.assertEqual(info["maps"]["ETERNA_CITY_GYM"]["layout_version"], "emerald")

            # Prepare synthetic target 1.17.2 tree headers and run stage_morti_tilesets
            (tree / "src/data/tilesets").mkdir(parents=True)
            (tree / "include").mkdir(parents=True, exist_ok=True)
            vanilla_header = "const struct Tileset gTileset_General = { .isSecondary = FALSE };\n"
            (tree / "src/data/tilesets/graphics.h").write_text("// vanilla graphics\n", encoding="utf-8")
            (tree / "src/data/tilesets/metatiles.h").write_text("// vanilla metatiles\n", encoding="utf-8")
            (tree / "src/data/tilesets/headers.h").write_text(vanilla_header, encoding="utf-8")
            (tree / "include/tilesets.h").write_text("#ifndef GUARD_TILESETS_H\nextern const struct Tileset gTileset_General;\n#endif\n", encoding="utf-8")
            (tree / "src/tileset_anims.c").write_text("// vanilla anims\n", encoding="utf-8")
            (tree / "include/tileset_anims.h").write_text(
                "#ifndef GUARD_TILESET_ANIMS_H\nvoid InitTilesetAnim_General(void);\n#endif\n",
                encoding="utf-8",
            )

            report = stage_morti_tilesets(tree, morti, info)
            self.assertEqual(report["primary_count"], 1)
            self.assertEqual(report["secondary_count"], 1)
            self.assertEqual(report["total_tilesets"], 2)
            self.assertEqual(report["staged_anim_frames"], 3)
            self.assertEqual(report["custom_callbacks"], ["InitTilesetAnim_SinnohMortiEternaGym"])
            self.assertEqual(report["reused_builtin_callbacks"], ["InitTilesetAnim_General"])
            self.assertEqual(morti_symbol_stem("gTileset_General"), "SinnohMortiGeneral")
            self.assertEqual(report["symbol_map"]["gTileset_General"], "gTileset_SinnohMortiGeneral")
            self.assertEqual(report["symbol_map"]["gTileset_EternaGym"], "gTileset_SinnohMortiEternaGym")

            # Verify isolated C declarations & untouched vanilla gTileset_General
            headers_out = (tree / "src/data/tilesets/headers.h").read_text(encoding="utf-8")
            self.assertTrue(headers_out.startswith(vanilla_header))
            self.assertIn("#ifdef HORIZON_M5_WORLD", headers_out)
            self.assertIn("const struct Tileset gTileset_SinnohMortiGeneral =", headers_out)
            self.assertIn("const struct Tileset gTileset_SinnohMortiEternaGym =", headers_out)
            self.assertIn(".callback = InitTilesetAnim_SinnohMortiEternaGym,", headers_out)

            graphics_out = (tree / "src/data/tilesets/graphics.h").read_text(encoding="utf-8")
            self.assertIn('data/tilesets/primary/morti_general/tiles.png", ".4bpp.fastSmol"', graphics_out)
            self.assertIn('data/tilesets/secondary/morti_eterna_gym/tiles.png", ".4bpp.fastSmol"', graphics_out)

            anims_c_out = (tree / "src/tileset_anims.c").read_text(encoding="utf-8")
            self.assertIn("void InitTilesetAnim_SinnohMortiEternaGym(void)", anims_c_out)
            self.assertIn("TILE_OFFSET_4BPP(512)", anims_c_out)
            anims_h_out = (tree / "include/tileset_anims.h").read_text(encoding="utf-8")
            self.assertIn("void InitTilesetAnim_SinnohMortiEternaGym(void);", anims_h_out)

            # Verify staged EternaGym metatile_attributes.bin normalized 0x30FF -> 0x0000
            staged_attrs = (tree / "data/tilesets/secondary/morti_eterna_gym/metatile_attributes.bin").read_bytes()
            self.assertEqual([v for (v,) in iter_unpack("<H", staged_attrs)], [0x1000, 0x0000])
            for slot in range(TOTAL_PAL_SLOTS):
                self.assertTrue((tree / f"data/tilesets/primary/morti_general/palettes/{slot:02d}.pal").is_file())
                self.assertTrue((tree / f"data/tilesets/secondary/morti_eterna_gym/palettes/{slot:02d}.pal").is_file())

        # Slice 2 wiring: world_championship_m5.py must import and invoke convert_sinnoh_morti
        driver_text = (ROOT / "tools/ds_to_gba/world_championship_m5.py").read_text(encoding="utf-8")
        self.assertIn("from .sinnoh_morti_m5 import convert_sinnoh_morti", driver_text)
        self.assertIn("convert_sinnoh_morti(tree)", driver_text)

    def test_slice2_crop_helpers_windworks_plan_and_clone_metatile(self) -> None:
        # 1. Verify Windworks rotor plan uses blank+unreferenced 508..511 -> VRAM 1020..1023
        self.assertEqual(WINDWORKS_ROTOR_FIRST_SECONDARY_TILE, 508)
        self.assertEqual(WINDWORKS_ROTOR_FIRST_VRAM_TILE, 1020)
        self.assertEqual(WINDWORKS_ROTOR_PLAN["rotor_secondary_tile_range"], (508, 511))
        self.assertEqual(WINDWORKS_ROTOR_PLAN["rotor_vram_tile_range"], (1020, 1023))
        self.assertEqual(WINDWORKS_ROTOR_PLAN["free_secondary_tiles_in_morti_mauville"], 87)
        self.assertEqual(WINDWORKS_ROTOR_PLAN["unreferenced_secondary_tiles_in_morti_mauville"], 127)
        self.assertIn("13x13", SHARED_MORTI_ROOM_PLANS["SandgemTown_RowansLab / ContestHall_Lobby"]["slice2_plan"])
        self.assertIn("31x12", SHARED_MORTI_ROOM_PLANS["SandgemTown_RowansLab / ContestHall_Lobby"]["slice2_plan"])

        # 2. Verify crop_morti_blockdata extracts exact rectangles & rejects out-of-bounds
        src = pack("<12H", *range(12))  # 4x3 grid
        cropped = crop_morti_blockdata(src, 4, 3, 1, 1, 2, 2)
        self.assertEqual([v for (v,) in iter_unpack("<H", cropped)], [5, 6, 9, 10])
        with self.assertRaises(ValueError):
            crop_morti_blockdata(src, 4, 3, 3, 0, 2, 1)
        with self.assertRaises(ValueError):
            crop_morti_blockdata(src, 4, 3, -1, 0, 2, 1)

        # 3. Verify OldChateau_2F 6-room crop partition & helper
        self.assertEqual(_resolve_old_chateau_2f_room(18, 13), "OLD_CHATEAU_CORRIDOR")
        self.assertEqual(_resolve_old_chateau_2f_room(3, 7), "OLD_CHATEAU_BACK_WEST_ROOM")
        self.assertEqual(_resolve_old_chateau_2f_room(11, 1), "OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM")
        self.assertEqual(_resolve_old_chateau_2f_room(18, 7), "OLD_CHATEAU_BACK_MIDDLE_ROOM")
        self.assertEqual(_resolve_old_chateau_2f_room(28, 7), "OLD_CHATEAU_BACK_MIDDLE_EAST_ROOM")
        self.assertEqual(_resolve_old_chateau_2f_room(35, 7), "OLD_CHATEAU_BACK_EAST_ROOM")
        self.assertEqual(sinnoh_horizon_dir_name("TwinleafTown"), "Sinnoh_TwinleafTown")
        self.assertEqual(len(MORTI_LAYOUT_CROPS), 14)
        self.assertGreaterEqual(len(SINNOH_ACTOR_EXPLICIT_COORDS), 30)
        self.assertGreaterEqual(len(SINNOH_BG_EXPLICIT_COORDS), 10)

        # 4. Verify _clone_emerald_secondary_metatile (both append & reuse unreferenced slot)
        with tempfile.TemporaryDirectory() as tmp:
            troot = Path(tmp)
            pri_dir = troot / "pri"
            sec_dir = troot / "sec"
            pri_dir.mkdir()
            sec_dir.mkdir()
            (pri_dir / "metatiles.bin").write_bytes(pack("<8H", 1, 2, 3, 4, 5, 6, 7, 8))
            (pri_dir / "metatile_attributes.bin").write_bytes(pack("<H", 0x1000))
            (sec_dir / "metatiles.bin").write_bytes(pack("<8H", 512, 513, 514, 515, 0, 0, 0, 0))
            (sec_dir / "metatile_attributes.bin").write_bytes(pack("<H", 0x0000))
            new_mt = _clone_emerald_secondary_metatile(troot, "sec", 0, "pri", 0x60)
            self.assertEqual(new_mt, 513)
            attrs = [v for (v,) in iter_unpack("<H", (sec_dir / "metatile_attributes.bin").read_bytes())]
            self.assertEqual(attrs, [0x0000, 0x1060])

            # Full 512/512 secondary tileset reuses highest unreferenced slot cleanly
            (sec_dir / "metatiles.bin").write_bytes(b"\x00" * (512 * 16))
            (sec_dir / "metatile_attributes.bin").write_bytes(b"\x00" * (512 * 2))
            reused_mt = _clone_emerald_secondary_metatile(
                troot, "sec", 0, "pri", 0x60, used_metatiles={1023}
            )
            self.assertEqual(reused_mt, 1022)

    @unittest.skipUnless(HAS_PIL, "Pillow is optional for stdlib-only make check")
    def test_slice2_windworks_rotor_frames(self) -> None:
        # Verify 8-phase rotor frame generator produces 8 x 4 non-empty tiles in palette 0
        frames = _generate_windworks_rotor_frames()
        self.assertEqual(len(frames), 8)
        for frame in frames:
            self.assertEqual(len(frame), 4)
            for tile in frame:
                self.assertEqual(len(tile), 64)
                self.assertTrue(all(px in (0, 1, 2, 7, 9) for px in tile))
        self.assertNotEqual(frames[0], frames[2])

    def test_validate_sinnoh_morti_conversion_rejects_broken_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "include/constants").mkdir(parents=True)
            (tree / "include/constants/metatile_behaviors.h").write_text(
                "enum {\n"
                "  MB_NORMAL = 0x00,\n"
                "  MB_ICE = 0x20,\n"
                "  MB_NON_ANIMATED_DOOR = 0x60,\n"
                "  MB_COUNTER = 0x80,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            (tree / "src/data/tilesets").mkdir(parents=True)
            (tree / "src/data/tilesets/metatiles.h").write_text("", encoding="utf-8")
            (tree / "src/data/tilesets/headers.h").write_text("", encoding="utf-8")
            pri_dir = tree / "data/tilesets/primary/morti_building"
            sec_dir = tree / "data/tilesets/secondary/morti_house"
            pri_dir.mkdir(parents=True)
            sec_dir.mkdir(parents=True)
            (pri_dir / "metatile_attributes.bin").write_bytes(pack("<HH", 0x0000, 0x0060))
            (sec_dir / "metatile_attributes.bin").write_bytes(pack("<H", 0x0000))

            # Minimal 1-map tree with TwinleafTown_GuestHouse_2F (8x8)
            lay_dir = tree / "data/layouts/Sinnoh_TwinleafTown_GuestHouse_2F"
            lay_dir.mkdir(parents=True)
            grid = [0x3000] * 64
            (lay_dir / "map.bin").write_bytes(pack("<64H", *grid))
            (lay_dir / "border.bin").write_bytes(pack("<4H", 0, 0, 0, 0))
            (tree / "data/layouts/layouts.json").write_text(
                json.dumps(
                    {
                        "layouts": [
                            {
                                "id": "LAYOUT_TW_2F",
                                "width": 8,
                                "height": 8,
                                "primary_tileset": "gTileset_SinnohMortiBuilding",
                                "secondary_tileset": "gTileset_SinnohMortiHouse",
                                "blockdata_filepath": "data/layouts/Sinnoh_TwinleafTown_GuestHouse_2F/map.bin",
                                "border_filepath": "data/layouts/Sinnoh_TwinleafTown_GuestHouse_2F/border.bin",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            map_dir = tree / "data/maps/Sinnoh_TwinleafTown_GuestHouse_2F"
            map_dir.mkdir(parents=True)
            (tree / "data/maps/map_groups.json").write_text(
                json.dumps({"group_order": ["gSinnoh"], "gSinnoh": ["Sinnoh_TwinleafTown_GuestHouse_2F"]}),
                encoding="utf-8",
            )
            base_map = {
                "id": "MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F",
                "layout": "LAYOUT_TW_2F",
                "connections": None,
                "warp_events": [],
                "object_events": [
                    {"x": 5, "y": 5, "elevation": 3, "script": "HorizonM3_TwinleafBarry", "graphics_id": "OBJ_EVENT_GFX_MAN_1"}
                ],
                "bg_events": [],
                "coord_events": [],
            }
            (map_dir / "map.json").write_text(json.dumps(base_map), encoding="utf-8")

            staged_syms = {
                "gTileset_SinnohMortiBuilding": "data/tilesets/primary/morti_building",
                "gTileset_SinnohMortiHouse": "data/tilesets/secondary/morti_house",
            }
            expected_ids = {"TwinleafTown_GuestHouse_2F": "MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F"}

            with (
                mock.patch("tools.ds_to_gba.sinnoh_morti_m5.EXPECTED_HORIZON_SINNOH_MAPS", ("TwinleafTown_GuestHouse_2F",)),
                mock.patch("tools.ds_to_gba.sinnoh_morti_m5.RETAINED_HORIZON_SINNOH_MAPS", frozenset()),
                mock.patch("tools.ds_to_gba.sinnoh_morti_m5._BUILDING_ELEVATORS", {}),
            ):
                # Clean pass
                res = validate_sinnoh_morti_conversion(
                    tree, expected_map_ids=expected_ids, staged_dir_by_symbol=staged_syms, palette_budget={"MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F": 10}
                )
                self.assertEqual(res["maps_verified"], 1)
                self.assertEqual(res["actors_verified"], 1)

                # Reject OBJ palette budget > 14
                with self.assertRaisesRegex(ValueError, "exceeds 14/16"):
                    validate_sinnoh_morti_conversion(
                        tree, expected_map_ids=expected_ids, staged_dir_by_symbol=staged_syms, palette_budget={"MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F": 15}
                    )

                # Reject leaked Morti script
                bad_map = json.loads(json.dumps(base_map))
                bad_map["object_events"][0]["script"] = "TwinleafTown_EventScript_Barry"
                (map_dir / "map.json").write_text(json.dumps(bad_map), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "non-Horizon/Morti"):
                    validate_sinnoh_morti_conversion(
                        tree, expected_map_ids=expected_ids, staged_dir_by_symbol=staged_syms
                    )

    def test_slice3_hearthome_gym_overlay_validator_and_review_fixes(self) -> None:
        # 1. Minor #6: Iron Island dock explicit coord uses CanalaveBoat (never dead IronBoat)
        self.assertEqual(
            SINNOH_ACTOR_EXPLICIT_COORDS.get(("IRON_ISLAND", "HorizonSinnoh_CanalaveBoat")),
            (3, 22),
        )
        self.assertNotIn(("IRON_ISLAND", "HorizonSinnoh_IronBoat"), SINNOH_ACTOR_EXPLICIT_COORDS)

        # 2. Blocker #1: M5 Hearthome GymLoad lamp pool must start at y=3 (preserving y=2 warps)
        story_c = (ROOT / "engine/gba/horizon_gba_sinnoh_story.c").read_text(encoding="utf-8")
        m5_section = story_c.split("#ifdef HORIZON_M5_WORLD", 1)[1].split("#else", 1)[0]
        self.assertIn("for (s16 y = 3; y <= 6; y++)", m5_section)
        self.assertNotIn("for (s16 y = 2; y <= 6; y++)", m5_section)

        # 3. Gym header parser + Major #2 Hearthome Gym overlay simulator & validator
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "include/constants").mkdir(parents=True)
            (tree / "include/constants/metatile_behaviors.h").write_text(
                "enum {\n"
                "  MB_NORMAL = 0x00,\n"
                "  MB_MOSSDEEP_GYM_WARP = 0x0E,\n"
                "  MB_NON_ANIMATED_DOOR = 0x60,\n"
                "  MB_COUNTER = 0x80,\n"
                "  NUM_METATILE_BEHAVIORS\n"
                "};\n",
                encoding="utf-8",
            )
            # 16 roles: FLOOR=0, WALL=1, LAMP=2 (role 14), others=0
            synth_row = (0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0)
            hdr = tree / "include/horizon_sinnoh_gym_tiles.h"
            hdr.write_text(
                f"static const struct HorizonSinnohGymTiles sTiles[] = {{\n"
                f"  {{0x1234, 2, 0, {{{', '.join(str(x) for x in synth_row)}}}}},\n"
                f"}};\n",
                encoding="utf-8",
            )
            parsed = load_sinnoh_gym_tiles(hdr)
            self.assertEqual(parsed, {(2, 0): synth_row})

            (tree / "src/data/tilesets").mkdir(parents=True)
            (tree / "src/data/tilesets/metatiles.h").write_text("", encoding="utf-8")
            (tree / "src/data/tilesets/headers.h").write_text("", encoding="utf-8")
            pri_dir = tree / "data/tilesets/primary/morti_building"
            sec_dir = tree / "data/tilesets/secondary/morti_gym"
            pri_dir.mkdir(parents=True)
            sec_dir.mkdir(parents=True)
            # Primary attrs: 0=MB_NORMAL, 1=MB_NORMAL(wall), 2=MB_NORMAL(lamp), 3=MB_MOSSDEEP_GYM_WARP, 4=MB_NON_ANIMATED_DOOR
            (pri_dir / "metatile_attributes.bin").write_bytes(
                pack("<5H", 0x0000, 0x0000, 0x0000, 0x000E, 0x0060)
            )
            (sec_dir / "metatile_attributes.bin").write_bytes(pack("<H", 0x0000))

            # 11x9 Hearthome Entrance Room: walkable floor, y=2 forward warps (3,2),(5,2),(7,2) = mt 4 (MB_NON_ANIMATED_DOOR), exit (5,8) = mt 4
            w, h = 11, 9
            grid = [0x3000] * (w * h)
            for wx in (3, 5, 7):
                grid[2 * w + wx] = 0x3004
            grid[8 * w + 5] = 0x3004

            # Direct simulation preserves all three y=2 forward warps in both state 0 and state 1
            for state in (0, 1):
                sim, blockers = simulate_morti_gym_load_overlay(
                    2, 0, state, grid, w, h, synth_row
                )
                self.assertEqual(blockers, set())
                for wx in (3, 5, 7):
                    self.assertEqual(sim[2 * w + wx] & 0x3FF, 4)
                # Lamp center (5, 5) is solid G_LAMP
                self.assertEqual(sim[5 * w + 5] & 0x3FF, 2)
                self.assertEqual((sim[5 * w + 5] >> 10) & 3, 1)

            lay_dir = tree / "data/layouts/Sinnoh_HEARTHOME_CITY_GYM_ENTRANCE_ROOM"
            lay_dir.mkdir(parents=True)
            (lay_dir / "map.bin").write_bytes(pack(f"<{w * h}H", *grid))
            (lay_dir / "border.bin").write_bytes(pack("<4H", 0, 0, 0, 0))
            (tree / "data/layouts/layouts.json").write_text(
                json.dumps(
                    {
                        "layouts": [
                            {
                                "id": "LAYOUT_H_ENT",
                                "width": w,
                                "height": h,
                                "primary_tileset": "gTileset_SinnohMortiBuilding",
                                "secondary_tileset": "gTileset_SinnohMortiGym",
                                "blockdata_filepath": "data/layouts/Sinnoh_HEARTHOME_CITY_GYM_ENTRANCE_ROOM/map.bin",
                                "border_filepath": "data/layouts/Sinnoh_HEARTHOME_CITY_GYM_ENTRANCE_ROOM/border.bin",
                            }
                        ]
                    }
                ),
                encoding="utf-8",
            )
            map_dir = tree / "data/maps/Sinnoh_HEARTHOME_CITY_GYM_ENTRANCE_ROOM"
            map_dir.mkdir(parents=True)
            tw_dir = tree / "data/maps/Sinnoh_TwinleafTown_GuestHouse_2F"
            tw_dir.mkdir(parents=True)
            (tw_dir / "map.json").write_text(
                json.dumps(
                    {
                        "id": "MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F",
                        "layout": "LAYOUT_H_ENT",
                        "connections": None,
                        "warp_events": [
                            {"x": 5, "y": 8, "elevation": 3, "dest_map": "MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM", "dest_warp_id": "0"}
                        ],
                        "object_events": [],
                        "bg_events": [],
                        "coord_events": [],
                    }
                ),
                encoding="utf-8",
            )
            for stub_dir, stub_id in (
                ("Sinnoh_HEARTHOME_CITY", "MAP_SINNOH_HEARTHOME_CITY"),
                ("Sinnoh_HEARTHOME_CITY_GYM_TRAINER_ROOM_1", "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_1"),
            ):
                sdir = tree / "data/maps" / stub_dir
                sdir.mkdir(parents=True)
                (sdir / "map.json").write_text(
                    json.dumps(
                        {
                            "id": stub_id,
                            "layout": "LAYOUT_H_ENT",
                            "connections": None,
                            "warp_events": [
                                {"x": 5, "y": 8, "elevation": 3, "dest_map": "MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM", "dest_warp_id": "0"}
                            ],
                            "object_events": [],
                            "bg_events": [],
                            "coord_events": [],
                        }
                    ),
                    encoding="utf-8",
                )
            (tree / "data/maps/map_groups.json").write_text(
                json.dumps(
                    {
                        "group_order": ["gSinnoh"],
                        "gSinnoh": [
                            "Sinnoh_TwinleafTown_GuestHouse_2F",
                            "Sinnoh_HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
                            "Sinnoh_HEARTHOME_CITY",
                            "Sinnoh_HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
                        ],
                    }
                ),
                encoding="utf-8",
            )
            good_gym_map = {
                "id": "MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
                "layout": "LAYOUT_H_ENT",
                "connections": None,
                "warp_events": [
                    {"x": 5, "y": 8, "elevation": 3, "dest_map": "MAP_SINNOH_HEARTHOME_CITY", "dest_warp_id": "0"},
                    {"x": 3, "y": 2, "elevation": 3, "dest_map": "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_1", "dest_warp_id": "0"},
                    {"x": 5, "y": 2, "elevation": 3, "dest_map": "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_1", "dest_warp_id": "0"},
                    {"x": 7, "y": 2, "elevation": 3, "dest_map": "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_1", "dest_warp_id": "0"},
                ],
                "object_events": [],
                "bg_events": [
                    {"type": "sign", "x": 5, "y": 5, "elevation": 3, "player_facing_dir": "BG_EVENT_PLAYER_FACING_ANY", "script": "HorizonSinnoh_GymPuzzle"},
                ],
                "coord_events": [],
            }
            (map_dir / "map.json").write_text(json.dumps(good_gym_map), encoding="utf-8")

            staged_syms = {
                "gTileset_SinnohMortiBuilding": "data/tilesets/primary/morti_building",
                "gTileset_SinnohMortiGym": "data/tilesets/secondary/morti_gym",
            }
            expected_ids = {
                "TwinleafTown_GuestHouse_2F": "MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F",
                "HEARTHOME_CITY_GYM_ENTRANCE_ROOM": "MAP_SINNOH_HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
            }
            with (
                mock.patch(
                    "tools.ds_to_gba.sinnoh_morti_m5.EXPECTED_HORIZON_SINNOH_MAPS",
                    ("TwinleafTown_GuestHouse_2F", "HEARTHOME_CITY_GYM_ENTRANCE_ROOM"),
                ),
                mock.patch("tools.ds_to_gba.sinnoh_morti_m5.RETAINED_HORIZON_SINNOH_MAPS", frozenset()),
                mock.patch("tools.ds_to_gba.sinnoh_morti_m5._BUILDING_ELEVATORS", {}),
            ):
                res = validate_sinnoh_morti_conversion(
                    tree,
                    expected_map_ids=expected_ids,
                    staged_dir_by_symbol=staged_syms,
                    gym_tiles_override=parsed,
                )
                self.assertEqual(res["gym_overlay_states_verified"], 2)

                # Cross-map warp using MB_MOSSDEEP_GYM_WARP (mt 3) MUST fail (DoMossdeepGymWarp skips object_events)!
                moss_grid = list(grid)
                moss_grid[2 * w + 5] = 0x3003
                (lay_dir / "map.bin").write_bytes(pack(f"<{w * h}H", *moss_grid))
                with self.assertRaisesRegex(ValueError, "MB_MOSSDEEP_GYM_WARP on a cross-map warp"):
                    validate_sinnoh_morti_conversion(
                        tree,
                        expected_map_ids=expected_ids,
                        staged_dir_by_symbol=staged_syms,
                        gym_tiles_override=parsed,
                    )

                # If a warp sits inside the lamp pool (y=3), overlay paints G_FLOOR (MB_NORMAL) -> MUST fail!
                bad_grid = list(grid)
                bad_grid[3 * w + 3] = 0x3004
                (lay_dir / "map.bin").write_bytes(pack(f"<{w * h}H", *bad_grid))
                bad_gym_map = json.loads(json.dumps(good_gym_map))
                bad_gym_map["warp_events"][1]["y"] = 3
                (map_dir / "map.json").write_text(json.dumps(bad_gym_map), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "non-warp behavior"):
                    validate_sinnoh_morti_conversion(
                        tree,
                        expected_map_ids=expected_ids,
                        staged_dir_by_symbol=staged_syms,
                        gym_tiles_override=parsed,
                    )

        # 5. Major #3 & Minor #4: M5 relocation guards and Gym exit-warp selector stay strictly under HORIZON_M5_WORLD
        m5_c = (ROOT / "engine/gba/horizon_gba_m5.c").read_text(encoding="utf-8")
        self.assertIn("SavedPlayerIsSurfing", m5_c)
        self.assertIn("SelectSinnohGymExitWarp", m5_c)
        self.assertIn("MetatileBehavior_IsSurfableWaterOrUnderwater", m5_c)
        self.assertIn("MAP_SINNOH_ROUTE219", m5_c)
        m4_c = (ROOT / "engine/gba/horizon_gba_m4.c").read_text(encoding="utf-8")
        self.assertIn("HorizonSinnoh_IsGymMap(dest)", m4_c)


@unittest.skipUnless(
    LOCAL_MORTI.is_dir() and LOCAL_EMERALD.is_dir(),
    "private pinned sinnoh-pokeemerald-expansion and/or pokeemerald-expansion 1.17.2 unavailable",
)
class SinnohMortiDonorTests(unittest.TestCase):
    """Integration tests backed by pinned local Sinnoh-pokeemerald-expansion & 1.17.2 checkouts."""

    def test_extract_archive_validate_manifest_and_full_staging_dry_run(self) -> None:
        target_mb_header = LOCAL_EMERALD / "include/constants/metatile_behaviors.h"
        valid_1172 = set(load_metatile_behavior_names(target_mb_header).keys())
        self.assertEqual(len(valid_1172), 0xF0)

        with tempfile.TemporaryDirectory() as tmp:
            archived_morti = extract_morti_archive(
                LOCAL_MORTI,
                load_morti_lock_commit(),
                Path(tmp) / "morti_archive",
                required_morti_paths(),
                require_head_match=True,
            )

            info = validate_manifest(archived_morti)
            self.assertEqual(info["total_horizon_maps"], 355)
            self.assertEqual(info["retained_count"], 21)
            self.assertEqual(info["mapped_count"], 334)
            self.assertEqual(len(info["unique_morti_maps"]), 318)
            self.assertEqual(len(info["primary_tilesets"]), 2)
            self.assertEqual(len(info["secondary_tilesets"]), 41)
            # Lavaridge is allowed for Stark Mountain, outside this 355-map manifest.
            base_callbacks = MORTI_BUILTIN_1172_CALLBACKS - {"InitTilesetAnim_Lavaridge"}
            self.assertEqual(set(info["unique_callbacks"]), base_callbacks | MORTI_CUSTOM_ANIM_CALLBACK_NAMES.keys())
            for horizon_name, meta in info["maps"].items():
                self.assertEqual(meta["layout_version"], "emerald", horizon_name)
                self.assertGreater(meta["width"], 0)
                self.assertGreater(meta["height"], 0)

            resolved_paths = required_morti_paths(archived_morti)
            self.assertEqual(resolved_paths, sorted(set(resolved_paths)))
            for rel in resolved_paths:
                self.assertTrue((archived_morti / rel).exists(), f"Missing archived path {rel}")

            # Strict behavior verification: Morti must match 1.17.2 1-to-1 by MB_* name
            morti_mb_header = archived_morti / "include/constants/metatile_behaviors.h"
            behavior_table = verify_morti_behaviors(morti_mb_header, target_mb_header)
            self.assertEqual(len(behavior_table), 0xF0)
            self.assertEqual(behavior_table, {i: i for i in range(0xF0)})

            # Verify every placed metatile across all 334 mapped layouts uses a valid non-scratch behavior
            placed_report = verify_placed_map_behaviors(
                archived_morti, info, behavior_table, valid_1172
            )
            self.assertGreater(placed_report["checked_cells"], 100_000)
            self.assertTrue(set(placed_report["unique_placed_behaviors"]).issubset(valid_1172))

            # Full staging dry-run into a temporary copy of real 1.17.2 headers/sources
            tree = Path(tmp) / "stage"
            files_to_copy = [
                "src/data/tilesets/graphics.h",
                "src/data/tilesets/metatiles.h",
                "src/data/tilesets/headers.h",
                "include/tilesets.h",
                "src/tileset_anims.c",
                "include/tileset_anims.h",
                "include/constants/metatile_behaviors.h",
            ]
            for rel in files_to_copy:
                dst = tree / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(LOCAL_EMERALD / rel, dst)

            vanilla_headers_before = (tree / "src/data/tilesets/headers.h").read_text(encoding="utf-8")
            report = stage_morti_tilesets(tree, archived_morti, info)

            self.assertEqual(report["primary_count"], 2)
            self.assertEqual(report["secondary_count"], 41)
            self.assertEqual(report["total_tilesets"], 43)
            self.assertEqual(
                report["custom_callbacks"],
                ["InitTilesetAnim_SinnohMortiEternaGym", "InitTilesetAnim_SinnohMortiMauville"],
            )
            self.assertEqual(len(report["reused_builtin_callbacks"]), 11)
            self.assertEqual(report["staged_anim_frames"], 3)
            self.assertEqual(
                report["dir_map"]["gTileset_General"],
                "data/tilesets/primary/morti_general",
            )
            self.assertEqual(
                report["dir_map"]["gTileset_EternaGym"],
                "data/tilesets/secondary/morti_eterna_gym",
            )

            # Vanilla Hoenn tileset declarations must be 100% untouched before #ifdef HORIZON_M5_WORLD
            headers_after = (tree / "src/data/tilesets/headers.h").read_text(encoding="utf-8")
            self.assertTrue(headers_after.startswith(vanilla_headers_before.rstrip()))
            self.assertIn("const struct Tileset gTileset_SinnohMortiGeneral =", headers_after)
            self.assertIn("const struct Tileset gTileset_SinnohMortiEternaGym =", headers_after)

            # Validate every staged tileset on disk
            for donor_sym, ts in report["tilesets"].items():
                role = ts["role"]
                tile_lim = PRIMARY_TILE_LIMIT if role == "primary" else SECONDARY_TILE_LIMIT
                meta_lim = PRIMARY_METATILE_LIMIT if role == "primary" else SECONDARY_METATILE_LIMIT
                self.assertLessEqual(ts["staged_tiles"], tile_lim, donor_sym)
                self.assertLessEqual(ts["metatiles"], meta_lim, donor_sym)
                self.assertEqual(ts["attribute_bytes"], ts["metatiles"] * 2, donor_sym)
                self.assertEqual(ts["staged_palettes"], TOTAL_PAL_SLOTS, donor_sym)

                staged_dir = tree / ts["staged_dir"]
                png_bytes = (staged_dir / "tiles.png").read_bytes()
                w, h = unpack_from(">II", png_bytes, 16)
                self.assertLessEqual((w // 8) * (h // 8), tile_lim, donor_sym)

                attr_bytes = (staged_dir / "metatile_attributes.bin").read_bytes()
                self.assertEqual(len(attr_bytes), ts["metatiles"] * 2, donor_sym)
                for (val,) in iter_unpack("<H", attr_bytes):
                    beh = val & 0xFF
                    layer = (val >> 12) & 0xF
                    self.assertIn(beh, valid_1172, f"{donor_sym}: invalid behavior 0x{beh:02X}")
                    self.assertIn(layer, VALID_EMERALD_LAYER_TYPES, f"{donor_sym}: invalid layer {layer}")

                for slot in range(TOTAL_PAL_SLOTS):
                    self.assertTrue((staged_dir / "palettes" / f"{slot:02d}.pal").is_file())

            # Confirm gTileset_Snowpoint unused slot 0 (0x30FF) was normalized cleanly to 0x0000
            snow_attrs = (tree / report["dir_map"]["gTileset_Snowpoint"] / "metatile_attributes.bin").read_bytes()
            self.assertEqual(unpack_from("<H", snow_attrs, 0)[0], 0x0000)

            # Confirm Eterna Gym custom animation frames & C code staged cleanly
            for i in range(3):
                self.assertTrue(
                    (tree / f"data/tilesets/secondary/morti_eterna_gym/anim/flowers/{i}.png").is_file()
                )
            anims_c_after = (tree / "src/tileset_anims.c").read_text(encoding="utf-8")
            self.assertIn("void InitTilesetAnim_SinnohMortiEternaGym(void)", anims_c_after)
            anims_h_after = (tree / "include/tileset_anims.h").read_text(encoding="utf-8")
            self.assertIn("void InitTilesetAnim_SinnohMortiEternaGym(void);", anims_h_after)


if __name__ == "__main__":
    unittest.main()
