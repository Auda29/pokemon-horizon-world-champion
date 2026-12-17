"""M5 step scenes. All persistent objects are appended after the regional passes."""
import json

from .m3 import object_event
from .pilot import append, write_json

PREFIX = "HorizonM122_"
PLAYER = "LOCALID_PLAYER"
CLEAR = "\tspecial HorizonSinnoh_ClearStagedActors\n"
END = "\treleaseall\n\tend\n"
OPPOSITE = dict(Up="Down", Down="Up", Left="Right", Right="Left")


def move(actor, action):
    return f"\tapplymovement {actor}, {action}\n\twaitmovement {actor}\n"


def notice(actor, facing):
    return (f"\tsetvar VAR_LAST_TALKED, {actor}\n"
            "\tspecialvar VAR_RESULT, HorizonM5_SelectInterceptActor\n"
            "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM122_NoActor\n"
            + move(actor, "Common_Movement_Face" + facing)
            + move(PLAYER, "Common_Movement_Face" + OPPOSITE[facing])
            + "\tplayse SE_PIN\n" + move(actor, "Common_Movement_ExclamationMark") + "\tdelay 16\n")


def stage(gfx, x, y):
    # The scene slot has no saved template. Never move a distant persistent
    # actor across a map, or leave a temporary actor on a doorway after battle.
    return (f"\tsetvar VAR_0x8004, OBJ_EVENT_GFX_{gfx}\n\tsetvar VAR_0x8005, 0\n"
            f"\tsetvar VAR_0x8006, {x}\n\tsetvar VAR_0x8007, {y}\n"
            "\tspecialvar VAR_RESULT, HorizonSinnoh_StageActor\n")


def message(text):
    return f"\tmsgbox {text}, MSGBOX_DEFAULT\n"


def scenes():
    blocks = []

    def block(name, body):
        blocks.append(f"{PREFIX}{name}::\n{body}")

    def refusal(name, actor, face, text, *, cast=None, back=None, extra="", before=""):
        body = "\tlockall\n" + (stage(*cast) if cast else "") + before + notice(actor, face)
        body += (message(text) if text else "") + extra + "\tclosemessage\n"
        body += move(PLAYER, "Common_Movement_Walk" + back) if back else "\tcall HorizonM122_Retreat\n"
        body += CLEAR if cast else move(actor, "Common_Movement_FaceOriginalDirection")
        block(name, body + END)

    block("NoActor", "\tcall HorizonM122_Retreat\n" + CLEAR + END)
    block("Retreat", "".join(f"\tgoto_if_eq VAR_0x8008, {i}, HorizonM122_Back{direction}\n"
                              for i, direction in enumerate(("Up", "Down", "Right", "Left"), 1)) + "\treturn\n")
    for direction in OPPOSITE:
        block("Back" + direction, move(PLAYER, "Common_Movement_Walk" + direction) + "\treturn\n")

    counts = "\tcall HorizonM84b_BadgeReport\n"
    refusal("BadgesSouth", 1, "Right", None, extra=counts)
    refusal("BadgesNorth", 3, "Left", None, extra=counts)
    refusal("Johto", 1, "Right", "HorizonKanto_Text_JohtoEntry")
    refusal("Silver", 2, "Left", None, extra="\tcall HorizonKanto_SilverReport\n")
    refusal("East", 3, "Right", "HorizonKanto_Text_KantoEntry", extra=counts)
    refusal("Route22", 224, "Right", "HorizonKanto_Text_KantoEntry", cast=("MAN_2", 18, 8), back="Up")
    refusal("Route23", 224, "Right", None, cast=("MAN_2", 19, 8), back="Up", extra=counts)
    refusal("Merchant", 5, "Down", None, extra="\tcall HorizonM84b_IceAdvice\n")
    refusal("Sage", 7, "Right", "HorizonM84b_Text_DenDoor", back="Down")
    refusal("Monk", 1, "Right", "HorizonM93_RainbowLockedText")
    refusal("Petrel", 224, "Down", "HorizonM84b_Text_ArianaLocked", cast=("HORIZON_ARIANA", 15, 17))
    refusal("Temple", 5, "Left", "HorizonM94_TempleLockedText")
    refusal("Bridge", 13, "Left", "HorizonSinnoh_GateMarsText")
    refusal("Jubilife", 14, "Right", "HorizonSinnoh_GateJubilifeText")
    refusal("Forest", 224, "Down", "HorizonSinnoh_GateCherylText", cast=("EXPERT_M", 69, 25))
    refusal("ValorNorth", 224, "Left", None, cast=("MAN_2", 53, 39), extra="\tcall HorizonSinnoh_ValorAdvice\n")
    refusal("ValorSouth", 224, "Left", None, cast=("MAN_2", 53, 59), extra="\tcall HorizonSinnoh_ValorAdvice\n")
    refusal("Bike", 2, "Right", "HorizonSinnoh_GateBikeText")
    block("BarryHome", "\twalk_down\n\twalk_down\n\tstep_end\n")
    barry_steps = move(2, "Common_Movement_WalkUp2")
    barry_home = "\tclosemessage\n" + move(2, PREFIX + "BarryHome")
    refusal("BarryLocked", 2, "Up", "HorizonSinnoh_BarryLeagueLockedText",
            before=barry_steps, extra=barry_home)
    refusal("Registrar", 3, "Up", None, extra=(
        "\tspecialvar VAR_RESULT, HorizonSinnoh_LeagueBegin\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM122_Registered\n"
        + message("HorizonSinnoh_LeagueEntryBadgesText")))
    block("Registered", message("HorizonSinnoh_LeagueEntryText")
          + move(3, "Common_Movement_FaceOriginalDirection") + END)
    pair = move(11, "Common_Movement_FaceLeft")
    refusal("SummitLocked", 6, "Right", "HorizonSinnoh_SummitGruntsLockedText", before=pair,
            extra=move(11, "Common_Movement_FaceDown"))

    def encounter(name, lid, face, *, cast=None, before="", target=None):
        body = "\tlockall\n" + before + (stage(*cast) if cast else "")
        body += notice(224 if cast else lid, face)
        if name.startswith("Barry"):
            rival = target or name
            body += f"\tcall HorizonSinnoh_{rival}Battle\n"
            if cast:
                body += (message(f"HorizonSinnoh_{rival}DoneText") + "\tclosemessage\n\tfadescreen FADE_TO_BLACK\n"
                         + CLEAR + "\tfadescreen FADE_FROM_BLACK\n" + END)
            elif name == "BarryLeague":
                body += (message("HorizonSinnoh_BarryLeagueDoneText") + barry_home
                         + "\tgoto HorizonM122_Registrar\n")
            else:
                body += f"\tgoto HorizonSinnoh_{rival}Done\n"
        else:
            body += f"\tgoto {target or 'HorizonSinnoh_' + name + 'Approach'}\n"
        block(name, body)

    encounter("SummitGrunts", 6, "Right", before=pair)
    # Centre on the aisle before walking to the altar. The rift sequence
    # scrolls from the original interaction cell one step below Mars.
    for name, col, steps in (("SpearTag", 14, 7), ("HQCyrus", 10, 5), ("HQSaturn", 11, 3)):
        for start in range(13 if name == "SpearTag" else 9, 16 if name == "SpearTag" else 11):
            path = ["right" if start < col else "left"] * abs(start - col) + ["up"] * steps
            block(name + str(start), "".join(f"\twalk_{step}\n" for step in path) + "\tstep_end\n")
        first = 13 if name == "SpearTag" else 9
        route = "\tgetplayerxy VAR_0x8004, VAR_0x8005\n"
        for start in range(first, 16 if name == "SpearTag" else 11):
            route += f"\tcall_if_eq VAR_0x8004, {start}, {PREFIX}{name}Walk{start}\n"
            block(name + "Walk" + str(start), move(PLAYER, PREFIX + name + str(start)) + "\treturn\n")
        encounter(name, {"SpearTag": 7, "HQCyrus": 2, "HQSaturn": 3}[name], "Down", before=route)

    encounter("Cheryl", 7, "Down", cast=("HORIZON_CHERYL", 17, 77))
    for name, lid in (("MeadowGrunt", 4), ("WorksKey", 5)):
        encounter(name, lid, "Down", cast=("HORIZON_GALACTIC_GRUNT_M", 10, 46))
    for name, lid, face, cast in (
        ("AzaleaSilver", 6, "Left", None), ("BurnedSilver", 1, "Down", None),
        ("StairSilver", 1, "Right", None), ("RoadSilver", 3, "Down", ("HORIZON_SILVER", 28, 5)),
        ("Ariana", 1, "Down", ("HORIZON_ARIANA", 15, 17)),
    ):
        target = "BurnedSilver" if name == "StairSilver" else name
        encounter(name, lid, face, cast=cast, target=f"HorizonM84b_{target}Battle")
    encounter("Barry203", 3, "Left", cast=("HORIZON_BARRY", 4, 20))
    encounter("BarryHearthome", 13, "Down", cast=("HORIZON_BARRY", 52, 43))
    encounter("BarryHearthomeSouth", 13, "Up", cast=("HORIZON_BARRY", 52, 45), target="BarryHearthome")
    encounter("BarryPastoria", 13, "Down")
    encounter("BarryPastoriaDoor", 13, "Right", target="BarryPastoria")
    encounter("BarryCanalave", 11, "Right", cast=("HORIZON_BARRY", 11, 24))
    encounter("BarryLeague", 2, "Up", before=barry_steps)
    return "\n".join(blocks)


def install(tree, report, budget):
    from .world_championship_m5 import replace_once

    rooms = {}
    talking = []
    appended = []
    for room, lid, x, y, gfx, facing, elevation, script, check in (
        ("Johto_MahoganyTown", 5, 30, 11, "MAN_3", "LEFT", 3, None, "ROCKET_CLIMAX"),
        ("Johto_BlackthornCity", 7, 25, 13, "EXPERT_M", "RIGHT", 3, "HorizonM84b_Text_DenDoor", "CLAIR"),
        ("Johto_TinTower_1F", 1, 8, 5, "EXPERT_M", "RIGHT", 3, "HorizonM93_RainbowLockedText", "WING"),
        ("Sinnoh_ROUTE_205_SOUTH", 13, 17, 65, "HORIZON_GALACTIC_GRUNT_M", "LEFT", 4,
         "HorizonSinnoh_GateMarsText", 135),
        ("Sinnoh_JUBILIFE_CITY", 14, 46, 5, "HORIZON_GALACTIC_GRUNT_M", "RIGHT", 3,
         "HorizonSinnoh_GateJubilifeText", 132),
    ):
        path = tree / "data/maps" / room / "map.json"
        data = rooms[room] = json.loads(path.read_text())
        if len(data["object_events"]) != lid - 1 or any((o["x"], o["y"]) == (x, y)
                for key in ("object_events", "warp_events", "bg_events") for o in data[key]):
            raise ValueError(f"{room}: unsafe guard {lid}")
        name = PREFIX + room
        event = object_event(x, y, gfx, name)
        event.update(elevation=elevation, movement_type="MOVEMENT_TYPE_FACE_" + facing)
        data["object_events"].append(event)
        appended.append(dict(map=data["id"], local_id=lid, position=[x, y], **event))
        if isinstance(check, int):
            ready = (f"\tsetvar VAR_0x8004, {check}\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"
                     "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM122_Open\n")
        elif check == "WING":
            ready = "\tgoto_if_set FLAG_HORIZON_M93_RAINBOW_WING, HorizonM122_Open\n"
        else:
            ready = f"\tjohto_if_flag HORIZON_M4_FLAG_{check}, HorizonM122_Open\n"
        advice = message(script) if script else "\tcall HorizonM84b_IceAdvice\n"
        talking.append(f"{name}::\n\tlock\n\tfaceplayer\n" + ready + advice + END)
    for room, actors in (("SNOWPOINT_CITY", [(5, "LEFT")]),
                         ("ROUTE_206_CYCLING_ROAD_NORTH_GATE", [(2, "RIGHT"), (3, "LEFT")]),
                         ("ROUTE_206_CYCLING_ROAD_SOUTH_GATE", [(2, "RIGHT")])):
        name = "Sinnoh_" + room
        data = rooms[name] = json.loads((tree / "data/maps" / name / "map.json").read_text())
        for lid, facing in actors:
            data["object_events"][lid - 1].update(movement_type="MOVEMENT_TYPE_FACE_" + facing,
                                                   movement_range_x=0, movement_range_y=0)
            resident, = (r for r in report["sinnoh_living"]["actors"]
                         if r["map"] == data["id"] and r["local_id"] == lid)
            resident.update(data["object_events"][lid - 1])
            # Keep the original dialogue (including the postgame Ancient Key)
            # available once the checkpoint opens.
            bit, target = ((203, "HorizonM94_TempleLocked") if room == "SNOWPOINT_CITY"
                           else (137, "HorizonSinnoh_GateBike"))
            label = f"HorizonM85_{room}_Resident{lid}::\n"
            replace_once(tree / "data/scripts/horizon_m85_sinnoh.inc", label, label
                         + f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"
                         + f"\tgoto_if_eq VAR_RESULT, FALSE, {target}\n")
    living = report["sinnoh_living"]
    living["wanderers"] = sum("WANDER" in row["movement_type"] for row in living["actors"])
    for name, data in rooms.items():
        write_json(tree / "data/maps" / name / "map.json", data)
    palettes = budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError(f"Intercept palette overflow: {palettes}")
    for key in ("johto_living", "johto_story", "johto_m93", "sinnoh_living", "sinnoh_m94a", "sinnoh_m94b"):
        census = report[key]["obj_palettes"]
        census.update({room: count for room, count in palettes.items() if room in census})
    report["intercepts"] = dict(guards=appended, obj_palettes=palettes)
    # These are the only two maps with no previous append point. The
    # camera spawner and cold Continue both use this table.
    for region, room, count in (("m84_johto", "MAP_JOHTO_TIN_TOWER_1F", 0),
                                ("m85_sinnoh", "MAP_SINNOH_JUBILIFE_CITY", 13)):
        append(tree / f"include/horizon_{region}_objects.h", f"    case {room}: return {count};")
    path = "data/scripts/horizon_intercepts.inc"
    (tree / path).write_text(".ifdef HorizonM5Enabled\n" + scenes() + "\n".join(talking)
                             + "HorizonM122_Open::\n\tmsgbox HorizonM122_OpenText, MSGBOX_DEFAULT\n" + END
                             + 'HorizonM122_OpenText::\n\t.string "The way is clear. Go ahead!$"\n.endif\n')
    append(tree / "data/specials.inc", "#ifdef HORIZON_M5_WORLD\n\tdef_special HorizonM5_SelectInterceptActor\n#endif")
    append(tree / "data/event_scripts.s", f'\t.include "{path}"')
