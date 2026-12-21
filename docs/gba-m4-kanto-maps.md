# M4 Kanto runtime maps and frozen source ledger

**M4.3a activates the playable mainland in `--profile m4`.** The ordered
`HORIZON_M4_KANTO_MAPS` pass installs all 187 import rows, the five retained M3
Pallet source maps, the two Horizon house rooms, six shared Indigo/Johto aliases,
and three active HGSS rooms (`0x4F00`, `0x4F02`, `0x4F03`). `0x4F01` remains NULL.
All 44 approved source pairs compile, including cave sand and cycling water.
See [runtime qualification and hashes](gba-m4-kanto-evidence.md#m43a-remediation)
for the release evidence and capture index.

The runtime converter preserves source geometry and collision, shares an immutable
General metatile prefix across connected banks, emits native animation callbacks,
and validates final packed door and assembly footprints. Arrival-only native warp
indices on frames/rails converge on the adjacent functional aperture; they never
turn those frames into walkable walls. Archived group slots remain NULL rather
than renumbering subsequent maps.

Cinnabar uses native volcanic cliff courses with an active Center and closed
Mansion/Lab/old Gym portals. Rock Tunnel is lit. All five Seafoam floors are linked.
Lavender enters the Radio lobby, Saffron's northwest door enters the train station,
and Vermilion enters an independent harbor gate and native S.S. Aqua assembly.
The three mainland lobbies use enclosed floor plans assembled from native
Building, Contest and Lab metatiles. Every floor, wall, fixture and exit cell
passes the final collision and elevation check. Both halves of each exit mat
are functional. Vermilion's two mats lead to the city and the pier.
The ship's opaque hull is solid and the two-wide boarding ramp is passable.
M4.3b restores Pallet's mainland shoreline and retains the Horizon house and
the Route 1 and Route 21 seams. The ferry attendant is at Vermilion Harbor.
M4.3c uses the existing Emerald interior void metatile `0x201` as the solid
out-of-bounds border for the station, harbor gate and Radio lobby. Each room
uses the Building/Contest or Building/Lab tileset it already referenced. In
the release verifier, camera positions above the south mats expose the border
for an all-black pixel check.
Cerulean Cave requires sixteen badges. The shared Route 28 approach leads to
the Mt. Silver summit, which requires all sixteen Johto and Kanto badges and
an Indigo League victory. Safari play areas, Sevii, Trainer Tower and the Game
Corner minigames remain outside the active graph.

Every Center has `MAP_SCRIPT_ON_RESUME -> CableClub_OnResume`, native nurse healing
and an interior recovery location. The 11 imported Center pairs share the
correct Emerald-format 1F and 2F layouts, including Lavender 2F. In each pair,
the reciprocal stair is at `(1, 6)` and the upstairs receptionists stand on
walkable floor behind the counter. Pallet has a Horizon house with host healing.
Indigo heals at the shared single-floor League lobby `0x4B76`. The old
FireRed upper floor `0x2F01` is archived. The twelve Fly destinations require a visited
flag, global Fly acquisition, the local badge and the same current region. Routes
4 and 10 use the engine's separate Center markers. Fifty filtered FireRed encounter
tables are emitted with Emerald-compatible labels and a map-scoped native consumer
for the tagged land/water attributes; fishing and rock smash use native tables.

The Kanto viewport allowlist covers the converted mainland, retained Pallet rooms, and the new Route 28 approach. Legacy Pallet Continue relocates saves and warps on the retired pier to
`(6, 15)` once and preserves the historical Pallet visit. On Continue, the
player and follower ObjectEvents are synchronized with this landing and its
compiled elevation when the save still carries their retired-pier coordinates.
Vermilion Harbor has a new stable identity (`0x02012304`); the old Pallet pier
receipt never discovers it. Fresh M4 careers carry the migration marker from
initialization, and legacy saves in Hoenn, Johto and Sinnoh are left untouched.

The [M4.3c qualification evidence](gba-m4-kanto-evidence.md#m43c-release-qualification)
indexes the compiled map, first-field, animation and controller checks.

The active mainland event tables contain 14 Seafoam boulders and one in the
Fuchsia Warden's house. The three shared Victory Road floors use their Johto
layouts and events. The ten FireRed Victory Road boulder entries belong to the
superseded FireRed floor headers.

Seafoam reuses the field engine's Strength interaction and hole removal.
Each source boulder's hide flag persists and its receiving boulder's hide flag
clears on the drop. The first Seafoam entry initializes the eight receiving
flags, including when a career enters from the opposite side or visits the
basement first. Persistent native flags `0x4C0–0x4CE` cover initialization
and the 14 boulders. Both receiving flags must clear to select the packed
current-stopped layout on B3F or B4F. That layout and its boulders survive
native Save and cold Continue.

The adapter reads FireRed commit `ce6406d8c2eaf46d543c8a2606de0c3cb1951982`
from a read-only Git archive. Raw `.4bpp.lz` declarations resolve to their original
indexed PNGs. Silph Co. resolves Condominiums pixels/palettes and its independent
metatiles/attributes. No donor checkout is built or edited.

## Identity and owner decisions

The [machine-readable ledger](../tools/ds_to_gba/kanto_m4_ledger.json) retains all
215 audit rows, including archived identities. It contains 187 import candidates,
five M3 maps, six shared M4.2 aliases, and 17 archived maps. Group
`0x4F` is append-only. `0x4F00`, `02`, `03`, and `04` are active. Slot `01` is reserved.
Map indices remain below 128. M3 Horizon rooms `0x4C00–01`, Johto
`0x4B00–7C` and `0x4E00–17`, Mt. Silver summit `0x4B7E`, and Sinnoh group
`0x4D` retain their identities.

Cinnabar retains its active Center after the eruption. Blaine challenges players
on Seafoam Islands B4F. Cerulean Cave has its 16-badge entry gate, Rock
Tunnel is lit, and the ghost tower door enters Lavender Radio lobby `0x4F03`.
Compatible neutral interiors remain donor geometry. Safari is frontage only.
Saffron station service requires repair, Train Pass, and ordinary entry into both
regions, independently of harbor discovery.

| Source map | Existing allocation | Runtime allocation | Disposition |
| --- | --- | --- | --- |
| ViridianForest | `0x2300` | `0x2300` | import |
| MtMoon_1F | `0x2301` | `0x2301` | import |
| MtMoon_B1F | `0x2302` | `0x2302` | import |
| MtMoon_B2F | `0x2303` | `0x2303` | import |
| SSAnne_Exterior | `0x2304` | `0x2304` | import |
| SSAnne_1F_Corridor | `0x2305` | `0x2305` | import |
| SSAnne_2F_Corridor | `0x2306` | `0x2306` | import |
| SSAnne_CaptainsOffice | `0x230B` | `0x230B` | import |
| UndergroundPath_NorthEntrance | `0x231E` | `0x231E` | import |
| UndergroundPath_NorthSouthTunnel | `0x231F` | `0x231F` | import |
| UndergroundPath_SouthEntrance | `0x2320` | `0x2320` | import |
| UndergroundPath_WestEntrance | `0x2321` | `0x2321` | import |
| UndergroundPath_EastWestTunnel | `0x2322` | `0x2322` | import |
| UndergroundPath_EastEntrance | `0x2323` | `0x2323` | import |
| DiglettsCave_NorthEntrance | `0x2324` | `0x2324` | import |
| DiglettsCave_B1F | `0x2325` | `0x2325` | import |
| DiglettsCave_SouthEntrance | `0x2326` | `0x2326` | import |
| VictoryRoad_1F | `0x2327` | `0x4E0B` | shared |
| VictoryRoad_2F | `0x2328` | `0x4E0C` | shared |
| VictoryRoad_3F | `0x2329` | `0x4E0D` | shared |
| RocketHideout_B1F | `0x232A` | `0x232A` | import |
| RocketHideout_B2F | `0x232B` | `0x232B` | import |
| RocketHideout_B3F | `0x232C` | `0x232C` | import |
| RocketHideout_B4F | `0x232D` | `0x232D` | import |
| RocketHideout_Elevator | `0x232E` | `0x232E` | import |
| SilphCo_1F | `0x232F` | `0x232F` | import |
| SilphCo_2F | `0x2330` | `0x2330` | import |
| SilphCo_3F | `0x2331` | `0x2331` | import |
| SilphCo_4F | `0x2332` | `0x2332` | import |
| SilphCo_5F | `0x2333` | `0x2333` | import |
| SilphCo_6F | `0x2334` | `0x2334` | import |
| SilphCo_7F | `0x2335` | `0x2335` | import |
| SilphCo_8F | `0x2336` | `0x2336` | import |
| SilphCo_9F | `0x2337` | `0x2337` | import |
| SilphCo_10F | `0x2338` | `0x2338` | import |
| SilphCo_11F | `0x2339` | `0x2339` | import |
| SilphCo_Elevator | `0x233A` | `0x233A` | import |
| PokemonMansion_1F | `0x233B` | — | archive |
| PokemonMansion_2F | `0x233C` | — | archive |
| PokemonMansion_3F | `0x233D` | — | archive |
| PokemonMansion_B1F | `0x233E` | — | archive |
| CeruleanCave_1F | `0x2348` | `0x2348` | import |
| CeruleanCave_2F | `0x2349` | `0x2349` | import |
| CeruleanCave_B1F | `0x234A` | `0x234A` | import |
| RockTunnel_1F | `0x2351` | `0x2351` | import |
| RockTunnel_B1F | `0x2352` | `0x2352` | import |
| SeafoamIslands_1F | `0x2353` | `0x2353` | import |
| SeafoamIslands_B1F | `0x2354` | `0x2354` | import |
| SeafoamIslands_B2F | `0x2355` | `0x2355` | import |
| SeafoamIslands_B3F | `0x2356` | `0x2356` | import |
| SeafoamIslands_B4F | `0x2357` | `0x2357` | import |
| PokemonTower_1F | `0x2358` | — | archive |
| PokemonTower_2F | `0x2359` | — | archive |
| PokemonTower_3F | `0x235A` | — | archive |
| PokemonTower_4F | `0x235B` | — | archive |
| PokemonTower_5F | `0x235C` | — | archive |
| PokemonTower_6F | `0x235D` | — | archive |
| PokemonTower_7F | `0x235E` | — | archive |
| PowerPlant | `0x235F` | `0x235F` | import |
| PalletTown | `0x2500` | `0x2500` | retain_m3 |
| ViridianCity | `0x2501` | `0x2501` | import |
| PewterCity | `0x2502` | `0x2502` | import |
| CeruleanCity | `0x2503` | `0x2503` | import |
| LavenderTown | `0x2504` | `0x2504` | import |
| VermilionCity | `0x2505` | `0x2505` | import |
| CeladonCity | `0x2506` | `0x2506` | import |
| FuchsiaCity | `0x2507` | `0x2507` | import |
| CinnabarIsland | `0x2508` | `0x2508` | import |
| IndigoPlateau_Exterior | `0x2509` | `0x4B35` | shared |
| SaffronCity | `0x250A` | `0x250A` | import |
| SaffronCity_Connection | `0x250B` | `0x250B` | import |
| Route1 | `0x2513` | `0x2513` | import |
| Route2 | `0x2514` | `0x2514` | import |
| Route3 | `0x2515` | `0x2515` | import |
| Route4 | `0x2516` | `0x2516` | import |
| Route5 | `0x2517` | `0x2517` | import |
| Route6 | `0x2518` | `0x2518` | import |
| Route7 | `0x2519` | `0x2519` | import |
| Route8 | `0x251A` | `0x251A` | import |
| Route9 | `0x251B` | `0x251B` | import |
| Route10 | `0x251C` | `0x251C` | import |
| Route11 | `0x251D` | `0x251D` | import |
| Route12 | `0x251E` | `0x251E` | import |
| Route13 | `0x251F` | `0x251F` | import |
| Route14 | `0x2520` | `0x2520` | import |
| Route15 | `0x2521` | `0x2521` | import |
| Route16 | `0x2522` | `0x2522` | import |
| Route17 | `0x2523` | `0x2523` | import |
| Route18 | `0x2524` | `0x2524` | import |
| Route19 | `0x2525` | `0x2525` | import |
| Route20 | `0x2526` | `0x2526` | import |
| Route21_North | `0x2527` | `0x2527` | import |
| Route21_South | `0x2528` | `0x2528` | import |
| Route22 | `0x2529` | `0x2529` | import |
| Route23 | `0x252A` | `0x252A` | import |
| Route24 | `0x252B` | `0x252B` | import |
| Route25 | `0x252C` | `0x252C` | import |
| PalletTown_PlayersHouse_1F | `0x2600` | `0x2600` | retain_m3 |
| PalletTown_PlayersHouse_2F | `0x2601` | `0x2601` | retain_m3 |
| PalletTown_RivalsHouse | `0x2602` | `0x2602` | retain_m3 |
| PalletTown_ProfessorOaksLab | `0x2603` | `0x2603` | retain_m3 |
| ViridianCity_House | `0x2700` | `0x2700` | import |
| ViridianCity_Gym | `0x2701` | `0x2701` | import |
| ViridianCity_School | `0x2702` | `0x2702` | import |
| ViridianCity_Mart | `0x2703` | `0x2703` | import |
| ViridianCity_PokemonCenter_1F | `0x2704` | `0x2704` | import |
| ViridianCity_PokemonCenter_2F | `0x2705` | `0x2705` | import |
| PewterCity_Museum_1F | `0x2800` | `0x2800` | import |
| PewterCity_Museum_2F | `0x2801` | `0x2801` | import |
| PewterCity_Gym | `0x2802` | `0x2802` | import |
| PewterCity_Mart | `0x2803` | `0x2803` | import |
| PewterCity_House1 | `0x2804` | `0x2804` | import |
| PewterCity_PokemonCenter_1F | `0x2805` | `0x2805` | import |
| PewterCity_PokemonCenter_2F | `0x2806` | `0x2806` | import |
| PewterCity_House2 | `0x2807` | `0x2807` | import |
| CeruleanCity_House1 | `0x2900` | `0x2900` | import |
| CeruleanCity_House2 | `0x2901` | `0x2901` | import |
| CeruleanCity_House3 | `0x2902` | `0x2902` | import |
| CeruleanCity_PokemonCenter_1F | `0x2903` | `0x2903` | import |
| CeruleanCity_PokemonCenter_2F | `0x2904` | `0x2904` | import |
| CeruleanCity_Gym | `0x2905` | `0x2905` | import |
| CeruleanCity_BikeShop | `0x2906` | `0x2906` | import |
| CeruleanCity_Mart | `0x2907` | `0x2907` | import |
| CeruleanCity_House4 | `0x2908` | `0x2908` | import |
| CeruleanCity_House5 | `0x2909` | `0x2909` | import |
| LavenderTown_PokemonCenter_1F | `0x2A00` | `0x2A00` | import |
| LavenderTown_PokemonCenter_2F | `0x2A01` | `0x2A01` | import |
| LavenderTown_VolunteerPokemonHouse | `0x2A02` | `0x2A02` | import |
| LavenderTown_House1 | `0x2A03` | `0x2A03` | import |
| LavenderTown_House2 | `0x2A04` | `0x2A04` | import |
| LavenderTown_Mart | `0x2A05` | `0x2A05` | import |
| VermilionCity_House1 | `0x2B00` | `0x2B00` | import |
| VermilionCity_PokemonCenter_1F | `0x2B01` | `0x2B01` | import |
| VermilionCity_PokemonCenter_2F | `0x2B02` | `0x2B02` | import |
| VermilionCity_PokemonFanClub | `0x2B03` | `0x2B03` | import |
| VermilionCity_House2 | `0x2B04` | `0x2B04` | import |
| VermilionCity_Mart | `0x2B05` | `0x2B05` | import |
| VermilionCity_Gym | `0x2B06` | `0x2B06` | import |
| VermilionCity_House3 | `0x2B07` | `0x2B07` | import |
| CeladonCity_DepartmentStore_1F | `0x2C00` | `0x2C00` | import |
| CeladonCity_DepartmentStore_2F | `0x2C01` | `0x2C01` | import |
| CeladonCity_DepartmentStore_3F | `0x2C02` | `0x2C02` | import |
| CeladonCity_DepartmentStore_4F | `0x2C03` | `0x2C03` | import |
| CeladonCity_DepartmentStore_5F | `0x2C04` | `0x2C04` | import |
| CeladonCity_DepartmentStore_Roof | `0x2C05` | `0x2C05` | import |
| CeladonCity_DepartmentStore_Elevator | `0x2C06` | `0x2C06` | import |
| CeladonCity_Condominiums_1F | `0x2C07` | `0x2C07` | import |
| CeladonCity_Condominiums_2F | `0x2C08` | `0x2C08` | import |
| CeladonCity_Condominiums_3F | `0x2C09` | `0x2C09` | import |
| CeladonCity_Condominiums_Roof | `0x2C0A` | `0x2C0A` | import |
| CeladonCity_Condominiums_RoofRoom | `0x2C0B` | `0x2C0B` | import |
| CeladonCity_PokemonCenter_1F | `0x2C0C` | `0x2C0C` | import |
| CeladonCity_PokemonCenter_2F | `0x2C0D` | `0x2C0D` | import |
| CeladonCity_GameCorner | `0x2C0E` | `0x2C0E` | import |
| CeladonCity_Gym | `0x2C10` | `0x2C10` | import |
| CeladonCity_Restaurant | `0x2C11` | `0x2C11` | import |
| CeladonCity_House1 | `0x2C12` | `0x2C12` | import |
| CeladonCity_Hotel | `0x2C13` | `0x2C13` | import |
| FuchsiaCity_SafariZone_Entrance | `0x2D00` | `0x2D00` | import |
| FuchsiaCity_Mart | `0x2D01` | `0x2D01` | import |
| FuchsiaCity_SafariZone_Office | `0x2D02` | `0x2D02` | import |
| FuchsiaCity_Gym | `0x2D03` | `0x2D03` | import |
| FuchsiaCity_House1 | `0x2D04` | `0x2D04` | import |
| FuchsiaCity_PokemonCenter_1F | `0x2D05` | `0x2D05` | import |
| FuchsiaCity_PokemonCenter_2F | `0x2D06` | `0x2D06` | import |
| FuchsiaCity_WardensHouse | `0x2D07` | `0x2D07` | import |
| FuchsiaCity_House2 | `0x2D08` | `0x2D08` | import |
| FuchsiaCity_House3 | `0x2D09` | `0x2D09` | import |
| CinnabarIsland_Gym | `0x2E00` | — | archive |
| CinnabarIsland_PokemonLab_Entrance | `0x2E01` | — | archive |
| CinnabarIsland_PokemonLab_Lounge | `0x2E02` | — | archive |
| CinnabarIsland_PokemonLab_ResearchRoom | `0x2E03` | — | archive |
| CinnabarIsland_PokemonLab_ExperimentRoom | `0x2E04` | — | archive |
| CinnabarIsland_PokemonCenter_1F | `0x2E05` | `0x2E05` | import |
| CinnabarIsland_PokemonCenter_2F | `0x2E06` | `0x2E06` | import |
| CinnabarIsland_Mart | `0x2E07` | `0x2E07` | import |
| IndigoPlateau_PokemonCenter_1F | `0x2F00` | `0x4B76` | shared |
| IndigoPlateau_PokemonCenter_2F | `0x2F01` | — | archive |
| SaffronCity_CopycatsHouse_1F | `0x3000` | `0x3000` | import |
| SaffronCity_CopycatsHouse_2F | `0x3001` | `0x3001` | import |
| SaffronCity_Dojo | `0x3002` | `0x3002` | import |
| SaffronCity_Gym | `0x3003` | `0x3003` | import |
| SaffronCity_House | `0x3004` | `0x3004` | import |
| SaffronCity_Mart | `0x3005` | `0x3005` | import |
| SaffronCity_PokemonCenter_1F | `0x3006` | `0x3006` | import |
| SaffronCity_PokemonCenter_2F | `0x3007` | `0x3007` | import |
| SaffronCity_MrPsychicsHouse | `0x3008` | `0x3008` | import |
| SaffronCity_PokemonTrainerFanClub | `0x3009` | `0x3009` | import |
| Route2_ViridianForest_SouthEntrance | `0x3100` | `0x3100` | import |
| Route2_House | `0x3101` | `0x3101` | import |
| Route2_EastBuilding | `0x3102` | `0x3102` | import |
| Route2_ViridianForest_NorthEntrance | `0x3103` | `0x3103` | import |
| Route4_PokemonCenter_1F | `0x3200` | `0x3200` | import |
| Route4_PokemonCenter_2F | `0x3201` | `0x3201` | import |
| Route5_PokemonDayCare | `0x3300` | `0x3300` | import |
| Route5_SouthEntrance | `0x3301` | `0x3301` | import |
| Route6_NorthEntrance | `0x3400` | `0x3400` | import |
| Route7_EastEntrance | `0x3500` | `0x3500` | import |
| Route8_WestEntrance | `0x3600` | `0x3600` | import |
| Route10_PokemonCenter_1F | `0x3700` | `0x3700` | import |
| Route10_PokemonCenter_2F | `0x3701` | `0x3701` | import |
| Route11_EastEntrance_1F | `0x3800` | `0x3800` | import |
| Route11_EastEntrance_2F | `0x3801` | `0x3801` | import |
| Route12_NorthEntrance_1F | `0x3900` | `0x3900` | import |
| Route12_NorthEntrance_2F | `0x3901` | `0x3901` | import |
| Route12_FishingHouse | `0x3902` | `0x3902` | import |
| Route15_WestEntrance_1F | `0x3A00` | `0x3A00` | import |
| Route15_WestEntrance_2F | `0x3A01` | `0x3A01` | import |
| Route16_House | `0x3B00` | `0x3B00` | import |
| Route16_NorthEntrance_1F | `0x3B01` | `0x3B01` | import |
| Route16_NorthEntrance_2F | `0x3B02` | `0x3B02` | import |
| Route18_EastEntrance_1F | `0x3C00` | `0x3C00` | import |
| Route18_EastEntrance_2F | `0x3C01` | `0x3C01` | import |
| Route22_NorthEntrance | `0x3D00` | `0x4B75` | shared |
| Route25_SeaCottage | `0x3E00` | `0x3E00` | import |

| HGSS-only allocation | Map | Status |
| --- | --- | --- |
| `0x4F00` | SaffronCity_MagnetTrainStation_1F | new |
| `0x4F01` | SaffronCity_MagnetTrainStation_Platform | reserved |
| `0x4F02` | VermilionCity_HarborGate | active |
| `0x4F03` | LavenderTown_RadioTower_1F | new |
| `0x4F04` | Route28_Link | active |
| `0x4B7E` | Mt. Silver summit | active |

## Activated runtime bank ceilings

All 107 banks referenced by the 211 compiled mainland, retained-house, HGSS-room
and shared Indigo approach/League headers pass the hardware checks. This includes
71 newly emitted Kanto banks and 36 reused M3/Johto banks. Counts include animation
reservations; every primary/secondary bank stays at or below 512 tiles and
metatiles and at or below 6/7 palettes. The actual ROM map-header pointers determine
this list. The complete budget JSON is archived at
`$EVIDENCE_DIR/m43a-activation/qualified-receipts/all-active-kanto-banks.json`.

| Bank | Allocated tiles | Metatiles | Palettes |
| --- | ---: | ---: | ---: |
| `JohtoKanto00Primary` | 4 | 4 | 2 |
| `JohtoKanto00Secondary` | 79 | 38 | 3 |
| `JohtoKanto01Primary` | 46 | 29 | 4 |
| `JohtoKanto01Secondary` | 109 | 39 | 1 |
| `JohtoKanto02Primary` | 4 | 4 | 2 |
| `JohtoKanto02Secondary` | 231 | 56 | 3 |
| `JohtoKanto03Primary` | 4 | 4 | 2 |
| `JohtoKanto03Secondary` | 66 | 73 | 2 |
| `JohtoKanto04Primary` | 9 | 5 | 4 |
| `JohtoKanto04Secondary` | 214 | 181 | 6 |
| `JohtoKanto05Primary` | 2 | 1 | 1 |
| `JohtoKanto05Secondary` | 235 | 228 | 5 |
| `JohtoKanto06Primary` | 10 | 5 | 3 |
| `JohtoKanto06Secondary` | 142 | 131 | 3 |
| `JohtoKanto07Primary` | 2 | 1 | 1 |
| `JohtoKanto07Secondary` | 61 | 31 | 4 |
| `JohtoKanto08Primary` | 4 | 4 | 2 |
| `JohtoKanto08Secondary` | 111 | 65 | 6 |
| `JohtoKanto09Primary` | 212 | 178 | 6 |
| `JohtoKanto09Secondary` | 41 | 20 | 1 |
| `JohtoKanto10Primary` | 160 | 138 | 6 |
| `JohtoKanto10Secondary` | 115 | 135 | 4 |
| `JohtoKanto11Primary` | 33 | 13 | 4 |
| `JohtoKanto11Secondary` | 73 | 41 | 2 |
| `JohtoKanto12Primary` | 4 | 4 | 2 |
| `JohtoKanto12Secondary` | 95 | 56 | 4 |
| `JohtoKanto13Primary` | 88 | 67 | 6 |
| `JohtoKanto13Secondary` | 131 | 113 | 3 |
| `JohtoKanto14Primary` | 6 | 7 | 2 |
| `JohtoKanto14Secondary` | 117 | 92 | 4 |
| `JohtoKanto15Primary` | 4 | 4 | 2 |
| `JohtoKanto15Secondary` | 229 | 131 | 7 |
| `JohtoKanto16Primary` | 2 | 1 | 1 |
| `JohtoKanto16Secondary` | 92 | 125 | 5 |
| `JohtoKanto17Primary` | 4 | 4 | 2 |
| `JohtoKanto17Secondary` | 139 | 91 | 3 |
| `JohtoKanto18Primary` | 4 | 4 | 2 |
| `JohtoKanto18Secondary` | 71 | 55 | 4 |
| `JohtoKanto19Primary` | 2 | 1 | 1 |
| `JohtoKanto19Secondary` | 59 | 37 | 3 |
| `JohtoKanto20Primary` | 4 | 4 | 2 |
| `JohtoKanto20Secondary` | 70 | 39 | 3 |
| `JohtoKanto21Primary` | 9 | 5 | 4 |
| `JohtoKanto21Secondary` | 81 | 47 | 2 |
| `JohtoKanto22Primary` | 9 | 5 | 4 |
| `JohtoKanto22Secondary` | 472 | 363 | 7 |
| `JohtoKanto23Primary` | 2 | 1 | 1 |
| `JohtoKanto23Secondary` | 47 | 66 | 2 |
| `JohtoKanto24Primary` | 4 | 4 | 2 |
| `JohtoKanto24Secondary` | 375 | 53 | 3 |
| `JohtoKanto25Primary` | 2 | 1 | 1 |
| `JohtoKanto25Secondary` | 66 | 67 | 4 |
| `JohtoKanto26Secondary` | 186 | 139 | 6 |
| `JohtoKanto27Secondary` | 240 | 258 | 6 |
| `JohtoKanto28Secondary` | 129 | 93 | 4 |
| `JohtoKanto29Secondary` | 142 | 166 | 6 |
| `JohtoKanto30Secondary` | 18 | 46 | 2 |
| `JohtoKanto31Secondary` | 111 | 80 | 5 |
| `JohtoKanto32Secondary` | 101 | 123 | 5 |
| `JohtoKanto33Secondary` | 92 | 146 | 4 |
| `JohtoKanto34Secondary` | 213 | 230 | 6 |
| `JohtoKanto35Secondary` | 85 | 114 | 6 |
| `JohtoKanto36Secondary` | 101 | 97 | 5 |
| `JohtoKanto37Secondary` | 102 | 86 | 5 |
| `JohtoKanto38Secondary` | 104 | 140 | 4 |
| `JohtoKanto39Secondary` | 199 | 228 | 6 |
| `JohtoKanto40Secondary` | 179 | 173 | 5 |
| `JohtoKanto41Secondary` | 200 | 201 | 6 |
| `JohtoKanto42Secondary` | 91 | 122 | 6 |
| `JohtoKanto43Secondary` | 44 | 72 | 3 |
| `JohtoKantoGeneralPrimary` | 512 | 376 | 6 |
| `JohtoM3KantoHomePrimary` | 9 | 3 | 1 |
| `JohtoM3KantoHomeSecondary` | 59 | 16 | 3 |
| `JohtoM4CenterPrimary` | 5 | 2 | 1 |
| `JohtoM4CenterSecondary` | 75 | 34 | 6 |
| `JohtoM4GatePrimary` | 1 | 1 | 1 |
| `JohtoM4GateSecondary` | 27 | 16 | 5 |
| `JohtoM4HomePrimary` | 11 | 3 | 1 |
| `JohtoM4HomeSecondary` | 68 | 29 | 4 |
| `JohtoM4IndigoCeremonialPrimary` | 512 | 399 | 6 |
| `JohtoM4IndigoCeremonialSecondary` | 58 | 27 | 4 |
| `JohtoM4NativeIndigoPlateau_BrunoRoomPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeIndigoPlateau_BrunoRoomSecondary` | 53 | 31 | 7 |
| `JohtoM4NativeIndigoPlateau_HallOfFamePrimary` | 512 | 1 | 1 |
| `JohtoM4NativeIndigoPlateau_HallOfFameSecondary` | 56 | 38 | 4 |
| `JohtoM4NativeIndigoPlateau_KarenRoomPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeIndigoPlateau_KarenRoomSecondary` | 44 | 28 | 6 |
| `JohtoM4NativeIndigoPlateau_KogaRoomPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeIndigoPlateau_KogaRoomSecondary` | 43 | 29 | 7 |
| `JohtoM4NativeIndigoPlateau_LanceRoomPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeIndigoPlateau_LanceRoomSecondary` | 71 | 55 | 7 |
| `JohtoM4NativeIndigoPlateau_WillRoomPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeIndigoPlateau_WillRoomSecondary` | 42 | 28 | 7 |
| `JohtoM4NativeRadioTower_1FPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeRadioTower_1FSecondary` | 14 | 8 | 4 |
| `JohtoM4NativeVictoryRoad_1FPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeVictoryRoad_1FSecondary` | 29 | 10 | 2 |
| `JohtoM4NativeVictoryRoad_2FPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeVictoryRoad_2FSecondary` | 29 | 13 | 2 |
| `JohtoM4NativeVictoryRoad_3FPrimary` | 512 | 1 | 1 |
| `JohtoM4NativeVictoryRoad_3FSecondary` | 29 | 13 | 2 |
| `JohtoM4NativeVictoryRoad_GatehousePrimary` | 512 | 1 | 1 |
| `JohtoM4NativeVictoryRoad_GatehouseSecondary` | 7 | 7 | 2 |
| `JohtoM4ParkLakeRuralPrimary` | 512 | 399 | 6 |
| `JohtoM4ParkLakeRuralSecondary` | 185 | 104 | 4 |
| `JohtoM4TraditionalTownsPrimary` | 512 | 399 | 6 |
| `JohtoM4TraditionalTownsSecondary` | 504 | 150 | 4 |

The three rebuilt lobbies reuse the linked Building primary bank. The
converter checks all 450 placements against the source metatile roles,
elevation and collision. The maximum tile indices below are relative to
their respective banks.

| Lobby | Secondary bank | Primary and secondary tile references | Highest primary and secondary tile indices | Secondary metatiles | Palette indices |
| --- | --- | --- | --- | ---: | --- |
| Saffron station `0x4F00` | Contest | 3 and 52 | 10 and 418 | 38 | 0, 1, 6, 8–11 |
| Vermilion Harbor Gate `0x4F02` | Lab | 1 and 43 | 0 and 465 | 17 | 0, 6–10 |
| Lavender Radio `0x4F03` | Lab | 1 and 61 | 0 and 473 | 25 | 0, 6–10 |

## Static bank budgets at the packing prerequisite

A primary assembly with any palette index ≥ 6 moves intact to the secondary
bank. Secondary assemblies reuse compatible primary palette/pixel dependencies.
This handles all seven overflowing source families without quantization or dropped
references. Host tests compare every source quadrant's colored pixels, flips,
transparency and layer order against the packed output for all 47 audit pairs.
The approved subset uses 44 pairs and 55,192 quadrant references.

The table includes 60 reserved General animation slots. Allocated tile counts
include holes below the highest assigned slot; occupied counts include static
pixels and reservations. Hardware limits are 512 tiles and 512 metatiles per bank,
6 primary palettes and 7 secondary palettes. These are **static art-only** probes:
behaviors are explicitly neutralized and no callback is installed. The Emerald
General callback cannot be assumed compatible with FireRed's animation uploads.
Connected-map seam prefixes, secondary callbacks and live cycles still need proof.
FireRed's actual General callback writes 48 water/current/land-edge tiles at
`416–463`, 18 sand-edge tiles at `464–481`, and four flower tiles at `508–511`
(70 slots). These differ from Emerald's 60 reserved slots. Attaching either
callback to an independently packed bank without explicit source/destination
bindings would overwrite static art. Live animation is therefore an open runtime
gate, not a consequence of the static budget passing.

| Source primary / secondary | Primary allocated / occupied / palettes / metatiles | Secondary allocated / occupied / palettes / metatiles |
| --- | --- | --- |
| Building/BikeShop | 4 / 4 / 2 / 4 | 79 / 79 / 3 / 38 |
| Building/BurgledHouse | 46 / 46 / 4 / 29 | 109 / 109 / 1 / 39 |
| Building/CeladonGym | 4 / 4 / 2 / 4 | 82 / 82 / 3 / 56 |
| Building/CeruleanGym | 4 / 4 / 2 / 4 | 66 / 66 / 2 / 73 |
| Building/Condominiums | 9 / 9 / 4 / 5 | 214 / 214 / 6 / 177 |
| Building/DepartmentStore | 2 / 2 / 1 / 1 | 235 / 235 / 5 / 224 |
| Building/FanClubDaycare | 10 / 10 / 3 / 5 | 142 / 142 / 3 / 127 |
| Building/FuchsiaGym | 2 / 2 / 1 / 1 | 61 / 61 / 4 / 31 |
| Building/GameCorner | 4 / 4 / 2 / 4 | 111 / 111 / 6 / 64 |
| Building/GenericBuilding1 | 212 / 212 / 6 / 176 | 41 / 41 / 1 / 20 |
| Building/GenericBuilding2 | 160 / 160 / 6 / 138 | 115 / 115 / 4 / 135 |
| Building/Lab | 33 / 33 / 4 / 13 | 73 / 73 / 2 / 41 |
| Building/Mart | 4 / 4 / 2 / 4 | 95 / 95 / 4 / 54 |
| Building/Museum | 88 / 88 / 6 / 67 | 131 / 131 / 3 / 109 |
| Building/PewterGym | 6 / 6 / 2 / 7 | 117 / 117 / 4 / 92 |
| Building/PokemonCenter | 4 / 4 / 2 / 4 | 229 / 229 / 7 / 130 |
| Building/PowerPlant | 2 / 2 / 1 / 1 | 92 / 92 / 5 / 125 |
| Building/RestaurantHotel | 4 / 4 / 2 / 4 | 139 / 139 / 3 / 91 |
| Building/SafariZoneBuilding | 4 / 4 / 2 / 4 | 71 / 71 / 4 / 55 |
| Building/SaffronGym | 2 / 2 / 1 / 1 | 59 / 59 / 3 / 37 |
| Building/School | 4 / 4 / 2 / 4 | 70 / 70 / 3 / 39 |
| Building/SeaCottage | 9 / 9 / 4 / 5 | 81 / 81 / 2 / 47 |
| Building/SilphCo | 9 / 9 / 4 / 5 | 402 / 402 / 7 / 359 |
| Building/UndergroundPath | 2 / 2 / 1 / 1 | 47 / 47 / 2 / 62 |
| Building/VermilionGym | 4 / 4 / 2 / 4 | 91 / 91 / 3 / 53 |
| Building/ViridianGym | 2 / 2 / 1 / 1 | 66 / 66 / 4 / 67 |
| General/Cave | 512 / 61 / 1 / 1 | 182 / 182 / 6 / 99 |
| General/CeladonCity | 512 / 323 / 6 / 189 | 220 / 220 / 6 / 247 |
| General/CeruleanCave | 512 / 67 / 2 / 2 | 130 / 130 / 5 / 62 |
| General/CeruleanCity | 512 / 393 / 6 / 260 | 166 / 166 / 6 / 141 |
| General/CinnabarIsland | 512 / 231 / 6 / 116 | 140 / 140 / 3 / 88 |
| General/DiglettsCave | 512 / 61 / 1 / 1 | 100 / 100 / 4 / 40 |
| General/FuchsiaCity | 512 / 343 / 6 / 186 | 110 / 110 / 5 / 106 |
| General/IndigoPlateau | 512 / 209 / 5 / 65 | 100 / 100 / 4 / 105 |
| General/LavenderTown | 512 / 358 / 6 / 225 | 240 / 240 / 6 / 221 |
| General/PalletTown | 512 / 146 / 5 / 64 | 116 / 116 / 7 / 97 |
| General/PewterCity | 512 / 298 / 5 / 171 | 91 / 91 / 4 / 58 |
| General/RockTunnel | 512 / 61 / 1 / 1 | 96 / 96 / 5 / 46 |
| General/SSAnne | 512 / 61 / 1 / 1 | 94 / 94 / 4 / 95 |
| General/SaffronCity | 512 / 263 / 5 / 129 | 243 / 243 / 5 / 189 |
| General/SeafoamIslands | 512 / 65 / 1 / 1 | 185 / 185 / 6 / 115 |
| General/VermilionCity | 512 / 369 / 6 / 215 | 136 / 136 / 5 / 169 |
| General/ViridianCity | 512 / 389 / 5 / 222 | 83 / 83 / 5 / 83 |
| General/ViridianForest | 512 / 139 / 5 / 58 | 35 / 35 / 2 / 33 |

## School `0x2C0` investigation

The School PNG has 64 tiles (its built compressed product trims to 50). Combined
tile `0x2C0` is secondary index 64 and is not loaded. FireRed's
`DecompressAndCopyTileDataToVram2` and heap variant copy the minimum of decompressed
size and bank capacity, leaving that slot's old VRAM contents intact.

Its only four references are lower quadrants 2/3 of School metatiles 27/28. The
corresponding upper Building tiles `0x099`, `0x09A`, `0x08B`, `0x08C` are completely
opaque. The adapter explicitly aliases the hidden backing to existing nonblank
School tile `0x2B0` (all pixels use color index 6). Visible pixels do not change,
and the port no longer depends on stale VRAM. Assertions fail if the occurrence
count, quadrants, cover opacity, sheet length, or backing pixels change. Other
unresolved references still fail; there is no fallback to blank art.

## Final collision contract

[kanto_geometry.py](../tools/ds_to_gba/kanto_geometry.py) joins declared native
footprints to the final packed movement and elevation. Wall, roof, pedestal,
glass, prop, and ship-hull cells must be solid; doors, gangways, overhangs and
walk-behind cells must be passable at their declared elevation. Provenance is
required per cell. Host negative fixtures deliberately open each solid role and
block each passable role. The Kanto preflight also rejects procedural `rect`/`oval`
primitives. The activated runtime converter registers its native ship and volcanic
assemblies and every retained portal, then runs the join on final packed blocks.

## Historical behavior and animation compiler prerequisite (before activation)

The following records the `f94ddfa` prerequisite. The activated runtime and
closed gaps are documented above; its former blockers do not describe this release.

The M4 preflight now also runs a strict translation probe against the staged
Emerald behavior enum. [frlg_runtime.py](../tools/ds_to_gba/frlg_runtime.py) maps
renamed behaviors explicitly; unknown values and engine semantic differences
raise errors. Ledges, arrow warps, stair warps, spin tiles, counters, signs and
Silph teleport pads retain their behavior rather than becoming `MB_NORMAL`.
This probe does **not** install mainland map headers.

FireRed stores encounter type separately in bits 24–26 of each 32-bit metatile
attribute. The same behavior can have different encounter eligibility, including
normal cave floor, ledges, stairs, arrows and signs. The opt-in source reader
retains that type independently of behavior. The candidate Emerald attribute
format uses bit 11 (`0x0800`) as a marker and bits 8–9 (`0x0300`) for encounter
none/land/water. Deduplication includes this metadata. Legacy readers leave the
field unset and encode exactly their old attribute bytes. **No engine consumer
of these tagged bits is installed yet**, so these banks cannot be activated.
The adapter also retains the complete original attributes for terrain auditing.
The probe records another engine prerequisite: FireRed reflects objects on
`MB_CYCLING_ROAD_WATER` (Route 17); Emerald's reflection predicate omits it.
Matching behavior IDs alone does not qualify field-engine semantics.

FireRed General uploads 70 tiles, not Emerald's 60. The candidate banks reserve
the union of both destination sets: **84 primary slots**. FireRed frame bytes,
frame order, phase and cadence are emitted for a dedicated Emerald-native
callback; attaching `InitTilesetAnim_General` to these banks would be incorrect.
Secondary source callbacks cover Celadon fountain, Silph fountain, Vermilion Gym
doors and Celadon Gym flowers. Their fixed destinations are reserved separately.
The emitted C is executed for two complete cycles in a host VRAM harness, with
all destination bytes and unchanged static control bytes checked each frame.
This is compiler evidence, **not a live release-ROM animation verification**.

| Candidate probe budget, 42 packable pairs | Primary | Secondary |
| --- | --- | --- |
| Highest allocated tile slot + 1 | 512 | 472 |
| Peak occupied slots including reservations | 409 | 404 |
| Peak metatiles | 260 | 363 |
| Peak palettes | 6 | 7 |
| Peak reserved animation slots | 84 | 8 |

Two pairs fail closed and remain unqualified:

| Pair | Semantic difference requiring an engine adapter |
| --- | --- |
| General/Cave | `MB_SAND_CAVE`: cave sand must retain land encounters and avoid outdoor sand effects |
| General/DiglettsCave | Same cave-sand requirement |

These are source-pair unions, not a claim that 42/44 of the runtime maps are
playable. Connected-map prefixes, final geometry, reciprocal transitions,
services, Fly/heal/encounters, changed-map viewport handling, Pallet migration and
all requested release captures remain outstanding.
