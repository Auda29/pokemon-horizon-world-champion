#!/usr/bin/env python3
"""Verify M5 field fixtures in the linked event tables and through live mGBA input."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
import struct
from pathlib import Path

from ds_to_gba.johto_living_m5 import EntranceReach, SIGN_FACING
from ds_to_gba.kanto_living_m5 import DIRECTIONS
from gba_m3_verify import A, B, DOWN, KANTO, LEFT, PROFESSORS, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import dialogue_bytes, dialogue_lines, require, verify_gold_master_warp_collision
from gba_m56_playtest import parse_all_elf_map_symbols
from gba_m8_verify import OpeningGame, capture_field_dialogue, picture
from gba_m83_verify import ROM_START, before_items, unpack
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge, script_text
from gba_m9_verify import linked_header_names, load_bundle
from gba_m95_verify import expected_topology, topology


# The reviewed M10.1 null templates, excluding Walda. These include native
# contest/Frontier slots, cutscene actors, fenced scenery, vehicles and
# puzzle pieces. Pin every local ID, graphic, coordinate and visibility flag
# instead of exempting an entire map or every actor with a hide flag.
NATIVE_NULL_SHA = "5766500dfdbb3b8b757cca6e49d40319a3d81dd5dfa86b307bf826402ef3b7ad"
# Native bedrooms, secret bases, contest and multiplayer rooms contain
# variable graphics or alternate casts. Pin their M10.1 slots separately:
# summing every template in these rooms counts mutually exclusive sprites.
NATIVE_CAST_SHA = "616d051704f318f64392b00f43f05d27fec9cd8cc13b20700739ceb218cd28f1"
GYM = "MAP_VERMILION_CITY_GYM"
ELM = "MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB"
ROWAN = "MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB"
OAK = "MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB"
LILY = "LilycoveCity_DepartmentStore_1F_Text_FloorNamesSign"
GUEST = "LittlerootTown_Text_PlayersHouse"
CONSOLE = "HorizonM2b_Text_Room"
PREFIX = "HorizonM102_"


def target(data, ids, address):
    """Follow adapter jumps so a sign can't hide a resident fallback."""
    visited = set()
    while address not in visited:
        visited.add(address)
        op, = unpack(data, "<B", address)
        if op != ids["SCR_OP_GOTO"]:
            return address
        address, = unpack(data, "<I", address + 1)
    raise ValueError(f"Cycle in field script at {address:#x}")


def widths(data, ids, fixtures):
    offset = ids["gFontNormalLatinGlyphWidths"] - ROM_START
    font = data[offset:offset + 256]
    labels = set(fixtures["text_labels"])
    require(labels == {s for s in ids if s.startswith(PREFIX) and s.endswith("_Text")},
            "Fixture receipt and linked text labels disagree")
    labels.update((GUEST, "LittlerootTown_Text_BirchSomethingToShowYouAtLab", CONSOLE, LILY))
    measured = {}
    for label in sorted(labels):
        text = script_text(data, ids[label])
        require(not {0xFC, 0xFD}.intersection(text), f"{label}: unmeasured control code")
        pixels = [sum(font[c] for c in line) for line in dialogue_lines(text)]
        require(0 < min(pixels) and max(pixels) <= 208, f"{label}: widths {pixels}")
        measured[label] = pixels
    require(dialogue_bytes("Your journey begins in New Bark") not in data, "Guest sees the old Johto introduction")
    require(script_text(data, ids[GUEST]) == dialogue_bytes("LITTLEROOT GUEST HOUSE"), "Wrong guest house sign")
    return measured


def approaches(maps, packed, rows):
    """Reach a speaking tile from a real entrance, excluding warps and stationary actors."""
    objects, warps, coords, signs, borders = rows
    fixed = {(row[2], row[3]) for row in objects if row[5] not in range(2, 7)}
    portals = {row[:2] for row in warps}
    connections = [(direction, offset, maps.grid(dest)) for direction, offset, dest in borders]
    terrain = EntranceReach(maps.grid(packed), portals, connections, {1: fixed}, {})
    walk = terrain.reachable - portals - fixed - {row[:2] for row in coords}
    return walk


def check_point(walk, xy, kind):
    dxdy = DIRECTIONS.values() if kind == 0 else [DIRECTIONS[SIGN_FACING[kind]]]
    return any((xy[0] - dx, xy[1] - dy) in walk for dx, dy in dxdy)


def audit(rom, receipt, ids, maps):
    data = maps.rom
    world = receipt["conversion"]["m5_world"]
    fixtures = world["fixtures"]
    measured = widths(data, ids, fixtures)
    pending = defaultdict(dict)
    counts = Counter()
    for entry in fixtures["events"]:
        name = entry["map"]
        xy = entry["x"], entry["y"]
        require(xy not in pending[name], f"Double assignment at {name} {xy}")
        pending[name][xy] = (entry["script"], entry["actor"])
        region = ("Johto" if name.startswith("MAP_JOHTO_") else "Sinnoh" if name.startswith("MAP_SINNOH_")
                  else "Kanto" if entry["room"].endswith("_Frlg") else "Hoenn")
        counts[region] += 1
    require(counts == {"Kanto": 240, "Johto": 162, "Sinnoh": 296, "Hoenn": 2},
            f"Missing or unexpected fixture bindings: {counts}")
    # Native gender branches share one guest-house text. The other house is Birch's.
    pending["MAP_LITTLEROOT_TOWN"].update({
        (7, 8): ("LittlerootTown_EventScript_BrendansHouseSign", False),
        (12, 8): ("LittlerootTown_EventScript_MaysHouseSign", False),
    })
    pending["MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"][4, 2] = ("HorizonM2b_Room", False)
    pending[GYM][5, 10] = ("HorizonKanto_SurgeSwitch", False)
    for x in (2, 3):
        pending[OAK][x, 1] = ("PalletTown_ProfessorOaksLab_EventScript_Computer", False)
    for floor, furniture in (
        (1, ((6, 1, "TV"), (6, 4, "Table"))),
        (2, ((1, 1, "PC"), (4, 1, "Books"), (6, 5, "Console"), (2, 6, "Bed"), (11, 1, "WallSign"))),
    ):
        for x, y, prop in furniture:
            pending[f"MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_{floor}F"][x, y] = ("HorizonM5_PalletHome" + prop, False)
    pending["MAP_PALLET_TOWN_PLAYERS_HOUSE_2F"][1, 1] = ("EventScript_PalletTown_PlayersHouse_2F_TurnOnPC", False)

    names = {packed: name for name, packed in parse_all_elf_map_symbols(maps.elf).items()}
    headers = linked_header_names(maps)
    nulls = []
    retired = {}
    if "kanto_parity" in world:
        # Exact pre-M14 indices that have no FireRed trainer replacement.
        retired = {"MAP_" + key: lid for key, lid in {
            "MT_MOON_B1F": 1, "MT_MOON_B2F": 3, "DIGLETTS_CAVE_B1F": 1, "CERULEAN_CAVE_1F": 7,
            "SEAFOAM_ISLANDS_1F": 4, "SEAFOAM_ISLANDS_B1F": 3, "SEAFOAM_ISLANDS_B2F": 3,
            "ROUTE1": 3, "ROUTE2": 1, "ROUTE5": 1, "ROUTE7": 1, "ROUTE22": 2, "ROUTE23": 8,
        }.items()}
    if "johto_parity" in world:
        holes = {"MAP_JOHTO_" + k: v for k, v in {
            "ICE_PATH_1F": 2, "ICE_PATH_B2F": 1, "MT_MORTAR_1F": 1, "ROUTE29": 3,
            "TOHJO_FALLS": 1, "VICTORY_ROAD_1F": 1, "VICTORY_ROAD_2F": 1, "VICTORY_ROAD_3F": 1,
            "GOLDENROD_CITY_UNDERGROUND_STORAGE": 4,
        }.items()}
        require(dict(world["johto_parity"]["retired"]) == holes, "Johto holes changed")
        retired.update(holes)
    retired = {name: {lid} for name, lid in retired.items()}
    if "sinnoh_parity" in world:
        holes = {"MAP_SINNOH_" + k: v for k, v in {
            "ACUITY_LAKEFRONT": {1}, "MT_CORONET_1F_SOUTH": {5}, "MT_CORONET_OUTSIDE_NORTH": {8},
            "ROUTE201": {1}, "ROUTE_205_SOUTH": {9, 10}, "WAYWARD_CAVE_B1F": {1},
        }.items()}
        require(world["sinnoh_parity"]["retired"] == sorted([k, i] for k, lids in holes.items() for i in lids),
                "Sinnoh holes changed")
        retired.update(holes)
    variable_casts = {}
    owners = Counter()
    peak = signs_checked = warp_count = tested = regional_signs = 0
    for packed, room in sorted(headers.items()):
        name = names[packed]
        rows = maps.rows(name)
        objects, warps, _, signs, _ = rows
        width, height = maps.grid(packed)[:2]
        warp_count += len(warps)
        slots = palette_count(data, ids, objects)
        if slots > 14:
            require(name not in pending, f"{room} exceeds the OBJ palette cap")
            variable_casts[room] = (slots, [(row[0], row[1], row[-1]) for row in objects])
        else:
            peak = max(peak, slots)
        holes = retired.pop(name, set())
        for hole in holes:
            slot = objects[hole - 1]
            require(slot[0] == hole and slot[2:4] == (-128, -128) and not any(slot[6:]),
                    f"{room} retired trainer slot changed")
        historical = before_items(world, name, objects, ids)
        nulls.extend((room, row) for row in historical if not row[-2] and row[0] not in holes)
        # An unchanged template can become a bug when the surrounding
        # fence, furniture or stationary actors move.
        if room in ("Route117", "Route121_SafariZoneEntrance", "SlateportCity_SternsShipyard_2F"):
            reachable = approaches(maps, packed, rows)
            for row in objects:
                if not row[-2]:
                    require(not check_point(reachable, row[2:4], 0), f"{room}: exposed silent actor {row[0]}")
        owners.update(row[-1] for row in objects if row[-1])
        owners.update(0x1F4 + ((value >> 11) & 0x1FFF) for _, _, kind, value in signs if kind == 7)
        imported = room.endswith("_Frlg") or room.startswith(("Johto_", "Sinnoh_"))
        if name in pending or (imported and signs):
            walk = approaches(maps, packed, rows)
        for x, y, kind, value in signs:
            require(0 <= x < width and 0 <= y < height, f"{room}: out-of-bounds BG event {(x, y)}")
            if kind < 5:
                require(target(data, ids, value) != ids["HorizonM3_PalletNPC"],
                        f"{room} {(x, y)} sends a sign to the Pallet resident")
                if imported:
                    require(check_point(walk, (x, y), kind), f"{room} {(x, y)}: unreachable regional sign")
                    regional_signs += 1
                signs_checked += 1
        if name == GYM:
            bins = {(x, y): value for x, y, _, value in signs if y in (10, 12, 14)}
            require(len(bins) == 15 and bins[5, 10] == ids["HorizonKanto_SurgeSwitch"], "Surge puzzle moved")
            for x in (1, 3, 5, 7, 9):
                for y in (10, 12, 14):
                    if (x, y) != (5, 10):
                        key = "BinWire" if y == 10 else "BinHum" if x == 5 else "Bin"
                        require(bins[x, y] == ids[PREFIX + key], f"Generic Vermilion bin at {(x, y)}")
        if room == "CeladonCity_DepartmentStore_Elevator_Frlg":
            require([row[:2] for row in signs] == [(0, 2)], "Celadon has an invalid panel")
        if room == "CinnabarIsland_Frlg":
            require(not {(12, 3), (9, 9), (10, 9)}.intersection(row[:2] for row in signs), "Buried Cinnabar sign")
        if name not in pending:
            continue
        for xy, (label, actor) in pending.pop(name).items():
            matches = ([(0, row[-2]) for row in objects if row[2:4] == xy] if actor else
                       [row[2:] for row in signs if row[:2] == xy])
            require(len(matches) == 1 and matches[0][1] == ids[label], f"{room} {xy}: expected {label}, got {matches}")
            require(check_point(walk, xy, matches[0][0]), f"{room} {xy}: no approach to {label} from an entrance")
            tested += 1
    require(not retired, "Missing retired template slots")
    require(not pending, f"Missing map headers {list(pending)}")
    require(sha256(json.dumps(nulls).encode()).hexdigest() == NATIVE_NULL_SHA,
            "Unreviewed null actor script or changed native scene template")
    require(sha256(json.dumps(variable_casts, sort_keys=True).encode()).hexdigest() == NATIVE_CAST_SHA,
            "OBJ palette overflow or modified native variable cast")
    require((len(headers), warp_count) == (1338, 3827), "Map or warp count changed")
    flags = [entry["flag_id"] for region in ("kanto", "johto", "sinnoh")
             for entry in world[region + "_living"]["pickups"]]
    require(len(flags) == len(set(flags)) == 140 and all(owners[flag] == 1 for flag in flags),
            "Regional pickup flag collision")
    for key, count in (("kanto_items", 171), ("johto_items", 162), ("sinnoh_items", 461)):
        if key not in world:
            continue
        items = world[key]
        extra = [r["flag_id"] for r in items["visible"] + items["hidden"] if 0x1000 <= r["flag_id"] < 0x14C0]
        require(len(extra) == len(set(extra)) == count and all(owners[f] == 1 for f in extra)
                and not owners[items["itemfinder"]["flag_id"]], "M15 pickup flag collision")
        flags.extend(extra)
    digest = topology(maps)
    require(digest == expected_topology(ids), "Map ID, warp or flag ownership changed")
    doors = verify_gold_master_warp_collision(rom, maps.elf, ids["gMapGroups"], world)[0]
    require(not doors["solid_warps"] and peak <= 14, f"Door or OBJ budget failed: {doors} {peak}")
    budgets = receipt["measured"]
    require((budgets["save_block1_bytes"], budgets["save_block1_headroom_after_hzsv_bytes"]) == (14144, 1728)
            and budgets["rom_used_bytes"] < 30 * 1024**2, "Save or linked ROM budget changed")
    result = dict(sha256=receipt["sha256"], measured=budgets, counts=counts, topology_sha256=digest, doors=doors,
                  peak_obj=peak, native_variable_casts=len(variable_casts), signs_checked=signs_checked,
                  approaches=tested, regional_signs=regional_signs, native_null_templates=len(nulls),
                  pickup_flags=len(flags), flag_collisions=0,
                  labels=len(measured), lines=sum(map(len, measured.values())), peak_px=max(map(max, measured.values())))
    print(json.dumps(result, indent=2))
    return dict(result, widths=measured)


def live(game, shot, out):
    """Stage locations and late-game progress only. Use player input for every inspection."""
    game.new_game(KANTO)
    game.at(PROFESSORS[KANTO])
    game.starter_menu(KANTO, 0)
    checks = []

    def inspect(slug, label, name, x, y, facing=UP):
        game.warp(name, x, y)
        game.face_for_step(facing)
        require(not game.map_entry((x, y)) & 0xC00, f"{slug}: standing inside a solid metatile")
        if not label.startswith(("Horizon", "Littleroot", "Lilycove")):
            label = PREFIX + label + "_Text"
        pixels = capture_field_dialogue(game, shot, out, slug, label, key=A if game.field_control() else 0)
        # Two states can have an identical opening line. Check the entire
        # displayed buffer in addition to the field printer's prefix.
        require(game.literal_message_is(label), f"{slug}: displayed dialogue does not match {label}")
        require(game.map_is(name) and game.tile() == (x, y), f"{slug}: interaction moved the player")
        checks.append(dict(case=slug, text=label, map=name, x=x, y=y, widths=pixels))
        print("PASS", slug, flush=True)

    def menu(slug, name, x, y=2):
        game.at((name, x, y, UP))
        game.gba.press(A)
        task = "Task_PCMainMenu" if name == OAK else "Task_HandleMultichoiceInput"
        game.wait(lambda: game.task(task) is not None, slug, 1200, A)
        game.gba.step(40)
        picture(shot, out, slug)
        game.wait(game.field_control, slug + " exit", 1200, B)
        checks.append(dict(case=slug, map=name, x=x, y=y, task=task))
        print("PASS", slug, flush=True)

    red = "MAP_PALLET_TOWN_PLAYERS_HOUSE_"
    blue = "MAP_PALLET_TOWN_RIVALS_HOUSE"
    inspect("pallet-house", "RedHouse", "MAP_PALLET_TOWN", 4, 8)
    inspect("red-tv", "RedTV", red + "1F", 6, 2)
    inspect("red-nes", "RedNES", red + "2F", 6, 6)
    inspect("red-memo", "RedMemo", red + "2F", 11, 2)
    inspect("daisy-shelf", "DaisyBooks", blue, 11, 2)
    inspect("blue-shelf", "BlueBooks", blue, 12, 2)
    inspect("family", "FamilyPhoto", blue, 9, 2)
    inspect("town-map", "TownMap", blue, 5, 4, RIGHT)
    inspect("oak-left", "OakLeft", OAK, 6, 2)
    inspect("oak-right", "OakRight", OAK, 7, 2)
    inspect("oak-machine", "OakMachine", OAK, 2, 6)
    inspect("oak-indicators", "OakLights", OAK, 1, 2)
    menu("oak-storage", OAK, 2)

    inspect("surge-statue", "VermilionStatue", GYM, 3, 18)
    inspect("surge-bin", "BinWire", GYM, 3, 11)
    require(not game.flag(KANTO, 212), "Ordinary bin opened the shutters")
    inspect("surge-switch", "HorizonKanto_Text_SurgeSwitch", GYM, 5, 11)
    require(game.flag(KANTO, 212), "Surge's switch failed to latch")
    inspect("surge-bin-solved", "BinWireDone", GYM, 3, 11)
    inspect("surge-switch-solved", "HorizonKanto_Text_SurgeSwitchDone", GYM, 5, 11)
    inspect("copycat", "CopycatConsole", "MAP_SAFFRON_CITY_COPYCATS_HOUSE_2F", 3, 6)
    inspect("binoculars", "Lookout11_East4", "MAP_ROUTE11_EAST_ENTRANCE_2F", 4, 2)
    inspect("captain", "CaptainLog", "MAP_SSANNE_CAPTAINS_OFFICE", 2, 5)
    inspect("celadon-tv", "StoreTV0", "MAP_CELADON_CITY_DEPARTMENT_STORE_3F", 2, 9)
    studio = "MAP_CELADON_CITY_CONDOMINIUMS_3F"
    inspect("studio-artist", "StudioArtist", studio, 2, 10)
    inspect("studio-composer", "StudioComposer", studio, 3, 9, RIGHT)
    inspect("studio-coder", "StudioCoder", studio, 0, 11, DOWN)
    cash = game.money()
    menu("celadon-vending", "MAP_CELADON_CITY_DEPARTMENT_STORE_ROOF", 11, 4)
    require(game.money() == cash, "Cancelling the vending machine charged money")
    inspect("silph-computer", "SilphPC", "MAP_SILPH_CO_2F", 4, 20)
    inspect("silph-phone", "Phone", "MAP_SILPH_CO_2F", 3, 4)
    inspect("cinnabar", "CinnabarAsh", "MAP_CINNABAR_ISLAND", 7, 11)
    inspect("cinnabar-gym", "CinnabarGym", "MAP_CINNABAR_ISLAND", 22, 5, LEFT)

    inspect("new-bark-guest", CONSOLE, "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F", 4, 3)
    inspect("elm-console", "ElmConsole", ELM, 3, 5)
    game.write(game.symbols["gParties"] + 86, struct.pack("<H", 1))
    inspect("elm-heal", "ElmHeal", ELM, 2, 3)
    require(struct.unpack_from("<H", game.party(), 86)[0] > 1, "Elm's machine did not heal the party")
    menu("elm-pc", ELM, 3)
    inspect("elm-books", "ElmFiles", ELM, 8, 2)
    inspect("violet-school", "Blackboard", "MAP_JOHTO_VIOLET_CITY_SCHOOL", 5, 2)
    inspect("violet-statue", "FalknerStatue", "MAP_JOHTO_VIOLET_CITY_GYM", 6, 18)
    inspect("sprout-painting", "SproutPainting", "MAP_JOHTO_SPROUT_TOWER_3F", 10, 3)
    inspect("mr-pokemon", "Magazines", "MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE", 3, 2)
    inspect("center-clock", "CenterClock", "MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_1F", 3, 2)
    inspect("rocket-panel", "RocketPanel", "MAP_JOHTO_ROCKET_HQ_B1F", 39, 2)

    menu("rowan-pc", ROWAN, 3)
    inspect("rowan-desk", "RowanDesk", ROWAN, 7, 2)
    inspect("rowan-specimens", "RowanSpecimens", ROWAN, 9, 5)
    inspect("rowan-books", "RowanBooks", ROWAN, 1, 8)
    inspect("rowan-machine", "RowanMachine", ROWAN, 10, 8)
    for floor, x in enumerate((5, 6, 4), 1):
        inspect(f"canalave-{floor}f", f"Book{floor}_{x}_1", f"MAP_SINNOH_CANALAVE_LIBRARY_{floor}F", x, 2)
    inspect("oreburgh-fossil", "OreburghFossil", "MAP_SINNOH_MINING_MUSEUM", 4, 8)
    inspect("oreburgh-coal", "OreburghCoal", "MAP_SINNOH_MINING_MUSEUM", 22, 4)
    inspect("veilstone-statue", "MayleneStatue", "MAP_SINNOH_VEILSTONE_CITY_GYM", 4, 25)
    for released in (False, True):
        game.campaign_flag(SINNOH, 159, released)
        state, suffix = ("released", "Done") if released else ("active", "")
        inspect("galactic-terminal-" + state, "GalacticOrders" + suffix, "MAP_SINNOH_GALACTIC_HQ_2F", 43, 3)
        inspect("galactic-lab-" + state, "GalacticLab" + suffix, "MAP_SINNOH_GALACTIC_HQ_LABORATORY", 11, 10)
        require(game.flag(SINNOH, 159) == released, "Inspecting a terminal changed the release flag")

    for gender, x in ((0, 7), (1, 12)):
        game.write(game.blocks()[1] + 8, bytes([gender]))
        inspect(f"littleroot-guest-{gender}", GUEST, "MAP_LITTLEROOT_TOWN", x, 9)
        inspect(f"littleroot-birch-{gender}", "LittlerootTown_Text_ProfBirchsHouse", "MAP_LITTLEROOT_TOWN", 19-x, 9)
    inspect("lilycove-directory", LILY, "MAP_LILYCOVE_CITY_DEPARTMENT_STORE_1F", 4, 2)
    inspect("walda", "Walda", "MAP_RUSTBORO_CITY_FLAT1_2F", 10, 5, LEFT)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / ".local/artifacts/m10_2/m102")
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    results = audit(rom, receipt, ids, maps)
    (args.out / "audit.json").write_text(json.dumps(results, indent=2) + "\n")
    if not args.audit_only:
        with cartridge(rom, ids, args.out, "fixtures", OpeningGame) as (game, shot, _):
            checks = live(game, shot, args.out)
        (args.out / "live.json").write_text(json.dumps(checks, indent=2) + "\n")


if __name__ == "__main__":
    main()
