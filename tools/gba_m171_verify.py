#!/usr/bin/env python3
"""Check M17.1 in the linked M5 release and on disposable libmGBA cartridges."""

import argparse
from contextlib import ExitStack, contextmanager
import ctypes
from pathlib import Path
import struct

from ds_to_gba.donor_items_m5 import BANKS, reserved_flags
from ds_to_gba.pokedex_m164 import FLAGS, FOSSILS
from ds_to_gba.services_m163 import SHOPS
from gba_m2a_verify import WARP, WAITSTATE
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, DOWN, JOHTO, KANTO, RIGHT, UP
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import dialogue_bytes, dialogue_lines, linked_trainer_count, linked_world_totals
from gba_m9_verify import CAUGHT, audit_budgets, escape_or_catch, event_flag, linked_header_names, load_bundle, read, require
from gba_m15_verify import count, fill, pocket
from gba_m56_playtest import _elf_symbols, parse_all_elf_map_symbols
from gba_m83_verify import native_flag
from gba_m85_verify import clear_sinnoh
from gba_m86_verify import cartridge, script_text, text_width
from gba_m95_verify import GAME_CLEAR, open_floor
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m161_verify import save
from gba_m162_verify import checkpoint
from gba_m163_verify import buy, lead, sellers, talk
from gba_m164_verify import add_item, check_mon, message, rare_candy, speak
from gba_m165_verify import abi
from gba_save_restart_test import Game as Restart

HILL = "MAP_TRAINER_HILL_ENTRANCE"
ACTIVE = 0x40D6
DIALOGUE = {
    "HorizonM14_JOHTO_UNION_CAVE_B2F_7_After": "A gentle LAPRAS swims in the deep water",
    "HorizonM14_JOHTO_ROUTE35_8_After": "I practice my fire act by the pond.",
    "HorizonM14_SINNOH_ROUTE_212_NORTH_5_Intro": "on patrol",
    "HorizonM14_SINNOH_ROUTE_212_NORTH_5_After": "Safe travels, citizen!",
    "HorizonSinnoh_LeaderFantinaAfterRematchText": "you swept the stage",
    "HorizonM5_HillClosedText": "Trainer Hill is closed",
}


def audit(receipt, ids, maps):
    audit_budgets(receipt, [])
    sizes = {k: size for k, _, size, _ in _elf_symbols(maps.elf) if k == "gTrainers"}
    require(sizes["gTrainers"] == linked_trainer_count(ids)*3*52 and ids["MAPSEC_NONE"] == 440
            and receipt["measured"]["save_block1_bytes"] == 14144, "M5 ABI")
    headers = linked_header_names(maps)
    names = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items() if p in headers}
    world = receipt["conversion"]["m5_world"]
    map_count, warp_count = linked_world_totals(world)
    require(len(names) == len(headers) == map_count and sum(len(maps.rows(n)[1]) for n in names.values()) == warp_count,
            "Map or warp count")
    owners = [r["flag_id"] for region in BANKS for kind in ("visible", "hidden")
              for r in world[region+"_items"][kind] if 0x1000 <= r["flag_id"] < 0x14C0]
    reserved = reserved_flags()
    require(len(set(owners)) == len(owners) and not set(owners) & reserved
            and 1216-len(owners)-len(reserved) == 340, "Virtual flags")
    passed(f"{map_count} maps, {warp_count} warps, 340 free flags, {linked_trainer_count(ids)} trainers, MAPSEC_NONE 440", receipt["measured"])
    # SpeciesInfo.evolutions and the 12-byte Evolution stride match M16.4.
    ptr, = read(maps.rom, "<I", ids["gSpeciesInfo"] + 264*ids["SPECIES_EEVEE"] + 160)
    targets = []
    for i in range(32):
        method, _, target, params = read(maps.rom, "<HHH2xI", ptr + 12*i)
        if method == 0xFFFF:
            break
        if method != 3 and params:
            targets.append(target)
    require([n for n in targets if n in (470, 471, 196, 197)] == [470, 471, 196, 197],
            "Eevee conditional evolution priority")
    passed("Linked Eevee location evolutions before friendship")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    lines = dict(DIALOGUE)
    for key in ("Keystone", "Helix", "Dome", "Amber", "Skull", "Armor"):
        lines["HorizonM164_Replace"+key+"Text"] = "Lost yours?"
    for label, fragment in lines.items():
        raw = b"\0".join(dialogue_lines(script_text(maps.rom, ids[label])))
        width = text_width(maps.rom, widths, ids, label)
        require(dialogue_bytes(fragment) in raw and 0 < width <= 208, label)
        passed(label, width, "px")


@contextmanager
def watch_read(gba, bits, address):
    """Count emulated ARM loads, including silent open-bus reads."""
    # The runner pins libmGBA 0.10.2 Linux x86-64. Verify the ARMCore.memory
    # slot against its exported function before installing a forwarding callback.
    cpu = ctypes.c_void_p.from_address(gba.core).value
    slot = ctypes.c_void_p.from_address(cpu + {32: 304, 8: 320}[bits])
    original = ctypes.cast(getattr(gba.lib, f"GBALoad{bits}"), ctypes.c_void_p).value
    require(slot.value == original, "Unexpected libmGBA ARMCore layout")
    load = ctypes.CFUNCTYPE(ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p)
    forward = load(original)
    hits = total = 0

    @load
    def observe(core, target, cycles):
        nonlocal hits, total
        total += 1
        if target == address:
            hits += 1
        return forward(core, target, cycles)

    slot.value = ctypes.cast(observe, ctypes.c_void_p).value
    try:
        yield
    finally:
        slot.value = original
    require(total and not hits, f"{hits} reads at {address:#x} in {total} loads")
    passed("Trainer Hill", total, f"{bits}-bit loads, zero reads at {address:#x}")


def hill(rom, ids, maps, out):
    with cartridge(rom, ids, out, "hill-save", Game) as (g, _, private):
        g.maps = maps
        g.begin(KANTO)
        g.warp("MAP_EVER_GRANDE_CITY_POKEMON_CENTER_1F", 8, 6)
        g.league_checkpoint()
        # At 24 badges Wallace fields the six-member team checked by finish_wallace.
        for region in (JOHTO, KANTO):
            g.grant_campaign_badges(region, 8)
        g.start_wallace()
        g.finish_wallace()
        g.finish_credits(1)
        g.place("MAP_ROUTE111", 31, 114, UP)
        flash = save(g, private)
    with cartridge(rom, ids, out, "hill", Game, flash=flash) as (g, _, _):
        g.maps = maps
        Restart.continue_game(g)
        g.gba.step(60)
        require(native_flag(g, GAME_CLEAR) and g.map_is("MAP_ROUTE111") and g.record()[13] == 2,
                "Post-Wallace fixture")
        # Route 111 resets this variable too. Seed the stale state after its scripts.
        g.run_fixture(struct.pack("<BHH", ids["SCR_OP_SETVAR"], ACTIVE, 1))
        require(g.save_variable(ACTIVE) == 1, "Stale flag setup")
        passed("Cold Continue, post-Wallace Route 111 fixture")
        visit_hill(g)
        abi(g)


def visit_hill(g):
    def closed(label):
        g.wait(lambda: g.task("Task_DrawFieldMessage") is not None, label, 600)
        require(g.literal_message_is("HorizonM5_HillClosedText"), label)
        g.settle(label)
        require(g.map_is(HILL) and g.save_variable(ACTIVE) == 0, label+" activated Hill")
        passed(label, g.tile())

    with ExitStack() as watches:
        # The disabled data pointer can disappear under LTO. Watch the
        # NULL-relative floor count itself independently of symbol retention.
        watches.enter_context(watch_read(g.gba, 8, 6))
        if "sHillData" in g.symbols:
            watches.enter_context(watch_read(g.gba, 32, g.symbols["sHillData"]))
        g.cross(UP, HILL)
        require(not g.save_variable(ACTIVE), "Stale challenge on arrival")
        # A legacy player can stand on the trigger itself, facing across the counter.
        g.place(HILL, 9, 6, RIGHT)
        g.gba.press(A)
        closed("Receptionist")
        g.place(HILL, 9, 7, UP)
        g.gba.press(UP)
        closed("Approach")
        require(g.tile() == (9, 7), "Approach did not push back")
        g.place(HILL, 9, 2, UP)
        g.gba.press(UP)
        closed("Stairs")
        g.place(HILL, 9, 15, DOWN)
        g.gba.press(DOWN, 25)
        require(g.tile() == (9, 16), "Missed exit mat")
        g.cross(DOWN, "MAP_ROUTE111")
        require(not g.save_variable(ACTIVE), "Active after exit")
        passed("Exit to Route 111")
        for floor in ("1F", "2F", "3F", "4F", "ROOF"):
            room = "MAP_TRAINER_HILL_"+floor
            group, number = divmod(g.symbols[room], 256)
            g.start_fixture(struct.pack("<BHHBBBBhhB", g.symbols["SCR_OP_SETVAR"], ACTIVE, 1,
                                        WARP, group, number, 255, 9, 6, WAITSTATE))
            g.wait(lambda: g.map_is(room), floor, 600)
            g.arrived(HILL)
            require(g.tile() == (9, 7) and not g.save_variable(ACTIVE), floor)
        passed("All five upper maps return to the lobby")


def legacy_loss(g, item):
    """Simulate an item lost on a save predating the M17.3 menu protections."""
    require(count(g, item) == 1, "Missing before loss "+item)
    g.run_fixture(struct.pack("<BHH", g.symbols["SCR_OP_REMOVEITEM"], g.symbols[item], 1))
    require(not count(g, item), "Legacy loss fixture "+item)


def gift(g, giver, key, item, *, replace=False):
    speak(g, giver)
    message(g, ("Replace" if replace else "") + key)
    require(not count(g, item), "Received before introduction")
    g.settle(key, 3600)
    require(count(g, item) == 1 and event_flag(g, FLAGS[key]), "Missing "+key)


def done(g, giver, item):
    before = count(g, item)
    speak(g, giver)
    message(g, "Done")
    g.settle(giver)
    require(count(g, item) == before, "Duplicate "+item)


def keystone(g, reset):
    reset()
    train(g)
    g.place("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5, UP)
    clear_sinnoh(g)
    add_item(g, "MASTER_BALL", 3)
    item = "ITEM_ODD_KEYSTONE"
    gift(g, "Keystone", "Keystone", item)
    done(g, "Keystone", item)
    legacy_loss(g, item)
    _, original = fill(g, "ITEMS", "ITEM_POTION")
    speak(g, "Keystone")
    message(g, "ReplaceKeystone")
    message(g, "BagFull")
    g.settle("Bag full")
    require(not count(g, item) and event_flag(g, FLAGS["Keystone"]), "Full Bag")
    g.write(pocket(g, "ITEMS")[0], original)
    gift(g, "Keystone", "Keystone", item, replace=True)
    g.place("MAP_SINNOH_ROUTE_209", 57, 48, RIGHT)
    g.gba.press(A)
    message(g, "Spiritomb")
    g.wait(lambda: g.callback("CB2_InitBattle"), "Spiritomb battle", 5000, A)
    g.wait(lambda: g.read("gBattle_BG0_Y", 16) == 160, "Spiritomb menu", 6000, A)
    escape_or_catch(g, CAUGHT)
    g.settle("Spiritomb", 18000)
    require(event_flag(g, FLAGS["Spiritomb"]) and not count(g, item)
            and unpack_mon(g.party(1))[5] == g.symbols["SPECIES_SPIRITOMB"], "Tower completion")
    done(g, "Keystone", item)
    passed("Route 208 replacement, full Bag retry, Spiritomb capture and retirement")


def fossils(g, reset):
    for giver, options in (("Helix", ("Helix", "Dome")), ("Amber", ("Amber",)), ("Skull", ("Skull", "Armor"))):
        reset()
        for key in options:
            gift(g, giver, key, "ITEM_"+FOSSILS[key][0])
        for slot, key in enumerate(options, 1):
            fossil, species = FOSSILS[key]
            item = "ITEM_"+fossil
            done(g, giver, item)
            legacy_loss(g, item)
            gift(g, giver, key, item, replace=True)
            speak(g, "Oreburgh" if giver == "Skull" else "Pewter")
            message(g, "Revive"+key)
            g.yes(key, advance=True)
            g.settle("Revive "+key)
            check_mon(g, g.party(slot), species, 20)
            require(not count(g, item), "Unspent "+item)
            done(g, giver, item)
            passed(key, "replacement,", species, "revival and retirement")


def stones(g, reset):
    reset()
    room, lid, shop, stand = next(row for row in sellers() if row[2] == "Stones")
    stock = SHOPS[shop].split()
    for item in ("LUCK_INCENSE", "ODD_INCENSE", "ROCK_INCENSE", "ICE_STONE", "SEA_INCENSE",
                 "LAX_INCENSE", "ROSE_INCENSE", "PURE_INCENSE", "FULL_INCENSE", "WAVE_INCENSE"):
        talk(g, room, lid, stand)
        buy(g, "HorizonM163_StockStones", stock, item)
        passed(room, "bought", item)


def eevee(g, reset):
    for area, hour, target in (("ETERNA_FOREST", 12, "LEAFEON"), ("ROUTE_217", 22, "GLACEON"),
                               ("ROUTE_208", 12, "ESPEON"), ("ROUTE_208", 22, "UMBREON")):
        reset()
        g.place("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 6, 5, UP)
        clear_sinnoh(g)
        lead(g, "EEVEE", friendship=255)
        offset = g.blocks()[1]+0x30
        day, shift = struct.unpack("<hb", g.gba.read(offset, 3))
        carry, shift = divmod(shift+g.read("gLocalTime", 8, 2)-hour, 24)
        g.write(offset, struct.pack("<hb", day+carry, shift))
        room = "MAP_SINNOH_"+area
        g.place(room, *open_floor(g.maps, room))
        require(g.read("gTimeOfDay", 8) == (1 if hour == 12 else 3), "RTC setup")
        rare_candy(g, target)
        passed(area, hour, "255 friendship Eevee, Rare Candy ->", target)


CASES = (keystone, fossils, stones, eevee)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--case", choices=["audit", "hill", *(fn.__name__ for fn in CASES)])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    if args.case in (None, "audit"):
        audit(receipt, ids, maps)
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    if args.case in (None, "hill"):
        hill(rom, ids, maps, args.out)
    if args.case == "hill":
        return
    with cartridge(rom, ids, args.out, "m171", Game) as (g, _, _):
        g.maps = maps
        g.world = receipt["conversion"]["m5_world"]
        g.begin(KANTO)
        block1, block2 = g.blocks()
        code = g.gba.read32(g.gba.core, block2+0x44)
        g.write(block1+0x490, struct.pack("<I", code ^ 100000))
        abi(g)
        reset = checkpoint(g)
        for fn in CASES:
            if args.case in (None, fn.__name__):
                fn(g, reset)
                abi(g)
        passed("HZSV v3, 1024 bytes, 66 reserved bytes zero")


if __name__ == "__main__":
    main()
