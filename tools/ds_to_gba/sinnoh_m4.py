"""Frozen ID and save-space registry for the M4 Sinnoh foundation."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

from . import platinum_adapter as platinum
from .sinnoh import MAPS as M3_MAPS, read_land
from .sinnoh_geometry import Crop, validate_layout_size

LEDGER_PATH = Path(__file__).with_name("sinnoh_m4_ledger.json")
AUDIT_HASHES = {
    "maps.csv": "868dc7ff6e6e5bf0412e9d5e2ae3b080b0a80a409a13e35c6c470f7200191b04",
    "exclusions.csv": "a7741342f0b55fcd96b15a58ce295332a6708a2b85641fb27f99004edb0819dc",
}
MAP_RANGES = ((0x4D00, 0x4D0D), (0x5000, 0x507E), (0x5100, 0x517E), (0x5200, 0x5256))
M3_STABLE_IDS = (0x04000001, 0x04000002, *range(0x04000102, 0x0400010E))
HARBOR = 0x5256
HEADER_COUNT = 593
HEADER_SENTINELS = ["MAP_HEADER_COUNT", "MAP_HEADER_INVALID = MAP_HEADER_COUNT", "MAP_HEADER_DYNAMIC = 4095"]
ETERNA_FOREST = 0x511A
ETERNA_CROP = Crop(10, 7, 80, 84)
ETERNA_MATRIX = "res/field/matrices/map_matrix_007.json"
ETERNA_EVENTS = "res/field/events/events_eterna_forest.json"
LAND_DIR = "res/field/maps/data"
AUDIT_DONOR_PATHS = (platinum.MAP_HEADERS, platinum.TILE_BEHAVIORS, ETERNA_MATRIX, ETERNA_EVENTS,
                     *(f"{LAND_DIR}/map_data_{i:03}.bin" for i in range(338, 347)))

# Inclusive intervals. Native flags and vars are independent namespaces.
RESERVATIONS = {
    "native_flags": {"fly": ["0x4D3", "0x4E1"], "puzzle_mirrors": ["0x4E2", "0x4EF"]},
    "native_vars": {"puzzle_and_league": ["0x40DB", "0x40DC"]},
    "hzsv_flags": {
        "story_and_variants": [128, 175],
        "gym_tm_delivery": [176, 183],
        "field_action_pickups": [184, 191],
        "bosses_puzzles_world_state": [192, 215],
        "legacy_geometry_migration": [216, 216],
    },
    "hzsv_preserved_flags": {"entry": [224, 235], "pass": [248, 248]},
}
PROTECTED = {
    "native_flags": {
        "Hoenn": ((0x4F0, 0x4FE),),
        "Johto": ((0x265, 0x26F), (0x493, 0x49F)),
        "Kanto": ((0x4B0, 0x4D2),),
    },
    "native_vars": {"Hoenn": ((0x40F7, 0x40F9),), "Johto": ((0x404E, 0x404E),)},
}


def _read_frozen_csv(directory, name):
    with (directory / name).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != AUDIT_HASHES[name]:
            raise ValueError(f"{name} differs from the frozen Sinnoh audit")
    with (directory / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def from_audit(directory):
    maps = []
    for row in _read_frozen_csv(directory, "maps.csv"):
        donor_id = int(row["ds_id"]) if row["ds_id"] else None
        maps.append(dict(packed_id=row["gba"], stable_id=row["stable"], donor_id=donor_id,
                         header=row["header"], disposition=row["disposition"],
                         source_size=[int(row["ds_bbox_w"]), int(row["ds_bbox_h"])] if donor_id is not None else None))
    exclusions = [
        dict(donor_id=int(row["ds_id"]), header=row["header"], reason=row["reason"], seal=row["seal"])
        for row in _read_frozen_csv(directory, "exclusions.csv")
    ]
    data = dict(schema_version=1, donor_commit=platinum.DONOR_COMMIT, audit_csv_sha256=AUDIT_HASHES,
                reservations=RESERVATIONS, maps=sorted(maps, key=lambda row: row["packed_id"]),
                excluded_headers=exclusions)
    validate_ledger(data)
    return data


def _hex_id(value, digits):
    if not isinstance(value, str) or not re.fullmatch(rf"0x[0-9A-F]{{{digits}}}", value):
        raise ValueError(f"Expected a {digits}-digit hexadecimal ID, got {value!r}")
    return int(value, 16)


def _entries(rows, expected_count, fields):
    if not isinstance(rows, list) or len(rows) != expected_count:
        raise ValueError(f"Expected {expected_count} Sinnoh ledger rows")
    for row in rows:
        if not isinstance(row, dict) or row.keys() != fields:
            raise ValueError(f"Unexpected Sinnoh ledger row schema: {row}")
        if not isinstance(row["header"], str) or not re.fullmatch(r"[A-Z0-9_]+", row["header"]):
            raise ValueError(f"Invalid Sinnoh map header: {row['header']}")
        yield row


def _require_text(row, *fields):
    if any(not isinstance(row[field], str) or not row[field].strip() for field in fields):
        raise ValueError(f"{row['header']}: missing disposition or sealing rule")


def validate_reservations(reservations):
    if reservations != RESERVATIONS:
        raise ValueError("Sinnoh save-space reservations differ from the frozen allocation")
    for space, protected in PROTECTED.items():
        allocated = set()
        for first, last in reservations[space].values():
            slots = set(range(int(first, 16), int(last, 16) + 1))
            if slots & allocated:
                raise ValueError(f"Overlapping Sinnoh {space} allocations")
            for region, intervals in protected.items():
                if any(slots.intersection(range(low, high + 1)) for low, high in intervals):
                    raise ValueError(f"Sinnoh {space} overlap with {region}")
            allocated.update(slots)
    hzsv = [set(range(low, high + 1)) for space in ("hzsv_flags", "hzsv_preserved_flags")
            for low, high in reservations[space].values()]
    if sum(map(len, hzsv)) != len(set().union(*hzsv)):
        raise ValueError("Overlapping Sinnoh HZSV allocations")


def validate_ledger(data, donor_headers=None):
    if (not isinstance(data, dict)
        or data.keys() != {"schema_version", "donor_commit", "audit_csv_sha256", "reservations", "maps", "excluded_headers", "campaign_allocations"}
        or type(data["schema_version"]) is not int or data["schema_version"] != 1
        or data["donor_commit"] != platinum.DONOR_COMMIT or data["audit_csv_sha256"] != AUDIT_HASHES):
        raise ValueError("Invalid Sinnoh ledger schema or donor pin")
    validate_reservations(data["reservations"])
    allocations=data["campaign_allocations"]
    claimed=[int(n) for group in ("receipts","distortion") for n in allocations[group]]
    if len(claimed)!=len(set(claimed)) or any(not 128<=n<=215 or 152<=n<=155 or 160<=n<=173 or 176<=n<=191 for n in claimed):
        raise ValueError("Invalid Sinnoh campaign receipt allocations")


    covered = {}
    seen_headers = set()

    def claim_header(row):
        donor_id = row["donor_id"]
        header = row["header"]
        if type(donor_id) is not int or not 0 <= donor_id < HEADER_COUNT or donor_id in covered:
            raise ValueError(f"{header}: duplicate or invalid Platinum header ID {donor_id!r}")
        if header in seen_headers:
            raise ValueError(f"Duplicate Platinum header: {header}")
        covered[donor_id] = "MAP_HEADER_" + header
        seen_headers.add(header)

    packed_ids = (number for first, last in MAP_RANGES for number in range(first, last + 1))
    stable_ids = set()
    padded_sizes = []
    fields = {"packed_id", "stable_id", "donor_id", "header", "disposition", "source_size"}
    for row, expected in zip(_entries(data["maps"], 355, fields), packed_ids, strict=True):
        packed = _hex_id(row["packed_id"], 4)
        stable = _hex_id(row["stable_id"], 8)
        if packed != expected or packed & 0xFF > 126:
            raise ValueError(f"{row['header']}: unexpected or duplicate packed ID 0x{packed:04X}")
        index = packed & 0xFF
        legacy = packed >> 8 == 0x4D
        wanted = M3_STABLE_IDS[index] if legacy else 0x04010000 + packed
        if stable != wanted or stable in stable_ids:
            raise ValueError(f"{row['header']}: unexpected or duplicate stable ID 0x{stable:08X}")
        stable_ids.add(stable)
        _require_text(row, "disposition")

        if packed == HARBOR:
            if row["header"] != "CANALAVE_HARBOR" or row["donor_id"] is not None or row["source_size"] is not None:
                raise ValueError("Canalave Harbor is the sole authored map in the ledger")
            continue
        claim_header(row)
        if legacy and row["header"] != M3_MAPS[index][1]:
            raise ValueError(f"{row['header']}: legacy Sinnoh map order changed")
        dimensions = row["source_size"]
        if not isinstance(dimensions, list) or len(dimensions) != 2 or any(type(n) is not int for n in dimensions):
            raise ValueError(f"{row['header']}: expected a source width and height")
        if packed == ETERNA_FOREST:
            if row["header"] != "ETERNA_FOREST" or dimensions != [96, 96]:
                raise ValueError("Eterna Forest source footprint changed")
            padded_sizes.append(ETERNA_CROP.validate_bounds(*dimensions))
        else:
            padded_sizes.append(validate_layout_size(*dimensions))

    for row in _entries(data["excluded_headers"], 239, {"donor_id", "header", "reason", "seal"}):
        claim_header(row)
        _require_text(row, "reason", "seal")
    if set(covered) != set(range(HEADER_COUNT)):
        raise ValueError("Included and sealed maps must cover every Platinum header exactly once")
    if donor_headers is not None and donor_headers != [*(covered[i] for i in range(HEADER_COUNT)), *HEADER_SENTINELS]:
        raise ValueError("Sinnoh ledger disagrees with the pinned Platinum header table")
    return max(padded_sizes)


def ledger():
    data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    validate_ledger(data)
    return data


def audit_eterna_crop(snapshot):
    """Verify measurements in the pinned source without producing a layout."""
    matrix = json.loads((snapshot / ETERNA_MATRIX).read_text())["maps"]
    if [len(row) for row in matrix] != [3, 3, 3]:
        raise ValueError("Unexpected Eterna Forest source dimensions")
    walkable = 0
    for row, models in enumerate(matrix):
        for column, model in enumerate(models):
            words = read_land((snapshot / LAND_DIR / f"map_data_{int(model[4:]):03}.bin").read_bytes())
            for cell, word in enumerate(words):
                if not word & 0x8000:
                    ETERNA_CROP.project((column * 32 + cell % 32, row * 32 + cell // 32))
                    walkable += 1
    events = json.loads((snapshot / ETERNA_EVENTS).read_text())
    origins = 0
    for entries in events.values():
        for event in entries:
            ETERNA_CROP.project((event["x"], event["z"]))
            origins += 1
    if (walkable, origins) != (1607, 34):
        raise ValueError(f"Eterna Forest crop input drift: {walkable} walkable cells, {origins} event origins")
    return dict(padded_cells=ETERNA_CROP.validate_bounds(96, 96), walkable_cells=walkable, event_origins=origins)


def preflight(tree, snapshot):
    data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    max_padded = validate_ledger(data, (snapshot / platinum.MAP_HEADERS).read_text().splitlines())
    platinum.validate_behavior_tables((snapshot / platinum.TILE_BEHAVIORS).read_text(),
                                      (tree / "include/constants/metatile_behaviors.h").read_text())

    groups = json.loads((tree / "data/maps/map_groups.json").read_text())
    expected = ["Sinnoh_" + name for name, *_ in M3_MAPS]
    if len(groups["group_order"]) != 0x50 or groups[groups["group_order"][0x4D]] != expected:
        raise ValueError("M4 Sinnoh foundation requires the unchanged legacy map groups")
    for space, prefix, filename in (("native_flags", "FLAG", "flags.h"), ("native_vars", "VAR", "vars.h")):
        native = (tree / "include/constants" / filename).read_text()
        for first, last in data["reservations"][space].values():
            for slot in range(int(first, 16), int(last, 16) + 1):
                if len(re.findall(rf"^#define {prefix}_UNUSED_0x{slot:X}\s+0x{slot:X}\b", native, re.M)) != 1:
                    raise ValueError(f"Sinnoh reservation {prefix} 0x{slot:X} is already occupied")
    return dict(maps=len(data["maps"]), excluded_headers=len(data["excluded_headers"]), legacy_maps=len(expected),
                terrain_behaviors=len(platinum.TERRAIN), max_source_padded_cells=max_padded,
                eterna_forest=audit_eterna_crop(snapshot))


def register_defog(tree):
    """Append the field-action item after the existing M4 item IDs."""
    for path, anchor, declaration in (
        ("include/constants/items.h", "    ITEMS_COUNT,", "    ITEM_HORIZON_DEFOG,\n"),
        ("src/data/items.h", "    [ITEM_MYSTERY_EGG] =", r'''    [ITEM_HORIZON_DEFOG] =
    {
        .name = ITEM_NAME("Defog"),
        .description = COMPOUND_STRING("A guide to clearing\nfog in the field."),
        .iconPic = gItemIcon_Potion,
        .iconPalette = gItemIconPalette_Potion,
        .importance = 1,
        .pocket = POCKET_KEY_ITEMS,
        .type = ITEM_USE_BAG_MENU,
        .fieldUseFunc = ItemUseOutOfBattle_CannotUse,
    },
'''),
    ):
        path = tree / path
        source = path.read_text()
        if source.count(anchor) != 1 or "ITEM_HORIZON_DEFOG" in source:
            raise ValueError(f"{path}: cannot register the M4 Defog item")
        path.write_text(source.replace(anchor, declaration + anchor))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Regenerate the Sinnoh ledger from the frozen audit CSVs")
    parser.add_argument("audit_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(from_audit(args.audit_directory), indent=2))
