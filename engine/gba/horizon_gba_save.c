#include <string.h>
#include "horizon_gba_save.h"

#if defined(HORIZON_M3_HUB) && defined(HORIZON_GBA_NATIVE)
#include "heal_location.h"
#ifdef HORIZON_M5_WORLD
#include "constants/heal_locations.h"
#include "horizon_gba_m5.h"
#include "constants/maps.h"
#include "constants/layouts.h"

// Continue reads geometry from the linked MapHeaders. Pin the same layout
// indices used by the two offline save inspectors.
_Static_assert(MAP_JOHTO_SINJOH_RUINS_EXTERIOR == 0x4E5A && LAYOUT_JOHTO_SINJOH_RUINS_EXTERIOR == 1436,
               "Sinjoh exterior save binding moved");
_Static_assert(MAP_JOHTO_SINJOH_RUINS_MYSTRI_STAGE == 0x4E5B && LAYOUT_JOHTO_SINJOH_RUINS_MYSTRI_STAGE == 1437,
               "Mystri Stage save binding moved");

static u8 LiveHealLocation(u8 region, u8 heal)
{
    // FRLG Indigo has a constant but no linked map. Viridian is the
    // nearest Kanto Center on the Indigo approach.
    if (region == HORIZON_REGION_KANTO && heal == HEAL_LOCATION_INDIGO_PLATEAU)
        return HEAL_LOCATION_KANTO_VIRIDIAN_CITY;
    return heal;
}
#endif
#endif

#define MAGIC 0x56535A48u
#define VERSION_OFFSET 4
#define LENGTH_OFFSET 6
#define CRC_OFFSET 8
#define START_REGION_OFFSET 12
#define QUALIFICATIONS_OFFSET 13
#define EPOCH_OFFSET 14
#define CONTENT_EPOCH 1
#define REGION_START 16
#define REGION_BYTES 96
#define STORY_STAGE_OFFSET 2
#define STORY_FLAGS_OFFSET 4
#define TRANSFER_OFFSET 36
#if defined(HORIZON_M3_HUB) && defined(HORIZON_GBA_NATIVE)
#define REGION_HEAL_LOCATION_OFFSET 68
#define REGION_RESERVED_OFFSET 69
#else
#define REGION_RESERVED_OFFSET 68
#endif
#define EXP_SHARE_OFFSET 400
#define DAYCARE_CREDIT_OFFSET 401
#define BREEDING_PHASE_OFFSET 403
#define FIELD_ACTION_OFFSET 404
#define FIELD_ACTION_COUNT 11
#define GLOBAL_RESERVED_OFFSET 406
#ifdef HORIZON_M5_WORLD
// v3 byte 68 remains the heal location even for host builds without a heal table.
#define ITEM_REGION_START 69
#define ITEM_REGION_BYTES (REGION_BYTES - ITEM_REGION_START)
#define ITEM_KANTO_OVERFLOW 408
#define ITEM_JOHTO_OVERFLOW 413
#define ITEM_SINNOH_OVERFLOW 426
#define DIFFICULTY_MASK 3u
#define FOLLOWER_HIDDEN_BIT 2
#define OPTIONS_MASK (DIFFICULTY_MASK | (1u << FOLLOWER_HIDDEN_BIT))
#endif
#define TRAINER_START 512
#define TRAINER_REGION_BYTES (HORIZON_SAVE_TRAINER_SLOTS_PER_REGION / 8)

_Static_assert(REGION_START + HORIZON_REGION_COUNT * REGION_BYTES == EXP_SHARE_OFFSET, "HZSV region layout");
_Static_assert(TRAINER_START + HORIZON_REGION_COUNT * TRAINER_REGION_BYTES == HORIZON_SAVE_BYTES, "HZSV trainer layout");

#ifdef HORIZON_GBA_NATIVE
_Static_assert(sizeof(struct SaveBlock1) <= 15872, "SaveBlock1 must fit in four FLASH1M sectors");
_Static_assert(sizeof(gSaveBlock1Ptr->horizonSave) == HORIZON_SAVE_BYTES, "HZSV storage size");
#endif

static u16 Read16(const u8 *bytes)
{
    return bytes[0] | ((u16)bytes[1] << 8);
}

static u32 Read32(const u8 *bytes)
{
    return Read16(bytes) | ((u32)Read16(bytes + 2) << 16);
}

static void Write16(u8 *bytes, u16 value)
{
    bytes[0] = (u8)value;
    bytes[1] = value >> 8;
}

static void Write32(u8 *bytes, u32 value)
{
    Write16(bytes, (u16)value);
    Write16(bytes + 2, value >> 16);
}

static u32 Checksum(const u8 *buf, u16 length)
{
    u32 crc = 0xFFFFFFFFu;
    unsigned int i, bit;

    for (i = 0; i < length; i++)
    {
        if (i >= CRC_OFFSET && i < START_REGION_OFFSET)
            continue;
        crc ^= buf[i];
        for (bit = 0; bit < 8; bit++)
            crc = (crc >> 1) ^ ((crc & 1u) ? 0xEDB88320u : 0);
    }
    return crc ^ 0xFFFFFFFFu;
}

static unsigned int RegionOffset(u8 region)
{
    return REGION_START + region * REGION_BYTES;
}

#if defined(HORIZON_M3_HUB) && defined(HORIZON_GBA_NATIVE)
static bool8 IsHealLocationInRegion(u8 region, u8 healLocation)
{
#ifdef HORIZON_M5_WORLD
    healLocation = LiveHealLocation(region, healLocation);
#endif
    const struct HealLocation *heal = GetHealLocation(healLocation);
#ifdef HORIZON_M5_WORLD
    if (heal == NULL || !HorizonM5_MapExists(heal->mapGroup, heal->mapNum))
        return FALSE;
#endif
    return heal != NULL && HorizonWorld_GetRegionForMap(heal->mapGroup, heal->mapNum) == region;
}
#endif

static bool8 IsTransferInRegion(u8 region, u32 stableId)
{
    u8 resolvedRegion;
    return HorizonWorld_ResolveStableId(stableId, NULL, NULL, &resolvedRegion) && resolvedRegion == region;
}

void HorizonSave_InitBuffer(u8 *buf, u8 startRegion)
{
    u8 region;

    if (buf == NULL || startRegion >= HORIZON_REGION_COUNT)
        return;
    memset(buf, 0, HORIZON_SAVE_BYTES);
    Write32(buf, MAGIC);
    Write16(buf + VERSION_OFFSET, HORIZON_SAVE_VERSION);
    Write16(buf + LENGTH_OFFSET, HORIZON_SAVE_BYTES);
    buf[START_REGION_OFFSET] = startRegion;
    Write16(buf + EPOCH_OFFSET, CONTENT_EPOCH);
    for (region = 0; region < HORIZON_REGION_COUNT; region++)
        memset(buf + RegionOffset(region) + TRANSFER_OFFSET, 0xFF, HORIZON_SAVE_TRANSFER_COUNT * 4);
    HorizonSave_UpdateCrc(buf);
}

int HorizonSave_ValidateBuffer(const u8 *buf)
{
    unsigned int i, j;
    u16 version, length;
    u8 region;

    if (buf == NULL || Read32(buf) != MAGIC)
        return HORIZON_SAVE_BAD_MAGIC;
    version = Read16(buf + VERSION_OFFSET);
    length = Read16(buf + LENGTH_OFFSET);
    if (length < REGION_START || length > HORIZON_SAVE_BYTES || length % 4 != 0
        || (version == HORIZON_SAVE_VERSION && length != HORIZON_SAVE_BYTES))
        return HORIZON_SAVE_BAD_LENGTH;
    if (Read32(buf + CRC_OFFSET) != Checksum(buf, length))
        return HORIZON_SAVE_BAD_CRC;
    if (version != HORIZON_SAVE_VERSION)
        return HORIZON_SAVE_UNSUPPORTED_VERSION;

    if (buf[START_REGION_OFFSET] >= HORIZON_REGION_COUNT
        || buf[QUALIFICATIONS_OFFSET] >= (1u << HORIZON_QUALIFICATION_COUNT)
        || Read16(buf + EPOCH_OFFSET) != CONTENT_EPOCH
        || buf[EXP_SHARE_OFFSET] > 1
        || Read16(buf + FIELD_ACTION_OFFSET) >= (1u << FIELD_ACTION_COUNT))
        return HORIZON_SAVE_BAD_FIELDS;

    for (region = 0; region < HORIZON_REGION_COUNT; region++)
    {
        const u8 *row = buf + RegionOffset(region);
        if (row[1] != 0)
            return HORIZON_SAVE_BAD_FIELDS;
#if defined(HORIZON_M3_HUB) && defined(HORIZON_GBA_NATIVE)
        if (row[REGION_HEAL_LOCATION_OFFSET] != 0
            && !IsHealLocationInRegion(region, row[REGION_HEAL_LOCATION_OFFSET]))
            return HORIZON_SAVE_BAD_FIELDS;
#endif
        for (i = REGION_RESERVED_OFFSET; i < REGION_BYTES; i++)
        {
#ifdef HORIZON_M5_WORLD
            if (region != HORIZON_REGION_HOENN && i >= ITEM_REGION_START)
                break;
#endif
            if (row[i] != 0)
                return HORIZON_SAVE_BAD_FIELDS;
        }
        for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++)
        {
            u32 stableId = Read32(row + TRANSFER_OFFSET + 4 * i);
            if (stableId == HORIZON_STABLE_ID_INVALID)
                continue;
            if (!IsTransferInRegion(region, stableId))
                return HORIZON_SAVE_BAD_FIELDS;
            for (j = 0; j < i; j++)
                if (stableId == Read32(row + TRANSFER_OFFSET + 4 * j))
                    return HORIZON_SAVE_BAD_FIELDS;
        }
    }
    for (i = GLOBAL_RESERVED_OFFSET; i < TRAINER_START; i++)
    {
#ifdef HORIZON_M5_WORLD
        if (i == HORIZON_SAVE_OPTIONS && !(buf[i] & ~OPTIONS_MASK))
            continue;
        if (i >= ITEM_KANTO_OVERFLOW && i < HORIZON_SAVE_MYTHICAL_FLAGS + sizeof(u32))
            continue;
#endif
        if (buf[i] != 0)
            return HORIZON_SAVE_BAD_FIELDS;
    }
    return HORIZON_SAVE_OK;
}

void HorizonSave_UpdateCrc(u8 *buf)
{
    Write32(buf + CRC_OFFSET, Checksum(buf, HORIZON_SAVE_BYTES));
}

#if defined(HORIZON_GBA_NATIVE) || defined(HORIZON_HOST_TEST)
static bool8 sDirty;

#ifndef HORIZON_GBA_NATIVE
static u8 sHostSave[HORIZON_SAVE_BYTES];
#endif

static u8 *LiveBuffer(void)
{
#ifdef HORIZON_GBA_NATIVE
    return gSaveBlock1Ptr->horizonSave;
#else
    return sHostSave;
#endif
}

static void StoreByte(u8 *byte, u8 value)
{
    if (*byte != value)
    {
        *byte = value;
        sDirty = 1;
    }
}

static void Store16(u8 *bytes, u16 value)
{
    StoreByte(bytes, (u8)value);
    StoreByte(bytes + 1, value >> 8);
}

static bool8 GetBit(const u8 *bytes, u16 bit)
{
    return (bytes[bit / 8] & (1u << (bit % 8))) != 0;
}

static void StoreBit(u8 *bytes, u16 bit, bool8 value)
{
    u8 *byte = &bytes[bit / 8];
    u8 mask = 1u << (bit % 8);
    StoreByte(byte, value ? *byte | mask : *byte & ~mask);
}

#ifdef HORIZON_M5_WORLD
u8 HorizonSave_GetDifficulty(void)
{
    return LiveBuffer()[HORIZON_SAVE_OPTIONS] & DIFFICULTY_MASK;
}

bool8 HorizonSave_SetDifficulty(u8 mode)
{
    u8 *options = LiveBuffer() + HORIZON_SAVE_OPTIONS;
    if (mode > HORIZON_DIFFICULTY_EXPERT)
        return 0;
    StoreByte(options, (*options & ~DIFFICULTY_MASK) | mode);
    return 1;
}

bool8 HorizonSave_GetFollowerHidden(void)
{
    return GetBit(LiveBuffer() + HORIZON_SAVE_OPTIONS, FOLLOWER_HIDDEN_BIT);
}

void HorizonSave_SetFollowerHidden(bool8 hidden)
{
    StoreBit(LiveBuffer() + HORIZON_SAVE_OPTIONS, FOLLOWER_HIDDEN_BIT, hidden);
}

bool8 HorizonSave_GetMythicalFlag(u8 bit)
{
    return bit < 32 && GetBit(LiveBuffer() + HORIZON_SAVE_MYTHICAL_FLAGS, bit);
}

bool8 HorizonSave_SetMythicalFlag(u8 bit, bool8 value)
{
    if (bit >= 32)
        return 0;
    StoreBit(LiveBuffer() + HORIZON_SAVE_MYTHICAL_FLAGS, bit, value);
    return 1;
}

// Each bank starts with 216 regional bits. Its tail is contiguous in the
// global reserve. Neither part may be exposed through GetFlagPointer.
static u8 *ItemByte(u16 id)
{
    u8 region;
    u16 overflow, index;
    if (!HORIZON_IS_ITEM_FLAG(id))
        return NULL;
    if (id < HORIZON_ITEM_JOHTO)
    {
        region = HORIZON_REGION_KANTO;
        index = (id - HORIZON_ITEM_KANTO) / 8;
        overflow = ITEM_KANTO_OVERFLOW;
    }
    else if (id < HORIZON_ITEM_SINNOH)
    {
        region = HORIZON_REGION_JOHTO;
        index = (id - HORIZON_ITEM_JOHTO) / 8;
        overflow = ITEM_JOHTO_OVERFLOW;
    }
    else
    {
        region = HORIZON_REGION_SINNOH;
        index = (id - HORIZON_ITEM_SINNOH) / 8;
        overflow = ITEM_SINNOH_OVERFLOW;
    }
    if (index < ITEM_REGION_BYTES)
        return LiveBuffer() + RegionOffset(region) + ITEM_REGION_START + index;
    return LiveBuffer() + overflow + index - ITEM_REGION_BYTES;
}

bool8 HorizonSave_GetItemFlag(u16 flagId)
{
    const u8 *byte = ItemByte(flagId);
    return byte != NULL && GetBit(byte, flagId & 7);
}

bool8 HorizonSave_SetItemFlag(u16 flagId, bool8 value)
{
    u8 *byte = ItemByte(flagId);
    if (byte == NULL)
        return 0;
    StoreBit(byte, flagId & 7, value);
    return 1;
}
#endif

static u8 CountBits(u8 value)
{
    u8 count = 0;
    for (; value != 0; value >>= 1)
        count += value & 1;
    return count;
}

void HorizonSave_InitNewGame(u8 startRegion)
{
    if (startRegion < HORIZON_REGION_COUNT)
    {
        HorizonSave_InitBuffer(LiveBuffer(), startRegion);
        sDirty = 0;
    }
}

int HorizonSave_ValidateLoaded(void)
{
    int result = HorizonSave_ValidateBuffer(LiveBuffer());
    if (result == HORIZON_SAVE_OK)
        sDirty = 0;
    return result;
}

void HorizonSave_PrepareForCommit(void)
{
    if (sDirty)
    {
        HorizonSave_UpdateCrc(LiveBuffer());
        sDirty = 0;
    }
}

u8 HorizonSave_GetStartRegion(void)
{
    const u8 *buf = LiveBuffer();
    if (Read32(buf) != MAGIC || buf[START_REGION_OFFSET] >= HORIZON_REGION_COUNT)
        return HORIZON_REGION_INVALID;
    return buf[START_REGION_OFFSET];
}

u8 HorizonSave_GetBadges(u8 region)
{
    return region < HORIZON_REGION_COUNT ? LiveBuffer()[RegionOffset(region)] : 0;
}

bool8 HorizonSave_HasBadge(u8 region, u8 badgeIdx)
{
    return badgeIdx < 8 && (HorizonSave_GetBadges(region) & (1u << badgeIdx)) != 0;
}

bool8 HorizonSave_GrantBadge(u8 region, u8 badgeIdx)
{
    if (region >= HORIZON_REGION_COUNT || badgeIdx >= 8)
        return 0;
    StoreBit(LiveBuffer() + RegionOffset(region), badgeIdx, 1);
    return 1;
}

bool8 HorizonSave_ClearBadge(u8 region, u8 badgeIdx)
{
    if (region >= HORIZON_REGION_COUNT || badgeIdx >= 8)
        return 0;
    StoreBit(LiveBuffer() + RegionOffset(region), badgeIdx, 0);
    return 1;
}

u8 HorizonSave_GetTotalBadges(void)
{
    u8 count = 0;
    u8 region;
    for (region = 0; region < HORIZON_REGION_COUNT; region++)
        count += CountBits(HorizonSave_GetBadges(region));
    return count;
}

u8 HorizonSave_GetQualificationMask(void)
{
    return LiveBuffer()[QUALIFICATIONS_OFFSET];
}

bool8 HorizonSave_GrantQualification(u8 qualBit)
{
    if (qualBit >= HORIZON_QUALIFICATION_COUNT)
        return 0;
    StoreBit(LiveBuffer() + QUALIFICATIONS_OFFSET, qualBit, 1);
    return 1;
}

u8 HorizonSave_GetQualificationCount(void)
{
    return CountBits(HorizonSave_GetQualificationMask());
}

u16 HorizonSave_GetStoryStage(u8 region)
{
    return region < HORIZON_REGION_COUNT ? Read16(LiveBuffer() + RegionOffset(region) + STORY_STAGE_OFFSET) : 0;
}

bool8 HorizonSave_SetStoryStage(u8 region, u16 stage)
{
    if (region >= HORIZON_REGION_COUNT)
        return 0;
    Store16(LiveBuffer() + RegionOffset(region) + STORY_STAGE_OFFSET, stage);
    return 1;
}

bool8 HorizonSave_GetFlag(u8 region, u8 bit)
{
    return region < HORIZON_REGION_COUNT && GetBit(LiveBuffer() + RegionOffset(region) + STORY_FLAGS_OFFSET, bit);
}

bool8 HorizonSave_SetFlag(u8 region, u8 bit, bool8 value)
{
    if (region >= HORIZON_REGION_COUNT)
        return 0;
    StoreBit(LiveBuffer() + RegionOffset(region) + STORY_FLAGS_OFFSET, bit, value);
    return 1;
}

#if defined(HORIZON_M3_HUB) && defined(HORIZON_GBA_NATIVE)
u8 HorizonSave_GetHealLocation(u8 region)
{
    u8 heal = region < HORIZON_REGION_COUNT ? LiveBuffer()[RegionOffset(region) + REGION_HEAL_LOCATION_OFFSET] : 0;
#ifdef HORIZON_M5_WORLD
    heal = LiveHealLocation(region, heal);
    if (heal && !IsHealLocationInRegion(region, heal))
        return 0;
#endif
    return heal;
}

void HorizonSave_RecordHealLocation(u8 region, u8 healLocation)
{
#ifdef HORIZON_M5_WORLD
    healLocation = LiveHealLocation(region, healLocation);
#endif
    if (region < HORIZON_REGION_COUNT && IsHealLocationInRegion(region, healLocation))
        StoreByte(LiveBuffer() + RegionOffset(region) + REGION_HEAL_LOCATION_OFFSET, healLocation);
}
#endif

bool8 HorizonSave_HasReachedTransfer(u8 region, u32 stableId)
{
    const u8 *row;
    unsigned int i;

    if (region >= HORIZON_REGION_COUNT || stableId == HORIZON_STABLE_ID_INVALID)
        return 0;
    row = LiveBuffer() + RegionOffset(region) + TRANSFER_OFFSET;
    for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++)
        if (Read32(row + i * 4) == stableId)
            return 1;
    return 0;
}

static u8 *FindTransferSlot(u8 region, u32 stableId)
{
    u8 *row, *available = NULL;
    unsigned int i;

    if (region >= HORIZON_REGION_COUNT || !IsTransferInRegion(region, stableId))
        return NULL;
    row = LiveBuffer() + RegionOffset(region) + TRANSFER_OFFSET;
    for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++)
    {
        u8 *slot = row + 4 * i;
        u32 currentId = Read32(slot);
        if (currentId == stableId)
            return slot;
        if (currentId == HORIZON_STABLE_ID_INVALID && available == NULL)
            available = slot;
    }
    return available;
}

bool8 HorizonSave_CanAddReachedTransfer(u8 region, u32 stableId)
{
    return FindTransferSlot(region, stableId) != NULL;
}

bool8 HorizonSave_AddReachedTransfer(u8 region, u32 stableId)
{
    u8 *slot = FindTransferSlot(region, stableId);
    if (slot == NULL)
        return 0;
    if (Read32(slot) != stableId)
    {
        Write32(slot, stableId);
        sDirty = 1;
    }
    return 1;
}

static u8 *TrainerBank(u8 region)
{
    return LiveBuffer() + TRAINER_START + region * TRAINER_REGION_BYTES;
}

bool8 HorizonSave_GetTrainerDefeated(u8 region, u16 slot)
{
    return region < HORIZON_REGION_COUNT && slot < HORIZON_SAVE_TRAINER_SLOTS_PER_REGION
        && GetBit(TrainerBank(region), slot);
}

bool8 HorizonSave_SetTrainerDefeated(u8 region, u16 slot, bool8 value)
{
    if (region >= HORIZON_REGION_COUNT || slot >= HORIZON_SAVE_TRAINER_SLOTS_PER_REGION)
        return 0;
    StoreBit(TrainerBank(region), slot, value);
    return 1;
}

bool8 HorizonSave_GetExpShareEnabled(void)
{
    return LiveBuffer()[EXP_SHARE_OFFSET] != 0;
}

void HorizonSave_SetExpShareEnabled(bool8 enabled)
{
    StoreByte(LiveBuffer() + EXP_SHARE_OFFSET, enabled != 0);
}

u8 HorizonSave_GetDaycareCredit(u8 slot)
{
    return slot < 2 ? LiveBuffer()[DAYCARE_CREDIT_OFFSET + slot] : 0;
}

void HorizonSave_SetDaycareCredit(u8 slot, u8 credit)
{
    if (slot < 2)
        StoreByte(LiveBuffer() + DAYCARE_CREDIT_OFFSET + slot, credit);
}

u8 HorizonSave_GetBreedingPhase(void)
{
    return LiveBuffer()[BREEDING_PHASE_OFFSET];
}

void HorizonSave_SetBreedingPhase(u8 phase)
{
    StoreByte(LiveBuffer() + BREEDING_PHASE_OFFSET, phase);
}

u16 HorizonSave_GetFieldActionMask(void)
{
    return Read16(LiveBuffer() + FIELD_ACTION_OFFSET);
}

bool8 HorizonSave_HasFieldAction(u8 actionId)
{
    return actionId < FIELD_ACTION_COUNT && GetBit(LiveBuffer() + FIELD_ACTION_OFFSET, actionId);
}

void HorizonSave_GrantFieldAction(u8 actionId)
{
    if (actionId < FIELD_ACTION_COUNT)
        StoreBit(LiveBuffer() + FIELD_ACTION_OFFSET, actionId, 1);
}
#endif
