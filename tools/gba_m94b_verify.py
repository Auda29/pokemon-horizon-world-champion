"""Linked and mGBA checks for the northeast Sinnoh suffix."""

from collections import defaultdict
from types import SimpleNamespace
import struct

from ds_to_gba import sinnoh_m94b_battlezone as zone
from ds_to_gba.donor_placement_m5 import extent
from ds_to_gba.kanto_living_m5 import neighbors
from ds_to_gba.sinnoh_m94b_battlezone import (
    CENTERS, CHAMBER, CITY, CLUB, EAST, FIGHT, FIRST, GATE, HEATRAN, MAPS, MOUNTAIN,
    PREFIX, RESORT, STARK, SURVIVAL, VICTORY, WEST, map_id,
)
from ds_to_gba.sinnoh_reach_m5 import EntranceAudit, border_entries, grid_tile, shift
from gba_m2b_verify import SECURE_OFFSET, unpack_mon
from gba_m3_verify import SINNOH, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m5_verify import WorldMapGame, add, linked_roster_totals, pokenav_header_parts, verify_gold_master_warp_collision
from gba_m56_playtest import _elf_symbols, parse_all_elf_map_symbols, read_rom_map_header_meta, validate_linked_map_popups
from gba_m83_verify import MOVEMENT, before_items
from gba_m85_verify import audit_parties, fight, linked_text, palette_count
from gba_m86_verify import audit_placeholders, cartridge
from gba_m8_verify import capture_pages, no_fade, picture
from gba_m9_verify import (
    RELEASE_SHA, audit_budgets, audit_map_ids, bridge_walk, event_flag, flag_uses, latest_bundle, linked_header_names,
    linked_maps, load_bundle, read, require, save_fixture, setup_career, stage_badges, travel, walk_portal,
)
from gba_m92_verify import DungeonGraph, climb_axes
from gba_m94a_verify import RESOLVED, audit_battles, progress, speak, trials, visit

LOOP = (FIGHT, "Route225", SURVIVAL, "Route226", "Route228", "Route229", "Route230", FIGHT)
CONNECTIONS = (*zip(LOOP, LOOP[1:]), ("Route226", "Route227"), ("Route227", STARK), ("Route229", RESORT), (WEST, EAST))
GATED = {frozenset((FIGHT, "Route225")): "Route225_Access", frozenset(("Route226", "Route228")): "Route226_Access"}
REVERSE = {"up": "down", "down": "up", "left": "right", "right": "left"}


def border_tiles(n):
    # Both row phases of the complete General pine are used by the donor.
    if n in (FIGHT, RESORT, "Route229"):
        return 0x1DE, 0x1DF, 0x1D6, 0x1D7
    if n in (SURVIVAL, "Route225", "Route228"):
        return 0x1D6, 0x1D7, 0x1DE, 0x1DF
    if n in MOUNTAIN[1:]:
        return (0x611,)*4
    return ({"Route224": 0x170, "Route226": 0x71, "Route227": 0x271,
             "Route230": 0x170, STARK: 0x671}.get(n, 1),)*4


def audit_wild(maps, ids):
    tables = {}
    for i in range(1500):
        group, number, *fields = read(maps.rom, "<BB2x20I", ids["gWildMonHeaders"]+84*i)
        if group == number == 255:
            break
        if group == 0x54 and number >= 16:
            tables[group*256 + number] = fields
    require(set(tables) == {maps.ids[map_id(n)] for n in zone.LAND.keys() | zone.WATER.keys()}, "Wild map roster")
    for n in MAPS:
        if maps.ids[map_id(n)] not in tables:
            continue
        fields = tables[maps.ids[map_id(n)]]
        for j, ptr in enumerate(fields):
            kind = j % 5
            table = {0: zone.LAND, 1: zone.WATER, 3: zone.WATER}.get(kind, {})
            require(bool(ptr) == (n in table), f"{n} incorrect encounter field {j}")
            if ptr:
                rate, mons = read(maps.rom, "<B3xI", ptr)
                count = {0: 12, 1: 5, 3: 10}[kind]
                slots = [read(maps.rom, "<BBH", mons+4*k) for k in range(count)]
                species = set(table[n].split())
                if kind == 3:
                    species.update(("MAGIKARP", "GYARADOS"))
                require(rate and all(50 <= lo <= hi <= 65 and 1 <= s <= 493 for lo, hi, s in slots)
                        and {s for _, _, s in slots} == {ids["SPECIES_"+s] for s in species}, f"{n} wild slots {j}")
    return len(tables)


def seam_point(p, direction, offset, target):
    x, y = p
    w, h = target[:2]
    return {"up": (x-offset, h-1), "down": (x-offset, 0),
            "left": (w-1, y-offset), "right": (0, y-offset)}[direction]


def closure(edges, start):
    found, pending = {start}, [start]
    while pending:
        for node in edges[pending.pop()] - found:
            pending.append(node)
            found.add(node)
    return found


def obstacle_escapes(n, terrain, occupied, rocks, reached, ports, ids):
    """Check that the player can still reach an exit after each initial field action."""
    actions = 0
    for rock in rocks:
        point = rock[2:4]
        open_path = DungeonGraph(terrain, occupied - {point}, True)
        if rock[-2] in (ids["EventScript_RockSmash"], ids["EventScript_CutTree"]):
            require(open_path.reached(point) & ports, f"{n} trapped after clearing {point}")
            actions += 1
            continue
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            stand = shift(point, (-dx, -dy))
            destination = shift(point, (dx, dy))
            if (stand not in reached or point not in open_path.outgoing.get(stand, ())
                    or destination not in open_path.outgoing[point] or destination in ports):
                continue
            after = DungeonGraph(terrain, (occupied - {point}) | {destination}, True)
            require(after.reached(point) & ports, f"{n} trapped after pushing {point} to {destination}")
            actions += 1
    return actions


def audit_terrain(maps, ids, data, headers, world):
    names = {maps.ids[map_id(n)]: n for n in (*MAPS, *zone.TOUCHED)}
    by_id = {v: k for k, v in maps.ids.items() if v in headers}
    popups, _ = validate_linked_map_popups(maps.rom, maps.elf)
    exits, crossings = defaultdict(set), defaultdict(set)
    linked, seams, peaks = set(), set(), []
    charts = {}
    sizes = {"ROUTE_224": (1, 2), "ROUTE_225": (1, 2), "ROUTE_228": (1, 2),
             "ROUTE_229": (2, 1), "ROUTE_230": (3, 1)}
    motions = {v: k for k, v in MOVEMENT.items()}
    warps_checked = obstacles = actions = 0
    for packed, n in names.items():
        name = map_id(n)
        grid = maps.grid(packed)
        objects, warps, _, signs, borders = maps.rows(name)
        require(palette_count(maps.rom, ids, objects) == data["obj_palettes"][name] <= 14, n+" palettes")
        # Only the verified M15 retirement holes have no physical footprint.
        before_items(world, name, objects, ids)
        retired = world.get("sinnoh_items", {}).get("retired", ())
        objects = [o for o in objects if o[-1] not in retired]
        for ptr in [o[-2] for o in objects]+[s[-1] for s in signs if s[2] < 5]:
            require(ptr and read(maps.rom, "<B", ptr)[0] != ids["SCR_OP_END"], n+" placeholder")
        if n in MAPS:
            layout, = read(maps.rom, "<I", headers[packed])
            border, = read(maps.rom, "<I", layout+8)
            require(read(maps.rom, "<4H", border) == border_tiles(n), n+" cropped or unexpected border")
            section = read_rom_map_header_meta(maps.rom, maps.groups, packed)["mapsec"]
            x, y, _ = zone.CHART[zone.section(n)]
            # Indoor maps share the town or route section without an entry popup.
            popup = popups[map_id(n.split("_")[0])][1]
            require(section == ids["MAPSEC_SINNOH_"+zone.section(n)] and
                    read(maps.rom, "<4B", ids["gRegionMapEntries"]+section*8) == (x, y, *sizes.get(zone.section(n), (1, 1)))
                    and 0 <= x < 28 and 0 <= y < 15 and popup <= 80, n+" chart or popup")
            charts[n] = [x, y, popup]
            tiles = 0
            for obj in objects:
                if obj[1] & 0x4000:
                    require(n == CHAMBER and obj[1] == 0x4000 | ids["SPECIES_HEATRAN"], "Unexpected oversized actor")
                    tiles += 16*7
                else:
                    info, = read(maps.rom, "<I", ids["gObjectEventGraphicsInfoPointers"]+obj[1]*4)
                    size, w, h = read(maps.rom, "<Hhh", info+6)
                    require(0 < w <= 32 and 0 < h <= 32, f"{n} large OBJ {w}x{h}")
                    tiles += (size+31)//32
            if n == "Route224":
                w, h, cells = grid[:3]
                require(all(cells[i] & 0xC00 for i in (*range(w), *range(0, w*h, w))) and not borders,
                        "Route 224 leaks to an unlinked donor seam")
                require([cells[y*w+x] for y in (11, 12) for x in (37, 38)] == list(range(0x6C0, 0x6C4)),
                        "Route 224 must use all four solid White Rock quadrants")
            if n == EAST:
                require(all(grid_tile(grid, (x, y))[0] == 0x3201 for y in (65, 66, 67)
                            for x in (range(9) if y == 67 else range(2, 5))),
                        "Stark Mountain lower passage changed floor at the seam")
            if n == "Route228":
                require(all(grid_tile(grid, (x, y))[0] == 0x3001 for y in (90, 91) for x in range(16, 19)),
                        "Valor connection buffer contains foreign secondary graphics")
            if n == "Route229":
                require(grid_tile(grid, (34, 16))[0] == 0x05E6 and grid_tile(grid, (36, 17))[0] == 0x0403
                        and (36, 17, 1, ids[PREFIX+"Coast"]) in signs, "Route 229 pine or sign moved")
            if n == GATE:
                require(len(warps) == 1 and grid_tile(grid, (4, 1))[0] & 0xC00
                        and objects[0][-2] == ids[PREFIX+"Frontier"], "Frontier exit still open")
            peaks.append(tiles)
            require(tiles + 7*64 + 64 <= 1024, n+" follower tile budget")
        # A facing range is not a patrol. Keep the full swept area of
        # each real walker blocked for all exits and obstacle checks.
        areas = {o[0]: extent(dict(x=o[2], y=o[3], movement_type=motions[o[5]],
                                  movement_range_x=o[6] & 15, movement_range_y=o[6] >> 4)) for o in objects}
        occupied = set().union(*areas.values())
        terrain = SimpleNamespace(tiles={(x, y): grid_tile(grid, (x, y)) for x in range(grid[0]) for y in range(grid[1])},
                                  warp_points={w[:2] for w in warps})
        terrain.climb_axes = climb_axes(name, terrain.tiles)
        graph = DungeonGraph(terrain, occupied, True)
        ports = set(terrain.warp_points)
        for i, row in enumerate(warps):
            target = 256*row[5]+row[4]
            require(target in by_id and row[3] < len(maps.rows(by_id[target])[1]), f"{n}:{i} dangling warp")
            if n not in MAPS and target not in names:
                continue
            back = maps.rows(by_id[target])[1][row[3]]
            v, b = terrain.tiles[row[:2]]
            require((not v & 0xC00 or b == 0x69) and b in range(0x60, 0x6C) and 256*back[5]+back[4] == packed,
                    f"{n}:{i} inaccessible or missing return")
            landing = (row[0], row[1]+1) if b in (0x60, 0x69) else row[:2]
            require(landing not in occupied and not terrain.tiles[landing][0]&0xC00, f"{n} blocked landing {landing}")
            linked.add((n, names[target]))
            warps_checked += 1
        for direction, offset, target in borders:
            if n in MAPS:
                other = names[target]
                require((REVERSE[direction], -offset, packed) in maps.rows(by_id[target])[4], n+" asymmetric seam")
                seams.add((n, other))
            tg = maps.grid(target)
            points = [p for _, p in border_entries(grid, [(direction, offset, tg)])]
            ports.update(points)
            if n not in MAPS:
                continue
            require(bool(points) == (frozenset((n, other)) not in GATED), n+" unexpected gate/seam")
            # Include otherwise walkable pairs rejected by border_entries for
            # mismatched elevation, so a narrowed seam cannot pass unnoticed.
            w, h = grid[:2]
            edge = {"up": ((x, 0) for x in range(w)), "down": ((x, h-1) for x in range(w)),
                    "left": ((0, y) for y in range(h)), "right": ((w-1, y) for y in range(h))}[direction]
            for p in edge:
                q = seam_point(p, direction, offset, tg)
                cell = grid_tile(tg, q)
                if cell is None or (grid_tile(grid, p)[0] | cell[0]) & 0xC00:
                    continue
                require(p in points, f"{n} incompatible seam at {p}")
                require(p not in occupied and grid_tile(grid, p)[0] >> 12 == grid_tile(tg, q)[0] >> 12,
                        f"{n} blocked or mismatched seam {p}")
                crossings[n, p].add((other, q))
        reached = set()
        for p in ports:
            if any(cell >> 12 == 15 for cell in grid[2]):
                walk = bridge_walk(graph.edges | {p: graph.outgoing.get(p, set())}, terrain.tiles, p)
            else:
                walk = graph.reached(p)
            require(len(walk) > 1, f"{n} cannot depart {p}")
            reached.update(walk)
            exits[n, p].update((n, q) for q in walk & ports)
            if n == CITY:
                require({(6, 56), (7, 57)} <= walk and (7, 58, 2, ids[PREFIX+"FerrySign"]) in signs,
                        "Snowpoint ferry or its notice is inaccessible")
            if n == VICTORY and p in ((30, 7), (43, 32)):
                require({(43, 32), (30, 7)} <= walk, "Eastern Victory Road exit disconnected")
        if n not in MAPS:
            continue
        removable = {ids["EventScript_RockSmash"], ids["EventScript_CutTree"]}
        rocks = [o for o in objects if o[-2] in removable | {ids["EventScript_StrengthBoulder"]}]
        require(len({o[-1] for o in rocks}) == len(rocks) and all(16 <= o[-1] < 24 for o in rocks), n+" obstacle flags")
        obstacles += len(rocks)
        actions += obstacle_escapes(n, terrain, occupied, rocks, reached, ports, ids)
        # Keep the seam and exit checks above fully obstructed. Only optional
        # rewards may depend on trees/rocks, each reachable before removal.
        cleared = {o[2:4] for o in rocks if o[-2] in removable
                   and EntranceAudit.approaches(terrain, {o[2:4]}) & (reached - ports)}
        if cleared:
            graph = DungeonGraph(terrain, occupied - cleared, True)
            for p in ports:
                reached.update(bridge_walk(graph.edges | {p: graph.outgoing.get(p, set())}, terrain.tiles, p))
        for obj in objects:
            accessible = reached
            if len(areas[obj[0]]) > 1:
                # Speak while this walker is at its anchor. Its own patrol
                # does not occupy every adjacent tile at the same time.
                others = set().union(*(cells for lid, cells in areas.items() if lid != obj[0]))
                at_rest = DungeonGraph(terrain, (others - cleared) | {obj[2:4]}, True)
                accessible = set().union(*(bridge_walk(at_rest.edges | {p: at_rest.outgoing.get(p, set())},
                                                       terrain.tiles, p) for p in ports))
            require(EntranceAudit.approaches(terrain, {obj[2:4]}) & (accessible - ports),
                    f"{n} inaccessible actor {obj[0]} at {obj[2:4]}")
        for x, y, kind, _ in signs:
            if kind == 7:
                require(neighbors((x, y)) & reached, f"{n} inaccessible treasure at {x, y}")
                continue
            require((x, y+1) in reached, f"{n} unreadable sign at {x, y}")
    expected = {(a, b) for pair in CONNECTIONS for a, b in (pair, pair[::-1])}
    require(seams == expected and sum(map(len, crossings.values())) == 136, "Missing or unexpected outdoor connections")
    for pair, gate in GATED.items():
        require(all((n, gate) in linked and (gate, n) in linked for n in pair), gate+" does not connect both sides")
    require(warps_checked == 92 and obstacles == 37 and len({tuple(v[:2]) for v in charts.values()}) == 11,
            "Incomplete Battle Zone census")
    # Resolve split galleries and elevated side paths through their adjacent half only.
    # A full circuit in the other direction must never hide a blocked direct route.
    for node in exits:
        if node[0] in zone.TOUCHED:
            continue
        partner = {WEST:EAST, EAST:WEST, SURVIVAL:"Route226", "Route227":STARK}.get(node[0])
        allowed = {node[0], partner}
        net = {p: edges | {q for q in crossings[p] if q[0] in allowed} for p, edges in exits.items() if p[0] in allowed}
        found = closure(net, node)
        require(all(p in found for p in net if p[0] == node[0]), f"Disconnected entrance {node}")
    return dict(entrances=len(exits), directed_pairs=sum(len(v)-1 for v in exits.values()),
                seam_tiles=sum(map(len, crossings.values())), warp_records=warps_checked, obstacles=obstacles,
                initial_obstacle_actions=actions, max_obj_tiles=max(peaks), chart_xy_popup_px=charts)


def audit(rom, maps, ids, receipt, baselines, checks):
    world = receipt["conversion"]["m5_world"]
    data = world["sinnoh_m94b"]
    constants = parse_all_elf_map_symbols(maps.elf)
    require(linked_roster_totals(constants, maps.elf, world) == (1338, 3827), "Map/warp census")
    audit_placeholders(maps.rom, maps.elf, ids, checks, world)
    verify_gold_master_warp_collision(rom, maps.elf, maps.groups)
    headers = dict(linked_maps(maps.rom, maps.groups, _elf_symbols(maps.elf)))
    current = linked_header_names(maps)
    require(len(headers) == 1338 and data["morti_commit"] == zone.morti.MORTI_COMMIT, "Unpinned map inputs")
    for old in baselines:
        suffix = audit_map_ids(current, linked_header_names(old), constants, parse_all_elf_map_symbols(old.elf))
        for module in (zone.base, zone):
            require(all(suffix[module.FIRST_MAP+i] == module.header(n) for i, n in enumerate(module.MAPS)), "Sinnoh IDs")
        require(not flag_uses(old.rom, dict(linked_maps(old.rom, old.groups, _elf_symbols(old.elf))), set(zone.FLAGS)),
                "Released event flag collision")
    bucket = {0x3022: [(maps.ids[map_id(FIRST)], 1)], 0x3023: [(maps.ids[map_id(CHAMBER)], 1)],
              0x301C: [(maps.ids[map_id(CLUB)], 2)]}
    audit_battles(maps, ids, data, headers, zone, (HEATRAN,), bucket, projection=world)
    if "sinnoh_items" in world:
        items = world["sinnoh_items"]
        require({r["flag_id"] for r in items["visible"] if 0x3025 <= r["flag_id"] <= 0x302F}
                == set(range(0x3025, 0x3030)) - {0x3028, 0x302F}
                and {0x3028, 0x302F} <= set(items["retired"]), "Battle Zone migration")
        require(maps.rows(map_id("Route224"))[0][1][8:] ==
                (ids["ITEM_UP_GRADE"], ids["Common_EventScript_FindItem"], 0x3025), "Route 224 replacement")
    wild = audit_wild(maps, ids)
    trainers = []
    for tid, n, name, _, x, y, team in zone.TRAINERS:
        script = ids[PREFIX+f"Trainer{tid}"]
        require(read(maps.rom, "<B2xH", script) == (ids["SCR_OP_TRAINERBATTLE"], tid)
                and 1904 <= tid <= 2926 and tid != 2767, name+" Sinnoh slot")
        trainers.append(dict(id=tid, name=name, team=team))
    require(len({t["id"] for t in trainers+world["sinnoh_living"]["trainers"]}) ==
            len(trainers)+len(world["sinnoh_living"]["trainers"]), "Reused Sinnoh trainer ID")
    # Decode the opponent operand at all linked trainerbattle entry points,
    # including those outside Sinnoh and challenges initiated by interaction.
    owners = []
    live = [a for a in world["sinnoh_parity"]["actors"] if "id" in a]
    roster = {row["id"] for row in live + trainers + world["sinnoh_living"]["trainers"]}
    names = {packed: name for name, packed in maps.ids.items() if packed in headers}
    for name in names.values():
        for obj in maps.rows(name)[0]:
            if 0x08000000 <= obj[-2] < 0x0A000000:
                op, opponent = read(maps.rom, "<B2xH", obj[-2])
                if op == ids["SCR_OP_TRAINERBATTLE"] and opponent in roster:
                    owners.append((name, opponent))
    require(len(names) == 1338 and sorted(owners) == sorted((a["map"], a["id"]) for a in live),
            "Trainer battle owns a duplicate or missing HZSV slot")
    audit_parties(maps.rom, maps.elf, ids, trainers)
    doors = maps.rows(map_id(RESORT))[1]
    for slot, pos, room, lane in ((0, (9, 10), CENTERS[2], 0), (2, (4, 17), "ResortArea_House", 0),
                                  (4, (5, 17), "ResortArea_House", 1)):
        warp = doors[slot]
        require(warp[:2] == pos and warp[3] == lane and 256*warp[5]+warp[4] == maps.ids[map_id(room)],
                f"Resort Area facade at {pos} points to the wrong room")
        back = maps.rows(map_id(room))[1][lane]
        require(back[3] == slot and 256*back[5]+back[4] == maps.ids[map_id(RESORT)],
                f"{room} does not return to {pos}")
    require(maps.rows(map_id(CENTERS[2]))[1][1][3] == 0, "Wrong second Resort Center exit")
    for center in CENTERS:
        heal = ids["HEAL_LOCATION_SINNOH_"+zone.section(center)]
        packed = maps.ids[map_id(center)]
        require(read(maps.rom, "<4H", ids["sWhiteoutRespawnHealCenterMapIdxs"]+8*(heal-1)) == (0x54, packed%256, 7, 4)
                and read(maps.rom, "<B", ids["sWhiteoutRespawnHealerNpcIds"]+heal-1) == (1,)
                and maps.rows(map_id(center))[0][0][-2] == ids["HorizonSinnoh_Nurse"]
                and grid_tile(maps.grid(packed), (10, 1))[1] == 0x83, center+" nurse, PC or respawn")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    maximum = max(sum(widths[c] for c in line) for label in data["text_labels"] for line in linked_text(maps.rom, ids, label))
    require(maximum == data["max_line_px"] <= 208, "Linked dialogue exceeds 208 px")
    terrain = audit_terrain(maps, ids, data, headers, world)
    region = {map_id(n) for n in MAPS}
    pickups = len(data["pickups"])
    if "sinnoh_items" in world:
        pickups = sum(r["map"] in region for kind in ("visible", "hidden") for r in items[kind])
    add(checks, "All 40 maps and both legacy entrances pass linked checks", linked_maps=len(headers),
        broken_borders=0, max_line_px=maximum, max_obj_palettes=max(data["obj_palettes"].values()), flag_collisions=0, dangling_warps=0,
        archived_trainers=len(trainers), trainers=sum(a["map"] in region for a in live),
        pickups=pickups, archived_pickups=len(data["pickups"]), wild_maps=wild, **terrain)


def champion_checkpoint(rom, ids, out, slug):
    with cartridge(rom, ids, out, slug+"-writer", WorldMapGame) as (game, _, private):
        setup_career(game)
        stage_badges(game, high=True)
        progress(game, *RESOLVED, 199, 200, 203)
        game.repel_warp(map_id(CITY), 6, 56)
        game.face_for_step(128)
        return save_fixture(game, private, out, slug)


def continue_champion(rom, ids, out, slug, flash, snapshot, party):
    from gba_save_restart_test import Game
    with cartridge(rom, ids, out, slug, WorldMapGame, flash=flash) as (game, shot, _):
        restored = Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), slug, 1200)
        require(restored == snapshot and game.gba.read(ids["gParties"], 600) == party and game.flag(SINNOH, 203)
                and game.map_is(map_id(CITY)) and game.object_tile(6) == (6, 57), slug+" lost the sailor or save state")
        game.face_for_step(128)
        speak(game, shot, out, slug+"-sail", "Sail", sail=True)
        require(game.map_is(map_id(FIGHT)), slug+" failed to sail immediately after Continue")
        picture(shot, out, slug+"-arrival")


def rayquaza(game):
    mon = bytearray(game.party())
    pid, ot, data, growth, *_ = unpack_mon(mon)
    value, = struct.unpack_from("<H", data, growth)
    struct.pack_into("<H", data, growth, (value & ~0x7FF) | game.symbols["SPECIES_RAYQUAZA"])
    struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 65535)
    struct.pack_into("<12I", mon, SECURE_OFFSET, *(v^pid^ot for v in struct.unpack("<12I", data)))
    game.campaign_party = bytes(mon)
    game.prepare_campaign_party()
    game.set_fixture_moves((89, 0, 0, 0))  # Earthquake for the KO branch.
    game.campaign_party = game.party()


def verify_sprites(game, shot, out, checks):
    from pathlib import Path
    from PIL import Image
    game.gba.step(30)
    require(game.follower() == game.symbols["SPECIES_RAYQUAZA"], "Rayquaza follower not active")
    objects = game.gba.read(game.symbols["gObjectEvents"], 16*36)
    active = {o[8]: o for i in range(0, len(objects), 36) if (o:=objects[i:i+36])[0]&1}
    allocations = {}
    for lid, species, size in ((2, "heatran", 32), (0xFE, "rayquaza", 64)):
        sprite = game.gba.read(game.symbols["gSprites"]+68*active[lid][35], 68)
        tile = struct.unpack_from("<H", sprite, 4)[0] & 1023
        span = size*size//64
        start = struct.unpack_from("<H", sprite, 64)[0]
        require(sprite[62]&5 == 1 and 0 < start <= tile and tile+span <= start+7*span <= 1024,
                f"{species}: invalid OBJ allocation at {start}/{tile}")
        allocations[species] = [start, start+7*span]
        # Compare all six native frames to the private engine checkout, independent
        # of the live animation index and the ROM compressor used for the sheet.
        path = Path(__file__).resolve().parents[1]/".local/pokeemerald-expansion/graphics/pokemon"/species/"overworld.png"
        with Image.open(path) as im:
            require(im.size == (size*6, size) and im.mode == "P", species+" incorrect sheet dimensions")
            pixels = im.load()
            expected = bytes(pixels[x, y] | pixels[x+1, y]<<4 for f in range(6)
                             for top in range(0, size, 8) for left in range(f*size, (f+1)*size, 8)
                             for y in range(top, top+8) for x in range(left, left+8, 2))
        actual = game.gba.read(0x06010000+(start+span)*32, len(expected))
        require(actual == expected, f"{species} OBJ VRAM differs from native sheet at {start}/{tile}")
    a, b = allocations.values()
    require(a[1] <= b[0] or b[1] <= a[0], "Heatran and Rayquaza tile ranges overlap")
    picture(shot, out, "heatran-rayquaza")
    add(checks, "All six Heatran and Rayquaza frames match OBJ VRAM", tile_ranges=allocations)


def blackout(game, shot, out, center):
    ids = game.symbols
    require(game.native_heal_map() == ids[map_id(center)], center+" transition did not set respawn")
    game.write(ids["gParties"]+86, bytes(2))
    game.write(ids["gBattleOutcome"], bytes([2]))
    game.write(ids["gMain"], bytes(4))
    game.write(ids["gMain"]+4, struct.pack("<I", ids["CB2_WhiteOut"] | 1))
    game.write(ids["gMain"]+0x438, bytes([0]))
    game.wait(lambda: game.field_control() and no_fade(game), center+" native blackout", 6000, 1)
    require(game.map_is(map_id(center)) and game.tile() == (7, 4) and struct.unpack_from("<H", game.party(), 86)[0] > 0,
            center+" unsafe blackout")
    picture(shot, out, "blackout-"+center.lower())


def service(game, shot, out, maps, n):
    if n in CENTERS:
        travel(game, maps, goal=(7, 4))
        game.face_for_step(UP)
        game.write(game.symbols["gParties"]+86, b"\x01\x00")
        game.gba.press(1)
        game.yes(n+" nurse", advance=True)
        game.settle(n+" heal", 3600)
        require(struct.unpack_from("<H", game.party(), 86)[0] > 1, n+" nurse failed")
        picture(shot, out, "healed-"+n.lower())
        travel(game, maps, goal=(10, 2))
        game.face_for_step(UP)
        game.gba.press(1)
        game.menu(0, n+" PC", advance=True)
        game.wait(lambda: game.task("Task_PCMainMenu") is not None, n+" storage", 2400, 1)
        game.gba.step(60)
        picture(shot, out, "storage-"+n.lower())
        game.gba.press(2)
        game.wait(lambda: game.task("Task_HandleMultichoiceInput") is not None, "PC terminal", 2400)
        game.wait(game.field_control, "turn off PC", 1200, 2)
    else:
        travel(game, maps, goal=(3, 3))
        game.face_for_step(32)
        game.gba.press(1)
        game.wait(lambda: game.task("Task_ShopMenu") is not None, n+" Mart", 1800)
        game.gba.press(1)
        game.wait(lambda: game.task("Task_BuyMenu") is not None, n+" stock", 2400)
        game.gba.step(45)
        picture(shot, out, "stock-"+n.lower())
        game.wait(lambda: game.task("Task_ShopMenu") is not None, n+" close list", 2400, 2)
        game.wait(game.field_control, n+" close Mart", 1800, 2)
    game.gba.step(30)


def cross(game, maps, source, target, point):
    name, dest = map_id(source), map_id(target)
    direction, offset, packed = next(r for r in maps.rows(name)[4] if r[2] == maps.ids[dest])
    landing = seam_point(point, direction, offset, maps.grid(packed))
    travel(game, maps, goal=point, surf=True)
    key = {"up":64, "down":128, "left":32, "right":16}[direction]
    for _ in range(45):
        game.gba.step(keys=key)
        if game.map_is(dest):
            break
    game.gba.step(18)
    game.wait(lambda: game.map_is(dest) and game.field_control() and game.field_state()["settled"],
              f"{source} seam to {target}", 1200)
    require(game.tile() == landing, f"{source} seam landed at {game.tile()} instead of {landing}")


def journey(game, shot, out, maps, data, regional, checks, trainer):
    from gba_m85_verify import clear_sinnoh
    from gba_m56_playtest import _set_hzsv_field_actions

    setup_career(game)
    stage_badges(game, high=True)
    # This Champion can use the actual Route 226 and Stark Mountain cliffs.
    _set_hzsv_field_actions(game, 0x22D)  # Cut, Surf, Strength, Smash, Climb
    progress(game, *RESOLVED, 199, 200)
    game.run_fixture(struct.pack("<BH", game.symbols["SCR_OP_SETFLAG"], 0x862))
    game.repel_warp(map_id(CITY), 6, 56)
    clear_sinnoh(game)
    game.open_pokenav_map()
    reference = tuple(p.tobytes() for p in pokenav_header_parts(shot()))
    game.close_pokenav_map()
    seen = set()

    def chart(n):
        require(game.map_is(map_id(n)), "Expected "+n)
        if n not in seen:
            if n == GATE:
                travel(game, maps, goal=(4, 5))  # Frame the north wall and attendant.
            print("Visit", n, game.tile(), flush=True)
            visit(game, shot, out, maps, n, regional, reference, "M9.4b")
            seen.add(n)

    def go(n, point=None):
        source = next(k for k in (*MAPS, *zone.TOUCHED) if game.map_is(map_id(k)))
        if point is None:
            door = next(r[:2] for r in maps.rows(map_id(source))[1] if r[5]*256+r[4] == maps.ids[map_id(n)])
            walk_portal(game, maps, map_id(source), map_id(n), point=door, surf=True)
        else:
            cross(game, maps, source, n, point)
        if n in MAPS:
            chart(n)

    def talk(pos, label, slug, sail=False):
        travel(game, maps, adjacent=pos, surf=True)
        speak(game, shot, out, slug, label, sail=sail)

    def resident(n, x, y, slug):
        talk((x, y), f"{n}_{x}_{y}_", slug)

    def town(n):
        center = n+"_PokemonCenter_1F"
        go(center)
        service(game, shot, out, maps, center)
        go(n+"_PokemonCenter_2F")
        go(center)
        go(n)
        if n == RESORT:
            require(game.tile() == (9, 11), "Resort Center exit missed its facade")
        blackout(game, shot, out, center)
        if n == RESORT:
            walk_portal(game, maps, map_id(center), map_id(n), point=(7, 8))
            require(game.tile() == (9, 11), "Resort Center second exit missed its facade")
        else:
            go(n)
        if n != RESORT:
            go(n+"_Mart")
            service(game, shot, out, maps, n+"_Mart")
            go(n)
        for house in (k for k in MAPS if k.startswith(n+"_House")):
            # The northern house sits on a ridge accessible only from Route 226.
            if house == "SurvivalArea_House1":
                go("Route226", (31, 18))
                go(SURVIVAL, (0, 5))
            go(house)
            go(n)
            if n == RESORT:
                require(game.tile() == (4, 18), "Resort house west exit missed its facade")
                walk_portal(game, maps, map_id(n), map_id(house), point=(5, 17))
                walk_portal(game, maps, map_id(house), map_id(n), point=(4, 8))
                require(game.tile() == (5, 18), "Resort house east exit missed its facade")
            if house == "SurvivalArea_House1":
                go("Route226", (31, 5))
                go(SURVIVAL, (0, 18))
        add(checks, n+" nurse, storage, upstairs, native blackout and local services")

    def climb():
        go(STARK, (38, 0))
        go(FIRST)
        if not event_flag(game, 0x3022):
            talk((16, 27), "Buck", "buck-introduction")
            require(event_flag(game, 0x3022), "Buck did not leave for the chamber")
        go(WEST)
        go(EAST, (47, 67))
        go(WEST, (0, 4))
        go(CHAMBER)

    game.face_for_step(128)
    speak(game, shot, out, "snowpoint-refusal", "Locked")
    require(game.map_is(map_id(CITY)) and not game.flag(SINNOH, 203), "Non-Champion boarded")
    progress(game, 203)
    talk((6, 57), "Sail", "snowpoint-ferry", True)
    chart(FIGHT)
    talk((15, 19), "Homeward", "fight-return", True)
    require(game.map_is(map_id(CITY)), "Return boat failed")
    talk((6, 57), "Sail", "snowpoint-reboard", True)
    add(checks, "Snowpoint refuses non-Champions and sails both ways with the Sinnoh title")
    go(GATE)
    talk((4, 3), "Frontier", "stadium-attendant")
    go(FIGHT)
    town(FIGHT)
    go("Route225_Access")
    go("Route225")
    go("Route225_House")
    resident("Route225_House", 6, 5, "hiker-225")
    go("Route225")
    go(SURVIVAL, (31, 15))
    town(SURVIVAL)
    go(CLUB)
    require(game.object_tile(2) is None, "Buck already at the Battleground")
    talk((9, 3), "Hint", "grandpa-hint")
    resident(CLUB, 5, 3, "roark")
    resident(CLUB, 1, 6, "gardenia")
    go(SURVIVAL)
    go("Route226", (31, 18))
    go("Route226_House")
    resident("Route226_House", 6, 4, "gentleman-226")
    go("Route226")
    go("Route227", (79, 0))
    go("Route227_House")
    go("Route227")
    climb()
    require(not game.object_tile(2), "Premature Heatran")
    talk((5, 7), "Stone", "buck-stone")
    require(event_flag(game, 0x3023), "Magma Stone missing")
    go(WEST)
    go(EAST, (47, 4))
    go(WEST, (0, 67))
    go(FIRST)
    go(STARK)
    go("Route227", (13, 31))
    go("Route226", (23, 59))
    go(SURVIVAL, (0, 18))
    go(CLUB)
    talk((9, 3), "AskBuck", "grandpa-ask-buck")
    require(not event_flag(game, 0x3024), "Grandpa returned the stone for Buck")
    talk((7, 6), "ReturnStone", "buck-at-battleground")
    require(event_flag(game, 0x3024), "Stone not returned")
    talk((7, 6), "BuckAwake", "buck-awake")
    talk((9, 3), "AwakeHeatran", "grandpa-awake")
    go(SURVIVAL)
    go("Route226", (31, 18))
    go("Route227", (79, 0))
    rayquaza(game)
    climb()
    travel(game, maps, goal=(5, 6))
    verify_sprites(game, shot, out, checks)
    trials(game, shot, out, maps, data, HEATRAN, checks)
    stage_badges(game, high=True)
    go(WEST)
    go(EAST, (47, 4))
    go(WEST, (0, 67))
    go(FIRST)
    go(STARK)
    go("Route227", (13, 31))
    go("Route226", (23, 59))
    go(SURVIVAL, (0, 18))
    go(CLUB)
    talk((9, 3), "QuietMountain", "grandpa-quiet")
    talk((7, 6), "BuckCaught", "buck-caught")
    add(checks, "Buck and Grandpa have distinct dialogue before the stone return, while Heatran is awake and after capture")
    go(SURVIVAL)
    go("Route226", (31, 18))
    go("Route226_Access")
    go("Route228")
    for suffix in ("House1", "House2"):
        go("Route228_"+suffix)
        if suffix == "House1":
            resident("Route228_House1", 6, 4, "old-man-228")
        go("Route228")
    go("Route229", (19, 93))
    go(RESORT, (34, 29))
    town(RESORT)
    go("ResortArea_Villa")
    resident("ResortArea_Villa", 3, 4, "villa-library")
    go(RESORT)
    go("ResortArea_RibbonSyndicate_F1")
    resident("ResortArea_RibbonSyndicate_F1", 8, 6, "ribbon-welcome")
    go("ResortArea_RibbonSyndicate_F2")
    resident("ResortArea_RibbonSyndicate_F2", 8, 6, "ribbon-care")
    go("ResortArea_RibbonSyndicate_F1")
    go(RESORT)
    go("Route229", (4, 0))
    go("Route230", (0, 20))
    go(FIGHT, (0, 18))
    add(checks, "Controller traversal of the full Battle Zone loop and both access gates")
    game.repel_warp(map_id(VICTORY), 43, 33)
    go("Route224")
    travel(game, maps, goal=(37, 13), surf=True)
    game.face_for_step(UP)
    capture_pages(game, shot, out, "white-rock", PREFIX+"WhiteRock_Text", key=1)
    game.settle("white rock")
    travel(game, maps, adjacent=(13, 56), surf=True)
    pocket, upgrade = game.symbols["POCKET_ITEMS"], game.symbols["ITEM_UP_GRADE"]
    quantity = game.item_count(pocket, upgrade)
    require(not event_flag(game, 0x3025), "Route 224 already collected")
    game.gba.press(1)
    game.settle("Route 224 treasure", 3000)
    require(event_flag(game, 0x3025) and game.item_count(pocket, upgrade) == quantity + 1,
            "Route 224 item missing")
    go(VICTORY)
    go("Route224")
    require(event_flag(game, 0x3025) and game.item_count(pocket, upgrade) == quantity + 1,
            "Route 224 pickup reset")
    require(seen == set(MAPS), f"Missing visits {set(MAPS)-seen}")
    add(checks, "Victory Road east exit and return, white rock and persistent Route 224 treasure")
    add(checks, "SINNOH MAP FULL VIEW opened on all 40 new maps with their own section pins")
    game.set_qualifications(0)
    tid = trainer["id"]
    game.run_fixture(struct.pack("<BH", game.symbols["SCR_OP_CLEARTRAINERFLAG"], tid))
    trainer = dict(trainer, name=str(tid))
    expected = [game.symbols["SPECIES_PINSIR"], game.symbols["SPECIES_LANTURN"]]
    levels, _ = fight(game, shot, out, trainer, 32, expected)
    add(checks, "Route 225 scales with 32 badges and records only its own trainer victory",
        trainer=tid, levels=levels, slot=trainer["slot"])


def verify(args, checks):
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    old = {version: load_bundle(bundle, RELEASE_SHA[version]) for version, bundle in
           (("v1.0.0", args.legacy_v10), ("v1.1.0", args.legacy_v11))}
    audit_budgets(receipt, checks)
    audit(rom, maps, ids, receipt, [bundle[3] for bundle in old.values()], checks)
    terrain = checks[-1]
    out = args.out_dir
    if not args.static_only:
        ids = symbols(rom) | ids
        for callback in ("GetRegionMapCallback", "GetMenuHandlerCallback"):
            ids[callback] &= ~1
        for version, (legacy, _, legacy_ids, _) in old.items():
            slug = version+"-snowpoint"
            saved = fresh_process(champion_checkpoint, legacy, symbols(legacy)|legacy_ids, out, slug)
            fresh_process(continue_champion, rom, ids, out, slug, *saved)
            add(checks, version+" Sinnoh Champion can sail immediately on a cold Continue at Snowpoint")
        world = receipt["conversion"]["m5_world"]
        with cartridge(rom, ids, out, "battle-zone", WorldMapGame) as (game, shot, _):
            from gba_m9_verify import patrol_cells
            actors = world["sinnoh_parity"]["actors"]
            game.patrols = patrol_cells(actors)
            trainer, = (a for a in actors if a.get("id") == 2283)
            journey(game, shot, out, maps, world["sinnoh_m94b"], world["regional_maps"]["sinnoh"], checks, trainer)
    measured = receipt["measured"]
    lines = ["# Northeast Sinnoh and Stark Mountain", "", f"- Bundle `{rom.parent.resolve()}`",
             f"- ROM SHA-256 `{receipt['sha256'][rom.name]}`",
             f"- File {rom.stat().st_size:,} bytes, linked ROM {measured['rom_used_bytes']:,} bytes",
             f"- SaveBlock1 headroom {measured['save_block1_headroom_after_hzsv_bytes']:,} bytes",
             "- 40 new maps at 0x5410–0x5437, 1,338 linked maps and 3,827 warp records",
             f"- {terrain['entrances']} entrances, {terrain['directed_pairs']} direct connections between entrances",
             f"- {terrain['max_obj_palettes']}/16 OBJ palettes, dialogue up to {terrain['max_line_px']} px",
             f"- {terrain['wild_maps']} encounter maps, {terrain['trainers']} trainers and {terrain['pickups']} persistent pickups",
             f"- {terrain['warp_records']} new warp records and {terrain['seam_tiles']} directed seam crossings",
             f"- {terrain['flag_collisions']} flag collisions, {terrain['dangling_warps']} dangling new warps, "
             f"{terrain['broken_borders']} broken imported borders",
             f"- Widest popup {max(c[2] for c in terrain['chart_xy_popup_px'].values())} px",
             "", "## Verification", "", *(f"- PASS {check['case']}" for check in checks)]
    details = ["# Verification details", "",
               "The linked audit decodes the map headers, warps, metatiles, scripts, trainer parties, wild tables and flags.",
               "It tests both directions with all obstacles present. Split paths may rejoin through the neighboring map.",
               "The two gatehouses connect overland paths with no open border tiles.",
               "Route 225 preserves the incoming elevation across its bridges. The northern Survival Area house "
               "can be reached from the upper trail on Route 226.",
               f"All {terrain['obstacles']} field obstacles can stay in place during the ascent and descent. "
               "Three Room 1 obstacles were moved out of narrow passages and one western boulder out of a wall.",
               f"The audit checks an escape after each of {terrain['initial_obstacle_actions']} individual first cuts, pushes or smashes.",
               "The donor’s Frontier exit and the Seabreak Path connection are closed. The Victory Road door is at (43, 32).",
               "The map table below gives the outdoor popup width for each shared section. Interiors suppress the popup.", ""]
    if not args.static_only:
        lines.extend(["", "[3× mGBA captures](screenshots.txt) · [Verification details](verification-details.md)"])
        tiles = next(row["tile_ranges"] for row in checks if "tile_ranges" in row)
        trainer = next(row for row in checks if "trainer" in row)
        details += ["The emulator stages party strength, the Rayquaza lead, Repel, badges, field tools and story prerequisites.",
                    "The initial checkpoints are Snowpoint and the eastern Victory Road exit. Controller input drives the ferry, "
                    "walks, Surf, services, quest and battles. Blackout tests invoke CB2_WhiteOut after leaving each Center.",
                    "Each legacy cartridge writes FLASH at the Snowpoint dock. A new process continues it in the new ROM.",
                    "Grandpa gives a hint while Buck is away, then directs the player to Buck. Only Buck confirms the "
                    "stone’s return. Both speakers are checked again while Heatran is awake and after capture.",
                    f"After the loop a separate Route 225 checkpoint challenges trainer {trainer['trainer']}. "
                    f"The party uses levels {trainer['levels']} and sets only Sinnoh victory bit {trainer['slot']}.",
                    "All six frames of both overworld sheets match the live tile data. The occupied ranges "
                    f"include a leading frame and exclude the upper bound. Heatran uses [{tiles['heatran'][0]}, "
                    f"{tiles['heatran'][1]}) and Rayquaza uses [{tiles['rayquaza'][0]}, {tiles['rayquaza'][1]}).", ""]
    details += ["| Map | Chart x | Chart y | Popup px |", "|---|---:|---:|---:|",
                *(f"| {n} | {x} | {y} | {width} |" for n, (x, y, width) in terrain["chart_xy_popup_px"].items())]
    (out/"report.md").write_text("\n".join(lines)+"\n")
    (out/"verification-details.md").write_text("\n".join(details)+"\n")
