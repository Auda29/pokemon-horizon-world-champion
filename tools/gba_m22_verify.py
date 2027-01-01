#!/usr/bin/env python3
"""Cold Continue matrix for advanced Horizon careers, using adjacent .gba/.elf pairs.

Run with --previous OLD_EN.gba OLD_DE.gba --current NEW_EN.gba NEW_DE.gba.
Requires libmGBA 0.10.2, Pillow and Node.js. Each writer starts a new game
and uses native Save twice. Each reader boots a fresh process with a private
copy of the battery and boards all four regional ferries after Continue.
"""
import argparse
from itertools import pairwise
from pathlib import Path
import struct
import tempfile

from gba_m2a_verify import CALLNATIVE, FLAG_SYS_POKEMON_GET, SETFLAG, SETVAR
from gba_m3_verify import A, HOENN, JOHTO, KANTO, REGIONS, SINNOH, region_offset
from gba_m4_kanto_verify import fresh_process
from gba_m4_sinnoh_battery import decode_flash, native_save, sector_sizes
from gba_m5_verify import LOBBY, SEED, STATE, WorldGame
from gba_m86_verify import cartridge
from gba_m182_verify import check_inspectors, continue_recovery, menu_status
from gba_save_restart_test import (FLASH_BYTES, HZSV_OFFSET, SECTOR_BYTES, SECTORS_PER_SLOT, SYMBOLS,
                                   elf_symbols, flash_hzsv, require, validate_hzsv)

REQUIRED = SYMBOLS | {pier[0] for pier in WorldGame.piers} | {LOBBY} | set("""
    MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F gMapGroups Task_HandleMultichoiceInput
    sGlobalScriptContext sGlobalScriptContextStatus gParties gPartiesCount gBagPockets
    sStartMenuCursorPos ScrCmd_createmon sSaveSlotLayout Task_HorizonChooseStartRegion
    gHorizonM3Text_OakWelcome sCurrentStartMenuActions sNumStartMenuActions
""".split())
HORIZON_ENTRY_PROLOGUE = 228
FERRY_ROUTE = (JOHTO, KANTO, HOENN, SINNOH, JOHTO)
PARTY = (157, 3, 257, 395, 149, 448)


def party_script(game, start, end):
    return b"".join(struct.pack("<BIBBHHI", CALLNATIVE, game.symbols["ScrCmd_createmon"] | 1,
                                0, slot, PARTY[slot], 80 + slot, 0) for slot in range(start, end))


def seed_career(game):
    game.new_game(KANTO)
    setup = struct.pack("<BH", SETFLAG, FLAG_SYS_POKEMON_GET)
    setup += party_script(game, 0, 4)
    game.warp(LOBBY, 8, 8, setup)
    game.gba.step(60)
    record = bytearray(game.record())
    for region, pier in enumerate(game.pier_ids):
        start = region_offset(region)
        record[start] = 0xff
        record[start + 4 + 224//8] |= 0b1011  # Travel enabled, visited, starter received.
        record[start + 4 + HORIZON_ENTRY_PROLOGUE // 8] |= 1 << (HORIZON_ENTRY_PROLOGUE % 8)
        struct.pack_into("<I", record, start + 36, pier)
    record[region_offset(KANTO) + 4 + 248//8] |= 1  # Home Travel Pass.
    record[region_offset(JOHTO) + 4 + 212//8] |= 1 << (212 % 8)  # Indigo.
    record[region_offset(HOENN) + 4 + 200//8] |= 3  # Champion and first reward.
    game.write(game.blocks()[0] + HZSV_OFFSET, record)


def progress(game, generation):
    record = game.record()
    validate_hzsv(record)
    state = game.snapshot()
    party = PARTY[:4] if generation == 1 else PARTY
    require(game.read("gPartiesCount", 8) == len(party) and tuple(state["species"]) == party,
            f"Missing party members: {state['species']}")
    require(game.map_is(LOBBY) and state["save_counter"] == generation, "Wrong stadium or generation")
    require(record[12:14] == bytes((KANTO, 7)) and game.badges() == [255]*4, "Lost badges or seals")
    require(game.flag(KANTO, 248) and all(state["piers"]) and all(state["starter_flags"])
            and all(game.flag(r, 224) and game.flag(r, 225) and game.flag(r, HORIZON_ENTRY_PROLOGUE)
                    for r in range(4)), "Lost travel progress")
    require(game.flag(HOENN, 200) and game.flag(HOENN, 201)
            and game.titles() == (3 if generation == 1 else 5), "Lost titles")
    require((game.save_variable(STATE), game.save_variable(SEED)) == (generation + 1, 1),
            "Wrong title defense round or seed")
    return state


def write_career(rom, ids, out):
    with cartridge(rom, ids, out, "advanced") as (game, _, private):
        seed_career(game)
        snapshots = {}
        for generation in (1, 2):
            # Distinct party, HZSV and native vars catch mixed-generation restores.
            game.write(game.blocks()[0] + HZSV_OFFSET + region_offset(HOENN) + 4 + 208//8,
                       bytes([3 if generation == 1 else 5]))
            game.set_qualifications(7)  # Recompute the HZSV CRC after fixture edits.
            setup = party_script(game, 4, 6) if generation == 2 else b""
            game.run_fixture(setup + struct.pack("<BHHBHH", SETVAR, STATE, generation + 1, SETVAR, SEED, 1))
            native_save(game)
            snapshots[generation] = progress(game, generation)
        battery = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
        for generation, snapshot in snapshots.items():
            decode_flash(battery, generation, sector_sizes(game))
            require(flash_hzsv(battery, generation).hex() == snapshot["hzsv"], "Flash differs from RAM")
        return battery, snapshots


def damage_newest(battery):
    """Corrupt one payload byte, keeping both rotated slots' generation footers intact."""
    require(len(battery) == FLASH_BYTES, "Expected a FLASH1M battery")
    damaged = bytearray(battery)
    for offset in range(0, SECTORS_PER_SLOT * SECTOR_BYTES, SECTOR_BYTES):
        index, _, _, counter = struct.unpack_from("<HHII", battery, offset + SECTOR_BYTES - 12)
        if index == 1 and counter == 2:
            damaged[offset + 0x238] ^= 1  # First party member in SaveBlock1.
            return bytes(damaged)
    raise ValueError("Missing generation 2 party sector")


def cold_load(rom, ids, out, battery, expected):
    generation = expected["save_counter"]
    with cartridge(rom, ids, out, "continue", flash=battery) as (game, _, private):
        status = menu_status(game)
        require(status == (255 if generation == 1 else 1, generation), f"Wrong menu status: {status}")
        require(game.record().hex() == expected["hzsv"], "Wrong HZSV at menu")
        if generation == 1:
            continue_recovery(game, generation)
        else:
            game.gba.press(A)
            game.wait(game.field_control, "Continue field", 1200)
        actual = progress(game, generation)
        for key in expected:
            require(actual[key] == expected[key], f"Cold Continue changed {key}")
        # Position at each captain, then use the real menu and verify the destination pier.
        for origin, target in pairwise(FERRY_ROUTE):
            game.at(game.piers[origin])
            game.sail(origin, target, first=False)
        require(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES] == battery,
                "Continue or ferry travel rewrote Flash")


def verify(previous, current):
    ids = {rom: elf_symbols(rom.with_suffix(".elf").read_bytes(), REQUIRED)
           for rom in set(previous + current)}
    with tempfile.TemporaryDirectory() as work:
        out = Path(work)
        for release, pair in (("previous", previous), ("current", current)):
            for language, writer in enumerate(pair):
                battery, snapshots = fresh_process(write_career, writer, ids[writer], out)
                cases = ((2, battery), (1, damage_newest(battery)))
                check_inspectors([(writer.name, data.hex(), "horizon", generation) for generation, data in cases])
                for target, reader in enumerate(current):
                    if release == "current" and language == target:
                        continue
                    for generation, data in cases:
                        fresh_process(cold_load, reader, ids[reader], out, data, snapshots[generation])
                        print("PASS", writer.name, "->", reader.name, "generation", generation,
                              " -> ".join(REGIONS[r] for r in FERRY_ROUTE), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("previous", "current"):
        parser.add_argument("--" + name, type=Path, nargs=2, metavar=("EN", "DE"), required=True)
    args = parser.parse_args()
    verify(args.previous, args.current)
