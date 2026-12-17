"""Linked M9.4a cartridge audits and native controller journeys."""

from collections import defaultdict
import struct
from types import SimpleNamespace

from ds_to_gba import johto_m92_expansion as m92, johto_m93_legendaries as m93, sinnoh_m94_expansion as content
from ds_to_gba.sinnoh_m94_expansion import (
    BASE, CAVE, CITY, ENCOUNTERS, HOUSE, ISLAND, LAKES, MAPS, PATH, PREFIX, SPRING, SUMMIT, TEMPLE, TV, header, map_id,
)
from ds_to_gba.sinnoh_reach_m5 import TravelGraph, grid_tile, neighbors
from gba_m3_verify import SINNOH, UP
from gba_m4_kanto_verify import fresh_process, symbols
from gba_m5_verify import WorldMapGame, add, linked_world_totals, pokenav_header_parts, verify_regional_art
from gba_m56_playtest import (
    _elf_symbols, _read_flag, _set_hzsv_story_flag, parse_all_elf_map_symbols, read_rom_map_header_meta,
    validate_linked_map_popups,
)
from gba_m85_verify import linked_text, object_cells, palette_count
from gba_m86_verify import audit_placeholders, cartridge, linked_ids
from gba_m8_verify import capture_pages, no_fade, picture
from gba_m9_verify import (
    CAUGHT, MON_TELEPORTED, PLAYER_TELEPORTED, RAN, RELEASE_SHA, ROM_START, WON, audit_budgets, audit_map_ids,
    encounter, event_flag, expect_level, flag_uses, latest_bundle, linked_header_names, linked_maps, load_bundle,
    object_graphics, outcome_branch, read, require, save_fixture, setup_career, stage_badges, travel, walk_portal,
)


def audit_battles(maps, ids, world, headers, module=content, encounters=ENCOUNTERS, claimed=None, projection=None):
    rom = maps.rom
    claimed = dict(claimed or {})
    hooks = defaultdict(list)
    require(set(world["encounters"]) == {e.name for e in encounters}, "Incorrect encounter roster")
    for enc in encounters:
        entry = world["encounters"][enc.name]
        name = map_id(enc.header.removeprefix("Sinnoh_"))
        lid = entry["local_id"]
        require((entry["map"], tuple(entry["position"]), tuple(entry["tier"]), entry["permanent_flag"],
                 entry["object_flag"]) == (name, enc.position, enc.tier, enc.receipt, enc.hide), enc.name + " receipt")
        objects, _, _, signs, _ = maps.rows(name)
        if enc.name == "Rotom":
            require(lid is None and len(signs) == 1 and signs[0][:2] == enc.position
                    and signs[0][-1] == ids[enc.script], "TV script missing")
        else:
            row = objects[lid-1]
            script = row[-2]
            if enc in ENCOUNTERS[:3]:
                op, script = read(rom, "<BI", script)
                require(op == ids["SCR_OP_GOTO"] and lid == 1, "Guardian lost its original local ID")
            require(row[:4] == (lid, object_graphics(enc, ids), *enc.position)
                    and script == ids[enc.script] and row[-1] == enc.hide, f"{enc.name} template changed")
            claimed[enc.hide] = [(maps.ids[name], lid)]
        hooks[enc.header].append(enc.script + "_OnEntry")
        species = ids["SPECIES_" + enc.species]
        code = rom[ids[enc.script]-ROM_START:ids[enc.script+"_End"]-ROM_START]
        for var, value in enumerate((species, *enc.tier), 0x8004):
            require(struct.pack("<BHH", ids["SCR_OP_SETVAR"], var, value) in code, f"{enc.name} Model B parameters")
        require(struct.pack("<BHH", ids["SCR_OP_PLAYMONCRY"], species, 2) in code
                and struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_HorizonM5_PrepareLegendaryBattle"]) in code
                and struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_BattleSetup_StartLegendaryBattle"]) in code
                and read(rom, "<BH", ids[enc.script + "_Caught"]) == (ids["SCR_OP_SETFLAG"], enc.receipt),
                f"{enc.name} lost cry, preparation, native battle or catch receipt")
        require(outcome_branch(ids, CAUGHT, enc.script + "_Caught") in code, f"{enc.name} missing capture branch")
        for outcome in (WON, RAN, PLAYER_TELEPORTED, MON_TELEPORTED):
            require(outcome_branch(ids, outcome, enc.script + "_Withdraw") in code,
                    f"{enc.name} incorrect outcome {outcome}")
        withdraw = ids[enc.script + "_Withdraw"]
        expected = (ids["SCR_OP_SETFLAG"], enc.hide) if lid is None else (ids["SCR_OP_REMOVEOBJECT"], 0x800F)
        require(read(rom, "<BH", withdraw) == expected, enc.name+" permanent withdrawal")
        require(read(rom, "<BH", ids[enc.script+"_Hide"]) == (ids["SCR_OP_SETFLAG"], enc.hide),
                enc.name+" broken visibility flag")
    for room, calls in hooks.items():
        name = map_id(room.removeprefix("Sinnoh_"))
        table, = read(rom, "<I", headers[maps.ids[name]] + 8)
        pointers = {}
        for offset in range(0, 40, 5):
            kind, target = read(rom, "<BI", table + offset)
            if not kind:
                break
            pointers[kind] = target
        for kind, suffix in ((1, "Load"), (3, "Transition")):
            target = ids[room + "_M94" + suffix]
            require(pointers.get(kind) == target and all(
                read(rom, "<BI", target + 5*i) == (ids["SCR_OP_CALL"], ids[call]) for i, call in enumerate(calls)),
                room + ": missing pre-spawn or re-entry reset")
    require(len(world["pickups"]) == len(module.PICKUPS), "Missing treasure")
    for item, (room, pos, key) in zip(world["pickups"], module.PICKUPS):
        name = map_id(room)
        lid, flag = item["local_id"], item["flag"]
        objects = maps.rows(name)[0]
        if projection:
            from gba_m83_verify import before_items
            objects = before_items(projection, name, objects, ids)
        row = objects[lid-1]
        require(row[2:4] == pos and row[-2:] == (ids[PREFIX+key], flag)
                and module.FLAGS[flag] == "FLAG_HORIZON_M94_" + key and flag not in claimed, key + " pickup changed")
        require(read(rom, "<BHHBHHBBB", row[-2]) == (
            ids["SCR_OP_SETORCOPYVAR"], 0x8000, ids["ITEM_"+key],
            ids["SCR_OP_SETORCOPYVAR"], 0x8001, 1, ids["SCR_OP_CALL_STD"], ids["STD_FIND_ITEM"], ids["SCR_OP_END"]),
            key+" must use the native one-time pickup")
        claimed[flag] = [(maps.ids[name], lid)]
    require(world["flag_ids"] == list(module.FLAGS) and flag_uses(rom, headers, set(module.FLAGS)) == claimed,
            "An M9.4 event flag aliases a linked object or hidden item")


def audit_wild(maps, ids):
    tables = {}
    for i in range(1500):
        group, number, *areas = read(maps.rom, "<BB2x20I", ids["gWildMonHeaders"] + i * 84)
        if group == number == 255:
            break
        if group == 0x54 and number < 16:
            tables[group*256 + number] = areas
    require(set(tables) == set(range(0x5400, 0x540E)), "Incorrect M9.4a wild map roster")
    for rooms, roster in content.WILD.items():
        for room in rooms:
            packed = maps.ids[map_id(room)]
            fields = tables[packed]
            require(all(fields[::5]) and sum(bool(p) for p in fields) == 4, room + " missing daypart table")
            for address in fields[::5]:
                rate, ptr = read(maps.rom, "<B3xI", address)
                slots = [read(maps.rom, "<BBH", ptr + j * 4) for j in range(12)]
                require(rate and all(48 <= lo <= hi <= 100 and 1 <= mon <= 493 for lo, hi, mon in slots)
                        and {mon for _, _, mon in slots} == {ids["SPECIES_" + s] for s in roster},
                        room + " invalid regional wild roster")


def audit_routes(maps, ids, world, headers):
    popups, _ = validate_linked_map_popups(maps.rom, maps.elf)
    names = {p: n for n, p in maps.ids.items() if p in headers}
    sections = {}
    edges = defaultdict(set)
    entrances = pairs = 0
    for room in (*MAPS, *content.TOUCHED):
        name = map_id(room)
        packed = maps.ids[name]
        grid = maps.grid(packed)
        objects, warps, _, signs, _ = maps.rows(name)
        require(palette_count(maps.rom, ids, objects) == world["obj_palettes"][name] <= 14, name + " palette limit")
        for script in [r[-2] for r in objects] + [r[-1] for r in signs if r[2] < 5]:
            require(script and read(maps.rom, "<B", script)[0] != ids["SCR_OP_END"], name + " placeholder script")
        tiles = {(x, y): grid_tile(grid, (x, y)) for x in range(grid[0]) for y in range(grid[1])}
        terrain = SimpleNamespace(tiles=tiles, warp_points={w[:2] for w in warps})
        for i, warp in enumerate(warps):
            target = names.get(256*warp[5] + warp[4])
            require(target and warp[3] < len(maps.rows(target)[1]), f"{name}:{i} dangling warp")
            block, behavior = tiles[warp[:2]]
            require(not block & 0xC00 or behavior in (0x60, 0x69), f"{name}:{i} blocked warp")
            if room in MAPS or maps.ids[target] >> 8 == 0x54:
                back = maps.rows(target)[1][warp[3]]
                require(back[5]*256 + back[4] == packed, f"{name}:{i} missing return")
                require(not any(back[:2] in object_cells(o) for o in maps.rows(target)[0]), f"{target} blocked landing")
                edges[name].add(target)
        occupied = {row[0]: object_cells(row) for row in objects}
        clearable = [row[0] for row in objects if row[-1]]
        # Floor reach is monotone as actors disappear. Check every initial
        # interaction, each individual removal and the completely clear
        # room. Check ice stoppers separately as movement there is forced.
        states = [()]
        if room in MAPS and clearable:
            states.extend((lid,) for lid in clearable)
            if len(clearable) > 1:
                states.append(tuple(clearable))
        for cleared in states:
            blocked = set().union(*(cells for lid, cells in occupied.items() if lid not in cleared))
            graph = TravelGraph(terrain, blocked, room not in MAPS)
            for i, warp in enumerate(warps):
                start = warp[:2]
                reached = graph.reached(start)
                require(len(reached) > 1, f"{name}:{i} cannot leave entrance")
                entrances += 1
                pairs += len(terrain.warp_points & reached) - 1
                if room in MAPS:
                    require(terrain.warp_points <= reached, f"{room}:{i} disconnected exits")
                    for lid, cells in occupied.items():
                        require(lid in cleared or neighbors(next(iter(cells))) & reached, f"{room}:{i} inaccessible actor {lid}")
                    require(all((x, y+1) in reached for x, y, kind, _ in signs if kind != 7), f"{room}:{i} inaccessible inscription")
                    if room in TEMPLE:
                        require(all(terrain.warp_points & graph.reached(p) for p in reached), f"{room}: ice trap")
                if room in LAKES or room == SUMMIT:
                    for enc in ENCOUNTERS:
                        if enc.header == header(room):
                            require(neighbors(enc.position) & reached, name + " unreachable encounter")
                if room == TV:
                    require((5, 2) in reached, "Unreachable TV")
                if room == CITY:
                    require((16, 7) in reached, "Temple gate unreachable")
                if room == SPRING:
                    require((23, 11) in reached, "Cave inaccessible from the spring")
        if room in CAVE[1:-1]:
            require(read_rom_map_header_meta(maps.rom, maps.groups, packed)["weather"] == ids["WEATHER_SHADE"],
                    room + " lost its shaded lighting")
        if room in (HOUSE, CAVE[0]):
            child = room == HOUSE
            lid, position, label = (2, (8, 3), "Child") if child else (1, (12, 15), "Portal")
            require(len(objects) == lid and objects[-1][2:4] == position
                    and objects[-1][-2:] == (ids[PREFIX + label], 0), room + " missing story interaction")
            for warp in warps:
                require((position[0], position[1]+1) in graph.reached(warp[:2]),
                        room + " story interaction lost its approach")
        if room not in MAPS:
            continue
        if room in TEMPLE[1:]:
            require(sum(beh == 0x20 for _, beh in tiles.values()) > 80, room + " missing ice")
        if room not in ISLAND:
            require(any(not v & 0xC00 and beh == 8 for v, beh in tiles.values()), room + " no cave encounter ground")
        section = read_rom_map_header_meta(maps.rom, maps.groups, packed)["mapsec"]
        key = "SNOWPOINT_TEMPLE" if room in TEMPLE else "TURNBACK_CAVE" if room in CAVE else "FULLMOON_ISLAND"
        x, y, _ = content.CHART[key]
        require(section == ids["MAPSEC_SINNOH_" + key] and read(maps.rom, "<4B", ids["gRegionMapEntries"] + 8*section)
                == (x, y, 1, 1) and x and y and popups[name][1] <= 80, name + " missing Sinnoh chart cell")
        sections[name] = [x, y, popups[name][1]]
    for chain in ((CITY, *TEMPLE), (SPRING, *PATH), ISLAND):
        for a, b in zip(chain, chain[1:]):
            require(map_id(b) in edges[map_id(a)] and map_id(a) in edges[map_id(b)], f"{a} and {b} disconnected")
    return dict(entrance_cases=entrances, directed_pairs=pairs, chart_xy_popup_px=sections)


def audit(maps, ids, receipt, baselines, checks):
    world = receipt["conversion"]["m5_world"]
    data = world["sinnoh_m94a"]
    require(linked_world_totals(world) == ((1338, 3827) if "m163" in world else (1331, 3807) if "sinnoh_m94b" in world else (1291, 3715)), "Wrong map/warp census")
    audit_placeholders(maps.rom, maps.elf, ids, checks, world)
    headers = dict(linked_maps(maps.rom, maps.groups, _elf_symbols(maps.elf)))
    current = linked_header_names(maps)
    expected = {module.FIRST_MAP+i: module.header(n) for module in (m92, m93, content) for i, n in enumerate(module.MAPS)}
    if "sinnoh_m94b" in world:
        from ds_to_gba import sinnoh_m94b_battlezone as zone
        expected.update({zone.FIRST_MAP+i: header(n) for i, n in enumerate(zone.MAPS)})
    require(data["morti_commit"] == content.morti.MORTI_COMMIT, "Unpinned Morti geometry")
    for old in baselines:
        suffix = audit_map_ids(current, linked_header_names(old), parse_all_elf_map_symbols(maps.elf),
                               parse_all_elf_map_symbols(old.elf))
        require(suffix == expected, "Released Johto or Sinnoh slot changed")
        require(not flag_uses(old.rom, dict(linked_maps(old.rom, old.groups, _elf_symbols(old.elf))), set(content.FLAGS)),
                "Release already owned M9.4a flags")
    audit_battles(maps, ids, data, headers)
    audit_wild(maps, ids)
    routes = audit_routes(maps, ids, data, headers)
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    maximum = max(sum(widths[c] for c in row) for label in data["text_labels"] for row in linked_text(maps.rom, ids, label))
    require(maximum == data["max_line_px"] <= 208, "M9.4a linked dialogue overflow")
    add(checks, "All expansion maps and touched Sinnoh maps pass linked event, terrain, roster and text checks",
        maps=16, touched=len(content.TOUCHED), linked_maps=len(headers), flag_collisions=0, dangling_warps=0,
        max_line_px=maximum, max_obj_palettes=max(data["obj_palettes"].values()), **routes)


def progress(game, *flags):
    for bit in flags:
        _set_hzsv_story_flag(game, SINNOH, bit)


RESOLVED = (159, 174, 175, 192, 193, 194, 195, 197, 198)
LAB = map_id("SandgemTown_RowansLab")


def speak(game, shot, out, slug, label, *, sail=False):
    capture_pages(game, shot, out, slug, PREFIX + label + "Text", key=1)
    if sail:
        game.yes(slug)
    game.settle(slug, 6000)


def inventory(game, item):
    pocket = "POCKET_KEY_ITEMS" if item == "HORIZON_LUNAR_WING" else "POCKET_ITEMS"
    return game.item_count(game.symbols[pocket], game.symbols["ITEM_"+item])


def rowan(game, shot, out, slug):
    game.repel_warp(LAB, 6, 5)
    game.face_for_step(UP)
    speak(game, shot, out, slug, "Orbs")
    require(game.flag(SINNOH, 199) and all(event_flag(game, BASE+i) for i in (18, 19))
            and inventory(game, "ADAMANT_ORB") == inventory(game, "LUSTROUS_ORB") == 1,
            "Rowan did not grant both Orbs")


def approach(game, maps, enc):
    if enc.name == "Rotom":
        travel(game, maps, goal=(5, 2))
        game.face_for_step(UP)
    else:
        travel(game, maps, adjacent=enc.position)


def trials(game, shot, out, maps, world, enc, checks):
    entry = world["encounters"][enc.name]
    name = entry["map"]
    for slug, high, outcome in (("low-ko", False, WON), ("high-flee", True, RAN), ("high-catch", True, CAUGHT)):
        approach(game, maps, enc)
        stage_badges(game, high=high)
        level = expect_level(enc.tier, 78 if high else 1)
        encounter(game, shot, out, enc, entry, enc.name.lower()+"-"+slug, level, finish=outcome)
        warp = maps.rows(name)[1][0]
        target = next(n for n, v in maps.ids.items() if v == warp[5]*256 + warp[4])
        back = maps.rows(target)[1][warp[3]][:2]
        walk_portal(game, maps, name, target, point=warp[:2])
        walk_portal(game, maps, target, name, point=back)
        approach(game, maps, enc)
        retired = outcome == CAUGHT
        require(event_flag(game, enc.receipt) == event_flag(game, enc.hide) == retired, enc.name+" re-entry flags")
        if entry["local_id"] is not None:
            require((game.object_tile(entry["local_id"]) is None) == retired, enc.name+" re-entry visibility")
        elif retired:
            speak(game, shot, out, "rotom-quiet", "Quiet")
    add(checks, f"{enc.name} native Model B levels {enc.tier[0]} and {level}, KO/flee return and permanent catch",
        native_reentries=3)


def play_chambers(rom, ids, maps, world, out, checks):
    with cartridge(rom, ids, out, "m94-chambers", WorldMapGame) as (game, shot, private):
        setup_career(game)
        for enc in ENCOUNTERS[:3]:
            game.repel_warp(world["encounters"][enc.name]["map"], enc.position[0], enc.position[1]+1)
            game.face_for_step(UP)
            speak(game, shot, out, enc.name.lower()+"-crisis", "LakeLocked")
        progress(game, *RESOLVED)
        for enc in ENCOUNTERS[:3]:
            game.repel_warp(world["encounters"][enc.name]["map"], enc.position[0], enc.position[1]+1)
            trials(game, shot, out, maps, world, enc, checks)
        slug = "azelf-caught-continue"
        job = save_fixture(game, private, out, slug)
        game.repel_warp(map_id(SUMMIT), 14, 9)
        cleared_altar(game, world)
        picture(shot, out, "spear-cleared")
        rowan(game, shot, out, "rowan-debrief-orbs")
        game.repel_warp(map_id("MT_CORONET_6F"), 6, 4)
        walk_portal(game, maps, map_id("MT_CORONET_6F"), map_id(SUMMIT))
        for enc in ENCOUNTERS[3:5]:
            trials(game, shot, out, maps, world, enc, checks)
        cleared_altar(game, world)
        add(checks, "All three lake guardians wait for resolution. The cleared altar stays separate from Rowan's rifts")
        game.repel_warp(map_id(TV), 5, 2)
        trials(game, shot, out, maps, world, ENCOUNTERS[5], checks)
    fresh_process(resume, rom, ids, out, slug, world, False, *job)
    add(checks, "Azelf remains retired on cold Continue")


def cleared_altar(game, world):
    actors = [9, 10, *(world["encounters"][n]["local_id"] for n in ("Dialga", "Palkia"))]
    require(_read_flag(game, 7) and not any(game.object_tile(lid) for lid in actors), "Uncleared Spear Pillar")


def checkpoint(rom, ids, out, slug):
    with cartridge(rom, ids, out, slug+"-writer", WorldMapGame) as (game, _, private):
        setup_career(game)
        progress(game, *RESOLVED, 199, 200, 203)
        game.repel_warp(map_id(SUMMIT), 14, 9)
        summit = save_fixture(game, private, out, slug)
        game.repel_warp(map_id(LAKES[1]), 15, 13)
        return summit, save_fixture(game, private, out, slug+"-verity")


def continue_verity(rom, ids, out, slug, entry, flash, snapshot, party):
    from gba_save_restart_test import Game
    with cartridge(rom, ids, out, slug, WorldMapGame, flash=flash) as (game, shot, _):
        resumed = Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), slug, 1200)
        require(resumed == snapshot and game.gba.read(ids["gParties"], 600) == party
                and game.map_is(entry["map"]), slug+" did not restore Verity Cavern")
        # These saves have a live object and a flagless template from the old script.
        # Interact immediately, without a warp that would refresh the template.
        game.campaign_party = game.party()
        stage_badges(game, high=True)
        game.face_for_step(UP)
        enc = ENCOUNTERS[1]
        encounter(game, shot, out, enc, entry, slug, 81, finish=CAUGHT)
        require(event_flag(game, enc.hide), slug+" retained the old flagless template")


def resume(rom, ids, out, slug, world, legacy, flash, snapshot, party):
    from gba_save_restart_test import Game
    with cartridge(rom, ids, out, slug, WorldMapGame, flash=flash) as (game, shot, _):
        resumed = Game.continue_game(game)
        game.wait(lambda: game.field_control() and no_fade(game), slug, 1200)
        require(resumed == snapshot and game.gba.read(ids["gParties"], 600) == party, slug+" HZSV or party changed")
        if legacy:
            require(game.map_is(map_id(SUMMIT)) and game.flag(SINNOH, 203), slug+" lost summit or title")
            cleared_altar(game, world)
            picture(shot, out, slug)
            rowan(game, shot, out, slug+"-orbs")
            game.repel_warp(map_id(SUMMIT), 14, 9)
            require(all(game.object_tile(world["encounters"][e.name]["local_id"]) == e.position
                        for e in ENCOUNTERS[3:5]), slug+" missing rifts")
        else:
            require(game.map_is(map_id(LAKES[2])) and event_flag(game, ENCOUNTERS[2].receipt)
                    and not game.object_tile(1), slug+" Azelf leaked on Continue")
            picture(shot, out, slug)


def blackout(game, shot, out, room):
    ids = game.symbols
    game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETRESPAWN"], ids["HEAL_LOCATION_SINNOH_SANDGEM"]))
    game.write(ids["gParties"]+86, bytes(2))
    game.write(ids["gBattleOutcome"], bytes([2]))
    game.write(ids["gMain"], bytes(4))
    game.write(ids["gMain"]+4, struct.pack("<I", ids["CB2_WhiteOut"] | 1))
    game.write(ids["gMain"]+0x438, bytes([0]))
    game.wait(lambda: game.field_control() and no_fade(game), room+" native blackout", 6000, 1)
    require(game.map_is("MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F") and game.tile() == (7, 4)
            and struct.unpack_from("<H", game.party(), 86)[0] > 0, room+" unsafe blackout")
    picture(shot, out, "blackout-"+room.lower())


def visit(game, shot, out, maps, room, regional, reference, phase="M9.4a"):
    name = map_id(room)
    game.wait(lambda: game.field_control() and no_fade(game), name+" field capture", 1200)
    picture(shot, out, "field-"+room.lower())
    game.open_pokenav_map()
    section = read_rom_map_header_meta(maps.rom, maps.groups, maps.ids[name])["mapsec"]
    expected = read(maps.rom, "<2B", game.symbols["gRegionMapEntries"]+section*8)
    require(game.regional_cursor_cell() == expected != (0, 0)
            and not game.gba.read(game.read("sRegionMap")+0x78, 1)[0]
            and tuple(p.tobytes() for p in pokenav_header_parts(shot())) == reference,
            name+": expected SINNOH MAP FULL VIEW")
    verify_regional_art(game, "sinnoh", regional, [], phase)
    picture(shot, out, "pokenav-"+room.lower())
    game.close_pokenav_map()


def play_dungeons(rom, ids, maps, world, regional, out, checks):
    ids = dict(ids)
    for callback in ("GetRegionMapCallback", "GetMenuHandlerCallback"):
        ids[callback] &= ~1
    with cartridge(rom, ids, out, "m94-dungeons", WorldMapGame) as (game, shot, _):
        setup_career(game)
        stage_badges(game, high=True)
        progress(game, *RESOLVED, 196, 199, 200)
        game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETFLAG"], 0x862))
        game.repel_warp(map_id(CITY), 16, 8)
        game.open_pokenav_map()
        reference = tuple(p.tobytes() for p in pokenav_header_parts(shot()))
        game.close_pokenav_map()
        visited = set()

        def chart(room):
            require(game.map_is(map_id(room)), "Expected "+room)
            visit(game, shot, out, maps, room, regional, reference)
            visited.add(room)

        def chain(source, rooms):
            for dest in rooms:
                point = next(w[:2] for w in maps.rows(map_id(source))[1]
                             if w[5]*256 + w[4] == maps.ids[map_id(dest)])
                walk_portal(game, maps, map_id(source), map_id(dest), point=point)
                chart(dest)
                source = dest

        capture_pages(game, shot, out, "temple-locked", PREFIX+"TempleLockedText", key=UP)
        game.settle("Temple refusal")
        require(game.map_is(map_id(CITY)) and not game.flag(SINNOH, 203), "Temple open before Champion")
        progress(game, 203)
        # Keep the second temple entrance open and approach the relocated Keeper.
        keeper = game.object_tile(5)
        require(keeper == (18, 8) and maps.rows(map_id(CITY))[0][4][2:4] == keeper, "Snowpoint Keeper position")
        travel(game, maps, adjacent=keeper)
        speak(game, shot, out, "ancient-key", "Keeper")
        require(event_flag(game, BASE+20), "Missing Ancient Key")
        chain(CITY, TEMPLE)
        trials(game, shot, out, maps, world, ENCOUNTERS[6], checks)
        blackout(game, shot, out, TEMPLE[-1])
        add(checks, "Temple refuses non-Champions. Keeper and native ice slides lead to the statue")

        game.repel_warp(map_id(SPRING), 23, 12)
        chain(SPRING, PATH)
        require(not game.object_tile(world["encounters"]["Giratina"]["local_id"]), "Duplicate Giratina")
        travel(game, maps, goal=(12, 16))
        game.face_for_step(UP)
        speak(game, shot, out, "turnback-shadow", "ShadowGone")
        for item in world["pickups"][-2:]:
            travel(game, maps, adjacent=tuple(item["position"]))
            game.gba.press(1)
            game.settle("Turnback treasure", 3000)
            require(event_flag(game, item["flag"]) and inventory(game, item["item"]) == 1,
                    "Missing Turnback treasure")
        picture(shot, out, "turnback-treasure")
        walk_portal(game, maps, map_id(PATH[-1]), map_id(PATH[-2]), point=(12, 21))
        walk_portal(game, maps, map_id(PATH[-2]), map_id(PATH[-1]), point=(12, 2))
        require(all(not game.object_tile(item["local_id"]) for item in world["pickups"][-2:]), "Duplicate treasure")
        # A separate unresolved catch fixture exercises the optional rematch.
        _set_hzsv_story_flag(game, SINNOH, 196, False)
        game.repel_warp(map_id(PATH[-1]), 12, 16)
        enc = ENCOUNTERS[-1]
        approach(game, maps, enc)
        encounter(game, shot, out, enc, world["encounters"][enc.name], "turnback-rematch", 84, finish=CAUGHT)
        require(game.flag(SINNOH, 196), "Giratina rematch lost the original catch receipt")
        blackout(game, shot, out, PATH[-1])
        add(checks, "Three pillars lead to Griseous Orb and Reaper Cloth. No duplicate Giratina or treasures")

        port = map_id("CANALAVE_CITY")
        game.repel_warp(port, 13, 47)
        game.face_for_step(UP)
        speak(game, shot, out, "eldritch-nightmare", "Eldritch", sail=True)
        chart(ISLAND[0])
        chain(ISLAND[0], ISLAND[1:])
        trials(game, shot, out, maps, world, ENCOUNTERS[7], checks)
        require(event_flag(game, BASE+21) and inventory(game, "HORIZON_LUNAR_WING") == 1, "Missing Lunar Wing")
        walk_portal(game, maps, map_id(ISLAND[-1]), map_id(ISLAND[0]), point=(8, 13))
        travel(game, maps, adjacent=(8, 21))
        speak(game, shot, out, "eldritch-return", "Return", sail=True)
        walk_portal(game, maps, port, map_id(HOUSE))
        # Approach along row six, outside the wandering resident's range.
        travel(game, maps, goal=(8, 6))
        travel(game, maps, goal=(8, 4))
        game.face_for_step(UP)
        speak(game, shot, out, "eldritch-asleep", "Asleep")
        # The resident wanders between rows 3 and 5. Wait just outside that
        # path instead of aiming for a tile they can occupy during the walk.
        travel(game, maps, goal=(8, 6))
        travel(game, maps, goal=(4, 6))
        game.face_for_step(UP)
        game.wait(lambda: game.object_tile(1) == (4, 5), "Eldritch family at bedside", 6000)
        speak(game, shot, out, "eldritch-awake", "Wake")
        require(event_flag(game, BASE+22) and inventory(game, "HORIZON_LUNAR_WING") == 0,
                "Eldritch quest not completed")
        travel(game, maps, goal=(8, 6))
        travel(game, maps, goal=(8, 4))
        game.face_for_step(UP)
        speak(game, shot, out, "eldritch-morning", "Morning")
        game.repel_warp(map_id(ISLAND[1]), 15, 11)
        blackout(game, shot, out, ISLAND[1])
        require(visited == set(MAPS), "Missing Sinnoh PokéNav visits")
        add(checks, "Eldritch sails both ways. Lunar Wing wakes his son")
        add(checks, "All 16 maps open SINNOH MAP FULL VIEW with their own nonzero coordinates")
        add(checks, "Native blackout in all three final chambers heals the party in Sandgem")


def verify(args, checks):
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    old10, _, _, maps10 = load_bundle(args.legacy_v10, RELEASE_SHA["v1.0.0"])
    old11, _, _, maps11 = load_bundle(args.legacy_v11, RELEASE_SHA["v1.1.0"])
    audit_budgets(receipt, checks)
    audit(maps, ids, receipt, (maps10, maps11), checks)
    out = args.out_dir
    if not args.static_only:
        ids = symbols(rom) | ids
        world = receipt["conversion"]["m5_world"]["sinnoh_m94a"]
        regional = receipt["conversion"]["m5_world"]["regional_maps"]["sinnoh"]
        play_chambers(rom, ids, maps, world, out, checks)
        play_dungeons(rom, ids, maps, world, regional, out, checks)
        for version, old in zip(("v1.0.0", "v1.1.0"), (old10, old11)):
            old_ids = symbols(old) | linked_ids(old.with_suffix(".elf").read_bytes())
            slug = version+"-cleared-altar"
            summit, lake = fresh_process(checkpoint, old, old_ids, out, slug)
            fresh_process(resume, rom, ids, out, slug, world, True, *summit)
            fresh_process(continue_verity, rom, ids, out, version+"-verity", world["encounters"]["Mesprit"], *lake)
            add(checks, version+" HZSV v3 cold Continue preserves the cleared altar and recovers both Orbs")
            add(checks, version+" Verity Cavern Continue allows immediate Mesprit capture and retirement")
    measured = receipt["measured"]
    terrain = next(check for check in checks if "chart_xy_popup_px" in check)
    max_popup = max(cell[2] for cell in terrain["chart_xy_popup_px"].values())
    count, warps = linked_world_totals(receipt["conversion"]["m5_world"])
    lines = ["# M9.4a Sinnoh", "", f"- Bundle `{rom.parent.resolve()}`",
             f"- ROM SHA-256 `{receipt['sha256'][rom.name]}`",
             f"- ROM file size {rom.stat().st_size:,} B",
             f"- Linked ROM use {measured['rom_used_bytes']:,} B",
             f"- SaveBlock1 headroom {measured['save_block1_headroom_after_hzsv_bytes']:,} B",
             f"- 16 new maps at 0x5400–0x540F, {count:,} linked maps and {warps:,} warps",
             f"- {terrain['entrance_cases']} entrance cases, {terrain['directed_pairs']} directed pairs",
             f"- Peak OBJ palettes {terrain['max_obj_palettes']}/16",
             f"- Longest dialogue line {terrain['max_line_px']} px and widest popup {max_popup} px",
             "", "## Verification", ""]
    lines.extend(f"- PASS {check['case']}" for check in checks)
    if not args.static_only:
        lines.extend(("", "The live checks stage party strength, badges and story checkpoints. "
                      "Traversal and battles use controller input. Blackouts enter the native CB2_WhiteOut callback.",
                      "", "[3× mGBA captures](screenshots.txt)"))
    (out / "report.md").write_text("\n".join(lines)+"\n")
