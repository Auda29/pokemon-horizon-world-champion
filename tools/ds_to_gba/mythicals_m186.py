"""M5 solo Mythicals. Only the HZSV receipts survive a change of map."""

import re
from struct import pack

from . import origin_m186, paradise_m186, sinnoh_m94_expansion as morti
from .department_stores_m5 import sign
from .donor_parity_m5 import archive
from .donor_placement_m5 import viewport
from .johto_m93_legendaries import add_transition
from .kanto_living_m5 import Dialogue
from .m3 import object_event
from .pilot import append, write_json
from .regional_services_m5 import replace
from .sinnoh_polish_m5 import read

PREFIX = "HorizonM186_"
FOREST, FLOWERS, HALL = NEW = ("NewmoonIsland_Forest", "FlowerParadise", "HallOfOrigin")
IDS = {morti.map_id(n): 0x543B+i for i, n in enumerate(NEW)}
MANSION = "Kanto_CinnabarMansion1F"
CINNABAR = "CinnabarIsland_Frlg"
MANSION_ID = "MAP_KANTO_CINNABAR_MANSION_1F"
IDS[MANSION_ID] = 0x4F05
INN = "Sinnoh_CanalaveCity_HarborInn"
ROCK = "Sinnoh_Route224"
SUMMIT = "Sinnoh_SPEAR_PILLAR"
MEW, DEOXYS = "FarawayIsland_Interior", "BirthIsland_Exterior"
SHRINE, WHITE = "Johto_IlexForest", "MossdeepCity"
TIER = (50, 3, 82)
WILD = {
    "Mew": (MEW, (14, 17), TIER, "A pink tail flicks above the grass. Mew is watching you!"),
    "Celebi": (SHRINE, (32, 36), TIER, "The leaves hang still in midair. Celebi calls from the shrine!"),
    "Jirachi": (WHITE, (57, 21), TIER, "The tags on Jirachi's head flutter in a breeze you cannot feel."),
    "Deoxys": (DEOXYS, (15, 12), (52, 6, 70), "The meteorite splits. Two strands twist into the shape of Deoxys!"),
    "Darkrai": (FOREST, (11, 10), (60, 5, 84), "Your shadow slips away across the water. Darkrai rises in its place!"),
    "Shaymin": (FLOWERS, (15, 13), TIER, "A flower sneezes. Two bright eyes peek out of the petals!"),
    "Arceus": (HALL, (8, 7), (80, 10, 90), "The last note of the flute still hangs in the air. Arceus opens its eyes."),
}
# Destination, arrival, south exit row, return tile, quest prompt.
PATHS = {
    "Darkrai": (INN, (8, 12), (8, 9), (8, 3),
                "The boy sleeps soundly now. A cold wind stirs the sheets. Dream of Newmoon Island?"),
    "Shaymin": (ROCK, (15, 20), (14, 15, 16), (37, 13),
                "You trace a name in thanks. Flowers spread across the sea! Follow them to Flower Paradise?"),
    "Arceus": (SUMMIT, (8, 28), (7, 8, 9), (14, 5),
               "The Azure Flute answers the World Champion. Climb the stairs of light to the Hall of Origin?"),
}


def stage(tree, rooms):
    with archive("sinnoh_gba", ["data/layouts", *(f"data/maps/{n}/map.json" for n in NEW)]) as (source, pin):
        data = morti.import_layouts(tree, source, rooms, NEW, 0x543B)
    for (name, (outside, *_)), layout in zip(PATHS.items(), data["layouts"][-3:], strict=True):
        n = WILD[name][0]
        room = rooms[n]
        room.update(warp_events=[], region_map_section=rooms[outside]["region_map_section"],
                    show_map_name=False, map_type="MAP_TYPE_INDOOR")
        if n == FOREST:
            room.update(weather="WEATHER_SHADE", music="MUS_HORIZON_OLD_CHATEAU")
            (tree / layout["border_filepath"]).write_bytes(pack("<4H", 0x5DE, 0x5DF, 0x5D6, 0x5D7))
        elif n == FLOWERS:
            room["music"] = "MUS_HORIZON_FLOAROMA"
            paradise_m186.install(tree, layout)
        else:
            room["music"] = "MUS_HORIZON_HALL_OF_ORIGIN"
            origin_m186.hall(tree, layout)
    write_json(tree / "data/layouts/layouts.json", data)
    # The FRLG Mansion slot is retired in the HGSS timeline. Reopen just
    # the ground-floor research office under the ash, using a live layout.
    groups_path = tree / "data/maps/map_groups.json"
    groups = read(groups_path)
    kanto = groups["gMapGroup_KantoHgss"]
    if len(kanto) != 5 or groups["group_order"][79] != "gMapGroup_KantoHgss":
        raise ValueError("Released Kanto annex changed")
    kanto.append(MANSION)
    write_json(groups_path, groups)
    # mapjson reserves NULL entries for retired Kanto names. Extend its
    # inclusion list only here, after the frozen M4 conversion has finished.
    anchor = 'map_name != "Kanto_Route28_Link"'
    replace(tree / "tools/mapjson/mapjson.cpp", anchor, anchor + f' && map_name != "{MANSION}"')
    office = read(tree / "data/maps/AbandonedShip_CaptainsOffice/map.json")
    office.update(name=MANSION, id=MANSION_ID, region="REGION_KANTO", map_type="MAP_TYPE_INDOOR",
                  region_map_section="MAPSEC_CINNABAR_ISLAND", show_map_name=False, allow_cycling=False,
                  allow_escaping=False, object_events=[], bg_events=[], warp_events=[], coord_events=[
                      dict(type="trigger", x=x, y=6, elevation=0, var="VAR_TEMP_1", var_value="0",
                           script=PREFIX+"MansionExit") for x in (7, 8)])
    rooms[MANSION] = office
    return pin


class QuestDialogue(Dialogue):
    def width(self, line):
        # The ferry inserts the battle level at runtime. Reserve three digits
        # while wrapping, but keep the variable in the emitted dialogue.
        return super().width(line.replace("{STR_VAR_1}", "100"))


def install(tree, budget):
    root = tree / "data/maps"
    rooms, actors, body = {}, {}, []
    dialogue = QuestDialogue(tree)

    def room(n):
        if n not in rooms:
            rooms[n] = read(root / n / "map.json")
        return rooms[n]

    for outside, *_ in PATHS.values():
        room(outside)
    pin = stage(tree, rooms)
    flags = dict(re.findall(r"^    HORIZON_MYTHICAL_(\w+) = (\d+),", (tree / "include/horizon_gba_save.h").read_text(), re.M))

    def emit(*lines):
        body.extend(line if line.endswith(":") else "\t" + line for line in lines)

    def message(key, value, kind="DEFAULT"):
        return f'msgbox {dialogue.text(PREFIX+key+"Text", value)}, MSGBOX_{kind}'

    def bit(name, op="GetMythicalFlag"):
        emit(f"setvar VAR_0x8004, {flags[name.upper()]}", f"specialvar VAR_RESULT, HorizonM5_{op}")

    def check(name, branch, expected="FALSE"):
        bit(name)
        emit(f"goto_if_eq VAR_RESULT, {expected}, {PREFIX}{branch}")

    def set_bit(name):
        bit(name, "SetMythicalFlag")

    def eligible(name):
        bit(name, "MythicalEligible")
        emit(f"goto_if_eq VAR_RESULT, FALSE, {PREFIX}Locked")

    def start(key):
        emit(PREFIX+key+"::", "lockall")

    def bind(n, key, *, position=None, gfx=None, local=None):
        data = room(n)
        objects = data["object_events"]
        script = PREFIX+key
        if gfx:
            objects.append(object_event(*position, gfx, script))
            local = len(objects)
        if local:
            obj = objects[local-1]
            obj.update(script=script, movement_type="MOVEMENT_TYPE_FACE_DOWN", movement_range_x=0, movement_range_y=0)
            position = obj["x"], obj["y"]
        else:
            bg = data["bg_events"]
            old = next((e for e in bg if (e["x"], e["y"]) == position), None)
            if old:
                old["script"] = script
            else:
                bg.append(sign(*position, script))
        actors[key] = dict(map=data["id"], script=script, local_id=local, position=position)

    def sail(key, prompt, dest, xy):
        emit(message(key, prompt, "YESNO"), "goto_if_eq VAR_RESULT, NO, HorizonM186_End",
             f'warp {room(dest)["id"]}, 255, {xy[0]}, {xy[1]}', "waitstate", "goto HorizonM186_End")

    bind(CINNABAR, "Ash", position=(7, 10))
    start("Ash")
    sail("Ash", "A stairway leads under the ash. Enter the ruins of Pokémon Mansion 1F?", MANSION, (7, 5))
    emit(MANSION+"_MapScripts::", ".byte 0")
    start("MansionExit")
    emit("warp MAP_CINNABAR_ISLAND, 255, 7, 11", "waitstate", "goto HorizonM186_End")
    bind(MANSION, "Journal", position=(3, 4), gfx="SCIENTIST_1")
    start("Journal")
    eligible("Mew")
    set_bit("Mew_Unlocked")
    emit(message("Journal", "See this sketch in the journal? That coastline matches a sea chart! Take it to Vermilion Harbor."),
         "goto HorizonM186_End")
    harbor = "Kanto_VermilionCity_HarborGate"
    bind(harbor, "Chart", local=1)
    start("Chart")
    check("Mew_Unlocked", "NoChart")
    sail("Chart", "That chart marks Faraway Island. Shall we sail?", "FarawayIsland_Entrance", (13, 38))
    emit(PREFIX+"NoChart:", message("NoChart", "I need a sea chart. Try the research team in Cinnabar's mansion."),
         "goto HorizonM186_End")

    kurt = "Johto_AzaleaTown_KurtsHouse"
    bind(kurt, "Kurt", local=2)
    emit(PREFIX+"Kurt::")
    bit("Celebi", "MythicalEligible")
    emit("goto_if_eq VAR_RESULT, FALSE, HorizonM84b_Kurt")
    bit("Celebi_Unlocked")
    emit("goto_if_eq VAR_RESULT, TRUE, HorizonM84b_Kurt", "lockall", "faceplayer")
    set_bit("Celebi_Unlocked")
    emit(message("Kurt", "KURT: I found a leaf inside the GS Ball. It's still green after all these years! Set the ball on the Ilex Forest shrine. Take a Pichu there, too. I saw some tiny tracks!"),
         "goto HorizonM186_End")
    bind("MossdeepCity_SpaceCenter_1F", "Comet", local=2)
    start("Comet")
    eligible("Jirachi")
    set_bit("Jirachi_Unlocked")
    emit(message("Comet", "Once in a thousand years the comet passes over Mossdeep. Make a wish at the white rock outside!"),
         "goto HorizonM186_End")
    lily = "LilycoveCity_Harbor"
    bind(lily, "Meteor", local=3)
    start("Meteor")
    eligible("Deoxys")
    set_bit("Deoxys_Unlocked")
    # Preview the same base-target tier as the battle, without
    # generating a Pokémon or consuming RNG.
    floor, offset, cap = WILD["Deoxys"][2]
    emit(f"setvar VAR_0x8005, {floor}", f"setvar VAR_0x8006, {offset}", f"setvar VAR_0x8007, {cap}",
         "specialvar VAR_RESULT, HorizonM5_MythicalLevel", "buffernumberstring STR_VAR_1, VAR_RESULT")
    sail("Meteor", "A meteor fell near Birth Island.\nDEOXYS awaits at Lv. {STR_VAR_1}!\nShall we sail to Birth Island?",
         "BirthIsland_Harbor", (8, 4))
    for key, n, dest, xy, port in (("Mainland", "FarawayIsland_Entrance", harbor, (7, 8), "Vermilion"),
                                   ("Home", "BirthIsland_Harbor", lily, (4, 13), "Lilycove")):
        bind(n, key, local=1)
        start(key)
        sail(key, f"Sail back to {port} Harbor?", dest, xy)

    # Keep column 12 clear. It is the only route to the ferry and Envoy.
    bind("Sinnoh_CANALAVE_HARBOR", "Courier", position=(14, 6), gfx="SAILOR")
    start("Courier")
    eligible("Manaphy")
    check("Manaphy", "Received", "TRUE")
    emit("specialvar VAR_RESULT, CalculatePlayerPartyCount", "goto_if_ge VAR_RESULT, PARTY_SIZE, HorizonM186_Full",
         message("Egg", "A Ranger found this blue Egg adrift in a warm current. Please look after it!"),
         "giveegg SPECIES_MANAPHY", "goto_if_eq VAR_RESULT, MON_CANT_GIVE, HorizonM186_Full")
    set_bit("Manaphy")
    emit("playfanfare MUS_OBTAIN_ITEM", message("Gift", "You received the Manaphy Egg!"), "waitfanfare",
         "goto HorizonM186_End", PREFIX+"Received:",
         message("Received", "Leave Manaphy with Ditto at Day Care. Their little Phione loves warm water."),
         "goto HorizonM186_End", PREFIX+"Full:", message("Full", "Make room in your party. I'll keep the Egg warm."),
         "goto HorizonM186_End")

    for name, (outside, arrival, exits, back, prompt) in PATHS.items():
        key = name+"Path"
        bind(outside, key, position=(back[0], back[1]-1))
        if outside != SUMMIT:
            bind(outside, key, position=(back[0]+1, back[1]-1))
        if outside == INN:
            for event in room(INN)["bg_events"]:
                if event["script"] == "HorizonM163_Rest":
                    event["script"] = PREFIX+key
        start(key)
        if outside == INN:
            emit("call HorizonM8_HealParty")
        eligible(name)
        set_bit(name+"_Unlocked")
        n = WILD[name][0]
        sail(key, prompt, n, arrival)
        for x in exits:
            room(n)["coord_events"].append(dict(type="trigger", x=x, y=arrival[1]+1, elevation=0,
                                                var="VAR_TEMP_1", var_value="0", script=PREFIX+name+"Return"))
        start(name+"Return")
        emit(f'warp {room(outside)["id"]}, 255, {back[0]}, {back[1]}', "waitstate", "goto HorizonM186_End")

    # Keep both islands' native IDs. These short scenes do not consume the
    # event-ticket puzzle variables or move either target out of reach.
    emit(PREFIX+"MewTurn:", "playse SE_M_JUMP_KICK", "applymovement 1, "+PREFIX+"MewPeek",
         "waitmovement 1", "return", PREFIX+"MewPeek:", "face_left", "delay_8", "face_right",
         "delay_8", "jump_in_place_left_right", "face_player", "step_end")
    emit(PREFIX+"DeoxysSplit:",
         # A save made on the island before this update can already have
         # Deoxys visible. Never start the effect on a missing rock.
         "goto_if_eq VAR_LAST_TALKED, LOCALID_BIRTH_ISLAND_DEOXYS, "+PREFIX+"DeoxysReady",
         "setfieldeffectargument 0, LOCALID_BIRTH_ISLAND_EXTERIOR_ROCK",
         "setfieldeffectargument 1, MAP_NUM(MAP_BIRTH_ISLAND_EXTERIOR)",
         "setfieldeffectargument 2, MAP_GROUP(MAP_BIRTH_ISLAND_EXTERIOR)",
         "dofieldeffect FLDEFF_DESTROY_DEOXYS_ROCK", "waitfieldeffect FLDEFF_DESTROY_DEOXYS_ROCK",
         "setflag FLAG_TEMP_F", "clearflag FLAG_TEMP_1F", "addobject LOCALID_BIRTH_ISLAND_DEOXYS",
         "setvar VAR_LAST_TALKED, LOCALID_BIRTH_ISLAND_DEOXYS", "delay 24", PREFIX+"DeoxysReady:", "return")
    replace(tree / "src/faraway_island.c", "bool8 IsMewPlayingHideAndSeek(void)\n{",
            "bool8 IsMewPlayingHideAndSeek(void)\n{\n#ifdef HORIZON_M5_WORLD\n    return FALSE;\n#endif")
    for name, (n, xy, tier, intro) in WILD.items():
        label = PREFIX+name
        data = room(n)
        if any(o.get("flag") in ("FLAG_TEMP_1F", "FLAG_TEMP_F") for o in data["object_events"]):
            raise ValueError(f"{n}: temporary visibility flag collision")
        summoned = n in (WHITE, SHRINE)
        if n in (MEW, DEOXYS):
            local = 1 if n == MEW else 2
            obj = data["object_events"][local-1]
            obj.update(x=xy[0], y=xy[1], graphics_id=f"OBJ_EVENT_GFX_SPECIES({name.upper()})")
            bind(n, name, local=local)
            if n == DEOXYS:
                # Preserve both original object IDs, ranges and flag owners.
                # The triangle now shares Deoxys's script and position.
                data["object_events"][0].update(x=xy[0], y=xy[1], flag="FLAG_TEMP_F", script=label)
                actors[name]["local_id"] = 1
                data["music"] = "MUS_SEALED_CHAMBER"
            path = root / n / "scripts.inc"
            anchor = n+"_MapScripts::\n"
            replace(path, anchor, anchor+"\t.ifdef HorizonM5Enabled\n\t.byte 0\n\t.endif\n")
        else:
            bind(n, name, position=xy, gfx=f"SPECIES({name.upper()})")
            local = actors[name]["local_id"]
        obj = data["object_events"][local-1]
        obj["flag"] = "FLAG_TEMP_1F"
        if n == WHITE:
            obj["elevation"] = 7  # The Space Center terrace is above the town.
        if n in NEW:
            emit(data["name"]+"_MapScripts::", "map_script MAP_SCRIPT_ON_TRANSITION, "+label+"Load",
                 "map_script MAP_SCRIPT_ON_LOAD, "+label+"Load", ".byte 0", label+"Load:", "call "+label+"Entry", "end")
        else:
            add_transition(root / n / "scripts.inc", n, [label+"Entry"], milestone="M186")
        emit(label+"Entry:", "setflag FLAG_TEMP_1F")
        if n == DEOXYS:
            emit("setflag FLAG_TEMP_F")
        if not summoned:
            check(name+"_Unlocked", name+"Done")
            check(name, name+"Done", "TRUE")
            emit("clearflag FLAG_TEMP_F" if n == DEOXYS else "clearflag FLAG_TEMP_1F", label+"Done:")
        emit("return")
        if summoned:
            bind(n, name+"Call", position=xy)
            start(name+"Call")
            check(name+"_Unlocked", "Locked")
            check(name, "Quiet", "TRUE")
            emit("goto_if_set FLAG_TEMP_F, HorizonM186_Quiet",
                 message(name+"Call", "The GS Ball opens. A green light drifts down through the branches!" if n == SHRINE
                         else "You make a wish. A star falls into the white rock!"),
                 "closemessage", "playse SE_SHINY", "clearflag FLAG_TEMP_1F", f"addobject {local}",
                 "delay 40", "goto HorizonM186_End")
        emit(label+"::")
        check(name+"_Unlocked", "Locked")
        check(name, "Quiet", "TRUE")
        text = dialogue.text(label+"Intro", intro)
        scene = {MEW: ", "+PREFIX+"MewTurn", DEOXYS: ", "+PREFIX+"DeoxysSplit"}.get(n, "")
        emit(f"horizon_static_battle SPECIES_{name.upper()}, {', '.join(map(str, tier))}, {text}, "
             "BattleSetup_StartLegendaryBattle, HorizonM186_End, HorizonM5_PrepareMythicalBattle"+scene,
             "goto_if_ne VAR_RESULT, B_OUTCOME_CAUGHT, HorizonM186_Withdraw")
        set_bit(name)
        emit("removeobject VAR_LAST_TALKED", "goto HorizonM186_End")
    emit(PREFIX+"Withdraw:", "setflag FLAG_TEMP_F", "removeobject VAR_LAST_TALKED",
         message("Withdraw", "It slipped away. Leave this place and return to try again."), "goto HorizonM186_End",
         PREFIX+"Quiet:", message("Quiet", "All is quiet now."), "goto HorizonM186_End",
         PREFIX+"Locked:", message("Locked", "The time has not yet come."), PREFIX+"End:", "releaseall", "end")
    for data in rooms.values():
        folder = root / data["name"]
        folder.mkdir(exist_ok=True)
        write_json(folder / "map.json", data)
    palettes = budget(tree, rooms)
    visible = max(viewport(r["object_events"]) for r in rooms.values())
    templates = max(len(r["object_events"]) for r in rooms.values())
    if max(palettes.values()) > 14 or visible > 16 or templates > 64:
        raise ValueError((palettes, visible, templates))
    specials = ("GetMythicalFlag", "SetMythicalFlag", "MythicalEligible", "PrepareMythicalBattle", "MythicalLevel")
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n" +
           "".join(f"\tdef_special HorizonM5_{s}\n" for s in specials) + ".endif")
    append(tree / "data/scripts/horizon_world_championship.inc",
           ".ifdef HorizonM5Enabled\n" + "\n".join(body + dialogue.scripts) + "\n.endif")
    return dict(maps=IDS, actors=actors, palettes=palettes, viewport=visible, templates=templates, max_px=dialogue.max_width,
                sinnoh_gba=pin, flags={k: int(v) for k, v in flags.items()})
