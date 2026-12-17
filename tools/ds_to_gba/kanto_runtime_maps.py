"""Install the reviewed Kanto mainland in an M4 staging tree only.

Source geometry is never path-carved. Closed-scope portals are sealed, ordinary
scripts are neutral, and the final blocks (not donor blocks) are audited. All
General banks begin with the same immutable source-cell prefix for map seams.
"""
from collections import defaultdict
from dataclasses import replace
import json
import re
from struct import iter_unpack, pack

from . import kanto_story, pilot
from .frlg_adapter import FireRedSource
from .frlg_runtime import BehaviorTranslator, animation_plan, pack_animated_pair, write_animation_callback
from .johto import constant
from .johto_art import write_bank
from .kanto_geometry import Footprint, validate_footprints
from .kanto_lobbies import lobby
from .tilesets import BLANK_TILE, Metatile, TileRef, read_native_sheet

FLY = ('PalletTown', 'ViridianCity', 'PewterCity', 'CeruleanCity', 'VermilionCity',
       'LavenderTown', 'CeladonCity', 'FuchsiaCity', 'SaffronCity', 'CinnabarIsland', 'Route4', 'Route10')
ROOMS = ('SaffronCity_MagnetTrainStation_1F', 'SaffronCity_MagnetTrainStation_Platform',
         'VermilionCity_HarborGate', 'LavenderTown_RadioTower_1F')
BOULDER = 'OBJ_EVENT_GFX_PUSHABLE_BOULDER'
SEAFOAM = 'MAP_SEAFOAM_ISLANDS_'
SEAFOAM_SLOTS = {'1F': 2, 'B1F': 2, 'B2F': 2, 'B3F': 6, 'B4F': 2}
SEAFOAM_INIT = 'FLAG_HORIZON_KANTO_SEAFOAM_INITIALIZED'


def boulder_flag(floor, slot):
    return f'FLAG_HIDE_SEAFOAM_{floor}_BOULDER_{slot}'


def allocate_seafoam_flags(tree):
    path = tree / 'include/constants/flags.h'
    flags = [SEAFOAM_INIT] + [boulder_flag(floor, slot)
                              for floor, count in SEAFOAM_SLOTS.items()
                              for slot in range(1, count + 1)]
    body = path.read_text()
    for value, flag in enumerate(flags, 0x4C0):
        slot = f'0x{value:X}'
        # Replace the unused allocation and any expansion alias still at zero.
        body, count = re.subn(rf'^#define FLAG_UNUSED_{slot}\s+{slot}[^\n]*$',
                              f'#define {flag} {slot}', body, flags=re.M)
        if count != 1:
            raise ValueError(f'Seafoam flag slot is occupied: {slot}')
        body = re.sub(rf'^#define {flag}[ \t]+0[ \t]*\n', '', body, flags=re.M)
    path.write_text(body)


def seafoam_transition(floor, label, calm_layout):
    body = f'{label}_Seafoam:\n\tcall_if_unset {SEAFOAM_INIT}, HorizonKanto_InitSeafoam\n'
    if calm_layout:
        for slot in (1, 2):
            body += f'\tgoto_if_set {boulder_flag(floor, slot)}, {label}_SeafoamDone\n'
        body += f'\tsetmaplayoutindex {calm_layout}\n{label}_SeafoamDone:\n'
    return body + '\tend\n'


def read(path):
    return json.loads(path.read_text())


def words(path, blocks):
    path.write_bytes(pack(f'<{len(blocks)}H', *blocks))


def stamp_ship(source, layout):
    """Native 128x64 FireRed ship sprite as two-layer metatiles, no OAM proxy.

    Its opaque footprint is solid. The aft entry cell and gangway are separately
    passable and retain native deck art/elevation. No departure object/scripts.
    """
    sprite = read_native_sheet((source.tree / 'graphics/object_events/pics/misc/ss_anne.png').read_bytes())
    # The original 128x64 OAM assembly starts half a metatile across. Pad one
    # transparent 8px column on each side to preserve that native pixel origin.
    pixels = tuple(BLANK_TILE if x in (0, 17) else sprite[y * 16 + x - 1]
                   for y in range(8) for x in range(18))
    palette = tuple(tuple(map(int, row.split())) for row in
                    (source.tree / 'graphics/object_events/palettes/ss_anne.pal').read_text().splitlines()[3:])
    bank = layout.secondary
    # An unused palette key is only a source reference; packing assigns hardware slots.
    palette_id = 11  # unused by every approved VermilionCity-pair map/border
    first_tile = len(bank.pixels) + 640
    cells, blocks, footprints = list(bank.metatiles), list(layout.blocks), []
    # Native FireRed projection: full sprite at (28.5,14), dock at x32/33.
    for y in range(4):
        for x in range(9):
            refs = tuple(TileRef(first_tile + (y * 2 + dy) * 18 + x * 2 + dx, palette_id)
                         for dy, dx in ((0, 0), (0, 1), (1, 0), (1, 1)))
            if not any(any(pixels[r.tile - first_tile]) for r in refs):
                continue
            px, py = 28 + x, 14 + y
            base = layout.metatile(blocks[py * layout.width + px] & 1023)
            number = 640 + len(cells)
            cells.append(Metatile(base.tiles[:4] + refs, 0, 1, 0))
            door = (px, py) in ((32, 14), (33, 14))
            if door:
                # The aft boarding ramp uses intact native pier decking. It
                # replaces hull pixels as well as collision, so no glass/roof
                # is falsely declared a passable gangway.
                deck = layout.metatile(layout.blocks[10 * layout.width + 32] & 1023)
                cells[-1] = replace(deck, behavior=0x60, encounter_type=0)
            blocks[py * layout.width + px] = (0x3000 if door else 0x3400) | number
            footprints.append(Footprint('gangway' if door else 'ship_hull', ((px, py),),
                                        'LAYOUT_SSANNE_EXTERIOR', (number,)))
    # Open the right-hand rail at the last pier course into a two-wide ramp.
    n = 640 + len(cells)
    cells.append(replace(layout.metatile(layout.blocks[10 * layout.width + 32] & 1023), behavior=0, encounter_type=0))
    blocks[13 * layout.width + 33] = 0x3000 | n
    footprints.append(Footprint('gangway', ((33, 13),), 'LAYOUT_SSANNE_EXTERIOR', (n,)))
    bank = replace(bank, pixels=bank.pixels + pixels, palettes=bank.palettes | {palette_id: palette},
                   metatiles=tuple(cells))
    return replace(layout, secondary=bank, blocks=tuple(blocks)), footprints


def pallet(source):
    """Keep the Horizon house and restore the mainland shoreline."""
    layout = source.runtime_layout('LAYOUT_PALLET_TOWN')
    b = list(layout.blocks)
    for y in range(10, 15):
        for x in range(4, 11):
            b[y * 24 + x] = 0x3296
    for dy in range(5):
        for dx in range(5):
            b[(10 + dy) * 24 + 5 + dx] = b[(3 + dy) * 24 + 5 + dx]
    b = [block | 0x400 if block & 1023 in (0x281, 0x282, 0x283, 0x2A8, 0x2A9, 0x2BD, 0x2B5) else block for block in b]
    return replace(layout, blocks=tuple(b))


def volcanic_cinnabar(layout):
    """Native General cliff courses replace the archived lab/mansion/gym plot.

    The Center, Mart, beach and north/south ocean connections remain intact.
    A declared rock footprint is solid after every portal edit and pack.
    """
    # Explicit native rock assembly, built from the pinned General cliff art.
    courses = (
        "   JBBBBBBBBBBBBBK",
        "  ADDDDDDDDDDDDDEC",
        " ADDDDDDDDDDDDDEC ",
        "ADDDDDDDDDDDDDDEC ",
        "ADDDDDDDDDDDDDDEC ",
        "ADDDDDDDDDDDDDDEC ",
        "ADDDDDDDDDDDDEFC  ",
        "ADDDDEC          ",
        "ADDDDEC          ",
        "ADDDDEC          ",
        "GHHHHHI          ",
    )
    cells = {'J': 0x068, 'B': 0x069, 'K': 0x06A, 'A': 0x070, 'C': 0x07A, 'D': 0x071,
             'E': 0x072, 'F': 0x079, 'G': 0x078, 'H': 0x079, 'I': 0x07A}
    b, footprints = list(layout.blocks), []
    for y in range(7):
        for x in range(5, 23):
            b[y * layout.width + x] = 0x3001
    for y, course in enumerate(courses):
        for dx, token in enumerate(course):
            if token == ' ':
                continue
            x = dx + 5
            n = cells[token]
            b[y * layout.width + x] = 0x3400 | n
            footprints.append(Footprint('prop', ((x, y),), 'LAYOUT_CINNABAR_ISLAND', (n,)))
    return replace(layout, blocks=tuple(b)), footprints


def neutral_scripts(path, metadata, *, center=None, visit=None, elevator=None, calm_layout=None):
    """Retain exported symbol identities while dropping obsolete quest bytecode."""
    old = path.read_text() if path.exists() else ''
    label = metadata['name'] + '_MapScripts'
    labels = re.findall(r'^(\w+)::?', old, re.M)
    text_labels = set(re.findall(r'^(\w+)::?\s*\n\s*\.string', old, re.M))
    hooks = '\tmap_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume\n' if 'PokemonCenter' in metadata['name'] else ''
    if center or visit:
        hooks += f'\tmap_script MAP_SCRIPT_ON_TRANSITION, {label}_Enter\n'
    seafoam = metadata['id'].startswith(SEAFOAM)
    if seafoam:
        hooks += f'\tmap_script MAP_SCRIPT_ON_TRANSITION, {label}_Seafoam\n'
    body = f'{label}::\n{hooks}\t.byte 0\n'
    if seafoam:
        body += seafoam_transition(metadata['id'].removeprefix(SEAFOAM), label, calm_layout)
    if center or visit:
        body += f'{label}_Enter:\n'
        if center:
            body += f'\tsetrespawn {center}\n'
        if visit:
            body += f'\tsetflag {visit}\n'
        body += '\tend\n'
    for name in labels:
        if name != label:
            body += f'{name}::\n'
            body += '\t.string "KANTO services are open.$"\n' if name in text_labels else '\tend\n'
    if elevator:
        if 'SilphCo' in metadata['name']:
            menu = '\tsetvar VAR_0x8004, SCROLL_MULTI_SILPHCO_FLOORS\n\tspecial ShowScrollableMultichoice\n'
        else:
            option = 'MULTI_ROCKET_HIDEOUT_ELEVATOR' if 'RocketHideout' in metadata['name'] else 'MULTI_DEPT_STORE_ELEVATOR'
            menu = f'\tmultichoice 0, 0, {option}, FALSE\n'
        key_check = ('\tsetvar VAR_0x8004, HORIZON_KANTO_LIFT_KEY\n'
                     '\tspecialvar VAR_RESULT, HorizonKanto_GetStoryFlag\n'
                     '\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_BorderRefusal\n'
                     if 'RocketHideout' in metadata['name'] else '')
        body += f'''{label}_Choose::
\tlock
{key_check}{menu}\tswitch VAR_RESULT
'''
        for choice, floor in enumerate(elevator):
            body += f'\tcase {choice}, {label}_Floor{choice}\n'
        body += '\trelease\n\tend\n'
        for choice, floor in enumerate(elevator):
            exit = next(w for w in floor['warp_events'] if w['dest_map'] == metadata['id'])
            body += f'''{label}_Floor{choice}:
\tsetdynamicwarp {floor['id']}, 255, {exit['x']}, {exit['y']}
\trelease
\tend
'''
        for bg in metadata['bg_events']:
            bg['script'] = label + '_Choose'
    path.write_text(body)


def validate_graph(maps, external):
    """Check destinations and reverse-map reachability, including multi-tile doors.

    FireRed three-wide doors intentionally converge on one return warp. Requiring
    index equality would reject those native apertures; reverse map membership is
    required, with explicit exceptions for drop holes and dynamic elevators.
    """
    by_id = {m['id']: m for m in maps} | external
    for m in maps:
        for w in m['warp_events']:
            if w['dest_map'] == 'MAP_DYNAMIC':
                if 'Elevator' not in m['name']:
                    raise ValueError('Dynamic warp outside an elevator')
                continue
            dest = by_id.get(w['dest_map'])
            if dest is None:
                raise ValueError(f"{m['name']}: excluded destination {w}")
            index = int(w['dest_warp_id'])
            if not 0 <= index < len(dest['warp_events']):
                raise ValueError(f"{m['name']}: dangling warp index {w}")
            if 'Elevator' not in dest['name'] and not any(r['dest_map'] == m['id'] for r in dest['warp_events']):
                # Seafoam's source holes drop a floor; ladders make the route
                # navigable without pretending a falling hole is reversible.
                if not m['name'].startswith('SeafoamIslands_'):
                    raise ValueError(f"{m['name']}: missing reciprocal map {dest['name']}")
        for c in m.get('connections') or []:
            if c['map'] not in by_id:
                raise ValueError(f"{m['name']}: excluded connection {c}")


def convert(tree, donor, ledger):
    sections_path = tree / 'src/data/region_map/region_map_sections.json'
    sections = read(sections_path)
    next(s for s in sections['map_sections'] if s['id'] == 'MAPSEC_S_S_ANNE')['name'] = 'S.S. AQUA'
    pilot.write_json(sections_path, sections)
    source = FireRedSource(donor)
    translator = BehaviorTranslator((donor / 'include/constants/metatile_behaviors.h').read_text(),
                                    (tree / 'include/constants/metatile_behaviors.h').read_text())
    groups_path = tree / 'data/maps/map_groups.json'
    groups = read(groups_path)
    tool = tree / 'tools/mapjson/mapjson.cpp'
    active_names = [groups[groups['group_order'][int(r['base_hex'], 16) >> 8]][int(r['base_hex'], 16) & 255]
                    for r in ledger['maps'] if r['disposition'] in ('import', 'retain_m3')]
    active_names += ['Kanto_' + name for i, name in enumerate(ROOMS) if i != 1]
    active_names.append('Kanto_Route28_Link')
    condition = 'region != "REGION_HOENN"' + ''.join(' && map_name != "' + n + '"' for n in active_names)
    text = tool.read_text().replace('region != "REGION_HOENN"', condition)
    # mapjson keeps group numbers but normally compacts valid maps *inside* a
    # group. Archived identities must remain NULL holes, never shift Kanto IDs.
    text = text.replace('valid_maps.push_back(map_name_str);\n            }',
                        'valid_maps.push_back(map_name_str);\n            } else {\n                valid_maps.push_back("NULL");\n            }')
    # Keep identical generated IDs/headers at their old timestamps during an
    # incremental M4 build; map edits must not rebuild every unrelated C unit.
    text = text.replace('void write_text_file(string filepath, string text) {',
        '''void write_text_file(string filepath, string text) {
    ifstream previous(filepath, std::ifstream::binary);
    if (previous.is_open()) {
        ostringstream contents;
        contents << previous.rdbuf();
        if (contents.str() == text)
            return;
    }''')
    tool.write_text(text)
    layouts_path = tree / 'data/layouts/layouts.json'
    layouts = read(layouts_path)
    by_layout = {e['id']: e for e in layouts['layouts']}
    all_maps = {}
    for group in groups['group_order']:
        for name in groups[group]:
            m = read(tree / 'data/maps' / name / 'map.json')
            all_maps[m['id']] = m
    native_gfx = set(re.findall(r'\[(OBJ_EVENT_GFX_\w+)\]',
        (tree / 'src/data/object_events/object_event_graphics_info_pointers.h').read_text().split('#if IS_FRLG')[0]))
    adapters = dict(NURSE_FRLG='NURSE', CLERK='MART_EMPLOYEE', FISHER='FISHERMAN', SCIENTIST='SCIENTIST_1',
                    OLD_MAN_1='OLD_MAN', OLD_MAN_2='OLD_MAN', OLD_WOMAN_FRLG='OLD_WOMAN',
                    BOY='BOY_1', MAN='MAN_1', BALDING_MAN='MAN_2',
                    BEAUTY_FRLG='BEAUTY', BLACK_BELT_FRLG='BLACK_BELT', BUG_CATCHER_FRLG='BUG_CATCHER',
                    CAMPER_FRLG='CAMPER', FAT_MAN_FRLG='FAT_MAN', GENTLEMAN_FRLG='GENTLEMAN',
                    HIKER_FRLG='HIKER', LASS_FRLG='GIRL_1', LITTLE_BOY_FRLG='LITTLE_BOY',
                    LITTLE_GIRL_FRLG='LITTLE_GIRL', POKE_MANIAC_FRLG='POKE_MANIAC',
                    SAILOR_FRLG='SAILOR', WOMAN_1_FRLG='WOMAN_1', WOMAN_2_FRLG='WOMAN_2', WOMAN_3_FRLG='WOMAN_3',
                    YOUNGSTER_FRLG='BOY_1', CABLE_CLUB_RECEPTIONIST='LINK_RECEPTIONIST',
                    BILL='MAN_1', MR_FUJI='OLD_MAN', CAPTAIN='SAILOR', CHEF='MAN_1', GBA_KID='BOY_1',
                    MG_DELIVERYMAN='MART_EMPLOYEE', GYM_GUY='MAN_1', CRUSH_GIRL='GIRL_1',
                    POLICEMAN='MAN_1', ROCKER='MAN_1', COOLTRAINER_M='MAN_1', COOLTRAINER_F='WOMAN_1',
                    WORKER_M='MAN_1', WORKER_F='WOMAN_1')
    allocate_seafoam_flags(tree)
    records, by_pair, excluded, stamps = {}, defaultdict(list), [], {}
    boulders = {}
    id_by_name = {r['name']: all_maps_id(tree, groups, int(r['base_hex'], 16)) for r in ledger['maps']}
    # Only M5 stages this overlay. Keep restored objects out of the placement
    # passes until all released local IDs (including living-world actors) exist.
    m5 = (tree / 'include/horizon_gba_m5.h').is_file()
    cut_trees = defaultdict(list)
    active = {id_by_name[r['name']] for r in ledger['maps'] if r['disposition'] in ('import', 'retain_m3')}
    aliases = {id_by_name[r['name']]: all_maps_id(tree, groups, int(r['runtime_hex'], 16))
               for r in ledger['maps'] if r['disposition'] == 'shared'}
    active |= set(aliases.values())
    active |= {'MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F', 'MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F'}
    for row in ledger['maps']:
        if row['disposition'] not in ('import', 'retain_m3'):
            continue
        m = all_maps[id_by_name[row['name']]]
        layout = pallet(source) if row['name'] == 'PalletTown' else source.runtime_layout(row['layout'])
        # The upstream Lavender header names the 1F layout even though its
        # source geometry and every other upstairs header use the 2F layout.
        if '_PokemonCenter_' in row['name']:
            m['layout'] = row['layout'] + '_FRLG'
        stamps[m['id']] = []
        if row['name'] == 'CinnabarIsland':
            layout, stamps[m['id']] = volcanic_cinnabar(layout)
        if row['name'] == 'SSAnne_Exterior':
            layout, stamps[m['id']] = stamp_ship(source, layout)
            # Both native corridor exits land on the boarding ramp, not glass.
            for w in m['warp_events']:
                if (w['x'], w['y']) == (33, 15):
                    w['y'] = 14
        records[m['id']] = dict(row=row, map=m, layout=layout, source_warps=list(m['warp_events']))
        by_pair[row['primary'], row['secondary']].append(m['id'])
        if m['id'] in (SEAFOAM + 'B3F', SEAFOAM + 'B4F'):
            calm = row['layout'] + '_CURRENT_STOPPED'
            records[m['id']]['calm'] = calm, source.runtime_layout(calm)
        m['requires_flash'] = False
        m.pop('connections_no_include', None)
        m['coord_events'] = []
        # Keep service staff and ordinary civilians, remove trainer/quest obstacles.
        original_objects, original_bgs = m['object_events'], m['bg_events']
        people = []
        for original in original_objects:
            obj = dict(original)
            if obj.get('type') == 'clone' or 'CeruleanCaveGuard' in obj.get('script', ''):
                continue
            gfx = obj['graphics_id']
            if gfx in (BOULDER, BOULDER + '_FRLG'):
                # Emerald already reads the receiving map's hide flag from
                # trainer_type when the push animation reaches a hole. The
                # final rocks in the streams are permanent current blockers.
                if obj['script'] != '0x0':
                    obj['script'] = 'EventScript_StrengthBoulder'
                people.append(obj)
                continue
            short = gfx.removeprefix('OBJ_EVENT_GFX_')
            if m5 and gfx in ('OBJ_EVENT_GFX_CUTTABLE_TREE_FRLG', 'OBJ_EVENT_GFX_CUTTABLE_TREE'):
                if m['id'] != 'MAP_VERMILION_CITY':  # Authored approach tree owns FLAG_TEMP_9.
                    obj.update(graphics_id='OBJ_EVENT_GFX_CUTTABLE_TREE', script='EventScript_CutTree',
                               elevation=3, movement_type='MOVEMENT_TYPE_FACE_DOWN',
                               movement_range_x=0, movement_range_y=0)
                    cut_trees[m['name']].append(obj)
                continue
            if gfx == 'OBJ_EVENT_GFX_BREAKABLE_ROCK_FRLG':
                obj.update(graphics_id='OBJ_EVENT_GFX_BREAKABLE_ROCK', script='EventScript_RockSmash')
                people.append(obj)
                continue
            if gfx not in native_gfx and short not in adapters:
                continue  # campaign leaders, legendaries and unavailable FRLG props
            obj['graphics_id'] = 'OBJ_EVENT_GFX_' + adapters.get(short, short)
            if obj['graphics_id'] not in native_gfx:
                # Ordinary citizens use the native Emerald adult/child family.
                obj['graphics_id'] = 'OBJ_EVENT_GFX_GIRL_1' if any(n in short for n in ('GIRL', 'LASS', 'WOMAN', 'BEAUTY')) else 'OBJ_EVENT_GFX_MAN_1'
            if any(v in gfx for v in ('ROCKET', 'SNORLAX', 'SS_ANNE', 'ITEM_BALL', 'FOSSIL', 'CUTTABLE', 'BOULDER', 'ROCK_SMASH', 'VAR_')):
                continue
            if obj.get('trainer_type', 'TRAINER_TYPE_NONE') != 'TRAINER_TYPE_NONE':
                continue
            facing = obj.get('movement_type')
            if not m5 or facing not in ('MOVEMENT_TYPE_FACE_UP', 'MOVEMENT_TYPE_FACE_DOWN',
                                        'MOVEMENT_TYPE_FACE_LEFT', 'MOVEMENT_TYPE_FACE_RIGHT'):
                facing = 'MOVEMENT_TYPE_FACE_DOWN'
            obj.update(script='HorizonKanto_Neutral', flag='0', movement_type=facing,
                       movement_range_x=0, movement_range_y=0)
            if 'NURSE' in gfx:
                obj['script'] = 'HorizonKanto_Nurse'
            elif 'MART_EMPLOYEE' in obj['graphics_id'] and any(n in m['name'] for n in ('_Mart', 'DepartmentStore')):
                obj['script'] = 'HorizonKanto_Mart'
            if row['name'] != 'CinnabarIsland' or not layout.blocks[obj['y'] * layout.width + obj['x']] & 0xC00:
                people.append(obj)
        rocks = [o for o in people if o['graphics_id'] in (BOULDER, BOULDER + '_FRLG')]
        if row['disposition'] == 'import':
            source_map = read(donor / 'data/maps' / row['name'] / 'map.json')
            expected = [(o['x'], o['y'], o['flag'], o['trainer_type']) for o in source_map['object_events']
                        if o.get('graphics_id') == BOULDER]
            if [(o['x'], o['y'], o['flag'], o['trainer_type']) for o in rocks] != expected:
                raise ValueError(f"Imported boulders differ from the pinned map: {row['name']}")
        if rocks:
            boulders[m['id']] = rocks
        m['object_events'] = people
        m['bg_events'] = [dict(e, script='HorizonKanto_Neutral') for e in m['bg_events'] if e['type'] == 'sign']
        if row['disposition'] == 'retain_m3':
            m['object_events'], m['bg_events'] = original_objects, original_bgs
        m['connections'] = [dict(c, map=aliases.get(c['map'], c['map'])) for c in m.get('connections') or []
                            if aliases.get(c['map'], c['map']) in active] or None
    # Restore the original north and south connections.
    p = records['MAP_PALLET_TOWN']['map']
    p['connections'] = read(donor / 'data/maps/PalletTown/map.json')['connections']
    # Keep the append-only 0x4F allocations and author each active room
    # with full native Emerald assemblies and its own collision contract.
    if len(groups['group_order']) != 79:
        raise ValueError('Kanto HGSS group must append at 0x4F')
    group = 'gMapGroup_KantoHgss'
    groups['group_order'].append(group)
    groups[group] = []
    rooms, room_doors = [], {}
    for index, name in enumerate(ROOMS):
        m = read(tree / 'data/maps/Johto_GoldenrodCity_MagnetTrainStation/map.json')
        template, width, height, blocks, border, doors = lobby(tree, 0 if index == 1 else index)
        room_doors[index] = doors
        entry = dict(by_layout[template], id='LAYOUT_KANTO_' + constant(name), name='Kanto_' + name + '_Layout',
                     width=width, height=height,
                     blockdata_filepath=f'data/layouts/Kanto_{name}/map.bin',
                     border_filepath=f'data/layouts/Kanto_{name}/border.bin')
        directory = tree / 'data/layouts' / ('Kanto_' + name)
        directory.mkdir(parents=True, exist_ok=True)
        words(tree / entry['blockdata_filepath'], blocks)
        words(tree / entry['border_filepath'], border)
        layouts['layouts'].append(entry)
        by_layout[entry['id']] = entry
        m['layout'] = entry['id']
        m.update(id='MAP_KANTO_' + constant(name), name='Kanto_' + name, region='REGION_KANTO',
                 region_map_section='MAPSEC_SAFFRON_CITY' if index < 2 else 'MAPSEC_VERMILION_CITY' if index == 2 else 'MAPSEC_LAVENDER_TOWN',
                 connections=None, warp_events=[], coord_events=[], bg_events=[], object_events=[])
        directory = tree / 'data/maps' / m['name']
        directory.mkdir(parents=True, exist_ok=True)
        groups[group].append(m['name'])
        rooms.append(m)
        if index != 1:
            active.add(m['id'])
        all_maps[m['id']] = m
        pilot.append(tree / 'data/event_scripts.s', f'\t.include "data/maps/{m["name"]}/scripts.inc"')
    # The radio lobby replaces the existing tower aperture. A native Saffron
    # frontage at the northwest house gains the station entrance.
    radio, station, harbor = rooms[3], rooms[0], rooms[2]
    lavender = records['MAP_LAVENDER_TOWN']['map']
    old_tower = next(w for w in lavender['warp_events'] if w['dest_map'] == 'MAP_POKEMON_TOWER_1F')
    old_tower.update(dest_map=radio['id'], dest_warp_id='0')
    radio['warp_events'] = [dict(x=x, y=y, elevation=3, dest_map=lavender['id'],
                                 dest_warp_id=str(lavender['warp_events'].index(old_tower)))
                            for x, y in room_doors[3]]
    saffron = records['MAP_SAFFRON_CITY']['map']
    # Duplicate the donor's full northwest facade with source cell provenance.
    rec = records[saffron['id']]
    b = list(rec['layout'].blocks)
    # A new door in the westmost house's existing native door course.
    sx, sy = 18, 14
    door_source = next(w for w in saffron['warp_events'] if w['dest_map'] == 'MAP_SAFFRON_CITY_COPYCATS_HOUSE_1F')
    b[sy * rec['layout'].width + sx] = b[door_source['y'] * rec['layout'].width + door_source['x']]
    rec['layout'] = replace(rec['layout'], blocks=tuple(b))
    saffron['warp_events'].append(dict(x=sx, y=sy, elevation=0, dest_map=station['id'], dest_warp_id='0'))
    station['warp_events'] = [dict(x=x, y=y, elevation=3, dest_map=saffron['id'],
                                   dest_warp_id=str(len(saffron['warp_events']) - 1))
                              for x, y in room_doors[0]]
    # Harbor gate connects to the native ship pier. No Sevii menu or departure.
    ship = records['MAP_SSANNE_EXTERIOR']['map']
    city = records['MAP_VERMILION_CITY']['map']
    city_entries = [w for w in city['warp_events'] if w['dest_map'] == ship['id']]
    for w in city_entries:
        w.update(dest_map=harbor['id'], dest_warp_id='0')
    for i in (0, 2, 1, 3):
        x, y = room_doors[2][i]
        dest, warp = (city['id'], city['warp_events'].index(city_entries[0])) if i < 2 else (ship['id'], 0)
        harbor['warp_events'].append(dict(x=x, y=y, elevation=3, dest_map=dest, dest_warp_id=str(warp)))
    for w in ship['warp_events']:
        if w['dest_map'] == city['id']:
            w.update(dest_map=harbor['id'], dest_warp_id='1')
    from .m3 import object_event
    ship.update(map_type='MAP_TYPE_ROUTE', weather='WEATHER_SUNNY', region_map_section='MAPSEC_S_S_ANNE')
    ship['object_events'].append(object_event(32, 9, 'SAILOR', 'HorizonM3_Pier'))
    p['object_events'] = [o for o in p['object_events'] if o['script'] != 'HorizonM3_Pier']
    # Capture all changed warps before remapping indices. Native multi-tile
    # exits keep their source landing, while closed-scope indices are removed.
    indices, portal_repairs = {}, []
    for key, rec in records.items():
        m, layout = rec['map'], rec['layout']
        b = list(layout.blocks)
        # FireRed stores auxiliary arrival warps on door frames/rails/roofs.
        # Never make that art walkable. Nearby companions share the real door;
        # distinct rear entrances receive intact native door art instead.
        for i, w in enumerate(m['warp_events']):
            destination = aliases.get(w['dest_map'], w['dest_map'])
            if destination not in active and destination != 'MAP_DYNAMIC':
                continue
            at = w['y'] * layout.width + w['x']
            cell = layout.metatile(b[at] & 1023)
            if not b[at] & 0xC00 or cell.behavior != 0:
                continue
            candidates = [q for q in m['warp_events'] if q is not w
                          and aliases.get(q['dest_map'], q['dest_map']) == destination
                          and 0x60 <= layout.metatile(b[q['y'] * layout.width + q['x']] & 1023).behavior <= 0x6F]
            if not candidates:
                raise ValueError(f"Blocked native portal has no reviewed door: {m['name']}: {w}")
            canonical = min(candidates, key=lambda q: (abs(q['x'] - w['x']) + abs(q['y'] - w['y']), q['y'], q['x']))
            before = w['x'], w['y']
            if abs(canonical['x'] - w['x']) + abs(canonical['y'] - w['y']) <= 2:
                w.update(x=canonical['x'], y=canonical['y'], elevation=canonical['elevation'])
                portal_repairs.append(dict(map=m['id'], index=i, kind='native_companion',
                                           source=before, landing=(w['x'], w['y'])))
            else:
                number = 640 + len(layout.secondary.metatiles)
                door = layout.metatile(b[canonical['y'] * layout.width + canonical['x']] & 1023)
                bank = replace(layout.secondary, metatiles=layout.secondary.metatiles +
                               (replace(door, behavior=0x60, encounter_type=0),))
                for other in by_pair[rec['row']['primary'], rec['row']['secondary']]:
                    records[other]['layout'] = replace(records[other]['layout'], secondary=bank)
                layout = replace(layout, secondary=bank)
                b[at] = 0x3000 | number
                w['elevation'] = 0
                portal_repairs.append(dict(map=m['id'], index=i, kind='native_rear_door', source=before,
                                           donor_cell=b[canonical['y'] * layout.width + canonical['x']] & 1023))
        kept = []
        for i, w in enumerate(m['warp_events']):
            w['dest_map'] = aliases.get(w['dest_map'], w['dest_map'])
            if w['dest_map'] in active or w['dest_map'] == 'MAP_DYNAMIC':
                indices[key, i] = len(kept)
                kept.append(w)
                # All native entry/exit anchors must remain passable.
                at = w['y'] * layout.width + w['x']
                b[at] &= ~0xC00
            else:
                excluded.append(dict(map=m['name'], index=i, destination=w['dest_map']))
                at = w['y'] * layout.width + w['x']
                b[at] |= 0x400
        m['warp_events'] = kept
        if rec['row']['disposition'] == 'import':
            portals = {(w['x'], w['y']) for w in kept}
            # Era-specific guards cannot remain as physical door blockers after
            # their quest scripts are neutralized. Keep service staff elsewhere.
            fronts = {(w['x'], w['y'] + 1) for w in kept
                      if layout.metatile(b[w['y'] * layout.width + w['x']] & 1023).behavior == 0x69}
            m['object_events'] = [o for o in m['object_events'] if (o['x'], o['y']) not in portals | fronts or o['graphics_id'] in (BOULDER, BOULDER + '_FRLG')]
        rec['layout'] = replace(layout, blocks=tuple(b))
    for m in [r['map'] for r in records.values()] + rooms:
        for w in m['warp_events']:
            pair = w['dest_map'], int(w['dest_warp_id']) if w['dest_warp_id'].isdigit() else -1
            if pair[0] in records:
                if pair not in indices:
                    raise ValueError(f'Active portal returns to excluded warp: {m["name"]}: {w}')
                w['dest_warp_id'] = str(indices[pair])
    # Elevator exits default to 1F; selecting a floor explicitly updates only
    # the dynamic return warp. The normal door transition populates it on entry.
    for rec in records.values():
        m = rec['map']
        if 'Elevator' in m['name']:
            m['connections'] = None
    # The HGSS Indigo layout has its own immutable Johto banks. A Kanto
    # connection cannot copy those metatile IDs into a FireRed bank. Use a
    # reciprocal native path portal at the north approach instead.
    rec = records['MAP_ROUTE23']
    m, layout = rec['map'], rec['layout']
    m['connections'] = [c for c in m['connections'] or [] if c['map'] != 'MAP_JOHTO_INDIGO_PLATEAU'] or None
    candidates = [(i % layout.width, i // layout.width) for i, b in enumerate(layout.blocks)
                  if i // layout.width < 3 and not b & 0xC00 and b >> 12 == 3]
    x, y = min(candidates, key=lambda p: (abs(p[0] - 8) + abs(p[1] - 1), p))
    b = list(layout.blocks)
    base = layout.metatile(b[y * layout.width + x] & 1023)
    number = 640 + len(layout.secondary.metatiles)
    bank = replace(layout.secondary, metatiles=layout.secondary.metatiles + (replace(base, behavior=0x67, encounter_type=0),))
    b[y * layout.width + x] = 0x3000 | number
    rec['layout'] = replace(layout, secondary=bank, blocks=tuple(b))
    m['warp_events'].append(dict(x=x, y=y, elevation=0, dest_map='MAP_JOHTO_INDIGO_PLATEAU', dest_warp_id='0'))
    # Compile every General pair using an identical prefix. This includes
    # palette-6 cells relocated into a fixed secondary prefix on every bank.
    numbers = {}
    mutable_doors = {}
    for pair, keys in by_pair.items():
        numbers[pair] = set()
        for key in keys:
            rec = records[key]
            numbers[pair].update(b & 1023 for b in rec['layout'].blocks)
            numbers[pair].update(b & 1023 for b in source.words(source.layouts[rec['row']['layout']]['border_filepath']))
            if 'calm' in rec:
                calm_id, calm = rec['calm']
                numbers[pair].update(b & 1023 for b in calm.blocks)
                numbers[pair].update(b & 1023 for b in source.words(source.layouts[calm_id]['border_filepath']))
    prefix = sorted({n for (p, _), ns in numbers.items() if p == 'gTileset_General' for n in ns if n < 640})
    budgets, primary_files = {}, None
    callbacks = {}
    for count, (pair, keys) in enumerate(sorted(by_pair.items())):
        primary, secondary = pair
        ns = (prefix + sorted(n for n in numbers[pair] if n >= 640)) if primary == 'gTileset_General' else sorted(numbers[pair])
        rec = records[keys[-1]]
        # Ship-added cells belong to this pair and must be available to every
        # layout using its pack, regardless of iteration order.
        pack_layout = next((records[k]['layout'] for k in keys if k == 'MAP_SSANNE_EXTERIOR'), rec['layout'])
        animations = animation_plan(*pair)
        output = pack_animated_pair(pack_layout, ns, animations, translator)
        callback = {}
        for is_secondary in (False, True):
            plan = tuple(a for a in animations if a.secondary == is_secondary)
            if plan:
                symbol = 'InitKantoGeneral' if not is_secondary else 'InitKanto' + secondary.removeprefix('gTileset_')
                if symbol not in callbacks:
                    callbacks[symbol] = write_animation_callback(tree, donor, plan, symbol, secondary=is_secondary)
                callback[is_secondary] = symbol
        for role, encoded, is_secondary in (('primary', output.primary, False), ('secondary', output.secondary, True)):
            kind = 'KantoGeneral' if role == 'primary' and primary == 'gTileset_General' else f'Kanto{count:02}'
            symbol = f'Johto{kind}{role.title()}'
            if role == 'primary' and primary == 'gTileset_General':
                if primary_files is not None and encoded.files != primary_files:
                    raise ValueError(f'Connected Kanto primary banks differ: {pair}: {[f for f in encoded.files if encoded.files[f] != primary_files[f]]}')
                primary_files = encoded.files
            if symbol not in budgets:
                write_bank(tree, role, kind, encoded, callback.get(is_secondary, 'NULL'))
                budgets[symbol] = encoded.budget
            if role == 'primary':
                primary_symbol = 'gTileset_' + symbol
            else:
                secondary_symbol = 'gTileset_' + symbol
        mapping = dict(zip(ns, output.cell_ids, strict=True))
        for key in keys:
            rec = records[key]
            m, layout = rec['map'], rec['layout']
            final = [(b & 0xFC00) | mapping[b & 1023] for b in layout.blocks]
            footprints = stamps[key]
            # Every declared solid donor block retains collision; all active
            # doors are checked against the final packed words after edits.
            for w in m['warp_events']:
                if any((w['x'], w['y']) in f.cells for f in footprints):
                    continue
                footprints.append(Footprint('door', ((w['x'], w['y']),), rec['row']['layout'],
                                            (layout.blocks[w['y'] * layout.width + w['x']] & 1023,)))
            validate_footprints(layout.width, layout.height, final, footprints)
            entry = by_layout[m['layout']]
            entry.update(width=layout.width, height=layout.height, layout_version='emerald',
                         primary_tileset=primary_symbol, secondary_tileset=secondary_symbol)
            words(tree / entry['blockdata_filepath'], final)
            border = source.words(source.layouts[rec['row']['layout']]['border_filepath'])
            words(tree / entry['border_filepath'], [(b & 0xFC00) | mapping[b & 1023] for b in border])
            rec['final_blocks'] = final
            doors = kanto_story.open_doors(source, records, mapping, key)
            if doors:
                mutable_doors[key] = doors
            if 'calm' in rec:
                calm_id, calm = rec['calm']
                calm_entry = by_layout[calm_id]
                calm_entry.update(layout_version='emerald', primary_tileset=primary_symbol,
                                  secondary_tileset=secondary_symbol)
                if (calm.width, calm.height) != (layout.width, layout.height):
                    raise ValueError(f'Current variant changes map dimensions: {key}')
                calm_blocks = [(b & 0xFC00) | mapping[b & 1023] for b in calm.blocks]
                validate_footprints(calm.width, calm.height, calm_blocks, footprints)
                words(tree / calm_entry['blockdata_filepath'], calm_blocks)
                calm_border = source.words(source.layouts[calm_id]['border_filepath'])
                words(tree / calm_entry['border_filepath'], [(b & 0xFC00) | mapping[b & 1023] for b in calm_border])
    # Append distinct mainland portals beside existing shared-border doors.
    # Existing M4.2 indices and their Johto return paths remain unchanged.
    shared = {key: all_maps[key] for key in aliases.values()}
    shared_blocks, portal_indices = {}, {}
    for rec in records.values():
        m = rec['map']
        for source_index, w in enumerate(m['warp_events']):
            target = w['dest_map']
            if target not in shared:
                continue
            dest = shared[target]
            original = int(w['dest_warp_id'])
            portal = m['id'], target, original
            if portal not in portal_indices:
                entry = by_layout[dest['layout']]
                if target not in shared_blocks:
                    shared_blocks[target] = [n for n, in iter_unpack('<H', (tree / entry['blockdata_filepath']).read_bytes())]
                b = shared_blocks[target]
                landing = dest['warp_events'][original]
                occupied = {(p['x'], p['y']) for p in dest['warp_events'] + dest['object_events']}
                x, y = landing['x'], landing['y']
                choices = [(x + dx, y + dy) for distance in range(1, 6)
                           for dx, dy in ((-distance, 0), (distance, 0), (0, -distance), (0, distance))]
                point = next(((a, c) for a, c in choices if 0 < a < entry['width'] - 1 and 0 < c < entry['height'] - 1
                              and (a, c) not in occupied and not b[c * entry['width'] + a] & 0xC00), None)
                if point is None:
                    raise ValueError('No distinct border landing: ' + target)
                a, c = point
                b[c * entry['width'] + a] = b[y * entry['width'] + x]
                portal_indices[portal] = len(dest['warp_events'])
                dest['warp_events'].append(dict(x=a, y=c, elevation=0, dest_map=m['id'], dest_warp_id=str(source_index)))
            w['dest_warp_id'] = str(portal_indices[portal])
    for target, b in shared_blocks.items():
        words(tree / by_layout[shared[target]['layout']]['blockdata_filepath'], b)
    heals_path = tree / 'src/data/heal_locations.json'
    heals = read(heals_path)
    fly_entries = []
    for index, town in enumerate(FLY):
        flag = 'FLAG_VISITED_KANTO_' + constant(town)
        flag_file = tree / 'include/constants/flags.h'
        pilot.append(flag_file, f'#define {flag} 0x{0x4B0 + index:X}')
        native_flag = 'FLAG_WORLD_MAP_' + (constant(town) if not town.startswith('Route') else town.upper() + '_POKEMON_CENTER_1F')
        flag_file.write_text(re.sub(r'(#define\s+' + native_flag + r'\s+)0\b',
                                    lambda match: match[1] + flag, flag_file.read_text()))
        rec = records[id_by_name[town]]
        m, layout = rec['map'], rec['layout']
        preferred = next(((w['x'], w['y'] + 1) for w in m['warp_events'] if 'POKEMON_CENTER_1F' in w['dest_map']), (6, 15))
        x, y = preferred
        if layout.blocks[y * layout.width + x] & 0xC00:
            raise ValueError('Blocked Fly landing: ' + town)
        heal = 'HEAL_LOCATION_FLY_KANTO_' + constant(town)
        heals['heal_locations'].append(dict(id=heal, map=m['id'], x=x, y=y))
        fly_entries.append(f"    X({m['region_map_section']}, {flag}, {m['id']}, {heal})")
    pilot.write_json(heals_path, heals)
    (tree / 'include/horizon_kanto_fly.h').write_text('#define HORIZON_KANTO_FLY_POINTS(X) \\\n' + ' \\\n'.join(fly_entries) + '\n')
    if m5:
        pilot.write_json(tree / 'm5-kanto-cut-trees.json', cut_trees)
    campaign = kanto_story.install(tree, source, records, rooms, by_layout, groups, layouts, all_maps)
    for rec in records.values():
        m = rec['map']
        center = None
        town = rec['row']['name'].split('_PokemonCenter')[0]
        visit = 'FLAG_VISITED_KANTO_' + constant(town) if town in FLY else None
        if '_PokemonCenter_1F' in rec['row']['name']:
            # Dedicated interior recovery positions, never FireRed's old flags.
            center = 'HEAL_LOCATION_KANTO_' + constant(town)
            nurse = next((o for o in m['object_events'] if 'NURSE' in o['graphics_id']), None)
            if nurse is None:
                raise ValueError('Center without nurse: ' + m['name'])
            heals['heal_locations'].append(dict(id=center, map=m['id'], x=nurse['x'], y=nurse['y'] + 2,
                                                respawn_map=m['id'], respawn_npc=str(m['object_events'].index(nurse) + 1),
                                                respawn_x=nurse['x'], respawn_y=nurse['y'] + 2))
        # Preserve M3 Pallet room scripts and starter interactions.
        if rec['row']['disposition'] != 'retain_m3':
            pilot.append(tree / 'data/event_scripts.s', f'\t.include "data/maps/{m["name"]}/scripts.inc"')
            elevator = None
            if m['name'] == 'CeladonCity_DepartmentStore_Elevator_Frlg':
                elevator = [records[id_by_name[f'CeladonCity_DepartmentStore_{n}F']]['map'] for n in range(5, 0, -1)]
            elif m['name'] == 'SilphCo_Elevator_Frlg':
                elevator = [records[id_by_name[f'SilphCo_{n}F']]['map'] for n in range(11, 0, -1)]
            elif m['name'] == 'RocketHideout_Elevator_Frlg':
                elevator = [records[id_by_name[f'RocketHideout_B{n}F']]['map'] for n in (1, 2, 4)]
            neutral_scripts(tree / 'data/maps' / m['name'] / 'scripts.inc', m, center=center, visit=visit,
                            elevator=elevator, calm_layout=rec.get('calm', (None,))[0])
            if m['id'] in mutable_doors:
                receipt, handler, changes = mutable_doors[m['id']]
                path = tree / 'data/maps' / m['name'] / 'scripts.inc'
                hook = f'HorizonKanto_{handler}OnLoad'
                body = path.read_text().replace(
                    '\t.byte 0', f'\tmap_script MAP_SCRIPT_ON_LOAD, {hook}\n\t.byte 0', 1)
                path.write_text(body + f"""
{hook}:
\tsetvar VAR_0x8004, HORIZON_KANTO_{receipt}
\tspecialvar VAR_RESULT, HorizonKanto_GetStoryFlag
\tcall_if_eq VAR_RESULT, TRUE, HorizonKanto_{handler}
\tend
HorizonKanto_{handler}::
{changes}\treturn
""")

        pilot.write_json(tree / 'data/maps' / m['name'] / 'map.json', m)
    for m in rooms:
        neutral_scripts(tree / 'data/maps' / m['name'] / 'scripts.inc', m)
        pilot.write_json(tree / 'data/maps' / m['name'] / 'map.json', m)
    for m in shared.values():
        pilot.write_json(tree / 'data/maps' / m['name'] / 'map.json', m)
    path = tree / 'data/scripts/horizon_m3_pallet.inc'
    body = path.read_text().replace('PalletTown_Frlg_MapScripts::\n\t.byte 0',
        'PalletTown_Frlg_MapScripts::\n\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonKanto_PalletVisit\n\t.byte 0')
    path.write_text(body + '\nHorizonKanto_PalletVisit:\n\tsetflag FLAG_VISITED_KANTO_PALLET_TOWN\n\tend\n')
    pilot.write_json(heals_path, heals)
    validate_graph([r['map'] for r in records.values()] + rooms, all_maps)
    pilot.write_json(groups_path, groups)
    pilot.write_json(layouts_path, layouts)
    pilot.append(tree / 'data/event_scripts.s', '\t.include "data/scripts/horizon_kanto.inc"')
    (tree / 'data/scripts/horizon_kanto.inc').write_text('''HorizonKanto_Neutral::
\tmsgbox HorizonKanto_Text, MSGBOX_NPC
\tend
HorizonKanto_Text:
\t.string "Welcome to KANTO!$"
HorizonKanto_Nurse::
\tcopyvar VAR_0x800B, VAR_LAST_TALKED
\tcall Common_EventScript_PkmnCenterNurse
\twaitmessage
\twaitbuttonpress
\trelease
\tend
HorizonKanto_Mart::
\tlock
\tfaceplayer
\tpokemart HorizonKanto_Stock
\trelease
\tend
\t.align 2
HorizonKanto_Stock:
\t.2byte ITEM_POKE_BALL, ITEM_POTION, ITEM_ANTIDOTE, ITEM_PARALYZE_HEAL, ITEM_REPEL, ITEM_NONE
''')
    init = '\nHorizonKanto_InitSeafoam::\n'
    for floor in ('B1F', 'B2F', 'B3F', 'B4F'):
        for slot in (1, 2):
            init += f'\tsetflag {boulder_flag(floor, slot)}\n'
    pilot.append(tree / 'data/scripts/horizon_kanto.inc', init + f'\tsetflag {SEAFOAM_INIT}\n\treturn')
    wild_path = tree / 'src/data/wild_encounters.json'
    wild = read(wild_path)
    donor_wild = read(donor / 'src/data/wild_encounters.json')
    encounters = []
    for group_data in donor_wild['wild_encounter_groups']:
        for e in group_data.get('encounters', []):
            if e.get('map') not in records or not e.get('base_label', '').endswith('FireRed'):
                continue
            # Emerald's native generator infers version guards from the label.
            # Keeping "FireRed" would compile these tables out of an M4 ROM.
            encounters.append(dict(e, base_label='gKanto' + e['base_label'].removesuffix('_FireRed')))
    for g in wild['wild_encounter_groups']:
        if g.get('for_maps'):
            g['encounters'] = [e for e in g['encounters'] if e['map'] not in records] + encounters
            break
    pilot.write_json(wild_path, wild)
    report = dict(campaign=campaign, status='runtime_maps_installed', imported_map_count=sum(r['disposition'] == 'import' for r in ledger['maps']),
                  retained_m3_count=5, source_pair_count=len(by_pair), tilesets=budgets, animation_callbacks=callbacks,
                  excluded_warps=excluded, portal_repairs=portal_repairs, encounter_table_count=len(encounters), general_prefix_count=len(prefix),
                  boulders={key: [dict(x=o['x'], y=o['y'], local_id=records[key]['map']['object_events'].index(o) + 1,
                                       hide_flag=o['flag'], reveal_flag=o['trainer_type'])
                                  for o in rocks] for key, rocks in boulders.items()},
                  shared_portals={target: shared[target]['warp_events'] for target in shared_blocks},
                  maps={key: dict(name=r['map']['name'], layout=r['row']['layout'], width=r['layout'].width,
                                  height=r['layout'].height, warp_events=r['map']['warp_events'], connections=r['map']['connections'])
                        for key, r in records.items()})
    pilot.write_json(tree / 'm4-kanto-runtime-budget.json', report)
    return report


def all_maps_id(tree, groups, packed):
    name = groups[groups['group_order'][packed >> 8]][packed & 255]
    return read(tree / 'data/maps' / name / 'map.json')['id']
