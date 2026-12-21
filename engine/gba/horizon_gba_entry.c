#include <stddef.h>
#include "horizon_gba_entry.h"
#ifdef HORIZON_M5_WORLD
#include "horizon_gba_rules.h"
#endif

#ifdef HORIZON_M4_HOENN
#define HOENN_PIER HORIZON_MAP_HOENN_SLATEPORT_HARBOR
#else
#define HOENN_PIER HORIZON_MAP_HOENN_ROUTE104
#endif

#ifdef HORIZON_M4_JOHTO_MAPS
#define JOHTO_PIER HORIZON_MAP_JOHTO_OLIVINE_HARBOR
#else
#define JOHTO_PIER HORIZON_MAP_JOHTO_NEW_BARK
#endif

#ifdef HORIZON_M4_KANTO_MAPS
#include "horizon_gba_kanto_maps.h"
#include "horizon_gba_kanto_story.h"
#define KANTO_PIER HORIZON_KANTO_HARBOR
#else
#define KANTO_PIER HORIZON_MAP_KANTO_PALLET
#endif

#ifdef HORIZON_M4_SINNOH_FOUNDATION
#include "horizon_gba_m4.h"
#include "horizon_gba_sinnoh_maps.h"
#define SINNOH_PIER HORIZON_SINNOH_HARBOR
#else
#define SINNOH_PIER HORIZON_MAP_SINNOH_ROUTE219
#endif

#ifdef HORIZON_GBA_NATIVE
#include "constants/maps.h"
#include "event_data.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "starter_choose.h"
#include "string_util.h"
#ifdef HORIZON_M4_HOENN
_Static_assert(HOENN_PIER == MAP_SLATEPORT_CITY_HARBOR, "Slateport Harbor binding moved");
#endif
#ifdef HORIZON_M4_JOHTO_MAPS
_Static_assert(JOHTO_PIER == MAP_JOHTO_OLIVINE_HARBOR, "Olivine Harbor binding moved");
#endif
#endif

struct RegionalEntry
{
    u16 arrival;
    u16 pier;
    /* Species IDs match National Dex IDs for these starters on the pinned GBA base. */
    u16 starters[3];
};

static const struct RegionalEntry sEntries[HORIZON_REGION_COUNT] =
{
    [HORIZON_REGION_JOHTO] = {HORIZON_MAP_JOHTO_NEW_BARK_ROOM, JOHTO_PIER, {152, 155, 158}},
    [HORIZON_REGION_KANTO] = {HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE, KANTO_PIER, {1, 4, 7}},
    [HORIZON_REGION_HOENN] = {HORIZON_MAP_HOENN_TRUCK, HOENN_PIER, {252, 255, 258}},
    [HORIZON_REGION_SINNOH] = {HORIZON_MAP_SINNOH_TWINLEAF_ROOM, SINNOH_PIER, {387, 390, 393}}
};

static bool8 sDeliveringStarter;

static u8 Region(u16 map)
{
    return HorizonWorld_GetRegionForMap(map >> 8, (u8)map);
}

static u32 StableId(u16 map)
{
    return HorizonWorld_GetStableIdForMap(map >> 8, (u8)map);
}

static bool8 IsService(u8 region, u16 map)
{
    return region < HORIZON_REGION_COUNT && (map == sEntries[region].arrival || map == sEntries[region].pier);
}

bool8 HorizonEntry_IsEnabled(void)
{
    u8 region;

    if (HorizonSave_GetStartRegion() >= HORIZON_REGION_COUNT)
        return 0;
    for (region = 0; region < HORIZON_REGION_COUNT; region++)
        if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_INITIALIZED))
            return 0;
    return 1;
}

bool8 HorizonEntry_InitFresh(void)
{
    u8 region, start = HorizonSave_GetStartRegion();

    if (start >= HORIZON_REGION_COUNT || HorizonEntry_IsEnabled())
        return 0;
    for (region = 0; region < HORIZON_REGION_COUNT; region++)
        HorizonSave_SetFlag(region, HORIZON_ENTRY_INITIALIZED, 1);
#ifdef HORIZON_M4_KANTO_MAPS
    /* Fresh careers already use the new maps. */
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_M4_KANTO_MIGRATED, 1);
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SHORE_MIGRATED, 1);
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_SHORE_MIGRATED, 1);
#endif
    return HorizonSave_SetFlag(start, HORIZON_ENTRY_AUTHORIZED, 1);
}

bool8 HorizonEntry_IsGuest(u8 region)
{
    return region < HORIZON_REGION_COUNT && HorizonEntry_IsEnabled() && HorizonSave_GetStartRegion() != region;
}

#ifdef HORIZON_M4_HOENN
bool8 HorizonEntry_HasDiscoveredPier(u8 region)
{
    return region < HORIZON_REGION_COUNT
        && HorizonSave_HasReachedTransfer(region, StableId(sEntries[region].pier));
}
#endif

u16 HorizonEntry_RegionalDestination(u8 region)
{
    if (region >= HORIZON_REGION_COUNT || !HorizonEntry_IsEnabled())
        return HORIZON_MAP_INVALID;
    if (HorizonSave_HasReachedTransfer(region, StableId(sEntries[region].pier)))
        return sEntries[region].pier;
    return sEntries[region].arrival;
}

static enum HorizonEntryResult CheckServices(u16 source, u16 destination, u8 from, u8 to)
{
    if (from == to || !IsService(from, source) || !IsService(to, destination) || !HorizonEntry_IsEnabled())
        return HORIZON_ENTRY_INVALID;
    if (!HorizonSave_HasReachedTransfer(from, StableId(source)))
        return HORIZON_ENTRY_UNREACHED;
    return HORIZON_ENTRY_OK;
}

enum HorizonEntryResult HorizonEntry_Check(u16 source, u16 destination)
{
    u8 from = Region(source), to = Region(destination), start = HorizonSave_GetStartRegion();
    enum HorizonEntryResult result = CheckServices(source, destination, from, to);
    u32 stableId;

    if (result != HORIZON_ENTRY_OK)
        return result;
#ifdef HORIZON_M4_HOENN
    if (source != sEntries[from].pier)
        return HORIZON_ENTRY_INVALID;
#endif
    if (destination != HorizonEntry_RegionalDestination(to))
        return HORIZON_ENTRY_UNREACHED;
    stableId = StableId(destination);
    if (to == start && HorizonSave_HasReachedTransfer(to, stableId))
        return HORIZON_ENTRY_OK;
    if (HorizonSave_GetTotalBadges() < 4 || !HorizonSave_GetFlag(start, HORIZON_ENTRY_PASS))
        return HORIZON_ENTRY_LOCKED;
    if (HorizonSave_HasReachedTransfer(to, stableId))
        return HORIZON_ENTRY_OK;
    if (!HorizonSave_GetFlag(to, HORIZON_ENTRY_AUTHORIZED))
        return HORIZON_ENTRY_LOCKED;
    return HorizonSave_CanAddReachedTransfer(to, stableId) ? HORIZON_ENTRY_OK : HORIZON_ENTRY_CAPACITY;
}

enum HorizonEntryResult HorizonEntry_CheckReturn(u16 source, u16 destination)
{
    u8 from = Region(source), to = Region(destination);
    enum HorizonEntryResult result = CheckServices(source, destination, from, to);

    if (result != HORIZON_ENTRY_OK)
        return result;
#ifdef HORIZON_M4_HOENN
    if (to != HorizonSave_GetStartRegion() || source != sEntries[from].arrival
        || HorizonEntry_HasDiscoveredPier(from))
        return HORIZON_ENTRY_INVALID;
#endif
    if (destination != HorizonEntry_RegionalDestination(to)
        || !HorizonSave_HasReachedTransfer(to, StableId(destination)))
        return HORIZON_ENTRY_UNREACHED;
    if (HorizonEntry_IsGuest(from))
        return HORIZON_ENTRY_OK;
    return HorizonEntry_Check(source, destination);
}

bool8 HorizonEntry_Arrive(u16 map)
{
    u8 region = Region(map);
    u32 stableId;

    if (region >= HORIZON_REGION_COUNT || map != sEntries[region].arrival || !HorizonEntry_IsEnabled())
        return 0;
    stableId = StableId(map);
    if (HorizonSave_GetFlag(region, HORIZON_ENTRY_ARRIVED)
        && HorizonSave_HasReachedTransfer(region, stableId))
        return 1;
    if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_AUTHORIZED) || !HorizonSave_AddReachedTransfer(region, stableId))
        return 0;
    return HorizonSave_SetFlag(region, HORIZON_ENTRY_ARRIVED, 1);
}

bool8 HorizonEntry_DiscoverPier(u16 map)
{
    u8 region = Region(map);

    if (region >= HORIZON_REGION_COUNT || map != sEntries[region].pier || !HorizonEntry_IsEnabled()
        || !HorizonSave_GetFlag(region, HORIZON_ENTRY_ARRIVED))
        return 0;
    if ((region == HORIZON_REGION_HOENN || region == HORIZON_REGION_SINNOH)
        && !HorizonSave_GetFlag(region, HORIZON_ENTRY_PROLOGUE))
        return 0;
    return HorizonSave_AddReachedTransfer(region, StableId(map));
}

u8 HorizonEntry_GetChoice(u8 region)
{
    if (region >= HORIZON_REGION_COUNT || !HorizonEntry_IsEnabled())
        return 0;
    return HorizonSave_GetFlag(region, HORIZON_ENTRY_CHOICE_LOW)
        | (HorizonSave_GetFlag(region, HORIZON_ENTRY_CHOICE_HIGH) << 1);
}

bool8 HorizonEntry_Choose(u8 region, u8 choice)
{
    u8 previous;

    if (region >= HORIZON_REGION_COUNT || !HorizonEntry_IsEnabled() || choice < 1 || choice > 3
        || !HorizonSave_GetFlag(region, HORIZON_ENTRY_ARRIVED))
        return 0;
    previous = HorizonEntry_GetChoice(region);
    if (previous != 0)
        return previous == choice;
    if (HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER))
        return 0;
    if ((region == HORIZON_REGION_HOENN || region == HORIZON_REGION_SINNOH)
        && !HorizonSave_GetFlag(region, HORIZON_ENTRY_INTRO))
        return 0;
    if (region == HORIZON_REGION_SINNOH && !HorizonSave_GetFlag(region, HORIZON_ENTRY_BARRY_VISITED))
        return 0;
    HorizonSave_SetFlag(region, HORIZON_ENTRY_CHOICE_LOW, choice & 1);
    return HorizonSave_SetFlag(region, HORIZON_ENTRY_CHOICE_HIGH, choice & 2);
}

u16 HorizonEntry_StarterSpecies(u8 region)
{
    u8 choice = HorizonEntry_GetChoice(region);
    return choice != 0 ? sEntries[region].starters[choice - 1] : 0;
}

bool8 HorizonEntry_ReceiveStarter(u8 region, HorizonEntryDeliverStarter deliver, void *context)
{
    u16 species = HorizonEntry_StarterSpecies(region);
    bool8 delivered;

    if (sDeliveringStarter || deliver == NULL || species == 0
        || !HorizonSave_GetFlag(region, HORIZON_ENTRY_INTRO)
        || HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER))
        return 0;

    sDeliveringStarter = 1;
    delivered = deliver(species, context);
    if (delivered)
        HorizonSave_SetFlag(region, HORIZON_ENTRY_STARTER, 1);
    sDeliveringStarter = 0;
    return delivered;
}

#ifdef HORIZON_GBA_NATIVE
static u8 StarterLevel(u8 region, u8 level)
{
#ifdef HORIZON_M5_WORLD
    if (level == 5)
        return HorizonRules_StarterLevel(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount(),
                                         region != HorizonSave_GetStartRegion());
#endif
    return level;
}

static bool8 DeliverStarter(u16 species, void *context)
{
    struct Pokemon mon;
    CreateRandomMon(&mon, species, *(const u8 *)context);
    u32 destination = GiveScriptedMonToPlayer(&mon, PARTY_SIZE);
#ifdef HORIZON_M5_WORLD
    // Keep the receipt Boolean separate from the native party/PC result.
    VarSet(VAR_0x8006, destination);
#endif
    return destination != MON_CANT_GIVE;
}

bool8 HorizonEntry_GiveStarter(u8 region, u8 level)
{
    level = StarterLevel(region, level);
    return level >= MIN_LEVEL && level <= MAX_LEVEL
        && HorizonEntry_ReceiveStarter(region, DeliverStarter, &level);
}
#endif

bool8 HorizonEntry_FinishTruck(void)
{
    return HorizonEntry_IsEnabled() && HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_ARRIVED)
        && HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_TRUCK_FINISHED, 1);
}

bool8 HorizonEntry_RescueBirch(void)
{
    return HorizonEntry_IsEnabled() && HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_STARTER)
        && HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_BIRCH_RESCUED, 1);
}

bool8 HorizonEntry_AdvanceSinnoh(u8 milestone)
{
    u8 prerequisite;

    if (milestone == HORIZON_ENTRY_TV_WATCHED)
        prerequisite = HORIZON_ENTRY_ARRIVED;
    else if (milestone == HORIZON_ENTRY_BARRY_VISITED)
        prerequisite = HORIZON_ENTRY_TV_WATCHED;
    else if (milestone == HORIZON_ENTRY_BARRY_BATTLED)
        prerequisite = HORIZON_ENTRY_STARTER;
    else
        return 0;

    return HorizonEntry_IsEnabled() && HorizonSave_GetFlag(HORIZON_REGION_SINNOH, prerequisite)
        && HorizonSave_SetFlag(HORIZON_REGION_SINNOH, milestone, 1);
}

bool8 HorizonEntry_CompletePrologue(u8 region)
{
    if (!HorizonEntry_IsEnabled() || !HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER))
        return 0;
    if (region == HORIZON_REGION_HOENN && !HorizonSave_GetFlag(region, HORIZON_ENTRY_BIRCH_RESCUED))
        return 0;
    if (region == HORIZON_REGION_SINNOH && !HorizonSave_GetFlag(region, HORIZON_ENTRY_BARRY_BATTLED))
        return 0;
    return HorizonSave_SetFlag(region, HORIZON_ENTRY_PROLOGUE, 1);
}

enum HorizonEntryResult HorizonEntry_CheckHoennDock(void)
{
#ifdef HORIZON_M4_HOENN
    return HORIZON_ENTRY_INVALID;
#else
    if (!HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_PROLOGUE))
        return HORIZON_ENTRY_UNREACHED;
    if (!HorizonEntry_DiscoverPier(HORIZON_MAP_HOENN_ROUTE104))
        return HORIZON_ENTRY_CAPACITY;

    return HorizonEntry_Check(HORIZON_MAP_HOENN_ROUTE104, HorizonEntry_RegionalDestination(HORIZON_REGION_JOHTO));
#endif
}

#ifdef HORIZON_GBA_NATIVE
enum HoennStarterDelivery
{
    HOENN_STARTER_UNTRACKED,
    HOENN_STARTER_IN_PARTY,
    HOENN_STARTER_IN_PC,
};

u16 HorizonEntry_FinishHoennTruck(void)
{
    if (!HorizonEntry_FinishTruck())
        return FALSE;

    return HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_INTRO, TRUE);
}

static bool8 DeliverHoennRescueStarter(u16 species, void *context)
{
    struct Pokemon mon;
    u32 result;
    u32 personality;

    CreateRandomMon(&mon, species, StarterLevel(HORIZON_REGION_HOENN, 5));
    result = GiveScriptedMonToPlayer(&mon, PARTY_SIZE);
    if (result == MON_CANT_GIVE)
        return FALSE;

    personality = GetMonData(&mon, MON_DATA_PERSONALITY);
    VarSet(VAR_HORIZON_HOENN_STARTER_PID_LOW, (u16)personality);
    VarSet(VAR_HORIZON_HOENN_STARTER_PID_HIGH, personality >> 16);
    VarSet(VAR_HORIZON_HOENN_STARTER_STATUS,
           result == MON_GIVEN_TO_PARTY ? HOENN_STARTER_IN_PARTY : HOENN_STARTER_IN_PC);
    return TRUE;
}

bool8 HorizonEntry_GiveHoennRescueStarter(u16 selection)
{
#ifdef HORIZON_M3_HUB
    if (IsPlayerPartyAndPokemonStorageFull())
        return FALSE;
#endif

    /* Reaching Birch's bag also qualifies saves made before the truck hook existed. */
    return selection < 3 && HorizonEntry_FinishHoennTruck()
        && HorizonEntry_Choose(HORIZON_REGION_HOENN, selection + 1)
        && HorizonEntry_ReceiveStarter(HORIZON_REGION_HOENN, DeliverHoennRescueStarter, NULL);
}

static u16 HoennStarterSpecies(void)
{
    u16 species = HorizonEntry_StarterSpecies(HORIZON_REGION_HOENN);
    u16 selection = VarGet(VAR_STARTER_MON);

    return species != SPECIES_NONE || selection >= 3 ? species : GetStarterPokemon(selection);
}

void HorizonEntry_BufferHoennStarterSpecies(void)
{
    StringCopy(gStringVar1, GetSpeciesName(HoennStarterSpecies()));
}

u16 HorizonEntry_FindHoennStarterPartySlot(void)
{
    enum HoennStarterDelivery status = VarGet(VAR_HORIZON_HOENN_STARTER_STATUS);
    u16 species = HoennStarterSpecies();
    u32 personality = VarGet(VAR_HORIZON_HOENN_STARTER_PID_LOW)
                    | ((u32)VarGet(VAR_HORIZON_HOENN_STARTER_PID_HIGH) << 16);

    if (status == HOENN_STARTER_UNTRACKED)
    {
        // Legacy Hoenn openings delivered the starter to an empty party.
        if (HorizonSave_GetStartRegion() == HORIZON_REGION_HOENN && CountPartyMons() == 1
            && GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_SPECIES) == species)
            return 0;
    }
    else if (status == HOENN_STARTER_IN_PARTY)
    {
        for (u16 slot = 0; slot < PARTY_SIZE; slot++)
        {
            struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][slot];
            if (GetMonData(mon, MON_DATA_SPECIES) == species
                && GetMonData(mon, MON_DATA_PERSONALITY) == personality)
                return slot;
        }
    }
    return PARTY_SIZE;
}

u16 HorizonEntry_CompleteHoennRescue(void)
{
    return HorizonEntry_RescueBirch();
}

u16 HorizonEntry_CompleteHoennPrologue(void)
{
    return HorizonEntry_CompletePrologue(HORIZON_REGION_HOENN);
}

static bool8 RecognizeDeliveredHoennStarter(u16 species, void *context)
{
    /* The original rescue already delivered this starter before the player could save. */
    return TRUE;
}

u16 HorizonEntry_VisitHoennDock(void)
{
    if (HorizonSave_GetStartRegion() == HORIZON_REGION_HOENN
        && !HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_PROLOGUE)
        && FlagGet(FLAG_RESCUED_BIRCH) && VarGet(VAR_BIRCH_LAB_STATE) >= 3)
    {
        u16 selection = VarGet(VAR_STARTER_MON);

        if (selection < 3 && HorizonEntry_FinishHoennTruck()
            && HorizonEntry_Choose(HORIZON_REGION_HOENN, selection + 1))
        {
            HorizonEntry_ReceiveStarter(HORIZON_REGION_HOENN, RecognizeDeliveredHoennStarter, NULL);
            HorizonEntry_CompleteHoennRescue();
            HorizonEntry_CompleteHoennPrologue();
        }
    }
    return HorizonEntry_CheckHoennDock();
}
#endif
