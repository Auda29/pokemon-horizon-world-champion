#!/usr/bin/env python3
"""Verify production M3 travel and FLASH1M Continue in separate mGBA 0.10.2 processes."""

import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

import gba_build
from ds_to_gba.sinnoh import MAPS, map_id
from gba_m2b_verify import (
    A, B, CHECKPOINT_SYMBOLS, DOWN, JohtoGame, LEFT, MAP_IDS, MGBA, RIGHT, ROM_NAME,
    SAVE_STATUS_EMPTY, START, SYMBOLS, UP, elf_symbols, flash_hzsv, require, unpack_mon,
)
from gba_save_restart_test import FLASH_BYTES, Game, HZSV_OFFSET, validate_hzsv

JOHTO, KANTO, HOENN, SINNOH = range(4)
REGIONS = ("Johto", "Kanto", "Hoenn", "Sinnoh")
ARRIVALS = (
    "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F", "MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F",
    "MAP_INSIDE_OF_TRUCK", "MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F",
)
PIERS = (
    ("MAP_JOHTO_NEW_BARK_TOWN", 26, 17, UP),
    ("MAP_PALLET_TOWN", 10, 19, RIGHT),
    ("MAP_ROUTE104", 13, 51, DOWN),
    ("MAP_SINNOH_ROUTE219", 13, 19, LEFT),
)
PIER_IDS = (0x01000002, 0x02000002, 0x03000002, 0x04000002)
PROFESSORS = (
    ("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 6, 6, UP),
    ("MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB", 6, 4, UP),
)
M3_MAP_IDS = MAP_IDS | {map_id(name): 0x4D00 + i for i, (name, _, _) in enumerate(MAPS)} | {
    "MAP_PALLET_TOWN": 0x2500,
    "MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB": 0x2603,
    "MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F": 0x4C00,
    "MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F": 0x4C01,
    "MAP_INSIDE_OF_TRUCK": 0x1928,
    "MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F": 0x0100,
    "MAP_ROUTE101": 0x0010,
    "MAP_ROUTE104": 0x0013,
}
M3_SYMBOLS = SYMBOLS | CHECKPOINT_SYMBOLS | frozenset("""
    Task_HorizonChooseStartRegion Task_HandleStarterChooseInput Task_HandleYesNoInput
    sCurrentStartMenuActions
    sNumStartMenuActions gHorizonM3Text_OakWelcome HorizonM3_Text_ReceivedPass HorizonM3_Text_OakChoose
    HorizonM3_Text_Report HorizonM3_Text_BarryVisit HorizonM3_Text_BarryNeedsTV HorizonM3_Text_LakeChoose
    HorizonM3_Text_RowanDone
""".split())


def region_offset(region):
    return 16 + 96 * region


class HubGame(JohtoGame):
    piers = PIERS
    pier_ids = PIER_IDS

    def __init__(self, gba, symbols):
        # Permit setup checkpoints used only in the four-region persistence runs.
        super().__init__(gba, symbols, "totodile")

    def new_game(self, home=JOHTO, intro_opened=None):
        self.main_menu(SAVE_STATUS_EMPTY)
        self.gba.press(A)
        self.wait(lambda: self.message_is("gHorizonM3Text_OakWelcome"), "Professor Oak New Game welcome", 1200)
        if intro_opened is not None:
            intro_opened()
        self.wait(lambda: self.callback("CB2_LoadNamingScreen"), "New Game naming", 3600, A)
        self.gba.step(100)
        self.gba.press(A, 60)
        self.gba.press(START, 10)
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HorizonChooseStartRegion") is not None, "start region selection", 1200, A)
        self.gba.step(6)
        if home == KANTO:
            self.gba.press(DOWN)
        self.gba.press(A)
        self.wait(self.field_control, f"{REGIONS[home]} opening", 3000, A)
        require(self.record()[12] == home and self.map_is(ARRIVALS[home]), "New Game selected the wrong home")
        require(self.flag(home, 225) and all(not self.flag(r, 225) for r in range(4) if r != home),
                "New Game must reach exactly one region")

    def flag(self, region, bit):
        return bool(self.record()[region_offset(region) + 4 + bit // 8] & (1 << (bit % 8)))

    def badges(self):
        return [self.record()[region_offset(r)] for r in range(4)]

    def discovered(self, region):
        entries = struct.unpack_from("<8I", self.record(), region_offset(region) + 36)
        return self.pier_ids[region] in entries

    def qualify(self, home, mask=15):
        """Represent an earned-badge checkpoint while later Gym maps are outside M3."""
        block, _ = self.blocks()
        self.write(block + HZSV_OFFSET + region_offset(home), bytes([mask]))
        require(sum(b.bit_count() for b in self.badges()) == 4 and not self.flag(home, 248),
                "Expected four badges before the Travel Pass")

    def at(self, spot, setup=b""):
        name, x, y, facing = spot
        self.gba.step(30)
        self.warp(name, x, y, setup)
        self.gba.press(facing, 16)
        require(self.tile() == (x, y), f"Could not face NPC at {name} {(x, y)}")

    def choose(self, row, label, opened=None, *, advance=False):
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HandleMultichoiceInput") is not None, label, 4800 if advance else 2400, A if advance else 0)
        self.gba.step(24)
        if opened is not None:
            opened()
        for _ in range(row):
            self.gba.press(DOWN)
        self.gba.press(A)

    def starter_menu(self, region, row, opened=None):
        self.choose(row, f"{REGIONS[region]} starter menu", opened)
        self.wait(self.field_control, f"{REGIONS[region]} starter handoff", 900, A)
        require(self.flag(region, 227), f"{REGIONS[region]} did not deliver its starter")

    def sail(self, origin, target, first, opened=None):
        expected = ARRIVALS[target] if first else self.piers[target][0]
        self.choose(target - (target > origin), f"{REGIONS[origin]} pier menu", opened)
        self.wait(lambda: self.field_control() and self.map_is(expected), f"crossing to {expected}", 1200, A)
        require(self.discovered(origin), f"{REGIONS[origin]} pier discovery was lost")
        require(self.discovered(target) != first, f"Crossing did not respect {REGIONS[target]} discovery")
        require(self.flag(target, 225), f"{REGIONS[target]} arrival was not recorded")

    def grant_pass(self, home, opened=None):
        if opened is None:
            self.talk("HorizonM3_Text_ReceivedPass")
        else:
            self.gba.press(A)
            self.wait(lambda: self.message_is("HorizonM3_Text_ReceivedPass"), "Travel Pass grant", 900, A)
            opened()
            self.wait(self.field_control, "Travel Pass grant finish", 900, A)
        require(self.flag(home, 248) and all(self.flag(r, 224) for r in range(4)),
                "Home professor did not authorize all guest regions")

    def walk_pallet_opening(self):
        self.walk_opening("UUURRRRURR")
        require(self.map_is("MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F"), "Pallet stairs did not reach the house")
        self.walk_opening("LLLLLLDDDDDDDDD")
        require(self.map_is("MAP_PALLET_TOWN"), "Pallet house did not exit to town")
        # The door places the player outside at (6, 14).
        self.walk_opening("DRRRRRRRRRRUU")
        require(self.map_is("MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB"), "Pallet lab door did not reach Oak")
        x, y = self.tile()
        require(x == 6 and 4 < y <= 12, f"Unexpected Oak's Lab door arrival {(x, y)}")
        self.walk_opening("U" * (y - 4))
        self.gba.press(UP, 16)
        require(self.tile() == (6, 4), f"Expected the tile below Oak, got {self.tile()}")

    def walk_oak_to_pier(self):
        self.walk_opening("DDDDDDDD")
        if self.map_is(PROFESSORS[KANTO][0]):
            self.gba.press(DOWN)  # The FRLG exit mat warps on the outward step.
        self.wait(lambda: self.map_is("MAP_PALLET_TOWN") and self.field_control(),
                  "Oak's Lab exit to Pallet", 900)
        x, y = self.tile()
        require(x == 16 and y in (13, 14), f"Unexpected Pallet lab exit {(x, y)}")
        self.walk_opening("D" * (14 - y) + "LLLLLLDDDDD")
        require(self.tile() == (10, 19), f"Expected Pallet pier attendant, got {self.tile()}")
        self.gba.press(RIGHT, 16)

    def normal_crossing(self):
        self.new_game()
        self.choose_starter(1, 155)
        self.qualify_johto_checkpoint()
        self.qualify(JOHTO)
        self.gba.press(UP, 16)
        self.grant_pass(JOHTO)
        self.walk_opening("DDDDDDDDLL")
        self.walk_opening("DDDDDDDDRRRRRRRRRRRRRR")
        self.gba.press(UP, 16)
        self.sail(JOHTO, KANTO, first=True)
        self.walk_pallet_opening()
        self.starter_menu(KANTO, 0)
        require(unpack_mon(self.party(1))[5] == 1 and self.party(1)[84] == 5, "Oak delivered the wrong guest starter")
        self.check_national_dex(1)
        self.walk_oak_to_pier()
        self.sail(KANTO, JOHTO, first=False)
        require(self.tile() == (28, 17), "Return did not land on the New Bark deck")
        return self.save_snapshot()

    def visit_hoenn(self):
        # Walk out of the truck into the original Route 101 opening.
        self.gba.step(75, RIGHT)
        self.wait(lambda: self.map_is("MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F") and self.field_control(),
                  "Hoenn truck exit and host welcome", 2400, A)
        self.gba.step(45)
        self.walk_opening("D")
        require(self.tile() == (5, 9), f"Unexpected Littleroot door arrival {self.tile()}")
        self.walk_opening("RRRUUUUUUURRR")
        self.gba.step(16, UP)
        self.gba.step(45)
        self.wait(self.field_control, "Littleroot twin reports Birch is in trouble", 1200, A)
        self.walk_opening("U")
        require(self.tile() == (11, 0), f"Unexpected Route 101 approach {self.tile()}")
        self.gba.step(45, UP)
        self.wait(self.field_control, "Birch rescue call", 2400, A)
        require(self.map_is("MAP_ROUTE101"), "Route 101 connection did not open")
        # The starter bag scene uses the native choose/rescue battle and lab handoff.
        self.at(("MAP_ROUTE101", 7, 15, UP))
        self.gba.press(A)
        self.wait(lambda: self.task("Task_HandleStarterChooseInput") is not None, "Birch starter choice", 1500, A)
        self.wait(lambda: self.task("Task_HandleYesNoInput") is not None, "Birch post-rescue nickname prompt", 7000, A)
        self.gba.step(12)
        self.gba.press(B)
        self.wait(lambda: self.flag(HOENN, 228) and self.field_control(), "Birch lab prologue", 3600, A)
        require(self.flag(HOENN, 227) and self.flag(HOENN, 234), "Birch starter and rescue did not finish")

    def guest_barry_tile(self):
        objects = self.gba.read(self.symbols["gObjectEvents"], 16 * 36)
        for start in range(0, len(objects), 36):
            obj = objects[start:start + 36]
            if obj[0] & 1 and obj[8] == 1:  # Active object with the guest-room Barry local ID.
                x, y = struct.unpack_from("<hh", obj, 0x10)
                return x - 7, y - 7  # The overworld's seven-tile map border.
        return None

    def watch_report(self, from_left=False, report_opened=None, barry_opened=None):
        spot = (6, 3, RIGHT) if from_left else (7, 4, UP)
        self.at((ARRIVALS[SINNOH], *spot))
        require(self.guest_barry_tile() is None, "Barry was already in the guest room")
        self.gba.press(A)
        self.wait(lambda: self.message_is("HorizonM3_Text_Report"), "Twinleaf TV report", 900)
        if report_opened is not None:
            report_opened()
        self.wait(lambda: self.message_is("HorizonM3_Text_BarryVisit"), "Barry enters after the report", 1800, A)
        expected = (6, 4) if from_left else (8, 4)
        actual = self.guest_barry_tile()
        require(self.map_is(ARRIVALS[SINNOH]) and actual == expected,
                f"Barry reached {actual} instead of {expected} in the guest room")
        if barry_opened is not None:
            barry_opened()
        self.wait(self.field_control, "Barry leaves the guest room", 1200, A)
        require(self.guest_barry_tile() is None, "Barry remained in the guest room")
        require(all(self.flag(SINNOH, flag) for flag in (226, 233, 234)), "The TV and Barry intro flags were not set")

    def visit_sinnoh(self, from_left):
        rival = ("MAP_SINNOH_TWINLEAF_TOWN_RIVAL_HOUSE_1F", 5, 8, UP)
        self.at(rival)
        self.talk("HorizonM3_Text_BarryNeedsTV")
        self.watch_report(from_left=from_left)
        self.at((ARRIVALS[SINNOH], 7, 4, UP))
        self.talk("HorizonM3_Text_Report", forbidden="HorizonM3_Text_BarryVisit")
        require(self.guest_barry_tile() is None, "Rewatching the TV brought Barry back")
        self.at(rival)
        self.talk("HorizonM3_Text_BarryVisit")
        self.at(("MAP_SINNOH_LAKE_VERITY", 45, 48, UP))
        self.starter_menu(SINNOH, 2)
        self.at(("MAP_SINNOH_LAKE_VERITY", 47, 49, UP))
        self.gba.press(A)
        self.wait(lambda: self.callback("CB2_InitBattle"), "Barry's production battle", 1700, A)
        self.wait(self.field_control, "Barry battle finish", 7000, A)
        require(self.flag(SINNOH, 235), "Barry's battle did not complete")
        barry_id = 864
        trainer_byte = 512 + SINNOH * 128 + barry_id // 8
        require(self.record()[trainer_byte] & (1 << (barry_id % 8)), "Barry's Sinnoh trainer bit was not saved")
        self.at(("MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB", 10, 6, UP))
        self.talk("HorizonM3_Text_RowanDone")
        require(self.flag(SINNOH, 228), "Rowan did not complete the Sinnoh prologue")

    def qualify_johto_checkpoint(self):
        # The qualified Johto checkpoint is after Elm's Mystery Egg errand.
        block, _ = self.blocks()
        offset, bit = divmod(228, 8)
        record_offset = region_offset(JOHTO) + 4 + offset
        self.write(block + HZSV_OFFSET + record_offset, bytes([self.record()[record_offset] | 1 << bit]))

    def visit_all_regions(self, home, save_region):
        self.new_game(home)
        other = 1 - home
        self.at(PROFESSORS[home])
        self.starter_menu(home, 1)
        self.train_starter()
        self.qualify(home)

        if home == JOHTO:
            self.qualify_johto_checkpoint()
        self.at(PROFESSORS[home])
        self.grant_pass(home)
        self.at(self.piers[home])
        self.sail(home, other, first=True)
        self.at(PROFESSORS[other])
        self.starter_menu(other, 0)
        self.at(self.piers[other])
        self.sail(other, HOENN, first=True)
        self.visit_hoenn()
        self.at(self.piers[HOENN])
        self.sail(HOENN, SINNOH, first=True)
        self.visit_sinnoh(from_left=home == KANTO)
        house_heal = self.record()[region_offset(SINNOH) + 68]
        self.at(("MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F", 8, 9, UP))
        center_heal = self.record()[region_offset(SINNOH) + 68]
        require(house_heal and center_heal and center_heal != house_heal,
                "Sandgem Pokémon Center did not update Sinnoh's regional heal location")
        self.finish_sinnoh_visit(home, save_region)
        require(self.badges()[home] == 15 and all(self.badges()[r] == 0 for r in range(4) if r != home),
                "Travel changed the four-badge record")

    def finish_sinnoh_visit(self, home, save_region):
        self.at(self.piers[SINNOH])
        destination = save_region if save_region != SINNOH else home
        self.sail(SINNOH, destination, first=False)
        if save_region == SINNOH:
            self.at(self.piers[destination])
            self.sail(destination, SINNOH, first=False)
        require(self.map_is(self.piers[save_region][0]), "Could not reach the requested Save location")
        require(all(self.flag(r, 227) and self.discovered(r) for r in range(4)), "Missing regional starters or piers")

    def all_regions(self, home, save_region):
        self.visit_all_regions(home, save_region)
        snapshot = self.save_snapshot()
        expected = [155, 1, 255, 393] if home == JOHTO else [4, 152, 255, 393]
        require(snapshot["species"] == expected, f"Expected the four regional starters {expected}, got {snapshot['species']}")
        return snapshot

    def save_snapshot(self):
        self.wait(lambda: self.task("Task_ShowStartMenu") is not None, "open Start menu", 1200, START)
        self.gba.step(8)
        count = self.read("sNumStartMenuActions", 8)
        actions = self.gba.read(self.symbols["sCurrentStartMenuActions"], count)
        # The native MENU_ACTION_SAVE is 5, independent of acquired Pokédex/PokéNav.
        require(5 in actions, f"Save unavailable in Start menu {list(actions)}")
        return self.save_game(actions.index(5), keys=0)

    def snapshot(self):
        party = [(unpack_mon(mon)[5], mon) for mon in (self.party(slot) for slot in range(6))]
        return super().snapshot() | {
            "party": [mon.hex() for species, mon in party if species],
            "species": [species for species, _ in party if species],
            "badges": self.badges(),
            "starter_flags": [self.flag(r, 227) for r in range(4)],
            "piers": [self.discovered(r) for r in range(4)],
        }


CASES = {
    "normal-crossing": None,
    "save-johto": (JOHTO, JOHTO),
    "save-kanto": (KANTO, KANTO),
    "save-hoenn": (JOHTO, HOENN),
    "save-sinnoh": (KANTO, SINNOH),
}


def worker(phase, case):
    symbols = json.load(sys.stdin)
    gba = MGBA(Path(ROM_NAME).resolve())
    try:
        game = HubGame(gba, symbols)
        if phase == "continue":
            snapshot = Game.continue_game(game)
        elif CASES[case] is None:
            snapshot = game.normal_crossing()
        else:
            snapshot = game.all_regions(*CASES[case])
    finally:
        gba.close()
    Path(f"{phase}.json").write_text(json.dumps(snapshot | {"pid": os.getpid(), "mgba": gba.version}))


def verify(rom, sha256, symbols, case, worker_path=Path(__file__).resolve(), rtc_footer_bytes=0):
    with tempfile.TemporaryDirectory(prefix="gba-m3-verify-") as tmp:
        directory = Path(tmp)
        shutil.copyfile(rom, directory / ROM_NAME)
        require(gba_build.digest(directory / ROM_NAME) == sha256, "Private ROM copy changed")

        def run(phase):
            result = subprocess.run([sys.executable, str(worker_path), "--worker", phase, case],
                                    cwd=directory, input=json.dumps(symbols), text=True,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=240)
            require(result.returncode == 0, f"{case} {phase} failed\n{result.stderr}")
            return json.loads((directory / f"{phase}.json").read_text())

        saved = run("save")
        battery_path = (directory / ROM_NAME).with_suffix(".sav")

        def read_flash():
            battery = battery_path.read_bytes()
            # mGBA 0.10.2 can append its RTC to the cartridge save image.
            if rtc_footer_bytes and len(battery) == FLASH_BYTES + rtc_footer_bytes:
                return battery[:FLASH_BYTES]
            return battery

        battery = read_flash()
        record = flash_hzsv(battery, saved["save_counter"])
        require(record.hex() == saved["hzsv"], "Flash HZSV differs from live HZSV")
        restored = run("continue")
        save_pid, continue_pid = saved.pop("pid"), restored.pop("pid")
        require(save_pid != continue_pid, "Save and Continue used the same process")
        for key in saved:
            require(saved[key] == restored[key], f"Continue changed {key}")
        require(read_flash() == battery, "Continue modified FLASH1M")
        print(f"{case}: PASS mGBA {saved['mgba']} {save_pid} → {continue_pid}, party {saved['species']}, "
              f"{len(battery):,} B FLASH1M CRC32 {zlib.crc32(battery):08x}, "
              f"{len(record):,} B HZSV CRC32 {validate_hzsv(record):08x}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="published M3 release bundle (defaults to latest)")
    parser.add_argument("--case", choices=CASES, help="run one named case (defaults to all)")
    parser.add_argument("--worker", nargs=2, metavar=("PHASE", "CASE"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(*args.worker)
        return
    bundle = args.bundle
    if bundle is None:
        lock = json.loads((gba_build.ROOT / "config/gba-engine.lock.json").read_text())
        _, local = gba_build.private_paths(gba_build.ROOT, lock["base_engine"])
        artifacts = local / "artifacts/gba"
        bundle = artifacts / json.loads((artifacts / "latest.json").read_text())["path"]
    receipt = json.loads((bundle / "receipt.json").read_text())
    require(receipt["profile"] == "m3", "Select a published M3 release bundle")
    rom = bundle / ROM_NAME
    elf = rom.with_suffix(".elf")
    sha256 = gba_build.digest(rom)
    require(sha256 == receipt["sha256"][rom.name] and gba_build.digest(elf) == receipt["sha256"][elf.name],
            "Release ROM or ELF differs from its build receipt")
    symbols = elf_symbols(elf.read_bytes(), M3_SYMBOLS) | M3_MAP_IDS
    print(f"M3 release ROM SHA-256 {sha256}", flush=True)
    for case in (args.case,) if args.case else CASES:
        verify(rom, sha256, symbols, case)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(f"M3 verification: {error}")
