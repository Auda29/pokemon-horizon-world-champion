#!/usr/bin/env python3
"""Check linked M5 Continue tables, rotated flash slots and the IWRAM system stack."""
import argparse
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import zlib

from ds_to_gba.regional_music_m189 import SONGS
from gba_m2b_verify import SECURE_OFFSET, unpack_mon
from gba_m3_verify import A, B, DOWN, JOHTO, KANTO, RIGHT, SINNOH, START, UP
from gba_m4_kanto_verify import symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import (ATLAS_CYCLE, FINAL, GRAND, HALL, HOENN, LOBBY, MENU_WORLD_MAP,
                           PROFESSORS, SEED, STATE, WorldMapGame, career_card, linked_trainer_count)
from gba_m9_verify import linked_maps, load_bundle, read, require
from gba_m15_verify import fill, pocket
from gba_m56_playtest import _elf_symbols, _walk_steps
from gba_m86_verify import cartridge
from gba_m161_verify import save
from gba_m162_verify import CYNTHIA, trainer_fixture
from gba_m173_verify import holder, wait_task
from gba_m183_verify import card_and_map, close, options
from gba_release import MIN_STACK_BUDGET
from gba_save_restart_test import FLASH_BYTES, Game, HZSV_OFFSET, MGBA, flash_hzsv, validate_hzsv

ROOT = Path(__file__).resolve().parents[1]
SP = 0x03007E40
IRQ_SP = 0x03007FA0
IWRAM_END = 0x03008000
MIN_MARGIN = 1024
EMPTY_SAMPLE = (SP, 0, 0, IWRAM_END, IWRAM_END)


def audit_build_log(path, measured):
    """Allow only the pinned graphics metadata and unused newlib stub diagnostics."""
    png = {"libpng warning: bKGD: invalid index": 209, "libpng warning: iCCP: known incorrect sRGB profile": 3}
    stubs = {"_close", "_lseek", "_read", "_write"}
    log = re.sub(r"\x1b\[[0-9;]*m", "", path.read_text())
    require(f'Audited {measured["rom_used_bytes"]:,} ROM bytes' in log, "Incomplete or stale M5 build log")
    graphics = 0
    for line in log.splitlines():
        if not re.search(r"\b(?:warning|error|fatal error):", line, re.I):
            continue
        # Concurrent make jobs can interleave stdout and libpng stderr.
        for warning in png:
            count = line.count(warning)
            require(count <= png[warning], f"More than the pinned {warning} diagnostics")
            png[warning] -= count
            graphics += count
            line = line.replace(warning, "")
        if not re.search(r"\b(?:warning|error):", line, re.I):
            continue
        stub = re.fullmatch(r".*/newlib/libc/reent/\w+r\.c:\d+:\(\.text\+0x[0-9a-f]+\): warning: "
                            r"(_\w+) is not implemented and will always fail", line)
        if stub and stub[1] in stubs:
            stubs.remove(stub[1])
            continue
        raise ValueError(f"Unexpected build diagnostic: {line}")
    print("PASS build log, no C/LTO/script warnings,", graphics, "known PNG and", 4-len(stubs), "newlib diagnostics")


# The sweep runs the exact linked Thumb routine on a private copy of the
# cartridge. Only its entry branch and padding are replaced. No test hooks,
# RAM tables or callbacks are needed in the shipped engine.
ARM_SWEEP = r"""
typedef unsigned char u8;
typedef unsigned short u16;
typedef unsigned int u32;
typedef u8 (*Check)(const u8 *);
__asm__(".arm\n.global _start\n_start:\nldr sp, =0x03007e40\nb sweep\n");
static u8 at(u16 *pos, int x, int y) {
    pos[0] = x;
    pos[1] = y;
    return ((Check)VALIDATOR)((const u8 *)pos);
}
void sweep(void) {
    u16 words[0x238/2];
    u8 *block = (u8 *)words;
    volatile u32 *out = (volatile u32 *)0x02001000;
    const u8 *counts = (const u8 *)COUNTS;
    const u32 *const *layouts = (const u32 *const *)LAYOUT_TABLE;
    Check check = (Check)VALIDATOR;
    u32 hits = 0, calls = 0, bad = 0, kept = 0;
    for (u32 i = 0; i < sizeof(words); i++) block[i] = 0;
    for (u32 g = 0; g < GROUPS; g++) {
        block[4] = g;
        for (u32 n = 0; n < counts[g]; n++) {
            block[5] = n;
            for (u32 i = 0; i <= LAYOUTS+2; i++) {
                u32 layout = i == LAYOUTS+2 ? 65535 : i;
                block[0x32] = layout;
                block[0x33] = layout >> 8;
                if (check(block)) {
                    u32 pair = (g << 24) | (n << 16) | layout;
                    if (hits < 4096) out[5+hits] = pair;
                    hits++;
                    if (!layout || layout > LAYOUTS || !layouts[layout-1]) {
                        bad = pair;
                    } else {
                        int w = layouts[layout-1][0], h = layouts[layout-1][1];
                        if (!at(words, w-1, h-1) || !at(words, w-1, 0) || !at(words, 0, h-1)
                         || at(words, -1, 0) || at(words, 0, -1) || at(words, w, 0) || at(words, 0, h)
                         || at(words, -32768, -32768) || at(words, 32767, 32767))
                            bad = pair;
                        words[0] = words[1] = 0;
                    }
                }
                calls++;
            }
        }
    }
    // Use this private sector as SaveBlock1. Record both input and output
    // so an invalid override silently remapped to a real song also fails.
    *(u8 *volatile *)SAVE_PTR = block;
    volatile u16 *music = words + 0x2c/2;
    for (u32 i = 0; i <= 65535; i++) {
        *music = i;
        ((void (*)(void))VALIDATE_MUSIC)();
        if (*music) {
            if (kept < 1024) out[4101+kept] = (i << 16) | *music;
            kept++;
        }
    }
    out[1] = calls;
    out[2] = hits;
    out[3] = bad;
    out[4] = kept;
    out[0] = 0x485a5356;
    for (;;) {}
}
"""


def sweep_arm(rom, ids, counts, size, out, calls):
    base = 0x09F00000
    elf = out / "sweep.elf"
    binary = out / "sweep.bin"
    private = out / "sweep.gba"
    require(0x08000000 <= ids["HorizonM5_ValidContinue"] < base, "Missing release validator")
    require(0x08000000 <= ids["HorizonM5_ValidateSavedMusic"] < base, "Missing saved music validator")
    subprocess.run(["arm-none-eabi-gcc", "-mcpu=arm7tdmi", "-marm", "-Os", "-ffreestanding", "-nostdlib",
                    "-Wall", "-Werror", f"-Wl,-Ttext={base:#x}", f'-DVALIDATOR={ids["HorizonM5_ValidContinue"] | 1}',
                    f'-DVALIDATE_MUSIC={ids["HorizonM5_ValidateSavedMusic"] | 1}',
                    f'-DSAVE_PTR={ids["gSaveBlock1Ptr"]}', f'-DLAYOUT_TABLE={ids["gMapLayouts"]}',
                    f'-DCOUNTS={ids["MAP_GROUP_COUNT"]}', f"-DGROUPS={len(counts)}", f"-DLAYOUTS={size}",
                    "-o", elf, "-x", "c", "-"], input=ARM_SWEEP, text=True, check=True)
    subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", elf, binary], check=True)
    entry, = struct.unpack_from("<I", elf.read_bytes(), 24)
    stub = binary.read_bytes()
    offset = base - 0x08000000
    image = bytearray(rom)
    require(base <= entry < base + len(stub) and not entry % 4 and len(image) >= offset+len(stub)
            and set(image[offset:offset+len(stub)]) <= {0, 255}, "Expected unused cartridge padding")
    struct.pack_into("<I", image, 0, 0xEA000000 | ((entry - 0x08000008) >> 2))
    image[offset:offset+len(stub)] = stub
    private.write_bytes(image)
    gba = MGBA(private)
    try:
        for _ in range(1200):
            gba.step(32)
            if gba.read32(gba.core, 0x02001000) == 0x485A5356:
                break
        else:
            raise ValueError("Timed out executing linked ARM Continue sweep")
        checked, count, bad, kept = struct.unpack("<4I", gba.read(0x02001004, 16))
        require(checked == calls and count <= 4096, ("ARM sweep count", checked, count))
        require(not bad, f"ARM position bounds mismatch for map/layout {bad:#010x}")
        require(kept <= 1024, ("ARM savedMusic sweep count", kept))
        music = struct.unpack(f"<{kept}I", gba.read(0x02001000+4101*4, kept*4))
        return list(struct.unpack(f"<{count}I", gba.read(0x02001014, count*4))), list(music)
    finally:
        gba.close()


def exhaustive(maps, ids, size, out):
    """Compare every group slot and layout, including holes and invalid IDs."""
    headers = dict(linked_maps(maps.rom, maps.groups, list(_elf_symbols(maps.elf))))
    counts = read(maps.rom, "<85B", ids["MAP_GROUP_COUNT"])
    expected = sorted([packed << 16 | read(maps.rom, "<H", addr+18)[0] for packed, addr in headers.items()]
                      + [g << 24 | n << 16 | layout for g, n, layout in LAYOUT_VARIANTS])
    calls = sum(counts) * (size+3)
    pairs, checks = (1378, 2283840) if "HorizonM23_Silver" in ids else (1376, 2277792)
    require(len(expected) == len(set(expected)) == pairs and calls == checks, "Unexpected map/layout roster")
    actual, music = sweep_arm(maps.rom, ids, counts, size, out, calls)
    require(actual == expected, f"ARM Continue mismatch: {sorted(set(actual) ^ set(expected))[:10]}")
    songs = [i for i in (*range(350, 559), *range(610, 778))
             if read(maps.rom, "<H", ids["gSongTable"] + i*8 + 4)[0] == 0] + [0x7fff, 0xffff]
    require(music == [i << 16 | i for i in songs], "ARM savedMusic sanitization differs from the linked BGM roster")
    print("PASS all 65536 savedMusic values,", len(songs), "nonzero overrides retained")
    pointers = read(maps.rom, f"<{size}I", ids["gMapLayouts"])
    dimensions = {pair & 65535: read(maps.rom, "<II", pointers[(pair & 65535)-1]) for pair in expected}
    script = r"""
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
const {counts, size, expected, calls, dimensions, songs} = JSON.parse(readFileSync(0, "utf8"));
const js = readFileSync("docs/patcher-app.js", "utf8");
const html = readFileSync("patcher/horizon-patcher.html", "utf8");
const offline = html.match(/<script id="horizon-codecs">([\s\S]*?)<\/script>/)[1];
for (const [validate, validMusic] of [
    Function(js.replace(/^export \{.*?\};/gm, "").replace(/^export /gm, "") + "\nreturn [validContinue, validSavedMusic];")(),
    Function(offline.replace("return {validateSelection,", "return {validContinue, validSavedMusic, validateSelection,")
             + "\nreturn [HorizonCodecs.validContinue, HorizonCodecs.validSavedMusic];")()
]) {
    const kept = [];
    for (let i = 0; i <= 0xffff; i++) if (validMusic(i)) kept.push(i);
    assert.deepEqual(kept, [0, ...songs]);
    const block = new Uint8Array(0x238), data = new DataView(block.buffer);
    let checked = 0;
    const accepted = [];
    for (let g = 0; g < counts.length; g++) for (let n = 0; n < counts[g]; n++) {
        block[4] = g;
        block[5] = n;
        for (let i = 0; i <= size+2; i++) {
            const layout = i === size+2 ? 65535 : i;
            data.setUint16(0x32, layout, true);
            if (validate(block)) {
                accepted.push(((g << 24) | (n << 16) | layout) >>> 0);
                const [w, h] = dimensions[layout];
                for (const [x, y] of [[w-1, h-1], [w-1, 0], [0, h-1], [-1, 0], [0, -1],
                                       [w, 0], [0, h], [-32768, -32768], [32767, 32767]]) {
                    data.setInt16(0, x, true);
                    data.setInt16(2, y, true);
                    assert.equal(validate(block), x >= 0 && y >= 0 && x < w && y < h,
                                 `Map ${g}:${n}, layout ${layout}, position ${x},${y}`);
                }
                data.setUint32(0, 0, true);
            }
            checked++;
        }
    }
    assert.equal(checked, calls);
    assert.deepEqual(accepted, expected);
}
"""
    subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT, check=True, text=True,
                   input=json.dumps(dict(counts=counts, size=size, expected=expected, calls=calls,
                                         dimensions=dimensions, songs=songs)))
    print("PASS exhaustive linked ARM and both JS validators, 65536 music IDs and", calls, "pairs each,", len(expected),
          "accepted with all four corners and six out-of-bounds positions checked")


def stack_start(elf, used):
    """Cross-check the receipt against every allocated IWRAM section before painting RAM."""
    require(elf[:6] == b"\x7fELF\x01\x01", "Expected a little-endian ELF32 cartridge")
    offset, = struct.unpack_from("<I", elf, 32)
    stride, count = struct.unpack_from("<HH", elf, 46)
    require(stride >= 40 and offset + count * stride <= len(elf), "Invalid ELF section table")
    sections = (struct.unpack_from("<10I", elf, offset + i*stride) for i in range(count))
    end = max((s[3] + s[5] for s in sections if s[2] & 2 and 0x03000000 <= s[3] < IWRAM_END and s[5]),
              default=0)
    require(end == 0x03000000 + used and 0x03000000 < end <= SP - MIN_STACK_BUDGET,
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


MOVED_TO_EWRAM = {
    "sWorldMapStatus": 64,
    "sImageTables_DigitalDisplay": 104,
    "gBattleResults": 88,
    "gRamSaveSectorLocations": 112,
    "sSpriteTileRanges": 256,
    "sSpriteTileRangeTags": 128,
}


def check_ram_symbols(rows, measured):
    # The linker can repack BSS padding across LTO partitions. Account
    # separately for the sized symbols and the linked extent.
    for bank, memory, expected in ((2, "ewram", (707, 224213)), (3, "iwram", (305, 26739))):
        sizes = [size for _, addr, size, section in rows if section < 0xff00 and size and addr >> 24 == bank]
        require((len(sizes), sum(sizes)) == expected, f"Static {memory.upper()} symbol budget changed")
        print("PASS", memory.upper(), len(sizes), "sized symbols,", sum(sizes), "bytes in",
              measured[memory+"_used_bytes"], "linked bytes")
    for symbol, expected in MOVED_TO_EWRAM.items():
        matches = [(addr >> 24, size) for name, addr, size, section in rows
                   if 0 < section < 0xff00 and name.split(".lto_priv.", 1)[0] == symbol]
        require(matches == [(2, expected)], f"{symbol}: expected one {expected} B EWRAM object, got {matches}")
    print("PASS six relocated EWRAM buffers,", sum(MOVED_TO_EWRAM.values()), "bytes")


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
    alternate = {layout: list(read(maps.rom, "<II", layouts[layout-1]))
                 for group in tables for row in group if row for layout in row[4:]
                 if list(read(maps.rom, "<II", layouts[layout-1])) != row[2:4]}
    live_count = 1234 if "HorizonM23_Silver" in ids else 1232
    require(sum(bool(pointer) for pointer in layouts) == live_count, "Linked layout roster changed")
    music = {i for i in (*range(350, 559), *range(610, 778))
             if read(maps.rom, "<H", ids["gSongTable"] + i*8 + 4)[0] == 0}
    for path in (ROOT / "docs/patcher-app.js", ROOT / "patcher/horizon-patcher.html"):
        source = path.read_text()
        literal, = re.findall(r"const savedBgm = (\[.*?\]);", source)
        present = {i for low, high in json.loads(literal) for i in range(low, high+1)}
        require(present == music, f"Unexpected saved music roster in {path}")
        indent = "  " if path.suffix == ".html" else ""
        groups = [json.dumps(group, separators=(",", ":")) for group in tables]
        literal = "const continueMaps = [\n" + ",\n".join(indent + "  " + g for g in groups) + "\n" + indent + "];"
        source, found = re.subn(r"const continueMaps = \[.*?\];", literal, source, flags=re.DOTALL)
        require(found == 1, f"Missing or repeated continueMaps in {path}")
        events = "const offMapWarpEvents = " + json.dumps(off_map, separators=(",", ":")) + ";"
        source, found = re.subn(r"const offMapWarpEvents = \[.*?\];", events, source)
        require(found == 1, f"Missing or repeated offMapWarpEvents in {path}")
        sizes = "const alternateSizes = " + json.dumps(alternate, separators=(",", ":")) + ";"
        source, found = re.subn(r"const alternateSizes = \{.*?\};", sizes, source)
        require(found == 1, f"Missing or repeated alternateSizes in {path}")
        if write:
            path.write_text(source)
        require(source == path.read_text(), f"Stale {path} (regenerate with --write-tables)")
    measured = receipt["measured"]
    check_ram_symbols(rows, measured)
    require(measured["hzsv_v3_bytes"] == 1024 and measured["save_block1_bytes"] == 14144
            and measured["save_block1_headroom_after_hzsv_bytes"] == 1728
            and measured["rom_used_bytes"] < 30*1024*1024 and ids["MAPSEC_NONE"] == 440
            and any(name == "gTrainers" and length == linked_trainer_count(ids)*3*52 for name, _, length, _ in rows), measured)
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


def candidate(flash, *, location=None, layout=None, pos=None, music=None, party=None, warps=None, version=3,
              record_length=1024, bad_crc=False, options=0, flags=0, single=False, generation=2,
              name=None, gender=None, johto_badges=None):
    """Edit a copy of generation one, resealing HZSV and sectors 0, 1 and 4."""
    require(generation in (0, 1, 2), "Expected generation one or its immediate neighbours")
    result = bytearray(flash)
    for sector in range(14):
        dest = (sector + (generation % 2)*14)*4096
        source = (sector + 14)*4096
        chunk = memoryview(result)[dest:dest+4096]
        chunk[:] = flash[source:source+4096]
        index, = struct.unpack_from("<H", chunk, 4084)
        struct.pack_into("<I", chunk, 4092, generation)
        if index == 0:
            length = 2544
            if name is not None:
                chunk[:8] = name
            if gender is not None:
                chunk[8] = gender
        elif index == 1:
            if location is not None:
                chunk[4:6] = bytes(location)
                if pos is None:
                    pos = (1, 1)
            if pos is not None:
                struct.pack_into("<hh", chunk, 0, *pos)
            if music is not None:
                struct.pack_into("<H", chunk, 0x2C, music)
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
            if johto_badges is not None:
                record[16] = johto_badges
            record[406] = options
            struct.pack_into("<I", record, 479, flags)
            crc = zlib.crc32(record[12:record_length], zlib.crc32(record[:8]))
            struct.pack_into("<I", record, 8, crc ^ bad_crc)
        else:
            continue
        total = sum(v for v, in struct.iter_unpack("<I", chunk[:length])) & 0xffffffff
        struct.pack_into("<H", chunk, 4086, (total + (total >> 16)) & 65535)
    if single:
        other = (1 - generation % 2)*14*4096
        result[other:other+14*4096] = b"\xff" * (14*4096)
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
    ((37, 0), 481): (481, (6, 15)),  # Retired Pallet pier
    ((76, 0), 814): (814, (7, 3)),   # Old Horizon House 2F
    ((76, 1), 815): (815, (5, 7)),   # Old Horizon House 1F
    ((77, 11), 827): (958, (7, 4)),  # Sandgem Center 1F
    ((77, 12), 828): (959, (7, 7)),  # Sandgem Center 2F
}
OFF_MAP_EVENTS = ((0, 1, 9), (9, 9, 2), (9, 9, 3), (26, 19, 0), (26, 19, 1), (26, 20, 0), (26, 20, 1))


def slot_cases(hole, missing, maximum):
    """Expected native status and counter after checking both rotated slots."""
    for pos in ((0, 0), (29, 29)):
        yield dict(location=(0, 0), layout=1, pos=pos), 1, 2
    for location, layout, pos in (((37, 0), 481, (11, 24)), ((76, 0), 814, (6, 10)), ((76, 1), 815, (12, 10)),
                                  ((77, 11), 827, (19, 19)), ((77, 12), 828, (19, 19))):
        yield dict(location=location, layout=layout, pos=pos), 1, 2
    yield dict(location=(0, 56), layout=411, party=0), 1, 2
    yield dict(location=(83, 6), layout=1307, party=6), 1, 2
    for group, number, layout in LAYOUT_VARIANTS:
        yield dict(location=(group, number), layout=layout, party=1), 1, 2
    yield dict(warps={0x1C: ERASED, 0x24: ERASED}), 1, 2
    yield dict(warps={0x24: LEGACY_ESCAPE}), 1, 2
    for warp in LEGACY_HEALS:
        yield dict(warps={0x1C: warp}), 1, 2
    invalid = [
        *(dict(location=(0, 0), layout=1, pos=pos)
          for pos in ((-1, 0), (0, -1), (30, 0), (0, 30), (-32768, 0), (0, 32767))),
        *(dict(location=(77, n), layout=layout, pos=pos) for n, layout in ((11, 827), (12, 828)) for pos in ((0, 20), (20, 0))),
        dict(location=(77, 11), layout=958, pos=(7, 9)), dict(location=(77, 12), layout=959, pos=(14, 7)),
        dict(location=(37, 0), layout=481, pos=(10, 25)), dict(location=(76, 0), layout=814, pos=(7, 9)),
        dict(location=(76, 1), layout=815, pos=(12, 13)),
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
for (const [label, hex, status, counter, repair] of JSON.parse(readFileSync(0, "utf8"))) {
    for (const api of [hosted, offline]) {
        const result = api.inspectSave(Buffer.from(hex, "hex"));
        assert.equal(result.status, status, label);
        if (status !== "invalid") assert.equal(result.counter, counter, label);
        assert.equal(result.musicRepair, repair, label);
    }
}
"""
    subprocess.run(["node", "--input-type=module", "--eval", script], cwd=ROOT,
                   input=json.dumps(cases), text=True, check=True)
    print("PASS both JS inspectors agree with native slot selection on", len(cases), "battery images")


def menu_status(g):
    g.wait(lambda: g.callback("CB2_MainMenu"), "title", 1800, START)
    g.gba.step(120)
    return g.read("gSaveFileStatus", 16), g.read("gSaveCounter")


def continue_recovery(g, counter):
    g.wait(lambda: g.task("Task_DisplayMainMenu") is not None, "Continue menu", 600, A)
    g.gba.step(60)
    g.gba.press(A)
    g.wait(g.field_control, "Continue field", 1200)
    require(g.record()[12] == KANTO and g.read("gSaveCounter") == counter, "wrong Continue slot")


def player_slots(rom, ids, out, flash):
    # The 3.2 inspectors reject a bad name *after* slot selection. Only the
    # 3.3 cartridge can recover the older generation, so test it separately.
    older = candidate(flash, generation=1, name=b"\xbb\xff" + bytes(6), johto_badges=0x1F)
    missing = b"\xbb" * 8
    for label, edits, expected in (
        ("missing EOS", dict(name=missing), (255, 1)),
        ("zero name", dict(name=bytes(8)), (255, 1)),
        ("single corrupt", dict(name=missing, single=True), (2, 0)),
        ("sealed unsupported", dict(name=missing, version=4), (3, 2)),
        ("control", dict(name=b"\xbb\xf7\xff" + bytes(5)), (255, 1)),
        ("invalid gender", dict(gender=2), (255, 1)),
        ("seven characters", dict(name=b"\xf1\xf2\xf3\x00\xf4\xf5\xf6\xff", gender=1), (1, 2)),
        ("post-EOS garbage", dict(name=b"\xbb\xff" + b"\xfe"*6), (1, 2)),
    ):
        battery = candidate(older, johto_badges=0x3F, **edits)
        with cartridge(rom, ids, out, "player", WorldMapGame, battery) as (g, _, private):
            status, counter = menu_status(g)
            require((status, counter) == expected, (label, status, counter, expected))
            if status in (1, 255):
                record = flash_hzsv(battery, counter)
                require(g.record() == record, label + " wrong HZSV at menu")
                if status == 255:
                    continue_recovery(g, counter)
                else:
                    g.gba.press(A)
                    g.wait(g.field_control, "Continue field", 1200)
                # ResumeCareer may reseal discovery and recovery information.
                crc = validate_hzsv(g.record())
                require(g.read("gSaveCounter") == counter and g.badges() == list(record[16:400:96]),
                        label + " lost generation or badges")
                print("PASS player field", label, "badges", g.badges(), f"CRC {crc:08x}")
            require(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES] == battery,
                    label + " rewrote Flash")
            print("PASS player slot", label, (status, counter), flush=True)


def mixed_cases(flash):
    """Build two complete, checksummed slots. Only Horizon counters may compete."""
    for counter, retail, version in ((1, 2, 3), (2, 3, 3), (0xFFFFFFFF, 0, 3), (0, 0xFFFFFFFF, 3),
                                     (1, 2, 4), (0, 0xFFFFFFFF, 4), (1, 2, None)):
        horizon = candidate(flash, version=version or 3)[:14*4096]
        image = bytearray(flash)
        for generation in (counter, retail):
            for i in range(14):
                pos = ((generation % 2)*14+i)*4096
                if generation == retail or version is None:
                    # An all-zero sector has a valid zero checksum at both
                    # Horizon and Emerald lengths, and contains no HZSV.
                    image[pos:pos+4096] = bytes(4096)
                    struct.pack_into("<HHII", image, pos+4084, i, 0, 0x08012025, generation)
                else:
                    image[pos:pos+4096] = horizon[i*4096:(i+1)*4096]
                    struct.pack_into("<I", image, pos+4092, generation)
        expected = {None: (2, 0, "emerald", retail), 3: (255, counter, "horizon", counter),
                    4: (3, counter, "unsupported", counter)}[version]
        yield f"v{version} #{counter} plus retail #{retail}", bytes(image), expected


def mixed_slots(rom, ids, out, flash):
    cases = []
    for label, image, (status, counter, verdict, reported) in mixed_cases(flash):
        with cartridge(rom, ids, out, "mixed", WorldMapGame, image) as (g, _, private):
            actual = menu_status(g)
            require(actual == (status, counter), (label, actual, status, counter))
            if status == 255:
                continue_recovery(g, counter)
            require(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES] == image, label+" wrote Flash")
            cases.append((label, image.hex(), verdict, reported))
            print("PASS mixed slot", label, actual)
    check_inspectors(cases)


def published_beta(beta_rom, rom, ids, out, flash):
    """Compare both actual title screens without loading a damaged viewport in beta."""
    data = beta_rom.read_bytes()
    pin = json.loads((ROOT / "config/release-beta-3.0.0.json").read_text())["rom"]["sha256"]
    require(sha256(data).hexdigest() == pin, "Expected the published beta-3.0.0 ROM")
    private = out / "published-beta.gba"
    private.write_bytes(data)
    battery = private.with_suffix(".sav")
    cases = []
    for edit, beta, dev in (({}, 2, 2), (dict(pos=(-1, 0)), 2, 1), (dict(pos=(30, 0)), 2, 1),
                            (dict(layout=411), 2, 1), (dict(warps={0x14: (0, 0, 255, 30, 0)}), 2, 1),
                            (dict(layout=451), 1, 1), (dict(party=7), 1, 1)):
        # A legal options change gives the two generations distinct CRCs.
        image = candidate(flash, options=1, **edit)
        records = {n: flash_hzsv(image, n) for n in (1, 2)}
        require(records[1] != records[2], "Ambiguous generation markers")
        battery.write_bytes(image)
        gba = MGBA(private)
        try:
            for _ in range(70):
                gba.press(START, 12)
            gba.step(120)
            ram = gba.read(0x02000000, 0x40000)
        finally:
            gba.close()
        # No beta ELF required. Match the entire record at its SaveBlock1
        # offset and the corresponding first sector header, excluding scratch
        # copies of the individual sectors used during validation.
        chosen = []
        for n, record in records.items():
            first = (n % 2)*14*4096
            header, = [image[i:i+0x34] for i in range(first, first+14*4096, 4096)
                       if struct.unpack_from("<H", image, i+4084)[0] == 1]
            start = ram.find(header)
            while start >= 0:
                if ram.startswith(record, start + HZSV_OFFSET):
                    chosen.append(n)
                start = ram.find(header, start+1)
        require(chosen == [beta] and battery.read_bytes()[:FLASH_BYTES] == image, ("beta selection", edit, chosen))
        with cartridge(rom, ids, out, "candidate", WorldMapGame, image) as (g, _, dev_rom):
            require(menu_status(g) == (1 if dev == 2 else 255, dev), ("candidate selection", edit))
            require(dev_rom.with_suffix(".sav").read_bytes()[:FLASH_BYTES] == image, "Candidate rewrote Flash")
        cases.append((str(edit), image.hex(), "horizon", dev))
        print("PASS beta-3.0.0 and linked M5 counters", edit, beta, dev)
    check_inspectors(cases)


def hoenn_continue(rom, ids, maps, out, beta_rom=None):
    """Keep the saved viewport nonempty and exercise actual cold field/music loads."""
    from gba_m95_verify import open_floor

    room = "MAP_PETALBURG_CITY"
    with cartridge(rom, ids, out, "hoenn-writer", WorldMapGame) as (g, _, private):
        g.new_game(KANTO)
        g.at(PROFESSORS[KANTO])
        g.starter_menu(KANTO, 0)
        g.repel_warp(room, *open_floor(maps, room))
        g.wait(lambda: g.map_is(room) and g.field_control(), room, 1200)
        point = g.tile()
        flash = save(g, private)
    block, = [flash[i:i+3968] for i in range(14*4096, 28*4096, 4096)
              if struct.unpack_from("<H", flash, i+4084)[0] == 1]
    require(any(block[0x34:0x234]) and struct.unpack_from("<hh", block) == point, "Empty Hoenn viewport")
    require(ids["gHorizonSongTableEnd"] - ids["gSongTable"] == 778*8, "Unexpected linked song count")
    if beta_rom:
        published_beta(beta_rom, rom, ids, out, flash)
    cases = []
    for point_bad in ((-1, 0), (0, -1), (30, 0), (0, 30), (0x7FFF, 0x7FFF)):
        for single in (True, False):
            image = candidate(flash, pos=point_bad, single=single)
            label = f"Hoenn viewport {point_bad}, single={single}"
            with cartridge(rom, ids, out, "hoenn-viewport", WorldMapGame, image) as (g, _, private):
                actual = menu_status(g)
                require(actual == ((2, 0) if single else (255, 1)), (label, actual))
                if not single:
                    continue_recovery(g, 1)
                    require(g.map_is(room) and g.tile() == point, (label, g.tile(), point))
                require(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES] == image, label+" wrote Flash")
            cases.append((label, image.hex(), "invalid" if single else "horizon", 0 if single else 1))
            print("PASS", label)
    for saved in (0, 1, 349, 367, 559, 609, 778, 0xBEEF, 0xFFFF, 0x7FFF, 403, 420, 558, 610, 777):
        image = candidate(flash, music=saved)
        value = 0 if saved in (1, 349, 367, 559, 609, 778, 0xBEEF) else saved
        expected = {0: 362, 0x7FFF: 360 if point[0] < 24 else 402}.get(value, value)
        with cartridge(rom, ids, out, "restored-music", WorldMapGame, image) as (g, _, private):
            Game.continue_game(g)
            g.gba.step(60)
            actual = (g.gba.read16(g.gba.core, g.blocks()[0]+0x2C), g.read("sCurrentMapMusic", 16),
                      g.read("gMPlayInfo_BGM"))
            song = g.read("gSongTable", offset=8*(0 if expected == 0xFFFF else expected))
            require(actual == (value, expected, song), (saved, actual, (value, expected, song)))
            require(g.map_is(room) and g.tile() == point and g.read("gSaveCounter") == 2, room)
            require(private.with_suffix(".sav").read_bytes()[:FLASH_BYTES] == image, "Music repair wrote Flash")
            print("PASS restored savedMusic", saved, "->", value, "playing", expected)
            cases.append((f"savedMusic {saved}", image.hex(), "horizon", 2, *([saved] if saved != value else [])))
    check_inspectors(cases)


def slots(rom, ids, out, flash, hole, missing, maximum):
    cases = []
    for edits, status, counter in slot_cases(hole, missing, maximum):
        battery = candidate(flash, **edits)
        old_heal = edits.get("warps", {}).get(0x1C)
        old_escape = edits.get("warps", {}).get(0x24)
        floor = LEGACY_FLOORS.get((edits.get("location"), edits.get("layout")))
        if status != 1:
            floor = None
        repair = status == 1 and (old_heal == ERASED or old_heal in LEGACY_HEALS or old_escape == LEGACY_ESCAPE)
        with cartridge(rom, ids, out, "slot", WorldMapGame, battery) as (g, _, private):
            if repair or floor:
                Game.continue_game(g)
                actual = g.read("gSaveFileStatus", 16), g.read("gSaveCounter")
            else:
                actual = menu_status(g)
            require(actual == (status, counter), f"{edits}: {actual} expected {(status, counter)}")
            if status == 3:
                # The unsupported-version warning must block both Continue and New Game.
                for key in (A, B, START, A):
                    g.gba.press(key, 15)
                require(g.task("Task_WaitForSaveFileErrorWindow") is not None, f"Dismissed warning: {edits}")
            if status == 255:
                continue_recovery(g, counter)
            if floor:
                layout = g.gba.read16(g.gba.core, g.blocks()[0] + 0x32)
                require(Game.location(g)[:2] == edits["location"] and (layout, g.tile()) == floor,
                        f"Legacy position migration failed: {edits}, got {layout}, {g.tile()}")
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
        # Reach the late Distortion World branch with all three boulders
        # placed. Restore the complete fixture before the subsequent save.
        original = g.record()
        progress = bytearray(original)
        offset = 16 + 96 * SINNOH
        progress[offset] = 0x7F
        for bit in (138, 145, 150, 151, 156, 201, 157, 158, 159, 174, 175, 192, 193, 194, 195, 225):
            progress[offset + 4 + bit // 8] |= 1 << (bit % 8)
        struct.pack_into("<I", progress, 8, zlib.crc32(progress[:8] + progress[12:]))
        address = g.blocks()[0] + HZSV_OFFSET
        g.write(address, progress)
        g.open_start_action(MENU_WORLD_MAP)
        g.map_screen()
        g.gba.press(START, 8)
        for choice in ATLAS_CYCLE:
            g.choose_landmark(choice)
        g.choose_landmark(SINNOH)
        g.gba.step(12)
        require(g.record() == progress, "Journal changed HZSV")
        stack.check("World Map journal through Distortion World")
        g.write(address, original)
        close(g)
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


def script_returns(rom, ids, maps, out):
    """Check that the two implicit waitstates still return field control."""
    from gba_m3_verify import ARRIVALS
    from gba_m8_verify import no_fade
    from gba_m95_verify import open_floor
    from gba_m121_verify import Game as FieldGame
    from gba_m162_verify import start_label

    # This task lacks the Task_ prefix that linked_ids normally normalizes.
    ids = ids | {"PlayerPCProcessMenuInput": ids["PlayerPCProcessMenuInput"] & ~1}
    with cartridge(rom, ids, out, "script-returns", FieldGame) as (g, _, _):
        g.maps = maps
        g.begin(KANTO)
        g.place(ARRIVALS[KANTO], 1, 2, UP)
        g.gba.press(A)
        g.wait(lambda: g.task("PlayerPCProcessMenuInput") is not None, "bedroom PC item menu", 900, A)
        g.gba.step(12)
        g.gba.press(B)
        g.wait(g.field_control, "bedroom PC closes", 600)
        require(g.map_is(ARRIVALS[KANTO]) and g.tile() == (1, 2), "PC return moved player")
        print("PASS Pallet bedroom PC opens and releases field control")

        g.place("MAP_SINNOH_SANDGEM_TOWN", *open_floor(maps, "MAP_SINNOH_SANDGEM_TOWN"))
        g.run_fixture(struct.pack("<BH", ids["SCR_OP_SETRESPAWN"], ids["HEAL_LOCATION_SINNOH_SANDGEM"]))
        g.write(ids["gParties"]+86, bytes(2))
        g.write(ids["gBattleOutcome"], bytes([2]))
        start_label(g, "HorizonSinnoh_StoryBlackout")
        g.wait(lambda: g.callback("CB2_WhiteOut"), "scripted blackout", 600)
        g.wait(lambda: g.field_control() and no_fade(g), "blackout return", 6000, A)
        require(g.map_is("MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F") and g.tile() == (7, 4)
                and struct.unpack_from("<H", g.party(), 86)[0] > 0, "Unsafe blackout return")
        print("PASS Sinnoh scripted blackout heals at Sandgem and releases field control")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--write-tables", action="store_true", help="refresh both JS tables from this build")
    parser.add_argument("--exhaustive", action="store_true",
                        help="sweep all ARM and browser map/layout pairs, position bounds and ARM saved music IDs")
    parser.add_argument("--build-log", type=Path, help="check the completed release build log for new warnings")
    parser.add_argument("--beta-rom", type=Path, help="compare title-screen slot choices with a private beta-3.0.0 ROM")
    args = parser.parse_args()
    rom, receipt, ids, maps = load_bundle(args.bundle)
    WorldMapGame.lang = receipt.get("lang", "en")
    ids = symbols(rom) | ids
    bounds = check_tables(maps, ids, receipt, args.write_tables)
    start = stack_start(maps.elf, receipt["measured"]["iwram_used_bytes"])
    require(read(maps.rom, "<I", ids["sp_sys"])[0] == SP
            and read(maps.rom, "<I", ids["sp_irq"])[0] == IRQ_SP, "Startup stack boundaries changed")
    print("PASS initial stack clearance", SP-start, "bytes, required", MIN_STACK_BUDGET,
          "bytes including", MIN_MARGIN, "bytes of runtime margin")
    with tempfile.TemporaryDirectory(prefix="m182-") as directory:
        out = Path(directory)
        if args.build_log:
            audit_build_log(args.build_log, receipt["measured"])
        if args.exhaustive:
            exhaustive(maps, ids, bounds[-1], out)
        monitor = build_monitor(out)
        flash = exercise(rom, ids, maps, out, start, monitor)
        player_slots(rom, ids, out, flash)
        cynthia(rom, ids, maps, out, start, monitor, flash)
        daycare(rom, ids, out, start, monitor)
        championship(rom, ids, out, start, monitor)
        script_returns(rom, ids, maps, out)
        mixed_slots(rom, ids, out, flash)
        hoenn_continue(rom, ids, maps, out, args.beta_rom)
        slots(rom, ids, out, flash, *bounds)


if __name__ == "__main__":
    main()
