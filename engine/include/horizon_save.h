#ifndef HORIZON_SAVE_H
#define HORIZON_SAVE_H

#include "horizon_world.h"

#define HORIZON_SAVE_BYTES 512u
#define HORIZON_SAVE_VERSION 2u
#define HORIZON_SAVE_FLAG_COUNT 256u
#define HORIZON_SAVE_TRANSFER_COUNT 8u
#define HORIZON_SAVE_VALUE_INVALID 0xFFFFFFFFu

typedef struct HorizonSave {
    u8 bytes[HORIZON_SAVE_BYTES];
} HorizonSave;

typedef enum HorizonSaveResult {
    HORIZON_SAVE_OK = 0,
    HORIZON_SAVE_MIGRATED = 1,
    HORIZON_SAVE_CORRUPT = 2,
    HORIZON_SAVE_UNSUPPORTED_VERSION = 3,
    HORIZON_SAVE_UNSUPPORTED_LAYOUT = 4
} HorizonSaveResult;

typedef enum HorizonQualification {
    HORIZON_QUALIFICATION_RED = 0,
    HORIZON_QUALIFICATION_HOENN = 1,
    HORIZON_QUALIFICATION_SINNOH = 2,
    HORIZON_QUALIFICATION_COUNT = 3
} HorizonQualification;

BOOL HorizonSave_Init(HorizonSave *save, u32 startingRegion);
HorizonSaveResult HorizonSave_Validate(const HorizonSave *save);
HorizonSaveResult HorizonSave_Load(HorizonSave *save);
u32 HorizonSave_GetStartingRegion(const HorizonSave *save);
/* Johto/Kanto badges remain authoritative in PlayerProfile, never duplicated here. */
u32 HorizonSave_GetExtraBadges(const HorizonSave *save, u32 region);
BOOL HorizonSave_GrantExtraBadge(HorizonSave *save, u32 region, u32 badge);
u32 HorizonSave_GetStoryStage(const HorizonSave *save, u32 region);
BOOL HorizonSave_SetStoryStage(HorizonSave *save, u32 region, u32 stage);
BOOL HorizonSave_TestFlag(const HorizonSave *save, u32 region, u32 flag);
BOOL HorizonSave_SetFlag(HorizonSave *save, u32 region, u32 flag, BOOL value);
/* A declared aligned group of eight flags can encode a bounded counter. */
BOOL HorizonSave_SetFlagByte(HorizonSave *save, u32 region, u32 firstFlag, u32 value);
u32 HorizonSave_GetQualifications(const HorizonSave *save);
BOOL HorizonSave_GrantQualification(HorizonSave *save, u32 qualification);
BOOL HorizonSave_HasTransfer(const HorizonSave *save, u32 region, u32 stableMapId);
BOOL HorizonSave_ReachTransfer(HorizonSave *save, u32 region, u32 stableMapId);
u32 HorizonSave_CountBits(u32 value);

#endif
