"""Build-only Kanto and Platinum pilot integration after the Johto conversion."""
import hashlib
import json
import re
import shutil
from dataclasses import replace
from struct import pack, unpack
from pathlib import Path

from . import sinnoh, sinnoh_interiors
from .johto import constant, BEHAVIORS
from .johto_art import ArtPair, NativeArt, write_art
from .johto_exterior import render_exterior
from .m3_art import KantoArt, SinnohArt
from .pilot import append, write_json, validate_warp_approaches

KANTO_NAMES = ('Kanto_PalletTown_HorizonHouse_2F', 'Kanto_PalletTown_HorizonHouse_1F')


def object_event(x, y, graphics, script, local='1'):
    return dict(graphics_id='OBJ_EVENT_GFX_' + graphics, x=x, y=y, elevation=3,
                movement_type='MOVEMENT_TYPE_FACE_DOWN', movement_range_x=0, movement_range_y=0,
                trainer_type='TRAINER_TYPE_NONE', trainer_sight_or_berry_tree_id='0', script=script, flag='0')


def anchor(m, x, y, dest, index):
    m['warps'].append(dict(x=x, y=y, elevation=0, dest_map=dest, dest_warp_id=str(index)))
    m['blocks'][y * m['width'] + x] = 0x3008
    if 'floor' in m:
        m['floor'].add((x, y))
        m['fixtures'].pop((x, y), None)


def prepare_sinnoh(donor, *, retire_sinnoh_pier=False):
    maps = sinnoh.read_maps(donor)
    by_source = {m['source']: m for m in maps}
    by_name = {m['name']: m for m in maps}
    indices, excluded = {}, []
    for m in maps:
        if m['name'] not in sinnoh.EXTERIORS:
            sinnoh_interiors.prepare(m)
        m['exterior_warps'] = set()
        for i, event in enumerate(m['source_events']['warp_events']):
            if event['dest_header_id'] not in by_source:
                excluded.append(dict(map=m['name'], source_index=i, destination=event['dest_header_id']))
                continue
            indices[m['source'], i] = len(m['warps'])
            target = by_source[event['dest_header_id']]
            outside = target['name'] in sinnoh.EXTERIORS
            if m['name'] in sinnoh.EXTERIORS:
                x, y = event['x'] - m['origin'][0], event['z'] - m['origin'][1]
            else:
                x, y = sinnoh_interiors.warp_position(m, outside, i)
            if outside:
                m['exterior_warps'].add((x, y))
            anchor(m, x, y, sinnoh.map_id(target['name']), event['dest_warp_id'])
            m['warps'][-1]['source_index'] = i
    for m in maps:
        for w in m['warps']:
            e = m['source_events']['warp_events'][w['source_index']]
            target = by_source[e['dest_header_id']]
            reverse = target['source_events']['warp_events'][e['dest_warp_id']]
            if reverse['dest_header_id'] != m['source'] or reverse['dest_warp_id'] != w['source_index']:
                raise ValueError('Non-reciprocal Platinum warp: ' + m['name'])
            w['dest_warp_id'] = str(indices[target['source'], e['dest_warp_id']])
    for m in maps:
        m['closed_doors'] = []
        if m['name'] not in sinnoh.EXTERIORS:
            continue
        active = {(w['x'], w['y']) for w in m['warps']}
        for e in m['source_events']['warp_events']:
            point = e['x'] - m['origin'][0], e['z'] - m['origin'][1]
            if e['dest_header_id'] not in by_source and point not in active:
                m['blocks'][point[1] * m['width'] + point[0]] = 0x3407
                if 'HOUSE' in e['dest_header_id']:
                    m['closed_doors'].append(dict(x=point[0], y=point[1], dest_map='MAP_UNUSED_HOUSE'))
    # Shared-matrix exterior adjacency. Platinum's separate Lake Verity matrix
    # has its original gate warps as well as a GBA border corridor at the gate.
    exterior = [m for m in maps if m['name'] in sinnoh.EXTERIORS and m['name'] != 'LakeVerity']
    for a in exterior:
        ax, ay = a['origin']
        for b in exterior:
            if a is b:
                continue
            bx, by = b['origin']
            direction = None
            if max(ay, by) < min(ay + a['height'], by + b['height']):
                if ax + a['width'] == bx:
                    direction, offset = 'right', by - ay
                elif bx + b['width'] == ax:
                    direction, offset = 'left', by - ay
            if max(ax, bx) < min(ax + a['width'], bx + b['width']):
                if ay + a['height'] == by:
                    direction, offset = 'down', bx - ax
                elif by + b['height'] == ay:
                    direction, offset = 'up', bx - ax
            if direction:
                a['connections'].append(dict(map=sinnoh.map_id(b['name']), direction=direction, offset=offset))
    lake, front = by_name['LakeVerity'], by_name['VerityLakefront']
    # The original gate anchors lie at lake x46/47 and lakefront x48/49.
    lake['connections'].append(dict(map=sinnoh.map_id('VerityLakefront'), direction='down', offset=-2))
    front['connections'].append(dict(map=sinnoh.map_id('LakeVerity'), direction='up', offset=2))
    for m, columns, rows in ((lake, (46, 47), range(54, lake['height'])),
                             (front, (48, 49), range(0, 44))):
        for y in rows:
            for x in columns:
                if (x, y) not in {(w['x'], w['y']) for w in m['warps']}:
                    m['blocks'][y * m['width'] + x] = 0x3000
    coast = by_name['Route219']
    # Extend the existing north beach into the surf, preserving the DS coast.
    shore = [(i % coast['width'], i // coast['width']) for i, b in enumerate(coast['blocks'])
             if not b & 0xC00 and b >> 12 == 3 and (b & 1023) in (0, 5)]
    x, y = 12, 14
    if (x, y) not in shore:
        raise ValueError('Pinned Route 219 beach approach moved')
    if retire_sinnoh_pier:
        if not {(x - 1, y), (x, y - 1)}.issubset(shore):
            raise ValueError('Retired Route 219 pier landing needs walkable west and north approaches')
    width = coast['width']
    stamped = coast['blocks'].copy() if retire_sinnoh_pier else coast['blocks']
    for dy in range(7):
        for dx in range(2):
            stamped[(y + dy) * width + x + dx] = 0x300D
    if retire_sinnoh_pier:
        coast['legacy_pier_blocks'] = stamped
    else:
        coast['pier'] = dict(x=x, y=y, width=2, height=7)
        coast['objects'] = [object_event(x, y + 5, 'SAILOR', 'HorizonM3_Pier')]
    lake['objects'] = [
        object_event(45, 47, 'ITEM_BALL', 'HorizonM3_LakeStarter'),
        object_event(47, 48, 'RICH_BOY', 'HorizonM3_LakeBarry'),
    ]
    validate_warp_approaches(maps)
    return maps, excluded


def install_room_gameplay(m, region):
    theme = m.get('theme')
    heal = None
    if theme == 'Center':
        heal = 'HEAL_LOCATION_SINNOH_SANDGEM'
        m['objects'] = [object_event(8, 7, 'NURSE', m['name'] + '_Nurse')]
        m['bgs'] = [dict(type='sign', x=14, y=6, elevation=0,
                          player_facing_dir='BG_EVENT_PLAYER_FACING_ANY', script='HorizonM3_Storage')]
    elif theme == 'Link':
        m['objects'] = [object_event(x, 6, 'LINK_RECEPTIONIST', 'HorizonM3_Link', str(i))
                        for i, x in enumerate((4, 8, 12), 1)]
    elif theme == 'Mart':
        m['objects'] = [object_event(3, 5, 'MART_EMPLOYEE', 'HorizonM3_Clerk')]
    elif theme == 'Lab':
        m['objects'] = [object_event(10, 5, 'PROF_BIRCH', 'HorizonM3_Rowan')]
    elif m['name'].endswith(('GuestHouse_1F', 'HorizonHouse_1F')):
        heal = 'HEAL_LOCATION_' + ('KANTO_PALLET_HORIZON' if region == 'KANTO' else 'SINNOH_TWINLEAF')
        m['objects'] = [object_event(5, 7, 'MOM', 'HorizonM3_Host')]
    elif m['name'] == 'TwinleafTown_RivalHouse_1F':
        m['objects'] = [object_event(5, 7, 'RICH_BOY', 'HorizonM3_TwinleafBarry')]
    guest_room = m['name'] == 'TwinleafTown_GuestHouse_2F'
    if guest_room:
        barry = object_event(12, 3, 'RICH_BOY', 'HorizonM3_TwinleafBarry')
        barry['local_id'] = 'LOCALID_HORIZON_GUEST_BARRY'
        barry['flag'] = 'FLAG_HIDE_HORIZON_GUEST_BARRY'
        m['objects'] = [barry]
        m['bgs'] = [dict(type='sign', x=7, y=3, elevation=0, player_facing_dir='BG_EVENT_PLAYER_FACING_ANY', script='HorizonM3_Report')]
    m['heal'] = heal
    name = ('Sinnoh_' if region == 'SINNOH' else '') + m['name']
    transition = name + '_Respawn' if theme == 'Center' else 'HorizonM3_HideGuestBarry' if guest_room else None
    hooks = f'\tmap_script MAP_SCRIPT_ON_TRANSITION, {transition}\n' if transition else ''
    scripts = f'{name}_MapScripts::\n{hooks}\t.byte 0\n'
    if theme == 'Center':
        scripts += f'{name}_Respawn:\n\tsetrespawn {heal}\n\tend\n'
    if theme == 'Center':
        scripts += (f'{m["name"]}_Nurse::\n\tsetvar VAR_0x800B, 1\n'
                    '\tcall Common_EventScript_PkmnCenterNurse\n\twaitmessage\n\twaitbuttonpress\n\trelease\n\tend\n')
    return scripts


def render_sinnoh_exterior(m, art):
    # Border-gate warps are outdoor paths, never miniature house facades.
    gates = {(w['x'], w['y']) for w in m['warps'] if w['dest_map'] in
             ('MAP_SINNOH_LAKE_VERITY', 'MAP_SINNOH_VERITY_LAKEFRONT')}
    warps = []
    for w in m['warps']:
        if (w['x'], w['y']) in gates:
            continue
        dest = w['dest_map'].replace('GUEST_HOUSE', 'PLAYERS_HOUSE').replace('ROWANS_LAB', 'ELMS_LAB')
        warps.append(dict(w, dest_map=dest))
    warps += m.get('closed_doors', [])
    cells = list(render_exterior(dict(m, warps=warps), art, water_cell=art.shoreline))
    for x, y in gates:
        cells[y * m['width'] + x] = art.cell(0x121, behavior=0x61)
    return cells


def write_map_blocks(m, cells, path):
    m['visual_blocks'] = [(b & 0xFC00) | c for b, c in zip(m['blocks'], cells, strict=True)]
    path.write_bytes(pack(f'<{len(cells)}H', *m['visual_blocks']))


def install_maps(tree, maps, region, group_number):
    groups_path, layouts_path = tree / 'data/maps/map_groups.json', tree / 'data/layouts/layouts.json'
    groups, layouts = json.loads(groups_path.read_text()), json.loads(layouts_path.read_text())
    group = 'gMapGroup_' + region.title()
    if len(groups['group_order']) != group_number:
        raise ValueError('Unexpected M3 map group order')
    groups['group_order'].append(group)
    groups[group] = [('Sinnoh_' if region == 'SINNOH' else '') + m['name'] for m in maps]
    native, budgets = NativeArt(tree), {}
    pairs = {}
    restored_shore = None
    for m in maps:
        outside = region == 'SINNOH' and m['name'] in sinnoh.EXTERIORS
        theme = 'Exterior' if outside else m['theme']
        if theme not in pairs:
            pairs[theme] = SinnohArt(native, 'general' if outside else 'building') if region == 'SINNOH' else ArtPair(native, 'building')
        art = pairs[theme]
        name = ('Sinnoh_' if region == 'SINNOH' else '') + m['name']
        symbol = ('MAP_SINNOH_' + constant(m['name'])) if region == 'SINNOH' else 'MAP_' + constant(name)
        layout_id = 'LAYOUT_' + constant(name)
        stem = f'M3{region.title()}{theme}'
        layout = dict(id=layout_id, name=name + '_Layout', width=m['width'], height=m['height'],
                      primary_tileset=f'gTileset_Johto{stem}Primary', secondary_tileset=f'gTileset_Johto{stem}Secondary',
                      border_filepath=f'data/layouts/{name}/border.bin', blockdata_filepath=f'data/layouts/{name}/map.bin',
                      layout_version='emerald')
        layouts['layouts'].append(layout)
        directory = tree / 'data/layouts' / name
        directory.mkdir(parents=True)
        block_path = directory / 'map.bin'
        legacy_pier = m.pop('legacy_pier_blocks', None)
        if legacy_pier is not None:
            # Keep the linked metatile IDs used by the other exteriors' saved viewports.
            render_sinnoh_exterior(dict(m, blocks=legacy_pier), art)
            restored_shore = (m, art, block_path)
        else:
            cells = render_sinnoh_exterior(m, art) if outside else sinnoh_interiors.render(m, art)
            write_map_blocks(m, cells, block_path)
        border = art.cell(0x202, 'petalburg') if outside else art.black
        (directory / 'border.bin').write_bytes(pack('<4H', *([border | 0x3400] * 4)))
        scripts = install_room_gameplay(m, region)
        metadata = dict(id=symbol, name=name, layout=layout_id, music='MUS_ROUTE101' if outside else 'MUS_LITTLEROOT',
                        region='REGION_' + region, region_map_section='MAPSEC_SINNOH_' + m['section'] if region == 'SINNOH' else 'MAPSEC_PALLET_TOWN',
                        requires_flash=False, weather='WEATHER_SUNNY', map_type='MAP_TYPE_ROUTE' if outside else 'MAP_TYPE_INDOOR',
                        allow_cycling=outside, allow_escaping=False, allow_running=True, show_map_name=outside,
                        battle_scene='MAP_BATTLE_SCENE_NORMAL', connections=m['connections'] or None,
                        object_events=m['objects'], warp_events=[{k:v for k,v in w.items() if k != 'source_index'} for w in m['warps']],
                        coord_events=[], bg_events=m['bgs'])
        write_json(tree / 'data/maps' / name / 'map.json', metadata)
        (tree / 'data/maps' / name / 'scripts.inc').write_text(scripts)
        append(tree / 'data/event_scripts.s', f'\t.include "data/maps/{name}/scripts.inc"')
        if m['heal']:
            path = tree / 'src/data/heal_locations.json'
            heals = json.loads(path.read_text())
            x, y = (8, 9) if theme == 'Center' else (5, 8)
            heals['heal_locations'].append(dict(id=m['heal'], map=symbol, x=x, y=y,
                                              respawn_map=symbol, respawn_npc='1', respawn_x=x, respawn_y=y))
            write_json(path, heals)
    if restored_shore is not None:
        m, art, block_path = restored_shore
        write_map_blocks(m, render_sinnoh_exterior(m, art), block_path)
    for theme, pair in pairs.items():
        stem = f'M3{region.title()}{theme}'

        if not pair.primary.palettes:
            from .tilesets import BLANK_PALETTE
            pair.primary.palettes.append(BLANK_PALETTE)
        if len(pair.primary.palettes) > 6 or len(pair.secondary.palettes) > 7:
            raise ValueError(f'{stem} palettes {len(pair.primary.palettes)}/{len(pair.secondary.palettes)}')
        write_art(tree, pair, stem, stem, budgets)
    write_json(groups_path, groups)
    write_json(layouts_path, layouts)
    return budgets


def install_kanto(tree, donor):
    # Confirm the authentic FRLG donor footprint matches the pinned expansion copy.
    path = tree / 'data/layouts/PalletTown_Frlg/map.bin'
    original = path.read_bytes()
    if original != (donor / 'data/layouts/PalletTown/map.bin').read_bytes():
        raise ValueError('Pinned FireRed Pallet footprint differs from the engine import')
    rooms = []
    for name in KANTO_NAMES:
        m = dict(name=name, section='PALLET_TOWN', connections=[], warps=[], objects=[], bgs=[])
        sinnoh_interiors.prepare(m)
        m['exterior_warps'] = set()
        rooms.append(m)
    upper, lower = rooms
    anchor(upper, 12, 3, 'MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F', 1)
    anchor(lower, 6, 12, 'MAP_PALLET_TOWN', 3)
    lower['exterior_warps'].add((6, 12))
    anchor(lower, 12, 3, 'MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F', 0)
    budgets = install_maps(tree, rooms, 'KANTO', 76)
    native = NativeArt(tree)
    art = KantoArt(native)
    blocks = list(unpack('<480H', original))
    # Original buildings and the northern path retain every donor metatile.
    # The southwest open plot replaces the small flower bed, not an existing home.
    for y in range(10, 15):
        for x in range(4, 11):
            blocks[y * 24 + x] = 0x3000 | 0x296
    for dy in range(5):
        for dx in range(5):
            b = blocks[(3 + dy) * 24 + 5 + dx]
            blocks[(10 + dy) * 24 + 5 + dx] = b
    # Finish the expanded south shoreline with the native flat bank course.
    for x in range(2, 22):
        if x not in (7, 8, 9, 10):
            blocks[19 * 24 + x] = 0x1123
    for y in range(20, 26):
        blocks.extend([blocks[18 * 24 + x] if x in (0, 1, 22, 23) else 0x1000 | 0x12B for x in range(24)])
    metadata_path = tree / 'data/maps/PalletTown_Frlg/map.json'
    metadata = json.loads(metadata_path.read_text())
    metadata['warp_events'].append(dict(x=6, y=14, elevation=0, dest_map='MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F', dest_warp_id='0'))
    # Imported FRLG story scenes are outside the pilot and would otherwise trap
    # a visiting player on Route 1 before a FireRed starter scene exists.
    metadata['coord_events'] = []
    metadata['connections'] = None
    metadata['object_events'] = [object_event(11, 19, 'SAILOR', 'HorizonM3_Pier')]
    metadata['bg_events'] = [e for e in metadata['bg_events'] if e['x'] > 10]
    pier = {(x, y) for y in range(17, 25) for x in (10, 11)}
    # The deck starts on walkable grass, crosses the new south shore and ends in water.
    for x, y in pier:
        blocks[y * 24 + x] = 0x300D
    warp_positions = {(w['x'], w['y']) for w in metadata['warp_events']}
    visual = []
    emerald = ArtPair(native, 'general', art.primary)
    emerald.secondary = art.secondary
    for i, block in enumerate(blocks):
        x, y = i % 24, i // 24
        if (x, y) in pier:
            cell = emerald.cell(0x221, 'pacifidlog', covered=True)
        else:
            number = block & 1023
            # Native FRLG roof overhangs permit walking underneath their top
            # layer. The pilot's strict standing-art contract makes roofs solid.
            if number in (0x281, 0x282, 0x283, 0x2A8, 0x2A9, 0x2BD, 0x2B5):
                block |= 0x400
            # Keep native art and layer ordering; only normalize the traversal MB.
            behavior = 0x61 if (x, y) in warp_positions else 0x10 if number in (0x123, 0x12A, 0x12B, 0x12C) else 0
            cell = art.cell(number, 'pallet_town_frlg', behavior=behavior)
        if (x, y) in warp_positions:
            block = 0x3000
        visual.append((block & 0xFC00) | cell)
    path.write_bytes(pack(f'<{len(visual)}H', *visual))
    # Repack the four native border cells alongside the map, without resampling.
    border_path = tree / 'data/layouts/PalletTown_Frlg/border.bin'
    border = unpack('<4H', border_path.read_bytes())
    border_path.write_bytes(pack('<4H', *(0x3400 | art.cell(b & 1023, 'pallet_town_frlg') for b in border)))
    write_art(tree, art, 'M3Pallet', 'M3Pallet', budgets)
    layouts_path = tree / 'data/layouts/layouts.json'
    layouts = json.loads(layouts_path.read_text())
    layout = next(l for l in layouts['layouts'] if l['id'] == metadata['layout'])
    layout.update(height=26, primary_tileset='gTileset_JohtoM3PalletPrimary', secondary_tileset='gTileset_JohtoM3PalletSecondary', layout_version='emerald')
    write_json(layouts_path, layouts)
    write_json(metadata_path, metadata)
    return rooms, budgets, dict(x=10, y=17, width=2, height=8)


def install_encounters(tree, donor, maps):
    species = (donor / 'generated/species.txt').read_text().splitlines()
    allowed = set(species[1:494])
    path = tree / 'src/data/wild_encounters.json'
    wild = json.loads(path.read_text())
    entries = []
    for m in maps:
        if m['encounter'] == 'ENCOUNTERS_NONE':
            continue
        source = json.loads((donor / f'res/field/encounters/{m["encounter"]}.json').read_text())
        for time, replacements in (('Morning', None), ('Day', 'day'), ('Evening', 'day'), ('Night', 'night')):
            tables = {}
            def mon(e):
                if e['species'] not in allowed:
                    raise ValueError('Non-Gen1-4 Platinum encounter: ' + e['species'])
                low, high = (e['level'], e['level']) if 'level' in e else (e['level_min'], e['level_max'])
                if not 1 <= low <= high <= 100:
                    raise ValueError('Invalid Platinum encounter level')
                return dict(species=e['species'], min_level=low, max_level=high)
            if source['land_rate']:
                land = [mon(e) for e in source['land_encounters']]
                if replacements:
                    for slot, value in zip((2, 3), source[replacements], strict=True):
                        if value not in allowed:
                            raise ValueError('Invalid time-of-day species')
                        land[slot]['species'] = value
                tables['land_mons'] = dict(encounter_rate=source['land_rate'], mons=land)
            if source['surf_rate']:
                tables['water_mons'] = dict(encounter_rate=source['surf_rate'], mons=[mon(e) for e in source['surf_encounters']])
            fishing = [mon(source[rod + '_encounters'][i])
                       for rod, indices in (('old_rod', (0, 4)), ('good_rod', (0, 2, 4)), ('super_rod', (0, 1, 2, 3, 4)))
                       for i in indices if source[rod + '_rate']]
            if fishing:
                if len(fishing) != 10:
                    raise ValueError('Partial Platinum fishing table')
                tables['fishing_mons'] = dict(encounter_rate=25, mons=fishing)
            if tables:
                entries.append(dict(map=sinnoh.map_id(m['name']), base_label='gSinnoh' + m['name'] + '_' + time, **tables))
    wild['wild_encounter_groups'][0]['encounters'].extend(entries)
    write_json(path, wild)
    return len(entries)


def link_frlg_objects(tree, names, define, palettes=()):
    """Link selected engine FRLG object graphics into an Emerald profile."""
    objects = tree / 'src/data/object_events'
    declarations = {
        'object_event_graphics.h': [r'const u16 gObjectEventPic_' + name + r'\[\] = .*?;' for name in names]
            + [r'const u16 gObjectEventPal_' + name + r'\[\] = .*?;' for name in palettes],
        'object_event_pic_tables.h': [
            r'static const struct SpriteFrameImage sPicTable_' + name + r'\[\] = \{.*?\n};' for name in names],
        'object_event_graphics_info.h': [
            r'const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_' + name + r' = \{.*?\n};' for name in names],
    }
    for filename, patterns in declarations.items():
        path = objects / filename
        source = path.read_text()
        append(path, f'#ifdef {define}\n'
               + '\n'.join(re.search(pattern, source, re.S)[0] for pattern in patterns) + '\n#endif')

    def link_table_rows(path, rows):
        source = path.read_text()
        anchor = '#endif // IS_FRLG'
        if source.count(anchor) != 1:
            raise ValueError(f'FRLG object table moved in {path.name}')
        linked = '\n'.join(re.search(pattern, source, re.M)[0] for pattern in rows)
        path.write_text(source.replace(anchor, anchor + f'\n#ifdef {define}\n' + linked + '\n#endif'))

    link_table_rows(objects / 'object_event_graphics_info_pointers.h',
                    [r'^    \[OBJ_EVENT_GFX_\w+\] *= *&gObjectEventGraphicsInfo_' + name + ',' for name in names])
    if palettes:
        link_table_rows(tree / 'src/event_object_movement.c',
                        [r'^    \{gObjectEventPal_' + name + r',.*?},' for name in palettes])


def link_pallet_objects(tree):
    """Link the FRLG actors referenced by the Pallet layouts in Emerald."""
    link_frlg_objects(tree, ('Daisy', 'MomFrlg', 'ProfOak', 'Scientist', 'TownMap', 'WorkerF'),
                      'HORIZON_M3_HUB', ('NpcBlue', 'NpcGreen', 'NpcWhite'))


def install_native_pallet(tree):
    """Keep the four existing FRLG rooms byte-for-byte, including their layouts.

    Their unused FireRed story entry points receive pilot dialogue adapters;
    compiling the entire FireRed story would reference deliberately stubbed flags.
    """
    layouts = json.loads((tree / 'data/layouts/layouts.json').read_text())['layouts']
    needed = set()
    for l in layouts:
        if l['id'].startswith('LAYOUT_PALLET_TOWN_'):
            needed.update((l['primary_tileset'], l['secondary_tileset']))
    headers = (tree / 'src/data/tilesets/headers.h').read_text()
    symbols = set()
    declarations = []
    for name in sorted(needed):
        declaration = re.search(r'const struct Tileset ' + name + r' =\s*\{.*?\};', headers, re.S)[0]
        declarations.append(declaration)
        symbols.update(re.findall(r'= (g(?:TilesetTiles|TilesetPalettes|Metatiles|MetatileAttributes)_\w+)', declaration))
    append(tree / 'src/data/tilesets/headers.h', '#ifdef HORIZON_M3_HUB\n' + '\n'.join(declarations) + '\n#endif')
    for file in ('graphics.h', 'metatiles.h'):
        path = tree / 'src/data/tilesets' / file
        text = path.read_text()
        declarations = []
        for name in sorted(symbols):
            match = re.search(r'(?:ALIGNED\(4\) )?const (?:u16|u32) ' + name + r'\[.*?;', text, re.S)
            if match:
                declarations.append(match[0])
        append(path, '#ifdef HORIZON_M3_HUB\n' + '\n'.join(declarations) + '\n#endif')
    link_pallet_objects(tree)
    # Emit the existing FRLG layouts while retaining isFrlg and 640/7 indexing.
    path = tree / 'tools/mapjson/mapjson.cpp'
    text = path.read_text().replace('version == "emerald" && layout_version != "emerald"',
            'version == "emerald" && layout_version != "emerald" && json_to_string(layout, "id").rfind("LAYOUT_PALLET_TOWN_", 0) != 0')
    path.write_text(text)
    scripts = []
    labels = set()
    names = ('PalletTown_Frlg', 'PalletTown_PlayersHouse_1F_Frlg', 'PalletTown_PlayersHouse_2F_Frlg',
             'PalletTown_RivalsHouse_Frlg', 'PalletTown_ProfessorOaksLab_Frlg')
    for name in names:
        path = tree / 'data/maps' / name / 'map.json'
        m = json.loads(path.read_text())
        if name == 'PalletTown_ProfessorOaksLab_Frlg':
            # These FireRed scenes depend on unavailable story flags.
            m['coord_events'] = []
            m['object_events'] = [e for e in m['object_events']
                                  if e['graphics_id'] not in {'OBJ_EVENT_GFX_BLUE', 'OBJ_EVENT_GFX_POKEDEX'}]
            write_json(path, m)
        scripts.append(name + '_MapScripts::\n\t.byte 0\n')
        labels.update(e['script'] for k in ('object_events','bg_events','coord_events') for e in m[k]
                      if e.get('script', '').startswith('PalletTown'))
    interactions = {
        'PalletTown_PlayersHouse_1F_EventScript_Mom': 'HorizonM3_RedsMom',
        'PalletTown_RivalsHouse_EventScript_Daisy': 'HorizonM3_Daisy',
        'PalletTown_ProfessorOaksLab_EventScript_ProfOak': 'HorizonM3_Oak',
        'PalletTown_ProfessorOaksLab_EventScript_BulbasaurBall': 'HorizonM3_Oak',
        'PalletTown_ProfessorOaksLab_EventScript_CharmanderBall': 'HorizonM3_Oak',
        'PalletTown_ProfessorOaksLab_EventScript_SquirtleBall': 'HorizonM3_Oak',
        'PalletTown_ProfessorOaksLab_EventScript_Computer': 'HorizonM3_Storage',
    }
    # M5 provides the three Aide labels in the opening, and binds fixtures
    # by position in props_m5. Earlier profiles retain the resident adapter.
    for label in sorted(labels):
        if label in interactions:
            scripts.append(label + '::\n\tgoto ' + interactions[label] + '\n')
        else:
            scripts.append(f'\t.ifndef HorizonM5Enabled\n{label}::\n\tgoto HorizonM3_PalletNPC\n\t.endif\n')
    path = tree / 'data/scripts/horizon_m3_pallet.inc'
    path.write_text('\n'.join(scripts))
    append(tree / 'data/event_scripts.s', '\t.include "data/scripts/horizon_m3_pallet.inc"')


def install_runtime(tree, sinnoh_maps):
    append(tree / 'include/config/general.h', '#define HORIZON_M3_HUB 1')
    append(tree / 'include/constants/region_map.h', '#define REGION_SINNOH 5')
    # mapjson validates the engine format independently from the region label.
    path = tree / 'tools/mapjson/mapjson.cpp'
    path.write_text(path.read_text().replace('region != "REGION_JOHTO"',
                                           'region != "REGION_JOHTO" && region != "REGION_SINNOH" && map_name.rfind("PalletTown", 0) != 0 && map_name.rfind("Kanto_PalletTown", 0) != 0'))
    install_native_pallet(tree)
    path = tree / 'src/data/region_map/region_map_sections.json'
    sections = json.loads(path.read_text())
    for section in dict.fromkeys(m['section'] for m in sinnoh_maps):
        sections['map_sections'].append(dict(id='MAPSEC_SINNOH_' + section, name=section.replace('_', ' ')))
    write_json(path, sections)
    registry = [('MAP_PALLET_TOWN_PLAYERS_HOUSE_1F', 0x02000100), ('MAP_PALLET_TOWN_PLAYERS_HOUSE_2F', 0x02000101),
                ('MAP_PALLET_TOWN_RIVALS_HOUSE', 0x02000102), ('MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB', 0x02000103),
                ('MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F', 0x02000104)]
    registry += [(sinnoh.map_id(m['name']), 0x04000100 + i) for i, m in enumerate(sinnoh_maps) if i > 1]
    text = '#ifndef HORIZON_M3_MAPS_H\n#define HORIZON_M3_MAPS_H\n'
    for region, subset in (('KANTO', registry[:5]), ('SINNOH', registry[5:])):
        text += '#define HORIZON_M3_' + region + '_MAP_LIST(X) \\\n' + ' \\\n'.join(f'    X({name}, {stable:#010x}u)' for name, stable in subset) + '\n'
    text += '#endif\n'
    (tree / 'include/horizon_m3_maps.h').write_text(text)
    append(tree / 'data/event_scripts.s', '\t.include "data/scripts/horizon_m3.inc"')
    shutil.copyfile(Path(__file__).with_name('m3_scripts.inc'), tree / 'data/scripts/horizon_m3.inc')
    party = """


=== TRAINER_HORIZON_BARRY ===
Name: Barry
Class: Rival
Pic: Rich Boy
Gender: Male
AI: Basic Trainer

Starly
Level: 5
IVs: 8 HP / 8 Atk / 8 Def / 8 SpA / 8 SpD / 8 Spe
"""
    append(tree / 'src/data/trainers.party', party)
    if (tree / 'test/horizon').is_dir():
        append(tree / 'test/battle/trainer_control.party', party)


def convert(tree, firered, platinum, *, retire_sinnoh_pier=False):
    intro = tree / 'graphics/birch_speech'
    shutil.copyfile(firered / 'graphics/trainers/front_pics/professor_oak_front_pic.png', intro / 'horizon_oak.png')
    shutil.copyfile(firered / 'graphics/trainers/palettes/professor_oak.pal', intro / 'horizon_oak.pal')
    rooms, kanto_budgets, pallet_pier = install_kanto(tree, firered)
    maps, excluded = prepare_sinnoh(platinum, retire_sinnoh_pier=retire_sinnoh_pier)
    budgets = install_maps(tree, maps, 'SINNOH', 77)
    install_runtime(tree, maps)
    report = dict(schema_version=1, projection='platinum-terrain-native-gba-v1',
                  sinnoh_map_count=len(maps), kanto_new_map_count=len(rooms),
                  tilesets={**kanto_budgets, **budgets}, excluded_warps=excluded,
                  encounter_table_count=install_encounters(tree, platinum, maps),
                  pallet_pier=pallet_pier, sandgem_pier=next((m['pier'] for m in maps if 'pier' in m), None),
                  limitations=['Platinum 3D terrain is dressed with native GBA pixel art.',
                               'Rooms are fitted to GBA scale; door topology retains donor warp indices.',
                               'Optional houses, Union Room and Verity Cavern are outside the opening frontier.',
                               'Lake Verity retains gate warps and adds a symmetric GBA border corridor.',
                               'Fishing projects DS 5/5/5 slots to GBA 2/3/5; evening uses day encounters.'])
    metadata = []
    for m in rooms + maps:
        metadata.append({k: (sorted(v) if isinstance(v, set) else v) for k, v in m.items()
                         if k not in ('fixtures', 'floor', 'visual_blocks')})
    write_json(tree / 'm3-conversion-maps.json', metadata)
    report['generated_maps_sha256'] = hashlib.sha256((tree / 'm3-conversion-maps.json').read_bytes()).hexdigest()
    write_json(tree / 'm3-conversion-budget.json', report)
    return report
