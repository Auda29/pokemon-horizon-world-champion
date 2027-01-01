#!/usr/bin/env python3
"""Verify the linked M5 ROM and collect live mGBA evidence for an M9 phase."""

import argparse
from collections import defaultdict, deque
import json
from pathlib import Path
import struct
from types import SimpleNamespace

if __package__:
    from .ds_to_gba.hoenn_legendaries_m5 import ENCOUNTERS as HOENN_ENCOUNTERS
    from .ds_to_gba.kanto_legendaries_m5 import CERULEAN_WILD, DUNGEONS, ENCOUNTERS
else:
    from ds_to_gba.hoenn_legendaries_m5 import ENCOUNTERS as HOENN_ENCOUNTERS
    from ds_to_gba.kanto_legendaries_m5 import CERULEAN_WILD, DUNGEONS, ENCOUNTERS

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / ".local/artifacts"
OUTPUTS = {"m91": ARTIFACTS / "m9_1", "m92-compat": ARTIFACTS / "m9_2", "m92": ARTIFACTS / "m9_2",
           "m93": ARTIFACTS / "m9_3", "m94a": ARTIFACTS / "m9_4a", "m94b": ARTIFACTS / "m9_4b",
           "m95": ARTIFACTS / "m9_5", "m96": ARTIFACTS / "m9_6"}
ROM_START = 0x08000000
RELEASE_SHA = {
    "v1.0.0": "61cf5049f4b09bfeb37127d2d72461998d776f7f03d49507428798173753c509",
    "v1.1.0": "874d5c81130af3a927d37674ad801077052b58f0dc8575e19eb00cfffc3d4ea5",
}
LEGACY_10 = ARTIFACTS / "m8_1/v1.0.0-build/artifacts/gba/builds/e8a0d603d2fa4fd58e7c6adcba0baddf"
LEGACY_11 = ARTIFACTS / "m8_6/release/docker.MM6HMj/artifacts/gba/builds/d86d501195de4bd8a6482e43e604cdde"
DIRECTIONS = {(0, -1): ("U", 64), (0, 1): ("D", 128), (-1, 0): ("L", 32), (1, 0): ("R", 16)}
WON, RAN, CAUGHT = 1, 4, 7
PLAYER_TELEPORTED, MON_TELEPORTED = 5, 10
CAVE_1, CAVE_2, CAVE_B = DUNGEONS[:3]
SEAFOAM_3, SEAFOAM_4, PLANT = DUNGEONS[6:9]
VICTORY_1, VICTORY_2, _ = DUNGEONS[9:]
CERULEAN = "MAP_CERULEAN_CITY"
ROUTE_10 = "MAP_ROUTE10"
ROUTE_23 = "MAP_ROUTE23"
JOHTO2_FIRST = 0x4E00
JOHTO2_APPEND = 0x4E18
SUMMIT = "MAP_JOHTO_MT_SILVER_SUMMIT"
GOLDENROD = "MAP_JOHTO_GOLDENROD_CITY"
JOHTO_SAVE_POINTS = (
    ("mt-silver-summit", SUMMIT, (10, 9)),
    ("goldenrod-city", GOLDENROD, (38, 39)),
)


def require(value, message):
    if not value:
        raise ValueError(message)


def read(rom, fmt, address):
    offset = address - ROM_START
    require(0 <= offset <= len(rom) - struct.calcsize(fmt), f"Invalid linked ROM pointer {address:#x}")
    return struct.unpack_from(fmt, rom, offset)


def expect_level(tier, target):
    floor, offset, cap = tier
    return min(cap, max(floor, target + offset))


def outcome_branch(ids, outcome, destination):
    return struct.pack("<BHHBBI", ids["SCR_OP_COMPARE_VAR_TO_VALUE"], 0x800D, outcome,
                       ids["SCR_OP_GOTO_IF"], 1, ids[destination])


def linked_withdrawals(world):
    static = [row for row in world["kanto_legendaries"]["encounters"].values()
              if row["species"] != "ELECTRODE"]
    static.append(world["johto_m92"]["lapras"])
    static.extend(world["johto_m93"]["encounters"].values())
    static.extend(world["johto_m93"]["box_encounters"].values())
    static.extend(world["sinnoh_m94a"]["encounters"].values())
    static.extend(world["sinnoh_m94b"]["encounters"].values())
    labels = [enc.label for enc in HOENN_ENCOUNTERS] + [row["script"] for row in static]
    return [(label, label+"_End", label+"_Withdraw") for label in labels] + [
        ("HorizonSinnoh_Giratina", "HorizonSinnoh_GiratinaEnd", "HorizonSinnoh_GiratinaWithdraw")]


def object_graphics(enc, ids):
    if enc.graphics.startswith("SPECIES("):
        return 0x4000 | ids["SPECIES_" + enc.species]  # OBJ_EVENT_MON
    return ids["OBJ_EVENT_GFX_" + enc.graphics]


def linked_maps(rom, table, elf_rows):
    """Walk every group slot directly from the linked gMapGroups table."""
    groups = sorted({address for name, address, _, _ in elf_rows if name.startswith("gMapGroup_")})
    require(tuple(groups) == read(rom, f"<{len(groups)}I", table), "Unexpected linked map groups")
    for group, (start, end) in enumerate(zip(groups, groups[1:] + [table])):
        for number, slot in enumerate(range(start, end, 4)):
            header, = read(rom, "<I", slot)
            if header:
                yield group * 256 + number, header


def flag_uses(rom, headers, flags):
    uses = defaultdict(list)
    for packed, header in headers.items():
        events, = read(rom, "<I", header + 4)
        if not events:
            continue
        no, _, _, nb, op, _, _, bp = read(rom, "<BBBBIIII", events)
        for i in range(no):
            at = op + i * 24
            flag, = read(rom, "<H", at + 20)
            if flag in flags:
                uses[flag].append((packed, read(rom, "<B", at)[0]))
        for i in range(nb):
            _, _, kind, data = read(rom, "<hhxB2xI", bp + i * 12)
            if kind == 7:
                flag = 0x1F4 + ((data >> 11) & 0x1FFF)
                if flag in flags:
                    uses[flag].append((packed, "hidden item"))
    return dict(uses)


def audit_wild(rom, ids, maps):
    row = struct.Struct("<BB2x20I")  # Four times of day, five areas each.
    address = ids["gWildMonHeaders"]
    tables = {}
    for i in range(1500):
        group, number, *areas = read(rom, row.format, address + i * row.size)
        if group == 0xFF and number == 0xFF:
            break
        tables[group * 256 + number] = areas
    else:
        raise ValueError("Linked wild headers have no terminator")
    results = {}
    for name in DUNGEONS:
        fields = tables.get(maps.ids[name])
        require(fields, f"{name} has no wild header")
        land = {pointer for pointer in fields[::5] if pointer}
        require(land, f"{name} has no land encounters")
        levels = []
        for pointer in land:
            rate, mons = read(rom, "<B3xI", pointer)
            slots = [read(rom, "<BBH", mons + i * 4) for i in range(12)]
            require(rate and all(1 <= lo <= hi <= 100 and 1 <= mon <= 493 for lo, hi, mon in slots),
                    f"{name} has an invalid wild table")
            if name in CERULEAN_WILD:
                for species in (*CERULEAN_WILD[name], "WOBBUFFET"):
                    require(ids["SPECIES_" + species] in {mon for _, _, mon in slots},
                            f"{name} is missing {species}")
                require(min(lo for lo, _, _ in slots) >= 46, f"{name} has an underleveled cave table")
            levels.extend(slots)
        results[name] = dict(min_level=min(lo for lo, _, _ in levels),
                             max_level=max(hi for _, hi, _ in levels), tables=len(land))
    return results


def audit_m91(rom, ids, elf, maps, projection, baseline, checks):
    from ds_to_gba.sinnoh_reach_m5 import EntranceAudit
    from gba_m56_playtest import _elf_symbols
    from gba_m85_verify import linked_text, object_cells, palette_count
    from gba_m5_verify import add

    world = projection["kanto_legendaries"]
    entries = world["encounters"]
    require(set(entries) == {enc.name for enc in ENCOUNTERS}, "M9.1 receipt has the wrong encounter roster")
    headers = dict(linked_maps(rom, maps.groups, _elf_symbols(elf)))
    from gba_m5_verify import linked_roster_totals
    expected_maps, _ = linked_roster_totals(maps.ids)
    require(len(headers) == expected_maps, f"Expected {expected_maps} linked maps, found {len(headers)}")
    claimed = {enc.receipt for enc in ENCOUNTERS} | {enc.hide for enc in ENCOUNTERS if enc.hide}
    require(len(claimed) == 10, "The six permanent and four temporary flag slots must be distinct")
    bindings = {}
    palette_budgets = {}
    for enc in ENCOUNTERS:
        entry = entries[enc.name]
        name = entry["map"]
        require(tuple(entry["tier"]) == enc.tier and tuple(entry["position"]) == enc.position,
                f"Incorrect receipt for {enc.name}")
        objects, warps, _, _, _ = maps.rows(name)
        local_id = entry["local_id"]
        row = objects[local_id - 1]
        flag = enc.hide or enc.receipt
        bindings[flag] = [(maps.ids[name], local_id)]
        require(row[0] == local_id and row[1] == object_graphics(enc, ids)
                and row[2:4] == enc.position and row[-2:] == (ids[enc.script], flag), f"Incorrect object for {enc.name}")
        begin = ids[enc.script]
        end = ids[enc.script + "_End"]
        code = rom[begin - ROM_START:end - ROM_START]
        require(code and code[0] == ids["SCR_OP_LOCK"], f"{enc.name} is a stub")
        species = ids["SPECIES_" + enc.species]
        cry = struct.pack("<BHH", ids["SCR_OP_PLAYMONCRY"], species, 2)  # CRY_MODE_ENCOUNTER
        prepare = struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_HorizonM5_PrepareLegendaryBattle"])
        start = "BattleSetup_StartLegendaryBattle" if enc.hide else "BattleSetup_StartScriptedWildBattle"
        command = struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_" + start])
        require(cry in code and prepare in code and command in code, f"{enc.name} is missing battle choreography")
        if enc.hide:
            caught = read(rom, "<BH", ids[enc.script + "_Caught"])
            require(caught == (ids["SCR_OP_SETFLAG"], enc.receipt), f"{enc.name} lost its caught receipt")
            scripts, = read(rom, "<I", headers[maps.ids[name]] + 8)
            kind, transition = read(rom, "<BI", scripts)
            call = struct.pack("<BI", ids["SCR_OP_CALL"], ids[enc.script + "_OnEntry"])
            require(kind == 3 and rom[transition - ROM_START:transition - ROM_START + len(call)] == call,
                    f"{enc.name} is missing its map-transition visibility reset")
        palette_budgets[name] = palette_count(rom, ids, objects)
        require(palette_budgets[name] == world["obj_palettes"][name] <= 14, f"{name} exceeds its OBJ palette budget")
    # TEMP flags clear on a map change. The four legendary hide flags
    # also have one explicitly assigned, map-local rock in Ravaged Path.
    if "HorizonM5_CanStartClimb" in ids:
        path = "MAP_SINNOH_RAVAGED_PATH"
        for flag, lid in ((8, 19), (10, 21), (11, 22), (12, 23)):
            rock = maps.rows(path)[0][lid-1]
            require(rock[0] == lid and rock[-2:] == (ids["EventScript_RockSmash"], flag),
                    "Unexpected Ravaged Path flag owner")
            bindings[flag].append((maps.ids[path], lid))
    uses = flag_uses(rom, headers, claimed)
    require({k: sorted(v) for k, v in uses.items()} == {k: sorted(v) for k, v in bindings.items()},
            "An M9.1 flag overlaps another linked object or hidden item")
    require(not flag_uses(baseline.rom, dict(linked_maps(baseline.rom, baseline.groups, _elf_symbols(baseline.elf))), claimed),
            "An M9.1 flag overlaps a v1.1.0 object or hidden item")
    add(checks, "Linked encounters, scripts, global flag uses, and OBJ palettes",
        linked_maps=len(headers), flag_collisions=0, encounters=len(entries), obj_palettes=palette_budgets)

    objects, warps, coords, signs, borders = maps.rows(VICTORY_2)
    old_objects, *old_events = baseline.rows(VICTORY_2)
    if "johto_items" in projection:
        from ds_to_gba.donor_items_m5 import hidden_word
        from gba_m83_verify import before_items
        objects = before_items(projection, VICTORY_2, objects, ids)
        treasure, = (r for r in projection["johto_items"]["hidden"] if r["map"] == VICTORY_2)
        word = hidden_word(ids[treasure["item"]], ids["ITEMS_COUNT"], treasure["flag_id"],
                           treasure["quantity"], treasure["underfoot"])
        require(treasure["flag_id"] == 0x118C and signs[-1] == (treasure["x"], treasure["y"], 7, word),
                "Shared Victory Road hidden item changed")
        signs = signs[:-1]
    if len(objects) == len(old_objects) + 3:
        require([(row[2:4], row[-2], row[-1]) for row in objects[-2:]] ==
                [(p, ids["EventScript_StrengthBoulder"], 0) for p in ((9, 11), (48, 12))],
                "Moltres room boulders displaced")
        objects = objects[:-2]
    require(maps.ids[VICTORY_2] == baseline.ids[VICTORY_2] == 0x4E0C, "Moltres was placed outside the shared Victory Road")
    grid = maps.grid(maps.ids[VICTORY_2])
    # M14.2 retired exactly the first Johto trainer. Verify the inert
    # binding, then replay the original entrance audit with its footprint.
    if objects[0][2:4] == (-128, -128):
        prior = old_objects[0]
        require(prior[0] == 1 and prior[7] == 1 and not prior[-1]
                and objects[0] == prior[:2] + (-128, -128) + prior[4:6] + (0,) * 5,
                "Unexpected Victory Road retirement")
        objects = [prior, *objects[1:]]
    require(grid == baseline.grid(baseline.ids[VICTORY_2]) and [warps, coords, signs, borders] == old_events
            and [r[:9] + r[-1:] for r in objects[:-1]] == [r[:9] + r[-1:] for r in old_objects],
            "Moltres changed the underlying shared dungeon")
    audit = EntranceAudit(grid, [w[:2] for w in warps], [], {o[0]: object_cells(o) for o in objects[:-1]}, [],
                          flags={o[0]: o[-1] for o in objects[:-1] if o[-1]})
    reachable, loss = audit.compare(object_cells(objects[-1]))
    require(loss is None and reachable & audit.approaches(object_cells(objects[-1])),
            f"Moltres changed Victory Road reachability or has no approach: {loss}")
    add(checks, "Shared Victory Road preserves every existing entrance, exit, trainer, and pickup route", **audit.stats)

    rocks = {name: sum(row[-2] == ids["EventScript_RockSmash"] for row in maps.rows(name)[0])
             for name in CERULEAN_WILD}
    require(all(rocks.values()), "A Cerulean Cave floor lost its native Rock Smash obstacles")
    widths = read(rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    text_width = max(sum(widths[glyph] for glyph in row) for label in world["text_labels"] for row in linked_text(rom, ids, label))
    require(text_width == world["max_line_px"] <= 208, f"M9.1 dialogue is {text_width}px wide")
    add(checks, "Linked dungeon wild tables and encounter and hint dialogue", wild=audit_wild(rom, ids, maps),
        max_line_px=text_width, text_labels=len(world["text_labels"]), cerulean_smash_rocks=rocks)


def bridge_walk(graph, tiles, start, goals=None):
    """Elevation 15 retains the incoming level. Paths above and below a bridge never join."""
    root = start, tiles[start][0] >> 12
    parent = {root: None}
    frontier = deque([root])
    while frontier:
        node = point, level = frontier.popleft()
        if goals is not None and point in goals:
            path = []
            while parent[node] is not None:
                path.append(node[0])
                node = parent[node]
            return path[::-1]
        for step in sorted(graph.get(point, ())):
            elevation = tiles[step][0] >> 12
            if tiles[point][0] >> 12 == 15 and level not in (0, 15) and elevation not in (0, 15, level):
                continue
            target = step, level if elevation == 15 else elevation
            if target not in parent:
                parent[target] = node
                frontier.append(target)
    return {p for p, _ in parent} if goals is None else None


def shortest_path(graph, start, goals):
    """Get a shortest controller route without using unrelated warp tiles as shortcuts."""
    parent = {start: None}
    frontier = deque([start])
    while frontier:
        point = frontier.popleft()
        if point in goals:
            path = []
            while parent[point] is not None:
                path.append(point)
                point = parent[point]
            return list(reversed(path))
        for step in sorted(graph.get(point, ())):
            if step not in parent:
                parent[step] = point
                frontier.append(step)
    return None


def event_flag(game, number):
    if 0x1000 <= number < 0x14C0:
        # HZSV v3 stores the first 27 bytes in each region and the tails
        # together after the field action mask. Check independently of FlagGet.
        for start, base, overflow in ((0x1240, 373, 426), (0x1100, 85, 413), (0x1000, 181, 408)):
            if number >= start:
                byte = (number - start) // 8
                offset = base + byte if byte < 27 else overflow + byte - 27
                return bool(game.record()[offset] & (1 << (number & 7)))
    from gba_m56_playtest import _read_flag
    if 0x3000 <= number < 0x3030:
        return bool(game.save_variable(0x40FD + (number - 0x3000) // 16) & (1 << (number % 16)))
    return _read_flag(game, number)


def spawned_actor(actor):
    """Object event initialization gives walking actors at least one tile of range."""
    if actor["movement_type"].startswith(("MOVEMENT_TYPE_WALK_", "MOVEMENT_TYPE_WANDER_")):
        return dict(actor, movement_range_x=actor["movement_range_x"] or 1,
                    movement_range_y=actor["movement_range_y"] or 1)
    return actor


def patrol_cells(actors):
    from ds_to_gba.donor_placement_m5 import extent

    patrols = defaultdict(set)
    for actor in actors:
        area = extent(spawned_actor(actor))
        if len(area) > 1:
            patrols[actor["map"]].update(area)
    return patrols


def travel(game, maps, *, goal=None, destination=None, adjacent=None, surf=False, inactive_coords=(), stairs=False,
           retries=8):
    """Follow the live layout and send one move, Surf prompt or warp input per edge."""
    from ds_to_gba.sinnoh_reach_m5 import ARROW_WARPS, ELEVATION_SURF, TravelGraph, grid_tile
    game.wait(lambda: game.field_control() and game.field_state()["settled"], "settle for controller travel", 900)
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_SETVAR"], 0x4021, 2000))
    map_id = game.map_id
    name = next(name for name, value in maps.ids.items() if value == map_id)
    objects, warps, coords, _, _ = maps.rows(name)
    w, h, _, *attributes = maps.grid(map_id)
    layout = game.read("gMapHeader")
    blocks = game.gba.read32(game.gba.core, layout + 12)
    cells = struct.unpack(f"<{w * h}H", game.gba.read(blocks, 2 * w * h))
    grid = (w, h, cells, *attributes)
    occupied = {game.object_tile(o[0]) or o[2:4] for o in objects if not o[-1] or not event_flag(game, o[-1])}
    # A walker can step into the planned path after the initial snapshot.
    patrols = getattr(game, "patrols", {}).get(name, set())
    if retries == 8:
        occupied.update(patrols)
    occupied.update((x, y) for x, y, *_ in coords if (x, y) not in inactive_coords)
    warp_points = {r[:2] for r in warps}
    if adjacent is not None:
        x, y = adjacent
        goals = {(x - dx, y - dy) for dx, dy in DIRECTIONS} - occupied - warp_points
        # Interactions require a matching elevation. Prefer dry approaches.
        expected = grid_tile(grid, adjacent)[0] >> 12
        goals = {p for p in goals if (tile := grid_tile(grid, p)) and tile[0] >> 12 in (0, expected, 15)}
        for dx, dy in DIRECTIONS:
            counter = adjacent[0] - dx, adjacent[1] - dy
            stand = adjacent[0] - 2*dx, adjacent[1] - 2*dy
            if ((middle := grid_tile(grid, counter)) and middle[1] == 0x80
                    and (tile := grid_tile(grid, stand)) and not tile[0] & 0xC00
                    and tile[0] >> 12 in (0, expected, 15) and stand not in occupied | warp_points):
                goals.add(stand)
    else:
        goals = {goal}
    occupied -= {game.tile()}
    tiles = {(x, y): grid_tile(grid, (x, y)) for y in range(h) for x in range(w)}
    # Native currents move the player without input. Use the settled channel
    # after the puzzle and plan around any currents on the other floors.
    occupied |= {p for p, (_, behavior) in tiles.items() if 0x50 <= behavior <= 0x53}
    occupied -= goals
    terrain = SimpleNamespace(tiles=tiles, warp_points=warp_points)
    graph_type = TravelGraph
    if surf or stairs:
        from gba_m92_verify import DungeonGraph
        graph_type = DungeonGraph
    if surf and name.startswith("MAP_SINNOH_"):
        from gba_m92_verify import climb_axes
        terrain.climb_axes = climb_axes(name, tiles)
    route = graph_type(terrain, occupied, surf)
    if destination and goal == game.tile() and tiles[goal][1] not in ARROW_WARPS:
        exits = route.outgoing.get(goal, set()) - warp_points - occupied
        require(exits, f"{name} cannot step off arrival warp {goal}")
        travel(game, maps, goal=min(exits), surf=surf, inactive_coords=inactive_coords)
        return travel(game, maps, goal=goal, destination=destination, surf=surf, inactive_coords=inactive_coords)
    graph = {p: edges - (warp_points - goals) for p, edges in route.outgoing.items()}
    if any(v >> 12 == 15 for v in cells):
        path = bridge_walk(graph, tiles, game.tile(), goals)
    else:
        path = shortest_path(graph, game.tile(), goals)
    def replan():
        # A patrol can span the whole aisle (Tin Tower 1F). Wait for the
        # walker and route from the current tile around live positions.
        game.gba.step(40)
        return travel(game, maps, goal=goal, destination=destination, adjacent=adjacent, surf=surf,
                      inactive_coords=inactive_coords, stairs=stairs, retries=retries-1)

    if path is None and patrols and retries:
        return replan()
    require(path is not None, f"{name} no input route from {game.tile()} to {goal or adjacent}")
    surf_steps = 0
    for step in path:
        before = game.tile()
        dx, dy = step[0] - before[0], step[1] - before[1]
        control = getattr(route, "controls", {}).get((before,step), (dx and dx // abs(dx), dy and dy // abs(dy)))
        key = DIRECTIONS[control][1]
        in_water = bool(game.read("gPlayerAvatar", 8) & 8)
        if tiles[step][0] >> 12 == ELEVATION_SURF and not in_water:
            game.face_for_step(key)
            game.gba.press(1)
            game.wait(lambda: game.field_control() and game.read("gPlayerAvatar", 8) & 8,
                      f"A-button Surf from {name} {before} toward {step}", 2400, 1)
            if hasattr(game, "_m92_actions"):
                game._m92_actions.add("surf")
            surf_steps += 1
        elif surf and tiles[step][1] in (0x13, 0xEF):
            kind = tiles[step][1]
            game.face_for_step(key)
            game.gba.press(128 if kind == 0x13 and dy > 0 else 1)
            game.wait(lambda: game.field_control() and game.field_state()["settled"] and game.tile() != before
                      and grid_tile(grid, game.tile())[1] != kind,
                      f"D022 field action {kind:#x} from {name} {before}", 3600, 1)
            if hasattr(game, "_m92_actions"):
                game._m92_actions.add("waterfall" if kind == 0x13 else "rock_climb")
            return surf_steps + travel(game, maps, goal=goal, destination=destination, adjacent=adjacent,
                                       surf=surf, inactive_coords=inactive_coords)
        else:
            for _ in range(45):
                game.gba.step(keys=key)
                if game.tile() != before or not game.field_control():
                    break
            game.gba.step(18)
        # An ice slide may report a completed step at each intermediate tile.
        sliding = (abs(dx) + abs(dy) > 1 and tiles[before[0]+control[0], before[1]+control[1]][1] == 0x20)
        game.wait(lambda: game.field_control() and game.field_state()["settled"]
                  and (not sliding or game.tile() == step or game.map_id != map_id),
                  f"{name} step {before} -> {step}", 1000)
        if destination == name and step == goal and game.tile() != step:
            portal = next(r for r in warps if r[:2] == goal)
            arrival = warps[portal[3]][:2]
            require(game.tile() == arrival, f"{name} self-warp {goal} missed {arrival}")
            return surf_steps
        if game.map_id != map_id:
            require(destination and game.map_is(destination), f"{name} unexpectedly exited at {step}")
            return surf_steps
        if game.tile() == before and step in patrols and retries:
            return surf_steps + replan()
        require(game.tile() == step, f"{name} step {before} -> {step} landed on {game.tile()}")
    if destination:
        arrow = ARROW_WARPS.get(tiles[goal][1])
        if arrow:
            game.gba.step(28, DIRECTIONS[arrow][1])
        game.wait(lambda: game.map_is(destination) and game.field_control(),
                  f"controller warp {name} {goal} -> {destination}", 900)
    if adjacent is not None:
        dx, dy = adjacent[0] - game.tile()[0], adjacent[1] - game.tile()[1]
        game.face_for_step(DIRECTIONS[dx and dx // abs(dx), dy and dy // abs(dy)][1])
    return surf_steps


def walk_portal(game, maps, source, destination, *, point=None, surf=False, inactive_coords=()):
    require(game.map_is(source), f"Expected to walk from {source}, got {game.map_id:#06x}")
    if point is None:
        candidates = [r[:2] for r in maps.rows(source)[1] if r[5] * 256 + r[4] == maps.ids[destination]]
        require(len(candidates) == 1, f"Select one physical warp between {source} and {destination}")
        point = candidates[0]
    return travel(game, maps, goal=point, destination=destination, surf=surf, inactive_coords=inactive_coords)


def setup_career(game):
    from gba_m3_verify import KANTO, PROFESSORS
    from gba_m4_sinnoh_campaign_verify import train
    from gba_save_restart_test import HZSV_OFFSET

    game.new_game(KANTO)
    game.at(PROFESSORS[KANTO])
    game.starter_menu(KANTO, 0)
    train(game)
    block, _ = game.blocks()
    # Start with the D022 field tools. Badge tests still exercise the native gates.
    game.write(block + HZSV_OFFSET + 404, b"\x2c")  # Surf, Strength, Rock Smash.
    game.run_fixture(struct.pack("<BHH", game.symbols["SCR_OP_ADDITEM"], 4, 12))  # Master Balls for real throws.


def stage_badges(game, *, cave=False, high=False, gate_denied=False):
    from gba_m3_verify import KANTO, JOHTO, region_offset
    from gba_save_restart_test import HZSV_OFFSET

    for region in range(4):
        total = 8 if high or (cave and region in (JOHTO, KANTO)) else 0
        if region == JOHTO and gate_denied:
            total = 7
        game.grant_campaign_badges(region, total)
    if not cave and not high:
        block, _ = game.blocks()
        game.write(block + HZSV_OFFSET + region_offset(KANTO), b"\x19")  # Boulder, Rainbow and Soul.
    game.set_qualifications(7 if high else 0)


def escape_or_catch(game, action):
    if action == CAUGHT:
        game.write(game.symbols["gBagPosition"] + 5, b"\x01")
        game.gba.press(16)  # Bag.
        game.gba.press(1)
        game.wait(lambda: game.callback("CB2_BagMenuRun"), "battle bag opened", 900)
        game.gba.press(1)
    elif action == RAN:
        game.gba.press(128)
        game.gba.press(16)
        game.gba.press(1)
    else:
        game.gba.press(1)  # Fight.
        game.gba.step(25)
        game.gba.press(1)  # First move.


def encounter(game, shot, out, enc, entry, slug, level, *, finish, capture=True):
    from gba_m2b_verify import unpack_mon
    from gba_m8_verify import capture_pages, picture

    game.prepare_campaign_party()
    lid = entry["local_id"]
    if lid is not None:
        actor = game.visible_actor(lid, enc.position)
        require(struct.unpack_from("<H", actor, 4)[0] == object_graphics(enc, game.symbols),
                f"{enc.name} has the wrong live sprite")
    else:
        require(enc.name == "Rotom" and game.tile() == (5, 2), "Missing live TV approach")
    require(not event_flag(game, enc.receipt), f"{enc.name} already has a permanent receipt")
    intro = enc.script + "_Intro" if enc.hide else "HorizonM91_Electrode_Intro"
    if capture:
        picture(shot, out, slug + "-overworld")
        capture_pages(game, shot, out, slug + "-intro", intro, key=1)
    else:
        game.gba.press(1)
    game.wait(lambda: game.callback("CB2_InitBattle"), f"{slug} native battle", 3000, 1)
    game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, f"{slug} action menu", 4800, 1)
    mon = game.party(0, enemy=True)
    require((unpack_mon(mon)[5], mon[84]) == (game.symbols["SPECIES_" + enc.species], level),
            f"{slug} has the wrong battle species or level {mon[84]}, expected {level}")
    require(bool(game.read("gBattleTypeFlags") & (1 << 13)) == bool(enc.hide), f"{slug} has the wrong battle type")
    if capture:
        picture(shot, out, slug + "-battle")
    escape_or_catch(game, finish)
    if enc.hide and finish in (RAN, WON):
        withdrawal = enc.script + "_Withdrawal"
        game.wait(lambda: game.task("Task_DrawFieldMessage") is not None and game.message_is(withdrawal),
                  f"{slug} withdrawal text", 12000, 1)
        if capture:
            capture_pages(game, shot, out, slug + "-withdrawal", withdrawal)
        require(event_flag(game, enc.hide) if lid is None else game.object_tile(lid) is None, f"{slug} is still visible during withdrawal")
    game.settle(slug + " post-battle", 12000)
    require(game.read("gBattleOutcome", 8) == finish, f"Unexpected {slug} battle outcome {game.read('gBattleOutcome', 8)}")
    retired = finish == CAUGHT
    require(event_flag(game, enc.receipt) == retired, f"{slug} set the wrong permanent encounter state")
    require(event_flag(game, enc.hide) if lid is None else game.object_tile(lid) is None,
            f"{slug} has the wrong post-battle visibility")
    if capture:
        picture(shot, out, slug + "-post")


def enter_cerulean_cave(game, shot, maps, out, checks):
    from gba_m5_verify import add
    from gba_m8_verify import capture_pages, picture

    stage_badges(game, cave=True, gate_denied=True)
    game.repel_warp(CERULEAN, 1, 13)
    capture_pages(game, shot, out, "cerulean-cave-15-badges", "HorizonKanto_Text_CaveGuard", key=64)
    game.settle("return from Cerulean Cave badge refusal")
    require(game.map_is(CERULEAN) and game.tile() == (1, 13), "Cerulean Cave admitted a 15-badge career")
    stage_badges(game, cave=True)
    game.face_for_step(16)
    capture_pages(game, shot, out, "cerulean-cave-16-badge-hint", "HorizonKanto_Text_CaveGuardOpen", key=1)
    game.settle("return from the Cerulean Cave guard")
    walk_portal(game, maps, CERULEAN, CAVE_1)
    walk_portal(game, maps, CAVE_1, CAVE_2, point=(24, 11), surf=True)
    travel(game, maps, adjacent=(23, 16))
    game.yes("Cerulean Cave Rock Smash", advance=True)
    game.settle("finish Cerulean Cave Rock Smash", 2400)
    require(game.object_tile(7) is None, "The Cerulean Cave 2F rock did not break")
    picture(shot, out, "cerulean-cave-2f-rock-smash")
    walk_portal(game, maps, CAVE_2, CAVE_1, point=(5, 6), surf=True)
    walk_portal(game, maps, CAVE_1, CAVE_B)
    add(checks, "Cerulean Cave refused 15 badges and admitted 16, including the 2F ladder path and Rock Smash")


def solve_seafoam(game, shot, maps, out, checks):
    from gba_m5_verify import add
    from gba_m8_verify import picture
    from gba_m56_playtest import _read_flag

    stage_badges(game)
    flags = (0x4CD, 0x4CE)
    game.repel_warp(SEAFOAM_4, 11, 18)
    active = game.read("gMapHeader")
    require(game.attribute((8, 17)) & 255 == 0x52 and all(_read_flag(game, flag) for flag in flags),
            "Seafoam B4F did not initialize with the current and both receivers hidden")
    picture(shot, out, "seafoam-b4f-running-current")
    for i, (start, route) in enumerate((((6, 16), "D"), ((12, 15), "DDLDDRUURUULDRDLLLULD"))):
        game.repel_warp(SEAFOAM_3, *start)
        game.use_strength()
        game.walk_boulder_route(route)
        require(not _read_flag(game, flags[i]) and (i == 1 or _read_flag(game, flags[1])),
                f"Seafoam boulder {i + 1} did not independently reach B4F")
        picture(shot, out, f"seafoam-b3f-boulder-{i + 1}-dropped")
        if i == 0:
            game.repel_warp(SEAFOAM_4, 11, 18)
            require(game.read("gMapHeader") == active and game.object_tile(1) == (8, 18)
                    and game.object_tile(2) is None, "One boulder incorrectly stopped the B4F current")
    game.repel_warp(SEAFOAM_3, 12, 10)
    walk_portal(game, maps, SEAFOAM_3, SEAFOAM_4, point=(12, 9))
    require(game.read("gMapHeader") == game.symbols["SeafoamIslands_B4F_CurrentStopped_Layout"]
            and game.attribute((8, 17)) & 255 == 0x15, "Two boulders did not switch B4F to the stopped layout")
    picture(shot, out, "seafoam-b4f-current-stopped")
    add(checks, "Both Seafoam Strength drops, intermediate current, and calm layout verified with native input")


def leave_and_return(game, maps, enc):
    name = next(name for name in (CAVE_B, SEAFOAM_4, PLANT, VICTORY_2) if game.map_is(name))
    if name == CAVE_B:
        walk_portal(game, maps, CAVE_B, CAVE_1, surf=True)
        travel(game, maps, goal=(2, 7))
        walk_portal(game, maps, CAVE_1, CAVE_B)
    elif name == SEAFOAM_4:
        walk_portal(game, maps, SEAFOAM_4, SEAFOAM_3, point=(15, 9), surf=True)
        travel(game, maps, goal=(12, 10))
        walk_portal(game, maps, SEAFOAM_3, SEAFOAM_4, point=(12, 9))
    elif name == PLANT:
        walk_portal(game, maps, PLANT, ROUTE_10, point=(1, 11))
        walk_portal(game, maps, ROUTE_10, PLANT, point=(2, 37))
    elif name == VICTORY_2:
        walk_portal(game, maps, VICTORY_2, VICTORY_1)
        travel(game, maps, goal=(4, 4))
        walk_portal(game, maps, VICTORY_1, VICTORY_2)
    else:
        raise ValueError(f"No room re-entry route for {enc.name} on {name}")


def cold_checkpoint(rom, ids, out, job):
    from gba_m5_verify import WorldGame
    from gba_m56_playtest import _read_flag
    from gba_m85_verify import LinkedMaps
    from gba_m86_verify import cartridge
    from gba_m8_verify import no_fade, picture
    from gba_save_restart_test import Game

    index, entry, slug, flash, snapshot, party, retired = job
    enc = ENCOUNTERS[index]
    with cartridge(rom, ids, out, slug, WorldGame, flash=flash) as (game, shot, _):
        resumed = Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), f"{slug} cold fade", 1200)
        require(resumed == snapshot and game.gba.read(ids["gParties"], 600) == party,
                f"{slug} changed the saved HZSV, location, or party")
        require(_read_flag(game, enc.receipt) == retired, f"{slug} restored the wrong persistent encounter state")
        picture(shot, out, slug)
        if retired:
            require(game.object_tile(entry["local_id"]) is None, f"{slug} respawned a permanently cleared encounter")
        else:
            maps = LinkedMaps(rom.read_bytes(), rom.with_suffix(".elf").read_bytes(), ids)
            travel(game, maps, adjacent=enc.position)
            game.campaign_party = game.party()
            encounter(game, shot, out, enc, entry, slug + "-catch", expect_level(enc.tier, 78), finish=CAUGHT)
    return slug


def save_fixture(game, private, out, slug):
    from gba_m4_sinnoh_battery import native_save
    from gba_save_restart_test import FLASH_BYTES, flash_hzsv

    snapshot = native_save(game)
    flash = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
    require(flash_hzsv(flash, snapshot["save_counter"]).hex() == snapshot["hzsv"], "FLASH HZSV does not match the saved record")
    batteries = out / "saves"
    batteries.mkdir(exist_ok=True)
    (batteries / (slug + ".sav")).write_bytes(flash)
    return flash, snapshot, game.gba.read(game.symbols["gParties"], 600)


def play_m91(rom, ids, maps, entries, out, checks):
    from gba_m4_kanto_verify import fresh_process
    from gba_m5_verify import WorldGame, add
    from gba_m56_playtest import _read_flag
    from gba_m86_verify import cartridge
    from gba_m8_verify import picture

    jobs = []
    with cartridge(rom, ids, out, "m91-live", WorldGame) as (game, shot, private):
        setup_career(game)
        for index, enc in enumerate(ENCOUNTERS):
            entry = entries[enc.name]
            name, slug = entry["map"], enc.name.lower()
            if index == 0:
                enter_cerulean_cave(game, shot, maps, out, checks)
            elif index == 1:
                solve_seafoam(game, shot, maps, out, checks)
            elif index == 2:
                stage_badges(game)
                game.repel_warp(ROUTE_10, 12, 13)
                require(walk_portal(game, maps, ROUTE_10, PLANT, point=(7, 40), surf=True),
                        "Route 10 controller route never used Surf")
                picture(shot, out, "route10-into-power-plant")
                add(checks, "Route 10 shoreline Surf and controller entry into Power Plant")
            elif index == 3:
                stage_badges(game)
                game.repel_warp(ROUTE_23, 18, 30)
                walk_portal(game, maps, ROUTE_23, VICTORY_2)
            elif index == 4:
                stage_badges(game)
                game.repel_warp(PLANT, 5, 37)
            else:
                stage_badges(game)
            travel(game, maps, adjacent=enc.position, surf=name in (CAVE_B, SEAFOAM_4))
            target = 47 if name == CAVE_B else 17
            low = expect_level(enc.tier, target)
            first = WON if name == CAVE_B or enc.name == "Electrode2" else RAN
            encounter(game, shot, out, enc, entry, slug + "-low", low, finish=first)
            if enc.hide:
                require(_read_flag(game, enc.hide), f"{slug} is still available during the same visit")
            leave_and_return(game, maps, enc)
            travel(game, maps, adjacent=enc.position, surf=name in (CAVE_B, SEAFOAM_4))
            picture(shot, out, slug + "-reappeared")
            stage_badges(game, high=True)
            high = expect_level(enc.tier, 78)
            finish = CAUGHT
            encounter(game, shot, out, enc, entry, slug + "-high", high, finish=finish)
            leave_and_return(game, maps, enc)
            travel(game, maps, adjacent=enc.position, surf=name in (CAVE_B, SEAFOAM_4))
            require(game.object_tile(entry["local_id"]) is None, f"{slug} reappeared after permanent clearance")
            picture(shot, out, slug + "-retired-on-reentry")
            cold_slug = slug + ("-cold-caught" if finish == CAUGHT else "-cold-defeated")
            jobs.append((index, entry, cold_slug, *save_fixture(game, private, out, cold_slug), True))
            add(checks, f"{enc.name} low and T=78 encounter, battle outcome, and return",
                levels=[low, high], outcomes=[first, finish], flag=enc.receipt)
    for job in jobs:
        add(checks, "Native Save and cold Continue retain " + fresh_process(cold_checkpoint, rom, ids, out, job))


def verify_legacy(version, old, old_ids, rom, ids, entries, out, checks):
    from gba_m4_kanto_verify import fresh_process
    from gba_m5_verify import WorldGame, add
    from gba_m56_playtest import _read_flag
    from gba_m86_verify import cartridge

    starts = ((7, 14), (8, 1), (6, 12), (6, 9))
    jobs = []
    with cartridge(old, old_ids, out, version + "-writer", WorldGame) as (game, _, private):
        setup_career(game)
        stage_badges(game, high=True)
        for i, start in enumerate(starts):
            enc = ENCOUNTERS[i]
            entry = entries[enc.name]
            game.repel_warp(entry["map"], *start)
            require(not _read_flag(game, enc.receipt), f"{version} already used {enc.name}'s new persistent flag")
            slug = f"{version}-continue-{enc.name.lower()}"
            jobs.append((i, entry, slug, *save_fixture(game, private, out, slug), False))
    for job in jobs:
        add(checks, f"{version} native save cold Continued into M9.1 and caught {ENCOUNTERS[job[0]].name}",
            capture=fresh_process(cold_checkpoint, rom, ids, out, job))


def latest_bundle():
    import os

    local = Path(os.environ.get("HORIZON_GBA_WORK_ROOT", ROOT / ".local"))
    directory = local / "artifacts/gba"
    return directory / json.loads((directory / "latest.json").read_text())["path"]


def load_bundle(bundle, sha=None):
    from gba_m5_verify import release
    from gba_m85_verify import LinkedMaps
    from gba_m86_verify import linked_ids

    rom, receipt = release(bundle, "m5")
    if sha:
        require(receipt["sha256"][rom.name] == sha, f"{bundle} does not match the published release")
    elf = rom.with_suffix(".elf").read_bytes()
    ids = linked_ids(elf)
    return rom, receipt, ids, LinkedMaps(rom.read_bytes(), elf, ids)


def audit_budgets(receipt, checks):
    from gba_m5_verify import add

    measured = receipt["measured"]
    require(measured["rom_used_bytes"] < 30 * 1024 * 1024, "Linked ROM exceeds 30 MiB")
    require(measured["save_block1_headroom_after_hzsv_bytes"] == 1728 and measured["hzsv_v3_bytes"] == 1024,
            "SaveBlock1 budget or HZSV ABI changed")
    add(checks, "Linked ROM and HZSV v3 save budgets", **measured)


def verify_m91(args, checks):
    from gba_m4_kanto_verify import symbols
    from gba_m56_playtest import _elf_symbols

    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    old10, _, ids10, maps10 = load_bundle(args.legacy_v10, RELEASE_SHA["v1.0.0"])
    old11, _, ids11, maps11 = load_bundle(args.legacy_v11, RELEASE_SHA["v1.1.0"])
    audit_budgets(receipt, checks)
    world = receipt["conversion"]["m5_world"]
    m91 = world["kanto_legendaries"]
    audit_m91(maps.rom, ids, maps.elf, maps, world, maps11, checks)
    flags = {enc.receipt for enc in ENCOUNTERS} | {enc.hide for enc in ENCOUNTERS if enc.hide}
    require(not flag_uses(maps10.rom, dict(linked_maps(maps10.rom, maps10.groups, _elf_symbols(maps10.elf))), flags),
            "An M9.1 flag overlaps a v1.0.0 object or hidden item")
    if not args.static_only:
        play_m91(rom, symbols(rom) | ids, maps, m91["encounters"], args.out_dir, checks)
        for version, old, old_ids in (("v1.0.0", old10, ids10), ("v1.1.0", old11, ids11)):
            verify_legacy(version, old, symbols(old) | old_ids, rom, symbols(rom) | ids,
                          m91["encounters"], args.out_dir, checks)


def linked_header_names(maps):
    from gba_m56_playtest import _elf_symbols

    rows = list(_elf_symbols(maps.elf))
    headers = dict(linked_maps(maps.rom, maps.groups, rows))
    addresses = set(headers.values())
    require(len(addresses) == len(headers), "Linked map IDs share a header address")
    names = defaultdict(set)
    for name, address, _, section in rows:
        if section and address in addresses:
            names[address].add(name)
    for packed, address in headers.items():
        require(len(names[address]) == 1, f"Map {packed:#06x} has no unique linked header symbol")
    return {packed: next(iter(names[address])) for packed, address in headers.items()}


def audit_map_ids(current, legacy, current_constants, legacy_constants):
    """Check release save IDs and the physical header occupying each linked slot."""
    for symbol, packed in sorted(legacy_constants.items()):
        require(current_constants.get(symbol) == packed,
                f"Legacy constant {symbol} no longer points to {packed:#06x}")
    for packed, header in sorted(legacy.items()):
        require(current.get(packed) == header, f"Legacy map {packed:#06x} no longer links {header}")
    require({packed for packed in legacy if packed >> 8 == 0x4E} == set(range(JOHTO2_FIRST, JOHTO2_APPEND)),
            "Legacy Johto2 slots do not match the 24-map save ABI")
    appended = sorted(current.keys() - legacy.keys())
    if any(p >> 8 == 0x54 for p in appended):
        end = 0x5438 if 0x5410 in appended else 0x5410
        johto_end = 0x4E4D if 0x4E46 in appended else 0x4E46
        if 0x4E4D in appended or 0x5438 in appended:
            johto_end, end = 0x4E5A, 0x543E if 0x543B in appended else 0x543B
        if 0x4E5A in appended and end == 0x543E:
            johto_end = 0x4E5C
        require(appended == [*range(JOHTO2_APPEND, johto_end), *([0x4F05] if end == 0x543E else []), *range(0x5400, end)],
                "Expected both released Johto suffixes and complete Sinnoh milestones")
    else:
        require(JOHTO2_APPEND + len(appended) <= 0x4F00
                and appended == list(range(JOHTO2_APPEND, JOHTO2_APPEND + len(appended))),
            "New maps must occupy consecutive Johto2 slots starting at 0x4E18")
    new_constants = {current_constants[name] for name in current_constants.keys() - legacy_constants.keys()}
    require(new_constants == set(appended), "New map constants disagree with linked Johto2 slots")
    return {packed: current[packed] for packed in appended}


def write_johto_checkpoint(rom, ids, out, slug, name, point):
    from gba_m3_verify import KANTO, PROFESSORS
    from gba_m5_verify import WorldGame
    from gba_m56_playtest import _set_hzsv_badges, _set_hzsv_field_actions
    from gba_m86_verify import cartridge

    with cartridge(rom, ids, out, slug + "-writer", WorldGame) as (game, _, private):
        game.new_game(KANTO)
        game.at(PROFESSORS[KANTO])
        game.starter_menu(KANTO, 1)
        _set_hzsv_badges(game, (255,) * 4)
        _set_hzsv_field_actions(game, 1 << 9)  # D022 Rock Climb.
        game.warp(name, *point)
        require(game.map_is(name) and game.tile() == point, f"{slug}: save fixture moved")
        return save_fixture(game, private, out, slug)


def continue_johto_checkpoint(rom, ids, out, slug, name, point, flash, snapshot, party):
    from gba_m5_verify import WorldGame
    from gba_m86_verify import cartridge
    from gba_m8_verify import no_fade, picture
    from gba_save_restart_test import Game

    with cartridge(rom, ids, out, slug, WorldGame, flash=flash) as (game, shot, _):
        resumed = Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), f"{slug} cold fade", 1200)
        require(resumed == snapshot and game.gba.read(ids["gParties"], 600) == party,
                f"{slug}: cold Continue changed the save snapshot or party")
        require(game.map_is(name) and game.tile() == point, f"{slug}: cold Continue moved the player")
        if name == SUMMIT:
            game.visible_actor(1, (10, 6))
        picture(shot, out, slug)


def verify_m92_compat(args, checks):
    from gba_m4_kanto_verify import fresh_process, symbols
    from gba_m5_verify import add
    from gba_m56_playtest import parse_all_elf_map_symbols, read_rom_map_header_meta

    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    audit_budgets(receipt, checks)
    current = linked_header_names(maps)
    current_constants = parse_all_elf_map_symbols(maps.elf)
    for version, bundle in (("v1.0.0", args.legacy_v10), ("v1.1.0", args.legacy_v11)):
        old, _, old_ids, old_maps = load_bundle(bundle, RELEASE_SHA[version])
        legacy = linked_header_names(old_maps)
        appended = audit_map_ids(current, legacy, current_constants, parse_all_elf_map_symbols(old_maps.elf))
        add(checks, f"{version} linked map IDs preserved", legacy_maps=len(legacy), appended=appended)
        if version == "v1.1.0":
            summit = read_rom_map_header_meta(maps.rom, maps.groups, maps.ids[SUMMIT])
            previous = read_rom_map_header_meta(old_maps.rom, old_maps.groups, old_maps.ids[SUMMIT])
            require(summit["weather"] == previous["weather"], "Mt. Silver Summit weather changed")
            red = maps.rows(SUMMIT)[0][0]
            require(red[:4] == (1, ids["OBJ_EVENT_GFX_RED"], 10, 6)
                    and red[-2] == ids["HorizonKanto_Red"], "Mt. Silver Summit lost Red's original script binding")
            add(checks, "Mt. Silver Summit preserves Red and the v1.1.0 weather", weather=summit["weather"])
        if not args.static_only:
            old_symbols, current_symbols = symbols(old) | old_ids, symbols(rom) | ids
            for label, name, point in JOHTO_SAVE_POINTS:
                slug = f"{version}-continue-{label}"
                save = fresh_process(write_johto_checkpoint, old, old_symbols, args.out_dir, slug, name, point)
                fresh_process(continue_johto_checkpoint, rom, current_symbols, args.out_dir, slug, name, point, *save)
                add(checks, f"{version} native Save cold Continued at {label}", position=point, capture=slug)


def verify_m92(args, checks):
    from gba_m92_verify import audit_m92, play_m92
    from gba_m4_kanto_verify import symbols

    verify_m92_compat(args, checks)
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    world = receipt["conversion"]["m5_world"]["johto_m92"]
    audit_m92(maps, ids, world, checks, receipt["conversion"]["m5_world"])
    if not args.static_only:
        play_m92(rom, symbols(rom) | ids, maps, world, args.out_dir, checks)


def verify_m93(args, checks):
    from gba_m4_kanto_verify import symbols
    from gba_m93_verify import audit_m93, play_m93, write_report

    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    old10, _, _, maps10 = load_bundle(args.legacy_v10, RELEASE_SHA["v1.0.0"])
    old11, _, _, maps11 = load_bundle(args.legacy_v11, RELEASE_SHA["v1.1.0"])
    audit_budgets(receipt, checks)
    world = receipt["conversion"]["m5_world"]["johto_m93"]
    audit_m93(maps, ids, world, (maps10, maps11), checks, receipt["conversion"]["m5_world"])
    if not args.static_only:
        play_m93(rom, symbols(rom) | ids, maps, world, (old10, old11), args.out_dir, checks)
    write_report(args.out_dir, rom, receipt, checks, args.static_only)


def verify_m94a(args, checks):
    from gba_m94a_verify import verify
    verify(args, checks)


def verify_m94b(args, checks):
    from gba_m94b_verify import verify
    verify(args, checks)


def verify_m95(args, checks):
    from gba_m95_verify import verify
    verify(args, checks)


def verify_m96(args, checks):
    from hashlib import sha256
    import gba_m96_visual_audit as visual
    from gba_m5_verify import add

    # Keep the published capture matrix and the M12 static report pinned.
    # Run the same roster, framing and music checks on the M13 and M14 clean builds.
    if args.static_only and args.bundle:
        _, receipt, ids, maps = load_bundle(args.bundle)
        digest = sha256(maps.rom).hexdigest()
        if digest in {
            "97cebb3d5e4cd8ef73eb3efdf6c511e57677ba2300700448602fa50307b9e291",
            "9d393cd61cf05affcb340216935fdf533dfd781c19ee7b2f72fde77b7f778d5d",
        }:
            world = receipt["conversion"]["m5_world"]
            rows = visual.roster(world)
            batches = visual.partition(rows, visual.focal_views(world))
            labels = visual.music_labels(world, maps.rom, ids)
            views = {}
            for scenes in batches.values():
                for entry, view in scenes:
                    tile, _, _, targets, size = visual.framing(maps, entry, view)
                    song, = read(maps.rom, "<H", maps.header(entry.name) + 16)
                    views[visual.capture_id(entry, view)] = dict(
                        tile=tile, targets=targets, map_size=size, music=visual.music_row(labels, song))
            added, touched = (len({r.name for r in rows if r.category == kind}) for kind in ("added", "touched"))
            require((added, touched, len(views)) == (102, 42, 254), "Regional camera plan changed")
            (args.out_dir / "camera-plan.json").write_text(json.dumps(views, indent=2) + "\n")
            add(checks, "Linked M9.6 roster and view placement", rom_sha256=digest, added_maps=added,
                touched_maps=touched, planned_captures=len(views))
            return
    visual.verify(args, checks)


PHASES = {"m94b": verify_m94b, "m94a": verify_m94a, "m91": verify_m91, "m92-compat": verify_m92_compat,
          "m92": verify_m92, "m93": verify_m93, "m95": verify_m95, "m96": verify_m96}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True, choices=PHASES)
    parser.add_argument("--bundle", type=Path, help="published M5 bundle (default: latest build)")
    parser.add_argument("--legacy-v10", type=Path, default=LEGACY_10)
    parser.add_argument("--legacy-v11", type=Path, default=LEGACY_11)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--static-only", action="store_true", help="skip emulator checks for iteration")
    args = parser.parse_args()
    if args.out_dir is None:
        args.out_dir = OUTPUTS[args.phase]
        if args.phase == "m96" and args.static_only:
            args.out_dir /= "static"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    checks = []
    try:
        PHASES[args.phase](args, checks)
        if not args.static_only and args.phase != "m96":
            screenshots = sorted(path.resolve() for path in args.out_dir.glob("*.png") if not path.stem.endswith("-stalled"))
            for path in screenshots:
                require(struct.unpack_from(">II", path.read_bytes(), 16) == (720, 480), f"{path.name} is not a 3× capture")
            (args.out_dir / "screenshots.txt").write_text("\n".join(map(str, screenshots)) + "\n")
    finally:
        (args.out_dir / "verification.json").write_text(json.dumps(checks, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
