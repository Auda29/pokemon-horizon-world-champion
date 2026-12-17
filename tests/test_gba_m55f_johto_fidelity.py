"""Asset-free regression tests for M5 Johto scenery and stair arrivals."""

from pathlib import Path
import re
from types import SimpleNamespace
import unittest

from tools.ds_to_gba import johto_fidelity_m5 as fidelity
from tools.ds_to_gba.johto_polish_m5 import Allocation, Map
from tools.ds_to_gba.tilesets import BLANK_TILE, TILES_PER_BANK

try:
    from PIL import Image, ImageDraw
except ModuleNotFoundError:
    Image = None


ROOT = Path(__file__).resolve().parents[1]
SOLID = 0x3602
FLOOR = 0x3207


class JohtoFidelityTests(unittest.TestCase):
    def test_ice_lanes_stop_on_each_turn_and_landing(self):
        points, stops = fidelity.ice_course((((1, 2), (4, 2), (4, 5)), ((2, 0), (2, 2))))
        self.assertEqual(stops, {(1, 2), (4, 2), (4, 5), (2, 0), (2, 2)})
        self.assertEqual(points, {(3, 2), (4, 3), (4, 4), (2, 1)})
        with self.assertRaisesRegex(ValueError, "cardinal"):
            fidelity.ice_course((((2, 1), (3, 2)),))

    def test_ice_entry_is_left_of_the_dry_stop(self):
        ice, stops = fidelity.ice_course(fidelity.ICE_RUNS["IcePath_1F"])
        self.assertIn((29, 12), stops)
        self.assertIn((28, 12), ice)
        self.assertNotIn((29, 13), ice)

    def test_tile_flip_reuses_an_existing_slot(self):
        tile = bytes([1, 2, 3, 4, 4, 4, 4, 4] * 8)
        reverse = bytes([4, 4, 4, 4, 4, 3, 2, 1] * 8)
        bank = SimpleNamespace(tiles=[BLANK_TILE, tile] + [BLANK_TILE] * (TILES_PER_BANK - 2),
                               cells=[(0,) * 8], palettes={}, source="test bank")
        allocation = Allocation([bank], TILES_PER_BANK, [bank])
        self.assertEqual(allocation.tile_ref(reverse, reuse_flips=True), (TILES_PER_BANK + 1) | 0x400)
        self.assertEqual(sum(pixels != BLANK_TILE for pixels in bank.tiles), 1)
        self.assertNotEqual(allocation.tile_ref(reverse, reuse_flips=False), (TILES_PER_BANK + 1) | 0x400)

    def test_runtime_hook_covers_ten_center_pairs_and_three_other_landings(self):
        source = (ROOT / "engine/gba/horizon_gba_m5.c").read_text()
        self.assertEqual(set(re.findall(r"^    CENTER_STAIRS\(([A-Z0-9_]+)\)$", source, re.M)), {
            "CHERRYGROVE_CITY", "VIOLET_CITY", "AZALEA_TOWN", "GOLDENROD_CITY", "ECRUTEAK_CITY",
            "OLIVINE_CITY", "CIANWOOD_CITY", "MAHOGANY_TOWN", "BLACKTHORN_CITY", "ROUTE32",
        })
        for source_map, position, direction in (
            ("RADIO_TOWER_3F", "3, 5", "EAST"),
            ("ROCKET_HQ_B1F", "6, 4", "SOUTH"),
            ("OLIVINE_LIGHTHOUSE_4F", "4, 4", "EAST"),
        ):
            self.assertIn(f"ArrivedFromWarp(MAP_JOHTO_{source_map}, {position}) ? DIR_{direction}", source)
        patch = (ROOT / "patches/gba/11_world_championship_m5.patch").read_text()
        self.assertIn("+#ifdef HORIZON_M5_WORLD\n+    enum Direction arrivalDirection", patch)


@unittest.skipIf(Image is None, "Pillow is required to exercise artwork encoding")
class JohtoFidelityArtworkTests(unittest.TestCase):
    def scene(self, *, block=SOLID, width=64, height=64, overrides=None, occupied=(), warps=(), seams=()):
        m = object.__new__(Map)
        m.width, m.height = width, height
        m.blocks = [block] * (width * height)
        for point, word in (overrides or {}).items():
            m.blocks[m.index(point)] = word
        m.original = tuple(m.blocks)
        m.warps = dict.fromkeys(warps, {})
        m.occupied = set(occupied) | set(warps)
        m.event_path = "fixture"
        attributes = {0x208: 0x20, 0x209: 0x61, 0x228: 0xEF, 1: 0x15}
        m.attr = lambda number: attributes.get(number, 0)
        images = {}

        def put(map_, point, image, *, common, water, behavior):
            images[point] = (image, water)
            attribute = map_.attr(map_.metatile(point)) if behavior is None else behavior
            number = 0x300 + attribute
            map_.put(point, number)
            attributes[number] = attribute

        backing = Image.new("RGBA", (16, 16), "#abc078")
        scene = fidelity.FidelityScene(m, Image, ImageDraw, put, lambda _: backing, set(seams))
        return scene, m, images

    def test_ice_opens_selected_snow_but_leaves_boulders_pits_and_warps(self):
        boulder, pit, warp = (26, 11), (26, 12), (27, 11)
        scene, m, images = self.scene(overrides={
            boulder: 0x360C, pit: 0x3614, warp: 0x3209,
            (29, 12): 0x3208, (28, 12): 0x560A,
        }, warps=(warp,), occupied=((21, 10),))
        fidelity.ice_path(scene, "IcePath_1F")
        self.assertEqual(m.blocks[m.index((28, 12))] & 0xFC00, 0x5000)
        self.assertEqual(m.attr(m.metatile((28, 12))), 0x20)
        self.assertEqual(m.attr(m.metatile((29, 12))), 0)
        self.assertEqual(m.attr(m.metatile(warp)), 0x61)
        for point in (boulder, pit, warp, (21, 10), (27, 8)):
            self.assertEqual(m.blocks[m.index(point)], m.original[m.index(point)])
        rink = images[(28, 12)][0]
        self.assertGreaterEqual(len(set(rink.getdata())), 3)
        self.assertTrue(all(b > r for r, _, b, _ in rink.getdata()))

    def test_ice_lanes_reject_a_cut_into_open_cave_padding(self):
        scene, _, _ = self.scene(overrides={(28, 36): 0x3200, (29, 36): 0x3602})
        with self.assertRaisesRegex(ValueError, "cave padding"):
            fidelity.ice_path(scene, "IcePath_1F")

    def test_atmosphere_art_skips_connected_and_occupied_cells(self):
        scene, m, images = self.scene(occupied=((39, 22),), seams=((40, 22),))
        fidelity.bell_gate(scene)
        for point in ((39, 22), (40, 22)):
            self.assertNotIn(point, images)
            self.assertEqual(m.blocks[m.index(point)], SOLID)
        self.assertIn((41, 24), images)
        self.assertEqual({word & 0xFC00 for word in m.blocks}, {SOLID & 0xFC00})

    def test_scenery_leaves_no_newly_split_standard_canopies(self):
        canopy = fidelity.STANDARD_CANOPY
        for decorate, origins, seams, replacement_count in (
            (fidelity.whirl_islands, ((17, 15), (50, 21), (48, 23), (16, 43), (15, 45),
                                      (22, 45), (15, 49), (45, 52)), (), 0),
            (fidelity.bell_gate, ((33, 22), (37, 22), (45, 22), (33, 24), (37, 24), (45, 24)),
             ((34, 23),), 5),
            (fidelity.ilex, ((19, 51), (21, 51), (19, 53), (21, 53)), (), 4),
            (fidelity.azalea, ((18, 4),), (), 0),
        ):
            with self.subTest(scene=decorate.__name__):
                footprints = [tuple((x + dx, y + dy) for dx, dy in fidelity.QUADRANTS)
                              for x, y in origins]
                overrides = {point: 0x1001 for x, y in origins
                             for point in ((x - 1, y), (x, y - 1), (x + 2, y + 1), (x + 1, y + 2))}
                for footprint in footprints:
                    overrides.update({point: (SOLID & ~fidelity.MASK) | quadrant
                                      for point, quadrant in zip(footprint, canopy, strict=True)})
                scene, m, _ = self.scene(overrides=overrides, seams=seams)
                decorate(scene)
                retained = [sum(m.metatile(p) == q for p, q in zip(footprint, canopy, strict=True))
                            for footprint in footprints]
                self.assertEqual(retained.count(0), replacement_count)
                self.assertEqual(retained.count(4), len(footprints) - replacement_count)

    def test_pitched_roof_and_antenna_keep_their_backing_in_the_corners(self):
        scene, _, images = self.scene()
        roof = fidelity.roof(scene, 4, 2, ("#ab5548", "#673d41", "#e2a36e"))
        for point in ((0, 0), (63, 0), (0, 31), (63, 31)):
            self.assertEqual(roof.getpixel(point), (0, 0, 0, 0))
        fidelity.mahogany(scene)
        for point in ((15, 10), (18, 10), (19, 12), (20, 12)):
            self.assertEqual(images[point][0].getpixel((0, 0)), (171, 192, 120, 255))

    def test_beach_racks_are_visible_on_open_sand_outside_the_seam(self):
        racks = {(24, y): 0x3074 for y in (33, 36, 39)}
        seams = {(x, y) for x in range(25, 32) for y in range(64)}
        scene, m, images = self.scene(width=32, overrides=racks, seams=seams)
        fidelity.cianwood(scene)
        for point in racks:
            self.assertFalse(m.blocks[m.index(point)] & fidelity.COLLISION)
            self.assertEqual(images[point][0].getpixel((6, 6)), (104, 174, 184, 255))
        self.assertTrue(images.keys().isdisjoint(seams))

    def test_gate_art_can_cover_a_sign_cell_and_keep_the_event(self):
        signs = ((6, 5), (6, 6))
        scene, m, images = self.scene(occupied=signs, warps=((7, 6),))
        fidelity.alph(scene, 5, 4, east=True)
        self.assertTrue(set(signs).issubset(images))
        self.assertNotIn((7, 6), images)
        self.assertEqual(m.occupied, {*signs, (7, 6)})
        self.assertTrue(all(m.blocks[m.index(point)] & fidelity.COLLISION for point in signs))

    def test_bridge_deck_keeps_elevation_and_avoids_water(self):
        scene, m, images = self.scene(overrides={(39, 13): 0x4207, (39, 24): 0x4207, (40, 13): 0x1001})
        fidelity.violet(scene)
        for point in ((39, 13), (39, 24)):
            self.assertIn(point, images)
            self.assertEqual(m.blocks[m.index(point)] & 0xFC00, 0x4000)
        self.assertEqual(m.blocks[m.index((40, 13))], 0x1001)

    def test_shoreline_rocks_keep_collision_and_water_animation(self):
        scene, m, images = self.scene(overrides={(13, 17): 0x1001, (13, 18): FLOOR})
        fidelity.whirl_islands(scene)
        self.assertEqual(m.blocks[m.index((13, 17))], 0x1001)
        self.assertTrue(images[(12, 17)][1])
        self.assertTrue(m.blocks[m.index((12, 17))] & fidelity.COLLISION)
        self.assertFalse(images[(13, 18)][1])

    def test_each_exit_mat_leaves_behavior_and_exact_warp_intact(self):
        for name, point in fidelity.EXIT_MATS.items():
            with self.subTest(room=name):
                scene, m, images = self.scene(overrides={point: 0x3209}, warps=(point,))
                fidelity.entrance_mat(scene, point)
                self.assertEqual(m.blocks[m.index(point)] & 0xFC00, 0x3000)
                self.assertEqual(m.attr(m.metatile(point)), 0x61)
                self.assertEqual(list(m.warps), [point])
                self.assertGreater(len(set(images[point][0].getdata())), 4)

    def test_summit_retains_rock_climb_and_open_landings(self):
        scene, m, images = self.scene(width=20, height=17, overrides={
            (10, 8): FLOOR, (10, 9): 0x3628, (10, 10): FLOOR, (10, 15): 0x3209,
        }, warps=((10, 15),), occupied=((10, 7),))
        fidelity.summit(scene)
        self.assertEqual((m.width, m.height), (20, 17))
        self.assertEqual(m.attr(m.metatile((10, 9))), 0xEF)
        self.assertTrue(m.blocks[m.index((10, 9))] & fidelity.COLLISION)
        self.assertTrue(all(not m.blocks[m.index(point)] & fidelity.COLLISION for point in ((10, 8), (10, 10))))
        self.assertNotIn((10, 7), images)

    def test_fountain_and_lake_compose_over_native_water(self):
        scene, m, images = self.scene(width=96, height=80, overrides={
            (49, 31): 0x1001, (53, 33): 0x1001, (40, 40): 0x1001, (40, 30): 0x1001, (41, 40): 0x1000,
        }, warps=((40, 78), (41, 78), (75, 31), (75, 32)))
        fidelity.fountain(scene)
        fidelity.lake(scene)
        for point in ((49, 31), (53, 33), (40, 40), (40, 30)):
            self.assertTrue(images[point][1])
            self.assertEqual(m.blocks[m.index(point)] & 0xFC00, 0x1000)
            self.assertEqual(m.attr(m.metatile(point)), 0x15)
        self.assertEqual(images[(40, 40)][0].tobytes(), images[(40, 30)][0].tobytes())
        self.assertNotIn((41, 40), images)
        self.assertTrue(m.warps.keys().isdisjoint(images))

    def test_main_landmarks_use_the_existing_solid_footprints(self):
        for decorate, point, dimensions in (
            (fidelity.cianwood, (21, 30), (32, 64)),
            (fidelity.ilex, (16, 54), (64, 96)),
            (fidelity.goldenrod, (54, 22), (96, 64)),
            (fidelity.dragon_shrine, (4, 9), (32, 32)),
            (fidelity.mahogany, (16, 10), (32, 32)),
            (fidelity.olivine, (45, 36), (64, 64)),
            (lambda s: fidelity.alph(s, 5, 4), (5, 5), (32, 160)),
            (fidelity.blackthorn, (28, 18), (64, 64)),
            (fidelity.azalea, (14, 6), (64, 32)),
            (fidelity.sprout_pillar, (15, 18), (32, 32)),
            (fidelity.gym, (13, 51), (32, 64)),
            (fidelity.elm, (13, 8), (32, 32)),
        ):
            with self.subTest(landmark=decorate.__name__):
                scene, m, images = self.scene(width=dimensions[0], height=dimensions[1])
                decorate(scene)
                self.assertIn(point, images)
                self.assertGreater(len(set(images[point][0].getdata())), 2)
                self.assertEqual({word & 0xFC00 for word in m.blocks}, {SOLID & 0xFC00})

    def test_flower_band_reuses_animation_without_blocking_a_path(self):
        grass = 0x307B
        scene, m, images = self.scene(block=grass, occupied=((54, 9),), seams=((54, 12),))
        m.primary = SimpleNamespace(cells=[(0,) * 8, (508, 509, 510, 511, 0, 0, 0, 0)])
        m.attr = lambda _: 0
        fidelity.flowers(scene)
        self.assertEqual(scene.changed, {(54, 8), (54, 10), (54, 11), (54, 13)})
        self.assertEqual(m.blocks[m.index((54, 8))], 0x3001)
        self.assertEqual(m.blocks[m.index((54, 9))], grass)
        self.assertFalse(images)
