"""Explicit manifest mapping all 151 Horizon Johto maps onto 131 native pokehns-expansion donors.

Milestone M5.5g (Decision D024): every Horizon Johto map (the 149 save-stable maps
in ``johto_m4.MAPS`` plus the 2 M5 supplemental maps ``MtSilverSummit`` and
``Route28_Link``) maps deterministically to a native ``layout_version == "hns"``
(640 primary / 384 secondary, 7/6 palette) ``*_hns`` donor map in
``pokehns-expansion`` (credit: Pokemon Heart & Soul + RHH).

Because pokehns-expansion consolidates several multi-room HGSS interiors into
single layouts (and omits separate 2F Johto Pokemon Centers and the 6F Radio
Tower deck), this manifest is intentionally many-to-one (151 Horizon maps ->
131 unique HnS donor maps). Every shared or placeholder mapping is documented
explicitly in ``SHARED_HNS_ROOM_PLANS`` and ``SHARED_HNS_ROOM_NOTES`` for
Slice-2 layout/event/warp migration.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

from . import johto_m4

SUPPLEMENTAL_JOHTO_MAPS: tuple[str, ...] = ("MtSilverSummit", "Route28_Link")
EXPECTED_HORIZON_JOHTO_MAPS: tuple[str, ...] = (
    tuple(name for name, _, _ in johto_m4.MAPS) + SUPPLEMENTAL_JOHTO_MAPS
)

# Structured Slice-2 handling plans for every shared or placeholder HnS donor mapping.
SHARED_HNS_ROOM_PLANS: dict[str, dict[str, object]] = {
    "OlivineLighthouse_Exterior / 1F..6F": {
        "status": "shared_multi_floor_layout",
        "hns_map": "OlivineCity_Lighthouse_hns",
        "horizon_maps": (
            "OlivineLighthouse_Exterior",
            "OlivineLighthouse_1F",
            "OlivineLighthouse_2F",
            "OlivineLighthouse_3F",
            "OlivineLighthouse_4F",
            "OlivineLighthouse_5F",
            "OlivineLighthouse_6F",
        ),
        "slice2_plan": (
            "HnS combines all 6 Olivine Lighthouse floors (including Jasmine's beacon "
            "room and drop-hole transitions) into one 170x20 OlivineCity_Lighthouse_hns "
            "layout. In Slice 2, either sub-slice floor layouts or coordinate-bind warps, "
            "drop-holes, trainers, and Jasmine's 6F encounter across all 7 save-stable "
            "Horizon map IDs."
        ),
    },
    "*_PokemonCenter_2F": {
        "status": "retained_emerald_2f",
        "hns_map": "MtSilver_PokemonCenter_hns",
        "horizon_maps": (
            "CherrygroveCity_PokemonCenter_2F",
            "VioletCity_PokemonCenter_2F",
            "AzaleaTown_PokemonCenter_2F",
            "GoldenrodCity_PokemonCenter_2F",
            "EcruteakCity_PokemonCenter_2F",
            "OlivineCity_PokemonCenter_2F",
            "CianwoodCity_PokemonCenter_2F",
            "MahoganyTown_PokemonCenter_2F",
            "BlackthornCity_PokemonCenter_2F",
            "Route32_PokemonCenter_2F",
        ),
        "slice2_plan": (
            "RETAINED EMERALD 2F: HnS Johto Pokemon Centers are single-floor "
            "(layout_version='hns'), while BattleFrontier_PokemonCenter_2F_hns uses "
            "Emerald 512/512 tilesets. Slice 2 retains Horizon's clean native GBA "
            "Emerald PokemonCenter_2F layout for all 10 maps (zero duplicate 1F nurses, "
            "zero procedural art) and remaps each return stair warp to connect cleanly "
            "to the HnS *_PokemonCenter_1F upstairs escalator warp."
        ),
    },
    "RadioTower_ObservationDeck": {
        "status": "placeholder",
        "hns_map": "GoldenrodCity_DepartmentStore_7F_hns",
        "horizon_maps": ("RadioTower_ObservationDeck",),
        "slice2_plan": (
            "PLACEHOLDER: HnS has no separate 6F Radio Tower deck; "
            "GoldenrodCity_DepartmentStore_7F_hns is a temporary Slice-1 rooftop "
            "placeholder. In Slice 2, adapt the rooftop layout/events or wire dedicated "
            "Radio Tower 6F observation deck transitions and climax beats."
        ),
    },
    "AzaleaTown_Gym / AzaleaTown_GymArena": {
        "status": "shared_multi_room_layout",
        "hns_map": "AzaleaTown_Gym_hns",
        "horizon_maps": ("AzaleaTown_Gym", "AzaleaTown_GymArena"),
        "slice2_plan": (
            "HnS unifies HGSS's Azalea Gym entrance and spider-web arena into the single "
            "24x60 AzaleaTown_Gym_hns layout. Slice 2 will bind entrance/arena warps and "
            "Bugsy's puzzle events while keeping both Horizon map IDs save-stable."
        ),
    },
    "MahoganyTown_Gym / GymRoom2 / GymLeaderRoom": {
        "status": "shared_multi_room_layout",
        "hns_map": "MahoganyTown_Gym_hns",
        "horizon_maps": (
            "MahoganyTown_Gym",
            "MahoganyTown_GymRoom2",
            "MahoganyTown_GymLeaderRoom",
        ),
        "slice2_plan": (
            "HnS unifies all three Mahogany Gym ice rooms into the single 25x30 "
            "MahoganyTown_Gym_hns layout. Slice 2 will bind room warps and Pryce's ice "
            "puzzle across the unified layout while keeping all three Horizon map IDs "
            "save-stable."
        ),
    },
    "NationalPark_South_Gatehouse / East_Gatehouse": {
        "status": "shared_multi_room_layout",
        "hns_map": "Gate_NationalPark_hns",
        "horizon_maps": (
            "NationalPark_South_Gatehouse",
            "NationalPark_East_Gatehouse",
        ),
        "slice2_plan": (
            "HnS packs both Route 35 South and Route 36 East park gates into the single "
            "50x18 Gate_NationalPark_hns layout. Slice 2 will route each Horizon gatehouse "
            "ID to its corresponding wing (or split into two gate layouts)."
        ),
    },
    "VioletCity_West_Gatehouse": {
        "status": "shared_gatehouse_layout",
        "hns_map": "Gate_Route31_VioletCity_hns",
        "horizon_maps": ("Route31_Gatehouse", "VioletCity_West_Gatehouse"),
        "slice2_plan": (
            "HnS connects Violet City directly west to Route 36 without a gatehouse; "
            "Horizon retains VioletCity_West_Gatehouse as a save-stable map ID reusing "
            "Gate_Route31_VioletCity_hns (13x9 east-west Johto gatehouse), with Slice 2 "
            "wiring its west exit to Route 36 and east exit to Violet City."
        ),
    },
}

# Shared, adapted, or placeholder room notes for Slice 2 layout/event/warp migration.
SHARED_HNS_ROOM_NOTES: dict[str, str] = {
    "*_PokemonCenter_2F": (
        "RETAINED EMERALD 2F: HnS Johto Pokemon Centers are single-floor; all 10 "
        "Johto 2F rooms retain Horizon's clean native GBA Emerald PokemonCenter_2F "
        "layout with their return stair warp remapped to the HnS 1F upstairs warp."
    ),
    "AzaleaTown_Gym / AzaleaTown_GymArena": (
        "HnS unifies HGSS's Azalea Gym entrance and spider-web arena into the "
        "single 24x60 AzaleaTown_Gym_hns layout (Slice 2 warp/event binding)."
    ),
    "MahoganyTown_Gym / GymRoom2 / GymLeaderRoom": (
        "HnS unifies all three Mahogany Gym ice rooms into the single 25x30 "
        "MahoganyTown_Gym_hns layout (Slice 2 warp/event binding)."
    ),
    "NationalPark_South_Gatehouse / East_Gatehouse": (
        "HnS packs both Route 35 South and Route 36 East park gates into the "
        "single 50x18 Gate_NationalPark_hns layout (Slice 2 wing/split binding)."
    ),
    "VioletCity_West_Gatehouse": (
        "HnS connects Violet City directly west to Route 36 without a gatehouse; "
        "reuses Gate_Route31_VioletCity_hns (matching 13x9 east-west Johto gatehouse) "
        "for Slice 2 Route 36 <-> Violet City warp wiring."
    ),
    "OlivineLighthouse_Exterior / 1F..6F": (
        "HnS combines all 6 Olivine Lighthouse floors (including Jasmine's beacon "
        "room and drop-hole transitions) into the 170x20 OlivineCity_Lighthouse_hns "
        "layout (Slice 2 multi-floor warp/sub-slice binding across all 7 Horizon IDs)."
    ),
    "OlivineHarbor_Gatehouse / OlivineHarbor": (
        "Mapped to OlivineCity_PortInside_hns and OlivineCity_PortOutside_hns."
    ),
    "RadioTower_ObservationDeck": (
        "PLACEHOLDER (Slice 1): HnS has no separate 6F Radio Tower deck; temporarily "
        "mapped to GoldenrodCity_DepartmentStore_7F_hns pending Slice 2 rooftop/event "
        "adaptation."
    ),
    "SlowpokeWell_Entrance / SlowpokeWell_B1F": (
        "HnS labels the two Slowpoke Well floors SlowpokeWell_B1F_hns (entrance) "
        "and SlowpokeWell_B2F_hns (lower cavern)."
    ),
    "VictoryRoad_1F / 2F / 3F": (
        "Mapped in south-to-north Johto traversal order: VictoryRoadKanto_B2F_hns "
        "(Reception Gate entrance) -> VictoryRoadKanto_B1F_hns -> VictoryRoadKanto_1F_hns "
        "(exit toward Indigo Plateau)."
    ),
    "IndigoPlateau_*Room / HallOfFame": (
        "Mapped to PokemonLeague_{Wills,Kogas,Brunos,Karens,Champions}Room_hns and "
        "PokemonLeague_HallOfFame_hns."
    ),
    "MtSilverSummit / Route28_Link": (
        "M5 supplemental maps mapped to MtSilver_SummitDay_hns and Route28_hns."
    ),
}

# Explicit, append-only mapping for all 151 Horizon Johto maps onto 131 unique HnS donors.
JOHTO_HNS_MAPS: dict[str, str] = {
    # --- Legacy 28 M2b maps (johto.MAPS) ---
    "NewBarkTown_PlayersHouse_2F": "NewBarkTown_PlayersHouse_2F_hns",
    "NewBarkTown": "NewBarkTown_hns",
    "Route29": "Route29_hns",
    "CherrygroveCity": "CherrygroveCity_hns",
    "Route30": "Route30_hns",
    "Route31": "Route31_hns",
    "VioletCity": "VioletCity_hns",
    "NewBarkTown_PlayersHouse_1F": "NewBarkTown_PlayersHouse_1F_hns",
    "NewBarkTown_ElmsLab": "NewBarkTown_Lab_hns",
    # House2 has Elm's wife & son; House1 has the neighbor's mother & daughter.
    "NewBarkTown_ElmsHouse": "NewBarkTown_House2_hns",
    "NewBarkTown_NeighborsHouse": "NewBarkTown_House1_hns",
    "CherrygroveCity_PokemonCenter_1F": "CherrygroveCity_PokemonCenter_hns",
    "CherrygroveCity_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "CherrygroveCity_Mart": "CherrygroveCity_Mart_hns",
    "CherrygroveCity_House1": "CherrygroveCity_House1_hns",
    "CherrygroveCity_House2": "CherrygroveCity_House2_hns",
    "Route30_MrPokemonsHouse": "Route30_MrPokemonsHouse_hns",
    "Route30_BerryHouse": "Route30_House_hns",
    "Route31_Gatehouse": "Gate_Route31_VioletCity_hns",
    "VioletCity_PokemonCenter_1F": "VioletCity_PokemonCenter_hns",
    "VioletCity_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "VioletCity_Mart": "VioletCity_Mart_hns",
    "VioletCity_School": "VioletCity_TrainerSchool_hns",
    "VioletCity_House1": "VioletCity_House1_hns",
    "VioletCity_Gym": "VioletCity_Gym_hns",
    "SproutTower_1F": "SproutTower_1F_hns",
    "SproutTower_2F": "SproutTower_2F_hns",
    "SproutTower_3F": "SproutTower_3F_hns",
    # --- Routes 32..46, 27, 26 ---
    "Route32": "Route32_hns",
    "Route33": "Route33_hns",
    "Route34": "Route34_hns",
    "Route35": "Route35_hns",
    "Route36": "Route36_hns",
    "Route37": "Route37_hns",
    "Route38": "Route38_hns",
    "Route39": "Route39_hns",
    "Route40": "Route40_hns",
    "Route41": "Route41_hns",
    "Route42": "Route42_hns",
    "Route43": "Route43_hns",
    "Route44": "Route44_hns",
    "Route45": "Route45_hns",
    "Route46": "Route46_hns",
    "Route27": "Route27_hns",
    "Route26": "Route26_hns",
    # --- Towns, Lake of Rage, Indigo Plateau ---
    "AzaleaTown": "AzaleaTown_hns",
    "GoldenrodCity": "GoldenrodCity_hns",
    "EcruteakCity": "EcruteakCity_hns",
    "OlivineCity": "OlivineCity_hns",
    "CianwoodCity": "CianwoodCity_hns",
    "MahoganyTown": "Mahoganytown_hns",  # lowercase 't' in pokehns-expansion
    "BlackthornCity": "BlackthornCity_hns",
    "LakeOfRage": "LakeOfRage_hns",
    "IndigoPlateau": "IndigoPlateau_hns",
    # --- Town Pokemon Centers, Marts, Gyms ---
    "AzaleaTown_PokemonCenter_1F": "AzaleaTown_PokemonCenter_hns",
    "AzaleaTown_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "AzaleaTown_Mart": "AzaleaTown_Mart_hns",
    "AzaleaTown_Gym": "AzaleaTown_Gym_hns",
    "GoldenrodCity_PokemonCenter_1F": "GoldenrodCity_PokemonCenter_hns",
    "GoldenrodCity_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "GoldenrodCity_Gym": "GoldenrodCity_Gym_hns",
    "EcruteakCity_PokemonCenter_1F": "EcruteakCity_PokemonCenter_hns",
    "EcruteakCity_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "EcruteakCity_Mart": "EcruteakCity_Mart_hns",
    "EcruteakCity_Gym": "EcruteakCity_Gym_hns",
    "OlivineCity_PokemonCenter_1F": "OlivineCity_PokemonCenter_hns",
    "OlivineCity_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "OlivineCity_Mart": "OlivineCity_Mart_hns",
    "OlivineCity_Gym": "OlivineCity_Gym_hns",
    "CianwoodCity_PokemonCenter_1F": "CianwoodPokecenter_hns",
    "CianwoodCity_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "CianwoodCity_Gym": "CianwoodGym_hns",
    "MahoganyTown_PokemonCenter_1F": "MahoganyTown_PokemonCenter_hns",
    "MahoganyTown_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "MahoganyTown_Gym": "MahoganyTown_Gym_hns",
    "BlackthornCity_PokemonCenter_1F": "BlackthornCity_PokemonCenter_hns",
    "BlackthornCity_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "BlackthornCity_Mart": "BlackthornCity_Mart_hns",
    "BlackthornCity_Gym": "BlackthornCity_Gym_hns",
    # --- Interiors, Landmarks, Gatehouses, Dungeons (ROOM_DATA) ---
    "UnionCave_1F": "UnionCave_1F_hns",
    "SlowpokeWell_Entrance": "SlowpokeWell_B1F_hns",
    "SlowpokeWell_B1F": "SlowpokeWell_B2F_hns",
    "AzaleaTown_KurtsHouse": "AzaleaTown_KurtsHouse_hns",
    "AzaleaTown_GymArena": "AzaleaTown_Gym_hns",
    "IlexForest": "IlexForest_hns",
    "IlexForest_South_Gatehouse": "Gate_AzaleaTown_IlexForest_hns",
    "IlexForest_North_Gatehouse": "Gate_IlexForest_Route34_hns",
    "Route34_DayCare": "Route34_DayCare_hns",
    "GoldenrodCity_Mart": "GoldenrodCity_DepartmentStore_1F_hns",
    "GoldenrodCity_MagnetTrainStation": "GoldenrodCity_TrainStation_hns",
    "Route35_Gatehouse": "Gate_GoldenrodCity_Route35_hns",
    "NationalPark": "NationalPark_Normal_hns",
    "NationalPark_South_Gatehouse": "Gate_NationalPark_hns",
    "NationalPark_East_Gatehouse": "Gate_NationalPark_hns",
    "VioletCity_West_Gatehouse": "Gate_Route31_VioletCity_hns",
    "Route29_North_Gatehouse": "Gate_Route29_Route46_hns",
    "Route38_Gatehouse": "Gate_EcruteakCity_Route38_hns",
    "Route42_Gatehouse": "Gate_EcruteakCity_Route42_hns",
    "BurnedTower_1F": "BurnedTower_1F_hns",
    "BurnedTower_B1F": "BurnedTower_B1F_hns",
    "EcruteakCity_DanceTheater": "EcruteakCity_Theater_hns",
    "OlivineLighthouse_Exterior": "OlivineCity_Lighthouse_hns",
    "OlivineLighthouse_6F": "OlivineCity_Lighthouse_hns",
    "OlivineHarbor_Gatehouse": "OlivineCity_PortInside_hns",
    "OlivineHarbor": "OlivineCity_PortOutside_hns",
    "CianwoodCity_Mart": "CianwoodShop_hns",
    "MtMortar_1F": "MtMortar_1F_South_hns",
    "MahoganyTown_Mart": "MahoganyTown_Shop_hns",
    "MahoganyTown_GymRoom2": "MahoganyTown_Gym_hns",
    "MahoganyTown_GymLeaderRoom": "MahoganyTown_Gym_hns",
    "Route43_South_Gatehouse": "Gate_MahoganyTown_Route43_hns",
    "Route43_North_Gatehouse": "Gate_Route43_hns",
    "DragonsDen_Entrance": "DragonsDen_Entrance_hns",
    "DragonsDen_1F": "DragonsDen_Cavern_hns",
    "DragonsDen_Shrine": "DragonsDen_Shrine_hns",
    # House3 holds the Move Deleter and Move Relearner in pokehns-expansion.
    "BlackthornCity_MoveReminderHouse": "BlackthornCity_House3_hns",
    "TohjoFalls": "TohjoFalls_Cavern_hns",
    "VictoryRoad_Gatehouse": "ReceptionGate_hns",
    "IndigoPlateau_PokemonCenter_1F": "IndigoPlateau_PokemonCenter_hns",
    # --- Multi-floor Dungeons ---
    "RadioTower_1F": "GoldenrodCity_RadioTower_1F_hns",
    "RadioTower_2F": "GoldenrodCity_RadioTower_2F_hns",
    "RadioTower_3F": "GoldenrodCity_RadioTower_3F_hns",
    "RadioTower_4F": "GoldenrodCity_RadioTower_4F_hns",
    "RadioTower_5F": "GoldenrodCity_RadioTower_5F_hns",
    "OlivineLighthouse_1F": "OlivineCity_Lighthouse_hns",
    "OlivineLighthouse_2F": "OlivineCity_Lighthouse_hns",
    "OlivineLighthouse_3F": "OlivineCity_Lighthouse_hns",
    "OlivineLighthouse_4F": "OlivineCity_Lighthouse_hns",
    "OlivineLighthouse_5F": "OlivineCity_Lighthouse_hns",
    "RocketHQ_B1F": "RocketHideout_B1F_hns",
    "RocketHQ_B2F": "RocketHideout_B2F_hns",
    "RocketHQ_B3F": "RocketHideout_B3F_hns",
    "IcePath_1F": "IcePath_1F_hns",
    "IcePath_B1F": "IcePath_B1F_hns",
    "IcePath_B2F": "IcePath_B2F_hns",
    "IcePath_B3F": "IcePath_B3F_hns",
    "VictoryRoad_1F": "VictoryRoadKanto_B2F_hns",
    "VictoryRoad_2F": "VictoryRoadKanto_B1F_hns",
    "VictoryRoad_3F": "VictoryRoadKanto_1F_hns",
    # --- Indigo Plateau Pokemon League ---
    "IndigoPlateau_WillRoom": "PokemonLeague_WillsRoom_hns",
    "IndigoPlateau_KogaRoom": "PokemonLeague_KogasRoom_hns",
    "IndigoPlateau_BrunoRoom": "PokemonLeague_BrunosRoom_hns",
    "IndigoPlateau_KarenRoom": "PokemonLeague_KarensRoom_hns",
    "IndigoPlateau_LanceRoom": "PokemonLeague_ChampionsRoom_hns",
    "IndigoPlateau_HallOfFame": "PokemonLeague_HallOfFame_hns",
    # --- Route 32 Center, Radio Tower Deck, Goldenrod Flower Shop ---
    "Route32_PokemonCenter_1F": "Route32_PokemonCenter_hns",
    "Route32_PokemonCenter_2F": "MtSilver_PokemonCenter_hns",
    "RadioTower_ObservationDeck": "GoldenrodCity_DepartmentStore_7F_hns",
    "GoldenrodCity_FlowerShop": "GoldenrodCity_FlowerShop_hns",
    # --- M5 Supplemental Johto Maps ---
    "MtSilverSummit": "MtSilver_SummitDay_hns",
    "Route28_Link": "Route28_hns",
}


_TILESET_STRUCT_RE = re.compile(
    r"const\s+struct\s+Tileset\s+(gTileset_\w+)\s*=\s*\{(.*?)\};",
    re.S,
)
_FIELD_RE = re.compile(r"\.(\w+)\s*=\s*([^,\n]+)")


def _parse_tileset_headers(headers_path: Path) -> dict[str, dict[str, str]]:
    text = headers_path.read_text(encoding="utf-8")
    parsed: dict[str, dict[str, str]] = {}
    for match in _TILESET_STRUCT_RE.finditer(text):
        symbol, body = match.group(1), match.group(2)
        parsed[symbol] = {
            field: value.strip() for field, value in _FIELD_RE.findall(body)
        }
    return parsed


def validate_manifest(hns_root: Path) -> dict:
    """Validate all 151 Horizon Johto -> pokehns-expansion mappings against ``hns_root``.

    Verifies:
    - Exact 151-key match against ``johto_m4.MAPS`` + ``("MtSilverSummit", "Route28_Link")``.
    - Every target ``map.json``, layout entry, ``blockdata_filepath``, ``border_filepath``,
      ``primary_tileset``, and ``secondary_tileset`` exists in ``hns_root`` and uses
      native HnS 640/384 layout geometry.
    - Returns structured summary of required primary/secondary tilesets, animation
      callbacks, and per-map dimensions/tileset metadata.
    """
    hns_root = Path(hns_root)
    expected_set = set(EXPECTED_HORIZON_JOHTO_MAPS)
    actual_set = set(JOHTO_HNS_MAPS.keys())
    if actual_set != expected_set:
        missing = sorted(expected_set - actual_set)
        extra = sorted(actual_set - expected_set)
        raise ValueError(
            f"JOHTO_HNS_MAPS key mismatch (expected {len(expected_set)}, got {len(actual_set)}): "
            f"missing={missing}, extra={extra}"
        )

    layouts_path = hns_root / "data" / "layouts" / "layouts.json"
    headers_path = hns_root / "src" / "data" / "tilesets" / "headers.h"
    if not layouts_path.is_file():
        raise FileNotFoundError(f"Missing HnS layouts manifest: {layouts_path}")
    if not headers_path.is_file():
        raise FileNotFoundError(f"Missing HnS tileset headers: {headers_path}")

    layouts_raw = json.loads(layouts_path.read_text(encoding="utf-8"))["layouts"]
    layouts_by_id = {
        entry["id"]: entry for entry in layouts_raw if isinstance(entry, dict) and "id" in entry
    }
    tileset_headers = _parse_tileset_headers(headers_path)

    primary_tilesets: set[str] = set()
    secondary_tilesets: set[str] = set()
    callbacks_by_tileset: dict[str, str] = {}
    maps_meta: dict[str, dict] = {}

    for horizon_name in EXPECTED_HORIZON_JOHTO_MAPS:
        hns_dir = JOHTO_HNS_MAPS[horizon_name]
        if not hns_dir.endswith("_hns"):
            raise ValueError(f"{horizon_name}: target '{hns_dir}' must end with '_hns'")
        map_json_path = hns_root / "data" / "maps" / hns_dir / "map.json"
        if not map_json_path.is_file():
            raise FileNotFoundError(f"{horizon_name}: missing donor map.json at {map_json_path}")

        map_data = json.loads(map_json_path.read_text(encoding="utf-8"))
        layout_id = map_data.get("layout")
        if not layout_id or layout_id not in layouts_by_id:
            raise ValueError(f"{horizon_name} ({hns_dir}): unknown layout '{layout_id}'")
        layout = layouts_by_id[layout_id]

        layout_version = layout.get("layout_version")
        if layout_version != "hns":
            raise ValueError(
                f"{horizon_name} ({hns_dir}): expected layout_version='hns', got '{layout_version}'"
            )

        blockdata_rel = layout.get("blockdata_filepath", "")
        border_rel = layout.get("border_filepath", "")
        blockdata_path = hns_root / blockdata_rel
        border_path = hns_root / border_rel
        if not blockdata_path.is_file():
            raise FileNotFoundError(f"{horizon_name} ({hns_dir}): missing blockdata {blockdata_rel}")
        if not border_path.is_file():
            raise FileNotFoundError(f"{horizon_name} ({hns_dir}): missing border {border_rel}")

        width = int(layout["width"])
        height = int(layout["height"])
        expected_block_bytes = width * height * 2
        actual_block_bytes = blockdata_path.stat().st_size
        if actual_block_bytes != expected_block_bytes:
            raise ValueError(
                f"{horizon_name} ({hns_dir}): blockdata size {actual_block_bytes} != "
                f"width*height*2 ({expected_block_bytes})"
            )
        border_bytes = border_path.stat().st_size
        if border_bytes != 8:
            raise ValueError(
                f"{horizon_name} ({hns_dir}): expected 8-byte 2x2 border.bin, got {border_bytes}"
            )

        primary = layout.get("primary_tileset", "")
        secondary = layout.get("secondary_tileset", "")
        if primary not in tileset_headers:
            raise ValueError(f"{horizon_name} ({hns_dir}): missing primary tileset '{primary}'")
        if secondary not in tileset_headers:
            raise ValueError(f"{horizon_name} ({hns_dir}): missing secondary tileset '{secondary}'")

        primary_tilesets.add(primary)
        secondary_tilesets.add(secondary)

        for sym in (primary, secondary):
            cb = tileset_headers[sym].get("callback", "NULL")
            if cb and cb != "NULL":
                callbacks_by_tileset[sym] = cb

        maps_meta[horizon_name] = {
            "hns_map": hns_dir,
            "layout_id": layout_id,
            "layout_name": layout["name"],
            "layout_version": layout_version,
            "width": width,
            "height": height,
            "primary_tileset": primary,
            "secondary_tileset": secondary,
            "blockdata_filepath": blockdata_rel,
            "border_filepath": border_rel,
        }

    return {
        "map_count": len(maps_meta),
        "unique_hns_maps": sorted(set(JOHTO_HNS_MAPS.values())),
        "primary_tilesets": sorted(primary_tilesets),
        "secondary_tilesets": sorted(secondary_tilesets),
        "callbacks": dict(sorted(callbacks_by_tileset.items())),
        "unique_callbacks": sorted(set(callbacks_by_tileset.values())),
        "maps": maps_meta,
    }
