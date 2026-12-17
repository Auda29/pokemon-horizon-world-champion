"""Build-time geometry contracts for native M4 Sinnoh layouts."""

from collections import defaultdict, deque
from dataclasses import dataclass

from .kanto_geometry import reject_procedural_placeholders, validate_footprints

PADDED_CELL_LIMIT = 10240


def padded_cells(width, height):
    if type(width) is not int or type(height) is not int or min(width, height) < 1:
        raise ValueError(f"Invalid layout dimensions {width}×{height}")
    return (width + 15) * (height + 14)


def validate_layout_size(width, height):
    cells = padded_cells(width, height)
    if cells > PADDED_CELL_LIMIT:
        raise ValueError(f"{width}×{height} layout needs {cells} padded cells; limit is {PADDED_CELL_LIMIT}")
    return cells


@dataclass(frozen=True)
class Crop:
    x: int
    y: int
    width: int
    height: int

    def project(self, point):
        x, y = point
        x, y = x - self.x, y - self.y
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError(f"Required origin {point} falls outside the crop")
        return x, y

    def validate_bounds(self, width, height):
        if min(self.x, self.y) < 0 or self.x + self.width > width or self.y + self.height > height:
            raise ValueError("Crop exceeds the source bounds")
        return validate_layout_size(self.width, self.height)


def validate_geometry(width, height, blocks, footprints, *, source):
    """Check final packed collision, elevation and placement provenance."""
    validate_layout_size(width, height)
    reject_procedural_placeholders(source)
    if len(blocks) != width * height or any(type(block) is not int or not 0 <= block <= 0xFFFF for block in blocks):
        raise ValueError("Invalid final packed blocks")
    return validate_footprints(width, height, blocks, footprints)


def floor_component(width, height, blocks, start, *, occupied=(), elevations=None):
    """Flood the final collision grid, including a boat's on-foot route when requested."""
    excluded = set(occupied)
    if start in excluded:
        raise ValueError(f'Start {start} is occupied')
    x, y = start
    if not (0 <= x < width and 0 <= y < height) or blocks[y * width + x] & 0xC00:
        raise ValueError(f'Start {start} is blocked')
    if elevations is not None and blocks[y * width + x] >> 12 not in elevations:
        raise ValueError(f'Start {start} has the wrong elevation')
    seen = {start}
    frontier = deque([start])
    while frontier:
        x, y = frontier.popleft()
        for point in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            a, b = point
            if not (0 <= a < width and 0 <= b < height) or point in seen or point in excluded:
                continue
            block = blocks[b * width + a]
            if block & 0xC00 or (elevations is not None and block >> 12 not in elevations):
                continue
            seen.add(point)
            frontier.append(point)
    return seen


def validate_exterior_access(header, width, height, blocks, source_floor, stamps, portals, behavior, *,
                             approaches=(), occupied=()):
    """Check all facade cells and require direct access within each exterior approach."""
    portals = set(portals)
    for stamp in stamps:
        if stamp['role'] != 'facade':
            continue
        x, y = stamp['destination']
        _, _, w, h = stamp['source']
        for b in range(y, y + h):
            for a in range(x, x + w):
                if source_floor[b * width + a] and (a, b) not in portals:
                    raise ValueError(f'{header}: facade overlaps source walking cell {(a, b)}')

    if not portals:
        return
    surface = PortalFloor(width, height, blocks, behavior, (), occupied)
    for start in portals:
        if start not in surface.regions or surface.sizes[surface.regions[start]] == 1:
            raise ValueError(f'{header}: isolated exterior portal at {start}')
    main = max((surface.regions[p] for p in portals), key=lambda r: (surface.sizes[r], r))
    starts = {main} | {surface.regions[p] for p in approaches if p in surface.regions}
    edges = defaultdict(set)
    for source, target in field_move_edges(surface, width, height):
        edges[surface.regions[source]].add(surface.regions[target])
    reachable = reachable_regions(edges, starts)
    missed = sorted(p for p in portals if surface.regions[p] not in reachable)
    if missed:
        raise ValueError(f'{header}: portals outside the exterior approach {missed}')


def reachable_regions(edges, starts):
    reached = set(starts)
    queue = deque(reached)
    while queue:
        for destination in edges[queue.popleft()] - reached:
            reached.add(destination)
            queue.append(destination)
    return reached


# Linked Emerald behaviors emitted for Sinnoh apertures. The ordinary exit
# callback reads the destination tile. Escalators select a separate callback
# at the source, which walks one tile east after the animation.
DOOR, LADDER, SOUTH_ARROW, ANIMATED_DOOR = 0x60, 0x61, 0x65, 0x69
ESCALATORS = frozenset({0x6A, 0x6B})
PORTAL_BEHAVIORS = ESCALATORS | {DOOR, LADDER, SOUTH_ARROW, ANIMATED_DOOR}
STEPS = ((0, -1), (0, 1), (-1, 0), (1, 0))
LEDGE_DIRECTION = dict(zip((0x3A, 0x3B, 0x39, 0x38), STEPS, strict=True))
WATERFALL, ROCK_CLIMB = 0x13, 0xEF
PLATINUM_CLIMB_STEPS = {0x4B: (0, 1), 0x4C: (1, 0)}


def warp_point(event):
    return event['x'], event['y']


def neighbors(point):
    x, y = point
    return ((x + dx, y + dy) for dx, dy in STEPS)


def rock_climb_runs(width, height, raw):
    """Read the donor's north/south and east/west runs before placing scenery."""
    def behavior(x, y):
        return raw[y * width + x] & 0xFF if 0 <= x < width and 0 <= y < height else None

    for i, word in enumerate(raw):
        kind = word & 0xFF
        if kind not in PLATINUM_CLIMB_STEPS:
            continue
        x, y = i % width, i // width
        dx, dy = PLATINUM_CLIMB_STEPS[kind]
        start = x - dx, y - dy
        if behavior(*start) == kind:
            continue
        cells = []
        while behavior(x, y) == kind:
            cells.append((x, y))
            x, y = x + dx, y + dy
        yield tuple(cells), (start, (x, y))


def arrival_tile(point, source_behavior, destination_behavior):
    x, y = point
    if source_behavior in ESCALATORS:
        return x + 1, y
    if destination_behavior in (DOOR, ANIMATED_DOOR):
        return x, y + 1
    return point


class PortalFloor:
    """Walkable components between warp triggers, including authorized Surf."""

    def __init__(self, width, height, blocks, behavior, portals, occupied=(), *, surf=True):
        self.portals = set(portals)
        self.behavior = behavior
        blocked = set(occupied)
        self.floor = {(i % width, i // width): block >> 12
                      for i, block in enumerate(blocks)
                      if not block & 0xC00 and (surf or block >> 12 != 1)
                      and (i % width, i // width) not in blocked}
        self.surf = surf
        self.regions = {}
        self.sizes = {}
        for start in self.floor:
            if start in self.regions or start in self.portals or behavior(start) in LEDGE_DIRECTION:
                continue
            self.regions[start] = start
            queue = deque([start])
            size = 0
            while queue:
                current = queue.popleft()
                size += 1
                for candidate in neighbors(current):
                    if (candidate in self.floor and candidate not in self.portals and candidate not in self.regions
                            and self.compatible(current, candidate) and behavior(candidate) not in LEDGE_DIRECTION):
                        self.regions[candidate] = start
                        queue.append(candidate)
            self.sizes[start] = size

    def compatible(self, first, second):
        a, b = self.floor[first], self.floor[second]
        if self.surf and 1 in (a, b):
            return a in (0, 1, 3) and b in (0, 1, 3)
        return a == b or a in (0, 15) or b in (0, 15)

    def approach(self, point):
        """A door must be accessible from ordinary floor in both directions."""
        if point not in self.floor or self.floor[point] == 1:
            return set()
        return {q for q in neighbors(point) if q in self.regions and self.floor[q] != 1
                and self.compatible(point, q)}

    def departures(self, point):
        approaches = self.approach(point)
        if self.behavior(point) == SOUTH_ARROW:
            # Moving south on a south-arrow mat immediately exits. Only the
            # other directions can take the player farther into this room.
            approaches.discard((point[0], point[1] + 1))
        return approaches

    def safe_arrival(self, point, landing):
        approaches = self.departures(point)
        largest = max((self.sizes[self.regions[q]] for q in approaches), default=0)
        if landing == point:
            return largest > 1
        return landing in approaches and self.sizes[self.regions[landing]] == largest > 1


def trace_rock_climb(behavior, start, step):
    """Follow the native effect, including its initial horizontal diagonal check."""
    dx, dy = step
    x, y = start[0] + dx, start[1] + dy
    ride_y = dy
    if dx:
        ride_y = next((d for d in (dx, -dx) if behavior((x + dx, y + d)) == ROCK_CLIMB), 0)
    cells = [(x, y)]
    while behavior((x + dx, y + ride_y)) == ROCK_CLIMB:
        x, y = x + dx, y + ride_y
        cells.append((x, y))
    return tuple(cells), (x + dx, y + dy)


def field_move_edges(surface, width, height):
    """Directed ledge jumps and authorized routes across solid field-move tiles."""
    def behavior(point):
        x, y = point
        return surface.behavior(point) if 0 <= x < width and 0 <= y < height else None

    for start in surface.regions:
        x, y = start
        for dx, dy in STEPS:
            next_point = x + dx, y + dy
            kind = behavior(next_point)
            end = x + 2 * dx, y + 2 * dy
            if LEDGE_DIRECTION.get(kind) == (dx, dy):
                if end in surface.regions and surface.compatible(start, end):
                    yield start, end
            elif kind == ROCK_CLIMB and surface.floor[start] != 1:
                _, end = trace_rock_climb(behavior, start, (dx, dy))
                if end in surface.regions and surface.floor[end] != 1:
                    yield start, end
            elif kind == WATERFALL and surface.surf and dx == 0 and surface.floor[start] == 1:
                px, py = next_point
                while behavior((px, py + dy)) == kind:
                    py += dy
                end = px, py + dy
                if end in surface.regions and surface.floor[end] == 1:
                    yield start, end


def audit_rock_climbs(registry, surfaces, runs_by_map, occupied):
    """Check donor runs against final collision, behavior and native seam landings."""
    def resolve(key, point):
        x, y = point
        row = registry[key]
        width, height = row['width'], row['height']
        if 0 <= x < width and 0 <= y < height:
            return key, point
        for connection in row['connections']:
            target = connection['map']
            other = registry[target]
            offset = connection['offset']
            a, b = {
                'up': (x - offset, y + other['height']), 'down': (x - offset, y - height),
                'left': (x + other['width'], y - offset), 'right': (x - width, y - offset),
            }[connection['direction']]
            if 0 <= a < other['width'] and 0 <= b < other['height']:
                return target, (a, b)
        return None

    for key, runs in runs_by_map.items():
        def behavior(point):
            resolved = resolve(key, point)
            if resolved:
                target, local = resolved
                return surfaces[target].behavior(local)
            return None

        for cells, (start, end) in runs:
            for point in cells:
                if behavior(point) != ROCK_CLIMB:
                    raise ValueError(f'{key}: lost Rock Climb behavior at {point}')
            landings = []
            for landing in (start, end):
                resolved = resolve(key, landing)
                if resolved is None:
                    raise ValueError(f'{key}: out-of-bounds Rock Climb landing at {landing}')
                target, point = resolved
                surface = surfaces[target]
                if (point not in surface.regions or point in occupied[target]
                        or not (surface.departures(point) - occupied[target])):
                    raise ValueError(f'{key}: Rock Climb landing {target} {point} has no free walking exit')
                landings.append(dict(map=target, point=list(point)))
            for first, last, expected in ((start, end, cells), (end, start, cells[::-1])):
                x, y = expected[0]
                step = x - first[0], y - first[1]
                if trace_rock_climb(behavior, first, step) != (expected, last):
                    raise ValueError(f'{key}: native Rock Climb cannot ride {first} to {last}')
            yield dict(map=key, cells=list(map(list, cells)), endpoints=[list(start), list(end)], landings=landings)


def validate_portal_arrival(header, surface, point, source_behavior, destination_behavior):
    if destination_behavior not in PORTAL_BEHAVIORS:
        raise ValueError(f'{header}: unsupported arrival behavior {destination_behavior:#x} at {point}')
    if source_behavior in ESCALATORS and destination_behavior not in ESCALATORS:
        raise ValueError(f'{header}: escalator arrives at a different kind of aperture at {point}')
    landing = arrival_tile(point, source_behavior, destination_behavior)
    if not surface.safe_arrival(point, landing):
        raise ValueError(f'{header}: warp {point} arrives at {landing} without access to playable floor and the exit')
    return landing


def exterior_access_groups(surface, portals, approaches):
    """Retain the public surfaces that connect doors and real map seams."""
    groups = {}
    points = set(approaches)
    for point in portals:
        access = surface.approach(point)
        if not access:
            raise ValueError(f'No public approach to portal {point}')
        points.update(access)
    for point in points:
        if point in surface.regions:
            groups.setdefault(surface.regions[point], set()).add(point)
    return list(groups.values())


def has_public_access(surface, groups, occupied):
    for group in groups:
        points = group - occupied
        if not points or None in (regions := {surface.regions.get(p) for p in points}) or len(regions) != 1:
            return False
    return True


def audit_warp_landings(registry, surfaces, elevators):
    """Check all ordinary, story-alternate and elevator return edges."""
    by_header = {row['header']: key for key, row in registry.items()}
    edges = []
    returns = defaultdict(set)
    for source, row in registry.items():
        warps = row['warps']
        source_floor = surfaces[source]
        for index, event in enumerate(warps):
            point = warp_point(event)
            if point not in source_floor.floor or event['elevation'] not in (0, source_floor.floor[point]):
                raise ValueError(f'{source}: blocked, occupied or invalid elevation for warp {index} at {point}')
            behavior = source_floor.behavior(point)
            if behavior not in PORTAL_BEHAVIORS or not source_floor.safe_arrival(point, point):
                raise ValueError(f'{source}: warp {index} at {point} cannot be reached from playable floor')
        if row['header'].startswith('DISTORTION_WORLD_') and warps:
            supports = [{source_floor.regions[p] for p in source_floor.departures(warp_point(warp))}
                        for warp in warps]
            if not set.intersection(*supports):
                raise ValueError(f'{source}: warp landings use disconnected Distortion platforms')
        routes = [(index, event) for index, event in enumerate(warps)]
        routes.extend((route['index'], route) for route in row['state_portals'])
        for index, route in routes:
            start = warp_point(warps[index])
            source_behavior = source_floor.behavior(start)
            target = route['dest_map']
            if target == 'MAP_DYNAMIC':
                destinations = []
                for header in elevators[row['header']]:
                    key = by_header[header]
                    apertures = [i for i, event in enumerate(registry[key]['warps']) if event['dest_map'] == source]
                    if len(apertures) != 1:
                        raise ValueError(f'{source}: expected a single return aperture on {header}')
                    destinations.append((key, apertures[0]))
            else:
                destinations = [(target, int(route['dest_warp_id']))]
            for key, i in destinations:
                if not 0 <= i < len(registry[key]['warps']):
                    raise ValueError(f'{source}: dangling warp {index} to {key} index {i}')
                point = warp_point(registry[key]['warps'][i])
                surface = surfaces[key]
                landing = validate_portal_arrival(key, surface, point, source_behavior, surface.behavior(point))
                edges.append((source, index, key, i, point, landing))
                returns[source, key].update(source_floor.regions[p] for p in source_floor.approach(start))

    # These are the authored forward-only puzzle links. Hearthome's doors
    # loop through the Gym entrance, and Coronet returns through the summit.
    one_way = {
        ('HEARTHOME_CITY_GYM_TRAINER_ROOM_1', 'HEARTHOME_CITY_GYM_TRAINER_ROOM_2'),
        ('HEARTHOME_CITY_GYM_TRAINER_ROOM_2', 'HEARTHOME_CITY_GYM_LEADER_ROOM'),
        ('DISTORTION_WORLD_1F', 'MT_CORONET_6F'),
    }
    for source, index, key, i, point, landing in edges:
        surface = surfaces[key]
        reachable = {surface.regions[p] for p in surface.departures(point)} if point == landing else {surface.regions[landing]}
        headers = registry[source]['header'], registry[key]['header']
        if headers not in one_way and not reachable & returns[key, source]:
            raise ValueError(f'{source}: warp {index} lands at {key} {landing} without access to a return exit')
        yield dict(source=source, source_index=index, destination=key, destination_index=i, landing=list(landing))


def static_actors(objects):
    # HM obstacles are deliberately traversed with field moves. Guest Barry
    # only occupies the stairs during a movement script with controls locked.
    field_obstacles = {'EventScript_CutTree', 'EventScript_RockSmash', 'EventScript_StrengthBoulder'}
    return (actor for actor in objects if actor['script'] not in field_obstacles
            and actor['flag'] != 'FLAG_HIDE_HORIZON_GUEST_BARRY')
