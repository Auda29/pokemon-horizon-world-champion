#!/usr/bin/env python3
"""Audit the linked Sinnoh living world and play its interactions in libmGBA."""

import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba.johto_living_m5 import SIGN_FACING, footprint
from ds_to_gba.kanto_living_m5 import DIRECTIONS as STEP_DELTAS, neighbors, point
from ds_to_gba.sinnoh_living_m5 import (
    BLOCKED_TEXT, FIRST_PERSON_SIGN, LAND, NEUTRAL, PLACEHOLDER, ROWANS_LAB_PLAQUE, SWIMMERS, WATER,
)
from ds_to_gba.sinnoh_reach_m5 import EntranceAudit, STRENGTH_BOULDERS
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, KANTO, SINNOH
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m5_verify import EXTRA, TARGETS, ROM_NAME, add, dialogue_bytes, dialogue_lines, live_object, open_game, release, require
from gba_m56_playtest import (
    _elf_symbols, _read_flag, _set_hzsv_badges, _set_hzsv_field_actions, _set_hzsv_story_flag, load_rom_grid,
    parse_all_elf_map_symbols,
)
from gba_m83_verify import DIRECTIONS, GLYPHS, MOVEMENT, ROM_START, before_items, behavior_at, continue_overlap_save, unpack
from gba_m84_verify import defeat_bits, field_pose, flag_states, linked_pickup_counts, set_flags, write_overlap
from gba_m8_verify import (
    LEGACY_SHA, SYMBOLS, OpeningGame, capture_field_dialogue, capture_pages, face_resident, object_gfx,
    picture, prepare_guest, sail_to_guest, visit_sinnoh_opening,
)
from gba_m9_verify import event_flag
from gba_save_restart_test import Game, elf_symbols


OUT = Path(__file__).resolve().parents[1] / ".local/artifacts/m8_5a"
PREFIX = "MAP_SINNOH_"
ROUTE = PREFIX + "ROUTE_202"
VICTORY_ROAD_2F = PREFIX + "VICTORY_ROAD_2F"
TOWNS = (
    "TWINLEAF_TOWN", "SANDGEM_TOWN", "JUBILIFE_CITY", "OREBURGH_CITY", "FLOAROMA_TOWN", "ETERNA_CITY",
    "HEARTHOME_CITY", "SOLACEON_TOWN", "VEILSTONE_CITY", "PASTORIA_CITY", "CELESTIC_TOWN",
    "CANALAVE_CITY", "SNOWPOINT_CITY", "SUNYSHORE_CITY", "POKEMON_LEAGUE",
)


class LinkedMaps:
    def __init__(self, rom, elf, ids):
        self.rom = rom
        self.elf = elf
        self.groups = ids["gMapGroups"]
        self.ids = parse_all_elf_map_symbols(elf) | {k: v for k, v in ids.items() if k.startswith("MAP_")}

    def header(self, name):
        group, number = divmod(self.ids[name], 256)
        group_ptr, = unpack(self.rom, "<I", self.groups + group * 4)
        return unpack(self.rom, "<I", group_ptr + number * 4)[0]

    def rows(self, name):
        header = self.header(name)
        events, _, connection = unpack(self.rom, "<III", header + 4)
        no, nw, nc, nb, op, wp, cp, bp = unpack(self.rom, "<BBBBIIII", events)
        objects = [unpack(self.rom, "<BHxhhBBBxHHIH2x", op + i * 24) for i in range(no)]
        warps = [unpack(self.rom, "<hhBBBB", wp + i * 8) for i in range(nw)]
        coords = [unpack(self.rom, "<hhBxHH", cp + i * 16) for i in range(nc)]
        signs = [unpack(self.rom, "<hhxB2xI", bp + i * 12) for i in range(nb)]
        borders = []
        if connection:
            size, table = unpack(self.rom, "<iI", connection)
            for i in range(size):
                direction, offset, group, number = unpack(self.rom, "<B3xiBB", table + i * 12)
                if direction in range(1, 5):
                    borders.append((("down", "up", "left", "right")[direction - 1], offset, group * 256 + number))
        return objects, warps, coords, signs, borders

    @lru_cache(maxsize=64)
    def grid(self, packed):
        return load_rom_grid(self.rom, self.groups, packed)[:6]


def object_cells(row):
    x, y, radius = row[2], row[3], row[6]
    return footprint((x, y), radius & 15, radius >> 4)


def species_symbol(name):
    return "SPECIES_" + name.upper().replace(" ", "_")


def audit_parties(rom, elf, ids, trainers):
    # ARM layouts from include/data.h. The normal trainer bank follows the
    # easy bank and stores the party pointer at byte 8.
    trainer_size, mon_size = 52, 36
    size = next(size for name, _, size, _ in _elf_symbols(elf) if name == "gTrainers")
    bank_bytes, remainder = divmod(size, 3)
    require(not remainder and not bank_bytes % trainer_size, "Unexpected linked trainer table ABI")
    normal = ids["gTrainers"] + bank_bytes
    for row in trainers:
        entry = normal + row["id"] * trainer_size
        party, = unpack(rom, "<I", entry + 8)
        count = (rom[entry - ROM_START + 30] >> 5) & 7
        expected = [ids[species_symbol(mon)] for mon in row["team"]]
        require(count == len(expected), f"{row['name']}: linked party length changed")
        for i, species in enumerate(expected):
            actual, level = unpack(rom, "<H4xB", party + i * mon_size + 20)
            require(actual == species and 1 <= actual <= 493 and level == 5,
                    f"{row['name']}: invalid linked base species or level")


def palette_count(rom, ids, objects):
    variable = ids["OBJ_EVENT_GFX_HORIZON_CYNTHIA"] + 2
    tags = set()
    for _, gfx, *_ in objects:
        if gfx & 0x4000 or variable <= gfx < variable + 16:
            tags.add(gfx)
            continue
        info, = unpack(rom, "<I", ids["gObjectEventGraphicsInfoPointers"] + gfx * 4)
        require(info, f"Unlinked Emerald overworld sprite ID {gfx:#x}")
        palette, = unpack(rom, "<H", info + 2)
        if palette not in (0xFFFF, 0x11FF):
            tags.add(palette)
    return 6 + len(tags)


def linked_text(rom, ids, label):
    start = ids[label] - ROM_START
    data, end, _ = rom[start:start + 512].partition(b"\xff")
    require(end and data, f"{label}: missing linked dialogue terminator")
    return dialogue_lines(data)


def audit_text(rom, ids, living, checks):
    widths_at = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    widths = rom[widths_at:widths_at + 256]
    signs = {entry["script"] + "_Text" for entry in living["signs"]}
    glyphs = GLYPHS | {0x06: "É"}
    maximum = 0
    for label in living["text_labels"]:
        rows = linked_text(rom, ids, label)
        require(all(row and all(c in glyphs for c in row) for row in rows), f"{label}: invalid Sinnoh text glyph")
        value = " ".join("".join(glyphs[c] for c in row) for row in rows)
        require(not BLOCKED_TEXT.search(value), f"{label}: Sinnoh canon conflict")
        if label in signs:
            require(not FIRST_PERSON_SIGN.search(value), f"{label}: fixture uses first-person dialogue")
        maximum = max(maximum, *(sum(widths[c] for c in row) for row in rows))
    for label, staged_width in living["legacy_widths"].items():
        limits = []
        for row in linked_text(rom, ids, label):
            # The gift script buffers one of eight field-action item names or
            # Rare Candy. Staging measures the longest of those native names.
            count = row.count(b"\xfd\x02")
            clean = row.replace(b"\xfd\x02", b"")
            require(b"\xfd" not in clean and (not count or label == "HorizonSinnoh_GiftReceivedText"),
                    f"{label}: unmeasured linked string substitution")
            limits.append(sum(widths[c] for c in clean) + count * living["gift_name_width"])
        require(max(limits) == staged_width <= 208, f"{label}: linked/staged width mismatch {limits}")
        maximum = max(maximum, *limits)
    require(maximum == living["max_line_px"] <= 208, f"Linked Sinnoh text width is {maximum}px")
    add(checks, "New and existing linked Sinnoh dialogue fit the native Latin font",
        new_labels=len(living["text_labels"]), legacy_labels=len(living["legacy_widths"]), max_line_px=maximum)


def linked_reach(maps, name, rows, grids, original_count, old_ranges, new_signs, strength_graphics, checks, moved):
    objects, warps, coords, signs, borders = rows
    base = {}
    added = set()
    for row in objects:
        lid, _, x, y, _, _, radius, *_ = row
        actual = object_cells(row)
        if lid <= original_count:
            rx, ry = old_ranges.get(lid, (radius & 15, radius >> 4))
            base[lid] = footprint((x, y), rx, ry)
            added.update(actual - base[lid])
        else:
            added.update(actual)
    originals = objects[:original_count]
    boulders = {(row[2], row[3]) for row in originals if row[1] in strength_graphics}
    entrances = [(x, y) for x, y, *_ in warps]
    connections = [(direction, offset, maps.grid(target)) for direction, offset, target in borders]
    interactions = [((x, y), SIGN_FACING[kind] if kind < len(SIGN_FACING) else None)
                    for x, y, kind, value in signs if ((x, y), value) not in new_signs]
    triggers = [(x, y) for x, y, *_ in coords]
    flags = {row[0]: row[-1] for row in originals if row[-1]}
    audit = EntranceAudit(grids, entrances, connections, base, interactions, triggers, flags=flags, boulders=boulders)
    if moved:
        before = EntranceAudit(grids, entrances, connections, base | moved, interactions, triggers,
                               flags=flags, boulders=boulders)
        # Clearing both Meadow doors, the Gym and Windworks adds directed
        # walks. Keep the per-entrance subset checks below as well as counts.
        pairs, interactions_gained = {
            "MAP_SINNOH_FLOAROMA_TOWN": (52, 12),
            "MAP_SINNOH_PASTORIA_CITY": (32, 14),
            "MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE": (12, 2),
        }.get(name, (0, 0))
        expected = before.stats.copy()
        expected["directed_pairs"] += pairs
        expected["baseline_interactions"] += interactions_gained
        require(audit.stats == expected, f"{name}: expected {expected} after relocation, got {audit.stats}")
        for (_, _, cleared, old_cases), (occupied, _, _, new_cases) in zip(before.baseline, audit.baseline, strict=True):
            for source, (old_exits, old_targets, old_walk) in old_cases.items():
                exits, targets, walk = new_cases[source]
                require(old_exits <= exits and old_targets.keys() <= targets.keys() and old_walk - occupied <= walk,
                        f"{name}: resident move restricted {source} in obstacle state {cleared}")
    reachable, loss = audit.compare(added)
    require(loss is None, f"{name}: linked placement removed directed access {loss}")
    if name == VICTORY_ROAD_2F:
        require(len(boulders) == 15 and len(added) == 2 and added.isdisjoint(audit.strength_tiles),
                f"{name}: expected 15 boulders and two added tiles outside the Strength corridors")
        add(checks, "Victory Road 2F linked placements preserve the Strength boulder corridors",
            boulders=len(boulders), reserved_tiles=len(audit.strength_tiles), placement_tiles=sorted(added))
    return reachable, audit.stats


def release_rows(maps, name, rows):
    """Check M9.4a additions before comparing the exact M8.5a entrance/obstacle census."""
    from ds_to_gba import sinnoh_m94_expansion as expansion
    if expansion.map_id(expansion.TEMPLE[0]) not in maps.ids:
        return rows
    objects, warps, coords, signs, borders = rows
    if "MAP_SINNOH_FIGHT_AREA" in maps.ids:
        if name == "MAP_SINNOH_SNOWPOINT_CITY":
            require(len(objects) == 6 and objects[-1][2:4] == (6, 57), "Snowpoint sailor moved")
            objects = objects[:-1]
            require(signs[-1][:3] == (7, 58, 2), "Missing south-facing ferry notice")
            signs = signs[:-1]
        elif name == expansion.map_id(expansion.HOUSE):
            require(len(objects) == 2 and objects[-1][0] == 2 and objects[-1][2:5] == (8, 3, 3)
                    and objects[-1][-1] == 0, "Eldritch bedside child moved")
            objects = objects[:-1]
        elif name == "MAP_SINNOH_VICTORY_ROAD_1F":
            require(warps[12:] == [(43, 32, 0, 0, 0x37, 0x54)], "Eastern cave exit changed")
            warps = warps[:12]
    if name == expansion.map_id(expansion.CITY):
        require(warps[5:] == [(16, 7, 0, 0, 0, 0x54), (17, 7, 0, 0, 0, 0x54)], "Temple doors changed")
        warps = warps[:5]
    elif name == expansion.map_id(expansion.SPRING):
        require(warps[2:] == [(23, 11, 0, 4, 6, 0x54)], "Turnback Cave entrance changed")
        warps = warps[:2] + [(23, 11, 0, 1, 0x55, 0x52)]
    elif name == expansion.map_id(expansion.TV):
        require(len(signs) == 1 and signs[0][:2] == (5, 1), "Missing haunted TV")
        signs = []
    elif name == expansion.map_id(expansion.SUMMIT):
        require([(row[0], row[2:4], row[-1]) for row in objects[12:]] ==
                [(i, enc.position, enc.hide) for i, enc in enumerate(expansion.ENCOUNTERS[3:5], 13)],
                "The two postgame encounters must follow the intact altar cast")
        objects = objects[:12]
    else:
        for room, enc in zip(expansion.LAKES, expansion.ENCOUNTERS):
            if name == expansion.map_id(room):
                require(objects[0][-1] == enc.hide, f"{room}: guardian visibility flag changed")
                objects = [objects[0][:-1] + (0,), *objects[1:]]
    return objects, warps, coords, signs, borders


# Exact M9.6 -> M9.7 differences among the original 355 Sinnoh maps. Preserve
# collision/elevation, the Route 222 gate arrow, script owners and local IDs.
M97_CELLS = {
    "MAP_SINNOH_HEARTHOME_CITY": {2672: (0x3230, 0x31CE)},
    "MAP_SINNOH_ROUTE_222": {2113: (0x324D, 0x3101), 2205: (0x3255, 0x305E), 2297: (0x325D, 0x3111)},
    "MAP_SINNOH_SUNYSHORE_CITY": {3224: (0x3291, 0x3079), 3434: (0x0690, 0x0469)},
}
M97_RESIDENTS = {
    "MAP_SINNOH_FLOAROMA_TOWN": {1: ((4, 3), (3, 4)), 2: ((5, 3), (6, 4))},
    "MAP_SINNOH_PASTORIA_CITY": {13: ((15, 27), (14, 27))},
    "MAP_SINNOH_SNOWPOINT_CITY": {5: ((17, 8), (18, 8))},
    "MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE": {1: ((21, 80), (20, 80))},
}

# Only these solid wall faces may acquire the laboratory's panel art.
# Tuple entries are (x, y, original block, replacement block).
M102_PANELS = {
    "MAP_SINNOH_GALACTIC_HQ_2F": [
        *((x, 2, 0x621, 0x6B8 + (x - 39) % 2) for x in range(39, 47)),
        (32, 18, 0x620, 0x6B8), (10, 19, 0x621, 0x6B9),
        (40, 13, 0x621, 0x6B8), (42, 11, 0x621, 0x6B9), (43, 11, 0x621, 0x6B8),
    ],
    "MAP_SINNOH_GALACTIC_HQ_3F": [(7, 19, 0x621, 0x6B8)],
    "MAP_SINNOH_GALACTIC_HQ_4F": [(22, 14, 0x621, 0x6B8), (2, 2, 0x621, 0x6B9)],
    "MAP_SINNOH_GALACTIC_HQ_CONTROL_ROOM": [
        (3, 4, 0x621, 0x6B9), (15, 4, 0x620, 0x6B8), (12, 5, 0x620, 0x6B9),
    ],
    "MAP_SINNOH_GALACTIC_HQ_LABORATORY": [
        (x + dx, 9, 0x619, 0x6B8 + dx) for x in (11, 18, 22, 26, 30) for dx in (0, 1)
    ],
}


def compare_baseline(maps, baseline, name, rows, original_count, actors, old_ranges, new_signs, grid):
    old_rows = baseline.rows(name)
    old_objects, old_warps, old_coords, old_signs, old_borders = old_rows
    objects, warps, coords, signs, borders = rows
    if name == "MAP_SINNOH_OLD_CHATEAU_BACK_MIDDLE_ROOM" and "MAP_SINNOH_SNOWPOINT_TEMPLE_1F" in maps.ids:
        cells = list(grid[2])
        require(cells[5:28:11] == [0x630, 0x403, 0x3336], "Incorrect TV fixture")
        cells[5:28:11] = [0x605, 0x60D, 0x332B]
        grid = grid[:2] + (type(grid[2])(cells),) + grid[3:]
    if "MAP_SINNOH_ROUTE228" in maps.ids:
        # Validate each M9.6 tile before comparing the entire released grid.
        edits = {}
        if name in M102_PANELS and b"HorizonM102_GalacticOrders\0" in maps.elf:
            edits.update({y * grid[0] + x: (old, new) for x, y, old, new in M102_PANELS[name]})
        if name in M97_CELLS and b"HorizonM5_Mart\0" in maps.elf:
            edits.update(M97_CELLS[name])
        # M12.1 repaired two directional stair landings and made the
        # seven Tower fall destinations safe to walk over.
        if name == PREFIX+"PASTORIA_CITY_OBSERVATORY_GATE_1F":
            edits[13] = (0x33FF, 0x321C)
        if name == PREFIX+"PASTORIA_CITY_OBSERVATORY_GATE_2F":
            edits.update({3+i: (0x613+i, 0x601) for i in range(3)})
            edits.update({12+i: (v, 0x600) for i, v in enumerate((0x61B, 0x321C, 0x61D))})
            edits[85] = (0x33FF, 0x3204)
        for floor, cells in enumerate(((128,), (162, 166), (139, 157), (142, 168)), 1):
            if name == f"{PREFIX}ROUTE_209_LOST_TOWER_{floor}F":
                edits.update({i: (0x33FC, 0x32E6) for i in cells})
        if name == "MAP_SINNOH_SNOWPOINT_CITY":
            edits[58*34+7] = (0x0641, 0x0403)
        if name == "MAP_SINNOH_DISTORTION_WORLD_GIRATINA_ROOM":
            edits.update({i: (v, 0x3607) for i, v in enumerate((0x3601, 0x3602, 0x343E, 0x3603, 0x3604), 1)})
        if name in {"MAP_SINNOH_ACUITY_CAVERN", "MAP_SINNOH_VERITY_CAVERN", "MAP_SINNOH_VALOR_CAVERN"}:
            y = 20 if name == "MAP_SINNOH_VALOR_CAVERN" else 12
            edits.update({(y+j)*31+15+i: (0x3201, 0x3211) for i in range(-2, 3) for j in range(-2, 3)
                          if abs(i)+abs(j) <= 3})
        if edits:
            cells = list(grid[2])
            for i, (old, new) in edits.items():
                require(cells[i] == new, f"{name}: unexpected metatile at index {i}")
                cells[i] = old
            grid = grid[:2] + (type(grid[2])(cells),) + grid[3:]
    old_grid = baseline.grid(baseline.ids[name])
    if "MAP_SINNOH_ROUTE228" in maps.ids and name == "MAP_SINNOH_POKEMON_LEAGUE":
        # Ever Grande has 192 secondary entries. The fixed-size grid reader
        # also sees the data following the bank, now four entries later.
        original = old_grid[4]
        require(grid[4] == original[:192] + (0,) * 4 + original[192:-4]
                and all((v & 1023) < 704 for v in grid[2]),
                "White Rock must append four unused slots after the intact League bank")
        grid = grid[:4] + (original, grid[5])
    if "MAP_SINNOH_ROUTE228" in maps.ids and grid != old_grid:
        # Route 228 clones bike behaviors into unused slots of Morti Mauville.
        # Neither the terrain nor any behavior used by a released map may move.
        secondary, previous = grid[4], old_grid[4]
        changed = {i+grid[5] for i,(a,b) in enumerate(zip(secondary, previous)) if a != b}
        unused = {988, 994, 996, 1001, 1002, 1008, 1009, 1010, 1016}
        # M12.1 cleared two former warp behaviors after relocating the
        # landings. Test for remaining uses on the actual linked grid. Match
        # the actual bank on both cartridges before allowing its one edit.
        def bank(cart, room):
            layout, = unpack(cart.rom, "<I", cart.header(room))
            return unpack(cart.rom, "<I", layout + 20)[0]
        for exemplar, tile in (("FUEGO_IRONWORKS_BUILDING", 1020), ("GRAND_LAKE_ROUTE_213_LOBBY", 1023)):
            if bank(maps, name) == bank(maps, PREFIX + exemplar):
                require(bank(baseline, name) == bank(baseline, PREFIX + exemplar)
                        and previous[tile-grid[5]] == 0x60 and secondary[tile-grid[5]] == 0,
                        name+" changed door behavior")
                unused = {tile}
        # M12.3 only recycles unplaced, normal-behaviour secondary slots.
        faces = {i for i in changed if secondary[i-grid[5]] == 0xEF and previous[i-grid[5]] == 0}
        require(faces.isdisjoint(v & 1023 for v in grid[2]), name+" existing tile redefined")
        changed -= faces
        require((changed == unused or not changed)
                and changed.isdisjoint(v & 1023 for v in maps.grid(maps.ids[name])[2])
                and all(secondary[i-grid[5]] == 0 for i in changed), name+" unexpected metatile change")
        grid = grid[:4]+(previous,grid[5])
    require(maps.ids[name] == baseline.ids[name] and grid == old_grid,
            f"{name}: linked terrain or packed map ID changed")
    require((warps, coords, borders) == (old_warps, old_coords, old_borders)
            and [row[:3] for row in signs if (row[:2], row[3]) not in new_signs] == [row[:3] for row in old_signs],
            f"{name}: baseline warp, connection, coord or background events changed")
    require(len(old_objects) == original_count, f"{name}: baseline object count changed")
    moved = {}
    old_charm = (elf_symbols(maps.elf, {"HorizonSinnoh_OldCharm"})["HorizonSinnoh_OldCharm"]
                 if name == "MAP_SINNOH_ROUTE_210_SOUTH" else None)
    for old, new in zip(old_objects, objects):
        lid = old[0]
        shift = M97_RESIDENTS.get(name, {}).get(lid)
        if shift and b"HorizonM5_Mart\0" in maps.elf:
            require((old[2:4], new[2:4]) == shift, f"{name}: wrong passage relocation for {lid}")
            moved[lid] = object_cells(old)
            new = new[:2] + old[2:4] + new[4:]
        if new[-2] == old_charm and old[2:4] == (25, 63) and new[2:4] == (26, 63):
            require(behavior_at(maps.grid(maps.ids[name]), new[2:4]) == 0,
                    f"{name}: Old Charm handoff is off the path")
            moved[lid] = object_cells(old)
            new = new[:2] + old[2:4] + new[4:]
        # M13.1 corrected three stationary speakers to face the customer.
        if (name, lid) in {(PREFIX+"CANALAVE_HARBOR", 2), (PREFIX+"IRON_ISLAND", 1),
                           (PREFIX+"SANDGEM_TOWN_MART", 1)}:
            require((old[5:7], new[5:7]) == ((8, 0), (10, 0)), name+" service facing")
            new = new[:5] + old[5:6] + new[6:]
        if lid not in actors:
            require(new[:9] == old[:9] and new[-1] == old[-1], f"{name}: baseline object {lid} changed")
        else:
            require(new[2:5] == old[2:5] and new[7:9] == old[7:9] and new[-1] == old[-1],
                    f"{name}: living-world rewrite moved or repurposed object {lid}")
            if lid in old_ranges:
                rx, ry = old_ranges[lid]
                require(old[6] == rx | (ry << 4), f"{name}: legacy movement range mismatch for object {lid}")
    return moved


def original_fields(name, rows, ids, data):
    """Validate the M12.3 delta, then reconstruct the M8.5 placement inputs."""
    linked = rows[0]
    objects = linked[:data["prefix"]]
    require(len(linked) == data["prefix"] + sum(not e["old"] for e in data["objects"]), name+" field count")
    for e in data["objects"]:
        i = e["local_id"] - 1
        row = linked[i]
        require(row[0] == i+1 and row[2:5] == (e["x"], e["y"], e["elevation"])
                and row[-2] == ids[e["script"]], name+" field placement")
        if e["script"].startswith("EventScript_"):
            require(row[-1] == int(e["flag"].removeprefix("FLAG_TEMP_"), 16), name+" field flag")
        old = e["old"]
        if old:
            flag = int(old["flag"][10:], 16) if old["flag"].startswith("FLAG_TEMP_") else row[-1]
            objects[i] = row[:2] + (old["x"], old["y"], old["elevation"]) + row[5:-1] + (flag,)
    return (objects, *rows[1:])


def pre_projection(rom, name, rows, ids, parity):
    """Check all M14 edits before replaying the historical M8.5 entrance audit."""
    archive = parity["archived"].get(name)
    if not archive:
        return rows
    linked = rows[0]

    def template(a):
        lid = a["local_id"]
        arg = a["trainer_sight_or_berry_tree_id"]
        flag = linked[lid-1][-1] if a["flag"] != "0" else 0
        return (lid, ids[a["graphics_id"]], *point(a), a["elevation"], MOVEMENT[a["movement_type"]],
                a["movement_range_x"] | (a["movement_range_y"] << 4), int(a["trainer_type"] == "TRAINER_TYPE_NORMAL"),
                int(arg) if arg.isdigit() else ids[arg], ids[a["script"]], flag)

    restored = linked[:archive["count"]]
    edits = {lid for room, lid in parity["retired"] if room == name}
    for lid in edits:
        require(linked[lid-1][2:4] == (-128, -128) and not any(linked[lid-1][7:]), name+" retired trainer")
    for a in parity["actors"] + parity["moved"]:
        if a["map"] != name:
            continue
        lid = a["local_id"]
        row = linked[lid-1]
        require(lid not in edits and row == template(a), f"{name} M14 template {lid}")
        if "id" in a:
            op, tid = unpack(rom, "<B2xH", row[-2])
            require(op == ids["SCR_OP_TRAINERBATTLE"] and tid == a["id"] and a["slot"] == tid-1903,
                    f"{name} M14 trainer {lid}")
        edits.add(lid)
    require(edits == {a["local_id"] for a in archive["objects"]} | set(range(len(restored)+1, len(linked)+1)),
            name+" projection mismatch")
    for old in archive["objects"]:
        restored[old["local_id"]-1] = template(old)
    return (restored, *rows[1:])


def live_cast(living, parity):
    actors = {(a["map"], a["local_id"]): a for a in living["actors"]}
    trainers = []
    for a in parity["actors"]:
        key = a["map"], a["local_id"]
        actors.pop(key, None)
        if "id" in a:
            trainers.append(dict(a, name=str(a["id"])))
        elif a["policy"] not in ("mart", "choice"):
            actors[key] = a
    return dict(living, actors=list(actors.values()), trainers=trainers)


def audit_rom(rom, elf, ids, living, checks, baseline=None, *, fixtures=(), world=None):
    palettes = living["obj_palettes"]
    require(len(palettes) == living["map_count"] == 355, "Expected 355 linked Sinnoh maps")
    require((NEUTRAL + "\0").encode() not in elf and dialogue_bytes(PLACEHOLDER) not in rom,
            "Retired Sinnoh welcome string or script still linked")
    add(checks, "No neutral script or welcome string is linked", maps=len(palettes), retired=living["retired"])
    audit_text(rom, ids, living, checks)

    maps = LinkedMaps(rom, elf, ids)
    neutral = elf_symbols(baseline.elf, {NEUTRAL})[NEUTRAL] if baseline else None
    parity = (world or {}).get("sinnoh_parity")
    entries = defaultdict(list)
    for role in ("actors", "pokemon", "trainers", "pickups"):
        for row in living[role]:
            if parity and role == "pickups" and row["map"] == PREFIX+"ROUTE_208":
                row = dict(row, x=49, approach=[49, 19])
            entries[row["map"]].append((role, row))
    sign_entries = defaultdict(list)
    for row in living["signs"]:
        sign_entries[row["map"]].append(row)

    # Only verified M10.2 additions may be excluded from the M8.5 census.
    later_signs = defaultdict(set)
    for row in fixtures:
        later_signs[row["map"]].add((point(row), ids[row["script"]]))

    travel = Counter()
    strength_graphics = {ids[name] for name in STRENGTH_BOULDERS}
    replaced = 0
    fields = (world or {}).get("field_obstacles", {})
    climbs = defaultdict(list)
    for route in (world or {}).get("rock_climb", {}).get("runs", []):
        climbs[route["map"]].append(route)
    for name in palettes:
        actual_rows = maps.rows(name)
        historical = actual_rows
        if world and "sinnoh_items" in world:
            from ds_to_gba.donor_items_m5 import hidden_word
            objects, warps, coords, signs, borders = actual_rows
            hidden = [(r["x"], r["y"], 7, hidden_word(ids[r["item"]], ids["ITEMS_COUNT"],
                       r["flag_id"], r["quantity"], r["underfoot"]))
                      for r in world["sinnoh_items"]["hidden"] if r["map"] == name]
            split = len(signs) - len(hidden)
            require(signs[split:] == hidden, name + " hidden item suffix")
            historical = before_items(world, name, objects, ids), warps, coords, signs[:split], borders
        if parity:
            historical = pre_projection(rom, name, historical, ids, parity)
        rows = release_rows(maps, name, historical)
        if name in fields:
            rows = original_fields(name, rows, ids, fields[name])
        objects, _, _, signs, _ = rows
        grid = maps.grid(maps.ids[name])
        if name in climbs:
            from ds_to_gba.rock_climb_m5 import course
            cells = list(grid[2])
            for route in climbs[name]:
                for (x, y), old in zip(course(route["run"])[1:-1], route["original"][1:-1], strict=True):
                    i = y * grid[0] + x
                    require(cells[i] == (old & 0xFC00 | route["metatile"]) and old & 0xC00
                            and (grid[3]+grid[4])[cells[i] & 1023] == 0xEF, name+" changed cliff")
                    cells[i] = old
            grid = grid[:2] + (tuple(cells),) + grid[3:]
        new_signs = {(point(row), ids[row["script"]]) for row in sign_entries[name]}
        require(later_signs[name] <= {(row[:2], row[3]) for row in signs}, f"{name}: missing Sinnoh fixture")
        new_signs.update(later_signs[name])
        old_ranges = {row["local_id"]: row["baseline_range"] for _, row in entries[name] if "baseline_range" in row}
        appended = sum("baseline_range" not in row and role != "pokemon" for role, row in entries[name])
        # Include the new sentry in the obstruction set while retaining the
        # exact historical entrance census, including the original local IDs.
        guard = {"MAP_SINNOH_JUBILIFE_CITY": (14, 46, 5), "MAP_SINNOH_ROUTE_205_SOUTH": (13, 17, 65)}.get(name)
        original_count = len(objects) - appended
        if guard and b"HorizonM122_Bridge\0" in elf:
            script = "HorizonM122_Sinnoh_" + name.removeprefix(PREFIX)
            require((objects[-1][0], *objects[-1][2:4]) == guard
                    and objects[-1][-2] == elf_symbols(elf, {script})[script], name + " misplaced sentry")
            original_count -= 1
        if appended:
            require(0 <= living["appended"][name] <= original_count, f"{name}: appended object index mismatch")
        moved = {}
        if baseline is not None:
            moved = compare_baseline(maps, baseline, name, rows, original_count,
                                     {row["local_id"] for _, row in entries[name]}, old_ranges, new_signs, grid)
            old_objects = baseline.rows(name)[0]
            old_stubs = {row[0] for row in old_objects if row[-2] == neutral}
            rewrites = {row["local_id"] for role, row in entries[name]
                        if role == "pokemon" or "baseline_range" in row}
            require(old_stubs == rewrites, f"{name}: retired local IDs differ from the linked baseline")
            replaced += len(old_stubs)
        reachable, stats = linked_reach(maps, name, rows, grid, original_count, old_ranges, new_signs,
                                       strength_graphics, checks, moved)
        require(stats == living["reach"][name], f"{name}: linked reachability counts differ from the staged baseline")
        travel.update(stats)
        require(palette_count(rom, ids, actual_rows[0]) == palettes[name] <= 14, f"{name}: linked OBJ palette cap failed")

        for role, entry in entries[name]:
            lid, gfx, x, y, elev, motion, radius, kind, value, script, flag = historical[0][entry["local_id"] - 1]
            require((lid, x, y, elev, script) ==
                    (entry["local_id"], *point(entry), entry["elevation"], ids[entry["script"]]),
                    f"{name}: linked object {entry['local_id']} differs from staging")
            if role != "pokemon":
                rx, ry = entry["movement_range_x"], entry["movement_range_y"]
                require(gfx == ids[entry["graphics_id"]] and radius == rx | (ry << 4),
                        f"{name}: linked sprite or movement range mismatch")
                if entry["movement_type"] in MOVEMENT:
                    require(motion == MOVEMENT[entry["movement_type"]], f"{name}: linked movement mismatch")
            else:
                species = entry["graphics_id"].split("(")[1][:-1]
                require(gfx == 0x4000 | ids[species_symbol(species)], f"{name}: preserved Pokémon sprite changed")
            if "approach" in entry:
                approach = tuple(entry["approach"])
                surface = WATER if entry["graphics_id"].removeprefix("OBJ_EVENT_GFX_") in SWIMMERS else LAND
                require(approach in reachable and all(behavior_at(grid, p) in surface
                        for p in object_cells(objects[lid - 1]) | {approach}),
                        f"{name}: {entry['script']} has an unreachable or invalid terrain approach")
                if role != "actors" or "baseline_range" not in entry:
                    require(lid > original_count, f"{name}: object overwrites a legacy local ID")
            if role == "trainers":
                _, opponent = unpack(rom, "<B2xH", script)
                require(kind == 1 and value == 1 and flag == 0 and opponent == entry["id"]
                        and entry["slot"] == opponent - 1904 + 1 and opponent != 2767,
                        f"{name}: trainer script or Sinnoh HZSV slot mismatch")
            if role == "pickups":
                require(kind == 0 and value == ids[entry["item"]] and flag == entry["flag_id"],
                        f"{name}: pickup script, item or flag mismatch")
        for entry in sign_entries[name]:
            x, y = point(entry)
            block = grid[2][y * grid[0] + x]
            target = next(row for row in signs if row[:2] == (x, y) and row[3] == ids[entry["script"]])
            facing = SIGN_FACING[target[2]]
            ax, ay = entry["approach"]
            walkable = (name, (x, y)) == ROWANS_LAB_PLAQUE
            require(facing is not None and block & 0x3FF == entry["metatile"] and bool(block & 0xC00) != walkable
                    and STEP_DELTAS[facing] == (x - ax, y - ay) and (ax, ay) in reachable,
                    f"{name}: sign isn't readable on its fixture {(x, y)}")

    require(baseline is None or replaced == living["retired"], "Linked baseline stub count differs from staging")
    audit_parties(rom, elf, ids, living["trainers"])
    add(checks, "Each linked warp and border entrance retains its own baseline destinations and interactions", **travel)
    add(checks, "All linked residents, sign fixtures, movement ranges, trainer slots and pickups match staging",
        residents=len(living["actors"]), pokemon=len(living["pokemon"]), signs=len(living["signs"]),
        sprite_classes=len(living["sprite_counts"]), wanderers=living["wanderers"], trainers=len(living["trainers"]),
        pickups=len(living["pickups"]))

    # Native Hoenn uses variable palettes as well. Deduplicate numeric map
    # aliases before reading the OBJ tables in the rest of the world.
    all_packed = {}
    group_limit = len({addr for n, addr, _, section in _elf_symbols(elf)
                       if section and n.startswith("gMapGroup_")}) - 1
    for name, packed in maps.ids.items():
        if packed >> 8 <= group_limit:
            all_packed.setdefault(packed, name)
    max_global = max(palette_count(rom, ids, maps.rows(name)[0])
                     for name in all_packed.values() if maps.header(name))
    add(checks, "All 355 Sinnoh maps fit the simultaneous OBJ palette cap",
        sinnoh_maximum=max(palettes.values()), global_maximum=max_global)
    flags, count = linked_pickup_counts(rom, elf, ids)
    picked = {row["flag_id"] for row in living["pickups"]}
    require(len(picked) == len(living["pickups"]) == 50, "M8.5 pickup inventory")
    if world and "sinnoh_items" in world:
        from ds_to_gba.sinnoh_items_m5 import historical as legacy_items
        items = world["sinnoh_items"]
        picked.update(r["flag_id"] for r in legacy_items(world))
        picked.update(r["flag_id"] for r in items["visible"] + items["hidden"])
        require(len(picked) == 66 + 461 and not flags[items["itemfinder"]["flag_id"]], "M15 Sinnoh owners")
    visit = set(living["fly_flags"].values())
    require(all(flags[flag] == 1 for flag in picked)
            and visit.isdisjoint(picked), "Linked pickup flag missing, duplicated, or shared with a Fly landmark")
    if baseline:
        old_flags, _ = linked_pickup_counts(baseline.rom, baseline.elf, baseline.ids | {
            "gMapGroups": baseline.groups,
        })
        require(not any(old_flags[flag] for flag in picked), "A pickup flag already had an owner in the baseline")
    add(checks, f"Each pickup flag has exactly one owner among {count:,} linked maps and no Fly alias",
        maps=count, pickups=len(picked), fly_flags=len(visit))


def first_entry(living, key, map_name):
    return next(row for row in living[key] if row["map"] == map_name)


def resident_scene(game, rom, shot, out, entry, slug, label=None):
    target = point(entry)
    room = entry["map"]
    grid = load_rom_grid(rom, game.symbols["gMapGroups"], game.symbols[room])
    approaches = [tuple(entry["approach"])] if "approach" in entry else []
    approaches.extend(q for q in sorted(neighbors(target))
                      if 0 <= q[0] < grid[0] and 0 <= q[1] < grid[1]
                      and q not in grid[6] | grid[7] | grid[8] and not grid[2][q[1] * grid[0] + q[0]] & 0xC00)
    error = None
    for approach in approaches:
        game.warp(room, *approach)
        try:
            actor = face_resident(game, rom, room, entry["local_id"], target)
            require(object_gfx(actor) == game.symbols[entry["graphics_id"]], f"{room}: wrong live resident sprite")
            capture_field_dialogue(game, shot, out, slug, label or entry["script"] + "_Text")
            return
        except ValueError as exc:
            if not game.field_control() or not game.map_is(room):
                raise
            error = exc
    raise ValueError(f"{room}: failed to speak to resident {entry['local_id']}") from error


def tour(game, rom, shot, out, living, checks):
    prepare_guest(game, rom, KANTO)
    sail_to_guest(game, KANTO, SINNOH)
    visit_sinnoh_opening(game, rom, shot, out, checks)
    for name in TOWNS:
        map_name = PREFIX + name
        sign = first_entry(living, "signs", map_name)
        slug = name.lower().replace("_", "-")
        field_pose(game, sign)
        picture(shot, out, slug + "-street")
        capture_field_dialogue(game, shot, out, slug + "-sign", sign["script"] + "_Text")
        if map_name == ROWANS_LAB_PLAQUE[0]:
            plaque = next(row for row in living["signs"] if (row["map"], point(row)) == ROWANS_LAB_PLAQUE)
            x, y = plaque["approach"]
            game.warp(map_name, x, y)
            game.gba.step(30)
            game.face_for_step(DIRECTIONS[plaque["x"] - x, plaque["y"] - y])
            capture_field_dialogue(game, shot, out, "sandgem-town-rowans-lab-sign", plaque["script"] + "_Text")
            add(checks, "Rowan's lab plaque renders live at the donor fixture in Sandgem Town", fixture=point(plaque))
        actors = sorted((row for row in living["actors"] if row["map"] == map_name),
                        key=lambda r: ("approach" not in r, abs(r["x"] - sign["x"]) + abs(r["y"] - sign["y"])))
        resident_scene(game, rom, shot, out, actors[0], slug + "-resident")
        other = next(row for row in actors if row["graphics_id"] != actors[0]["graphics_id"])
        resident_scene(game, rom, shot, out, other, slug + "-second-resident")
        add(checks, f"{name.replace('_', ' ').title()} sign and two different townfolk sprites render live",
            sprites=[actors[0]["graphics_id"], other["graphics_id"]])
    for name in ("TRAINERS_SCHOOL", "MINING_MUSEUM", "CANALAVE_LIBRARY_1F", "VEILSTONE_STORE_1F"):
        resident_scene(game, rom, shot, out, first_entry(living, "actors", PREFIX + name),
                       name.lower().replace("_", "-") + "-resident")
        add(checks, f"Native indoor conversation in {name}")
    for name in ("VALLEY_WINDWORKS_OUTSIDE", "TEAM_GALACTIC_ETERNA_BUILDING_1F", "GALACTIC_HQ_1F",
                 "LAKE_VALOR_DRAINED", "SPEAR_PILLAR"):
        entry = first_entry(living, "actors", PREFIX + name)
        bit, label = entry["story_receipt"], entry["script"]
        slug = name.lower().replace("_", "-")
        _set_hzsv_story_flag(game, SINNOH, bit, False)
        resident_scene(game, rom, shot, out, entry, slug + "-active", label + "_Text")
        _set_hzsv_story_flag(game, SINNOH, bit)
        resident_scene(game, rom, shot, out, entry, slug + "-cleared", label + "_ClearedText")
        _set_hzsv_story_flag(game, SINNOH, bit, False)
        add(checks, f"{name} conversation changes with the canonical Sinnoh story flag", receipt=bit)


def trainer_bit(row):
    return SINNOH * 128 + row["slot"] // 8, 1 << (row["slot"] % 8)


def clear_sinnoh(game, keep=(), *, opponents=range(2028, 2371)):
    """Isolate a story checkpoint without setting puzzle or legacy victories."""
    opponents = [i for i in opponents if i not in keep]
    for start in range(0, len(opponents), 32):
        game.run_fixture(b"".join(struct.pack("<BH", game.symbols["SCR_OP_SETTRAINERFLAG"], i)
                                  for i in opponents[start:start+32]))
    bits = defeat_bits(game)
    for tid in opponents:
        pos, mask = trainer_bit({"slot": tid-1903})
        require(bits[pos] & mask, f"Sinnoh sight fixture failed for {tid}")


def fight(game, shot, out, entry, badges, expected_species, *, swim=False):
    field_pose(game, entry)
    slug = entry["name"].lower() + f"-{badges}-badges"
    if swim:
        actor = live_object(game, entry["local_id"])
        require(actor and object_gfx(actor) == game.symbols[entry["graphics_id"]]
                and game.field_state()["mode"] == 8
                and all(game.attribute(p) & 0xFF in WATER for p in (point(entry), tuple(entry["approach"]))),
                f"{entry['map']}: swimmer or player isn't on native Surf water")
        picture(shot, out, entry["map"].removeprefix(PREFIX).lower().replace("_", "-") + "-swimmer")
    pos, mask = trainer_bit(entry)
    before = bytearray(defeat_bits(game))
    require(before[pos] & mask == 0, f"{entry['name']} is already defeated")
    game.prepare_campaign_party()
    game.set_fixture_moves((406, 0, 0, 0))  # Dragon Pulse has no Gen I–IV type immunity.
    capture_pages(game, shot, out, slug + "-intro", entry["script"] + "_Intro", key=A)
    game.wait(lambda: game.callback("CB2_InitBattle"), "native Sinnoh route battle", 2400, A)
    require(game.read("gTrainerBattleParameter", 16, 2) == entry["id"], "Wrong opponent started a Sinnoh route battle")
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "send out Sinnoh opponents", 4800, A)
    size = entry["party_size"] if "party_size" in entry else len(entry["team"])
    party = [game.party(i, enemy=True) for i in range(size)]
    levels = [mon[84] for mon in party]
    species = [unpack_mon(mon)[5] for mon in party]
    ace = TARGETS[badges]
    expected_levels = [max(1, ace - min(3, offset)) for offset in range(len(levels) - 1, -1, -1)]
    require(levels == expected_levels and all(1 <= mon <= 493 for mon in species)
            and (expected_species is None or species == expected_species),
            f"{entry['name']}: got levels/species {levels}/{species}, expected {expected_levels}/{expected_species}")
    picture(shot, out, slug + "-battle")
    game.settle("Sinnoh trainer victory", 18000)
    before[pos] |= mask
    require(game.read("gBattleOutcome", 8) == 1 and defeat_bits(game) == before,
            f"{entry['name']}: victory did not set exactly its own Sinnoh defeat bit")
    capture_field_dialogue(game, shot, out, slug + "-after", entry["script"] + "_After")
    return levels, species


def play_and_save(private, ids, out, living):
    game, shot = open_game(private, ids, driver=OpeningGame)
    checks = []
    try:
        tour(game, private.read_bytes(), shot, out, living, checks)
        game.set_qualifications(0)
        matches = (
            (2075, (0, 0, 0, 0), [396], False),
            (2076, (0xFF, 0, 0, 0), [400], False),
            (2265, (0xFF, 0xFF, 0, 0), [457, 279], True),
            (2230, (0xFF, 0xFF, 0, 0x01), [73], True),
        )
        clear_sinnoh(game, {m[0] for m in matches})
        won = []
        for trainer_id, masks, expected, swim in matches:
            _set_hzsv_badges(game, masks)
            if swim:
                _set_hzsv_field_actions(game, 1 << 2)
            badges = sum(x.bit_count() for x in masks)
            trainer = next(row for row in living["trainers"] if row["id"] == trainer_id)
            levels, species = fight(game, shot, out, trainer, badges, expected, swim=swim)
            add(checks, f"{trainer['name']} uses the career level curve and regular evolution",
                badges=badges, levels=levels, species=species, slot=trainer["slot"])
            won.append(trainer)

        fly = set(living["fly_flags"].values())
        pickup_flags = {row["flag_id"] for row in living["pickups"]}
        game.warp(living["signs"][0]["map"], *living["signs"][0]["approach"])
        set_flags(game, fly, True)
        require(all(flag_states(game, fly).values()) and not any(flag_states(game, pickup_flags).values()),
                "Setting every Fly flag changed a Sinnoh item ball")
        return checks, dict(snapshot=native_save(game), pid=os.getpid(), won=won)
    finally:
        game.gba.close()


def pickup_approach(item):
    # A fixture warp onto MB_DEEP_SOUTH_WARP automatically steps north.
    # Inspect these two HQ treasures from their ordinary floor side.
    if item["map"] == "MAP_SINNOH_GALACTIC_HQ_3F":
        return {(39, 20): (39, 21), (3, 18): (3, 17)}.get(point(item), item["approach"])
    return item["approach"]


def inspect_pickup(game, item):
    """Use the field action where the inspection tile itself needs clearing."""
    stand = {
        ("MAP_SINNOH_ROUTE_212_SOUTH", (103, 6)): (103, 7),
        ("MAP_SINNOH_MT_CORONET_4F_ROOMS_1_AND_2", (6, 7)): (7, 7),
        ("MAP_SINNOH_MT_CORONET_4F_ROOMS_1_AND_2", (29, 24)): (30, 24),
    }
    room, (x, y) = item["map"], pickup_approach(item)
    if (room, (x, y)) in stand:
        a, b = stand[room, (x, y)]
        game.repel_warp(room, a, b)
        game.face_for_step(DIRECTIONS[x-a, y-b])
        game.gba.press(A)
        game.yes("Clear pickup approach", advance=True)
        game.settle("Field action", 3600)
        game.field_step("U" if a == x else "L", None)
    else:
        game.warp(room, x, y)
    game.face_for_step(DIRECTIONS[item["x"]-x, item["y"]-y])
    require(game.tile() == (x, y), f"Missed pickup approach on {room}")


def collect_after_continue(private, ids, out, living, before):
    game, shot = open_game(private, ids)
    checks = []
    try:
        require(os.getpid() != before["pid"], "Fly/defeat Continue reused the saving process")
        state = Game.continue_game(game)
        require(state["hzsv"] == before["snapshot"]["hzsv"] and state["save_counter"] == before["snapshot"]["save_counter"],
                "Cold Continue lost the saved FLASH generation or HZSV")
        for entry in before["won"]:
            pos, mask = trainer_bit(entry)
            require(defeat_bits(game)[pos] & mask, f"Cold Continue lost {entry['name']}'s defeat bit")
        trainer = before["won"][0]
        field_pose(game, trainer)
        capture_field_dialogue(game, shot, out, "route-202-cold-defeated-trainer", trainer["script"] + "_After")
        add(checks, "Cold Continue keeps every fought trainer defeated and selects the after-battle conversation",
            defeats=len(before["won"]))
        fly = set(living["fly_flags"].values())
        pickup_flags = {row["flag_id"] for row in living["pickups"]}
        require(all(flag_states(game, fly).values()) and not any(flag_states(game, pickup_flags).values()),
                "Cold Continue with the Fly bank set hid a Sinnoh pickup")
        set_flags(game, fly, False)
        clear_sinnoh(game)
        _set_hzsv_badges(game, (0, 0, 0, 255))
        _set_hzsv_field_actions(game, 0x22D)
        for item in living["pickups"]:
            inspect_pickup(game, item)
            require(live_object(game, item["local_id"]) and not event_flag(game, item["flag_id"]),
                    f"{item['map']}: untouched pickup {item['item']} isn't visible")
            visited = flag_states(game, fly)
            sample = item["map"] == ROUTE and item["item"] == "ITEM_POTION"
            if sample:
                quantity = game.item_count(ids["POCKET_ITEMS"], ids[item["item"]])
                picture(shot, out, "route-202-potion-ball")
            game.gba.press(A)
            if sample:
                game.wait(lambda: game.task("Task_DrawFieldMessage") is not None, "native item message", 1800)
                game.wait(lambda: game.task("Task_DrawFieldMessage") is None, "readable Potion message", 1800)
                picture(shot, out, "route-202-potion-received")
            game.settle(f"collect {item['item']} on {item['map']}")
            require(not live_object(game, item["local_id"]) and event_flag(game, item["flag_id"])
                    and flag_states(game, fly) == visited, f"{item['map']}: pickup failed or changed a Fly flag")
            if sample:
                require(game.item_count(ids["POCKET_ITEMS"], ids[item["item"]]) == quantity + 1,
                        "Potion was not added to the Bag")
            elif item.get("kind") == "v":
                game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids[item["item"]], 1))
        game.warp(ROUTE, *first_entry(living, "pickups", ROUTE)["approach"])
        set_flags(game, fly, False)
        require(all(flag_states(game, pickup_flags).values()), "Clearing Fly flags restored a collected pickup")
        add(checks, "Native collection of every Sinnoh pickup keeps all Fly destination flags independent",
            pickups=len(pickup_flags), fly_flags=len(fly))
        return checks, dict(snapshot=native_save(game), pid=os.getpid(),
                            potions=game.item_count(ids["POCKET_ITEMS"], ids["ITEM_POTION"]))
    finally:
        game.gba.close()


def verify_pickup_continue(private, ids, out, living, before):
    game, shot = open_game(private, ids)
    checks = []
    try:
        require(os.getpid() != before["pid"], "Pickup Continue reused the saving process")
        state = Game.continue_game(game)
        require(state["hzsv"] == before["snapshot"]["hzsv"] and state["save_counter"] == before["snapshot"]["save_counter"],
                "Pickup Continue selected a different FLASH generation")
        require(not any(flag_states(game, set(living["fly_flags"].values())).values())
                and game.item_count(ids["POCKET_ITEMS"], ids["ITEM_POTION"]) == before["potions"],
                "Cold Continue lost the collected Potion or changed the Fly bank")
        game.gba.step(30)
        for item in living["pickups"]:
            game.warp(item["map"], *pickup_approach(item))
            game.gba.step(24)
            require(event_flag(game, item["flag_id"]) and not live_object(game, item["local_id"]),
                    f"{item['map']}: {item['item']} pickup reappeared on cold Continue")
            if item["map"] == ROUTE and item["item"] == "ITEM_POTION":
                picture(shot, out, "route-202-cold-potion-stays-hidden")
        add(checks, "Independent cold Continue keeps each collected item ball hidden and its Fly bank clear")
        return checks
    finally:
        game.gba.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--baseline-bundle", type=Path, help="published fb6a539 M8.4b bundle for baseline comparison")
    parser.add_argument("--legacy-bundle", type=Path, help="published v1.0.0 M5 bundle for cold Continue upgrades")
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    if not args.audit_only and args.legacy_bundle is None:
        parser.error("--legacy-bundle is required for the live compatibility run")

    rom, receipt = release(args.bundle, "m5")
    world = receipt["conversion"]["m5_world"]
    living = world["sinnoh_living"]
    elf = rom.with_suffix(".elf").read_bytes()
    fields = (*living["actors"], *living["trainers"], *living["pickups"], *living["signs"], *living["pokemon"])
    needed = EXTRA | SYMBOLS | set(living["obj_palettes"]) | set(living["text_labels"]) | set(living["legacy_widths"]) | {
        value for row in fields for key, value in row.items()
        if key in ("script", "graphics_id", "item") and "(" not in value
    } | {species_symbol(mon) for row in living["trainers"] for mon in row["team"]
    } | {species_symbol(row["graphics_id"].split("(")[1][:-1]) for row in living["pokemon"]
    } | {"gTrainers", "gObjectEventGraphicsInfoPointers", "OBJ_EVENT_GFX_HORIZON_CYNTHIA", "POCKET_ITEMS",
         "SCR_OP_SETFLAG", "SCR_OP_CLEARFLAG", "SCR_OP_SETVAR", *STRENGTH_BOULDERS}
    fixtures = [row for row in world.get("fixtures", {}).get("events", ())
                if row["room"].startswith("Sinnoh_") and not row["actor"]]
    needed.update(row["script"] for row in fixtures)
    needed.update(o["script"] for r in world.get("field_obstacles", {}).values() for o in r["objects"])
    parity = world["sinnoh_parity"]
    needed.update(("SCR_OP_SETTRAINERFLAG", "SCR_OP_TRAINERBATTLE"))
    for entry in parity["actors"] + parity["moved"] + [o for v in parity["archived"].values() for o in v["objects"]]:
        needed.update((entry["graphics_id"], entry["script"]))
        needed.update(entry["script"]+"_"+phase for phase in entry.get("dialogue", ()))
    if "sinnoh_items" in world:
        from gba_m86_verify import linked_ids
        ids = symbols(rom) | linked_ids(elf)
    else:
        ids = symbols(rom) | elf_symbols(elf, needed) | world["maps"]

    baseline = None
    if args.baseline_bundle:
        old_rom, _ = release(args.baseline_bundle, "m5")
        old_elf = old_rom.with_suffix(".elf").read_bytes()
        baseline = LinkedMaps(old_rom.read_bytes(), old_elf,
                              elf_symbols(old_elf, {"gMapGroups", "MAP_HORIZON_WORLD_STADIUM_PLAZA"}))
    checks = []
    measured = receipt["measured"]
    require(measured["rom_used_bytes"] < 30 * 1024**2 and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["hzsv_v3_bytes"] == 1024, "ROM or HZSV save budget changed")
    add(checks, "M5 ROM and SaveBlock1 fit the hardware budgets", **measured)
    audit_rom(rom.read_bytes(), elf, ids, living, checks, baseline, fixtures=fixtures, world=world)
    if not args.audit_only:
        living = live_cast(living, parity)
        if "sinnoh_items" in world:
            living["pickups"] = world["sinnoh_items"]["visible"]
        args.out.mkdir(parents=True, exist_ok=True)
        legacy, release_info = release(args.legacy_bundle, "m5")
        require(release_info["sha256"][ROM_NAME] == LEGACY_SHA, "Expected the published v1.0.0 linked ROM")
        legacy_elf = legacy.with_suffix(".elf").read_bytes()
        legacy_ids = symbols(legacy) | parse_all_elf_map_symbols(legacy_elf)
        with tempfile.TemporaryDirectory(prefix="horizon-m85-") as work:
            private = Path(work) / ROM_NAME
            shutil.copyfile(rom, private)
            live, before = fresh_process(play_and_save, private, ids, args.out, living)
            checks.extend(live)
            live, before = fresh_process(collect_after_continue, private, ids, args.out, living, before)
            checks.extend(live)
            checks.extend(fresh_process(verify_pickup_continue, private, ids, args.out, living, before))
            for key, label in (("pickups", "pickup"), ("trainers", "trainer")):
                entry = first_entry(living, key, ROUTE)
                overlap = Path(work) / f"overlap-{label}.gba"
                shutil.copyfile(legacy, overlap)
                snapshot, pid = fresh_process(write_overlap, overlap, legacy_ids, entry)
                shutil.copyfile(rom, overlap)
                fresh_process(continue_overlap_save, overlap, ids, entry, snapshot, pid, args.out, slug="route-202")
                add(checks, f"Published v1.0.0 Continue overlaps a new {label} tile and restores the object after a step")
        (args.out / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
        (args.out / "screenshots.txt").write_text("".join(f"{p.name}\n" for p in sorted(args.out.glob("*.png"))))
    print(f"M8.5a: {len(checks)} passed, 0 skipped, 0 failed", flush=True)


if __name__ == "__main__":
    main()
