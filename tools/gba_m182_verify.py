#!/usr/bin/env python3
"""Check linked M5 Continue tables, rotated flash slots and the IWRAM system stack."""
import argparse
import ctypes
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zlib

from gba_m3_verify import A, B, KANTO, PROFESSORS, START
from gba_m4_kanto_verify import symbols
from gba_m5_verify import MENU_WORLD_MAP, WorldMapGame, career_card
from gba_m9_verify import linked_maps, load_bundle, read, require
from gba_m56_playtest import _elf_symbols
from gba_m86_verify import cartridge
from gba_m161_verify import save
from gba_save_restart_test import Game, HZSV_OFFSET, flash_hzsv

ROOT = Path(__file__).resolve().parents[1]
SP = 0x03007E40


def intervals(values):
    result = []
    for value in values:
        if result and result[-1][1] == value - 1:
            result[-1][1] = value
        else:
            result.append([value, value])
    return result


def check_tables(maps, ids, receipt, write):
    rows = list(_elf_symbols(maps.elf))
    groups = sorted({addr for name, addr, _, _ in rows if name.startswith("gMapGroup_")})
    counts = [(end - start) // 4 for start, end in zip(groups, groups[1:] + [maps.groups])]
    require(list(read(maps.rom, f"<{len(counts)}B", ids["MAP_GROUP_COUNT"])) == counts, "C map counts")
    headers = dict(linked_maps(maps.rom, maps.groups, rows))
    holes = [g*256+n for g, count in enumerate(counts) for n in range(count) if g*256+n not in headers]
    size = receipt["conversion"]["m5_world"]["layout_count"]
    require(ids["gMapLayouts"] + 4*size == min(headers.values()), "Unexpected layout table extent")
    layouts = read(maps.rom, f"<{size}I", ids["gMapLayouts"])
    for packed, header in headers.items():
        layout, = read(maps.rom, "<H", header + 18)
        ptr, = read(maps.rom, "<I", header)
        require(0 < layout <= size and ptr and ptr == layouts[layout-1], f"Map layout {packed:#x}")
    tables = {"mapCounts": counts, "retiredMaps": intervals(holes),
              "validLayouts": intervals(i for i, ptr in enumerate(layouts, 1) if ptr)}
    for path in (ROOT / "docs/patcher-app.js", ROOT / "patcher/horizon-patcher.html"):
        source = path.read_text()
        for name, values in tables.items():
            line = f"const {name} = " + json.dumps(values, separators=(",", ":")) + ";"
            source, found = re.subn(rf"const {name} = .*?;", line, source)
            require(found == 1, f"Missing or repeated {name} in {path}")
        if write:
            path.write_text(source)
        require(source == path.read_text(), f"Stale {path} (regenerate with --write-tables)")
    measured = receipt["measured"]
    require(measured["hzsv_v3_bytes"] == 1024 and measured["save_block1_bytes"] == 14144
            and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["rom_used_bytes"] < 30*1024*1024 and ids["MAPSEC_NONE"] == 440
            and any(name == "gTrainers" and length == 3152*3*52 for name, _, length, _ in rows), measured)
    print("PASS linked tables", len(counts), "groups", len(headers), "maps", len(holes), "holes",
          sum(bool(ptr) for ptr in layouts), "live layouts of", size)
    return holes[0], layouts.index(0)+1, size


# The pinned Linux x86-64 libmGBA 0.10.2 ABI is the same as gba_save_restart_test.
# Step every instruction in C so short-lived SP changes (even unwritten frames)
# are measured separately from the byte sentinel. Ignore banked IRQ/SVC stacks.
PROBE = r"""
#ifdef HORIZON_M5_WORLD
#include <stdint.h>
typedef void (*Step)(void *);
typedef uint32_t (*Frame)(void *);
uint32_t monitor(void *core, const volatile uint32_t *regs, Step step, Frame frame, uint32_t lowest)
{
    uint32_t start = frame(core);
    do {
        step(core);
        if ((regs[16] & 31) == 31 && regs[13] < lowest)
            lowest = regs[13];
    } while (frame(core) == start);
    return lowest;
}
#endif
"""


def build_monitor(out):
    path = out / "stack.so"
    subprocess.run(["cc", "-std=c11", "-O3", "-shared", "-fPIC", "-DHORIZON_M5_WORLD", "-x", "c",
                    "-", "-o", path], input=PROBE, text=True, check=True)
    monitor = ctypes.CDLL(str(path)).monitor
    monitor.argtypes = [ctypes.c_void_p]*4 + [ctypes.c_uint32]
    monitor.restype = ctypes.c_uint32
    return monitor


class Stack:
    def __init__(self, game, start, monitor):
        self.gba = game.gba
        self.start, self.low = start, SP
        core = self.gba.core
        cpu = ctypes.c_void_p.from_address(core).value
        step = ctypes.c_void_p.from_address(core + 5096).value
        frame = ctypes.c_void_p.from_address(core + 5160).value
        regs = (ctypes.c_uint32 * 17).from_address(cpu)
        single = ctypes.CFUNCTYPE(None, ctypes.c_void_p)(step)
        for _ in range(500000):
            # Thumb PC points one halfword ahead at entry to AgbMain.
            if regs[15] == (game.symbols["AgbMain"] & ~1) + 2:
                break
            single(core)
        else:
            raise ValueError("Did not reach AgbMain after the startup RAM clear")
        require(regs[13] == SP and regs[16] & 31 == 31, "Unexpected initial system stack")
        self.paint = bytes((0xa5 + 73*i) & 255 for i in range(SP-start))
        game.write(start, self.paint)
        require(self.gba.read(start, SP-start) == self.paint, "Stack sentinel not installed")

        def measured_frame(core):
            self.low = monitor(core, cpu, step, frame, self.low)

        self.gba.run_frame = measured_frame

    def check(self, phase):
        current = self.gba.read(self.start, len(self.paint))
        free = next((i for i, b in enumerate(current) if b != self.paint[i]), len(current))
        print(f"PASS {phase}: static end {self.start:#010x}, minimum SP {self.low:#010x}, "
              f"depth {SP-self.low} B, SP gap {self.low-self.start} B, untouched {free} B", flush=True)
        require(min(free, self.low-self.start) >= 1024, "Less than 1 KiB of stack headroom")


def candidate(flash, *, location=None, layout=None, party=None, version=3, options=0, flags=0, single=False):
    """Clone generation one into slot zero. Recompute CRC and both affected checksums."""
    result = bytearray(flash)
    for sector in range(14):
        dest = sector*4096
        source = dest + 14*4096
        chunk = memoryview(result)[dest:dest+4096]
        chunk[:] = flash[source:source+4096]
        index, = struct.unpack_from("<H", chunk, 4084)
        struct.pack_into("<I", chunk, 4092, 2)
        if index == 1:
            if location is not None:
                chunk[4:6] = bytes(location)
            if layout is not None:
                struct.pack_into("<H", chunk, 0x32, layout)
            if party is not None:
                chunk[0x234] = party
            length = 3968
        elif index == 4:
            length = 14144 - 3*3968
            record = chunk[HZSV_OFFSET-3*3968:length]
            record[4], record[406] = version, options
            struct.pack_into("<I", record, 479, flags)
            crc = zlib.crc32(record[12:], zlib.crc32(record[:8]))
            struct.pack_into("<I", record, 8, crc)
        else:
            continue
        total = sum(v for v, in struct.iter_unpack("<I", chunk[:length])) & 0xffffffff
        struct.pack_into("<H", chunk, 4086, (total + (total >> 16)) & 65535)
    if single:
        result[14*4096:28*4096] = b"\xff" * (14*4096)
    return bytes(result)


def slots(rom, ids, out, flash, hole, missing, maximum):
    cases = [
        ({"location": (0, 56), "layout": 411, "party": 0}, 1, 2), ({"location": (83, 6), "layout": 1307, "party": 6}, 1, 2),
        ({"location": (0, 57)}, 255, 1), ({"location": (83, 7)}, 255, 1),
        ({"location": (84, 59)}, 255, 1), ({"location": (255, 0)}, 255, 1),
        ({"location": divmod(hole, 256)}, 255, 1), ({"layout": 0}, 255, 1),
        ({"layout": missing}, 255, 1), ({"layout": maximum+1}, 255, 1),
        ({"party": 7}, 255, 1), ({"party": 255}, 255, 1), ({"options": 8}, 255, 1),
        ({"party": 7, "single": True}, 2, 0), ({"location": (83, 7), "single": True}, 2, 0),
        ({"version": 4, "party": 255, "layout": 0}, 3, 2),
    ]
    for edits, status, counter in cases:
        with cartridge(rom, ids, out, "slot", WorldMapGame, candidate(flash, **edits)) as (g, _, _):
            g.wait(lambda: g.callback("CB2_MainMenu"), "title", 1800, START)
            g.gba.step(120)
            actual = g.read("gSaveFileStatus", 16), g.read("gSaveCounter")
            require(actual == (status, counter), f"{edits}: {actual} expected {(status, counter)}")
            if status == 255:
                g.wait(lambda: g.task("Task_DisplayMainMenu") is not None, "fallback menu", 600, A)
                g.gba.step(60)
                g.gba.press(A)
                g.wait(g.field_control, "fallback field", 1200)
                require(g.record()[12] == KANTO and g.read("gSaveCounter") == 1, "wrong fallback slot")
            print("PASS slot", edits, actual, flush=True)


def exercise(rom, ids, out, start, monitor):
    with cartridge(rom, ids, out, "writer", WorldMapGame) as (g, _, private):
        g.new_game(KANTO)
        g.at(PROFESSORS[KANTO])
        g.starter_menu(KANTO, 0)
        flash = save(g, private)
        record = flash_hzsv(flash, 1)
        require(record[406] == 0 and not any(record[479:483]), "Nonzero legacy defaults")
    extended = candidate(flash, options=7, flags=0x81020408)
    with cartridge(rom, ids, out, "continue", WorldMapGame, extended) as (g, shot, private):
        stack = Stack(g, start, monitor)
        Game.continue_game(g)
        stack.check("cold Continue")
        g.open_start_action(MENU_WORLD_MAP)
        g.map_screen()
        g.gba.press(B)
        g.wait(g.field_control, "exit World Map", 600)
        stack.check("START and World Map")
        career_card(g, shot, out)
        stack.check("Trainer Card")
        saved = save(g, private)
        require(flash_hzsv(saved, 3)[406:483] == flash_hzsv(extended, 2)[406:483], "Ledger changed")
        stack.check("Save")
    with cartridge(rom, ids, out, "reload", WorldMapGame, saved) as (g, _, _):
        stack = Stack(g, start, monitor)
        Game.continue_game(g)
        require(g.record()[406:483] == flash_hzsv(extended, 2)[406:483], "Ledger reload")
        stack.check("reload with HZSV v3 options and flags")
        g.start_fixture(struct.pack("<BHBH5xB", ids["SCR_OP_SETWILDBATTLE"], 41, 5, 0, ids["SCR_OP_DOWILDBATTLE"]))
        g.wait(lambda: g.callback("CB2_InitBattle"), "battle", 1200, A)
        g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in ids["battle_action_handlers"],
               "battle action menu", 3600, A)
        stack.check("battle")
    return flash


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--write-tables", action="store_true", help="refresh both JS tables from this build")
    args = parser.parse_args()
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    bounds = check_tables(maps, ids, receipt, args.write_tables)
    start = 0x03000000 + receipt["measured"]["iwram_used_bytes"]
    require(read(maps.rom, "<I", ids["sp_sys"])[0] == SP, "Startup SP changed")
    with tempfile.TemporaryDirectory(prefix="m182-") as directory:
        out = Path(directory)
        flash = exercise(rom, ids, out, start, build_monitor(out))
        slots(rom, ids, out, flash, *bounds)


if __name__ == "__main__":
    main()
