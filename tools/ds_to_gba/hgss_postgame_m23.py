"""Append the HGSS epilogue to the M5 ROM. Never allocate trainer defeat slots."""

from pathlib import Path
import re
import shutil
import struct

from . import johto_hns_m5 as hns
from .department_stores_m5 import append_hns, warp
from .donor_parity_m5 import archive
from .donor_placement_m5 import viewport
from .johto_m92_expansion import map_id
from .johto_m93_legendaries import add_transition
from .johto_story_m5 import audit_text
from .kanto_living_m5 import Dialogue
from .m3 import object_event
from .pilot import append, write_json
from .regional_services_m5 import replace
from .sinnoh_polish_m5 import read

EXTERIOR, STAGE = "SinjohRuins_Exterior", "SinjohRuins_MystriStage"
IDS = {map_id(EXTERIOR): 0x4E5A, map_id(STAGE): 0x4E5B}
DEN, CENTER = "DragonsDen_Shrine", "IndigoPlateau_PokemonCenter_1F"
LAB, FALLS, ILEX = "RuinsOfAlph_Lab", "TohjoFalls", "IlexForest"
SILVER = (
    ("Weavile", "Ice Punch", "Night Slash", "Brick Break", "Fake Out"),
    ("Gengar", "Shadow Ball", "Sludge Bomb", "Thunderbolt", "Protect"),
    ("Feraligatr", "Waterfall", "Ice Fang", "Crunch", "Dragon Dance"),
)
TEAMS = {
    "TRAINER_LANCE_DRAGONS_DEN": ("Lance", "Champion", "Elite Four Lance Frlg", (
        ("Gyarados", "Waterfall", "Ice Fang", "Dragon Dance", "Protect"),
        ("Charizard", "Heat Wave", "Air Slash", "Dragon Pulse", "Protect"),
        ("Dragonite", "Dragon Claw", "Fire Punch", "Thunder Punch", "Extreme Speed"))),
    "TRAINER_CLAIR_DRAGONS_DEN": ("Clair", "Leader", "Horizon Clair", (
        ("Dragonair", "Thunder Wave", "Dragon Pulse", "Ice Beam", "Protect"),
        ("Dragonite", "Dragon Rush", "Aqua Tail", "Fire Punch", "Roost"),
        ("Kingdra", "Hydro Pump", "Dragon Pulse", "Ice Beam", "Protect"))),
    "TRAINER_SILVER_INDIGO_REMATCH": ("Silver", "Rival", "Horizon Silver", (
        *SILVER[:2],
        ("Magnezone", "Thunderbolt", "Flash Cannon", "Thunder Wave", "Magnet Rise"),
        ("Alakazam", "Psychic", "Focus Blast", "Shadow Ball", "Recover"),
        ("Crobat", "Brave Bird", "Cross Poison", "U-turn", "Roost"), SILVER[-1])),
    "TRAINER_GIOVANNI_TOHJO": ("Giovanni", "Executive", "Leader Giovanni Frlg", (
        ("Nidoking", "Earth Power", "Sludge Bomb", "Ice Beam", "Thunderbolt"),
        ("Nidoqueen", "Earthquake", "Poison Jab", "Superpower", "Crunch"),
        ("Honchkrow", "Night Slash", "Brave Bird", "Sucker Punch", "Roost"),
        ("Kangaskhan", "Fake Out", "Crunch", "Return", "Brick Break"),
        ("Rhyperior", "Earthquake", "Stone Edge", "Megahorn", "Avalanche"))),
}


def append_party(tree, symbol, name, cls, pic, team, gender, *, half=False):
    body = (f"=== {symbol} ===\nName: {name}\nClass: {cls}\nPic: {pic}\nGender: {gender}\n"
            "Music: Male\nAI: Check Bad Move / Try To Faint / Check Viability\n")
    if half:
        body += "Multi Party: Half\n"
    for species, *moves in team:
        body += f"\n{species}\nLevel: 54\nIVs: 31 HP / 31 Atk / 31 Def / 31 SpA / 31 SpD / 31 Spe\n"
        body += "".join("- MOVE_" + move.upper().replace(" ", "_").replace("-", "_") + "\n" for move in moves)
    partner = symbol.startswith("PARTNER_")
    append(tree / "src/data" / ("battle_partners.party" if partner else "trainers.party"), body)
    append(tree / "test/battle" / ("partner_control.party" if partner else "trainer_control.party"), body)


def trainers(tree):
    replace(tree / "include/constants/opponents.h", "TRAINER_HORIZON_M14_JOHTO_LAST + 1", "TRAINER_GIOVANNI_TOHJO + 1")
    replace(tree / "include/constants/battle_partner.h", "#define PARTNER_COUNT 5",
            "#define PARTNER_SILVER 5\n#define PARTNER_COUNT 6")
    # multi_do asks about team size before BattleSetup_StartMultiBattle sets
    # the battle type. The preceding wild fight must not bypass party selection.
    anchor = "    gPartnerTrainerId = TRAINER_PARTNER(ScriptReadHalfword(ctx));"
    replace(tree / "src/battle_setup.c", anchor, anchor + """
    if (gPartnerTrainerId == TRAINER_PARTNER(PARTNER_SILVER))
        gBattleTypeFlags = BATTLE_TYPE_TRAINER;""")
    # RIVAL_BATTLE_TUTORIAL (3) includes RIVAL_BATTLE_HEAL_AFTER (1).
    # Keep the no-whiteout callback, but never let Emerald's Birch tutorial
    # replace Giovanni's party with its level 2 Zigzagoon.
    replace(tree / "src/battle_setup.c",
            "if (TRAINER_BATTLE_PARAM.earlyRival && GetRivalBattleFlags() & RIVAL_BATTLE_TUTORIAL)",
            "if (TRAINER_BATTLE_PARAM.earlyRival && TRAINER_BATTLE_PARAM.opponentA != TRAINER_GIOVANNI_TOHJO"
            "\n     && (GetRivalBattleFlags() & RIVAL_BATTLE_TUTORIAL))")
    replace(tree / "src/pokemon.c", "            case TRAINER_HORIZON_WORLD_LANCE:",
            "            case TRAINER_LANCE_DRAGONS_DEN:\n            case TRAINER_HORIZON_WORLD_LANCE:")
    ids = dict(re.findall(r"^#define (TRAINER_\w+) (\d+)$", (tree / "include/horizon_gba_trainer_ids.h").read_text(), re.M))
    for symbol, (name, cls, pic, team) in {**TEAMS, "PARTNER_SILVER": ("Silver", "Rival", "Horizon Silver", SILVER)}.items():
        gender = "Female" if name == "Clair" else "Male"
        append_party(tree, symbol, name, cls, pic, team, gender, half=symbol.endswith("_DRAGONS_DEN"))
    # The partner controller uses the back entry of the SAME portrait ID.
    paths = ["graphics/trainers/back_pics/silver_hns." + ext for ext in ("png", "pal")]
    with archive("johto_gba", paths) as (source, _):
        for path in paths:
            shutil.copyfile(source / path, tree / path)
    graphics = tree / "src/data/graphics/trainers.h"
    anchor = "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] ="
    replace(graphics, anchor, '''const u8 gTrainerBackPic_HorizonSilver[] = INCGFX_U8("graphics/trainers/back_pics/silver_hns.png", ".4bpp");
const u16 gTrainerBackPicPalette_HorizonSilver[] = INCGFX_U16("graphics/trainers/back_pics/silver_hns.pal", ".gbapal");

''' + anchor)
    anchor = ".frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_HorizonSilver, gTrainerPalette_HorizonSilver),"
    replace(graphics, anchor, anchor + "\n        .backPic = TRAINER_BACK_PIC(4, gTrainerBackPic_HorizonSilver, "
            "gTrainerBackPicPalette_HorizonSilver, sBackAnims_Hoenn),")
    return [dict(id=int(ids[s]), symbol=s, portrait=row[2], size=len(row[3])) for s, row in TEAMS.items()]


def mystri(tree, cells):
    """Inlay three colored seals and a gold triangle on the existing snowy dais."""
    from PIL import Image, ImageDraw
    bank = tree / "data/tilesets/secondary/hns_arceus_room"
    # Seven by seven metatiles, with repeated transparent quadrants deduplicated.
    motif = Image.new("P", (112, 112))
    pen = ImageDraw.Draw(motif)
    points = [(56, 13), (13, 98), (98, 98)]
    for width, ink in ((5, 1), (3, 5), (1, 7)):
        pen.line(points + points[:1], fill=ink, width=width)
    for (x, y), ink in zip(points, (5, 8, 13), strict=True):
        for radius, color in ((12, 1), (11, 5), (9, 4), (8, 1), (7, ink)):
            pen.ellipse((x-radius, y-radius, x+radius, y+radius), fill=color)
        pen.polygon([(x, y-6), (x+3, y), (x, y+6), (x-3, y)], fill=4)
    sheet = Image.open(bank / "tiles.png")
    expanded = Image.new("P", (128, 192))
    expanded.putpalette(sheet.getpalette())
    expanded.paste(sheet)
    tiles = {}
    meta, attr = bank / "metatiles.bin", bank / "metatile_attributes.bin"
    blocks, attrs = bytearray(meta.read_bytes()), bytearray(attr.read_bytes())
    # This bank belongs only to the stage. Reuse tiles absent from its map and border.
    border = tree / "data/layouts/Johto_SinjohRuins_MystriStage/border.bin"
    used = {c & 1023 for c in cells} | {c & 1023 for c, in struct.iter_unpack("<H", border.read_bytes())}
    live = {ref & 1023 for c in used if c >= 640 for ref in struct.unpack_from("<8H", blocks, (c-640)*16)}
    free = [i for i in range(384) if 640+i not in live]
    primary = tree / "data/tilesets/primary/hns_mt_silver_exp/metatiles.bin"
    snow = primary.read_bytes()[:8]
    # Remove both pillars in full, including the halves outside the inlay.
    for x, rows in ((14, range(20, 24)), (22, range(17, 20))):
        for y in rows:
            cells[y*37+x] = 0x3000
    for j in range(7):
        for i in range(7):
            refs = []
            for dy in (0, 8):
                for dx in (0, 8):
                    x, y = 16*i+dx, 16*j+dy
                    tile = motif.crop((x, y, x+8, y+8))
                    key = tile.tobytes()
                    if key not in tiles:
                        if not free:
                            raise ValueError("Mystri tile budget")
                        index = free.pop()
                        expanded.paste(tile, (index % 16 * 8, index // 16 * 8))
                        tiles[key] = 0x8000 | (640 + index)
                    refs.append(tiles[key])
            cells[(17+j)*37+15+i] = 0x3000 | (640 + len(blocks)//16)
            blocks.extend(snow + struct.pack("<4H", *refs))
            attrs.extend(bytes(4))
    expanded.save(bank / "tiles.png")
    meta.write_bytes(blocks)
    attr.write_bytes(attrs)


def geography(tree, rooms):
    paths = ["data/tilesets/primary/mt_silver_exp_hns", "src/data/tilesets", "include/constants/metatile_behaviors.h",
             "data/tilesets/secondary/mt_silver_ancient_hns", "data/tilesets/secondary/arceus_room_hns"]
    with archive("johto_gba", paths) as (source, pin):
        # Neither room uses the donor route water animations.
        replace(source / "src/data/tilesets/headers.h", "InitTilesetAnim_MtSilverExp", "NULL")
        hns.stage_hns_tilesets(tree, source, dict(primary_tilesets=["gTileset_MtSilver_Exp_Hns"], secondary_tilesets=[
            "gTileset_MtSilver_Ancient_Hns", "gTileset_ArceusRoom_Hns"]))
    layouts, _ = append_hns(tree, rooms, {EXTERIOR: "SinjohRuins_hns", STAGE: "SinjohRuins_ArceusRoom_hns"},
                            rooms[LAB], 0x4E5A, "M166", "M23")
    outside, inside = rooms[EXTERIOR], rooms[STAGE]
    outside["region_map_section"] = "MAPSEC_JOHTO_SINJOH_RUINS"
    inside["region_map_section"] = "MAPSEC_JOHTO_MYSTRI_STAGE"
    outside.update(weather="WEATHER_SNOW", map_type="MAP_TYPE_ROUTE", show_map_name=False, allow_cycling=False)
    inside.update(weather="WEATHER_NONE", map_type="MAP_TYPE_INDOOR", show_map_name=False)
    for room in (outside, inside):
        layout = layouts[room["layout"]]
        path = tree / layout["blockdata_filepath"]
        cells = [v for v, in struct.iter_unpack("<H", path.read_bytes())]
        if room is outside:
            # Keep the cabin and central temple. Close side tunnels and the
            # southern path to the donor's unlinked mountain routes.
            for x, y in ((9, 44), (7, 48), (8, 54), (38, 44), (37, 49)):
                cells[y*50+x] = 0x47C
            cells = cells[32*50:64*50]
            for i, block in enumerate(cells):
                x, y = i % 50, i // 50
                if x < 10 or x > 36 or y < 4 or y > 27:
                    cells[i] = block | 0x400
            layout["height"] = 32
        else:
            mystri(tree, cells)
        path.write_bytes(struct.pack(f"<{len(cells)}H", *cells))
    layout_path = tree / "data/layouts/layouts.json"
    data = read(layout_path)
    data["layouts"][-2:] = [layouts[r["layout"]] for r in (outside, inside)]
    write_json(layout_path, data)
    warp(outside, 24, 8, inside["id"], 0)
    warp(inside, 18, 33, outside["id"], 0)
    return pin


def append_scene(tree, prefix, actors, script):
    """Render the shared postgame dialogue, local ID and HZSV script syntax."""
    dialogue = Dialogue(tree)
    body = []
    flags = dict(re.findall(r"^    HORIZON_MYTHICAL_(\w+) = (\d+),", (tree / "include/horizon_gba_save.h").read_text(), re.M))
    for line in script.splitlines():
        if line.startswith(("say ", "ask ", "text ")):
            kind, key, value = line.split(" ", 2)
            label = prefix+key+"Text"
            audit_text(label, value)
            dialogue.text(label, value)
            if kind == "text":
                continue
            line = f"\tmsgbox {label}, MSGBOX_" + ("YESNO" if kind == "ask" else "DEFAULT")
        line = re.sub(r"@(\w+)", lambda m: str(actors[m[1]]["local_id"]), line)
        line = re.sub(r"HORIZON_MYTHICAL_(\w+)", lambda m: flags[m[1]], line)
        body.append(line)
    append(tree / "data/scripts/horizon_world_championship.inc",
           ".ifdef HorizonM5Enabled\n" + "\n".join(body + dialogue.scripts) + "\n.endif")
    return dialogue.max_width


def install(tree, budget):
    root = tree / "data/maps"
    rooms = {n: read(root / ("Johto_"+n) / "map.json") for n in (DEN, CENTER, LAB, FALLS, ILEX)}
    pin = geography(tree, rooms)
    teams = trainers(tree)
    actors = {}
    prefix = "HorizonM23_"

    def actor(n, name, x, y, gfx, flag="0", facing="DOWN"):
        obj = object_event(x, y, gfx, prefix+name)
        obj.update(flag=flag, movement_type="MOVEMENT_TYPE_FACE_"+facing, elevation=0)
        objects = rooms[n]["object_events"]
        objects.append(obj)
        actors[name] = dict(map=rooms[n]["id"], local_id=len(objects), position=(x, y))

    actor(DEN, "Silver", 5, 11, "HORIZON_SILVER", "FLAG_TEMP_2", "UP")
    actor(DEN, "Lance", 7, 15, "LANCE", "FLAG_TEMP_3", "UP")
    actor(DEN, "Clair", 6, 15, "HORIZON_CLAIR", "FLAG_TEMP_3", "UP")
    actor(CENTER, "Rematch", 23, 13, "HORIZON_SILVER", "FLAG_TEMP_2", "LEFT")
    actor(FALLS, "Father", 46, 18, "GIOVANNI", "FLAG_TEMP_2")
    actor(FALLS, "Son", 45, 18, "HORIZON_SILVER", "FLAG_TEMP_3", "RIGHT")
    actor(EXTERIOR, "Guide", 14, 21, "SCIENTIST_1")
    actor(STAGE, "Cynthia", 18, 24, "HORIZON_CYNTHIA")
    rooms[LAB]["object_events"][0]["script"] = prefix+"Researcher"
    shrine = next(o for o in rooms[ILEX]["bg_events"] if o.get("script") == "HorizonM186_CelebiCall")
    shrine["script"] = prefix+"Shrine"
    for n in (DEN, CENTER, FALLS):
        folder = rooms[n]["name"]
        scripts = root / folder / "scripts.inc"
        add_transition(scripts, folder, [prefix+{DEN: "DenEntry", CENTER: "LeagueEntry", FALLS: "FallsEntry"}[n]], milestone="M23")
        if n == FALLS:
            replace(scripts, "\t.byte 0", "\tmap_script MAP_SCRIPT_ON_FRAME_TABLE, HorizonM23_Arrival\n\t.byte 0")
    for room in rooms.values():
        folder = root / room["name"]
        folder.mkdir(exist_ok=True)
        write_json(folder / "map.json", room)
    palettes = budget(tree, rooms)
    visible = max(viewport(r["object_events"]) for r in rooms.values())
    if max(palettes.values()) > 14 or visible > 16:
        raise ValueError((palettes, visible))
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n" + "".join(
        f"\tdef_special HorizonM5_{s}\n" for s in ("DenReady", "HasEventMon", "GiveEventMon")) + ".endif")
    peak = append_scene(tree, prefix, actors, Path(__file__).with_suffix(".inc").read_text())
    return dict(maps=IDS, actors=actors, trainers=teams, palettes=palettes, viewport=visible, max_px=peak,
                johto_gba=pin, warp_count=2)
