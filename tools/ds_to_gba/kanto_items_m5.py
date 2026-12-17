"""FireRed item identities resolved only inside the private M5 conversion."""

from collections import Counter
from pathlib import Path
import re

from .donor_items_m5 import ITEMFINDER, project
from .donor_parity_m5 import archive, Labels, digest
from .kanto_living_m5 import Dialogue, kanto_maps, point, read
from .pilot import append, write_json

MANIFEST = Path(__file__).with_name("kanto_m15_items.json")
PATHS = ("data/maps", "data/scripts")
# Chuck, Brawly, Winona and Whitney retain their exclusive rewards.
PROTECTED = {"ITEM_TM01", "ITEM_TM08", "ITEM_TM40", "ITEM_TM45"}
TREASURES = {"MAP_ROUTE12": (14, 70), "MAP_ROUTE16": (31, 13), "MAP_VIRIDIAN_CITY_GYM": (2, 2)}
OVERRIDES = {
    ("MAP_ROCKET_HIDEOUT_B1F", (5, 16)): (6, 16),
    ("MAP_ROCKET_HIDEOUT_B1F", (1, 22)): (1, 23),  # Keep the sign's only approach.
    ("MAP_ROCKET_HIDEOUT_B4F", (4, 14)): (4, 15),
    ("MAP_ROCKET_HIDEOUT_B4F", (6, 23)): (6, 24),
    ("MAP_SILPH_CO_4F", (30, 18)): (30, 19),
    ("MAP_SEAFOAM_ISLANDS_1F", (11, 8)): (28, 5),
    ("MAP_SEAFOAM_ISLANDS_B1F", (24, 14)): (26, 14),
    ("MAP_VIRIDIAN_CITY_GYM", (2, 2)): (1, 2),  # Blue stays for rematches.
    ("MAP_ROUTE20", (23, 6)): (23, 5),  # Outside the swimmer's patrol.
}
PUSHES = {"MAP_FUCHSIA_CITY_WARDENS_HOUSE": (2, (10, 6), (12, 6))}
AIDE = "HorizonM83_ROUTE11_EAST_ENTRANCE_2F_Resident2"


def inventory(source, names):
    if len(names) != 192:
        raise ValueError("Incomplete FireRed roster")
    labels = Labels(p.read_text() for p in (source / "data").rglob("*.inc"))
    counts, result, converted = Counter(), {}, {}
    for name, mid in names.items():
        room = read(source / "data/maps" / name / "map.json")
        for i, obj in enumerate(room["object_events"], 1):
            if obj.get("graphics_id") != "OBJ_EVENT_GFX_ITEM_BALL":
                continue
            counts["balls"] += 1
            ops = labels.resolve(obj["script"])
            match = re.fullmatch(r"finditem (ITEM_\w+)", ops[0])
            if not match or match[1] == "ITEM_CARD_KEY":
                counts["special"] += 1
                continue
            if ops[1:] != ["end"]:
                raise ValueError(obj["script"])
            if match[1] in PROTECTED:
                counts["gym"] += 1
                continue
            result[name, "v", i] = dict(map=mid, item=match[1], quantity=1, x=obj["x"], y=obj["y"],
                                        elevation=obj["elevation"])
        for i, event in enumerate(room["bg_events"], 1):
            if event["type"] != "hidden_item":
                continue
            counts["hidden"] += 1
            if event["item"] == "ITEM_NONE":
                counts["coins"] += 1
                continue
            if event["underfoot"]:
                converted[mid] = point(event)
            result[name, "h", i] = dict(event, map=mid)
    if counts != dict(balls=92, special=11, gym=4, hidden=111, coins=12) or converted != TREASURES:
        raise ValueError(f"Unreviewed FireRed items {counts} {converted}")
    return result, dict(counts)


def itemfinder(tree, rooms, hidden):
    from .world_championship_m5 import replace_once
    aide = rooms["Route11_EastEntrance_2F_Frlg"]["object_events"][1]
    if aide["script"] != AIDE or point(aide) != (2, 6) or aide["flag"] != "0":
        raise ValueError("Released aide changed")
    flags = {r["map"]: r["flag_id"] for r in hidden
             if r.get("original", point(r)) == TREASURES.get(r["map"])}
    (tree / "include/horizon_m15_flags.h").write_text(
        f'#define HORIZON_M15_ITEMFINDER {ITEMFINDER}\n'
        f'#define HORIZON_M15_ROUTE12 {flags["MAP_ROUTE12"]}\n'
        f'#define HORIZON_M15_ROUTE16 {flags["MAP_ROUTE16"]}\n'
        f'#define HORIZON_M15_VIRIDIAN {flags["MAP_VIRIDIAN_CITY_GYM"]}\n')
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n\tdef_special HorizonM5_HasItemfinder\n.endif")
    # Keep both rival battle branches and the original giveitem. Guard only the
    # handoff, so the rival still explains the device if the aide gave it first.
    path = tree / "data/maps/Route110/scripts.inc"
    give = "\tgiveitem ITEM_DOWSING_MACHINE"
    replace_once(path, give, f"""\t.ifdef HorizonM5Enabled
\tspecialvar VAR_RESULT, HorizonM5_HasItemfinder
\tgoto_if_eq VAR_RESULT, TRUE, HorizonM15_RivalDone
\t.endif
{give}
\t.ifdef HorizonM5Enabled
\tgoto_if_eq VAR_RESULT, FALSE, HorizonM15_RivalDone
\tsetflag {ITEMFINDER}
HorizonM15_RivalDone::
\t.endif""")
    text = Dialogue(tree)
    text.text("HorizonM15_Offer", "See those paths below? People drop things there. Take this Itemfinder!")
    text.text("HorizonM15_Full", "Your Bag is full. Make room and come back for your Itemfinder.")
    text.text("HorizonM15_Tip", "The Itemfinder points toward a hidden item. Face the spot and press A.")
    path = tree / "data/scripts/horizon_m83_kanto.inc"
    old = f"\tmsgbox {AIDE}_Text, MSGBOX_NPC\n\tend"
    replace_once(path, old, f"""\t.ifdef HorizonM5Enabled
\tlock
\tfaceplayer
\tspecialvar VAR_RESULT, HorizonM5_HasItemfinder
\tgoto_if_eq VAR_RESULT, TRUE, HorizonM15_Explain
\tmsgbox HorizonM15_Offer, MSGBOX_DEFAULT
HorizonM15_GiveItemfinder::
\tgiveitem ITEM_ITEMFINDER
\tgoto_if_eq VAR_RESULT, FALSE, HorizonM15_NoRoom
\tsetflag {ITEMFINDER}
HorizonM15_Explain::
\tmsgbox HorizonM15_Tip, MSGBOX_DEFAULT
\trelease
\tend
HorizonM15_NoRoom::
\tmsgbox HorizonM15_Full, MSGBOX_DEFAULT
\trelease
\tend
""" + "\n".join(text.scripts) + "\n\t.else\n" + old + "\n\t.endif")
    return dict(flag_id=ITEMFINDER, max_line_px=text.max_width)


def install(tree, report, budget):
    maps = kanto_maps(tree)
    names = {name[:-5]: room["id"] for name, room in maps.items() if name.endswith("_Frlg")}
    with archive("kanto", PATHS) as (source, commit):
        items, census = inventory(source, names)
    result = project(tree, maps, "kanto", items, read(MANIFEST), report["kanto_living"]["pickups"],
                     budget, OVERRIDES, PUSHES)
    if (len(result["visible"]), len(result["hidden"]), len(result["retired"])) != (77, 99, 40):
        raise ValueError("Incomplete Kanto migration")
    result.update(commit=commit, census=census, manifest_sha256=digest(MANIFEST.read_bytes()),
                  itemfinder=itemfinder(tree, maps, result["hidden"]))
    write_json(tree / "m15-kanto-items.json", result)
    return result
