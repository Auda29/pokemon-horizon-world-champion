"""Release-ROM physical terrain, connected banks and animation probes."""

import json
from pathlib import Path
import shutil
import struct
import tempfile

from PIL import Image, ImageDraw

from ds_to_gba.sinnoh_campaign import EVENTS
from ds_to_gba.sinnoh_geometry import ROCK_CLIMB, PortalFloor, field_move_edges, warp_point
from gba_build import digest
from gba_m3_verify import A, B, DOWN, JOHTO, LEFT, PROFESSORS, RIGHT, SINNOH, UP, region_offset
from gba_m4_hoenn_verify import MGBA, ROM_NAME, require
from gba_m4_kanto_verify import ON_FOOT, OPPOSITE, SURFING, capture, frame_buffer
from gba_m4_sinnoh_battery import cold_pair, seam_return
from gba_m4_sinnoh_verify import (
    FALLARBOR, STEP, SinnohRuntimeGame, cell_behavior, linked_mainland, portal_to, route_blockers, seam_fixtures,
    traverse_portal, walk_route,
)
from gba_save_restart_test import HZSV_OFFSET

MAJOR_SEAMS = (
    ('TWINLEAF_TOWN', 'ROUTE_201'),
    ('ROUTE_201', 'SANDGEM_TOWN'),
    ('SANDGEM_TOWN', 'ROUTE_202'),
    ('ROUTE_202', 'JUBILIFE_CITY'),
    ('FLOAROMA_TOWN', 'ROUTE_205_SOUTH'),
    ('ROUTE_213', 'VALOR_LAKEFRONT'),
    ('ROUTE_217', 'ACUITY_LAKEFRONT'),
    ('ACUITY_LAKEFRONT', 'SNOWPOINT_CITY'),
)


def delta(start, dest):
    return dest[0] - start[0], dest[1] - start[1]


def block(layout, point):
    x, y = point
    return layout['blocks'][y * layout['width'] + x]


def authorize(game, action_mask, badge_mask):
    block1, _ = game.blocks()
    game.write(block1 + HZSV_OFFSET + 404, struct.pack('<H', action_mask))
    game.write(block1 + HZSV_OFFSET + region_offset(SINNOH), bytes([badge_mask]))


def field_action(game, checks, label, key, point, direction, *, elevation=3, mode=ON_FOOT, confirm=True, follower=None):
    """Use a native field prompt at an already-faced terrain or object."""
    before = game.physical_state()
    game.gba.press(A)
    if confirm:
        game.wait(lambda: game.task('Task_HandleYesNoInput') is not None, label+' prompt', 1200, A)
        game.gba.step(12)
        game.gba.press(A)
    game.wait(game.field_control, label+' field return', 2400, A)
    game.gba.step(36)
    game.assert_field_state(label, key, point, direction, elevation, mode)
    after = game.physical_state()
    for state in (before, after):
        game.assert_camera(state, label)
    if follower is not None:
        require(after['follower_position'] == follower, f'{label} follower did not settle at {follower}: {after}')
    checks.append(dict(case=label, result='pass', input=A, pressed_frames=2,
                       confirmation=confirm, before=before, after=after))


def route_216_rock_climb(game, linked, maps, by, checks, shot, out):
    route, house = by['ROUTE_216'], by['ROUTE_216_HOUSE']
    bottom, top, upper_step = (35, 17), (35, 9), (35, 8)
    exit_warp = portal_to(maps, house, route)
    x, y = warp_point(exit_warp)
    authorize(game, 1 << 9, 1 << 6)
    game.repel_warp(house, x, y - 1)
    traverse_portal(game, linked, maps, house, route, exit_warp)
    house_landing = game.tile()
    approach_steps = walk_route(game, linked, maps, route, bottom)
    game.face_for_step(UP)
    require(all(game.live_behavior((35, y)) == ROCK_CLIMB for y in range(10, 17)),
            'Route 216 lost a tile of the seven-cell Rock Climb face')
    field_action(game, checks, 'route-216-rock-climb-ascent', route, top, UP)
    checks[-1].update(house=house, house_landing=house_landing, approach_steps=approach_steps)
    require(not game.map_entry(top) & 0xC00, 'Route 216 climb landed on a solid tile')
    capture(shot, out, 'route-216-rock-climb-top')
    game.probe_step(checks, 'route-216-rock-climb-top-exit', UP, route, upper_step, 3)
    game.probe_step(checks, 'route-216-rock-climb-top-return', DOWN, route, top, 3)
    field_action(game, checks, 'route-216-rock-climb-descent', route, bottom, DOWN)


def terrain(game, linked, maps, by, checks, shot, out):
    # These are ordinary linked floor approaches. Area setup is a diagnostic
    # warp, while each measured change is driven by the physical controller.
    cases = (
        ('route-217-deep-snow', 'ROUTE_217', (14, 13), (14, 14), 0x06),
        ('route-217-shallow-snow', 'ROUTE_217', (23, 1), (22, 1), 0x25),
        ('snowpoint-deep-snow', 'SNOWPOINT_CITY', (12, 7), (12, 8), 0x06),
        ('snowpoint-ordinary-snow', 'SNOWPOINT_CITY', (13, 7), (13, 8), 0x25),
        ('pastoria-deep-mud', 'ROUTE_212_SOUTH', (113, 2), (113, 3), 0x06),
        ('pastoria-mud', 'ROUTE_212_SOUTH', (113, 3), (112, 3), 0x25),
        ('pastoria-dry-bypass', 'ROUTE_212_SOUTH', (37, 2), (37, 3), 0),
    )
    for label, header, start, end, behavior in cases:
        key = by[header]
        require(cell_behavior(linked[key], end) == behavior, label+' linked behavior changed')
        game.repel_warp(key, *start)
        game.probe_step(checks, label, STEP[delta(start, end)], key, end, 3)
        checks[-1].update(behavior=behavior, entry=game.map_entry(end))
        capture(shot, out, label)

    route = by['ROUTE_201']
    game.repel_warp(route, 53, 15)
    require(cell_behavior(linked[route], (53, 16)) == 0x3B, 'Route 201 lost its south ledge')
    game.probe_step(checks, 'ledge-down-jump', DOWN, route, (53, 17), 3, follower=(53, 17))
    game.probe_step(checks, 'ledge-reverse-block', UP, route, (53, 17), 3)

    city = by['SUNYSHORE_CITY']
    for label, start, end, direction, elevation in (
        ('solar-underpass', (23, 13), (23, 14), DOWN, 3),
        ('solar-walkway', (17, 14), (18, 14), RIGHT, 4),
    ):
        game.repel_warp(city, *start)
        game.probe_step(checks, label, direction, city, end, elevation)
        capture(shot, out, label)

    for label, header, start, stop in (
        ('climb-north-south', 'MT_CORONET_1F_SOUTH', (27, 10), (27, 7)),
        ('climb-east-west', 'ROUTE_208', (14, 15), (8, 15)),
    ):
        key = by[header]
        layout = linked[key]
        floor = PortalFloor(layout['width'], layout['height'], layout['blocks'],
                            lambda p: cell_behavior(layout, p), map(warp_point, maps[key]['warps']))
        links = set(field_move_edges(floor, layout['width'], layout['height']))
        require({(start, stop), (stop, start)} <= links, label+' not a reciprocal climb in linked ROM')
        for first, last in ((start, stop), (stop, start)):
            n = len(checks)
            dx, dy = delta(first, last)
            direction = STEP[(dx // max(1, abs(dx)), dy // max(1, abs(dy)))]
            authorize(game, 1 << 9, 0)
            game.repel_warp(key, *first)
            game.probe_step(checks, label+'-unauthorized-'+str(n), direction, key, first, 3)
            field_action(game, checks, label+'-refused-'+str(n), key, first, direction,
                         confirm=False, follower=first)
            authorize(game, 1 << 9, 1 << 6)
            field_action(game, checks, label+'-authorized-'+str(n), key, last, direction, follower=first)

    route_216_rock_climb(game, linked, maps, by, checks, shot, out)

    fog = by['ROUTE_210_NORTH']
    game.repel_warp(fog, 56, 16)
    game.gba.step(240)
    # The native fog effect owns horizontal fog sprites. Their release callback
    # is visible in OAM throughout the denied interaction.
    require(fog_sprites(game), 'Route 210 did not load horizontal fog')
    authorize(game, 1 << 10, 0)
    direction = RIGHT
    game.face_for_step(direction)
    game.probe_step(checks, 'route-210-fog-walk', direction, fog, (57, 16), 3)
    field_action(game, checks, 'defog-without-relic-badge', fog, (57, 16), direction, confirm=False)
    require(fog_sprites(game), 'Defog cleared fog without Relic Badge')
    capture(shot, out, 'route-210-fog')
    authorize(game, 1 << 10, 1 << 2)
    # The follower performs the field animation and swaps back to the prior player tile.
    field_action(game, checks, 'defog-with-relic-badge', fog, (56, 16), direction, confirm=False, follower=(57, 16))
    game.wait(lambda: not fog_sprites(game), 'Route 210 fog sprites released', 900)
    capture(shot, out, 'route-210-clear')

    authorize(game, 1 << 2, 1 << 4)
    game.repel_warp(city, 21, 1)
    game.probe_step(checks, 'surf-water-entry-blocks-walking', LEFT, city, (21, 1), 3)
    field_action(game, checks, 'surf-native-embark', city, (20, 1), LEFT, elevation=1, mode=SURFING, follower=(20, 1))
    game.probe_step(checks, 'surf-native-disembark', RIGHT, city, (21, 1), 3, follower=(21, 1))

    # League headwaters are the north end of the Sunyshore sea route.
    league = by['POKEMON_LEAGUE']
    authorize(game, (1 << 6) | (1 << 2), 0xFF)
    game.repel_warp(league, 15, 27)
    game.surf_checkpoint()
    game.probe_step(checks, 'waterfall-base-approach', UP, league, (15, 26), 1, mode=SURFING)
    require(cell_behavior(linked[league], (15, 25)) == 0x13, 'League waterfall was not linked')
    field_action(game, checks, 'sunnyshore-league-waterfall-ascent', league, (15, 24), UP,
                 elevation=1, mode=SURFING, follower=(15, 24))
    game.probe_step(checks, 'sunnyshore-league-waterfall-descent', DOWN, league, (15, 26), 1,
                    mode=SURFING, follower=(15, 26))


def fog_sprites(game):
    # First union member of the pinned Weather.sprites.s2 layout.
    return game.read('gWeather', 8, 528) in (6, 9) and any(game.gba.read(game.symbols['gWeather'], 20 * 4))


def obstacle(game, linked, maps, by, checks, script, action, badge, preferred):
    """Press into both sides of the same obstacle before and after the action."""
    key, local_id, point, left, right = obstacle_fixture(linked, maps, by, script, preferred)
    authorize(game, 1 << action, 0)
    label = script.removeprefix('EventScript_')
    game.repel_warp(key, *left)
    require(game.object_tile(local_id) == point, label+' obstacle missing')
    for start in (left, right):
        if game.tile() != start:
            walk_route(game, linked, maps, key, start)
        direction = STEP[delta(start, point)]
        game.probe_step(checks, label+'-blocked-'+str(start), direction, key, start, 3)
        field_action(game, checks, label+'-refused-'+str(start), key, start, direction, confirm=False)
        require(game.object_tile(local_id) == point, label+' obstacle cleared without its badge')
    authorize(game, 1 << action, 1 << badge)
    # The native cut/smash script swaps the lead follower into the
    # position beside the obstacle before it plays the field effect.
    player_after = game.object_tile(0xFE) or right
    facing_after = STEP.get(delta(player_after, right), STEP[delta(right, point)])
    field_action(game, checks, label+'-cleared', key, player_after, facing_after, follower=right)
    require(game.object_tile(local_id) is None, label+' obstacle remained after clearance')
    for start in (right, left):
        if game.tile() != start:
            walk_route(game, linked, maps, key, start, cleared=(point,))
        game.probe_step(checks, label+'-passable-'+str(start), STEP[delta(start, point)], key, point, 3)


def obstacle_fixture(linked, maps, by, script, preferred):
    from gba_m4_sinnoh_verify import floor_path

    for header in preferred:
        key = by[header]
        layout = linked[key]
        occupied = route_blockers(maps, key)
        for i, actor in enumerate(maps[key]['object_events'], 1):
            if actor['script'] != script:
                continue
            x, y = point = warp_point(actor)
            for pair in (((x-1, y), (x+1, y)), ((x, y-1), (x, y+1))):
                a, b = pair
                if any(p in occupied or not (0 <= p[0] < layout['width'] and 0 <= p[1] < layout['height'])
                       or block(layout, p) & 0xFC00 != 0x3000 for p in pair):
                    continue
                try:
                    path = floor_path(layout, a, b, occupied | {point}, jump_ledges=True)
                except ValueError:
                    continue
                if len(path) <= 45:
                    return key, i, point, a, b
    raise ValueError(f'No two-sided, walkable release fixture for {script} in {preferred}')



def strength_boulder(game, linked, maps, by, checks):
    key, local_id, point, start, end = obstacle_fixture(
        linked, maps, by, 'EventScript_StrengthBoulder', ('ROUTE_211_EAST', 'MT_CORONET_OUTSIDE_NORTH'))
    direction = STEP[delta(start, point)]
    authorize(game, 1 << 3, 0)
    game.repel_warp(key, *start)
    require(game.object_tile(local_id) == point, 'Native Strength boulder missing')
    game.probe_step(checks, 'strength-boulder-unauthorized-block', direction, key, start, 3)
    authorize(game, 1 << 3, 1 << 5)
    field_action(game, checks, 'strength-native-activation', key, start, direction)
    game.probe_step(checks, 'strength-native-one-push', direction, key, start, 3, settle=100)
    require(game.object_tile(local_id) == end, 'Native Strength push did not move the boulder one tile')
    game.probe_step(checks, 'strength-cleared-floor', direction, key, point, 3)

def seam_check(game, shot, out, checks, fixture, label):
    source, target = fixture['source'], fixture['target']
    start, end, direction = fixture['start'], fixture['end'], fixture['key']
    dx, dy = next(move for move, key in STEP.items() if key == direction)
    require(game.map_is(source) and game.tile() == start, label+' seam approach')
    require(game.map_entry((start[0]+dx, start[1]+dy)) == fixture['target_word'], label+' connected metatile')
    capture(shot, out, label+'-before')
    game.probe_step(checks, label, direction, target, end, fixture['target_word'] >> 12, mode=fixture['mode'])
    require(game.map_entry((end[0]-dx, end[1]-dy)) == fixture['source_word'], label+' reciprocal metatile')
    capture(shot, out, label+'-after')


def verify_seams(game, private, ids, linked, maps, by, shot, out):
    checks = []
    fixtures = {(f['source'], f['target']): f for f in seam_fixtures(linked, maps, turning_room=True)}
    panels = []
    game.grant_campaign_badges(SINNOH, 8)
    for first, second in MAJOR_SEAMS:
        for a, b in ((first, second), (second, first)):
            f = fixtures[by[a], by[b]]
            require(f['mode'] == ON_FOOT, f'{a} and {b} require dry crossing lanes')
            direction = f['key']
            dx, dy = next(move for move, key in STEP.items() if key == direction)
            x, y = f['start']
            # Walk onto the seam from inside the departure map. Crossing and
            # reverse are left to actual connection handling.
            game.repel_warp(f['source'], x-dx, y-dy)
            game.probe_step(checks, f'{a}-to-edge', direction, f['source'], f['start'], f['source_word'] >> 12)
            label = f'{a.lower()}-to-{b.lower()}'
            seam_check(game, shot, out, checks, f, label+'-warm')
            step = dict(direction=direction, key=f['target'], point=f['end'], elevation=f['target_word'] >> 12)
            tx, ty = f['end']
            seam = f | dict(reverse=OPPOSITE[direction], padded_neighbor=(x+dx, y+dy),
                            source_inner=(x-dx, y-dy), target_inner=(tx+dx, ty+dy))
            seam_return(game, checks, label+'-warm', seam)
            checks.append(cold_pair(game, private, ids, out, label, f['source'], steps=(step, step), seam=seam))
            panels.append((a, b, label))
    seam_sheet(panels, out)
    return checks


def seam_sheet(rows, out):
    width, height = 240, 160
    sheet = Image.new('RGB', (width * 6, (height + 22) * len(rows)), '#19232b')
    draw = ImageDraw.Draw(sheet)
    for i, (a, b, stem) in enumerate(rows):
        y = i * (height + 22)
        draw.text((6, y+4), a.replace('_', ' ')+' → '+b.replace('_', ' '), fill='white')
        stages = (
            ('Warm departure', '-warm-before'), ('Warm arrival', '-warm-after'),
            ('First cold field', '-cold-1'), ('First cold arrival', '-cold-1-crossed'),
            ('Second cold field', '-cold-2'), ('Second cold arrival', '-cold-2-crossed'),
        )
        for j, (caption, suffix) in enumerate(stages):
            with Image.open(out/(stem+suffix+'.png')) as frame:
                sheet.paste(frame, (j*width, y+22))
            if j:
                draw.text((j*width+6, y+4), caption, fill='white')
    sheet.resize((sheet.width * 3, sheet.height * 3), Image.Resampling.NEAREST).save(out/'seam-review.png')



def verify_harbor_and_controls(game, private, ids, linked, maps, by, runtime, checks, shot, out):
    city, harbor = by['CANALAVE_CITY'], by['CANALAVE_HARBOR']
    require(ids[harbor] == 0x5256 and not game.discovered(SINNOH), 'Candidate harbor must start undiscovered')
    game.grant_campaign_badges(SINNOH, 0)
    game.qualify(JOHTO)
    game.qualify_johto_checkpoint()
    game.at(PROFESSORS[JOHTO])
    game.grant_pass(JOHTO)
    game.at(game.piers[JOHTO])
    game.gba.press(A)
    game.wait(lambda: game.task('Task_HandleMultichoiceInput') is not None, 'discover Johto pier', 1200, A)
    game.gba.step(20)
    game.gba.press(B)
    game.wait(game.field_control, 'close Johto ferry menu', 900, A)
    require(game.discovered(JOHTO) and not game.discovered(SINNOH), 'Early ferry changed the wrong transfer')
    landing = next(row['landing'] for row in runtime['fly'] if row['header'] == 'CANALAVE_CITY')
    game.repel_warp(city, *landing)
    traverse_portal(game, linked, maps, city, harbor, portal_to(maps, city, harbor))
    require(game.discovered(SINNOH), 'Canalave physical entry failed to discover Harbor')
    quay = tuple(runtime['harbor']['regional_arrival'])
    walk_route(game, linked, maps, harbor, quay)
    checks.append(cold_pair(game, private, ids, out, 'canalave-discovery', harbor))
    game.face_for_step(UP)
    origin = game.physical_state()
    game.sail(SINNOH, JOHTO, first=False)
    game.gba.step(40)
    require(game.tile() == game.piers[JOHTO][1:3], 'Regional ferry missed its Johto landing')
    checks.append(dict(case='canalave-to-johto-native-ferry', result='pass',
                       before=origin, after=game.physical_state()))
    checks.append(cold_pair(game, private, ids, out, 'canalave-johto-crossing', game.piers[JOHTO][0]))
    game.face_for_step(game.piers[JOHTO][3])
    game.sail(JOHTO, SINNOH, first=False)
    game.gba.step(40)
    require(game.tile() == quay and game.discovered(SINNOH), 'Return ferry lost the Canalave transfer')
    capture(shot, out, 'canalave-return-ferry')
    checks.append(cold_pair(game, private, ids, out, 'canalave-return-crossing', harbor))
    for label, key, point, marker in (
        ('hoenn-fallarbor-control', FALLARBOR, (7,4), (5,5)),
        ('johto-route-36-control', 'MAP_JOHTO_ROUTE36', (68,22), None),
        ('kanto-seafoam-control', 'MAP_SEAFOAM_ISLANDS_B4F', (11,18), None),
        ('kanto-retired-pallet-control', 'MAP_PALLET_TOWN', (6,15), None),
    ):
        steps = None
        if key == 'MAP_SEAFOAM_ISLANDS_B4F':
            # Use the known calm Kanto layout. The Kanto release suite
            # delivers both boulders through their native passages.
            game.run_fixture(struct.pack('<BHBH', 0x29, 0x4C7, 0x29, 0x4C8))
            steps = (dict(direction=RIGHT, key=key, point=(12,18), elevation=4),
                     dict(direction=LEFT, key=key, point=(11,18), elevation=4))
        game.repel_warp(key, *point)
        game.gba.step(40)
        if marker:
            replacement = game.rom_map_entry(marker) ^ 1
            game.write(game.map_grid_address(*marker), struct.pack('<H', replacement))
        record = cold_pair(game, private, ids, out, label, key, steps=steps)
        if marker:
            record['viewport_marker'] = dict(position=marker, block=replacement)
        checks.append(record)


def seed_fidelity(game):
    game.johto_starter()
    game.train_starter()
    for bit in (*(e[4] for e in EVENTS), 192, 193, 194, 204, 216, 225, 228):
        game.campaign_flag(SINNOH, bit, True)
    game.grant_campaign_badges(SINNOH, 8)


def verify(rom, ids, runtime, out, section):
    out.mkdir(parents=True, exist_ok=True)
    linked = linked_mainland(rom, runtime)
    maps = runtime['maps']
    by = {row['header']: key for key, row in maps.items()}
    checks = []
    with tempfile.TemporaryDirectory(prefix='sinnoh-fidelity-') as tmp:
        private = Path(tmp)/ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            shot = frame_buffer(gba)
            gba.reset(gba.core)
            game = SinnohRuntimeGame(gba, ids)
            seed_fidelity(game)
            if section in ('all', 'terrain'):
                terrain(game, linked, maps, by, checks, shot, out)
                obstacle(game, linked, maps, by, checks, 'EventScript_CutTree', 0, 1,
                         ('ROUTE_211_EAST', 'ROUTE_210_NORTH', 'ROUTE_212_SOUTH'))
                obstacle(game, linked, maps, by, checks, 'EventScript_RockSmash', 5, 0,
                         ('OREBURGH_GATE_1F', 'RAVAGED_PATH', 'ROUTE_213', 'ROUTE_222'))
                strength_boulder(game, linked, maps, by, checks)
            if section in ('all', 'battery'):
                verify_harbor_and_controls(game, private, ids, linked, maps, by, runtime, checks, shot, out)
            if section in ('all', 'seams'):
                checks.extend(verify_seams(game, private, ids, linked, maps, by, shot, out))
            if section in ('all', 'animation'):
                from gba_m4_sinnoh_animation import verify_animation
                checks.extend(verify_animation(game, by, shot, out))
        finally:
            gba.close()
    (out/f'fidelity-{section}.json').write_text(json.dumps(
        dict(rom_sha256=digest(rom), checks=checks), indent=2)+'\n')
    return checks
