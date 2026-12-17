#include "horizon_world.h"

typedef struct HorizonMapMetadata {
    u32 stableId;
    u8 regionId;
    u8 loadable;
    u16 reserved;
} HorizonMapMetadata;

typedef char HorizonMetadataMustBeEightBytes[(sizeof(HorizonMapMetadata) == 8) ? 1 : -1];

static const HorizonMapMetadata sHorizonMaps[] = {
#include "horizon_world_data.inc"
};

u32 HorizonMap_GetRegion(u32 mapId) {
    if (mapId >= NELEMS(sHorizonMaps)) {
        return HORIZON_REGION_INVALID;
    }
    return sHorizonMaps[mapId].regionId;
}

BOOL HorizonMap_IsInRegion(u32 mapId, u32 regionId) {
    return regionId < HORIZON_REGION_COUNT && HorizonMap_GetRegion(mapId) == regionId;
}

BOOL HorizonMap_CanLoad(u32 mapId) {
    return mapId < NELEMS(sHorizonMaps) && sHorizonMaps[mapId].loadable;
}

u32 HorizonMap_GetStableId(u32 mapId) {
    if (mapId >= NELEMS(sHorizonMaps)) {
        return HORIZON_STABLE_ID_INVALID;
    }
    return sHorizonMaps[mapId].stableId;
}

u32 HorizonMap_ResolveStableId(u32 stableId) {
    u32 i;
    if (stableId == HORIZON_STABLE_ID_INVALID) {
        return HORIZON_MAP_INVALID;
    }
    /* Transfers are infrequent; keep one table instead of another RAM index. */
    for (i = 0; i < NELEMS(sHorizonMaps); i++) {
        if (sHorizonMaps[i].stableId == stableId) {
            return i;
        }
    }
    return HORIZON_MAP_INVALID;
}

u32 HorizonMap_GetLegacyRegion(u32 mapId) {
    u32 region = HorizonMap_GetRegion(mapId);
    if (!HorizonMap_CanLoad(mapId) || region > HORIZON_REGION_KANTO) {
        return HORIZON_REGION_INVALID;
    }
    return region;
}
