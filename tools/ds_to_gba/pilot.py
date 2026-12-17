"""Build-time HGSS -> Emerald Johto pilot. All generated art stays in staging."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from struct import pack

from .formats import narc_members, read_land, read_matrix
from .johto import MAPS, EXTERIORS, CENTER_RESPAWN, DS_TERRAIN, interior_behavior, constant, map_id, project_terrain, encounter_table
from .johto_gameplay import install_gameplay, map_gameplay
from .johto_art import ArtBank, ArtPair, NativeArt, swaying_pillar, write_art, write_pillar_animation
from .johto_exterior import render_exterior
from .johto_interior import render_interior, room_kind


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n')


def append(path: Path, value: str) -> None:
    with path.open('a') as stream:
        stream.write('\n' + value + '\n')


def render_maps(tree: Path, maps: list[dict]) -> dict:
    native, budgets = NativeArt(tree), {}
    exterior = ArtPair(native, 'general', style='outdoor')
    primary = ArtBank()
    interiors = {}
    pillar, pillar_start, pillar_frames = None, None, None

    for m in maps:
        if m['name'] in EXTERIORS:
            pair = exterior
            kinds = 'Exterior', 'Exterior'
            cells = render_exterior(m, pair)
            border = pair.cell(0x202, 'petalburg')
        else:
            kind = room_kind(m['name'])
            if kind not in interiors:
                interiors[kind] = ArtPair(native, 'building', primary)
                if kind == 'Tower':
                    pillar, pillar_start, pillar_frames = swaying_pillar(interiors[kind])
            pair = interiors[kind]
            kinds = 'Interior', kind
            cells = render_interior(m, kind, pair, pillar if kind == 'Tower' else None)
            border = pair.black

        # Preserve the collision and elevation bits. The only behavior
        # override is the blocked Pokémon Center counter for talking across it.
        visual = []
        for index, (block, cell) in enumerate(zip(m['blocks'], cells, strict=True)):
            y, x = divmod(index, m['width'])
            if pair.behavior(cell) != interior_behavior(m['name'], (x, y), block & 0x3FF):
                raise ValueError(f"Visual metatile behavior differs from donor in {m['name']}")
            visual.append((block & 0xFC00) | cell)
        m['visual_blocks'] = visual
        m['visual_border'] = 0x3400 | border
        m['visual_tilesets'] = kinds

    write_art(tree, exterior, 'Exterior', 'Exterior', budgets)
    for kind, pair in interiors.items():
        callback = 'TilesetCB_JohtoTower' if kind == 'Tower' else 'NULL'
        write_art(tree, pair, 'Interior', kind, budgets, callback)
    if pillar_frames is not None:
        write_pillar_animation(tree, pillar_start, pillar_frames)
    return budgets


def read_maps(donor: Path, roster=MAPS) -> list[dict]:
    headers = (donor / 'src/data/map_headers.h').read_text()
    numbers = dict((key, int(value)) for key, value in re.findall(
        r'#define (MAP_\w+)\s+(\d+)', (donor / 'include/constants/maps.h').read_text()))
    land = narc_members((donor / 'files/a/0/6/5').read_bytes())
    result = []
    for name, source, section in roster:
        key = 'MAP_' + source
        header = re.search(r'\[' + key + r'\] = \{(.*?)\},', headers, re.S)[1]
        matrix_name = re.search(r'matrixId = NARC_map_matrix_(.*?)_bin', header)[1]
        event_name = re.search(r'eventsBank = NARC_zone_event_(.*?)_bin', header)[1]
        matrix = read_matrix((donor / f'files/fielddata/mapmatrix/map_matrix/{matrix_name}.bin').read_bytes(), numbers[key])
        cells = [(i % matrix.width, i // matrix.width, model) for i, model in enumerate(matrix.models)
                 if matrix.headers[i] == numbers[key] and model != 0xFFFF]
        if not cells:
            raise ValueError(f'No matrix cells for {key}')
        x0, y0 = min(c[0] for c in cells), min(c[1] for c in cells)
        width = (max(c[0] for c in cells) - x0 + 1) * 32
        height = (max(c[1] for c in cells) - y0 + 1) * 32
        raw = [0x8000] * (width * height)
        for x, y, model in cells:
            grid = read_land(land[model])
            for row in range(32):
                start = ((y - y0) * 32 + row) * width + (x - x0) * 32
                raw[start:start + 32] = grid[row * 32:row * 32 + 32]
        events = json.loads((donor / f'files/fielddata/eventdata/zone_event/{event_name}.json').read_text())
        result.append(dict(name=name, source=key, section=section, width=width, height=height,
                           origin=(x0 * 32, y0 * 32), cells=cells, raw=raw, events=events,
                           blocks=[project_terrain(a) for a in raw], connections=[], warps=[]))
    return result


def connect_maps(maps: list[dict]) -> None:
    """Rectangle origins derive from the shared matrix, so connection offsets invert exactly."""
    exterior = [m for m in maps if m['name'] in EXTERIORS]
    for a in exterior:
        ax, ay = a['origin']
        for b in exterior:
            if a is b:
                continue
            bx, by = b['origin']
            horizontal_overlap = max(ax, bx) < min(ax + a['width'], bx + b['width'])
            vertical_overlap = max(ay, by) < min(ay + a['height'], by + b['height'])
            direction = None
            if vertical_overlap and bx + b['width'] == ax:
                direction, offset = 'left', by - ay
            elif vertical_overlap and ax + a['width'] == bx:
                direction, offset = 'right', by - ay
            elif horizontal_overlap and by + b['height'] == ay:
                direction, offset = 'up', bx - ax
            elif horizontal_overlap and ay + a['height'] == by:
                direction, offset = 'down', bx - ax
            if direction:
                a['connections'].append(dict(map=map_id(b['name']), direction=direction, offset=offset))


def event_inside(m: dict, event: dict) -> bool:
    return (m['origin'][0] <= event['x'] < m['origin'][0] + m['width']
            and m['origin'][1] <= event['z'] < m['origin'][1] + m['height'])


def local_position(m: dict, event: dict) -> tuple[int, int]:
    x, y = event['x'] - m['origin'][0], event['z'] - m['origin'][1]
    if not 0 <= x < m['width'] or not 0 <= y < m['height']:
        raise ValueError(f"Event outside {m['name']}: {x},{y}")
    return x, y


def wire_warps(maps: list[dict]) -> list[dict]:
    by_source = {m['source']: m for m in maps}
    indices = {}
    excluded = []
    for m in maps:
        for i, event in enumerate(m['events'].get('warps', [])):
            if event['header'] in by_source:
                indices[m['source'], i] = len(m['warps'])
                x, y = local_position(m, event)
                m['warps'].append(dict(x=x, y=y, elevation=0, dest_map=map_id(by_source[event['header']]['name']),
                                       dest_warp_id=str(event['anchor']), source_index=i))
            else:
                excluded.append(dict(map=m['name'], source_index=i, destination=event['header']))
                x, y = local_position(m, event)
                m['blocks'][y * m['width'] + x] = 7 | 0x400 | 0x3000
    for m in maps:
        for warp in m['warps']:
            event = m['events']['warps'][warp['source_index']]
            target = by_source[event['header']]
            anchor = event['anchor']
            reverse = target['events']['warps'][anchor]
            if reverse['header'] != m['source']:
                raise ValueError(f"Non-reciprocal donor warp in {m['name']}")
            warp['dest_warp_id'] = str(indices[target['source'], anchor])
            # Warp anchors dispatch on entry and do not force an arrival step.
            # Neighboring approach tiles retain source collision.
            tile = 9 if ('SproutTower' in m['name'] and 'SPROUT_TOWER' in event['header']) else 8
            m['blocks'][warp['y'] * m['width'] + warp['x']] = tile | 0x3000
    return excluded


def warp_approaches(m: dict, warp: dict) -> set[tuple[int, int]]:
    return {(x, y) for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0))
            for x, y in [(warp['x'] + dx, warp['y'] + dy)]
            if 0 <= x < m['width'] and 0 <= y < m['height']
            and not m['blocks'][y * m['width'] + x] & 0xC00
            and m['blocks'][y * m['width'] + x] >> 12 == 3}


def validate_warp_approaches(maps: list[dict]) -> None:
    """Reject isolated anchors instead of carving away donor collision geometry."""
    for m in maps:
        for warp in m['warps']:
            if not warp_approaches(m, warp):
                raise ValueError(f"No walkable warp approach: {m['name']} {warp}")


def add_pier(m: dict) -> dict:
    """A two-cell-wide five-cell pier extends east from New Bark's existing bank."""
    # Source town cell (21,12): bank x=700; deck begins at x=699, z=401.
    x, y = 699 - m['origin'][0], 401 - m['origin'][1]
    for dy in range(2):
        for dx in range(5):
            m['blocks'][(y + dy) * m['width'] + x + dx] = 13 | 0x3000
    return dict(map=m['name'], x=x, y=y, width=5, height=2)


def install_maps(tree: Path, maps: list[dict]) -> dict:
    groups_path, layouts_path = tree / 'data/maps/map_groups.json', tree / 'data/layouts/layouts.json'
    groups, layouts = json.loads(groups_path.read_text()), json.loads(layouts_path.read_text())
    if len(groups['group_order']) != 75:
        raise ValueError('Pinned Johto map group must be 75')
    groups['group_order'].append('gMapGroup_Johto')
    groups['gMapGroup_Johto'] = ['Johto_' + m['name'] for m in maps]
    metadata, excluded_events = [], []
    event_counts = Counter()
    for m in maps:
        name, symbol = 'Johto_' + m['name'], constant('Johto_' + m['name'])
        directory = tree / 'data/maps' / name
        directory.mkdir(parents=True)
        kind = 'Exterior' if m['name'] in EXTERIORS else 'Interior'
        primary, secondary = m['visual_tilesets']
        layout = dict(id='LAYOUT_' + symbol, name=name + '_Layout', width=m['width'], height=m['height'],
                      primary_tileset=f'gTileset_Johto{primary}Primary', secondary_tileset=f'gTileset_Johto{secondary}Secondary',
                      border_filepath=f'data/layouts/{name}/border.bin', blockdata_filepath=f'data/layouts/{name}/map.bin',
                      layout_version='emerald')
        layouts['layouts'].append(layout)
        layout_dir = tree / 'data/layouts' / name
        layout_dir.mkdir(parents=True)
        (layout_dir / 'map.bin').write_bytes(pack(f"<{len(m['blocks'])}H", *m['visual_blocks']))
        (layout_dir / 'border.bin').write_bytes(pack('<4H', *([m['visual_border']] * 4)))
        sole_approaches = set().union(*(a for w in m['warps'] if len(a := warp_approaches(m, w)) == 1))
        for event in m['events'].get('objects', []):
            if event_inside(m, event) and local_position(m, event) in sole_approaches:
                excluded_events.append(dict(map=name, kind='object_on_sole_warp_approach',
                                            id=event['id'], event_flag=event['eventFlag'], x=event['x'], z=event['z']))
        objects, bgs, scripts, music = map_gameplay(m, sole_approaches)
        coords = []
        event_counts.update(object_count=len(objects), coord_event_count=len(coords), signpost_count=len(bgs))
        warps = [{k: v for k, v in w.items() if k != 'source_index'} for w in m['warps']]
        write_json(directory / 'map.json', dict(id=map_id(m['name']), name=name, layout=layout['id'],
                   music=music, region='REGION_JOHTO',
                   region_map_section='MAPSEC_JOHTO_' + m['section'], requires_flash=False, weather='WEATHER_SUNNY',
                   map_type='MAP_TYPE_ROUTE' if kind == 'Exterior' else 'MAP_TYPE_INDOOR', allow_cycling=kind == 'Exterior',
                   allow_escaping=False, allow_running=True, show_map_name=kind == 'Exterior',
                   battle_scene='MAP_BATTLE_SCENE_NORMAL', connections=m['connections'] or None,
                   object_events=objects, warp_events=warps, coord_events=coords, bg_events=bgs))
        (directory / 'scripts.inc').write_text(scripts)
        append(tree / 'data/event_scripts.s', f'\t.include "data/maps/{name}/scripts.inc"')
        metadata.append(dict(name=name, source=m['source'], origin=m['origin'], width=m['width'], height=m['height'],
                             cells=m['cells'], warps=m['warps'], connections=m['connections'],
                             unknown_behaviors=dict(sorted(Counter(str(a & 255) for a in m['raw'] if a & 255 not in DS_TERRAIN).items())),
                             source_events=m['events']))
    write_json(groups_path, groups)
    write_json(layouts_path, layouts)
    # Keep existing sections at their original indices. Johto starts above 255.
    path = tree / 'src/data/region_map/region_map_sections.json'
    sections = json.loads(path.read_text())
    # Name the unused numeric range with empty labels so UI callers never see
    # NULL names when a boxed met location occupies a reserved pre-Johto ID.
    while len(sections['map_sections']) < 253:
        sections['map_sections'].append(dict(id=f"MAPSEC_HORIZON_RESERVED_{len(sections['map_sections'])}", name=''))
    for section in dict.fromkeys(m['section'] for m in maps):
        sections['map_sections'].append(dict(id='MAPSEC_JOHTO_' + section, name=section.replace('_', ' ')))
    write_json(path, sections)
    path = tree / 'src/data/region_map/region_map_sections.constants.json.txt'
    path.write_text(path.read_text().replace('{% if loop.index == 253 %}',
                    '{% if map_section.id == "MAPSEC_JOHTO_NEW_BARK_TOWN" %}'))
    append(tree / 'include/constants/region_map.h', '#define REGION_JOHTO 4')
    config = tree / 'include/config/general.h'
    config.write_text(config.read_text() + '\n#define HORIZON_JOHTO_MAPS 1\n')
    # Runtime warp lookup and native tests use this generated, source-only registry.
    (tree / 'include/horizon_johto_maps.h').write_text(
        '#ifndef HORIZON_JOHTO_MAP_LIST\n#define HORIZON_JOHTO_MAP_LIST(X) \\\n' + ' \\\n'.join(
            f'    X({map_id(m["name"])}, {0x01000100 + i}u)' for i, m in enumerate(maps) if i > 1)
        + '\n#endif\n')
    write_json(tree / 'johto-conversion-maps.json', metadata)
    return dict(event_counts, excluded_event_positions=excluded_events,
                source_coord_trigger_count=sum(len(m['events'].get('coords', [])) for m in maps))


def install_encounters(tree: Path, donor: Path, maps: list[dict]) -> dict:
    allowed = {name for name, number in re.findall(r'#define (SPECIES_\w+)\s+(\d+)',
               (donor / 'include/constants/species.h').read_text()) if 1 <= int(number) <= 493}
    entries = {e['map']: e for e in json.loads((donor / 'files/fielddata/encountdata/gs_enc_data.json').read_text())['encounters']}
    path = tree / 'src/data/wild_encounters.json'
    wild = json.loads(path.read_text())
    group = wild['wild_encounter_groups'][0]
    converted = []
    for m in maps:
        # Encounter identifiers are the event script's final filename stem.
        key = Path(m['events']['header']).stem.removeprefix('event_')
        if key not in entries:
            continue
        for source_time, gba_time in (('morn', 'Morning'), ('day', 'Day'), ('day', 'Evening'), ('nite', 'Night')):
            tables = encounter_table(entries[key], allowed, source_time)
            if tables:
                entry = dict(map=map_id(m['name']), base_label='gJohto' + m['name'] + '_' + gba_time, **tables)
                group['encounters'].append(entry)
                converted.append(entry)
    write_json(path, wild)
    # Preserve actual morning/evening/night tables in the compiled ROM.
    path = tree / 'include/config/overworld.h'
    text = path.read_text()
    text = re.sub(r'(#define\s+OW_TIME_OF_DAY_ENCOUNTERS\s+)FALSE', r'\g<1>TRUE', text)
    path.write_text(text)
    return dict(encounter_table_count=len(converted), encounter_count=sum(
        len(table['mons']) for e in converted for key, table in e.items() if key.endswith('_mons')))


def convert(tree: Path, donor: Path) -> dict:
    """Only call on isolated engine and immutable donor commit exports."""
    maps = read_maps(donor)
    connect_maps(maps)
    excluded = wire_warps(maps)
    validate_warp_approaches(maps)
    pier = add_pier(next(m for m in maps if m['name'] == 'NewBarkTown'))
    report = dict(schema_version=1, projection='native-emerald-metatiles-v1', converted_map_count=len(maps),
                  warp_count=sum(len(m['warps']) for m in maps),
                  connection_count=sum(len(m['connections']) for m in maps),
                  excluded_warps=excluded, pier=pier, tilesets=render_maps(tree, maps),
                  **install_maps(tree, maps), **install_encounters(tree, donor, maps))
    install_gameplay(tree)
    path = tree / 'src/data/heal_locations.json'
    heals = json.loads(path.read_text())
    home = map_id('NewBarkTown_PlayersHouse_1F')
    heals['heal_locations'].append(dict(id='HEAL_LOCATION_JOHTO_NEW_BARK_TOWN', map=home, x=6, y=8,
                                        respawn_map=home, respawn_npc='LOCALID_JOHTO_NEW_BARK_MOM', respawn_x=6, respawn_y=8))
    x, y = CENTER_RESPAWN
    for town in ('CherrygroveCity', 'VioletCity'):
        heals['heal_locations'].append(dict(id='HEAL_LOCATION_JOHTO_' + constant(town), map=map_id(town + '_PokemonCenter_1F'),
                                            x=x, y=y, respawn_map=map_id(town + '_PokemonCenter_1F'),
                                            respawn_npc='1', respawn_x=x, respawn_y=y))
    write_json(path, heals)
    report['limitations'] = [
        'Native Emerald art fitted to the donor collision footprints and entrances.',
        'Story characters use native GBA overworld and battle graphics.',
        'Cut trees are omitted until functional field-action scripts are ported.',
        'Pokemon Center donor B1F rooms use the requested GBA 2F names.',
        'DS fishing slots are projected from 5/5/5 to Emerald 2/3/5; evening uses day slots.',
    ]
    report['generated_maps_sha256'] = hashlib.sha256((tree / 'johto-conversion-maps.json').read_bytes()).hexdigest()
    write_json(tree / 'johto-conversion-budget.json', report)
    return report
