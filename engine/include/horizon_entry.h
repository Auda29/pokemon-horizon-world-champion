#ifndef HORIZON_ENTRY_H
#define HORIZON_ENTRY_H

#include "horizon_save.h"

#define HORIZON_ENTRY_AUTHORIZED 224u
#define HORIZON_ENTRY_ARRIVED 225u
#define HORIZON_ENTRY_INTRO 226u
#define HORIZON_ENTRY_STARTER 227u
#define HORIZON_ENTRY_PROLOGUE 228u
#define HORIZON_ENTRY_CHOICE_LOW 229u
#define HORIZON_ENTRY_CHOICE_HIGH 230u
#define HORIZON_ENTRY_INITIALIZED 231u
#define HORIZON_ENTRY_PALLET_PROFILE 232u
#define HORIZON_ENTRY_HOENN_PROFILE 232u
#define HORIZON_ENTRY_TRUCK_FINISHED 233u
#define HORIZON_ENTRY_BIRCH_RESCUED 234u
#define HORIZON_ENTRY_SINNOH_PROFILE 232u
#define HORIZON_ENTRY_TV_WATCHED 233u
#define HORIZON_ENTRY_BARRY_VISITED 234u
#define HORIZON_ENTRY_BARRY_BATTLED 235u
#define HORIZON_ENTRY_SINNOH_ROOM 552u
#define HORIZON_ENTRY_TWINLEAF_HOST 553u
#define HORIZON_ENTRY_TWINLEAF 554u
#define HORIZON_ENTRY_ROUTE201 555u
#define HORIZON_ENTRY_SANDGEM 556u
#define HORIZON_ENTRY_ROWAN_LAB 557u
#define HORIZON_ENTRY_ROUTE219 558u
#define HORIZON_ENTRY_SINNOH_SPAWN 33u
#define HORIZON_ENTRY_BARRY_FIRST_TRAINER 738u
#define HORIZON_ENTRY_PASS 248u
#define HORIZON_ENTRY_ROOM 64u
#define HORIZON_ENTRY_HOUSE 63u
#define HORIZON_ENTRY_TOWN 60u
#define HORIZON_ENTRY_LAB 61u
#define HORIZON_ENTRY_PEER 501u
#define HORIZON_ENTRY_PALLET_HOUSE 542u
#define HORIZON_ENTRY_PALLET_TOWN 49u
#define HORIZON_ENTRY_OAK_LAB 505u
#define HORIZON_ENTRY_PALLET_SPAWN 31u
#define HORIZON_ENTRY_TRUCK 543u
#define HORIZON_ENTRY_LITTLEROOT_HOST 544u
#define HORIZON_ENTRY_LITTLEROOT 545u
#define HORIZON_ENTRY_ROUTE101 546u
#define HORIZON_ENTRY_OLDALE 547u
#define HORIZON_ENTRY_ROUTE102 548u
#define HORIZON_ENTRY_PETALBURG 549u
#define HORIZON_ENTRY_ROUTE104 550u
#define HORIZON_ENTRY_BIRCH_LAB 551u
#define HORIZON_ENTRY_HOENN_SPAWN 32u
#define HORIZON_ENTRY_NO_MAP 0xFFFFFFFFu

typedef enum HorizonEntryResult {
    HORIZON_ENTRY_OK = 0,
    HORIZON_ENTRY_INVALID = 1,
    HORIZON_ENTRY_LOCKED = 2,
    HORIZON_ENTRY_UNREACHED = 3,
    HORIZON_ENTRY_CAPACITY = 4
} HorizonEntryResult;

BOOL HorizonEntry_IsEnabled(const HorizonSave *save);
BOOL HorizonEntry_IsPalletEnabled(const HorizonSave *save);
BOOL HorizonEntry_IsHoennEnabled(const HorizonSave *save);
BOOL HorizonEntry_IsSinnohEnabled(const HorizonSave *save);
BOOL HorizonEntry_AdvanceSinnoh(HorizonSave *save, u32 milestone);
u32 HorizonEntry_BarryTrainer(const HorizonSave *save);
u32 HorizonEntry_RegionalDestination(const HorizonSave *save, u32 region);
BOOL HorizonEntry_FinishTruck(HorizonSave *save);
BOOL HorizonEntry_RescueBirch(HorizonSave *save);
/* Called only by fresh-game initialization, never by Continue or ordinary load. */
BOOL HorizonEntry_InitFresh(HorizonSave *save);
BOOL HorizonEntry_IsGuest(const HorizonSave *save, u32 region);
HorizonEntryResult HorizonEntry_Check(const HorizonSave *save, u32 badges, u32 source, u32 destination);
HorizonEntryResult HorizonEntry_CheckReturn(const HorizonSave *save, u32 badges, u32 source, u32 destination);
BOOL HorizonEntry_Arrive(HorizonSave *save, u32 map);
BOOL HorizonEntry_DiscoverPier(HorizonSave *save);
BOOL HorizonEntry_DiscoverRegionalPier(HorizonSave *save, u32 region);
u32 HorizonEntry_ReturnDestination(const HorizonSave *save, u32 region);
u32 HorizonEntry_JohtoDestination(const HorizonSave *save);
u32 HorizonEntry_KantoDestination(const HorizonSave *save);
u32 HorizonEntry_GetChoice(const HorizonSave *save, u32 region);
BOOL HorizonEntry_Choose(HorizonSave *save, u32 region, u32 choice);
u32 HorizonEntry_StarterSpecies(const HorizonSave *save, u32 region);
/* Prepare a receipt before insertion; commit the prepared copy only on success. */
BOOL HorizonEntry_PrepareReceipt(const HorizonSave *save, u32 region, HorizonSave *candidate);
BOOL HorizonEntry_CompletePrologue(HorizonSave *save, u32 region);

#endif
