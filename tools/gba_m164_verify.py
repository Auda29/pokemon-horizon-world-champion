#!/usr/bin/env python3
"""Verify M16.4 against the linked M5 ROM and exercise the cartridge in libmGBA."""

import argparse
from itertools import product
from pathlib import Path
import struct

from ds_to_gba.donor_items_m5 import BANKS, reserved_flags
from ds_to_gba.mythicals_m186 import WILD
from ds_to_gba.pokedex_m164 import FLAGS, FOSSILS, GIFTS, HABITATS, LABS, TRADES
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, B, DOWN, HOENN, JOHTO, KANTO, LEFT, PROFESSORS, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import dialogue_bytes, live_object
from gba_m8_verify import picture
from gba_m9_verify import (CAUGHT, HOENN_ENCOUNTERS, RAN, escape_or_catch, event_flag,
                           linked_header_names, load_bundle, read, require)
from gba_m14_verify import victory
from gba_m15_verify import count, fill, pocket
from gba_m56_playtest import _set_hzsv_badges
from gba_m84_verify import set_flags
from gba_m86_verify import cartridge, script_text
from gba_m95_verify import GAME_CLEAR
from gba_m121_verify import Game
from gba_m132_verify import passed, step
from gba_m162_verify import checkpoint
from gba_m163_verify import lead, talk
from gba_save_restart_test import HZSV_OFFSET

MYTHICAL = {151, 251, 385, 386, 489, 490, 491, 492, 493}
NATIONAL = set(range(1, 494))
REQUIRED = NATIONAL - MYTHICAL  # Lilycove diploma


def encounters(maps, ids):
    tables = {}
    headers = linked_header_names(maps)
    for index in range(len(headers)+1):
        g, n, *fields = read(maps.rom, "<BB2x20I", ids["gWildMonHeaders"] + 84*index)
        if g == n == 255:
            return tables
        packed = g*256 + n
        if packed not in headers:
            continue
        # GetCurrentMapWildMonHeaderId selects the first matching header.
        # Exclude event-only alternate sets of Altering Cave.
        if packed in tables:
            continue
        area = tables[packed] = {}
        for i, pointer in enumerate(fields):
            time, kind = divmod(i, 5)
            if not pointer or kind == 4:
                continue
            rate, mons = read(maps.rom, "<B3xI", pointer)
            if rate:
                area[time, kind] = [read(maps.rom, "<BBH", mons + j*4) for j in range((12, 5, 5, 10)[kind])]
    raise ValueError("Unterminated wild headers")


def parity(tables, ids, maps):
    def slots(key, time, kind):
        return tables[maps.ids["MAP_" + key]][time, kind]

    for time in range(4):
        south = slots("JOHTO_DARK_CAVE_SOUTH_SIDE", time, 0)
        north = slots("JOHTO_DARK_CAVE_NORTH_SIDE", time, 0)
        ruins = slots("JOHTO_RUINS_OF_ALPH_OUTSIDE", time, 0)
        require({s for _, _, s in south} == {41, 74, 206} and all(2 <= l <= h <= 4 for l, h, _ in south)
                and any(s == 202 and h > 4 for _, h, s in north), "Dark Cave split")
        for key in ("JOHTO_DARK_CAVE_SOUTH_SIDE", "JOHTO_DARK_CAVE_NORTH_SIDE", "JOHTO_RUINS_OF_ALPH_OUTSIDE"):
            require({s for _, _, s in slots(key, time, 2)} == ({74} if "ALPH" in key else {74, 206}), key)
        require({s for _, _, s in ruins} == {177, 235} and {l for l, _, _ in ruins} == {18, 20, 22, 24}
                and all(l == h for l, h, _ in ruins), "Ruins of Alph")
        require({s for _, _, s in slots("SINNOH_ROUTE229", time, 1)} == {283, 284}, "Route 229 Surf")
        require(slots("SINNOH_RESORT_AREA", time, 3)[5:] ==
                [(40, 60, 129), (30, 70, 129), (20, 80, 129), (10, 90, 129), (1, 100, 129)], "Resort Super Rod")
        for key in ["SINNOH_FIGHT_AREA", *[f"SINNOH_ROUTE{i}" for i in range(225, 231)]]:
            require(slots(key, time, 3)[0][2] == 129, key + " Old Rod")
    for key, names in HABITATS.items():
        area = tables[maps.ids["MAP_" + key]]
        for name in names.split():
            require(any(s == ids["SPECIES_"+name] for (t, _), group in area.items() for _, _, s in group
                        if name != "MURKROW" or t == 3), key + " " + name)
    passed("Linked land, Rock Smash, Surf and rods in all four periods, including Lv. 1–100 Magikarp")


def evolution_graph(rom, ids):
    # Pinned M5 ABI: SpeciesInfo has two egg group bytes at +22 and an
    # evolution pointer at +160. Evolution is method, parameter, target, params.
    goods = set()
    for i in range(64):
        item, = read(rom, "<H", ids["HorizonM163_StockStones"] + 2*i)
        if not item:
            break
        goods.add(item)
    def knows(info, move):
        learnset, = read(rom, "<I", info + 148)
        for i in range(128):
            learned, level = read(rom, "<HH", learnset + 4*i)
            if learned == 0xFFFF:
                return False
            if learned == move and level <= 100:
                return True
        raise ValueError("Unterminated level-up learnset")

    def requirements(info, ptr):
        # A party dependency is part of the closure. For held items and
        # moves, use only the linked shop and the species' own learnset.
        party = 0
        if not ptr:
            return party
        for j in range(12):
            condition, arg, count, _ = read(rom, "<4H", ptr + j*8)
            if condition == 39:  # CONDITIONS_END
                return party
            if condition == 7 and arg not in goods:  # IF_HOLD_ITEM
                return None
            if condition == 16:
                party = arg
            if condition == 17 and arg not in (ids["MAP_PETALBURG_WOODS"], ids["MAP_SHOAL_CAVE_LOW_TIDE_ICE_ROOM"]):
                return None
            if condition == 18 and arg != ids["MAPSEC_NEW_MAUVILLE"]:
                return None
            if condition == 19 and not knows(info, arg):
                return None
            if condition == 36 and (arg != ids["ITEM_POKE_BALL"] or count != 1):
                return None
            # Gender, clock, friendship, stats, personality, beauty and
            # non-regional forms can be satisfied by training or breeding.
            if condition not in (*range(12), 16, 17, 18, 19, 36, 38):
                return None
        raise ValueError("Unterminated evolution conditions")

    edges, parents, breedable = set(), {}, set()
    for species in range(1, 494):
        info = ids["gSpeciesInfo"] + 264*species
        group, = read(rom, "<B", info+22)
        if group not in (0, 13, 15):
            breedable.add(species)
        ptr, = read(rom, "<I", info+160)
        if not ptr:
            continue
        for i in range(32):
            method, param, target, conditions = read(rom, "<HHH2xI", ptr+12*i)
            if method == 65535:
                break
            if not 1 <= target <= 493:
                continue
            # GetEggSpecies searches the first predecessor independently
            # of the trigger (including a link-only evolution).
            parents.setdefault(target, species)
            if method in (1, 4, 6) or (method == 3 and param in goods):
                party = requirements(info, conditions)
                if party is not None:
                    edges.add((species, target, param if method == 4 else party))
        else:
            raise ValueError(f"Unterminated evolutions for {species}")
    require({(64, 65, 0), (366, 367, 0), (366, 368, 0), (458, 226, 223),
             (133, 470, 0), (133, 471, 0)} <= edges, "Incomplete evolution paths")
    # The Day Care has a special offspring rule independent of evolutions.
    # gba_m186_verify exercises GiveEggFromDaycare with both actual parents.
    require(490 in breedable and 490 not in parents, "Manaphy breeding data")
    parents[490] = 489
    return edges, parents, breedable


def closure(sources, edges, parents, breedable):
    owned = set(sources)
    while True:
        before = len(owned)
        owned.update(t for s, t, party in edges if s in owned and (not party or party in owned))
        if 132 in owned:  # Ditto and a breedable parent can repeat branches.
            for species in owned & breedable:
                for _ in range(5):
                    if species not in parents:
                        break
                    species = parents[species]
                owned.add(species)
        if len(owned) == before:
            return owned


def linked_sources(rom, ids, world):
    def code(label, size=128):
        pos = ids[label]-0x8000000
        return rom[pos:pos+size]

    def give(label, species, level):
        op = struct.pack("<BIBBHH", ids["SCR_OP_CALLNATIVE"], ids["ScrCmd_createmon"] + 0x2000000, 0, 6, species, level)
        require(op in code(label, 192), f"{label} missing givemon {species}/{level}")
        return species

    sources = {read(rom, "<BBH", ids["gWildFeebas"])[2]}
    require(sources == {349}, "Route 119 Feebas")
    for label, species, level in (("Route119_WeatherInstitute_2F_EventScript_ReceiveCastform", 351, 25),
                                  ("MossdeepCity_StevensHouse_EventScript_BeldumPokeball", 374, 5),
                                  ("HorizonM92_Kiyo_Gift", 236, 10)):
        sources.add(give(label, species, level))
    for key, (_, _, name, level, _) in GIFTS.items():
        label = "HorizonM164_" + key
        species = ids["SPECIES_" + name.upper()]
        if not level:
            require(struct.pack("<BH", ids["SCR_OP_GIVEEGG"], species) in code(label), label)
        elif key == "Kenya":
            require(struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_HorizonM5_GiveKenya"])
                    in code(label), label)
        elif key == "Dojo":
            give(label, 106, 25)
            give(label, 107, 25)
            # Do not count both alternatives as independent sources.
            continue
        else:
            give(label, species, level)
        sources.add(species)
    for key, (item, name) in FOSSILS.items():
        species = give("HorizonM164_Revive"+key, ids["SPECIES_"+name.upper()], 20)
        require(struct.pack("<BHH", ids["SCR_OP_REMOVEITEM"], ids["ITEM_"+item], 1)
                in code("HorizonM164_Revive"+key), key + " consumption")
        sources.add(species)
    statics = {"HorizonKanto_Snorlax": "SNORLAX", "HorizonM164_Drifloon": "DRIFLOON",
               "HorizonM164_Spiritomb": "SPIRITOMB"}
    for region in ("kanto_legendaries", "johto_m93", "sinnoh_m94a", "sinnoh_m94b"):
        table = world[region]
        for name, row in (table["encounters"] | table.get("box_encounters", {})).items():
            statics[row["script"]] = row.get("species", name.upper())
    for enc in HOENN_ENCOUNTERS:
        if enc.native != "Lati":
            statics[enc.label] = enc.species[0]
    courier = world["m186"]["actors"]["Courier"]["script"]
    require(struct.pack("<BH", ids["SCR_OP_GIVEEGG"], ids["SPECIES_MANAPHY"]) in code(courier),
            "Missing Ranger Egg")
    sources.add(ids["SPECIES_MANAPHY"])
    for name in WILD:
        label = world["m186"]["actors"][name]["script"]
        require(struct.pack("<BHH", ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_HorizonM5_PrepareMythicalBattle"])
                in code(label), name+" preparation")
        statics[label] = name.upper()
    for label, name in statics.items():
        species = ids["SPECIES_"+name]
        op = struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x8004, species)
        require(op in code(label, 224), label + " battle species")
        sources.add(species)
    # TV choice determines the roamer, Southern Island selects its complement.
    for species in (380, 381):
        require(struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x4004, species) in
                code("SouthernIsland_Interior_MapScripts", 160), "Southern Island")
        sources.add(species)
    starters = []
    for region, (_, _, names) in enumerate(LABS):
        group = read(rom, "<3H", ids["sEntries"] + 12*region + 4)
        lab = world["m164"]["actors"][f"Lab{region}"]
        for n, (name, species) in enumerate(zip(names, group, strict=True), 1):
            require(ids["SPECIES_"+name.upper()] == species, "Starter ordering")
            give("HorizonM164_"+name, species, 0x8005)
            level = struct.pack("<BHHBHH", ids["SCR_OP_SETVAR"], 0x8004, region, ids["SCR_OP_SPECIALVAR"],
                                0x8005, ids["SPECIAL_HorizonM5_AdoptionLevel"])
            require(level in code("HorizonM164_"+name), name+" missing regional adoption level")
            check = struct.pack("<BHBBI", ids["SCR_OP_CHECKFLAG"], FLAGS[name], ids["SCR_OP_GOTO_IF"], 0,
                                ids["HorizonM164_"+name])
            skip = struct.pack("<BHHBBI", ids["SCR_OP_COMPARE_VAR_TO_VALUE"], 0x800D, n,
                               ids["SCR_OP_GOTO_IF"], 1, ids["HorizonM164_Skip"+name])
            require(skip + check in code(lab["script"]), "Missing adoption branch " + name)
            require(struct.pack("<BH", ids["SCR_OP_SETFLAG"], FLAGS[name]) in code("HorizonM164_"+name),
                    name+" missing receipt")
        starters.append(group)
    return sources, starters


def audit(receipt, ids, maps):
    world = receipt["conversion"]["m5_world"]
    service = world["m164"]
    require(service["max_px"] <= 208 and ids["MAPSEC_NONE"] == 440, "Dialogue or map ABI")
    owners = {r["flag_id"] for region in BANKS for kind in ("visible", "hidden")
              for r in world[region+"_items"][kind] if 0x1000 <= r["flag_id"] < 0x14C0}
    require(len(owners) == 794 and not owners & reserved_flags(), "Virtual flag collision")
    free = {name: len(set(bank) - owners - reserved_flags()) for name, bank in BANKS.items()}
    for key, actor in service["actors"].items():
        obj = maps.rows(actor["map"])[0][actor["local_id"]-1]
        require(obj[-2] == ids[actor["script"]], key + " script binding")
    passed("Virtual flags remaining", free, "total", sum(free.values()))
    tables = encounters(maps, ids)
    parity(tables, ids, maps)
    wild = {s for area in tables.values() for slots in area.values() for _, _, s in slots if 1 <= s <= 493}
    sources, starters = linked_sources(maps.rom, ids, world)
    graph = evolution_graph(maps.rom, ids)
    trades = {}
    for key, (_, _, request, _, species) in TRADES.items():
        trade = ids["INGAME_TRADE_"+species]
        entry = ids["sIngameTrades"] + trade*60
        offer, = read(maps.rom, "<H", entry+14)
        wanted, = read(maps.rom, "<H", entry+56)
        require(offer == ids["SPECIES_"+species] and wanted == ids["SPECIES_"+request.upper()], key)
        require(struct.pack("<BHH", ids["SCR_OP_SETVAR"], 0x8005, trade) in
                read(maps.rom, "<32s", ids["HorizonM164_"+key])[0], key+" trade binding")
        trades[wanted] = offer
    hoenn = set(read(maps.rom, "<211I", ids["sHoennToNationalOrder"]))
    require(len(hoenn) == 211 and hoenn & MYTHICAL == {385, 386}, "Hoenn order")
    require((wild | sources) & MYTHICAL == MYTHICAL - {489}, "Phione must come from breeding")
    for choices in product(range(3), repeat=4):
        chosen = {group[i] for group, i in zip(starters, choices)}
        adopted = {s for group, i in zip(starters, choices) for j, s in enumerate(group) if i != j}
        require(len(chosen) == 4 and len(adopted) == 8 and chosen.isdisjoint(adopted), "Starter accounting")
        for dojo in (106, 107):
            owned = closure(wild | sources | chosen | adopted | {dojo}, *graph)
            require(trades.keys() <= owned, "Unavailable trade request")
            owned = closure(owned | set(trades.values()), *graph)
            require(NATIONAL <= owned, f"{choices} / {dojo}: missing {sorted(NATIONAL - owned)}")
            require(len(owned & hoenn) == 211, f"Hoenn incomplete {choices}")
    passed("81 starter combinations × both Dojo choices, 162/162 paths, 493/493 National, 211/211 Hoenn")


def speak(g, key):
    actor = g.world["m164"]["actors"][key]
    talk(g, actor["map"], actor["local_id"])


def message(g, key, frames=3600):
    label = "HorizonM164_" + key + "Text"
    g.wait(lambda: g.task("Task_DrawFieldMessage") is not None and g.literal_message_is(label), label, frames, A)


def add_item(g, item, amount=1):
    g.run_fixture(struct.pack("<BHH", g.symbols["SCR_OP_ADDITEM"], g.symbols["ITEM_"+item], amount))


def storage(g, full):
    mon = g.party()
    g.write(g.symbols["gParties"]+100, mon*5 if full else bytes(500))
    g.write(g.symbols["gPartiesCount"], bytes([6 if full else 1]))
    g.write(g.read("gPokemonStoragePtr")+4, mon[:80]*420 if full else bytes(80*420))


def check_mon(g, raw, species, level):
    data = unpack_mon(raw)
    require(data[5] == g.symbols["SPECIES_"+species.upper()], f"Expected {species}, got {data[5]}")
    if not level:
        require(raw[19] & 4, species + " not an Egg")
    else:
        require(raw[84] == level and not raw[19] & 4, f"{species} level {raw[84]}")
    if species == "Dratini":
        require(g.symbols["MOVE_EXTREME_SPEED"] in data[6], "ExtremeSpeed")
    if species == "Spearow":
        from gba_m5_verify import dialogue_bytes
        require(raw[8:13] == dialogue_bytes("KENYA"), "Kenya nickname")


def gifts(g, reset):
    from gba_m83_verify import clear_gym_floor
    for key, (_, _, name, level, _) in GIFTS.items():
        reset()
        if key == "Dratini":
            g.campaign_flag(JOHTO, 183, True)
            g.grant_campaign_badges(JOHTO, 8)
        elif key == "Bill":
            speak(g, key)
            message(g, "Away")
            g.settle("Bill away")
            speak(g, "MetBill")
            message(g, "Greeting")
            g.settle("Bill met")
            require(event_flag(g, FLAGS["MetBill"]), "Bill meeting missing")
        elif key in ("Riley", "Cynthia"):
            g.campaign_flag(SINNOH, 189 if key == "Riley" else 185, True)
            if key == "Cynthia":
                g.campaign_flag(SINNOH, 137, True)
        elif key == "Dojo":
            clear_gym_floor(g, [a for a in g.world["kanto_parity"]["actors"] if a.get("id")])
            train(g)
            speak(g, key)
            message(g, "Koichi")
            g.wait(lambda: g.callback("CB2_InitBattle"), "Koichi battle", 3600, A)
            require(g.read("gTrainerBattleParameter", 16, 2) == 1201, "Koichi ID")
            message(g, key, 18000)
            require(victory(g, 1201), "Kanto HZSV defeat slot 321")
            g.yes(key, accept=False, advance=True)
            g.yes("Decline both", accept=False, advance=True)
            g.settle(key)
        elif key == "Seller":
            block, b2 = g.blocks()
            code = g.gba.read32(g.gba.core, b2+0x44)
            g.write(block+0x490, struct.pack("<I", code ^ 499))
            speak(g, key)
            message(g, key)
            g.yes(key, advance=True)
            message(g, "Poor")
            g.settle(key)
            require(g.money() == 499 and not event_flag(g, FLAGS[key]), "Insufficient funds")
            g.write(g.blocks()[0]+0x490, struct.pack("<I", code ^ 1000))
        money = g.money()
        storage(g, True)
        speak(g, key)
        message(g, key)
        require((g.task("Task_PokemonPicWindow") is not None) == bool(level), key+" preview or hidden Egg")
        require(not event_flag(g, FLAGS[key]), key+" premature receipt")
        g.yes(key, advance=True)
        message(g, "Full" if level else "EggFull")
        g.settle(key)
        require(not event_flag(g, FLAGS[key]) and g.money() == money, key + " failed delivery charged")
        storage(g, False)
        for option in ([name, "Hitmonchan"] if key == "Dojo" else [name]):
            if option == "Hitmonchan":
                set_flags(g, [FLAGS[key]], False)
            speak(g, key)
            message(g, key)
            g.yes(key, accept=option != "Hitmonchan", advance=True)
            if option == "Hitmonchan":
                g.yes("Punch", advance=True)
            if level:
                party_receipt(g, option)
            else:
                message(g, "EggReceipt")
            g.settle(key, 3000)
            require(event_flag(g, FLAGS[key]) and g.money() == money - (500 if key == "Seller" else 0), key)
            check_mon(g, g.party(2 if option == "Hitmonchan" else 1), option, level)
            passed(key, option, level or "Egg", "intro, full refusal, retry, receipt")
        before = g.read("gPartiesCount", 8)
        speak(g, key)
        message(g, "Done")
        g.settle("repeat " + key)
        require(g.read("gPartiesCount", 8) == before, key+" repeat")
    reset()
    storage(g, True)
    g.write(g.read("gPokemonStoragePtr")+4, bytes(80))
    speak(g, "Lapras")
    g.yes("Lapras to PC", advance=True)
    pc_receipt(g, "Lapras")
    g.settle("Lapras to PC")
    stored = g.gba.read(g.read("gPokemonStoragePtr")+4, 80)
    require(unpack_mon(stored+bytes(20))[5] == 131 and event_flag(g, FLAGS["Lapras"]), "PC delivery")
    passed("Lapras sent to the last free PC slot")

    reset()
    kiyo = g.world["johto_m92"]["gifts"]["Tyrogue"]
    g.at((kiyo["map"], kiyo["x"], kiyo["y"] + 1, UP))
    g.run_fixture(struct.pack("<BH", g.symbols["SCR_OP_SETTRAINERFLAG"], kiyo["id"]))
    storage(g, True)
    pc = g.read("gPokemonStoragePtr") + 4
    g.write(pc, bytes(80))
    g.gba.press(A)
    pc_receipt(g, "Tyrogue")
    g.settle("Kiyo's first receipt")
    stored = g.gba.read(pc, 80)
    require(unpack_mon(stored + bytes(20))[5] == 236 and event_flag(g, kiyo["flag_id"]), "Kiyo PC gift")
    g.talk("HorizonM92_Kiyo_AfterText", forbidden="HorizonM92_Kiyo_Intro")
    passed("Kiyo sent Tyrogue to the PC and reserved his repeat dialogue for the next visit")


def items(g, reset):
    for giver, key, item in (("Psychic", "Psychic", "TM29"), ("Wayward", "Wayward", "DRAGON_FANG"),
                             ("Helix", "Helix", "HELIX_FOSSIL"), ("Helix", "Dome", "DOME_FOSSIL"),
                             ("Amber", "Amber", "OLD_AMBER"), ("Skull", "Skull", "SKULL_FOSSIL"),
                             ("Skull", "Armor", "ARMOR_FOSSIL")):
        reset()
        if giver != key:
            # A spent receipt without its fossil now requests a replacement.
            set_flags(g, [FLAGS[giver]], True)
            add_item(g, FOSSILS[giver][0])
        bag = "TM_HM" if item == "TM29" else "ITEMS"
        addr, original = fill(g, bag, "ITEM_TM01" if bag == "TM_HM" else "ITEM_POTION")
        if giver != key:
            g.write(addr, struct.pack("<H", g.symbols["ITEM_"+FOSSILS[giver][0]]))
        speak(g, giver)
        if key != "Wayward":
            message(g, key)
        g.settle("full " + key, 3600)
        require(not event_flag(g, FLAGS[key]), key+" lost on full bag")
        g.write(pocket(g, bag)[0], original)
        speak(g, giver)
        if key != "Wayward":
            message(g, key)
            require(not count(g, "ITEM_"+item, bag), key+" intro")
        g.settle(key, 3600)
        require(event_flag(g, FLAGS[key]) and count(g, "ITEM_"+item, bag) == 1, key+" delivery")
        passed(key, "full Bag retry", item)


def museums(g, reset):
    for museum in ("Pewter", "Oreburgh"):
        for key, (item, species) in FOSSILS.items():
            reset()
            add_item(g, item)
            storage(g, True)
            speak(g, museum)
            message(g, "Revive"+key)
            g.yes(key, advance=True)
            message(g, "Full")
            g.settle("full " + key)
            require(count(g, "ITEM_"+item) == 1, key+" consumed on failure")
            storage(g, False)
            speak(g, museum)
            message(g, "Revive"+key)
            g.yes(key, advance=True)
            party_receipt(g, species)
            g.settle("revival "+key)
            require(not count(g, "ITEM_"+item), key+" retained")
            check_mon(g, g.party(1), species, 20)
            passed(museum, key, "full PC retry", species)


def party_receipt(g, species):
    line = dialogue_bytes(species + " joined your team!")
    g.wait(lambda: g.gba.read(g.symbols["gStringVar4"], len(line)) == line,
           species + " party receipt", 3000, A)
    require(g.task("Task_PokemonPicWindow") is None, "Preview survived delivery")


def pc_receipt(g, species):
    line = dialogue_bytes(species + " was sent to the PC.")
    g.wait(lambda: g.gba.read(g.symbols["gStringVar4"], len(line)) == line,
           species + " PC receipt", 3000, A)
    require(g.task("Task_PokemonPicWindow") is None, "Preview survived delivery")


def guests(rom, ids, maps, out):
    """Take the first starter via each guest opening, including Birch's rescue."""
    from gba_m161_verify import SHOES

    for home in (KANTO, JOHTO):
        with cartridge(rom, ids, out, f"guests-{home}", Game) as (g, shot, _):
            g.maps = maps
            g.begin(home)
            check_mon(g, g.party(0), LABS[home][2][0], 5)
            g.grant_campaign_badges(home, 8)
            if home == JOHTO:
                g.qualify_johto_checkpoint()
            g.at(PROFESSORS[home])
            g.grant_pass(home)
            reset = checkpoint(g)
            for region in ((JOHTO, HOENN, SINNOH) if home == KANTO else (KANTO,)):
                reset()
                if region in (HOENN, SINNOH):
                    g.grant_campaign_badges(JOHTO, 8)
                if region == SINNOH:
                    g.grant_campaign_badges(HOENN, 8)
                    g.set_qualifications(3)
                g.at(g.piers[home])
                g.sail(home, region, first=True)
                if region == SINNOH:
                    g.watch_report()
                    g.place("MAP_SINNOH_LAKE_VERITY", 38, 38, UP)
                    step(g, UP, (38, 37))
                    g.gba.step(18)
                    retry = checkpoint(g, slot=2)
                    storage(g, True)
                    g.choose(2, "Lake Verity with full storage")
                    g.yes("try Piplup")
                    g.settle("full storage refusal")
                    require(not g.flag(region, 227) and g.task("Task_PokemonPicWindow") is None,
                            "Full storage consumed the case or left a preview")
                    pc = g.read("gPokemonStoragePtr") + 4
                    g.write(pc, bytes(80))
                    g.choose(1, "Lake Verity after freeing a PC slot")
                    g.yes("send Chimchar to PC")
                    pc_receipt(g, "Chimchar")
                    require(unpack_mon(g.gba.read(pc, 80) + bytes(20))[5] == ids["SPECIES_CHIMCHAR"],
                            "Wrong starter in storage before Barry")
                    g.wait(lambda: g.callback("CB2_InitBattle"), "Barry after PC receipt", 2000, A)
                    retry()
                    g.choose(0, "Lake Verity case", opened=lambda: picture(shot, out, "lake-verity"))
                    g.yes("confirm Turtwig")
                    g.wait(lambda: g.callback("CB2_InitBattle"), "Barry challenge", 2000, A)
                    species, level = "Turtwig", 30
                elif region == HOENN:
                    g.visit_hoenn()
                    species, level = "Torchic", 27
                else:
                    from gba_m8_verify import BALLS
                    from gba_m83_verify import native_flag
                    name, x, _, dex = BALLS[region][0]
                    g.at((PROFESSORS[region][0], x, 5, UP))
                    retry = checkpoint(g, slot=2)
                    storage(g, True)
                    g.write(g.read("gPokemonStoragePtr") + 4, bytes(80))
                    g.gba.press(A)
                    g.yes("guest starter to PC", advance=True)
                    pc_receipt(g, name)
                    g.settle("guest storage")
                    stored = g.gba.read(g.read("gPokemonStoragePtr") + 4, 80)
                    require(unpack_mon(stored + bytes(20))[5] == dex and not native_flag(g, SHOES),
                            "Guest starter storage or shoe bypass")
                    retry()
                    g.at(PROFESSORS[region])
                    g.starter_menu(region, 0)
                    species, level = LABS[region][2][0], 17
                check_mon(g, g.party(1), species, level)
                require(g.flag(region, 227), species + " starter receipt")
                require(not event_flag(g, SHOES), species + " guest starter granted shoes")
                passed("Home starter Lv. 5, first guest handoff", species, level)


def starters(g, reset):
    for region, (_, _, names) in enumerate(LABS):
        for choice in range(3):
            reset()
            g.campaign_flag(region, 229, (choice+1) & 1)
            g.campaign_flag(region, 230, (choice+1) & 2)
            g.grant_campaign_badges(region, 8)
            if region in (JOHTO, KANTO):
                g.campaign_flag(JOHTO, 212, True)
            elif region == SINNOH:
                g.campaign_flag(SINNOH, 203, True)
            else:
                g.run_fixture(struct.pack("<BHH", g.symbols["SCR_OP_SETVAR"], 0x4085, 7))  # Norman defeated
                set_flags(g, [GAME_CLEAR], True)
            adopted = [name for i, name in enumerate(names) if i != choice]
            if not choice:
                storage(g, True)
                speak(g, f"Lab{region}")
                message(g, adopted[0])
                g.yes("full starter", advance=True)
                message(g, "Full")
                g.settle("full starter")
                require(not event_flag(g, FLAGS[adopted[0]]), "Starter consumed")
                storage(g, False)
            for i, name in enumerate(adopted, 1):
                speak(g, f"Lab{region}")
                message(g, name)
                require(not event_flag(g, FLAGS[name]), name+" intro")
                g.yes(name, advance=True)
                party_receipt(g, name)
                g.settle("adoption")
                check_mon(g, g.party(i), name, 5 if region == g.record()[12] else 17)
                require(event_flag(g, FLAGS[name]) and not event_flag(g, FLAGS[names[choice]]), name)
            passed("Original", names[choice], "recovered", *adopted)


def trades(g, reset):
    for key, (_, _, request, _, species) in TRADES.items():
        reset()
        for valid in (False, True):
            lead(g, request.upper() if valid else "SQUIRTLE")
            speak(g, key)
            message(g, key)
            g.yes(key, advance=True)
            g.choose_storage_party_lead()
            if not valid:
                message(g, "Wrong")
            g.settle(key, 18000)
            require(event_flag(g, FLAGS[key]) == valid, key+" receipt")
            if valid:
                entry = g.symbols["sIngameTrades"] + 60*g.symbols["INGAME_TRADE_"+species]
                raw = g.party()
                nick = script_text(g.maps.rom, entry)
                ot = script_text(g.maps.rom, entry+43)
                require(unpack_mon(raw)[5] == g.symbols["SPECIES_"+species] and raw[8:].startswith(nick)
                        and raw[20:].startswith(ot), key+" species/OT/nickname")
        passed(request, "for", species, "wrong species refused, OT and nickname")


def wild(g, reset):
    """Walk both banks, smash actual rocks, Surf and hook a Super Rod fish."""
    from gba_m56_playtest import _set_hzsv_field_actions

    ids = g.symbols
    tables = encounters(g.maps, ids)
    south = "MAP_JOHTO_DARK_CAVE_SOUTH_SIDE"
    ruins = "MAP_JOHTO_RUINS_OF_ALPH_OUTSIDE"

    def battle():
        return g.callback("CB2_InitBattle")

    def sample(room, kind):
        g.wait(lambda: g.read("gBattle_BG0_Y", 16) == 160, room + " battle", 5000, A)
        raw = g.party(0, enemy=True)
        species, level = unpack_mon(raw)[5], raw[84]
        slots = tables[ids[room]][0, kind]
        if kind == 3:
            slots = slots[5:]
        require(any(s == species and lo <= level <= hi for lo, hi, s in slots),
                f"{room} unexpected species {species} level {level}")
        passed(room, ("land", "Surf", "Rock Smash", "Super Rod")[kind], species, level)

    for room, x, y, kind in ((south, 10, 4, 0), (ruins, 13, 9, 0), ("MAP_SINNOH_ROUTE229", 54, 22, 1)):
        reset()
        g.place(room, x, y, RIGHT)
        if kind:
            g.run_fixture(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_ForcePlayerToStartSurfing"]))
            g.gba.step(60)
        # Walk a four-tile strip in both directions. Stop at battle entry.
        for _ in range(6000):
            if battle():
                break
            if g.tile()[0] == x:
                button = RIGHT
            elif g.tile()[0] == x + 3:
                button = LEFT
            g.gba.step(keys=button)
        require(battle(), room + " no walking encounter")
        sample(room, kind)

    for room, lid in ((south, 1), (ruins, g.world["m164"]["actors"]["RuinsRock"]["local_id"])):
        for attempt in range(32):
            reset()
            _set_hzsv_badges(g, [1, 0, 0, 0])
            _set_hzsv_field_actions(g, 1 << 5)
            g.gba.step(1 + attempt * 5)
            talk(g, room, lid)
            g.yes("Rock Smash", advance=True)
            g.wait(lambda: battle() or g.field_control(), room + " smash", 3000, A)
            if battle():
                break
            require(g.object_tile(lid) is None, room + " rock remained")
        require(battle(), room + " no smash encounter")
        sample(room, 2)

    reset()
    room = "MAP_SINNOH_RESORT_AREA"
    g.place(room, 21, 11, UP)
    add_item(g, "SUPER_ROD")
    g.write(g.blocks()[0] + 0x496, struct.pack("<H", ids["ITEM_SUPER_ROD"]))
    for _ in range(12):
        g.gba.press(4)  # SELECT
        g.wait(lambda: g.task("Task_Fishing") is not None, "Super Rod cast", 300)
        for frame in range(1800):
            task = g.task("Task_Fishing")
            if task is None:
                break
            state = g.read("gTasks", 16, task + 8)
            # Reel only on a bite or acknowledge the result.
            g.gba.step(keys=A if (state in (8, 9) or state >= 11) and frame % 4 == 0 else 0)
        g.wait(lambda: battle() or g.field_control(), "Super Rod result", 1800, A)
        if battle():
            break
        g.gba.step(20)
    require(battle(), "Resort Area failed to hook a fish")
    sample(room, 3)


def statics(g, reset):
    from gba_m85_verify import clear_sinnoh
    for name in ("Drifloon", "Spiritomb"):
        reset()
        train(g)
        g.place("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5, UP)
        clear_sinnoh(g)
        # Put the guaranteed capture in the first slot used by escape_or_catch.
        g.run_fixture(struct.pack("<BHH", g.symbols["SCR_OP_REMOVEITEM"], g.symbols["ITEM_POKE_BALL"], 5))
        add_item(g, "MASTER_BALL", 3)
        if name == "Spiritomb":
            speak(g, "Keystone")
            message(g, "Keystone")
            g.settle("Odd Keystone", 3000)
            require(count(g, "ITEM_ODD_KEYSTONE") == 1, "Keystone gift")
        for action in (RAN, CAUGHT):
            if name == "Spiritomb":
                g.place("MAP_SINNOH_ROUTE_209", 57, 48, RIGHT)
                g.gba.press(A)
            else:
                speak(g, name)
            message(g, name)
            g.wait(lambda: g.callback("CB2_InitBattle"), name+" battle", 5000, A)
            g.wait(lambda: g.read("gBattle_BG0_Y", 16) == 160, name+" menu", 6000, A)
            mon = g.party(0, enemy=True)
            check_mon(g, mon, name, 22 if name == "Drifloon" else 25)
            escape_or_catch(g, action)
            g.settle(name, 18000)
            require(g.read("gBattleOutcome", 8) == action and event_flag(g, FLAGS[name]) == (action == CAUGHT),
                    name+" battle retirement")
            if name == "Spiritomb":
                require(count(g, "ITEM_ODD_KEYSTONE") == int(action == RAN), "Keystone consumption")
        require(unpack_mon(g.party(1))[5] == g.symbols["SPECIES_"+name.upper()], name+" capture")
        if name == "Drifloon":
            g.place("MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE", 20, 81, UP)
            require(not live_object(g, 1), "Captured balloon respawned")
        else:
            g.place("MAP_SINNOH_ROUTE_209", 57, 48, RIGHT)
            g.gba.press(A)
            message(g, "Quiet")
            g.settle("empty tower")
        passed(name, "flee, retry, catch and retirement")


def diplomas(g, reset):
    hoenn = set(read(g.maps.rom, "<211I", g.symbols["sHoennToNationalOrder"])) - MYTHICAL
    for national in (True, False):
        reset()
        set_flags(g, [0x39D], False)  # Hall of Fame admits the Game Designers.
        members = REQUIRED if national else hoenn
        bits = sum(1 << (i-1) for i in members).to_bytes(62, "little")
        for offset in (0x316C, 0x31AA):
            g.write(g.blocks()[0]+offset, bits)
        speak(g, "Diploma")
        if national:
            message(g, "Diploma")
            g.menu(0, "National", advance=True)
        g.wait(lambda: g.task("Task_DiplomaWaitForKeyPress") is not None, "Diploma scene", 4000, A)
        label = "gText_Dex" + ("National" if national else "Hoenn")
        expected = script_text(g.maps.rom, g.symbols[label])
        require(g.gba.read(g.symbols["gStringVar1"], len(expected)) == expected, label)
        g.gba.press(B)
        g.wait(g.field_control, "Diploma return", 1200, B)
        passed(label, len(members), "Game Designer")


def select_item(g, item):
    require(g.read("gBagPosition", 8, 5) == 0, "Expected Items pocket")
    bag = [i for i, _ in struct.iter_unpack("<HH", pocket(g, "ITEMS")[1])]
    delta = bag.index(g.symbols[item]) - g.read("gBagPosition", 16, 8) - g.read("gBagPosition", 16, 18)
    for _ in range(abs(delta)):
        g.gba.press(DOWN if delta > 0 else UP)
    g.gba.press(A)


def rare_candy(g, target):
    add_item(g, "RARE_CANDY")
    g.open_start_action(2)
    g.wait(lambda: g.task("Task_BagMenu_HandleInput") is not None, "Bag", 1200)
    g.gba.step(30)
    select_item(g, "ITEM_RARE_CANDY")
    g.gba.step(30)
    g.gba.press(A)
    g.wait(lambda: g.task("Task_EvolutionScene") is not None, target+" evolution", 6000, A)
    g.wait(lambda: unpack_mon(g.party())[-2] == g.symbols["SPECIES_"+target], target, 6000, A)
    g.wait(g.field_control, target+" return", 6000, B)


def guest_evolution(g, reset):
    """A late adoption must still register all three stages through normal level-ups."""
    reset()
    _set_hzsv_badges(g, [255]*4)
    g.set_qualifications(7)
    g.campaign_flag(SINNOH, 229, False)  # Original choice was Chimchar.
    g.campaign_flag(SINNOH, 230, True)
    g.campaign_flag(SINNOH, 203, True)
    g.write(g.blocks()[0]+HZSV_OFFSET+406, b"\x03")  # Expert
    speak(g, f"Lab{SINNOH}")
    message(g, "Turtwig")
    g.yes("Turtwig", advance=True)
    g.settle("adoption")
    require(event_flag(g, FLAGS["Turtwig"]), "Missing Turtwig receipt")
    # Put the delivered mon first for the Bag helper. Keep its exact data.
    g.write(g.symbols["gParties"], g.party(1)+g.party())
    for i, species in enumerate(("TURTWIG", "GROTLE", "TORTERRA")):
        if i:
            rare_candy(g, species)
        check_mon(g, g.party(), species, 30+i)
        for offset in (0x316C, 0x31AA):  # Seen and caught, National numbers 387 through 389.
            bits = int.from_bytes(g.gba.read(g.blocks()[0]+offset, 62), "little")
            require((bits >> 386) & 7 == (2 << i)-1, (species, "unexpected Pokédex registration"))
        passed("Expert adoption and evolution", species, 30+i, "registered")


def evolutions(g, reset):
    from gba_m85_verify import clear_sinnoh
    from gba_m95_verify import open_floor
    for source, target, area in (("EEVEE", "LEAFEON", "ETERNA_FOREST"),
                                 ("EEVEE", "GLACEON", "ROUTE_217"),
                                 ("MAGNETON", "MAGNEZONE", "MT_CORONET_1F_NORTH_ROOM_1"),
                                 ("NOSEPASS", "PROBOPASS", "MT_CORONET_1F_NORTH_ROOM_1")):
        reset()
        g.place("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5, UP)
        clear_sinnoh(g)
        lead(g, source)
        room = "MAP_SINNOH_"+area
        g.place(room, *open_floor(g.maps, room))
        rare_candy(g, target)
        passed(area, source, target, "Rare Candy")


def cleanups(g, reset):
    from gba_m5_verify import dialogue_bytes
    ids = g.symbols
    for name, face in (("RestNPC", True), ("Rest", False)):
        first, second = read(g.maps.rom, "<BB", ids["HorizonM163_"+name])
        require(first == ids["SCR_OP_LOCKALL"] and (second == ids["SCR_OP_FACEPLAYER"]) == face, name)
    for room in ("MAP_SILPH_CO_9F", "MAP_SINNOH_ROUTE_205_HOUSE"):
        script = g.maps.rows(room)[0][0][-2]
        require(read(g.maps.rom, "<BI", script) == (ids["SCR_OP_GOTO"], ids["HorizonM163_RestNPC"]), room)
    label = script_text(g.maps.rom, ids["HorizonM163_MOVE_MUD_SLAP"])
    require(label == dialogue_bytes("MUD") + bytes([0xAE]) + dialogue_bytes("SLAP"), "MUD-SLAP")
    passed("MUD-SLAP and faceplayer only on NPCs")
    menus = g.world["m163"]["menus"]
    for species, move in (("GIRATINA_ORIGIN", "MOVE_AIR_CUTTER"), ("SHAYMIN_SKY", "MOVE_SYNTHESIS")):
        reset()
        lead(g, species)
        menu, = [name for name, moves in menus.items() if move in moves]
        room, lid = {"ROUTE_212": ("ROUTE_212_HOUSE", 2), "SNOWPOINT_CITY": ("SNOWPOINT_CITY_EAST_HOUSE", 2),
                     "SURVIVAL_AREA": ("SURVIVAL_AREA_HOUSE2", 1)}[menu]
        talk(g, "MAP_SINNOH_"+room, lid)
        g.menu(menus[menu].index(move)-len(menus[menu]), menu, advance=True)
        g.yes("confirm lesson")
        g.choose_storage_party_lead()
        g.settle("teach "+move, 3600)
        require(ids[move] in unpack_mon(g.party())[-1], species+" "+move)
        passed(species, move)


def legacy(rom, ids, maps, world, previous, out):
    from gba_m161_verify import save
    from gba_save_restart_test import Game as Restart

    old, _, prior, original = load_bundle(previous)
    require("HorizonM163_League" in prior and "HorizonM164_Wayward" not in prior, "Expected M16.3")
    old_ids = symbols(old) | prior
    for key, stand in (("Wayward", (57, 54, RIGHT)), ("MetBill", (2, 3, RIGHT)),
                       ("Psychic", (3, 4, UP)), ("RuinsRock", (34, 26, UP))):
        actor = world["m164"]["actors"][key]
        room, lid = actor["map"], actor["local_id"]
        old_objects = original.rows(room)[0]
        objects = maps.rows(room)[0]
        require(len(old_objects) + 1 == len(objects) == lid and all(
            a[:-2] == b[:-2] and a[-1] == b[-1] for a, b in zip(old_objects, objects)), key + " prefix")
        with cartridge(old, old_ids, out, "old-"+key, Game) as (g, _, private):
            g.maps = original
            g.begin(KANTO)
            g.place(room, *stand)
            flash = save(g, private)
        with cartridge(rom, ids, out, "new-"+key, Game, flash=flash) as (g, _, _):
            g.maps = maps
            Restart.continue_game(g)
            g.gba.step(60)
            require(g.map_is(room) and g.object_tile(lid) == objects[-1][2:4], key+" on Continue")
            if key == "RuinsRock":
                require(objects[-1][-2:] == (ids["EventScript_RockSmash"], 1), "Ruins rock binding")
                passed("M16.3 cold Continue", key, lid)
                continue
            g.face_for_step(stand[2])
            g.gba.press(A)
            g.wait(lambda: event_flag(g, FLAGS[key]), key+" cold Continue interaction", 4000, A)
            g.settle(key, 2400)
            passed("M16.3 cold Continue", key, lid)


CASES = (wild, gifts, items, museums, starters, guest_evolution, trades, statics, diplomas, evolutions, cleanups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path, help="M16.3 bundle for the four new object migrations")
    parser.add_argument("--case", choices=["audit", "legacy", "guests", *[fn.__name__ for fn in CASES]])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    if args.case in (None, "audit"):
        audit(receipt, ids, maps)
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    if args.case == "legacy" and not args.previous:
        parser.error("--case legacy requires --previous")
    if args.previous and args.case in (None, "legacy"):
        legacy(rom, ids, maps, receipt["conversion"]["m5_world"], args.previous, args.out)
    if args.case == "legacy":
        return
    if args.case in (None, "guests"):
        guests(rom, ids, maps, args.out)
    if args.case == "guests":
        return
    with cartridge(rom, ids, args.out, "m164", Game) as (g, _, _):
        g.maps = maps
        g.world = receipt["conversion"]["m5_world"]
        g.begin(KANTO)
        block1, block2 = g.blocks()
        code = g.gba.read32(g.gba.core, block2+0x44)
        g.write(block1+0x490, struct.pack("<I", code ^ 100000))
        _set_hzsv_badges(g, [0]*4)
        reset = checkpoint(g)
        for fn in CASES:
            if args.case in (None, fn.__name__):
                fn(g, reset)


if __name__ == "__main__":
    main()
