#include "horizon_save.h"

#define REGION_START 16u
#define REGION_BYTES 96u
#define TRANSFER_START 36u
#define MAGIC 0x56535A48u

typedef char HorizonSaveSizeABI[(sizeof(HorizonSave) == 512) ? 1 : -1];

static u32 Read16(const u8 *p) { return p[0] | ((u32)p[1] << 8); }
static u32 Read32(const u8 *p) { return Read16(p) | (Read16(p + 2) << 16); }
static void Write16(u8 *p, u32 value) { p[0] = (u8)value; p[1] = (u8)(value >> 8); }
static void Write32(u8 *p, u32 value) { Write16(p, value); Write16(p + 2, value >> 16); }

static u32 Checksum(const HorizonSave *save) {
    u32 crc = 0xFFFFFFFFu;
    u32 i, bit;
    for (i = 0; i < HORIZON_SAVE_BYTES; i++) {
        if (i >= 8 && i < 12) continue;
        crc ^= save->bytes[i];
        for (bit = 0; bit < 8; bit++) crc = (crc >> 1) ^ ((crc & 1) ? 0xEDB88320u : 0);
    }
    return crc ^ 0xFFFFFFFFu;
}

static void Seal(HorizonSave *save) { Write32(save->bytes + 8, Checksum(save)); }
static u32 RegionOffset(u32 region) { return REGION_START + region * REGION_BYTES; }

static BOOL ValidTransfer(u32 region, u32 id, u32 version) {
    u32 map = version == 1 ? id : HorizonMap_ResolveStableId(id);
    return HorizonMap_CanLoad(map) && HorizonMap_IsInRegion(map, region);
}

HorizonSaveResult HorizonSave_Validate(const HorizonSave *save) {
    u32 region, i, j, version;
    if (save == NULL || Read32(save->bytes) != MAGIC) return HORIZON_SAVE_CORRUPT;
    version = Read16(save->bytes + 4);
    if ((version != 1 && version != HORIZON_SAVE_VERSION) || Read16(save->bytes + 6) != HORIZON_SAVE_BYTES) return HORIZON_SAVE_UNSUPPORTED_VERSION;
    if (Read32(save->bytes + 8) != Checksum(save) || save->bytes[12] >= HORIZON_REGION_COUNT || (save->bytes[13] & ~7u) || save->bytes[14] || save->bytes[15]) return HORIZON_SAVE_CORRUPT;
    for (region = 0; region < HORIZON_REGION_COUNT; region++) {
        const u8 *row = save->bytes + RegionOffset(region);
        if ((region <= HORIZON_REGION_KANTO && row[0]) || row[1]) return HORIZON_SAVE_CORRUPT;
        for (i = 68; i < REGION_BYTES; i++) if (row[i]) return HORIZON_SAVE_CORRUPT;
        for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++) {
            u32 id = Read32(row + TRANSFER_START + i * 4);
            if (id == HORIZON_STABLE_ID_INVALID) continue;
            if (!ValidTransfer(region, id, version)) return HORIZON_SAVE_CORRUPT;
            for (j = 0; j < i; j++) if (id == Read32(row + TRANSFER_START + j * 4)) return HORIZON_SAVE_CORRUPT;
        }
    }
    for (i = 400; i < HORIZON_SAVE_BYTES; i++) if (save->bytes[i]) return HORIZON_SAVE_CORRUPT;
    return version == HORIZON_SAVE_VERSION ? HORIZON_SAVE_OK : HORIZON_SAVE_MIGRATED;
}

BOOL HorizonSave_Init(HorizonSave *save, u32 startingRegion) {
    u32 i, region;
    if (save == NULL || startingRegion >= HORIZON_REGION_COUNT) return FALSE;
    for (i = 0; i < HORIZON_SAVE_BYTES; i++) save->bytes[i] = 0;
    Write32(save->bytes, MAGIC);
    Write16(save->bytes + 4, HORIZON_SAVE_VERSION);
    Write16(save->bytes + 6, HORIZON_SAVE_BYTES);
    save->bytes[12] = (u8)startingRegion;
    for (region = 0; region < HORIZON_REGION_COUNT; region++) {
        for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++) Write32(save->bytes + RegionOffset(region) + TRANSFER_START + i * 4, HORIZON_STABLE_ID_INVALID);
    }
    Seal(save);
    return TRUE;
}

HorizonSaveResult HorizonSave_Load(HorizonSave *save) {
    HorizonSaveResult result = HorizonSave_Validate(save);
    u32 region, i;
    HorizonSave upgraded;
    if (result != HORIZON_SAVE_MIGRATED) return result;
    /* Validate the entire old record before a transactional in-memory upgrade. */
    for (i = 0; i < HORIZON_SAVE_BYTES; i++) upgraded.bytes[i] = save->bytes[i];
    for (region = 0; region < HORIZON_REGION_COUNT; region++) {
        for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++) {
            u8 *p = upgraded.bytes + RegionOffset(region) + TRANSFER_START + i * 4;
            u32 map = Read32(p);
            if (map != HORIZON_MAP_INVALID) Write32(p, HorizonMap_GetStableId(map));
        }
    }
    Write16(upgraded.bytes + 4, HORIZON_SAVE_VERSION);
    Seal(&upgraded);
    if (HorizonSave_Validate(&upgraded) != HORIZON_SAVE_OK) return HORIZON_SAVE_CORRUPT;
    for (i = 0; i < HORIZON_SAVE_BYTES; i++) save->bytes[i] = upgraded.bytes[i];
    return HORIZON_SAVE_MIGRATED;
}

u32 HorizonSave_GetStartingRegion(const HorizonSave *save) {
    return HorizonSave_Validate(save) == HORIZON_SAVE_OK ? save->bytes[12] : HORIZON_SAVE_VALUE_INVALID;
}

u32 HorizonSave_GetExtraBadges(const HorizonSave *save, u32 region) {
    if (region < HORIZON_REGION_HOENN || region >= HORIZON_REGION_COUNT || HorizonSave_Validate(save) != HORIZON_SAVE_OK) return HORIZON_SAVE_VALUE_INVALID;
    return save->bytes[RegionOffset(region)];
}

BOOL HorizonSave_GrantExtraBadge(HorizonSave *save, u32 region, u32 badge) {
    if (badge >= 8 || HorizonSave_GetExtraBadges(save, region) == HORIZON_SAVE_VALUE_INVALID) return FALSE;
    save->bytes[RegionOffset(region)] |= 1u << badge;
    Seal(save);
    return TRUE;
}

u32 HorizonSave_GetStoryStage(const HorizonSave *save, u32 region) {
    if (region >= HORIZON_REGION_COUNT || HorizonSave_Validate(save) != HORIZON_SAVE_OK) return HORIZON_SAVE_VALUE_INVALID;
    return Read16(save->bytes + RegionOffset(region) + 2);
}

BOOL HorizonSave_SetStoryStage(HorizonSave *save, u32 region, u32 stage) {
    if (stage > 65535 || HorizonSave_GetStoryStage(save, region) == HORIZON_SAVE_VALUE_INVALID) return FALSE;
    Write16(save->bytes + RegionOffset(region) + 2, stage);
    Seal(save);
    return TRUE;
}

BOOL HorizonSave_TestFlag(const HorizonSave *save, u32 region, u32 flag) {
    if (flag >= HORIZON_SAVE_FLAG_COUNT || HorizonSave_GetStoryStage(save, region) == HORIZON_SAVE_VALUE_INVALID) return FALSE;
    return (save->bytes[RegionOffset(region) + 4 + flag / 8] & (1u << (flag % 8))) != 0;
}

BOOL HorizonSave_SetFlag(HorizonSave *save, u32 region, u32 flag, BOOL value) {
    u8 *p;
    if (flag >= HORIZON_SAVE_FLAG_COUNT || HorizonSave_GetStoryStage(save, region) == HORIZON_SAVE_VALUE_INVALID) return FALSE;
    p = save->bytes + RegionOffset(region) + 4 + flag / 8;
    if (value) *p |= 1u << (flag % 8); else *p &= ~(1u << (flag % 8));
    Seal(save);
    return TRUE;
}

BOOL HorizonSave_SetFlagByte(HorizonSave *save, u32 region, u32 firstFlag, u32 value) {
    if (region >= HORIZON_REGION_COUNT || firstFlag >= HORIZON_SAVE_FLAG_COUNT || firstFlag % 8 || value > 255 || HorizonSave_Validate(save) != HORIZON_SAVE_OK) return FALSE;
    save->bytes[RegionOffset(region) + 4 + firstFlag / 8] = (u8)value;
    Write32(save->bytes + 8, Checksum(save));
    return TRUE;
}

u32 HorizonSave_GetQualifications(const HorizonSave *save) {
    return HorizonSave_Validate(save) == HORIZON_SAVE_OK ? save->bytes[13] : HORIZON_SAVE_VALUE_INVALID;
}

BOOL HorizonSave_GrantQualification(HorizonSave *save, u32 qualification) {
    if (qualification >= HORIZON_QUALIFICATION_COUNT || HorizonSave_Validate(save) != HORIZON_SAVE_OK) return FALSE;
    save->bytes[13] |= 1u << qualification;
    Seal(save);
    return TRUE;
}

BOOL HorizonSave_HasTransfer(const HorizonSave *save, u32 region, u32 stableMapId) {
    u32 i;
    if (region >= HORIZON_REGION_COUNT || HorizonSave_Validate(save) != HORIZON_SAVE_OK || !ValidTransfer(region, stableMapId, HORIZON_SAVE_VERSION)) return FALSE;
    for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++) if (Read32(save->bytes + RegionOffset(region) + TRANSFER_START + i * 4) == stableMapId) return TRUE;
    return FALSE;
}

BOOL HorizonSave_ReachTransfer(HorizonSave *save, u32 region, u32 stableMapId) {
    u32 i;
    if (region >= HORIZON_REGION_COUNT || HorizonSave_Validate(save) != HORIZON_SAVE_OK || !ValidTransfer(region, stableMapId, HORIZON_SAVE_VERSION)) return FALSE;
    if (HorizonSave_HasTransfer(save, region, stableMapId)) return TRUE;
    for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++) {
        u8 *p = save->bytes + RegionOffset(region) + TRANSFER_START + i * 4;
        if (Read32(p) == HORIZON_STABLE_ID_INVALID) { Write32(p, stableMapId); Seal(save); return TRUE; }
    }
    return FALSE;
}

u32 HorizonSave_CountBits(u32 value) {
    u32 count = 0;
    for (; value; value >>= 1) count += value & 1;
    return count;
}
