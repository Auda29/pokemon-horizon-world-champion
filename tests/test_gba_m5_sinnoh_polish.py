"""Contracts for the M5-only Sinnoh visual corrections."""

from collections import Counter
from importlib.util import find_spec
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from tools.ds_to_gba import sinnoh_polish_m5 as polish
from tools.ds_to_gba.tilesets import BLANK_PALETTE, BLANK_TILE


ROOT = Path(__file__).resolve().parents[1]
GROUPS = {
    "visible prototype tile strip": polish.PROTOTYPE_STRIPS,
    "unmarked functioning warp": polish.UNMARKED_PORTALS,
    "open-looking solid tile": polish.SOLID_GROUND,
    "visible map border": polish.PERIMETERS,
    "walkable puddles drawn as vertical cliffs": polish.PUDDLE_PATCHES,
    "stairs used for teleport pad": polish.TELEPORT_PADS,
    "stairs used for exit mat": polish.EXIT_MATS,
    "stairs used for elevator door": polish.ELEVATOR_DOORS,
}


def staged_map(path, blocks, *, width, height, theme, primary=None, secondary=None, warps=(), outside=False):
    entry = dict(width=width, height=height, blockdata_filepath="map.bin", border_filepath="border.bin")
    events = dict(id="MAP_SINNOH_TEST", warp_events=warps, object_events=[], bg_events=[], coord_events=[],
                  connections=[])
    polish.write_words(path / "map.bin", blocks)
    polish.write_words(path / "border.bin", [0x3400] * 4)
    return polish.StagedMap(path, entry, events, dict(header="TEST", theme=theme, outside=outside),
                           primary, secondary)


class FixtureBank(SimpleNamespace):
    __hash__ = object.__hash__
    __eq__ = object.__eq__


class SinnohPolishContracts(unittest.TestCase):
    def test_every_audited_finding_and_coordinate_is_registered(self):
        findings = {}
        for category, entries in GROUPS.items():
            for finding, name, *coords in entries:
                self.assertNotIn(finding, findings)
                findings[finding] = name, category, coords[0] if coords else ()
        self.assertEqual(len(findings), 239)
        self.assertEqual(Counter(key[4:6] for key in findings), {"P0": 126, "P1": 6, "P2": 107})

        audit = (ROOT / "docs/gba-m5-5-sinnoh-kanto-audit.md").read_text()
        expected = set()
        for row in audit.splitlines():
            if not row.startswith("| `SIN-"):
                continue
            finding, name, anchors, category, description, *_ = row.split(" | ")
            finding = finding[2:].strip("`")
            name, category = name.strip("`"), category.strip("`")
            if category not in GROUPS:
                continue
            expected.add(finding)
            registered_name, registered_category, points = findings[finding]
            self.assertEqual((registered_name, registered_category), (name, category))
            if category == "visible prototype tile strip":
                continue
            field = description if category == "unmarked functioning warp" else anchors
            suffix = " →" if field == description else ""
            sampled = tuple((int(x), int(y)) for x, y in re.findall(r"\((\d+),\s*(\d+)\)" + suffix, field))
            if finding == "SIN-P1-026":
                sampled += ((1, 22), (45, 22))
            self.assertEqual(points, sampled, finding)
        self.assertEqual(set(findings), expected)

    def test_prototype_art_is_removed_from_layout_without_mutating_banks(self):
        for theme, count, wall in (("Gym4", 16, 0x201), ("Distortion", 6, 0x205)):
            with self.subTest(theme=theme), TemporaryDirectory() as work:
                source = [0x3400 | (0x220 + i) for i in range(count)] + [0x3400 | wall] * (40 - count)
                primary = SimpleNamespace(cells=[(0,) * 8] * 64)
                secondary = SimpleNamespace(bank=SimpleNamespace(cells=[(1,) * 8] * 64))
                map_ = staged_map(Path(work), source, width=20, height=2, theme=theme,
                                  primary=primary, secondary=secondary)
                self.assertEqual(polish.clean_prototypes(map_), count)
                self.assertEqual(map_.blocks, [0x3400 | wall] * 40)
                self.assertEqual(map_.prototype_length, count)
                self.assertEqual(map_.original, source)
                self.assertEqual(primary.cells, [(0,) * 8] * 64)
                self.assertEqual(secondary.bank.cells, [(1,) * 8] * 64)

    def test_contiguous_portals_share_a_threshold_only_for_the_same_destination(self):
        points = ((6, 5), (7, 5), (5, 5), (8, 5), (6, 7))
        styles = dict.fromkeys(points, ("gate", "GATE_A"))
        styles[(8, 5)] = "gate", "GATE_B"
        self.assertEqual(list(polish.portal_runs(points, styles)), [
            ([(5, 5), (6, 5), (7, 5)], "gate"), ([(8, 5)], "gate"), ([(6, 7)], "gate"),
        ])

    def test_coastal_course_keeps_matched_horizontal_tree_halves(self):
        with TemporaryDirectory() as work:
            blocks = [0x340F] * 16
            blocks[2] = 0x1002
            map_ = staged_map(Path(work), blocks, width=4, height=4, theme="Route")
            self.assertEqual(polish.build_border(map_, None, ((0, 0), (3, 0))), 0)
            north = tuple(word & polish.MASK for word in map_.border[4:12])
            self.assertEqual(north, (0x0F, 0x12, 0x10, 0x13, 2, 2, 2, 2))
            self.assertEqual(map_.blocks, blocks)

    def test_sandy_course_continues_the_in_map_shoreline(self):
        with TemporaryDirectory() as work:
            blocks = [0x340F] * 64
            blocks[3 * 8 + 1] = 0x1000
            blocks[4 * 8 + 1] = 0x1002
            blocks[5 * 8 + 1] = 0x1002
            map_ = staged_map(Path(work), blocks, width=8, height=8, theme="Route", outside=True)
            map_.header = "ROUTE_219"
            polish.build_border(map_, None, ((0, 3),))
            west = map_.border[4 + 4 * map_.width:4 + 4 * map_.width + 2 * map_.height]
            self.assertEqual(west[:4], (0x340F, 0x3410, 0x3412, 0x3413))
            self.assertEqual(west[4:12], (0x3414, 0x3414, 0x3400, 0x3400, 0x3402, 0x3402, 0x3404, 0x3404))
            self.assertEqual(map_.blocks, blocks)


@unittest.skipUnless(find_spec("PIL"), "Pillow is required for Sinnoh artwork")
class SinnohPolishArtwork(unittest.TestCase):
    def setUp(self):
        self.art = polish.Artwork()
        self.primary = FixtureBank(palettes=dict.fromkeys(range(6), BLANK_PALETTE),
                                   cells=[(0,)*8], attributes=[0], tiles=[BLANK_TILE])
        self.bank = FixtureBank(source=Path("fixture/tiles.png"), cells=[(0,) * 8],
                                    tiles=[BLANK_TILE] * 512, attributes=[0],
                                    palettes=dict.fromkeys(range(6, 13), BLANK_PALETTE))
        self.editor = polish.SecondaryArt(self.bank, [self.primary])

    def test_appended_picture_preserves_behavior_and_deduplicates_flips(self):
        image = self.art.image.new("RGBA", (16, 16))
        self.art.draw(image).polygon(((1, 1), (6, 2), (4, 6)), fill=polish.CYAN)
        flipped = image.transpose(self.art.image.Transpose.FLIP_LEFT_RIGHT)
        first = self.editor.picture(image, 0x861)
        second = self.editor.picture(flipped, 0x861)
        self.assertEqual(first, 513)
        self.assertEqual(self.bank.attributes, [0, polish.COVERED | 0x861, polish.COVERED | 0x861])
        self.assertEqual(self.bank.cells[0], (0,) * 8)
        self.assertEqual(self.bank.cells[1][0] ^ self.bank.cells[2][1], 0x400)
        self.assertEqual(sum(tile != BLANK_TILE for tile in self.bank.tiles), 1)
        self.assertEqual(self.editor.picture(image, 0x861), first)

    def test_exit_lift_and_teleporter_retain_the_original_warp_block(self):
        with TemporaryDirectory() as work:
            self.primary.cells = [(0,) * 8]
            self.primary.attributes = [0]
            self.primary.tiles = [BLANK_TILE]
            self.bank.attributes[0] = 0x861
            warps = [dict(x=x, y=1, dest_map="MAP_SINNOH_TEST", dest_warp_id=x) for x in range(3)]
            blocks = [0x3000] * 3 + [0x3200] * 3 + [0x3000] * 3
            map_ = staged_map(Path(work), blocks, width=3, height=3, theme="Office",
                              primary=self.primary, secondary=self.editor, warps=warps)
            for x, style in enumerate(("mat", "lift", "pad")):
                polish.decorate_warps(map_, self.art, ((x, 1),), style)
                word = map_.block((x, 1))
                self.assertEqual(word & ~polish.MASK, 0x3000)
                self.assertEqual(map_.attribute(word & polish.MASK) & 0xFFF, 0x861)
            self.assertEqual(list(map_.warps.values()), warps)
            self.assertEqual(len(set(map_.blocks[3:6])), 3)

    def test_portal_placements_split_zero_complete_tree_footprints(self):
        with TemporaryDirectory() as work:
            self.primary.cells = [(0,) * 8] * 32
            self.primary.attributes = [0] * 32
            self.primary.attributes[1] = polish.OUTDOOR_DOOR
            self.primary.tiles = [BLANK_TILE]
            width, height = 16, 11
            blocks = [0x3000] * (width * height)
            for x, y in ((2, 2), (5, 2), (8, 2), (6, 6), (6, 8)):
                for cell, (dx, dy) in zip(polish.FOREST, ((0, 0), (1, 0), (0, 1), (1, 1))):
                    blocks[(y + dy) * width + x + dx] = 0x3400 | cell
            for x in (4, 7):
                blocks[2 * width + x] = 0x340F
            points = ((4, 3), (7, 3), (5, 6), (5, 7), (5, 8))
            for x, y in points:
                blocks[y * width + x] = 0x3001
            warps = [dict(x=x, y=y, dest_map="MAP_SINNOH_TEST", dest_warp_id=7) for x, y in points]
            map_ = staged_map(Path(work), blocks, width=width, height=height, theme="Route",
                              primary=self.primary, secondary=self.editor, warps=warps, outside=True)
            self.assertEqual(len(map_.tree_footprints), 5)
            polish.decorate_warps(map_, self.art, points[:1], "cave")
            polish.decorate_warps(map_, self.art, points[1:2], "studio")
            polish.decorate_warps(map_, self.art, points[2:], "cave")
            painted = {point for point in points if map_.block(point) != 0x3001}
            split = [tree for tree in map_.tree_footprints
                     if 0 < sum(map_.block(point) != blocks[map_.index(point)] for point in tree) < len(tree)]
            self.assertEqual(painted, set(points))
            self.assertEqual(split, [])
            self.assertEqual(len({map_.block(point) for point in points[2:]}), 3)
            self.assertEqual(list(map_.warps.values()), warps)

    def test_puddle_connects_to_its_neighbor_and_keeps_a_dry_outer_rim(self):
        original = self.art.image.new("RGBA", (16, 16), (74, 126, 91))
        image = self.art.puddle(original.tobytes(), (False, False, True, False, False, False, False, False))
        self.assertEqual(image.getpixel((0, 8)), original.getpixel((0, 8)))
        self.assertEqual(image.getpixel((15, 8)), image.getpixel((8, 8)))
        self.assertNotEqual(image.getpixel((15, 8)), original.getpixel((15, 8)))


class SinnohDetailLedgerContracts(unittest.TestCase):
    def test_janine_disguises_use_the_final_leader_graphic_and_safe_scripts(self):
        from tools.ds_to_gba.kanto_polish_m5 import adapted_scene
        from tools.ds_to_gba.scenery_m5 import Scene
        with TemporaryDirectory() as work:
            primary = SimpleNamespace(attributes=[0], cells=[(0,) * 8])
            secondary = SimpleNamespace(bank=SimpleNamespace(attributes=[0], cells=[(0,) * 8]))
            map_ = staged_map(Path(work), [0x3000]*345, width=15, height=23, theme='Gym',
                              primary=primary, secondary=secondary)
            leader = dict(x=7, y=13, graphics_id='OBJ_EVENT_GFX_HORIZON_JANINE',
                          script='HorizonKanto_Janine')
            map_.events['object_events'].append(leader.copy())
            map_.occupied.add((7,13))
            receipt = adapted_scene(Scene(map_, None), 'FuchsiaCity_Gym_Frlg')
            self.assertEqual(receipt['actors_added'], 4)
            self.assertEqual(map_.events['object_events'][0], leader)
            for actor in map_.events['object_events'][1:]:
                self.assertEqual(actor['graphics_id'], leader['graphics_id'])
                self.assertEqual(actor['script'], 'HorizonKanto_Neutral')
                self.assertEqual(actor['trainer_type'], 'TRAINER_TYPE_NONE')

    def test_all_remaining_p1_and_pokemon_findings_are_registered(self):
        from tools.ds_to_gba.sinnoh_actors_m5 import POKEMON_ACTORS
        from tools.ds_to_gba.sinnoh_interior_ledger_m5 import FURNISHINGS
        from tools.ds_to_gba.sinnoh_landmark_ledger_m5 import LANDMARKS
        registered = {}
        for category, rows, expected in (
                ('Pokémon rendered as a human', POKEMON_ACTORS, 31),
                ('interior furnishings', FURNISHINGS, 54), ('landmark', LANDMARKS, 35)):
            self.assertEqual(len(rows), expected)
            for finding, name, points, *_ in rows:
                self.assertNotIn(finding, registered)
                registered[finding] = name, category, points
        matched = set()
        for line in (ROOT / 'docs/gba-m5-5-sinnoh-kanto-audit.md').read_text().splitlines():
            if not line.startswith('| `SIN-'):
                continue
            row = [value.strip(' `') for value in line.strip('| ').split(' | ')]
            finding, name, anchors, category = row[:4]
            if finding not in registered:
                self.assertFalse(category == 'Pokémon rendered as a human'
                                 or finding.startswith('SIN-P1-') and category in ('landmark', 'interior furnishings'))
                continue
            matched.add(finding)
            actual_name, actual_category, points = registered[finding]
            self.assertEqual((actual_name, actual_category), (name, category))
            expected = {(int(x), int(y)) for x, y in re.findall(r'\((\d+),\s*(\d+)\)', anchors)}
            if category == 'Pokémon rendered as a human':
                self.assertTrue(expected <= {(x, y) for x, y, _ in points})
            else:
                self.assertEqual(expected, {points})
        self.assertEqual(matched, set(registered))
        self.assertEqual(sum(len(points) for _, _, points in POKEMON_ACTORS), 53)
        lake = next(points for _, name, points in POKEMON_ACTORS if name == 'LAKE_VALOR_DRAINED')
        self.assertEqual(len(lake), 9)
        self.assertEqual({species for _, _, species in lake}, {'MAGIKARP'})

    def test_species_replacement_preserves_every_other_object_field_and_order(self):
        import json
        from tools.ds_to_gba.sinnoh_actors_m5 import POKEMON_ACTORS, convert
        with TemporaryDirectory() as work:
            tree = Path(work)
            original = {}
            for _, name, points in POKEMON_ACTORS:
                events = [dict(graphics_id='OBJ_EVENT_GFX_MAN_1', x=x, y=y, script='Story_' + species,
                               flag='FLAG_TEMP_1', movement_type='MOVEMENT_TYPE_FACE_DOWN',
                               movement_range_x=2, movement_range_y=1, elevation=3) for x, y, species in points]
                original[name] = dict(object_events=events, warp_events=[dict(x=0, y=0)], coord_events=[])
                path = tree / 'data/maps' / ('Sinnoh_' + name) / 'map.json'
                path.parent.mkdir(parents=True)
                path.write_text(json.dumps(original[name]))
            receipts = convert(tree)
            self.assertEqual(len(receipts), 31)
            for finding, name, positions in POKEMON_ACTORS:
                actual = polish.read(tree / 'data/maps' / ('Sinnoh_' + name) / 'map.json')
                for index, (_, _, species) in enumerate(positions):
                    self.assertEqual(actual['object_events'][index].pop('graphics_id'),
                                     'OBJ_EVENT_GFX_SPECIES(' + species + ')')
                    expected = original[name]['object_events'][index].copy()
                    del expected['graphics_id']
                    self.assertEqual(actual['object_events'][index], expected)
                    self.assertEqual(receipts[finding]['actors'][index]['local_id'], index + 1)
                self.assertEqual(actual['warp_events'], original[name]['warp_events'])

    def test_a_fixture_cannot_cut_a_corridor_or_cover_an_event(self):
        from tools.ds_to_gba.scenery_m5 import Scene
        with TemporaryDirectory() as work:
            primary = SimpleNamespace(attributes=[0], cells=[(0,) * 8])
            secondary = SimpleNamespace(bank=SimpleNamespace(attributes=[0], cells=[(0,) * 8]))
            map_ = staged_map(Path(work), [0x3400]*5 + [0x3000]*5 + [0x3400]*5,
                              width=5, height=3, theme='Office', primary=primary, secondary=secondary,
                              warps=[dict(x=0, y=1)])
            scene = Scene(map_, None)
            self.assertFalse(scene.safe_solid(((2, 1),)))
            self.assertFalse(scene.safe_solid(((0, 1),)))
            self.assertTrue(scene.safe_solid(((2, 0),)))

    def test_warp_approaches_stay_free_even_when_the_room_stays_connected(self):
        from tools.ds_to_gba.scenery_m5 import Scene
        with TemporaryDirectory() as work:
            primary = SimpleNamespace(attributes=[0], cells=[(0,) * 8])
            secondary = SimpleNamespace(bank=SimpleNamespace(attributes=[0], cells=[(0,) * 8]))
            map_ = staged_map(Path(work), [0x3000]*25, width=5, height=5, theme='Office',
                              primary=primary, secondary=secondary, warps=[dict(x=2, y=2)])
            scene = Scene(map_, None)
            self.assertTrue(scene.connected(((2, 3),)))
            self.assertFalse(scene.safe_solid(((2, 3),)))
            self.assertFalse(scene.safe_solid(((1, 2),)))
            self.assertTrue(scene.safe_solid(((0, 0),)))


@unittest.skipUnless(find_spec('PIL'), 'Pillow is required for M5 fixture artwork')
class SinnohFixtureArtwork(unittest.TestCase):
    setUp = SinnohPolishArtwork.setUp

    def test_turbine_rotor_grass_is_open_but_mast_and_base_are_solid(self):
        from tools.ds_to_gba.scenery_m5 import Scene
        from tools.ds_to_gba.sinnoh_landmarks_m5 import turbine
        with TemporaryDirectory() as work:
            map_ = staged_map(Path(work), [0x3000]*240, width=12, height=20, theme='Route',
                              primary=self.primary, secondary=self.editor)
            scene = Scene(map_, self.art)
            scene.fixture((6,11), turbine(self.art), 'wind turbine', radius=0,
                          solid_cells=((0,1),(1,1),(0,2),(1,2)),overlay=True)
            self.assertFalse(map_.block((6,11)) & polish.COLLISION)
            self.assertTrue(map_.block((6,12)) & polish.COLLISION)
            self.assertTrue(map_.block((7,12)) & polish.COLLISION)
            self.assertTrue(map_.block((7,13)) & polish.COLLISION)
            self.assertTrue(scene.connected())

    def test_town_frontages_are_complete_and_clipping_fails_before_any_drawing(self):
        from tools.ds_to_gba.scenery_m5 import Scene
        from tools.ds_to_gba.sinnoh_landmarks_m5 import TOWN_FRONTAGES, facade, stamp_frontage
        for name,(origin,size,doors,word) in TOWN_FRONTAGES.items():
            with self.subTest(town=name), TemporaryDirectory() as work:
                width,height=64,64
                blocks=[0x3000]*(width*height)
                x,y=origin;w,h=size
                cells={(x+dx,y+dy) for dx in range(w) for dy in range(h)}
                for px,py in cells:blocks[py*width+px]=0x3400
                map_=staged_map(Path(work),blocks,width=width,height=height,theme='Town',
                               primary=self.primary,secondary=self.editor,
                               warps=[dict(x=px,y=py) for px,py in doors])
                map_.header=name
                scene=Scene(map_,self.art)
                self.assertEqual(facade(scene,origin,word),w*h)
                self.assertEqual(set(scene.fixtures[0]['cells']),cells)
                self.assertTrue(all(map_.block(p)&polish.COLLISION for p in cells))
                self.assertTrue(all(not map_.block(p)&polish.COLLISION for p in doors))
                before=tuple(map_.blocks)
                with self.assertRaisesRegex(ValueError,'incomplete frontage'):
                    stamp_frontage(scene,(63,63),self.art.image.new('RGBA',(80,64),'white'),doors)
                self.assertEqual(tuple(map_.blocks),before)
                # A missing wall in the middle must also reject the entire stamp.
                map_.blocks[map_.index(origin)]=0x3000
                before=tuple(map_.blocks)
                with self.assertRaisesRegex(ValueError,'incomplete frontage'):
                    facade(scene,origin,word)
                self.assertEqual(tuple(map_.blocks),before)

    def test_five_league_chambers_have_distinct_floor_wall_and_column_signatures(self):
        from tools.ds_to_gba.sinnoh_interiors_m5 import LEAGUE_THEMES, league_tile, league_column, league_room
        from tools.ds_to_gba.scenery_m5 import Scene
        floors=[];walls=[];columns=[];linked=[]
        for name,theme in LEAGUE_THEMES.items():
            floors.append(league_tile(self.art,theme,'floor').tobytes())
            walls.append(league_tile(self.art,theme,'wall').tobytes())
            columns.append(league_column(self.art,theme).tobytes())
            with self.subTest(room=name), TemporaryDirectory() as work:
                self.setUp()
                events=[dict(x=8,y=2),dict(x=8,y=18)]
                map_=staged_map(Path(work),[0x3000]*400,width=20,height=20,theme='League',
                               primary=self.primary,secondary=self.editor,warps=events)
                map_.header=name
                scene=Scene(map_,self.art)
                league_room(scene,name,(6,12))
                linked.append(self.art.render(self.primary,self.bank,map_.block((10,10))&polish.MASK).tobytes())
                self.assertTrue(scene.connected())
                self.assertEqual(list(map_.warps.values()),events)
                self.assertTrue(all(not map_.block((8,y))&polish.COLLISION for y in range(2,19)))
        for signatures in (floors,walls,columns,linked):self.assertEqual(len(set(signatures)),5)

    def test_native_sixteen_palette_files_use_the_loaded_emerald_palette_ranges(self):
        gray = ((0,0,0),) + ((160,160,160),)*15
        self.primary.palettes = {i: gray if i < 6 else BLANK_PALETTE for i in range(16)}
        self.bank.palettes = dict.fromkeys(range(16), BLANK_PALETTE)
        self.bank.palettes[6] = gray
        self.bank.cells = [(6 << 12,)*8]
        editor = polish.SecondaryArt(self.bank, [self.primary])
        self.assertEqual(editor.accent_slot, 7)
        self.assertEqual(editor.palettes[6], gray)
        self.assertTrue(all(i < 13 for i in editor.palettes))
        image = self.art.image.new('RGBA', (16,16), polish.CYAN)
        number = editor.picture(image, 0)
        refs = self.bank.cells[number-512][:4]
        self.assertTrue(all(ref >> 12 == 7 for ref in refs))
    def test_furniture_blocks_its_complete_footprint_and_retains_warp_access(self):
        from tools.ds_to_gba.scenery_m5 import Scene, fixture
        with TemporaryDirectory() as work:
            self.primary.cells = [(0,) * 8]
            self.primary.attributes = [0]
            self.primary.tiles = [BLANK_TILE]
            map_ = staged_map(Path(work), [0x3000] * 64, width=8, height=8, theme='Office',
                              primary=self.primary, secondary=self.editor, warps=[dict(x=4, y=7)])
            scene = Scene(map_, self.art)
            self.assertEqual(scene.fixture((2, 2), fixture(self.art, 'console'), 'console'), (2, 2))
            expected = {(2, 2), (3, 2), (2, 3), (3, 3)}
            self.assertEqual(map_.new_solids, expected)
            self.assertEqual(set(scene.receipt()['solids']), expected)
            self.assertTrue(all(map_.block(point) & 0x400 for point in expected))
            self.assertEqual(map_.block((4, 7)), 0x3000)

    def test_isolated_lake_valor_pocket_receives_solid_crater(self):
        from tools.ds_to_gba.sinnoh_landmarks_m5 import p1_landmarks, LANDMARKS
        from tools.ds_to_gba.scenery_m5 import Scene
        with TemporaryDirectory() as work:
            blocks = [0x3000] * (32 * 24)
            # Surround (16, 12) on all 4 sides with solid tiles so it is an isolated 1-tile pocket.
            for qx, qy in ((15, 12), (17, 12), (16, 11), (16, 13)):
                blocks[qy * 32 + qx] = 0x3400
            map_ = staged_map(Path(work), blocks, width=32, height=24, theme='Lake',
                              primary=self.primary, secondary=self.editor)
            map_.header = 'LAKE_VALOR_DRAINED'
            scene = Scene(map_, self.art)
            self.assertTrue(scene.safe_solid(((16, 12),)))
            # Run only the Lake Valor crater logic through a minimal map dict filtered to LAKE_VALOR_DRAINED.
            from tools.ds_to_gba import sinnoh_landmarks_m5 as lm
            orig = lm.LANDMARKS
            try:
                lm.LANDMARKS = tuple(row for row in orig if row[1] == 'LAKE_VALOR_DRAINED')
                findings, _ = p1_landmarks({'LAKE_VALOR_DRAINED': map_}, self.art)
            finally:
                lm.LANDMARKS = orig
            self.assertIn((16, 12), findings['SIN-P1-046']['solids'])
            self.assertTrue(map_.block((16, 12)) & polish.COLLISION)

    def test_primary_overflow_keeps_the_same_tile_at_every_shared_seam_bank(self):
        first = FixtureBank(tiles=[BLANK_TILE]*512, dirty=False)
        second = FixtureBank(tiles=[BLANK_TILE]*512, dirty=False)
        original = bytes([1] * 64)
        first.tiles[1] = original
        second.tiles[1] = original
        users = [SimpleNamespace(cells=[(1,)*8])]
        pool = polish.PrimaryOverflow([first, second], users)
        pixels = bytes(range(16))*4
        reference = pool.tile(pixels)
        self.assertEqual(reference & polish.MASK, 2)
        self.assertEqual(first.tiles[2], second.tiles[2])
        self.assertEqual(first.tiles[1], original)
        self.assertEqual(pool.tile(pixels), reference)
