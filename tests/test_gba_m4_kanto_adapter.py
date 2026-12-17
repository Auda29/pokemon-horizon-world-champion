"""Kanto packing and final-geometry contracts; never modify donor checkouts."""
from collections import defaultdict
from dataclasses import replace
import json
from pathlib import Path
from struct import unpack_from
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from ds_to_gba.frlg_adapter import FireRedSource, DONOR_COMMIT, pack_pair
from ds_to_gba.kanto_m4 import ledger, preflight
from ds_to_gba.kanto_geometry import Footprint, validate_footprints, reject_procedural_placeholders
from ds_to_gba.native_assembly import GENERAL_ANIMATION_RANGES, NativeBank, NativeLayout
from ds_to_gba.tilesets import BLANK_TILE, Metatile, TileRef, read_native_sheet


def pixels(tile, palette, horizontal=False, vertical=False):
    rows = [tile[i:i + 8] for i in range(0, 64, 8)]
    if vertical:
        rows.reverse()
    if horizontal:
        rows = [row[::-1] for row in rows]
    return tuple(palette[i] if i else None for row in rows for i in row)


def decoded_pair(output):
    sheets = [read_native_sheet(b.files['tiles.png']) for b in (output.primary, output.secondary)]
    palettes = {}
    for b in (output.primary, output.secondary):
        for name, data in b.files.items():
            if name.startswith('palettes/'):
                palettes[int(Path(name).stem)] = tuple(tuple(map(int, row.split()))
                                                      for row in data.splitlines()[3:])
    return sheets, palettes


class KantoGeometryTest(unittest.TestCase):
    def stamp(self, role, x=0, elevation=3):
        return Footprint(role, ((x, 0),), 'LAYOUT_NATIVE_FIXTURE', (123,), elevation)

    def test_final_movement_and_elevation_are_joined_for_every_occupied_role(self):
        for role in ('wall', 'roof', 'pedestal', 'glass', 'prop', 'ship_hull'):
            with self.subTest(role=role):
                stamp = self.stamp(role)
                self.assertEqual(validate_footprints(2, 1, [0x3400, 0x3001], [stamp]), 1)
                # A later path repair accidentally opened a native wall/hull.
                with self.assertRaisesRegex(ValueError, 'Walkable'):
                    validate_footprints(2, 1, [0x3000, 0x3001], [stamp])
                with self.assertRaisesRegex(ValueError, 'elevation'):
                    validate_footprints(2, 1, [0x1400, 0x3001], [stamp])

    def test_blocked_door_negative_fixture_and_explicit_overhangs(self):
        for role in ('door', 'gangway', 'overhang', 'walk_behind'):
            stamp = self.stamp(role)
            self.assertEqual(validate_footprints(1, 1, [0x3000], [stamp]), 1)
            with self.assertRaisesRegex(ValueError, 'Blocked'):
                validate_footprints(1, 1, [0x3400], [stamp])
        with self.assertRaisesRegex(ValueError, 'standing elevation'):
            validate_footprints(1, 1, [0x3000], [self.stamp('overhang', elevation=None)])

    def test_geometry_requires_provenance_and_consistent_roles(self):
        with self.assertRaisesRegex(ValueError, 'provenance'):
            validate_footprints(1, 1, [0x3400], [replace(self.stamp('wall'), donor_cells=())])
        with self.assertRaisesRegex(ValueError, 'outside'):
            validate_footprints(1, 1, [0x3400], [self.stamp('wall', x=1)])
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            validate_footprints(1, 1, [0x3400], [self.stamp('wall'), self.stamp('door')])

    def test_no_procedural_canvas_buildings(self):
        for source in ('Canvas.rect(1, 2)', 'canvas.oval(1, 2)', 'draw = canvas.rect'):
            with self.assertRaisesRegex(ValueError, 'placeholder'):
                reject_procedural_placeholders(source)
        for name in ('frlg_adapter.py', 'kanto_m4.py', 'kanto_geometry.py'):
            reject_procedural_placeholders((ROOT / 'tools/ds_to_gba' / name).read_text())


class KantoLedgerTest(unittest.TestCase):
    def test_pinned_ids_shared_maps_and_exclusions(self):
        data = ledger()
        self.assertEqual(len(data['maps']), 215)
        self.assertEqual(data['donor_commit'], DONOR_COMMIT)
        by_name = {r['name']: r for r in data['maps']}
        self.assertEqual(by_name['PalletTown']['base_hex'], '2500')
        self.assertEqual([by_name[n]['base_hex'] for n in ('PalletTown_PlayersHouse_1F',
            'PalletTown_PlayersHouse_2F', 'PalletTown_RivalsHouse', 'PalletTown_ProfessorOaksLab')],
            ['2600', '2601', '2602', '2603'])
        self.assertEqual(by_name['Route22_NorthEntrance']['runtime_hex'], '4B75')
        self.assertEqual(by_name['VictoryRoad_1F']['runtime_hex'], '4E0B')
        self.assertEqual(by_name['IndigoPlateau_Exterior']['runtime_hex'], '4B35')
        self.assertEqual(by_name['IndigoPlateau_PokemonCenter_1F']['runtime_hex'], '4B76')
        self.assertEqual([r['base_hex'] for r in data['append_only']], ['4F00','4F01','4F02','4F03','4F04'])
        for n, r in by_name.items():
            if n.startswith(('PokemonMansion_', 'PokemonTower_', 'CinnabarIsland_PokemonLab_')):
                self.assertEqual(r['disposition'], 'archive')
                self.assertIsNone(r['runtime_hex'])
        self.assertEqual(by_name['CinnabarIsland_Gym']['disposition'], 'archive')
        for floor in ('1F','2F','B1F'):
            self.assertIn('16 Indigo badges', by_name['CeruleanCave_' + floor]['note'])

    def test_palette_six_whole_assembly_moves_to_secondary(self):
        palettes = {i: tuple((i * 24, c * 8, (15 - c) * 8) for c in range(16)) for i in range(7)}
        primary = NativeBank(Path('general.png'), (BLANK_TILE, bytes([1] * 64)), palettes,
            tuple(Metatile((TileRef(1, i),) * 8) for i in range(7)))
        secondary = NativeBank(Path('local.png'), (BLANK_TILE,), {}, ())
        layout = NativeLayout(7, 1, tuple(range(7)), primary, secondary, True)
        output = pack_pair(layout, range(7), animation_ranges=GENERAL_ANIMATION_RANGES)
        self.assertEqual(output.primary.budget['palette_count'], 6)
        self.assertEqual(output.secondary.budget['palette_count'], 1)
        self.assertTrue(all(i < 512 for i in output.cell_ids[:6]))
        self.assertGreaterEqual(output.cell_ids[6], 512)
        self.assertEqual(output.primary.budget['reserved_animation_tiles'], 60)


class KantoSourceSafetyTest(unittest.TestCase):
    def test_school_repair_fails_if_a_cover_becomes_transparent(self):
        source = FireRedSource.__new__(FireRedSource)
        source.repairs = []
        building = NativeBank(Path('building.png'), (bytes([1] * 64),), {}, ())
        source.bank = lambda _: building
        refs = (TileRef(0, 0),) * 2 + (TileRef(0x2C0, 7),) * 2 + (TileRef(0, 0),) * 4
        cells = [Metatile((TileRef(0, 0),) * 8)] * 29
        cells[27] = cells[28] = Metatile(refs)
        tiles = [BLANK_TILE] * 64
        tiles[48] = bytes([6] * 64)
        school = NativeBank(Path('school.png'), tuple(tiles), {}, tuple(cells))
        self.assertEqual(source._school(school).metatiles[27].tiles[2].tile, 0x2B0)
        building = replace(building, pixels=(b'\0' + bytes([1] * 63),))
        with self.assertRaisesRegex(ValueError, 'fully occluded'):
            source._school(school)

    def test_only_m4_runs_the_pinned_preflight_and_rejects_a_different_pin(self):
        import gba_build as build
        from ds_to_gba.platinum_adapter import DONOR_COMMIT as PLATINUM_PIN
        from unittest.mock import patch
        from tempfile import TemporaryDirectory
        lock = {'donors': {'johto': {'commit': 'johto'},
                          'kanto': {'commit': DONOR_COMMIT}, 'sinnoh': {'commit': PLATINUM_PIN}}}
        with TemporaryDirectory() as tmp, patch.object(build, 'convert_johto_commit', return_value={}), \
             patch.object(build, 'convert_m3', return_value={}), patch.object(build, 'extract_commit'), \
             patch('ds_to_gba.johto_m4.convert', return_value={}), \
             patch('ds_to_gba.kanto_m4.preflight', return_value={'status': 'probe'}) as probe, \
             patch('ds_to_gba.kanto_runtime_maps.convert', return_value={'status': 'runtime'}) as activate, \
             patch('ds_to_gba.sinnoh_m4.preflight', return_value={}), \
             patch('ds_to_gba.sinnoh_m4.register_defog'), \
             patch('ds_to_gba.sinnoh_campaign.register_keys') as keys, \
             patch('ds_to_gba.sinnoh_runtime_maps.convert', return_value={'status': 'runtime'}):
            tree = Path(tmp)
            for profile in ('m2a', 'm2b', 'm3'):
                build.convert_profile(tree, tree, lock, profile)
                probe.assert_not_called()
                activate.assert_not_called()
                keys.assert_not_called()
                self.assertFalse((tree / 'm4-kanto-preflight-budget.json').exists())
            report = build.convert_profile(tree, tree, lock, 'm4')
            probe.assert_called_once()
            activate.assert_called_once()
            keys.assert_called_once_with(tree)
            self.assertEqual(report["m4_kanto"]["status"], "runtime")
            self.assertEqual(report['m4_kanto_preflight'], {'status': 'probe'})
            self.assertEqual(json.loads((tree / 'm4-kanto-preflight-budget.json').read_text()), {'status': 'probe'})
            lock['donors']['kanto']['commit'] = 'unreviewed'
            with self.assertRaisesRegex(build.BuildError, 'reviewed FireRed commit'):
                build.convert_profile(tree, tree, lock, 'm4')
            self.assertEqual(probe.call_count, 1)


@unittest.skipUnless((ROOT / '.local/pokefirered').is_dir(), 'private pinned FRLG donor unavailable')
class PinnedKantoArtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gba_build as build
        build.verify_upstream(ROOT / '.local/pokefirered', DONOR_COMMIT)
        cls.source = FireRedSource(ROOT / '.local/pokefirered')

    def test_all_source_pair_unions_preserve_eight_refs_colors_flips_and_layers(self):
        groups = defaultdict(list)
        # Include archived pairs as well: all 47 audit pairs must remain readable.
        for r in ledger()['maps']:
            groups[r['primary'], r['secondary']].append(r)
        self.assertEqual(len(groups), 47)
        for (primary, secondary), rows in sorted(groups.items()):
            with self.subTest(pair=secondary):
                numbers = set()
                for r in rows:
                    layout = self.source.layout(r['layout'])
                    numbers.update(b & 1023 for b in layout.blocks)
                    numbers.update(b & 1023 for b in self.source.words(
                        self.source.layouts[r['layout']]['border_filepath']))
                numbers = sorted(numbers)
                output = pack_pair(layout, numbers, behavior=lambda _: 0,
                    animation_ranges=GENERAL_ANIMATION_RANGES if primary == 'gTileset_General' else ())
                self.assertEqual(output, pack_pair(layout, numbers, behavior=lambda _: 0,
                    animation_ranges=GENERAL_ANIMATION_RANGES if primary == 'gTileset_General' else ()))
                for bank, limit in ((output.primary, 6), (output.secondary, 7)):
                    self.assertLessEqual(bank.budget['tile_count'], 512)
                    self.assertLessEqual(bank.budget['static_tile_count'] + bank.budget['reserved_animation_tiles'], 512)
                    self.assertLessEqual(bank.budget['metatile_count'], 512)
                    self.assertLessEqual(bank.budget['palette_count'], limit)
                sheets, palettes = decoded_pair(output)
                for number, cell in zip(numbers, output.cell_ids, strict=True):
                    bank, index = divmod(cell, 512)
                    encoded = (output.primary, output.secondary)[bank]
                    words = unpack_from('<8H', encoded.files['metatiles.bin'], index * 16)
                    attr = unpack_from('<H', encoded.files['metatile_attributes.bin'], index * 2)[0]
                    self.assertEqual(attr >> 12, layout.metatile(number).layer_type)
                    for ref, word in zip(layout.metatile(number).tiles, words, strict=True):
                        _, tile, colors = layout.tile(ref)
                        tile_bank, tile_number = divmod(word & 1023, 512)
                        self.assertEqual(pixels(tile, colors, ref.hflip, ref.vflip),
                            pixels(sheets[tile_bank][tile_number], palettes[word >> 12], word & 1024, word & 2048),
                            f'{secondary}: cell {number:#x}, ref {ref}')

    def test_school_out_of_range_is_occluded_nonblank_backing_never_blank_fallback(self):
        layout = self.source.layout('LAYOUT_VIRIDIAN_CITY_SCHOOL')
        self.assertEqual(len(self.source.repairs), 4)
        self.assertEqual({r['source_tile'] for r in self.source.repairs}, {0x2C0})
        for r in self.source.repairs:
            cell = layout.secondary.metatiles[r['metatile']]
            ref = cell.tiles[r['quadrant']]
            self.assertEqual(ref.tile, 0x2B0)
            self.assertEqual(set(layout.tile(ref)[1]), {6})
            upper = cell.tiles[r['quadrant'] + 4]
            self.assertNotIn(0, layout.tile(upper)[1])
        # Every other unresolved reference must still fail, not silently blank.
        with self.assertRaisesRegex(ValueError, 'unresolved tile'):
            layout.tile(TileRef(0x2C1, 7))

    def test_silph_keeps_independent_metatiles_and_shared_graphics(self):
        silph = self.source.bank('gTileset_SilphCo')
        condo = self.source.bank('gTileset_Condominiums')
        self.assertEqual(silph.source, condo.source)
        self.assertEqual(silph.pixels, condo.pixels)
        self.assertNotEqual(silph.metatiles, condo.metatiles)

    def test_approved_preflight_budget_and_profile_scope(self):
        report = preflight(ROOT / '.local/pokefirered')
        self.assertEqual(report['status'], 'art_preflight_only_not_runtime_import')
        self.assertEqual(report['source_pair_count'], 44)
        self.assertEqual(len(report['school_occluded_reference_repairs']), 4)
        for pair in ('SilphCo','CeladonCity','CeruleanCity','CinnabarIsland','FuchsiaCity','LavenderTown','VermilionCity'):
            entry = next(v for k, v in report['tilesets'].items() if k.endswith('/gTileset_' + pair))
            self.assertLessEqual(entry['primary']['palette_count'], 6)
            self.assertLessEqual(entry['secondary']['palette_count'], 7)


if __name__ == '__main__':
    unittest.main()
