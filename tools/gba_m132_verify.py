#!/usr/bin/env python3
"""M13.2 linked inventory and frame-by-frame libmGBA field interactions.

Only starting positions, prerequisites and party checkpoints are staged.
All movement, floor choices and interactions use the release controller.
"""
import argparse
from pathlib import Path
import struct

from ds_to_gba.field_animations_m5 import DR, UR, stairs
from ds_to_gba.sinnoh_reach_m5 import grid_tile
from gba_m3_verify import A, B, DOWN, JOHTO, KANTO, LEFT, RIGHT, SINNOH, UP
from gba_m4_kanto_verify import DIRECTIONS, symbols
from gba_m4_sinnoh_campaign_verify import train
from gba_m5_verify import FOLLOWER, live_object, require, verify_gold_master_warp_collision
from gba_m8_verify import no_fade
from gba_m9_verify import linked_header_names, load_bundle, read, travel
from gba_m56_playtest import (_discover_port, _elf_symbols, _set_hzsv_badges, _set_hzsv_field_actions,
                             _set_hzsv_story_flag)
from gba_m85_verify import palette_count
from gba_m86_verify import cartridge
from gba_m121_verify import Game


def passed(*args):
    print("PASS", *args, flush=True)


def inventory(maps, rom, receipt, ids):
    doors, = verify_gold_master_warp_collision(rom, maps.elf, maps.groups, receipt["conversion"]["m5_world"])
    require((doors["maps"], doors["warp_records"]) == (1338, 3827), "Map topology")
    measured = receipt["measured"]
    require(measured["save_block1_bytes"] == 14144 and measured["save_block1_headroom_after_hzsv_bytes"] == 1728,
            "SaveBlock1 ABI")
    world = receipt["conversion"]["m5_world"]
    width = max(v.get("max_line_px", 0) for v in world.values() if isinstance(v, dict))
    require(0 < width <= 208, "Dialogue exceeds 208 pixels")
    passed("1338 maps, 3827 warps, SaveBlock1 and dialogue widths")
    for room, count in (("MAP_JOHTO_ROUTE41", 4), ("MAP_JOHTO_DRAGONS_DEN_1F", 2)):
        objects = maps.rows(room)[0]
        pools = [row for row in objects if row[-2] == ids["EventScript_Whirlpool"]]
        palettes = palette_count(maps.rom, ids, objects)
        require(palettes <= 14 and len(pools) == count and
                all(o[1] == ids["OBJ_EVENT_GFX_HORIZON_M93_WHIRLPOOL"] and o[5] == 0 for o in pools),
                room+" Whirlpool animation or palette budget")
        passed(room, count, "Whirlpools,", palettes, "OBJ palettes")
    for actor, species in (("HorizonM4_Sudowoodo", "SUDOWOODO"), ("HorizonM4_Rage", "GYARADOS"),
                           ("HorizonKanto_Snorlax", "SNORLAX"),
                           *((f"HorizonM4_Electrode{i}", "ELECTRODE") for i in range(1, 7))):
        mon = ids["SPECIES_"+species]
        # CRY_MODE_ENCOUNTER, wait, then the first instruction of horizon_prepare_story.
        sequence = struct.pack("<BHHBBHH", ids["SCR_OP_PLAYMONCRY"], mon, 2, ids["SCR_OP_WAITMONCRY"],
                               ids["SCR_OP_SETVAR"], 0x8004, mon)
        start = ids[actor] - 0x08000000
        require(sequence in maps.rom[start:start+160], actor+" field cry")
    passed("nine linked story cries and waits")
    names = {name: packed for packed, name in linked_header_names(maps).items()}
    aliases = {v: k for k, v in maps.ids.items() if k.startswith("MAP_")}
    return {name: aliases[packed] for name, packed in names.items() if packed in aliases}


def step(g, key, point):
    before = g.tile()
    for _ in range(32):
        g.gba.step(keys=key)
        if g.tile() != before:
            break
    g.gba.step(30)
    require(g.tile() == point and g.field_control() and g.field_state()["settled"],
            f"Step {before} -> {point} failed: {g.field_state()}")


def flights(g):
    _set_hzsv_story_flag(g, JOHTO, 206)
    for pair in stairs():
        for i, (name, x, y, direction) in enumerate(pair):
            src = g.names[name]
            other, a, b, arrival = pair[1-i]
            dest = g.names[other]
            warp, = [w for w in g.maps.rows(src)[1] if w[:2] == (x, y)]
            require(warp[5]*256 + warp[4] == g.maps.ids[dest]
                    and g.maps.rows(dest)[1][warp[3]][:2] == (a, b), f"Incorrect linked stair {src} {warp}")
            if not i:
                # Skip Scott's one-time introduction on the S.S. Tidal.
                variables = ((0x40D4, 1),) if name == "SSTidalCorridor" else ()
                g.place(src, x, y + 1, UP, variables=variables)
                if name.startswith(("AbandonedShip", "SSTidal")):
                    # Trainer flags are regional. Stage these after entering Hoenn.
                    g.run_fixture(b"".join(struct.pack("<BH", g.symbols["SCR_OP_SETTRAINERFLAG"], tid)
                                          for tid in (66, 494, 495, 496)))
                step(g, UP, (x, y))
            require(g.map_is(src) and g.tile() == (x, y), f"Missed landing {src}")
            if name == "Johto_RadioTower_5F":
                require([g.map_entry((cx, 5)) for cx in (29, 30, 31)] == [0x33B3, 0x758, 0x759],
                        "Radio Tower 5F missing east flight")
            key = RIGHT if direction in (UR, DR) else LEFT
            g.wait(lambda: g.task("Task_StairWarp") is not None, f"{src} {(x,y)} stair animation", 80, key)
            g.wait(lambda: g.task("Task_ExitStairs") is not None, f"{dest} stair exit", 600)
            g.arrived(dest)
            facing = LEFT if arrival in (UR, DR) else RIGHT
            require(g.tile() == (a, b) and g.field_state()["facing"] == DIRECTIONS[facing],
                    f"Wrong stair arrival {dest}: {g.field_state()}")
            step(g, DOWN, (a, b+1))
            require(g.map_is(dest), f"{dest}: stepped back through stairs")
            g.visible_actor(FOLLOWER, (a, b))
            if not i:
                step(g, UP, (a, b))
        passed("reciprocal stairs", *pair)


def playing(g, number):
    song = g.read("gSongTable", offset=number*8)
    return any(g.read(player) == song and g.read(player, offset=4) & 0xFFFF
               for player in ("gMPlayInfo_SE1", "gMPlayInfo_SE2", "gMPlayInfo_SE3"))


def pcs(g):
    sizes = {address: size for name, address, size, _ in _elf_symbols(g.maps.elf)
             if name.startswith(("gMetatiles_", "gMetatileAttributes_"))}
    counts = [0, 0, 0]
    for name, room in sorted(g.names.items()):
        johto = name.startswith("Johto_")
        sinnoh = name.startswith("Sinnoh_")
        if not (johto or sinnoh or name.endswith("_Frlg") or name.startswith("Kanto_")):
            continue
        grid = g.maps.grid(g.maps.ids[room])
        for i, cell in enumerate(grid[2]):
            point = (i % grid[0], i // grid[0])
            if grid_tile(grid, point)[1] != 0x83:
                continue
            if sinnoh and (cell & 1023) != 0x4:
                continue
            counts[1 if johto else (2 if sinnoh else 0)] += 1
            g.place(room, point[0], point[1]+1, UP)
            original = g.map_entry(point)
            require(original == cell, room + " unexpected PC on load")
            layout = g.read("gMapHeader")
            banks = []
            for slot in (16, 20):
                ts = g.gba.read32(g.gba.core, layout + slot)
                banks.append(read(g.maps.rom, "<II", ts+12))
            stride = 4 if grid[5] == 640 else 2
            changes = []
            screen = (112, 55, 128, 68)
            before = g.shot().crop(screen).tobytes()
            menu = storage = None
            sounds = set()
            for frame in range(1200):
                value = g.map_entry(point)
                mt = value & 1023
                secondary = mt >= grid[5]
                index = mt - grid[5] if secondary else mt
                art, attrs = banks[secondary]
                require(index < min(sizes[art]//16, sizes[attrs]//stride)
                        and read(g.maps.rom, "<B", attrs+stride*index)[0] == 0x83
                        and value & ~1023 == original & ~1023, f"{room} invalid PC {value:#x} frame {frame}")
                if not changes or changes[-1] != value:
                    changes.append(value)
                    changed = frame
                # Sample the first flash before a menu can obscure the PC.
                if len(changes) in (2, 3) and frame == changed + 3:
                    lit = g.shot().crop(screen).tobytes() != before
                    require(lit == (len(changes) == 2), room+" screen did not flicker")
                for effect in (3, 4):
                    if effect not in sounds and playing(g, effect):
                        sounds.add(effect)
                if menu is None and g.task("Task_HandleMultichoiceInput") is not None:
                    menu = frame
                if storage is None and g.task("Task_PCMainMenu") is not None:
                    storage = frame
                if storage is not None and g.field_control():
                    break
                g.gba.step(keys=(A if storage is None else B) if frame % 12 < 2 else 0)
            require(menu and storage and menu < storage and sounds == {3, 4} and g.field_control()
                    and len(changes) == 7 and changes == [original, changes[1]]*3+[original],
                    f"{room}: no PC boot/shutdown {changes}")
            passed("PC", room, point, hex(original), hex(changes[1]), frame, "frames")
    require(counts == [24, 17, 38], f"Unexpected linked PC census {counts}")


def lifts(g, *, stores_only=False):
    for flag in ("LIFT_KEY", "HIDEOUT", "POSTER"):
        _set_hzsv_story_flag(g, KANTO, g.receipt["conversion"]["m4_kanto"]["campaign"]["flags"][flag])
    # The Silph list uses a field-special task outside the Task_* naming convention.
    g.symbols["ScrollableMultichoice_ProcessInput"] &= ~1
    for shaft, destinations, exit_row in (
        ("CELADON_CITY_DEPARTMENT_STORE", ("5F", "4F", "3F", "2F", "1F"), 0),
        ("SILPH_CO", tuple(f"{i}F" for i in range(11, 0, -1)), 1),
        ("ROCKET_HIDEOUT", ("B1F", "B2F", "B4F"), 1),
        ("SINNOH_JUBILIFE_TV", ("1F", "2F", "3F", "4F"), 1),
        ("SINNOH_VEILSTONE_STORE", ("B1F", "1F", "2F", "3F", "4F", "5F"), 3),
        ("SINNOH_HEARTHOME_CITY_SOUTHEAST_HOUSE", ("1F", "2F"), 1),
        ("SINNOH_HEARTHOME_CITY_NORTHEAST_HOUSE", ("1F", "2F"), 1),
        ("SINNOH_VISTA_LIGHTHOUSE", ("", "MAP_SINNOH_SUNYSHORE_CITY"), 0),
    ):
        if stores_only and shaft not in ("CELADON_CITY_DEPARTMENT_STORE", "SINNOH_VEILSTONE_STORE"):
            continue
        room = "MAP_" + shaft + "_ELEVATOR"
        g.place(room, 0, 3, UP)
        rows = [i for i in range(len(destinations)) if i != exit_row] + [exit_row, exit_row]
        for index, row in enumerate(rows):
            dest = destinations[row]
            floor = dest if dest.startswith("MAP_") else ("MAP_" + shaft + "_" + dest).rstrip("_")
            g.gba.press(A)
            if shaft == "SILPH_CO":
                g.wait(lambda: g.task("ScrollableMultichoice_ProcessInput") is not None, shaft, 180)
                g.gba.step(20)
                for _ in range(row):
                    g.gba.press(DOWN)
                g.gba.press(A)
            else:
                g.menu(row, shaft)
            if index < len(destinations):
                g.wait(lambda: g.task("Task_MoveElevator") is not None, shaft + " shake", 180)
                g.wait(lambda: playing(g, 89), floor+" motor", 12)
                require(g.task("Task_MoveElevatorWindowLights") is None, shaft+" window lights")
                g.wait(lambda: playing(g, 73), shaft+" bell", 150)
            else:
                for _ in range(60):
                    require(g.task("Task_MoveElevator") is None, shaft+" moved on same floor")
                    g.gba.step()
            g.wait(g.field_control, shaft+" ready", 300)
            group, number, x, y = struct.unpack("<BBxxhh", g.gba.read(g.read("gSaveBlock1Ptr")+0x14, 8))
            require(group*256 + number == g.maps.ids[floor], f"{shaft} did not select {floor}")
            g.gba.step(12)
        travel(g, g.maps, goal=(2, 5), destination=floor)
        g.arrived(floor)
        # Native door exits take a scripted step south.
        require(g.tile() in ((x, y), (x, y+1)), f"{shaft} exit {g.tile()}")
        passed("lift", shaft, len(destinations), "floors, same-floor selection and exit")


def whirlpool(g):
    from ds_to_gba.johto_m93_legendaries import WHIRLPOOLS
    room = "MAP_JOHTO_ROUTE41"
    pool = WHIRLPOOLS[0]
    train(g)
    g.repel_warp(room, 37, 13)
    from gba_m84_verify import clear_ordinary
    clear_ordinary(g, opponents=range(3096, 3110))
    travel(g, g.maps, adjacent=pool, surf=True)
    lid, = [o[0] for o in g.maps.rows(room)[0] if o[2:4] == pool]
    obj = g.visible_actor(lid, pool)
    sprite = g.symbols["gSprites"] + obj[35]*68
    tiles = 0x6010000 + 32 * (g.gba.read16(g.gba.core, sprite + 4) & 1023)
    images = set()
    for _ in range(56):
        images.add(g.gba.read(tiles, 128))
        g.gba.step()
    require(len(images) == 8, f"Whirlpool rendered {len(images)} frames")
    g.gba.press(A)
    g.yes("Whirlpool", advance=True)
    g.wait(lambda: playing(g, 165) and g.task("Task_HorizonRumble") is not None, "Whirlpool splash", 120)
    require(g.object_tile(lid) == pool, "Whirlpool vanished before the splash")
    g.settle("clear Whirlpool")
    require(g.object_tile(lid) is None, "Whirlpool remained")
    passed("Whirlpool spin and splash")


def travel_effects(g):
    campaign = g.receipt["conversion"]["m4_kanto"]["campaign"]
    for region in range(4):
        for bit in (224, 225, 227, 228):
            _set_hzsv_story_flag(g, region, bit)
        _discover_port(g, region)
    for bit in (248, campaign["flags"]["POWER"], campaign["flags"]["TRAIN_PASS"]):
        _set_hzsv_story_flag(g, KANTO, bit)
    g.campaign_actor(campaign["actors"]["TrainFromSaffron"])
    g.gba.press(A)
    g.yes("Train", advance=True)
    g.wait(lambda: playing(g, 49) and g.task("Task_HorizonRumble") is not None, "train rumble", 240)
    g.arrived("MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION")
    passed("Magnet Train")
    g.at(g.piers[JOHTO])
    g.choose(0, "pier")
    g.wait(lambda: playing(g, 19), "departure horn", 1200, A)
    require(g.map_is(g.piers[JOHTO][0]), "late horn")
    g.arrived(g.piers[KANTO][0])
    passed("regional ferry")


def move(g, lid, dx, dy, *, drop=False):
    x, y = g.object_tile(lid)
    sprite = g.symbols["gSprites"] + live_object(g, lid)[35] * 68
    points = set()
    roll = splash = False
    for frame in range(180):
        points.add(struct.unpack("<hh", g.gba.read(sprite+32, 4)))
        g.gba.step(keys=A if frame < 2 else 0)
        roll |= bool(playing(g, 131))
        splash |= bool(playing(g, 216) and g.task("Task_HorizonRumble") is not None)
        if frame > 5 and g.field_control():
            break
    end = None if drop else (x+dx, y+dy)
    require(roll and splash == drop and g.field_control() and g.object_tile(lid) == end and len(points) >= 5,
            f"Slide {x,y} -> {end}: {g.object_tile(lid)}, {len(points)} positions")


def puzzles(g):
    for i, x in enumerate((8, 11)):
        g.place("MAP_SINNOH_VEILSTONE_CITY_GYM", x, 17, UP)
        move(g, i+1, 0, -2)
        passed("punching bag", i+1)
    for i, x in enumerate((8, 12, 16)):
        g.place(f"MAP_SINNOH_DISTORTION_WORLD_B{i+3}F", x, 15, UP)
        move(g, 1, 0, -1)
        if i == 1:
            for y in (14, 13, 12):
                step(g, UP, (x, y))
                move(g, 1, 0, -1, drop=y == 12)
            require(g.flag(SINNOH, 193), "B4F pit progress")
        passed("Distortion boulder", i+3)
    for room, x, y, se in (("PASTORIA_CITY_GYM", 3, 17, 163), ("SUNYSHORE_CITY_GYM_ROOM_1", 5, 17, 35)):
        g.place("MAP_SINNOH_"+room, x, y, UP)
        g.gba.press(A)
        g.wait(lambda: playing(g, se) and g.task("Task_HorizonRumble") is not None, room+" switch", 120)
        g.settle(room)
        passed(room+" switch")


def heal(g):
    g.place("MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB", 2, 3, UP)
    g.write(g.symbols["gParties"]+86, b"\1\0")
    g.gba.press(A)
    g.wait(lambda: g.task("Task_Fanfare") is not None and not no_fade(g), "healing flash", 300)
    g.settle("Elm heal", 1800)
    hp, maximum = struct.unpack_from("<HH", g.party(), 86)
    require(hp == maximum > 1, "Elm heal HP")
    passed("Elm healing machine")


def cries(g):
    _set_hzsv_story_flag(g, JOHTO, 208)
    g.campaign_actor({"map": "MAP_JOHTO_ROCKET_HQ_B2F", "x": 20, "y": 9})
    g.gba.press(A)
    g.wait(lambda: g.task("Task_DuckBGMForPokemonCry") is not None and g.read("gMPlay_PokemonCry"),
           "Electrode field cry", 300)
    g.wait(lambda: g.callback("CB2_InitBattle"), "Electrode battle", 2000)
    require(g.task("Task_DuckBGMForPokemonCry") is None, "field cry overlapped battle")
    passed("Electrode cry before battle")


CASES = (flights, pcs, lifts, whirlpool, travel_effects, puzzles, heal, cries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("/tmp/m132-captures"))
    parser.add_argument("--case", choices=[case.__name__ for case in CASES])
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    rom, receipt, ids, maps = load_bundle(args.bundle)
    names = inventory(maps, rom, receipt, ids)
    ids = symbols(rom) | ids
    for case in CASES:
        if args.case and args.case != case.__name__:
            continue
        with cartridge(rom, ids, args.out, case.__name__, Game) as (g, shot, _):
            g.names, g.maps, g.receipt, g.shot = names, maps, receipt, shot
            g.begin(KANTO)
            _set_hzsv_badges(g, [255]*4)
            _set_hzsv_field_actions(g, (1 << 11)-1)
            case(g)


if __name__ == "__main__":
    main()
