"""M5.7 visual contracts, with optional checks against two linked releases."""

import importlib.util
import json
import os
from pathlib import Path
import re
import struct
import tempfile
import unittest

from tools import gba_m56_playtest as popup
from tools.ds_to_gba import visual_cohesion_m5 as cohesion
from tools.ds_to_gba import world_championship_m5 as world
from tools.ds_to_gba.johto_hns_m5 import RETAINED_EMERALD_2F_MAPS
from tools.ds_to_gba.sinnoh_campaign import DW

ROOT = Path(__file__).resolve().parents[1]
M5_PATCH = ROOT / "patches/gba/11_world_championship_m5.patch"
BUNDLE = os.environ.get("HORIZON_M57_BUNDLE")
BASELINE = os.environ.get("HORIZON_M57_BASELINE")


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value))


class VisualCohesionTest(unittest.TestCase):
    def test_rowan_dispatches_from_the_resident_template(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            lab = cohesion.map_path(tree, cohesion.ROWAN_LAB)
            actor = {"script": cohesion.ROWAN_RESIDENT, "x": 6, "y": 4}
            write(lab, {"object_events": [actor, {"script": cohesion.ROWAN_DEBRIEF, "x": 8, "y": 4}]})
            scripts = tree / "data/scripts"
            scripts.mkdir()
            m3 = scripts / "horizon_m3.inc"
            m3.write_text("HorizonM3_Rowan::\n\tlock\n\tfaceplayer\n\tcall HorizonM5_ProfessorGreeting\n"
                          "\tspecialvar VAR_RESULT, HorizonM3_CompleteSinnoh\n")
            campaign = scripts / "horizon_sinnoh_campaign.inc"
            campaign.write_text("HorizonSinnoh_RowanDebrief::\n\tsetvar VAR_0x8004, 199\n"
                                "\tspecialvar VAR_RESULT, HorizonSinnoh_StoryComplete\n"
                                "\tremoveobject VAR_LAST_TALKED\n\tend\nOther::\n"
                                "\tremoveobject VAR_LAST_TALKED\n\tend\n")
            cohesion.install_rowan(tree)
            self.assertEqual(json.loads(lab.read_text())["object_events"], [actor])
            resident = m3.read_text()
            self.assertLess(resident.index("goto_if_eq VAR_RESULT, 1, HorizonSinnoh_RowanDebrief"),
                            resident.index("HorizonM5_ProfessorGreeting"))
            self.assertIn("HorizonM3_CompleteSinnoh", resident)
            self.assertIn("HorizonSinnoh_StoryComplete\n\tend", campaign.read_text())
            self.assertEqual(campaign.read_text().count("removeobject VAR_LAST_TALKED"), 1)

    def test_cable_club_uses_native_counter_and_stairs(self):
        self.assertEqual(len(RETAINED_EMERALD_2F_MAPS), 10)
        self.assertEqual([cohesion.cable_club_cell((x, 7), 0x3611) for x in (4, 8, 12)], [0x2E0] * 3)
        self.assertEqual(cohesion.cable_club_cell((17, 10), 0x3202), 0x201)
        self.assertEqual(cohesion.cable_club_cell((3, 10), 0x3202), 0x202)

    def test_m5_theme_table_uses_original_section_ids(self):
        patch = M5_PATCH.read_text()
        hunk = patch.split("diff --git a/src/map_name_popup.c", 1)[1]
        themes = dict(re.findall(r"^\+    \[(MAPSEC_\w+)\] = MAPPOPUP_THEME_(\w+) \+ 1", hunk, re.M))
        self.assertGreaterEqual(len(themes), 60)
        self.assertLess(hunk.index("sM5MapPopupThemes[regionMapSectionId]"), hunk.index("regionMapSectionId >= KANTO_MAPSEC_START"))
        for section, theme in {
            "SAFFRON_CITY": "MARBLE", "CELADON_CITY": "MARBLE", "JOHTO_GOLDENROD_CITY": "MARBLE",
            "SINNOH_JUBILIFE_CITY": "MARBLE", "SINNOH_POKEMON_LEAGUE": "MARBLE",
            "HORIZON_WORLD_STADIUM": "MARBLE", "JOHTO_UNION_CAVE": "STONE",
            "JOHTO_ICE_PATH": "STONE2", "SINNOH_SENDOFF_SPRING": "STONE2",
            "SINNOH_FLOAROMA_MEADOW": "WOOD", "KANTO_ROUTE_28": "WOOD", "ROUTE_20": "UNDERWATER",
        }.items():
            with self.subTest(section=section):
                self.assertEqual(themes["MAPSEC_" + section], theme)

    def test_popup_budget_counts_eos_floor_and_fallback_font_width(self):
        encode = popup.encode_popup_text
        for floor, text in ((-12, "MT CORONET B12F"), (2, "MT CORONET 2F"), (127, "MT CORONET ROOFTOP")):
            self.assertEqual(popup.popup_label(encode("MT CORONET"), floor), encode(text) + b"\xff")
        fonts = tuple(bytes([width]) * 256 for width in (10, 8, 5))
        self.assertEqual(popup.popup_label_width(encode("LAKE VERITY LOW") + b"\xff", fonts), 75)
        self.assertGreater(popup.popup_label_width(encode("LAKE VERITY LOW WATER") + b"\xff", fonts), 80)
        with self.assertRaisesRegex(ValueError, "missing EOS"):
            popup.popup_label_width(encode("LAKE VERITY LOW"), fonts)

    def test_route_28_and_four_banners_change_only_the_intended_headers(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            route = cohesion.map_path(tree, "Kanto_Route28_Link")
            original = {"region_map_section": "MAPSEC_INDIGO_PLATEAU", "map_type": "MAP_TYPE_INDOOR",
                        "weather": "WEATHER_SUNNY", "warp_events": [{"x": 0, "y": 22}]}
            write(route, original)
            for name in cohesion.ARRIVAL_BANNERS:
                write(cohesion.map_path(tree, name), {"show_map_name": False, "floor_number": 0})
            upstairs = cohesion.map_path(tree, "Johto_IcePath_B1F")
            write(upstairs, {"show_map_name": False})
            sections = tree / "src/data/region_map/region_map_sections.json"
            write(sections, {"map_sections": [{"id": name, "name": label + " WATER"}
                                              for name, label in cohesion.LAKE_LABELS.items()]})
            grid = sections.with_name("region_map_layout_kanto.h")
            empty = "    {" + ", ".join(["MAPSEC_NONE"] * 28) + "},\n"
            rows = [empty] * 15
            rows[8] = empty.replace("MAPSEC_NONE, MAPSEC_NONE, MAPSEC_NONE",
                                    "MAPSEC_NONE, MAPSEC_NONE, MAPSEC_ROUTE_22", 1)
            header = "static const mapsec_u16_t sRegionMapSections_Kanto[MAP_HEIGHT][MAP_WIDTH] = {\n"
            grid.write_text(header + "".join(rows) + "};\n")
            cohesion.install_popup_metadata(tree)
            after = json.loads(route.read_text())
            self.assertEqual(after["map_type"], "MAP_TYPE_ROUTE")
            self.assertEqual(after["region_map_section"], cohesion.ROUTE28_SECTION)
            self.assertTrue(after["show_map_name"])
            self.assertFalse(after["allow_escaping"])
            self.assertEqual(after["warp_events"], original["warp_events"])
            self.assertEqual(after["weather"], original["weather"])
            for name in cohesion.ARRIVAL_BANNERS:
                self.assertTrue(json.loads(cohesion.map_path(tree, name).read_text())["show_map_name"])
            self.assertFalse(json.loads(upstairs.read_text())["show_map_name"])
            self.assertEqual(json.loads(sections.read_text())["map_sections"][-1],
                             {"id": cohesion.ROUTE28_SECTION, "name": "ROUTE 28", "region": "REGION_KANTO",
                              "x": 1, "y": 8, "width": 1, "height": 1})
            rows[8] = rows[8].replace("MAPSEC_NONE, MAPSEC_ROUTE_22",
                                      cohesion.ROUTE28_SECTION + ", MAPSEC_ROUTE_22", 1)
            self.assertEqual(grid.read_text(), header + "".join(rows) + "};\n")

    @unittest.skipUnless(importlib.util.find_spec("PIL"), "Pillow is required for pixel checks")
    def test_original_artwork_and_marker_extents(self):
        from PIL import Image, ImageDraw

        art = cohesion.Artwork()
        rail = cohesion.league_surface(art, "deck", 8)
        self.assertNotEqual(rail.tobytes(), cohesion.league_surface(art, "deck", 0).tobytes())
        self.assertNotEqual(cohesion.league_surface(art, "indicator").tobytes(),
                            cohesion.league_surface(art, "frame").tobytes())
        from tools.ds_to_gba.sinnoh_landmarks_m5 import bridge_threshold, dimensional_stone

        self.assertNotEqual(dimensional_stone(art, 0, 1, face=True).tobytes(),
                            dimensional_stone(art, 0, 0).tobytes())
        self.assertNotEqual(bridge_threshold(art, False, -1, True, False).tobytes(),
                            bridge_threshold(art, False, -1, False, False).tobytes())
        self.assertNotEqual(cohesion.lane_arrow(art, art.image.new("RGBA", (16, 16)), cohesion.AMBER).tobytes(),
                            cohesion.lane_arrow(art, art.image.new("RGBA", (16, 16)), "white").tobytes())
        from tools.ds_to_gba import region_charts_m5 as charts
        marker = Image.new("P", (240, 144))
        marker.putpalette([0] * 768)
        cells = {key: [(i, 2)] for i, key in enumerate(sorted(set(charts.SITES["hoenn"].split()) | charts.EXTRA["hoenn"].keys()))}
        charts.draw_sites(marker, "hoenn", cells)
        for points in cells.values():
            x, y = charts.center(points[0])
            self.assertEqual(marker.getpixel((x, y-1)), 34)
            self.assertEqual(marker.getpixel((x, y)), 35)


@unittest.skipUnless(BUNDLE, "Set HORIZON_M57_BUNDLE to a linked M5 release")
class LinkedVisualCohesionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bundle = Path(BUNDLE)
        cls.rom = (bundle / "pokeemerald-release.gba").read_bytes()
        cls.elf = (bundle / "pokeemerald-release.elf").read_bytes()
        cls.receipt = json.loads((bundle / "receipt.json").read_text())
        cls.ids = popup.parse_all_elf_map_symbols(cls.elf)
        cls.symbols = {name: address for name, address, _, section in popup._elf_symbols(cls.elf) if section}
        cls.groups = cls.symbols["gMapGroups"]

    def test_every_enabled_linked_label_fits(self):
        maps, sections = popup.validate_linked_map_popups(self.rom, self.elf)
        self.assertGreater(len(sections), 100)
        self.assertIn("MAP_CELADON_CITY_DEPARTMENT_STORE_ROOF", maps)
        for map_name in ("MAP_KANTO_ROUTE28_LINK", "MAP_SINNOH_SENDOFF_SPRING", "MAP_SINNOH_FLOAROMA_MEADOW",
                         "MAP_JOHTO_UNION_CAVE_1F", "MAP_JOHTO_ICE_PATH_1F"):
            self.assertIn(map_name, maps)
        if "m165" in self.receipt["conversion"]["m5_world"]:
            # All dungeon floors can be entrances. The warp hook prevents a
            # second banner on an internal staircase in the same section.
            for floor in ("B1F", "B2F", "B3F"):
                self.assertIn("MAP_JOHTO_ICE_PATH_" + floor, maps)
            self.assertNotIn("MAP_ROUTE2_HOUSE", maps)
        else:
            self.assertNotIn("MAP_JOHTO_ICE_PATH_B1F", maps)

    def test_linked_celadon_roof_popup_rejects_an_overlong_rom_literal(self):
        start = self.symbols["sText_CeladonDeptRoof"] - 0x08000000
        glyph = popup.encode_popup_text("A")
        long_label = glyph * (popup.POPUP_LABEL_BYTES + 3) + b"\xff"
        rom = bytearray(self.rom)
        rom[start:start + len(long_label)] = long_label
        with self.assertRaisesRegex(ValueError, "MAP_CELADON_CITY_DEPARTMENT_STORE_ROOF: popup .* needs 25 bytes"):
            popup.validate_linked_map_popups(rom, self.elf)

    def test_authored_retained_maps_are_all_linked(self):
        world_receipt = self.receipt["conversion"]["m5_world"]
        report = world_receipt["visual_cohesion"]
        self.assertEqual(len(report["cable_clubs"]), 10)
        for map_name in report["cable_clubs"]:
            with self.subTest(center=map_name):
                hdr = popup.read_rom_map_header_meta(self.rom, self.groups, self.ids[map_name])["header_addr"]
                layout, = struct.unpack_from("<I", self.rom, hdr - 0x08000000)
                primary, secondary = struct.unpack_from("<II", self.rom, layout - 0x08000000 + 16)
                self.assertEqual((primary, secondary), (self.symbols["gTileset_Building"],
                                                         self.symbols["gTileset_PokemonCenter"]))
        rooms = set(DW) | set(cohesion.LEAGUE_LIFTS) | {cohesion.LEAGUE_HALL, cohesion.HARBOR}
        self.assertEqual(set(report["sinnoh"]), {"MAP_SINNOH_" + name for name in rooms})
        self.assertEqual(len(report["route_cues"]), 2)
        self.assertTrue(all(entry["changed_cells"] > 0 for entry in report["sinnoh"].values()))
        map_name = "MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB"
        grid = popup.load_rom_grid(self.rom, self.groups, self.ids[map_name])
        expected = {(6, 4)}
        if "sinnoh_parity" in world_receipt:
            lab = [a for a in world_receipt["sinnoh_parity"]["actors"] if a["map"] == map_name]
            self.assertEqual([(a["local_id"], a["graphics_id"], a["x"], a["y"]) for a in lab],
                             [(2, "OBJ_EVENT_GFX_SCIENTIST_1", 2, 9), (3, "OBJ_EVENT_GFX_SCIENTIST_2", 9, 9)])
            expected.update({(2, 9), (9, 9)})
        self.assertEqual(grid[6], expected)
        self.assertNotIn("RowanDebrief", world_receipt["sinnoh_polish"]["story_actors"])

    @unittest.skipUnless(BASELINE, "Set HORIZON_M57_BASELINE to the Phase 1 M5 bundle")
    def test_retained_floor_movement_actors_and_warps_match_phase_1(self):
        baseline = Path(BASELINE)
        rom = (baseline / "pokeemerald-release.gba").read_bytes()
        elf = (baseline / "pokeemerald-release.elf").read_bytes()
        groups = next(address for name, address, _, _ in popup._elf_symbols(elf) if name == "gMapGroups")
        def warp_events(data, group_address, packed):
            def pointer(address):
                return struct.unpack_from("<I", data, address - 0x08000000)[0]

            header = popup.read_rom_map_header_meta(data, group_address, packed)["header_addr"]
            events = pointer(header + 4)
            count = data[events + 1 - 0x08000000]
            address = pointer(events + 8) - 0x08000000
            return data[address:address + count * 8]

        world_receipt = self.receipt["conversion"]["m5_world"]
        report = world_receipt["visual_cohesion"]
        affected = set().union(report["cable_clubs"], report["sinnoh"], report["route_cues"])
        affected.add("MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F")
        for map_name in sorted(affected):
            with self.subTest(map=map_name):
                packed = self.ids[map_name]
                old = popup.load_rom_grid(rom, groups, packed)
                new = popup.load_rom_grid(self.rom, self.groups, packed)
                self.assertEqual(old[:2], new[:2])
                # The M5.6 reference predates the M8.4 residents, M9.7
                # gatehouse guard moves and M18.6 Canalave courier.
                actors = old[6]
                if "johto_living" in world_receipt:
                    if map_name in report["cable_clubs"]:
                        self.assertEqual(actors, {(4, 6), (8, 6), (12, 6)})
                        actors = actors | {(6, 8)}
                    elif map_name == "MAP_JOHTO_INDIGO_PLATEAU":
                        self.assertEqual(actors, set())
                        actors = {(12, 11), (14, 9)}
                if "consistency" in world_receipt and map_name == "MAP_JOHTO_VICTORY_ROAD_GATEHOUSE":
                    self.assertEqual(actors, {(9, 14), (7, 7), (14, 7)})
                    actors = {(9, 14), (9, 6), (12, 6)}
                if "m186" in world_receipt and map_name == "MAP_SINNOH_CANALAVE_HARBOR":
                    self.assertEqual(actors, {(10, 9), (9, 10)})
                    self.assertEqual(world_receipt["m186"]["actors"]["Courier"], {
                        "local_id": 3, "map": map_name, "position": [14, 6], "script": "HorizonM186_Courier",
                    })
                    actors = actors | {(14, 6)}
                self.assertEqual((old[5], actors, *old[7:]), new[5:])
                self.assertNotEqual(old[2], new[2])
                self.assertEqual(warp_events(rom, groups, packed),
                                 warp_events(self.rom, self.groups, packed))

                def movement(grid, word):
                    i = word & 0x3FF
                    limit = grid[5]
                    behavior = grid[3][i] if i < limit else grid[4][i - limit]
                    return word & 0xFC00, behavior

                self.assertEqual([movement(old, word) for word in old[2]],
                                 [movement(new, word) for word in new[2]])
