#!/usr/bin/env python3
"""Compare M15 items with the pinned donor, then test the linked M5 cartridge and FLASH."""

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import shutil
import struct
import tempfile

from ds_to_gba import johto_items_m5 as johto, kanto_items_m5 as kanto, sinnoh_items_m5 as sinnoh
from ds_to_gba.donor_items_m5 import FIND, ITEMFINDER, assignments, check_positions, hidden_word
from ds_to_gba.donor_parity_m5 import archive, digest
from ds_to_gba.donor_placement_m5 import scene_cells, viewport
from ds_to_gba.kanto_living_m5 import PICKUP_SLOTS, point
from ds_to_gba.sinnoh_reach_m5 import STRENGTH_BOULDERS, TravelGraph
from gba_m3_verify import A, JOHTO, KANTO, SINNOH, LEFT, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m4_sinnoh_battery import native_save
from gba_m5_verify import FOLLOWER, OBJECT_TEMPLATES_OFFSET, ROM_NAME, live_object, open_game
from gba_m56_playtest import _set_hzsv_field_actions, parse_all_elf_map_symbols
from gba_m83_verify import DIRECTIONS, MOVEMENT, before_items, native_flag, pickup_template, position_for
from gba_m85_verify import palette_count, pickup_approach
from gba_m86_verify import script_text
from gba_m9_verify import ROOT, audit_budgets, event_flag, linked_header_names, load_bundle, read, require, spawned_actor
from gba_m95_verify import hidden_events, topology, expected_topology, world_totals
from gba_m104_verify import measure
from gba_m14_verify import start_region
from gba_m123_verify import terrain
from gba_save_restart_test import FLASH_BYTES, Game, flash_hzsv

LOOKOUT = "MAP_ROUTE11_EAST_ENTRANCE_2F"
ECRUTEAK = "MAP_JOHTO_ECRUTEAK_CITY_POKEMON_CENTER_2F"
FOREST = "MAP_VIRIDIAN_FOREST"
ROUTE207 = sinnoh.AIDE["map"]
TRAIL = (ROUTE207, 10, 25, UP)


def linked_objects(objects, ids):
    motion = {v: k for k, v in MOVEMENT.items()}
    for _, gfx, x, y, _, move, radius, _, _, script, flag in objects:
        graphics = next((name for name in STRENGTH_BOULDERS if ids.get(name) == gfx), "")
        yield spawned_actor(dict(x=x, y=y, graphics_id=graphics, movement_range_x=radius & 15,
                                 movement_range_y=radius >> 4, movement_type=motion.get(move, "MOVEMENT_TYPE_NONE"),
                                 flag=str(flag), script=FIND if script == ids[FIND] else str(script)))


def audit(receipt, ids, maps):
    world = receipt["conversion"]["m5_world"]
    items = world["kanto_items"]
    measured = receipt["measured"]
    audit_budgets(receipt, [])
    require((measured["save_block1_bytes"], measured["hzsv_v3_trainer_defeat_bits"]) == (14144, 4096), measured)
    print("PASS linked bytes", measured)
    headers = linked_header_names(maps)
    names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items()}
    donors = {name[:-5]: names[p] for p, name in headers.items() if name.endswith("_Frlg")}
    with archive("kanto", kanto.PATHS) as (source, commit):
        raw, census = kanto.inventory(source, donors)
    require(items["commit"] == commit == receipt["donor_commits"]["kanto"] and census == items["census"],
            "FireRed archive mismatch")
    manifest = json.loads(kanto.MANIFEST.read_text())
    require(items["manifest_sha256"] == digest(kanto.MANIFEST.read_bytes()), "Manifest drift")
    assigned = dict(assignments("kanto", manifest, raw, PICKUP_SLOTS))
    entries = items["visible"] + items["hidden"]
    require(len(entries) == len(assigned) == 176 and Counter(r["flag_id"] for r in entries)
            == Counter(assigned.values()), "Missing or duplicated donor assignment")
    require(len(items["visible"]) == 77 and sum(r["item"].startswith("ITEM_TM") for r in entries) == 12,
            "Visible or TM census")
    historical = world["kanto_living"]["pickups"]
    require(Counter(r["flag_id"] for r in historical) == Counter(PICKUP_SLOTS)
            and sorted(set(PICKUP_SLOTS) - set(assigned.values())) == items["retired"]
            and len(items["retired"]) == 40, "M8.3 flag migration")
    print("PASS 192 maps", census, "77 visible, 99 hidden, 12 TMs, five reused flags, 40 holes")
    hns = world["johto_items"]
    linked = {header: names[p] for p, header in headers.items()}
    donors = {name: linked[johto.horizon_map_dir_name(name)] for name in johto.SOURCES}
    with archive("johto_gba", johto.PATHS) as (source, commit):
        inventory, census = johto.inventory(source, donors)
    require(hns["commit"] == commit == receipt["donor_commits"]["johto_gba"] and census == hns["census"]
            and hns["manifest_sha256"] == digest(johto.MANIFEST.read_bytes()), "HnS archive or manifest drift")
    legacy = johto.historical(world)
    slots = {r["flag_id"] for r in legacy}
    require(len(slots) == 100 and not slots.intersection(PICKUP_SLOTS)
            and johto.migration(legacy, hns) == hns["migration"], "M8.4 / M9.2 / M9.3 migration")
    flags = dict(assignments("johto", json.loads(johto.MANIFEST.read_text()), inventory, slots))
    johto_entries = hns["visible"] + hns["hidden"]
    require(len(hns["visible"]) == 150 and len(hns["hidden"]) == 66
            and Counter(r["flag_id"] for r in johto_entries) == Counter(flags.values())
            and sum(r["item"].startswith("ITEM_TM") for r in johto_entries) == 6, "Johto item inventory")
    print("PASS HnS", census, "150 visible, 66 hidden, 6 TMs", hns["migration"])
    require(raw.keys().isdisjoint(inventory), "Ambiguous regional identity")
    raw.update(inventory)
    assigned.update(flags)
    entries = entries + johto_entries
    morti = world["sinnoh_items"]
    with archive("sinnoh_gba", sinnoh.PATHS) as (source, commit):
        original, census = sinnoh.inventory(source, linked)
    require(morti["commit"] == commit == receipt["donor_commits"]["sinnoh_gba"] and census == morti["census"]
            and morti["manifest_sha256"] == digest(sinnoh.MANIFEST.read_bytes()), "Morti archive or manifest drift")
    legacy = sinnoh.historical(world)
    released = {r["flag_id"] for r in legacy}
    require(len(released) == 66 and released.isdisjoint(slots | set(PICKUP_SLOTS))
            and sinnoh.migration(legacy, morti) == morti["migration"], "M8.5 / M9.4 migration")
    flags = dict(assignments("sinnoh", json.loads(sinnoh.MANIFEST.read_text()), original, released - sinnoh.TURNBACK))
    sinnoh_entries = morti["visible"] + morti["hidden"]
    machines = [r["item"] for r in sinnoh_entries if r["item"].startswith("ITEM_TM")]
    require(len(morti["visible"]) == 265 and len(morti["hidden"]) == 221
            and Counter(r["flag_id"] for r in sinnoh_entries) == Counter(flags.values())
            and len(machines) == len(set(machines)) == 21 and raw.keys().isdisjoint(original), "Sinnoh inventory")
    print("PASS Morti", census, "265 visible, 221 hidden, 21 TMs", morti["migration"])
    raw.update(original)
    assigned.update(flags)
    entries += sinnoh_entries
    slots.update(released)
    require(len(entries) == len(assigned) == len(set(assigned.values())) == 878, "Three-region flag collision")
    reserved = scene_cells()
    for mid, cells in sinnoh.reservations(world).items():
        reserved.setdefault(mid, set()).update(cells)
    expected, by_map, owners = [], defaultdict(list), Counter()
    for r in entries:
        key = r["donor_map"], r["kind"], r["index"]
        d = raw[key]
        room = d["map"]
        if key in original:
            target = sinnoh.OVERRIDES.get(key, point(d))
            elevation = sinnoh.ELEVATIONS.get(key, d["elevation"])
        else:
            target = (johto if key in inventory else kanto).OVERRIDES.get((room, point(d)), point(d))
            elevation = d["elevation"]
        require((r["map"], point(r), r["flag_id"], r["item"], r["quantity"])
                == (room, target, assigned[key], d["item"], d["quantity"]), key)
        if r["kind"] == "h":
            word = hidden_word(ids[d["item"]], ids["ITEMS_COUNT"], assigned[key], d["quantity"], r["underfoot"])
            require(r["elevation"] == elevation, key)
            expected.append((room, *target, elevation, word))
        else:
            script = "HorizonM94_" + r["item"][5:] if assigned[key] in sinnoh.TEMPLE else FIND
            require(r["graphics_id"] == "OBJ_EVENT_GFX_ITEM_BALL" and r["script"] == script
                    and r["trainer_sight_or_berry_tree_id"] == (r["item"] if script == FIND else "0")
                    and r["movement_type"] == "MOVEMENT_TYPE_FACE_DOWN" and not r["movement_range_x"]
                    and not r["movement_range_y"] and r["quantity"] == 1, key)
            if point(d) != target:
                grid = maps.grid(maps.ids[room])
                elevation = grid[2][target[1] * grid[0] + target[0]] >> 12
            require(r["elevation"] == elevation, key)
        by_map[room].append(r)
    require(sorted(hidden_events(maps)) == sorted(expected), "BG coordinates, elevation, item, flags or quantity")
    peaks = dict.fromkeys(("kanto", "johto", "sinnoh"), (0, 0, 0))
    sinnoh_maps = set().union(*(world[k]["obj_palettes"] for k in ("sinnoh_living", "sinnoh_m94a", "sinnoh_m94b")))
    require(len(sinnoh_maps) == 411, "Incomplete Sinnoh coverage")
    warps_total = 0
    for packed in headers:
        mid = names[packed]
        objects, warps, coords, signs, borders = maps.rows(mid)
        warps_total += len(warps)
        owners.update(o[-1] for o in objects if o[-1])
        owners.update(0x1F4 + ((v >> 11) & 8191) for _, _, kind, v in signs if kind == 7)
        if mid in sinnoh_maps:
            region = "sinnoh"
        elif mid in donors.values():
            region = "johto"
        elif mid in world["kanto_polish_obj_palette_budget"]:
            region = "kanto"
        else:
            continue
        before_items(world, mid, objects, ids)
        # Compare the pickup manifest to its original placement and palette
        # budget. before_items validated the appended trees above. M16.6
        # separately checks the complete live viewport with those trees.
        trees = sum(room == mid for room, *_ in world.get("m166", {}).get("plots", ()))
        if trees:
            objects = objects[:-trees]
        actors = list(linked_objects(objects, ids))
        values = palette_count(maps.rom, ids, objects), viewport(actors), len(objects)
        peaks[region] = tuple(map(max, peaks[region], values))
        if mid not in by_map:
            continue
        require(len(set(row[:2] for row in signs)) == len(signs), mid + " overlapping BG events")
        room = dict(id=mid, object_events=actors, warp_events=[dict(x=x, y=y) for x, y, *_ in warps],
                    coord_events=[dict(x=x, y=y) for x, y, *_ in coords],
                    bg_events=[dict(x=x, y=y, type="sign") for x, y, k, _ in signs if k != 7])
        connections = [(side, offset, maps.grid(dest)) for side, offset, dest in borders]
        rows = [r.copy() for r in by_map[mid]]
        if mid == ROUTE207:
            rows.append(dict(sinnoh.AIDE, kind="v"))
        check_positions(maps.grid(packed), connections, room, rows, reserved.get(mid, set()), kanto.PUSHES.get(mid))
        if mid == ROUTE207:
            rows.pop()
        for r, linked in zip(by_map[mid], rows, strict=True):
            require(tuple(r["approach"]) == linked["approach"] and r["solid"] == linked["solid"], r)
    require((len(headers), warps_total) == world_totals(ids) and topology(maps) == expected_topology(ids), "World topology")
    virtual = {f for f in assigned.values() if 0x1000 <= f < 0x14C0}
    from ds_to_gba.pokedex_m164 import FLAGS
    extra = {FLAGS["Wayward"]} if "m164" in world else set()
    if "m165" in world:
        extra.update(range(0x11B0, 0x11B4))
    require(len(virtual) == 794 and virtual.isdisjoint(extra) and virtual | extra == {f for f in owners if 0x1000 <= f < 0x14C0}
            and all(owners[f] == 1 for f in virtual | extra | slots | set(PICKUP_SLOTS) | set(range(0x1F4, 0x264))),
            "Virtual, legacy or Hoenn flag collision")
    for region, values in peaks.items():
        data = world[region + "_items"]
        require(values == (data["palette_peak"], data["viewport_peak"], data["template_peak"])
                and all(a <= b for a, b in zip(values, (14, 16, 64), strict=True)), values)
    require(peaks == {"kanto": (11, 14, 27), "johto": (12, 12, 17), "sinnoh": (14, 16, 31)}, peaks)
    print("PASS", *world_totals(ids), "maps and warps, 878 reachable approaches including post-push candy, peaks", peaks)
    resident = maps.rows(ECRUTEAK)[0]
    floor = terrain(maps, ECRUTEAK)
    graph = TravelGraph(floor, {o[2:4] for o in resident}, False)
    require(resident[3][2:4] == (6, 8) and resident[3][-2:] == (ids[johto.AIDE], 0)
            and floor.warp_points and all((6, 9) in graph.reached(p) for p in floor.warp_points),
            "Ecruteak Itemfinder access")
    aide = maps.rows(LOOKOUT)[0]
    floor = terrain(maps, LOOKOUT)
    graph = TravelGraph(floor, {o[2:4] for o in aide}, False)
    require(aide[1][2:4] == (2, 6) and aide[1][-2:] == (ids[kanto.AIDE], 0)
            and floor.warp_points and all((2, 7) in graph.reached(p) for p in floor.warp_points), "Aide access")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    peak = max(max(measure(script_text(maps.rom, ids[label]), widths, label))
               for label in ("HorizonM15_Offer", "HorizonM15_Full", "HorizonM15_Tip"))
    require(peak == items["itemfinder"]["max_line_px"] and items["itemfinder"]["flag_id"] == ITEMFINDER
            and ids["ITEM_ITEMFINDER"] == ids["ITEM_DOWSING_MACHINE"] == 712, "Itemfinder ABI")
    label = "HorizonM15_Ecruteak"
    width = max(measure(script_text(maps.rom, ids[label]), widths, label))
    require(width == hns["itemfinder"]["max_line_px"] <= 208 and hns["itemfinder"]["flag_id"] == ITEMFINDER,
            "Ecruteak Itemfinder dialogue")
    print("PASS Ecruteak Center resident 4, Itemfinder, max width", width)
    label = "HorizonM15_Route207"
    width = max(measure(script_text(maps.rom, ids[label]), widths, label))
    require(morti["itemfinder"] == dict(flag_id=ITEMFINDER, max_line_px=width, aide=sinnoh.AIDE) and width <= 208,
            "Route 207 Itemfinder dialogue")
    graph = TravelGraph(terrain(maps, ROUTE207), {o[2:4] for o in maps.rows(ROUTE207)[0]}, False)
    require(all(TRAIL[1:3] in graph.reached((x, 31)) for x in (9, 10, 11, 12, 14, 15)),
            "Route 207 aide unreachable from Oreburgh")
    print("PASS Route 207 aide from six Oreburgh entrances, max width", width)
    give = ids["Route110_EventScript_GiveItemfinder"]
    branch = struct.pack("<BI", ids["SCR_OP_CALL"], give)
    start = ids["Route110_MapScripts"] - 0x8000000
    require(maps.rom[start:give-0x8000000].count(branch) == 2, "Route 110 rival handoffs")
    print("PASS Route 11 aide, both Route 110 rival calls, Itemfinder 712, max width", peak)


def begin(game, region=KANTO):
    start_region(game, region)


def pocket(game, name):
    addr = game.symbols["gBagPockets"] + game.symbols["POCKET_" + name] * 8
    slots, packed = struct.unpack("<IH", game.gba.read(addr, 6))
    return slots, game.gba.read(slots, (packed & 1023) * 4)


def fill(game, name, filler):
    slots, original = pocket(game, name)
    key = game.gba.read16(game.gba.core, game.blocks()[1] + 0x44)
    game.write(slots, struct.pack("<HH", game.symbols[filler], key ^ 1) * (len(original) // 4))
    return slots, original


def count(game, item, name="ITEMS"):
    return game.item_count(game.symbols["POCKET_" + name], game.symbols[item])


def check_flag(game, flag, expected):
    require(native_flag(game, flag) == expected, f"Wrong FlagGet {flag:#x}")
    if 0x1000 <= flag < 0x14C0 or 0x3000 <= flag < 0x3030:
        require(event_flag(game, flag) == expected, f"Wrong HZSV bit {flag:#x}")


def collect(game, entry, name="ITEMS", *, full=False):
    item, flag = entry["item"], entry["flag_id"]
    check_flag(game, flag, False)
    before = count(game, item, name)
    game.gba.press(A)
    game.wait(lambda: game.task("Task_DrawFieldMessage") is not None, item + " message", 1800, A)
    game.settle(item, 3600)
    check_flag(game, flag, not full)
    require(count(game, item, name) == before + (0 if full else entry.get("quantity", 1)), item + " quantity")
    if "local_id" in entry:
        require(bool(live_object(game, entry["local_id"])) == full, "Pickup visibility")
    print("PASS", entry["map"], item, hex(flag), "full Bag retry" if full else "collected")


def aide(game, label):
    game.gba.press(A)
    game.wait(lambda: game.task("Task_DrawFieldMessage") is not None and game.literal_message_is(label),
              label, 2400, A)
    game.settle("aide", 3600)


def rival_handoff(game):
    # Execute the linked giveitem subroutine called by both rival victories.
    game.start_fixture(struct.pack("<BBIB", game.symbols["SCR_OP_LOCKALL"], game.symbols["SCR_OP_CALL"],
                                   game.symbols["Route110_EventScript_GiveItemfinder"],
                                   game.symbols["SCR_OP_RELEASEALL"]))
    game.settle("Route 110 handoff", 3600)


def finder(game, region=KANTO):
    item = "ITEM_ITEMFINDER"
    route, city = (LOOKOUT, 2, 7, UP), (ECRUTEAK, 6, 9, UP)
    sites = {KANTO: (route, "HorizonM15_Offer"), JOHTO: (city, "HorizonM15_Ecruteak"),
             SINNOH: (TRAIL, "HorizonM15_Route207")}
    site, label = sites[region]
    game.at(site)
    pc = game.blocks()[0] + 0x498
    original = game.gba.read(pc, 4)
    # Historical copies have no M15 receipt. Test both stores independently.
    game.write(pc, struct.pack("<HH", 712, 1))
    aide(game, "HorizonM15_Tip")
    require(count(game, item, "KEY_ITEMS") == 0 and game.gba.read(pc, 4) == struct.pack("<HH", 712, 1),
            "Copy duplicated from PC")
    game.write(pc, original)
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_ADDITEM"], 712, 1))
    aide(game, "HorizonM15_Tip")
    require(count(game, item, "KEY_ITEMS") == 1, "Duplicate in Bag")
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_REMOVEITEM"], 712, 1))
    slots, original = fill(game, "KEY_ITEMS", "ITEM_OLD_ROD")
    aide(game, "HorizonM15_Full")
    check_flag(game, ITEMFINDER, False)
    require(not count(game, item, "KEY_ITEMS"), "Gift bypassed capacity")
    game.write(slots, original)
    aide(game, label)
    check_flag(game, ITEMFINDER, True)
    aide(game, "HorizonM15_Tip")
    for other, _ in sites.values():
        if other != site:
            game.at(other)
            aide(game, "HorizonM15_Tip")
    rival_handoff(game)
    require(count(game, item, "KEY_ITEMS") == 1, "Regional handoff duplicated the Itemfinder")
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_REMOVEITEM"], 712, 1))
    aide(game, "HorizonM15_Tip")
    require(not count(game, item, "KEY_ITEMS"), "Receipt lost when the Bag no longer held the device")
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_ADDITEM"], 712, 1))
    print("PASS", site[0],
          "aide checks Bag and PC before any receipt, full Bag, retry and Hoenn duplicate prevention")


def scan(game, found, delta=(1, 0)):
    game.write(game.blocks()[0] + 0x496, struct.pack("<H", 712))
    game.face_for_step(LEFT)
    game.gba.press(4)  # SELECT
    if found:
        game.wait(lambda: game.task("Task_UseItemfinder") is not None, "Itemfinder beep", 300)
        task = game.task("Task_UseItemfinder")
        require(struct.unpack("<hh", game.gba.read(game.symbols["gTasks"] + task + 8, 4)) == delta,
                f"Itemfinder did not target {delta}")
    label = "sText_ItemFinderNearby" if found else "sText_ItemFinderNothing"
    game.wait(lambda: game.literal_message_is(label), label, 600)
    game.settle("Itemfinder scan", 1800)
    if found:
        dx, dy = delta
        expected = 4 if dx > 0 else 3 if dx < 0 else 1 if dy > 0 else 2
        require(game.field_state()["facing"] == expected, "Incorrect Itemfinder facing")
    print("PASS SELECT scan", label, game.tile(), delta if found else "")


def item_pocket(item):
    if item.startswith("ITEM_TM"):
        return "TM_HM"
    if item.endswith("_BERRY"):
        return "BERRIES"
    if item.endswith("_BALL") and item not in ("ITEM_IRON_BALL", "ITEM_SMOKE_BALL"):
        return "POKE_BALLS"
    return "ITEMS"


def inspect(game, row):
    if row["kind"] == "v":
        from gba_m84_verify import field_pose
        return field_pose(game, row)
    x, y = row["approach"]
    game.warp(row["map"], x, y)
    game.face_for_step(DIRECTIONS[row["x"]-x, row["y"]-y])
    require(game.tile() == (x, y), f"Incorrect approach to {row}")


def remaining_hidden(game, rows):
    # The last story fixture has already granted all eight badges. Authorize
    # Cut as well, but actually cut the tree guarding Route 10's inspection tile.
    _set_hzsv_field_actions(game, 1)
    for r in rows:
        x, y = r["approach"]
        if r["map"] == "MAP_ROUTE10" and (x, y) == (10, 20):
            game.at((r["map"], 10, 21, UP))
            require(game.object_tile(3) == (x, y), "Missing Route 10 tree")
            game.gba.press(A)
            game.yes("Use Cut", advance=True)
            game.settle("Cut animation", 3000)
            require(game.object_tile(3) is None, "Route 10 Cut failed")
            game.field_step("U", None)
        else:
            game.warp(r["map"], x, y)
        game.face_for_step(DIRECTIONS[r["x"]-x, r["y"]-y])
        require(game.tile() == (x, y), f"Incorrect approach to {r}")
        item = r["item"]
        collect(game, r, item_pocket(item))
        # Free space in the finite Bag only after verifying the delivery.
        game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_REMOVEITEM"], game.symbols[item], 1))


def save_items(private, ids, entries, rest, trainers):
    game, _ = open_game(private, ids)
    try:
        begin(game)
        finder(game)
        game.warp(LOOKOUT, 2, 7)
        for tid in sorted(set(trainers)):
            game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETTRAINERFLAG"], tid))
        for r in entries:
            flag = r["flag_id"]
            if r["map"] in kanto.TREASURES:
                if r["map"] == "MAP_VIRIDIAN_CITY_GYM":
                    game.grant_campaign_badges(KANTO, 7)
                else:
                    game.campaign_flag(KANTO, 206, False)
                x, y = r["approach"]
                game.warp(r["map"], x, y)
                scan(game, False)
                game.face_for_step(DIRECTIONS[r["x"]-x, r["y"]-y])
                game.gba.press(A)
                game.gba.step(30)
                require(game.field_control(), "Story-locked treasure offered early")
                check_flag(game, flag, False)
                if r["map"] == "MAP_VIRIDIAN_CITY_GYM":
                    game.grant_campaign_badges(KANTO, 8)
                else:
                    game.campaign_flag(KANTO, 206, True)
            else:
                position_for(game, r)
            if r["map"] == FOREST and r["kind"] == "h":
                scan(game, True)
            if r["map"] == FOREST:
                slots, original = fill(game, "ITEMS", "ITEM_SUPER_POTION")
                collect(game, r, full=True)
                game.write(slots, original)
            collect(game, r, item_pocket(r["item"]))
            if r["map"] == FOREST and r["kind"] == "h":
                scan(game, False)
        remaining_hidden(game, rest)
        return native_save(game), os.getpid()
    finally:
        game.gba.close()


def johto_save(private, ids, entries):
    from gba_m84_verify import clear_ordinary
    game, _ = open_game(private, ids)
    try:
        begin(game, JOHTO)
        finder(game, JOHTO)
        game.warp(ECRUTEAK, 6, 9)  # Trainer flags dispatch by current map region.
        clear_ordinary(game)
        # Route 31 ends at y=22. The south connection has x-offset 10.
        # Route 30's (24,2) must register four tiles due south on Route 31.
        seam = "MAP_JOHTO_ROUTE31", 34, 21
        game.warp(*seam)
        scan(game, True, (0, 4))
        for row in entries:
            inspect(game, row)
            item = row["item"]
            if row["flag_id"] in (0x4E, 0x114B):
                slots, original = fill(game, "ITEMS", "ITEM_SUPER_POTION")
                collect(game, row, full=True)
                game.write(slots, original)
            collect(game, row, item_pocket(item))
            if row["flag_id"] == 0x114B:
                game.warp(*seam)
                scan(game, False)
            # Verify delivery before freeing the slot for the next fixture.
            game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids[item], 1))
        game.warp(ECRUTEAK, 6, 9)
        return native_save(game), os.getpid()
    finally:
        game.gba.close()


# Each route crosses a spawn or despawn edge, then crosses it in reverse.
CAMERAS = {
    "RAVAGED_PATH": ((10, 32), "R" * 6),
    "ROUTE_211_EAST": ((13, 13), "RRRRRU"),
    "GALACTIC_HQ_HALL": ((18, 11), "D" * 6),
    "VICTORY_ROAD_2F": ((12, 21), "D" * 6),
    "SPEAR_PILLAR": ((19, 12), "D" * 6),
}


def camera_cast(game, room):
    ids = game.symbols
    raw = game.gba.read(ids["gObjectEvents"], 16 * 36)
    active = [raw[i:i+36] for i in range(0, len(raw), 36) if raw[i] & 1]
    cast = {o[8] for o in active}
    require(len(active) == len(cast) == len({o[35] for o in active}) <= 16
            and FOLLOWER in cast and game.follower(), f"{room} invalid cast at {game.tile()}: {cast}")
    palettes = set(range(6))  # Keep the six reserved slots in the live budget.
    for obj in active:
        index = obj[35]
        require(index < 64, f"{room} invalid sprite {obj[8]}")
        sprite = game.gba.read(ids["gSprites"] + 68 * index, 68)
        require(sprite[62] & 1, f"{room} missing live sprite {obj[8]}")
        palettes.add(sprite[5] >> 4)  # OAM attr2, bits 12–15.
    require(len(palettes) <= 14, f"{room} palette overflow at {game.tile()}")
    return cast, len(palettes)


def cameras(game, tables):
    from gba_m4_sinnoh_campaign_verify import train
    train(game)  # Repel only prevents encounters below the lead Pokémon’s level.
    ids = game.symbols
    for name, (start, route) in CAMERAS.items():
        room = "MAP_SINNOH_" + name
        game.repel_warp(room, *start)
        game.gba.step(30)
        require(game.map_is(room) and game.tile() == start, room + " camera start")
        reverse = route[::-1].translate(str.maketrans("LRUD", "RLDU"))
        casts, palettes = [], 0
        for step in " " + route + reverse:
            if step != " ":
                a, b = game.tile()
                game.field_step(step, None)
                require(game.map_is(room) and game.tile() == (a + (step == "R") - (step == "L"),
                                                               b + (step == "D") - (step == "U")), room + " step")
            x, y = game.tile()
            cast, used = camera_cast(game, room)
            palettes = max(palettes, used)
            for lid, gfx, u, v, *_, flag in tables[name]:
                if -9 <= u-x <= 10 and -7 <= v-y <= 9 and not (flag and event_flag(game, flag)):
                    obj = live_object(game, lid)
                    require(obj and struct.unpack_from("<H", obj, 4)[0] == gfx,
                            f"{room} lost actor {lid} at {x, y}")
            casts.append(cast)
        require(game.tile() == start and casts[0] == casts[-1] and casts[len(route)] != casts[0],
                room + " camera did not restore its cast")
        peak = max(map(len, casts))
        if name == "GALACTIC_HQ_HALL":
            # Use the assembly script's exact native transient slot and tile.
            stage = b"".join(struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x8004+i, v)
                             for i, v in enumerate((ids["OBJ_EVENT_GFX_HORIZON_CYRUS"], 0, 15, 6)))
            game.run_fixture(stage + struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D,
                                                 ids["SPECIAL_HorizonSinnoh_StageActor"]))
            staged, used = camera_cast(game, room)
            palettes = max(palettes, used)
            require(game.object_tile(224) == (15, 6) and staged == casts[-1] | {224}, "Assembly cast truncated")
            game.run_fixture(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_HorizonSinnoh_ClearStagedActors"]))
            require(not live_object(game, 224), "Stale assembly cast")
            peak = len(staged)
        if name != "SPEAR_PILLAR":
            require(peak == 16, room + " missed full viewport")
        print("PASS", room, 2 * len(route), "camera steps, templates", len(tables[name]),
              "peak live", peak, "live OBJ palettes including reserved slots", palettes)


def sinnoh_save(private, ids, entries, tables):
    from gba_m56_playtest import _set_hzsv_badges
    from gba_m85_verify import clear_sinnoh, inspect_pickup
    game, _ = open_game(private, ids)
    try:
        begin(game, SINNOH)
        finder(game, SINNOH)
        game.at(TRAIL)
        clear_sinnoh(game)
        _set_hzsv_badges(game, (0, 0, 0, 255))
        _set_hzsv_field_actions(game, 0x22D)
        cameras(game, tables)
        for row in entries:
            inspect_pickup(game, row)
            item = row["item"]
            if row["flag_id"] in (0x12D6, 0x127F):
                scan(game, True, (-1, 0) if row["flag_id"] == 0x12D6 else (0, -1))
            if row["flag_id"] in (0x1302, 0x12FC):
                slots, original = fill(game, "ITEMS", "ITEM_SUPER_POTION")
                collect(game, row, full=True)
                game.write(slots, original)
            collect(game, row, item_pocket(item))
            game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids[item], row["quantity"]))
        game.at(TRAIL)
        return native_save(game), os.getpid()
    finally:
        game.gba.close()


def cold(game, private, proof):
    snapshot, pid = proof
    record = flash_hzsv(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES], snapshot["save_counter"])
    state = Game.continue_game(game)
    require(pid != os.getpid() and record.hex() == snapshot["hzsv"]
            and all(snapshot[k] == state[k] for k in state), "FLASH CRC, save generation or player changed")
    game.gba.step(30)


def resume_items(private, ids, entries, proof, region=KANTO):
    game, _ = open_game(private, ids)
    try:
        cold(game, private, proof)
        for r in entries:
            check_flag(game, r["flag_id"], True)
            if "local_id" in r:
                inspect(game, dict(r, approach=pickup_approach(r)))
                require(not live_object(game, r["local_id"]), "Collected virtual ball respawned")
        check_flag(game, ITEMFINDER, True)
        require(count(game, "ITEM_ITEMFINDER", "KEY_ITEMS") == 1, "Lost Itemfinder")
        if region == SINNOH:
            require(Counter(r["kind"] for r in entries) == {"v": 265, "h": 221}, "Incomplete Sinnoh sweep")
            game.at(TRAIL)
            scan(game, False)
            print("PASS Sinnoh cold Continue, CRC, 265 visible, 221 hidden and Route 207 Itemfinder receipts")
            return
        if region == JOHTO:
            require(Counter(r["kind"] for r in entries) == {"v": 150, "h": 66}, "Incomplete Johto sweep")
            game.warp("MAP_JOHTO_ROUTE31", 34, 21)
            scan(game, False)
            print("PASS Johto cold Continue, CRC, 150 visible, 66 hidden and Ecruteak Itemfinder receipts")
            return
        require(count(game, "ITEM_LEFTOVERS") == 2 and count(game, "ITEM_MACHO_BRACE") == 1,
                "Lost converted treasures")
        require(sum(r["kind"] == "h" for r in entries) == 99, "Incomplete live hidden inventory")
        print("PASS cold Continue, CRC and persistent visible, 99 hidden and Itemfinder receipts")
    finally:
        game.gba.close()


def old_save(private, ids, case, entry, old):
    game, _ = open_game(private, ids)
    try:
        region = SINNOH if entry["map"].startswith("MAP_SINNOH_") else (
            JOHTO if entry["map"].startswith("MAP_JOHTO_") else KANTO)
        begin(game, region)
        if case in ("player", "follower"):
            game.warp(entry["map"], *entry["approach"])
            game.walk_to(point(entry))
            if case == "follower":
                game.walk_to(tuple(entry["approach"]))
                require(game.object_tile(FOLLOWER) == point(entry), "Old follower not on future ball")
            else:
                require(game.tile() == point(entry), "Old player not on future ball")
        else:
            position_for(game, old)
            require(live_object(game, old["local_id"]), "Original M8 pickup missing")
            if case == "collected":
                collect(game, old, item_pocket(old["item"]))
            if point(old) != point(entry):
                # Save facing the new Route 29 position on the old cartridge.
                inspect(game, entry)
        quantity = count(game, entry["item"], item_pocket(entry["item"]))
        return (native_save(game), os.getpid()), quantity
    finally:
        game.gba.close()


def migrate(private, ids, case, entry, proof, quantity, second=False):
    game, _ = open_game(private, ids)
    try:
        cold(game, private, proof)
        lid = entry["local_id"]
        saved = game.gba.read(game.blocks()[0] + OBJECT_TEMPLATES_OFFSET + (lid-1)*24, 24)
        template = struct.unpack_from("<BHxhhBBBxHHIH", saved)
        expected = pickup_template(entry, ids)
        if case == "retired":
            expected = expected[:2] + (-128, -128) + expected[4:8] + (0, 0, expected[-1])
        require(template == expected, f"{case} stale template {template} vs {expected}")
        if case == "player" and not second:
            require(not live_object(game, lid) and game.tile() == point(entry), "Spawned on player")
            x, y = entry["approach"]
            game.field_step({(-1, 0): "L", (1, 0): "R", (0, -1): "U", (0, 1): "D"}[
                x - entry["x"], y - entry["y"]], None)
            require(game.tile() == tuple(entry["approach"]), "Player stuck on pickup")
        if case in ("player", "follower"):
            require(game.object_tile(FOLLOWER) not in (None, point(entry)), "Follower not tucked")
            require(game.object_tile(lid) == point(entry), "New ball failed to spawn")
            check_flag(game, entry["flag_id"], False)
        elif case == "retired":
            require(not live_object(game, lid), "Retired pickup still live")
            check_flag(game, entry["flag_id"], False)
        else:
            taken = case == "collected" or second
            require(bool(live_object(game, lid)) != taken, "Reused pickup visibility")
            check_flag(game, entry["flag_id"], taken)
            item = entry["item"]
            require(count(game, item, item_pocket(item))
                    == quantity + int(second and case == "uncollected"), "Replaced item paid twice")
            if not taken:
                x, y = game.tile()
                game.face_for_step(DIRECTIONS[entry["x"]-x, entry["y"]-y])
                collect(game, entry, item_pocket(item))
            elif case == "collected":
                game.gba.press(A)
                game.gba.step(30)
                require(game.field_control() and count(game, item, item_pocket(item)) == quantity,
                        "Second payout after collecting a legacy pickup")
        print("PASS alpha-1.4.0", entry["map"], case, "cold Continue", 2 if second else 1)
        if not second:
            return native_save(game), os.getpid()
    finally:
        game.gba.close()


def hoenn_first(private, ids):
    game, _ = open_game(private, ids)
    try:
        begin(game)
        game.warp("MAP_ROUTE110", 34, 57)  # South of the three rival triggers.
        rival_handoff(game)
        check_flag(game, ITEMFINDER, True)
        game.at((LOOKOUT, 2, 7, UP))
        aide(game, "HorizonM15_Tip")
        game.at((ECRUTEAK, 6, 9, UP))
        aide(game, "HorizonM15_Tip")
        game.at(TRAIL)
        aide(game, "HorizonM15_Tip")
        require(count(game, "ITEM_ITEMFINDER", "KEY_ITEMS") == 1, "Duplicate after Route 110")
        print("PASS Route 110 giveitem first and subsequent Kanto, Johto and Sinnoh refusals")
    finally:
        game.gba.close()


def live(rom, ids, world, previous, old_ids, old_world, out, maps):
    items = world["kanto_items"]
    rows = {r["flag_id"]: r for r in items["visible"] + items["hidden"]}
    entries = [rows[f] for f in (0x1001, 0x1006, 0x1004, 0x108C, 0x1092, 0x10A8)]
    rest = [r for r in items["hidden"] if r not in entries]
    rooms = {e["map"] for e in entries + rest}
    trainers = [a["id"] for a in world["kanto_living"]["trainers"] if a["map"] in rooms]
    legacy = {r["flag_id"]: r for r in old_world["kanto_living"]["pickups"]}
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        private = Path(tmp) / ROM_NAME
        shutil.copyfile(rom, private)
        proof = fresh_process(save_items, private, ids, entries, rest, trainers)
        fresh_process(resume_items, private, ids, entries + rest, proof)
        private.with_suffix(".sav").unlink()
        fresh_process(hoenn_first, private, ids)
        private.with_suffix(".sav").unlink(missing_ok=True)
        hns = world["johto_items"]
        sweep = hns["visible"] + hns["hidden"]
        proof = fresh_process(johto_save, private, ids, sweep)
        fresh_process(resume_items, private, ids, sweep, proof, JOHTO)
        rows.update({r["flag_id"]: r for r in sweep})
        legacy.update({r["flag_id"]: r for r in johto.historical(old_world)})
        for flag in (0x4E, 0x8E3):
            require(point(legacy[flag]) == point(rows[flag]), "Moved dungeon reward")
            legacy[flag]["approach"] = rows[flag]["approach"]
        private.with_suffix(".sav").unlink()
        morti = world["sinnoh_items"]
        sweep = morti["visible"] + morti["hidden"]
        tables = {name: maps.rows("MAP_SINNOH_" + name)[0] for name in CAMERAS}
        proof = fresh_process(sinnoh_save, private, ids, sweep, tables)
        fresh_process(resume_items, private, ids, sweep, proof, SINNOH)
        rows.update({r["flag_id"]: r for r in sweep})
        legacy.update({r["flag_id"]: r for r in sinnoh.historical(old_world)})
        legacy[0x3025]["approach"] = rows[0x3025]["approach"]
        for case, flag in (("player", 0x1001), ("follower", 0x1001), ("collected", 0x296),
                           ("uncollected", 0x296), ("retired", 0x270), ("player", 0x29D),
                           ("follower", 0x29D), ("collected", 0x29D), ("uncollected", 0x29D),
                           ("retired", 0x29E), ("collected", 0x4E),
                           ("uncollected", 0x4E), ("collected", 0x8E3), ("uncollected", 0x8E3),
                           ("player", 0x1302), ("follower", 0x1302), ("retired", 0x8E7),
                           ("collected", 0x8E6), ("uncollected", 0x8E6),
                           ("collected", 0x3025), ("uncollected", 0x3025)):
            private.with_suffix(".sav").unlink(missing_ok=True)
            shutil.copyfile(previous, private)
            entry = rows.get(flag, legacy.get(flag))
            proof, quantity = fresh_process(old_save, private, old_ids, case, entry, legacy.get(flag))
            shutil.copyfile(rom, private)
            proof = fresh_process(migrate, private, ids, case, entry, proof, quantity)
            fresh_process(migrate, private, ids, case, entry, proof, quantity, True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    audit(receipt, ids, maps)
    if not args.audit_only:
        if not args.previous:
            parser.error("--previous requires the published alpha-1.4.0 bundle")
        pin = json.loads((ROOT / "config/release-alpha-1.4.0.json").read_text())["rom"]["sha256"]
        old, prior, old_ids, _ = load_bundle(args.previous, pin)
        live(rom, ids, receipt["conversion"]["m5_world"], old, symbols(old) | old_ids,
             prior["conversion"]["m5_world"], args.out, maps)


if __name__ == "__main__":
    main()
