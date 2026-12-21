"""Private FireRed -> M5 projection after the last released object overlay."""

from collections import Counter, defaultdict
from pathlib import Path
import re

from .donor_parity_m5 import DonorDialogue, Labels, archive, digest
from .kanto_living_m5 import kanto_maps, point, read, reject_text
from .pilot import append, write_json

IGNORED_CALLBACKS = ("VermilionCity_Gym_EventScript_DefeatedTucker",)
MANIFEST = Path(__file__).with_name("kanto_m14_actors.json")
PATHS = ("data/maps", "data/scripts/trainers.inc", "src/data/trainers.h", "src/data/trainer_parties.h")
GRAPHICS = dict(BALDING_MAN="MAN_5", BIKER="CYCLING_TRIATHLETE_M", BOY="BOY_1", CHANNELER="HEX_MANIAC",
                CHEF="COOK", COOLTRAINER_F="WOMAN_4", COOLTRAINER_M="MAN_3", CRUSH_GIRL="RUNNING_TRIATHLETE_F",
                FISHER="FISHERMAN", GBA_KID="GAMEBOY_KID", MAN="MAN_1", OLD_MAN_1="OLD_MAN", OLD_MAN_2="EXPERT_M",
                POKE_MANIAC="MANIAC", POLICEMAN="MAN_4", ROCKER="MAN_2", SCIENTIST="SCIENTIST_1",
                SWIMMER_F_WATER="SWIMMER_F", SWIMMER_M_LAND="RUNNING_TRIATHLETE_M", SWIMMER_M_WATER="SWIMMER_M",
                TUBER_M_WATER="TUBER_M_SWIMMING", WORKER_F="WOMAN_2", WORKER_M="DEVON_EMPLOYEE")
CANON = re.compile(r"\b(?:TEA|THIRSTY|GIOVANNI|KOGA|SEVII|CINNABAR GYM|SAFARI GAME|HM\s*\d|S\.S\. ANNE)\b", re.I)

# Preserve M13.1's fixed counter-facing directions and zero roam range.
COUNTERS = {("CeladonCity_Restaurant", 1), ("CeladonCity_GameCorner", 1), ("CeladonCity_Hotel", 1),
            ("Route11_EastEntrance_1F", 2), ("Route12_NorthEntrance_1F", 1)}
# Open the western lane and put the diner within reach across the counter.
POSITIONS = {"Route13_EventScript_Perry": (17, 5), "CeladonCity_Restaurant_EventScript_Woman": (11, 3)}


def audit_inventory(donors, labels, manifest):
    """Derive the ordinary battle inventory independently of our slot allocation."""
    ordinary = set()
    excluded = Counter()
    for name, room in donors.items():
        for index, obj in enumerate(room["object_events"], 1):
            if obj.get("trainer_type") != "TRAINER_TYPE_NORMAL":
                continue
            identity = obj["script"]
            if not any(op.startswith(("trainerbattle_single ", "trainerbattle_double "))
                       for op in labels.resolve(identity)):
                continue
            if name.startswith(("SilphCo", "RocketHideout")) or name in ("MtMoon_B2F", "CeladonCity_GameCorner"):
                excluded["Rocket"] += 1
            elif identity == "SaffronCity_Dojo_EventScript_MasterKoichi":
                excluded["Koichi"] += 1
            else:
                ordinary.add((name, index, identity))
    assigned = {(name, index, identity) for name, index, _, policy, identity in manifest if policy.isdigit()}
    if excluded != {"Rocket": 46, "Koichi": 1} or assigned != ordinary:
        raise ValueError(f"Unreviewed trainer inventory: {excluded}, {ordinary ^ assigned}")


def trainer_party(record, parties, symbol, double):
    def field(name):
        return re.search(r"\." + name + r" = ([^,\n]+)", record)[1]

    if (field("doubleBattle") == "TRUE") != double:
        raise ValueError(f"{symbol}: inconsistent battle type")
    name = re.fullmatch(r'_\("([^"]+)"\)', field("trainerName"))[1]
    role = field("trainerClass").removeprefix("TRAINER_CLASS_")
    pic = field("trainerPic").removeprefix("TRAINER_PIC_")
    gender = "Female" if "F_TRAINER_FEMALE" in record else "Male"
    items = re.findall(r"ITEM_\w+", field("items"))
    body = [f"=== {symbol} ===", "Name: " + name, "Class: " + role.replace("_", " ") + " Frlg",
            "Pic: " + pic.replace("_", " ") + " Frlg", "Gender: " + gender, "AI: Basic Trainer",
            "Battle Type: " + ("Doubles" if double else "Singles")]
    if items:
        body.append("Items: " + " / ".join(items))
    key = re.fullmatch(r"(?:NO_)?ITEM_(?:DEFAULT|CUSTOM)_MOVES\((sParty_\w+)\)", field("party"))[1]
    mons = []
    for block in re.findall(r"^    \{\n(.*?)^    \},", parties[key], re.M | re.S):
        data = dict(re.findall(r"\.(\w+) = (.*),", block))
        species = data["species"]
        item = data.get("heldItem", "ITEM_NONE")
        iv = int(data.get("iv", 0)) * 31 // 255
        moves = [v for v in re.findall(r"MOVE_\w+", data.get("moves", "")) if v != "MOVE_NONE"]
        body.extend(["", species + (" @ " + item if item != "ITEM_NONE" else ""), "Level: " + data["lvl"],
                     "IVs: " + " / ".join(f"{iv} {stat}" for stat in ("HP", "Atk", "Def", "SpA", "SpD", "Spe"))])
        body.extend("- " + move for move in moves)
        mons.append((species, int(data["lvl"]), item, moves))
    if not 1 + double <= len(mons) <= 6 or parties[key].count(".species") != len(mons):
        raise ValueError(f"{symbol}: malformed party")
    return "\n".join(body) + "\n", mons


def canon(label, value):
    plain = " ".join(re.sub(r"\\[nlp]", " ", value).split())
    if label == "Route2_ViridianForest_NorthEntrance_EventScript_OldMan":
        # A memory of the old ship, never directions to board it.
        plain = plain.removeprefix("The S.S. Anne captain taught me Cut. ")
    reject_text(label, plain)
    if CANON.search(plain):
        raise ValueError(f"{label}: obsolete Kanto state")


def dialogue(writer, labels, identity, policy, script, symbol=None):
    if symbol:
        _, refs = labels.battle(identity, IGNORED_CALLBACKS)
        phases = ("Intro", "Defeat", "After", "Refusal")[:len(refs)]
        args = [symbol, script + "_Intro", script + "_Defeat"]
        if len(refs) == 4:
            args.append(script + "_Refusal")
        command = "double" if len(refs) == 4 else "single"
        body = f"trainerbattle_{command} {', '.join(args)}\n\tmsgbox {script}_After, MSGBOX_NPC\n\tend"
    else:
        messages = labels.civilian(identity)
        refs = [ref for _, ref in messages]
        for ref in refs:
            labels.text(ref)
        if policy.endswith("-fallback"):
            return {}
        if policy == "choice":
            if (len(refs) != 3 or messages[0][0] != "YESNO"
                    or not any(op.startswith("goto_if_eq VAR_RESULT, YES, ") for op in labels.resolve(identity))):
                raise ValueError(identity)
            phases = ("Text", "Yes", "No")
            body = (f"lock\n\tfaceplayer\n\tmsgbox {script}_Text, MSGBOX_YESNO\n"
                    f"\tgoto_if_eq VAR_RESULT, YES, {script}_Accept\n\tmsgbox {script}_No, MSGBOX_DEFAULT\n"
                    f"\trelease\n\tend\n{script}_Accept::\n\tmsgbox {script}_Yes, MSGBOX_DEFAULT\n\trelease\n\tend")
        elif policy == "silph":
            if "VAR_MAP_SCENE_SILPH_CO_11F, 1," not in " ".join(labels.resolve(identity)):
                raise ValueError(identity)
            phases = ("Cleared", "Text")
            body = ("setvar VAR_0x8004, HORIZON_KANTO_SILPH\n\tspecialvar VAR_RESULT, HorizonKanto_GetStoryFlag\n"
                    f"\tgoto_if_eq VAR_RESULT, TRUE, {script}_After\n\tmsgbox {script}_Text, MSGBOX_NPC\n"
                    f"\tend\n{script}_After::\n\tmsgbox {script}_Cleared, MSGBOX_NPC\n\tend")
        else:
            if policy in ("default", "alternate") and len(refs) == 2:
                refs = [refs[0 if policy == "alternate" else 1]]
            elif policy != "pure" or len(refs) != 1:
                raise ValueError(identity)
            phases = ("Text",)
            body = f"msgbox {script}_Text, MSGBOX_NPC\n\tend"
    hashes = {}
    for phase, ref in zip(phases, refs, strict=True):
        value = labels.text(ref)
        if identity == "Route2_ViridianForest_NorthEntrance_EventScript_OldMan":
            value = ("The S.S. Anne captain taught me Cut. "
                     "Ask the captain aboard the S.S. Aqua in Vermilion now. "
                     "You'll need the Cascade Badge to use Cut.")
        if identity == "Route25_EventScript_Dan":
            value = re.sub(r"S\.S\.(?: |\\[nlp])ANNE", "harbor ferry", value)
        if identity.startswith("FuchsiaCity_Gym_"):
            value = value.replace("Master KOGA", "JANINE").replace("KOGA", "JANINE")
        canon(identity, value)
        hashes[phase] = writer.render(script + "_" + phase, value)
    writer.scripts.append(f"{script}::\n\t{body}")
    return hashes


def install(tree, report, budget):
    with archive("kanto", PATHS) as (source, commit):
        return stage(tree, report, budget, source, commit)


def stage(tree, report, budget, source, commit):
    from .donor_placement_m5 import validate, freeze_prefix
    maps = kanto_maps(tree)
    rooms = {name[:-5]: room for name, room in maps.items() if name.endswith("_Frlg")}
    if len(rooms) != 192:
        raise ValueError("FireRed map inventory changed")
    donors = {name: read(source / "data/maps" / name / "map.json") for name in rooms}
    labels = Labels(path.read_text() for path in [source / "data/scripts/trainers.inc",
                                                 *(source / "data/maps").glob("*/*.inc")])
    trainers = dict(re.findall(r"\[(TRAINER_\w+)\] = \{(.*?)\n    \},",
                               (source / "src/data/trainers.h").read_text(), re.S))
    parties = dict(re.findall(r"(sParty_\w+)\[\] = \{\n(.*?)\n\};",
                              (source / "src/data/trainer_parties.h").read_text(), re.S))
    writer = DonorDialogue(tree)
    living = report["kanto_living"]
    residents = {(r["map"], r["local_id"]): r for r in living["actors"]}
    retired = {(r["map"], r["local_id"]): r for r in living["trainers"]}
    ordinary, changes, bindings, records = [], defaultdict(set), {}, {}
    before = {room["id"]: list(room["object_events"]) for room in rooms.values()}
    old_scripts = (tree / "data/scripts/horizon_m83_kanto.inc").read_text()
    actors = []
    manifest = read(MANIFEST)
    audit_inventory(donors, labels, manifest)
    for name, index, local, policy, identity in manifest:
        index, lid = int(index), int(local)
        room = rooms[name]
        mid, events = room["id"], room["object_events"]
        obj = donors[name]["object_events"][index - 1]
        if obj["script"] != identity or obj["flag"] != "0" or lid in changes[mid]:
            raise ValueError(f"{identity}: donor identity or slot changed")
        script = f"HorizonM14_{mid[4:]}_{lid}"
        entry = dict(map=mid, donor_map=name, donor_object=index, identity=identity, local_id=lid, policy=policy)
        symbol = None
        if policy.isdigit():
            tid = int(policy)
            if obj["trainer_type"] != "TRAINER_TYPE_NORMAL" or name.startswith(("SilphCo", "RocketHideout")):
                raise ValueError(identity)
            opponent, refs = labels.battle(identity, IGNORED_CALLBACKS)
            if "ROCKET" in opponent or "KOICHI" in opponent or bindings.setdefault(opponent, tid) != tid:
                raise ValueError(opponent)
            symbol = f"TRAINER_HORIZON_FR_{tid}"
            record, mons = trainer_party(trainers[opponent], parties, symbol, len(refs) == 4)
            if records.setdefault(tid, record) != record:
                raise ValueError(f"Trainer ID collision {tid}")
            entry.update(id=tid, opponent=opponent, slot=tid-880, double=len(refs) == 4, party_size=len(mons),
                         party_hash=digest(record.encode()))
            ordinary.append(entry)
            if lid == len(events) + 1:
                events.append(None)
            else:
                old = retired.pop((mid, lid))
                if events[lid-1]["script"] != old["script"] or events[lid-1]["flag"] != "0":
                    raise ValueError(f"Protected trainer slot {mid} {lid}")
        else:
            old = events[lid-1]
            resident = residents[mid, lid]
            handler = resident["script"]
            if (point(old) != point(obj) or old["flag"] != "0" or old["script"] != handler
                    or obj["trainer_type"] != "TRAINER_TYPE_NONE" or "PALLET" in mid
                    or f"{handler}::\n\tmsgbox {handler}_Text, MSGBOX_NPC\n\tend" not in old_scripts):
                raise ValueError(f"{identity}: protected resident {mid} {lid}")
        hashes = dialogue(writer, labels, identity, policy, script, symbol)
        gfx = obj["graphics_id"].removeprefix("OBJ_EVENT_GFX_")
        actor = {key: obj[key] for key in ("x", "y", "elevation", "movement_type", "movement_range_x",
                                           "movement_range_y", "trainer_type", "trainer_sight_or_berry_tree_id")}
        actor.update(graphics_id="OBJ_EVENT_GFX_" + GRAPHICS.get(gfx, gfx), flag="0",
                     script=script if hashes else handler)
        if identity in POSITIONS:
            entry["original"] = point(obj)
            actor["x"], actor["y"] = POSITIONS[identity]
        if (name, lid) in COUNTERS:
            for field in ("movement_type", "movement_range_x", "movement_range_y"):
                actor[field] = old[field]
        events[lid-1] = actor
        entry.update(dialogue=hashes, **actor)
        actors.append(entry)
        changes[mid].add(lid)

    if ((len(bindings), len(ordinary), len(actors), len(retired)) != (222, 229, 400, 13)
            or set(records) != set(range(979, 1201))):
        raise ValueError("Kanto parity inventory mismatch")
    by_id = {room["id"]: room for room in rooms.values()}
    for (mid, lid), entry in retired.items():
        # mapjson assigns local IDs by index. Keep a non-spawning hole so later
        # pickups, story actors and field obstacles retain their released IDs.
        old = before[mid][lid-1]
        if old["script"] != entry["script"] or old["flag"] != "0":
            raise ValueError(mid)
        by_id[mid]["object_events"][lid-1] = dict(old, x=-128, y=-128, script="NULL",
            trainer_type="TRAINER_TYPE_NONE", trainer_sight_or_berry_tree_id="0")
        changes[mid].add(lid)
    prefix = freeze_prefix(tree, before, changes)
    stats = validate(tree, maps, before, changes, actors, budget)
    for entry in actors:
        if "id" not in entry:
            residents[entry["map"], entry["local_id"]].update(by_id[entry["map"]]["object_events"][entry["local_id"]-1])
    living.update(trainers=ordinary, wanderers=sum("WANDER" in a["movement_type"] for a in living["actors"]),
                  sprite_counts=dict(Counter(a["graphics_id"] for a in living["actors"])))
    for room in by_id.values():
        if room["id"] in changes:
            write_json(tree / "data/maps" / room["name"] / "map.json", room)
    header = tree / "include/horizon_gba_trainer_ids.h"
    used = {int(i) for i in re.findall(r"^#define TRAINER_\w+\s+(\d+)\b", header.read_text(), re.M)}
    if used.intersection(records):
        raise ValueError("Overlapping trainer IDs")
    append(header, "#ifdef HORIZON_M5_WORLD\n" + "\n".join(
        f"#define TRAINER_HORIZON_FR_{tid} {tid}" for tid in sorted(records)) + "\n#endif")
    for path in (tree / "src/data/trainers.party", tree / "test/battle/trainer_control.party"):
        if path.exists():
            append(path, "\n".join(records[k] for k in sorted(records)))
    path = "data/scripts/horizon_m14.inc"
    (tree / path).write_text(".ifdef HorizonM5Enabled\n" + "\n\n".join(writer.scripts) + "\n.endif\n")
    append(tree / "data/event_scripts.s", f'\t.include "{path}"')
    receipt = dict(commit=commit, actors=actors, prefixes=prefix, max_line_px=writer.max_width, **stats)
    write_json(tree / "m14-kanto-parity.json", receipt)
    return receipt
