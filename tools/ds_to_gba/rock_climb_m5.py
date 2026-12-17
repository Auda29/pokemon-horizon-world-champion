"""M5 Sinnoh cliff faces. Endpoints are walkable tiles, in Morti map space."""

from collections import defaultdict
import json
from struct import iter_unpack, pack, unpack_from

from .sinnoh_morti_m5 import _read_u16_grid, _write_u16_grid
from .sinnoh_geometry import ROCK_CLIMB

# Keep existing campaign stairs and paths, particularly the approaches to
# Route 217 and Snowpoint. No existing walkable square becomes solid.
RUNS = {
    "VEILSTONE_CITY": [(18, 36, 18, 42)],
    "SUNYSHORE_CITY": [(57, 37, 57, 41)],
    "MT_CORONET_1F_SOUTH": [(27, 9, 27, 11)],
    "MT_CORONET_OUTSIDE_NORTH": [(45, 5, 45, 9), (55, 22, 59, 22), (54, 31, 54, 37)],
    "MT_CORONET_OUTSIDE_SOUTH": [(31, 20, 31, 27)],
    "MT_CORONET_4F_ROOMS_1_AND_2": [(6, 14, 6, 19)],
    "MT_CORONET_1F_TUNNEL_ROOM": [(12, 44, 12, 48), (4, 49, 9, 49)],
    "VICTORY_ROAD_1F": [(37, 32, 37, 37), (21, 33, 21, 38), (21, 48, 21, 53),
                        (35, 48, 35, 53), (18, 64, 18, 69)],
    "SENDOFF_SPRING": [(28, 7, 28, 12), (21, 35, 21, 41)],
    "VALOR_LAKEFRONT": [(18, 56, 20, 56), (50, 61, 50, 63)],
    "ACUITY_LAKEFRONT": [(20, 47, 20, 52)],
    "ROUTE_207": [(54, 21, 58, 21)],
    "ROUTE_208": [(21, 8, 21, 11)],
    "ROUTE_210_NORTH": [(59, 7, 68, 7), (72, 9, 76, 9)],
    "ROUTE_211_EAST": [(13, 1, 13, 6)],
    "ROUTE_213": [(83, 0, 83, 2), (84, 4, 84, 7)],
    "ROUTE_216": [(35, 16, 35, 24)],
    "Route225": [(8, 84, 12, 84)],
    "Route226": [(4, 5, 4, 10), (19, 11, 19, 17), (32, 12, 32, 21),
                 (38, 12, 38, 19), (26, 14, 26, 20), (50, 17, 50, 20),
                 (13, 17, 13, 23), (20, 17, 20, 21)],
    "Route227": [(20, 17, 20, 22)],
    "StarkMountain": [(6, 20, 6, 24), (12, 25, 12, 30), (20, 25, 20, 30)],
    "StarkMountain_Room2_East": [(4, 4, 4, 11), (38, 5, 38, 11), (21, 28, 21, 37)],
    "StarkMountain_Room2_West": [(44, 16, 44, 23), (41, 24, 41, 31), (38, 32, 38, 38),
                                 (38, 51, 38, 58), (21, 66, 21, 76)],
}

# Source starts (Platinum matrix coordinates), including merged courses.
OMITTED = {
    "MT_CORONET_OUTSIDE_SOUTH": "31,13 and 31,19 share one uninterrupted wall with no intermediate shelf.",
    "MT_CORONET_1F_TUNNEL_ROOM": "11,26 runs along a corridor instead of across a wall.",
    "VALOR_LAKEFRONT": "37,45; 25,45; 36,45; 22,49 overlap the resort, hedge and forest.",
    "ACUITY_LAKEFRONT": "35,40 would cross trees and the lake trail.",
    "ROUTE_213": "75,0 and 77,3 cross the resort building; 76,6 crosses its hedge; 37,20 ends at a fence.",
    "Route225": "16,2 has no upper landing above the northern escarpment.",
    "Route226": "28,21 is level trail and water below the main cliff.",
}


def course(run):
    x, y, a, b = run
    if (x == a) == (y == b) or a < x or b < y:
        raise ValueError(f"Invalid climb axis {run}")
    return [(x+i*(x != a), y+i*(y != b)) for i in range(a-x+b-y+1)]


def grips(path):
    """Two staggered stone handholds using General palette 0. No palette writes."""
    from PIL import Image

    sheet = Image.open(path / "tiles.png")
    refs = {v & 1023 for v, in iter_unpack("<H", (path / "metatiles.bin").read_bytes())}
    free = [i for i in range(sheet.width*sheet.height//64) if i+512 not in refs and
            not sheet.crop((i%16*8, i//16*8, i%16*8+8, i//16*8+8)).getbbox()]
    if sheet.width != 128 or sheet.mode != "P" or len(free) < 2:
        raise ValueError(f"No safe grip tiles in {path}")
    for tile, pattern in zip(free, (
        ("00000000", "00077770", "00711227", "07122337", "07333567", "00756770", "00077000", "00000000"),
        ("00000000", "00000000", "00777000", "07112700", "71233570", "73556700", "07777000", "00000000"),
    )):
        for y, row in enumerate(pattern):
            for x, ink in enumerate(row):
                sheet.putpixel((tile%16*8+x, tile//16*8+y), int(ink))
    sheet.save(path / "tiles.png", bits=4)
    return 512+free[0], 512+free[1]


def install(tree):
    from .world_championship_m5 import replace_once

    layouts = {l["id"]: l for l in json.loads((tree / "data/layouts/layouts.json").read_text())["layouts"]}
    maps = {n: json.loads((tree / "data/maps" / ("Sinnoh_"+n) / "map.json").read_text()) for n in RUNS}
    used = defaultdict(set)
    for l in layouts.values():
        symbol = l["secondary_tileset"]
        if symbol.startswith("gTileset_SinnohMorti"):
            for key in ("blockdata_filepath", "border_filepath"):
                used[symbol].update(v & 1023 for v, in iter_unpack("<H", (tree / l[key]).read_bytes()))
    primary = tree / "data/tilesets/primary/morti_general"
    variants, routes, header = {}, [], []
    for name, room in maps.items():
        l = layouts[room["layout"]]
        w, h = l["width"], l["height"]
        path = tree / l["blockdata_filepath"]
        cells = _read_u16_grid(path, w, h)
        symbol = l["secondary_tileset"]
        bank = symbol.split("Morti")[1].lower()
        secondary = tree / ("data/tilesets/secondary/morti_"+bank)
        if symbol not in variants:
            a, b = grips(secondary)
            # Preserve bank lengths, including short banks. Use only slots
            # with normal behaviour absent from all shared layouts and borders.
            attrs = bytearray((secondary / "metatile_attributes.bin").read_bytes())
            words = bytearray((secondary / "metatiles.bin").read_bytes())
            free = [k for k in range(len(attrs)//2) if k+512 not in used[symbol] and attrs[k*2] == 0]
            refs = {}
            for horizontal in (False, True):
                source = {"cave": 0x211, "snowpoint": 0x223, "lavaridge": 0x279,
                          "veilstone": 0x208}.get(bank, 0x73 if horizontal else 0x79)
                tiles = ((primary if source < 512 else secondary) / "metatiles.bin").read_bytes()
                background = unpack_from("<8H", tiles, source%512*16)
                base = background[4:] if bank == "veilstone" else background[:4]
                grip = (0, a, b, 0) if horizontal else (a, 0, 0, b)
                index = free.pop()
                words[16*index:16*index+16] = pack("<8H", *base, *grip)
                attrs[2*index:2*index+2] = pack("<H", ROCK_CLIMB)
                refs[horizontal] = 512+index
            (secondary / "metatile_attributes.bin").write_bytes(attrs)
            (secondary / "metatiles.bin").write_bytes(words)
            variants[symbol] = refs
        occupied = {(e["x"], e["y"]) for key in ("warp_events", "object_events", "bg_events", "coord_events")
                    for e in room[key]}
        for run in RUNS[name]:
            points = course(run)
            old = [cells[y*w+x] for x, y in points]
            if (len(points) < 3 or occupied.intersection(points) or any(v & 0xC00 or v >> 12 in (1, 15)
                    for v in (old[0], old[-1])) or not all(v & 0xC00 for v in old[1:-1])):
                raise ValueError(f"{name}: blocked climb or landing {run} {old} {occupied.intersection(points)}")
            x, y, a, b = run
            mt = variants[symbol][y == b]
            for i, j in points[1:-1]:
                cells[j*w+i] = (cells[j*w+i] & 0xFC00) | mt
            routes.append(dict(map=room["id"], run=run, original=old, metatile=mt, tileset=symbol))
            header.append(f"    {{ {room['id']}, {x}, {y}, {a}, {b} }},")
        _write_u16_grid(path, cells)
    (tree / "include/horizon_m123_climbs.h").write_text("\n".join(header)+"\n")
    # Reject sideways approaches, including from parallel stairways. Apply
    # the same landing check to the A-button and party menu entry points.
    for source, anchor in (("field_control_avatar", "&& !IsRockClimbActive()"),
                           ("party_menu", "if (MetatileBehavior_IsRockClimbable(MapGridGetMetatileBehaviorAt(x, y))")):
        path = tree / "src" / (source + ".c")
        replace_once(path, '#include "global.h"', '#include "global.h"\n#ifdef HORIZON_M5_WORLD\n'
                     '#include "horizon_gba_m5.h"\n#endif')
        replace_once(path, anchor, anchor + "\n#ifdef HORIZON_M5_WORLD\n     && HorizonM5_CanStartClimb()\n#endif\n    ")
    return dict(runs=routes, omitted=OMITTED)
