"""Asset-free tests of the Emerald tileset encoder."""

from dataclasses import replace
from functools import cache
from pathlib import Path
from struct import unpack, unpack_from
import sys
import unittest
from zlib import crc32, decompress

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from ds_to_gba.tilesets import BLANK_PALETTE, BLANK_TILE, Metatile, TileRef, Tileset, encode_emerald_tilesets, read_native_sheet


PALETTE = tuple((16 * i, 8 * i, 255 - i) for i in range(16))
PRIMARY = Tileset((bytes(range(16)) * 4,), (PALETTE,), (Metatile((TileRef(0, 0),) * 8),))
SECONDARY = Tileset(
    (bytes([15]) * 64,),
    (PALETTE,),
    (Metatile((TileRef(512, 6, True, True),) + (TileRef(0, 0),) * 7, behavior=0x69, layer_type=2),),
)


def compiled_metatile_art(files_by_bank):
    """Resolve emitted metatile definitions independently of their assigned IDs."""
    sheets = [read_native_sheet(files['tiles.png']) for files in files_by_bank]
    palettes = {int(Path(name).stem): files[name]
                for files in files_by_bank for name in files if name.startswith('palettes/')}

    @cache
    def signature(block):
        bank, index = divmod(block & 0x3FF, 512)
        files = files_by_bank[bank]
        attrs = unpack_from('<H', files['metatile_attributes.bin'], 2 * index)[0]
        words = unpack_from('<8H', files['metatiles.bin'], 16 * index)
        refs = []
        for word in words:
            pixels = sheets[(word & 0x3FF) // 512][word & 511]
            # Transparent quadrants have no visible palette or flip.
            refs.append((pixels, palettes[word >> 12], word & 0xC00) if any(pixels) else (pixels, None, 0))
        return attrs, tuple(refs)

    return signature


def has_walkable_art(block, artwork, allowed):
    return artwork(block & 0x3FF) in allowed


class TilesetTest(unittest.TestCase):
    def test_packs_both_banks_deterministically(self):
        primary, secondary = encode_emerald_tilesets(PRIMARY, SECONDARY)
        self.assertEqual((primary, secondary), encode_emerald_tilesets(PRIMARY, SECONDARY))
        self.assertEqual(primary.files["metatiles.bin"], bytes(16))
        self.assertEqual(unpack("<8H", secondary.files["metatiles.bin"]), (0x6E00,) + (0,) * 7)
        self.assertEqual(secondary.files["metatile_attributes.bin"], b"\x69\x20")
        for bank, start, count in ((primary, 0, 6), (secondary, 6, 7)):
            with self.subTest(start=start):
                self.assertEqual(bank.budget, {
                    "tile_count": 1, "palette_count": 1, "metatile_count": 1,
                    "stored_tile_count": 512, "stored_palette_count": count,
                })
                paths = sorted(path for path in bank.files if path.startswith("palettes/"))
                self.assertEqual(paths, [f"palettes/{i:02}.pal" for i in range(start, start + count)])
                lines = bank.files[paths[0]].decode("ascii").splitlines()
                self.assertEqual(lines, ["JASC-PAL", "0100", "16", *(f"{r} {g} {b}" for r, g, b in PALETTE)])
                self.assertEqual(bank.files[paths[-1]].splitlines()[3:], [b"0 0 0"] * 16)

    def test_png_has_four_bit_indices_and_zero_padding(self):
        # Also exercise the start of the second sheet row and the last tile in the bank.
        tiles = (PRIMARY.tiles[0],) + (bytes([10]) * 64,) * 16
        primary, _ = encode_emerald_tilesets(replace(PRIMARY, tiles=tiles), SECONDARY)
        png = primary.files["tiles.png"]
        self.assertEqual(png[:8], b"\x89PNG\r\n\x1a\n")
        offset = 8
        chunks = {}
        while offset < len(png):
            length, kind = unpack_from(">I4s", png, offset)
            start, end = offset + 8, offset + 8 + length
            chunks[kind] = png[start:end]
            self.assertEqual(unpack_from(">I", png, end)[0], crc32(kind + chunks[kind]))
            offset = end + 4
        self.assertEqual(tuple(chunks), (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"))
        self.assertEqual(unpack(">IIBBBBB", chunks[b"IHDR"]), (128, 256, 4, 3, 0, 0, 0))
        self.assertEqual(chunks[b"PLTE"], bytes(component for color in PALETTE for component in color))
        self.assertEqual(chunks[b"tRNS"], b"\0")
        rows = decompress(chunks[b"IDAT"])
        self.assertEqual(len(rows), 65 * 256)
        self.assertEqual(rows[:65], b"\0\x01\x23\x45\x67" + bytes([0xAA]) * 60)
        self.assertEqual(rows[8 * 65:9 * 65], b"\0" + bytes([0xAA]) * 4 + bytes(60))
        self.assertEqual(rows[16 * 65:], bytes(240 * 65))
        self.assertEqual(read_native_sheet(png), tiles + (bytes(64),) * (512 - len(tiles)))

    def test_walkable_allowlist_rejects_mirrored_wall(self):
        floor, wall = (TileRef(index, 0) for index in (1, 2))
        mirror = replace(wall, hflip=True)
        primary = replace(PRIMARY, tiles=(bytes(64), bytes([1]) * 64, bytes(range(16)) * 4),
                          metatiles=tuple(Metatile((tile,) * 4 + (TileRef(0, 0),) * 4, layer_type=1)
                                          for tile in (floor, wall, mirror)))
        artwork = compiled_metatile_art([bank.files for bank in encode_emerald_tilesets(primary, SECONDARY)])
        allowed = {artwork(0)}
        self.assertTrue(has_walkable_art(0x3000, artwork, allowed))
        self.assertFalse(has_walkable_art(0x3001, artwork, allowed))
        self.assertFalse(has_walkable_art(0x3002, artwork, allowed))

    def test_enforces_capacity(self):
        primary = replace(PRIMARY, tiles=PRIMARY.tiles * 512, palettes=PRIMARY.palettes * 6)
        secondary = replace(SECONDARY, tiles=SECONDARY.tiles * 512, palettes=SECONDARY.palettes * 7,
                            metatiles=(Metatile((TileRef(1023, 12),) * 8),) * 512)
        encoded_primary, encoded_secondary = encode_emerald_tilesets(primary, secondary)
        self.assertEqual(encoded_primary.budget["tile_count"], 512)
        self.assertEqual(encoded_secondary.budget["palette_count"], 7)
        self.assertEqual(encoded_secondary.files["metatiles.bin"][-2:], b"\xff\xc3")
        for bank, overrides in (
            ("primary", {"tiles": PRIMARY.tiles * 513}),
            ("secondary", {"palettes": SECONDARY.palettes * 8}),
            ("primary", {"palettes": PRIMARY.palettes * 7}),
            ("secondary", {"metatiles": SECONDARY.metatiles * 513}),
        ):
            with self.subTest(bank=bank, field=next(iter(overrides))):
                inputs = {"primary": PRIMARY, "secondary": SECONDARY}
                inputs[bank] = replace(inputs[bank], **overrides)
                with self.assertRaisesRegex(ValueError, f"{bank} tileset"):
                    encode_emerald_tilesets(**inputs)

    def test_rejects_invalid_inputs(self):
        for bank, overrides, message in (
            ("primary", {"tiles": (b"\0" * 63,)}, "64 indices"),
            ("primary", {"tiles": (b"\x10" * 64,)}, "64 indices"),
            ("secondary", {"palettes": (PALETTE[:-1],)}, "16 RGB888 colors"),
            ("primary", {"metatiles": (Metatile((TileRef(512, 6),) * 8),)}, "unavailable tile"),
            ("secondary", {"metatiles": (Metatile((TileRef(512, 7),) * 8),)}, "unavailable tile"),
            ("secondary", {"metatiles": (Metatile((TileRef(513, 6),) * 8),)}, "unavailable tile"),
            ("primary", {"metatiles": (Metatile((TileRef(0, 0),) * 7),)}, "eight tile references"),
            ("primary", {"metatiles": (replace(PRIMARY.metatiles[0], behavior=256),)}, "invalid behavior"),
            ("primary", {"metatiles": (replace(PRIMARY.metatiles[0], layer_type=3),)}, "invalid behavior"),
        ):
            with self.subTest(bank=bank, message=message, overrides=overrides):
                inputs = {"primary": PRIMARY, "secondary": SECONDARY}
                inputs[bank] = replace(inputs[bank], **overrides)
                with self.assertRaisesRegex(ValueError, message):
                    encode_emerald_tilesets(**inputs)


import json
import tempfile
from struct import pack, pack_into

from ds_to_gba.johto_art import ArtPair, NativeArt
from ds_to_gba.johto_interior import center_emblem, exit_mat, gym_chasm, gym_walkway, room_kind
from ds_to_gba.formats import narc_members, read_land, read_matrix, texture_palette, indexed_texture
from ds_to_gba.johto import BEHAVIORS, MAPS, EXTERIORS, map_id, project_terrain, encounter_table
from ds_to_gba.pilot import add_pier, read_maps, connect_maps, wire_warps
import gba_build


# Intentionally independent of the room renderer's art selection. Edits to
# walls, furnishings, or the renderer's floor choice cannot expand this list.
INTERIOR_FLOORS = {
    'Home': ('brendans_mays_house', 0x201, 'cedar'),
    'Lab': ('lab', 0x202, ''),
    'Center': ('pokemon_center', 0x202, ''),
    'Link': ('cable_club', 0x202, ''),
    'Mart': ('shop', 0x202, ''),
    'Gate': ('pokemon_school', 0x202, ''),
    'School': ('pokemon_school', 0x203, ''),
    'Gym': ('petalburg_gym', 0x201, ''),
    'Tower': ('petalburg_gym', 0x201, 'cedar'),
}


def allowed_exterior_art(native):
    """Compile the native terrain allowlist keyed by donor semantic tile ID."""
    reference = ArtPair(native, 'general', style='outdoor')
    water = (0x0A1, 0x0B0, 0x0B1, 0x0B2, 0x0B8, 0x0BA, 0x0C8, 0x0C9, 0x0CA,
             0x0D0, 0x0D1, 0x0D2, 0x0D8, 0x0D9, 0x0DA)
    street = (0x118, 0x119, 0x11A, 0x120, 0x121, 0x122, 0x128, 0x129, 0x12A, 0x201)
    doors = (0x021, 0x041, 0x061, 0x121, 0x1CD, 0x248, 0x249, 0x287)
    cells = {
        0: [reference.cell(n, covered=True) for n in (0x001, 0x004)] +
           [reference.cell(n, 'petalburg') for n in street],
        1: [reference.cell(0x00D, behavior=BEHAVIORS[1])],
        3: [reference.cell(n, behavior=BEHAVIORS[3], covered=True) for n in water],
        4: [reference.cell(n, behavior=BEHAVIORS[4], covered=True) for n in water],
        5: [reference.cell(0x121, behavior=BEHAVIORS[5])],
        8: [reference.cell(n, 'petalburg', behavior=BEHAVIORS[8]) for n in doors],
        13: [reference.cell(0x221, 'pacifidlog', covered=True)],
    }
    signature = compiled_metatile_art([bank.files for bank in encode_emerald_tilesets(
        reference.primary.tileset(), reference.secondary.tileset())])
    return {semantic: {signature(cell) for cell in group} for semantic, group in cells.items()}


def matching_exterior_cells(donor_blocks, rendered, artwork, allowed):
    return {i for i, (before, after) in enumerate(zip(donor_blocks, rendered, strict=True))
            if not before & 0xC00 and has_walkable_art(after, artwork, allowed[before & 0x3FF])}


def allowed_room_cell(reference, theme, point, behavior, portal, chasm):
    name, number, style = INTERIOR_FLOORS[theme]
    if portal is not None and portal not in {map_id(n) for n in EXTERIORS}:
        return reference.cell(0x211, 'brendans_mays_house', behavior=behavior, style=style, covered=True)
    base = reference.art(number, name, style)
    if portal is not None:
        return exit_mat(reference, base, behavior)
    x, y = point
    if theme == 'Center' and 7 <= x <= 9 and 15 <= y <= 17:
        return center_emblem(reference, base, x - 7, y - 15)
    if theme == 'Gym':
        return gym_walkway(reference, base, point, behavior, chasm)
    return reference.register(replace(base, behavior=behavior, layer_type=1))


def synthetic_narc(members):
    image = b''.join(members)
    entries, offset = [], 0
    for member in members:
        entries.append(pack('<II', offset, offset + len(member)))
        offset += len(member)
    def block(tag, data):
        return tag + pack('<I', 8 + len(data)) + data
    blocks = block(b'BTAF', pack('<HH', len(members), 0) + b''.join(entries))
    blocks += block(b'BTNF', b'') + block(b'GMIF', image)
    return b'NARC\xfe\xff\x00\x01' + pack('<IHH', 16 + len(blocks), 16, 3) + blocks


class FormatsTest(unittest.TestCase):
    def test_narc_reads_members_and_rejects_bad_bounds(self):
        data = synthetic_narc([b'abc', b'', b'defgh'])
        self.assertEqual(narc_members(data), (b'abc', b'', b'defgh'))
        for invalid in (data[:-1], b'', data[:28] + pack('<II', 99, 100) + data[36:]):
            with self.assertRaises(ValueError):
                narc_members(invalid)

    def test_matrix_optional_sections_and_exact_size(self):
        matrix = read_matrix(bytes([2, 1, 0, 0, 3]) + b'map' + pack('<2H', 3, 4), 60)
        self.assertEqual(matrix.headers, (60, 60))
        self.assertEqual(matrix.altitudes, (0, 0))
        self.assertEqual(matrix.models, (3, 4))
        data = bytes([2, 1, 1, 1, 0]) + pack('<2H', 60, 33) + bytes([1, 2]) + pack('<2H', 0, 1)
        self.assertEqual(read_matrix(data).headers, (60, 33))
        self.assertEqual(read_matrix(data).altitudes, (1, 2))
        for invalid in (data[:-1], data + b'\0', bytes([0, 0, 0, 0, 0])):
            with self.assertRaises(ValueError):
                read_matrix(invalid)

    def test_land_reads_all_32_by_32_attributes(self):
        data = pack('<5I', 2048, 0, 0, 0, 0x1234) + pack('<1024H', *range(1024))
        self.assertEqual(read_land(data), tuple(range(1024)))
        extended = pack('<5I', 2048, 0, 0, 0, (8 << 16) | 0x1234) + b'ignored!' + data[20:]
        self.assertEqual(read_land(extended), tuple(range(1024)))
        for invalid in (data[:-1], pack('<I', 2047) + data[4:], extended[:-1]):
            with self.assertRaises(ValueError):
                read_land(invalid)

    def test_texture_palette_uses_nitro_bgr555(self):
        block = bytearray(92)
        block[:4] = b'TEX0'
        block[4:8] = pack('<I', len(block))
        block[48:50] = pack('<H', 4)
        block[56:60] = pack('<I', 60)
        block[60:] = pack('<16H', *([31, 31 << 5, 31 << 10, 0] * 4))
        data = b'BTX0\xff\xfe\x01\x00' + pack('<IHHI', 20 + len(block), 16, 1, 20) + block
        self.assertEqual(texture_palette(data)[:3], ((255, 0, 0), (0, 255, 0), (0, 0, 255)))
        with self.assertRaises(ValueError):
            texture_palette(data[:-1])

    def test_named_nitro_indexed_textures_preserve_palette_indices(self):
        def dictionary(name, value, unit):
            encoded_name = name.encode().ljust(16, b'\0')
            return (bytes([0, 1]) + pack('<HHH', 8 + 4 + unit + 16, 0, 8)
                    + pack('<HHI', unit, 4 + unit, value) + bytes(unit - 4) + encoded_name)
        for fmt, bits in ((2, 2), (3, 4)):
            textures = dictionary('floor', fmt << 26, 8)
            palettes = dictionary('floor_pl', 0, 4)
            start = 60 + len(textures) + len(palettes)
            pixels = bytes([0xE4 if bits == 2 else 0x21] * (64 * bits // 8))
            block = bytearray(start + len(pixels) + 32)
            block[:4] = b'TEX0'
            block[4:8] = pack('<I', len(block))
            block[14:16] = pack('<H', 60)
            block[20:24] = pack('<I', start)
            block[52:54] = pack('<H', 60 + len(textures))
            block[56:60] = pack('<I', start + len(pixels))
            block[60:start] = textures + palettes
            block[start:start + len(pixels)] = pixels
            block[start + len(pixels):] = pack('<16H', *range(16))
            data = b'BTX0\xff\xfe\x01\x00' + pack('<IHHI', 20 + len(block), 16, 1, 20) + block
            width, height, decoded, palette = indexed_texture(data, 'floor', 'floor_pl')
            self.assertEqual((width, height), (8, 8))
            self.assertEqual(decoded[:4], bytes([0, 1, 2, 3]) if bits == 2 else bytes([1, 2, 1, 2]))
            self.assertEqual(palette[1], (8, 0, 0))
            with self.assertRaises(ValueError):
                indexed_texture(data[:-40], 'floor', 'floor_pl')

    def test_semantic_projection_keeps_collision_and_encounter_terrain(self):
        self.assertEqual(project_terrain(0) & 0xFFF, 0)
        self.assertEqual(project_terrain(2) & 0x3FF, 1)
        self.assertEqual(project_terrain(0x10) >> 12, 1)
        self.assertEqual(project_terrain(0x8006) & 0xFFF, 7 | 0x400)
        self.assertEqual(project_terrain(0xFE) & 0xFFF, 7 | 0x400)
        for behavior, tile in ((0x38, 10), (0x39, 11), (0x3B, 12)):
            self.assertEqual(project_terrain(0x8000 | behavior) & 0xFFF, tile | 0x400)
        self.assertEqual(map_id('NewBarkTown_PlayersHouse_2F'), 'MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F')

    def test_soulsilver_time_and_version_slots_and_species_gate(self):
        entry = dict(land=dict(rate=25, mons=[dict(level={'HEARTGOLD': 2, 'SOULSILVER': 4},
                    species=dict(day='SPECIES_PIDGEY', nite='SPECIES_HOOTHOOT'))]),
                     surf=dict(rate=0), rock_smash=dict(rate=0),
                     fishing={r: dict(rate=0) for r in ('old_rod', 'good_rod', 'super_rod')})
        table = encounter_table(entry, {'SPECIES_HOOTHOOT'}, 'nite')
        self.assertEqual(table['land_mons']['mons'], [dict(species='SPECIES_HOOTHOOT', min_level=4, max_level=4)])
        with self.assertRaisesRegex(ValueError, 'Unsupported encounter'):
            encounter_table(entry, {'SPECIES_HOOTHOOT'}, 'day')

    def test_matrix_connections_are_symmetric_at_different_origins(self):
        a = dict(name='Route29', width=96, height=32, origin=(576, 384), connections=[])
        b = dict(name='NewBarkTown', width=32, height=32, origin=(672, 384), connections=[])
        c = dict(name='CherrygroveCity', width=64, height=32, origin=(512, 384), connections=[])
        connect_maps([a, b, c])
        self.assertEqual(b['connections'], [dict(map='MAP_JOHTO_ROUTE29', direction='left', offset=0)])
        self.assertEqual(a['connections'][0], dict(map='MAP_JOHTO_NEW_BARK_TOWN', direction='right', offset=0))


    def test_warp_indices_are_remapped_after_excluding_unfinished_destinations(self):
        a = dict(name='NewBarkTown', source='MAP_NEW_BARK', width=4, height=4, origin=(0, 0),
                 warps=[], blocks=[0x3000] * 16, events={'warps': [
                     dict(x=0, z=0, header='MAP_UNFINISHED', anchor=0),
                     dict(x=1, z=1, header='MAP_HOUSE', anchor=0)]})
        b = dict(name='NewBarkTown_PlayersHouse_1F', source='MAP_HOUSE', width=4, height=4, origin=(0, 0),
                 warps=[], blocks=[0x3000] * 16, events={'warps': [dict(x=2, z=2, header='MAP_NEW_BARK', anchor=1)]})
        excluded = wire_warps([a, b])
        self.assertEqual(len(excluded), 1)
        self.assertEqual(a['warps'][0]['dest_warp_id'], '0')
        self.assertEqual(b['warps'][0]['dest_warp_id'], '0')
        self.assertEqual(a['blocks'][0] & 0xC00, 0x400)
        self.assertEqual(a['blocks'][5] & 0xC00, 0)


def active_coord_tiles(events):
    # Pilot VAR_TEMP_0 starts at zero; Emerald checks matching coord scripts
    # before attempting a warp on the entered tile.
    return {(e['x'], e['y']) for e in events['coord_events']
            if e['var'] == 'VAR_TEMP_0' and int(e['var_value']) == 0}


def stationary_tiles(events):
    # The pilot emits only stationary FACE_DOWN objects (asserted below).
    # Movement ranges do not make that movement type mobile.
    return {(e['x'], e['y']) for e in events['object_events']
            if e['flag'] == '0'}


def reachable_tiles(by_id, blocks, events, start):
    from collections import deque
    occupied = {key: stationary_tiles(e) for key, e in events.items()}
    triggers = {key: active_coord_tiles(e) for key, e in events.items()}
    warps = {key: {(w['x'], w['y']): w for w in m['warps']} for key, m in by_id.items()}

    def walkable(key, x, y):
        m = by_id[key]
        if not (0 <= x < m['width'] and 0 <= y < m['height']) or (x, y) in occupied[key]:
            return False
        block = blocks[key][y * m['width'] + x]
        return not block & 0xC00 and block >> 12 == 3

    queue, scheduled, visited = deque([start]), {start}, {start}
    while queue:
        source_id, x, y = queue.popleft()
        m = by_id[source_id]
        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            target_id, tx, ty = source_id, x + dx, y + dy
            if not (0 <= tx < m['width'] and 0 <= ty < m['height']):
                direction = 'left' if tx < 0 else 'right' if tx >= m['width'] else 'up' if ty < 0 else 'down'
                connection = next((c for c in m['connections'] if c['direction'] == direction), None)
                if connection is None:
                    continue
                target_id = connection['map']
                target = by_id[target_id]
                tx, ty = m['origin'][0] + tx - target['origin'][0], m['origin'][1] + ty - target['origin'][1]
            target = by_id[target_id]
            if not (0 <= tx < target['width'] and 0 <= ty < target['height']):
                continue
            if (tx, ty) in occupied[target_id]:
                continue
            tile = blocks[target_id][ty * target['width'] + tx] & 0x3FF
            if tile in (10, 11, 12):
                if (dx, dy) != {10: (1, 0), 11: (-1, 0), 12: (0, 1)}[tile]:
                    continue
                # A ledge jumps two tiles; its solid intermediate cell is never
                # a standing position, and the landing must itself be walkable.
                tx, ty = tx + dx, ty + dy
            if not walkable(target_id, tx, ty):
                continue
            visited.add((target_id, tx, ty))
            warp = warps[target_id].get((tx, ty))
            if warp and (tx, ty) not in triggers[target_id]:
                landing = by_id[warp['dest_map']]['warps'][int(warp['dest_warp_id'])]
                target_id, tx, ty = warp['dest_map'], landing['x'], landing['y']
                if not walkable(target_id, tx, ty):
                    continue
            point = target_id, tx, ty
            visited.add(point)
            if point not in scheduled:
                scheduled.add(point)
                queue.append(point)
    return visited


class PilotRegressionTest(unittest.TestCase):
    def test_reachability_enforces_objects_and_coord_before_warp_dispatch(self):
        maps = {
            'a': dict(width=3, height=1, origin=(0, 0), connections=[],
                      warps=[dict(x=2, y=0, dest_map='b', dest_warp_id='0')]),
            'b': dict(width=2, height=1, origin=(0, 0), connections=[],
                      warps=[dict(x=0, y=0, dest_map='a', dest_warp_id='0')]),
        }
        blocks = {'a': [0x3000] * 3, 'b': [0x3000] * 2}
        events = {key: dict(object_events=[], coord_events=[]) for key in maps}
        start = ('a', 0, 0)
        self.assertIn(('b', 1, 0), reachable_tiles(maps, blocks, events, start))
        events['a']['object_events'] = [dict(x=1, y=0, flag='0', movement_range_x=0, movement_range_y=0)]
        self.assertNotIn(('b', 0, 0), reachable_tiles(maps, blocks, events, start))
        events['a']['object_events'] = []
        events['a']['coord_events'] = [dict(x=2, y=0, var='VAR_TEMP_0', var_value='0')]
        self.assertNotIn(('b', 0, 0), reachable_tiles(maps, blocks, events, start))
        events['a']['coord_events'][0]['var_value'] = '65535'
        self.assertIn(('b', 1, 0), reachable_tiles(maps, blocks, events, start))


def donor_paths():
    lock = json.loads((gba_build.ROOT / 'config/gba-engine.lock.json').read_text())
    upstream, local = gba_build.private_paths(gba_build.ROOT, lock['base_engine'])
    return upstream, local / 'pokeheartgold', lock


def read_compiled_tilesets(tree, layout):
    files_by_bank = []
    for role in ('primary', 'secondary'):
        kind = layout[f'{role}_tileset'].removeprefix('gTileset_Johto').removesuffix(role.title())
        tileset = tree / f'data/tilesets/{role}/johto_{kind.lower()}'
        files_by_bank.append({str(path.relative_to(tileset)): path.read_bytes()
                              for path in tileset.rglob('*') if path.is_file()})
    return files_by_bank


@unittest.skipUnless(donor_paths()[1].is_dir(), 'Pinned private HGSS checkout is not installed')
class JohtoIntegrationTest(unittest.TestCase):
    def test_new_bark_street_rejects_mirrored_house_wall(self):
        upstream, donor, lock = donor_paths()
        with tempfile.TemporaryDirectory(prefix='horizon-exterior-test-') as work:
            tree = Path(work)
            gba_build.prepare_tree(tree, upstream, lock['base_engine']['commit'],
                                   sorted((gba_build.ROOT / 'patches/gba').glob('0[0-7]_*.patch')), {})
            gba_build.convert_johto_commit(tree, donor, lock['donors']['johto']['commit'])
            layouts = json.loads((tree / 'data/layouts/layouts.json').read_text())['layouts']
            layout, = [entry for entry in layouts if entry['id'] == 'LAYOUT_JOHTO_NEW_BARK_TOWN']
            files = read_compiled_tilesets(tree, layout)
            data = bytearray((tree / layout['blockdata_filepath']).read_bytes())
            rendered = unpack(f'<{len(data) // 2}H', data)
            donor_map = next(m for m in read_maps(donor) if m['name'] == 'NewBarkTown')
            self.assertEqual(donor_map['width'], layout['width'])
            width = layout['width']
            # A walkable street at (11, 14) and the blocked facade at (22, 12).
            street, wall = 14 * width + 11, 12 * width + 22
            self.assertEqual(donor_map['blocks'][street] & 0xFFF, 0)
            self.assertEqual(rendered[wall] & 0xC00, 0x400)
            add_pier(donor_map)
            allowed = allowed_exterior_art(NativeArt(upstream))
            artwork = compiled_metatile_art(files)
            self.assertIn(street, matching_exterior_cells(donor_map['blocks'], rendered, artwork, allowed))

            bank, cell = divmod(rendered[wall] & 0x3FF, 512)
            metatiles = files[bank]['metatiles.bin']
            attrs = files[bank]['metatile_attributes.bin']
            words = unpack_from('<8H', metatiles, 16 * cell)
            # Swap the left/right quadrants in each layer and flip their pixels.
            mirrored = pack('<8H', *(words[i ^ 1] ^ 0x400 for i in range(8)))
            new_cell = len(metatiles) // 16
            self.assertLess(new_cell, 512)
            files[bank]['metatiles.bin'] += mirrored
            files[bank]['metatile_attributes.bin'] += attrs[2 * cell:2 * cell + 2]
            pack_into('<H', data, 2 * street, (rendered[street] & 0xFC00) | (bank * 512 + new_cell))
            mutated = unpack(f'<{len(rendered)}H', data)
            artwork = compiled_metatile_art(files)
            self.assertTrue(any(any(ref[0]) for ref in artwork(mutated[street])[1]))
            self.assertNotIn(street, matching_exterior_cells(donor_map['blocks'], mutated, artwork, allowed))

    def test_real_conversion_is_reproducible_and_all_requested_maps_are_wired(self):
        upstream, donor, lock = donor_paths()
        gba_build.verify_upstream(donor, lock['donors']['johto']['commit'])
        gba_build.verify_upstream(upstream, lock['base_engine']['commit'])
        with tempfile.TemporaryDirectory(prefix='horizon-converter-test-') as work:
            tree = Path(work) / 'source'
            tree.mkdir()
            gba_build.prepare_tree(tree, upstream, lock['base_engine']['commit'],
                                   sorted((gba_build.ROOT / 'patches/gba').glob('0[0-7]_*.patch')), {})
            # A second fresh staging tree proves determinism of every emitted file,
            # including PNG, palette, map binaries, JSON and C/assembly integration.
            import shutil
            other = Path(work) / 'other'
            shutil.copytree(tree, other)
            report = gba_build.convert_johto_commit(tree, donor, lock['donors']['johto']['commit'])
            self.assertEqual(report, gba_build.convert_johto_commit(other, donor, lock['donors']['johto']['commit']))
            for path in tree.rglob('*'):
                if path.is_file():
                    self.assertEqual(path.read_bytes(), (other / path.relative_to(tree)).read_bytes(), str(path))
            self.assertEqual(report['converted_map_count'], len(MAPS))
            self.assertEqual(len(MAPS), 28)
            self.assertEqual(report['warp_count'], 55)
            self.assertEqual(report['connection_count'], 10)
            self.assertEqual(report['encounter_count'], 540)
            heals = json.loads((tree / 'src/data/heal_locations.json').read_text())['heal_locations']
            for heal in heals[-2:]:
                self.assertEqual(heal['respawn_npc'], '1')
                self.assertEqual((heal['respawn_x'], heal['respawn_y']), (8, 13))
            self.assertEqual(heals[-3]['id'], 'HEAL_LOCATION_JOHTO_NEW_BARK_TOWN')
            # Emerald normally excludes all foreign region headers. Exercise its
            # real producer, not just the input JSON/layouts, to catch NULL groups.
            gba_build.capture(tree, 'make', '-s', '-C', 'tools/mapjson')
            gba_build.capture(tree, 'tools/mapjson/mapjson', 'groups', 'emerald',
                              'data/maps/map_groups.json',
                              *(str(p.relative_to(tree)) for p in sorted((tree / 'data/maps').glob('*/map.json'))),
                              'data/maps', 'include/constants')
            groups_asm = (tree / 'data/maps/groups.inc').read_text()
            self.assertIn('gMapGroup_Johto::', groups_asm)
            self.assertEqual(groups_asm.split('gMapGroups::')[1].strip().splitlines()[-1].strip(),
                             '.4byte gMapGroup_Johto')
            headers_asm = (tree / 'data/maps/headers.inc').read_text()
            for name, source, section in MAPS:
                self.assertIn(f'data/maps/Johto_{name}/header.inc', headers_asm)

            metadata = json.loads((tree / 'johto-conversion-maps.json').read_text())
            by_id = {map_id(m['name'].removeprefix('Johto_')): m for m in metadata}
            emitted = {key: json.loads((tree / 'data/maps' / m['name'] / 'map.json').read_text())
                       for key, m in by_id.items()}
            for key, events in emitted.items():
                self.assertFalse(active_coord_tiles(events) & {(w['x'], w['y']) for w in events['warp_events']}, key)
                m = by_id[key]
                data = (tree / 'data/layouts' / m['name'] / 'map.bin').read_bytes()
                occupied = stationary_tiles(events)
                for warp in events['warp_events']:
                    self.assertNotIn((warp['x'], warp['y']), occupied, key)
                    self.assertTrue(any(
                        0 <= x < m['width'] and 0 <= y < m['height'] and (x, y) not in occupied
                        and not (unpack_from('<H', data, 2 * (y * m['width'] + x))[0] & 0xC00)
                        and unpack_from('<H', data, 2 * (y * m['width'] + x))[0] >> 12 == 3
                        for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))
                        for x, y in [(warp['x'] + dx, warp['y'] + dy)]), key)
                for obj in events['object_events']:
                    self.assertEqual(obj['movement_type'], 'MOVEMENT_TYPE_FACE_DOWN')
                    self.assertEqual(obj['flag'], '0')
            closures = [e for e in report['excluded_event_positions']
                        if e['kind'] == 'object_on_sole_warp_approach'
                        and e['event_flag'] == 'FLAG_HIDE_WIFI_CLUB_CLOSED_LADY']
            self.assertEqual({e['map'] for e in closures},
                             {'Johto_CherrygroveCity_PokemonCenter_1F', 'Johto_VioletCity_PokemonCenter_1F'})
            self.assertTrue(all((e['x'], e['z']) == (13, 17) for e in closures))
            projected = read_maps(donor)
            connect_maps(projected)
            wire_warps(projected)
            add_pier(next(m for m in projected if m['name'] == 'NewBarkTown'))
            layouts = {layout['id']: layout for layout in
                       json.loads((tree / 'data/layouts/layouts.json').read_text())['layouts']}
            themes = set()
            blocks = {}
            rendered_passability = {}
            native = NativeArt(upstream)
            exterior_allowed = allowed_exterior_art(native)
            for source in projected:
                key = map_id(source['name'])
                layout = layouts[emitted[key]['layout']]
                themes.add(layout['secondary_tileset'])
                files_by_bank = read_compiled_tilesets(tree, layout)
                attributes = [files['metatile_attributes.bin'] for files in files_by_bank]
                data = (tree / layout['blockdata_filepath']).read_bytes()
                rendered = unpack(f"<{len(source['blocks'])}H", data)
                self.assertEqual(emitted[key]['connections'], source['connections'] or None)
                self.assertEqual(emitted[key]['warp_events'],
                                 [{k: v for k, v in warp.items() if k != 'source_index'} for warp in source['warps']])
                cells = set()
                for index, (before, after) in enumerate(zip(source['blocks'], rendered, strict=True)):
                    self.assertEqual(after & 0xFC00, before & 0xFC00, key)
                    cell = after & 0x3FF
                    cells.add(cell)
                    attribute = unpack_from('<H', attributes[cell // 512], (cell % 512) * 2)[0]
                    expected = BEHAVIORS[before & 0x3FF]
                    if source['name'].endswith('_PokemonCenter_1F') and index == 12 * source['width'] + 8:
                        self.assertEqual(before & 0xC00, 0x400, key)
                        expected = 0x80
                    self.assertEqual(attribute & 0xFF, expected, key)
                artwork = compiled_metatile_art(files_by_bank)
                width = source['width']
                if source['name'] in EXTERIORS:
                    rendered_passability[key] = matching_exterior_cells(
                        source['blocks'], rendered, artwork, exterior_allowed)
                else:
                    # The reference pair is populated exclusively from the floor
                    # and warp recipe and the donor geometry, never from rendering
                    # metadata or metatile IDs assigned by the converter.
                    theme = room_kind(source['name'])
                    reference = ArtPair(native, 'building')
                    reference.primary.tile(BLANK_TILE, BLANK_PALETTE)
                    portals = {(w['x'], w['y']): w['dest_map'] for w in source['warps']}
                    chasm = {(i % width, i // width) for i, block in enumerate(source['blocks'])
                             if theme == 'Gym' and gym_chasm((i % width, i // width), block & 0x3FF)}
                    allowed = {}
                    for i, block in enumerate(source['blocks']):
                        if block & 0xC00:
                            continue
                        point = i % width, i // width
                        allowed[i] = allowed_room_cell(reference, theme, point, BEHAVIORS[block & 0x3FF],
                                                       portals.get(point), chasm)
                    pc = reference.cell(0x004, covered=True) if theme == 'Center' else None
                    expected = compiled_metatile_art([bank.files for bank in encode_emerald_tilesets(
                        reference.primary.tileset(), reference.secondary.tileset())])
                    rendered_passability[key] = {i for i, cell in allowed.items()
                                                 if has_walkable_art(rendered[i], artwork, {expected(cell)})}
                    if theme == 'Center':
                        self.assertEqual(source['blocks'][10 * width + 12] & 0xC00, 0x400)
                        self.assertIn(12 * width + 12, rendered_passability[key])
                        self.assertEqual(artwork(rendered[10 * width + 12] & 0x3FF), expected(pc))
                        storage, = [event for event in emitted[key]['bg_events']
                                    if event['script'] == 'HorizonM2b_Storage']
                        self.assertEqual((storage['x'], storage['y']), (12, 10))
                if source['name'] in ('NewBarkTown', 'CherrygroveCity', 'VioletCity'):
                    self.assertGreater(len(cells), 30, key)  # Fitted native terrain and facade art.
                    self.assertTrue(any(cell >= 512 for cell in cells), key)
                blocks[key] = source['blocks']
            self.assertEqual(len(themes), 10)
            tower = tree / 'data/tilesets/secondary/johto_tower/pillar.4bpp'
            frames = tower.read_bytes()
            self.assertEqual(len(frames), 4 * 9 * 4 * 32)  # Four frames, nine metatiles, four 4bpp tiles each.
            self.assertNotEqual(frames[:len(frames) // 4], frames[len(frames) // 4:len(frames) // 2])

            route = next(m for m in projected if m['name'] == 'Route29')
            self.assertEqual(route['raw'][12 * route['width'] + 14], 0x803B)
            route_id = map_id('Route29')
            route_blocks = blocks[route_id]
            # Isolate the three ledge cells to distinguish a jump from a detour.
            corridor = {route_id: [0x3407] * len(route_blocks)}
            for y in (11, 12, 13):
                index = y * route['width'] + 14
                corridor[route_id][index] = route_blocks[index]
            north, south = (route_id, 14, 11), (route_id, 14, 13)
            self.assertIn(south, reachable_tiles({route_id: by_id[route_id]}, corridor, {route_id: emitted[route_id]}, north))
            self.assertNotIn(north, reachable_tiles({route_id: by_id[route_id]}, corridor, {route_id: emitted[route_id]}, south))
            reverse = {'left': 'right', 'right': 'left', 'up': 'down', 'down': 'up'}
            for m in metadata:
                source_id = map_id(m['name'].removeprefix('Johto_'))
                for warp in m['warps']:
                    dest = by_id[warp['dest_map']]
                    anchor = dest['warps'][int(warp['dest_warp_id'])]
                    self.assertEqual(anchor['dest_map'], source_id)
                    data = (tree / 'data/layouts' / dest['name'] / 'map.bin').read_bytes()
                    block = unpack_from('<H', data, 2 * (anchor['y'] * dest['width'] + anchor['x']))[0]
                    self.assertEqual(block & 0xC00, 0)
                    # The landing must have a non-warp walkable neighboring tile.
                    neighbors = [(anchor['x'] + dx, anchor['y'] + dy) for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))]
                    occupied = stationary_tiles(emitted[warp['dest_map']])
                    self.assertNotIn((anchor['x'], anchor['y']), occupied)
                    self.assertTrue(any(0 <= x < dest['width'] and 0 <= y < dest['height'] and
                        (x, y) not in occupied and
                        not (unpack_from('<H', data, 2 * (y * dest['width'] + x))[0] & 0xC00) and
                        unpack_from('<H', data, 2 * (y * dest['width'] + x))[0] >> 12 == 3
                        for x, y in neighbors), dest['name'])
                for connection in m['connections']:
                    self.assertIn(dict(map=source_id, direction=reverse[connection['direction']], offset=-connection['offset']),
                                  by_id[connection['map']]['connections'])
            # Traverse the emitted terrain across actual warp anchors and seamless
            # matrix boundaries. A prefix-offset bug can pass local warp checks
            # while stranding the player in New Bark, so assert the full graph.
            start_id = 'MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F'
            first = by_id[start_id]['warps'][0]
            start = (start_id, first['x'], first['y'])
            visited = reachable_tiles(by_id, blocks, emitted, start)
            self.assertEqual({key for key, x, y in visited}, set(by_id))
            self.assertIn(('MAP_JOHTO_NEW_BARK_TOWN', 11, 14), visited)
            # Independently seed every local warp and NPC as well as the world
            # traversal, so inaccessible scripted booths receive the same guard.
            for key, map_data in by_id.items():
                width, height = map_data['width'], map_data['height']
                seeds = {(e['x'], e['y']) for e in
                         emitted[key]['warp_events'] + emitted[key]['object_events']}
                seeds.update((x, y) for area, x, y in visited if area == key)
                seen = set()
                pending = list(seeds)
                while pending:
                    x, y = pending.pop()
                    if (x, y) in seen or not (0 <= x < width and 0 <= y < height):
                        continue
                    seen.add((x, y))
                    index = y * width + x
                    if blocks[key][index] & 0xC00:
                        continue
                    self.assertIn(index, rendered_passability[key], (key, x, y))
                    pending.extend(((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)))
                if key.endswith('_POKEMON_CENTER_1F'):
                    self.assertIn((13, 8), seen)

            for key, map_data in emitted.items():
                for obj in map_data['object_events']:
                    targets = {(key, obj['x'] + dx, obj['y'] + dy)
                               for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))}
                    if obj['script'].endswith('_Nurse'):
                        self.assertEqual((obj['x'], obj['y']), (8, 11))
                        targets = {(key, 8, 13)}
                    self.assertTrue(targets & visited, (key, obj['script']))
            pier = report['pier']
            for dx in range(pier['width']):
                for dy in range(pier['height']):
                    self.assertIn(('MAP_JOHTO_NEW_BARK_TOWN', pier['x'] + dx, pier['y'] + dy), visited)
            self.assertEqual(len(report['tilesets']), 12)
            for symbol, budget in report['tilesets'].items():
                self.assertLessEqual(budget['tile_count'], 512)
                self.assertLessEqual(budget['metatile_count'], 512)
                self.assertLessEqual(budget['palette_count'], 6 if symbol.endswith('Primary') else 7)
        gba_build.verify_upstream(donor, lock['donors']['johto']['commit'])
        gba_build.verify_upstream(upstream, lock['base_engine']['commit'])
