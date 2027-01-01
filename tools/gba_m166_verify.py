#!/usr/bin/env python3
"""Check M16.6 geometry and save ownership in the linked M5 game and libmGBA."""

import argparse
import json
from pathlib import Path
import struct
import subprocess

from ds_to_gba import interiors_m166 as content, mythicals_m186
from ds_to_gba.donor_items_m5 import BANKS, reserved_flags
from ds_to_gba.donor_placement_m5 import viewport
from ds_to_gba.sinnoh_reach_m5 import grid_tile
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import FOLLOWER, dialogue_lines, linked_trainer_count, verify_gold_master_warp_collision
from gba_m8_verify import picture
from gba_m9_verify import audit_budgets, event_flag, linked_header_names, load_bundle, read, require
from gba_m15_verify import count, fill, linked_objects
from gba_m56_playtest import _elf_symbols, _set_hzsv_badges, _set_hzsv_field_actions, parse_all_elf_map_symbols
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge, script_text
from gba_m95_verify import topology, expected_topology
from gba_m121_verify import Game
from gba_m132_verify import passed, playing as effect
from gba_m161_verify import names_and_landings, save
from gba_m162_verify import HEAL, checkpoint, playing
from gba_m163_verify import lead
from gba_m164_verify import add_item, encounters
from gba_m165_verify import abi, clear_sight, step
from gba_save_restart_test import Game as Restart, HZSV_OFFSET

SHIP = "MAP_SSANNE_2F_CORRIDOR"
GALLERY = "MAP_SINNOH_JUBILIFE_TV_2F_GALLERY"
KURT = "MAP_JOHTO_AZALEA_TOWN_KURTS_HOUSE"
TUNNEL = "MAP_SINNOH_MANIAC_TUNNEL"
SEAMS = (("MAP_JOHTO_ROUTE42", "MAP_JOHTO_MAHOGANY_TOWN", 3, (11, 22, 23, 24, 25)),
         ("MAP_SINNOH_VALOR_LAKEFRONT", "MAP_SINNOH_ROUTE_222", 36, (43, 46, 58)))
DORMANT = {("MAP_SLATEPORT_CITY", 9), ("MAP_SLATEPORT_CITY_HARBOR", 2), ("MAP_SLATEPORT_CITY_HARBOR", 3),
           *(("MAP_BATTLE_FRONTIER_BATTLE_DOME_"+suffix, i)
             for suffix in ("CORRIDOR", "PRE_BATTLE_ROOM") for i in range(2))}


def room_id(n):
    return content.map_id(n) if n in content.JOHTO else content.morti.map_id(n)


def plot_approach(name, x, y):
    if (name, x, y) == ("MAP_SINNOH_RESORT_AREA", 14, 21):
        return x+1, y, LEFT
    return x, y+1, UP


def audit_doors(maps, names):
    headers = linked_header_names(maps)
    expected = content.IDS
    if mythicals_m186.IDS.keys() & maps.ids.keys():
        expected = expected | mythicals_m186.IDS
    if "MAP_JOHTO_SINJOH_RUINS_EXTERIOR" in maps.ids:
        from ds_to_gba.hgss_postgame_m23 import IDS
        expected = expected | IDS
    require({names[p]: p for p in headers if 0x4E4D <= p < 0x4F00 or 0x4F05 <= p < 0x5000
             or 0x5438 <= p < 0x5500} == expected, "Moved or partial interior suffix")
    by_header = {header: names[p] for p, header in headers.items()}
    for n in content.JOHTO + content.SINNOH:
        name = room_id(n)
        kind, flags = read(maps.rom, "<BxB", maps.header(name)+25)
        require(kind == (4 if name == TUNNEL else 8) and not flags & 8, name + " header")
        for index, (x, y, _, slot, num, group) in enumerate(maps.rows(name)[1]):
            outside = names[group*256 + num]
            dest = maps.rows(outside)[1][slot]
            require(dest[5]*256 + dest[4] == maps.ids[name], (outside, name, slot))
            grid = maps.grid(maps.ids[name])
            if outside == name:
                require(n == content.ALPH and dest[3] == index, (name, slot, dest))
                if (x, y) in {(u+1, v-3) for u, v, *_ in content.PUZZLES}:
                    require(grid_tile(grid, (x, y))[0] & 0xC00 and grid[4][0x308-grid[-1]] == 0x60, "Alph wall")
                    continue
            require(grid_tile(grid, (x, y))[1] == 0x65, name + " mat")
    for outer, xy, n, uv in content.DOORS:
        name = by_header[outer]
        index, = [i for i, w in enumerate(maps.rows(name)[1]) if w[:2] == xy]
        _, _, _, slot, num, group = maps.rows(name)[1][index]
        dest = room_id(n)
        require(group*256 + num == maps.ids[dest], (name, xy, dest))
        back = maps.rows(dest)[1][slot]
        require(back[:2] == uv and back[3] == index and back[5]*256+back[4] == maps.ids[name], (name, xy, back))
        require(grid_tile(maps.grid(maps.ids[name]), xy)[1] in (0x60, 0x69), (name, xy))
    grid = maps.grid(maps.ids[SHIP])
    require({(x, y) for y in range(grid[1]) for x in range(grid[0]) if grid_tile(grid, (x, y))[1] == 0x69}
            == {(x, 10) for x in range(6, 27, 4)}, "Aqua door roster")
    grid = maps.grid(maps.ids[GALLERY])
    require(all(grid_tile(grid, (x, y))[0] == 0x3280+8*y for x in range(6) for y in (1, 2)), "Gallery stairs")
    require(("up", -12, maps.ids["MAP_SAFFRON_CITY_CONNECTION"]) in maps.rows("MAP_ROUTE6")[4]
            and ("down", 12, maps.ids["MAP_ROUTE6"]) in maps.rows("MAP_SAFFRON_CITY_CONNECTION")[4], "Saffron offset")
    for a, b, delta, rows in SEAMS:
        require(("right", delta, maps.ids[b]) in maps.rows(a)[4] and
                ("left", -delta, maps.ids[a]) in maps.rows(b)[4], a)
        left, right = maps.grid(maps.ids[a]), maps.grid(maps.ids[b])
        for y in rows:
            x = grid_tile(left, (left[0]-1, y))[0]
            z = grid_tile(right, (0, y-delta))[0]
            require(not (x | z) & 0xC00 and (x >> 12 == z >> 12 or not z >> 12), (a, y))
    passed("16 appended maps, reciprocal entrances, six cabin doors, gallery wall and three borders")


def audit_world(maps, ids, world, names):
    dormant, incoming, native, soil, trees = set(), set(), set(), set(), set()
    peaks = (0, 0, 0)
    for packed, name in names.items():
        objects, warps, *_ = maps.rows(name)
        grid = maps.grid(packed)
        w, h, cells, primary, secondary, limit = grid
        for i, (x, y, _, slot, num, group) in enumerate(warps):
            if not (0 <= x < w and 0 <= y < h):
                dormant.add((name, i))
            elif group*256+num in names:
                incoming.add((names[group*256+num], slot))
        for obj in objects:
            if obj[-2] == ids["BerryTreeScript"]:
                if packed < 0x2200:
                    native.add(obj[8])
                elif name.startswith("MAP_SINNOH_"):
                    trees.add((name, obj[2], obj[3], obj[8]))
                    u, v, _ = plot_approach(name, obj[2], obj[3])
                    require(grid_tile(grid, (u, v))[0] & 0xFC00 == 0x3000 and
                            all(o[2:4] != (u, v) for o in objects), (name, "blocked soil", u, v))
        if name.startswith("MAP_SINNOH_"):
            for i, cell in enumerate(cells):
                mt = cell & 1023
                if (primary[mt] if mt < limit else secondary[mt-limit]) == 0xA0:
                    soil.add((name, i % w, i // w))
        if packed >= 0x2200:
            values = palette_count(maps.rom, ids, objects), viewport(list(linked_objects(objects, ids))), len(objects)
            require(all(v <= cap for v, cap in zip(values, (14, 16, 64))), (name, values))
            peaks = tuple(map(max, peaks, values))
    require(dormant == DORMANT and not incoming & dormant, (dormant, incoming & dormant))
    require({v for *_, v in trees} == set(range(90, 128)) and len(trees) == 38 and max(native) == 89, (trees, native))
    require(soil == {t[:3] for t in trees} and trees == set(map(tuple, world["m166"]["plots"])), "Stray soil")
    passed("Seven dormant Hoenn slots without in-bounds inbound warps, 38 unique Sinnoh plots, peaks", peaks)


def audit(rom, receipt, ids, maps):
    world = receipt["conversion"]["m5_world"]
    audit_budgets(receipt, [])
    sizes = {k: size for k, _, size, _ in _elf_symbols(maps.elf) if k == "gTrainers"}
    require(sizes["gTrainers"] == linked_trainer_count(ids)*3*52 and receipt["measured"]["save_block1_bytes"] == 14144
            and HZSV_OFFSET == 0x3340 and ids["MAPSEC_NONE"] == 440, "ABI")
    verify_gold_master_warp_collision(rom, maps.elf, ids["gMapGroups"], world)
    names_and_landings(ids, maps)
    headers = linked_header_names(maps)
    names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items() if p in headers}
    audit_doors(maps, names)
    audit_world(maps, ids, world, names)
    owners = [r["flag_id"] for region in BANKS for kind in ("visible", "hidden")
              for r in world[region+"_items"][kind] if 0x1000 <= r["flag_id"] < 0x14C0]
    require(len(owners) == len(set(owners)) == 794 and not set(owners) & reserved_flags() and
            world["m166"]["flags"] == content.FLAGS, "Flag collision")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    peak = max(sum(widths[c] for c in line) for key in ids if key.startswith("HorizonM166_")
               and key.endswith("Text") for line in dialogue_lines(script_text(maps.rom, ids[key])))
    require(peak == world["m166"]["max_px"] <= 208, peak)
    tables = encounters(maps, ids)[ids[TUNNEL]]
    for t in range(4):
        require({s for _, _, s in tables[t, 0]} == {ids["SPECIES_"+n] for n in ("HIPPOPOTAS", "ONIX", "GEODUDE")},
                "Tunnel wild table")
    fingerprint = topology(maps)
    require(fingerprint == expected_topology(ids), fingerprint)
    passed("Dialogue", peak, "px, free virtual flags", 1216-len(reserved_flags())-len(owners), receipt["measured"])


def picture_of(g, key):
    picture(g.shot, g.out, key)


def approach(g, room, x, y, direction=UP):
    g.place(room, x, y, direction, variables=((0x4021, 5000),))
    g.gba.press(A)


def message(g, key):
    label = "HorizonM166_"+key+"Text"
    g.wait(lambda: g.literal_message_is(label) and g.task("Task_DrawFieldMessage") is not None, label, 1800, A)


def doors(g, reset):
    for outer, xy, interior, uv in (*content.DOORS, ("Johto_Route39", (16, 15), content.BARN, (9, 18))):
        reset()
        name, dest = g.headers[outer], room_id(interior)
        x, y = xy
        if interior == content.CABINS[0]:
            lead(g, "STEELIX", depleted=True)
        g.place(name, x, y+1, UP, variables=((0x4021, 5000),))
        g.cross(UP, dest)
        require(g.tile() in (uv, (uv[0], uv[1]-1)), (dest, g.tile()))
        picture_of(g, interior+"-"+str(x))
        if interior == content.CABINS[0]:
            g.walk((5, 4))
            g.face_for_step(RIGHT)
            g.gba.press(A)
            g.wait(lambda: playing(g, HEAL), "cabin heal", 600)
            g.settle("bed", 1800)
            hp, maximum = struct.unpack_from("<HH", g.party(), 86)
            require(hp == maximum > 1, (hp, maximum))
            g.walk((3, 6))
            step(g, DOWN, uv)
            passed("Player cabin bed restored HP with MUS_HEAL")
        if g.tile() != uv:
            step(g, DOWN, uv)
        g.cross(DOWN, name)
        require(g.tile() in (xy, (x, y+1)), (name, xy, g.tile()))
        passed(name, xy, dest, uv, "round trip")
    reset()
    g.place(GALLERY, 3, 4, UP)
    picture_of(g, "gallery")
    for x in (1, 4):
        require(g.map_entry((x, 2)) == 0x3290, "Gallery stair")
    passed("Jubilife TV gallery wall")


def inspectors(g, reset):
    """Write via the game's Save menu, then feed the actual Flash to both JS readers."""
    flashes = {}
    for _, _, interior, uv in content.DOORS:
        name = room_id(interior)
        if name in flashes:
            continue
        reset()
        g.place(name, *uv, UP)
        abi(g)
        region = "Johto" if interior in content.JOHTO else "Sinnoh"
        flashes[name] = (region, save(g, g.private).hex())
    require(len(flashes) == 16, "Incomplete battery set")
    script = r"""
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {runInThisContext} from "node:vm";
import * as hosted from "./docs/patcher-app.js";
const html = readFileSync("patcher/horizon-patcher.html", "utf8");
const offline = runInThisContext(html.match(/<script id="horizon-codecs">([\s\S]*?)<\/script>/)[1] + "\nHorizonCodecs");
for (const [map, [region, hex]] of Object.entries(JSON.parse(readFileSync(0, "utf8")))) {
    for (const api of [hosted, offline]) {
        const result = api.inspectSave(Buffer.from(hex, "hex"));
        assert.equal(result.status, "horizon", map);
        assert.equal(result.current, region, map);
    }
}
"""
    subprocess.run(["node", "--input-type=module", "--eval", script], cwd=Path(__file__).resolve().parents[1],
                   input=json.dumps(flashes), text=True, check=True)
    passed("Both inspectors read all 16 native interior saves")


def residents(g, reset):
    for n, point, button, key in ((content.BILL, (7, 7), RIGHT, "Sister"),
                                  (content.CAFE, (4, 4), UP, "Sailor"),
                                  (content.GURU, (5, 5), UP, "Guru"),
                                  (content.INN, (5, 6), UP, "Inn")):
        reset()
        entry = next(uv for _, _, name, uv in content.DOORS if name == n)
        g.place(room_id(n), *entry, UP)
        g.walk(point)
        g.face_for_step(button)
        g.gba.press(A)
        message(g, key+"_")
        g.gba.step(120)
        picture_of(g, key)
        g.settle(key)
        passed("Reached", key, "from", n, "entrance")
    g.walk((8, 4))
    g.face_for_step(UP)
    g.gba.press(A)
    g.wait(lambda: playing(g, HEAL), "Harbor Inn rest", 600)
    g.settle("inn bed", 1800)
    passed("Harbor Inn bed plays MUS_HEAL")


def seams(g, reset):
    reset()
    gate = "MAP_ROUTE6_NORTH_ENTRANCE"
    g.place("MAP_ROUTE6", 12, 6, UP)
    g.cross(UP, gate)
    g.walk((4, 2))
    g.cross(UP, "MAP_SAFFRON_CITY")
    picture_of(g, "saffron")
    require(g.tile() in ((34, 46), (34, 45)), g.tile())
    if g.tile() != (34, 46):
        step(g, DOWN, (34, 46))
    g.cross(DOWN, gate)
    g.walk((4, 9))
    g.cross(DOWN, "MAP_ROUTE6")
    passed("Route 6 through Saffron gate and back")
    for a, b, delta, rows in SEAMS:
        for y in rows:
            reset()
            if b == "MAP_SINNOH_ROUTE_222":
                g.campaign_flag(SINNOH, 199, True)  # Rowan has reopened the eastern road.
            x = g.maps.grid(g.maps.ids[a])[0]-1
            g.place(a, x, y, RIGHT, variables=((0x4021, 5000),))
            g.cross(RIGHT, b)
            require(g.tile() == (0, y-delta), (b, g.tile()))
            picture_of(g, b+"-"+str(y))
            g.cross(LEFT, a)
            require(g.tile() == (x, y), (a, g.tile()))
            passed(a, y, b, "two-way crossing")


def farm(g, reset):
    reset()
    house, barn = map(room_id, (content.HOUSE, content.BARN))
    flag = content.FLAGS["Miltank"]
    approach(g, house, 4, 5)
    message(g, "Sick")
    g.settle("farm closed")
    approach(g, barn, 13, 6)
    g.yes("Moomoo")
    message(g, "Hungry")
    g.settle("hungry")
    require(not event_flag(g, flag), "Empty care")
    add_item(g, "ORAN_BERRY")
    approach(g, barn, 13, 6)
    g.yes("Moomoo")
    message(g, "Better")
    picture_of(g, "moomoo")
    g.settle("fed")
    require(event_flag(g, flag) and not count(g, "ITEM_ORAN_BERRY", "BERRIES"), "Care receipt")
    g.run_fixture(struct.pack("<BI", g.symbols["SCR_OP_ADDMONEY"], 10000))
    for row, qty in ((0, 1), (1, 12)):
        money, milk = g.money(), count(g, "ITEM_MOOMOO_MILK")
        approach(g, house, 4, 5)
        g.menu(row, "milk")
        g.settle("milk", 2400)
        require(count(g, "ITEM_MOOMOO_MILK") == milk+qty and g.money() == money-500*qty, "Milk sale")
    passed("Miltank needs care, one Oran Berry, single and dozen milk at ¥500 per bottle")


def power(g, reset):
    reset()
    house, flag = room_id(content.POWER), content.FLAGS["HiddenPower"]
    # A warp relocates and rekeys the bag. Fill and restore it in one visit.
    g.place(house, 4, 5, UP)
    backup = fill(g, "TM_HM", "ITEM_TM01")
    g.gba.press(A)
    message(g, "TM")
    message(g, "Full")
    g.settle("full TM pocket")
    require(not event_flag(g, flag), "Premature TM receipt")
    g.write(*backup)
    for i in range(2):
        g.gba.press(A)
        if not i:
            message(g, "TM")
            require(not count(g, "ITEM_TM10", "TM_HM"), "Gift preceded intro")
        message(g, "Learn")
        g.settle("TM10", 2400)
        require(event_flag(g, flag) and count(g, "ITEM_TM10", "TM_HM") == 1, "TM10 delivery")
    passed("Hidden Power intro, refusal, retry, single receipt")


def chambers(g, reset):
    reset()
    room = room_id(content.ALPH)
    for i, (x, y, _, answer, item) in enumerate(content.PUZZLES):
        flag = content.FLAGS[f"Reward{i}"]
        approach(g, room, x, y+1)
        g.menu((i+1) % 4, "wrong stone", advance=True)
        message(g, "Wrong")
        g.settle("wrong stone")
        require(g.map_entry((x+1, y-3)) & 0xC00, "Wall opened on wrong answer")
        g.gba.press(A)
        g.menu(i, "stone", advance=True)
        message(g, "Opened")
        g.settle("stone")
        require(g.map_entry((x+1, y-3)) == 0x308, "Closed passage")
        picture_of(g, answer)
        g.walk((x+1, y-2))
        g.face_for_step(UP)
        g.gba.press(UP)
        g.wait(lambda: g.tile() == (x, y+39) and g.field_control(), "cache room", 1200)
        g.gba.step(30)
        g.walk((x, y+33))
        g.face_for_step(UP)
        if i == 0:
            backup = fill(g, "ITEMS", "ITEM_POTION")
            g.gba.press(A)
            message(g, "Full")
            g.settle("cache full")
            require(not event_flag(g, flag), "Lost cache")
            g.write(*backup)
        before = count(g, "ITEM_"+item)
        g.gba.press(A)
        message(g, "Cache")
        g.settle("cache", 2400)
        require(event_flag(g, flag) and count(g, "ITEM_"+item) == before+1, answer)
        g.gba.press(A)
        message(g, "Empty")
        g.settle("empty")
        g.walk((x, y+39))
        g.gba.press(DOWN)
        g.wait(lambda: g.tile() in ((x+1, y-3), (x+1, y-2)) and g.field_control(), "puzzle room", 1200)
        g.gba.step(30)
        require(g.map_entry((x+1, y-3)) == 0x308, "Wall reset")
        passed(answer, "wrong answer, passage, single cache and return")


def kurt(g, reset):
    reset()
    g.campaign_flag(JOHTO, 196, True)
    g.place(KURT, 3, 7, UP)

    def choose(action, color):
        g.gba.press(A)
        message(g, "Craft")
        g.menu(action, "Kurt")
        g.menu(color, "color")
        g.settle("Kurt workbench", 2400)

    choose(1, 0)
    require(not count(g, "ITEM_FAST_BALL", "POKE_BALLS"), "No Apricorn")
    for i, (color, ball) in enumerate(content.BALLS):
        nut = "ITEM_"+color.upper()+"_APRICORN"
        item = "ITEM_"+ball.upper()+"_BALL"
        choose(0, i)
        require(count(g, nut) == 1, "Basket "+color)
        if not i:
            backup = fill(g, "POKE_BALLS", "ITEM_POKE_BALL")
            choose(1, i)
            require(count(g, nut) == 1 and not count(g, item, "POKE_BALLS"), "Lost Apricorn")
            g.write(*backup)
        choose(1, i)
        remaining, delivered = count(g, nut), count(g, item, "POKE_BALLS")
        require(not remaining and delivered == 1, ("Craft", ball, remaining, delivered))
        passed(color, "Apricorn to", ball, "Ball")


def berries(g, reset):
    reset()
    add_item(g, "ORAN_BERRY")
    add_item(g, "WAILMER_PAIL")
    for name, x, y, number in g.plots:
        approach(g, name, *plot_approach(name, x, y))
        g.yes(f"plot {number} in {name}", accept=False)
        g.settle("leave soil")
    require(count(g, "ITEM_ORAN_BERRY", "BERRIES") == 1, "Declining planting consumed the Berry")
    passed("Reached and declined planting at all 38 Sinnoh plots")

    def tree():
        return g.gba.read(g.blocks()[0]+0x1668+90*8, 8)

    town = "MAP_SINNOH_FLOAROMA_TOWN"
    approach(g, town, 20, 15)
    g.yes("plant")
    g.wait(lambda: g.task("Task_BagMenu_HandleInput") is not None, "Berry Bag", 1800)
    g.gba.step(30)
    g.gba.press(A)
    g.settle("plant", 3000)
    require(not count(g, "ITEM_ORAN_BERRY", "BERRIES"), "Berry not planted")
    require(tree()[:2] == bytes((7, 1)) and not tree()[5], "Oran planting")
    g.gba.press(A)
    g.yes("water", advance=True)
    g.gba.step(80)
    picture_of(g, "watering")
    g.settle("water", 3000)
    require(tree()[5] == 0x10, "First watering")
    # Move off the map before changing the local RTC offset. The visible
    # planting animation suppresses growth while a tree remains on screen.
    g.place("MAP_ROUTE2_HOUSE", 3, 4)
    offset = g.blocks()[1]+0x30
    day, hour = struct.unpack("<hb", g.gba.read(offset, 3))
    carry, hour = divmod(hour-12, 24)
    g.write(offset, struct.pack("<hb", day+carry, hour))
    g.place(town, 20, 15, UP)
    require(tree()[1] == 5 and tree()[4] >= 2, tree())
    picture_of(g, "ripe")
    g.gba.press(A)
    g.yes("harvest", advance=True)
    g.settle("harvest", 3000)
    quantity = count(g, "ITEM_ORAN_BERRY", "BERRIES")
    require(quantity >= 2, quantity)
    passed("Floaroma planted and watered, advanced RTC 12 hours, harvested", quantity, "Oran Berries")


def tunnel(g, reset):
    for attempt in range(32):
        reset()
        g.place(TUNNEL, 90, 7, RIGHT)
        g.gba.step(attempt*3)
        key = RIGHT
        for _ in range(6000):
            if g.callback("CB2_InitBattle"):
                break
            if g.tile()[0] in (88, 93):
                key = RIGHT if g.tile()[0] == 88 else LEFT
            g.gba.step(keys=key)
        require(g.callback("CB2_InitBattle"), "Missing walking encounter")
        g.wait(lambda: g.read("gBattle_BG0_Y", 16) == 160, "Tunnel encounter", 5000, A)
        species = unpack_mon(g.party(0, enemy=True))[5]
        require(g.read("gBattleEnvironment", 8) == g.symbols["BATTLE_ENVIRONMENT_CAVE"], "Cave battle")
        if species == g.symbols["SPECIES_HIPPOPOTAS"]:
            g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in g.symbols["battle_action_handlers"],
                   "Hippopotas action menu", 3600, A)
            picture_of(g, "hippopotas")
            passed("Walking encounter with Hippopotas in Cave environment", attempt+1)
            return
    raise ValueError("No Hippopotas in 32 wild encounters")


def active(g):
    data = g.gba.read(g.symbols["gObjectEvents"], 16*36)
    return [data[i:i+36] for i in range(0, len(data), 36) if data[i] & 1]


def large(g, reset):
    def spacing(entry, expected):
        # Compare screen-space OAM with the two sprites' world positions.
        # Subtracting the player's camera offset also handles wrapped OAM Y.
        def offset(obj):
            sprite = g.gba.read(g.symbols["gSprites"] + 68*obj[35], 42)
            x, y, x2, y2, corner_x, corner_y = struct.unpack_from("<4hbb", sprite, 32)
            return (int.from_bytes(sprite[2:4], "little") - x - x2 - corner_x,
                    sprite[0] - y - y2 - corner_y)

        g.gba.step(20)
        follower = offset(g.visible_actor(FOLLOWER, entry))
        player = offset(next(obj for obj in active(g) if obj[8] == 255))
        actual = tuple((f - p + 128) % 256 - 128 for f, p in zip(follower, player))
        require(actual == expected, ("Follower OAM offset", entry, expected, actual))

    reset()
    lead(g, "STEELIX")
    route = "MAP_SINNOH_ROUTE_214"
    g.place(route, 9, 37, UP, variables=((0x4021, 5000),))
    step(g, UP, (9, 36))
    follower = g.visible_actor(FOLLOWER, (9, 37))
    sprite = g.gba.read(g.symbols["gSprites"]+68*follower[35], 4)
    require(sprite[1] >> 6 == 0 and sprite[3] >> 6 == 3, ("Expected 64x64 OAM", sprite))
    g.cross(UP, TUNNEL)
    entry = g.tile()
    step(g, UP)
    spacing(entry, (0, 24))
    picture_of(g, "steelix-cave")
    g.place("MAP_SINNOH_CANALAVE_CITY", 28, 14, UP)
    g.cross(UP, room_id(content.INN))
    require(g.object_tile(FOLLOWER) is None, "Indoor follower")
    picture_of(g, "steelix-indoor")
    g.cross(DOWN, "MAP_SINNOH_CANALAVE_CITY")
    entry = g.tile()
    step(g, DOWN)
    spacing(entry, (0, -8))
    picture_of(g, "steelix-outside")
    for species, dx in (("RAYQUAZA", -12), ("TYPHLOSION", 0)):
        reset()
        lead(g, species)
        g.place("MAP_PALLET_TOWN", 8, 16, RIGHT)
        step(g, RIGHT, (9, 16))
        spacing((8, 16), (dx, 0))
    passed("64x64 lead spaced off the player with unchanged tiles, hidden indoors, ordinary lead unchanged")


def dense(g, reset):
    reset()
    room = "MAP_SINNOH_RAVAGED_PATH"
    g.place(room, 14, 32, RIGHT, variables=((0x4021, 5000),))
    step(g, RIGHT, (15, 32))
    objects = active(g)
    require(len(objects) == len({o[35] for o in objects}) == len({o[8] for o in objects}) == 16,
            [(o[8], o[35]) for o in objects])
    for obj in objects:
        require(obj[35] < 64 and g.gba.read(g.symbols["gSprites"] + obj[35]*68 + 62, 1)[0] & 1, "Orphan sprite")
    g.visible_actor(FOLLOWER, (14, 32))
    picture_of(g, "full-viewport")
    step(g, LEFT, (14, 32))
    g.visible_actor(FOLLOWER, (15, 32))
    passed("All 16 live slots have distinct active sprites, follower reverses cleanly")


def climb(g, reset):
    reset()
    _set_hzsv_badges(g, [0, 0, 0, 64])
    _set_hzsv_field_actions(g, 512)
    room = "MAP_SINNOH_ROUTE_216"
    g.place(room, 34, 24, RIGHT, variables=((0x4021, 5000),))
    clear_sight(g, room)
    step(g, RIGHT, (35, 24))
    for key, y in ((UP, 16), (DOWN, 24)):
        g.visible_actor(FOLLOWER, (34, 40-y))
        g.face_for_step(key)
        g.gba.press(A)
        g.yes("Rock Climb", advance=True)
        g.wait(lambda: g.tile()[1] in (19, 20, 21), "mid climb", 2400, A)
        actors = [o for o in active(g) if o[8] == FOLLOWER]
        require(not actors or g.gba.read(g.symbols["gSprites"]+actors[0][35]*68+62, 1)[0] & 4
                or g.object_tile(FOLLOWER) == g.tile(), ("Follower exposed on wall", g.object_tile(FOLLOWER)))
        picture_of(g, "climbing-"+str(y))
        g.settle("Rock Climb", 3000)
        require(g.tile() == (35, y) and g.field_state()["mode"] == 1, "Rock Climb landing")
        step(g, LEFT, (34, y))
        g.visible_actor(FOLLOWER, (35, y))
        step(g, RIGHT, (35, y))
        passed("Follower tucked during Rock Climb and restored at", y)


def polish(g, reset):
    reset()
    for i in (1, 2):
        name = "MAP_SINNOH_HEARTHOME_CITY_GYM_TRAINER_ROOM_"+str(i)
        g.place(name, 5, 6, UP)
        clear_sight(g, name)
        g.gba.press(A)
        g.settle("lamp")
        require(g.map_entry((5, 7)) == 0x322B and sum(g.map_entry((x, 2)) == 0x322A for x in (3, 5, 7)) == 1,
                "Hearthome return pad")
        picture_of(g, "return-pad-"+str(i))
    passed("Both Hearthome return pads remain grey")
    for name, x, ys in (("AZALEA_TOWN", 11, (38, 22)), ("BLACKTHORN_CITY", 20, (47, 11))):
        for y in ys:
            g.place("MAP_JOHTO_"+name+"_GYM", x, y+1, UP)
            g.gba.press(A)
            g.wait(lambda: effect(g, 35), "first SE_SWITCH", 180)
            g.settle("bridge")
            g.gba.step(90)
            g.gba.press(A)
            for _ in range(120):
                require(not effect(g, 35), "Replayed SE_SWITCH")
                g.gba.step()
            require(g.literal_message_is("HorizonM165_BridgeText") and not g.map_entry((x, y)) & 0xC00, "Bridge state")
            g.settle("repeat bridge")
        passed(name, "bridge switches are idempotent")


def legacy(rom, ids, maps, out, previous):
    old, _, prior, original = load_bundle(previous)
    require("HorizonM165_Ice0" in prior and "HorizonM166_Kurt" not in prior, "Expected M16.5")
    for room, stand in (("MAP_SINNOH_FLOAROMA_TOWN", (20, 15, UP)), (SHIP, (6, 11, UP)),
                        ("MAP_SINNOH_OLD_CHATEAU", (16, 3, UP))):
        with cartridge(old, symbols(old) | prior, out, "old-"+room, Game) as (g, _, private):
            g.maps = original
            g.begin(KANTO)
            g.place(room, *stand)
            flash = save(g, private)
        with cartridge(rom, ids, out, "new-"+room, Game, flash=flash) as (g, _, _):
            g.maps = maps
            Restart.continue_game(g)
            g.gba.step(60)
            abi(g)
            require(g.map_is(room) and g.tile() == stand[:2] and g.field_control(), room+" Continue")
            if "FLOAROMA" in room:
                g.gba.press(A)
                g.wait(lambda: g.task("Task_DrawFieldMessage") is not None, "appended Berry tree", 600)
                g.settle("soil")
            else:
                g.cross(UP, room_id(content.CABINS[0] if room == SHIP else content.EAST))
            passed("M16.5 cold Continue", room)


CASES = (doors, residents, seams, farm, power, chambers, kurt, berries, tunnel, large, dense, climb, polish, inspectors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path, help="M16.5 build for cold Continue")
    parser.add_argument("--case", choices=["audit", "legacy", *(fn.__name__ for fn in CASES)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    if args.case in (None, "audit"):
        audit(rom, receipt, ids, maps)
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    if args.case == "legacy" and not args.previous:
        parser.error("--case legacy requires --previous")
    if args.previous and args.case in (None, "legacy"):
        legacy(rom, ids, maps, args.out, args.previous)
    if args.case == "legacy":
        return
    with cartridge(rom, ids, args.out, "m166", Game) as (g, shot, private):
        g.shot, g.out, g.maps, g.private = shot, args.out, maps, private
        g.plots = receipt["conversion"]["m5_world"]["m166"]["plots"]
        names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items()}
        g.headers = {header: names[p] for p, header in linked_header_names(maps).items()}
        g.begin(KANTO)
        abi(g)
        reset = checkpoint(g)
        for fn in CASES:
            if args.case in (None, fn.__name__):
                fn(g, reset)


if __name__ == "__main__":
    main()
