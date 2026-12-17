"""M5 post-overlay placement and save compatibility constraints."""
import re

from .sinnoh_living_m5 import SinnohTerrain
from .sinnoh_reach_m5 import EntranceAudit, TravelGraph, STRENGTH_BOULDERS, shift
from .kanto_living_m5 import DIRECTIONS, point, neighbors


# Keep the entire M12.2 lane (including retreat sides) free, even when
# the story flag would hide the temporary cast. Coordinates are map-local.
def scene_cells():
    def row(y, lo, hi):
        return {(x, y) for x in range(lo, hi + 1)}

    def col(x, lo, hi):
        return {(x, y) for y in range(lo, hi + 1)}

    triggers = {
        "JOHTO_VICTORY_ROAD_GATEHOUSE": {(11, 14), (10, 6), (11, 6), (7, 7), (14, 7), (20, 8), (21, 8)},
        "JOHTO_MAHOGANY_TOWN": col(30, 12, 14),
        "JOHTO_BLACKTHORN_CITY": {(26, 13)},
        "JOHTO_TIN_TOWER_1F": {(9, 4), (9, 5)},
        "JOHTO_ROCKET_HQ_B2F": row(19, 14, 16),
        "JOHTO_AZALEA_TOWN": col(11, 16, 17),
        "JOHTO_BURNED_TOWER_1F": row(12, 15, 17) | {(24, 10)},
        "JOHTO_VICTORY_ROAD_3F": row(7, 27, 29),
        "SINNOH_SPEAR_PILLAR": row(30, 13, 15) | {(14, 32)},
        "SINNOH_POKEMON_LEAGUE_NORTH_POKECENTER_1F": row(2, 9, 10),
        "SINNOH_SNOWPOINT_CITY": row(8, 16, 17),
        "SINNOH_ROUTE_205_SOUTH": row(66, 14, 16),
        "SINNOH_VALOR_LAKEFRONT": col(52, 57, 61) | {(52, 39)},
        "SINNOH_JUBILIFE_CITY": row(4, 47, 52),
        "SINNOH_ETERNA_FOREST": row(79, 16, 17) | col(69, 26, 27),
        "SINNOH_GALACTIC_HQ_4F": row(12, 9, 10),
        "SINNOH_GALACTIC_HQ_CONTROL_ROOM": row(11, 9, 10),
        "SINNOH_FLOAROMA_MEADOW": row(48, 10, 11),
        "SINNOH_ROUTE_206_CYCLING_ROAD_NORTH_GATE": {(4, 7)},
        "SINNOH_ROUTE_206_CYCLING_ROAD_SOUTH_GATE": row(3, 4, 5),
        "SINNOH_ROUTE_203": col(2, 19, 22),
        "SINNOH_HEARTHOME_CITY": col(52, 43, 46),
        "SINNOH_PASTORIA_CITY": row(28, 14, 16) | {(15, 27)},
        "SINNOH_CANALAVE_CITY": col(14, 24, 26),
    }
    if sum(map(len, triggers.values())) != 76:
        raise ValueError("M12.2 trigger count changed")
    extra = {
        "JOHTO_VICTORY_ROAD_GATEHOUSE": row(8, 18, 19),
        "JOHTO_ROCKET_HQ_B2F": {(15, 17)},
        "JOHTO_VICTORY_ROAD_3F": {(28, 5)},
        "SINNOH_SPEAR_PILLAR": col(14, 23, 30),
        "SINNOH_POKEMON_LEAGUE_NORTH_POKECENTER_1F": col(9, 3, 6) | col(10, 3, 6),
        "SINNOH_ETERNA_FOREST": {(17, 77), (69, 25)},
        "SINNOH_GALACTIC_HQ_4F": col(10, 7, 12),
        "SINNOH_GALACTIC_HQ_CONTROL_ROOM": col(11, 8, 11),
        "SINNOH_FLOAROMA_MEADOW": {(10, 46)},
        "SINNOH_ROUTE_203": {(4, 20)},
        "SINNOH_CANALAVE_CITY": {(11, 24)},
    }
    return {"MAP_" + key: cells.union(extra.get(key, ()), *(neighbors(p) for p in cells))
            for key, cells in triggers.items()}


def freeze_prefix(tree, before, changes, header="horizon_m83_kanto_objects.h"):
    """Resolve relative counts once against the pre-projection map inventory."""
    path = tree / "include" / header
    starts = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"case (\w+): return (count - )?(\d+);", line.strip())
        if not match:
            raise ValueError(f"{header}: unknown append boundary {line}")
        mid, relative, n = match.groups()
        start = len(before[mid]) - int(n) if relative else int(n)
        if mid in starts or not 0 <= start <= len(before[mid]):
            raise ValueError(f"{mid}: incompatible append boundary")
        starts[mid] = start
    for mid in changes:
        starts.setdefault(mid, len(before[mid]))
    masks = {}
    output = tree / "include/horizon_m14_objects.h"
    if output.exists():
        for line in output.read_text().splitlines():
            case = re.fullmatch(r"    \{(\w+), 0x[0-9A-F]+ULL\},", line)
            if not case or case[1] in masks:
                raise ValueError(f"Invalid or duplicate donor mask: {line}")
            masks[case[1]] = line
    for mid, lids in sorted(changes.items()):
        if mid in masks:
            raise ValueError(f"{mid}: duplicate donor map")
        if not lids or min(lids) < 1 or max(lids) > 64:
            raise ValueError(f"{mid}: refresh mask overflow")
        masks[mid] = f"    {{{mid}, 0x{sum(1 << (i-1) for i in lids):X}ULL}},"
    path.write_text("".join(f"    case {mid}: return {i};\n" for mid, i in sorted(starts.items())))
    output.write_text("".join(masks[mid] + "\n" for mid in sorted(masks)))
    return starts


def extent(obj):
    x, y = point(obj)
    move = obj["movement_type"].removeprefix("MOVEMENT_TYPE_")
    if not move.startswith(("WALK_", "WANDER_")):
        return {point(obj)}
    rx, ry = obj["movement_range_x"], obj["movement_range_y"]
    if move.endswith(("UP_AND_DOWN", "DOWN_AND_UP")):
        rx = 0
    if move.endswith(("LEFT_AND_RIGHT", "RIGHT_AND_LEFT")):
        ry = 0
    return {(x + i, y + j) for i in range(-rx, rx+1) for j in range(-ry, ry+1)}


def viewport(objects):
    # Count one live slot per actor, even if several patrol cells are visible.
    areas = [extent(obj) for obj in objects if point(obj) != (-128, -128)]
    cells = set().union(*areas)
    return 2 + max((sum(any(x <= u < x+20 and y <= v < y+17 for u, v in area) for area in areas)
                    for x in {p[0] for p in cells} for y in {p[1] for p in cells}), default=0)


def accessible(audit, occupied, moving=None):
    """Preserve each directed exit and interaction. Empty dead ends are not targets."""
    reached = set()
    for base, field, cleared, cases in audit.baseline:
        graph = TravelGraph(audit, base | occupied, field)
        checked = set()
        for source, (exits, interactions, old) in cases.items():
            pos = audit.entrances[source]
            marker = graph.component.get(pos), id(old)
            if marker in checked or not old:
                continue
            checked.add(marker)
            now = graph.reached(pos)
            if any(audit.entrances[k] not in now for k in exits):
                return None, (source, "exit")
            for key, ways in interactions.items():
                if key != ("object", moving) and not ways & now:
                    return None, (source, key)
            if field:
                reached.update(now)
    return reached, None


def validate(tree, maps, before, changes, actors, budget, *, project_residents=False, stoppers=(), push_lanes=None,
             pushes=None, reserved_cells=None):
    terrain = SinnohTerrain(tree, maps, {})
    rooms = {room["id"]: room for room in maps.values()}
    palettes = budget(tree, maps)
    peaks = {mid: viewport(room["object_events"]) for mid, room in rooms.items()}
    for metric, counts, limit in (("palette", palettes, 14), ("viewport", peaks, 16)):
        worst = max(counts, key=counts.get)
        if counts[worst] > limit:
            raise ValueError(f"{worst}: {metric} budget exceeded ({counts[worst]} > {limit})")
    reserved = scene_cells()
    for mid, cells in (reserved_cells or {}).items():
        reserved.setdefault(mid, set()).update(cells)
    clamped, pairs = [], 0
    for mid, lids in changes.items():
        room = rooms[mid]
        events = room["object_events"]
        if len(events) > 64 or any(obj != events[i-1] for i, obj in enumerate(before[mid], 1) if i not in lids):
            raise ValueError(f"{mid}: released object prefix changed")
        rows = [r for r in actors if r["map"] == mid]
        if not rows:
            continue
        fixed = {i: {point(e)} for i, e in enumerate(events, 1) if i not in lids or not project_residents and e["trainer_type"] == "TRAINER_TYPE_NONE"
                 and e["script"] != "NULL"}
        grid = terrain.grid(room["layout"])
        connections = [(e["direction"], e["offset"], terrain.grid(rooms[e["map"]]["layout"]))
                       for e in room["connections"] or ()]
        warps = [point(e) for e in room["warp_events"]]
        boulders = {point(e) for e in events if e["graphics_id"] in STRENGTH_BOULDERS}
        audit = EntranceAudit(grid, warps, connections, fixed, [(point(e), None) for e in room["bg_events"]],
                              [point(e) for e in room["coord_events"]], boulders=boulders,
                              flags={i: events[i-1]["flag"] for i in fixed if events[i-1]["flag"] != "0"})
        # Also compare the post-push state. Some Victory Road trainers
        # can only be approached after pushing from the entrance side.
        if mid in (pushes or {}):
            lid, stand, dest = pushes[mid]
            origin = point(events[lid-1])
            if (origin not in boulders or stand not in audit.reachable or dest in set().union(*fixed.values())
                    or dest not in neighbors(origin) or audit.tiles[dest][0] & 0xC00
                    or shift(stand, dest) != shift(origin, origin)):
                raise ValueError(f"{mid}: illegal Strength push")
            pushed = EntranceAudit(grid, warps, connections, {**fixed, lid: {dest}},
                                   [(point(e), None) for e in room["bg_events"]],
                                   [point(e) for e in room["coord_events"]]+[stand],
                                   flags={i: events[i-1]["flag"] for i in fixed if events[i-1]["flag"] != "0"})
            audit.baseline.extend(pushed.baseline)
            reserved.setdefault(mid, set()).update((stand, dest))
        pairs += audit.stats["directed_pairs"]
        anchors = {point(r) for r in rows if project_residents or "id" in r}
        occupied = set().union(*fixed.values())
        if anchors & occupied or len(anchors) != sum(project_residents or "id" in r for r in rows):
            raise ValueError(mid)
        reached, error = accessible(audit, anchors)
        if error:
            raise ValueError(f"{mid}: blocked directed path {error}")
        # On released puzzle maps reserve the actual push lanes. The general
        # strength flood can cover a whole open room, including legacy NPCs.
        lanes = (push_lanes or {}).get(mid, audit.strength_tiles)
        blocked = set(warps) | lanes | {point(e) for e in room["coord_events"]}
        blocked.update(reserved.get(mid, ()))
        for p in warps:
            ways = neighbors(p) & audit.reachable - set(warps)
            if len(ways) == 1:
                blocked.update(ways)
        if anchors & blocked:
            raise ValueError(f"{mid}: blocked cells {anchors & blocked}")
        # Treat patrols as occupying their entire swept area. Reduce the
        # radius before falling back to the original initial facing.
        taken = set(anchors)
        at_rest = reached
        protected = blocked | set().union(*(neighbors(p) for p in warps))
        for r in rows:
            p = point(r)
            if (audit.tiles[p][0] & 0xC00 and (mid, p) not in stoppers) or p in blocked:
                raise ValueError(f"{mid}: blocked actor at {p}")
            if len(extent(r)) == 1:
                continue
            rx, ry = r["movement_range_x"], r["movement_range_y"]
            for limit in range(max(rx, ry), 0, -1):
                update = dict(movement_range_x=min(rx, limit), movement_range_y=min(ry, limit))
                cells = extent(dict(r, **update)) - {p}
                if cells & protected:
                    continue
                extra = {q for q in cells if q in audit.tiles and not audit.tiles[q][0] & 0xC00}
                _, issue = accessible(audit, taken | extra, r["local_id"])
                if not issue:
                    taken.update(extra)
                    break
            else:
                face = re.search(r"_(LEFT|RIGHT|UP|DOWN)(?:_|$)", r["movement_type"])
                direction = face[1] if face else "DOWN"
                update = dict(movement_type="MOVEMENT_TYPE_FACE_" + direction, movement_range_x=0, movement_range_y=0)
            if any(r[k] != v for k, v in update.items()):
                clamped.append([mid, r["local_id"]])
                events[r["local_id"]-1].update(update)
                r.update(update)
        for r in rows:
            p = point(r)
            ways = audit.approaches({p}) & at_rest - set(warps)
            if not ways:
                raise ValueError(f"{mid}: no interaction at {p}")
            if project_residents or "id" in r:
                facing = DIRECTIONS.get(r["movement_type"].removeprefix("MOVEMENT_TYPE_FACE_"))
                front = shift(p, facing) if facing else None
                r["approach"] = front if front in ways else min(ways)
    return dict(viewport_peak=max(peaks.values()), palette_peak=max(palettes.values()), clamped=clamped,
                directed_pairs=pairs)
