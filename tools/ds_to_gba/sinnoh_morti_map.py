"""Explicit manifest classifying all 355 Horizon Sinnoh maps for Milestone M5.5h.

Every Horizon Sinnoh map in the frozen 355-map ledger (``sinnoh_m4.ledger()["maps"]``,
with the 14 legacy M3 names from ``sinnoh.MAPS`` preserved verbatim) is classified
disjointly into either:

- ``RETAINED_HORIZON_SINNOH_MAPS`` (21 maps): Horizon-only or bespoke 2D Platinum maps
  with no counterpart in ``LiderMorti00/Sinnoh-pokeemerald-expansion`` (all 9 stages of
  Horizon's 2D Distortion World, Horizon's authored D023 ``CANALAVE_HARBOR``, 5 building
  elevator rooms already stamped with native GBA elevator art, and 6 Pokemon League
  elevator/hallway transition rooms that Morti elides).
- ``SINNOH_MORTI_MAPS`` (334 maps -> 318 unique Morti donor directories): deterministic
  mappings onto native 2-byte Emerald ``512/512`` (``layout_version == "emerald"``,
  ``isFrlg == FALSE``) maps in pinned ``Sinnoh-pokeemerald-expansion``.

Shared/multi-room Morti targets, ``TwinleafTown_GuestHouse_1F/2F`` rationale,
``VALLEY_WINDWORKS_OUTSIDE`` rotor-animation preservation, and all 8 Sinnoh Gym
puzzle-room compatibility considerations are documented explicitly below for Slice 2.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

from . import sinnoh, sinnoh_m4

_LEGACY_HEADER_TO_NAME: dict[str, str] = {
    header: name for name, header, _ in sinnoh.MAPS
}

EXPECTED_HORIZON_SINNOH_MAPS: tuple[str, ...] = tuple(
    _LEGACY_HEADER_TO_NAME.get(row["header"], row["header"])
    for row in sinnoh_m4.ledger()["maps"]
)

# Horizon Sinnoh maps explicitly retained in Horizon's own Platinum/authored format
# (NOT replaced by Morti layouts).
RETAINED_HORIZON_SINNOH_REASONS: dict[str, str] = {
    # --- 9-stage 2D Distortion World + Giratina climax (absent in Morti) ---
    "DISTORTION_WORLD_1F": "Horizon bespoke 2D Distortion World stage 1 (no Morti equivalent).",
    "DISTORTION_WORLD_B1F": "Horizon bespoke 2D Distortion World stage 2 (no Morti equivalent).",
    "DISTORTION_WORLD_B2F": "Horizon bespoke 2D Distortion World stage 3 (no Morti equivalent).",
    "DISTORTION_WORLD_B3F": "Horizon bespoke 2D Distortion World stage 4 (no Morti equivalent).",
    "DISTORTION_WORLD_B4F": "Horizon bespoke 2D Distortion World stage 5 (no Morti equivalent).",
    "DISTORTION_WORLD_B5F": "Horizon bespoke 2D Distortion World stage 6 (no Morti equivalent).",
    "DISTORTION_WORLD_B6F": "Horizon bespoke 2D Distortion World stage 7 (no Morti equivalent).",
    "DISTORTION_WORLD_B7F": "Horizon bespoke 2D Distortion World stage 8 (no Morti equivalent).",
    "DISTORTION_WORLD_GIRATINA_ROOM": "Horizon bespoke 2D Distortion World Giratina boss stage (no Morti equivalent).",
    # --- Authored D023 Harbor + Envoy + follower dock (0x5256, absent in Morti) ---
    "CANALAVE_HARBOR": "Horizon authored D023 Canalave Harbor dock, Envoy, and regional ferry crossing (0x5256; no Morti equivalent).",
    # --- 5 building elevator rooms (Morti uses direct stairs; Horizon stamps native FRLG SilphCo elevator art) ---
    "JUBILIFE_TV_ELEVATOR": "Horizon-only elevator room (native FRLG elevator art + ELEVATORS multichoice; Morti uses direct stairs).",
    "HEARTHOME_CITY_SOUTHEAST_HOUSE_ELEVATOR": "Horizon-only elevator room (native FRLG elevator art + ELEVATORS multichoice; Morti uses direct stairs).",
    "HEARTHOME_CITY_NORTHEAST_HOUSE_ELEVATOR": "Horizon-only elevator room (native FRLG elevator art + ELEVATORS multichoice; Morti uses direct stairs).",
    "VEILSTONE_STORE_ELEVATOR": "Horizon-only elevator room (native FRLG elevator art + ELEVATORS multichoice; Morti uses direct stairs).",
    "VISTA_LIGHTHOUSE_ELEVATOR": "Horizon-only elevator room (native FRLG elevator art + ELEVATORS multichoice; Morti warps directly into lighthouse).",
    # --- 6 Pokemon League elevator & HoF hallway rooms (Morti connects Elite Four rooms directly) ---
    "POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM": "Horizon-only Platinum League transition elevator (Morti warps directly from North Pokemon Center to Aaron's room).",
    "POKEMON_LEAGUE_ELEVATOR_TO_BERTHA_ROOM": "Horizon-only Platinum League transition elevator (Morti warps directly from Aaron to Bertha).",
    "POKEMON_LEAGUE_ELEVATOR_TO_FLINT_ROOM": "Horizon-only Platinum League transition elevator (Morti warps directly from Bertha to Flint).",
    "POKEMON_LEAGUE_ELEVATOR_TO_LUCIAN_ROOM": "Horizon-only Platinum League transition elevator (Morti warps directly from Flint to Lucian).",
    "POKEMON_LEAGUE_ELEVATOR_TO_CHAMPION_ROOM": "Horizon-only Platinum League transition elevator (Morti warps directly from Lucian to Cynthia).",
    "POKEMON_LEAGUE_HALLWAY_TO_HALL_OF_FAME": "Horizon-only Platinum League Hall of Fame corridor (Morti warps directly from ChampionRoom to HallOfFameRoom).",
}

RETAINED_HORIZON_SINNOH_MAPS: frozenset[str] = frozenset(RETAINED_HORIZON_SINNOH_REASONS)

# Structured Slice-2 handling plans for every shared/cropped/adapted Morti donor mapping.
SHARED_MORTI_ROOM_PLANS: dict[str, dict[str, object]] = {
    "Route204 (South / North)": {
        "status": "shared_split_route",
        "morti_map": "Route204",
        "horizon_maps": ("ROUTE_204_SOUTH", "ROUTE_204_NORTH"),
        "slice2_plan": (
            "Morti unifies Platinum's Route 204 South and North into one 32x64 Route204 "
            "layout with Ravaged Path warps at (11,31) (south) and (19,24) (north). "
            "Slice 2 will sub-slice Route204 along the Ravaged Path ridge into non-overlapping "
            "north and south layouts while keeping both save-stable Horizon map IDs and "
            "connections to Jubilife City and Floaroma Town intact."
        ),
    },
    "Route205_North / EternaForest_Outside": {
        "status": "shared_merged_exterior",
        "morti_map": "Route205_North",
        "horizon_maps": ("ETERNA_FOREST_OUTSIDE", "ROUTE_205_NORTH"),
        "slice2_plan": (
            "Morti merges Platinum's Eterna Forest Outside (64x64) and Route 205 North "
            "(32x32) into the single 80x60 Route205_North layout (warps to EternaForest at "
            "(46,10)/(46,11), connections to EternaCity, Route205_South, ValleyWindworks). "
            "Slice 2 will either sub-slice the western Eterna Forest Outside garden from "
            "Route205_North or coordinate-bind both save-stable IDs cleanly."
        ),
    },
    "OldChateau_2F (Corridor + 5 Back Rooms)": {
        "status": "shared_multi_room_layout",
        "morti_map": "OldChateau_2F",
        "horizon_maps": (
            "OLD_CHATEAU_CORRIDOR",
            "OLD_CHATEAU_BACK_WEST_ROOM",
            "OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM",
            "OLD_CHATEAU_BACK_MIDDLE_ROOM",
            "OLD_CHATEAU_BACK_MIDDLE_EAST_ROOM",
            "OLD_CHATEAU_BACK_EAST_ROOM",
        ),
        "slice2_plan": (
            "Morti packs the 2F corridor (y=8..13) and all five back rooms (y=0..7 across "
            "x=0..37) into one 38x14 OldChateau_2F layout with internal door warps at "
            "x=3,9,18,28,35. Slice 2 will crop the corridor and each of the 5 rooms into "
            "non-overlapping layouts (preserving Rotom's TV in BACK_MIDDLE_WEST_ROOM) "
            "while keeping all 6 save-stable Horizon map IDs."
        ),
    },
    "OldChateau_SideRooms": {
        "status": "split_donor_single_horizon",
        "morti_map": "OldChateau_SideRoom_1",
        "horizon_maps": ("OLD_CHATEAU_SIDE_ROOMS",),
        "slice2_plan": (
            "Morti splits Platinum's OLD_CHATEAU_SIDE_ROOMS into OldChateau_SideRoom_1 "
            "and OldChateau_SideRoom_2 (both 10x10). Horizon maps OLD_CHATEAU_SIDE_ROOMS "
            "to OldChateau_SideRoom_1 and routes the entrance side-room warp cleanly in Slice 2."
        ),
    },
    "HearthomeCity_Gym (4 Rooms)": {
        "status": "shared_multi_room_gym",
        "morti_map": "HearthomeCity_Gym",
        "horizon_maps": (
            "HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
            "HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
            "HEARTHOME_CITY_GYM_TRAINER_ROOM_2",
            "HEARTHOME_CITY_GYM_LEADER_ROOM",
        ),
        "slice2_plan": (
            "Morti packs Hearthome Gym's quiz rooms into a single 29x25 HearthomeCity_Gym "
            "layout (gTileset_HearthomeCityGym). See GYM_COMPATIBILITY_NOTES['Hearthome'] "
            "for Slice 2 puzzle-room & HorizonSinnoh_GymWarp compatibility."
        ),
    },
    "SunyshoreCity_Gym (3 Rooms)": {
        "status": "shared_multi_room_gym",
        "morti_map": "SunyshoreCity_Gym",
        "horizon_maps": (
            "SUNYSHORE_CITY_GYM_ROOM_1",
            "SUNYSHORE_CITY_GYM_ROOM_2",
            "SUNYSHORE_CITY_GYM_ROOM_3",
        ),
        "slice2_plan": (
            "Morti consolidates Sunyshore Gym into a single 10x21 SunyshoreCity_Gym "
            "layout (gTileset_MauvilleGym). See GYM_COMPATIBILITY_NOTES['Sunyshore'] "
            "for Slice 2 rotating-gear puzzle compatibility."
        ),
    },
    "SpearPillar / SpearPillar_Distorted": {
        "status": "shared_story_variant",
        "morti_map": "SpearPillar",
        "horizon_maps": ("SPEAR_PILLAR", "SPEAR_PILLAR_DISTORTED"),
        "slice2_plan": (
            "Morti provides one 29x58 SpearPillar summit layout (gTileset_General + "
            "gTileset_Cave). Slice 2 uses SpearPillar for both normal and distorted summit "
            "states, adding Cynthia, Giratina's intervention, and the Distortion World 1F "
            "rift portal on SPEAR_PILLAR_DISTORTED."
        ),
    },
    "JubilifeTV_2F / Gallery": {
        "status": "shared_floor_layout",
        "morti_map": "JubilifeCity_JubilifeTV_F2",
        "horizon_maps": ("JUBILIFE_TV_2F", "JUBILIFE_TV_2F_GALLERY"),
        "slice2_plan": (
            "Morti has 4 Jubilife TV floors (F1..F4) with no separate 2F gallery room. "
            "Slice 2 reuses JubilifeCity_JubilifeTV_F2 (16x12) for JUBILIFE_TV_2F_GALLERY "
            "with distinct reciprocal door warps and gallery NPCs."
        ),
    },
    "VeilstoneStore_1F / B1F": {
        "status": "shared_floor_layout",
        "morti_map": "VeilstoneCity_DepartmentStore_1F",
        "horizon_maps": ("VEILSTONE_STORE_1F", "VEILSTONE_STORE_B1F"),
        "slice2_plan": (
            "Morti implements Diamond/Pearl floors 1F..5F + Roof (no Platinum B1F). "
            "Slice 2 reuses VeilstoneCity_DepartmentStore_1F (13x16, gTileset_VeilstoneDepartmentStore) "
            "for VEILSTONE_STORE_B1F with elevator/stair warps wired to VEILSTONE_STORE_ELEVATOR."
        ),
    },
    "Pastoria_ObservatoryGate_1F / 2F": {
        "status": "shared_gatehouse_layout",
        "morti_map": "PastoriaCity_GreatMarshGate",
        "horizon_maps": (
            "PASTORIA_CITY_OBSERVATORY_GATE_1F",
            "PASTORIA_CITY_OBSERVATORY_GATE_2F",
        ),
        "slice2_plan": (
            "Morti's PastoriaCity_GreatMarshGate (9x11, gTileset_Pasos) is single-floor. "
            "Slice 2 reuses it for both 1F (Pastoria City <-> Great Marsh gate) and 2F "
            "(observatory upstairs) with reciprocal stair warps."
        ),
    },
    "TwinleafTown_GuestHouse_1F / 2F": {
        "status": "mapped_with_horizon_story_rationale",
        "morti_map": "TwinleafTown_MainHouse_1F",
        "horizon_maps": ("TwinleafTown_GuestHouse_1F", "TwinleafTown_GuestHouse_2F"),
        "slice2_plan": (
            "Horizon's M3 TwinleafTown_GuestHouse_1F/2F correspond directly to Platinum's "
            "TWINLEAF_TOWN_PLAYER_HOUSE_1F/2F. Mapping them onto Morti's native GBA "
            "TwinleafTown_MainHouse_1F (11x9) and TwinleafTown_MainHouse_2F (9x8, "
            "gTileset_BrendansMaysHouse) replaces procedural M3 rooms with authentic GBA "
            "home interiors (TV, PC, bed, stairs); Slice 2 places the Guest House host on "
            "1F and Barry + TV scene on 2F (matching Johto HnS NewBarkTown_PlayersHouse)."
        ),
    },
    "SandgemTown_RowansLab / ContestHall_Lobby": {
        "status": "morti_reused_emerald_interior",
        "morti_map": "LittlerootTown_ProfessorBirchsLab",
        "horizon_maps": ("SandgemTown_RowansLab", "CONTEST_HALL_LOBBY"),
        "slice2_plan": (
            "Morti's SandgemTown (9,8) warps directly to LittlerootTown_ProfessorBirchsLab "
            "(13x13, gTileset_Lab) and HearthomeCity (29,12) warps directly to "
            "LilycoveCity_ContestLobby (31x12, gTileset_Contest). Both are staged cleanly "
            "under isolated gTileset_SinnohMorti* symbols without mutating Hoenn."
        ),
    },
}

# Slice-2 engineering plan for preserving Horizon's 8-phase Valley Windworks rotors.
WINDWORKS_ROTOR_PLAN: dict[str, object] = {
    "horizon_map": "VALLEY_WINDWORKS_OUTSIDE",
    "morti_map": "ValleyWindworks",
    "morti_dimensions": (32, 99),
    "morti_primary_tileset": "gTileset_General",
    "morti_secondary_tileset": "gTileset_Mauville",
    "morti_secondary_callback": "InitTilesetAnim_Mauville",
    "unreferenced_secondary_tiles_in_morti_mauville": 127,
    "free_secondary_tiles_in_morti_mauville": 87,
    "rotor_secondary_tile_range": (508, 511),
    "rotor_vram_tile_range": (1020, 1023),
    "conflict_note": (
        "In patches/gba/11_world_championship_m5.patch, _InitSecondaryTilesetAnimation "
        "only attaches TilesetAnim_HorizonWindworks when sSecondaryTilesetAnimCallback == NULL "
        "&& HorizonM5_WindworksRotorEnabled(). Because Morti's ValleyWindworks uses "
        "gTileset_SinnohMortiMauville whose callback is InitTilesetAnim_Mauville (non-NULL), "
        "the existing NULL-callback fallback would not fire unmodified."
    ),
    "slice2_plan": (
        "In Slice 2: (1) assign 4 contiguous blank, unreferenced, non-animated secondary tiles "
        "in gTileset_SinnohMortiMauville (87 blank+unreferenced+non-anim slots, 127 unreferenced "
        "total: secondary tile indices 508..511 -> VRAM 1020..1023) to "
        "HORIZON_M5_WINDWORKS_FIRST_TILE and stamp a native 2x2 rotor metatile onto Morti's "
        "windmill hubs in ValleyWindworks; (2) provide InitTilesetAnim_SinnohMortiMauville "
        "that queues BOTH Mauville's animated flowers AND, when "
        "HorizonM5_WindworksRotorEnabled() is true, HorizonM5_WindworksRotorFrame(timer / 8, &firstTile) "
        "on timer % 8 == 0. Keeps primary InitTilesetAnim_General water/flowers AND 8-phase "
        "spinning Windworks rotors 100% active."
    ),
}

# Per-Gym compatibility audit against engine/gba/horizon_gba_sinnoh_story.c and sinnoh_gyms.py.
# Horizon's M4 Gym C engine (HorizonSinnoh_GymLoad, GymSwitch, IceStep, GymWarp) writes dynamic
# puzzle metatiles directly using hardcoded 25x24 coordinates for Gyms 1, 2, 3, 4, 6, 7.
GYM_COMPATIBILITY_NOTES: dict[str, dict[str, object]] = {
    "Oreburgh": {
        "horizon_maps": ("OREBURGH_CITY_GYM",),
        "morti_maps": ("OreburghCity_Gym",),
        "morti_dimensions": (13, 16),
        "morti_secondary_tileset": "gTileset_OreburghGym",
        "morti_callback": "NULL",
        "c_dynamic_tile_writes": False,
        "slice2_plan": (
            "Direct drop-in swap onto Morti's 13x16 OreburghCity_Gym (gTileset_OreburghGym). "
            "HorizonSinnoh_GymLoad performs no dynamic tile writes for badge 0 (Roark only "
            "checks SFLAG(128) from Oreburgh Mine); remap Roark, trainers, and exit warps."
        ),
    },
    "Eterna": {
        "horizon_maps": ("ETERNA_CITY_GYM",),
        "morti_maps": ("EternaCity_Gym",),
        "morti_dimensions": (13, 20),
        "morti_secondary_tileset": "gTileset_EternaGym",
        "morti_callback": "InitTilesetAnim_EternaGym",
        "c_dynamic_tile_writes": True,
        "slice2_plan": (
            "CAUTION: Morti's EternaCity_Gym is 13x20 (x=0..12) with animated flowers "
            "(InitTilesetAnim_SinnohMortiEternaGym), whereas HorizonSinnoh_GymLoad case 1 "
            "paints Gardenia's rotating clock across x=8..16, y=8..17 (out-of-bounds for width 13!). "
            "Slice 2 must either pad/adapt EternaCity_Gym to host the clock puzzle cleanly and "
            "update case 1 coordinates/tileset bank under #ifdef HORIZON_M5_WORLD, or keep the "
            "puzzle arena bounds strictly inside the layout while preserving all ClockStage()==3 checks."
        ),
    },
    "Hearthome": {
        "horizon_maps": (
            "HEARTHOME_CITY_GYM_ENTRANCE_ROOM",
            "HEARTHOME_CITY_GYM_TRAINER_ROOM_1",
            "HEARTHOME_CITY_GYM_TRAINER_ROOM_2",
            "HEARTHOME_CITY_GYM_LEADER_ROOM",
        ),
        "morti_maps": ("HearthomeCity_Gym",),
        "morti_dimensions": (29, 25),
        "morti_secondary_tileset": "gTileset_HearthomeCityGym",
        "morti_callback": "NULL",
        "c_dynamic_tile_writes": True,
        "slice2_plan": (
            "CAUTION: Morti merges Hearthome Gym into one 29x25 HearthomeCity_Gym layout, "
            "whereas Horizon has 4 save-stable room IDs with HorizonSinnoh_GymLoad case 2 "
            "(lamp pool x=8..16, y=11..19, lamp at (12,15)) and HorizonSinnoh_GymWarp gating "
            "warp indices 0, 1, 3. Slice 2 must sub-slice or coordinate-align 4 rooms using "
            "gTileset_SinnohMortiHearthomeCityGym and preserve lamp switches (SFLAG 152..154) "
            "and warp indices 0/1/3 so all Fantina quiz verifiers remain 100% green."
        ),
    },
    "Veilstone": {
        "horizon_maps": ("VEILSTONE_CITY_GYM",),
        "morti_maps": ("VeilstoneCity_Gym",),
        "morti_dimensions": (18, 28),
        "morti_secondary_tileset": "gTileset_DewfordGym",
        "morti_callback": "NULL",
        "c_dynamic_tile_writes": True,
        "slice2_plan": (
            "CAUTION: Morti's VeilstoneCity_Gym is 18x28 (gTileset_DewfordGym). "
            "HorizonSinnoh_GymLoad/GymSwitch case 3 slides punching-bag objects (localIds 1..2) "
            "along x=8 and x=16, y=10..16 into tire barriers at y=8 (StateBits 170..173). "
            "x=8,16 fit within width 18, but Slice 2 must align bag rails & metatile IDs "
            "(G_FLOOR/G_TIRE/G_ARM) with Morti's DewfordGym layout or provide M5 puzzle coords."
        ),
    },
    "Pastoria": {
        "horizon_maps": ("PASTORIA_CITY_GYM",),
        "morti_maps": ("PastoriaCity_Gym",),
        "morti_dimensions": (17, 20),
        "morti_secondary_tileset": "gTileset_PastoriaCityGym",
        "morti_callback": "NULL",
        "c_dynamic_tile_writes": True,
        "slice2_plan": (
            "CAUTION: Morti's PastoriaCity_Gym is 17x20 (x=0..16, gTileset_PastoriaCityGym), "
            "whereas HorizonSinnoh_GymLoad/GymSwitch case 4 floods/drains x=2..22, y=8..16 with "
            "switches at (5,19), (13,11), (20,9) (x>=17 would overflow width 17!). Slice 2 must "
            "adapt case 4 water-level coordinates & metatile indices to Morti's PastoriaCity_Gym "
            "or widen the layout cleanly while keeping StateBits(168,2)==2 switch progression intact."
        ),
    },
    "Canalave": {
        "horizon_maps": ("CANALAVE_CITY_GYM",),
        "morti_maps": ("CanalaveCity_Gym",),
        "morti_dimensions": (20, 24),
        "morti_secondary_tileset": "gTileset_CanalaveCityGym",
        "morti_callback": "NULL",
        "c_dynamic_tile_writes": False,
        "slice2_plan": (
            "Clean swap onto Morti's 20x24 CanalaveCity_Gym (gTileset_CanalaveCityGym). "
            "HorizonSinnoh_GymLoad case 5 is a no-op; Byron's lift mechanics use standard "
            "intra-map warps which Slice 2 will bind directly onto Morti's lift pads."
        ),
    },
    "Snowpoint": {
        "horizon_maps": ("SNOWPOINT_CITY_GYM",),
        "morti_maps": ("SnowpointCity_Gym_1F", "SnowpointCity_Gym_B1F"),
        "morti_dimensions": (17, 26),
        "morti_secondary_tileset": "gTileset_SootopolisGym",
        "morti_callback": "InitTilesetAnim_SootopolisGym",
        "c_dynamic_tile_writes": True,
        "slice2_plan": (
            "CAUTION: Morti splits Snowpoint Gym into 17x26 SnowpointCity_Gym_1F and B1F "
            "(gTileset_SootopolisGym), while Horizon uses one SNOWPOINT_CITY_GYM map where "
            "HorizonSinnoh_GymLoad case 6 and HorizonSinnoh_IceStep slide north on MB_ICE at "
            "x=8,16 y=9..19 to smash snowballs at (8,8) and (16,8) (SFLAG 160..161). Slice 2 "
            "maps SNOWPOINT_CITY_GYM to SnowpointCity_Gym_1F and must align the two MB_ICE lanes "
            "and snowball tile IDs with gTileset_SinnohMortiSootopolisGym."
        ),
    },
    "Sunyshore": {
        "horizon_maps": (
            "SUNYSHORE_CITY_GYM_ROOM_1",
            "SUNYSHORE_CITY_GYM_ROOM_2",
            "SUNYSHORE_CITY_GYM_ROOM_3",
        ),
        "morti_maps": ("SunyshoreCity_Gym",),
        "morti_dimensions": (10, 21),
        "morti_secondary_tileset": "gTileset_MauvilleGym",
        "morti_callback": "InitTilesetAnim_MauvilleGym",
        "c_dynamic_tile_writes": True,
        "slice2_plan": (
            "CAUTION: Morti provides one 10x21 SunyshoreCity_Gym (gTileset_MauvilleGym), "
            "whereas Horizon has 3 separate rooms where HorizonSinnoh_GymLoad/GymSwitch case 7 "
            "rotates gear arms across x=2..22, y=7..15 (width 10 would overflow!). Slice 2 "
            "must either adapt/widen the 3 gear rooms using gTileset_SinnohMortiMauvilleGym "
            "and update case 7 bounds under #ifdef HORIZON_M5_WORLD, preserving StateBits(162..167) "
            "and Volkner's SFLAG(130)/SFLAG(131) lighthouse unlock."
        ),
    },
}

# Deterministic mapping from all 334 non-retained Horizon Sinnoh maps -> exact Morti
# data/maps/<dir> directory names (318 unique Morti donor maps).
SINNOH_MORTI_MAPS: dict[str, str] = {
    # --- 14 Legacy M3 Sinnoh maps (sinnoh.MAPS) ---
    "TwinleafTown_GuestHouse_2F": "TwinleafTown_MainHouse_2F",
    "Route219": "Route219",
    "TwinleafTown": "TwinleafTown",
    "TwinleafTown_GuestHouse_1F": "TwinleafTown_MainHouse_1F",
    "TwinleafTown_RivalHouse_1F": "Twinleaf_Town_RivalsHouse_F1",
    "TwinleafTown_RivalHouse_2F": "Twinleaf_Town_RivalsHouse_F2",
    "Route201": "Route201",
    "VerityLakefront": "VerityLakefront",
    "LakeVerity": "LakeVerity",
    "SandgemTown": "SandgemTown",
    "SandgemTown_RowansLab": "LittlerootTown_ProfessorBirchsLab",
    "SandgemTown_PokemonCenter_1F": "SandgemTown_PokemonCenter_1F",
    "SandgemTown_PokemonCenter_2F": "SandgemTown_PokemonCenter_2F",
    "SandgemTown_Mart": "SandgemTown_Mart",
    # --- Jubilife City ---
    "JUBILIFE_CITY": "JubilifeCity",
    "JUBILIFE_CITY_MART": "JubilifeCity_Mart",
    "JUBILIFE_CITY_POKECENTER_1F": "JubilifeCity_PokemonCenter_1F",
    "JUBILIFE_CITY_POKECENTER_2F": "JubilifeCity_PokemonCenter_2F",
    "POKETCH_CO_1F": "JubilifeCity_PoketchCompany_F1",
    "POKETCH_CO_2F": "JubilifeCity_PoketchCompany_F2",
    "POKETCH_CO_3F": "JubilifeCity_PoketchCompany_F3",
    "JUBILIFE_TV_1F": "JubilifeCity_JubilifeTV_F1",
    "JUBILIFE_TV_2F": "JubilifeCity_JubilifeTV_F2",
    "JUBILIFE_TV_3F": "JubilifeCity_JubilifeTV_F3",
    "JUBILIFE_TV_4F": "JubilifeCity_JubilifeTV_F4",
    "JUBILIFE_TV_2F_GALLERY": "JubilifeCity_JubilifeTV_F2",
    "JUBILIFE_CITY_SOUTH_HOUSE_1F": "JubilifeCity_Flat2_F1",
    "JUBILIFE_CITY_SOUTH_HOUSE_2F": "JubilifeCity_Flat2_F2",
    "JUBILIFE_CITY_CONDOMINIUMS_1F": "JubilifeCity_Flat3_F1",
    "JUBILIFE_CITY_CONDOMINIUMS_2F": "JubilifeCity_Flat3_F2",
    "TRAINERS_SCHOOL": "JubilifeCity_PokemonSchool",
    "JUBILIFE_CITY_SOUTHWEST_HOUSE_1F": "JubilifeCity_Flat1_F1",
    "JUBILIFE_CITY_SOUTHWEST_HOUSE_2F": "JubilifeCity_Flat1_F2",
    # --- Canalave City ---
    "CANALAVE_CITY": "CanalaveCity",
    "CANALAVE_CITY_MART": "CanalaveCity_Mart",
    "CANALAVE_CITY_GYM": "CanalaveCity_Gym",
    "CANALAVE_CITY_POKECENTER_1F": "CanalaveCity_PokemonCenter_1F",
    "CANALAVE_CITY_POKECENTER_2F": "CanalaveCity_PokemonCenter_2F",
    "CANALAVE_LIBRARY_1F": "CanalaveCity_Library_F1",
    "CANALAVE_LIBRARY_2F": "CanalaveCity_Library_F2",
    "CANALAVE_LIBRARY_3F": "CanalaveCity_Library_F3",
    "CANALAVE_CITY_SOUTHEAST_HOUSE": "CanalaveCity_House4",
    "CANALAVE_CITY_EAST_HOUSE": "CanalaveCity_House2",
    "CANALAVE_CITY_SAILOR_ELDRITCH_HOUSE": "CanalaveCity_House3",
    "CANALAVE_CITY_WEST_HOUSE": "CanalaveCity_House1",
    # --- Oreburgh City ---
    "OREBURGH_CITY": "OreburghCity",
    "OREBURGH_CITY_MART": "OreburghCity_Mart",
    "OREBURGH_CITY_GYM": "OreburghCity_Gym",
    "OREBURGH_CITY_POKECENTER_1F": "OreburghCity_PokemonCenter_1F",
    "OREBURGH_CITY_POKECENTER_2F": "OreburghCity_PokemonCenter_2F",
    "OREBURGH_CITY_NORTHWEST_HOUSE_1F": "OreburghCity_Flat1_F1",
    "OREBURGH_CITY_NORTHWEST_HOUSE_2F": "OreburghCity_Flat1_F2",
    "OREBURGH_CITY_NORTH_HOUSE_1F": "OreburghCity_Flat2_F1",
    "OREBURGH_CITY_NORTH_HOUSE_2F": "OreburghCity_Flat2_F2",
    "OREBURGH_CITY_MIDDLE_HOUSE": "OreburghCity_House1",
    "MINING_MUSEUM": "OreburghCity_MiningMuseum",
    "OREBURGH_CITY_WEST_HOUSE": "OreburghCity_House2",
    "OREBURGH_CITY_EAST_HOUSE_1F": "OreburghCity_Flat3_F1",
    "OREBURGH_CITY_EAST_HOUSE_2F": "OreburghCity_Flat3_F2",
    "OREBURGH_CITY_SOUTH_HOUSE": "OreburghCity_House3",
    # --- Eterna City ---
    "ETERNA_CITY": "EternaCity",
    "ETERNA_CITY_MART": "EternaCity_Mart",
    "ETERNA_CITY_GYM": "EternaCity_Gym",
    "ETERNA_CITY_POKECENTER_1F": "EternaCity_PokemonCenter_F1",
    "ETERNA_CITY_POKECENTER_2F": "EternaCity_PokemonCenter_F2",
    "CYCLE_SHOP": "EternaCity_CycleShop",
    "TEAM_GALACTIC_ETERNA_BUILDING_1F": "EternaCity_GalacticBuilding_1F",
    "TEAM_GALACTIC_ETERNA_BUILDING_2F": "EternaCity_GalacticBuilding_2F",
    "TEAM_GALACTIC_ETERNA_BUILDING_3F": "EternaCity_GalacticBuilding_3F",
    "TEAM_GALACTIC_ETERNA_BUILDING_4F": "EternaCity_GalacticBuilding_4F",
    "ETERNA_CITY_CONDOMINIUMS_1F": "EternaCity_Flat1_F1",
    "ETERNA_CITY_CONDOMINIUMS_2F": "EternaCity_Flat1_F2",
    "ETERNA_CITY_CONDOMINIUMS_3F": "EternaCity_Flat1_F3",
    "ROUTE_206_CYCLING_ROAD_NORTH_GATE": "Route206_North",
    "ETERNA_CITY_HERB_SHOP": "EternaCity_HerbShop",
    "ETERNA_CITY_SOUTH_HOUSE": "EternaCity_House1",
    "ETERNA_CITY_EAST_HOUSE": "EternaCity_House2",
    "ETERNA_CITY_UNDERGROUND_MAN_HOUSE": "EternaCity_UndergroundManHouse",
    # --- Hearthome City ---
    "HEARTHOME_CITY": "HearthomeCity",
    "HEARTHOME_CITY_MART": "HearthomeCity_Mart",
    "HEARTHOME_CITY_GYM_ENTRANCE_ROOM": "HearthomeCity_Gym",
    "HEARTHOME_CITY_GYM_TRAINER_ROOM_1": "HearthomeCity_Gym",
    "HEARTHOME_CITY_GYM_TRAINER_ROOM_2": "HearthomeCity_Gym",
    "HEARTHOME_CITY_GYM_LEADER_ROOM": "HearthomeCity_Gym",
    "HEARTHOME_CITY_POKECENTER_1F": "HearthomeCity_PokemonCenter_1F",
    "HEARTHOME_CITY_POKECENTER_2F": "HearthomeCity_PokemonCenter_2F",
    "HEARTHOME_CITY_SOUTHEAST_HOUSE_1F": "HearthomeCity_Flat2_F1",
    "HEARTHOME_CITY_SOUTHEAST_HOUSE_2F": "HearthomeCity_Flat2_F2",
    "HEARTHOME_CITY_POKEMON_FAN_CLUB": "HearthomeCity_PokemonFanClub",
    "ROUTE_208_GATE_TO_HEARTHOME_CITY": "Route208_Access",
    "ROUTE_209_GATE_TO_HEARTHOME_CITY": "Route209_Access",
    "ROUTE_212_GATE_TO_HEARTHOME_CITY": "Route212_Access",
    "HEARTHOME_CITY_NORTHEAST_HOUSE_1F": "HearthomeCity_Flat1_F1",
    "HEARTHOME_CITY_NORTHEAST_HOUSE_2F": "HearthomeCity_Flat1_F2",
    "HEARTHOME_CITY_NORTHWEST_HOUSE": "HearthomeCity_House1",
    "CONTEST_HALL_LOBBY": "LilycoveCity_ContestLobby",
    "FOREIGN_BUILDING": "HearthomeCity_ForeignBuilding",
    # --- Pastoria City ---
    "PASTORIA_CITY": "PastoriaCity",
    "PASTORIA_CITY_MART": "PastoriaCity_Mart",
    "PASTORIA_CITY_GYM": "PastoriaCity_Gym",
    "PASTORIA_CITY_POKECENTER_1F": "PastoriaCity_PokemonCenter_1F",
    "PASTORIA_CITY_POKECENTER_2F": "PastoriaCity_PokemonCenter_2F",
    "PASTORIA_CITY_OBSERVATORY_GATE_1F": "PastoriaCity_GreatMarshGate",
    "PASTORIA_CITY_OBSERVATORY_GATE_2F": "PastoriaCity_GreatMarshGate",
    "PASTORIA_CITY_SOUTHWEST_HOUSE": "PastoriaCity_House5",
    "PASTORIA_CITY_MIDDLE_HOUSE": "PastoriaCity_House3",
    "PASTORIA_CITY_EAST_HOUSE": "PastoriaCity_House4",
    "PASTORIA_CITY_NORTH_HOUSE": "PastoriaCity_House1",
    "PASTORIA_CITY_NORTHEAST_HOUSE": "PastoriaCity_House2",
    # --- Veilstone City ---
    "VEILSTONE_CITY": "VeilstoneCity",
    "VEILSTONE_CITY_GYM": "VeilstoneCity_Gym",
    "VEILSTONE_CITY_POKECENTER_1F": "VeilstoneCity_PokemonCenter_1F",
    "VEILSTONE_CITY_POKECENTER_2F": "VeilstoneCity_PokemonCenter_2F",
    "VEILSTONE_STORE_1F": "VeilstoneCity_DepartmentStore_1F",
    "VEILSTONE_STORE_2F": "VeilstoneCity_DepartmentStore_2F",
    "VEILSTONE_STORE_3F": "VeilstoneCity_DepartmentStore_3F",
    "VEILSTONE_STORE_4F": "VeilstoneCity_DepartmentStore_4F",
    "VEILSTONE_STORE_5F": "VeilstoneCity_DepartmentStore_5F",
    "VEILSTONE_STORE_B1F": "VeilstoneCity_DepartmentStore_1F",
    "VEILSTONE_CITY_GALACTIC_WAREHOUSE": "VeilstoneCity_GalacticWarehouse",
    "VEILSTONE_CITY_SOUTHEAST_HOUSE": "VeilstoneCity_House4",
    "VEILSTONE_CITY_NORTHWEST_HOUSE": "VeilstoneCity_House1",
    "VEILSTONE_CITY_NORTHEAST_HOUSE": "VeilstoneCity_House2",
    "VEILSTONE_CITY_SOUTHWEST_HOUSE": "VeilstoneCity_House3",
    "ROUTE_215_GATE_TO_VEILSTONE_CITY": "Route215_Access",
    # --- Sunyshore City ---
    "SUNYSHORE_CITY": "SunyshoreCity",
    "SUNYSHORE_CITY_POKECENTER_1F": "SunyshoreCity_PokemonCenter_1F",
    "SUNYSHORE_CITY_POKECENTER_2F": "SunyshoreCity_PokemonCenter_2F",
    "SUNYSHORE_CITY_MART": "SunyshoreCity_Mart",
    "SUNYSHORE_CITY_GYM_ROOM_1": "SunyshoreCity_Gym",
    "SUNYSHORE_CITY_GYM_ROOM_2": "SunyshoreCity_Gym",
    "SUNYSHORE_CITY_GYM_ROOM_3": "SunyshoreCity_Gym",
    "SUNYSHORE_MARKET": "SunyshoreCity_Market",
    "SUNYSHORE_CITY_NORTHEAST_HOUSE": "SunyshoreCity_House2",
    "SUNYSHORE_CITY_WEST_HOUSE": "SunyshoreCity_House3",
    "SUNYSHORE_CITY_NORTHWEST_HOUSE": "SunyshoreCity_House1",
    "SUNYSHORE_CITY_EAST_HOUSE": "SunyshoreCity_House4",
    "VISTA_LIGHTHOUSE": "SunyshoreCity_VistaLighthouse",
    # --- Snowpoint City ---
    "SNOWPOINT_CITY": "SnowpointCity",
    "SNOWPOINT_CITY_MART": "SnowpointCity_Mart",
    "SNOWPOINT_CITY_GYM": "SnowpointCity_Gym_1F",
    "SNOWPOINT_CITY_POKECENTER_1F": "SnowpointCity_PokemonCenter_1F",
    "SNOWPOINT_CITY_POKECENTER_2F": "SnowpointCity_PokemonCenter_2F",
    "SNOWPOINT_CITY_WEST_HOUSE": "SnowpointCity_House1",
    "SNOWPOINT_CITY_EAST_HOUSE": "SnowpointCity_House2",
    # --- Pokemon League ---
    "POKEMON_LEAGUE": "PokmonLeague",  # Morti directory spelling lacks 'e'
    "POKEMON_LEAGUE_SOUTH_POKECENTER_1F": "PokemonLeague_SouthPokemonCenter_1F",
    "POKEMON_LEAGUE_SOUTH_POKECENTER_2F": "PokemonLeague_SouthPokemonCenter_2F",
    "POKEMON_LEAGUE_NORTH_POKECENTER_1F": "PokemonLeague_NorthPokemonCenter_1F",
    "POKEMON_LEAGUE_NORTH_POKECENTER_2F": "PokemonLeague_NorthPokemonCenter_2F",
    "POKEMON_LEAGUE_AARON_ROOM": "PokemonLeague_AaronRoom",
    "POKEMON_LEAGUE_BERTHA_ROOM": "PokemonLeague_BerthaRoom",
    "POKEMON_LEAGUE_FLINT_ROOM": "PokemonLeague_FlintRoom",
    "POKEMON_LEAGUE_LUCIAN_ROOM": "PokemonLeague_LucianRoom",
    "POKEMON_LEAGUE_CHAMPION_ROOM": "PokemonLeague_ChampionRoom",
    "POKEMON_LEAGUE_HALL_OF_FAME": "PokemonLeague_HallOfFameRoom",
    # --- Dungeons & Landmarks ---
    "OREBURGH_MINE_B1F": "OreburghMine_B1F",
    "OREBURGH_MINE_B2F": "OreburghMine_B2F",
    "VALLEY_WINDWORKS_OUTSIDE": "ValleyWindworks",
    "VALLEY_WINDWORKS_BUILDING": "ValleyWindoworks_Indoor",  # Morti directory spelling
    "ETERNA_FOREST_OUTSIDE": "Route205_North",
    "ETERNA_FOREST": "EternaForest",
    "FUEGO_IRONWORKS_OUTSIDE": "FuegoIronworks",
    "FUEGO_IRONWORKS_BUILDING": "FuegoIronworks_Inside",
    "MT_CORONET_1F_SOUTH": "MtCoronet_1F_South",
    "MT_CORONET_2F": "MtCoronet_2F",
    "MT_CORONET_3F": "MtCoronet_3F",
    "MT_CORONET_OUTSIDE_NORTH": "MtCoronet_Outside_North",
    "MT_CORONET_OUTSIDE_SOUTH": "MtCoronet_Outside_South",
    "MT_CORONET_4F_ROOMS_1_AND_2": "MtCoronet_4F_Room1",
    "MT_CORONET_4F_ROOM_3": "MtCoronet_4F_Room3",
    "MT_CORONET_5F": "MtCoronet_5F",
    "MT_CORONET_6F": "MtCoronet_6F",
    "MT_CORONET_1F_TUNNEL_ROOM": "MtCoronet_1F_TunnelRoom",
    "MT_CORONET_1F_NORTH_ROOM_2": "MtCoronet_1F_North_Room2",
    "MT_CORONET_1F_NORTH_ROOM_1": "MtCoronet_1F_North_Room1",
    "MT_CORONET_B1F": "MtCoronet_B1F",
    "SPEAR_PILLAR": "SpearPillar",
    "SPEAR_PILLAR_DISTORTED": "SpearPillar",
    # --- Solaceon Ruins ---
    "SOLACEON_RUINS_ROOM_1": "SolaceonRuins_Room1",
    "SOLACEON_RUINS_ROOM_2_NORTHEAST_DEAD_END": "SolaceonRuins_Room2_Northeast",
    "SOLACEON_RUINS_ROOM_1_NORTHWEST_DEAD_END": "SolaceonRuins_Room1_Northwest",
    "SOLACEON_RUINS_ROOM_2": "SolaceonRuins_Room2",
    "SOLACEON_RUINS_ROOM_1_SOUTHEAST_DEAD_END": "SolaceonRuins_Room1_Southeast",
    "SOLACEON_RUINS_ROOM_3": "SolaceonRuins_Room3",
    "SOLACEON_RUINS_ROOM_2_SOUTHEAST_DEAD_END": "SolaceonRuins_Room2_Southeast",
    "SOLACEON_RUINS_ROOM_6_SOUTHEAST_DEAD_END": "SolaceonRuins_Room6_Southeast",
    "SOLACEON_RUINS_ROOM_5_SOUTHWEST_DEAD_END": "SolaceonRuins_Room5_Southwest",
    "SOLACEON_RUINS_ROOM_3_NORTHWEST_DEAD_END": "SolaceonRuins_Room3_Northwest",
    "SOLACEON_RUINS_ROOM_3_SOUTHWEST_DEAD_END": "SolaceonRuins_Room3_Southwest",
    "SOLACEON_RUINS_ROOM_4": "SolaceonRuins_Room4",
    "SOLACEON_RUINS_ROOM_6": "SolaceonRuins_Room6",
    "SOLACEON_RUINS_ROOM_5": "SolaceonRuins_Room5",
    "SOLACEON_RUINS_ROOM_7": "SolaceonRuins_Room7",
    "SOLACEON_RUINS_ROOM_4_SOUTHEAST_DEAD_END": "SolaceonRuins_Room4_Southeast",
    "SOLACEON_RUINS_ROOM_6_NORTHWEST_DEAD_END": "SolaceonRuins_Room6_Northwest",
    "SOLACEON_RUINS_ROOM_5_SOUTHEAST_DEADEND": "SolaceonRuins_Room5_Southeast",
    # --- Victory Road & Caves ---
    "VICTORY_ROAD_1F": "SinnohVictoryRoad_1F",
    "VICTORY_ROAD_2F": "SinnohVictoryRoad_2F",
    "VICTORY_ROAD_B1F": "SinnohVictoryRoad_B1F",
    "RAVAGED_PATH": "RavagedPath",
    "FLOAROMA_MEADOW": "FloaromaMeadow",
    "FLOAROMA_MEADOW_HOUSE": "FloaromaMeadow_House",
    "OREBURGH_GATE_1F": "OreburghGate_1F",
    "OREBURGH_GATE_B1F": "OreburghGate_B1F",
    "SENDOFF_SPRING": "SendoffSpring",
    "WAYWARD_CAVE_1F": "WaywardCave_1F",
    "WAYWARD_CAVE_B1F": "WaywardCave_B1F",
    "TROPHY_GARDEN": "TrophyGarden",
    "IRON_ISLAND": "IronIsland",
    "IRON_ISLAND_1F": "IronIsland_1F",
    "IRON_ISLAND_B1F_LEFT_ROOM": "IronIsland_B1F_Left",
    "IRON_ISLAND_B1F_RIGHT_ROOM": "IronIsland_B1F_Right",
    "IRON_ISLAND_B2F_RIGHT_ROOM": "IronIsland_B2F_Right",
    "IRON_ISLAND_B2F_LEFT_ROOM": "IronIsland_B2F_Left",
    "IRON_ISLAND_B3F": "IronIsland_B3F",
    "IRON_ISLAND_HOUSE": "IronIsland_House",
    # --- Old Chateau ---
    "OLD_CHATEAU": "OldChateau_Entrance",
    "OLD_CHATEAU_DINING_AREA": "OldChateau_DiningRoom",
    "OLD_CHATEAU_SIDE_ROOMS": "OldChateau_SideRoom_1",
    "OLD_CHATEAU_CORRIDOR": "OldChateau_2F",
    "OLD_CHATEAU_BACK_WEST_ROOM": "OldChateau_2F",
    "OLD_CHATEAU_BACK_MIDDLE_WEST_ROOM": "OldChateau_2F",
    "OLD_CHATEAU_BACK_MIDDLE_ROOM": "OldChateau_2F",
    "OLD_CHATEAU_BACK_MIDDLE_EAST_ROOM": "OldChateau_2F",
    "OLD_CHATEAU_BACK_EAST_ROOM": "OldChateau_2F",
    # --- Galactic HQ ---
    "GALACTIC_HQ_1F": "GalacticHQ_1F",
    "GALACTIC_HQ_2F": "GalacticHQ_2F",
    "GALACTIC_HQ_3F": "GalacticHQ_3F",
    "GALACTIC_HQ_4F": "GalacticHQ_4F",
    "GALACTIC_HQ_B1F": "GalacticHQ_B1F",
    "GALACTIC_HQ_B2F": "GalacticHQ_B2F",
    "GALACTIC_HQ_CONTROL_ROOM": "GalacticHQ_ControlRoom",
    "GALACTIC_HQ_LABORATORY": "GalacticHQ_Laboratory",
    "GALACTIC_HQ_HALL": "GalacticHQ_Hall",
    # --- Lakes & Lakefronts ---
    "LAKE_VERITY_LOW_WATER": "LakeVerity_LowWater",
    "VERITY_CAVERN": "LakeVerity_Cavern",
    "LAKE_VALOR_DRAINED": "LakeValor_Drained",
    "LAKE_VALOR": "LakeValor",
    "VALOR_CAVERN": "LakeValor_Cavern",
    "LAKE_ACUITY_LOW_WATER": "LakeAcuity_LowWater",
    "LAKE_ACUITY": "LakeAcuity",
    "ACUITY_CAVERN": "LakeAcuity_Cavern",
    "VALOR_LAKEFRONT": "ValorLakefront",
    "RESTAURANT": "ValorLakefront_Restaurant",
    "GRAND_LAKE_VALOR_LAKEFRONT_EAST_HOUSE": "ValorLakefront_House1",
    "GRAND_LAKE_VALOR_LAKEFRONT_WEST_HOUSE": "ValorLakefront_House2",
    "ACUITY_LAKEFRONT": "AcuityLakefront",
    "SPRING_PATH": "SpringPath",
    # --- Routes & Route Interiors ---
    "ROUTE_202": "Route202",
    "ROUTE_203": "Route203",
    "ROUTE_204_SOUTH": "Route204",
    "ROUTE_204_NORTH": "Route204",
    "ROUTE_205_SOUTH": "Route205_South",
    "ROUTE_205_HOUSE": "Route205_House",
    "ROUTE_205_NORTH": "Route205_North",
    "ROUTE_206": "Route206",
    "ROUTE_206_CYCLING_ROAD_SOUTH_GATE": "Route206_South",
    "ROUTE_207": "Route207",
    "ROUTE_208": "Route208",
    "ROUTE_208_HOUSE": "Route208_House",
    "ROUTE_209": "Route209",
    "ROUTE_209_LOST_TOWER_1F": "LostTower_1F",
    "ROUTE_209_LOST_TOWER_2F": "LostTower_2F",
    "ROUTE_209_LOST_TOWER_3F": "LostTower_3F",
    "ROUTE_209_LOST_TOWER_4F": "LostTower_4F",
    "ROUTE_209_LOST_TOWER_5F": "LostTower_5F",
    "ROUTE_210_SOUTH": "Route210_South",
    "ROUTE_210_NORTH": "Route210_North",
    "ROUTE_210_GRANDMA_WILMA_HOUSE": "Route210_House",
    "CAFE": "Route210_Cafe",
    "ROUTE_211_WEST": "Route211_West",
    "ROUTE_211_EAST": "Route211_East",
    "ROUTE_212_NORTH": "Route212_North",
    "POKEMON_MANSION": "PokemonMansion",
    "POKEMON_MANSION_MAIDS_ROOM": "PokemonMansion_MaidsRoom",
    "POKEMON_MANSION_OFFICE": "PokemonMansion_Office",
    "ROUTE_212_SOUTH": "Route212_South",
    "ROUTE_212_HOUSE": "Route212_House",
    "ROUTE_213": "Route213",
    "ROUTE_213_GATE_TO_PASTORIA_CITY": "Route213_Access",
    "FOOTSTEP_HOUSE": "Route213_FootstepHouse",
    "GRAND_LAKE_ROUTE_213_LOBBY": "HotelGrandLake",
    "GRAND_LAKE_ROUTE_213_EAST_HOUSE": "Route213_House1",
    "GRAND_LAKE_ROUTE_213_NORTHWEST_HOUSE": "Route213_House3",
    "GRAND_LAKE_ROUTE_213_NORTHEAST_HOUSE": "Route213_House2",
    "ROUTE_214": "Route214",
    "ROUTE_214_GATE_TO_VEILSTONE_CITY": "Route214_Access",
    "ROUTE_215": "Route215",
    "ROUTE_216": "Route216",
    "ROUTE_216_HOUSE": "Route216_House",
    "ROUTE_217": "Route217",
    "ROUTE_217_WEST_HOUSE": "Route217_House2",
    "ROUTE_217_NORTHEAST_HOUSE": "Route217_House1",
    "ROUTE_218": "Route218",
    "ROUTE_218_GATE_TO_JUBILIFE_CITY": "Route218_East",
    "ROUTE_218_GATE_TO_CANALAVE_CITY": "Route218_West",
    "ROUTE_220": "Route220",
    "ROUTE_221": "Route221",
    "ROUTE_221_HOUSE": "Route221_House",
    "ROUTE_222": "Route222",
    "ROUTE_222_WEST_HOUSE": "Route222_House2",
    "ROUTE_222_EAST_HOUSE": "Route222_House1",
    "ROUTE_222_GATE_TO_SUNYSHORE_CITY": "Route222_Access",
    "ROUTE_223": "Route223",
    # --- Towns: Twinleaf, Sandgem, Floaroma, Solaceon, Celestic ---
    "TWINLEAF_TOWN_NORTHEAST_HOUSE": "TwinleafTown_House2",
    "TWINLEAF_TOWN_SOUTHWEST_HOUSE": "TwinleafTown_Haouse1",  # Morti directory spelling
    "SANDGEM_TOWN_COUNTERPART_HOUSE_1F": "SandgemTown_RivalHouse_F1",
    "SANDGEM_TOWN_COUNTERPART_HOUSE_2F": "SandgemTown_RivalHouse_F2",
    "SANDGEM_TOWN_HOUSE": "SandgemTown_House1",
    "FLOAROMA_TOWN": "FloaromaTown",
    "FLOAROMA_TOWN_MART": "FloaromaTown_Mart",
    "FLOAROMA_TOWN_POKECENTER_1F": "FloaromaTown_PokemonCenter_1F",
    "FLOAROMA_TOWN_POKECENTER_2F": "FloaromaTwon_PokemonCenter_2F",  # Morti directory spelling
    "FLOWER_SHOP": "FloaromaTown_FlowerShop",
    "FLOAROMA_TOWN_SOUTHEAST_HOUSE": "FloaromaTown_House2",
    "FLOAROMA_TOWN_MIDDLE_HOUSE": "FloaromaTown_House1",
    "SOLACEON_TOWN": "SolaceonTown",
    "SOLACEON_TOWN_MART": "SolaceonTown_Mart",
    "SOLACEON_TOWN_POKECENTER_1F": "SolaceonTown_PokemonCenter_1F",
    "SOLACEON_TOWN_POKECENTER_2F": "SolaceonTown_PokemonCenter_2F",
    "POKEMON_DAY_CARE": "SolaceonTown_DayCare",
    "SOLACEON_TOWN_NORTHEAST_HOUSE": "SolaceonTown_House2",
    "SOLACEON_TOWN_POKEMON_NEWS_PRESS": "SolaceonTown_NewsPress",
    "SOLACEON_TOWN_NORTH_HOUSE": "SolaceonTown_House3",
    "SOLACEON_TOWN_EAST_HOUSE": "SolaceonTown_House1",
    "CELESTIC_TOWN": "CelesticTown",
    "CELESTIC_TOWN_POKECENTER_1F": "CelesticTown_PokemonCenter_1F",
    "CELESTIC_TOWN_POKECENTER_2F": "CelesticTown_PokemonCenter_2F",
    "CELESTIC_TOWN_NORTH_HOUSE": "CelesticTown_House2",
    "CELESTIC_TOWN_NORTHWEST_HOUSE": "CelesticTown_House1",
    "CELESTIC_TOWN_NORTHEAST_HOUSE": "CelesticTown_House3",
    "CELESTIC_TOWN_SOUTHWEST_HOUSE": "CelesticTown_House4",
    "CELESTIC_TOWN_CAVE": "CelesticTown_Ruins",
}

_TILESET_STRUCT_RE = re.compile(
    r"const\s+struct\s+Tileset\s+(gTileset_\w+)\s*=\s*\{(.*?)\};",
    re.S,
)
_FIELD_RE = re.compile(r"\.(\w+)\s*=\s*([^,\n]+)")


def strip_frlg_blocks(text: str) -> str:
    """Keep Emerald (``!IS_FRLG``) sections of pokeemerald-expansion headers and drop ``IS_FRLG`` branches."""
    out: list[str] = []
    stack: list[bool] = []
    for line in text.splitlines(True):
        stripped = line.strip()
        if stripped.startswith("#if !IS_FRLG"):
            stack.append(True)
        elif stripped.startswith("#if IS_FRLG") or stripped.startswith("#ifdef IS_FRLG"):
            stack.append(False)
        elif stripped.startswith("#if"):
            stack.append(True)
        elif stripped.startswith("#else"):
            if stack:
                stack[-1] = not stack[-1]
        elif stripped.startswith("#endif"):
            if stack:
                stack.pop()
        else:
            if all(stack):
                out.append(line)
    return "".join(out)


def parse_morti_tileset_headers(headers_path: Path) -> dict[str, dict[str, str]]:
    """Parse Emerald ``const struct Tileset gTileset_*`` definitions from Morti's ``headers.h``."""
    text = strip_frlg_blocks(Path(headers_path).read_text(encoding="utf-8"))
    parsed: dict[str, dict[str, str]] = {}
    for match in _TILESET_STRUCT_RE.finditer(text):
        symbol, body = match.group(1), match.group(2)
        parsed[symbol] = {
            field: value.strip() for field, value in _FIELD_RE.findall(body)
        }
    return parsed


def _resolve_tileset_asset_dirs(morti_root: Path, symbols: list[str]) -> set[str]:
    headers = parse_morti_tileset_headers(morti_root / "src/data/tilesets/headers.h")
    graphics_txt = strip_frlg_blocks((morti_root / "src/data/tilesets/graphics.h").read_text(encoding="utf-8"))
    graphics_c = morti_root / "src/graphics.c"
    if graphics_c.is_file():
        graphics_txt += "\n" + strip_frlg_blocks(graphics_c.read_text(encoding="utf-8"))
    metatiles_txt = strip_frlg_blocks((morti_root / "src/data/tilesets/metatiles.h").read_text(encoding="utf-8"))

    dirs: set[str] = set()
    for sym in symbols:
        fields = headers[sym]
        tm = re.search(
            rf"\b{re.escape(fields['tiles'])}\s*\[[^\]]*\]\s*=\s*INC(?:GFX|BIN)_U32\(\"([^\"]+)\"",
            graphics_txt,
        )
        pm = re.search(
            rf"\b{re.escape(fields['palettes'])}\s*\[[^\]]*\]\[[^\]]*\]\s*=\s*\{{(.*?)\}};",
            graphics_txt,
            re.S,
        )
        mm = re.search(
            rf"\b{re.escape(fields['metatiles'])}\s*\[[^\]]*\]\s*=\s*INCBIN_U16\(\"([^\"]+)\"",
            metatiles_txt,
        )
        am = re.search(
            rf"\b{re.escape(fields['metatileAttributes'])}\s*\[[^\]]*\]\s*=\s*INCBIN_(?:U16|U32)\(\"([^\"]+)\"",
            metatiles_txt,
        )
        if not (tm and pm and mm and am):
            raise ValueError(f"Could not resolve Morti tileset asset paths for '{sym}'")
        png_rel = re.sub(r"\.4bpp(?:\.\w+)?$", ".png", tm.group(1))
        dirs.add(str(Path(png_rel).parent.as_posix()))
        dirs.add(str(Path(mm.group(1)).parent.as_posix()))
        dirs.add(str(Path(am.group(1)).parent.as_posix()))
        for pal_rel in re.findall(r'INC(?:GFX|BIN)_U16\("([^"]+)"', pm.group(1)):
            dirs.add(str(Path(pal_rel).parent.as_posix()))
    return dirs


def required_morti_paths(morti_root: Path | None = None) -> list[str]:
    """Return sorted repo-relative paths needed from ``Sinnoh-pokeemerald-expansion``."""
    paths: set[str] = {
        "data/layouts/layouts.json",
        "src/data/tilesets/headers.h",
        "src/data/tilesets/graphics.h",
        "src/data/tilesets/metatiles.h",
        "src/graphics.c",
        "src/tileset_anims.c",
        "include/tileset_anims.h",
        "include/constants/metatile_behaviors.h",
        # Eterna Gym flower animation frames reused by InitTilesetAnim_EternaGym
        "data/tilesets/secondary/celadon_gym_frlg/anim/flowers",
    }
    for morti_map in SINNOH_MORTI_MAPS.values():
        paths.add(f"data/maps/{morti_map}")

    if morti_root is None:
        paths.update(("data/layouts", "data/tilesets/primary", "data/tilesets/secondary"))
        return sorted(paths)

    morti_root = Path(morti_root)
    info = validate_manifest(morti_root)
    for meta in info["maps"].values():
        paths.add(str(Path(meta["blockdata_filepath"]).parent.as_posix()))
        paths.add(str(Path(meta["border_filepath"]).parent.as_posix()))
    paths.update(
        _resolve_tileset_asset_dirs(
            morti_root,
            [*info["primary_tilesets"], *info["secondary_tilesets"]],
        )
    )
    return sorted(paths)


def validate_manifest(morti_root: Path) -> dict:
    """Validate complete 355-map Horizon Sinnoh classification against ``morti_root``.

    Verifies:
    - ``SINNOH_MORTI_MAPS`` and ``RETAINED_HORIZON_SINNOH_MAPS`` are strictly disjoint
      and together cover all 355 ``EXPECTED_HORIZON_SINNOH_MAPS`` exactly once.
    - Every mapped Morti directory, ``map.json``, ``layouts.json`` entry,
      ``blockdata_filepath``, ``border_filepath``, ``primary_tileset``, and
      ``secondary_tileset`` exists in ``morti_root``.
    - Every mapped Morti layout uses standard Emerald 512/512 geometry
      (``layout_version`` absent or ``"emerald"``; rejects ``"frlg"``/``"hns"``).
    - Every mapped Morti map has positive width & height, exact ``width * height * 2``
      blockdata bytes, and 8-byte 2x2 ``border.bin``.
    """
    morti_root = Path(morti_root)
    expected_set = set(EXPECTED_HORIZON_SINNOH_MAPS)
    mapped_set = set(SINNOH_MORTI_MAPS.keys())
    retained_set = set(RETAINED_HORIZON_SINNOH_MAPS)

    overlap = mapped_set & retained_set
    if overlap:
        raise ValueError(
            f"SINNOH_MORTI_MAPS and RETAINED_HORIZON_SINNOH_MAPS overlap: {sorted(overlap)}"
        )

    covered = mapped_set | retained_set
    if covered != expected_set:
        missing = sorted(expected_set - covered)
        extra = sorted(covered - expected_set)
        raise ValueError(
            f"Sinnoh manifest coverage mismatch (expected {len(expected_set)}, got {len(covered)}): "
            f"missing={missing}, extra={extra}"
        )

    layouts_path = morti_root / "data" / "layouts" / "layouts.json"
    headers_path = morti_root / "src" / "data" / "tilesets" / "headers.h"
    if not layouts_path.is_file():
        raise FileNotFoundError(f"Missing Morti layouts manifest: {layouts_path}")
    if not headers_path.is_file():
        raise FileNotFoundError(f"Missing Morti tileset headers: {headers_path}")

    layouts_raw = json.loads(layouts_path.read_text(encoding="utf-8"))["layouts"]
    layouts_by_id = {
        entry["id"]: entry for entry in layouts_raw if isinstance(entry, dict) and "id" in entry
    }
    tileset_headers = parse_morti_tileset_headers(headers_path)

    primary_tilesets: set[str] = set()
    secondary_tilesets: set[str] = set()
    callbacks_by_tileset: dict[str, str] = {}
    maps_meta: dict[str, dict] = {}

    for horizon_name in EXPECTED_HORIZON_SINNOH_MAPS:
        if horizon_name in retained_set:
            continue
        morti_dir = SINNOH_MORTI_MAPS[horizon_name]
        map_dir = morti_root / "data" / "maps" / morti_dir
        map_json_path = map_dir / "map.json"
        if not map_dir.is_dir() or not map_json_path.is_file():
            raise FileNotFoundError(f"{horizon_name}: missing donor map.json at {map_json_path}")

        map_data = json.loads(map_json_path.read_text(encoding="utf-8"))
        layout_id = map_data.get("layout")
        if not layout_id or layout_id not in layouts_by_id:
            raise ValueError(f"{horizon_name} ({morti_dir}): unknown layout '{layout_id}'")
        layout = layouts_by_id[layout_id]

        raw_version = layout.get("layout_version")
        layout_version = "emerald" if raw_version is None else raw_version
        if layout_version != "emerald":
            raise ValueError(
                f"{horizon_name} ({morti_dir}): expected standard Emerald layout_version "
                f"(absent or 'emerald'), got '{raw_version}'"
            )

        width = int(layout["width"])
        height = int(layout["height"])
        if width <= 0 or height <= 0:
            raise ValueError(
                f"{horizon_name} ({morti_dir}): invalid dimensions {width}x{height}"
            )

        blockdata_rel = layout.get("blockdata_filepath", "")
        border_rel = layout.get("border_filepath", "")
        blockdata_path = morti_root / blockdata_rel
        border_path = morti_root / border_rel
        if not blockdata_path.is_file():
            raise FileNotFoundError(f"{horizon_name} ({morti_dir}): missing blockdata {blockdata_rel}")
        if not border_path.is_file():
            raise FileNotFoundError(f"{horizon_name} ({morti_dir}): missing border {border_rel}")

        expected_block_bytes = width * height * 2
        actual_block_bytes = blockdata_path.stat().st_size
        if actual_block_bytes != expected_block_bytes:
            raise ValueError(
                f"{horizon_name} ({morti_dir}): blockdata size {actual_block_bytes} != "
                f"width*height*2 ({expected_block_bytes})"
            )
        border_bytes = border_path.stat().st_size
        if border_bytes != 8:
            raise ValueError(
                f"{horizon_name} ({morti_dir}): expected 8-byte 2x2 border.bin, got {border_bytes}"
            )

        primary = layout.get("primary_tileset", "")
        secondary = layout.get("secondary_tileset", "")
        if primary not in tileset_headers:
            raise ValueError(f"{horizon_name} ({morti_dir}): missing primary tileset '{primary}'")
        if secondary not in tileset_headers:
            raise ValueError(f"{horizon_name} ({morti_dir}): missing secondary tileset '{secondary}'")

        primary_tilesets.add(primary)
        secondary_tilesets.add(secondary)

        for sym in (primary, secondary):
            cb = tileset_headers[sym].get("callback", "NULL")
            if cb and cb != "NULL":
                callbacks_by_tileset[sym] = cb

        maps_meta[horizon_name] = {
            "morti_map": morti_dir,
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
        "total_horizon_maps": len(EXPECTED_HORIZON_SINNOH_MAPS),
        "retained_count": len(retained_set),
        "mapped_count": len(maps_meta),
        "retained_maps": sorted(retained_set),
        "unique_morti_maps": sorted(set(SINNOH_MORTI_MAPS.values())),
        "primary_tilesets": sorted(primary_tilesets),
        "secondary_tilesets": sorted(secondary_tilesets),
        "callbacks": dict(sorted(callbacks_by_tileset.items())),
        "unique_callbacks": sorted(set(callbacks_by_tileset.values())),
        "maps": maps_meta,
    }
