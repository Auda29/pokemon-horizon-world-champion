#!/usr/bin/env python3
"""Verify M4 Hall of Fame and four-region FLASH1M Continue on a published release."""

import argparse
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

import gba_build
from gba_m2a_verify import SETFLAG
from gba_m2b_verify import SECURE_OFFSET
from gba_m3_verify import (
    A, ARRIVALS, Game, HOENN, HubGame, JOHTO, KANTO, M3_MAP_IDS, M3_SYMBOLS,
    MGBA, PIER_IDS, PIERS, ROM_NAME, SINNOH, UP, elf_symbols, region_offset, require, unpack_mon, verify,
)

M4_MAP_IDS = M3_MAP_IDS | {
    "MAP_JOHTO_OLIVINE_HARBOR": 0x4B68,
    "MAP_SSANNE_EXTERIOR": 0x2304,
    "MAP_PETALBURG_CITY_GYM": 0x0801,
    "MAP_SLATEPORT_CITY_HARBOR": 0x0909,
    "MAP_SLATEPORT_CITY_POKEMON_CENTER_1F": 0x090B,
    "MAP_EVER_GRANDE_CITY": 0x0008,
    "MAP_EVER_GRANDE_CITY_HALL4": 0x1008,
    "MAP_EVER_GRANDE_CITY_CHAMPIONS_ROOM": 0x1004,
    "MAP_EVER_GRANDE_CITY_HALL_OF_FAME": 0x100B,
    "MAP_EVER_GRANDE_CITY_POKEMON_CENTER_1F": 0x100C,
    "MAP_EVER_GRANDE_CITY_POKEMON_LEAGUE_1F": 0x100A,
    "MAP_ROUTE104_MR_BRINEYS_HOUSE": 0x1100,
    "MAP_DEWFORD_TOWN": 0x000B,
    "MAP_ROUTE109": 0x0018,
    "MAP_FALLARBOR_TOWN_POKEMON_CENTER_1F": 0x0504,
}
SLATEPORT = ("MAP_SLATEPORT_CITY_HARBOR", 11, 13, UP)
OLIVINE = ("MAP_JOHTO_OLIVINE_HARBOR", 27, 23, UP)
TWINLEAF_HOST = ("MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F", 5, 8, UP)
SINNOH_SHORE_MIGRATED = 216
ITEM_POTION = 28
HARBOR_ID = 0x10000 | M4_MAP_IDS[SLATEPORT[0]]
EVER_GRANDE_CENTER = "MAP_EVER_GRANDE_CITY_POKEMON_CENTER_1F"
M4_SYMBOLS = M3_SYMBOLS | frozenset("""
    Task_Hof_DisplayPlayer Task_CreditsTheEnd6
    HorizonM4_Text_HoennQualification HorizonM4_Text_GuestUseHarbor
    HorizonM4_Text_TutorPrice HorizonM4_Text_TutorFinished
    PetalburgCity_Gym_Text_NormanGoToRustboro
    EverGrandeCity_ChampionsRoom_Text_IntroSpeech
""".split())
CASES = {
    "hoenn-league": HOENN,
    "save-johto": JOHTO,
    "save-kanto": KANTO,
    "save-sinnoh": SINNOH,
}


def release_rom(bundle):
    if bundle is None:
        lock = json.loads((gba_build.ROOT / "config/gba-engine.lock.json").read_text())
        _, local = gba_build.private_paths(gba_build.ROOT, lock["base_engine"])
        artifacts = local / "artifacts/gba"
        bundle = artifacts / json.loads((artifacts / "latest.json").read_text())["path"]
    receipt = json.loads((bundle / "receipt.json").read_text())
    require(receipt["profile"] == "m4", "Select a published M4 bundle with --bundle")
    rom = bundle / ROM_NAME
    for file in (rom, rom.with_suffix(".elf")):
        require(gba_build.digest(file) == receipt["sha256"][file.name], f"{file.name} differs from release receipt")
    return rom, receipt["sha256"][rom.name]


def symbols_for_rom(rom, *, extra_symbols=()):
    receipt = json.loads(rom.with_name("receipt.json").read_text())
    m3 = receipt.get("conversion", {}).get("m3") or receipt.get("m3_conversion", {})
    return (elf_symbols(rom.with_suffix(".elf").read_bytes(), M4_SYMBOLS.union(extra_symbols))
            | M4_MAP_IDS | {"sinnoh_pier_retired": "sandgem_pier" in m3 and m3["sandgem_pier"] is None})


class HoennGame(HubGame):
    piers = (OLIVINE, ("MAP_SSANNE_EXTERIOR", 32, 10, UP), SLATEPORT, PIERS[SINNOH])
    pier_ids = (0x01000168, 0x02012304, HARBOR_ID, PIER_IDS[SINNOH])

    def return_from_twinleaf(self, home):
        self.at(TWINLEAF_HOST)
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HandleYesNoInput") is not None, "Twinleaf emergency return offer", 1200, A)
        self.gba.step(12)
        self.gba.press(A)
        home_towns = ('MAP_JOHTO_NEW_BARK_TOWN', 'MAP_PALLET_TOWN')
        target = self.piers[home][0] if self.discovered(home) else home_towns[home]
        self.wait(lambda: self.field_control() and self.map_is(target), "Twinleaf emergency return", 1800, A)

    def finish_sinnoh_visit(self, home, save_region):
        if not self.symbols["sinnoh_pier_retired"]:
            return super().finish_sinnoh_visit(home, save_region)

        self.return_from_twinleaf(home)
        if save_region != home:
            self.at(self.piers[home])
            self.sail(home, save_region, first=save_region == SINNOH)
        expected = ARRIVALS[SINNOH] if save_region == SINNOH else self.piers[save_region][0]
        require(self.map_is(expected), "Could not reach the requested Save location")
        require(all(self.flag(r, 227) and self.discovered(r) == (r != SINNOH) for r in range(4)),
                "A regional starter or harbor receipt changed")

    def harbor_reached(self):
        return self.discovered(HOENN)

    def heal(self, region):
        return self.record()[region_offset(region) + 68]

    def harbor_round_trip(self, opened=None):
        before = self.heal(HOENN)
        self.at(SLATEPORT)
        require(self.harbor_reached(), "Slateport Harbor did not register when entered")
        self.sail(HOENN, JOHTO, first=False, opened=opened)
        self.at(OLIVINE)
        self.sail(JOHTO, HOENN, first=False)
        require(self.heal(HOENN) == before, "Hoenn recovery point changed during crossing")

    def league_checkpoint(self):
        # The battle and Hall of Fame run in the release ROM. Skip training and
        # the badge journey in this persistence case. Native tests run the Gym rewards.
        self.run_fixture(b"".join(struct.pack("<BH", SETFLAG, 0x867 + index) for index in range(8)))
        require(self.badges()[HOENN] == 255, "Hoenn League checkpoint lacks badges")
        mon = bytearray(self.party())
        pid, ot, data, growth, attacks, _, _ = unpack_mon(mon)
        struct.pack_into("<I", data, growth + 4, 1_059_860)  # Medium-slow level 100.
        struct.pack_into("<H", data, attacks, 70)  # Strength hits all six of Wallace's Pokémon.
        data[attacks + 8] = 15
        struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 0xFFFF)
        struct.pack_into("<12I", mon, SECURE_OFFSET, *(word ^ pid ^ ot for word in struct.unpack("<12I", data)))
        mon[84] = 100
        struct.pack_into("<7H", mon, 86, 800, 800, 800, 800, 800, 800, 800)
        self.write(self.symbols["gParties"], mon)

    def start_wallace(self):
        self.warp("MAP_EVER_GRANDE_CITY_HALL4", 5, 3)
        self.gba.step(35, UP)
        self.wait(lambda: self.message_is("EverGrandeCity_ChampionsRoom_Text_IntroSpeech")
                  and self.map_is("MAP_EVER_GRANDE_CITY_CHAMPIONS_ROOM"), "Wallace introduction", 1800)

    def wallace_level(self):
        return TARGETS[sum(mask.bit_count() for mask in self.badges())] + 2 * self.record()[13].bit_count() + 11

    def finish_wallace(self):
        self.wait(lambda: self.callback("CB2_InitBattle"), "Wallace battle", 1600, A)
        self.gba.step(40)
        require(self.party(5, enemy=True)[84] == self.wallace_level(), "Wallace ace did not scale correctly")
        self.wait(lambda: self.message_is("HorizonM4_Text_HoennQualification")
                  and self.map_is("MAP_EVER_GRANDE_CITY_HALL_OF_FAME"), "Hoenn Hall of Fame qualification", 15000, A)
        require(self.read("gBattleOutcome", 8) == 1, "Wallace battle did not end in a win")

    def finish_credits(self, counter):
        self.wait(lambda: self.task("Task_Hof_DisplayPlayer") is not None, "Emerald Hall of Fame player presentation", 8000, A)
        require(self.read("gSaveCounter") == counter and self.record()[13] == 2, "Hall of Fame save or qualification missing")
        self.wait(lambda: self.task("Task_CreditsTheEnd6") is not None, "end of credits", 36000, A)
        self.gba.press(A)
        snapshot = Game.continue_game(self)
        require(self.map_is(EVER_GRANDE_CENTER) and self.tile() == (7, 4), "Hall of Fame did not Continue inside Ever Grande Center")
        return snapshot

    def league_save(self):
        self.visit_all_regions(JOHTO, HOENN)
        self.warp("MAP_SLATEPORT_CITY_POKEMON_CENTER_1F", 8, 6)
        slateport = self.heal(HOENN)
        self.harbor_round_trip()
        self.warp(EVER_GRANDE_CENTER, 8, 6)
        require(self.heal(HOENN) not in (0, slateport), "Ever Grande did not replace Slateport recovery")
        self.harbor_round_trip()
        self.run_fixture(struct.pack("<BHH", 0x44, ITEM_POTION, 3))  # Three Potions in the regular pocket.
        before = self.record()
        self.league_checkpoint()
        self.start_wallace()
        self.finish_wallace()
        self.finish_credits(1)

        # Re-enter from the last corridor to exercise the original rematch save.
        self.league_checkpoint()
        self.start_wallace()
        self.finish_wallace()
        saved = self.finish_credits(2)
        require(self.badges() == [15, 0, 255, 0] and self.record()[12:14] == bytes([JOHTO, 2]),
                "Badge bank, home, or qualification changed on rematch")
        require(self.harbor_reached(), "Hall of Fame lost the Harbor transfer")
        for region in (JOHTO, KANTO, SINNOH):
            offset = region_offset(region)
            require(self.record()[offset:offset + 96] == before[offset:offset + 96], "Other region state changed")
        require(saved["species"] == [155, 1, 255, 393] and saved["potions"] == 3, "Career party or inventory changed")
        return saved

    def snapshot(self):
        return super().snapshot() | {"harbor": self.harbor_reached(), "potions": self.item_count(0, ITEM_POTION)}


TARGETS = (5, 9, 13, 17, 21, 25, 29, 33, 37, 38, 39, 40, 42, 43, 44, 45, 47,
           47, 48, 49, 50, 50, 51, 52, 53, 53, 54, 54, 55, 55, 56, 56, 57)


def worker(phase, case):
    symbols = json.load(sys.stdin)
    gba = MGBA(Path(ROM_NAME).resolve())
    try:
        game = HoennGame(gba, symbols)
        region = CASES[case]
        if phase == "continue":
            snapshot = Game.continue_game(game)
        elif region == HOENN:
            snapshot = game.league_save()
        else:
            snapshot = game.all_regions(KANTO if region != JOHTO else JOHTO, region)
    finally:
        gba.close()
    Path(f"{phase}.json").write_text(json.dumps(snapshot | {"pid": os.getpid(), "mgba": gba.version}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="Published M4 bundle (defaults to latest)")
    parser.add_argument("--case", choices=CASES, help="Run one named case (defaults to all)")
    parser.add_argument("--worker", nargs=2, metavar=("PHASE", "CASE"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(*args.worker)
        return
    rom, sha256 = release_rom(args.bundle)
    symbols = symbols_for_rom(rom)
    print(f"M4 release ROM SHA-256 {sha256}", flush=True)
    for case in (args.case,) if args.case else CASES:
        verify(rom, sha256, symbols, case, worker_path=Path(__file__).resolve(), rtc_footer_bytes=16)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"M4 verification: {error}")
