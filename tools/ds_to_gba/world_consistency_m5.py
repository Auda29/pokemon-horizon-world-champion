"""Final M5-only map and encounter adjustments shared by the regional imports."""

import json
from struct import iter_unpack, pack_into

from .pilot import write_json

SLOPES = ("Johto_MtSilver_Outside", "Johto_MtSilver_MountainSide", "Johto_MtSilver_Snow")
BUILDINGS = ("Sinnoh_IRON_ISLAND_HOUSE", "Sinnoh_VALLEY_WINDWORKS_BUILDING", "Sinnoh_FUEGO_IRONWORKS_BUILDING")
CAVES = ("Johto_UnionCave_1F", "Johto_SlowpokeWell_Entrance", "Johto_SlowpokeWell_B1F", "Johto_MtMortar_1F")
# The gangway and both Meadow doors are one tile wide. Move residents before
# the living-world pass records their scripts, ranges and interaction cells.
RESIDENTS = (
    ("SSAnne_Exterior_Frlg", 1, (32, 9), (31, 9)),
    ("Sinnoh_VALLEY_WINDWORKS_OUTSIDE", 1, (21, 80), (20, 80)),
    ("Sinnoh_FLOAROMA_TOWN", 1, (4, 3), (3, 4)),
    ("Sinnoh_FLOAROMA_TOWN", 2, (5, 3), (6, 4)),
    ("Sinnoh_SNOWPOINT_CITY", 5, (17, 8), (18, 8)),
)


def move_residents(tree):
    for name, local, old, new in RESIDENTS:
        path = tree / "data/maps" / name / "map.json"
        room = json.loads(path.read_text())
        obj = room["object_events"][local - 1]
        if (obj["x"], obj["y"]) != old or any((e["x"], e["y"]) == new for e in room["object_events"]):
            raise ValueError(f"{name} #{local} resident layout changed")
        obj["x"], obj["y"] = new
        write_json(path, room)


# Use the common outdoor bank on both sides. Retain the east arrow on the
# Route 222 gate and all collision/elevation bits, including the cliff corner.
SEAMS = {
    "Sinnoh_Route228": {(12 + i, 89): tile for i, tile in enumerate((0x1CE, 0x1CF) * 2 + (1,) * 4)},
    "Sinnoh_HEARTHOME_CITY": {(4, 46): 0x1CE},
    "Sinnoh_SUNYSHORE_CITY": {(4, 46): 0x79, (4, 49): 0x69},
    "Sinnoh_ROUTE_222": {(89, 22): 0x101, (89, 23): 0x5E, (89, 24): 0x111},
}


def fix_seams(tree):
    layouts = json.loads((tree / "data/layouts/layouts.json").read_text())["layouts"]
    by_id = {row["id"]: row for row in layouts}
    for name, changes in SEAMS.items():
        room = json.loads((tree / "data/maps" / name / "map.json").read_text())
        layout = by_id[room["layout"]]
        path = tree / layout["blockdata_filepath"]
        raw = bytearray(path.read_bytes())
        cells = [cell for cell, in iter_unpack("<H", raw)]
        for (x, y), tile in changes.items():
            pos = y * layout["width"] + x
            if (cells[pos] & 1023) < 512 or tile >= 512:
                raise ValueError(f"{name} ({x},{y}) bank changed")
            pack_into("<H", raw, 2 * pos, (cells[pos] & 0xFC00) | tile)
        path.write_bytes(raw)


DRY = {"MAP_JOHTO_MT_SILVER_" + room for room in (
    "1F_ITEM_ROOM", "3F", "MOUNTAIN_SIDE", "SNOW", "1F_MOLTRES_ROOM")} | {"MAP_JOHTO_WHIRL_ISLANDS_B2F"}
LAND = {
    "MAP_KANTO_ROUTE28_LINK": (40, 46, "PONYTA TANGELA DODUO RAPIDASH DODRIO URSARING DONPHAN"),
    "MAP_JOHTO_RUINS_OF_ALPH_OUTSIDE": (3, 6, "NATU NATU NATU WOOPER SMEARGLE"),
    "MAP_JOHTO_SLOWPOKE_WELL_ENTRANCE": (5, 8, "ZUBAT ZUBAT SLOWPOKE"),
}
WATER = {
    "MAP_KANTO_ROUTE28_LINK": (35, 44, "POLIWHIRL POLIWHIRL POLIWAG GOLDUCK"),
    "MAP_JOHTO_RUINS_OF_ALPH_OUTSIDE": (10, 20, "WOOPER WOOPER QUAGSIRE"),
    "MAP_JOHTO_SLOWPOKE_WELL_ENTRANCE": (10, 20, "SLOWPOKE SLOWPOKE SLOWBRO"),
}


def table(rate, size, data):
    lo, hi, roster = data
    species = roster.split()
    return dict(encounter_rate=rate, mons=[
        dict(min_level=lo, max_level=hi, species="SPECIES_" + species[i % len(species)]) for i in range(size)])


def fishing(name):
    if "WHIRL_ISLANDS" in name:
        common, evolved, rare = "HORSEA", "SEADRA", "SEEL"
    elif name == "MAP_ROUTE18":
        common, evolved, rare = "KRABBY", "KINGLER", "HORSEA"
    elif "SLOWPOKE" in name:
        common, evolved, rare = "SLOWPOKE", "SLOWBRO", "GOLDEEN"
    elif "UNION_CAVE" in name or "MT_MORTAR" in name:
        common, evolved, rare = "GOLDEEN", "SEAKING", "REMORAID"
    else:
        common, evolved, rare = "POLIWAG", "POLIWHIRL", "GOLDEEN"
    # Native slot groups are 2 Old Rod, 3 Good Rod and 5 Super Rod.
    rods = ((5, 10, f"MAGIKARP {common}"), (10, 25, f"{common} MAGIKARP {rare}"),
            (25, 40, f"{evolved} {common} GYARADOS {rare} {evolved}"))
    return dict(encounter_rate=30, mons=[dict(min_level=lo, max_level=hi, species="SPECIES_" + species)
                                         for lo, hi, roster in rods for species in roster.split()])


def install_wild(tree):
    path = tree / "src/data/wild_encounters.json"
    data = json.loads(path.read_text())
    rows = data["wild_encounter_groups"][0]["encounters"]
    for name, land in LAND.items():
        if any(row["map"] == name for row in rows):
            raise ValueError(f"Duplicate wild table for {name}")
        for time in ("Morning", "Day", "Evening", "Night"):
            rows.append(dict(map=name, base_label="gM97" + name.replace("_", "") + "_" + time,
                             land_mons=table(15, 12, land), water_mons=table(4, 5, WATER[name])))
    rods = set()
    for row in rows:
        name = row["map"]
        if name in DRY:
            row.pop("water_mons")
        elif (name in {"MAP_ROUTE18", "MAP_JOHTO_VICTORY_ROAD_2F"}
              or row["base_label"].startswith(("gM92", "gM93", "gM97")) and "water_mons" in row):
            row["fishing_mons"] = fishing(name)
            rods.add(name)
    write_json(path, data)
    return sorted(rods)


def install(tree):
    for name in SLOPES + BUILDINGS + CAVES:
        path = tree / "data/maps" / name / "map.json"
        room = json.loads(path.read_text())
        room["allow_escaping"] = name in CAVES
        if name in CAVES:
            room["map_type"] = "MAP_TYPE_UNDERGROUND"
        write_json(path, room)
    path = tree / "data/scripts/horizon_kanto_campaign.inc"
    scripts = path.read_text()
    for station in ("JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION", "KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F"):
        warp = "\twarp MAP_" + station + ","
        if scripts.count(warp) != 1:
            raise ValueError(f"Missing departure for {station}")
        scripts = scripts.replace(warp, "\t.ifdef HorizonM5Enabled\n\tspecial HorizonM5_TrainDeparture\n\t.endif\n" + warp)
    path.write_text(scripts)
    fix_seams(tree)
    return dict(fishing=install_wild(tree), dry=sorted(DRY), seam_cells=sum(map(len, SEAMS.values())))
