#ifndef HORIZON_GBA_SAVE_H
#define HORIZON_GBA_SAVE_H

#include "horizon_gba_world.h"

#define HORIZON_SAVE_BYTES 1024
#define HORIZON_SAVE_VERSION 3
#define HORIZON_SAVE_TRAINER_SLOTS_PER_REGION 1024
#define HORIZON_SAVE_TOTAL_TRAINER_SLOTS 4096
#define HORIZON_SAVE_TRANSFER_COUNT 8

#ifdef HORIZON_M5_WORLD
// HZSV v3 global offsets. Zero is the legacy default for every option.
#define HORIZON_SAVE_OPTIONS 406
#define HORIZON_SAVE_MYTHICAL_FLAGS 479

// HZSV v3 bytes 479..482, least significant bit first. Legacy saves
// start clear. Bits 21..31 remain reserved. Phione uses the Dex alone.
enum HorizonMythicalFlag
{
    HORIZON_MYTHICAL_MEW = 0,
    HORIZON_MYTHICAL_CELEBI = 1,
    HORIZON_MYTHICAL_JIRACHI = 2,
    HORIZON_MYTHICAL_DEOXYS = 3,
    HORIZON_MYTHICAL_MANAPHY = 4,
    HORIZON_MYTHICAL_DARKRAI = 5,
    HORIZON_MYTHICAL_SHAYMIN = 6,
    HORIZON_MYTHICAL_ARCEUS = 7,
    HORIZON_MYTHICAL_MEW_UNLOCKED = 8,
    HORIZON_MYTHICAL_CELEBI_UNLOCKED = 9,
    HORIZON_MYTHICAL_JIRACHI_UNLOCKED = 10,
    HORIZON_MYTHICAL_DEOXYS_UNLOCKED = 11,
    HORIZON_MYTHICAL_DARKRAI_UNLOCKED = 12,
    HORIZON_MYTHICAL_SHAYMIN_UNLOCKED = 13,
    HORIZON_MYTHICAL_ARCEUS_UNLOCKED = 14,
    HORIZON_MYTHICAL_DRAGONS_DEN_TAG = 15,
    HORIZON_MYTHICAL_GIOVANNI_TIME_TRAVEL = 16,
    HORIZON_MYTHICAL_SINJOH_CREATION = 17,
    HORIZON_MYTHICAL_SPIKY_EARED_PICHU = 18,
    HORIZON_MYTHICAL_FIGHT_AREA_TAG = 19,
    HORIZON_MYTHICAL_STARK_EPILOGUE = 20,
};
#endif

/* Additional LoadGameSave status for an intact record from another HZSV version. */
#define SAVE_STATUS_HORIZON_UNSUPPORTED_VERSION 3

enum HorizonSaveResult
{
    HORIZON_SAVE_OK = 0,
    HORIZON_SAVE_BAD_MAGIC = -1,
    HORIZON_SAVE_UNSUPPORTED_VERSION = -2,
    HORIZON_SAVE_BAD_LENGTH = -3,
    HORIZON_SAVE_BAD_CRC = -4,
    HORIZON_SAVE_BAD_FIELDS = -5
};

enum HorizonQualification
{
    HORIZON_QUALIFICATION_RED = 0,
    HORIZON_QUALIFICATION_HOENN = 1,
    HORIZON_QUALIFICATION_SINNOH = 2,
    HORIZON_QUALIFICATION_COUNT = 3
};

/* Buffers provide HORIZON_SAVE_BYTES of storage. An invalid region leaves buf untouched. */
void HorizonSave_InitBuffer(u8 *buf, u8 startRegion);
/* A sealed incompatible version is recognized within its own declared envelope. */
int HorizonSave_ValidateBuffer(const u8 *buf);
void HorizonSave_UpdateCrc(u8 *buf);

#if defined(HORIZON_GBA_NATIVE) || defined(HORIZON_HOST_TEST)
void HorizonSave_InitNewGame(u8 startRegion);
/* Call after loading the serialized record. Live writes can leave the CRC dirty. */
int HorizonSave_ValidateLoaded(void);
void HorizonSave_PrepareForCommit(void);
#ifdef HORIZON_M5_WORLD
enum HorizonDifficulty
{
    HORIZON_DIFFICULTY_NORMAL = 0,
    HORIZON_DIFFICULTY_STORY = 1,
    HORIZON_DIFFICULTY_HARD = 2,
    HORIZON_DIFFICULTY_EXPERT = 3
};

u8 HorizonSave_GetDifficulty(void);
bool8 HorizonSave_SetDifficulty(u8 mode);
bool8 HorizonSave_GetFollowerHidden(void);
void HorizonSave_SetFollowerHidden(bool8 hidden);
bool8 HorizonSave_GetMythicalFlag(u8 bit);
bool8 HorizonSave_SetMythicalFlag(u8 bit, bool8 value);

#define HORIZON_ITEM_KANTO 0x1000
#define HORIZON_ITEM_JOHTO 0x1100
#define HORIZON_ITEM_SINNOH 0x1240
#define HORIZON_ITEM_END 0x14C0
#define HORIZON_IS_ITEM_FLAG(id) ((id) >= HORIZON_ITEM_KANTO && (id) < HORIZON_ITEM_END)
bool8 HorizonSave_GetItemFlag(u16 flagId);
bool8 HorizonSave_SetItemFlag(u16 flagId, bool8 value);
#endif
u8 HorizonSave_GetStartRegion(void);
u8 HorizonSave_GetBadges(u8 region);
bool8 HorizonSave_HasBadge(u8 region, u8 badgeIdx);
bool8 HorizonSave_GrantBadge(u8 region, u8 badgeIdx);
bool8 HorizonSave_ClearBadge(u8 region, u8 badgeIdx);
u8 HorizonSave_GetTotalBadges(void);
u8 HorizonSave_GetQualificationMask(void);
bool8 HorizonSave_GrantQualification(u8 qualBit);
u8 HorizonSave_GetQualificationCount(void);
u16 HorizonSave_GetStoryStage(u8 region);
bool8 HorizonSave_SetStoryStage(u8 region, u16 stage);
bool8 HorizonSave_GetFlag(u8 region, u8 bit);
bool8 HorizonSave_SetFlag(u8 region, u8 bit, bool8 value);
#if defined(HORIZON_M3_HUB) && defined(HORIZON_GBA_NATIVE)
u8 HorizonSave_GetHealLocation(u8 region);
void HorizonSave_RecordHealLocation(u8 region, u8 healLocation);
#endif
bool8 HorizonSave_HasReachedTransfer(u8 region, u32 stableId);
bool8 HorizonSave_CanAddReachedTransfer(u8 region, u32 stableId);
bool8 HorizonSave_AddReachedTransfer(u8 region, u32 stableId);
bool8 HorizonSave_GetTrainerDefeated(u8 region, u16 slot);
bool8 HorizonSave_SetTrainerDefeated(u8 region, u16 slot, bool8 value);
bool8 HorizonSave_GetExpShareEnabled(void);
void HorizonSave_SetExpShareEnabled(bool8 enabled);
u8 HorizonSave_GetDaycareCredit(u8 slot);
void HorizonSave_SetDaycareCredit(u8 slot, u8 credit);
u8 HorizonSave_GetBreedingPhase(void);
void HorizonSave_SetBreedingPhase(u8 phase);
u16 HorizonSave_GetFieldActionMask(void);
bool8 HorizonSave_HasFieldAction(u8 actionId);
void HorizonSave_GrantFieldAction(u8 actionId);
#endif

#endif
