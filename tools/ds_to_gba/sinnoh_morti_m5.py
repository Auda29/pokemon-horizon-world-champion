"""Sinnoh Native GBA Overhaul Foundation (Milestone M5.5h Slice 1).

Reads pinned ``LiderMorti00/Sinnoh-pokeemerald-expansion`` data strictly via
``git --no-optional-locks archive <commit>``, audits all metatile behaviors by enum name
against ``pokeemerald-expansion 1.17.2``, validates standard 2-byte Emerald ``512/512``
tilesets (6 primary + 7 secondary palettes, layer types in ``{0, 1, 2}``), and stages
completely isolated ``gTileset_SinnohMorti*`` symbols and animation callbacks inside
``#ifdef HORIZON_M5_WORLD`` blocks without mutating any vanilla Hoenn or Kanto tileset.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Collection, Iterable, Mapping
import io
import json
from math import cos, pi, sin
from pathlib import Path
import re
import shutil
from struct import iter_unpack, pack, unpack_from
import subprocess
import tarfile
import tempfile

from .sinnoh_morti_map import (
    EXPECTED_HORIZON_SINNOH_MAPS,
    RETAINED_HORIZON_SINNOH_MAPS,
    SINNOH_MORTI_MAPS,
    parse_morti_tileset_headers,
    required_morti_paths,
    strip_frlg_blocks,
    validate_manifest,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ENGINE_LOCK_PATH = _REPO_ROOT / "config" / "gba-engine.lock.json"


def load_morti_lock_commit(lock_path: Path | None = None) -> str:
    """Read the pinned ``donors.sinnoh_gba.commit`` SHA from ``config/gba-engine.lock.json``."""
    path = _ENGINE_LOCK_PATH if lock_path is None else Path(lock_path)
    lock = json.loads(path.read_text(encoding="utf-8"))
    commit = lock["donors"]["sinnoh_gba"]["commit"]
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"Invalid pinned donors.sinnoh_gba.commit in {path}: {commit!r}")
    return commit


MORTI_COMMIT = load_morti_lock_commit()

PRIMARY_TILE_LIMIT = 512
SECONDARY_TILE_LIMIT = 512
PRIMARY_METATILE_LIMIT = 512
SECONDARY_METATILE_LIMIT = 512
PRIMARY_PAL_COUNT = 6
SECONDARY_PAL_COUNT = 7
TOTAL_PAL_SLOTS = 16
VALID_1172_BEHAVIOR_COUNT = 0xF0  # 0x00..0xEF in pokeemerald-expansion 1.17.2
VALID_EMERALD_LAYER_TYPES = frozenset({0, 1, 2})

# Explicit behavior name adapters (empty by default: Morti has zero extra MB_* behaviors vs 1.17.2).
MORTI_BEHAVIOR_NAME_ADAPTERS: dict[str, str] = {}

# Explicit unreferenced Porymap scratch attribute sentinel present only in unused slot 0
# of gTileset_Snowpoint (all-zero tile words, 0 placements across all mapped maps).
MORTI_UNUSED_SCRATCH_ATTRS: dict[int, int] = {
    0x30FF: 0x0000,  # Porymap uninitialized slot (MB_INVALID=0xFF, layer=3) -> MB_NORMAL, layer=0
}

# Built-in pokeemerald-expansion 1.17.2 animation callbacks whose C code and anim PNGs are
# byte-identical between Morti and 1.17.2 (verified against tree/include/tileset_anims.h).
MORTI_BUILTIN_1172_CALLBACKS: frozenset[str] = frozenset(
    {
        "InitTilesetAnim_General",
        "InitTilesetAnim_Building",
        "InitTilesetAnim_BikeShop",
        "InitTilesetAnim_Cave",
        "InitTilesetAnim_EliteFour",
        "InitTilesetAnim_EverGrande",
        "InitTilesetAnim_Lavaridge",
        "InitTilesetAnim_Lilycove",
        "InitTilesetAnim_MauvilleGym",
        "InitTilesetAnim_Petalburg",
        "InitTilesetAnim_Rustboro",
        "InitTilesetAnim_SootopolisGym",
    }
)

# Morti-custom animation callbacks staged into #ifdef HORIZON_M5_WORLD blocks in src/tileset_anims.c.
MORTI_CUSTOM_ANIM_CALLBACK_NAMES: dict[str, str] = {
    "InitTilesetAnim_EternaGym": "InitTilesetAnim_SinnohMortiEternaGym",
    "InitTilesetAnim_Mauville": "InitTilesetAnim_SinnohMortiMauville",
}

# Animation PNG asset specs per custom Morti callback:
# (src_anim_rel_dir, dst_role, dst_dir_name, anim_subdir, frame_count, expected_tiles_per_frame).
_CUSTOM_ANIM_ASSET_SPECS: dict[str, tuple[tuple[str, str, str, str, int, int], ...]] = {
    "InitTilesetAnim_EternaGym": (
        (
            "data/tilesets/secondary/celadon_gym_frlg/anim/flowers",
            "secondary",
            "morti_eterna_gym",
            "flowers",
            3,
            4,
        ),
    ),
    "InitTilesetAnim_Mauville": (),
}

_BLANK_JASC_PAL = (
    "JASC-PAL\r\n0100\r\n16\r\n" + ("0 0 0\r\n" * 16)
).encode("ascii")


def load_metatile_behavior_names(header_path: Path) -> dict[int, str]:
    """Parse ``MB_*`` enum ``{id: name}`` mappings (excluding ``NUM_METATILE_BEHAVIORS``)."""
    header_path = Path(header_path)
    text = header_path.read_text(encoding="utf-8")
    text = re.sub(r"//.*", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    match = re.search(r"enum\s*\{(.*?)\};", text, re.S)
    if not match:
        raise ValueError(f"Could not locate metatile behavior enum in {header_path}")
    id_to_name: dict[int, str] = {}
    seen_names: set[str] = set()
    value = 0
    for item in match.group(1).split(","):
        item = item.strip()
        if not item:
            continue
        if "=" in item:
            name, rhs = [part.strip() for part in item.split("=", 1)]
            value = int(rhs, 0)
        else:
            name = item
        if name != "NUM_METATILE_BEHAVIORS":
            if value in id_to_name:
                raise ValueError(f"Duplicate behavior ID 0x{value:02X} in {header_path}")
            if name in seen_names:
                raise ValueError(f"Duplicate behavior name '{name}' in {header_path}")
            id_to_name[value] = name
            seen_names.add(name)
        value += 1
    if not id_to_name or id_to_name.get(0) != "MB_NORMAL":
        raise ValueError(f"Missing MB_NORMAL=0 in metatile behavior header {header_path}")
    return id_to_name


def verify_morti_behaviors(
    morti_mb_header: Path,
    target_mb_header: Path,
    *,
    name_adapters: Mapping[str, str] | None = None,
) -> dict[int, int]:
    """Verify every Morti ``MB_*`` behavior matches ``pokeemerald-expansion 1.17.2`` by name.

    Requires exact behavior constant name equality at every enum ID unless explicitly
    declared in ``name_adapters`` (empty by default for Morti). Any unknown or mismatched
    behavior ID/name raises ``ValueError``.
    """
    morti_id_to_name = load_metatile_behavior_names(morti_mb_header)
    target_id_to_name = load_metatile_behavior_names(target_mb_header)
    target_name_to_id = {name: bid for bid, name in target_id_to_name.items()}
    adapters = MORTI_BEHAVIOR_NAME_ADAPTERS if name_adapters is None else name_adapters

    table: dict[int, int] = {}
    for morti_id, morti_name in sorted(morti_id_to_name.items()):
        if morti_name in adapters:
            target_name = adapters[morti_name]
            if target_name not in target_name_to_id:
                raise ValueError(
                    f"Morti behavior 0x{morti_id:02X} ('{morti_name}') adapter target "
                    f"'{target_name}' does not exist in {target_mb_header}"
                )
            table[morti_id] = target_name_to_id[target_name]
        else:
            target_name = target_id_to_name.get(morti_id)
            if target_name != morti_name:
                raise ValueError(
                    f"Unadapted Morti behavior mismatch at 0x{morti_id:02X}: "
                    f"Morti='{morti_name}' vs 1.17.2='{target_name}'"
                )
            table[morti_id] = morti_id
    return table


def validate_emerald_metatile_attributes(
    raw: bytes,
    *,
    behavior_table: Mapping[int, int],
    valid_behaviors: Collection[int],
    scratch_attrs: Mapping[int, int] | None = None,
    tileset_name: str = "",
) -> bytes:
    """Validate 2-byte Emerald ``u16`` metatile attributes and normalize explicit scratch slots.

    Checks:
    - Even byte length (``num_metatiles * 2``).
    - Every behavior byte is present in ``behavior_table`` and resolves to ``valid_behaviors``.
    - Every layer type ``(attr >> 12) & 0xF`` is in ``{0, 1, 2}`` (standard Emerald layers).
    - Explicit unreferenced Porymap scratch sentinels in ``scratch_attrs`` (default
      ``MORTI_UNUSED_SCRATCH_ATTRS``) are normalized cleanly.
    """
    if len(raw) % 2 != 0:
        raise ValueError(
            f"{tileset_name}: expected even byte length for u16 metatile attributes, got {len(raw)}"
        )
    scratch = MORTI_UNUSED_SCRATCH_ATTRS if scratch_attrs is None else scratch_attrs
    prefix = f"{tileset_name} " if tileset_name else ""
    out = bytearray(len(raw))
    offset = 0
    for index, (attr,) in enumerate(iter_unpack("<H", raw)):
        if attr in scratch:
            normalized = scratch[attr]
            behavior = normalized & 0xFF
            layer_type = (normalized >> 12) & 0xF
            if behavior not in valid_behaviors or layer_type not in VALID_EMERALD_LAYER_TYPES:
                raise ValueError(
                    f"{prefix}metatile {index}: invalid scratch target 0x{normalized:04X}"
                )
            out[offset : offset + 2] = pack("<H", normalized)
            offset += 2
            continue

        raw_behavior = attr & 0xFF
        if raw_behavior not in behavior_table:
            raise ValueError(
                f"{prefix}metatile {index}: unknown Morti behavior 0x{raw_behavior:02X} "
                f"(attr=0x{attr:04X})"
            )
        mapped_behavior = behavior_table[raw_behavior]
        if mapped_behavior not in valid_behaviors:
            raise ValueError(
                f"{prefix}metatile {index}: mapped behavior 0x{mapped_behavior:02X} is not valid in 1.17.2"
            )
        layer_type = (attr >> 12) & 0xF
        if layer_type not in VALID_EMERALD_LAYER_TYPES:
            raise ValueError(
                f"{prefix}metatile {index}: invalid Emerald layer_type {layer_type} "
                f"(expected 0..2, attr=0x{attr:04X})"
            )
        mid_bits = attr & 0x0F00
        staged_attr = (mapped_behavior & 0xFF) | mid_bits | (layer_type << 12)
        out[offset : offset + 2] = pack("<H", staged_attr)
        offset += 2
    return bytes(out)


def extract_morti_archive(
    donor_repo: Path,
    commit: str,
    dest_dir: Path,
    paths: Iterable[str],
    *,
    require_head_match: bool = False,
) -> Path:
    """Extract ``paths`` strictly from pinned ``commit`` of ``donor_repo`` via ``git archive``."""
    pinned = load_morti_lock_commit()
    if commit != pinned:
        raise ValueError(
            f"Refusing to archive unpinned Sinnoh-pokeemerald-expansion commit {commit!r}; "
            f"config/gba-engine.lock.json pins {pinned!r}"
        )
    donor_repo = Path(donor_repo)
    unique_paths = sorted({p.strip("/") for p in paths if p and p.strip("/")})
    if not unique_paths:
        raise ValueError("extract_morti_archive requires at least one path")

    resolved_commit = subprocess.check_output(
        ["git", "--no-optional-locks", "rev-parse", "--verify", f"{commit}^{{commit}}"],
        cwd=donor_repo,
        text=True,
    ).strip()
    if resolved_commit != commit:
        raise ValueError(
            f"Pinned commit {commit} resolved unexpectedly to {resolved_commit} in {donor_repo}"
        )
    if require_head_match:
        head_commit = subprocess.check_output(
            ["git", "--no-optional-locks", "rev-parse", "HEAD"],
            cwd=donor_repo,
            text=True,
        ).strip()
        if head_commit != commit:
            raise ValueError(
                f"Donor checkout HEAD {head_commit} != pinned commit {commit} in {donor_repo}"
            )

    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["git", "--no-optional-locks", "archive", commit, "--", *unique_paths],
        cwd=donor_repo,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as archive:
        archive.extractall(dest_dir, filter="data")
    return dest_dir


def morti_symbol_stem(donor_symbol: str) -> str:
    """Convert a Morti tileset symbol like ``gTileset_General`` into ``SinnohMortiGeneral``."""
    stem = donor_symbol
    if stem.startswith("gTileset_"):
        stem = stem[len("gTileset_") :]
    return f"SinnohMorti{stem}"


def _parse_donor_tileset_tables(morti_root: Path) -> dict[str, dict]:
    headers = parse_morti_tileset_headers(morti_root / "src/data/tilesets/headers.h")
    graphics_txt = strip_frlg_blocks((morti_root / "src/data/tilesets/graphics.h").read_text(encoding="utf-8"))
    graphics_c = morti_root / "src/graphics.c"
    if graphics_c.is_file():
        graphics_txt += "\n" + strip_frlg_blocks(graphics_c.read_text(encoding="utf-8"))
    metatiles_txt = strip_frlg_blocks((morti_root / "src/data/tilesets/metatiles.h").read_text(encoding="utf-8"))

    return {
        symbol: {
            "fields": fields,
            "graphics_txt": graphics_txt,
            "metatiles_txt": metatiles_txt,
        }
        for symbol, fields in headers.items()
    }


def _resolve_donor_tileset_assets(tables: dict[str, dict], symbol: str) -> dict:
    if symbol not in tables:
        raise ValueError(f"Unknown Morti tileset header '{symbol}'")
    entry = tables[symbol]
    fields = entry["fields"]
    graphics_txt = entry["graphics_txt"]
    metatiles_txt = entry["metatiles_txt"]

    tiles_sym = fields["tiles"]
    pals_sym = fields["palettes"]
    meta_sym = fields["metatiles"]
    attr_sym = fields["metatileAttributes"]

    tm = re.search(
        rf"\b{re.escape(tiles_sym)}\s*\[[^\]]*\]\s*=\s*INC(?:GFX|BIN)_U32\(\"([^\"]+)\"",
        graphics_txt,
    )
    pm = re.search(
        rf"\b{re.escape(pals_sym)}\s*\[[^\]]*\]\[[^\]]*\]\s*=\s*\{{(.*?)\}};",
        graphics_txt,
        re.S,
    )
    mm = re.search(
        rf"\b{re.escape(meta_sym)}\s*\[[^\]]*\]\s*=\s*INCBIN_U16\(\"([^\"]+)\"",
        metatiles_txt,
    )
    am = re.search(
        rf"\b{re.escape(attr_sym)}\s*\[[^\]]*\]\s*=\s*INCBIN_(U16|U32)\(\"([^\"]+)\"",
        metatiles_txt,
    )
    if not (tm and pm and mm and am):
        raise ValueError(f"Could not resolve asset declarations for Morti tileset '{symbol}'")
    if am.group(1) != "U16":
        raise ValueError(f"{symbol}: expected INCBIN_U16 Emerald attributes, got INCBIN_{am.group(1)}")

    tiles_rel = tm.group(1)
    png_rel = re.sub(r"\.4bpp(?:\.\w+)?$", ".png", tiles_rel)
    tileset_dir_rel = str(Path(png_rel).parent.as_posix())
    pal_rels = [
        re.sub(r"\.gbapal$", ".pal", rel)
        for rel in re.findall(r'INC(?:GFX|BIN)_U16\("([^"]+)"', pm.group(1))
    ]
    return {
        "symbol": symbol,
        "is_secondary": fields.get("isSecondary", "FALSE") == "TRUE",
        "callback": fields.get("callback", "NULL"),
        "dir_rel": tileset_dir_rel,
        "dir_name": Path(tileset_dir_rel).name,
        "tiles_png_rel": png_rel,
        "metatiles_rel": mm.group(1),
        "attributes_rel": am.group(2),
        "palettes_rel": pal_rels,
    }


def _read_png_header(png_path: Path) -> tuple[int, int, int, int]:
    data = png_path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{png_path}: not a PNG file")
    width, height, depth, color_type = unpack_from(">IIBB", data, 16)
    if color_type != 3 or depth not in (4, 8):
        raise ValueError(
            f"{png_path}: expected indexed 4-bit or 8-bit PNG (color_type=3), "
            f"got depth={depth} color_type={color_type}"
        )
    if width % 8 != 0 or height % 8 != 0:
        raise ValueError(f"{png_path}: non-tile-aligned PNG dimensions {width}x{height}")
    return width, height, depth, color_type


def _validate_jasc_pal(pal_path: Path) -> None:
    lines = [line.strip() for line in pal_path.read_text(encoding="ascii").splitlines() if line.strip()]
    if len(lines) < 19 or lines[0] != "JASC-PAL" or lines[2] != "16":
        raise ValueError(f"{pal_path}: invalid JASC-PAL 16-color palette")
    for line in lines[3:19]:
        parts = line.split()
        if len(parts) != 3 or not all(0 <= int(channel) <= 255 for channel in parts):
            raise ValueError(f"{pal_path}: malformed RGB entry '{line}'")


def _stage_jasc_pal(src_pal: Path, dst_pal: Path) -> bool:
    """Validate and stage a JASC-PAL file, padding short (<16) palettes to 16 entries."""
    lines = [line.strip() for line in src_pal.read_text(encoding="ascii").splitlines() if line.strip()]
    if len(lines) < 4 or lines[0] != "JASC-PAL":
        raise ValueError(f"{src_pal}: invalid JASC-PAL header")
    count = int(lines[2])
    if not 1 <= count <= 16 or len(lines) < 3 + count:
        raise ValueError(f"{src_pal}: invalid JASC-PAL color count {count}")
    colors = lines[3 : 3 + count]
    for line in colors:
        parts = line.split()
        if len(parts) != 3 or not all(0 <= int(channel) <= 255 for channel in parts):
            raise ValueError(f"{src_pal}: malformed RGB entry '{line}'")
    if count == 16:
        shutil.copy2(src_pal, dst_pal)
        return False
    padded = ["JASC-PAL", "0100", "16", *colors, *("0 0 0" for _ in range(16 - count))]
    dst_pal.write_bytes(("\r\n".join(padded) + "\r\n").encode("ascii"))
    return True


def _insert_before_include_guard_end(path: Path, block: str) -> None:
    text = path.read_text(encoding="utf-8")
    idx = text.rfind("#endif")
    if idx == -1:
        path.write_text(text.rstrip() + "\n\n" + block.strip() + "\n", encoding="utf-8")
    else:
        before = text[:idx].rstrip()
        after = text[idx:]
        path.write_text(before + "\n\n" + block.strip() + "\n\n" + after, encoding="utf-8")


def _build_morti_tileset_anims_c(requested_custom_callbacks: Collection[str], dir_map: Mapping[str, str]) -> str:
    """Build warning-free C implementations for Morti-custom animation callbacks."""
    unknown = sorted(cb for cb in requested_custom_callbacks if cb not in MORTI_CUSTOM_ANIM_CALLBACK_NAMES)
    if unknown:
        raise ValueError(f"Unsupported custom Morti animation callback(s): {unknown}")

    sections: list[str] = ["// M5.5h Sinnoh Morti custom tileset animations (Emerald 512/512 layout)"]

    if "InitTilesetAnim_EternaGym" in requested_custom_callbacks:
        base = dir_map["gTileset_EternaGym"]
        sections.append(
            f"""static void TilesetAnim_SinnohMortiEternaGym(u16 timer);

static const u16 sSinnohMortiEternaGym_Flowers_Frame0[] = INCGFX_U16("{base}/anim/flowers/0.png", ".4bpp");
static const u16 sSinnohMortiEternaGym_Flowers_Frame1[] = INCGFX_U16("{base}/anim/flowers/1.png", ".4bpp");
static const u16 sSinnohMortiEternaGym_Flowers_Frame2[] = INCGFX_U16("{base}/anim/flowers/2.png", ".4bpp");

static const u16 *const sSinnohMortiEternaGym_Flowers[] = {{
    sSinnohMortiEternaGym_Flowers_Frame0,
    sSinnohMortiEternaGym_Flowers_Frame1,
    sSinnohMortiEternaGym_Flowers_Frame2,
    sSinnohMortiEternaGym_Flowers_Frame1,
}};

static void TilesetAnim_SinnohMortiEternaGym(u16 timer)
{{
    if (timer % 16 == 0)
        AppendTilesetAnimToBuffer(
            sSinnohMortiEternaGym_Flowers[(timer / 16) % ARRAY_COUNT(sSinnohMortiEternaGym_Flowers)],
            (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(512)),
            4 * TILE_SIZE_4BPP
        );
}}

void InitTilesetAnim_SinnohMortiEternaGym(void)
{{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = 256;
    sSecondaryTilesetAnimCallback = TilesetAnim_SinnohMortiEternaGym;
}}"""
        )

    if "InitTilesetAnim_Mauville" in requested_custom_callbacks:
        sections.append(
            """static void TilesetAnim_SinnohMortiMauville(u16 timer)
{
    TilesetAnim_Mauville(timer);
    if (HorizonM5_WindworksRotorEnabled() && timer % 8 == 0)
    {
        u16 firstTile;
        const u16 *pixels = HorizonM5_WindworksRotorFrame(timer / 8, &firstTile);
        AppendTilesetAnimToBuffer(pixels, (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(firstTile)), 4 * TILE_SIZE_4BPP);
    }
}

void InitTilesetAnim_SinnohMortiMauville(void)
{
    sSecondaryTilesetAnimCounter = sPrimaryTilesetAnimCounter;
    sSecondaryTilesetAnimCounterMax = sPrimaryTilesetAnimCounterMax;
    sSecondaryTilesetAnimCallback = TilesetAnim_SinnohMortiMauville;
}"""
        )

    return "#ifdef HORIZON_M5_WORLD\n\n" + "\n\n".join(sections) + "\n\n#endif // HORIZON_M5_WORLD\n"


def verify_placed_map_behaviors(
    morti_root: Path,
    manifest_info: dict,
    behavior_table: Mapping[int, int],
    valid_behaviors: Collection[int],
) -> dict:
    """Verify every metatile placed in any mapped Morti layout uses a valid non-scratch 1.17.2 behavior."""
    morti_root = Path(morti_root)
    tables = _parse_donor_tileset_tables(morti_root)
    raw_attrs_by_sym: dict[str, tuple[int, ...]] = {}
    for sym in (*manifest_info["primary_tilesets"], *manifest_info["secondary_tilesets"]):
        info = _resolve_donor_tileset_assets(tables, sym)
        raw_bytes = (morti_root / info["attributes_rel"]).read_bytes()
        raw_attrs_by_sym[sym] = tuple(val for (val,) in iter_unpack("<H", raw_bytes))

    placed_behaviors: set[int] = set()
    checked_cells = 0
    for horizon_name, meta in manifest_info["maps"].items():
        p_attrs = raw_attrs_by_sym[meta["primary_tileset"]]
        s_attrs = raw_attrs_by_sym[meta["secondary_tileset"]]
        for rel_key in ("blockdata_filepath", "border_filepath"):
            raw_cells = (morti_root / meta[rel_key]).read_bytes()
            for (word,) in iter_unpack("<H", raw_cells):
                mt = word & 0x3FF
                checked_cells += 1
                if mt < PRIMARY_METATILE_LIMIT:
                    if mt >= len(p_attrs):
                        raise ValueError(
                            f"{horizon_name} ({rel_key}): primary metatile {mt} >= {len(p_attrs)}"
                        )
                    attr = p_attrs[mt]
                else:
                    idx = mt - PRIMARY_METATILE_LIMIT
                    if idx >= len(s_attrs):
                        raise ValueError(
                            f"{horizon_name} ({rel_key}): secondary metatile {idx} >= {len(s_attrs)}"
                        )
                    attr = s_attrs[idx]
                beh = attr & 0xFF
                layer = (attr >> 12) & 0xF
                if attr in MORTI_UNUSED_SCRATCH_ATTRS:
                    raise ValueError(
                        f"{horizon_name} ({rel_key}): placed unreferenced scratch attr 0x{attr:04X} at metatile {mt}"
                    )
                if beh not in behavior_table or behavior_table[beh] not in valid_behaviors:
                    raise ValueError(
                        f"{horizon_name} ({rel_key}): placed invalid behavior 0x{beh:02X} at metatile {mt}"
                    )
                if layer not in VALID_EMERALD_LAYER_TYPES:
                    raise ValueError(
                        f"{horizon_name} ({rel_key}): placed invalid layer_type {layer} at metatile {mt}"
                    )
                placed_behaviors.add(behavior_table[beh])

    return {
        "checked_cells": checked_cells,
        "unique_placed_behaviors": sorted(placed_behaviors),
    }


def stage_morti_tilesets(tree: Path, morti_root: Path, manifest_info: dict) -> dict:
    """Stage all Morti Sinnoh primary/secondary tilesets and animations into ``tree``.

    Every staged tileset is strictly namespaced under ``data/tilesets/{primary,secondary}/morti_<name>``
    and ``gTileset_SinnohMorti*`` inside ``#ifdef HORIZON_M5_WORLD`` blocks so vanilla Hoenn
    and Kanto tilesets remain 100% untouched.
    """
    tree = Path(tree)
    morti_root = Path(morti_root)

    morti_mb_header = morti_root / "include" / "constants" / "metatile_behaviors.h"
    target_mb_header = tree / "include" / "constants" / "metatile_behaviors.h"
    if not morti_mb_header.is_file():
        raise FileNotFoundError(f"Missing Morti metatile behaviors header: {morti_mb_header}")
    if not target_mb_header.is_file():
        raise FileNotFoundError(f"Missing 1.17.2 metatile behaviors header: {target_mb_header}")

    behavior_table = verify_morti_behaviors(morti_mb_header, target_mb_header)
    valid_behaviors = set(load_metatile_behavior_names(target_mb_header).keys())
    verify_placed_map_behaviors(morti_root, manifest_info, behavior_table, valid_behaviors)

    anims_h = tree / "include" / "tileset_anims.h"
    if not anims_h.is_file():
        raise FileNotFoundError(f"Missing 1.17.2 tileset animation header: {anims_h}")
    anims_h_text = anims_h.read_text(encoding="utf-8")

    tables = _parse_donor_tileset_tables(morti_root)
    primary_list = sorted(manifest_info["primary_tilesets"])
    secondary_list = sorted(manifest_info["secondary_tilesets"])

    symbol_map: dict[str, str] = {}
    dir_map: dict[str, str] = {}
    callback_map: dict[str, str] = {}
    tileset_reports: dict[str, dict] = {}
    seen_stems: set[str] = set()
    seen_dirs: set[tuple[str, str]] = set()

    graphics_decls: list[str] = []
    metatiles_decls: list[str] = []
    headers_decls: list[str] = []
    extern_decls: list[str] = []
    requested_custom_callbacks: set[str] = set()
    reused_builtin_callbacks: set[str] = set()

    for role, symbols in (("primary", primary_list), ("secondary", secondary_list)):
        tile_limit = PRIMARY_TILE_LIMIT if role == "primary" else SECONDARY_TILE_LIMIT
        metatile_limit = PRIMARY_METATILE_LIMIT if role == "primary" else SECONDARY_METATILE_LIMIT
        required_pal_indices = (
            range(PRIMARY_PAL_COUNT)
            if role == "primary"
            else range(PRIMARY_PAL_COUNT, PRIMARY_PAL_COUNT + SECONDARY_PAL_COUNT)
        )

        for donor_symbol in symbols:
            info = _resolve_donor_tileset_assets(tables, donor_symbol)
            if info["is_secondary"] != (role == "secondary"):
                raise ValueError(
                    f"{donor_symbol}: role mismatch (expected isSecondary={role == 'secondary'})"
                )
            stem = morti_symbol_stem(donor_symbol)
            if stem in seen_stems:
                raise ValueError(f"Duplicate Morti tileset stem '{stem}' from '{donor_symbol}'")
            seen_stems.add(stem)

            morti_symbol = f"gTileset_{stem}"
            dir_name = info["dir_name"]
            dir_key = (role, dir_name)
            if dir_key in seen_dirs:
                raise ValueError(
                    f"Duplicate staged Morti tileset directory 'morti_{dir_name}' under '{role}'"
                )
            seen_dirs.add(dir_key)
            staged_rel_dir = f"data/tilesets/{role}/morti_{dir_name}"
            staged_dir = tree / staged_rel_dir
            staged_dir.mkdir(parents=True, exist_ok=True)

            # 1. Validate metatiles & tile references (Emerald 512/512)
            meta_src = morti_root / info["metatiles_rel"]
            meta_bytes = meta_src.read_bytes()
            if len(meta_bytes) == 0 or len(meta_bytes) % 16 != 0:
                raise ValueError(f"{donor_symbol}: invalid metatiles.bin byte length {len(meta_bytes)}")
            num_metatiles = len(meta_bytes) // 16
            if num_metatiles > metatile_limit:
                raise ValueError(
                    f"{donor_symbol}: {num_metatiles} metatiles exceeds {role} limit {metatile_limit}"
                )
            meta_words = [word for (word,) in iter_unpack("<H", meta_bytes)]
            for word in meta_words:
                tid = word & 0x3FF
                if tid >= PRIMARY_TILE_LIMIT + SECONDARY_TILE_LIMIT:
                    raise ValueError(f"{donor_symbol}: tile ref {tid} >= 1024")
                if role == "primary" and tid >= PRIMARY_TILE_LIMIT:
                    raise ValueError(
                        f"{donor_symbol}: primary metatile references tile {tid} >= {PRIMARY_TILE_LIMIT}"
                    )
            if role == "primary":
                local_refs = [word & 0x3FF for word in meta_words]
            else:
                local_refs = [
                    (word & 0x3FF) - PRIMARY_TILE_LIMIT
                    for word in meta_words
                    if (word & 0x3FF) >= PRIMARY_TILE_LIMIT
                ]
            max_local_ref = max(local_refs, default=0)
            if max_local_ref >= tile_limit:
                raise ValueError(
                    f"{donor_symbol}: metatile references local tile {max_local_ref} >= limit {tile_limit}"
                )
            (staged_dir / "metatiles.bin").write_bytes(meta_bytes)

            # 2. Validate & stage tiles.png (strict <= 512 tiles)
            png_src = morti_root / info["tiles_png_rel"]
            width, height, _, _ = _read_png_header(png_src)
            staged_tiles = (width // 8) * (height // 8)
            if staged_tiles > tile_limit:
                raise ValueError(
                    f"{donor_symbol}: tile count {staged_tiles} exceeds {role} limit {tile_limit}"
                )
            shutil.copy2(png_src, staged_dir / "tiles.png")

            # 3. Validate & stage 2-byte Emerald metatile_attributes.bin
            attr_src = morti_root / info["attributes_rel"]
            raw_attrs = attr_src.read_bytes()
            if len(raw_attrs) != num_metatiles * 2:
                raise ValueError(
                    f"{donor_symbol}: attribute length {len(raw_attrs)} != {num_metatiles * 2}"
                )
            validated_attrs = validate_emerald_metatile_attributes(
                raw_attrs,
                behavior_table=behavior_table,
                valid_behaviors=valid_behaviors,
                tileset_name=donor_symbol,
            )
            (staged_dir / "metatile_attributes.bin").write_bytes(validated_attrs)

            # 4. Validate & stage palettes 00..15.pal (6 primary 00..05 + 7 secondary 06..12)
            pal_dst_dir = staged_dir / "palettes"
            pal_dst_dir.mkdir(parents=True, exist_ok=True)
            donor_pal_rels = info["palettes_rel"]
            donor_pal_count = 0
            for slot in range(TOTAL_PAL_SLOTS):
                dst_pal = pal_dst_dir / f"{slot:02d}.pal"
                src_pal = morti_root / donor_pal_rels[slot] if slot < len(donor_pal_rels) else None
                if src_pal is not None and src_pal.is_file():
                    _stage_jasc_pal(src_pal, dst_pal)
                    donor_pal_count += 1
                else:
                    if slot in required_pal_indices:
                        raise FileNotFoundError(
                            f"{donor_symbol}: missing required {role} palette slot {slot:02d} ({src_pal})"
                        )
                    dst_pal.write_bytes(_BLANK_JASC_PAL)
                _validate_jasc_pal(dst_pal)

            # 5. Map & verify tileset animation callback
            donor_cb = info["callback"]
            if donor_cb and donor_cb != "NULL":
                if donor_cb in MORTI_CUSTOM_ANIM_CALLBACK_NAMES:
                    staged_cb = MORTI_CUSTOM_ANIM_CALLBACK_NAMES[donor_cb]
                    requested_custom_callbacks.add(donor_cb)
                    callback_map[donor_cb] = staged_cb
                elif donor_cb in MORTI_BUILTIN_1172_CALLBACKS:
                    if f"void {donor_cb}(void);" not in anims_h_text:
                        raise ValueError(
                            f"{donor_symbol}: built-in 1.17.2 callback '{donor_cb}' missing from {anims_h}"
                        )
                    staged_cb = donor_cb
                    reused_builtin_callbacks.add(donor_cb)
                    callback_map[donor_cb] = staged_cb
                else:
                    raise ValueError(f"{donor_symbol}: unmapped Morti animation callback '{donor_cb}'")
            else:
                staged_cb = "NULL"

            symbol_map[donor_symbol] = morti_symbol
            dir_map[donor_symbol] = staged_rel_dir

            # 6. Collect isolated C declarations (1.17.2 INCGFX_U32 .4bpp.fastSmol + 2-byte u16 attrs)
            pal_lines = "\n".join(
                f'    INCGFX_U16("{staged_rel_dir}/palettes/{i:02d}.pal", ".gbapal"),'
                for i in range(TOTAL_PAL_SLOTS)
            )
            graphics_decls.append(
                f'const u32 gTilesetTiles_{stem}[] = INCGFX_U32("{staged_rel_dir}/tiles.png", ".4bpp.fastSmol");\n'
                f"const u16 gTilesetPalettes_{stem}[][16] =\n{{\n{pal_lines}\n}};"
            )
            metatiles_decls.append(
                f'const u16 gMetatiles_{stem}[] = INCBIN_U16("{staged_rel_dir}/metatiles.bin");\n'
                f'const u16 gMetatileAttributes_{stem}[] = INCBIN_U16("{staged_rel_dir}/metatile_attributes.bin");'
            )
            headers_decls.append(
                f"const struct Tileset {morti_symbol} =\n{{\n"
                f"    .isCompressed = TRUE,\n"
                f"    .isSecondary = {'TRUE' if role == 'secondary' else 'FALSE'},\n"
                f"    .tiles = gTilesetTiles_{stem},\n"
                f"    .palettes = gTilesetPalettes_{stem},\n"
                f"    .metatiles = gMetatiles_{stem},\n"
                f"    .metatileAttributes = gMetatileAttributes_{stem},\n"
                f"    .callback = {staged_cb},\n}};"
            )
            extern_decls.append(f"extern const struct Tileset {morti_symbol};")

            tileset_reports[donor_symbol] = {
                "role": role,
                "morti_symbol": morti_symbol,
                "staged_dir": staged_rel_dir,
                "staged_tiles": staged_tiles,
                "metatiles": num_metatiles,
                "attribute_bytes": len(validated_attrs),
                "donor_palettes": donor_pal_count,
                "staged_palettes": TOTAL_PAL_SLOTS,
                "callback": staged_cb,
            }

    # 7. Stage custom animation PNG frames for Morti-specific callbacks (e.g. Eterna Gym flowers)
    staged_anim_frames = 0
    for donor_cb in sorted(requested_custom_callbacks):
        for (
            src_anim_rel,
            dst_role,
            dst_dir_name,
            anim_subdir,
            frame_count,
            expected_tiles,
        ) in _CUSTOM_ANIM_ASSET_SPECS[donor_cb]:
            src_anim_dir = morti_root / src_anim_rel
            dst_anim_dir = tree / "data" / "tilesets" / dst_role / dst_dir_name / "anim" / anim_subdir
            dst_anim_dir.mkdir(parents=True, exist_ok=True)
            for frame_idx in range(frame_count):
                src_frame = src_anim_dir / f"{frame_idx}.png"
                if not src_frame.is_file():
                    raise FileNotFoundError(f"Missing Morti animation frame: {src_frame}")
                fw, fh, _, _ = _read_png_header(src_frame)
                frame_tiles = (fw // 8) * (fh // 8)
                if frame_tiles != expected_tiles:
                    raise ValueError(
                        f"{src_frame}: expected {expected_tiles} tiles, got {frame_tiles}"
                    )
                shutil.copy2(src_frame, dst_anim_dir / f"{frame_idx}.png")
                staged_anim_frames += 1

    # 8. Append #ifdef HORIZON_M5_WORLD blocks without mutating any vanilla tileset
    def _append_guarded(rel_path: str, body: str) -> None:
        target = tree / rel_path
        existing = target.read_text(encoding="utf-8")
        target.write_text(
            existing.rstrip()
            + "\n\n#ifdef HORIZON_M5_WORLD\n\n"
            + body.strip()
            + "\n\n#endif // HORIZON_M5_WORLD\n",
            encoding="utf-8",
        )

    _append_guarded("src/data/tilesets/graphics.h", "\n\n".join(graphics_decls))
    _append_guarded("src/data/tilesets/metatiles.h", "\n\n".join(metatiles_decls))
    _append_guarded("src/data/tilesets/headers.h", "\n\n".join(headers_decls))

    tilesets_h = tree / "include" / "tilesets.h"
    if tilesets_h.is_file():
        _insert_before_include_guard_end(
            tilesets_h,
            "#ifdef HORIZON_M5_WORLD\n" + "\n".join(extern_decls) + "\n#endif // HORIZON_M5_WORLD",
        )

    if requested_custom_callbacks:
        anims_c_block = _build_morti_tileset_anims_c(requested_custom_callbacks, dir_map)
        anims_c = tree / "src" / "tileset_anims.c"
        anims_c.write_text(
            anims_c.read_text(encoding="utf-8").rstrip() + "\n\n" + anims_c_block,
            encoding="utf-8",
        )
        cb_decls = "\n".join(
            f"void {MORTI_CUSTOM_ANIM_CALLBACK_NAMES[cb]}(void);"
            for cb in sorted(requested_custom_callbacks)
        )
        _insert_before_include_guard_end(
            anims_h,
            "#ifdef HORIZON_M5_WORLD\n" + cb_decls + "\n#endif // HORIZON_M5_WORLD",
        )

    return {
        "primary_count": len(primary_list),
        "secondary_count": len(secondary_list),
        "total_tilesets": len(tileset_reports),
        "symbol_map": symbol_map,
        "dir_map": dir_map,
        "callback_map": callback_map,
        "custom_callbacks": sorted(MORTI_CUSTOM_ANIM_CALLBACK_NAMES[c] for c in requested_custom_callbacks),
        "reused_builtin_callbacks": sorted(reused_builtin_callbacks),
        "staged_anim_frames": staged_anim_frames,
        "tilesets": tileset_reports,
    }


# ---------------------------------------------------------------------------
# Milestone M5.5h Slice 2: Full 355-Map Sinnoh Native GBA Overhaul,
# Windworks 8-Phase Rotors, All 8 Gym Puzzles, Retained 21 Maps, Remapping
# & Single-Seed Global Elevation/Ice/Counter/BG/OBJ-Palette Validator
# ---------------------------------------------------------------------------

WINDWORKS_ROTOR_FIRST_SECONDARY_TILE = 508
WINDWORKS_ROTOR_FIRST_VRAM_TILE = PRIMARY_TILE_LIMIT + WINDWORKS_ROTOR_FIRST_SECONDARY_TILE  # 1020

# Exact (crop_x, crop_y, crop_w, crop_h) rectangles extracted from shared Morti maps
# so every split route, Old Chateau back room, and Hearthome Gym room is a standalone layout.
MORTI_LAYOUT_CROPS: dict[str, tuple[int, int, int, int]] = {
    "ROUTE_204_NORTH": (0, 0, 32, 31),
    "ROUTE_204_SOUTH": (0, 30, 32, 34),
    "ETERNA_FOREST_OUTSIDE": (0, 0, 44, 60),
    "ROUTE_205_NORTH": (44, 0, 36, 60),
    "OLD_CHATEAU_CORRIDOR": (0, 8, 38, 6),
    "OLD_CHATEAU_BACK_WEST_ROOM": (0, 0, 7, 8),
    "OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM": (7, 0, 7, 8),
    "OLD_CHATEAU_BACK_MIDDLE_ROOM": (14, 0, 11, 8),
    "OLD_CHATEAU_BACK_MIDDLE_EAST_ROOM": (25, 0, 7, 8),
    "OLD_CHATEAU_BACK_EAST_ROOM": (32, 0, 6, 8),
    "HEARTHOME_CITY_GYM_ENTRANCE_ROOM": (9, 16, 11, 9),
    "HEARTHOME_CITY_GYM_TRAINER_ROOM_1": (9, 0, 11, 9),
    "HEARTHOME_CITY_GYM_TRAINER_ROOM_2": (9, 0, 11, 9),
    "HEARTHOME_CITY_GYM_LEADER_ROOM": (9, 8, 11, 9),
}

_OPPOSITE_DIR: dict[str, str] = {
    "up": "down",
    "down": "up",
    "left": "right",
    "right": "left",
}

# Warp-triggering metatile behaviors in pokeemerald-expansion 1.17.2.
_WARP_BEHAVIOR_NAMES: frozenset[str] = frozenset(
    {
        "MB_NON_ANIMATED_DOOR",
        "MB_LADDER",
        "MB_EAST_ARROW_WARP",
        "MB_WEST_ARROW_WARP",
        "MB_NORTH_ARROW_WARP",
        "MB_SOUTH_ARROW_WARP",
        "MB_CRACKED_FLOOR_HOLE",
        "MB_AQUA_HIDEOUT_WARP",
        "MB_LAVARIDGE_GYM_B1F_WARP",
        "MB_ANIMATED_DOOR",
        "MB_UP_ESCALATOR",
        "MB_DOWN_ESCALATOR",
        "MB_WATER_DOOR",
        "MB_WATER_SOUTH_ARROW_WARP",
        "MB_DEEP_SOUTH_WARP",
        "MB_WARP_OR_BRIDGE",
        "MB_STAIRS_OUTSIDE_ABANDONED_SHIP",
        "MB_SHOAL_CAVE_ENTRANCE",
        "MB_LAVARIDGE_GYM_1F_WARP",
        "MB_NO_SURFACING",
        "MB_PACIFIDLOG_VERTICAL_LOG_TOP",
        "MB_MT_PYRE_HOLE",
        "MB_MOSSDEEP_GYM_WARP",
        "MB_SOOTOPOLIS_DEEP_WATER_WARP",
        "MB_UNION_ROOM_WARP",
        "MB_PETALBURG_GYM_DOOR",
        "MB_FALL_WARP",
        "MB_REGULAR_WARP",
    }
)

# These dry warps activate from the trigger tile. Animated doors can open from
# the adjacent tile, and water warps follow the engine's Surf and Dive rules.
_STEP_ON_WARP_BEHAVIOR_NAMES = frozenset(
    {
        "MB_NON_ANIMATED_DOOR",
        "MB_LADDER",
        "MB_EAST_ARROW_WARP",
        "MB_WEST_ARROW_WARP",
        "MB_NORTH_ARROW_WARP",
        "MB_SOUTH_ARROW_WARP",
        "MB_CRACKED_FLOOR_HOLE",
        "MB_AQUA_HIDEOUT_WARP",
        "MB_LAVARIDGE_GYM_B1F_WARP",
        "MB_UP_ESCALATOR",
        "MB_DOWN_ESCALATOR",
        "MB_STAIRS_OUTSIDE_ABANDONED_SHIP",
        "MB_SHOAL_CAVE_ENTRANCE",
        "MB_LAVARIDGE_GYM_1F_WARP",
        "MB_MT_PYRE_HOLE",
        "MB_MOSSDEEP_GYM_WARP",
        "MB_UNION_ROOM_WARP",
        "MB_FALL_WARP",
        "MB_REGULAR_WARP",
    }
)

# Gold-Master traversal fixes for the Morti layouts, in cropped map coordinates.
_MORTI_WARP_COLLISION_FIXES = {
    "ROUTE_204_NORTH": ((19, 24),),
    "GALACTIC_HQ_1F": ((21, 13),),
    "GALACTIC_HQ_2F": ((10, 10),),
    "GALACTIC_HQ_B1F": ((13, 2),),
}

_FALL_HOLE_BEHAVIOR_NAMES: frozenset[str] = frozenset(
    {
        "MB_MT_PYRE_HOLE",
        "MB_CRACKED_FLOOR_HOLE",
        "MB_FALL_WARP",
    }
)

_SURF_BEHAVIOR_NAMES: frozenset[str] = frozenset(
    {
        "MB_POND_WATER",
        "MB_INTERIOR_DEEP_WATER",
        "MB_DEEP_WATER",
        "MB_WATERFALL",
        "MB_SOOTOPOLIS_DEEP_WATER",
        "MB_OCEAN_WATER",
        "MB_PUDDLE",
        "MB_SHALLOW_WATER",
        "MB_WATER_DOOR",
        "MB_WATER_SOUTH_ARROW_WARP",
    }
)

# Building elevator specifications: elevator_map -> tuple of (floor_hname, door_x, door_y).
# VISTA_LIGHTHOUSE_ELEVATOR uses Morti's native doors on SunyshoreCity (59, 44) & VistaLighthouse (6, 7).
_BUILDING_ELEVATORS: dict[str, tuple[tuple[str, int, int], ...]] = {
    "JUBILIFE_TV_ELEVATOR": (
        ("JUBILIFE_TV_1F", 14, 2),
        ("JUBILIFE_TV_2F", 14, 2),
        ("JUBILIFE_TV_3F", 14, 2),
        ("JUBILIFE_TV_4F", 14, 2),
    ),
    "HEARTHOME_CITY_SOUTHEAST_HOUSE_ELEVATOR": (
        ("HEARTHOME_CITY_SOUTHEAST_HOUSE_1F", 11, 1),
        ("HEARTHOME_CITY_SOUTHEAST_HOUSE_2F", 11, 1),
    ),
    "HEARTHOME_CITY_NORTHEAST_HOUSE_ELEVATOR": (
        ("HEARTHOME_CITY_NORTHEAST_HOUSE_1F", 11, 1),
        ("HEARTHOME_CITY_NORTHEAST_HOUSE_2F", 11, 1),
    ),
    "VEILSTONE_STORE_ELEVATOR": (
        ("VEILSTONE_STORE_B1F", 7, 2),
        ("VEILSTONE_STORE_1F", 7, 2),
        ("VEILSTONE_STORE_2F", 7, 2),
        ("VEILSTONE_STORE_3F", 7, 2),
        ("VEILSTONE_STORE_4F", 7, 2),
        ("VEILSTONE_STORE_5F", 7, 2),
    ),
    "VISTA_LIGHTHOUSE_ELEVATOR": (
        ("VISTA_LIGHTHOUSE", 6, 7),
        ("SUNYSHORE_CITY", 59, 44),
    ),
}

# Retained Pokemon League elevator/hallway transition chain:
# (from_map, from_warp_coords, retained_map, to_map, to_arrival_warp_idx)
_LEAGUE_CHAIN: tuple[tuple[str, str, str], ...] = (
    ("POKEMON_LEAGUE_NORTH_POKECENTER_1F", "POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM", "POKEMON_LEAGUE_AARON_ROOM"),
    ("POKEMON_LEAGUE_AARON_ROOM", "POKEMON_LEAGUE_ELEVATOR_TO_BERTHA_ROOM", "POKEMON_LEAGUE_BERTHA_ROOM"),
    ("POKEMON_LEAGUE_BERTHA_ROOM", "POKEMON_LEAGUE_ELEVATOR_TO_FLINT_ROOM", "POKEMON_LEAGUE_FLINT_ROOM"),
    ("POKEMON_LEAGUE_FLINT_ROOM", "POKEMON_LEAGUE_ELEVATOR_TO_LUCIAN_ROOM", "POKEMON_LEAGUE_LUCIAN_ROOM"),
    ("POKEMON_LEAGUE_LUCIAN_ROOM", "POKEMON_LEAGUE_ELEVATOR_TO_CHAMPION_ROOM", "POKEMON_LEAGUE_CHAMPION_ROOM"),
    ("POKEMON_LEAGUE_CHAMPION_ROOM", "POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME", "POKEMON_LEAGUE_HALL_OF_FAME"),
)

# Explicit verified Morti local coordinates for key Sinnoh story, gym, league, and landmark actors.
# Every explicit entry is strictly validated (fails loudly on invalid/unreachable coords).
SINNOH_ACTOR_EXPLICIT_COORDS: dict[tuple[str, str], tuple[int, int]] = {
    # Twinleaf & Opening
    ("TwinleafTown_GuestHouse_2F", "HorizonM3_TwinleafBarry"): (5, 3),
    ("TwinleafTown_GuestHouse_1F", "HorizonM3_Host"): (2, 3),
    ("TwinleafTown_RivalHouse_1F", "HorizonM3_TwinleafBarry"): (5, 4),
    ("SandgemTown_RowansLab", "HorizonM3_Rowan"): (6, 4),
    ("SandgemTown_RowansLab", "HorizonSinnoh_RowanDebrief"): (8, 4),
    ("SandgemTown_Mart", "HorizonM3_Clerk"): (1, 3),
    # Canalave Harbor & Iron Island ferry
    ("CANALAVE_CITY", "HorizonSinnoh_IronBoat"): (13, 46),
    ("IRON_ISLAND", "HorizonSinnoh_CanalaveBoat"): (3, 22),
    ("IRON_ISLAND", "HorizonSinnoh_GiftStrength"): (5, 21),
    ("ROUTE_210_SOUTH", "HorizonSinnoh_OldCharm"): (26, 63),
    # Pin both story actors. Otherwise the donor iterator assigns Barry’s
    # former square on the gym doorstep to the following Galactic grunt.
    ("PASTORIA_CITY", "HorizonSinnoh_BarryPastoria"): (14, 27),
    ("PASTORIA_CITY", "HorizonSinnoh_MarshBomb"): (36, 9),
    # All 8 Gym Leaders & Gym Puzzle Actors
    ("OREBURGH_CITY_GYM", "HorizonSinnoh_LeaderRoark"): (6, 5),
    ("OREBURGH_CITY_GYM", "HorizonSinnoh_TerraceTrainer0"): (3, 8),
    ("OREBURGH_CITY_GYM", "HorizonSinnoh_TerraceTrainer1"): (9, 8),
    ("ETERNA_CITY_GYM", "HorizonSinnoh_LeaderGardenia"): (6, 4),
    ("ETERNA_CITY_GYM", "HorizonSinnoh_ClockTrainer0"): (3, 11),
    ("ETERNA_CITY_GYM", "HorizonSinnoh_ClockTrainer1"): (9, 10),
    ("ETERNA_CITY_GYM", "HorizonSinnoh_ClockTrainer2"): (9, 15),
    ("HEARTHOME_CITY_GYM_LEADER_ROOM", "HorizonSinnoh_LeaderFantina"): (5, 3),
    ("VEILSTONE_CITY_GYM", "HorizonSinnoh_LeaderMaylene"): (4, 3),
    ("VEILSTONE_CITY_GYM", "HorizonSinnoh_Bag0"): (8, 16),
    ("VEILSTONE_CITY_GYM", "HorizonSinnoh_Bag1"): (11, 16),
    ("PASTORIA_CITY_GYM", "HorizonSinnoh_LeaderWake"): (8, 5),
    ("CANALAVE_CITY_GYM", "HorizonSinnoh_LeaderByron"): (2, 2),
    ("SNOWPOINT_CITY_GYM", "HorizonSinnoh_LeaderCandice"): (8, 2),
    ("SUNYSHORE_CITY_GYM_ROOM_3", "HorizonSinnoh_LeaderVolkner"): (5, 2),
    # Pokemon League
    ("POKEMON_LEAGUE_NORTH_POKECENTER_1F", "HorizonSinnoh_LeagueEntry"): (10, 3),
    ("POKEMON_LEAGUE_NORTH_POKECENTER_1F", "HorizonSinnoh_BarryLeague"): (8, 5),
    ("POKEMON_LEAGUE_AARON_ROOM", "HorizonSinnoh_LeagueAaron"): (6, 6),
    ("POKEMON_LEAGUE_BERTHA_ROOM", "HorizonSinnoh_LeagueBertha"): (6, 6),
    ("POKEMON_LEAGUE_FLINT_ROOM", "HorizonSinnoh_LeagueFlint"): (6, 6),
    ("POKEMON_LEAGUE_LUCIAN_ROOM", "HorizonSinnoh_LeagueLucian"): (6, 6),
    ("POKEMON_LEAGUE_CHAMPION_ROOM", "HorizonSinnoh_LeagueCynthia"): (6, 6),
    ("POKEMON_LEAGUE_HALL_OF_FAME", "HorizonSinnoh_HallOfFame"): (7, 6),
    # Spear Pillar & Sendoff Spring climax
    # Keep BoundDialga/BoundPalkia on the summit altar (y=7) and SpearTag/SpearBarry at y=22 so
    # Dialga+Palkia (64x64 each) stay outside the tag-battle OBJ VRAM window (avoids FldEff_PokeballTrail overflow).
    ("SPEAR_PILLAR", "HorizonSinnoh_SpearBarry"): (13, 22),
    ("SPEAR_PILLAR", "HorizonSinnoh_BoundDialga"): (12, 7),
    ("SPEAR_PILLAR", "HorizonSinnoh_BoundPalkia"): (16, 7),
    ("SPEAR_PILLAR_DISTORTED", "HorizonSinnoh_SpearCynthia"): (13, 18),
    ("SPEAR_PILLAR_DISTORTED", "HorizonSinnoh_GiratinaIntervention"): (15, 18),
    ("SENDOFF_SPRING", "HorizonSinnoh_SpringCynthia"): (22, 12),
    # Vista Lighthouse
    ("VISTA_LIGHTHOUSE", "HorizonSinnoh_LighthouseVolkner"): (7, 3),
}

# Explicit coordinates for multi-actor pairs sharing one script name on a single map.
SINNOH_SHARED_SCRIPT_COORDS: dict[tuple[str, str], list[tuple[int, int]]] = {
    ("SPEAR_PILLAR", "HorizonSinnoh_SummitGrunts"): [(13, 32), (15, 32)],
    ("SPEAR_PILLAR", "HorizonSinnoh_SpearTag"): [(14, 22), (15, 22)],
}

# Explicit verified Morti coordinates for Sinnoh bg_events.
SINNOH_BG_EXPLICIT_COORDS: dict[tuple[str, str], tuple[int, int]] = {
    ("TwinleafTown_GuestHouse_2F", "HorizonM3_Report"): (4, 1),
    ("HEARTHOME_CITY_GYM_ENTRANCE_ROOM", "HorizonSinnoh_Lamp0"): (5, 5),
    ("HEARTHOME_CITY_GYM_TRAINER_ROOM_1", "HorizonSinnoh_Lamp1"): (5, 5),
    ("HEARTHOME_CITY_GYM_TRAINER_ROOM_2", "HorizonSinnoh_Lamp2"): (5, 5),
    ("HEARTHOME_CITY_GYM_LEADER_ROOM", "HorizonSinnoh_Lamp3"): (5, 5),
    ("PASTORIA_CITY_GYM", "HorizonSinnoh_Water0"): (3, 16),
    ("PASTORIA_CITY_GYM", "HorizonSinnoh_Water1"): (9, 11),
    ("PASTORIA_CITY_GYM", "HorizonSinnoh_Water2"): (14, 9),
    ("SUNYSHORE_CITY_GYM_ROOM_1", "HorizonSinnoh_Gear0"): (5, 16),
    ("SUNYSHORE_CITY_GYM_ROOM_2", "HorizonSinnoh_Gear1"): (5, 16),
    ("SUNYSHORE_CITY_GYM_ROOM_3", "HorizonSinnoh_Gear2"): (5, 16),
}

_GYM_MAP_SPECS: tuple[tuple[str, int, int], ...] = (
    ("OREBURGH_CITY_GYM", 0, 0),
    ("ETERNA_CITY_GYM", 1, 0),
    ("HEARTHOME_CITY_GYM_ENTRANCE_ROOM", 2, 0),
    ("HEARTHOME_CITY_GYM_TRAINER_ROOM_1", 2, 1),
    ("HEARTHOME_CITY_GYM_TRAINER_ROOM_2", 2, 2),
    ("HEARTHOME_CITY_GYM_LEADER_ROOM", 2, 3),
    ("VEILSTONE_CITY_GYM", 3, 0),
    ("PASTORIA_CITY_GYM", 4, 0),
    ("CANALAVE_CITY_GYM", 5, 0),
    ("SNOWPOINT_CITY_GYM", 6, 0),
    ("SUNYSHORE_CITY_GYM_ROOM_1", 7, 0),
    ("SUNYSHORE_CITY_GYM_ROOM_2", 7, 1),
    ("SUNYSHORE_CITY_GYM_ROOM_3", 7, 2),
)


def sinnoh_horizon_dir_name(horizon_name: str) -> str:
    """Return the staged ``data/maps/<dir>`` directory name for a Horizon Sinnoh map."""
    return f"Sinnoh_{horizon_name}"


def crop_morti_blockdata(
    raw: bytes,
    src_width: int,
    src_height: int,
    crop_x: int,
    crop_y: int,
    crop_w: int,
    crop_h: int,
) -> bytes:
    """Crop a ``src_width x src_height`` u16 Emerald ``map.bin`` grid to ``(crop_x, crop_y, crop_w, crop_h)``."""
    expected = src_width * src_height * 2
    if len(raw) != expected:
        raise ValueError(f"Expected {expected} bytes for {src_width}x{src_height} map.bin, got {len(raw)}")
    if crop_x < 0 or crop_y < 0 or crop_w <= 0 or crop_h <= 0:
        raise ValueError(f"Invalid crop rectangle ({crop_x}, {crop_y}, {crop_w}, {crop_h})")
    if crop_x + crop_w > src_width or crop_y + crop_h > src_height:
        raise ValueError(
            f"Crop rectangle ({crop_x}, {crop_y}, {crop_w}, {crop_h}) exceeds {src_width}x{src_height}"
        )
    out = bytearray(crop_w * crop_h * 2)
    row_bytes = crop_w * 2
    for row in range(crop_h):
        src_off = ((crop_y + row) * src_width + crop_x) * 2
        dst_off = row * row_bytes
        out[dst_off : dst_off + row_bytes] = raw[src_off : src_off + row_bytes]
    return bytes(out)


def _write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _replace_once_text(path: Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        raise ValueError(f"{path}: expected 1 occurrence of {old!r}, found {text.count(old)}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def _read_u16_grid(path: Path, width: int, height: int) -> list[int]:
    cells = [v for (v,) in iter_unpack("<H", path.read_bytes())]
    if len(cells) != width * height:
        raise ValueError(f"{path}: expected {width * height} cells, got {len(cells)}")
    return cells


def _write_u16_grid(path: Path, cells: list[int]) -> None:
    path.write_bytes(pack(f"<{len(cells)}H", *cells))


def _load_emerald_ts_behaviors(tree: Path, staged_dir_rel: str) -> list[int]:
    raw = (tree / staged_dir_rel / "metatile_attributes.bin").read_bytes()
    return [v & 0xFF for (v,) in iter_unpack("<H", raw)]


def _clone_emerald_secondary_metatile(
    tree: Path,
    sec_dir_rel: str,
    source_metatile_id: int,
    pri_dir_rel: str,
    new_behavior_id: int,
    layer_type_override: int | None = None,
    used_metatiles: Collection[int] | None = None,
) -> int:
    """Allocate a cloned 2-byte Emerald metatile with ``new_behavior_id`` in a staged Morti secondary tileset.

    Appends when ``cur_count < SECONDARY_METATILE_LIMIT``; otherwise reuses an unreferenced
    all-zero blank secondary slot (strictly verified against ``used_metatiles``).
    """
    sec_dir = tree / sec_dir_rel
    sec_meta_path = sec_dir / "metatiles.bin"
    sec_attr_path = sec_dir / "metatile_attributes.bin"
    sec_meta = bytearray(sec_meta_path.read_bytes())
    sec_attr = bytearray(sec_attr_path.read_bytes())

    cur_count = len(sec_meta) // 16
    if len(sec_attr) != cur_count * 2:
        raise ValueError(f"{sec_dir_rel}: Emerald attribute byte count mismatch ({len(sec_attr)} vs {cur_count * 2})")

    if source_metatile_id < PRIMARY_METATILE_LIMIT:
        pri_dir = tree / pri_dir_rel
        src_meta_bytes = (pri_dir / "metatiles.bin").read_bytes()
        src_attr_bytes = (pri_dir / "metatile_attributes.bin").read_bytes()
        src_idx = source_metatile_id
    else:
        src_meta_bytes = bytes(sec_meta)
        src_attr_bytes = bytes(sec_attr)
        src_idx = source_metatile_id - PRIMARY_METATILE_LIMIT

    tile_chunk = src_meta_bytes[src_idx * 16 : (src_idx + 1) * 16]
    if len(tile_chunk) != 16:
        raise ValueError(f"Source metatile {source_metatile_id} out of bounds for {sec_dir_rel}")
    (src_attr_val,) = unpack_from("<H", src_attr_bytes, src_idx * 2)
    layer = ((src_attr_val >> 12) & 0xF) if layer_type_override is None else (layer_type_override & 0x3)
    if layer not in VALID_EMERALD_LAYER_TYPES:
        layer = 0
    new_attr_val = (new_behavior_id & 0xFF) | (layer << 12)

    if cur_count < SECONDARY_METATILE_LIMIT:
        sec_meta.extend(tile_chunk)
        sec_attr.extend(pack("<H", new_attr_val))
        sec_meta_path.write_bytes(bytes(sec_meta))
        sec_attr_path.write_bytes(bytes(sec_attr))
        return PRIMARY_METATILE_LIMIT + cur_count

    if used_metatiles is not None:
        used_set = set(used_metatiles)
        # Prefer all-zero blank unreferenced slots first, then any unreferenced slot
        for require_blank in (True, False):
            for slot in range(cur_count - 1, -1, -1):
                mt_id = PRIMARY_METATILE_LIMIT + slot
                if mt_id in used_set:
                    continue
                if require_blank and not (
                    sec_meta[slot * 16 : (slot + 1) * 16] == b"\x00" * 16
                    and unpack_from("<H", sec_attr, slot * 2)[0] == 0
                ):
                    continue
                sec_meta[slot * 16 : (slot + 1) * 16] = tile_chunk
                sec_attr[slot * 2 : (slot + 1) * 2] = pack("<H", new_attr_val)
                sec_meta_path.write_bytes(bytes(sec_meta))
                sec_attr_path.write_bytes(bytes(sec_attr))
                return mt_id

    raise ValueError(
        f"{sec_dir_rel}: no free or unreferenced secondary metatile slots ({cur_count}/{SECONDARY_METATILE_LIMIT})"
    )


def _generate_windworks_rotor_frames() -> tuple[tuple[bytes, bytes, bytes, bytes], ...]:
    """Generate 8 evenly spaced 16x16 3-blade rotor frames in Morti General palette 0 indices.

    Palette 0 indices in Morti's gTileset_General:
    0=transparent, 1=white highlight, 2=bright silver, 4=cool steel, 7=dark outline, 9=cyan hub.
    """
    from PIL import Image, ImageDraw

    frames: list[tuple[bytes, bytes, bytes, bytes]] = []
    quadrants = ((0, 0), (8, 0), (0, 8), (8, 8))
    for frame in range(8):
        img = Image.new("P", (16, 16), 0)
        d = ImageDraw.Draw(img)
        for blade in range(3):
            angle = 2.0 * pi * (frame / 24.0 + blade / 3.0) - pi / 2.0
            dx, dy = cos(angle), sin(angle)
            nx, ny = -dy, dx
            pts = tuple(
                (round(7.5 + r * dx + w * nx), round(7.5 + r * dy + w * ny))
                for r, w in ((1.0, -1.0), (6.0, -1.0), (7.5, 0.0), (6.5, 1.0), (2.0, 2.0))
            )
            d.polygon(pts, fill=2, outline=7)
            d.line((pts[0], pts[1], pts[2]), fill=1)
        d.ellipse((6, 6, 9, 9), fill=9, outline=7)
        d.point((7, 7), fill=1)
        frames.append(tuple(img.crop((qx, qy, qx + 8, qy + 8)).tobytes() for qx, qy in quadrants))
    return tuple(frames)


def _install_morti_windworks_rotors(tree: Path, mauville_dir_rel: str) -> dict:
    """Install 8-phase Valley Windworks rotors into tiles 508..511 (VRAM 1020..1023) of morti_mauville."""
    from PIL import Image

    mauville_dir = tree / mauville_dir_rel
    png_path = mauville_dir / "tiles.png"
    meta_path = mauville_dir / "metatiles.bin"
    frames = _generate_windworks_rotor_frames()

    with Image.open(png_path) as img:
        if img.mode != "P":
            raise ValueError(f"{png_path}: expected indexed mode 'P', got {img.mode}")
        tiles_per_row = img.width // 8
        total_tiles = tiles_per_row * (img.height // 8)
        if WINDWORKS_ROTOR_FIRST_SECONDARY_TILE + 4 > total_tiles:
            raise ValueError(
                f"{png_path}: tile range {WINDWORKS_ROTOR_FIRST_SECONDARY_TILE}..{WINDWORKS_ROTOR_FIRST_SECONDARY_TILE + 3} "
                f"exceeds total tiles {total_tiles}"
            )
        out_img = img.copy()
        for offset, tile_bytes in enumerate(frames[0]):
            tidx = WINDWORKS_ROTOR_FIRST_SECONDARY_TILE + offset
            tx = (tidx % tiles_per_row) * 8
            ty = (tidx // tiles_per_row) * 8
            existing = out_img.crop((tx, ty, tx + 8, ty + 8))
            if any(px != 0 for px in existing.getdata()):
                raise ValueError(f"{png_path}: secondary tile {tidx} is not blank")
            tile_img = Image.frombytes("P", (8, 8), tile_bytes)
            out_img.paste(tile_img, (tx, ty))
        out_img.save(png_path)

    # Patch Morti's ValleyWindworks-exclusive windmill hub metatiles (868, 873, 900) to use
    # VRAM tiles 1020..1023 (palette 0) on the top layer, and clear static blade leftovers on
    # surrounding blade-only metatiles so ONLY the 8-phase rotor spins cleanly on every tower.
    meta_words = list(v for (v,) in iter_unpack("<H", meta_path.read_bytes()))
    referenced_before = {w & 0x3FF for w in meta_words}
    for vram_tid in range(WINDWORKS_ROTOR_FIRST_VRAM_TILE, WINDWORKS_ROTOR_FIRST_VRAM_TILE + 4):
        if vram_tid in referenced_before:
            raise ValueError(f"{meta_path}: VRAM tile {vram_tid} is already referenced")

    hub_mts = (868, 873, 900)
    for mt in hub_mts:
        base = (mt - PRIMARY_METATILE_LIMIT) * 8
        for q in range(4):
            meta_words[base + 4 + q] = WINDWORKS_ROTOR_FIRST_VRAM_TILE + q  # palette 0

    static_blade_mts = (859, 864, 867, 869, 871, 872, 874, 875, 880, 886, 899, 901, 910)
    for mt in static_blade_mts:
        base = (mt - PRIMARY_METATILE_LIMIT) * 8
        for q in range(4):
            meta_words[base + 4 + q] = 0

    meta_path.write_bytes(pack(f"<{len(meta_words)}H", *meta_words))

    lines = [
        "/* Generated by sinnoh_morti_m5.py during M5.5h staging. */",
        f"#define HORIZON_M5_WINDWORKS_FIRST_TILE {WINDWORKS_ROTOR_FIRST_VRAM_TILE}",
        "static const u16 sWindworksRotorFrames[][64] = {",
    ]
    for frame in frames:
        lines.append("    {")
        for tile in frame:
            packed = [sum(tile[i + j] << (4 * j) for j in range(4)) for i in range(0, 64, 4)]
            lines.append("        " + ", ".join(f"0x{value:04x}" for value in packed) + ",")
        lines.append("    },")
    lines.append("};")
    (tree / "include" / "horizon_gba_m5_windworks.h").write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "first_secondary_tile": WINDWORKS_ROTOR_FIRST_SECONDARY_TILE,
        "first_vram_tile": WINDWORKS_ROTOR_FIRST_VRAM_TILE,
        "frames": len(frames),
        "hub_metatiles": list(hub_mts),
    }


def _grid_behavior(cells: list[int], width: int, x: int, y: int, pri_behs: list[int], sec_behs: list[int]) -> int:
    mt = cells[y * width + x] & 0x3FF
    if mt < PRIMARY_METATILE_LIMIT:
        return pri_behs[mt] if mt < len(pri_behs) else 0
    idx = mt - PRIMARY_METATILE_LIMIT
    return sec_behs[idx] if idx < len(sec_behs) else 0


def _grid_collision(cells: list[int], width: int, x: int, y: int) -> int:
    return (cells[y * width + x] >> 10) & 0x3


def _fix_morti_warp_collision(hname: str, cells: list[int], width: int) -> None:
    for x, y in _MORTI_WARP_COLLISION_FIXES.get(hname, ()):
        cells[y * width + x] &= ~0x0C00  # Preserve the metatile and elevation.


def _grid_elevation(cells: list[int], width: int, x: int, y: int) -> int:
    return (cells[y * width + x] >> 12) & 0xF


def _elevations_compatible(e1: int, e2: int) -> bool:
    return e1 == 0 or e2 == 0 or e1 == e2


def _tile_elevations_compatible(e1: int, e2: int) -> bool:
    return e1 in (0, 15) or e2 in (0, 15) or e1 == e2


def _counter_actor_accessible(
    ox: int,
    oy: int,
    obj_elev: int,
    reach: set[tuple[int, int]],
    cells: list[int],
    width: int,
    height: int,
    pri_behs: list[int],
    sec_behs: list[int],
    counter_beh: int,
    *,
    forbidden: Collection[tuple[int, int]] = (),
) -> bool:
    forbidden_set = set(forbidden)
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        nx, ny = ox + dx, oy + dy
        if 0 <= nx < width and 0 <= ny < height:
            if (nx, ny) in reach and (nx, ny) not in forbidden_set:
                if _elevations_compatible(obj_elev, _grid_elevation(cells, width, nx, ny)):
                    return True
            mx, my = ox + 2 * dx, oy + 2 * dy
            if (
                0 <= mx < width
                and 0 <= my < height
                and (mx, my) in reach
                and (mx, my) not in forbidden_set
                and _grid_behavior(cells, width, nx, ny, pri_behs, sec_behs) == counter_beh
                and _elevations_compatible(obj_elev, _grid_elevation(cells, width, mx, my))
            ):
                return True
    return False


def _bfs_walkable(
    cells: list[int],
    width: int,
    height: int,
    starts: Iterable[tuple[int, int]],
    *,
    blocked: Collection[tuple[int, int]] = (),
    warp_coords: Collection[tuple[int, int]] = (),
    allow_surf_behs: Collection[int] = (),
    pri_behs: list[int] | None = None,
    sec_behs: list[int] | None = None,
    enforce_elevation: bool = True,
    ice_beh: int | None = None,
    ledge_behs: Mapping[tuple[int, int], int] | None = None,
    rock_climb_beh: int | None = None,
) -> set[tuple[int, int]]:
    blocked_set = set(blocked)
    warp_set = set(warp_coords)
    surf_set = set(allow_surf_behs)
    seen: set[tuple[int, int]] = set()
    q: deque[tuple[int, int]] = deque()
    for sx, sy in starts:
        if 0 <= sx < width and 0 <= sy < height and (sx, sy) not in seen:
            seen.add((sx, sy))
            q.append((sx, sy))

    def tile_beh(tx: int, ty: int) -> int:
        if pri_behs is None or sec_behs is None:
            return 0
        return _grid_behavior(cells, width, tx, ty, pri_behs, sec_behs)

    def can_step(fx: int, fy: int, tx: int, ty: int) -> bool:
        if not (0 <= tx < width and 0 <= ty < height):
            return False
        pt = (tx, ty)
        if pt in blocked_set:
            return False
        coll = _grid_collision(cells, width, tx, ty)
        t_beh = tile_beh(tx, ty)
        f_beh = tile_beh(fx, fy)
        is_special = (bool(surf_set) and (t_beh in surf_set or f_beh in surf_set)) or (
            rock_climb_beh is not None and (t_beh == rock_climb_beh or f_beh == rock_climb_beh)
        )
        if coll != 0 and pt not in warp_set and not is_special:
            return False
        if enforce_elevation and not is_special:
            fe = _grid_elevation(cells, width, fx, fy)
            te = _grid_elevation(cells, width, tx, ty)
            if not _tile_elevations_compatible(fe, te):
                return False
        return True

    while q:
        x, y = q.popleft()
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < width and 0 <= ny < height):
                continue
            if can_step(x, y, nx, ny):
                cx, cy = nx, ny
                if ice_beh is not None and pri_behs is not None and sec_behs is not None:
                    while tile_beh(cx, cy) == ice_beh and (cx, cy) not in warp_set:
                        nnx, nny = cx + dx, cy + dy
                        if not can_step(cx, cy, nnx, nny):
                            break
                        cx, cy = nnx, nny
                if (cx, cy) not in seen:
                    seen.add((cx, cy))
                    q.append((cx, cy))
            elif (
                ledge_behs
                and pri_behs is not None
                and sec_behs is not None
                and (dx, dy) in ledge_behs
                and tile_beh(nx, ny) == ledge_behs[(dx, dy)]
            ):
                jx, jy = nx + dx, ny + dy
                if (
                    0 <= jx < width
                    and 0 <= jy < height
                    and (jx, jy) not in seen
                    and (jx, jy) not in blocked_set
                    and (_grid_collision(cells, width, jx, jy) == 0 or (jx, jy) in warp_set)
                ):
                    seen.add((jx, jy))
                    q.append((jx, jy))
    return seen


def _find_nearest_open_tile(
    cells: list[int],
    width: int,
    height: int,
    target: tuple[int, int],
    reachable: set[tuple[int, int]],
    forbidden: set[tuple[int, int]],
    *,
    surf_behs: set[int] | None = None,
    pri_behs: list[int] | None = None,
    sec_behs: list[int] | None = None,
    rock_climb_beh: int | None = None,
) -> tuple[int, int]:
    tx, ty = target
    candidates: list[tuple[int, int, int]] = []
    for y in range(height):
        for x in range(width):
            pt = (x, y)
            if pt in forbidden or pt not in reachable:
                continue
            if _grid_collision(cells, width, x, y) != 0:
                continue
            if pri_behs is not None and sec_behs is not None:
                beh = _grid_behavior(cells, width, x, y, pri_behs, sec_behs)
                if surf_behs and beh in surf_behs:
                    continue
                if rock_climb_beh is not None and beh == rock_climb_beh:
                    continue
            te = _grid_elevation(cells, width, x, y)
            obj_elev = te if te != 0 else 3
            if not any(
                0 <= x + dx < width
                and 0 <= y + dy < height
                and (x + dx, y + dy) in reachable
                and (x + dx, y + dy) not in forbidden
                and _elevations_compatible(obj_elev, _grid_elevation(cells, width, x + dx, y + dy))
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
            ):
                continue
            candidates.append((abs(x - tx) + abs(y - ty), y, x))
    if not candidates:
        raise ValueError(f"No valid open tile found near {target} in {width}x{height} grid")
    candidates.sort()
    _, y, x = candidates[0]
    return (x, y)


def _locate_morti_donor_repo(root: Path) -> Path:
    if __package__ and "." in __package__:
        from ..gba_build import private_paths
    else:
        from gba_build import private_paths
    lock = json.loads((root / "config" / "gba-engine.lock.json").read_text(encoding="utf-8"))
    upstream, _ = private_paths(root, lock["base_engine"])
    donor = upstream.parent / "sinnoh-pokeemerald-expansion"
    if not donor.is_dir():
        raise FileNotFoundError(f"Missing pinned sinnoh-pokeemerald-expansion checkout at {donor}")
    return donor


def _resolve_old_chateau_2f_room(x: int, y: int) -> str:
    if y >= 8:
        return "OLD_CHATEAU_CORRIDOR"
    if x < 7:
        return "OLD_CHATEAU_BACK_WEST_ROOM"
    if x < 14:
        return "OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM"
    if x < 25:
        return "OLD_CHATEAU_BACK_MIDDLE_ROOM"
    if x < 32:
        return "OLD_CHATEAU_BACK_MIDDLE_EAST_ROOM"
    return "OLD_CHATEAU_BACK_EAST_ROOM"


def _prepare_morti_gym_layout(
    hname: str,
    cells: list[int],
    w: int,
    h: int,
    *,
    snowpoint_ice_mt: int,
    hearthome_warp_mt: int,
) -> None:
    """Prepare native Morti Gym base geometry so all 8 Sinnoh Gym puzzles work cleanly on M5."""
    if hname == "ETERNA_CITY_GYM":
        # Ensure doorway (6,8) and central clock plaza around (6,12) are open floral floor (mt=550).
        for x, y in ((6, 8), (6, 11), (5, 12), (6, 12), (7, 12), (6, 13)):
            cells[y * w + x] = 0x3000 | 550
    elif hname in (
        "HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
        "HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
        "HEARTHOME_CITY_GYM_TRAINER_ROOM_2",
        "HEARTHOME_CITY_GYM_LEADER_ROOM",
    ):
        # Clean 11x9 Hearthome Gym room interior: walls on perimeter (x=0,10, y=0,1,8),
        # open floor (mt=514) across x=1..9, y=2..7, cloned cross-map warp pads (hearthome_warp_mt,
        # MB_AQUA_HIDEOUT_WARP — loads destination object_events like Fantina AND lands in-place
        # on (5,7) without stepping south into the wall!) & exit (mt=518).
        for y in range(2, 8):
            for x in range(1, 10):
                cells[y * w + x] = 0x3000 | 514
        if hname == "HEARTHOME_CITY_GYM_ENTRANCE_ROOM":
            for wx in (3, 5, 7):
                cells[2 * w + wx] = 0x3000 | hearthome_warp_mt
            cells[7 * w + 5] = 0x3000 | 518
        elif hname == "HEARTHOME_CITY_GYM_LEADER_ROOM":
            cells[7 * w + 5] = 0x3000 | hearthome_warp_mt
        else:
            for wx in (3, 5, 7):
                cells[2 * w + wx] = 0x3000 | hearthome_warp_mt
            cells[7 * w + 5] = 0x3000 | hearthome_warp_mt
    elif hname == "VEILSTONE_CITY_GYM":
        # Open the two vertical punching-bag lanes (x=8, x=11, y=8..17) and clean approach/exit
        # connectors using native gTileset_SinnohMortiDewfordGym floor (mt=521, elev=3, coll=0).
        for y in range(8, 19):
            for x in (8, 11):
                cells[y * w + x] = 0x3000 | 521
        for y in (17, 18, 22):
            for x in range(5, 13):
                cells[y * w + x] = 0x3000 | 521
        for y in range(18, 23):
            cells[y * w + 11] = 0x3000 | 521
            cells[y * w + 12] = 0x3000 | 521
        for y in range(6, 9):
            for x in (8, 9, 10, 11, 12):
                if y != 8 or x in (8, 11):
                    cells[y * w + x] = 0x3000 | 521
        for x in range(4, 13):
            cells[5 * w + x] = 0x3000 | 521
    elif hname == "PASTORIA_CITY_GYM":
        # Ensure interior basin x=1..15, y=3..17 is clean walkable floor (mt=517, elev=3, coll=0)
        # so HorizonSinnoh_GymLoad paints the water terraces, bridge, and switches cleanly.
        for y in range(3, 18):
            for x in range(1, 16):
                cells[y * w + x] = 0x3000 | 517
    elif hname == "SNOWPOINT_CITY_GYM":
        # Keep Morti's SnowpointCity_Gym_1F snow/ice frame, carving clean snow launch zone (y=20..24),
        # two MB_ICE lanes at x=6 and x=10 (y=9..19), and snow passage north of (6,8)/(10,8) to Candice (8,2).
        for y in range(20, 25):
            for x in range(5, 12):
                cells[y * w + x] = 0x3000 | 574
        for y in range(6, 9):
            for x in range(5, 12):
                cells[y * w + x] = 0x3000 | 574
        for y in (4, 5):
            cells[y * w + 8] = 0x3000 | 574
        for x in (6, 10):
            cells[7 * w + (x - 1)] = 0x0400 | 586  # solid north rim above side bump tile (x-1,8)
            for y in range(9, 20):
                cells[y * w + x] = 0x3000 | snowpoint_ice_mt
    elif hname in (
        "SUNYSHORE_CITY_GYM_ROOM_1",
        "SUNYSHORE_CITY_GYM_ROOM_2",
        "SUNYSHORE_CITY_GYM_ROOM_3",
    ):
        # Clean 10x21 MauvilleGym room interior (mt=522 floor) for the rotating gear arena.
        for y in range(2, 20):
            for x in range(1, 9):
                cells[y * w + x] = 0x3000 | 522
        if hname in ("SUNYSHORE_CITY_GYM_ROOM_1", "SUNYSHORE_CITY_GYM_ROOM_2"):
            cells[2 * w + 4] = 0x3000 | 626  # native MB_NON_ANIMATED_DOOR forward warp


def _write_morti_gym_tiles_header(
    tree: Path,
    packed_by_hname: Mapping[str, int],
    *,
    snowpoint_ice_mt: int,
    hearthome_warp_mt: int,
) -> None:
    """Regenerate ``include/horizon_sinnoh_gym_tiles.h`` with native Morti Gym metatile IDs."""
    # Role order: G_FLOOR, G_WALL, G_ARM, G_WATER, G_BRIDGE, G_ICE, G_SNOW, G_BALL,
    #             G_TIRE, G_BAG, G_NODE, G_YELLOW, G_GREEN, G_BLUE, G_LAMP, G_SYMBOL
    gym_tile_palettes: dict[int, tuple[int, ...]] = {
        0: (535, 524, 557, 535, 557, 535, 535, 524, 524, 524, 563, 563, 563, 563, 563, 563),
        1: (550, 545, 517, 535, 516, 550, 550, 545, 535, 545, 520, 520, 520, 520, 520, 520),
        2: (514, 515, 522, 515, 520, 514, 514, 515, 523, 523, hearthome_warp_mt, 520, 520, 520, 540, hearthome_warp_mt),
        3: (521, 520, 528, 520, 513, 521, 521, 524, 524, 569, 513, 513, 513, 513, 513, 513),
        4: (517, 558, 524, 529, 562, 517, 517, 558, 558, 558, 542, 534, 519, 526, 542, 542),
        5: (514, 533, 519, 514, 517, 514, 514, 533, 533, 533, 524, 524, 524, 524, 524, 524),
        6: (574, 586, 574, 525, 574, snowpoint_ice_mt, 574, 580, 580, 580, 574, 574, 574, 574, 574, 574),
        7: (522, 531, 591, 526, 517, 522, 522, 526, 516, 526, 544, 544, 544, 544, 544, 544),
    }
    rows = []
    for hname, gym_idx, part_idx in _GYM_MAP_SPECS:
        tiles = gym_tile_palettes[gym_idx]
        rows.append(
            f"    {{0x{packed_by_hname[hname]:04X}, {gym_idx}, {part_idx}, {{{','.join(map(str, tiles))}}}}},"
        )
    (tree / "include" / "horizon_sinnoh_gym_tiles.h").write_text(
        "/* Generated by sinnoh_morti_m5.py from native Morti Gym tilesets. */\n"
        "static const struct SinnohGym sSinnohGyms[] = {\n"
        + "\n".join(rows)
        + "\n};\n",
        encoding="utf-8",
    )


_GYM_ROLE_FLOOR = 0
_GYM_ROLE_WALL = 1
_GYM_ROLE_ARM = 2
_GYM_ROLE_WATER = 3
_GYM_ROLE_BRIDGE = 4
_GYM_ROLE_ICE = 5
_GYM_ROLE_SNOW = 6
_GYM_ROLE_BALL = 7
_GYM_ROLE_TIRE = 8
_GYM_ROLE_BAG = 9
_GYM_ROLE_NODE = 10
_GYM_ROLE_YELLOW = 11
_GYM_ROLE_GREEN = 12
_GYM_ROLE_BLUE = 13
_GYM_ROLE_LAMP = 14
_GYM_ROLE_SYMBOL = 15

_GYM_HEADER_ROW_RE = re.compile(r"\{0x([0-9A-Fa-f]+),\s*(\d+),\s*(\d+),\s*\{([0-9,\s]+)\}\}")


def load_sinnoh_gym_tiles(header_path: Path) -> dict[tuple[int, int], tuple[int, ...]]:
    """Parse ``include/horizon_sinnoh_gym_tiles.h`` into ``{(gym_idx, part_idx): (16 metatile IDs)}``."""
    text = header_path.read_text(encoding="utf-8")
    out: dict[tuple[int, int], tuple[int, ...]] = {}
    for match in _GYM_HEADER_ROW_RE.finditer(text):
        gym_idx = int(match.group(2))
        part_idx = int(match.group(3))
        tiles = tuple(int(tok.strip()) for tok in match.group(4).split(",") if tok.strip())
        if len(tiles) != 16:
            raise ValueError(f"{header_path}: gym ({gym_idx},{part_idx}) expected 16 tiles, got {len(tiles)}")
        out[(gym_idx, part_idx)] = tiles
    return out


def simulate_morti_gym_load_overlay(
    gym_idx: int,
    part_idx: int,
    state: int | tuple[int, int],
    base_cells: list[int],
    width: int,
    height: int,
    tiles: tuple[int, ...],
) -> tuple[list[int], set[tuple[int, int]]]:
    """Mirror M5 ``HorizonSinnoh_GymLoad`` dynamic tile overlays for Gyms 1, 2, 3, 4, 6, 7."""
    cells = list(base_cells)
    dynamic_blockers: set[tuple[int, int]] = set()

    def gym_cell(x: int, y: int, role: int, solid: bool, elevation: int) -> None:
        if not (0 <= x < width and 0 <= y < height):
            raise ValueError(f"Gym {gym_idx} part {part_idx} overlay ({x},{y}) out of bounds ({width}x{height})")
        cells[y * width + x] = (tiles[role] & 0x3FF) | (0x400 if solid else 0) | ((elevation & 0xF) << 12)

    if gym_idx == 1:
        assert isinstance(state, int)
        gym_cell(6, 12, _GYM_ROLE_NODE, True, 3)
        for d, (dx, dy) in enumerate(((1, 0), (0, 1), (-1, 0), (0, -1))):
            gym_cell(6 + dx, 12 + dy, _GYM_ROLE_ARM if d == state else _GYM_ROLE_FLOOR, False, 3)
        gym_cell(6, 8, _GYM_ROLE_ARM if state == 3 else _GYM_ROLE_TIRE, state != 3, 3)
    elif gym_idx == 2:
        assert isinstance(state, int)
        for y in range(3, 7):
            for x in range(2, 9):
                gym_cell(x, y, _GYM_ROLE_FLOOR if state else _GYM_ROLE_WALL, False, 3)
        gym_cell(5, 5, _GYM_ROLE_LAMP, True, 3)
    elif gym_idx == 3:
        assert isinstance(state, tuple)
        for i, pos in enumerate(state):
            x = 11 if i else 8
            cleared = pos == 3
            gym_cell(x, 8, _GYM_ROLE_FLOOR if cleared else _GYM_ROLE_TIRE, not cleared, 3)
            for rail in range(10, 17):
                gym_cell(x, rail, _GYM_ROLE_ARM, False, 3)
            dynamic_blockers.add((x, 16 - 2 * pos))
    elif gym_idx == 4:
        assert isinstance(state, int)
        shore = 12 if state == 0 else (10 if state == 1 else 8)
        for y in range(8, 15):
            for x in range(1, 16):
                gym_cell(x, y, _GYM_ROLE_FLOOR if y < shore else _GYM_ROLE_WATER, y >= shore, 3 if y < shore else 1)
        bx = 3 if state == 0 else (8 if state == 1 else 13)
        for y in range(shore, 15):
            gym_cell(bx, y, _GYM_ROLE_NODE if (y == shore or y == 14) else _GYM_ROLE_BRIDGE, False, 3)
        for x in range(1, 16):
            gym_cell(x, 15, _GYM_ROLE_FLOOR, False, 3)
        gym_cell(3, 16, _GYM_ROLE_YELLOW, True, 3)
        gym_cell(9, 11, _GYM_ROLE_GREEN, True, 3)
        gym_cell(14, 9, _GYM_ROLE_BLUE, True, 3)
        gym_cell(8, 11, _GYM_ROLE_NODE, False, 3)
        gym_cell(13, 9, _GYM_ROLE_NODE, False, 3)
    elif gym_idx == 6:
        assert isinstance(state, tuple)
        for i, cleared in enumerate(state):
            x = 10 if i else 6
            gym_cell(x, 8, _GYM_ROLE_SNOW if cleared else _GYM_ROLE_BALL, not cleared, 3)
            for y in range(9, 20):
                gym_cell(x, y, _GYM_ROLE_ICE, False, 3)
    elif gym_idx == 7:
        assert isinstance(state, int)
        for y in range(8, 15):
            for x in range(1, 9):
                gym_cell(x, y, _GYM_ROLE_WATER, True, 1)
        for y in range(10, 13):
            for x in range(3, 6):
                gym_cell(x, y, _GYM_ROLE_TIRE, False, 3)
        for y in range(13, 16):
            gym_cell(5, y, _GYM_ROLE_BRIDGE, False, 15)
        exit_x = 4 if part_idx == 0 else (7 if part_idx == 1 else 1)
        if part_idx:
            for y in range(8, 11):
                gym_cell(exit_x, y, _GYM_ROLE_ARM, False, 15)
        for radius in (2, 3):
            if state == 0:
                gx, gy = 4, 11 + radius
            elif state == 1:
                gx, gy = 4, 11 - radius
            elif state == 2:
                gx, gy = 4 + radius, 11
            else:
                gx, gy = 4 - radius, 11
            gym_cell(gx, gy, _GYM_ROLE_BRIDGE if state >= 2 else _GYM_ROLE_ARM, False, 15)
        for x in range(1, 9):
            gym_cell(x, 7, _GYM_ROLE_WALL, True, 3)
        gym_cell(exit_x, 7, _GYM_ROLE_BRIDGE if state == part_idx + 1 else _GYM_ROLE_TIRE, state != part_idx + 1, 15)

    return cells, dynamic_blockers


def validate_sinnoh_morti_conversion(
    tree: Path,
    *,
    expected_map_ids: Mapping[str, str],
    staged_dir_by_symbol: Mapping[str, str],
    palette_budget: Mapping[str, int] | None = None,
    story_warp_alternates: Iterable[tuple[str, int, str, int]] = (),
    gym_tiles_override: Mapping[tuple[int, int], tuple[int, ...]] | None = None,
) -> dict:
    """Comprehensive build-time integrity & single-seed global reachability validator for all 355 Sinnoh maps."""
    tree = Path(tree)
    target_mb_names = load_metatile_behavior_names(tree / "include" / "constants" / "metatile_behaviors.h")
    name_to_id = {name: bid for bid, name in target_mb_names.items()}
    warp_beh_ids = {name_to_id[n] for n in _WARP_BEHAVIOR_NAMES if n in name_to_id}
    step_on_warp_beh_ids = {name_to_id[n] for n in _STEP_ON_WARP_BEHAVIOR_NAMES if n in name_to_id}
    hole_beh_ids = {name_to_id[n] for n in _FALL_HOLE_BEHAVIOR_NAMES if n in name_to_id}
    surf_beh_ids = {name_to_id[n] for n in _SURF_BEHAVIOR_NAMES if n in name_to_id}
    counter_beh = name_to_id["MB_COUNTER"]
    ice_beh = name_to_id.get("MB_ICE")
    rock_climb_beh = name_to_id.get("MB_ROCK_CLIMB")
    ledge_behs = {
        delta: name_to_id[bname]
        for delta, bname in (
            ((0, 1), "MB_JUMP_SOUTH"),
            ((0, -1), "MB_JUMP_NORTH"),
            ((1, 0), "MB_JUMP_EAST"),
            ((-1, 0), "MB_JUMP_WEST"),
        )
        if bname in name_to_id
    }

    layouts_data = json.loads((tree / "data" / "layouts" / "layouts.json").read_text(encoding="utf-8"))
    layouts_by_id = {l["id"]: l for l in layouts_data["layouts"] if isinstance(l, dict) and "id" in l}
    groups_data = json.loads((tree / "data" / "maps" / "map_groups.json").read_text(encoding="utf-8"))

    all_maps_by_id: dict[str, dict] = {}
    for gname in groups_data["group_order"]:
        for mdir in groups_data[gname]:
            mp = tree / "data" / "maps" / mdir / "map.json"
            if mp.is_file():
                mdata = json.loads(mp.read_text(encoding="utf-8"))
                all_maps_by_id[mdata["id"]] = mdata

    # Cache Emerald u16 behavior tables for every tileset referenced by Sinnoh maps
    ts_beh_cache: dict[str, list[int]] = {}
    metatiles_h = (tree / "src" / "data" / "tilesets" / "metatiles.h").read_text(encoding="utf-8")
    headers_h = (tree / "src" / "data" / "tilesets" / "headers.h").read_text(encoding="utf-8")
    attr_paths = dict(
        re.findall(r"\b(gMetatileAttributes_\w+)\s*\[[^\]]*\]\s*=\s*INCBIN_U(?:16|32)\(\"([^\"]+)\"\)", metatiles_h)
    )
    from .sinnoh_morti_map import _FIELD_RE, _TILESET_STRUCT_RE

    ts_attr_map: dict[str, str] = {}
    for match in _TILESET_STRUCT_RE.finditer(headers_h):
        sym, body = match.group(1), match.group(2)
        fields = {k: v.strip() for k, v in _FIELD_RE.findall(body)}
        asym = fields.get("metatileAttributes", "")
        if asym in attr_paths:
            ts_attr_map[sym] = attr_paths[asym]

    def get_behs(ts_sym: str) -> list[int]:
        if ts_sym not in ts_beh_cache:
            if ts_sym in staged_dir_by_symbol:
                ts_beh_cache[ts_sym] = _load_emerald_ts_behaviors(tree, staged_dir_by_symbol[ts_sym])
            else:
                rel = ts_attr_map.get(ts_sym)
                if not rel:
                    raise ValueError(f"Cannot resolve metatile_attributes for tileset {ts_sym}")
                raw = (tree / rel).read_bytes()
                ts_beh_cache[ts_sym] = [v & 0xFF for (v,) in iter_unpack("<H", raw)]
        return ts_beh_cache[ts_sym]

    sinnoh_maps: dict[str, dict] = {}
    sinnoh_grids: dict[str, tuple[int, int, list[int], list[int], list[int]]] = {}

    # 1. Verify all 355 Sinnoh maps exist with exact unchanged IDs and valid Emerald 512/512 layouts
    morti_swapped = 0
    retained_checked = 0
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        dname = sinnoh_horizon_dir_name(hname)
        mp = tree / "data" / "maps" / dname / "map.json"
        if not mp.is_file():
            raise ValueError(f"Missing converted Sinnoh map: {mp}")
        mdata = json.loads(mp.read_text(encoding="utf-8"))
        if mdata["id"] != expected_map_ids[hname]:
            raise ValueError(f"{hname}: map ID mutated ({mdata['id']} != {expected_map_ids[hname]})")
        layout = layouts_by_id[mdata["layout"]]
        raw_version = layout.get("layout_version")
        if raw_version not in (None, "emerald"):
            raise ValueError(f"{hname}: expected standard Emerald layout_version, got {raw_version!r}")
        if hname in RETAINED_HORIZON_SINNOH_MAPS:
            retained_checked += 1
        else:
            if not str(layout["primary_tileset"]).startswith("gTileset_SinnohMorti"):
                raise ValueError(f"{hname}: expected gTileset_SinnohMorti* primary, got {layout['primary_tileset']}")
            if not str(layout["secondary_tileset"]).startswith("gTileset_SinnohMorti"):
                raise ValueError(f"{hname}: expected gTileset_SinnohMorti* secondary, got {layout['secondary_tileset']}")
            morti_swapped += 1
        w, h = int(layout["width"]), int(layout["height"])
        cells = _read_u16_grid(tree / layout["blockdata_filepath"], w, h)
        pri_behs = get_behs(layout["primary_tileset"])
        sec_behs = get_behs(layout["secondary_tileset"])
        sinnoh_maps[hname] = mdata
        sinnoh_grids[hname] = (w, h, cells, pri_behs, sec_behs)

    sinnoh_id_to_hname = {m["id"]: hname for hname, m in sinnoh_maps.items()}

    # 2. Verify outdoor connection symmetry across ALL 355 Sinnoh maps
    checked_connections = 0
    for hname, mdata in sinnoh_maps.items():
        for conn in mdata.get("connections") or []:
            d = conn["direction"]
            off = int(conn["offset"])
            target_id = conn["map"]
            if target_id not in sinnoh_id_to_hname:
                raise ValueError(f"{hname}: connection points to unmapped map {target_id}")
            other_hname = sinnoh_id_to_hname[target_id]
            other_conns = sinnoh_maps[other_hname].get("connections") or []
            recip = [
                c
                for c in other_conns
                if c["map"] == mdata["id"] and c["direction"] == _OPPOSITE_DIR[d] and int(c["offset"]) == -off
            ]
            if not recip:
                raise ValueError(f"Asymmetric outdoor connection: {hname} {d}({off}) -> {other_hname}")
            checked_connections += 1

    # Pre-pass: collect destination-only fall-hole landing warps
    fall_hole_targets: set[tuple[str, int]] = set()
    for hname, mdata in sinnoh_maps.items():
        w, h, cells, pri_behs, sec_behs = sinnoh_grids[hname]
        for wp in mdata.get("warp_events") or []:
            wx, wy = int(wp["x"]), int(wp["y"])
            if 0 <= wx < w and 0 <= wy < h:
                beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs)
                if beh in hole_beh_ids:
                    dhn = sinnoh_id_to_hname.get(wp["dest_map"])
                    if dhn is not None and str(wp["dest_warp_id"]).isdigit():
                        fall_hole_targets.add((dhn, int(wp["dest_warp_id"])))

    # 3. Verify every warp across all 355 Sinnoh maps
    checked_warps = 0
    active_warps_by_map: dict[str, dict[tuple[int, int], list[tuple[str, int, int]]]] = {
        hname: {} for hname in sinnoh_maps
    }
    for hname, mdata in sinnoh_maps.items():
        w, h, cells, pri_behs, sec_behs = sinnoh_grids[hname]
        seen_warp_coords: set[tuple[int, int]] = set()
        for wi, wp in enumerate(mdata.get("warp_events") or []):
            wx, wy = int(wp["x"]), int(wp["y"])
            if not (0 <= wx < w and 0 <= wy < h):
                raise ValueError(f"{hname} warp[{wi}] ({wx},{wy}) out of bounds ({w}x{h})")
            if (wx, wy) in seen_warp_coords:
                raise ValueError(f"{hname} warp[{wi}] duplicates warp coordinates ({wx},{wy})")
            seen_warp_coords.add((wx, wy))
            beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs)
            coll = _grid_collision(cells, w, wx, wy)
            if coll != 0 and beh in step_on_warp_beh_ids:
                raise ValueError(
                    f"{hname} warp[{wi}] ({wx},{wy}) has collision {coll} on a step-on warp "
                    f"({target_mb_names[beh]})"
                )
            is_fall_landing = (hname, wi) in fall_hole_targets and coll == 0
            if beh not in warp_beh_ids and not is_fall_landing:
                raise ValueError(
                    f"{hname} warp[{wi}] ({wx},{wy}) sits on non-warp behavior 0x{beh:02X} "
                    f"({target_mb_names.get(beh, '?')})"
                )
            dest_id = wp["dest_map"]
            mossdeep_warp_beh = name_to_id.get("MB_MOSSDEEP_GYM_WARP")
            if mossdeep_warp_beh is not None and beh == mossdeep_warp_beh and dest_id != mdata["id"]:
                raise ValueError(
                    f"{hname} warp[{wi}] ({wx},{wy}) -> {dest_id} uses MB_MOSSDEEP_GYM_WARP on a cross-map warp "
                    "(DoMossdeepGymWarp sets SKIP_OBJECT_EVENT_LOAD and breaks destination object_events!)"
                )
            if dest_id == "MAP_DYNAMIC" and hname in _BUILDING_ELEVATORS:
                checked_warps += 1
                continue
            dest_idx = int(wp["dest_warp_id"])
            if dest_id not in all_maps_by_id:
                raise ValueError(f"{hname} warp[{wi}] targets unknown map {dest_id}")
            dest_map = all_maps_by_id[dest_id]
            dest_warps = dest_map.get("warp_events") or []
            if not (0 <= dest_idx < len(dest_warps)):
                raise ValueError(
                    f"{hname} warp[{wi}] targets invalid warp index {dest_idx} on {dest_id} (count={len(dest_warps)})"
                )
            if dest_id in sinnoh_id_to_hname:
                dhname = sinnoh_id_to_hname[dest_id]
                dw, dh, dcells, dpri, dsec = sinnoh_grids[dhname]
                dwp = dest_warps[dest_idx]
                dx, dy = int(dwp["x"]), int(dwp["y"])
                if not (0 <= dx < dw and 0 <= dy < dh):
                    raise ValueError(f"{hname} warp[{wi}] dest ({dx},{dy}) out of bounds on {dhname}")
                dbeh = _grid_behavior(dcells, dw, dx, dy, dpri, dsec)
                dcoll = _grid_collision(dcells, dw, dx, dy)
                if dcoll != 0 and dbeh not in warp_beh_ids and dbeh not in surf_beh_ids:
                    raise ValueError(f"{hname} warp[{wi}] lands on solid non-warp tile ({dx},{dy}) on {dhname}")
                if beh in warp_beh_ids:
                    active_warps_by_map[hname].setdefault((wx, wy), []).append((dhname, dx, dy))
            checked_warps += 1

    # Add dynamic transitions modeled by C/script hooks (state alternates, building elevators, Iron Island ferry)
    for src_h, src_wi, alt_h, alt_wi in story_warp_alternates:
        sw = sinnoh_maps[src_h]["warp_events"][src_wi]
        aw = sinnoh_maps[alt_h]["warp_events"][alt_wi]
        active_warps_by_map[src_h].setdefault((int(sw["x"]), int(sw["y"])), []).append(
            (alt_h, int(aw["x"]), int(aw["y"]))
        )
    for elev_h, floors in _BUILDING_ELEVATORS.items():
        ew0 = sinnoh_maps[elev_h]["warp_events"][0]
        ew_pt = (int(ew0["x"]), int(ew0["y"]))
        for fl_h, fx, fy in floors:
            active_warps_by_map[elev_h].setdefault(ew_pt, []).append((fl_h, fx, fy))

    # 4. Verify zero overlapping actors and zero actors blocking warps or standing on water
    checked_actors = 0
    for hname, mdata in sinnoh_maps.items():
        w, h, cells, pri_behs, sec_behs = sinnoh_grids[hname]
        warp_coords = {(int(wp["x"]), int(wp["y"])) for wp in mdata.get("warp_events") or []}
        seen_obj_coords: set[tuple[int, int]] = set()
        for oi, obj in enumerate(mdata.get("object_events") or []):
            ox, oy = int(obj["x"]), int(obj["y"])
            if not (0 <= ox < w and 0 <= oy < h):
                raise ValueError(f"{hname} object[{oi}] ({obj.get('script')}) at ({ox},{oy}) out of bounds ({w}x{h})")
            if (ox, oy) in seen_obj_coords:
                raise ValueError(f"{hname} object[{oi}] overlaps another actor at ({ox},{oy})")
            seen_obj_coords.add((ox, oy))
            if (ox, oy) in warp_coords:
                raise ValueError(f"{hname} object[{oi}] ({obj.get('script')}) blocks warp at ({ox},{oy})")
            obeh = _grid_behavior(cells, w, ox, oy, pri_behs, sec_behs)
            if obeh in surf_beh_ids:
                raise ValueError(f"{hname} object[{oi}] ({obj.get('script')}) stands on water tile ({ox},{oy})")
            checked_actors += 1

    # 5. TRUE single-seed global multi-map elevation-aware + MB_ICE + ledge + Surf + RockClimb BFS
    # seeded strictly from TwinleafTown_GuestHouse_2F (6, 7).
    reachable_tiles: dict[str, set[tuple[int, int]]] = {hname: set() for hname in sinnoh_maps}
    mq: deque[tuple[str, int, int]] = deque()

    def enqueue(hn: str, x: int, y: int) -> None:
        w, h, *_ = sinnoh_grids[hn]
        if 0 <= x < w and 0 <= y < h and (x, y) not in reachable_tiles[hn]:
            reachable_tiles[hn].add((x, y))
            mq.append((hn, x, y))

    enqueue("TwinleafTown_GuestHouse_2F", 6, 7)

    # Canalave <-> Iron Island ferry script edge (triggered by talking to Sailor Eldritch)
    iron_ferry_seeded = False
    canalave_sailor = (
        next(
            (
                (int(o["x"]), int(o["y"]))
                for o in sinnoh_maps["CANALAVE_CITY"]["object_events"]
                if o.get("script") == "HorizonSinnoh_IronBoat"
            ),
            None,
        )
        if "CANALAVE_CITY" in sinnoh_maps
        else None
    )

    while mq:
        hn, x, y = mq.popleft()
        w, h, cells, pri_behs, sec_behs = sinnoh_grids[hn]
        active_warps = active_warps_by_map[hn]
        cur_beh = _grid_behavior(cells, w, x, y, pri_behs, sec_behs)
        cur_elev = _grid_elevation(cells, w, x, y)

        if hn == "CANALAVE_CITY" and not iron_ferry_seeded and canalave_sailor is not None:
            if abs(x - canalave_sailor[0]) + abs(y - canalave_sailor[1]) == 1:
                iron_ferry_seeded = True
                enqueue("IRON_ISLAND", 4, 22)

        if (x, y) in active_warps:
            for dhn, dx, dy in active_warps[(x, y)]:
                enqueue(dhn, dx, dy)

        for conn in sinnoh_maps[hn].get("connections") or []:
            thn = sinnoh_id_to_hname.get(conn["map"])
            if thn is None:
                continue
            d = conn["direction"]
            off = int(conn["offset"])
            tw, th, tcells, tpri, tsec = sinnoh_grids[thn]
            target_pt: tuple[int, int] | None = None
            if d == "up" and y == 0:
                target_pt = (x - off, th - 1)
            elif d == "down" and y == h - 1:
                target_pt = (x - off, 0)
            elif d == "left" and x == 0:
                target_pt = (tw - 1, y - off)
            elif d == "right" and x == w - 1:
                target_pt = (0, y - off)
            if target_pt is not None:
                tx, ty = target_pt
                if 0 <= tx < tw and 0 <= ty < th:
                    tcoll = _grid_collision(tcells, tw, tx, ty)
                    tbeh = _grid_behavior(tcells, tw, tx, ty, tpri, tsec)
                    telev = _grid_elevation(tcells, tw, tx, ty)
                    is_surf = cur_beh in surf_beh_ids or tbeh in surf_beh_ids
                    if (tcoll == 0 or tbeh in surf_beh_ids) and (is_surf or _tile_elevations_compatible(cur_elev, telev)):
                        enqueue(thn, tx, ty)

        def can_step(fx: int, fy: int, tx: int, ty: int) -> bool:
            if not (0 <= tx < w and 0 <= ty < h):
                return False
            tcoll = _grid_collision(cells, w, tx, ty)
            tbeh = _grid_behavior(cells, w, tx, ty, pri_behs, sec_behs)
            fbeh = _grid_behavior(cells, w, fx, fy, pri_behs, sec_behs)
            is_special = (tbeh in surf_beh_ids or fbeh in surf_beh_ids) or (
                rock_climb_beh is not None and (tbeh == rock_climb_beh or fbeh == rock_climb_beh)
            )
            if tcoll != 0 and tbeh not in warp_beh_ids and not is_special:
                return False
            if not is_special:
                fe = _grid_elevation(cells, w, fx, fy)
                te = _grid_elevation(cells, w, tx, ty)
                if not _tile_elevations_compatible(fe, te):
                    return False
            return True

        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            if not (0 <= nx < w and 0 <= ny < h):
                continue
            if can_step(x, y, nx, ny):
                cx, cy = nx, ny
                if ice_beh is not None:
                    while (
                        _grid_behavior(cells, w, cx, cy, pri_behs, sec_behs) == ice_beh
                        and (cx, cy) not in active_warps
                    ):
                        nnx, nny = cx + dx, cy + dy
                        if not can_step(cx, cy, nnx, nny):
                            break
                        cx, cy = nnx, nny
                enqueue(hn, cx, cy)
            elif (dx, dy) in ledge_behs:
                if _grid_behavior(cells, w, nx, ny, pri_behs, sec_behs) == ledge_behs[(dx, dy)]:
                    jx, jy = nx + dx, ny + dy
                    if 0 <= jx < w and 0 <= jy < h:
                        jcoll = _grid_collision(cells, w, jx, jy)
                        jbeh = _grid_behavior(cells, w, jx, jy, pri_behs, sec_behs)
                        if jcoll == 0 or jbeh in warp_beh_ids or jbeh in surf_beh_ids:
                            enqueue(hn, jx, jy)

    unreachable_maps = sorted(hn for hn in EXPECTED_HORIZON_SINNOH_MAPS if not reachable_tiles[hn])
    if unreachable_maps:
        raise ValueError(
            f"Unreachable Sinnoh map(s) from TwinleafTown_GuestHouse_2F (global elevation+ice BFS): {unreachable_maps}"
        )

    # 6. Verify every actor across all 355 maps is reachable with compatible elevation & MB_COUNTER
    counter_scripts = {"HorizonSinnoh_Nurse", "HorizonSinnoh_Mart", "HorizonM3_Clerk", "HorizonSinnoh_Offline"}
    for hname, mdata in sinnoh_maps.items():
        w, h, cells, pri_behs, sec_behs = sinnoh_grids[hname]
        reach = reachable_tiles[hname]
        for obj in mdata.get("object_events") or []:
            ox, oy = int(obj["x"]), int(obj["y"])
            obj_elev = int(obj.get("elevation", 3))
            script = obj.get("script") or ""
            is_counter = script in counter_scripts
            if is_counter:
                accessible = _counter_actor_accessible(
                    ox, oy, obj_elev, reach, cells, w, h, pri_behs, sec_behs, counter_beh
                )
            else:
                accessible = any(
                    0 <= ox + dx < w
                    and 0 <= oy + dy < h
                    and (ox + dx, oy + dy) in reach
                    and _elevations_compatible(obj_elev, _grid_elevation(cells, w, ox + dx, oy + dy))
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                )
            if not accessible:
                raise ValueError(
                    f"{hname}: actor '{script}' at ({ox},{oy}) elev={obj_elev} is NOT reachable/interactable "
                    f"from global single-seed BFS"
                )

    # 7. Verify every bg_event and coord_event across all 355 maps
    checked_bg_events = 0
    checked_coord_events = 0
    for hname, mdata in sinnoh_maps.items():
        w, h, cells, pri_behs, sec_behs = sinnoh_grids[hname]
        reach = reachable_tiles[hname]
        for bi, bg in enumerate(mdata.get("bg_events") or []):
            bx, by = int(bg["x"]), int(bg["y"])
            bg_elev = int(bg.get("elevation", 0))
            if not (0 <= bx < w and 0 <= by < h):
                raise ValueError(f"{hname} bg_event[{bi}] ({bg.get('script')}) at ({bx},{by}) out of bounds")
            facing = bg.get("player_facing_dir", "BG_EVENT_PLAYER_FACING_ANY")
            if facing == "BG_EVENT_PLAYER_FACING_NORTH":
                stand_pts = [(bx, by + 1)]
            elif facing == "BG_EVENT_PLAYER_FACING_SOUTH":
                stand_pts = [(bx, by - 1)]
            elif facing == "BG_EVENT_PLAYER_FACING_EAST":
                stand_pts = [(bx - 1, by)]
            elif facing == "BG_EVENT_PLAYER_FACING_WEST":
                stand_pts = [(bx + 1, by)]
            else:
                stand_pts = [(bx, by + 1), (bx, by - 1), (bx - 1, by), (bx + 1, by)]
            interactable = any(
                0 <= sx < w
                and 0 <= sy < h
                and (sx, sy) in reach
                and _elevations_compatible(bg_elev, _grid_elevation(cells, w, sx, sy))
                for sx, sy in stand_pts
            )
            if not interactable:
                raise ValueError(
                    f"{hname} bg_event[{bi}] ({bg.get('script')}) at ({bx},{by}) facing={facing} "
                    f"elev={bg_elev} has no reachable interaction tile"
                )
            checked_bg_events += 1

        for ci, ce in enumerate(mdata.get("coord_events") or []):
            cx, cy = int(ce["x"]), int(ce["y"])
            ce_elev = int(ce.get("elevation", 0))
            if not (0 <= cx < w and 0 <= cy < h) or (cx, cy) not in reach:
                raise ValueError(f"{hname} coord_event[{ci}] at ({cx},{cy}) is not reachable")
            if not _elevations_compatible(ce_elev, _grid_elevation(cells, w, cx, cy)):
                raise ValueError(f"{hname} coord_event[{ci}] at ({cx},{cy}) elev={ce_elev} mismatches tile elevation")
            checked_coord_events += 1

    # 7b. Verify Snowpoint City Gym MB_ICE momentum lanes (x=6, x=10, y=9..19)
    if ice_beh is not None and "SNOWPOINT_CITY_GYM" in sinnoh_grids:
        sw, sh, scells, spri, ssec = sinnoh_grids["SNOWPOINT_CITY_GYM"]
        for lane_x in (6, 10):
            for lane_y in range(9, 20):
                if _grid_behavior(scells, sw, lane_x, lane_y, spri, ssec) != ice_beh:
                    raise ValueError(f"SNOWPOINT_CITY_GYM ({lane_x},{lane_y}) is not MB_ICE")
            if _grid_collision(scells, sw, lane_x, 20) != 0:
                raise ValueError(f"SNOWPOINT_CITY_GYM launch pad ({lane_x},20) is blocked")

    # 7c. Verify 0 Morti trainer/event scripts imported into Horizon Sinnoh maps
    allowed_script_prefixes = ("Horizon", "EventScript_", "Common_", "Sinnoh_")
    for hname, mdata in sinnoh_maps.items():
        for obj in mdata.get("object_events") or []:
            script = obj.get("script") or ""
            if script and script != "0x0" and not script.startswith(allowed_script_prefixes):
                raise ValueError(f"{hname}: unexpected non-Horizon/Morti object script '{script}'")

    # 7d. Simulate runtime M5 HorizonSinnoh_GymLoad overlays across all puzzle states for Gyms 1,2,3,4,6,7
    gym_overlay_states_verified = 0
    dynamic_gym_specs = [spec for spec in _GYM_MAP_SPECS if spec[1] in (1, 2, 3, 4, 6, 7) and spec[0] in sinnoh_maps]
    if dynamic_gym_specs:
        if gym_tiles_override is not None:
            gym_tiles = dict(gym_tiles_override)
        else:
            gym_header = tree / "include" / "horizon_sinnoh_gym_tiles.h"
            if not gym_header.is_file():
                raise ValueError(f"Missing generated gym tile table: {gym_header}")
            gym_tiles = load_sinnoh_gym_tiles(gym_header)

        gym_map_ids = {expected_map_ids[hn] for hn, _, _ in _GYM_MAP_SPECS if hn in expected_map_ids}
        leader_scripts = {
            1: "HorizonSinnoh_LeaderGardenia",
            2: "HorizonSinnoh_LeaderFantina",
            3: "HorizonSinnoh_LeaderMaylene",
            4: "HorizonSinnoh_LeaderWake",
            6: "HorizonSinnoh_LeaderCandice",
            7: "HorizonSinnoh_LeaderVolkner",
        }

        for hname, gym_idx, part_idx in dynamic_gym_specs:
            if (gym_idx, part_idx) not in gym_tiles:
                raise ValueError(f"{hname}: missing ({gym_idx},{part_idx}) entry in horizon_sinnoh_gym_tiles.h")
            tiles = gym_tiles[(gym_idx, part_idx)]
            mdata = sinnoh_maps[hname]
            w, h, base_cells, pri_behs, sec_behs = sinnoh_grids[hname]
            warps = mdata.get("warp_events") or []
            if not warps:
                raise ValueError(f"{hname}: dynamic gym map has no warp_events")
            warp_coords = {(int(wp["x"]), int(wp["y"])) for wp in warps}

            # Identify the room's exit/return warp (non-gym destination first, else south-most warp).
            exit_warp = next((wp for wp in warps if wp["dest_map"] not in gym_map_ids), None)
            if exit_warp is None:
                exit_warp = max(warps, key=lambda wp: int(wp["y"]))
            exit_pt = (int(exit_warp["x"]), int(exit_warp["y"]))

            # Static object blockers (excluding Veilstone's movable punching bags, placed dynamically per state).
            static_objs = {
                (int(o["x"]), int(o["y"]))
                for o in (mdata.get("object_events") or [])
                if o.get("script") not in ("HorizonSinnoh_Bag0", "HorizonSinnoh_Bag1")
            }
            leader_script = leader_scripts[gym_idx]
            leader_obj = next(
                (o for o in (mdata.get("object_events") or []) if o.get("script") == leader_script),
                None,
            )

            if gym_idx == 1:
                states: list[int | tuple[int, int]] = [0, 1, 2, 3]
            elif gym_idx == 2:
                states = [0, 1]
            elif gym_idx == 3:
                states = [(0, 0), (1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (3, 3)]
            elif gym_idx == 4:
                states = [0, 1, 2]
            elif gym_idx == 6:
                states = [(0, 0), (1, 0), (0, 1), (1, 1)]
            else:
                states = [0, 1, 2, 3]

            for st in states:
                sim_cells, dyn_blockers = simulate_morti_gym_load_overlay(
                    gym_idx, part_idx, st, base_cells, w, h, tiles
                )

                # (a) Every warp event on the room MUST retain a warp-triggering behavior after GymLoad!
                for wi, wp in enumerate(warps):
                    wx, wy = int(wp["x"]), int(wp["y"])
                    beh = _grid_behavior(sim_cells, w, wx, wy, pri_behs, sec_behs)
                    if beh not in warp_beh_ids:
                        raise ValueError(
                            f"{hname} (gym={gym_idx}, part={part_idx}, state={st}) warp[{wi}] ({wx},{wy}) "
                            f"overwritten with non-warp behavior 0x{beh:02X} ({target_mb_names.get(beh, '?')})"
                        )

                blocked_pts = static_objs | dyn_blockers
                reach = _bfs_walkable(
                    sim_cells,
                    w,
                    h,
                    [exit_pt],
                    blocked=blocked_pts,
                    warp_coords=warp_coords,
                    allow_surf_behs=(),
                    pri_behs=pri_behs,
                    sec_behs=sec_behs,
                    enforce_elevation=True,
                    ice_beh=ice_beh,
                )

                # Collect required switch / puzzle approach tiles for this state
                required_approaches: list[tuple[str, list[tuple[int, int]]]] = []
                if gym_idx == 2:
                    required_approaches.append(("lamp", [(5, 6), (4, 5), (6, 5), (5, 4)]))
                    if part_idx < 3:
                        for fwx in (3, 5, 7):
                            required_approaches.append((f"forward_warp({fwx},2)", [(fwx, 2)]))
                elif gym_idx == 3:
                    assert isinstance(st, tuple)
                    for i, pos in enumerate(st):
                        if pos < 3:
                            bx = 11 if i else 8
                            required_approaches.append((f"bag{i}", [(bx, 16 - 2 * pos + 1)]))
                elif gym_idx == 4:
                    required_approaches.append(("yellow_switch", [(3, 17)]))
                    if st == 0:
                        required_approaches.append(("green_switch", [(8, 11)]))
                    elif st == 1:
                        required_approaches.append(("blue_switch", [(13, 9)]))
                elif gym_idx == 6:
                    required_approaches.append(("ice_launch_west", [(6, 20)]))
                    required_approaches.append(("ice_launch_east", [(10, 20)]))
                elif gym_idx == 7:
                    required_approaches.append(("gear_switch", [(5, 17), (4, 16), (6, 16)]))
                    if part_idx < 2 and st == part_idx + 1:
                        required_approaches.append(("forward_door", [(4, 2)]))

                # (b) Every switch / puzzle approach tile MUST be reachable and able to return to exit warp
                for label, pts in required_approaches:
                    hit = next((pt for pt in pts if pt in reach), None)
                    if hit is None:
                        raise ValueError(
                            f"{hname} (gym={gym_idx}, part={part_idx}, state={st}): "
                            f"{label} approach {pts} not reachable under runtime GymLoad overlay"
                        )
                    back_reach = _bfs_walkable(
                        sim_cells,
                        w,
                        h,
                        [hit],
                        blocked=blocked_pts,
                        warp_coords=warp_coords,
                        allow_surf_behs=(),
                        pri_behs=pri_behs,
                        sec_behs=sec_behs,
                        enforce_elevation=True,
                        ice_beh=ice_beh,
                    )
                    if exit_pt not in back_reach:
                        raise ValueError(
                            f"{hname} (gym={gym_idx}, part={part_idx}, state={st}): "
                            f"exit warp {exit_pt} not reachable back from {label} at {hit}"
                        )

                # (c) In unlocked state, Gym Leader interaction tile MUST be reachable (and returnable to exit)
                is_unlocked = (
                    (gym_idx == 1 and st == 3)
                    or (gym_idx == 2 and part_idx == 3 and st == 1)
                    or (gym_idx == 3 and st == (3, 3))
                    or (gym_idx == 4 and st == 2)
                    or (gym_idx == 6 and st == (1, 1))
                    or (gym_idx == 7 and part_idx == 2 and st == 3)
                )
                if is_unlocked and leader_obj is not None:
                    lx, ly = int(leader_obj["x"]), int(leader_obj["y"])
                    l_elev = int(leader_obj.get("elevation", 3))
                    l_hit = next(
                        (
                            (lx + dx, ly + dy)
                            for dx, dy in ((0, 1), (-1, 0), (1, 0), (0, -1))
                            if 0 <= lx + dx < w
                            and 0 <= ly + dy < h
                            and (lx + dx, ly + dy) in reach
                            and _elevations_compatible(l_elev, _grid_elevation(sim_cells, w, lx + dx, ly + dy))
                        ),
                        None,
                    )
                    if l_hit is None:
                        raise ValueError(
                            f"{hname} (gym={gym_idx}, part={part_idx}, state={st}): "
                            f"Gym Leader '{leader_script}' at ({lx},{ly}) not reachable in unlocked state"
                        )
                    leader_back = _bfs_walkable(
                        sim_cells,
                        w,
                        h,
                        [l_hit],
                        blocked=blocked_pts,
                        warp_coords=warp_coords,
                        allow_surf_behs=(),
                        pri_behs=pri_behs,
                        sec_behs=sec_behs,
                        enforce_elevation=True,
                        ice_beh=ice_beh,
                    )
                    if exit_pt not in leader_back:
                        raise ValueError(
                            f"{hname} (gym={gym_idx}, part={part_idx}, state={st}): "
                            f"exit warp {exit_pt} not reachable back from Gym Leader '{leader_script}' at {l_hit}"
                        )

                gym_overlay_states_verified += 1

    # 8. Verify OBJ palette budget <= 14/16 when provided
    max_obj_pals = 0
    if palette_budget is not None:
        for mid, count in palette_budget.items():
            max_obj_pals = max(max_obj_pals, count)
            if count > 14:
                raise ValueError(f"{mid}: OBJ palette count {count} exceeds 14/16 limit")

    return {
        "maps_verified": len(sinnoh_maps),
        "morti_layouts_verified": morti_swapped,
        "retained_maps_verified": retained_checked,
        "maps_reachable": len(EXPECTED_HORIZON_SINNOH_MAPS),
        "connections_verified": checked_connections,
        "warps_verified": checked_warps,
        "fall_hole_landings_verified": len(fall_hole_targets),
        "actors_verified": checked_actors,
        "bg_events_verified": checked_bg_events,
        "coord_events_verified": checked_coord_events,
        "gym_overlay_states_verified": gym_overlay_states_verified,
        "max_obj_palettes": max_obj_pals,
    }


def convert_sinnoh_morti(tree: Path, *, morti_root: Path | None = None) -> dict:
    """Replace 334 Horizon Sinnoh maps with native Emerald 512/512 Morti layouts while retaining 21 Horizon maps.

    - Preserves all 355 save-stable ``MAP_SINNOH_*`` IDs and group slots unchanged.
    - Retains all 21 ``RETAINED_HORIZON_SINNOH_MAPS`` (9 Distortion World stages,
      ``CANALAVE_HARBOR``, 5 building elevators, 6 League elevators/HoF hallways).
    - Preserves 8-phase Valley Windworks rotors in VRAM 1020..1023 (secondary 508..511)
      with ``InitTilesetAnim_SinnohMortiMauville`` chaining Mauville flowers + rotors.
    - Preserves all 8 ordered 2D Sinnoh Gym puzzles (13 maps) with native Morti Gym tilesets.
    - Preserves 100% of Horizon's regional Gen 1-4 wild encounters, trainers, 24 Platinum NPC
      sprites, Cynthia, Barry, Looker, Riley, Cheryl, and 53 Pokémon actors.
    - Runs build-time single-seed global reachability, symmetry, warp, actor, bg_event,
      and OBJ-palette integrity validation across all 355 maps.
    """
    tree = Path(tree)
    if morti_root is None:
        donor = _locate_morti_donor_repo(_REPO_ROOT)
        with tempfile.TemporaryDirectory(prefix="horizon-m5-sinnoh-morti-") as work:
            archived = extract_morti_archive(donor, MORTI_COMMIT, Path(work), required_morti_paths())
            return convert_sinnoh_morti(tree, morti_root=archived)

    morti_root = Path(morti_root)
    manifest_info = validate_manifest(morti_root)
    # M9.4b shares this lava bank between Route 227 and the Stark exterior.
    manifest_info["secondary_tilesets"] = sorted({*manifest_info["secondary_tilesets"], "gTileset_Lavaridge"})
    tileset_report = stage_morti_tilesets(tree, morti_root, manifest_info)
    symbol_map = tileset_report["symbol_map"]
    dir_map = tileset_report["dir_map"]
    staged_dir_by_symbol = {symbol_map[donor]: rel for donor, rel in dir_map.items()}

    # Install 8-phase Windworks rotors into gTileset_SinnohMortiMauville secondary tiles 508..511 (VRAM 1020..1023)
    windworks_report = _install_morti_windworks_rotors(tree, dir_map["gTileset_Mauville"])

    # Normalize Morti's shiny Hall of Fame marble floor in gTileset_SinnohMortiCableClub
    # (exclusively used by POKEMON_LEAGUE_HALL_OF_FAME) from accidental MB_ICE (0x20) -> MB_NORMAL (0x00).
    cable_attr_path = tree / dir_map["gTileset_CableClub"] / "metatile_attributes.bin"
    cable_attrs = [
        (val & 0xFF00) if (val & 0xFF) == 0x20 else val
        for (val,) in iter_unpack("<H", cable_attr_path.read_bytes())
    ]
    cable_attr_path.write_bytes(pack(f"<{len(cable_attrs)}H", *cable_attrs))

    target_mb_names = load_metatile_behavior_names(tree / "include" / "constants" / "metatile_behaviors.h")
    mb_id = {name: bid for bid, name in target_mb_names.items()}
    warp_beh_ids = {mb_id[n] for n in _WARP_BEHAVIOR_NAMES if n in mb_id}
    hole_beh_ids = {mb_id[n] for n in _FALL_HOLE_BEHAVIOR_NAMES if n in mb_id}
    surf_beh_ids = {mb_id[n] for n in _SURF_BEHAVIOR_NAMES if n in mb_id}
    counter_beh = mb_id["MB_COUNTER"]
    ice_beh = mb_id.get("MB_ICE")
    rock_climb_beh = mb_id.get("MB_ROCK_CLIMB")
    ledge_behs = {
        delta: mb_id[bname]
        for delta, bname in (
            ((0, 1), "MB_JUMP_SOUTH"),
            ((0, -1), "MB_JUMP_NORTH"),
            ((1, 0), "MB_JUMP_EAST"),
            ((-1, 0), "MB_JUMP_WEST"),
        )
        if bname in mb_id
    }

    # Load staged layouts.json, map_groups.json (for packed IDs), and all 355 existing Sinnoh map.json files
    layouts_path = tree / "data" / "layouts" / "layouts.json"
    layouts_json = json.loads(layouts_path.read_text(encoding="utf-8"))
    layouts_by_id = {
        entry["id"]: entry for entry in layouts_json["layouts"] if isinstance(entry, dict) and "id" in entry
    }
    groups_json = json.loads((tree / "data" / "maps" / "map_groups.json").read_text(encoding="utf-8"))
    packed_by_hname: dict[str, int] = {}
    for gi, gname in enumerate(groups_json["group_order"]):
        for mi, mdir in enumerate(groups_json[gname]):
            if mdir.startswith("Sinnoh_"):
                packed_by_hname[mdir.removeprefix("Sinnoh_")] = (gi << 8) | mi

    hz_maps: dict[str, dict] = {}
    hz_paths: dict[str, Path] = {}
    expected_map_ids: dict[str, str] = {}
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        dname = sinnoh_horizon_dir_name(hname)
        mp = tree / "data" / "maps" / dname / "map.json"
        mdata = json.loads(mp.read_text(encoding="utf-8"))
        hz_maps[hname] = mdata
        hz_paths[hname] = mp
        expected_map_ids[hname] = mdata["id"]

    # Ensure Veilstone Gym Bag0 & Bag1 occupy localIds 1 and 2 (matching HorizonSinnoh_GymLoad case 3)
    veil_objs = hz_maps["VEILSTONE_CITY_GYM"].get("object_events") or []
    bag0 = [o for o in veil_objs if o.get("script") == "HorizonSinnoh_Bag0"]
    bag1 = [o for o in veil_objs if o.get("script") == "HorizonSinnoh_Bag1"]
    other_veil = [o for o in veil_objs if o.get("script") not in ("HorizonSinnoh_Bag0", "HorizonSinnoh_Bag1")]
    if len(bag0) == 1 and len(bag1) == 1:
        hz_maps["VEILSTONE_CITY_GYM"]["object_events"] = [*bag0, *bag1, *other_veil]

    # Load all 318 unique Morti donor map.json files
    morti_maps_by_dir: dict[str, dict] = {}
    morti_id_to_hnames: dict[str, list[str]] = {}
    for hname, mdir in SINNOH_MORTI_MAPS.items():
        if mdir not in morti_maps_by_dir:
            morti_maps_by_dir[mdir] = json.loads(
                (morti_root / "data" / "maps" / mdir / "map.json").read_text(encoding="utf-8")
            )
        mid = morti_maps_by_dir[mdir]["id"]
        morti_id_to_hnames.setdefault(mid, []).append(hname)

    # Precompute all metatile IDs placed across mapped Morti layouts per secondary tileset
    # so cloning into 512/512 tilesets strictly reuses only unreferenced blank slots.
    used_mts_by_sec: dict[str, set[int]] = {}
    for meta in manifest_info["maps"].values():
        sec_sym = meta["secondary_tileset"]
        bucket = used_mts_by_sec.setdefault(sec_sym, set())
        for rel_key in ("blockdata_filepath", "border_filepath"):
            for (word,) in iter_unpack("<H", (morti_root / meta[rel_key]).read_bytes()):
                bucket.add(word & 0x3FF)

    # Clone needed Emerald secondary metatiles in staged Morti secondary tilesets:
    # 1) MB_ICE metatile in SootopolisGym for Snowpoint City Gym ice lanes
    snowpoint_ice_mt = _clone_emerald_secondary_metatile(
        tree,
        dir_map["gTileset_SootopolisGym"],
        525,  # native MB_THIN_ICE art
        dir_map["gTileset_Building"],
        mb_id["MB_ICE"],
        layer_type_override=0,
        used_metatiles=used_mts_by_sec.get("gTileset_SootopolisGym"),
    )
    used_mts_by_sec.setdefault("gTileset_SootopolisGym", set()).add(snowpoint_ice_mt)
    # 1b) MB_AQUA_HIDEOUT_WARP teleport pad in Hearthome Gym tileset (cloned from mt=528 so cross-map room
    #     warps preserve native blue pad art, reload destination object_events like Fantina, and spin-land
    #     directly onto (5,7) without stepping south into the room wall!)
    hearthome_sec_ts = manifest_info["maps"]["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"]["secondary_tileset"]
    hearthome_pri_ts = manifest_info["maps"]["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"]["primary_tileset"]
    hearthome_warp_mt = _clone_emerald_secondary_metatile(
        tree,
        dir_map[hearthome_sec_ts],
        528,  # native glowing warp pad art
        dir_map[hearthome_pri_ts],
        mb_id["MB_AQUA_HIDEOUT_WARP"],
        used_metatiles=used_mts_by_sec.get(hearthome_sec_ts),
    )
    used_mts_by_sec.setdefault(hearthome_sec_ts, set()).add(hearthome_warp_mt)
    # 2) Canalave City wooden pier dock warp -> CANALAVE_HARBOR (MB_NON_ANIMATED_DOOR)
    canalave_meta = manifest_info["maps"]["CANALAVE_CITY"]
    canalave_cells = _read_u16_grid(
        morti_root / canalave_meta["blockdata_filepath"], canalave_meta["width"], canalave_meta["height"]
    )
    canalave_pier_mt = _clone_emerald_secondary_metatile(
        tree,
        dir_map["gTileset_Canalave"],
        canalave_cells[46 * canalave_meta["width"] + 15] & 0x3FF,
        dir_map["gTileset_General"],
        mb_id["MB_NON_ANIMATED_DOOR"],
        used_metatiles=used_mts_by_sec.get("gTileset_Canalave"),
    )
    used_mts_by_sec.setdefault("gTileset_Canalave", set()).add(canalave_pier_mt)
    # 3) Spear Pillar Distorted rift portal -> DISTORTION_WORLD_1F (MB_NON_ANIMATED_DOOR)
    spear_meta = manifest_info["maps"]["SPEAR_PILLAR"]
    spear_cells = _read_u16_grid(
        morti_root / spear_meta["blockdata_filepath"], spear_meta["width"], spear_meta["height"]
    )
    spear_rift_mt = _clone_emerald_secondary_metatile(
        tree,
        dir_map["gTileset_Cave"],
        spear_cells[15 * spear_meta["width"] + 14] & 0x3FF,
        dir_map["gTileset_General"],
        mb_id["MB_NON_ANIMATED_DOOR"],
        used_metatiles=used_mts_by_sec.get("gTileset_Cave"),
    )
    used_mts_by_sec.setdefault("gTileset_Cave", set()).add(spear_rift_mt)
    # 4) Building elevator door & shared-floor door metatiles (MB_NON_ANIMATED_DOOR / custom behavior)
    cloned_warp_mt_cache: dict[tuple[str, int, int], int] = {}

    def get_cloned_warp_mt(
        donor_sec_sym: str, donor_pri_sym: str, sample_mt: int, beh_id: int | None = None
    ) -> int:
        target_beh = mb_id["MB_NON_ANIMATED_DOOR"] if beh_id is None else beh_id
        key = (donor_sec_sym, sample_mt, target_beh)
        if key not in cloned_warp_mt_cache:
            new_mt = _clone_emerald_secondary_metatile(
                tree,
                dir_map[donor_sec_sym],
                sample_mt,
                dir_map[donor_pri_sym],
                target_beh,
                used_metatiles=used_mts_by_sec.get(donor_sec_sym),
            )
            used_mts_by_sec.setdefault(donor_sec_sym, set()).add(new_mt)
            cloned_warp_mt_cache[key] = new_mt
        return cloned_warp_mt_cache[key]

    def get_cloned_door_mt(donor_sec_sym: str, donor_pri_sym: str, sample_mt: int) -> int:
        return get_cloned_warp_mt(donor_sec_sym, donor_pri_sym, sample_mt, mb_id["MB_NON_ANIMATED_DOOR"])

    # Morti donor warps that sit on non-warp behaviors (e.g. closed E4 doors,
    # Galactic HQ warps, Mt. Coronet 4F exit, Veilstone Warehouse door, Lake Valor Drained east exit)
    # get their exact native art cloned with valid passable warp behavior.
    morti_warp_beh_fixes: dict[str, tuple[tuple[int, int, int], ...]] = {
        "GALACTIC_HQ_2F": (
            (8, 3, mb_id["MB_NON_ANIMATED_DOOR"]),
            (25, 3, mb_id["MB_NON_ANIMATED_DOOR"]),
            (13, 3, mb_id["MB_NON_ANIMATED_DOOR"]),
            (51, 3, mb_id["MB_NON_ANIMATED_DOOR"]),
        ),
        "GALACTIC_HQ_3F": (
            (16, 3, mb_id["MB_NON_ANIMATED_DOOR"]),
            (48, 3, mb_id["MB_NON_ANIMATED_DOOR"]),
            (11, 11, mb_id["MB_NON_ANIMATED_DOOR"]),
        ),
        "GALACTIC_HQ_4F": ((4, 15, mb_id["MB_NON_ANIMATED_DOOR"]),),
        "GALACTIC_HQ_B2F": ((4, 16, mb_id["MB_NON_ANIMATED_DOOR"]),),
        "LAKE_VALOR_DRAINED": (
            (45, 3, mb_id["MB_EAST_ARROW_WARP"]),
            (45, 4, mb_id["MB_EAST_ARROW_WARP"]),
        ),
        "MT_CORONET_4F_ROOMS_1_AND_2": ((40, 11, mb_id["MB_NON_ANIMATED_DOOR"]),),
        "VEILSTONE_CITY": ((25, 17, mb_id["MB_NON_ANIMATED_DOOR"]),),
        "POKEMON_LEAGUE_AARON_ROOM": ((6, 13, mb_id["MB_SOUTH_ARROW_WARP"]),),
        "POKEMON_LEAGUE_BERTHA_ROOM": ((6, 13, mb_id["MB_SOUTH_ARROW_WARP"]),),
        "POKEMON_LEAGUE_FLINT_ROOM": ((6, 13, mb_id["MB_SOUTH_ARROW_WARP"]),),
        "POKEMON_LEAGUE_LUCIAN_ROOM": ((6, 13, mb_id["MB_SOUTH_ARROW_WARP"]),),
        "POKEMON_LEAGUE_CHAMPION_ROOM": ((6, 12, mb_id["MB_SOUTH_ARROW_WARP"]),),
        "POKEMON_LEAGUE_HALL_OF_FAME": ((7, 11, mb_id["MB_SOUTH_ARROW_WARP"]),),
    }

    # 1. Swap layouts for all 334 Morti-mapped Sinnoh maps (retain 21 Horizon maps untouched)
    grids: dict[str, tuple[int, int, list[int], list[int], list[int]]] = {}
    ts_beh_cache: dict[str, list[int]] = {}

    def staged_behs(staged_ts_sym: str) -> list[int]:
        if staged_ts_sym not in ts_beh_cache:
            ts_beh_cache[staged_ts_sym] = _load_emerald_ts_behaviors(tree, staged_dir_by_symbol[staged_ts_sym])
        return ts_beh_cache[staged_ts_sym]

    # Resolve non-Morti retained tileset behavior tables for local BFS
    metatiles_h = (tree / "src" / "data" / "tilesets" / "metatiles.h").read_text(encoding="utf-8")
    headers_h = (tree / "src" / "data" / "tilesets" / "headers.h").read_text(encoding="utf-8")
    attr_paths = dict(
        re.findall(r"\b(gMetatileAttributes_\w+)\s*\[[^\]]*\]\s*=\s*INCBIN_U(?:16|32)\(\"([^\"]+)\"\)", metatiles_h)
    )
    from .sinnoh_morti_map import _FIELD_RE, _TILESET_STRUCT_RE

    ts_attr_map: dict[str, str] = {}
    for match in _TILESET_STRUCT_RE.finditer(headers_h):
        sym, body = match.group(1), match.group(2)
        fields = {k: v.strip() for k, v in _FIELD_RE.findall(body)}
        asym = fields.get("metatileAttributes", "")
        if asym in attr_paths:
            ts_attr_map[sym] = attr_paths[asym]

    def retained_behs(ts_sym: str) -> list[int]:
        if ts_sym not in ts_beh_cache:
            raw = (tree / ts_attr_map[ts_sym]).read_bytes()
            ts_beh_cache[ts_sym] = [v & 0xFF for (v,) in iter_unpack("<H", raw)]
        return ts_beh_cache[ts_sym]

    lake_acuity_meta = manifest_info["maps"]["LAKE_ACUITY"]
    lake_acuity_cells = _read_u16_grid(
        morti_root / lake_acuity_meta["blockdata_filepath"], lake_acuity_meta["width"], lake_acuity_meta["height"]
    )

    swapped_count = 0
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        mdata = hz_maps[hname]
        layout = layouts_by_id[mdata["layout"]]
        if hname in RETAINED_HORIZON_SINNOH_MAPS:
            w, h = int(layout["width"]), int(layout["height"])
            cells = _read_u16_grid(tree / layout["blockdata_filepath"], w, h)
            grids[hname] = (w, h, cells, retained_behs(layout["primary_tileset"]), retained_behs(layout["secondary_tileset"]))
            continue

        meta = manifest_info["maps"][hname]
        src_w, src_h = meta["width"], meta["height"]
        raw_block = (morti_root / meta["blockdata_filepath"]).read_bytes()
        raw_border = (morti_root / meta["border_filepath"]).read_bytes()

        if hname in MORTI_LAYOUT_CROPS:
            cx, cy, cw, ch = MORTI_LAYOUT_CROPS[hname]
            raw_block = crop_morti_blockdata(raw_block, src_w, src_h, cx, cy, cw, ch)
            w, h = cw, ch
        else:
            w, h = src_w, src_h

        cells = [v for (v,) in iter_unpack("<H", raw_block)]

        # Prepare native Gym puzzle geometry where needed
        _prepare_morti_gym_layout(
            hname, cells, w, h, snowpoint_ice_mt=snowpoint_ice_mt, hearthome_warp_mt=hearthome_warp_mt
        )

        # Open native north doors in Elite Four & Champion rooms (HorizonSinnoh_BlocksCampaignTransition gates entry)
        if hname in (
            "POKEMON_LEAGUE_AARON_ROOM",
            "POKEMON_LEAGUE_BERTHA_ROOM",
            "POKEMON_LEAGUE_FLINT_ROOM",
            "POKEMON_LEAGUE_LUCIAN_ROOM",
            "POKEMON_LEAGUE_CHAMPION_ROOM",
        ):
            cells[2 * w + 6] = 0x3000 | 837  # native EliteFour MB_NON_ANIMATED_DOOR

        # Repair Morti donor warps sitting on non-warp behaviors using cloned native metatiles
        if hname in morti_warp_beh_fixes:
            for fx, fy, fbeh in morti_warp_beh_fixes[hname]:
                f_mt = get_cloned_warp_mt(meta["secondary_tileset"], meta["primary_tileset"], cells[fy * w + fx] & 0x3FF, fbeh)
                cells[fy * w + fx] = 0x3000 | f_mt
        _fix_morti_warp_collision(hname, cells, w)

        if hname == "JUBILIFE_CITY":
            # The two fountains share one plaza. Its southwest corner has
            # an isolated strip of road with no connection to a street.
            for y in (51, 52):
                paving = cells[y * w + 22] & 0x3FF
                for x in range(14, 22):
                    i = y * w + x
                    cells[i] = (cells[i] & ~0x3FF) | paving

        # Place native warp metatiles for retained Horizon links & shared rooms
        if hname == "CANALAVE_CITY":
            cells[46 * w + 15] = 0x3000 | canalave_pier_mt
        elif hname == "SPEAR_PILLAR_DISTORTED":
            cells[15 * w + 14] = 0x3000 | spear_rift_mt
        elif hname == "LAKE_ACUITY_LOW_WATER":
            # Mirror LakeAcuity's south exit warp metatiles (6,49) & (7,49) onto LakeAcuity_LowWater
            cells[49 * w + 6] = lake_acuity_cells[49 * w + 6]
            cells[49 * w + 7] = lake_acuity_cells[49 * w + 7]
        elif hname in ("JUBILIFE_TV_2F", "JUBILIFE_TV_2F_GALLERY"):
            door_mt = get_cloned_door_mt(meta["secondary_tileset"], meta["primary_tileset"], cells[2 * w + 1] & 0x3FF)
            cells[2 * w + 10] = 0x3000 | door_mt
        elif hname in ("VEILSTONE_STORE_1F", "VEILSTONE_STORE_B1F"):
            door_mt = get_cloned_door_mt(meta["secondary_tileset"], meta["primary_tileset"], cells[2 * w + 4] & 0x3FF)
            cells[2 * w + 8] = 0x3000 | door_mt
        elif hname == "POKEMON_LEAGUE":
            # Morti's upper League terrace (elev=7) directly abuts elev=3 at y=16 without an elev=0
            # stair transition row; set stair row y=15 (x=14..18) to elev=0 so players can walk in.
            for sx in range(14, 19):
                cells[15 * w + sx] = cells[15 * w + sx] & 0x0FFF
        elif hname == "SUNYSHORE_CITY":
            # Bridge Morti's missing elev=0 transition between elev=3 (63,32) and elev=4 (63,31)
            # leading to SUNYSHORE_CITY_EAST_HOUSE.
            cells[32 * w + 63] = cells[32 * w + 63] & 0x0FFF
        elif hname == "ROUTE_213":
            # Open the Hotel Grand Lake terrace path at (70..72, 5) connecting the north road
            # directly to GRAND_LAKE_ROUTE_213_NORTHEAST_HOUSE (74,4).
            path_tile = cells[5 * w + 73] & 0x03FF
            for sx in (70, 71, 72):
                cells[5 * w + sx] = 0x3000 | path_tile
        elif hname == "ROUTE_210_NORTH":
            # Open a 2-tile pass at (72..73, 14) connecting the lower road (y=15) to the staircase
            # leading up to ROUTE_210_GRANDMA_WILMA_HOUSE.
            path_tile = cells[15 * w + 72] & 0x03FF
            for sx in (72, 73):
                cells[14 * w + sx] = 0x3000 | path_tile
        elif hname == "PASTORIA_CITY_OBSERVATORY_GATE_1F":
            cells[w + 4] = 0x321C  # North arrow, leave south on arrival.
        elif hname == "PASTORIA_CITY_OBSERVATORY_GATE_2F":
            cells[9 * w + 4] = 0x3204  # South arrow, leave north on arrival.
            for x in (3, 4, 5):
                cells[x], cells[w + x] = 0x0601, 0x0600
        elif hname.startswith("ROUTE_209_LOST_TOWER_"):
            # Fall destinations retain their warp indices but must never trigger on foot.
            landings = {"1F": ((11, 9),), "2F": ((10, 12), (6, 12)),
                        "3F": ((9, 10), (1, 12)), "4F": ((12, 10), (12, 12))}
            for x, y in landings.get(hname.rsplit("_", 1)[1], ()):
                cells[y * w + x] = 0x32E6

        # Place building elevator doors on all 4 non-Lighthouse elevator buildings
        for elev_h, floors in _BUILDING_ELEVATORS.items():
            if elev_h == "VISTA_LIGHTHOUSE_ELEVATOR":
                continue
            for fl_h, ex, ey in floors:
                if fl_h == hname:
                    sample_mt = cells[ey * w + ex] & 0x3FF
                    door_mt = get_cloned_door_mt(meta["secondary_tileset"], meta["primary_tileset"], sample_mt)
                    cells[ey * w + ex] = 0x3000 | door_mt
                    # Ensure tile directly south of elevator door is walkable so player can enter/exit
                    if ey + 1 < h and _grid_collision(cells, w, ex, ey + 1) != 0:
                        cells[(ey + 1) * w + ex] = cells[(ey + 1) * w + ex] & ~0x0C00

        block_dst = tree / layout["blockdata_filepath"]
        border_dst = tree / layout["border_filepath"]
        block_dst.parent.mkdir(parents=True, exist_ok=True)
        border_dst.parent.mkdir(parents=True, exist_ok=True)
        _write_u16_grid(block_dst, cells)
        border_dst.write_bytes(raw_border)

        pri_sym = symbol_map[meta["primary_tileset"]]
        sec_sym = symbol_map[meta["secondary_tileset"]]
        layout["width"] = w
        layout["height"] = h
        layout["border_width"] = 2
        layout["border_height"] = 2
        layout["primary_tileset"] = pri_sym
        layout["secondary_tileset"] = sec_sym
        layout.pop("layout_version", None)  # Standard Emerald 512/512
        swapped_count += 1

        # Refresh behavior cache for sec_sym since cloned metatiles may have been appended
        ts_beh_cache.pop(sec_sym, None)
        grids[hname] = (w, h, cells, staged_behs(pri_sym), staged_behs(sec_sym))

    _write_json(layouts_path, layouts_json)
    _write_morti_gym_tiles_header(
        tree, packed_by_hname, snowpoint_ice_mt=snowpoint_ice_mt, hearthome_warp_mt=hearthome_warp_mt
    )

    # 2. Remap ALL outdoor connections symmetrically across all 355 Sinnoh maps
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        if hname in RETAINED_HORIZON_SINNOH_MAPS:
            continue
        md = morti_maps_by_dir[SINNOH_MORTI_MAPS[hname]]
        new_conns: list[dict] = []
        seen_conn_keys: set[tuple[str, str]] = set()

        def add_conn(direction: str, target_hname: str, offset: int) -> None:
            target_id = expected_map_ids[target_hname]
            key = (direction, target_id)
            if key not in seen_conn_keys:
                seen_conn_keys.add(key)
                new_conns.append({"map": target_id, "offset": offset, "direction": direction})

        # Split Route204 -> ROUTE_204_NORTH (up->Floaroma) + ROUTE_204_SOUTH (down->Jubilife)
        if hname == "ROUTE_204_NORTH":
            add_conn("up", "FLOAROMA_TOWN", -2)
        elif hname == "ROUTE_204_SOUTH":
            add_conn("down", "JUBILIFE_CITY", -36)
        # Split Route205_North -> ETERNA_FOREST_OUTSIDE (west 44x60) + ROUTE_205_NORTH (east 36x60)
        elif hname == "ETERNA_FOREST_OUTSIDE":
            add_conn("down", "ROUTE_205_SOUTH", -20)
            add_conn("down", "VALLEY_WINDWORKS_OUTSIDE", 9)
            add_conn("right", "ROUTE_205_NORTH", 0)
        elif hname == "ROUTE_205_NORTH":
            add_conn("left", "ETERNA_FOREST_OUTSIDE", 0)
            add_conn("right", "ETERNA_CITY", 0)
        else:
            for conn in md.get("connections") or []:
                tmid = conn["map"]
                d = conn["direction"]
                off = int(conn["offset"])
                if tmid == "MAP_ROUTE204":
                    target_hname = "ROUTE_204_NORTH" if hname == "FLOAROMA_TOWN" else "ROUTE_204_SOUTH"
                    add_conn(d, target_hname, off)
                elif tmid == "MAP_ROUTE205_NORTH":
                    target_hname = "ROUTE_205_NORTH" if hname == "ETERNA_CITY" else "ETERNA_FOREST_OUTSIDE"
                    add_conn(d, target_hname, off)
                elif tmid in morti_id_to_hnames:
                    target_hname = morti_id_to_hnames[tmid][0]
                    add_conn(d, target_hname, off)
        hz_maps[hname]["connections"] = new_conns or None

    # 3. Deterministic Warp Remapping across all 355 Sinnoh maps
    raw_warps: dict[str, list[dict]] = {hname: [] for hname in EXPECTED_HORIZON_SINNOH_MAPS}
    donor_idx_to_new: dict[tuple[str, int], int] = {}

    def add_warp(
        hname: str,
        x: int,
        y: int,
        dest_map_id: str,
        *,
        elevation: int = 0,
        donor_src_idx: int | None = None,
        donor_dst_hname: str | None = None,
        donor_dst_idx: int | None = None,
        explicit_dst_idx: int | None = None,
    ) -> int:
        for existing_idx, existing in enumerate(raw_warps[hname]):
            if existing["x"] == x and existing["y"] == y:
                if donor_src_idx is not None:
                    donor_idx_to_new[(hname, donor_src_idx)] = existing_idx
                return existing_idx
        idx = len(raw_warps[hname])
        raw_warps[hname].append(
            {
                "x": x,
                "y": y,
                "elevation": elevation,
                "dest_map": dest_map_id,
                "donor_dst_hname": donor_dst_hname,
                "donor_dst_idx": donor_dst_idx,
                "explicit_dst_idx": explicit_dst_idx,
            }
        )
        if donor_src_idx is not None:
            donor_idx_to_new[(hname, donor_src_idx)] = idx
        return idx

    old_chateau_2f_warps = morti_maps_by_dir["OldChateau_2F"]["warp_events"]
    route204_warps = morti_maps_by_dir["Route204"]["warp_events"]

    def resolve_morti_target(src_hname: str, dest_mid: str, dest_didx: int) -> str | None:
        if dest_mid == "MAP_ROUTE204":
            if 0 <= dest_didx < len(route204_warps):
                return "ROUTE_204_NORTH" if int(route204_warps[dest_didx]["y"]) < 30 else "ROUTE_204_SOUTH"
            return "ROUTE_204_SOUTH"
        if dest_mid == "MAP_ROUTE205_NORTH":
            return "ROUTE_205_NORTH"
        if dest_mid == "MAP_OLD_CHATEAU_2F":
            if 0 <= dest_didx < len(old_chateau_2f_warps):
                dw = old_chateau_2f_warps[dest_didx]
                return _resolve_old_chateau_2f_room(int(dw["x"]), int(dw["y"]))
            return "OLD_CHATEAU_CORRIDOR"
        if dest_mid == "MAP_OLD_CHATEAU_SIDE_ROOM_2":
            return "OLD_CHATEAU_SIDE_ROOMS"
        if dest_mid == "MAP_HEARTHOME_CITY_GYM":
            return "HEARTHOME_CITY_GYM_ENTRANCE_ROOM"
        if dest_mid == "MAP_SUNYSHORE_CITY_GYM":
            return "SUNYSHORE_CITY_GYM_ROOM_1"
        if dest_mid == "MAP_SPEAR_PILLAR":
            return "SPEAR_PILLAR"
        if dest_mid == "MAP_JUBILIFE_CITY_JUBILIFE_TV_F2":
            return "JUBILIFE_TV_2F"
        if dest_mid == "MAP_VEILSTONE_CITY_DEPARTMENT_STORE_1F":
            return "VEILSTONE_STORE_1F"
        if dest_mid == "MAP_PASTORIA_CITY_GREAT_MARSH_GATE":
            return "PASTORIA_CITY_OBSERVATORY_GATE_1F"
        if dest_mid not in morti_id_to_hnames:
            return None
        return morti_id_to_hnames[dest_mid][0]

    # Pre-pass: collect destination-only fall-hole landings
    fall_hole_landing_targets: set[tuple[str, int]] = set()
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        if hname in RETAINED_HORIZON_SINNOH_MAPS:
            continue
        if hname.startswith(("HEARTHOME_CITY_GYM_", "SUNYSHORE_CITY_GYM_")):
            continue
        md = morti_maps_by_dir[SINNOH_MORTI_MAPS[hname]]
        cx, cy, cw, ch = MORTI_LAYOUT_CROPS.get(hname, (0, 0, grids[hname][0], grids[hname][1]))
        w, h, cells, pri_behs, sec_behs = grids[hname]
        for wp in md.get("warp_events") or []:
            if wp["dest_map"] == "MAP_DYNAMIC" or wp["dest_warp_id"] == "WARP_ID_DYNAMIC":
                continue
            wx, wy = int(wp["x"]) - cx, int(wp["y"]) - cy
            if not (0 <= wx < cw and 0 <= wy < ch):
                continue
            beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs)
            if beh in hole_beh_ids:
                dest_didx = int(wp["dest_warp_id"])
                thn = resolve_morti_target(hname, wp["dest_map"], dest_didx)
                if thn is not None:
                    fall_hole_landing_targets.add((thn, dest_didx))

    # Populate warps for all 334 Morti maps (handling special multi-room Gyms explicitly below)
    custom_gym_warp_maps = {
        "HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
        "HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
        "HEARTHOME_CITY_GYM_TRAINER_ROOM_2",
        "HEARTHOME_CITY_GYM_LEADER_ROOM",
        "SUNYSHORE_CITY_GYM_ROOM_1",
        "SUNYSHORE_CITY_GYM_ROOM_2",
        "SUNYSHORE_CITY_GYM_ROOM_3",
    }
    shared_secondary_maps = {
        "JUBILIFE_TV_2F_GALLERY",
        "VEILSTONE_STORE_B1F",
        "PASTORIA_CITY_OBSERVATORY_GATE_2F",
    }

    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        if hname in RETAINED_HORIZON_SINNOH_MAPS or hname in custom_gym_warp_maps or hname in shared_secondary_maps:
            continue
        md = morti_maps_by_dir[SINNOH_MORTI_MAPS[hname]]
        cx, cy, cw, ch = MORTI_LAYOUT_CROPS.get(hname, (0, 0, grids[hname][0], grids[hname][1]))
        w, h, cells, pri_behs, sec_behs = grids[hname]

        for wi, wp in enumerate(md.get("warp_events") or []):
            wx, wy = int(wp["x"]) - cx, int(wp["y"]) - cy
            if not (0 <= wx < cw and 0 <= wy < ch):
                continue
            beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs)
            coll = _grid_collision(cells, w, wx, wy)
            is_fall_landing = (hname, wi) in fall_hole_landing_targets and coll == 0
            if beh not in warp_beh_ids and not is_fall_landing:
                continue

            dest_mid = wp["dest_map"]
            dest_raw = wp["dest_warp_id"]

            # Skip Hoenn link rooms & unmapped Morti-only postgame interiors
            if dest_mid in ("MAP_UNION_ROOM", "MAP_TRADE_CENTER"):
                continue

            # Fix Morti's TwinleafTown debug warps -> authentic SW & NE houses!
            if hname == "TwinleafTown" and wi == 2:
                add_warp(hname, wx, wy, expected_map_ids["TWINLEAF_TOWN_SOUTHWEST_HOUSE"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "TwinleafTown" and wi == 3:
                add_warp(hname, wx, wy, expected_map_ids["TWINLEAF_TOWN_NORTHEAST_HOUSE"], donor_src_idx=wi, explicit_dst_idx=0)
                continue

            # Wire ValorLakefront & LakeValor_Cavern dynamic warps -> normal LAKE_VALOR (crisis alternate via sSinnohStoryWarps)
            if hname == "VALOR_LAKEFRONT" and dest_mid == "MAP_DYNAMIC":
                target_didx = 1 if wi == 0 else 0
                add_warp(hname, wx, wy, expected_map_ids["LAKE_VALOR"], donor_src_idx=wi, donor_dst_hname="LAKE_VALOR", donor_dst_idx=target_didx)
                continue
            if hname == "VALOR_CAVERN" and dest_mid == "MAP_DYNAMIC":
                add_warp(hname, wx, wy, expected_map_ids["LAKE_VALOR"], donor_src_idx=wi, donor_dst_hname="LAKE_VALOR", donor_dst_idx=2)
                continue

            # Wire SunyshoreCity lighthouse door & VistaLighthouse exit through retained VISTA_LIGHTHOUSE_ELEVATOR
            if hname == "SUNYSHORE_CITY" and dest_mid == "MAP_SUNYSHORE_CITY_VISTA_LIGHTHOUSE":
                add_warp(hname, wx, wy, expected_map_ids["VISTA_LIGHTHOUSE_ELEVATOR"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "VISTA_LIGHTHOUSE" and dest_mid == "MAP_SUNYSHORE_CITY":
                add_warp(hname, wx, wy, expected_map_ids["VISTA_LIGHTHOUSE_ELEVATOR"], donor_src_idx=wi, explicit_dst_idx=0)
                continue

            # Wire SendoffSpring cave portal (23, 11) -> retained DISTORTION_WORLD_GIRATINA_ROOM[1]
            if hname == "SENDOFF_SPRING" and dest_mid == "MAP_TURNBACK_CAVE_ENTRANCE":
                add_warp(hname, wx, wy, expected_map_ids["DISTORTION_WORLD_GIRATINA_ROOM"], donor_src_idx=wi, explicit_dst_idx=1)
                continue

            # Wire Pokemon League transition warps through the 6 retained League elevators / HoF hallway
            if hname == "POKEMON_LEAGUE_NORTH_POKECENTER_1F" and dest_mid == "MAP_POKEMON_LEAGUE_AARON_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM"], donor_src_idx=wi, explicit_dst_idx=1)
                continue
            if hname == "POKEMON_LEAGUE_AARON_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_NORTH_POKEMON_CENTER_1F":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "POKEMON_LEAGUE_AARON_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_BERTHA_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_BERTHA_ROOM"], donor_src_idx=wi, explicit_dst_idx=1)
                continue
            if hname == "POKEMON_LEAGUE_BERTHA_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_AARON_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_BERTHA_ROOM"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "POKEMON_LEAGUE_BERTHA_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_FLINT_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_FLINT_ROOM"], donor_src_idx=wi, explicit_dst_idx=1)
                continue
            if hname == "POKEMON_LEAGUE_FLINT_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_BERTHA_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_FLINT_ROOM"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "POKEMON_LEAGUE_FLINT_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_LUCIAN_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_LUCIAN_ROOM"], donor_src_idx=wi, explicit_dst_idx=1)
                continue
            if hname == "POKEMON_LEAGUE_LUCIAN_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_FLINT_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_LUCIAN_ROOM"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "POKEMON_LEAGUE_LUCIAN_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_CHAMPION_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_CHAMPION_ROOM"], donor_src_idx=wi, explicit_dst_idx=1)
                continue
            if hname == "POKEMON_LEAGUE_CHAMPION_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_LUCIAN_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_ELEVATOR_TO_CHAMPION_ROOM"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "POKEMON_LEAGUE_CHAMPION_ROOM" and dest_mid == "MAP_POKEMON_LEAGUE_HALL_OF_FAME_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME"], donor_src_idx=wi, explicit_dst_idx=1)
                continue
            if hname == "POKEMON_LEAGUE_HALL_OF_FAME" and dest_mid == "MAP_POKEMON_LEAGUE_CHAMPION_ROOM":
                add_warp(hname, wx, wy, expected_map_ids["POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME"], donor_src_idx=wi, explicit_dst_idx=0)
                continue

            # Wire Hearthome Gym & Sunyshore Gym city entrance doors to explicit landing indices
            if hname == "HEARTHOME_CITY" and dest_mid == "MAP_HEARTHOME_CITY_GYM":
                add_warp(hname, wx, wy, expected_map_ids["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"], donor_src_idx=wi, explicit_dst_idx=3)
                continue
            if hname == "SUNYSHORE_CITY" and dest_mid == "MAP_SUNYSHORE_CITY_GYM":
                add_warp(hname, wx, wy, expected_map_ids["SUNYSHORE_CITY_GYM_ROOM_1"], donor_src_idx=wi, explicit_dst_idx=0)
                continue

            # Wire OldChateau_Entrance side room warp 6 -> OLD_CHATEAU_SIDE_ROOMS[0]
            if hname == "OLD_CHATEAU" and dest_mid == "MAP_OLD_CHATEAU_SIDE_ROOM_2":
                add_warp(hname, wx, wy, expected_map_ids["OLD_CHATEAU_SIDE_ROOMS"], donor_src_idx=wi, explicit_dst_idx=0)
                continue

            # Skip unmapped external Morti destinations (Game Corner, Amity gates, Maniac Tunnel, etc.)
            if dest_mid == "MAP_DYNAMIC" or dest_raw == "WARP_ID_DYNAMIC":
                continue
            dest_didx = int(dest_raw)
            target_hname = resolve_morti_target(hname, dest_mid, dest_didx)
            if target_hname is None:
                continue

            add_warp(
                hname,
                wx,
                wy,
                expected_map_ids[target_hname],
                elevation=int(wp.get("elevation", 0)),
                donor_src_idx=wi,
                donor_dst_hname=target_hname,
                donor_dst_idx=dest_didx,
            )

    # Wire custom warps for:
    # A) LAKE_ACUITY_LOW_WATER south exit warps -> ACUITY_LAKEFRONT
    add_warp("LAKE_ACUITY_LOW_WATER", 6, 49, expected_map_ids["ACUITY_LAKEFRONT"], donor_dst_hname="ACUITY_LAKEFRONT", donor_dst_idx=0)
    add_warp("LAKE_ACUITY_LOW_WATER", 7, 49, expected_map_ids["ACUITY_LAKEFRONT"], donor_dst_hname="ACUITY_LAKEFRONT", donor_dst_idx=1)

    # B) CANALAVE_CITY pier warp (15, 46) <-> retained CANALAVE_HARBOR[0] (10, 4)
    canalave_harbor_idx = add_warp("CANALAVE_CITY", 15, 46, expected_map_ids["CANALAVE_HARBOR"], explicit_dst_idx=0)

    # C) SPEAR_PILLAR_DISTORTED rift warp (14, 15) <-> retained DISTORTION_WORLD_1F[0] (12, 21)
    spear_rift_idx = add_warp("SPEAR_PILLAR_DISTORTED", 14, 15, expected_map_ids["DISTORTION_WORLD_1F"], explicit_dst_idx=0)

    # D) Hearthome City Gym 4 rooms (preserving exact warp indices 0/1/3 for HorizonSinnoh_GymWarp!)
    hearthome_city_gym_door = donor_idx_to_new[("HEARTHOME_CITY", 12)]
    # Part 0 (Entrance): 0=wrong(3,2), 1=forward(5,2)->Room1[0], 2=wrong(7,2), 3=city exit(5,7)->HearthomeCity
    add_warp("HEARTHOME_CITY_GYM_ENTRANCE_ROOM", 3, 2, expected_map_ids["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"], explicit_dst_idx=3)
    add_warp("HEARTHOME_CITY_GYM_ENTRANCE_ROOM", 5, 2, expected_map_ids["HEARTHOME_CITY_GYM_TRAINER_ROOM_1"], explicit_dst_idx=0)
    add_warp("HEARTHOME_CITY_GYM_ENTRANCE_ROOM", 7, 2, expected_map_ids["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"], explicit_dst_idx=3)
    add_warp("HEARTHOME_CITY_GYM_ENTRANCE_ROOM", 5, 7, expected_map_ids["HEARTHOME_CITY"], explicit_dst_idx=hearthome_city_gym_door)
    # Part 1 (Trainer Room 1): 0=return(5,7)->Entrance[1], 1=forward(3,2)->Room2[0], 2=wrong(5,2), 3=wrong(7,2)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_1", 5, 7, expected_map_ids["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"], explicit_dst_idx=1)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_1", 3, 2, expected_map_ids["HEARTHOME_CITY_GYM_TRAINER_ROOM_2"], explicit_dst_idx=0)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_1", 5, 2, expected_map_ids["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"], explicit_dst_idx=3)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_1", 7, 2, expected_map_ids["HEARTHOME_CITY_GYM_ENTRANCE_ROOM"], explicit_dst_idx=3)
    # Part 2 (Trainer Room 2): 0=return(5,7)->Room1[1], 1=forward(5,2)->Leader[0], 2=wrong(3,2), 3=wrong(7,2)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_2", 5, 7, expected_map_ids["HEARTHOME_CITY_GYM_TRAINER_ROOM_1"], explicit_dst_idx=1)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_2", 5, 2, expected_map_ids["HEARTHOME_CITY_GYM_LEADER_ROOM"], explicit_dst_idx=0)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_2", 3, 2, expected_map_ids["HEARTHOME_CITY_GYM_TRAINER_ROOM_1"], explicit_dst_idx=0)
    add_warp("HEARTHOME_CITY_GYM_TRAINER_ROOM_2", 7, 2, expected_map_ids["HEARTHOME_CITY_GYM_TRAINER_ROOM_1"], explicit_dst_idx=0)
    # Part 3 (Leader Room): 0=return(5,7)->Room2[1]
    add_warp("HEARTHOME_CITY_GYM_LEADER_ROOM", 5, 7, expected_map_ids["HEARTHOME_CITY_GYM_TRAINER_ROOM_2"], explicit_dst_idx=1)

    # E) Sunyshore City Gym 3 rooms
    sunyshore_city_gym_door = donor_idx_to_new[("SUNYSHORE_CITY", 8)]
    add_warp("SUNYSHORE_CITY_GYM_ROOM_1", 4, 20, expected_map_ids["SUNYSHORE_CITY"], explicit_dst_idx=sunyshore_city_gym_door)
    add_warp("SUNYSHORE_CITY_GYM_ROOM_1", 5, 20, expected_map_ids["SUNYSHORE_CITY"], explicit_dst_idx=sunyshore_city_gym_door)
    add_warp("SUNYSHORE_CITY_GYM_ROOM_1", 4, 2, expected_map_ids["SUNYSHORE_CITY_GYM_ROOM_2"], explicit_dst_idx=0)
    add_warp("SUNYSHORE_CITY_GYM_ROOM_2", 4, 20, expected_map_ids["SUNYSHORE_CITY_GYM_ROOM_1"], explicit_dst_idx=2)
    add_warp("SUNYSHORE_CITY_GYM_ROOM_2", 5, 20, expected_map_ids["SUNYSHORE_CITY_GYM_ROOM_1"], explicit_dst_idx=2)
    add_warp("SUNYSHORE_CITY_GYM_ROOM_2", 4, 2, expected_map_ids["SUNYSHORE_CITY_GYM_ROOM_3"], explicit_dst_idx=0)
    add_warp("SUNYSHORE_CITY_GYM_ROOM_3", 4, 20, expected_map_ids["SUNYSHORE_CITY_GYM_ROOM_2"], explicit_dst_idx=2)
    add_warp("SUNYSHORE_CITY_GYM_ROOM_3", 5, 20, expected_map_ids["SUNYSHORE_CITY_GYM_ROOM_2"], explicit_dst_idx=2)

    # F) Shared secondary interiors: JubilifeTV 2F Gallery, Veilstone Store B1F, Pastoria Observatory Gate 2F
    jtv2_gallery_idx = add_warp("JUBILIFE_TV_2F", 10, 2, expected_map_ids["JUBILIFE_TV_2F_GALLERY"], explicit_dst_idx=0)
    add_warp("JUBILIFE_TV_2F_GALLERY", 10, 2, expected_map_ids["JUBILIFE_TV_2F"], explicit_dst_idx=jtv2_gallery_idx)

    vstore_b1f_idx = add_warp("VEILSTONE_STORE_1F", 8, 2, expected_map_ids["VEILSTONE_STORE_B1F"], explicit_dst_idx=0)
    add_warp("VEILSTONE_STORE_B1F", 8, 2, expected_map_ids["VEILSTONE_STORE_1F"], explicit_dst_idx=vstore_b1f_idx)

    pastoria_gate_up_idx = add_warp(
        "PASTORIA_CITY_OBSERVATORY_GATE_1F", 4, 1, expected_map_ids["PASTORIA_CITY_OBSERVATORY_GATE_2F"], explicit_dst_idx=0
    )
    add_warp(
        "PASTORIA_CITY_OBSERVATORY_GATE_2F", 4, 9, expected_map_ids["PASTORIA_CITY_OBSERVATORY_GATE_1F"], explicit_dst_idx=pastoria_gate_up_idx
    )

    # G) Building elevator warps on all 4 non-Lighthouse elevator buildings
    for elev_h, floors in _BUILDING_ELEVATORS.items():
        if elev_h == "VISTA_LIGHTHOUSE_ELEVATOR":
            continue
        for fl_h, ex, ey in floors:
            add_warp(fl_h, ex, ey, expected_map_ids[elev_h], explicit_dst_idx=0)

    # H) Copy retained maps' warps verbatim and update their outer links into remapped Morti maps
    sendoff_dist_idx = donor_idx_to_new[("SENDOFF_SPRING", 2)]
    league_north_door_idx = donor_idx_to_new[("POKEMON_LEAGUE_NORTH_POKECENTER_1F", 2)]
    for hname in RETAINED_HORIZON_SINNOH_MAPS:
        for wi, wp in enumerate(hz_maps[hname].get("warp_events") or []):
            dest_id = wp["dest_map"]
            dest_raw = wp["dest_warp_id"]
            if hname == "CANALAVE_HARBOR" and wi == 0:
                add_warp(hname, int(wp["x"]), int(wp["y"]), expected_map_ids["CANALAVE_CITY"], explicit_dst_idx=canalave_harbor_idx)
            elif hname == "DISTORTION_WORLD_1F" and wi == 0:
                add_warp(hname, int(wp["x"]), int(wp["y"]), expected_map_ids["SPEAR_PILLAR_DISTORTED"], explicit_dst_idx=spear_rift_idx)
            elif hname == "DISTORTION_WORLD_GIRATINA_ROOM" and wi == 1:
                add_warp(hname, int(wp["x"]), int(wp["y"]), expected_map_ids["SENDOFF_SPRING"], explicit_dst_idx=sendoff_dist_idx)
            elif hname == "POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM":
                add_warp(
                    hname, int(wp["x"]), int(wp["y"]), dest_id,
                    explicit_dst_idx=0 if wi == 0 else league_north_door_idx,
                )
            elif hname in (
                "POKEMON_LEAGUE_ELEVATOR_TO_BERTHA_ROOM",
                "POKEMON_LEAGUE_ELEVATOR_TO_FLINT_ROOM",
                "POKEMON_LEAGUE_ELEVATOR_TO_LUCIAN_ROOM",
                "POKEMON_LEAGUE_ELEVATOR_TO_CHAMPION_ROOM",
                "POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME",
            ):
                add_warp(hname, int(wp["x"]), int(wp["y"]), dest_id, explicit_dst_idx=0 if wi == 0 else 1)
            elif dest_id == "MAP_DYNAMIC":
                raw_warps[hname].append(
                    {
                        "x": int(wp["x"]),
                        "y": int(wp["y"]),
                        "elevation": int(wp.get("elevation", 0)),
                        "dest_map": "MAP_DYNAMIC",
                        "donor_dst_hname": None,
                        "donor_dst_idx": None,
                        "explicit_dst_idx": int(dest_raw),
                    }
                )
            else:
                add_warp(hname, int(wp["x"]), int(wp["y"]), dest_id, elevation=int(wp.get("elevation", 0)), explicit_dst_idx=int(dest_raw))

    # Finalize warp_events across all 355 Sinnoh maps
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        final_warps = []
        for entry in raw_warps[hname]:
            if entry["explicit_dst_idx"] is not None:
                dst_idx = entry["explicit_dst_idx"]
            else:
                dhn = entry["donor_dst_hname"]
                didx = entry["donor_dst_idx"]
                if (dhn, didx) in donor_idx_to_new:
                    dst_idx = donor_idx_to_new[(dhn, didx)]
                else:
                    matching = [
                        i
                        for i, tw in enumerate(raw_warps.get(dhn, ()))
                        if tw["dest_map"] == expected_map_ids[hname]
                    ]
                    dst_idx = matching[0] if matching else 0
            final_warps.append(
                {
                    "x": entry["x"],
                    "y": entry["y"],
                    "elevation": entry["elevation"],
                    "dest_map": entry["dest_map"],
                    "dest_warp_id": str(dst_idx),
                }
            )
        hz_maps[hname]["warp_events"] = final_warps

    from .field_obstacles_m5 import REPAIR, match_legacy
    field_plans = {}
    # 4. Remap all 931 Horizon object_events and bg_events onto verified valid Morti coordinates
    counter_scripts = {"HorizonSinnoh_Nurse", "HorizonSinnoh_Mart", "HorizonM3_Clerk", "HorizonSinnoh_Offline"}
    used_explicit_actors: set[tuple[str, str]] = set()
    used_shared_scripts: dict[tuple[str, str], int] = {}
    used_explicit_bgs: set[tuple[str, str]] = set()
    fallback_snapped_actors: list[dict] = []

    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        if hname in RETAINED_HORIZON_SINNOH_MAPS:
            continue
        mdata = hz_maps[hname]
        w, h, cells, pri_behs, sec_behs = grids[hname]
        cx, cy = MORTI_LAYOUT_CROPS.get(hname, (0, 0, w, h))[:2]
        md = morti_maps_by_dir[SINNOH_MORTI_MAPS[hname]]
        warp_coords = {(int(wp["x"]), int(wp["y"])) for wp in mdata["warp_events"]}

        seeds = list(warp_coords)
        if hname == "TwinleafTown_GuestHouse_2F":
            seeds.append((6, 7))
        if hname == "IRON_ISLAND":
            seeds.append((4, 22))
        if mdata.get("connections"):
            for x in range(w):
                if _grid_collision(cells, w, x, 0) == 0:
                    seeds.append((x, 0))
                if _grid_collision(cells, w, x, h - 1) == 0:
                    seeds.append((x, h - 1))
            for y in range(h):
                if _grid_collision(cells, w, 0, y) == 0:
                    seeds.append((0, y))
                if _grid_collision(cells, w, w - 1, y) == 0:
                    seeds.append((w - 1, y))
        reach = _bfs_walkable(
            cells,
            w,
            h,
            seeds,
            warp_coords=warp_coords,
            allow_surf_behs=surf_beh_ids,
            pri_behs=pri_behs,
            sec_behs=sec_behs,
            enforce_elevation=True,
            ice_beh=ice_beh,
            ledge_behs=ledge_behs,
            rock_climb_beh=rock_climb_beh,
        )

        if hname in REPAIR:
            field_plans[hname] = match_legacy(hname, mdata["object_events"], md)

        # Collect Morti donor NPC positions (cropped local space) as clean natural fallback anchors
        donor_objs = [
            (int(do["x"]) - cx, int(do["y"]) - cy, do.get("script") or "", do.get("graphics_id") or "")
            for do in (md.get("object_events") or [])
            if 0 <= int(do["x"]) - cx < w and 0 <= int(do["y"]) - cy < h
        ]
        used_coords: set[tuple[int, int]] = set()
        shared_counters: dict[str, int] = {}
        offline_slots = [(2, 2), (6, 2), (10, 2)]
        offline_idx = 0
        donor_generic_idx = 0

        def _actor_elevation_for_tile(tx: int, ty: int) -> int:
            te = _grid_elevation(cells, w, tx, ty)
            return te if te != 0 else 3

        for obj in mdata.get("object_events") or []:
            script = obj.get("script") or ""
            is_counter_actor = script in counter_scripts
            anchor: tuple[int, int] | None = None
            is_explicit = False

            if (hname, script) in SINNOH_SHARED_SCRIPT_COORDS:
                sidx = shared_counters.get(script, 0)
                shared_counters[script] = sidx + 1
                pts = SINNOH_SHARED_SCRIPT_COORDS[(hname, script)]
                if sidx < len(pts):
                    anchor = pts[sidx]
                    is_explicit = True
                    used_shared_scripts[(hname, script)] = used_shared_scripts.get((hname, script), 0) + 1
            elif (hname, script) in SINNOH_ACTOR_EXPLICIT_COORDS:
                anchor = SINNOH_ACTOR_EXPLICIT_COORDS[(hname, script)]
                is_explicit = True
                used_explicit_actors.add((hname, script))
            elif script == "HorizonSinnoh_Nurse":
                for dx, dy, ds, dg in donor_objs:
                    if "Nurse" in ds or "NURSE" in dg:
                        anchor = (dx, dy)
                        break
                if anchor is None:
                    anchor = (3, 2) if hname == "POKEMON_LEAGUE_NORTH_POKECENTER_1F" else (7, 2)
            elif script in ("HorizonSinnoh_Mart", "HorizonM3_Clerk"):
                for dx, dy, ds, dg in donor_objs:
                    if "Clerk" in ds or "MART" in dg:
                        anchor = (dx, dy)
                        break
                if anchor is None:
                    anchor = (1, 3)
            elif script == "HorizonSinnoh_Offline":
                anchor = offline_slots[offline_idx % len(offline_slots)]
                offline_idx += 1
            else:
                # Prefer an unused Morti donor object coordinate on this map, else scaled original coordinate
                while donor_generic_idx < len(donor_objs):
                    dx, dy, _, dg = donor_objs[donor_generic_idx]
                    donor_generic_idx += 1
                    if "BOAT" not in dg and (dx, dy) not in used_coords and (dx, dy) not in warp_coords:
                        anchor = (dx, dy)
                        break
                if anchor is None:
                    anchor = (min(max(1, int(obj["x"])), max(1, w - 2)), min(max(1, int(obj["y"])), max(1, h - 2)))

            chosen: tuple[int, int] | None = None
            if anchor is not None:
                ax, ay = anchor
                in_bounds = 0 <= ax < w and 0 <= ay < h
                free = (ax, ay) not in used_coords and (ax, ay) not in warp_coords
                if in_bounds and free:
                    cand_elev = _actor_elevation_for_tile(ax, ay)
                    if is_counter_actor:
                        if _counter_actor_accessible(
                            ax, ay, cand_elev, reach, cells, w, h, pri_behs, sec_behs, counter_beh
                        ):
                            chosen = (ax, ay)
                    else:
                        coll = _grid_collision(cells, w, ax, ay)
                        beh = _grid_behavior(cells, w, ax, ay, pri_behs, sec_behs)
                        has_adj = any(
                            0 <= ax + dx < w
                            and 0 <= ay + dy < h
                            and (ax + dx, ay + dy) in reach
                            and (ax + dx, ay + dy) not in warp_coords
                            and _elevations_compatible(cand_elev, _grid_elevation(cells, w, ax + dx, ay + dy))
                            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        )
                        if (
                            coll == 0
                            and beh not in surf_beh_ids
                            and (rock_climb_beh is None or beh != rock_climb_beh)
                            and (ax, ay) in reach
                            and has_adj
                        ):
                            chosen = (ax, ay)

            if chosen is None:
                if is_explicit:
                    raise ValueError(
                        f"{hname}: explicit actor coordinate {anchor} for '{script}' failed placement validation"
                    )
                fallback_target = anchor if anchor is not None else (w // 2, h // 2)
                chosen = _find_nearest_open_tile(
                    cells,
                    w,
                    h,
                    fallback_target,
                    reach,
                    used_coords | warp_coords,
                    surf_behs=surf_beh_ids,
                    pri_behs=pri_behs,
                    sec_behs=sec_behs,
                    rock_climb_beh=rock_climb_beh,
                )
                fallback_snapped_actors.append(
                    {
                        "map": hname,
                        "script": script,
                        "target": [fallback_target[0], fallback_target[1]],
                        "placed": [chosen[0], chosen[1]],
                    }
                )

            obj["x"], obj["y"] = chosen[0], chosen[1]
            obj["elevation"] = _actor_elevation_for_tile(chosen[0], chosen[1])
            if script in ("HorizonM3_Clerk", "HorizonSinnoh_CanalaveBoat"):
                obj.update(movement_type="MOVEMENT_TYPE_FACE_RIGHT", movement_range_x=0, movement_range_y=0)
            used_coords.add(chosen)

        # Remap bg_events cleanly
        new_bgs = []
        for bg in mdata.get("bg_events") or []:
            bscript = bg.get("script") or ""
            if (hname, bscript) in SINNOH_BG_EXPLICIT_COORDS:
                bx, by = SINNOH_BG_EXPLICIT_COORDS[(hname, bscript)]
                used_explicit_bgs.add((hname, bscript))
            else:
                bx, by = min(max(0, int(bg["x"])), w - 1), min(max(0, int(bg["y"])), h - 1)
            new_bgs.append(dict(bg, x=bx, y=by, elevation=0))
        mdata["bg_events"] = new_bgs

    # Assert every explicit actor, shared-script, and bg_event coordinate key was matched & used
    unused_explicit_actors = sorted(set(SINNOH_ACTOR_EXPLICIT_COORDS) - used_explicit_actors)
    if unused_explicit_actors:
        raise ValueError(f"Unused SINNOH_ACTOR_EXPLICIT_COORDS key(s): {unused_explicit_actors}")
    mismatched_shared = [
        (key, used_shared_scripts.get(key, 0), len(pts))
        for key, pts in sorted(SINNOH_SHARED_SCRIPT_COORDS.items())
        if used_shared_scripts.get(key, 0) != len(pts)
    ]
    if mismatched_shared:
        raise ValueError(f"Mismatched SINNOH_SHARED_SCRIPT_COORDS usage: {mismatched_shared}")
    unused_explicit_bgs = sorted(set(SINNOH_BG_EXPLICIT_COORDS) - used_explicit_bgs)
    if unused_explicit_bgs:
        raise ValueError(f"Unused SINNOH_BG_EXPLICIT_COORDS key(s): {unused_explicit_bgs}")

    # Write all 355 updated Sinnoh map.json files
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        _write_json(hz_paths[hname], hz_maps[hname])

    # 5. Remap all Sinnoh heal_locations.json entries (Twinleaf Guest House + 14 Pokemon Centers + 15 Fly points)
    heals_path = tree / "src" / "data" / "heal_locations.json"
    heals_json = json.loads(heals_path.read_text(encoding="utf-8"))
    respawn_coords: dict[str, tuple[int, int]] = {}
    fly_coords: dict[str, tuple[int, int]] = {}

    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        if hname == "TwinleafTown_GuestHouse_1F":
            host = hz_maps[hname]["object_events"][0]
            respawn_coords[expected_map_ids[hname]] = (int(host["x"]), int(host["y"]) + 1)
        elif "POKECENTER_1F" in hname or "PokemonCenter_1F" in hname:
            nurse = next(o for o in hz_maps[hname]["object_events"] if o.get("script") == "HorizonSinnoh_Nurse")
            respawn_coords[expected_map_ids[hname]] = (int(nurse["x"]), int(nurse["y"]) + 2)

    for town_name, door_target in (
        ("TwinleafTown", "TwinleafTown_GuestHouse_1F"),
        ("SandgemTown", "SandgemTown_PokemonCenter_1F"),
        ("JUBILIFE_CITY", "JUBILIFE_CITY_POKECENTER_1F"),
        ("OREBURGH_CITY", "OREBURGH_CITY_POKECENTER_1F"),
        ("FLOAROMA_TOWN", "FLOAROMA_TOWN_POKECENTER_1F"),
        ("ETERNA_CITY", "ETERNA_CITY_POKECENTER_1F"),
        ("HEARTHOME_CITY", "HEARTHOME_CITY_POKECENTER_1F"),
        ("SOLACEON_TOWN", "SOLACEON_TOWN_POKECENTER_1F"),
        ("VEILSTONE_CITY", "VEILSTONE_CITY_POKECENTER_1F"),
        ("PASTORIA_CITY", "PASTORIA_CITY_POKECENTER_1F"),
        ("CELESTIC_TOWN", "CELESTIC_TOWN_POKECENTER_1F"),
        ("CANALAVE_CITY", "CANALAVE_CITY_POKECENTER_1F"),
        ("SNOWPOINT_CITY", "SNOWPOINT_CITY_POKECENTER_1F"),
        ("SUNYSHORE_CITY", "SUNYSHORE_CITY_POKECENTER_1F"),
        ("POKEMON_LEAGUE", "POKEMON_LEAGUE_SOUTH_POKECENTER_1F"),
    ):
        target_id = expected_map_ids[door_target]
        door = next(w for w in hz_maps[town_name]["warp_events"] if w["dest_map"] == target_id)
        fx, fy = int(door["x"]), int(door["y"]) + 1
        tw, th, tcells, *_ = grids[town_name]
        if not (0 <= fx < tw and 0 <= fy < th) or _grid_collision(tcells, tw, fx, fy) != 0:
            raise ValueError(f"{town_name}: Fly landing ({fx},{fy}) south of {door_target} door is not walkable")
        fly_coords[expected_map_ids[town_name]] = (fx, fy)

    for hl in heals_json["heal_locations"]:
        hid = hl.get("id", "")
        mid = hl.get("map", "")
        if hid.startswith("HEAL_LOCATION_FLY_SINNOH_") and mid in fly_coords:
            fx, fy = fly_coords[mid]
            if fx > 127 or fy > 127:
                raise ValueError(f"{hid}: Fly coordinates ({fx},{fy}) exceed signed 8-bit warp limit")
            hl["x"], hl["y"] = fx, fy
        elif hid.startswith("HEAL_LOCATION_SINNOH_") and mid in respawn_coords:
            rx, ry = respawn_coords[mid]
            if rx > 127 or ry > 127:
                raise ValueError(f"{hid}: respawn coordinates ({rx},{ry}) exceed signed 8-bit warp limit")
            hl["x"], hl["y"] = rx, ry
            if "respawn_x" in hl:
                hl["respawn_x"], hl["respawn_y"] = rx, ry
    _write_json(heals_path, heals_json)

    # 6. Remap hardcoded Sinnoh coordinates in staged scripts & C sources (M5 tree only!)
    # 6a. data/scripts/horizon_sinnoh.inc (Iron Island <-> Canalave City ferry)
    sinnoh_inc = tree / "data" / "scripts" / "horizon_sinnoh.inc"
    if sinnoh_inc.is_file():
        stxt = sinnoh_inc.read_text(encoding="utf-8")
        stxt, n1 = re.subn(
            r"\twarp MAP_SINNOH_IRON_ISLAND, 255, \d+, \d+",
            "\twarp MAP_SINNOH_IRON_ISLAND, 255, 4, 22",
            stxt,
        )
        stxt, n2 = re.subn(
            r"\twarp MAP_SINNOH_CANALAVE_CITY, 255, \d+, \d+",
            "\twarp MAP_SINNOH_CANALAVE_CITY, 255, 13, 47",
            stxt,
        )
        if n1 != 1 or n2 != 1:
            raise ValueError(f"Expected 1 IronIsland & 1 CanalaveCity ferry warp in horizon_sinnoh.inc, got {n1}/{n2}")
        sinnoh_inc.write_text(stxt, encoding="utf-8")

    # 6b. data/maps/Sinnoh_SENDOFF_SPRING/scripts.inc (escape warp -> SpringPath south of cave entrance)
    sendoff_scripts = tree / "data" / "maps" / "Sinnoh_SENDOFF_SPRING" / "scripts.inc"
    if sendoff_scripts.is_file():
        sp_w0 = hz_maps["SPRING_PATH"]["warp_events"][0]
        esc_x, esc_y = int(sp_w0["x"]), int(sp_w0["y"]) + 1
        stxt = sendoff_scripts.read_text(encoding="utf-8")
        stxt, n_esc = re.subn(
            r"\tsetescapewarp MAP_SINNOH_SPRING_PATH, 255, \d+, \d+",
            f"\tsetescapewarp MAP_SINNOH_SPRING_PATH, 255, {esc_x}, {esc_y}",
            stxt,
        )
        if n_esc != 1:
            raise ValueError(f"Expected 1 setescapewarp in Sinnoh_SENDOFF_SPRING/scripts.inc, found {n_esc}")
        sendoff_scripts.write_text(stxt, encoding="utf-8")

    # 6c. All 5 building elevators + floor scripts.inc (setdynamicwarp coords)
    for elev_h, floors in _BUILDING_ELEVATORS.items():
        elev_script_path = tree / "data" / "maps" / sinnoh_horizon_dir_name(elev_h) / "scripts.inc"
        etxt = elev_script_path.read_text(encoding="utf-8")
        for fl_h, fx, fy in floors:
            fl_mid = expected_map_ids[fl_h]
            etxt, n_e = re.subn(
                rf"\tsetdynamicwarp {re.escape(fl_mid)}, 255, \d+, \d+",
                f"\tsetdynamicwarp {fl_mid}, 255, {fx}, {fy}",
                etxt,
            )
            if n_e != 1:
                raise ValueError(f"{elev_script_path}: expected 1 setdynamicwarp for {fl_mid}, found {n_e}")
            fl_script_path = tree / "data" / "maps" / sinnoh_horizon_dir_name(fl_h) / "scripts.inc"
            if fl_script_path.is_file():
                ftxt = fl_script_path.read_text(encoding="utf-8")
                ftxt, n_f = re.subn(
                    rf"\tsetdynamicwarp {re.escape(fl_mid)}, 255, \d+, \d+",
                    f"\tsetdynamicwarp {fl_mid}, 255, {fx}, {fy}",
                    ftxt,
                )
                if n_f != 1:
                    raise ValueError(f"{fl_script_path}: expected 1 setdynamicwarp for {fl_mid}, found {n_f}")
                fl_script_path.write_text(ftxt, encoding="utf-8")
        elev_script_path.write_text(etxt, encoding="utf-8")

    # 6d. src/field_control_avatar.c (sSinnohStoryWarps[] for Verity/Valor/Acuity/Spear Pillar state alternates)
    story_warp_alternates: list[tuple[str, int, str, int]] = [
        ("VerityLakefront", donor_idx_to_new[("VerityLakefront", 0)], "LAKE_VERITY_LOW_WATER", donor_idx_to_new[("LAKE_VERITY_LOW_WATER", 0)]),
        ("VerityLakefront", donor_idx_to_new[("VerityLakefront", 1)], "LAKE_VERITY_LOW_WATER", donor_idx_to_new[("LAKE_VERITY_LOW_WATER", 1)]),
        ("MT_CORONET_6F", donor_idx_to_new[("MT_CORONET_6F", 1)], "SPEAR_PILLAR_DISTORTED", donor_idx_to_new[("SPEAR_PILLAR_DISTORTED", 0)]),
        ("VALOR_CAVERN", donor_idx_to_new[("VALOR_CAVERN", 0)], "LAKE_VALOR_DRAINED", donor_idx_to_new[("LAKE_VALOR_DRAINED", 1)]),
        ("VALOR_LAKEFRONT", donor_idx_to_new[("VALOR_LAKEFRONT", 0)], "LAKE_VALOR_DRAINED", donor_idx_to_new[("LAKE_VALOR_DRAINED", 0)]),
        ("VALOR_LAKEFRONT", donor_idx_to_new[("VALOR_LAKEFRONT", 1)], "LAKE_VALOR_DRAINED", donor_idx_to_new[("LAKE_VALOR_DRAINED", 2)]),
        ("ACUITY_LAKEFRONT", donor_idx_to_new[("ACUITY_LAKEFRONT", 0)], "LAKE_ACUITY_LOW_WATER", 0),
        ("ACUITY_LAKEFRONT", donor_idx_to_new[("ACUITY_LAKEFRONT", 1)], "LAKE_ACUITY_LOW_WATER", 1),
    ]
    flag_by_src = {
        "VerityLakefront": "HORIZON_SINNOH_VERITY_CRISIS",
        "MT_CORONET_6F": "HORIZON_SINNOH_DISTORTED_SUMMIT",
        "VALOR_CAVERN": "HORIZON_SINNOH_VALOR_CRISIS",
        "VALOR_LAKEFRONT": "HORIZON_SINNOH_VALOR_CRISIS",
        "ACUITY_LAKEFRONT": "HORIZON_SINNOH_ACUITY_CRISIS",
    }
    fca_path = tree / "src" / "field_control_avatar.c"
    if fca_path.is_file():
        fca_txt = fca_path.read_text(encoding="utf-8")
        new_rows = "\n".join(
            f"    {{ {expected_map_ids[src_h]}, {src_wi}, {flag_by_src[src_h]}, "
            f"{{ .mapGroup = MAP_GROUP({expected_map_ids[alt_h]}), "
            f".mapNum = MAP_NUM({expected_map_ids[alt_h]}), .warpId = {alt_wi} }} }},"
            for src_h, src_wi, alt_h, alt_wi in story_warp_alternates
        )
        fca_txt, n_sw = re.subn(
            r"\} sSinnohStoryWarps\[\] = \{.*?\n\};",
            f"}} sSinnohStoryWarps[] = {{\n{new_rows}\n}};",
            fca_txt,
            flags=re.S,
        )
        if n_sw != 1:
            raise ValueError(f"Expected 1 sSinnohStoryWarps[] table in {fca_path}, found {n_sw}")
        fca_path.write_text(fca_txt, encoding="utf-8")

    # 6e. src/horizon/horizon_gba_m5.c (CanalaveCity <-> CanalaveHarbor arrival facing coords)
    m5_c = tree / "src" / "horizon" / "horizon_gba_m5.c"
    if m5_c.is_file():
        _replace_once_text(
            m5_c,
            "    case MAP_SINNOH_CANALAVE_CITY:\n"
            "        if (gSaveBlock1Ptr->pos.x == 11 && gSaveBlock1Ptr->pos.y == 47\n"
            "            && MatchesArrivalWarp(MAP_SINNOH_CANALAVE_HARBOR, 11, 46))\n"
            "            return DIR_WEST;\n"
            "        break;",
            "    case MAP_SINNOH_CANALAVE_CITY:\n"
            "        if (gSaveBlock1Ptr->pos.x == 15 && gSaveBlock1Ptr->pos.y == 47\n"
            "            && MatchesArrivalWarp(MAP_SINNOH_CANALAVE_HARBOR, 15, 46))\n"
            "            return DIR_WEST;\n"
            "        break;",
        )

    # 7. Run comprehensive build-time integrity, single-seed global reachability & OBJ-palette validator
    from .world_championship_m5 import overworld_palette_budget

    palette_budget = overworld_palette_budget(tree, hz_maps)
    validation = validate_sinnoh_morti_conversion(
        tree,
        expected_map_ids=expected_map_ids,
        staged_dir_by_symbol=staged_dir_by_symbol,
        palette_budget=palette_budget,
        story_warp_alternates=story_warp_alternates,
    )

    # Export remapped Sinnoh story/gym/gift actor coordinates for M5 verification & receipt
    remapped_story_actors: dict[str, dict] = {}
    remapped_actors_by_map_script: dict[str, dict] = {}
    for hname in EXPECTED_HORIZON_SINNOH_MAPS:
        mdata = hz_maps[hname]
        for idx, obj in enumerate(mdata.get("object_events") or [], 1):
            script = obj.get("script") or ""
            if script.startswith(("HorizonM3_", "HorizonSinnoh_", "HorizonWorld_")) and script not in (
                "HorizonSinnoh_Neutral",
                "HorizonSinnoh_Nurse",
                "HorizonSinnoh_Mart",
                "HorizonSinnoh_Offline",
            ):
                rec = {
                    "map": mdata["id"],
                    "x": int(obj["x"]),
                    "y": int(obj["y"]),
                    "elevation": int(obj.get("elevation", 3)),
                    "local_id": idx,
                    "script": script,
                }
                ms_key = f"{mdata['id']}:{script}"
                remapped_actors_by_map_script.setdefault(ms_key, rec)
                key = script.split("_", 1)[1]
                remapped_story_actors.setdefault(key, rec)

    return {
        "mode": "sinnoh_morti_native_emerald",
        "field_plans": field_plans,
        "morti_commit": MORTI_COMMIT,
        "maps_total": len(EXPECTED_HORIZON_SINNOH_MAPS),
        "morti_layouts_swapped": swapped_count,
        "retained_horizon_maps": len(RETAINED_HORIZON_SINNOH_MAPS),
        "cropped_layouts": sorted(MORTI_LAYOUT_CROPS.keys()),
        "windworks_rotors": windworks_report,
        "tilesets": {
            "primary_count": tileset_report["primary_count"],
            "secondary_count": tileset_report["secondary_count"],
            "total_tilesets": tileset_report["total_tilesets"],
            "staged_anim_frames": tileset_report["staged_anim_frames"],
            "custom_callbacks": tileset_report["custom_callbacks"],
            "reused_builtin_callbacks": tileset_report["reused_builtin_callbacks"],
        },
        "fly_coords": fly_coords,
        "respawn_coords": respawn_coords,
        "story_actors": remapped_story_actors,
        "actors_by_map_script": remapped_actors_by_map_script,
        "fallback_snapped_count": len(fallback_snapped_actors),
        "fallback_snapped_actors": fallback_snapped_actors,
        "obj_palette_budget": palette_budget,
        "validation": validation,
        "findings": {},
    }


__all__ = [
    "EXPECTED_HORIZON_SINNOH_MAPS",
    "MORTI_BEHAVIOR_NAME_ADAPTERS",
    "MORTI_BUILTIN_1172_CALLBACKS",
    "MORTI_COMMIT",
    "MORTI_CUSTOM_ANIM_CALLBACK_NAMES",
    "MORTI_LAYOUT_CROPS",
    "MORTI_UNUSED_SCRATCH_ATTRS",
    "PRIMARY_METATILE_LIMIT",
    "PRIMARY_PAL_COUNT",
    "PRIMARY_TILE_LIMIT",
    "RETAINED_HORIZON_SINNOH_MAPS",
    "SECONDARY_METATILE_LIMIT",
    "SECONDARY_PAL_COUNT",
    "SECONDARY_TILE_LIMIT",
    "SINNOH_ACTOR_EXPLICIT_COORDS",
    "SINNOH_BG_EXPLICIT_COORDS",
    "SINNOH_MORTI_MAPS",
    "TOTAL_PAL_SLOTS",
    "VALID_1172_BEHAVIOR_COUNT",
    "VALID_EMERALD_LAYER_TYPES",
    "WINDWORKS_ROTOR_FIRST_SECONDARY_TILE",
    "WINDWORKS_ROTOR_FIRST_VRAM_TILE",
    "convert_sinnoh_morti",
    "crop_morti_blockdata",
    "extract_morti_archive",
    "load_metatile_behavior_names",
    "load_morti_lock_commit",
    "load_sinnoh_gym_tiles",
    "morti_symbol_stem",
    "required_morti_paths",
    "simulate_morti_gym_load_overlay",
    "sinnoh_horizon_dir_name",
    "stage_morti_tilesets",
    "validate_emerald_metatile_attributes",
    "validate_manifest",
    "validate_sinnoh_morti_conversion",
    "verify_morti_behaviors",
    "verify_placed_map_behaviors",
]
