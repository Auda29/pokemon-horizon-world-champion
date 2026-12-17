#include "global.h"
#include "test/test.h"
#include "overworld.h"
#include "fieldmap.h"
#include "field_player_avatar.h"
#include "event_object_movement.h"
#include "constants/metatile_behaviors.h"
#include "wild_encounter.h"
#include "horizon_gba_world.h"
#include "horizon_gba_mapsec.h"
#include "horizon_gba_rules.h"
#include "constants/maps.h"
#include "constants/region_map_sections.h"

#ifdef HORIZON_JOHTO_MAPS
#include "horizon_johto_maps.h"

#define JOHTO_ID(map, stable) map,
static const u16 sJohtoMaps[] = {
    MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F,
    MAP_JOHTO_NEW_BARK_TOWN,
    HORIZON_JOHTO_MAP_LIST(JOHTO_ID)
};
#undef JOHTO_ID

static const u16 sExpectedSections[] = {
    MAPSEC_JOHTO_NEW_BARK_TOWN,
    MAPSEC_JOHTO_NEW_BARK_TOWN,
    MAPSEC_JOHTO_ROUTE_29,
    MAPSEC_JOHTO_CHERRYGROVE_CITY,
    MAPSEC_JOHTO_ROUTE_30,
    MAPSEC_JOHTO_ROUTE_31,
    MAPSEC_JOHTO_VIOLET_CITY,
    MAPSEC_JOHTO_NEW_BARK_TOWN,
    MAPSEC_JOHTO_NEW_BARK_TOWN,
    MAPSEC_JOHTO_NEW_BARK_TOWN,
    MAPSEC_JOHTO_NEW_BARK_TOWN,
    MAPSEC_JOHTO_CHERRYGROVE_CITY,
    MAPSEC_JOHTO_CHERRYGROVE_CITY,
    MAPSEC_JOHTO_CHERRYGROVE_CITY,
    MAPSEC_JOHTO_CHERRYGROVE_CITY,
    MAPSEC_JOHTO_CHERRYGROVE_CITY,
    MAPSEC_JOHTO_ROUTE_30,
    MAPSEC_JOHTO_ROUTE_30,
    MAPSEC_JOHTO_ROUTE_31,
    MAPSEC_JOHTO_VIOLET_CITY,
    MAPSEC_JOHTO_VIOLET_CITY,
    MAPSEC_JOHTO_VIOLET_CITY,
    MAPSEC_JOHTO_VIOLET_CITY,
    MAPSEC_JOHTO_VIOLET_CITY,
    MAPSEC_JOHTO_VIOLET_CITY,
    MAPSEC_JOHTO_SPROUT_TOWER,
    MAPSEC_JOHTO_SPROUT_TOWER,
    MAPSEC_JOHTO_SPROUT_TOWER,
};

TEST("Horizon M2b: all 28 imported headers load with Johto region and u16 sections")
{
#ifndef HORIZON_M4_JOHTO_MAPS
    EXPECT_EQ(ARRAY_COUNT(sJohtoMaps), 28);
    EXPECT_EQ(ARRAY_COUNT(sExpectedSections), ARRAY_COUNT(sJohtoMaps));
#endif
    EXPECT_EQ(sizeof(((struct MapHeader *)0)->regionMapSectionId), 2);
    for (u32 i = 0; i < ARRAY_COUNT(sExpectedSections); i++)
    {
        u16 map = sJohtoMaps[i];
        const struct MapHeader *header = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(map), MAP_NUM(map));
        EXPECT(header != NULL);
        EXPECT_EQ(HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)), HORIZON_REGION_JOHTO);
        EXPECT_EQ(header->regionMapSectionId, sExpectedSections[i]);
        EXPECT(header->regionMapSectionId >= 256);
        EXPECT(HorizonMapsec_IsNamedLocation(header->regionMapSectionId));
        EXPECT(header->mapLayout != NULL);
        EXPECT(header->mapLayout->width > 0 && header->mapLayout->height > 0);
        EXPECT(header->mapLayout->primaryTileset != NULL && header->mapLayout->secondaryTileset != NULL);
        u8 group, number, region;
        EXPECT(HorizonWorld_ResolveStableId(HorizonWorld_GetStableIdForMap(MAP_GROUP(map), MAP_NUM(map)), &group, &number, &region));
        EXPECT_EQ(HorizonWorld_PackMapId(group, number), map);
    }
}

#ifndef HORIZON_M4_JOHTO_MAPS
// The expanded profile replaces shared entrances with exact reciprocal anchors,
// covered across the complete registry by test_horizon_m4_johto_maps.c.
// Expected forward anchors in map-group and native warp-index order.
static const struct { u16 map; u8 warp; } sExpectedDestinations[] = {
    // NewBarkTown_PlayersHouse_2F
    {MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F, 1},
    // NewBarkTown
    {MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 0},
    {MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F, 0},
    {MAP_JOHTO_NEW_BARK_TOWN_NEIGHBORS_HOUSE, 0},
    {MAP_JOHTO_NEW_BARK_TOWN_ELMS_HOUSE, 0},
    // CherrygroveCity
    {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_1F, 0},
    {MAP_JOHTO_CHERRYGROVE_CITY_MART, 0},
    {MAP_JOHTO_CHERRYGROVE_CITY_HOUSE1, 0},
    {MAP_JOHTO_CHERRYGROVE_CITY_HOUSE2, 0},
    // Route30
    {MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE, 0},
    {MAP_JOHTO_ROUTE30_BERRY_HOUSE, 0},
    // Route31
    {MAP_JOHTO_ROUTE31_GATEHOUSE, 1},
    {MAP_JOHTO_ROUTE31_GATEHOUSE, 1},
    // VioletCity
    {MAP_JOHTO_ROUTE31_GATEHOUSE, 0},
    {MAP_JOHTO_ROUTE31_GATEHOUSE, 0},
    {MAP_JOHTO_VIOLET_CITY_GYM, 0},
    {MAP_JOHTO_SPROUT_TOWER_1F, 0},
    {MAP_JOHTO_VIOLET_CITY_SCHOOL, 0},
    {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_1F, 0},
    {MAP_JOHTO_VIOLET_CITY_HOUSE1, 0},
    {MAP_JOHTO_VIOLET_CITY_MART, 0},
    // NewBarkTown_PlayersHouse_1F
    {MAP_JOHTO_NEW_BARK_TOWN, 1},
    {MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F, 0},
    // NewBarkTown_ElmsLab
    {MAP_JOHTO_NEW_BARK_TOWN, 0},
    // NewBarkTown_ElmsHouse
    {MAP_JOHTO_NEW_BARK_TOWN, 3},
    // NewBarkTown_NeighborsHouse
    {MAP_JOHTO_NEW_BARK_TOWN, 2},
    // CherrygroveCity_PokemonCenter_1F
    {MAP_JOHTO_CHERRYGROVE_CITY, 0},
    {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F, 0},
    // CherrygroveCity_PokemonCenter_2F
    {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_1F, 1},
    // CherrygroveCity_Mart
    {MAP_JOHTO_CHERRYGROVE_CITY, 1},
    // CherrygroveCity_House1
    {MAP_JOHTO_CHERRYGROVE_CITY, 2},
    // CherrygroveCity_House2
    {MAP_JOHTO_CHERRYGROVE_CITY, 3},
    // Route30_MrPokemonsHouse
    {MAP_JOHTO_ROUTE30, 0},
    // Route30_BerryHouse
    {MAP_JOHTO_ROUTE30, 1},
    // Route31_Gatehouse
    {MAP_JOHTO_VIOLET_CITY, 0},
    {MAP_JOHTO_ROUTE31, 0},
    // VioletCity_PokemonCenter_1F
    {MAP_JOHTO_VIOLET_CITY, 5},
    {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F, 0},
    // VioletCity_PokemonCenter_2F
    {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_1F, 1},
    // VioletCity_Mart
    {MAP_JOHTO_VIOLET_CITY, 7},
    // VioletCity_School
    {MAP_JOHTO_VIOLET_CITY, 4},
    // VioletCity_House1
    {MAP_JOHTO_VIOLET_CITY, 6},
    // VioletCity_Gym
    {MAP_JOHTO_VIOLET_CITY, 2},
    // SproutTower_1F
    {MAP_JOHTO_VIOLET_CITY, 3},
    {MAP_JOHTO_SPROUT_TOWER_2F, 0},
    {MAP_JOHTO_SPROUT_TOWER_2F, 1},
    {MAP_JOHTO_SPROUT_TOWER_2F, 2},
    {MAP_JOHTO_SPROUT_TOWER_2F, 2},
    {MAP_JOHTO_SPROUT_TOWER_2F, 0},
    {MAP_JOHTO_SPROUT_TOWER_2F, 1},
    // SproutTower_2F
    {MAP_JOHTO_SPROUT_TOWER_1F, 1},
    {MAP_JOHTO_SPROUT_TOWER_1F, 2},
    {MAP_JOHTO_SPROUT_TOWER_1F, 3},
    {MAP_JOHTO_SPROUT_TOWER_3F, 0},
    // SproutTower_3F
    {MAP_JOHTO_SPROUT_TOWER_2F, 3},
};

// HGSS merges these secondary entrances onto a shared return anchor. Every
// other warp must return to the exact source anchor, not merely the source map.
static const struct {
    u16 sourceMap;
    u8 sourceWarp;
    u16 targetMap;
    u8 targetWarp;
    u8 returnWarp;
} sSharedEntrances[] = {
    {MAP_JOHTO_ROUTE31, 1, MAP_JOHTO_ROUTE31_GATEHOUSE, 1, 0},
    {MAP_JOHTO_VIOLET_CITY, 1, MAP_JOHTO_ROUTE31_GATEHOUSE, 0, 0},
    {MAP_JOHTO_SPROUT_TOWER_1F, 4, MAP_JOHTO_SPROUT_TOWER_2F, 2, 3},
    {MAP_JOHTO_SPROUT_TOWER_1F, 5, MAP_JOHTO_SPROUT_TOWER_2F, 0, 1},
    {MAP_JOHTO_SPROUT_TOWER_1F, 6, MAP_JOHTO_SPROUT_TOWER_2F, 1, 2},
};

TEST("Horizon M2b: every compiled warp has an exact reciprocal or shared entrance anchor")
{
    u32 count = 0, shared = 0;
    for (u32 i = 0; i < ARRAY_COUNT(sJohtoMaps); i++)
    {
        const struct MapHeader *source = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(sJohtoMaps[i]), MAP_NUM(sJohtoMaps[i]));
        for (u32 j = 0; j < source->events->warpCount; j++)
        {
            const struct WarpEvent *warp = &source->events->warps[j];
            EXPECT(warp->mapGroup < 127 && warp->mapNum < 127);
            EXPECT(count < ARRAY_COUNT(sExpectedDestinations));
            EXPECT_EQ(HorizonWorld_PackMapId(warp->mapGroup, warp->mapNum), sExpectedDestinations[count].map);
            EXPECT_EQ(warp->warpId, sExpectedDestinations[count].warp);
            const struct MapHeader *target = Overworld_GetMapHeaderByGroupAndId(warp->mapGroup, warp->mapNum);
            EXPECT(warp->warpId < target->events->warpCount);
            const struct WarpEvent *landing = &target->events->warps[warp->warpId];
            EXPECT_EQ(HorizonWorld_PackMapId(landing->mapGroup, landing->mapNum), sJohtoMaps[i]);
            u8 expectedReturn = j;
            for (u32 k = 0; k < ARRAY_COUNT(sSharedEntrances); k++)
            {
                if (sSharedEntrances[k].sourceMap == sJohtoMaps[i] && sSharedEntrances[k].sourceWarp == j)
                {
                    EXPECT_EQ(HorizonWorld_PackMapId(warp->mapGroup, warp->mapNum), sSharedEntrances[k].targetMap);
                    EXPECT_EQ(warp->warpId, sSharedEntrances[k].targetWarp);
                    expectedReturn = sSharedEntrances[k].returnWarp;
                    shared++;
                }
            }
            EXPECT_EQ(landing->warpId, expectedReturn);
            EXPECT(landing->x >= 0 && landing->x < target->mapLayout->width);
            EXPECT(landing->y >= 0 && landing->y < target->mapLayout->height);
            u16 block = target->mapLayout->map[landing->y * target->mapLayout->width + landing->x];
            EXPECT_EQ((block >> 10) & 3, 0);
            EXPECT_EQ(block >> 12, 3);
            u16 metatile = block & 0x3FF;
            const struct Tileset *tileset = metatile < NUM_METATILES_IN_PRIMARY
                ? target->mapLayout->primaryTileset : target->mapLayout->secondaryTileset;
            EXPECT_EQ(UNPACK_BEHAVIOR(tileset->metatileAttributes[metatile % NUM_METATILES_IN_PRIMARY]), MB_LADDER);
            static const s8 offsets[][2] = {{0, 1}, {0, -1}, {1, 0}, {-1, 0}};
            bool8 walkableApproach = FALSE;
            for (u32 k = 0; k < ARRAY_COUNT(offsets); k++)
            {
                s32 x = landing->x + offsets[k][0], y = landing->y + offsets[k][1];
                if (x < 0 || x >= target->mapLayout->width || y < 0 || y >= target->mapLayout->height)
                    continue;
                u16 neighbor = target->mapLayout->map[y * target->mapLayout->width + x];
                if ((neighbor & 0xC00) == 0 && neighbor >> 12 == 3)
                    walkableApproach = TRUE;
            }
            EXPECT(walkableApproach);
            count++;
        }
    }
    EXPECT_EQ(count, 55);
    EXPECT_EQ(count, ARRAY_COUNT(sExpectedDestinations));
    EXPECT_EQ(shared, ARRAY_COUNT(sSharedEntrances));
}

#endif

TEST("Horizon M2b: Route 29 south ledge permits jumping south and blocks walking north")
{
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_JOHTO_ROUTE29), MAP_NUM(MAP_JOHTO_ROUTE29));
    InitMap();
    for (u32 i = 0; i < OBJECT_EVENTS_COUNT; i++)
        ClearObjectEvent(&gObjectEvents[i]);
    ClearPlayerAvatarInfo();
    struct ObjectEvent *player = &gObjectEvents[gPlayerAvatar.objectEventId];
    player->active = TRUE;
    player->isPlayer = TRUE;
    player->currentElevation = 3;
#ifdef HORIZON_M5_WORLD
    s16 x = 10 + MAP_OFFSET, y = 14 + MAP_OFFSET;
#else
    s16 x = 14 + MAP_OFFSET, y = 12 + MAP_OFFSET;
#endif
    u8 behavior = MapGridGetMetatileBehaviorAt(x, y);
    EXPECT_EQ(behavior, MB_JUMP_SOUTH);
    EXPECT_EQ(MapGridGetCollisionAt(x, y), 1);
    player->currentCoords.x = x;
    player->currentCoords.y = y - 1;
    EXPECT_EQ(CheckForObjectEventCollision(player, x, y, DIR_SOUTH, behavior), COLLISION_LEDGE_JUMP);
    player->currentCoords.y = y + 1;
    EXPECT_EQ(CheckForObjectEventCollision(player, x, y, DIR_NORTH, behavior), COLLISION_IMPASSABLE);
    ClearObjectEvent(player);
}

TEST("Horizon M2b: seamless exterior connections have reciprocal offsets")
{
    static const u8 reverse[] = {0, CONNECTION_NORTH, CONNECTION_SOUTH, CONNECTION_EAST, CONNECTION_WEST};
    u32 count = 0;
    for (u32 i = 0; i < ARRAY_COUNT(sJohtoMaps); i++)
    {
        const struct MapHeader *source = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(sJohtoMaps[i]), MAP_NUM(sJohtoMaps[i]));
        if (source->connections == NULL)
            continue;
        for (u32 j = 0; j < source->connections->count; j++)
        {
            const struct MapConnection *connection = &source->connections->connections[j];
            EXPECT(connection->direction >= CONNECTION_SOUTH && connection->direction <= CONNECTION_EAST);
            const struct MapHeader *target = Overworld_GetMapHeaderByGroupAndId(connection->mapGroup, connection->mapNum);
            EXPECT(target->connections != NULL);
            bool8 found = FALSE;
            for (u32 k = 0; k < target->connections->count; k++)
            {
                const struct MapConnection *back = &target->connections->connections[k];
                if (HorizonWorld_PackMapId(back->mapGroup, back->mapNum) == sJohtoMaps[i]
                 && back->direction == reverse[connection->direction] && back->offset == -connection->offset)
                    found = TRUE;
            }
            EXPECT(found);
            count++;
        }
    }
#ifdef HORIZON_M4_JOHTO_MAPS
    EXPECT(count >= 10);
#else
    EXPECT_EQ(count, 10);
#endif
}

TEST("Horizon M2b: compiled Johto encounters contain only allowed Gen 1 to 4 species")
{
    u32 headers = 0, slots = 0;
    for (const struct WildPokemonHeader *header = gWildMonHeaders; header->mapGroup != 0xFF; header++)
    {
#ifdef HORIZON_M4_JOHTO_MAPS
        if (header->mapGroup != 75 && header->mapGroup != 78)
#else
        if (header->mapGroup != 75)
#endif
            continue;
        headers++;
        for (u32 time = 0; time < TIMES_OF_DAY_COUNT; time++)
        {
            const struct WildEncounterTypes *types = &header->encounterTypes[time];
            const struct WildPokemonInfo *tables[] = {types->landMonsInfo, types->waterMonsInfo, types->rockSmashMonsInfo, types->fishingMonsInfo};
            static const u8 counts[] = {12, 5, 5, 10};
            for (u32 table = 0; table < ARRAY_COUNT(tables); table++)
            {
                if (tables[table] == NULL)
                    continue;
                for (u32 i = 0; i < counts[table]; i++)
                {
                    const struct WildPokemon *mon = &tables[table]->wildPokemon[i];
                    EXPECT(HorizonRules_IsAllowedSpecies(mon->species));
                    EXPECT(mon->minLevel > 0 && mon->minLevel <= mon->maxLevel && mon->maxLevel <= 100);
                    slots++;
                }
            }
        }
    }
#ifdef HORIZON_M4_JOHTO_MAPS
    EXPECT(headers > 8);
    EXPECT(slots > 540);
#else
    EXPECT_EQ(headers, 8);
    EXPECT_EQ(slots, 540);
#endif
}
#endif
