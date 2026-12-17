#!/usr/bin/env python3
"""Audit linked M5 door banks and exercise real door and escalator warps in libmGBA."""
import argparse
from collections import Counter, namedtuple
from pathlib import Path
import struct

from ds_to_gba.doors_m5 import TREADS
from ds_to_gba.sinnoh_reach_m5 import grid_tile
from gba_m3_verify import DOWN, KANTO, LEFT, SINNOH, UP
from gba_m4_kanto_verify import symbols
from gba_m5_verify import require
from gba_m9_verify import linked_header_names, load_bundle, read
from gba_m56_playtest import (_elf_symbols, _set_hzsv_badges, _set_hzsv_story_flag,
                             parse_all_elf_map_symbols)
from gba_m86_verify import cartridge
from gba_m121_verify import Game

# Half-open BG tile intervals from the pinned tileset_anims.c DMA destinations.
# Include every timer phase, even those not sampled during a short live warp.
DMA = {
    "BattleDome": [],  # floor palette blending only
    "General": [(432, 462), (464, 474), (480, 490), (496, 502), (508, 512)],
    "HnsJohtoGeneral": [(416, 434), (450, 462), (508, 512)],
    "InitKantoGeneral": [(416, 482), (508, 512)],
    "InitKantoCeladonCity": [(744, 752)], "InitKantoSilphCo": [(976, 984)],
    "Building": [(496, 500)], "Dewford": [(682, 688)], "Slateport": [(736, 740)],
    "Mauville": [(608, 672)], "SinnohMortiMauville": [(608, 672), (1020, 1024)],
    "Rustboro": [(640, 672), (960, 964)], "Pacifidlog": [(976, 1006), (1008, 1016)],
    "EverGrande": [(736, 768)], "Lavaridge": [(672, 676), (800, 808)],
    "Sootopolis": [(752, 848)], "BattleFrontierOutsideWest": [(730, 736)],
    "BattleFrontierOutsideEast": [(730, 736)],
    "Petalburg": [], "Fallarbor": [], "Fortree": [], "Lilycove": [], "Mossdeep": [],
}
WIND = "Sinnoh_VALLEY_WINDWORKS_OUTSIDE"
HIGH = {"Johto_GoldenrodCity": 157, "Johto_MahoganyTown": 8, WIND: 9}
VRAM = 0x06000000
DOOR = struct.Struct("<HbxIBBxxIIIHxx")
Door = namedtuple("Door", "mt dx bank sound size tiles palettes secondary scratch")


def animation_tiles(maps, banks, callbacks):
    result = set()
    for bank in banks:
        address, = read(maps.rom, "<I", bank + 20)
        if address:
            name = callbacks.get(address, "").removeprefix("InitTilesetAnim_")
            require(name in DMA, f"Unreviewed VRAM callback {name} at {address:#x}")
            for first, end in DMA[name]:
                result.update(range(first, end))
    return result


def scratch(row):
    width = 16 if row.size > 1 else 8
    first = row.scratch if row.secondary else 1024 - width
    require(512 <= first <= 1024 - width, f"Invalid scratch tile {first}")
    return range(first, first + width)


def door_table(maps, ids, sizes):
    start = ids["sDoorAnimGraphicsTable"]
    require(sizes[start] % DOOR.size == 0, "DoorGraphics ABI changed")
    rows = [Door(*read(maps.rom, DOOR.format, a)) for a in range(start, start + sizes[start], DOOR.size)]
    require(not any(rows[-1]) and all(r.tiles for r in rows[:-1]), "Door table sentinel")
    return rows[:-1]


def resolve(rows, mt, banks, frlg):
    matches = [r for r in rows if r.mt == mt and
               ((r.bank, r.secondary) == banks if r.secondary else not frlg and r.bank in banks)]
    require(len(matches) <= 1, f"Ambiguous door {mt:#x} in {banks}")
    return matches[0] if matches else None


def audit(maps, ids, receipt):
    elf = list(_elf_symbols(maps.elf))
    sizes = {addr: size for name, addr, size, section in elf if section and size}
    callbacks = {addr: name.split(".")[0] for name, addr, _, _ in elf
                 if name.startswith(("InitTilesetAnim_", "InitKanto"))}
    rows = door_table(maps, ids, sizes)
    names = linked_header_names(maps)
    rooms = {p: n for n, p in parse_all_elf_map_symbols(maps.elf).items() if p in names}
    counts, high = Counter(), Counter()
    seen, doors, centers = set(), {}, {}
    total = ice = 0
    treads = {}
    for packed, name in names.items():
        room = rooms[packed]
        grid = maps.grid(packed)
        header = maps.header(room)
        layout, = read(maps.rom, "<I", header)
        border, _, p, s, frlg, bw, bh = read(maps.rom, "<IIIIBBB", layout + 8)
        banks = p, s
        split = grid[5]
        tables = [read(maps.rom, "<I", b+12)[0] for b in banks]
        def refs(mt):
            return read(maps.rom, "<8H", tables[mt >= split] + (mt % split)*16)
        placed = Counter(c & 1023 for c in grid[2])
        tiles = {mt: {r & 1023 for r in refs(mt)} for mt in placed}
        if name in HIGH:
            high[name] = sum(n for mt, n in placed.items() if max(tiles[mt]) >= 1016)
        if name.startswith("Johto_IcePath_"):
            ice += sum(n for mt, n in placed.items() if tiles[mt] & {435, 437, 439})
            require(not animation_tiles(maps, banks, callbacks) & {435, 437, 439}, name+" ice DMA")
        if bw * bh:
            for c in read(maps.rom, f"<{bw*bh}H", border):
                tiles[c & 1023] = {r & 1023 for r in refs(c & 1023)}
        active = {}
        for mt in placed:
            if grid[3 + (mt >= split)][mt % split] != 0x69:
                continue
            row = resolve(rows, mt, banks, frlg)
            if not row:
                continue
            active[mt] = row
            used = set().union(*tiles.values()) | animation_tiles(maps, banks, callbacks)
            require(used.isdisjoint(scratch(row)), f"{name} BG collision {used.intersection(scratch(row))}")
            require(row.sound in range(3) and row.size in range(4) and row.tiles % 4 == 0,
                    f"{name} bad door graphics {row}")
            palettes = read(maps.rom, "<16B" if row.size > 1 else "<8B", row.palettes)
            require(max(palettes) < 13, f"{name} bad palettes {palettes}")
            if row.secondary:
                base = ids["sHorizonDoorSheets"]
                require(row.size == 0 and row.sound < 2 and (row.tiles-base) % 768 == 0
                        and 0 <= row.tiles-base <= sizes[base]-768, name+" invalid animation sheet")
                panel = mt
                if row.dx:
                    require(row.dx == -1 and mt == 0x282 and
                            all(grid[2][i-1] & 1023 == 0x22B for i, c in enumerate(grid[2]) if c & 1023 == mt),
                            name+" Valor door alignment")
                    panel = 0x22B
                require(palettes == tuple(r >> 12 for r in refs(panel)), name+" mismatched closed palette")
                frames = read(maps.rom, "<256s256s256s", row.tiles)
                require(len(set(frames)) == 3, name+" static sheet")
        for x, y, _, index, number, group in maps.rows(room)[1]:
            total += 1
            cell = grid_tile(grid, (x, y))
            if not cell:
                continue  # Native off-map dynamic warp placeholders.
            mt, behavior = cell[0] & 1023, cell[1]
            dest = group * 256 + number
            if behavior in (0x6A, 0x6B) and name.endswith("_Frlg"):
                require(banks == (ids["gTileset_JohtoKanto15Primary"], ids["gTileset_JohtoKanto15Secondary"])
                        and mt == (0x24D if behavior == 0x6A else 0x255), name+" escalator layout")
                centers[room] = (x, y, rooms[dest], mt == 0x24D)
                if not treads:
                    # The 14 appended metatiles follow the M13.2 PC. Check the
                    # actual linked attributes and art independently of C.
                    end = split + sizes[tables[1]] // 16
                    attrs, = read(maps.rom, "<I", s + 16)
                    for i, (idle, *_) in enumerate(TREADS):
                        first = end - 14 + i*2
                        variants = idle, first, first+1
                        require(len({read(maps.rom, "<H", attrs + 2*(v-split)) for v in variants}) == 1
                                and len({refs(v)[:4] for v in variants}) == 1
                                and all(r >> 12 == 11 or r == 0 for v in variants for r in refs(v)[4:]),
                                f"Escalator frame mismatch at {idle:#x}")
                        treads[idle] = variants
            if behavior != 0x69:
                continue
            require(mt in active, f"Unregistered {name} {(x, y)} {mt:#x}")
            row = active[mt]
            seen.add(row)
            if name.startswith("Johto_"):
                region = "Johto"
            elif name.startswith("Sinnoh_"):
                region = "Sinnoh"
            elif name.startswith("Kanto_") or name.endswith("_Frlg"):
                region = "Kanto"
            elif name.startswith("HorizonWorld"):
                region = "Championship"
            else:
                region = "Hoenn" if read(maps.rom, "<B", header + 25)[0] in (1, 2, 3, 6) else "Hoenn interiors"
            counts[region] += 1
            doors[name, x, y] = (room, rooms[dest], row, animation_tiles(maps, banks, callbacks))
    require(len(names) == len(rooms) == 1338 and total == 3827, f"Topology {len(names)}, {total}")
    require(counts == {"Kanto": 103, "Johto": 55, "Sinnoh": 153, "Hoenn": 132,
                       "Championship": 1, "Hoenn interiors": 63}, str(counts))
    require(high == HIGH and ice == 7, f"High-tile fixtures {high}, Ice Path {ice}")
    require(sum(bool(r.secondary) for r in seen) == receipt["conversion"]["m5_world"]["doors"]["registrations"],
            "Unexercised imported registration")
    require(len(centers) == 22 and all(centers[dst] == (x, y, room, not up)
                                       for room, (x, y, dst, up) in centers.items()), "Center warp pairs")
    print("PASS 1338 maps, 3827 warps, zero BG collisions", counts, high, "Ice Path", ice)
    return doors, centers, sizes, treads


CASES = (
    ("PalletTown_Frlg", 6, 14), ("PalletTown_Frlg", 16, 13),
    ("ViridianCity_Frlg", 26, 26), ("ViridianCity_Frlg", 36, 19),
    ("PewterCity_Frlg", 15, 16), ("SaffronCity_Frlg", 33, 30),
    ("Johto_NewBarkTown", 20, 11), ("Johto_NewBarkTown", 10, 9),
    ("Johto_CherrygroveCity", 47, 7), ("Johto_CherrygroveCity", 41, 7),
    ("Johto_GoldenrodCity", 44, 11), ("Johto_MahoganyTown", 15, 10),
    ("Johto_EcruteakCity", 39, 22), ("Sinnoh_TwinleafTown", 16, 18),
    ("Sinnoh_SandgemTown", 9, 8), ("Sinnoh_SandgemTown", 17, 8),
    ("Sinnoh_SandgemTown", 27, 8), (WIND, 21, 79), ("Sinnoh_VEILSTONE_CITY", 25, 30),
    ("LittlerootTown", 5, 8), ("OldaleTown", 6, 16),
)


def stable_bg(g, excluded):
    # Compare every static character, including off-camera tiles. A door
    # overwriting a distant facade still fails even if the camera never pans.
    return tuple(g.gba.read32(g.gba.core, VRAM + i*4) for i in range(8192) if i//8 not in excluded)


def animate(g, name, row, dma, opening, leaving=False):
    owner = "Task_ExitDoor" if leaving else "Task_DoDoorWarp"
    g.wait(lambda: g.task("Task_AnimateDoor") is not None, name+" door task", 180, UP if opening else 0)
    task = g.task("Task_AnimateDoor")
    parent = g.task(owner)
    require(parent is not None and g.read("gTasks", 16, parent+10) == task//40, name+" invalid door task ID")
    area = scratch(row)
    excluded = set(area) | dma
    before = stable_bg(g, excluded)
    expected = read(g.maps.rom, "<256s256s256s", row.tiles)
    frames, pictures, rotor = [], {}, set()
    for _ in range(32):
        if g.task("Task_AnimateDoor") is None:
            break
        phase, counter = struct.unpack("<HH", g.gba.read(g.symbols["gTasks"]+task+16, 4))
        if name == WIND:
            pixels = g.gba.read(VRAM + 1020*32, 128)
            require(pixels in g.rotors, "Windworks rotor overwritten")
            rotor.add(pixels)
        if counter == 3:
            frame = phase if opening else 3-phase
            if frame:
                require(g.gba.read(VRAM + area.start*32, 256) == expected[frame-1],
                        f"{name} wrong live VRAM frame {frame}")
            require(stable_bg(g, excluded) == before, f"{name} damaged surrounding graphics")
            frames.append(frame)
            pictures[frame] = g.shot()
        g.gba.step()
    require(frames == ([0, 1, 2, 3] if opening else [3, 2, 1, 0]), f"{name} door order {frames}")
    require(name != WIND or len(rotor) >= 2, "Rotor stopped during door animation")
    # The camera has moved one tile north while entering. On return it is
    # again centred on the doorstep. Exclude the player's hat at the sill.
    y = 56 if opening or leaving else 72
    crops = [pictures[f].crop((112, y, 128, y+11)).tobytes() for f in range(4)]
    require(len(set(crops)) == 4, f"{name} door did not visibly animate ({len(set(crops))} frames)")
    if opening:
        for i, image in pictures.items():
            image.save(g.out / f"{name}-{g.tile()[0]}-{i}.png")


def round_trips(g, doors):
    _set_hzsv_badges(g, [255]*4)
    _set_hzsv_story_flag(g, KANTO, g.receipt["conversion"]["m4_kanto"]["campaign"]["flags"]["HIDEOUT"])
    _set_hzsv_story_flag(g, SINNOH, 134)  # Works Key
    for name, x, y in CASES:
        if g.only and g.only != name:
            continue
        room, dest, row, dma = doors[name, x, y]
        g.place(room, x, y+1, UP)
        animate(g, name, row, dma, True)
        animate(g, name, row, dma, False)
        g.arrived(dest)
        require(any(w[:2] == g.tile() and w[5]*256 + w[4] == g.maps.ids[room] for w in g.maps.rows(dest)[1]),
                f"{dest} unexpected indoor landing {g.tile()}")
        g.wait(lambda: g.task("Task_ExitDoor") is not None, dest+" exit", 600, DOWN)
        animate(g, name, row, dma, False, leaving=True)
        g.arrived(room)
        require(g.tile() == (x, y+1) and g.map_entry((x, y)) & 1023 == row.mt, name+" unsafe exit")
        print("PASS open, close, return", dest, "scratch", area_label(row), flush=True)


def area_label(row):
    area = scratch(row)
    return f"{area.start}-{area.stop-1}"


def ride(g, room, centers):
    x, y, dest, up = centers[room]
    require(g.tile() == (x+1, y), room+" wrong escalator approach")
    g.wait(lambda: g.task("Task_DrawEscalator") is not None, room+" ride", 120, LEFT)
    for landing in (room, dest):
        if landing == dest:
            g.wait(lambda: g.map_is(dest) and g.task("Task_DrawEscalator") is not None, dest+" arrival", 600)
        bottom = centers[landing][-1]
        cells = [(x+j, y+i) for i in (-1, 0, 1) for j in (-1, 0, 1)]
        grid = g.maps.grid(g.maps.ids[landing])
        idle = [grid_tile(grid, pt)[0] for pt in cells]
        indices = (0, 1, 3, 4) if bottom else (3, 4, 6)
        for index, row in zip(indices, TREADS if bottom else TREADS[4:]):
            require(idle[index] & 1023 == row[0], landing+" wrong packed flight")
        phases, pictures = [], {}
        for _ in range(240):
            task = g.task("Task_DrawEscalator")
            if task is None:
                break
            state, stage = struct.unpack("<HH", g.gba.read(g.symbols["gTasks"]+task+8, 4))
            phase = stage if bottom == up else (-stage) % 3
            current = [g.map_entry(pt) for pt in cells]
            # A video frame can end inside StopEscalator, after the idle
            # redraw and immediately before DestroyTask.
            if state == 0 and stage == 2 and current == idle:
                g.gba.step()
                require(g.task("Task_DrawEscalator") is None, landing+" premature reset")
                break
            for i, (orig, value) in enumerate(zip(idle, current)):
                if i not in indices:
                    require(value == orig, landing+" changed landing surround")
                else:
                    require(value & ~1023 == orig & ~1023 and
                            (value & 1023) == g.treads[orig & 1023][phase],
                            f"{landing} incorrect tread phase {i=} {phase=} {orig=:x} {value=:x}")
            if not phases or phase != phases[-1]:
                phases.append(phase)
            if state == 4 and landing == room and phase not in pictures:
                pictures[phase] = g.shot().crop((96, 56, 112, 96)).tobytes()
            g.gba.step()
        require(phases[:3] == ([0, 1, 2] if up == bottom else [0, 2, 1]), f"{landing} phases {phases}")
        if landing == room:
            require(len(set(pictures.values())) == 3, room+" static tread pixels")
    g.arrived(dest)
    require(g.tile() == (x+1, y) and [g.map_entry(pt) for pt in cells] == idle, dest+" idle restoration")
    print("PASS moving treads", room, "to", dest, flush=True)


def escalators(g, centers):
    for room, (x, y, upstairs, up) in sorted(centers.items()):
        if up:
            g.place(room, x+1, y, LEFT)
            ride(g, room, centers)
            ride(g, upstairs, centers)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("/tmp/m133-captures"))
    parser.add_argument("--only", choices=sorted({c[0] for c in CASES}), help="Run a single door map")
    parser.add_argument("--case", choices=["audit", "doors", "escalators"])
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    doors, centers, sizes, treads = audit(maps, ids, receipt)
    if args.case == "audit":
        return
    ids = symbols(rom) | ids
    rotor = ids["sWindworksRotorFrames"]
    with cartridge(rom, ids, args.out, "m133", Game) as (g, shot, _):
        g.maps, g.receipt, g.shot, g.out = maps, receipt, shot, args.out
        g.rotors = {read(maps.rom, "<128s", rotor+i)[0] for i in range(0, sizes[rotor], 128)}
        g.treads, g.only = treads, args.only
        g.begin(KANTO)
        if args.case != "escalators":
            round_trips(g, doors)
        if not args.only and args.case != "doors":
            escalators(g, centers)


if __name__ == "__main__":
    main()
