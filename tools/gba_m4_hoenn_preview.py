#!/usr/bin/env python3
"""Capture M4 production dialogue and menus as 720×480 nearest-neighbor PNGs."""

import argparse
import ctypes
from pathlib import Path
import shutil
import tempfile

from PIL import Image

from gba_m4_hoenn_verify import (
    A, SLATEPORT, HOENN, HoennGame, JOHTO, MGBA, ROM_NAME, UP,
    release_rom, require, symbols_for_rom,
)


def capture(rom, out):
    symbols = symbols_for_rom(rom)
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="m4-preview-rom-") as temporary:
        private_rom = Path(temporary) / ROM_NAME
        shutil.copyfile(rom, private_rom)
        gba = MGBA(private_rom)
        try:
            width, height = 240, 160
            pixels = (ctypes.c_uint32 * (width * height))()
            # offsetof(mCore, setVideoBuffer) for the pinned libmGBA ABI.
            address = ctypes.c_void_p.from_address(gba.core + 4912).value
            set_video = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t)(address)
            set_video(gba.core, pixels, width)
            gba.reset(gba.core)
            game = HoennGame(gba, symbols)

            def snapshot(name):
                image = Image.frombytes("RGB", (width, height), bytes(pixels), "raw", "RGBX")
                require(len(image.getcolors(10000)) > 16, f"Empty frame for {name}")
                image.resize((width * 3, height * 3), Image.Resampling.NEAREST).save(out / f"{name}.png")
                print(f"{name}.png {game.tile()}", flush=True)

            game.visit_all_regions(JOHTO, HOENN)
            game.at(("MAP_PETALBURG_CITY_GYM", 4, 108, UP), b"\x16\x85\x40\x02\x00")
            gba.press(A)
            game.wait(lambda: game.message_is("PetalburgCity_Gym_Text_NormanGoToRustboro"), "Norman dialogue", 600)
            gba.step(100)
            snapshot("m4_norman_gym")
            game.wait(game.field_control, "Norman release", 1500, A)

            game.at(SLATEPORT)
            game.harbor_round_trip(opened=lambda: snapshot("m4_slateport_harbor"))

            game.warp("MAP_EVER_GRANDE_CITY_POKEMON_LEAGUE_1F", 9, 8)
            gba.step(120)
            snapshot("m4_ever_grande_league")

            game.league_checkpoint()
            game.start_wallace()
            gba.step(170)
            snapshot("m4_wallace_champion")
            game.finish_wallace()
            gba.step(200)
            snapshot("m4_hoenn_hof_qualified")
        finally:
            gba.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="Published M4 bundle (defaults to latest)")
    parser.add_argument("--out", type=Path, default=Path("/tmp/m4-hoenn-preview"))
    args = parser.parse_args()
    rom, _ = release_rom(args.bundle)
    capture(rom, args.out)
