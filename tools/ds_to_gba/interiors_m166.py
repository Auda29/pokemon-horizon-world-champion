"""Append M5 cabins and interiors after all released layouts and event slots."""

from pathlib import Path
import struct

from . import johto_hns_m5 as hns, sinnoh_m94_expansion as morti
from .department_stores_m5 import append_hns, edit_cells, sign, warp
from .donor_items_m5 import M166_FLAGS
from .donor_parity_m5 import archive
from .donor_placement_m5 import viewport
from .johto_living_m5 import Terrain
from .johto_m92_expansion import map_id
from .kanto_living_m5 import Dialogue
from .m3 import object_event
from .pilot import append, write_json
from .regional_services_m5 import replace
from .sinnoh_polish_m5 import read

SHIP = "SSAnne_2F_Corridor_Frlg"
CABINS = tuple("SSAqua_" + s for s in ("PlayersRoom", "RoomNE", "RoomSW", "RoomSSW", "RoomSSE", "RoomSE"))
HOUSE, BARN, BILL, CAFE, POWER, GURU, ALPH = (
    "Route39_FarmHouse", "Route39_Barn", "GoldenrodCity_BillsHouse", "OlivineCity_Cafe",
    "LakeOfRage_House1", "LakeOfRage_House2", "RuinsOfAlph_PuzzleAndRewardChambers")
EAST, INN, TUNNEL = "OldChateau_SideRoom_2", "CanalaveCity_HarborInn", "ManiacTunnel"
JOHTO = (*CABINS, HOUSE, BARN, BILL, CAFE, POWER, GURU, ALPH)
SINNOH = (EAST, INN, TUNNEL)
IDS = {**{map_id(n): 0x4E4D+i for i, n in enumerate(JOHTO)},
       **{morti.map_id(n): 0x5438+i for i, n in enumerate(SINNOH)}}
DOORS = (
    *((SHIP, (6+4*i, 10), n, (3, 7)) for i, n in enumerate(CABINS)),
    ("Johto_Route39", (21, 15), HOUSE, (4, 8)), ("Johto_Route39", (15, 15), BARN, (8, 18)),
    ("Johto_GoldenrodCity", (14, 33), BILL, (4, 8)), ("Johto_OlivineCity", (8, 43), CAFE, (3, 8)),
    ("Johto_LakeOfRage", (15, 4), POWER, (4, 8)), ("Johto_LakeOfRage", (39, 41), GURU, (4, 8)),
    ("Johto_RuinsOfAlph_Outside", (28, 11), ALPH, (20, 9)),
    ("Johto_RuinsOfAlph_Outside", (5, 23), ALPH, (4, 9)),
    ("Johto_RuinsOfAlph_Outside", (7, 40), ALPH, (4, 26)),
    ("Johto_RuinsOfAlph_Outside", (34, 42), ALPH, (20, 26)),
    ("Sinnoh_OLD_CHATEAU", (16, 2), EAST, (4, 9)),
    ("Sinnoh_CANALAVE_CITY", (28, 13), INN, (3, 8)),
    ("Sinnoh_ROUTE_214", (9, 35), TUNNEL, (91, 11)),
)
FLAGS = {k.removeprefix("JOHTO_"): v for k, v in M166_FLAGS.items()}
BALLS = (("White", "Fast"), ("Red", "Level"), ("Blue", "Lure"), ("Black", "Heavy"),
         ("Pink", "Love"), ("Green", "Friend"), ("Yellow", "Moon"))
PREFIX = "HorizonM166_"


def stage(tree, rooms):
    paths = ["src/data/tilesets", "include/constants/metatile_behaviors.h",
             *("data/tilesets/secondary/" + n + "_hns" for n in ("ssaqua", "barn", "ruins_of_alph_writing"))]
    with archive("johto_gba", paths) as (source, _):
        hns.stage_hns_tilesets(tree, source, dict(primary_tilesets=[], secondary_tilesets=[
            "gTileset_ssaqua_Hns", "gTileset_Barn_Hns", "gTileset_RuinsOfAlphWriting_Hns"]))
    template = read(tree / "data/maps/Johto_RuinsOfAlph_Lab/map.json")
    _, johto = append_hns(tree, rooms, {n: n + "_hns" for n in JOHTO}, template, 0x4E4D, "M163", "M166")
    with archive("sinnoh_gba", ["data/layouts", *(f"data/maps/{n}/map.json" for n in SINNOH)]) as (source, sinnoh):
        data = morti.import_layouts(tree, source, rooms, SINNOH, 0x5438)
    for n in SINNOH:
        rooms[n]["warp_events"] = []
    for outside, xy, n, uv in DOORS:
        a, b = rooms[outside], rooms[n]
        section = "MAPSEC_JOHTO_OLIVINE_HARBOR" if outside == SHIP else a["region_map_section"]
        b.update(region_map_section=section, music="MUS_MT_PYRE" if n == TUNNEL else a["music"],
                 show_map_name=False, map_type="MAP_TYPE_UNDERGROUND" if n == TUNNEL else "MAP_TYPE_INDOOR",
                 allow_escaping=n == TUNNEL)
        i, j = len(a["warp_events"]), len(b["warp_events"])
        if n == EAST:
            # This existing slot shared the west room's only exit.
            i = 6
            old = a["warp_events"][i]
            if (old["x"], old["y"], old["dest_map"]) != (*xy, "MAP_SINNOH_OLD_CHATEAU_SIDE_ROOMS"):
                raise ValueError(old)
            old["dest_map"] = b["id"]
        else:
            warp(a, *xy, b["id"], j)
        warp(b, *uv, a["id"], i)
        if n in (INN, EAST):
            warp(b, uv[0]+1, uv[1], a["id"], i)
        if n == BARN:
            warp(a, 16, 15, b["id"], j+1)
            warp(b, 9, 18, a["id"], i+1)
    return {l["id"]: l for l in data["layouts"]}, dict(johto_gba=johto, sinnoh_gba=sinnoh)


def geometry(tree, rooms, layouts):
    def edit(n, changes):
        edit_cells(tree, layouts[rooms[n]["layout"]], changes)

    # The north-facing donor cabins board from another deck. Give them
    # the same south-facing door mat as the other four cabins.
    for n in CABINS[:2]:
        edit(n, {(2, 1): 0x0691, (3, 1): 0x0691} | {(x, 7): 0x333B+x for x in range(2, 5)} |
             {(x, y): 0x0418+x if y == 8 and 2 <= x <= 4 else 0x0688 for x in range(8) for y in (8, 9)})
    # The right half of the two-cell barn mat has no behavior in HnS.
    attrs = tree / "data/tilesets/secondary/hns_barn/metatile_attributes.bin"
    raw = bytearray(attrs.read_bytes())
    raw[4*0x25] = 0x65
    attrs.write_bytes(raw)
    edit("Johto_RuinsOfAlph_Outside", {xy: 0x332F for _, xy, n, _ in DOORS if n == ALPH})
    edit("Sinnoh_JUBILIFE_TV_2F_GALLERY", {(x, y): 0x3280 + y*8 for x in range(6) for y in (1, 2)})
    # Morti's east room border references outdoor tiles in the indoor palette.
    border = tree / layouts[rooms[EAST]["layout"]]["border_filepath"]
    border.write_bytes(struct.pack("<4H", 1, 1, 1, 1))
    # Seal the far, unconnected Solaceon shaft and its ladder.
    edit(TUNNEL, {(3, 6): 0x3201, (3, 7): 0x3201})
    rooms["Route6_Frlg"]["connections"][0]["offset"] = -12
    edit("Johto_MahoganyTown", {(0, y): 0x5071 for y in range(19, 23)})
    # Elevation zero accepts either bank at the change in height.
    edit("Sinnoh_ROUTE_222", {(0, y): 0x01CE for y in (7, 10)})


def encounters(tree):
    path = "res/field/encounters/encounters_maniac_tunnel.json"
    with archive("sinnoh", [path]) as (source, commit):
        table = read(source / path)
    slots = [dict(min_level=s["level"], max_level=s["level"], species=s["species"]) for s in table["land_encounters"]]
    # Platinum has only Geodude and Hippopotas. Use a 1% Geodude slot for Onix.
    if len(slots) != 12 or slots[10]["species"] != "SPECIES_GEODUDE":
        raise ValueError(slots)
    slots[10]["species"] = "SPECIES_ONIX"
    path = tree / "src/data/wild_encounters.json"
    data = read(path)
    for time in ("Morning", "Day", "Evening", "Night"):
        data["wild_encounter_groups"][0]["encounters"].append(dict(
            map=morti.map_id(TUNNEL), base_label="gM166Tunnel_"+time,
            land_mons=dict(encounter_rate=table["land_rate"], mons=slots)))
    write_json(path, data)
    return commit


def install(tree, budget):
    root = tree / "data/maps"
    names = {outer for outer, *_ in DOORS} | {"Route6_Frlg", "Johto_MahoganyTown", "Sinnoh_ROUTE_222",
                                             "Sinnoh_JUBILIFE_TV_2F_GALLERY"}
    rooms = {n: read(root / n / "map.json") for n in names}
    layouts, pins = stage(tree, rooms)
    geometry(tree, rooms, layouts)
    pins["sinnoh"] = encounters(tree)
    d = Dialogue(tree)
    plots = berries(tree, rooms)
    scripts = services(tree, rooms, d)
    for n, room in rooms.items():
        directory = root / room["name"]
        directory.mkdir(parents=True, exist_ok=True)
        if n in JOHTO + SINNOH:
            if n == ALPH:
                scripts.extend(chambers(room, d))
            else:
                scripts.append(room["name"] + "_MapScripts::\n\t.byte 0")
        if len(room["object_events"]) > 64 or viewport(room["object_events"]) > 16:
            raise ValueError(n)
        write_json(directory / "map.json", room)
    palettes = budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError(palettes)
    append(tree / "data/scripts/horizon_world_championship.inc",
           ".ifdef HorizonM5Enabled\n" + "\n".join(scripts + d.scripts) + "\n.endif")
    return dict(pins=pins, maps=IDS, flags=FLAGS, plots=plots, palettes=palettes, max_px=d.max_width)


# (left, row, length) of the native dirt strips. Keep released residents
# in place in Solaceon and Pastoria and move their strips two rows south.
PLOTS = {
    "FLOAROMA_TOWN": [(20, 14, 2), (23, 14, 2)], "ROUTE_205_SOUTH": [(10, 84, 2)],
    "ROUTE_205_NORTH": [(22, 7, 4)], "ROUTE_208": [(51, 12, 4)], "ROUTE_209": [(22, 46, 2)],
    "ROUTE_212_SOUTH": [(113, 21, 4)], "SOLACEON_TOWN": [(23, 31, 4)], "PASTORIA_CITY": [(34, 27, 4)],
    "FightArea": [(31, 12, 4)], "ROUTE_206": [(9, 112, 2)], "ResortArea": [(4, 21, 2), (13, 21, 2)],
}


def berries(tree, rooms):
    terrain = Terrain(tree)
    # Morti uses the same behavior on ordinary ground (notably 0x10C),
    # cliffs and strip centers. Clear that byte only on Morti banks.
    for name, file in terrain.banks.items():
        if not name.startswith("gTileset_SinnohMorti"):
            continue
        path = tree / file
        attrs = bytearray(path.read_bytes())
        if 0xA0 in attrs[::2]:
            attrs[::2] = attrs[::2].replace(b"\xa0", b"\x00")
            path.write_bytes(attrs)
    # Clone all three soil shapes into slots unused by any layout or border.
    primary = "gTileset_SinnohMortiGeneral"
    used = set()
    for layout in terrain.layouts.values():
        if layout["primary_tileset"] == primary:
            for field in ("blockdata_filepath", "border_filepath"):
                used.update(v & 1023 for v, in struct.iter_unpack("<H", (tree / layout[field]).read_bytes()))
    clones = (0x2C, 0x2D, 0x2E)
    if used.intersection(clones):
        raise ValueError("Sinnoh soil slots no longer free")
    bank = tree / terrain.banks[primary]
    for path, stride in ((bank, 2), (bank.with_name("metatiles.bin"), 16)):
        raw = bytearray(path.read_bytes())
        for i, dest in enumerate(clones):
            src = 0x14B+i
            raw[dest*stride:(dest+1)*stride] = raw[src*stride:(src+1)*stride]
            if stride == 2:
                raw[dest*stride] = 0xA0
        path.write_bytes(raw)

    plots = []
    for key, strips in PLOTS.items():
        name = "Sinnoh_" + key
        room = rooms[name] = read(tree / "data/maps" / name / "map.json")
        layout = terrain.layouts[room["layout"]]
        cells = (tree / layout["blockdata_filepath"]).read_bytes()
        changes = {}
        if key == "ResortArea":
            # The resident at (14, 22) faces away from the last plot.
            # Open the east side of its hedge without moving that actor.
            if struct.unpack_from("<H", cells, 2*(21*layout["width"]+15))[0] != 0x05A2:
                raise ValueError("Resort Area hedge changed")
            changes[15, 21] = 0x3001
        for x, y, length in strips:
            row = y + (2 if key in ("SOLACEON_TOWN", "PASTORIA_CITY") else 0)
            for dx in range(length):
                u = x+dx
                shape = 0 if not dx else 2 if dx == length-1 else 1
                old, = struct.unpack_from("<H", cells, 2*(y*layout["width"]+u))
                if old != 0x314B+shape or layout["primary_tileset"] != primary:
                    raise ValueError((key, u, y, old))
                if row != y:
                    changes[u, y] = 0x3001
                changes[u, row] = 0x3000 | clones[shape]
                if any((e["x"], e["y"]) == (u, row) for e in room["object_events"]+room["warp_events"]+room["bg_events"]):
                    raise ValueError((key, u, row))
                number = 90 + len(plots)
                if number >= 128:
                    raise ValueError("SaveBlock1 Berry tree overflow")
                obj = object_event(u, row, "BERRY_TREE", "BerryTreeScript")
                obj.update(movement_type="MOVEMENT_TYPE_BERRY_TREE_GROWTH", trainer_sight_or_berry_tree_id=str(number))
                room["object_events"].append(obj)
                plots.append((room["id"], u, row, number))
        edit_cells(tree, layout, changes)
    return plots


def services(tree, rooms, dialogue):
    def actor(n, x, y, gfx, key, line=None):
        script = PREFIX + key
        if line:
            dialogue.message(script, line, "NPC")
        rooms[n]["object_events"].append(object_event(x, y, gfx, script))

    for n, (x, y, gfx, line) in zip(CABINS[1:], (
        (2, 4, "HIKER", "The farther we sail, the shorter the lighthouse gets."),
        (1, 4, "WOMAN_2", "I booked a window seat. My Wingull prefers the rail."),
        (4, 5, "SAILOR", "Your cabin is the first one on the left. The bed is yours for the voyage."),
        (2, 5, "GENTLEMAN", "I set my watch by the horn. Two blasts mean we're leaving port."),
        (4, 4, "LITTLE_GIRL", "My sister and I count the Tentacool in our wake. She always wins!"),
    ), strict=True):
        actor(n, x, y, gfx, n, line)
    rooms[CABINS[0]]["bg_events"].extend(sign(6, y, "HorizonM163_Rest") for y in (3, 4))
    actor(BARN, 13, 5, "SPECIES(MILTANK)", "Miltank")
    actor(BARN, 10, 9, "LITTLE_GIRL", "Care", "Moomoo is in the northeast stall. She likes Oran Berries best.")
    actor(HOUSE, 4, 4, "OLD_MAN", "Milk")
    actor(HOUSE, 7, 5, "WOMAN_3", "Farm", "We bottle the milk here while it's still warm from the barn.")
    actor(BILL, 8, 7, "LITTLE_GIRL", "Sister", "My brother Bill is out in Goldenrod. Ask him about Eevee!")
    actor(BILL, 8, 4, "WOMAN_3", "Mother", "Bill used to fill the house with boxes. Now he keeps them all on a PC.")
    actor(CAFE, 4, 3, "SAILOR", "Sailor", "Push a boulder into a corner and even Strength can't pull it out. Leave the room to reset it.")
    actor(CAFE, 1, 4, "WOMAN_2", "Patron", "The sailors all turn to look when the lighthouse beam sweeps across the window.")
    actor(POWER, 4, 4, "PSYCHIC_M", "Power")
    actor(GURU, 5, 4, "FISHERMAN", "Guru", "Measure a Magikarp from its nose to the tip of its tail. My biggest one bent the ruler!")
    actor(INN, 5, 5, "OLD_MAN", "Inn", "The last guest dreamed of Newmoon Island. When he woke, he whispered one name. Darkrai.")
    rooms[INN]["bg_events"].extend(sign(x, y, "HorizonM163_Rest") for x in (8, 9) for y in (2, 3))
    actor(TUNNEL, 6, 6, "MANIAC", "Maniac", "I dig toward Solaceon as you collect Unown. Listen for Hippopotas under the gravel!")
    path = tree / "data/scripts/horizon_m84b_johto.inc"
    replace(path, "\tmsgbox HorizonM84b_Text_KurtAfter, MSGBOX_DEFAULT\n\tgoto HorizonM2b_Release",
            "\tmsgbox HorizonM84b_Text_KurtAfter, MSGBOX_DEFAULT\n\tgoto HorizonM166_Kurt")
    for key, line in {
        "Cure": "Moomoo looks weak. Feed her an Oran Berry?", "Hungry": "She needs an Oran Berry.",
        "Better": "Moomoo jumps to her feet! The farmer can sell milk again.", "Moo": "Moomoo nuzzles your hand.",
        "Sick": "No milk today. Our Miltank is sick. Could you look in on her next door?",
        "Sale": "Fresh Moomoo Milk! One bottle costs ¥500. A dozen costs ¥6,000.",
        "One": "One bottle", "Twelve": "A dozen", "Money": "You don't have enough money.",
        "Full": "There's no room in your Bag.", "TM": "Each Pokémon has a power of its own. Try this TM for Hidden Power.",
        "Learn": "Hidden Power can have a different type for each Pokémon.",
        "Craft": "KURT: Pick an Apricorn from my basket or let me make one into a Ball.",
        "Pick": "Pick an Apricorn", "Make": "Make a Ball", "Choose": "Which color would you like?",
        "Missing": "Pick that color from my basket first.",
    }.items():
        dialogue.text(PREFIX+key+"Text", line)
    scripts = [Path(__file__).with_suffix(".inc").read_text().format(**FLAGS)]
    for action in ("Pick", "Make"):
        scripts.extend([PREFIX+action+"::", "\tmessage HorizonM166_ChooseText", "\twaitmessage"])
        for i, (color, ball) in enumerate(BALLS):
            label = dialogue.text(PREFIX+action+color+"Text", color if action == "Pick" else f"{color} - {ball}")
            scripts.append(f"\tdynmultipush {label}, {i+1}")
        scripts.extend(["\tdynmultipush HorizonWorld_CancelText, 127",
                        "\tdynmultistack 0, 0, FALSE, 8, 0, 0, DYN_MULTICHOICE_CB_NONE", "\tswitch VAR_RESULT"])
        scripts.extend(f"\tcase {i+1}, {PREFIX}{action}{color}" for i, (color, _) in enumerate(BALLS))
        scripts.append("\tgoto HorizonM166_End")
        for color, ball in BALLS:
            nut = f"ITEM_{color.upper()}_APRICORN"
            item = nut if action == "Pick" else f"ITEM_{ball.upper()}_BALL"
            scripts.append(PREFIX+action+color+"::")
            if action == "Make":
                scripts.extend([f"\tcheckitem {nut}", "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM166_Missing"])
            scripts.extend([f"\tcheckitemspace {item}", "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM166_Full",
                            f"\tgiveitem {item}", "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM166_End"])
            if action == "Make":
                scripts.append(f"\tremoveitem {nut}")
            scripts.append("\tgoto HorizonM166_End")
    return scripts


# Upper puzzle pedestal, clue, answer and cache in the chamber below.
PUZZLES = (
    (20, 4, "Four eyes peer from beneath a shell on the seabed.", "Kabuto", "HARD_STONE"),
    (4, 4, "Seven colors trail behind its wings.", "Ho-Oh", "CHARCOAL"),
    (4, 21, "Ten arms reach from a spiral shell.", "Omanyte", "MYSTIC_WATER"),
    (20, 21, "A shadow with jagged teeth glides over the cliffs.", "Aerodactyl", "SHARP_BEAK"),
)


def chambers(room, dialogue):
    """Solve the inscription to open the corresponding HnS north passage."""
    script = room["name"] + "_MapScripts"
    init = [script+"::", "map_script MAP_SCRIPT_ON_LOAD, HorizonM166_Walls", ".byte 0", "HorizonM166_Walls:"]
    body = []
    dialogue.text(PREFIX+"WrongText", "The stones don't fit.")
    dialogue.text(PREFIX+"OpenedText", "A passage opens in the north wall!")
    dialogue.text(PREFIX+"SolvedText", "The Unown point to the north wall.")
    dialogue.text(PREFIX+"CacheText", "Something glitters under the stone.")
    dialogue.text(PREFIX+"EmptyText", "The Unown spell out a message. We see with the eyes of the past.")
    for i, (_, _, _, answer, _) in enumerate(PUZZLES):
        dialogue.text(f"{PREFIX}Answer{i}Text", answer)
    for i, (x, y, line, _, item) in enumerate(PUZZLES):
        label = f"{PREFIX}Stone{i}"
        solved, claimed = FLAGS[f"Puzzle{i}"], FLAGS[f"Reward{i}"]
        doorway = f"setmetatile {x+1}, {y-3}, 0x308, FALSE"
        init.extend([f"goto_if_unset {solved}, {label}Closed", doorway, label+"Closed:"])
        slot = len(room["warp_events"])
        warp(room, x+1, y-3, room["id"], slot+1)
        warp(room, x, y+39, room["id"], slot)
        room["bg_events"].extend(sign(u, y, label) for u in (x, x+1))
        room["bg_events"].extend(sign(u, y+32, label+"Cache") for u in (x, x+1))
        dialogue.text(label+"Text", "The Unown spell out a clue. " + line)
        body.extend([label+"::", "lockall", f"goto_if_set {solved}, {label}Solved",
                     f"msgbox {label}Text, MSGBOX_DEFAULT", "closemessage",
                     *(f"dynmultipush {PREFIX}Answer{j}Text, {j+1}" for j in range(4)),
                     "dynmultistack 0, 0, FALSE, 4, 0, 0, DYN_MULTICHOICE_CB_NONE",
                     "goto_if_eq VAR_RESULT, MULTI_B_PRESSED, HorizonM166_Release",
                     f"goto_if_ne VAR_RESULT, {i+1}, HorizonM166_Wrong", f"setflag {solved}", doorway,
                     "special DrawWholeMapView", "playse SE_SWITCH", "msgbox HorizonM166_OpenedText, MSGBOX_DEFAULT",
                     "goto HorizonM166_Release", label+"Solved:", "msgbox HorizonM166_SolvedText, MSGBOX_DEFAULT",
                     "goto HorizonM166_Release", label+"Cache::", "lockall", f"goto_if_set {claimed}, HorizonM166_Empty",
                     "msgbox HorizonM166_CacheText, MSGBOX_DEFAULT", f"checkitemspace ITEM_{item}",
                     "goto_if_eq VAR_RESULT, FALSE, HorizonM166_NoSpace", f"giveitem ITEM_{item}",
                     "goto_if_eq VAR_RESULT, FALSE, HorizonM166_Release", f"setflag {claimed}", "goto HorizonM166_Release"])
    body.extend(["HorizonM166_Wrong:", "msgbox HorizonM166_WrongText, MSGBOX_DEFAULT", "goto HorizonM166_Release",
                 "HorizonM166_Empty:", "msgbox HorizonM166_EmptyText, MSGBOX_DEFAULT", "goto HorizonM166_Release",
                 "HorizonM166_NoSpace:", "msgbox HorizonM166_FullText, MSGBOX_DEFAULT", "HorizonM166_Release:",
                 "releaseall", "end"])
    return [s if s.endswith(":") else "\t"+s for s in init+["end"]+body]
