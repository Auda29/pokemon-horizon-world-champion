#!/usr/bin/env python3
"""Audit the linked M8.3 Kanto events and exercise interactions in libmGBA."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba.kanto_living_m5 import (
    CYCLING_ROAD, FIRST_PERSON_SIGN, LAND, LEGACY_TEXT, NEUTRAL, SWIMMERS, WATER, neighbors, reject_text,
)
from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, PROFESSORS, RIGHT, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m5_verify import EXTRA, ROM_NAME, add, dialogue_bytes, dialogue_lines, live_object, open_game, release, require, train
from gba_m56_playtest import _read_flag, _set_hzsv_badges, grid_cell_walkable, load_rom_grid
from gba_m8_verify import (
    LEGACY_SHA, SYMBOLS, capture_field_dialogue, capture_pages, cross_into, face_resident, face_target,
    grid_for, picture, walk_to,
)
from gba_save_restart_test import FLASH_BYTES, Game, elf_symbols, flash_hzsv

ROM_START = 0x08000000
ROUTE = "MAP_ROUTE1"
VAR_REPEL_STEP_COUNT = 0x4021
DIRECTIONS = {(0, -1): UP, (0, 1): DOWN, (-1, 0): LEFT, (1, 0): RIGHT}
# These C preprocessor constants are emitted as literals in the map tables.
MOVEMENT = {"MOVEMENT_TYPE_" + name: value for name, value in (
    ("NONE", 0), ("FACE_UP_AND_RIGHT", 0x10), ("FACE_DOWN_UP_AND_LEFT", 0x13),
    ("FACE_DOWN_UP_AND_RIGHT", 0x14), ("FACE_UP_LEFT_AND_RIGHT", 0x15),
    ("FACE_DOWN_LEFT_AND_RIGHT", 0x16), ("ROTATE_COUNTERCLOCKWISE", 0x17), ("ROTATE_CLOCKWISE", 0x18),
    ("WALK_RIGHT_AND_LEFT", 0x1C), ("WALK_SEQUENCE_UP_RIGHT_DOWN_LEFT", 0x31),
    ("LOOK_AROUND", 1), ("WANDER_AROUND", 2), ("WANDER_UP_AND_DOWN", 3), ("WANDER_LEFT_AND_RIGHT", 5),
    ("WANDER_DOWN_AND_UP", 4), ("WANDER_RIGHT_AND_LEFT", 6),
    ("FACE_UP", 7), ("FACE_DOWN", 8), ("FACE_LEFT", 9), ("FACE_RIGHT", 10),
    ("FACE_DOWN_AND_UP", 0xD),
    ("FACE_LEFT_AND_RIGHT", 0xE),
    ("FACE_UP_AND_LEFT", 0xF),
    ("FACE_DOWN_AND_LEFT", 0x11),
    ("FACE_DOWN_AND_RIGHT", 0x12),
    ("WALK_UP_AND_DOWN", 0x19),
    ("WALK_DOWN_AND_UP", 0x1A),
    ("WALK_LEFT_AND_RIGHT", 0x1B),
    ("WALK_SEQUENCE_DOWN_RIGHT_LEFT_UP", 0x28),
    ("WALK_SEQUENCE_RIGHT_UP_DOWN_LEFT", 0x29),
    ("WALK_SEQUENCE_UP_LEFT_DOWN_RIGHT", 0x2D),
    ("WALK_SEQUENCE_LEFT_DOWN_RIGHT_UP", 0x2F),
    ("WALK_SEQUENCE_DOWN_LEFT_UP_RIGHT", 0x32),
    ("WALK_SEQUENCE_LEFT_UP_RIGHT_DOWN", 0x33),
    ("WALK_SEQUENCE_RIGHT_DOWN_LEFT_UP", 0x34),
)}
OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m8_3a"
TOWNS = ("VIRIDIAN_CITY", "VIRIDIAN_FOREST", "PEWTER_CITY", "ROUTE3", "CERULEAN_CITY",
         "SAFFRON_CITY", "CELADON_CITY", "VERMILION_CITY", "LAVENDER_TOWN", "FUCHSIA_CITY")
ADAPTED = {"FUCHSIA_CITY_GYM": "disguise", "KANTO_LAVENDER_TOWN_RADIO_TOWER_1F": "radio-guard",
           "SEAFOAM_ISLANDS_B4F": "seafoam-guide"}
VISITS = ("FLAG_VISITED_JOHTO_NEW_BARK_TOWN", "FLAG_VISITED_KANTO_PALLET_TOWN")
RETIRED_PLATFORM = "MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_PLATFORM"
GLYPHS = {dialogue_bytes(c)[0]: c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz é!?.',:"}
GLYPHS[0xAE] = "-"
GLYPHS[0xB0] = "…"  # A complete, single-glyph HnS defeat message.
GLYPHS.update({0xA1 + number: str(number) for number in range(10)})


def unpack(rom, fmt, address):
    require(ROM_START <= address <= ROM_START + len(rom) - struct.calcsize(fmt), f"Invalid ROM address {address:#x}")
    return struct.unpack_from(fmt, rom, address - ROM_START)


def map_events(rom, ids, name):
    group, number = divmod(ids[name], 256)
    group_ptr, = unpack(rom, "<I", ids["gMapGroups"] + group * 4)
    header, = unpack(rom, "<I", group_ptr + number * 4)
    if name == RETIRED_PLATFORM:
        require(header == 0, "The reserved Kanto station platform map slot unexpectedly has a header")
        return [], set(), {}
    require(header != 0, f"{name} is missing its linked map header")
    events, = unpack(rom, "<I", header + 4)
    no, nw, nc, nb, op, wp, cp, bp = unpack(rom, "<BBBBIIII", events)
    objects = [unpack(rom, "<BHxhhBBBxHHIH2x", op + i * 24) for i in range(no)]
    warps = {unpack(rom, "<hh", wp + i * 8) for i in range(nw)}
    signs = {unpack(rom, "<HH", bp + i * 12): unpack(rom, "<I", bp + i * 12 + 8)[0] for i in range(nb)}
    return objects, warps, signs


def behavior_at(grid, point):
    width, _, cells, primary, secondary, limit, *_ = grid
    x, y = point
    block = cells[y * width + x]
    require(not block & 0xC00, f"Solid placement at {point}")
    metatile = block & 0x3FF
    return primary[metatile] if metatile < limit else secondary[metatile - limit]


def active_living(world):
    living = world["kanto_living"]
    if "kanto_items" in world:
        return dict(living, pickups=world["kanto_items"]["visible"])
    return living


def pickup_template(entry, ids):
    return (entry["local_id"], ids[entry["graphics_id"]], entry["x"], entry["y"], entry["elevation"],
            MOVEMENT[entry["movement_type"]], entry["movement_range_x"] | entry["movement_range_y"] << 4,
            0, 0 if entry["trainer_sight_or_berry_tree_id"] == "0" else ids[entry["item"]],
            ids[entry["script"]], entry["flag_id"])


def before_items(world, room, objects, ids):
    """Validate all M15 changes, then reconstruct the exact M14 object table."""
    from ds_to_gba.donor_items_m5 import BANKS
    from ds_to_gba import johto_items_m5, sinnoh_items_m5

    for key, x, y, number in reversed(world.get("m166", {}).get("plots", [])):
        if key == room:
            tree = objects[-1]
            require(tree[0] == len(objects) and tree[1:4] == (ids["OBJ_EVENT_GFX_BERRY_TREE"], x, y)
                    and tree[-3:] == (number, ids["BerryTreeScript"], 0), room + " Berry append order")
            objects = objects[:-1]
    if "m165" in world and room == "MAP_JOHTO_ICE_PATH_B1F":
        from ds_to_gba.dungeons_m165 import BOULDERS
        require(len(objects) == 7, room + " boulder count")
        for i, (x, y) in enumerate(BOULDERS):
            row = objects[3+i]
            require(row[:5] == (4+i, ids["OBJ_EVENT_GFX_PUSHABLE_BOULDER"], x, y, 3)
                    and row[-2:] == (ids["EventScript_StrengthBoulder"], 0x11B0+i), room + " boulder drift")
        objects = objects[:3]
    if "m164" in world:
        from ds_to_gba.pokedex_m164 import FLAGS
        for key in ("Wayward", "MetBill", "Psychic", "RuinsRock"):
            actor = world["m164"]["actors"][key]
            if actor["map"] == room:
                flag = {"Wayward": FLAGS["Wayward"], "RuinsRock": 1}.get(key, 0)
                require(len(objects) == objects[-1][0] == actor["local_id"]
                        and objects[-1][-2:] == (ids[actor["script"]], flag), room + " M16.4 suffix")
                objects = objects[:-1]
    for actor in reversed(world.get("m163", {}).get("actors", [])):
        if actor["map"] == room:
            require(len(objects) == objects[-1][0] == actor["local_id"]
                    and objects[-1][1:4] == (ids["OBJ_EVENT_GFX_MART_EMPLOYEE"], actor["x"], actor["y"])
                    and objects[-1][-2:] == (ids[actor["script"]], 0), room + " clerk append order")
            objects = objects[:-1]
    # M16.1 added only stationary gift NPCs after the released M15 table.
    for gift in reversed(world.get("m161", {}).get("gifts", [])):
        if gift["map"] == room and gift["script"].startswith("HorizonM161_"):
            require(len(objects) == objects[-1][0] == gift["local_id"]
                    and objects[-1][-2:] == (ids[gift["script"]], 0), room + " gift append order")
            objects = objects[:-1]
    region = "johto" if room.startswith("MAP_JOHTO_") or room == "MAP_KANTO_ROUTE28_LINK" else "kanto"
    if room.startswith("MAP_SINNOH_"):
        region = "sinnoh"
    if region + "_items" not in world:
        return objects
    items = world[region + "_items"]
    if region == "sinnoh":
        released = sinnoh_items_m5.historical(world)
        aide = sinnoh_items_m5.AIDE
        if room == aide["map"]:
            require(objects[-1] == pickup_template(dict(aide, flag_id=0), ids), "Route 207 aide changed")
            objects = objects[:-1]
    elif region == "johto":
        released = johto_items_m5.historical(world)
    else:
        released = world["kanto_living"]["pickups"]
    legacy = {r["local_id"]: r for r in released if r["map"] == room}
    active = {r["local_id"]: r for r in items["visible"] if r["map"] == room}
    appended = sorted(active.keys() - legacy.keys())
    prefix = len(objects) - len(appended)
    require(appended == list(range(prefix + 1, len(objects) + 1)), room + " pickup append order")
    result = list(objects[:prefix])
    for lid, row in active.items():
        require(objects[lid-1] == pickup_template(row, ids), f"{room} #{lid} donor item changed")
        if lid not in legacy:
            require(row["flag_id"] in BANKS[region], room + " new flag outside regional bank")
    for lid, old in legacy.items():
        prior = pickup_template(old, ids)
        if region == "sinnoh" and old["flag_id"] in sinnoh_items_m5.TURNBACK:
            require(objects[lid-1] == prior and lid not in active, room + " Turnback reward changed")
        elif lid in active:
            require(old["flag_id"] == active[lid]["flag_id"] and old["flag_id"] not in items["retired"]
                    and (old["item"] == active[lid]["item"] or prior[2:4] == objects[lid-1][2:4]),
                    room + " incorrect legacy item reuse")
        else:
            require(old["flag_id"] in items["retired"] and objects[lid-1] ==
                    prior[:2] + (-128, -128) + prior[4:8] + (0, 0, prior[-1]), room + " invalid retired item")
        result[lid-1] = prior
    return result


def audit_rom(rom, elf, ids, world, checks):
    living = active_living(world)
    palettes = world["kanto_polish_obj_palette_budget"]
    require(len(palettes) == living["map_count"] and len(palettes) >= 187, "Kanto map audit is incomplete")
    require((NEUTRAL + "\0").encode() not in elf, "Retired Kanto script symbol is still linked")
    for placeholder in ("Welcome to KANTO!", LEGACY_TEXT):
        require(dialogue_bytes(placeholder) not in rom, f"Retired text still present in linked ROM: {placeholder}")
    require(RETIRED_PLATFORM in palettes, "The reserved Kanto station platform ID is absent from staging")
    add(checks, "Zero retired Kanto script bindings or placeholder strings in the linked build",
        linked_maps=len(palettes) - 1, reserved_slots=1)

    width_start = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    widths = rom[width_start:width_start + 256]
    maximum = 0
    sign_labels = {entry["script"] + "_Text" for entry in living["signs"]}
    for label in living["text_labels"]:
        start = ids[label] - ROM_START
        text, eos, _ = rom[start:start + 512].partition(b"\xff")
        require(eos and text and all(c in GLYPHS or c in (0xFA, 0xFB, 0xFE) for c in text), f"Invalid linked text {label}")
        value = "".join(GLYPHS.get(c, " ") for c in text)
        reject_text(label, value)
        if label in sign_labels:
            require(not FIRST_PERSON_SIGN.search(value), f"First-person fixture text in {label}")
        maximum = max(maximum, *(sum(widths[c] for c in row) for row in dialogue_lines(text)))
    require(maximum <= 208 and maximum == living["max_line_px"], f"Linked Kanto dialogue width {maximum}px")
    add(checks, "Linked living-world text passes the canon filter and fits the native font", lines_max_px=maximum,
        dialogue_labels=len(living["text_labels"]))

    events = {name: map_events(rom, ids, name) for name in palettes}
    variable_gfx = ids["OBJ_EVENT_GFX_HORIZON_CYNTHIA"] + 2
    for name, (objects, _, _) in events.items():
        before_items(world, name, objects, ids)
        tags = set()
        for _, gfx, *_ in objects:
            if gfx & 0x4000 or variable_gfx <= gfx < variable_gfx + 16:
                tags.add(gfx)
            else:
                info, = unpack(rom, "<I", ids["gObjectEventGraphicsInfoPointers"] + gfx * 4)
                require(info != 0, f"{name} uses an unlinked overworld sprite ({gfx:#x})")
                palette, = unpack(rom, "<H", info + 2)
                if palette not in (0xFFFF, 0x11FF):
                    tags.add(palette)
        require(len(tags) + 6 == palettes[name] <= 14, f"{name} linked palette budget differs from staging")
    add(checks, "All linked Kanto maps fit the simultaneous OBJ palette budget", maximum=max(palettes.values()))

    placements = living["trainers"] + living["pickups"]
    grids = {name: load_rom_grid(rom, ids["gMapGroups"], ids[name]) for name in {row["map"] for row in placements}}
    for entry in living["actors"] + placements:
        objects, warps, _ = events[entry["map"]]
        lid, gfx, x, y, elev, movement, radius, kind, value, script, flag = objects[entry["local_id"] - 1]
        require((lid, gfx, x, y, elev, movement, script) == (
            entry["local_id"], ids[entry["graphics_id"]], entry["x"], entry["y"], entry["elevation"],
            MOVEMENT[entry["movement_type"]], ids[entry["script"]]), f"Linked Kanto object differs: {entry}")
        require(radius == (entry["movement_range_y"] << 4 | entry["movement_range_x"]), "Movement radius differs")
        if "id" in entry:
            grid = grids[entry["map"]]
            require((x, y) not in warps and tuple(entry["approach"]) not in warps, "Trainer obstructs warp")
            surface = LAND | WATER | CYCLING_ROAD | {0x17}
            require(all(behavior_at(grid, p) in surface for p in ((x, y), tuple(entry["approach"]))),
                    f"Trainer off surface {entry}")
        elif "approach" in entry:
            require(({(x, y)} | neighbors((x, y))).isdisjoint(warps) and tuple(entry["approach"]) not in warps,
                    f"New object obstructs a warp: {entry}")
            surface = WATER if entry["graphics_id"].removeprefix("OBJ_EVENT_GFX_") in SWIMMERS else LAND
            if entry["map"] == "MAP_ROUTE17":
                surface = surface | CYCLING_ROAD
            grid = grids[entry["map"]]
            require(all(behavior_at(grid, p) in surface for p in ((x, y), tuple(entry["approach"]))),
                    f"Linked placement or approach has the wrong surface: {entry}")
        if "id" in entry:
            _, opponent = unpack(rom, "<B2xH", script)
            require(979 <= opponent == entry["id"] <= 1200 and kind == 1 and flag == 0
                    and 0 <= value == int(entry["trainer_sight_or_berry_tree_id"]) <= 7,
                    f"Invalid Kanto route trainer: {entry}")
        if "item" in entry:
            require(kind == 0 and value == ids[entry["item"]] and flag == entry["flag_id"], f"Invalid pickup: {entry}")
    for entry in living["signs"]:
        require(events[entry["map"]][2][entry["x"], entry["y"]] == ids[entry["script"]], f"Unbound sign: {entry}")
    slots = [entry["id"] for entry in living["trainers"]]
    flags = Counter(obj[-1] for event in events.values() for obj in event[0])
    require(set(slots) == set(range(979, 1201)) and len(slots) == 229
            and all(slots.count(e["id"]) == 1 + e["double"] for e in living["trainers"])
            and not any(obj[7] for obj in events[ROUTE][0])
            and all(flags[entry["flag_id"]] == 1 for entry in living["pickups"]),
            "Trainer slots or pickup flags collide")
    add(checks, "Linked trainer IDs, pickup flags, civilian templates, and sign bindings agree with staging",
        trainers=len(slots), pickups=len(living["pickups"]), civilians=len(living["actors"]), signs=len(living["signs"]))
    require(living["fly_flags"].keys() >= set(VISITS)
            and not set(living["fly_flags"].values()).intersection(row["flag_id"] for row in living["pickups"]),
            "Pickup IDs overlap the staged Fly visit flags")
    add(checks, "Linked trainers and pickups occupy their intended surfaces and use separate Fly-independent flags",
        swimmers=sum(row["graphics_id"].removeprefix("OBJ_EVENT_GFX_") in SWIMMERS for row in living["trainers"]),
        fly_flags=len(living["fly_flags"]))


def native_flag(game, flag):
    ids = game.symbols
    scratch = ids["gStringVar4"] + 512  # Same script buffer as run_fixture.
    var_result = 0x800D
    set_result = struct.Struct("<BHHB")
    unset = set_result.pack(ids["SCR_OP_SETVAR"], var_result, 0, ids["SCR_OP_END"])
    taken = set_result.pack(ids["SCR_OP_SETVAR"], var_result, 1, ids["SCR_OP_END"])
    check = struct.Struct("<BHBBI")
    game.run_fixture(check.pack(ids["SCR_OP_CHECKFLAG"], flag, ids["SCR_OP_GOTO_IF"], 1,
                                scratch + check.size + len(unset)) + unset + taken)
    return bool(game.read("gSpecialVar_Result", 16))


def defeated(game, opponent):
    slot = opponent - 880
    return bool(game.record()[512 + 128 * KANTO + slot // 8] & (1 << (slot % 8)))


def clear_gym_floor(game, trainers):
    # The leader and counter fixtures stand in ordinary challengers' sight.
    # Start these scenes after clearing the floor, without setting badge or story flags.
    for row in trainers:
        if row["map"].endswith(("_GYM", "_DOJO")) and 979 <= row["id"] <= 1200:
            game.run_fixture(struct.pack("<BH", game.symbols["SCR_OP_SETTRAINERFLAG"], row["id"]))
            require(defeated(game, row["id"]), "Ordinary trainer flag fixture failed")


def position_for(game, entry):
    x, y = entry["approach"]
    facing = DIRECTIONS[entry["x"] - x, entry["y"] - y]
    game.at((entry["map"], x, y, facing))


def route_fight(game, shot, out, trainer, target, *, sight=False):
    route = trainer["map"].removeprefix("MAP_").lower()
    suffix = f"{sum(mask.bit_count() for mask in game.badges())}-badges"
    if sight:
        x, y = trainer["approach"]
        # Approach James from the north, outside his four-tile line of sight.
        require((trainer["id"], x, y) == (1139, 33, 6), "Route 3 sight fixture changed")
        game.warp(trainer["map"], x, y - 1)
        key = DOWN
    else:
        position_for(game, trainer)
        key = A
    game.prepare_campaign_party()
    capture_pages(game, shot, out, f"{route}-intro-{suffix}", trainer["script"] + "_Intro", key=key)
    game.wait(lambda: game.callback("CB2_InitBattle"), f"{route} native battle", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == trainer["id"], f"{route} loaded the wrong trainer")
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, f"{route} lead sent out", 4800, A)
    levels = [game.party(i, enemy=True)[84] for i in range(trainer["party_size"])]
    expected = [max(1, target - min(3, offset)) for offset in range(len(levels) - 1, -1, -1)]
    require(levels == expected, f"{route} trainer scaled to {levels}, expected {expected}")
    picture(shot, out, f"{route}-battle-{suffix}")
    # Short defeat lines can end before byte 16. Match the entire literal,
    # excluding the terminator and converting battle speech's nonbreaking spaces.
    literal = game.gba.read(game.symbols[trainer["script"] + "_Defeat"], 160)
    defeat, end, _ = literal.partition(b"\xff")
    require(end and defeat, f"{route} missing or unterminated defeat text")
    defeat = defeat.replace(b"\x00", b"\x39")
    game.wait(lambda: defeat in game.gba.read(game.symbols["gDisplayedStringBattle"], 160),
              f"{route} trainer defeat dialogue", 12000, A)
    game.gba.step(40)
    picture(shot, out, f"{route}-defeat-{suffix}")
    game.settle(f"{route} trainer defeat", 12000)
    require(game.read("gBattleOutcome", 8) == 1 and defeated(game, trainer["id"]), "Kanto trainer defeat was not saved")
    capture_field_dialogue(game, shot, out, f"{route}-after-{suffix}", trainer["script"] + "_After")
    return levels


def warp_near(game, data, entry):
    grid = grid_for(game, data, entry["map"])
    target = entry["x"], entry["y"]
    for xy in sorted(neighbors(target)):
        if grid_cell_walkable(grid, *xy):
            game.warp(entry["map"], *xy)
            return
    raise ValueError(f"No live approach to {entry['map']} {target}")


def capture_entry(game, data, shot, out, entry, name, text=None):
    warp_near(game, data, entry)
    if "local_id" in entry:
        actor = face_resident(game, data, entry["map"], entry["local_id"], (entry["x"], entry["y"]))
        require(struct.unpack_from("<H", actor, 4)[0] == game.symbols[entry["graphics_id"]], f"{name}: wrong live sprite")
    else:
        face_target(game, data, entry["map"], (entry["x"], entry["y"]))
    if entry["map"] == "MAP_ROUTE5_POKEMON_DAY_CARE" and "HorizonM5_DayCare" in game.symbols:
        # M5 routes both regions to the same native Day Care attendant.
        widths = capture_pages(game, shot, out, name, "Route117_PokemonDayCare_Text_WouldYouLikeUsToRaiseAMon", key=A)
        game.yes("decline Route 5 Day Care deposit", accept=False)
        game.settle("Route 5 Day Care attendant")
        return widths
    return capture_field_dialogue(game, shot, out, name, text or entry["script"] + "_Text")


def tour(game, data, shot, out, living, campaign, checks):
    game.warp("MAP_PALLET_TOWN", 8, 16)
    face_resident(game, data, "MAP_PALLET_TOWN", 1 + next(
        i for i, obj in enumerate(map_events(data, game.symbols, "MAP_PALLET_TOWN")[0])
        if obj[-2] == game.symbols["HorizonM8_PalletGardener"]), (8, 15))
    capture_field_dialogue(game, shot, out, "01-pallet-gardener", "HorizonM8_Text_PalletGardener")
    face_target(game, data, "MAP_PALLET_TOWN", (16, 16))
    capture_field_dialogue(game, shot, out, "01-pallet-lab-sign", "HorizonM8_Text_OakLabSign")
    add(checks, "Pallet's M8.2 gardener and lab sign render in the live field")

    residents, signs = defaultdict(list), defaultdict(list)
    for entry in living["actors"]:
        residents[entry["map"]].append(entry)
    for entry in living["signs"]:
        signs[entry["map"]].append(entry)
    for number, name in enumerate(("ROUTE1", *TOWNS), 2):
        map_id = "MAP_" + name
        slug = f"{number:02d}-" + name.lower().replace("_", "-")
        widths = capture_entry(game, data, shot, out, residents[map_id][-1 if name == "LAVENDER_TOWN" else 0], slug + "-resident")
        grid = grid_for(game, data, map_id)
        sign = next(row for row in signs[map_id] if any(grid_cell_walkable(grid, *p)
                                                       for p in neighbors((row["x"], row["y"]))))
        sign_widths = capture_entry(game, data, shot, out, sign, slug + "-sign")
        add(checks, f"{name.replace('_', ' ').title()} resident and sign render in the live field",
            resident_px=widths, sign_px=sign_widths)
    for name, slug in ADAPTED.items():
        row = residents["MAP_" + name][1 if name == "FUCHSIA_CITY_GYM" else 0]
        widths = capture_entry(game, data, shot, out, row, slug)
        add(checks, f"{slug.replace('-', ' ').title()} explains the adapted location", line_px=widths)
    for name, slug in (("MAP_ROUTE5_POKEMON_DAY_CARE", "route5-day-care"),
                       ("MAP_SAFFRON_CITY_DOJO", "saffron-dojo-instructor")):
        capture_entry(game, data, shot, out, residents[name][0], slug)
    for name, pos, slug in (("MAP_SILPH_CO_1F", (30, 1), "silph-co-lobby-directory"),
                            ("MAP_SILPH_CO_4F", (29, 1), "silph-co-4f-directory")):
        entry = next(row for row in signs[name] if (row["x"], row["y"]) == pos)
        capture_entry(game, data, shot, out, entry, slug)
    add(checks, "The Day Care and Dojo residents and two Silph fixtures render their own dialogue")

    technician = residents["MAP_POWER_PLANT"][0]
    power = campaign["flags"]["POWER"]
    director = campaign["actors"]["Director"]
    require(not game.flag(KANTO, power), "Power Plant is already repaired")
    capture_entry(game, data, shot, out, technician, "power-plant-before-repair", technician["script"] + "_BackupText")
    game.campaign_actor(director)
    game.gba.press(A)
    game.settle("Director reports the Machine Part theft")
    game.campaign_interact(("MAP_CERULEAN_CITY_GYM", 5, 10, UP), "Machine Part pickup")
    game.campaign_actor(director)
    game.gba.press(A)
    game.settle("Director repairs the generator")
    require(game.flag(KANTO, power), "Director did not restore power")
    capture_entry(game, data, shot, out, technician, "power-plant-after-repair", technician["script"] + "_Repaired_Text")
    add(checks, "The Power Plant technician changes dialogue after the native Machine Part repair")

    guards = [row for row in residents["MAP_ROUTE23"] if row["graphics_id"] == "OBJ_EVENT_GFX_MAN_4"]
    require(len(guards) == 7, "Route 23 is missing uniformed badge guards")
    capture_entry(game, data, shot, out, min(guards, key=lambda row: row["y"]), "route23-uniformed-badge-guard")
    add(checks, "All seven Route 23 badge guards have the linked uniformed sprite", guards=len(guards))

    for name in ("MAP_ROUTE19", "MAP_ROUTE20"):
        swimmer = next(row for row in living["trainers"] if row["map"] == name and row["graphics_id"].endswith(("SWIMMER_M", "SWIMMER_F")))
        # Stage the camera beside the swimmer, outside the battle sight line.
        camera = swimmer["x"] - 2, swimmer["y"]
        require(behavior_at(grid_for(game, data, name), camera) in WATER, f"{name}: camera is outside the water")
        game.warp(name, *camera)
        game.surf_checkpoint()
        actor = live_object(game, swimmer["local_id"])
        require(game.field_state()["mode"] == 8 and actor
                and struct.unpack_from("<H", actor, 4)[0] == game.symbols[swimmer["graphics_id"]]
                and game.attribute((swimmer["x"], swimmer["y"])) & 0xFF in WATER,
                f"{name}: swimmer did not spawn on water")
        picture(shot, out, name.removeprefix("MAP_").lower() + "-swimmer-on-water")
        # A room without water resets the Surf avatar before other captures.
        game.warp("MAP_PALLET_TOWN", 8, 16)
    add(checks, "Route 19 and Route 20 swimmers spawn on water beside the Surf avatar")

    warden = "MAP_FUCHSIA_CITY_WARDENS_HOUSE"
    warden_sign = signs[warden][0]
    capture_entry(game, data, shot, out, warden_sign, "fuchsia-wardens-house-sign")
    boulder = live_object(game, 2)
    require(boulder and struct.unpack_from("<H", boulder, 4)[0] == game.symbols["OBJ_EVENT_GFX_PUSHABLE_BOULDER"],
            "The Warden's House did not spawn its native boulder")
    add(checks, "Fuchsia Warden's House renders a field-action notice and its native Strength boulder")

    walker = next(row for row in residents[ROUTE] if "WANDER" in row["movement_type"])
    warp_near(game, data, walker)
    visited = set()
    for _ in range(60):
        obj = live_object(game, walker["local_id"])
        require(obj, "Route 1 walker despawned during its idle loop")
        x, y = struct.unpack_from("<hh", obj, 0x10)
        visited.add((x - 7, y - 7))
        game.gba.step(10)
    require(len(visited) > 1 and all(abs(x - walker["x"]) <= walker["movement_range_x"]
                                    and abs(y - walker["y"]) <= walker["movement_range_y"] for x, y in visited),
            "Route 1 walker did not wander within its safe movement bounds")
    add(checks, "Route 1 civilian wanders within its reserved movement range", tiles=sorted(visited))


def save_route(private, ids, out, living, campaign):
    trainer = next(row for row in living["trainers"] if row["id"] == 1139)
    item = next(row for row in living["pickups"] if row["item"] == "ITEM_POTION"
                and row["map"] in (ROUTE, "MAP_VIRIDIAN_FOREST"))
    game, shot = open_game(private, ids)
    checks = []
    try:
        game.new_game(KANTO)
        game.at(PROFESSORS[KANTO])
        game.starter_menu(KANTO, 0)
        # Preserve the route trainer tests while isolating the camera and
        # dialogue tour from unrelated wild encounters.
        train(game)
        game.run_fixture(struct.pack("<BHH", ids["SCR_OP_SETVAR"], VAR_REPEL_STEP_COUNT, 32767))
        clear_gym_floor(game, living["trainers"])
        tour(game, private.read_bytes(), shot, out, living, campaign, checks)
        for suffix, masks, target in (("0-badges", [0, 0, 0, 0], 5), ("8-badges", [0xFF, 0, 0, 0], 37),
                                      ("16-badges", [0xFF, 0, 0xFF, 0], 47)):
            _set_hzsv_badges(game, masks)
            # Three independent career states use the same native trainer.
            if defeated(game, trainer["id"]):
                ax, ay = trainer["approach"]
                game.warp(trainer["map"], ax, ay - 1)
                game.run_fixture(struct.pack("<BH", ids["SCR_OP_CLEARTRAINERFLAG"], trainer["id"]))
            levels = route_fight(game, shot, out, trainer, target, sight=True)
            add(checks, f"Route 3 trainer levels follow T at {suffix.replace('-', ' ')}", levels=levels)
        route3 = next(row for row in living["trainers"] if row["id"] == 1141)
        levels = route_fight(game, shot, out, route3 | {"approach": (26, 4)}, 47)
        add(checks, "Route 3 trainer applies the support offset and ace T at 16 badges", levels=levels)

        position_for(game, item)
        require(live_object(game, item["local_id"]) and not native_flag(game, item["flag_id"]), "Kanto Potion pickup missing before collection")
        before = game.item_count(ids["POCKET_ITEMS"], ids[item["item"]])
        picture(shot, out, "kanto-potion-ball")
        game.gba.press(A)
        game.wait(lambda: game.task("Task_DrawFieldMessage") is not None, "native item pickup message", 1800)
        game.wait(lambda: game.task("Task_DrawFieldMessage") is None, "finished pickup text", 1800)
        picture(shot, out, "kanto-potion-received")
        game.settle("Kanto Potion pickup", 3600)
        quantity = game.item_count(ids["POCKET_ITEMS"], ids[item["item"]])
        require(quantity == before + 1, f"Potion count after pickup is {quantity}, expected {before + 1}")
        require(not live_object(game, item["local_id"]), "The collected item ball did not disappear")
        require(native_flag(game, item["flag_id"]), "The collected item ball did not set its native hide flag")
        picture(shot, out, "kanto-potion-collected")
        add(checks, "Native item pickup gives one Potion and immediately hides the object", quantity=quantity)
        snapshot = native_save(game)
        return checks, dict(snapshot=snapshot, quantity=quantity, pid=os.getpid()), trainer, item
    finally:
        game.gba.close()


def continue_route(private, ids, out, info, trainer, item):
    require(os.getpid() != info["pid"], "Continue reused the process that wrote the save")
    game, shot = open_game(private, ids)
    checks = []
    try:
        saved = flash_hzsv(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES], info["snapshot"]["save_counter"])
        state = Game.continue_game(game)
        require(game.map_is(item["map"]) and state["hzsv"] == saved.hex() == info["snapshot"]["hzsv"],
                "Cold Continue loaded the wrong native FLASH generation or HZSV")
        require(not live_object(game, item["local_id"]) and native_flag(game, item["flag_id"])
                and game.item_count(ids["POCKET_ITEMS"], ids[item["item"]]) == info["quantity"], "Cold Continue lost the pickup")
        game.gba.step(30)
        picture(shot, out, "kanto-cold-potion-stays-collected")
        add(checks, "A second process cold Continues with the Potion and its item ball hidden")
        require(defeated(game, trainer["id"]), "Cold Continue lost the Kanto route trainer defeat")
        position_for(game, trainer)
        capture_field_dialogue(game, shot, out, "route3-cold-trainer-chatter", trainer["script"] + "_After")
        add(checks, "A second process cold Continues with the trainer defeated and its post-battle dialogue")
        return checks
    finally:
        game.gba.close()


def fly_snapshot(game, living):
    return {name: _read_flag(game, flag) for name, flag in living["fly_flags"].items()}


def save_fly_visits(private, ids, living):
    game, _ = open_game(private, ids)
    try:
        game.new_game(JOHTO)
        game.warp("MAP_JOHTO_NEW_BARK_TOWN", 10, 10)
        require(native_flag(game, living["fly_flags"][VISITS[0]])
                and not native_flag(game, living["fly_flags"][VISITS[1]]),
                "Only the New Bark Fly flag should be set before visiting Pallet")
        game.at(PROFESSORS[JOHTO])
        game.starter_menu(JOHTO, 0)
        game.warp("MAP_PALLET_TOWN", 8, 16)
        require(all(native_flag(game, living["fly_flags"][name]) for name in VISITS),
                "The town transition did not record both Fly visits")
        require(not any(native_flag(game, row["flag_id"]) for row in living["pickups"]),
                "A Fly visit set a Kanto pickup hide flag before Save")
        return native_save(game), fly_snapshot(game, living), os.getpid()
    finally:
        game.gba.close()


def collect_after_fly_continue(private, ids, out, living, save, expected_fly, previous_pid):
    require(os.getpid() != previous_pid, "Fly visit Continue reused the saving process")
    game, shot = open_game(private, ids)
    try:
        state = Game.continue_game(game)
        require(game.map_is("MAP_PALLET_TOWN") and state["hzsv"] == save["hzsv"]
                and state["save_counter"] == save["save_counter"], "Cold Continue lost the Fly visit save")
        require(fly_snapshot(game, living) == expected_fly and all(expected_fly[name] for name in VISITS),
                "New Bark and Pallet Fly flags did not survive cold Continue")
        checks = []
        data = private.read_bytes()
        # Isolate native pickups from the new sight cones on the same maps.
        pickup_maps = {item["map"] for item in living["pickups"]}
        for tid in sorted({r["id"] for r in living["trainers"] if r["map"] in pickup_maps}):
            game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETTRAINERFLAG"], tid))
        for item in living["pickups"]:
            if item["map"] == "MAP_FUCHSIA_CITY_WARDENS_HOUSE":
                # Push from the entrance side before facing the guarded candy.
                game.authorize_strength()
                game.at((item["map"], 10, 6, RIGHT))
                game.use_strength()
                game.walk_boulder_route("R")
                require(game.tile() == (11, 6) and game.object_tile(2) == (12, 6), "Warden's boulder did not move")
                game.face_for_step(UP)
            elif item["map"] == "MAP_ROUTE21_SOUTH":
                coast = "MAP_CINNABAR_ISLAND"
                game.warp(coast, 5, 1)
                cross_into(game, data, coast, item["map"])
                walk_to(game, data, item["map"], tuple(item["approach"]))
                face_target(game, data, item["map"], (item["x"], item["y"]))
                require(game.field_state()["mode"] == 1, "Route 21 South's beach pickup required Surf")
                picture(shot, out, "route21-south-beach-pickup")
                add(checks, "Route 21 South's beach pickup is reachable on foot from Cinnabar")
            else:
                position_for(game, item)
            require(live_object(game, item["local_id"]) and not native_flag(game, item["flag_id"]),
                    f"{item['map']}: a pickup is missing after the Fly visits")
            label = {"MAP_VIRIDIAN_FOREST": "fly-cold-forest-pickup-visible",
                     "MAP_SEAFOAM_ISLANDS_B2F": "fly-cold-seafoam-b2f-pickup-visible"}.get(item["map"])
            if label:
                picture(shot, out, label)
            # Arrival itself can legitimately mark a town. Compare the entire
            # Fly bank immediately before and after each native pickup.
            before = fly_snapshot(game, living)
            name = item["item"]
            pocket = "TM_HM" if name.startswith("ITEM_TM") else "POKE_BALLS" if name.endswith("_BALL") else "ITEMS"
            quantity = game.item_count(ids["POCKET_" + pocket], ids[name])
            game.gba.press(A)
            game.settle(f"collect {item['map']} {item['item']}")
            require(not live_object(game, item["local_id"]) and native_flag(game, item["flag_id"]),
                    f"{item['map']} {item['item']}: native item collection did not hide the ball")
            require(fly_snapshot(game, living) == before, f"{item['map']}: pickup altered a Fly visit flag")
            # The 77-ball tour contains 38 distinct regular items in a 30-slot
            # pocket. Use up regular items after checking the actual delivery.
            if item.get("kind") == "v":
                require(game.item_count(ids["POCKET_" + pocket], ids[name]) == quantity + 1,
                        f"Missing {name} from {item['map']}")
                if pocket == "ITEMS":
                    game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids[name], 1))
        add(checks, "New Bark and Pallet Fly visits survive cold Continue with every Kanto pickup visible",
            pickups=len(living["pickups"]))
        add(checks, "Every native Kanto pickup leaves all regional Fly flags unchanged",
            fly_flags=len(living["fly_flags"]))
        return checks, native_save(game), fly_snapshot(game, living), os.getpid()
    finally:
        game.gba.close()


def continue_fly_pickups(private, ids, out, living, save, expected_fly, previous_pid):
    require(os.getpid() != previous_pid, "Collected pickups Continue reused the saving process")
    game, shot = open_game(private, ids)
    try:
        state = Game.continue_game(game)
        require(state["hzsv"] == save["hzsv"] and state["save_counter"] == save["save_counter"],
                "Cold Continue lost the collected pickups save")
        require(fly_snapshot(game, living) == expected_fly, "Collected pickups changed Fly flags across cold Continue")
        for item in living["pickups"]:
            approach = (10, 6) if item["map"] == "MAP_FUCHSIA_CITY_WARDENS_HOUSE" else item["approach"]
            game.warp(item["map"], *approach)
            require(native_flag(game, item["flag_id"]) and not live_object(game, item["local_id"]),
                    f"{item['map']}: collected pickup reappeared after cold Continue")
            if item["map"] == "MAP_VIRIDIAN_FOREST":
                picture(shot, out, "fly-cold-forest-pickup-stays-hidden")
        checks = []
        add(checks, "An independent cold Continue preserves all collected pickups and the complete Fly flag bank",
            pickups=len(living["pickups"]), fly_flags=len(expected_fly))
        return checks
    finally:
        game.gba.close()


def write_overlap_save(private, ids, entry):
    game, _ = open_game(private, ids)
    try:
        game.new_game(KANTO)
        game.at(PROFESSORS[KANTO])
        game.starter_menu(KANTO, 0)
        game.warp(entry["map"], entry["x"], entry["y"])
        return game.save_snapshot(), os.getpid()
    finally:
        game.gba.close()


def continue_overlap_save(private, ids, entry, snapshot, previous_pid, out, *, slug="route1"):
    require(os.getpid() != previous_pid, "Upgrade Continue reused the previous process")
    game, shot = open_game(private, ids)
    try:
        state = Game.continue_game(game)
        pos = entry["x"], entry["y"]
        require(game.map_is(entry["map"]) and game.tile() == pos and state["hzsv"] == snapshot["hzsv"]
                and state["save_counter"] == snapshot["save_counter"], "Upgrade Continue changed the native save")
        require(not live_object(game, entry["local_id"]), "New object spawned on top of a saved player")
        game.gba.step(30)
        kind = ("trainer" if "id" in entry else "tree" if entry["graphics_id"] == "OBJ_EVENT_GFX_CUTTABLE_TREE"
                else "resident" if "identity" in entry else "pickup")
        require(not live_object(game, entry["local_id"]), f"{kind} spawned while the player was still on its tile")
        picture(shot, out, f"{slug}-legacy-save-on-new-{kind}-tile")
        x, y = entry["approach"]
        if kind == "trainer":
            # Step sideways so the guard against an overlapping object is
            # exercised without walking straight into the trainer's sight.
            grid = grid_for(game, private.read_bytes(), entry["map"])
            x, y = next(p for p in sorted(neighbors(pos) - {(x, y)}) if grid_cell_walkable(grid, *p))
        game.field_step({(0, -1): "U", (0, 1): "D", (-1, 0): "L", (1, 0): "R"}[x - pos[0], y - pos[1]], None)
        actor = live_object(game, entry["local_id"])
        require(game.tile() == (x, y) and actor and struct.unpack_from("<hh", actor, 0x10) == (pos[0] + 7, pos[1] + 7)
                and struct.unpack_from("<H", actor, 4)[0] == ids[entry["graphics_id"]],
                f"Saved player could not leave the new {kind} tile or the {kind} failed to spawn afterward")
        picture(shot, out, f"{slug}-legacy-{kind}-spawns-after-step")
    finally:
        game.gba.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--legacy-bundle", type=Path, help="published v1.0.0 M5 bundle for the new-object overlap test")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit-only", action="store_true", help="audit the linked ROM without emulator captures")
    parser.add_argument("--m83b", action="store_true", help="also audit and capture the Kanto campaign")
    parser.add_argument("--story-out", type=Path, help="directory for M8.3b story verification")
    args = parser.parse_args()
    rom, receipt = release(args.bundle, "m5")
    world = receipt["conversion"]["m5_world"]
    campaign = receipt["conversion"]["m4_kanto"]["campaign"]
    living = active_living(world)
    elf = rom.with_suffix(".elf").read_bytes()
    fields = (*world["kanto_living"]["pickups"], *living["actors"], *living["trainers"], *living["pickups"], *living["signs"])
    required = EXTRA | SYMBOLS | set(world["kanto_polish_obj_palette_budget"]) | set(living["text_labels"]) | {
        value for row in fields for key, value in row.items() if key in ("script", "graphics_id", "item")
    } | {"gObjectEventGraphicsInfoPointers", "OBJ_EVENT_GFX_HORIZON_CYNTHIA", "OBJ_EVENT_GFX_PUSHABLE_BOULDER", "POCKET_ITEMS",
         "POCKET_POKE_BALLS", "POCKET_TM_HM", "HorizonM8_PalletGardener", "HorizonM8_Text_PalletGardener", "HorizonM8_Text_OakLabSign",
         "SCR_OP_SETTRAINERFLAG", "SCR_OP_CLEARTRAINERFLAG", "SCR_OP_CHECKFLAG", "SCR_OP_GOTO_IF",
         "SCR_OP_SETVAR", "SCR_OP_END", "SCR_OP_REMOVEITEM", "gSpecialVar_Result"}
    # The Johto Route 28 link also appears in Kanto's palette inventory.
    required.update(r["item"] for r in world.get("johto_items", {}).get("visible", ())
                    if r["map"] in world["kanto_polish_obj_palette_budget"])
    required.update(row["script"] + "_" + phase for row in world["kanto_parity"]["actors"]
                    for phase in row["dialogue"])
    if b"HorizonM5_DayCare\0" in elf:
        required.update({"HorizonM5_DayCare", "Route117_PokemonDayCare_Text_WouldYouLikeUsToRaiseAMon"})
    ids = symbols(rom) | elf_symbols(elf, required)
    checks = []
    audit_rom(rom.read_bytes(), elf, ids, world, checks)
    if not args.audit_only:
        args.out.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="horizon-m83-verify-") as temporary:
            private = Path(temporary) / ROM_NAME
            shutil.copyfile(rom, private)
            live, info, trainer, item = fresh_process(save_route, private, ids, args.out, living, campaign)
            checks.extend(live)
            checks.extend(fresh_process(continue_route, private, ids, args.out, info, trainer, item))
            fly = Path(temporary) / "fly.gba"
            shutil.copyfile(rom, fly)
            visits = fresh_process(save_fly_visits, fly, ids, living)
            live, *collected = fresh_process(collect_after_fly_continue, fly, ids, args.out, living, *visits)
            checks.extend(live)
            checks.extend(fresh_process(continue_fly_pickups, fly, ids, args.out, living, *collected))
            if args.legacy_bundle:
                legacy, legacy_receipt = release(args.legacy_bundle, "m5")
                require(legacy_receipt["sha256"][ROM_NAME] == LEGACY_SHA, "Expected the published v1.0.0 build")
                legacy_ids = symbols(legacy)
                for kind, entry in (("pickup", item), ("trainer", trainer)):
                    overlap = Path(temporary) / f"overlap-{kind}.gba"
                    shutil.copyfile(legacy, overlap)
                    snapshot, pid = fresh_process(write_overlap_save, overlap, legacy_ids, entry)
                    shutil.copyfile(rom, overlap)
                    fresh_process(continue_overlap_save, overlap, ids, entry, snapshot, pid, args.out)
                    add(checks, f"A v1.0.0 save on a new {kind} tile can move before the {kind} spawns")
        (args.out / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
    print(f"M8.3a: {len(checks)} passed, 0 failed", flush=True)
    if args.m83b:
        from gba_m83b_verify import OUT as STORY_OUT, run as run_story

        run_story(rom, receipt, args.story_out or STORY_OUT, audit_only=args.audit_only,
                  legacy_bundle=args.legacy_bundle)


if __name__ == "__main__":
    main()
