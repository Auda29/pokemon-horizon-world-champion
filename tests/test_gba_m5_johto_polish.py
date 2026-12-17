"""Asset-free contracts for the M5 Johto art pass."""

from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

try:
    from PIL import Image, ImageDraw
except ModuleNotFoundError:
    Image = None

from tools.ds_to_gba import johto_landmarks_m5 as landmarks, johto_polish_m5 as polish
from tools.ds_to_gba.johto import MB_COUNTER


class JohtoPolishTests(unittest.TestCase):
    def test_warp_groups_cover_the_audit(self):
        audit = (Path(__file__).resolve().parents[1] / "docs/gba-m5-5-johto-audit.md").read_text()
        expected = {}
        for number, name, coords in re.findall(r"^\| `J-(\d+)` \| `(\w+)` \| ([^|]+)", audit, re.M):
            expected[int(number)] = name, {
                (int(x), int(y)) for x, y in re.findall(r"\((\d+),(\d+)\)", coords)
            }

        gates = []
        for name, groups in polish.GATES:
            points = {(x, y) for x, y, _ in groups}
            points.update((x + 1, y) if direction in "NS" else (x, y + 1)
                          for x, y, direction in groups)
            if name == "IlexForest":
                points.update(((12, 18), (13, 18)))
            gates.append((name, points))
        vertical = [(name, {point for flight in flights for point in flight})
                    for name, flights in polish.VERTICAL]
        exits = [(name, {point}) for name, point in polish.EXITS]
        for number, entry in enumerate([*gates, *vertical, *exits], 1):
            self.assertEqual(entry, expected[number], f"J-{number:03}")
        for number, (name, points) in enumerate(polish.DOORS, 111):
            self.assertEqual((name, set(points)), expected[number])
        for number, (name, points, _, _) in enumerate(polish.SEAMS, 118):
            self.assertEqual((name, set(points)), expected[number])
        for number, name in enumerate((*polish.ROOMS, *polish.PERIMETERS), 42):
            self.assertEqual(name, expected[number][0])

    def test_room_flood_preserves_separate_warp_components(self):
        # The bottom strip has open collision in the old layout, but cannot be
        # reached by either active entrance.
        width = 5
        solid = 0x3400
        floor = 0x3203
        blocks = [
            floor, floor, solid, floor, floor,
            floor, solid, solid, solid, floor,
            solid, solid, solid, solid, solid,
            floor, floor, floor, floor, floor,
        ]
        self.assertEqual(polish.floor_component(width, blocks, [(0, 0), (4, 1)]),
                         {(0, 0), (0, 1), (1, 0), (3, 0), (4, 0), (4, 1)})

    def test_floor_rank_covers_basements_and_landings(self):
        self.assertLess(polish.floor_rank("MAP_JOHTO_ROCKET_HQ_B3F"),
                        polish.floor_rank("MAP_JOHTO_ROCKET_HQ_B2F"))
        self.assertLess(polish.floor_rank("MAP_JOHTO_RADIO_TOWER_5F"),
                        polish.floor_rank("MAP_JOHTO_RADIO_TOWER_OBSERVATION_DECK"))
        self.assertLess(polish.floor_rank("MAP_JOHTO_ROCKET_HQ_B1F"),
                        polish.floor_rank("MAP_JOHTO_MAHOGANY_TOWN_MART"))

    def test_perimeter_cliff_fringe_does_not_slice_trees(self):
        complete = {(x, y) for x in (4, 5) for y in (0, 1)}
        lower_halves_only = {(x, 1) for x in range(6, 10)}
        self.assertEqual(set(polish.complete_tree_footprints(complete | lower_halves_only)), complete)

    @unittest.skipIf(Image is None, "Pillow is required to exercise landmark painting")
    def test_landmark_collision_follows_the_painted_footprints(self):
        def rectangle(left, top, right, bottom):
            return {(x, y) for x in range(left, right + 1) for y in range(top, bottom + 1)}

        shrine = rectangle(15, 53, 17, 55)
        cave_edges = {(3, 1), (5, 1)}
        cases = (
            ("IlexForest", landmarks.ilex_shrine, shrine, shrine,
             rectangle(14, 52, 18, 56) - shrine, set()),
            ("Route39", landmarks.moomoo_farm, set(),
             rectangle(5, 12, 6, 12) | rectangle(9, 12, 16, 12) | rectangle(4, 13, 4, 19)
             | rectangle(5, 23, 8, 23) | rectangle(14, 23, 19, 23) | rectangle(18, 19, 18, 25),
             rectangle(7, 11, 8, 13) | rectangle(9, 22, 10, 24), set()),
            ("Route34_DayCare", landmarks.day_care, set(), rectangle(1, 9, 3, 9),
             {(2, 10), (3, 10), (3, 11), (3, 12)}, {(3, 12)}),
            ("OlivineCity", landmarks.olivine_harbor, set(),
             rectangle(17, 49, 18, 51) | rectangle(28, 49, 29, 51),
             {(16, 50), (19, 50), (27, 50), (30, 50), (23, 52)}, {(23, 52)}),
            ("OlivineLighthouse_Exterior", landmarks.lighthouse_balcony,
             rectangle(5, 12, 11, 12) - {(8, 12)},
             rectangle(2, 12, 2, 15) | rectangle(14, 12, 14, 15) | rectangle(2, 16, 14, 16)
             | rectangle(3, 12, 4, 12) | rectangle(12, 12, 13, 12),
             rectangle(3, 13, 13, 15) | {(8, 12)}, {(8, 12)}),
            ("Route28_Link", landmarks.route28_cave_arch, rectangle(3, 0, 5, 0),
             cave_edges, {(4, 1), (4, 2), (5, 2)}, {(4, 1)}),
        )
        for name, paint, initial_solid, solid, open_floor, warps in cases:
            with self.subTest(map=name):
                map_ = object.__new__(polish.Map)
                map_.width = map_.height = 64
                map_.path = map_.event_path = name
                map_.evidence = {"name": name}
                map_.blocks = [0x307B] * (map_.width * map_.height)
                for point in initial_solid:
                    map_.blocks[map_.index(point)] |= 0x400
                map_.original = tuple(map_.blocks)
                map_.warps = warps
                map_.occupied = set(warps)
                map_.events = {"object_events": []}
                behaviors = {}

                def put(m, point, image, *, common, water, behavior):
                    m.put(point, 0x200)
                    behaviors[point] = behavior

                background = Image.new("RGBA", (16, 16), "#abc078")
                scene = landmarks.Scene(map_, Image, ImageDraw, put, lambda _: background, set())
                paint(scene)

                self.assertLessEqual(solid, scene.changed)
                self.assertEqual(
                    {point for point in scene.changed if map_.blocks[map_.index(point)] & 0xC00 == 0xC00},
                    solid,
                )
                for point in solid:
                    self.assertEqual(map_.blocks[map_.index(point)], 0x3E00, point)
                for point in open_floor:
                    self.assertEqual(map_.blocks[map_.index(point)] & 0xFC00, 0x3000, point)
                if name == "Route34_DayCare":
                    self.assertEqual({point for point, behavior in behaviors.items()
                                      if behavior == MB_COUNTER}, solid)

    @unittest.skipUnless(shutil.which("cc"), "a C compiler is required for the fieldmap fixture")
    def test_dry_coastal_corner_continues_horizontal_tree_parity(self):
        with TemporaryDirectory() as temporary:
            tree = Path(temporary)
            (tree / "src").mkdir()
            source = tree / "src/fieldmap.c"
            source.write_text("""
#include <assert.h>
typedef int s32;
typedef unsigned short u16;
typedef unsigned u32;
#define HORIZON_M5_WORLD 1
#define MAP_OFFSET 7
#define MAPGRID_UNDEFINED 65535
#define MAPGRID_METATILE_ID_MASK 1023
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
enum { LAYOUT_FIXTURE = 1 };
static const u16 border[] = {50, 50, 50, 50, 11, 13, 12, 14, 11, 13, 50, 50, 50, 50, 50, 50};
static const struct MapLayout { s32 width, height; const u16 *border; } layout = {3, 5, border};
static const struct { const struct MapLayout *mapLayout; int mapLayoutId; } gMapHeader = {&layout, 1};
#define GetBorderBlockAt(x, y) 50
#define AreCoordsWithinMapGridBounds(x, y) 0
u32 MapGridGetMetatileIdAt(s32 x, s32 y)
{
    u16 block = MAPGRID_UNDEFINED;
    if (block == MAPGRID_UNDEFINED)
        return GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK;
    return block;
}
int main(void)
{
    assert(MapGridGetMetatileIdAt(9, 6) == 13);
    assert(MapGridGetMetatileIdAt(10, 6) == 14);
    assert(MapGridGetMetatileIdAt(11, 6) == 13);
    assert(MapGridGetMetatileIdAt(6, 5) == 12);
    assert(MapGridGetMetatileIdAt(5, 5) == 11);
    assert(MapGridGetMetatileIdAt(10, 12) == 50);
}
""")
            polish.install_border_rendering(tree, ("LAYOUT_FIXTURE",), (11, 12, 13, 14), 50)
            binary = tree / "fieldmap"
            subprocess.run(["cc", str(source), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)

    @unittest.skipIf(Image is None, "Pillow is required to exercise native image packing")
    def test_shared_allocation_reuses_indices_and_preserves_warp_behavior(self):
        palette = ((0, 0, 0), (80, 120, 160), *((240, 240, 240),) * 14)

        def make_bank(metatiles):
            return SimpleNamespace(
                source="synthetic", palettes={0: palette}, tiles=[polish.BLANK_TILE] * 512,
                cells=[(0,) * 8] * metatiles, attributes=[0] * metatiles, dirty=False,
            )

        a, b = make_bank(3), make_bank(7)
        allocation = polish.Allocation([a, b], 0, [a, b], reserved={1, 2})
        art = Image.new("RGBA", (16, 16), (80, 120, 160, 255))
        cell = allocation.picture(art, 0x61)
        self.assertEqual(cell, 7)
        self.assertEqual(allocation.picture(art, 0x61), cell)
        self.assertEqual(a.cells[cell], (3,) * 4 + (0,) * 4)
        self.assertEqual(a.cells[cell], b.cells[cell])
        self.assertEqual(a.tiles[3], b.tiles[3])
        self.assertEqual(a.attributes[cell], 0x1061)
        self.assertTrue(a.dirty and b.dirty)
