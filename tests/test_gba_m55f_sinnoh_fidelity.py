"""Asset-free regression tests for M5 Sinnoh signature art."""

from collections import Counter
from pathlib import Path
import re
from struct import pack
from tempfile import TemporaryDirectory
import unittest

from tools.ds_to_gba import sinnoh_fidelity_m5 as fidelity
from tools.ds_to_gba import sinnoh_polish_m5 as polish
from tools.ds_to_gba.native_assembly import GENERAL_ANIMATION_RANGES
from tools.ds_to_gba.tilesets import BLANK_PALETTE, BLANK_TILE
from tests.test_gba_m5_sinnoh_polish import FixtureBank, staged_map

try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None


ROOT = Path(__file__).resolve().parents[1]
FLOOR = 0x3200
SOLID = 0x3600
RAMP = tuple((index * 17,) * 3 for index in range(16))


def bank(path, *, count=64, palettes=range(6)):
    return FixtureBank(
        source=path / "tiles.png", tiles=[BLANK_TILE, bytes([5] * 64)] + [BLANK_TILE] * 510,
        cells=[(1,) * 4 + fidelity.EMPTY] * count, attributes=[0x1800] * count,
        palettes={i: RAMP if i in palettes else BLANK_PALETTE for i in range(13)}, dirty=False,
    )


def write_mud_land(directory, footprint):
    for chunk, name in enumerate(fidelity.MUD_LAND_PATHS):
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        words = [footprint.get((x + 32 * chunk, y), 0) for y in range(32) for x in range(32)]
        path.write_bytes(pack("<4I1024H", 2048, 0, 0, 0, *words))


class SinnohFidelityContracts(unittest.TestCase):
    def test_findings_cover_the_eight_gym_entrances_and_shared_budgets(self):
        findings = {finding: (maps, limits) for finding, maps, limits in fidelity.FINDINGS}
        self.assertEqual(list(findings), [f"SF-{i:02}" for i in range(1, 17)])
        self.assertEqual(len(set(findings["SF-11"][0])), 8)
        self.assertLessEqual(sum(limits[0] for _, limits in findings.values()), 49)
        self.assertLessEqual(sum(findings[f"SF-{i:02}"][1][2]
                                 for i in (1, 5, 7, 8, 9, 10, 14, 15, 16)), 60)
        self.assertEqual(findings["SF-08"][1][0], 4)
        self.assertEqual(findings["SF-16"][1][0], 0)

    def test_windworks_uses_a_map_local_secondary_animation_hook(self):
        source = (ROOT / "engine/gba/horizon_gba_m5.c").read_text()
        self.assertIn("return CurrentMap() == MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE;", source)
        patch = (ROOT / "patches/gba/11_world_championship_m5.patch").read_text()
        hook = patch.split("diff --git a/src/tileset_anims.c", 1)[1]
        self.assertIn("+#ifdef HORIZON_M5_WORLD", hook)
        self.assertIn("sSecondaryTilesetAnimCallback == NULL && HorizonM5_WindworksRotorEnabled()", hook)
        self.assertIn("AppendTilesetAnimToBuffer(pixels", hook)
        self.assertNotIn("sPrimaryTilesetAnimCallback =", hook)
        for legacy in (ROOT / "patches/gba").glob("0*.patch"):
            self.assertNotIn("HorizonM5_Windworks", legacy.read_text())

    def test_overflow_reserves_an_exclusive_contiguous_run_in_each_primary(self):
        first, second = bank(Path("first")), bank(Path("second"))
        first.tiles[2] = bytes([3] * 64)
        second.cells[0] = (3,) + (0,) * 7
        pool = polish.PrimaryOverflow([first, second], [first, second])
        tile = bytes([11] * 64)
        slots = [pool.reserve(tile) for _ in range(4)]
        self.assertEqual(slots, [4, 5, 6, 7])
        self.assertTrue(all(first.tiles[i] == second.tiles[i] == tile for i in slots))
        self.assertEqual(first.tiles[2], bytes([3] * 64))
        self.assertEqual(second.tiles[2], BLANK_TILE)
        self.assertNotIn(pool.tile(tile) & polish.MASK, slots)
        anim = {i for reservation in GENERAL_ANIMATION_RANGES
                for i in range(reservation.first_tile, reservation.first_tile + reservation.tile_count)}
        self.assertTrue(anim.isdisjoint(pool.free))

    def test_harbor_facings_are_applied_after_the_native_door_step(self):
        source = (ROOT / "engine/gba/horizon_gba_m5.c").read_text()
        for map_name, landing, aperture, direction in (
            ("CITY", (11, 47), (11, 46), "WEST"),
            ("HARBOR", (10, 5), (10, 4), "EAST"),
        ):
            other = "HARBOR" if map_name == "CITY" else "CITY"
            x, y = landing
            u, v = aperture
            self.assertIn(f"case MAP_SINNOH_CANALAVE_{map_name}:\n"
                          f"        if (gSaveBlock1Ptr->pos.x == {x} && gSaveBlock1Ptr->pos.y == {y}\n"
                          f"            && MatchesArrivalWarp(MAP_SINNOH_CANALAVE_{other}, {u}, {v}))\n"
                          f"            return DIR_{direction};", source)
        patch = (ROOT / "patches/gba/11_world_championship_m5.patch").read_text()
        hook = patch.split("diff --git a/src/field_screen_effect.c", 1)[1]
        self.assertIn("FollowerNPC_WarpSetEnd();\n+#ifdef HORIZON_M5_WORLD", hook)
        self.assertLess(hook.index("+            HorizonM5_FaceAfterNonAnimatedDoor();"),
                        hook.index("UnfreezeObjectEvents();"))

    def test_mud_reader_uses_the_four_land_offsets_and_lower_byte(self):
        with TemporaryDirectory() as work:
            folder = Path(work)
            write_mud_land(folder, {(0, 0): 0x80A4, (32, 31): 0xA5, (65, 17): 0xACA4,
                                    (1, 0): 0xA6, (127, 31): 0xA5})
            self.assertEqual(dict(fidelity.mud_footprint(folder)),
                             {(0, 0): 0xA4, (32, 31): 0xA5, (65, 17): 0xA4, (127, 31): 0xA5})

    def test_palette_can_claim_a_single_available_slot_after_the_accent_pass(self):
        primary = bank(Path("primary"))
        secondary = bank(Path("secondary"), palettes=range(6, 12))
        editor = polish.SecondaryArt(secondary, [primary])
        self.assertEqual(editor.accent_slot, 12)
        self.assertEqual(editor.spare_palettes, ())
        self.assertEqual(fidelity.palette(editor, RAMP), 12)
        self.assertEqual(editor.generated_palettes[12], RAMP)
        self.assertEqual(secondary.palettes[12], RAMP)
        with self.assertRaisesRegex(ValueError, "no spare palette"):
            fidelity.palette(editor, RAMP)


@unittest.skipIf(Image is None, "Pillow is required to exercise artwork encoding")
class SinnohFidelityArtworkTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.art = polish.Artwork()

    def scene(self, *, width=64, height=64, default=FLOOR, overrides=None, attrs=None, warps=(), outside=False):
        primary = bank(self.work / "primary")
        secondary = bank(self.work / "secondary", palettes=range(6, 10))
        for index, attribute in (attrs or {}).items():
            secondary.attributes[index - 512] = attribute
        overflow = polish.PrimaryOverflow([primary], [primary, secondary])
        editor = polish.SecondaryArt(secondary, [primary], overflow)
        blocks = [default] * (width * height)
        for (x, y), word in (overrides or {}).items():
            blocks[y*width+x] = word
        map_ = staged_map(self.work, blocks, width=width, height=height, theme="Cave",
                          primary=primary, secondary=editor, outside=outside,
                          warps=[dict(x=x, y=y) for x, y in warps])
        return fidelity.Scene(map_, self.art)

    def verify_physics(self, scene):
        for p in scene.changed:
            m = scene.map
            old, new = scene.before[m.index(p)], m.block(p)
            self.assertEqual(old & ~polish.MASK, new & ~polish.MASK, p)
            self.assertEqual(m.attribute(old & polish.MASK) & 0xFFF,
                             m.attribute(new & polish.MASK) & 0xFFF, p)

    def test_overlay_keeps_transparent_corners_and_preserves_every_movement_bit(self):
        scene = self.scene(default=0xF200, attrs={0x200: 0x1870})
        tile, d = scene.canvas()
        d.line((2, 1, 6, 6), fill=4, width=2)
        ref = scene.piece(tile, 6)
        scene.overlay((10, 10), (ref, 0, 0, 0))
        m = scene.map
        number = m.block((10, 10)) & polish.MASK
        self.assertEqual(scene.refs(number)[:4], scene.refs(0x200)[:4])
        image = scene.art.render(m.primary, scene.editor.bank, number)
        self.assertEqual(image.getpixel((0, 0)), (*RAMP[5], 255))
        self.assertEqual(image.getpixel((3, 2)), (*RAMP[4], 255))
        self.verify_physics(scene)

    def test_fixture_expands_to_an_entire_tree_and_refuses_warps(self):
        points = ((11, 11), (12, 11), (11, 12), (12, 12))
        overrides = {p: 0x3400 | n for p, n in zip(points, polish.FOREST, strict=True)}
        scene = self.scene(overrides=overrides, outside=True, warps=((12, 13),))
        with self.assertRaisesRegex(ValueError, "tree or event"):
            scene.ground(points[0], 0x200)
        with self.assertRaisesRegex(ValueError, "opening or floor"):
            scene.replace_canopies(((12, 13),))
        self.assertEqual(scene.replace_canopies((points[0],)), set(points))
        for p in points:
            scene.ground(p, 0x200)
        self.assertEqual(scene.changed, set(points))
        self.verify_physics(scene)

    def test_meadow_keeps_a_visibly_open_door_on_the_original_ladder(self):
        solid = {p: SOLID for p in fidelity.rectangle(38, 43, 41, 46)}
        solid[(39, 45)] = 0x3202
        scene = self.scene(default=0x322D, overrides=solid, attrs={0x202: 0x1861}, warps=((39, 45),))
        fidelity.meadow(scene)
        m = scene.map
        door = m.block((39, 45))
        picture = scene.art.render(m.primary, scene.editor.bank, door & polish.MASK)
        self.assertEqual(picture.getpixel((8, 6)), (*fidelity.MEADOW_COLORS[11], 255))
        self.assertEqual(picture.getpixel((0, 0)), (*fidelity.MEADOW_COLORS[9], 255))
        self.assertEqual(m.warps.keys(), {(39, 45)})
        self.assertEqual(len({m.block((x, 46)) for x in (33, 35, 42, 44)}), 4)
        self.verify_physics(scene)

    def test_distortion_has_separate_fill_cliff_and_rim_while_retaining_warp(self):
        open_strip = {p: FLOOR for p in fidelity.rectangle(4, 18, 20, 22)}
        open_strip[(12, 21)] = 0x3202
        scene = self.scene(width=25, height=25, default=SOLID, overrides=open_strip,
                           attrs={0x202: 0x1861}, warps=((12, 21),))
        fidelity.distortion(scene)
        m = scene.map
        self.assertEqual(len({m.block(p) & polish.MASK for p in ((12, 21), (12, 22), (12, 23))}), 3)
        self.assertEqual(m.block((11, 21)), FLOOR)
        self.assertEqual(m.warps.keys(), {(12, 21)})
        self.verify_physics(scene)

    def test_connected_mud_uses_directional_shores_without_moving_any_of_373_cells(self):
        shallow = [(x, y) for y in range(8, 15) for x in range(32)][:217]
        deep = [(x, y) for y in range(15, 20) for x in range(32)][:137]
        sealed = [(x, 31) for x in range(19)]
        footprint = dict.fromkeys(shallow + sealed, 0xA4) | dict.fromkeys(deep, 0xA5)
        write_mud_land(self.work, footprint)
        blocks = dict.fromkeys(shallow, 0x3201) | dict.fromkeys(deep, 0x3202) | dict.fromkeys(sealed, SOLID)
        scene = self.scene(width=128, height=32, overrides=blocks, attrs={0x201: 0x1825, 0x202: 0x1806})
        fidelity.bog(scene, self.work)
        self.assertEqual(scene.changed, set(footprint))
        numbers = {scene.map.block(p) & polish.MASK for p in scene.changed}
        self.assertLessEqual(len(numbers), 18)
        self.assertNotEqual(scene.map.block((0, 10)) & polish.MASK, scene.map.block((31, 10)) & polish.MASK)
        self.assertNotEqual(scene.map.block((0, 16)) & polish.MASK, scene.map.block((15, 16)) & polish.MASK)
        self.assertEqual(Counter(scene.map.attribute(scene.map.block(p) & polish.MASK) & 255
                                 for p in scene.changed), {0x25: 217, 0x06: 137, 0: 19})
        self.verify_physics(scene)

    def test_windworks_packs_eight_frames_and_references_only_four_exclusive_tiles(self):
        fixtures = [{"origin": (4*x+1, 4*y+1)} for x in range(3) for y in range(3)]
        overrides = {}
        for fixture in fixtures:
            x, y = fixture["origin"]
            for dx, dy, number in ((0, 0, 0x204), (1, 0, 0x205), (0, 1, 0x206), (1, 1, 0x207)):
                overrides[x+dx, y+dy] = 0x3000 | number
        scene = self.scene(width=16, height=16, overrides=overrides)
        (self.work / "include").mkdir()
        frames = tuple(fidelity.rotor_frames(scene))
        self.assertEqual(len(set(frames)), 8)
        slots = fidelity.windworks(self.work, scene, fixtures, {"Windworks": scene.map})
        self.assertEqual(len(scene.changed), 36)
        self.assertEqual(tuple(scene.map.primary.tiles[i] for i in slots), frames[0])
        self.assertEqual({ref & polish.MASK for i in range(0x204, 0x208) for ref in scene.refs(i)[4:]} - {0},
                         set(slots))
        header = (self.work / "include/horizon_gba_m5_windworks.h").read_text()
        words = [int(value, 16) for value in re.findall(r"0x([0-9a-f]{4})", header)]
        self.assertEqual(len(words), 8 * 4 * 16)
        self.assertEqual(bytes(value >> (4*i) & 15 for value in words[:16] for i in range(4)), frames[0][0])
        self.verify_physics(scene)

    def test_gym_pairs_leave_the_entry_and_existing_puzzle_numbers_untouched(self):
        scenes = [self.scene(width=25, height=25, warps=((12, 22),),
                            overrides={(12, 22): 0x3202, (12, 19): 0x3203},
                            attrs={0x202: 0x1861, 0x203: 0x1820}) for _ in fidelity.GYMS]
        fidelity.gyms(scenes)
        for scene in scenes:
            self.assertEqual(scene.map.block((12, 19)), 0x3203)
            self.assertEqual(scene.map.block((12, 22)), 0x3202)
            self.assertEqual(scene.changed, {(9, 21), (15, 21), *((x, 20) for x in (9, 10, 14, 15))})
            self.verify_physics(scene)
