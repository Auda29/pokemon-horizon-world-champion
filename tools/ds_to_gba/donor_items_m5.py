"""M5-only pickup ABI, persistent identity and final-map placement checks."""

from collections import defaultdict
import re

from .donor_placement_m5 import accessible, extent, scene_cells, viewport
from .kanto_living_m5 import neighbors, point
from .m3 import object_event
from .pilot import write_json
from .sinnoh_living_m5 import SinnohTerrain
from .sinnoh_reach_m5 import EntranceAudit, STRENGTH_BOULDERS, compatible, shift

BANKS = {"kanto": range(0x1000, 0x1100), "johto": range(0x1100, 0x1240), "sinnoh": range(0x1240, 0x14C0)}
ITEMFINDER = 0x10FF  # Permanently reserved for the shared receipt, never a map owner.
FIND = "Common_EventScript_FindItem"

# Permanent script-only owners. No map pickup may also claim these bits.
M161_FLAGS = {
    "KANTO_AMULET_COIN": 0x10AB,
    "JOHTO_MT_SILVER": 0x11A2,
    "JOHTO_AMULET_COIN": 0x11A3,
    "JOHTO_CLEANSE_TAG": 0x11A4,
    "SINNOH_FIGHT_AREA": 0x140D,
    "SINNOH_SURVIVAL_AREA": 0x140E,
    "SINNOH_RESORT_AREA": 0x140F,
    "SINNOH_LEAGUE_NORTH": 0x1410,
    "SINNOH_SOOTHE_BELL": 0x1411,
    "SINNOH_CLEANSE_TAG": 0x1412,
}


M164_FLAGS = {
    "KANTO_Seller": 0x10AC,
    "KANTO_Lapras": 0x10AD,
    "KANTO_Dojo": 0x10AE,
    "KANTO_Celadon": 0x10AF,
    "KANTO_Helix": 0x10B0,
    "KANTO_Dome": 0x10B1,
    "KANTO_Amber": 0x10B2,
    "KANTO_Psychic": 0x10B3,
    "KANTO_Mime": 0x10B4,
    "KANTO_Farfetchd": 0x10B5,
    "KANTO_Jynx": 0x10B6,
    "KANTO_Bulbasaur": 0x10B7,
    "KANTO_Charmander": 0x10B8,
    "KANTO_Squirtle": 0x10B9,
    "JOHTO_Mania": 0x11A5,
    "JOHTO_Dratini": 0x11A6,
    "JOHTO_Bill": 0x11A7,
    "JOHTO_MetBill": 0x11A8,
    "JOHTO_Kenya": 0x11A9,
    "JOHTO_Chikorita": 0x11AA,
    "JOHTO_Cyndaquil": 0x11AB,
    "JOHTO_Totodile": 0x11AC,
    "JOHTO_Treecko": 0x11AD,
    "JOHTO_Torchic": 0x11AE,
    "JOHTO_Mudkip": 0x11AF,
    "SINNOH_Drifloon": 0x1413,
    "SINNOH_Spiritomb": 0x1414,
    "SINNOH_Keystone": 0x1415,
    "SINNOH_Bebe": 0x1416,
    "SINNOH_Porygon": 0x1417,
    "SINNOH_Riley": 0x1418,
    "SINNOH_Cynthia": 0x1419,
    "SINNOH_Skull": 0x141A,
    "SINNOH_Armor": 0x141B,
    "SINNOH_Wayward": 0x141C,
    "SINNOH_Abra": 0x141D,
    "SINNOH_Chatot": 0x141E,
    "SINNOH_Haunter": 0x141F,
    "SINNOH_Turtwig": 0x1420,
    "SINNOH_Chimchar": 0x1421,
    "SINNOH_Piplup": 0x1422,
}


M165_FLAGS = {
    **{f"JOHTO_Boulder{i}": 0x11B0 + i for i in range(4)},
    **{f"JOHTO_Drop{i}": 0x11B4 + i for i in range(4)},
    "JOHTO_BasementKey": 0x11B8,
    "JOHTO_Shutter": 0x11B9,
    "JOHTO_Cameras": 0x11BA,
    **{f"JOHTO_Alarm{i}": 0x11BB + i for i in range(5)},
    **{f"JOHTO_Bridge{i}": 0x11C0 + i for i in range(4)},
}


M166_FLAGS = {
    "JOHTO_Miltank": 0x11C4,
    "JOHTO_HiddenPower": 0x11C5,
    **{f"JOHTO_Puzzle{i}": 0x11C6+i for i in range(4)},
    **{f"JOHTO_Reward{i}": 0x11CA+i for i in range(4)},
}


def reserved_flags():
    used = {ITEMFINDER}
    for owner, value in (*M161_FLAGS.items(), *M164_FLAGS.items(), *M165_FLAGS.items(), *M166_FLAGS.items()):
        region = owner.split("_", 1)[0].lower()
        if value in used or value not in BANKS[region]:
            raise ValueError(f"Invalid permanent flag {owner}: {value:#x}")
        used.add(value)
    return used


def install(tree):
    from .world_championship_m5 import replace_once
    flags = tree / "src/event_data.c"
    for signature, action in (
        ("u8 *GetFlagPointer", "return NULL;"),
        ("bool8 FlagGet", "return HorizonSave_GetItemFlag(id);"),
        ("u8 FlagSet", "HorizonSave_SetItemFlag(id, TRUE);\n        return 0;"),
        ("u8 FlagClear", "HorizonSave_SetItemFlag(id, FALSE);\n        return 0;"),
        ("u8 FlagToggle", "return FlagGet(id) ? FlagClear(id) : FlagSet(id);"),
    ):
        anchor = signature + "(u16 id)\n{"
        replace_once(flags, anchor, anchor + """
#ifdef HORIZON_M5_WORLD
    if (HORIZON_IS_ITEM_FLAG(id))
    {
        """ + action + """
    }
#endif""")
    # Reject gaps outside the native array after the M9.4 pointer dispatch.
    anchor = "    if (id == 0)\n        return NULL;"
    replace_once(flags, anchor, """#ifdef HORIZON_M5_WORLD
    if (id >= FLAGS_COUNT && id < SPECIAL_FLAGS_START)
        return NULL;
#endif
""" + anchor)
    for name, calls in (
        ("field_control_avatar", ("gSpecialVar_0x8004",)),
        ("item_use", ("events->bgEvents[i]", "bgEvent[i]")),
    ):
        path = tree / f"src/{name}.c"
        replace_once(path, '#include "global.h"', '''#include "global.h"
#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m5.h"
#define HiddenItemUnavailable HorizonM5_HiddenItemUnavailable
#else
#define HiddenItemUnavailable FlagGet
#endif''')
        for call in calls:
            arg = call if name == "field_control_avatar" else call + ".bgUnion.hiddenItem.hiddenItemId + FLAG_HIDDEN_ITEMS_START"
            replace_once(path, f"FlagGet({arg})", f"HiddenItemUnavailable({arg})")
    (tree / "include/horizon_m15_objects.h").write_text("")


def item_ids(tree):
    """Read the staged M5 Item enum, including legacy aliases and the implicit tail."""
    source = (tree / "include/constants/items.h").read_text().split("ITEMS_COUNT,", 1)[0]
    values = {}
    last = -1
    for name, value in re.findall(r"^    (\w+)(?:\s*=\s*(\w+))?,", source, re.M):
        last = int(value) if value.isdigit() else values[value] if value else last + 1
        values[name] = last
    return dict(values, ITEMS_COUNT=last + 1)


def hidden_word(item, count, flag, quantity, underfoot):
    if not (0 < item < min(count, 2048) and 0 <= flag - 0x1F4 < 8192
            and 1 <= quantity <= 127 and underfoot is False):
        raise ValueError(f"Unrepresentable hidden event {item} {flag:#x} {quantity} {underfoot}")
    return item | ((flag - 0x1F4) << 11) | (quantity << 24)


def assignments(region, manifest, inventory, legacy):
    """The manifest, never traversal order, owns both identity and append order."""
    seen, flags = set(), reserved_flags()
    for name, kind, index, value in manifest:
        key = name, kind, index
        flag = int(value, 16)
        if (key in seen or key not in inventory or flag in flags
                or flag not in BANKS[region] and (kind != "v" or flag not in legacy)):
            raise ValueError(f"Invalid pickup assignment {key} {value}")
        flags.add(flag)
        seen.add(key)
        yield key, flag
    if seen != set(inventory):
        raise ValueError(f"Unassigned donor items {inventory.keys() - seen}")


def strength_lanes(mid, audit):
    # The M14 puzzle reservations cover the actual pushes in open rooms
    # where a theoretical flood also includes released pickups and actors.
    from .johto_parity_m5 import PUSH_LANES
    if mid.startswith("MAP_SINNOH_"):
        from .sinnoh_items_m5 import strength_lanes as sinnoh_lanes
        return sinnoh_lanes(mid, audit)
    return PUSH_LANES.get(mid, audit.strength_tiles)


def check_positions(grid, connections, room, rows, reserved, push=None):
    """Compare every entrance with/without all balls, including cleared field obstacles."""
    mid = room["id"]
    placed = {r["local_id"] for r in rows if "local_id" in r}
    objects = {i: o for i, o in enumerate(room["object_events"], 1)
               if point(o) != (-128, -128) and i not in placed}
    fixed = {i: {point(o)} for i, o in objects.items()}
    moving = set().union(*(extent(o) for o in objects.values() if len(extent(o)) > 1))
    warps = set(map(point, room["warp_events"]))
    signs = [point(e) for e in room["bg_events"] if e["type"] != "hidden_item"]
    coords = list(map(point, room["coord_events"]))
    occupied = set().union(*fixed.values())
    blocked = occupied | moving | warps | set(signs) | set(coords) | reserved
    balls = {point(r) for r in rows if r["kind"] == "v"}
    spots = {point(r) for r in rows}
    if len(spots) != len(rows) or spots & blocked:
        raise ValueError(f"{mid}: duplicate or obstructed item {spots & blocked}")
    rocks = {point(o) for o in objects.values() if o["graphics_id"] in STRENGTH_BOULDERS}
    flags = {i: o["flag"] for i, o in objects.items() if o["flag"] != "0"}
    audit = EntranceAudit(grid, sorted(warps), connections, fixed, [(p, None) for p in signs], coords,
                          flags=flags, boulders=rocks)
    reached, issue = accessible(audit, balls)
    if issue:
        raise ValueError(f"{mid}: blocks {issue}")
    if push:
        lid, stand, dest = push
        origin = point(objects[lid])
        if (origin not in rocks or stand not in reached or dest in blocked | balls or dest not in neighbors(origin)
                or shift(stand, dest) != shift(origin, origin) or audit.tiles[dest][0] & 0xC00
                or not compatible(audit.tiles[origin][0] >> 12, audit.tiles[dest][0] >> 12)
                or any(neighbors(p) & reached for p in balls)):
            raise ValueError(f"{mid}: invalid or bypassed Strength puzzle")
        from .sinnoh_reach_m5 import TravelGraph
        reached = TravelGraph(audit, (occupied - {origin}) | {dest} | balls, True).reached(origin)
    elif balls & strength_lanes(mid, audit):
        raise ValueError(f"{mid}: item on Strength lane")
    for row in rows:
        p = point(row)
        block = audit.tiles[p][0]
        if row["kind"] == "v" and block & 0xC00:
            raise ValueError(f"{mid}: solid item ball {p}")
        ways = neighbors(p) & reached - warps - moving - balls - set(coords) - reserved
        ways = {q for q in ways if compatible(row["elevation"], audit.tiles[q][0] >> 12)}
        if not ways:
            raise ValueError(f"{mid}: no adjacent inspection tile for {p}")
        row["approach"] = min(ways, key=lambda q: (q in occupied, audit.tiles[q][0] >> 12 == 1, q))
        row["solid"] = bool(block & 0xC00)


def project(tree, maps, region, inventory, manifest, legacy_rows, budget, overrides, pushes, *,
            reserved_cells=None, elevations=None, native_scripts=(), aide=None):
    rooms = {r["id"]: r for r in maps.values()}
    terrain = SinnohTerrain(tree, maps, {})
    constants = item_ids(tree)
    legacy = {row["flag_id"]: row for row in legacy_rows}
    by_map, changes = defaultdict(list), defaultdict(set)
    visible, hidden = [], []
    for key, flag in assignments(region, manifest, inventory, legacy):
        name, kind, index = key
        source = inventory[key]
        mid, item = source["map"], source["item"]
        room = rooms[mid]
        events = room["object_events"]
        x, y = overrides.get((mid, point(source)), point(source))
        elev = source["elevation"]
        if kind == "v" and (x, y) != point(source):
            grid = terrain.grid(room["layout"])
            elev = grid[2][y * grid[0] + x] >> 12
        elev = (elevations or {}).get(key, elev)
        row = dict(map=mid, donor_map=name, kind=kind, index=index, flag_id=flag, item=item,
                   x=x, y=y, elevation=elev, quantity=source["quantity"])
        if (x, y) != point(source):
            row["original"] = point(source)
        item_id = constants[item]
        if kind == "v":
            if not (0 < item_id < constants["ITEMS_COUNT"] and 1 <= row["quantity"] <= 15):
                raise ValueError(key)
            event = object_event(x, y, "ITEM_BALL", FIND)
            event.update(elevation=elev, trainer_sight_or_berry_tree_id=item, flag=str(flag),
                         movement_range_x=row["quantity"] if row["quantity"] > 1 else 0)
            if flag in legacy:
                old = legacy.pop(flag)
                lid = old["local_id"]
                if (old["map"] != mid or (old["item"] != item and point(old) != (x, y))
                        or events[lid-1]["flag"] != old["flag"] or events[lid-1]["script"] != old["script"]
                        or point(events[lid-1]) != point(old)):
                    raise ValueError(f"{mid}: wrong legacy owner {flag}")
                event["flag"] = old["flag"]
                if flag in native_scripts:
                    if old["item"] != item or row["quantity"] != 1:
                        raise ValueError(f"{mid}: native pickup reward changed")
                    event.update(script=old["script"], trainer_sight_or_berry_tree_id="0")
                events[lid-1] = event
            else:
                events.append(event)
                lid = len(events)
            changes[mid].add(lid)
            row.update(local_id=lid, **event)
            visible.append(row)
        else:
            event = dict(type="hidden_item", x=x, y=y, elevation=elev, item=item, flag=str(flag),
                         quantity=row["quantity"], underfoot=False)
            hidden_word(item_id, constants["ITEMS_COUNT"], flag, event["quantity"], event["underfoot"])
            if any(point(e) == (x, y) for e in room["bg_events"]):
                raise ValueError(f"{mid}: occupied background event {(x, y)}")
            room["bg_events"].append(event)
            row.update(event)
            hidden.append(row)
        by_map[mid].append(row)
    for old in legacy.values():
        mid, lid = old["map"], old["local_id"]
        obj = rooms[mid]["object_events"][lid-1]
        if obj["flag"] != old["flag"] or obj["script"] != old["script"] or point(obj) != point(old):
            raise ValueError(f"{mid}: protected local ID {lid}")
        obj.update(x=-128, y=-128, script="NULL", trainer_sight_or_berry_tree_id="0", movement_range_x=0)
        changes[mid].add(lid)
    if aide:
        mid = aide["map"]
        events = rooms[mid]["object_events"]
        if len(events) + 1 != aide["local_id"]:
            raise ValueError(f"{mid}: unexpected Itemfinder aide slot")
        events.append({k: v for k, v in aide.items() if k not in ("map", "local_id")})
        changes[mid].add(aide["local_id"])
        by_map[mid].append(dict(aide, kind="v"))
    reserved = scene_cells()
    for mid, cells in (reserved_cells or {}).items():
        reserved.setdefault(mid, set()).update(cells)
    for mid, rows in by_map.items():
        room = rooms[mid]
        connections = [(e["direction"], e["offset"], terrain.grid(rooms[e["map"]]["layout"]))
                       for e in room["connections"] or ()]
        check_positions(terrain.grid(room["layout"]), connections, room, rows, reserved.get(mid, set()), pushes.get(mid))
    peaks = dict(palette_peak=max(budget(tree, maps).values()),
                 viewport_peak=max(viewport(r["object_events"]) for r in rooms.values()),
                 template_peak=max(len(r["object_events"]) for r in rooms.values()))
    if peaks["palette_peak"] > 14 or peaks["viewport_peak"] > 16 or peaks["template_peak"] > 64:
        raise ValueError(peaks)
    for mid in sorted(changes.keys() | by_map.keys()):
        room = rooms[mid]
        write_json(tree / "data/maps" / room["name"] / "map.json", room)
    path = tree / "include/horizon_m15_objects.h"
    prior = set(re.findall(r"\{(\w+),", path.read_text()))
    if prior & changes.keys():
        raise ValueError(f"Duplicate M15 object mask: {prior & changes.keys()}")
    with path.open("a") as header:
        for mid, lids in sorted(changes.items()):
            header.write(f"    {{{mid}, 0x{sum(1 << (i-1) for i in lids):X}ULL}},\n")
    return dict(visible=visible, hidden=hidden, retired=sorted(legacy), **peaks)
