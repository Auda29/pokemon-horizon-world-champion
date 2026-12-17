#ifndef HORIZON_GBA_ENTRY_H
#define HORIZON_GBA_ENTRY_H

#define HORIZON_ENTRY_STARTER 227
#define HORIZON_ENTRY_PROLOGUE 228

#ifndef HORIZON_M2B_SCRIPT_CONSTANTS_ONLY
#include "horizon_gba_save.h"

#ifdef HORIZON_M4_HOENN
#define HORIZON_MAP_HOENN_SLATEPORT_HARBOR 0x0909
#endif
#ifdef HORIZON_M4_JOHTO_MAPS
#define HORIZON_MAP_JOHTO_OLIVINE_HARBOR 0x4B68
#endif

enum HorizonEntryFlag
{
    HORIZON_ENTRY_AUTHORIZED = 224,
    HORIZON_ENTRY_ARRIVED = 225,
    HORIZON_ENTRY_INTRO = 226,
    HORIZON_ENTRY_CHOICE_LOW = 229,
    HORIZON_ENTRY_CHOICE_HIGH = 230,
    HORIZON_ENTRY_INITIALIZED = 231,
    HORIZON_ENTRY_TRUCK_FINISHED = 233,
    HORIZON_ENTRY_BIRCH_RESCUED = 234,
    HORIZON_ENTRY_TV_WATCHED = 233,
    HORIZON_ENTRY_BARRY_VISITED = 234,
    HORIZON_ENTRY_BARRY_BATTLED = 235,
    HORIZON_ENTRY_PASS = 248
};

enum HorizonEntryResult
{
    HORIZON_ENTRY_OK,
    HORIZON_ENTRY_INVALID,
    HORIZON_ENTRY_LOCKED,
    HORIZON_ENTRY_UNREACHED,
    HORIZON_ENTRY_CAPACITY
};

/* Initialize immediately after HorizonSave_InitNewGame. */
bool8 HorizonEntry_InitFresh(void);
bool8 HorizonEntry_IsEnabled(void);
bool8 HorizonEntry_IsGuest(u8 region);

/* Maps are packed IDs. Only call Arrive and DiscoverPier at the corresponding
 * in-game arrival or pier event, after a successful transition. */
u16 HorizonEntry_RegionalDestination(u8 region);
enum HorizonEntryResult HorizonEntry_Check(u16 source, u16 destination);
enum HorizonEntryResult HorizonEntry_CheckReturn(u16 source, u16 destination);
bool8 HorizonEntry_Arrive(u16 map);
bool8 HorizonEntry_DiscoverPier(u16 map);
#ifdef HORIZON_M4_HOENN
bool8 HorizonEntry_HasDiscoveredPier(u8 region);
#endif

/* Choice is 1..3, or 0 when unset. Delivery must synchronously insert the
 * Pokémon and return success, or leave party and storage unchanged. */
typedef bool8 (*HorizonEntryDeliverStarter)(u16 species, void *context);
u8 HorizonEntry_GetChoice(u8 region);
bool8 HorizonEntry_Choose(u8 region, u8 choice);
u16 HorizonEntry_StarterSpecies(u8 region);
bool8 HorizonEntry_ReceiveStarter(u8 region, HorizonEntryDeliverStarter deliver, void *context);
#ifdef HORIZON_GBA_NATIVE
bool8 HorizonEntry_GiveStarter(u8 region, u8 level);
#endif

/* Discover the physical dock and check the next regional crossing. */
enum HorizonEntryResult HorizonEntry_CheckHoennDock(void);

#ifdef HORIZON_GBA_NATIVE
bool8 HorizonEntry_GiveHoennRescueStarter(u16 selection);
u16 HorizonEntry_FinishHoennTruck(void);
u16 HorizonEntry_CompleteHoennRescue(void);
u16 HorizonEntry_CompleteHoennPrologue(void);
u16 HorizonEntry_VisitHoennDock(void);
#endif

bool8 HorizonEntry_FinishTruck(void);
bool8 HorizonEntry_RescueBirch(void);
bool8 HorizonEntry_AdvanceSinnoh(u8 milestone);
bool8 HorizonEntry_CompletePrologue(u8 region);

#endif
#endif
