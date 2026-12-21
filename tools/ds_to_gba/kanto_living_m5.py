"""Stage original Kanto living-world events after all M5 layout and opening edits."""

import ast
from collections import Counter, defaultdict
from functools import lru_cache
import json
import operator
import re

from . import kanto_m83a_content as content
from .m3 import object_event
from .native_assembly import NativeLayout
from .pilot import append, write_json

PREFIX = "HorizonM83_"
NEUTRAL = "HorizonKanto_Neutral"
LEGACY_TEXT = "KANTO services are open."
BLOCKED_TEXT = re.compile(
    r"Welcome to KANTO!|KANTO services are open\.|HorizonKanto_Neutral|"
    r"S\.\s*S\.\s*ANNE\b|\bHM\s*0[1-8]\b|\bHM moves?\b|Teach (?:\w+ )?(?:Cut|Surf|Flash) to|"
    r"KOGA (?:is|leads).{0,32}FUCHSIA|GIOVANNI (?:is|leads).{0,32}VIRIDIAN|"
    r"GIOVANNI (?:runs|leads).{0,32}(?:SILPH|HIDEOUT)|BLAINE (?:leads|runs).{0,32}CINNABAR GYM|"
    r"RED (?:still )?lives next door|RED (?:just|has just) started his journey|"
    r"SAFARI ZONE (?:is )?(?:now )?open|(?:LAVENDER )?POK[ÉE]MON TOWER|"
    r"OAK'S PARCEL|BIKE VOUCHER|S\.S\. TICKET|SILPH SCOPE|POK[ÉE] FLUTE(?! STATION)|"
    r"FAME CHECKER|TEACHY TV|SEVII ISLANDS",
    re.IGNORECASE,
)
DIRECTIONS = {"DOWN": (0, 1), "UP": (0, -1), "LEFT": (-1, 0), "RIGHT": (1, 0)}
LAND = {0, 2, 3, 6, 7, 8, 10, 11, 12, 0x16, 0x21, 0x24, 0x2B}
WATER = {0x10, 0x11, 0x12, 0x15, 0x22}
SWIMMERS = {"SWIMMER_M", "SWIMMER_F"}
CYCLING_ROAD = {0xC8, 0xC9}
PICKUP_SLOTS = range(0x270, 0x29D)
FIRST_PERSON_SIGN = re.compile(r"\b(?:I(?:\s|')|my\s|mine\b|me\b|we(?:\s|')|our\s)", re.IGNORECASE)
# Local IDs are those of the imported map, after donor-only objects are filtered.
COUNTER_STAFF = {
    "SilphCo_1F": (1,), "PewterCity_Museum_1F": (1,), "CeladonCity_DepartmentStore_1F": (1,),
    "CeladonCity_Restaurant": (1,), "CeladonCity_Hotel": (1,), "FuchsiaCity_SafariZone_Entrance": (1, 2),
    "CeruleanCity_BikeShop": (1,), "CeladonCity_GameCorner": (1, 2),
    "CeladonCity_GameCorner_PrizeRoom": (3, 4, 5),
}
PROTECTED = {"PalletTown", "PalletTown_ProfessorOaksLab", "Kanto_PalletTown_HorizonHouse_1F",
             "Kanto_PalletTown_HorizonHouse_2F"}
TOWN_GRAPHICS = {
    "ViridianCity": ("POKEFAN_M", "OLD_MAN", "WOMAN_3", "SCHOOL_KID_M", "YOUNGSTER"),
    "PewterCity": ("LASS", "MANIAC", "FAT_MAN", "BUG_CATCHER", "CAMPER", "SCIENTIST_1"),
    "CeruleanCity": ("MAN_3", "LITTLE_BOY", "MAN_2", "LASS", "CAMPER", "WOMAN_1"),
    "SaffronCity": ("SCHOOL_KID_M", "MAN_3", "MAN_4", "CAMPER", "LASS", "REPORTER_F"),
    "CeladonCity": ("POKEFAN_M", "LITTLE_GIRL", "WOMAN_2", "OLD_MAN", "EXPERT_M", "GENTLEMAN", "YOUNGSTER", "SCIENTIST_1"),
    "LavenderTown": ("LITTLE_GIRL", "REPORTER_M", "YOUNGSTER"),
    "FuchsiaCity": ("MAN_4", "YOUNGSTER", "LITTLE_BOY", "OLD_MAN", "BUG_CATCHER", "LASS"),
    "ViridianForest": ("BUG_CATCHER", "CAMPER"),
    "Route1": ("MART_EMPLOYEE", "YOUNGSTER"),
}
ROLE_GRAPHICS = {
    "Gym": ("MAN_2",), "Entrance": ("MAN_4",), "SeaCottage": ("SCIENTIST_1",),
    "Restaurant": ("COOK",), "SilphCo": ("SCIENTIST_1", "MAN_4"),
    "SafariZone": ("MAN_4", "FISHERMAN", "MANIAC"),
}
NATURAL_SPRITES = {"MAN_1": ("MAN_3", "POKEFAN_M", "MAN_5"),
                   "WOMAN_1": ("WOMAN_4", "POKEFAN_F", "WOMAN_5"),
                   "BOY_1": ("YOUNGSTER", "SCHOOL_KID_M", "CAMPER"),
                   "GIRL_1": ("LASS", "PICNICKER", "GIRL_2")}


def read(path):
    return json.loads(path.read_text())


def kanto_maps(tree):
    all_maps = tree / "data/maps"
    groups = read(all_maps / "map_groups.json")
    identities = read(tree / "m4-kanto-runtime-budget.json")["maps"]
    maps = {}
    for group in groups["group_order"]:
        for name in groups[group]:
            if name.startswith("Kanto_") or name.endswith("_Frlg"):
                room = read(all_maps / name / "map.json")
                if name.startswith("Kanto_") or room["id"] in identities:
                    maps[name] = room
    return maps


def point(event):
    return event["x"], event["y"]


def neighbors(p):
    x, y = p
    return {(x + dx, y + dy) for dx, dy in DIRECTIONS.values()}


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


class Floor:
    def __init__(self, room, layout):
        self.room = room
        self.width, self.height = layout.width, layout.height
        self.elevation = {}
        self.land, self.water = set(), set()
        for i, block in enumerate(layout.blocks):
            if block & 0xC00:
                continue
            behavior = layout.metatile(block & 0x3FF).behavior
            xy = i % self.width, i // self.width
            self.elevation[xy] = block >> 12
            if behavior in LAND:
                self.land.add(xy)
            elif room["id"] == "MAP_ROUTE17" and behavior in CYCLING_ROAD:
                self.land.add(xy)
            elif behavior in WATER:
                self.water.add(xy)
        warps = {point(event) for event in room["warp_events"]}
        approaches = set().union(*(neighbors(p) for p in warps))
        self.warps = warps
        features = room["coord_events"] + room["bg_events"]
        self.fixed = warps | approaches | {point(e) for e in features}
        self.fixed.update(q for event in features for q in neighbors(point(event)))
        self.reserved = self.fixed.copy()
        self.occupied = {point(e) for e in room["object_events"]}
        # Reserve standing room at counters, speaking sides of signs, and exits.
        self.reserved.update(self.occupied)
        for event in room["object_events"] + room["bg_events"]:
            self.reserved.update(neighbors(point(event)))

    def inside(self, p):
        return 0 < p[0] < self.width - 1 and 0 < p[1] < self.height - 1

    def linked(self, p, q):
        a, b = self.elevation[p], self.elevation[q]
        return a == b or a == 0 or b == 0

    def bypass(self, p, footprint, surface):
        """Prove adjacent lanes can go around the entire reserved footprint."""
        x, y = p
        available = {q for q in surface if abs(q[0] - x) <= 2 and abs(q[1] - y) <= 2}
        available -= footprint | self.occupied | self.warps
        approaches = {q for q in neighbors(p) & available if self.linked(p, q)}
        if len(approaches) < 2:
            return False
        seen = set()
        queue = [next(iter(approaches))]
        while queue:
            q = queue.pop()
            if q in seen:
                continue
            seen.add(q)
            queue.extend(r for r in neighbors(q) & (available - seen) if self.linked(q, r))
        return approaches <= seen

    def movement(self, obj, index):
        p = point(obj)
        # Staff, puzzle actors and cramped rooms retain their staged facing.
        if p not in self.land or not self.inside(p) or p in self.warps:
            return
        self.occupied.remove(p)
        unsafe = self.fixed | self.occupied | set().union(*(neighbors(q) for q in self.occupied))
        x, y = p
        axes = [((1, 0), "WANDER_LEFT_AND_RIGHT"), ((0, 1), "WANDER_UP_AND_DOWN")]
        if index % 2:
            axes.reverse()
        # A previous wanderer's range is reserved alongside the staged anchors.
        options = [((1, 1), "WANDER_AROUND"), *axes]
        for (rx, ry), movement in options:
            cells = {(x + dx, y + dy) for dx in range(-rx, rx + 1) for dy in range(-ry, ry + 1)}
            destinations = cells - {p}
            if (not cells & unsafe and all(self.inside(q) for q in cells)
                    and cells <= self.land and all(self.elevation[q] == self.elevation[p] for q in cells)
                    and all(not neighbors(q) & self.warps for q in cells)
                    and all(self.bypass(q, {q}, self.land) for q in cells)):
                obj.update(movement_type="MOVEMENT_TYPE_" + movement, movement_range_x=rx, movement_range_y=ry)
                self.fixed.update(cells)
                self.reserved.update(q for cell in cells for q in neighbors(cell) | {cell})
                break
        self.occupied.add(p)

    def place(self, *, trainer=False, water=False, anchor=None):
        surface = self.water if water else self.land
        if anchor is None:
            anchor = self.width // 3, self.height // 2
        for p in sorted(surface - self.reserved, key=lambda q: (distance(q, anchor), q[1], q[0])):
            adjacent = neighbors(p) & (surface - self.occupied - self.warps)
            dead_end = len(adjacent) == 1 and not trainer
            if not self.inside(p) or (not dead_end and not self.bypass(p, {p}, surface)):
                continue
            for facing, (dx, dy) in DIRECTIONS.items():
                approach = p[0] + dx, p[1] + dy
                if (approach in surface and approach not in self.reserved and self.inside(approach)
                        and self.linked(p, approach)
                        and (not trainer or self.bypass(approach, {approach, p}, surface))):
                    self.occupied.add(p)
                    self.reserved.update(neighbors(p) | {p})
                    return p, facing, approach, self.elevation[p]
        raise ValueError(f"{self.room['id']}: no safe {'trainer' if trainer else 'item'} placement near {anchor}")


class Dialogue:
    def __init__(self, tree):
        charmap = (tree / "charmap.txt").read_text()
        self.glyph = {ast.literal_eval(char): int(value, 16) for char, value in
                      re.findall(r"^('(?:[^'\\]|\\.)')\s*=\s*([0-9A-F]{2})\s*$", charmap, re.M)}
        fonts = (tree / "src/fonts.c").read_text()
        widths = re.search(r"gFontNormalLatinGlyphWidths\[\] = \{([^}]+)\}", fonts)[1]
        self.widths = [int(value) for value in re.findall(r"\d+", widths)]
        self.scripts = []
        self.texts = {}
        self.max_width = 0

    def width(self, line):
        # Conservative bounds for dynamic placeholders before the linked-ROM audit.
        pkmn_count = line.count("{PKMN}")
        line = line.replace("{PKMN}", "")
        for token, sample in (
            ("{STR_VAR_1}", "W" * 14),
            ("{STR_VAR_2}", "W" * 14),
            ("{STR_VAR_3}", "W" * 14),
            ("{PLAYER}", "W" * 7),
            ("{RIVAL}", "W" * 7),
            ("{REGION}", "W" * 13),
        ):
            line = line.replace(token, sample)
        return pkmn_count * 11 + sum(self.widths[self.glyph[c]] for c in line)

    def text(self, label, value, *, scroll=False):
        reject_text(label, value)
        rows = []
        for paragraph in value.split("\n"):
            start = len(rows)
            line = ""
            for word in paragraph.split():
                candidate = f"{line} {word}" if line else word
                if self.width(candidate) > 208:
                    rows.append(line)
                    candidate = word
                line = candidate
            rows.append(line)
        # Reflow only automatically wrapped tails. Leave explicit pauses intact.
        if (value and not scroll and len(rows) % 2 and len(rows) - start >= 2
                and " " not in rows[-1] and len(rows[-1]) <= 10):
            words = rows[-2].split()
            splits = [(" ".join(words[:i]), " ".join(words[i:] + [rows[-1]]))
                      for i in range(1, len(words)) if not words[i - 1].endswith(("Mt.", "MT."))]
            fits = [(a, b) for a, b in splits if self.width(b) <= 208]
            if fits:
                rows[-2:] = min(fits, key=lambda pair: abs(self.width(pair[0]) - self.width(pair[1])))
        if not value or any(not row or self.width(row) > 208 for row in rows):
            raise ValueError(f"{label}: text cannot fit the dialogue box")
        rendered = rows[0]
        for i, row in enumerate(rows[1:], 1):
            separator = r"\l" if scroll and i > 1 else r"\n" if i % 2 else r"\p"
            rendered += separator + row
        self.scripts.append(f'{label}::\n\t.string "{rendered}$"')
        self.texts[label] = rendered
        self.max_width = max(self.max_width, *(self.width(row) for row in rows))
        return label

    def trainer(self, script, symbol, lines):
        intro, defeat, after = lines
        challenge = self.text(script + "_Intro", intro, scroll=True)
        loss = self.text(script + "_Defeat", defeat, scroll=True)
        revisit = self.text(script + "_After", after)
        self.scripts.append(f"{script}::\n\ttrainerbattle_single {symbol}, {challenge}, {loss}\n"
                            f"\tmsgbox {revisit}, MSGBOX_NPC\n\tend")

    def message(self, label, value, kind):
        text = self.text(label + "_Text", value)
        self.scripts.append(f"{label}::\n\tmsgbox {text}, MSGBOX_{kind}\n\tend")
        return label


def reject_text(source, value):
    match = BLOCKED_TEXT.search(re.sub(r"\\[npl]", " ", value))
    if match:
        raise ValueError(f"{source}: retired Kanto dialogue or canon conflict: {match[0]}")


def facility(name):
    kinds = ("DepartmentStore", "SilphCo", "Restaurant", "Hotel", *content.FACILITY_SIGNS)
    return next((kind for kind in kinds if kind in name), "House")


def floor_directory(name, kind):
    floors = content.SILPH_FLOORS if kind == "SilphCo" else content.DEPARTMENT_FLOORS
    floor = name.rsplit("_", 1)[-1]
    return floor, floors[floor]


def sign_text(name, event, index):
    if point(event) in content.TOWN_SIGNS.get(name, {}):
        return content.TOWN_SIGNS[name][point(event)]
    route = re.fullmatch(r"Route(\d+)(?:_North|_South)?", name)
    if route:
        n = int(route[1])
        return f"ROUTE {n}\n{content.ROUTE_NOTICES[n - 1]}"
    if name == "ViridianForest":
        notices = ("Please leave fallen logs in place.", "The marked path turns here.",
                   "Look for trail markers at junctions.", "PEWTER CITY exit to the north.",
                   "Keep out of the undergrowth.", "VIRIDIAN CITY exit to the south.")
        return "VIRIDIAN FOREST\n" + notices[index % len(notices)]
    for stem, note in (("MtMoon", "MT. MOON\nWatch for loose stone along the walls."),
                       ("RockTunnel", "ROCK TUNNEL\nKeep to the marked path."),
                       ("SeafoamIslands", "SEAFOAM ISLANDS\nThe current is strongest in the lower caves.")):
        if name.startswith(stem):
            return note
    kind = facility(name)
    if kind in ("SilphCo", "DepartmentStore"):
        floor, (department, _) = floor_directory(name, kind)
        title = "SILPH CO." if kind == "SilphCo" else "CELADON DEPARTMENT STORE"
        detail = (("Use the stairs or elevator to change floors.", "Keep marked equipment bays clear.",
                   "Workstations are for assigned staff.", "Record equipment faults in the maintenance log.")
                  if kind == "SilphCo" else
                  ("Use the stairs or elevator to change floors.", "Ask at the counter for available stock.",
                   "Please keep the display aisles clear."))
        return f"{title}\n{floor}: {department}. {detail[index % len(detail)]}"
    title, lines = content.FACILITY_SIGNS.get(kind, content.FACILITY_SIGNS["House"])
    return title + "\n" + lines[index % len(lines)]


def indoor_lines(name, kind):
    if name in content.INDOOR_RESIDENTS:
        return content.INDOOR_RESIDENTS[name]
    if kind in ("SilphCo", "DepartmentStore"):
        return floor_directory(name, kind)[1][1]
    if kind == "Entrance":
        name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).replace("_", " ")
        name = re.sub(r"^Route(\d+)", r"Route \1", name)
        if name.endswith((" 1F", " 2F")):
            name, level = name.rsplit(" ", 1)
            if level == "2F":
                return (f"I can see most of the trail from this {name} lookout.",
                        f"I keep the {name} lookout window clean for bird counts.",
                        f"I'm mapping the bends in the trail from the {name} lookout.")
        return (f"I check the path outside the {name} after heavy rain. Mind the edges.",
                f"I stop at the {name} to shake the dirt out of my boots.",
                f"My partner waits for me at the {name}. It knows the walk from here.")
    if name == "CeladonCity_Condominiums_RoofRoom":
        return ("I practice on the roof when the wind is down. In here there's room for only one good step.",)
    return content.FACILITY_RESIDENTS.get(kind, content.FACILITY_RESIDENTS["House"])


def civilian(name, obj, index):
    kind = facility(name)
    graphics = obj["graphics_id"].removeprefix("OBJ_EVENT_GFX_")
    if name in content.ADAPTED_RESIDENTS:
        return content.ADAPTED_RESIDENTS[name][index], {
            "Kanto_LavenderTown_RadioTower_1F": "MAN_4", "SeafoamIslands_B4F": ("MAN_2", "EXPERT_M")[index % 2],
        }.get(name, graphics)
    if name == "PalletTown_ProfessorOaksLab":
        return "I need a partner of my own before I can leave town.", graphics
    if name == "RockTunnel_B1F":
        return "The rock walls echo on this floor. Count the turns to find the stairs again.", "CAMPER"
    if name == "MtMoon_1F" or name == "MtMoon_B2F":
        return content.INDOOR_RESIDENTS[name][index], "MANIAC"
    if name == "Route23" and obj.get("local_id", "").endswith("_BADGE_GUARD"):
        # The blue-uniform Man4 sprite is linked in the Emerald build.
        return content.TOWN_RESIDENTS[name][index], "MAN_4"
    if name in content.TOWN_RESIDENTS:
        lines = content.TOWN_RESIDENTS[name]
        sprites = TOWN_GRAPHICS.get(name, ())
        return lines[index % len(lines)], sprites[index] if index < len(sprites) else graphics
    lines = indoor_lines(name, kind)
    options = ROLE_GRAPHICS.get(kind, NATURAL_SPRITES.get(graphics, (graphics,))) if graphics in NATURAL_SPRITES else (graphics,)
    return lines[index % len(lines)], options[index % len(options)]


def strip_stubs(tree, names):
    common = tree / "data/scripts/horizon_kanto.inc"
    source = common.read_text()
    start = source.index(NEUTRAL + "::\n")
    stop = source.index("HorizonKanto_Nurse::\n", start)
    common.write_text(source[:start] + source[stop:])
    includes = (tree / "data/event_scripts.s").read_text()
    includes = re.sub(r"(?ms)^\.if IS_FRLG\n.*?^\.endif\s*$", "", includes)
    active = set(re.findall(r'\.include "([^"\n]+)"', includes))
    paths = [tree / f"data/maps/{name}/scripts.inc" for name in names
             if f"data/maps/{name}/scripts.inc" in active]
    for path in paths:
        if path.is_file():
            source = path.read_text()
            if LEGACY_TEXT in source:
                path.write_text(source.replace(f'.string "{LEGACY_TEXT}$"', '.string "$"'))
    return [common, *paths, tree / "data/scripts/horizon_m3_pallet.inc",
            *sorted((tree / "data/scripts").glob("horizon_kanto_*.inc"))]


def assert_bindings(maps, paths):
    for room in maps.values():
        for key in ("object_events", "bg_events", "coord_events"):
            for event in room[key]:
                reject_text(room["id"], event.get("script", ""))
    for path in paths:
        if path.is_file():
            body = path.read_text()
            reject_text(path, body if path.name.startswith("horizon_kanto") else " ".join(
                re.findall(r'\.string\s+"([^"\n]+)"', body)))
            if NEUTRAL in body or LEGACY_TEXT in body:
                raise ValueError(f"{path}: retired Kanto binding")


def register_trainer(path, trainer):
    trainer_id, _, name, role, _, portrait, team = trainer
    symbol = f"TRAINER_HORIZON_KANTO_ROUTE_{trainer_id}"
    gender = "Female" if portrait.endswith(" F") or role in ("Lass", "Picnicker", "Beauty", "Hex Maniac") else "Male"
    party = "\n".join(f"\n{species}\nLevel: 5" for species in team)
    append(path, f"=== {symbol} ===\nName: {name}\nClass: {role}\nPic: {portrait}\n"
                 f"Gender: {gender}\nAI: Basic Trainer\n{party}\n")
    return symbol


def install(tree, palette_budget):
    maps = kanto_maps(tree)
    dialogue = Dialogue(tree)
    for aide, states in content.OAK_AIDES.items():
        for state, words in states.items():
            dialogue.message(f"HorizonM104_Aide{aide}{state}", words, "NPC")
    layout = {name.removesuffix("_Frlg"): name for name in maps}
    trainers = {entry[1]: entry for entry in content.TRAINERS}
    pickups = {entry[1]: entry for entry in content.PICKUPS}
    fly_flags = validate_allocations(tree)
    party = tree / "src/data/trainers.party"
    flags = tree / "include/constants/flags.h"
    flag_source = flags.read_text()
    for code, _, _ in content.PICKUPS:
        flag_source = re.sub(rf"\bFLAG_UNUSED_0x{code:X}\b", f"FLAG_ITEM_HORIZON_KANTO_{code:X}", flag_source)
    flags.write_text(flag_source)
    definitions = []
    appended = {}
    cut_trees = read(tree / "m5-kanto-cut-trees.json")
    if len(cut_trees) != 15 or sum(map(len, cut_trees.values())) != 32 or cut_trees.keys() - maps.keys():
        raise ValueError("Unexpected physical Kanto Cut tree inventory")
    result = dict(actors=[], signs=[], trainers=[], pickups=[])
    if (trainers.keys() | pickups.keys()) - layout.keys():
        raise ValueError("An M8.3a content map is missing from the Kanto runtime")
    for short, name in layout.items():
        room = maps[name]
        # A retained prop can still reference an Emerald-incompatible sprite
        # even when its movement and field-action script are already native.
        boulders = [obj for obj in room["object_events"] if obj.get("graphics_id") == "OBJ_EVENT_GFX_PUSHABLE_BOULDER_FRLG"]
        for obj in boulders:
            obj["graphics_id"] = "OBJ_EVENT_GFX_PUSHABLE_BOULDER"
        residents = [obj for obj in room["object_events"] if obj.get("script") == NEUTRAL]
        signs = [obj for obj in room["bg_events"] if obj.get("script") == NEUTRAL]
        if not (boulders or residents or signs or short in trainers or short in pickups or name in cut_trees):
            continue
        floor = Floor(room, NativeLayout.read(tree, room["layout"])) if residents or short in trainers or short in pickups else None
        original_count = len(room["object_events"])
        tag = PREFIX + room["id"].removeprefix("MAP_")
        for index, obj in enumerate(residents):
            lid = room["object_events"].index(obj) + 1
            script = f"{tag}_Resident{lid}"
            guard = short == "Route23" and obj.get("local_id", "").endswith("_BADGE_GUARD")
            if short == "PowerPlant":
                backup, repaired = content.POWER_TECHNICIAN
                before = dialogue.text(script + "_BackupText", backup)
                after = dialogue.message(script + "_Repaired", repaired, "NPC")
                dialogue.scripts.append(f"{script}::\n\tsetvar VAR_0x8004, HORIZON_KANTO_POWER\n"
                                        "\tspecialvar VAR_RESULT, HorizonKanto_GetStoryFlag\n"
                                        f"\tgoto_if_eq VAR_RESULT, TRUE, {after}\n"
                                        f"\tmsgbox {before}, MSGBOX_NPC\n\tend")
                obj["script"] = script
                graphics = "SCIENTIST_1"
            else:
                text, graphics = civilian(short, obj, index)
                obj["script"] = dialogue.message(script, text, "NPC")
            if short not in PROTECTED and not graphics.startswith("HORIZON_"):
                old = obj["graphics_id"]
                obj["graphics_id"] = "OBJ_EVENT_GFX_" + graphics
                if palette_budget(tree, {name: room})[room["id"]] > 14:
                    if guard:
                        raise ValueError("Route 23 guard sprite exceeds the OBJ palette budget")
                    obj["graphics_id"] = old
                if (not guard and lid not in COUNTER_STAFF.get(short, ())
                        and short not in content.ADAPTED_RESIDENTS and short != "PowerPlant"
                        and facility(short) not in ("Gym", "Entrance", "PokemonDayCare", "PokemonCenter_2F")):
                    obj["movement_type"] = "MOVEMENT_TYPE_LOOK_AROUND"
                    floor.movement(obj, index)
            result["actors"].append({**obj, "map": room["id"], "local_id": lid})
        for index, obj in enumerate(signs):
            script = f"{tag}_Sign{index + 1}"
            text = sign_text(short, obj, index)
            if FIRST_PERSON_SIGN.search(text):
                raise ValueError(f"{script}: fixture uses first-person dialogue")
            obj["script"] = dialogue.message(script, text, "SIGN")
            result["signs"].append(dict(map=room["id"], **obj))
        if short == "SaffronCity_Dojo":
            floor = Floor(room, NativeLayout.read(tree, room["layout"]))
            pos, facing, _, elevation = floor.place(anchor=(8, 8))
            script = dialogue.message(tag + "_Instructor", content.INDOOR_RESIDENTS[short][0], "NPC")
            instructor = object_event(*pos, "BLACK_BELT", script)
            instructor.update(elevation=elevation, movement_type="MOVEMENT_TYPE_FACE_" + facing)
            room["object_events"].append(instructor)
            result["actors"].append(dict(map=room["id"], local_id=len(room["object_events"]), **instructor))
        if short in trainers:
            entry = trainers[short]
            trainer_id, _, trainer_name, role, graphics, portrait, team = entry
            pos, facing, approach, elevation = floor.place(trainer=True, water=graphics in SWIMMERS)
            script = f"{tag}_Trainer"
            label = register_trainer(party, entry)
            control = tree / "test/battle/trainer_control.party"
            if control.is_file():
                register_trainer(control, entry)
            definitions.append(f"#define {label} {trainer_id}")
            dialogue.trainer(script, label, content.TRAINER_LINES[trainer_id])
            obj = object_event(*pos, graphics, script)
            obj.update(elevation=elevation, movement_type="MOVEMENT_TYPE_FACE_" + facing,
                       trainer_type="TRAINER_TYPE_NORMAL", trainer_sight_or_berry_tree_id="1")
            room["object_events"].append(obj)
            result["trainers"].append(dict(map=room["id"], local_id=len(room["object_events"]), id=trainer_id,
                                           name=trainer_name, approach=approach, team=team, **obj))
        if short in pickups:
            flag, _, item = pickups[short]
            anchor = floor.width * 2 // 3, floor.height * 2 // 3
            if short == "Route21_South":
                anchor = (12, floor.height - 4)  # Southern beach connects to Cinnabar.
            pos, _, approach, elevation = floor.place(anchor=anchor)
            obj = object_event(*pos, "ITEM_BALL", "Common_EventScript_FindItem")
            obj.update(elevation=elevation, flag=f"FLAG_ITEM_HORIZON_KANTO_{flag:X}",
                       trainer_sight_or_berry_tree_id="ITEM_" + item)
            room["object_events"].append(obj)
            result["pickups"].append(dict(map=room["id"], local_id=len(room["object_events"]),
                                          flag_id=flag, approach=approach, item="ITEM_" + item, **obj))
        # Append after residents, trainers and pickups so the Continue header
        # below covers new trees without renumbering any released local ID.
        for obj in cut_trees.get(name, ()):
            flag = obj["flag"]
            if (not re.fullmatch(r"FLAG_TEMP_1[0-9A-F]", flag)
                    or any(o["flag"] == flag for o in room["object_events"])
                    or any(point(o) == point(obj) for kind in ("object", "bg", "coord", "warp")
                           for o in room[kind + "_events"])):
                raise ValueError(f"{name}: conflicting Cut tree at {point(obj)} with {flag}")
            room["object_events"].append(obj)
        if len(room["object_events"]) != original_count:
            if len(room["object_events"]) > 64:
                raise ValueError(f"{room['id']}: exceeds saved object template count")
            appended[room["id"]] = len(room["object_events"]) - original_count
        write_json(tree / "data/maps" / name / "map.json", room)
    append(tree / "include/horizon_gba_trainer_ids.h", "\n".join(definitions))
    (tree / "include/horizon_m83_kanto_objects.h").write_text("\n".join(
        f"    case {map_id}: return count - {added};" for map_id, added in appended.items()) + "\n")
    script = "data/scripts/horizon_m83_kanto.inc"
    (tree / script).write_text(".ifdef HorizonM5Enabled\n" + "\n\n".join(dialogue.scripts) + "\n.endif\n")
    append(tree / "data/event_scripts.s", f'\t.include "{script}"')
    if "FuchsiaCity_WardensHouse" in layout:
        campaign = tree / "data/scripts/horizon_kanto_campaign.inc"
        # Keep the existing Strength gift and give the Warden a useful repeat line.
        original = "HorizonKanto_Text_StrengthDone::\n\t.string \"Safe travels!$\""
        body = campaign.read_text()
        if body.count(original) != 1:
            raise ValueError("Kanto Strength follow-up dialogue changed in staging")
        # This label lives before the campaign's caller in the assembled script.
        body = body.replace(original, "HorizonKanto_Text_StrengthDone::\n"
                            '\t.string "Try the practice boulder before\\n'
                            'taking Strength out on the trail.\\p'
                            'Give your partner room to push.$"')
        campaign.write_text(body)
    assert_bindings(maps, [*strip_stubs(tree, maps), tree / script])
    result.update(map_count=len(maps), max_line_px=dialogue.max_width, text_labels=sorted(dialogue.texts),
                  fly_flags=fly_flags,
                  sprite_counts=dict(Counter(obj["graphics_id"] for obj in result["actors"])),
                  wanderers=sum("WANDER" in obj["movement_type"] for obj in result["actors"]))
    return result


def validate_allocations(tree):
    trainers = (tree / "include/horizon_gba_trainer_ids.h").read_text()
    used = {int(value) for value in re.findall(r"^#define TRAINER_\w+\s+(\d+)\b", trainers, re.M)}
    ids = {row[0] for row in content.TRAINERS}
    flags = {row[0] for row in content.PICKUPS}
    if len(ids) != len(content.TRAINERS) or any(not 881 <= n <= 1903 for n in ids) or ids & used:
        raise ValueError("Kanto route trainer slot collision")
    if len(flags) != len(content.PICKUPS) or not flags <= set(PICKUP_SLOTS):
        raise ValueError("Kanto pickup flag collision")
    definitions = flag_values(tree)
    for flag in sorted(flags):
        names = definitions[flag]
        if names != [f"FLAG_UNUSED_0x{flag:X}"]:
            raise ValueError(f"Kanto pickup flag {flag:#x} is occupied by {names}")
    check_flag_references(tree, definitions, flags)
    species_source = (tree / "include/constants/species.h").read_text()
    allowed = {species for species, number in re.findall(r"SPECIES_(\w+) = (\d+),", species_source)
               if 1 <= int(number) <= 493}
    for trainer in content.TRAINERS:
        invalid = {name for name in trainer[-1] if name.upper().replace(" ", "_") not in allowed}
        if invalid:
            raise ValueError(f"{trainer[2]}: invalid Kanto roster species {invalid}")
    return {name: flag for flag, names in definitions.items()
            for name in names if name.startswith("FLAG_VISITED_")}


def flag_values(tree):
    """Resolve staged native flag macros, including aliases and offset expressions."""
    header = tree / "include/constants/flags.h"
    source = re.sub(r"/\*.*?\*/|//[^\n]*", "", header.read_text(), flags=re.S)
    # M5 uses the M3 game's pinned native trainer-bank end. The other branch
    # derives a different list of system flags for builds outside Horizon.
    source = re.sub(r"(?m)^#ifdef HORIZON_M3_HUB\n\s*(#define TRAINER_FLAGS_END [^\n]+\n)"
                    r"#else\n#define TRAINER_FLAGS_END [^\n]+\n#endif", r"\1", source)
    macros = re.findall(r"^\s*#\s*define[ \t]+(\w+)[ \t]+([^\n]+)", source, re.M)
    constants = dict(macros)
    # Match Call registration offsets are an enum included by flags.h.
    rematches = header.with_name("rematches.h")
    if rematches.is_file():
        enum_names = re.findall(r"^[ \t]+(REMATCH_\w+)(?:,|[ \t]+//)", rematches.read_text(), re.M)
        constants.update({name: str(i) for i, name in enumerate(enum_names)})
    operations = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mod: operator.mod,
                  ast.Mult: operator.mul, ast.LShift: operator.lshift, ast.RShift: operator.rshift,
                  ast.BitOr: operator.or_, ast.BitAnd: operator.and_, ast.BitXor: operator.xor}

    @lru_cache(maxsize=None)
    def resolve(expression):
        def number(node):
            if isinstance(node, ast.Constant) and type(node.value) is int:
                return node.value
            if isinstance(node, ast.Name):
                return resolve(constants[node.id])
            if isinstance(node, ast.BinOp) and type(node.op) in operations:
                return operations[type(node.op)](number(node.left), number(node.right))
            raise ValueError(f"Unsupported flag expression {expression!r}")

        return number(ast.parse(expression.strip(), mode="eval").body)

    values = defaultdict(list)
    for name, expression in macros:
        try:
            values[resolve(expression)].append(name)
        except (KeyError, SyntaxError, RecursionError, ValueError) as exc:
            raise ValueError(f"{header}: cannot resolve {name} = {expression.strip()}") from exc
    return values


def check_flag_references(tree, definitions, selected):
    # Search all staged script/map sources, including symbolic references to
    # placeholder names. Raw IDs count only in flag operands, since unrelated
    # tables can legitimately reuse the same integers for other purposes.
    placeholders = "|".join(re.escape(definitions[flag][0]) for flag in sorted(selected))
    named = re.compile(rf"\b(?:{placeholders})\b")
    asm = re.compile(r"(?m)^\s*(?:setflag|clearflag|checkflag|(?:vgoto|goto|call)_if_(?:un)?set)[ \t]+([^,\n@]+)")
    native = re.compile(r"\bFlag(?:Set|Clear|Get)\s*\(\s*([^()\n]+)\s*\)")
    map_flags = re.compile(r'"flag"\s*:\s*"?([^",\n}]+)')
    for directory, suffixes in (("data", {".s", ".inc", ".json"}), ("src", {".c", ".h"})):
        for path in (tree / directory).rglob("*"):
            if path.suffix not in suffixes:
                continue
            source = path.read_text()
            if match := named.search(source):
                raise ValueError(f"{path}: Kanto pickup placeholder {match[0]} is already referenced")
            for pattern in (asm, map_flags, native):
                for operand in pattern.findall(source):
                    value = operand.strip().strip("()").strip()
                    if re.fullmatch(r"0[xX][\da-fA-F]+|\d+", value) and int(value, 0) in selected:
                        raise ValueError(f"{path}: Kanto pickup flag {value} is already referenced")
