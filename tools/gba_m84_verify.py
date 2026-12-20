#!/usr/bin/env python3
"""Verify M8.4a using the linked ROM, live controls and separate mGBA processes."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba.donor_placement_m5 import extent
from ds_to_gba.johto_parity_m5 import STOPPERS, slot
from ds_to_gba.johto_living_m5 import EntranceReach, JOHTO_LAND, SIGN_FACING, footprint, validate_text
from ds_to_gba.kanto_living_m5 import FIRST_PERSON_SIGN, SWIMMERS, WATER, neighbors
from gba_m3_verify import A, JOHTO, PROFESSORS, RIGHT, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m5_verify import (
    EXTRA, ROM_NAME, add, dialogue_bytes, dialogue_lines, live_object, open_game, release, require, train,
)
from gba_m56_playtest import _set_hzsv_badges, _set_hzsv_field_actions, load_rom_grid, parse_all_elf_map_symbols
from gba_m9_verify import event_flag
from gba_m83_verify import before_items, DIRECTIONS, GLYPHS, MOVEMENT, ROM_START, behavior_at, continue_overlap_save, map_events, position_for, unpack
from gba_m8_verify import (
    LEGACY_SHA, SYMBOLS, OpeningGame, capture_field_dialogue, capture_pages, cross_into, descend, enter,
    face_resident, face_target, leave_house, no_fade, object_gfx, opening, picture, starter_and_city,
    verify_bedroom,
)
from gba_save_restart_test import Game, elf_symbols


OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m8_4a"
ROUTE = "MAP_JOHTO_ROUTE29"
NEW_BARK = "MAP_JOHTO_NEW_BARK_TOWN"
CHERRYGROVE = "MAP_JOHTO_CHERRYGROVE_CITY"
ROUTE30 = "MAP_JOHTO_ROUTE30"
ROUTE31 = "MAP_JOHTO_ROUTE31"
VIOLET = "MAP_JOHTO_VIOLET_CITY"
LIGHTHOUSE_4F = "MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F"
WARP_APPROACHES = {
    VIOLET: ((30, 24), (30, 13), (30, 18)),
    LIGHTHOUSE_4F: ((8, 9), (9, 11), (8, 10)),
}
HIDDEN_ITEM_FLAGS_START = 0x1F4  # Native BG_EVENT_HIDDEN_ITEM table encoding.
SHOPS = (
    (VIOLET, (39, 36), UP, "VIOLET_CITY_SCHOOL", "violet-school"),
    ("MAP_JOHTO_ROUTE34", (31, 30), RIGHT, "ROUTE34_DAY_CARE", "route34-day-care"),
    ("MAP_JOHTO_GOLDENROD_CITY", (39, 36), UP, "GOLDENROD_CITY_MART", "goldenrod-department-store"),
    ("MAP_JOHTO_GOLDENROD_CITY", (16, 22), UP, "RADIO_TOWER_1F", "goldenrod-radio-lobby"),
    ("MAP_JOHTO_CIANWOOD_CITY", (23, 51), UP, "CIANWOOD_CITY_MART", "cianwood-pharmacy"),
)
TOWN_STOPS = (
    ("AZALEA_TOWN", "azalea", (28, 16)),
    ("GOLDENROD_CITY", "goldenrod", (38, 35)),
    ("ECRUTEAK_CITY", "ecruteak", (38, 43)),
    ("OLIVINE_CITY", "olivine", (28, 49)),
    ("CIANWOOD_CITY", "cianwood", (29, 48)),
    ("MAHOGANY_TOWN", "mahogany", (17, 15)),
    ("BLACKTHORN_CITY", "blackthorn", (28, 49)),
)


def linked_pickup_counts(rom, elf, ids):
    """Count every map header and decode both visible and hidden item flags."""
    all_maps = parse_all_elf_map_symbols(elf)
    from gba_m56_playtest import _elf_symbols
    group_count = len({addr for name, addr, _, section in _elf_symbols(elf)
                       if section and name.startswith("gMapGroup_")})
    linked = {}
    for packed in sorted(set(all_maps.values())):
        group, number = divmod(packed, 256)
        if group >= group_count:
            continue
        gp, = unpack(rom, "<I", ids["gMapGroups"] + group * 4)
        header, = unpack(rom, "<I", gp + number * 4)
        if header:
            linked[packed] = header
    from gba_m5_verify import linked_roster_totals
    expected, _ = linked_roster_totals(all_maps, elf)
    appended = {packed for packed in linked if 0x4E18 <= packed < 0x4F00}
    sinnoh = {packed for packed in linked if packed >> 8 == 0x54}
    # linked_roster_totals checks each named suffix. Later releases append
    # rooms in Johto, Sinnoh and Kanto, so the total no longer predicts a region.
    slots = set(all_maps.values())
    require(sinnoh == {n for n in slots if n >> 8 == 0x54}
            == set(range(0x5400, 0x5400 + len(sinnoh))), "Sinnoh suffix moved")
    require(appended == {n for n in slots if 0x4E18 <= n < 0x4F00}
            == set(range(0x4E18, 0x4E18 + len(appended))),
            "Johto expansion must be a complete append-only map suffix")
    require(len(linked) == expected, f"Expected {expected} linked map headers, found {len(linked)}")
    flags = Counter()
    for header in linked.values():
        events, = unpack(rom, "<I", header + 4)
        no, _, _, nb, op, _, _, bp = unpack(rom, "<BBBBIIII", events)
        for i in range(no):
            flag, = unpack(rom, "<H", op + i * 24 + 20)
            flags[flag] += 1
        for i in range(nb):
            kind, value = unpack(rom, "<B2xI", bp + i * 12 + 5)
            if kind == 7:  # BG_EVENT_HIDDEN_ITEM
                flags[HIDDEN_ITEM_FLAGS_START + (value >> 11 & 0x1FFF)] += 1
    return flags, len(linked)


MOTIONS = {v: k for k, v in MOVEMENT.items()}


def object_cells(row):
    # Stationary trainers frequently have nonzero range bytes in HnS.
    if row[2:4] == (-128, -128):
        return set()
    return extent(dict(x=row[2], y=row[3], movement_type=MOTIONS.get(row[5], "NONE"),
                       movement_range_x=row[6] & 15, movement_range_y=row[6] >> 4))


def linked_reach(rom, groups, packed, grid, objects, baseline_count, new_signs):
    group, number = divmod(packed, 256)
    ptr, = unpack(rom, "<I", groups + group * 4)
    header, = unpack(rom, "<I", ptr + number * 4)
    events, _, connections = unpack(rom, "<III", header + 4)
    directions = {1: "down", 2: "up", 3: "left", 4: "right"}
    borders = []
    if connections:
        count, table = unpack(rom, "<iI", connections)
        for i in range(count):
            direction, offset, target_group, target_number = unpack(rom, "<B3xiBB", table + 12 * i)
            if direction in directions:
                target = load_rom_grid(rom, groups, 256 * target_group + target_number)
                borders.append((directions[direction], offset, target[:6]))
    _, _, _, count, _, _, _, table = unpack(rom, "<BBBBIIII", events)
    signs = {}
    for i in range(count):
        x, y, kind, value = unpack(rom, "<hhxB2xI", table + 12 * i)
        if kind != 7 and ((x, y), value) not in new_signs:
            signs[(x, y)] = SIGN_FACING[kind] if kind < len(SIGN_FACING) else None
    footprints = {row[0]: object_cells(row) for row in objects if row[2:4] != (-128, -128)}
    reach = EntranceReach(grid[:6], grid[7], borders, {i: p for i, p in footprints.items() if i <= baseline_count},
                          signs)
    added = set().union(*(p for i, p in footprints.items() if i > baseline_count))
    return reach, added


def audit_text(rom, ids, living):
    widths_at = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    widths = rom[widths_at:widths_at + 256]
    signs = {entry["script"] + "_Text" for entry in living["signs"]}
    maximum = 0
    for label in living["text_labels"]:
        start = ids[label] - ROM_START
        text, eos, _ = rom[start:start + 512].partition(b"\xff")
        rows = dialogue_lines(text)
        require(eos and all(row and all(c in GLYPHS for c in row) for row in rows), f"Invalid linked text {label}")
        value = " ".join("".join(GLYPHS[c] for c in row) for row in rows)
        validate_text(label, value)
        if label in signs:
            require(not FIRST_PERSON_SIGN.search(value), f"First-person fixture text in {label}")
        maximum = max(maximum, *(sum(widths[c] for c in row) for row in rows))
    require(maximum == living["max_line_px"] <= 208, f"Linked Johto text width {maximum}px")
    return maximum


def palette_updates(world):
    """Last writer per room, in the same order as world_championship_m5."""
    budgets = {}
    for phase in ("m161", "m163", "m164", "m165", "m166", "m186"):
        budgets.update(world.get(phase, {}).get("palettes", {}))
    return budgets


def audit_palettes(rom, ids, palettes, events):
    variable_gfx = ids["OBJ_EVENT_GFX_HORIZON_CYNTHIA"] + 2
    for name, (objects, _, _) in events.items():
        tags = set()
        for _, gfx, *_ in objects:
            if gfx & 0x4000 or variable_gfx <= gfx < variable_gfx + 16:
                tags.add(gfx)
                continue
            info, = unpack(rom, "<I", ids["gObjectEventGraphicsInfoPointers"] + gfx * 4)
            require(info != 0, f"{name}: unlinked object graphics {gfx:#x}")
            palette, = unpack(rom, "<H", info + 2)
            if palette not in (0xFFFF, 0x11FF):
                tags.add(palette)
        require(len(tags) + 6 == palettes[name] <= 14, f"{name}: linked palette budget differs from staging")


def audit_rom(rom, elf, ids, living, checks, extras=(), *, m92=None, fixtures=(), fields=None, parity=None, world=None):
    if m92 is None:
        m92 = parse_all_elf_map_symbols(elf).get("MAP_JOHTO_DARK_CAVE_NORTH_SIDE") == 0x4E18
    palettes = living["obj_palettes"]
    require(len(palettes) == living["map_count"] == 151, "Missing linked Johto maps")
    for placeholder in ("Welcome to JOHTO!", "JOHTO services are open."):
        require(dialogue_bytes(placeholder) not in rom, f"Found placeholder text: {placeholder}")
    maximum = audit_text(rom, ids, living)
    add(checks, "All M8.4a linked dialogue passes the Johto canon and native font width audits",
        labels=len(living["text_labels"]), max_line_px=maximum, maps=len(palettes))

    events = {name: map_events(rom, ids, name) for name in palettes}
    audit_palettes(rom, ids, palettes, events)
    add(checks, "All 151 linked Johto maps fit the simultaneous OBJ palette cap", maximum=max(palettes.values()))

    if world and "johto_items" in world:
        # The frozen M8.4 entrance matrix predates ground items. Verify every
        # changed slot before restoring the historical table for this pass.
        events = {name: (before_items(world, name, objects, ids), warps, signs)
                  for name, (objects, warps, signs) in events.items()}
    objects = living["actors"] + living["trainers"] + living["pickups"] + living.get("story_actors", [])
    objects = [o for o in objects if o["map"] in palettes]
    grids = {name: load_rom_grid(rom, ids["gMapGroups"], ids[name]) for name in palettes}
    for entry in objects:
        name = entry["map"]
        lid, gfx, x, y, elev, motion, radius, kind, value, script, flag = events[name][0][entry["local_id"] - 1]
        point = (entry["x"], entry["y"])
        rx, ry = entry["movement_range_x"], entry["movement_range_y"]
        require((lid, gfx, (x, y), elev, motion, radius, script) ==
                (entry["local_id"], ids[entry["graphics_id"]], point, entry["elevation"],
                 MOVEMENT[entry["movement_type"]], ry << 4 | rx, ids[entry["script"]]),
                f"{name}: linked object differs from staging: {entry}")
        if "identity" in entry:
            grid = grids[name]
            require(not (grid[2][grid[0]*y+x] & 0xC00) or (name, point) in STOPPERS, entry["identity"])
            require(not flag and kind == (entry["trainer_type"] == "TRAINER_TYPE_NORMAL")
                    and value == int(entry["trainer_sight_or_berry_tree_id"]) and point not in grid[7] | grid[8],
                    entry["identity"])
        elif "approach" in entry:
            grid = grids[name]
            area = footprint(point, rx, ry)
            approach = tuple(entry["approach"])
            surface = WATER if entry["graphics_id"].removeprefix("OBJ_EVENT_GFX_") in SWIMMERS else JOHTO_LAND
            require(all(behavior_at(grid, p) in surface for p in area | {approach}),
                    f"{name}: object or approach is off its proper surface or on ice")
            safe = grid[7] | grid[8]  # Warps and coord events, including staged approach triggers.
            require(not safe & ({approach} | area | {q for p in area for q in neighbors(p)}),
                    f"{name}: {point} obstructs a warp or scripted approach")
            require(lid > living["appended"][name], f"{name}: new template falls inside the legacy save range")
        if "id" in entry:
            _, opponent = unpack(rom, "<B2xH", script)
            require(opponent == entry["id"] and entry["slot"] == slot(opponent),
                    f"{name}: trainer script or save slot mismatch")
        if "item" in entry:
            require(kind == 0 and value == ids[entry["item"]] and flag == entry["flag_id"], f"{name}: wrong pickup")
    for entry in extras:
        name = entry["map"]
        lid, gfx, x, y, _, _, _, _, _, script, _ = events[name][0][entry["local_id"] - 1]
        point = tuple(entry["position"])
        expected_gfx = (0x4000 | ids["SPECIES_" + entry["species"]]
                        if entry["graphics_id"].startswith("OBJ_EVENT_GFX_SPECIES(")
                        else ids[entry["graphics_id"]])
        require((lid, gfx, (x, y), script) == (entry["local_id"], expected_gfx, point, ids[entry["script"]]),
                f"{name}: linked appended encounter differs from staging: {entry}")
        grid = grids[name]
        if entry["script"] == "EventScript_Whirlpool":
            require(behavior_at(grid, point) == 0x15 and entry["elevation"] == 1,
                    f"{name}: Whirlpool {point} is not on native ocean water")
        else:
            require(behavior_at(grid, point) in JOHTO_LAND, f"{name}: encounter {point} is off land")
        safe = grid[7] | grid[8]
        require(not safe & ({point} | set(neighbors(point))), f"{name}: encounter {point} obstructs a warp or trigger")
        require(lid > living["appended"][name], f"{name}: encounter falls inside the legacy save range")
    for entry in living["signs"]:
        name = entry["map"]
        x, y = point = entry["x"], entry["y"]
        grid = grids[name]
        block = grid[2][y * grid[0] + x]
        require(block & 0x3FF == entry["metatile"] and block & 0xC00
                and events[name][2][point] == ids[entry["script"]]
                and behavior_at(grid, tuple(entry["approach"])) in JOHTO_LAND,
                f"{name}: sign isn't readable on its staged fixture at {point}")
    new_signs = defaultdict(set)
    for row in living["signs"]:
        new_signs[row["map"]].add(((row["x"], row["y"]), ids[row["script"]]))
    # Validate later BG additions separately before comparing the frozen
    # per-entrance census. Their speaking positions are audited by M10.2.
    for row in fixtures:
        xy = row["x"], row["y"]
        address = ids[row["script"]]
        require(events[row["map"]][2].get(xy) == address, f"Missing Johto fixture {row}")
        new_signs[row["map"]].add((xy, address))
    prefixes = parity["prefixes"]
    require(living["appended"].items() <= prefixes.items(), "Changed M8.4 append boundary")
    appended = defaultdict(set)
    for row in [*objects, *extras]:
        if "approach" in row or "position" in row:
            appended[row["map"]].add(row["local_id"])
    for room, lid in parity["retired"]:
        if room in palettes:
            hole = events[room][0][lid-1]
            require(hole[2:4] == (-128, -128) and hole[7:] == (0, 0, 0, 0), room)
            appended[room].add(lid)
    reachable, patrol_approaches = {}, {}
    directed_pairs = interactions = entrances = 0
    trail = "HorizonM92_Trail_Route28_Link"
    has_trail = trail.encode() + b"\0" in elf
    approach_checks = []
    for name in palettes:
        linked_objects = events[name][0]
        if fields and name in fields:
            # Compare the original entrance census with the new field
            # obstacles cleared. Check the linked suffix before excluding it.
            prefix = fields[name]["prefix"]
            suffix = [o for o in fields[name]["objects"] if o["old"] is None]
            require([(o[0], o[2:4], o[-2]) for o in linked_objects[prefix:prefix+len(suffix)]] ==
                    [(o["local_id"], (o["x"], o["y"]), ids[o["script"]]) for o in suffix],
                    name+" invalid field suffix")
            linked_objects = linked_objects[:prefix] + linked_objects[prefix+len(suffix):]
        baseline_count = prefixes.get(name, len(linked_objects))
        require({o[0] for o in linked_objects if o[0] > baseline_count}
                == {lid for lid in appended[name] if lid > baseline_count},
                f"{name}: linked object index differs from staging")
        reach, added = linked_reach(rom, ids["gMapGroups"], ids[name], grids[name], linked_objects,
                                    baseline_count, new_signs[name])
        if has_trail and name == "MAP_KANTO_ROUTE28_LINK":
            require(events[name][2].get((2, 21)) == elf_symbols(elf, {trail})[trail]
                    and len(reach.baseline) == 4
                    and all(("bg_event", (2, 21)) in targets for targets in reach.baseline.values()),
                    "Route 28 trail sign must be readable from all four entrances")
        # D022 obstacles intentionally gate the new cave doors. Compare legacy
        # routes after clearing these linked field obstacles; M9.3 separately
        # proves that Surf alone cannot bypass them and each can be cleared.
        clearable = {tuple(row["position"]) for row in extras
                     if row["map"] == name and row["script"] == "EventScript_Whirlpool"}
        reachable[name], loss = reach.compare(added - clearable)
        if loss is not None:
            source, target = loss
            raise ValueError(f"{name}: entrance {source} lost access to {target}")
        # Reserve all other patrols. For a walking trainer's own interaction,
        # test the spawn position with that trainer standing at the anchor.
        for actor in living["trainers"]:
            if actor["map"] != name or tuple(actor["approach"]) in reachable[name] or len(extent(actor)) == 1:
                continue
            lid = actor["local_id"]
            require(lid > baseline_count, "Moving trainer in frozen prefix")
            occupied = set().union(*(object_cells(o) for o in linked_objects if o[0] > baseline_count and o[0] != lid))
            occupied.add((actor["x"], actor["y"]))
            stand, loss = reach.compare(occupied - clearable)
            require(not loss and tuple(actor["approach"]) in stand, actor["identity"])
            patrol_approaches[name, lid] = stand
        if name in WARP_APPROACHES:
            public, warp, old_blocker = WARP_APPROACHES[name]
            require(warp in reach.warps and warp in reach.walk(public, reach.blocked | added)
                    and warp not in reach.walk(public, reach.blocked | {old_blocker}),
                    f"{name}: the public approach to {warp} must work today and fail at the old placement")
            approach_checks.append(dict(map=name, start=public, warp=warp, old_blocker=old_blocker))
        entrances += len(reach.entrances)
        for source, targets in reach.baseline.items():
            directed_pairs += sum(kind == "entrance" and target != source for kind, target in targets)
            interactions += sum(kind != "entrance" for kind, _ in targets)
    add(checks, "All 151 linked Johto maps preserve directed entrance and baseline interaction reachability",
        maps=len(palettes), entrances=entrances, directed_pairs=directed_pairs, baseline_interactions=interactions)
    if living.get("story_actors"):
        m93 = parse_all_elf_map_symbols(elf).get("MAP_JOHTO_TIN_TOWER_1F") == 0x4E35
        expected = (37398, 595) if m93 else (36616, 595) if m92 else (36324, 587)
        if has_trail:
            expected = (37398, 599)  # Four additional interactions with the Route 28 sign.
        if b"HorizonM5_TrainDeparture\0" in elf:
            # Silver no longer seals the B1F ladder. The two guards now
            # permit travel between all six Gatehouse entrances.
            expected = (37422, 614)
        require((directed_pairs, interactions) == expected,
                f"Johto's baseline reachability counts changed: {(directed_pairs, interactions)}")
    require(len(approach_checks) == len(WARP_APPROACHES), "Missing a linked bridge or stair regression map")
    add(checks, "Linked public approaches pass and both original placements reproduce their obstruction",
        approaches=approach_checks)
    fixed = living["signs"] + [o for o in objects if "id" in o or "item" in o]
    for row in fixed:
        name = row["map"]
        point = row["x"], row["y"]
        stands = patrol_approaches.get((name, row.get("local_id")), reachable[name])
        if tuple(row["approach"]) not in stands and row.get("player_facing_dir") == "BG_EVENT_PLAYER_FACING_ANY":
            # A restored patrol can cover the old speaking tile of an omnidirectional sign.
            grid = grids[name]
            choices = neighbors(point) & stands - grid[7] - grid[8]
            choices = {p for p in choices if behavior_at(grid, p) in JOHTO_LAND}
            require(choices, f"{name}: no accessible side of {row['script']}")
            row["approach"] = min(choices)
        require(tuple(row["approach"]) in stands,
                f"{name}: no linked path from any entrance to {row['script']} at {point}")
    for row in extras:
        point = tuple(row["position"])
        require(any(q in reachable[row["map"]] for q in neighbors(point)),
                f"{row['map']}: no linked path from any entrance to {row['script']} at {point}")
    add(checks, "Linked Johto objects, movement footprints, surfaces and authentic sign fixtures match staging",
        residents=len(living["actors"]), signs=len(living["signs"]), wanderers=living["wanderers"],
        trainers=len(living["trainers"]), pickups=len(living["pickups"]), reachable_interactions=len(fixed))
    require(Counter(Counter(row["slot"] for row in living["trainers"]).values()) == {1: 173, 2: 3}
            and all(row["slot"] == slot(row["id"]) for row in living["trainers"]),
            "Johto route trainer defeat slots collide")
    counts, linked = linked_pickup_counts(rom, elf, ids)
    owners = {r["flag_id"] for r in living["pickups"]}
    if world and "johto_items" in world:
        from ds_to_gba.johto_items_m5 import historical, migration
        hns = world["johto_items"]
        legacy = historical(world)
        require(migration(legacy, hns) == hns["migration"], "Johto pickup migration")
        owners.update(r["flag_id"] for r in legacy + hns["visible"] + hns["hidden"])
        require(len(owners) == 262 and not counts[0x10FF], "Johto pickup owner count")
    require(all(counts[flag] == 1 for flag in owners),
            "A Johto pickup flag is missing or reused in the linked map tables")
    fly = living["fly_flags"]
    require({"FLAG_LANDMARK_BATTLE_FRONTIER", "FLAG_LANDMARK_POKEMON_LEAGUE"} <= fly.keys()
            and set(fly.values()).isdisjoint(owners),
            "Johto pickup flags overlap Fly destinations")
    add(checks, "Every Johto pickup flag appears exactly once across all linked maps",
        maps=linked, reservations=len(owners), fly_symbols=len(fly), fly_bits=len(set(fly.values())))


def clear_ordinary(game, keep=(), *, opponents=(*range(858, 864), *range(2982, 3152))):
    """Isolate a field checkpoint from ordinary sight cones, leaving story flags alone."""
    opponents = [i for i in opponents if i not in keep]
    for start in range(0, len(opponents), 32):
        game.run_fixture(b"".join(struct.pack("<BH", game.symbols["SCR_OP_SETTRAINERFLAG"], i)
                                  for i in opponents[start:start+32]))
    bits = defeat_bits(game)
    for tid in opponents:
        pos, mask = trainer_bit({"slot": slot(tid)})
        require(bits[pos] & mask, f"Johto sight fixture failed for {tid}")


def field_pose(game, entry):
    if entry.get("kind") == "v":
        x, y = entry["approach"]
        game.warp(entry["map"], x, y)
        if entry["map"] == VIOLET:
            # The arrival script takes control one frame after the warp.
            game.gba.step(30)
            game.wait(game.field_control, "Violet arrival", 1800, A)
        game.face_for_step(DIRECTIONS[entry["x"] - x, entry["y"] - y])
        require(game.tile() == (x, y), "Moved during pickup approach")
        return
    if "identity" in entry:
        return position_for(game, entry)
    x, y = entry["approach"]
    game.warp(entry["map"], x, y)
    game.gba.step(30)
    game.gba.press(DIRECTIONS[entry["x"] - x, entry["y"] - y], 16)
    require(game.tile() == (x, y), f"{entry['map']}: approach moved the player")


def scene(game, rom, shot, out, entry, name, *, warp=False):
    if "local_id" in entry:
        for attempt in range(4):
            if warp:
                game.warp(entry["map"], *entry["approach"])
                game.gba.step(30 + attempt * 5)
            try:
                actor = face_resident(game, rom, entry["map"], entry["local_id"], (entry["x"], entry["y"]))
                break
            except ValueError:
                if attempt == 3 or not warp or not game.field_control() or not game.map_is(entry["map"]):
                    raise
        require(object_gfx(actor) == game.symbols[entry["graphics_id"]], f"{name}: wrong live overworld sprite")
    elif warp:
        field_pose(game, entry)
    else:
        face_target(game, rom, entry["map"], (entry["x"], entry["y"]))
    if entry["map"] == "MAP_JOHTO_ROUTE34_DAY_CARE" and "HorizonM5_DayCare" in game.symbols:
        widths = capture_pages(game, shot, out, name, "Route117_PokemonDayCare_Text_WouldYouLikeUsToRaiseAMon", key=A)
        game.yes("decline Day Care deposit", accept=False)
        game.settle("Day Care attendant")
        return widths
    return capture_field_dialogue(game, shot, out, name, entry["script"] + "_Text")


def first_entry(living, key, map_name):
    return next(row for row in living[key] if row["map"] == map_name and "approach" in row)


def walk_warp_approaches(game, shot, out, checks):
    violet_start, violet_warp, _ = WARP_APPROACHES[VIOLET]
    game.warp(VIOLET, *violet_start)
    for y in range(23, 13, -1):
        game.field_step("U", None)
        require(game.map_is(VIOLET) and game.tile() == (30, y), f"Sprout Tower bridge: expected (30, {y})")
        if y == 18:
            picture(shot, out, "violet-sprout-bridge-clear")
    sprout = "MAP_JOHTO_SPROUT_TOWER_1F"
    game.field_step("U", None)
    game.wait(lambda: game.map_is(sprout) and game.field_control() and no_fade(game),
              "Sprout Tower 1F via the Violet City bridge", 900)
    add(checks, "Controller walks north from Violet City's public approach across the bridge into Sprout Tower 1F",
        start=violet_start, warp=violet_warp, destination=sprout, arrival=game.tile())

    lighthouse_start, lighthouse_warp, _ = WARP_APPROACHES[LIGHTHOUSE_4F]
    game.warp(LIGHTHOUSE_4F, *lighthouse_start)
    for y in (10, 11):
        game.field_step("D", None)
        require(game.map_is(LIGHTHOUSE_4F) and game.tile() == (8, y),
                f"Olivine Lighthouse 4F stair approach: expected (8, {y})")
    picture(shot, out, "olivine-lighthouse-4f-clear")
    game.field_step("R", None)
    if game.map_is(LIGHTHOUSE_4F):
        require(game.tile() == lighthouse_warp, "Expected to reach the Lighthouse 4F stair at (9, 11)")
        game.field_step("R", None)
    fifth = "MAP_JOHTO_OLIVINE_LIGHTHOUSE_5F"
    game.wait(lambda: game.map_is(fifth) and game.field_control() and no_fade(game),
              "Olivine Lighthouse 5F via the 4F stair pocket", 900)
    require(game.tile() == (11, 8), f"Unexpected Lighthouse 5F stair arrival at {game.tile()}")
    add(checks, "Controller walks from the Lighthouse 4F main floor through its stair pocket to 5F",
        start=lighthouse_start, warp=lighthouse_warp, destination=fifth, arrival=game.tile())


def tour(game, rom, shot, out, living, checks):
    opening(game, shot, out, JOHTO, checks)
    verify_bedroom(game, rom, shot, out, JOHTO, checks)
    descend(game, rom, JOHTO)
    leave_house(game, rom, JOHTO)
    picture(shot, out, "new-bark-town")
    face_target(game, rom, NEW_BARK, (10, 14))
    capture_field_dialogue(game, shot, out, "new-bark-town-sign", "HorizonM8_Text_NewBarkSign")
    starter_and_city(game, rom, shot, out, JOHTO, checks)
    train(game)
    clear_ordinary(game, (863, 3052, 3054, 3097, 3103))
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_SETVAR"], 0x4021, 32767))
    scene(game, rom, shot, out, first_entry(living, "signs", CHERRYGROVE), "cherrygrove-sign")
    cross_into(game, rom, CHERRYGROVE, ROUTE)
    route_sign = [entry for entry in living["signs"] if entry["map"] == ROUTE][-1]
    scene(game, rom, shot, out, route_sign, "route29-sign")
    cross_into(game, rom, ROUTE, CHERRYGROVE)
    cross_into(game, rom, CHERRYGROVE, ROUTE30)
    picture(shot, out, "route30-from-cherrygrove")
    # Beyond the opening, checkpoints isolate the living-world interactions
    # from the Mystery Egg errands and later campaign gates.
    scene(game, rom, shot, out, first_entry(living, "actors", CHERRYGROVE), "cherrygrove-townfolk", warp=True)
    scene(game, rom, shot, out, first_entry(living, "signs", ROUTE30), "route30-sign", warp=True)
    scene(game, rom, shot, out, first_entry(living, "signs", ROUTE31), "route31-sign", warp=True)
    scene(game, rom, shot, out, first_entry(living, "actors", VIOLET), "violet-townfolk", warp=True)
    scene(game, rom, shot, out, first_entry(living, "signs", VIOLET), "violet-gym-sign", warp=True)
    add(checks, "Controller opening reaches Cherrygrove and Route 30, with live Route 31 and Violet interactions")
    walk_warp_approaches(game, shot, out, checks)

    # Later scenes use different progression checkpoints to avoid replaying the
    # campaign in this feature verifier. The door, sign and actor inputs are live.
    for short, label, spawn in TOWN_STOPS:
        map_name = "MAP_JOHTO_" + short
        game.warp(map_name, *spawn)
        picture(shot, out, label + "-town")
        rows = [row for row in living["actors"] if row["map"] == map_name]
        resident = min(rows, key=lambda row: abs(row["x"] - spawn[0]) + abs(row["y"] - spawn[1]))
        scene(game, rom, shot, out, resident, label + "-townfolk", warp=True)
        sign = first_entry(living, "signs", map_name)
        scene(game, rom, shot, out, sign, label + "-sign", warp=True)
        add(checks, f"{label} resident and sign render in the live overworld")
    for town, (x, y), direction, room, name in SHOPS:
        if room == "RADIO_TOWER_1F":
            _set_hzsv_badges(game, (0x7F, 0, 0, 0))  # Existing Radio Tower admission rule.
        game.warp(town, x, y + 1)
        map_name = "MAP_JOHTO_" + room
        enter(game, rom, town, (x, y), map_name, direction=direction)
        scene(game, rom, shot, out, first_entry(living, "actors", map_name), name, warp=True)
        add(checks, f"Native door and indoor resident dialogue at {name}")


def defeat_bits(game):
    return game.record()[512:1024]


def trainer_bit(row):
    pos = JOHTO * 128 + row["slot"] // 8
    return pos, 1 << (row["slot"] % 8)


def fight(game, shot, out, trainer, ace_level, *, swim=False):
    field_pose(game, trainer)
    if swim:
        require(game.field_state()["mode"] == 8 and game.attribute(tuple(trainer["approach"])) & 0xFF in WATER,
                "The trainer's approach is not a live Surf tile")
        picture(shot, out, trainer["map"].removeprefix("MAP_JOHTO_").lower() + "-swimmer-in-water")
    pos, mask = trainer_bit(trainer)
    before = bytearray(defeat_bits(game))
    require(before[pos] & mask == 0, "Training fixture already defeated")
    game.prepare_campaign_party()
    game.set_fixture_moves((406, 0, 0, 0))  # Dragon Pulse has no Gen IV type immunity.
    suffix = f"{trainer['map'].removeprefix('MAP_JOHTO_').lower()}-{sum(x.bit_count() for x in game.badges())}-badges"
    capture_pages(game, shot, out, suffix + "-intro", trainer["script"] + "_Intro", key=A)
    game.wait(lambda: game.callback("CB2_InitBattle"), "native Johto battle", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == trainer["id"], "Wrong Johto opponent in battle")
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "send out Johto opponents", 4800, A)
    levels = [game.party(i, enemy=True)[84] for i in range(trainer["party_size"])]
    expected = [max(1, ace_level - min(3, offset)) for offset in range(len(levels) - 1, -1, -1)]
    require(levels == expected, f"Johto party levels {levels} differ from {expected}")
    picture(shot, out, suffix + "-battle")
    game.settle("Johto trainer victory", 18000)
    before[pos] |= mask
    require(game.read("gBattleOutcome", 8) == 1 and defeat_bits(game) == before,
            "Trainer battle did not set exactly its own Johto defeat bit")
    capture_field_dialogue(game, shot, out, suffix + "-after", trainer["script"] + "_After")
    return levels


def flag_states(game, flags):
    return {flag: event_flag(game, flag) for flag in flags}


def set_flags(game, flags, value):
    opcode = game.symbols["SCR_OP_SETFLAG" if value else "SCR_OP_CLEARFLAG"]
    game.run_fixture(b"".join(struct.pack("<BH", opcode, flag) for flag in sorted(flags)))


def play_and_save(private, ids, out, living):
    game, shot = open_game(private, ids, driver=OpeningGame)
    checks = []
    try:
        tour(game, private.read_bytes(), shot, out, living, checks)
        matches = (
            (863, (0, 0, 0, 0), 5, False),
            (3052, (0xFF, 0, 0, 0), 37, False),
            (3054, (0xFF, 0xFF, 0, 0), 47, False),
            (3097, (0xFF, 0xFF, 0, 0), 47, True),
            (3103, (0xFF, 0xFF, 0, 0), 47, True),
        )
        won = []
        for tid, badges, target, swim in matches:
            _set_hzsv_badges(game, badges)
            if swim:
                _set_hzsv_field_actions(game, 1 << 2)  # D022 Surf acquisition.
            trainer, = (r for r in living["trainers"] if r["id"] == tid)
            map_name = trainer["map"]
            levels = fight(game, shot, out, trainer, target, swim=swim)
            won.append(trainer)
            add(checks, f"{map_name} native trainer party scales with total badges",
                badges=sum(x.bit_count() for x in badges), levels=levels, slot=trainer["slot"])

        fly = set(living["fly_flags"].values())
        flags = {row["flag_id"] for row in living["pickups"]}
        game.warp(NEW_BARK, 10, 15)
        set_flags(game, fly, True)
        require(all(flag_states(game, fly).values()) and not any(flag_states(game, flags).values()),
                "Setting every Fly flag changed a Johto pickup flag")
        return checks, dict(snapshot=native_save(game), pid=os.getpid(), won=won)
    finally:
        game.gba.close()


def collect_after_continue(private, ids, out, living, before):
    game, shot = open_game(private, ids)
    checks = []
    try:
        require(os.getpid() != before["pid"], "Fly visit/defeat Continue reused the saving process")
        state = Game.continue_game(game)
        require(state["hzsv"] == before["snapshot"]["hzsv"] and state["save_counter"] == before["snapshot"]["save_counter"],
                "Cold Continue lost the native FLASH generation or HZSV")
        for entry in before["won"]:
            pos, mask = trainer_bit(entry)
            require(defeat_bits(game)[pos] & mask, f"Cold Continue lost {entry['identity']}'s defeat bit")
        trainer = before["won"][0]
        field_pose(game, trainer)
        capture_field_dialogue(game, shot, out, "route30-cold-trainer-after", trainer["script"] + "_After")
        add(checks, "Cold Continue retains each trainer defeat and the native post-battle script",
            defeats=len(before["won"]))
        fly = set(living["fly_flags"].values())
        require(all(flag_states(game, fly).values()), "Cold Continue lost a Fly flag set by the native flag interpreter")
        require(not any(flag_states(game, {row["flag_id"] for row in living["pickups"]}).values()),
                "Cold Continue with the Fly bank set hid a Johto pickup")
        set_flags(game, fly, False)
        require(not any(flag_states(game, fly).values()), "Could not clear the Fly bank")
        clear_ordinary(game)
        made_room = False
        for item in living["pickups"]:
            field_pose(game, item)
            require(live_object(game, item["local_id"]) and not event_flag(game, item["flag_id"]),
                    f"{item['map']}: cold Continue hid untouched pickup {item['item']}")
            # Check every Fly flag both before and after the real interaction.
            # Arrival itself can legitimately set town visit flags.
            visited = flag_states(game, fly)
            if item["map"] == ROUTE:
                before_count = game.item_count(ids["POCKET_ITEMS"], ids[item["item"]])
                picture(shot, out, "route29-potion-ball")
            game.gba.press(A)
            if item["map"] == ROUTE:
                game.wait(lambda: game.task("Task_DrawFieldMessage") is not None, "native Potion received", 1800)
                game.wait(lambda: game.task("Task_DrawFieldMessage") is None, "native Potion message printed", 1800)
                picture(shot, out, "route29-potion-received")
            game.settle(f"collect {item['item']} on {item['map']}")
            if live_object(game, item["local_id"]) and not event_flag(game, item["flag_id"]):
                full_bag = dialogue_bytes("Too bad!")
                require(not made_room and game.gba.read(ids["gStringVar4"], len(full_bag)) == full_bag,
                        f"{item['map']}: item interaction failed before changing the pickup flag")
                game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids["ITEM_CARBOS"], 1))
                game.gba.press(A)
                game.settle(f"collect {item['item']} after making Bag space")
                made_room = True
                add(checks, "A full Bag preserves the item ball and collection succeeds after making space")
            require(not live_object(game, item["local_id"]) and event_flag(game, item["flag_id"]),
                    f"{item['map']}: pickup did not disappear or persist")
            if item.get("kind") == "v" and item["map"] != ROUTE:
                game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids[item["item"]], 1))
            require(flag_states(game, fly) == visited, f"{item['map']}: pickup altered a Fly flag")
            if item["map"] == ROUTE:
                require(game.item_count(ids["POCKET_ITEMS"], ids[item["item"]]) == before_count + 1,
                        "Potion was not added to the Bag")
                picture(shot, out, "route29-potion-disappeared")
        add(checks, "Every Johto pickup survives Fly visits and collecting them leaves every Fly bit unchanged",
            pickups=len(living["pickups"]), fly_bits=len(fly))
        game.warp(ROUTE, *first_entry(living, "pickups", ROUTE)["approach"])
        set_flags(game, fly, False)
        expect = {row["flag_id"] for row in living["pickups"]}
        require(all(flag_states(game, expect).values()), "Changing Fly flags cleared collected pickups")
        quantity = game.item_count(ids["POCKET_ITEMS"], ids["ITEM_POTION"])
        return checks, dict(snapshot=native_save(game), pid=os.getpid(), potions=quantity)
    finally:
        game.gba.close()


def verify_pickup_continue(private, ids, out, living, before):
    game, shot = open_game(private, ids)
    checks = []
    try:
        require(os.getpid() != before["pid"], "Pickup Continue reused the saving process")
        state = Game.continue_game(game)
        require(state["hzsv"] == before["snapshot"]["hzsv"] and state["save_counter"] == before["snapshot"]["save_counter"],
                "Pickup Continue did not select the saved FLASH generation")
        fly = set(living["fly_flags"].values())
        require(not any(flag_states(game, fly).values()), "Collecting pickups leaked into the saved Fly bank")
        require(game.item_count(ids["POCKET_ITEMS"], ids["ITEM_POTION"]) == before["potions"],
                "Cold Continue lost the Potion collected on Route 29")
        game.gba.step(30)
        for item in living["pickups"]:
            game.warp(item["map"], *item["approach"])
            game.gba.step(30)
            require(event_flag(game, item["flag_id"]) and not live_object(game, item["local_id"]),
                    f"{item['map']}: pickup reappeared after cold Continue")
            if item["map"] == ROUTE:
                picture(shot, out, "route29-cold-potion-stays-hidden")
        add(checks, "Independent cold Continue keeps every Johto item ball hidden and the Fly bank clear")
        return checks
    finally:
        game.gba.close()


def write_overlap(private, ids, entry, region=JOHTO):
    game, _ = open_game(private, ids)
    try:
        game.new_game(region)
        game.at(PROFESSORS[region])
        game.starter_menu(region, 0)
        game.warp(entry["map"], entry["x"], entry["y"])
        return game.save_snapshot(), os.getpid()
    finally:
        game.gba.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--legacy-bundle", type=Path, help="published v1.0.0 M5 bundle for cold Continue upgrades")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if not args.audit_only and args.legacy_bundle is None:
        parser.error("--legacy-bundle is required for the live compatibility run")
    rom, receipt = release(args.bundle, "m5")
    world = receipt["conversion"]["m5_world"]
    living = world["johto_living"]
    extras = [row for row in world.get("kanto_legendaries", {}).get("encounters", {}).values()
              if row["map"] in living["obj_palettes"]]
    extras.extend(row for row in world.get("intercepts", {}).get("guards", ())
                  if row["map"] in living["obj_palettes"])
    if beast_arc := world.get("johto_m93"):
        extras.extend((*beast_arc["encounters"].values(), beast_arc["guide"]))
        extras.extend(beast_arc.get("whirlpools", ()))
    elf = rom.with_suffix(".elf").read_bytes()
    fields = (*living["actors"], *living["trainers"], *living["pickups"], *living["signs"],
              *living.get("story_actors", ()))
    needed = EXTRA | SYMBOLS | set(living["obj_palettes"]) | set(living["text_labels"]) | {
        value for row in fields for key, value in row.items() if key in ("script", "graphics_id", "item")
    } | {row["script"] for row in extras} | {
        "SPECIES_" + row["species"] if row["graphics_id"].startswith("OBJ_EVENT_GFX_SPECIES(") else row["graphics_id"]
        for row in extras
    } | {"gObjectEventGraphicsInfoPointers", "OBJ_EVENT_GFX_HORIZON_CYNTHIA", "POCKET_ITEMS",
         "HorizonM8_Text_NewBarkSign",
         "SCR_OP_SETTRAINERFLAG", "SCR_OP_SETFLAG", "SCR_OP_CLEARFLAG", "SCR_OP_SETVAR", "SCR_OP_REMOVEITEM"}
    if b"HorizonM5_DayCare\0" in elf:
        needed.update({"HorizonM5_DayCare", "Route117_PokemonDayCare_Text_WouldYouLikeUsToRaiseAMon"})
    fixtures = [row for row in world.get("fixtures", {}).get("events", ())
                if row["room"].startswith("Johto_") and not row["actor"]]
    needed.update(row["script"] for row in fixtures)
    needed.update(o["script"] for r in world.get("field_obstacles", {}).values() for o in r["objects"])
    needed.update(o["script"] + "_" + phase for o in fields for phase in o.get("dialogue", ()))
    if "johto_items" in world:
        from gba_m86_verify import linked_ids
        ids = symbols(rom) | linked_ids(elf)
    else:
        ids = symbols(rom) | elf_symbols(elf, needed) | world["maps"]
    checks = []
    measured = receipt["measured"]
    require(measured["rom_used_bytes"] < 30 * 1024**2 and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["hzsv_v3_bytes"] == 1024, "ROM or HZSV save budget changed")
    add(checks, "M5 ROM and SaveBlock1 fit the hardware budgets", **measured)
    audit_rom(rom.read_bytes(), elf, ids, living, checks, extras=extras, m92=bool(world.get("johto_m92")),
              fixtures=fixtures, fields=world.get("field_obstacles"), parity=world["johto_parity"], world=world)
    if "johto_items" in world:
        living = dict(living, pickups=world["johto_items"]["visible"])
    if not args.audit_only:
        args.out.mkdir(parents=True, exist_ok=True)
        legacy, release_info = release(args.legacy_bundle, "m5")
        require(release_info["sha256"][ROM_NAME] == LEGACY_SHA, "Expected the published v1.0.0 linked ROM")
        legacy_ids = symbols(legacy)
        with tempfile.TemporaryDirectory(prefix="horizon-m84-") as work:
            private = Path(work) / ROM_NAME
            shutil.copyfile(rom, private)
            live, before = fresh_process(play_and_save, private, ids, args.out, living)
            checks.extend(live)
            live, before = fresh_process(collect_after_continue, private, ids, args.out, living, before)
            checks.extend(live)
            checks.extend(fresh_process(verify_pickup_continue, private, ids, args.out, living, before))
            for key, label in (("pickups", "pickup"), ("trainers", "trainer")):
                entry = (first_entry(living, key, ROUTE) if key == "pickups" else
                         next(r for r in living[key] if r["id"] == 3052))
                overlap = Path(work) / f"overlap-{label}.gba"
                shutil.copyfile(legacy, overlap)
                snapshot, pid = fresh_process(write_overlap, overlap, legacy_ids, entry)
                shutil.copyfile(rom, overlap)
                fresh_process(continue_overlap_save, overlap, ids, entry, snapshot, pid, args.out, slug=entry["map"].removeprefix("MAP_JOHTO_").lower())
                add(checks, f"Published v1.0.0 Continue overlaps a new {label} tile and restores the object after a step")
        (args.out / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
        (args.out / "screenshots.txt").write_text("".join(f"{p.name}\n" for p in sorted(args.out.glob("*.png"))))
    print(f"M8.4a: {len(checks)} passed, 0 failed", flush=True)


if __name__ == "__main__":
    main()
