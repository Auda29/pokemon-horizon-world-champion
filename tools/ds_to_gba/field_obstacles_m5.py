"""M5 field objects. Never insert an actor into a released template array."""

from collections import defaultdict, deque
import json
from pathlib import Path
import tempfile

from . import johto_hns_m5 as hns, sinnoh_morti_m5 as morti
from .johto_hns_map import JOHTO_HNS_MAPS
from .m3 import object_event
from .pilot import write_json

CUT, SMASH, PUSH, POOL = ("EventScript_" + s for s in ("CutTree", "RockSmash", "StrengthBoulder", "Whirlpool"))
GRAPHICS = {CUT: "CUTTABLE_TREE", SMASH: "BREAKABLE_ROCK", PUSH: "PUSHABLE_BOULDER",
            POOL: "HORIZON_M93_WHIRLPOOL"}

# Only use matching donor actions. A honey tree has Cut graphics, for example.
REPAIR = set("""
ETERNA_CITY OREBURGH_MINE_B2F ETERNA_FOREST MT_CORONET_2F MT_CORONET_4F_ROOMS_1_AND_2
MT_CORONET_1F_TUNNEL_ROOM OREBURGH_GATE_1F OREBURGH_GATE_B1F WAYWARD_CAVE_1F
ROUTE_206 ROUTE_208 ROUTE_209 ROUTE_210_NORTH ROUTE_211_WEST ROUTE_211_EAST
ROUTE_212_NORTH ROUTE_212_SOUTH ROUTE_213 ROUTE_214 ROUTE_215 ROUTE_222
MT_CORONET_B1F VICTORY_ROAD_2F RAVAGED_PATH
""".split())
JOHTO = """
Route29 Route30 Route31 VioletCity Route32 Route35 Route40 Route42 CianwoodCity NationalPark
BurnedTower_B1F WhirlIslands_B1F VictoryRoad_1F VictoryRoad_2F VictoryRoad_3F
CianwoodCity_Gym DragonsDen_1F
""".split()
SINNOH = """
SnowpointTemple_B2F SnowpointTemple_B4F Route225 Route228 Route229 Route230
TurnbackCave_Room1 TurnbackCave_Room2 TurnbackCave_Room3
""".split()

# Keep both cross aisles, all four approaches and the Max Revive at (7,11).
TURNBACK = {
    "TurnbackCave_Room2": {(10, 4), (14, 4), (7, 5), (17, 5), (12, 7), (6, 12),
                           (18, 12), (12, 17), (7, 19), (17, 19), (10, 20)},
    "TurnbackCave_Room3": {(6, 7), (18, 7), (10, 8), (14, 8), (8, 10), (16, 10),
                           (8, 14), (16, 14), (10, 16), (14, 16), (6, 17), (18, 17)},
}
# Keep the existing Pearl. In Chuck's gym the waterfall channel is a single
# tile wide. Put the pushables on the three side ledges and keep the switch
# and central staircase free even if the player doesn't have Strength.
ADJUST = {
    # The ported ice sheets have no dry central stops. Align with the
    # entry lanes so a slide ends within reach of each field action.
    "SnowpointTemple_B2F": {(10, 13): (13, 13)},
    "SnowpointTemple_B4F": {(6, 18): (5, 18)},
    "Route40": {(13, 14): (12, 14)},
    "CianwoodCity_Gym": {(10, 8): (8, 8), (10, 4): (7, 4), (10, 6): (12, 6),
                         (11, 2): (11, 6), (9, 2): (9, 6)},
}
RESIDENTS = {
    "OREBURGH_GATE_1F": (9, (7, 21), (6, 18)),
    "OREBURGH_GATE_B1F": (11, (35, 19), (32, 17)),
    "ROUTE_211_EAST": (8, (14, 6), (10, 7)),
}


def point(o):
    return o["x"], o["y"]


def donor_actions(data):
    return [(o["script"], *point(o)) for o in data["object_events"] if o["script"] in GRAPHICS
            and (o["script"] != POOL or "WHIRLPOOL" in o["graphics_id"])]


def match_legacy(name, events, donor):
    """Match the original slots before the living-world pass adds trainers/items.

    Apply the plan after that pass, so its placement seeds, local IDs and
    original entrance census remain identical to those of released saves.
    """
    slots = defaultdict(deque)
    for lid, obj in enumerate(events, 1):
        if obj["script"] in GRAPHICS:
            slots[obj["script"]].append(lid)
    plan = [(slots[action].popleft() if slots[action] else None, action, x, y)
            for action, x, y in donor_actions(donor)]
    if any(slots.values()):
        raise ValueError(f"{name}: unmatched original obstacle {slots}")
    return plan


def extra_actions():
    for region, names, module, repo, commit, extract in (
        ("Sinnoh", SINNOH, morti, morti._locate_morti_donor_repo, morti.MORTI_COMMIT, morti.extract_morti_archive),
        ("Johto", JOHTO, hns, hns._locate_hns_donor_repo, hns.HNS_COMMIT, hns.extract_hns_archive),
    ):
        paths = {n: "data/maps/" + (n if region == "Sinnoh" else JOHTO_HNS_MAPS.get(n, n+"_hns"))
                 + "/map.json" for n in names}
        with tempfile.TemporaryDirectory() as work:
            root = extract(repo(module._REPO_ROOT), commit, Path(work), sorted(paths.values()))
            for n, path in paths.items():
                actions = donor_actions(json.loads((root / path).read_text()))
                yield region + "_" + n, [(None, a, *ADJUST.get(n, {}).get((x, y), (x, y)))
                                          for a, x, y in actions if n not in TURNBACK or (x, y) in TURNBACK[n]]


def peak(points):
    # TrySpawnObjectEvents uses inclusive [-9,+10] x [-7,+9] relative to
    # the player. A maximum always has a point on its left and top edges.
    return max(sum(x <= i < x+20 and y <= j < y+17 for i, j in points)
               for x, _ in points for _, y in points)


def install(tree, report, budget):
    plans = {"Sinnoh_"+n: p for n, p in report["sinnoh_polish"].pop("field_plans").items()}
    plans.update(extra_actions())
    plans.update(Johto_IlexForest=[], Johto_Route41=[])
    layouts = {l["id"]: l for l in json.loads((tree / "data/layouts/layouts.json").read_text())["layouts"]}
    rooms, changes, masks = {}, {}, []
    for name, plan in sorted(plans.items()):
        path = tree / "data/maps" / name / "map.json"
        room = rooms[name] = json.loads(path.read_text())
        mid, key = room["id"], name.split("_", 1)[1]
        objects = room["object_events"]
        count = len(objects)
        layout = layouts[room["layout"]]
        w, h = layout["width"], layout["height"]
        cells = morti._read_u16_grid(tree / layout["blockdata_filepath"], w, h)
        before = {i: o.copy() for i, o in enumerate(objects, 1)}
        # The M4 projection is a frozen prefix. Complete it from Morti here,
        # after all released actors. Only removed objects need hide flags.
        used = {o["flag"] for o in objects if o["script"] != PUSH}
        # Map-local flags. Reserve 5/7 for story staging, D/F for
        # Lapras/Eusine and E for the follower. Only Ravaged Path needs
        # more than 16 flags. Its rocks can share other maps' local flags.
        free = (f"FLAG_TEMP_{i:X}" for i in (*range(16, 32), 6, *range(8, 13), 4, 3, 2, 1)
                if f"FLAG_TEMP_{i:X}" not in used)
        if key in RESIDENTS:
            lid, old, (x, y) = RESIDENTS[key]
            if point(objects[lid-1]) != old:
                raise ValueError(f"{name}: resident {lid} moved")
            objects[lid-1].update(x=x, y=y, elevation=cells[y*w+x] >> 12 or 3)
        if key in ("IlexForest", "Route41"):
            for o in objects:
                if o["script"] in ("HorizonM4_CutTree", POOL):
                    o["flag"] = next(free)
        for lid, action, x, y in plan:
            if lid is None:
                obj = object_event(x, y, GRAPHICS[action], action)
                obj["flag"] = "0" if action == PUSH else next(free)
                objects.append(obj)
            else:
                obj = objects[lid-1]
                if obj["script"] != action:
                    raise ValueError(f"{name}: changed local ID {lid}")
                if action == PUSH:
                    obj["flag"] = "0"
            obj.update(x=x, y=y, elevation=cells[y*w+x] >> 12 or 3)
        # Fixed-facing movement pauses the sprite on frame zero. Let the
        # Whirlpool's animation loop run while the obstacle stays in place.
        for obj in objects:
            if obj["script"] == POOL:
                obj["movement_type"] = "MOVEMENT_TYPE_NONE"
        points = list(map(point, objects))
        occupied = {point(e) for k in ("warp_events", "bg_events", "coord_events") for e in room[k]}
        high = peak(points)
        if high > (12 if key in TURNBACK else 14) or len(objects) > 32:
            raise ValueError(f"{name}: unsafe viewport {high}")
        rows = []
        mask = 0
        for lid, obj in enumerate(objects, 1):
            old = before.get(lid)
            if old == obj:
                continue
            x, y = point(obj)
            if points.count((x, y)) != 1 or (x, y) in occupied or cells[y*w+x] & 0xC00:
                raise ValueError(f"{name}: blocked field object {lid} at {x},{y}")
            mask |= 1 << (lid-1)
            rows.append(dict(local_id=lid, old=old, **obj))
            for section in ("sinnoh_living", "johto_living", "johto_m93"):
                for entry in report[section].get("actors", []) + report[section].get("whirlpools", []):
                    if entry["map"] == mid and entry["local_id"] == lid:
                        entry.update(obj)
            if obj["script"] == "HorizonSinnoh_GiftRockSmash":
                for field, tag in (("story_actors", "GiftRockSmash"), ("actors_by_map_script", mid+":"+obj["script"])):
                    report["sinnoh_polish"][field][tag].update(x=x, y=y)
        changes[mid] = dict(prefix=count, objects=rows, peak=high)
        masks.append(f"    case {mid}: return 0x{mask:X}u;")
        write_json(path, room)
    (tree / "include/horizon_m123_objects.h").write_text("\n".join(masks)+"\n")
    palettes = budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError(f"Field obstacle palette overflow: {palettes}")
    for section in ("sinnoh_living", "johto_living", "johto_story", "johto_m92", "johto_m93",
                    "sinnoh_m94a", "sinnoh_m94b", "kanto_legendaries"):
        table = report[section]["obj_palettes"]
        table.update({k: v for k, v in palettes.items() if k in table})
    return changes
