"""Host checks for the pinned Kanto and Sinnoh source snapshots."""

from collections import deque
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools import gba_build


KANTO_START = 'MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F', 6, 7
SINNOH_START = 'MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F', 6, 7


class M3DonorSnapshotTest(unittest.TestCase):
    def check_donor_snapshot(self, region, repo_name, expected_commit):
        root = gba_build.ROOT
        lock = json.loads((root / "config/gba-engine.lock.json").read_text())
        self.assertEqual(lock["donors"][region]["commit"], expected_commit)
        _, local = gba_build.private_paths(root, lock["base_engine"])
        donor = local / repo_name
        if not donor.is_dir():
            self.skipTest(f"Private pinned {repo_name} checkout unavailable")

        gba_build.verify_upstream(donor, expected_commit)
        paths = ("Makefile", "README.md")
        with tempfile.TemporaryDirectory(prefix=f"horizon-{region}-test-") as workspace:
            stage = Path(workspace)
            locked_blobs = {
                path: subprocess.check_output(
                    ["git", "--no-optional-locks", "show", f"{expected_commit}:{path}"],
                    cwd=donor,
                )
                for path in paths
            }
            for snapshot in (stage / "first", stage / "second"):
                gba_build.extract_commit(donor, expected_commit, snapshot, paths)
                self.assertEqual({p.name for p in snapshot.iterdir()}, set(paths))
                for path, expected in locked_blobs.items():
                    self.assertEqual((snapshot / path).read_bytes(), expected, path)
                # Staging edits must leave the donor and subsequent snapshots intact.
                (snapshot / "Makefile").write_bytes(b"staging-only edit\n")
        gba_build.verify_upstream(donor, expected_commit)

    def test_firered_snapshot(self):
        self.check_donor_snapshot("kanto", "pokefirered", "ce6406d8c2eaf46d543c8a2606de0c3cb1951982")

    def test_platinum_snapshot(self):
        self.check_donor_snapshot("sinnoh", "pokeplatinum", "1dc13dcea40c04ab53f1f607de46023dc409ef20")


def frlg_metatile_path(tree, layout, role):
    import re
    headers = (tree / 'src/data/tilesets/headers.h').read_text()
    definitions = (tree / 'src/data/tilesets/metatiles.h').read_text()
    symbol = layout[role + '_tileset']
    header = re.search(r'const struct Tileset ' + symbol + r' =\s*\{(.*?)\};', headers, re.S)[1]
    metatiles = re.search(r'\.metatiles = (\w+)', header)[1]
    path = re.search(metatiles + r'\[\] = INCBIN_U16\("([^"]+/metatiles.bin)"', definitions)[1]
    return tree / path


def native_frlg_signatures(tree, layout):
    """Independent compiled FRLG reader (640/384 tiles, 7/6 palettes, u32 attrs)."""
    from functools import cache
    from struct import unpack_from
    from tools.ds_to_gba.tilesets import read_native_sheet
    banks, palettes = [], {}
    for role in ('primary','secondary'):
        metatiles = frlg_metatile_path(tree, layout, role)
        path = metatiles.parent
        banks.append((read_native_sheet((path/'tiles.png').read_bytes()),
                      metatiles.read_bytes(), (path/'metatile_attributes.bin').read_bytes()))
        start,end = (0,7) if role=='primary' else (7,13)
        palettes.update({i:(path/f'palettes/{i:02}.pal').read_bytes() for i in range(start,end)})
    @cache
    def signature(block):
        n = block & 1023
        bank,index = (0,n) if n < 640 else (1,n-640)
        attrs = unpack_from('<I',banks[bank][2],index*4)[0]
        refs = []
        for word in unpack_from('<8H',banks[bank][1],index*16):
            tile = word & 1023
            tb,ti = (0,tile) if tile<640 else (1,tile-640)
            pixels = banks[tb][0][ti]
            refs.append((pixels,palettes[word>>12],word&0xC00) if any(pixels) else (pixels,None,0))
        return attrs,tuple(refs)
    return signature


def reachable(maps, start):
    def elevation_at(key, x, y):
        m = maps[key]
        return m['blocks'][y * m['width'] + x] >> 12

    initial = (*start, elevation_at(*start))
    reached, seen, queue = {start}, {initial}, deque([initial])
    while queue:
        key, x, y, elevation = queue.popleft()
        source = maps[key]
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            target, nx, ny = key, x + dx, y + dy
            direction = ('left' if nx < 0 else 'right' if nx >= source['width'] else
                         'up' if ny < 0 else 'down' if ny >= source['height'] else None)
            if direction:
                connection = next((c for c in source['connections'] or []
                                   if c['direction'] == direction), None)
                if connection is None:
                    continue
                target = connection['map']
                dest = maps[target]
                if direction in ('left', 'right'):
                    nx = dest['width'] - 1 if direction == 'left' else 0
                    ny -= connection['offset']
                else:
                    nx -= connection['offset']
                    ny = dest['height'] - 1 if direction == 'up' else 0
            dest = maps[target]
            if not (0 <= nx < dest['width'] and 0 <= ny < dest['height']):
                continue
            warp = next((w for w in dest['warp_events'] if (w['x'], w['y']) == (nx, ny)), None)
            block = dest['blocks'][ny * dest['width'] + nx]
            if block & 0xC00 and warp is None:
                continue
            next_elevation = block >> 12
            # Elevation 0 permits transitions. Multi-level tiles accept
            # any elevation and preserve it while the player crosses.
            if elevation != 0 and next_elevation not in (0, 15, elevation):
                continue
            if any((e['x'], e['y']) == (nx, ny) and e['flag'] == '0' for e in dest['object_events']):
                continue
            reached.add((target, nx, ny))
            if warp:
                target = warp['dest_map']
                landing = maps[target]['warp_events'][int(warp['dest_warp_id'])]
                nx, ny = landing['x'], landing['y']
                next_elevation = elevation_at(target, nx, ny)
                reached.add((target, nx, ny))
            elif 15 in (next_elevation, elevation_at(key, x, y)):
                next_elevation = elevation
            point = target, nx, ny, next_elevation
            if point not in seen:
                seen.add(point)
                queue.append(point)
    return reached


class M3ConversionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import argparse
        cls.root = gba_build.ROOT
        cls.lock = json.loads((cls.root / 'config/gba-engine.lock.json').read_text())
        cls.upstream, cls.local = gba_build.private_paths(cls.root, cls.lock['base_engine'])
        for repo, pin in ((cls.upstream, cls.lock['base_engine']['commit']), *(
                (cls.local / repo, cls.lock['donors'][region]['commit']) for region, repo in
                (('johto', 'pokeheartgold'), ('kanto', 'pokefirered'), ('sinnoh', 'pokeplatinum')))):
            if not repo.is_dir():
                raise unittest.SkipTest('Pinned private map donors unavailable')
            gba_build.verify_upstream(repo, pin)
        cls.work = tempfile.TemporaryDirectory(prefix='horizon-m3-test-')
        cls.tree = Path(cls.work.name) / 'first'
        cls.inputs = gba_build.build_inputs(cls.root, argparse.Namespace(command='test', profile='m3'))
        cls.patches = sorted(patch for patch in (cls.root / 'patches/gba').glob('*.patch')
                             if patch.name != '11_world_championship_m5.patch')
        gba_build.prepare_tree(cls.tree, cls.upstream, cls.lock['base_engine']['commit'], cls.patches, cls.inputs)
        cls.report = gba_build.convert_profile(cls.tree, cls.local, cls.lock, 'm3')
        cls.maps = json.loads((cls.tree / 'm3-conversion-maps.json').read_text())
        cls.layouts = {l['id']: l for l in json.loads((cls.tree / 'data/layouts/layouts.json').read_text())['layouts']}

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_two_tree_byte_identity_and_donor_hygiene(self):
        second = Path(self.work.name) / 'second'
        gba_build.prepare_tree(second, self.upstream, self.lock['base_engine']['commit'], self.patches, self.inputs)
        self.assertEqual(gba_build.convert_profile(second, self.local, self.lock, 'm3'), self.report)
        def files(tree):
            return {str(p.relative_to(tree)): gba_build.digest(p) for p in tree.rglob('*') if p.is_file()}
        self.assertEqual(files(self.tree), files(second))
        for region, repo in (('johto', 'pokeheartgold'), ('kanto', 'pokefirered'), ('sinnoh', 'pokeplatinum')):
            gba_build.verify_upstream(self.local / repo, self.lock['donors'][region]['commit'])
        gba_build.verify_upstream(self.upstream, self.lock['base_engine']['commit'])

    def map_data(self):
        names = ['PalletTown_Frlg', 'PalletTown_PlayersHouse_1F_Frlg', 'PalletTown_PlayersHouse_2F_Frlg',
                 'PalletTown_RivalsHouse_Frlg', 'PalletTown_ProfessorOaksLab_Frlg']
        names += [m['name'] if m['name'].startswith('Kanto_') else 'Sinnoh_' + m['name'] for m in self.maps]
        result = {}
        from struct import unpack
        for name in names:
            metadata = json.loads((self.tree / 'data/maps' / name / 'map.json').read_text())
            layout = self.layouts[metadata['layout']]
            data = (self.tree / layout['blockdata_filepath']).read_bytes()
            result[metadata['id']] = dict(metadata, width=layout['width'], height=layout['height'],
                                          layout_data=layout, blocks=unpack(f'<{len(data)//2}H', data))
        return result

    def test_warps_approaches_connections_and_reserved_ids(self):
        maps = self.map_data()
        groups = json.loads((self.tree / 'data/maps/map_groups.json').read_text())
        self.assertEqual(groups['group_order'][75:78], ['gMapGroup_Johto', 'gMapGroup_Kanto', 'gMapGroup_Sinnoh'])
        self.assertEqual(groups['gMapGroup_Kanto'][:2], ['Kanto_PalletTown_HorizonHouse_2F', 'Kanto_PalletTown_HorizonHouse_1F'])
        self.assertEqual(groups['gMapGroup_Sinnoh'][:2], ['Sinnoh_TwinleafTown_GuestHouse_2F', 'Sinnoh_Route219'])
        directions = dict(left='right', right='left', up='down', down='up')
        for key, m in maps.items():
            occupied = {(e['x'], e['y']) for e in m['object_events'] if e['flag'] == '0'}
            for i, warp in enumerate(m['warp_events']):
                target = maps[warp['dest_map']]
                reverse = target['warp_events'][int(warp['dest_warp_id'])]
                self.assertEqual(reverse['dest_map'], key)
                # FRLG's paired exit mats share one town door and return anchor.
                if key.startswith(('MAP_SINNOH_', 'MAP_KANTO_')):
                    self.assertEqual(int(reverse['dest_warp_id']), i)
                x, y = warp['x'], warp['y']
                approaches = [(x+dx, y+dy) for dx,dy in ((0,1),(0,-1),(1,0),(-1,0))
                              if 0 <= x+dx < m['width'] and 0 <= y+dy < m['height']]
                self.assertTrue(any(not m['blocks'][ay*m['width']+ax] & 0xC00 and
                                    m['blocks'][ay*m['width']+ax] >> 12 == 3 and (ax, ay) not in occupied
                                    for ax, ay in approaches), (key, i))
            if not key.startswith('MAP_SINNOH_'):
                continue
            for c in m['connections'] or []:
                self.assertIn(dict(map=key, direction=directions[c['direction']], offset=-c['offset']),
                              maps[c['map']]['connections'])
        expected = {('MAP_SINNOH_TWINLEAF_TOWN', 'MAP_SINNOH_ROUTE201'),
                    ('MAP_SINNOH_ROUTE201', 'MAP_SINNOH_VERITY_LAKEFRONT'),
                    ('MAP_SINNOH_VERITY_LAKEFRONT', 'MAP_SINNOH_LAKE_VERITY'),
                    ('MAP_SINNOH_ROUTE201', 'MAP_SINNOH_SANDGEM_TOWN'),
                    ('MAP_SINNOH_SANDGEM_TOWN', 'MAP_SINNOH_ROUTE219')}
        for a,b in expected:
            self.assertIn(b, {c['map'] for c in maps[a]['connections']})

    def test_bank_budgets_and_heal_service_geometry(self):
        for name, b in self.report['m3']['tilesets'].items():
            self.assertLessEqual(b['tile_count'], 512, name)
            self.assertLessEqual(b['palette_count'], 6 if name.endswith('Primary') else 7, name)
        maps = self.map_data()
        center = maps['MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F']
        self.assertEqual((center['object_events'][0]['x'], center['object_events'][0]['y']), (8,7))
        self.assertTrue(center['blocks'][8*20+8] & 0xC00)
        self.assertTrue(center['blocks'][6*20+14] & 0xC00)
        self.assertFalse(center['blocks'][9*20+8] & 0xC00)
        heals = json.loads((self.tree / 'src/data/heal_locations.json').read_text())['heal_locations']
        self.assertEqual({h['id'] for h in heals if h['id'].startswith(('HEAL_LOCATION_SINNOH_', 'HEAL_LOCATION_KANTO_PALLET_HORIZON'))},
                         {'HEAL_LOCATION_SINNOH_TWINLEAF', 'HEAL_LOCATION_SINNOH_SANDGEM', 'HEAL_LOCATION_KANTO_PALLET_HORIZON'})

    def test_strict_compiled_walkable_art_allowlist(self):
        self.check_compiled_walkable_art()

    def check_compiled_walkable_art(self):
        """Check every reachable standing cell and all elevation-3 floor, even in closed booths.

        References come from explicit native metatiles and immutable FRLG layouts.
        """
        from dataclasses import replace
        from struct import iter_unpack
        from tools.ds_to_gba.johto_art import NativeArt, ArtPair
        from tools.ds_to_gba.m3_art import SinnohArt, KantoArt
        from tools.ds_to_gba.johto_interior import ROOMS, exit_mat, center_emblem
        from tools.ds_to_gba.tilesets import encode_emerald_tilesets, BLANK_PALETTE
        from test_ds_to_gba import compiled_metatile_art, read_compiled_tilesets
        native = NativeArt(self.tree)
        def signatures(art, cells):
            if not art.primary.palettes:
                art.primary.palettes.append(BLANK_PALETTE)
            emitted = [b.files for b in encode_emerald_tilesets(art.primary.tileset(), art.secondary.tileset())]
            signature = compiled_metatile_art(emitted)
            return {signature(c) for c in cells}
        references = {}
        for region in ('Sinnoh', 'Kanto'):
            for theme, room in ROOMS.items():
                if theme not in ('Home', 'Center', 'Link', 'Lab', 'Mart'):
                    continue
                art = SinnohArt(native, 'building') if region == 'Sinnoh' else ArtPair(native, 'building')
                floor = art.art(room.floor, room.source)
                cells = [art.register(replace(floor, layer_type=1)), exit_mat(art, floor, 0x61),
                         art.cell(0x211, 'brendans_mays_house', behavior=0x61, covered=True)]
                if theme == 'Center':
                    cells += [center_emblem(art, floor, x, y) for y in range(3) for x in range(3)]
                references[region, theme] = signatures(art, cells)
        art = SinnohArt(native, 'general')
        cells = [art.cell(n, covered=True) for n in (1,4)]
        cells += [art.cell(n, 'petalburg') for n in (0x118,0x119,0x11A,0x120,0x121,0x122,0x128,0x129,0x12A,0x201)]
        cells += [art.cell(0x00D, behavior=2), art.cell(0x121, behavior=0x21), art.cell(0x221,'pacifidlog',covered=True)]
        cells += [art.cell(n,'petalburg',behavior=0x61) for n in (0x21,0x41,0x61,0x121,0x248,0x249,0x287)]
        references['Sinnoh','Exterior'] = signatures(art, cells)
        art = KantoArt(native)
        # FRLG's explicit grass, path, flowers and town paving vocabulary.
        cells = [art.cell(n,'pallet_town_frlg') for n in
                 (0x2A6,0x2A7,0x2AE,0x2AF,0x28E,0x28F,0x285,0x286,0x296,0x297,0x011,0x2C7,0x29E,0x2C6,
                  0x295,0x2A5,0x2BF,0x2BE,0x2CE,0x004,0x008,0x009,0x28C,0x290,0x288,0x2B6,
                  0x29F,0x00E,0x00F)]
        cells += [art.cell(n,'pallet_town_frlg',behavior=0x61) for n in (0x2A3,0x2AC)]
        deck = ArtPair(native,'general',art.primary); deck.secondary = art.secondary
        cells += [deck.cell(0x221,'pacifidlog',covered=True)]
        references['Kanto','Exterior'] = signatures(art,cells)
        from tools.ds_to_gba.sinnoh_interiors import kind
        from tools.ds_to_gba.sinnoh import EXTERIORS
        maps = self.map_data()
        reached = reachable(maps, KANTO_START) | reachable(maps, SINNOH_START)
        for key, m in maps.items():
            layout = m['layout_data']
            if key.startswith('MAP_SINNOH_') or key.startswith('MAP_KANTO_') or key == 'MAP_PALLET_TOWN':
                compiled = compiled_metatile_art(read_compiled_tilesets(self.tree, layout))
                region = 'Sinnoh' if key.startswith('MAP_SINNOH_') else 'Kanto'
                name = m['name'].removeprefix('Sinnoh_')
                theme = 'Exterior' if name in EXTERIORS or key == 'MAP_PALLET_TOWN' else kind(name)
                allowed = references[region,theme]
            else:
                # Untouched FRLG rooms: the immutable native layout provides the
                # independent standing-cell vocabulary, including paired exits.
                original = next(l for l in json.loads((self.upstream/'data/layouts/layouts.json').read_text())['layouts'] if l['id']==m['layout'])
                self.assertEqual((self.tree/layout['blockdata_filepath']).read_bytes(),
                                 (self.upstream/original['blockdata_filepath']).read_bytes())
                expected = native_frlg_signatures(self.upstream, original)
                compiled = native_frlg_signatures(self.tree, layout)
                source_blocks = [b[0] for b in iter_unpack('<H', (self.upstream/original['blockdata_filepath']).read_bytes())]
                allowed = {expected(b) for b in source_blocks if not b & 0xC00}
            for i, block in enumerate(m['blocks']):
                if block & 0xC00:
                    continue
                y, x = divmod(i, m['width'])
                if block >> 12 == 3 or (key, x, y) in reached:
                    self.assertTrue(compiled(block) in allowed, (key, x, y, block & 1023))

    def test_full_guard_rejects_mirrored_wall_on_raised_floor(self):
        from struct import pack_into, unpack_from

        key = 'MAP_PALLET_TOWN_PLAYERS_HOUSE_2F'
        room = self.map_data()[key]
        layout = room['layout_data']
        self.assertEqual(room['blocks'][6 * room['width'] + 3], 0x4295)
        north_wall = room['blocks'][2] & 1023  # Solid north wall at (2, 0).
        primary = frlg_metatile_path(self.tree, layout, 'primary')
        secondary = frlg_metatile_path(self.tree, layout, 'secondary')
        wall = unpack_from('<8H', primary.read_bytes(), north_wall * 16)
        original = secondary.read_bytes()
        modified = bytearray(original)
        pack_into('<8H', modified, (0x295 - 640) * 16, *(wall[i ^ 1] ^ 0x400 for i in range(8)))
        try:
            secondary.write_bytes(modified)
            with self.assertRaisesRegex(AssertionError, rf"'{key}', 3, 6, 661"):
                self.check_compiled_walkable_art()
        finally:
            secondary.write_bytes(original)

    def test_continuous_opening_routes_and_piers_are_reachable(self):
        maps = self.map_data()
        sinnoh = reachable(maps, SINNOH_START)
        kanto = reachable(maps, KANTO_START)
        self.assertTrue(all(any(p[0]==key for p in sinnoh) for key in maps if key.startswith('MAP_SINNOH_')))
        for key,m in maps.items():
            points = sinnoh if key.startswith('MAP_SINNOH_') else kanto
            for i,w in enumerate(m['warp_events']):
                self.assertIn((key,w['x'],w['y']), points, (key,i))
        self.assertIn(('MAP_PALLET_TOWN',10,24),kanto)
        self.assertIn(('MAP_PALLET_TOWN_PLAYERS_HOUSE_2F', 3, 7), kanto)
        self.assertIn(('MAP_PALLET_TOWN_PLAYERS_HOUSE_2F', 3, 6), kanto)
        self.assertIn(('MAP_SINNOH_ROUTE219',13,20),sinnoh)
