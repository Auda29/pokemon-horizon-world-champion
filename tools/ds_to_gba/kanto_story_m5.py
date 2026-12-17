"""Install M8.3b scenes on top of the linked M4 campaign and M8.3a residents."""

import json
import re

from .kanto_living_m5 import Dialogue, Floor, NativeLayout, reject_text
from .kanto_m83b_dialogue import GIFT_DIALOGUE, GYM_DIALOGUE, REMATCH_DEFEATS, STORY_DIALOGUE
from .kanto_story import END, GIFTS, GYMS, LOCK, PREFIX, replace_text, trainer
from .m3 import object_event
from .pilot import append, write_json

STUB_TEXT = re.compile(
    r"ready for a gym battle\?|well fought!|would you like a rematch\?|"
    r"the way is closed for now\.|use it here once you earn the matching kanto badge\.|safe travels!",
    re.I,
)
CANON_TEXT = re.compile(
    r"\bgiovanni\b|\b(?:my|your) (?:mother|mom|father|dad) in (?:hoenn|sinnoh)\b|"
    r"\b(?:norman|barry) is your (?:dad|father|childhood friend)\b|"
    r"(?:teach|learn) (?:\w+ )?(?:cut|fly|surf|strength|flash|rock smash|waterfall|"
    r"dive|whirlpool|rock climb|defog) (?:to|with)\b",
    re.I,
)
TEXT = re.compile(r'^([\w]+)::\n((?:\t.string "[^"\n]*"\n?)+)', re.M)
STRING = re.compile(r'\t.string "([^"\n]*)"')
CONTROLS = re.compile(r"\\[npl]")
PAGE_LIMIT = 208
REACT = "\tcall HorizonKanto_React\n"
RETREAT = "\tcall HorizonKanto_Retreat\n"
SILVER_GRAPHICS = "OBJ_EVENT_GFX_HORIZON_SILVER"
# The last slot is the fallback ace for saves without a recorded starter choice.
SILVER_TRAINERS = (
    ("SilverCape", "SILVER_CAPE", 977, ("Sneasel", "Haunter", "Magneton", "Golbat", "Charmander")),
    ("SilverRoad", "SILVER_ROAD", 978, ("Weavile", "Gengar", "Magnezone", "Alakazam", "Crobat", "Charmander")),
)
ROCKET_HIDE_FLAGS = (
    ("MtMoon_B2F_Frlg", "MoonRocket", "MOON"),
    ("RocketHideout_B4F_Frlg", "HideoutBoss", "HIDEOUT"),
    ("SilphCo_11F_Frlg", "SilphBoss", "SILPH"),
)


def audit_text(label, value):
    cleaned = CONTROLS.sub(" ", value)
    reject_text(label, cleaned)
    if match := STUB_TEXT.search(cleaned) or CANON_TEXT.search(cleaned):
        raise ValueError(f"{label}: obsolete or inconsistent Kanto dialogue: {match[0]}")


def text_entries(source):
    return {match[1]: "".join(STRING.findall(match[2])).removesuffix("$")
            for match in TEXT.finditer(source)}


def msg(name, mode="MSGBOX_DEFAULT"):
    return f"\tmsgbox {PREFIX}Text_{name}, {mode}\n"


def branch(name):
    return f"\tgoto {PREFIX}{name}\n"


def check(bit, name, *, present=True):
    return (f"\tsetvar VAR_0x8004, HORIZON_KANTO_{bit}\n"
            "\tspecialvar VAR_RESULT, HorizonKanto_GetStoryFlag\n"
            f"\tgoto_if_eq VAR_RESULT, {int(present)}, {PREFIX}{name}\n")


def move(name):
    return f"\tapplymovement VAR_LAST_TALKED, {PREFIX}{name}\n\twaitmovement VAR_LAST_TALKED\n"


def sound(name):
    return f"\tplayse {name}\n\twaitse\n"


class Campaign:
    def __init__(self, source):
        preamble, *parts = re.split(r"(?m)^HorizonKanto_(\w+)::\n", source)
        self.preamble = preamble
        self.blocks = dict(zip(parts[::2], parts[1::2], strict=True))
        if len(self.blocks) * 2 != len(parts):
            raise ValueError("Duplicate Kanto campaign label")

    def change(self, name, old, new):
        original = self.blocks[name]
        if original.count(old) != 1:
            raise ValueError(f"Unexpected staged Kanto script {name}: {old!r}")
        self.blocks[name] = original.replace(old, new)

    def source(self):
        return self.preamble + "\n".join(f"{PREFIX}{name}::\n{body.rstrip()}\n"
                                        for name, body in self.blocks.items())


def gyms(campaign):
    for name, code, _, _, _, tm, _ in GYMS:
        ready = "SurgeReady" if name == "Surge" else name
        badge = name + "Badge"
        campaign.change(ready, msg(badge), (
            "\tplayfanfare MUS_OBTAIN_BADGE\n"
            f"\tmessage {PREFIX}Text_{badge}\n"
            "\twaitmessage\n\twaitfanfare\n\twaitbuttonpress\n"
        ))
        reward = f"\tgiveitem ITEM_TM_{tm}\n"
        campaign.change(name + "Reward", reward, msg(name + "TM") + reward)
        # No-intro rematches bypass the defeated check and retain prior wins.
        campaign.change(name + "Rematch", f"\tcleartrainerflag TRAINER_HORIZON_KANTO_{code}_REMATCH\n", "")
        rematch = f"\ttrainerbattle_no_intro TRAINER_HORIZON_KANTO_{code}_REMATCH, "
        campaign.change(name + "Rematch", rematch + f"{PREFIX}Text_{name}Defeat\n",
                        rematch + f"{PREFIX}Text_{name}RematchDefeat\n" + msg(name + "AfterRematch"))
    campaign.change("Blue", "7, HorizonKanto_BorderRefusal", "7, HorizonKanto_BlueLocked")
    campaign.blocks["BlueLocked"] = msg("BlueInside") + END
    campaign.change("BlueRematch", msg("BlueRematch", "MSGBOX_YESNO"),
                    "\tcall HorizonKanto_BlueCareerGreeting\n" + msg("BlueRematch", "MSGBOX_YESNO"))
    campaign.change("Blue", msg("Blue"), "\tcall HorizonKanto_BlueCareerGreeting\n" + msg("Blue"))
    campaign.blocks["BlueCareerGreeting"] = (
        "\tspecialvar VAR_RESULT, HorizonM5_IsWorldChampion\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonKanto_BlueWorldChampion\n"
        "\tspecialvar VAR_RESULT, HorizonM5_GetMissingQualificationMask\n"
        + "".join(f"\tgoto_if_eq VAR_RESULT, {v}, HorizonKanto_BlueRed\n" for v in (0, 2, 4, 6))
        + "\tspecialvar VAR_RESULT, HorizonM4_HasIndigoVictory\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonKanto_BlueChampion\n\treturn\n"
    )
    for status in ("BlueWorldChampion", "BlueRed", "BlueChampion"):
        campaign.blocks[status] = msg(status) + "\treturn\n"
    campaign.change("Misty", msg("Misty"),
                    "\tcall HorizonKanto_MistyCheckPool\n" + msg("Misty"))
    campaign.change("MistyRematch", msg("MistyRematch", "MSGBOX_YESNO"),
                    "\tcall HorizonKanto_MistyCheckPool\n" + msg("MistyRematch", "MSGBOX_YESNO"))
    campaign.blocks["MistyCheckPool"] = (check("THEFT", "MistyNoPoolHint", present=False)
                                        + check("PART", "MistyNoPoolHint") + msg("MistyPool") + "\treturn\n")
    campaign.blocks["MistyNoPoolHint"] = "\treturn\n"
    campaign.change("SurgeSwitch", "\tsetvar", "\tlockall\n" + check("SURGE_SWITCH", "SurgeSwitchDone")
                    + msg("Breaker") + "\tclosemessage\n" + sound("SE_SWITCH") + "\tplayse SE_SLIDING_DOOR\n\tsetvar")
    campaign.change("SurgeSwitch", msg("SurgeSwitch", "MSGBOX_SIGN"),
                    "\twaitse\n" + msg("SurgeSwitch", "MSGBOX_SIGN"))
    campaign.blocks["SurgeSwitchDone"] = msg("SurgeSwitchDone", "MSGBOX_SIGN") + "\tend\n"


def rockets(campaign):
    campaign.blocks["React"] = "\tplayse SE_PIN\n" + move("Notice") + "\treturn\n"
    campaign.blocks["Notice"] = "\temote_exclamation_mark\n\tdelay_16\n\tstep_end\n"
    campaign.blocks["TurnAway"] = "\tface_away_player\n\tdelay_16\n\tstep_end\n"
    campaign.blocks["Retreat"] = (move("TurnAway") + "\tplayse SE_FLEE\n"
                                  "\tfadescreen FADE_TO_BLACK\n\tsetflag FLAG_TEMP_1\n"
                                  "\tremoveobject VAR_LAST_TALKED\n"
                                  "\tfadescreen FADE_FROM_BLACK\n\treturn\n")
    for name, receipt in (("MoonRocket", "MOON"), ("HideoutBoss", "HIDEOUT")):
        campaign.change(name, msg(name), REACT + msg(name))
        won = name + "Won"
        campaign.blocks[won] = (check(receipt, name + "Done")
                                + campaign.blocks[won].replace(END, msg(name + "Retreat") + RETREAT + END))
        campaign.blocks[name + "Done"] = "\tsetflag FLAG_TEMP_1\n\tremoveobject VAR_LAST_TALKED\n" + END
    for bit in ("MOON", "POSTER", "LIFT_KEY"):
        campaign.change("HideoutBoss", check(bit, "BorderRefusal", present=False),
                        check(bit, "HideoutLocked", present=False))
    campaign.blocks["HideoutLocked"] = msg("HideoutLocked") + END
    campaign.change("Poster", check("MOON", "BorderRefusal", present=False),
                    check("MOON", "PosterLocked", present=False) + check("POSTER", "PosterDone")
                    + sound("SE_SWITCH") + sound("SE_UNLOCK"))
    for name in ("PosterLocked", "PosterDone"):
        campaign.blocks[name] = msg(name) + END
    campaign.blocks["LiftPanelLocked"] = msg("LiftPanelLocked", "MSGBOX_SIGN") + END
    for name, item in (("LiftKey", "LIFT_KEY"), ("CardKey", "CARD_KEY")):
        command = f"\tgiveitem ITEM_{item}\n"
        campaign.change(name, command, msg(name + "Found") + command)
    for bit in ("HIDEOUT", "CARD_KEY"):
        campaign.change("SilphBoss", check(bit, "BorderRefusal", present=False),
                        check(bit, "SilphLocked", present=False))
    campaign.change("SilphBoss", check("SILPH", "SilphWon"),
                    check("SILPH", "SilphGratitude") + REACT)
    campaign.blocks["SilphLocked"] = msg("SilphLocked") + END
    campaign.change("SilphWon", msg("SilphRetreat") + END,
                    msg("SilphRetreat") + branch("SilphDepart"))
    campaign.change("SilphEnd", END, branch("SilphDepart"))
    campaign.blocks["SilphDepart"] = RETREAT + branch("SilphGratitude")
    campaign.blocks["SilphGratitude"] = msg("SilphPresident") + END
    campaign.blocks["SilphPresident"] = (LOCK + check("SILPH", "SilphGratitude")
                                         + msg("SilphPresidentWaiting") + END)


def power_and_travel(campaign):
    campaign.change("Repair", msg("PowerRestored"), "\tplayse SE_TRUCK_MOVE\n\tdelay 36\n"
                    + sound("SE_SUCCESS") + msg("PowerRestored"))
    campaign.change("PowerDone", msg("PowerRestored"), msg("PowerDone"))
    campaign.change("MachinePart", check("PART", "PartMissing"),
                    check("PART", "PartDone") + msg("PartFound"))
    campaign.blocks["PartDone"] = msg("PartDone") + END
    campaign.change("Radio", check("POWER", "BorderRefusal", present=False),
                    check("POWER", "RadioLocked", present=False))
    campaign.change("Radio", "\tgiveitem ITEM_HORIZON_RADIO_EXPANSION\n",
                    msg("RadioReceived") + "\tgiveitem ITEM_HORIZON_RADIO_EXPANSION\n")
    campaign.change("RadioDone", msg("RadioDone"),
                    "\tgoto_if_set FLAG_HIDE_HORIZON_KANTO_SNORLAX, HorizonKanto_RadioQuiet\n" + msg("RadioDone"))
    campaign.blocks["RadioQuiet"] = msg("RadioQuiet") + END
    campaign.blocks["RadioLocked"] = msg("RadioLocked") + END
    campaign.change("Snorlax", msg("SnorlaxWake"), msg("SnorlaxTune") + "\tclosemessage\n"
                    + sound("SE_GLASS_FLUTE")
                    + "\tsetvar VAR_0x8004, 2\n\tsetvar VAR_0x8005, 1\n"
                      "\tsetvar VAR_0x8006, 6\n\tsetvar VAR_0x8007, 4\n"
                      "\tspecial ShakeCamera\n\twaitstate\n"
                    + REACT + msg("SnorlaxWake"))
    campaign.change("SnorlaxAfterBattle", END, msg("SnorlaxRetry") + END)
    campaign.change("SnorlaxClear", END, msg("SnorlaxCleared") + END)

    campaign.change("Copycat", check("POWER", "BorderRefusal", present=False),
                    check("POWER", "CopycatLocked", present=False))
    campaign.change("Copycat", branch("TrainPassDone"), msg("TrainPassReceived") + END)
    campaign.blocks["CopycatLocked"] = msg("CopycatLocked") + END


def mentor_and_summit(campaign):
    campaign.blocks["OakRevisit"] = (
        "\tcall HorizonM5_ProfessorGreeting\n"
        "\tspecialvar VAR_RESULT, HorizonKanto_CountBadges\n"
        "\tgoto_if_ge VAR_RESULT, 8, HorizonKanto_OakSummit\n"
        "\tspecialvar VAR_RESULT, HorizonM3_IsGuestHere\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonKanto_OakGuest\n"
        "\tspecialvar VAR_RESULT, HorizonM3_ProfessorPass\n"
        "\tgoto_if_eq VAR_RESULT, 1, HorizonKanto_OakPassReady\n"
        "\tgoto_if_eq VAR_RESULT, 2, HorizonKanto_OakHarbor\n"
        "\tspecialvar VAR_RESULT, HorizonKanto_HasBoulderBadge\n"
        "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_OakBrock\n"
        + msg("OakBadges") + END
    )
    # A trainer may collect all eight Badges before their first return.
    campaign.blocks["OakSummit"] = "\tcall HorizonM3_OfferPass\n" + branch("RockClimbGift")
    campaign.blocks["OakPassReady"] = "\tcall HorizonM3_ReceivedPass\n" + branch("OakHarbor")
    campaign.blocks["OakHarbor"] = msg("OakRevisit") + END
    for name in ("OakBrock", "OakGuest", "MentorLater", "MentorGym"):
        campaign.blocks[name] = msg(name) + END
    campaign.change("Mentor", msg("Mentor"), msg("Mentor", "MSGBOX_YESNO")
                    + "\tgoto_if_ne VAR_RESULT, YES, HorizonKanto_MentorLater\n")
    campaign.change("Mentor", END, branch("MentorAdvice"))
    campaign.blocks["MentorAdvice"] = (
        "\tspecialvar VAR_RESULT, HorizonKanto_HasBoulderBadge\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonKanto_MentorAfterBoulder\n"
        + msg("MentorAdvice") + END
    )
    campaign.blocks["MentorAfterBoulder"] = msg("MentorAfterBoulder") + END
    # Check again when talking to a template restored from an older save.
    campaign.change("Mentor", LOCK, LOCK + "\tspecialvar VAR_RESULT, HorizonM3_StarterState\n"
                    "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_End\n"
                    "\tspecialvar VAR_RESULT, HorizonKanto_CountBadges\n"
                    "\tgoto_if_ge VAR_RESULT, 8, HorizonKanto_MentorEarth\n"
                    "\tgoto_if_eq VAR_RESULT, 7, HorizonKanto_MentorGym\n")
    campaign.blocks["MentorEarth"] = msg("MentorEarth") + END
    campaign.change("Red", LOCK, "\tlock\n\tspecialvar VAR_RESULT, HorizonKanto_CanEnterMtSilver\n"
                    "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_RedLocked\n")
    campaign.change("Red", "TRAINER_HORIZON_KANTO_RED, HorizonKanto_RedWon",
                    "TRAINER_HORIZON_KANTO_RED, HorizonKanto_RedDone")
    campaign.change("Red", msg("Red"), msg("RedWind") + "\tclosemessage\n\tdelay 24\n"
                    + move("SummitTurn") + msg("Red"))
    campaign.blocks["SummitTurn"] = "\tface_player\n\tdelay_16\n\tstep_end\n"
    campaign.blocks["SummitNod"] = "\tface_down\n\tdelay_16\n\tface_player\n\tstep_end\n"
    campaign.change("RedWon", msg("RedVictory") + END, move("SummitNod") + msg("RedVictory")
                    + "\tspecialvar VAR_RESULT, HorizonM5_HasAllQualifications\n"
                      "\tgoto_if_eq VAR_RESULT, TRUE, HorizonKanto_RedEligible\n" + END)
    campaign.blocks["RedDone"] = ("\tspecial HorizonKanto_RecordRed\n" + move("SummitNod")
                                  + msg("RedDone") + END)
    for name in ("RedLocked", "RedEligible"):
        campaign.blocks[name] = msg(name) + END


def silver_battles(tree, campaign):
    header = tree / "include/horizon_gba_trainer_ids.h"
    used = {int(value) for value in re.findall(r"^#define TRAINER_\w+\s+(\d+)\b", header.read_text(), re.M)}
    species_source = (tree / "include/constants/species.h").read_text()
    species_ids = {name: int(number) for name, number in re.findall(r"SPECIES_(\w+) = (\d+),", species_source)}
    encounters = {}
    for name, code, global_id, team in SILVER_TRAINERS:
        if global_id in used or not 881 <= global_id <= 1903:
            raise ValueError(f"{name}: unavailable Kanto trainer slot {global_id}")
        team_ids = [species_ids[species.upper()] for species in team]
        if not all(1 <= number <= 493 for number in team_ids):
            raise ValueError(f"{name}: roster exceeds Gen 1–4")
        used.add(global_id)
        symbol = trainer(code)
        append(header, f"#define {symbol} {global_id}")
        party = "\n".join(f"\n{species}\nLevel: 5" for species in team)
        for path in (tree / "src/data/trainers.party", tree / "test/battle/trainer_control.party"):
            if path.exists():
                append(path, f"=== {symbol} ===\nName: Silver\nClass: Rival\nPic: Horizon Silver\n"
                             f"Gender: Male\nAI: Basic Trainer\n{party}\n")
        prerequisite = ""
        if name == "SilverRoad":
            prerequisite = (f"\tgoto_if_defeated {trainer('SILVER_CAPE')}, HorizonKanto_SilverRoadIntro\n"
                            + msg("SilverRoadWaiting") + END)
        campaign.blocks[name] = (LOCK + f"\tgoto_if_defeated {symbol}, {PREFIX}{name}Revisit\n"
                                 + prerequisite + branch(name + "Intro"))
        campaign.blocks[name + "Intro"] = (
            "\tspecialvar VAR_RESULT, HorizonM3_IsGuestHere\n"
            f"\tgoto_if_eq VAR_RESULT, TRUE, {PREFIX}{name}Guest\n"
            + msg(name) + branch(name + "Battle")
        )
        campaign.blocks[name + "Guest"] = msg(name + "Guest") + branch(name + "Battle")
        campaign.blocks[name + "Battle"] = (
            f"\ttrainerbattle_no_intro {symbol}, {PREFIX}Text_{name}Defeat\n" + msg(name + "Won") + END
        )
        campaign.blocks[name + "Revisit"] = msg(name + "Revisit") + END
        encounters[name] = dict(trainer=symbol, trainer_id=global_id, team=team_ids)
    return encounters


def hide_rocket_executives(maps, campaign):
    for map_name, name, receipt in ROCKET_HIDE_FLAGS:
        path = maps / map_name / "map.json"
        room = json.loads(path.read_text())
        (actor,) = (obj for obj in room["object_events"] if obj["script"] == PREFIX + name)
        if actor["flag"] != "0" or any(obj["flag"] == "FLAG_TEMP_1" for obj in room["object_events"]):
            raise ValueError(f"{map_name}: no available map-local hide flag")
        actor["flag"] = "FLAG_TEMP_1"
        local_id = room["object_events"].index(actor) + 1
        write_json(path, room)
        replace_text(path.with_name("scripts.inc"), f"{map_name}_MapScripts::\n",
                     f"{map_name}_MapScripts::\n"
                     f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {PREFIX}{name}OnLoad\n"
                     f"\tmap_script MAP_SCRIPT_ON_RESUME, {PREFIX}{name}OnResume\n")
        campaign.blocks[name + "OnLoad"] = check(receipt, name + "Hide") + "\tend\n"
        campaign.blocks[name + "Hide"] = "\tsetflag FLAG_TEMP_1\n\tend\n"
        campaign.blocks[name + "OnResume"] = check(receipt, name + "Remove") + "\tend\n"
        campaign.blocks[name + "Remove"] = f"\tsetflag FLAG_TEMP_1\n\tremoveobject {local_id}\n\tend\n"


def bind_residents(tree, living, campaign, encounters):
    campaign.blocks["Bill"] = LOCK + check("POWER", "BillDone") + msg("Bill") + END
    campaign.blocks["BillDone"] = msg("BillDone") + END
    campaign.blocks["Bridge"] = LOCK + msg("Bridge") + END
    residents = tree / "data/scripts/horizon_m83_kanto.inc"
    for old, new in (("SILPH_CO_11F_Resident1", "SilphPresident"),
                     ("ROUTE25_SEA_COTTAGE_Resident1", "Bill"), ("ROUTE24_Resident1", "Bridge"),
                     ("ROUTE25_Resident2", "SilverCape")):
        label = f"HorizonM83_{old}"
        replace_text(residents, f"{label}::\n\tmsgbox {label}_Text, MSGBOX_NPC\n\tend",
                     f"{label}::\n\tgoto {PREFIX}{new}")

    maps = tree / "data/maps"
    (entry,) = (row for row in living["actors"] if row["script"] == "HorizonM83_ROUTE25_Resident2")
    path = maps / "Route25_Frlg/map.json"
    room = json.loads(path.read_text())
    obj = room["object_events"][entry["local_id"] - 1]
    if obj["script"] != entry["script"]:
        raise ValueError("The Cerulean Cape rival stand changed")
    old_graphic = obj["graphics_id"]
    obj["graphics_id"] = entry["graphics_id"] = SILVER_GRAPHICS
    living["sprite_counts"][old_graphic] -= 1
    living["sprite_counts"][SILVER_GRAPHICS] = living["sprite_counts"].get(SILVER_GRAPHICS, 0) + 1
    encounters["SilverCape"].update(entry)
    write_json(path, room)

    path = maps / "Route23_Frlg/map.json"
    room = json.loads(path.read_text())
    floor = Floor(room, NativeLayout.read(tree, room["layout"]))
    pos, facing, approach, elevation = floor.place(trainer=True, anchor=(11, 33))
    rival = object_event(*pos, "HORIZON_SILVER", PREFIX + "SilverRoad")
    rival.update(elevation=elevation, movement_type="MOVEMENT_TYPE_FACE_" + facing)
    room["object_events"].append(rival)
    if len(room["object_events"]) > 64:
        raise ValueError(f"{room['id']}: exceeds saved object template count")
    encounters["SilverRoad"].update(rival, map=room["id"], local_id=len(room["object_events"]), approach=approach)
    write_json(path, room)
    appended = tree / "include/horizon_m83_kanto_objects.h"
    prior = sum(entry["map"] == room["id"] for entry in living["pickups"] + living["trainers"])
    case = f"    case {room['id']}: return count - "
    if prior:
        replace_text(appended, f"{case}{prior};", f"{case}{prior + 1};")
    else:
        append(appended, f"{case}1;")

    path = maps / "Johto_MtSilverSummit/map.json"
    room = json.loads(path.read_text())
    room["weather"] = "WEATHER_SNOW"
    (red,) = (obj for obj in room["object_events"] if obj["script"] == PREFIX + "Red")
    red["movement_type"] = "MOVEMENT_TYPE_FACE_UP"
    write_json(path, room)


def rewards(campaign):
    # Only preflight Candy. Native HM delivery also supports PC and field-only
    # fallback, and Std_ObtainItem reuses the selected item variable.
    for name, *_ in GIFTS:
        gift = name + "Gift"
        campaign.change(gift, msg(name), "")
        campaign.change(gift, "\tgiveitem VAR_0x8000\n",
                        f"\tgoto_if_eq VAR_0x8000, ITEM_RARE_CANDY, {PREFIX}{name}Candy\n"
                        + msg(name) + branch(name + "Deliver")
                        + f"{PREFIX}{name}Candy:\n\tcheckitemspace ITEM_RARE_CANDY, 1\n"
                        "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_BagFull\n"
                        f"\tmsgbox HorizonM97_{name}CandyText, MSGBOX_DEFAULT\n"
                        f"{PREFIX}{name}Deliver:\n\tgiveitem VAR_0x8000\n")
    for name, block in campaign.blocks.items():
        if "\tgiveitem " in block:
            campaign.change(name, "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_End\n",
                            "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_BagFull\n")
    campaign.blocks["BagFull"] = msg("BagFull") + END


def install(tree, living):
    path = tree / "data/scripts/horizon_kanto_campaign.inc"
    campaign = Campaign(path.read_text())
    gyms(campaign)
    rewards(campaign)
    rockets(campaign)
    power_and_travel(campaign)
    mentor_and_summit(campaign)
    encounters = silver_battles(tree, campaign)
    bind_residents(tree, living, campaign, encounters)
    maps = tree / "data/maps"
    for room, role in (("CeladonCity_DepartmentStore_4F", "DollMart"), ("SSAnne_CaptainsOffice", "Cut")):
        actor_path = maps / (room + "_Frlg/map.json")
        data = json.loads(actor_path.read_text())
        actor, = (obj for obj in data["object_events"] if obj["script"] == PREFIX + role)
        actor["movement_type"] = "MOVEMENT_TYPE_FACE_UP"
        write_json(actor_path, data)
    hide_rocket_executives(maps, campaign)
    lift = maps / "RocketHideout_Elevator_Frlg/scripts.inc"
    replace_text(lift, "goto_if_eq VAR_RESULT, FALSE, HorizonKanto_BorderRefusal",
                 "goto_if_eq VAR_RESULT, FALSE, HorizonKanto_LiftPanelLocked")
    if "HorizonKanto_BorderRefusal" in lift.read_text():
        raise ValueError("Rocket Hideout elevator still references the border refusal")

    # The BG event and the pre-step check share a single notice, including
    # the open state when inspecting the door with A.
    sign = "HorizonM83_VIRIDIAN_CITY_Sign5"
    replace_text(tree / "data/scripts/horizon_m83_kanto.inc",
                 f"{sign}::\n\tmsgbox {sign}_Text, MSGBOX_SIGN", f"{sign}::\n\tgoto HorizonKanto_BlueDoor")
    campaign.blocks["BlueDoor"] = (
        "\tspecialvar VAR_RESULT, HorizonKanto_CountBadges\n"
        "\tgoto_if_ge VAR_RESULT, 7, HorizonKanto_BlueOpen\n"
        "\tgoto_if_ge VAR_RESULT, 2, HorizonKanto_BlueMore\n"
        "\tspecialvar VAR_RESULT, HorizonKanto_HasBoulderBadge\n"
        "\tgoto_if_eq VAR_RESULT, TRUE, HorizonKanto_BlueBoulder\n"
        + msg("BlueLocked", "MSGBOX_SIGN") + "\tend\n")
    campaign.blocks["BlueOpen"] = f"\tmsgbox {sign}_Text, MSGBOX_SIGN\n\tend\n"
    for label in ("BlueBoulder", "BlueMore", "CutDoor", "PosterDoor", "SilphDoor", "SaffronDoor",
                  "SnorlaxDoor", "KantoEntry", "JohtoEntry"):
        campaign.blocks[label] = msg(label, "MSGBOX_SIGN") + "\tend\n"
    for label in ("SilverBoth", "SilverKanto", "SilverJohto", "SilverLeague"):
        campaign.blocks[label] = msg(label) + "\treturn\n"
    campaign.blocks["SilverDoor"] = "\tcall HorizonKanto_SilverReport\n\treleaseall\n\tend\n"
    campaign.blocks["SilverReport"] = (
        "\tspecialvar VAR_RESULT, HorizonKanto_CountBadges\n"
        "\tgoto_if_eq VAR_RESULT, 8, HorizonKanto_SilverCheckJohto\n"
        "\tspecialvar VAR_RESULT, HorizonM4_CountJohtoBadges\n"
        "\tgoto_if_eq VAR_RESULT, 8, HorizonKanto_SilverKanto\n" + branch("SilverBoth"))
    campaign.blocks["SilverCheckJohto"] = (
        "\tspecialvar VAR_RESULT, HorizonM4_CountJohtoBadges\n"
        "\tgoto_if_eq VAR_RESULT, 8, HorizonKanto_SilverLeague\n" + branch("SilverJohto"))
    campaign.blocks["IndigoDoor"] = branch("BorderRefusal")
    campaign.blocks["BorderRefusal"] = msg("BorderRefusal", "MSGBOX_SIGN") + "\tend\n"

    # Only the city entrance has an attendant. Never turn an unrelated
    # cave object with the same local ID on an interior stair.
    city = json.loads((maps / "CeruleanCity_Frlg/map.json").read_text())
    guard, = [i for i, obj in enumerate(city["object_events"], 1) if obj["script"] == PREFIX + "CaveGuard"]
    campaign.blocks["CaveDoor"] = (
        "\tgetplayerxy VAR_0x8004, VAR_0x8005\n"
        "\tgoto_if_ne VAR_0x8004, 1, HorizonKanto_CaveNotice\n"
        "\tgoto_if_ne VAR_0x8005, 13, HorizonKanto_CaveNotice\n"
        f"\tapplymovement {guard}, Common_Movement_FaceLeft\n"
        "\tapplymovement LOCALID_PLAYER, Common_Movement_FaceRight\n"
        f"\twaitmovement {guard}\n\twaitmovement LOCALID_PLAYER\n"
        + msg("CaveGuard") + "\treleaseall\n\tend\n")
    campaign.blocks["CaveNotice"] = msg("CaveDoor", "MSGBOX_SIGN") + "\tend\n"
    append(tree / "data/specials.inc",
           "#ifdef HORIZON_M5_WORLD\n\tdef_special HorizonM4_HasIndigoVictory\n"
           "\tdef_special HorizonKanto_CanEnterMtSilver\n"
           "\tdef_special HorizonKanto_HasBoulderBadge\n#endif")

    lines = dict(STORY_DIALOGUE)
    for name, _, _, _, _, _, _ in GYMS:
        intro, defeat, badge, tm, rematch, after = GYM_DIALOGUE[name]
        lines.update({name: intro, name + "Defeat": defeat, name + "Badge": badge,
                      name + "TM": tm, name + "Rematch": rematch, name + "AfterRematch": after,
                      name + "RematchDefeat": REMATCH_DEFEATS[name]})
    for name, _, _, _, _ in GIFTS:
        lines[name], lines[name + "Done"] = GIFT_DIALOGUE[name]
    dialogue = Dialogue(tree)
    for name, value in lines.items():
        label = PREFIX + "Text_" + name
        audit_text(label, value)
        dialogue.text(label, value, scroll=name.endswith("Defeat"))
        body = dialogue.scripts[-1].split("\n", 1)[1]
        # Scroll the final odd line into view with its preceding line still visible.
        if not name.endswith("Defeat") and len(CONTROLS.split(dialogue.texts[label])) % 2:
            before, page, last = body.rpartition(r"\p")
            if page:
                body = before + r"\l" + last
        campaign.blocks["Text_" + name] = body
    source = campaign.source()
    texts = text_entries(source)
    for label, value in texts.items():
        audit_text(label, value)
    maximum = max(dialogue.width(line) for value in texts.values() for line in CONTROLS.split(value))
    if maximum > PAGE_LIMIT:
        raise ValueError(f"Kanto campaign dialogue reaches {maximum}px")
    path.write_text(".ifdef HorizonM5Enabled\n" + source + ".endif\n")
    return dict(text_labels=sorted(texts), max_line_px=maximum, silver_encounters=encounters)
