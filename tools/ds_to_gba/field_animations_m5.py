"""M5-only field presentation. Validate the final converted rooms before emitting C tables."""

from collections import defaultdict
import json
import re
from struct import iter_unpack, pack, unpack_from

from .regional_services_m5 import replace

UR, UL, DR, DL = range(0xEB, 0xEF)
RADIO = "Johto_RadioTower_"
LIGHT = "Johto_OlivineLighthouse_"
HQ = "Johto_RocketHQ_B"
UNDER = "Johto_GoldenrodCity_Underground"
STORE = "Sinnoh_VEILSTONE_STORE_"
SHIP = "AbandonedShip_Corridors_"


def stairs():
    """Endpoints name the passable landing, with direction toward the visible flight."""
    from .department_stores_m5 import FLOORS, STAIRS, STORAGE, header
    for i, (x, end) in enumerate(STAIRS):
        yield (header(FLOORS[i]), x, 5, UR), (header(FLOORS[i+1]), end, 5, DL)
    yield (header(STORAGE), 19, 2, UR), (header(FLOORS[-1]), 20, 2, DL)
    for home in ("Kanto_PalletTown_HorizonHouse_{}F", "PalletTown_PlayersHouse_{}F_Frlg"):
        yield (home.format(1), 10, 2, UR), (home.format(2), 10, 2, DL)
    yield ("Johto_NewBarkTown_PlayersHouse_1F", 10, 2, UR), ("Johto_NewBarkTown_PlayersHouse_2F", 9, 2, DL)
    for floor, x, end in ((1, 22, 27), (2, 10, 9), (3, 19, 9), (3, 29, 27), (4, 19, 11), (4, 29, 24)):
        yield (RADIO + f"{floor}F", x, 5, UR), (RADIO + f"{floor+1}F", end, 5, DL)
    for floor, up, down in (
        (1, (5, 12, UR), (4, 10, DL)), (2, (6, 3, UL), (3, 3, DR)),
        (3, (10, 3, UR), (10, 5, DL)), (3, (16, 3, UL), (17, 3, DR)),
        (4, (3, 5, UR), (4, 4, DL)), (4, (9, 11, UR), (11, 8, DR)),
        (5, (13, 15, UR), (13, 14, DL)),
    ):
        yield (LIGHT + f"{floor}F", *up), (LIGHT + f"{floor+1}F", *down)
    # Descending further underground: the flight is west of 0x304, east of 0x2d3.
    yield (HQ + "1F", 21, 20, DL), (HQ + "2F", 3, 21, UR)
    for x, y, dx, dy in ((3, 4, 3, 2), (28, 6, 32, 2), (3, 11, 3, 8), (28, 20, 29, 18)):
        yield (HQ + "2F", x, y, DL), (HQ + "3F", dx, dy, UR)
    yield (UNDER + "Entrance", 4, 3, DR), (UNDER + "Tunnel", 3, 33, UL)
    yield (UNDER + "Entrance", 23, 3, DL), (UNDER + "Tunnel", 2, 3, UR)
    yield (UNDER + "Switches", 30, 11, DL), (UNDER + "Storage", 3, 11, UL)
    for floor in range(1, 5):
        up, down = ((4 if floor == 1 else 3, UL), (3, DL)) if floor % 2 else ((9, UR), (9, DR))
        yield (STORE + f"{floor}F", up[0], 2, up[1]), (STORE + f"{floor+1}F", down[0], 2, down[1])
    for x, end in ((5, 0), (16, 8)):
        yield (SHIP + "1F", x, 2, DR), (SHIP + "B1F", end, 2, UR)
    yield ("SSTidalCorridor", 16, 2, DR), ("SSTidalLowerDeck", 15, 2, UR)
    yield (RADIO + "5F", 29, 5, UR), (RADIO + "ObservationDeck", 22, 5, DL)


def install_stairs(tree):
    layouts = {l["id"]: l for l in json.loads((tree / "data/layouts/layouts.json").read_text())["layouts"]}
    cases = defaultdict(list)
    for pair in stairs():
        maps = [json.loads((tree / "data/maps" / end[0] / "map.json").read_text()) for end in pair]
        for i, (name, x, y, behavior) in enumerate(pair):
            src, dst = maps[i], maps[1-i]
            event, = (w for w in src["warp_events"] if (w["x"], w["y"]) == (x, y))
            landing = dst["warp_events"][int(event["dest_warp_id"])]
            layout = layouts[src["layout"]]
            cells = (tree / layout["blockdata_filepath"]).read_bytes()
            offset = y * layout["width"] + x
            def tile(index):
                return unpack_from("<H", cells, index * 2)[0]
            step = 1 if behavior in (UR, DR) else -1
            if (event["dest_map"] != dst["id"] or (landing["x"], landing["y"]) != pair[1-i][1:3]
                    or tile(offset) & 0xC00 or not tile(offset + step) & 0xC00):
                raise ValueError(f"Stair geometry changed: {pair}")
            if "PalletTown" in name:
                continue  # Both houses already have FRLG stair attributes.
            direction = ("UP_RIGHT", "UP_LEFT", "DOWN_RIGHT", "DOWN_LEFT")[behavior - UR]
            cases[src["id"]].append(f"    if (x == {x} && y == {y}) return MB_{direction}_STAIR_WARP;")
    lines = ["switch (map)", "{"]
    for room, tests in cases.items():
        lines.extend([f"case {room}:", *tests, "    break;"])
    (tree / "include/horizon_m5_stairs.inc").write_text("\n".join(lines + ["}", ""]))


def add_screen(tree, primary, secondary, off):
    """Clone the foreground into four unused 8x8 slots. Keep both banks' original art intact."""
    from PIL import Image
    frlg = primary == "hns_johto_building"
    limit, stride = (640, 4) if frlg else (512, 2)
    root = tree / "data/tilesets"
    p, s = root / "primary" / primary, root / "secondary" / secondary
    source = p if off < limit else s
    meta, attr = s / "metatiles.bin", s / "metatile_attributes.bin"
    on = limit + meta.stat().st_size // 16
    index = off % limit
    attribute = (source / attr.name).read_bytes()[index * stride:][:stride]
    if (on >= 1024 or len(attribute) != stride or attribute[0] != 0x83
            or attr.stat().st_size != (on - limit) * stride):
        raise ValueError(f"Invalid PC bank: {secondary}")
    refs = list(unpack_from("<8H", (source / meta.name).read_bytes(), index * 16))
    used = {v & 1023 for bank in (p, s) for v, in iter_unpack("<H", (bank / meta.name).read_bytes())}
    with Image.open(s / "tiles.png") as original:
        image = original.copy()
    with Image.open(source / "tiles.png") as original:
        src = original.copy()
    # Leave the last eight tiles reserved for field animation.
    free = []
    upper = min(1016, limit + (image.width // 8) * (image.height // 8))
    for t in range(limit, upper):
        x, y = 8 * ((t-limit) % 16), 8 * ((t-limit) // 16)
        if t not in used and not image.crop((x, y, x+8, y+8)).getbbox():
            free.append(t)
            if len(free) == 4:
                break
    if len(free) < 4:
        raise ValueError(f"No free PC tiles: {secondary}")
    for j in range(4):
        layer = j if off == 0x209 and j >= 2 else j + 4
        ref = refs[layer]
        t = (ref & 1023) % limit
        new = free[j]
        for y in range(8):
            for x in range(8):
                ix, iy = 8 * (j % 2) + x, 8 * (j // 2) + y
                v = src.getpixel((8 * (t % 16) + (7-x if ref & 1024 else x),
                                  8 * (t // 16) + (7-y if ref & 2048 else y)))
                if off == 0x75:
                    if 2 <= ix <= 12 and 5 <= iy <= 10:
                        v = 4 if ix in (3, 4) and iy in (6, 7) else 9
                elif 2 <= ix <= 13 and 3 <= iy <= 9:
                    v = 4 if ix in (3, 4) and iy in (4, 5) else (9 if frlg else 7)
                image.putpixel((8 * ((new-limit) % 16) + x, 8 * ((new-limit) // 16) + y), v)
        refs[layer] = (ref & 0xF000) | new
    image.save(s / "tiles.png", bits=8 if frlg else 4)
    meta.write_bytes(meta.read_bytes() + pack("<8H", *refs))
    attr.write_bytes(attr.read_bytes() + attribute)
    return on


def install_pcs(tree):
    rows = []
    for number in ("06", "15", "22"):
        bank = "johto_kanto" + number
        symbol = "gTileset_JohtoKanto" + number
        on = add_screen(tree, bank, bank, 0x200)
        rows.append(f"    {{ &{symbol}Primary, &{symbol}Secondary, 0x200, {on:#x} }},")
    for bank, symbol, off in (("hns_house_lab", "HnsHouse_Lab", 0x75),
                              ("hns_gate_standard", "HnsGate_Standard", 0x209)):
        on = add_screen(tree, "hns_johto_building", bank, off)
        rows.append(f"    {{ &gTileset_HnsJohto_Building, &gTileset_{symbol}, {off:#x}, {on:#x} }},")
    # The HnS building bank includes its own lit, MB_PC-tagged frame.
    bank = tree / "data/tilesets/primary/hns_johto_building"
    if (bank / "metatile_attributes.bin").read_bytes()[0x62*4:0x64*4:4] != b"\x83\x83":
        raise ValueError("HnS PC pair changed")
    rows.append("    { &gTileset_HnsJohto_Building, NULL, 0x62, 0x63 },")
    # Sinnoh's Morti building bank preserves Emerald's native 0x4/0x5 PC pair.
    sinnoh = tree / "data/tilesets/primary/morti_building"
    if (sinnoh / "metatile_attributes.bin").read_bytes()[0x4*2:0x6*2:2] != b"\x83\x83":
        raise ValueError("Sinnoh Morti PC pair changed")
    rows.append("    { &gTileset_SinnohMortiBuilding, NULL, 0x4, 0x5 },")
    (tree / "include/horizon_m5_pc.inc").write_text("\n".join(rows) + "\n")


ELEVATORS = {
    "Johto_GoldenrodCity_DepartmentStore_Elevator": 7,
    "CeladonCity_DepartmentStore_Elevator_Frlg": 5, "SilphCo_Elevator_Frlg": 11,
    "RocketHideout_Elevator_Frlg": 3, "Sinnoh_JUBILIFE_TV_ELEVATOR": 4,
    "Sinnoh_HEARTHOME_CITY_SOUTHEAST_HOUSE_ELEVATOR": 2,
    "Sinnoh_HEARTHOME_CITY_NORTHEAST_HOUSE_ELEVATOR": 2,
    "Sinnoh_VEILSTONE_STORE_ELEVATOR": 6, "Sinnoh_VISTA_LIGHTHOUSE_ELEVATOR": 2,
}


def install_elevators(tree):
    for name, count in ELEVATORS.items():
        path = tree / "data/maps" / name / "scripts.inc"
        src = path.read_text()
        floors = re.findall(r"^\tsetdynamicwarp (MAP_\w+),", src, re.M)
        if len(floors) != count or len(set(floors)) != count:
            raise ValueError(f"{name}: unexpected floor list {floors}")
        for i, floor in enumerate(floors):
            warp = f"\tsetdynamicwarp {floor},"
            arrived = f"{name}_Arrived{i}"
            src = src.replace(warp, f"\tsetvar VAR_0x8004, {floor}\n"
                              "\tspecialvar VAR_RESULT, HorizonM5_MoveElevator\n"
                              f"\tgoto_if_eq VAR_RESULT, FALSE, {arrived}\n\twaitstate\n{arrived}:\n" + warp)
        path.write_text(src)


def rumble(sound, steps):
    return f"\tplayse SE_{sound}\n\tsetvar VAR_0x8008, {steps}\n\tspecial HorizonM5_Rumble\n"


def install_travel(scripts):
    train = "\tspecial HorizonM5_TrainDeparture\n"
    replace(scripts / "horizon_kanto_campaign.inc", train,
            "\tclosemessage\n" + train + rumble("TRUCK_MOVE", 12), 2)
    cross = "\tspecial HorizonM3_Cross\n"
    replace(scripts / "horizon_m3.inc", cross, "\tcall HorizonM5_Sail\n" + cross)
    for script, outbound, inbound in (
        ("sinnoh", "IRON_ISLAND", "CANALAVE_CITY"),
        ("m94_sinnoh", "FULLMOON_ISLAND", "CANALAVE_CITY"),
        ("m94b", "FIGHT_AREA", "SNOWPOINT_CITY"),
    ):
        for port in (outbound, inbound):
            warp = f"warp MAP_SINNOH_{port},"
            replace(scripts / f"horizon_{script}.inc", warp, "closemessage\n\tcall HorizonM5_Sail\n\t" + warp)
    with (scripts / "horizon_m3.inc").open("a") as out:
        out.write("\n.ifdef HorizonM5Enabled\nHorizonM5_Sail::\n\tplayse SE_SHIP\n\tdelay 24\n\treturn\n.endif\n")


def install_puzzles(scripts):
    gyms = scripts / "horizon_sinnoh_gyms.inc"
    switch = "\tspecialvar VAR_RESULT, HorizonSinnoh_GymSwitch\n"
    draw = "\tspecial DrawWholeMapView\n"
    for i in range(2):
        start = f"\tsetvar VAR_0x8004, {30+i}\n" + switch
        replace(gyms, start, start + "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM5_PuzzleEnd\n"
                f"\tapplymovement {i+1}, HorizonM5_BagSlide\n\twaitmovement 0\n\tspecial HorizonSinnoh_GymLoad\n")
    for i in range(3):
        start = f"\tsetvar VAR_0x8004, {70+i}\n" + switch
        replace(gyms, start + draw, start + "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM5_PuzzleEnd\n"
                + draw + rumble("SWITCH", 6))
    water = "\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_WaterHint\n" + draw
    replace(gyms, water, water + rumble("M_SURF", 8), 3)
    with gyms.open("a") as out:
        out.write("\n.ifdef HorizonM5Enabled\nHorizonM5_PuzzleEnd::\n\trelease\n\tend\n"
                  "HorizonM5_BagSlide:\n\twalk_fast_up\n\twalk_fast_up\n\tstep_end\n.endif\n")
    campaign = scripts / "horizon_sinnoh_campaign.inc"
    push = "\tspecialvar VAR_RESULT, HorizonSinnoh_DistortionPush\n"
    replace(campaign, push, push + "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM5_PuzzleEnd\n"
            "\tcall HorizonM5_Push\n\tspecial HorizonSinnoh_CampaignLoad\n", 3)
    with campaign.open("a") as out:
        out.write("\n.ifdef HorizonM5Enabled\nHorizonM5_Push:\n")
        for direction, move in zip(("SOUTH", "NORTH", "WEST", "EAST"), ("down", "up", "left", "right")):
            out.write(f"\tcall_if_eq VAR_0x8005, DIR_{direction}, HorizonM5_Push_{move}\n")
        out.write("\twaitmovement 0\n\tgoto_if_eq VAR_0x8006, FALSE, HorizonM5_RollDone\n"
                  "\tremoveobject 1\n" + rumble("M_WATERFALL", 8) + "HorizonM5_RollDone:\n\treturn\n")
        for move in ("down", "up", "left", "right"):
            out.write(f"HorizonM5_Push_{move}:\n\tapplymovement 1, HorizonM5_Roll_{move}\n\treturn\n"
                      f"HorizonM5_Roll_{move}:\n\twalk_{move}\n\tstep_end\n")
        out.write(".endif\n")


def install(tree):
    install_stairs(tree)
    install_pcs(tree)
    install_elevators(tree)
    scripts = tree / "data/scripts"
    install_travel(scripts)
    install_puzzles(scripts)
    replace(scripts / "field_move_scripts.inc", "\tplayse SE_M_SURF\n\tremoveobject VAR_LAST_TALKED",
            "\tclosemessage\n" + rumble("M_WHIRLPOOL", 10) + "\twaitse\n\tremoveobject VAR_LAST_TALKED")
