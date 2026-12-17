"""Final M5 registrations after all donor templates and heal IDs are fixed."""

import json
import re
import struct

from .donor_items_m5 import M161_FLAGS, reserved_flags
from .donor_placement_m5 import extent, viewport
from .kanto_living_m5 import Dialogue, point
from .m3 import object_event
from .pilot import append, write_json
from .sinnoh_runtime_maps import M5_SECTION_NAMES
from .world_championship_m5 import replace_once

# Append only. These are Fly coordinates, never the interior whiteout positions.
SITES = (
    ("JOHTO_MT_SILVER", "Johto_MtSilver_Outside", 124, 25, 15),
    ("SINNOH_FIGHT_AREA", "Sinnoh_FightArea", 125, 39, 15),
    ("SINNOH_SURVIVAL_AREA", "Sinnoh_SurvivalArea", 126, 17, 19),
    ("SINNOH_RESORT_AREA", "Sinnoh_ResortArea", 127, 9, 11),
    ("SINNOH_LEAGUE_NORTH", "Sinnoh_POKEMON_LEAGUE", 104, 16, 14),
)

# Integer bindings keep the original script symbol and actor. Add a new
# stationary NPC only when the donor has no suitable non-trainer here.
GIFTS = (
    ("KANTO", "OLD_ROD", "VermilionCity_House1_Frlg", 1),
    ("KANTO", "GOOD_ROD", "FuchsiaCity_House2_Frlg", 1),
    ("KANTO", "SUPER_ROD", "Route12_FishingHouse_Frlg", 1),
    ("KANTO", "EXP_SHARE", "Route15_WestEntrance_2F_Frlg", 1),
    ("KANTO", "AMULET_COIN", "Route16_NorthEntrance_2F_Frlg", 3),
    ("JOHTO", "OLD_ROD", "Johto_Route32_PokemonCenter_1F", (4, 5, "FISHERMAN")),
    ("JOHTO", "GOOD_ROD", "Johto_OlivineHarbor", 3),
    ("JOHTO", "SUPER_ROD", "Johto_LakeOfRage", (35, 36, "FISHERMAN")),
    ("JOHTO", "EXP_SHARE", "Johto_Route30_MrPokemonsHouse", 1),
    ("JOHTO", "AMULET_COIN", "Johto_GoldenrodCity_Mart", (17, 9, "GENTLEMAN")),
    ("JOHTO", "CLEANSE_TAG", "Johto_GoldenrodCity_UndergroundEntrance", (3, 5, "OLD_WOMAN")),
    ("SINNOH", "OLD_ROD", "Sinnoh_ROUTE_218_GATE_TO_JUBILIFE_CITY", (8, 4, "FISHERMAN")),
    ("SINNOH", "GOOD_ROD", "Sinnoh_ROUTE_209", (19, 57, "FISHERMAN")),
    ("SINNOH", "SUPER_ROD", "Sinnoh_FightArea", (21, 17, "FISHERMAN")),
    ("SINNOH", "EXP_SHARE", "Sinnoh_ROUTE_206_CYCLING_ROAD_SOUTH_GATE", (3, 7, "SCIENTIST_1")),
    ("SINNOH", "SOOTHE_BELL", "Sinnoh_POKEMON_MANSION", 2),
    ("SINNOH", "CLEANSE_TAG", "Sinnoh_ROUTE_209_LOST_TOWER_5F", 2),
)
HOENN = {
    "OLD_ROD": "DewfordTown", "GOOD_ROD": "Route118", "SUPER_ROD": "MossdeepCity_House3",
    "EXP_SHARE": "RustboroCity_DevonCorp_3F",
}
INTROS = {
    "OLD_ROD": "Want to try fishing? Take this OLD ROD!",
    "GOOD_ROD": "Here, give this GOOD ROD a try!",
    "SUPER_ROD": "Ready for a big catch? Take this SUPER ROD!",
    "EXP_SHARE": "Take this EXP. SHARE for your team!",
    "AMULET_COIN": "Here, have this AMULET COIN!",
    "SOOTHE_BELL": "I have a SOOTHE BELL for your Pokémon!",
    "CLEANSE_TAG": "Take this CLEANSE TAG for the road!",
}
TIPS = {
    "OLD_ROD": "Cast from the bank. When you get a bite, press A!",
    "GOOD_ROD": "Try this rod in deeper water. Watch the line!",
    "SUPER_ROD": "This rod can land a real giant. Keep a steady hand!",
    "EXP_SHARE": "Turn party Exp. sharing on or off in your Bag or in Options (SELECT).",
    "AMULET_COIN": "Let the holder join a battle to earn more prize money.",
    "SOOTHE_BELL": "That soft chime helps a partner grow closer to you.",
    "CLEANSE_TAG": "Have your lead partner hold this to keep wild Pokémon away.",
}


def check_tile(tree, room, x, y):
    layouts = json.loads((tree / "data/layouts/layouts.json").read_text())["layouts"]
    layout = next(l for l in layouts if l["id"] == room["layout"])
    blocked = {point(e) for k in ("warp_events", "coord_events", "bg_events") for e in room[k]}
    for obj in room["object_events"]:
        blocked.update(extent(obj))
    if (x, y) in blocked or not (0 <= x < layout["width"] and 0 <= y < layout["height"]):
        raise ValueError(f"{room['id']}: occupied or missing tile {(x, y)}")
    data = (tree / layout["blockdata_filepath"]).read_bytes()
    tile, = struct.unpack_from("<H", data, 2 * (y * layout["width"] + x))
    if tile & 0xC00 or tile >> 12 == 1:
        raise ValueError(f"{room['id']}: unsafe tile {(x, y)}")
    return tile >> 12


def install_fly(tree):
    path = tree / "src/data/heal_locations.json"
    data = json.loads(path.read_text())
    heals = data["heal_locations"]
    if len(heals) != 127:
        raise ValueError("Released heal prefix changed")
    rows = []
    for key, name, center, x, y in SITES:
        room = json.loads((tree / f"data/maps/{name}/map.json").read_text())
        check_tile(tree, room, x, y)
        region = key.split("_")[0]
        source = heals[center-1]
        if not any(w["dest_map"] == source["map"] and point(w) == (x, y-1) for w in room["warp_events"]):
            raise ValueError(f"{name}: missing Center at landing")
        heal, flag = "HEAL_LOCATION_FLY_" + key, "FLAG_VISITED_" + key
        heals.append(dict(id=heal, map=room["id"], x=x, y=y,
                          **{k: v for k, v in source.items() if k.startswith("respawn_")}))
        rows.append(f'    {{{room["id"]}, {flag}, {source["id"]}, {heal}, HORIZON_REGION_{region}}},')
        if key != "SINNOH_LEAGUE_NORTH":
            header = tree / f"include/horizon_{region.lower()}_fly.h"
            header.write_text(header.read_text().rstrip() + " \\\n" +
                              f'    X({room["region_map_section"]}, {flag}, {room["id"]}, {heal})\n')
    write_json(path, data)
    (tree / "include/horizon_m161_sites.h").write_text("\n".join(rows) + "\n")


def gift_check(item, flag):
    return (f"\tsetvar VAR_0x8004, ITEM_{item}\n\tsetvar VAR_0x8005, {flag}\n"
            "\tspecialvar VAR_RESULT, HorizonM5_HasSharedGift\n")


def install(tree, budget):
    reserved_flags()
    flags = {k for k, *_ in SITES}
    definitions = [f"#define FLAG_{'VISITED' if k in flags else 'GIFT'}_{k} {v:#x}" for k, v in M161_FLAGS.items()]
    append(tree / "include/constants/flags.h", "#ifdef HORIZON_M5_WORLD\n" + "\n".join(definitions) + "\n#endif")
    path = tree / "src/data/region_map/region_map_sections.json"
    data = json.loads(path.read_text())
    sections = {s["id"]: s for s in data["map_sections"]}
    dialogue = Dialogue(tree)
    for key, name in M5_SECTION_NAMES.items():
        if dialogue.width(name) > 112 or len(name) > 31:
            raise ValueError(name)
        sections["MAPSEC_SINNOH_" + key]["name"] = name
    write_json(path, data)
    install_fly(tree)
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n\tdef_special HorizonM5_HasSharedGift\n"
           "\tdef_special HorizonM5_CanReceiveJohtoShare\n.endif")
    for item, name in HOENN.items():
        path = tree / f"data/maps/{name}/scripts.inc"
        flag = "FLAG_RECEIVED_" + item
        anchor = re.search(rf"\tgoto_if_set {flag}, (\w+)", path.read_text())
        replace_once(path, anchor[0], "\t.ifdef HorizonM5Enabled\n" + gift_check(item, flag) +
                     f"\tgoto_if_eq VAR_RESULT, TRUE, {anchor[1]}\n\t.else\n{anchor[0]}\n\t.endif")
    scripts, changes, rooms, actors = [], [], {}, []
    for item, tip in TIPS.items():
        dialogue.text("HorizonM161_Intro_" + item, INTROS[item])
        dialogue.text("HorizonM161_Tip_" + item, tip)
    files = [tree / f"data/scripts/horizon_{stem}.inc" for stem in
             ("m83_kanto", "m85_sinnoh", "m14", "johto_alpha")]
    for region, item, name, binding in GIFTS:
        path = tree / f"data/maps/{name}/map.json"
        room = rooms[name] = json.loads(path.read_text())
        events = room["object_events"]
        key = region + "_" + item
        label = "HorizonM161_" + key
        flag = "FLAG_RECEIVED_" + item if item in HOENN else "FLAG_GIFT_" + key
        if isinstance(binding, int):
            actor = events[binding-1]
            original = actor["script"]
            target = next(f for f in files if f"\n{original}::\n" in f.read_text())
            anchor = f"\n{original}::\n"
            # Retain the harbor resident's original greeting and Mr. Pokémon's early quest.
            if region == "JOHTO" and item == "GOOD_ROD":
                anchor += f"\tmsgbox {original}_Text, MSGBOX_NPC\n"
            gate = ""
            if region == "JOHTO" and item == "EXP_SHARE":
                gate = ("\tspecialvar VAR_RESULT, HorizonM5_CanReceiveJohtoShare\n"
                        f"\tgoto_if_eq VAR_RESULT, FALSE, {label}_Story\n")
            replace_once(target, anchor, anchor + "\t.ifdef HorizonM5Enabled\n" + gate +
                         gift_check(item, flag) + f"\tgoto_if_eq VAR_RESULT, FALSE, {label}\n{label}_Story:\n\t.endif\n")
            lid = binding
        else:
            x, y, graphic = binding
            actor = object_event(x, y, graphic, label)
            actor["elevation"] = check_tile(tree, room, x, y)
            events.append(actor)
            lid = len(events)
            changes.append(f'    case {room["id"]}: donor |= 1ULL << {lid-1}; break;')
            write_json(path, room)
        if len(events) > 64 or viewport(events) > 16:
            raise ValueError(f"{name}: gift actor exceeds object limits")
        actors.append(dict(map=room["id"], local_id=lid, script=actor["script"], item=item, receipt=flag))
        scripts.append(f"""{label}::
\tlock
\tfaceplayer
{gift_check(item, flag)}\tgoto_if_eq VAR_RESULT, TRUE, {label}_Done
\tmsgbox HorizonM161_Intro_{item}, MSGBOX_DEFAULT
\tgiveitem ITEM_{item}
\tgoto_if_eq VAR_RESULT, FALSE, Common_EventScript_ShowBagIsFull
\tsetflag {flag}
{label}_Done:
\tmsgbox HorizonM161_Tip_{item}, MSGBOX_DEFAULT
\trelease
\tend""")
    palettes = budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError("Gift actor exceeds palette budget")
    (tree / "include/horizon_m161_objects.h").write_text("\n".join(changes) + "\n")
    append(tree / "data/event_scripts.s", '\t.ifdef HorizonM5Enabled\n\t.include "data/scripts/horizon_m161.inc"\n\t.endif')
    (tree / "data/scripts/horizon_m161.inc").write_text("\n\n".join(scripts + dialogue.scripts) + "\n")
    return dict(gifts=actors, flags=M161_FLAGS, sites=SITES, max_px=dialogue.max_width, palettes=palettes)
