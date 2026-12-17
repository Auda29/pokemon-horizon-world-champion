#!/usr/bin/env python3
"""Capture D023, the Indigo gate, and the Johto map polish at 3x."""

import argparse
import struct
import subprocess
import sys
from gba_m2a_verify import WARP, WAITSTATE
from pathlib import Path

from gba_m3_verify import A, JOHTO, KANTO, UP
from gba_m4_hoenn_verify import OLIVINE, release_rom
from gba_m4_johto_preview import capture_game
from gba_m4_johto_verify import JohtoTravelGame, johto_symbols
from gba_save_restart_test import HZSV_OFFSET


def capture(rom, out):
    gate_text = "HorizonM4_Text_IndigoGateRefusal"
    with capture_game(rom, out, JohtoTravelGame, (gate_text,)) as (game, snapshot):
        game.start_kanto_travel()
        game.at(game.piers[KANTO])
        game.sail(KANTO, JOHTO, first=True)
        game.at(OLIVINE)
        game.sail(JOHTO, KANTO, first=False, opened=lambda: snapshot("m4_olivine_harbor_menu"))

        def guest_dialogue():
            game.gba.step(600)
            snapshot("m4_guest_house_redirect")

        game.harbor_redirect(JOHTO, opened=guest_dialogue)

        game.warp("MAP_JOHTO_VICTORY_ROAD_GATEHOUSE", 11, 3)
        game.gba.press(UP, 32)
        game.wait(lambda: game.message_is(gate_text), "Indigo gate badge check", 900)
        game.gba.step(600)
        snapshot("m4_victory_road_gate")
        game.wait(game.field_control, "dismiss the Indigo badge check", 900, A)

        for name, map_id, x, y in (
            ("lake_of_rage", "MAP_JOHTO_LAKE_OF_RAGE", 58, 46),
            ("goldenrod_mart", "MAP_JOHTO_GOLDENROD_CITY_MART", 7, 8),
            ("route36_violet_landing", "MAP_JOHTO_ROUTE36", 94, 22),
        ):
            game.warp(map_id, x, y)
            game.gba.step(250)
            snapshot(name)


    # A fresh process per new scene isolates native tasks and mGBA's logger.
    for actor, _, _ in SCENES:
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--bundle", str(rom.parent),
                        "--out", str(out), "--scene", actor or "HallOfFame"], check=True)


SCENES = (
        *((name, name, 'm42c_' + name.lower()) for name in
          ('Bugsy', 'Whitney', 'Morty', 'Chuck', 'Jasmine', 'Pryce', 'Koga', 'Bruno', 'Karen', 'Petrel', 'Ariana')),
        *((name, None, 'm42c_' + name.lower()) for name in
          ('Rage', 'RageLance', 'LighthouseJasmine', 'Amphy', 'Suicune', 'Electrode1', 'Electrode4',
           'Whirlpool', 'Waterfall', 'Guard1', 'Guard2', 'Florist')),
        ("Archer", "Archer", "m4_radio_tower_archer"),
        ("Clair", "Clair", "m4_clair_gym"),
        ("Elder", "ElderQuestion", "m4_dragons_den_shrine"),
        ("Will", "Will", "m4_will_room"),
        ("Lance", "Lance", "m4_lance_champion"),
        (None, "IndigoHall", "m4_indigo_hof"),
        ("Sudowoodo", "Sudowoodo", "m4_route36_sudowoodo"),
)


def capture_scene(rom, out, scene):
    actor, text, filename = next(entry for entry in SCENES if (entry[0] or "HallOfFame") == scene)
    with capture_game(rom, out, JohtoTravelGame, (("HorizonM4_Text_" + text,) if text else ())) as (game, snapshot):
        game.symbols.update(johto_symbols(rom))
        game.new_game(KANTO)
        from gba_m3_verify import PROFESSORS
        game.at(PROFESSORS[KANTO])
        game.starter_menu(KANTO, 1)
        block, _ = game.blocks()
        game.write(block + HZSV_OFFSET + 16, b"\xff")
        omit = {'Petrel': {207}, 'Ariana': {208}, 'Suicune': {201},
                'LighthouseJasmine': {205}, 'Amphy': {205}, 'Rage': {206}}.get(actor, set())
        if actor and actor.startswith('Electrode'):
            omit = {209}
        for bit in (196, 198, 200, 201, 205, 206, 207, 208, 209, 211):
            if bit not in omit:
                game.set_regional_flag(bit)
        if actor != "Archer":
            game.set_regional_flag(210)
        if actor == "Sudowoodo":
            game.league_checkpoint()
        if actor:
            game.actor(actor)
            if actor == 'Rage':
                game.surf_checkpoint()
            if text:
                game.gba.press(A)
        else:
            for trainer in range(876, 881):
                offset = 512 + trainer // 8
                game.write(block + HZSV_OFFSET + offset, bytes([game.record()[offset] | 1 << (trainer % 8)]))
            group, number = divmod(game.symbols["MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME"], 256)
            game.start_fixture(struct.pack("<BBBBhhB", WARP, group, number, 0xff, 6, 9, WAITSTATE))
        if actor is None:
            game.wait_indigo_save_prompt()
        elif text:
            game.wait(lambda: game.message_is("HorizonM4_Text_" + text), text + " introduction", 1200)
        game.gba.step(120 if actor is None else 600)
        snapshot(filename)
        if actor == "Sudowoodo":
            game.wait(lambda: game.callback("CB2_InitBattle"), "Sudowoodo battle", 1800, A)
            game.wait(game.field_control, "defeat Sudowoodo", 5000, A)
            if not game.flag(JOHTO, 199):
                raise ValueError("Sudowoodo victory did not record completion")
            game.gba.step(60)
            snapshot("m4_route36_sudowoodo_cleared")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, help="Published M4 bundle (defaults to latest)")
    parser.add_argument("--out", type=Path, default=Path("/tmp/m4-johto-story-preview"))
    parser.add_argument("--scene", choices=[entry[0] or "HallOfFame" for entry in SCENES], help=argparse.SUPPRESS)
    args = parser.parse_args()
    rom, _ = release_rom(args.bundle)
    if args.scene:
        capture_scene(rom, args.out, args.scene)
    else:
        capture(rom, args.out)
