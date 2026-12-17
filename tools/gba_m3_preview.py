#!/usr/bin/env python3
"""Capture M3 map and story frames through libmGBA 0.10.2.

All output is private build evidence. Frames are scaled exactly 3x nearest
neighbor; no generated or retail artwork belongs in version control.
"""
import argparse
import ctypes
from pathlib import Path
import shutil
import tempfile

from PIL import Image

from gba_m3_verify import (
    A, HOENN, HubGame, JOHTO, KANTO, M3_MAP_IDS, M3_SYMBOLS,
    MGBA, PIERS, PROFESSORS, ROM_NAME, SINNOH, UP, elf_symbols, require,
)

VIEWS = (
    ('pallet_town', 'MAP_PALLET_TOWN', 11, 10),
    ('pallet_horizon_house_1f', 'MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F', 6, 7),
    ('pallet_horizon_house_2f', 'MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F', 6, 7),
    ('pallet_pier', 'MAP_PALLET_TOWN', 10, 20),
    ('twinleaf_town', 'MAP_SINNOH_TWINLEAF_TOWN', 16, 17),
    ('twinleaf_room_2f', 'MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F', 6, 7),
    ('twinleaf_house_1f', 'MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F', 6, 7),
    ('route_201', 'MAP_SINNOH_ROUTE201', 32, 19),
    ('lake_verity', 'MAP_SINNOH_LAKE_VERITY', 45, 48),
    ('sandgem_town', 'MAP_SINNOH_SANDGEM_TOWN', 13, 11),
    ('sandgem_lab', 'MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB', 8, 8),
    ('sandgem_center_1f', 'MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F', 9, 10),
    ('sandgem_center_2f', 'MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F', 9, 9),
    ('sandgem_mart', 'MAP_SINNOH_SANDGEM_TOWN_MART', 6, 8),
    ('route_219_pier', 'MAP_SINNOH_ROUTE219', 13, 17),
)


def capture(rom, out):
    symbols = elf_symbols(rom.with_suffix('.elf').read_bytes(), M3_SYMBOLS) | M3_MAP_IDS
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='m3-preview-rom-') as temporary:
        private_rom = Path(temporary) / ROM_NAME
        shutil.copyfile(rom, private_rom)
        gba = MGBA(private_rom)
        try:
            width, height = 240, 160
            pixels = (ctypes.c_uint32 * (width * height))()
            # offsetof(mCore, setVideoBuffer) from the pinned distro mCore ABI.
            address = ctypes.c_void_p.from_address(gba.core + 4912).value
            set_video = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t)(address)
            set_video(gba.core, pixels, width)
            gba.reset(gba.core)
            game = HubGame(gba, symbols)

            def snapshot(name):
                im = Image.frombytes('RGB', (width, height), bytes(pixels), 'raw', 'RGBX')
                require(len(im.getcolors(10000)) > 16, 'Empty frame: ' + name)
                im.resize((width * 3, height * 3), Image.Resampling.NEAREST).save(out / (name + '.png'))
                print(f'{name}: {game.tile()}', flush=True)

            def dialogue(name):
                gba.step(360)
                snapshot(name)

            def travel_pass():
                dialogue('m3_travel_pass')
                gba.press(A)
                dialogue('m3_travel_pass_page2')

            game.new_game(intro_opened=lambda: dialogue('m3_oak_intro'))
            game.choose_starter(1, 155)
            for file, name, x, y in VIEWS:
                game.warp(name, x, y)
                game.wait(game.field_control, file, 600)
                gba.step(235)
                snapshot(file)

            game.qualify(JOHTO)
            game.qualify_johto_checkpoint()
            game.at(PROFESSORS[JOHTO])
            game.grant_pass(JOHTO, opened=travel_pass)
            game.at(PIERS[JOHTO])
            game.sail(JOHTO, KANTO, first=True, opened=lambda: snapshot('m3_pier_menu'))
            game.at(PROFESSORS[KANTO])
            game.starter_menu(KANTO, 0, opened=lambda: snapshot('m3_oaks_lab_starter'))
            game.at(PIERS[KANTO])
            game.sail(KANTO, HOENN, first=True)
            gba.step(100)
            snapshot('m3_hoenn_truck')

            # Capture the Sinnoh opening from its own crossing before any local flags are set.
            game.at(PIERS[JOHTO])
            game.sail(JOHTO, SINNOH, first=True)
            game.watch_report(
                report_opened=lambda: dialogue('m3_twinleaf_tv'),
                barry_opened=lambda: dialogue('m3_twinleaf_tv_barry'),
            )
            game.at(('MAP_SINNOH_LAKE_VERITY', 45, 48, UP))
            game.starter_menu(SINNOH, 2, opened=lambda: snapshot('m3_lake_verity_starter'))
        finally:
            gba.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rom', type=Path)
    parser.add_argument('--out', type=Path, default=Path('/tmp/m3-visual-preview'))
    args = parser.parse_args()
    capture(args.rom, args.out)
