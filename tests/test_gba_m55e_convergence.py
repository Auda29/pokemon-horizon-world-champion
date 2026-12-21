"""Asset-free regression tests for M5 visual and collision convergence."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.ds_to_gba import m55e_convergence_m5 as convergence
from tools.ds_to_gba.scenery_m5 import Scene, tile
from tools.ds_to_gba.sinnoh_gyms import FANTINA
from tools.ds_to_gba.sinnoh_interiors_m5 import (
    CHATEAU_COLORS, FOREST_STONE, FOREST_WEAVE, galactic_corridors, league_elevator, league_room,
    solid_mart_shelves,
)
from tools.ds_to_gba.sinnoh_landmarks_m5 import (
    bridge_threshold, dimensional_stone, distortion_platform, hearthome_shadow,
)
from tools.ds_to_gba.sinnoh_polish_m5 import Artwork, cave_jump_image, converge_terrain, merge_cave_ladders

try:
    from PIL import Image, ImageDraw
except ModuleNotFoundError:
    Image = None


class TerrainTopologyTests(unittest.TestCase):
    def test_outdoor_fleck_aliases_are_exposed_from_every_direction(self):
        flecks = sorted(convergence.GRASS_EDGES)
        self.assertEqual(flecks, [0x144, 0x14F])
        blocks = [0x3400, 0x307B, 0x3400, 0x307B, 0x3544, 0x354F,
                  0x307B, 0x307B, 0x314F]
        m = FixtureMap(3, 3, blocks, [((2, 0), {'dest_map': 'OTHER'})])

        def open_at(point):
            return m.inside(point) and not m.block(point) & 0xC00

        self.assertEqual(list(convergence.exposed_solids(m, blocks, flecks, open_at)), [
            ((1, 1), 0x144, convergence.NORTH | convergence.SOUTH | convergence.WEST),
            ((2, 1), 0x14F, convergence.SOUTH),
        ])

    def test_coastal_courses_change_material_in_whole_canopy_pairs(self):
        flags = [False, False, False, True, True, False, False]
        self.assertEqual(convergence.join_coastal_pairs(flags),
                         [False, False, True, True, True, True, False])
        self.assertEqual(convergence.join_coastal_pairs([]), [])

    def test_tree_with_an_off_grid_wet_quadrant_is_detected(self):
        tree = (9, 10, 11, 12)
        blocks = [0x340A, 0x3001, 0x340C, 0x3001]
        clipped = lambda point, inside: not inside and point[0] == -1
        self.assertEqual(list(convergence.clipped_canopies(2, 2, blocks, tree, clipped)),
                         [(0, 0), (0, 1)])

    def test_complete_tree_is_unaffected_even_next_to_water(self):
        tree = (9, 10, 11, 12)
        blocks = [0x3410, 0x3409, 0x340A, 0x3410, 0x340B, 0x340C]
        self.assertEqual(list(convergence.clipped_canopies(3, 2, blocks, tree,
                                                           lambda p, inside: True)), [])

    def test_exposed_sides_do_not_depend_on_the_south_approach(self):
        clear = {(4, 3), (3, 4), (5, 4)}
        self.assertEqual(convergence.edge_mask((4, 4), clear.__contains__), 0b1011)

    def test_curbs_follow_corners_and_hedges_join_only_their_own_material(self):
        obstacles = {(0, 0): 'paving', (1, 0): 'paving', (1, 1): 'paving',
                     (2, 1): 'grass', (2, 2): 'grass', (3, 3): 'grass'}
        self.assertEqual(convergence.connected_obstacles(obstacles),
                         {(0, 0): convergence.EAST, (1, 0): convergence.WEST | convergence.SOUTH,
                          (1, 1): convergence.NORTH, (2, 1): convergence.SOUTH,
                          (2, 2): convergence.NORTH, (3, 3): 0})

    def test_wall_slots_keep_exterior_void_and_occupied_cells(self):
        void = {(x, 0) for x in range(7)} | {(0, 1), (2, 1), (3, 1), (4, 1), (6, 1)}
        slots = convergence.wall_slots(7, 3, void, {(3, 1)})
        self.assertEqual(slots, {(2, 1): ((1, 1), (5, 1)), (4, 1): ((1, 1), (5, 1))})

    def test_ice_stubs_require_level_ground_on_both_ends(self):
        blocks = [0x3200] * 25
        blocks[7] = blocks[8] = 0x3605
        blocks[16] = 0x3605
        blocks[21] = 0x2200
        self.assertEqual(list(convergence.ice_stubs(5, 5, blocks, 0x205, (0x200,), {(3, 1)})),
                         [((2, 1), 0x200)])

    def test_sunyshore_stocked_shelves_preserve_counter_and_exit(self):
        m = FixtureMap(11, 9, [0x3600] * 22 + [
            0x3218, 0x3219, 0x061A, 0x321B, 0x3219, 0x3219,
            0x321C, 0x321D, 0x321E, 0x321D, 0x321F,
        ] + [0x3201] * 55 + [0x3600] * 11,
            [((3, 7), {'dest_map': 'SUNYSHORE_CITY'})], occupied={(1, 3)})
        m.header = 'SUNYSHORE_CITY_MART'
        for p in ((2, 3), (10, 3), (0, 4), (1, 4), (2, 4)):
            m.blocks[m.index(p)] = 0x3622
        before = m.blocks.copy()
        self.assertEqual(solid_mart_shelves(m, None), 4)
        shelves = {(x, 2) for x in range(6, 10)}
        self.assertEqual(m.new_solids, shelves)
        self.assertEqual(m.block((6, 2)), 0x361C)
        self.assertEqual(m.block((7, 2)), 0x361D)
        self.assertEqual({divmod(i, m.width)[::-1] for i, w in enumerate(m.blocks) if w != before[i]}, shelves)
        self.assertEqual(solid_mart_shelves(m, None), 0)


class FixtureMap:
    def __init__(self, width, height, blocks, warps=(), occupied=(), attributes=None):
        self.width, self.height, self.blocks = width, height, blocks
        self.original = tuple(blocks)
        self.warps = dict(warps)
        self.occupied = set(occupied) | self.warps.keys()
        self.new_solids = set()
        self.tree_footprints = ()
        self.attributes = attributes or {}
        self.pictures = {}
        self.art = SimpleNamespace(generated_palettes={})
        self.art.add_palette = lambda colors: self.art.generated_palettes.update({10: colors})

    def inside(self, point):
        x, y = point
        return 0 <= x < self.width and 0 <= y < self.height

    def supports_fixture(self, point):
        return self.inside(point) and point not in self.occupied and self.block(point) & 0xC00

    def index(self, point):
        x, y = point
        return x + self.width * y

    def block(self, point):
        return self.blocks[self.index(point)]

    def attribute(self, number):
        return self.attributes.get(number, 0)

    attr = attribute

    def put(self, point, number):
        i = self.index(point)
        self.blocks[i] = self.blocks[i] & ~0x3FF | number

    def picture(self, point, image):
        self.pictures[point] = image
        i = self.index(point)
        attr = self.attribute(self.blocks[i] & 0x3FF)
        number = 0x2F0 + len(self.pictures)
        self.blocks[i] = self.blocks[i] & ~0x3FF | number
        self.attributes[number] = attr


@unittest.skipIf(Image is None, "Pillow is required to exercise artwork encoding")
class ConvergenceArtTests(unittest.TestCase):
    def test_ice_path_ridges_cover_every_lip_alias_and_keep_slide_behavior(self):
        for name, lips in convergence.ICE_LIPS.items():
            with self.subTest(floor=name):
                blocks = [0x3230] * len(lips) + [0x3400 | n for n in lips] + [0x3230] * len(lips)
                m = FixtureMap(len(lips), 3, blocks, attributes={0x230: 0x020, **dict.fromkeys(lips, 0x400)})
                count = convergence.ice_rims(m, lips, lambda m, p, im: m.picture(p, im), Image, ImageDraw.Draw)
                self.assertEqual(count, len(lips))
                for x in range(len(lips)):
                    self.assertEqual(m.block((x, 0)), 0x3230)
                    self.assertEqual(m.attribute(0x230), 0x020)
                    self.assertEqual(m.block((x, 1)) & 0xFC00, 0x3400)
                    self.assertEqual(m.attribute(m.block((x, 1)) & 0x3FF), 0x400)
                    ridge = m.pictures[(x, 1)]
                    self.assertLess(sum(sum(p[:3]) for p in ridge.getdata()) / 256, 430)
                    self.assertNotEqual(ridge.getpixel((3, 0)), ridge.getpixel((3, 6)))
                    self.assertNotEqual(ridge.getpixel((3, 15)), ridge.getpixel((3, 6)))

    def test_service_floor_aliases_get_trim_across_mart_and_center_templates(self):
        for name, floors in convergence.SERVICE_FLOORS.items():
            if name.endswith('2F'):
                continue
            with self.subTest(room=name):
                warps = [((0, 0), {'dest_map': 'ENTRANCE'})]
                m = FixtureMap(len(floors), 2, [0x3000 | floors[-1]] * len(floors)
                               + [0x3400 | n for n in floors], warps)
                counts = convergence.service_room(
                    m, floors, False, lambda m, p, im: m.picture(p, im), Image, ImageDraw.Draw)
                self.assertEqual(counts, {'service_room_trim': len(floors)})
                self.assertEqual(m.warps, dict(warps))
                self.assertEqual(m.blocks[:len(floors)], list(m.original[:len(floors)]))
                self.assertTrue(all(word & 0xC00 for word in m.blocks[len(floors):]))

    def test_center_upstairs_clears_outside_slabs_and_frames_solid_deck(self):
        m = FixtureMap(4, 3, [0x3202, 0x3202, 0x3202, 0x360C,
                              0x360C, 0x3400, 0x360C, 0x3400,
                              0x3602, 0x3202, 0x3602, 0x3202],
                       [((0, 0), {'dest_map': 'DOWN'})])
        m.border = [0] * 4
        counts = convergence.service_room(
            m, convergence.SERVICE_FLOORS['_PokemonCenter_2F'], True,
            lambda m, p, im: m.picture(p, im), Image, ImageDraw.Draw)
        self.assertEqual(counts, {'center_upstairs_padding': 4, 'center_upstairs_trim': 4})
        self.assertEqual(m.blocks[-4:], [0x3400, 0x3000, 0x3400, 0x3000])
        self.assertEqual(m.blocks[:3], [0x3202] * 3)
        self.assertLess(sum(m.pictures[(2, 1)].getpixel((0, 8))[:3]), 440)

    def test_gatehouse_connected_threshold_and_guard_desk_preserve_warps(self):
        warps = [((1, 0), {'dest_map': 'ROUTE', 'dest_warp_id': '0'}),
                 ((2, 0), {'dest_map': 'ROUTE', 'dest_warp_id': '1'})]
        m = FixtureMap(5, 3, [0x3400, 0x3208, 0x3208, 0x3400, 0x3204,
                              0x3603, 0x3204, 0x3204, 0x3605, 0x3204,
                              0x3400, 0x3603, 0x3605, 0x3400, 0x3604], warps)
        m.evidence, m.border = {'name': 'Example_Gatehouse'}, [0] * 4
        floor = Image.new('RGBA', (16, 16), '#cdc8b4')
        counts = convergence.gatehouse(m, lambda *_: floor, lambda m, p, im: m.picture(p, im),
                                      Image, ImageDraw.Draw)
        self.assertEqual(counts['gatehouse_padding'], 3)
        self.assertEqual(counts['gatehouse_desks'], 1)
        self.assertEqual(counts['gatehouse_mat_triggers'], 2)
        self.assertEqual(m.warps, dict(warps))
        self.assertEqual([w & 0xFC00 for w in m.blocks], [w & 0xFC00 for w in m.original])
        left, right = m.pictures[(1, 0)], m.pictures[(2, 0)]
        self.assertEqual(left.crop((15, 3, 16, 13)).tobytes(), right.crop((0, 3, 1, 13)).tobytes())
        self.assertNotEqual(left.getpixel((15, 7)), floor.getpixel((15, 7)))

    def test_all_chateau_room_names_are_dispatched_to_wood_and_solid_furniture(self):
        def room(name):
            floor = 0x321E
            row = [floor] * 8
            island = [floor, 0x3600, 0x3600, 0x3600, 0x3600, 0x3600, 0x3600, floor]
            m = FixtureMap(8, 7, row * 2 + island * 4 + row, [
                ((4, 1), {'dest_map': 'UPSTAIRS'}), ((4, 6), {'dest_map': 'FOREST'})
            ])
            m.header = name
            return m

        maps = {name: room(name) for name in ('OLD_CHATEAU', 'OLD_CHATEAU_DINING_AREA',
                                             'OLD_CHATEAU_CORRIDOR', 'OLD_CHATEAU_BACK_EAST_ROOM')}
        counts = converge_terrain(maps, Artwork())
        self.assertEqual(counts['chateau_rooms'], len(maps))
        self.assertEqual(counts['chateau_banquet_table'], 12)
        self.assertEqual(counts['chateau_banquet_chairs'], 12)
        for m in maps.values():
            self.assertEqual(m.art.generated_palettes[10], CHATEAU_COLORS)
            self.assertEqual([w & 0xFC00 for w in m.blocks], [w & 0xFC00 for w in m.original])
            self.assertGreaterEqual(len(set(m.pictures[(0, 0)].getdata())), 4)
            self.assertLess(max(max(p[:3]) for p in m.pictures[(0, 0)].getdata()), 135)
            self.assertEqual(len(m.warps), 2)
        main = maps['OLD_CHATEAU']
        self.assertNotEqual(main.pictures[(4, 1)].tobytes(), main.pictures[(4, 6)].tobytes())
        dining = maps['OLD_CHATEAU_DINING_AREA']
        self.assertNotEqual(dining.pictures[(2, 2)].tobytes(), dining.pictures[(2, 3)].tobytes())
        for x in range(1, 7):
            for y in (2, 5):
                self.assertNotEqual(dining.pictures[(x, y)].tobytes(), dining.pictures[(0, 0)].tobytes())

    def test_rocky_rim_paints_all_selected_sides(self):
        image = Image.new('RGBA', (16, 16), '#ab9b88')
        rim = convergence.stone_edge(image, ImageDraw.Draw, 0b1011, ('#493d37', '#786456', '#b9a088'))
        for p in ((7, 0), (15, 7), (0, 7)):
            self.assertNotEqual(rim.getpixel(p), (171, 155, 136, 255))
        self.assertEqual(rim.getpixel((7, 15)), (171, 155, 136, 255))

    def test_bridge_threshold_faces_its_landward_end(self):
        art = Artwork()
        east = bridge_threshold(art, True, 1, True, True)
        west = bridge_threshold(art, True, -1, True, True)
        self.assertNotEqual(east.getpixel((15, 7)), west.getpixel((15, 7)))
        self.assertEqual(east.getpixel((15, 7)), west.getpixel((0, 7)))

    def test_solid_encounter_grass_alias_changes_without_collision_changes(self):
        class Route:
            outside, width, height, theme, header = True, 2, 2, 'Route', 'ROUTE_TEST'
            primary = object()
            art = SimpleNamespace(bank=object())

            def __init__(self):
                self.blocks = [0x3415, 0x3015, 0x3441, 0x3014]
                self.border = [0x340F] * 4

            def picture(self, point, image):
                i = point[0] + self.width * point[1]
                self.blocks[i] = (self.blocks[i] & ~0x3FF) | 0x244

        def render(primary, secondary, number):
            return Image.new('RGBA', (16, 16), '#7a9956' if number in (0x15, 0x41) else '#a7bc6c')

        route = Route()
        art = SimpleNamespace(render=render, draw=ImageDraw.Draw)
        self.assertEqual(converge_terrain({'route': route}, art), {'solid_grass': 2, 'canopy_borders': 1})
        self.assertEqual(route.blocks, [0x3644, 0x3015, 0x3644, 0x3014])
        self.assertEqual(route.border, [0x340F, 0x3410, 0x3412, 0x3413])

    def test_hearthome_keeps_the_runtime_tile_and_separates_static_walls(self):
        class Room:
            primary = object()
            art = SimpleNamespace(bank=object(), picture=lambda image, attr: 0x231)

            def __init__(self):
                self.blocks = [0x3601, 0x3201, 0x3200]
                self.width = len(self.blocks)

            def attribute(self, number):
                return 0x800

            def put(self, point, number):
                self.blocks[point[0]] = (self.blocks[point[0]] & ~0x3FF) | number

        rooms = {name: Room() for name in FANTINA}
        art = SimpleNamespace(image=Image, draw=ImageDraw.Draw,
                              render=lambda *args: Image.new('RGBA', (16, 16), 'yellow'))
        with patch('tools.ds_to_gba.sinnoh_landmarks_m5.redraw') as redraw:
            hearthome_shadow(rooms, art)
        m, _, number, graphic = redraw.call_args.args
        self.assertIs(m, rooms[FANTINA[0]])
        self.assertEqual(number, 0x201)
        self.assertTrue(all(max(p[:3]) <= 110 for p in graphic.getdata()))
        self.assertGreater(len(set(graphic.getdata())), 1)
        self.assertTrue(all(m.blocks == [0x3631, 0x3201, 0x3200] for m in rooms.values()))

    def test_connected_curb_and_hedge_art_reach_the_tile_join(self):
        for material in ('grass', 'paving'):
            base = Image.new('RGBA', (16, 16), 'white')
            end = convergence.connected_obstacle(base.copy(), ImageDraw.Draw, material, convergence.EAST)
            corner = convergence.connected_obstacle(base.copy(), ImageDraw.Draw, material,
                                                    convergence.WEST | convergence.SOUTH)
            self.assertEqual([end.getpixel((15, y)) for y in range(16)],
                             [corner.getpixel((0, y)) for y in range(16)])
            self.assertEqual(end.getpixel((0, 7)), base.getpixel((0, 7)))
            self.assertNotEqual(corner.getpixel((7, 15)), base.getpixel((7, 15)))

    def test_office_trim_keeps_open_floor_and_collision(self):
        m = FixtureMap(3, 2, [0x3606, 0x3206, 0x3607, 0x3204, 0x3204, 0x360F],
                       occupied={(0, 0)}, warps=[((2, 0), {'dest_map': 'OTHER'})])
        native = Image.new('RGBA', (16, 16), '#abdadc')
        counts = convergence.johto_partitions('RadioTower_1F', m, lambda *args: native,
                                              lambda m, p, im: m.picture(p, im), Image, ImageDraw.Draw)
        self.assertEqual(counts, {'office_partitions': 1})
        self.assertEqual(m.block((1, 0)), 0x3206)
        self.assertEqual(m.block((0, 0)) & 0xFC00, 0x3400)
        self.assertNotEqual(m.pictures[(0, 0)].tobytes(), native.tobytes())

    def test_gym_backing_closes_black_channels_and_half_tiles(self):
        goldenrod = FixtureMap(4, 3, [0x3201, 0x360A, 0x360A, 0x3201] * 3,
                               [((0, 1), {'dest_map': 'TOWN'})])
        put = lambda m, p, graphic: m.picture(p, graphic)
        self.assertEqual(convergence.goldenrod_partitions(goldenrod, put, Image, ImageDraw.Draw), 6)
        west, east = goldenrod.pictures[(1, 1)], goldenrod.pictures[(2, 1)]
        self.assertEqual(west.tobytes(), east.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())
        self.assertGreater(min(min(p[:3]) for p in west.getdata()), 0)
        self.assertEqual(goldenrod.block((0, 1)), 0x3201)
        self.assertEqual(goldenrod.block((1, 1)) & 0xFC00, 0x3400)

        olivine = FixtureMap(4, 3, [0x3600, 0x3603, 0x3603, 0x3202,
                                   0x3600, 0x3603, 0x3601, 0x3202,
                                   0x3600, 0x3603, 0x3603, 0x3202])
        half = Image.new('RGBA', (16, 16), '#839da0')
        half.paste('black', (0, 0, 8, 16))
        native = {0x200: Image.new('RGBA', (16, 16), 'black'), 0x201: half}
        self.assertEqual(convergence.olivine_backing(
            olivine, lambda _, n: native[n], put, Image, ImageDraw.Draw, lambda p: p[0] == 3), 1)
        backing = olivine.pictures[(2, 1)]
        self.assertGreater(min(min(p[:3]) for p in backing.getdata()), 0)
        self.assertEqual(backing.crop((8, 0, 16, 16)).tobytes(), half.crop((8, 0, 16, 16)).tobytes())
        self.assertEqual(olivine.block((0, 1)), 0x3600)
        self.assertEqual(olivine.block((2, 1)) & 0xFC00, 0x3400)

    def test_detached_wood_is_void_and_occupied_room_keeps_its_trim(self):
        for name, board in (('SproutTower_1F', 0x204), ('SproutTower_2F', 0x203),
                            ('SproutTower_3F', 0x203), ('BlackthornCity_MoveReminderHouse', 0x20A)):
            with self.subTest(name=name):
                m = FixtureMap(6, 3, [0x3600] * 6 + [
                    0x3600, 0x3000 | board, 0x3000 | board, 0x3600, 0x3000 | board, 0x3400 | board,
                ] + [0x3600] * 6, [((1, 1), {'dest_map': 'ENTRANCE'})])
                floor = Image.new('RGBA', (16, 16), '#d8a170')
                self.assertEqual(convergence.wooden_room(
                    name, m, lambda *_: floor, lambda m, p, im: m.picture(p, im), ImageDraw.Draw),
                    {'detached_planks': 2, 'timber_edges': 1})
                self.assertEqual(m.block((1, 1)), 0x3000 | board)
                self.assertEqual(m.block((4, 1)), 0x3000)
                self.assertEqual(m.block((5, 1)), 0x3400)
                self.assertEqual(m.pictures[(3, 1)].getpixel((7, 7)), floor.getpixel((7, 7)))
                self.assertNotEqual(m.pictures[(3, 1)].getpixel((15, 7)), floor.getpixel((15, 7)))
                self.assertEqual(m.block((3, 1)) & 0xFC00, 0x3400)

    def test_aaron_room_stone_and_runner_keep_battle_lane_and_warps(self):
        warps = [((8, 2), {'dest_map': 'UP'}), ((8, 11), {'dest_map': 'DOWN'})]
        m = FixtureMap(16, 13, [0x3600] * 32 + [0x3600, *([0x3200] * 14), 0x3600] * 10
                       + [0x3600] * 16, warps, occupied={(7, 5), (8, 5)})
        m.header = 'POKEMON_LEAGUE_AARON_ROOM'
        art = Artwork()
        league_room(Scene(m, art), m.header, (6, 12))
        self.assertEqual({p: m.block(p) for p in m.warps}, {p: 0x3200 for p in m.warps})
        self.assertTrue(all(not m.block((8, y)) & 0xC00 for y in range(2, 12)))
        self.assertEqual(m.pictures[(5, 5)].getpixel((8, 8))[:3], FOREST_STONE[1])
        self.assertEqual(m.pictures[(7, 5)].getpixel((8, 8))[:3], FOREST_WEAVE[1])
        self.assertNotEqual(m.pictures[(6, 5)].tobytes(), m.pictures[(6, 6)].tobytes())

    def test_adjacent_cave_warps_share_one_stair_and_keep_their_destinations(self):
        warps = {(1, 1): {'dest_map': 'CAVE', 'dest_warp_id': 1},
                 (2, 1): {'dest_map': 'CAVE', 'dest_warp_id': 2},
                 (3, 1): {'dest_map': 'CAVE', 'dest_warp_id': 3},
                 (4, 1): {'dest_map': 'TOWN', 'dest_warp_id': 0}}
        m = FixtureMap(6, 3, [0x3601] * 6 + [0x3601] + [0x3202] * 4 + [0x3601]
                       + [0x3203] * 6, warps.items(), attributes={0x202: 0x61})
        art = Artwork()
        art.ground = lambda *_: Image.new('RGBA', (16, 16), '#ac8c68')
        before = m.blocks.copy()
        self.assertEqual(merge_cave_ladders(m, art), 1)
        self.assertEqual(set(m.pictures), {(1, 1), (2, 1), (3, 1)})
        self.assertEqual(len({im.tobytes() for im in m.pictures.values()}), 3)
        self.assertEqual(m.warps, warps)
        self.assertEqual([w & 0xFC00 for w in m.blocks], [w & 0xFC00 for w in before])
        self.assertTrue(all(m.attribute(m.block(p) & 0x3FF) == 0x61 for p in warps))

    def test_westward_jump_ridge_faces_the_east_approach(self):
        dirt = Image.new('RGBA', (16, 16), '#ab9b88')
        ledge = cave_jump_image(dirt, ImageDraw.Draw, 1)
        self.assertNotEqual(ledge.getpixel((15, 7)), dirt.getpixel((15, 7)))
        self.assertEqual(ledge.getpixel((0, 7)), dirt.getpixel((0, 7)))

    def test_distortion_platform_keeps_void_switch_and_warp(self):
        m = FixtureMap(4, 4, [0x3605] * 4 + [0x3200, 0x3204, 0x3200, 0x3206]
                       + [0x3200] * 4 + [0x3605] * 4, [((3, 1), {'dest_map': 'NEXT'})])
        art = Artwork()
        distortion_platform(Scene(m, art))
        self.assertEqual(m.block((1, 1)), 0x3204)
        self.assertEqual(m.block((3, 1)), 0x3206)
        self.assertTrue(all(m.pictures[(x, 0)].tobytes() == tile(art, 'void').tobytes() for x in range(4)))
        self.assertNotEqual(m.pictures[(0, 1)].getpixel((7, 1)), m.pictures[(0, 1)].getpixel((7, 8)))

    def test_distortion_seals_only_appear_on_unoccupied_interior_stone(self):
        m = FixtureMap(18, 9, [0x3200] * (18 * 9), occupied={(9, 5)})
        m.header = "DISTORTION_WORLD_B7F"
        art = Artwork()
        distortion_platform(Scene(m, art))
        for x, inlay in ((9, 0), (15, 2)):
            expected = dimensional_stone(art, (x + 10) % 3, 0, inlay=inlay)
            self.assertEqual(m.pictures[x, 5].tobytes(), expected.tobytes())
        self.assertNotEqual(m.pictures[9, 5].tobytes(), m.pictures[15, 5].tobytes())

    def test_galactic_corridor_keeps_teleporter_and_draws_solid_tech_wall(self):
        m = FixtureMap(3, 3, [0x3600] * 3 + [0x3202, 0x320F, 0x3202] + [0x3600] * 3,
                       [((1, 1), {'dest_map': 'NEXT'})])
        art = Artwork()
        galactic_corridors(Scene(m, art))
        self.assertEqual(m.block((1, 1)), 0x320F)
        self.assertEqual(m.block((0, 0)) & 0xFC00, 0x3400)
        self.assertIn((0, 1), m.pictures)
        self.assertNotEqual(m.pictures[(0, 0)].tobytes(), m.pictures[(0, 1)].tobytes())

    def test_league_elevator_centers_deck_and_retains_lift_behavior(self):
        m = FixtureMap(9, 7, [0x3611] * 9 + [0x3611, *([0x3214] * 7), 0x3611] * 5 + [0x3611] * 9,
                       [((4, 1), {'dest_map': 'UP'}), ((4, 5), {'dest_map': 'DOWN'})],
                       attributes={0x213: 0x61})
        for point in m.warps:
            m.blocks[m.index(point)] = 0x3213
        art = Artwork()
        league_elevator(Scene(m, art))
        self.assertEqual(m.block((4, 1)), 0x3213)
        self.assertEqual(m.attribute(m.block((4, 5)) & 0x3FF), 0x61)
        self.assertEqual(m.pictures[(3, 4)].tobytes(),
                         m.pictures[(5, 4)].transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())
        self.assertEqual(m.pictures[(0, 3)].tobytes(),
                         m.pictures[(8, 3)].transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes())

    def test_magnet_train_station_trims_solid_concourse_cells(self):
        from tools.ds_to_gba import johto_landmarks_m5 as jlm

        blocks = [0x360A] * (32 * 32)
        for y in range(3, 19):
            for x in range(2, 19):
                blocks[y * 32 + x] = 0x320A
        solid_cells = [(7, 6), (5, 6), (3, 11), (3, 12), (3, 15), (13, 13), (13, 14)]
        for x, y in solid_cells:
            blocks[y * 32 + x] = 0x360C if (x, y) == (7, 6) else 0x360A
        for x, y in ((9, 11), (9, 12), (12, 13), (12, 14), (9, 15), (9, 16), (3, 16), (4, 16)):
            blocks[y * 32 + x] = 0x360A

        def put(p, num):
            i = p[1] * 32 + p[0]
            m.blocks[i] = (m.blocks[i] & ~0x3FF) | num

        m = SimpleNamespace(
            width=32, height=32, blocks=list(blocks), original=tuple(blocks),
            warps=set(), occupied=set(), index=lambda p: p[1] * 32 + p[0],
            put=put,
        )
        stamped = {}
        scene = jlm.Scene(
            m,
            original=lambda num: Image.new('RGBA', (16, 16), '#bec9ce'),
            put=lambda mp, p, img, **kw: stamped.__setitem__(p, img.copy()),
            seam_cells=set(),
            image=Image,
            draw=ImageDraw,
        )
        jlm.station(scene)
        walkable = stamped[(8, 12)].tobytes()
        for p in solid_cells:
            self.assertIn(p, stamped)
            self.assertNotEqual(stamped[p].tobytes(), walkable, f'solid concourse {p} looked walkable')
        for p in ((20, 14), (31, 31), (12, 20), (0, 0)):
            self.assertNotIn(p, stamped)
            self.assertEqual(m.blocks[p[1] * 32 + p[0]] & 0x3FF, 0)
        self.assertEqual([w & 0xFC00 for w in m.blocks], [w & 0xFC00 for w in blocks])

    def test_incomplete_canopies_flags_clipped_crowns_and_keeps_alternative_complete_crowns(self):
        canopy = (0x118, 0x123, 0x12E, 0x139)
        alts = ((0x1A6, 0x202), (0x1A7,), (0x1A9, 0x204), (0x1A8,))
        # 6x4 map:
        # (0,0)-(1,1): complete standard crown
        # (2,0)-(3,1): complete alternative crown (0x1A6, 0x1A7, 0x12E, 0x139)
        # (4,0)-(5,1): complete Ecruteak autumn/green crown (0x202, 0x123, 0x204, 0x139)
        # (0,2)-(1,3): clipped by lantern (0x22A) on lower half
        # (2,2)-(3,3): clipped by fence (0x261) on right half
        # (4,2)-(5,3): non-canopy tiles
        blocks = [
            0x0D18, 0x0D23, 0x0DA6, 0x0DA7, 0x0E02, 0x0D23,
            0x0D2E, 0x0D39, 0x0D2E, 0x0D39, 0x0E04, 0x0D39,
            0x0D18, 0x0D23, 0x0D18, 0x0E61, 0x0C7B, 0x0C7B,
            0x0E2A, 0x0E2A, 0x0D2E, 0x0E61, 0x0C7B, 0x0C7B,
        ]
        found = list(convergence.incomplete_canopies(6, 4, blocks, canopy, alts))
        self.assertEqual(found, [(0, 2), (1, 2), (2, 2), (2, 3)])

    def test_converge_terrain_heals_clipped_sinnoh_forest_and_snow_canopies(self):
        class Area:
            outside, width, height = True, 4, 2
            primary = object()
            art = SimpleNamespace(bank=object())

            def __init__(self, header, theme, blocks):
                self.header, self.theme, self.blocks = header, theme, list(blocks)
                self.border = [0x340F] * 4

            def supports_fixture(self, point):
                return bool(self.blocks[point[0] + self.width * point[1]] & 0xC00)

            def picture(self, point, image):
                i = point[0] + self.width * point[1]
                self.blocks[i] = (self.blocks[i] & ~0x3FF) | 0x255

        route207 = Area('ROUTE_207', 'Route', [
            0x340F, 0x3410, 0x340F, 0x3410,
            0x3014, 0x3014, 0x3412, 0x3413,
        ])
        acuity = Area('LAKE_ACUITY', 'Snow', [
            0x3600, 0x3601, 0x3600, 0x3601,
            0x3602, 0x3056, 0x3602, 0x3603,
        ])
        art = SimpleNamespace(
            render=lambda p, s, n: Image.new(
                'RGBA', (16, 16),
                '#558833' if n == 0x15 else ('#b8cad8' if n == 0x56 else f'#{n & 0xFF:02x}9956'),
            ),
            draw=ImageDraw.Draw,
        )
        counts = converge_terrain({'r': route207, 'a': acuity}, art)
        self.assertEqual(counts['clipped_trees'], 5)
        self.assertEqual(route207.blocks[:2], [0x3655, 0x3655])
        self.assertEqual(route207.blocks[2:4], [0x340F, 0x3410])
        self.assertEqual([acuity.blocks[0], acuity.blocks[1], acuity.blocks[4]], [0x3655, 0x3655, 0x3655])
        self.assertEqual([acuity.blocks[2], acuity.blocks[3], acuity.blocks[6], acuity.blocks[7]],
                         [0x3600, 0x3601, 0x3602, 0x3603])

    def test_stone_gate_uses_grass_backing_instead_of_underlying_tree_canopy(self):
        from tools.ds_to_gba import johto_landmarks_m5 as jlm

        blocks = [0x347B] * (6 * 6)
        blocks[2 * 6 + 2] = 0x3518  # underlying tree TL under arch center
        blocks[2 * 6 + 3] = 0x3523  # underlying tree TR under arch right
        m = SimpleNamespace(
            width=6, height=6, blocks=list(blocks), original=tuple(blocks),
            warps=set(), occupied=set(), index=lambda p: p[1] * 6 + p[0],
        )
        stamped = {}
        grass_rgb = (136, 201, 142, 255)
        tree_rgb = (255, 0, 255, 255)
        scene = jlm.Scene(
            m,
            original=lambda num: Image.new('RGBA', (16, 16), grass_rgb if num == 0x7B else tree_rgb),
            put=lambda mp, p, img, **kw: stamped.__setitem__(p, img.copy()),
            seam_cells=set(),
            image=Image,
            draw=ImageDraw,
        )
        jlm.stone_gate(scene, 1, 1)
        # Open archway center pixel at (2, 2) must show grass backing, never underlying tree pixels.
        self.assertEqual(stamped[(2, 2)].getpixel((8, 12)), grass_rgb)
        for point in ((2, 2), (3, 2)):
            self.assertNotIn(tree_rgb, stamped[point].getdata())
