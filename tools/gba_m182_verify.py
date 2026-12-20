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

from ds_to_gba.regional_music_m189 import SONGS
from gba_m2b_verify import SECURE_OFFSET, unpack_mon
from gba_m3_verify import A, B, DOWN, JOHTO, KANTO, RIGHT, START, UP
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import (ATLAS_CYCLE, FINAL, GRAND, HALL, HOENN, LOBBY, MENU_WORLD_MAP,
                           PROFESSORS, SEED, STATE, WorldMapGame, career_card)
from gba_m9_verify import linked_maps, load_bundle, read, require
from gba_m15_verify import fill, pocket
from gba_m56_playtest import _elf_symbols, _walk_steps
from gba_m86_verify import cartridge
from gba_m161_verify import save
from gba_m162_verify import CYNTHIA, trainer_fixture
from gba_m173_verify import holder, wait_task
from gba_m183_verify import card_and_map, close, options
from gba_save_restart_test import FLASH_BYTES, Game, HZSV_OFFSET, flash_hzsv

ROOT = Path(__file__).resolve().parents[1]
SP = 0x03007E40
IRQ_SP = 0x03007FA0
IWRAM_END = 0x03008000
MIN_MARGIN = 1024
EMPTY_SAMPLE = (SP, 0, 0, IWRAM_END, IWRAM_END)


def stack_start(elf, used):
    """Cross-check the receipt against every allocated IWRAM section before painting RAM."""
    require(elf[:6] == b"\x7fELF\x01\x01", "Expected a little-endian ELF32 cartridge")
    offset, = struct.unpack_from("<I", elf, 32)
    stride, count = struct.unpack_from("<HH", elf, 46)
    require(stride >= 40 and offset + count * stride <= len(elf), "Invalid ELF section table")
    sections = (struct.unpack_from("<10I", elf, offset + i*stride) for i in range(count))
    end = max((s[3] + s[5] for s in sections if s[2] & 2 and 0x03000000 <= s[3] < IWRAM_END and s[5]),
              default=0)
    require(end == 0x03000000 + used and 0x03000000 < end <= SP - MIN_MARGIN,
            f"Unsafe IWRAM extent or stale receipt: linked end {end:#010x}, reported {used} B")
    return end


def continue_maps(rom, rows, counts, headers, layouts):
    """Derive both inspectors' map, event and coordinate bounds from the cartridge."""
    overrides = [(addr, size) for name, addr, size, _ in rows
                 if name.split(".lto_priv.")[0] == "sContinueLayoutOverrides"]
    require(len(overrides) == 1, "Missing or ambiguous native layout overrides")
    address, length = overrides[0]
    require(length and length % 4 == 0, "Invalid native override table")
    tables = [[None] * count for count in counts]
    off_map = []
    for packed, header in headers.items():
        group, number = divmod(packed, 256)
        layout, = read(rom, "<H", header + 18)
        ptr, events = read(rom, "<II", header)
        require(0 < layout <= len(layouts) and ptr and ptr == layouts[layout-1], f"Map layout {packed:#x}")
        width, height = read(rom, "<II", ptr)
        warps, warp_ptr = read(rom, "<xB6xI", events)
        require(width and height and (not warps or warp_ptr), f"Map geometry {packed:#x}")
        tables[group][number] = [layout, warps, width, height]
        for index in range(warps):
            x, y = read(rom, "<hh", warp_ptr + 8*index)
            if not (0 <= x < width and 0 <= y < height):
                off_map.append((group, number, index))
    for offset in range(0, length, 4):
        packed, layout = read(rom, "<HH", address + offset)
        require(packed in headers and 0 < layout <= len(layouts) and layouts[layout-1],
                f"Invalid native override {packed:#x}/{layout}")
        entry = tables[packed >> 8][packed & 255]
        require(layout != entry[0] and layout not in entry[4:], f"Redundant override {packed:#x}/{layout}")
        entry.append(layout)
    return tables, sorted(off_map)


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
    tables, off_map = continue_maps(maps.rom, rows, counts, headers, layouts)
    for path in (ROOT / "docs/patcher-app.js", ROOT / "patcher/horizon-patcher.html"):
        source = path.read_text()
        indent = "  " if path.suffix == ".html" else ""
        groups = [json.dumps(group, separators=(",", ":")) for group in tables]
        literal = "const continueMaps = [\n" + ",\n".join(indent + "  " + g for g in groups) + "\n" + indent + "];"
        source, found = re.subn(r"const continueMaps = \[.*?\];", literal, source, flags=re.DOTALL)
        require(found == 1, f"Missing or repeated continueMaps in {path}")
        events = "const offMapWarpEvents = " + json.dumps(off_map, separators=(",", ":")) + ";"
        source, found = re.subn(r"const offMapWarpEvents = \[.*?\];", events, source)
        require(found == 1, f"Missing or repeated offMapWarpEvents in {path}")
        if write:
            path.write_text(source)
        require(source == path.read_text(), f"Stale {path} (regenerate with --write-tables)")
    measured = receipt["measured"]
    require(measured["hzsv_v3_bytes"] == 1024 and measured["save_block1_bytes"] == 14144
            and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["rom_used_bytes"] < 30*1024*1024 and ids["MAPSEC_NONE"] == 440
            and any(name == "gTrainers" and length == 3152*3*52 for name, _, length, _ in rows), measured)
    print("PASS linked tables", len(counts), "groups", len(headers), "maps", len(holes), "holes",
          sum(bool(ptr) for ptr in layouts), "live layouts of", size, len(off_map), "off-map warp events")
    return holes[0], layouts.index(0)+1, size


# The pinned Linux x86-64 libmGBA 0.10.2 ABI is the same as gba_save_restart_test.
# Step every instruction in C so short-lived SP changes (even unwritten frames)
# are measured separately from the byte sentinel. IRQ and SVC use their own
# stack pointers above the system stack. Never paint those reserved ranges.
PROBE = r"""
#ifdef HORIZON_M5_WORLD
#include <stdint.h>
typedef void (*Step)(void *);
typedef uint32_t (*Frame)(void *);
void monitor(void *core, const volatile uint32_t *regs, Step step, Frame frame, uint32_t *sample)
{
    uint32_t start = frame(core);
    do {
        step(core);
        uint32_t mode = regs[16] & 31;
        if (mode == 0x1f && regs[13] < sample[0]) {
            sample[0] = regs[13];
            sample[1] = regs[15] - ((regs[16] & 32) ? 2 : 4);
            sample[2] = regs[14];
        } else if (mode == 0x12 && regs[13] < sample[3]) {
            sample[3] = regs[13];
        } else if (mode == 0x13 && regs[13] < sample[4]) {
            sample[4] = regs[13];
        }
    } while (frame(core) == start);
}
#endif
"""


def build_monitor(out):
    path = out / "stack.so"
    subprocess.run(["cc", "-std=c11", "-O3", "-shared", "-fPIC", "-DHORIZON_M5_WORLD", "-x", "c",
                    "-", "-o", path], input=PROBE, text=True, check=True)
    monitor = ctypes.CDLL(str(path)).monitor
    monitor.argtypes = [ctypes.c_void_p]*4 + [ctypes.POINTER(ctypes.c_uint32)]
    monitor.restype = None
    return monitor


class Stack:
    def __init__(self, game, start, monitor):
        self.gba = game.gba
        self.start = start
        self.sample = (ctypes.c_uint32 * len(EMPTY_SAMPLE))(*EMPTY_SAMPLE)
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
            monitor(core, cpu, step, frame, self.sample)

        self.gba.run_frame = measured_frame

    def check(self, phase):
        current = self.gba.read(self.start, len(self.paint))
        free = next((i for i, b in enumerate(current) if b != self.paint[i]), len(current))
        low, pc, lr, irq, svc = self.sample
        result = (f"{phase}: static end {self.start:#010x}, minimum SP {low:#010x}, "
                  f"PC {pc:#010x}, LR {lr:#010x}, depth {SP-low} B, SP gap {low-self.start} B, "
                  f"untouched since boot {free} B, IRQ low {irq:#010x}, SVC low {svc:#010x}")
        require(low < SP and min(free, low-self.start) >= MIN_MARGIN, "Stack guard failed: " + result)
        require(SP <= irq <= IRQ_SP <= svc < IWRAM_END, "Banked stack guard failed: " + result)
        print("PASS", result, flush=True)
        # Reset only the instruction-level measurement. Repainting between
        # phases would overwrite live frames and hide earlier sentinel writes.
        self.sample[:] = EMPTY_SAMPLE


def candidate(flash, *, location=None, layout=None, party=None, warps=None, version=3,
              record_length=1024, bad_crc=False, options=0, flags=0, single=False, generation=2):
    """Clone generation one into slot zero. Recompute CRC and both affected checksums."""
    require(generation in (0, 2), "Slot zero must be just older or newer than generation one")
    result = bytearray(flash)
    for sector in range(14):
        dest = sector*4096
        source = dest + 14*4096
        chunk = memoryview(result)[dest:dest+4096]
        chunk[:] = flash[source:source+4096]
        index, = struct.unpack_from("<H", chunk, 4084)
        struct.pack_into("<I", chunk, 4092, generation)
        if index == 1:
            if location is not None:
                chunk[4:6] = bytes(location)
            for offset, warp in (warps or {}).items():
                require(offset in (0x0C, 0x14, 0x1C, 0x24), f"Unexpected warp offset {offset}")
                struct.pack_into("<BBBxhh", chunk, offset, *warp)
            if layout is not None:
                struct.pack_into("<H", chunk, 0x32, layout)
            if party is not None:
                chunk[0x234] = party
            length = 3968
        elif index == 4:
            length = 14144 - 3*3968
            record = chunk[HZSV_OFFSET-3*3968:length]
            struct.pack_into("<HH", record, 4, version, record_length)
            record[406] = options
            struct.pack_into("<I", record, 479, flags)
            crc = zlib.crc32(record[12:record_length], zlib.crc32(record[:8]))
            struct.pack_into("<I", record, 8, crc ^ bad_crc)
        else:
            continue
        total = sum(v for v, in struct.iter_unpack("<I", chunk[:length])) & 0xffffffff
        struct.pack_into("<H", chunk, 4086, (total + (total >> 16)) & 65535)
    if single:
        result[14*4096:28*4096] = b"\xff" * (14*4096)
    return bytes(result)


ERASED = (255, 255, 255, -1, -1)
# Keep the save compatibility cases independent of the native override table.
LAYOUT_VARIANTS = (
    (0, 7, 357), (0, 26, 392), (0, 45, 46), (0, 46, 319), (1, 4, 432), (15, 13, 441),
    (24, 46, 168), (24, 47, 169), (24, 79, 433), (24, 80, 434), (24, 81, 435), (24, 82, 436),
    (24, 84, 437), (24, 85, 438), (35, 86, 680), (35, 87, 681), (77, 11, 827), (77, 12, 828),
)
LEGACY_ESCAPE = (37, 42, 255, 8, -102)  # Route 23, signed y = 154
LEGACY_HEALS = {
    (77, 11, 255, 8, 9): (77, 11, 255, 7, 4),  # Old Sandgem Center
    (37, 9, 255, 11, 7): (39, 4, 255, 7, 4),   # Retired Indigo exterior to Viridian
}
LEGACY_FLOORS = {
    ((77, 11), 827): (958, (7, 4)),  # Sandgem Center 1F
    ((77, 12), 828): (959, (7, 7)),  # Sandgem Center 2F
}
OFF_MAP_EVENTS = ((0, 1, 9), (9, 9, 2), (9, 9, 3), (26, 19, 0), (26, 19, 1), (26, 20, 0), (26, 20, 1))


def slot_cases(hole, missing, maximum):
    """Expected native status and counter after checking both rotated slots."""
    yield dict(location=(0, 56), layout=411, party=0), 1, 2
    yield dict(location=(83, 6), layout=1307, party=6), 1, 2
    for group, number, layout in LAYOUT_VARIANTS:
        yield dict(location=(group, number), layout=layout, party=1), 1, 2
    yield dict(warps={0x1C: ERASED, 0x24: ERASED}), 1, 2
    yield dict(warps={0x24: LEGACY_ESCAPE}), 1, 2
    for warp in LEGACY_HEALS:
        yield dict(warps={0x1C: warp}), 1, 2
    invalid = [
        dict(location=(0, 57)), dict(location=(83, 7)), dict(location=(84, 62)),
        dict(location=(255, 0)), dict(location=divmod(hole, 256)), dict(layout=0),
        dict(layout=missing), dict(layout=maximum+1), dict(party=7), dict(party=255),
        dict(location=(83, 6), layout=411), dict(location=(0, 56), layout=1307),
        dict(location=(24, 46), layout=169), dict(location=(77, 11), layout=828),
    ]
    for offset in (0x0C, 0x14, 0x1C, 0x24):
        yield dict(warps={offset: (0, 0, 255, 29, 29)}), 1, 2
        bad = [(255, 0, 255, 0, 0), (83, 7, 255, 0, 0), (*divmod(hole, 256), 255, 1, 1),
               (0, 0, 255, 30, 29), (0, 0, 255, 29, 30), (0, 0, 255, -1, 0), (37, 42, 255, 8, -358)]
        if offset != 0x24:
            bad.append(LEGACY_ESCAPE)
        if offset != 0x1C:
            bad.extend(LEGACY_HEALS)
        else:
            bad.extend([(77, 11, 255, 7, 9), (37, 9, 255, 11, 8)])
        if offset in (0x0C, 0x14):
            yield dict(warps={offset: (0, 0, 5, -1, -1)}), 1, 2
            for event in ((0, 1, 8), (0, 1, 10), (9, 9, 1)):
                yield dict(warps={offset: (*event, -1, -1)}), 1, 2
            bad.extend((*event, 1, 1) for event in OFF_MAP_EVENTS)
            bad.extend([ERASED, (0, 0, 6, 0, 0), (0, 0, 254, 0, 0), (79, 5, 0, 0, 0)])
        else:
            bad.append((0, 0, 1, 1, 1))
        invalid.extend(dict(warps={offset: warp}) for warp in bad)
    for edits in invalid:
        yield edits, 255, 1
        yield dict(edits, single=True), 2, 0
    yield dict(options=8), 255, 1
    # A sealed unknown version takes precedence over current-version fields.
    # A damaged envelope cannot veto a good older generation.
    for version in (0, 1, 2, 4, 0x103, 0xffff):
        edits = dict(version=version, record_length=512 if version == 2 else 1024,
                     party=255, layout=0, warps={0x14: ERASED})
        yield edits, 3, 2
        yield dict(edits, single=True), 3, 2
        yield dict(edits, generation=0), 1, 1
        yield dict(edits, bad_crc=True), 255, 1
    for length in (16, 1020):
        yield dict(version=4, record_length=length), 3, 2
    for length in (12, 510, 1028):
        yield dict(version=4, record_length=length), 255, 1


def check_inspectors(cases):
    script = r"""
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {runInThisContext} from "node:vm";
import * as hosted from "./docs/patcher-app.js";
const html = readFileSync("patcher/horizon-patcher.html", "utf8");
const offline = runInThisContext(html.match(/<script id="horizon-codecs">([\s\S]*?)<\/script>/)[1] + "\nHorizonCodecs");
for (const [label, hex, status, counter] of JSON.parse(readFileSync(0, "utf8"))) {
    for (const api of [hosted, offline]) {
        const result = api.inspectSave(Buffer.from(hex, "hex"));
        assert.equal(result.status, status, label);
        if (status !== "invalid") assert.equal(result.counter, counter, label);
    }
}
"""
    subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                   input=json.dumps(cases), text=True, check=True)
    print("PASS both JS inspectors agree with native slot selection on", len(cases), "battery images")


def slots(rom, ids, out, flash, hole, missing, maximum):
    cases = []
    for edits, status, counter in slot_cases(hole, missing, maximum):
        battery = candidate(flash, **edits)
        old_heal = edits.get("warps", {}).get(0x1C)
        old_escape = edits.get("warps", {}).get(0x24)
        floor = LEGACY_FLOORS.get((edits.get("location"), edits.get("layout")))
        repair = status == 1 and (old_heal == ERASED or old_heal in LEGACY_HEALS or old_escape == LEGACY_ESCAPE)
        with cartridge(rom, ids, out, "slot", WorldMapGame, battery) as (g, _, private):
            if repair or floor:
                Game.continue_game(g)
            else:
                g.wait(lambda: g.callback("CB2_MainMenu"), "title", 1800, START)
                g.gba.step(120)
            actual = g.read("gSaveFileStatus", 16), g.read("gSaveCounter")
            require(actual == (status, counter), f"{edits}: {actual} expected {(status, counter)}")
            if status == 3:
                # The unsupported-version warning must block both Continue and New Game.
                for key in (A, B, START, A):
                    g.gba.press(key, 15)
                require(g.task("Task_WaitForSaveFileErrorWindow") is not None, f"Dismissed warning: {edits}")
            if status == 255:
                g.wait(lambda: g.task("Task_DisplayMainMenu") is not None, "Continue menu", 600, A)
                g.gba.step(60)
                g.gba.press(A)
                g.wait(g.field_control, "Continue field", 1200)
                require(g.record()[12] == KANTO and g.read("gSaveCounter") == counter, "wrong Continue slot")
            if floor:
                layout = g.gba.read16(g.gba.core, g.blocks()[0] + 0x32)
                require(Game.location(g)[:2] == edits["location"] and (layout, g.tile()) == floor,
                        f"Sandgem floor migration failed: {edits}")
            if repair:
                heal, escape = struct.iter_unpack("<BBBxhh", g.gba.read(g.blocks()[0] + 0x1C, 16))
                if old_escape == LEGACY_ESCAPE:
                    require(escape == (37, 42, 255, 8, 152), f"Signed Route 23 escape migrated to {escape}")
                elif old_heal == ERASED:
                    require(heal == escape and heal[0] != 255 and heal[2] == 255, "lost recovery target")
                else:
                    require(heal == LEGACY_HEALS[old_heal], f"Legacy heal {old_heal} migrated to {heal}")
            require(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES] == battery,
                    f"Slot selection rewrote the battery: {edits}")
            label = {1: "horizon", 2: "invalid", 3: "unsupported", 255: "horizon"}[status]
            cases.append((str(edits), battery.hex(), label, counter))
            print("PASS slot", edits, actual, flush=True)
    check_inspectors(cases)


def exercise(rom, ids, maps, out, start, monitor):
    from gba_m95_verify import GIRATINA, open_floor
    from gba_m162_verify import playing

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
    # Stress both ten-track Platinum arrangements through the actual map
    # and battle paths, including initialization, cries and sound effects.
    with cartridge(rom, ids, out, "distortion", WorldMapGame, saved) as (g, _, _):
        stack = Stack(g, start, monitor)
        Game.continue_game(g)
        g.repel_warp(GIRATINA, *open_floor(maps, GIRATINA))
        g.wait(lambda: playing(g, SONGS["MUS_HORIZON_DISTORTION_WORLD"]) and g.field_control(),
               "Distortion World field", 1200)
        g.gba.step(120)
        stack.check("Distortion World")
        g.start_fixture(struct.pack("<BHBH5xBHB", ids["SCR_OP_SETWILDBATTLE"], ids["SPECIES_GIRATINA_ORIGIN"],
                                    70, 0, ids["SCR_OP_SPECIAL"], ids["SPECIAL_BattleSetup_StartLegendaryBattle"],
                                    ids["SCR_OP_WAITSTATE"]))
        g.wait(lambda: g.callback("CB2_InitBattle"), "Giratina", 2400, A)
        g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in ids["battle_action_handlers"],
               "Giratina command menu", 3600, A)
        require(playing(g, SONGS["MUS_HORIZON_VS_GIRATINA"]), "Giratina battle BGM")
        stack.check("Origin Giratina")
    return flash


def cynthia(rom, ids, maps, out, start, monitor, flash):
    # The single-generation save still has the follower enabled. Loading its
    # graphics during VBlank can go deeper than the ensuing six-mon battle.
    with cartridge(rom, ids, out, "cynthia", WorldMapGame, flash) as (g, _, _):
        stack = Stack(g, start, monitor)
        Game.continue_game(g)
        require(g.read("gSaveCounter") == 1 and not g.record()[406], "Expected original follower settings")
        stack.check("one-slot Continue with follower")
        train(g)
        options(g)
        for _ in range(2):
            g.gba.press(RIGHT, 5)
        close(g)
        require(g.record()[406] == 3, "Expected Expert difficulty")
        team = trainer_fixture(g, maps, lambda: None)(1916, 8, CYNTHIA)
        g.wait(lambda: g.read("gBattlerControllerFuncs") & ~1 in ids["battle_action_handlers"],
               "Sinnoh Champion action menu", 3600, A)
        song = g.read("gSongTable", offset=CYNTHIA * 8)
        tracks = g.gba.read8(g.gba.core, song)
        require(len(team) == 6 and 0 < tracks <= 10 and g.read("gMPlayInfo_BGM") == song
                and g.read("gMPlayInfo_BGM", 32, 4) == (1 << tracks) - 1, "Cynthia party or BGM")
        stack.check(f"Sinnoh Cynthia on Expert, {tracks} music tracks")


def pc_items(g):
    """Test the three uncompressed sprite sheets that replaced the IWRAM buffer."""
    ids = g.symbols
    holder(g, "ITEM_POTION", "box")
    box = g.read("gPokemonStoragePtr") + 4
    g.write(box, g.gba.read(box + 419*80, 80))
    g.start_fixture(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_ShowPokemonStorageSystemPC"]))
    wait_task(g, "Task_PCMainMenu")
    for _ in range(3):
        g.gba.press(DOWN)
    g.gba.press(A)
    wait_task(g, "Task_PokeStorageMain")
    tags = struct.unpack("<64H", g.gba.read(ids["sSpriteTileRangeTags"], 128))
    sheets = []
    for tag in (7, 8, 9):  # GFXTAG_ITEM_ICON_0 through _2
        require(tags.count(tag) == 1, f"Missing or duplicated PC sprite tag {tag}")
        tile, count = struct.unpack("<HH", g.gba.read(ids["sSpriteTileRanges"] + 4*tags.index(tag), 4))
        require(count == 16 and tile + count <= 1024, "Invalid PC sheet range")
        sheets.append(g.gba.read(0x06010000 + tile*32, count*32))
    require(any(sheets[0]) and not any(sheets[1] + sheets[2]), "Expected one Potion and two blank sheets")
    g.gba.press(A, 45)
    g.gba.press(A, 80)
    _, _, data, growth, *_ = unpack_mon(g.gba.read(box, 80))
    require(struct.unpack_from("<H", data, growth+2)[0] & 1023 == 0, "Move Items did not take the Potion")


def daycare(rom, ids, out, start, monitor):
    with cartridge(rom, ids, out, "day-care", WorldMapGame) as (g, _, _):
        stack = Stack(g, start, monitor)
        g.new_game(JOHTO)
        g.at(PROFESSORS[JOHTO])
        g.starter_menu(JOHTO, 1)
        # Stage a full party. The lead is eight real steps short of level 14
        # on the medium-slow curve. Leave a free move slot for the reminder.
        mon = bytearray(g.party())
        g.write(ids["gParties"] + 100, mon * 5)
        g.write(ids["gPartiesCount"], b"\x06")
        pid, ot, data, growth, _, species, _ = unpack_mon(mon)
        require(species == ids["SPECIES_CYNDAQUIL"], "Expected the Johto fire starter")
        word, = struct.unpack_from("<I", data, growth + 4)
        struct.pack_into("<I", data, growth + 4, (word & ~0x1fffff) | (1612 - 8))
        struct.pack_into("<H", mon, 28, sum(struct.unpack("<24H", data)) & 65535)
        struct.pack_into("<12I", mon, SECURE_OFFSET, *(v ^ pid ^ ot for v in struct.unpack("<12I", data)))
        mon[84] = 13
        g.write(ids["gParties"], mon)
        g.set_fixture_moves((ids["MOVE_TACKLE"], 0, 0, 0))
        g.run_fixture(struct.pack("<BIB", ids["SCR_OP_ADDMONEY"], 50000, 0))
        counter = ("MAP_ROUTE117_POKEMON_DAY_CARE", 2, 4, UP)
        g.at(counter)
        g.gba.press(A)
        g.yes("deposit offer", advance=True)
        g.choose_storage_party_lead()
        g.yes("decline a second deposit", accept=False, advance=True)
        g.settle("deposit", 1800)
        require(g.read("gPartiesCount", 8) == 5, "Day Care deposit")
        g.repel_warp("MAP_LITTLEROOT_TOWN", 2, 2)
        require(_walk_steps(g, "RL" * 8) == 16, "Day Care steps")
        stack.check("Day Care deposit and growth")
        g.at(counter)
        g.gba.press(A)
        g.yes("decline another deposit", accept=False, advance=True)
        g.yes("withdraw", advance=True)
        g.yes("pay Day Care", advance=True)
        g.wait(lambda: g.task("Task_EvolutionScene") is not None, "pickup evolution", 3600, A)
        g.wait(lambda: g.task("Task_MoveRelearner_HandleInput") is not None, "pickup Move Reminder", 6000, A)
        species, moves = unpack_mon(g.party(5))[-2:]
        require(g.read("gPartiesCount", 8) == 6 and species == ids["SPECIES_QUILAVA"]
                and g.party(5)[84] == 14, "Day Care evolution in slot six")
        stack.check("Day Care withdrawal and evolution")
        g.wait(lambda: unpack_mon(g.party(5))[-1] != moves, "learn a reminder move", 3600, A)
        g.wait(lambda: g.field_control() and g.task("Task_DaycarePickup") is None,
               "finish pickup queue", 3600, A)
        require(unpack_mon(g.party(5))[-1][0] == ids["MOVE_TACKLE"], "Reminder replaced a protected move")
        stack.check("Day Care Move Reminder and field return")
        pc_items(g)
        stack.check("PC Move Items, icon load and Take")


def championship(rom, ids, out, start, monitor):
    with cartridge(rom, ids, out, "championship", WorldMapGame) as (g, shot, private):
        stack = Stack(g, start, monitor)
        g.init_career(KANTO)
        g.set_qualifications(7)
        g.write(ids["gParties"] + 100, g.party() * 5)
        g.write(ids["gPartiesCount"], b"\x06")
        require(g.badges() == [255] * 4 and g.record()[13] == 7, "Championship career setup")
        # Stage the earned bracket position, then run both six-mon battles,
        # victory callbacks, doors and the Hall transaction on the cartridge.
        setup = b"".join(struct.pack("<BHH", ids["SCR_OP_SETVAR"], var, value)
                         for var, value in ((STATE, 3), (SEED, 0)))
        g.warp(FINAL, 7, 10, setup)
        stack.check("32 badges and three qualifications")
        for name, room in (("Cynthia", FINAL), ("Red", GRAND)):
            g.round(name, room, shot, out, screenshot=False)
            stack.check(name + " battle through north exit")
        require(g.map_is(HALL) and g.save_variable(STATE) == 5, "No pending Hall ceremony")
        g.face_actor(7, 5)
        pockets = (("ITEMS", "ITEM_POTION"), ("POKE_BALLS", "ITEM_POKE_BALL"),
                   ("TM_HM", "ITEM_TM01"), ("BERRIES", "ITEM_ORAN_BERRY"), ("KEY_ITEMS", "ITEM_EXP_SHARE"))
        for name, filler in pockets:
            fill(g, name, filler)
            items = pocket(g, name)[1]
            require(items and all(item for item, _ in struct.iter_unpack("<HH", items)), name + " not full")
        before, counter = g.rewards(), g.read("gSaveCounter")
        g.gba.press(A)
        g.wait(lambda: g.message_is("HorizonWorld_RewardFullText"), "both prize pockets full", 3600, A)
        g.finish_ceremony(shot, out, 1, before, counter, pending=True)
        flash = private.with_suffix(".sav").read_bytes()[:FLASH_BYTES]
        record = flash_hzsv(flash, counter + 1)
        stack.check("full-Bag Hall of Fame save")
    with cartridge(rom, ids, out, "champion", WorldMapGame, flash) as (g, shot, _):
        stack = Stack(g, start, monitor)
        Game.continue_game(g)
        require(g.map_is(LOBBY) and g.titles() == 1 and g.read("gPartiesCount", 8) == 6 and not g.flag(HOENN, 201)
                and g.rewards() == before and g.record()[13] == record[13] == 7, "Hall save lost pending prizes")
        stack.check("cold Continue after the Hall save")
        options(g)
        for _ in range(3):
            g.gba.press(DOWN, 10)
        close(g)
        stack.check("late-game Career options")
        career_card(g, shot, out)
        stack.check("late-game Trainer Card and career summary")
        card_and_map(g, shot, out)
        stack.check("late-game Trainer Card and World Map help")
        g.open_start_action(MENU_WORLD_MAP)
        g.map_screen()
        for choice in ATLAS_CYCLE:
            g.choose_landmark(choice)
            g.assert_map_status(choice)
        close(g)
        stack.check("late-game World Map and landmark status")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--write-tables", action="store_true", help="refresh both JS tables from this build")
    args = parser.parse_args()
    rom, receipt, ids, maps = load_bundle(args.bundle)
    ids = symbols(rom) | ids
    bounds = check_tables(maps, ids, receipt, args.write_tables)
    start = stack_start(maps.elf, receipt["measured"]["iwram_used_bytes"])
    require(read(maps.rom, "<I", ids["sp_sys"])[0] == SP
            and read(maps.rom, "<I", ids["sp_irq"])[0] == IRQ_SP, "Startup stack boundaries changed")
    with tempfile.TemporaryDirectory(prefix="m182-") as directory:
        out = Path(directory)
        monitor = build_monitor(out)
        flash = exercise(rom, ids, maps, out, start, monitor)
        cynthia(rom, ids, maps, out, start, monitor, flash)
        daycare(rom, ids, out, start, monitor)
        championship(rom, ids, out, start, monitor)
        slots(rom, ids, out, flash, *bounds)


if __name__ == "__main__":
    main()
