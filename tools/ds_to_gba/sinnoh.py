"""Pinned Platinum terrain/event reader and append-only M3 map registry.

The DS 3D models are deliberately not rasterized. Terrain, geography, door
anchors and encounters are projected onto native, unscaled GBA pixel art.
"""
import json
import re
from struct import unpack_from

from .johto import constant, project_terrain

MAPS = (
    ('TwinleafTown_GuestHouse_2F', 'TWINLEAF_TOWN_PLAYER_HOUSE_2F', 'TWINLEAF_TOWN'),
    ('Route219', 'ROUTE_219', 'ROUTE_219'),
    ('TwinleafTown', 'TWINLEAF_TOWN', 'TWINLEAF_TOWN'),
    ('TwinleafTown_GuestHouse_1F', 'TWINLEAF_TOWN_PLAYER_HOUSE_1F', 'TWINLEAF_TOWN'),
    ('TwinleafTown_RivalHouse_1F', 'TWINLEAF_TOWN_RIVAL_HOUSE_1F', 'TWINLEAF_TOWN'),
    ('TwinleafTown_RivalHouse_2F', 'TWINLEAF_TOWN_RIVAL_HOUSE_2F', 'TWINLEAF_TOWN'),
    ('Route201', 'ROUTE_201', 'ROUTE_201'),
    ('VerityLakefront', 'VERITY_LAKEFRONT', 'VERITY_LAKEFRONT'),
    ('LakeVerity', 'LAKE_VERITY', 'LAKE_VERITY'),
    ('SandgemTown', 'SANDGEM_TOWN', 'SANDGEM_TOWN'),
    ('SandgemTown_RowansLab', 'SANDGEM_TOWN_POKEMON_RESEARCH_LAB', 'SANDGEM_TOWN'),
    ('SandgemTown_PokemonCenter_1F', 'SANDGEM_TOWN_POKECENTER_1F', 'SANDGEM_TOWN'),
    ('SandgemTown_PokemonCenter_2F', 'SANDGEM_TOWN_POKECENTER_2F', 'SANDGEM_TOWN'),
    ('SandgemTown_Mart', 'SANDGEM_TOWN_MART', 'SANDGEM_TOWN'),
)
EXTERIORS = {'TwinleafTown', 'Route201', 'VerityLakefront', 'LakeVerity', 'SandgemTown', 'Route219'}
DONOR_PATHS = ('include/data/map_headers.h', 'generated/species.txt', 'res/field/matrices',
               'res/field/maps/data', 'res/field/events', 'res/field/encounters')


def map_id(name):
    return 'MAP_SINNOH_' + constant(name)


def read_land(data):
    if len(data) < 0x810:
        raise ValueError('Truncated Platinum land data')
    terrain, props, model, collision = unpack_from('<4I', data)
    if terrain != 2048 or 16 + terrain + props + model + collision != len(data):
        raise ValueError('Invalid Platinum land section bounds')
    return unpack_from('<1024H', data, 16)


def read_maps(donor):
    headers = (donor / 'include/data/map_headers.h').read_text()
    result = []
    for name, source, section in MAPS:
        key = 'MAP_HEADER_' + source
        match = re.search(r'\[' + key + r'\] = \{(.*?)\n    \}', headers, re.S)
        if not match:
            raise ValueError('Missing Platinum header: ' + key)
        fields = dict(re.findall(r'\.(\w+) = (\w+)', match[1]))
        matrix = json.loads((donor / ('res/field/matrices/' + fields['mapMatrixID'] + '.json')).read_text())
        cells = [(x, y, model) for y, row in enumerate(matrix['maps']) for x, model in enumerate(row)
                 if model != 'MAP_NONE' and (not matrix['headers'] or matrix['headers'][y][x] == key)]
        if not cells:
            raise ValueError('Empty Platinum matrix: ' + key)
        x0, y0 = min(c[0] for c in cells), min(c[1] for c in cells)
        width, height = (max(c[0] for c in cells) - x0 + 1) * 32, (max(c[1] for c in cells) - y0 + 1) * 32
        raw = [0x8000] * (width * height)
        for x, y, model in cells:
            grid = read_land((donor / f'res/field/maps/data/map_data_{int(model[4:]):03}.bin').read_bytes())
            for row in range(32):
                start = ((y - y0) * 32 + row) * width + (x - x0) * 32
                raw[start:start + 32] = grid[row * 32:row * 32 + 32]
        events = json.loads((donor / ('res/field/events/' + fields['eventsArchiveID'] + '.json')).read_text())
        result.append(dict(name=name, source=key, section=section, width=width, height=height,
                           origin=(x0 * 32, y0 * 32), cells=cells, raw=raw, source_events=events,
                           encounter=fields['wildEncountersArchiveID'], blocks=[project_terrain(a) for a in raw],
                           connections=[], warps=[], objects=[], bgs=[]))
    return result
