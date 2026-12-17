"""Resolve pinned HnS ground items inside private M5 staging only."""

from collections import Counter
from pathlib import Path
import re

from .donor_items_m5 import ITEMFINDER, project
from .donor_parity_m5 import Labels, archive, digest
from .johto_hns_m5 import HNS_LAYOUT_CROPS, LEGACY_FALLBACK_MAPS, horizon_map_dir_name
from .johto_parity_m5 import SOURCES
from .kanto_living_m5 import Dialogue, point, read
from .pilot import write_json

MANIFEST = Path(__file__).with_name("johto_m15_items.json")
PATHS = ("data/maps", "data/scripts")
BALLS = {"OBJ_EVENT_GFX_POKE_BALL", "OBJ_EVENT_GFX_ITEM_BALL_HNS"}
SPECIAL = {"ITEM_COIN_CASE", "ITEM_HM_WATERFALL", "ITEM_GS_BALL", "ITEM_AZURE_FLUTE"}
PROTECTED = {"DRAGON_CLAW", "CALM_MIND", "EARTHQUAKE", "ROCK_TOMB", "AERIAL_ACE",
             "STEALTH_ROCK", "SHADOW_CLAW", "DRAIN_PUNCH", "CHARGE_BEAM"}
UNSUPPORTED = {"EMBARGO", "PAYBACK", "FALSE_SWIPE", "SWAGGER", "DARK_PULSE", "PLUCK"}
TMS = {"BULLET_SEED": 9, "TAUNT": 12, "DIG": 28, "FLAMETHROWER": 35, "SECRET_POWER": 43, "THIEF": 46}
OVERRIDES = {
    # Keep both balls east of the boulder corridor, accessible before pushing.
    ("MAP_JOHTO_BURNED_TOWER_B1F", (6, 9)): (11, 9),
    ("MAP_JOHTO_BURNED_TOWER_B1F", (5, 15)): (13, 15),
    ("MAP_KANTO_ROUTE28_LINK", (41, 10)): (39, 14),  # South of the sealed ledge.
    ("MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL", (1, 23)): (2, 23),
}
AIDE = "HorizonM84_JOHTO_ECRUTEAK_CITY_POKEMON_CENTER_2F_Resident4"


def inventory(source, names):
    # Some floors use an adjacent floor's labels. Resolve globally, once.
    labels = Labels(p.read_text() for p in (source / "data").rglob("*.inc"))
    donors = {s: read(source / "data/maps" / s / "map.json") for s in set(SOURCES.values())}
    counts = Counter(maps=len(donors))
    result, seen = {}, set()
    for name, src in SOURCES.items():
        if name in LEGACY_FALLBACK_MAPS or name.endswith("_PokemonCenter_2F") or name in (
                "SlowpokeWell_B1F", "RadioTower_ObservationDeck"):
            continue
        for kind, table in (("v", "object_events"), ("h", "bg_events")):
            for index, event in enumerate(donors[src][table], 1):
                if kind == "v" and event.get("graphics_id") not in BALLS:
                    continue
                if kind == "h" and event["type"] != "hidden_item":
                    continue
                x, y = point(event)
                if name in HNS_LAYOUT_CROPS:
                    left, top, width, height = HNS_LAYOUT_CROPS[name]
                    x, y = x - left, y - top
                    if not (0 <= x < width and 0 <= y < height):
                        continue
                if (src, kind, index) in seen:
                    raise ValueError(f"{name}: repeated donor item")
                seen.add((src, kind, index))
                counts[kind] += 1
                if kind == "v":
                    ops = labels.resolve(event["script"])
                    if name == "NewBarkTown_ElmsLab" and ops[0] == "lock":
                        counts["special"] += 1
                        continue
                    match = re.fullmatch(r"finditem (ITEM_\w+)", ops[0])
                    if not match or ops[1:] != ["end"]:
                        raise ValueError(event["script"])
                    item = match[1]
                else:
                    item = event["item"]
                    if event.get("underfoot") or event.get("quantity", 1) != 1:
                        raise ValueError(event)
                if item in SPECIAL:
                    counts["special"] += 1
                    continue
                if name == "SlowpokeWell_B2F" and item == "ITEM_KINGS_ROCK":
                    counts["gift"] += 1
                    continue
                if item in ("ITEM_BIG_NUGGET", "ITEM_MODEST_MINT"):
                    counts["later_" + kind] += 1
                    continue
                if item.startswith("ITEM_TM_"):
                    move = item[8:]
                    if move in PROTECTED:
                        counts["gym"] += 1
                        continue
                    if move in UNSUPPORTED:
                        counts["unsupported_" + kind] += 1
                        continue
                    item = f"ITEM_TM{TMS[move]:02}"
                result[name, kind, index] = dict(map=names[name], item=item, x=x, y=y,
                                                 elevation=event["elevation"], quantity=1)
    if counts != dict(maps=175, v=177, h=68, special=7, gift=1, later_v=5, later_h=1,
                      unsupported_v=5, unsupported_h=1, gym=9):
        raise ValueError(f"Unreviewed HnS items {counts}")
    return result, dict(counts)


def historical(world):
    return [dict(row, item=row["item"] if key == "johto_living" else "ITEM_" + row["item"])
            for key in ("johto_living", "johto_m92", "johto_m93") for row in world[key]["pickups"]]


def load_maps(tree):
    return {n: read(tree / "data/maps" / horizon_map_dir_name(n) / "map.json") for n in SOURCES}


def itemfinder(tree, maps):
    from .world_championship_m5 import replace_once
    aide = maps["EcruteakCity_PokemonCenter_2F"]["object_events"][3]
    if aide["script"] != AIDE or point(aide) != (6, 8) or aide["flag"] != "0":
        raise ValueError("Released Ecruteak resident changed")
    text = Dialogue(tree)
    text.text("HorizonM15_Ecruteak", "I used to search the hills for lost treasures. Here, try my Itemfinder!")
    path = tree / "data/scripts/horizon_m84_johto.inc"
    old = f"\tmsgbox {AIDE}_Text, MSGBOX_NPC\n\tend"
    replace_once(path, old, """\t.ifdef HorizonM5Enabled
\tlock
\tfaceplayer
\tspecialvar VAR_RESULT, HorizonM5_HasItemfinder
\tgoto_if_eq VAR_RESULT, TRUE, HorizonM15_Explain
\tmsgbox HorizonM15_Ecruteak, MSGBOX_DEFAULT
\tgoto HorizonM15_GiveItemfinder
""" + "\n".join(text.scripts) + "\n\t.else\n" + old + "\n\t.endif")
    return dict(flag_id=ITEMFINDER, max_line_px=text.max_width)


def migration(legacy, result):
    old = {r["flag_id"]: r for r in legacy}
    counts = Counter()
    for row in result["visible"]:
        prior = old.pop(row["flag_id"], None)
        if prior is None:
            counts["appended"] += 1
        elif prior["map"] != row["map"] or prior["local_id"] != row["local_id"]:
            raise ValueError(f"Johto pickup owner changed: {prior}")
        elif row["flag_id"] == 0x4E and point(prior) == point(row) == (2, 23):
            counts["tunnel"] += 1
        elif point(prior) == point(row):
            counts["exact" if prior["item"] == row["item"] else "replaced"] += 1
        elif prior["item"] == row["item"]:
            counts["moved"] += 1
        else:
            raise ValueError(f"Unrelated pickup replacement: {prior}")
    if (counts != dict(exact=5, replaced=40, moved=8, tunnel=1, appended=96)
            or len(old) != 46 or sorted(old) != result["retired"]):
        raise ValueError(f"Johto migration changed: {counts}")
    return dict(counts, retired=len(old))


def install(tree, report, budget):
    maps = load_maps(tree)
    with archive("johto_gba", PATHS) as (source, commit):
        items, census = inventory(source, {n: room["id"] for n, room in maps.items()})
    legacy = historical(report)
    result = project(tree, maps, "johto", items, read(MANIFEST), legacy, budget, OVERRIDES, {})
    if (len(result["visible"]), len(result["hidden"]), len(result["retired"])) != (150, 66, 46):
        raise ValueError("Incomplete Johto migration")
    palettes = budget(tree, maps)
    for key in ("johto_living", "johto_m92", "johto_m93"):
        current = report[key]["obj_palettes"]
        current.update({mid: palettes[mid] for mid in current})
    result.update(migration=migration(legacy, result), commit=commit, census=census,
                  manifest_sha256=digest(MANIFEST.read_bytes()), itemfinder=itemfinder(tree, maps))
    write_json(tree / "m15-johto-items.json", result)
    return result
