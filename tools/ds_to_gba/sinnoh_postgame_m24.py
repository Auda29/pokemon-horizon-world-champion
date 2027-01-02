"""Scripted Battle Zone encounters on existing maps, with no trainer defeat slots."""

from pathlib import Path
import re
import shutil
import struct

from .donor_parity_m5 import archive
from .donor_placement_m5 import viewport
from .hgss_postgame_m23 import append_party, append_scene
from .johto_m93_legendaries import add_transition
from .m3 import object_event
from .pilot import write_json
from .regional_services_m5 import replace
from .sinnoh_m94b_battlezone import FIGHT, SURVIVAL, CLUB, CHAMBER, HEATRAN, header
from .sinnoh_polish_m5 import read

PREFIX = "HorizonM24_"
BARRY = (
    ("Staraptor", "Brave Bird", "Close Combat", "Quick Attack", "U-turn"),
    ("Floatzel", "Waterfall", "Ice Fang", "Crunch", "Aqua Jet"),
    ("Rapidash", "Flare Blitz", "Megahorn", "Bounce", "Protect"),
    ("Heracross", "Megahorn", "Close Combat", "Stone Edge", "Night Slash"),
    ("Snorlax", "Body Slam", "Crunch", "Rest", "Sleep Talk"),
    ("Empoleon", "Hydro Pump", "Flash Cannon", "Ice Beam", "Grass Knot"),
)
BUCK = (
    ("Claydol", "Earth Power", "Psychic", "Reflect", "Light Screen"),
    ("Shuckle", "Rock Slide", "Toxic", "Protect", "Rest"),
    ("Umbreon", "Payback", "Confuse Ray", "Toxic", "Moonlight"),
    ("Torkoal", "Heat Wave", "Body Slam", "Yawn", "Protect"),
    ("Dusknoir", "Shadow Punch", "Ice Punch", "Will-O-Wisp", "Pain Split"),
)
TEAMS = {
    "TRAINER_FLINT_FIGHT_AREA": ("Flint", "Elite Four", (
        ("Infernape", "Flare Blitz", "Close Combat", "Mach Punch", "Fake Out"),
        ("Magmortar", "Heat Wave", "Thunderbolt", "Psychic", "Protect"),
        BARRY[2])),
    "TRAINER_VOLKNER_FIGHT_AREA": ("Volkner", "Leader", (
        ("Electivire", "Thunder Punch", "Ice Punch", "Cross Chop", "Protect"),
        ("Jolteon", "Thunderbolt", "Shadow Ball", "Helping Hand", "Protect"),
        ("Luxray", "Thunder Fang", "Crunch", "Ice Fang", "Fire Fang"))),
    "TRAINER_BARRY_SURVIVAL_REMATCH": ("Barry", "Rival", BARRY),
    "TRAINER_MARS_STARK": ("Mars", "Commander", (
        ("Bronzong", "Gyro Ball", "Extrasensory", "Reflect", "Confuse Ray"),
        ("Golbat", "Air Slash", "Poison Fang", "Bite", "Protect"),
        ("Purugly", "Fake Out", "Body Slam", "Shadow Claw", "Aerial Ace"))),
    "TRAINER_JUPITER_STARK": ("Jupiter", "Commander", (
        ("Bronzong", "Flash Cannon", "Psychic", "Light Screen", "Hypnosis"),
        ("Golbat", "Air Cutter", "Sludge Bomb", "Confuse Ray", "Protect"),
        ("Skuntank", "Night Slash", "Poison Jab", "Flamethrower", "Sucker Punch"))),
    "TRAINER_CHERYL_BATTLEGROUND": ("Cheryl", "Pkmn Trainer 1", (
        ("Blissey", "Soft-Boiled", "Ice Beam", "Thunderbolt", "Toxic"),
        ("Drifblim", "Shadow Ball", "Thunderbolt", "Will-O-Wisp", "Substitute"),
        ("Wobbuffet", "Counter", "Mirror Coat", "Encore", "Destiny Bond"),
        ("Hariyama", "Fake Out", "Close Combat", "Stone Edge", "Bullet Punch"),
        ("Wailord", "Water Spout", "Ice Beam", "Surf", "Earthquake"))),
    "TRAINER_RILEY_BATTLEGROUND": ("Riley", "Pkmn Trainer 1", (
        ("Lucario", "Aura Sphere", "Flash Cannon", "Dark Pulse", "Extreme Speed"),
        ("Ursaring", "Facade", "Crunch", "Hammer Arm", "Swords Dance"),
        ("Metagross", "Meteor Mash", "Zen Headbutt", "Earthquake", "Bullet Punch"),
        ("Salamence", "Dragon Claw", "Fire Fang", "Earthquake", "Dragon Dance"),
        ("Absol", "Night Slash", "Psycho Cut", "Sucker Punch", "Swords Dance"))),
    "TRAINER_MIRA_BATTLEGROUND": ("Mira", "Pkmn Trainer 1", (
        ("Alakazam", "Psychic", "Shadow Ball", "Focus Blast", "Recover"),
        ("Porygon-Z", "Tri Attack", "Dark Pulse", "Thunderbolt", "Ice Beam"),
        ("Gengar", "Shadow Ball", "Sludge Bomb", "Thunderbolt", "Destiny Bond"),
        ("Togekiss", "Air Slash", "Aura Sphere", "Thunder Wave", "Roost"),
        ("Magnezone", "Thunderbolt", "Flash Cannon", "Thunder Wave", "Magnet Rise"))),
    "TRAINER_MARLEY_BATTLEGROUND": ("Marley", "Pkmn Trainer 1", (
        ("Arcanine", "Flare Blitz", "Extreme Speed", "Crunch", "Thunder Fang"),
        ("Weavile", "Ice Punch", "Night Slash", "Brick Break", "Ice Shard"),
        ("Electrode", "Thunderbolt", "Signal Beam", "Light Screen", "Thunder Wave"),
        ("Crobat", "Brave Bird", "Cross Poison", "U-turn", "Roost"),
        ("Ninjask", "X-Scissor", "Aerial Ace", "Swords Dance", "Baton Pass"))),
    "TRAINER_BUCK_BATTLEGROUND": ("Buck", "Pkmn Trainer 1", BUCK),
}
PARTNERS = {
    "PARTNER_BARRY_POSTGAME": ("Barry", "Rival", (BARRY[0], BARRY[3], BARRY[5])),
    "PARTNER_BUCK_STARK": ("Buck", "Pkmn Trainer 1", (BUCK[0], BUCK[1], BUCK[3])),
}


def trainers(tree):
    replace(tree / "include/constants/opponents.h", "TRAINER_GIOVANNI_TOHJO + 1", "TRAINER_BUCK_BATTLEGROUND + 1")
    replace(tree / "include/constants/battle_partner.h", "#define PARTNER_COUNT 6",
            "#define PARTNER_BARRY_POSTGAME 6\n#define PARTNER_BUCK_STARK 7\n#define PARTNER_COUNT 8")
    replace(tree / "src/battle_setup.c", "if (gPartnerTrainerId == TRAINER_PARTNER(PARTNER_SILVER))",
            """if (gPartnerTrainerId == TRAINER_PARTNER(PARTNER_SILVER)
     || gPartnerTrainerId == TRAINER_PARTNER(PARTNER_BARRY_POSTGAME)
     || gPartnerTrainerId == TRAINER_PARTNER(PARTNER_BUCK_STARK))""")
    # Barry, the commanders and the Stat Trainers use the existing rival, class
    # and region dispatch in GetBattleBGM. The guest leaders keep their themes.
    anchor = "            if (HorizonM5_IsBarry(id))"
    replace(tree / "src/pokemon.c", anchor, """            if (id == TRAINER_FLINT_FIGHT_AREA)
                return MUS_HORIZON_VS_SINNOH_ELITE;
            if (id == TRAINER_VOLKNER_FIGHT_AREA)
                return MUS_HORIZON_VS_SINNOH_GYM;
""" + anchor)
    ids = dict(re.findall(r"^#define (TRAINER_\w+) (\d+)$", (tree / "include/horizon_gba_trainer_ids.h").read_text(), re.M))
    rows = []
    for symbol, (name, cls, team) in (TEAMS | PARTNERS).items():
        gender = "Female" if name in ("Mars", "Jupiter", "Cheryl", "Mira", "Marley") else "Male"
        half = symbol in TEAMS and len(team) == 3
        append_party(tree, symbol, name, cls, "Horizon "+name, team, gender, half=half)
        if symbol in TEAMS:
            rows.append(dict(id=int(ids[symbol]), symbol=symbol, portrait="Horizon "+name, size=len(team)))
    return rows


def graphics(tree):
    from PIL import Image
    from .world_championship_m5 import convert_front_portrait, register_front_portrait, register_overworld_sheets

    fronts = {name: f"res/trainers/classes/trainer_{name}/front.png"
              for name in ("cheryl", "riley", "mira", "marley", "buck")}
    portraits = {}
    with archive("sinnoh", list(fronts.values())) as (source, platinum):
        for name, path in fronts.items():
            with Image.open(source / path) as image:
                portraits[name] = convert_front_portrait(tree, image.crop((0, 0, 80, 80)), name)
            portraits[name]["source"] = path
            register_front_portrait(tree, name)
    sheets = {name: dict(png=f"graphics/object_events/pics/people/sinnoh/{name}.png",
                         palette=f"graphics/object_events/palettes/sinnoh/{name}.pal")
              for name in ("charon", "mira", "marley")}
    paths = [path for sheet in sheets.values() for path in sheet.values()]
    paths.extend("graphics/trainers/back_pics/sinnoh/buck."+ext for ext in ("png", "pal"))
    with archive("sinnoh_gba", paths) as (source, sinnoh_gba):
        for path in paths:
            (tree / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, tree / path)
    register_overworld_sheets(tree, sheets)
    data = tree / "src/data/graphics/trainers.h"
    anchor = "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] ="
    replace(data, anchor, '''const u8 gTrainerBackPic_HorizonBuck[] = INCGFX_U8("graphics/trainers/back_pics/sinnoh/buck.png", ".4bpp");
const u16 gTrainerBackPicPalette_HorizonBuck[] = INCGFX_U16("graphics/trainers/back_pics/sinnoh/buck.pal", ".gbapal");

''' + anchor)
    anchor = ".frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_HorizonBuck, gTrainerPalette_HorizonBuck),"
    replace(data, anchor, anchor + "\n        .backPic = TRAINER_BACK_PIC(4, gTrainerBackPic_HorizonBuck, "
            "gTrainerBackPicPalette_HorizonBuck, sBackAnims_Hoenn),")
    return dict(portraits=portraits, overworld=sheets, platinum=platinum, sinnoh_gba=sinnoh_gba)


def continue_masks(tree, actors):
    # A cold Continue restores saved live objects. Refresh the new actors,
    # Buck's changed hide flag and Heatran, leaving pushed rocks untouched.
    masks = {}
    for actor in actors.values():
        idx = actor["local_id"] - 1
        if not 0 <= idx < 32:
            raise ValueError(f"Object outside the Continue mask: {actor}")
        room = actor["map"]
        masks[room] = masks.get(room, 0) | (1 << idx)
    (tree / "include/horizon_m24_objects.h").write_text("".join(
        f"    case {room}: return 0x{mask:X}u;\n" for room, mask in sorted(masks.items())))
    return masks


def install(tree, budget):
    root = tree / "data/maps"
    rooms = {n: read(root / header(n) / "map.json") for n in (FIGHT, SURVIVAL, CHAMBER, CLUB)}
    layouts = {row["id"]: row for row in read(tree / "data/layouts/layouts.json")["layouts"]}
    actors = {}
    teams = trainers(tree)
    art = graphics(tree)

    def bind(n, name, script):
        room = rooms[n]
        (lid, obj), = ((i, o) for i, o in enumerate(room["object_events"], 1) if o["script"] == script)
        x, y = obj["x"], obj["y"]
        layout = layouts[room["layout"]]
        cells = (tree / layout["blockdata_filepath"]).read_bytes()
        occupied = room["object_events"] + room["warp_events"] + room["bg_events"]
        if not (0 <= x < layout["width"] and 0 <= y < layout["height"]
                and struct.unpack_from("<H", cells, 2*(y*layout["width"]+x))[0] & 0xFC00 == 0x3000
                and sum((o["x"], o["y"]) == (x, y) for o in occupied) == 1):
            raise ValueError(f"{room['id']}: invalid tile for {name} at {x,y}")
        actors[name] = dict(map=room["id"], local_id=lid, position=(x, y), script=script, flag=obj["flag"])

    def actor(n, name, x, y, flag="0", facing="DOWN"):
        gfx = "HORIZON_" + ("BARRY" if name == "Rematch" else name.upper())
        obj = object_event(x, y, gfx, PREFIX+name)
        obj.update(flag=flag, movement_type="MOVEMENT_TYPE_FACE_"+facing, elevation=3)
        rooms[n]["object_events"].append(obj)
        bind(n, name, PREFIX+name)

    actor(FIGHT, "Barry", 24, 18, "FLAG_TEMP_2", "LEFT")
    actor(FIGHT, "Flint", 23, 16, "FLAG_TEMP_2")
    actor(FIGHT, "Volkner", 25, 16, "FLAG_TEMP_2")
    actor(SURVIVAL, "Rematch", 15, 20, "FLAG_TEMP_2", "RIGHT")
    bind(CHAMBER, "Buck", "HorizonM94_Stone")
    bind(CHAMBER, "Heatran", HEATRAN.script)
    actor(CHAMBER, "Mars", 5, 6, "FLAG_TEMP_2")
    actor(CHAMBER, "Jupiter", 7, 6, "FLAG_TEMP_2")
    actor(CHAMBER, "Charon", 6, 5, "FLAG_TEMP_2")
    actor(CHAMBER, "Looker", 8, 5, "FLAG_TEMP_3", "LEFT")
    bind(CLUB, "ClubBuck", "HorizonM94_ClubBuck")
    actor(CLUB, "Cheryl", 2, 4, facing="RIGHT")
    actor(CLUB, "Riley", 12, 3)
    actor(CLUB, "Mira", 11, 4, facing="LEFT")
    actor(CLUB, "Marley", 5, 6, facing="RIGHT")
    for n, entry in ((FIGHT, "FightEntry"), (SURVIVAL, "SurvivalEntry")):
        add_transition(root / header(n) / "scripts.inc", header(n), [PREFIX+entry], milestone="M24")
    for n, room in rooms.items():
        write_json(root / header(n) / "map.json", room)
    palettes = budget(tree, rooms)
    visible = {room["id"]: viewport(room["object_events"]) for room in rooms.values()}
    if max(palettes.values()) > 14 or max(visible.values()) > 16:
        raise ValueError((palettes, visible))
    peak = append_scene(tree, PREFIX, actors, Path(__file__).with_suffix(".inc").read_text())
    return dict(actors=actors, trainers=teams, palettes=palettes, viewport=visible, max_px=peak,
                continue_masks=continue_masks(tree, actors), **art)
