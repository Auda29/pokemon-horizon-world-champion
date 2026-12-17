"""Johto Native GBA Overhaul (Milestone M5.5g) via pinned pokehns-expansion.

Reads pinned pokehns-expansion data strictly via ``git --no-optional-locks archive``,
translates HnS metatile behaviors by enum name against pokeemerald-expansion 1.17.2,
converts 2-byte Emerald u16 metatile attributes into 1.17.2 4-byte FRLG u32 attributes
(unlocking native 640/384 tiles & 7/6 palettes via ``isFrlg = TRUE`` without editing
``src/fieldmap.c``), stages namespaced ``gTileset_Hns*`` assets and animations, patches
``tools/mapjson/mapjson.cpp`` for explicit HnS layout IDs, swaps all 151 Horizon Johto
maps onto native HnS layouts (retaining native Emerald 2F Pokemon Centers), remaps
outdoor connections, warps (including fall-hole landing pads and Kanto Route 22/23 links),
actors, ``bg_events``, heal/Fly locations, and hardcoded Johto coordinates, and runs a
strict single-seed global multi-map elevation-aware, ``MB_ICE``-aware, ``MB_COUNTER``-aware,
and ``bg_event``-aware integrity validator at build time.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Collection, Iterable, Mapping
import io
import json
from pathlib import Path
import re
import shutil
from struct import iter_unpack, pack, unpack_from
import subprocess
import tarfile
import tempfile

from .johto_hns_map import EXPECTED_HORIZON_JOHTO_MAPS, JOHTO_HNS_MAPS, validate_manifest

_REPO_ROOT = Path(__file__).resolve().parents[2]
_ENGINE_LOCK_PATH = _REPO_ROOT / "config" / "gba-engine.lock.json"


def load_hns_lock_commit(lock_path: Path | None = None) -> str:
    """Read the pinned ``donors.johto_gba.commit`` SHA from ``config/gba-engine.lock.json``."""
    path = _ENGINE_LOCK_PATH if lock_path is None else Path(lock_path)
    lock = json.loads(path.read_text(encoding="utf-8"))
    commit = lock["donors"]["johto_gba"]["commit"]
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"Invalid pinned donors.johto_gba.commit in {path}: {commit!r}")
    return commit


HNS_COMMIT = load_hns_lock_commit()
PRIMARY_TILE_LIMIT = 640
SECONDARY_TILE_LIMIT = 384
PRIMARY_METATILE_LIMIT = 640
SECONDARY_METATILE_LIMIT = 384
PRIMARY_PAL_COUNT = 7
SECONDARY_PAL_COUNT = 6
TOTAL_PAL_SLOTS = 16
VALID_1172_BEHAVIOR_COUNT = 0xF0  # 0x00..0xEF in pokeemerald-expansion 1.17.2

# Explicit HnS behavior name -> pokeemerald-expansion 1.17.2 behavior name adapters.
# Every HnS behavior whose enum name differs from 1.17.2 (or whose 1.17.2 semantics
# lose a critical flag, such as MB_MOUNTAIN_TOP losing TILE_FLAG_HAS_ENCOUNTERS in
# Ice Path) must be declared here; any unadapted name mismatch raises ValueError.
HNS_BEHAVIOR_NAME_ADAPTERS: dict[str, str] = {
    "MB_MOUNTAIN_TOP": "MB_CAVE",  # 0x0C -> 0x08: retains TILE_FLAG_HAS_ENCOUNTERS across all 705 Ice Path tiles (0 outdoor uses)
    "MB_BOOKSHELF_GREEN": "MB_BOOKSHELF",  # 0x81 -> 0xE1
    "MB_SHOP_SHELF_DEPARTMENT": "MB_SHOP_SHELF",  # 0x82 -> 0xE5
    "MB_SHOP_SHELF_DEPARTMENT_FORWARD": "MB_SHOP_SHELF",  # 0x9F -> 0xE5
    # Preserve directional north-blocking collision (MetatileBehavior_IsNorthBlocked)
    # without engine patches: 0xD7 has 0 map uses; 0xD8 sits on 143 cliff-rim tiles in
    # Slowpoke Well / Mt. Mortar (incl. 10 passable-north edges) where open cave floor
    # still provides wild encounters.
    "MB_TALL_GRASS_IMPASSABLE_NORTH": "MB_IMPASSABLE_NORTH",  # 0xD7 -> 0x33: preserves north block (0 uses; drops grass encounters if ever placed)
    "MB_CAVE_IMPASSABLE_NORTH": "MB_IMPASSABLE_NORTH",  # 0xD8 -> 0x33: preserves north block on 143 rim tiles (drops rim-only encounters)
    "MB_HEADBUTT_TREE": "MB_NORMAL",  # 0xF0 -> 0x00 (tree collision lives in map.bin)
    # 0xF1 -> 0x6C: TILE_FLAG_SURFABLE + IsNonAnimDoor warp + DIR_SOUTH exit (fires on step onto warp cell rather than north-press only)
    "MB_WATER_NORTH_ARROW_WARP": "MB_WATER_DOOR",
    "MB_BRIDGE_OVER_ICE": "MB_NORMAL",  # 0xF2 -> 0x00 (0 uses in the 151 mapped maps; drops HnS under-bridge ice check)
}

# Explicit unreferenced Porymap scratch slots present only in unused tail metatiles of donor sets.
HNS_UNUSED_SCRATCH_IDS: dict[int, str] = {
    0xF4: "MB_NORMAL",  # unreferenced Porymap scratch slot (gTileset_IndigoPlateau_Hns)
    0xFC: "MB_NORMAL",  # unreferenced Porymap scratch slot (gTileset_EcruteakTheater_Hns)
    0xFE: "MB_NORMAL",  # unreferenced Porymap scratch slot (gTileset_Cave_Gray_Hns)
    0xFF: "MB_NORMAL",  # MB_INVALID / unreferenced Porymap tail slot
}

# Donor tileset animation callback -> Horizon namespaced callback in src/tileset_anims.c.
HNS_ANIM_CALLBACK_NAMES: dict[str, str] = {
    "InitTilesetAnim_JohtoGeneral": "InitTilesetAnim_HnsJohtoGeneral",
    "InitTilesetAnim_NationalPark": "InitTilesetAnim_HnsNationalPark",
    "InitTilesetAnim_EcruteakTheater": "InitTilesetAnim_HnsEcruteakTheater",
    "InitTilesetAnim_AzaleaTownGym": "InitTilesetAnim_HnsAzaleaTownGym",
    "InitTilesetAnim_BlackthornGym": "InitTilesetAnim_HnsBlackthornGym",
}

# Animation PNG asset specs per donor callback: (role, src_tileset_dir, anim_subdir, frame_count).
_ANIM_ASSET_SPECS: dict[str, tuple[tuple[str, str, str, int], ...]] = {
    "InitTilesetAnim_JohtoGeneral": (
        ("primary", "johto_general_hns", "flower", 5),
        ("primary", "johto_general_hns", "water_current_landwatersedge", 8),
        ("primary", "johto_general_hns", "sandwatersedge", 8),
    ),
    "InitTilesetAnim_NationalPark": (
        ("secondary", "national_park_hns", "large_fountain", 4),
        ("secondary", "national_park_hns", "small_fountain", 5),
        ("secondary", "national_park_hns", "red_flower", 3),
        ("secondary", "national_park_hns", "yellow_flower", 3),
    ),
    "InitTilesetAnim_EcruteakTheater": (
        ("secondary", "ecruteak_theater_hns", "flower", 5),
    ),
    "InitTilesetAnim_AzaleaTownGym": (
        ("secondary", "azalea_town_gym_hns", "yellow_flower", 3),
    ),
    "InitTilesetAnim_BlackthornGym": (),  # Reuses gTilesetAnims_Lavaridge_Cave_Lava from 1.17.2.
}

_BLANK_JASC_PAL = (
    "JASC-PAL\r\n0100\r\n16\r\n" + ("0 0 0\r\n" * 16)
).encode("ascii")

_TILESET_STRUCT_RE = re.compile(
    r"const\s+struct\s+Tileset\s+(gTileset_\w+)\s*=\s*\{(.*?)\};",
    re.S,
)
_FIELD_RE = re.compile(r"\.(\w+)\s*=\s*([^,\n]+)")
_LAYOUT_ID_RE = re.compile(r"^[A-Z0-9_]+$")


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


def load_valid_1172_behaviors(header_path: Path) -> set[int]:
    """Parse valid ``MB_*`` enum IDs (excluding ``NUM_METATILE_BEHAVIORS``) from 1.17.2."""
    return set(load_metatile_behavior_names(header_path).keys())


def build_hns_behavior_table(
    hns_header: Path,
    target_header: Path,
    *,
    name_adapters: Mapping[str, str] | None = None,
    scratch_ids: Mapping[int, str] | None = None,
) -> dict[int, int]:
    """Build a strict name-based HnS -> 1.17.2 metatile behavior translation table.

    Requires exact behavior name equality between HnS and ``1.17.2`` at each enum ID
    unless the HnS behavior name is explicitly adapted in ``name_adapters`` (default
    ``HNS_BEHAVIOR_NAME_ADAPTERS``). Unreferenced Porymap scratch slots are mapped via
    ``scratch_ids`` (default ``HNS_UNUSED_SCRATCH_IDS``). Any unadapted name mismatch
    raises ``ValueError``.
    """
    hns_id_to_name = load_metatile_behavior_names(hns_header)
    target_id_to_name = load_metatile_behavior_names(target_header)
    target_name_to_id = {name: bid for bid, name in target_id_to_name.items()}

    adapters = HNS_BEHAVIOR_NAME_ADAPTERS if name_adapters is None else name_adapters
    scratch = HNS_UNUSED_SCRATCH_IDS if scratch_ids is None else scratch_ids

    table: dict[int, int] = {}
    for hns_id, hns_name in sorted(hns_id_to_name.items()):
        if hns_name in adapters:
            target_name = adapters[hns_name]
            if target_name not in target_name_to_id:
                raise ValueError(
                    f"HnS behavior 0x{hns_id:02X} ('{hns_name}') adapter target "
                    f"'{target_name}' does not exist in {target_header}"
                )
            table[hns_id] = target_name_to_id[target_name]
        else:
            target_name = target_id_to_name.get(hns_id)
            if target_name != hns_name:
                raise ValueError(
                    f"Unadapted HnS behavior mismatch at 0x{hns_id:02X}: "
                    f"HnS='{hns_name}' vs 1.17.2='{target_name}'"
                )
            table[hns_id] = hns_id

    for scratch_id, target_name in sorted(scratch.items()):
        if scratch_id in hns_id_to_name:
            raise ValueError(
                f"Scratch ID 0x{scratch_id:02X} collides with defined HnS behavior "
                f"'{hns_id_to_name[scratch_id]}'"
            )
        if target_name not in target_name_to_id:
            raise ValueError(
                f"Scratch ID 0x{scratch_id:02X} target '{target_name}' does not exist in {target_header}"
            )
        table[scratch_id] = target_name_to_id[target_name]

    return table


def emerald_attrs_to_frlg(
    raw: bytes,
    *,
    behavior_table: Mapping[int, int] | None = None,
    behavior_remap: Mapping[int, int] | None = None,
    valid_behaviors: Collection[int] | None = None,
) -> bytes:
    """Losslessly convert 2-byte Emerald u16 metatile attributes to 1.17.2 4-byte FRLG u32.

    Emerald u16 layout: bits 0-7 behavior, bits 12-15 layer type (must be in ``0..3``).
    FRLG u32 layout in pokeemerald-expansion 1.17.2:
        ``(behavior & 0xFF) | ((layer_type & 0x3) << 29)``.
    """
    if len(raw) % 2 != 0:
        raise ValueError(f"Expected even byte length for u16 metatile attributes, got {len(raw)}")
    if behavior_table is not None and behavior_remap is not None:
        raise ValueError("Pass either behavior_table or behavior_remap, not both")
    allowed = range(VALID_1172_BEHAVIOR_COUNT) if valid_behaviors is None else valid_behaviors
    out = bytearray(len(raw) * 2)
    offset = 0
    for index, (attr,) in enumerate(iter_unpack("<H", raw)):
        raw_behavior = attr & 0xFF
        if behavior_table is not None:
            if raw_behavior not in behavior_table:
                raise ValueError(
                    f"Metatile {index}: unmapped HnS behavior 0x{raw_behavior:02X}"
                )
            behavior = behavior_table[raw_behavior]
        elif behavior_remap is not None and raw_behavior in behavior_remap:
            behavior = behavior_remap[raw_behavior]
        else:
            behavior = raw_behavior
        if behavior not in allowed:
            raise ValueError(
                f"Metatile {index}: behavior 0x{behavior:02X} is not valid in pokeemerald-expansion 1.17.2"
            )
        layer_type = (attr >> 12) & 0xF
        if layer_type > 3:
            raise ValueError(
                f"Metatile {index}: layer_type {layer_type} (from attr 0x{attr:04X}) exceeds 2-bit FRLG range 0..3"
            )
        frlg_attr = (behavior & 0xFF) | (layer_type << 29)
        out[offset : offset + 4] = pack("<I", frlg_attr)
        offset += 4
    return bytes(out)


def extract_hns_archive(
    donor_repo: Path,
    commit: str,
    dest: Path,
    paths: Iterable[str],
) -> Path:
    """Extract ``paths`` from pinned ``commit`` of ``donor_repo`` via ``git archive``."""
    pinned = load_hns_lock_commit()
    if commit != pinned:
        raise ValueError(
            f"Refusing to archive unpinned pokehns-expansion commit {commit!r}; "
            f"config/gba-engine.lock.json pins {pinned!r}"
        )
    unique_paths = sorted({p.strip("/") for p in paths if p and p.strip("/")})
    if not unique_paths:
        raise ValueError("extract_hns_archive requires at least one path")
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        ["git", "--no-optional-locks", "archive", commit, "--", *unique_paths],
        cwd=Path(donor_repo),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as archive:
        archive.extractall(dest, filter="data")
    return dest


def _parse_donor_tileset_tables(hns_root: Path) -> dict[str, dict]:
    headers_txt = (hns_root / "src/data/tilesets/headers.h").read_text(encoding="utf-8")
    graphics_txt = (hns_root / "src/data/tilesets/graphics.h").read_text(encoding="utf-8")
    metatiles_txt = (hns_root / "src/data/tilesets/metatiles.h").read_text(encoding="utf-8")

    tables: dict[str, dict] = {}
    for match in _TILESET_STRUCT_RE.finditer(headers_txt):
        symbol, body = match.group(1), match.group(2)
        fields = {k: v.strip() for k, v in _FIELD_RE.findall(body)}
        tables[symbol] = {
            "fields": fields,
            "graphics_txt": graphics_txt,
            "metatiles_txt": metatiles_txt,
        }
    return tables


def _resolve_donor_tileset_assets(hns_root: Path, tables: dict[str, dict], symbol: str) -> dict:
    if symbol not in tables:
        raise ValueError(f"Unknown HnS tileset header '{symbol}'")
    entry = tables[symbol]
    fields = entry["fields"]
    graphics_txt = entry["graphics_txt"]
    metatiles_txt = entry["metatiles_txt"]

    tiles_sym = fields["tiles"]
    pals_sym = fields["palettes"]
    meta_sym = fields["metatiles"]
    attr_sym = fields["metatileAttributes"]

    tm = re.search(rf"\b{re.escape(tiles_sym)}\s*\[[^\]]*\]\s*=\s*INCBIN_U32\(\"([^\"]+)\"\)", graphics_txt)
    pm = re.search(rf"\b{re.escape(pals_sym)}\s*\[[^\]]*\]\[[^\]]*\]\s*=\s*\{{(.*?)\}};", graphics_txt, re.S)
    mm = re.search(rf"\b{re.escape(meta_sym)}\s*\[[^\]]*\]\s*=\s*INCBIN_U16\(\"([^\"]+)\"\)", metatiles_txt)
    am = re.search(rf"\b{re.escape(attr_sym)}\s*\[[^\]]*\]\s*=\s*INCBIN_(U16|U32)\(\"([^\"]+)\"\)", metatiles_txt)
    if not (tm and pm and mm and am):
        raise ValueError(f"Could not resolve asset declarations for HnS tileset '{symbol}'")
    if am.group(1) != "U16":
        raise ValueError(f"{symbol}: expected INCBIN_U16 attributes, got INCBIN_{am.group(1)}")

    tiles_rel = tm.group(1)
    png_rel = re.sub(r"\.4bpp(?:\.\w+)?$", ".png", tiles_rel)
    tileset_dir_rel = str(Path(png_rel).parent.as_posix())
    pal_rels = [
        re.sub(r"\.gbapal$", ".pal", rel)
        for rel in re.findall(r'INCBIN_U16\("([^"]+)"\)', pm.group(1))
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


def required_hns_paths(hns_root: Path | None = None) -> list[str]:
    """Return sorted repo-relative paths needed from ``pokehns-expansion`` for all 151 Johto maps."""
    paths: set[str] = {
        "data/layouts/layouts.json",
        "src/data/tilesets/headers.h",
        "src/data/tilesets/graphics.h",
        "src/data/tilesets/metatiles.h",
        "src/tileset_anims.c",
        "include/tileset_anims.h",
        "include/constants/metatile_behaviors.h",
    }
    for hns_map in JOHTO_HNS_MAPS.values():
        paths.add(f"data/maps/{hns_map}")

    if hns_root is None:
        paths.update(("data/layouts", "data/tilesets/primary", "data/tilesets/secondary"))
        return sorted(paths)

    hns_root = Path(hns_root)
    manifest_info = validate_manifest(hns_root)
    for meta in manifest_info["maps"].values():
        paths.add(str(Path(meta["blockdata_filepath"]).parent.as_posix()))
        paths.add(str(Path(meta["border_filepath"]).parent.as_posix()))

    tables = _parse_donor_tileset_tables(hns_root)
    for symbol in (*manifest_info["primary_tilesets"], *manifest_info["secondary_tilesets"]):
        info = _resolve_donor_tileset_assets(hns_root, tables, symbol)
        paths.add(info["dir_rel"])
        for rel in (info["tiles_png_rel"], info["metatiles_rel"], info["attributes_rel"], *info["palettes_rel"]):
            paths.add(str(Path(rel).parent.as_posix()))

    return sorted(paths)


def hns_symbol_stem(donor_symbol: str) -> str:
    """Convert a donor symbol like ``gTileset_Johto_General_Hns`` into ``HnsJohto_General``."""
    stem = donor_symbol
    if stem.startswith("gTileset_"):
        stem = stem[len("gTileset_") :]
    if stem.endswith("_Hns"):
        stem = stem[: -len("_Hns")]
    return f"Hns{stem}"


def _read_png_header(png_path: Path) -> tuple[int, int, int, int]:
    data = png_path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{png_path}: not a PNG file")
    width, height, depth, color_type = unpack_from(">IIBB", data, 16)
    if color_type != 3 or depth not in (4, 8):
        raise ValueError(
            f"{png_path}: expected indexed 4-bit or 8-bit PNG (color_type=3), got depth={depth} color_type={color_type}"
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


def _crop_indexed_png_to_tile_limit(src_png: Path, dst_png: Path, tile_limit: int) -> None:
    from PIL import Image

    with Image.open(src_png) as img:
        if img.mode != "P":
            raise ValueError(f"{src_png}: expected indexed palette mode 'P', got '{img.mode}'")
        width, _ = img.size
        tiles_per_row = width // 8
        if tile_limit % tiles_per_row != 0:
            raise ValueError(
                f"{src_png}: tile_limit {tile_limit} not divisible by tiles_per_row {tiles_per_row}"
            )
        new_height = (tile_limit // tiles_per_row) * 8
        cropped = img.crop((0, 0, width, new_height))
        cropped.save(dst_png)


def _insert_before_include_guard_end(path: Path, block: str) -> None:
    text = path.read_text(encoding="utf-8")
    idx = text.rfind("#endif")
    if idx == -1:
        path.write_text(text.rstrip() + "\n\n" + block.strip() + "\n", encoding="utf-8")
    else:
        before = text[:idx].rstrip()
        after = text[idx:]
        path.write_text(before + "\n\n" + block.strip() + "\n\n" + after, encoding="utf-8")


def _build_tileset_anims_c(requested_callbacks: Collection[str], dir_map: Mapping[str, str]) -> str:
    """Build clean, warning-free C implementations for requested Johto HnS animation callbacks."""
    unknown = sorted(cb for cb in requested_callbacks if cb not in HNS_ANIM_CALLBACK_NAMES)
    if unknown:
        raise ValueError(f"Unsupported HnS animation callback(s): {unknown}")

    sections: list[str] = ["// M5.5g Johto HnS tileset animations (640/384 isFrlg layout)"]

    if "InitTilesetAnim_JohtoGeneral" in requested_callbacks:
        base = dir_map["gTileset_Johto_General_Hns"]
        sections.append(
            f"""static void TilesetAnim_HnsJohtoGeneral(u16 timer);
static void QueueAnimTiles_HnsJohtoGeneral_Flower(u16 timer);
static void QueueAnimTiles_HnsJohtoGeneral_SandWaterEdge(u16 timer);
static void QueueAnimTiles_HnsJohtoGeneral_LandWaterEdge(u16 timer);
static void QueueAnimTiles_HnsJohtoGeneral_Waterfall(u16 timer);

static const u16 sHnsJohtoGeneral_Flower_Frame0[] = INCGFX_U16("{base}/anim/flower/0.png", ".4bpp");
static const u16 sHnsJohtoGeneral_Flower_Frame1[] = INCGFX_U16("{base}/anim/flower/1.png", ".4bpp");
static const u16 sHnsJohtoGeneral_Flower_Frame2[] = INCGFX_U16("{base}/anim/flower/2.png", ".4bpp");
static const u16 sHnsJohtoGeneral_Flower_Frame3[] = INCGFX_U16("{base}/anim/flower/3.png", ".4bpp");
static const u16 sHnsJohtoGeneral_Flower_Frame4[] = INCGFX_U16("{base}/anim/flower/4.png", ".4bpp");

static const u16 *const sHnsJohtoGeneral_Flower[] = {{
    sHnsJohtoGeneral_Flower_Frame0,
    sHnsJohtoGeneral_Flower_Frame1,
    sHnsJohtoGeneral_Flower_Frame2,
    sHnsJohtoGeneral_Flower_Frame3,
    sHnsJohtoGeneral_Flower_Frame4,
}};

static const u16 sHnsJohtoGeneral_WaterCurrent_Frame0[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/0.png", ".4bpp");
static const u16 sHnsJohtoGeneral_WaterCurrent_Frame1[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/1.png", ".4bpp");
static const u16 sHnsJohtoGeneral_WaterCurrent_Frame2[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/2.png", ".4bpp");
static const u16 sHnsJohtoGeneral_WaterCurrent_Frame3[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/3.png", ".4bpp");
static const u16 sHnsJohtoGeneral_WaterCurrent_Frame4[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/4.png", ".4bpp");
static const u16 sHnsJohtoGeneral_WaterCurrent_Frame5[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/5.png", ".4bpp");
static const u16 sHnsJohtoGeneral_WaterCurrent_Frame6[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/6.png", ".4bpp");
static const u16 sHnsJohtoGeneral_WaterCurrent_Frame7[] = INCGFX_U16("{base}/anim/water_current_landwatersedge/7.png", ".4bpp");

static const u16 *const sHnsJohtoGeneral_WaterCurrent[] = {{
    sHnsJohtoGeneral_WaterCurrent_Frame0,
    sHnsJohtoGeneral_WaterCurrent_Frame1,
    sHnsJohtoGeneral_WaterCurrent_Frame2,
    sHnsJohtoGeneral_WaterCurrent_Frame3,
    sHnsJohtoGeneral_WaterCurrent_Frame4,
    sHnsJohtoGeneral_WaterCurrent_Frame5,
    sHnsJohtoGeneral_WaterCurrent_Frame6,
    sHnsJohtoGeneral_WaterCurrent_Frame7,
}};

static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame0[] = INCGFX_U16("{base}/anim/sandwatersedge/0.png", ".4bpp");
static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame1[] = INCGFX_U16("{base}/anim/sandwatersedge/1.png", ".4bpp");
static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame2[] = INCGFX_U16("{base}/anim/sandwatersedge/2.png", ".4bpp");
static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame3[] = INCGFX_U16("{base}/anim/sandwatersedge/3.png", ".4bpp");
static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame4[] = INCGFX_U16("{base}/anim/sandwatersedge/4.png", ".4bpp");
static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame5[] = INCGFX_U16("{base}/anim/sandwatersedge/5.png", ".4bpp");
static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame6[] = INCGFX_U16("{base}/anim/sandwatersedge/6.png", ".4bpp");
static const u16 sHnsJohtoGeneral_SandWaterEdge_Frame7[] = INCGFX_U16("{base}/anim/sandwatersedge/7.png", ".4bpp");

static const u16 *const sHnsJohtoGeneral_SandWaterEdge[] = {{
    sHnsJohtoGeneral_SandWaterEdge_Frame0,
    sHnsJohtoGeneral_SandWaterEdge_Frame1,
    sHnsJohtoGeneral_SandWaterEdge_Frame2,
    sHnsJohtoGeneral_SandWaterEdge_Frame3,
    sHnsJohtoGeneral_SandWaterEdge_Frame4,
    sHnsJohtoGeneral_SandWaterEdge_Frame5,
    sHnsJohtoGeneral_SandWaterEdge_Frame6,
    sHnsJohtoGeneral_SandWaterEdge_Frame7,
}};

void InitTilesetAnim_HnsJohtoGeneral(void)
{{
    sPrimaryTilesetAnimCounter = 0;
    sPrimaryTilesetAnimCounterMax = 256;
    sPrimaryTilesetAnimCallback = TilesetAnim_HnsJohtoGeneral;
}}

static void TilesetAnim_HnsJohtoGeneral(u16 timer)
{{
    if (timer % 8 == 0)
        QueueAnimTiles_HnsJohtoGeneral_SandWaterEdge(timer >> 3);
    if (timer % 16 == 1)
        QueueAnimTiles_HnsJohtoGeneral_LandWaterEdge(timer >> 4);
    if (timer % 16 == 2)
        QueueAnimTiles_HnsJohtoGeneral_Flower(timer >> 4);
    if (timer % 16 == 3)
        QueueAnimTiles_HnsJohtoGeneral_Waterfall(timer / 16);
}}

static void QueueAnimTiles_HnsJohtoGeneral_Flower(u16 timer)
{{
    u16 i = timer % ARRAY_COUNT(sHnsJohtoGeneral_Flower);
    AppendTilesetAnimToBuffer(sHnsJohtoGeneral_Flower[i], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(508)), 4 * TILE_SIZE_4BPP);
}}

static void QueueAnimTiles_HnsJohtoGeneral_SandWaterEdge(u16 timer)
{{
    u16 i = timer % ARRAY_COUNT(sHnsJohtoGeneral_SandWaterEdge);
    AppendTilesetAnimToBuffer(sHnsJohtoGeneral_SandWaterEdge[i], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(416)), 18 * TILE_SIZE_4BPP);
}}

static void QueueAnimTiles_HnsJohtoGeneral_LandWaterEdge(u16 timer)
{{
    // Matches pokehns-expansion src/tileset_anims.c:1648-1651 verbatim (explicit no-op):
    // SandWaterEdge already animates all 18 ocean/shore water tiles at VRAM 416..433,
    // while VRAM 434..449 (water_current_landwatersedge tiles 18..33) are unreferenced
    // by all 5 HnS outdoor primary tilesets.
    (void)timer;
    return;
}}

static void QueueAnimTiles_HnsJohtoGeneral_Waterfall(u16 timer)
{{
    u16 i = timer % ARRAY_COUNT(sHnsJohtoGeneral_WaterCurrent);
    const u16 *frame = sHnsJohtoGeneral_WaterCurrent[i];
    const u16 *src = frame + (34 * (TILE_SIZE_4BPP / 2));
    AppendTilesetAnimToBuffer(src, (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(450)), 12 * TILE_SIZE_4BPP);
}}"""
        )

    if "InitTilesetAnim_NationalPark" in requested_callbacks:
        base = dir_map["gTileset_NationalPark_Hns"]
        sections.append(
            f"""static void TilesetAnim_HnsNationalPark(u16 timer);
static void QueueAnimTiles_HnsNationalPark_LargeFountain(u16 timer);
static void QueueAnimTiles_HnsNationalPark_SmallFountain(u16 timer);
static void QueueAnimTiles_HnsNationalPark_RedFlower(u16 timer);
static void QueueAnimTiles_HnsNationalPark_YellowFlower(u16 timer);

static const u16 sHnsNationalPark_LargeFountain_Frame0[] = INCGFX_U16("{base}/anim/large_fountain/0.png", ".4bpp");
static const u16 sHnsNationalPark_LargeFountain_Frame1[] = INCGFX_U16("{base}/anim/large_fountain/1.png", ".4bpp");
static const u16 sHnsNationalPark_LargeFountain_Frame2[] = INCGFX_U16("{base}/anim/large_fountain/2.png", ".4bpp");
static const u16 sHnsNationalPark_LargeFountain_Frame3[] = INCGFX_U16("{base}/anim/large_fountain/3.png", ".4bpp");

static const u16 *const sHnsNationalPark_LargeFountain[] = {{
    sHnsNationalPark_LargeFountain_Frame0,
    sHnsNationalPark_LargeFountain_Frame1,
    sHnsNationalPark_LargeFountain_Frame2,
    sHnsNationalPark_LargeFountain_Frame3,
}};

static const u16 sHnsNationalPark_SmallFountain_Frame0[] = INCGFX_U16("{base}/anim/small_fountain/0.png", ".4bpp");
static const u16 sHnsNationalPark_SmallFountain_Frame1[] = INCGFX_U16("{base}/anim/small_fountain/1.png", ".4bpp");
static const u16 sHnsNationalPark_SmallFountain_Frame2[] = INCGFX_U16("{base}/anim/small_fountain/2.png", ".4bpp");
static const u16 sHnsNationalPark_SmallFountain_Frame3[] = INCGFX_U16("{base}/anim/small_fountain/3.png", ".4bpp");
static const u16 sHnsNationalPark_SmallFountain_Frame4[] = INCGFX_U16("{base}/anim/small_fountain/4.png", ".4bpp");

static const u16 *const sHnsNationalPark_SmallFountain[] = {{
    sHnsNationalPark_SmallFountain_Frame0,
    sHnsNationalPark_SmallFountain_Frame1,
    sHnsNationalPark_SmallFountain_Frame2,
    sHnsNationalPark_SmallFountain_Frame3,
    sHnsNationalPark_SmallFountain_Frame4,
}};

static const u16 sHnsNationalPark_RedFlower_Frame0[] = INCGFX_U16("{base}/anim/red_flower/0.png", ".4bpp");
static const u16 sHnsNationalPark_RedFlower_Frame1[] = INCGFX_U16("{base}/anim/red_flower/1.png", ".4bpp");
static const u16 sHnsNationalPark_RedFlower_Frame2[] = INCGFX_U16("{base}/anim/red_flower/2.png", ".4bpp");

static const u16 *const sHnsNationalPark_RedFlower[] = {{
    sHnsNationalPark_RedFlower_Frame0,
    sHnsNationalPark_RedFlower_Frame1,
    sHnsNationalPark_RedFlower_Frame2,
    sHnsNationalPark_RedFlower_Frame1,
}};

static const u16 sHnsNationalPark_YellowFlower_Frame0[] = INCGFX_U16("{base}/anim/yellow_flower/0.png", ".4bpp");
static const u16 sHnsNationalPark_YellowFlower_Frame1[] = INCGFX_U16("{base}/anim/yellow_flower/1.png", ".4bpp");
static const u16 sHnsNationalPark_YellowFlower_Frame2[] = INCGFX_U16("{base}/anim/yellow_flower/2.png", ".4bpp");

static const u16 *const sHnsNationalPark_YellowFlower[] = {{
    sHnsNationalPark_YellowFlower_Frame2,
    sHnsNationalPark_YellowFlower_Frame1,
    sHnsNationalPark_YellowFlower_Frame0,
    sHnsNationalPark_YellowFlower_Frame1,
}};

void InitTilesetAnim_HnsNationalPark(void)
{{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = 960;
    sSecondaryTilesetAnimCallback = TilesetAnim_HnsNationalPark;
}}

static void TilesetAnim_HnsNationalPark(u16 timer)
{{
    if (timer % 10 == 0)
        QueueAnimTiles_HnsNationalPark_LargeFountain(timer / 10);
    if (timer % 12 == 1)
        QueueAnimTiles_HnsNationalPark_SmallFountain(timer / 12);
    if (timer % 16 == 2)
        QueueAnimTiles_HnsNationalPark_RedFlower(timer / 16);
    if (timer % 16 == 12)
        QueueAnimTiles_HnsNationalPark_YellowFlower(timer / 16);
}}

static void QueueAnimTiles_HnsNationalPark_LargeFountain(u16 timer)
{{
    AppendTilesetAnimToBuffer(sHnsNationalPark_LargeFountain[timer % ARRAY_COUNT(sHnsNationalPark_LargeFountain)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 88)), 0x100);
}}

static void QueueAnimTiles_HnsNationalPark_SmallFountain(u16 timer)
{{
    AppendTilesetAnimToBuffer(sHnsNationalPark_SmallFountain[timer % ARRAY_COUNT(sHnsNationalPark_SmallFountain)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 104)), 0x100);
}}

static void QueueAnimTiles_HnsNationalPark_RedFlower(u16 timer)
{{
    AppendTilesetAnimToBuffer(sHnsNationalPark_RedFlower[timer % ARRAY_COUNT(sHnsNationalPark_RedFlower)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 96)), 0x80);
}}

static void QueueAnimTiles_HnsNationalPark_YellowFlower(u16 timer)
{{
    AppendTilesetAnimToBuffer(sHnsNationalPark_YellowFlower[timer % ARRAY_COUNT(sHnsNationalPark_YellowFlower)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 100)), 0x80);
}}"""
        )

    if "InitTilesetAnim_EcruteakTheater" in requested_callbacks:
        base = dir_map["gTileset_EcruteakTheater_Hns"]
        sections.append(
            f"""static void TilesetAnim_HnsEcruteakTheater(u16 timer);
static void QueueAnimTiles_HnsEcruteakTheater_Flower(u16 timer);

static const u16 sHnsEcruteakTheater_Flower_Frame0[] = INCGFX_U16("{base}/anim/flower/0.png", ".4bpp");
static const u16 sHnsEcruteakTheater_Flower_Frame1[] = INCGFX_U16("{base}/anim/flower/1.png", ".4bpp");
static const u16 sHnsEcruteakTheater_Flower_Frame2[] = INCGFX_U16("{base}/anim/flower/2.png", ".4bpp");
static const u16 sHnsEcruteakTheater_Flower_Frame3[] = INCGFX_U16("{base}/anim/flower/3.png", ".4bpp");
static const u16 sHnsEcruteakTheater_Flower_Frame4[] = INCGFX_U16("{base}/anim/flower/4.png", ".4bpp");

static const u16 *const sHnsEcruteakTheater_Flower[] = {{
    sHnsEcruteakTheater_Flower_Frame0,
    sHnsEcruteakTheater_Flower_Frame1,
    sHnsEcruteakTheater_Flower_Frame2,
    sHnsEcruteakTheater_Flower_Frame3,
    sHnsEcruteakTheater_Flower_Frame4,
}};

void InitTilesetAnim_HnsEcruteakTheater(void)
{{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = 960;
    sSecondaryTilesetAnimCallback = TilesetAnim_HnsEcruteakTheater;
}}

static void TilesetAnim_HnsEcruteakTheater(u16 timer)
{{
    if (timer % 10 == 0)
        QueueAnimTiles_HnsEcruteakTheater_Flower(timer / 10);
}}

static void QueueAnimTiles_HnsEcruteakTheater_Flower(u16 timer)
{{
    AppendTilesetAnimToBuffer(sHnsEcruteakTheater_Flower[timer % ARRAY_COUNT(sHnsEcruteakTheater_Flower)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 104)), 0x80);
}}"""
        )

    if "InitTilesetAnim_AzaleaTownGym" in requested_callbacks:
        base = dir_map["gTileset_AzaleaTown_Gym_Hns"]
        sections.append(
            f"""static void TilesetAnim_HnsAzaleaTownGym(u16 timer);
static void QueueAnimTiles_HnsAzaleaTownGym_Flower(u16 timer);

static const u16 sHnsAzaleaTownGym_Flower_Frame0[] = INCGFX_U16("{base}/anim/yellow_flower/0.png", ".4bpp");
static const u16 sHnsAzaleaTownGym_Flower_Frame1[] = INCGFX_U16("{base}/anim/yellow_flower/1.png", ".4bpp");
static const u16 sHnsAzaleaTownGym_Flower_Frame2[] = INCGFX_U16("{base}/anim/yellow_flower/2.png", ".4bpp");

static const u16 *const sHnsAzaleaTownGym_Flower[] = {{
    sHnsAzaleaTownGym_Flower_Frame0,
    sHnsAzaleaTownGym_Flower_Frame1,
    sHnsAzaleaTownGym_Flower_Frame2,
    sHnsAzaleaTownGym_Flower_Frame1,
}};

void InitTilesetAnim_HnsAzaleaTownGym(void)
{{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = 960;
    sSecondaryTilesetAnimCallback = TilesetAnim_HnsAzaleaTownGym;
}}

static void TilesetAnim_HnsAzaleaTownGym(u16 timer)
{{
    if (timer % 10 == 0)
        QueueAnimTiles_HnsAzaleaTownGym_Flower(timer / 10);
}}

static void QueueAnimTiles_HnsAzaleaTownGym_Flower(u16 timer)
{{
    AppendTilesetAnimToBuffer(sHnsAzaleaTownGym_Flower[timer % ARRAY_COUNT(sHnsAzaleaTownGym_Flower)], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 99)), 0x80);
}}"""
        )

    if "InitTilesetAnim_BlackthornGym" in requested_callbacks:
        sections.append(
            """static void TilesetAnim_HnsBlackthornGym(u16 timer);
static void QueueAnimTiles_HnsBlackthornGym_Lava(u16 timer);

void InitTilesetAnim_HnsBlackthornGym(void)
{
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = 160;
    sSecondaryTilesetAnimCallback = TilesetAnim_HnsBlackthornGym;
}

static void TilesetAnim_HnsBlackthornGym(u16 timer)
{
    if (timer % 16 == 1)
        QueueAnimTiles_HnsBlackthornGym_Lava(timer / 16);
}

static void QueueAnimTiles_HnsBlackthornGym_Lava(u16 timer)
{
    u16 i = timer % ARRAY_COUNT(gTilesetAnims_Lavaridge_Cave_Lava);
    AppendTilesetAnimToBuffer(gTilesetAnims_Lavaridge_Cave_Lava[i], (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(NUM_TILES_IN_PRIMARY_FRLG + 321)), 4 * TILE_SIZE_4BPP);
}"""
        )

    return "#ifdef HORIZON_M5_WORLD\n\n" + "\n\n".join(sections) + "\n\n#endif // HORIZON_M5_WORLD\n"


def stage_hns_tilesets(tree: Path, hns_root: Path, manifest_info: dict) -> dict:
    """Stage all required Johto HnS primary/secondary tilesets and animations into ``tree``.

    Every staged tileset is namespaced under ``hns_<dir>`` and ``gTileset_Hns*`` with
    4-byte FRLG ``u32`` metatile attributes compatible with ``isFrlg = TRUE`` (640/384).
    """
    tree = Path(tree)
    hns_root = Path(hns_root)

    hns_mb_header = hns_root / "include" / "constants" / "metatile_behaviors.h"
    target_mb_header = tree / "include" / "constants" / "metatile_behaviors.h"
    if not hns_mb_header.is_file():
        raise FileNotFoundError(f"Missing HnS metatile behaviors header: {hns_mb_header}")
    if not target_mb_header.is_file():
        raise FileNotFoundError(f"Missing 1.17.2 metatile behaviors header: {target_mb_header}")
    behavior_table = build_hns_behavior_table(hns_mb_header, target_mb_header)
    valid_behaviors = load_valid_1172_behaviors(target_mb_header)

    tables = _parse_donor_tileset_tables(hns_root)
    primary_list = sorted(manifest_info["primary_tilesets"])
    secondary_list = sorted(manifest_info["secondary_tilesets"])

    symbol_map: dict[str, str] = {}
    dir_map: dict[str, str] = {}
    callback_map: dict[str, str] = {}
    tileset_reports: dict[str, dict] = {}
    cropped_tilesets: list[str] = []
    seen_stems: set[str] = set()
    seen_dirs: set[tuple[str, str]] = set()

    graphics_decls: list[str] = []
    metatiles_decls: list[str] = []
    headers_decls: list[str] = []
    extern_decls: list[str] = []
    requested_donor_callbacks: set[str] = set()

    for role, symbols in (("primary", primary_list), ("secondary", secondary_list)):
        tile_limit = PRIMARY_TILE_LIMIT if role == "primary" else SECONDARY_TILE_LIMIT
        metatile_limit = PRIMARY_METATILE_LIMIT if role == "primary" else SECONDARY_METATILE_LIMIT
        required_pal_indices = (
            range(PRIMARY_PAL_COUNT)
            if role == "primary"
            else range(PRIMARY_PAL_COUNT, PRIMARY_PAL_COUNT + SECONDARY_PAL_COUNT)
        )

        for donor_symbol in symbols:
            info = _resolve_donor_tileset_assets(hns_root, tables, donor_symbol)
            if info["is_secondary"] != (role == "secondary"):
                raise ValueError(
                    f"{donor_symbol}: role mismatch (expected isSecondary={role == 'secondary'})"
                )
            stem = hns_symbol_stem(donor_symbol)
            if stem in seen_stems:
                raise ValueError(f"Duplicate HnS tileset stem '{stem}' from '{donor_symbol}'")
            seen_stems.add(stem)

            hns_symbol = f"gTileset_{stem}"
            clean_dir_name = info["dir_name"].removesuffix("_hns")
            dir_key = (role, clean_dir_name)
            if dir_key in seen_dirs:
                raise ValueError(
                    f"Duplicate staged HnS tileset directory 'hns_{clean_dir_name}' under '{role}'"
                )
            seen_dirs.add(dir_key)
            staged_rel_dir = f"data/tilesets/{role}/hns_{clean_dir_name}"
            staged_dir = tree / staged_rel_dir
            staged_dir.mkdir(parents=True, exist_ok=True)

            # 1. Validate metatiles & tile references
            meta_src = hns_root / info["metatiles_rel"]
            meta_bytes = meta_src.read_bytes()
            if len(meta_bytes) == 0 or len(meta_bytes) % 16 != 0:
                raise ValueError(f"{donor_symbol}: invalid metatiles.bin byte length {len(meta_bytes)}")
            num_metatiles = len(meta_bytes) // 16
            if num_metatiles > metatile_limit:
                raise ValueError(
                    f"{donor_symbol}: {num_metatiles} metatiles exceeds {role} limit {metatile_limit}"
                )
            meta_words = [word for (word,) in iter_unpack("<H", meta_bytes)]
            if role == "primary":
                local_refs = [word & 0x3FF for word in meta_words if (word & 0x3FF) < PRIMARY_TILE_LIMIT]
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

            # 2. Validate & stage tiles.png (losslessly cropping unused trailing rows if needed)
            png_src = hns_root / info["tiles_png_rel"]
            width, height, _, _ = _read_png_header(png_src)
            raw_tiles = (width // 8) * (height // 8)
            png_dst = staged_dir / "tiles.png"
            if raw_tiles > tile_limit:
                _crop_indexed_png_to_tile_limit(png_src, png_dst, tile_limit)
                width, height, _, _ = _read_png_header(png_dst)
                staged_tiles = (width // 8) * (height // 8)
                cropped_tilesets.append(donor_symbol)
            else:
                shutil.copy2(png_src, png_dst)
                staged_tiles = raw_tiles
            if staged_tiles > tile_limit:
                raise ValueError(
                    f"{donor_symbol}: staged tile count {staged_tiles} exceeds {role} limit {tile_limit}"
                )

            # 3. Convert u16 Emerald metatile attributes -> u32 FRLG attributes
            attr_src = hns_root / info["attributes_rel"]
            raw_attrs = attr_src.read_bytes()
            if len(raw_attrs) != num_metatiles * 2:
                raise ValueError(
                    f"{donor_symbol}: attribute length {len(raw_attrs)} != {num_metatiles * 2}"
                )
            frlg_attrs = emerald_attrs_to_frlg(
                raw_attrs,
                behavior_table=behavior_table,
                valid_behaviors=valid_behaviors,
            )
            if len(frlg_attrs) != num_metatiles * 4:
                raise ValueError(
                    f"{donor_symbol}: converted u32 attribute length {len(frlg_attrs)} != {num_metatiles * 4}"
                )
            (staged_dir / "metatile_attributes.bin").write_bytes(frlg_attrs)

            # 4. Stage & validate palettes 00..15.pal
            pal_dst_dir = staged_dir / "palettes"
            pal_dst_dir.mkdir(parents=True, exist_ok=True)
            donor_pal_dir = png_src.parent / "palettes"
            donor_pal_count = 0
            for slot in range(TOTAL_PAL_SLOTS):
                src_pal = donor_pal_dir / f"{slot:02d}.pal"
                dst_pal = pal_dst_dir / f"{slot:02d}.pal"
                if src_pal.is_file():
                    _stage_jasc_pal(src_pal, dst_pal)
                    donor_pal_count += 1
                else:
                    if slot in required_pal_indices:
                        raise FileNotFoundError(
                            f"{donor_symbol}: missing required {role} palette {src_pal}"
                        )
                    dst_pal.write_bytes(_BLANK_JASC_PAL)
                _validate_jasc_pal(dst_pal)

            # 5. Map callback
            donor_cb = info["callback"]
            if donor_cb and donor_cb != "NULL":
                if donor_cb not in HNS_ANIM_CALLBACK_NAMES:
                    raise ValueError(f"{donor_symbol}: unmapped animation callback '{donor_cb}'")
                staged_cb = HNS_ANIM_CALLBACK_NAMES[donor_cb]
                requested_donor_callbacks.add(donor_cb)
                callback_map[donor_cb] = staged_cb
            else:
                staged_cb = "NULL"

            symbol_map[donor_symbol] = hns_symbol
            dir_map[donor_symbol] = staged_rel_dir

            # 6. Collect C declarations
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
                f'ALIGNED(4) const u16 gMetatileAttributes_{stem}[] = INCBIN_U16("{staged_rel_dir}/metatile_attributes.bin");'
            )
            headers_decls.append(
                f"const struct Tileset {hns_symbol} =\n{{\n"
                f"    .isCompressed = TRUE,\n"
                f"    .isSecondary = {'TRUE' if role == 'secondary' else 'FALSE'},\n"
                f"    .tiles = gTilesetTiles_{stem},\n"
                f"    .palettes = gTilesetPalettes_{stem},\n"
                f"    .metatiles = gMetatiles_{stem},\n"
                f"    .metatileAttributes = gMetatileAttributes_{stem},\n"
                f"    .callback = {staged_cb},\n}};"
            )
            extern_decls.append(f"extern const struct Tileset {hns_symbol};")

            tileset_reports[donor_symbol] = {
                "role": role,
                "hns_symbol": hns_symbol,
                "staged_dir": staged_rel_dir,
                "raw_tiles": raw_tiles,
                "staged_tiles": staged_tiles,
                "metatiles": num_metatiles,
                "attribute_bytes": len(frlg_attrs),
                "donor_palettes": donor_pal_count,
                "staged_palettes": TOTAL_PAL_SLOTS,
                "callback": staged_cb,
            }

    # 7. Stage animation PNG frame assets for every requested callback
    staged_anim_frames = 0
    for donor_cb in sorted(requested_donor_callbacks):
        for role, src_dir_name, anim_subdir, frame_count in _ANIM_ASSET_SPECS[donor_cb]:
            src_anim_dir = hns_root / "data" / "tilesets" / role / src_dir_name / "anim" / anim_subdir
            clean_anim_dir = src_dir_name.removesuffix("_hns")
            dst_anim_dir = tree / "data" / "tilesets" / role / f"hns_{clean_anim_dir}" / "anim" / anim_subdir
            dst_anim_dir.mkdir(parents=True, exist_ok=True)
            for frame_idx in range(frame_count):
                src_frame = src_anim_dir / f"{frame_idx}.png"
                if not src_frame.is_file():
                    raise FileNotFoundError(f"Missing HnS animation frame: {src_frame}")
                _read_png_header(src_frame)
                shutil.copy2(src_frame, dst_anim_dir / f"{frame_idx}.png")
                staged_anim_frames += 1

    # 8. Append #ifdef HORIZON_M5_WORLD blocks to tileset headers/graphics/metatiles/anims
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

    if requested_donor_callbacks:
        anims_c_block = _build_tileset_anims_c(requested_donor_callbacks, dir_map)
        anims_c = tree / "src" / "tileset_anims.c"
        anims_c.write_text(
            anims_c.read_text(encoding="utf-8").rstrip() + "\n\n" + anims_c_block,
            encoding="utf-8",
        )
        anims_h = tree / "include" / "tileset_anims.h"
        cb_decls = "\n".join(
            f"void {HNS_ANIM_CALLBACK_NAMES[cb]}(void);"
            for cb in sorted(requested_donor_callbacks)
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
        "staged_anim_frames": staged_anim_frames,
        "cropped_tilesets": cropped_tilesets,
        "tilesets": tileset_reports,
    }


def allow_hns_frlg_layouts(tree: Path, layout_ids: Iterable[str]) -> None:
    """Patch ``tools/mapjson/mapjson.cpp`` so ``layout_ids`` emit ``.isFrlg = TRUE`` under emerald.

    Compatible with both unmodified pokeemerald-expansion 1.17.2 and trees already
    patched by ``m3.py``. Normalizes ``layout_version`` values ``"hns"`` or ``"firered"``
    to ``"frlg"`` strictly for layouts listed in ``layout_ids`` (emitting ``.isFrlg = TRUE``)
    without altering any other layout.
    """
    ids = sorted(set(layout_ids))
    if not ids:
        raise ValueError("allow_hns_frlg_layouts requires at least one layout ID")
    for lid in ids:
        if not _LAYOUT_ID_RE.fullmatch(lid):
            raise ValueError(f"Invalid layout ID '{lid}'")

    path = Path(tree) / "tools" / "mapjson" / "mapjson.cpp"
    text = path.read_text(encoding="utf-8")
    if "is_allowed_hns_frlg_layout" in text:
        raise ValueError("mapjson.cpp is already patched with is_allowed_hns_frlg_layout")

    header_anchor = "string generate_layout_headers_text(Json layouts_data) {"
    if text.count(header_anchor) != 1:
        raise ValueError("Could not locate generate_layout_headers_text in mapjson.cpp")

    quoted = ",\n        ".join(f'"{lid}"' for lid in ids)
    helper = (
        "static bool is_allowed_hns_frlg_layout(const string &id) {\n"
        "    static const vector<string> kAllowed = {\n"
        f"        {quoted}\n"
        "    };\n"
        "    return std::binary_search(kAllowed.begin(), kAllowed.end(), id);\n"
        "}\n\n"
    )
    text = text.replace(header_anchor, helper + header_anchor, 1)

    # Normalize layout_version == "hns" || layout_version == "firered" -> "frlg" strictly
    # for allowed HnS layouts so .isFrlg = TRUE and border dimensions emit cleanly.
    version_anchor = '        string layout_version = json_to_string(layout, "layout_version", true);'
    if text.count(version_anchor) < 2:
        raise ValueError("Could not locate layout_version extraction anchors in mapjson.cpp")
    normalized = (
        version_anchor
        + '\n        if ((layout_version == "hns" || layout_version == "firered") && is_allowed_hns_frlg_layout(json_to_string(layout, "id", true)))\n'
        + '            layout_version = "frlg";'
    )
    text = text.replace(version_anchor, normalized, 2)

    # Allow listed layout IDs through the emerald layout_version filter in both
    # generate_layout_headers_text and generate_layouts_table_text.
    skip_anchor = 'version == "emerald" && layout_version != "emerald"'
    if text.count(skip_anchor) != 2:
        raise ValueError(
            f"Expected 2 emerald layout_version filter checks in mapjson.cpp, found {text.count(skip_anchor)}"
        )
    text = text.replace(
        skip_anchor,
        skip_anchor + ' && !is_allowed_hns_frlg_layout(json_to_string(layout, "id", true))',
    )

    # Guard border_width / border_height against empty strings on 2x2 HnS layouts.
    bw_old = (
        '            text << "\\t.byte " << json_to_string(layout, "border_width") << "\\n"\n'
        '                 << "\\t.byte " << json_to_string(layout, "border_height") << "\\n"'
    )
    bw_new = (
        '            string bw = json_to_string(layout, "border_width", true);\n'
        '            string bh = json_to_string(layout, "border_height", true);\n'
        '            text << "\\t.byte " << (bw.empty() ? "2" : bw) << "\\n"\n'
        '                 << "\\t.byte " << (bh.empty() ? "2" : bh) << "\\n"'
    )
    if text.count(bw_old) == 1:
        text = text.replace(bw_old, bw_new, 1)

    path.write_text(text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Milestone M5.5g Slice 2: Full 151-Map HnS Johto Layout Swap, Connection,
# Warp, Actor, Sign, Heal, Fly & Script Remapping + Build-Time Validator
# ---------------------------------------------------------------------------

RETAINED_EMERALD_2F_MAPS: frozenset[str] = frozenset(
    {
        "CherrygroveCity_PokemonCenter_2F",
        "VioletCity_PokemonCenter_2F",
        "AzaleaTown_PokemonCenter_2F",
        "GoldenrodCity_PokemonCenter_2F",
        "EcruteakCity_PokemonCenter_2F",
        "OlivineCity_PokemonCenter_2F",
        "CianwoodCity_PokemonCenter_2F",
        "MahoganyTown_PokemonCenter_2F",
        "BlackthornCity_PokemonCenter_2F",
        "Route32_PokemonCenter_2F",
    }
)

# Exact (crop_x, crop_y, crop_w, crop_h) rectangles extracted from combined/wide HnS maps
# so every floor, gatehouse, lab, and station is a clean standalone room with zero
# neighboring strip bleed.
HNS_LAYOUT_CROPS: dict[str, tuple[int, int, int, int]] = {
    "OlivineLighthouse_1F": (0, 0, 24, 20),
    "OlivineLighthouse_2F": (30, 0, 23, 20),
    "OlivineLighthouse_3F": (59, 0, 23, 20),
    "OlivineLighthouse_4F": (87, 0, 24, 20),
    "OlivineLighthouse_5F": (116, 0, 24, 20),
    "OlivineLighthouse_6F": (143, 0, 27, 20),
    "OlivineLighthouse_Exterior": (143, 0, 27, 20),
    "NationalPark_South_Gatehouse": (0, 0, 16, 15),
    "NationalPark_East_Gatehouse": (33, 0, 17, 15),
    "NewBarkTown_ElmsLab": (0, 0, 13, 14),
    "GoldenrodCity_MagnetTrainStation": (0, 0, 33, 28),
    "IndigoPlateau_KarenRoom": (0, 0, 13, 13),
}

# Legacy multi-room Horizon IDs whose HnS counterpart unifies the gym or skips the gatehouse.
LEGACY_FALLBACK_MAPS: frozenset[str] = frozenset(
    {
        "AzaleaTown_GymArena",
        "MahoganyTown_GymRoom2",
        "MahoganyTown_GymLeaderRoom",
        "OlivineLighthouse_Exterior",
        "VioletCity_West_Gatehouse",
    }
)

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

# Fall-hole metatile behaviors whose destination warps are destination-only landing pads.
_FALL_HOLE_BEHAVIOR_NAMES: frozenset[str] = frozenset(
    {
        "MB_MT_PYRE_HOLE",
        "MB_CRACKED_FLOOR_HOLE",
        "MB_FALL_WARP",
    }
)

# Surfable water behaviors (for water-bound actors like Shiny Gyarados at Lake of Rage).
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

# Semantic HnS donor actor matching rules: (horizon_map, horizon_script) -> substring match
# against HnS donor object_events script/graphics OR explicit (x, y) in HnS donor space.
HNS_ACTOR_EXPLICIT_COORDS: dict[tuple[str, str], tuple[int, int]] = {
    ("NewBarkTown", "HorizonM2b_NewBarkAdvice"): (9, 16),
    ("Route29", "HorizonM2b_CatchingGuide"): (61, 16),
    ("CherrygroveCity", "HorizonM2b_GuideGent"): (57, 8),
    ("Route30", "HorizonM2b_HORIZON_YOUNGSTER_JOEY"): (20, 28),
    ("Route31", "HorizonM2b_VioletAdvice"): (18, 11),
    ("VioletCity", "HorizonM2b_VioletAdvice"): (28, 36),
    ("NewBarkTown_PlayersHouse_1F", "HorizonM2b_Mom"): (2, 2),
    ("NewBarkTown_ElmsLab", "HorizonM2b_Elm"): (6, 3),
    ("NewBarkTown_ElmsLab", "HorizonM2b_Aide"): (3, 10),
    ("NewBarkTown_ElmsHouse", "HorizonM2b_ElmFamily"): (2, 5),
    ("NewBarkTown_NeighborsHouse", "HorizonM2b_Neighbor"): (8, 4),
    ("CherrygroveCity_House1", "HorizonM2b_CenterAdvice"): (4, 4),
    ("CherrygroveCity_House2", "HorizonM2b_MartAdvice"): (4, 4),
    ("Route30_MrPokemonsHouse", "HorizonM2b_MrPokemon"): (5, 4),
    ("Route30_MrPokemonsHouse", "HorizonM2b_Oak"): (8, 5),
    ("Route30_BerryHouse", "HorizonM2b_BerryHouse"): (4, 4),
    ("Route31_Gatehouse", "HorizonM2b_VioletAdvice"): (8, 4),
    ("VioletCity_Mart", "HorizonM2b_Assistant"): (6, 2),
    ("VioletCity_School", "HorizonM2b_School"): (4, 3),
    ("VioletCity_House1", "HorizonM2b_Trade"): (4, 4),
    ("VioletCity_Gym", "HorizonM2b_Falkner"): (9, 4),
    ("VioletCity_Gym", "HorizonM2b_HORIZON_BIRD_ABE"): (12, 9),
    ("VioletCity_Gym", "HorizonM2b_HORIZON_BIRD_ROD"): (6, 13),
    ("SproutTower_1F", "HorizonM2b_HORIZON_SAGE_CHOW"): (1, 2),
    ("SproutTower_1F", "HorizonM2b_TowerAdvice"): (16, 4),
    ("SproutTower_2F", "HorizonM2b_HORIZON_SAGE_NICO"): (14, 2),
    ("SproutTower_3F", "HorizonM2b_ElderLi"): (11, 3),
    ("SproutTower_3F", "HorizonM2b_TowerSilver"): (11, 6),
    ("SproutTower_3F", "HorizonM2b_HORIZON_SAGE_JIN"): (8, 14),
    ("Route36", "HorizonM4_RockSmash"): (46, 20),
    ("Route36", "HorizonM4_Sudowoodo"): (39, 19),
    ("Route42", "HorizonM4_Strength"): (84, 14),
    ("CianwoodCity", "HorizonM4_Fly"): (18, 47),
    ("LakeOfRage", "HorizonM4_Rage"): (32, 28),
    ("LakeOfRage", "HorizonM4_RageLance"): (30, 37),
    ("AzaleaTown_Gym", "HorizonM4_Bugsy"): (11, 6),
    ("AzaleaTown_GymArena", "HorizonM4_Bugsy"): (11, 6),
    ("GoldenrodCity_Gym", "HorizonM4_Whitney"): (15, 8),
    ("EcruteakCity_Gym", "HorizonM4_Morty"): (4, 4),
    ("OlivineCity_Gym", "HorizonM4_Jasmine"): (8, 4),
    ("CianwoodCity_Gym", "HorizonM4_Chuck"): (10, 2),
    ("MahoganyTown_Gym", "HorizonM4_Pryce"): (12, 4),
    ("MahoganyTown_GymLeaderRoom", "HorizonM4_Pryce"): (12, 4),
    ("BlackthornCity_Gym", "HorizonM4_Clair"): (20, 5),
    ("SlowpokeWell_B1F", "HorizonM4_Proton"): (22, 10),
    ("IlexForest", "HorizonM4_Cut"): (26, 42),
    ("IlexForest", "HorizonM4_CutTree"): (32, 40),
    ("GoldenrodCity_Mart", "HorizonM2b_Clerk"): (15, 5),
    ("GoldenrodCity_MagnetTrainStation", "HorizonKanto_TrainFromGoldenrod"): (16, 20),
    ("BurnedTower_1F", "HorizonM4_BurnedSilver"): (17, 11),
    ("BurnedTower_B1F", "HorizonM4_Beasts"): (16, 9),
    ("EcruteakCity_DanceTheater", "HorizonM4_Surf"): (13, 11),
    ("OlivineLighthouse_6F", "HorizonM4_Amphy"): (156, 9),
    ("OlivineLighthouse_6F", "HorizonM4_AmphyPokemon"): (156, 8),
    ("OlivineHarbor", "HorizonM3_Pier"): (18, 5),
    ("OlivineHarbor", "HorizonWorld_Envoy"): (12, 5),
    ("CianwoodCity_Mart", "HorizonM2b_Clerk"): (7, 7),
    ("CianwoodCity_Mart", "HorizonM4_Pharmacy"): (8, 7),
    ("MahoganyTown_Mart", "HorizonM2b_Clerk"): (2, 5),
    ("DragonsDen_Shrine", "HorizonM4_Elder"): (6, 9),
    ("BlackthornCity_MoveReminderHouse", "Common_EventScript_MoveRelearner"): (7, 4),
    ("BlackthornCity_MoveReminderHouse", "HorizonM4_Tutor"): (4, 4),
    ("IndigoPlateau_PokemonCenter_1F", "HorizonWorld_Envoy"): (15, 14),
    ("RocketHQ_B2F", "HorizonM4_Ariana"): (15, 27),
    ("RocketHQ_B2F", "HorizonM4_Whirlpool"): (9, 22),
    ("RocketHQ_B2F", "HorizonM4_Electrode1"): (20, 9),
    ("RocketHQ_B2F", "HorizonM4_Electrode2"): (20, 12),
    ("RocketHQ_B2F", "HorizonM4_Electrode3"): (20, 15),
    ("RocketHQ_B2F", "HorizonM4_Electrode4"): (12, 9),
    ("RocketHQ_B2F", "HorizonM4_Electrode5"): (12, 12),
    ("RocketHQ_B2F", "HorizonM4_Electrode6"): (12, 15),
    ("RocketHQ_B3F", "HorizonM4_Petrel"): (10, 3),
    ("IcePath_1F", "HorizonM4_Waterfall"): (41, 11),
    ("IndigoPlateau_WillRoom", "HorizonM4_Will"): (6, 6),
    ("IndigoPlateau_KogaRoom", "HorizonM4_Koga"): (6, 6),
    ("IndigoPlateau_BrunoRoom", "HorizonM4_Bruno"): (6, 6),
    ("IndigoPlateau_KarenRoom", "HorizonM4_Karen"): (6, 6),
    ("IndigoPlateau_LanceRoom", "HorizonM4_Lance"): (6, 8),
    ("RadioTower_ObservationDeck", "HorizonM4_Archer"): (16, 9),
    ("GoldenrodCity_FlowerShop", "HorizonM4_Florist"): (2, 4),
    ("MtSilverSummit", "HorizonKanto_Red"): (10, 6),
}

# Explicit coordinates for multi-actor groups sharing a script name.
HNS_SHARED_SCRIPT_COORDS: dict[tuple[str, str], list[tuple[int, int]]] = {
    ("BurnedTower_B1F", "HorizonM4_Beasts"): [(16, 9), (14, 8), (18, 8)],
    ("VictoryRoad_Gatehouse", "HorizonM4_Guard"): [(9, 14), (9, 6), (12, 6)],
}

# Canonical Olivine Lighthouse floor slices in OlivineCity_Lighthouse_hns (170x20).
_LIGHTHOUSE_FLOOR_RANGES: tuple[tuple[str, int, int], ...] = (
    ("OlivineLighthouse_1F", 0, 23),
    ("OlivineLighthouse_2F", 30, 52),
    ("OlivineLighthouse_3F", 59, 81),
    ("OlivineLighthouse_4F", 87, 110),
    ("OlivineLighthouse_5F", 116, 139),
    ("OlivineLighthouse_6F", 143, 169),
)

# Canonical Gate_NationalPark_hns (50x18) wing x-ranges.
_NATPARK_GATE_RANGES: tuple[tuple[str, int, int], ...] = (
    ("NationalPark_South_Gatehouse", 0, 15),
    ("NationalPark_East_Gatehouse", 33, 49),
)


def horizon_map_dir_name(horizon_name: str) -> str:
    """Return the staged ``data/maps/<dir>`` directory name for a Horizon Johto map."""
    return "Kanto_Route28_Link" if horizon_name == "Route28_Link" else f"Johto_{horizon_name}"


def crop_map_blockdata(
    raw: bytes,
    src_width: int,
    src_height: int,
    crop_x: int,
    crop_y: int,
    crop_w: int,
    crop_h: int,
) -> bytes:
    """Crop a ``src_width x src_height`` u16 ``map.bin`` grid to ``(crop_x, crop_y, crop_w, crop_h)``."""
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


def _clone_secondary_metatile_with_behavior(
    tree: Path,
    staged_dir_rel: str,
    source_metatile_id: int,
    primary_staged_dir_rel: str,
    new_behavior_id: int,
    layer_type_override: int | None = None,
) -> int:
    """Append a cloned metatile with ``new_behavior_id`` to a staged HnS secondary tileset."""
    sec_dir = tree / staged_dir_rel
    sec_meta_path = sec_dir / "metatiles.bin"
    sec_attr_path = sec_dir / "metatile_attributes.bin"
    sec_meta = bytearray(sec_meta_path.read_bytes())
    sec_attr = bytearray(sec_attr_path.read_bytes())

    cur_count = len(sec_meta) // 16
    if cur_count >= SECONDARY_METATILE_LIMIT:
        raise ValueError(
            f"{staged_dir_rel}: no free secondary metatile slots ({cur_count}/{SECONDARY_METATILE_LIMIT})"
        )
    if len(sec_attr) != cur_count * 4:
        raise ValueError(f"{staged_dir_rel}: attribute byte count mismatch ({len(sec_attr)} vs {cur_count * 4})")

    if source_metatile_id < PRIMARY_METATILE_LIMIT:
        pri_dir = tree / primary_staged_dir_rel
        src_meta_bytes = (pri_dir / "metatiles.bin").read_bytes()
        src_attr_bytes = (pri_dir / "metatile_attributes.bin").read_bytes()
        src_idx = source_metatile_id
    else:
        src_meta_bytes = bytes(sec_meta)
        src_attr_bytes = bytes(sec_attr)
        src_idx = source_metatile_id - PRIMARY_METATILE_LIMIT

    tile_chunk = src_meta_bytes[src_idx * 16 : (src_idx + 1) * 16]
    if len(tile_chunk) != 16:
        raise ValueError(f"Source metatile {source_metatile_id} out of bounds for {staged_dir_rel}")
    (src_attr_val,) = unpack_from("<I", src_attr_bytes, src_idx * 4)
    layer = ((src_attr_val >> 29) & 0x3) if layer_type_override is None else (layer_type_override & 0x3)
    new_attr_val = (new_behavior_id & 0xFF) | (layer << 29)

    sec_meta.extend(tile_chunk)
    sec_attr.extend(pack("<I", new_attr_val))
    sec_meta_path.write_bytes(bytes(sec_meta))
    sec_attr_path.write_bytes(bytes(sec_attr))
    return PRIMARY_METATILE_LIMIT + cur_count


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


def _load_staged_ts_behaviors(tree: Path, staged_dir_rel: str, is_frlg: bool) -> list[int]:
    raw = (tree / staged_dir_rel / "metatile_attributes.bin").read_bytes()
    if is_frlg:
        return [v & 0xFF for (v,) in iter_unpack("<I", raw)]
    return [v & 0xFF for (v,) in iter_unpack("<H", raw)]


def _grid_behavior(
    cells: list[int],
    width: int,
    x: int,
    y: int,
    pri_behs: list[int],
    sec_behs: list[int],
    is_frlg: bool,
) -> int:
    mt = cells[y * width + x] & 0x3FF
    limit = PRIMARY_METATILE_LIMIT if is_frlg else 512
    if mt < limit:
        return pri_behs[mt] if mt < len(pri_behs) else 0
    idx = mt - limit
    return sec_behs[idx] if idx < len(sec_behs) else 0


def _grid_collision(cells: list[int], width: int, x: int, y: int) -> int:
    return (cells[y * width + x] >> 10) & 0x3


def _grid_elevation(cells: list[int], width: int, x: int, y: int) -> int:
    return (cells[y * width + x] >> 12) & 0xF


def _elevations_compatible(e1: int, e2: int) -> bool:
    """Mirror pokeemerald ``AreElevationsCompatible(e1, e2)``."""
    return e1 == 0 or e2 == 0 or e1 == e2


def _tile_elevations_compatible(e1: int, e2: int) -> bool:
    """Mirror pokeemerald ``IsElevationMismatchAt`` (allows ``ELEVATION_MULTI_LEVEL == 15`` bridges)."""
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
    is_frlg: bool,
    counter_beh: int,
    *,
    forbidden: Collection[tuple[int, int]] = (),
) -> bool:
    """Verify a counter actor is interactable directly or across an intervening ``MB_COUNTER``."""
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
                and _grid_behavior(cells, width, nx, ny, pri_behs, sec_behs, is_frlg) == counter_beh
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
    is_frlg: bool = True,
    enforce_elevation: bool = True,
    ice_beh: int | None = None,
    ledge_behs: Mapping[tuple[int, int], int] | None = None,
    terminal_warp_coords: Collection[tuple[int, int]] = (),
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
    terminal_warps = set(terminal_warp_coords) - seen

    def tile_beh(tx: int, ty: int) -> int:
        if pri_behs is None or sec_behs is None:
            return 0
        return _grid_behavior(cells, width, tx, ty, pri_behs, sec_behs, is_frlg)

    def can_step(fx: int, fy: int, tx: int, ty: int) -> bool:
        if not (0 <= tx < width and 0 <= ty < height):
            return False
        pt = (tx, ty)
        if pt in blocked_set:
            return False
        coll = _grid_collision(cells, width, tx, ty)
        t_beh = tile_beh(tx, ty)
        is_surf_step = bool(surf_set) and (
            t_beh in surf_set or tile_beh(fx, fy) in surf_set
        )
        if coll != 0 and pt not in warp_set and not (surf_set and t_beh in surf_set):
            return False
        if enforce_elevation and not is_surf_step:
            fe = _grid_elevation(cells, width, fx, fy)
            te = _grid_elevation(cells, width, tx, ty)
            if not _tile_elevations_compatible(fe, te):
                return False
        return True

    while q:
        x, y = q.popleft()
        if (x, y) in terminal_warps:
            continue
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
    require_walkable: bool = True,
    allow_surf: bool = False,
    surf_behs: set[int] | None = None,
    pri_behs: list[int] | None = None,
    sec_behs: list[int] | None = None,
    is_frlg: bool = True,
) -> tuple[int, int]:
    tx, ty = target
    candidates: list[tuple[int, int, int, int]] = []
    for y in range(height):
        for x in range(width):
            pt = (x, y)
            if pt in forbidden:
                continue
            coll = _grid_collision(cells, width, x, y)
            if allow_surf and surf_behs and pri_behs is not None and sec_behs is not None:
                beh = _grid_behavior(cells, width, x, y, pri_behs, sec_behs, is_frlg)
                if beh not in surf_behs:
                    continue
            else:
                if require_walkable and coll != 0:
                    continue
                if surf_behs and pri_behs is not None and sec_behs is not None:
                    beh = _grid_behavior(cells, width, x, y, pri_behs, sec_behs, is_frlg)
                    if beh in surf_behs:
                        continue
                if pt not in reachable:
                    continue
                # Must have at least one reachable walkable neighbor so the player can talk to it
                if not any(
                    (x + dx, y + dy) in reachable and (x + dx, y + dy) not in forbidden
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                ):
                    continue
            dist = abs(x - tx) + abs(y - ty)
            candidates.append((dist, y, x, 0))
    if not candidates:
        raise ValueError(f"No valid open tile found near {target} in {width}x{height} grid")
    candidates.sort()
    _, y, x, _ = candidates[0]
    return (x, y)


def _locate_hns_donor_repo(root: Path) -> Path:
    if __package__ and "." in __package__:
        from ..gba_build import private_paths
    else:
        from gba_build import private_paths
    lock = json.loads((root / "config" / "gba-engine.lock.json").read_text(encoding="utf-8"))
    upstream, _ = private_paths(root, lock["base_engine"])
    donor = upstream.parent / "pokehns-expansion"
    if not donor.is_dir():
        raise FileNotFoundError(f"Missing pinned pokehns-expansion checkout at {donor}")
    return donor


def _resolve_lighthouse_floor(x: int) -> str:
    for floor_name, x0, x1 in _LIGHTHOUSE_FLOOR_RANGES:
        if x0 <= x <= x1:
            return floor_name
    raise ValueError(f"Olivine Lighthouse x={x} falls outside all 6 floor segments")


def _resolve_natpark_gate_wing(x: int) -> str:
    for gate_name, x0, x1 in _NATPARK_GATE_RANGES:
        if x0 <= x <= x1:
            return gate_name
    raise ValueError(f"Gate_NationalPark_hns x={x} falls outside South/East gate wings")


def _apply_gym_reachability_bridges(horizon_name: str, cells: list[int], width: int) -> int:
    """Apply minimal native-metatile bridge openings and puzzle stoppers for HnS maps."""
    patched = 0
    if horizon_name in ("AzaleaTown_Gym", "AzaleaTown_GymArena"):
        # Clear 4 wooden railing boundary tiles on the central spider-web track (x=11)
        # using Azalea Gym's own native web-bridge metatile 0x3305 (elev=3, coll=0).
        for y in (12, 22, 28, 38):
            cells[y * width + 11] = 0x3305
            patched += 1
    elif horizon_name == "BlackthornCity_Gym":
        # Open Blackthorn Gym's lava-switch gaps along the central spine using
        # Blackthorn Gym's own native stone floor metatile 0x0329 (ELEVATION_TRANSITION=0, coll=0)
        # so elev=3 platforms bridge cleanly onto elev=2 lava islands without elevation barriers.
        for y in (*range(11, 15), *range(20, 22), *range(25, 30), *range(31, 41), *range(47, 54)):
            for x in (19, 20):
                if ((cells[y * width + x] >> 10) & 0x3) != 0:
                    cells[y * width + x] = 0x0329
                    patched += 1
    elif horizon_name == "IcePath_B2F":
        # Place 4 static solid native ice-boulder stoppers (0x073F: elev=0, coll=1, mt=0x33F
        # from gTileset_Cave_Ice_Hns on the exact 0x34B ice floor) at the 4 Strength-boulder
        # pit positions so MB_ICE sliding between warp[0] (26,6) and warp[1] (16,15) is solvable.
        for x, y in ((18, 7), (19, 18), (12, 17), (13, 12)):
            cells[y * width + x] = 0x073F
            patched += 1
    elif horizon_name in ("MahoganyTown_Gym", "MahoganyTown_GymRoom2", "MahoganyTown_GymLeaderRoom"):
        # Place 5 static solid native ice-rock stoppers (0x06A8: elev=0, coll=1, mt=0x2A8
        # from gTileset_SootopolisGym_Hns, matching the gym's 16 existing ice rocks) so
        # MB_ICE sliding reaches Pryce (12, 5) from entrance (12, 28) and returns cleanly.
        for x, y in ((5, 8), (8, 3), (12, 11), (17, 9), (17, 23)):
            cells[y * width + x] = 0x06A8
            patched += 1
    elif horizon_name == "RocketHQ_B2F":
        # Open the Generator Room electronic barrier doorway (14..16, 19..20) using HnS's own
        # TeamRocketBaseB2F_hns open-door metatiles (0x3378/0x3380/0x3379, elev=3, coll=0)
        # so all 6 Electrodes inside the generator room are reachable on foot.
        for (x, y), val in (
            ((14, 19), 0x3378),
            ((14, 20), 0x3380),
            ((15, 19), 0x3379),
            ((15, 20), 0x3379),
            ((16, 19), 0x3379),
            ((16, 20), 0x3379),
        ):
            cells[y * width + x] = val
            patched += 1
    elif horizon_name == "BurnedTower_B1F":
        # Open a 3-tile native wooden stair (0x02E6: elev=0, coll=0, MB_ROCK_STAIRS from
        # gTileset_BurnedTower_Hns) on the south rim of the central pedestal so the player can
        # climb from elev=3 floor (y=11) onto the elev=4 pedestal (y=8..9) to reach the 3 Beasts.
        for x in (15, 16, 17):
            cells[10 * width + x] = 0x02E6
            patched += 1
    return patched


def validate_johto_hns_conversion(
    tree: Path,
    *,
    expected_map_ids: Mapping[str, str],
    staged_dir_by_symbol: Mapping[str, str],
    palette_budget: Mapping[str, int] | None = None,
) -> dict:
    """Build-time integrity & reachability validator for all 151 converted Johto maps."""
    tree = Path(tree)
    target_mb_names = load_metatile_behavior_names(tree / "include" / "constants" / "metatile_behaviors.h")
    name_to_id = {name: bid for bid, name in target_mb_names.items()}
    warp_beh_ids = {name_to_id[n] for n in _WARP_BEHAVIOR_NAMES if n in name_to_id}
    hole_beh_ids = {name_to_id[n] for n in _FALL_HOLE_BEHAVIOR_NAMES if n in name_to_id}
    surf_beh_ids = {name_to_id[n] for n in _SURF_BEHAVIOR_NAMES if n in name_to_id}
    counter_beh = name_to_id["MB_COUNTER"]
    ice_beh = name_to_id.get("MB_ICE")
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

    # Load all maps across the tree (for external Kanto warp target verification)
    all_maps_by_id: dict[str, dict] = {}
    for gname in groups_data["group_order"]:
        for mdir in groups_data[gname]:
            mp = tree / "data" / "maps" / mdir / "map.json"
            if mp.is_file():
                mdata = json.loads(mp.read_text(encoding="utf-8"))
                all_maps_by_id[mdata["id"]] = mdata

    # Cache behavior tables for every tileset referenced by Johto maps
    ts_beh_cache: dict[tuple[str, bool], list[int]] = {}
    emerald_attr_map: dict[str, str] = {}
    metatiles_h = (tree / "src" / "data" / "tilesets" / "metatiles.h").read_text(encoding="utf-8")
    headers_h = (tree / "src" / "data" / "tilesets" / "headers.h").read_text(encoding="utf-8")
    attr_paths = dict(
        re.findall(r"\b(gMetatileAttributes_\w+)\s*\[[^\]]*\]\s*=\s*INCBIN_U(?:16|32)\(\"([^\"]+)\"\)", metatiles_h)
    )
    for match in _TILESET_STRUCT_RE.finditer(headers_h):
        sym, body = match.group(1), match.group(2)
        fields = {k: v.strip() for k, v in _FIELD_RE.findall(body)}
        asym = fields.get("metatileAttributes", "")
        if asym in attr_paths:
            emerald_attr_map[sym] = attr_paths[asym]

    def get_behs(ts_sym: str, is_frlg: bool) -> list[int]:
        key = (ts_sym, is_frlg)
        if key not in ts_beh_cache:
            if ts_sym in staged_dir_by_symbol:
                ts_beh_cache[key] = _load_staged_ts_behaviors(tree, staged_dir_by_symbol[ts_sym], is_frlg)
            else:
                rel = emerald_attr_map.get(ts_sym)
                if not rel:
                    raise ValueError(f"Cannot resolve metatile_attributes for tileset {ts_sym}")
                raw = (tree / rel).read_bytes()
                fmt = "<I" if is_frlg else "<H"
                ts_beh_cache[key] = [v & 0xFF for (v,) in iter_unpack(fmt, raw)]
        return ts_beh_cache[key]

    johto_maps: dict[str, dict] = {}
    johto_grids: dict[str, tuple[int, int, list[int], list[int], list[int], bool]] = {}

    # 1. Verify all 151 Johto maps exist with exact unchanged IDs
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        dname = horizon_map_dir_name(hname)
        mp = tree / "data" / "maps" / dname / "map.json"
        if not mp.is_file():
            raise ValueError(f"Missing converted Johto map: {mp}")
        mdata = json.loads(mp.read_text(encoding="utf-8"))
        if mdata["id"] != expected_map_ids[hname]:
            raise ValueError(f"{hname}: map ID mutated ({mdata['id']} != {expected_map_ids[hname]})")
        layout = layouts_by_id[mdata["layout"]]
        is_frlg = layout.get("layout_version") in ("frlg", "hns", "firered")
        if hname in RETAINED_EMERALD_2F_MAPS:
            if is_frlg:
                raise ValueError(f"{hname}: 2F Pokemon Center must retain native Emerald layout")
        else:
            if layout.get("layout_version") != "frlg":
                raise ValueError(f"{hname}: expected layout_version='frlg', got {layout.get('layout_version')!r}")
        w, h = int(layout["width"]), int(layout["height"])
        cells = _read_u16_grid(tree / layout["blockdata_filepath"], w, h)
        pri_behs = get_behs(layout["primary_tileset"], is_frlg)
        sec_behs = get_behs(layout["secondary_tileset"], is_frlg)
        johto_maps[hname] = mdata
        johto_grids[hname] = (w, h, cells, pri_behs, sec_behs, is_frlg)

    johto_id_to_hname = {m["id"]: hname for hname, m in johto_maps.items()}

    # 2. Verify outdoor connection symmetry
    checked_connections = 0
    for hname, mdata in johto_maps.items():
        for conn in mdata.get("connections") or []:
            d = conn["direction"]
            off = int(conn["offset"])
            target_id = conn["map"]
            if target_id not in johto_id_to_hname:
                raise ValueError(f"{hname}: connection points to unmapped map {target_id}")
            other_hname = johto_id_to_hname[target_id]
            other_conns = johto_maps[other_hname].get("connections") or []
            recip = [
                c
                for c in other_conns
                if c["map"] == mdata["id"] and c["direction"] == _OPPOSITE_DIR[d] and int(c["offset"]) == -off
            ]
            if not recip:
                raise ValueError(
                    f"Asymmetric outdoor connection: {hname} {d}({off}) -> {other_hname}"
                )
            checked_connections += 1

    # Pre-pass: collect destination-only landing warps targeted by fall-hole warps
    fall_hole_targets: set[tuple[str, int]] = set()
    for hname, mdata in johto_maps.items():
        w, h, cells, pri_behs, sec_behs, is_frlg = johto_grids[hname]
        for wp in mdata.get("warp_events") or []:
            wx, wy = int(wp["x"]), int(wp["y"])
            if 0 <= wx < w and 0 <= wy < h:
                beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs, is_frlg)
                if beh in hole_beh_ids:
                    dhn = johto_id_to_hname.get(wp["dest_map"])
                    if dhn is not None:
                        fall_hole_targets.add((dhn, int(wp["dest_warp_id"])))

    # 3. Verify every warp on all 151 Johto maps (and zero duplicate warp coords on any map)
    checked_warps = 0
    active_warps_by_map: dict[str, dict[tuple[int, int], tuple[str, int, int]]] = {
        hname: {} for hname in johto_maps
    }
    for hname, mdata in johto_maps.items():
        w, h, cells, pri_behs, sec_behs, is_frlg = johto_grids[hname]
        seen_warp_coords: set[tuple[int, int]] = set()
        for wi, wp in enumerate(mdata.get("warp_events") or []):
            wx, wy = int(wp["x"]), int(wp["y"])
            if not (0 <= wx < w and 0 <= wy < h):
                raise ValueError(f"{hname} warp[{wi}] ({wx},{wy}) out of bounds ({w}x{h})")
            if (wx, wy) in seen_warp_coords:
                raise ValueError(f"{hname} warp[{wi}] duplicates warp coordinates ({wx},{wy})")
            seen_warp_coords.add((wx, wy))
            beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs, is_frlg)
            coll = _grid_collision(cells, w, wx, wy)
            is_fall_landing = (hname, wi) in fall_hole_targets and coll == 0
            if beh not in warp_beh_ids and not is_fall_landing:
                raise ValueError(
                    f"{hname} warp[{wi}] ({wx},{wy}) sits on non-warp behavior 0x{beh:02X} "
                    f"({target_mb_names.get(beh, '?')})"
                )
            dest_id = wp["dest_map"]
            dest_idx = int(wp["dest_warp_id"])
            if dest_id not in all_maps_by_id:
                raise ValueError(f"{hname} warp[{wi}] targets unknown map {dest_id}")
            dest_map = all_maps_by_id[dest_id]
            dest_warps = dest_map.get("warp_events") or []
            if not (0 <= dest_idx < len(dest_warps)):
                raise ValueError(
                    f"{hname} warp[{wi}] targets invalid warp index {dest_idx} on {dest_id} "
                    f"(count={len(dest_warps)})"
                )
            if dest_id in johto_id_to_hname:
                dhname = johto_id_to_hname[dest_id]
                dw, dh, dcells, dpri, dsec, dis_frlg = johto_grids[dhname]
                dwp = dest_warps[dest_idx]
                dx, dy = int(dwp["x"]), int(dwp["y"])
                if not (0 <= dx < dw and 0 <= dy < dh):
                    raise ValueError(f"{hname} warp[{wi}] dest ({dx},{dy}) out of bounds on {dhname}")
                dbeh = _grid_behavior(dcells, dw, dx, dy, dpri, dsec, dis_frlg)
                dcoll = _grid_collision(dcells, dw, dx, dy)
                if dcoll != 0 and dbeh not in warp_beh_ids and dbeh not in surf_beh_ids:
                    raise ValueError(
                        f"{hname} warp[{wi}] lands on solid non-warp tile ({dx},{dy}) on {dhname}"
                    )
                if beh in warp_beh_ids and dhname not in LEGACY_FALLBACK_MAPS:
                    active_warps_by_map[hname][(wx, wy)] = (dhname, dx, dy)
            checked_warps += 1

    # 4. Verify zero overlapping actors and zero actors blocking warps
    checked_actors = 0
    for hname, mdata in johto_maps.items():
        w, h, cells, pri_behs, sec_behs, is_frlg = johto_grids[hname]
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
            if not (hname == "LakeOfRage" and obj.get("script") == "HorizonM4_Rage"):
                obeh = _grid_behavior(cells, w, ox, oy, pri_behs, sec_behs, is_frlg)
                if obeh in surf_beh_ids:
                    raise ValueError(
                        f"{hname} object[{oi}] ({obj.get('script')}) stands on surfable water tile ({ox},{oy})"
                    )
            checked_actors += 1

    # 5. TRUE single-seed global multi-map elevation-aware & MB_ICE-aware BFS
    # seeded strictly from NewBarkTown_PlayersHouse_2F (5, 6), propagating across
    # intra-map moves (elevation + MB_ICE sliding + ledges + Surf), active warps,
    # and outdoor border connections.
    reachable_tiles: dict[str, set[tuple[int, int]]] = {hname: set() for hname in johto_maps}
    mq: deque[tuple[str, int, int]] = deque()

    def enqueue(hn: str, x: int, y: int) -> None:
        w, h, *_ = johto_grids[hn]
        if 0 <= x < w and 0 <= y < h and (x, y) not in reachable_tiles[hn]:
            reachable_tiles[hn].add((x, y))
            mq.append((hn, x, y))

    enqueue("NewBarkTown_PlayersHouse_2F", 5, 6)

    while mq:
        hn, x, y = mq.popleft()
        w, h, cells, pri_behs, sec_behs, is_frlg = johto_grids[hn]
        active_warps = active_warps_by_map[hn]
        cur_beh = _grid_behavior(cells, w, x, y, pri_behs, sec_behs, is_frlg)
        cur_elev = _grid_elevation(cells, w, x, y)

        # Propagate active warp transitions (destination-only fall landings do not fire)
        if (x, y) in active_warps:
            dhn, dx, dy = active_warps[(x, y)]
            enqueue(dhn, dx, dy)

        # Propagate outdoor border connections
        for conn in johto_maps[hn].get("connections") or []:
            thn = johto_id_to_hname.get(conn["map"])
            if thn is None or thn in LEGACY_FALLBACK_MAPS:
                continue
            d = conn["direction"]
            off = int(conn["offset"])
            tw, th, tcells, tpri, tsec, tis_frlg = johto_grids[thn]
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
                    tbeh = _grid_behavior(tcells, tw, tx, ty, tpri, tsec, tis_frlg)
                    telev = _grid_elevation(tcells, tw, tx, ty)
                    is_surf = cur_beh in surf_beh_ids or tbeh in surf_beh_ids
                    if (tcoll == 0 or tbeh in surf_beh_ids) and (is_surf or _tile_elevations_compatible(cur_elev, telev)):
                        enqueue(thn, tx, ty)

        # Propagate intra-map movement (elevation-checked + MB_ICE sliding + ledges)
        def can_step(fx: int, fy: int, tx: int, ty: int) -> bool:
            if not (0 <= tx < w and 0 <= ty < h):
                return False
            tcoll = _grid_collision(cells, w, tx, ty)
            tbeh = _grid_behavior(cells, w, tx, ty, pri_behs, sec_behs, is_frlg)
            fbeh = _grid_behavior(cells, w, fx, fy, pri_behs, sec_behs, is_frlg)
            is_surf = tbeh in surf_beh_ids or fbeh in surf_beh_ids
            if tcoll != 0 and tbeh not in warp_beh_ids and tbeh not in surf_beh_ids:
                return False
            if not is_surf:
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
                        _grid_behavior(cells, w, cx, cy, pri_behs, sec_behs, is_frlg) == ice_beh
                        and (cx, cy) not in active_warps
                    ):
                        nnx, nny = cx + dx, cy + dy
                        if not can_step(cx, cy, nnx, nny):
                            break
                        cx, cy = nnx, nny
                enqueue(hn, cx, cy)
            elif (dx, dy) in ledge_behs:
                if _grid_behavior(cells, w, nx, ny, pri_behs, sec_behs, is_frlg) == ledge_behs[(dx, dy)]:
                    jx, jy = nx + dx, ny + dy
                    if 0 <= jx < w and 0 <= jy < h:
                        jcoll = _grid_collision(cells, w, jx, jy)
                        jbeh = _grid_behavior(cells, w, jx, jy, pri_behs, sec_behs, is_frlg)
                        if jcoll == 0 or jbeh in warp_beh_ids or jbeh in surf_beh_ids:
                            enqueue(hn, jx, jy)

    non_legacy = set(EXPECTED_HORIZON_JOHTO_MAPS) - LEGACY_FALLBACK_MAPS
    unreachable_maps = sorted(hn for hn in non_legacy if not reachable_tiles[hn])
    if unreachable_maps:
        raise ValueError(
            f"Unreachable non-legacy Johto map(s) from NewBarkTown_PlayersHouse_2F (global elevation+ice BFS): {unreachable_maps}"
        )

    # 5b. Explicit MB_ICE-aware puzzle solvability checks (Ice Path 4-floor chain + Mahogany Gym)
    if ice_beh is not None:
        # Ice Path 1F (Route 44 entrance 14,24) -> B1F -> B2F -> B3F -> B1F -> 1F (Blackthorn exit 49,32)
        for floor_name, start_pt, goal_pt, label in (
            ("IcePath_1F", (14, 24), (50, 10), "IcePath_1F Route 44 entrance -> B1F ladder"),
            ("IcePath_B1F", (9, 20), (24, 6), "IcePath_B1F upper ladder -> B2F ladder"),
            ("IcePath_B2F", (26, 6), (16, 15), "IcePath_B2F warp[0] -> B3F ladder warp[1]"),
            ("IcePath_B2F", (16, 15), (26, 6), "IcePath_B2F return warp[1] -> warp[0]"),
            ("IcePath_B3F", (14, 8), (14, 21), "IcePath_B3F B2F ladder -> B1F exit ladder"),
            ("IcePath_B1F", (17, 34), (10, 32), "IcePath_B1F B3F exit -> 1F exit ladder"),
            ("IcePath_1F", (50, 18), (49, 32), "IcePath_1F B1F exit -> Blackthorn exit"),
            ("MahoganyTown_Gym", (12, 28), (12, 5), "MahoganyTown_Gym entrance -> Pryce"),
            ("MahoganyTown_Gym", (12, 5), (12, 28), "MahoganyTown_Gym Pryce -> entrance return"),
        ):
            fw, fh, fcells, fpri, fsec, fis_frlg = johto_grids[floor_name]
            fwarps = set(active_warps_by_map[floor_name].keys())
            freach = _bfs_walkable(
                fcells,
                fw,
                fh,
                [start_pt],
                warp_coords=fwarps,
                allow_surf_behs=surf_beh_ids,
                pri_behs=fpri,
                sec_behs=fsec,
                is_frlg=fis_frlg,
                enforce_elevation=True,
                ice_beh=ice_beh,
                ledge_behs=ledge_behs,
            )
            if goal_pt not in freach:
                raise ValueError(f"Ice-sliding solvability check failed for {label}: {start_pt} -> {goal_pt}")

    # 6. Verify every actor on every non-legacy Johto map is reachable with compatible elevation
    # and intervening MB_COUNTER for distance-2 counter actors.
    counter_scripts = {"_Nurse", "HorizonM2b_Clerk", "HorizonM4_Pharmacy", "HorizonM2b_LinkClosed", "HorizonM4_Guard"}
    for hname, mdata in johto_maps.items():
        if hname in LEGACY_FALLBACK_MAPS:
            continue
        w, h, cells, pri_behs, sec_behs, is_frlg = johto_grids[hname]
        reach = reachable_tiles[hname]
        for obj in mdata.get("object_events") or []:
            ox, oy = int(obj["x"]), int(obj["y"])
            obj_elev = int(obj.get("elevation", 3))
            script = obj.get("script") or ""
            is_water_actor = (hname == "LakeOfRage" and script == "HorizonM4_Rage")
            is_counter = any(tok in script for tok in counter_scripts)
            if is_counter:
                accessible = _counter_actor_accessible(
                    ox, oy, obj_elev, reach, cells, w, h, pri_behs, sec_behs, is_frlg, counter_beh
                )
            else:
                accessible = any(
                    0 <= ox + dx < w
                    and 0 <= oy + dy < h
                    and (ox + dx, oy + dy) in reach
                    and (
                        is_water_actor
                        or _elevations_compatible(obj_elev, _grid_elevation(cells, w, ox + dx, oy + dy))
                    )
                    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                )
            if not accessible:
                raise ValueError(
                    f"{hname}: actor '{script}' at ({ox},{oy}) elev={obj_elev} is NOT reachable/interactable "
                    f"from global single-seed BFS"
                )

    # 7. Verify every bg_event on every non-legacy Johto map has a reachable adjacent
    # interaction tile matching its player_facing_dir and compatible elevation.
    checked_bg_events = 0
    for hname, mdata in johto_maps.items():
        if hname in LEGACY_FALLBACK_MAPS:
            continue
        w, h, cells, pri_behs, sec_behs, is_frlg = johto_grids[hname]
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

    # 8. Verify OBJ palette budget <= 14/16 when provided
    max_obj_pals = 0
    if palette_budget is not None:
        for mid, count in palette_budget.items():
            max_obj_pals = max(max_obj_pals, count)
            if count > 14:
                raise ValueError(f"{mid}: OBJ palette count {count} exceeds 14/16 limit")

    return {
        "maps_verified": len(johto_maps),
        "non_legacy_maps_reachable": len(non_legacy),
        "connections_verified": checked_connections,
        "warps_verified": checked_warps,
        "fall_hole_landings_verified": len(fall_hole_targets),
        "actors_verified": checked_actors,
        "bg_events_verified": checked_bg_events,
        "max_obj_palettes": max_obj_pals,
    }


def convert_johto_hns(tree: Path, *, hns_root: Path | None = None) -> dict:
    """Replace all 151 Horizon Johto maps with native pokehns-expansion layouts & remappings.

    - Retains all 151 Horizon ``MAP_JOHTO_*`` (and ``MAP_KANTO_ROUTE28_LINK``) IDs & group slots.
    - Retains native Emerald 2F Pokemon Center layouts (remapping their stair return warp).
    - Crops combined/wide HnS maps (Olivine Lighthouse 1F..6F, National Park gates, Elm's Lab,
      Goldenrod Magnet Train Station) into clean standalone rooms.
    - Remaps outdoor connections, warps (including external Kanto Route 22/23 links), actors,
      bg_events, heal locations, Fly points, and hardcoded Johto script/C coordinates in ``tree``.
    - Runs build-time reachability, warp, symmetry, and OBJ-palette integrity validation.
    """
    tree = Path(tree)
    if hns_root is None:
        donor = _locate_hns_donor_repo(_REPO_ROOT)
        with tempfile.TemporaryDirectory(prefix="horizon-m5-hns-") as work:
            archived = extract_hns_archive(donor, HNS_COMMIT, Path(work), required_hns_paths())
            return convert_johto_hns(tree, hns_root=archived)

    hns_root = Path(hns_root)
    manifest_info = validate_manifest(hns_root)
    tileset_report = stage_hns_tilesets(tree, hns_root, manifest_info)
    symbol_map = tileset_report["symbol_map"]
    dir_map = tileset_report["dir_map"]
    staged_dir_by_symbol = {symbol_map[donor]: rel for donor, rel in dir_map.items()}

    target_mb_names = load_metatile_behavior_names(tree / "include" / "constants" / "metatile_behaviors.h")
    mb_id = {name: bid for bid, name in target_mb_names.items()}
    warp_beh_ids = {mb_id[n] for n in _WARP_BEHAVIOR_NAMES if n in mb_id}
    hole_beh_ids = {mb_id[n] for n in _FALL_HOLE_BEHAVIOR_NAMES if n in mb_id}
    surf_beh_ids = {mb_id[n] for n in _SURF_BEHAVIOR_NAMES if n in mb_id}
    counter_beh = mb_id["MB_COUNTER"]
    ice_beh = mb_id.get("MB_ICE")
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

    # Load staged Horizon layouts.json and all 151 existing Horizon Johto map.json files
    layouts_path = tree / "data" / "layouts" / "layouts.json"
    layouts_json = json.loads(layouts_path.read_text(encoding="utf-8"))
    layouts_by_id = {
        entry["id"]: entry for entry in layouts_json["layouts"] if isinstance(entry, dict) and "id" in entry
    }

    hz_maps: dict[str, dict] = {}
    hz_paths: dict[str, Path] = {}
    expected_map_ids: dict[str, str] = {}
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        dname = horizon_map_dir_name(hname)
        mp = tree / "data" / "maps" / dname / "map.json"
        mdata = json.loads(mp.read_text(encoding="utf-8"))
        hz_maps[hname] = mdata
        hz_paths[hname] = mp
        expected_map_ids[hname] = mdata["id"]

    # Preserve Bugsy (from AzaleaTown_GymArena) and Pryce (from MahoganyTown_GymLeaderRoom)
    # with their authentic M5 HeartGold sprites before remapping so unified Gyms host them directly.
    bugsy_template = next(
        (dict(o) for o in hz_maps["AzaleaTown_GymArena"]["object_events"] if o.get("script") == "HorizonM4_Bugsy"),
        None,
    )
    if bugsy_template and not any(
        o.get("script") == "HorizonM4_Bugsy" for o in hz_maps["AzaleaTown_Gym"]["object_events"]
    ):
        hz_maps["AzaleaTown_Gym"]["object_events"].append(dict(bugsy_template))

    pryce_template = next(
        (dict(o) for o in hz_maps["MahoganyTown_GymLeaderRoom"]["object_events"] if o.get("script") == "HorizonM4_Pryce"),
        None,
    )
    if pryce_template and not any(
        o.get("script") == "HorizonM4_Pryce" for o in hz_maps["MahoganyTown_Gym"]["object_events"]
    ):
        hz_maps["MahoganyTown_Gym"]["object_events"].append(dict(pryce_template))

    # Load all unique HnS donor map.json files
    hns_maps_by_dir: dict[str, dict] = {}
    hns_id_to_hnames: dict[str, list[str]] = {}
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        hdir = JOHTO_HNS_MAPS[hname]
        if hdir not in hns_maps_by_dir:
            hns_maps_by_dir[hdir] = json.loads((hns_root / "data" / "maps" / hdir / "map.json").read_text(encoding="utf-8"))
        hns_id = hns_maps_by_dir[hdir]["id"]
        hns_id_to_hnames.setdefault(hns_id, []).append(hname)

    # Clone 4 seamless warp metatiles into HnS secondary tilesets with abundant free slots:
    # 1) Pokemon Center 1F -> 2F upstairs escalator tile (MB_NON_ANIMATED_DOOR)
    pc_upstairs_mt = _clone_secondary_metatile_with_behavior(
        tree,
        dir_map["gTileset_Kanto_PokemonCenter_Hns"],
        818,  # native escalator graphic
        dir_map["gTileset_Johto_Building_Hns"],
        mb_id["MB_NON_ANIMATED_DOOR"],
        layer_type_override=0,
    )
    # 2) Route 26 north road edge -> VictoryRoad_Gatehouse (MB_NORTH_ARROW_WARP, cloned from road (14,0))
    r26_meta = manifest_info["maps"]["Route26"]
    r26_cells = _read_u16_grid(hns_root / r26_meta["blockdata_filepath"], r26_meta["width"], r26_meta["height"])
    r26_north_mt = _clone_secondary_metatile_with_behavior(
        tree,
        dir_map["gTileset_Blackthorn_Hns"],
        r26_cells[14] & 0x3FF,
        dir_map["gTileset_Johto_General_Hns"],
        mb_id["MB_NORTH_ARROW_WARP"],
    )
    # 3) Route 28 west trail edge (0, 21..23) -> MtSilverSummit (MB_WEST_ARROW_WARP)
    r28_meta = manifest_info["maps"]["Route28_Link"]
    r28_cells = _read_u16_grid(hns_root / r28_meta["blockdata_filepath"], r28_meta["width"], r28_meta["height"])
    r28_west_mt = _clone_secondary_metatile_with_behavior(
        tree,
        dir_map["gTileset_ViridianCity_Hns"],
        r28_cells[22 * r28_meta["width"] + 0] & 0x3FF,
        dir_map["gTileset_Johto_NorthEast_Hns"],
        mb_id["MB_WEST_ARROW_WARP"],
    )
    # 4) VictoryRoad_Gatehouse east doormat right tile (21, 9) -> Kanto Route 23 (MB_SOUTH_ARROW_WARP)
    vrg_meta = manifest_info["maps"]["VictoryRoad_Gatehouse"]
    vrg_cells = _read_u16_grid(hns_root / vrg_meta["blockdata_filepath"], vrg_meta["width"], vrg_meta["height"])
    vrg_r23_mt = _clone_secondary_metatile_with_behavior(
        tree,
        dir_map["gTileset_PokemonCenter_White_Hns"],
        vrg_cells[9 * vrg_meta["width"] + 21] & 0x3FF,
        dir_map["gTileset_Johto_Building_Hns"],
        mb_id["MB_SOUTH_ARROW_WARP"],
    )

    # 1. Swap layouts for all 141 HnS Johto maps (retain native Emerald 2F Pokemon Centers)
    hns_layout_ids: list[str] = []
    grids: dict[str, tuple[int, int, list[int], list[int], list[int], bool]] = {}
    ts_beh_cache: dict[str, list[int]] = {}
    bridge_tiles_patched = 0

    def staged_behs(staged_ts_sym: str) -> list[int]:
        if staged_ts_sym not in ts_beh_cache:
            ts_beh_cache[staged_ts_sym] = _load_staged_ts_behaviors(tree, staged_dir_by_symbol[staged_ts_sym], True)
        return ts_beh_cache[staged_ts_sym]

    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        mdata = hz_maps[hname]
        layout = layouts_by_id[mdata["layout"]]
        if hname in RETAINED_EMERALD_2F_MAPS:
            w, h = int(layout["width"]), int(layout["height"])
            cells = _read_u16_grid(tree / layout["blockdata_filepath"], w, h)
            grids[hname] = (w, h, cells, [], [], False)
            continue

        meta = manifest_info["maps"][hname]
        src_w, src_h = meta["width"], meta["height"]
        raw_block = (hns_root / meta["blockdata_filepath"]).read_bytes()
        raw_border = (hns_root / meta["border_filepath"]).read_bytes()

        if hname in HNS_LAYOUT_CROPS:
            cx, cy, cw, ch = HNS_LAYOUT_CROPS[hname]
            raw_block = crop_map_blockdata(raw_block, src_w, src_h, cx, cy, cw, ch)
            w, h = cw, ch
        else:
            w, h = src_w, src_h

        cells = [v for (v,) in iter_unpack("<H", raw_block)]
        bridge_tiles_patched += _apply_gym_reachability_bridges(hname, cells, w)

        # Place native warp metatiles for custom Horizon transitions
        if hname.endswith("_PokemonCenter_1F") and hname != "IndigoPlateau_PokemonCenter_1F":
            ux, uy = (18, 6) if hname == "GoldenrodCity_PokemonCenter_1F" else (14, 3)
            cells[uy * w + ux] = 0x3000 | pc_upstairs_mt
        elif hname == "Route26":
            for rx in (13, 14, 15):
                cells[0 * w + rx] = 0x3000 | r26_north_mt
        elif hname == "Route28_Link":
            for ry in (21, 22, 23):
                cells[ry * w + 0] = 0x3000 | r28_west_mt
        elif hname == "IndigoPlateau":
            # Use gTileset_IndigoPlateau_Hns's native MB_SOUTH_ARROW_WARP (742) on south exit road
            for ix in (10, 11, 12):
                cells[(h - 1) * w + ix] = 0x3000 | 742
        elif hname == "RadioTower_5F":
            # Match 4F's east flight, including the solid steps beside the landing.
            for y, row in enumerate(((0x738, 0x750, 0x751), (0x33B3, 0x758, 0x759),
                                     (0x33A9, 0x760, 0x761)), 4):
                cells[y * w + 29:y * w + 32] = row
        elif hname == "VictoryRoad_1F":
            # Place extra south arrow warp at (31, 47) beside (30, 47) for Kanto Route 23 link
            cells[47 * w + 31] = cells[47 * w + 30]
        elif hname == "VictoryRoad_2F":
            # Place extra ladder warp at (8, 15) beside (7, 15) for Kanto Route 23 link
            cells[15 * w + 8] = cells[15 * w + 7]
        elif hname == "MahoganyTown_Mart":
            # Reveal native secret stairs (metatile 653, MB_NON_ANIMATED_DOOR) to Rocket HQ B1F
            # (HorizonM4_BlocksJohtoTransition gates entry behind Lake of Rage completion).
            cells[4 * w + 8] = 0x3000 | 653
        elif hname in (
            "IndigoPlateau_WillRoom",
            "IndigoPlateau_KogaRoom",
            "IndigoPlateau_BrunoRoom",
            "IndigoPlateau_KarenRoom",
            "IndigoPlateau_LanceRoom",
        ):
            # Reveal native open League north door (metatile 662, MB_NON_ANIMATED_DOOR)
            # (HorizonM4_BlocksJohtoTransition enforces defeating each E4 member before entry).
            cells[2 * w + 6] = 0x3000 | 662
        elif hname == "VictoryRoad_Gatehouse":
            # Place Kanto Route 23 east doormat warp at walkable (21, 9) beside Route 22 (20, 9)
            cells[9 * w + 21] = 0x3000 | vrg_r23_mt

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
        layout["layout_version"] = "frlg"
        hns_layout_ids.append(layout["id"])

        grids[hname] = (w, h, cells, staged_behs(pri_sym), staged_behs(sec_sym), True)

    _write_json(layouts_path, layouts_json)
    allow_hns_frlg_layouts(tree, hns_layout_ids)

    # 2. Remap outdoor connections from HnS donors (symmetric pairs across mapped Horizon maps only)
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        if hname in RETAINED_EMERALD_2F_MAPS:
            continue
        hd = hns_maps_by_dir[JOHTO_HNS_MAPS[hname]]
        new_conns = []
        seen_conn_keys: set[tuple[str, str]] = set()
        for conn in hd.get("connections") or []:
            target_hid = conn["map"]
            if target_hid not in hns_id_to_hnames:
                continue
            # All outdoor maps are 1-to-1 in JOHTO_HNS_MAPS
            target_hname = hns_id_to_hnames[target_hid][0]
            target_hz_id = expected_map_ids[target_hname]
            key = (conn["direction"], target_hz_id)
            if key in seen_conn_keys:
                continue
            seen_conn_keys.add(key)
            new_conns.append(
                {
                    "map": target_hz_id,
                    "offset": int(conn["offset"]),
                    "direction": conn["direction"],
                }
            )
        hz_maps[hname]["connections"] = new_conns or None

    # 3. Deterministic Warp Remapping across all 151 Johto maps (+ Kanto Route 22/23 links)
    # First pass: collect raw HnS warps per Horizon map (with crop offset applied) tagged with
    # donor source index so reciprocal dest_warp_id pairs resolve deterministically.
    # Each entry: dict(x, y, elevation, dest_map, donor_src_idx, donor_dst_idx, explicit_dst_idx)
    raw_warps: dict[str, list[dict]] = {hname: [] for hname in EXPECTED_HORIZON_JOHTO_MAPS}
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
        # Deduplicate exact coordinate warps (e.g. EcruteakCity_Gym_hns has a duplicate trap at (9, 37))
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

    # Special donor map ID -> Horizon map resolver (handles cropped Lighthouse & National Park gates)
    lighthouse_hns_id = hns_maps_by_dir["OlivineCity_Lighthouse_hns"]["id"]
    lighthouse_donor_warps = hns_maps_by_dir["OlivineCity_Lighthouse_hns"]["warp_events"]
    natpark_gate_hns_id = hns_maps_by_dir["Gate_NationalPark_hns"]["id"]
    natpark_gate_donor_warps = hns_maps_by_dir["Gate_NationalPark_hns"]["warp_events"]

    def resolve_target_hname(dest_hid: str, dest_donor_idx: int) -> str | None:
        if dest_hid == lighthouse_hns_id:
            if 0 <= dest_donor_idx < len(lighthouse_donor_warps):
                return _resolve_lighthouse_floor(int(lighthouse_donor_warps[dest_donor_idx]["x"]))
            return None
        if dest_hid == natpark_gate_hns_id:
            if 0 <= dest_donor_idx < len(natpark_gate_donor_warps):
                return _resolve_natpark_gate_wing(int(natpark_gate_donor_warps[dest_donor_idx]["x"]))
            return None
        if dest_hid not in hns_id_to_hnames:
            return None
        candidates = [c for c in hns_id_to_hnames[dest_hid] if c not in LEGACY_FALLBACK_MAPS and c not in RETAINED_EMERALD_2F_MAPS]
        return candidates[0] if candidates else None

    # Pre-pass: collect destination-only fall-hole landing warps targeted by kept fall-hole warps
    # (VictoryRoad_3F -> 2F, EcruteakCity_Gym reset pad (10,43), IcePath_B1F -> B2F,
    # OlivineLighthouse_2F..6F drop landings, etc.) so they are retained whenever coll == 0.
    fall_hole_landing_targets: set[tuple[str, int]] = set()
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        if hname in RETAINED_EMERALD_2F_MAPS or hname in LEGACY_FALLBACK_MAPS:
            continue
        hd = hns_maps_by_dir[JOHTO_HNS_MAPS[hname]]
        cx, cy, cw, ch = HNS_LAYOUT_CROPS.get(hname, (0, 0, grids[hname][0], grids[hname][1]))
        w, h, cells, pri_behs, sec_behs, is_frlg = grids[hname]
        for wp in hd.get("warp_events") or []:
            wx, wy = int(wp["x"]) - cx, int(wp["y"]) - cy
            if not (0 <= wx < cw and 0 <= wy < ch):
                continue
            beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs, is_frlg)
            if beh in hole_beh_ids:
                dest_didx = int(wp["dest_warp_id"])
                target_hname = resolve_target_hname(wp["dest_map"], dest_didx)
                if target_hname is not None:
                    fall_hole_landing_targets.add((target_hname, dest_didx))

    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        if hname in RETAINED_EMERALD_2F_MAPS or hname in LEGACY_FALLBACK_MAPS:
            continue
        hdir = JOHTO_HNS_MAPS[hname]
        hd = hns_maps_by_dir[hdir]
        cx, cy, cw, ch = HNS_LAYOUT_CROPS.get(hname, (0, 0, grids[hname][0], grids[hname][1]))
        w, h, cells, pri_behs, sec_behs, is_frlg = grids[hname]

        for wi, wp in enumerate(hd.get("warp_events") or []):
            wx_src, wy_src = int(wp["x"]), int(wp["y"])
            wx, wy = wx_src - cx, wy_src - cy
            if not (0 <= wx < cw and 0 <= wy < ch):
                continue
            # Keep tile if it has warp-triggering behavior OR is a walkable destination-only fall landing
            beh = _grid_behavior(cells, w, wx, wy, pri_behs, sec_behs, is_frlg)
            coll = _grid_collision(cells, w, wx, wy)
            is_fall_landing = (hname, wi) in fall_hole_landing_targets and coll == 0
            if beh not in warp_beh_ids and not is_fall_landing:
                continue
            dest_hid = wp["dest_map"]
            dest_didx = int(wp["dest_warp_id"])

            # Special remappings for HnS maps whose target name differs in Horizon:
            if hname == "VictoryRoad_Gatehouse" and dest_hid == "MAP_ROUTE26NORTH_HNS":
                add_warp(hname, wx, wy, expected_map_ids["Route26"], donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "VictoryRoad_Gatehouse" and dest_hid == "MAP_ROUTE22_HNS":
                add_warp(hname, wx, wy, "MAP_ROUTE22", donor_src_idx=wi, explicit_dst_idx=0)
                continue
            if hname == "VictoryRoad_3F" and dest_hid == "MAP_ROUTE23_HNS":
                add_warp(hname, wx, wy, expected_map_ids["IndigoPlateau"], donor_src_idx=wi, explicit_dst_idx=1)
                continue
            if hname == "IcePath_B2F" and dest_hid == "MAP_ICE_PATH_B4F_HNS":
                add_warp(hname, wx, wy, expected_map_ids["IcePath_B3F"], donor_src_idx=wi, donor_dst_hname="IcePath_B3F", donor_dst_idx=0)
                continue
            if hname == "IcePath_B3F" and dest_hid == "MAP_ICE_PATH_B4F_HNS":
                add_warp(hname, wx, wy, expected_map_ids["IcePath_B2F"], donor_src_idx=wi, donor_dst_hname="IcePath_B2F", donor_dst_idx=1)
                continue
            if hname == "RadioTower_ObservationDeck" and dest_hid == "MAP_GOLDENROD_CITY_DEPARTMENT_STORE_6F_HNS":
                add_warp(hname, wx, wy, expected_map_ids["RadioTower_5F"], donor_src_idx=wi, explicit_dst_idx=2)
                continue
            if hname == "MtSilverSummit" and dest_hid == "MAP_MT_SILVER_3F_HNS":
                add_warp(hname, wx, wy, expected_map_ids["Route28_Link"], donor_src_idx=wi, explicit_dst_idx=1)
                continue

            target_hname = resolve_target_hname(dest_hid, dest_didx)
            if target_hname is None:
                continue
            # Drop HnS lighthouse drop-landing warps whose dest_warp_id == 0 (one-way fall targets)
            # Only keep drop-landing warps as valid targets by pointing them safely to warp 0 of their own floor or keeping valid
            if hdir == "OlivineCity_Lighthouse_hns" and dest_hid == lighthouse_hns_id and dest_didx == 0:
                # In HnS these are fall-landing markers (dest_warp_id=0 -> OlivineCity exit!).
                # Redirect safely to OlivineLighthouse_1F warp 0 or skip if non-warp tile (already filtered above).
                add_warp(
                    hname,
                    wx,
                    wy,
                    expected_map_ids["OlivineLighthouse_1F"],
                    elevation=int(wp.get("elevation", 0)),
                    donor_src_idx=wi,
                    explicit_dst_idx=0,
                )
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

    # Wire custom Horizon warps:
    # A) 10 PokemonCenter_1F <-> PokemonCenter_2F upstairs/downstairs stairs
    for pc2 in sorted(RETAINED_EMERALD_2F_MAPS):
        pc1 = pc2.replace("_2F", "_1F")
        ux, uy = (18, 6) if pc1 == "GoldenrodCity_PokemonCenter_1F" else (14, 3)
        pc1_up_idx = add_warp(pc1, ux, uy, expected_map_ids[pc2], explicit_dst_idx=0)
        # Keep existing Emerald 2F stair warp coords, remap dest_warp_id -> pc1_up_idx
        orig_2f_warps = hz_maps[pc2].get("warp_events") or []
        if not orig_2f_warps:
            raise ValueError(f"{pc2}: missing native 2F stair warp")
        w0 = orig_2f_warps[0]
        add_warp(pc2, int(w0["x"]), int(w0["y"]), expected_map_ids[pc1], explicit_dst_idx=pc1_up_idx)

    # B) Route26 north road edge (13..15, 0) <-> VictoryRoad_Gatehouse south entrance (warp 0)
    r26_gate_idx = donor_idx_to_new[("VictoryRoad_Gatehouse", 0)]
    r26_north_indices = [
        add_warp("Route26", rx, 0, expected_map_ids["VictoryRoad_Gatehouse"], explicit_dst_idx=r26_gate_idx)
        for rx in (13, 14, 15)
    ]
    raw_warps["VictoryRoad_Gatehouse"][r26_gate_idx]["explicit_dst_idx"] = r26_north_indices[1]  # center tile (14, 0)

    # C) Route28_Link west trail edge (0, 21..23) <-> MtSilverSummit south entrance (warp 0)
    r28_west_indices = [
        add_warp("Route28_Link", 0, ry, expected_map_ids["MtSilverSummit"], explicit_dst_idx=0)
        for ry in (21, 22, 23)
    ]
    raw_warps["MtSilverSummit"][0]["explicit_dst_idx"] = r28_west_indices[1]  # center tile (0, 22)

    # D) IndigoPlateau south exit <-> VictoryRoad_3F north exit & Kanto Route 23
    vr3_exit_idx = donor_idx_to_new[("VictoryRoad_3F", 0)]
    ip_h = grids["IndigoPlateau"][1]
    ip_vr3_idx = add_warp("IndigoPlateau", 11, ip_h - 1, expected_map_ids["VictoryRoad_3F"], explicit_dst_idx=vr3_exit_idx)
    add_warp("IndigoPlateau", 12, ip_h - 1, expected_map_ids["VictoryRoad_3F"], explicit_dst_idx=vr3_exit_idx)
    ip_r23_idx = add_warp("IndigoPlateau", 10, ip_h - 1, "MAP_ROUTE23", explicit_dst_idx=4)
    raw_warps["VictoryRoad_3F"][vr3_exit_idx]["explicit_dst_idx"] = ip_vr3_idx

    # E) RadioTower_5F east wing (29, 5) <-> RadioTower_ObservationDeck (22, 5)
    rt5_deck_idx = add_warp("RadioTower_5F", 29, 5, expected_map_ids["RadioTower_ObservationDeck"], explicit_dst_idx=0)
    raw_warps["RadioTower_ObservationDeck"][0]["explicit_dst_idx"] = rt5_deck_idx

    # F) External Kanto Route 22 & Route 23 links on VictoryRoad_Gatehouse, VictoryRoad_1F, VictoryRoad_2F
    vrg_r22_idx = donor_idx_to_new[("VictoryRoad_Gatehouse", 4)]
    # Add Route 23 link on VictoryRoad_Gatehouse east doormat (21, 9) beside Route 22 door (20, 9)
    vrg_r23_idx = add_warp("VictoryRoad_Gatehouse", 21, 9, "MAP_ROUTE23", explicit_dst_idx=2)
    vr1_r23_idx = add_warp("VictoryRoad_1F", 31, 47, "MAP_ROUTE23", explicit_dst_idx=0)
    vr2_r23_idx = add_warp("VictoryRoad_2F", 8, 15, "MAP_ROUTE23", explicit_dst_idx=1)

    # Update Kanto Route22_Frlg and Route23_Frlg dest_warp_id indices to match new Johto warp slots
    for ext_dir, remap_fn in (
        ("Route22_Frlg", lambda wp: vrg_r22_idx if wp["dest_map"] == expected_map_ids["VictoryRoad_Gatehouse"] else None),
        (
            "Route23_Frlg",
            lambda wp: (
                vr1_r23_idx
                if wp["dest_map"] == expected_map_ids["VictoryRoad_1F"]
                else vr2_r23_idx
                if wp["dest_map"] == expected_map_ids["VictoryRoad_2F"]
                else vrg_r23_idx
                if wp["dest_map"] == expected_map_ids["VictoryRoad_Gatehouse"]
                else ip_r23_idx
                if wp["dest_map"] == expected_map_ids["IndigoPlateau"]
                else None
            ),
        ),
    ):
        ext_path = tree / "data" / "maps" / ext_dir / "map.json"
        if ext_path.is_file():
            ext_data = json.loads(ext_path.read_text(encoding="utf-8"))
            changed = False
            for wp in ext_data.get("warp_events") or []:
                new_idx = remap_fn(wp)
                if new_idx is not None:
                    wp["dest_warp_id"] = str(new_idx)
                    changed = True
            if changed:
                _write_json(ext_path, ext_data)

    # G) Legacy fallback maps: valid exit warps back to parent map so no save ever traps
    azalea_gym_door = donor_idx_to_new[("AzaleaTown", 6)]
    mahogany_gym_door = donor_idx_to_new[("MahoganyTown", 3)]
    add_warp("AzaleaTown_GymArena", 11, 44, expected_map_ids["AzaleaTown"], explicit_dst_idx=azalea_gym_door)
    add_warp("MahoganyTown_GymRoom2", 12, 28, expected_map_ids["MahoganyTown"], explicit_dst_idx=mahogany_gym_door)
    add_warp("MahoganyTown_GymLeaderRoom", 12, 28, expected_map_ids["MahoganyTown"], explicit_dst_idx=mahogany_gym_door)
    add_warp(
        "OlivineLighthouse_Exterior",
        13,
        14,
        expected_map_ids["OlivineLighthouse_5F"],
        explicit_dst_idx=donor_idx_to_new[("OlivineLighthouse_5F", 13)],
    )
    add_warp("VioletCity_West_Gatehouse", 11, 5, expected_map_ids["VioletCity"], explicit_dst_idx=0)
    add_warp("VioletCity_West_Gatehouse", 1, 5, expected_map_ids["Route36"], explicit_dst_idx=0)

    # Finalize warp_events on all 151 Johto maps by resolving donor_dst_idx -> new warp index
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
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
                    # Fallback: first warp on target map returning to hname, else warp 0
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

    # 4. Remap all Horizon object_events and bg_events onto verified valid HnS coordinates
    counter_scripts = {"_Nurse", "HorizonM2b_Clerk", "HorizonM4_Pharmacy", "HorizonM2b_LinkClosed", "HorizonM4_Guard"}
    placed_envoys: dict[str, tuple[int, int]] = {}
    envoy_entries: dict[str, tuple[int, int]] = {}
    magnet_train_arrival: tuple[int, int] = (16, 22)

    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        mdata = hz_maps[hname]
        if hname in RETAINED_EMERALD_2F_MAPS:
            continue

        w, h, cells, pri_behs, sec_behs, is_frlg = grids[hname]
        cx, cy = HNS_LAYOUT_CROPS.get(hname, (0, 0, w, h))[:2]
        hd = hns_maps_by_dir[JOHTO_HNS_MAPS[hname]]
        warp_coords = {(int(wp["x"]), int(wp["y"])) for wp in mdata["warp_events"]}

        # Compute elevation-aware + MB_ICE-aware BFS reachable tiles from entry warps (+ outdoor borders)
        seeds = list(warp_coords)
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
            is_frlg=is_frlg,
            enforce_elevation=True,
            ice_beh=ice_beh,
            ledge_behs=ledge_behs,
        )

        used_coords: set[tuple[int, int]] = set()
        shared_counters: dict[str, int] = {}

        for obj in mdata.get("object_events") or []:
            script = obj.get("script") or ""
            is_water_actor = (hname == "LakeOfRage" and script == "HorizonM4_Rage")
            is_counter_actor = any(tok in script for tok in counter_scripts)

            # Determine ideal anchor coordinate in cropped local space
            anchor: tuple[int, int] | None = None
            is_explicit = False
            if (hname, script) in HNS_SHARED_SCRIPT_COORDS:
                idx = shared_counters.get(script, 0)
                shared_counters[script] = idx + 1
                pts = HNS_SHARED_SCRIPT_COORDS[(hname, script)]
                if idx < len(pts):
                    anchor = (pts[idx][0] - cx, pts[idx][1] - cy)
                    is_explicit = True
            elif (hname, script) in HNS_ACTOR_EXPLICIT_COORDS:
                ax, ay = HNS_ACTOR_EXPLICIT_COORDS[(hname, script)]
                anchor = (ax - cx, ay - cy)
                is_explicit = True
            elif script.endswith("_Nurse"):
                for do in hd.get("object_events") or []:
                    if "Nurse" in (do.get("script") or ""):
                        anchor = (int(do["x"]) - cx, int(do["y"]) - cy)
                        break
            elif script == "HorizonM2b_Clerk":
                for do in hd.get("object_events") or []:
                    if "Clerk" in (do.get("script") or "") or "MART_EMPLOYEE" in (do.get("graphics_id") or ""):
                        anchor = (int(do["x"]) - cx, int(do["y"]) - cy)
                        break

            def _actor_elevation_for_tile(tx: int, ty: int) -> int:
                if is_water_actor:
                    return 1
                te = _grid_elevation(cells, w, tx, ty)
                return te if te != 0 else 3

            # Validate anchor or snap to nearest valid open tile (explicit entries strictly fail on error)
            chosen: tuple[int, int] | None = None
            if anchor is not None:
                ax, ay = anchor
                in_bounds = 0 <= ax < w and 0 <= ay < h
                free = (ax, ay) not in used_coords and (ax, ay) not in warp_coords
                if in_bounds and free:
                    cand_elev = _actor_elevation_for_tile(ax, ay)
                    if is_water_actor:
                        beh = _grid_behavior(cells, w, ax, ay, pri_behs, sec_behs, is_frlg)
                        if beh in surf_beh_ids:
                            chosen = (ax, ay)
                    elif is_counter_actor:
                        # Nurses/Clerks stand directly adjacent or behind an intervening MB_COUNTER tile
                        if _counter_actor_accessible(
                            ax, ay, cand_elev, reach, cells, w, h, pri_behs, sec_behs, is_frlg, counter_beh
                        ):
                            chosen = (ax, ay)
                    else:
                        coll = _grid_collision(cells, w, ax, ay)
                        beh = _grid_behavior(cells, w, ax, ay, pri_behs, sec_behs, is_frlg)
                        has_adj = any(
                            0 <= ax + dx < w
                            and 0 <= ay + dy < h
                            and (ax + dx, ay + dy) in reach
                            and (ax + dx, ay + dy) not in warp_coords
                            and _elevations_compatible(cand_elev, _grid_elevation(cells, w, ax + dx, ay + dy))
                            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))
                        )
                        if coll == 0 and beh not in surf_beh_ids and (ax, ay) in reach and has_adj:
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
                    allow_surf=is_water_actor,
                    surf_behs=surf_beh_ids,
                    pri_behs=pri_behs,
                    sec_behs=sec_behs,
                    is_frlg=is_frlg,
                )

            obj["x"], obj["y"] = chosen[0], chosen[1]
            obj["elevation"] = _actor_elevation_for_tile(chosen[0], chosen[1])
            if script == "HorizonM2b_Clerk":
                facing = "DOWN" if hname in ("GoldenrodCity_Mart", "CianwoodCity_Mart") else "RIGHT"
                obj.update(graphics_id="OBJ_EVENT_GFX_MART_EMPLOYEE", movement_type="MOVEMENT_TYPE_FACE_" + facing,
                           movement_range_x=0, movement_range_y=0)
            elif script == "HorizonM4_Pharmacy":
                obj.update(movement_type="MOVEMENT_TYPE_FACE_DOWN", movement_range_x=0, movement_range_y=0)
            used_coords.add(chosen)
            if script == "HorizonWorld_Envoy":
                placed_envoys[hname] = chosen
                # Compute a clean walkable non-warp entry tile right inside warp 0
                w0 = mdata["warp_events"][0]
                w0_pt = (int(w0["x"]), int(w0["y"]))
                envoy_entries[hname] = _find_nearest_open_tile(
                    cells, w, h, (w0_pt[0], max(0, w0_pt[1] - 1)), reach, used_coords | warp_coords
                )
            if hname == "GoldenrodCity_MagnetTrainStation" and script == "HorizonKanto_TrainFromGoldenrod":
                magnet_train_arrival = _find_nearest_open_tile(
                    cells, w, h, (chosen[0], chosen[1] + 2), reach, used_coords | warp_coords
                )

        # Remap non-frontier bg_events (drop obsolete M4 HorizonM4Johto_Frontier signs)
        new_bgs = []
        pc_beh = mb_id["MB_PC"]
        for bg in mdata.get("bg_events") or []:
            bscript = bg.get("script") or ""
            if bscript == "HorizonM4Johto_Frontier":
                continue
            bx, by = int(bg["x"]), int(bg["y"])
            if bscript == "HorizonM2b_Storage":
                pcs = [(x, y) for y in range(h) for x in range(w) if _grid_behavior(cells, w, x, y, pri_behs, sec_behs, is_frlg) == pc_beh]
                if pcs:
                    bx, by = pcs[0]
                    bg = dict(bg, script="EventScript_PC")
                else:
                    donor_pcs = [
                        (int(dbg["x"]) - cx, int(dbg["y"]) - cy)
                        for dbg in hd.get("bg_events") or []
                        if "PC" in (dbg.get("script") or "")
                        and 0 <= int(dbg["x"]) - cx < w
                        and 0 <= int(dbg["y"]) - cy < h
                    ]
                    if donor_pcs:
                        bx, by = donor_pcs[0]
            elif bscript == "HorizonM2b_Room":
                # Place on TV stand (4, 2) directly above walkable (4, 3) in NewBarkTown_PlayersHouse_2F
                bx, by = 4, 2
            elif bscript == "HorizonM4_CianwoodSwitch":
                # Place switch on wall (9, 3) directly north of walkable elev=4 tile (9, 4)
                # so pressing A facing UP (BG_EVENT_PLAYER_FACING_NORTH) activates it reliably.
                bx, by = 9, 3
            elif bscript == "HorizonM4_Beasts":
                # Place at Suicune's pedestal tile (16, 9), reachable via the south stair (16, 10)
                bx, by = 16, 9
            elif bscript == "HorizonKanto_SilverSign":
                # Place on wall right above west Route 28 exit (1, 9) in ReceptionGate_hns
                bx, by = 2, 8
            new_bgs.append(dict(bg, x=bx, y=by, elevation=0))
        if hname == "NewBarkTown_PlayersHouse_2F" and not any(
            bg.get("script") in ("EventScript_PC", "HorizonM2b_Storage") for bg in new_bgs
        ):
            # HnS NewBarkTown_PlayersHouse_2F_hns places the bedroom PC at (1, 1) via bg_event
            # rather than MB_PC metatile behavior; bind EventScript_PC directly above walkable (1, 2).
            new_bgs.append({
                "type": "sign",
                "x": 1,
                "y": 1,
                "elevation": 0,
                "player_facing_dir": "BG_EVENT_PLAYER_FACING_NORTH",
                "script": "EventScript_PC",
            })
        mdata["bg_events"] = new_bgs

    # Write all 151 updated Johto map.json files
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        _write_json(hz_paths[hname], hz_maps[hname])

    # 5. Remap all Johto heal_locations.json entries (respawn centers + Fly points)
    heals_path = tree / "src" / "data" / "heal_locations.json"
    heals_json = json.loads(heals_path.read_text(encoding="utf-8"))
    johto_id_to_hname = {v: k for k, v in expected_map_ids.items()}

    # Compute exact respawn/fly coordinates for every Johto heal location
    fly_coords: dict[str, tuple[int, int]] = {}
    respawn_coords: dict[str, tuple[int, int]] = {}
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        if hname == "NewBarkTown_PlayersHouse_1F":
            mom = hz_maps[hname]["object_events"][0]
            respawn_coords[expected_map_ids[hname]] = (int(mom["x"]), int(mom["y"]) + 1)
        elif hname.endswith("_PokemonCenter_1F"):
            nurse = next(o for o in hz_maps[hname]["object_events"] if (o.get("script") or "").endswith("_Nurse"))
            respawn_coords[expected_map_ids[hname]] = (int(nurse["x"]), int(nurse["y"]) + 2)

    for town_name, door_target in (
        ("NewBarkTown", "NewBarkTown_PlayersHouse_1F"),
        ("CherrygroveCity", "CherrygroveCity_PokemonCenter_1F"),
        ("VioletCity", "VioletCity_PokemonCenter_1F"),
        ("AzaleaTown", "AzaleaTown_PokemonCenter_1F"),
        ("GoldenrodCity", "GoldenrodCity_PokemonCenter_1F"),
        ("EcruteakCity", "EcruteakCity_PokemonCenter_1F"),
        ("OlivineCity", "OlivineCity_PokemonCenter_1F"),
        ("CianwoodCity", "CianwoodCity_PokemonCenter_1F"),
        ("MahoganyTown", "MahoganyTown_PokemonCenter_1F"),
        ("BlackthornCity", "BlackthornCity_PokemonCenter_1F"),
        ("IndigoPlateau", "IndigoPlateau_PokemonCenter_1F"),
        ("Route32", "Route32_PokemonCenter_1F"),
    ):
        target_id = expected_map_ids[door_target]
        door = next(w for w in hz_maps[town_name]["warp_events"] if w["dest_map"] == target_id)
        fly_coords[expected_map_ids[town_name]] = (int(door["x"]), int(door["y"]) + 1)
    # Lake of Rage has no Pokemon Center: land right on the open shore south of Lance (30, 37)
    lance_obj = next(o for o in hz_maps["LakeOfRage"]["object_events"] if o.get("script") == "HorizonM4_RageLance")
    fly_coords[expected_map_ids["LakeOfRage"]] = (int(lance_obj["x"]), int(lance_obj["y"]) + 1)

    for hl in heals_json["heal_locations"]:
        hid = hl.get("id", "")
        mid = hl.get("map", "")
        if hid.startswith("HEAL_LOCATION_FLY_JOHTO_") and mid in fly_coords:
            fx, fy = fly_coords[mid]
            if fx > 127 or fy > 127:
                raise ValueError(f"{hid}: Fly coordinates ({fx},{fy}) exceed signed 8-bit warp limit")
            hl["x"], hl["y"] = fx, fy
        elif hid.startswith("HEAL_LOCATION_JOHTO_") and mid in respawn_coords:
            rx, ry = respawn_coords[mid]
            if rx > 127 or ry > 127:
                raise ValueError(f"{hid}: respawn coordinates ({rx},{ry}) exceed signed 8-bit warp limit")
            hl["x"], hl["y"] = rx, ry
            if "respawn_x" in hl:
                hl["respawn_x"], hl["respawn_y"] = rx, ry
    _write_json(heals_path, heals_json)

    # 6. Remap hardcoded Johto coordinates in staged tree scripts & C sources (M5 tree only!)
    olivine_pier_obj = next(o for o in hz_maps["OlivineHarbor"]["object_events"] if o.get("script") == "HorizonM3_Pier")
    olivine_landing = (int(olivine_pier_obj["x"]), int(olivine_pier_obj["y"]) + 1)
    indigo_respawn = respawn_coords[expected_map_ids["IndigoPlateau_PokemonCenter_1F"]]
    indigo_departure = (indigo_respawn[0], indigo_respawn[1] + 3)
    new_bark_home = fly_coords[expected_map_ids["NewBarkTown"]]
    cherrygrove_w = grids["CherrygroveCity"][0]

    # 6a. data/scripts/horizon_johto_story.inc
    story_inc = tree / "data" / "scripts" / "horizon_johto_story.inc"
    if story_inc.is_file():
        stxt = story_inc.read_text(encoding="utf-8")
        # Replace M4 CianwoodDryChannel setmetatile block with clean no-op return
        stxt, n_cw = re.subn(
            r"HorizonM4_CianwoodDryChannel::\n(?:\tsetmetatile[^\n]*\n)+\treturn",
            "HorizonM4_CianwoodDryChannel::\n\treturn",
            stxt,
        )
        if n_cw != 1:
            raise ValueError(f"Expected 1 HorizonM4_CianwoodDryChannel block, found {n_cw}")
        stxt, n_ih = re.subn(
            r"\twarp MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, \d+, \d+",
            f"\twarp MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, {indigo_respawn[0]}, {indigo_respawn[1]}",
            stxt,
        )
        if n_ih != 1:
            raise ValueError(f"Expected 1 IndigoHall warp in horizon_johto_story.inc, found {n_ih}")
        story_inc.write_text(stxt, encoding="utf-8")

    # 6b. data/scripts/horizon_kanto_campaign.inc (Saffron -> Goldenrod Magnet Train warp)
    kanto_inc = tree / "data" / "scripts" / "horizon_kanto_campaign.inc"
    if kanto_inc.is_file():
        ktxt = kanto_inc.read_text(encoding="utf-8")
        ktxt, n_mt = re.subn(
            r"\twarp MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION, \d+, \d+",
            f"\twarp MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION, {magnet_train_arrival[0]}, {magnet_train_arrival[1]}",
            ktxt,
        )
        if n_mt != 1:
            raise ValueError(f"Expected 1 Goldenrod Magnet Train warp in horizon_kanto_campaign.inc, found {n_mt}")
        kanto_inc.write_text(ktxt, encoding="utf-8")

    # 6c. src/horizon/horizon_gba_m2b.c (Cherrygrove east width + Route 31 Dark Cave door)
    m2b_c = tree / "src" / "horizon" / "horizon_gba_m2b.c"
    if m2b_c.is_file():
        _replace_once_text(
            m2b_c,
            "    case MAP_JOHTO_CHERRYGROVE_CITY:\n        if (x == 64",
            f"    case MAP_JOHTO_CHERRYGROVE_CITY:\n        if (x == {cherrygrove_w}",
        )
        _replace_once_text(
            m2b_c,
            "    case MAP_JOHTO_ROUTE31:\n        if (x == 53 && y == 13)",
            "    case MAP_JOHTO_ROUTE31:\n        if (x == 48 && y == 9)",
        )

    # 6d. src/horizon/horizon_gba_m3.c (Olivine Harbor pier & New Bark Town home landing)
    m3_c = tree / "src" / "horizon" / "horizon_gba_m3.c"
    if m3_c.is_file():
        _replace_once_text(
            m3_c,
            "    [HORIZON_REGION_JOHTO] = {MAP_JOHTO_OLIVINE_HARBOR, 27, 23},",
            f"    [HORIZON_REGION_JOHTO] = {{MAP_JOHTO_OLIVINE_HARBOR, {olivine_landing[0]}, {olivine_landing[1]}}},",
        )
        _replace_once_text(
            m3_c,
            "    [HORIZON_REGION_JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN, 23, 13},",
            f"    [HORIZON_REGION_JOHTO] = {{MAP_JOHTO_NEW_BARK_TOWN, {new_bark_home[0]}, {new_bark_home[1]}}},",
        )

    # 6e. src/horizon/horizon_gba_m5.c (World departures & Pokemon Center stair facing)
    m5_c = tree / "src" / "horizon" / "horizon_gba_m5.c"
    if m5_c.is_file():
        _replace_once_text(
            m5_c,
            "    {MAP_JOHTO_OLIVINE_HARBOR, 27, 23, HORIZON_REGION_JOHTO},",
            f"    {{MAP_JOHTO_OLIVINE_HARBOR, {olivine_landing[0]}, {olivine_landing[1]}, HORIZON_REGION_JOHTO}},",
        )
        _replace_once_text(
            m5_c,
            "    {MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, 11, 23, HORIZON_REGION_JOHTO},",
            f"    {{MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, {indigo_departure[0]}, {indigo_departure[1]}, HORIZON_REGION_JOHTO}},",
        )
        _replace_once_text(
            m5_c,
            "    case MAP_JOHTO_##town##_POKEMON_CENTER_1F: \\\n"
            "        return ArrivedFromWarp(MAP_JOHTO_##town##_POKEMON_CENTER_2F, 14, 17) ? DIR_WEST : DIR_NONE; \\",
            "    case MAP_JOHTO_##town##_POKEMON_CENTER_1F: \\\n"
            "        return (ArrivedFromWarp(MAP_JOHTO_##town##_POKEMON_CENTER_2F, 14, 3) \\\n"
            "             || ArrivedFromWarp(MAP_JOHTO_##town##_POKEMON_CENTER_2F, 18, 6)) ? DIR_WEST : DIR_NONE; \\",
        )
        _replace_once_text(
            m5_c,
            "    case MAP_JOHTO_RADIO_TOWER_2F:\n"
            "        return ArrivedFromWarp(MAP_JOHTO_RADIO_TOWER_3F, 3, 5) ? DIR_EAST : DIR_NONE;\n"
            "    case MAP_JOHTO_MAHOGANY_TOWN_MART:\n"
            "        return ArrivedFromWarp(MAP_JOHTO_ROCKET_HQ_B1F, 6, 4) ? DIR_SOUTH : DIR_NONE;",
            "    case MAP_JOHTO_RADIO_TOWER_2F:\n"
            "        return ArrivedFromWarp(MAP_JOHTO_RADIO_TOWER_3F, 10, 5) ? DIR_WEST : DIR_NONE;\n"
            "    case MAP_JOHTO_MAHOGANY_TOWN_MART:\n"
            "        return ArrivedFromWarp(MAP_JOHTO_ROCKET_HQ_B1F, 8, 4) ? DIR_SOUTH : DIR_NONE;",
        )

    # 7. Run build-time integrity, reachability & OBJ-palette validator
    from .world_championship_m5 import overworld_palette_budget

    palette_budget = overworld_palette_budget(tree, hz_maps)
    validation = validate_johto_hns_conversion(
        tree,
        expected_map_ids=expected_map_ids,
        staged_dir_by_symbol=staged_dir_by_symbol,
        palette_budget=palette_budget,
    )

    # Export remapped Johto story actor positions (non-legacy maps) for M5 verification & receipt
    remapped_story_actors: dict[str, dict] = {}
    for hname in EXPECTED_HORIZON_JOHTO_MAPS:
        if hname in LEGACY_FALLBACK_MAPS:
            continue
        mdata = hz_maps[hname]
        for idx, obj in enumerate(mdata.get("object_events") or [], 1):
            script = obj.get("script") or ""
            if script.startswith(("HorizonM2b_", "HorizonM4_", "HorizonKanto_", "HorizonWorld_", "HorizonM3_")):
                key = script.split("_", 1)[1]
                if script == "HorizonM4_Amphy":
                    key = "LighthouseJasmine"
                elif script == "HorizonM4_Beasts":
                    if "Suicune" not in remapped_story_actors:
                        key = "Suicune"
                    elif "Raikou" not in remapped_story_actors:
                        key = "Raikou"
                    else:
                        key = "Entei"
                elif key in remapped_story_actors:
                    continue
                remapped_story_actors[key] = {
                    "map": mdata["id"],
                    "x": int(obj["x"]),
                    "y": int(obj["y"]),
                    "elevation": int(obj.get("elevation", 3)),
                    "local_id": idx,
                    "script": script,
                }

    return {
        "mode": "pokehns_expansion_native",
        "hns_commit": HNS_COMMIT,
        "maps_total": len(EXPECTED_HORIZON_JOHTO_MAPS),
        "hns_layouts_swapped": len(hns_layout_ids),
        "retained_emerald_2f": len(RETAINED_EMERALD_2F_MAPS),
        "cropped_layouts": sorted(HNS_LAYOUT_CROPS.keys()),
        "bridge_tiles_patched": bridge_tiles_patched,
        "tilesets": {
            "primary_count": tileset_report["primary_count"],
            "secondary_count": tileset_report["secondary_count"],
            "total_tilesets": tileset_report["total_tilesets"],
            "staged_anim_frames": tileset_report["staged_anim_frames"],
        },
        "envoys": placed_envoys,
        "envoy_entries": envoy_entries,
        "olivine_landing": olivine_landing,
        "indigo_respawn": indigo_respawn,
        "indigo_departure": indigo_departure,
        "new_bark_home": new_bark_home,
        "magnet_train_arrival": magnet_train_arrival,
        "story_actors": remapped_story_actors,
        "obj_palette_budget": palette_budget,
        "validation": validation,
    }
