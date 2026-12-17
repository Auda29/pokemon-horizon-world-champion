"""Append Goldenrod's upper floors and warehouse to the released M5 world."""

import re
import shutil
import struct

from .donor_parity_m5 import archive
from .johto_hns_m5 import hns_symbol_stem
from .johto_m92_expansion import header, map_id
from .m3 import object_event
from .pilot import append, write_json
from .sinnoh_polish_m5 import read

BASE = "GoldenrodCity_DepartmentStore_"
FLOORS = ("GoldenrodCity_Mart", *(BASE + f"{n}F" for n in range(2, 7)), BASE + "B1F")
LIFT = BASE + "Elevator"
STORAGE = "GoldenrodCity_UndergroundStorage"
NEW = (*FLOORS[1:], LIFT)
VENDING = "LilycoveCity_DepartmentStoreRooftop_EventScript_VendingMachine"
STAIRS = ((22, 24), (17, 22), (24, 24), (17, 22), (24, 24))


def sign(x, y, script):
    return dict(type="sign", x=x, y=y, elevation=0, player_facing_dir="BG_EVENT_PLAYER_FACING_ANY", script=script)


def warp(room, x, y, destination, slot):
    room["warp_events"].append(dict(x=x, y=y, elevation=0, dest_map=destination, dest_warp_id=str(slot)))


def stage(tree, rooms):
    sources = {n: (BASE[:-1] + "Basement" if n == FLOORS[-1] else BASE[:-1] + "Elevator" if n == LIFT else n)
               + "_hns" for n in NEW}
    return append_hns(tree, rooms, sources, rooms[FLOORS[0]], 0x4E46, "M93", "M163")


def append_hns(tree, rooms, sources, template, first, previous, milestone):
    path = tree / "data/maps/map_groups.json"
    groups = read(path)
    group = groups["group_order"][78]
    if group != "gMapGroup_Johto2" or 0x4E00 + len(groups[group]) != first or first + len(sources) > 0x4E7F:
        raise ValueError("Unexpected Johto2 suffix")
    layouts_path = tree / "data/layouts/layouts.json"
    layouts = read(layouts_path)
    paths = ["data/layouts", *(f"data/maps/{name}/map.json" for name in sources.values())]
    banks = (tree / "src/data/tilesets/headers.h").read_text()
    with archive("johto_gba", paths) as (source, commit):
        donor = {l["id"]: l for l in read(source / "data/layouts/layouts.json")["layouts"]}
        for n, name in sources.items():
            room = read(source / "data/maps" / name / "map.json")
            layout = donor[room["layout"]].copy()
            directory = "data/layouts/" + header(n)
            (tree / directory).mkdir(parents=True, exist_ok=True)
            for key, file in (("blockdata_filepath", "map.bin"), ("border_filepath", "border.bin")):
                target = directory + "/" + file
                shutil.copyfile(source / layout[key], tree / target)
                layout[key] = target
            for key in ("primary_tileset", "secondary_tileset"):
                layout[key] = "gTileset_" + hns_symbol_stem(layout[key])
                if layout[key] not in banks:
                    raise ValueError(layout[key])
            layout.update(id="LAYOUT_" + map_id(n)[4:], name=header(n) + "_Layout", layout_version="frlg")
            layouts["layouts"].append(layout)
            groups[group].append(header(n))
            rooms[n] = dict(template, id=map_id(n), name=header(n), layout=layout["id"],
                            object_events=[], bg_events=[], warp_events=[], coord_events=[])
    write_json(path, groups)
    write_json(layouts_path, layouts)
    path = tree / "tools/mapjson/mapjson.cpp"
    body = path.read_text()
    # mapjson uses binary_search, so keep the full allow-list sorted.
    match = re.search(r'(static const vector<string> kAllowed = \{)(.*?)(\n    \};)', body, re.S)
    if not match:
        raise ValueError("Missing HnS layout allow-list")
    allowed = sorted(set(re.findall(r'"([A-Z0-9_]+)"', match[2])) | {rooms[n]["layout"] for n in sources})
    path.write_text(body[:match.start(2)] + "\n        " + ",\n        ".join('"' + x + '"' for x in allowed) + body[match.end(2):])
    # Append to the shared region/frontier registry, preserving every old row.
    path = tree / "include/horizon_johto_maps.h"
    body = path.read_text()
    anchor = f"    HORIZON_{previous}_JOHTO_MAP_LIST(X)\n"
    if body.count(anchor) != 1:
        raise ValueError("Missing Johto registry suffix")
    suffix = " \\\n".join(f"    X({map_id(n)}, {0x01020000 | (first+i)}u)" for i, n in enumerate(sources))
    macro = f"HORIZON_{milestone}_JOHTO_MAP_LIST(X)"
    block = (f"#ifdef HORIZON_M5_WORLD\n#define {macro} " + chr(92) + "\n" + suffix
             + f"\n#else\n#define {macro}\n#endif\n")
    body = body.replace("#define HORIZON_JOHTO_MAP_LIST(X)", block + "#define HORIZON_JOHTO_MAP_LIST(X)", 1)
    path.write_text(body.replace(anchor, anchor.rstrip() + " " + chr(92) + f"\n    HORIZON_{milestone}_JOHTO_MAP_LIST(X)\n"))
    return {l["id"]: l for l in layouts["layouts"]}, commit


def edit_cells(tree, layout, changes):
    path = tree / layout["blockdata_filepath"]
    cells = bytearray(path.read_bytes())
    for (x, y), value in changes.items():
        struct.pack_into("<H", cells, 2 * (y * layout["width"] + x), value)
    path.write_bytes(cells)


def rest_beds(tree, layouts):
    """Reuse the cabin bed in four vacant facility metatiles, retaining the HQ floor."""
    from PIL import Image

    root = tree / "data/tilesets/secondary"
    cabin, hq = root / "morti_generic_building", root / "morti_facility"
    source = (cabin / "metatiles.bin").read_bytes()
    target = bytearray((hq / "metatiles.bin").read_bytes())
    attrs = bytearray((hq / "metatile_attributes.bin").read_bytes())
    refs = struct.unpack("<4096H", target)
    used = {ref & 1023 for ref in refs}
    if any(ref >> 12 == 12 for ref in refs) or any(target[0x6E*16:0x70*16] + target[0x76*16:0x78*16]):
        raise ValueError("Facility bed palette or metatiles already occupied")
    with Image.open(cabin / "tiles.png") as original, Image.open(hq / "tiles.png") as bank:
        tiles = bank.copy()

        def box(index):
            x, y = 8 * (index % 16), 8 * ((index - 512) // 16)
            return x, y, x + 8, y + 8

        free = iter(i for i in range(513, 1016) if i not in used and not tiles.crop(box(i)).getbbox())
        for part in (0, 1, 8, 9):
            offset = 0x6E + part
            foreground = struct.unpack_from("<4H", source, (0x5A + part)*16 + 8)
            bed = []
            for ref in foreground:
                slot = next(free)
                if ref >> 12 != 7 or ref & 1023 < 512:
                    raise ValueError("Cabin bed moved")
                tiles.paste(original.crop(box(ref & 1023)), box(slot))
                bed.append(0xC000 | (ref & 0xC00) | slot)
            floor = struct.unpack_from("<4H", target, 0x28*16)
            struct.pack_into("<8H", target, offset*16, *floor, *bed)
            struct.pack_into("<H", attrs, offset*2, 0x1000)
        tiles.save(hq / "tiles.png")
    shutil.copyfile(cabin / "palettes/07.pal", hq / "palettes/12.pal")
    (hq / "metatiles.bin").write_bytes(target)
    (hq / "metatile_attributes.bin").write_bytes(attrs)
    for name, x, y, tile in (("Sinnoh_ROUTE_216_HOUSE", 8, 1, 0x065A), ("Sinnoh_GALACTIC_HQ_2F", 40, 4, 0x066E)):
        changes = {(x+dx, y+dy): tile + 8*dy + dx for dx in (0, 1) for dy in (0, 1)}
        room = read(tree / f"data/maps/{name}/map.json")
        edit_cells(tree, layouts[room["layout"]], changes)


def elevator(rooms):
    script = header(LIFT) + "_MapScripts"
    lines = [script + "::", "\t.byte 0", script + "_Choose::", "\tlockall"]
    rooms[LIFT]["bg_events"].append(sign(0, 2, script + "_Choose"))
    warp(rooms[LIFT], 2, 5, "MAP_DYNAMIC", 255)
    labels = []
    for i, n in enumerate(FLOORS):
        # The donor marker lies above the actual 0x69 door. Use the door
        # itself so that arrival takes the normal step out of the doorway.
        x, y = (10, 6) if i == 6 else (9, 4)
        warp(rooms[n], x, y, map_id(LIFT), 0)
        lines.append(f"\tdynmultipush {script}_Name{i}, {i}")
        labels.append(f'{script}_Name{i}:\n\t.string "{n.split("_")[-1] if i else "1F"}$"')
    lines.extend(["\tdynmultistack 0, 0, FALSE, 7, 0, 0, DYN_MULTICHOICE_CB_NONE", "\tswitch VAR_RESULT"])
    lines.extend(f"\tcase {i}, {script}_Floor{i}" for i in range(7))
    lines.extend(["\treleaseall", "\tend"])
    for i, n in enumerate(FLOORS):
        slot = len(rooms[n]["warp_events"]) - 1
        lines.extend([f"{script}_Floor{i}:", f"\tsetdynamicwarp {map_id(n)}, {slot}", "\treleaseall", "\tend"])
    return "\n".join(lines + labels) + "\n"


def install(tree, dialogue):
    rooms = {n: read(tree / f"data/maps/{header(n)}/map.json") for n in (FLOORS[0], STORAGE)}
    layouts, commit = stage(tree, rooms)
    rest_beds(tree, layouts)

    def layout(n):
        return layouts[rooms[n]["layout"]]

    def link(a, xy, b, uv):
        i, j = (len(rooms[n]["warp_events"]) for n in (a, b))
        warp(rooms[a], *xy, map_id(b), j)
        warp(rooms[b], *uv, map_id(a), i)

    for i, (x, end) in enumerate(STAIRS):
        link(FLOORS[i], (x, 5), FLOORS[i+1], (end, 5))
    # Close the donor's 7F flight with the neighboring wall and flooring.
    edit_cells(tree, layout(FLOORS[5]), {(17, 5): 0x328A, (17, 6): 0x3281,
               (18, 4): 0x3E8B, (19, 4): 0x3E8B, (18, 5): 0x328A, (19, 5): 0x328A,
               (18, 6): 0x3281, (19, 6): 0x3281, (18, 7): 0x32C0, (19, 7): 0x32C0})
    # HnS uses solid flooring underneath two counter employees.
    edit_cells(tree, layout(FLOORS[1]), {(14, 11): 0x32DA})
    edit_cells(tree, layout(FLOORS[2]), {(15, 5): 0x32CE})
    edit_cells(tree, layout(STORAGE), {(19, 2): 0x32D3})
    link(STORAGE, (19, 2), FLOORS[-1], (20, 2))
    lift_script = elevator(rooms)
    for i, x, y, shop in ((1, 14, 11, "Supplies"), (2, 15, 5, "Battle"), (3, 24, 11, "Vitamins"),
                          (4, 14, 11, "Machines"), (4, 17, 11, "Stones"), (5, 20, 9, "Goods")):
        clerk = object_event(x, y, "MART_EMPLOYEE", "HorizonM163_" + shop)
        if y == 11:
            clerk["movement_type"] = "MOVEMENT_TYPE_FACE_UP"
        rooms[FLOORS[i]]["object_events"].append(clerk)
    for i, end in ((1, 15), (3, 16), (5, 16)):
        rooms[FLOORS[i]]["bg_events"].extend(sign(x, 5, VENDING) for x in range(12, end))
    for x, y, key, text in ((16, 11, "Dock", "The stairs in the northeast lead to the underground warehouse."),
                            (5, 9, "Freight", "Take the lift in the north wall for the sales floors.")):
        rooms[FLOORS[-1]]["object_events"].append(object_event(x, y, "BLACK_BELT",
            dialogue.message("HorizonM163_" + key, text, "NPC")))
    for n, room in rooms.items():
        directory = tree / "data/maps" / header(n)
        directory.mkdir(parents=True, exist_ok=True)
        write_json(directory / "map.json", room)
        if n in NEW:
            (directory / "scripts.inc").write_text(lift_script if n == LIFT else header(n) + "_MapScripts::\n\t.byte 0\n")
    append(tree / "data/event_scripts.s", "\t.ifdef HorizonM5Enabled\n" + "\n".join(
        f'\t.include "data/maps/{header(n)}/scripts.inc"' for n in NEW) + "\n\t.endif")
    # B1F was cloned from the ground floor. Remove the unused west
    # staircase and front entrance, including the two halves of the mat.
    basement = read(tree / "data/maps/Sinnoh_VEILSTONE_STORE_B1F/map.json")
    changes = {(4, 2): 0x320A, (4, 3): 0x3202}
    for x in (5, 6, 7):
        changes[x, 14] = 0x323C
        changes[x, 15] = 0x3E01
    edit_cells(tree, layouts[basement["layout"]], changes)
    return {room["name"]: room for room in rooms.values()}, commit
