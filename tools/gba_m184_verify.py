#!/usr/bin/env python3
"""Check M18.4 linked stocks and dialogue, then use native menus in libmGBA."""

import argparse
from pathlib import Path
import struct

from ds_to_gba.pokedex_m164 import FLAGS, TRADES
from ds_to_gba.regional_services_m5 import MART_TIERS
from ds_to_gba.services_m163 import SHOPS
from ds_to_gba.world_championship_m5 import MART_ITEMS
from gba_m3_verify import A, B, KANTO, DOWN, RIGHT, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import dialogue_bytes, dialogue_lines
from gba_m9_verify import load_bundle, read, require
from gba_m15_verify import count, linked_objects, pocket, viewport
from gba_m84_verify import set_flags
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge, script_text, text_width
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m162_verify import checkpoint
from gba_m163_verify import buy, lead, sellers, talk
from gba_m164_verify import REQUIRED, encounters, message, speak
from gba_m173_verify import economy, pc, wait_task

PRICES = {
    3000: "FIRE_STONE WATER_STONE THUNDER_STONE LEAF_STONE",
    5000: "MOON_STONE SUN_STONE DAWN_STONE DUSK_STONE SHINY_STONE ICE_STONE OVAL_STONE",
    6000: ("LINKING_CORD METAL_COAT DRAGON_SCALE KINGS_ROCK UPGRADE DEEP_SEA_TOOTH DEEP_SEA_SCALE PRISM_SCALE "
           "TM31 TM17 TM40 TM44"),
    8000: "DUBIOUS_DISC PROTECTOR ELECTIRIZER MAGMARIZER REAPER_CLOTH RAZOR_CLAW RAZOR_FANG",
    9600: ("LUCK_INCENSE ODD_INCENSE ROCK_INCENSE SEA_INCENSE LAX_INCENSE ROSE_INCENSE "
           "PURE_INCENSE FULL_INCENSE WAVE_INCENSE"),
    12000: "TM13 TM24 TM35 TM26 TM29 TM30",
}
HINTS = {
    "MossRock": ("Moss Rock", "Eevee", "Leafeon"),
    "IceRock": ("Ice Rock", "Eevee", "Glaceon"),
    "Magnet": ("magnetic field", "Magneton", "Nosepass", "Magnezone", "Probopass"),
    **{giver: ("Eterna Forest", "Route", "friendship") for giver in ("Bill", "Celadon", "Bebe")},
    "Mindy": ("Everstone", "Linking Cord", "Poké Mart", "department store", "without trading"),
}
REFUSAL = "Last of its line! Keep it."
REFUSAL_DE = "Letztes seiner Art! Behalte es."


def audit(ids, maps, actors):
    stocks = {"HorizonM163_Stock"+key: items.split() for key, items in SHOPS.items()}
    for tier in MART_TIERS:
        stocks[f"HorizonM5_Stock{tier}"] = [i for t, names in MART_TIERS.items() if t <= tier for i in names]
    stocks["HorizonWorld_MartStock"] = MART_ITEMS
    stocks["HorizonM92_Herbs_Stock"] = SHOPS["Herbs"].split()
    for label, names in stocks.items():
        actual = read(maps.rom, f"<{len(names)+1}H", ids[label])
        require(actual == (*[ids["ITEM_"+i] for i in names], 0), label)
    prices = {i: cost for cost, names in PRICES.items() for i in names.split()}
    sold = set().union(*stocks.values())
    require(prices.keys() <= sold, "Special item absent")
    for item in sorted(sold):
        price, = read(maps.rom, "<I", ids["gItemsInfo"] + 48*ids["ITEM_"+item])
        require(price > 0 and price == prices.get(item, price), f"{item} price {price}")
    passed(len(stocks), "stock lists,", len(sold), "positive prices,", len(prices), "exact special prices")

    choices = b"".join(struct.pack("<BIH", ids["SCR_OP_DYNMULTIPUSH"], ids["HorizonM164_"+key+"Text"], value)
                       for key, value in (("National", 1), ("Hoenn", 0), ("Cancel", 2)))
    require(choices in read(maps.rom, "<64s", ids["HorizonM164_Diploma"])[0], "Diploma choices")
    peaks = (0, 0, 0)
    for key in (*HINTS, "Diploma"):
        actor = actors["Haunter" if key == "Mindy" else key]
        objects = maps.rows(actor["map"])[0]
        require(objects[actor["local_id"]-1][-2] == ids[actor["script"]], key+" binding")
        values = palette_count(maps.rom, ids, objects), viewport(list(linked_objects(objects, ids))), len(objects)
        peaks = tuple(map(max, peaks, values))
    require(peaks[0] <= 14 and peaks[1] <= 16 and peaks[2] <= 64, peaks)
    passed("Hint and diploma maps, OBJ palettes / viewport / templates", peaks)
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    for key in (*HINTS, "Diploma", "National", "Hoenn", "Cancel"):
        label = "HorizonM164_"+key+"Text"
        width = text_width(maps.rom, widths, ids, label)
        raw = b"\0".join(dialogue_lines(script_text(maps.rom, ids[label])))
        require(0 < width <= 208 and all(dialogue_bytes(word) in raw for word in HINTS.get(key, ())), label)
        if key in ("National", "Hoenn", "Cancel"):
            require(raw == dialogue_bytes(key), label)
        passed(label, width, "px")
    require(sum(widths[c] for c in dialogue_bytes(REFUSAL)) <= 144, "PC window overflow")
    wild = {s for area in encounters(maps, ids).values() for group in area.values() for _, _, s in group}
    for _, _, request, _, species in TRADES.values():
        entry = ids["sIngameTrades"] + ids["INGAME_TRADE_"+species]*60
        wanted, = read(maps.rom, "<H", entry+56)
        require(wanted == ids["SPECIES_"+request.upper()] and wanted in wild, request)
    passed("All six trade requests have wild encounters")


def shopping(g, reset):
    for price, names in PRICES.items():
        for item in names.split():
            reset()
            tm = item.startswith("TM")
            stock = "Machines" if tm else "Stones"
            room, lid, _, stand = next(row for row in sellers() if row[2] == stock)
            talk(g, room, lid, stand)
            before = g.money()
            buy(g, "HorizonM163_Stock"+stock, SHOPS[stock].split(), item)
            require(before - g.money() == price, item+" checkout")
            g.gba.press(A)
            wait_task(g, "Task_ShopMenu", A)
            g.gba.press(DOWN)
            g.gba.press(A)
            wait_task(g, "Task_BagMenu_HandleInput")
            name = "TM_HM" if tm else "ITEMS"
            index = g.symbols["POCKET_"+name]
            for _ in range(5):
                if g.read("gBagPosition", 8, 5) == index:
                    break
                g.gba.press(RIGHT, 45)
            require(g.read("gBagPosition", 8, 5) == index, name)
            slots = [i for i, _ in struct.iter_unpack("<HH", pocket(g, name)[1])]
            cursor = sum(g.read("gBagPosition", 16, off+index*2) for off in (8, 18))
            delta = slots.index(g.symbols["ITEM_"+item]) - cursor
            for _ in range(abs(delta)):
                g.gba.press(DOWN if delta > 0 else UP)
            paid = g.money()
            g.gba.press(A)
            g.wait(lambda: g.money() > paid, "sale of "+item, 2000, A)
            require(g.money()-paid == price//2 < price and not count(g, "ITEM_"+item, name), item+" resale")
            passed(item, "buy", price, "sell", g.money()-paid)


def register(g, members):
    bits = sum(1 << (i-1) for i in members).to_bytes(62, "little")
    for offset in (0x316C, 0x31AA):
        g.write(g.blocks()[0]+offset, bits)


FAMILY_DEX = {
    "LILEEP": (345, 346),
    "MANAPHY": (490, 489),
    "BELDUM": (374, 375, 376),
    "DRIFLOON": (425, 426),
    "EEVEE": (133, 134, 135, 136, 196, 197, 470, 471),
}


def release_cases():
    yield from (
        ("LILEEP", False, None), ("RIOLU", True, None), ("PORYGON", False, None),
        ("BULBASAUR", True, None), ("LILEEP", True, "box"), ("RIOLU", False, "egg"),
        ("PORYGON", True, "daycare"), ("BULBASAUR", False, "party"), ("LILEEP", False, "complete"),
        ("MANAPHY", False, "phione-egg"),
    )
    for base, evolved in (("BELDUM", "METANG"), ("DRIFLOON", "DRIFBLIM"), ("EEVEE", "VAPOREON")):
        yield base, False, None
        yield base, True, None
        yield base, False, "cursor"
        yield evolved, False, None
        yield base, False, "egg"
        yield base, True, "daycare"
        yield base, False, "complete"


def release(g, reset, cases=None):
    ids = g.symbols
    executed = list(cases if cases is not None else release_cases())
    for species, party, other in executed:
        cursor = other == "cursor"
        reset()
        lead(g, "RATTATA")
        spare = g.party()
        # lead() sets 10 PP. Start at full PP so native healing on Place
        # leaves the cursor target byte-identical after a refused release.
        lead(g, species, moves=("EARTHQUAKE",))
        target = g.party()
        if other == "daycare":
            g.write(ids["gParties"]+100, target)
            g.write(ids["gPartiesCount"], b"\x02")
            g.run_fixture(struct.pack("<BHHBH", ids["SCR_OP_SETVAR"], 0x8004, 1, ids["SCR_OP_SPECIAL"],
                                      ids["SPECIAL_StoreSelectedPokemonInDaycare"]))
            require(g.read("gPartiesCount", 8) == 1, "Day Care deposit")
        register(g, FAMILY_DEX[species] if other == "complete" else (ids["SPECIES_"+species],))
        box = g.read("gPokemonStoragePtr")+4
        g.write(ids["gParties"], (target if party else spare) + spare*3)
        g.write(ids["gPartiesCount"], b"\x04")
        if not party:
            g.write(box, target[:80])
        if other == "box":
            g.write(box+419*80, target[:80])
        if other == "party":
            g.write(ids["gParties"]+100, target)
        if other in ("egg", "phione-egg"):
            hatchling = "PHIONE" if other == "phione-egg" else species
            g.run_fixture(struct.pack("<BH", ids["SCR_OP_GIVEEGG"], ids["SPECIES_"+hatchling]))
            require(g.party(4)[19] & 4, hatchling+" Egg")
        g.start_fixture(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_ShowPokemonStorageSystemPC"]))
        wait_task(g, "Task_PCMainMenu")
        if cursor:
            g.gba.press(DOWN)  # Move Pokémon
            g.gba.press(DOWN)
        elif not party:
            g.gba.press(DOWN)
        g.gba.press(A)
        wait_task(g, "Task_PokeStorageMain")
        g.gba.press(A)
        wait_task(g, "Task_OnSelectedMon")
        if cursor:
            g.gba.press(A)  # Move
            wait_task(g, "Task_PokeStorageMain")
            require(g.gba.read(box, 80) == bytes(80), "Move did not vacate box")
            g.gba.press(A)
            wait_task(g, "Task_OnSelectedMon")
        for _ in range(4 if cursor else 3):
            g.gba.press(DOWN)
        g.gba.press(A, 40)
        addr = ids["gParties"] if party else box
        allowed = other in ("box", "party", "daycare", "egg", "complete")
        if allowed:
            require(g.task("Task_ReleaseMon") is not None, f"{species} blocked with {other}")
            g.gba.press(UP)
            g.gba.press(A)
            g.wait(lambda: g.task("Task_PokeStorageMain") is not None, "release "+species, 2000, A)
            require(g.gba.read(addr, 80) == (spare[:80] if party else bytes(80)), "Release did not clear target")
        else:
            refusal = REFUSAL_DE if getattr(g, "lang", "en") == "de" else REFUSAL
            require(g.task("Task_OnSelectedMon") is not None and
                    dialogue_bytes(refusal) in g.gba.read(g.read("sStorage"), 0x4000), "No refusal "+species)
            g.gba.press(B)
            wait_task(g, "Task_PokeStorageMain")
            if cursor:
                g.gba.press(A)
                wait_task(g, "Task_OnSelectedMon")
                g.gba.press(A)  # Place the refused Pokémon back in its box
                wait_task(g, "Task_PokeStorageMain")
            require(g.gba.read(addr, 80) == target[:80], "Refused target changed")
        result = "released with "+other if allowed else "refused"
        if other == "phione-egg":
            result += " with Phione Egg"
        if other == "complete":
            size = len(FAMILY_DEX[species])
            result += f" {size}/{size}"
        passed("Cursor" if cursor else "Party" if party else "Box", species, result)
    passed(f"PC family release checks ({len(executed)}/{len(executed)})")
    return len(executed)


def hints(g, reset):
    for key in HINTS:
        reset()
        if key in ("Bill", "Mindy"):
            set_flags(g, [FLAGS["MetBill" if key == "Bill" else "Haunter"]], True)
        speak(g, "Haunter" if key == "Mindy" else key)
        message(g, key)
        passed("NPC hint", key)


def diplomas(g, reset):
    for row, choice in enumerate(("National", "Hoenn", "Cancel", "B")):
        reset()
        set_flags(g, [0x39D], False)
        register(g, REQUIRED)
        speak(g, "Diploma")
        message(g, "Diploma")
        g.wait(lambda: any(g.task(task) is not None for task in (
            "Task_HandleMultichoiceInput", "Task_HandleScrollingMultichoiceInput")), "Diploma choices", 2400, A)
        g.gba.step(20)
        if choice == "B":
            g.gba.press(B)
        else:
            for _ in range(row):
                g.gba.press(DOWN)
            g.gba.press(A)
        if row < 2:
            wait_task(g, "Task_DiplomaWaitForKeyPress")
            expected = script_text(g.maps.rom, g.symbols["gText_Dex"+choice])
            require(g.gba.read(g.symbols["gStringVar1"], len(expected)) == expected, choice)
            g.gba.press(B)
        g.wait(g.field_control, choice+" return without another prompt", 1200)
        passed("Lilycove", choice)


CASES = (release, diplomas, hints, shopping, economy, pc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("/tmp/hz184/m184"))
    parser.add_argument("--case", choices=["audit", *(fn.__name__ for fn in CASES)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    if args.case in (None, "audit"):
        audit(ids, maps, receipt["conversion"]["m5_world"]["m164"]["actors"])
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    # Non-Task_ callbacks used by the M17.3 PC Toss checks carry the Thumb bit.
    for name in ("PlayerPCProcessMenuInput", "ItemStorageMenuProcessInput", "ItemStorage_ProcessInput",
                 "ItemStorage_HandleErrorMessageInput"):
        ids[name] &= ~1
    with cartridge(rom, ids, args.out, "m184", Game) as (g, _, _):
        g.maps = maps
        g.world = receipt["conversion"]["m5_world"]
        g.lang = receipt.get("lang", "en")
        g.begin(KANTO)
        block, b2 = g.blocks()
        g.write(block+0x490, struct.pack("<I", g.gba.read32(g.gba.core, b2+0x44) ^ 100000))
        reset = checkpoint(g)
        for fn in CASES:
            if args.case in (None, fn.__name__):
                fn(g, reset)


if __name__ == "__main__":
    main()
