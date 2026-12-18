#include <stddef.h>
#include "horizon_gba_world.h"
#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m5.h"
#endif

#ifdef HORIZON_JOHTO_MAPS
#include "horizon_johto_maps.h"
#endif

#ifdef HORIZON_M3_HUB
#include "horizon_m3_maps.h"
#ifdef HORIZON_GBA_NATIVE
_Static_assert((int)HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE == MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F, "Kanto room binding mismatch");
_Static_assert((int)HORIZON_MAP_SINNOH_TWINLEAF_ROOM == MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F, "Sinnoh room binding mismatch");
_Static_assert((int)HORIZON_MAP_SINNOH_ROUTE219 == MAP_SINNOH_ROUTE219, "Sinnoh pier binding mismatch");
_Static_assert(MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F == 0x4C00, "Kanto room binding moved");
_Static_assert(MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F == 0x4C01, "Kanto home binding moved");
_Static_assert(MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F == 0x4D00, "Sinnoh room binding moved");
_Static_assert(MAP_SINNOH_ROUTE219 == 0x4D01, "Sinnoh pier binding moved");
_Static_assert(MAP_PALLET_TOWN == 0x2500, "Pallet binding moved");
_Static_assert(MAP_PALLET_TOWN_PLAYERS_HOUSE_1F == 0x2600, "Red home moved");
_Static_assert(MAP_PALLET_TOWN_PLAYERS_HOUSE_2F == 0x2601, "Red room moved");
_Static_assert(MAP_PALLET_TOWN_RIVALS_HOUSE == 0x2602, "Blue home moved");
_Static_assert(MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB == 0x2603, "Oak lab moved");
#define ASSERT_M3_MAP(map, stable) _Static_assert(((map) >> 8) < 127 && ((map) & 255) < 127, "M3 signed warp range");
HORIZON_M3_KANTO_MAP_LIST(ASSERT_M3_MAP)
#define ASSERT_SINNOH_MAP(map, stable) _Static_assert(((map) >> 8) == 77 && ((map) & 255) < 127, "Sinnoh map group moved");
HORIZON_M3_SINNOH_MAP_LIST(ASSERT_SINNOH_MAP)
#undef ASSERT_SINNOH_MAP
#undef ASSERT_M3_MAP
#endif
#endif

#define GBA_MAP_COORDINATE_LIMIT 127
#define PINNED_HOENN_ID_BASE 0x00010000u

struct MapBinding
{
    u32 stableId;
    u16 map;
    u8 region;
    bool8 border;
};

#ifdef HORIZON_GBA_NATIVE
#ifdef HORIZON_M5_WORLD
_Static_assert(MAP_JOHTO_RUINS_OF_ALPH_PUZZLE_AND_REWARD_CHAMBERS + 1 == 0x4E00 + HORIZON_M5_JOHTO2_COUNT,
               "Johto expansion bounds");
_Static_assert(MAP_KANTO_CINNABAR_MANSION_1F == 0x4F05, "Kanto mansion binding moved");
_Static_assert(MAP_SINNOH_HALL_OF_ORIGIN + 1 == 0x5400 + HORIZON_M5_SINNOH_COUNT,
               "Sinnoh expansion bounds");
#endif
_Static_assert((int)HORIZON_MAP_HOENN_TRUCK == MAP_INSIDE_OF_TRUCK, "Hoenn truck binding moved");
_Static_assert((int)HORIZON_MAP_HOENN_ROUTE104 == MAP_ROUTE104, "Route 104 binding moved");
_Static_assert((int)HORIZON_MAP_KANTO_PALLET == MAP_PALLET_TOWN, "Pallet binding moved");
#endif

#if defined(HORIZON_GBA_NATIVE) && defined(HORIZON_JOHTO_MAPS)
_Static_assert((int)HORIZON_MAP_JOHTO_NEW_BARK_ROOM == MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F, "Johto room binding moved");
_Static_assert((int)HORIZON_MAP_JOHTO_NEW_BARK == MAP_JOHTO_NEW_BARK_TOWN, "Johto town binding moved");
#ifdef HORIZON_M4_JOHTO_MAPS
#define ASSERT_JOHTO_MAP(map, stable) _Static_assert((((map) >> 8) == 75 && ((map) & 255) < 125) || (((map) >> 8) == 78 && ((map) & 255) < 126), "Johto signed warp range or Silver reservation");
#else
#define ASSERT_JOHTO_MAP(map, stable) _Static_assert(((map) >> 8) == 75 && ((map) & 255) < 127, "Johto map outside signed warp range");
#endif
HORIZON_JOHTO_MAP_LIST(ASSERT_JOHTO_MAP)
#undef ASSERT_JOHTO_MAP
#endif

#ifdef HORIZON_M4_KANTO_MAPS
#include "horizon_gba_kanto_maps.h"
#endif

#ifdef HORIZON_M4_SINNOH_FOUNDATION
#include "horizon_gba_sinnoh_maps.h"
#endif

/* These IDs persist in saves. When a registered map moves, change only its binding. */
static const struct MapBinding sBindings[] =
{
#ifdef HORIZON_M4_SINNOH_FOUNDATION
#define BIND_SINNOH_RUNTIME(map, stable) {stable, map, HORIZON_REGION_SINNOH, 0},
    HORIZON_SINNOH_NEW_BINDINGS(BIND_SINNOH_RUNTIME)
#undef BIND_SINNOH_RUNTIME
#endif
#ifdef HORIZON_M4_KANTO_MAPS
#define BIND_KANTO_RUNTIME(map, stable) {stable, map, HORIZON_REGION_KANTO, 0},
    HORIZON_KANTO_NEW_BINDINGS(BIND_KANTO_RUNTIME)
#undef BIND_KANTO_RUNTIME
    {0x02000009u, 0x4F04, HORIZON_REGION_KANTO, 1},
#ifdef HORIZON_M5_WORLD
    {0x02014F05u, 0x4F05, HORIZON_REGION_KANTO, 0},
#endif
#endif
    {0x01000001u, HORIZON_MAP_JOHTO_NEW_BARK_ROOM, HORIZON_REGION_JOHTO, 0},
    {0x01000002u, HORIZON_MAP_JOHTO_NEW_BARK, HORIZON_REGION_JOHTO, 0},
    {0x01000003u, HORIZON_MAP_JOHTO_MT_SILVER, HORIZON_REGION_JOHTO, 1},
#ifdef HORIZON_JOHTO_MAPS
#define BIND_JOHTO_MAP(map, stable) {stable, map, HORIZON_REGION_JOHTO, 0},
    HORIZON_JOHTO_MAP_LIST(BIND_JOHTO_MAP)
#undef BIND_JOHTO_MAP
#endif
#ifdef HORIZON_M3_HUB
#define BIND_KANTO_MAP(map, stable) {stable, map, HORIZON_REGION_KANTO, 0},
#define BIND_SINNOH_MAP(map, stable) {stable, map, HORIZON_REGION_SINNOH, 0},
    HORIZON_M3_KANTO_MAP_LIST(BIND_KANTO_MAP)
    HORIZON_M3_SINNOH_MAP_LIST(BIND_SINNOH_MAP)
#undef BIND_KANTO_MAP
#undef BIND_SINNOH_MAP
#endif
    {0x02000001u, HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE, HORIZON_REGION_KANTO, 0},
    {0x02000002u, HORIZON_MAP_KANTO_PALLET, HORIZON_REGION_KANTO, 0},
    {0x02000003u, 0x2529, HORIZON_REGION_KANTO, 1}, /* FRLG Route 22 */
    {0x02000004u, 0x252A, HORIZON_REGION_KANTO, 1}, /* FRLG Route 23 */
    {0x02000005u, 0x252B, HORIZON_REGION_KANTO,
#ifdef HORIZON_M4_KANTO_MAPS
     0
#else
     1
#endif
    }, /* FRLG Route 24 */
    {0x02000006u, 0x252C, HORIZON_REGION_KANTO,
#ifdef HORIZON_M4_KANTO_MAPS
     0
#else
     1
#endif
    }, /* FRLG Route 25 */
    {0x02000007u, HORIZON_MAP_KANTO_ROUTE26, HORIZON_REGION_KANTO, 1},
    {0x02000008u, HORIZON_MAP_KANTO_ROUTE27, HORIZON_REGION_KANTO, 1},
#ifndef HORIZON_M4_KANTO_MAPS
    {0x02000009u, HORIZON_MAP_KANTO_ROUTE28, HORIZON_REGION_KANTO, 1},
#endif
    {0x0200000Au, 0x2327, HORIZON_REGION_KANTO, 1}, /* FRLG Victory Road floors */
    {0x0200000Bu, 0x2328, HORIZON_REGION_KANTO, 1},
    {0x0200000Cu, 0x2329, HORIZON_REGION_KANTO, 1},
    {0x0200000Du, 0x2509, HORIZON_REGION_KANTO, 1}, /* Indigo Plateau exterior */
    {0x0200000Eu, 0x2F00, HORIZON_REGION_KANTO, 1}, /* Indigo Plateau Pokémon Center */
    {0x0200000Fu, 0x2F01, HORIZON_REGION_KANTO, 1},
    {0x02000010u, 0x3D00, HORIZON_REGION_KANTO, 1}, /* Route 22 gate */
    {0x02000011u, 0x3E00, HORIZON_REGION_KANTO,
#ifdef HORIZON_M4_KANTO_MAPS
     0
#else
     1
#endif
    }, /* Route 25 cottage */
    {0x03000001u, HORIZON_MAP_HOENN_TRUCK, HORIZON_REGION_HOENN, 0},
    {0x03000002u, HORIZON_MAP_HOENN_ROUTE104, HORIZON_REGION_HOENN, 0},
    {0x04000001u, HORIZON_MAP_SINNOH_TWINLEAF_ROOM, HORIZON_REGION_SINNOH, 0},
    {0x04000002u, HORIZON_MAP_SINNOH_ROUTE219, HORIZON_REGION_SINNOH, 0}
};

/* Map counts for the native Emerald groups, in pinned map_groups.json order.
 * Unregistered Hoenn maps use their pinned packed IDs within a separate namespace. */
static const u8 sHoennGroupSizes[] =
{
    57, 5, 5, 6, 7, 8, 9, 7, 7, 14, 8, 17, 10, 23, 13, 15, 15,
    2, 2, 2, 3, 1, 1, 1, 108, 61, 89, 2, 1, 13, 1, 1, 3, 1
};

static const struct MapBinding *FindMap(u8 mapGroup, u8 mapNum)
{
    u16 map = HorizonWorld_PackMapId(mapGroup, mapNum);
    size_t i;

    for (i = 0; i < sizeof(sBindings) / sizeof(sBindings[0]); i++)
        if (sBindings[i].map == map)
            return &sBindings[i];
    return NULL;
}

static bool8 IsPinnedHoennMap(u8 mapGroup, u8 mapNum)
{
    return mapGroup < sizeof(sHoennGroupSizes) && mapNum < sHoennGroupSizes[mapGroup];
}

u8 HorizonWorld_GetRegionForMap(u8 mapGroup, u8 mapNum)
{
    const struct MapBinding *binding;

#ifdef HORIZON_M5_WORLD
    if (mapGroup == HORIZON_M5_SINNOH_GROUP && mapNum < HORIZON_M5_SINNOH_COUNT)
        return HORIZON_REGION_SINNOH;
    // The Stadium uses the native respawn warp without replacing a regional heal slot.
    if (mapGroup == HORIZON_M5_STADIUM_GROUP)
        return HORIZON_REGION_INVALID;
    if (mapGroup == 0x4E && mapNum >= 24 && mapNum < HORIZON_M5_JOHTO2_COUNT)
        return HORIZON_REGION_JOHTO;
#endif
    if (mapGroup >= GBA_MAP_COORDINATE_LIMIT || mapNum >= GBA_MAP_COORDINATE_LIMIT)
        return HORIZON_REGION_INVALID;
    binding = FindMap(mapGroup, mapNum);
    if (binding != NULL)
        return binding->region;
    return IsPinnedHoennMap(mapGroup, mapNum) ? HORIZON_REGION_HOENN : HORIZON_REGION_INVALID;
}

u32 HorizonWorld_GetStableIdForMap(u8 mapGroup, u8 mapNum)
{
    const struct MapBinding *binding = FindMap(mapGroup, mapNum);

#ifdef HORIZON_M5_WORLD
    if (mapGroup == HORIZON_M5_SINNOH_GROUP && mapNum < HORIZON_M5_SINNOH_COUNT)
        return 0x04020000u | HorizonWorld_PackMapId(mapGroup, mapNum);
    if (mapGroup == 0x4E && mapNum >= 24 && mapNum < HORIZON_M5_JOHTO2_COUNT)
        return 0x01020000u | HorizonWorld_PackMapId(mapGroup, mapNum);
#endif
    if (binding != NULL)
        return binding->stableId;
    if (IsPinnedHoennMap(mapGroup, mapNum))
        return PINNED_HOENN_ID_BASE | HorizonWorld_PackMapId(mapGroup, mapNum);
    return HORIZON_STABLE_ID_INVALID;
}

bool8 HorizonWorld_ResolveStableId(u32 stableId, u8 *outMapGroup, u8 *outMapNum, u8 *outRegion)
{
    u16 map = HORIZON_MAP_INVALID;
    u8 region = HORIZON_REGION_INVALID;
    size_t i;

#ifdef HORIZON_M5_WORLD
    if ((stableId >> 16) == 0x0402 && HORIZON_M5_IS_SINNOH_EXPANSION((u16)stableId))
    {
        map = (u16)stableId;
        region = HORIZON_REGION_SINNOH;
    }
    else if ((stableId & 0xFFFFFF00u) == 0x01024E00u && (stableId & 255) >= 24 && (stableId & 255) < HORIZON_M5_JOHTO2_COUNT)
    {
        map = (u16)stableId;
        region = HORIZON_REGION_JOHTO;
    }
    else
#endif
    if ((stableId & 0xFFFF0000u) == PINNED_HOENN_ID_BASE)
    {
        map = (u16)stableId;
        if (!IsPinnedHoennMap(map >> 8, (u8)map) || FindMap(map >> 8, (u8)map) != NULL)
            return 0;
        region = HORIZON_REGION_HOENN;
    }
    else
    {
        for (i = 0; i < sizeof(sBindings) / sizeof(sBindings[0]); i++)
        {
            if (sBindings[i].stableId == stableId)
            {
                map = sBindings[i].map;
                region = sBindings[i].region;
                break;
            }
        }
        if (region == HORIZON_REGION_INVALID)
            return 0;
    }

    if (outMapGroup != NULL)
        *outMapGroup = map >> 8;
    if (outMapNum != NULL)
        *outMapNum = (u8)map;
    if (outRegion != NULL)
        *outRegion = region;
    return 1;
}

bool8 HorizonWorld_IsJohtoKantoBorder(u8 mapGroup, u8 mapNum)
{
#ifdef HORIZON_M4_JOHTO_MAPS
    switch (HorizonWorld_PackMapId(mapGroup, mapNum))
    {
    case MAP_JOHTO_ROUTE27:
#ifdef HORIZON_M4_KANTO_MAPS
    case 0x4F04: /* Route 28 */
#endif
    case MAP_JOHTO_TOHJO_FALLS:
    case MAP_JOHTO_ROUTE26:
    case MAP_JOHTO_VICTORY_ROAD_GATEHOUSE:
    case MAP_JOHTO_VICTORY_ROAD_1F:
    case MAP_JOHTO_VICTORY_ROAD_2F:
    case MAP_JOHTO_VICTORY_ROAD_3F:
    case MAP_JOHTO_INDIGO_PLATEAU:
    case MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F:
    case MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_KOGA_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_BRUNO_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_KAREN_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_LANCE_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME:
        return 1;
    }
#endif
    const struct MapBinding *binding = FindMap(mapGroup, mapNum);
    return binding != NULL && binding->border;
}
