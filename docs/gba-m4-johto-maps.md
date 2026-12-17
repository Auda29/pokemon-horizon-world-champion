# M4.2c-2 — Johto exterior biomes and interior themes

The `m4` profile appends the full Johto/Indigo map foundation after the frozen M2b and M3 conversions. `HORIZON_M4_JOHTO_MAPS=1` is passed alongside `HORIZON_M4_HOENN=1`. The M2a, M2b and M3 profiles retain their existing converter output, scripts and runtime boundaries.

## Registry and donor discipline

The 149-map registry contains the 28 pilot maps and 121 additions. Group `0x4B` contains indices `0x00..0x7C` (125 maps); group `0x4E` contains indices `0x00..0x17` (24 maps). `0x4B7E` remains reserved for Mt. Silver. New region-map sections append after all existing Sinnoh sections; the section field remains `u16`. Kanto, Sinnoh, Pallet, and all existing stable IDs retain their bindings.

All donor data is read from immutable `git archive` exports of HeartGold commit `708163e10169173d2bbab252538231721d983155`. Generated maps, tiles, palettes, encounters and ROMs remain in private staging/artifact directories. No DS image is resized or used as a placeholder: stock Emerald art and original indexed artwork both resolve to native 8×8 tiles and 16×16 metatiles.

## Canonical actor contract (M4.2c-1)

`tools/ds_to_gba/johto_actor_manifest.json` pins event-bank/object identities, local coordinates, donor facing and movement, native sprites, story gates, hide conditions and explicit adaptations. The build resolves the pinned donor records again and rejects drift, out-of-bounds coordinates, actor overlaps, warp collisions, solid standing tiles, or absence of a reachable adjacent interaction square. Interaction paths avoid other actors and intermediate warp cells. The generated `m4-johto-actor-manifest.json` records the paths for controller verification; actors never search for substitute coordinates.

Sudowoodo occupies the unchanged Route 36 bottleneck `(63,22)`, with Rock Smash at `(74,22)`. Dry-floor four-neighbor searches prove Violet cannot reach the Park or Route 37 while the tree stands, Route 35 still reaches the Park, and removing the tree restores both eastward approaches. Only victory/capture removes it. Entry and Continue migrate the old completion receipt and saved tree template. The Flower Shop at stable ID `0x4E17` uses its reciprocal donor Goldenrod door and grants SquirtBottle after the Plain Badge, independently of Whitney's TM. Chuck's exterior counterpart gives Fly at `(13,40)` after the Storm Badge.

The five disconnected Gym approaches use explicit ordered bridge/platform crossings, a raised walkway path, Chuck's cleared waterfall approach, and Pryce's continuous lane. Their coordinates remain donor exact; surrounding terrain is retained. Elite Four south entries are `(6,22)` and Lance's is `(6,28)`. Leaders stand at their donor coordinates rather than on the old compact-room entrance.

Petrel is on HQ B3F, Ariana and Lance on B2F. Six separately persistent Electrode generator encounters require victory/capture; all six stop the signal. The Observation Deck at `0x4E16` hosts Archer and retains all seven-badge/campaign checks. Lighthouse Jasmine and Amphy, the lake's shiny Gyarados and shore Lance, and all three Burned Tower beasts are separate native objects. Amphy and Gyarados use species overworld graphics, the beasts and generators their Pokémon species overworld sprites. Waterfall is a one-time Ice Path 1F item ball. All three badge-inspection guards are visible; the north door still performs the badge check.

The Violet-side donor doors remain at `(95,22)` and `(95,23)`. Their shared GBA gatehouse facade is stamped once, preserving the donor dry approach `(94,22)` instead of covering it with a second facade. No terrain is carved at the Sudowoodo bottleneck.

Documented adaptations: the Observation Deck's donor elevator landings connect directly without a cabin; the Route 42 hiker remains at his donor spawn `(20,11)` while the coincident cave door moves to `(19,11)` at the same warp index. Native stationary dialogue compresses donor approach cutscenes. Olivine's ferryman remains Horizon's interregional service, and Blackthorn's tutor remains the repeatable ¥4,000 Swagger service. The second donor tutor identity is a reference to that one adapted service.

## M4.2c-2 scenery

The exterior pass reads each selected land cell's material inventory and fixed-point prop records, using the cropped map origin when it projects prop anchors. The renderer classifies asphalt, curbs, stone, shore, quay, terraces and garden tiles against the existing terrain. Material names are land-cell evidence. Individual road edges, plots and native 2D footprints are authored for Horizon's field camera. Goldenrod uses a continuous paved network with no meadow or village tree tiles downtown. The existing street and harbor doors retain their destinations, including the League reception entrance at `(16,8)`.

Connected maps share their primary and secondary bank IDs because Emerald draws neighboring field tiles before a map transition. The city, coast and rock surfaces use distinct recipes within those shared banks. The harbor has a separate bank for its apron, quay, rails and docked ship. Four Route 41 whirlpools and three Route 45 waterfall groups map to the corresponding prop records. National Park retains the streetside fence openings and encounter grass around the new fountain basin.

Enclosed themes use independent secondary banks and a common black backdrop. Wall faces derive from adjacency to active floor and are drawn separately from the unused solid interior fill. The renderer then styles exit landings, exposed edges, rails and room fixtures against the same collision footprint. The eight Gyms use sky, timber, floral, lantern, waterfall, steel, ice and lava treatments. Rocket HQ has generator bays and a separate office scene, the Radio Tower has reception, studio, director and deck treatments, and the lighthouse has windowed landings and a lit lantern room. The Dragon's Den cave bank ends at the timber shrine. The League uses six independent room treatments and a recording facility in the Hall of Fame.

The scenery pass preserves the M4.2c-1 movement model. The Gym routes use fixed crossings, and the whirlpool, waterfall, ice and lava scenery uses the existing field behavior and collision of each tile. Geometry and actor reachability remain part of the build contract.

## M4.2a baseline geometry and services

The compiled graph has 414 reciprocal warp anchors and 64 directed exterior connections. Exterior connections join aligned walkable cells; all warps have an unobstructed approach. The converter records 211 minimal puzzle-path repairs, retaining surrounding donor collision while replacing movement puzzles that require DS-only scripts or objects. League rooms use compact GBA chambers with walled doorways, statues and carpet runners. Double doors, drops and League return exits receive explicit reciprocal anchors for backtracking.

Building footprints and one tile of clearance are reserved before complete 2×2 trees are placed. Shrubs fill the smaller solid gaps. Unfinished buildings have solid door cells and frontier signs. Unconverted cave mouths are solid landscape. Kanto exits and the Magnet Train remain closed. New Bark's east water boundary connects to Route 27; Violet's Route 32 and Route 36 exits open only in M4. Pallet and Sandgem frontiers remain unchanged.

Route 36's Sudowoodo disappears after a win or capture. The Route 37 transition reads the same Johto completion receipt that Route 36 uses to synchronize the tree's hide flag on entry and Continue. Lake of Rage likewise requires a win or capture to unlock Rocket HQ.

All 11 Centers use the production nurse script and initialize the Union Room name buffer through `MAP_SCRIPT_ON_RESUME` on entry. They register their own respawn and the per-region recovery slot through the existing M3 hooks. Their service rooms use a continuous north wall, healing machine, solid Storage PC, seating and a centered Poké Ball floor emblem. Marts use native shop shelves and department-store counter metatiles with `MB_COUNTER` on the customer-facing row. The exit mats meet the south wall.

The Johto Fly map has 13 destinations. It covers New Bark, Cherrygrove, Violet, Azalea, Goldenrod, Ecruteak, Olivine, Cianwood, Mahogany, Lake of Rage, Blackthorn, Indigo Plateau and the Route 32 Center. Each exterior visit or Center entry records its destination flag. Visited points land on clear exterior tiles, and the M4.1 filter still requires the current region to match the landing region.

Olivine Harbor's continuous wooden apron and pier support both harbor offices and their door approaches. The second Johto sailing service remains scheduled for M4.2b. Burned Tower uses charred structures around its remaining plank floors and dark void beyond the walls. Ice Path uses native frozen rock borders. Lake of Rage uses native cardinal and diagonal bank pieces around its main basin.

The expansion projects 152 morning/day/evening/night encounter tables (2,800 slots) from SoulSilver, in addition to the pilot tables. Species are limited to donor National Dex 1–493. Fishing projects DS 5/5/5 slots into GBA 2/3/5; Rock Smash expands two DS slots to five GBA slots while preserving the 60/40 distribution. Evening uses day encounters. Nested version-specific level bounds are resolved before validation.

Story quests, Gym rewards, Radio Tower scenes, harbor sailing and Indigo battles are the next M4.2b layer. This foundation does not claim a continuous eight-badge playthrough.

## Budgets and verification

National Park retains its 80×80 footprint. Every map fits Emerald's 10,240-metatile padded buffer; no EWRAM buffer expansion is needed. Primary/secondary banks remain within 512 tiles, 512 metatiles and 6/7 palettes. HZSV remains v3 at 1,024 bytes and SaveBlock1 retains 1,728 bytes of headroom.

Build measurements, test results, legacy hashes and capture coverage are recorded in [the Johto evidence report](gba-m4-johto-evidence.md). The source manifest and controller paths cover all 53 donor references, including the single adapted tutor reference. All generated artifacts remain outside version control.

## Map IDs

Ordering is save-facing and append-only. Donor names below omit the `MAP_` prefix.

| ID | Horizon map | HGSS source |
| --- | --- | --- |
| `0x4B00` | `NewBarkTown_PlayersHouse_2F` | `NEW_BARK_PLAYER_HOUSE_2F` |
| `0x4B01` | `NewBarkTown` | `NEW_BARK` |
| `0x4B02` | `Route29` | `ROUTE_29` |
| `0x4B03` | `CherrygroveCity` | `CHERRYGROVE` |
| `0x4B04` | `Route30` | `ROUTE_30` |
| `0x4B05` | `Route31` | `ROUTE_31` |
| `0x4B06` | `VioletCity` | `VIOLET` |
| `0x4B07` | `NewBarkTown_PlayersHouse_1F` | `NEW_BARK_PLAYER_HOUSE_1F` |
| `0x4B08` | `NewBarkTown_ElmsLab` | `NEW_BARK_ELMS_LAB_1F` |
| `0x4B09` | `NewBarkTown_ElmsHouse` | `NEW_BARK_ELMS_LAB_2F` |
| `0x4B0A` | `NewBarkTown_NeighborsHouse` | `NEW_BARK_SOUTHWEST_HOUSE` |
| `0x4B0B` | `CherrygroveCity_PokemonCenter_1F` | `CHERRYGROVE_POKECENTER_1F` |
| `0x4B0C` | `CherrygroveCity_PokemonCenter_2F` | `CHERRYGROVE_POKECENTER_B1F` |
| `0x4B0D` | `CherrygroveCity_Mart` | `CHERRYGROVE_POKEMART` |
| `0x4B0E` | `CherrygroveCity_House1` | `CHERRYGROVE_SOUTHWEST_HOUSE` |
| `0x4B0F` | `CherrygroveCity_House2` | `CHERRYGROVE_SOUTHEAST_HOUSE` |
| `0x4B10` | `Route30_MrPokemonsHouse` | `ROUTE_30_MR_POKEMON_HOUSE` |
| `0x4B11` | `Route30_BerryHouse` | `ROUTE_30_APRICORN_HOUSE` |
| `0x4B12` | `Route31_Gatehouse` | `ROUTE_31_VIOLET_GATEHOUSE` |
| `0x4B13` | `VioletCity_PokemonCenter_1F` | `VIOLET_POKECENTER_1F` |
| `0x4B14` | `VioletCity_PokemonCenter_2F` | `VIOLET_POKECENTER_B1F` |
| `0x4B15` | `VioletCity_Mart` | `VIOLET_POKEMART` |
| `0x4B16` | `VioletCity_School` | `VIOLET_POKEMON_SCHOOL` |
| `0x4B17` | `VioletCity_House1` | `VIOLET_BELLSPROUT_ONYX_TRADE_HOUSE` |
| `0x4B18` | `VioletCity_Gym` | `VIOLET_GYM` |
| `0x4B19` | `SproutTower_1F` | `SPROUT_TOWER_1F` |
| `0x4B1A` | `SproutTower_2F` | `SPROUT_TOWER_2F` |
| `0x4B1B` | `SproutTower_3F` | `SPROUT_TOWER_3F` |
| `0x4B1C` | `Route32` | `ROUTE_32` |
| `0x4B1D` | `Route33` | `ROUTE_33` |
| `0x4B1E` | `Route34` | `ROUTE_34` |
| `0x4B1F` | `Route35` | `ROUTE_35` |
| `0x4B20` | `Route36` | `ROUTE_36` |
| `0x4B21` | `Route37` | `ROUTE_37` |
| `0x4B22` | `Route38` | `ROUTE_38` |
| `0x4B23` | `Route39` | `ROUTE_39` |
| `0x4B24` | `Route40` | `ROUTE_40` |
| `0x4B25` | `Route41` | `ROUTE_41` |
| `0x4B26` | `Route42` | `ROUTE_42` |
| `0x4B27` | `Route43` | `ROUTE_43` |
| `0x4B28` | `Route44` | `ROUTE_44` |
| `0x4B29` | `Route45` | `ROUTE_45` |
| `0x4B2A` | `Route46` | `ROUTE_46` |
| `0x4B2B` | `Route27` | `ROUTE_27` |
| `0x4B2C` | `Route26` | `ROUTE_26` |
| `0x4B2D` | `AzaleaTown` | `AZALEA` |
| `0x4B2E` | `GoldenrodCity` | `GOLDENROD` |
| `0x4B2F` | `EcruteakCity` | `ECRUTEAK` |
| `0x4B30` | `OlivineCity` | `OLIVINE` |
| `0x4B31` | `CianwoodCity` | `CIANWOOD` |
| `0x4B32` | `MahoganyTown` | `MAHOGANY` |
| `0x4B33` | `BlackthornCity` | `BLACKTHORN` |
| `0x4B34` | `LakeOfRage` | `LAKE_OF_RAGE` |
| `0x4B35` | `IndigoPlateau` | `INDIGO_PLATEAU` |
| `0x4B36` | `AzaleaTown_PokemonCenter_1F` | `AZALEA_POKECENTER_1F` |
| `0x4B37` | `AzaleaTown_PokemonCenter_2F` | `AZALEA_POKECENTER_B1F` |
| `0x4B38` | `AzaleaTown_Mart` | `AZALEA_POKEMART` |
| `0x4B39` | `AzaleaTown_Gym` | `AZALEA_GYM_ENTRANCE` |
| `0x4B3A` | `GoldenrodCity_PokemonCenter_1F` | `GOLDENROD_POKECENTER_1F` |
| `0x4B3B` | `GoldenrodCity_PokemonCenter_2F` | `GOLDENROD_POKECENTER_B1F` |
| `0x4B3C` | `GoldenrodCity_Gym` | `GOLDENROD_GYM` |
| `0x4B3D` | `EcruteakCity_PokemonCenter_1F` | `ECRUTEAK_POKECENTER_1F` |
| `0x4B3E` | `EcruteakCity_PokemonCenter_2F` | `ECRUTEAK_POKECENTER_B1F` |
| `0x4B3F` | `EcruteakCity_Mart` | `ECRUTEAK_POKEMART` |
| `0x4B40` | `EcruteakCity_Gym` | `ECRUTEAK_GYM` |
| `0x4B41` | `OlivineCity_PokemonCenter_1F` | `OLIVINE_POKECENTER_1F` |
| `0x4B42` | `OlivineCity_PokemonCenter_2F` | `OLIVINE_POKECENTER_B1F` |
| `0x4B43` | `OlivineCity_Mart` | `OLIVINE_POKEMART` |
| `0x4B44` | `OlivineCity_Gym` | `OLIVINE_GYM` |
| `0x4B45` | `CianwoodCity_PokemonCenter_1F` | `CIANWOOD_POKECENTER_1F` |
| `0x4B46` | `CianwoodCity_PokemonCenter_2F` | `CIANWOOD_POKECENTER_B1F` |
| `0x4B47` | `CianwoodCity_Gym` | `CIANWOOD_GYM` |
| `0x4B48` | `MahoganyTown_PokemonCenter_1F` | `MAHOGANY_POKECENTER_1F` |
| `0x4B49` | `MahoganyTown_PokemonCenter_2F` | `MAHOGANY_POKECENTER_B1F` |
| `0x4B4A` | `MahoganyTown_Gym` | `MAHOGANY_GYM_ROOM_1` |
| `0x4B4B` | `BlackthornCity_PokemonCenter_1F` | `BLACKTHORN_POKECENTER_1F` |
| `0x4B4C` | `BlackthornCity_PokemonCenter_2F` | `BLACKTHORN_POKECENTER_B1F` |
| `0x4B4D` | `BlackthornCity_Mart` | `BLACKTHORN_POKEMART` |
| `0x4B4E` | `BlackthornCity_Gym` | `BLACKTHORN_GYM` |
| `0x4B4F` | `UnionCave_1F` | `UNION_CAVE_1F` |
| `0x4B50` | `SlowpokeWell_Entrance` | `SLOWPOKE_WELL_ENTRANCE` |
| `0x4B51` | `SlowpokeWell_B1F` | `SLOWPOKE_WELL_B1F` |
| `0x4B52` | `AzaleaTown_KurtsHouse` | `AZALEA_KURT_HOUSE` |
| `0x4B53` | `AzaleaTown_GymArena` | `AZALEA_GYM` |
| `0x4B54` | `IlexForest` | `ILEX_FOREST` |
| `0x4B55` | `IlexForest_South_Gatehouse` | `AZALEA_ILEX_FOREST_GATEHOUSE` |
| `0x4B56` | `IlexForest_North_Gatehouse` | `ROUTE_34_ILEX_FOREST_GATEHOUSE` |
| `0x4B57` | `Route34_DayCare` | `ROUTE_34_DAYCARE` |
| `0x4B58` | `GoldenrodCity_Mart` | `GOLDENROD_DEPARTMENT_STORE_1F` |
| `0x4B59` | `GoldenrodCity_MagnetTrainStation` | `GOLDENROD_MAGNET_TRAIN_STATION_1F` |
| `0x4B5A` | `Route35_Gatehouse` | `ROUTE_35_GOLDENROD_GATEHOUSE` |
| `0x4B5B` | `NationalPark` | `NATIONAL_PARK` |
| `0x4B5C` | `NationalPark_South_Gatehouse` | `ROUTE_35_NATIONAL_PARK_POKEATHALON_GATEHOUSE` |
| `0x4B5D` | `NationalPark_East_Gatehouse` | `ROUTE_36_NATIONAL_PARK_GATEHOUSE` |
| `0x4B5E` | `VioletCity_West_Gatehouse` | `VIOLET_ROUTE_36_GATEHOUSE` |
| `0x4B5F` | `Route29_North_Gatehouse` | `ROUTE_29_ROUTE_46_GATEHOUSE` |
| `0x4B60` | `Route38_Gatehouse` | `ROUTE_38_ECRUTEAK_GATEHOUSE` |
| `0x4B61` | `Route42_Gatehouse` | `ROUTE_42_ECRUTEAK_GATEHOUSE` |
| `0x4B62` | `BurnedTower_1F` | `BURNED_TOWER_1F` |
| `0x4B63` | `BurnedTower_B1F` | `BURNED_TOWER_B1F` |
| `0x4B64` | `EcruteakCity_DanceTheater` | `ECRUTEAK_DANCE_THEATER` |
| `0x4B65` | `OlivineLighthouse_Exterior` | `OLIVINE_LIGHTHOUSE_EXTERIOR` |
| `0x4B66` | `OlivineLighthouse_6F` | `OLIVINE_LIGHTHOUSE_LIGHT_ROOM` |
| `0x4B67` | `OlivineHarbor_Gatehouse` | `SS_AQUA_OLIVINE_PORT_INTERIOR` |
| `0x4B68` | `OlivineHarbor` | `SS_AQUA_OLIVINE_PORT_EXTERIOR` |
| `0x4B69` | `CianwoodCity_Mart` | `CIANWOOD_PHARMACY` |
| `0x4B6A` | `MtMortar_1F` | `MOUNT_MORTAR_1F_ENTRANCE` |
| `0x4B6B` | `MahoganyTown_Mart` | `MAHOGANY_SOUVENIR_SHOP` |
| `0x4B6C` | `MahoganyTown_GymRoom2` | `MAHOGANY_GYM_ROOM_2` |
| `0x4B6D` | `MahoganyTown_GymLeaderRoom` | `MAHOGANY_GYM_LEADER_ROOM` |
| `0x4B6E` | `Route43_South_Gatehouse` | `ROUTE_43_MAHOGANY_GATEHOUSE` |
| `0x4B6F` | `Route43_North_Gatehouse` | `ROUTE_43_GATEHOUSE` |
| `0x4B70` | `DragonsDen_Entrance` | `DRAGONS_DEN_ENTRANCE` |
| `0x4B71` | `DragonsDen_1F` | `DRAGONS_DEN` |
| `0x4B72` | `DragonsDen_Shrine` | `DRAGONS_DEN_SHRINE` |
| `0x4B73` | `BlackthornCity_MoveReminderHouse` | `BLACKTHORN_MOVE_TUTOR_HOUSE` |
| `0x4B74` | `TohjoFalls` | `TOHJO_FALLS` |
| `0x4B75` | `VictoryRoad_Gatehouse` | `ROUTE_22_POKEMON_LEAGUE_RECEPTION_GATE` |
| `0x4B76` | `IndigoPlateau_PokemonCenter_1F` | `POKEMON_LEAGUE_ENTRANCE` |
| `0x4B77` | `RadioTower_1F` | `GOLDENROD_RADIO_TOWER_1F` |
| `0x4B78` | `RadioTower_2F` | `GOLDENROD_RADIO_TOWER_2F` |
| `0x4B79` | `RadioTower_3F` | `GOLDENROD_RADIO_TOWER_3F` |
| `0x4B7A` | `RadioTower_4F` | `GOLDENROD_RADIO_TOWER_4F` |
| `0x4B7B` | `RadioTower_5F` | `GOLDENROD_RADIO_TOWER_5F` |
| `0x4B7C` | `OlivineLighthouse_1F` | `OLIVINE_LIGHTHOUSE_1F` |
| `0x4E00` | `OlivineLighthouse_2F` | `OLIVINE_LIGHTHOUSE_2F` |
| `0x4E01` | `OlivineLighthouse_3F` | `OLIVINE_LIGHTHOUSE_3F` |
| `0x4E02` | `OlivineLighthouse_4F` | `OLIVINE_LIGHTHOUSE_4F` |
| `0x4E03` | `OlivineLighthouse_5F` | `OLIVINE_LIGHTHOUSE_5F` |
| `0x4E04` | `RocketHQ_B1F` | `TEAM_ROCKET_HEADQUARTERS_B1F` |
| `0x4E05` | `RocketHQ_B2F` | `TEAM_ROCKET_HEADQUARTERS_B2F` |
| `0x4E06` | `RocketHQ_B3F` | `TEAM_ROCKET_HEADQUARTERS_B3F` |
| `0x4E07` | `IcePath_1F` | `ICE_PATH_1F` |
| `0x4E08` | `IcePath_B1F` | `ICE_PATH_B1F` |
| `0x4E09` | `IcePath_B2F` | `ICE_PATH_B2F` |
| `0x4E0A` | `IcePath_B3F` | `ICE_PATH_B3F` |
| `0x4E0B` | `VictoryRoad_1F` | `VICTORY_ROAD_1F` |
| `0x4E0C` | `VictoryRoad_2F` | `VICTORY_ROAD_2F` |
| `0x4E0D` | `VictoryRoad_3F` | `VICTORY_ROAD_3F` |
| `0x4E0E` | `IndigoPlateau_WillRoom` | `POKEMON_LEAGUE_WILL_ROOM` |
| `0x4E0F` | `IndigoPlateau_KogaRoom` | `POKEMON_LEAGUE_KOGA_ROOM` |
| `0x4E10` | `IndigoPlateau_BrunoRoom` | `POKEMON_LEAGUE_BRUNO_ROOM` |
| `0x4E11` | `IndigoPlateau_KarenRoom` | `POKEMON_LEAGUE_KAREN_ROOM` |
| `0x4E12` | `IndigoPlateau_LanceRoom` | `POKEMON_LEAGUE_LANCE_ROOM` |
| `0x4E13` | `IndigoPlateau_HallOfFame` | `POKEMON_LEAGUE_HALL_OF_FAME` |
| `0x4E14` | `Route32_PokemonCenter_1F` | `ROUTE_32_POKECENTER_1F` |
| `0x4E15` | `Route32_PokemonCenter_2F` | `ROUTE_32_POKECENTER_B1F` |
| `0x4E16` | `RadioTower_ObservationDeck` | `GOLDENROD_RADIO_TOWER_OBSERVATION_DECK` |
| `0x4E17` | `GoldenrodCity_FlowerShop` | `GOLDENROD_FLOWER_SHOP` |
