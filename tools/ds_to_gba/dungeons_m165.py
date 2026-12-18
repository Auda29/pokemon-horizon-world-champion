"""Final M5 map headers and puzzle overlays. Never reorder released events."""

import json
import re
import struct

from .donor_items_m5 import M165_FLAGS
from .donor_placement_m5 import viewport
from .kanto_living_m5 import Dialogue
from .m3 import object_event
from .pilot import append, write_json
from .regional_services_m5 import replace

FLAGS = {k.removeprefix("JOHTO_"): v for k, v in M165_FLAGS.items()}
DARK = {"RockTunnel_1F_Frlg", "RockTunnel_B1F_Frlg", "Johto_DarkCave_SouthSide",
        "Johto_DarkCave_NorthSide", "Johto_WhirlIslands_1F", "Johto_WhirlIslands_B1F",
        "Sinnoh_WAYWARD_CAVE_1F"}
SNOW = {"Sinnoh_ROUTE_216", "Sinnoh_ROUTE_217", "Sinnoh_ACUITY_LAKEFRONT", "Sinnoh_SNOWPOINT_CITY",
        "Sinnoh_MT_CORONET_OUTSIDE_NORTH", "Sinnoh_MT_CORONET_OUTSIDE_SOUTH"}
WEATHER = {**dict.fromkeys(SNOW, "SNOW"), "Sinnoh_Route227": "VOLCANIC_ASH",
           "Sinnoh_StarkMountain": "VOLCANIC_ASH", "Sinnoh_Route228": "SANDSTORM",
           "Sinnoh_MT_CORONET_B1F": "FOG_HORIZONTAL",
           **{f"Sinnoh_ROUTE_209_LOST_TOWER_{i}F": "FOG_HORIZONTAL" for i in (3, 4, 5)}}
LEAGUE = {}
for prefix, names in (
    ("Johto_IndigoPlateau_", ("WillRoom", "KogaRoom", "BrunoRoom", "KarenRoom", "LanceRoom")),
    ("Sinnoh_POKEMON_LEAGUE_", ("AARON_ROOM", "BERTHA_ROOM", "FLINT_ROOM", "LUCIAN_ROOM", "CHAMPION_ROOM")),
):
    LEAGUE.update({prefix + key: scene for key, scene in
                   zip(names, ("SIDNEY", "PHOEBE", "GLACIA", "DRAKE", "FRONTIER"), strict=True)})

CAVES = re.compile(
    r"Johto_(?:IcePath_.*|VictoryRoad_[123]F|TohjoFalls|DragonsDen_(?:1F|Entrance))|"
    r"Sinnoh_(?:MT_CORONET_(?!OUTSIDE).*|IRON_ISLAND_[1B].*|WAYWARD_CAVE_.*|VICTORY_ROAD_.*|"
    r"OREBURGH_(?:MINE|GATE)_.*|RAVAGED_PATH|CELESTIC_TOWN_CAVE|SOLACEON_RUINS_.*|"
    r"(?:ACUITY|VALOR|VERITY)_CAVERN)")
LANDMARKS = ("Johto_SproutTower_", "Johto_BurnedTower_", "Johto_RadioTower_", "Johto_RocketHQ_",
             "Johto_OlivineLighthouse_", "Johto_MtSilverSummit", "Sinnoh_ROUTE_209_LOST_TOWER_",
             "Sinnoh_OLD_CHATEAU", "Sinnoh_DISTORTION_WORLD_", "Sinnoh_SPEAR_PILLAR",
             "Sinnoh_SNOWPOINT_TEMPLE", "RocketHideout_", "PokemonTower_", "PokemonMansion_",
             "SilphCo_", "PowerPlant_", "ViridianForest_", "MtMoon_", "RockTunnel_", "SeafoamIslands_",
             "VictoryRoad_", "DiglettsCave_", "CeruleanCave_")
HEARTHOME = ["Sinnoh_HEARTHOME_CITY_GYM_" + suffix for suffix in
             ("ENTRANCE_ROOM", "TRAINER_ROOM_1", "TRAINER_ROOM_2")]
CANALAVE = "Sinnoh_CANALAVE_CITY_GYM"
LIFTS = (((4, 17), (4, 13)), ((6, 14), (8, 14)), ((9, 11), (9, 6)), ((5, 3), (3, 3)))
BOULDERS = ((10, 10), (10, 16), (19, 6), (18, 14))
STOPS = ((13, 12), (12, 17), (18, 7), (19, 18))
ICE = ("Johto_IcePath_B1F", "Johto_IcePath_B2F")


def headers(name, room):
    if CAVES.fullmatch(name):
        room["map_type"] = "MAP_TYPE_UNDERGROUND"
    if name in ("Sinnoh_SENDOFF_SPRING", "Sinnoh_FLOAROMA_MEADOW", "Johto_MtSilverSummit"):
        room["map_type"] = "MAP_TYPE_ROUTE"
    if room["map_type"] == "MAP_TYPE_UNDERGROUND" or name.startswith(LANDMARKS):
        room["show_map_name"] = True
    if name in DARK:
        room["requires_flash"] = True
    weather = "FOG_HORIZONTAL" if name.startswith("Sinnoh_TurnbackCave_") else WEATHER.get(name)
    if weather:
        room["weather"] = "WEATHER_" + weather
    if name in LEAGUE:
        room["battle_scene"] = "MAP_BATTLE_SCENE_" + LEAGUE[name]
    elif (name.startswith("Johto_") and "_Gym" in name) or (name.startswith("Sinnoh_") and "_GYM" in name):
        room["battle_scene"] = "MAP_BATTLE_SCENE_GYM"


# 4bpp banks: backdrop stripes, platform edges/fill, sky ramp. The third
# bank is used by the sliding entry animation. Colors are native RGB555.
RIFT = (
    (0, 0, 0), (3, 3, 8), (6, 5, 14), (8, 24, 31),
    (10, 9, 22), (14, 11, 25), (22, 16, 31), (11, 10, 21),
    (13, 12, 24), (9, 7, 18), (6, 5, 13), (1, 1, 4),
    (2, 1, 6), (2, 2, 7), (3, 2, 8), (3, 3, 9),
)
FINAL = (
    (0, 0, 0), (6, 7, 13), (10, 10, 16), (31, 25, 10),
    (31, 29, 19), (25, 14, 6), (31, 31, 26), (31, 21, 7),
    (31, 23, 8), (16, 11, 12), (24, 14, 6), (31, 24, 10),
    (31, 18, 7), (25, 11, 9), (15, 8, 13), (4, 6, 12),
)


def rift_graphics(tree):
    from PIL import Image, ImageDraw

    root = tree / "graphics/battle_environment"
    dest = root / "horizon_rift"
    dest.mkdir(exist_ok=True)
    tiles = Image.open(root / "sky/tiles.png")
    grid = bytearray((root / "sky/map.bin").read_bytes())
    # Replace the empty strip above the platforms with a broken, backlit
    # horizon. Repeat the strip across both screen blocks for intro pans.
    strip = Image.new("P", (128, 32), 15)
    draw = ImageDraw.Draw(strip)
    ridge = [(0, 17), (19, 13), (15, 18), (46, 9), (51, 15), (73, 14),
             (66, 21), (99, 12), (111, 16), (122, 7), (118, 15), (128, 17)]
    for dy, ink in ((-6, 9), (-4, 4), (-2, 5), (0, 11)):
        draw.polygon([(x, y+dy) for x, y in ridge] + [(128, 32), (0, 32)], fill=ink)
    draw.line(ridge, fill=6)
    for crack in ([(46, 9), (35, 18), (41, 17), (20, 29)],
                  [(99, 12), (83, 23), (89, 22), (79, 30)]):
        draw.line(crack, fill=4, width=3)
        draw.line(crack, fill=3)
    for x, y in ((7, 4), (25, 3), (57, 6), (76, 2), (106, 4)):
        draw.point((x, y), fill=3)
    tiles.paste(strip, (0, 64))
    for block in (0, 2048):
        for y in range(4):
            for x in range(32):
                offset = block + 64*(y+2) + 2*x
                if struct.unpack_from("<H", grid, offset)[0] != 0x2060:
                    raise ValueError("Unexpected sky platform position")
                struct.pack_into("<H", grid, offset, 0x2080 + 16*y + x%16)
    tiles.save(dest / "tiles.png", bits=4)
    (dest / "map.bin").write_bytes(grid)


def palettes(tree):
    rift_graphics(tree)
    lines = [
        'static const u32 gBattleEnvironmentTiles_HorizonRift[] = INCGFX_U32("graphics/battle_environment/horizon_rift/tiles.png", ".4bpp.smol");',
        'static const u32 gBattleEnvironmentTilemap_HorizonRift[] = INCGFX_U32("graphics/battle_environment/horizon_rift/map.bin", ".smolTM");',
    ]
    rows = (tree / "graphics/battle_environment/rock/palette.pal").read_text().splitlines()[3:]
    if len(rows) != 48:
        raise ValueError("rock")
    snow = []
    for row in rows:
        r, g, b = map(int, row.split())
        luma = (3*r + 6*g + b) // 10
        snow.append(tuple((lo + (hi-lo)*luma//255) >> 3
                          for lo, hi in zip((28, 54, 108), (246, 255, 255))))
    for key, colors in (("Snow", snow), ("Rift", RIFT*3), ("Final", FINAL*3)):
        lines.append(f"static const u16 sHorizon{key}Palette[48] = {{")
        lines.extend("    RGB(%d, %d, %d)," % rgb for rgb in colors)
        lines.append("};")
    (tree / "include/horizon_m165_palettes.h").write_text("\n".join(lines) + "\n")


def trigger(room, x, y, label):
    room["coord_events"].append(dict(type="trigger", x=x, y=y, elevation=0, var="VAR_TEMP_F",
                                     var_value="0", script="HorizonM165_" + label))


def sign(room, x, y, label):
    room["bg_events"].append(dict(type="sign", x=x, y=y, elevation=0,
                                  player_facing_dir="BG_EVENT_PLAYER_FACING_ANY", script="HorizonM165_" + label))


def load_script(tree, name, label):
    path = tree / "data/maps" / name / "scripts.inc"
    replace(path, f"{name}_MapScripts::\n", f"{name}_MapScripts::\n"
            f"\t.ifdef HorizonM5Enabled\n\tmap_script MAP_SCRIPT_ON_LOAD, HorizonM165_{label}\n\t.endif\n")


def sinnoh_gyms(tree, rooms, grid, emit):
    # Clone the warp behavior, keeping unlit pads grey and the lit pad
    # cyan. Palette 12 is private to this secondary tileset.
    ts = tree / "data/tilesets/secondary/morti_hearthome_city_gym"
    mts, attrs = ts / "metatiles.bin", ts / "metatile_attributes.bin"
    art = mts.read_bytes()
    if len(art) != 43 * 16 or len(attrs.read_bytes()) != 43 * 2:
        raise ValueError("Hearthome pad index moved")
    pad = struct.unpack("<8H", art[-16:])
    if any((v >> 12) == 12 for v, in struct.iter_unpack("<H", art)):
        raise ValueError("Hearthome palette already in use")
    def tint(bank):
        return struct.pack("<8H", *((v & 4095) | bank << 12 for v in pad[:4]), *pad[4:])
    mts.write_bytes(art[:-16] + tint(12) + tint(7))
    attrs.write_bytes(attrs.read_bytes() + attrs.read_bytes()[-2:])
    pal = (ts / "palettes/08.pal").read_text().splitlines()
    for i, row in enumerate(pal[4:], 4):
        value = max(map(int, row.split()))
        pal[i] = f"{value//4} {value*3//4} {value}"
    (ts / "palettes/12.pal").write_text("\n".join(pal) + "\n")
    for name in HEARTHOME:
        grid(name, {(x, 2): 0x322B for x in (3, 5, 7)}, expected=0x322A)
    for name in HEARTHOME[1:]:
        grid(name, {(5, 7): 0x322B}, expected=0x322A)
    script = tree / "data/scripts/horizon_sinnoh_gyms.inc"
    replace(script, "above one door.", "on one pad.")
    replace(script, "\tspecialvar VAR_RESULT, HorizonSinnoh_GymSwitch\n\tmsgbox HorizonSinnoh_Lamp",
            "\tspecialvar VAR_RESULT, HorizonSinnoh_GymSwitch\n\tspecial DrawWholeMapView\n"
            "\tplayse SE_SWITCH\n\tmsgbox HorizonSinnoh_Lamp", 4)

    # Convert the old free-spinning arrows to controlled steel platforms.
    # A ride moves the avatar and camera together across the shaft. Walking
    # back onto the opposite pad always reverses the ride.
    room = rooms[CANALAVE]
    tiles = grid(CANALAVE, {})
    changes = {xy: 0x3202 for xy, v in tiles.items() if v in
               (0x3208, 0x3209, 0x320A, 0x320B, 0x320C, 0x3231, 0x3232, 0x3233)}
    for y, xs in ((15, (0, 1, 4, 14, 15, 16, 17, 18, 19)), (8, (6, 15, 16, 18, 19)), (5, (1, 2, 3))):
        for x in xs:
            changes[x, y] = 0x061C
    for i, (a, b) in enumerate(LIFTS):
        for side, ((x, y), (u, v)) in enumerate(((a, b), (b, a))):
            direction = "up" if v < y else "down" if v > y else "left" if u < x else "right"
            label = f"Lift{i}_{side}"
            trigger(room, x, y, label)
            changes[x, y] = 0x320C
            emit(f"HorizonM165_{label}::", "lockall", "playse SE_ELEVATOR",
                 f"applymovement OBJ_EVENT_ID_PLAYER, HorizonM165_{label}Ride", "waitmovement 0",
                 "playse SE_BANG", "delay 8", "releaseall", "end", f"HorizonM165_{label}Ride:",
                 "lock_facing_direction", *(["slide_" + direction] * (abs(x-u)+abs(y-v))),
                 "unlock_facing_direction", "step_end")
    grid(CANALAVE, changes)


def vermilion(tree, room, emit, text):
    cans = set()
    for event in room["bg_events"]:
        x, y = event["x"], event["y"]
        if x in range(1, 10, 2) and y in (10, 12, 14):
            index = 1 + x//2 + 5*((y-10)//2)
            cans.add(index)
            event["script"] = f"HorizonM165_Can{index}"
            emit(event["script"] + "::", f"setvar VAR_0x8004, {index}", "goto HorizonM165_Can")
    if len(cans) != 15:
        raise ValueError("Vermilion bin grid")
    emit("HorizonM165_Can::", "specialvar VAR_RESULT, HorizonM5_CheckCan",
         "goto_if_eq VAR_RESULT, 2, HorizonKanto_SurgeSwitch",
         "goto_if_eq VAR_RESULT, 4, HorizonKanto_SurgeSwitchDone",
         "goto_if_eq VAR_RESULT, 1, HorizonM165_First", "goto_if_eq VAR_RESULT, 3, HorizonM165_Reset",
         "msgbox HorizonM165_TrashText, MSGBOX_SIGN", "end",
         "HorizonM165_First::", "playse SE_SWITCH", "msgbox HorizonM165_FirstText, MSGBOX_SIGN", "end",
         "HorizonM165_Reset::", "playse SE_BANG", "msgbox HorizonM165_ResetText, MSGBOX_SIGN", "end")
    text("Trash", "Just trash. A wire runs under the floor.")
    text("First", "Click! One lock opened. The other switch is one bin away, up, down, left or right.")
    text("Reset", "Only trash! Both locks snapped shut. The switches have moved.")
    path = tree / "data/maps/VermilionCity_Gym_Frlg/scripts.inc"
    replace(path, "HorizonKanto_SurgeDoorsOnLoad:\n", "HorizonKanto_SurgeDoorsOnLoad:\n"
            "\t.ifdef HorizonM5Enabled\n\tsetvar VAR_0x8004, 0\n"
            "\tspecialvar VAR_RESULT, HorizonM5_CheckCan\n\t.endif\n")


def ice_path(tree, rooms, grid, emit):
    upper, lower = ICE
    rocks = rooms[upper]["object_events"]
    if len(rocks) != 3:
        raise ValueError("Ice Path local IDs moved")
    for i, (x, y) in enumerate(BOULDERS):
        obj = object_event(x, y, "PUSHABLE_BOULDER", "EventScript_StrengthBoulder")
        obj["flag"] = str(FLAGS[f"Boulder{i}"])
        rocks.append(obj)
    # The donor reachability audit uses the fully solved layout. Restore the
    # ice beneath the four stoppers, then rebuild both floors from receipts.
    grid(lower, dict.fromkeys(STOPS, 0x334B), expected=0x073F)
    holes = [(e["x"], e["y"]) for e in rooms[upper]["warp_events"][4:]]
    if len(holes) != 4 or viewport(rocks) > 16:
        raise ValueError("Ice Path puzzle geometry")
    for floor, (name, points, tile) in enumerate(((upper, holes, "0x281, FALSE"), (lower, STOPS, "0x33F, TRUE"))):
        load_script(tree, name, f"Ice{floor}")
        emit(f"HorizonM165_Ice{floor}::")
        for i, (x, y) in enumerate(points):
            label = f"HorizonM165_Ice{floor}Next{i}"
            emit(f"goto_if_unset {FLAGS[f'Drop{i}']}, {label}", f"setmetatile {x}, {y}, {tile}", label + ":")
        emit("end")


def johto(tree, rooms, emit, text):
    # The Radio Tower opens after the seventh badge. Its staff give out the
    # basement key there. A completed takeover also authorizes older saves.
    key, shutter = FLAGS["BasementKey"], FLAGS["Shutter"]
    tower = "Johto_RadioTower_1F"
    room = rooms[tower]
    entry = room["warp_events"][0]
    trigger(room, entry["x"], entry["y"]-1, "Key")
    sign(room, entry["x"]-1, entry["y"], "Key")
    emit("HorizonM165_Key::", f"goto_if_set {key}, HorizonM165_Stop", "lockall", f"setflag {key}",
         "msgbox HorizonM165_KeyText, MSGBOX_DEFAULT", "releaseall", "end",
         "HorizonM165_Locked::", "msgbox HorizonM165_LockedText, MSGBOX_SIGN", "end")
    text("Key", "A spare Basement Key hangs here. You take it. A note reads: Press the three switches from right to left.")
    text("Locked", "The shutter needs a Basement Key. Look beside the Radio Tower entrance.")
    name = "Johto_GoldenrodCity_UndergroundSwitches"
    load_script(tree, name, "Shutters")
    emit("HorizonM165_Shutters::", f"goto_if_set {shutter}, HorizonM165_Stop",
         "setmetatile 30, 12, 0x2D9, TRUE", "setmetatile 31, 12, 0x2D9, TRUE", "end")
    for i, x in enumerate((22, 13, 5)):
        sign(rooms[name], x, 1, f"Shutter{i}")
        emit(f"HorizonM165_Shutter{i}::", f"goto_if_set {shutter}, HorizonM165_Open",
             f"goto_if_ne VAR_TEMP_C, {i}, HorizonM165_Wrong", "playse SE_SWITCH", f"setvar VAR_TEMP_C, {i+1}")
        if i < 2:
            emit("msgbox HorizonM165_ClickText, MSGBOX_SIGN", "end")
    emit(f"setflag {shutter}", "setmetatile 30, 12, 0x2DA, FALSE", "setmetatile 31, 12, 0x281, FALSE",
         "special DrawWholeMapView", "playse SE_SLIDING_DOOR", "HorizonM165_Open::",
         "msgbox HorizonM165_OpenText, MSGBOX_SIGN", "end", "HorizonM165_Wrong::", "setvar VAR_TEMP_C, 0",
         "msgbox HorizonM165_WrongText, MSGBOX_SIGN", "end")
    text("Click", "Click! Another light came on.")
    text("Open", "All three lights are on. The way to the warehouse is open.")
    text("Wrong", "All the lights went out. Start at the right and work left.")
    # Each camera can send the player back to the entrance once. A permanent
    # trip bit prevents a return loop, even if the player misses the console.
    hq = rooms["Johto_RocketHQ_B1F"]
    cameras = FLAGS["Cameras"]
    for event in hq["bg_events"]:
        if event["script"] == "HorizonM102_RocketSwitch":
            event["script"] = "HorizonM165_Disarm"
    for i, (x, y) in enumerate(((45, 7), (45, 2), (24, 2), (27, 20), (45, 20))):
        for dy in (1, 2):
            trigger(hq, x, y+dy, f"Alarm{i}")
        emit(f"HorizonM165_Alarm{i}::", f"goto_if_set {cameras}, HorizonM165_Stop",
             f"goto_if_set {FLAGS[f'Alarm{i}']}, HorizonM165_Stop",
             "johto_if_flag HORIZON_M4_FLAG_SIGNAL, HorizonM165_Stop",
             f"setflag {FLAGS[f'Alarm{i}']}", "lockall", "playse SE_PIN", "msgbox HorizonM165_AlarmText, MSGBOX_DEFAULT",
             "closemessage", "warp MAP_JOHTO_ROCKET_HQ_B1F, 48, 3", "waitstate", "releaseall", "end")
    emit("HorizonM165_Disarm::", f"setflag {cameras}", "playse SE_SWITCH",
         "msgbox HorizonM165_OffText, MSGBOX_SIGN", "end")
    text("Alarm", "The Persian spotted you! A Rocket guard escorts you back. The camera must recharge. Find the cutoff switch inside.")
    text("Off", "You cut power to the cameras. The eyes of the Persian statues go dark.")

    # Keep Mahogany's existing sliding course. The other two gyms had
    # permanent shortcuts across the switch gaps. Both banks can reopen them.
    for name in ("Johto_AzaleaTown_Gym", "Johto_AzaleaTown_GymArena", "Johto_BlackthornCity_Gym"):
        web = "Azalea" in name
        label = name.removeprefix("Johto_")
        load_script(tree, name, label)
        emit(f"HorizonM165_{label}::")
        switches = []
        for i, y in enumerate((38, 22) if web else (47, 11)):
            flag = FLAGS[f"Bridge{i if web else i+2}"]
            x = 11 if web else 19
            switch = f"{label}_{i}"
            closed = "0x2F8" if web else "0x38A"
            opened = "0x305" if web else "0x329"
            cols = [x] if web else [x, x+1]
            for col in cols:
                sign(rooms[name], col, y, switch)
            emit(f"goto_if_set {flag}, HorizonM165_{switch}Next",
                 *(f"setmetatile {c}, {y}, {closed}, TRUE" for c in cols), f"HorizonM165_{switch}Next:")
            switches.extend([f"HorizonM165_{switch}::", f"goto_if_set {flag}, HorizonM165_{switch}Locked",
                             "playse SE_SWITCH", f"setflag {flag}",
                             *(f"setmetatile {c}, {y}, {opened}, FALSE" for c in cols),
                             "special DrawWholeMapView", f"HorizonM165_{switch}Locked:",
                             "msgbox HorizonM165_BridgeText, MSGBOX_SIGN", "end"])
        emit("end", *switches)
    text("Bridge", "The switch locks the bridge in place.")
    for leader in ("Bugsy", "Clair"):
        path = tree / "data/scripts/horizon_m102.inc"
        replace(path, f"Leader {leader}$", f"Leader {leader}\\pFace the gap and press A to\\nlock the bridge in place.$")


def install(tree, budget):
    root = tree / "data/maps"
    rooms = {f.parent.name: json.loads(f.read_text()) for f in root.glob("*/map.json")
             if f.parent.name.startswith(("Johto_", "Sinnoh_")) or f.parent.name.endswith("_Frlg")}
    layouts = {l["id"]: l for l in json.loads((tree / "data/layouts/layouts.json").read_text())["layouts"]}

    def grid(name, changes, expected=None):
        layout = layouts[rooms[name]["layout"]]
        path = tree / layout["blockdata_filepath"]
        raw = bytearray(path.read_bytes())
        w = layout["width"]
        tiles = {(i % w, i // w): v for i, (v,) in enumerate(struct.iter_unpack("<H", raw))}
        for (x, y), word in changes.items():
            if expected is not None and tiles[x, y] != expected:
                raise ValueError((name, x, y, tiles[x, y]))
            struct.pack_into("<H", raw, 2*(y*w+x), word)
        if changes:
            path.write_bytes(raw)
        return tiles

    dialogue = Dialogue(tree)
    code = []
    def emit(*lines):
        code.extend(line if line.endswith(":") else "\t" + line for line in lines)

    def text(key, line):
        dialogue.text("HorizonM165_" + key + "Text", line)

    palettes(tree)
    for name, room in rooms.items():
        headers(name, room)
    emit("HorizonM165_Stop::", "end", "HorizonM165_BikeGate::", "msgbox HorizonM165_BikeText, MSGBOX_SIGN", "end")
    text("Bike", "GUARD: Cycling Road is for bikes only. Bring a Mach Bike or an Acro Bike and I'll wave you through.")
    sinnoh_gyms(tree, rooms, grid, emit)
    vermilion(tree, rooms["VermilionCity_Gym_Frlg"], emit, text)
    ice_path(tree, rooms, grid, emit)
    johto(tree, rooms, emit, text)
    for name, room in rooms.items():
        path = root / name / "map.json"
        if room != json.loads(path.read_text()):
            write_json(path, room)
    (tree / "include/horizon_m165_flags.h").write_text(
        f"#define HZ_BASEMENT_KEY {FLAGS['BasementKey']}\n#define HZ_ICE_DROP {FLAGS['Drop0']}\n")
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n\tdef_special HorizonM5_CheckCan\n.endif")
    append(tree / "data/scripts/horizon_world_championship.inc",
           ".ifdef HorizonM5Enabled\n" + "\n".join(code + dialogue.scripts) + "\n.endif")
    return dict(max_px=dialogue.max_width, flags=M165_FLAGS, palettes=budget(tree, {ICE[0]: rooms[ICE[0]]}))
