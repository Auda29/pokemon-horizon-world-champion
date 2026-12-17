"""Pinned M4 actor contract and explicit native replacements for DS machinery.

Never used by the frozen M2/M3 converters. Actor coordinates are not repaired:
only the named, reviewable geometry paths below replace unsupported DS puzzles.
"""
from collections import deque
import json
from pathlib import Path
from . import pilot
from .johto import map_id
from .johto_exterior import neighbors
from .johto_m4_rooms import ICE_RUNS

MANIFEST = json.loads(Path(__file__).with_name('johto_actor_manifest.json').read_text())
ACTORS = {entry['actor']: entry for bank in MANIFEST['banks'].values() for entry in bank.values()}

# Ordered ride/bridge stops, raised stair route, waterfall switch approach and
# ice lane. These are explicit gameplay adaptations, not actor-position fallbacks.
PATHS = {
    'VictoryRoad_Gatehouse': [(9, 17), (11, 17)],
    'IcePath_1F': [(55, 7), (47, 7), (47, 10)],
    'BurnedTower_B1F': [(23, 16), (18, 16), (18, 15), (13, 15)],
    'AzaleaTown_GymArena': [(9, 37), (9, 32), (9, 25), (9, 19), (9, 16), (9, 10), (9, 6)],
    'GoldenrodCity_Gym': [(6, 25), (6, 18), (12, 18), (12, 15), (13, 15), (13, 5)],
    'CianwoodCity_Gym': [(13, 19), (13, 14), (13, 10)],
    'BlackthornCity_Gym': [(13, 87), (13, 69), (13, 63), (20, 63), (20, 55), (20, 42),
                           (14, 42), (14, 38), (12, 38), (12, 20), (12, 10), (12, 4)],
}


def repair_scene_geometry(maps, repairs):
    for m in maps:
        points = PATHS.get(m['name'], [])
        for (x, y), (tx, ty) in zip(points, points[1:]):
            if x != tx and y != ty:
                raise ValueError('Scene bridge segments must be axis aligned')
            while True:
                i = y * m['width'] + x
                if m['blocks'][i] & 0xC00 or m['blocks'][i] & 1023 in (3, 4):
                    m['blocks'][i] = 0x3000
                    repairs[m['name']].append((x, y))
                if (x, y) == (tx, ty):
                    break
                x += (tx > x) - (tx < x)
                y += (ty > y) - (ty < y)


def reachable(m, start, occupied=(), surf=False):
    floor = {(i % m['width'], i // m['width']) for i, b in enumerate(m['blocks'])
             if not b & 0xC00 and (surf or b & 1023 not in (3, 4))} - set(occupied)
    seen = {start} if start in floor else set()
    queue = deque(seen)
    while queue:
        for point in neighbors(*queue.popleft()):
            if point in floor and point not in seen:
                seen.add(point)
                queue.append(point)
    return seen


def validate_manifest(tree, donor, maps):
    byname = {m['name']: m for m in maps}
    result = json.loads(json.dumps(MANIFEST))
    errors = []
    for bank, entries in result['banks'].items():
        source = json.loads((donor / 'files/fielddata/eventdata/zone_event' / (bank + '.json')).read_text())
        source = {o['id']: o for o in source['objects']}
        for obj_id, entry in entries.items():
            m = byname[entry['map']]
            donor_obj = source[obj_id]
            for key, field in (('donor_sprite', 'spriteId'), ('donor_facing', 'facingDirection'), ('donor_movement', 'movement')):
                if entry[key] != donor_obj[field]:
                    raise ValueError(f'Donor identity drift: {bank}/{obj_id}: {field}')
            xy = donor_obj['x'] - m['origin'][0], donor_obj['z'] - m['origin'][1]
            if entry['actor'] == 'TutorReference':
                entry['representation'] = 'Tutor'
                continue
            # Tutor (8,5) deliberately uses the local donor tutor analogue rather
            # than pretending that Swagger is a HeartGold service.
            if xy != (entry['x'], entry['y']) and entry['actor'] != 'Tutor':
                raise ValueError(f'Donor coordinate drift: {bank}/{obj_id}: {xy}')
            data = json.loads((tree / 'data/maps' / ('Johto_' + m['name']) / 'map.json').read_text())
            point = entry['x'], entry['y']
            objects = [o for o in data['object_events'] if (o['x'], o['y']) == point]
            if len(objects) != 1:
                raise ValueError(f"Required actor missing/overlapping: {entry['actor']} {point}")
            actor = objects[0]
            for key, field in (('sprite', 'graphics_id'), ('facing', 'movement_type'), ('hide', 'flag')):
                if entry[key] != actor[field]:
                    raise ValueError(f"Actor {key} drift: {entry['actor']}: {actor[field]} != {entry[key]}")
            entry['script'] = actor['script']
            try:
                validate_actor(m, entry, data['object_events'])
            except ValueError as error:
                errors.append(str(error))
    if errors:
        raise ValueError('\n'.join(errors))
    route = byname['Route36']
    occupied = {(63, 22), (74, 22)}
    east = reachable(route, (95, 22), occupied)
    west = reachable(route, (26, 31), occupied)
    portals = {(w['x'], w['y']) for w in route['warps']} - {(95, 22)}
    if (64, 22) not in reachable(route, (95, 22), occupied | portals):
        raise ValueError('Route36 Violet landing is trapped behind another warp')
    if {(22, 14), (47, 0)} & east or (22, 14) not in west:
        raise ValueError('Route36 donor bottleneck no longer separates Violet from Park/Route37')
    if not {(22, 14), (47, 0)} <= reachable(route, (95, 22), {(74, 22)}):
        raise ValueError('Route36 completion does not reopen both exits')
    pilot.write_json(tree / 'm4-johto-actor-manifest.json', result)
    return result


def validate_actor(m, entry, objects):
    point = entry['x'], entry['y']
    x, y = point
    if not 0 <= x < m['width'] or not 0 <= y < m['height']:
        raise ValueError(f"Required actor out of bounds: {entry['actor']}")
    warps = {(w['x'], w['y']) for w in m['warps']}
    if point in warps:
        raise ValueError(f"Required actor collides with warp: {entry['actor']}")
    if m['blocks'][y * m['width'] + x] & 0xC00:
        raise ValueError(f"Required actor on solid terrain: {entry['actor']} {m['name']} {point}")
    # Southern entry is the story entrance for gyms/dungeons. Exterior actors
    # are checked from all real entries; no synthetic seed at the actor itself.
    anchors = [(w['x'], w['y']) for w in m['warps']] + list(m['connection_anchors'])
    if m['name'] in PATHS or m['name'] in ICE_RUNS or m['name'].startswith('IndigoPlateau_') and m['name'].endswith('Room'):
        anchors = [max(anchors, key=lambda p: p[1])]
    occupied = {(o['x'], o['y']) for o in objects}
    seen = set().union(*(reachable(m, a, occupied | (warps - {a}), surf=entry['actor'] == 'Rage') for a in anchors))
    approach = sorted(set(neighbors(x, y)) & seen)
    if not approach:
        raise ValueError(f"Required actor has no reachable interaction square: {entry['actor']} {m['name']} {point}")
    entry['reachable_approaches'] = approach
    for anchor in anchors:
        region = reachable(m, anchor, occupied | (warps - {anchor}), surf=entry['actor'] == 'Rage')
        targets = set(approach) & region
        if not targets:
            continue
        queue, parent = deque([anchor]), {anchor: None}
        while queue:
            point = queue.popleft()
            if point in targets:
                path = []
                while point is not None:
                    path.append(point)
                    point = parent[point]
                entry['interaction_path'] = path[::-1]
                return
            for point2 in neighbors(*point):
                if point2 in region and point2 not in parent:
                    parent[point2] = point
                    queue.append(point2)
