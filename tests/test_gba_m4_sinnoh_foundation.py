import argparse
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from tools import gba_build
from tools.ds_to_gba import platinum_adapter, sinnoh_m4, sinnoh_geometry, sinnoh_runtime_maps
from tools.ds_to_gba.kanto_geometry import Footprint

ROOT = Path(__file__).resolve().parents[1]


class SinnohAllocationTests(unittest.TestCase):
    def test_map_and_seal_allocations_are_complete_and_disjoint(self):
        data = sinnoh_m4.ledger()
        maps, excluded = data["maps"], data["excluded_headers"]
        packed = [int(row["packed_id"], 16) for row in maps]
        stable = [int(row["stable_id"], 16) for row in maps]
        self.assertEqual(len(packed), 355)
        self.assertEqual(len(excluded), 239)
        self.assertEqual(len(set(packed)), 355)
        self.assertEqual(len(set(stable)), 355)
        self.assertTrue(all(number & 255 <= 126 and number >> 8 <= 126 for number in packed))
        self.assertEqual(packed[:14], list(range(0x4D00, 0x4D0E)))
        self.assertEqual(packed[14:141], list(range(0x5000, 0x507F)))
        self.assertEqual(packed[141:268], list(range(0x5100, 0x517F)))
        self.assertEqual(packed[268:], list(range(0x5200, 0x5257)))
        other_groups = {*range(0x4D), 0x4E, 0x4F}
        self.assertTrue({number >> 8 for number in packed}.isdisjoint(other_groups))
        self.assertTrue(all(number >> 24 == 4 for number in stable))
        self.assertEqual(stable[:2], [0x04000001, 0x04000002])
        self.assertEqual(stable[14:], [0x04010000 + number for number in packed[14:]])
        self.assertEqual(maps[-1]["header"], "CANALAVE_HARBOR")
        self.assertEqual(stable[-1], 0x04015256)
        self.assertIsNone(maps[-1]["donor_id"])
        self.assertTrue(all(row["reason"] and row["seal"] for row in excluded))
        self.assertEqual({row["donor_id"] for row in maps[:-1] + excluded}, set(range(593)))
        self.assertEqual(sinnoh_m4.validate_ledger(data), 9310)

    def test_schema_refuses_map_collisions_overflow_and_missing_seals(self):
        ledger = sinnoh_m4.ledger()
        cases = (
            ("maps", 15, "packed_id", "0x5000", "packed ID"),
            ("maps", 15, "packed_id", "0x507F", "packed ID"),
            ("maps", 15, "packed_id", "0x4F00", "packed ID"),
            ("maps", 15, "stable_id", "0x04015000", "stable ID"),
            ("maps", 15, "stable_id", "0x02000001", "stable ID"),
            ("maps", 15, "donor_id", ledger["maps"][14]["donor_id"], "duplicate or invalid"),
            ("maps", 15, "source_size", [96, 96], "padded cells"),
            ("excluded_headers", 0, "seal", "", "sealing rule"),
        )
        for table, index, field, content, error in cases:
            with self.subTest(table=table, field=field, content=content):
                data = deepcopy(ledger)
                data[table][index][field] = content
                with self.assertRaisesRegex(ValueError, error):
                    sinnoh_m4.validate_ledger(data)

    def test_save_allocations_preserve_other_regions_and_sinnoh_entry(self):
        reservations = sinnoh_m4.ledger()["reservations"]

        def hex_slots(ranges):
            return {slot for first, last in ranges.values()
                    for slot in range(int(first, 16), int(last, 16) + 1)}

        native_flags = hex_slots(reservations["native_flags"])
        native_words = hex_slots(reservations["native_vars"])
        self.assertEqual(native_flags, set(range(0x4D3, 0x4F0)))
        self.assertEqual(native_words, {0x40DB, 0x40DC})
        for region, flags, words in (
            ("Hoenn", set(range(0x4F0, 0x4FF)), {0x40F7, 0x40F8, 0x40F9}),
            ("Johto", set(range(0x265, 0x270)) | set(range(0x493, 0x4A0)), {0x404E}),
            ("Kanto", set(range(0x4B0, 0x4D3)), set()),
        ):
            with self.subTest(region=region):
                self.assertTrue(native_flags.isdisjoint(flags))
                self.assertTrue(native_words.isdisjoint(words))
        hzsv = {slot for first, last in reservations["hzsv_flags"].values()
                for slot in range(first, last + 1)}
        self.assertEqual(hzsv, set(range(128, 217)))
        self.assertEqual(reservations["hzsv_preserved_flags"], {"entry": [224, 235], "pass": [248, 248]})
        reservations["native_flags"]["puzzle_mirrors"][1] = "0x4F0"
        with self.assertRaisesRegex(ValueError, "reservations"):
            sinnoh_m4.validate_reservations(reservations)

    def test_native_tests_are_staged_only_for_m4(self):
        for profile in ("m2a", "m2b", "m3", "m4"):
            inputs = gba_build.build_inputs(ROOT, argparse.Namespace(profile=profile, command="test"))
            self.assertEqual(any(path.name == "test_horizon_m4_sinnoh.c" for path in inputs), profile == "m4")


class PlatinumTerrainTests(unittest.TestCase):
    def test_observed_behaviors_translate_and_unknown_ids_fail_closed(self):
        terrain = platinum_adapter.TERRAIN
        self.assertEqual(len(terrain), 87)
        self.assertEqual(len({rule.platinum for rule in terrain.values()}), 87)
        for value in range(256):
            with self.subTest(behavior=value):
                if value in terrain:
                    self.assertTrue(platinum_adapter.translate_behavior(value).emerald.startswith("MB_"))
                else:
                    with self.assertRaisesRegex(ValueError, "Unknown Platinum terrain"):
                        platinum_adapter.translate_behavior(value)
        for invalid in (-1, 256, True, 0x8020):
            with self.assertRaisesRegex(ValueError, "Unknown Platinum terrain"):
                platinum_adapter.translate_behavior(invalid)

    def test_field_and_movement_semantics_survive_translation(self):
        cases = {
            0x02: ("MB_TALL_GRASS", None),
            0x08: ("MB_CAVE", None),
            0x13: ("MB_WATERFALL", None),
            0x20: ("MB_ICE", None),
            0x4B: ("MB_ROCK_CLIMB", "climb_north_south"),
            0x4C: ("MB_ROCK_CLIMB", "climb_east_west"),
            0x59: ("MB_NORMAL", "dynamic_height"),
            0x67: ("MB_MOSSDEEP_GYM_WARP", "bind_warp_panel"),
            0x69: ("MB_ANIMATED_DOOR", "bind_door"),
            0x71: ("MB_FORTREE_BRIDGE", "bridge_pass_under"),
            0x73: ("MB_BRIDGE_OVER_OCEAN", "bridge_over_water"),
            0x80: ("MB_COUNTER", None),
            0xA1: ("MB_DEEP_SAND", "snow_deep"),
            0xA4: ("MB_FOOTPRINTS", "marsh_mud"),
            0xA8: ("MB_FOOTPRINTS", "snow_shallow"),
        }
        for value, expected in cases.items():
            with self.subTest(behavior=value):
                rule = platinum_adapter.translate_behavior(value)
                self.assertEqual((rule.emerald, rule.adaptation), expected)
        ladder = platinum_adapter.translate_behavior(0x08, ladder_warp=True)
        self.assertEqual((ladder.emerald, ladder.adaptation), ("MB_LADDER", "bind_ladder"))
        with self.assertRaisesRegex(ValueError, "cannot host a ladder warp"):
            platinum_adapter.translate_behavior(0x13, ladder_warp=True)

    def test_pinned_header_inventory_terrain_and_eterna_crop(self):
        lock = json.loads((ROOT / "config/gba-engine.lock.json").read_text())
        upstream, _ = gba_build.private_paths(ROOT, lock["base_engine"])
        donor = upstream.parent / "pokeplatinum"
        if not donor.is_dir() or not upstream.is_dir():
            self.skipTest("Private pinned donors unavailable")
        self.assertEqual(platinum_adapter.DONOR_COMMIT, lock["donors"]["sinnoh"]["commit"])
        with tempfile.TemporaryDirectory() as work:
            snapshot = Path(work)
            gba_build.extract_commit(donor, platinum_adapter.DONOR_COMMIT,
                                     snapshot, sinnoh_m4.AUDIT_DONOR_PATHS)
            headers = (snapshot / platinum_adapter.MAP_HEADERS).read_text().splitlines()
            self.assertEqual(sinnoh_m4.validate_ledger(sinnoh_m4.ledger(), headers), 9310)
            engine_header = gba_build.git(upstream, "show",
                                         lock["base_engine"]["commit"] + ":include/constants/metatile_behaviors.h")
            platinum_adapter.validate_behavior_tables((snapshot / platinum_adapter.TILE_BEHAVIORS).read_text(),
                                                      engine_header)
            self.assertEqual(sinnoh_m4.audit_eterna_crop(snapshot),
                             {"padded_cells": 9310, "walkable_cells": 1607, "event_origins": 34})


class SinnohGeometryTests(unittest.TestCase):
    def test_crop_and_buffer_bounds(self):
        crop = sinnoh_m4.ETERNA_CROP
        self.assertEqual((crop.x, crop.y, crop.width, crop.height), (10, 7, 80, 84))
        self.assertEqual(crop.project((10, 7)), (0, 0))
        self.assertEqual(crop.project((89, 90)), (79, 83))
        with self.assertRaisesRegex(ValueError, "outside the crop"):
            crop.project((90, 90))
        with self.assertRaisesRegex(ValueError, "source bounds"):
            crop.validate_bounds(89, 96)
        self.assertEqual(sinnoh_geometry.validate_layout_size(113, 66), 10240)
        with self.assertRaisesRegex(ValueError, "12210 padded cells"):
            sinnoh_geometry.validate_layout_size(96, 96)

    def test_final_collision_elevation_and_primitive_rejection(self):
        wall = Footprint("wall", ((0, 0),), "LAYOUT_TEST", (0,), elevation=3)
        door = Footprint("door", ((1, 0),), "LAYOUT_TEST", (1,), elevation=3)
        check = sinnoh_geometry.validate_geometry
        self.assertEqual(check(2, 1, [0x3400, 0x3000], (wall, door), source="assemble(stamps)"), 2)
        for role in ("wall", "roof", "pedestal", "glass", "ship_hull"):
            with self.subTest(role=role):
                footprint = Footprint(role, wall.cells, wall.donor_layout, wall.donor_cells, elevation=3)
                with self.assertRaisesRegex(ValueError, f"Walkable {role}"):
                    check(2, 1, [0x3000, 0x3000], (footprint, door), source="")
        with self.assertRaisesRegex(ValueError, "Blocked door"):
            check(2, 1, [0x3400, 0x3400], (wall, door), source="")
        with self.assertRaisesRegex(ValueError, "wrong final elevation"):
            check(2, 1, [0x3400, 0x4000], (wall, door), source="")
        for source in ("canvas.rect(0, 0, 1, 1)", "draw = canvas.oval"):
            with self.assertRaisesRegex(ValueError, "Procedural placeholder primitive"):
                check(2, 1, [0x3400, 0x3000], (wall, door), source=source)


    def test_rock_climb_checks_each_source_tile_and_landing(self):
        g = sinnoh_geometry
        width, height = 3, 6
        cells = ((1, 2), (1, 3))
        raw = [0x8000] * (width * height)
        for x, y in cells:
            raw[y * width + x] = 0x804B
        runs = list(g.rock_climb_runs(width, height, raw))
        self.assertEqual(runs, [(cells, ((1, 1), (1, 4)))])

        blocks = [0x3400] * len(raw)
        for x, y in ((1, 0), (1, 1), (1, 4), (1, 5)):
            blocks[y * width + x] = 0x3000
        behavior = dict.fromkeys(cells, g.ROCK_CLIMB)

        def audit(occupied=()):
            surface = g.PortalFloor(width, height, blocks, lambda p: behavior.get(p, 0), ())
            registry = {'cliff': dict(width=width, height=height, connections=[])}
            return list(g.audit_rock_climbs(registry, {'cliff': surface}, {'cliff': runs},
                                            {'cliff': set(occupied)}))

        self.assertEqual(len(audit()), 1)
        with self.assertRaisesRegex(ValueError, 'no free walking exit'):
            audit({(1, 5)})
        blocks[width + 1] = 0x3400
        with self.assertRaisesRegex(ValueError, 'no free walking exit'):
            audit()
        behavior.pop(cells[0])
        with self.assertRaisesRegex(ValueError, 'lost Rock Climb behavior'):
            audit()

    def test_arrival_checks_engine_step_and_return_to_room(self):
        g = sinnoh_geometry
        width, height = 5, 5
        point = (2, 2)
        blocks = [0x3400] * (width * height)
        for x, y in (point, (2, 1), (1, 1), (2, 0), (2, 3), (2, 4), (3, 2), (4, 2)):
            blocks[y * width + x] = 0x3000
        def surface(behavior, occupied=()):
            return g.PortalFloor(width, height, blocks,
                                 lambda tile: behavior if tile == point else 0,
                                 {point}, occupied)

        # The scripted south step reaches a smaller pocket below the exit.
        with self.assertRaisesRegex(ValueError, 'without access to playable floor'):
            g.validate_portal_arrival('room', surface(g.DOOR), point, g.LADDER, g.DOOR)
        self.assertEqual(g.validate_portal_arrival('room', surface(g.SOUTH_ARROW),
                                                   point, g.DOOR, g.SOUTH_ARROW), point)
        with self.assertRaisesRegex(ValueError, 'without access to playable floor'):
            g.validate_portal_arrival('room', surface(g.SOUTH_ARROW, {(2, 1), (3, 2)}),
                                      point, g.DOOR, g.SOUTH_ARROW)
        self.assertEqual(g.arrival_tile(point, 0x6A, 0x6B), (3, 2))

    def test_public_approaches_include_the_combined_static_occupancy(self):
        g = sinnoh_geometry
        blocks = [0x3000] * 8
        portals = {(0, 0), (0, 1)}
        street = {(3, 0), (3, 1)}
        def floor(occupied=()):
            return g.PortalFloor(4, 2, blocks, lambda point: 0, portals, occupied, surf=False)

        groups = g.exterior_access_groups(floor(), portals, street)
        for occupied in ({(2, 0)}, {(2, 1)}):
            self.assertTrue(g.has_public_access(floor(occupied), groups, occupied))
        blocked = {(2, 0), (2, 1)}
        self.assertFalse(g.has_public_access(floor(blocked), groups, blocked))


class SinnohRuntimeSourceTests(unittest.TestCase):
    def test_runtime_registry_matches_the_frozen_ledger(self):
        import re
        header = (ROOT / 'engine/gba/include/horizon_gba_sinnoh_maps.h').read_text()
        found = [(int(a, 16), int(b, 16)) for a, b in re.findall(r'X\((0x[0-9A-F]+), (0x[0-9A-F]+)u\)', header)]
        self.assertEqual(found, [(int(r['packed_id'], 16), int(r['stable_id'], 16)) for r in sinnoh_m4.ledger()['maps'][14:]])

    def test_native_source_preserves_all_354_footprints_and_the_crop(self):
        donor = ROOT / '.local/pokeplatinum'
        if not donor.is_dir():
            self.skipTest('Private Platinum donor unavailable')
        maps = sinnoh_runtime_maps.read_maps(donor)
        self.assertEqual(len(maps), 355)
        self.assertEqual(len({m['id'] for m in maps}), 355)
        self.assertEqual(len({m['stable'] for m in maps}), 355)
        forest = next(m for m in maps if m['packed'] == 0x511A)
        self.assertEqual((forest['width'], forest['height'], forest['origin']), (80, 84, (10, 7)))
        self.assertEqual(sum(not raw & 0x8000 for raw in forest['raw']), 1607)
        self.assertEqual(sum(map(len, forest['source_event_origins'].values())), 34)
        self.assertTrue(forest['outside'])
        behaviors = set()
        for m in maps[:-1]:
            self.assertEqual(len(m['raw']), m['width'] * m['height'])
            self.assertLessEqual(sinnoh_geometry.padded_cells(m['width'], m['height']), 10240)
            behaviors.update(r & 255 for r in m['raw'])
        self.assertEqual(behaviors, set(platinum_adapter.TERRAIN))
        self.assertEqual(len(sinnoh_runtime_maps.ELEVATORS), 5)
        self.assertEqual(len(sinnoh_runtime_maps.FLY), 15)
