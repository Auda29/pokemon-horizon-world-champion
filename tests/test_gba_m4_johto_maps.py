"""Compiled asset and topology contracts for the M4-only Johto expansion."""

from dataclasses import replace
import argparse
from collections import deque
from functools import cache
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import gba_build as build
from ds_to_gba import johto_m4 as johto
from ds_to_gba import sinnoh
from ds_to_gba.johto_art import NativeArt, ArtPair
from ds_to_gba.johto_interior import center_emblem, exit_mat
from ds_to_gba.johto_m4_exterior import COLORS
from ds_to_gba.johto_m4_rooms import BACKDROPS, THEMES, draw_room
from ds_to_gba.tilesets import encode_emerald_tilesets, read_native_sheet
from ds_to_gba.native_assembly import GENERAL_ANIMATION_RANGES
from ds_to_gba.johto_native_slice import SLICE_MAPS
from test_ds_to_gba import compiled_metatile_art

# Explicit stock Emerald floor and carpet recipes. The converter's room table
# may change without changing the acceptance criteria for compiled standing art.
INTERIOR_FLOORS = {
    'Home': ('brendans_mays_house', (0x201,), 'cedar'),
    'Lab': ('lab', (0x202,), ''),
    'Center': ('pokemon_center', (0x202,), ''),
    'Link': ('cable_club', (0x202,), ''),
    'Mart': ('shop', (0x202,), ''),
    'Gate': ('pokemon_school', (0x202,), ''),
    'School': ('pokemon_school', (0x203,), ''),
    'Gym': ('petalburg_gym', (0x201,), ''),
    'Tower': ('petalburg_gym', (0x201,), 'cedar'),
    'Cave': ('cave', (0x211,), ''),
    'Ice': ('cave', (0x385,), ''),
    'League': ('elite_four', (0x22C, 0x248, 0x242, 0x24C), ''),
    'Burned': ('petalburg_gym', (0x201,), 'cedar'),
    'Dungeon': ('pokemon_school', (0x202,), ''),
    'Radio': ('pokemon_school', (0x202,), ''),
}


def trusted_art(native, kind):
    """Independent recipe allowlist: no roofs, walls, facades, or void entries.

    Resolve pixel bytes, palette bytes, flips and behaviors, not generated IDs.
    Mirroring a wall or swapping a tile ID cannot satisfy this comparison.
    """
    pair = ArtPair(
        native,
        'general' if kind in ('Exterior', 'Harbor', 'Cave', 'Ice', 'Lake') else 'building',
        style='outdoor' if kind in ('Exterior', 'Harbor', 'Lake') else '',
    )
    cells = {}
    if kind in ('Exterior', 'Lake'):
        street = (0x118, 0x119, 0x11A, 0x120, 0x121, 0x122, 0x128, 0x129, 0x12A, 0x201)
        water = (
            0x0A1,
            0x0B0,
            0x0B1,
            0x0B2,
            0x0B8,
            0x0BA,
            0x0C8,
            0x0C9,
            0x0CA,
            0x0D0,
            0x0D1,
            0x0D2,
            0x0D8,
            0x0D9,
            0x0DA,
        )
        cells[0] = [pair.cell(n, covered=True) for n in (1, 4)] + [
            pair.cell(n, 'petalburg') for n in street
        ]
        for semantic, n in ((1, 0x00D), (2, 0x015), (5, 0x121), (6, 0x0A7)):
            cells[semantic] = [pair.cell(n, behavior=johto.BEHAVIORS[semantic])]
        for semantic in (3, 4):
            cells[semantic] = [
                pair.cell(n, behavior=johto.BEHAVIORS[semantic], covered=True) for n in water
            ]
        cells[13] = [pair.cell(0x221, 'pacifidlog', covered=True)]
        for semantic in (8, 9):
            cells[semantic] = [
                exit_mat(pair, pair.art(0x121, 'petalburg'), johto.BEHAVIORS[semantic])
            ]
    elif kind == 'Harbor':
        harbor_boards = (0x220, 0x221, 0x224, 0x228, 0x229, 0x22C)
        cells[4] = [pair.cell(0x0A1, behavior=0x15, covered=True)]
        boards = pair.art(0x221, 'pacifidlog')
        cells[8] = [exit_mat(pair, replace(boards, tiles=boards.tiles[4:] * 2), 0x61)]
        cells[13] = [pair.cell(n, 'pacifidlog', covered=True) for n in harbor_boards]
    else:
        source, numbers, style = INTERIOR_FLOORS[kind]
        for number in numbers:
            base = pair.art(number, source, style)
            if not any(r.tile for r in base.tiles[:4]):
                base = replace(base, tiles=base.tiles[4:] + base.tiles[:4])
            for semantic in (0, 1, 2, 3, 4, 5, 6, 8, 9, 13):
                floor = pair.art(0x0A1) if kind in ('Cave', 'Ice') and semantic in (3, 4) else base
                behavior = johto.BEHAVIORS[semantic]
                c = (
                    exit_mat(pair, floor, behavior)
                    if semantic in (8, 9)
                    else pair.register(replace(floor, behavior=behavior, layer_type=1))
                )
                cells.setdefault(semantic, []).append(c)
        if kind == 'Center':
            cells[0].extend(center_emblem(pair, base, x, y) for x in range(3) for y in range(3))

    if kind == 'Lake':
        # Validate paired lower/upper quadrants from water, the two edges,
        # or a corner where both neighboring edges are land.
        quadrant_choices = (
            (0x0D0, 0x0C9, 0x0C8),
            (0x0D2, 0x0C9, 0x0CA),
            (0x0D0, 0x0D9, 0x0D8),
            (0x0D2, 0x0D9, 0x0DA),
        )
        quadrants = []
        for edges in quadrant_choices:
            allowed = []
            for n in (0x0A1, *edges):
                tile = pair.art(n)
                allowed.append(pair.register(replace(tile, behavior=0x15, layer_type=1)))
            quadrants.append(allowed)
    for bank in (pair.primary, pair.secondary):
        if not bank.palettes:
            bank.palettes.append(((0, 0, 0),) * 16)
    artwork = compiled_metatile_art(
        [
            bank.files
            for bank in encode_emerald_tilesets(pair.primary.tileset(), pair.secondary.tileset())
        ]
    )
    trusted = {semantic: {artwork(c) for c in group} for semantic, group in cells.items()}
    if kind == 'Lake':
        from itertools import product

        pairs = []
        for i, choices in enumerate(quadrants):
            pairs.append({(refs[i], refs[4 + i]) for c in choices for _, refs in (artwork(c),)})
        trusted[4] = {
            (0x1015, tuple(q[0] for q in recipe) + tuple(q[1] for q in recipe))
            for recipe in product(*pairs)
        }
    return trusted


@cache
def room_pixels(kind, role):
    candidates = set()
    for detail in range(16):
        pixels = draw_room(kind, role, detail)
        if pixels is None:
            continue
        candidates.add(tuple(b''.join(pixels[(y + row) * 16 + x:(y + row) * 16 + x + 8]
                                       for row in range(8))
                             for y in (0, 8) for x in (0, 8)))
    return candidates


@cache
def normalized_art(art):
    """Compare visible native tile data after index packing and flip deduplication."""
    attrs,refs=art
    result=[]
    for pixels,palette,flip in refs:
        colors=[tuple(map(int,line.split())) for line in palette.decode().splitlines()[3:]] if palette else [(0,0,0)]*16
        result.append(tuple(colors[pixels[(7-y if flip&0x800 else y)*8+(7-x if flip&0x400 else x)]] if pixels[(7-y if flip&0x800 else y)*8+(7-x if flip&0x400 else x)] else None for y in range(8) for x in range(8)))
    return attrs,tuple(result)


@unittest.skipIf(Image is None, 'Pillow is required to compile private Johto art')
class JohtoMapsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = json.loads((ROOT / 'config/gba-engine.lock.json').read_text())
        cls.upstream, cls.local = build.private_paths(ROOT, cls.lock['base_engine'])
        if not cls.upstream.is_dir():
            raise unittest.SkipTest('Private pinned donors unavailable')
        cls.work = tempfile.TemporaryDirectory(prefix='m4-johto-contract-')
        cls.trees = []
        for i in range(2):
            tree = Path(cls.work.name) / str(i)
            build.prepare_tree(
                tree,
                cls.upstream,
                cls.lock['base_engine']['commit'],
                sorted(patch for patch in (ROOT / 'patches/gba').glob('*.patch')
                       if patch.name != '11_world_championship_m5.patch'),
                build.build_inputs(ROOT, argparse.Namespace(profile='m4', command='build')),
            )
            build.convert_profile(tree, cls.local, cls.lock, 'm4')
            cls.trees.append(tree)
        cls.tree = cls.trees[0]
        cls.layouts = json.loads((cls.tree / 'data/layouts/layouts.json').read_text())['layouts']
        cls.maps = json.loads((cls.tree / 'm4-johto-conversion-maps.json').read_text())
        cls.byname = {m['name']: m for m in cls.maps}
        # M4.3a appends native exit mats to the shared Indigo rooms. Validate
        # them as portals while retaining all original Johto standing-art checks.
        runtime = json.loads((cls.tree / 'm4-kanto-runtime-budget.json').read_text())
        for target, portals in runtime['shared_portals'].items():
            name = next(n for n in cls.byname if johto.map_id(n) == target)
            m = cls.byname[name]
            original = {(w['x'], w['y']) for w in m['warps']}
            for portal in portals:
                if (portal['x'], portal['y']) not in original:
                    m['semantics'][portal['y'] * m['width'] + portal['x']] = 8
        cls.byid = {johto.map_id(m['name']): m for m in cls.maps}
        cls.events = {
            m['name']: json.loads(
                (cls.tree / 'data/maps' / ('Johto_' + m['name']) / 'map.json').read_text()
            )
            for m in cls.maps
        }
        cls.blocks = {
            m['name']: struct.unpack(
                '<' + str(m['width'] * m['height']) + 'H',
                (cls.tree / 'data/layouts' / ('Johto_' + m['name']) / 'map.bin').read_bytes(),
            )
            for m in cls.maps
        }

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_z_generated_map_tables_keep_archived_slots_as_null_holes(self):
        import subprocess
        subprocess.run(['make', '-C', str(self.tree / 'tools/mapjson')], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        files = sorted((self.tree / 'data/maps').glob('*/map.json'))
        subprocess.run([str(self.tree / 'tools/mapjson/mapjson'), 'groups', 'emerald',
                        'data/maps/map_groups.json', *(str(p.relative_to(self.tree)) for p in files),
                        'data/maps', 'include/constants'], cwd=self.tree, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        import re
        groups = json.loads((self.tree / 'data/maps/map_groups.json').read_text())
        text = (self.tree / 'data/maps/groups.inc').read_text()
        for name in ('gMapGroup_Dungeons_Frlg', 'gMapGroup_TownsAndRoutes_Frlg', 'gMapGroup_IndoorCinnabar_Frlg',
                     'gMapGroup_IndoorCeladon_Frlg'):
            section = text.split(name + '::\n')[1].split('\n\n')[0]
            pointers = re.findall(r'\.4byte (\w+)', section)
            self.assertEqual(len(pointers), len(groups[name]), name)
            for i, map_name in enumerate(groups[name]):
                row = next((r for r in json.loads((self.tree / 'm4-kanto-runtime-budget.json').read_text())['maps'].values()
                            if r['name'] == map_name), None)
                if row:
                    self.assertEqual(pointers[i], map_name)
        cinnabar = text.split('gMapGroup_IndoorCinnabar_Frlg::\n')[1].split('\n\n')[0]
        self.assertEqual(re.findall(r'\.4byte (\w+)', cinnabar)[:6],
                         ['NULL'] * 5 + ['CinnabarIsland_PokemonCenter_1F_Frlg'])

    def test_two_tree_byte_identity_and_clean_donors(self):
        for repo, commit in [('pokeemerald-expansion', self.lock['base_engine']['commit'])] + [
            (r, self.lock['donors'][k]['commit'])
            for r, k in [
                ('pokeheartgold', 'johto'),
                ('pokefirered', 'kanto'),
                ('pokeplatinum', 'sinnoh'),
            ]
        ]:
            build.verify_upstream(self.local / repo, commit)

        def generated(tree):
            files = [p for p in tree.rglob('*') if p.is_file()]
            return {
                str(p.relative_to(tree)): hashlib.sha256(p.read_bytes()).digest() for p in files
            }

        self.assertEqual(generated(self.trees[0]), generated(self.trees[1]))

    def test_canonical_actors_and_blocked_route36(self):
        from ds_to_gba.johto_actors import ACTORS
        lake_scripts = (self.tree / 'data/maps/Johto_LakeOfRage/scripts.inc').read_text()
        self.assertEqual(lake_scripts.count('MAP_SCRIPT_ON_TRANSITION'), 1)
        self.assertIn('call HorizonM4_SyncRAGE', lake_scripts)
        manifest = json.loads((self.tree / 'm4-johto-actor-manifest.json').read_text())
        for bank in manifest['banks'].values():
            for entry in bank.values():
                if entry['actor'] == 'TutorReference':
                    continue
                self.assertTrue(entry['reachable_approaches'], entry['actor'])
                self.assertEqual((entry['x'], entry['y']), (ACTORS[entry['actor']]['x'], ACTORS[entry['actor']]['y']))
        m = self.byname['Route36']
        floor = {(i % m['width'], i // m['width']) for i, b in enumerate(self.blocks['Route36'])
                 if not b & 0xc00 and m['semantics'][i] not in (3, 4)}
        def flood(start, occupied):
            seen, queue = {start}, deque([start])
            while queue:
                for p in johto.neighbors(*queue.popleft()):
                    if p in floor - occupied and p not in seen:
                        seen.add(p)
                        queue.append(p)
            return seen
        self.assertTrue(any((w['x'], w['y']) == (95, 23) for w in m['warps']))
        self.assertFalse(self.blocks['Route36'][22 * m['width'] + 94] & 0xc00)
        closed = {(63, 22), (74, 22)}
        portals = {(w['x'], w['y']) for w in m['warps']} - {(95, 22)}
        self.assertIn((64, 22), flood((95, 22), closed | portals))
        east = flood((95, 22), closed)
        self.assertNotIn((22, 14), east)
        self.assertNotIn((47, 0), east)
        # Route35 connection lies at the south edge west of the tree.
        west = flood((26, 31), closed)
        self.assertIn((22, 14), west)
        self.assertTrue({(22, 14), (47, 0)} <= flood((95, 22), {(74, 22)}))
        for leader in ('Will', 'Koga', 'Bruno', 'Karen'):
            room = self.byname['IndigoPlateau_' + leader + 'Room']
            self.assertTrue(any(w['y'] == 22 for w in room['warps']))

    def test_m4_pallet_retires_the_temporary_pier(self):
        pallet = json.loads((self.tree / 'data/maps/PalletTown_Frlg/map.json').read_text())
        layouts = json.loads((self.tree / 'data/layouts/layouts.json').read_text())['layouts']
        layout = next(m for m in layouts if m['id'] == pallet['layout'])
        self.assertEqual((layout['width'], layout['height']), (24, 20))
        self.assertFalse(any('SAILOR' in actor['graphics_id'] for actor in pallet['object_events']))
        self.assertEqual({conn['direction'] for conn in pallet['connections']}, {'up', 'down'})

    def test_ids_sections_and_group_limits(self):
        groups = json.loads((self.tree / 'data/maps/map_groups.json').read_text())
        self.assertTrue(all(len(groups[g]) <= 127 if g in {'gMapGroup_Johto', 'gMapGroup_Sinnoh50', 'gMapGroup_Sinnoh51'} else len(groups[g]) <= 126
                            for g in groups['group_order']))
        self.assertEqual(len(groups['gMapGroup_Johto']), 127)
        self.assertEqual(groups['gMapGroup_Johto'][125:],
                         ['Johto_MtSilverReserved', 'Johto_MtSilverSummit'])
        self.assertEqual(groups['gMapGroup_Johto'][:28], ['Johto_' + m[0] for m in johto.LEGACY])
        self.assertEqual(groups['group_order'][78], 'gMapGroup_Johto2')
        self.assertNotIn(0x4B7E, [m['id'] for m in self.maps])
        for i, m in enumerate(self.maps):
            self.assertEqual(m['id'], johto.packed_id(i))
            self.assertLessEqual((m['width'] + 15) * (m['height'] + 14), 10240, m['name'])
        self.assertEqual(
            groups['gMapGroup_Kanto'][:2],
            ['Kanto_PalletTown_HorizonHouse_2F', 'Kanto_PalletTown_HorizonHouse_1F'],
        )
        sections = json.loads(
            (self.tree / 'src/data/region_map/region_map_sections.json').read_text()
        )['map_sections']
        keys = [s['id'] for s in sections]
        self.assertGreater(
            keys.index('MAPSEC_JOHTO_AZALEA_TOWN'),
            max(keys.index('MAPSEC_SINNOH_' + section) for _, _, section in sinnoh.MAPS),
        )
        self.assertGreater(keys.index('MAPSEC_SINNOH_JUBILIFE_CITY'),
                           max(i for i, k in enumerate(keys) if k.startswith('MAPSEC_JOHTO_')))

    def test_sinnoh_exclusion_seals_preserve_all_runtime_border_connections(self):
        registry=json.loads((self.tree/'m4-sinnoh-runtime-budget.json').read_text())['maps']
        groups=json.loads((self.tree/'data/maps/map_groups.json').read_text())
        layouts={row['id']:row for row in self.layouts};serialized={}
        for key,row in registry.items():
            packed=row['packed_id'];name=groups[groups['group_order'][packed>>8]][packed&255]
            metadata=json.loads((self.tree/'data/maps'/name/'map.json').read_text());layout=layouts[metadata['layout']]
            blocks=tuple(v[0] for v in struct.iter_unpack('<H',(self.tree/layout['blockdata_filepath']).read_bytes()))
            serialized[key]=(layout['width'],layout['height'],blocks)
        count=0
        for key,row in registry.items():
            w,h,blocks=serialized[key]
            for connection in row['connections']:
                target=connection['map'];tw,th,other=serialized[target];offset=connection['offset'];direction=connection['direction'];pairs=[]
                for value in range(w if direction in ('up','down') else h):
                    x,y,tx,ty={'up':(value,0,value-offset,th-1),'down':(value,h-1,value-offset,0),
                                'left':(0,value,tw-1,value-offset),'right':(w-1,value,0,value-offset)}[direction]
                    if 0<=tx<tw and 0<=ty<th:pairs.append((blocks[y*w+x],other[ty*tw+tx]))
                self.assertTrue(any(not (a|b)&0xC00 and a>>12==b>>12 for a,b in pairs),(key,target))
                self.assertEqual(row['tilesets'],registry[target]['tilesets'])
                count+=1
        self.assertEqual(count,82)

    def test_radio_tower_art_stays_within_two_tiles_of_the_floor(self):
        for floor in range(1, 6):
            name = f'RadioTower_{floor}F'
            m = self.byname[name]
            width = m['width']
            blocks = self.blocks[name]
            border = (self.tree / 'data/layouts' / ('Johto_' + name) / 'border.bin').read_bytes()
            void = struct.unpack_from('<H', border)[0] & 1023
            floor_cells = {(i % width, i // width) for i, block in enumerate(blocks) if not block & 0xC00}
            for i, block in enumerate(blocks):
                x, y = i % width, i // width
                if not block & 0xC00:
                    continue
                near_floor = any(p in floor_cells for p in (*johto.neighbors(x, y), (x, y + 2)))
                self.assertEqual((block & 1023) != void, near_floor, (name, x, y))

    def test_reciprocal_warps_and_approaches(self):
        for m in self.maps:
            blocks = self.blocks[m['name']]
            occupied = {(o['x'], o['y']) for o in self.events[m['name']]['object_events']}
            for i, w in enumerate(m['warps']):
                target = self.byid[w['dest_map']]
                r = target['warps'][int(w['dest_warp_id'])]
                self.assertEqual(
                    (r['dest_map'], int(r['dest_warp_id'])),
                    (johto.map_id(m['name']), i),
                    (m['name'], i),
                )
                self.assertFalse(blocks[w['y'] * m['width'] + w['x']] & 0xC00)
                self.assertTrue(
                    any(
                        0 <= x < m['width']
                        and 0 <= y < m['height']
                        and (x, y) not in occupied
                        and not blocks[y * m['width'] + x] & 0xC00
                        for x, y in johto.neighbors(w['x'], w['y'])
                    ),
                    m['name'],
                )
            for c in m['connections']:
                reverse = {'up': 'down', 'down': 'up', 'left': 'right', 'right': 'left'}[
                    c['direction']
                ]
                self.assertIn(
                    dict(map=johto.map_id(m['name']), direction=reverse, offset=-c['offset']),
                    self.byid[c['map']]['connections'],
                )

    def test_continuous_tile_graph_to_every_room(self):
        # Flood actual compiled walkable cells, including elevation 0 and water;
        # cross each warp/connection only from its reachable map coordinates.
        components = {}
        adjacency = {}
        points = {}
        for m in self.maps:
            name = m['name']
            blocks = self.blocks[name]
            comp = {}
            n = 0
            occupied = {o['y'] * m['width'] + o['x'] for o in self.events[name]['object_events']}
            for i, b in enumerate(blocks):
                if b & 0xC00 or i in comp or i in occupied:
                    continue
                comp[i] = n
                queue = deque([i])
                while queue:
                    q = queue.popleft()
                    x, y = q % m['width'], q // m['width']
                    for a, b in johto.neighbors(x, y):
                        k = b * m['width'] + a
                        if (
                            0 <= a < m['width']
                            and 0 <= b < m['height']
                            and k not in comp
                            and k not in occupied
                            and not blocks[k] & 0xC00
                        ):
                            comp[k] = n
                            queue.append(k)
                n += 1
            components[name] = comp

        def node(m, x, y):
            return (m['name'], components[m['name']].get(y * m['width'] + x, -1))

        for m in self.maps:
            for w in m['warps']:
                t = self.byid[w['dest_map']]
                r = t['warps'][int(w['dest_warp_id'])]
                adjacency.setdefault(node(m, w['x'], w['y']), set()).add(node(t, r['x'], r['y']))
            for c in m['connections']:
                t = self.byid[c['map']]
                direction = c['direction']
                offset = c['offset']
                for k in range(m['height'] if direction in ('left', 'right') else m['width']):
                    if direction in ('left', 'right'):
                        p = (0 if direction == 'left' else m['width'] - 1, k)
                        q = (t['width'] - 1 if direction == 'left' else 0, k - offset)
                    else:
                        p = (k, 0 if direction == 'up' else m['height'] - 1)
                        q = (k - offset, t['height'] - 1 if direction == 'up' else 0)
                    if (
                        0 <= q[0] < t['width']
                        and 0 <= q[1] < t['height']
                        and node(m, *p)[1] >= 0
                        and node(t, *q)[1] >= 0
                    ):
                        adjacency.setdefault(node(m, *p), set()).add(node(t, *q))
        first = self.byname['NewBarkTown']
        w = first['warps'][0]
        queue = [node(first, w['x'], w['y'])]
        seen = set()
        while queue:
            p = queue.pop()
            if p in seen:
                continue
            seen.add(p)
            queue.extend(adjacency.get(p, ()))
        self.assertEqual({n for n, _ in seen}, set(self.byname))
        for m in self.maps:
            for w in m['warps']:
                self.assertIn(node(m, w['x'], w['y']), seen, (m['name'], w))

    def compiled_tileset_files(self, m):
        data = self.events[m['name']]
        layout = next(layout for layout in self.layouts if layout['id'] == data['layout'])
        paths = [
            self.tree
            / 'data/tilesets'
            / role
            / (
                'johto_'
                + layout[role + '_tileset']
                .removeprefix('gTileset_Johto')
                .removesuffix(role.title())
                .lower()
            )
            for role in ('primary', 'secondary')
        ]
        return [
            {str(p.relative_to(path)): p.read_bytes() for p in path.rglob('*') if p.is_file()}
            for path in paths
        ]

    def validate_standing_art(self, m, blocks, files, trusted):
        artwork = compiled_metatile_art(files)
        allowed = set(m['allowlist'])
        art = [list(struct.iter_unpack('<8H', bank['metatiles.bin'])) for bank in files]
        normalized_trusted = {semantic: {normalized_art(value) for value in group} for semantic,group in trusted.items()}
        for i, b in enumerate(blocks):
            cell = b & 1023
            role = m['art_roles'][i] if m.get('art_roles') else 'native'
            themed = m['style'] in THEMES
            if m.get('native_assembly') or role in ('animated_water','animated_flowers','native_seam'):
                attrs, refs = artwork(cell)
                if not m['native_assembly'].get('interior') or not b & 0xC00 or role in ('boundary','wall_face'):
                    self.assertTrue(any(any(tile) for tile, _, _ in refs), (m['name'], i, role))
                expected_behavior = 0x20 if role == 'ice' else johto.BEHAVIORS[m['semantics'][i]]
                self.assertEqual(attrs & 255, expected_behavior, (m['name'], i))
                if role == 'native_seam':
                    self.assertLess(cell,512)
                    self.assertEqual(cell,m['seam_metatiles'][str(m['semantics'][i])])
                if not b & 0xC00:
                    self.assertIn(cell, allowed)
                continue
            if themed or role not in ('native', 'native_facade'):
                attrs, refs = artwork(cell)
                colors = THEMES[m['style']].colors if themed else COLORS
                palette_entries = {tuple(map(int, line.split())) for line in
                                   next(p for _, p, _ in refs if p is not None).decode().splitlines()[4:]
                                   } if any(p is not None for _, p, _ in refs) else set()
                if role == 'void':
                    self.assertTrue(b & 0xC00, (m['name'], i, 'walkable void'))
                    self.assertEqual(cell, 0, (m['name'], i, 'painted void'))
                else:
                    self.assertTrue(set(colors[1:]) <= palette_entries, (m['name'], i, role))
                    self.assertEqual(attrs >> 12, 1, (m['name'], i, role))
                    if themed:
                        self.assertFalse(any(p for _, p, _ in refs[4:]), (m['name'], i, role))
                        self.assertIn(tuple(bits for bits, _, _ in refs[:4]), room_pixels(m['style'], role),
                                      (m['name'], i, role))
                if not b & 0xC00:
                    self.assertIn(cell, allowed, (m['name'], i))
                    behavior = 0x20 if role == 'ice' else johto.BEHAVIORS[m['semantics'][i]]
                    self.assertEqual(attrs & 0xFF, behavior, (m['name'], i))
                continue
            if b & 0xC00:
                continue
            self.assertIn(cell, allowed, (m['name'], hex(b)))
            semantic = m['semantics'][i]
            self.assertIn(
                normalized_art(artwork(cell)), normalized_trusted[semantic], (m['name'], i, semantic, 'forbidden standing art')
            )
            refs = art[cell >= 512][cell & 511]
            self.assertTrue(any(r & 1023 for r in refs[:4]), (m['name'], 'void floor'))
            self.assertNotEqual(cell, 0, (m['name'], 'black backdrop'))

    def test_compiled_standing_art_and_tileset_limits(self):
        report = json.loads((self.tree / 'm4-johto-conversion-budget.json').read_text())
        for name, b in report['tilesets'].items():
            self.assertLessEqual(b['tile_count'], 512, name)
            self.assertLessEqual(b['metatile_count'], 512, name)
            self.assertLessEqual(b['palette_count'], 6 if name.endswith('Primary') else 7, name)
        native = NativeArt(self.tree)
        trusted = {}
        for m in self.maps:
            files = self.compiled_tileset_files(m)
            attrs = [
                [value for value, in struct.iter_unpack('<H', bank['metatile_attributes.bin'])]
                for bank in files
            ]
            kind = 'Lake' if m['name'] == 'LakeOfRage' else m['style']
            if kind not in trusted:
                trusted[kind] = {} if kind in THEMES else trusted_art(native, kind)
            self.validate_standing_art(m, self.blocks[m['name']], files, trusted[kind])
            kind = johto.room_kind(m['name'])
            blocks = self.blocks[m['name']]
            if kind in ('Center', 'Link', 'Mart'):
                pts = (
                    [(x, 12) for x in range(5, 12)]
                    if kind == 'Center'
                    else [(x, 7) for x in ((4, 8, 12) if kind == 'Link' else (1, 2, 3))]
                )
                for x, y in pts:
                    b = blocks[y * m['width'] + x]
                    cell = b & 1023
                    self.assertTrue(b & 0xC00, m['name'])
                    self.assertEqual(attrs[cell >= 512][cell & 511] & 0xFF, 0x80, m['name'])
                if kind == 'Center':
                    self.assertTrue(blocks[10 * m['width'] + 12] & 0xC00, m['name'])
                if kind == 'Mart':
                    clerk = next(
                        o
                        for o in self.events[m['name']]['object_events']
                        if o['script'] == 'HorizonM2b_Clerk'
                    )
                    self.assertEqual((clerk['x'], clerk['y']), (3, 6), m['name'])

    def test_native_slice_provenance_animation_and_bank_limits(self):
        report=json.loads((self.tree/'m4-johto-conversion-budget.json').read_text())
        reserved={i for r in GENERAL_ANIMATION_RANGES for i in range(r.first_tile,r.first_tile+r.tile_count)}
        self.assertEqual(len(reserved),60)
        for name in SLICE_MAPS:
            m=self.byname[name]
            evidence=m['native_assembly']
            self.assertEqual(set(evidence['reserved_animation_slots']),reserved)
            self.assertEqual(evidence['animation_callback'],'InitTilesetAnim_General')
            self.assertIn('RUSTBORO_CITY',evidence['donors'])
            files=self.compiled_tileset_files(m)
            self.assertEqual(len(files[0]['tiles.png'])>0,True)
            words=[r for f in files for words in struct.iter_unpack('<8H',f['metatiles.bin']) for r in words]
            used={r&1023 for r in words}
            packed=read_native_sheet(files[0]['tiles.png'])
            source=read_native_sheet((self.tree/'data/tilesets/primary/general/tiles.png').read_bytes())
            for slot in used & reserved:
                self.assertEqual(packed[slot],source[slot],(name,slot,'animation frame index encoding'))
            if name != 'OlivineLighthouse_Exterior':
                self.assertTrue(used & set(range(432,462)),name)
                self.assertTrue(used & set(range(464,474)),(name,'animated shore'))
            for role in ('Primary','Secondary'):
                budget=report['tilesets']['JohtoM4Native'+name+role]
                self.assertLessEqual(budget['tile_count'],512)
                self.assertLessEqual(budget['metatile_count'],512)
                self.assertLessEqual(budget['palette_count'],6 if role=='Primary' else 7)
                self.assertEqual(budget['reserved_animation_tiles'],60 if role=='Primary' else 0)
        donors=self.byname['GoldenrodCity']['native_assembly']['donors']
        self.assertTrue({'SAFFRON_CITY','CELADON_CITY','ROUTE104'}<=set(donors))
        headers=(self.tree/'src/data/tilesets/headers.h').read_text()
        for name in SLICE_MAPS:
            header=headers.split('gTileset_JohtoM4Native'+name+'Primary =')[1].split('};')[0]
            self.assertIn('.callback = InitTilesetAnim_General',header)

    def test_native_buildings_keep_outer_edges_and_stay_on_solid_footprints(self):
        for name,m in self.byname.items():
            if not m.get('native_assembly'):
                continue
            occupied = set()
            entries = {(w['x'], w['y']) for w in m['warps']}
            for assembly in m['native_assembly']['assemblies']:
                if not assembly['role'].startswith(('facade:', 'neighbor')):
                    continue
                sx, sy, width, height = assembly['source']
                columns, rows = assembly['columns'], assembly['rows']
                self.assertEqual((columns[0], columns[-1]), (0, width-1))
                self.assertEqual((rows[0], rows[-1]), (0, height-1))
                self.assertEqual(columns, sorted(set(columns)))
                self.assertEqual(rows, sorted(set(rows)))
                dx, dy = assembly['destination']
                points = {(dx+x,dy+y) for y in range(len(rows)) for x in range(len(columns))}
                self.assertFalse(points & occupied, (name, assembly))
                occupied.update(points)
                for x,y in points - entries:
                    self.assertTrue(self.blocks[name][y*m['width']+x] & 0xC00, (name,x,y))
                    self.assertEqual(m['art_roles'][y*m['width']+x], assembly['role'], (name,x,y,'seam must not clip assembly'))
                with Image.open(self.tree/'m4-native-donors'/assembly['preview']) as preview:
                    self.assertEqual(preview.size, (16*len(columns),16*len(rows)))
            if name == 'GoldenrodCity':
                landmarks = {a['role']: a for a in m['native_assembly']['assemblies']}
                # Celadon's Gym and Game Corner are different source buildings.
                self.assertEqual(landmarks['facade:game']['source'], [31,17,7,5])
                self.assertEqual(landmarks['facade:flowers']['source'], [3,15,6,4])
                self.assertEqual(landmarks['facade:clinic']['columns'], [0,1,2,3])
                art = compiled_metatile_art(self.compiled_tileset_files(m))
                def corner(cell):
                    _, refs = normalized_art(art(cell))
                    return refs[4][0] or refs[0][0]
                floor = int(m['seam_metatiles']['0'])
                center = self.blocks[name][44*m['width']+63] & 1023
                self.assertEqual(corner(center), corner(floor), 'native roof corner must expose city sidewalk')
                self.assertGreaterEqual(sum(a['role'].startswith('neighbor')
                    for a in m['native_assembly']['assemblies']), 25)

    def test_native_rollout_covers_every_exterior_and_preserves_animation_indices(self):
        report=json.loads((self.tree/'m4-johto-conversion-budget.json').read_text())
        reserved={i for r in GENERAL_ANIMATION_RANGES for i in range(r.first_tile,r.first_tile+r.tile_count)}
        source=read_native_sheet((self.tree/'data/tilesets/primary/general/tiles.png').read_bytes())
        for name in johto.EXTERIORS:
            m=self.byname[name]
            evidence=m['native_assembly']
            self.assertIsNotNone(evidence,name)
            self.assertEqual(evidence['animation_callback'],'InitTilesetAnim_General')
            for i, role in enumerate(m['art_roles']):
                if role == 'cliff':
                    self.assertTrue(self.blocks[name][i] & 0xC00, (name, i, 'walkable cliff wall'))
            files=self.compiled_tileset_files(m)
            packed=read_native_sheet(files[0]['tiles.png'])
            for slot in reserved:
                self.assertEqual(packed[slot],source[slot],(name,slot))
            for role in ('Primary','Secondary'):
                bank='M4'+evidence['region'] if evidence.get('region') else 'M4Native'+name
                budget=report['tilesets']['Johto'+bank+role]
                self.assertLessEqual(budget['tile_count'],512)
                self.assertLessEqual(budget['palette_count'],6 if role=='Primary' else 7)
        self.assertEqual(self.events['LakeOfRage']['weather'],'WEATHER_RAIN')
        league=self.byname['IndigoPlateau']['native_assembly']['assemblies']
        self.assertTrue(any(a['layout']=='INDIGO_PLATEAU_EXTERIOR' and a['role']=='facade:league' for a in league))
        for name in ('Route41','Route45'):
            for i,role in enumerate(self.byname[name]['art_roles']):
                if role not in ('whirlpool','waterfall','cascade'):
                    continue
                cell=self.blocks[name][i]&1023
                refs=list(struct.iter_unpack('<8H',self.compiled_tileset_files(self.byname[name])[cell>=512]['metatiles.bin']))[cell&511]
                self.assertTrue(any((r&1023) in range(496,502) for r in refs),(name,i))

    def test_native_current_animation_reserves_every_secondary_dma_destination(self):
        reserved=set(range(976,1006))|set(range(1008,1016))
        source=read_native_sheet((self.tree/'data/tilesets/secondary/pacifidlog/tiles.png').read_bytes())
        headers=(self.tree/'src/data/tilesets/headers.h').read_text()
        budgets=json.loads((self.tree/'m4-johto-conversion-budget.json').read_text())['tilesets']
        for name in ('Route41','Route27'):
            m=self.byname[name];e=m['native_assembly'];bank='JohtoM4'+e['region']+'Secondary'
            self.assertEqual(set(e['secondary_reserved_animation_slots']),reserved)
            self.assertEqual(budgets[bank]['reserved_animation_tiles'],38)
            self.assertIn('.callback = InitTilesetAnim_Pacifidlog',headers.split('gTileset_'+bank+' =')[1].split('};')[0])
            files=self.compiled_tileset_files(m);pixels=read_native_sheet(files[1]['tiles.png'])
            for slot in range(1008,1016):self.assertEqual(pixels[slot-512],source[slot-512],(name,slot))
            refs={r&1023 for words in struct.iter_unpack('<8H',files[1]['metatiles.bin']) for r in words}
            self.assertFalse(refs & set(range(976,1006)),(name,'unreferenced log-bridge DMA must not overwrite static art'))
            self.assertEqual(m['art_roles'].count('vortex_current'),8*m['art_roles'].count('whirlpool'))
        violet=self.byname['VioletCity']
        bridge=[a for a in violet['native_assembly']['assemblies'] if a['role']=='bridge']
        self.assertEqual(len(bridge),6)
        self.assertTrue(all(a['source'][3]==2 for a in bridge))

    def test_connected_native_banks_share_identical_seam_art(self):
        city=self.byname['GoldenrodCity']
        shared=city['seam_metatiles']
        reference=self.compiled_tileset_files(city)
        art=compiled_metatile_art(reference)
        for m in self.maps:
            if m.get('seam_metatiles') is None:continue
            self.assertEqual(m['seam_metatiles'],shared,m['name'])
            candidate=compiled_metatile_art(self.compiled_tileset_files(m))
            for cell in range(shared['_prefix_limit']):
                self.assertEqual(candidate(cell),art(cell),(m['name'],cell))
        for name in ('GoldenrodCity','Route34','Route35','OlivineCity','Route39','Route40'):
            m=self.byname[name]
            self.assertTrue({'native_seam','native_shared_seam'} & set(m['art_roles']),name)
            for block,semantic,role in zip(self.blocks[name],m['semantics'],m['art_roles']):
                if role=='native_seam':
                    self.assertEqual(block&1023,shared[str(semantic)],(name,semantic))

    def test_stamped_facades_have_continuous_roofs_and_walls(self):
        for m in self.maps:
            name, width = m['name'], m['width']
            if m.get('native_assembly'):
                # Native architecture has its own source-rectangle contract.
                continue
            for front in m.get('frontages') or ():
                left, top, base, span, height, motif = (front[k] for k in ('left', 'top', 'base', 'width', 'height', 'motif'))
                entries = set(map(tuple, front['entries']))
                for x in range(left, left + span):
                    offset = abs(x - left - span // 2)
                    cap = 0
                    if offset > 1:
                        if motif == 'beacon':
                            cap = 6
                        elif motif in ('radio', 'ruin', 'league'):
                            cap = 1 + (motif == 'league' and x in (left, left + span - 1))
                    for y in range(max(top, base + 1 - height + cap), base + 1):
                        if (x, y) not in entries:
                            i = y * width + x
                            self.assertEqual(m['art_roles'][i], 'facade:' + motif, (name, x, y))
                            self.assertTrue(self.blocks[name][i] & 0xC00, (name, x, y))

        for name, role, xs, ys in (
            ('Route39', 'facade:timber', range(1, 6), range(25, 29)),
            ('GoldenrodCity', 'facade:store', range(75, 82), range(43, 48)),
        ):
            m = self.byname[name]
            for y in ys:
                for x in xs:
                    self.assertEqual(m['art_roles'][y * m['width'] + x], role, (name, x, y))
        for name, coordinates in (
            ('BlackthornCity', [(x, y) for x in (24, 32) for y in range(19, 23)]),
            ('GoldenrodCity', [(47, y) for y in range(23, 28)]),
        ):
            m = self.byname[name]
            for x, y in coordinates:
                self.assertIn(m['art_roles'][y * m['width'] + x], ('sea','animated_water'), (name, x, y))
        olivine = self.byname['OlivineCity']
        self.assertTrue(self.blocks['OlivineCity'][35 * olivine['width'] + 47] & 0xC00)

    def test_aqua_ship_art_has_solid_collision_and_open_water_around_it(self):
        harbor = self.byname['OlivineHarbor']
        width = harbor['width']
        blocks = self.blocks[harbor['name']]
        self.assertGreater(harbor['art_roles'].count('ship'), 30)
        for i, role in enumerate(harbor['art_roles']):
            if role in ('ship', 'wake'):
                self.assertIn(harbor['semantics'][i], johto.WATER)
                self.assertEqual(bool(blocks[i] & 0xC00), role == 'ship')
        for x, y in ((40, 23), (34, 25), (30, 24)):
            i = y * width + x
            self.assertIn(harbor['semantics'][i], johto.WATER)
            self.assertFalse(blocks[i] & 0xC00)
        for x, y in ((27, 22), (27, 23), (29, 25)):
            i = y * width + x
            self.assertEqual(harbor['semantics'][i], 13)
            self.assertFalse(blocks[i] & 0xC00)

    def test_ice_path_keeps_the_waterfall_ball_and_stairs_reachable(self):
        for name in ('IcePath_1F', 'IcePath_B1F', 'IcePath_B2F', 'IcePath_B3F'):
            m = self.byname[name]
            width = m['width']
            floor = {(i % width, i // width) for i, b in enumerate(self.blocks[name]) if not b & 0xC00}
            ice = {(i % width, i // width) for i, role in enumerate(m['art_roles']) if role == 'ice'}
            goals = {(w['x'], w['y']) for w in m['warps']}
            if name == 'IcePath_1F':
                floor.remove((47, 10))  # Waterfall ball.
                goals.add((47, 9))
            self.assertFalse(goals & ice)

            def reachable(start, slippery):
                todo, seen = deque([start]), {start}
                while todo:
                    x, y = todo.popleft()
                    for nx, ny in johto.neighbors(x, y):
                        dx, dy = nx - x, ny - y
                        while (nx, ny) in slippery and (nx + dx, ny + dy) in floor:
                            nx, ny = nx + dx, ny + dy
                        point = nx, ny
                        if point in floor and point not in seen:
                            todo.append(point)
                            seen.add(point)
                return seen & goals

            for start in goals:
                self.assertEqual(reachable(start, ice), reachable(start, set()), (name, start))

    def test_mahogany_warps_have_dry_approach_tiles(self):
        for m in self.maps:
            if m['style'] != 'IceGym':
                continue
            blocks = self.blocks[m['name']]
            for warp in m['warps']:
                points = [y * m['width'] + x for x, y in johto.neighbors(warp['x'], warp['y'])
                          if 0 <= x < m['width'] and 0 <= y < m['height']]
                approaches = [p for p in points if not blocks[p] & 0xC00]
                self.assertTrue(approaches, (m['name'], warp))
                self.assertNotIn('ice', {m['art_roles'][p] for p in approaches}, (m['name'], warp))

    def test_biomes_landmarks_and_themed_wall_frames(self):
        expected = {
            'GoldenrodCity': {'asphalt', 'curb', 'stone', 'streetlight',
                              'facade:radio', 'facade:arena', 'facade:flowers', 'facade:station',
                              'facade:store', 'facade:clinic', 'facade:game'},
            'IndigoPlateau': {'steps', 'stone', 'facade:league', 'gatepost'},
            'NationalPark': {'fountain', 'fence', 'bench', 'stone'},
            'OlivineHarbor': {'ship', 'quay_edge', 'quay'},
            'BlackthornCity': {'cliff', 'sand', 'cave_ice', 'cave_den'},
            'EcruteakCity': {'lantern', 'facade:ruin', 'facade:timber'},
            'Route41': {'whirlpool', 'animated_water'},
            'DragonsDen_1F': {'whirlpool', 'facade:timber'},
            'Route45': {'waterfall'},
        }
        for name, roles in expected.items():
            self.assertLessEqual(roles, set(self.byname[name]['art_roles']), name)
        goldenrod = self.byname['GoldenrodCity']
        for semantic, role in zip(goldenrod['semantics'], goldenrod['art_roles'], strict=True):
            if semantic not in (*johto.WATER, 6, 10, 11, 12):
                self.assertNotEqual(role, 'native', (semantic, role))
        for name, model, role, count in (
                ('Route41', 'uzushio', 'whirlpool', 4),
                ('Route45', 'fall03_01', 'waterfall', 3)):
            m = self.byname[name]
            self.assertEqual(m['land_models'][model], count)
            self.assertEqual(m['art_roles'].count(role), count)
        park = self.byname['NationalPark']
        self.assertTrue(any(v in (1, 2) and r == 'native'
                            for v, r in zip(park['semantics'], park['art_roles'], strict=True)))
        shrine = self.byname['DragonsDen_Shrine']
        self.assertEqual(shrine['style'], 'Shrine')
        self.assertEqual(self.byname['DragonsDen_1F']['style'], 'Cave')
        self.assertIn('aisle', shrine['art_roles'])
        self.assertIn('shrine', shrine['art_roles'])
        for m in self.maps:
            if m['style'] not in THEMES:
                continue
            width = m['width']
            frame = set(m['art_roles']) & {'wall_face', 'boundary'}
            self.assertTrue(frame, m['name'])
            blocks = self.blocks[m['name']]
            for i, (block, role) in enumerate(zip(blocks, m['art_roles'], strict=True)):
                if role in {'void', *BACKDROPS}:
                    for x, y in johto.neighbors(i % width, i // width):
                        if 0 <= x < width and 0 <= y < m['height']:
                            n = y * width + x
                            self.assertTrue(blocks[n] & 0xC00
                                            or m['art_roles'][n] == 'remote_floor', (m['name'], i, n))

    def test_native_interiors_cover_all_themed_rooms_and_keep_puzzle_states(self):
        from ds_to_gba.johto_native_interiors import MATERIALS
        for m in self.maps:
            if m['style'] not in MATERIALS:
                continue
            evidence = m['native_assembly']
            self.assertTrue(evidence['interior'], m['name'])
            self.assertTrue(evidence['donors'], m['name'])
            self.assertEqual(evidence['geometry_before_sha256'], evidence['geometry_after_sha256'])
            files = self.compiled_tileset_files(m)
            art = compiled_metatile_art(files)
            for i, b in enumerate(self.blocks[m['name']]):
                if not b & 0xC00:
                    attrs, refs = art(b & 1023)
                    self.assertTrue(any(any(tile) for tile, _, _ in refs), (m['name'], i))
                    expected = 0x20 if m['art_roles'][i] == 'ice' else johto.BEHAVIORS[m['semantics'][i]]
                    self.assertEqual(attrs & 255, expected, (m['name'], i))
        self.assertIn('POWER_PLANT', self.byname['RocketHQ_B2F']['native_assembly']['donors'])
        self.assertIn('SEAFOAM_ISLANDS_B1F', self.byname['MahoganyTown_GymLeaderRoom']['native_assembly']['donors'])
        self.assertIn('POKEMON_LEAGUE_LANCES_ROOM', self.byname['IndigoPlateau_LanceRoom']['native_assembly']['donors'])
        self.assertIn('ROUTE104_PRETTY_PETAL_FLOWER_SHOP', self.byname['GoldenrodCity_FlowerShop']['native_assembly']['donors'])

    def test_native_flower_shop_keeps_the_florist_and_approach_uncovered(self):
        m = self.byname['GoldenrodCity_FlowerShop']
        art = compiled_metatile_art(self.compiled_tileset_files(m))
        for x, y in ((3, 5), (3, 6)):
            block = self.blocks[m['name']][y * m['width'] + x]
            self.assertFalse(block & 0xC00)
            _, refs = art(block & 1023)
            self.assertFalse(any(any(bits) for bits, _, _ in refs[4:]),
                             (x, y, 'native planters must not obscure the florist or player'))

    def test_native_interior_foreground_leaves_traversable_aisles_clear(self):
        from ds_to_gba.johto_native_interiors import Interior, LEAGUE

        for name, points in (
            ('OlivineLighthouse_6F', ((4, 4), (4, 5), (4, 6))),
            ('DragonsDen_Shrine', [(x, y) for x in (3, 9) for y in range(10, 16)]),
        ):
            m = self.byname[name]
            blocks = self.blocks[name]
            art = compiled_metatile_art(self.compiled_tileset_files(m))
            room = Interior(self.tree, m | {'blocks': blocks})
            for x, y in points:
                block = blocks[y*m['width']+x]
                self.assertFalse(block & 0xC00, (name, x, y))
                _, refs = art(block & 1023)
                self.assertFalse(any(any(bits) for bits, _, _ in refs[4:]), (name, x, y))
                with self.assertRaisesRegex(ValueError, 'interior foreground covers walkable'):
                    room.foreground((x, y), room.glass())
                with self.assertRaisesRegex(ValueError, 'interior foreground covers walkable'):
                    room.native_stamp(LEAGUE, (0, 3, 1, 1), (x, y))

    def test_m4_only_source_filter(self):
        for profile in ('m2a', 'm2b', 'm3', 'm4'):
            inputs = build.build_inputs(ROOT, argparse.Namespace(profile=profile, command='test'))
            self.assertEqual(
                any(p.name == 'test_horizon_m4_johto_maps.c' for p in inputs), profile == 'm4'
            )

    def test_production_heals_and_all_encounter_slots(self):
        self.assertIn(
            'HorizonM2b_VioletOnFrame',
            (self.tree / 'data/maps/Johto_VioletCity/scripts.inc').read_text(),
        )
        heals = json.loads((self.tree / 'src/data/heal_locations.json').read_text())[
            'heal_locations'
        ]
        fly_heals = [h for h in heals if h['id'].startswith('HEAL_LOCATION_FLY_JOHTO_')]
        self.assertEqual(len(fly_heals), 13)
        sections = {
            section['id']: section
            for section in json.loads(
                (self.tree / 'src/data/region_map/region_map_sections.json').read_text()
            )['map_sections']
        }
        tilemap = (self.tree / 'graphics/pokenav/region_map/map_johto.bin').read_bytes()
        self.assertEqual(len(tilemap), 64 * 64)
        cursor_points = set()
        for heal in fly_heals:
            m = self.byid[heal['map']]
            events = self.events[m['name']]
            x, y = heal['x'], heal['y']
            self.assertTrue(0 < x < 128 and 0 < y < 128)
            self.assertEqual(self.blocks[m['name']][y * m['width'] + x] >> 10, 12)
            self.assertNotIn((x, y), {(o['x'], o['y']) for o in events['object_events']})
            self.assertNotIn((x, y), {(w['x'], w['y']) for w in m['warps']})
            section = sections[events['region_map_section']]
            cx, cy = section['x'] + 1, section['y'] + 2
            self.assertNotIn((cx, cy), cursor_points)
            cursor_points.add((cx, cy))
            self.assertNotEqual(tilemap[cy * 64 + cx], tilemap[-1], m['name'])

        for name in [
            m['name'].removesuffix('_PokemonCenter_1F')
            for m in self.maps
            if m['name'].endswith('_PokemonCenter_1F')
        ]:
            entry = next(
                h for h in heals if h['id'] == 'HEAL_LOCATION_JOHTO_' + johto.constant(name)
            )
            self.assertEqual(entry['map'], johto.map_id(name + '_PokemonCenter_1F'))
            self.assertEqual((entry['x'], entry['y']), (8, 13))
            scripts = (
                self.tree / 'data/maps' / ('Johto_' + name + '_PokemonCenter_1F') / 'scripts.inc'
            ).read_text()
            self.assertIn('setrespawn ' + entry['id'], scripts)
            self.assertIn('Common_EventScript_PkmnCenterNurse', scripts)
            self.assertIn('map_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume', scripts)
        tables = [
            e
            for e in json.loads((self.tree / 'src/data/wild_encounters.json').read_text())[
                'wild_encounter_groups'
            ][0]['encounters']
            if e['map'] in self.byid
        ]
        self.assertGreater(len(tables), 100)
        for entry in tables:
            for key, table in entry.items():
                if not key.endswith('_mons'):
                    continue
                self.assertEqual(
                    len(table['mons']),
                    {'land_mons': 12, 'water_mons': 5, 'rock_smash_mons': 5, 'fishing_mons': 10}[
                        key
                    ],
                )
                for mon in table['mons']:
                    self.assertTrue(1 <= mon['min_level'] <= mon['max_level'] <= 100)
        for name in ['Route' + str(n) for n in johto.ROUTES] + [
            'UnionCave_1F',
            'IcePath_1F',
            'VictoryRoad_1F',
            'TohjoFalls',
        ]:
            labels = {
                e['base_label'].split('_')[-1] for e in tables if e['map'] == johto.map_id(name)
            }
            self.assertEqual(labels, {'Morning', 'Day', 'Evening', 'Night'}, name)

    def test_allowlist_rejects_walls_mirrors_and_void_at_elevation_zero(self):
        m = self.byname['GoldenrodCity_PokemonCenter_1F']
        files = self.compiled_tileset_files(m)
        trusted = trusted_art(NativeArt(self.tree), 'Center')
        blocks = list(self.blocks[m['name']])
        position = 13 * m['width'] + 8
        self.assertEqual(m['semantics'][position], 0)
        self.assertFalse(blocks[position] & 0xC00)
        self.validate_standing_art(m, blocks, files, trusted)

        wall = blocks[9 * m['width'] + 8] & 1023
        bank, index = divmod(wall, 512)
        words = struct.unpack_from('<8H', files[bank]['metatiles.bin'], 16 * index)
        mirrored = struct.pack('<8H', *(words[i ^ 1] ^ 0x400 for i in range(8)))
        replacement = bank * 512 + len(files[bank]['metatiles.bin']) // 16
        files[bank]['metatiles.bin'] += mirrored
        # Give the wall a normal floor behavior and cover layer so rejection
        # depends on the artwork and not its attributes.
        files[bank]['metatile_attributes.bin'] += struct.pack('<H', 0x1000)

        for cell in (0, wall, replacement):
            with self.subTest(cell=cell):
                blocks[position] = cell  # Real compiled-map cell, elevation and collision zero.
                corrupted = dict(m, allowlist=[*m['allowlist'], cell])
                with self.assertRaisesRegex(AssertionError, 'forbidden standing art'):
                    self.validate_standing_art(corrupted, blocks, files, trusted)
