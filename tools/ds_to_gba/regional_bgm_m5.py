"""Assign native and Horizon songs to the final M5 regional map roster."""

from collections import Counter
import json
import re

from .pilot import write_json
from .regional_music_m189 import SONGS

REGIONAL_TOTALS = {"Johto": 219, "Sinnoh": 417}
DEFAULTS = {"MUS_LITTLEROOT", "MUS_ROUTE101"}
ROUTE28 = ("Kanto_Route28_Link", "MUS_HORIZON_ROUTE26")
KANTO_INTERIORS = {
    "Kanto_SaffronCity_MagnetTrainStation_1F": "MUS_RG_SILPH",
    "Kanto_VermilionCity_HarborGate": "MUS_RG_VERMILLION",
    "Kanto_LavenderTown_RadioTower_1F": "MUS_RG_LAVENDER",
}

# The source games deliberately share themes (e.g. Violet/Olivine and
# Pastoria/Solaceon). Longest match wins, including inside multipart caves.
JOHTO = {
    "new_bark": "NewBarkTown",
    "elm_lab": "NewBarkTown_ElmsLab",
    "cherrygrove": "CherrygroveCity MahoganyTown",
    "azalea": "AzaleaTown BlackthornCity",
    "violet": "VioletCity OlivineCity OlivineHarbor",
    "ecruteak": "EcruteakCity",
    "dance_theater": "EcruteakCity_DanceTheater",
    "goldenrod": "GoldenrodCity",
    "rocket_takeover": "RadioTower GoldenrodCity_UndergroundStorage GoldenrodCity_UndergroundSwitches",
    "ss_aqua": "SSAqua",
    "cianwood": "CianwoodCity",
    "route42": "LakeOfRage",
    "route34": ("IlexForest_North_Gatehouse IlexForest_South_Gatehouse Gate_RuinsOfAlph_Route36 "
                "NationalPark_East_Gatehouse NationalPark_South_Gatehouse VioletCity_West_Gatehouse"),
    "route30": "Gate_RuinsOfAlph_Route32",
    "route26": "VictoryRoad_Gatehouse",
    "national_park": "NationalPark",
    "ice_path": "IcePath DarkCave",
    "union_cave": ("UnionCave IlexForest SlowpokeWell MtMortar TohjoFalls WhirlIslands "
                   "RuinsOfAlph_Outside RuinsOfAlph_Lab"),
    "dragons_den": "DragonsDen",
    "ruins_of_alph": "RuinsOfAlph SinjohRuins_Exterior",
    "hall_of_origin": "SinjohRuins_MystriStage",
    "sprout_tower": "SproutTower",
    "burned_tower": "BurnedTower",
    "bell_tower": "TinTower BellchimeTrail",
    "lighthouse": "OlivineLighthouse MtSilver",
    "team_rocket_hq": "RocketHQ",
    "johto_victory_road": "VictoryRoad",
    "johto_hall_of_fame": "IndigoPlateau_HallOfFame",
    "pokemon_league": "IndigoPlateau",
}

SINNOH = {
    "twinleaf": "TwinleafTown",
    "lab": "SandgemTown_RowansLab SandgemTown_PokemonResearchLab",
    "sandgem": "SandgemTown",
    "floaroma": "FloaromaTown FloaromaMeadow FlowerShop FlowerParadise",
    "pastoria": "PastoriaCity SolaceonTown PokemonDayCare",
    "jubilife": "JubilifeCity PoketchCo TrainersSchool",
    "jubilife_tv": "JubilifeTV",
    "oreburgh": "OreburghCity MiningMuseum",
    "eterna": "EternaCity CycleShop CelesticTown",
    "hearthome": "HearthomeCity",
    "contest": "ContestHall",
    "veilstone": "VeilstoneCity",
    "sunyshore": "SunyshoreCity SunyshoreMarket VistaLighthouse",
    "canalave": "CanalaveCity CanalaveHarbor CanalaveLibrary",
    "snowpoint": "SnowpointCity",
    "battle_hall": "FightArea_FrontierGate",
    "fight_area": "FightArea SurvivalArea",
    "eterna_forest": "EternaForest SolaceonRuins FullmoonIsland SnowpointTemple Route209_LostTower",
    "old_chateau": "OldChateau TurnbackCave CanalaveCity_HarborInn NewmoonIsland",
    "oreburgh_mine": "OreburghMine IronIsland FuegoIronworks_Building",
    "cave": "OreburghGate RavagedPath WaywardCave MtCoronet",
    "mt_coronet": "MtCoronet_1F_TunnelRoom MtCoronet_Outside MtCoronet_4F MtCoronet_5F MtCoronet_6F MtCoronet_7F",
    "stark_mountain": "StarkMountain",
    "lake_caverns": "VerityCavern AcuityCavern ValorCavern",
    "galactic_lobby": "TeamGalacticEternaBuilding GalacticHQ_1F ValleyWindworks_Building LakeValorDrained",
    "galactic_hq": "GalacticHQ",
    "galactic_control": "GalacticHQ_ControlRoom GalacticHQ_Laboratory",
    "sinnoh_victory_road": "VictoryRoad",
    "sinnoh_hall_of_fame": "PokemonLeague_HallOfFame PokemonLeague_HallwayToHallOfFame",
    "league_inside": "PokemonLeague",
    "spear_pillar": "SpearPillar",
    "distortion_world": "DistortionWorld",
    "hall_of_origin": "HallOfOrigin",
    "lake": "LakeVerity LakeAcuity LakeValor",
    "route201": "VerityLakefront",
    "route203": "IronIsland_House",
    "route205": "Route211_West ValleyWindworks_Outside FuegoIronworks_Outside EternaForest_Outside",
    "route209": "PokemonMansion TrophyGarden",
    "route210": "SpringPath SendoffSpring Cafe",
    "route213": "ResortArea ValorLakefront GrandLakeValorLakefront GrandLakeRoute213 Restaurant FootstepHouse",
    "route216": "AcuityLakefront",
    "route225": "StarkMountain_Outside",
}

ROUTES = {
    "Johto": {
        26: (26, 27, 28), 29: (29,), 30: (30, 31, 32, 33), 34: (34, 35, 36, 37, 40, 41, 45, 46),
        38: (38, 39), 42: (42, 43, 44),
    },
    "Sinnoh": {
        201: (201, 202, 219), 203: (203, 204, 218), 205: (205,), 206: (206, 207, 208, 220, 221),
        209: (209, 212, 222), 210: (210, 211, 214, 215, 223, 224), 213: (213,), 216: (216, 217),
        225: (225, 226, 227), 228: (228, 229, 230),
    },
}


def compact(name):
    return name.replace("_", "").casefold()


THEMES = {region: sorted(((compact(area), "MUS_HORIZON_" + song.upper())
                          for song, names in areas.items() for area in names.split()),
                         key=lambda row: -len(row[0]))
          for region, areas in (("Johto", JOHTO), ("Sinnoh", SINNOH))}

# Exact donor headers take precedence over facility and area families.
LANDMARKS = {
    ("Johto", "goldenrodcitydepartmentstoreb1f"): "MUS_HORIZON_GOLDENROD",
    ("Johto", "mtsilveroutside"): "MUS_HORIZON_POKEMON_LEAGUE",
    ("Johto", "mtsilversummit"): "MUS_NONE",
    ("Sinnoh", "veilstonecitygalacticwarehouse"): "MUS_HORIZON_VEILSTONE",
    ("Sinnoh", "maniactunnel"): "MUS_HORIZON_ETERNA_FOREST",
    ("Sinnoh", "survivalareabattleground"): "MUS_HORIZON_FIGHT_AREA",
    ("Sinnoh", "foreignbuilding"): "MUS_NONE",
}


def track_for(region, name):
    key = compact(name)
    if (region, key) in LANDMARKS:
        return LANDMARKS[region, key]
    if region == "Johto":
        # These labels describe services inside the League lobby, the
        # pharmacy and a souvenir shop. Their original area theme continues.
        if key == "indigoplateaupokemoncenter1f":
            return "MUS_HORIZON_POKEMON_LEAGUE"
        if key == "cianwoodcitymart":
            return "MUS_HORIZON_CIANWOOD"
        if key == "mahoganytownmart":
            return "MUS_HORIZON_CHERRYGROVE"
    if "pokemoncenter" in key or "pokecenter" in key:
        return "MUS_HORIZON_POKE_CENTER" if region == "Johto" else "MUS_HORIZON_POKECENTER"
    if key.endswith("mart") or key.startswith(("veilstonestore", "goldenrodcitydepartmentstore")):
        return "MUS_HORIZON_POKE_MART" if region == "Johto" else "MUS_HORIZON_SINNOH_MART"
    if "gym" in key:
        return "MUS_HORIZON_" + region.upper() + "_GYM"
    if region == "Sinnoh":
        if key == "pokemonleague":
            return "MUS_HORIZON_LEAGUE_OUTSIDE"
        if key == "ironisland":
            return "MUS_HORIZON_ROUTE203"
    for area, song in THEMES[region]:
        if key.startswith(area):
            return song
    route = re.match(r"route(\d+)", key)
    if route:
        for theme, numbers in ROUTES[region].items():
            if int(route[1]) in numbers:
                return f"MUS_HORIZON_ROUTE{theme}"
    raise ValueError(f"No {region} BGM assigned to {name}")


def song_ids(header):
    return {name: int(number, 0) for name, number in
            re.findall(r"^#define (MUS_\w+)\s+(0x[0-9A-Fa-f]+|[0-9]+)\b", header, re.M)}


def install(tree):
    maps = tree / "data/maps"
    groups = json.loads((maps / "map_groups.json").read_text())
    dirs = [name for group in groups["group_order"] for name in groups[group]]
    songs = song_ids((tree / "include/constants/songs.h").read_text())

    def assign(name, song):
        number = songs.get(song, 0)
        valid = SONGS.get(song) == number if song.startswith("MUS_HORIZON_") else 350 <= number <= 558
        if song == "MUS_NONE":
            valid = number == 0xFFFF and name in ("Johto_MtSilverSummit", "Sinnoh_FOREIGN_BUILDING")
        if song in DEFAULTS or not valid:
            raise ValueError(f"{name}: {song} is not a curated BGM")
        path = maps / name / "map.json"
        data = json.loads(path.read_text())
        data["music"] = song
        row = dict(map=data["id"], song=song, song_id=number)
        night = song + "_NIGHT"
        if night in SONGS:
            if songs.get(night) != SONGS[night]:
                raise ValueError(f"{name}: missing or misnumbered {night}")
            data["night_music"] = night
            row.update(night_song=night, night_song_id=songs[night])
        elif song in SONGS or song == "MUS_NONE":
            data.pop("night_music", None)
        write_json(path, data)
        return row

    report = {}
    for region, count in REGIONAL_TOTALS.items():
        names = [name for name in dirs if name.startswith(region + "_")]
        if len(names) != count or len(set(names)) != count:
            raise ValueError(f"{region}: expected {count} unique linked maps, found {len(names)}")
        rows = {name: assign(name, track_for(region, name.split("_", 1)[1])) for name in names}
        report[region] = dict(maps=rows, tracks=dict(Counter(row["song"] for row in rows.values())))
    report["route28"] = assign(*ROUTE28)
    report["kanto_interiors"] = {name: assign(name, track) for name, track in KANTO_INTERIORS.items()}
    return report
