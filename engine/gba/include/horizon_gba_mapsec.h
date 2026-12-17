#ifndef HORIZON_GBA_MAPSEC_H
#define HORIZON_GBA_MAPSEC_H

#if defined(HORIZON_GBA_NATIVE) || defined(__GBA__) || defined(__arm__)
#include "global.h"
#else
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint8_t bool8;
#endif

#define HORIZON_MAPSEC_MAX 4092
#define HORIZON_MET_LOCATION_INVALID 0xFFF

// 0xFD through 0xFF retain their legacy sentinel meaning only with a zero
// high nibble. Map-section allocation skips those three numeric IDs.
void HorizonMapsec_EncodeMetLocation(u16 loc, u8 *lowByte, u8 *highNibble);
u16 HorizonMapsec_DecodeMetLocation(u8 lowByte, u8 highNibble);
bool8 HorizonMapsec_IsNamedLocationBelow(u16 loc, u16 mapsecNone);

#ifdef HORIZON_GBA_NATIVE
bool8 HorizonMapsec_IsNamedLocation(u16 loc);
#endif

#endif
