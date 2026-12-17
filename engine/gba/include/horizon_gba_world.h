#ifndef HORIZON_GBA_WORLD_H
#define HORIZON_GBA_WORLD_H

#ifdef HORIZON_GBA_NATIVE
#include "global.h"
#else
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint8_t bool8;
#endif

enum HorizonRegion
{
    HORIZON_REGION_JOHTO = 0,
    HORIZON_REGION_KANTO = 1,
    HORIZON_REGION_HOENN = 2,
    HORIZON_REGION_SINNOH = 3,
    HORIZON_REGION_COUNT = 4,
    HORIZON_REGION_INVALID = 255
};

#define HORIZON_MAP_INVALID 0xFFFFu
#define HORIZON_STABLE_ID_INVALID 0xFFFFFFFFu

/* Pinned native bindings and reserved bindings for the forthcoming map imports. */
enum HorizonWorldMap
{
    HORIZON_MAP_HOENN_TRUCK = 0x1928,
    HORIZON_MAP_HOENN_ROUTE104 = 0x0013,
    HORIZON_MAP_KANTO_PALLET = 0x2500,
    HORIZON_MAP_JOHTO_NEW_BARK_ROOM = 0x4B00,
    HORIZON_MAP_JOHTO_NEW_BARK = 0x4B01,
    #ifdef HORIZON_JOHTO_MAPS
    HORIZON_MAP_JOHTO_MT_SILVER = 0x4B7E,
#else
    HORIZON_MAP_JOHTO_MT_SILVER = 0x4B02,
#endif
    HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE = 0x4C00,
#ifdef HORIZON_M3_HUB
    HORIZON_MAP_KANTO_ROUTE26 = 0x4C7C,
    HORIZON_MAP_KANTO_ROUTE27 = 0x4C7D,
#ifdef HORIZON_M4_KANTO_MAPS
    HORIZON_MAP_KANTO_ROUTE28 = 0x4F04,
#else
    HORIZON_MAP_KANTO_ROUTE28 = 0x4C7E,
#endif
#else
    HORIZON_MAP_KANTO_ROUTE26 = 0x4C01,
    HORIZON_MAP_KANTO_ROUTE27 = 0x4C02,
    HORIZON_MAP_KANTO_ROUTE28 = 0x4C03,
#endif
    HORIZON_MAP_SINNOH_TWINLEAF_ROOM = 0x4D00,
    HORIZON_MAP_SINNOH_ROUTE219 = 0x4D01
};

static inline u16 HorizonWorld_PackMapId(u8 mapGroup, u8 mapNum)
{
    return ((u16)mapGroup << 8) | mapNum;
}

u8 HorizonWorld_GetRegionForMap(u8 mapGroup, u8 mapNum);
u32 HorizonWorld_GetStableIdForMap(u8 mapGroup, u8 mapNum);
bool8 HorizonWorld_ResolveStableId(u32 stableId, u8 *outMapGroup, u8 *outMapNum, u8 *outRegion);
bool8 HorizonWorld_IsJohtoKantoBorder(u8 mapGroup, u8 mapNum);

#endif
