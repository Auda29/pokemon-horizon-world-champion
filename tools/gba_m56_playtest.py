#!/usr/bin/env python3
"""Milestone M5.6 cross-region end-to-end playtest and pre-release sign-off sweep."""

import argparse
from collections import deque
from hashlib import sha256
import json
from pathlib import Path
import random
import shutil
import struct
import tempfile
import zlib

JOHTO, KANTO, HOENN, SINNOH = range(4)
REGION_NAMES = ("Johto", "Kanto", "Hoenn", "Sinnoh")

BLIND_SEED = 20260560
STEPS_PER_MAP = 25
CARDINAL_STEPS = ((0, -1, "U"), (0, 1, "D"), (-1, 0, "L"), (1, 0, "R"))
STRATIFIED_QUOTAS = {
    "johto": 10,
    "sinnoh": 10,
    "kanto": 10,
    "hoenn": 8,
    "stadium": 2,
}

# All 11 D022 unified field actions matching engine/gba/horizon_gba_field_actions.c:
# (name, horizon_action_bit, field_move_enum, {region: required_badge_index})
FIELD_ACTIONS = (
    ("Cut", 0, 0, {JOHTO: 1, KANTO: 1, HOENN: 0, SINNOH: 1}),
    ("Fly", 1, 5, {JOHTO: 4, KANTO: 2, HOENN: 5, SINNOH: 3}),
    ("Surf", 2, 4, {JOHTO: 3, KANTO: 4, HOENN: 4, SINNOH: 4}),
    ("Strength", 3, 3, {JOHTO: 2, KANTO: 3, HOENN: 3, SINNOH: 5}),
    ("Flash", 4, 1, {HOENN: 1}),
    ("Rock Smash", 5, 2, {JOHTO: 0, KANTO: 0, HOENN: 2, SINNOH: 0}),
    ("Waterfall", 6, 7, {JOHTO: 7, KANTO: 6, HOENN: 7, SINNOH: 7}),
    ("Dive", 7, 6, {HOENN: 6}),
    ("Whirlpool", 8, 16, {JOHTO: 6, KANTO: 5}),
    ("Rock Climb", 9, 14, {KANTO: 7, SINNOH: 6}),
    ("Defog", 10, 15, {SINNOH: 2}),
)

# Representative map per region for live D022 checkfieldmove matrix verification.
FIELD_ACTION_TEST_MAPS = {
    JOHTO: "MAP_JOHTO_NEW_BARK_TOWN",
    KANTO: "MAP_VERMILION_CITY",
    HOENN: "MAP_SLATEPORT_CITY",
    SINNOH: "MAP_SINNOH_JUBILIFE_CITY",
}

# Standard Gen I-IV HM move IDs (must remain absent from party during D022 checks).
HM_MOVE_IDS = frozenset({
    15,   # CUT
    19,   # FLY
    57,   # SURF
    70,   # STRENGTH
    148,  # FLASH
    249,  # ROCK_SMASH
    127,  # WATERFALL
    291,  # DIVE
    250,  # WHIRLPOOL
    431,  # ROCK_CLIMB
    432,  # DEFOG
})

# Iconic cities/landmarks for Music & Region-Aware Map Popup verification across all 4 regions + Stadium.
MUSIC_POPUP_TARGETS = (
    ("MAP_JOHTO_NEW_BARK_TOWN", "Johto", "New Bark Town"),
    ("MAP_JOHTO_GOLDENROD_CITY", "Johto", "Goldenrod City"),
    ("MAP_PALLET_TOWN", "Kanto", "Pallet Town"),
    ("MAP_VERMILION_CITY", "Kanto", "Vermilion City"),
    ("MAP_LITTLEROOT_TOWN", "Hoenn", "Littleroot Town"),
    ("MAP_SLATEPORT_CITY", "Hoenn", "Slateport City"),
    ("MAP_SINNOH_TWINLEAF_TOWN", "Sinnoh", "Twinleaf Town"),
    ("MAP_SINNOH_JUBILIFE_CITY", "Sinnoh", "Jubilife City"),
    ("MAP_SINNOH_SNOWPOINT_CITY", "Sinnoh", "Snowpoint City"),
    ("MAP_HORIZON_WORLD_STADIUM_PLAZA", "World Stadium", "World Stadium Plaza"),
)

# 16-scene 4x4 Pre-Release Showcase: 4 iconic live frames per region (Sinnoh row includes Distortion World & World Stadium).
SHOWCASE_SCENES = (
    # Row 1: Johto (Handcrafted GBA HnS)
    ("Johto (HnS) · New Bark Town", "MAP_JOHTO_NEW_BARK_TOWN", None),
    ("Johto (HnS) · Goldenrod City", "MAP_JOHTO_GOLDENROD_CITY", None),
    ("Johto (HnS) · Ecruteak City", "MAP_JOHTO_ECRUTEAK_CITY", None),
    ("Johto (HnS) · Olivine City", "MAP_JOHTO_OLIVINE_CITY", None),
    # Row 2: Kanto (Native GBA FRLG)
    ("Kanto (FRLG) · Pallet Town", "MAP_PALLET_TOWN", None),
    ("Kanto (FRLG) · Vermilion City", "MAP_VERMILION_CITY", None),
    ("Kanto (FRLG) · Saffron City", "MAP_SAFFRON_CITY", None),
    ("Kanto (FRLG) · Celadon City", "MAP_CELADON_CITY", None),
    # Row 3: Hoenn (Native GBA Emerald)
    ("Hoenn (Emerald) · Littleroot Town", "MAP_LITTLEROOT_TOWN", None),
    ("Hoenn (Emerald) · Slateport City", "MAP_SLATEPORT_CITY", None),
    ("Hoenn (Emerald) · Fortree City", "MAP_FORTREE_CITY", None),
    ("Hoenn (Emerald) · Sootopolis City", "MAP_SOOTOPOLIS_CITY", None),
    # Row 4: Sinnoh (Handcrafted GBA Morti) + Distortion World + World Stadium
    ("Sinnoh (Morti) · Jubilife City", "MAP_SINNOH_JUBILIFE_CITY", None),
    ("Sinnoh (Morti) · Valley Windworks", "MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE", (20, 82)),
    ("Sinnoh · Distortion World B7F", "MAP_SINNOH_DISTORTION_WORLD_B7F", (12, 11)),
    ("Horizon World Stadium Plaza", "MAP_HORIZON_WORLD_STADIUM_PLAZA", (14, 20)),
)

# Non-playable / cutscene / test / underwater / link map substrings excluded from blind walk sampling.
EXCLUDED_MAP_TOKENS = (
    "BATTLE_SCENE",
    "BATTLE_COLOSSEUM",
    "BATTLE_TENT_BATTLE_ROOM",
    "BATTLE_TENT_CORRIDOR",
    "BATTLE_PIKE",
    "BATTLE_PYRAMID",
    "BATTLE_PALACE",
    "BATTLE_ARENA",
    "BATTLE_FACTORY",
    "BATTLE_DOME",
    "BATTLE_TOWER",
    "TRADE_CENTER",
    "RECORD_CORNER",
    "UNION_ROOM",
    "SECRET_BASE",
    "UNUSED",
    "PROTOTYPE",
    "INSIDE_OF_TRUCK",
    "HALL_OF_FAME",
    "HALL_OF_CHAMPIONS",
    "UNDERWATER",
    "CONTEST_HALL",
    "RESERVED",
    "ELEVATOR",
    "CABLE_CAR",
    "TRAINER_HILL",
    "LINK_",
    "MYSTERY_",
    "DYNAMIC",
    "UNDEFINED",
    "BIRTH_ISLAND",
    "NAVEL_ROCK",
    "FARAWAY_ISLAND",
    "SOUTHERN_ISLAND",
    "ALTERING_CAVE",
    "DESERT_UNDERPASS",
    "MARINE_CAVE",
    "TERRA_CAVE",
    "SKY_PILLAR_TOP",
    "SS_TIDAL",
    "SSANNE",
    "MAGNET_TRAIN_STATION_PLATFORM",
)

# Metatile behaviors to avoid spawning or stepping onto during blind walk audits.
SURF_BEHAVIORS = frozenset({0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x6C, 0x6D})
HAZARD_BEHAVIORS = SURF_BEHAVIORS | frozenset({
    0x20,  # MB_ICE
    0x21,  # MB_SAND (not hazardous, kept safe below)
    0x26,  # MB_THIN_ICE
    0x27,  # MB_CRACKED_ICE
    0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F,  # jumps / ledges
    0x40, 0x41, 0x42, 0x43, 0x44, 0x45, 0x46, 0x47,  # forced movement / currents / walk slides
    0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F,
    0x50, 0x51, 0x52, 0x53, 0x54, 0x55,  # currents / spin tiles
    0x60, 0x61, 0x62, 0x63, 0x64, 0x65, 0x66, 0x67, 0x68, 0x69, 0x6A, 0x6B,  # warps/doors/stairs
    0x6E, 0x6F, 0x70, 0x71, 0x72, 0x73, 0x74, 0x75,  # escalators / warp pads
}) - {0x21}

BLOCKED_OUT = {
    (1, 0): frozenset({0x30, 0x34, 0x36}),
    (-1, 0): frozenset({0x31, 0x35, 0x37}),
    (0, -1): frozenset({0x32, 0x34, 0x35}),
    (0, 1): frozenset({0x33, 0x36, 0x37}),
}
BLOCKED_IN = {
    (1, 0): frozenset({0x31, 0x35, 0x37}),
    (-1, 0): frozenset({0x30, 0x34, 0x36}),
    (0, -1): frozenset({0x33, 0x36, 0x37}),
    (0, 1): frozenset({0x32, 0x34, 0x35}),
}

SCR_OP_CHECKFIELDMOVE = 0x7C
FLAG_SYS_USE_FLASH = 0x860 + 0x28
FLAG_SYS_USE_STRENGTH = 0x860 + 0x29


def classify_region_map(name, packed_id, kanto_names, sinnoh_names):
    """Classify an ELF MAP_* symbol into one of the 5 M5.6 strata or None if excluded."""
    if not name.startswith("MAP_") or any(tok in name for tok in EXCLUDED_MAP_TOKENS):
        return None
    group = packed_id >> 8
    if group == 0x53:
        return "stadium" if name in (
            "MAP_HORIZON_WORLD_STADIUM_PLAZA",
            "MAP_HORIZON_WORLD_STADIUM_LOBBY",
        ) else None
    if group in (0x4B, 0x4E):
        return "johto"
    if name in sinnoh_names or group in (0x4D, 0x50, 0x51, 0x52):
        return "sinnoh"
    if name in kanto_names or group in (0x4C, 0x4F):
        return "kanto"
    if group <= 0x21 and group not in (0x19, 0x1A, 0x1B):
        return "hoenn"
    return None


def select_stratified_maps(pools, quotas=STRATIFIED_QUOTAS, seed=BLIND_SEED, require_distortion=True):
    """Deterministically sample distinct maps across all 5 strata using a fixed RNG seed."""
    rng = random.Random(seed)
    selected = []
    seen = set()
    for stratum, count in quotas.items():
        pool = sorted(set(pools.get(stratum, ())))
        if len(pool) < count:
            raise ValueError(f"Stratum {stratum!r} has only {len(pool)} maps, need {count}")
        if stratum == "sinnoh" and require_distortion:
            dist_pool = [m for m in pool if "DISTORTION_WORLD" in m]
            other_pool = [m for m in pool if "DISTORTION_WORLD" not in m]
            if not dist_pool:
                raise ValueError("Sinnoh pool contains no Distortion World maps")
            picks = [rng.choice(dist_pool)] + rng.sample(other_pool, count - 1)
            rng.shuffle(picks)
        else:
            picks = rng.sample(pool, count)
        for m in picks:
            if m in seen:
                raise ValueError(f"Duplicate map selected across strata: {m}")
            seen.add(m)
            selected.append((stratum, m))
    return selected


def grid_cell_walkable(grid, x, y, *, allow_warps=False):
    """Return True if (x, y) is an open, non-hazard, non-actor tile on a ROM map grid."""
    w, h, cells, pri, sec, limit, objs, warps, coords = grid
    if not (0 <= x < w and 0 <= y < h):
        return False
    if (x, y) in objs or (x, y) in coords:
        return False
    if allow_warps and (x, y) in warps:
        return True
    if not allow_warps and (x, y) in warps:
        return False
    raw = cells[y * w + x]
    if (raw >> 10) & 3:
        return False
    mt = raw & 0x3FF
    beh = pri[mt] if mt < limit else sec[mt - limit]
    return beh not in HAZARD_BEHAVIORS


def grid_step_ok(grid, fx, fy, tx, ty, *, allow_goal_warp=False):
    """Return True if stepping orthogonally from (fx, fy) to (tx, ty) is passable."""
    dx, dy = tx - fx, ty - fy
    if abs(dx) + abs(dy) != 1:
        return False
    if not grid_cell_walkable(grid, tx, ty, allow_warps=allow_goal_warp):
        return False
    w, h, cells, pri, sec, limit, *_ = grid
    e1 = (cells[fy * w + fx] >> 12) & 0xF
    e2 = (cells[ty * w + tx] >> 12) & 0xF
    if e1 not in (0, 15) and e2 not in (0, 15) and e1 != e2:
        return False
    mt1 = cells[fy * w + fx] & 0x3FF
    mt2 = cells[ty * w + tx] & 0x3FF
    b1 = pri[mt1] if mt1 < limit else sec[mt1 - limit]
    b2 = pri[mt2] if mt2 < limit else sec[mt2 - limit]
    return b1 not in BLOCKED_OUT[(dx, dy)] and b2 not in BLOCKED_IN[(dx, dy)]


def find_walkable_spawn(grid, min_component=4):
    """Find a walkable interior spawn tile in the largest connected walkable component."""
    w, h = grid[0], grid[1]
    visited = set()
    best_comp = []
    for y in range(1, max(1, h - 1)):
        for x in range(1, max(1, w - 1)):
            if (x, y) in visited or not grid_cell_walkable(grid, x, y):
                continue
            comp = []
            q = deque([(x, y)])
            visited.add((x, y))
            while q:
                cx, cy = q.popleft()
                comp.append((cx, cy))
                for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                    nx, ny = cx + dx, cy + dy
                    if (nx, ny) not in visited and grid_step_ok(grid, cx, cy, nx, ny):
                        visited.add((nx, ny))
                        q.append((nx, ny))
            if len(comp) > len(best_comp):
                best_comp = comp
    if len(best_comp) < min_component:
        return None
    # Prefer a tile near the geometric centroid of the largest walkable component with >= 2 neighbors.
    avg_x = sum(p[0] for p in best_comp) / len(best_comp)
    avg_y = sum(p[1] for p in best_comp) / len(best_comp)

    def score(pt):
        deg = sum(grid_step_ok(grid, pt[0], pt[1], pt[0] + dx, pt[1] + dy)
                  for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)))
        dist2 = (pt[0] - avg_x) ** 2 + (pt[1] - avg_y) ** 2
        return (-min(deg, 2), dist2, pt[1], pt[0])

    return min(best_comp, key=score)


def bfs_grid_path(grid, start, goal, *, allow_goal_warp=True):
    """Shortest orthogonal walk path ('U','D','L','R') on a linked ROM grid."""
    q = deque([start])
    parent = {start: None}
    while q:
        x, y = q.popleft()
        if (x, y) == goal:
            out = []
            cur = goal
            while parent[cur] is not None:
                prev, ch = parent[cur]
                out.append(ch)
                cur = prev
            return "".join(reversed(out))
        for dx, dy, ch in ((0, -1, "U"), (0, 1, "D"), (-1, 0, "L"), (1, 0, "R")):
            nx, ny = x + dx, y + dy
            if (nx, ny) in parent:
                continue
            is_goal = (nx, ny) == goal
            if grid_step_ok(grid, x, y, nx, ny, allow_goal_warp=allow_goal_warp and is_goal):
                parent[(nx, ny)] = ((x, y), ch)
                q.append((nx, ny))
    return None


def analyze_frame_and_palettes(rgb_bytes, bg_pal_bytes, obj_pal_bytes):
    """Validate captured 240x160 RGB frame and GBA BG/OBJ palette RAM (512 bytes each)."""
    if len(rgb_bytes) != 240 * 160 * 3:
        return False, f"Unexpected RGB frame size {len(rgb_bytes)}"
    if len(bg_pal_bytes) != 512 or len(obj_pal_bytes) != 512:
        return False, f"Unexpected palette sizes bg={len(bg_pal_bytes)} obj={len(obj_pal_bytes)}"
    # Sample a deterministic grid across the 240x160 frame to detect blank/monochrome corruption.
    colors = set()
    lumas = []
    for y in range(4, 156, 4):
        row_base = y * 240 * 3
        for x in range(4, 236, 4):
            off = row_base + x * 3
            r, g, b = rgb_bytes[off], rgb_bytes[off + 1], rgb_bytes[off + 2]
            colors.add((r, g, b))
            lumas.append(r + g + b)
    if len(colors) < 4:
        return False, f"Frame is blank or monochrome ({len(colors)} distinct colors)"
    if max(lumas) - min(lumas) < 24:
        return False, f"Frame has near-zero contrast (luma span {max(lumas) - min(lumas)})"
    bg_nonzero = sum(1 for v, in struct.iter_unpack("<H", bg_pal_bytes) if v != 0)
    obj_nonzero = sum(1 for v, in struct.iter_unpack("<H", obj_pal_bytes) if v != 0)
    if bg_nonzero < 4:
        return False, f"BG palette RAM almost empty ({bg_nonzero} non-zero entries)"
    if obj_nonzero < 4:
        return False, f"OBJ palette RAM almost empty ({obj_nonzero} non-zero entries)"
    return True, f"ok (colors={len(colors)}, bg_pal={bg_nonzero}, obj_pal={obj_nonzero})"


def decode_gba_string(raw):
    """Decode a basic GBA-encoded text string for human-readable verification diagnostics."""
    table = {0x00: " ", 0xAE: "-", 0xAD: ".", 0xB4: "'", 0xB8: ","}
    for i in range(26):
        table[0xBB + i] = chr(ord("A") + i)
        table[0xD5 + i] = chr(ord("a") + i)
    for i in range(10):
        table[0xA1 + i] = chr(ord("0") + i)
    chars = []
    for b in raw:
        if b == 0xFF:
            break
        chars.append(table.get(b, "?"))
    return "".join(chars).strip()


def expected_field_action_allowed(action_name, acquired_mask, region, region_badges):
    """Pure reference oracle matching HorizonField_CanUseActionInMap for non-border maps."""
    for name, bit, _, reqs in FIELD_ACTIONS:
        if name == action_name:
            if not (acquired_mask & (1 << bit)):
                return False
            if region == JOHTO and name == "Rock Climb":
                return bool(region_badges[KANTO] & (1 << 7))
            req = reqs.get(region)
            return req is not None and bool(region_badges[region] & (1 << req))
    raise KeyError(action_name)


def _elf_symbols(elf_bytes):
    """Yield names, values, sizes and section indices from the ELF32 symbol table."""
    e_shoff, = struct.unpack_from("<I", elf_bytes, 32)
    e_shentsize, e_shnum = struct.unpack_from("<HH", elf_bytes, 46)
    shdrs = [struct.unpack_from("<10I", elf_bytes, e_shoff + i * e_shentsize) for i in range(e_shnum)]
    for _, sh_type, _, _, sh_off, sh_size, sh_link, _, _, sh_entsize in shdrs:
        if sh_type == 2:
            str_off = shdrs[sh_link][4]
            for off in range(sh_off, sh_off + sh_size, sh_entsize):
                st_name, st_val, st_size, _, _, st_shndx = struct.unpack_from("<IIIBBH", elf_bytes, off)
                end = elf_bytes.index(b"\0", str_off + st_name)
                yield elf_bytes[str_off + st_name:end].decode("ascii"), st_val, st_size, st_shndx


def _is_map_symbol(name):
    return name.startswith("MAP_") and not name.startswith(("MAP_TYPE_", "MAP_BATTLE_SCENE_"))


def parse_all_elf_map_symbols(elf_bytes):
    """Extract packed map IDs, excluding the unrelated map type and battle scene enums."""
    return {name: value for name, value, _, section in _elf_symbols(elf_bytes)
            if section == 0xFFF1 and _is_map_symbol(name)}


def load_rom_grid(rom_bytes, g_map_groups_addr, packed_id):
    """Decode a linked map's collision, behaviors, actors, warps, and coord events from ROM."""
    def r32(addr):
        return struct.unpack_from("<I", rom_bytes, addr - 0x08000000)[0]

    group, num = divmod(packed_id, 256)
    hdr = r32(r32(g_map_groups_addr + group * 4) + num * 4)
    layout = r32(hdr)
    w, h, _, map_ptr, pri_ts, sec_ts = struct.unpack_from("<IIIIII", rom_bytes, layout - 0x08000000)
    is_frlg = bool(rom_bytes[layout - 0x08000000 + 24])
    cells = struct.unpack_from(f"<{w * h}H", rom_bytes, map_ptr - 0x08000000)
    pri_attr_ptr = r32(pri_ts + 16)
    sec_attr_ptr = r32(sec_ts + 16)
    limit = 640 if is_frlg else 512
    stride = 4 if is_frlg else 2
    fmt = "<I" if is_frlg else "<H"
    pri_behs = tuple(
        struct.unpack_from(fmt, rom_bytes, pri_attr_ptr - 0x08000000 + i * stride)[0] & 0xFF
        for i in range(limit)
    )
    sec_behs = tuple(
        struct.unpack_from(fmt, rom_bytes, sec_attr_ptr - 0x08000000 + i * stride)[0] & 0xFF
        for i in range(1024 - limit)
    )
    ev = r32(hdr + 4)
    obj_count, warp_count, coord_count = struct.unpack_from("<BBB", rom_bytes, ev - 0x08000000)
    obj_ptr, warp_ptr, coord_ptr = struct.unpack_from("<III", rom_bytes, ev - 0x08000000 + 4)
    objs = set()
    for i in range(obj_count):
        ox, oy = struct.unpack_from("<hh", rom_bytes, obj_ptr - 0x08000000 + i * 24 + 4)
        objs.add((ox, oy))
    warps = set()
    for i in range(warp_count):
        wx, wy = struct.unpack_from("<hh", rom_bytes, warp_ptr - 0x08000000 + i * 8)
        warps.add((wx, wy))
    coords = set()
    for i in range(coord_count):
        cx, cy = struct.unpack_from("<hh", rom_bytes, coord_ptr - 0x08000000 + i * 16)
        coords.add((cx, cy))
    return (w, h, cells, pri_behs, sec_behs, limit, frozenset(objs), frozenset(warps), frozenset(coords))


def read_rom_map_header_meta(rom_bytes, g_map_groups_addr, packed_id):
    """Read music, regionMapSectionId, mapType, weather, and showMapName from a ROM MapHeader."""
    def r32(addr):
        return struct.unpack_from("<I", rom_bytes, addr - 0x08000000)[0]

    group, num = divmod(packed_id, 256)
    hdr = r32(r32(g_map_groups_addr + group * 4) + num * 4)
    music, layout_id, mapsec, night_music, weather, map_type, floor, flags = struct.unpack_from(
        "<HHHHBBbB", rom_bytes, hdr - 0x08000000 + 0x10
    )
    return {
        "header_addr": hdr,
        "music": music,
        "layout_id": layout_id,
        "mapsec": mapsec,
        "night_music": night_music,
        "weather": weather,
        "map_type": map_type,
        "floor": floor,
        "show_map_name": bool(flags & 8),
        "cave": bool(flags & 32),
    }


def _patch_hzsv(game, mutator):
    """Mutate HZSV v3 in SaveBlock1 and recompute its IEEE CRC32."""
    from gba_save_restart_test import HZSV_OFFSET

    block, _ = game.blocks()
    record = bytearray(game.record())
    mutator(record)
    struct.pack_into("<I", record, 8, zlib.crc32(record[:8] + record[12:]))
    game.write(block + HZSV_OFFSET, bytes(record))


def _set_hzsv_field_actions(game, mask):
    """Write the 16-bit D022 global field action acquisition mask directly into HZSV v3."""
    _patch_hzsv(game, lambda rec: struct.pack_into("<H", rec, 404, mask))


def _set_hzsv_badges(game, masks):
    """Write all four regional 8-bit badge masks into HZSV v3."""
    from gba_m3_verify import region_offset

    def _apply(rec):
        for r in range(4):
            rec[region_offset(r)] = masks[r]

    _patch_hzsv(game, _apply)


def _set_hzsv_qualifications(game, mask):
    _patch_hzsv(game, lambda rec: rec.__setitem__(13, mask))


def _set_hzsv_story_flag(game, region, bit, value=True):
    from gba_m3_verify import region_offset

    def _apply(rec):
        idx = region_offset(region) + 4 + bit // 8
        rec[idx] = (rec[idx] | (1 << (bit % 8))) if value else (rec[idx] & ~(1 << (bit % 8)))

    _patch_hzsv(game, _apply)


def _discover_port(game, region):
    from gba_m3_verify import region_offset

    def _apply(rec):
        off = region_offset(region) + 36
        entries = list(struct.unpack_from("<8I", rec, off))
        if game.pier_ids[region] not in entries:
            entries[entries.index(0xFFFFFFFF)] = game.pier_ids[region]
            struct.pack_into("<8I", rec, off, *entries)

    _patch_hzsv(game, _apply)


def _mon_exp(mon_bytes):
    from gba_m2b_verify import unpack_mon

    _, _, data, growth, _, _, _ = unpack_mon(mon_bytes)
    return struct.unpack_from("<I", data, growth + 4)[0] & 0x1FFFFF


def _party_count(game):
    return game.read("gPartiesCount", 8)


def _read_flag(game, flag_id):
    block, _ = game.blocks()
    byte = game.gba.read(block + 0x123C + (flag_id // 8), 1)[0]
    return bool(byte & (1 << (flag_id % 8)))


def _step_dir_key(ch):
    from gba_m3_verify import DOWN, LEFT, RIGHT, UP

    return {"U": UP, "D": DOWN, "L": LEFT, "R": RIGHT}[ch]


def _walk_steps(game, path_str, *, advance=0):
    """Return the number of settled cardinal displacements before a map transition."""
    steps = 0
    for ch in path_str:
        before = game.tile()
        before_map = game.map_id
        for _ in range(45):
            if game.tile() != before or game.map_id != before_map or not game.field_control():
                break
            game.gba.step(keys=_step_dir_key(ch))
        game.gba.step(18)
        game.wait(lambda: game.field_control() and game.field_state()["settled"],
                  f"walk step {ch} from {before}", 12000 if advance else 900, advance)
        if game.map_id != before_map:
            return steps
        x, y = game.tile()
        steps += abs(x - before[0]) + abs(y - before[1]) == 1
    return steps


def _verify_johto_start_e2e(rom, rom_bytes, ids, envoys, train_actors, kanto_flags):
    """Part 4.1a: Johto Start E2E (New Game -> 2F -> 1F -> NewBark -> ElmsLab -> World Map -> Fly/Harbor/Train/Stadium)."""
    from gba_m3_verify import A, B, DOWN, LEFT, RIGHT, UP
    from gba_m4_hoenn_verify import ROM_NAME, require
    from gba_m5_verify import LOBBY, MENU_FLY, MENU_WORLD_MAP, PLAZA, WorldMapGame, add, open_game

    checks = []
    with tempfile.TemporaryDirectory(prefix="m56-johto-start-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, _ = open_game(private, ids, driver=WorldMapGame)
        try:
            game.new_game(JOHTO)
            require(game.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"),
                    f"Johto start spawned on unexpected map {game.map_id:#06x}")
            # Walk physically from 2F spawn -> stairs (9, 2) -> 1F -> door (9, 8) -> NewBarkTown -> Elm's Lab (10, 9).
            g2f = load_rom_grid(rom_bytes, ids["gMapGroups"], ids["MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"])
            p2f = bfs_grid_path(g2f, game.tile(), (9, 2), allow_goal_warp=True)
            require(p2f, f"No BFS path from {game.tile()} to NewBark 2F stairs")
            _walk_steps(game, p2f)
            if game.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F"):
                game.gba.step(22, LEFT)
            game.wait(lambda: game.field_control() and game.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F"),
                      "descend New Bark 2F stairs to 1F", 1200, A)

            g1f = load_rom_grid(rom_bytes, ids["gMapGroups"], ids["MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F"])
            p1f = bfs_grid_path(g1f, game.tile(), (9, 8), allow_goal_warp=True)
            require(p1f, f"No BFS path from {game.tile()} to NewBark 1F exit")
            _walk_steps(game, p1f)
            if game.map_is("MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F"):
                game.gba.step(14, DOWN)
            game.wait(lambda: game.field_control() and game.map_is("MAP_JOHTO_NEW_BARK_TOWN"),
                      "exit New Bark house to town", 1200, A)

            gnbt = load_rom_grid(rom_bytes, ids["gMapGroups"], ids["MAP_JOHTO_NEW_BARK_TOWN"])
            pnbt = bfs_grid_path(gnbt, game.tile(), (10, 9), allow_goal_warp=True)
            require(pnbt, f"No BFS path from {game.tile()} to Elm's Lab door")
            _walk_steps(game, pnbt)
            game.wait(lambda: game.field_control() and game.map_is("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB"),
                      "enter Elm's Lab from New Bark Town", 1200, A)

            glab = load_rom_grid(rom_bytes, ids["gMapGroups"], ids["MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB"])
            plab = bfs_grid_path(glab, game.tile(), (6, 4), allow_goal_warp=False)
            require(plab is not None, f"No BFS path from {game.tile()} to Elm")
            _walk_steps(game, plab)
            game.gba.press(UP, 12)
            game.starter_menu(JOHTO, 1)  # Cyndaquil
            require(game.flag(JOHTO, 227) and _party_count(game) == 1, "Elm did not deliver Johto starter")
            add(checks, "M5.6 Johto start E2E: New Game -> 2F -> 1F -> NewBarkTown -> ElmsLab starter")

            # Minute-1 World Map via START -> WORLD MAP.
            game.warp("MAP_JOHTO_NEW_BARK_TOWN", 10, 10)
            game.open_start_action(MENU_WORLD_MAP)
            game.map_screen()
            game.world_head(JOHTO)
            game.gba.press(B)
            game.wait(game.field_control, "close World Map", 600)
            add(checks, "M5.6 Johto start E2E: START -> World Map opens and closes cleanly")

            # Grant Fly + badges + Travel Pass + 3 qualifications and test Fly, Harbor, Magnet Train, Stadium!
            _set_hzsv_badges(game, (0xFF, 0xFF, 0xFF, 0xFF))
            _set_hzsv_field_actions(game, (1 << 11) - 1)
            _set_hzsv_qualifications(game, 0x7)
            for r in range(4):
                for bit in (224, 225, 227, 228):
                    _set_hzsv_story_flag(game, r, bit, True)
                _discover_port(game, r)
            _set_hzsv_story_flag(game, JOHTO, 248, True)
            _set_hzsv_story_flag(game, KANTO, kanto_flags["POWER"], True)
            _set_hzsv_story_flag(game, KANTO, kanto_flags["TRAIN_PASS"], True)
            # Discover Goldenrod Fly landmark via visiting it, then open Fly map from New Bark!
            game.warp("MAP_JOHTO_GOLDENROD_CITY", 20, 20)
            game.warp("MAP_JOHTO_NEW_BARK_TOWN", 10, 10)
            game.open_start_action(MENU_FLY)
            game.map_screen(False)
            game.gba.press(B)
            game.wait(game.field_control, "close Johto Fly map", 1200, B)
            add(checks, "M5.6 Johto start E2E: Fly map opens cleanly from New Bark Town")

            # Harbor crossing Olivine -> Vermilion
            game.at(game.piers[JOHTO])
            game.sail(JOHTO, KANTO, first=False)
            require(game.map_is(game.piers[KANTO][0]), "Johto start harbor sail to Vermilion failed")
            add(checks, "M5.6 Johto start E2E: Olivine Harbor -> Vermilion Harbor crossing")

            # Two-way Magnet Train (Saffron -> Goldenrod -> Saffron)
            game.campaign_actor(train_actors["TrainFromSaffron"])
            game.gba.press(A)
            game.yes("Magnet Train Saffron -> Goldenrod", advance=True)
            game.wait(lambda: game.field_control() and game.map_is("MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION"),
                      "Magnet Train arrival at Goldenrod", 1800, A)
            game.campaign_actor(train_actors["TrainFromGoldenrod"])
            game.gba.press(A)
            game.yes("Magnet Train Goldenrod -> Saffron", advance=True)
            game.wait(lambda: game.field_control() and game.map_is("MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F"),
                      "Magnet Train return to Saffron", 1800, A)
            add(checks, "M5.6 Johto start E2E: two-way Magnet Train Saffron <-> Goldenrod")

            # Charter to Horizon World Stadium Plaza -> walk into Lobby
            game.board(envoys[0])  # Olivine Harbor Envoy
            game.enter_lobby()
            require(game.map_is(LOBBY), "Failed to enter World Stadium Lobby from Plaza")
            add(checks, "M5.6 Johto start E2E: Olivine Envoy -> World Stadium Plaza -> Lobby")
        finally:
            game.gba.close()
    return checks


def _walk_to_target(game, rom_bytes, g_map_groups, map_id, goal, *, allow_goal_warp=True):
    """Walk step-by-step via BFS, re-planning around wandering NPCs."""
    for _ in range(8):
        if game.tile() == goal:
            return
        grid = load_rom_grid(rom_bytes, g_map_groups, map_id)
        # Merge live wandering NPC positions into grid.objs (except goal).
        live_objs = set(grid[6])
        objs_raw = game.gba.read(game.symbols["gObjectEvents"], 16 * 36)
        for oi in range(16):
            o = objs_raw[oi * 36 : (oi + 1) * 36]
            if (o[0] & 1) and o[8] != 0xFF:
                ox, oy = struct.unpack_from("<hh", o, 0x10)
                live_objs.add((ox - 7, oy - 7))
        live_objs.discard(goal)
        live_objs.discard(game.tile())
        grid = (*grid[:6], frozenset(live_objs), grid[7], grid[8])
        path = bfs_grid_path(grid, game.tile(), goal, allow_goal_warp=allow_goal_warp)
        if not path:
            game.gba.step(40)
            continue
        start_map = game.map_id
        for ch in path:
            before = game.tile()
            key = _step_dir_key(ch)
            for _ in range(40):
                if game.tile() != before or game.map_id != start_map:
                    break
                game.gba.step(keys=key)
            game.gba.step(14)
            game.wait(game.field_control, f"walk {ch} from {before}", 900)
            if game.map_id != start_map:
                return
            if game.tile() == before:
                # Blocked by a wandering NPC; break and re-plan.
                break
    return


def _verify_kanto_start_e2e(rom, rom_bytes, ids, envoys, train_actors, kanto_flags):
    """Part 4.1b: Kanto Start E2E (New Game -> 2F -> 1F -> Pallet -> OaksLab -> 2-way Train -> 4 Harbors -> Stadium)."""
    from gba_m3_verify import A, DOWN, LEFT, UP
    from gba_m4_hoenn_verify import ROM_NAME, require
    from gba_m5_verify import LOBBY, PLAZA, add, open_game

    checks = []
    with tempfile.TemporaryDirectory(prefix="m56-kanto-start-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, _ = open_game(private, ids)
        try:
            game.new_game(KANTO)
            require(game.map_is("MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F"),
                    f"Kanto start spawned on unexpected map {game.map_id:#06x}")
            game.walk_opening("DRRRUU")
            lower = "MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F"
            if not game.map_is(lower):
                require(game.tile() == (10, 2), "Missed Pallet bedroom stair")
                game.gba.step(22, LEFT)
            game.wait(lambda: game.field_control() and game.map_is(lower), "Pallet 2F stairs to 1F", 900)
            grid = load_rom_grid(rom_bytes, ids["gMapGroups"], ids[lower])
            path = bfs_grid_path(grid, game.tile(), (4, 8), allow_goal_warp=True)
            require(path is not None, f"No path from {game.tile()} to the Pallet doormat")
            _walk_steps(game, path)
            if game.map_is(lower):
                game.gba.press(DOWN)
            game.wait(lambda: game.field_control() and game.map_is("MAP_PALLET_TOWN"),
                      "exit the native Pallet house", 900)
            # Walk across Pallet Town to Oak's Lab door (16, 13), avoiding wandering NPCs!
            _walk_to_target(game, rom_bytes, ids["gMapGroups"], ids["MAP_PALLET_TOWN"], (16, 13), allow_goal_warp=True)
            game.wait(lambda: game.field_control() and game.map_is("MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB"),
                      "enter Oak's Lab from Pallet Town", 1200, A)
            _walk_to_target(game, rom_bytes, ids["gMapGroups"], ids["MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB"], (6, 4), allow_goal_warp=False)
            game.gba.press(UP, 12)
            game.starter_menu(KANTO, 0)  # Bulbasaur
            require(game.flag(KANTO, 227) and _party_count(game) == 1, "Oak did not deliver Kanto starter")
            add(checks, "M5.6 Kanto start E2E: New Game -> 2F -> 1F -> PalletTown -> OaksLab starter")

            # Enable Travel Pass, Magnet Train, all 4 Harbors, and 3/3 Qualifications.
            _set_hzsv_badges(game, (0xFF, 0xFF, 0xFF, 0xFF))
            _set_hzsv_field_actions(game, (1 << 11) - 1)
            _set_hzsv_qualifications(game, 0x7)
            for r in range(4):
                for bit in (224, 225, 227, 228):
                    _set_hzsv_story_flag(game, r, bit, True)
                _discover_port(game, r)
            _set_hzsv_story_flag(game, KANTO, 248, True)
            _set_hzsv_story_flag(game, KANTO, kanto_flags["POWER"], True)
            _set_hzsv_story_flag(game, KANTO, kanto_flags["TRAIN_PASS"], True)

            # Two-way Magnet Train: Saffron <-> Goldenrod
            game.campaign_actor(train_actors["TrainFromSaffron"])
            game.gba.press(A)
            game.yes("Kanto start Saffron -> Goldenrod Magnet Train", advance=True)
            game.wait(lambda: game.field_control() and game.map_is("MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION"),
                      "Kanto start Magnet Train to Goldenrod", 1800, A)
            game.campaign_actor(train_actors["TrainFromGoldenrod"])
            game.gba.press(A)
            game.yes("Kanto start Goldenrod -> Saffron Magnet Train", advance=True)
            game.wait(lambda: game.field_control() and game.map_is("MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F"),
                      "Kanto start Magnet Train back to Saffron", 1800, A)
            add(checks, "M5.6 Kanto start E2E: two-way Magnet Train Saffron <-> Goldenrod")

            # All 4 regional harbors loop: Vermilion -> Olivine -> Slateport -> Canalave -> Vermilion
            harbor_loop = ((KANTO, JOHTO), (JOHTO, HOENN), (HOENN, SINNOH), (SINNOH, KANTO))
            for src, dst in harbor_loop:
                game.at(game.piers[src])
                game.sail(src, dst, first=False)
                require(game.map_is(game.piers[dst][0]),
                        f"Harbor leg {REGION_NAMES[src]} -> {REGION_NAMES[dst]} landed on {game.map_id:#06x}")
            add(checks, "M5.6 Kanto start E2E: all 4 regional harbors loop (Vermilion->Olivine->Slateport->Canalave->Vermilion)")

            # Charter from Vermilion Envoy to Horizon World Stadium Plaza -> Lobby!
            game.board(envoys[1])
            require(game.map_is(PLAZA) and game.tile() == (14, 24), f"Expected Plaza pier (14, 24), got {game.tile()}")
            game.enter_lobby()
            require(game.map_is(LOBBY), "Kanto start did not reach World Stadium Lobby")
            add(checks, "M5.6 Kanto start E2E: Vermilion Envoy -> World Stadium Plaza -> Lobby")
        finally:
            game.gba.close()
    return checks


def _verify_heal_locations(rom, rom_bytes, elf_bytes, ids, world):
    """Audit the linked heal/Fly table and run each applicable landing in the field engine."""
    from gba_m2a_verify import SETVAR, WAITSTATE, WARP
    from gba_m4_hoenn_verify import ROM_NAME, require
    from gba_m5_verify import add, open_game

    labels = {}
    maps = {}
    for name, value, size, section in _elf_symbols(elf_bytes):
        if name.split(".", 1)[0] == "sHealLocations":
            address, table_size = value, size
        if section == 0xFFF1:
            if name.startswith("HEAL_LOCATION_"):
                labels[value] = name
            elif _is_map_symbol(name):
                maps[value] = name
    # The FRLG heal IDs remain ABI-stable. These slots have no linked map header.
    excluded = {
        32: ("HEAL_LOCATION_INDIGO_PLATEAU", 0x2509),
        36: ("HEAL_LOCATION_ONE_ISLAND", 0x250C),
        37: ("HEAL_LOCATION_TWO_ISLAND", 0x250D),
        38: ("HEAL_LOCATION_THREE_ISLAND", 0x250E),
        39: ("HEAL_LOCATION_FOUR_ISLAND", 0x250F),
        40: ("HEAL_LOCATION_FIVE_ISLAND", 0x2510),
        41: ("HEAL_LOCATION_SEVEN_ISLAND", 0x2511),
        42: ("HEAL_LOCATION_SIX_ISLAND", 0x2512),
    }
    entry = struct.Struct("<BBHH2x")
    expected_suffix = []
    if "johto_m92" in world or "johto_m92_expansion" in world:
        expected_suffix.append(("HEAL_LOCATION_HORIZON_M92_MT_SILVER", "MAP_JOHTO_MT_SILVER_POKEMON_CENTER"))
    if "sinnoh_m94b" in world:
        expected_suffix.extend(("HEAL_LOCATION_SINNOH_" + area, f"MAP_SINNOH_{area}_POKEMON_CENTER_1F")
                               for area in ("FIGHT_AREA", "SURVIVAL_AREA", "RESORT_AREA"))
    expected_rows = 123 + len(expected_suffix)
    require(table_size == expected_rows * entry.size, f"Unexpected linked sHealLocations size {table_size}")
    offset = address - 0x08000000
    rows = list(entry.iter_unpack(rom_bytes[offset:offset + table_size]))
    for index, (heal_id, map_name) in enumerate(expected_suffix, 124):
        group, number, x, y = rows[index - 1]
        require((labels[index], maps[group * 256 + number], x, y) == (heal_id, map_name, 7, 4),
                f"Heal location {index} does not match the M9 append-only landing")
    checks, exclusions = [], []

    with tempfile.TemporaryDirectory(prefix="m56-heal-locations-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        # Keep the framebuffer callback alive while its backing buffer is in use by mGBA.
        game, _shot = open_game(private, ids | {name: pid for pid, name in maps.items()})
        try:
            game.new_game(JOHTO)
            _set_hzsv_badges(game, (0xFF,) * 4)
            _set_hzsv_qualifications(game, 0x7)
            for index, (group, number, x, y) in enumerate(rows, 1):
                pid = (group << 8) | number
                name = maps.get(pid)
                heal_id = labels[index]
                row = dict(index=index, id=heal_id, map=name, packed_id=pid, tile=[x, y])
                header = game.read("gMapGroups", offset=group * 4)
                header = game.gba.read32(game.gba.core, header + number * 4) if header else 0
                if index in excluded:
                    require((heal_id, pid) == excluded[index] and header == 0,
                            f"Expected unlinked legacy FRLG slot at heal location {index}, got {row}")
                    exclusions.append(row | dict(reason="Legacy FRLG map slot has no linked map header"))
                    continue
                require(name is not None and 0x08000000 <= header < 0x0A000000,
                        f"Heal location {index} has no linked map: {row}")
                grid = load_rom_grid(rom_bytes, ids["gMapGroups"], pid)
                width, height, cells, *_ = grid
                require(x < width and y < height and not (cells[y * width + x] & 0xC00),
                        f"Heal location {index} has an invalid ROM landing: {row}")
                # Wait for the requested map as well as native field control.
                # Consecutive same-section warps can briefly unlock the previous map.
                game.start_fixture(struct.pack("<BHHBBBBhhB", SETVAR, 0x4021, 250,
                                               WARP, group, number, 0xFF, x, y, WAITSTATE))
                game.wait(lambda: game.map_id == pid and game.field_control() and game.field_state()["settled"]
                          and not game.read("gPaletteFade", 8, 15) & 0x80,
                          f"heal location {index} {heal_id} landing on {name}", 900)
                # On-entry scripts may acquire the lock on the frame after
                # field control first returns. Let that frame run before the next warp.
                game.gba.step(30)
                game.wait(lambda: game.field_control() and game.field_state()["settled"],
                          f"heal location {index} completes its entry scripts", 900)
                live = game.field_state()
                require(live["map_id"] == pid and live["position"] == live["object_position"] == (x, y)
                        and not (game.map_entry((x, y)) & 0xC00),
                        f"Heal location {index} invalid live landing: {live}, expected {row}")
                add(checks, f"M5.6 heal/Fly landing {index}: {heal_id}", **row,
                    rom_collision=0, live_collision=0, arrival=live)
        finally:
            game.gba.close()

    expected_landings = expected_rows - len(excluded)
    require(len(checks) == expected_landings and len(exclusions) == len(excluded),
            f"Expected {expected_landings} applicable and eight excluded heal locations, "
            f"got {len(checks)} and {len(exclusions)}")
    return checks, dict(table_rows=len(rows), live_landings=len(checks), exclusions=exclusions)


def _verify_whirlpool(game):
    from gba_m3_verify import A, UP
    from gba_m5_verify import OBJECT_TEMPLATES_OFFSET, OBJECT_TEMPLATE_SIZE, require

    lake, shore, arrival, obstacle = "MAP_JOHTO_LAKE_OF_RAGE", (32, 35), (32, 34), (32, 33)
    game.repel_warp(lake, *shore)
    game.face_for_step(UP)
    game.gba.press(A)
    game.yes("Surf towards Whirlpool fixture", advance=True)
    game.settle("Surf to Whirlpool fixture")
    require(game.tile() == arrival and game.field_state()["mode"] == 8, "Surf did not reach the Whirlpool approach")
    require(game.attribute(obstacle) & 0xFF == 0x15, "Whirlpool fixture needs native ocean water")

    # The imported Lake has no placed Whirlpool. Reuse an existing object slot
    # in save RAM with the linked Whirlpool script, then let the engine spawn it.
    local_id = 2
    if game.object_tile(local_id) is not None:
        game.run_fixture(struct.pack("<BH", game.symbols["SCR_OP_REMOVEOBJECT"], local_id))
    base = game.blocks()[0] + OBJECT_TEMPLATES_OFFSET + (local_id - 1) * OBJECT_TEMPLATE_SIZE
    template = bytearray(game.gba.read(base, OBJECT_TEMPLATE_SIZE))
    require(template[0] == local_id, "Lake of Rage object fixture was relocated")
    struct.pack_into("<hhBBB", template, 4, *obstacle, 1, 0, 0)  # elevation 1, stationary, no movement range
    struct.pack_into("<IH", template, 16, game.symbols["EventScript_Whirlpool"], 0)
    game.write(base, template)
    game.run_fixture(struct.pack("<BH", game.symbols["SCR_OP_ADDOBJECT"], local_id))
    require(game.object_tile(local_id) == obstacle and _walk_steps(game, "U") == 0 and game.tile() == arrival,
            "The Whirlpool interaction tile did not block surfing")
    game.gba.press(A)
    game.yes("clear Whirlpool", advance=True)
    game.settle("Whirlpool clearance")
    require(game.object_tile(local_id) is None and _walk_steps(game, "U") == 1 and game.tile() == obstacle
            and game.map_is(lake) and game.field_state()["mode"] == 8, "Surf could not cross the cleared Whirlpool")
    return dict(map=lake, before=arrival, after=obstacle, fixture="RAM object using linked Whirlpool script")


def prepare_sinnoh_cliff(game, rom_bytes, ids, *, redraw=False):
    from gba_m3_verify import UP

    route = "MAP_SINNOH_ROUTE_216"
    grid = load_rom_grid(rom_bytes, ids["gMapGroups"], ids[route])
    if (grid[3] + grid[4])[grid[2][23*grid[0]+35] & 1023] == 0xEF:
        bottom, top = (35, 24), (35, 16)
        game.repel_warp(route, *bottom)
        game.face_for_step(UP)
        return route, bottom, top, "linked Route 216 cliff"

    # Earlier M5 builds had only the unplaced behavior in the harbor tileset.
    harbor = "MAP_SINNOH_CANALAVE_HARBOR"
    bottom, top = (12, 8), (12, 5)
    game.repel_warp(harbor, *bottom)
    game.face_for_step(UP)
    grid = load_rom_grid(rom_bytes, ids["gMapGroups"], ids[harbor])
    climb_tile = (grid[3] + grid[4]).index(0xEF)
    for y in range(top[1] + 1, bottom[1]):
        game.write(game.map_grid_address(bottom[0], y), struct.pack("<H", 0x3400 | climb_tile))
    if redraw:
        game.run_fixture(struct.pack("<BH", ids["SCR_OP_SPECIAL"], ids["SPECIAL_DrawWholeMapView"]))
    return harbor, bottom, top, "RAM slope using linked Rock Climb metatiles"


def _verify_rock_climb(game, rom_bytes, ids):
    from gba_m3_verify import A
    from gba_m4_hoenn_verify import require

    room, bottom, top, fixture = prepare_sinnoh_cliff(game, rom_bytes, ids)
    require(_walk_steps(game, "U") == 0 and game.tile() == bottom, "Cliff could be walked without Rock Climb")
    game.gba.press(A)
    game.yes("Sinnoh Rock Climb", advance=True)
    game.wait(lambda: game.field_control() and game.field_state()["settled"] and game.tile() == top,
              "Sinnoh Rock Climb landing", 2400, A)
    require(game.map_is(room) and not game.map_entry(top) & 0xC00, "Rock Climb landed outside the field path")
    return dict(map=room, before=bottom, after=top, fixture=fixture)


def _verify_all_11_field_actions(rom, rom_bytes, ids, regional):
    """Part 4.2: Live D022 check across all 11 unified field actions with zero HM moves in party."""
    from gba_m2b_verify import unpack_mon
    from gba_m3_verify import A, B, DOWN, RIGHT, UP
    from gba_m4_hoenn_verify import ROM_NAME, require
    from gba_m5_verify import MENU_FLY, WorldMapGame, add, open_game

    checks = []
    with tempfile.TemporaryDirectory(prefix="m56-d022-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, _ = open_game(private, ids, WorldMapGame)
        try:
            game.new_game(JOHTO)
            game.at(("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 6, 4, UP))
            game.starter_menu(JOHTO, 1)
            # Strip any potential HM moves from party lead: Tackle (33) & Growl (45) only!
            game.set_fixture_moves((33, 45, 0, 0), slot=0)
            lead_moves = set(unpack_mon(game.party(0))[-1])
            require(lead_moves.isdisjoint(HM_MOVE_IDS), f"Party still has HM move: {lead_moves & HM_MOVE_IDS}")

            # 1) Exhaustive live checkfieldmove matrix for all 11 actions across their authorized regions.
            for action_name, bit, field_move_id, reqs in FIELD_ACTIONS:
                # Test every region where this action is defined.
                for region, req_badge in reqs.items():
                    game.warp(FIELD_ACTION_TEST_MAPS[region], 10, 10)
                    cmd = struct.pack("<BBB", SCR_OP_CHECKFIELDMOVE, field_move_id, 1)

                    # Case A: Unacquired, all badges set -> must be DENIED (VAR_RESULT == 6).
                    _set_hzsv_field_actions(game, 0)
                    _set_hzsv_badges(game, (0xFF, 0xFF, 0xFF, 0xFF))
                    game.run_fixture(cmd)
                    res_unacq = game.read("gSpecialVar_Result", 16)
                    require(res_unacq == 6, f"D022 {action_name} in {REGION_NAMES[region]} allowed without acquisition ({res_unacq})")

                    # Case B: Acquired, OTHER regions' badges set, local badge cleared -> must be DENIED (6).
                    _set_hzsv_field_actions(game, 1 << bit)
                    wrong_badges = [0xFF, 0xFF, 0xFF, 0xFF]
                    wrong_badges[region] = 0xFF ^ (1 << req_badge)
                    _set_hzsv_badges(game, wrong_badges)
                    game.run_fixture(cmd)
                    res_wrong = game.read("gSpecialVar_Result", 16)
                    require(res_wrong == 6, f"D022 {action_name} in {REGION_NAMES[region]} allowed without local badge ({res_wrong})")

                    # Case C: Acquired + local badge set (still 0 HM moves in party) -> must be ALLOWED (0)!
                    right_badges = [0, 0, 0, 0]
                    right_badges[region] = 1 << req_badge
                    _set_hzsv_badges(game, right_badges)
                    game.run_fixture(cmd)
                    res_ok = game.read("gSpecialVar_Result", 16)
                    require(res_ok == 0, f"D022 {action_name} in {REGION_NAMES[region]} failed with local badge ({res_ok})")

                add(checks, f"M5.6 D022 field action matrix: {action_name} (team-slot-free, 0 HM moves)")

            game.warp("MAP_JOHTO_NEW_BARK_TOWN", 10, 10)
            _set_hzsv_field_actions(game, 1 << 9)
            rock_climb = struct.pack("<BBB", SCR_OP_CHECKFIELDMOVE, 14, 1)
            for earth_badge, expected in ((0, 6), (0x80, 0)):
                _set_hzsv_badges(game, (0x7F, earth_badge, 0, 0))
                game.run_fixture(rock_climb)
                require(game.read("gSpecialVar_Result", 16) == expected,
                        f"Johto Rock Climb authorization disagreed with Earth Badge={earth_badge:#04x}")
            add(checks, "M5.6 D022 Johto Rock Climb requires Kanto Earth Badge with Johto badge 8 absent",
                denied_badges=[0x7F, 0, 0, 0], allowed_badges=[0x7F, 0x80, 0, 0])

            # 2) Live physical overworld triggers with ZERO HM moves in party!
            _set_hzsv_field_actions(game, (1 << 11) - 1)
            _set_hzsv_badges(game, (0xFF, 0xFF, 0xFF, 0xFF))

            # Cut: Vermilion City tree at (18, 23) approached from (18, 22) facing DOWN.
            game.at(("MAP_VERMILION_CITY", 18, 22, DOWN))
            game.gba.press(A)
            game.yes("live Cut tree", advance=True)
            game.settle("live Cut tree finish", 1200)
            _walk_steps(game, "D")
            require(game.tile() == (18, 23), f"Live Cut did not clear Vermilion tree; landed at {game.tile()}")
            add(checks, "M5.6 D022 live trigger: Cut tree in Vermilion City (0 HM moves)")

            # Select and confirm a visited Johto city in the native Fly UI.
            goldenrod = "MAP_JOHTO_GOLDENROD_CITY"
            game.warp(goldenrod, 20, 20)
            game.warp("MAP_JOHTO_NEW_BARK_TOWN", 10, 10)
            game.open_start_action(MENU_FLY)
            game.map_screen(False)
            game.move_regional_cursor(regional["points"]["GOLDENROD_CITY"])
            require(decode_gba_string(game.regional_name() + b"\xff") == "GOLDENROD CITY",
                    "Fly cursor did not select Goldenrod City")
            game.gba.press(A)
            game.wait(lambda: game.map_is(goldenrod) and game.field_control(), "Goldenrod Fly arrival", 1800)
            require(not (game.map_entry(game.tile()) & 0xC00), "Fly landed on a solid Goldenrod tile")
            add(checks, "M5.6 D022 live trigger: Fly lands in Goldenrod City (0 HM moves)",
                map=goldenrod, after=game.tile())

            # Surf: Lake of Rage shore water edge.
            game.repel_warp("MAP_JOHTO_LAKE_OF_RAGE", 32, 35)
            game.face_for_step(UP)
            game.gba.press(A)
            game.yes("live Surf", advance=True)
            game.settle("live Surf finish", 1200)
            require(game.field_state()["mode"] == 8, f"Live Surf failed: {game.field_state()}")
            add(checks, "M5.6 D022 live trigger: Surf on Lake of Rage (0 HM moves)")

            # Morti places the first rock on the western ledge. Earlier
            # cartridges put the same local ID on the eastern trail.
            route = "MAP_SINNOH_ROUTE_210_NORTH"
            points = load_rom_grid(rom_bytes, ids["gMapGroups"], ids[route])[6]
            rock = (16, 23) if (16, 23) in points else (85, 14)
            game.repel_warp(route, rock[0]-1, rock[1])
            game.face_for_step(DOWN)  # Open floor so A triggers Defog.
            # Weather.currWeather at 0x210 in this engine's GBA struct.
            before_weather = game.read("gWeather", 8, 0x210)
            require(before_weather in (6, 9), f"Route 210 North did not load fog: {before_weather}")
            game.gba.press(A)
            game.wait(lambda: game.field_control() and game.read("gWeather", 8, 0x210) == 0,
                      "Defog clears the live fog weather", 1800, A)
            add(checks, "M5.6 D022 live trigger: Defog clears Sinnoh Route 210 North (0 HM moves)",
                weather_before=before_weather, weather_after=game.read("gWeather", 8, 0x210))

            game.face_for_step(RIGHT)
            game.gba.press(A)
            game.yes("live Rock Smash", advance=True)
            game.settle("live Rock Smash finish", 1500)
            _walk_steps(game, "R")
            require(game.tile() == rock, f"Live Rock Smash did not clear rock; landed at {game.tile()}")
            add(checks, "M5.6 D022 live trigger: Rock Smash on Sinnoh Route 210 North (0 HM moves)")

            # Strength: Fiery Path boulder at (10, 15) approached from (10, 16) facing UP.
            game.repel_warp("MAP_FIERY_PATH", 10, 16)
            game.face_for_step(UP)
            game.gba.press(A)
            game.yes("live Strength", advance=True)
            game.settle("live Strength finish", 1500)
            require(_read_flag(game, FLAG_SYS_USE_STRENGTH), "Live Strength did not set FLAG_SYS_USE_STRENGTH")
            boulder = next(local_id for local_id in range(1, 16) if game.object_tile(local_id) == (10, 15))
            game.walk_boulder_route("U")
            require(game.tile() == (10, 15) and game.object_tile(boulder) == (10, 14),
                    "Strength did not push the Fiery Path boulder one tile")
            add(checks, "M5.6 D022 live trigger: Strength pushes a Fiery Path boulder (0 HM moves)",
                boulder_before=[10, 15], boulder_after=game.object_tile(boulder))

            # Flash: Granite Cave B1F dark cave -> press A on open floor triggers EventScript_UseFlash.
            game.repel_warp("MAP_GRANITE_CAVE_B1F", 10, 15)
            flash_level = game.blocks()[0] + 0x30  # SaveBlock1.flashLevel
            dark_level = game.gba.read(flash_level, 1)[0]
            require(dark_level > 1, f"Granite Cave was already lit: flash level {dark_level}")
            game.gba.press(A)
            game.settle("live Flash", 1500)
            lit_level = game.gba.read(flash_level, 1)[0]
            require(_read_flag(game, FLAG_SYS_USE_FLASH) and lit_level == 1, "Flash did not light Granite Cave")
            add(checks, "M5.6 D022 live trigger: Flash lights Granite Cave B1F (0 HM moves)",
                flash_before=dark_level, flash_after=lit_level)

            # Clear the two native Seafoam boulder flags to load the navigable pool.
            seafoam = "MAP_SEAFOAM_ISLANDS_B3F"
            game.run_fixture(struct.pack("<BHBH", 0x2A, 0x4C7, 0x2A, 0x4C8))
            game.repel_warp(seafoam, 19, 4)
            game.surf_checkpoint()
            game.face_for_step(UP)
            require(game.tile() == (19, 4) and game.field_state()["mode"] == 8,
                    f"Waterfall base was unreachable: {game.field_state()}")
            game.gba.press(A)
            game.yes("Seafoam Waterfall ascent", advance=True)
            game.wait(lambda: game.field_control() and game.field_state()["settled"] and game.tile() == (19, 0),
                      "native Waterfall ascent", 2400, A)
            require(game.map_is(seafoam) and game.field_state()["mode"] == 8, "Waterfall left the Seafoam pool")
            add(checks, "M5.6 D022 live trigger: Waterfall ascends the Seafoam falls (0 HM moves)",
                before=[19, 4], after=game.tile())

            surface, underwater, point = "MAP_ROUTE124", "MAP_UNDERWATER_ROUTE124", (10, 5)
            game.repel_warp(surface, *point)
            game.surf_checkpoint()
            require(game.attribute(point) & 0xFF == 0x12, "Dive fixture is not deep water")
            game.gba.press(A)
            game.yes("Route 124 Dive", advance=True)
            game.wait(lambda: game.map_is(underwater) and game.field_control(), "Route 124 underwater", 2400, A)
            require(game.tile() == point, "Dive changed the Route 124 coordinates")
            game.gba.press(B)
            game.yes("Route 124 surface", advance=True)
            game.wait(lambda: game.map_is(surface) and game.field_control(), "Route 124 surfaced", 2400, A)
            require(game.tile() == point and game.field_state()["mode"] == 8, "Dive did not resurface over deep water")
            add(checks, "M5.6 D022 live trigger: Dive and surface on Route 124 (0 HM moves)",
                surface=surface, underwater=underwater, tile=point)

            add(checks, "M5.6 D022 live trigger: Whirlpool clearance opens a Surf step (0 HM moves)",
                **_verify_whirlpool(game))
            add(checks, "M5.6 D022 live trigger: Rock Climb crosses a Sinnoh slope (0 HM moves)",
                **_verify_rock_climb(game, rom_bytes, ids))

            # Confirm party still has ZERO HM moves at the end of all triggers!
            require(set(unpack_mon(game.party(0))[-1]).isdisjoint(HM_MOVE_IDS), "Party acquired an HM move unexpectedly")
        finally:
            game.gba.close()
    return checks


POPUP_LABEL_BYTES = 21  # 27-byte native buffer minus six text-control bytes
POPUP_WINDOW_PIXELS = 80
POPUP_FONTS = ("Normal", "Narrow", "Narrower")
POPUP_ALPHABET = {" ": 0, ".": 0xAD}
POPUP_ALPHABET.update({char: 0xBB + i for i, char in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ")})
POPUP_ALPHABET.update({char: 0xA1 + i for i, char in enumerate("0123456789")})


def encode_popup_text(text):
    return bytes(POPUP_ALPHABET[char] for char in text)


def popup_label(text, floor):
    """The encoded native label including its explicit EOS byte."""
    if floor:
        suffix = "ROOFTOP" if floor == 127 else f"{'B' if floor < 0 else ''}{abs(floor)}F"
        text += encode_popup_text(" " + suffix)
    return text + b"\xff"


def popup_label_width(label, fonts):
    """Choose the same sequence of Latin fonts as the Gen III popup."""
    if not label.endswith(b"\xff"):
        raise ValueError("Popup label missing EOS")
    # The native text printer expands the edition-specific rival team token.
    glyphs = label[:-1].replace(b"\xfd\x08", encode_popup_text("AQUA"))
    if any(char >= 0xFA for char in glyphs):
        raise ValueError(f"Unmeasured popup control code in {label.hex()}")
    for widths in fonts:
        width = sum(widths[char] for char in glyphs)
        if width <= POPUP_WINDOW_PIXELS:
            break
    return width


def validate_linked_map_popups(rom, elf):
    """Check every popup-enabled linked map header and each resulting label."""
    symbols = {name: (address, size) for name, address, size, section in _elf_symbols(elf) if section}

    def word(address):
        return struct.unpack_from("<I", rom, address - 0x08000000)[0]

    def string(address):
        if not 0x08000000 <= address < 0x08000000 + len(rom):
            raise ValueError(f"Invalid popup label pointer {address:#x}")
        start = address - 0x08000000
        return rom[start:rom.index(b"\xff", start)]

    groups = symbols["gMapGroups"][0]
    group_addresses = {address for name, (address, _) in symbols.items() if name.startswith("gMapGroup_")}
    entries, entry_bytes = symbols["gRegionMapEntries"]
    offsets = [symbols[f"gFont{font}LatinGlyphWidths"][0] - 0x08000000 for font in POPUP_FONTS]
    widths = [rom[offset:offset + 256] for offset in offsets]
    checked = {}
    sections = set()
    for name, packed in sorted(parse_all_elf_map_symbols(elf).items()):
        # MAP_DYNAMIC and MAP_UNDEFINED are reserved event endpoints.
        group, number = divmod(packed, 256)
        if group >= len(group_addresses):
            continue
        if word(groups + 4 * group) not in group_addresses:
            raise ValueError(f"Invalid map group {group}")
        if word(word(groups + 4 * group) + 4 * number) == 0:
            continue
        meta = read_rom_map_header_meta(rom, groups, packed)
        if not meta["show_map_name"]:
            continue
        section = meta["mapsec"]
        if section >= entry_bytes // 8:
            raise ValueError(f"{name}: popup section {section} has no table entry")
        if section == symbols["MAPSEC_SECRET_BASE"][0]:
            # Dynamic names use up to seven owner glyphs and the native suffix.
            # Use the widest Latin owner glyph in the final fallback font.
            suffix = string(symbols["gText_ApostropheSBase"][0])
            owner = max(range(0xBB, 0xEF), key=widths[-1].__getitem__)
            labels = (popup_label(bytes((owner,)) * 7 + suffix, meta["floor"]),)
        elif name.startswith("MAP_BATTLE_PYRAMID_"):
            table, size = symbols["sBattlePyramid_MapHeaderStrings"]
            labels = tuple(string(word(table + i)) + b"\xff" for i in range(0, size, 4))
        elif name.startswith("MAP_CELADON_CITY_DEPARTMENT_STORE_"):
            if meta["floor"] == 127:
                # This is the linked string used directly by GetPopUpMapName.
                labels = (string(symbols["sText_CeladonDeptRoof"][0]) + b"\xff",)
            else:
                labels = (popup_label(encode_popup_text("CELADON DEPT."), meta["floor"]),)
        else:
            label_ptr = word(entries + 8 * section + 4)
            labels = (popup_label(string(label_ptr), meta["floor"]),)
        for label in labels:
            width = popup_label_width(label, widths)
            if len(label) > POPUP_LABEL_BYTES or width > POPUP_WINDOW_PIXELS:
                raise ValueError(f"{name}: popup {label.hex()} needs {len(label)} bytes and {width} px")
            checked[name] = max(checked.get(name, (0, 0)), (len(label), width))
        sections.add(section)
    if not checked:
        raise ValueError("No popup-enabled linked maps found")
    return checked, sections


def _render_popup_label(game, text, backgrounds):
    """Composite the linked Latin glyphs over the six native popup backgrounds."""
    for font in ("Normal", "Narrow", "Narrower"):
        widths = game.gba.read(game.symbols[f"gFont{font}LatinGlyphWidths"], 256)
        text_width = sum(widths[char] for char in text)
        if text_width <= 80:
            break

    origin = max(0, (80 - text_width) // 2)
    font_tiles = game.symbols[f"gFont{font}LatinGlyphs"]
    ink = []
    for char in text:
        width = widths[char]
        glyph = game.gba.read(font_tiles + 64 * char, 64)
        for y in range(15):
            for x in range(min(width, 80 - origin)):
                # The 2bpp glyph uses four 8x8 tiles. Decompression swaps
                # nibble order within each row and maps 1/2 to ink colors 2/3.
                src = ((y // 8) * 2 + x // 8) * 16 + (y % 8) * 2
                row, = struct.unpack_from("<H", glyph, src)
                color = (row >> (14 - 4 * (x % 8 // 2) - 2 * (x % 2))) & 3
                if color in (1, 2):
                    dx, dy = origin + x, y + 3
                    dst = (dy // 8 * 10 + dx // 8) * 32 + dy % 8 * 4 + dx % 8 // 2
                    ink.append((dst, 4 * (dx % 2), color + 1))
        origin += width

    for offset in range(0, len(backgrounds), 960):
        window = bytearray(backgrounds[offset:offset + 960])
        for dst, shift, color in ink:
            window[dst] = (window[dst] & ~(15 << shift)) | (color << shift)
        yield window


def _live_map_popup(game, map_name, spawn, expected_text, mapsec):
    from gba_m2a_verify import WAITSTATE, WARP
    from gba_m4_hoenn_verify import require

    task_name = "Task_MapNamePopUpWindow"
    game.wait(lambda: game.task(task_name) is None, "previous map popup to close", 260)
    group, number = divmod(game.symbols[map_name], 256)
    # Start the same native warp as game.warp, but observe entry frame by frame.
    game.start_fixture(struct.pack("<BBBBhhB", WARP, group, number, 0xFF, *spawn, WAITSTATE))
    game.wait(lambda: game.map_is(map_name) and game.task(task_name) is not None, f"{map_name} popup task", 600)
    task = game.task(task_name)
    require(game.read("gMapHeader", 16, 0x14) == mapsec, f"{map_name}: popup used the wrong live map section")

    state = lambda: game.read("gTasks", 16, task + 8)
    game.wait(lambda: state() == 0 and game.read("sMapNamePopupWindowId", 8) != 0xFF,
              f"{map_name} draws the popup", 90)
    window = game.read("sMapNamePopupWindowId", 8)
    addr = game.symbols["gWindows"] + window * 12
    bg, x, y, width, height, palette, base_tile, pixels = struct.unpack("<6BHI", game.gba.read(addr, 12))
    require((bg, width, height) == (0, 10, 3) and 0x02000000 <= pixels < 0x02040000,
            f"{map_name}: popup did not allocate its BG0 tile buffer")

    game.wait(lambda: game.task(task_name) == task and state() == 1, f"{map_name} popup fully onscreen", 60)
    drawn = game.gba.read(pixels, width * height * 32)
    backgrounds = game.gba.read(game.symbols["sMapPopUp_Table"], 6 * len(drawn))
    require(any(drawn == expected for expected in _render_popup_label(game, expected_text, backgrounds)),
            f"{map_name}: live popup does not render {decode_gba_string(expected_text)!r}")
    bgcnt = int.from_bytes(game.gba.read(0x04000008 + bg * 2, 2), "little")
    tile_vram = 0x06000000 + ((bgcnt >> 2) & 3) * 0x4000 + base_tile * 32
    map_vram = 0x06000000 + ((bgcnt >> 8) & 31) * 0x800
    require(game.gba.read(tile_vram, len(drawn)) == drawn, f"{map_name}: popup tiles were not uploaded to VRAM")
    for row in range(height):
        tilemap = game.gba.read(map_vram + 2 * ((y + row) * 32 + x), 2 * width)
        expected = tuple((palette << 12) | (base_tile + row * width + col) for col in range(width))
        require(struct.unpack(f"<{width}H", tilemap) == expected, f"{map_name}: missing onscreen popup tilemap row {row}")
    return dict(popup_window=window, popup_tiles_sha256=sha256(drawn).hexdigest())


def _verify_core_services_and_music_popups(rom, rom_bytes, ids, out):
    """Part 4.3: Day Care (deposit, steps, EXP/level + move protection, withdraw), Reminder/Tutors/ExpShare/Card, Music & Popups."""
    from gba_m2b_verify import unpack_mon
    from gba_m3_verify import A, B, DOWN, LEFT, RIGHT, UP
    from gba_m4_hoenn_verify import ROM_NAME, require
    from gba_m5_verify import LOBBY, add, career_card_and_bag, open_game, services

    checks = []
    with tempfile.TemporaryDirectory(prefix="m56-services-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.new_game(JOHTO)
            game.at(("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 6, 4, UP))
            game.starter_menu(JOHTO, 1)  # Slot 0: Cyndaquil Lv. 5

            # Give 2 additional alive party mons (so party has 3 mons and Day Care never warns "only 2 alive")
            # and give plenty of money.
            # givemon opcode 0x79: species(u16), level(u8), item(u16)... instead use Hoenn starter/copy or givemon!
            # Cleanest: copy slot 0 into slots 1 and 2 via party memory + gPlayerPartyCount = 3, then customize slot 1!
            slot0 = bytearray(game.party(0))
            game.write(game.symbols["gParties"] + 100, bytes(slot0))
            game.write(game.symbols["gParties"] + 200, bytes(slot0))
            game.write(game.symbols["gPartiesCount"], bytes([3]))
            protected_moves = (33, 45, 52, 58)
            game.set_fixture_moves(protected_moves, slot=1)
            # Ensure plenty of money via addmoney (0x90 <u32> <u8>).
            game.run_fixture(struct.pack("<BIB", 0x90, 50000, 0))

            before_mon = unpack_mon(game.party(1))
            before_level = game.party(1)[84]
            before_exp = _mon_exp(game.party(1))
            require(before_mon[-1] == protected_moves, f"Failed to set protected moves: {before_mon[-1]}")

            # 1) Day Care live check at Route 117 Day Care: deposit slot 1, walk steps, verify EXP/level + move protection, withdraw!
            game.at(("MAP_ROUTE117_POKEMON_DAY_CARE", 2, 4, UP))
            game.gba.press(A)
            game.yes("Day Care deposit offer", advance=True)
            # In Task_PokeStorageMain, cursor opens on Box 1; press DOWN x5 to reach Party tray, open, select slot 1!
            game.wait(lambda: game.task("Task_PokeStorageMain") is not None, "Day Care mon selection", 2400, A)
            for _ in range(5):
                game.gba.press(DOWN)
                game.gba.step(12)
            game.gba.press(A)
            game.gba.step(45)
            game.gba.press(DOWN)  # Move to party slot 1 (protected_moves)
            game.gba.step(12)
            game.gba.press(A)
            game.gba.step(24)
            game.gba.press(A)
            # Wait for "We can raise one more" Yes/No -> decline!
            game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "Day Care raise another prompt", 2400, A)
            game.gba.step(10)
            game.gba.press(B)  # NO
            game.settle("Day Care deposit finish", 1800)
            require(_party_count(game) == 2, f"Day Care deposit failed: party_count={_party_count(game)}")

            # Walk 160 physical steps between two open Littleroot Town tiles.
            game.repel_warp("MAP_LITTLEROOT_TOWN", 2, 2)
            daycare_steps = _walk_steps(game, "RL" * 80)
            require(daycare_steps == 160, f"Day Care walk completed {daycare_steps}/160 tile moves")
            # Return to Route 117 Day Care and withdraw!
            game.at(("MAP_ROUTE117_POKEMON_DAY_CARE", 2, 4, UP))
            game.gba.press(A)
            # Prompt 1: "We can raise one more" -> NO
            game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "Day Care raise one more", 2400, A)
            game.gba.step(10)
            game.gba.press(B)
            # Prompt 2: "Take your mon back?" -> YES
            game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "Day Care withdraw offer", 2400, A)
            game.gba.step(10)
            game.gba.press(A)
            # Prompt 3: "It will cost $X" -> YES
            game.wait(lambda: game.task("Task_HandleYesNoInput") is not None, "Day Care cost confirm", 2400, A)
            game.gba.step(10)
            game.gba.press(A)
            # Horizon Day Care protects existing moves and opens the post-window Move Reminder queue
            # (CB2_MoveRelearnerMain) if the mon crossed level-up moves; decline with B to verify protection!
            saw_reminder = False
            for _ in range(300):
                if game.field_control():
                    break
                if game.task("Task_MoveRelearner_HandleInput") is not None:
                    saw_reminder = True
                    game.gba.step(10)
                    game.gba.press(B)
                    game.wait(lambda: game.task("Task_MoveRelearner_Giveup_Answer") is not None,
                              "Day Care reminder giveup prompt", 300, A)
                    game.gba.step(10)
                    game.gba.press(A)
                    game.gba.step(30)
                else:
                    game.gba.press(A)
                    game.gba.step(10)
            require(game.field_control(), "Day Care withdrawal did not return to field control")
            require(_party_count(game) == 3, f"Day Care withdrawal failed: party_count={_party_count(game)}")
            after_mon = unpack_mon(game.party(2))
            after_level = game.party(2)[84]
            after_exp = _mon_exp(game.party(2))
            require(after_exp > before_exp and after_level > before_level,
                    f"Day Care did not grow EXP/level: exp {before_exp}->{after_exp}, lv {before_level}->{after_level}")
            require(after_mon[-1] == protected_moves,
                    f"Day Care violated move protection: expected {protected_moves}, got {after_mon[-1]}")
            add(checks, "M5.6 Day Care live E2E: deposit -> 160 steps -> EXP/level growth + move protection -> withdraw",
                before_level=before_level, after_level=after_level, before_exp=before_exp, after_exp=after_exp,
                reminder_queue_opened=saw_reminder, steps=daycare_steps)

            # 2) Shared services in World Stadium Lobby: Nurse, PC, Prep Mart, free Move Reminder (level-up + egg),
            #    both uniform Y4,000 Move Tutors, Exp. Share toggle, and 32-badge Trainer Card!
            _set_hzsv_badges(game, (0xFF, 0xFF, 0xFF, 0xFF))
            _set_hzsv_qualifications(game, 0x7)
            # Set World Champion flag + title count 2 so career_card_and_bag verifies the completed 32-badge card!
            _set_hzsv_story_flag(game, HOENN, 200, True)  # HORIZON_M5_FLAG_WORLD_CHAMPION
            _set_hzsv_story_flag(game, HOENN, 209, True)  # title count bit 1 => 2 titles
            game.warp(LOBBY, 8, 9)
            services(game, shot, out, checks)
            career_card_and_bag(game, shot, out, checks)

            # 3) Music & Region-Aware Map Popups across all 10 iconic locations!
            for map_name, region_label, city_label in MUSIC_POPUP_TARGETS:
                pid = ids[map_name]
                meta = read_rom_map_header_meta(rom_bytes, ids["gMapGroups"], pid)
                require(meta["music"] != 0, f"{map_name} has zero BGM in MapHeader")
                require(meta["show_map_name"], f"{map_name} has showMapName=False")
                # Warp from an indoor lobby first so the outdoor map popup is guaranteed to trigger!
                game.warp(LOBBY, 8, 9)
                grid = load_rom_grid(rom_bytes, ids["gMapGroups"], pid)
                spawn = find_walkable_spawn(grid)
                require(spawn is not None, f"No walkable spawn found on {map_name}")
                entry_addr = ids["gRegionMapEntries"] + meta["mapsec"] * 8
                name_ptr = struct.unpack_from("<I", rom_bytes, entry_addr - 0x08000000 + 4)[0]
                text_start = name_ptr - 0x08000000
                text = rom_bytes[text_start:text_start + 40].split(b"\xff", 1)[0]
                decoded_name = decode_gba_string(text)
                expected_name = "World Stadium" if map_name == "MAP_HORIZON_WORLD_STADIUM_PLAZA" else city_label
                require(decoded_name == expected_name.upper(),
                        f"{map_name}: expected popup {expected_name!r}, linked map section names {decoded_name!r}")
                popup = _live_map_popup(game, map_name, spawn, text, meta["mapsec"])
                # Verify live music matches non-zero map music.
                live_music = struct.unpack("<H", game.gba.read(ids["sCurrentMapMusic"], 2))[0]
                require(live_music == meta["music"] and live_music != 0,
                        f"{map_name}: live BGM {live_music} != header {meta['music']}")
                # Check frame + palettes are valid and non-blank.
                img = shot()
                bg_pal = game.gba.read(0x05000000, 512)
                obj_pal = game.gba.read(0x05000200, 512)
                ok, reason = analyze_frame_and_palettes(img.tobytes(), bg_pal, obj_pal)
                require(ok, f"{map_name}: visual sanity failed ({reason})")
                add(checks, f"M5.6 Music & Popup: {region_label} · {city_label}",
                    map=map_name, bgm=live_music, mapsec=meta["mapsec"], popup_name=decoded_name, **popup)
        finally:
            game.gba.close()
    return checks


def _verify_blind_stratified_walk(rom, rom_bytes, ids, receipt):
    """Part 4.4: 40-map blind stratified 4-region + Stadium audit (seed 20260560, 25 steps/map = 1,000 steps)."""
    from gba_m3_verify import A
    from gba_m4_hoenn_verify import ROM_NAME, require
    from gba_m4_sinnoh_campaign_verify import train
    from gba_m5_verify import add, open_game

    all_maps = parse_all_elf_map_symbols(rom.with_suffix(".elf").read_bytes())
    kanto_names = set(receipt["conversion"]["m4_kanto"]["maps"].keys())
    sinnoh_names = set(receipt["conversion"]["m4_sinnoh_runtime"]["maps"].keys())

    pools = {k: [] for k in STRATIFIED_QUOTAS}
    grids = {}
    spawns = {}
    for name, pid in sorted(all_maps.items()):
        stratum = classify_region_map(name, pid, kanto_names, sinnoh_names)
        if stratum is None:
            continue
        try:
            grid = load_rom_grid(rom_bytes, ids["gMapGroups"], pid)
        except Exception:
            continue
        spawn = find_walkable_spawn(grid, min_component=6)
        if spawn is None:
            continue
        pools[stratum].append(name)
        grids[name] = grid
        spawns[name] = spawn

    sample = select_stratified_maps(pools, quotas=STRATIFIED_QUOTAS, seed=BLIND_SEED, require_distortion=True)
    require(len(sample) == len({all_maps[name] for _, name in sample}) == 40,
            "Expected 40 stratified maps with distinct packed map IDs")

    checks = []
    total_steps = 0
    walk_rng = random.Random(BLIND_SEED ^ 0x5A5A)

    with tempfile.TemporaryDirectory(prefix="m56-blind-walk-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.new_game(JOHTO)
            game.at(("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 6, 4, 0x40))  # UP = 0x40
            game.starter_menu(JOHTO, 1)
            train(game)  # Lv. 100 lead ensures Repel blocks scaled wild encounters and resolves any route trainer cleanly.
            _set_hzsv_badges(game, (0xFF, 0xFF, 0xFF, 0xFF))
            _set_hzsv_qualifications(game, 0x7)

            for idx, (stratum, map_name) in enumerate(sample, 1):
                pid = all_maps[map_name]
                ids[map_name] = pid
                grid = grids[map_name]
                sx, sy = spawns[map_name]
                game.repel_warp(map_name, sx, sy)
                require(game.map_is(map_name), f"Blind map #{idx} {map_name}: warp landed on {game.map_id:#06x}")

                meta = read_rom_map_header_meta(rom_bytes, ids["gMapGroups"], pid)
                live_music = struct.unpack("<H", game.gba.read(ids["sCurrentMapMusic"], 2))[0]
                require(meta["music"] != 0 and live_music != 0,
                        f"Blind map #{idx} {map_name}: zero BGM (header={meta['music']}, live={live_music})")

                steps_done = 0
                path = [game.tile()]
                for _ in range(STEPS_PER_MAP):
                    cx, cy = game.tile()
                    candidates = [
                        ch for dx, dy, ch in CARDINAL_STEPS
                        if grid_step_ok(grid, cx, cy, cx + dx, cy + dy)
                    ]
                    walk_rng.shuffle(candidates)
                    for ch in candidates:
                        moved = _walk_steps(game, ch, advance=A)
                        require(game.map_is(map_name),
                                f"Blind map #{idx} {map_name}: unexpected map transition")
                        after = game.tile()
                        require(after == (cx, cy) or moved == 1,
                                f"Blind map #{idx} {map_name}: non-cardinal move {(cx, cy)} -> {after}")
                        if moved:
                            steps_done += moved
                            path.append(after)
                            break
                    else:
                        raise ValueError(f"Blind map #{idx} {map_name}: stalled at {(cx, cy)} "
                                         f"after {steps_done}/{STEPS_PER_MAP} tile moves; tried {candidates}")
                require(steps_done == STEPS_PER_MAP, f"{map_name}: only {steps_done} actual tile moves")
                total_steps += steps_done
                img = shot()
                bg_pal = game.gba.read(0x05000000, 512)
                obj_pal = game.gba.read(0x05000200, 512)
                ok, reason = analyze_frame_and_palettes(img.tobytes(), bg_pal, obj_pal)
                require(ok, f"Blind map #{idx} {map_name}: frame/palette check failed ({reason})")
                add(checks, f"M5.6 Blind 4-Region Walk [{idx:02d}/40] ({stratum}) {map_name}",
                    steps=steps_done, bgm=live_music, spawn=[sx, sy], end=list(game.tile()), path=path)
        finally:
            game.gba.close()

    require(total_steps == 1000, f"Expected 1,000 total blind steps, got {total_steps}")
    add(checks, "M5.6 Blind 4-Region Walk Summary: 40 distinct maps x 25 live steps = 1,000 steps (0 crashes/softlocks/blanks)",
        seed=BLIND_SEED, total_maps=len(sample), total_steps=total_steps,
        pool_sizes={k: len(v) for k, v in pools.items()})
    return checks


def _render_4region_showcase(rom, rom_bytes, ids, showcase_path):
    """Part 4.5: Capture 16 live iconic frames across all 4 regions + Distortion World & World Stadium into a 4x4 PNG."""
    from gba_m3_verify import A
    from gba_m4_hoenn_verify import ROM_NAME, require
    from gba_m4_sinnoh_campaign_verify import train
    from gba_m5_verify import add, open_game

    from PIL import Image, ImageDraw, ImageFont
    checks = []
    panels = []

    with tempfile.TemporaryDirectory(prefix="m56-showcase-") as directory:
        private = Path(directory) / ROM_NAME
        shutil.copyfile(rom, private)
        game, shot = open_game(private, ids)
        try:
            game.new_game(JOHTO)
            game.at(("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 6, 4, 0x40))
            game.starter_menu(JOHTO, 1)
            _set_hzsv_badges(game, (0xFF, 0xFF, 0xFF, 0xFF))
            _set_hzsv_qualifications(game, 0x7)

            for title, map_name, explicit_xy in SHOWCASE_SCENES:
                pid = ids[map_name]
                if explicit_xy is None:
                    grid = load_rom_grid(rom_bytes, ids["gMapGroups"], pid)
                    xy = find_walkable_spawn(grid, min_component=4)
                    require(xy is not None, f"Showcase {map_name}: no walkable spawn")
                else:
                    xy = explicit_xy
                game.repel_warp(map_name, *xy)
                # Let map popup dismiss / animations run ~90 frames for a crisp live overworld showcase frame!
                game.gba.step(90)
                img = shot()
                bg_pal = game.gba.read(0x05000000, 512)
                obj_pal = game.gba.read(0x05000200, 512)
                ok, reason = analyze_frame_and_palettes(img.tobytes(), bg_pal, obj_pal)
                require(ok, f"Showcase {title} ({map_name}): visual check failed ({reason})")
                panels.append((title, img))
                add(checks, f"M5.6 Showcase capture: {title}", map=map_name, tile=list(xy))
        finally:
            game.gba.close()

    # Compose 4x4 contact sheet at 2x scale (each panel 480x320 + 28px header = 480x348).
    scale = 2
    pw, ph = 240 * scale, 160 * scale
    header_h = 28
    pad = 12
    cols, rows = 4, 4
    title_h = 44
    W = pad + cols * (pw + pad)
    H = title_h + pad + rows * (ph + header_h + pad)
    sheet = Image.new("RGB", (W, H), (18, 22, 30))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    draw.text(
        (pad, 14),
        "Pokemon Horizon: World Champion (M5.6 Pre-Release Showcase) -- Johto HnS | Kanto FRLG | Hoenn Emerald | Sinnoh Morti + Distortion World + World Stadium",
        fill=(240, 244, 250),
        font=font,
    )
    for idx, (label, img) in enumerate(panels):
        r, c = divmod(idx, cols)
        x0 = pad + c * (pw + pad)
        y0 = title_h + pad + r * (ph + header_h + pad)
        draw.rectangle([x0, y0, x0 + pw - 1, y0 + header_h - 1], fill=(32, 40, 56))
        draw.text((x0 + 8, y0 + 8), f"{idx + 1:02d}. {label}", fill=(255, 232, 160), font=font)
        scaled = img.resize((pw, ph), Image.NEAREST)
        sheet.paste(scaled, (x0, y0 + header_h))
        draw.rectangle([x0, y0, x0 + pw - 1, y0 + header_h + ph - 1], outline=(76, 92, 118), width=1)

    showcase_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(showcase_path)
    add(checks, "M5.6 16-Scene 4-Region Pre-Release Showcase PNG rendered", path=str(showcase_path), size=list(sheet.size))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True, help="Clean M5 build bundle directory")
    parser.add_argument("--out", "--captures", dest="captures", type=Path, default=Path(tempfile.gettempdir()) / "m56-playtest-captures")
    parser.add_argument("--showcase", type=Path, default=Path(tempfile.gettempdir()) / "m56_4region_prerelease_showcase.png")
    args = parser.parse_args()

    from gba_m4_hoenn_verify import require
    from gba_m4_kanto_verify import fresh_process, symbols
    from gba_m5_verify import ATLAS_SYMBOLS, CAREER_SYMBOLS, EXTRA, release
    from gba_save_restart_test import elf_symbols


    rom, receipt = release(args.bundle, "m5")
    rom_bytes = rom.read_bytes()
    elf_bytes = rom.with_suffix(".elf").read_bytes()
    out = args.captures.resolve()
    out.mkdir(parents=True, exist_ok=True)

    world = receipt["conversion"]["m5_world"]
    sinnoh = receipt["conversion"]["m4_sinnoh_runtime"]
    kanto_campaign = receipt["conversion"]["m4_kanto"]["campaign"]
    kanto_flags = kanto_campaign["flags"]
    train_actors = {
        "TrainFromSaffron": kanto_campaign["actors"]["TrainFromSaffron"],
        "TrainFromGoldenrod": world["johto_polish"]["story_actors"]["TrainFromGoldenrod"],
    }

    m56_extra = {
        "gMapGroups", "gMapHeader", "sCurrentMapMusic", "gRegionMapEntries",
        "Task_MapNamePopUpWindow", "sMapNamePopupWindowId", "gWindows", "sMapPopUp_Table",
        "gFontNormalLatinGlyphWidths", "gFontNormalLatinGlyphs",
        "gFontNarrowLatinGlyphWidths", "gFontNarrowLatinGlyphs",
        "gFontNarrowerLatinGlyphWidths", "gFontNarrowerLatinGlyphs",
        "Task_PokeStorageMain", "gPartiesCount",
        "gSpecialVar_Result",
        "gWeather", "CB2_FlyMap", "CB2_MoveRelearnerMain", "Task_MoveRelearner_Giveup_Answer",
        "SCR_OP_ADDOBJECT", "SCR_OP_REMOVEOBJECT", "EventScript_Whirlpool",
        "MAP_ROUTE124", "MAP_UNDERWATER_ROUTE124", "MAP_SEAFOAM_ISLANDS_B3F",
        "MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F", "MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB",
        "MAP_JOHTO_GOLDENROD_CITY", "MAP_JOHTO_ECRUTEAK_CITY", "MAP_JOHTO_OLIVINE_CITY",
        "MAP_JOHTO_LAKE_OF_RAGE", "MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION",
        "MAP_PALLET_TOWN", "MAP_VERMILION_CITY", "MAP_SAFFRON_CITY", "MAP_CELADON_CITY",
        "MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F",
        "MAP_LITTLEROOT_TOWN", "MAP_SLATEPORT_CITY", "MAP_FORTREE_CITY", "MAP_SOOTOPOLIS_CITY",
        "MAP_ROUTE117", "MAP_ROUTE117_POKEMON_DAY_CARE", "MAP_RUSTURF_TUNNEL",
        "MAP_FIERY_PATH", "MAP_GRANITE_CAVE_B1F",
        "MAP_SINNOH_TWINLEAF_TOWN", "MAP_SINNOH_JUBILIFE_CITY", "MAP_SINNOH_SNOWPOINT_CITY",
        "MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE", "MAP_SINNOH_DISTORTION_WORLD_1F",
        "MAP_SINNOH_DISTORTION_WORLD_B7F", "MAP_SINNOH_ROUTE_210_NORTH",
    }

    ids = (
        symbols(rom)
        | elf_symbols(elf_bytes, EXTRA | ATLAS_SYMBOLS | CAREER_SYMBOLS | m56_extra)
        | world["maps"]
        | {k: row["packed_id"] for k, row in sinnoh["maps"].items()}
    )
    ids["story_actors"] = ids["story_actors"] | world["johto_polish"]["story_actors"]

    checks = []
    heal_audit = None
    try:
        popup_maps, popup_sections = validate_linked_map_popups(rom_bytes, elf_bytes)
        from gba_m5_verify import add

        add(checks, "All popup-enabled M5 map labels fit the encoded buffer and 80 px frame",
            maps=len(popup_maps), sections=len(popup_sections))
        checks.extend(fresh_process(_verify_johto_start_e2e, rom, rom_bytes, ids, world["envoys"], train_actors, kanto_flags))
        checks.extend(fresh_process(_verify_kanto_start_e2e, rom, rom_bytes, ids, world["envoys"], train_actors, kanto_flags))
        checks.extend(fresh_process(_verify_all_11_field_actions, rom, rom_bytes, ids, world["regional_maps"]["johto"]))
        heal_checks, heal_audit = fresh_process(_verify_heal_locations, rom, rom_bytes, elf_bytes, ids, world)
        checks.extend(heal_checks)
        checks.extend(fresh_process(_verify_core_services_and_music_popups, rom, rom_bytes, ids, out))
        checks.extend(fresh_process(_verify_blind_stratified_walk, rom, rom_bytes, ids, receipt))
        checks.extend(fresh_process(_render_4region_showcase, rom, rom_bytes, ids, args.showcase.resolve()))
    finally:
        (out / "m56-playtest.json").write_text(
            json.dumps({"rom_sha256": receipt["sha256"]["pokeemerald-release.gba"],
                        "heal_location_audit": heal_audit, "checks": checks}, indent=2) + "\n"
        )

    failures = sum(1 for c in checks if c.get("result") == "fail")
    print(f"{len(checks) - failures} M5.6 playtest checks passed, {failures} failed", flush=True)
    require(failures == 0, f"M5.6 playtest had {failures} failures")


if __name__ == "__main__":
    main()
