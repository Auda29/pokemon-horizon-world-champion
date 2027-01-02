"""Install the M5 Stadium and add envoys to the existing regional maps."""

from collections import Counter, deque
import json
from hashlib import sha256
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path
from struct import iter_unpack, pack, unpack, unpack_from

try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None

from .m3 import link_frlg_objects, object_event
from . import props_m5, region_charts_m5, regional_dialogue_m5, regional_services_m5, story_statics_m5, world_consistency_m5
from .formats import narc_members
from .hoenn_legendaries_m5 import install as install_hoenn_legendaries
from .regional_bgm_m5 import install as install_regional_bgm
from .johto_hns_m5 import convert_johto_hns
from .visual_cohesion_m5 import ROWAN_DEBRIEF, convert as install_visual_cohesion
from .kanto_home_m5 import install as install_kanto_home
from .opening_m8_m5 import install as install_opening
from .kanto_living_m5 import install as install_kanto_living
from .kanto_legendaries_m5 import install as install_kanto_legendaries
from .kanto_story_m5 import install as install_kanto_story
from .johto_living_m5 import install as install_johto_living
from .johto_story_m5 import install as install_johto_story
from .intercepts_m5 import install as install_intercepts
from .johto_m92_expansion import install as install_johto_m92
from .johto_m93_legendaries import install as install_johto_m93
from .title_m8_m5 import install as install_title
from .intro_m21_m5 import install as install_intro
from .career_card_m5 import install as install_career_card
from .l10n_fonts_m5 import install_german_quote
from .l10n_species_m5 import install as install_alt_species_names
from .kanto_polish_m5 import convert as polish_kanto
from .pilot import append, write_json
from .sinnoh_fidelity_m5 import MUD_LAND_PATHS
from .sinnoh_actors_m5 import convert as polish_sinnoh_actors
from .sinnoh_morti_m5 import convert_sinnoh_morti
from .sinnoh_m94b_battlezone import install as install_battle_zone
from .sinnoh_m94_expansion import install as install_sinnoh_m94
from .sinnoh_living_m5 import install as install_sinnoh_living
from .sinnoh_story_m5 import install as install_sinnoh_story

CYNTHIA_DONOR_PATHS = (
    "res/trainers/classes/champion_cynthia/front_scan.png",
    "res/graphics/field_sprites/npc/cynthia.png",
)
# Model numbers are tied to the named actors in the locked zone_event files.
HEARTGOLD_OVERWORLD = {
    "falkner": 146,  # 131_T22GYM0101, SPRITE_GSLEADER1
    "bugsy": 147,  # 173_T23GYM0102
    "whitney": 148,  # 133_T25GYM0101
    "morty": 149,  # 077_T27GYM0101
    "chuck": 150,  # 135_T24GYM0101
    "jasmine": 151,  # 134_T26GYM0101
    "pryce": 152,  # 136_T28GYM0101
    "clair": 153,  # 137_T30GYM0101
    "will": 154,  # 272_T10R0201, SPRITE_GSBIGFOUR1
    "karen": 157,  # 275_T10R0501, SPRITE_GSBIGFOUR4
    "silver": 58,  # 151_D15R0103, SPRITE_GSRIVEL
    "elm": 54,  # 058_T20R0101, SPRITE_DOCTOR
    "ariana": 175,  # 182_D23R0105, SPRITE_RKANBUW
    "archer": 176,  # 183_D23R0106, SPRITE_RKANBUM
    "proton": 245,  # 170_D26R0102, SPRITE_RKANBUM3
    "petrel": 244,  # 235_D35R0104, SPRITE_RKANBUM2
    "janine": 166,  # 433_T08GYM0101, SPRITE_GSLEADER13
    "elder_li": 227,  # 151_D15R0103, SPRITE_CHOUROU
    "eusine": 187,  # 204_D18R0102 and 072_T24, MMODEL_MINAKI
}
PLATINUM_OVERWORLD = {
    **{name: name for name in (
        "roark", "gardenia", "fantina", "maylene", "byron", "candice", "volkner",
        "aaron", "bertha", "flint", "lucian", "barry", "riley", "cheryl",
        "cyrus", "mars", "jupiter", "saturn")},
    "wake": "crasher_wake", "rowan": "prof_rowan", "sinnoh_jasmine": "jasmine",
    "galactic_grunt_m": "grunt_m", "galactic_grunt_f": "grunt_f",
    "looker": "looker", "buck": "buck",
}
# These actors are placed by the later story passes, after the base map conversion.
STORY_SPRITES = {
    "eusine": (("Johto_BurnedTower_B1F", "HorizonM84b_Eusine"), ("Johto_CianwoodCity", "HorizonM93_Eusine")),
    "buck": (("Sinnoh_StarkMountain_Room1", "HorizonM94_Buck"), ("Sinnoh_StarkMountain_Room3", "HorizonM94_Stone"),
             ("Sinnoh_SurvivalArea_Battleground", "HorizonM94_ClubBuck")),
}
HEARTGOLD_OVERWORLD_PATH = "files/data/mmodel/mmodel/mmodel_{:08d}.NSBTX"
PLATINUM_OVERWORLD_PATH = "res/graphics/field_sprites/npc/{}.png"
HEARTGOLD_DONOR_PATHS = (
    "files/a/0/5/8",
    "src/data/map_headers.h",
    "include/constants/maps.h",
    "files/a/0/6/5",
    "files/fielddata/mapmatrix/map_matrix/map_matrix_0132_D39R0101.bin",
    "files/fielddata/mapmatrix/map_matrix/map_matrix_0133_D39R0102.bin",
    "files/fielddata/mapmatrix/map_matrix/map_matrix_0134_D39R0103.bin",
) + tuple(
    HEARTGOLD_OVERWORLD_PATH.format(index) for index in HEARTGOLD_OVERWORLD.values())
HEARTGOLD_PORTRAITS = {
    "falkner": 66, "bugsy": 67, "whitney": 70, "morty": 72,
    "pryce": 73, "jasmine": 74, "chuck": 75, "clair": 76,
    "will": 87, "karen": 88, "silver": 23, "janine": 106,
    "ariana": 114, "archer": 116, "proton": 117, "petrel": 118,
}
PLATINUM_PORTRAITS = {
    **{name: "leader_" + name for name in (
        "roark", "gardenia", "fantina", "maylene", "wake", "byron", "candice", "volkner")},
    **{name: "elite_four_" + name for name in ("aaron", "bertha", "flint", "lucian")},
    "barry": "rival", "cyrus": "galactic_boss",
    **{name: "commander_" + name for name in ("mars", "jupiter", "saturn")},
    "galactic_grunt_m": "galactic_grunt_male", "galactic_grunt_f": "galactic_grunt_female",
}
BARRY_BACK_PATH = "res/trainers/classes/rival/back.png"
# Kanto starts at frame 0, then throws with frames 1,2,3,4,0.
BARRY_BACK_FRAMES = (0, 1, 2, 3, 5)
DONOR_PATHS = CYNTHIA_DONOR_PATHS + (BARRY_BACK_PATH,) + MUD_LAND_PATHS + tuple(
    f"res/trainers/classes/{name}/front.png" for name in PLATINUM_PORTRAITS.values()) + tuple(
    PLATINUM_OVERWORLD_PATH.format(name) for name in PLATINUM_OVERWORLD.values())
# Platinum stores N, S, W, E in four-frame groups (stand, step, stand, step).
# Emerald's sAnimTable_Standard expects S/N/W idle, then S/N/W step pairs.
CYNTHIA_FRAMES = (4, 0, 8, 5, 7, 1, 3, 9, 11)

GROUP = 0x53
ROOMS = ("Lobby", "Quarterfinal", "Semifinal", "Final", "GrandFinal", "HallOfChampions", "Plaza")
MAP_IDS = tuple("MAP_HORIZON_WORLD_STADIUM_" + suffix for suffix in (
    "LOBBY", "QUARTERFINAL", "SEMIFINAL", "FINAL", "GRAND_FINAL", "HALL_OF_CHAMPIONS", "PLAZA",
))
PLAZA_PIER = (14, 24)
PLAZA_DOOR = (14, 12)
PLAZA_PLAQUE = (14, 17)
PLAZA_SHIP = (20, 25)
PLAZA_ACTORS = (
    (12, 24, "SAILOR", "Charter"),
    (9, 17, "CAMPER", "PlazaJohto"),
    (19, 17, "PICNICKER", "PlazaKanto"),
    (8, 14, "EXPERT_M", "PlazaHoenn"),
    (20, 14, "BEAUTY", "PlazaSinnoh"),
)
LOBBY_ENTRY = (8, 10)
HEAL = "HEAL_LOCATION_HORIZON_WORLD_STADIUM"
STADIUM = "MAPSEC_HORIZON_WORLD_STADIUM"
HALL = "MAPSEC_HORIZON_HALL_OF_CHAMPIONS"
ENVOYS = (
    ("Johto_OlivineHarbor", (24, 23), (24, 24), (16, 15)),
    ("Kanto_VermilionCity_HarborGate", (5, 7), (5, 8), (3, 9)),
    ("SlateportCity_Harbor", (14, 12), (14, 13), (11, 14)),
    ("Sinnoh_CANALAVE_HARBOR", (9, 10), (10, 10), (10, 4)),
    ("Johto_IndigoPlateau_PokemonCenter_1F", (8, 21), (8, 22), (11, 25)),
)
LOBBY_ACTORS = (
    (3, 2, "NURSE", "Nurse"),
    (14, 2, "MART_EMPLOYEE", "Mart"),
    (8, 3, "MAN_3", "Registrar"),
    (3, 6, "EXPERT_M", "Reminder"),
    (5, 8, "BLACK_BELT", "LeftTutor"),
    (11, 8, "EXPERT_F", "RightTutor"),
    (12, 9, "SAILOR", "Charter"),
)
ARENAS = (
    ("GLACIAS_ROOM", "STEVEN", "BLUE"),
    ("DRAKES_ROOM", "LANCE", "WALLACE"),
    ("PHOEBES_ROOM", "CYNTHIA"),
    ("CHAMPIONS_ROOM", "RED"),
)
ARENA_SCENES = ("GLACIA", "DRAKE", "PHOEBE", "FRONTIER")
ROOM_MUSIC = ("EVER_GRANDE", "VICTORY_ROAD", "RG_VICTORY_ROAD", "ENCOUNTER_ELITE_FOUR",
              "ENCOUNTER_CHAMPION", "HALL_OF_FAME", "EVER_GRANDE")
PROFESSORS = (
    ("Oak", "PROF_OAK", 4, 6, r"OAK: I can hear Pallet Town from here!\nGo on, they're waiting for you.",
     r"OAK: I still see you in my lab,\nreaching for that first Poké Ball.\pYou chose {STR_VAR_1}. Today,\nwe choose you as World Champion!",
     r"OAK: {PLAYER}! Every child in\nPallet wants to follow you now!"),
    ("Elm", "HORIZON_ELM", 10, 6, r"ELM: My hands are shaking!\nJust like back in New Bark!",
     r"ELM: I wrote down the day you\nchose {STR_VAR_1}. Look!\pThere's room for one more note.\nWorld Champion, {PLAYER}!",
     r"ELM: {PLAYER}! New Bark stayed\nup all night to cheer you on!"),
    ("Birch", "PROF_BIRCH", 4, 8, r"BIRCH: Made it from Littleroot!\nI even put on clean boots!",
     r"BIRCH: Remember that tall grass?\nYou chose {STR_VAR_1} to help me.\pMy rescuer, the World Champion!\nHow's that for a field report?",
     r"BIRCH: {PLAYER}! I heard the roar\nfrom Route 101! Well done!"),
    ("Rowan", "HORIZON_ROWAN", 10, 8, r"ROWAN: All of Sandgem is listening.\nTake your time. This is your hour.",
     r"ROWAN: You chose {STR_VAR_1}.\nI wondered how you would grow.\pNow I have my answer.\nWell done, World Champion.",
     r"ROWAN: {PLAYER}, I raised a toast\nto you in Sandgem. A worthy win."),
)
FIRST_CHALLENGE_INTROS = {
    "STEVEN": r"STEVEN: Even a diamond has a flaw.\nLet's see if I can find yours.",
    "BLUE": r"BLUE: Hear that? They're calling\nmy name! Better give them a show!",
    "LANCE": r"LANCE: At Indigo I was the judge.\nToday we both stand trial!",
    "WALLACE": r"WALLACE: Hush... That single beat\nbefore the curtain rises is mine!",
    "CYNTHIA": r"CYNTHIA: No ruins, no legends.\nJust us. I've looked forward to this.",
    "RED": r"RED: ...",
}
DEFENSE_INTROS = {
    "STEVEN": r"STEVEN: I went back to Granite Cave.\nCare to see what I unearthed?",
    "BLUE": r"BLUE: I watched the replay till dawn.\nTry that switch again. I dare you!",
    "LANCE": r"LANCE: Since your victory, my dragons\nhave trained for this one match.",
    "WALLACE": r"WALLACE: The house is full again.\nShall we give them a new ending?",
    "CYNTHIA": r"CYNTHIA: I saw your team's portrait.\nI wonder who'll be in the next one.",
    "RED": r"RED: ...\n...",
}
CONTENDER_DEFEATS = {
    "STEVEN": r"I didn't see that opening.",
    "BLUE": r"Ah, I switched a turn too late!",
    "LANCE": r"My dragons gave you their best.",
    "WALLACE": r"I lost the rhythm. You kept yours.",
    "CYNTHIA": r"I had no answer for that last turn.",
    "RED": r"... ...",
}
CONTENDER_RESPECT = {
    "STEVEN": r"STEVEN: That sparkle in their eyes...\nI could search a lifetime for that.",
    "BLUE": r"BLUE: Hey! Save that grin for Red.\nYou still owe me a rematch!",
    "LANCE": r"LANCE: Hear my dragons calling?\nThey salute you. So do I.",
    "WALLACE": r"WALLACE: Listen to them, {PLAYER}.\nTake a bow. You earned it.",
    "CYNTHIA": r"CYNTHIA: Red hardly says a word.\nWatch his team. They'll tell you.",
    "RED": r"Red nods and steps aside.",
}
DEFENSE_RESPECT = {
    "STEVEN": r"STEVEN: A new facet to your style!\nI see the title suits you.",
    "BLUE": r"BLUE: You knew I'd seen the replay?!\nHeh. That's our Champ.",
    "LANCE": r"LANCE: We came to claim your title.\nWe leave with a lesson instead.",
    "WALLACE": r"WALLACE: An encore worthy of a crown!\nYou had me applauding, too.",
    "CYNTHIA": r"CYNTHIA: That portrait can wait.\nGo give Red a battle to remember.",
    "RED": r"Red gives a small nod. This time,\nthere's a hint of a smile.",
}
ARENA_REVISITS = (
    r"Quarterfinal complete.\nThe stairs lead to the semifinal.",
    r"Semifinal complete.\nThe next battle decides who faces RED.",
    r"Final complete.\nRED is waiting in the next room.",
    r"Grand final complete.\nThe Hall attendant is expecting you.",
)
ENVOY_GREETINGS = (
    r"We set out past the lighthouse.",
    r"I saved you a berth by the rail.",
    r"Look for the flags off the pier.",
    r"We'll beat the lock at dusk.",
    r"The harbor crew has your name.",
)

TUTORS = (
    ("ICE_PUNCH", "FIRE_PUNCH", "THUNDER_PUNCH", "SWORDS_DANCE", "ROCK_SLIDE",
     "BODY_SLAM", "THUNDER_WAVE", "SOFT_BOILED"),
    ("SEISMIC_TOSS", "COUNTER", "ENDURE", "ICY_WIND", "KNOCK_OFF",
     "SUPERPOWER", "EARTH_POWER", "SIGNAL_BEAM"),
)
MART_ITEMS = (
    "LEFTOVERS", "LIFE_ORB", "CHOICE_BAND", "CHOICE_SPECS", "CHOICE_SCARF", "FOCUS_SASH",
    "LUM_BERRY", "SITRUS_BERRY", "EXPERT_BELT", "MUSCLE_BAND", "WISE_GLASSES",
    "LIGHT_CLAY", "DAMP_ROCK", "FLAME_ORB", "BLACK_SLUDGE", "YACHE_BERRY", "WHITE_HERB",
    "FULL_RESTORE", "MAX_POTION", "REVIVE", "HYPER_POTION", "MAX_ETHER", "ULTRA_BALL",
)
KANTO_GYM_PORTRAITS = {
    "BROCK": "Leader Brock Frlg",
    "MISTY": "Leader Misty Frlg",
    "LT_SURGE": "Leader Lt Surge Frlg",
    "ERIKA": "Leader Erika Frlg",
    "JANINE": "Horizon Janine",
    "SABRINA": "Leader Sabrina Frlg",
    "BLAINE": "Leader Blaine Frlg",
    "BLUE": "Champion Rival Frlg",
}
REGIONAL_PORTRAITS = {
    f"TRAINER_HORIZON_KANTO_{gym}{suffix}": pic
    for gym, pic in KANTO_GYM_PORTRAITS.items()
    for suffix in ("", "_REMATCH")
} | {
    "TRAINER_HORIZON_KANTO_MENTOR": KANTO_GYM_PORTRAITS["BLUE"],
    "TRAINER_HORIZON_KANTO_RED": "Red",
    "TRAINER_KOGA": "Leader Koga Frlg",
    "TRAINER_BRUNO": "Elite Four Bruno Frlg",
    "TRAINER_LANCE": "Elite Four Lance Frlg",
    **{f"TRAINER_{name.upper()}": "Horizon " + name.title() for name in (
        "falkner", "bugsy", "whitney", "morty", "chuck", "pryce", "clair",
        "will", "karen", "silver", "proton", "petrel", "ariana", "archer")},
    "TRAINER_HORIZON_JASMINE": "Horizon Jasmine",
    **{f"TRAINER_HORIZON_KANTO_{slot}": "Horizon " + name for slot, name in (
        ("MOON", "Proton"), ("HIDEOUT", "Petrel"), ("SILPH", "Ariana"))},
    **{f"TRAINER_HORIZON_SINNOH_{name.upper()}": "Horizon " + name.title()
       for name in ("roark", "gardenia", "fantina", "maylene", "wake", "byron", "candice", "volkner",
                    "aaron", "bertha", "flint", "lucian", "cynthia")},
    "TRAINER_HORIZON_BARRY": "Horizon Barry",
    **{f"TRAINER_HORIZON_SINNOH_BARRY_{suffix}": "Horizon Barry"
       for suffix in ("203", "HEARTHOME", "PASTORIA", "CANALAVE", "LEAGUE")},
    **{f"TRAINER_HORIZON_SINNOH_{name}_{battle}": "Horizon " + name.title()
       for name, battles in (
           ("MARS", ("WINDWORKS", "VERITY", "SPEAR")), ("JUPITER", ("ETERNA", "SPEAR")),
           ("SATURN", ("VALOR", "HQ")), ("CYRUS", ("CELESTIC", "HQ", "DISTORTION")))
       for battle in battles},
    **{f"TRAINER_HORIZON_SINNOH_STORY_{slot}": "Horizon Galactic Grunt " + gender
       for slot, gender in zip(range(1936, 1946), ("M",) * 9 + ("F",), strict=True)},
}
PARTNER_PORTRAITS = {"PARTNER_HORIZON_BARRY": "Horizon Barry"}
REGIONAL_CLASSES = {
    "Champion Rival Frlg": "Leader",
    "Horizon Barry": "Rival",
    "Horizon Silver": "Rival",
    **{f"Horizon {name}": "Executive" for name in ("Archer", "Ariana", "Petrel", "Proton")},
    **{f"Horizon {name}": "Commander" for name in ("Mars", "Jupiter", "Saturn")},
    **{f"Horizon Galactic Grunt {gender}": "Galactic" for gender in ("M", "F")},
    "Horizon Cyrus": "Boss",
}
FRLG_OVERWORLD = ("Giovanni", "Lance", "Blue", "Brock", "Misty", "LtSurge", "Erika", "Sabrina", "Blaine", "Koga", "Bruno")
REGIONAL_OBJECT_GRAPHICS = {
    (map_name + "_Frlg", "HorizonKanto_" + script): "OBJ_EVENT_GFX_" + gfx
    for map_name, script, gfx in (
        ("PewterCity_Gym", "Brock", "BROCK"), ("CeruleanCity_Gym", "Misty", "MISTY"),
        ("VermilionCity_Gym", "Surge", "LT_SURGE"), ("CeladonCity_Gym", "Erika", "ERIKA"),
        ("FuchsiaCity_Gym", "Janine", "HORIZON_JANINE"), ("SaffronCity_Gym", "Sabrina", "SABRINA"),
        ("SeafoamIslands_B4F", "Blaine", "BLAINE"), ("ViridianCity_Gym", "Blue", "BLUE"),
        ("Route22", "Mentor", "BLUE"), ("MtMoon_B2F", "MoonRocket", "HORIZON_PROTON"),
        ("RocketHideout_B4F", "HideoutBoss", "HORIZON_PETREL"),
        ("SilphCo_11F", "SilphBoss", "HORIZON_ARIANA"),
    )
} | {
    ("PalletTown_ProfessorOaksLab_Frlg", "PalletTown_ProfessorOaksLab_EventScript_ProfOak"): "OBJ_EVENT_GFX_PROF_OAK",
    ("Johto_MtSilverSummit", "HorizonKanto_Red"): "OBJ_EVENT_GFX_RED",
} | {
    ("Johto_" + map_name, "HorizonM2b_" + script): "OBJ_EVENT_GFX_" + gfx
    for map_name, script, gfx in (
        ("VioletCity_Gym", "Falkner", "HORIZON_FALKNER"),
        ("NewBarkTown_ElmsLab", "Elm", "HORIZON_ELM"),
        ("Route30_MrPokemonsHouse", "Oak", "PROF_OAK"),
        ("SproutTower_3F", "ElderLi", "HORIZON_ELDER_LI"),
        ("SproutTower_3F", "TowerSilver", "HORIZON_SILVER"),
    )
} | {
    ("Johto_" + map_name, "HorizonM4_" + script): "OBJ_EVENT_GFX_" + gfx
    for map_name, script, gfx in (
        ("AzaleaTown_GymArena", "Bugsy", "HORIZON_BUGSY"),
        ("GoldenrodCity_Gym", "Whitney", "HORIZON_WHITNEY"),
        ("EcruteakCity_Gym", "Morty", "HORIZON_MORTY"), ("CianwoodCity_Gym", "Chuck", "HORIZON_CHUCK"),
        ("OlivineCity_Gym", "Jasmine", "HORIZON_JASMINE"),
        ("OlivineLighthouse_6F", "Amphy", "HORIZON_JASMINE"),
        ("MahoganyTown_GymLeaderRoom", "Pryce", "HORIZON_PRYCE"),
        ("BlackthornCity_Gym", "Clair", "HORIZON_CLAIR"),
        ("IndigoPlateau_WillRoom", "Will", "HORIZON_WILL"),
        ("IndigoPlateau_KogaRoom", "Koga", "KOGA"), ("IndigoPlateau_BrunoRoom", "Bruno", "BRUNO"),
        ("IndigoPlateau_KarenRoom", "Karen", "HORIZON_KAREN"),
        ("IndigoPlateau_LanceRoom", "Lance", "LANCE"), ("LakeOfRage", "RageLance", "LANCE"),
        ("BurnedTower_1F", "BurnedSilver", "HORIZON_SILVER"),
        ("SlowpokeWell_B1F", "Proton", "HORIZON_PROTON"), ("RocketHQ_B3F", "Petrel", "HORIZON_PETREL"),
        ("RocketHQ_B2F", "Ariana", "HORIZON_ARIANA"), ("RocketHQ_B2F", "Whirlpool", "LANCE"),
        ("RadioTower_ObservationDeck", "Archer", "HORIZON_ARCHER"),
    )
} | {
    ("Sinnoh_" + map_name, "HorizonM3_" + script): "OBJ_EVENT_GFX_HORIZON_" + name
    for map_name, script, name in (
        ("SandgemTown_RowansLab", "Rowan", "ROWAN"), ("LakeVerity", "LakeBarry", "BARRY"),
        ("TwinleafTown_GuestHouse_2F", "TwinleafBarry", "BARRY"),
        ("TwinleafTown_RivalHouse_1F", "TwinleafBarry", "BARRY"),
    )
} | {
    ("Sinnoh_" + map_name, "HorizonSinnoh_" + script): "OBJ_EVENT_GFX_HORIZON_" + name
    for map_name, script, name in (
        ("OREBURGH_CITY_GYM", "LeaderRoark", "ROARK"), ("OREBURGH_MINE_B2F", "MineRoark", "ROARK"),
        ("ETERNA_CITY_GYM", "LeaderGardenia", "GARDENIA"),
        ("HEARTHOME_CITY_GYM_LEADER_ROOM", "LeaderFantina", "FANTINA"),
        ("CONTEST_HALL_LOBBY", "ContestFantina", "FANTINA"),
        ("VEILSTONE_CITY_GYM", "LeaderMaylene", "MAYLENE"), ("PASTORIA_CITY_GYM", "LeaderWake", "WAKE"),
        ("CANALAVE_CITY_GYM", "LeaderByron", "BYRON"), ("SNOWPOINT_CITY_GYM", "LeaderCandice", "CANDICE"),
        ("SUNYSHORE_CITY_GYM_ROOM_3", "LeaderVolkner", "VOLKNER"),
        ("VISTA_LIGHTHOUSE", "LighthouseVolkner", "VOLKNER"),
        *((f"POKEMON_LEAGUE_{name.upper()}_ROOM", "League" + name, name.upper())
          for name in ("Aaron", "Bertha", "Flint", "Lucian")),
        ("SUNYSHORE_CITY", "Flint", "FLINT"),
        ("SUNYSHORE_CITY", "GiftWaterfall", "SINNOH_JASMINE"),
        ("IRON_ISLAND", "GiftStrength", "RILEY"), ("ETERNA_FOREST", "Cheryl", "CHERYL"),
        ("JUBILIFE_CITY", "JubilifeTag", "ROWAN"), ("CANALAVE_LIBRARY_3F", "Library", "ROWAN"),
        ("SandgemTown_RowansLab", "RowanDebrief", "ROWAN"),
        ("ROUTE_203", "Barry203", "BARRY"), ("HEARTHOME_CITY", "BarryHearthome", "BARRY"),
        ("PASTORIA_CITY", "BarryPastoria", "BARRY"), ("CANALAVE_CITY", "BarryCanalave", "BARRY"),
        ("CANALAVE_LIBRARY_3F", "LibraryBarry", "BARRY"), ("LAKE_ACUITY_LOW_WATER", "AcuityBarry", "BARRY"),
        ("SPEAR_PILLAR", "SpearBarry", "BARRY"), ("POKEMON_LEAGUE_NORTH_POKECENTER_1F", "BarryLeague", "BARRY"),
        ("CELESTIC_TOWN_CAVE", "CelesticCyrus", "CYRUS"), ("GALACTIC_HQ_4F", "HQCyrus", "CYRUS"),
        ("DISTORTION_WORLD_B7F", "DistortionCyrus", "CYRUS"), ("VALOR_CAVERN", "ValorSaturn", "SATURN"),
        ("GALACTIC_HQ_CONTROL_ROOM", "HQSaturn", "SATURN"), ("VALLEY_WINDWORKS_BUILDING", "WindworksMars", "MARS"),
        ("LakeVerity", "VerityMars", "MARS"), ("LAKE_VERITY_LOW_WATER", "VerityMars", "MARS"),
        ("SPEAR_PILLAR", "SpearTag", "MARS"), ("TEAM_GALACTIC_ETERNA_BUILDING_4F", "EternaJupiter", "JUPITER"),
        ("LAKE_ACUITY_LOW_WATER", "AcuityWitness", "JUPITER"),
        ("VEILSTONE_CITY_GALACTIC_WAREHOUSE", "StorageKey", "LOOKER"), ("GALACTIC_HQ_HALL", "Assembly", "LOOKER"),
        ("FLOAROMA_MEADOW", "MeadowGrunt", "GALACTIC_GRUNT_M"), ("FLOAROMA_MEADOW", "WorksKey", "GALACTIC_GRUNT_M"),
        ("PASTORIA_CITY", "MarshBomb", "GALACTIC_GRUNT_M"), ("ROUTE_213", "Chase213", "GALACTIC_GRUNT_M"),
        ("CELESTIC_TOWN", "CelesticGrunt", "GALACTIC_GRUNT_M"), ("SPEAR_PILLAR", "SummitGrunts", "GALACTIC_GRUNT_M"),
    )
} | {
    (f"Sinnoh_{map_name}", f"HorizonSinnoh_{script}"): "OBJ_EVENT_GFX_HORIZON_CYNTHIA"
    for map_name, script in (
        ("ETERNA_CITY", "GiftCut"),
        ("VALOR_LAKEFRONT", "SecretPotion"),
        ("ROUTE_210_SOUTH", "OldCharm"),
        ("SPEAR_PILLAR_DISTORTED", "SpearCynthia"),
        ("DISTORTION_WORLD_B7F", "DistortionCynthia"),
        ("SENDOFF_SPRING", "SpringCynthia"),
        ("POKEMON_LEAGUE_CHAMPION_ROOM", "LeagueCynthia"),
        ("POKEMON_LEAGUE_HALL_OF_FAME", "HallOfFame"),
    )
}


def prepare_regional_maps(tree):
    sections_path = tree / "src/data/region_map/region_map_sections.json"
    sections = read(sections_path)
    # The legacy reserved summit used Indigo's map section. Give it its actual
    # Johto location without changing any pre-M5 map or append-only section ID.
    sections["map_sections"].append(dict(id="MAPSEC_JOHTO_MT_SILVER", name="MT. SILVER", region="REGION_JOHTO"))
    for name in ("Johto_MtSilverReserved", "Johto_MtSilverSummit"):
        path = tree / "data/maps" / name / "map.json"
        data = read(path)
        data["region_map_section"] = "MAPSEC_JOHTO_MT_SILVER"
        data["region"] = "REGION_JOHTO"
        write_json(path, data)
    replace_once(tree / "include/regions.h", "    switch (sectionId)\n    {",
                 "    switch (sectionId)\n    {\n#ifdef HORIZON_M5_WORLD\n    case MAPSEC_JOHTO_MT_SILVER: return REGION_JOHTO;\n#endif")
    # The summit formerly borrowed Indigo's section and overview landmark.
    # Its own Johto pin must also select Johto when entering the World Map.
    world_source = tree / "src/horizon/horizon_gba_m5.c"
    replace_once(world_source, "    case MAP_JOHTO_MT_SILVER_SUMMIT:\n", "")
    replace_once(world_source, "    switch (HorizonWorld_PackMapId(group, number))\n    {",
                 "    switch (HorizonWorld_PackMapId(group, number))\n    {\n"
                 "    case MAP_JOHTO_MT_SILVER_SUMMIT:\n    case MAP_JOHTO_MT_SILVER_RESERVED:\n"
                 "        return HORIZON_M5_LANDMARK_JOHTO;")
    replace_once(world_source,
                 "        && region == HorizonWorld_GetRegionForMap(MAP_GROUP(source), MAP_NUM(source));",
                 "        && region == ((source == MAP_JOHTO_MT_SILVER_SUMMIT || source == MAP_JOHTO_MT_SILVER_RESERVED)\n"
                 "                     ? HORIZON_REGION_JOHTO\n"
                 "                     : HorizonWorld_GetRegionForMap(MAP_GROUP(source), MAP_NUM(source)));")
    # Use dedicated palettes for all three native consumers, with exactly the
    # same 48-color footprint as Hoenn/Kanto (UI banks 0..3 stay untouched).
    path = tree / "src/region_map.c"
    body = path.read_text()
    marker = "const struct RegionMapInfo gRegionMapInfos[] ="
    palettes = "#ifdef HORIZON_M5_WORLD\n" + "".join(
        f'static const u16 ALIGNED(4) s{r.title()}Map_Pal[] = INCGFX_U16("graphics/pokenav/region_map/map_{r}.pal", ".gbapal");\n'
        for r in ("johto", "sinnoh")) + "".join(
        f'static const u32 s{r.title()}DexTilemap[] = INCGFX_U32("graphics/pokenav/region_map/map_{r}_dex.bin", ".smolTM");\n'
        for r in ("johto", "sinnoh")) + "#endif\n\n"
    body = body.replace(marker, palettes + marker)
    for region in ("johto", "sinnoh"):
        pattern = rf"(\[REGION_MAP_{region.upper()}\]\s*=\s*\{{.*?\}},)"
        body, count = re.subn(pattern, lambda match: "#ifdef HORIZON_M5_WORLD\n" + match[0].replace(
            "sRegionMapBg_Pal", "s" + region.title() + "Map_Pal").replace(
                ".dexMapTilemap = s" + region.title() + "FlyTilemap",
                ".dexMapTilemap = s" + region.title() + "DexTilemap") + "\n#else\n" + match[0] + "\n#endif", body, count=1, flags=re.S)
        if count != 1:
            raise ValueError("Missing regional palette registration")
    body = body.replace("enum RegionMapType GetRegionMapType(u32 mapSecId)\n{",
                        "enum RegionMapType GetRegionMapType(u32 mapSecId)\n{\n#ifdef HORIZON_M5_WORLD\n"
                        "    if (mapSecId == MAPSEC_JOHTO_MT_SILVER) return REGION_MAP_JOHTO;\n#endif")
    path.write_text(body)
    write_json(sections_path, sections)


def read(path):
    return json.loads(path.read_text())


def replace_once(path, anchor, replacement):
    source = path.read_text()
    if source.count(anchor) != 1:
        raise ValueError(f"M5 registration anchor changed in {path}: {anchor!r}")
    path.write_text(source.replace(anchor, replacement))


def pixel_bounds(image):
    return image.point(lambda index: 255 if index else 0).getbbox()


def gba_pixels(image, frame_width):
    """Uncompressed 4bpp tiles, grouped into complete GBA sprite frames."""
    pixels = image.load()
    return bytes(pixels[x + col, y + row] | pixels[x + col + 1, y + row] << 4
                 for frame in range(0, image.width, frame_width)
                 for y in range(0, image.height, 8)
                 for x in range(frame, frame + frame_width, 8)
                 for row in range(8) for col in range(0, 8, 2))


def write_sprite(tree, image, palette, pic_path, pal_path, frame_width):
    image.putpalette(palette)
    image.save(tree / pic_path, bits=4, transparency=0, optimize=False)
    colors = [" ".join(map(str, palette[i:i + 3])) for i in range(0, 48, 3)]
    (tree / pal_path).write_text("JASC-PAL\n0100\n16\n" + "\n".join(colors) + "\n")
    return dict(png=pic_path, palette=pal_path, size=list(image.size),
                pixels_sha256=sha256(gba_pixels(image, frame_width)).hexdigest(),
                palette_sha256=sha256(b"".join(pack("<H", r >> 3 | (g >> 3) << 5 | (b >> 3) << 10)
                                            for r, g, b in zip(palette[::3], palette[1::3], palette[2::3]))).hexdigest())


def nitro_block(data, signature, tag):
    """Read the single character/palette block with checked relative offsets."""
    if len(data) < 24 or data[:4] != signature or data[4:6] != b"\xff\xfe":
        raise ValueError("Invalid Nitro graphics header")
    size, header, count = unpack_from("<IHH", data, 8)
    if size != len(data) or header != 16 or count != 1 or data[16:20] != tag:
        raise ValueError("Invalid Nitro graphics block")
    if unpack_from("<I", data, 20)[0] != size - header:
        raise ValueError("Invalid Nitro graphics block bounds")
    return data[24:]


def unscan_dp(data):
    """HGSS pokepic.c UnscanPokepic_DP, including its 32-bit LCRNG wrap."""
    if len(data) != 6400:
        raise ValueError("DP portrait scan must contain 3200 u16 words")
    words = list(unpack("<3200H", data))
    seed = words[3199]
    for i in range(3199, -1, -1):
        words[i] ^= seed & 0xFFFF
        seed = (seed * 1103515245 + 24691) & 0xFFFFFFFF
    return pack("<3200H", *words)


def decode_heartgold_portrait(members, trainer_class):
    # +0 is an animated 1D tile atlas requiring NCER OAM assembly. The +4
    # NCBR is the encrypted 160x80, two-pose scanline bitmap consumed by
    # PokepicManager/UnscanPokepic_DP; its left 80x80 is the front pose.
    if not 0 <= trainer_class * 5 + 4 < len(members):
        raise ValueError("Missing HeartGold trainer class")
    char = nitro_block(members[trainer_class * 5 + 4], b"RGCN", b"RAHC")
    if len(char) < 24 or unpack_from("<HHIII", char) != (10, 20, 3, 0, 1):
        raise ValueError("Expected HeartGold 160x80 4bpp scanline bitmap")
    size, offset = unpack_from("<II", char, 16)
    if size != 6400 or offset != 24 or offset + size != len(char):
        raise ValueError("Invalid HeartGold character data bounds")
    raw = unscan_dp(char[offset:])
    palette = nitro_block(members[trainer_class * 5 + 1], b"RLCN", b"TTLP")
    if len(palette) < 16:
        raise ValueError("Truncated HeartGold palette")
    fmt, extended, size, offset = unpack_from("<IIII", palette)
    if fmt != 3 or extended or size < 32 or offset != 16 or offset + size != len(palette):
        raise ValueError("Invalid HeartGold 4bpp palette bounds")
    colors = [(v << 3) | (v >> 2) for word, in iter_unpack("<H", palette[offset:offset + 32])
              for v in (word & 31, word >> 5 & 31, word >> 10 & 31)]
    image = Image.new("P", (160, 80))
    image.putdata([n for value in raw for n in (value & 15, value >> 4)])
    image.putpalette(colors)
    return image.crop((0, 0, 80, 80))


def convert_front_portrait(tree, source, slug):
    """Fit indexed pixel art without quantization, preserving palette index 0."""
    if source.mode != "P" or source.size != (80, 80) or source.getextrema()[1] > 15:
        raise ValueError(f"Unexpected 80x80 4bpp trainer portrait: {slug}")
    bounds = pixel_bounds(source)
    if bounds is None:
        raise ValueError(f"Empty trainer portrait: {slug}")
    silhouette = source.crop(bounds)
    scale = min(1, 64 / max(silhouette.size))
    size = tuple(max(1, round(length * scale)) for length in silhouette.size)
    silhouette = silhouette.resize(size, Image.Resampling.NEAREST)
    battle = Image.new("P", (64, 64), 0)
    battle.paste(silhouette, ((64 - size[0]) // 2, 64 - size[1]))
    report = write_sprite(tree, battle, source.getpalette()[:48],
                          f"graphics/trainers/front_pics/horizon_{slug}_front_pic.png",
                          f"graphics/trainers/palettes/horizon_{slug}.pal", 64)
    report.update(source_bounds=list(bounds), fitted_size=list(size))
    return report


def register_front_portrait(tree, slug):
    symbol = "TRAINER_PIC_HORIZON_" + slug.upper()
    name = "Horizon" + "".join(word.title() for word in slug.split("_"))
    replace_once(tree / "include/constants/trainers.h", "    TRAINER_PIC_COUNT,",
                 f"    {symbol},\n    TRAINER_PIC_COUNT,")
    anchor = "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] =\n{"
    replace_once(tree / "src/data/graphics/trainers.h", anchor,
                 f'const u32 gTrainerFrontPic_{name}[] = INCGFX_U32("graphics/trainers/front_pics/horizon_{slug}_front_pic.png", ".4bpp.smol");\n'
                 f'const u16 gTrainerPalette_{name}[] = INCGFX_U16("graphics/trainers/palettes/horizon_{slug}.pal", ".gbapal");\n\n'
                 + anchor + f"\n    [{symbol}] =\n    {{\n"
                 f"        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_{name}, gTrainerPalette_{name}),\n    }},")


def install_front_portraits(tree, platinum, heartgold):
    reports = {}
    members = narc_members((heartgold / HEARTGOLD_DONOR_PATHS[0]).read_bytes())
    for slug, trainer_class in HEARTGOLD_PORTRAITS.items():
        report = convert_front_portrait(tree, decode_heartgold_portrait(members, trainer_class), slug)
        report.update(donor="heartgold", trainer_class=trainer_class, bitmap_member=trainer_class * 5 + 4,
                      source_sha256=sha256(members[trainer_class * 5 + 4] + members[trainer_class * 5 + 1]).hexdigest())
        reports[slug] = report
    for slug, donor_class in PLATINUM_PORTRAITS.items():
        path = f"res/trainers/classes/{donor_class}/front.png"
        with Image.open(platinum / path) as source:
            if source.width != 80 or source.height < 80:
                raise ValueError(f"Unexpected Platinum trainer frame sheet: {path}")
            # Animated sheets separate their 80px frames with index-255 rows.
            report = convert_front_portrait(tree, source.crop((0, 0, 80, 80)), slug)
        report.update(donor="platinum", source=path, source_sha256=sha256((platinum / path).read_bytes()).hexdigest())
        reports[slug] = report
    for slug in reports:
        register_front_portrait(tree, slug)
    return reports


def install_barry_back(tree, platinum):
    """Keep a shared 80px canvas for all poses; never fit limbs independently."""
    with Image.open(platinum / BARRY_BACK_PATH) as source:
        if source.mode != "P" or source.size != (80, 647):
            raise ValueError("Unexpected Platinum Barry back frame sheet")
        frames = [source.crop((0, index * 81, 80, index * 81 + 80))
                  for index in BARRY_BACK_FRAMES]
        if any(frame.getextrema()[1] > 15 or pixel_bounds(frame) is None for frame in frames):
            raise ValueError("Invalid Platinum Barry back frame pixels")
        sheet = Image.new("P", (64, 64 * len(frames)), 0)
        for i, frame in enumerate(frames):
            sheet.paste(frame.resize((64, 64), Image.Resampling.NEAREST), (0, i * 64))
        report = write_sprite(tree, sheet, source.getpalette()[:48],
                              "graphics/trainers/back_pics/horizon_barry.png",
                              "graphics/trainers/palettes/horizon_barry_back.pal", 64)
    report.update(source=BARRY_BACK_PATH, source_frames=list(BARRY_BACK_FRAMES),
                  source_sha256=sha256((platinum / BARRY_BACK_PATH).read_bytes()).hexdigest(),
                  frame_sha256=[sha256(gba_pixels(sheet.crop((0, y, 64, y + 64)), 64)).hexdigest()
                                for y in range(0, sheet.height, 64)])
    trainers = tree / "src/data/graphics/trainers.h"
    anchor = "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] =\n{"
    replace_once(trainers, anchor,
                 'const u8 gTrainerBackPic_HorizonBarry[] = INCGFX_U8("graphics/trainers/back_pics/horizon_barry.png", ".4bpp");\n'
                 'const u16 gTrainerBackPicPalette_HorizonBarry[] = INCGFX_U16("graphics/trainers/palettes/horizon_barry_back.pal", ".gbapal");\n\n' + anchor)
    replace_once(trainers,
                 ".frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_HorizonBarry, gTrainerPalette_HorizonBarry),",
                 ".frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_HorizonBarry, gTrainerPalette_HorizonBarry),\n"
                 "        .backPic = TRAINER_BACK_PIC(4, gTrainerBackPic_HorizonBarry, gTrainerBackPicPalette_HorizonBarry, sBackAnims_Kanto),")
    return report


def convert_cynthia_sprites(tree, platinum):
    """Convert only locked donor snapshots; all generated art stays in staging."""
    sources = []
    for path, size in zip(CYNTHIA_DONOR_PATHS, ((160, 80), (32, 512)), strict=True):
        with Image.open(platinum / path) as source:
            if source.mode != "P" or source.size != size or source.getextrema()[1] > 15:
                raise ValueError(f"Unexpected Platinum Cynthia 4bpp source: {path}")
            sources.append(source.copy())
    battle_source, field_source = sources
    battle_report = convert_front_portrait(tree, battle_source.crop((0, 0, 80, 80)), "cynthia")

    field = Image.new("P", (144, 32), 0)
    frame_bounds = []
    for destination, index in enumerate(CYNTHIA_FRAMES):
        frame = field_source.crop((0, index * 32, 32, (index + 1) * 32))
        bounds = pixel_bounds(frame)
        # Preserve the full hair/coat width. Compress only the horizontal axis
        # to GBA human proportions, keeping the original 24/26-pixel height.
        left, right = (9, 26) if index >= 8 else (5, 26)
        if bounds is None or bounds[0] < left or bounds[2] > right:
            raise ValueError(f"Cynthia field frame {index} exceeds its reviewed crop")
        silhouette = frame.crop((left, bounds[1], right, bounds[3]))
        silhouette = silhouette.resize((16, silhouette.height), Image.Resampling.NEAREST)
        if pixel_bounds(silhouette)[3] != silhouette.height:
            raise ValueError(f"Cynthia field frame {index} lost its feet when resized")
        field.paste(silhouette, (destination * 16, 32 - silhouette.height))
        frame_bounds.append(list(bounds))
    field_report = write_sprite(
        tree, field, field_source.getpalette()[:48],
        "graphics/object_events/pics/people/horizon_cynthia.png",
        "graphics/object_events/palettes/horizon_cynthia.pal", 16)
    field_report.update(source_frames=list(CYNTHIA_FRAMES), source_bounds=frame_bounds)
    return dict(battle=battle_report, overworld=field_report,
                source_sha256={path: sha256((platinum / path).read_bytes()).hexdigest() for path in CYNTHIA_DONOR_PATHS})


def texture_dictionary(data, offset, count, entry_size):
    """Read a Nitro resource dictionary's fixed-size records and names."""
    if offset + 8 > len(data):
        raise ValueError("Truncated Nitro texture dictionary")
    revision, entries, size, _, entry_offset = unpack_from("<BBHHH", data, offset)
    if (revision, entries) != (0, count) or not 8 <= entry_offset <= size - 4 or offset + size > len(data):
        raise ValueError("Invalid Nitro texture dictionary bounds")
    table = offset + entry_offset
    stride, names = unpack_from("<HH", data, table)
    if stride != entry_size or names != 4 + count * stride or entry_offset + names + count * 16 != size:
        raise ValueError("Invalid Nitro texture record layout")
    return [(bytes(data[table + names + 16 * i:table + names + 16 * (i + 1)]).rstrip(b"\0"),
             table + 4 + stride * i) for i in range(count)]


def decode_heartgold_overworld(data):
    """Read the 16 named, transparent 4bpp textures and one BGR555 palette."""
    if len(data) < 80 or data[:8] != b"BTX0\xff\xfe\x01\x00":
        raise ValueError("Invalid HeartGold NSBTX header")
    size, header, blocks, tex_offset = unpack_from("<IHHI", data, 8)
    if (size, header, blocks, tex_offset) != (len(data), 16, 1, 20):
        raise ValueError("Invalid HeartGold NSBTX block table")
    tex = memoryview(data)[tex_offset:]
    if unpack_from("<4sI", tex) != (b"TEX0", len(tex)):
        raise ValueError("Invalid HeartGold TEX0 block")
    tex_units, tex_dict = unpack_from("<HH", tex, 12)
    tex_data, = unpack_from("<I", tex, 20)
    pal_units, = unpack_from("<H", tex, 48)
    pal_dict, pal_data = unpack_from("<II", tex, 52)
    if not (pal_units == 4 and 60 <= tex_dict < pal_dict < tex_data
            and tex_data + 8 * tex_units == pal_data and pal_data + 32 == len(tex)):
        raise ValueError("Expected bounded HeartGold 4bpp texture and palette data")
    (stem, entry), = texture_dictionary(tex, pal_dict, 1, 4)
    if unpack_from("<H", tex, entry)[0] != 0:
        raise ValueError("Unexpected HeartGold palette offset")
    textures = {}
    for name, entry in texture_dictionary(tex, tex_dict, 16, 8):
        param, dimensions = unpack_from("<II", tex, entry)
        start = tex_data + (param & 0xFFFF) * 8
        if (param >> 16 != 0x2D20 or dimensions != 0x80010020 or start + 512 > pal_data
                or not name.startswith(stem + b".") or name in textures):
            raise ValueError("Invalid HeartGold 32x32 indexed texture")
        textures[name] = tex[start:start + 512]
    try:
        # Dictionary records are lexicographic (.1, .10, ...); numeric order
        # is N/S/W/E idle-step-idle-step, just as on the Platinum sheets.
        ordered = [textures[stem + b".%d" % i] for i in range(1, 17)]
    except KeyError as exc:
        raise ValueError("Missing numbered HeartGold overworld frame") from exc
    source = Image.new("P", (32, 512))
    source.putdata([pixel for frame in ordered for byte in frame for pixel in (byte & 15, byte >> 4)])
    source.putpalette([(v << 3) | (v >> 2) for word in unpack_from("<16H", tex, pal_data)
                       for v in (word & 31, word >> 5 & 31, word >> 10 & 31)])
    return source


def overworld_sheet(source):
    if (source.mode != "P" or source.size != (32, 512) or source.getextrema()[1] > 15
            or source.info.get("transparency", 0) != 0 or len(source.getpalette()) < 48):
        raise ValueError("Expected indexed 32x512 overworld source with transparent index 0")
    frames = [source.crop((0, i * 32, 32, (i + 1) * 32)) for i in CYNTHIA_FRAMES]
    bounds = [pixel_bounds(frame) for frame in frames]
    if any(box is None for box in bounds):
        raise ValueError("Empty overworld pose")
    field = Image.new("P", (144, 32))
    field.putpalette(source.getpalette()[:48])
    field.info["transparency"] = 0
    # Keep one horizontal origin and width across all poses of a given facing.
    # Cynthia uses the same horizontal-only fit and ground anchor.
    for indices in ((0, 3, 4), (1, 5, 6), (2, 7, 8)):
        left = min(bounds[i][0] for i in indices)
        right = max(bounds[i][2] for i in indices)
        width = min(16, right - left)
        for i in indices:
            _, top, _, bottom = bounds[i]
            silhouette = frames[i].crop((left, top, right, bottom))
            silhouette = silhouette.resize((width, bottom - top), Image.Resampling.NEAREST)
            if pixel_bounds(silhouette) is None or pixel_bounds(silhouette)[3] != silhouette.height:
                raise ValueError(f"Overworld fit lost the ground anchor in frame {CYNTHIA_FRAMES[i]}")
            field.paste(silhouette, (i * 16 + (16 - width) // 2, 32 - silhouette.height))
    return field, bounds


def overworld_palette_tags(constants, slugs):
    definitions = dict(re.findall(r"^#define (OBJ_EVENT_PAL_TAG_\w+)\s+([^/\n]+)", constants, re.M))
    used = {name: int(expr.strip(), 0) for name, expr in definitions.items()
            if re.fullmatch(r"\s*(0x[0-9a-fA-F]+|\d+)\s*", expr)}
    # The pinned header also reserves WHITE symbolically at NONE - 1.
    for name in definitions.keys() - used.keys():
        match = re.fullmatch(r"\s*\((OBJ_EVENT_PAL_TAG_\w+) - (\d+)\)\s*", definitions[name])
        if match is None or match[1] not in used:
            raise ValueError(f"Unsupported object palette tag expression: {definitions[name]}")
        used[name] = used[match[1]] - int(match[2])
    if (used.get("OBJ_EVENT_PAL_TAG_BALL_STRANGE"), used.get("OBJ_EVENT_PAL_TAG_NONE")) != (0x116A, 0x11FF):
        raise ValueError("Native object palette tag bounds changed")
    free = [tag for tag in range(0x116B, 0x11FF) if tag not in used.values()]
    if len(slugs) > len(free) or len(set(slugs)) != len(slugs):
        raise ValueError("Overworld palette tags exhausted or duplicated")
    return dict(zip(slugs, free))


def install_regional_overworld(tree, platinum, heartgold):
    sources = HEARTGOLD_OVERWORLD | PLATINUM_OVERWORLD
    order = [slug for slug in sources if slug not in STORY_SPRITES] + list(STORY_SPRITES)
    reports = {}
    for slug in order:
        if slug in HEARTGOLD_OVERWORLD:
            donor = "heartgold"
            path = HEARTGOLD_OVERWORLD_PATH.format(HEARTGOLD_OVERWORLD[slug])
            raw = (heartgold / path).read_bytes()
            source = decode_heartgold_overworld(raw)
        else:
            donor = "platinum"
            path = PLATINUM_OVERWORLD_PATH.format(PLATINUM_OVERWORLD[slug])
            raw = (platinum / path).read_bytes()
            with Image.open(platinum / path) as image:
                source = image.copy()
        try:
            field, bounds = overworld_sheet(source)
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
        pic = f"graphics/object_events/pics/people/horizon_{slug}.png"
        pal = f"graphics/object_events/palettes/horizon_{slug}.pal"
        report = write_sprite(tree, field, field.getpalette()[:48], pic, pal, 16)
        report.update(donor=donor, source=path, source_sha256=sha256(raw).hexdigest(),
                      source_frames=list(CYNTHIA_FRAMES), source_bounds=bounds)
        reports[slug] = report
    return register_overworld_sheets(tree, reports, regional=True)


def register_overworld_sheets(tree, reports, *, regional=False):
    """Append standard 16x32 sheets, keeping existing dynamic and story IDs stable."""
    constants = tree / "include/constants/event_objects.h"
    tags = overworld_palette_tags(constants.read_text(), reports)
    objects = tree / "src/data/object_events"
    info_path = objects / "object_event_graphics_info.h"
    template = re.search(r"const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_Man2 = \{.*?\n};",
                         info_path.read_text(), re.S)
    if template is None or ".anims = sAnimTable_Standard," not in template[0] or ".size = 256," not in template[0]:
        raise ValueError("Native 16x32 overworld object template changed")
    defines, palette_tags, pixels, tables, infos, externs, pointers, palettes = ([] for _ in range(8))
    for slug, tag in tags.items():
        name = "Horizon" + "".join(word.title() for word in slug.split("_"))
        gfx = "OBJ_EVENT_GFX_HORIZON_" + slug.upper()
        palette_tag = "OBJ_EVENT_PAL_TAG_HORIZON_" + slug.upper()
        report = reports[slug]
        pic, pal = report["png"], report["palette"]
        report.update(graphics_id=gfx, palette_tag=tag, symbol=name)
        if slug not in STORY_SPRITES:
            defines.append(f"    {gfx},")
        palette_tags.append(f"#define {palette_tag} {tag:#06x}")
        pixels.extend((f'const u32 gObjectEventPic_{name}[] = INCGFX_U32("{pic}", ".4bpp", "-mwidth 2 -mheight 4");',
                       f'const u16 gObjectEventPal_{name}[] = INCGFX_U16("{pal}", ".gbapal");'))
        tables.append(f"static const struct SpriteFrameImage sPicTable_{name}[] = {{\n"
                      f"    overworld_ascending_frames(gObjectEventPic_{name}, 2, 4),\n}};")
        infos.append(re.sub(r"(?<=\.paletteTag = )OBJ_EVENT_PAL_TAG_\w+", palette_tag,
                            template[0].replace("Man2", name)))
        externs.append(f"extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_{name};")
        pointers.append(f"    [{gfx}] = &gObjectEventGraphicsInfo_{name},")
        palettes.append(f"    {{gObjectEventPal_{name}, {palette_tag}}},")

    if regional:
        # Keep the 16 dynamic IDs used by existing saves at their old values.
        defines[0] = defines[0][:-1] + " = OBJ_EVENT_GFX_HORIZON_CYNTHIA + 18,"
        replace_once(constants, "(NUM_OBJ_EVENT_GFX + 1)", "(OBJ_EVENT_GFX_HORIZON_CYNTHIA + 2)")
        replace_once(tree / "src/event_object_movement.c", "if (graphicsId >= NUM_OBJ_EVENT_GFX)",
                     "if (graphicsId >= NUM_OBJ_EVENT_GFX || graphicsId == OBJ_EVENT_GFX_HORIZON_CYNTHIA + 1)")
    replace_once(constants, "    NUM_OBJ_EVENT_GFX,", "\n".join(defines) + "\n    NUM_OBJ_EVENT_GFX,")
    replace_once(constants, "#define OBJ_EVENT_PAL_TAG_NONE",
                 "\n".join(palette_tags) + "\n#define OBJ_EVENT_PAL_TAG_NONE")
    append(objects / "object_event_graphics.h", "\n".join(pixels))
    append(objects / "object_event_pic_tables.h", "\n\n".join(tables))
    append(info_path, "\n\n".join(infos))
    anchor = "const struct ObjectEventGraphicsInfo *const gObjectEventGraphicsInfoPointers[NUM_OBJ_EVENT_GFX] = {"
    replace_once(objects / "object_event_graphics_info_pointers.h", anchor,
                 "\n".join(externs) + "\n\n" + anchor + "\n" + "\n".join(pointers))
    replace_once(tree / "src/event_object_movement.c", "#ifdef BUGFIX\n    {NULL,",
                 "\n".join(palettes) + "\n#ifdef BUGFIX\n    {NULL,")
    return reports


def install_cynthia(tree, platinum):
    report = convert_cynthia_sprites(tree, platinum)
    replace_once(tree / "include/constants/trainers.h", "    TRAINER_PIC_COUNT,",
                 "    TRAINER_PIC_HORIZON_CYNTHIA,\n    TRAINER_PIC_COUNT,")
    trainers = tree / "src/data/graphics/trainers.h"
    replace_once(trainers, "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] =\n{",
                 'const u32 gTrainerFrontPic_HorizonCynthia[] = INCGFX_U32("graphics/trainers/front_pics/horizon_cynthia_front_pic.png", ".4bpp.smol");\n'
                 'const u16 gTrainerPalette_HorizonCynthia[] = INCGFX_U16("graphics/trainers/palettes/horizon_cynthia.pal", ".gbapal");\n\n'
                 "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] =\n{\n"
                 "    [TRAINER_PIC_HORIZON_CYNTHIA] =\n    {\n"
                 "        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_HorizonCynthia, gTrainerPalette_HorizonCynthia),\n    },")

    constants = tree / "include/constants/event_objects.h"
    if re.search(r"^#define\s+\w+\s+0x1134\b", constants.read_text(), re.M | re.I):
        raise ValueError("Cynthia object palette tag 0x1134 is already occupied")
    replace_once(constants, "    NUM_OBJ_EVENT_GFX,",
                 "    OBJ_EVENT_GFX_HORIZON_CYNTHIA,\n    NUM_OBJ_EVENT_GFX,")
    replace_once(constants, "#define OBJ_EVENT_PAL_TAG_NONE",
                 "#define OBJ_EVENT_PAL_TAG_HORIZON_CYNTHIA 0x1134\n#define OBJ_EVENT_PAL_TAG_NONE")
    objects = tree / "src/data/object_events"
    append(objects / "object_event_graphics.h",
           'const u32 gObjectEventPic_HorizonCynthia[] = INCGFX_U32("graphics/object_events/pics/people/horizon_cynthia.png", ".4bpp", "-mwidth 2 -mheight 4");\n'
           'const u16 gObjectEventPal_HorizonCynthia[] = INCGFX_U16("graphics/object_events/palettes/horizon_cynthia.pal", ".gbapal");')
    append(objects / "object_event_pic_tables.h",
           "static const struct SpriteFrameImage sPicTable_HorizonCynthia[] = {\n"
           "    overworld_ascending_frames(gObjectEventPic_HorizonCynthia, 2, 4),\n};")
    info_path = objects / "object_event_graphics_info.h"
    template = re.search(r"const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_Woman1 = \{.*?\n};",
                         info_path.read_text(), re.S)
    if template is None:
        raise ValueError("Native 16x32 human object template changed")
    append(info_path, template[0].replace("Woman1", "HorizonCynthia")
           .replace("OBJ_EVENT_PAL_TAG_NPC_1", "OBJ_EVENT_PAL_TAG_HORIZON_CYNTHIA"))
    pointers = objects / "object_event_graphics_info_pointers.h"
    replace_once(pointers, "const struct ObjectEventGraphicsInfo *const gObjectEventGraphicsInfoPointers[NUM_OBJ_EVENT_GFX] = {",
                 "extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_HorizonCynthia;\n\n"
                 "const struct ObjectEventGraphicsInfo *const gObjectEventGraphicsInfoPointers[NUM_OBJ_EVENT_GFX] = {\n"
                 "    [OBJ_EVENT_GFX_HORIZON_CYNTHIA] = &gObjectEventGraphicsInfo_HorizonCynthia,")
    # Keep existing numeric palette indices (including berry palettes) intact.
    replace_once(tree / "src/event_object_movement.c",
                 "#ifdef BUGFIX\n    {NULL,",
                 "    {gObjectEventPal_HorizonCynthia, OBJ_EVENT_PAL_TAG_HORIZON_CYNTHIA},\n"
                 "#ifdef BUGFIX\n    {NULL,")
    return report


def map_rows(tree, layout):
    data = (tree / layout["blockdata_filepath"]).read_bytes()
    width, height = layout["width"], layout["height"]
    cells = unpack(f"<{width * height}H", data)
    return [list(cells[y:y + width]) for y in range(0, len(cells), width)]


def native_layout(tree, layouts, base):
    layout = layouts["LAYOUT_EVER_GRANDE_CITY_" + base]
    return layout, map_rows(tree, layout)


def lobby_rows(rows):
    # Narrow the grand hall around its central emblem and open the old
    # escalator alcove for the reminder. The native terminal remains at (6, 1).
    rows = [row[:7] + row[8:12] + row[13:] for row in rows]
    for y in (6, 7, 8):
        rows[y][:3] = [0x3220, 0x3240, 0x3240]
    return rows


def plaza_rows():
    """Author a 29×28 island using the General and Battle Frontier West banks."""
    ocean, ground, wall = 0x170 | 0x1400, 0x3000, 0x3400
    rows = [[ocean] * 29 for _ in range(28)]
    stone = 0x05E

    def line(x, y, tiles, flags=ground):
        rows[y][x:x + len(tiles)] = [tile | flags for tile in tiles]

    for y in range(2, 22):
        line(3, y, [0x05D], wall)
        line(4, y, [stone] * 21)
        line(25, y, [0x05F], wall)
    line(3, 1, [0x055] + [0x056] * 21 + [0x057], wall)
    line(3, 22, [0x21B] + [0x21C] * 21 + [0x21D], wall)
    line(3, 23, [0x223] + [0x224] * 21 + [0x225], wall)

    # Turf banks on each side frame the silver roof and the glass entrance.
    for y in range(2, 13):
        line(6, y, [0x26A, *([0x001] * 15), 0x26B], wall)
    line(6, 13, [0x272, 0x273] * 8 + [0x272])
    facade = (
        (0x001, 0x001, 0x001, 0x001, 0x27A, 0x27B, 0x27C, 0x27D, 0x27E, 0x001, 0x001, 0x001, 0x001),
        (0x001, 0x001, 0x280, 0x281, 0x2B2, 0x2B3, 0x2B4, 0x2B5, 0x2B6, 0x287, 0x2E2, 0x001, 0x001),
        (0x001, 0x2E1, 0x288, 0x289, 0x2B2, 0x2B3, 0x2B4, 0x2B5, 0x2B6, 0x28F, 0x2EA, 0x2EB, 0x001),
        (0x2E8, 0x2E9, 0x290, 0x291, 0x2B2, 0x2B3, 0x2B4, 0x2B5, 0x2B6, 0x297, 0x2F2, 0x2F3, 0x2F4),
        (0x2F8, 0x2F9, 0x2A0, 0x2A1, 0x2B2, 0x2B3, 0x2B4, 0x2B5, 0x2B6, 0x2A7, 0x302, 0x303, 0x304),
        (0x308, 0x309, 0x2B0, 0x2B1, 0x2B2, 0x2B3, 0x2B4, 0x2B5, 0x2B6, 0x2B7, 0x284, 0x285, 0x286),
        (0x2E5, 0x2E6, 0x2B8, 0x2B9, 0x2BA, 0x2BB, 0x2BC, 0x2BD, 0x2BE, 0x2BF, 0x28C, 0x28D, 0x28E),
        (0x2ED, 0x2EE, 0x2C0, 0x2C1, 0x2C2, 0x2C3, 0x2C4, 0x2C5, 0x2C6, 0x2C7, 0x294, 0x295, 0x296),
        (0x2F5, 0x2F6, 0x2C8, 0x2C9, 0x2CA, 0x2CB, 0x2CC, 0x2CD, 0x2CE, 0x2CF, 0x29C, 0x29D, 0x29E),
        (0x2FD, 0x2FE, 0x2D0, 0x2D1, 0x2D2, 0x2D3, 0x282, 0x2D5, 0x2D6, 0x2D7, 0x2A4, 0x2A5, 0x2A6),
        (0x001, 0x306, 0x2D8, 0x2D9, 0x2DA, 0x2DB, 0x28A, 0x2DD, 0x2DE, 0x2DF, 0x2AC, 0x2AD, 0x001),
    )
    for y, row in enumerate(facade, 2):
        line(8, y, row, wall)
    # The stairs run straight through the turf boundary into the main doors.
    line(12, 13, [0x206, 0x206, 0x206, 0x206, 0x206])
    line(12, 14, [0x0CF] * 5)
    for x in (5, 21):
        for y in (5, 9):
            line(x, y, [0x04E, 0x04E, 0x04E], wall)
            line(x, y + 1, [0x045, 0x202, 0x047], wall)
            line(x, y + 2, [0x04E, 0x04E, 0x04E], wall)

    # Two flower terraces frame the monument and leave both aisles open.
    for x in (5, 19):
        for dy, (left, middle, right) in enumerate((
            (0x208, 0x209, 0x20A), (0x210, 0x211, 0x212), (0x218, 0x219, 0x21A),
        )):
            line(x, 18 + dy, [left, middle, middle, middle, right], wall)
    # Walk-under triumphal arch framing the commemorative plaque at (14, 17).
    # Only the plaque itself and the two pillar bases at y=19 are solid,
    # matching vanilla BattleFrontier_OutsideWest's overhead arch collision.
    line(13, 15, [0x23C, 0x23D, 0x23E])
    line(12, 16, [0x20E, 0x20B, 0x20C, 0x20D, 0x20F])
    line(12, 17, [0x216, 0x213])
    line(14, 17, [0x003], wall)
    line(15, 17, [0x215, 0x217])
    for x in (12, 16):
        line(x, 18, [0x21E])
        line(x, 19, [0x226], wall)
    for x in (9, 18):
        line(x, 15, [0x39E], wall)
        line(x + 1, 15, [0x39F])
    for x in (5, 23):
        line(x, 16, [0x202], wall)
    for x in (11, 17):
        # The foreground caps overhang the two walkable aisles from the landing.
        line(x, 20, [0x21E])
        line(x, 21, [0x226], wall)

    # The landing is an extension of the stone quay, with a solid edge even
    # alongside its moored ship. Only the ship's water anchor has no collision.
    for y in range(22, 26):
        line(11, y, [0x05D], wall)
        line(12, y, [stone] * 5)
        line(17, y, [0x05F], wall)
    line(11, 26, [0x21B] + [0x21C] * 5 + [0x21D], wall)
    line(11, 27, [0x223] + [0x224] * 5 + [0x225], wall)
    line(*PLAZA_SHIP, [ocean & 0x3FF], 0x1000)
    return rows


def validate_plaza(rows):
    """Validate all interactions and return the number of reachable floor tiles."""
    width, height = len(rows[0]), len(rows)

    def neighbors(point):
        x, y = point
        return {(nx, ny) for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                if 0 <= nx < width and 0 <= ny < height}

    def entry(point):
        x, y = point
        return rows[y][x]

    def floor(point):
        return entry(point) & 0xFC00 == 0x3000

    actors = {(x, y) for x, y, _, _ in PLAZA_ACTORS}
    if not all(map(floor, actors)) or entry(PLAZA_SHIP) & 0xFC00 != 0x1000:
        raise ValueError("World Stadium Plaza has an actor on an impassable tile")
    door_x, door_y = PLAZA_DOOR
    doorstep = (door_x, door_y + 1)
    plaque_x, plaque_y = PLAZA_PLAQUE
    plaque_approach = (plaque_x, plaque_y + 1)
    if entry(PLAZA_DOOR) & 0x3FF != 0x28A:
        raise ValueError("World Stadium Plaza must use the animated entrance door")
    for x in (11, 17):
        if (entry((x, 20)), entry((x, 21))) != (0x321E, 0x3626):
            raise ValueError(f"World Stadium Plaza pier post at {x} needs a walk-under cap and solid base")
    for x in (12, 16):
        if (entry((x, 18)), entry((x, 19))) != (0x321E, 0x3626):
            raise ValueError(f"World Stadium Plaza arch pillar at {x} needs a walk-under shaft and solid base")
    if entry(PLAZA_PLAQUE) & 0xFC00 != 0x3400:
        raise ValueError("World Stadium Plaza monument plaque must be solid")
    for arch_tile in ((13, 15), (14, 15), (15, 15),
                      (12, 16), (13, 16), (14, 16), (15, 16), (16, 16),
                      (12, 17), (13, 17), (15, 17), (16, 17)):
        if not floor(arch_tile):
            raise ValueError(f"World Stadium Plaza archway tile at {arch_tile} must be walkable")

    def reachable(start):
        if not floor(start) or start in actors:
            raise ValueError(f"World Stadium Plaza has a blocked entry at {start}")
        found, queue = {start}, deque([start])
        while queue:
            for point in neighbors(queue.popleft()):
                if floor(point) and point not in found and point not in actors:
                    found.add(point)
                    queue.append(point)
        return found

    paths = reachable(PLAZA_PIER)
    for actor in actors:
        if not neighbors(actor) & paths:
            raise ValueError(f"World Stadium Plaza actor at {actor} cannot be reached")
    if plaque_approach not in paths or doorstep not in paths or PLAZA_PIER not in reachable(doorstep):
        raise ValueError("World Stadium Plaza has a blocked route to the plaque, door or pier")
    if any(floor((x, y)) and (x, y) not in paths and (x, y) not in actors
           for y in range(height) for x in range(width)):
        raise ValueError("World Stadium Plaza has disconnected walkable tiles")
    if any((x in (0, width - 1) or y in (0, height - 1))
           or any(entry(tile) >> 12 == 1 and not entry(tile) & 0xC00 for tile in neighbors((x, y)))
           for x, y in paths):
        raise ValueError("World Stadium Plaza has an open path into the ocean or map border")
    return len(paths)


def arena_rows(rows, champion):
    if champion:
        return [row[:5] + [row[5]] + row[5:8] + [row[7]] + row[8:]
                if y in (5, 6, 7, 8) else row[:2] + [row[1]] + row[2:11] + [row[11]] + row[11:]
                for y, row in enumerate(rows)]
    return [row[:3] + [row[3]] + row[3:10] + [row[9]] + row[10:] for row in rows]


def trigger(x, y, script):
    return dict(type="trigger", x=x, y=y, elevation=3, var="VAR_TEMP_0",
                var_value="0", script=script)


def warp(x, y, dest, index=0):
    return dict(x=x, y=y, elevation=0, dest_map=dest, dest_warp_id=str(index))


def install_room(tree, layout, index, rows, *, objects, warps=(), triggers=(), signs=(),
                 border=None, outdoor=False):
    name = "HorizonWorldStadium_" + ROOMS[index]
    if any(rows[actor["y"]][actor["x"]] & 0xC00 for actor in objects):
        raise ValueError(f"{name}: object on an impassable metatile")
    layout_id = MAP_IDS[index].replace("MAP_", "LAYOUT_", 1)
    directory = tree / "data/layouts" / name
    directory.mkdir()
    cells = [cell for row in rows for cell in row]
    (directory / "map.bin").write_bytes(pack(f"<{len(cells)}H", *cells))
    if border is None:
        border = (tree / layout["border_filepath"]).read_bytes()
    (directory / "border.bin").write_bytes(border)
    version = dict(layout, id=layout_id, name=name + "_Layout",
                   width=len(rows[0]), height=len(rows),
                   border_filepath=f"data/layouts/{name}/border.bin",
                   blockdata_filepath=f"data/layouts/{name}/map.bin")
    metadata = dict(
        id=MAP_IDS[index], name=name, layout=layout_id,
        music="MUS_" + ROOM_MUSIC[index],
        region="REGION_HOENN", region_map_section=HALL if index == 5 else STADIUM,
        requires_flash=False, weather="WEATHER_NONE", map_type="MAP_TYPE_INDOOR",
        allow_cycling=False, allow_escaping=False, allow_running=True, show_map_name=False,
        battle_scene="MAP_BATTLE_SCENE_INDOOR_1", connections=None, object_events=objects,
        warp_events=list(warps), coord_events=list(triggers), bg_events=list(signs),
    )
    if 1 <= index <= 4:
        metadata["battle_scene"] = "MAP_BATTLE_SCENE_" + ARENA_SCENES[index - 1]
    if outdoor:
        metadata.update(weather="WEATHER_SUNNY", map_type="MAP_TYPE_CITY", allow_cycling=True,
                        show_map_name=True, battle_scene="MAP_BATTLE_SCENE_NORMAL")
    write_json(tree / "data/maps" / name / "map.json", metadata)
    return name, version


def sign(x, y, script):
    return dict(type="sign", x=x, y=y, elevation=0,
                player_facing_dir="BG_EVENT_PLAYER_FACING_NORTH", script=script)


def arena_scripts(index, opponents):
    name = "HorizonWorldStadium_" + ROOMS[index]
    door = "OpenDoorChampion" if index == 4 else "OpenDoor"
    reaction = "call HorizonWorld_RedAside" if index == 4 else (
        "applymovement 1, HorizonWorld_TurnNorth\n    waitmovement 1")
    finish = "Triumph" if index == 4 else "RoundFinished"
    body = f"""{name}_MapScripts::
    map_script MAP_SCRIPT_ON_LOAD, {name}_Setup
    .byte 0

{name}_Setup:
    special HorizonM5_SyncArenaObjects
    specialvar VAR_RESULT, HorizonM5_SpecialDoorOpen
    call_if_eq VAR_RESULT, TRUE, {name}_OpenDoor
    end

{name}_OpenDoor:
    setmetatile 7, 1, METATILE_EliteFour_{door}_Frame, FALSE
    setmetatile 7, 2, METATILE_EliteFour_{door}_Opening, FALSE
    return

{name}_Opponent::
    lock
    faceplayer
    specialvar VAR_RESULT, HorizonM5_SpecialArenaOpponent
"""
    for opponent in opponents:
        body += f"    goto_if_eq VAR_RESULT, TRAINER_HORIZON_WORLD_{opponent}, HorizonWorld_{opponent}Battle\n"
    body += f"    goto {name}_Completed\n"
    for opponent in opponents:
        body += f"""
HorizonWorld_{opponent}Battle:
    hidefollower
    playse SE_PIN
    applymovement 1, HorizonWorld_Notice
    waitmovement 1
    .ifdef HorizonM5Enabled
    specialvar VAR_RESULT, HorizonM5_CareerTitleTier
    goto_if_eq VAR_RESULT, 2, HorizonWorld_{opponent}DefendTitle
    .endif
    msgbox HorizonWorld_{opponent}Intro, MSGBOX_DEFAULT
    .ifdef HorizonM5Enabled
HorizonWorld_{opponent}StartBattle:
    .endif
    clearflag FLAG_SAFE_FOLLOWER_MOVEMENT
    trainerbattle_no_intro TRAINER_HORIZON_WORLD_{opponent}, HorizonWorld_{opponent}Defeat
    specialvar VAR_RESULT, HorizonM5_SpecialRecordRoundWin
    goto_if_eq VAR_RESULT, FALSE, HorizonWorld_Close
    playfanfare MUS_HEAL
    special HealPlayerParty
    waitfanfare
    hidefollower
    {reaction}
    call {name}_OpenDoor
    call HorizonWorld_Gate
    specialvar VAR_RESULT, HorizonM5_IsWorldChampion
    goto_if_eq VAR_RESULT, TRUE, HorizonWorld_{opponent}Defended
    msgbox HorizonWorld_{opponent}Respect, MSGBOX_DEFAULT
    goto HorizonWorld_{finish}

HorizonWorld_{opponent}Defended:
    msgbox HorizonWorld_{opponent}DefenseRespect, MSGBOX_DEFAULT
    goto HorizonWorld_{finish}

HorizonWorld_{opponent}DefenseRespect:
    .string "{DEFENSE_RESPECT[opponent]}$"

HorizonWorld_{opponent}Intro:
    .string "{FIRST_CHALLENGE_INTROS[opponent]}$"

HorizonWorld_{opponent}Defeat:
    .string "{CONTENDER_DEFEATS[opponent]}$"

HorizonWorld_{opponent}Respect:
    .string "{CONTENDER_RESPECT[opponent]}$"

    .ifdef HorizonM5Enabled
HorizonWorld_{opponent}DefendTitle:
    msgbox HorizonWorld_{opponent}DefenseIntro, MSGBOX_DEFAULT
    goto HorizonWorld_{opponent}StartBattle

HorizonWorld_{opponent}DefenseIntro:
    .string "{DEFENSE_INTROS[opponent]}$"
    .endif
"""
    return body + f"""
{name}_Completed:
    msgbox {name}_CompletedText, MSGBOX_DEFAULT
    goto HorizonWorld_Close

{name}_CompletedText:
    .string "{ARENA_REVISITS[index - 1]}$"
"""


def tutor_scripts():
    body = ""
    for side, moves in zip(("Left", "Right"), TUTORS, strict=True):
        lead = {
            "Left": r"I teach attacks for a close match.\nWhich lesson for ¥4,000?",
            "Right": r"I teach moves that turn a match.\nWhich lesson for ¥4,000?",
        }[side]
        body += f"""
HorizonWorld_{side}TutorText:
    .string "{lead}$"

HorizonWorld_{side}Tutor::
    lock
    faceplayer
    message HorizonWorld_{side}TutorText
    waitmessage
"""
        for move in moves:
            body += f"    dynmultipush HorizonWorld_Move_{move}, MOVE_{move}\n"
        body += """    dynmultipush HorizonWorld_CancelText, 0
    dynmultistack 0, 0, FALSE, 6, 0, 0, DYN_MULTICHOICE_CB_NONE
    goto HorizonWorld_Teach
"""
        for move in moves:
            label = move.replace("_", " ").replace("SOFT BOILED", "SOFT-BOILED")
            body += f'HorizonWorld_Move_{move}:\n    .string "{label}$"\n'
    return body


def install_envoy(tree, layouts, name, position, approach, entry):
    path = tree / "data/maps" / name / "map.json"
    data = read(path)
    rows = map_rows(tree, layouts[data["layout"]])
    occupied = {(obj["x"], obj["y"]) for obj in data["object_events"]}
    reserved = occupied | {(event["x"], event["y"]) for kind in ("warp", "coord", "bg")
                           for event in data[kind + "_events"]}

    def open_floor(point):
        x, y = point
        return (0 <= y < len(rows) and 0 <= x < len(rows[y])
                and (rows[y][x] & 0xFC00) == 0x3000)

    def connected(blocked):
        reached = {entry}
        pending = [entry]
        while pending:
            x, y = pending.pop()
            for point in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if point not in reached and point not in blocked and open_floor(point):
                    reached.add(point)
                    pending.append(point)
        return reached

    before = connected(occupied)
    after = connected(occupied | {position})
    if (position in reserved or position not in before or approach not in after
            or before - after != {position}):
        raise ValueError(f"{name}: envoy position {position} must be accessible and leave existing paths clear")
    envoy = object_event(*position, "MAN_3", "HorizonWorld_Envoy")
    if name == "Sinnoh_CANALAVE_HARBOR":
        envoy["movement_type"] = "MOVEMENT_TYPE_FACE_RIGHT"
    data["object_events"].append(envoy)
    write_json(path, data)
    return dict(map=name, header=data["id"], position=position, approach=approach, entry=entry,
                local_id=len(data["object_events"]))


def install_regional_portraits(path, portraits=None, *, optional=()):
    portraits = REGIONAL_PORTRAITS if portraits is None else portraits
    seen = set()

    def replace_portrait(match):
        symbol = match["symbol"]
        if symbol not in portraits:
            return match[0]
        portrait = portraits[symbol]
        body, count = re.subn(r"^Pic:[^\n]*", f"Pic: {portrait}", match["body"], flags=re.M)
        if symbol in seen or count != 1:
            raise ValueError(f"Expected a single portrait for {symbol} in {path}")
        if trainer_class := REGIONAL_CLASSES.get(portrait):
            body, count = re.subn(r"^Class:[^\n]*", f"Class: {trainer_class}", body, flags=re.M)
            if count != 1:
                raise ValueError(f"Expected a single trainer class for {symbol} in {path}")
            if trainer_class == "Galactic":
                body, count = re.subn(r"^Name:[^\n]*", "Name: Grunt", body, flags=re.M)
                if count != 1:
                    raise ValueError(f"Expected a single trainer name for {symbol} in {path}")
        seen.add(symbol)
        return match["header"] + body

    source = re.sub(r"^(?P<header>=== (?P<symbol>\w+) ===\n)(?P<body>.*?)(?=^=== |\Z)",
                    replace_portrait, path.read_text(), flags=re.M | re.S)
    if missing := portraits.keys() - seen - set(optional):
        raise ValueError(f"Missing regional portrait targets in {path}: {', '.join(sorted(missing))}")
    path.write_text(source)


def install_regional_object_graphics(tree):
    maps = {}
    actors = []
    for (map_name, script), graphics in REGIONAL_OBJECT_GRAPHICS.items():
        if map_name not in maps:
            maps[map_name] = read(tree / "data/maps" / map_name / "map.json")
        data = maps[map_name]
        matches = [(index, event) for index, event in enumerate(data["object_events"], 1)
                   if event.get("script") == script]
        if len(matches) != 1:
            raise ValueError(f"Expected one regional actor with script {script} in {map_name}")
        index, event = matches[0]
        event["graphics_id"] = graphics
        actors.append(dict(map=data["id"], script=script, graphics_id=graphics, local_id=index,
                           x=event["x"], y=event["y"], flag=event["flag"]))
    install_spear_pillar_companions(tree, maps["Sinnoh_SPEAR_PILLAR"], actors)
    for map_name, data in maps.items():
        write_json(tree / "data/maps" / map_name / "map.json", data)
    return actors, maps


def register_story_sprites(tree, report):
    # Append after the M9 whirlpool and rifts so every released graphics ID stays stable.
    names = [f"    {report['overworld'][slug]['graphics_id']}," for slug in STORY_SPRITES]
    anchor = "    NUM_OBJ_EVENT_GFX,"
    replace_once(tree / "include/constants/event_objects.h", anchor,
                 "#ifdef HORIZON_M5_WORLD\n" + "\n".join(names) + "\n#endif\n" + anchor)
    rooms = {}
    for slug, bindings in STORY_SPRITES.items():
        gfx = report["overworld"][slug]["graphics_id"]
        for room, script in bindings:
            data = rooms[room] = read(tree / "data/maps" / room / "map.json")
            (lid, actor), = ((i, row) for i, row in enumerate(data["object_events"], 1) if row["script"] == script)
            if actor["graphics_id"] != gfx:
                raise ValueError(f"{room}: wrong sprite for {script}")
            report["overworld_actors"].append(dict(map=data["id"], script=script, graphics_id=gfx, local_id=lid,
                                                  x=actor["x"], y=actor["y"], flag=actor["flag"]))
    budget = overworld_palette_budget(tree, rooms)
    if max(budget.values()) > 14:
        raise ValueError(f"Story sprites exceed 14 OBJ palettes: {budget}")
    report["overworld_palette_budget"].update(budget)


def install_spear_pillar_companions(tree, data, actors):
    events = data["object_events"]
    layouts = read(tree / "data/layouts/layouts.json")["layouts"]
    layout, = (layout for layout in layouts if layout["id"] == data["layout"])
    rows = map_rows(tree, layout)
    campaign = tree / "data/scripts/horizon_sinnoh_campaign.inc"
    for script, graphics, x, y in (("SummitGrunts", "HORIZON_GALACTIC_GRUNT_F", 25, 20),
                                    ("SpearTag", "HORIZON_JUPITER", 27, 14)):
        (lead_id, lead), = ((i, event) for i, event in enumerate(events, 1)
                            if event["script"] == f"HorizonSinnoh_{script}")
        if rows[y][x] & 0xC00 or any((e["x"], e["y"]) == (x, y) for e in events + data["warp_events"]):
            raise ValueError(f"Spear Pillar companion tile {(x, y)} is unavailable")
        companion = dict(object_event(x, y, graphics, lead["script"]), flag=lead["flag"], elevation=lead["elevation"])
        events.append(companion)
        actors.append(dict(map=data["id"], script=lead["script"], graphics_id=companion["graphics_id"],
                           local_id=len(events), x=x, y=y, flag=companion["flag"]))
        source = campaign.read_text()
        start = source.index(f"\nHorizonSinnoh_{script}Complete:\n")
        end = source.index("\n\tend\n", start)
        completion = source[start:end]
        remove = "\tremoveobject VAR_LAST_TALKED\n"
        if completion.count(remove) != 1:
            raise ValueError(f"Spear Pillar {script} completion changed")
        cleanup = f"\tremoveobject {lead_id}\n\tremoveobject {len(events)}\n"
        replace_once(campaign, completion, completion.replace(remove, cleanup))


def overworld_palette_budget(tree, maps):
    """Bound story map palettes even if all its templates spawn together."""
    objects = tree / "src/data/object_events"
    pointers = dict(re.findall(r"\[(OBJ_EVENT_GFX_\w+)\]\s*=\s*&gObjectEventGraphicsInfo_(\w+),",
                               (objects / "object_event_graphics_info_pointers.h").read_text()))
    tags = dict(re.findall(r"gObjectEventGraphicsInfo_(\w+) = \{[^}]*?\.paletteTag = (\w+),",
                           (objects / "object_event_graphics_info.h").read_text()))
    registered = set(re.findall(r"\{\s*gObject\w+\s*,\s*(OBJ_EVENT_PAL_TAG_\w+)\s*\}",
                                (tree / "src/event_object_movement.c").read_text()))
    # Player, follower, their reflections, and two transient field-effect palettes.
    field_slots = 6
    budget = {}
    for data in maps.values():
        used = set()
        for obj in data["object_events"]:
            gfx = obj.get("graphics_id")
            if gfx is None:
                continue
            if gfx.startswith("OBJ_EVENT_GFX_SPECIES"):
                used.add(gfx)  # Distinct Pokémon can each consume one dynamic palette.
                continue
            if gfx.startswith("OBJ_EVENT_GFX_VAR_"):
                used.add(gfx)  # Conservatively reserve one palette per dynamic slot.
                continue
            if gfx == "0":
                gfx = "OBJ_EVENT_GFX_BRENDAN_NORMAL"
            tag = tags[pointers[gfx]]
            if tag in ("TAG_NONE", "OBJ_EVENT_PAL_TAG_NONE"):
                continue
            if tag not in registered:
                raise ValueError(f"{data['id']}: {gfx} has no registered overworld palette {tag}")
            used.add(tag)
        budget[data["id"]] = len(used) + field_slots
        if budget[data["id"]] > 16:
            raise ValueError(f"{data['id']} needs {budget[data['id']]} of 16 simultaneous OBJ palette slots")
    return budget


WORLD_MAP_WIDTH, WORLD_MAP_HEIGHT = 240, 160
# One 4bpp bank, including the backdrop behind the live two-line status window.
WORLD_MAP_PALETTE = (
    (24, 56, 96), (72, 152, 224), (88, 168, 232), (112, 208, 240),
    (168, 240, 240), (16, 120, 80), (48, 168, 72), (112, 208, 72),
    (184, 232, 88), (255, 224, 96), (248, 160, 48), (240, 64, 40),
    (120, 88, 80), (192, 152, 88), (184, 208, 232), (255, 255, 248),
)

# Screen positions after a Lambert conformal conic projection (30° and 45°
# standard parallels, 135°E central meridian), rotated 26° clockwise and
# uniformly scaled. Keep the selection sprite and the illustration aligned.
WORLD_MAP_LANDMARKS = {
    "JOHTO": (122, 80),
    "INDIGO": (143, 79),
    "KANTO": (160, 88),
    "HOENN": (77, 84),
    "SINNOH": (202, 25),
    "STADIUM": (194, 109),
}

# Natural Earth 1:10m Admin 0 Countries v5.1.2, Japan exteriors (public domain).
# https://www.naturalearthdata.com/downloads/10m-cultural-vectors/10m-admin-0-countries/
# Offline contours, simplified to 0.27px, stored in quarter pixels. Largest
# rings first: Honshu, Hokkaido, Kyushu, Shikoku, then smaller islands.
_JAPAN_COAST = """
422:309 416:311 418:310 417:307 413:311 409:310 410:308 414:308 412:306 404:305 400:307
397:306 394:305 395:299 391:297 385:299 380:307 377:307 376:311 372:312 375:309 371:301
368:301 370:300 368:298 364:296 363:298 361:295 359:296 358:295 358:293 353:295 351:293
349:287 343:290 342:289 345:287 345:283 348:281 350:275 355:276 352:274 353:273 358:277
358:279 359:277 362:279 361:278 359:279 366:280 375:275 383:277 407:270 415:269 418:266
418:264 428:266 433:265 434:267 439:269 436:271 439:274 446:274 449:277 464:283 474:283
485:289 495:289 496:293 490:296 493:295 492:297 494:299 492:301 495:301 494:298 499:298
499:302 503:302 501:304 504:305 506:304 504:303 506:302 508:305 509:301 514:304 515:300
517:299 517:304 520:300 518:295 519:291 528:284 537:283 551:275 558:267 558:259 562:255
566:254 580:255 582:257 581:259 578:258 575:262 572:261 568:263 567:261 562:265 565:268
567:267 562:275 565:280 569:282 572:281 576:278 590:279 597:277 602:279 613:276 622:271
628:264 641:263 649:259 655:250 661:244 669:240 679:226 682:225 690:212 690:205 684:204
684:198 687:201 694:197 698:189 697:186 699:180 698:178 705:175 707:177 712:176 716:169
717:171 718:170 716:165 718:165 720:161 722:165 725:164 727:166 724:179 726:181 728:180
731:176 735:183 743:175 743:170 742:169 738:171 730:170 739:157 746:168 752:167 744:180
741:194 741:198 744:205 745:213 744:215 745:217 743:219 745:223 743:232 740:237 742:237
742:240 737:242 740:243 734:246 737:246 733:248 734:249 732:250 732:252 730:252 731:254
728:254 730:255 728:255 728:256 725:255 724:258 722:255 721:261 719:259 716:262 716:265
713:265 714:267 711:268 713:271 709:273 711:276 709:276 709:279 708:274 705:272 701:272
700:274 699:271 698:271 697:274 692:277 688:283 687:293 678:314 674:319 669:320 665:323
653:338 651:349 654:362 653:363 647:360 640:363 635:368 632:375 629:376 624:374 618:376
615:379 612:378 610:375 614:375 615:369 618:366 616:363 619:362 620:363 621:361 629:358
628:353 621:353 621:351 620:356 615:356 616:358 614:358 612:362 614:365 611:366 611:368
609:367 610:365 610:360 599:357 596:362 595:361 593:363 591:371 585:374 584:376 578:376
577:372 582:362 584:361 587:362 586:358 578:355 575:359 570:359 568:362 563:364 561:369
555:363 549:362 543:357 526:354 529:351 530:353 538:353 537:349 535:348 533:349 529:347
529:344 531:341 526:345 527:349 524:346 527:338 531:334 529:335 529:334 528:336 522:335
514:343 513:347 521:357 518:363 515:362 517:361 513:359 513:358 500:358 498:361 495:360
495:365 494:363 493:365 489:365 480:373 472:376 473:375 465:368 463:362 466:362 462:357
461:352 459:351 461:348 464:348 463:345 465:343 467:344 465:338 478:335 483:328 478:326
477:327 476:326 471:325 465:316 458:312 453:313 449:310 451:312 445:314 439:311 439:313
442:313 437:316 433:314 432:310 423:310 426:309

892:140 894:141 888:142 883:146 872:144 873:146 868:145 867:147 864:147 862:143 859:147
852:144 849:140 836:142 824:147 815:155 811:163 806:168 801:159 790:148 785:138 778:129
774:127 768:127 752:131 751:130 753:130 749:119 742:116 737:119 733:125 738:133 743:134
746:145 751:151 744:152 740:148 737:148 738:146 737:144 734:147 729:147 726:152 722:152
719:154 715:151 715:146 723:139 726:133 720:120 727:107 734:107 739:105 741:108 750:102 749:92
751:88 755:88 760:98 766:99 766:101 769:103 778:100 782:85 784:83 793:80 798:68 806:58 809:48
809:34 815:27 815:29 819:29 823:27 836:71 843:84 851:93 848:92 849:95 859:98 860:99 857:101
858:102 862:100 863:107 872:112 888:105 893:102 893:105 879:120 881:140 878:138 884:144
884:142 887:140

338:350 338:352 335:352 321:367 321:370 317:375 309:382 306:380 307:377 302:375 299:377
301:380 299:381 301:382 296:382 293:384 282:384 284:382 287:381 293:374 293:366 291:363
295:364 296:366 299:364 299:362 295:360 288:365 286:371 287:375 283:378 281:372 274:369
276:365 274:362 277:364 283:360 285:357 283:350 284:348 285:350 289:340 293:341 302:336
303:337 307:332 308:332 308:331 313:329 306:326 313:326 314:323 312:316 314:310 311:304
306:305 306:311 301:312 302:314 307:317 305:323 298:323 298:319 302:318 299:315 295:314
291:316 285:317 291:314 289:303 293:298 295:301 293:303 294:302 295:304 292:308 293:310
295:309 298:312 297:308 299:305 298:303 295:300 296:298 295:297 294:295 292:292 296:288
299:288 299:290 302:292 302:295 304:291 303:288 304:288 305:290 307:286 309:288 308:290
309:292 315:291 314:289 319:288 319:292 323:292 324:290 322:291 321:288 322:290 326:289
330:286 339:287 342:291 346:290 342:294 344:295 343:303 349:308 356:307 359:310 358:317
356:319 354:318 352:319 349:317 348:321 359:327 354:330 357:332 355:333 358:334 358:335
356:334 354:336 358:340 354:341 353:342 353:343 350:343 347:346 347:344 341:347 339:348
340:350

448:348 449:348 433:351 423:361 420:348 416:344 400:344 394:350 385:352 383:356 381:356
380:362 379:358 375:358 373:355 370:355 375:351 372:348 369:348 371:343 368:342 370:341
372:342 372:340 373:340 372:336 374:339 376:338 376:335 377:334 373:332 377:328 374:326
367:327 363:325 378:325 389:323 393:317 394:317 396:315 402:314 402:312 404:312 405:322
412:323 417:326 422:324 424:321 423:317 426:320 436:319 439:322 442:321 441:324 443:323
447:331 453:333 448:340 450:344 447:346

135:487 132:489 126:489 124:491 113:490 113:496 110:494 107:496 108:498 106:499 100:498
102:494 108:492 109:488 119:488 118:485 119:482 123:487 132:484 134:482

621:251 624:252 620:257 611:257 616:253 614:251 615:248 627:243

207:454 207:455 196:455 195:456 196:458 191:458 191:460 190:454 187:452 191:454 192:453
190:451 192:451 200:451 200:453 205:452 205:454 207:452

470:325 470:327 463:332 463:336 455:336 456:334 454:332 456:331

297:324 294:332 285:334 287:332 286:331 290:331 288:329 292:322

271:405 267:408 263:407 262:406 263:400 268:399

316:244 315:247 309:250 309:252 306:253 307:250 306:251 305:249 309:247 310:243 313:241
317:242

291:395 291:398 287:403 283:405 280:410 276:409 278:405 282:404 284:399

263:300 263:301 260:299 258:301 254:297 259:293 259:295 264:294

305:253 306:254 302:258 298:257 303:250

452:246 449:249 446:246 449:243 452:243

174:464 174:466 170:467 172:459 174:460

303:329 305:330 299:333 300:331 296:331 297:328

275:293 277:294 271:298 272:294 271:292 274:292 275:290 275:291 279:287

296:286 291:290 286:290 286:289 288:291 291:286

803:33 800:35 798:30 801:29

451:319 448:322 448:321 445:321 446:320 444:318 445:317

379:311 379:309 380:308 382:312 387:312 382:314

309:277 306:279 305:276 308:273 310:275

714:118 709:123 709:119

598:377 597:381 595:378 597:376

272:343 272:345 266:348 266:346

800:20 797:27 798:19

158:471 154:472 152:471 153:469

189:459 190:461 186:458 187:454 189:456

584:440 586:442 584:443 583:440
"""

_CHART_FONT = {
    "A": (14,17,17,31,17,17,17), "D": (30,17,17,17,17,17,30),
    "E": (31,16,16,30,16,16,31), "G": (14,17,16,23,17,17,14),
    "H": (17,17,17,31,17,17,17), "I": (7,2,2,2,2,2,7),
    "J": (7,2,2,2,2,18,12), "K": (17,18,20,24,20,18,17),
    "L": (16,16,16,16,16,16,31), "M": (17,27,21,21,17,17,17),
    "N": (17,25,25,21,19,19,17), "O": (14,17,17,17,17,17,14),
    "P": (30,17,17,30,16,16,16), "R": (30,17,17,30,20,18,17),
    "S": (15,16,16,14,1,1,30), "T": (31,4,4,4,4,4,4),
    "U": (17,17,17,17,17,17,14), "W": (17,17,17,21,21,21,10),
    " ": (0,0,0,0,0,0,0),
}
_CHART_LABELS = {"WORLD MAP": (26, 10), "HOENN": (35, 81), "JOHTO": (99, 98),
                 "INDIGO": (134, 98), "KANTO": (174, 77), "SINNOH": (158, 12), "STADIUM": (175, 118)}
_CHART_LABELS_DE = {"WORLD MAP": "WELTKARTE", "STADIUM": "STADION"}
# Slateport, Olivine, Vermilion and Canalave, in that order.
WORLD_PORTS = ((79, 94), (116, 89), (157, 94), (194, 34))


def _coast_pixels():
    land = set()
    for ring in _JAPAN_COAST.strip().split("\n\n"):
        vertices = [tuple(map(int, point.split(":"))) for point in ring.split()]
        edges = list(zip(vertices, vertices[1:] + vertices[:1]))
        pixels = set()
        for y in range(min(y for _, y in vertices) // 4, max(y for _, y in vertices) // 4 + 1):
            scan_y = y * 4 + 2
            stops = sorted(x + (scan_y - v) * (u - x) / (w - v)
                           for (x, v), (u, w) in edges if min(v, w) <= scan_y < max(v, w))
            for left, right in zip(stops[::2], stops[1::2]):
                pixels.update((x, y) for x in range(int(left) // 4, int(right) // 4 + 1)
                              if left <= x * 4 + 2 < right)
        if not pixels:
            pixels.add(tuple(sum(axis) // (4 * len(vertices)) for axis in zip(*vertices)))
        land.update(pixels)
    return land


def _stadium_pixels():
    # Keep the fictional Pacific atoll separate from the projected Japan coastline.
    x, y = WORLD_MAP_LANDMARKS["STADIUM"]
    return {(x + dx, y + dy) for dy, radius in enumerate((3, 6, 8, 9, 10, 10, 11, 11, 10, 9, 8, 6, 3), -6)
            for dx in range(-radius, radius + 1)}


def _chart_ink(text, x, y):
    for char in text:
        width = 3 if char in "I " else 5
        for row, bits in enumerate(_CHART_FONT[char]):
            for col in range(width):
                if bits & 1 << (width - 1 - col):
                    yield x + col, y + row
        x += width + 1


def world_map_highlight(name, *, lang="en"):
    """A transparent 6×2 tile window over exactly one label, in BG0 gold."""
    x, y = _CHART_LABELS[name]
    text = _CHART_LABELS_DE.get(name, name) if lang == "de" else name
    rows = [0] * (6 * 2 * 8)
    for u, v in _chart_ink(text, x, y):
        dx, dy = u - x // 8 * 8, v - y // 8 * 8
        if not (0 <= dx < 48 and 0 <= dy < 16):
            raise ValueError(f"{text} exceeds the selected label window")
        rows[(dy // 8 * 6 + dx // 8) * 8 + dy % 8] |= 5 << (4 * (dx % 8))
    return x // 8, y // 8, rows


def world_map_pixels(*, lang="en"):
    """Render the atlas at native resolution, also usable in stdlib-only tests."""
    width, height = WORLD_MAP_WIDTH, WORLD_MAP_HEIGHT
    pixels = bytearray(width * height)
    land = _coast_pixels() | _stadium_pixels()

    def dot(x, y, color):
        pixels[y*width+x] = color

    def path(*points):
        for (x, y), (u, v) in zip(points, points[1:]):
            n = max(abs(u-x), abs(v-y))
            for i in range(n):
                yield x + round(i*(u-x)/n), y + round(i*(v-y)/n)
        yield points[-1]

    def stamp(x, y, rows, *, terrain=False):
        for dy, row in enumerate(rows):
            for dx, color in enumerate(row):
                if color != "." and (not terrain or (x+dx, y+dy) in land):
                    dot(x+dx, y+dy, int(color, 16))

    def label(text, x, y, color=15):
        ink = list(_chart_ink(text, x, y))
        for u, v in ink:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    dot(u+dx, v+dy, 0)
        for u, v in ink:
            dot(u, v, color)

    for y in range(2, 126):
        for x in range(2, 238):
            dot(x, y, 1+(y & 1))
    for radius, color in ((4, 3), (2, 4)):
        disk = [(i, j) for i in range(-radius, radius+1) for j in range(-radius, radius+1)
                if i*i+j*j <= radius*radius]
        for x, y in land:
            for dx, dy in disk:
                if 2 <= x+dx < 238 and 2 <= y+dy < 126:
                    dot(x+dx, y+dy, color)
    # Nested contours and a south-facing coastal shadow.
    for x, y in land:
        depth = 0
        for r in range(1, 6):
            if any((x+i, y+j) not in land for i, j in ((r,0),(-r,0),(0,r),(0,-r))):
                break
            depth += 1
        color = (5, 6, 6, 7, 7, 8)[depth]
        if (x, y-1) not in land:
            # Even a one-pixel islet needs contrast against the pale shelf.
            color = 8 if (x, y+1) in land else 5
        # Snowpoint on the northern tip of Hokkaido.
        if x >= 196 and y < 19 + (x // 3) % 3:
            color = 15 if y < 16 + (x // 2) % 3 else 14
        dot(x, y, color)

    # Relief stays inside the coast, even on the narrow peninsulas and Shikoku.
    for x, y in ((82, 88), (96, 84), (106, 83), (101, 72), (112, 74), (122, 87),
                 (153, 77), (165, 73), (177, 47), (195, 27), (214, 32)):
        stamp(x-3, y-2, ("..88...", ".87788.", "8776778", "7665667", ".55.55."), terrain=True)
    # Mt. Chimney above central Kyushu.
    stamp(78, 74, ("..cccc..", ".cbbbac.", ".da99dc.", "dd99adcc", "d9addccc", ".dc..cc."), terrain=True)
    # Coronet, the mountains of Tohoku and the Japan Alps on the Indigo divide.
    for x, y in ((202, 17), (207, 21), (210, 26), (205, 30),
                 (177, 51), (174, 57), (170, 63), (166, 68), (140, 70), (136, 74), (146, 73)):
        stamp(x-4, y, ("....f....", "...ffe...", "..ffefe..", "..9dfcc..", ".99ddccc.", "9addcc5c5"),
              terrain=True)

    # Solid leaders meet the pins under the rail and the live cursor. The
    # Stadium caption sits directly under the atoll, outside the cursor box.
    for name, points in (("HOENN", ((64, 84),)), ("JOHTO", ((122, 97),)),
                         ("INDIGO", ((143, 97),)), ("KANTO", ((173, 80), (169, 80), (161, 88))),
                         ("SINNOH", ((191, 15), (192, 15)))):
        line = list(path(*points, WORLD_MAP_LANDMARKS[name]))
        for x, y in line:
            dot(x+1, y, 0)
            dot(x, y+1, 0)
        for x, y in line:
            dot(x, y, 15)

    # Pacific ferry lanes share junctions south of Shikoku and Tokyo Bay.
    slateport, olivine, vermilion, canalave = WORLD_PORTS
    west, east = (94, 110), (174, 109)
    dashes = set()
    for route in ((slateport, (85, 101), (88, 106), west, (94, 100), (101, 93), (111, 93), olivine),
                  (west, (129, 111), (150, 117), east, (172, 101), (166, 94), vermilion),
                  (east, (179, 109), WORLD_MAP_LANDMARKS["STADIUM"]),
                  (canalave, (194, 41), (202, 49), (217, 49), (224, 56), (224, 86), (209, 104), (201, 109))):
        for i, (x, y) in enumerate(path(*route)):
            if (x, y) not in land and i % 5 < 3:
                dashes.add((x, y))
    for x, y in dashes:
        if (x, y+1) not in land and (x, y+1) not in dashes:
            dot(x, y+1, 0)
        dot(x, y, 15)
    for x, y in WORLD_PORTS:
        stamp(x-2, y-2, (".000.", "0fff0", "0faf0", "0fff0", ".000."))
    # Magnet Train sleepers and rails between Goldenrod and Saffron.
    rail = path(WORLD_MAP_LANDMARKS["JOHTO"], (132, 80), (136, 84), (151, 84),
                (155, 86), WORLD_MAP_LANDMARKS["KANTO"])
    for i, (x, y) in enumerate(rail):
        dot(x, y-1, 0)
        dot(x, y, 12 if i % 3 == 0 else 15)
        dot(x, y+1, 0)
    for name, (x, y) in WORLD_MAP_LANDMARKS.items():
        if name == "STADIUM":
            stamp(x-7, y-5, ("....0000000....", "..00fffffff00..", ".0ffbbbbbbbff0.",
                             "0fb000000000bf0", "0f07788888770f0", "0ef077777770fe0",
                             ".0effffffffee0.", ".0bebbebebbeb0.", "..0bbbbbbbbb0..", "....0000000...."))
        elif name == "INDIGO":
            stamp(x-3, y-3, ("...0...", "..0f0..", ".0f990.", "0f99aa0", ".09aa0.", "..0a0..", "...0..."))
        else:
            stamp(x-3, y-3, ("..000..", ".0ff90.", "0ff9bb0", "0f9bbb0", "0abbbc0", ".0bcc0.", "..000.."))
    # Inset title and a north star.
    for y in range(5, 22):
        for x in range(6, 84):
            if 8 <= x < 82 or 7 <= y < 20:
                dot(x, y, 0 if 6 < y < 20 else 4)
    stamp(10, 8, ("...fff...", ".ffbbbff.", ".fbbbbbf.", "fbbb0bbbf", "0000f0000",
                  "feee0eeef", ".feeeeef.", ".ffeeeff.", "...fff..."))
    # North follows the 26° clockwise rotation of the projection.
    stamp(22, 32, (".................0.....", "................00.....", "...............0f0.....",
                   "..............0f0......", "..............0f0......", ".............0f10......",
                   "............0ff10......", "00000......0ff110......", ".0444000000fff110......",
                   "..01444444fff110.......", "...001144440f110.......", ".....01114999110.......",
                   "......01109990440......", ".......0ee99914440.....", ".......0eee011114400...",
                   ".......0ee33311111140..", "......0eee330000001110.", "......0ee330......00000",
                   "......0ee30............", "......0e30.............", "......0e0..............",
                   "......030..............", ".....0e0...............", ".....00................",
                   ".....0................."))
    label("N", 39, 24)
    for name, (x, y) in _CHART_LABELS.items():
        text = _CHART_LABELS_DE.get(name, name) if lang == "de" else name
        label(text, x, y, 9 if name == "WORLD MAP" else 15)
    for y in (1, 126, 129, 158):
        for x in range(1, 239):
            dot(x, y, 4 if y != 158 else 1)
    for y in range(1, 127):
        dot(1, y, 4)
        dot(238, y, 4)
    return bytes(pixels)


def world_map_assets(*, lang="en"):
    """Pack a native 4bpp character block and 32×32 text-mode screenblock."""
    pixels = world_map_pixels(lang=lang)
    tiles, tilemap = {}, [0] * (32 * 32)
    tiles[bytes(32)] = 0
    for ty in range(WORLD_MAP_HEIGHT // 8):
        for tx in range(WORLD_MAP_WIDTH // 8):
            start = ty * 8 * WORLD_MAP_WIDTH + tx * 8
            tile = bytes(pixels[i] | pixels[i+1] << 4
                         for y in range(8) for i in range(start + y * WORLD_MAP_WIDTH,
                                                         start + y * WORLD_MAP_WIDTH + 8, 2))
            tilemap[ty * 32 + tx] = tiles.setdefault(tile, len(tiles))
    if len(tiles) > 512:
        raise ValueError("World Map tiles exceed one GBA character block")
    palette = [r // 8 | (g // 8) << 5 | (b // 8) << 10 for r, g, b in WORLD_MAP_PALETTE]
    return b"".join(tiles), pack("<1024H", *tilemap), pack("<16H", *palette)


def install_world_map(tree, *, lang="en"):
    gfx = tree / "graphics/horizon_world_map"
    gfx.mkdir(parents=True, exist_ok=True)
    tiles, tilemap, palette = world_map_assets(lang=lang)
    for name, data in zip(("tiles.4bpp", "map.bin", "palette.gbapal"), (tiles, tilemap, palette), strict=True):
        (gfx / name).write_bytes(data)
    marks = "".join(f"    [HORIZON_M5_LANDMARK_{name}] = {{{x}, {y}}},\n"
                    for name, (x, y) in WORLD_MAP_LANDMARKS.items())
    highlights = []
    for name in WORLD_MAP_LANDMARKS:
        left, top, rows = world_map_highlight(name, lang=lang)
        highlights.append(f"    [HORIZON_M5_LANDMARK_{name}] = {{{left}, {top}, {{")
        for i in range(0, len(rows), 8):
            highlights.append("        " + ", ".join(f"0x{row:08X}" for row in rows[i:i+8]) + ",")
        highlights.append("    }},")
    (tree / "include/horizon_m5_world_map_points.h").write_text(
        "/* Generated by the M5 World Map renderer. */\n"
        "static const struct WorldMapPoint sWorldMapPoints[] =\n{\n"
        + marks + "};\nstatic const struct WorldMapLabel sWorldMapLabels[] =\n{\n"
        + "\n".join(highlights) + "\n};\n")
    return dict(width=WORLD_MAP_WIDTH, height=WORLD_MAP_HEIGHT, tiles=len(tiles) // 32,
                palette_colors=len(WORLD_MAP_PALETTE), landmarks=WORLD_MAP_LANDMARKS)


# Only replace text that conflicts with the guest story or the field-action rules.
HOENN_COHESION_TEXT = {
    "LittlerootTown": {
        "LittlerootTown_Text_OurNewHomeLetsGoInside":
            r"HOST: Here we are, {PLAYER}!\nWelcome to LITTLEROOT TOWN.\p"
            r"You must be tired from the ride.\nCome in and I'll show you your room.",
        "LittlerootTown_Text_WaitPlayer": r"HOST: Wait, {PLAYER}!",
        "LittlerootTown_Text_WearTheseRunningShoes":
            r"HOST: Oh! What an adorable POKéMON!\nYou got it from PROF. BIRCH?\p"
            r"Here, take these RUNNING SHOES\nfor the road out of town.",
        "LittlerootTown_Text_ExplainRunningShoes":
            r"HOST: Hold B to run while wearing\nthe RUNNING SHOES.",
        "LittlerootTown_Text_ComeHomeIfAnythingHappens":
            r"Good luck on the road, {PLAYER}.\nThere's a bed here if you need it.",
    },
    "LittlerootTown_BrendansHouse_1F": {
        "PlayersHouse_1F_Text_IsntItNiceInHere": r"HOST: Come in, {PLAYER}.\nMake yourself comfortable.",
        "PlayersHouse_1F_Text_MoversPokemonGoSetClock":
            r"The movers just cleared the stairs.\nYour room is ready, {PLAYER}.\p"
            r"I left a clock up there for you.\nSet it to the local time, would you?",
        "PlayersHouse_1F_Text_ArentYouInterestedInRoom": r"HOST: Want to see where you'll stay?",
        "PlayersHouse_1F_Text_GoSetTheClock": r"HOST: Set the clock upstairs\nwhenever you're ready.",
        "PlayersHouse_1F_Text_OhComeQuickly": r"HOST: {PLAYER}, come see the TV!",
        "PlayersHouse_1F_Text_MaybeDadWillBeOn": r"HOST: Look! It's PETALBURG GYM!\nThe GYM LEADER is on TV!",
        "PlayersHouse_1F_Text_ItsOverWeMissedHim": r"HOST: Oh… We missed the interview.",
        "PlayersHouse_1F_Text_SeeYouHoney": r"HOST: See you later, {PLAYER}!",
        "PlayersHouse_1F_Text_DidYouMeetProfBirch": r"HOST: Have you met PROF. BIRCH?",
        "PlayersHouse_1F_Text_YouShouldRestABit":
            r"HOST: You've been out a while.\nWhy don't you and your team rest?",
        "PlayersHouse_1F_Text_TakeCareHoney": r"HOST: Take care on the road!",
        "PlayersHouse_1F_Text_GotDadsBadgeHeresSomethingFromMom":
            r"HOST: You beat the PETALBURG GYM?\nHere's something to celebrate!",
        "PlayersHouse_1F_Text_DontPushYourselfTooHard":
            r"Don't push yourself too hard.\nYou're welcome to stay here again.",
        "PlayersHouse_1F_Text_IsThatAPokenav":
            r"HOST: Is that a POKéNAV from DEVON?\nLet's put this house in your contacts.\p"
            r"Call if you need a place to rest.",
        "PlayersHouse_1F_Text_RegisteredMom": r"Registered the LITTLEROOT host\nin the POKéNAV.",
        "PlayersHouse_1F_Text_TicketFromBrineyCameForYou":
            r"NORMAN: Good to see you, {PLAYER}.\nThe whole Gym heard about your win.\p"
            r"MR. BRINEY asked me to pass this\nalong when you got back to town.",
        "PlayersHouse_1F_Text_PortsInSlateportLilycove":
            r"NORMAN: A ferry ticket. Ask at\nSLATEPORT or LILYCOVE HARBOR.",
        "PlayersHouse_1F_Text_BetterGetBackToGym":
            r"I'd better get back to the Gym.\nThanks for letting me wait here.",
        "PlayersHouse_1F_Text_DadShouldStayLonger":
            r"HOST: Off to the Gym again. I barely\nhad time to put the kettle on!",
        "PlayersHouse_1F_Text_IsThatABreakingStory": r"HOST: Is that breaking news?",
        "PlayersHouse_1F_Text_WhatColorDidTheySay":
            r"HOST: {PLAYER}, did you catch that?\nWhat color did the announcer say?",
        "PlayersHouse_1F_Text_StillUnknownPokemon":
            r"HOST: I wonder where it will turn up.\nSomeone ought to tell PROF. BIRCH.",
    },
    "LittlerootTown_BrendansHouse_2F": {
        "PlayersHouse_2F_Text_HowDoYouLikeYourRoom":
            r"HOST: Will this room suit you?\nThe movers finished downstairs, too.\p"
            r"Have a look at the desk. I left\nsome things there for your stay.",
    },
    "LittlerootTown_MaysHouse_1F": {
        "RivalsHouse_1F_Text_MayWhoAreYou":
            r"Huh? …Oh, you're {PLAYER}{KUN}.\nPROF. BIRCH told me you'd be staying\l"
            r"here in town. I'm MAY. Glad to meet you!\p"
            r"I want to meet POKéMON all over\nthe world. How about you?\p"
            r"…Oh! I promised to help Dad with\nhis fieldwork. See you later!",
    },
    "LittlerootTown_ProfessorBirchsLab": {
        "LittlerootTown_ProfessorBirchsLab_Text_LikeYouToHavePokemon":
            r"BIRCH: That {STR_VAR_1} trusted you.\nIt's your partner now!\p"
            r"Take it on your HOENN Badge run.\nYou can carry it to the World\l"
            r"Championship when you're ready.",
    },
    "RustboroCity_CuttersHouse": {
        "RustboroCity_CuttersHouse_Text_YouCanPutThisHMToGoodUse":
            r"That determined look… those limber\nsteps… you're a TRAINER, all right.\p"
            r"Here. I have something for you.\nGo on, no need to be shy!",
        "RustboroCity_CuttersHouse_Text_ExplainCut":
            r"CUT clears thin trees. Once you have\nthe STONE BADGE, face a thin tree\l"
            r"and press A. Your team can keep\lall its battle moves.",
    },
    "RustboroCity_PokemonCenter_1F": {
        "RustboroCity_PokemonCenter_1F_Text_HMCutNextDoor":
            r"The man next door showed me CUT.\nNow I can clear those skinny trees\l"
            r"if I earn Roxanne's badge.",
    },
    "GraniteCave_1F": {
        "GraniteCave_1F_Text_ExplainFlash":
            r"FLASH lights up even the darkest\npart of this cave.\p"
            r"With DEWFORD's KNUCKLE BADGE, press\nA in the dark to use FLASH. There's\l"
            r"no need to teach it as a move.",
    },
    "DewfordTown_PokemonCenter_1F": {
        "DewfordTown_PokemonCenter_1F_Text_FaintedMonCanUseHM":
            r"Have you tried FLASH? Once you\nknow the field action and have\l"
            r"the local badge, any partner can\llight up a cave for you.",
    },
    "MauvilleCity_House1": {
        "MauvilleCity_House1_Text_ImRockSmashDudeTakeThis":
            r"Woohoo! They call me ROCK SMASH\nGUY, but I prefer ROCK SMASH DUDE.\p"
            r"Your team looks strong. I like that!\nHere, I've got something for you.",
        "MauvilleCity_House1_Text_ExplainRockSmash":
            r"For ROCK SMASH, once you have\nthe DYNAMO BADGE, press A at a\l"
            r"cracked rock and smash it aside.\pYes, sir! Smash rocks aside!\nWoohoo!",
    },
    "RusturfTunnel": {
        "RusturfTunnel_Text_ExplainStrength":
            r"With a HEAT BADGE and STRENGTH,\nyou can move the big boulders.\p"
            r"Give a boulder a firm push once\nSTRENGTH is active.",
    },
    "PetalburgCity_WallysHouse": {
        "PetalburgCity_WallysHouse_Text_SurfGoAllSortsOfPlaces":
            r"SURF can take you all sorts of places.\nWith your BALANCE BADGE, face the\l"
            r"water and press A at the shore.",
    },
    "Route119": {
        "Route119_Text_MayExplainFly":
            r"MAY: FLY takes you back to places\nyou've already visited. You'll need\l"
            r"FORTREE's FEATHER BADGE first.\pStop by LITTLEROOT sometime. I'd\n"
            r"love to hear how your trip's going!",
        "Route119_Text_BrendanExplainFly":
            r"BRENDAN: With FORTREE's FEATHER\nBADGE, FLY can take you back to\l"
            r"places you've already visited.\pAnyway, I've got to keep moving.",
        "Route119_Text_ThoughtFlyByCatchingBirdMons":
            r"I thought you used FLY by catching\na whole flock of bird POKéMON and\l"
            r"hanging on to them somehow.\pTurns out there's a field action.\n"
            r"I wish I'd known that years ago!",
    },
    "MossdeepCity_StevensHouse": {
        "MossdeepCity_StevensHouse_Text_YouveEarnedHMDive":
            r"STEVEN: {PLAYER}{KUN}… There's little\nin this house, but it's my home.\p"
            r"Thank you for what you did for\nMOSSDEEP. Here. You've earned this.",
    },
    "SootopolisCity": {
        "SootopolisCity_Text_ExplainWaterfallGoToGym":
            r"With WATERFALL and the RAIN\nBADGE, you can climb falling water\l"
            r"while using SURF.\pTo earn that badge, challenge the\nSOOTOPOLIS GYM LEADER. Head through\l"
            r"that door when you're ready.",
    },
}

HOENN_SHARED_TEXT = {
    "data/text/berries.inc": {
        "PetalburgCity_Gym_Text_GiveEnigmaBerry":
            r"NORMAN: Welcome back, {PLAYER}.\nA Trainer brought me a rare BERRY.\p"
            r"Take it with you on the road.",
    },
    "data/text/match_call.inc": {
        "MatchCall_Text_Mom1":
            r"HOST: Hello from LITTLEROOT!\nHow's your journey going?\p"
            r"The POKéMON help with the chores.\nThey keep me company, too.",
        "MatchCall_Text_Mom2":
            r"HOST: I hear you beat NORMAN!\nWord came in from PETALBURG.\p"
            r"Stop by if you're passing through.\nI'd like to hear how it went.",
        "MatchCall_Text_Mom3":
            r"HOST: {PLAYER}, I heard the news!\nCongratulations from LITTLEROOT.\p"
            r"Wear those RUNNING SHOES out.\nYou've still got places to go!",
    },
}


# Change only the field-action clause in badge speeches that also explain trades or TMs.
HOENN_BADGE_CLAUSES = {
    "RustboroCity_Gym_Text_StoneBadgeInfoTakeThis": (
        "RustboroCity_Gym",
        r"It also enables them to use the HM move\n", r"CUT outside of battle.\p",
        r"It also authorizes the CUT field\naction here in HOENN.\p",
    ),
    "DewfordTown_Gym_Text_KnuckleBadgeInfoTakeThis": (
        "DewfordTown_Gym",
        r"And, you'll be able to use the HM move\n", r"FLASH outside of battle.\p",
        r"And you can use the FLASH field\naction in HOENN caves.\p",
    ),
    "MauvilleCity_Gym_Text_ExplainDynamoBadgeTakeThis": (
        "MauvilleCity_Gym",
        r"With the DYNAMO BADGE, POKéMON can\n", r"use ROCK SMASH out of battle.\p",
        r"With the DYNAMO BADGE, you can use\nROCK SMASH here in HOENN.\p",
    ),
    "LavaridgeTown_Gym_1F_Text_ExplainHeatBadgeTakeThis": (
        "LavaridgeTown_Gym_1F",
        r"And, it lets POKéMON use the HM move\n", r"STRENGTH outside of battle.\p",
        r"It lets you move boulders with\nSTRENGTH here in HOENN.\p",
    ),
    "PetalburgCity_Gym_Text_ExplainBalanceBadgeTakeThis": (
        "PetalburgCity_Gym",
        r"POKéMON that know the HM move SURF\n", r"will be able to travel over water.\p",
        r"It also authorizes SURF in HOENN.\nTry it when you reach the shore.\p",
    ),
    "FortreeCity_Gym_Text_ExplainFeatherBadgeTakeThis": (
        "FortreeCity_Gym",
        r"You will also be able to use\n", r"the HM move FLY outside of battle.\p",
        r"It also authorizes FLY in HOENN.\nChoose a place you've visited.\p",
    ),
    "MossdeepCity_Gym_Text_ExplainMindBadgeTakeThis": (
        "MossdeepCity_Gym",
        r"LIZA: It also lets you use the HM move\n", r"DIVE outside of battle.\p",
        r"LIZA: It also authorizes DIVE\nin HOENN's deep water.\p",
    ),
    "SootopolisCity_Gym_1F_Text_ExplainRainBadgeTakeThis": (
        "SootopolisCity_Gym_1F",
        r"The RAIN BADGE also allows the use\n", r"of the HM move WATERFALL to scale\l",
        r"The RAIN BADGE lets you use the\nWATERFALL field action to climb\l",
    ),
}

STADIUM_COHESION_TEXT = {
    "HorizonWorld_ChampionBoardText":
        r"Welcome back, WORLD CHAMPION!\p{STR_VAR_3}\nBoard for the Stadium?",
    "HorizonWorld_RulesText":
        r"REGISTRAR: The stands are full.\nYou're on the card if you want in.\p"
        r"Four singles matches. We heal your\nteam between rounds. Lose or forfeit\l"
        r"and you'll have to start over.\pFirst STEVEN, then LANCE, then\nCYNTHIA. RED has the last room.\p"
        r"Check held items and cure status.\nWatch for hazards when switching.\p"
        r"Need practice? Gym Leaders offer\nrematches up to Lv. 76.\p"
        r"Shall I announce your name?",
    "HorizonWorld_DefenseText":
        r"Titles won: {STR_VAR_1}\nWho should open your defense?",
    "HorizonWorld_ActiveText":
        r"The crowd's still here.\nPick up where you left off?",
    "HorizonWorld_ForfeitConfirmText":
        r"The south door leads to the lobby.\nForfeit this bracket?",
    "HorizonWorld_RoundFinishedText":
        r"Your team has been healed.\nThe north door is open.",
    "HorizonWorld_CharterText":
        r"The tide's in. Tell me which port\nyou want and we'll cast off.",
    "HorizonWorld_SignText":
        r"WORLD STADIUM LOBBY\nRegister at the north counter.\p"
        r"Healing to the west. Supplies east.\nAsk the sailor about return boats.",
    "HorizonWorld_PlazaInscription":
        r"Crews from four regions built this\npier before the Stadium had a roof.\p"
        r"Each brought a stone from home.\nThe four meet beneath this plaque.",
    "HorizonWorld_PlazaJohtoText":
        r"Lance, the Indigo Champion, is here!\nI know that sound. His dragons just\llanded on the arena floor.",
    "HorizonWorld_PlazaKantoText":
        r"Blue once held the Indigo title.\nNow he's Viridian's Gym Leader.\p"
        r"You beat Red atop Mt. Silver to\nqualify. Now the whole Stadium gets\lto see you face that legend again!",
    "HorizonWorld_PlazaHoennText":
        r"Wallace is Hoenn's Champion now.\nSteven held the title before him.\p"
        r"I'd love to see those two battle.\nWho would set the pace?",
    "HorizonWorld_PlazaSinnohText":
        r"We left CANALAVE before sunrise.\nThe lockkeeper waved us through.\p"
        r"I promised I'd tell her how\nCYNTHIA did.",
    "HorizonWorld_MartText":
        r"Stocking up for the bracket?\nTell me what your team needs.",
    "HorizonWorld_ReminderText":
        r"A partner can forget a good move.\nI'll help yours recall one for free.",
}


def replace_dialogue(source, label, value):
    pattern = rf"(?m)^{re.escape(label)}::?\n(?:[ \t]+\.string [^\n]+\n)+"
    replaced, count = re.subn(pattern, lambda match: match[0].split("\n", 1)[0]
                              + f'\n\t.string "{value}$"\n', source)
    if count != 1:
        raise ValueError(f"{label}: expected exactly one native dialogue block")
    return replaced


def install_hoenn_dialogue(tree):
    for name, dialogues in HOENN_COHESION_TEXT.items():
        path = tree / "data/maps" / name / "scripts.inc"
        source = path.read_text()
        for label, value in dialogues.items():
            source = replace_dialogue(source, label, value)
        path.write_text(source)
    for name, dialogues in HOENN_SHARED_TEXT.items():
        path = tree / name
        source = path.read_text()
        for label, value in dialogues.items():
            source = replace_dialogue(source, label, value)
        path.write_text(source)
    replace_once(tree / "src/pokenav_match_call_data.c",
                 '    .name = COMPOUND_STRING("MOM"),',
                 '#ifdef HORIZON_M5_WORLD\n'
                 '    .name = COMPOUND_STRING("HOST"),\n'
                 '#else\n'
                 '    .name = COMPOUND_STRING("MOM"),\n'
                 '#endif')
    tv = tree / "data/scripts/tv.inc"
    source = tv.read_text()
    old = "\tspecial GetMomOrDadStringForTVMessage\n\tmsgbox gText_MomOrDadMightLikeThisProgram, MSGBOX_DEFAULT"
    if source.count(old) != 2:
        raise ValueError(f"{tv}: expected both idle TV messages")
    tv.write_text(source.replace(old, "\tmsgbox HorizonM5_Text_IdleTV, MSGBOX_DEFAULT")
                  + '\nHorizonM5_Text_IdleTV:\n\t.string "Nothing new is on right now.$"\n')
    replace_once(tree / "data/maps/RusturfTunnel/scripts.inc",
                 "I'd like you to have this HM.", "I'd like you to have this.")
    for floor in (1, 2):
        path = tree / "data/maps" / f"LittlerootTown_MaysHouse_{floor}F" / "scripts.inc"
        if floor == 2:
            replace_once(path, "So your move was today.", "So you arrived today.")
        replace_once(path, "Moved in next door, right?", "Staying next door, right?")
        replace_once(path, "new was moving in next door.", "was coming to stay next door.")
    for name, first, second, value in HOENN_BADGE_CLAUSES.values():
        path = tree / "data/maps" / name / "scripts.inc"
        replace_once(path, f'\t.string "{first}"\n\t.string "{second}"', f'\t.string "{value}"')

    return regional_dialogue_m5.install_hoenn(tree, replace_dialogue)


def stadium_widths(dialogue, scripts):
    """Expand variable lines at maximum name, number and charter widths."""
    widths = {}
    for label, block in re.findall(r'^(\w+)::?\n((?:[ \t]+\.string "[^"\n]*"\n)+)', scripts, re.M):
        text = "".join(re.findall(r'\.string "([^"]*)"', block))
        if not text.endswith("$") or text.count("$") != 1:
            raise ValueError(f"{label}: broken dialogue terminator")
        text = text[:-1].replace("{PLAYER}", "W" * 7)
        if label.endswith("BoardText"):
            text = text.replace("{STR_VAR_3}", max(ENVOY_GREETINGS, key=dialogue.width))
        if label.endswith("Crown"):
            text = text.replace("{STR_VAR_1}", "W" * 12)
        value = "missing" if label.endswith("QualificationStatusText") else "888"
        text = re.sub(r"{STR_VAR_[123]}", value, text)
        lines = re.split(r"\\[nlp]", text)
        if not all(lines) or max(map(dialogue.width, lines)) > 208:
            raise ValueError(f"{label}: empty or overwide dialogue {lines}")
        widths[label] = max(map(dialogue.width, lines))
    return widths


def stadium_common_scripts():
    source = Path(__file__).with_suffix(".inc").read_text()
    for label in ("HorizonWorld_DefeatText", "HorizonWorld_TutorText"):
        source, count = re.subn(rf"(?m)^{label}:\n(?:[ 	]+\.string [^\n]+\n)+\n?", "", source)
        if count != 1:
            raise ValueError(f"{label}: obsolete text block changed")
    for label, value in STADIUM_COHESION_TEXT.items():
        source = replace_dialogue(source, label, value)
    nurse = "HorizonWorld_Nurse::\n"
    if source.count(nurse) != 1:
        raise ValueError("Stadium nurse hook changed")
    source = source.replace(nurse, nurse + "    lock\n    faceplayer\n"
                            "    msgbox HorizonWorld_NurseText, MSGBOX_DEFAULT\n")
    for lid, (prof, _, x, _, greeting, tribute, lab) in enumerate(PROFESSORS, 2):
        inward, outward = ("Right", "Left") if x < 7 else ("Left", "Right")
        source += f"""
HorizonWorld_{prof}::
    msgbox HorizonWorld_{prof}Greeting, MSGBOX_NPC
    end
HorizonWorld_{prof}Greeting:
    .string "{greeting}$"
HorizonWorld_{prof}Tribute:
    applymovement {lid}, HorizonWorld_Step{inward}
    waitmovement {lid}
    msgbox HorizonWorld_{prof}Crown, MSGBOX_DEFAULT
    closemessage
    applymovement {lid}, HorizonWorld_Step{outward}
    waitmovement {lid}
    goto HorizonWorld_Gifts
HorizonWorld_{prof}Crown:
    .string "{tribute}$"
HorizonWorld_{prof}Lab:
    msgbox HorizonWorld_{prof}LabText, MSGBOX_DEFAULT
    return
HorizonWorld_{prof}LabText:
    .string "{lab}$"
"""
    source += r"""

HorizonWorld_NurseText:
    .string "Are you between brackets?\nLet me take a look at your team.$"

HorizonWorld_LabGreeting::
    specialvar VAR_RESULT, HorizonM5_SpecialLabRegion
    switch VAR_RESULT
    case 0, HorizonWorld_ElmLab
    case 1, HorizonWorld_OakLab
    case 2, HorizonWorld_BirchLab
    case 3, HorizonWorld_RowanLab
    return
"""
    source += """
HorizonWorld_BufferEnvoyGreeting:
    specialvar VAR_RESULT, HorizonM5_GetDepartureIndex
    switch VAR_RESULT
"""
    for index in range(len(ENVOY_GREETINGS)):
        source += f"    case {index}, HorizonWorld_BufferEnvoyGreeting{index}\n"
    source += """
    bufferstring STR_VAR_3, HorizonWorld_EnvoyDefaultText
    return

HorizonWorld_EnvoyDefaultText:
    .string "The charter is ready to sail.$"
"""
    for index, greeting in enumerate(ENVOY_GREETINGS):
        source += f"""
HorizonWorld_BufferEnvoyGreeting{index}:
    bufferstring STR_VAR_3, HorizonWorld_Envoy{index}Text
    return

HorizonWorld_Envoy{index}Text:
    .string "{greeting}$"
"""
    return source


def record_envoy_bindings(tree, envoys):
    # Regional conversion can move the Envoy to a different object slot.
    for envoy in envoys:
        path = tree / "data/maps" / envoy["map"] / "map.json"
        data = read(path)
        matches = [(lid, obj) for lid, obj in enumerate(data["object_events"], 1)
                   if obj["script"] == "HorizonWorld_Envoy"]
        if len(matches) != 1 or (matches[0][1]["x"], matches[0][1]["y"]) != tuple(envoy["position"]):
            raise ValueError(f"{envoy['map']}: expected one Envoy in its original slot")
        envoy["local_id"], event = matches[0]
        envoy["script"] = event["script"]


def convert(tree, platinum, heartgold=None, *, lang="en"):
    if Image is None:
        raise ValueError("M5 staging requires Pillow for trainer graphics conversion")
    if heartgold is None:
        # Preserve the shared build driver's source hash and its two-argument
        # call. Read only the pinned Git object, never the donor working tree.
        if "." in __package__:
            from ..gba_build import private_paths
        else:
            from gba_build import private_paths

        root = Path(__file__).resolve().parents[2]
        lock = read(root / "config/gba-engine.lock.json")
        upstream, _ = private_paths(root, lock["base_engine"])
        donor = upstream.parent / "pokeheartgold"
        with tempfile.TemporaryDirectory(prefix="horizon-m5-heartgold-") as work:
            with tempfile.TemporaryFile() as archive:
                subprocess.run(["git", "--no-optional-locks", "archive", lock["donors"]["johto"]["commit"],
                                "--", *HEARTGOLD_DONOR_PATHS], cwd=donor, stdout=archive, check=True)
                archive.seek(0)
                with tarfile.open(fileobj=archive) as bundle:
                    bundle.extractall(work, filter="data")
            return convert(tree, platinum, Path(work), lang=lang)
    cynthia = install_cynthia(tree, platinum)
    portraits = install_front_portraits(tree, platinum, heartgold)
    barry_back = install_barry_back(tree, platinum)
    overworld = install_regional_overworld(tree, platinum, heartgold)
    install_regional_portraits(tree / "src/data/trainers.party")
    # Keep Steven's native slot, party and AI. Only his Meteor Falls class changes.
    steven = "=== TRAINER_STEVEN ===\nName: STEVEN\nClass: "
    replace_once(tree / "src/data/trainers.party", steven + "Rival\n", steven + "Champion\n")
    # M2b/M3 only emit these three legacy control fixtures in native test builds.
    install_regional_portraits(tree / "test/battle/trainer_control.party",
                              optional=("TRAINER_SILVER", "TRAINER_FALKNER", "TRAINER_HORIZON_BARRY"))
    install_regional_portraits(tree / "src/data/battle_partners.party", PARTNER_PORTRAITS)
    link_frlg_objects(tree, FRLG_OVERWORLD, "HORIZON_M5_WORLD", ("NpcPink",))
    overworld_actors, story_maps = install_regional_object_graphics(tree)
    palette_budget = overworld_palette_budget(tree, story_maps)
    groups_path = tree / "data/maps/map_groups.json"
    layouts_path = tree / "data/layouts/layouts.json"
    groups, layouts = read(groups_path), read(layouts_path)
    if len(groups["group_order"]) != GROUP:
        raise ValueError("World Stadium must append after Sinnoh group 0x52")
    sources = {layout["id"]: layout for layout in layouts["layouts"]}
    installed = []

    layout, rows = native_layout(tree, sources, "POKEMON_LEAGUE_1F")
    installed.append(install_room(
        tree, layout, 0, lobby_rows(rows),
        objects=[object_event(x, y, gfx, "HorizonWorld_" + script) for x, y, gfx, script in LOBBY_ACTORS],
        # Warp slot 2 is the floor tile one step inside the Lobby.
        warps=[warp(8, 11, MAP_IDS[6]), warp(9, 11, MAP_IDS[6]), warp(*LOBBY_ENTRY, MAP_IDS[6])],
        signs=[sign(9, 1, "HorizonWorld_StadiumSign")],
    ))
    scripts = ""
    for index, (base, *opponents) in enumerate(ARENAS, 1):
        champion = index == 4
        layout, rows = native_layout(tree, sources, base)
        south = len(rows) - 1
        installed.append(install_room(
            tree, layout, index, arena_rows(rows, champion),
            objects=[object_event(7, 5, "VAR_F", f"HorizonWorldStadium_{ROOMS[index]}_Opponent")],
            warps=[warp(7, south - 1, MAP_IDS[index]), warp(7, 2, MAP_IDS[index + 1])],
            triggers=[trigger(x, south, "HorizonWorld_Forfeit") for x in (6, 7, 8)],
        ))
        scripts += arena_scripts(index, opponents)

    layout, rows = native_layout(tree, sources, "HALL_OF_FAME")
    rows = rows[:8] + rows[12:]
    installed.append(install_room(
        tree, layout, 5, rows,
        objects=[object_event(7, 5, "EXPERT_F", "HorizonWorld_Ceremony"),
                 *(dict(object_event(x, y, gfx, "HorizonWorld_" + prof),
                        movement_type="MOVEMENT_TYPE_FACE_" + ("RIGHT" if x < 7 else "LEFT"))
                   for prof, gfx, x, y, *_ in PROFESSORS)],
        warps=[warp(7, 10, MAP_IDS[5])],
        triggers=[trigger(x, 12, "HorizonWorld_ReturnFromHall") for x in (6, 7, 8)],
    ))
    layout = sources["LAYOUT_BATTLE_FRONTIER_OUTSIDE_WEST"]
    if (layout["primary_tileset"], layout["secondary_tileset"]) != (
            "gTileset_General", "gTileset_BattleFrontierOutsideWest"):
        raise ValueError("World Stadium Plaza source tilesets changed")
    rows = plaza_rows()
    validate_plaza(rows)
    ship = dict(object_event(*PLAZA_SHIP, "SS_TIDAL", "0x0"), elevation=1,
                movement_type="MOVEMENT_TYPE_FACE_RIGHT")
    installed.append(install_room(
        tree, layout, 6, rows,
        objects=[object_event(x, y, gfx, "HorizonWorld_" + script) for x, y, gfx, script in PLAZA_ACTORS] + [ship],
        warps=[warp(*PLAZA_DOOR, MAP_IDS[0], 2)],
        signs=[sign(*PLAZA_PLAQUE, "HorizonWorld_PlazaMonument")],
        border=pack("<4H", *([rows[0][0]] * 4)), outdoor=True,
    ))

    group_name = "gMapGroup_WorldChampionship"
    groups["group_order"].append(group_name)
    groups[group_name] = [name for name, _ in installed]
    layouts["layouts"].extend(layout for _, layout in installed)
    write_json(groups_path, groups)
    write_json(layouts_path, layouts)

    sections_path = tree / "src/data/region_map/region_map_sections.json"
    sections = read(sections_path)
    sections["map_sections"].extend((
        dict(id=STADIUM, name="WORLD STADIUM"),
        dict(id=HALL, name="HALL OF CHAMPIONS"),
    ))
    write_json(sections_path, sections)
    heals_path = tree / "src/data/heal_locations.json"
    heals = read(heals_path)
    heals["heal_locations"].append(dict(id=HEAL, map=MAP_IDS[0], x=8, y=9,
                                        respawn_map=MAP_IDS[0], respawn_npc="1", respawn_x=3, respawn_y=4))
    if len(heals["heal_locations"]) > 255:
        raise ValueError("World Stadium heal location exceeds the byte-sized table")
    write_json(heals_path, heals)

    envoys = [install_envoy(tree, sources, *envoy) for envoy in ENVOYS]
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n"
           "\tdef_special HorizonM5_SpecialHomeProfessor\n\tdef_special HorizonM5_SpecialLabRegion\n.endif")
    lab = "\tmsgbox HorizonM5_Text_ProfessorWorldChampion, MSGBOX_DEFAULT\n"
    replace_once(tree / "data/scripts/horizon_m3.inc", lab, lab + "\tcall HorizonWorld_LabGreeting\n")
    common = stadium_common_scripts()
    stock = "".join(f"    .2byte ITEM_{item}\n" for item in MART_ITEMS)
    script_path = "data/scripts/horizon_world_championship.inc"
    (tree / script_path).write_text(common + scripts + tutor_scripts() + "\n    .align 2\n"
                                    + "HorizonWorld_MartStock:\n" + stock + "    pokemartlistend\n")
    append(tree / "data/event_scripts.s", f'    .include "{script_path}"')
    german_quote = install_german_quote(tree)
    alt_species_names = install_alt_species_names(tree, lang=lang)
    from .kanto_living_m5 import Dialogue
    widths = stadium_widths(Dialogue(tree), (tree / script_path).read_text())
    prepare_regional_maps(tree)
    report = dict(german_quote=german_quote, alt_species_names=alt_species_names, stadium_widths=widths, maps={name: GROUP * 256 + i for i, name in enumerate(MAP_IDS)}, envoys=envoys,
                  cynthia=cynthia, portraits=portraits, barry_back=barry_back, regional_portraits=REGIONAL_PORTRAITS,
                  world_map=install_world_map(tree, lang=lang),
                  partner_portraits=PARTNER_PORTRAITS, overworld=overworld, overworld_actors=overworld_actors,
                  overworld_palette_budget=palette_budget)
    definitions = "\n".join((tree / path).read_text() for path in (
        "include/constants/opponents.h", "include/horizon_gba_trainer_ids.h"))
    trainer_ids = {name: int(number) for name, number in re.findall(r"^#define (TRAINER_\w+) +(\d+)\b", definitions, re.M)}
    report["regional_trainer_ids"] = {name: trainer_ids[name] for name in REGIONAL_PORTRAITS}
    partner_ids = re.findall(r"^=== (PARTNER_\w+) ===$", (tree / "src/data/battle_partners.party").read_text(), re.M)
    report["partner_ids"] = {name: partner_ids.index(name) for name in PARTNER_PORTRAITS}
    report["johto_polish"] = convert_johto_hns(tree)
    # Sync Johto envoy & regional overworld actor metadata in the M5 receipt after HnS remapping.
    for envoy_rec in report["envoys"]:
        hname = envoy_rec["map"].removeprefix("Johto_")
        if hname in report["johto_polish"]["envoys"]:
            ex, ey = report["johto_polish"]["envoys"][hname]
            envoy_rec["position"] = (ex, ey)
            envoy_rec["approach"] = (ex, ey + 1)
        if hname in report["johto_polish"].get("envoy_entries", {}):
            envoy_rec["entry"] = tuple(report["johto_polish"]["envoy_entries"][hname])
    johto_map_dirs = ["Johto_" + entry["name"] for entry in read(tree / "m4-johto-conversion-maps.json")] + [
        "Johto_MtSilverSummit",
        "Kanto_Route28_Link",
    ]
    johto_maps_by_id = {read(tree / "data/maps" / name / "map.json")["id"]: read(tree / "data/maps" / name / "map.json")
                        for name in johto_map_dirs}
    unified_gym_maps = {
        "MAP_JOHTO_AZALEA_TOWN_GYM_ARENA": "MAP_JOHTO_AZALEA_TOWN_GYM",
        "MAP_JOHTO_MAHOGANY_TOWN_GYM_LEADER_ROOM": "MAP_JOHTO_MAHOGANY_TOWN_GYM",
    }
    for actor_rec in report["overworld_actors"]:
        if actor_rec["map"] in unified_gym_maps:
            actor_rec["map"] = unified_gym_maps[actor_rec["map"]]
        md = johto_maps_by_id.get(actor_rec["map"])
        if md is not None:
            for idx, obj in enumerate(md["object_events"], 1):
                if obj.get("script") == actor_rec["script"]:
                    actor_rec["x"], actor_rec["y"], actor_rec["local_id"] = obj["x"], obj["y"], idx
                    break
    for old_mid, new_mid in unified_gym_maps.items():
        if old_mid in report["overworld_palette_budget"]:
            report["overworld_palette_budget"].pop(old_mid)
            report["overworld_palette_budget"][new_mid] = report["johto_polish"]["obj_palette_budget"][new_mid]
    # Convert 53 Pokémon actors on pre-Morti M4 coordinates first, then run full 355-map Morti Sinnoh overhaul
    pokemon_actors = polish_sinnoh_actors(tree)
    report["sinnoh_polish"] = convert_sinnoh_morti(tree)
    world_consistency_m5.move_residents(tree)
    # Sync Sinnoh regional overworld actor & Pokémon actor coordinates in the M5 receipt after Morti remapping.
    sinnoh_map_dirs = [name for group in groups["group_order"] for name in groups[group]
                       if name.startswith("Sinnoh_")]
    sinnoh_maps_by_id = {read(tree / "data/maps" / name / "map.json")["id"]: read(tree / "data/maps" / name / "map.json")
                         for name in sinnoh_map_dirs}
    matched_sinnoh_lids: dict[str, set[int]] = {}
    for actor_rec in report["overworld_actors"]:
        md = sinnoh_maps_by_id.get(actor_rec["map"])
        if md is not None:
            used_lids = matched_sinnoh_lids.setdefault(actor_rec["map"], set())
            match = next(
                (
                    (idx, obj)
                    for idx, obj in enumerate(md["object_events"], 1)
                    if idx not in used_lids
                    and obj.get("script") == actor_rec["script"]
                    and obj.get("graphics_id") == actor_rec.get("graphics_id")
                ),
                None,
            )
            if match is None:
                match = next(
                    (
                        (idx, obj)
                        for idx, obj in enumerate(md["object_events"], 1)
                        if idx not in used_lids and obj.get("script") == actor_rec["script"]
                    ),
                    None,
                )
            if match is not None:
                idx, obj = match
                actor_rec["x"], actor_rec["y"], actor_rec["local_id"] = obj["x"], obj["y"], idx
                used_lids.add(idx)
    for finding, fdata in pokemon_actors.items():
        md = read(tree / "data/maps" / ("Sinnoh_" + fdata["map"]) / "map.json")
        remapped_actors = []
        for actor in fdata["actors"]:
            lid = actor["local_id"]
            if 1 <= lid <= len(md["object_events"]):
                remapped_actors.append(dict(local_id=lid, **md["object_events"][lid - 1]))
            else:
                remapped_actors.append(actor)
        fdata["actors"] = remapped_actors
    report["sinnoh_polish"]["pokemon_actors"] = pokemon_actors
    report["sinnoh_polish"]["findings"].update(pokemon_actors)
    report["kanto_home"] = install_kanto_home(tree)
    report["title"] = install_title(tree, lang=lang)
    report["intro"] = install_intro(tree)
    install_career_card(tree)
    report["kanto_polish"] = polish_kanto(tree)
    report["visual_cohesion"] = install_visual_cohesion(tree)
    # Keep the native Rival class (and its payout). Only Horizon's two
    # dedicated rival portraits get the named class in battle messages.
    fallback = "    else\n        toCpy = gTrainerClasses[GetTrainerClassFromId(trainerId)].name;"
    replace_once(tree / "src/battle_message.c", fallback, """#ifdef HORIZON_M5_WORLD
    else if (GetTrainerClassFromId(trainerId) == TRAINER_CLASS_RIVAL
          && (GetTrainerPicFromId(trainerId) == TRAINER_PIC_HORIZON_SILVER
           || GetTrainerPicFromId(trainerId) == TRAINER_PIC_HORIZON_BARRY))
    {
        static const u8 sRival[] = _("RIVAL");
        toCpy = sRival;
    }
#endif
""" + fallback)
    install_opening(tree)
    # Classify native fixtures before the living-world pass assigns general notices.
    props = props_m5.Fixtures(tree)
    props_m5.kanto_signs(props)
    props.flush()
    report["kanto_living"] = install_kanto_living(tree, overworld_palette_budget)
    report["kanto_story"] = install_kanto_story(tree, report["kanto_living"])
    report["johto_living"] = install_johto_living(tree, overworld_palette_budget)
    report["johto_story"] = install_johto_story(tree, report["johto_living"], overworld_palette_budget)
    report["sinnoh_living"] = install_sinnoh_living(tree, overworld_palette_budget)
    report["sinnoh_story"] = install_sinnoh_story(tree, report["sinnoh_living"])
    report["kanto_legendaries"] = install_kanto_legendaries(tree, overworld_palette_budget)
    victory_road = report["kanto_legendaries"]["encounters"]["Moltres"]["map"]
    report["johto_living"]["obj_palettes"][victory_road] = report["kanto_legendaries"]["obj_palettes"][victory_road]
    report["overworld_actors"] = [actor for actor in report["overworld_actors"]
                                  if actor["script"] != ROWAN_DEBRIEF]
    report["sinnoh_polish"]["actors_by_map_script"].pop(f"MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB:{ROWAN_DEBRIEF}")
    report["sinnoh_polish"]["story_actors"].pop("RowanDebrief")
    report["johto_polish"]["obj_palette_budget"] = report["johto_living"]["obj_palettes"]
    report["johto_m92"] = install_johto_m92(tree, overworld_palette_budget)
    report["johto_m93"] = install_johto_m93(tree, overworld_palette_budget)
    report["sinnoh_m94a"] = install_sinnoh_m94(tree, overworld_palette_budget)
    report["sinnoh_m94b"] = install_battle_zone(tree, overworld_palette_budget)
    install_intercepts(tree, report, overworld_palette_budget)
    from . import field_obstacles_m5, rock_climb_m5
    report["field_obstacles"] = field_obstacles_m5.install(tree, report, overworld_palette_budget)
    report["rock_climb"] = rock_climb_m5.install(tree)
    register_story_sprites(tree, report)
    from . import kanto_parity_m5, johto_parity_m5, sinnoh_parity_m5
    report["kanto_parity"] = kanto_parity_m5.install(tree, report, overworld_palette_budget)
    report["johto_parity"] = johto_parity_m5.install(tree, report, overworld_palette_budget)
    report["sinnoh_parity"] = sinnoh_parity_m5.install(tree, report, overworld_palette_budget)
    from . import donor_items_m5, johto_items_m5, kanto_items_m5, sinnoh_items_m5
    # Reserve the released meters and relays before placing items. A hidden
    # treasure can share a walkable approach, never the fixture's BG event.
    props_m5.kanto_equipment(props)
    props_m5.johto(props)
    props_m5.sinnoh(props)
    props.flush()
    donor_items_m5.install(tree)
    report["kanto_items"] = kanto_items_m5.install(tree, report, overworld_palette_budget)
    report["johto_items"] = johto_items_m5.install(tree, report, overworld_palette_budget)
    report["sinnoh_items"] = sinnoh_items_m5.install(tree, report, overworld_palette_budget)
    house = "MAP_SINNOH_CANALAVE_CITY_SAILOR_ELDRITCH_HOUSE"
    report["sinnoh_living"]["obj_palettes"][house] = report["sinnoh_m94a"]["obj_palettes"][house]
    for key in ("sinnoh_living", "sinnoh_m94a"):
        palettes = report[key]["obj_palettes"]
        palettes.update({name: count for name, count in report["sinnoh_m94b"]["obj_palettes"].items()
                         if name in palettes})
    report["johto_living"]["obj_palettes"].update({name: count for name, count in report["johto_m93"]["obj_palettes"].items()
                                                if name in report["johto_living"]["obj_palettes"]})
    m92_palettes = report["johto_m92"]["obj_palettes"]
    m92_palettes.update({name: count for name, count in report["johto_m93"]["obj_palettes"].items()
                         if name in m92_palettes})
    for region in ("sinnoh", "kanto"):
        if region == "sinnoh":
            names = [name for group in groups["group_order"] for name in groups[group]
                     if name.startswith("Sinnoh_")]
        else:
            regional_ids = set(read(tree / "m4-kanto-runtime-budget.json")["maps"])
            names = [name for group in groups["group_order"] for name in groups[group]
                     if (name.startswith("Kanto_") or name.endswith("_Frlg"))
                     and (name.startswith("Kanto_") or read(tree / "data/maps" / name / "map.json")["id"] in regional_ids)]
        palettes = overworld_palette_budget(tree, {name: read(tree / "data/maps" / name / "map.json") for name in names})
        if max(palettes.values()) > 14:
            raise ValueError(f"{region} exceeds 14 simultaneous OBJ palettes")
        report[region + "_polish_obj_palette_budget"] = palettes
        if region == "sinnoh":
            report["sinnoh_polish"]["obj_palette_budget"] = palettes
            report["sinnoh_polish"]["finding_counts"] = dict(Counter(
                key.split("-")[1] for key in report["sinnoh_polish"]["findings"]))
        else:
            for evidence in report["kanto_polish"].values():
                evidence["obj_palettes"] = palettes[evidence["map"]]
    hoenn_width = install_hoenn_dialogue(tree)
    regional_services_m5.install(tree)
    story_statics_m5.install(tree)
    report["regional_dialogue_max_px"] = max(hoenn_width, regional_dialogue_m5.install(tree))
    record_envoy_bindings(tree, envoys)
    stadium_maps = {name: read(tree / "data/maps" / name / "map.json") for name, _ in installed}
    report["stadium_obj_palettes"] = overworld_palette_budget(tree, stadium_maps)
    report["consistency"] = world_consistency_m5.install(tree)
    report["fixtures"] = props.finish()
    from . import regional_music_m189
    report["regional_music"] = regional_music_m189.install(tree)
    report["hoenn_legendaries"] = install_hoenn_legendaries(tree)
    from . import career_m5
    report["m161"] = career_m5.install(tree, overworld_palette_budget)
    from . import services_m163
    report["m163"] = services_m163.install(tree, overworld_palette_budget)
    from . import pokedex_m164
    report["m164"] = pokedex_m164.install(tree, overworld_palette_budget)
    from . import dungeons_m165
    report["m165"] = dungeons_m165.install(tree, overworld_palette_budget)
    from . import interiors_m166
    report["m166"] = interiors_m166.install(tree, overworld_palette_budget)
    from . import mythicals_m186
    report["m186"] = mythicals_m186.install(tree, overworld_palette_budget)
    from . import hgss_postgame_m23
    report["m23"] = hgss_postgame_m23.install(tree, overworld_palette_budget)
    report["m186"]["actors"]["CelebiCall"]["script"] = "HorizonM23_Shrine"
    report["partner_ids"]["PARTNER_SILVER"] = 5
    report["partner_portraits"] = {**PARTNER_PORTRAITS, "PARTNER_SILVER": "Horizon Silver"}
    from . import sinnoh_postgame_m24
    report["m24"] = sinnoh_postgame_m24.install(tree, overworld_palette_budget)
    report["partner_ids"].update(PARTNER_BARRY_POSTGAME=6, PARTNER_BUCK_STARK=7)
    report["partner_portraits"].update(PARTNER_BARRY_POSTGAME="Horizon Barry", PARTNER_BUCK_STARK="Horizon Buck")
    # Assign music once, including all appended stores, cabins and mythical maps.
    report["regional_bgm"] = install_regional_bgm(tree)
    report["regional_maps"], report["native_charts"] = region_charts_m5.install(tree)
    from . import field_animations_m5, doors_m5
    field_animations_m5.install(tree)
    doors_m5.install_treads(tree)
    report["doors"] = doors_m5.install_doors(tree)
    from . import scene_details_m5
    report["scene_details"] = scene_details_m5.install(tree)
    from . import route_accents_m5
    report["route_accents"] = route_accents_m5.install(tree)
    # mapjson indexes this final array from one, retaining NULL holes.
    report["layout_count"] = len(read(layouts_path)["layouts"])
    (tree / "include/horizon_m5_layout_count.h").write_text(
        f'#ifdef HORIZON_M5_WORLD\n#define HORIZON_M5_LAYOUT_COUNT {report["layout_count"]}\n#endif\n')
    write_json(tree / "m5-world-championship-receipt.json", report)
    return report
