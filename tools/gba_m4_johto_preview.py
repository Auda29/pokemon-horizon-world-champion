#!/usr/bin/env python3
"""Capture production Johto/Indigo maps at 3x nearest-neighbor in libmGBA."""

import argparse
from contextlib import contextmanager
import ctypes
from pathlib import Path
import shutil
import tempfile
from PIL import Image
from ds_to_gba.johto_m4 import MAPS, packed_id
from ds_to_gba.johto import map_id
from gba_m4_hoenn_verify import HoennGame, MGBA, ROM_NAME, release_rom, require, symbols_for_rom

# Camera points are ordinary reachable floor coordinates, never viewport crops.
CAPTURES = (
    ('azalea_town', 'AzaleaTown', 26, 13),
    ('goldenrod_city', 'GoldenrodCity', 64, 49),
    ('ecruteak_city', 'EcruteakCity', 45, 56),
    ('burned_tower', 'BurnedTower_1F', 15, 23),
    ('olivine_city', 'OlivineCity', 16, 34),
    ('olivine_harbor', 'OlivineHarbor', 13, 13),
    ('cianwood_city', 'CianwoodCity', 27, 50),
    ('lake_of_rage', 'LakeOfRage', 58, 46),
    ('ice_path', 'IcePath_1F', 39, 36),
    ('blackthorn_city', 'BlackthornCity', 34, 49),
    ('indigo_plateau', 'IndigoPlateau', 16, 9),
    ('lance_room', 'IndigoPlateau_LanceRoom', 6, 6),
    ('goldenrod_center', 'GoldenrodCity_PokemonCenter_1F', 7, 13),
    ('goldenrod_mart', 'GoldenrodCity_Mart', 7, 8),
    ('national_park', 'NationalPark', 43, 71),
)

def capture_frames(gba, out):
    out.mkdir(parents=True, exist_ok=True)
    pixels = (ctypes.c_uint32 * (240 * 160))()
    address = ctypes.c_void_p.from_address(gba.core + 4912).value
    ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t)(address)(
        gba.core, pixels, 240
    )

    def snapshot(filename):
        frame = Image.frombytes('RGB', (240, 160), bytes(pixels), 'raw', 'RGBX')
        require(len(frame.getcolors(10000)) >= 4, f'Empty frame: {filename}')
        path = out / (filename + '.png')
        frame.resize((720, 480), Image.Resampling.NEAREST).save(path)
        print(path, flush=True)

    return snapshot


@contextmanager
def capture_game(rom, out, game_type=HoennGame, extra_symbols=()):
    symbols = symbols_for_rom(rom, extra_symbols=extra_symbols) | {map_id(n): packed_id(i) for i, (n, _, _) in enumerate(MAPS)}
    with tempfile.TemporaryDirectory(prefix='m4-johto-preview-') as temporary:
        private = Path(temporary) / ROM_NAME
        shutil.copyfile(rom, private)
        gba = MGBA(private)
        try:
            snapshot = capture_frames(gba, out)
            gba.reset(gba.core)
            game = game_type(gba, symbols)
            yield game, snapshot
        finally:
            gba.close()


def capture(rom, out):
    with capture_game(rom, out) as (game, snapshot):
        game.new_game()
        for filename, name, x, y in CAPTURES:
            game.warp(map_id(name), x, y)
            game.gba.step(250)
            snapshot(filename)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--out', type=Path, default=Path('/tmp/m4-johto-maps-preview'))
    args = parser.parse_args()
    rom, _ = release_rom(args.bundle)
    capture(rom, args.out)
