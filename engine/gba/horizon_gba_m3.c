#ifdef HORIZON_GBA_NATIVE
#include "global.h"
#endif
#include "horizon_gba_m3.h"

#ifdef HORIZON_M3_HUB
bool8 HorizonM3_GrantPass(u8 region)
{
    if (!HorizonEntry_IsEnabled() || region != HorizonSave_GetStartRegion()
        || (region != HORIZON_REGION_JOHTO && region != HORIZON_REGION_KANTO)
        || HorizonSave_GetTotalBadges() < 4)
        return 0;

    for (u8 guest = 0; guest < HORIZON_REGION_COUNT; guest++)
        HorizonSave_SetFlag(guest, HORIZON_ENTRY_AUTHORIZED, 1);
    return HorizonSave_SetFlag(region, HORIZON_ENTRY_PASS, 1);
}

u8 HorizonM3_MenuDestination(u8 local, u16 choice)
{
    if (local >= HORIZON_REGION_COUNT || choice >= HORIZON_REGION_COUNT - 1)
        return HORIZON_REGION_INVALID;
    return choice + (choice >= local);
}

#ifdef HORIZON_GBA_NATIVE
#include "constants/heal_locations.h"
#include "constants/maps.h"
#include "constants/metatile_behaviors.h"
#include "constants/script_menu.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_screen_effect.h"
#include "fieldmap.h"
#include "heal_location.h"
#include "horizon_gba_m2a.h"
#include "horizon_gba_m2b.h"
#include "horizon_johto_maps.h"
#include "horizon_m3_maps.h"
#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m5.h"
#endif
#ifdef HORIZON_M4_KANTO_MAPS
#include "horizon_gba_kanto_maps.h"
#include "horizon_gba_m4.h"
#endif
#include "overworld.h"
#include "pokedex.h"
#include "pokemon.h"
#include "script_menu.h"

struct CrossingPoint
{
    u16 map;
    s8 x, y;
};

static const struct CrossingPoint sArrivals[HORIZON_REGION_COUNT] =
{
    [HORIZON_REGION_JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F, 5, 6},
    [HORIZON_REGION_KANTO] = {MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F, 6, 7},
    [HORIZON_REGION_HOENN] = {MAP_INSIDE_OF_TRUCK, 2, 2},
    [HORIZON_REGION_SINNOH] = {MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F, 6, 7},
};

static const struct CrossingPoint sPiers[HORIZON_REGION_COUNT] =
{
#ifdef HORIZON_M4_JOHTO_MAPS
    [HORIZON_REGION_JOHTO] = {MAP_JOHTO_OLIVINE_HARBOR, 27, 23},
#else
    [HORIZON_REGION_JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN, 28, 17},
#endif
#ifdef HORIZON_M4_KANTO_MAPS
    [HORIZON_REGION_KANTO] = {HORIZON_KANTO_HARBOR, 32, 10},
#else
    [HORIZON_REGION_KANTO] = {MAP_PALLET_TOWN, 10, 20},
#endif
#ifdef HORIZON_M4_HOENN
    [HORIZON_REGION_HOENN] = {MAP_SLATEPORT_CITY_HARBOR, 11, 13},
#else
    [HORIZON_REGION_HOENN] = {MAP_ROUTE104, 13, 51},
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    [HORIZON_REGION_SINNOH] = {HORIZON_SINNOH_HARBOR, 10, 10},
#else
    [HORIZON_REGION_SINNOH] = {MAP_SINNOH_ROUTE219, 13, 19},
#endif
};

#ifdef HORIZON_M4_HOENN
static const struct CrossingPoint sHomeTowns[] =
{
    [HORIZON_REGION_JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN, 23, 13},
    [HORIZON_REGION_KANTO] = {MAP_PALLET_TOWN, 6, 15},
};
#endif

static u8 sStartRegionChoice;

void HorizonM3_SelectStartRegion(u8 region)
{
    sStartRegionChoice = region == HORIZON_REGION_KANTO ? region : HORIZON_REGION_JOHTO;
}

u8 HorizonM3_GetStartRegionChoice(void)
{
    return sStartRegionChoice;
}

static u16 CurrentMap(void)
{
    return HorizonWorld_PackMapId(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum);
}

static u8 CurrentRegion(void)
{
    return HorizonWorld_GetRegionForMap(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum);
}

static u16 HouseHealLocation(u8 region)
{
    switch (region)
    {
    case HORIZON_REGION_JOHTO:
        return HEAL_LOCATION_JOHTO_NEW_BARK_TOWN;
    case HORIZON_REGION_KANTO:
        return HEAL_LOCATION_KANTO_PALLET_HORIZON;
    case HORIZON_REGION_HOENN:
        return gSaveBlock2Ptr->playerGender == FEMALE ? HEAL_LOCATION_LITTLEROOT_TOWN_MAYS_HOUSE
                                                     : HEAL_LOCATION_LITTLEROOT_TOWN_BRENDANS_HOUSE;
    case HORIZON_REGION_SINNOH:
        return HEAL_LOCATION_SINNOH_TWINLEAF;
    default:
        return HEAL_LOCATION_NONE;
    }
}

static void RememberLastHealLocation(void)
{
    // Older M3 saves have empty regional slots but still have the current warp.
    const struct WarpData *warp = &gSaveBlock1Ptr->lastHealLocation;
    u8 region = HorizonWorld_GetRegionForMap(warp->mapGroup, warp->mapNum);
    if (HorizonSave_GetHealLocation(region) == HEAL_LOCATION_NONE)
        HorizonSave_RecordHealLocation(region, GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation));
}

#ifdef HORIZON_M5_WORLD
void HorizonM3_RememberLastHealLocation(void)
{
    RememberLastHealLocation();
}

void HorizonM3_RestoreRegionHeal(u8 region)
{
    u8 heal = HorizonSave_GetHealLocation(region);
    SetLastHealLocationWarp(HorizonM5_ValidRecovery(heal) ? heal : HouseHealLocation(region));
}

void HorizonM3_WarpToHarbor(u8 region)
{
    const struct CrossingPoint *point = &sPiers[region];
    HorizonM3_RestoreRegionHeal(region);
    SetWarpDestination(MAP_GROUP(point->map), MAP_NUM(point->map), WARP_ID_NONE, point->x, point->y);
    DoWarp();
    ResetInitialPlayerAvatarState();
}
#endif

void HorizonM3_OnWarpArrival(void)
{
#ifdef HORIZON_M4_HOENN
    if (CurrentMap() == sPiers[HORIZON_REGION_HOENN].map)
        HorizonEntry_DiscoverPier(CurrentMap());
#endif
#ifdef HORIZON_M4_JOHTO_MAPS
    if (CurrentMap() == sPiers[HORIZON_REGION_JOHTO].map)
        HorizonEntry_DiscoverPier(CurrentMap());
#endif
#ifdef HORIZON_M4_KANTO_MAPS
    HorizonM4_OnKantoWarpArrival();
    if (CurrentMap() == HORIZON_KANTO_HARBOR || CurrentMap() == MAP_KANTO_VERMILION_CITY_HARBOR_GATE)
        HorizonEntry_DiscoverPier(HORIZON_KANTO_HARBOR);
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    extern void HorizonSinnoh_SyncGifts(void);
    HorizonSinnoh_SyncGifts();
    extern void HorizonSinnoh_CampaignSync(void);
    HorizonSinnoh_CampaignSync();
    if (CurrentMap() == HORIZON_SINNOH_HARBOR)
        HorizonEntry_DiscoverPier(CurrentMap());
#endif
    u8 region = CurrentRegion();
    if (region < HORIZON_REGION_COUNT && CurrentMap() == sArrivals[region].map && HorizonEntry_Arrive(CurrentMap()))
    {
        RememberLastHealLocation();
        if (HorizonSave_GetHealLocation(region) == HEAL_LOCATION_NONE)
            SetLastHealLocationWarp(HouseHealLocation(region));
    }
}

bool8 HorizonM3_IsRecoveryHouse(u32 healLocation)
{
    return healLocation == HEAL_LOCATION_JOHTO_NEW_BARK_TOWN
        || healLocation == HEAL_LOCATION_KANTO_PALLET_HORIZON
        || healLocation == HEAL_LOCATION_SINNOH_TWINLEAF
        || healLocation == HEAL_LOCATION_LITTLEROOT_TOWN_BRENDANS_HOUSE
        || healLocation == HEAL_LOCATION_LITTLEROOT_TOWN_BRENDANS_HOUSE_2F
        || healLocation == HEAL_LOCATION_LITTLEROOT_TOWN_MAYS_HOUSE
        || healLocation == HEAL_LOCATION_LITTLEROOT_TOWN_MAYS_HOUSE_2F;
}

static bool8 IsOpeningMap(u16 map)
{
    if (HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)) == HORIZON_REGION_HOENN)
        return !HorizonM2a_IsOutsideOpening(map);

    switch (map)
    {
#ifdef HORIZON_M5_WORLD
    case HORIZON_MAP_JOHTO_MT_SILVER:
        return TRUE;
#endif
    case MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F:
    case MAP_JOHTO_NEW_BARK_TOWN:
    case MAP_PALLET_TOWN:
    case MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F:
    case MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F:
    case MAP_SINNOH_ROUTE219:
#define OPEN_MAP(map, stable) case map:
        HORIZON_JOHTO_MAP_LIST(OPEN_MAP)
        HORIZON_M3_KANTO_MAP_LIST(OPEN_MAP)
        HORIZON_M3_SINNOH_MAP_LIST(OPEN_MAP)
#undef OPEN_MAP
        return TRUE;
    default:
#ifdef HORIZON_M4_KANTO_MAPS
        return HorizonM4_IsChangedKantoMap(map)
#ifdef HORIZON_M4_SINNOH_FOUNDATION
            || HorizonM4_IsSinnohMap(map)
#endif
            ;
#else
        return FALSE;
#endif
    }
}

#ifdef HORIZON_M5_WORLD
bool8 HorizonM5_IsOpeningExit(u16 current, u16 destination)
{
    return (current == MAP_SINNOH_ROUTE201 && destination == MAP_SINNOH_SANDGEM_TOWN)
        || (current == MAP_SINNOH_SANDGEM_TOWN && destination == MAP_SINNOH_ROUTE_202)
        || (current == MAP_SINNOH_ROUTE_202 && destination == MAP_SINNOH_JUBILIFE_CITY)
        || (current == MAP_SINNOH_JUBILIFE_CITY && destination == MAP_SINNOH_ROUTE_203);
}
#endif

bool8 HorizonM3_BlocksTransition(u16 current, u16 destination)
{
#ifdef HORIZON_M5_WORLD
    // The Kanto corridor serves six Johto cabins, each with a single exit.
    if ((current == MAP_SSANNE_2F_CORRIDOR && destination >= MAP_JOHTO_SSAQUA_PLAYERS_ROOM && destination <= MAP_JOHTO_SSAQUA_ROOM_SE)
     || (destination == MAP_SSANNE_2F_CORRIDOR && current >= MAP_JOHTO_SSAQUA_PLAYERS_ROOM && current <= MAP_JOHTO_SSAQUA_ROOM_SE))
        return FALSE;
    if (current == MAP_PALLET_TOWN && destination == MAP_ROUTE1)
        return !HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_STARTER);
    if (HorizonM5_IsOpeningExit(current, destination))
        return !HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_BATTLED)
            || (current != MAP_SINNOH_ROUTE201 && !HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_PROLOGUE));
    if (current == MAP_SINNOH_SNOWPOINT_CITY && destination == MAP_SINNOH_SNOWPOINT_TEMPLE_1F)
        return !HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 203);
    if ((current == HORIZON_MAP_KANTO_ROUTE28 && destination == MAP_JOHTO_MT_SILVER_OUTSIDE)
     || (destination == HORIZON_MAP_KANTO_ROUTE28 && current == MAP_JOHTO_MT_SILVER_OUTSIDE))
        return FALSE;
    if (HorizonM5_IsStadiumMap(MAP_GROUP(destination), MAP_NUM(destination)))
        return HorizonM5_BlocksStadiumEntry(destination);
    if (HorizonM5_IsStadiumMap(MAP_GROUP(current), MAP_NUM(current)))
        return FALSE;
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    if (HorizonM4_BlocksSinnohTransition(current, destination))
        return TRUE;
#endif
#ifdef HORIZON_M4_KANTO_MAPS
    if (current == MAP_CERULEAN_CITY && destination == MAP_CERULEAN_CAVE_1F)
        return HorizonSave_GetTotalBadges() < 16;
    if ((current == HORIZON_MAP_KANTO_ROUTE28 && (destination == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE
                                                  || destination == HORIZON_MAP_JOHTO_MT_SILVER))
     || (destination == HORIZON_MAP_KANTO_ROUTE28 && (current == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE
                                                  || current == HORIZON_MAP_JOHTO_MT_SILVER)))
        return FALSE;
    if ((current == MAP_ROUTE23 && destination == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE)
     || (destination == MAP_ROUTE23 && current == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE)
     || (current == MAP_ROUTE23 && destination == MAP_JOHTO_VICTORY_ROAD_2F)
     || (destination == MAP_ROUTE23 && current == MAP_JOHTO_VICTORY_ROAD_2F)
     || (current == MAP_ROUTE23 && destination == MAP_JOHTO_INDIGO_PLATEAU)
     || (destination == MAP_ROUTE23 && current == MAP_JOHTO_INDIGO_PLATEAU)
     || (current == MAP_ROUTE22 && destination == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE)
     || (destination == MAP_ROUTE22 && current == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE)
     || (current == MAP_ROUTE23 && destination == MAP_JOHTO_VICTORY_ROAD_1F)
     || (destination == MAP_ROUTE23 && current == MAP_JOHTO_VICTORY_ROAD_1F))
        return FALSE;
#endif
    return IsOpeningMap(current) && (!IsOpeningMap(destination)
        || HorizonWorld_GetRegionForMap(MAP_GROUP(destination), MAP_NUM(destination))
           != HorizonWorld_GetRegionForMap(MAP_GROUP(current), MAP_NUM(current)));
}

u32 HorizonM3_PalletWarpBehavior(s32 x, s32 y, u32 originalBehavior)
{
    const struct MapEvents *events = gMapHeader.events;
    u16 map = CurrentMap();

    if (map != MAP_PALLET_TOWN_PLAYERS_HOUSE_1F && map != MAP_PALLET_TOWN_PLAYERS_HOUSE_2F
        && map != MAP_PALLET_TOWN_RIVALS_HOUSE && map != MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB)
        return originalBehavior;

    // FRLG's south arrow and stair behaviors have different IDs in Emerald.
    for (u8 i = 0; i < events->warpCount; i++)
    {
        const struct WarpEvent *warp = &events->warps[i];
        if (warp->x == x - MAP_OFFSET && warp->y == y - MAP_OFFSET)
        {
            if (HorizonWorld_PackMapId(warp->mapGroup, warp->mapNum) == MAP_PALLET_TOWN)
                return MB_SOUTH_ARROW_WARP;
            return MB_NON_ANIMATED_DOOR;
        }
    }
    return originalBehavior;
}

u16 HorizonM3_DiscoverPier(void)
{
    return HorizonEntry_DiscoverPier(CurrentMap());
}

u16 HorizonM3_IsGuestHere(void)
{
    return HorizonEntry_IsGuest(CurrentRegion());
}

#ifdef HORIZON_M4_HOENN
u16 HorizonM4_IsLocalPierDiscovered(void)
{
    return HorizonEntry_HasDiscoveredPier(CurrentRegion());
}

static bool8 IsGuestHouse(u16 map)
{
    switch (map)
    {
    case MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F:
    case MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F:
    case MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F:
    case MAP_LITTLEROOT_TOWN_MAYS_HOUSE_1F:
    case MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F:
        return TRUE;
    default:
        return FALSE;
    }
}
#endif

void HorizonM3_ShowDestinations(void)
{
    static const u8 menus[HORIZON_REGION_COUNT] =
    {
        MULTI_HORIZON_FROM_JOHTO, MULTI_HORIZON_FROM_KANTO,
        MULTI_HORIZON_FROM_HOENN, MULTI_HORIZON_FROM_SINNOH,
    };
    u8 region = CurrentRegion();
    if (region < HORIZON_REGION_COUNT)
        ScriptMenu_Multichoice(16, 1, menus[region], FALSE);
}

static enum HorizonEntryResult CheckCrossing(u8 target, u16 destination)
{
    u8 region = CurrentRegion();
    if (target >= HORIZON_REGION_COUNT || region >= HORIZON_REGION_COUNT)
        return HORIZON_ENTRY_INVALID;

#ifdef HORIZON_M4_HOENN
    if (gSpecialVar_0x8004 && !IsGuestHouse(CurrentMap()))
        return HORIZON_ENTRY_INVALID;
#endif
    if (gSpecialVar_0x8004)
        return HorizonEntry_CheckReturn(sArrivals[region].map, destination);
    return HorizonEntry_Check(CurrentMap(), destination);
}

static u8 SelectedRegion(void)
{
#ifdef HORIZON_M4_HOENN
    if (gSpecialVar_0x8004)
        return HorizonSave_GetStartRegion();
#endif
    return HorizonM3_MenuDestination(CurrentRegion(), gSpecialVar_0x8005);
}

u16 HorizonM3_CheckCrossing(void)
{
    u8 target = SelectedRegion();
    return CheckCrossing(target, HorizonEntry_RegionalDestination(target));
}

void HorizonM3_Cross(void)
{
    u8 target = SelectedRegion();
    u16 destination = HorizonEntry_RegionalDestination(target);
    const struct CrossingPoint *point;

    if (CheckCrossing(target, destination) != HORIZON_ENTRY_OK)
        return;

    point = destination == sPiers[target].map ? &sPiers[target] : &sArrivals[target];
#ifdef HORIZON_M4_HOENN
    if (gSpecialVar_0x8004 && target < ARRAY_COUNT(sHomeTowns) && !HorizonEntry_HasDiscoveredPier(target))
        point = &sHomeTowns[target];
#endif
    RememberLastHealLocation();
    u8 healLocation = HorizonSave_GetHealLocation(target);
    SetLastHealLocationWarp(healLocation != HEAL_LOCATION_NONE ? healLocation : HouseHealLocation(target));
    SetWarpDestination(MAP_GROUP(point->map), MAP_NUM(point->map), WARP_ID_NONE, point->x, point->y);
    DoWarp();
    ResetInitialPlayerAvatarState();
}

u16 HorizonM3_ProfessorPass(void)
{
    u8 region = CurrentRegion();
    if (HorizonEntry_IsGuest(region) || HorizonSave_GetFlag(region, HORIZON_ENTRY_PASS))
        return 2;
    return HorizonM3_GrantPass(region);
}

u16 HorizonM3_StarterState(void)
{
    return HorizonSave_GetFlag(CurrentRegion(), HORIZON_ENTRY_STARTER);
}

u16 HorizonM3_GetStarterChoice(void)
{
    return HorizonEntry_GetChoice(CurrentRegion());
}

u16 HorizonM3_GiveStarter(void)
{
    u8 region = CurrentRegion();
    if (region != HORIZON_REGION_KANTO && region != HORIZON_REGION_SINNOH)
        return FALSE;
    if (IsPlayerPartyAndPokemonStorageFull() || !HorizonEntry_Choose(region, gSpecialVar_0x8004))
        return FALSE;
    if (region == HORIZON_REGION_KANTO)
        HorizonSave_SetFlag(region, HORIZON_ENTRY_INTRO, TRUE);
    if (!HorizonEntry_GiveStarter(region, 5))
        return FALSE;

    FlagSet(FLAG_SYS_POKEMON_GET);
    FlagSet(FLAG_ADVENTURE_STARTED);
#ifdef HORIZON_M5_WORLD
    if (region == HORIZON_REGION_KANTO && region == HorizonSave_GetStartRegion())
        VarSet(VAR_HORIZON_SHOES_HANDOFF, TRUE);
#else
    FlagSet(FLAG_SYS_B_DASH);
#endif
    FlagSet(FLAG_SYS_POKEDEX_GET);
    EnableNationalPokedex();
    UpdateFollowingPokemon();
    if (region == HORIZON_REGION_KANTO)
        HorizonEntry_CompletePrologue(region);
    return TRUE;
}

u16 HorizonM3_WatchReport(void)
{
    return HorizonEntry_AdvanceSinnoh(HORIZON_ENTRY_TV_WATCHED);
}

u16 HorizonM3_VisitBarry(void)
{
    if (!HorizonEntry_AdvanceSinnoh(HORIZON_ENTRY_BARRY_VISITED))
        return FALSE;
    return HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_INTRO, TRUE);
}

u16 HorizonM3_HasVisitedBarry(void)
{
    return HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_VISITED);
}

u16 HorizonM3_BarryBattleState(void)
{
    if (HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_BATTLED))
        return 2;
    return HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_STARTER);
}

void HorizonM3_BarryWon(void)
{
    HorizonEntry_AdvanceSinnoh(HORIZON_ENTRY_BARRY_BATTLED);
}

u16 HorizonM3_CompleteSinnoh(void)
{
    return HorizonEntry_CompletePrologue(HORIZON_REGION_SINNOH);
}
#endif
#endif
