#include "horizon_gba_mapsec.h"

#ifdef HORIZON_GBA_NATIVE
#include "constants/region_map_sections.h"
#endif

static bool8 HorizonMapsec_IsLegacySentinel(u16 loc)
{
    return loc >= 0xFD && loc <= 0xFF;
}

bool8 HorizonMapsec_IsNamedLocationBelow(u16 loc, u16 mapsecNone)
{
    return loc < mapsecNone && !HorizonMapsec_IsLegacySentinel(loc);
}

#ifdef HORIZON_GBA_NATIVE
bool8 HorizonMapsec_IsNamedLocation(u16 loc)
{
#ifdef HORIZON_M5_WORLD
    // M10 appends named landmarks beyond the released NONE sentinel.
    return loc != MAPSEC_NONE && HorizonMapsec_IsNamedLocationBelow(loc, MAPSEC_COUNT);
#else
    return HorizonMapsec_IsNamedLocationBelow(loc, MAPSEC_NONE);
#endif
}
#endif

void HorizonMapsec_EncodeMetLocation(u16 loc, u8 *lowByte, u8 *highNibble)
{
    if (loc > HORIZON_MAPSEC_MAX)
        loc = HORIZON_MET_LOCATION_INVALID;

    *lowByte = loc & 0xFF;
    *highNibble = loc >> 8;
}

u16 HorizonMapsec_DecodeMetLocation(u8 lowByte, u8 highNibble)
{
    u16 loc = ((u16)(highNibble & 0xF) << 8) | lowByte;
    return loc <= HORIZON_MAPSEC_MAX ? loc : HORIZON_MET_LOCATION_INVALID;
}
