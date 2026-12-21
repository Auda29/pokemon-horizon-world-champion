"""Install original living-world events on the staged M5 Johto layouts."""

from collections import Counter, defaultdict
from functools import lru_cache
import re
from struct import iter_unpack
from types import SimpleNamespace

from . import johto_m84a_content as content
from .johto_m84b_dialogue import RECEPTION
from .johto_gameplay import TRAINERS as EARLY_TRAINERS
from .johto_hns_m5 import _bfs_walkable, horizon_map_dir_name
from .johto_hns_map import EXPECTED_HORIZON_JOHTO_MAPS
from .kanto_living_m5 import (
    DIRECTIONS, FIRST_PERSON_SIGN, LAND, SWIMMERS, WATER, Dialogue, Floor,
    check_flag_references, distance, flag_values, neighbors, point, read,
)
from .m3 import object_event
from .pilot import append, write_json

PREFIX = "HorizonM84_"
BLOCKED_TEXT = re.compile(
    r"\b(?:welcome to johto|johto services are open|placeholder|TODO|HM\s*\d+|"
    r"teach (?:cut|fly|surf|strength|flash|rock smash|waterfall|whirlpool)|"
    r"S\.S\. Anne|(?:leader|father) Norman|your (?:dad|father)|Giovanni|"
    r"stole (?:his|a) starter|Buena's Password|Voltorb Flip|Pokéathlon)\b", re.I
)
MOTIONS = (
    ("WANDER_AROUND", 1, 1),
    ("WANDER_LEFT_AND_RIGHT", 1, 0),
    ("WANDER_UP_AND_DOWN", 0, 1),
)
# HnS reuses these ordinary furnishings in the pharmacy's customer aisle.
# Their decoration behavior is inert outside a native Secret Base.
JOHTO_LAND = LAND | {0xB5, 0xC3}
LEDGE_BEHAVIORS = {(1, 0): 0x38, (-1, 0): 0x39, (0, -1): 0x3A, (0, 1): 0x3B}
SURF_BEHAVIORS = WATER | {0x13, 0x2A}
# Step-triggered warp behaviors from field_control_avatar.c. Arrival-only
# tiles and directional exits can still be traversed as ordinary floor.
STEP_WARPS = {0x0E, 0x0F, 0x29, 0x60, 0x61, 0x67, 0x68, 0x69, 0x6A, 0x6B, 0x70}
# Direction of the player facing a background event, in native table order.
SIGN_FACING = (None, "UP", "DOWN", "RIGHT", "LEFT")


def validate_text(label, value):
    if match := BLOCKED_TEXT.search(re.sub(r"\\[npl]", " ", value)):
        raise ValueError(f"{label}: Johto canon or placeholder conflict: {match[0]}")


class JohtoDialogue(Dialogue):
    def text(self, label, value, *, scroll=False):
        validate_text(label, value)
        return super().text(label, value, scroll=scroll)


class Terrain:
    """Read collision and behavior from staged data without decoding artwork."""

    def __init__(self, tree):
        self.tree = tree
        self.layouts = {row["id"]: row for row in read(tree / "data/layouts/layouts.json")["layouts"]}
        self.rooms = {}
        for name in EXPECTED_HORIZON_JOHTO_MAPS:
            path = tree / "data/maps" / horizon_map_dir_name(name) / "map.json"
            room = read(path)
            self.rooms[room["id"]] = room
        path = tree / "src/data/tilesets"
        attributes = dict(re.findall(
            r'(gMetatileAttributes_\w+)\s*\[\s*\]\s*=\s*INCBIN_U(?:16|32)\("([^"]+)"\)',
            (path / "metatiles.h").read_text(),
        ))
        self.banks = {
            name: attributes[attribute] for name, attribute in re.findall(
                r'(gTileset_\w+)\s*=\s*\{[^}]*?\.metatileAttributes\s*=\s*(gMetatileAttributes_\w+)',
                (path / "headers.h").read_text(),
            ) if attribute in attributes
        }

    @lru_cache(maxsize=64)
    def behaviors(self, name, frlg):
        return tuple(value & 0xFF for value, in
                     iter_unpack("<I" if frlg else "<H", (self.tree / self.banks[name]).read_bytes()))

    @lru_cache(maxsize=32)
    def grid(self, layout_id):
        layout = self.layouts[layout_id]
        frlg = layout["layout_version"] == "frlg"
        limit = 640 if frlg else 512
        primary = self.behaviors(layout["primary_tileset"], frlg)
        secondary = self.behaviors(layout["secondary_tileset"], frlg)
        blocks = tuple(value for value, in iter_unpack("<H", (self.tree / layout["blockdata_filepath"]).read_bytes()))
        return layout["width"], layout["height"], blocks, primary, secondary, limit

    def floor(self, room):
        grid = self.grid(room["layout"])
        width, height, blocks, primary, secondary, limit = grid

        def metatile(index):
            return SimpleNamespace(behavior=primary[index] if index < limit else secondary[index - limit])

        floor = JohtoFloor(room, SimpleNamespace(width=width, height=height, blocks=blocks, metatile=metatile))
        connections = [(row["direction"], row["offset"], self.grid(self.rooms[row["map"]]["layout"]))
                       for row in room.get("connections") or []]
        objects = {i: event_footprint(event) for i, event in enumerate(room["object_events"], 1)}
        facing = {"NORTH": "UP", "SOUTH": "DOWN", "EAST": "RIGHT", "WEST": "LEFT"}
        signs = {point(event): facing.get(event.get("player_facing_dir", "").rsplit("_", 1)[-1])
                 for event in room["bg_events"]}
        floor.travel = EntranceReach(grid, floor.warps, connections, objects, signs)
        floor.reachable = floor.travel.reachable
        return floor


def footprint(p, rx, ry):
    x, y = p
    return {(x + dx, y + dy) for dx in range(-rx, rx + 1) for dy in range(-ry, ry + 1)}


def event_footprint(event):
    return footprint(point(event), event.get("movement_range_x", 0), event.get("movement_range_y", 0))


def grid_tile(grid, p):
    width, height, blocks, primary, secondary, limit = grid
    x, y = p
    if not (0 <= x < width and 0 <= y < height):
        return None
    block = blocks[y * width + x]
    tile = block & 0x3FF
    return block, primary[tile] if tile < limit else secondary[tile - limit]


def border_entrances(grid, connections):
    width, height = grid[:2]

    def passable(tile):
        return tile is not None and (not tile[0] & 0xC00 or tile[1] in SURF_BEHAVIORS)

    starts = set()
    for direction, offset, target in connections:
        target_w, target_h = target[:2]
        if direction == "down":
            seam = (((x, height - 1), (x - offset, 0)) for x in range(width))
        elif direction == "up":
            seam = (((x, 0), (x - offset, target_h - 1)) for x in range(width))
        elif direction == "left":
            seam = (((0, y), (target_w - 1, y - offset)) for y in range(height))
        elif direction == "right":
            seam = (((width - 1, y), (0, y - offset)) for y in range(height))
        else:
            continue
        starts.update(p for p, q in seam if passable(grid_tile(grid, p)) and passable(grid_tile(target, q)))
    return starts


class EntranceReach:
    """Preserve each entrance's directed routes on a map with object footprints."""

    def __init__(self, grid, warps, connections, objects, signs):
        self.grid = grid
        self.warps = warps
        self.terminal_warps = {p for p in warps if (tile := grid_tile(grid, p)) is not None
                               and (tile[0] & 0xC00 or tile[1] in STEP_WARPS)}
        self.entrances = warps | border_entrances(grid, connections)
        self.blocked = set().union(*objects.values())
        self.targets = {("entrance", p): {p} for p in self.entrances}
        for lid, cells in objects.items():
            approaches = set()
            for x, y in cells:
                for dx, dy in DIRECTIONS.values():
                    adjacent = (x + dx, y + dy)
                    approaches.add(adjacent)
                    tile = grid_tile(grid, adjacent)
                    if tile is not None and tile[1] == 0x80:
                        approaches.add((x + 2 * dx, y + 2 * dy))
            self.targets["object", lid] = approaches - self.blocked - warps
        for (x, y), facing in signs.items():
            directions = DIRECTIONS.values() if facing is None else (DIRECTIONS[facing],)
            self.targets["bg_event", (x, y)] = {(x - dx, y - dy) for dx, dy in directions} - warps

        self.reachable = set()
        self.baseline = {}
        for source in sorted(self.entrances):
            reached = self.walk(source, self.blocked)
            self.reachable.update(reached)
            self.baseline[source] = [target for target, approaches in self.targets.items()
                                     if reached & approaches]

    def walk(self, source, blocked):
        if source in blocked:
            return set()
        width, height, blocks, primary, secondary, limit = self.grid
        return _bfs_walkable(
            blocks, width, height, (source,), blocked=blocked, warp_coords=self.warps,
            allow_surf_behs=SURF_BEHAVIORS, pri_behs=primary, sec_behs=secondary,
            is_frlg=limit == 640, ice_beh=0x20, ledge_behs=LEDGE_BEHAVIORS,
            terminal_warp_coords=self.terminal_warps,
        )

    def compare(self, cells):
        if not cells:
            return self.reachable, None
        blocked = self.blocked | cells
        reachable = set()
        for source, targets in self.baseline.items():
            reached = self.walk(source, blocked)
            for target in targets:
                if not reached & self.targets[target]:
                    return None, (source, target)
            reachable.update(reached)
        return reachable, None


class JohtoFloor(Floor):
    def __init__(self, room, layout):
        super().__init__(room, layout)
        self.blocks = layout.blocks
        self._metatile = layout.metatile
        self.land.update(p for p in self.elevation if self.behavior(p) in JOHTO_LAND)
        # Reserve all existing movement and interaction space, including counters
        # (two steps from the actor), connection boundaries and warp approaches.
        for event in room["object_events"]:
            p = point(event)
            cells = event_footprint(event)
            self.occupied.update(cells)
            self.reserved.update(q for cell in cells for q in neighbors(cell) | {cell})
            for dx, dy in DIRECTIONS.values():
                counter = p[0] + dx, p[1] + dy
                if self.inside(counter) and self.behavior(counter) == 0x80:
                    self.reserved.add((counter[0] + dx, counter[1] + dy))
        self.unsafe = self.fixed | self.occupied
        self.travel = None
        self.reachable = self.land | self.water
        # Neutral movement cannot enter grass, ice, stairs, water or any
        # adjacent connection boundary. Placement itself may use dry grass.
        self.walk = {p for p in self.land if self.behavior(p) in (0, 0xA, 0x21)}

    def block(self, p):
        x, y = p
        return self.blocks[y * self.width + x]

    def behavior(self, p):
        return self._metatile(self.block(p) & 0x3FF).behavior

    def add_sign(self, p, tile):
        if self.block(p) & 0x3FF != tile or not self.block(p) & 0xC00 or p in self.unsafe:
            raise ValueError(f"{self.room['id']}: sign fixture changed at {p}")
        # Boards and wall plaques read from below when possible.
        x, y = p
        approaches = ((x, y + 1), (x + 1, y), (x - 1, y), (x, y - 1))
        for q in approaches:
            if q in self.land & self.reachable and q not in self.occupied | self.warps:
                self.reserved.update({p, q} | neighbors(p))
                return q
        raise ValueError(f"{self.room['id']}: no approach to sign at {p}")

    def can_bypass(self, p, cells, surface):
        # The entire movement range may be occupied. Prove a joined perimeter
        # with all previously placed objects and their movement ranges present.
        nearby = footprint(p, 3, 3)
        available = (surface & nearby) - cells - self.unsafe
        # A door counts as a destination even if its metatile is solid. It
        # cannot serve as a shortcut between two standing tiles.
        doors = (self.warps & nearby) - cells - self.occupied
        rim = {q for cell in cells for q in neighbors(cell) & (available | doors)
               if self.elevation[cell] == 0 or self.block(q) >> 12 in (0, self.elevation[cell])}
        standing = rim - doors
        if not standing:
            return False
        seen = set()
        queue = [next(iter(standing))]
        while queue:
            tile = queue.pop()
            if tile not in seen:
                seen.add(tile)
                if tile in doors:
                    continue
                queue.extend(q for q in neighbors(tile) & (available - seen) if self.linked(tile, q))
                queue.extend(q for q in neighbors(tile) & (doors - seen)
                             if self.elevation[tile] == 0 or self.block(q) >> 12 in (0, self.elevation[tile]))
        return rim <= seen

    def reach_with(self, cells):
        reachable = self.reachable - cells
        if self.travel is None:
            return reachable
        after, loss = self.travel.compare((self.occupied - self.travel.blocked) | cells)
        # Also preserve routes through terrain that objects cannot occupy,
        # such as ledges, bridge joins and the stone stairs in Slowpoke Well.
        return after if loss is None and reachable <= after else None

    def place_event(self, anchor, *, trainer=False, water=False, move=False):
        surface = self.water if water else self.land
        candidate = sorted(surface - self.reserved, key=lambda p: (distance(p, anchor), p[1], p[0]))
        for p in candidate:
            if not self.inside(p) or not self.can_bypass(p, {p}, surface):
                continue
            reached = self.reach_with({p})
            if reached is None:
                continue
            for facing, (dx, dy) in DIRECTIONS.items():
                q = p[0] + dx, p[1] + dy
                if (q not in surface or q not in reached or q in self.unsafe or not self.inside(q)
                        or not self.linked(p, q) or (trainer and not self.can_bypass(q, {p, q}, surface))):
                    continue
                motion, rx, ry = ("FACE_" + facing if trainer or not move else "LOOK_AROUND"), 0, 0
                cells = {p}
                if move and p in self.walk:
                    for name, range_x, range_y in MOTIONS:
                        area = footprint(p, range_x, range_y)
                        if (area <= self.walk and not area & self.reserved
                                and all(self.inside(a) and self.elevation[a] == self.elevation[p] for a in area)
                                and self.can_bypass(p, area, self.land)):
                            after = self.reach_with(area)
                            if after is not None:
                                cells = area
                                reached = after
                                motion, rx, ry = name, range_x, range_y
                                break
                self.reserved.update(r for cell in cells for r in neighbors(cell) | {cell})
                self.unsafe.update(cells)
                self.occupied.update(cells)
                self.reachable = reached
                return p, q, self.elevation[p], motion, rx, ry
        raise ValueError(f"{self.room['id']}: no safe {'water' if water else 'land'} placement near {anchor}")


def flag_name(flag):
    return f"FLAG_ITEM_HORIZON_JOHTO_{flag:X}"


def trainer_name(trainer_id):
    return f"TRAINER_HORIZON_JOHTO_ROUTE_{trainer_id}"


def allocation(tree):
    flags = flag_values(tree)
    selected = {flag for flag, *_ in content.PICKUPS}
    if len(selected) != len(content.PICKUPS):
        raise ValueError("Duplicate Johto pickup flag")
    for flag in sorted(selected):
        if flags[flag] != [f"FLAG_UNUSED_0x{flag:X}"]:
            raise ValueError(f"Johto pickup flag {flag:#x} is occupied by {flags[flag]}")
    check_flag_references(tree, flags, selected)

    trainers = tree / "include/horizon_gba_trainer_ids.h"
    definitions = dict((name, int(value)) for name, value in
                       re.findall(r"^#define (TRAINER_\w+)\s+(\d+)\b", trainers.read_text(), re.M))
    native = (tree / "include/constants/opponents.h").read_text()
    used = set(re.findall(r"^#define TRAINER_\w+\s+(\d+)\b", native, re.M))
    first = definitions["TRAINER_HORIZON_JOHTO_M5_FIRST"]
    last = definitions["TRAINER_HORIZON_JOHTO_M5_LAST"]
    slot = definitions["TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST"]
    ids = {tid for tid, *_ in content.TRAINERS}
    if (ids != set(range(first, last + 1)) or len(ids) != len(content.TRAINERS)
            or ids & {int(s) for s in used}
            or first != definitions["TRAINER_HORIZON_WORLD_LAST"] + 1
            or not 880 < slot <= slot + last - first < 1024):
        raise ValueError("Johto trainer ID or HZSV slot collision")
    species_header = (tree / "include/constants/species.h").read_text()
    allowed = {name for name, value in re.findall(r"SPECIES_(\w+) = (\d+),", species_header) if 1 <= int(value) <= 493}
    for _, _, name, _, _, _, team in content.TRAINERS:
        if not 1 <= len(team) <= 6 or any(re.sub(r"[^A-Z0-9_]", "", mon.upper().replace(" ", "_")) not in allowed
                                         for mon in team):
            raise ValueError(f"{name}: trainer party must contain Gen 1–4 Pokémon")
    items = (tree / "include/constants/items.h").read_text()
    for _, _, item, *_ in content.PICKUPS:
        if not re.search(rf"\bITEM_{item}\b", items):
            raise ValueError(f"Unknown Johto pickup item {item}")

    flag_path = tree / "include/constants/flags.h"
    source = flag_path.read_text()
    for flag in sorted(selected):
        source = re.sub(rf"\bFLAG_UNUSED_0x{flag:X}\b", flag_name(flag), source)
    flag_path.write_text(source)
    return dict((name, value) for value, names in flags.items() for name in names
                if name.startswith(("FLAG_VISITED_", "FLAG_LANDMARK_", "FLAG_WORLD_MAP_")) and value != 0), first, slot


def linked_pickup_owners(tree, pickups):
    """Count assignments across the staged map groups, resolving numeric aliases."""
    path = tree / "data/maps"
    groups = read(path / "map_groups.json")
    flag_ids = {name: flag for flag, names in flag_values(tree).items() for name in names}
    selected = {row["flag_id"] for row in pickups}
    owners = defaultdict(list)
    for group in groups["group_order"]:
        for name in groups[group]:
            room = read(path / name / "map.json")
            events = room.get("object_events", []) + [
                event for event in room.get("bg_events", []) if event["type"] == "hidden_item"
            ]
            for event in events:
                operand = str(event.get("flag", 0))
                number = int(operand, 0) if operand[:1].isdigit() else flag_ids[operand]
                if number in selected:
                    owners[number].append((room["id"], event.get("script", "hidden item"), point(event)))
    for row in pickups:
        wanted = [(row["map"], "Common_EventScript_FindItem", point(row))]
        if owners[row["flag_id"]] != wanted:
            raise ValueError(f"Duplicate or missing Johto pickup flag {row['flag_id']:#x}: {owners[row['flag_id']]}")


def add_object(room, placement, graphics, script, **fields):
    p, approach, elevation, motion, rx, ry = placement
    event = object_event(*p, graphics, script)
    event.update(elevation=elevation, movement_type="MOVEMENT_TYPE_" + motion,
                 movement_range_x=rx, movement_range_y=ry, **fields)
    room["object_events"].append(event)
    return dict(map=room["id"], approach=approach, local_id=len(room["object_events"]), **event)


def register_trainer(dialogue, script, row):
    trainer_id, _, name, role, _, _, team = row
    graphics, cls, portrait, gender = content.ROLES[role]
    symbol = trainer_name(trainer_id)
    dialogue.trainer(script, symbol, content.TRAINER_LINES[trainer_id])
    party = "\n".join(f"\n{mon}\nLevel: 5" for mon in team)
    return graphics, f"=== {symbol} ===\nName: {name}\nClass: {cls}\nPic: {portrait}\n" \
                     f"Gender: {gender}\nAI: Basic Trainer\n{party}\n"


def install(tree, palette_budget):
    terrain = Terrain(tree)
    dialogue = JohtoDialogue(tree)
    # Reuse the six existing object scripts and their original opponent IDs.
    for tid, (key, *_) in enumerate(EARLY_TRAINERS, 855):
        if tid in content.TRAINER_LINES:
            dialogue.trainer("HorizonM2b_" + key, "TRAINER_" + key, content.TRAINER_LINES[tid])
    fly_flags, trainer_first, slot_first = allocation(tree)
    trainers, pickups = defaultdict(list), defaultdict(list)
    for row in content.TRAINERS:
        trainers[row[1]].append(row)
    for row in content.PICKUPS:
        pickups[row[1]].append(row)
    room_names = EXPECTED_HORIZON_JOHTO_MAPS
    if (content.SIGNS.keys() | content.RESIDENTS.keys() | trainers.keys() | pickups.keys()) - set(room_names):
        raise ValueError("M8.4a content names an unlinked Johto map")
    maps, appended = {}, {}
    parties = []
    result = dict(actors=[], signs=[], trainers=[], pickups=[], unchanged={})
    for name in room_names:
        directory = horizon_map_dir_name(name)
        path = tree / "data/maps" / directory / "map.json"
        room = maps[directory] = read(path)
        original = len(room["object_events"])
        residents = list(content.RESIDENTS.get(name, ()))
        town, _, kind = name.partition("_")
        if town in content.CENTERS and kind in ("PokemonCenter_1F", "PokemonCenter_2F"):
            level = int(kind[-2]) - 1
            residents.append((("POKEFAN_F", "MAN_4")[level], 6, 8, content.CENTERS[town][level]))
        if town in content.MARTS and kind == "Mart":
            residents.append(("CAMPER", 7, 8, content.MARTS[town]))

        tag = PREFIX + room["id"].removeprefix("MAP_")
        edited = False
        for lid, actor in enumerate(room["object_events"], 1):
            script = actor.get("script", "")
            if not script.startswith("HorizonM2b_"):
                continue
            if script == "HorizonM2b_LinkClosed":
                desk = (4, 8, 12).index(actor["x"])
                actor["script"] = dialogue.message(f"{tag}_Desk{lid}", RECEPTION[town][desk], "NPC")
                edited = True
                continue
            text = content.LEGACY_RESIDENTS.get((name, script.removeprefix("HorizonM2b_")))
            if text:
                label = f"{tag}_Resident{lid}"
                if name == "CherrygroveCity" and script == "HorizonM2b_GuideGent":
                    dialogue.text(label + "_Text", text)
                    dialogue.scripts.append(f"{label}::\n\tgoto HorizonM8_GuideGent")
                    actor["script"] = label
                else:
                    actor["script"] = dialogue.message(label, text, "NPC")
                result["actors"].append(dict(map=room["id"], local_id=lid, **actor))
                edited = True

        signs = content.SIGNS.get(name, ())
        if signs or residents or trainers[name] or pickups[name]:
            floor = terrain.floor(room)
            for x, y, tile, text in signs:
                approach = floor.add_sign((x, y), tile)
                if FIRST_PERSON_SIGN.search(text):
                    raise ValueError(f"{tag}: fixture uses first-person dialogue")
                event = dict(type="sign", x=x, y=y, elevation=0, player_facing_dir="BG_EVENT_PLAYER_FACING_ANY",
                             script=dialogue.message(f"{tag}_Sign{len(room['bg_events']) + 1}", text, "SIGN"))
                room["bg_events"].append(event)
                result["signs"].append(dict(map=room["id"], metatile=tile, approach=approach, **event))
            for graphics, x, y, text in residents:
                # Keep the entire footprint clear of the foreground roofs and gate lantern.
                fixed = (name, x, y) in {("GoldenrodCity", 46, 39), ("GoldenrodCity", 18, 35),
                                         ("EcruteakCity", 37, 24)}
                move = not fixed and kind != "PokemonCenter_2F" and not name.startswith("RadioTower")
                placement = floor.place_event((x, y), move=move)
                script = dialogue.message(f"{tag}_Resident{len(room['object_events']) + 1}", text, "NPC")
                result["actors"].append(add_object(room, placement, graphics, script))
            for row in trainers[name]:
                trainer_id, _, trainer, role, x, y, team = row
                script = f"{tag}_Trainer{trainer_id}"
                graphics, party = register_trainer(dialogue, script, row)
                parties.append(party)
                placement = floor.place_event((x, y), trainer=True, water=graphics in SWIMMERS)
                event = add_object(room, placement, graphics, script, trainer_type="TRAINER_TYPE_NORMAL",
                                   trainer_sight_or_berry_tree_id="1")
                result["trainers"].append(dict(id=trainer_id, slot=slot_first + trainer_id - trainer_first,
                                               name=trainer, team=team, **event))
            for flag, _, item, x, y in pickups[name]:
                placement = floor.place_event((x, y))
                event = add_object(room, placement, "ITEM_BALL", "Common_EventScript_FindItem", flag=flag_name(flag),
                                   trainer_sight_or_berry_tree_id="ITEM_" + item)
                result["pickups"].append(dict(flag_id=flag, item="ITEM_" + item, **event))
            edited = True

        if len(room["object_events"]) > original:
            if len(room["object_events"]) > 64 or any(obj["script"] == "HorizonWorld_Envoy"
                                                       for obj in room["object_events"][:original]):
                raise ValueError(f"{room['id']}: appended events exceed templates or overlap an Envoy map")
            appended[room["id"]] = original
        if edited:
            write_json(path, room)
        else:
            result["unchanged"][room["id"]] = ("campaign/reserved" if name in content.CAMPAIGN_ONLY
                                                or "_Gym" in name else "retained")
    linked_pickup_owners(tree, result["pickups"])
    palettes = palette_budget(tree, maps)
    if max(palettes.values()) > 14:
        raise ValueError(f"Johto exceeds 14 simultaneous OBJ palettes: {palettes}")
    definitions = [f"#define {trainer_name(tid)} {tid}" for tid, *_ in content.TRAINERS]
    path = tree / "include/horizon_gba_trainer_ids.h"
    append(path, "#ifdef HORIZON_M5_WORLD\n" + "\n".join(definitions) + "\n#endif")
    for path in (tree / "src/data/trainers.party", tree / "test/battle/trainer_control.party"):
        if path.is_file():
            append(path, "\n\n".join(parties))
    (tree / "include/horizon_m84_johto_objects.h").write_text("\n".join(
        f"    case {map_id}: return {count};" for map_id, count in appended.items()) + "\n")
    script = "data/scripts/horizon_m84_johto.inc"
    (tree / script).write_text(".ifdef HorizonM5Enabled\n" + "\n\n".join(dialogue.scripts) + "\n.endif\n")
    append(tree / "data/event_scripts.s", f'\t.include "{script}"')
    result.update(map_count=len(maps), obj_palettes=palettes, max_line_px=dialogue.max_width, appended=appended,
                  text_labels=sorted(dialogue.texts), fly_flags=fly_flags,
                  sprite_counts=dict(Counter(row["graphics_id"] for row in result["actors"])),
                  wanderers=sum("WANDER" in row["movement_type"] for row in result["actors"]))
    return result
