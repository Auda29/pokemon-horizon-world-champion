"""M9.7 linked-world and live progression regression checks."""

import argparse
from collections import defaultdict, deque
import json
from pathlib import Path
import struct

from ds_to_gba.kanto_story import GIFTS
from gba_m9_verify import (
    audit_budgets, event_flag, latest_bundle, linked_header_names, load_bundle, read, require,
    setup_career, stage_badges, travel, walk_portal,
)

# Includes Surf. Consider all passable cells, independently of story locks,
# ledges and movable actors, so a change in progression cannot hide a seam.
STEPS = ((0, 1), (0, -1), (-1, 0), (1, 0))


def flood(grid, seeds, reached, blocked=()):
    width, height, cells = grid[:3]
    queue = list(seeds)
    while queue:
        x, y = queue.pop()
        if (x, y) in reached or (x, y) in blocked or not (0 <= x < width and 0 <= y < height):
            continue
        if cells[y * width + x] & 0xC00:
            continue
        reached.add((x, y))
        queue.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))


def connections(maps, names):
    for source, name in names.items():
        ptr, = read(maps.rom, "<I", maps.header(name) + 12)
        if ptr:
            count, rows = read(maps.rom, "<iI", ptr)
            for i in range(count):
                direction, offset, group, number = read(maps.rom, "<B3xiBB", rows + 12*i)
                target = group * 256 + number
                require(target in names and 1 <= direction <= 6, f"Bad connection at {name}")
                yield source, target, direction, offset


def visible_cells(grid, target, origin, reached):
    """Project the 240x160 camera including the two partial vertical edge rows."""
    w, h = grid[:2]
    width, height, cells, _, _, limit = target
    ox, oy = origin
    for y in range(max(-oy-5, 0), min(h-oy+5, height)):
        for x in range(max(-ox-7, 0), min(w-ox+7, width)):
            tile = cells[y*width+x] & 1023
            if tile >= limit and any((i, j) in reached
                                     for j in range(max(oy+y-5, 0), min(oy+y+6, h))
                                     for i in range(max(ox+x-7, 0), min(ox+x+8, w))):
                yield x, y, tile-limit


def seam_audit(maps, names):
    rows = list(connections(maps, names))
    grids = {p: maps.grid(p) for p in {v for row in rows for v in row[:2]}}
    reached, borders, banks = defaultdict(set), defaultdict(list), {}
    for p, grid in grids.items():
        layout, = read(maps.rom, "<I", maps.header(names[p]))
        bank, = read(maps.rom, "<I", layout + 20)
        banks[p], = read(maps.rom, "<I", bank + 12)
        seeds = [(x+dx, y+dy) for x, y, *_ in maps.rows(names[p])[1] for dx, dy in (*STEPS, (0, 0))]
        flood(grid, seeds, reached[p])
    for p, q, d, offset in rows:
        if d > 4:
            # Dive replaces the entire map. Cover every possible underwater
            # arrival for the benefit of that map's cardinal neighbours.
            if d == 5:
                width, height, cells = grids[q][:3]
                reached[q].update((i % width, i // width) for i, cell in enumerate(cells) if not cell & 0xC00)
            continue
        w, h = grids[p][:2]
        width, height = grids[q][:2]
        origin = ((offset, h), (offset, -height), (-width, offset), (w, offset))[d-1]
        borders[p].append((q, d, origin))
    # A map with no warps can itself be the only way onto a neighbouring map.
    queue = deque(grids)
    while queue:
        p = queue.popleft()
        w, h = grids[p][:2]
        for q, d, (ox, oy) in borders[p]:
            dx, dy = STEPS[d-1]
            edge = ((i, h-1 if dy > 0 else 0) for i in range(w)) if dy else (
                (w-1 if dx > 0 else 0, j) for j in range(h))
            seeds = [(x+dx-ox, y+dy-oy) for x, y in edge if (x, y) in reached[p]]
            previous = len(reached[q])
            flood(grids[q], seeds, reached[q])
            if previous < len(reached[q]):
                queue.append(q)
    differences = defaultdict(list)
    for p, adjacent in borders.items():
        # A connection-only duplicate layout (Saffron) has no warp seeds.
        # Overestimate visibility there rather than silently skipping it.
        if not reached[p]:
            width, height, cells = grids[p][:3]
            reached[p].update((i % width, i // width) for i, cell in enumerate(cells) if not cell & 0xC00)
        for q, _, origin in adjacent:
            if banks[p] == banks[q]:
                continue
            for x, y, index in visible_cells(grids[p], grids[q], origin, reached[p]):
                # Some distinct banks share identical metatile definitions.
                if read(maps.rom, "<8H", banks[p]+16*index) != read(maps.rom, "<8H", banks[q]+16*index):
                    differences[names[p], names[q]].append((x, y))
    return len(rows), sum(d <= 4 for _, _, d, _ in rows), dict(differences)


PASSAGES = {
    "MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE": ((21, 81), (21, 80)),
    "MAP_SINNOH_PASTORIA_CITY": ((15, 28), (15, 27)),
    "MAP_JOHTO_BURNED_TOWER_1F": ((15, 21), (18, 12), (24, 10)),
    "MAP_SINNOH_FLOAROMA_TOWN": ((4, 5), (4, 3), (5, 3), (4, 2), (5, 2)),
    "MAP_JOHTO_VICTORY_ROAD_GATEHOUSE": ((11, 19), (11, 1), (10, 1), (1, 9), (20, 9), (21, 9)),
    "MAP_SSANNE_EXTERIOR": ((32, 5), (32, 9), (32, 10), (32, 14), (33, 14)),
}


def passages(maps):
    for name, points in PASSAGES.items():
        grid = maps.grid(maps.ids[name])
        blocked = {r[2:4] for r in maps.rows(name)[0]}
        reached = set()
        flood(grid, points[:1], reached, blocked)
        require(not set(points) - reached, f"{name} unreachable with actors present: {set(points)-reached}")


def wild_tables(maps, ids, receipt):
    from ds_to_gba.world_consistency_m5 import DRY, LAND

    tables = {}
    for i in range(1500):
        group, number, *fields = read(maps.rom, "<BB2x20I", ids["gWildMonHeaders"]+84*i)
        if group == number == 255:
            break
        tables[group*256 + number] = fields
    fishing = set(receipt["fishing"])
    require(len(fishing) == 22 and LAND.keys() <= fishing, "Fishing map roster")
    for name in fishing | DRY:
        fields = tables[maps.ids[name]]
        for j in range(0, 20, 5):
            if name in DRY:
                require(not fields[j+1], f"{name} dry Surf table")
                continue
            for field, count in ((0, 12), (1, 5), (3, 10)) if name in LAND else ((3, 10),):
                # Route 18 uses the native single-table morning fallback.
                ptr = fields[j+field] or (fields[field] if name == "MAP_ROUTE18" else 0)
                require(ptr, f"{name} missing encounter class {field} at {j//5}")
                rate, mons = read(maps.rom, "<B3xI", ptr)
                slots = [read(maps.rom, "<BBH", mons+4*k) for k in range(count)]
                require(rate and all(1 <= lo <= hi <= 100 and 1 <= s <= 493 for lo, hi, s in slots),
                        f"{name} invalid encounter slots")
                if name in LAND and not field:
                    if name == "MAP_JOHTO_RUINS_OF_ALPH_OUTSIDE" and "HorizonM164_Wayward" in ids:
                        require({lo for lo, _, _ in slots} == {18, 20, 22, 24}
                                and all(lo == hi for lo, hi, _ in slots), "Ruins of Alph HGSS levels")
                    else:
                        require(all(slot[:2] == LAND[name][:2] for slot in slots), f"{name} land levels")


def audit(rom, receipt, ids, maps):
    from ds_to_gba.world_consistency_m5 import BUILDINGS, CAVES, SLOPES
    from gba_m5_verify import verify_gold_master_warp_collision
    from gba_m56_playtest import parse_all_elf_map_symbols, validate_linked_map_popups
    from gba_m95_verify import expected_topology, topology, world_totals

    audit_budgets(receipt, [])
    require(receipt["measured"]["save_block1_bytes"] == 14144, "SaveBlock1 size changed")
    headers = linked_header_names(maps)
    names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items() if p in headers}
    require(len(names) == world_totals(ids)[0] and topology(maps) == expected_topology(ids), "Map, warp or flag owner changed")
    world = receipt["conversion"]["m5_world"]
    verify_gold_master_warp_collision(rom, maps.elf, ids["gMapGroups"], world)
    # Pinned Hoenn occupies groups 0 through 33. Include FRLG and World Stadium.
    placeholders = [name for p, name in names.items() if p >= 0x2200
                    and read(maps.rom, "<H", maps.header(name)+16)[0] in (359, 405)]
    require(not placeholders, f"Non-Hoenn Route 101 / Littleroot: {placeholders}")
    for name, row in world["regional_bgm"]["kanto_interiors"].items():
        require(read(maps.rom, "<H", maps.header(row["map"])+16)[0] == row["song_id"], f"{name} BGM")
    by_header = {header: names[p] for p, header in headers.items()}
    for header in SLOPES + BUILDINGS + CAVES:
        kind, flags = read(maps.rom, "<BxB", maps.header(by_header[header])+25)
        require(bool(flags & 2) == (header in CAVES), f"{header} Escape Rope permission")
        if header in CAVES:
            require(kind == ids["MAP_TYPE_UNDERGROUND"], f"{header} map type")
    require(read(maps.rom, "<H", maps.header("MAP_JOHTO_MT_SILVER_SUMMIT")+20)[0] == 0x1A3,
            "Summit cursor no longer resolves to Mt. Silver")
    require(maps.rows("MAP_JOHTO_BURNED_TOWER_B1F")[0][3][1] == ids["OBJ_EVENT_GFX_HORIZON_EUSINE"], "Eusine sprite")
    sections = set()
    expansions = ("johto_m92", "johto_m93", "sinnoh_m94a", "sinnoh_m94b")
    for section in expansions:
        for name in world[section]["maps"]:
            mapsec, flags = read(maps.rom, "<H5xB", maps.header(name)+20)
            if flags & 8:
                sections.add(mapsec)
    require(len(sections) == 24 and all(read(maps.rom, "<B", ids["sM5MapPopupThemes"]+s)[0] for s in sections),
            "M9 popup section without an explicit theme")
    validate_linked_map_popups(maps.rom, maps.elf)
    budgets = [world[k] for k in ("overworld_palette_budget", "sinnoh_polish_obj_palette_budget",
                                  "kanto_polish_obj_palette_budget", "stadium_obj_palettes")]
    budgets.extend(world[k]["obj_palette_budget"] for k in ("johto_polish", "sinnoh_polish"))
    budgets.extend(world[k]["obj_palettes"] for k in (*expansions, "kanto_legendaries"))
    peak = max(v for budget in budgets for v in budget.values())
    widest = max(world[k]["max_line_px"] for k in (*expansions, "kanto_legendaries"))
    require(peak <= 14 and widest <= 208, f"OBJ palette or dialogue budget {peak}/16, {widest}px")
    print(f"PASS {peak}/16 OBJ palettes, {widest}px max M9 line, {len(sections)} themed sections")
    passages(maps)
    count, sides, issues = seam_audit(maps, names)
    require((count, sides) == (420, 406) and not issues, f"Seams {count}/{sides}: {issues}")
    wild_tables(maps, ids, world["consistency"])
    print(f"PASS {len(names)} maps, {len(PASSAGES)} passages, {count} connections, "
          f"{sum(p >= 0x2200 for p in names)} regional tracks, {len(world['consistency']['fishing'])} rod tables")

    regional_audit(maps, ids, names, world)


def audit_rematches(rom, ids):
    from ds_to_gba.regional_services_m5 import GYMS

    leaders = ("Roxanne", "Brawly", "Wattson", "Flannery", "Norman", "Winona", "TateAndLiza", "Juan")
    gifts = ("RockTomb", "BulkUp2", "ShockWave2", "Overheat2", "Facade2", "AerialAce2", "CalmMind2", "WaterPulse2")
    for flag, (gym, leader, gift) in enumerate(zip(GYMS, leaders, gifts, strict=True), 0xA5):
        prefix = gym + "_EventScript_"
        # Native trainerbattle occupies 41 bytes. Norman's post-battle entry
        # instead starts with a call and conditional jump for the Enigma Berry.
        start = (ids[prefix + "NormanPostBattle"] + 16 if leader == "Norman" else ids[prefix + leader] + 41)
        reward = struct.pack("<BHBBI", ids["SCR_OP_CHECKFLAG"], flag, ids["SCR_OP_GOTO_IF"], 0, ids[gym + "_HorizonRetryTM"])
        prompt = struct.pack("<BBIBB", ids["SCR_OP_LOAD_WORD"], 0, ids["HorizonM5_RematchPrompt"],
                             ids["SCR_OP_CALL_STD"], ids["MSGBOX_YESNO"])
        accept = struct.pack("<BHHBBI", ids["SCR_OP_COMPARE_VAR_TO_VALUE"], 0x800D, 1,
                             ids["SCR_OP_GOTO_IF"], 1, ids[prefix+leader+"Rematch"])
        retry = struct.pack("<BBIBBBI", ids["SCR_OP_LOAD_WORD"], 0, ids["HorizonM5_RetryTM"],
                            ids["SCR_OP_CALL_STD"], ids["MSGBOX_DEFAULT"], ids["SCR_OP_GOTO"], ids[prefix+"Give"+gift])
        require(read(rom, f"<{len(retry)}s", ids[gym + "_HorizonRetryTM"])[0] == retry, leader + " TM retry")
        expected = reward + prompt + accept
        require(read(rom, f"<{len(expected)}s", start)[0] == expected, leader + " reward or rematch order")


def regional_audit(maps, ids, names, world):
    from collections import Counter
    from ds_to_gba.regional_dialogue_m5 import HOENN, CONTEST
    from ds_to_gba.regional_services_m5 import MART_TIERS, SERVICES
    from gba_m86_verify import dialogue_bytes, dialogue_lines, flatten_text, script_text, text_width

    rom = maps.rom
    actors = Counter(row[-2] for name in names.values() for row in maps.rows(name)[0])
    for services in SERVICES.values():
        for label, target in services.items():
            require(actors[ids[label]] and read(rom, "<BI", ids[label]) == (ids["SCR_OP_GOTO"], ids[target]),
                    f"Missing regional service {label} -> {target}")
    clerks = [actors[ids[k]] for k in ("HorizonM2b_Clerk", "HorizonM3_Clerk", "HorizonKanto_Mart", "HorizonSinnoh_Mart")]
    require(clerks == [9, 1, 13, 18 if "sinnoh_parity" in world else 12], "Ordinary Mart counter coverage")
    stock = []
    for target, added in MART_TIERS.items():
        stock.extend(ids["ITEM_" + name] for name in added)
        require(read(rom, f"<{len(stock)+1}H", ids[f"HorizonM5_Stock{target}"]) == (*stock, 0), "Mart stock")
    require(len(stock) == len(set(stock)) == 27, "Endgame ordinary Mart assortment")
    require(ids["HorizonM5_MoveReminder"] == ids["HorizonWorld_Reminder"]
            and actors[ids["HorizonM5_MoveReminder"]] == 2, "Blackthorn/Stadium reminder")
    # MB_REGION_MAP is dispatched by field_control_avatar, without a BG event.
    wall_maps = []
    for packed, name in names.items():
        if packed < 0x2200:
            continue
        _, _, cells, primary, secondary, limit = maps.grid(packed)
        if any((primary[t] if t < limit else secondary[t-limit]) == 0x85 for t in (b & 1023 for b in cells)):
            wall_maps.append(name)
    require(len(wall_maps) == 67, "Non-Hoenn wall map coverage")
    print(f"PASS {sum(clerks)} Mart clerks, 6 cumulative lists, {sum(map(len, SERVICES.values()))} script bindings, "
          f"{len(wall_maps)} regional wall maps")

    require(read(rom, "<BI", ids["HorizonM3_Clerk"]) == (ids["SCR_OP_GOTO"], ids["HorizonM2b_Clerk"]),
            "Sandgem clerk bypasses regional stock")
    require(read(rom, "<BI", ids["FallarborTown_MoveRelearnersHouse_EventScript_MoveRelearner"])
            == (ids["SCR_OP_GOTO"], ids["HorizonM5_MoveReminder"]), "Fallarbor still charges Heart Scales")
    for item, number, name in (("STORAGE_KEY", 738, "Ship Key"), ("HORIZON_SECRET_POTION", 877, "Amphy Remedy"),
                               ("HORIZON_SINNOH_SECRET_POTION", 884, "Duck Remedy"),
                               ("HORIZON_SINNOH_STORAGE_KEY", 886, "Depot Key")):
        # ItemInfo has a 48-byte stride and the displayed name at offset 20.
        ptr, = read(rom, "<I", ids["gItemsInfo"] + 48*number + 20)
        require(ids["ITEM_"+item] == number and script_text(rom, ptr) == dialogue_bytes(name), item)
    quest_text = {
        "Ship Key": ("AbandonedShip_Corridors_B1F_Text_DoorIsLocked", "AbandonedShip_Corridors_B1F_Text_InsertedStorageKey"),
        "Amphy Remedy": ("HorizonM84b_Text_SecretPotion", "HorizonM4_Text_PharmacyDone"),
        "Duck Remedy": tuple("HorizonSinnoh_" + key + "Text" for key in
                             ("SecretPotionResult", "SecretPotionDone", "PsyduckIntro", "PsyduckLocked", "OldCharmLocked")),
        "Depot Key": tuple("HorizonSinnoh_" + key + "Text" for key in
                           ("StorageKeyResult", "StorageKeyDone", "GalacticKeyLocked")),
    }
    for name, entries in quest_text.items():
        for label in entries:
            require(name in flatten_text(script_text(rom, ids[label])), f"{label} missing {name}")
    for gift, *_ in GIFTS:
        text = flatten_text(script_text(rom, ids[f"HorizonM97_{gift}CandyText"]))
        require("Rare Candy" in text and gift.replace("Rock", "Rock ") in text,
                gift + " duplicate gift text")
    # Search all linked text, including unnamed signs and words split across pages.
    folded = rom.translate(bytes.maketrans(dialogue_bytes("abcdefghijklmnopqrstuvwxyz") + b"\xfa\xfb\xfe",
                                          dialogue_bytes("ABCDEFGHIJKLMNOPQRSTUVWXYZ   ")))
    for obsolete in ("SECRETPOTION", "SECRET POTION", "STORAGE KEY"):
        require(dialogue_bytes(obsolete) not in folded, "Obsolete linked Key Item name " + obsolete)
    print("PASS four unique Key Item names at the original IDs and 12 quest messages")
    for resident in (1, 4):
        addr = ids[f"HorizonM85_SPEAR_PILLAR_Resident{resident}"]
        require(read(rom, "<BHH", addr) == (ids["SCR_OP_SETVAR"], 0x8004, 199)
                and struct.pack("<I", ids[f"HorizonM97_Peak{resident}"]) in read(rom, "<24s", addr)[0],
                "Spear Pillar resident ignores the debrief")
    for obsolete in ("HorizonM4_SyncSignal", "HorizonM4_SyncRAGEHide", "HorizonM4_SudowoodoSetHidden"):
        require(struct.pack("<I", ids[obsolete]) not in rom, f"Story flags still hide a static at {obsolete}")
    print("PASS resolved Spear Pillar advice and independent story and capture flags")

    labels = {key for key in ids if key.startswith("HorizonM97_") and key.endswith("Text")}
    labels.update(label for entries in quest_text.values() for label in entries)
    labels.update(f"{name}_Text_{key}" for name, rows in HOENN.items() for key in rows)
    labels.update("LilycoveCity_ContestLobby_Text_" + k for k in CONTEST)
    labels.update(("MoveRelearner_Text_AnythingElse", "HorizonM5_RageAgainText", "HorizonM5_RematchPrompt",
                   "HorizonWorld_FirstRewardText", "HorizonM4_Text_IndigoHall", "HorizonM2b_Text_ElderAdvice",
                   "HorizonM94_StatueText", "HorizonM94_PortalText", "HorizonM93_WingsDirections",
                   "HorizonSinnoh_GateRefusalText", "HorizonSinnoh_SpearPortalDirectionsText",
                   "HorizonM84_JOHTO_ROUTE31_Sign2_Text"))
    labels.update(f"HorizonM84_JOHTO_GOLDENROD_CITY_Sign{i}_Text" for i in (4, 5, 6, 10))
    labels.update(f"RivalsHouse_{floor}F_Text_{key}" for floor, key in
                  ((1, "DoYouHavePokemon"), (1, "BrendanWhoAreYou"), (2, "BrendanWhoAreYou"), (2, "MayWhoAreYou")))
    widths = read(rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    sizes = {label: text_width(rom, widths, ids, label) for label in sorted(labels)}
    fallback = script_text(rom, ids["HorizonM5_FieldActionOnlyText"])
    require(fallback == dialogue_bytes("Your TM Case and PC are full.\n") + b"\xfd\x03"
            + dialogue_bytes(" is now a field action!"), "Incorrect HM fallback message")
    for item in range(ids["ITEM_HM01"], ids["ITEM_HM08"] + 1):
        ptr, = read(rom, "<I", ids["gItemsInfo"] + 48*item + 20)
        expanded = fallback.replace(b"\xfd\x03", script_text(rom, ptr))
        sizes[f"HM {item}"] = max(sum(widths[glyph] for glyph in row) for row in dialogue_lines(expanded))
    peak = max(sizes.values())
    require(peak <= 208 and world["regional_dialogue_max_px"] <= 208, f"Dialogue overflow at {max(sizes,key=sizes.get)}")
    print(f"PASS {len(labels)} regional texts and eight expanded HM notices, {peak}px peak")

    statics = {
        "HorizonM4_Rage": ("GYARADOS", 30), "HorizonM4_Sudowoodo": ("SUDOWOODO", 20),
        "HorizonKanto_Snorlax": ("SNORLAX", 50), "EventScript_BattleKecleon": ("KECLEON", 30),
        "Route120_EventScript_StevenBattleKecleon": ("KECLEON", 30),
        **{f"HorizonM4_Electrode{i}": ("ELECTRODE", 30) for i in range(1, 7)},
        **{f"AquaHideout_B1F_EventScript_Electrode{i}": ("ELECTRODE", 30) for i in (1, 2)},
        **{f"NewMauville_Inside_EventScript_Voltorb{i}": ("VOLTORB", 25) for i in (1, 2, 3)},
    }
    for label, (species, floor) in (*statics.items(), (None, ("SUDOWOODO", 40))):
        values = (ids["SPECIES_"+species], floor, 0, 65)
        pattern = b"".join(struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x8004+i, v) for i, v in enumerate(values))
        pattern += struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_HorizonM5_PrepareLegendaryBattle"])
        start = ids[label] - 0x8000000 if label else 0
        require(pattern in (rom[start:start+200] if label else rom), f"Missing Model B battle {label or 'Frontier'}")
    audit_rematches(rom, ids)
    print(f"PASS {len(statics)+1} Model B story battle preparations and eight Hoenn Gym rematch prompts")


def services(rom, ids, out):
    from gba_m3_verify import A, B, DOWN, LEFT, UP, HOENN, JOHTO, KANTO
    from gba_m5_verify import WorldMapGame, GUEST_HOUSES
    from gba_m8_verify import picture
    from gba_m86_verify import cartridge
    from gba_m2b_verify import unpack_mon

    with cartridge(rom, ids, out, "services", WorldMapGame) as (game, shot, _):
        setup_career(game)
        for badges, target, name, x in (
            (0, 5, "JOHTO_VIOLET_CITY_MART", 4), (1, 9, "CERULEAN_CITY_MART", 4),
            (2, 13, "SINNOH_SANDGEM_TOWN_MART", 3), (4, 21, "SINNOH_FIGHT_AREA_MART", 3),
            (6, 29, "JOHTO_VIOLET_CITY_MART", 4), (8, 37, "SINNOH_FIGHT_AREA_MART", 3),
        ):
            game.grant_campaign_badges(KANTO, badges // 2)
            game.grant_campaign_badges(JOHTO, badges - badges // 2)
            game.at(("MAP_" + name, x, 3, LEFT))
            game.gba.press(A)
            game.wait(lambda: game.task("Task_ShopMenu") is not None, f"{name} shop", 1500)
            require(game.read("sMartInfo", offset=8) == ids[f"HorizonM5_Stock{target}"], f"{name} tier {target}")
            game.gba.press(A)
            game.wait(lambda: game.task("Task_BuyMenu") is not None, f"{name} stock", 2100)
            game.gba.step(45)
            picture(shot, out, f"mart-{badges}-{name}")
            game.wait(lambda: game.task("Task_ShopMenu") is not None, "close stock", 2400, B)
            game.wait(game.field_control, "leave shop", 1800, B)
            game.gba.step(30)
            print("PASS Mart", name, badges, "badges", game.read("sMartInfo", 16, 12), "items")

        for index, (name, x, y, facing) in enumerate((
            ("JOHTO_BLACKTHORN_CITY_MOVE_REMINDER_HOUSE", 7, 5, UP),
            ("FALLARBOR_TOWN_MOVE_RELEARNERS_HOUSE", 4, 5, UP),
            ("CERULEAN_CITY_HOUSE4", 6, 3, LEFT), ("SINNOH_PASTORIA_CITY_EAST_HOUSE", 7, 3, UP),
        )):
            game.at(("MAP_" + name, x, y, facing))
            game.set_fixture_moves((58, 0, 0, 0))
            before, cash = unpack_mon(game.party())[-1], game.money()
            game.gba.press(A)
            game.wait(lambda: game.task("Task_HandleScrollingMultichoiceInput") is not None, name+" menu", 1600)
            game.gba.step(45)
            picture(shot, out, "reminder-" + name)
            game.menu(index % 2, name)
            game.choose_storage_party_lead()
            game.wait(lambda: game.task("Task_MoveRelearner_HandleInput") is not None, name+" list", 2400, A)
            game.gba.step(20)
            game.wait(lambda: unpack_mon(game.party())[-1] != before, name+" lesson", 3600, A)
            game.wait(lambda: game.task("Task_HandleScrollingMultichoiceInput") is not None, "return to menu", 3000, A)
            game.wait(game.field_control, "exit reminder", 1200, B)
            game.gba.step(30)
            require(game.money() == cash, name+" charged money")
            print("PASS free", ("level-up", "egg")[index % 2], name)

        for name, x, y, facing, bike in (("CERULEAN_CITY_BIKE_SHOP", 10, 3, LEFT, "MACH_BIKE"),
                                         ("SINNOH_CYCLE_SHOP", 8, 4, UP, "ACRO_BIKE")):
            game.at(("MAP_"+name, x, y, facing))
            game.gba.press(A)
            game.yes(name+" bicycle", advance=True)
            game.settle("Bike exchange")
            require(game.item_count(ids["POCKET_KEY_ITEMS"], ids["ITEM_"+bike]) == 1, name+" bike")
            print("PASS bicycle", name, bike)

        for name, x, y, facing in (("JOHTO_GOLDENROD_CITY", 29, 31, DOWN), ("LAVENDER_TOWN_HOUSE2", 4, 5, UP),
                                   ("SINNOH_ETERNA_CITY_CONDOMINIUMS_1F", 0, 3, UP)):
            game.at(("MAP_"+name, x, y, facing))
            # The Goldenrod Name Rater paces on the path north of the Game Corner.
            game.wait(lambda: game.message_is("SlateportCity_NameRatersHouse_Text_PleasedToRateMonNickname"),
                      name+" Name Rater", 3600, A)
            game.yes("choose a nickname", advance=True)
            game.wait(lambda: game.task("Task_PokeStorageMain") is not None, name+" Pokémon picker", 2400, A)
            game.gba.step(45)
            picture(shot, out, "rater-"+name)
            game.wait(game.field_control, name+" cancel rating", 3600, B)
            print("PASS Name Rater", name)

        # A diagnostic second party member goes through the native deposit
        # special. Talk to all three regional counters, withdraw exactly once.
        game.write(ids["gParties"]+100, game.party())
        game.write(ids["gPartiesCount"], b"\x02")
        game.run_fixture(struct.pack("<BHHBH", ids["SCR_OP_SETVAR"], 0x8004, 1, ids["SCR_OP_SPECIAL"],
                                     ids["SPECIAL_StoreSelectedPokemonInDaycare"]))
        require(game.read("gPartiesCount", 8) == 1, "Day Care deposit")
        for name, x, y in (("JOHTO_ROUTE34_DAY_CARE", 7, 7), ("ROUTE5_POKEMON_DAY_CARE", 4, 5),
                           ("SINNOH_POKEMON_DAY_CARE", 2, 5)):
            game.at(("MAP_"+name, x, y, UP))
            game.gba.press(A)
            game.wait(lambda: game.message_is("Route117_PokemonDayCare_Text_GoodToSeeYou"), name+" deposit", 3600, A)
            game.yes("decline second deposit", accept=False, advance=True)
            game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "withdrawal offer", 1800)
            game.gba.step(25)
            picture(shot, out, "day-care-"+name)
            take = name.startswith("SINNOH")
            game.gba.press(A if take else B)
            if take:
                game.yes("pay fee", advance=True)
            game.settle("Day Care exit", 3000)
            require(game.read("gPartiesCount", 8) == 1 + take, name+" duplicate or missing deposit")
            print("PASS shared Day Care", name)
        game.run_fixture(struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_GetDaycareState"]))
        require(game.read("gSpecialVar_Result", 16) == 0, "Day Care still occupied")

        game.campaign_flag(JOHTO, 212, True)
        game.set_qualifications(0)
        game.at(GUEST_HOUSES[JOHTO])
        game.gba.press(A)
        game.wait(lambda: game.literal_message_is("HorizonM5_Text_GuestChampion"), "Indigo recognition", 1500)
        game.gba.step(150)
        picture(shot, out, "indigo-champion")
        require(game.record()[13] == 0, "Indigo granted Red qualification")
        print("PASS Indigo Champion recognition with Red outstanding")
        game.yes("close host offer", accept=False, advance=True)
        game.settle("decline travel")
        # A first win with the TM already delivered. No Match Call roll or
        # walking between rematches. The second invitation must advance the team.
        game.at(("MAP_RUSTBORO_CITY_GYM", 5, 3, UP))
        game.run_fixture(struct.pack("<BHBH", ids["SCR_OP_SETTRAINERFLAG"], 265, ids["SCR_OP_SETFLAG"], 0xA5))
        game.grant_campaign_badges(HOENN, 1)
        for stage in (770, 771):
            game.battle("Roxanne rematch", stage, double=True, intro="HorizonM5_RematchPrompt")
            print("PASS consecutive Roxanne double rematch", stage)
        wattson(game)
    return True


def wattson(game):
    from gba_m3_verify import A, HOENN, UP

    ids = game.symbols
    gym = ("MAP_MAUVILLE_CITY_GYM", 5, 3, UP)
    city = ("MAP_MAUVILLE_CITY", 29, 10, UP)
    game.grant_campaign_badges(HOENN, 5)
    game.at(gym, struct.pack("<BHBHBH", ids["SCR_OP_SETTRAINERFLAG"], 267,
                             ids["SCR_OP_SETFLAG"], 0x4F2, ids["SCR_OP_CLEARFLAG"], 0x391))
    game.talk("MauvilleCity_Gym_Text_ExplainShockWave", forbidden="HorizonM5_RematchPrompt")
    require(event_flag(game, 0xA7) and game.item_count(ids["POCKET_TM_HM"], ids["ITEM_TM_SHOCK_WAVE"]) == 1,
            "Wattson skipped the outstanding Shock Wave")
    # Move Wattson outdoors, accept the quest, then stage the generator shutdown.
    game.at(city, struct.pack("<BHBH", ids["SCR_OP_CLEARFLAG"], 0x390, ids["SCR_OP_SETFLAG"], 0x391))
    game.talk("MauvilleCity_Text_WattsonWontBeChallenge")
    require(event_flag(game, 0xD0) and game.item_count(ids["POCKET_KEY_ITEMS"], ids["ITEM_BASEMENT_KEY"]) == 1,
            "Missing Basement Key")
    game.at(city, struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x40BA, 2))
    game.talk("MauvilleCity_Text_WattsonYoungTakeCharge")
    require(event_flag(game, 0xD1) and game.item_count(ids["POCKET_TM_HM"], ids["ITEM_TM_THUNDERBOLT"]) == 1,
            "Missing Thunderbolt")
    game.warp(*city[:3])  # Native OnTransition sends Wattson back to his Gym.
    game.at(gym)
    require(game.save_variable(0x40BA) == 2 and not event_flag(game, 0x391), "Wattson did not return")
    game.gba.press(A)
    game.yes("decline Wattson rematch", accept=False)
    game.wait(lambda: game.literal_message_is("MauvilleCity_Gym_Text_WattsonGoForthAndEndeavor"),
              "completed New Mauville dialogue", 900)
    game.settle("Wattson decline")
    print("PASS Shock Wave, Basement Key, Thunderbolt and Wattson's completed quest dialogue on decline")
    for stage in (778, 779):
        game.battle("Wattson rematch", stage, double=True, intro="HorizonM5_RematchPrompt")
        print("PASS consecutive post-Thunderbolt Wattson double rematch", stage)


def wall_map(rom, ids, out, region, spot):
    from gba_m3_verify import A, UP
    from gba_m5_verify import WorldMapGame, atlas_text
    from gba_m8_verify import picture
    from gba_m86_verify import cartridge

    with cartridge(rom, ids, out, "wall-"+region, WorldMapGame) as (game, shot, _):
        setup_career(game)
        game.at((*spot, UP))
        game.write(ids["gStringVar4"], bytes(150))
        game.gba.press(A)
        game.wait(lambda: atlas_text(region) in game.gba.read(ids["gStringVar4"], 150), region+" wall map", 900)
        game.gba.step(145)
        picture(shot, out, "wall-"+region)
        print("PASS wall map", region, spot[0])
    return True


def red_gyarados(rom, ids, maps, out):
    from gba_m2b_verify import unpack_mon
    from gba_m3_verify import A, JOHTO
    from gba_m5_verify import WorldMapGame
    from gba_m8_verify import picture
    from gba_m86_verify import cartridge
    from gba_m9_verify import CAUGHT, WON, escape_or_catch

    lake = "MAP_JOHTO_LAKE_OF_RAGE"
    actor = maps.rows(lake)[0][0]
    with cartridge(rom, ids, out, "gyarados", WorldMapGame) as (game, shot, _):
        setup_career(game)
        stage_badges(game, high=True)
        for finish in (WON, CAUGHT):
            game.prepare_campaign_party()
            game.repel_warp(lake, 32, 35)
            travel(game, maps, adjacent=actor[2:4], surf=True)
            require(game.object_tile(actor[0]) == actor[2:4], "Gyarados missing from lake")
            game.gba.press(A)
            game.wait(lambda: game.callback("CB2_InitBattle"), "Gyarados battle", 3600, A)
            game.wait(lambda: game.read("gBattle_BG0_Y", 16) == 160, "battle menu", 4800, A)
            mon = game.party(0, enemy=True)
            pid, ot, _, _, _, species, _ = unpack_mon(mon)
            value = (pid >> 16) ^ (pid & 65535) ^ (ot >> 16) ^ (ot & 65535)
            require((species, mon[84]) == (130, 65) and (value < 8) ^ bool(mon[31] & 0x40),
                    "Expected the scaled shiny Gyarados")
            picture(shot, out, f"red-gyarados-{finish}")
            escape_or_catch(game, finish)
            game.settle("Gyarados return", 12000)
            require(game.read("gBattleOutcome", 8) == finish and game.flag(JOHTO, 206)
                    and event_flag(game, actor[-1]) == (finish == CAUGHT)
                    and game.object_tile(actor[0]) is None, "Gyarados story/capture state")
            game.repel_warp("MAP_JOHTO_VIOLET_CITY_MART", 4, 3)
        game.repel_warp(lake, 32, 35)
        require(game.object_tile(actor[0]) is None, "Caught Gyarados returned")
        print("PASS shiny Gyarados Lv.65 KO, story progress, shiny respawn, capture and retirement")
    return True


def recapture(game, shot, out, label):
    from gba_m96_visual_audit import PNG_SIZE, image_sanity, write_rgb_png

    folder = out / "recaptures"
    folder.mkdir(exist_ok=True)
    # Include the settled view after the location banner has slid away.
    for i, frames in enumerate((16, 16, 200)):
        game.gba.step(frames)
        require(game.field_control() and game.field_state()["settled"], label+" field unsettled")
        path = folder / f"{label}-{i+1}.png"
        write_rgb_png(path, PNG_SIZE, shot().resize(PNG_SIZE, resample=0).tobytes())
        image_sanity(path)


def extra_passages(game, shot, maps, out):
    from gba_m3_verify import UP

    for label, src, dst, start, door, approach in (
        ("floaroma", "SINNOH_FLOAROMA_TOWN", "SINNOH_FLOAROMA_MEADOW", (4, 5), (4, 2), None),
        ("gatehouse", "JOHTO_VICTORY_ROAD_GATEHOUSE", "JOHTO_VICTORY_ROAD_1F", (11, 18), (11, 1), None),
        ("ssanne", "SSANNE_EXTERIOR", "SSANNE_1F_CORRIDOR", (32, 6), (32, 14), (32, 13)),
        ("spear", "SINNOH_SPEAR_PILLAR", "SINNOH_MT_CORONET_6F", (14, 48), (14, 49), (14, 48)),
        ("route23", "ROUTE23", "JOHTO_VICTORY_ROAD_GATEHOUSE", (8, 152), (8, 153), (8, 152)),
    ):
        src, dst = "MAP_" + src, "MAP_" + dst
        game.repel_warp(src, *start)
        recapture(game, shot, out, label)
        if label == "gatehouse":
            travel(game, maps, goal=(11, 9))
            recapture(game, shot, out, "gatehouse-crossroads")
        walk_portal(game, maps, src, dst, point=door)
        if approach:
            warp = struct.unpack("<BBbxhh", game.gba.read(game.blocks()[0]+0x24, 8))
            require(warp == (*divmod(maps.ids[src], 256), -1, *approach), f"{src} escape warp {warp}")
        print("PASS passage", label, game.tile(), "escape", approach)
    for label, name, x, y in (
        ("route208-hearthome", "SINNOH_ROUTE_208", 67, 26),
        ("route222-sunyshore", "SINNOH_ROUTE_222", 89, 22),
        ("sunyshore-route222", "SINNOH_SUNYSHORE_CITY", 4, 47),
        ("eusine", "JOHTO_BURNED_TOWER_B1F", 16, 16),
    ):
        game.at(("MAP_"+name, x, y, UP))
        if label == "eusine":
            game.visible_actor(4, (16, 15))
        recapture(game, shot, out, label)
        print("PASS 3x", label, game.tile())


def steven(game, shot, out, *, full_pc=False):
    from gba_m3_verify import A, UP
    from gba_m5_verify import dialogue_bytes, encoded
    from gba_m8_verify import capture_pages, picture

    ids = game.symbols
    discs = [*range(ids["ITEM_TM01"], ids["ITEM_TM01"]+57), *range(ids["ITEM_HM01"], ids["ITEM_HM08"])]

    def pocket():
        slots = game.read("gBagPockets", offset=8 * ids["POCKET_TM_HM"])
        return {item for item, in struct.iter_unpack("<H2x", game.gba.read(slots, 64*4))}

    for i in range(0, len(discs), 8):
        game.run_fixture(b"".join(struct.pack("<BHH", ids["SCR_OP_ADDITEM"], item, 1) for item in discs[i:i+8]))
    require(pocket() == set(discs) and not game.record()[404] & 128, "Expected 57 TMs, 7 HMs and no Dive")
    game.at(("MAP_MOSSDEEP_CITY_STEVENS_HOUSE", 6, 6, UP),
            struct.pack("<BHHBH", ids["SCR_OP_SETVAR"], 0x40C6, 2, ids["SCR_OP_CLEARFLAG"], 0x3C7))
    block, _ = game.blocks()
    pc = block + 0x498
    if full_pc:
        contents = struct.pack("<HH", ids["ITEM_POTION"], 99) * 50
        game.write(pc, contents)
    game.gba.press(A)
    dive = dialogue_bytes("HM") + encoded("08")
    capture_pages(game, shot, out, "steven-dive-retry", "HorizonM5_RetryHM")
    require(not event_flag(game, 0x7B), "Dive granted before Steven's retry dialogue")
    game.gba.press(A)
    if full_pc:
        # After the reminder, a full PC must produce the field-only notice.
        capture_pages(game, shot, out, "steven-dive-field-only", "HorizonM5_FieldActionOnlyText")
        expected = dialogue_bytes("Your TM Case and PC are full.\n") + dive + dialogue_bytes(" is now a field action!")
        require(game.gba.read(ids["gStringVar4"], len(expected)+1) == expected + b"\xff", "Incorrect Dive notice")

    announced_disc = False

    def received():
        nonlocal announced_disc
        text = game.gba.read(ids["gStringVar4"], 100).split(b"\xff", 1)[0]
        announced_disc |= dialogue_bytes("put away the ") + dive in text
        return event_flag(game, 0x7B)

    game.wait(received, "Steven's Dive receipt", 2400, A)
    require(announced_disc == (not full_pc), "Steven's pocket message disagrees with physical delivery")
    if not full_pc:
        picture(shot, out, "steven-dive")
    game.settle("Steven's release", 2400)
    if full_pc:
        require(game.record()[404] & 128 and pocket() == set(discs) and game.gba.read(pc, 200) == contents,
                "Field-only Dive lost access or changed a full store")
        game.talk("MossdeepCity_StevensHouse_Text_UnderwateCavernBetweenMossdeepSootopolis",
                  forbidden="HorizonM5_FieldActionOnlyText")
        print("PASS Steven registered HM08 as a field action, preserved 64 discs and 50 PC slots, and released control")
        return
    require(game.record()[404] & 128 and pocket() == (set(discs[1:]) | {ids["ITEM_HM08"]}),
            "Dive disc or D022 missing after Steven")
    require(ids["ITEM_TM01"] in {item for item, in struct.iter_unpack("<H2x", game.gba.read(pc, 200))},
            "TM01 missing from PC")
    print("PASS Steven granted Dive at 64/64 and archived TM01")


def duplicate_gifts(rom, ids, out, actors):
    from gba_m3_verify import A, KANTO, PROFESSORS
    from gba_m5_verify import WorldMapGame
    from gba_m8_verify import capture_pages
    from gba_m86_verify import cartridge

    with cartridge(rom, ids, out, "full-pc", WorldMapGame) as (game, shot, _):
        setup_career(game)
        steven(game, shot, out, full_pc=True)  # The seven HMs already include Fly.
        game.run_fixture(struct.pack("<BHH", ids["SCR_OP_ADDITEM"], ids["ITEM_HORIZON_ROCK_CLIMB"], 1))
        game.grant_campaign_badges(KANTO, 8)
        for gift, action, *_ in GIFTS:
            receipt = 184 + min(action, 7)
            if gift == "RockClimb":
                game.at(PROFESSORS[KANTO])
            else:
                game.campaign_actor(actors[gift])
            candy = ids["POCKET_ITEMS"], ids["ITEM_RARE_CANDY"]
            before = game.item_count(*candy)
            require(struct.unpack_from("<H", game.record(), 404)[0] & (1 << action) and not game.flag(KANTO, receipt),
                    gift + " must be known before the first Kanto handoff")
            label = f"HorizonM97_{gift}CandyText"
            game.gba.press(A)
            capture_pages(game, shot, out, "duplicate-" + gift, label, key=A)
            require(game.literal_message_is(label), gift + " duplicate did not show the Rare Candy dialogue")
            require(not game.flag(KANTO, receipt) and game.item_count(*candy) == before,
                    gift + " duplicate paid before the offer")
            game.settle(gift + " duplicate handoff")
            require(game.flag(KANTO, receipt) and game.item_count(*candy) == before + 1,
                    gift + " duplicate did not deliver one candy and set its receipt")
            game.talk(f"HorizonKanto_Text_{gift}Done", forbidden=label)
            require(game.item_count(*candy) == before + 1, gift + " duplicate paid twice")
            print("PASS Kanto duplicate", gift, "Rare Candy dialogue, single award and revisit")
    return True


def hall_save(game, shot, private, out, label):
    from gba_m3_verify import A
    from gba_m8_verify import picture

    game.wait(lambda: game.callback("CB2_DoHallOfFameScreen"), label+" Hall entry", 2400, A)
    require(bool(game.read("gHasHallOfFameRecords", 8)) == (label == "Hoenn"), label+" prior history")
    game.wait(lambda: game.task("Task_Hof_DisplayPlayer") is not None, label+" Hall save", 10000, A)
    game.gba.step(120)
    picture(shot, out, label+"-hall")
    return private.with_suffix(".sav").read_bytes()


def start_script(game, address):
    # These entry points change the main callback and cannot use run_fixture,
    # which waits for field control to return.
    require(game.field_control() and game.read("sGlobalScriptContextStatus", 8) == 2, "Script still active")
    game.write(game.symbols["sGlobalScriptContext"], struct.pack("<BB2xII", 0, 1, 0, address))
    game.write(game.symbols["sGlobalScriptContextStatus"], b"\0")


def hall_pc(rom, ids, out, flash):
    from gba_m3_verify import A, DOWN
    from gba_m5_verify import WorldMapGame
    from gba_m8_verify import picture
    from gba_m86_verify import cartridge
    from gba_save_restart_test import Game

    with cartridge(rom, ids, out, "hall-pc", WorldMapGame, flash=flash) as (game, shot, _):
        Game.continue_game(game)
        require(not event_flag(game, 0x864), "Hoenn should still be uncleared")
        start_script(game, ids["EventScript_PCMainMenu"])
        game.wait(lambda: game.task("Task_HandleMultichoiceInput") is not None, "PC menu", 900)
        game.gba.step(20)
        picture(shot, out, "sinnoh-pc-menu")
        game.gba.press(DOWN)
        game.gba.press(DOWN)
        game.gba.press(A)
        game.wait(lambda: game.task("Task_HofPC_HandleInput") is not None, "Sinnoh team in PC", 2400)
        game.gba.step(30)
        picture(shot, out, "sinnoh-pc-team")
    return True


def hall_continue(rom, ids, out, flash):
    from gba_m3_verify import SINNOH
    from gba_save_restart_test import Game
    from gba_m5_verify import WorldMapGame
    from gba_m86_verify import cartridge

    with cartridge(rom, ids, out, "hoenn", WorldMapGame, flash=flash) as (game, shot, private):
        Game.continue_game(game)
        require(game.flag(SINNOH, 203) and not event_flag(game, 0x864), "Expected only Sinnoh Hall on Continue")
        # Invoke the same GameClear special as the Hoenn Hall.
        scratch = ids["gStringVar4"] + 512
        game.write(scratch, struct.pack("<BHB", ids["SCR_OP_SPECIAL"], ids["SPECIAL_GameClear"], ids["SCR_OP_WAITSTATE"]))
        start_script(game, scratch)
        after = hall_save(game, shot, private, out, "Hoenn")
        # Sector 28 starts with 6 x 24-byte HallofFameMon records per team.
        start, size = 28*4096, 6*24
        first = flash[start:start+size]
        require(any(first) and not any(flash[start+size:start+2*size]), "Expected exactly one Sinnoh team")
        require(after[start:start+size] == first and any(after[start+size:start+2*size]),
                "Hoenn did not append to the Sinnoh Hall")
    return True


def select_handoffs(rom, ids, out):
    from gba_m3_verify import A, UP
    from gba_m5_verify import WorldMapGame
    from gba_m86_verify import cartridge

    with cartridge(rom, ids, out, "select-handoffs", WorldMapGame) as (game, _, _):
        setup_career(game)
        pocket = ids["POCKET_KEY_ITEMS"]
        registered_offset = 0x496  # SaveBlock1.registeredItem (u16)

        def registered():
            return game.gba.read16(game.gba.core, game.blocks()[0] + registered_offset)

        def register(item):
            game.run_fixture(struct.pack("<BHH", ids["SCR_OP_ADDITEM"], item, 1))
            require(game.item_count(pocket, item) == 1, f"Missing Key Item {item}")
            game.write(game.blocks()[0] + registered_offset, struct.pack("<H", item))
            require(registered() == item, f"Could not register Key Item {item}")

        game.at(("MAP_ABANDONED_SHIP_CORRIDORS_B1F", 11, 5, UP))
        key = ids["ITEM_STORAGE_KEY"]
        register(key)
        require(not event_flag(game, 0xEF), "Ship door already unlocked")  # FLAG_USED_STORAGE_KEY
        game.gba.press(A)
        game.wait(lambda: event_flag(game, 0xEF) and game.field_control(), "Ship Key unlock", 1500, A)
        require(game.item_count(pocket, key) == 0, "Door did not consume the Ship Key")
        require(registered() == 0, f"SELECT after Ship Key removal: {registered()}")
        game.gba.step(30)
        game.gba.step(30, UP)
        game.wait(lambda: game.map_is("MAP_ABANDONED_SHIP_ROOM_B1F") and game.field_control(),
                  "walk through the unlocked storage door", 900)
        require(registered() == 0, "Ship Key registration returned on transition")
        print("PASS Ship Key clears SELECT at unlock and stays clear inside the storage room")

        game.at(("MAP_MAUVILLE_CITY_BIKE_SHOP", 2, 6, UP))
        mach, acro = ids["ITEM_MACH_BIKE"], ids["ITEM_ACRO_BIKE"]
        register(mach)
        for old, new in ((mach, acro), (acro, mach)):
            game.gba.press(A)
            game.yes("Rydel bike exchange", advance=True)
            game.settle("Rydel releases control")
            require(game.item_count(pocket, old) == 0 and game.item_count(pocket, new) == 1
                    and registered() == new, f"Rydel failed to switch SELECT from {old} to {new}")
        print("PASS Rydel swaps SELECT from Mach to Acro and back in Mauville")
    return True


def key_gifts(rom, ids, out):
    from gba_m3_verify import A, RIGHT
    from gba_m5_verify import WorldMapGame
    from gba_m8_verify import picture
    from gba_m86_verify import cartridge

    with cartridge(rom, ids, out, "gifts", WorldMapGame) as (game, shot, _):
        setup_career(game)

        def keys():
            slots = game.read("gBagPockets", offset=8 * ids["POCKET_KEY_ITEMS"])
            return [item for item, in struct.iter_unpack("<H2x", game.gba.read(slots, 30*4))]

        def gym_exit(initial):
            # Use the Gym door so that OnTransition must rearm the interrupted
            # event itself when we return from Slateport.
            group, number = divmod(ids["MAP_LAVARIDGE_TOWN"], 256)
            script = struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x4053, 1) if initial else b""
            script += struct.pack("<BBBBhhB", ids["SCR_OP_WARP"], group, number, 255, 5, 15, ids["SCR_OP_WAITSTATE"])
            scratch = ids["gStringVar4"] + 512
            game.write(scratch, script)
            start_script(game, scratch)
            game.gba.step(500)
            picture(shot, out, "goggles-full" if initial else "goggles-retry")
            game.wait(game.field_control, "Rival's Go-Goggles scene", 2500, A)

        excluded = {ids["ITEM_"+i] for i in ("POWDER_JAR", "DEVON_SCOPE", "GO_GOGGLES", "MAGMA_EMBLEM", "BASEMENT_KEY")}
        items = [i for i in range(ids["ITEM_MACH_BIKE"], ids["ITEM_MAGMA_EMBLEM"]) if i not in excluded]
        for i in range(0, len(items), 8):
            game.run_fixture(b"".join(struct.pack("<BHH", ids["SCR_OP_ADDITEM"], item, 1) for item in items[i:i+8]))
        require(0 not in keys(), "Key Items fixture not full")
        for actor, flag in (("Route120_EventScript_StevenBattleKecleon", 0x11D),
                            ("MtPyre_Summit_EventScript_TeamAquaTrigger0", 0xD4)):
            start_script(game, ids[actor])
            game.gba.step(50)
            picture(shot, out, actor)
            game.wait(game.field_control, actor, 600, A)
            require(not event_flag(game, flag) and 0 not in keys(), actor+" advanced on failure")
            print("PASS Key Items 30/30", actor)
        gym_exit(True)
        require(not event_flag(game, 0xDD) and ids["ITEM_GO_GOGGLES"] not in keys(), "Premature Go-Goggles receipt")
        game.at(("MAP_SLATEPORT_CITY", 10, 37, RIGHT))
        game.gba.press(A)
        game.gba.step(60)
        game.wait(game.field_control, "Powder Jar refusal", 1800, A)
        require(not event_flag(game, 0x151) and ids["ITEM_POWDER_JAR"] not in keys(), "Premature Powder Jar receipt")
        game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids["ITEM_OLD_ROD"], 1))
        game.gba.press(A)
        game.wait(lambda: event_flag(game, 0x151), "Powder Jar retry", 1800, A)
        game.wait(game.field_control, "Clerk released", 900, A)
        require(ids["ITEM_POWDER_JAR"] in keys(), "Missing Powder Jar")
        print("PASS Powder Jar retry")
        game.run_fixture(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids["ITEM_SUPER_ROD"], 1))
        gym_exit(False)
        require(event_flag(game, 0xDD) and ids["ITEM_GO_GOGGLES"] in keys(), "No Go-Goggles on retry")
        print("PASS Go-Goggles retry")
    return True


def charts(rom, ids, out):
    from gba_m3_verify import A
    from gba_m5_verify import HALL, MENU_POKENAV, PLAZA, WorldMapGame, atlas_text, stadium
    from gba_m8_verify import picture
    from gba_m86_verify import cartridge

    ids = dict(ids)
    for callback in ("GetRegionMapCallback", "GetMenuHandlerCallback"):
        ids[callback] &= ~1
    with cartridge(rom, ids, out, "charts", WorldMapGame) as (game, shot, _):
        setup_career(game)
        stage_badges(game, high=True)
        game.run_fixture(struct.pack("<BH", ids["SCR_OP_SETFLAG"], 0x862))  # PokéNav
        data = rom.read_bytes()
        for name, pos, section, label in (
            ("MAP_JOHTO_MT_SILVER_SUMMIT", (10, 12), 0x1A3, "MT. SILVER"),
            ("MAP_ARTISAN_CAVE_1F", (10, 16), 58, "BATTLE FRONTIER"),
        ):
            game.warp(name, *pos)
            game.open_pokenav_map()
            expected = read(data, "<2B", ids["gRegionMapEntries"] + section*8)
            require(game.regional_cursor_cell() == expected and game.regional_name() == atlas_text(label),
                    f"{name} cursor {game.regional_cursor_cell()} instead of {expected} ({label})")
            picture(shot, out, name)
            game.close_pokenav_map()
            print("PASS PokéNav", label)
        for name, pos in ((PLAZA, stadium.PLAZA_PIER), (HALL, (7, 9))):
            game.warp(name, *pos)
            game.open_start_action(MENU_POKENAV)
            game.gba.step(140)
            game.gba.press(A)
            game.map_screen()
            require(game.read("sWorldMapLandmark", 8) == 5, name + " should highlight the Stadium")
            picture(shot, out, name)
            game.close_pokenav_map()
            print("PASS PokéNav", name)
    return True


def live(rom, ids, maps, out, actors):
    from gba_m3_verify import A, JOHTO, UP
    from gba_m4_kanto_verify import fresh_process, symbols
    from gba_m56_playtest import _set_hzsv_story_flag
    from gba_m8_verify import picture
    from gba_m5_verify import WorldMapGame
    from gba_m86_verify import cartridge
    from gba_m94a_verify import progress
    from gba_m94b_verify import cross

    ids = symbols(rom) | ids
    out.mkdir(parents=True, exist_ok=True)
    require(fresh_process(select_handoffs, rom, ids, out), "SELECT handoffs")
    require(fresh_process(services, rom, ids, out), "Regional services")
    require(fresh_process(duplicate_gifts, rom, ids, out, actors), "Full PC and Kanto duplicate gifts")
    for region, spot in (
        ("JOHTO", ("MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_1F", 13, 2)),
        ("KANTO", ("MAP_CERULEAN_CITY_POKEMON_CENTER_1F", 13, 2)),
        ("HOENN", ("MAP_LITTLEROOT_TOWN_MAYS_HOUSE_2F", 6, 2)),
        ("SINNOH", ("MAP_SINNOH_SOLACEON_TOWN_POKECENTER_1F", 12, 2)),
    ):
        require(fresh_process(wall_map, rom, ids, out, region, spot), region+" wall map")
    require(fresh_process(red_gyarados, rom, ids, maps, out), "Gyarados")
    with cartridge(rom, ids, out, "passages", WorldMapGame) as (game, shot, private):
        setup_career(game)
        stage_badges(game, high=True)
        game.set_qualifications(0)
        progress(game, 132, 134, 135, 136, 137, 138, 159, 175, 198, 199, 200)
        _set_hzsv_story_flag(game, JOHTO, 200)
        extra_passages(game, shot, maps, out)
        for label, src, dst, start, door in (
            ("windworks", "SINNOH_VALLEY_WINDWORKS_OUTSIDE", "SINNOH_VALLEY_WINDWORKS_BUILDING", (21, 81), (21, 79)),
            ("pastoria", "SINNOH_PASTORIA_CITY", "SINNOH_PASTORIA_CITY_GYM", (15, 28), (15, 26)),
            ("burned", "JOHTO_BURNED_TOWER_1F", "JOHTO_BURNED_TOWER_B1F", (17, 12), (24, 10)),
        ):
            game.repel_warp("MAP_"+src, *start)
            game.gba.step(32)
            recapture(game, shot, out, label+"-approach")
            walk_portal(game, maps, "MAP_"+src, "MAP_"+dst, point=door)
            game.gba.step(32)
            picture(shot, out, label+"-inside")
            print("PASS passage", label, game.tile())
        game.repel_warp("MAP_SINNOH_ROUTE229", 17, 1)
        travel(game, maps, goal=(17, 0))
        recapture(game, shot, out, "row-89")
        cross(game, maps, "Route229", "Route228", (17, 0))
        recapture(game, shot, out, "route228")
        print("PASS Route 229 to 228", game.tile())
        steven(game, shot, out)
        game.at(("MAP_SINNOH_POKEMON_LEAGUE_HALL_OF_FAME", 7, 7, UP),
                struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x40DC, 0x8105))
        game.gba.press(A)
        flash = hall_save(game, shot, private, out, "Sinnoh")
    require(fresh_process(hall_pc, rom, ids, out, flash), "Sinnoh Hall PC")
    print("PASS Sinnoh PC Hall before Hoenn")
    require(fresh_process(hall_continue, rom, ids, out, flash), "Second Hall record")
    print("PASS Sinnoh to Hoenn Hall across cold Continue")
    require(fresh_process(charts, rom, ids, out), "PokéNav charts")
    require(fresh_process(key_gifts, rom, ids, out), "Hoenn Key Item gifts")


def goldenrod_continue(rom, ids, out, slug, saved):
    from gba_m5_verify import OBJECT_TEMPLATES_OFFSET, OBJECT_TEMPLATE_SIZE, WorldMapGame
    from gba_m86_verify import cartridge
    from gba_save_restart_test import Game

    flash, snapshot, party = saved
    with cartridge(rom, ids, out, slug, WorldMapGame, flash=flash) as (game, _, _):
        require(Game.continue_game(game) == snapshot, slug+" changed the career or position")
        require(game.gba.read(ids["gParties"], 600) == party, slug+" changed the party")
        block, _ = game.blocks()
        second = (7, 17, 36, 2) if "HorizonM14_JOHTO_GOLDENROD_CITY_7" in ids else (7, 18, 35, 8)
        for local, x, y, movement in ((2, 46, 39, 8), second):
            address = block + OBJECT_TEMPLATES_OFFSET + OBJECT_TEMPLATE_SIZE*(local-1)
            actual = struct.unpack("<B3xhhxB", game.gba.read(address, 10))
            require(actual == (local, x, y, movement), f"{slug} resident {local}: {actual}")
    return True


def legacy(rom, ids, out, alpha_bundle=None, alpha12_bundle=None, alpha13_bundle=None, alpha14_bundle=None, alpha15_bundle=None):
    from gba_m3_verify import REGIONS
    from gba_m4_kanto_verify import fresh_process, symbols
    from gba_m9_verify import GOLDENROD, LEGACY_10, LEGACY_11, RELEASE_SHA, write_johto_checkpoint
    from gba_m95_verify import cold_legacy, write_legacy

    current = symbols(rom) | ids
    releases = [(v, path, RELEASE_SHA[v]) for v, path in (("v1.0.0", LEGACY_10), ("v1.1.0", LEGACY_11))]
    for version, bundle in (("alpha-1.1.0", alpha_bundle), ("alpha-1.2.0", alpha12_bundle),
                            ("alpha-1.3.0", alpha13_bundle), ("alpha-1.4.0", alpha14_bundle),
                            ("alpha-1.5.0", alpha15_bundle)):
        if bundle:
            manifest = Path(__file__).resolve().parents[1] / f"config/release-{version}.json"
            alpha = json.loads(manifest.read_text())
            releases.append((alpha["version"], bundle, alpha["rom"]["sha256"]))
    for version, path, sha in releases:
        old, _, previous, _ = load_bundle(path, sha)
        previous = symbols(old) | previous
        for home, region in enumerate(REGIONS):
            writer, saved = fresh_process(write_legacy, old, previous, out, home, version)
            slug = f"{version}-{region.lower()}"
            fresh_process(cold_legacy, rom, current, out, slug, home, writer, saved)
            print("PASS cold Continue", slug)
        slug = f"{version}-goldenrod"
        saved = fresh_process(write_johto_checkpoint, old, previous, out, slug, GOLDENROD, (38, 39))
        require(fresh_process(goldenrod_continue, rom, current, out, slug, saved), slug)
        print("PASS cold Continue", slug)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path)
    parser.add_argument("--out-dir", type=Path, default=Path(".local/artifacts/m9_7/regressions/m97"))
    parser.add_argument("--static-only", action="store_true")
    parser.add_argument("--legacy", action="store_true", help="also load both release families in fresh processes")
    parser.add_argument("--alpha-bundle", type=Path, help="include the pinned alpha-1.1.0 build in --legacy")
    parser.add_argument("--alpha12-bundle", type=Path, help="include the pinned alpha-1.2.0 build in --legacy")
    parser.add_argument("--alpha13-bundle", type=Path, help="include the pinned alpha-1.3.0 build in --legacy")
    parser.add_argument("--alpha14-bundle", type=Path, help="include the pinned alpha-1.4.0 build in --legacy")
    parser.add_argument("--alpha15-bundle", type=Path, help="include the pinned alpha-1.5.0 build in --legacy")
    args = parser.parse_args()
    if (args.alpha_bundle or args.alpha12_bundle or args.alpha13_bundle or args.alpha14_bundle or args.alpha15_bundle) and (not args.legacy or args.static_only):
        parser.error("An alpha bundle requires a live --legacy run")
    rom, receipt, ids, maps = load_bundle(args.bundle or latest_bundle())
    audit(rom, receipt, ids, maps)
    if not args.static_only:
        live(rom, ids, maps, args.out_dir, receipt["conversion"]["m4_kanto"]["campaign"]["actors"])
        if args.legacy:
            legacy(rom, ids, args.out_dir, args.alpha_bundle, args.alpha12_bundle, args.alpha13_bundle, args.alpha14_bundle, args.alpha15_bundle)


if __name__ == "__main__":
    main()
