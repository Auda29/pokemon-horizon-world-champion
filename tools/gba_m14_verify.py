#!/usr/bin/env python3
"""Check M14 against the pinned archive, linked ELF and native FLASH saves."""

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile

from ds_to_gba import johto_parity_m5 as johto, sinnoh_parity_m5 as sinnoh
from ds_to_gba.donor_parity_m5 import archive, digest, Labels
from ds_to_gba.kanto_parity_m5 import COUNTERS, IGNORED_CALLBACKS, GRAPHICS, MANIFEST, PATHS, POSITIONS, audit_inventory, trainer_party
from gba_m3_verify import A, JOHTO, KANTO, SINNOH, PROFESSORS
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m5_verify import (FOLLOWER, OBJECT_TEMPLATES_OFFSET, ROM_NAME, linked_trainer_count, live_object,
                           open_game, train, trainer_table_count, verify_battle_pyramid_continue, verify_summit_continue,
                           verify_spear_companion_battles)
from gba_m56_playtest import _elf_symbols, _set_hzsv_badges, parse_all_elf_map_symbols
from gba_m83_verify import (DIRECTIONS, MOVEMENT, RETIRED_PLATFORM, before_items, continue_overlap_save, defeated,
                            position_for, unpack, warp_near)
from gba_m8_verify import face_resident
from gba_m84_verify import clear_ordinary, write_overlap
from gba_m85_verify import clear_sinnoh
from gba_m86_verify import cartridge, flatten_text, script_text
from gba_m9_verify import ROM_START, audit_budgets, latest_bundle, linked_header_names, load_bundle, require
from gba_m95_verify import expected_topology, set_fixture_home, topology, world_totals
from gba_m104_verify import Scripts, measure
from gba_save_restart_test import Game, elf_symbols


def party_audit(maps, ids, actors, source):
    size, = (size for name, _, size, _ in _elf_symbols(maps.elf) if name == "gTrainers")
    require(size == 3 * linked_trainer_count(ids) * 52, "Unexpected trainer table size")
    bank = ids["gTrainers"] + size // 3
    trainers = dict(re.findall(r"\[(TRAINER_\w+)\] = \{(.*?)\n    \},",
                               (source / "src/data/trainers.h").read_text(), re.S))
    parties = dict(re.findall(r"(sParty_\w+)\[\] = \{\n(.*?)\n\};",
                              (source / "src/data/trainer_parties.h").read_text(), re.S))
    total = 0
    for tid, actor in {a["id"]: a for a in actors if "id" in a}.items():
        row = bank + 52 * tid
        party, = unpack(maps.rom, "<I", row + 8)
        params, = unpack(maps.rom, "<B", row + 30)
        record, mons = trainer_party(trainers[actor["opponent"]], parties, f"TRAINER_HORIZON_FR_{tid}", actor["double"])
        require(digest(record.encode()) == actor["party_hash"] and params >> 5 == len(mons) == actor["party_size"]
                and params & 3 == actor["double"], f"{tid} wrong party metadata {params:#x}")
        for i, (species, level, item, moves) in enumerate(mons):
            data = unpack(maps.rom, "<4HHH2xB", party + 36 * i + 12)
            require(data[4:] == (ids[species], ids[item], level) and 1 <= data[4] <= 493,
                    f"{tid} slot {i} wrong species, item or level")
            require(data[:4] == tuple(ids[move] for move in moves) + (0,) * (4 - len(moves)),
                    f"{tid} slot {i} wrong custom moves")
            total += 1
    require(total == 543, "Incomplete trainer parties")
    for tid in (*range(940, 977), *range(1392, 1400)):
        require(unpack(maps.rom, "<I", bank + tid*52 + 8)[0] >= ROM_START, f"Missing legacy trainer {tid}")
    print("PASS 543 original party members, 37 retired table entries and eight rematches")


def johto_parties(maps, ids, actors, parties):
    size, = (size for name, _, size, _ in _elf_symbols(maps.elf) if name == "gTrainers")
    require(size == 3 * linked_trainer_count(ids) * 52, "Unexpected trainer table size")
    bank = ids["gTrainers"] + size // 3
    total = 0
    for tid, actor in {a["id"]: a for a in actors if "id" in a}.items():
        record, team = johto.trainer_party(parties[actor["opponent"]], tid, actor["double"])
        row = bank + 52 * tid
        party, = unpack(maps.rom, "<I", row + 8)
        params, = unpack(maps.rom, "<B", row + 30)
        require(digest(record.encode()) == actor["party_hash"] and params >> 5 == len(team) == actor["party_size"]
                and params & 3 == actor["double"], f"{tid} HnS party metadata {params:#x}")
        for i, (species, level) in enumerate(team):
            data = unpack(maps.rom, "<4HHH2xB", party + 36 * i + 12)
            require(data == (0, 0, 0, 0, ids[species], 0, level) and 1 <= data[4] <= 493,
                    f"{tid} HnS slot {i} wrong species, moves, item or level: {data}")
            total += 1
    return total


def audit_johto(receipt, ids, maps, commands, widths):
    from gba_m123_verify import terrain, TravelGraph
    world = receipt["conversion"]["m5_world"]
    parity = world["johto_parity"]
    require(trainer_table_count(world) == linked_trainer_count(ids) and world["partner_ids"]["PARTNER_HORIZON_BARRY"] == 3,
            "Barry partner offset")
    manifest = json.loads(johto.MANIFEST.read_text())
    actors = parity["actors"]
    by_id, slots, policies = {}, Counter(), Counter()
    measured, refs, flags = [], 0, 0
    with archive("johto_gba", johto.PATHS) as (source, commit):
        require(commit == parity["commit"] == receipt["donor_commits"]["johto_gba"], "Wrong HnS archive")
        donors, labels, parties = johto.sources(source)
        objects = johto.inventory(donors, labels, manifest)
        rows = iter(actors)
        for name, index, lid, policy, identity in manifest:
            obj = objects[name, index, identity]
            if not policy.isdigit():
                messages = labels.civilian(identity)
                for _, ref in messages:
                    labels.text(ref)
                policies[policy] += 1
            if not lid:
                require(policy in ("deny", "protected"), identity)
                continue
            actor = next(rows)
            room = actor["map"]
            require((actor["donor_map"], actor["donor_object"], actor["local_id"], actor["policy"], actor["identity"])
                    == (johto.SOURCES[name], index, lid, policy, identity), identity)
            row = maps.rows(room)[0][lid-1]
            gfx = obj["graphics_id"].removeprefix("OBJ_EVENT_GFX_").removesuffix("_HNS")
            require(row == (lid, ids["OBJ_EVENT_GFX_" + johto.GRAPHICS.get(gfx, gfx)],
                            *johto.POSITIONS.get(identity, (obj["x"], obj["y"])), obj["elevation"],
                            MOVEMENT[actor["movement_type"]], actor["movement_range_x"] | actor["movement_range_y"] << 4,
                            int(obj["trainer_type"] == "TRAINER_TYPE_NORMAL"),
                            int(obj["trainer_sight_or_berry_tree_id"]), ids[actor["script"]], 0), identity)
            require(unpack(maps.rom, "<I", ids["gObjectEventGraphicsInfoPointers"] + row[1]*4)[0] >= ROM_START,
                    f"{identity} unlinked sprite {row[1]:#x}")
            if [room, lid] not in parity["clamped"]:
                require(row[5:7] == (MOVEMENT[obj["movement_type"]],
                                     obj["movement_range_x"] | obj["movement_range_y"] << 4), identity)
            hashes = actor["dialogue"]
            if policy.isdigit():
                tid, pointers = commands.battle(row[-2])
                opponent, literals = johto.battle(labels, identity)
                phases = ("Intro", "Defeat", "After", "Refusal")[:len(literals)]
                require(tid == int(policy) == actor["id"] and actor["slot"] == johto.slot(tid)
                        and opponent == actor["opponent"] and actor["double"] == (len(literals) == 4)
                        and by_id.setdefault(tid, opponent) == opponent and set(hashes) == set(phases)
                        and pointers == tuple(ids[actor["script"]+"_"+p] for p in phases), identity)
                require(row[7] or identity == "Route42_EventScript_Tully", identity)
                slots[actor["slot"]] += 1
                refs += len(pointers)
                flags += obj["flag"] != "0"
            else:
                phases = {"Text"} if policy == "choice" else set(hashes)
                require(not row[7] and set(commands.messages(row[-2])) == {ids[actor["script"]+"_"+p] for p in phases},
                        identity)
            for phase, expected in hashes.items():
                raw = script_text(maps.rom, ids[actor["script"]+"_"+phase])
                require(digest(raw) == expected, f"{identity} {phase} hash")
                if identity != "VioletCity_PokemonCenter_EventScript_Gentleman":
                    johto.canon(identity, flatten_text(raw))
                expanded = raw.replace(b"\xfd\x01", bytes([max(range(256), key=widths.__getitem__)]) * 7)
                measured.extend(measure(expanded, widths, identity))
        require(next(rows, None) is None and len(actors) == 307 and johto_parties(maps, ids, actors, parties) == 377,
                "HnS party or object count")
    require(policies == dict(pure=109, alternate=6, default=6, choice=1, PROTON=1, JASMINE=1,
                             BEASTS=1, badge1=1, badge4=1, badge6=1, deny=49, protected=6), str(policies))
    require(set(by_id) == set(johto.LEGACY) | set(range(2989, 3152)) and len(set(by_id.values())) == 176
            and Counter(slots.values()) == {1: 173, 2: 3} and (refs, flags) == (543, 9), (slots, refs, flags))
    for tid, legacy in johto.LEGACY.items():
        require(by_id[tid] == "TRAINER_" + legacy.split("_")[-1] + "_HNS", legacy)
    eddie, = (a for a in actors if a.get("id") == 2988)
    require((eddie["map"], eddie["x"], eddie["y"], eddie["slot"])
            == ("MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_SWITCHES", 11, 13, 967), "Eddie moved")
    gym = terrain(maps, johto.ICE)
    occupied = {row[2:4] for row in maps.rows(johto.ICE)[0]}
    for _, point in johto.STOPPERS:
        trainer, = (a for a in actors if a["map"] == johto.ICE and (a["x"], a["y"]) == point)
        require(gym.tiles[point] == (0x06A8, 32) and trainer["movement_type"] == "MOVEMENT_TYPE_ROTATE_COUNTERCLOCKWISE"
                and int(trainer["trainer_sight_or_berry_tree_id"]) == 1, "Ice stopper")
    graph = TravelGraph(gym, occupied, False)
    require((12, 5) in graph.reached((12, 28)) and (12, 28) in graph.reached((12, 5)), "Ice route")
    require(parity["palette_peak"] <= 14 and parity["viewport_peak"] <= 16
            and max(measured) == parity["max_line_px"] <= 208, "Johto budgets")
    print("PASS 179 HnS trainers, 176 opponents, 377 party members, 543 trainer texts, 128 residents,",
          max(measured), f"px, Barry partner {linked_trainer_count(ids)+3}, five ice stoppers")


def audit_casts(maps, ids, world):
    """Count each patrol once, with the player, follower and temporary casts."""
    from ds_to_gba.donor_placement_m5 import viewport
    from gba_m9_verify import spawned_actor
    from gba_m85_verify import palette_count

    temporary = {
        "JUBILIFE_CITY": ("WOMAN_1", "HORIZON_GALACTIC_GRUNT_F", "HORIZON_GALACTIC_GRUNT_M"),
        "TEAM_GALACTIC_ETERNA_BUILDING_4F": ("MAN_2",),
        "VEILSTONE_CITY": ("HORIZON_GALACTIC_GRUNT_M", "HORIZON_GALACTIC_GRUNT_F", "HORIZON_LOOKER"),
        "GALACTIC_HQ_HALL": ("HORIZON_CYRUS",),
        "GALACTIC_HQ_CONTROL_ROOM": ("SPECIES_UXIE", "SPECIES_MESPRIT", "SPECIES_AZELF"),
        "SPEAR_PILLAR": ("HORIZON_BARRY", "HORIZON_CYRUS", "SPECIES_GIRATINA_ORIGIN", "BOY_1"),
        "DISTORTION_WORLD_1F": ("HORIZON_CYNTHIA",),
        "VALLEY_WINDWORKS_BUILDING": ("SCIENTIST_1",),
        "ETERNA_FOREST": ("EXPERT_M", "HORIZON_CHERYL"),
        "VALOR_LAKEFRONT": ("MAN_2",),
        "FLOAROMA_MEADOW": ("HORIZON_GALACTIC_GRUNT_M",),
        "ROUTE_203": ("HORIZON_BARRY",),
        "HEARTHOME_CITY": ("HORIZON_BARRY",),
        "CANALAVE_CITY": ("HORIZON_BARRY",),
    }
    motion = {v: k for k, v in MOVEMENT.items()}
    for region, rooms in (
        ("Kanto", set(world["kanto_polish_obj_palette_budget"]) - {RETIRED_PLATFORM}),
        ("Johto", set().union(*(world[k]["obj_palettes"] for k in ("johto_living", "johto_m92", "johto_m93")))),
        ("Sinnoh", set().union(*(world[k]["obj_palettes"] for k in ("sinnoh_living", "sinnoh_m94a", "sinnoh_m94b")))),
    ):
        palettes, peaks = {}, {}
        for room in sorted(rooms):
            rows = maps.rows(room)[0]
            actors = [dict(x=x, y=y, movement_type=motion.get(move, "MOVEMENT_TYPE_WANDER_AROUND"),
                           movement_range_x=radius & 15, movement_range_y=radius >> 4)
                      for _, _, x, y, _, move, radius, *_ in rows]
            cast = temporary.get(room.removeprefix("MAP_SINNOH_"), ())
            peaks[room] = viewport([spawned_actor(a) for a in actors]) + len(cast)
            palettes[room] = palette_count(maps.rom, ids, rows)
            if cast:
                # The summit camera and altar cast arrive after both fights.
                if room == "MAP_SINNOH_SPEAR_PILLAR":
                    rows = [r for r in rows if r[-2] not in (ids["HorizonSinnoh_SummitGrunts"], ids["HorizonSinnoh_SpearTag"])]
                extra = [(0, 0x4000 | ids[g] if g.startswith("SPECIES_") else ids["OBJ_EVENT_GFX_"+g]) for g in cast]
                palettes[room] = max(palettes[room], palette_count(maps.rom, ids, rows+extra))
            require(peaks[room] <= 16 and palettes[room] <= 14, f"{room} {peaks[room]} objects, {palettes[room]} palettes")
        print("PASS", region, len(rooms), "maps, peaks", max(peaks.values()), "objects,", max(palettes.values()), "palettes")
        if region == "Sinnoh":
            require(len(rooms) == 411, "Missing linked Sinnoh maps")
            for name in ("ROUTE_209", "ROUTE_210_SOUTH", "ROUTE_212_SOUTH", "ROUTE_213", "ROUTE224", "ROUTE228",
                         "STARK_MOUNTAIN_ROOM2_EAST", "CONTEST_HALL_LOBBY", "FOREIGN_BUILDING", "RAVAGED_PATH",
                         "ROUTE_211_EAST", "GALACTIC_HQ_HALL", "VICTORY_ROAD_2F", "SPEAR_PILLAR"):
                room = "MAP_SINNOH_" + name
                if "sinnoh_items" in world:
                    if name in ("RAVAGED_PATH", "ROUTE_211_EAST", "GALACTIC_HQ_HALL"):
                        require(peaks[room] == 16, room + " cast changed")
                    if name == "VICTORY_ROAD_2F":
                        require(len(maps.rows(room)[0]) == 31, room + " template count")
                    if name == "SPEAR_PILLAR":
                        require(palettes[room] == 14, room + " palette count")
                print("PASS", room, peaks[room], "objects,", palettes[room], "palettes")


def audit_sinnoh(receipt, ids, maps, commands, widths):
    from gba_m131_verify import audit_stores
    world = receipt["conversion"]["m5_world"]
    parity = world["sinnoh_parity"]
    actors = parity["actors"]
    manifest = json.loads(sinnoh.MANIFEST.read_text())
    counts, policies = Counter(), Counter()
    seen, lines = {}, []
    refs = regular = total = ordinary = 0
    bank = ids["gTrainers"] + linked_trainer_count(ids) * 52
    with archive("sinnoh_gba", sinnoh.PATHS) as (source, commit):
        require(commit == parity["commit"] == receipt["donor_commits"]["sinnoh_gba"], "Wrong Morti archive")
        donors, labels, parties = sinnoh.sources(source)
        sinnoh.inventory(donors, labels, parties, manifest)
        rows = iter(actors)
        for name, index, lid, policy, identity, *override in manifest:
            if not policy.isdigit():
                policies[policy] += 1
            if not lid:
                continue
            a = next(rows)
            key = sinnoh.SOURCES[name], index
            obj = donors[key[0]]["object_events"][index-1]
            room, script = a["map"], a["script"]
            require((a["donor_map"], a["donor_object"], a["local_id"], a["policy"], a["identity"])
                    == (*key, lid, policy, identity), identity)
            row = maps.rows(room)[0][lid-1]
            dx, dy, *_ = sinnoh.MORTI_LAYOUT_CROPS.get(name[7:], (0, 0))
            xy = override[0] if override else (obj["x"]-dx, obj["y"]-dy)
            require(row == (lid, ids["OBJ_EVENT_GFX_" + sinnoh.graphics(obj)], *xy, a["elevation"],
                            MOVEMENT[a["movement_type"]], a["movement_range_x"] | a["movement_range_y"] << 4,
                            int(policy.isdigit()), int(obj["trainer_sight_or_berry_tree_id"]), ids[script], 0), identity)
            require(unpack(maps.rom, "<I", ids["gObjectEventGraphicsInfoPointers"] + row[1]*4)[0] >= ROM_START,
                    f"{identity} unlinked sprite {row[1]:#x}")
            if [room, lid] not in parity["clamped"]:
                require(row[5:7] == (MOVEMENT[obj["movement_type"]],
                                     obj["movement_range_x"] | obj["movement_range_y"] << 4), identity)
            if policy.isdigit():
                callback = ids[script+"_Win"] if 1967 <= int(policy) <= 1969 else 0
                tid, pointers = commands.battle(row[-2], callback=callback)
                opponent, literals = sinnoh.battle(labels, identity)
                phases = ("Intro", "Defeat", "After", "Refusal")[:len(literals)]
                require(tid == int(policy) == a["id"] and a["slot"] == tid-1903 and a["opponent"] == opponent
                        and a["double"] == (len(literals) == 4) and seen.setdefault(tid, opponent) == opponent
                        and set(a["dialogue"]) == set(phases)
                        and pointers == tuple(ids[script+"_"+p] for p in phases), identity)
                refs += len(pointers)
                counts[tid] += 1
                if 2028 <= tid <= 2364:
                    regular += len(pointers)
                record, team = sinnoh.trainer_party(parties[opponent], tid, a["double"])
                party, = unpack(maps.rom, "<I", bank + 52*tid + 8)
                params, = unpack(maps.rom, "<B", bank + 52*tid + 30)
                require(digest(record.encode()) == a["party_hash"] and params >> 5 == len(team) == a["party_size"]
                        and params & 3 == a["double"], f"{tid} Morti party metadata")
                for i, (species, level, item, moves) in enumerate(team):
                    data = unpack(maps.rom, "<4HHH2xB", party + 36*i + 12)
                    require(data == (*[ids[m] for m in moves], *((0,)*(4-len(moves))), ids[species], ids[item], level)
                            and 1 <= data[4] <= 493, f"{tid} Morti party member {i}")
                if counts[tid] == 1:
                    total += len(team)
                    if 2028 <= tid <= 2364:
                        ordinary += len(team)
            elif policy != "mart":
                require(set(commands.messages(row[-2])) == {ids[script+"_Text"]}, identity)
            for phase, expected in a["dialogue"].items():
                raw = script_text(maps.rom, ids[script+"_"+phase])
                require(digest(raw) == expected, f"{identity} {phase} hash")
                sinnoh.canon(identity, flatten_text(raw))
                expanded = raw.replace(b"\xfd\x01", bytes([max(range(256), key=widths.__getitem__)]) * 7)
                lines.extend(measure(expanded, widths, identity))
        require(next(rows, None) is None and len(actors) == 647, "Incomplete Morti projection")
    require(policies == dict(pure=273, alternate=1, default=6, choice=2, deny=184, protected=3, story=53, mart=6),
            str(policies))
    require(set(counts) == set(range(1967, 1972)) | set(range(2028, 2371)) and len(set(seen.values())) == 348
            and Counter(counts.values()) == {1: 337, 2: 11} and (regular, refs, ordinary, total) == (1066, 1099, 680, 700),
            "Morti roster")
    require(parity["palette_peak"] <= 14 and parity["viewport_peak"] <= 16
            and max(lines) == parity["max_line_px"] <= 208, "Morti budgets")
    audit_casts(maps, ids, world)
    audit_stores(maps, ids)
    print("PASS 359 Morti trainers, 348 opponents, 700 party members, 1099 trainer texts, 282 residents,",
          max(lines), "px")


def audit_legacy(world, maps, ids, old_world, previous, old_ids):
    """Compare protected local IDs and trainer data across relocation of the ROM."""
    actors = world["kanto_parity"]["actors"]
    retired = {(a["map"], a["local_id"]) for a in old_world["kanto_living"]["trainers"]}
    restored = {(a["map"], a["local_id"]) for a in actors}
    require(len(retired) == 37 and len(retired - restored) == 13, "M8 slot allocation")
    scripts = {addr: ids[name] for name, addr in old_ids.items()
               if isinstance(addr, int) and addr >= ROM_START and name in ids}
    protected = 0
    for room in world["kanto_polish_obj_palette_budget"]:
        if room == RETIRED_PLATFORM:
            require(previous.header(room) == maps.header(room) == 0, "Reserved platform was reused")
            continue
        old, new = previous.rows(room)[0], before_items(world, room, maps.rows(room)[0], ids)
        require(len(new) >= len(old), f"{room} lost its prefix")
        for i, row in enumerate(old):
            slot = room, i + 1
            if slot in restored:
                require(not row[-1], f"{slot} overwrote a hide flag")
            elif slot in retired:
                require(new[i][2:4] == (-128, -128) and new[i][7:] == (0, 0, 0, 0), f"{slot} still spawns")
            else:
                require(new[i] == (*row[:-2], scripts.get(row[-2], row[-2]), row[-1]), f"{slot} changed")
                protected += 1
        require(all((room, row[0]) in restored and row[7] == 1 for row in new[len(old):]),
                f"Unexpected append in {room}")

    require(protected == 392, "Kanto protected slots")
    parity = world["johto_parity"]
    changes = {(a["map"], a["local_id"]): a for a in parity["actors"]}
    holes = set(map(tuple, parity["retired"]))
    retired = {(a["map"], a["local_id"]) for a in old_world["johto_living"]["trainers"]}
    ordinary = {a["script"] for a in old_world["johto_living"]["actors"]}
    ordinary -= {a["script"] for a in old_world["johto_story"]["actors"].values()}
    ordinary.discard("HorizonM84_JOHTO_GOLDENROD_CITY_Resident3")
    replaceable = {old_ids[n] for n in ordinary}
    legacy = {a["id"]: a["script"] for a in old_world["johto_m92"]["trainers"]}
    legacy.update({tid: "HorizonM2b_HORIZON_" + label for tid, label in johto.LEGACY.items() if tid < 864})
    rooms = set().union(*(old_world[key]["obj_palettes"] for key in ("johto_living", "johto_m92", "johto_m93")))
    require(len(retired) == 37 and retired <= holes | changes.keys() and len(holes & retired) == 8
            and holes - retired == {("MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_STORAGE", 4)}, "Retired Johto slots")
    johto_protected = 0
    for room in rooms:
        old, new = previous.rows(room)[0], before_items(world, room, maps.rows(room)[0], ids)
        require(len(new) >= len(old), room)
        for i, row in enumerate(old):
            key = room, i+1
            require(row[-1] == new[i][-1], f"{key} lost a flag")
            if key in holes:
                require(not row[-1] and new[i][2:4] == (-128, -128) and not any(new[i][7:]), str(key))
            elif key in changes:
                tid = changes[key].get("id")
                require(not row[-1] and (key in retired or
                        (row[-2] == old_ids[legacy[tid]] if tid else row[-2] in replaceable)),
                        f"{key} overwrote a protected role")
            else:
                require(new[i] == (*row[:-2], scripts.get(row[-2], row[-2]), row[-1]), f"{key} changed")
                johto_protected += 1
        require(all((room, row[0]) in changes and not row[-1] for row in new[len(old):]), f"{room} append")
    require(johto_protected == 374 and len(rooms) == 197, "Johto protected slots")
    parity = world["sinnoh_parity"]
    changes = {(a["map"], a["local_id"]): a for a in parity["actors"]}
    moved = {(a["map"], a["local_id"]): a for a in parity["moved"]}
    holes = set(map(tuple, parity["retired"]))
    retired = {old_ids[a["script"]] for a in old_world["sinnoh_living"]["trainers"]}
    retired.update(old_ids[f"HorizonM94_Trainer{i}"] for i in range(2020, 2028))
    ordinary = {old_ids[a["script"]] for a in old_world["sinnoh_living"]["actors"]}
    ordinary.update(addr for n, addr in old_ids.items() if re.fullmatch(r"HorizonM94_\w+_\d+_\d+", n))
    gyms = {old_ids[f"HorizonSinnoh_{role}Trainer{i}"]: start+i for role, start, count in
            (("Clock", 1967, 3), ("Terrace", 1970, 2)) for i in range(count)}
    rooms = set().union(*(old_world[key]["obj_palettes"] for key in ("sinnoh_living", "sinnoh_m94a", "sinnoh_m94b")))
    preserved = replaced = 0
    for room in rooms:
        old, new = previous.rows(room)[0], before_items(world, room, maps.rows(room)[0], ids)
        require(len(new) >= len(old), room)
        for i, row in enumerate(old):
            key = room, i+1
            require(row[-1] == new[i][-1], f"{key} lost a flag")
            if row[-2] in retired:
                require(key in changes or key in holes, f"Unretired {key}")
                replaced += 1
            if key in holes:
                require(row[-2] in retired and not row[-1] and new[i][2:4] == (-128, -128)
                        and not any(new[i][7:]), str(key))
            elif key in changes:
                require(not row[-1] and (row[-2] in ordinary | retired or
                        (row[-2] in gyms and gyms[row[-2]] == changes[key]["id"] and row[2:4] == new[i][2:4])),
                        f"{key} displaced a protected role")
            else:
                xy = sinnoh.point(moved[key]) if key in moved else row[2:4]
                require(new[i] == (*row[:2], *xy, *row[4:-2], scripts.get(row[-2], row[-2]), row[-1]), str(key))
                preserved += 1
        require(all((room, row[0]) in changes and not row[-1] for row in new[len(old):]), f"{room} append")
    require((len(rooms), replaced, len(moved), len(holes)) == (411, 56, 5, 7), "Sinnoh prefixes")
    print("PASS", preserved, "preserved Sinnoh slots, five moves, seven holes, 56 retired opponents")
    offsets = {id(t): next(size for name, _, size, _ in _elf_symbols(t.elf) if name == "gTrainers") // 3
               for t in (previous, maps)}

    def trainer(table, symbols, tid):
        start = symbols["gTrainers"] - ROM_START + offsets[id(table)] + tid * 52
        entry = table.rom[start:start + 52]
        ptr = struct.unpack_from("<I", entry, 8)[0] - ROM_START
        party = tuple(table.rom[ptr+36*i+8:ptr+36*(i+1)] for i in range(entry[30] >> 5))
        return entry[:8], entry[12:], party

    for tid in range(881, 1904):
        if tid == 1201 and "m164" in world:
            require(trainer(previous, old_ids, tid) == (bytes(8), bytes(40), ()),
                    "Koichi would replace a released Kanto trainer")
            party = trainer(maps, ids, tid)[2]
            require([struct.unpack_from("<H4xB", mon, 12) for mon in party] ==
                    [(ids["SPECIES_HITMONLEE"], 37), (ids["SPECIES_HITMONCHAN"], 37)],
                    "Koichi party in previously unused slot 1201")
        elif not 979 <= tid <= 1200:
            require(trainer(previous, old_ids, tid) == trainer(maps, ids, tid), f"Changed legacy opponent {tid}")
    for tid in (*range(855, 858), *range(864, 881), *range(2933, 2982), *range(1904, 1967), *range(1972, 2028)):
        require(trainer(previous, old_ids, tid) == trainer(maps, ids, tid), f"Changed legacy opponent {tid}")
    print("PASS 374 protected Johto slots across 197 maps, nine holes and 37 retired trainer records")
    print("PASS", protected, "protected Kanto slots and all legacy Kanto trainer records")


def audit(receipt, ids, maps):
    audit_budgets(receipt, [])
    measured = receipt["measured"]
    require(measured["save_block1_bytes"] == 14144 and measured["hzsv_v3_trainer_defeat_bits"] == 4096,
            "Release save layout changed")
    parity = receipt["conversion"]["m5_world"]["kanto_parity"]
    actors = parity["actors"]
    commands = Scripts(maps.rom, ids)
    widths = unpack(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    counts = Counter()
    measured = []
    headers = linked_header_names(maps)
    manifest = json.loads(MANIFEST.read_text())
    require(len(actors) == len(manifest) == 400, "Incomplete donor inventory")
    with archive("kanto", PATHS) as (source, commit):
        require(commit == parity["commit"] == receipt["donor_commits"]["kanto"], "Wrong source")
        labels = Labels(f.read_text() for f in [source / "data/scripts/trainers.inc",
                                               *(source / "data/maps").glob("*/*.inc")])
        donors = {}
        for path in (source / "data/maps").glob("*/map.json"):
            if path.parent.name + "_Frlg" in headers.values():
                donors[path.parent.name] = json.loads(path.read_text())
        require(len(donors) == 192, "Missing linked FireRed maps")
        audit_inventory(donors, labels, manifest)
        for actor, (name, index, lid, policy, identity) in zip(actors, manifest, strict=True):
            obj = donors[name]["object_events"][index-1]
            require(obj["script"] == actor["identity"] == identity and actor["local_id"] == lid
                    and (name, index, policy) == (actor["donor_map"], actor["donor_object"], actor["policy"]), identity)
            room = actor["map"]
            row = maps.rows(room)[0][lid-1]
            gfx = obj["graphics_id"].removeprefix("OBJ_EVENT_GFX_")
            require(row[:7] == (lid, ids["OBJ_EVENT_GFX_" + GRAPHICS.get(gfx, gfx)], actor["x"], actor["y"],
                                obj["elevation"], MOVEMENT[actor["movement_type"]],
                                actor["movement_range_x"] | actor["movement_range_y"] << 4)
                    and row[8:] == (int(obj["trainer_sight_or_berry_tree_id"]), ids[actor["script"]], 0), identity)
            if [room, lid] not in parity["clamped"] and (name, lid) not in COUNTERS:
                require(row[5:7] == (MOVEMENT[obj["movement_type"]],
                                     obj["movement_range_x"] | obj["movement_range_y"] << 4), identity)
            require(row[2:4] == POSITIONS.get(identity, (obj["x"], obj["y"])), identity)
            hashes = actor["dialogue"]
            if policy.isdigit():
                tid, pointers = commands.battle(row[-2])
                require(row[7] == 1 and tid == int(policy) == actor["id"] and actor["slot"] == tid-880
                        and labels.battle(identity, IGNORED_CALLBACKS)[0] == actor["opponent"], identity)
                phases = ("Intro", "Defeat", "After", "Refusal")[:len(pointers)]
                require(pointers == tuple(ids[actor["script"]+"_"+p] for p in phases), identity)
                counts[tid] += 1
            else:
                require(not row[7] and bool(hashes) != policy.endswith("-fallback"), identity)
                if hashes:
                    require(set(commands.messages(row[-2])) <= {ids[actor["script"]+"_"+p] for p in hashes}, identity)
            for phase, expected in hashes.items():
                raw = script_text(maps.rom, ids[actor["script"]+"_"+phase])
                require(digest(raw) == expected, f"{identity} {phase} hash")
                expanded = raw.replace(b"\xfd\x01", bytes([max(range(256), key=widths.__getitem__)]) * 7)
                measured.extend(measure(expanded, widths, identity))
        party_audit(maps, ids, actors, source)
    require(set(counts) == set(range(979, 1201)) and Counter(counts.values()) == {1: 215, 2: 7}, "Pair slots")
    for room, total in (("MAP_ROUTE1", 0), ("MAP_VERMILION_CITY_GYM", 3), ("MAP_SAFFRON_CITY_DOJO", 4)):
        require(sum(o[7] == 1 for o in maps.rows(room)[0]) == total, room)
    require(any(a["identity"].endswith("_Ronald") and a["map"] == "MAP_ROUTE21_NORTH"
                and (a["x"], a["y"]) == (7, 27) for a in actors), "Ronald")
    audit_johto(receipt, ids, maps, commands, widths)
    audit_sinnoh(receipt, ids, maps, commands, widths)
    require(topology(maps) == expected_topology(ids), "Topology or flag owner drift")
    names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items()}
    rows = [maps.rows(names[p]) for p in headers]
    world = receipt["conversion"]["m5_world"]
    projected = [before_items(world, names[p], row[0], ids) for p, row in zip(headers, rows, strict=True)]
    require(sum(len(r[0]) - len(old) for r, old in zip(rows, projected, strict=True))
            == 72 * ("kanto_items" in world) + 96 * ("johto_items" in world) + 241 * ("sinnoh_items" in world)
            + 8 * ("m161" in world) + 6 * ("m163" in world) + 4 * ("m164" in world)
            + 4 * ("m165" in world) + 38 * ("m166" in world), "M15–M16.6 suffix")
    flags = sum(bool(o[-1]) for objects in projected for o in objects)
    regional = sum(bool(o[-1]) for name, objects in zip(headers.values(), projected)
                   if name.startswith(("Kanto_", "Johto_", "Sinnoh_")) or name.endswith("_Frlg") for o in objects)
    require((len(rows), sum(len(data[1]) for data in rows), flags, regional) == (*world_totals(ids), 1849, 704),
            "World inventory")
    require(parity["palette_peak"] <= 14 and parity["viewport_peak"] <= 16, "Object budget")
    print("PASS 229 actors / 222 opponents, 171 residents,", max(measured), "px,", *world_totals(ids), "maps and warps, 704 flags")


def message_is(game, label):
    # Compare the complete expanded field text, including multi-page replies.
    raw = game.gba.read(game.symbols[label], 1000)
    text, end, _ = raw.partition(b"\xff")
    name = game.gba.read(game.blocks()[1], 8).split(b"\xff")[0]
    expected = text.replace(b"\xfd\x01", name) + end
    require(end and len(expected) <= 1000, f"{label} overflow")
    return game.gba.read(game.symbols["gStringVar4"], len(expected)) == expected


def victory(game, tid):
    if 881 <= tid <= 1903:
        return defeated(game, tid)
    if 1904 <= tid <= 2926:
        bit = tid - 1903
        return bool(game.record()[512+128*SINNOH+bit//8] & (1 << (bit%8)))
    bit = 900 + tid - 2933 if 2933 <= tid <= 2969 else johto.slot(tid)
    return bool(game.record()[512+128*JOHTO+bit//8] & (1 << (bit%8)))


def route42(rom, ids, out, actors):
    # Tully must be addressable by A despite his non-trainer template.
    # Benjamin must notice the player from above the relocated anchor.
    with cartridge(rom, ids, out, "route42") as (game, _, _):
        game.new_game(JOHTO)
        game.at(PROFESSORS[JOHTO])
        game.starter_menu(JOHTO, 0)
        train(game)
        clear_ordinary(game, (3110, 3112))
        for tid in (3110, 3112):
            actor, = (a for a in actors if a.get("id") == tid)
            game.prepare_campaign_party()
            if tid == 3110:
                position_for(game, actor)
                game.gba.press(A)
            else:
                game.warp(actor["map"], 85, 13)
                require(game.object_tile(1) == (84, 14) and game.object_tile(actor["local_id"]) == (85, 14),
                        "Strength and Benjamin must coexist")
            game.wait(lambda: message_is(game, actor["script"] + "_Intro"), actor["identity"], 2400)
            game.wait(lambda: game.callback("CB2_InitBattle"), "Route 42 battle", 2400, A)
            require(game.read("gTrainerBattleParameter", 16, 2) == tid, "Wrong Route 42 opponent")
            game.settle("Route 42 victory", 18000)
            require(game.read("gBattleOutcome", 8) == 1 and victory(game, tid), actor["identity"])
            print("PASS Route 42", actor["identity"], "interaction" if tid == 3110 else "sight")


def ice(rom, ids, out, actors):
    # Start three ice tiles away. Release the direction after the initial
    # step and let native forced movement run until it hits the stopper.
    for a in actors:
        if a["map"] != johto.ICE or "id" not in a:
            continue
        x, y = a["x"], a["y"]
        dx, dy = (0, 1) if x == 5 else (-1, 0) if x == 8 else (1, 0)
        for won in (False, True):
            with cartridge(rom, ids, out, f"ice-{a['id']}-{won}") as (game, _, _):
                game.new_game(JOHTO)
                game.at(PROFESSORS[JOHTO])
                game.starter_menu(JOHTO, 0)
                if won:
                    game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETTRAINERFLAG"], a["id"]))
                game.warp(johto.ICE, x-3*dx, y-3*dy)
                require(victory(game, a["id"]) == won and live_object(game, a["local_id"]), a["identity"])
                game.gba.step(10, DIRECTIONS[dx, dy])
                game.gba.step(65)
                require(game.tile() == (x-dx, y-dy) and game.object_tile(a["local_id"]) == (x, y),
                        f"{a['identity']} ice stop at {game.tile()}")
        print("PASS ice collision before and after defeat", a["identity"])


def start_region(game, region):
    # The M5 menu offers Johto and Kanto. Use the same Sinnoh home
    # fixture as the four-region historical Continue checks.
    opening = KANTO if region == SINNOH else region
    game.new_game(opening)
    game.at(PROFESSORS[opening])
    game.starter_menu(opening, 0)
    if region == SINNOH:
        set_fixture_home(game, SINNOH)
        game.warp("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5)


def conversations(rom, ids, out, actors, region=KANTO):
    flags = {"PROTON": 196, "BEASTS": 201, "JASMINE": 205}
    with cartridge(rom, ids, out, f"residents-{region}") as (game, _, _):
        start_region(game, region)
        if region == JOHTO:
            clear_ordinary(game)
        if region == SINNOH:
            clear_sinnoh(game)
        data = rom.read_bytes()
        for a in actors:
            choice = a["policy"] == "choice"
            policy = a["policy"]
            silph = policy == "silph" and a["map"].startswith("MAP_SAFFRON_CITY")
            if not (choice or policy in flags or policy.startswith("badge") or silph):
                continue
            for enabled in (False, True):
                if policy in flags:
                    game.campaign_flag(region, flags[policy], enabled)
                elif policy.startswith("badge"):
                    _set_hzsv_badges(game, [(1 << int(policy[-1])) if enabled else 0, 0, 0, 0])
                elif not choice:
                    game.campaign_flag(KANTO, 199, enabled)
                if region in (JOHTO, SINNOH):
                    game.warp(a["map"], *a["approach"])
                else:
                    warp_near(game, data, a)
                face_resident(game, data, a["map"], a["local_id"], (a["x"], a["y"]))
                before = game.record()
                game.gba.press(A)
                phase = "_Cleared" if enabled and not choice else "_Text"
                game.wait(lambda: message_is(game, a["script"] + phase), a["identity"], 1200)
                if choice:
                    game.yes(a["identity"], accept=enabled, advance=True)
                    reply = a["script"] + ("_Yes" if enabled else "_No")
                    game.wait(lambda: message_is(game, reply), reply, 1200)
                game.settle(a["identity"], 4800)
                require(before == game.record(), "Flavor dialogue changed progression")
            print("PASS both dialogue branches", a["identity"])


def double_test(rom, ids, out, partners):
    require(len(partners) == 2, "Incomplete double battle")
    region = JOHTO if partners[0]["map"].startswith("MAP_JOHTO_") else KANTO
    if partners[0]["map"].startswith("MAP_SINNOH_"):
        region = SINNOH
    for i, actor in enumerate(partners):
        with cartridge(rom, ids, out, f"double-{actor['id']}-{i}") as (game, _, _):
            start_region(game, region)
            train(game)
            if region == JOHTO:
                clear_ordinary(game, (actor["id"],))
            if region == SINNOH:
                clear_sinnoh(game, (actor["id"],))
            position_for(game, actor)
            game.gba.press(A)
            game.wait(lambda: message_is(game, actor["script"] + "_Refusal"), "one-mon refusal", 900)
            game.settle("refusal")
            require(not victory(game, actor["id"]), "Refusal counted as a victory")
            game.write(ids["gParties"] + 100, game.party())
            game.write(ids["gPartiesCount"], bytes([2]))
            if i:
                _set_hzsv_badges(game, [255, 0, 0, 0])
            game.gba.press(A)
            game.wait(lambda: message_is(game, actor["script"] + "_Intro"), "pair intro", 900)
            game.wait(lambda: game.callback("CB2_InitBattle"), "double battle", 2400, A)
            game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "send out", 4800, A)
            target = 37 if i else 5
            levels = [target-min(3, actor["party_size"]-j-1) for j in range(2)]
            require(game.read("gBattleTypeFlags") & 1 and
                    [game.party(j, enemy=True)[84] for j in range(2)] == levels, "Double levels")
            game.settle("pair victory", 18000)
            require(game.read("gBattleOutcome", 8) == 1 and victory(game, actor["id"]), "Double defeat bit")
            other = partners[1-i]
            position_for(game, other)
            game.gba.press(A)
            game.wait(lambda: message_is(game, other["script"] + "_After"), "other partner", 900)
            print("PASS refusal, victory, shared defeat and partner revisit", actor["identity"], target)


def historical_save(private, ids, room, pos, legacy, won):
    game, _ = open_game(private, ids)
    try:
        region = {2934: JOHTO, 1973: SINNOH}.get(legacy, KANTO)
        start_region(game, region)
        game.warp(room, *pos)
        actor = live_object(game, 3 if legacy in (940, 2934, 1973) else 2)
        require(actor and actor[7] == 1 and actor[29] == 1, "Missing live M8 trainer before Save")
        if won:
            game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETTRAINERFLAG"], legacy))
            if region == JOHTO:
                game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETTRAINERFLAG"], 863))
                require(victory(game, 863), "Could not set Joey's original bit")
        require(victory(game, legacy) == won, "Legacy fixture flag")
        return native_save(game), os.getpid()
    finally:
        game.gba.close()


def resume(private, ids, actors, old, won, evidence):
    saved, pid = evidence
    game, _ = open_game(private, ids)
    try:
        state = Game.continue_game(game)
        require(pid != os.getpid() and all(saved[key] == state[key] for key in
                                          ("location", "position", "save_counter", "hzsv"))
                and victory(game, old) == won,
                "Cold Continue mutated HZSV")
        require(live_object(game, FOLLOWER), "Missing restored follower")
        live_count = 0
        for a in actors:
            lid = a["local_id"]
            template = game.gba.read(game.blocks()[0] + OBJECT_TEMPLATES_OFFSET + (lid-1)*24, 24)
            radius = a["movement_range_x"] | a["movement_range_y"] << 4
            kind, sight = int(a["trainer_type"] == "TRAINER_TYPE_NORMAL"), int(a["trainer_sight_or_berry_tree_id"])
            gfx, move = ids[a["graphics_id"]], MOVEMENT[a["movement_type"]]
            require(struct.unpack_from("<BHxhhBBBxHHIH", template) ==
                    (lid, gfx, a["x"], a["y"], a["elevation"], move, radius, kind, sight, ids[a["script"]], 0),
                    f"Stale saved template {lid}")
            if kind:
                require(victory(game, a["id"]) == (a["id"] == 863 and won),
                        "Retained identity lost its bit or a retired bit was reused")
            obj = live_object(game, lid)
            if obj:
                live_count += 1
                require(struct.unpack_from("<HBB", obj, 4) == (gfx, move, kind) and obj[25] == radius and obj[29] == sight
                        and struct.unpack_from("<hh", obj, 12) == (a["x"]+7, a["y"]+7), f"Stale live actor {lid}")
        require(live_count and (old != 943 or live_object(game, 2)), "No replacement actor verified")
        if old == 2934:
            require(live_object(game, 1) and live_object(game, 2), "Joey or Route 30 resident missing")
        if old == 940:
            require(not live_object(game, 3), "Retired Route 1 trainer respawned")
        print("PASS cold Continue", actors[0]["map"], "old victory", won, "templates", len(actors), "live", live_count)
    finally:
        game.gba.close()


def sinnoh_live(rom, ids, maps, out, conversion, actors):
    from gba_m131_verify import Playtest, stores
    with cartridge(rom, ids, out, "stores", Playtest) as (game, shot, _):
        game.results, game.widths = [], {}
        game.maps, game.out, game.shot = maps, out, shot
        stores(game, conversion)
    with cartridge(rom, ids, out, "gyms") as (game, _, _):
        start_region(game, SINNOH)
        train(game)
        for tid in (1970, 1971, 1967, 1968, 1969):
            actor, = (a for a in actors if a.get("id") == tid)
            game.prepare_campaign_party()
            position_for(game, actor)
            game.gba.press(A)
            game.wait(lambda: message_is(game, actor["script"]+"_Intro"), actor["identity"], 1200)
            game.wait(lambda: game.callback("CB2_InitBattle"), "Gym trainer", 2400, A)
            require(game.read("gTrainerBattleParameter", 16, 2) == tid, "Wrong Gym trainer")
            game.settle("Gym trainer victory", 18000)
            require(game.read("gBattleOutcome", 8) == 1 and victory(game, tid), actor["identity"])
            print("PASS gym victory", tid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit-only", action="store_true")
    parser.add_argument("--kanto-only", action="store_true", help="limit live drills to Kanto")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    ids = symbols(rom) | ids
    audit(receipt, ids, maps)
    if not args.previous and args.audit_only:
        return
    if not args.previous:
        parser.error("--previous must point to an alpha-1.4.0 bundle")
    actors = receipt["conversion"]["m5_world"]["kanto_parity"]["actors"]
    johto_actors = receipt["conversion"]["m5_world"]["johto_parity"]["actors"]
    sinnoh_actors = receipt["conversion"]["m5_world"]["sinnoh_parity"]["actors"]
    pin = Path(__file__).resolve().parents[1] / "config/release-alpha-1.4.0.json"
    previous, old, old_ids, old_maps = load_bundle(args.previous, json.loads(pin.read_text())["rom"]["sha256"])
    audit_legacy(receipt["conversion"]["m5_world"], maps, ids, old["conversion"]["m5_world"], old_maps, old_ids)
    if args.audit_only:
        return
    old_ids = symbols(previous) | old_ids
    with tempfile.TemporaryDirectory() as tmp:
        overlaps = [a for a in johto_actors if a["identity"] in
                    ("Route30_EventScript_Bugcatcher_Don", "Route29_EventScript_Youngster")]
        overlaps += [a for a in sinnoh_actors if a.get("id") == 2075]
        require(len(overlaps) == 3, "Missing historical overlap fixture")
        for actor in ([] if args.kanto_only else overlaps):
            name = actor["identity"]
            region = KANTO if actor.get("id") == 2075 else JOHTO
            private = Path(tmp) / ROM_NAME
            private.with_suffix(".sav").unlink(missing_ok=True)
            shutil.copyfile(previous, private)
            snapshot, pid = fresh_process(write_overlap, private, old_ids, actor, region)
            shutil.copyfile(rom, private)
            fresh_process(continue_overlap_save, private, ids, actor, snapshot, pid, args.out, slug=name)
            print("PASS alpha-1.4.0 player overlap", name)
        for room, pos, tid in (("MAP_SINNOH_ROUTE_202", (11, 18), 1973),
                               ("MAP_JOHTO_ROUTE30", (25, 30), 2934), ("MAP_ROUTE3", (34, 9), 943), ("MAP_ROUTE1", (16, 16), 940)):
            if args.kanto_only and tid not in (940, 943):
                continue
            for won in (False, True):
                private = Path(tmp) / ROM_NAME
                private.with_suffix(".sav").unlink(missing_ok=True)
                shutil.copyfile(previous, private)
                proof = fresh_process(historical_save, private, old_ids, room, pos, tid, won)
                shutil.copyfile(rom, private)
                fresh_process(resume, private, ids, [a for a in actors+johto_actors+sinnoh_actors if a["map"] == room], tid, won, proof)
    if args.kanto_only:
        conversations(rom, ids, args.out, actors)
        for tid in sorted({a["id"] for a in actors if a.get("double")}):
            double_test(rom, ids, args.out, [a for a in actors if a.get("id") == tid])
        return
    sinnoh_live(rom, ids, maps, args.out, receipt["conversion"], sinnoh_actors)
    conversations(rom, ids, args.out, sinnoh_actors, SINNOH)
    conversations(rom, ids, args.out, johto_actors, JOHTO)
    route42(rom, ids, args.out, johto_actors)
    ice(rom, ids, args.out, johto_actors)
    verify_spear_companion_battles(rom, ids, receipt["conversion"], args.out)
    print(f"PASS Spear Pillar partner {linked_trainer_count(ids)+3} and cold Continue")
    conversations(rom, ids, args.out, actors)
    verify_summit_continue(rom, ids, args.out)
    callbacks = elf_symbols(maps.elf, {"SaveConfirmInputCallback", "SaveOverwriteInputCallback", "SaveSuccessCallback"})
    verify_battle_pyramid_continue(rom, ids | callbacks)
    actors = sinnoh_actors + johto_actors + actors
    for tid in sorted({a["id"] for a in actors if a.get("double")}):
        double_test(rom, ids, args.out, [a for a in actors if a.get("id") == tid])


if __name__ == "__main__":
    main()
