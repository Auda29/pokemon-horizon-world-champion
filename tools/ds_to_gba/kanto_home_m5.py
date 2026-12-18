"""Install native Kanto rooms without changing the saved map and layout IDs."""

import json
from struct import iter_unpack, pack_into, unpack_from

from .m3 import KANTO_NAMES, write_json


def read_json(path):
    return json.loads(path.read_text())


def install(tree):
    maps = tree / "data/maps"
    layouts_path = tree / "data/layouts/layouts.json"
    layouts = read_json(layouts_path)
    by_id = {entry["id"]: entry for entry in layouts["layouts"]}
    lower_name, upper_name = reversed(KANTO_NAMES)
    lower_id, upper_id = (f"MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_{floor}F" for floor in (1, 2))
    pal = read_json(maps / "PalletTown_Frlg/map.json")
    entrance = next(i for i, warp in enumerate(pal["warp_events"]) if warp["dest_map"] == lower_id)
    if pal["warp_events"][entrance]["dest_warp_id"] != "0":
        raise ValueError("Pallet's Horizon house entrance must land at the doormat")

    report = {}
    fixtures = (
        (("TV", 6, 1), ("Table", 6, 4)),
        (("PC", 1, 1), ("Books", 4, 1), ("Console", 6, 5), ("Bed", 2, 6), ("WallSign", 11, 1)),
    )
    for floor, (name, signs) in enumerate(zip((lower_name, upper_name), fixtures, strict=True), 1):
        path = maps / name / "map.json"
        room = read_json(path)
        # M4's FireRed adapter already imports, translates and packs these
        # exact two layouts from the locked donor. Reuse its staged banks.
        native = read_json(maps / f"PalletTown_PlayersHouse_{floor}F_Frlg/map.json")
        entry, source = by_id[room["layout"]], by_id[native["layout"]]
        for key in ("width", "height", "primary_tileset", "secondary_tileset", "layout_version"):
            entry[key] = source[key]
        for key in ("blockdata_filepath", "border_filepath"):
            (tree / entry[key]).write_bytes((tree / source[key]).read_bytes())

        room["music"] = native["music"]
        room["warp_events"] = []
        for warp in native["warp_events"]:
            dest = warp["dest_map"]
            if dest == "MAP_PALLET_TOWN":
                # The adapter maps FireRed's unused fourth exit onto its
                # second mat tile. Use only the two actual exits.
                if (warp["x"], warp["y"]) in {(w["x"], w["y"]) for w in room["warp_events"]}:
                    continue
                target, index = dest, str(entrance)
            elif floor == 1 and dest == "MAP_PALLET_TOWN_PLAYERS_HOUSE_2F":
                target, index = upper_id, "0"
            elif floor == 2 and dest == "MAP_PALLET_TOWN_PLAYERS_HOUSE_1F":
                target, index = lower_id, "2"
            else:
                raise ValueError(f"{name}: unexpected native warp {warp}")
            room["warp_events"].append(dict(warp, dest_map=target, dest_warp_id=index))

        if floor == 1:
            # The donor mat spans half a tile on either side of one warp.
            # Extend its center (including MB_SOUTH_ARROW_WARP) and door trim
            # over both exits without editing the shared FireRed tileset.
            blocks_path = tree / entry["blockdata_filepath"]
            data = bytearray(blocks_path.read_bytes())
            if [(w["x"], w["y"]) for w in room["warp_events"][:2]] != [(5, 8), (4, 8)]:
                raise ValueError("Pallet exit coordinates changed")
            for y, center, edge in ((8, 0x300A, 0x300B), (9, 0x0410, 0x0411)):
                offset = 2 * (y * entry["width"] + 4)
                if unpack_from("<3H", data, offset) != (center, edge, 0x3000 if y == 8 else 0x0404):
                    raise ValueError("Pallet doorway art changed")
                pack_into("<2H", data, offset + 2, center, edge)
            blocks_path.write_bytes(data)
            room["object_events"] = [dict(room["object_events"][0], x=8, y=4, elevation=3,
                                          graphics_id="OBJ_EVENT_GFX_MOM_FRLG",
                                          movement_type="MOVEMENT_TYPE_FACE_LEFT")]
        room["bg_events"] = [
            dict(type="sign", x=x, y=y, elevation=0, player_facing_dir="BG_EVENT_PLAYER_FACING_ANY",
                 script=f"HorizonM5_PalletHome{fixture}")
            for fixture, x, y in signs
        ]
        write_json(path, room)

        blocks = tuple(word for word, in iter_unpack("<H", (tree / entry["blockdata_filepath"]).read_bytes()))
        free = [(w["x"], w["y"]) for w in room["warp_events"] + room["object_events"]]
        free += [(5, 7), (8, 3)] if floor == 1 else [(7, 3)]
        if len(set(free)) != len(free) or any(
            not (0 <= x < entry["width"] and 0 <= y < entry["height"])
            or blocks[y * entry["width"] + x] & 0xC00 for x, y in free
        ):
            raise ValueError(f"{name}: blocked native entry, stairs, recovery spot, or actor")
        report[name] = dict(layout=room["layout"], source=native["layout"], warps=room["warp_events"])

    write_json(layouts_path, layouts)
    # Keep the canonical heal coordinates for matching the raw WarpData in
    # old batteries. Whiteout uses the distinct, walkable position by Mom.
    heals_path = tree / "src/data/heal_locations.json"
    heals = read_json(heals_path)
    heal = next(row for row in heals["heal_locations"] if row["id"] == "HEAL_LOCATION_KANTO_PALLET_HORIZON")
    heal.update(respawn_x=8, respawn_y=3)
    write_json(heals_path, heals)
    return report
