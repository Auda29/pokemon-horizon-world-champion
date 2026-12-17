#include "horizon_entry.h"

static void Copy(HorizonSave *to, const HorizonSave *from) {
    u32 i;
    for (i = 0; i < HORIZON_SAVE_BYTES; i++) to->bytes[i] = from->bytes[i];
}

static u32 Stable(u32 map) { return HorizonMap_GetStableId(map); }

BOOL HorizonEntry_IsEnabled(const HorizonSave *save) {
    u32 i;
    if (HorizonSave_Validate(save) != HORIZON_SAVE_OK || HorizonSave_GetStartingRegion(save) > HORIZON_REGION_KANTO) return FALSE;
    for (i = 0; i < HORIZON_REGION_COUNT; i++) if (!HorizonSave_TestFlag(save, i, HORIZON_ENTRY_INITIALIZED)) return FALSE;
    return TRUE;
}

BOOL HorizonEntry_IsPalletEnabled(const HorizonSave *save) {
    return HorizonEntry_IsEnabled(save) && HorizonSave_TestFlag(save, HORIZON_REGION_KANTO, HORIZON_ENTRY_PALLET_PROFILE);
}

BOOL HorizonEntry_IsHoennEnabled(const HorizonSave *save) {
    return HorizonEntry_IsEnabled(save) && HorizonSave_TestFlag(save, HORIZON_REGION_HOENN, HORIZON_ENTRY_HOENN_PROFILE);
}

BOOL HorizonEntry_IsSinnohEnabled(const HorizonSave *save) {
    return HorizonEntry_IsEnabled(save) && HorizonSave_TestFlag(save, HORIZON_REGION_SINNOH, HORIZON_ENTRY_SINNOH_PROFILE);
}

BOOL HorizonEntry_InitFresh(HorizonSave *save) {
    HorizonSave pristine;
    u32 i, start = HorizonSave_GetStartingRegion(save);
    if (start > HORIZON_REGION_KANTO || !HorizonSave_Init(&pristine, start)) return FALSE;
    /* Existing progression must be migrated by an explicit, separate tool. */
    for (i = 0; i < HORIZON_SAVE_BYTES; i++) if (save->bytes[i] != pristine.bytes[i]) return FALSE;
    for (i = 0; i < HORIZON_REGION_COUNT; i++) HorizonSave_SetFlag(&pristine, i, HORIZON_ENTRY_INITIALIZED, TRUE);
    HorizonSave_SetFlag(&pristine, start, HORIZON_ENTRY_AUTHORIZED, TRUE);
    HorizonSave_SetFlag(&pristine, HORIZON_REGION_KANTO, HORIZON_ENTRY_PALLET_PROFILE, TRUE);
    HorizonSave_SetFlag(&pristine, HORIZON_REGION_HOENN, HORIZON_ENTRY_HOENN_PROFILE, TRUE);
    HorizonSave_SetFlag(&pristine, HORIZON_REGION_SINNOH, HORIZON_ENTRY_SINNOH_PROFILE, TRUE);
    Copy(save, &pristine);
    return TRUE;
}

BOOL HorizonEntry_IsGuest(const HorizonSave *save, u32 region) {
    return region < HORIZON_REGION_COUNT && HorizonEntry_IsEnabled(save) && HorizonSave_GetStartingRegion(save) != region;
}

u32 HorizonEntry_JohtoDestination(const HorizonSave *save) {
    if (!HorizonEntry_IsEnabled(save)) return HORIZON_ENTRY_NO_MAP;
    return HorizonSave_HasTransfer(save, HORIZON_REGION_JOHTO, Stable(HORIZON_ENTRY_TOWN)) ? HORIZON_ENTRY_TOWN : HORIZON_ENTRY_ROOM;
}

u32 HorizonEntry_ReturnDestination(const HorizonSave *save, u32 region) {
    if (!HorizonEntry_IsEnabled(save)) return HORIZON_ENTRY_NO_MAP;
    if (region == HORIZON_REGION_JOHTO) return HorizonEntry_KantoDestination(save);
    if (region == HORIZON_REGION_KANTO) return HorizonEntry_JohtoDestination(save);
    if (region == HORIZON_REGION_HOENN || region == HORIZON_REGION_SINNOH) return HorizonEntry_RegionalDestination(save, HorizonSave_GetStartingRegion(save));
    return HORIZON_ENTRY_NO_MAP;
}

u32 HorizonEntry_RegionalDestination(const HorizonSave *save, u32 region) {
    if (region == HORIZON_REGION_JOHTO) return HorizonEntry_JohtoDestination(save);
    if (region == HORIZON_REGION_KANTO) return HorizonEntry_KantoDestination(save);
    if (region == HORIZON_REGION_HOENN && HorizonEntry_IsHoennEnabled(save)) {
        return HorizonSave_HasTransfer(save, region, Stable(HORIZON_ENTRY_ROUTE104)) ? HORIZON_ENTRY_ROUTE104 : HORIZON_ENTRY_TRUCK;
    }
    if (region == HORIZON_REGION_SINNOH && HorizonEntry_IsSinnohEnabled(save)) {
        return HorizonSave_HasTransfer(save, region, Stable(HORIZON_ENTRY_ROUTE219)) ? HORIZON_ENTRY_ROUTE219 : HORIZON_ENTRY_SINNOH_ROOM;
    }
    return HORIZON_ENTRY_NO_MAP;
}

u32 HorizonEntry_KantoDestination(const HorizonSave *save) {
    if (!HorizonEntry_IsEnabled(save)) return HORIZON_ENTRY_NO_MAP;
    if (HorizonEntry_IsPalletEnabled(save)) {
        if (HorizonSave_HasTransfer(save, HORIZON_REGION_KANTO, Stable(HORIZON_ENTRY_PALLET_TOWN))) return HORIZON_ENTRY_PALLET_TOWN;
        if (HorizonSave_HasTransfer(save, HORIZON_REGION_KANTO, Stable(HORIZON_ENTRY_PALLET_HOUSE))) return HORIZON_ENTRY_PALLET_HOUSE;
    }
    /* Preserve the already-reached Run6 support return without activating Pallet. */
    if (HorizonSave_HasTransfer(save, HORIZON_REGION_KANTO, Stable(HORIZON_ENTRY_PEER))) return HORIZON_ENTRY_PEER;
    return HorizonEntry_IsPalletEnabled(save) ? HORIZON_ENTRY_PALLET_HOUSE : HORIZON_ENTRY_NO_MAP;
}

BOOL HorizonEntry_Arrive(HorizonSave *save, u32 map) {
    HorizonSave updated;
    u32 region, entry;
    if (!HorizonEntry_IsEnabled(save)) return FALSE;
    if (map == HORIZON_ENTRY_SINNOH_ROOM || map == HORIZON_ENTRY_TWINLEAF_HOST) {
        if (!HorizonEntry_IsSinnohEnabled(save)) return FALSE;
        region = HORIZON_REGION_SINNOH;
        entry = HORIZON_ENTRY_SINNOH_ROOM;
    } else if (map == HORIZON_ENTRY_TRUCK || map == HORIZON_ENTRY_LITTLEROOT_HOST) {
        if (!HorizonEntry_IsHoennEnabled(save)) return FALSE;
        region = HORIZON_REGION_HOENN;
        entry = HORIZON_ENTRY_TRUCK;
    } else if (map == HORIZON_ENTRY_PALLET_HOUSE) {
        if (!HorizonEntry_IsPalletEnabled(save)) return FALSE;
        region = HORIZON_REGION_KANTO;
        entry = HORIZON_ENTRY_PALLET_HOUSE;
    } else if (map == HORIZON_ENTRY_ROOM || map == HORIZON_ENTRY_HOUSE || map == HORIZON_ENTRY_LAB) {
        region = HORIZON_REGION_JOHTO;
        entry = HORIZON_ENTRY_ROOM;
    } else return TRUE;
    if (!HorizonSave_TestFlag(save, region, HORIZON_ENTRY_AUTHORIZED)) return FALSE;
    Copy(&updated, save);
    if (!HorizonSave_ReachTransfer(&updated, region, Stable(entry))) return FALSE;
    HorizonSave_SetFlag(&updated, region, HORIZON_ENTRY_ARRIVED, TRUE);
    Copy(save, &updated);
    return TRUE;
}

BOOL HorizonEntry_DiscoverPier(HorizonSave *save) {
    return HorizonEntry_DiscoverRegionalPier(save, HORIZON_REGION_JOHTO);
}

BOOL HorizonEntry_DiscoverRegionalPier(HorizonSave *save, u32 region) {
    if (region >= HORIZON_REGION_COUNT || !HorizonEntry_IsEnabled(save) ||
        (region == HORIZON_REGION_KANTO && !HorizonEntry_IsPalletEnabled(save)) ||
        (region == HORIZON_REGION_HOENN && (!HorizonEntry_IsHoennEnabled(save) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_PROLOGUE))) ||
        (region == HORIZON_REGION_SINNOH && (!HorizonEntry_IsSinnohEnabled(save) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_PROLOGUE))) ||
        !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_ARRIVED)) return FALSE;
    return HorizonSave_ReachTransfer(save, region, Stable(region == HORIZON_REGION_JOHTO ? HORIZON_ENTRY_TOWN : region == HORIZON_REGION_KANTO ? HORIZON_ENTRY_PALLET_TOWN : region == HORIZON_REGION_HOENN ? HORIZON_ENTRY_ROUTE104 : HORIZON_ENTRY_ROUTE219));
}

static BOOL Service(u32 map) {
    return map == HORIZON_ENTRY_ROOM || map == HORIZON_ENTRY_TOWN || map == HORIZON_ENTRY_PEER ||
        map == HORIZON_ENTRY_PALLET_HOUSE || map == HORIZON_ENTRY_PALLET_TOWN ||
        map == HORIZON_ENTRY_TRUCK || map == HORIZON_ENTRY_ROUTE104 ||
        map == HORIZON_ENTRY_SINNOH_ROOM || map == HORIZON_ENTRY_ROUTE219;
}

HorizonEntryResult HorizonEntry_Check(const HorizonSave *save, u32 badges, u32 source, u32 destination) {
    HorizonSave updated;
    u32 start, sourceRegion = HorizonMap_GetRegion(source), targetRegion = HorizonMap_GetRegion(destination);
    BOOL reached;
    if (!HorizonEntry_IsEnabled(save) || badges > 32) return HORIZON_ENTRY_INVALID;
    if (!HorizonMap_CanLoad(source) || !HorizonMap_CanLoad(destination) || sourceRegion == targetRegion) return HORIZON_ENTRY_INVALID;
    if (!Service(source) || !Service(destination) || sourceRegion >= HORIZON_REGION_COUNT || targetRegion >= HORIZON_REGION_COUNT) return HORIZON_ENTRY_INVALID;
    if ((source == HORIZON_ENTRY_PALLET_HOUSE || source == HORIZON_ENTRY_PALLET_TOWN || destination == HORIZON_ENTRY_PALLET_HOUSE || destination == HORIZON_ENTRY_PALLET_TOWN) && !HorizonEntry_IsPalletEnabled(save)) return HORIZON_ENTRY_INVALID;
    if ((sourceRegion == HORIZON_REGION_HOENN || targetRegion == HORIZON_REGION_HOENN) && !HorizonEntry_IsHoennEnabled(save)) return HORIZON_ENTRY_INVALID;
    if ((sourceRegion == HORIZON_REGION_SINNOH || targetRegion == HORIZON_REGION_SINNOH) && !HorizonEntry_IsSinnohEnabled(save)) return HORIZON_ENTRY_INVALID;
    if (destination != HorizonEntry_RegionalDestination(save, targetRegion)) return HORIZON_ENTRY_INVALID;
    if (!HorizonSave_HasTransfer(save, sourceRegion, Stable(source))) return HORIZON_ENTRY_UNREACHED;
    reached = HorizonSave_HasTransfer(save, targetRegion, Stable(destination));
    /* Return to an already reached service remains possible without the pass. */
    start = HorizonSave_GetStartingRegion(save);
    if (reached && sourceRegion != start) return HORIZON_ENTRY_OK;
    if (badges < 4 || !HorizonSave_TestFlag(save, start, HORIZON_ENTRY_PASS)) return HORIZON_ENTRY_LOCKED;
    if (reached) return HORIZON_ENTRY_OK;
    if (destination != (targetRegion == HORIZON_REGION_JOHTO ? HORIZON_ENTRY_ROOM : targetRegion == HORIZON_REGION_KANTO ? HORIZON_ENTRY_PALLET_HOUSE : targetRegion == HORIZON_REGION_HOENN ? HORIZON_ENTRY_TRUCK : HORIZON_ENTRY_SINNOH_ROOM)) return HORIZON_ENTRY_UNREACHED;
    if (!HorizonSave_TestFlag(save, targetRegion, HORIZON_ENTRY_AUTHORIZED)) return HORIZON_ENTRY_LOCKED;
    Copy(&updated, save);
    return HorizonEntry_Arrive(&updated, destination) ? HORIZON_ENTRY_OK : HORIZON_ENTRY_CAPACITY;
}

HorizonEntryResult HorizonEntry_CheckReturn(const HorizonSave *save, u32 badges, u32 source, u32 destination) {
    if (!HorizonEntry_IsEnabled(save) || !HorizonMap_CanLoad(destination)) return HORIZON_ENTRY_INVALID;
    if (!HorizonSave_HasTransfer(save, HorizonMap_GetRegion(destination), Stable(destination))) return HORIZON_ENTRY_UNREACHED;
    return HorizonEntry_Check(save, badges, source, destination);
}

u32 HorizonEntry_GetChoice(const HorizonSave *save, u32 region) {
    if (region >= HORIZON_REGION_COUNT || !HorizonEntry_IsEnabled(save)) return 0;
    return (HorizonSave_TestFlag(save, region, HORIZON_ENTRY_CHOICE_LOW) ? 1u : 0u) |
        (HorizonSave_TestFlag(save, region, HORIZON_ENTRY_CHOICE_HIGH) ? 2u : 0u);
}

BOOL HorizonEntry_Choose(HorizonSave *save, u32 region, u32 choice) {
    HorizonSave updated;
    u32 previous;
    if (region >= HORIZON_REGION_COUNT || !HorizonEntry_IsEnabled(save) || choice < 1 || choice > 3 || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_ARRIVED)) return FALSE;
    if (region == HORIZON_REGION_HOENN && (!HorizonEntry_IsHoennEnabled(save) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_INTRO))) return FALSE;
    if (region == HORIZON_REGION_SINNOH && (!HorizonEntry_IsSinnohEnabled(save) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_INTRO) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_BARRY_VISITED))) return FALSE;
    previous = HorizonEntry_GetChoice(save, region);
    if (previous) return previous == choice;
    if (HorizonSave_TestFlag(save, region, HORIZON_ENTRY_STARTER)) return FALSE;
    Copy(&updated, save);
    HorizonSave_SetFlag(&updated, region, HORIZON_ENTRY_CHOICE_LOW, (choice & 1) != 0);
    HorizonSave_SetFlag(&updated, region, HORIZON_ENTRY_CHOICE_HIGH, (choice & 2) != 0);
    Copy(save, &updated);
    return TRUE;
}

u32 HorizonEntry_StarterSpecies(const HorizonSave *save, u32 region) {
    static const u16 species[4][3] = {{152, 155, 158}, {1, 4, 7}, {252, 255, 258}, {387, 390, 393}};
    u32 choice = HorizonEntry_GetChoice(save, region);
    return choice ? species[region][choice - 1] : 0;
}

BOOL HorizonEntry_PrepareReceipt(const HorizonSave *save, u32 region, HorizonSave *candidate) {
    if ((!HorizonEntry_IsGuest(save, region) && !(region == HORIZON_REGION_KANTO && HorizonSave_GetStartingRegion(save) == region)) ||
        (region == HORIZON_REGION_KANTO && !HorizonEntry_IsPalletEnabled(save)) || !HorizonEntry_GetChoice(save, region) ||
        (region == HORIZON_REGION_HOENN && !HorizonEntry_IsHoennEnabled(save)) ||
        (region == HORIZON_REGION_SINNOH && !HorizonEntry_IsSinnohEnabled(save)) ||
        !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_INTRO) || HorizonSave_TestFlag(save, region, HORIZON_ENTRY_STARTER)) return FALSE;
    Copy(candidate, save);
    return HorizonSave_SetFlag(candidate, region, HORIZON_ENTRY_STARTER, TRUE);
}

BOOL HorizonEntry_CompletePrologue(HorizonSave *save, u32 region) {
    if (!HorizonEntry_IsEnabled(save) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_STARTER)) return FALSE;
    if (region == HORIZON_REGION_HOENN && (!HorizonEntry_IsHoennEnabled(save) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_BIRCH_RESCUED))) return FALSE;
    if (region == HORIZON_REGION_SINNOH && (!HorizonEntry_IsSinnohEnabled(save) || !HorizonSave_TestFlag(save, region, HORIZON_ENTRY_BARRY_BATTLED))) return FALSE;
    return HorizonSave_SetFlag(save, region, HORIZON_ENTRY_PROLOGUE, TRUE);
}

BOOL HorizonEntry_FinishTruck(HorizonSave *save) {
    return HorizonEntry_IsHoennEnabled(save) && HorizonSave_TestFlag(save, HORIZON_REGION_HOENN, HORIZON_ENTRY_ARRIVED) &&
        HorizonSave_SetFlag(save, HORIZON_REGION_HOENN, HORIZON_ENTRY_TRUCK_FINISHED, TRUE);
}

BOOL HorizonEntry_RescueBirch(HorizonSave *save) {
    return HorizonEntry_IsHoennEnabled(save) && HorizonSave_TestFlag(save, HORIZON_REGION_HOENN, HORIZON_ENTRY_STARTER) &&
        HorizonSave_SetFlag(save, HORIZON_REGION_HOENN, HORIZON_ENTRY_BIRCH_RESCUED, TRUE);
}

/* Each milestone is local to Sinnoh and follows its explicitly saved prerequisite. */
BOOL HorizonEntry_AdvanceSinnoh(HorizonSave *save, u32 milestone) {
    u32 prerequisite;
    if (!HorizonEntry_IsSinnohEnabled(save)) return FALSE;
    if (milestone == HORIZON_ENTRY_TV_WATCHED) prerequisite = HORIZON_ENTRY_ARRIVED;
    else if (milestone == HORIZON_ENTRY_BARRY_VISITED) prerequisite = HORIZON_ENTRY_TV_WATCHED;
    else if (milestone == HORIZON_ENTRY_BARRY_BATTLED) prerequisite = HORIZON_ENTRY_STARTER;
    else return FALSE;
    return HorizonSave_TestFlag(save, HORIZON_REGION_SINNOH, prerequisite) && HorizonSave_SetFlag(save, HORIZON_REGION_SINNOH, milestone, TRUE);
}

u32 HorizonEntry_BarryTrainer(const HorizonSave *save) {
    u32 choice = HorizonEntry_GetChoice(save, HORIZON_REGION_SINNOH);
    return HorizonEntry_IsSinnohEnabled(save) && choice ? HORIZON_ENTRY_BARRY_FIRST_TRAINER + choice - 1 : HORIZON_ENTRY_NO_MAP;
}
