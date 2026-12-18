"""Assign native and Horizon songs to the final M5 regional map roster."""

from collections import Counter
import json
import re

from .pilot import write_json
from .regional_music_m189 import SONGS

REGIONAL_TOTALS = {"Johto": 197, "Sinnoh": 411}
DEFAULTS = {"MUS_LITTLEROOT", "MUS_ROUTE101"}
ROUTE28 = ("Kanto_Route28_Link", "MUS_RG_ROUTE3")
KANTO_INTERIORS = {
    "Kanto_SaffronCity_MagnetTrainStation_1F": "MUS_RG_SILPH",
    "Kanto_VermilionCity_HarborGate": "MUS_RG_VERMILLION",
    "Kanto_LavenderTown_RadioTower_1F": "MUS_RG_LAVENDER",
}

# Match area names and their interiors. Specific subareas take precedence over
# the town, dungeon, or route they belong to.
JOHTO = {
    "NewBarkTown_ElmsLab": "MUS_BIRCH_LAB",
    "NewBarkTown": "MUS_HORIZON_NEW_BARK",
    "CherrygroveCity": "MUS_HORIZON_CHERRYGROVE",
    "AzaleaTown": "MUS_HORIZON_AZALEA",
    "MahoganyTown": "MUS_HORIZON_CHERRYGROVE",
    "VioletCity": "MUS_HORIZON_VIOLET",
    "EcruteakCity_DanceTheater": "MUS_RG_SEVII_45",
    "EcruteakCity": "MUS_HORIZON_ECRUTEAK",
    "GoldenrodCity_Underground": "MUS_RG_SILPH",
    "GoldenrodCity": "MUS_HORIZON_GOLDENROD",
    "OlivineCity": "MUS_HORIZON_VIOLET",
    "OlivineHarbor": "MUS_SLATEPORT",
    "CianwoodCity": "MUS_DEWFORD",
    "BlackthornCity": "MUS_HORIZON_AZALEA",
    "LakeOfRage": "MUS_ROUTE120",
    "IlexForest": "MUS_RG_VIRIDIAN_FOREST",
    "NationalPark": "MUS_HORIZON_NATIONAL_PARK",
    "DarkCave": "MUS_RG_MT_MOON",
    "UnionCave": "MUS_CAVE_OF_ORIGIN",
    "SlowpokeWell": "MUS_ABANDONED_SHIP",
    "MtMortar": "MUS_RG_SEVII_CAVE",
    "IcePath": "MUS_RG_SEVII_DUNGEON",
    "TohjoFalls": "MUS_ROUTE119",
    "DragonsDen": "MUS_MT_PYRE",
    "RuinsOfAlph": "MUS_SEALED_CHAMBER",
    "Gate_RuinsOfAlph": "MUS_SEALED_CHAMBER",
    "WhirlIslands_LugiaChamber": "MUS_UNDERWATER",
    "WhirlIslands": "MUS_RG_SEVII_DUNGEON",
    "SproutTower": "MUS_OCEANIC_MUSEUM",
    "BurnedTower": "MUS_RG_POKE_MANSION",
    "BellchimeTrail": "MUS_MT_PYRE_EXTERIOR",
    "TinTower_RoofDay": "MUS_B_PYRAMID_TOP",
    "TinTower": "MUS_LILYCOVE_MUSEUM",
    "OlivineLighthouse": "MUS_RG_SS_ANNE",
    "RocketHQ": "MUS_RG_ROCKET_HIDEOUT",
    "RadioTower": "MUS_AQUA_MAGMA_HIDEOUT",
    "VictoryRoad": "MUS_RG_VICTORY_ROAD",
    "IndigoPlateau_HallOfFame": "MUS_RG_HALL_OF_FAME",
    "IndigoPlateau_LanceRoom": "MUS_ENCOUNTER_CHAMPION",
    "IndigoPlateau": "MUS_EVER_GRANDE",
    "MtSilverSummit": "MUS_B_PYRAMID_TOP",
    "MtSilver_Outside": "MUS_MT_CHIMNEY",
    "MtSilver_MountainSide": "MUS_MT_CHIMNEY",
    "MtSilver_Snow": "MUS_MT_CHIMNEY",
    "MtSilver": "MUS_VICTORY_ROAD",
}

SINNOH = {
    "TwinleafTown": "MUS_HORIZON_TWINLEAF",
    "SandgemTown_RowansLab": "MUS_RG_OAK_LAB",
    "SandgemTown": "MUS_RG_PALLET",
    "FloaromaTown": "MUS_VERDANTURF",
    "FloaromaMeadow": "MUS_RG_SEVII_123",
    "FlowerShop": "MUS_VERDANTURF",
    "SolaceonTown": "MUS_FALLARBOR",
    "PokemonDayCare": "MUS_FALLARBOR",
    "CelesticTown_Cave": "MUS_SEALED_CHAMBER",
    "CelesticTown": "MUS_SOOTOPOLIS",
    "JubilifeCity": "MUS_HORIZON_JUBILIFE",
    "JubilifeTV": "MUS_HORIZON_JUBILIFE",
    "PoketchCo": "MUS_HORIZON_JUBILIFE",
    "TrainersSchool": "MUS_SCHOOL",
    "OreburghCity": "MUS_RG_PEWTER",
    "MiningMuseum": "MUS_LILYCOVE_MUSEUM",
    "EternaCity": "MUS_HORIZON_ETERNA",
    "CycleShop": "MUS_HORIZON_ETERNA",
    "HearthomeCity": "MUS_HORIZON_HEARTHOME",
    "ContestHall": "MUS_CONTEST_LOBBY",
    "ForeignBuilding": "MUS_HORIZON_HEARTHOME",
    "PastoriaCity_Observatory": "MUS_SAFARI_ZONE",
    "PastoriaCity": "MUS_RG_FUCHSIA",
    "VeilstoneCity_GalacticWarehouse": "MUS_RG_ROCKET_HIDEOUT",
    "VeilstoneCity": "MUS_RG_CELADON",
    "SunyshoreCity": "MUS_RG_VERMILLION",
    "VistaLighthouse": "MUS_RG_SS_ANNE",
    "CanalaveCity": "MUS_SLATEPORT",
    "CanalaveHarbor": "MUS_SLATEPORT",
    "CanalaveLibrary": "MUS_LILYCOVE_MUSEUM",
    "SnowpointCity": "MUS_HORIZON_SNOWPOINT",
    "FightArea_FrontierGate": "MUS_B_FRONTIER",
    "FightArea": "MUS_B_TOWER_RS",
    "SurvivalArea_Battleground": "MUS_B_ARENA",
    "SurvivalArea": "MUS_MT_CHIMNEY",
    "ResortArea": "MUS_RG_SEVII_45",
    "EternaForest": "MUS_RG_VIRIDIAN_FOREST",
    "FullmoonIsland_Forest": "MUS_MT_PYRE_EXTERIOR",
    "FullmoonIsland": "MUS_RG_SEVII_123",
    "OreburghMine": "MUS_RG_MT_MOON",
    "OreburghGate": "MUS_RG_MT_MOON",
    "RavagedPath": "MUS_CAVE_OF_ORIGIN",
    "WaywardCave": "MUS_RG_SEVII_CAVE",
    "MtCoronet_Outside": "MUS_HORIZON_MT_CORONET",
    "MtCoronet": "MUS_HORIZON_MT_CORONET",
    "IronIsland_House": "MUS_DEWFORD",
    "IronIsland": "MUS_ABANDONED_SHIP",
    "StarkMountain": "MUS_B_PYRAMID",
    "SolaceonRuins": "MUS_SEALED_CHAMBER",
    "VerityCavern": "MUS_OCEANIC_MUSEUM",
    "AcuityCavern": "MUS_OCEANIC_MUSEUM",
    "ValorCavern": "MUS_OCEANIC_MUSEUM",
    "SnowpointTemple": "MUS_RG_SEVII_DUNGEON",
    "TurnbackCave_GiratinaRoom": "MUS_CAVE_OF_ORIGIN",
    "TurnbackCave": "MUS_MT_PYRE",
    "Route209_LostTower": "MUS_RG_POKE_TOWER",
    "Route218_GateToJubilifeCity": "MUS_ROUTE110",
    "Route218_GateToCanalaveCity": "MUS_SLATEPORT",
    "Route221_House": "MUS_DEWFORD",
    "OldChateau": "MUS_RG_POKE_MANSION",
    "ValleyWindworks": "MUS_RG_SILPH",
    "FuegoIronworks": "MUS_RG_ROCKET_HIDEOUT",
    "TeamGalacticEternaBuilding": "MUS_AQUA_MAGMA_HIDEOUT",
    "GalacticHQ": "MUS_RG_ROCKET_HIDEOUT",
    "VictoryRoad": "MUS_RG_VICTORY_ROAD",
    "PokemonLeague_HallOfFame": "MUS_HALL_OF_FAME_ROOM",
    "PokemonLeague_ChampionRoom": "MUS_ENCOUNTER_CHAMPION",
    "PokemonLeague": "MUS_EVER_GRANDE",
    "SpearPillar": "MUS_HORIZON_SPEAR_PILLAR",
    "DistortionWorld": "MUS_UNDERWATER",
    "VerityLakefront": "MUS_ROUTE104",
    "LakeVerity": "MUS_HORIZON_LAKE",
    "LakeVerityLowWater": "MUS_CAVE_OF_ORIGIN",
    "LakeAcuity": "MUS_HORIZON_LAKE",
    "AcuityLakefront": "MUS_ROUTE113",
    "LakeValorDrained": "MUS_CAVE_OF_ORIGIN",
    "LakeValor": "MUS_HORIZON_LAKE",
    "ValorLakefront": "MUS_ROUTE120",
    "GrandLakeValorLakefront": "MUS_ROUTE120",
    "SpringPath": "MUS_MT_PYRE_EXTERIOR",
    "SendoffSpring": "MUS_MT_PYRE_EXTERIOR",
    "PokemonMansion": "MUS_RG_SS_ANNE",
    "TrophyGarden": "MUS_ROUTE120",
    "GrandLakeRoute213": "MUS_RG_SEVII_45",
    "Restaurant": "MUS_RG_SEVII_45",
    "FootstepHouse": "MUS_ROUTE122",
    "Cafe": "MUS_ROUTE120",
}

ROUTES = {
    "Johto": (
        (range(26, 29), "MUS_RG_ROUTE3"),
        (range(29, 30), "MUS_HORIZON_ROUTE29"),
        (range(30, 34), "MUS_HORIZON_ROUTE30"),
        (range(34, 38), "MUS_HORIZON_ROUTE34"),
        (range(38, 40), "MUS_GSC_ROUTE38"),
        (range(40, 42), "MUS_RG_SURF"),
        (range(42, 44), "MUS_ROUTE120"),
        (range(44, 45), "MUS_RG_SEVII_ROUTE"),
        (range(45, 47), "MUS_HORIZON_ROUTE34"),
    ),
    "Sinnoh": (
        (range(201, 205), "MUS_ROUTE104"),
        (range(205, 209), "MUS_ROUTE110"),
        (range(209, 210), "MUS_HORIZON_ROUTE209"),
        (range(210, 212), "MUS_ROUTE110"),
        (range(212, 216), "MUS_ROUTE120"),
        (range(216, 218), "MUS_HORIZON_ROUTE216"),
        (range(218, 222), "MUS_RG_SURF"),
        (range(222, 223), "MUS_ROUTE120"),
        (range(223, 224), "MUS_RG_SURF"),
        (range(224, 231), "MUS_RG_SEVII_ROUTE"),
    ),
}


def compact(name):
    return name.replace("_", "").casefold()


THEMES = {region: sorted(((compact(area), song) for area, song in areas.items()),
                         key=lambda row: -len(row[0]))
          for region, areas in (("Johto", JOHTO), ("Sinnoh", SINNOH))}


def track_for(region, name):
    key = compact(name)
    if "pokemoncenter" in key or "pokecenter" in key:
        return "MUS_POKE_CENTER" if region == "Johto" else "MUS_RG_POKE_CENTER"
    if key.endswith("mart") or key.startswith(("veilstonestore", "sunyshoremarket")):
        return "MUS_POKE_MART"
    if "gym" in key:
        return "MUS_RG_GYM" if region == "Johto" else "MUS_GYM"
    for area, song in THEMES[region]:
        if key.startswith(area):
            return song
    route = re.match(r"route(\d+)", key)
    if route:
        for numbers, song in ROUTES[region]:
            if int(route[1]) in numbers:
                return song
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
        if song in DEFAULTS or not valid:
            raise ValueError(f"{name}: {song} is not a curated BGM")
        path = maps / name / "map.json"
        data = json.loads(path.read_text())
        data["music"] = song
        write_json(path, data)
        return dict(map=data["id"], song=song, song_id=songs[song])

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
