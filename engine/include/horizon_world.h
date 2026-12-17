#ifndef HORIZON_WORLD_H
#define HORIZON_WORLD_H

#include "global.h"

/* Independent of the retail MapHeader.regionNo compatibility bit. */
typedef enum HorizonRegion {
    HORIZON_REGION_JOHTO = 0,
    HORIZON_REGION_KANTO = 1,
    HORIZON_REGION_HOENN = 2,
    HORIZON_REGION_SINNOH = 3,
    HORIZON_REGION_COUNT = 4,
    HORIZON_REGION_INVALID = 255
} HorizonRegion;

#define HORIZON_MAP_INVALID 0xFFFFFFFFu
#define HORIZON_STABLE_ID_INVALID 0xFFFFFFFFu

/* Map arguments are u32 so invalid large inputs cannot truncate to map zero. */
u32 HorizonMap_GetRegion(u32 mapId);
BOOL HorizonMap_IsInRegion(u32 mapId, u32 regionId);
BOOL HorizonMap_CanLoad(u32 mapId);
u32 HorizonMap_GetStableId(u32 mapId);
u32 HorizonMap_ResolveStableId(u32 stableId);

/* Returns 0/1 for loadable retail regions, otherwise 255; check explicitly. */
u32 HorizonMap_GetLegacyRegion(u32 mapId);

#include "horizon_world_ids.h"

#endif
