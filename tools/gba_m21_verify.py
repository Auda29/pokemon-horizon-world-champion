#!/usr/bin/env python3
"""Exercise the M21 pre-title callback on a staged ROM and its matching ELF."""

import argparse
from pathlib import Path
import tempfile

from gba_m3_verify import A, B, START
from gba_m5_verify import MAP_SELECT, ROM_NAME, open_game
from gba_m182_verify import Stack, build_monitor, stack_start
from gba_save_restart_test import elf_symbols, require

SYMBOLS = {
    "AgbMain", "CB2_HorizonIntro", "CB2_InitTitleScreen", "Task_HorizonIntro",
    "Task_TitleScreenPhase3", "gMain", "gTasks", "gSprites", "gHeap", "sSpritePics",
    "sSpriteTileAllocBitmap", "sGpuRegBuffer", "gPlttBufferFaded", "gPlttBufferUnfaded",
    "gMPlayInfo_BGM", "gSongTable",
}


def check_exit(game, heap):
    require(game.callback("CB2_InitTitleScreen"), "Expected direct title handoff")
    for name, count, stride, flag in (("gTasks", 16, 40, 4), ("gSprites", 64, 68, 62),
                                      ("sSpritePics", 8, 12, 11)):
        require(not any(game.read(name, 8, stride*i + flag) & 1 for i in range(count)),
                f"Active {name} entry after handoff")
    for name, size in (("sSpriteTileAllocBitmap", 128), ("gPlttBufferFaded", 1024),
                       ("gPlttBufferUnfaded", 1024)):
        require(not any(game.gba.read(game.symbols[name], size)), f"Stale {name}")
    require(game.gba.read(game.symbols["gHeap"], 16) == heap, "Mon allocations still live")
    # HOFS/VOFS are write-only on hardware. Check the engine's register mirror.
    for offset in (0, *range(8, 32, 2), *range(64, 76, 2), 80, 82, 84):
        require(game.read("sGpuRegBuffer", 16, offset) == 0, f"Stale GPU offset {offset:#x}")
    game.wait(lambda: game.task("Task_TitleScreenPhase3") is not None, "title task", 8)
    game.gba.step(45)
    require(game.gba.read(0x04000000, 2) == b"\x00\x03", "Unexpected title layers")
    require(game.read("gMPlayInfo_BGM") == game.read("gSongTable", offset=413*8), "Missing MUS_TITLE")


def check_beat(game, beat):
    pics = sum(game.read("sSpritePics", 8, i*12 + 11) for i in range(8))
    sprites = sum(game.read("gSprites", 8, i*68 + 62) & 1 for i in range(64))
    if beat == 96:
        require(pics == 0 and sprites == 6 and any(game.gba.read(0x06010000, 128)),
                "Missing spark tiles or trail")
    elif beat < 528:
        require(pics == 1 and sprites == 1, f"Expected a single live front pic at {beat}")
    else:
        require(pics == sprites == 0, "Fly-by sprites still active")
        scrolls = [game.read("sGpuRegBuffer", 16, i) for i in range(0x12, 0x20, 4)]
        require(len(set(scrolls)) == 1 and (0 < scrolls[0] < 12 if beat == 570 else scrolls[0] == 96),
                f"Incorrect camera at {beat}: {scrolls}")


def play(game, frame, key):
    game.wait(lambda: game.callback("CB2_HorizonIntro"), "intro after copyright", 9000)
    # Copyright installs callback2 before the synchronous battery load finishes.
    # Measure timeline beats from task data, independent of flash latency.
    heap = game.gba.read(game.symbols["gHeap"], 16)
    if frame:
        game.wait(lambda: game.task("Task_HorizonIntro") is not None, "timeline", 90)
        offset = game.task("Task_HorizonIntro") + 8
        if not key:
            for beat in (96, 234, 318, 402, 486, 570, 830):
                game.wait(lambda: game.read("gTasks", 16, offset) == beat, f"beat {beat}", 300)
                check_beat(game, beat)
        game.wait(lambda: game.read("gTasks", 16, offset) == frame, f"frame {frame}", frame + 10)
        require(game.callback("CB2_HorizonIntro"), f"Intro ended before {frame}")
        require(game.task("Task_HorizonIntro") is not None, "Missing timeline")
        if frame <= 680:
            require(game.read("gMPlayInfo_BGM") == game.read("gSongTable", offset=414*8), "Missing MUS_INTRO")
    if key:
        game.gba.step(keys=key)
        game.wait(lambda: game.callback("CB2_InitTitleScreen"), "skip", 3 if frame else 90, key)
    else:
        game.wait(lambda: game.callback("CB2_InitTitleScreen"), "full timeline", 12)
    check_exit(game, heap)
    print(f"PASS frame {frame}, keys {key:#x}, clean title", flush=True)


def verify(tree):
    rom = tree / ROM_NAME
    elf = rom.with_suffix(".elf").read_bytes()
    ids = elf_symbols(elf, SYMBOLS)
    start = stack_start(elf, 27240)
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        private = directory / ROM_NAME
        private.write_bytes(rom.read_bytes())
        monitor = build_monitor(directory)
        game, _ = open_game(private, ids)
        try:
            stack = Stack(game, start, monitor)
            play(game, 930, 0)
            require(game.gba.read(start, 2196) == stack.paint[:2196] and stack.sample[0] - start >= 2196,
                    "Pre-title stack margin below 2196 B")
            stack.check("Copyright, full intro and title")
        finally:
            game.gba.close()

        for key in (A, START, B, MAP_SELECT):
            for frame in (0, 15, 150, 320, 500, 680, 900):
                game, _ = open_game(private, ids)
                try:
                    play(game, frame, key)
                    if key == A and frame == 0:
                        play(game, 320, START)
                        print("PASS idle title replay")
                finally:
                    game.gba.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", type=Path, help="directory with pokeemerald-release.gba and .elf")
    verify(parser.parse_args().tree)
