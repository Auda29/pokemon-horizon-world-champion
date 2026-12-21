#!/usr/bin/env python3
"""Exercise the M5 Mythical quests, native battles and Day Care in libmGBA."""

import argparse
from pathlib import Path
import struct

from ds_to_gba.mythicals_m186 import IDS, PATHS, PREFIX, WILD
from gba_m2b_verify import unpack_mon
from gba_m3_verify import A, B, DOWN, HOENN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import DIRECTIONS, symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import FOLLOWER, live_object
from gba_m8_verify import picture
from gba_m9_verify import CAUGHT, RAN, WON, escape_or_catch, load_bundle, read, require, save_fixture, travel, walk_portal
from gba_m15_verify import linked_objects, viewport
from gba_m56_playtest import _set_hzsv_badges
from gba_m84_verify import set_flags
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge, text_width
from gba_m95_verify import GAME_CLEAR
from gba_m121_verify import Game
from gba_m132_verify import passed
from gba_m162_verify import checkpoint
from gba_m163_verify import lead, talk
from gba_m164_verify import NATIONAL, add_item, message, speak, storage
from gba_m184_verify import register, release
from gba_save_restart_test import Game as SaveGame, HZSV_OFFSET

QUESTS = {"Mew": "Journal", "Celebi": "Kurt", "Jirachi": "Comet", "Deoxys": "Meteor",
          "Darkrai": "DarkraiPath", "Shaymin": "ShayminPath", "Arceus": "ArceusPath"}
FERRIES = {"Mew": ("Chart", "Mainland", (22, 7), (12, 19)),
           "Deoxys": ("Meteor", "Home", (8, 2), (15, 24))}
SUMMON = {"Celebi", "Jirachi"}


def audit(ids, maps, data):
    require(data["maps"] == IDS and all(ids[k] == v for k, v in IDS.items()), "Kanto and Sinnoh suffixes")
    # Check every stone on the actual approach, including the actor's tile.
    # A normal upper layer covers both sprites even though the path is walkable.
    row = data["actors"]["Shaymin"]
    x, y = row["position"]
    width, _, cells, _, _, limit = maps.grid(ids[row["map"]])
    attrs, = read(maps.rom, "<I", ids["gTileset_HorizonParadise"] + 16)
    require(all(cells[(y+2)*width+x+dx] == 0x3001 for dx in (-1, 0, 1)), "Shaymin approach spacing")
    paving = [(x+dx, y+dy) for dx in range(-2, 3) for dy in (-1, 0, 1)] + [(x, y+i) for i in range(3, 7)]
    for px, py in paving:
        cell = cells[py*width+px]
        index = (cell & 1023) - limit
        require(18 <= index < 34 and not cell & 0xC00 and read(maps.rom, "<H", attrs + 2*index) == (0x1000,),
                f"Flower Paradise paving at {(px, py)} would obstruct the approach")
    peaks = (0, 0, 0)
    for room in data["palettes"]:
        objects = maps.rows(room)[0]
        values = palette_count(maps.rom, ids, objects), viewport(list(linked_objects(objects, ids))), len(objects)
        peaks = tuple(map(max, peaks, values))
    require(peaks[0] <= 14 and peaks[1] <= 16 and peaks[2] <= 64, peaks)
    for key, row in data["actors"].items():
        objects, _, _, signs, _ = maps.rows(row["map"])
        lid, target = row["local_id"], ids[row["script"]]
        if lid:
            require(objects[lid-1][-2] == target, key+" object")
            if key == "Deoxys":
                require(lid == 1 and [(o[0], o[-1]) for o in objects] == [(1, 15), (2, 31)]
                        and objects[1][-2] == target and objects[0][2:4] == objects[1][2:4],
                        "Birth Island triangle and Deoxys must preserve their original flag owners")
        else:
            require(any((x, y) == tuple(row["position"]) and ptr == target for x, y, _, ptr in signs), key)
        if key in WILD:
            # NOT_EQUAL covers both Teleport outcomes as well as KOs and escapes.
            guard = struct.pack("<BHHBBI", ids["SCR_OP_COMPARE_VAR_TO_VALUE"], 0x800D, CAUGHT,
                                ids["SCR_OP_GOTO_IF"], 5, ids[PREFIX+"Withdraw"])
            receipt = struct.pack("<BHHBHH", ids["SCR_OP_SETVAR"], 0x8004, data["flags"][key.upper()],
                                  ids["SCR_OP_SPECIALVAR"], 0x800D, ids["SPECIAL_HorizonM5_SetMythicalFlag"])
            require(guard + receipt in read(maps.rom, "<160s", target)[0], key+" catch-only receipt")
    widths = read(maps.rom, "<256B", ids["gFontNormalLatinGlyphWidths"])
    labels = [k for k in ids if k.startswith(PREFIX) and k.endswith(("Text", "Intro"))] + ["HorizonM164_PerfectText"]
    peak = max(text_width(maps.rom, widths, ids, k) for k in labels)
    require(peak <= 208 and len(labels) >= 24, "Dialogue")
    passed("Linked map bindings, palette / viewport / template peaks", peaks, len(labels), "texts,", peak, "px")


def ledger(g):
    return int.from_bytes(g.record()[479:483], "little")


def bit(g, key):
    return 1 << g.world["m186"]["flags"][key.upper()]


def actor(g, key):
    return g.world["m186"]["actors"][key]


def interact(g, key):
    row = actor(g, key)
    if key == "Journal":
        # The research room has a scripted stairway instead of a warp tile.
        g.place(row["map"], 3, 3, DOWN)
        g.gba.press(A)
        return
    if row["local_id"]:
        talk(g, row["map"], row["local_id"])
    else:
        x, y = row["position"]
        g.place(row["map"], x, y+1, UP)
        g.gba.press(A)


def gate(g, name):
    key = QUESTS.get(name, "Courier")
    if name == "Darkrai":
        g.campaign_flag(SINNOH, 203, True)
    elif name in ("Mew", "Celebi"):
        g.grant_campaign_badges(KANTO if name == "Mew" else JOHTO, 8)
    elif name == "Arceus":
        _set_hzsv_badges(g, [255]*4)
        g.set_qualifications(7)
    interact(g, key)
    g.settle(name+" refusal", 4000)
    require(not ledger(g) and g.map_is(actor(g, key)["map"]), name+" early access")
    if name in ("Mew", "Celebi"):
        g.grant_campaign_badges(KANTO if name == "Mew" else JOHTO, 7)
        g.campaign_flag(JOHTO, 212, True)
        interact(g, key)
        g.settle(name+" seven badges", 4000)
        require(not ledger(g), name+" unlocked with only seven badges")
    if name in SUMMON or name == "Mew":
        interact(g, "Chart" if name == "Mew" else name+"Call")
        g.settle(name+" missing quest", 3000)
        require(not ledger(g), name+" early receipt")
        if name in SUMMON:
            require(not live_object(g, actor(g, name)["local_id"]), name+" early summon")
        else:
            require(g.map_is(actor(g, "Chart")["map"]), "Early passage")
    _set_hzsv_badges(g, [255]*4)
    g.set_qualifications(7)
    g.campaign_flag(JOHTO, 212, True)
    g.campaign_flag(SINNOH, 203, True)
    g.campaign_flag(HOENN, 208, True)
    set_flags(g, [GAME_CLEAR, 0x3016], True)
    passed(name, "prerequisite refusal")


def arrive(g, dest):
    g.wait(lambda: g.map_is(dest) and g.field_control(), "warp to "+dest, 3000, A)
    g.gba.step(40)
    require(g.field_control() and not g.map_entry(g.tile()) & 0xC00, dest+" landing")


def ferry(g, name, returning=False):
    key, back, enter, leave = FERRIES[name]
    port, dock, room = (actor(g, n)["map"] for n in (key, back, name))
    if returning:
        walk_portal(g, g.maps, room, dock, point=leave)
        travel(g, g.maps, adjacent=tuple(actor(g, back)["position"]),
               inactive_coords=[r[:2] for r in g.maps.rows(dock)[2]])
        g.gba.press(A)
        g.yes(back, advance=True)
        arrive(g, port)
    else:
        interact(g, key)
        g.yes(key, advance=True)
        arrive(g, dock)
        walk_portal(g, g.maps, dock, room, point=enter,
                    inactive_coords=[r[:2] for r in g.maps.rows(dock)[2]])


def enter(g, name, *, approach=False):
    row = actor(g, name)
    if name in FERRIES:
        ferry(g, name)
    elif name in PATHS:
        interact(g, QUESTS[name])
        g.yes(name, advance=True)
        arrive(g, row["map"])
        require(g.tile() == PATHS[name][1], name+" arrival")
    else:
        interact(g, name+"Call")
        g.settle(name+" appearance", 3000)
    if approach and name in ("Darkrai", "Deoxys", "Mew"):
        # Approach from the west so the follower trails behind the player.
        x, y = row["position"]
        travel(g, g.maps, goal=(x-3, y))
        travel(g, g.maps, goal=(x-(2 if name == "Darkrai" else 1), y))
        g.face_for_step(RIGHT)
    elif approach:
        travel(g, g.maps, goal=(15, 16))
        g.face_for_step(UP)
    elif name not in SUMMON:
        travel(g, g.maps, adjacent=tuple(row["position"]))
    g.gba.step(30)


def leave(g, name):
    if name in FERRIES:
        ferry(g, name, returning=True)
    elif name in PATHS:
        _, arrival, _, back, _ = PATHS[name]
        travel(g, g.maps, goal=arrival)
        g.gba.step(18, DOWN)
        arrive(g, actor(g, QUESTS[name])["map"])
        require(g.tile() == back, name+" return")
    else:
        g.place("MAP_KANTO_VERMILION_CITY_HARBOR_GATE", 7, 8, UP)


def check_shaymin(frame, top):
    """Measure the crown, outline and bare stone at native GBA resolution."""
    require(frame.size == (240, 160), "Unexpected native frame size")
    pixels = [frame.getpixel((x, y)) for x in range(110, 130) for y in range(top, top+20)]
    crown = sum(g > r+15 and g > b+36 for r, g, b in pixels)
    outline = sum(max(rgb) < 80 for rgb in pixels)
    stone = sum(r > 225 and g > 210 and 160 < b < 220 for r, g, b in pixels)
    require(crown >= 32 and outline >= 16 and stone >= 100,
            f"Obscured Shaymin at 1x: crown {crown}, outline {outline}, stone {stone}")
    passed("Shaymin at 1x", crown, "crown,", outline, "outline,", stone, "stone pixels")


def wild(g, shot, out, name):
    gate(g, name)
    if name in ("Mew", "Celebi", "Jirachi", "Shaymin"):
        offset = g.blocks()[1]+0x30
        day, shift = struct.unpack("<hb", g.gba.read(offset, 3))
        carry, shift = divmod(shift+g.read("gLocalTime", 8, 2)-12, 24)
        g.write(offset, struct.pack("<hb", day+carry, shift))
    if name == "Mew":
        interact(g, "Ash")
        g.yes("Mansion entry", advance=True)
        arrive(g, actor(g, "Journal")["map"])
        travel(g, g.maps, adjacent=tuple(actor(g, "Journal")["position"]))
        g.gba.press(A)
        g.settle("sea chart", 3200)
        travel(g, g.maps, goal=(7, 5))
        g.gba.step(18, DOWN)
        arrive(g, actor(g, "Ash")["map"])
        require(g.tile() == (7, 11), "Mansion exit")
    elif name in SUMMON:
        interact(g, QUESTS[name])
        g.settle(name+" unlock", 3200)
    train(g)
    add_item(g, "MASTER_BALL", 3)
    row = actor(g, name)
    unlocked = bit(g, name+"_Unlocked")
    species = g.symbols["SPECIES_"+name.upper()]
    floor, offset, cap = WILD[name][2]
    for outcome, mode, delta in ((WON, 0, 0), (RAN, 1, -3), (RAN, 2, 4), (CAUGHT, 3, 8)):
        g.write(g.blocks()[0]+HZSV_OFFSET+406, bytes([mode]))
        g.prepare_campaign_party()
        approach = name in ("Darkrai", "Shaymin", "Deoxys", "Mew") and outcome == WON
        enter(g, name, approach=approach)
        require(ledger(g) == unlocked and live_object(g, row["local_id"]), name+" missing on entry")
        if outcome == WON:
            frame = picture(shot, out, name)
        if approach and name == "Darkrai":
            x, y = row["position"]
            require((g.tile(), g.object_tile(FOLLOWER), g.object_tile(row["local_id"]))
                    == ((x-2, y), (x-3, y), (x, y)), "Darkrai approach spacing")
            travel(g, g.maps, adjacent=(x, y))
            g.gba.step(30)
        elif approach and name == "Shaymin":
            check_shaymin(frame, 20)
            travel(g, g.maps, goal=(15, 15))
            g.gba.step(30)
            check_shaymin(picture(shot, out, name+"-near"), 36)
            travel(g, g.maps, adjacent=tuple(row["position"]))
            g.gba.step(30)
        g.gba.press(A)
        if outcome == WON and name in ("Mew", "Deoxys"):
            if name == "Mew":
                for direction in (LEFT, RIGHT):
                    g.wait(lambda: live_object(g, 1)[24] & 15 == DIRECTIONS[direction], "Mew turns", 180)
                picture(shot, out, "Mew-turn")
            else:
                g.wait(lambda: g.task("Task_DestroyDeoxysRock") is not None, "triangle reaction", 300)
            g.wait(lambda: g.literal_message_is(PREFIX+name+"Intro"), name+" island scene", 1200)
            g.gba.step(120)
            if name == "Deoxys":
                require(not live_object(g, 1) and live_object(g, 2), "Rock did not yield to Deoxys")
            else:
                require(live_object(g, 1)[24] & 15 == DIRECTIONS[LEFT], "Mew did not look back at the player")
            picture(shot, out, "Mew-grass" if name == "Mew" else "Deoxys-reveal")
        g.wait(lambda: g.callback("CB2_InitBattle"), name+" battle", 4000, A)
        g.wait(lambda: g.read("gBattle_BG0_Y", 16) == 160, name+" action menu", 6000, A)
        mon = g.party(0, enemy=True)
        level = min(cap, max(floor, 78+offset)) + delta
        require((unpack_mon(mon)[5], mon[84]) == (species, level), (name, mon[84], level))
        if outcome == CAUGHT:
            g.gba.step(30)
            picture(shot, out, name+"-expert")
        escape_or_catch(g, outcome)
        g.settle(name+" battle result", 18000)
        require(g.read("gBattleOutcome", 8) == outcome, (name, outcome, g.read("gBattleOutcome", 8)))
        require(ledger(g) == unlocked | (bit(g, name) if outcome == CAUGHT else 0), name+" receipt")
        require(not live_object(g, row["local_id"]), name+" did not withdraw")
        if name == "Deoxys":
            require(not live_object(g, 2), "Deoxys did not withdraw")
        if name in SUMMON:
            g.gba.press(A)
            g.settle(name+" same visit")
            require(not live_object(g, row["local_id"]), name+" summoned twice")
        leave(g, name)
        passed(name, "level", level, "outcome", outcome, "return")
    require(unpack_mon(g.party(1))[5] == species, name+" capture")
    enter(g, name)
    require(not live_object(g, row["local_id"]), name+" retired actor")
    if name == "Deoxys":
        require(not live_object(g, 2), "Deoxys still present after capture")
    passed(name, "permanent retirement")


def special(g, name, slot):
    return struct.pack("<BHHBH", g.symbols["SCR_OP_SETVAR"], 0x8004, slot,
                       g.symbols["SCR_OP_SPECIAL"], g.symbols["SPECIAL_"+name])


def hatch(g, slot, species):
    egg = g.party(slot)
    require(egg[19] & 4 and unpack_mon(egg)[5] == species, "Wrong Egg")
    g.start_fixture(special(g, "EggHatch", slot))
    g.gba.step(120)  # The hatch task initially shares the overworld callback.
    g.wait(g.field_control, "hatching", 6000, B)
    g.gba.step(45)
    mon = g.party(slot)
    require(not mon[19] & 4 and unpack_mon(mon)[5] == species, "Wrong hatchling")


def eggs(g):
    gate(g, "Manaphy")
    storage(g, True)
    courier = actor(g, "Courier")
    g.place(courier["map"], 10, 5, DOWN)
    travel(g, g.maps, adjacent=tuple(courier["position"]))
    g.gba.press(A)
    g.settle("full party")
    require(not ledger(g) and g.read("gPartiesCount", 8) == 6, "Lost Egg on full party")
    travel(g, g.maps, goal=(10, 10))
    require(g.object_tile(1) == (10, 9) and g.object_tile(2) == (9, 10), "Ferry and Envoy")
    travel(g, g.maps, goal=(10, 5))
    passed("Canalave entrance to courier, ferry and Envoy, and back")
    storage(g, False)
    interact(g, "Courier")
    g.settle("Egg delivery", 3000)
    interact(g, "Courier")
    g.settle("repeat visit")
    require(ledger(g) == bit(g, "Manaphy") and g.read("gPartiesCount", 8) == 2, "Egg duplication")
    hatch(g, 1, 490)
    passed("Manaphy Egg full party, retry, receipt, hatch and repeat visit")
    g.run_fixture(special(g, "StoreSelectedPokemonInDaycare", 1))
    spare = g.party()
    lead(g, "DITTO")
    g.write(g.symbols["gParties"], spare+g.party())
    g.write(g.symbols["gPartiesCount"], b"\x02")
    g.run_fixture(special(g, "StoreSelectedPokemonInDaycare", 1))
    require(g.read("gPartiesCount", 8) == 1, "Day Care deposit")
    g.run_fixture(special(g, "GiveEggFromDaycare", 0))
    hatch(g, 1, 489)
    passed("Native Day Care Manaphy + Ditto, Phione Egg and hatch")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("/tmp/hz186/screens"))
    parser.add_argument("--case", choices=["audit", *QUESTS, "eggs", "diploma"])
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    world = receipt["conversion"]["m5_world"]
    audit(ids, maps, world["m186"])
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    saved = None
    with cartridge(rom, ids, args.out, "m186", Game) as (g, shot, private):
        g.maps, g.world = maps, world
        g.begin(KANTO)
        reset = checkpoint(g)
        try:
            for name in QUESTS:
                if args.case in (None, name):
                    reset()
                    wild(g, shot, args.out, name)
                    if name == "Arceus":
                        saved = save_fixture(g, private, args.out, "hall-of-origin")
            if args.case in (None, "eggs"):
                reset()
                eggs(g)
                release(g, reset, cases=(("MANAPHY", False, None), ("MANAPHY", True, "complete")))
            if args.case in (None, "diploma"):
                reset()
                set_flags(g, [0x39D], False)
                register(g, NATIONAL)
                speak(g, "Diploma")
                message(g, "Perfect")
                g.gba.step(320)
                picture(shot, args.out, "complete")
                passed("Lilycove 493 recognition")
        except Exception:
            picture(shot, args.out, "failure")
            raise
    if saved:
        flash, snapshot, _ = saved
        with cartridge(rom, ids, args.out, "m186-reload", Game, flash) as (g, _, _):
            g.maps, g.world = maps, world
            require(SaveGame.continue_game(g) == snapshot, "Hall of Origin save mismatch")
            g.gba.step(60)
            require(g.map_is(actor(g, "Arceus")["map"]) and not live_object(g, actor(g, "Arceus")["local_id"]),
                    "Arceus returned on Continue")
            leave(g, "Arceus")
            passed("Hall of Origin cold Continue, retirement and descent")


if __name__ == "__main__":
    main()
