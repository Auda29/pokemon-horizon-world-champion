"""Private Morti projection on the final M5 map and save-template inventory."""

from collections import Counter, defaultdict
from pathlib import Path
import re

from .donor_parity_m5 import DonorDialogue, Labels, archive, digest
from .donor_placement_m5 import freeze_prefix, validate
from .kanto_living_m5 import point, read
from .pilot import append, write_json
from .sinnoh_m94_expansion import MAPS as M94A, header
from .sinnoh_m94b_battlezone import MAPS as M94B
from .sinnoh_morti_map import SINNOH_MORTI_MAPS, RETAINED_HORIZON_SINNOH_MAPS
from .sinnoh_morti_m5 import MORTI_LAYOUT_CROPS

MANIFEST = Path(__file__).with_name("sinnoh_m14_actors.json")
PATHS = ("data/maps", "src/data/trainers.party")
SOURCES = {"Sinnoh_" + k: v for k, v in SINNOH_MORTI_MAPS.items()} | {header(n): n for n in M94A + M94B}
GYMS = {**{("EternaCity_Gym", i+1): 1967+i for i in range(3)},
        **{("OreburghCity_Gym", i+2): 1970+i for i in range(2)}}
STORES = {("VeilstoneCity_DepartmentStore_" + floor, i): (x, y, facing)
          for floor, first, pair in (
              ("1F", 5, [(1, 5, "RIGHT"), (0, 5, "DOWN")]),
              ("2F", 5, [(1, 5, "RIGHT"), (1, 6, "RIGHT")]),
              ("3F", 4, [(1, 5, "DOWN"), (1, 13, "UP")]))
          for i, (x, y, facing) in enumerate(pair, first)}
MOVES = {
    ("Sinnoh_ETERNA_FOREST", 7): ("HorizonSinnoh_Cheryl", (55, 75), (54, 75)),
    ("Sinnoh_ROUTE_203", 3): ("HorizonSinnoh_Barry203", (10, 12), (9, 12)),
    ("Sinnoh_ROUTE_204_NORTH", 2): ("EventScript_CutTree", (17, 18), (18, 18)),
    ("Sinnoh_ROUTE_208", 7): ("Common_EventScript_FindItem", (49, 18), (50, 18)),
    ("Sinnoh_ROUTE_217", 2): ("HorizonSinnoh_GiftRockClimb", (8, 40), (9, 40)),
}
GRAPHICS = dict(
    ACE_TRAINER_F="WOMAN_4", ACE_TRAINER_M="MAN_3", ACE_TRAINER_SNOW_M="MAN_3", ACE_TRAINER_SNOW_F="WOMAN_4",
    AROMA_LADY="WOMAN_2", BALDING_MAN="MAN_5", BATTLE_GIRL="WOMAN_4", BIKER="MAN_4", BIRD_KEEPER="MAN_2",
    BOY="BOY_1", BREEDER_F="WOMAN_3", BREEDER_M="MAN_2", BRUJA="HEX_MANIAC", CLERK="MART_EMPLOYEE",
    CLOWN="MAN_5", COLLECTOR="MANIAC", CYCLIST_M="CYCLING_TRIATHLETE_M", DRAGON_TAMER="MAN_4",
    FISHER="FISHERMAN", GBA_KID="GAMEBOY_KID", GUITARIST="MAN_2", GYM_GUY="MAN_1", LADY="WOMAN_1",
    MAID="WOMAN_2", MAN="MAN_1", MIDDLE_AGED_WOMAN="WOMAN_5", MON_PIKACHU="LITTLE_BOY", OLD_MAN_1="OLD_MAN",
    OLD_MAN_2="EXPERT_M", PARASOL_LADY="WOMAN_3", POKE_KID="LITTLE_BOY", POLICEMAN="MAN_4",
    PSYCHIC_F="HEX_MANIAC", RANGER_F="WOMAN_4", RANGER_M="MAN_3", RECEPTIONIST="WOMAN_1", RUIN_MANIAC="HIKER",
    SCHOOL_KID_F="GIRL_1", SCIENTIST_F="SCIENTIST_2", SCIENTIST_M="SCIENTIST_1", SKIER_F="RUNNING_TRIATHLETE_F",
    SKIER_M="RUNNING_TRIATHLETE_M", SOCIALITE="WOMAN_5", SWIMMER_F_WATER="SWIMMER_F", SWIMMER_M_WATER="SWIMMER_M",
    TUBER_M_LAND="TUBER_M", WAITER="MAN_1", WAITRESS="WOMAN_2", WORKER="DEVON_EMPLOYEE")
CLASSES = dict(RANCHER="PKMN_BREEDER", CYCLIST="TRIATHLETE", POLICEMAN="PKMN_RANGER", JOGGER="TRIATHLETE",
               ARTIST="PAINTER_FRLG", POKE_KID="POKEFAN", COWGIRL="PKMN_BREEDER", ACE_TRAINER="COOLTRAINER",
               SKIER="TRIATHLETE", VETERAN="EXPERT", SOCIALITE="LADY", WORKER="ENGINEER_FRLG",
               BELLE_AND_PA="SR_AND_JR", PI="GAMER_FRLG", SCIENTIST="SCIENTIST_FRLG", DOUBLE_TEAM="COOL_COUPLE_FRLG")
PICS = dict(ACE_TRAINER_M="COOLTRAINER_M", ACE_TRAINER_F="COOLTRAINER_F", ACE_TRAINER_SNOW_M="COOLTRAINER_M",
            ACE_TRAINER_SNOW_F="COOLTRAINER_F", RANGER_M="POKEMON_RANGER_M", RANGER_F="POKEMON_RANGER_F",
            CYCLIST_M="CYCLING_TRIATHLETE_M", BREEDER_M="POKEMON_BREEDER_M", BREEDER_F="POKEMON_BREEDER_F",
            SKIER_M="RUNNING_TRIATHLETE_M", SKIER_F="RUNNING_TRIATHLETE_F", POKE_KID="POKEFAN_M",
            POLICEMAN="POKEMON_RANGER_M", ARTIST="PAINTER_FRLG", SCIENTIST="SCIENTIST_FRLG", SOCIALITE="LADY",
            WORKER="ENGINEER_FRLG", WAITRESS="BEAUTY")
UNSUPPORTED = re.compile(
    r"\b(?:underground|marsh|contests?|pok.tch|WFC|honey|pal park|frontier|galactic|(?-i:HM|TM)\d*|rematch|"
    r"wi.?fi|wireless|nintendo|game corner|vs\.? seeker|pok.? radar|pok.blocks?|battle (?:tower|factory|park)|"
    r"apps?|casino|parcel|union room|poffins?|GTS|global trade|safari|link (?:room|trade)|pok.athlon|"
    r"secret base|day.?care|pok.mon watch|seal case|ball capsule|fashion case|mystery gift|pokeradar|"
    r"friend code|trophy garden|Pok. Transfer|underground|accessories|accessory|Amity Square)\b", re.I)


def graphics(obj):
    gfx = obj["graphics_id"].removeprefix("OBJ_EVENT_GFX_").removeprefix("SINNOH_").removesuffix("_FRLG")
    return GRAPHICS.get(gfx, gfx)


def symbol(tid):
    if 1967 <= tid <= 1969:
        return f"TRAINER_HORIZON_SINNOH_CLOCK_{tid-1967}"
    if 1970 <= tid <= 1971:
        return f"TRAINER_HORIZON_SINNOH_TERRACE_{tid-1970}"
    return f"TRAINER_HORIZON_SINNOH_{tid}"


def sources(source):
    donors = {name: read(source / "data/maps" / name / "map.json") for name in sorted(set(SOURCES.values()))}
    # East uses the Room2 labels defined in West.
    labels = Labels(p.read_text() for p in sorted((source / "data/maps").glob("*/*.inc")))
    parties = dict(re.findall(r"^=== (\w+) ===\n(.*?)(?=^=== |\Z)",
                              (source / "src/data/trainers.party").read_text(), re.M | re.S))
    return donors, labels, parties


def battle(labels, identity):
    # Veilstone brightness callbacks belong to the donor puzzle.
    first = labels.resolve(identity)[0]
    callback = re.search(r", (VeilstoneCity_Gym_EventScript_\w+BrightenRoom)$", first)
    return labels.battle(identity, (callback[1],) if callback else ())


def trainer_party(data, tid, double):
    head, team = data.strip().split("\n\n", 1)
    fields = dict(line.split(": ", 1) for line in head.splitlines())
    if fields["Double Battle"] != ("Yes" if double else "No") or fields["AI"] != "Basic Trainer":
        raise ValueError(f"{tid}: unexpected donor metadata")
    role = fields["Class"].upper().replace(" ", "_").removeprefix("TRAINER_CLASS_")
    pic = fields["Pic"].upper().replace(" ", "_").removeprefix("TRAINER_PIC_").removeprefix("SINNOH_")
    record = [f"=== {symbol(tid)} ===", "Name: " + fields["Name"], "Class: TRAINER_CLASS_" + CLASSES.get(role, role),
              "Pic: TRAINER_PIC_" + PICS.get(pic, pic), "Gender: " + fields["Gender"], "AI: Basic Trainer",
              "Battle Type: " + ("Doubles" if double else "Singles")]
    if "Items" in fields:
        record.append("Items: " + fields["Items"])
    mons = []
    for mon in re.split(r"\n\s*\n", team):
        species, *details = mon.splitlines()
        species, _, item = species.partition(" @ ")
        if not species.startswith("SPECIES_"):
            species = "SPECIES_" + species.upper().replace(" ", "_")
        level = int(details[0].removeprefix("Level: "))
        details = ["- MOVE_" + line[2:].upper().replace(" ", "_") if line.startswith("- ")
                   and not line.startswith("- MOVE_") else line for line in details]
        moves = [line[2:] for line in details if line.startswith("- ")]
        if len(moves) > 4 or any(not line.startswith(("IVs: ", "- MOVE_")) for line in details[1:]):
            raise ValueError(f"{tid}: unsupported party record")
        mons.append((species, level, item or "ITEM_NONE", moves))
        record.extend(("", species + (" @ " + item if item else ""), *details))
    if not 1 + double <= len(mons) <= 6:
        raise ValueError(f"{tid}: malformed team")
    return "\n".join(record) + "\n", mons


def inventory(donors, labels, parties, manifest):
    """Classify actual battles, never the recycled Emerald opponent symbols."""
    expected, excluded = {}, Counter()
    for name, room in donors.items():
        for index, obj in enumerate(room["object_events"], 1):
            key = name, index
            identity = obj.get("script", "NULL")
            ops = labels.labels.get(identity, ())
            if len(ops) != 1 or key in STORES:
                continue
            command = next((op for op in ops[0] if op.startswith(("trainerbattle_single ", "trainerbattle_double "))), None)
            if command:
                opponent = command.split()[1].rstrip(",")
                role = re.search(r"^Class: (.*)", parties.get(opponent, ""), re.M)
                if (not role and name == "OreburghCity_Gym" and index == 1) or (
                        role and role[1] in ("Leader", "TRAINER_CLASS_LEADER", "TRAINER_CLASS_GALACTIC_COMMANDER")):
                    excluded["boss"] += 1
                elif role[1] == "TRAINER_CLASS_TEAM_GALACTIC":
                    excluded["grunt"] += 1
                elif role[1] == "TRAINER_CLASS_SCIENTIST" and "Galactic" in name:
                    excluded["scientist"] += 1
                elif name == "JubilifeCity_PokemonSchool":
                    excluded["school"] += 1
                else:
                    if obj["trainer_type"] != "TRAINER_TYPE_NORMAL" or battle(labels, identity)[0] != opponent:
                        raise ValueError(f"{key}: changed encounter")
                    expected[key] = "trainer"
                continue
            gfx = obj.get("graphics_id", "").removeprefix("OBJ_EVENT_GFX_")
            if (obj.get("flag") != "0" or obj.get("trainer_type") != "TRAINER_TYPE_NONE"
                    or name.endswith("PokemonCenter_2F") or ("Gym" in name and gfx == "GYM_GUY")
                    or gfx in {"SINNOH_GALAXY_GRUNT_M", "SINNOH_GALAXY_GRUNT_F", "SINNOH_CYNTHIA", "SINNOH_BARRY",
                               "SINNOH_ROWAN", "SINNOH_BYRON", "SINNOH_MON_MACHOP", "SINNOH_MAYLENE", "SINNOH_CHARON"}
                    or key in {("TwinleafTown", 3), ("Route210_Cafe", 5)}):
                continue
            try:
                messages = labels.civilian(identity)
            except ValueError:
                continue
            if len(messages) == 1 and name == "LilycoveCity_ContestLobby":
                continue  # Emerald's blender attendants, outside the Sinnoh cast.
            expected[key] = "pure" if len(messages) == 1 else "conditional"
    if (Counter(expected.values()) != dict(trainer=359, pure=493, conditional=29)
            or excluded != dict(boss=11, grunt=36, scientist=3, school=2)):
        raise ValueError(f"Morti census changed: {Counter(expected.values())}, {excluded}")
    expected.update(dict.fromkeys(STORES, "mart"))
    seen = set()
    for name, index, lid, policy, identity, *override in manifest:
        key = SOURCES[name], index
        obj = donors[key[0]]["object_events"][index-1]
        if (key in seen or obj["script"] != identity or (expected[key] == "trainer") != policy.isdigit()
                or (key in STORES) != (policy == "mart") or (not lid) != (policy in ("deny", "protected", "story"))
                or key in GYMS and policy != str(GYMS[key])):
            raise ValueError(f"{key}: invalid identity or policy")
        seen.add(key)
    if seen != expected.keys():
        raise ValueError(f"Unreviewed identities: {seen ^ expected.keys()}")
    return expected


# Original replacements for individual lines that advertise unavailable
# features or assume an event. Keys identify a source object and text phase.
ADAPT = {
    ("Route206", 5, "Intro"): "Nice bike! How about a quick battle before the next bend?",
    ("Route212_North", 5, "Intro"): "Hold it, citizen! I'm on patrol. Let's see how you handle a battle!",
    ("Route212_North", 5, "After"): "I'll keep an eye on the road. Safe travels, citizen!",
    ("LostTower_3F", 2, "Intro"): "I came here to remember the partners I lost. Will you battle me?",
    ("Route204", 5, "After"): "The flowers along this road smell strongest after it rains.",
    ("Route207", 1, "After"): "I like to see the fossils on display in Oreburgh.",
    ("Route208", 4, "After"): "Time for another hundred punches. My team can take a break!",
    ("Route208", 6, "Intro"): "I have a show to rehearse for. One quick battle first!",
    ("Route208", 6, "After"): "With that much energy, you could light up a stage!",
    ("Route209", 3, "Intro"): "Hello, dear! Did you raise your team here on the ranch?",
    ("Route210_Cafe", 2, "Intro"): "I collect rare Pokémon. Care to see one?",
    ("Route210_Cafe", 2, "Defeat"): "It took me weeks to find that one!",
    ("Route210_South", 1, "After"): "Maybe the crowds in Hearthome would make better cover.",
    ("Route210_South", 7, "After"): "I always stock up in Veilstone before a long trip.",
    ("Route212_South", 10, "After"): "The sea once covered these wetlands. Imagine what lived here then!",
    ("Route215", 2, "After"): "I need more practice before I take on the League.",
    ("Route215", 5, "After"): "I should try looking for treasure in the caves.",
    ("Route221", 4, "Intro"): "Out for a walk by the sea? Let me show you my pride and joy!",
    ("Route221", 4, "After"): "I wonder what lives on the far shore.",
    ("Route223", 11, "Intro"): "I won a title for swimming. Now I want one for battling!",
    ("Route224", 6, "After"): "I’ll spend the evening studying the results of our battle.",
    ("StarkMountain_Room2_East", 2, "Intro"): "I’ve won every battle on the way up this mountain!",
    ("StarkMountain_Room2_East", 2, "After"): "I’ll start a new streak on the way down.",
    ("StarkMountain_Room2_East", 5, "After"): "My birds prefer the open sky to a cave ceiling.",
    ("WaywardCave_1F", 4, "After"): "A cave has the best hiding places!",
}


def canon(identity, value):
    if UNSUPPORTED.search(re.sub(r"\\[lnp]", " ", value)) or re.search("[{}]", value.replace("{PLAYER}", "")):
        raise ValueError(f"{identity}: unsupported Sinnoh state")


def dialogue(writer, labels, key, identity, policy, script):
    if policy.isdigit():
        tid = int(policy)
        _, refs = battle(labels, identity)
        phases = ("Intro", "Defeat", "After", "Refusal")[:len(refs)]
        args = [symbol(tid), script + "_Intro", script + "_Defeat"]
        if len(refs) == 4:
            args.append(script + "_Refusal")
        command = "double" if len(refs) == 4 else "single"
        callback = ""
        if 1967 <= tid <= 1969:
            args.append(script + "_Win")
            callback = (f"\n{script}_Win::\n\tsetvar VAR_0x8004, {tid-1967}\n"
                        "\tspecialvar VAR_RESULT, HorizonSinnoh_ClockWin\n"
                        "\tspecial DrawWholeMapView\n\treleaseall\n\tend")
        body = (f"trainerbattle_{command} {', '.join(args)}\n\tmsgbox {script}_After, MSGBOX_NPC\n\tend"
                + callback)
    else:
        messages = labels.civilian(identity)
        refs = [ref for _, ref in messages]
        for ref in refs:
            labels.text(ref)
        if policy == "choice":
            if messages[0][0] != "YESNO" or not any(op.startswith("goto_if_eq VAR_RESULT, NO, ")
                                                     for op in labels.resolve(identity)):
                raise ValueError(identity)
            phases = ("Text", "No", "Yes")
            body = (f"lock\n\tfaceplayer\n\tmsgbox {script}_Text, MSGBOX_YESNO\n"
                    f"\tgoto_if_eq VAR_RESULT, NO, {script}_Decline\n\tmsgbox {script}_Yes, MSGBOX_DEFAULT\n"
                    f"\trelease\n\tend\n{script}_Decline::\n\tmsgbox {script}_No, MSGBOX_DEFAULT\n\trelease\n\tend")
        else:
            if policy in ("default", "alternate") and len(refs) == 2:
                refs = [refs[0 if policy == "alternate" else 1]]
            elif policy != "pure" or len(refs) != 1:
                raise ValueError(identity)
            phases = ("Text",)
            body = f"msgbox {script}_Text, MSGBOX_NPC\n\tend"
    hashes = {}
    for phase, ref in zip(phases, refs, strict=True):
        value = ADAPT.get((*key, phase), labels.text(ref))
        canon(identity, value)
        hashes[phase] = writer.render(script + "_" + phase, value)
    writer.scripts.append(f"{script}::\n\t{body}")
    return hashes


def stage_parties(tree, records):
    path = tree / "include/horizon_gba_trainer_ids.h"
    added = sorted(records.keys() - set(GYMS.values()))
    used = {int(i) for i in re.findall(r"^#define TRAINER_\w+\s+(\d+)\b", path.read_text(), re.M)}
    if used.intersection(added) or added != list(range(2028, 2371)):
        raise ValueError("Sinnoh trainer allocation changed")
    append(path, "#ifdef HORIZON_M5_WORLD\n" + "\n".join(
        f"#define {symbol(tid)} {tid}" for tid in added) + "\n#endif")
    paths = [tree / "src/data/trainers.party"]
    if (tree / "test/horizon").is_dir():
        paths.append(tree / "test/battle/trainer_control.party")
    for path in paths:
        text = path.read_text()
        for tid in GYMS.values():
            text, count = re.subn(rf"^=== {symbol(tid)} ===\n.*?(?=^=== |\Z)", records[tid] + "\n", text,
                                  flags=re.M | re.S)
            if count != 1:
                raise ValueError(f"{path}: missing or duplicate gym record {tid}")
        path.write_text(text)
        append(path, "\n".join(records[k] for k in added))


def install(tree, report, budget):
    with archive("sinnoh_gba", PATHS) as (source, commit):
        return stage(tree, report, budget, source, commit)


def stage(tree, report, budget, source, commit):
    from .rock_climb_m5 import RUNS, course
    from .sinnoh_living_m5 import SinnohTerrain
    from .johto_living_m5 import grid_tile

    manifest = read(MANIFEST)
    donors, labels, parties = sources(source)
    census = inventory(donors, labels, parties, manifest)
    names = sorted(set(SOURCES) | {"Sinnoh_" + n for n in RETAINED_HORIZON_SINNOH_MAPS})
    maps = {n: read(tree / "data/maps" / n / "map.json") for n in names}
    rooms = {m["id"]: m for m in maps.values()}
    before = {mid: list(m["object_events"]) for mid, m in rooms.items()}
    terrain = SinnohTerrain(tree, maps, {})
    living = report["sinnoh_living"]
    residents = {(a["map"], a["local_id"]): a for a in living["actors"]}
    fields = {(mid, a["local_id"]) for mid, data in report["field_obstacles"].items() for a in data["objects"]}
    old_trainers = {(mid, i): obj["script"] for mid, objects in before.items() for i, obj in enumerate(objects, 1)
                    if re.fullmatch(r"HorizonM(?:85_\w+|94)_Trainer\d+", obj["script"])}
    if {int(s.split("Trainer")[-1]) for s in old_trainers.values()} != set(range(1972, 2028)):
        raise ValueError("Incomplete legacy trainer archive")
    scripts = "\n".join((tree / "data/scripts" / path).read_text()
                        for path in ("horizon_m85_sinnoh.inc", "horizon_m94b.inc"))
    pointers = (tree / "src/data/object_events/object_event_graphics_info_pointers.h").read_text()
    emerald = re.sub(r"^#if IS_FRLG$.*?^#endif // IS_FRLG$", "", pointers, flags=re.M | re.S)
    available = set(re.findall(r"\[(OBJ_EVENT_GFX_\w+)\]\s*=\s*&gObjectEventGraphicsInfo_", emerald))
    changes, records, bindings, actors, moved = defaultdict(set), {}, {}, [], []
    writer = DonorDialogue(tree)
    for (name, lid), (script, start, end) in MOVES.items():
        room = maps[name]
        mid = room["id"]
        old = before[mid][lid-1]
        if old["script"] != script or point(old) != start:
            raise ValueError(f"{mid}: protected actor changed")
        actor = dict(old, x=end[0], y=end[1])
        room["object_events"][lid-1] = actor
        moved.append(dict(actor, map=mid, local_id=lid))
        polish = report["sinnoh_polish"]
        for a in (*polish["actors_by_map_script"].values(), *polish["story_actors"].values(),
                  *report["overworld_actors"]):
            if a["map"] == mid and a["script"] == script:
                a.update(x=end[0], y=end[1])
    for name, index, lid, policy, identity, *override in manifest:
        if not lid:
            continue
        key = SOURCES[name], index
        obj = donors[key[0]]["object_events"][index-1]
        room = maps[name]
        mid, events = room["id"], room["object_events"]
        slot = mid, lid
        if slot in fields or lid in changes[mid] or not 1 <= lid <= len(events)+1:
            raise ValueError(f"{key}: invalid projection slot {slot}")
        if lid == len(events)+1:
            events.append(None)
        else:
            old = before[mid][lid-1]
            sc = old["script"]
            if key in GYMS:
                expected = "HorizonSinnoh_" + ("Clock" if int(policy) < 1970 else "Terrace") + f"Trainer{lid-1}"
            elif slot in old_trainers:
                expected = old_trainers.pop(slot)
            else:
                expected = residents.get(slot, {}).get("script")
                if re.fullmatch(r"HorizonM94_\w+_\d+_\d+", sc):
                    expected = sc
                if f"{sc}::\n\tmsgbox {sc}_Text, MSGBOX_NPC\n\tend" not in scripts:
                    raise ValueError(f"{key}: nontrivial resident {sc}")
            if sc != expected or old["flag"] != "0" or policy == "mart":
                raise ValueError(f"{key}: protected slot {slot}")
        entry = dict(map=mid, donor_map=key[0], donor_object=index, local_id=lid, policy=policy, identity=identity)
        script = f"HorizonM14_{mid[4:]}_{lid}"
        if policy == "mart":
            x, y, facing = STORES[key]
            if (point(obj) != (x, y) or obj["movement_type"] != "MOVEMENT_TYPE_FACE_"+facing
                    or "goto Sinnoh_EventScript_GenericMart" not in labels.resolve(identity)):
                raise ValueError(f"{identity}: missing store clerk")
            script, hashes = "HorizonSinnoh_Mart", {}
        else:
            hashes = dialogue(writer, labels, key, identity, policy, script)
        if policy.isdigit():
            tid = int(policy)
            opponent, refs = battle(labels, identity)
            double = len(refs) == 4
            record, team = trainer_party(parties[opponent], tid, double)
            if bindings.setdefault(opponent, tid) != tid or records.setdefault(tid, record) != record:
                raise ValueError(f"{key}: conflicting donor battle")
            entry.update(id=tid, slot=tid-1903, opponent=opponent, double=double, party_size=len(team),
                         party_hash=digest(record.encode()))
        actor = {k: obj[k] for k in ("x", "y", "elevation", "movement_type", "movement_range_x", "movement_range_y",
                                     "trainer_type", "trainer_sight_or_berry_tree_id")}
        actor.update(graphics_id="OBJ_EVENT_GFX_"+graphics(obj), flag="0", script=script)
        if actor["graphics_id"] not in available:
            raise ValueError(f"{key}: unlinked Emerald sprite {actor['graphics_id']}")
        if name[7:] in MORTI_LAYOUT_CROPS:
            x, y, _, _ = MORTI_LAYOUT_CROPS[name[7:]]
            actor.update(x=obj["x"]-x, y=obj["y"]-y)
        if override:
            (actor["x"], actor["y"]), = override
        block, _ = grid_tile(terrain.grid(room["layout"]), point(actor))
        actor["elevation"] = block >> 12 or obj["elevation"]
        if key in GYMS and point(actor) != point(old):
            raise ValueError(f"{key}: protected puzzle trainer moved")
        events[lid-1] = actor
        actors.append(dict(entry, dialogue=hashes, **actor))
        changes[mid].add(lid)

    for (mid, lid), script in old_trainers.items():
        obj = before[mid][lid-1]
        if obj["flag"] != "0" or obj["script"] != script:
            raise ValueError(f"{mid}: invalid retirement")
        rooms[mid]["object_events"][lid-1] = dict(obj, x=-128, y=-128, script="NULL",
            trainer_type="TRAINER_TYPE_NONE", trainer_sight_or_berry_tree_id="0")
        changes[mid].add(lid)
    ordinary = [a for a in actors if "id" in a]
    if (len(bindings) != 348 or len(ordinary) != 359 or sum(a["double"] for a in ordinary) != 22
            or sum(v.count("Level:") for v in records.values()) != 700
            or sum(records[i].count("Level:") for i in range(2028, 2365)) != 680):
        raise ValueError("Incomplete Morti roster")
    # Keep story scripts and their flags in the obstacle-state comparison.
    reserved = {maps["Sinnoh_"+n]["id"]: set().union(*(course(run) for run in runs)) for n, runs in RUNS.items()}
    original = {m: list(items) for m, items in before.items()}
    for a in moved:
        mid, lid = a["map"], a["local_id"]
        original[mid][lid-1] = rooms[mid]["object_events"][lid-1]
    stats = validate(tree, maps, original, changes, actors, budget, project_residents=True,
                     pushes={"MAP_SINNOH_VICTORY_ROAD_2F": (13, (23, 36), (23, 38))}, reserved_cells=reserved)
    for a in moved:
        changes[a["map"]].add(a["local_id"])
    validate(tree, maps, before, {a["map"]: changes[a["map"]] for a in moved},
             [a for a in actors+moved if a["map"] in {m["map"] for m in moved}], budget, project_residents=True)
    for a in moved:
        if a["script"] == "Common_EventScript_FindItem":
            pickup, = (p for p in living["pickups"] if p["map"] == a["map"] and p["local_id"] == a["local_id"])
            pickup.update(a)
    for a in actors:
        if a["policy"] == "mart":
            x, y, face = STORES[a["donor_map"], a["donor_object"]]
            dx, dy = {"RIGHT": (1, 0), "DOWN": (0, 1), "UP": (0, -1)}[face]
            distance = 2 if a["map"].endswith("_2F") else 1
            a["approach"] = (x+dx*distance, y+dy*distance)
    prefixes = freeze_prefix(tree, before, changes, "horizon_m85_sinnoh_objects.h")
    archived = {}
    for mid, lids in changes.items():
        room = rooms[mid]
        archived[mid] = dict(count=len(before[mid]), objects=[
            dict(before[mid][lid-1], local_id=lid) for lid in sorted(lids) if lid <= len(before[mid])])
        write_json(tree / "data/maps" / room["name"] / "map.json", room)
    palettes = budget(tree, maps)
    for section in (living, report["sinnoh_m94a"], report["sinnoh_m94b"]):
        section["obj_palettes"].update({mid: palettes[mid] for mid in section["obj_palettes"]})
    stage_parties(tree, records)
    append(tree / "data/scripts/horizon_m14.inc", ".ifdef HorizonM5Enabled\n" + "\n\n".join(writer.scripts) + "\n.endif")
    receipt = dict(commit=commit, actors=actors, prefixes=prefixes, retired=sorted(old_trainers), archived=archived,
                   moved=moved, max_line_px=writer.max_width, reviewed=dict(Counter(census.values())), **stats)
    write_json(tree / "m14-sinnoh-parity.json", receipt)
    return receipt
