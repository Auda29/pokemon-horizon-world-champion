"""Private M5 conversion of the pinned Morti pickup templates and BG events."""

from collections import Counter
from pathlib import Path

from .donor_items_m5 import FIND, ITEMFINDER, project
from .donor_parity_m5 import Labels, archive, digest
from .kanto_living_m5 import Dialogue, point, read
from .m3 import object_event
from .pilot import append, write_json
from .rock_climb_m5 import RUNS, course
from .sinnoh_m94_expansion import FLAGS
from .sinnoh_m94b_battlezone import FLAGS as BATTLE_ZONE_FLAGS
from .sinnoh_morti_m5 import MORTI_LAYOUT_CROPS
from .sinnoh_parity_m5 import SOURCES, RETAINED_HORIZON_SINNOH_MAPS

MANIFEST = Path(__file__).with_name("sinnoh_m15_items.json")
PATHS = ("data/maps", "data/scripts")
SPECIAL = {"ITEM_HM05", "ITEM_HM08", "ITEM_ADAMANT_ORB", "ITEM_LUSTROUS_ORB", "ITEM_ODD_KEYSTONE"}
# Numeric Morti TMs use the Sinnoh numbering. Only the first 50 agree with
# the cartridge. In particular 51+ cannot index the appended Gym machines.
NAMED = dict(U_TURN=89, THIEF=46, BLIZZARD=14, THUNDER=25, FIRE_BLAST=38, DRAGON_CLAW=2,
             ROCK_POLISH=69, SUBSTITUTE=90, ROCK_TOMB=39, WATER_PULSE=3, BULLET_SEED=9,
             STEEL_WING=47, GIGA_DRAIN=19, SHADOW_BALL=30, PSYCHIC=29, TAUNT=12, SUNNY_DAY=11,
             TOXIC=6, POISON_JAB=84, SILVER_WIND=62, AERIAL_ACE=40, ROAR=5, SHOCK_WAVE=34,
             ICE_BEAM=13, HAIL=7, X_SCISSOR=81, RAIN_DANCE=18, ENERGY_BALL=53, SANDSTORM=37,
             THUNDERBOLT=24, DREAM_EATER=85)
PROTECTED = {1, 2, 3, 6, 13, 19, 23, 26, 30, 34, 38, 39, 40, 50, 89}
OVERRIDES = {
    ("CelesticTown", "v", 4): (24, 22),  # actor
    ("EternaForest", "h", 3): (64, 7),  # approach
    ("FloaromaMeadow", "v", 4): (19, 25),  # actor
    ("FloaromaMeadow", "v", 5): (48, 38),  # actor
    ("GalacticHQ_1F", "v", 3): (52, 14),  # actor
    ("GalacticHQ_1F", "v", 4): (16, 6),  # actor
    ("GalacticHQ_3F", "v", 5): (37, 13),  # solid
    ("GalacticHQ_Laboratory", "v", 1): (6, 9),  # actor
    ("HearthomeCity", "h", 10): (20, 10),  # approach
    ("IronIsland_B2F_Left", "v", 9): (36, 15),  # elev
    ("IronIsland_B2F_Left", "v", 14): (38, 35),  # elev
    ("IronIsland_B2F_Left", "h", 1): (33, 35),  # approach
    ("LakeAcuity_LowWater", "v", 1): (36, 6),  # actor
    ("LakeValor_Drained", "v", 4): (38, 36),  # approach
    ("MtCoronet_1F_North_Room1", "v", 12): (15, 23),  # actor
    ("MtCoronet_1F_North_Room1", "v", 13): (28, 27),  # strength
    ("MtCoronet_1F_North_Room1", "v", 15): (15, 27),  # strength
    ("MtCoronet_1F_North_Room1", "h", 4): (7, 33),  # approach
    ("MtCoronet_1F_North_Room1", "h", 5): (16, 48),  # approach
    ("MtCoronet_2F", "v", 1): (4, 34),  # actor
    ("MtCoronet_2F", "v", 2): (23, 38),  # actor
    ("MtCoronet_B1F", "v", 19): (17, 18),  # strength
    ("MtCoronet_B1F", "v", 22): (26, 18),  # strength
    ("MtCoronet_B1F", "v", 23): (26, 31),  # strength
    ("MtCoronet_B1F", "v", 24): (7, 54),  # strength
    ("OldChateau_DiningRoom", "v", 1): (3, 2),  # actor
    ("OldChateau_DiningRoom", "h", 1): (2, 2),  # approach
    ("OreburghGate_B1F", "v", 3): (11, 21),  # approach
    ("OreburghMine_B1F", "v", 3): (18, 3),  # actor
    ("PastoriaCity", "v", 8): (51, 27),  # actor
    ("PokemonMansion_MaidsRoom", "v", 1): (5, 4),  # actor
    ("RavagedPath", "v", 30): (20, 35),  # interaction
    ("ResortArea", "h", 2): (32, 16),  # approach
    ("Route225", "v", 17): (3, 83),  # approach
    ("Route225", "v", 21): (2, 19),  # approach
    ("Route226", "v", 6): (18, 22),  # solid
    ("Route230", "h", 3): (50, 10),  # approach
    ("Route207", "h", 8): (50, 13),  # approach
    ("Route208", "h", 5): (8, 20),  # approach
    ("Route209", "v", 16): (49, 8),  # approach
    ("Route210_North", "v", 19): (78, 9),  # approach
    ("Route210_North", "h", 3): (69, 7),  # climb
    ("Route210_North", "h", 4): (45, 5),  # approach
    ("Route210_South", "v", 13): (24, 53),  # approach
    ("Route211_East", "v", 14): (21, 8),  # strength
    ("Route212_South", "v", 27): (103, 5),  # approach
    ("Route212_South", "v", 29): (109, 8),  # interaction
    ("Route213", "v", 25): (74, 12),  # approach
    ("Route214", "h", 4): (31, 39),  # approach
    ("Route220", "h", 1): (20, 25),  # approach
    ("Route222", "v", 17): (80, 18),  # approach
    ("Route222", "h", 7): (45, 8),  # approach
    ("SnowpointCity", "v", 2): (20, 56),  # actor
    ("SnowpointTemple_B3F", "h", 1): (13, 8),  # approach
    ("SolaceonRuins_Room7", "v", 1): (4, 10),  # actor
    ("SolaceonTown", "v", 7): (42, 31),  # actor
    ("SolaceonTown", "v", 8): (48, 21),  # approach
    ("StarkMountain", "v", 3): (26, 9),  # solid
    ("StarkMountain_Room1", "v", 3): (27, 18),  # strength
    ("StarkMountain_Room1", "v", 4): (20, 8),  # strength
    ("StarkMountain_Room2_East", "v", 11): (1, 49),  # approach
    ("StarkMountain_Room2_East", "v", 12): (20, 4),  # interaction
    ("StarkMountain_Room2_West", "v", 8): (13, 75),  # solid
    ("StarkMountain_Room2_West", "h", 1): (10, 49),  # approach
    ("StarkMountain_Room2_West", "h", 2): (15, 74),  # approach
    ("SunyshoreCity", "v", 6): (55, 36),  # actor
    ("SunyshoreCity", "h", 4): (31, 21),  # approach
    ("SunyshoreCity", "h", 5): (62, 48),  # approach
    ("ValorLakefront", "v", 1): (38, 15),  # actor
    ("ValorLakefront", "v", 2): (38, 48),  # approach
    ("ValorLakefront", "h", 3): (49, 43),  # approach
    ("VeilstoneCity", "v", 10): (14, 36),  # actor
    ("VeilstoneCity", "v", 11): (33, 10),  # actor
    ("VeilstoneCity", "v", 12): (16, 10),  # actor
    ("VeilstoneCity_GalacticWarehouse", "v", 1): (7, 4),  # actor
    ("SinnohVictoryRoad_1F", "v", 8): (20, 53),  # climb
    ("SinnohVictoryRoad_1F", "v", 10): (20, 33),  # climb
    ("SinnohVictoryRoad_2F", "v", 7): (15, 20),  # approach
    ("SinnohVictoryRoad_2F", "v", 8): (22, 25),  # strength
    ("SinnohVictoryRoad_2F", "h", 1): (22, 34),  # approach
    ("SinnohVictoryRoad_2F", "h", 2): (21, 25),  # approach
    ("Route211_East", "v", 13): (8, 1),  # strength
    ("SnowpointTemple_B4F", "v", 1): (15, 6),  # strength
    ("SnowpointTemple_B1F", "v", 1): (3, 5),  # native
}
ELEVATIONS = {
    ("IronIsland_B1F_Left", "v", 2): 4,
    ("IronIsland_B2F_Left", "v", 10): 4,
    ("IronIsland_B2F_Left", "v", 12): 5,
    ("IronIsland_B2F_Left", "h", 1): 4,
    ("IronIsland_B2F_Right", "v", 3): 4,
    ("Route230", "h", 3): 4,
    ("Route207", "h", 8): 4,
    ("Route208", "h", 5): 4,
    # The BG engine compares the player's exact height on transition tiles.
    ("MtCoronet_4F_Room1", "h", 4): 0,
    ("MtCoronet_Outside_South", "h", 2): 0,
    ("Route210_North", "h", 3): 0,
    ("Route210_North", "h", 4): 0,
    ("Route220", "h", 1): 1,
    ("Route222", "h", 7): 3,
    ("StarkMountain_Room1", "v", 2): 3,
    ("SunyshoreCity", "h", 4): 3,
    ("SunyshoreCity", "h", 5): 4,
    ("ValorLakefront", "h", 3): 4,
    ("SinnohVictoryRoad_1F", "v", 11): 3,
    ("WaywardCave_B1F", "v", 3): 3,
}


def inventory(source, names):
    labels = Labels(p.read_text() for p in (source / "data/scripts").rglob("*.inc"))
    if labels.resolve(FIND) != ["callnative GetItemBallIdAndAmountFromTemplate",
                                "finditem VAR_RESULT VAR_0x8009", "end"]:
        raise ValueError("Morti item script changed")
    donors = {s: read(source / "data/maps" / s / "map.json") for s in sorted(set(SOURCES.values()))}
    counts = Counter(maps=len(donors))
    result, seen, tms = {}, set(), set()
    for name, src in SOURCES.items():
        for kind, table in (("v", "object_events"), ("h", "bg_events")):
            for index, event in enumerate(donors[src][table], 1):
                if kind == "v" and event.get("graphics_id") != "OBJ_EVENT_GFX_ITEM_BALL":
                    continue
                if kind == "h" and event["type"] != "hidden_item":
                    continue
                x, y = point(event)
                if name[7:] in MORTI_LAYOUT_CROPS:
                    left, top, width, height = MORTI_LAYOUT_CROPS[name[7:]]
                    x, y = x - left, y - top
                    if not (0 <= x < width and 0 <= y < height):
                        continue
                key = src, kind, index
                if key in seen:
                    continue
                seen.add(key)
                counts[kind] += 1
                if kind == "v":
                    if key == ("TurnbackCave_GiratinaRoom", "v", 2) and event["script"] != FIND:
                        counts["special_v"] += 1
                        continue
                    if event["script"] != FIND or event["movement_range_x"]:
                        raise ValueError(key)
                    item = event["trainer_sight_or_berry_tree_id"]
                else:
                    if event.get("underfoot"):
                        raise ValueError(key)
                    item = event["item"]
                if item in SPECIAL:
                    counts["special_" + kind] += 1
                    continue
                if item.startswith("ITEM_TM"):
                    number = NAMED[item[8:]] if item[7] == "_" else int(item[7:])
                    if number in PROTECTED:
                        counts["gym"] += 1
                        continue
                    if number > 50:
                        counts["unsupported"] += 1
                        continue
                    if number in tms:
                        counts["duplicate"] += 1
                        continue
                    tms.add(number)
                    item = f"ITEM_TM{number:02}"
                result[key] = dict(map=names[name], item=item, x=x, y=y, elevation=event["elevation"],
                                   quantity=event.get("quantity", 1))
    if counts != dict(maps=374, v=330, h=222, special_v=5, special_h=1, gym=27, unsupported=19, duplicate=14):
        raise ValueError(f"Unreviewed Morti census {counts}, TMs {tms}")
    return result, dict(counts)


def load_maps(tree):
    return {n: read(tree / "data/maps" / n / "map.json")
            for n in sorted(set(SOURCES) | {"Sinnoh_" + k for k in RETAINED_HORIZON_SINNOH_MAPS})}


def historical(world):
    rows = list(world["sinnoh_living"]["pickups"])
    for key in ("sinnoh_m94a", "sinnoh_m94b"):
        for p in world[key]["pickups"]:
            obj = object_event(*p["position"], "ITEM_BALL", p["script"])
            if p["flag"] in (0x3029, 0x302C):
                obj["elevation"] = 4
            rows.append(dict(obj, map=p["map"], local_id=p["local_id"], item="ITEM_" + p["item"],
                             flag_id=p["flag"], flag=(FLAGS | BATTLE_ZONE_FLAGS)[p["flag"]]))
    return rows


TURNBACK = {0x3019, 0x301A, 0x301B}
TEMPLE = {0x3017, 0x3018}
AIDE = dict(object_event(10, 24, "SCIENTIST_1", "HorizonM15_Route207Aide"),
            map="MAP_SINNOH_ROUTE_207", local_id=13)


def reservations(world):
    cells = {}
    for entry in world["rock_climb"]["runs"]:
        cells.setdefault(entry["map"], set()).update(course(entry["run"]))
    if len(world["rock_climb"]["runs"]) != sum(map(len, RUNS.values())):
        raise ValueError("Missing Rock Climb course")
    return cells


def migration(legacy, result):
    old = {r["flag_id"]: r for r in legacy}
    counts = Counter()
    for row in result["visible"]:
        flag = row["flag_id"]
        prior = old.pop(flag, None)
        if prior is None:
            counts["appended"] += 1
        elif prior["map"] != row["map"] or prior["local_id"] != row["local_id"]:
            raise ValueError(f"Sinnoh pickup owner changed: {prior}")
        elif prior["item"] != row["item"] and point(prior) == point(row):
            counts["replaced"] += 1
        elif prior["item"] == row["item"]:
            counts["same_map"] += 1
        else:
            raise ValueError(f"Unrelated pickup replacement: {prior}")
    if (counts != dict(replaced=9, same_map=16, appended=240) or len(old) != 41
            or not TURNBACK <= old.keys() or sorted(old.keys() - TURNBACK) != result["retired"]):
        raise ValueError(f"Sinnoh migration changed: {counts}")
    return dict(counts, retained=len(TURNBACK), retired=len(result["retired"]))


def itemfinder(tree):
    text = Dialogue(tree)
    text.text("HorizonM15_Route207", "I keep finding things along this trail. Take my spare Itemfinder and try it out!")
    append(tree / "data/scripts/horizon_m85_sinnoh.inc", """.ifdef HorizonM5Enabled
HorizonM15_Route207Aide::
\tlock
\tfaceplayer
\tspecialvar VAR_RESULT, HorizonM5_HasItemfinder
\tgoto_if_eq VAR_RESULT, TRUE, HorizonM15_Explain
\tmsgbox HorizonM15_Route207, MSGBOX_DEFAULT
\tgoto HorizonM15_GiveItemfinder
""" + "\n".join(text.scripts) + "\n.endif")
    return dict(flag_id=ITEMFINDER, max_line_px=text.max_width, aide=AIDE)


def install(tree, report, budget):
    maps = load_maps(tree)
    with archive("sinnoh_gba", PATHS) as (source, commit):
        items, census = inventory(source, {n: room["id"] for n, room in maps.items()})
    legacy = historical(report)
    projected = [r for r in legacy if r["flag_id"] not in TURNBACK]
    overrides = {(items[k]["map"], point(items[k])): xy for k, xy in OVERRIDES.items()}
    result = project(tree, maps, "sinnoh", items, read(MANIFEST), projected, budget, overrides, {},
                     reserved_cells=reservations(report), elevations=ELEVATIONS, native_scripts=TEMPLE, aide=AIDE)
    if (len(maps), len(result["visible"]), len(result["hidden"]), result["palette_peak"],
            result["viewport_peak"], result["template_peak"]) != (411, 265, 221, 14, 16, 31):
        raise ValueError("Incomplete Sinnoh inventory")
    palettes = budget(tree, maps)
    for key in ("sinnoh_living", "sinnoh_m94a", "sinnoh_m94b"):
        current = report[key]["obj_palettes"]
        current.update({mid: palettes[mid] for mid in current})
    result.update(migration=migration(legacy, result), commit=commit, census=census,
                  manifest_sha256=digest(MANIFEST.read_bytes()), itemfinder=itemfinder(tree))
    write_json(tree / "m15-sinnoh-items.json", result)
    return result


def strength_lanes(mid, audit):
    # These three occupied cells were already impassable before M15. Their
    # flags, coordinates and local IDs survive even after the reward changes.
    released = {"MAP_SINNOH_SNOWPOINT_TEMPLE_B4F": (15, 6),
                "MAP_SINNOH_STARK_MOUNTAIN_ROOM1": (4, 10),
                "MAP_SINNOH_STARK_MOUNTAIN_ROOM2_EAST": (8, 78)}
    if mid in released:
        return audit.strength_tiles - {released[mid]}
    if mid == "MAP_SINNOH_ROUTE_211_EAST":
        # The geometric flood turns west at the top of the one-tile chute.
        # A player cannot get behind that boulder, even after clearing every rock.
        from .sinnoh_reach_m5 import TravelGraph
        graph = TravelGraph(audit, {(15, 1)}, True)
        if any((16, 1) in graph.reached(p) for p in audit.entrances.values()):
            raise ValueError("Route 211 East summit push changed")
        return audit.strength_tiles - {(8, 1)}
    return audit.strength_tiles
