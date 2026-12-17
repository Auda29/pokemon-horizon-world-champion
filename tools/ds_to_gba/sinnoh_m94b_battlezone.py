"""M5 Battle Zone. Only geometry and field obstacle positions come from the pinned archive."""

from pathlib import Path
import re
import struct
import tempfile

from . import sinnoh_living_m5 as living
from . import sinnoh_m94_expansion as base
from . import sinnoh_morti_m5 as morti
from .johto import constant
from .m3 import object_event
from .pilot import append, write_json
from .sinnoh_m94_expansion import CITY, Dialogue, header, map_id, read

FIRST_MAP = 0x5410
FIGHT, SURVIVAL, RESORT = TOWNS = ("FightArea", "SurvivalArea", "ResortArea")
GATE = "FightArea_FrontierGate"
CLUB = "SurvivalArea_Battleground"
VICTORY = "VICTORY_ROAD_1F"
TOUCHED = (CITY, VICTORY)
CENTERS = tuple(n + "_PokemonCenter_1F" for n in TOWNS)
STARK, FIRST, EAST, WEST, CHAMBER = MOUNTAIN = (
    "StarkMountain", "StarkMountain_Room1", "StarkMountain_Room2_East", "StarkMountain_Room2_West",
    "StarkMountain_Room3")
MAPS = (
    FIGHT, CENTERS[0], "FightArea_PokemonCenter_2F", "FightArea_Mart", "FightArea_House1", "FightArea_House2", GATE,
    SURVIVAL, CENTERS[1], "SurvivalArea_PokemonCenter_2F", "SurvivalArea_Mart", "SurvivalArea_House1",
    "SurvivalArea_House2", CLUB,
    RESORT, CENTERS[2], "ResortArea_PokemonCenter_2F", "ResortArea_House", "ResortArea_RibbonSyndicate_F1",
    "ResortArea_RibbonSyndicate_F2", "ResortArea_Villa",
    "Route225", "Route225_Access", "Route225_House", "Route226", "Route226_Access", "Route226_House",
    "Route227", "Route227_House", "Route228", "Route228_House1", "Route228_House2", "Route229", "Route230",
    *MOUNTAIN, "Route224",
)
CHART = {
    "FIGHT_AREA": (15, 3, "FIGHT AREA"), "SURVIVAL_AREA": (16, 1, "SURVIVAL AREA"),
    "RESORT_AREA": (20, 4, "RESORT AREA"), "STARK_MOUNTAIN": (18, 0, "STARK MT."),
    **{f"ROUTE_{i}": (x, y, f"ROUTE {i}") for i, (x, y) in enumerate(
        ((22, 6), (15, 1), (17, 1), (18, 1), (19, 1), (19, 3), (16, 3)), 224)},
}
PREFIX = "HorizonM94_"
HEATRAN = base.SinnohEncounter("Heatran", header(CHAMBER), (6, 4), "SPECIES(HEATRAN)", 0x3020, 0x3021,
    "The Magma Stone glows red. HEATRAN crawls down the wall!",
    "HEATRAN slips into a fissure. Come back to this chamber to try again.", base.BOX)
PICKUPS = (
    ("Route224", (13, 56), "RARE_CANDY"), ("Route224", (40, 38), "PP_UP"),
    ("Route225", (2, 46), "MAX_POTION"), ("Route226", (45, 20), "PEARL"),
    ("Route227", (17, 36), "CHARCOAL"), ("Route228", (12, 25), "PROTEIN"),
    ("Route229", (48, 9), "BIG_MUSHROOM"), ("Route230", (34, 14), "WATER_STONE"),
    (FIRST, (4, 10), "ESCAPE_ROPE"), (EAST, (8, 78), "FIRE_STONE"), (WEST, (34, 75), "IRON"),
)
FLAGS = {0x301C: "FLAG_HORIZON_M94_HIDE_BUCK", HEATRAN.receipt: HEATRAN.permanent_flag, HEATRAN.hide: HEATRAN.object_flag,
         **{0x3022+i: "FLAG_HORIZON_M94_" + key for i, key in enumerate(
             ("MET_BUCK", "STONE", "RETURNED", *(item for _, _, item in PICKUPS)))}}
TRAINERS = (
    (2020, "Route224", "Lena", "Ace", 50, 33, ("Milotic", "Gallade", "Roserade")),
    (2021, "Route225", "Ivor", "Hiker", 17, 20, ("Graveler", "Rhydon", "Steelix")),
    (2022, "Route226", "Troy", "Black Belt", 17, 16, ("Primeape", "Hariyama", "Lucario")),
    (2023, "Route227", "Sana", "Ranger", 28, 49, ("Skarmory", "Camerupt", "Flareon")),
    (2024, "Route228", "Ed", "Ruin Maniac", 5, 26, ("Claydol", "Cacturne", "Hippowdon")),
    (2025, "Route229", "Kip", "Bug Catcher", 33, 15, ("Scyther", "Pinsir", "Venomoth")),
    (2026, "Route230", "Leon", "Swimmer M", 57, 25, ("Pelipper", "Wailord", "Sealeo")),
    (2027, EAST, "Erin", "Psychic", 29, 65, ("Grumpig", "Claydol", "Espeon")),
)
LAND = {
    "Route224": "GLOOM WEEPINBELL BEAUTIFLY DUSTOX PELIPPER GIRAFARIG ROSELIA",
    "Route225": "FEAROW BANETTE RATICATE PRIMEAPE MACHOKE GRAVELER",
    "Route226": "FEAROW RATICATE MACHOKE RHYDON BANETTE",
    "Route227": "SKARMORY CAMERUPT WEEZING TORKOAL MAGCARGO RHYDON",
    "Route228": "CACTURNE HIPPOWDON DUGTRIO RHYDON SANDSLASH",
    "Route229": "VENOMOTH PINSIR SCYTHER GLOOM WEEPINBELL BEAUTIFLY DUSTOX",
    "Route230": "GLOOM WEEPINBELL FLOATZEL PELIPPER GASTRODON",
    **{n: "CAMERUPT TORKOAL MAGCARGO WEEZING GOLBAT GRAVELER RHYDON" for n in MOUNTAIN},
}
WATER = {n: "GOLDUCK PSYDUCK MAGIKARP GYARADOS" if n in (RESORT, "Route225", "Route227", "Route228")
         else "SEALEO PELIPPER WAILMER TENTACRUEL GOLDUCK" for n in (FIGHT, RESORT, *(f"Route{i}" for i in range(224, 231)))}


def check_saved_word(tree):
    defs = (tree / "include/constants/vars.h").read_text()
    if set(re.findall(r"^#define\s+(\w+)\s+0x40FF\b", defs, re.M)) != {"VAR_UNUSED_0x40FF", "VARS_END"}:
        raise ValueError("Last saved word is occupied")
    operand = re.compile(r"\bVAR_UNUSED_0x40FF\b|(?:\bVar(?:Get|Set)|\bGetVarPointer)\(\s*(?:0x40ff|16639)\b"
                         r"|^\s*(?:setvar|copyvar|compare|addvar|subvar)\s+[^\n]*\b(?:0x40ff|16639)\b", re.I | re.M)
    for sub in ("data", "src"):
        for path in (tree / sub).rglob("*"):
            if path.suffix in (".s", ".inc", ".c", ".h", ".json") and operand.search(path.read_text()):
                raise ValueError(f"{path}: uses saved word 0x40FF")


def section(n):
    area = n.split("_")[0]
    return area.replace("Route", "ROUTE_") if area.startswith("Route") else constant(area)


def connect(rooms, sources):
    for n in MAPS:
        room = rooms[n]
        links = sources[n]["connections"]
        room.update(region_map_section="MAPSEC_SINNOH_" + section(n), allow_escaping=n in MOUNTAIN[1:],
                    allow_cycling="_" not in n, show_map_name="_" not in n,
                    music="MUS_MT_PYRE" if n in MOUNTAIN else "MUS_ROUTE119" if n.startswith("Route") else "MUS_LITTLEROOT")
        if links and n != "Route224":
            room["connections"] = [dict(e, map=e["map"].replace("MAP_", "MAP_SINNOH_", 1)) for e in links]
        warps = room["warp_events"]
        if n == GATE or n.endswith("_2F"):
            del warps[1:]  # No Frontier, Union Room or Trade Center destinations.
        for warp in warps:
            warp["dest_map"] = warp["dest_map"].replace("MAP_", "MAP_SINNOH_", 1)
    # The donor points both Fight houses at ordinary pavement one step south.
    for slot in (2, 5):
        rooms[FIGHT]["warp_events"][slot]["y"] = 23
    for n, slots in ((FIGHT, (2, 5)), (SURVIVAL, (0, 1, 2)), (RESORT, (2, 3)), ("Route225", (0,)), ("Route226", (0,))):
        warps = rooms[n]["warp_events"]
        for slot in slots:
            warps.append(dict(warps[slot], x=warps[slot]["x"]+1, dest_warp_id="1"))
    # The donor swapped the single Center door and two-tile house.
    # Retain all six outdoor slots and both interior exit lanes.
    resort = rooms[RESORT]["warp_events"]
    resort[0].update(dest_map=map_id(CENTERS[2]), dest_warp_id="0")
    for lane, slot in enumerate((2, 4)):
        resort[slot].update(dest_map=map_id("ResortArea_House"), dest_warp_id=str(lane))
        rooms["ResortArea_House"]["warp_events"][lane]["dest_warp_id"] = str(slot)
        rooms[CENTERS[2]]["warp_events"][lane]["dest_warp_id"] = "0"
    road = rooms[VICTORY]["warp_events"]
    rooms["Route224"]["warp_events"][0].update(dest_map=map_id(VICTORY), dest_warp_id=str(len(road)))
    road.append(dict(x=43, y=32, elevation=0, dest_map=map_id("Route224"), dest_warp_id="0"))


def white_rock(tree):
    """Reuse the local two-by-two stone with a private quartz ramp on its upper layer."""
    directory = "data/tilesets/secondary/morti_ever_grande"
    palette = tree / directory / "palettes/07.pal"
    lines = palette.read_text().splitlines()
    if lines[3:] != ["0 0 0"] * 16:
        raise ValueError("White Rock palette already occupied")
    colors = (tree / "data/tilesets/primary/morti_general/palettes/03.pal").read_text().splitlines()
    colors[12:18] = ["255 255 255", "238 246 255", "213 230 246", "180 205 230", "139 164 189", "90 115 148"]
    palette.write_text("\n".join(colors) + "\n")
    tiles = tree / directory / "metatiles.bin"
    for source in (0x27E, 0x27F, 0x286, 0x287):
        index = morti._clone_emerald_secondary_metatile(tree, directory, source, "", 0)
        data = bytearray(tiles.read_bytes())
        offset = (index - 512) * 16 + 8
        refs = struct.unpack_from("<4H", data, offset)
        struct.pack_into("<4H", data, offset, *(v + 0x4000 if v >> 12 == 3 else v for v in refs))
        tiles.write_bytes(data)
        yield 0x400 | index


def adapt_floor(tree, n, layout):
    folder = tree / "data/layouts" / header(n)
    path = folder / "map.bin"
    w, h = layout["width"], layout["height"]
    cells = morti._read_u16_grid(path, w, h)
    if n == "Route224":
        # No Seabreak Path or donor League seam. Stop Surf at the outer row.
        for i in (*range(w), *range(0, len(cells), w)):
            cells[i] |= 0x400
    if n == "Route228":
        # The last four rows render under Valor when approaching from 229.
        for y in (90, 91):
            cells[y*w+16:y*w+19] = [0x3001] * 3
    if n == "Route229":
        cells[16*w+34] = 0x05E6
    if n == "ResortArea_Villa":
        # Reading room with paired bookcases, a low table and matching chairs.
        for y, row in enumerate(((0x66E, 0x66F, 0x66E, 0x66F),
                                 (0x781, 0x782, 0x781, 0x782),
                                 (0x327E, 0x327F, 0x327E, 0x327F))):
            cells[y*w:y*w+4] = row
        for y, row in enumerate(((0x3344, 0x76A, 0x76B, 0x3345),
                                 (0x3344, 0x772, 0x773, 0x3345)), 5):
            cells[y*w:y*w+4] = row
    if n == EAST:
        for y in (65, 66, 67):
            for x in (range(9) if y == 67 else range(2, 5)):
                cells[y*w+x] = 0x3201
        # A solid climb face cuts the narrow y=14 gallery off from both halves.
        cells[15*w+3] = cells[16*w+3]
    if n in ("Route229", "Route230"):
        # The outer pools behind the reef are scenery, not Surf entrances.
        for y in (*range(3, 7), *range(26, 30)):
            cells[y*w if n == "Route229" else (y+2)*w+w-1] |= 0x400
    if n in ("Route226", "Route227", "Route228", "Route229", "Route225"):
        for room, x, y, *_ in SIGNS:
            if room == n:
                cells[y*w+x] = 0x403  # General trail sign, as on Route 230.
    if n == GATE:
        # Replace the entire doorway with the plain two-row wall from Route 226's gate.
        for x in range(3, 6):
            cells[x], cells[w+x] = 0x601, 0x600
    if n.endswith("_2F"):
        for x in (5, 9):
            cells[w+x] |= 0x400
    if n in ("Route227", "Route228"):
        # Keep the original planks and ramps. The Acro Bike isn't a Sinnoh field tool.
        directory = "data/tilesets/secondary/morti_" + layout["secondary_tileset"].split("Morti")[1].lower()
        primary = "data/tilesets/primary/morti_general"
        used = set()
        for other in read(tree / "data/layouts/layouts.json")["layouts"]:
            if other.get("secondary_tileset") == layout["secondary_tileset"]:
                for attr in ("blockdata_filepath", "border_filepath"):
                    used.update(v & 1023 for v, in morti.iter_unpack("<H", (tree / other[attr]).read_bytes()))
        for mt in sorted({v & 1023 for v in cells}):
            bank = directory if mt >= 512 else primary
            behavior = (tree / bank / "metatile_attributes.bin").read_bytes()[2*(mt % 512)]
            if behavior in (0xD0, 0xD5, 0xD6):
                clone = morti._clone_emerald_secondary_metatile(tree, directory, mt, primary, 0, used_metatiles=used)
                used.add(clone)
                cells = [v & 0xFC00 | clone if v & 1023 == mt else v for v in cells]
    morti._write_u16_grid(path, cells)
    return lambda x, y: cells[y*w+x]


def wild(tree):
    path = tree / "src/data/wild_encounters.json"
    data = read(path)
    rows = data["wild_encounter_groups"][0]["encounters"]
    for n in MAPS:
        fields = {}
        for kind, table, count in (("land", LAND, 12), ("water", WATER, 5), ("fishing", WATER, 10)):
            if n not in table:
                continue
            roster = table[n].split()
            if kind == "fishing":
                roster = ["MAGIKARP", "GYARADOS", *roster]
            low = 58 if n in MOUNTAIN else 52
            slots = [dict(min_level=low, max_level=low+6, species="SPECIES_"+roster[i % len(roster)]) for i in range(count)]
            fields[kind+"_mons"] = dict(encounter_rate=8, mons=slots)
        if fields:
            for time in ("Morning", "Day", "Evening", "Night"):
                rows.append(dict(map=map_id(n), base_label=f"gM94{n}_{time}", **fields))
    write_json(path, data)


RESIDENTS = (
    (FIGHT, 29, 11, "CAMPER", "The northern gate leads to Route 225. Buck took that trail to the Survival Area."),
    (FIGHT, 51, 22, "BEAUTY", "I surf east on Route 230 when I want to reach the resort before sundown."),
    ("FightArea_House1", 5, 4, "POKEFAN_M", "We mark every win on the wall. My daughter ran out of wall last week."),
    ("FightArea_House2", 6, 4, "OLD_MAN", "Buck's big brother Flint made the Elite Four. Buck has his eye on the volcano."),
    (SURVIVAL, 12, 21, "BLACK_BELT", "The Battleground is west of the Center. Buck's grandpa keeps a table for the Gym Leaders."),
    ("SurvivalArea_House1", 8, 4, "PSYCHIC_M", "I can feel the tremors through the legs of my chair. Is Buck still on Stark Mountain?"),
    ("SurvivalArea_House2", 3, 3, "HIKER", "Surf across Route 226. On the far shore turn north for the mountain or east for the desert."),
    (CLUB, 5, 3, "HORIZON_ROARK", "ROARK: See the shiny black grains on my boots? The lava cooled so fast it turned to glass."),
    (CLUB, 1, 6, "HORIZON_GARDENIA", "GARDENIA: Even here a seed will sprout in a crack in the stone. I check on it between matches."),
    (RESORT, 14, 22, "BEAUTY", "See the villa across the pond? Its owner collects books from every region."),
    ("ResortArea_House", 1, 4, "OLD_MAN", "I cast my line into this pond for years. Then a Magikarp jumped right into my lap."),
    ("ResortArea_RibbonSyndicate_F1", 8, 6, "BEAUTY", "Welcome to the Ribbon Syndicate! Upstairs we help partners unwind after a Contest."),
    ("ResortArea_RibbonSyndicate_F2", 8, 6, "WOMAN_4", "A Ribbon can get creased on a long trip. A little steam and it's ready for the stage again."),
    ("ResortArea_Villa", 3, 4, "GENTLEMAN", "A visitor from Hoenn left me a field guide. Look at the pressed flowers between the pages!"),
    ("Route225_Access", 3, 6, "MAN_4", "Keep north past the little house, then head east to the Survival Area."),
    ("Route225_House", 6, 5, "HIKER", "My boots are drying by the door. The grass on this route stays wet past noon."),
    ("Route226_Access", 3, 4, "HIKER", "Shake the sand out of your shoes here. It gets into the seams and rubs your feet raw."),
    ("Route226_House", 6, 4, "GENTLEMAN", "I learned to say hello in six languages. My Psyduck answers them all the same way."),
    ("Route227_House", 1, 4, "OLD_WOMAN", "The ash gets in your eyes. Follow the raised walkways north and keep a hand on the rail."),
    ("Route228_House1", 6, 4, "OLD_MAN", "A stone from space landed here once. A boy with blue hair came looking for it."),
    ("Route228_House2", 1, 2, "GENTLEMAN", "When the sand settles you can see the green treetops of Route 229 to the south."),
    (STARK, 13, 24, "HIKER", "Buck went into the cave. His grandpa says the Magma Stone keeps the whole mountain quiet."),
    (WEST, 31, 74, "HIKER", "The two galleries meet in several places. Take the eastern gallery north, then cross back west at the top."),
)
SIGNS = (
    ("Route224", 37, 12, "WhiteRock", "A message is carved into the white rock.\nTo all who walked beside me, thank you."),
    ("Route224", 38, 12, "WhiteRock", None),
    (SURVIVAL, 6, 17, "ClubSign", "SURVIVAL AREA\nBattleground and mountain rescue post"),
    ("Route225", 22, 10, "Trail", "ROUTE 225\nEast to the Survival Area"),
    ("Route226", 88, 10, "Fork", "ROUTE 226\nNorth to Stark Mountain. East to Route 228."),
    ("Route227", 27, 55, "Ash", "ROUTE 227\nVolcanic ash ahead. Cross the raised planks on foot."),
    ("Route228", 18, 83, "Sand", "ROUTE 228\nSouth to Route 229 and the Resort Area"),
    ("Route229", 36, 17, "Coast", "ROUTE 229\nWest to the Fight Area. South to the Resort Area."),
    ("Route230", 6, 14, "Sea", "ROUTE 230\nSurf east to Route 229."),
)
QUEST_TEXT = {
    "Locked": "Only Sinnoh League Champions may sail to the Battle Zone. Come back after you beat Cynthia!",
    "Sail": "Ready to sail to the Fight Area?",
    "Homeward": "Sail back to Snowpoint City?",
    "Frontier": "The World Championship takes place at Horizon World Stadium. Ask a League envoy about the trip.",
    "Buck": "BUCK: I'm Buck, Flint's little brother. Feel Stark Mountain shaking?\nI'm going after the Magma Stone! Meet me in the chamber at the far north end.",
    "Stone": "BUCK: I lifted the Magma Stone and the whole wall moved! Meet me at Grandpa's Battleground in the Survival Area.",
    "Hint": "My grandson Buck went to Stark Mountain. Look for him in the chamber at the north end of the caves.",
    "AskBuck": "Buck came running in with the Magma Stone. I told him to put it back right away. Go ask him how it went.",
    "ReturnStone": "BUCK: Grandpa says I woke Heatran! I put the Magma Stone back. Go to the same chamber on Stark Mountain. Heatran's there!",
    "BuckAwake": "BUCK: I put the stone back, but Heatran's still awake! You can find it in the same chamber.",
    "BuckCaught": "BUCK: You caught Heatran! Wait till I tell my big brother who finally quieted that mountain!",
    "AwakeHeatran": "Buck returned the Magma Stone. Heatran is waiting in the deepest chamber of Stark Mountain.",
    "QuietMountain": "My cups finally stopped rattling. Buck says Heatran found a partner it trusts.",
}


def quests(d):
    for name, value in QUEST_TEXT.items():
        d.text(PREFIX+name+"Text", value)
    return f"""HorizonM94_Boat::
    lock
    faceplayer
{base.story(203)}    goto_if_eq VAR_RESULT, FALSE, HorizonM94_Refuse
    msgbox HorizonM94_SailText, MSGBOX_YESNO
    goto_if_eq VAR_RESULT, NO, HorizonM94_Finish
    warp MAP_SINNOH_FIGHT_AREA, 255, 16, 19
    waitstate
    goto HorizonM94_Finish
HorizonM94_Refuse:
    msgbox HorizonM94_LockedText, MSGBOX_DEFAULT
    goto HorizonM94_Finish
HorizonM94_Back::
    lock
    faceplayer
    msgbox HorizonM94_HomewardText, MSGBOX_YESNO
    goto_if_eq VAR_RESULT, NO, HorizonM94_Finish
    warp MAP_SINNOH_SNOWPOINT_CITY, 255, 6, 56
    waitstate
    goto HorizonM94_Finish
HorizonM94_Frontier::
    msgbox HorizonM94_FrontierText, MSGBOX_NPC
    end
HorizonM94_Buck::
    lock
    faceplayer
    msgbox HorizonM94_BuckText, MSGBOX_DEFAULT
    removeobject VAR_LAST_TALKED
    goto HorizonM94_Finish
HorizonM94_Stone::
    lock
    faceplayer
    msgbox HorizonM94_StoneText, MSGBOX_DEFAULT
    setflag FLAG_HORIZON_M94_MET_BUCK
    removeobject VAR_LAST_TALKED
    goto HorizonM94_Finish
HorizonM94_ClubEntry::
    setflag FLAG_HORIZON_M94_HIDE_BUCK
    goto_if_unset FLAG_HORIZON_M94_STONE, HorizonM94_ClubReady
    clearflag FLAG_HORIZON_M94_HIDE_BUCK
HorizonM94_ClubReady:
    return
HorizonM94_ClubBuck::
    lock
    faceplayer
    goto_if_set FLAG_HORIZON_HEATRAN_CAUGHT, HorizonM94_BuckCaught
    goto_if_set FLAG_HORIZON_M94_RETURNED, HorizonM94_BuckAwake
    msgbox HorizonM94_ReturnStoneText, MSGBOX_DEFAULT
    setflag FLAG_HORIZON_M94_RETURNED
    goto HorizonM94_Finish
HorizonM94_BuckAwake:
    msgbox HorizonM94_BuckAwakeText, MSGBOX_DEFAULT
    goto HorizonM94_Finish
HorizonM94_BuckCaught:
    msgbox HorizonM94_BuckCaughtText, MSGBOX_DEFAULT
    goto HorizonM94_Finish
HorizonM94_Grandpa::
    lock
    faceplayer
    goto_if_set FLAG_HORIZON_HEATRAN_CAUGHT, HorizonM94_Peace
    goto_if_set FLAG_HORIZON_M94_RETURNED, HorizonM94_Crater
    goto_if_unset FLAG_HORIZON_M94_STONE, HorizonM94_FindBuck
    msgbox HorizonM94_AskBuckText, MSGBOX_DEFAULT
    goto HorizonM94_Finish
HorizonM94_FindBuck:
    msgbox HorizonM94_HintText, MSGBOX_DEFAULT
    goto HorizonM94_Finish
HorizonM94_Crater:
    msgbox HorizonM94_AwakeHeatranText, MSGBOX_DEFAULT
    goto HorizonM94_Finish
HorizonM94_Peace:
    msgbox HorizonM94_QuietMountainText, MSGBOX_DEFAULT
HorizonM94_Finish:
    release
    end
"""


def trainers(tree, d, actor):
    path = tree / "include/horizon_gba_trainer_ids.h"
    data = path.read_text()
    taken = {int(i) for i in re.findall(r"^#define TRAINER_\w+\s+(\d+)\b",
             data + (tree / "include/constants/opponents.h").read_text(), re.M)}
    first, last, reserved = (int(re.search(rf"TRAINER_HORIZON_SINNOH_{key}\s+(\d+)", data)[1])
                             for key in ("FIRST", "LAST", "BARRY_LEGACY_SLOT"))
    parties, definitions = [], []
    for row in TRAINERS:
        tid, n, _, _, x, y, _ = row
        if tid in taken or not first <= tid <= last or tid-first+1 == reserved:
            raise ValueError(f"Trainer {tid} already allocated or outside Sinnoh")
        taken.add(tid)
        label = PREFIX + f"Trainer{tid}"
        gfx, party = living.register_trainer(d, label, row)
        parties.append(party)
        definitions.append(f"#define {living.trainer_name(tid)} {tid}")
        # A-button challenges leave both directions of the postgame loop optional.
        actor(n, x, y, gfx, label)
    append(path, "#ifdef HORIZON_M5_WORLD\n" + "\n".join(definitions) + "\n#endif")
    for path in (tree / "src/data/trainers.party", tree / "test/battle/trainer_control.party"):
        if path.is_file():
            append(path, "\n\n".join(parties))


def install(tree, palette_budget):
    donor = morti._locate_morti_donor_repo(morti._REPO_ROOT)
    paths = ["data/layouts/layouts.json", *(f"data/layouts/{n}" for n in MAPS),
             *(f"data/maps/{n}/map.json" for n in MAPS)]
    with tempfile.TemporaryDirectory(prefix="horizon-zone-") as work:
        archive = morti.extract_morti_archive(donor, morti.MORTI_COMMIT, Path(work), paths)
        return install_archived(tree, archive, palette_budget)


def install_archived(tree, donor, palette_budget):
    from .world_championship_m5 import sign
    rooms = {n: read(tree / "data/maps" / header(n) / "map.json") for n in TOUCHED}
    sources = {n: read(donor / "data/maps" / n / "map.json") for n in MAPS}
    data = base.import_layouts(tree, donor, rooms, MAPS, FIRST_MAP)
    connect(rooms, sources)
    layouts = {l["id"]: l for l in data["layouts"] if "id" in l}
    floor = {n: adapt_floor(tree, n, layouts[rooms[n]["layout"]]) for n in MAPS}
    route = tree / layouts[rooms["Route224"]["layout"]]["blockdata_filepath"]
    cells = morti._read_u16_grid(route, 64, 94)
    for (x, y), tile in zip(((37, 11), (38, 11), (37, 12), (38, 12)), white_rock(tree)):
        cells[y*64+x] = tile
    morti._write_u16_grid(route, cells)
    pier = tree / layouts[rooms[CITY]["layout"]]["blockdata_filepath"]
    cells = morti._read_u16_grid(pier, 34, 68)
    cells[58*34+7] = 0x0403
    morti._write_u16_grid(pier, cells)
    wild(tree)
    d = Dialogue(tree)
    board = d.message(PREFIX+"FerrySign", "CHAMPION FERRY\nBattle Zone service to the Fight Area", "SIGN")
    rooms[CITY]["bg_events"].append(dict(sign(7, 58, board), player_facing_dir="BG_EVENT_PLAYER_FACING_SOUTH"))
    scripts = [quests(d), base.battle_script(HEATRAN, d)]
    heals_path = tree / "src/data/heal_locations.json"
    heals = read(heals_path)

    def actor(n, x, y, gfx, script, **kwargs):
        v = floor[n](x, y) if n in floor else 0x3000
        if v & 0xC00 or any((o["x"], o["y"]) == (x, y) for o in rooms[n]["object_events"]+rooms[n]["warp_events"]):
            raise ValueError(f"{n}: invalid {script} tile {x,y}")
        a = dict(object_event(x, y, gfx, script), elevation=v >> 12 or 3, **kwargs)
        rooms[n]["object_events"].append(a)
        return len(rooms[n]["object_events"])

    append(tree / "include/horizon_m85_sinnoh_objects.h",
           f"    case {map_id(CITY)}: return {len(rooms[CITY]['object_events'])};")
    actor(CITY, 6, 57, "SAILOR", PREFIX+"Boat", movement_type="MOVEMENT_TYPE_FACE_UP")
    actor(FIGHT, 15, 19, "SAILOR", PREFIX+"Back", movement_type="MOVEMENT_TYPE_FACE_RIGHT")
    actor(GATE, 4, 3, "LINK_RECEPTIONIST", PREFIX+"Frontier")
    actor(FIRST, 16, 27, "HORIZON_BUCK", PREFIX+"Buck", flag=FLAGS[0x3022])
    actor(CHAMBER, 5, 7, "HORIZON_BUCK", PREFIX+"Stone", flag=FLAGS[0x3023])
    actor(CLUB, 9, 3, "OLD_MAN", PREFIX+"Grandpa")
    actor(CLUB, 7, 6, "HORIZON_BUCK", PREFIX+"ClubBuck", flag=FLAGS[0x301C])
    lid = actor(CHAMBER, *HEATRAN.position, HEATRAN.graphics, HEATRAN.script, flag=HEATRAN.object_flag)
    heatran = dict(map=map_id(CHAMBER), position=HEATRAN.position, local_id=lid, tier=HEATRAN.tier,
                   permanent_flag=HEATRAN.receipt, object_flag=HEATRAN.hide, script=HEATRAN.script)
    for n, x, y, gfx, text in RESIDENTS:
        actor(n, x, y, gfx, d.message(PREFIX+n+f"_{x}_{y}", text, "NPC"))
    for n, x, y, key, text in SIGNS:
        label = PREFIX+key
        if text:
            d.message(label, text, "SIGN")
        rooms[n]["bg_events"].append(sign(x, y, label))
    trainers(tree, d, actor)
    pickups = []
    for i, (n, pos, item) in enumerate(PICKUPS, 0x3025):
        label = PREFIX+item
        lid = actor(n, *pos, "ITEM_BALL", label, flag=FLAGS[i])
        scripts.append(f"{label}::\n\tfinditem ITEM_{item}\n\tend\n")
        pickups.append(dict(map=map_id(n), position=pos, local_id=lid, item=item, script=label, flag=i))
    for n in MOUNTAIN[1:]:
        slot = 0x10
        for o in sources[n]["object_events"]:
            gfx = o["graphics_id"].removeprefix("OBJ_EVENT_GFX_")
            if gfx not in ("PUSHABLE_BOULDER", "BREAKABLE_ROCK"):
                continue
            p = o["x"], o["y"]
            # Keep all obstacles, but move three out of single-tile choke points.
            # Both directions must work even before any Strength pushes or smashes.
            if n == FIRST:
                p = {(24, 14): (28, 8), (15, 10): (25, 7), (8, 12): (6, 12)}.get(p, p)
            if n == WEST and p == (29, 13):  # Donor boulder embedded in solid rock.
                p = (32, 77)
            script = "EventScript_RockSmash" if gfx == "BREAKABLE_ROCK" else "EventScript_StrengthBoulder"
            actor(n, *p, gfx, script, flag=f"FLAG_TEMP_{slot:X}")
            slot += 1
    for n, room in rooms.items():
        folder = tree / "data/maps" / header(n)
        folder.mkdir(parents=True, exist_ok=True)
        if n in MAPS:
            path = folder / "scripts.inc"
            body = header(n)+"_MapScripts::\n\t.byte 0\n"
            if n in CENTERS:
                actor(n, 7, 2, "NURSE", "HorizonSinnoh_Nurse")
                heal = "HEAL_LOCATION_SINNOH_"+section(n)
                heals["heal_locations"].append(dict(id=heal, map=map_id(n), x=7, y=4, respawn_map=map_id(n),
                                                    respawn_npc="1", respawn_x=7, respawn_y=4))
                body = (header(n)+"_MapScripts::\n\tmap_script MAP_SCRIPT_ON_RESUME, CableClub_OnResume\n"
                        f"\tmap_script MAP_SCRIPT_ON_TRANSITION, {header(n)}_Heal\n\t.byte 0\n"
                        f"{header(n)}_Heal::\n\tsetrespawn {heal}\n\tend\n")
            elif n.endswith("_2F"):
                actor(n, 2, 2, "LINK_RECEPTIONIST", living.reception(d, n, 1))
            elif n.endswith("_Mart"):
                actor(n, 1, 3, "MART_EMPLOYEE", "HorizonSinnoh_Mart", movement_type="MOVEMENT_TYPE_FACE_RIGHT")
            path.write_text(body)
            if n == CLUB:
                base.add_transition(path, header(n), [PREFIX+"ClubEntry"], milestone="M94")
            if n == CHAMBER:
                base.add_transition(path, header(n), [HEATRAN.script+"_OnEntry"], milestone="M94")
        write_json(folder / "map.json", room)
    if len(heals["heal_locations"]) > 255:
        raise ValueError("Heal index overflow")
    write_json(heals_path, heals)
    target = "data/scripts/horizon_m94b.inc"
    (tree / target).write_text("\t.ifdef HorizonM5Enabled\n"+"\n".join(scripts+d.scripts)+"\n\t.endif\n")
    append(tree / "data/event_scripts.s", "\t.ifdef HorizonM5Enabled\n" + "\n".join(
        f'\t.include "data/maps/{header(n)}/scripts.inc"' for n in MAPS) + f'\n\t.include "{target}"\n\t.endif')
    palettes = palette_budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError("M9.4b palette overflow")
    return dict(map_count=len(MAPS), maps={map_id(n): FIRST_MAP+i for i, n in enumerate(MAPS)},
                touched=[map_id(n) for n in TOUCHED], morti_commit=morti.MORTI_COMMIT,
                warp_count=sum(len(rooms[n]["warp_events"]) for n in MAPS)+1, flag_ids=list(FLAGS),
                encounters={"Heatran": heatran}, pickups=pickups, obj_palettes=palettes,
                text_labels=sorted(d.texts), max_line_px=d.max_width)
