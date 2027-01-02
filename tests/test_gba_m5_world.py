"""Asset-free host coverage for M5's Plaza, authored parties and live HZSV logic."""

import argparse
import copy
import ctypes
from hashlib import sha256
import itertools
import io
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import tarfile
import unittest
from unittest.mock import patch
import zlib
from pathlib import Path

try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None

from tools import gba_build, gba_gen_m5
from tools.ds_to_gba import scene_details_m5 as scenes
from tools.ds_to_gba import region_charts_m5 as charts, world_championship_m5 as stadium


ROOT = Path(__file__).resolve().parents[1]
GBA = ROOT / "engine/gba"
CANONICAL = (2927, 2929, 2931, 2932)
ALTERNATE = (2928, 2930, 2931, 2932)


class M5WorldMapTests(unittest.TestCase):
    def test_zero_seal_stadium_hint_fits_both_journal_rows(self):
        from tools import l10n_lint

        rows = json.loads((ROOT / "l10n/de/ui_horizon.json").read_text())["entries"].values()
        status = next(row for row in rows if row["symbol"] == "sJournalStatusNoSeals")
        targets = next(row for row in rows if row["symbol"] == "sJournalNextRedHoennSinnoh")
        back = next(row for row in rows if row["en"] == "START: BACK")
        source = (GBA / "horizon_gba_m5.c").read_text()
        for row in (status, targets):
            self.assertIn(f'static const u8 {row["symbol"]}[] = _("{row["en"]}");', source)
        env = l10n_lint.default_font_env()
        for lang, card, mountain in (("en", "Card", "Mt. Silver"), ("tr", "Pass", "Silberberg")):
            with self.subTest(lang=lang):
                self.assertIn(card + ": A {RIGHT_ARROW} SELECT", status[lang])
                for name in (mountain, "Hoenn", "Sinnoh"):
                    self.assertIn(name, targets[lang])
                # Window is 28 tiles wide with 3 px inset at either end.
                top, bottom, key = (l10n_lint.measure_line_px(row[lang], "FONT_SMALL", env)
                                    for row in (status, targets, back))
                self.assertLessEqual(top + key + 4, 218)
                self.assertLessEqual(bottom, 218)

    def test_only_the_selected_label_gets_a_gold_overlay(self):
        chart = stadium.world_map_pixels()
        for name in stadium.WORLD_MAP_LANDMARKS:
            ink = set(stadium._chart_ink(name, *stadium._CHART_LABELS[name]))
            self.assertEqual({chart[y * 240 + x] for x, y in ink}, {15}, name)
            left, top, rows = stadium.world_map_highlight(name)
            overlay = {}
            for idx, row in enumerate(rows):
                for bit in range(8):
                    color = (row >> (bit * 4)) & 15
                    if color:
                        x = (left + idx // 8 % 6) * 8 + bit
                        y = (top + idx // 48) * 8 + idx % 8
                        overlay[x, y] = color
            self.assertEqual(overlay, dict.fromkeys(ink, 5), name)

    def test_native_tiles_reconstruct_the_deterministic_240_by_160_chart(self):
        pixels = stadium.world_map_pixels()
        tiles, tilemap, palette = stadium.world_map_assets()
        self.assertEqual(stadium.world_map_assets(), (tiles, tilemap, palette))
        self.assertEqual(len(pixels), 240 * 160)
        self.assertEqual(len(palette), 16 * 2)
        self.assertLessEqual(len(tiles), 16 * 1024)
        self.assertEqual(len(tiles) % 32, 0)
        entries = struct.unpack("<1024H", tilemap)
        self.assertLess(max(entries), len(tiles) // 32)
        rebuilt = bytearray()
        for y in range(160):
            for x in range(240):
                tile = entries[y // 8 * 32 + x // 8]
                pair = tiles[tile * 32 + y % 8 * 4 + x % 8 // 2]
                rebuilt.append((pair >> (4 * (x % 2))) & 15)
        self.assertEqual(rebuilt, pixels)

    def test_landmark_coordinates_match_the_chart_geography(self):
        points = stadium.WORLD_MAP_LANDMARKS
        # Pin the projected Japan mask from 3f7c508 independently of relief and palette.
        japan = stadium._coast_pixels()
        coords = bytes(value for point in sorted(japan) for value in point)
        self.assertEqual(sha256(coords).hexdigest(),
                         "b66b3ee8d86b046fe9811077daa2487b3ccb82873ba432b58be4859c41568685")
        self.assertEqual(points, {"JOHTO": (122, 80), "INDIGO": (143, 79), "KANTO": (160, 88),
                                  "HOENN": (77, 84), "SINNOH": (202, 25), "STADIUM": (194, 109)})
        island = stadium._stadium_pixels()
        self.assertTrue(island.isdisjoint(japan))
        for name, point in points.items():
            self.assertIn(point, island if name == "STADIUM" else japan, name)
        for x, y in stadium.WORLD_PORTS:
            pier = {(x+dx, y+dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
            self.assertTrue(pier & japan and pier - japan, (x, y))

    def test_world_labels_clear_coasts_and_every_cursor_and_player_position(self):
        labels = stadium._CHART_LABELS
        self.assertEqual(set(labels), set(stadium.WORLD_MAP_LANDMARKS) | {"WORLD MAP"})
        occupied = stadium._coast_pixels() | stadium._stadium_pixels()
        for name, (x, y) in stadium.WORLD_MAP_LANDMARKS.items():
            # Both sprites are 16x16. The head sits 15 pixels above the cursor.
            self.assertTrue(2 <= x-8 and x+7 < 238 and 2 <= y-23 and y+7 < 126, name)
            occupied.update((u, v) for u in range(x-8, x+8) for v in range(y-23, y+8))
        for name, (x, y) in labels.items():
            width = sum(4 if char in "I " else 6 for char in name) - 1
            # Include the one-pixel ink outline around the seven-pixel capitals.
            box = {(u, v) for u in range(x-1, x+width+1) for v in range(y-1, y+8)}
            self.assertTrue(all(2 <= u < 238 and 2 <= v < 126 for u, v in box), name)
            self.assertTrue(occupied.isdisjoint(box), name)
            if name in stadium.WORLD_MAP_LANDMARKS:
                # Leave room for the cursor, but keep the name within 20 pixels of its pin.
                px, py = stadium.WORLD_MAP_LANDMARKS[name]
                self.assertLess(min((u-px)**2 + (v-py)**2 for u, v in box), 20**2, name)
            occupied.update(box)

    @unittest.skipIf(Image is None, "Pillow unavailable for preview decode")
    def test_indexed_chart_round_trips_as_a_3x_preview(self):
        preview = Image.frombytes("P", (240, 160), stadium.world_map_pixels())
        preview.putpalette([channel for rgb in stadium.WORLD_MAP_PALETTE for channel in rgb])
        expanded = preview.resize((720, 480), Image.Resampling.NEAREST).convert("RGB")
        for x, y in stadium.WORLD_MAP_LANDMARKS.values():
            self.assertEqual(expanded.getpixel((x * 3 + 1, y * 3 + 1)),
                             stadium.WORLD_MAP_PALETTE[preview.getpixel((x, y))])


@unittest.skipIf(Image is None, "Pillow is required for 4bpp scene artwork")
class M5SceneTests(unittest.TestCase):
    def test_local_bank_preserves_navigation_animation_border_and_script_tiles(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            (tree / "src/data/tilesets").mkdir(parents=True)
            primary = tree / "data/tilesets/primary/building"
            secondary = tree / "data/tilesets/secondary/cable_club"
            for path in (primary, secondary):
                path.mkdir(parents=True)
            scenes.write_words(primary / "metatiles.bin", [0] * 8)
            scenes.write_words(primary / "metatile_attributes.bin", [0])
            # A step warp, ice, a border, and a door opened by a field script.
            refs = [(0xC200,)*4 + (0,)*4, (0xB200,)*4 + (0,)*4, (0xA202,)*8, (0x9203,)*8]
            scenes.write_words(secondary / "metatiles.bin", list(itertools.chain(*refs)))
            scenes.write_words(secondary / "metatile_attributes.bin", [0x2060, 0x20, 0x8, 0x1069])
            native = tuple(bytes([i])*64 for i in (4, 6, 8, 9))
            (secondary / "tiles.png").write_bytes(scenes._tile_png(native, scenes.GOLD))
            layout = dict(width=3, height=1, primary_tileset="gTileset_Building", secondary_tileset="gTileset_CableClub",
                          blockdata_filepath="map.bin", border_filepath="border.bin")
            scenes.write_words(tree / "map.bin", [0x3200, 0x4601, 0x3201])
            scenes.write_words(tree / "border.bin", [0x202])
            scene = scenes.Scene(tree, layout, "WorldHall", scenes.GOLD, reserved=(1,), scripted=(0x203,))
            self.assertEqual(scene.slot, 8)
            scene.draw.line((0, 7, 30, 7), 12)
            report = scene.finish()
            self.assertEqual(report["changed_cells"], 2)
            self.assertEqual(layout["secondary_tileset"], "gTileset_HorizonWorldHall")
            out = secondary.parent / "HorizonWorldHall"
            self.assertEqual(scenes.read_hns_sheet((out / "tiles.png").read_bytes())[:4], native)
            self.assertEqual(scenes.metatiles(out)[2:4], refs[2:4])
            blocks = scenes.words(tree / "map.bin")
            attributes = scenes.words(out / "metatile_attributes.bin")
            self.assertEqual(attributes[3], 0x1069)
            self.assertEqual([b & 0xFC00 for b in blocks], [0x3000, 0x4400, 0x3000])
            self.assertEqual([attributes[(b & 0x3FF) - 512] & 0xFFF for b in blocks], [0x60, 0, 0])
            self.assertEqual(blocks[2], 0x3201)
            self.assertEqual(scenes.words(secondary / "metatile_attributes.bin"), [0x2060, 0x20, 8, 0x1069])


class M5RegionalMapContractsTests(unittest.TestCase):
    def test_maps_use_the_native_cursor_grid_without_ds_town_map_donors(self):
        self.assertFalse(any("pokegear/map" in path for path in stadium.HEARTGOLD_DONOR_PATHS))
        self.assertFalse(any("town_map/" in path for path in stadium.DONOR_PATHS))
        self.assertEqual((charts.BASE, charts.COLORS, charts.WIDTH, charts.HEIGHT), (112, 48, 28, 15))
        self.assertEqual(charts.dimensions([(1, 0), (2, 0), (1, 1)]), (1, 0, 2, 1))
        self.assertEqual(charts.dimensions([(1, 0), (1, 1)]), (1, 0, 1, 2))

    def test_grids_round_trip_with_no_duplicate_or_unreachable_cells(self):
        with tempfile.TemporaryDirectory() as work:
            for region, sites in charts.EXTRA.items():
                cells = charts.chart_cells(region, {})
                layout = Path(work) / charts.LAYOUTS[region]
                layout.write_text("grid = {\n};\n")
                charts.write_layout(layout, cells, {n: "MAPSEC_" + n for n in sites})
                self.assertEqual(charts.parse_grid(layout.read_text()), {p: n for n, p in sites.items()})
                point = next(iter(sites.values()))
                with self.assertRaisesRegex(ValueError, "would obscure"):
                    charts.chart_cells(region, {point: "CITY"})
        with self.assertRaisesRegex(ValueError, "28 × 15"):
            charts.parse_grid("MAPSEC_NONE")

    def test_section_numbers_keep_all_four_reserved_values(self):
        rows = [dict(id="MAPSEC_JOHTO_NEW_BARK_TOWN"), *[dict(id=str(n)) for n in range(183)],
                dict(id="MAPSEC_SINNOH_GREAT_MARSH_GATE"), dict(id="MAPSEC_SINNOH_LOST_TOWER")]
        ids = charts.section_ids(rows)
        self.assertEqual(ids["MAPSEC_JOHTO_NEW_BARK_TOWN"], 0x100)
        self.assertEqual(ids["MAPSEC_NONE"], 440)
        self.assertEqual(ids["MAPSEC_SINNOH_GREAT_MARSH_GATE"], 441)
        self.assertEqual(ids["MAPSEC_SINNOH_LOST_TOWER"], 442)

    def test_pillow_is_optional_until_m5_staging(self):
        with patch.object(stadium, "Image", None):
            self.assertEqual(len(stadium.world_map_pixels()), 240 * 160)
            with self.assertRaisesRegex(ValueError, "requires Pillow"):
                stadium.convert(Path("unused"), Path("unused"))


@unittest.skipIf(Image is None, "Pillow is optional for stdlib-only make check")
class M5RegionalMapConversionTests(unittest.TestCase):
    def test_affine_export_rejects_tiles_and_colors_above_the_hardware_budget(self):
        image = Image.new("P", (240, 144))
        image.putpalette([0] * 768)
        for i in range(257):
            x, y = 8 * (i % 30), 8 * (i // 30)
            image.putpixel((x, y), i % 16)
            image.putpixel((x+1, y), i // 16)
        with self.assertRaisesRegex(ValueError, "256 unique"):
            charts.affine_assets(image)
        for i in range(49):
            image.putpixel((i, 0), i)
        with self.assertRaisesRegex(ValueError, "48 reserved"):
            charts.affine_assets(image)

    @unittest.skipUnless(all((ROOT/".local"/d).exists() for d in ("pokehns-expansion", "sinnoh-pokeemerald-expansion")),
                         "Private M5 chart sources are optional for host tests")
    def test_donor_charts_keep_routes_landmarks_and_reconstruct_every_pixel(self):
        from tools.ds_to_gba import johto_m92_expansion, johto_m93_legendaries, sinnoh_m94_expansion, sinnoh_m94b_battlezone
        # List playable stops independently of the donor and the conversion
        # tables, so deleting a landmark from either cannot hide a regression.
        stops = {
            "johto": """
                NEW_BARK_TOWN CHERRYGROVE_CITY VIOLET_CITY AZALEA_TOWN GOLDENROD_CITY ECRUTEAK_CITY
                OLIVINE_CITY CIANWOOD_CITY MAHOGANY_TOWN BLACKTHORN_CITY SPROUT_TOWER RUINS_OF_ALPH
                UNION_CAVE SLOWPOKE_WELL ILEX_FOREST NATIONAL_PARK BURNED_TOWER TIN_TOWER
                OLIVINE_LIGHTHOUSE WHIRL_ISLANDS MT_MORTAR LAKE_OF_RAGE ICE_PATH DRAGONS_DEN DARK_CAVE
                TOHJO_FALLS VICTORY_ROAD INDIGO_PLATEAU MT_SILVER BELLCHIME_TRAIL RADIO_TOWER
                ROCKET_HQ OLIVINE_HARBOR
            """,
            "sinnoh": """
                TWINLEAF_TOWN SANDGEM_TOWN JUBILIFE_CITY OREBURGH_CITY FLOAROMA_TOWN ETERNA_CITY
                HEARTHOME_CITY SOLACEON_TOWN VEILSTONE_CITY PASTORIA_CITY CELESTIC_TOWN CANALAVE_CITY
                SNOWPOINT_CITY SUNYSHORE_CITY FIGHT_AREA SURVIVAL_AREA RESORT_AREA LAKE_VERITY
                VERITY_LAKEFRONT LAKE_VALOR VALOR_LAKEFRONT LAKE_ACUITY ACUITY_LAKEFRONT OREBURGH_MINE
                OREBURGH_GATE RAVAGED_PATH FLOAROMA_MEADOW VALLEY_WINDWORKS FUEGO_IRONWORKS ETERNA_FOREST
                OLD_CHATEAU WAYWARD_CAVE MT_CORONET SPEAR_PILLAR SOLACEON_RUINS TROPHY_GARDEN
                POKEMON_MANSION GREAT_MARSH_GATE SENDOFF_SPRING TURNBACK_CAVE IRON_ISLAND FULLMOON_ISLAND
                SNOWPOINT_TEMPLE VICTORY_ROAD POKEMON_LEAGUE STARK_MOUNTAIN DISTORTION_WORLD SPRING_PATH LOST_TOWER
            """,
        }
        anchors = {
            "johto": {"NEW_BARK_TOWN": (19, 10), "ECRUTEAK_CITY": (10, 2), "INDIGO_PLATEAU": (24, 3),
                      "GOLDENROD_CITY": (8, 8), "MT_SILVER": (20, 5), "LAKE_OF_RAGE": (15, 0),
                      **johto_m92_expansion.MAP_SECTION_POINTS, **johto_m93_legendaries.MAP_SECTION_POINTS},
            "sinnoh": {"TWINLEAF_TOWN": (2, 14), "CANALAVE_CITY": (0, 10), "SNOWPOINT_CITY": (10, 0),
                       "HEARTHOME_CITY": (11, 10), "SOLACEON_TOWN": (14, 8), "IRON_ISLAND": (1, 5),
                       **{k: v[:2] for m in (sinnoh_m94_expansion, sinnoh_m94b_battlezone) for k, v in m.CHART.items()}},
        }
        for region, routes in (("johto", range(26, 47)), ("sinnoh", range(201, 231))):
            image, grid = charts.donor(region)
            cells = charts.chart_cells(region, grid)
            self.assertTrue(charts.OMIT[region].isdisjoint(cells))
            self.assertEqual(set(cells), set(stops[region].split()) | {f"ROUTE_{i}" for i in routes})
            for key, point in anchors[region].items():
                self.assertEqual(cells[key][0], point, key)
            if region == "sinnoh":
                self.assertTrue({(13, 10), (14, 10), (14, 9)} <= set(cells["ROUTE_209"]))
                self.assertEqual(cells["ROUTE_224"], [(22, 6), (22, 7)])
            with tempfile.TemporaryDirectory() as work:
                tree = Path(work)
                (tree / charts.ART).mkdir(parents=True)
                row = charts.write_art(tree, region, image, cells)
                self.assertLessEqual(row["tiles"], 256)
                self.assertLessEqual(row["palette_colors"], 48)
                stem = tree / charts.ART / ("map_" + region)
                affine = stem.with_suffix(".bin").read_bytes()
                dex = stem.with_name(stem.name + "_dex.bin").read_bytes()
                self.assertEqual(struct.unpack("<1024H", dex), tuple(affine))
                rebuilt = Image.new("RGB", image.size)
                with Image.open(stem.with_suffix(".png")) as sheet:
                    self.assertTrue(all(112 <= i < 160 for i in sheet.tobytes()))
                    for y in range(18):
                        for x in range(30):
                            top = affine[y*32+x]*8
                            rebuilt.paste(sheet.crop((0, top, 8, top+8)).convert("RGB"), (x*8, y*8))
                self.assertEqual(rebuilt.tobytes(), image.convert("RGB").tobytes())


class M5PlazaTests(unittest.TestCase):
    def test_plaza_is_appended_and_all_interactions_are_reachable(self):
        self.assertEqual(stadium.GROUP, 0x53)
        self.assertEqual(stadium.MAP_IDS[6], "MAP_HORIZON_WORLD_STADIUM_PLAZA")
        rows = stadium.plaza_rows()
        stadium.validate_plaza(rows)
        # Straight aisles on both sides of the monument plaque pass under the arch.
        for x in (13, 15):
            for y in range(14, 25):
                self.assertEqual(rows[y][x] & 0xFC00, 0x3000, (x, y))
        self.assertEqual(rows[17][14] & 0xFC00, 0x3400)

    def test_plaza_validation_rejects_blocked_paths_and_surf_access(self):
        x, y = stadium.PLAZA_PIER
        rows = stadium.plaza_rows()
        rows[y - 1][11:18] = [cell | 0x400 for cell in rows[y - 1][11:18]]
        with self.assertRaisesRegex(ValueError, "cannot be reached|blocked route"):
            stadium.validate_plaza(rows)
        rows = stadium.plaza_rows()
        rows[y][x + 1] = 0x1170
        with self.assertRaisesRegex(ValueError, "open path"):
            stadium.validate_plaza(rows)


class M5RegionalGraphicsTests(unittest.TestCase):
    def test_platinum_story_grunts_match_pinned_genders(self):
        for slot in range(1936, 1946):
            self.assertEqual(stadium.REGIONAL_PORTRAITS[f"TRAINER_HORIZON_SINNOH_STORY_{slot}"],
                             "Horizon Galactic Grunt " + ("F" if slot == 1945 else "M"))

    def test_complete_named_regional_coverage(self):
        expected = {
            "TRAINER_" + name for name in (
                "FALKNER", "BUGSY", "WHITNEY", "MORTY", "CHUCK", "PRYCE", "CLAIR",
                "WILL", "KOGA", "BRUNO", "KAREN", "LANCE", "SILVER", "PROTON", "PETREL", "ARIANA", "ARCHER")
        } | {"TRAINER_HORIZON_JASMINE", "TRAINER_HORIZON_BARRY"}
        expected |= {"TRAINER_HORIZON_KANTO_" + gym + suffix
                     for gym in ("BROCK", "MISTY", "LT_SURGE", "ERIKA", "JANINE", "SABRINA", "BLAINE", "BLUE")
                     for suffix in ("", "_REMATCH")}
        expected |= {"TRAINER_HORIZON_KANTO_" + slot for slot in ("MENTOR", "RED", "MOON", "HIDEOUT", "SILPH")}
        expected |= {"TRAINER_HORIZON_SINNOH_" + name for name in (
            "ROARK", "GARDENIA", "FANTINA", "MAYLENE", "WAKE", "BYRON", "CANDICE", "VOLKNER",
            "AARON", "BERTHA", "FLINT", "LUCIAN", "CYNTHIA", "BARRY_203", "BARRY_HEARTHOME",
            "BARRY_PASTORIA", "BARRY_CANALAVE", "BARRY_LEAGUE", "MARS_WINDWORKS", "MARS_VERITY",
            "MARS_SPEAR", "JUPITER_ETERNA", "JUPITER_SPEAR", "SATURN_VALOR", "SATURN_HQ",
            "CYRUS_CELESTIC", "CYRUS_HQ", "CYRUS_DISTORTION")}
        expected |= {f"TRAINER_HORIZON_SINNOH_STORY_{slot}" for slot in range(1936, 1946)}
        self.assertEqual(set(stadium.REGIONAL_PORTRAITS), expected)
        self.assertEqual(len(expected), 78)
        self.assertEqual(len(stadium.HEARTGOLD_PORTRAITS), 16)
        self.assertEqual(len(stadium.PLATINUM_PORTRAITS), 19)
        converted = {"Horizon " + slug.replace("_", " ").title() for slug in
                     (*stadium.HEARTGOLD_PORTRAITS, *stadium.PLATINUM_PORTRAITS, "cynthia")}
        self.assertEqual({pic for pic in stadium.REGIONAL_PORTRAITS.values() if pic.startswith("Horizon ")}, converted)
        self.assertEqual(stadium.PARTNER_PORTRAITS, {"PARTNER_HORIZON_BARRY": "Horizon Barry"})

    def test_m5_party_overrides_preserve_unmodified_fields(self):
        expected = dict(stadium.REGIONAL_PORTRAITS, TRAINER_STEVEN="Steven")
        previous = dict.fromkeys(expected, "Cooltrainer M")
        previous["TRAINER_STEVEN"] = "Steven"

        def party_file(portraits, *, with_regional_classes=False):
            parties = []
            for symbol, pic in portraits.items():
                trainer_class = stadium.REGIONAL_CLASSES.get(pic, "Cooltrainer") if with_regional_classes else "Cooltrainer"
                name = "Grunt" if trainer_class == "Galactic" else "Trainer"
                parties.append(f"=== {symbol} ===\nName: {name}\nClass: {trainer_class}\nPic: {pic}\n"
                               "Gender: Male\nAI: Basic Trainer\n\nRattata\nLevel: 5\n")
            return "\n".join(parties)

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trainers.party"
            path.write_text(party_file(previous))
            stadium.install_regional_portraits(path)
            for portrait, title in (("Champion Rival Frlg", "Leader"), ("Horizon Silver", "Rival"),
                                    ("Horizon Barry", "Rival")):
                self.assertIn(f"Class: {title}\nPic: {portrait}\n", path.read_text())
            self.assertEqual(path.read_text(), party_file(expected, with_regional_classes=True))
            stadium.install_regional_portraits(path)
            self.assertEqual(path.read_text(), party_file(expected, with_regional_classes=True))

            del previous["TRAINER_HORIZON_KANTO_BLUE_REMATCH"]
            path.write_text(party_file(previous))
            with self.assertRaisesRegex(ValueError, "TRAINER_HORIZON_KANTO_BLUE_REMATCH"):
                stadium.install_regional_portraits(path)
            self.assertEqual(path.read_text(), party_file(previous))

    def test_postgame_trainer_banks_follow_the_last_released_johto_opponent(self):
        from tools.ds_to_gba.hgss_postgame_m23 import TEAMS
        from tools.ds_to_gba.sinnoh_postgame_m24 import TEAMS as sinnoh
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            from gba_m5_verify import linked_trainer_count, trainer_table_count
        finally:
            sys.path.pop(0)
        header = (GBA / "include/horizon_gba_trainer_ids.h").read_text()
        ids = dict(re.findall(r"^#define (TRAINER_\w+) (\d+)$", header, re.M))
        world = {"johto_parity": {"actors": [{"id": int(ids["TRAINER_HORIZON_M14_JOHTO_LAST"])}]}}
        self.assertEqual(trainer_table_count(world), linked_trainer_count({}))
        trainers = [{"id": int(ids[symbol])} for symbol in TEAMS]
        self.assertEqual([row["id"] for row in trainers], list(range(3152, 3156)))
        world["m23"] = {"trainers": trainers}
        self.assertEqual(trainer_table_count(world), linked_trainer_count({"HorizonM23_Silver": 1}))
        world["m24"] = {"trainers": [{"id": int(ids[symbol])} for symbol in sinnoh]}
        self.assertEqual(trainer_table_count(world), 3166)
        self.assertEqual(trainer_table_count(world), linked_trainer_count({"HorizonM23_Silver": 1, "HorizonM24_Barry": 1}))

    def test_partner_pic_and_optional_native_control_fixtures(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "partner.party"
            path.write_text("=== PARTNER_HORIZON_BARRY ===\nName: BARRY\nClass: Cooltrainer\nPic: Brendan\n")
            stadium.install_regional_portraits(path, stadium.PARTNER_PORTRAITS)
            self.assertIn("Class: Rival\nPic: Horizon Barry", path.read_text())
            with self.assertRaisesRegex(ValueError, "TRAINER_SILVER"):
                stadium.install_regional_portraits(path, {"TRAINER_SILVER": "Horizon Silver"})
            stadium.install_regional_portraits(path, {"TRAINER_SILVER": "Horizon Silver"}, optional=("TRAINER_SILVER",))

    def test_overworld_overrides_match_only_the_named_actor(self):
        expected = stadium.REGIONAL_OBJECT_GRAPHICS
        self.assertEqual(len(expected), 100)
        for map_name, _ in expected:
            self.assertTrue(map_name.endswith("_Frlg") or map_name.startswith(("Johto_", "Sinnoh_")), map_name)
        self.assertEqual(sum(name.startswith("Sinnoh_") for name, _ in expected), 61)
        self.assertEqual(sum(name.startswith("Johto_") for name, _ in expected), 26)
        self.assertEqual(sum(gfx == "OBJ_EVENT_GFX_HORIZON_BARRY" for gfx in expected.values()), 11)
        self.assertEqual(sum(gfx == "OBJ_EVENT_GFX_HORIZON_CYNTHIA" for gfx in expected.values()), 8)
        self.assertEqual(sum(gfx == "OBJ_EVENT_GFX_HORIZON_SILVER" for gfx in expected.values()), 2)
        self.assertEqual(sum(gfx == "OBJ_EVENT_GFX_HORIZON_ROWAN" for gfx in expected.values()), 4)
        for key, gfx in {
            ("PewterCity_Gym_Frlg", "HorizonKanto_Brock"): "BROCK",
            ("FuchsiaCity_Gym_Frlg", "HorizonKanto_Janine"): "HORIZON_JANINE",
            ("MtMoon_B2F_Frlg", "HorizonKanto_MoonRocket"): "HORIZON_PROTON",
            ("Johto_RadioTower_ObservationDeck", "HorizonM4_Archer"): "HORIZON_ARCHER",
            ("Johto_OlivineLighthouse_6F", "HorizonM4_Amphy"): "HORIZON_JASMINE",
            ("Johto_IndigoPlateau_KogaRoom", "HorizonM4_Koga"): "KOGA",
            ("Sinnoh_LAKE_ACUITY_LOW_WATER", "HorizonSinnoh_AcuityWitness"): "HORIZON_JUPITER",
            ("Sinnoh_SPEAR_PILLAR", "HorizonSinnoh_SpearTag"): "HORIZON_MARS",
            ("Sinnoh_IRON_ISLAND", "HorizonSinnoh_GiftStrength"): "HORIZON_RILEY",
            ("Sinnoh_VEILSTONE_CITY_GALACTIC_WAREHOUSE", "HorizonSinnoh_StorageKey"): "HORIZON_LOOKER",
            ("Sinnoh_GALACTIC_HQ_HALL", "HorizonSinnoh_Assembly"): "HORIZON_LOOKER",
        }.items():
            self.assertEqual(expected[key], "OBJ_EVENT_GFX_" + gfx)
        covered = set(expected.values()) | {"OBJ_EVENT_GFX_HORIZON_GALACTIC_GRUNT_F"}
        covered.update("OBJ_EVENT_GFX_HORIZON_" + slug.upper() for slug in stadium.STORY_SPRITES)
        self.assertTrue({"OBJ_EVENT_GFX_HORIZON_" + slug.upper()
                         for slug in stadium.HEARTGOLD_OVERWORLD | stadium.PLATINUM_OVERWORLD} <= covered)
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            maps = {}
            staged = {}
            for (name, script), gfx in expected.items():
                path = tree / "data/maps" / name / "map.json"
                path.parent.mkdir(parents=True, exist_ok=True)
                actor = dict(script=script, graphics_id="OBJ_EVENT_GFX_WOMAN_1", x=10, y=8, flag="0")
                other = dict(actor, script="0x0", x=6)
                staged.setdefault(path, dict(id=name, object_events=[other]))["object_events"].append(actor)
                maps.setdefault(path, dict(id=name, object_events=[other]))["object_events"].append(dict(actor, graphics_id=gfx))
            for path, data in staged.items():
                path.write_text(json.dumps(data))

            with patch.object(stadium, "install_spear_pillar_companions"):
                actors, _ = stadium.install_regional_object_graphics(tree)
            self.assertEqual(len(actors), len(expected))
            for path, data in maps.items():
                self.assertEqual(json.loads(path.read_text()), data, path.parent.name)

    def test_overworld_palette_tags_skip_numeric_and_symbolic_reservations(self):
        header = """
#define OBJ_EVENT_PAL_TAG_BALL_STRANGE 0x116A
#define OBJ_EVENT_PAL_TAG_RESERVED 0x116B
#define OBJ_EVENT_PAL_TAG_WHITE (OBJ_EVENT_PAL_TAG_NONE - 1)
#define OBJ_EVENT_PAL_TAG_NONE 0x11FF
"""
        self.assertEqual(stadium.overworld_palette_tags(header, ("a", "b")), {"a": 0x116C, "b": 0x116D})
        self.assertEqual(max(stadium.overworld_palette_tags(header, tuple(range(146))).values()), 0x11FD)
        with self.assertRaisesRegex(ValueError, "exhausted or duplicated"):
            stadium.overworld_palette_tags(header, tuple(range(147)))
        with self.assertRaisesRegex(ValueError, "exhausted or duplicated"):
            stadium.overworld_palette_tags(header, ("a", "a"))


class M5PortraitDecodeTests(unittest.TestCase):
    def test_unscan_known_vector_and_invalid_length(self):
        decoded = stadium.unscan_dp(bytes(6398) + b"\x34\x12")
        self.assertEqual(decoded[-8:].hex(), "5947be3a97f80000")
        self.assertEqual(len(decoded), 6400)
        for length in (0, 3200, 6399, 6401):
            with self.assertRaisesRegex(ValueError, "3200 u16"):
                stadium.unscan_dp(bytes(length))

    def test_nitro_bounds_are_checked(self):
        def block(payload):
            return b"RGCN\xff\xfe\x00\x01" + struct.pack("<IHH4sI", 24 + len(payload), 16, 1, b"RAHC", 8 + len(payload)) + payload
        data = block(b"pixels")
        self.assertEqual(stadium.nitro_block(data, b"RGCN", b"RAHC"), b"pixels")
        for broken in (data[:-1], data + b"x", b"bad!" + data[4:], data[:20] + bytes(4) + data[24:]):
            with self.assertRaises(ValueError):
                stadium.nitro_block(broken, b"RGCN", b"RAHC")


@unittest.skipIf(Image is None, "Pillow is not installed")
class M5PortraitConversionTests(unittest.TestCase):
    def test_platinum_overworld_export_keeps_frame_order_palette_and_feet(self):
        source = Image.new("P", (32, 512))
        source.putpalette([i for i in range(48)])
        for i in range(16):
            source.paste(i % 15 + 1, (5, i * 32 + 3, 26, i * 32 + 30))
        field, bounds = stadium.overworld_sheet(source)
        self.assertEqual(field.size, (144, 32))
        self.assertEqual(field.info["transparency"], 0)
        self.assertEqual(field.getpalette()[:48], source.getpalette()[:48])
        self.assertEqual(bounds, [(5, 3, 26, 30)] * 9)
        self.assertEqual([field.getpixel((16 * i + 8, 31)) for i in range(9)], [5, 1, 9, 6, 8, 2, 4, 10, 12])
        self.assertEqual(len(stadium.gba_pixels(field, 16)), 9 * 256)
        self.assertEqual(field.getpixel((0, 4)), 0)

    def test_heartgold_texture_dictionary_reorders_numbered_frames_and_preserves_4bpp(self):
        def dictionary(entries, stride):
            names = b"".join(name.encode().ljust(16, b"\0") for name, _ in entries)
            table = struct.pack("<HH", stride, 4 + stride * len(entries)) + b"".join(entry for _, entry in entries) + names
            return struct.pack("<BBHHH", 0, len(entries), 8 + len(table), 8, 8) + table

        textures = dictionary(sorted((f"test.{i}", struct.pack("<II", 0x2D200000 | ((i - 1) * 64), 0x80010020))
                                     for i in range(1, 17)), 8)
        palette = dictionary([("test", bytes(4))], 4)
        tex = bytearray(60)
        tex += textures + palette
        pixels = [bytes(32 * 2) + bytes([i % 15 + 1 | (i % 15 + 1) << 4]) * 416 + bytes(32)
                  for i in range(16)]
        struct.pack_into("<HH", tex, 12, 16 * 64, 60)
        struct.pack_into("<I", tex, 20, len(tex))
        struct.pack_into("<H", tex, 48, 4)
        struct.pack_into("<II", tex, 52, 60 + len(textures), len(tex) + 8192)
        tex += b"".join(pixels) + struct.pack("<16H", 0, 0x7C1F, *([0] * 14))
        struct.pack_into("<4sI", tex, 0, b"TEX0", len(tex))
        data = b"BTX0\xff\xfe\x01\x00" + struct.pack("<IHHI", 20 + len(tex), 16, 1, 20) + tex

        decoded = stadium.decode_heartgold_overworld(data)
        self.assertEqual(decoded.getpalette()[3:6], [255, 0, 255])
        self.assertEqual([decoded.getpixel((0, i * 32 + 4)) for i in range(16)], [*range(1, 16), 1])
        field, _ = stadium.overworld_sheet(decoded)
        self.assertEqual([field.getpixel((16 * i, 31)) for i in range(9)], [5, 1, 9, 6, 8, 2, 4, 10, 12])
        with self.assertRaises(ValueError):
            stadium.decode_heartgold_overworld(data[:-1])

    def test_two_argument_conversion_reads_locked_git_archive_and_cleans_snapshot(self):
        lock = json.loads((ROOT / "config/gba-engine.lock.json").read_text())
        upstream, _ = gba_build.private_paths(ROOT, lock["base_engine"])
        payload = b"locked HeartGold NARC, not mutable checkout bytes"
        snapshots = []

        def archive(command, *, cwd, stdout, check):
            self.assertEqual(command, ["git", "--no-optional-locks", "archive", lock["donors"]["johto"]["commit"],
                                       "--", *stadium.HEARTGOLD_DONOR_PATHS])
            self.assertEqual(cwd, upstream.parent / "pokeheartgold")
            with tarfile.open(fileobj=stdout, mode="w") as bundle:
                member = tarfile.TarInfo(stadium.HEARTGOLD_DONOR_PATHS[0])
                member.size = len(payload)
                bundle.addfile(member, io.BytesIO(payload))

        def inspect(tree, platinum, heartgold):
            snapshots.append(heartgold)
            self.assertEqual((heartgold / stadium.HEARTGOLD_DONOR_PATHS[0]).read_bytes(), payload)
            raise RuntimeError("stop after locked snapshot inspection")

        with patch.object(stadium, "subprocess") as donor_git, \
             patch.object(stadium, "install_cynthia", return_value={}), \
             patch.object(stadium, "install_front_portraits", side_effect=inspect):
            donor_git.run.side_effect = archive
            with self.assertRaisesRegex(RuntimeError, "locked snapshot inspection"):
                stadium.convert(Path("unused"), Path("unused"))
        self.assertEqual(len(snapshots), 1)
        self.assertFalse(snapshots[0].exists())

    def test_linked_worktree_uses_main_checkout_donor_with_separate_work_root(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            main = root / "main"
            linked = root / "linked"
            config = linked / "config/gba-engine.lock.json"
            config.parent.mkdir(parents=True)
            config.write_bytes((ROOT / "config/gba-engine.lock.json").read_bytes())
            donor = main / ".local/pokeheartgold"
            donor.mkdir(parents=True)

            with patch.object(stadium, "__file__", str(linked / "tools/ds_to_gba/world_championship_m5.py")), \
                 patch.dict(os.environ, HORIZON_GBA_WORK_ROOT=str(root / "build")), \
                 patch.object(gba_build, "git", return_value=str(main / ".git")) as common_git, \
                 patch.object(stadium, "subprocess") as donor_git:
                donor_git.run.side_effect = RuntimeError("stop at donor archive")
                with self.assertRaisesRegex(RuntimeError, "stop at donor archive"):
                    stadium.convert(Path("unused"), Path("unused"))

            common_git.assert_called_once_with(linked, "rev-parse", "--path-format=absolute", "--git-common-dir")
            self.assertEqual(donor_git.run.call_args.kwargs["cwd"], donor)

    def test_barry_back_preserves_common_canvas_palette_and_all_throw_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            for path in ("res/trainers/classes/rival", "graphics/trainers/back_pics", "graphics/trainers/palettes",
                         "src/data/graphics"):
                (tree / path).mkdir(parents=True)
            palette = [component for i in range(16) for component in (i * 8, i * 8, i * 8)]
            source = Image.new("P", (80, 647), 0)
            source.putpalette(palette)
            for i in range(8):
                source.paste(i + 1, (i * 2, i * 81 + 8, 80 - i, i * 81 + 80))
                if i < 7:
                    source.paste(255, (0, i * 81 + 80, 80, i * 81 + 81))
            source.save(tree / stadium.BARRY_BACK_PATH)
            trainers = tree / "src/data/graphics/trainers.h"
            trainers.write_text("const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] =\n{\n"
                                ".frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_HorizonBarry, gTrainerPalette_HorizonBarry),\n")
            report = stadium.install_barry_back(tree, tree)
            self.assertEqual(report["source_frames"], [0, 1, 2, 3, 5])
            with Image.open(tree / report["png"]) as result:
                self.assertEqual((result.mode, result.size), ("P", (64, 320)))
                self.assertEqual(result.getpalette()[:48], palette)
                self.assertEqual(len(stadium.gba_pixels(result, 64)), 5 * 2048)
                for i, index in enumerate(report["source_frames"]):
                    frame = result.crop((0, i * 64, 64, i * 64 + 64))
                    expected = source.crop((0, index * 81, 80, index * 81 + 80)).resize((64, 64), Image.Resampling.NEAREST)
                    self.assertEqual(frame.tobytes(), expected.tobytes())
                    self.assertEqual(sha256(stadium.gba_pixels(frame, 64)).hexdigest(), report["frame_sha256"][i])
            self.assertIn(".backPic = TRAINER_BACK_PIC(4, gTrainerBackPic_HorizonBarry, gTrainerBackPicPalette_HorizonBarry, sBackAnims_Kanto)",
                          trainers.read_text())

    def test_heartgold_narc_bitmap_is_unscanned_as_scanlines(self):
        def nitro(signature, tag, body):
            return signature + b"\xff\xfe\x00\x01" + struct.pack("<IHH4sI", 24 + len(body), 16, 1, tag, 8 + len(body)) + body
        # A two-pose 160x80 scan with deliberately different left/right poses.
        raw = bytearray(6400)
        raw[8 * 80 + 3] = 0x21  # left pose (6,8), (7,8)
        raw[8 * 80 + 43] = 0x43  # right pose, must never leak into output
        words = list(struct.unpack("<3200H", raw))
        seed = 0x1234
        for i in range(3199, -1, -1):
            words[i] ^= seed & 0xFFFF
            seed = (seed * 1103515245 + 24691) & 0xFFFFFFFF
        char = nitro(b"RGCN", b"RAHC", struct.pack("<HHIIIII", 10, 20, 3, 0, 1, 6400, 24) + struct.pack("<3200H", *words))
        palette = nitro(b"RLCN", b"TTLP", struct.pack("<IIII16H", 3, 0, 32, 16, *range(16)))
        members = (b"unused OAM atlas", palette, b"cells", b"animation", char)
        fat = struct.pack("<HH", len(members), 0)
        image = b""
        for member in members:
            fat += struct.pack("<II", len(image), len(image) + len(member))
            image += member
        chunks = b"".join(tag + struct.pack("<I", len(body) + 8) + body
                          for tag, body in ((b"BTAF", fat), (b"BTNF", b""), (b"GMIF", image)))
        narc = b"NARC\xfe\xff\x00\x01" + struct.pack("<IHH", len(chunks) + 16, 16, 3) + chunks
        decoded = stadium.decode_heartgold_portrait(stadium.narc_members(narc), 0)
        self.assertEqual(decoded.size, (80, 80))
        self.assertEqual(stadium.pixel_bounds(decoded), (6, 8, 8, 9))
        self.assertEqual((decoded.getpixel((6, 8)), decoded.getpixel((7, 8))), (1, 2))
        self.assertEqual(decoded.getpalette()[:9], [0, 0, 0, 8, 0, 0, 16, 0, 0])
        with self.assertRaises(ValueError):
            stadium.decode_heartgold_portrait(members, 1)

    def test_platinum_crop_fit_palette_and_native_tiles(self):
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            for path in ("graphics/trainers/front_pics", "graphics/trainers/palettes"):
                (tree / path).mkdir(parents=True)
            palette = [component for i in range(16) for component in (i * 8, i * 8, i * 8)]
            sheet = Image.new("P", (80, 161), 0)
            sheet.putpalette(palette)
            sheet.paste(255, (0, 80, 80, 81))
            sheet.paste(2, (18, 0, 69, 80))
            frame = sheet.crop((0, 0, 80, 80))
            report = stadium.convert_front_portrait(tree, frame, "test")
            with Image.open(tree / report["png"]) as result:
                self.assertEqual((result.mode, result.size, result.info["transparency"]), ("P", (64, 64), 0))
                self.assertEqual(result.getpalette()[:48], palette)
                self.assertEqual(stadium.pixel_bounds(result), (11, 0, 52, 64))
                self.assertEqual(sha256(stadium.gba_pixels(result, 64)).hexdigest(), report["pixels_sha256"])
                self.assertEqual(len(stadium.gba_pixels(result, 64)), 2048)
            self.assertEqual((tree / report["png"]).read_bytes()[24], 4)
            colors = (tree / report["palette"]).read_text().splitlines()[3:]
            self.assertEqual(colors, [f"{i * 8} {i * 8} {i * 8}" for i in range(16)])
            for invalid in (Image.new("P", (80, 80)), sheet, frame.convert("RGB")):
                with self.assertRaises(ValueError):
                    stadium.convert_front_portrait(tree, invalid, "bad")


@unittest.skipIf(Image is None, "Pillow is not installed")
class M5CynthiaSpriteTests(unittest.TestCase):
    def test_indexed_conversion_preserves_silhouette_directions_and_feet(self):
        # Synthetic pixels exercise the adapter without storing retail artwork.
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            palette = [component for i in range(16) for component in (i * 8, i * 8, i * 8)]
            for path, size in zip(stadium.CYNTHIA_DONOR_PATHS, ((160, 80), (32, 512)), strict=True):
                source = Image.new("P", size, 0)
                source.putpalette(palette)
                if size[0] == 160:
                    source.paste(1, (18, 0, 69, 80))
                else:
                    for i in range(16):
                        left, right = (9, 25) if 8 <= i < 12 else (7, 23)
                        source.paste(i % 15 + 1, (left, i * 32 + 6, right, i * 32 + 30))
                target = tree / path
                target.parent.mkdir(parents=True, exist_ok=True)
                source.save(target, bits=4, transparency=0)
            for path in ("graphics/trainers/front_pics", "graphics/trainers/palettes",
                         "graphics/object_events/pics/people", "graphics/object_events/palettes"):
                (tree / path).mkdir(parents=True, exist_ok=True)
            report = stadium.convert_cynthia_sprites(tree, tree)
            self.assertEqual(report["battle"]["source_bounds"], [18, 0, 69, 80])
            self.assertEqual(report["battle"]["fitted_size"], [41, 64])
            for kind, size in (("battle", (64, 64)), ("overworld", (144, 32))):
                path = tree / report[kind]["png"]
                self.assertEqual(path.read_bytes()[24], 4)  # PNG IHDR bit depth.
                with Image.open(path) as output:
                    self.assertEqual((output.mode, output.size, output.info["transparency"]), ("P", size, 0))
                    self.assertEqual(output.getpalette()[:48], palette)
                    if kind == "overworld":
                        for frame, index in enumerate((4, 0, 8, 5, 7, 1, 3, 9, 11)):
                            crop = output.crop((frame * 16, 0, (frame + 1) * 16, 32))
                            self.assertEqual(stadium.pixel_bounds(crop)[3], 32)
                            self.assertEqual(crop.getpixel((8, 31)), index % 15 + 1)
                        # The second packed frame must follow all 256 bytes of frame 0.
                        packed = stadium.gba_pixels(output, 16)
                        self.assertEqual(len(packed), 9 * 256)
                        self.assertEqual(packed[256 + 24 * 8:256 + 24 * 8 + 4], b"\x00\x11\x11\x11")


class Team(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint8), ("dex", ctypes.c_uint16 * 6)]


class Roster(ctypes.Structure):
    _fields_ = [
        ("archetype", ctypes.c_uint16), ("role", ctypes.c_uint8), ("region", ctypes.c_uint8),
        ("badge", ctypes.c_uint8), ("ace_roost", ctypes.c_uint8), ("teams", Team * 5),
    ]


class M5TrainerDataTests(unittest.TestCase):
    def setUp(self):
        self.world, self.hoenn = gba_gen_m5.read_data(ROOT)

    def test_regional_league_sets_cover_every_scaled_roster(self):
        league = gba_gen_m5.league_rosters(gba_gen_m5.campaign_rosters(), self.hoenn)
        self.assertEqual(len(league), 16)
        weak = {"POISON_STING", "MEGA_DRAIN", "ASTONISH", "GROWL", "SWEET_SCENT"}
        for name, trainer in league.items():
            rows = {r["dex"]: r for r in trainer["league_sets"]}
            self.assertEqual(set(rows), set(itertools.chain(*trainer["teams"][2:])), name)
            for dex, row in rows.items():
                moves = {gba_gen_m5.constant_name(m) for m in row["moves"]}
                self.assertEqual(len(moves), 4, (name, dex))
                self.assertFalse(weak & moves, (name, dex))
                self.assertNotEqual(row["item"].upper(), "NONE", (name, dex))

    def test_regional_league_sets_reject_missing_duplicate_or_unarmed_entries(self):
        for error in ("missing", "duplicate", "item", "moves"):
            campaign = gba_gen_m5.campaign_rosters()
            sets = next(t for t in campaign["trainers"] if t["name"] == "Red")["league_sets"]
            if error == "missing":
                sets.pop()
            elif error == "duplicate":
                sets.append(sets[0])
            elif error == "item":
                sets[0]["item"] = "None"
            else:
                sets[0]["moves"][1] = sets[0]["moves"][0]
            with self.subTest(error=error), self.assertRaises(ValueError):
                gba_gen_m5.league_rosters(campaign, self.hoenn)

    def test_title_defense_changes_tactics_only_for_the_last_two_rounds(self):
        trainers = {t["name"]: t for t in self.world["trainers"] if "defense_sets" in t}
        self.assertEqual(set(trainers), {"Cynthia", "Red"})
        for name, trainer in trainers.items():
            original = {m["dex"]: m for m in trainer["team"]}
            variants = trainer["defense_sets"]
            self.assertGreaterEqual(len(variants), 3)
            for row in variants:
                self.assertNotEqual(row["moves"], original[row["dex"]]["moves"], name)
            for error in ({"dex": 493}, {"item": "None"}, {"moves": ["Growl"] * 4}):
                with self.subTest(name=name, error=error), patch.dict(variants[0], error):
                    with self.assertRaises(ValueError):
                        gba_gen_m5.validate(self.world, self.hoenn)

    def test_m162_campaign_keeps_frozen_bindings_and_all_five_ace_tiers(self):
        original = json.loads((ROOT / "content/rules/trainers.json").read_text())
        campaign = gba_gen_m5.campaign_rosters()
        for region in ("trainers", "sinnoh_trainers"):
            for old, new in zip(original[region], campaign[region], strict=True):
                self.assertEqual(old | {"teams": new["teams"]}, new)
                self.assertEqual(len(new["teams"]), 5)
        rows = {r.get("encounter", r["name"]): r["teams"] for key in ("trainers", "sinnoh_trainers")
                for r in campaign[key]}
        rows.update({r["name"]: r["teams"] for r in self.hoenn["trainers"]})
        for name, allowed in {
            "Falkner": {17, 18}, "Morty": {94}, "Chuck": {62}, "Jasmine": {208}, "Pryce": {221, 473},
            "Clair": {230}, "Misty": {121}, "Surge": {26}, "Erika": {45}, "Sabrina": {65}, "Blaine": {59, 126},
            "Blue": {18, 65, 112, 59}, "Wattson": {82, 310}, "Archer": {229}, "Lance": {149}, "Koga": {169},
            "Bruno": {68}, "Red": {25}, "BERTHA": {464}, "FLINT": {467}, "LUCIAN": {475}, "CYNTHIA": {445},
        }.items():
            for team in rows[name]:
                with self.subTest(name=name, team=team):
                    self.assertIn(team[-1], allowed)
                    self.assertEqual(len(team), len(set(team)))
                    if name in ("Blue", "Blaine"):
                        self.assertNotIn(58, team)
        self.assertEqual(rows["Red"], [[131, 143, 3, 6, 9, 25]] * 5)
        self.assertEqual(rows["CYRUS_DISTORTION"], [[229, 430, 130, 169, 461]] * 5)
        for name, partner in (("BERTHA", 450), ("FLINT", 392), ("LUCIAN", 437)):
            for team in rows[name]:
                self.assertIn(partner, team[:-1])

    def test_generator_checks_committed_header_and_is_deterministic(self):
        subprocess.run([sys.executable, "tools/gba_gen_m5.py", "--check"], cwd=ROOT, check=True)
        expected = gba_gen_m5.render(self.world, self.hoenn)
        for data in (self.world, self.hoenn):
            data["trainers"].reverse()
        gba_gen_m5.validate(self.world, self.hoenn)
        self.assertEqual(gba_gen_m5.render(self.world, self.hoenn), expected)

    def test_generator_rejects_malformed_world_parties(self):
        cases = [
            ("dex", 0), ("dex", 494), ("dex", True), ("level_offset", 11), ("level_offset", 9),
            ("evs", [253, 0, 0, 0, 0, 0]), ("evs", [252, 252, 7, 0, 0, 0]),
            ("ivs", [32, 31, 31, 31, 31, 31]), ("ivs", [31] * 5),
            ("moves", ["Roost"] * 4), ("moves", ["Roost"] * 3),
            ("item", "Leftovers\nLevel: 100"),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                world = copy.deepcopy(self.world)
                world["trainers"][0]["team"][0][key] = value
                with self.assertRaises(ValueError):
                    gba_gen_m5.validate(world, self.hoenn)
        for key, value in (("trainer_id", 2928), ("round", 2), ("bag_items", ["Full Restore"])):
            world = copy.deepcopy(self.world)
            world["trainers"][0][key] = value
            with self.assertRaises(ValueError):
                gba_gen_m5.validate(world, self.hoenn)

    def test_generator_rejects_invalid_hoenn_tiers_and_singles_doubles_roster(self):
        for bad_team in ([337], [337, 494], []):
            with self.subTest(team=bad_team):
                hoenn = copy.deepcopy(self.hoenn)
                hoenn["trainers"][6]["teams"][0] = bad_team
                with self.assertRaisesRegex(ValueError, "Tate & Liza"):
                    gba_gen_m5.validate(self.world, hoenn)
        self.hoenn["tier_badges"][1] = 5
        with self.assertRaisesRegex(ValueError, "thresholds"):
            gba_gen_m5.validate(self.world, self.hoenn)

    def test_generator_rejects_items_moves_and_abilities_outside_world_pool(self):
        mon = self.world["trainers"][0]["team"][0]
        cases = [
            ("item", "Heavy Duty Boots", "held item"),
            ("ability", "Weak Armor", "ability"),
            ("moves", ["Judgment", *mon["moves"][1:]], "move"),
            ("moves", ["Body Press", *mon["moves"][1:]], "move"),
        ]
        for key, value, message in cases:
            with self.subTest(value=value):
                world = copy.deepcopy(self.world)
                world["trainers"][0]["team"][0][key] = value
                with self.assertRaisesRegex(ValueError, message):
                    gba_gen_m5.validate(world, self.hoenn)

    def test_generator_rejects_legendary_hoenn_gym_members(self):
        for dex in (377, 489):
            with self.subTest(dex=dex):
                hoenn = copy.deepcopy(self.hoenn)
                hoenn["trainers"][0]["teams"][-1][3] = dex
                with self.assertRaisesRegex(ValueError, "Roxanne: legendary or mythical species"):
                    gba_gen_m5.validate(self.world, hoenn)

    def test_engine_validator_rejects_blastoise_aura_sphere_from_later_games(self):
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            constants = tree / "include/constants"
            constants.mkdir(parents=True)
            (constants / "species.h").write_text("    SPECIES_BLASTOISE = 9,\n")
            (constants / "items.h").write_text("    ITEM_LEFTOVERS = 1,\n")
            (constants / "abilities.h").write_text("    ABILITY_TORRENT = 1,\n    ABILITIES_COUNT_GEN4,\n")
            (constants / "moves.h").write_text(
                "    MOVE_SURF = 57,\n    MOVE_AURA_SPHERE = 396,\n    MOVES_COUNT_GEN4,\n")
            pokemon = tree / "src/data/pokemon"
            (pokemon / "species_info").mkdir(parents=True)
            (pokemon / "species_info/gen_1_families.h").write_text(
                "    [SPECIES_BLASTOISE] =\n    {\n"
                "        .abilities = { ABILITY_TORRENT, ABILITY_NONE },\n    },\n")
            snapshots = tree / "tools/learnset_helpers/porymoves_files"
            snapshots.mkdir(parents=True)
            for game in (*gba_gen_m5.GEN4_LEARNSET_GAMES, "xy"):
                methods = dict(LevelMoves=[], PreEvoMoves=[], EggMoves=[], TutorMoves=[], TMMoves=["MOVE_SURF"])
                if game == "xy":
                    methods["EggMoves"].append("MOVE_AURA_SPHERE")
                (snapshots / f"{game}.json").write_text(json.dumps({"BLASTOISE": methods}))
            (pokemon / "all_learnables.json").write_text('{"BLASTOISE": ["MOVE_SURF", "MOVE_AURA_SPHERE"]}')

            blastoise = dict(dex=9, item="Leftovers", ability="Torrent", moves=["Surf"])
            world = {"trainers": [{"name": "Blue", "team": [blastoise]}]}
            self.assertEqual(gba_gen_m5.validate_engine_parties(tree, world), {9: "SPECIES_BLASTOISE"})
            blastoise["moves"].append("Aura Sphere")
            with self.assertRaisesRegex(ValueError, r"BLASTOISE cannot learn MOVE_AURA_SPHERE by Gen IV"):
                gba_gen_m5.validate_engine_parties(tree, world)

    def test_overlay_is_selected_only_for_m5(self):
        def overlay(profile, command):
            return {str(path) for path in gba_build.build_inputs(ROOT, argparse.Namespace(
                profile=profile, command=command))}

        release_files = {
            "include/horizon_gba_m5.h", "include/horizon_gba_m5_data.h", "src/horizon/horizon_gba_m5.c",
            "include/horizon_gba_intro.h", "src/horizon/horizon_gba_intro.c",
        }
        test_file = "test/horizon/test_horizon_m5_world.c"
        self.assertEqual(overlay("m5", "build") - overlay("m4", "build"), release_files)
        self.assertEqual(overlay("m5", "test") - overlay("m4", "test"), release_files | {test_file})
        for profile in ("m2a", "m2b", "m3", "m4"):
            self.assertTrue(overlay(profile, "test").isdisjoint(release_files | {test_file}))


class M5WorldEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = Path(cls.enterClassContext(tempfile.TemporaryDirectory()))
        bridge = workspace / "save_bridge.c"
        bridge.write_text('#include "horizon_gba_save.c"\nu8 *TestSaveBytes(void) { return sHostSave; }\n')
        library = workspace / "m5.so"
        subprocess.run(
            [os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC",
             "-shared", "-DHORIZON_HOST_TEST", "-DHORIZON_M5_WORLD", "-I", GBA, "-I", GBA / "include",
             bridge, GBA / "horizon_gba_world.c", GBA / "horizon_gba_rules.c", GBA / "horizon_gba_m5.c",
             "-o", library], check=True,
        )
        cls.engine = ctypes.CDLL(str(library))
        cls.engine.TestSaveBytes.restype = ctypes.POINTER(ctypes.c_ubyte * 1024)
        cls.engine.HorizonM5_GetHoennRoster.restype = ctypes.POINTER(Roster)
        cls.engine.HorizonM5_GetHoennRoster.argtypes = [ctypes.c_uint16]
        for name in (
            "HorizonM5_BeginBracket", "HorizonM5_CanEnterChampionship", "HorizonM5_CompleteChampionship",
            "HorizonM5_GetMissingQualificationMask", "HorizonM5_GetTitleCount", "HorizonM5_HasAllQualifications",
            "HorizonM5_HasClaimedFirstReward", "HorizonM5_IsWorldChampion", "HorizonM5_MarkFirstRewardClaimed",
            "HorizonM5_RecordRoundWin", "HorizonM5_WorldTrainerLevel", "HorizonRules_TrainerTier",
            "HorizonSave_GetQualificationCount", "HorizonSave_GetQualificationMask", "HorizonSave_GetFlag",
            "HorizonSave_GrantBadge", "HorizonSave_GrantQualification", "HorizonSave_HasBadge", "HorizonSave_SetFlag",
        ):
            getattr(cls.engine, name).restype = ctypes.c_uint8
        cls.engine.HorizonM5_CurrentOpponent.restype = ctypes.c_uint16
        cls.engine.HorizonM5_GetBracketState.restype = ctypes.c_uint16

    def setUp(self):
        self.engine.HorizonSave_InitNewGame(1)
        self.engine.HorizonM5_AbortOrLoseBracket()

    def grant_qualifications(self):
        for qualification in range(3):
            self.assertEqual(self.engine.HorizonSave_GrantQualification(qualification), 1)

    def finish_rounds(self, opponents):
        for state, opponent in enumerate(opponents, 1):
            self.assertEqual(self.engine.HorizonM5_GetBracketState(), state)
            self.assertEqual(self.engine.HorizonM5_CurrentOpponent(), opponent)
            self.assertFalse(self.engine.HorizonM5_RecordRoundWin(0))
            self.assertTrue(self.engine.HorizonM5_RecordRoundWin(opponent))
            self.assertFalse(self.engine.HorizonM5_RecordRoundWin(opponent))
        self.assertEqual(self.engine.HorizonM5_GetBracketState(), 5)
        self.assertEqual(self.engine.HorizonM5_CurrentOpponent(), 0)

    def test_all_qualification_orders_and_target_unlock(self):
        for order in itertools.permutations(range(3)):
            self.engine.HorizonSave_InitNewGame(1)
            mask = 0
            for count, qualification in enumerate(order):
                with self.subTest(order=order, count=count):
                    self.assertEqual(self.engine.HorizonM5_GetMissingQualificationMask(), 7 ^ mask)
                    self.assertFalse(self.engine.HorizonM5_HasAllQualifications())
                    self.assertFalse(self.engine.HorizonM5_CanEnterChampionship())
                    self.assertFalse(self.engine.HorizonM5_BeginBracket(2))
                    self.assertNotEqual(self.engine.HorizonRules_Target(24, count), 78)
                    self.assertTrue(self.engine.HorizonSave_GrantQualification(qualification))
                    mask |= 1 << qualification
            self.assertEqual(self.engine.HorizonM5_GetMissingQualificationMask(), 0)
            self.assertTrue(self.engine.HorizonM5_CanEnterChampionship())
            self.assertEqual(self.engine.HorizonRules_Target(24, self.engine.HorizonSave_GetQualificationCount()), 78)

    def test_exact_world_levels_at_every_badge_count(self):
        world, _ = gba_gen_m5.read_data(ROOT)
        for badges in range(33):
            if badges:
                region, badge = divmod(badges - 1, 8)
                self.engine.HorizonSave_GrantBadge(region, badge)
            for trainer in world["trainers"]:
                for slot, mon in enumerate(trainer["team"]):
                    level = self.engine.HorizonM5_WorldTrainerLevel(trainer["trainer_id"], slot, 6)
                    self.assertEqual(level, 90 - mon["level_offset"])
                    self.assertTrue(80 <= level <= 90)
        self.assertEqual(self.engine.HorizonM5_WorldTrainerLevel(2926, 0, 6), 0)
        self.assertEqual(self.engine.HorizonM5_WorldTrainerLevel(2927, 6, 6), 0)

    def test_hoenn_rosters_match_the_authored_teams_at_all_badge_counts(self):
        _, hoenn = gba_gen_m5.read_data(ROOT)
        for trainer in hoenn["trainers"]:
            roster = self.engine.HorizonM5_GetHoennRoster(trainer["trainer_id"]).contents
            self.assertEqual(roster.region, 2)
            self.assertEqual(roster.badge, trainer["badge"])
            for badges in range(33):
                tier = self.engine.HorizonRules_TrainerTier(badges)
                self.assertEqual(tier, sum(badges >= threshold for threshold in hoenn["tier_badges"]) - 1)
                team = roster.teams[tier]
                self.assertEqual(list(team.dex[:team.size]), trainer["teams"][tier])
        self.assertFalse(self.engine.HorizonM5_GetHoennRoster(2927))

    def test_all_hoenn_gym_rematches_use_their_leaders_five_tiers(self):
        _, hoenn = gba_gen_m5.read_data(ROOT)
        gyms = [trainer for trainer in hoenn["trainers"] if trainer["role"] == "gym"]
        for trainer_id in range(770, 802):
            with self.subTest(trainer_id=trainer_id):
                gym = gyms[(trainer_id - 770) // 4]
                roster = self.engine.HorizonM5_GetHoennRoster(trainer_id).contents
                self.assertEqual((roster.archetype, roster.region, roster.badge),
                                 (gym["trainer_id"], 2, gym["badge"]))
                for tier, team in enumerate(roster.teams):
                    self.assertEqual(list(team.dex[:team.size]), gym["teams"][tier])
                    if gym["name"] == "Tate & Liza":
                        self.assertGreaterEqual(team.size, 2)
                self.assertEqual(roster.teams[self.engine.HorizonRules_TrainerTier(24)].size, 6)
        for trainer_id in (769, 802):
            self.assertFalse(self.engine.HorizonM5_GetHoennRoster(trainer_id))

    def test_loss_forfeit_hall_commit_and_repeat_seeds(self):
        self.grant_qualifications()
        self.assertTrue(self.engine.HorizonSave_GrantBadge(3, 0))
        self.assertFalse(self.engine.HorizonM5_BeginBracket(256))
        self.assertFalse(self.engine.HorizonM5_MarkFirstRewardClaimed())
        self.assertTrue(self.engine.HorizonM5_BeginBracket(1))
        self.assertEqual(self.engine.HorizonM5_CurrentOpponent(), CANONICAL[0])
        self.assertFalse(self.engine.HorizonM5_RecordRoundWin(ALTERNATE[0]))
        self.assertFalse(self.engine.HorizonM5_BeginBracket(0))
        self.assertFalse(self.engine.HorizonM5_CompleteChampionship())
        self.assertTrue(self.engine.HorizonM5_RecordRoundWin(CANONICAL[0]))
        self.engine.HorizonM5_AbortOrLoseBracket()
        self.assertEqual(self.engine.HorizonM5_GetTitleCount(), 0)
        self.assertEqual(self.engine.HorizonM5_GetBracketState(), 0)
        self.assertEqual(self.engine.HorizonSave_GetQualificationMask(), 7)
        self.assertTrue(self.engine.HorizonSave_HasBadge(3, 0))

        self.assertTrue(self.engine.HorizonM5_BeginBracket(2))
        self.finish_rounds(CANONICAL)
        self.assertFalse(self.engine.HorizonM5_IsWorldChampion())
        self.assertTrue(self.engine.HorizonM5_CompleteChampionship())
        self.assertTrue(self.engine.HorizonM5_IsWorldChampion())
        self.assertFalse(self.engine.HorizonM5_CompleteChampionship())
        self.assertEqual(self.engine.HorizonM5_GetTitleCount(), 1)
        self.assertTrue(self.engine.HorizonM5_MarkFirstRewardClaimed())
        self.assertFalse(self.engine.HorizonM5_MarkFirstRewardClaimed())

        self.assertTrue(self.engine.HorizonM5_BeginBracket(2))
        self.finish_rounds(ALTERNATE)
        self.engine.HorizonM5_AbortOrLoseBracket()
        self.assertFalse(self.engine.HorizonM5_CompleteChampionship())
        self.assertEqual(self.engine.HorizonM5_GetTitleCount(), 1)
        self.assertTrue(self.engine.HorizonM5_HasClaimedFirstReward())
        self.assertTrue(self.engine.HorizonM5_BeginBracket(1))
        self.finish_rounds(ALTERNATE)
        self.assertTrue(self.engine.HorizonM5_CompleteChampionship())
        self.assertEqual(self.engine.HorizonM5_GetTitleCount(), 2)
        self.assertTrue(self.engine.HorizonM5_BeginBracket(2))
        self.assertEqual(self.engine.HorizonM5_CurrentOpponent(), CANONICAL[0])

    def test_titles_saturate_and_round_trip_without_changing_hzsv_v3(self):
        self.grant_qualifications()
        self.assertTrue(self.engine.HorizonSave_SetFlag(0, 200, 1))
        self.assertTrue(self.engine.HorizonSave_SetFlag(2, 193, 1))
        for expected in range(1, 260):
            self.assertTrue(self.engine.HorizonM5_BeginBracket(2))
            self.finish_rounds(CANONICAL if expected & 1 else ALTERNATE)
            self.assertTrue(self.engine.HorizonM5_CompleteChampionship())
            self.assertEqual(self.engine.HorizonM5_GetTitleCount(), min(expected, 255))
        self.assertTrue(self.engine.HorizonM5_MarkFirstRewardClaimed())
        self.engine.HorizonSave_PrepareForCommit()
        save = self.engine.TestSaveBytes().contents
        image = bytes(save)
        self.assertEqual(struct.unpack_from("<4sHH", image), (b"HZSV", 3, 1024))
        self.assertEqual(struct.unpack_from("<H", image, 14)[0], 1)
        sealed_crc = struct.unpack_from("<I", image, 8)[0]
        self.assertEqual(sealed_crc, zlib.crc32(image[:8] + image[12:]))
        flags = 16 + 2 * 96 + 4
        self.assertEqual(image[flags + 25:flags + 27], b"\x03\xff")
        self.engine.HorizonSave_InitNewGame(1)
        self.assertFalse(self.engine.HorizonM5_IsWorldChampion())
        save[:] = image
        self.assertEqual(self.engine.HorizonSave_ValidateLoaded(), 0)
        self.assertEqual(self.engine.HorizonM5_GetTitleCount(), 255)
        self.assertTrue(self.engine.HorizonM5_IsWorldChampion())
        self.assertTrue(self.engine.HorizonM5_HasClaimedFirstReward())
        self.assertTrue(self.engine.HorizonSave_GetFlag(0, 200))
        self.assertTrue(self.engine.HorizonSave_GetFlag(2, 193))
        save[flags + 25] ^= 1
        self.assertEqual(self.engine.HorizonSave_ValidateLoaded(), -4)
