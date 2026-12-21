#!/usr/bin/env python3
"""Exercise M16.3 on the linked M5 cartridge with libmGBA controller inputs."""

import argparse
from pathlib import Path
import struct

from ds_to_gba import department_stores_m5 as store
from ds_to_gba.regional_services_m5 import MART_TIERS
from ds_to_gba.services_m163 import SHOPS
from ds_to_gba.sinnoh_reach_m5 import grid_tile
from gba_m2b_verify import SECURE_OFFSET, unpack_mon
from gba_m3_verify import A, B, DOWN, KANTO, LEFT, RIGHT, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import verify_gold_master_warp_collision
from gba_m9_verify import linked_header_names, load_bundle, read, require, travel
from gba_m15_verify import count
from gba_m56_playtest import _set_hzsv_badges, _set_hzsv_field_actions, parse_all_elf_map_symbols
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge
from gba_m102_verify import approaches
from gba_m121_verify import Game
from gba_m131_verify import SELLERS
from gba_m132_verify import lifts, passed, playing as effect, step
from gba_m162_verify import HEAL, checkpoint, playing
from gba_save_restart_test import HZSV_OFFSET

CELADON = "MAP_CELADON_CITY_DEPARTMENT_STORE_"
VEILSTONE = "MAP_SINNOH_VEILSTONE_STORE_"
FLOORS = tuple(map(store.map_id, store.FLOORS))
LIFT = store.map_id(store.LIFT)
WAREHOUSE = store.map_id(store.STORAGE)


def audit(rom, receipt, ids, maps):
    world = receipt["conversion"]["m5_world"]
    service = world["m163"]
    totals, = verify_gold_master_warp_collision(rom, maps.elf, ids["gMapGroups"], world)
    from gba_m95_verify import world_totals
    require((totals["maps"], totals["warp_records"]) == world_totals(ids), "Map census")
    require(ids["MAPSEC_NONE"] == 440 and ids["ITEM_LINKING_CORD"] == 796, "ABI")
    headers = linked_header_names(maps)
    require(ids[FLOORS[0]] == 0x4B58 and all(headers[0x4E46+i] == store.header(n)
            for i, n in enumerate(store.NEW)), "Goldenrod map suffix")
    for room, expected in service["palettes"].items():
        objects = maps.rows(room)[0]
        require(len(objects) <= 16 and palette_count(maps.rom, ids, objects) == expected <= 14, room)
    require(service["max_px"] <= 208, "Dialogue width")
    basement = VEILSTONE + "B1F"
    grid = maps.grid(ids[basement])
    require({w[:2] for w in maps.rows(basement)[1]} == {(7, 2), (8, 2)}
            and all(grid_tile(grid, p)[1] == 0 for p in ((4, 2), (6, 14))), "B1F copied exits")
    for shop, stock in SHOPS.items():
        items = tuple(ids["ITEM_" + name] for name in stock.split())
        require(read(maps.rom, f"<{len(items)+1}H", ids["HorizonM163_Stock"+shop]) == (*items, 0), shop)
    for target in MART_TIERS:
        items = [name for tier, names in MART_TIERS.items() if tier <= target for name in names]
        require(("LINKING_CORD" in items) == (target >= 21) and ("FULL_RESTORE" in items) == (target >= 37),
                "Regional progression")
    passed(*world_totals(ids), "maps and warps, stock tables, B1F exits, OBJ and line budgets")


def lead(game, species, moves=("TACKLE",), friendship=70, depleted=False):
    """Prepare a one-mon fixture. All service outcomes come from the game."""
    mon = bytearray(game.party())
    pid, ot, data, growth, attacks, _, _ = unpack_mon(mon)
    word, = struct.unpack_from("<H", data, growth)
    struct.pack_into("<H", data, growth, (word & ~2047) | game.symbols["SPECIES_"+species])
    data[growth+9] = friendship
    for i in range(4):
        move = game.symbols["MOVE_"+moves[i]] if i < len(moves) else 0
        struct.pack_into("<H", data, attacks+2*i, move)
        data[attacks+8+i] = 10 if move and not depleted else 0
    if depleted:
        struct.pack_into("<H", mon, 86, 1)
    struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 65535)
    struct.pack_into("<12I", mon, SECURE_OFFSET, *(word ^ pid ^ ot for word in struct.unpack("<12I", data)))
    game.write(game.symbols["gParties"], mon)
    require(not any(unpack_mon(game.party(slot))[-2] for slot in range(1, 6)), "Extra party member")


def talk(g, room, lid, stand=None):
    rows = g.maps.rows(room)
    x, y = rows[0][lid-1][2:4]
    walk = approaches(g.maps, g.maps.ids[room], rows)
    if stand is None:
        grid = g.maps.grid(g.maps.ids[room])
        for dx, dy, key in ((0, 1, UP), (0, -1, DOWN), (1, 0, LEFT), (-1, 0, RIGHT)):
            point = (x + dx, y + dy)
            tile = grid_tile(grid, point)
            if tile and tile[1] == 0x80:
                point = (x + 2*dx, y + 2*dy)
            if point in walk and point not in {o[2:4] for o in rows[0]}:
                stand = (*point, key)
                break
    require(stand and stand[:2] in walk, f"No approach to {room} #{lid} at {stand}")
    g.place(room, *stand)
    if g.object_tile(lid) != (x, y):
        travel(g, g.maps, adjacent=g.object_tile(lid))
    g.gba.press(A)


def buy(g, label, items, item):
    g.wait(lambda: g.task("Task_ShopMenu") is not None, label+" shop", 1500, A)
    require(g.read("sMartInfo", offset=8) == g.symbols[label], label+" stock")
    g.gba.press(A)
    g.wait(lambda: g.task("Task_BuyMenu") is not None, label+" buy", 1800)
    g.gba.step(45)
    pocket = "TM_HM" if item.startswith("TM") else "POKE_BALLS" if item.endswith("_BALL") else "ITEMS"
    before, money = count(g, "ITEM_"+item, pocket), g.money()
    for _ in range(items.index(item)):
        g.gba.press(DOWN)
    g.gba.press(A)
    g.wait(lambda: count(g, "ITEM_"+item, pocket) == before + 1, label+" "+item, 2000, A)
    g.wait(lambda: g.task("Task_BuyMenu") is not None, label+" return", 1800, A)
    require(g.money() < money, label+" did not take payment")
    g.wait(lambda: g.task("Task_ShopMenu") is not None, "leave stock", 2400, B)
    g.wait(g.field_control, "leave shop", 1800, B)
    g.gba.step(30)


def economy(g, reset):
    ids = g.symbols
    for mode in range(4):
        for badges, tier in ((2, 13), (4, 21), (8, 37)):
            reset()
            g.grant_campaign_badges(KANTO, badges)
            g.write(g.blocks()[0] + HZSV_OFFSET + 406, bytes([mode]))
            g.place("MAP_CERULEAN_CITY_MART", 4, 3, LEFT)
            g.gba.press(A)
            g.wait(lambda: g.task("Task_ShopMenu") is not None, "regional shop", 1500, A)
            require(g.read("sMartInfo", offset=8) == ids[f"HorizonM5_Stock{tier}"], (mode, badges, tier))

        # Sixteen badges, no seals. The base target is 47 and the next
        # accelerated level is due every 120 steps strictly below the cap.
        for level in (46, 47):
            reset()
            _set_hzsv_badges(g, [255, 255, 0, 0])
            g.write(g.blocks()[0] + HZSV_OFFSET + 406, bytes([mode]))
            g.place("MAP_LITTLEROOT_TOWN", 2, 2, RIGHT)
            mon = bytearray(g.party())
            pid, ot, data, growth, _, species, _ = unpack_mon(mon)
            require(species == ids["SPECIES_BULBASAUR"], "Expected medium-slow Kanto starter")
            exp = 6*level**3//5 - 15*level**2 + 100*level - 140
            word, = struct.unpack_from("<I", data, growth+4)
            struct.pack_into("<I", data, growth+4, (word & ~0x1FFFFF) | exp)
            struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 65535)
            struct.pack_into("<12I", mon, SECURE_OFFSET, *(v ^ pid ^ ot for v in struct.unpack("<12I", data)))
            mon[84] = level
            g.write(ids["gParties"]+100, mon)
            g.write(ids["gPartiesCount"], b"\x02")
            g.run_fixture(struct.pack("<BHHBH", ids["SCR_OP_SETVAR"], 0x8004, 1, ids["SCR_OP_SPECIAL"],
                                      ids["SPECIAL_StoreSelectedPokemonInDaycare"]))
            require(g.read("gPartiesCount", 8) == 1, "Day Care deposit")
            g.write(g.blocks()[0] + HZSV_OFFSET + 401, b"\x77")
            step(g, RIGHT, (3, 2))
            step(g, LEFT, (2, 2))
            g.run_fixture(struct.pack("<BHHBHH", ids["SCR_OP_SETVAR"], 0x8004, 0, ids["SCR_OP_SPECIALVAR"],
                                      0x800D, ids["SPECIAL_GetNumLevelsGainedFromDaycare"]))
            gained = g.read("gSpecialVar_Result", 16)
            require(gained == 47-level and g.record()[401] == 0, (mode, level, gained, g.record()[401]))
        passed("difficulty", mode, "Mart tiers 13/21/37, accelerated Day Care stops at Lv. 47")


def supplies(g, reset):
    for badges, target, item in ((8, 37, "FULL_RESTORE"), (4, 21, "LINKING_CORD")):
        reset()
        g.grant_campaign_badges(KANTO, badges)
        lead(g, "KADABRA")
        g.place("MAP_CERULEAN_CITY_MART", 4, 3, LEFT)
        g.gba.press(A)
        items = [name for tier, names in MART_TIERS.items() if tier <= target for name in names]
        buy(g, f"HorizonM5_Stock{target}", items, item)
        passed("regional purchase", badges, item)
    g.open_start_action(2)
    g.wait(lambda: g.task("Task_BagMenu_HandleInput") is not None, "Bag", 1200)
    g.gba.step(30)
    require(g.read("gBagPosition", 8, 5) == 0, "Items pocket")
    slots, packed = struct.unpack("<IH", g.gba.read(g.symbols["gBagPockets"], 6))
    bag = [i for i, _ in struct.iter_unpack("<HH", g.gba.read(slots, (packed & 1023)*4))]
    cursor = g.read("gBagPosition", 16, 8) + g.read("gBagPosition", 16, 18)
    delta = bag.index(796) - cursor
    for _ in range(abs(delta)):
        g.gba.press(DOWN if delta > 0 else UP)
    g.gba.press(A)
    g.gba.step(30)
    g.gba.press(A)
    g.wait(lambda: g.task("Task_EvolutionScene") is not None, "Kadabra evolution", 3600, A)
    g.wait(lambda: unpack_mon(g.party())[-2] == g.symbols["SPECIES_ALAKAZAM"], "Alakazam", 4800, A)
    g.wait(g.field_control, "leave evolution", 3600, B)
    require(not count(g, "ITEM_LINKING_CORD"), "Cord not consumed")
    passed("Bag use of purchased Linking Cord evolved Kadabra into Alakazam")


def sellers():
    return [
        ("MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F", 5, "League", (10, 12, UP)),
        ("MAP_SINNOH_POKEMON_LEAGUE_NORTH_POKECENTER_1F", 7, "League", (16, 4, UP)),
        (CELADON+"2F", 2, "Supplies", (1, 10, UP)), (CELADON+"2F", 3, "Machines", (3, 6, LEFT)),
        (CELADON+"3F", 1, "Balls", (10, 7, DOWN)), (CELADON+"4F", 3, "Stones", (3, 11, DOWN)),
        (CELADON+"5F", 3, "Vitamins", (1, 9, UP)), (CELADON+"5F", 4, "Battle", (3, 6, LEFT)),
        *((VEILSTONE+floor, lid, shop, (x, y, face)) for (floor, lid, *_, x, y, face), shop in
          zip(SELLERS, ("Supplies", "Balls", "Battle", "Vitamins", "Machines", "Stones"), strict=True)),
        (VEILSTONE+"4F", 7, "Goods", None), (VEILSTONE+"5F", 5, "Food", (3, 5, LEFT)),
        (VEILSTONE+"B1F", 4, "Food", None),
        (FLOORS[1], 1, "Supplies", (14, 9, DOWN)), (FLOORS[2], 1, "Battle", (15, 7, UP)),
        (FLOORS[3], 1, "Vitamins", (24, 9, DOWN)), (FLOORS[4], 1, "Machines", (14, 9, DOWN)),
        (FLOORS[4], 2, "Stones", (17, 9, DOWN)), (FLOORS[5], 1, "Goods", None),
        ("MAP_SINNOH_ETERNA_CITY_HERB_SHOP", 1, "Herbs", None),
        ("MAP_SINNOH_CELESTIC_TOWN_NORTHWEST_HOUSE", 1, "Balls", None),
        ("MAP_SINNOH_CELESTIC_TOWN_NORTHWEST_HOUSE", 2, "Stones", None),
        ("MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL", 11, "Bargains", (4, 16, RIGHT)),
    ]


def legacy(rom, ids, maps, out, previous, service):
    """Continue actual predecessor saves on all maps that gained a clerk."""
    from gba_m161_verify import expected_warp_prefix, save
    from gba_save_restart_test import Game as Restart

    old, _, prior, original = load_bundle(previous)
    previous_ids = symbols(old) | prior
    require("HorizonM163_League" not in prior, "Expected the M16.2 cartridge")
    headers = linked_header_names(original)
    require(len(headers) == 1331, "Previous map count")
    rooms = {v: k for k, v in parse_all_elf_map_symbols(original.elf).items()}
    for number, name in headers.items():
        room = rooms[number]
        require(maps.ids[room] == number and read(original.rom, "<HH", original.header(room)+18) ==
                read(maps.rom, "<HH", maps.header(room)+18), name+" layout or map section")
        actors, exits, *_ = original.rows(room)
        current, warps, *_ = maps.rows(room)
        exits = expected_warp_prefix(room, exits, ids)
        require(exits == warps[:len(exits)] and len(actors) <= len(current) and
                all(x[:-2] == y[:-2] and x[-1] == y[-1] for x, y in zip(actors, current)), room+" prefix")
    passed("M16.2 map, layout, section, object and warp prefixes")
    for clerk in service["actors"]:
        room, lid = clerk["map"], clerk["local_id"]
        _, _, shop, stand = next(row for row in sellers() if row[:2] == (room, lid))
        require(len(original.rows(room)[0]) == lid-1, room+" previous slot")
        stand = stand or (clerk["x"], clerk["y"]+1, UP)
        with cartridge(old, previous_ids, out, "old", Game) as (g, _, private):
            g.maps = original
            g.begin(KANTO)
            g.place(room, *stand)
            flash = save(g, private)
        with cartridge(rom, ids, out, "new", Game, flash=flash) as (g, _, _):
            g.maps = maps
            Restart.continue_game(g)
            g.gba.step(60)
            require(g.map_is(room) and g.object_tile(lid) == (clerk["x"], clerk["y"]), room+" Continue actor")
            g.face_for_step(stand[2])
            g.gba.press(A)
            g.wait(lambda: g.task("Task_ShopMenu") is not None, room+" shop on Continue", 1200, A)
            require(g.read("sMartInfo", offset=8) == ids["HorizonM163_Stock"+shop], room+" Continue stock")
            passed("M16.2 cold Continue clerk", room, lid)


def counters(g, reset):
    for room, lid, shop, stand in sellers():
        reset()
        talk(g, room, lid, stand)
        items = SHOPS[shop].split()
        buy(g, "HorizonM163_Stock"+shop, items, items[0])
        passed(room, lid, shop, "purchase", items[0])


def drinks(g, reset):
    for room, x, y, facing in ((CELADON+"ROOF", 10, 4, UP), (VEILSTONE+"5F", 10, 6, UP), (VEILSTONE+"5F", 11, 6, UP),
                                *((FLOORS[5], x, 6, UP) for x in range(12, 16))):
        require((x, y) in approaches(g.maps, g.maps.ids[room], g.maps.rows(room)), room+" vending access")
        for row, item in enumerate(("FRESH_WATER", "SODA_POP", "LEMONADE")):
            reset()
            g.place(room, x, y, facing)
            money = g.money()
            g.gba.press(A)
            g.menu(row, "vending machine")
            g.wait(lambda: count(g, "ITEM_"+item) > 0, item, 1800, A)
            require(g.money() < money, "Drink payment")
            g.wait(g.field_control, "finish vending", 3600, B)
        passed(room, x, "three vending purchases")


def stairs(g, reset):
    from ds_to_gba.field_animations_m5 import DR, STORE, UR, stairs as pairs

    names = {store.header(n): store.map_id(n) for n in (*store.FLOORS, store.STORAGE)}
    names.update({STORE+f"{i}F": VEILSTONE+f"{i}F" for i in range(1, 6)})
    count = 0
    for (a, x, y, up), (b, dx, dy, down) in pairs():
        if a not in names:
            continue
        source, dest = names[a], names[b]
        reset()
        g.place(source, x, y+1, UP)
        step(g, UP, (x, y))
        for direction, room, point in ((up, dest, (dx, dy)), (down, source, (x, y))):
            key = RIGHT if direction in (UR, DR) else LEFT
            g.wait(lambda: g.task("Task_StairWarp") is not None, source+" stairs", 90, key)
            g.wait(lambda: g.task("Task_ExitStairs") is not None, room+" exit", 600)
            g.arrived(room)
            require(g.tile() == point, f"Wrong stair landing {room} {g.tile()}")
            step(g, DOWN, (point[0], point[1]+1))
            step(g, UP, point)
        count += 1
        passed("reciprocal animated stairs", source, dest)
    require(count == 10, "Incomplete stair coverage")


def lift(g, reset):
    reset()
    lifts(g, stores_only=True)
    reset()
    g.place(FLOORS[0], 9, 5, UP)
    for row in (1, 2, 3, 4, 5, 6, 0):
        dest = FLOORS[row]
        g.wait(lambda: g.map_is(LIFT), "enter lift", 900, UP)
        g.arrived(LIFT)
        g.walk((0, 3))
        g.face_for_step(UP)
        g.gba.press(A)
        g.menu(row, "Goldenrod panel")
        g.wait(lambda: g.task("Task_MoveElevator") is not None, "lift shake", 180)
        g.wait(lambda: effect(g, 89), "lift motor", 12)
        g.wait(lambda: effect(g, 73), "arrival bell", 150)
        g.wait(g.field_control, "arrived", 300)
        travel(g, g.maps, goal=(2, 5), destination=dest)
        g.arrived(dest)
        require(g.tile() == ((10, 7) if row == 6 else (9, 5)), f"Lift exit {g.tile()}")
        passed("lift shake, motor, bell and exit", dest)


def deleters(g, reset):
    for room, lid, owned in (("MAP_FUCHSIA_CITY_HOUSE3", 1, False), ("MAP_FUCHSIA_CITY_HOUSE3", 1, True),
                             ("MAP_JOHTO_BLACKTHORN_CITY_MOVE_REMINDER_HOUSE", 3, True),
                             ("MAP_SINNOH_CANALAVE_CITY_EAST_HOUSE", 1, True)):
        reset()
        lead(g, "BLASTOISE", ("SURF", "TACKLE"))
        _set_hzsv_field_actions(g, 4 if owned else 0)
        talk(g, room, lid)
        g.yes("Forget a move", advance=True)
        g.choose_storage_party_lead()
        g.yes("Confirm Surf", advance=True)
        g.settle("Move Deleter", 3600)
        tackle = g.symbols["MOVE_TACKLE"]
        expected = (tackle, 0, 0, 0) if owned else (g.symbols["MOVE_SURF"], tackle, 0, 0)
        require(unpack_mon(g.party())[-1] == expected and bool(g.record()[404] & 4) == owned,
                "Surf or permanent field ownership")
        passed(room, "sole Surf forgotten and field action retained" if owned else "unowned sole Surf protected")


def rest(g, reset):
    for room, target in (("SINNOH_ROUTE_205_HOUSE", 1), ("SINNOH_GRAND_LAKE_ROUTE_213_LOBBY", 2),
                         ("SINNOH_ROUTE_216_HOUSE", 1), ("SINNOH_ROUTE_216_HOUSE", (8, 3, UP)),
                         ("SINNOH_ROUTE227_HOUSE", 1), ("SINNOH_GALACTIC_HQ_2F", (40, 6, UP)),
                         ("SINNOH_POKEMON_MANSION_MAIDS_ROOM", 3), ("SILPH_CO_9F", 1)):
        reset()
        lead(g, "SQUIRTLE", depleted=True)
        if isinstance(target, int):
            talk(g, "MAP_"+room, target)
        else:
            name = "MAP_"+room
            require(target[:2] in approaches(g.maps, g.maps.ids[name], g.maps.rows(name)), name+" bed access")
            g.place(name, *target)
            g.gba.press(A)
        g.wait(lambda: playing(g, HEAL), room+" MUS_HEAL", 1800, A)
        g.settle(room, 2400)
        hp, maximum = struct.unpack_from("<HH", g.party(), 86)
        _, _, data, _, attacks, *_ = unpack_mon(g.party())
        require(hp == maximum > 1 and data[attacks+8] == 35, f"{room} HP {hp}/{maximum} PP {data[attacks+8]}")
        passed(room, target, "HP, PP and MUS_HEAL")


def friendship(g, reset):
    for room, lid, grooming in (("PALLET_TOWN_RIVALS_HOUSE", 1, True), ("JOHTO_GOLDENROD_CITY", 6, False),
                                ("SINNOH_HEARTHOME_CITY_POKEMON_FAN_CLUB", 5, False),
                                ("SINNOH_VEILSTONE_CITY_SOUTHWEST_HOUSE", 1, True),
                                ("SINNOH_RESORT_AREA_RIBBON_SYNDICATE_F2", 1, True)):
        for score in (70, 250):
            reset()
            lead(g, "SQUIRTLE", friendship=score)
            talk(g, "MAP_"+room, lid)
            if not grooming or room.startswith("PALLET"):
                label = "HorizonM163_" + ("Wary" if score < 100 else "Close")
                g.wait(lambda: g.literal_message_is(label), room+" rating", 1500, A)
            if grooming:
                g.yes("Grooming", advance=True)
            g.settle(room)
            _, _, data, growth, *_ = unpack_mon(g.party())
            require(data[growth+9] == min(score + 10*grooming, 255), room+" friendship")
            if grooming and score == 70:
                talk(g, "MAP_"+room, lid)
                g.yes("Grooming again", advance=True)
                g.settle(room)
                _, _, data, growth, *_ = unpack_mon(g.party())
                require(data[growth+9] == 90, room+" repeat grooming")
        passed(room, "groom +10, cap 255" if grooming else "two friendship ratings")


def tutors(g, reset):
    from ds_to_gba.donor_parity_m5 import archive
    import json
    candidates = {}
    with archive("sinnoh", ["res/pokemon/*/data.json", "generated/species.txt"]) as (source, _):
        for symbol in (source / "generated/species.txt").read_text().splitlines()[1:494]:
            name = symbol[8:]
            data = json.loads((source / "res/pokemon" / name.lower() / "data.json").read_text())
            for move in data["learnset"].get("by_tutor", []):
                candidates.setdefault(move, name)
    candidates.update(MOVE_FRENZY_PLANT="VENUSAUR", MOVE_BLAST_BURN="CHARIZARD",
                      MOVE_HYDRO_CANNON="BLASTOISE", MOVE_DRACO_METEOR="DRAGONITE")
    menus = g.receipt["conversion"]["m5_world"]["m163"]["menus"]
    require(len({m for moves in menus.values() for m in moves}) == 42, "Tutor roster")
    for room, lid, menu in (("ROUTE_212_HOUSE", 2, "ROUTE_212"), ("SNOWPOINT_CITY_EAST_HOUSE", 2, "SNOWPOINT_CITY"),
                            ("SURVIVAL_AREA_HOUSE2", 1, "SURVIVAL_AREA"), ("ROUTE228_HOUSE1", 1, "Starters"),
                            ("ROUTE_210_GRANDMA_WILMA_HOUSE", 1, "Wilma")):
        for index, move in enumerate(menus[menu]):
            reset()
            species = candidates[move]
            lead(g, species)
            money = g.money()
            talk(g, "MAP_SINNOH_"+room, lid)
            g.menu(index-len(menus[menu]), menu, advance=True)
            g.yes("confirm lesson")
            g.choose_storage_party_lead()
            g.settle("teach "+move, 3600)
            require(g.symbols[move] in unpack_mon(g.party())[-1] and g.money() == money-4000, room+" "+move)
            passed(room, species, move, "4000")


CASES = (economy, supplies, counters, drinks, stairs, lift, deleters, rest, friendship, tutors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path, help="M16.2 release for cold clerk migrations")
    parser.add_argument("--case", choices=[case.__name__ for case in CASES])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    audit(rom, receipt, ids, maps)
    ids = symbols(rom) | ids
    if args.previous:
        legacy(rom, ids, maps, args.out, args.previous, receipt["conversion"]["m5_world"]["m163"])
    with cartridge(rom, ids, args.out, "m163", Game) as (g, _, _):
        g.maps, g.receipt = maps, receipt
        g.begin(KANTO)
        block1, block2 = g.blocks()
        key = g.gba.read32(g.gba.core, block2 + 0x44)
        g.write(block1+0x490, struct.pack("<I", key ^ 100000))
        _set_hzsv_badges(g, [0]*4)
        reset = checkpoint(g)
        for case in CASES:
            if not args.case or args.case == case.__name__:
                case(g, reset)


if __name__ == "__main__":
    main()
