"""Private HnS projection onto the final M5 Johto object inventory."""

from collections import Counter, defaultdict
from pathlib import Path
import re

from .donor_parity_m5 import DonorDialogue, Labels, archive, digest
from .donor_placement_m5 import freeze_prefix, validate
from .johto_hns_map import JOHTO_HNS_MAPS
from .johto_hns_m5 import HNS_LAYOUT_CROPS, LEGACY_FALLBACK_MAPS, horizon_map_dir_name
from .johto_m92_expansion import MAPS as M92
from .johto_m93_legendaries import MAPS as M93
from .kanto_living_m5 import point, read
from .pilot import append, write_json

MANIFEST = Path(__file__).with_name("johto_m14_actors.json")
PATHS = ("data/maps", "data/text/trainers.inc", "src/data/trainers_hns.party")
SOURCES = {**JOHTO_HNS_MAPS, **{name: name + "_hns" for name in (*M92, *M93)}}
# Some names are defined in the joint enum but their pointer table is
# compiled only for FireRed. A null walking sprite crashes the field engine.
GRAPHICS = dict(BALDING_MAN="MAN_5", CHANNELER="HEX_MANIAC", COOLTRAINER_F="WOMAN_4",
                COOLTRAINER_M="MAN_3", GYM_GUY="MAN_1", OLD_MAN_2="EXPERT_M", ROCKER="MAN_2",
                WORKER_M="DEVON_EMPLOYEE", SAGE="EXPERT_M", SKIER_M="RUNNING_TRIATHLETE_M", SKIER_F="RUNNING_TRIATHLETE_F",
                OFFICER="MAN_4", BURGLAR="MAN_3", JUGGLER="MAN_2", SCIENTIST_M="SCIENTIST_1",
                SCIENTIST_F="SCIENTIST_2", BATTLE_GIRL="WOMAN_4", FIREBREATHER="MAN_5", SUPER_NERD="MANIAC")
# The side platforms of the two unified gyms have no donor lift scripts.
# In Ecruteak (8,25) would seal the only approach to reset warp (8,26).
POSITIONS = {
    "VioletCity_PokemonCenter_Text_BookshelfWoman": (2, 3),
    "AzaleaTown_Gym_EventScript_Amy": (5, 24), "AzaleaTown_Gym_EventScript_May": (6, 24),
    "AzaleaTown_Gym_EventScript_Benny": (17, 24), "AzaleaTown_Gym_EventScript_Josh": (17, 13),
    "AzaleaTown_Gym_EventScript_Al": (6, 13), "BlackthornGym_EventScript_Cody": (23, 30),
    "EcruteakCity_Gym_EventScript_Jeffrey": (12, 32), "EcruteakCity_Gym_EventScript_Ping": (6, 18),
    "Route42_EventScript_Ben": (85, 14), "Gate_Route29_Route46_EventScript_Officer": (5, 5),
    "Gate_MahoganyTown_Route43_EventScript_Cop": (5, 6),
    "NationalPark_Normal_EventScript_Youngster2": (11, 43), "NationalPark_Normal_EventScript_Youngster1": (12, 43),
}
ICE = "MAP_JOHTO_MAHOGANY_TOWN_GYM"
STOPPERS = {(ICE, p) for p in ((5, 8), (8, 3), (12, 11), (17, 9), (17, 23))}
PUSH_LANES = {
    "MAP_JOHTO_CIANWOOD_CITY_GYM": {(x, y) for x in range(6, 14) for y in (4, 6, 8)},
    "MAP_JOHTO_UNION_CAVE_B1F": {(x, y) for a, b in ((11, 11), (17, 5))
                                for x in range(a-1, a+2) for y in range(b-1, b+2)},
    "MAP_JOHTO_MT_MORTAR_1F_NORTH": {(x, y) for x in range(34, 37) for y in range(56, 59)},
}
LEGACY = dict(zip((*range(858, 864), *range(2982, 2989)), (
    "SAGE_CHOW", "SAGE_NICO", "SAGE_JIN", "BIRD_ABE", "BIRD_ROD", "YOUNGSTER_JOEY",
    "M92_MARKUS", "M92_HUGH", "M92_PHILLIP", "M92_GWEN", "M92_TERU", "M92_DUNCAN", "M92_EDDIE",
), strict=True))
CLASSES = {"Sage": "Expert", "Burglar": "Burglar Frlg", "Super Nerd": "Super Nerd Frlg",
           "Skier": "Triathlete", "Psychic M": "Psychic", "Juggler": "Juggler Frlg",
           "Firebreather": "Kindler", "Officer": "Pkmn Ranger"}
PICS = {**CLASSES, "Sage": "Expert M", "Psychic M": "Psychic M", "Officer": "Pokemon Ranger M",
        "Skier M": "Running Triathlete M", "Skier F": "Running Triathlete F"}
UNSUPPORTED = re.compile(r"\b(?:ROCKET|POKéGEAR|POKéATHLON|PHONE|CONTESTS?|GAME CORNER|OVERWORLD|"
                         r"TRAINER HILL|MR\. ?POKéMON|(?-i:HM)\d*|SQUIRTBOTTLE|SAFARI ZONE|REMATCH|"
                         r"STR_VAR_\d+|(?-i:RIVAL))\b", re.I)


def symbol(tid):
    return "TRAINER_HORIZON_" + LEGACY.get(tid, f"HNS_{tid}")


def slot(tid):
    if tid in LEGACY:
        return tid if tid < 864 else 960 + tid - 2981
    if 2989 <= tid <= 3151:
        return 512 + tid - 2989
    raise ValueError(f"Unallocated Johto opponent {tid}")


def sources(source):
    donors = {name: read(source / "data/maps" / name / "map.json") for name in sorted(set(SOURCES.values()))}
    labels = Labels(p.read_text() for p in [source / "data/text/trainers.inc",
                                            *(source / "data/maps").glob("*_hns/*.inc")])
    parties = dict(re.findall(r"^=== (\w+) ===\n(.*?)(?=^=== |\Z)",
                              (source / "src/data/trainers_hns.party").read_text(), re.M | re.S))
    return donors, labels, parties


def inventory(donors, labels, manifest):
    objects, trainers = {}, set()
    excluded = Counter()
    for name, src in SOURCES.items():
        if name in LEGACY_FALLBACK_MAPS or name.endswith("_PokemonCenter_2F") or name in (
                "SlowpokeWell_B1F", "RadioTower_ObservationDeck"):
            continue
        for index, obj in enumerate(donors[src]["object_events"], 1):
            identity = obj.get("script", "NULL")
            gfx = obj.get("graphics_id", "")
            if (identity == "NULL" or gfx.startswith(("OBJ_EVENT_GFX_SPECIES", "OBJ_EVENT_GFX_SMALL_LIGHT"))
                    or gfx == "OBJ_EVENT_GFX_ARCHER_HNS" or obj.get("movement_type") == "MOVEMENT_TYPE_TOWER_BEAM"):
                continue
            if name in HNS_LAYOUT_CROPS:
                x, y, width, height = HNS_LAYOUT_CROPS[name]
                if not (x <= obj["x"] < x+width and y <= obj["y"] < y+height):
                    continue
                obj = dict(obj, x=obj["x"]-x, y=obj["y"]-y)
            key = name, index, identity
            objects[key] = obj
            if not any(op.startswith(("trainerbattle_single ", "trainerbattle_double "))
                       for body in labels.labels.get(identity, ()) for op in body):
                continue
            if (name.startswith(("RocketHQ_", "RadioTower_", "SlowpokeWell_"))
                    or name == "GoldenrodCity_UndergroundStorage"
                    or name == "GoldenrodCity_UndergroundSwitches" and index not in (4, 5)):
                excluded["Rocket"] += 1
            elif name == "Route26" and point(obj) in ((16, -10), (9, -19)):
                excluded["north"] += 1
            else:
                trainers.add(key)
    assigned = {(n, i, s) for n, i, _, policy, s in manifest if policy.isdigit()}
    if (assigned != trainers or len(trainers) != 179 or excluded != {"Rocket": 32, "north": 2}
            or len({(n, i) for n, i, *_ in manifest}) != len(manifest)):
        raise ValueError(f"Johto inventory drift: {excluded}, {assigned ^ trainers}")
    return objects


def trainer_party(data, tid, double):
    header, team = data.strip().split("\n\n", 1)
    fields = dict(line.split(": ", 1) for line in header.splitlines())
    role, pic = (fields[k].removesuffix(" Hns") for k in ("Class", "Pic"))
    if fields["Double Battle"] != ("Yes" if double else "No") or fields["AI"] != "Check Bad Move":
        raise ValueError(f"{tid}: unexpected donor metadata")
    body = [f"=== {symbol(tid)} ===", "Name: " + fields["Name"], "Class: " + CLASSES.get(role, role),
            "Pic: " + PICS.get(pic, pic), "Gender: " + fields["Gender"], "AI: Check Bad Move",
            "Battle Type: " + ("Doubles" if double else "Singles")]
    mons = []
    for mon in re.split(r"\n\s*\n", team):
        match = re.fullmatch(r"([A-Za-z ]+)\nLevel: (\d+)\nIVs: ([\w /]+)", mon)
        if not match:
            raise ValueError(f"{tid}: unsupported party record")
        species = "SPECIES_" + match[1].upper().replace(" ", "_")
        mons.append((species, int(match[2])))
        body.extend(("", species, "Level: " + match[2], "IVs: " + match[3]))
    if not 1 + double <= len(mons) <= 6:
        raise ValueError(f"{tid}: malformed team")
    return "\n".join(body) + "\n", mons


def battle(labels, identity):
    # Register callbacks also offer phone numbers, gifts or rematches. Only
    # resolve the initial encounter and unconditional post-battle message.
    first = labels.resolve(identity)[0]
    callback = re.search(r", (\w+_EventScript_Register\w+)$", first)
    return labels.battle(identity, (callback[1],) if callback else ())


def canon(ref, value):
    plain = re.sub(r"\\[nlp]", " ", value)
    if UNSUPPORTED.search(plain) or re.search("[{}]", value.replace("{PLAYER}", "")):
        raise ValueError(f"{ref}: unsupported Johto state")


def dialogue(writer, labels, identity, policy, script):
    if policy.isdigit():
        _, refs = battle(labels, identity)
        double = len(refs) == 4
        phases = ("Intro", "Defeat", "After", "Refusal")[:len(refs)]
        args = [symbol(int(policy)), script + "_Intro", script + "_Defeat"]
        if double:
            args.append(script + "_Refusal")
        command = "double" if double else "single"
        body = f"trainerbattle_{command} {', '.join(args)}\n\tmsgbox {script}_After, MSGBOX_NPC\n\tend"
    else:
        messages = labels.civilian(identity)
        refs = [ref for _, ref in messages]
        for ref in refs:
            labels.text(ref)
        if policy in ("deny", "protected"):
            return {}
        if policy == "choice":
            if (len(refs) != 3 or messages[0][0] != "YESNO"
                    or not any(op.startswith("goto_if_eq VAR_RESULT, TRUE, ") for op in labels.resolve(identity))):
                raise ValueError(identity)
            phases = ("Text", "Yes", "No")
            body = (f"lock\n\tfaceplayer\n\tmsgbox {script}_Text, MSGBOX_YESNO\n"
                    f"\tgoto_if_eq VAR_RESULT, YES, {script}_Accept\n\tmsgbox {script}_No, MSGBOX_DEFAULT\n"
                    f"\trelease\n\tend\n{script}_Accept::\n\tmsgbox {script}_Yes, MSGBOX_DEFAULT\n\trelease\n\tend")
        elif policy in {"PROTON", "JASMINE", "BEASTS", "badge1", "badge4", "badge6"}:
            phases = ("Cleared", "Text")
            badge = policy.startswith("badge")
            arg = policy[-1] if badge else "HORIZON_M4_FLAG_" + policy
            special = "HorizonM4_HasJohtoBadge" if badge else "HorizonM2b_GetStoryFlag"
            body = (f"setvar VAR_0x8004, {arg}\n\tspecialvar VAR_RESULT, {special}\n"
                    f"\tgoto_if_eq VAR_RESULT, TRUE, {script}_After\n\tmsgbox {script}_Text, MSGBOX_NPC\n"
                    f"\tend\n{script}_After::\n\tmsgbox {script}_Cleared, MSGBOX_NPC\n\tend")
        else:
            if policy in ("default", "alternate") and len(refs) >= 2:
                refs = [refs[0 if policy == "alternate" else -1]]
            elif policy != "pure" or len(refs) != 1:
                raise ValueError(identity)
            phases = ("Text",)
            body = f"msgbox {script}_Text, MSGBOX_NPC\n\tend"
    hashes = {}
    for phase, ref in zip(phases, refs, strict=True):
        value = labels.text(ref, {"{RIVAL}": "SILVER"} if identity == "Route43_EventScript_Ron" else {})
        if phase == "After" and policy == "3151":
            value = "A gentle LAPRAS swims in the deep water here. Listen for its song!"
        if phase == "After" and policy == "3077":
            value = "I practice my fire act by the pond. One wrong puff and in I go!"
        if phase == "Refusal":
            value = value.removeprefix("GINA: ")
        if ref == "Route35_Text_BirdKeeperBryanAfter":
            value = value.split(r"\p")[0]
        if ref == "SproutTower_Text_SageNeal_Seen":
            value = value.replace("HM", "wisdom")
        value = re.sub(r"-\\[nl](?=[a-z])", "", value)
        if ref == "GoldenrodUnderground_Text_SupernerdEricSeen":
            value = value.replace("GAME CORNER", "arcade")
        if ref == "Route32_Text_PicnickerLiz1_Seen":
            value = value.replace("on the phone", "busy")
        if ref == "Route35_Text_BugCatcherArnieAfter":
            value = r"My VENONAT has won plenty of battles in the NATIONAL PARK."
        if ref == "Route45_Text_CamperQuentinAfter":
            value = value.replace("the TRAINER HILL", "the mountains")
        if ref == "Route45_Text_CamperQuentinBeaten":
            value = value.replace("at the TRAINER HILL", "in training")
        if ref != "VioletCity_PokeCenter_Text_Gentleman":  # Historical defeat, before the current campaign.
            canon(ref, value)
        hashes[phase] = writer.render(script + "_" + phase, value)
    writer.scripts.append(f"{script}::\n\t{body}")
    return hashes


def stage_parties(tree, records):
    header = tree / "include/horizon_gba_trainer_ids.h"
    append(header, "#ifdef HORIZON_M5_WORLD\n" + "\n".join(
        f"#define {symbol(tid)} {tid}" for tid in sorted(records.keys() - LEGACY.keys())) + "\n#endif")
    paths = [tree / "src/data/trainers.party"]
    if (tree / "test/horizon").is_dir():
        paths.append(tree / "test/battle/trainer_control.party")
    for path in paths:
        text = path.read_text()
        for tid in LEGACY:
            pattern = rf"^=== {symbol(tid)} ===\n.*?(?=^=== |\Z)"
            text, count = re.subn(pattern, records[tid] + "\n", text, flags=re.M | re.S)
            if count != 1:
                raise ValueError(f"{path}: missing or duplicate legacy party {tid}")
        path.write_text(text)
        append(path, "\n".join(records[k] for k in sorted(records.keys() - LEGACY.keys())))


def install(tree, report, budget):
    with archive("johto_gba", PATHS) as (source, commit):
        return stage(tree, report, budget, source, commit)


def stage(tree, report, budget, source, commit):
    from .world_championship_m5 import replace_once

    manifest = read(MANIFEST)
    donors, labels, parties = sources(source)
    objects = inventory(donors, labels, manifest)
    maps = {n: read(tree / "data/maps" / horizon_map_dir_name(n) / "map.json") for n in SOURCES}
    by_id = {room["id"]: room for room in maps.values()}
    before = {mid: list(room["object_events"]) for mid, room in by_id.items()}
    living, dungeon = report["johto_living"], report["johto_m92"]
    residents = {(a["map"], a["local_id"]): a for a in living["actors"]}
    retired = {(a["map"], a["local_id"]): a for a in living["trainers"]}
    old_dungeon = {a["id"]: a for a in dungeon["trainers"]}
    eddie = old_dungeon[2988]
    retired[eddie["map"], eddie["local_id"]] = eddie
    protected = {a["script"] for a in report["johto_story"]["actors"].values()}
    protected.add("HorizonM84_JOHTO_GOLDENROD_CITY_Resident3")  # Name Rater
    scripts = (tree / "data/scripts/horizon_m84_johto.inc").read_text()
    pointers = (tree / "src/data/object_events/object_event_graphics_info_pointers.h").read_text()
    emerald = re.sub(r"^#if IS_FRLG$.*?^#endif // IS_FRLG$", "", pointers, flags=re.M | re.S)
    available = set(re.findall(r"\[(OBJ_EVENT_GFX_\w+)\]\s*=\s*&gObjectEventGraphicsInfo_", emerald))
    writer = DonorDialogue(tree)
    changes, records, bindings, actors = defaultdict(set), {}, {}, []
    kinds = Counter()
    for name, index, lid, policy, identity in manifest:
        room = maps[name]
        mid, events = room["id"], room["object_events"]
        obj = objects[name, index, identity]
        script = f"HorizonM14_{mid[4:]}_{lid}"
        entry = dict(map=mid, donor_map=SOURCES[name], donor_object=index, identity=identity, local_id=lid, policy=policy)
        hashes = dialogue(writer, labels, identity, policy, script)
        if not policy.isdigit():
            kinds["pure" if len(labels.civilian(identity)) == 1 else "conditional"] += 1
            if obj["trainer_type"] != "TRAINER_TYPE_NONE" or obj["graphics_id"].startswith("OBJ_EVENT_GFX_ROCKET"):
                raise ValueError(identity)
            if not hashes and lid == 0:
                continue
        else:
            tid = int(policy)
            opponent, refs = battle(labels, identity)
            double = len(refs) == 4
            if (bindings.setdefault(opponent, tid) != tid or tid in LEGACY
                    and opponent != "TRAINER_" + LEGACY[tid].split("_")[-1] + "_HNS"):
                raise ValueError(f"{identity}: changed trainer identity")
            record, mons = trainer_party(parties[opponent], tid, double)
            if records.setdefault(tid, record) != record:
                raise ValueError(f"Johto opponent collision {tid}")
            entry.update(id=tid, opponent=opponent, slot=slot(tid), double=double, party_size=len(mons),
                         party_hash=digest(record.encode()), donor_flag=obj["flag"])
        if not hashes or lid in changes[mid] or not 1 <= lid <= len(events)+1:
            raise ValueError(f"{identity}: invalid projection slot")
        if lid == len(events)+1:
            events.append(None)
        else:
            old = events[lid-1]
            if policy.isdigit():
                if tid in LEGACY:
                    expected = ("HorizonM2b_HORIZON_" + LEGACY[tid] if tid < 864 else old_dungeon[tid]["script"])
                else:
                    expected = retired.pop((mid, lid))["script"]
            else:
                expected = residents[mid, lid]["script"]
                if expected in protected or f"{expected}::\n\tmsgbox {expected}_Text, MSGBOX_NPC\n\tend" not in scripts:
                    raise ValueError(f"{identity}: protected resident")
            if old["flag"] != "0" or old["script"] != expected:
                raise ValueError(f"{identity}: protected prefix")
        gfx = obj["graphics_id"].removeprefix("OBJ_EVENT_GFX_").removesuffix("_HNS")
        actor = {k: obj[k] for k in ("x", "y", "elevation", "movement_type", "movement_range_x",
                                     "movement_range_y", "trainer_type", "trainer_sight_or_berry_tree_id")}
        actor.update(graphics_id="OBJ_EVENT_GFX_" + GRAPHICS.get(gfx, gfx), flag="0", script=script)
        if actor["graphics_id"] not in available:
            raise ValueError(f"{identity}: unlinked M5 graphics {actor['graphics_id']}")
        if identity in POSITIONS:
            entry["original"] = point(obj)
            actor["x"], actor["y"] = POSITIONS[identity]
        events[lid-1] = actor
        entry.update(dialogue=hashes, **actor)
        actors.append(entry)
        changes[mid].add(lid)

    ordinary = [a for a in actors if "id" in a]
    if (set(records) != set(LEGACY) | set(range(2989, 3152)) or len(bindings) != 176
            or sum(a["double"] for a in ordinary) != 6 or sum(v.count("Level:") for v in records.values()) != 377
            or kinds != {"pure": 158, "conditional": 25}):
        raise ValueError(f"Unexpected HnS inventory: {kinds}, {len(bindings)} trainers")
    for (mid, lid), entry in retired.items():
        old = before[mid][lid-1]
        if old["script"] != entry["script"] or old["flag"] != "0":
            raise ValueError(f"{mid}: protected trainer")
        by_id[mid]["object_events"][lid-1] = dict(old, x=-128, y=-128, script="NULL",
            trainer_type="TRAINER_TYPE_NONE", trainer_sight_or_berry_tree_id="0")
        changes[mid].add(lid)
    prefix = freeze_prefix(tree, before, changes, "horizon_m84_johto_objects.h")
    stats = validate(tree, maps, before, changes, actors, budget, project_residents=True,
                     stoppers=STOPPERS, push_lanes=PUSH_LANES)
    for a in actors:
        if "id" not in a:
            residents[a["map"], a["local_id"]] = a
        elif a["id"] in old_dungeon:
            previous = old_dungeon[a["id"]]
            original, = (o for o in dungeon["objects"] if o["script"] == previous["script"])
            original.update(a)
            previous.pop("team")
            previous.update(a)
    for mid in changes:
        room = by_id[mid]
        write_json(tree / "data/maps" / room["name"] / "map.json", room)
    living.update(actors=list(residents.values()), trainers=ordinary, wanderers=sum(
        "WANDER" in a["movement_type"] for a in residents.values()),
        sprite_counts=dict(Counter(a["graphics_id"] for a in residents.values())))
    palettes = budget(tree, maps)
    for section in (living, dungeon, report["johto_m93"]):
        section["obj_palettes"].update({k: palettes[k] for k in section["obj_palettes"] if k in palettes})
    stage_parties(tree, records)
    append(tree / "data/scripts/horizon_m14.inc", ".ifdef HorizonM5Enabled\n" + "\n\n".join(writer.scripts) + "\n.endif")
    # Raw native flags must not alias HnS slots in the current Johto bank.
    flags = tree / "src/event_data.c"
    replace_once(flags, "static u8 TrainerFlagRegion(void)", """#ifdef HORIZON_M5_WORLD
#include "horizon_gba_trainer_ids.h"
#endif
static u8 TrainerFlagRegion(u16 id)""")
    replace_once(flags, "// Native trainer flag numbers alias legacy slots only.", """// Native trainer flag numbers alias legacy slots only.
#ifdef HORIZON_M5_WORLD
    if (region == HORIZON_REGION_JOHTO && id >= TRAINER_FLAGS_START + HORIZON_M14_JOHTO_SAVE_FIRST
     && id <= TRAINER_FLAGS_START + HORIZON_M14_JOHTO_SAVE_LAST)
        return HORIZON_REGION_INVALID;
#endif""")
    flags.write_text(flags.read_text().replace("TrainerFlagRegion()", "TrainerFlagRegion(id)"))
    receipt = dict(commit=commit, actors=actors, prefixes=prefix, retired=sorted(retired),
                   max_line_px=writer.max_width, reviewed=dict(kinds), **stats)
    write_json(tree / "m14-johto-parity.json", receipt)
    return receipt
