#!/usr/bin/env python3
"""Exercise M17.3 menus, lost-item recovery and revival on disposable libmGBA cartridges."""

import argparse
from pathlib import Path
import struct

from gba_m2b_verify import SECURE_OFFSET, unpack_mon
from gba_m3_verify import A, ARRIVALS, B, DOWN, KANTO, LEFT, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import dialogue_bytes
from gba_m9_verify import load_bundle, read, require
from gba_m15_verify import count, fill
from gba_m83_verify import native_flag
from gba_m85_verify import clear_sinnoh
from gba_m86_verify import cartridge, text_width
from gba_m95_verify import GAME_CLEAR
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m161_verify import save
from gba_m162_verify import checkpoint
from gba_m163_verify import talk
from gba_m164_verify import add_item, check_mon, message, select_item
from gba_m165_verify import abi
from gba_m171_verify import done, fossils, gift, keystone, legacy_loss
from gba_save_restart_test import Game as Restart

ROOT, CLAW = "ITEM_ROOT_FOSSIL", "ITEM_CLAW_FOSSIL"
ITEMS = (ROOT, CLAW, "ITEM_HELIX_FOSSIL", "ITEM_DOME_FOSSIL", "ITEM_OLD_AMBER",
         "ITEM_SKULL_FOSSIL", "ITEM_ARMOR_FOSSIL", "ITEM_ODD_KEYSTONE")
CHOICE = {ROOT: 0x14F, CLAW: 0x150}
HIDE_UNDERPASS = 0x36A
STATE, WHICH = 0x40C4, 0x40C5
TUNNEL = "MAP_ROUTE114_FOSSIL_MANIACS_TUNNEL"
DEVON = "MAP_RUSTBORO_CITY_DEVON_CORP_2F"
FOUND = "HorizonM5_FoundFossilText"


def wait_task(g, name, key=0):
    g.wait(lambda: g.task(name) is not None, name, 1800, key)
    g.gba.step(45)


def economy(g, reset):
    reset()
    for item in ITEMS:
        add_item(g, item.removeprefix("ITEM_"))
    add_item(g, "POTION")
    money = g.money()
    g.open_start_action(2)
    wait_task(g, "Task_BagMenu_HandleInput")
    for item in ITEMS:
        select_item(g, item)
        wait_task(g, "Task_ItemContext_SingleRow")
        # BagMenu.contextMenuItemsPtr follows the tilemap and sprite/window state.
        actions, size = struct.unpack("<I4xB", g.gba.read(g.read("gBagMenu")+0x820, 9))
        require(g.read("gSpecialVar_ItemId", 16) == g.symbols[item]
                and size == 2 and g.gba.read(actions, size) == bytes([3, 4]), "Expected Give/Cancel "+item)
        g.gba.press(DOWN)  # Former Toss position now selects Cancel.
        g.gba.press(A)
        wait_task(g, "Task_BagMenu_HandleInput")
        require(count(g, item) == 1 and g.money() == money, "Bag changed "+item)
        passed("Bag Give/Cancel only", item)
    select_item(g, "ITEM_POTION")
    wait_task(g, "Task_ItemContext_MultipleRows")
    actions, size = struct.unpack("<I4xB", g.gba.read(g.read("gBagMenu")+0x820, 9))
    require(size == 4 and g.gba.read(actions, size) == bytes([0, 3, 1, 4]), "Potion Use/Give/Toss/Cancel")
    g.wait(g.field_control, "leave Bag", 1800, B)
    g.place("MAP_CERULEAN_CITY_MART", 4, 3, LEFT)
    g.gba.press(A)
    wait_task(g, "Task_ShopMenu", A)
    g.gba.press(DOWN)
    g.gba.press(A)
    wait_task(g, "Task_BagMenu_HandleInput")
    for item in ITEMS:
        select_item(g, item)
        g.gba.step(40)
        text = g.gba.read(g.symbols["gStringVar4"], 100).split(b"\xff")[0]
        require(g.read("gSpecialVar_ItemId", 16) == g.symbols[item]
                and dialogue_bytes("I can't buy that.") in text, "Missing Mart refusal "+item)
        wait_task(g, "Task_BagMenu_HandleInput", A)
        require(count(g, item) == 1 and g.money() == money, "Sold "+item)
        passed("Mart refused", item, "zero income, item retained")
    select_item(g, "ITEM_POTION")
    g.wait(lambda: g.money() > money, "sell ordinary Potion", 2400, A)
    g.wait(lambda: g.task("Task_ShopMenu") is not None, "leave Sell", 2400, B)
    require(not count(g, "ITEM_POTION"), "Potion sale")
    passed("Ordinary Potion retains Toss and Sell")
    g.wait(g.field_control, "leave Mart", 1800, B)


def pc(g, reset):
    reset()
    g.place(ARRIVALS[KANTO], 1, 2, UP)
    slots = g.blocks()[0]+0x498  # SaveBlock1.pcItems, unencrypted ItemSlot entries.
    entries = b"".join(struct.pack("<HH", g.symbols[item], 1) for item in ITEMS)
    g.write(slots, entries)
    g.gba.press(A)
    wait_task(g, "PlayerPCProcessMenuInput", A)
    g.gba.press(A)
    wait_task(g, "ItemStorageMenuProcessInput")
    for key in (DOWN, DOWN, A):
        g.gba.press(key)
    wait_task(g, "ItemStorage_ProcessInput")
    task = g.task("ItemStorage_ProcessInput")
    require(g.read("gTasks", 16, task+8+3*2) == 1, "PC is not in Toss mode")
    for i, item in enumerate(ITEMS):
        if i:
            g.gba.press(DOWN)
        require(sum(struct.unpack("<HH", g.gba.read(g.symbols["gPlayerPCItemPageInfo"], 4))) == i,
                "Wrong PC selection "+item)
        g.gba.press(A)
        wait_task(g, "ItemStorage_HandleErrorMessageInput")
        g.gba.press(B)
        wait_task(g, "ItemStorage_ProcessInput")
        require(g.gba.read(slots, len(entries)) == entries, "PC Toss removed "+item)
        passed("PC Toss refused", item)
    g.wait(g.field_control, "leave PC", 2400, B)


def holder(g, item, store):
    mon = bytearray(g.party())
    pid, ot, data, growth, *_ = unpack_mon(mon)
    struct.pack_into("<H", data, growth+2, g.symbols[item])
    struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 65535)
    struct.pack_into("<12I", mon, SECURE_OFFSET, *(w ^ pid ^ ot for w in struct.unpack("<12I", data)))
    if store == "box":
        g.write(g.read("gPokemonStoragePtr")+4+419*80, mon[:80])
    else:
        ids = g.symbols
        g.write(ids["gParties"]+100, mon)
        g.write(ids["gPartiesCount"], b"\x02")
        g.run_fixture(struct.pack("<BHHBH", ids["SCR_OP_SETVAR"], 0x8004, 1, ids["SCR_OP_SPECIAL"],
                                  ids["SPECIAL_StoreSelectedPokemonInDaycare"]))
        require(g.read("gPartiesCount", 8) == 1, "Day Care deposit")


def maniac(g, expected=(), *, full=False):
    if native_flag(g, GAME_CLEAR):
        g.place(TUNNEL, 6, 6, UP)
    else:
        g.place(TUNNEL, 5, 4, UP)
    before = sum(count(g, item) for item in (ROOT, CLAW))
    g.gba.press(A)
    if full:
        message(g, "BagFull")
    else:
        wait_task(g, "Task_DrawFieldMessage")
        require(g.literal_message_is(FOUND) == (before < len(expected)), "Unexpected recovery dialogue")
    g.settle("Fossil Maniac", 3600)
    require([count(g, item) for item in (ROOT, CLAW)] == [int(item in expected) for item in (ROOT, CLAW)],
            f"Wrong fossil inventory, expected {expected}")


def held(g, reset):
    for store in ("box", "daycare"):
        for item, giver in (("ITEM_OLD_AMBER", "Amber"), ("ITEM_ODD_KEYSTONE", "Keystone"),
                            (ROOT, None), (CLAW, None)):
            reset()
            if giver == "Keystone":
                g.place("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5, UP)
                clear_sinnoh(g)
            if giver:
                gift(g, giver, giver, item)
                legacy_loss(g, item)
            else:
                g.place(TUNNEL, 5, 4, UP, flags=[CHOICE[item]], clear=[HIDE_UNDERPASS])
            holder(g, item, store)
            if giver:
                done(g, giver, item)
            else:
                maniac(g)
            passed(store, item, "no duplicate")


def legacy_flash(bundle, first, out):
    rom, _, ids, maps = load_bundle(bundle)
    with cartridge(rom, symbols(rom) | ids, out, "legacy", Game) as (g, _, private):
        g.maps = maps
        g.begin(KANTO)
        # Route 111 clears the initial hide bit after the tower collapses.
        g.place(TUNNEL, 5, 4, UP, flags=[CHOICE[first]], clear=[HIDE_UNDERPASS])
        add_item(g, first.removeprefix("ITEM_"))
        legacy_loss(g, first)
        return save(g, private)


def recover(g, first, other):
    require(native_flag(g, CHOICE[first]) and not native_flag(g, HIDE_UNDERPASS), "Legacy flags")
    maniac(g, [first])
    maniac(g, [first])
    passed(first, "only chosen fossil before Underpass")
    # Use the real Underpass pickup and object removal to earn the second fossil.
    g.place("MAP_DESERT_UNDERPASS", 132, 11, UP, flags=[GAME_CLEAR])
    g.gba.press(A)
    g.settle("Underpass", 3600)
    require(native_flag(g, HIDE_UNDERPASS) and count(g, other) == 1, "Underpass pickup")
    for item in (first, other):
        legacy_loss(g, item)
    slots, original = fill(g, "ITEMS", "ITEM_POTION")
    maniac(g, full=True)
    g.write(slots, original)
    maniac(g, [ROOT])
    maniac(g, [ROOT, CLAW])
    maniac(g, [ROOT, CLAW])
    passed(first, "Underpass, Bag-full retry, both restored exactly once")


def devon(g, first, other):
    for slot, item in enumerate((first, other), 1):
        remaining = [other] if slot == 1 else []
        talk(g, DEVON, 5)
        g.yes("Devon handoff", advance=True)
        if slot == 1:
            g.menu(1 if first == ROOT else 0, "Select fossil", advance=True)
        g.settle("Devon accepts fossil")
        require(not count(g, item) and g.save_variable(STATE) == 1
                and g.save_variable(WHICH) == (1 if item == ROOT else 2), "Devon handoff "+item)
        maniac(g, remaining)
        g.place(DEVON, 14, 9, UP)
        require(g.save_variable(STATE) == 2, "Devon ready")
        maniac(g, remaining)
        talk(g, DEVON, 5)
        g.yes("Decline nickname", accept=False, advance=True)
        g.settle("Devon pickup", 3600)
        check_mon(g, g.party(slot), "Lileep" if item == ROOT else "Anorith", 20)
        require(not g.save_variable(STATE), "Revival not completed")
        maniac(g, remaining)
        passed(item, "Devon pending, ready, revived, retired")


def hoenn(rom, ids, maps, out, previous):
    for index, (first, other) in enumerate(((ROOT, CLAW), (CLAW, ROOT))):
        source = previous[index] if previous else rom.parent
        flash = legacy_flash(source, first, out)
        with cartridge(rom, ids, out, "recover", Game, flash=flash) as (g, _, private):
            g.maps = maps
            Restart.continue_game(g)
            g.gba.step(60)
            abi(g)
            passed("Cold Continue from", source)
            recover(g, first, other)
            flash = save(g, private)
        with cartridge(rom, ids, out, "recovered", Game, flash=flash) as (g, _, _):
            g.maps = maps
            Restart.continue_game(g)
            g.gba.step(60)
            abi(g)
            require(all(count(g, item) == 1 for item in (ROOT, CLAW)), "Cold Continue lost fossil")
            passed(first, "recovered pair survived cold Continue")
            devon(g, first, other)
            abi(g)


def main():
    cases = (economy, pc, held, fossils, keystone)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--previous", type=Path, nargs=2, metavar=("ALPHA_2_0", "ALPHA_2_1"))
    parser.add_argument("--case", choices=["hoenn", *(fn.__name__ for fn in cases)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    for label in (FOUND, "HorizonM164_BagFullText"):
        width = text_width(maps.rom, widths, ids, label)
        require(0 < width <= 208, label)
        passed(label, width, "px")
    for name in ("PlayerPCProcessMenuInput", "ItemStorageMenuProcessInput", "ItemStorage_ProcessInput",
                 "ItemStorage_HandleErrorMessageInput"):
        ids[name] &= ~1
    if args.case != "hoenn":
        with cartridge(rom, ids, args.out, "m173", Game) as (g, _, _):
            g.maps = maps
            g.world = receipt["conversion"]["m5_world"]
            g.begin(KANTO)
            reset = checkpoint(g)
            for fn in cases:
                if args.case in (None, fn.__name__):
                    fn(g, reset)
                    abi(g)
    if args.case in (None, "hoenn"):
        hoenn(rom, ids, maps, args.out, args.previous)


if __name__ == "__main__":
    main()
