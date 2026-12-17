"""Directed entrance and interaction checks on staged or linked Sinnoh maps."""

from collections import defaultdict
from itertools import combinations

from .johto_living_m5 import LEDGE_BEHAVIORS, STEP_WARPS, grid_tile
from .kanto_living_m5 import DIRECTIONS, neighbors

ELEVATION_SURF = 1
ELEVATION_DEFAULT = 3
# MetatileBehavior_IsSurfableFishableWater excludes waterfalls and fast water.
SURF_MOUNT = {0x10, 0x11, 0x12, 0x14, 0x15, *range(0x50, 0x54)}
STRENGTH_BOULDERS = ("OBJ_EVENT_GFX_PUSHABLE_BOULDER", "OBJ_EVENT_GFX_PUSHABLE_BOULDER_FRLG")
EXACT_FLAG_LIMIT = 6

# Keep traversal gates out of ordinary placement surfaces. These behaviors
# change travel direction, animation, elevation, or field-action state.
ROCK_CLIMB = 0xEF
ICE = 0x20
FORCED = {ICE, ROCK_CLIMB, *range(0x30, 0x59), *range(0x70, 0x80), *range(0xC8, 0xD7)}
DOORS = STEP_WARPS | {0x6C, 0x6D, 0x6E, *range(0xEB, 0xEF)}
ARROW_WARPS = {0x62: (1, 0), 0x63: (-1, 0), 0x64: (0, -1), 0x65: (0, 1)}
COLLISION_DIRECTIONS = ((1, 0), (-1, 0), (0, -1), (0, 1))
IMPASSABLE = {
    **{0x30 + i: {d} for i, d in enumerate(COLLISION_DIRECTIONS)},
    0x34: {(0, -1), (1, 0)}, 0x35: {(0, -1), (-1, 0)},
    0x36: {(0, 1), (1, 0)}, 0x37: {(0, 1), (-1, 0)},
    0xC0: {(0, -1), (0, 1)}, 0xC1: {(-1, 0), (1, 0)},
}


def shift(point, delta):
    return point[0] + delta[0], point[1] + delta[1]


def compatible(a, b):
    return a in (0, 15) or b in (0, 15) or a == b


def direction_allowed(a, b, delta):
    reverse = (-delta[0], -delta[1])
    return delta not in IMPASSABLE.get(a, ()) and reverse not in IMPASSABLE.get(b, ())


def cleared_flag_sets(flags):
    keys = sorted(set(flags))
    if len(keys) <= EXACT_FLAG_LIMIT:
        for size in range(len(keys) + 1):
            yield from combinations(keys, size)
    else:
        # Check each flag and each pair independently from the initial state.
        for size in range(3):
            yield from combinations(keys, size)
        yield tuple(keys)


def strength_corridor(tiles, boulders):
    """Reserve boulder destinations and the tiles the player pushes from."""
    reserved = set(boulders)
    pending = list(boulders)
    visited = set(boulders)
    for point in boulders:
        reserved.update(neighbors(point) & tiles.keys())
    # Ignore other objects so their removal or movement never exposes a push
    # lane that overlaps an added actor. Follow multi-step pushes and turns.
    while pending:
        point = pending.pop()
        block, behavior = tiles[point]
        for delta in DIRECTIONS.values():
            stand = point[0] - delta[0], point[1] - delta[1]
            dest = shift(point, delta)
            if stand not in tiles or dest not in tiles:
                continue
            sb, sh = tiles[stand]
            db, dh = tiles[dest]
            if ((sb | db) & 0xC00 or not compatible(sb >> 12, block >> 12)
                    or not compatible(block >> 12, db >> 12)
                    or not direction_allowed(sh, behavior, delta) or not direction_allowed(behavior, dh, delta)
                    or dh == 0x60):  # Strength cannot push onto a non-animated door.
                continue
            reserved.update((stand, dest))
            if dest not in visited and dh != 0x0F:  # A boulder drops through an Mt. Pyre hole.
                visited.add(dest)
                pending.append(dest)
    return reserved


def border_entries(grid, connections):
    """Keep distinct connection sides, even if they share a corner tile."""
    width, height = grid[:2]
    for i, (direction, offset, target) in enumerate(connections):
        tw, th = target[:2]
        if direction == "down":
            seam = (((x, height - 1), (x - offset, 0)) for x in range(width))
        elif direction == "up":
            seam = (((x, 0), (x - offset, th - 1)) for x in range(width))
        elif direction == "left":
            seam = (((0, y), (tw - 1, y - offset)) for y in range(height))
        elif direction == "right":
            seam = (((width - 1, y), (0, y - offset)) for y in range(height))
        else:
            raise ValueError(f"Unknown Sinnoh connection direction {direction}")
        for p, q in seam:
            a, b = grid_tile(grid, p), grid_tile(target, q)
            if (a is not None and b is not None and not (a[0] | b[0]) & 0xC00
                    and compatible(a[0] >> 12, b[0] >> 12)):
                yield ("border", i, p), p


class TravelGraph:
    """One map with a fixed set of absent or occupied object footprints."""

    def __init__(self, terrain, occupied, field_actions):
        tiles = terrain.tiles
        warps = terrain.warp_points
        self.tiles = tiles
        self.field_actions = field_actions
        self.terminal = {p for p in warps if tiles[p][0] & 0xC00 or tiles[p][1] in DOORS}
        available = {p for p, (block, beh) in tiles.items() if p not in occupied and
                     (not block & 0xC00 or p in warps or field_actions and beh == ROCK_CLIMB)
                     and (field_actions or block >> 12 != ELEVATION_SURF and beh != ROCK_CLIMB)}
        self.edges = {}
        # A step into a door can exit, but the door cannot act as a shortcut.
        # Its spawn point still has outgoing steps when used as the source.
        self.outgoing = {}
        for point in available:
            successors = set()
            for delta in DIRECTIONS.values():
                target = self.step_target(point, delta, available, warps)
                if target is not None:
                    successors.add(target)
            self.outgoing[point] = successors
            self.edges[point] = set() if point in self.terminal else successors

        # Reciprocal edges form components. Flood each component once, then
        # traverse only the remaining one-way ledges, ice exits and doors.
        self.component = {}
        self.members = []
        for point in self.edges:
            if point in self.component:
                continue
            index = len(self.members)
            cells = {point}
            self.component[point] = index
            queue = [point]
            while queue:
                current = queue.pop()
                for target in self.edges[current]:
                    if target not in self.component and current in self.edges[target]:
                        self.component[target] = index
                        cells.add(target)
                        queue.append(target)
            self.members.append(cells)
        self.links = [set() for _ in self.members]
        for point, targets in self.edges.items():
            src = self.component[point]
            self.links[src].update(self.component[q] for q in targets if self.component[q] != src)
        self.cache = {}

    def step_target(self, point, delta, available, warps):
        target = shift(point, delta)
        if self.can_step(point, target, delta, available):
            while self.tiles[target][1] == ICE and target not in warps:
                after = shift(target, delta)
                if not self.can_step(target, after, delta, available):
                    break
                target = after
            return target
        if (target in self.tiles and self.tiles[target][1] == LEDGE_BEHAVIORS[delta]
                and self.can_step(point, shift(target, delta), delta, available)):
            return shift(target, delta)
        return None

    def can_step(self, src, dest, direction, available):
        if dest not in available:
            return False
        a, b = self.tiles[src], self.tiles[dest]
        if not direction_allowed(a[1], b[1], direction):
            return False
        if a[1] in ARROW_WARPS and direction == ARROW_WARPS[a[1]]:
            return False  # This is the outward warp direction of an arrival mat.
        ae, be = a[0] >> 12, b[0] >> 12
        if compatible(ae, be):
            return True
        if not self.field_actions:
            return False
        # Surf starts and stops in response to COLLISION_ELEVATION_MISMATCH.
        # Impassable destinations take precedence over that collision.
        if ae == ELEVATION_SURF:
            return be == ELEVATION_DEFAULT and not b[0] & 0xC00
        if be == ELEVATION_SURF or b[1] in SURF_MOUNT:
            return ae == ELEVATION_DEFAULT and b[1] in SURF_MOUNT and not b[0] & 0xC00
        return ROCK_CLIMB in (a[1], b[1])

    def reached(self, point):
        if point not in self.component:
            return frozenset()
        component = self.component[point]
        if component not in self.cache:
            found = {component}
            if point in self.terminal:
                found.update(self.component[q] for q in self.outgoing[point])
            queue = list(found)
            while queue:
                for dest in self.links[queue.pop()] - found:
                    found.add(dest)
                    queue.append(dest)
            self.cache[component] = frozenset().union(*(self.members[i] for i in found))
        return self.cache[component]


class EntranceAudit:
    """Compare every warp/border source against its own original destinations."""

    def __init__(self, grid, warps, connections, objects, signs, coords=(), *, flags=None, boulders=()):
        w, h = grid[:2]
        self.tiles = {(x, y): grid_tile(grid, (x, y)) for y in range(h) for x in range(w)}
        self.warp_points = set(warps)
        self.entrances = dict(border_entries(grid, connections))
        self.entrances.update((("warp", i, p), p) for i, p in enumerate(warps))
        flags = flags or {}
        self.strength_tiles = strength_corridor(self.tiles, boulders)
        self.interactions = {("coord", i): {p} for i, p in enumerate(coords)}
        for i, (p, facing) in enumerate(signs):
            offsets = DIRECTIONS.values() if facing is None else (DIRECTIONS[facing],)
            self.interactions["sign", i] = {(p[0] - dx, p[1] - dy) for dx, dy in offsets}
        self.stats = dict(entrances=len(self.entrances), directed_pairs=0, baseline_interactions=0, obstacle_states=0)
        self.baseline = []
        self.reachable = set()
        for cleared in cleared_flag_sets(flags.values()):
            self.stats["obstacle_states"] += 1
            active = {i: cells for i, cells in objects.items() if flags.get(i) not in cleared}
            occupied = set().union(*active.values())
            targets = self.interactions.copy()
            targets.update({("object", lid): self.approaches(cells) for lid, cells in active.items()})
            for field_actions in (False, True):
                graph = TravelGraph(self, occupied, field_actions)
                cases, sets = {}, {}
                # Sources in the same reciprocal component share destinations.
                for source, point in self.entrances.items():
                    reached = graph.reached(point)
                    key = graph.component.get(point)
                    if key not in sets:
                        sets[key] = (
                            frozenset(i for i, p in self.entrances.items() if p in reached),
                            {target: approaches - occupied - self.warp_points
                             for target, approaches in targets.items()
                             if reached & (approaches - occupied - self.warp_points)},
                            reached,
                        )
                    cases[source] = sets[key]
                self.baseline.append((occupied, field_actions, cleared, cases))
                if not cleared and field_actions:
                    self.reachable = set().union(*(case[2] for case in cases.values()))
                    self.stats["directed_pairs"] = sum(len(case[0] - {source}) for source, case in cases.items())
                    self.stats["baseline_interactions"] = sum(len(case[1]) for case in cases.values())

    def approaches(self, cells):
        approaches = set()
        for p in cells:
            for delta in DIRECTIONS.values():
                q = shift(p, delta)
                if q not in self.tiles:
                    continue
                if self.tiles[q][1] == 0x80:
                    q = shift(q, delta)
                if q in self.tiles and compatible(self.tiles[p][0] >> 12, self.tiles[q][0] >> 12):
                    approaches.add(q)
        return approaches

    def compare(self, added):
        if overlap := added & self.strength_tiles:
            return None, ("Strength corridor", min(overlap))
        if not added:
            return self.reachable, None
        reachable = set()
        for occupied, field_actions, cleared, cases in self.baseline:
            graph = TravelGraph(self, occupied | added, field_actions)
            checked = set()
            for source, (exits, interactions, old_reach) in cases.items():
                point = self.entrances[source]
                marker = graph.component.get(point), id(old_reach)
                if marker in checked or not old_reach:
                    continue
                checked.add(marker)
                reached = graph.reached(point)
                for target in exits:
                    if self.entrances[target] not in reached:
                        return None, (source, target)
                for target, approaches in interactions.items():
                    if reached.isdisjoint(approaches):
                        return None, (source, target)
                if old_reach - added - reached:
                    return None, (source, "walking area")
                if field_actions and not cleared:
                    reachable.update(reached)
        return reachable, None
