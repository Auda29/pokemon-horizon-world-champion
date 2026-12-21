"""Install Sinnoh living-world events after all M5 layout and opening passes."""

from collections import Counter, defaultdict
import re
from types import SimpleNamespace

from . import sinnoh_m85a_content as content
from .johto_living_m5 import JohtoFloor, MOTIONS, Terrain, add_object, event_footprint, footprint
from .kanto_living_m5 import DIRECTIONS, Dialogue, LAND, check_flag_references, distance, flag_values, neighbors, point, read
from .pilot import append, write_json
from .sinnoh_reach_m5 import EntranceAudit, FORCED, STRENGTH_BOULDERS, shift

PREFIX = "HorizonM85_"
NEUTRAL = "HorizonSinnoh_Neutral"
PLACEHOLDER = "Welcome to SINNOH!"
BLOCKED_TEXT = re.compile(
    r"\b(?:welcome to sinnoh|placeholder|TODO|HM\s*\d+|"
    r"teach (?:cut|fly|surf|strength|defog|rock smash|waterfall|rock climb)|your mother|"
    r"dig (?:in|down in) the underground|play (?:in )?(?:a )?super contest|"
    r"six hours|6 hours|transfer (?:from|with) (?:a )?(?:DS|cartridge))\b", re.I
)
FIRST_PERSON_SIGN = re.compile(r"\b(?:I|I'm|I've|I'll|we|we're|we've|we'll|me|my|our|us|ours|is mine)\b", re.I)
LAND = LAND | {0x09, 0x17, 0x25, 0xA0}
WATER = {0x10, 0x11, 0x12, 0x15, 0x22}
SWIMMERS = {"SWIMMER_M", "SWIMMER_F"}
SIGN_FACING = {"UP": "NORTH", "DOWN": "SOUTH", "LEFT": "WEST", "RIGHT": "EAST"}
# Rowan's donor plaque uses metatile 0x003 without the collision bit.
ROWANS_LAB_PLAQUE = ("MAP_SINNOH_SANDGEM_TOWN", (6, 8))
DIVERSE = {
    "MAN_1": ("MAN_3", "POKEFAN_M", "OLD_MAN", "MAN_4", "YOUNGSTER", "EXPERT_M",
              "CAMPER", "SCHOOL_KID_M", "MAN_5", "GENTLEMAN", "LITTLE_BOY", "HIKER"),
    "WOMAN_1": ("WOMAN_3", "POKEFAN_F", "OLD_WOMAN", "WOMAN_2", "LASS", "EXPERT_F",
                "PICNICKER", "GIRL_3", "WOMAN_5", "BEAUTY", "LITTLE_GIRL", "WOMAN_4"),
}
ROLE_GROUPS = (
    (("VALLEY_WINDWORKS", "POKETCH_CO", "CONTROL_ROOM", "LABORATORY"),
     ("SCIENTIST_1", "SCIENTIST_2", "HIKER", "WORKER_F")),
    (("MINING_MUSEUM", "OREBURGH_MINE", "OREBURGH_GATE", "FUEGO_IRONWORKS", "IRON_ISLAND"),
     ("HIKER", "MAN_5", "WORKER_F", "MANIAC", "SCIENTIST_1")),
    (("JUBILIFE_TV",), ("REPORTER_F", "REPORTER_M", "SCIENTIST_2", "MAN_5")),
    (("TRAINERS_SCHOOL",), ("SCHOOL_KID_M", "GIRL_3", "YOUNGSTER", "LASS", "EXPERT_F", "GENTLEMAN")),
    (("CANALAVE_LIBRARY", "SOLACEON_RUINS", "CELESTIC_TOWN_NORTH_HOUSE"),
     ("EXPERT_F", "GENTLEMAN", "MANIAC", "OLD_WOMAN")),
    (("VALLEY_WINDWORKS_OUTSIDE", "FLOAROMA_MEADOW", "FLOWER_SHOP"),
     ("POKEFAN_F", "PICNICKER", "OLD_WOMAN")),
)
TOWN_ROLES = {
    # The summit reserves its other palettes for the two story parties.
    "SPEAR_PILLAR": ("OLD_MAN", "MAN_4", "EXPERT_M", "OLD_MAN", "MAN_4"),
    "CANALAVE_CITY": ("SAILOR", "EXPERT_F", "HIKER", "FISHERMAN"),
    "FLOAROMA_TOWN": ("POKEFAN_F", "OLD_WOMAN", "WORKER_F", "PICNICKER"),
    "JUBILIFE_CITY": ("SCHOOL_KID_M", "REPORTER_F", "REPORTER_M", "SCIENTIST_1"),
    "OREBURGH_CITY": ("HIKER", "MANIAC", "WORKER_F", "HIKER"),
    "ETERNA_CITY": ("OLD_WOMAN", "PICNICKER", "EXPERT_M", "CYCLING_TRIATHLETE_F"),
    "HEARTHOME_CITY": ("POKEFAN_M", "BEAUTY", "EXPERT_F", "GENTLEMAN"),
    "PASTORIA_CITY": ("FISHERMAN", "TUBER_M", "OLD_WOMAN", "SAILOR"),
    "SNOWPOINT_CITY": ("EXPERT_F", "HIKER", "WORKER_F", "CAMPER", "HIKER"),
    "SOLACEON_TOWN": ("CAMPER", "REPORTER_M", "MANIAC", "POKEFAN_F"),
    "SUNYSHORE_CITY": ("HIKER", "POKEFAN_F", "SAILOR", "SCIENTIST_2"),
    "VEILSTONE_CITY": ("GENTLEMAN", "BLACK_BELT", "HIKER", "WOMAN_4"),
}


class SinnohDialogue(Dialogue):
    def text(self, label, value, *, scroll=False):
        if BLOCKED_TEXT.search(value):
            raise ValueError(f"{label}: Sinnoh canon or placeholder conflict: {value}")
        return super().text(label, value, scroll=scroll)

    def branch(self, label, receipt, active, cleared):
        self.scripts.append(self.branch_source(label, receipt, active, cleared))
        return label

    def branch_source(self, label, receipt, active, cleared):
        a = self.text(label + "_Text", active)
        b = self.text(label + "_ClearedText", cleared)
        return (f"{label}::\n\tsetvar VAR_0x8004, {receipt}\n"
                "\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"
                f"\tgoto_if_eq VAR_RESULT, TRUE, {label}_Cleared\n"
                f"\tmsgbox {a}, MSGBOX_NPC\n\tend\n"
                f"{label}_Cleared:\n\tmsgbox {b}, MSGBOX_NPC\n\tend")


class SinnohTerrain(Terrain):
    def __init__(self, tree, rooms, flags):
        super().__init__(tree)
        self.rooms = {room["id"]: room for room in rooms.values()}
        self.flags = flags
        for entry in self.layouts.values():
            entry.setdefault("layout_version", "emerald")

    def floor(self, room):
        grid = self.grid(room["layout"])
        connections = [(row["direction"], row["offset"], self.grid(self.rooms[row["map"]]["layout"]))
                       for row in room["connections"] or ()]
        flags = {}
        for i, event in enumerate(room["object_events"], 1):
            value = str(event.get("flag", 0))
            flag = self.flags[value] if value.startswith("FLAG_") else int(value, 0)
            if flag:
                flags[i] = flag
        return SinnohFloor(room, grid, connections, flags=flags)


class SinnohFloor(JohtoFloor):
    def __init__(self, room, grid, connections, *, flags=None):
        w, h, blocks, primary, secondary, limit = grid

        def metatile(index):
            return SimpleNamespace(behavior=primary[index] if index < limit else secondary[index - limit])

        super().__init__(room, SimpleNamespace(width=w, height=h, blocks=blocks, metatile=metatile))
        self.land = {p for p in self.elevation if self.behavior(p) in LAND}
        self.water = {p for p in self.elevation if self.behavior(p) in WATER}
        self.walk = {p for p in self.land if self.behavior(p) in (0, 0x0A, 0x16, 0x21, 0xA0)}
        self.added = set()
        objects = {i: event_footprint(event) for i, event in enumerate(room["object_events"], 1)}
        boulders = {point(event) for event in room["object_events"] if event["graphics_id"] in STRENGTH_BOULDERS}
        facing = {v: k for k, v in SIGN_FACING.items()}
        signs = [(point(event), facing.get(event.get("player_facing_dir", "").rsplit("_", 1)[-1]))
                 for event in room["bg_events"]]
        self.audit = EntranceAudit(grid, [point(e) for e in room["warp_events"]], connections,
                                   objects, signs, [point(e) for e in room["coord_events"]],
                                   flags=flags, boulders=boulders)
        self.reachable = self.audit.reachable
        forced = {p for p, (_, behavior) in self.audit.tiles.items() if behavior in FORCED}
        self.fixed.update(forced | set().union(*(neighbors(p) for p in forced)))
        self.reserved.update(self.fixed)
        self.unsafe.update(self.fixed)
        self.fixed.update(self.audit.strength_tiles)
        self.reserved.update(self.audit.strength_tiles)

    def attach_sign(self, point_, tile):
        block = self.block(point_)
        walkable = (self.room["id"], point_) == ROWANS_LAB_PLAQUE
        if block & 0x3FF != tile or bool(block & 0xC00) == walkable or point_ in self.occupied:
            raise ValueError(f"{self.room['id']}: sign fixture changed at {point_}")
        for facing in ("UP", "LEFT", "RIGHT", "DOWN"):
            dx, dy = DIRECTIONS[facing]
            approach = (point_[0] - dx, point_[1] - dy)
            if approach in (self.land & self.reachable) - self.occupied - self.warps:
                self.fixed.update((point_, approach))
                self.reserved.update({point_, approach} | neighbors(point_))
                return facing, approach
        raise ValueError(f"{self.room['id']}: no reachable approach to sign {point_}")

    def reserve(self, cells, reached):
        self.added.update(cells)
        self.occupied.update(cells)
        self.unsafe.update(cells)
        self.reserved.update(q for p in cells for q in neighbors(p) | {p})
        self.reachable = reached

    def approaches_for(self, p, area, surface, reached):
        for facing, delta in DIRECTIONS.items():
            q = shift(p, delta)
            if q in (surface & reached) - area - self.unsafe and self.inside(q) and self.linked(p, q):
                yield facing, q

    def wander(self, p, *, existing=False):
        # The actor's original cell remains occupied. Treat its entire new
        # footprint as occupied simultaneously when checking spare routes.
        if p not in self.walk or not self.inside(p) or p in self.fixed:
            return None
        for motion, rx, ry in MOTIONS:
            area = footprint(p, rx, ry)
            extra = area - {p} if existing else area
            if (not area <= self.walk or extra & self.fixed or extra & self.occupied
                    or any(not self.inside(q) or self.elevation[q] != self.elevation[p] for q in area)
                    or not self.can_bypass(p, area, self.land)):
                continue
            reached, loss = self.audit.compare(self.added | extra)
            if loss is None and (approach := next(self.approaches_for(p, area, self.land, reached), None)):
                self.reserve(area, reached)
                return motion, rx, ry, approach[1]
        return None

    def place_object(self, anchor, *, trainer=False, water=False, move=False):
        surface = self.water if water else self.land
        for p in sorted((surface & self.reachable) - self.reserved,
                        key=lambda q: (distance(q, anchor), q[1], q[0])):
            if not self.inside(p) or not self.can_bypass(p, {p}, surface):
                continue
            if not any(self.approaches_for(p, {p}, surface, self.reachable)):
                continue
            reached, loss = self.audit.compare(self.added | {p})
            if loss is not None:
                continue
            if move and (wandering := self.wander(p)) is not None:
                motion, rx, ry, approach = wandering
                return p, approach, self.elevation[p], motion, rx, ry
            for facing, approach in self.approaches_for(p, {p}, surface, reached):
                if trainer and not self.can_bypass(approach, {p, approach}, surface):
                    continue
                self.reserve({p}, reached)
                return p, approach, self.elevation[p], "LOOK_AROUND" if move else "FACE_" + facing, 0, 0
        raise ValueError(f"{self.room['id']}: no safe {'water' if water else 'land'} placement near {anchor}")


def flag_name(flag):
    return f"FLAG_ITEM_HORIZON_SINNOH_{flag:X}"


def trainer_name(trainer_id):
    return f"TRAINER_HORIZON_SINNOH_ROUTE_{trainer_id}"


def allocation(tree, definitions):
    selected = {flag for flag, *_ in content.PICKUPS}
    daily = next(flag for flag, names in definitions.items() if "DAILY_FLAGS_START" in names)
    if len(selected) != len(content.PICKUPS) or any(flag >= daily for flag in selected):
        raise ValueError("Sinnoh pickup flags must be unique and outside the daily reset range")
    for flag in selected:
        if definitions[flag] != [f"FLAG_UNUSED_0x{flag:X}"]:
            raise ValueError(f"Sinnoh pickup flag {flag:#x} is occupied by {definitions[flag]}")
    check_flag_references(tree, definitions, selected)

    trainers = tree / "include/horizon_gba_trainer_ids.h"
    declared = {name: int(n) for name, n in re.findall(r"^#define (TRAINER_\w+)\s+(\d+)\b", trainers.read_text(), re.M)}
    first = declared.pop("TRAINER_HORIZON_SINNOH_FIRST")
    last = declared.pop("TRAINER_HORIZON_SINNOH_LAST")
    legacy = declared["TRAINER_HORIZON_SINNOH_BARRY_LEGACY_SLOT"]
    taken = set(declared.values())
    native = (tree / "include/constants/opponents.h").read_text()
    taken.update(int(n) for n in re.findall(r"^#define TRAINER_\w+\s+(\d+)\b", native, re.M))
    ids = {tid for tid, *_ in content.TRAINERS}
    if (len(ids) != len(content.TRAINERS) or not ids <= set(range(first, last + 1)) or ids & taken
            or legacy in {tid - first + 1 for tid in ids}):
        raise ValueError(f"Sinnoh trainer or HZSV slot collision: {sorted(ids & taken)}")
    species_header = (tree / "include/constants/species.h").read_text()
    allowed = {name for name, n in re.findall(r"SPECIES_(\w+) = (\d+),", species_header) if 1 <= int(n) <= 493}
    for _, _, name, _, _, _, team in content.TRAINERS:
        if not 1 <= len(team) <= 6 or any(mon.upper().replace(" ", "_") not in allowed for mon in team):
            raise ValueError(f"{name}: trainer party must contain Gen 1–4 Pokémon")
    items = (tree / "include/constants/items.h").read_text()
    for _, _, item, *_ in content.PICKUPS:
        if not re.search(rf"\bITEM_{item}\b", items):
            raise ValueError(f"Unknown Sinnoh pickup item {item}")

    flag_path = tree / "include/constants/flags.h"
    source = flag_path.read_text()
    for flag in sorted(selected):
        source = re.sub(rf"\bFLAG_UNUSED_0x{flag:X}\b", flag_name(flag), source)
    flag_path.write_text(source)
    fly = {name: flag for flag, names in definitions.items() for name in names
           if name.startswith(("FLAG_VISITED_", "FLAG_LANDMARK_", "FLAG_WORLD_MAP_")) and flag != 0}
    return first, fly


def register_trainer(dialogue, script, row):
    trainer_id, _, name, role, _, _, team = row
    graphics, cls, portrait, gender = content.ROLES[role]
    symbol = trainer_name(trainer_id)
    dialogue.trainer(script, symbol, content.TRAINER_LINES[trainer_id])
    party = "\n".join(f"\n{mon}\nLevel: 5" for mon in team)
    return graphics, (f"=== {symbol} ===\nName: {name}\nClass: {cls}\nPic: {portrait}\n"
                      f"Gender: {gender}\nAI: Basic Trainer\n{party}\n")


def resident_graphics(name, original, index):
    if name in TOWN_ROLES and index < len(TOWN_ROLES[name]):
        return TOWN_ROLES[name][index]
    for prefixes, roles in ROLE_GROUPS:
        if any(part in name for part in prefixes):
            return roles[index % len(roles)]
    choices = DIVERSE.get(original.removeprefix("OBJ_EVENT_GFX_"))
    offset = sum(ord(c) for c in name)
    return choices[(offset + index) % len(choices)] if choices else original.removeprefix("OBJ_EVENT_GFX_")


def reception(dialogue, name, lid):
    return dialogue.message(f"HorizonM104_{name}_Desk{lid}", content.RECEPTION[name][lid - 1], "NPC")


def replace_neutral(name, room, floor, dialogue, result):
    tag = PREFIX + name
    baseline = [i for i, actor in enumerate(room["object_events"], 1) if actor["script"] == NEUTRAL]
    actors = [room["object_events"][i - 1] for i in baseline]
    humans = sum(not actor["graphics_id"].startswith("OBJ_EVENT_GFX_SPECIES(") for actor in actors)
    story, branches = content.STORY_RESIDENTS.get(name, (None, ()))
    lines = branches if story is not None else content.RESIDENTS.get(name, ())
    if humans != len(lines):
        raise ValueError(f"{name}: {humans} staged civilian slots for {len(lines)} authored conversations")
    index = 0
    for lid, actor in zip(baseline, actors, strict=True):
        label = f"{tag}_Resident{lid}"
        original_graphics = actor["graphics_id"]
        old_range = actor["movement_range_x"], actor["movement_range_y"]
        if original_graphics.startswith("OBJ_EVENT_GFX_SPECIES("):
            species = original_graphics.split("(")[1][:-1]
            voice = (content.MINE_MACHOP[lid] if name == "OREBURGH_MINE_B2F" and species == "MACHOP"
                     else content.POKEMON_VOICES[species])
            actor["script"] = dialogue.message(label, voice, "SIGN")
            result["pokemon"].append(dict(map=room["id"], local_id=lid, **actor))
            continue
        actor["graphics_id"] = "OBJ_EVENT_GFX_" + resident_graphics(name, original_graphics, index)
        actor["script"] = (dialogue.message(label, lines[index], "NPC") if story is None
                           else dialogue.branch(label, story, *lines[index]))
        entry = dict(map=room["id"], local_id=lid, baseline_range=old_range)
        if story is not None:
            entry["story_receipt"] = story
        p = point(actor)
        if name == "MINING_MUSEUM" and lid == 5:
            actor.update(movement_type="MOVEMENT_TYPE_FACE_LEFT", movement_range_x=0, movement_range_y=0)
        elif (story is None and original_graphics != "OBJ_EVENT_GFX_NURSE"
                and old_range == (0, 0) and actor["movement_type"].startswith("MOVEMENT_TYPE_FACE_")
                and "_ROOM" not in name and not name.startswith("GALACTIC_")):
            actor["movement_type"] = "MOVEMENT_TYPE_LOOK_AROUND"
            # Keep the Meadow approaches and Temple landing clear at all times.
            fixed = (name == "FLOAROMA_TOWN" and lid in (1, 2)) or (name == "SNOWPOINT_CITY" and lid == 5)
            if not fixed and (wandering := floor.wander(p, existing=True)):
                motion, rx, ry, approach = wandering
                actor.update(movement_type="MOVEMENT_TYPE_" + motion, movement_range_x=rx, movement_range_y=ry)
                entry["approach"] = approach
        entry.update(actor)
        result["actors"].append(entry)
        index += 1
    return len(baseline)


def retire_script(tree, dialogue):
    path = tree / "data/scripts/horizon_sinnoh.inc"
    source = path.read_text()
    start, stop = source.index(NEUTRAL + "::"), source.index("HorizonSinnoh_Offline::")
    if stop <= start or PLACEHOLDER not in source[start:stop]:
        raise ValueError("Sinnoh neutral script definition changed")
    path.write_text(source[:start] + source[stop:])

    path = tree / "data/scripts/horizon_sinnoh_campaign.inc"
    source = path.read_text()
    start, stop = source.index("HorizonSinnoh_WindworksFamilyText::"), source.index("HorizonSinnoh_SpearBarryText::")
    branch = dialogue.branch_source(PREFIX + "WindworksFamily", 135, *content.WINDWORKS_FAMILY)
    replacement = f"HorizonSinnoh_WindworksFamily::\n\tgoto {PREFIX}WindworksFamily\n\n"
    path.write_text(source[:start] + replacement + source[stop:])
    dialogue.scripts.append(branch)


def regional_text_paths(tree, directories):
    scripts = tree / "data/scripts"
    regional = sorted(scripts.glob("horizon_sinnoh*.inc"))
    regional.extend(tree / "data/maps" / directory / "scripts.inc" for directory in directories)
    regional.extend((scripts / "horizon_opening_m8.inc", scripts / "horizon_m3.inc"))
    return regional


def gift_name_width(tree, dialogue):
    source = (tree / "src/horizon/horizon_gba_sinnoh_story.c").read_text()
    gifts = source.split("sSinnohGifts[] = {", 1)[1].split("};", 1)[0]
    symbols = [*re.findall(r"\bITEM_\w+", gifts), "ITEM_RARE_CANDY"]
    items = (tree / "src/data/items.h").read_text()
    names = [re.search(rf'\[{item}\]\s*=\s*\{{\s*\.name\s*=\s*ITEM_NAME\("([^"]+)"\)', items)[1]
             for item in symbols]
    return max(map(dialogue.width, names))


def audit_existing_lines(tree, directories, dialogue, gift_width):
    """Keep legacy labels and commands. Reflow only lines exceeding the font box."""
    labels = {}
    pattern = re.compile(r'^(\w+)::?\n((?:\s*\.string "[^"\n]*"\n)+)', re.M)
    opening_names = re.compile(r"(Twinleaf|Rowan|Verity|Jubilife|Sinnoh|LakeChoose|LakeReceived|Barry|Report|NoStarterSpace)")

    def width(line):
        return dialogue.width(line.replace("{STR_VAR_1}", "")) + line.count("{STR_VAR_1}") * gift_width

    for path in regional_text_paths(tree, directories):
        source = path.read_text()
        replacements = []
        for match in pattern.finditer(source):
            label, body = match.groups()
            if path.name in ("horizon_opening_m8.inc", "horizon_m3.inc") and not opening_names.search(label):
                continue
            values = re.findall(r'\.string "([^"]*)"', body)
            for value in values:
                for row in re.split(r"\\[npl]", value.removesuffix("$")):
                    if not row:
                        continue
                    if any(c not in dialogue.glyph for c in row.replace("{STR_VAR_1}", "")):
                        raise ValueError(f"{label}: unsupported character in legacy Sinnoh text {row!r}")
            lines = re.split(r"(\\[npl])", "".join(values).removesuffix("$"))
            if any(width(line) > 208 for line in lines[::2]):
                # Legacy long lines mostly predate proportional measurement.
                # Preserve page/scroll controls and add scroll lines only.
                fixed = []
                for i, line in enumerate(lines):
                    if i % 2:
                        fixed.append(line)
                    else:
                        words = line.split()
                        rows = [""]
                        for word in words:
                            candidate = " ".join(filter(None, (rows[-1], word)))
                            if width(candidate) <= 208:
                                rows[-1] = candidate
                            else:
                                rows.append(word)
                        fixed.append(r"\l".join(rows))
                values = ["".join(fixed) + "$"]
                replacements.append((match.start(2), match.end(2), f'\t.string "{values[0]}"\n'))
            widths = [width(row) for row in re.split(r"\\[npl]", "".join(values).removesuffix("$"))]
            widest = max(widths, default=0)
            if widest > 208:
                raise ValueError(f"{label}: Sinnoh dialogue still overflows the native box")
            labels[label] = widest
        for start, end, value in reversed(replacements):
            source = source[:start] + value + source[end:]
        if replacements:
            path.write_text(source)
    return labels


def install(tree, palette_budget):
    root = tree / "data/maps"
    groups = read(root / "map_groups.json")
    directories = [name for group in groups["group_order"] for name in groups[group] if name.startswith("Sinnoh_")]
    rooms = {directory[7:]: read(root / directory / "map.json") for directory in directories}
    if len(rooms) != 355:
        raise ValueError(f"Expected 355 linked Sinnoh maps, found {len(rooms)}")

    definitions = flag_values(tree)
    trainer_first, fly = allocation(tree, definitions)
    terrain = SinnohTerrain(tree, rooms, {name: flag for flag, names in definitions.items() for name in names})
    dialogue = SinnohDialogue(tree)
    trainers, pickups = defaultdict(list), defaultdict(list)
    for row in content.TRAINERS:
        trainers[row[1]].append(row)
    for row in content.PICKUPS:
        pickups[row[1]].append(row)
    if unknown := (content.RESIDENTS.keys() | content.STORY_RESIDENTS.keys() | content.NEW_RESIDENTS.keys()
                   | content.SIGNS.keys() | trainers.keys() | pickups.keys()) - rooms.keys():
        raise ValueError(f"M8.5a content references unlinked Sinnoh maps: {sorted(unknown)}")

    appended, parties, reach = {}, [], {}
    result = dict(actors=[], pokemon=[], signs=[], trainers=[], pickups=[])
    retired = 0
    for name, room in rooms.items():
        floor = terrain.floor(room)
        original = len(room["object_events"])
        reach[room["id"]] = floor.audit.stats
        tag = PREFIX + name
        for x, y, tile, text in content.SIGNS.get(name, ()):
            if FIRST_PERSON_SIGN.search(text):
                raise ValueError(f"{tag}: fixture uses first-person dialogue")
            facing, approach = floor.attach_sign((x, y), tile)
            script = dialogue.message(f"{tag}_Sign{len(room['bg_events']) + 1}", text, "SIGN")
            event = dict(type="sign", x=x, y=y, elevation=0,
                         player_facing_dir="BG_EVENT_PLAYER_FACING_" + SIGN_FACING[facing], script=script)
            room["bg_events"].append(event)
            result["signs"].append(dict(map=room["id"], metatile=tile, approach=approach, **event))

        replaced = replace_neutral(name, room, floor, dialogue, result)
        retired += replaced
        for lid, actor in enumerate(room["object_events"], 1):
            if actor["script"] == "HorizonSinnoh_Offline":
                actor["script"] = reception(dialogue, name, lid)
                replaced = True
        for graphics, x, y, text in content.NEW_RESIDENTS.get(name, ()):
            placement = floor.place_object((x, y), move=True)
            script = dialogue.message(f"{tag}_Resident{len(room['object_events']) + 1}", text, "NPC")
            result["actors"].append(add_object(room, placement, graphics, script))
        for row in trainers[name]:
            trainer_id, _, trainer, role, x, y, team = row
            script = tag + f"_Trainer{trainer_id}"
            graphics, party = register_trainer(dialogue, script, row)
            parties.append(party)
            placement = floor.place_object((x, y), trainer=True, water=graphics in SWIMMERS)
            event = add_object(room, placement, graphics, script, trainer_type="TRAINER_TYPE_NORMAL",
                               trainer_sight_or_berry_tree_id="1")
            result["trainers"].append(dict(id=trainer_id, slot=trainer_id - trainer_first + 1,
                                           name=trainer, team=team, **event))
        for flag, _, item, x, y in pickups[name]:
            placement = floor.place_object((x, y))
            event = add_object(room, placement, "ITEM_BALL", "Common_EventScript_FindItem", flag=flag_name(flag),
                               trainer_sight_or_berry_tree_id="ITEM_" + item)
            result["pickups"].append(dict(flag_id=flag, item="ITEM_" + item, **event))
        if len(room["object_events"]) > original:
            if len(room["object_events"]) > 64:
                raise ValueError(f"{room['id']}: too many object templates")
            first = next((i for i, obj in enumerate(room["object_events"][:original])
                          if obj["script"] == "HorizonWorld_Envoy"), original)
            appended[room["id"]] = first
        if replaced or name in content.SIGNS or len(room["object_events"]) != original:
            write_json(root / ("Sinnoh_" + name) / "map.json", room)

    retire_script(tree, dialogue)
    gift_width = gift_name_width(tree, dialogue)
    legacy_widths = audit_existing_lines(tree, directories, dialogue, gift_width)
    palettes = palette_budget(tree, rooms)
    if over_budget := {name: count for name, count in palettes.items() if count > 14}:
        raise ValueError(f"Sinnoh exceeds 14 simultaneous OBJ palettes: {over_budget}")
    definitions = [f"#define {trainer_name(tid)} {tid}" for tid, *_ in content.TRAINERS]
    append(tree / "include/horizon_gba_trainer_ids.h", "#ifdef HORIZON_M5_WORLD\n" + "\n".join(definitions) + "\n#endif")
    for path in (tree / "src/data/trainers.party", tree / "test/battle/trainer_control.party"):
        if path.is_file():
            append(path, "\n\n".join(parties))
    (tree / "include/horizon_m85_sinnoh_objects.h").write_text("\n".join(
        f"    case {map_id}: return {count};" for map_id, count in appended.items()) + "\n")
    script = "data/scripts/horizon_m85_sinnoh.inc"
    (tree / script).write_text(".ifdef HorizonM5Enabled\n" + "\n\n".join(dialogue.scripts) + "\n.endif\n")
    append(tree / "data/event_scripts.s", f'\t.include "{script}"')
    append(tree / "data/specials.inc", "#ifdef HORIZON_M5_WORLD\n\tdef_special HorizonM5_GetSinnohStoryFlag\n#endif")

    sprite_counts = Counter(row["graphics_id"] for row in result["actors"])
    result.update(map_count=len(rooms), retired=retired, obj_palettes=palettes,
                  appended=appended, reach=reach, text_labels=sorted(dialogue.texts), legacy_widths=legacy_widths,
                  gift_name_width=gift_width,
                  max_line_px=max(dialogue.max_width, *legacy_widths.values()), fly_flags=fly,
                  sprite_counts=dict(sprite_counts), wanderers=sum("WANDER" in row["movement_type"] for row in result["actors"]))
    return result
