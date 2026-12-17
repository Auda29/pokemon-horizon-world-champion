"""Linked-ROM and native controller checks for all five M9.3 Johto legends."""

from collections import defaultdict, deque
import struct

from ds_to_gba.johto_m92_expansion import FIRST_MAP, MAPS, header, map_id
from ds_to_gba.johto_m93_legendaries import ENCOUNTERS, GUIDE_FLAG, GUIDE_POSITION, GUIDE_SCRIPT
from ds_to_gba import johto_m93_legendaries as content
from ds_to_gba.kanto_living_m5 import neighbors
from gba_m9_verify import (
    CAUGHT, RAN, ROM_START, WON, audit_map_ids, encounter, event_flag, expect_level, flag_uses, linked_header_names,
    linked_maps, object_graphics, read, require, save_fixture, setup_career, stage_badges, travel, walk_portal,
)


JOHTO = 0
SUDOWOODO = 199
BURNED_RIVAL = 200
BEASTS_AWAKENED = 201
BURNED_TOWER = "MAP_JOHTO_BURNED_TOWER_B1F"
APPROACHES = ((18, 21), (51, 20), (14, 18))
REENTRY = (
    ("MAP_JOHTO_CIANWOOD_CITY_POKEMON_CENTER_1F", (31, 45)),
    ("MAP_JOHTO_MT_MORTAR_1F", (50, 13)),
    ("MAP_JOHTO_ECRUTEAK_CITY", (17, 10)),
)


def audit_m93(maps, ids, world, baselines, checks, projection):
    from gba_m83_verify import MOVEMENT, before_items
    parity = projection.get("johto_parity")
    from gba_m5_verify import add
    from gba_m56_playtest import _elf_symbols, load_rom_grid, parse_all_elf_map_symbols, read_rom_map_header_meta
    from gba_m84_verify import linked_reach
    from gba_m85_verify import linked_text, palette_count

    current = linked_header_names(maps)
    constants = parse_all_elf_map_symbols(maps.elf)
    suffix = {FIRST_MAP + i: header(name) for i, name in enumerate(MAPS)}
    suffix.update({content.FIRST_MAP+i: header(name) for i,name in enumerate(content.MAPS)})
    if 0x5400 in current:
        from ds_to_gba import sinnoh_m94_expansion as m94
        suffix.update({m94.FIRST_MAP+i: m94.header(n) for i, n in enumerate(m94.MAPS)})
    if 0x5410 in current:
        from ds_to_gba import sinnoh_m94b_battlezone as zone
        suffix.update({zone.FIRST_MAP+i: zone.header(n) for i, n in enumerate(zone.MAPS)})
    for baseline in baselines:
        appended = audit_map_ids(current, linked_header_names(baseline), constants, parse_all_elf_map_symbols(baseline.elf))
        require(appended == suffix, "M9.3 changed the released or M9.2 map IDs")
    require(len(current) == 1229 + len(suffix) and world["map_count"] == 19, "M9.3 linked map count differs")
    add(checks, "Both release map tables and all 27 M9.2 map slots are unchanged", linked_maps=len(current))

    entries = world["encounters"]
    require(set(entries) == {enc.name for enc in ENCOUNTERS}, "Wrong Beast encounter roster")
    guide = world["guide"]
    require((guide["map"], tuple(guide["position"]), guide["object_flag"], guide["script"])
            == (entries["Suicune"]["map"], GUIDE_POSITION, GUIDE_FLAG, GUIDE_SCRIPT), "Eusine's lookout changed")
    flags = {enc.receipt for enc in ENCOUNTERS} | {enc.hide for enc in ENCOUNTERS} | {GUIDE_FLAG}
    require(len(flags) == 7, "The Beast arc has aliased flag slots")
    headers = dict(linked_maps(maps.rom, maps.groups, _elf_symbols(maps.elf)))
    names = {packed: name for name, packed in maps.ids.items() if packed in headers}
    bindings = {}
    palettes = {}
    entrances = 0
    old = baselines[-1]
    for enc in ENCOUNTERS:
        entry = entries[enc.name]
        name, local_id = entry["map"], entry["local_id"]
        require(name == map_id(enc.header.removeprefix("Johto_")), f"{enc.name}: wrong map")
        require((tuple(entry["tier"]), tuple(entry["position"]), entry["object_flag"], entry["permanent_flag"])
                == (enc.tier, enc.position, enc.hide, enc.receipt), f"{enc.name}: wrong encounter receipt")
        objects, warps, coords, signs, borders = maps.rows(name)
        active = objects
        objects = before_items(projection, name, objects, ids)
        signs = [s for s in signs if s[2] != 7]
        previous, old_warps, old_coords, old_signs, old_borders = old.rows(name)
        packed = maps.ids[name]
        grid = load_rom_grid(maps.rom, maps.groups, packed)
        baseline_count = world["before_counts"][name]
        require(baseline_count == len(previous) == local_id - 1, f"{name}: displaced object templates")
        # Check M14.2 bindings before replaying the released prefix and
        # obstacle order. Keep the final cast for reach and palette checks.
        prefix = list(objects[:baseline_count])
        appended = set()
        if parity:
            revisions = {a["local_id"]: a for a in parity["actors"] if a["map"] == name}
            expected = {"MAP_JOHTO_CIANWOOD_CITY": {3, 4, 5}, "MAP_JOHTO_ROUTE37": {1, 4, 5},
                        "MAP_JOHTO_ROUTE42": {2, 6, 7}}
            require(revisions.keys() == expected[name], name+" unexpected Johto projection")
            for lid, a in revisions.items():
                require(objects[lid-1] == (lid, ids[a["graphics_id"]], a["x"], a["y"], a["elevation"],
                        MOVEMENT[a["movement_type"]], a["movement_range_x"] | (a["movement_range_y"] << 4),
                        int(a["trainer_type"] == "TRAINER_TYPE_NORMAL"), int(a["trainer_sight_or_berry_tree_id"]),
                        ids[a["script"]], 0), name+" invalid donor template")
                if lid <= baseline_count:
                    require(not previous[lid-1][-1] and previous[lid-1][7] == int("id" in a),
                            name+" protected actor displaced")
                    prefix[lid-1] = previous[lid-1]
                else:
                    appended.add(lid)
            require(appended == set(range(len(objects)-len(appended)+1, len(objects)+1)), name+" donor order")
        require(grid[:6] == old.grid(old.ids[name]) and warps == old_warps and borders == old_borders
                and coords == old_coords
                and [row[:-1] for row in signs] == [row[:-1] for row in old_signs]
                and [row[:-2] + row[-1:] for row in prefix]
                == [row[:-2] + row[-1:] for row in previous], f"{name}: existing map events changed")
        for warp in warps:
            target = warp[5] * 256 + warp[4]
            require(target in headers and warp[3] < len(maps.rows(names[target])[1]),
                    f"{name}: dangling warp at {warp[:2]}")
        count = baseline_count + (2 if enc.name == "Suicune" else 1)
        released = objects[:len(objects) - len(appended)]
        if len(released) > count:
            expected = {"Raikou": ("EventScript_CutTree", 1), "Suicune": ("EventScript_RockSmash", 6)}
            require(enc.name in expected, name+" unexpected appended actors")
            action, number = expected[enc.name]
            require(len(released) == count + number and all(o[-2:] == (ids[action], 16+i)
                    for i, o in enumerate(released[count:])), name+" incorrect field obstacles")
        require(len(objects[:count]) == count, f"{name}: wrong actor count")
        row = objects[local_id - 1]
        require(row[:4] == (local_id, object_graphics(enc, ids), *enc.position)
                and row[-2:] == (ids[enc.script], enc.hide), f"{enc.name}: wrong linked object")
        bindings[enc.hide] = [(packed, local_id)]
        scripts, = read(maps.rom, "<I", headers[packed] + 8)
        transition = ids[enc.header + "_M93Transition"]
        require(read(maps.rom, "<BI", scripts) == (3, transition)
                and read(maps.rom, "<BI", transition) == (ids["SCR_OP_CALL"], ids[enc.script + "_OnEntry"]),
                f"{enc.name}: missing map entry reset")
        require(read(maps.rom, "<BI", scripts + 5) == (1, ids[enc.header + "_M93Load"])
                and read(maps.rom, "<BI", ids[enc.header + "_M93Load"]) ==
                (ids["SCR_OP_CALL"], ids[enc.script + "_OnEntry"]),
                f"{enc.name}: missing pre-spawn cold Continue visibility reset")
        if enc.name == "Suicune":
            lid = guide["local_id"]
            require(guide["graphics_id"] == "OBJ_EVENT_GFX_HORIZON_EUSINE", "Cianwood Eusine lost his field sprite")
            require(lid == local_id + 1 and objects[lid - 1][:4] ==
                    (lid, ids[guide["graphics_id"]], *GUIDE_POSITION)
                    and objects[lid - 1][-2:] == (ids[GUIDE_SCRIPT], GUIDE_FLAG)
                    and read(maps.rom, "<BI", transition + 5) == (ids["SCR_OP_CALL"], ids[GUIDE_SCRIPT + "_OnEntry"]),
                    "Suicune's witness has the wrong graphics, script, or visibility hook")
            bindings[GUIDE_FLAG] = [(packed, lid)]

        code = maps.rom[ids[enc.script] - ROM_START:ids[enc.script + "_End"] - ROM_START]
        species = ids["SPECIES_" + enc.species]
        for variable, value in ((0x8004, BEASTS_AWAKENED), (0x8004, species), *zip(range(0x8005, 0x8008), enc.tier)):
            require(struct.pack("<BHH", ids["SCR_OP_SETVAR"], variable, value) in code,
                    f"{enc.name}: missing story or Model B encounter parameter")
        for label in ("HorizonM2b_GetStoryFlag", "HorizonM5_PrepareLegendaryBattle"):
            require(struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_" + label]) in code,
                    f"{enc.name}: missing {label}")
        require(struct.pack("<BHH", ids["SCR_OP_PLAYMONCRY"], species, 2) in code
                and struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_BattleSetup_StartLegendaryBattle"]) in code
                and read(maps.rom, "<BH", ids[enc.script + "_Caught"]) == (ids["SCR_OP_SETFLAG"], enc.receipt),
                f"{enc.name}: missing cry, native battle or catch receipt")

        reach, occupied = linked_reach(maps.rom, maps.groups, packed, grid, objects[:count], baseline_count, set())
        reachable, loss = reach.compare(occupied)
        require(loss is None and all(neighbors(point) & reachable for point in occupied),
                f"{name}: new actors obstruct a directed entrance or cannot be approached: {loss}")
        entrances += len(reach.entrances)
        palettes[name] = palette_count(maps.rom, ids, active)
        require(palettes[name] == world["obj_palettes"][name] <= 14, f"{name}: palette limit exceeded")
        section = read_rom_map_header_meta(maps.rom, maps.groups, packed)["mapsec"]
        require(section == read_rom_map_header_meta(old.rom, old.groups, old.ids[name])["mapsec"],
                f"{name}: released Johto chart binding changed")

    require(flag_uses(maps.rom, headers, flags) == bindings, "A Beast flag collides across the linked ROM")
    for baseline in baselines:
        old_headers = dict(linked_maps(baseline.rom, baseline.groups, _elf_symbols(baseline.elf)))
        require(not flag_uses(baseline.rom, old_headers, flags), "A Beast flag collides with a release flag")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    text = [row for label in world["text_labels"] for row in linked_text(maps.rom, ids, label)]
    require(text and all(text), "A Beast script has empty dialogue")
    width = max(sum(widths[glyph] for glyph in row) for row in text)
    require(width == world["max_line_px"] <= 208, "Beast dialogue exceeds the native text box")
    add(checks, "Linked Beast actors, scripts, reachability, Johto chart bindings, and flags pass",
        encounters=len(entries), entrances=entrances, flag_collisions=0, dangling_warps=0,
        palettes=palettes, max_line_px=width)
    audit_dungeons(maps, ids, world, baselines, checks, projection)


def audit_dungeons(maps, ids, world, baselines, checks, projection):
    from gba_m83_verify import before_items
    from gba_m5_verify import add, linked_world_totals
    from gba_m56_playtest import _elf_symbols, read_rom_map_header_meta, validate_linked_map_popups
    from gba_m85_verify import object_cells, palette_count
    from gba_m92_verify import directed_map
    from ds_to_gba.johto_living_m5 import grid_tile

    expected = {map_id(n): content.FIRST_MAP+i for i,n in enumerate(content.MAPS)}
    require(world["maps"] == expected and all(maps.ids[n] == value for n,value in expected.items()),
            "M9.3 must occupy the exact 19 slots 0x4E33..0x4E45")
    require(world["warp_count"] == 84, "M9.3 must add exactly 84 warp records")
    headers = dict(linked_maps(maps.rom, maps.groups, _elf_symbols(maps.elf)))
    names = {packed: n for n,packed in maps.ids.items() if packed in headers}
    flags = set(world["flag_ids"])
    require(len(flags) == 9, "M9.3 dungeon flags alias")
    bindings = defaultdict(list)
    if "johto_items" in projection:
        originals = {r["flag_id"]: r for r in world["pickups"]}
        active = {r["flag_id"]: r for r in projection["johto_items"]["visible"]}
        require(originals.keys() == {0x886, 0x887, 0x8E3} and originals.keys() <= active.keys()
                and originals[0x8E3]["item"] == "RARE_CANDY" and active[0x8E3]["item"] == "ITEM_FULL_RESTORE",
                "Whirl Islands flag 0x8E3 or Tin Tower pickup migration changed")
        add(checks, "Three M9.3 owners preserved including Whirl Islands Full Restore at 0x8E3")
    for obj in world["objects"]:
        name = obj["map"]
        row = before_items(projection, name, maps.rows(name)[0], ids)[obj["local_id"]-1]
        require(row[2:4] == tuple(obj["position"]) and row[-2] == ids[obj["script"]], "M9.3 actor receipt changed")
        require(row[-2] and maps.rom[row[-2]-ROM_START] != ids["SCR_OP_END"], "M9.3 placeholder script")
        if obj["script"] == "EventScript_Whirlpool" and row[-1]:
            require(row[-1] == obj["local_id"] + 13, "Wrong Whirlpool temporary flag")
        elif row[-1]:
            require(row[-1] in flags, "M9.3 object uses an undeclared persistent flag")
            bindings[row[-1]].append((maps.ids[obj["map"]], obj["local_id"]))
    require(flag_uses(maps.rom, headers, flags) == dict(bindings), "M9.3 flag collision across linked maps")
    for old in baselines:
        require(not flag_uses(old.rom, dict(linked_maps(old.rom, old.groups, _elf_symbols(old.elf))), flags),
                "M9.3 flag collides with a release")
    popups, _ = validate_linked_map_popups(maps.rom, maps.elf)
    sections, matrices, entrances, pairs = {}, {}, 0, 0
    all_names = tuple(expected) + tuple(world["touched"])
    graph = defaultdict(set)
    for name in all_names:
        objects, warps, *_ = maps.rows(name)
        grid = maps.grid(maps.ids[name])
        require(warps, f"{name}: no exits")
        require(palette_count(maps.rom, ids, objects) == world["obj_palettes"][name] <= 14, f"{name}: OBJ palette overflow")
        footprints = {row[0]: object_cells(row) for row in objects}
        clearable = {row[0] for row in objects if row[-1]}
        matrix = matrices[name] = directed_map(grid, warps, footprints, clearable)
        ladders = {
            map_id("WhirlIslands_B2F"): ((60, 16, 0x304),),
            map_id("WhirlIslands_B3F"): ((9, 16, 0x2B4),),
            map_id("WhirlIslands_Descent"): ((30, 12, 0x304), (57, 92, 0x2B4)),
        }
        if name in ladders:
            # Compare every source with the old walkable rungs, both with
            # and without field actions, keeping all other cells identical.
            cells = list(grid[2])
            for x, y, tile in ladders[name]:
                i = y * grid[0] + x
                require(cells[i] == tile | 0x400, f"{name}: exposed ladder at {x, y}")
                cells[i] = tile
            prior = directed_map((*grid[:2], cells, *grid[3:]), warps, footprints, clearable)
            ports = {w[:2] for w in warps}
            for key, reached in prior.items():
                require(reached & ports <= matrix[key], f"{name}: ladder blocks a route from {key}")
        for i, warp in enumerate(warps):
            cell = grid_tile(grid, warp[:2])
            require(cell and (not cell[0] & 0xC00 or cell[1] in (0x60, 0x69)), f"{name}:{i} is a blocked warp")
            target = names.get(warp[5]*256 + warp[4])
            require(target is not None, f"{name}:{i} has a dangling map")
            target_warps = maps.rows(target)[1]
            require(warp[3] < len(target_warps), f"{name}:{i} has a dangling slot")
            back = target_warps[warp[3]]
            require(back[5]*256+back[4] == maps.ids[name], f"{name}:{i} lacks a return")
            landing = back[:2]
            target_grid = maps.grid(maps.ids[target])
            if grid_tile(target_grid, landing)[1] in (0x60,0x69):
                landing = landing[0], landing[1]+1
            require(not grid_tile(target_grid,landing)[0]&0xC00, f"{name}:{i} lands in a wall")
            require(all(landing not in object_cells(row) for row in maps.rows(target)[0]), f"{name}:{i} lands on an actor")
            graph[name, i].add((target, warp[3]))
            for j, other in enumerate(warps):
                if other[:2] in matrix[True,i]:
                    graph[name,i].add((name,j)); pairs += 1
            entrances += 1
        if name in expected:
            section = read_rom_map_header_meta(maps.rom,maps.groups,maps.ids[name])["mapsec"]
            x,y,w,h = read(maps.rom,"<4B",ids["gRegionMapEntries"]+section*8)
            require(0<x<28 and 0<y<15 and (w,h)==(1,1) and popups[name][1]<=80, f"{name}: invalid Johto chart or popup")
            sections[name] = dict(section=section, cell=[x,y], popup_px=popups[name][1])
            reached = set().union(*(matrix[True,i] for i in range(len(warps))))
            for row in objects:
                require(neighbors(row[2:4]) & reached, f"{name}: unreachable actor {row[0]}")
    # Every entrance, including each disjoint island and tower-pad wing, must
    # retain a directed escape through its complete dungeon, not merely a union.
    exits = set(world["touched"])
    for node in graph:
        if node[0] not in expected:
            continue
        queue, seen = deque([node]), {node}
        while queue:
            current = queue.popleft()
            if current[0] in exits:
                break
            for other in graph[current] - seen:
                seen.add(other); queue.append(other)
        else:
            raise ValueError(f"{node}: entrance has no directed outdoor escape")
    for suffix, point in content.MAP_SECTION_POINTS.items():
        require(read(maps.rom,"<4B",ids["gRegionMapEntries"]+ids["MAPSEC_JOHTO_"+suffix]*8) == (*point,1,1), "Wrong M9.3 chart pin")
    for enc in content.BOX_ENCOUNTERS:
        entry = world["box_encounters"][enc.name]
        require(tuple(entry["tier"]) == enc.tier and tuple(entry["position"]) == enc.position, "Wrong box Model B tier or perch")
        row = maps.rows(entry["map"])[0][entry["local_id"]-1]
        require(row[1] == object_graphics(enc,ids) and row[-1] == enc.hide, "Wrong box object graphics or visibility")
        code = maps.rom[ids[enc.script]-ROM_START:ids[enc.script+"_End"]-ROM_START]
        for variable,value in ((0x8004, 210), (0x8004,ids["SPECIES_"+enc.species]),
                               *zip(range(0x8005,0x8008),enc.tier)):
            require(struct.pack("<BHH",ids["SCR_OP_SETVAR"],variable,value) in code, f"{enc.name}: missing Model B parameter")
        require(struct.pack("<BHH",ids["SCR_OP_PLAYMONCRY"],ids["SPECIES_"+enc.species],2) in code
                and read(maps.rom,"<BH",ids[enc.script+"_Caught"]) == (ids["SCR_OP_SETFLAG"],enc.receipt), "Box cry or catch receipt missing")
    wild = {}
    for i in range(1500):
        group,number,*areas = read(maps.rom,"<BB2x20I",ids["gWildMonHeaders"]+84*i)
        if group==number==255: break
        wild[group*256+number]=areas
    for name in world["wild_maps"]:
        areas=wild.get(maps.ids[name])
        require(areas and all(areas[t*5] for t in range(4)),f"{name}: missing land encounters")
        if "WHIRL" in name:
            wet = name != "MAP_JOHTO_WHIRL_ISLANDS_B2F"
            require(all(bool(areas[t*5+1]) == wet for t in range(4)), f"{name}: wrong Surf eligibility")
            require(all(bool(areas[t*5+3]) == wet for t in range(4)), f"{name}: wrong rod eligibility")
        for j,p in enumerate(areas):
            if not p: continue
            rate,mons=read(maps.rom,"<B3xI",p)
            require(rate and all(1<=lo<=hi<=100 and 1<=species<=493 for lo,hi,species in
                    (read(maps.rom,"<BBH",mons+4*k) for k in range({0: 12, 3: 10}.get(j%5, 5)))),f"{name}: non Gen 1–4 wild table")
    audit_whirlpool_paths(maps, world, checks)
    add(checks,"All 19 appended M9.3 maps pass directed entrances, warps, scripts, wild encounters, flags and chart audits",
        maps=19, entrances=entrances, directed_pairs=pairs, flag_collisions=0, dangling_warps=0,
        pickups=len(world["pickups"]), wild_maps=len(world["wild_maps"]), sections=sections)


def audit_whirlpool_paths(maps, world, checks):
    from types import SimpleNamespace
    from ds_to_gba.johto_living_m5 import grid_tile
    from gba_m92_verify import DungeonGraph
    from gba_m5_verify import add

    name = map_id("Route41")
    grid = maps.grid(maps.ids[name])
    objects, warps, *_ = maps.rows(name)
    terrain = SimpleNamespace(tiles={(x, y): grid_tile(grid, (x, y))
                                    for y in range(grid[1]) for x in range(grid[0])},
                              warp_points={w[:2] for w in warps})
    pools = {tuple(o["position"]) for o in world["whirlpools"]}
    require(pools == set(content.WHIRLPOOLS), "Wrong Whirlpool barrier locations")
    # Ignore all other actors: no trainer or item may accidentally provide the gate.
    start = (37, 13)
    blocked = DungeonGraph(terrain, pools, True).reached(start)
    require(not blocked.intersection(content.WHIRL_ENTRANCES), "Surf alone bypasses a Whirlpool")
    for cave, pool in zip(content.WHIRL_ENTRANCES, content.WHIRLPOOLS):
        require(neighbors(pool) & blocked, f"{pool}: cannot approach Whirlpool from Route 40")
        opened = DungeonGraph(terrain, pools - {pool}, True)
        require(cave in opened.reached(start) and start in opened.reached(cave),
                f"{cave}: clearing its Whirlpool does not permit entry and safe return")
    add(checks, "All four linked Route 41 barriers block Surf alone and individually open a safe cave return",
        start=start, caves=content.WHIRL_ENTRANCES)


def set_story_flag(game, bit):
    ids = game.symbols
    game.run_fixture(struct.pack("<BHHBH", ids["SCR_OP_SETVAR"], 0x8004, bit,
                                 ids["SCR_OP_SPECIAL"], ids["SPECIAL_HorizonM2b_SetStoryFlag"]))


def reenter(game, maps, index, name, *, already_cut=False):
    target, exit_point = REENTRY[index]
    slot = next(row[3] for row in maps.rows(name)[1] if row[:2] == exit_point)
    return_point = maps.rows(target)[1][slot][:2]
    # Raikou's grove is south of the restored Route 42 tree. Keep the
    # low-tier battle fixture intact until it ends, then take the real Cut
    # path on both sides of the map transition.
    tree = next((o for o in maps.rows(name)[0] if o[-2] == game.symbols["EventScript_CutTree"]
                 and o[2:4] == (46, 17)), None)

    def cut():
        travel(game, maps, adjacent=tree[2:4])
        require(game.object_tile(tree[0]) == tree[2:4] and not event_flag(game, tree[-1]),
                "Route 42 tree missing before Cut")
        game.gba.press(1)
        game.yes("Route 42 Cut", advance=True)
        game.settle("Route 42 tree removal", 2400)
        require(game.object_tile(tree[0]) is None and event_flag(game, tree[-1]), "Route 42 tree did not clear")

    if tree:
        from gba_m56_playtest import _set_hzsv_field_actions
        if not game.badges()[JOHTO] & 2:
            game.grant_campaign_badges(JOHTO, 2)
        _set_hzsv_field_actions(game, int.from_bytes(game.record()[404:406], "little") | 1)
        if already_cut:
            require(game.object_tile(tree[0]) is None and event_flag(game, tree[-1]),
                    "Route 42 tree returned after battle without a map change")
        else:
            cut()
    walk_portal(game, maps, name, target, point=exit_point)
    walk_portal(game, maps, target, name, point=return_point)
    if tree:
        cut()


def write_awakened_checkpoint(rom, ids, out, slug, name, point):
    from gba_m5_verify import WorldGame
    from gba_m86_verify import cartridge

    with cartridge(rom, ids, out, slug + "-writer", WorldGame) as (game, _, private):
        setup_career(game)
        set_story_flag(game, BURNED_RIVAL)
        set_story_flag(game, BEASTS_AWAKENED)
        game.repel_warp(name, *point)
        require(game.map_is(name) and game.tile() == point, f"{slug}: save fixture moved")
        return save_fixture(game, private, out, slug)


def verify_beast_continue(rom, ids, out, slug, entry, flash, snapshot, party, *, caught, awakened, guide=None):
    from gba_m3_verify import DOWN
    from gba_m5_verify import WorldGame
    from gba_m56_playtest import _read_flag
    from gba_m86_verify import cartridge
    from gba_m8_verify import no_fade, picture
    from gba_save_restart_test import Game, HZSV_BYTES, HZSV_OFFSET

    with cartridge(rom, ids, out, slug, WorldGame, flash=flash) as (game, shot, _):
        # Observe every emulator frame, including the first object-spawn frame
        # behind the fade, so a later script cannot conceal an early leak.
        run_frame = game.gba.run_frame
        def observe_frame(core):
            run_frame(core)
            block1, block2 = game.read("gSaveBlock1Ptr"), game.read("gSaveBlock2Ptr")
            if (not awakened and 0x02000000 <= block1 <= 0x02040000 - HZSV_OFFSET - HZSV_BYTES
                    and 0x02000000 <= block2 <= 0x02040000 - 8
                    and game.map_is(entry["map"])):
                require(game.object_tile(entry["local_id"]) is None,
                        f"{slug}: unawakened Beast spawned during cold Continue")
                if guide:
                    require(game.object_tile(guide["local_id"]) is None,
                            f"{slug}: Eusine spawned during cold Continue")
        game.gba.run_frame = observe_frame
        resumed = Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), slug, 1200)
        require(resumed == snapshot and game.gba.read(ids["gParties"], 600) == party,
                f"{slug}: cold Continue changed the save snapshot or party")
        require(game.map_is(entry["map"]) and game.flag(JOHTO, BEASTS_AWAKENED) == awakened
                and _read_flag(game, entry["permanent_flag"]) == caught
                and game.object_tile(entry["local_id"]) is None,
                f"{slug}: the Beast or awakening state changed on Continue")
        require(_read_flag(game, entry["object_flag"]) == (not awakened or caught),
                f"{slug}: wrong Beast hide flag before moving")
        if guide:
            require(_read_flag(game, GUIDE_FLAG) == (not awakened)
                    and (game.object_tile(guide["local_id"]) is not None) == awakened,
                    f"{slug}: wrong Eusine visibility on first field frame")
        picture(shot, out, slug)
        if not caught:
            x, y = entry["position"]
            require(game.tile() == (x, y), f"{slug}: the new object displaced the legacy player")
            game.single_step([], slug, DOWN, entry["map"], (x, y + 1), 3)
            if awakened:
                game.visible_actor(entry["local_id"], (x, y))
            else:
                game.gba.step(60)
                require(game.object_tile(entry["local_id"]) is None and _read_flag(game, entry["object_flag"]),
                        f"{slug}: unawakened Beast spawned after leaving the perch")
            if guide:
                require((game.object_tile(guide["local_id"]) is not None) == awakened,
                        f"{slug}: wrong Eusine visibility after leaving the perch")
            picture(shot, out, slug + "-perch-cleared")


def play_m93(rom, ids, maps, world, legacy_roms, out, checks):
    from gba_m4_kanto_verify import fresh_process, symbols
    from gba_m5_verify import WorldGame, add
    from gba_m56_playtest import _read_flag
    from gba_m86_verify import cartridge, linked_ids
    from gba_m8_verify import capture_pages, picture
    from gba_m9_verify import write_johto_checkpoint

    entries = world["encounters"]
    guide = world["guide"]
    jobs = []
    with cartridge(rom, ids, out, "m93-live", WorldGame) as (game, shot, private):
        setup_career(game)
        stage_badges(game)
        for enc, point in zip(ENCOUNTERS, APPROACHES):
            entry = entries[enc.name]
            game.repel_warp(entry["map"], *point)
            require(not game.flag(JOHTO, BEASTS_AWAKENED) and _read_flag(game, enc.hide)
                    and game.object_tile(entry["local_id"]) is None, f"{enc.name} appeared before awakening")
            if enc.name == "Suicune":
                require(_read_flag(game, GUIDE_FLAG) and game.object_tile(guide["local_id"]) is None,
                        "Eusine appeared at the overlook before awakening")
            picture(shot, out, enc.name.lower() + "-before-awakening")

        # Stage the previous route and rival prerequisites, then awaken the Beasts through Eusine.
        set_story_flag(game, SUDOWOODO)
        set_story_flag(game, BURNED_RIVAL)
        game.repel_warp(BURNED_TOWER, 16, 16)
        travel(game, maps, adjacent=(16, 15))
        capture_pages(game, shot, out, "burned-tower-tracking", "HorizonM93_TrackingText", key=1)
        game.settle("Burned Tower awakening and directions", 2400)
        require(game.flag(JOHTO, BEASTS_AWAKENED) and all(game.object_tile(lid) is None for lid in (1, 2, 3)),
                "Burned Tower awakening did not retire the original event objects")
        add(checks, "Native Burned Tower awakening unlocks all three previously hidden encounters")

        for index, (enc, point) in enumerate(zip(ENCOUNTERS, APPROACHES)):
            entry = entries[enc.name]
            name, slug = entry["map"], enc.name.lower()
            stage_badges(game)
            game.repel_warp(name, *point)
            if enc.name == "Suicune":
                travel(game, maps, adjacent=GUIDE_POSITION)
                game.visible_actor(guide["local_id"], GUIDE_POSITION)
                capture_pages(game, shot, out, "eusine-invitation", GUIDE_SCRIPT + "_BeforeText", key=1)
                game.settle("Eusine invitation and tracking hints", 2400)
            travel(game, maps, adjacent=enc.position)
            low, high = expect_level(enc.tier, 17), expect_level(enc.tier, 78)
            encounter(game, shot, out, enc, entry, slug + "-low-ko", low, finish=WON)
            reenter(game, maps, index, name)
            travel(game, maps, adjacent=enc.position)
            stage_badges(game, high=True)
            encounter(game, shot, out, enc, entry, slug + "-high-flee", high, finish=RAN, capture=False)
            reenter(game, maps, index, name, already_cut=True)
            travel(game, maps, adjacent=enc.position)
            encounter(game, shot, out, enc, entry, slug + "-high-catch", high, finish=CAUGHT)
            reenter(game, maps, index, name, already_cut=True)
            travel(game, maps, adjacent=enc.position)
            require(_read_flag(game, enc.receipt) and game.object_tile(entry["local_id"]) is None,
                    f"{enc.name} reappeared after capture")
            if enc.name == "Suicune":
                travel(game, maps, adjacent=GUIDE_POSITION)
                capture_pages(game, shot, out, "eusine-after-catch", GUIDE_SCRIPT + "_AfterText", key=1)
                game.settle("Eusine after Suicune's catch", 2400)
            cold_slug = slug + "-caught-cold-continue"
            jobs.append((cold_slug, entry, *save_fixture(game, private, out, cold_slug)))
            add(checks, f"{enc.name} uses Model B, returns after KO and flee, and stays retired after catching",
                levels=[low, high], native_reentries=3)

    for slug, *job in jobs:
        fresh_process(verify_beast_continue, rom, ids, out, slug, *job, caught=True, awakened=True)
        add(checks, f"{slug} preserved the catch receipt and party")

    for version, previous in zip(("v1.0.0", "v1.1.0"), legacy_roms, strict=True):
        old_ids = symbols(previous) | linked_ids(previous.with_suffix(".elf").read_bytes())
        for enc in ENCOUNTERS:
            entry = entries[enc.name]
            for awakened in (False, True):
                slug = f"{version}-{enc.name.lower()}-{'awakened' if awakened else 'unawakened'}-cold-continue"
                writer = write_awakened_checkpoint if awakened else write_johto_checkpoint
                checkpoint = fresh_process(writer, previous, old_ids, out, slug, entry["map"], enc.position)
                fresh_process(verify_beast_continue, rom, ids, out, slug, entry, *checkpoint,
                              caught=False, awakened=awakened, guide=guide if enc.name == "Suicune" else None)
                add(checks, f"{slug} preserves the perch and party and checks visibility before and after stepping off",
                    position=enc.position, awakened=awakened)
    play_dungeons(rom, ids, maps, world, legacy_roms, out, checks)


def journey(game, maps, destination, *, point=None, visit=None):
    """Plan through each native entrance component, including same-floor pads."""
    from gba_m92_verify import game_graph
    from ds_to_gba.johto_living_m5 import grid_tile
    names={map_id(n) for n in (*content.MAPS,*content.TOUCHED)}
    lookup={maps.ids[n]:n for n in names}
    source=lookup[game.map_id]
    queue=deque([((source,game.tile()),[])])
    seen={(source,game.tile())}
    graphs={}
    while queue:
        (name,position),route=queue.popleft()
        if name not in graphs:
            graphs[name]=game_graph(game,maps,name)
        graph,warps=graphs[name]
        reached=graph.reached(position)
        if name==destination and (point is None or point in reached):
            for current,index,target in route:
                walk_portal(game,maps,current,target,point=maps.rows(current)[1][index][:2],surf=True)
                if visit:
                    visit(target)
            if point is not None:
                travel(game,maps,goal=point,surf=True)
            return
        for i,row in enumerate(warps):
            target=lookup.get(row[5]*256+row[4])
            if target and row[:2] in reached:
                arrival=maps.rows(target)[1][row[3]][:2]
                if grid_tile(maps.grid(maps.ids[target]),arrival)[1] in (0x60,0x69):
                    arrival=arrival[0],arrival[1]+1
                node=(target,arrival)
                if node not in seen:
                    seen.add(node);queue.append((node,route+[(name,i,target)]))
    raise ValueError(f"No directed M9.3 controller route {source} {game.tile()} -> {destination} {point}")


def speak_wings(game, shot, maps, world, out, slug, *, unlocked):
    from gba_m56_playtest import _read_flag
    from gba_m8_verify import capture_pages
    sage=world["sage"]
    travel(game,maps,adjacent=tuple(sage["position"]),surf=True)
    label="HorizonM93_WingsAward" if unlocked else "HorizonM93_WingsLocked"
    capture_pages(game,shot,out,slug,label,key=1)
    game.settle(slug,2400)
    require(_read_flag(game,content.WINGS["Rainbow"]) == unlocked
            and _read_flag(game,content.WINGS["Silver"]) == (unlocked and game.flag(JOHTO,212)),
            "Sage awarded the wrong Wings state")


def gate_trial(game, shot, maps, out, name, point, wing):
    from gba_m8_verify import capture_pages
    from gba_m9_verify import DIRECTIONS
    if wing == "Rainbow" and "HorizonM122_Monk" in game.symbols:
        # The monk stops the approach one step before the stairs.
        travel(game, maps, goal=(10, 5), surf=True)
        point = (9, 5)
    else:
        travel(game,maps,adjacent=point,surf=True)
    before=game.tile()
    delta=point[0]-before[0],point[1]-before[1]
    capture_pages(game,shot,out,wing.lower()+"-wing-gate-locked","HorizonM93_"+wing+"LockedText",key=DIRECTIONS[delta][1])
    game.settle(wing+" gate refusal",1800)
    require(game.map_is(name) and game.tile()==before,wing+" gate admitted a missing Wing")


def write_wing_checkpoint(rom, ids, out, slug):
    from gba_m5_verify import WorldGame
    from gba_m86_verify import cartridge
    with cartridge(rom,ids,out,slug+"-writer",WorldGame) as (game,_,private):
        setup_career(game)
        set_story_flag(game,210)
        game.repel_warp(map_id("EcruteakCity"),39,23)
        return save_fixture(game,private,out,slug)


def continue_wings(rom, ids, out, slug, maps, world, flash, snapshot, party):
    from gba_m5_verify import WorldGame
    from gba_m86_verify import cartridge
    from gba_save_restart_test import Game
    from gba_m8_verify import no_fade
    with cartridge(rom,ids,out,slug,WorldGame,flash=flash) as (game,shot,_):
        resumed=Game.continue_game(game)
        game.wait(lambda:game.field_control() and no_fade(game),slug,1200)
        require(resumed==snapshot and game.gba.read(ids["gParties"],600)==party and game.flag(JOHTO,210),
                slug+": cold Continue changed the Radio Tower save")
        journey(game,maps,world["sage"]["map"])
        speak_wings(game,shot,maps,world,out,slug+"-wing-recovery",unlocked=True)


def continue_box(rom, ids, out, slug, entry, flash, snapshot, party):
    from gba_m5_verify import WorldGame
    from gba_m56_playtest import _read_flag
    from gba_m86_verify import cartridge
    from gba_save_restart_test import Game
    from gba_m8_verify import no_fade, picture
    with cartridge(rom,ids,out,slug,WorldGame,flash=flash) as (game,shot,_):
        resumed=Game.continue_game(game)
        game.wait(lambda:game.field_control() and no_fade(game),slug,1200)
        require(resumed==snapshot and game.gba.read(ids["gParties"],600)==party
                and game.map_is(entry["map"]) and _read_flag(game,entry["permanent_flag"])
                and game.object_tile(entry["local_id"]) is None,slug+": cold Continue lost a box catch")
        picture(shot,out,slug)


def play_dungeons(rom, ids, maps, world, legacy_roms, out, checks):
    from gba_m4_kanto_verify import fresh_process, symbols
    from gba_m5_verify import WorldMapGame, add, pokenav_header_parts, verify_regional_art
    from gba_m56_playtest import _read_flag, _set_hzsv_badges, _set_hzsv_field_actions, read_rom_map_header_meta
    from gba_m86_verify import cartridge, linked_ids
    from gba_m8_verify import no_fade, picture
    import json

    ids=dict(ids)
    for callback in ("GetRegionMapCallback","GetMenuHandlerCallback"):
        ids[callback]&=~1
    box_jobs=[]
    with cartridge(rom,ids,out,"m93-dungeons",WorldMapGame) as (game,shot,private):
        setup_career(game);stage_badges(game,high=True)
        _set_hzsv_badges(game,(255,)*4);_set_hzsv_field_actions(game,(1<<11)-1)
        game.run_fixture(struct.pack("<BH",ids["SCR_OP_SETFLAG"],0x862))
        game.repel_warp("MAP_JOHTO_NEW_BARK_TOWN",20,12)
        game.open_pokenav_map()
        johto_header=tuple(p.tobytes() for p in pokenav_header_parts(shot()))
        game.close_pokenav_map()
        from gba_m9_verify import patrol_cells
        projection = json.loads(rom.with_name("receipt.json").read_text())["conversion"]["m5_world"]
        regional = projection["regional_maps"]["johto"]
        game.patrols = patrol_cells(projection.get("johto_parity", {}).get("actors", []))
        visited=set()
        def visit(name):
            if name in visited or name not in world["maps"]:
                return
            visited.add(name)
            game.wait(lambda:game.field_control() and no_fade(game),name+" field capture",1200)
            picture(shot,out,"m93-"+name.removeprefix("MAP_JOHTO_").lower().replace("_","-"))
            game.open_pokenav_map()
            section=read_rom_map_header_meta(maps.rom,maps.groups,maps.ids[name])["mapsec"]
            expected=read(maps.rom,"<2B",ids["gRegionMapEntries"]+section*8)
            require(game.regional_cursor_cell()==expected!=(0,0)
                    and not game.gba.read(game.read("sRegionMap")+0x78,1)[0]
                    and tuple(p.tobytes() for p in pokenav_header_parts(shot()))==johto_header,
                    name+": PokéNav must open JOHTO MAP FULL VIEW")
            verify_regional_art(game,"johto",regional,[],"M9.3 PokéNav")
            if name in (map_id("BellchimeTrail"),map_id("TinTower_1F"),map_id("WhirlIslands_1F")):
                picture(shot,out,"m93-pokenav-"+name.removeprefix("MAP_JOHTO_").lower().replace("_","-"))
            game.close_pokenav_map()
        def go(n,point=None):
            journey(game,maps,map_id(n),point=point,visit=visit)
            visit(map_id(n))
        game.repel_warp(map_id("EcruteakCity"),39,23)
        go("EcruteakCity_SageOffice2")
        speak_wings(game,shot,maps,world,out,"sage-before-radio-tower",unlocked=False)
        go("BellchimeTrail");go("TinTower_1F")
        gate_trial(game,shot,maps,out,map_id("TinTower_1F"),(9,4),"Rainbow")
        go("EcruteakCity_SageOffice2")
        set_story_flag(game,210)
        speak_wings(game,shot,maps,world,out,"sage-wing-recognition",unlocked=True)
        for n in ("BellchimeTrail",*(f"TinTower_{i}F" for i in range(1,10)),"TinTower_RoofDay"):
            go(n)
        add(checks,"Native Ecruteak doorway, Sage recognition, Rainbow Wing refusal and every Tin Tower floor reach the roof")

        def box_trials(enc):
            entry=world["box_encounters"][enc.name]
            for slug,high,outcome in (("low-ko",False,WON),("high-flee",True,RAN),("high-catch",True,CAUGHT)):
                travel(game,maps,adjacent=enc.position,surf=True)
                stage_badges(game,high=high)
                encounter(game,shot,out,enc,entry,enc.name.lower()+"-"+slug,expect_level(enc.tier, 78 if high else 17),finish=outcome)
                # Native exits and returns, without overwriting map state.
                warp=maps.rows(entry["map"])[1][0]
                target=next(n for n,v in maps.ids.items() if v==warp[5]*256+warp[4])
                back=maps.rows(target)[1][warp[3]][:2]
                walk_portal(game,maps,entry["map"],target,point=warp[:2],surf=True)
                walk_portal(game,maps,target,entry["map"],point=back,surf=True)
                # Large chambers spawn off-screen templates only as the camera
                # approaches. Inspect Lugia at its perch, not at the doorway.
                travel(game,maps,adjacent=enc.position,surf=True)
                require(_read_flag(game,enc.receipt)==(outcome==CAUGHT)
                        and (game.object_tile(entry["local_id"]) is None)==(outcome==CAUGHT),enc.name+": wrong re-entry visibility")
            add(checks,f"{enc.name} native Model B levels {enc.tier[0]} and {expect_level(enc.tier, 78)}, KO/flee return and permanent catch",native_reentries=3)
            slug=enc.name.lower()+"-caught-cold-continue"
            box_jobs.append((slug,entry,*save_fixture(game,private,out,slug)))
        box_trials(content.BOX_ENCOUNTERS[0])
        stage_badges(game,high=True)
        # All four physical Route 41 cave doors and their individual returns.
        _set_hzsv_field_actions(game,1<<2)  # D022 Surf only; Whirlpool unacquired.
        game.repel_warp(map_id("Route41"),37,13)
        from gba_m84_verify import clear_ordinary
        clear_ordinary(game, opponents=range(3096, 3110))
        from gba_m92_verify import game_graph
        blocked, _ = game_graph(game, maps, map_id("Route41"))
        reached = blocked.reached((37, 13))
        require(not reached.intersection(content.WHIRL_ENTRANCES),
                "Surf alone bypasses a Route 41 Whirlpool")
        travel(game,maps,adjacent=content.WHIRLPOOLS[0],surf=True)
        game.gba.press(1);game.settle("Surf-only Whirlpool refusal",2400)
        game.visible_actor(world["whirlpools"][0]["local_id"],content.WHIRLPOOLS[0])
        picture(shot,out,"route41-surf-only-whirlpool-refusal")
        add(checks, "Surf alone has no path from Route 40 (37,13) to any of the four Whirl Islands entrances")
        _set_hzsv_field_actions(game,(1<<11)-1)
        for index,(cave,pool) in enumerate(zip(content.WHIRL_ENTRANCES,content.WHIRLPOOLS)):
            obj=world["whirlpools"][index]
            travel(game,maps,adjacent=pool,surf=True)
            before=game.tile()
            game.visible_actor(obj["local_id"],pool)
            require(game.field_state()["mode"]==8,"Whirlpool approached without Surf")
            game.gba.press(1);game.yes("Route 41 D022 Whirlpool",advance=True);game.settle("Whirlpool cleared",2400)
            require(game.object_tile(obj["local_id"]) is None,"D022 Whirlpool did not clear")
            from gba_m9_verify import DIRECTIONS
            delta=pool[0]-before[0],pool[1]-before[1]
            game.single_step([],"cross cleared Whirlpool",DIRECTIONS[delta][1],map_id("Route41"),pool,1,mode=8)
            picture(shot,out,f"route41-whirlpool-{index+1}-cleared")
            walk_portal(game,maps,map_id("Route41"),map_id("WhirlIslands_1F"),point=cave,surf=True)
            visit(map_id("WhirlIslands_1F"))
            incoming=next(w for w in maps.rows(map_id("Route41"))[1] if w[:2]==cave)
            walk_portal(game,maps,map_id("WhirlIslands_1F"),map_id("Route41"),
                        point=maps.rows(map_id("WhirlIslands_1F"))[1][incoming[3]][:2],surf=True)
            # Native temporary field obstacles return with the outdoor templates.
            # Clear again from the island side and prove a complete ocean exit.
            travel(game,maps,adjacent=pool,surf=True)
            game.gba.press(1);game.yes("return-side D022 Whirlpool",advance=True)
            game.settle("return-side Whirlpool cleared",2400)
            require(game.object_tile(obj["local_id"]) is None,"Return-side Whirlpool did not clear")
            travel(game,maps,goal=pool,surf=True)
            travel(game,maps,goal=(37,13),surf=True)
            picture(shot,out,f"route41-whirlpool-{index+1}-safe-return")
        add(checks,"All four Route 41 entrances return to Route 40 safely after native Surf and D022 Whirlpool")
        travel(game,maps,adjacent=content.WHIRLPOOLS[-1],surf=True)
        last = world["whirlpools"][-1]
        if last["flag"] == "0":
            game.gba.press(1);game.yes("revisited D022 Whirlpool",advance=True)
            game.settle("revisited Whirlpool cleared",2400)
        else:
            require(game.object_tile(last["local_id"]) is None, "Whirlpool respawned on scroll")
        travel(game,maps,goal=content.WHIRLPOOLS[-1],surf=True)
        walk_portal(game,maps,map_id("Route41"),map_id("WhirlIslands_1F"),
                    point=content.WHIRL_ENTRANCES[-1],surf=True)
        for n in ("WhirlIslands_B1F","WhirlIslands_B1F_Inner","WhirlIslands_B2F","WhirlIslands_B3F","WhirlIslands_Descent"):
            go(n)
        game.run_fixture(struct.pack("<BH",ids["SCR_OP_CLEARFLAG"],content.WINGS["Silver"]))
        gate_trial(game,shot,maps,out,map_id("WhirlIslands_Descent"),(35,85),"Silver")
        # Win Indigo before returning for the second Wing.
        set_story_flag(game,212)
        go("Route41")
        game.repel_warp(map_id("EcruteakCity"),39,23)
        go("EcruteakCity_SageOffice2")
        travel(game,maps,adjacent=tuple(world["sage"]["position"]),surf=True)
        game.gba.press(1);game.settle("Sage restores Silver Wing acknowledgement",2400)
        require(_read_flag(game,content.WINGS["Silver"]),"Sage did not restore Silver Wing")
        game.repel_warp(map_id("Route41"),48,39)
        go("WhirlIslands_LugiaChamber")
        box_trials(content.BOX_ENCOUNTERS[1])
        require(visited==set(world["maps"]),f"Missed native map visits: {set(world['maps'])-visited}")
        add(checks,"All 19 maps open Johto PokéNav FULL VIEW with their own nonzero coordinates",maps=len(visited))
        game.run_fixture(struct.pack("<BH",ids["SCR_OP_SETRESPAWN"],ids["HEAL_LOCATION_JOHTO_ECRUTEAK_CITY"]))
        for n,p in (("TinTower_RoofDay",(10,12)),("WhirlIslands_LugiaChamber",(29,34))):
            game.repel_warp(map_id(n),*p)
            game.write(ids["gParties"]+86,bytes(2))
            game.write(ids["gBattleOutcome"],bytes([2]))
            game.write(ids["gMain"],bytes(4))
            game.write(ids["gMain"]+4,struct.pack("<I",ids["CB2_WhiteOut"]|1))
            game.write(ids["gMain"]+0x438,bytes([0]))
            game.wait(lambda:game.field_control() and no_fade(game),n+" native blackout",6000,1)
            require(game.map_is("MAP_JOHTO_ECRUTEAK_CITY_POKEMON_CENTER_1F") and game.tile()==(7,4)
                    and struct.unpack_from("<H",game.party(),86)[0]>0,n+" unsafe blackout")
            picture(shot,out,"m93-blackout-"+n.lower().replace("_","-"))
        add(checks,"Native blackout from both legendary chambers restores a safe Center and heals the party")
    for slug,*job in box_jobs:
        fresh_process(continue_box,rom,ids,out,slug,*job)
        add(checks,slug+" preserves the catch receipt, retired sprite and party")
    for version,old in zip(("v1.0.0","v1.1.0"),legacy_roms,strict=True):
        old_ids=symbols(old)|linked_ids(old.with_suffix(".elf").read_bytes())
        slug=version+"-post-radio-wing-continue"
        fixture=fresh_process(write_wing_checkpoint,old,old_ids,out,slug)
        fresh_process(continue_wings,rom,ids,out,slug,maps,world,*fixture)
        add(checks,version+" post-Radio cold Continue recovers the Rainbow Wing through the Sage without changing HZSV v3")


def write_report(out, rom, receipt, checks, static_only):
    measured = receipt["measured"]
    lines = ["# M9.3 Johto legends", "",
             "The Beasts and Eusine, Tin Tower and Ho-Oh, Whirl Islands and Lugia, Wing gates and Johto PokéNav.", "",
             f"- Bundle `{rom.parent.resolve()}`",
             f"- ROM SHA-256 `{receipt['sha256'][rom.name]}`",
             f"- ROM file size {rom.stat().st_size:,} B",
             f"- Linked ROM use {measured['rom_used_bytes']:,} B",
             f"- SaveBlock1 headroom {measured['save_block1_headroom_after_hzsv_bytes']:,} B",
             "- New maps 19 (Johto2 slots 0x4E33–0x4E45)", "", "## Verification", ""]
    lines.extend(f"- PASS {check['case']}" for check in checks)
    if not static_only:
        lines.extend(("", "[3× mGBA captures](screenshots.txt)"))
    (out / "report.md").write_text("\n".join(lines) + "\n")
