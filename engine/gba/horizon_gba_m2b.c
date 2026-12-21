#include "horizon_gba_m2b.h"
#include "horizon_gba_save.h"

#ifdef HORIZON_JOHTO_MAPS
#include "constants/maps.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "horizon_johto_maps.h"
#include "item.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "script_pokemon_util.h"
#endif

bool8 HorizonM2b_IsFrontierActive(void)
{
    return HorizonSave_GetStartRegion() == HORIZON_REGION_JOHTO;
}

bool8 HorizonM2b_TryAnnounceCompletion(void)
{
    if (!HorizonM2b_IsFrontierActive()
        || !HorizonSave_HasBadge(HORIZON_REGION_JOHTO, 0)
        || !HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_TM51)
        || !HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_PICKUP_CALL)
        || !HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_TOGEPI_EGG)
        || !HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_POST_HANDOFF)
        || HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_COMPLETION_ANNOUNCED))
        return 0;

    return HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_COMPLETION_ANNOUNCED, 1);
}

enum HorizonEntryResult HorizonM2b_CheckNewBarkPier(void)
{
    if (!HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_PROLOGUE))
        return HORIZON_ENTRY_UNREACHED;
    if (!HorizonEntry_DiscoverPier(HORIZON_MAP_JOHTO_NEW_BARK))
        return HORIZON_ENTRY_CAPACITY;

    return HorizonEntry_Check(HORIZON_MAP_JOHTO_NEW_BARK,
                              HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN));
}

u16 HorizonM2b_Counterstarter(void)
{
    /* These three native species IDs match their National Dex IDs. */
    static const u16 species[] = {0, 155, 158, 152};
    return species[HorizonEntry_GetChoice(HORIZON_REGION_JOHTO)];
}

#ifdef HORIZON_JOHTO_MAPS
enum { JOHTO = HORIZON_REGION_JOHTO };

bool8 HorizonM2b_BlocksMap(u16 destination)
{
#ifndef HORIZON_M3_HUB
    if (!HorizonM2b_IsFrontierActive())
        return FALSE;
#endif

    switch (destination)
    {
    case MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F:
    case MAP_JOHTO_NEW_BARK_TOWN:
#define JOHTO_MAP(map, stable) case map:
        HORIZON_JOHTO_MAP_LIST(JOHTO_MAP)
#undef JOHTO_MAP
        return FALSE;
    default:
        return TRUE;
    }
}

bool8 HorizonM2b_BlocksTransition(u16 current, u16 destination)
{
    return HorizonM2b_BlocksMap(destination) && !HorizonM2b_BlocksMap(current);
}

extern const u8 HorizonM2b_Frontier[], HorizonM2b_Silver[], HorizonM2b_NoStarter[], HorizonM2b_ReturnToElm[];

const u8 *HorizonM2b_GetApproachScript(u16 map, s16 x, s16 y)
{
#ifdef HORIZON_M3_HUB
    if (HorizonM2b_BlocksMap(map))
#else
    if (!HorizonM2b_IsFrontierActive() || HorizonM2b_BlocksMap(map))
#endif
        return NULL;

    switch (map)
    {
    case MAP_JOHTO_NEW_BARK_TOWN:
        if (x == -1 && !HorizonSave_GetFlag(JOHTO, HORIZON_ENTRY_STARTER))
            return HorizonM2b_NoStarter;
#ifndef HORIZON_M4_JOHTO_MAPS
        // The deck occupies x=27..31 on rows 17 and 18.
        if ((x >= 29 && y >= 14 && y <= 16)
            || (x == 32 && (y == 17 || y == 18)))
            return HorizonM2b_Frontier;
#endif
        break;
    case MAP_JOHTO_CHERRYGROVE_CITY:
        if (x == 64
#ifdef HORIZON_M4_JOHTO_MAPS
            && HorizonSave_GetStartRegion() == JOHTO
#endif
            && HorizonSave_GetFlag(JOHTO, HORIZON_M2B_FLAG_MYSTERY_EGG)
            && !HorizonSave_GetTrainerDefeated(JOHTO, TRAINER_SILVER))
            return HorizonM2b_Silver;
        break;
#ifndef HORIZON_M4_JOHTO_MAPS
    case MAP_JOHTO_ROUTE29:
        if (y == 5 && (x == 50 || x == 51))
            return HorizonM2b_Frontier;
        break;
#endif
    case MAP_JOHTO_ROUTE30:
        if (y == -1 && !HorizonSave_GetFlag(JOHTO, HORIZON_ENTRY_PROLOGUE))
            return HorizonM2b_ReturnToElm;
        break;
#ifndef HORIZON_M5_WORLD
    case MAP_JOHTO_ROUTE31:
        if (x == 53 && y == 13)
            return HorizonM2b_Frontier;
        break;
#endif
#ifndef HORIZON_M4_JOHTO_MAPS
    case MAP_JOHTO_VIOLET_CITY:
        if ((x == 6 && (y == 22 || y == 23)) || (y == 64 && (x == 23 || x == 24)))
            return HorizonM2b_Frontier;
        break;
#endif
    }

    return NULL;
}

u16 HorizonM2b_GetStoryFlag(void)
{
#ifdef HORIZON_M5_WORLD
    if (gSpecialVar_0x8004 >= 256)
        return FALSE;
#endif
    return HorizonSave_GetFlag(JOHTO, gSpecialVar_0x8004);
}

void HorizonM2b_SetStoryFlag(void)
{
#ifdef HORIZON_M5_WORLD
    if (gSpecialVar_0x8004 >= 256)
        return;
#endif
    HorizonSave_SetFlag(JOHTO, gSpecialVar_0x8004, TRUE);
}

u16 HorizonM2b_GetStarterChoice(void)
{
    return HorizonEntry_GetChoice(JOHTO);
}

u16 HorizonM2b_GiveStarter(void)
{
#ifdef HORIZON_M3_HUB
    if (IsPlayerPartyAndPokemonStorageFull())
        return FALSE;
#endif

    if (!HorizonSave_SetFlag(JOHTO, HORIZON_ENTRY_INTRO, TRUE)
        || !HorizonEntry_Choose(JOHTO, gSpecialVar_0x8004)
        || !HorizonEntry_GiveStarter(JOHTO, 5))
        return FALSE;

    // HorizonEntry_GiveStarter uses GiveScriptedMonToPlayer, which records the
    // starter as seen and caught by National Dex number even before Oak's gift.
    FlagSet(FLAG_SYS_POKEMON_GET);
#ifdef HORIZON_M5_WORLD
    if (HorizonSave_GetStartRegion() == JOHTO)
        VarSet(VAR_HORIZON_SHOES_HANDOFF, TRUE);
#endif
    FlagSet(FLAG_ADVENTURE_STARTED);
    UpdateFollowingPokemon();
    return TRUE;
}

u16 HorizonM2b_ReceiveMysteryEgg(void)
{
    if (!HorizonSave_GetFlag(JOHTO, HORIZON_ENTRY_STARTER)
        || HorizonSave_GetFlag(JOHTO, HORIZON_M2B_FLAG_MYSTERY_EGG)
        || !AddBagItem(ITEM_MYSTERY_EGG, 1))
        return FALSE;
    HorizonSave_SetFlag(JOHTO, HORIZON_M2B_FLAG_MYSTERY_EGG, TRUE);
    return TRUE;
}

u16 HorizonM2b_CompletePrologue(void)
{
    if (HorizonSave_GetFlag(JOHTO, HORIZON_ENTRY_PROLOGUE)
        || (
#ifdef HORIZON_M4_JOHTO_MAPS
            HorizonSave_GetStartRegion() == JOHTO &&
#endif
            !HorizonSave_GetTrainerDefeated(JOHTO, TRAINER_SILVER))
        || !FlagGet(FLAG_SYS_POKEDEX_GET)
        || !CheckBagHasItem(ITEM_MYSTERY_EGG, 1)
        || !HorizonEntry_CompletePrologue(JOHTO))
        return FALSE;
    RemoveBagItem(ITEM_MYSTERY_EGG, 1);
    return TRUE;
}

u16 HorizonM2b_GrantZephyrBadge(void)
{
    return HorizonSave_GetTrainerDefeated(JOHTO, TRAINER_FALKNER)
        && !HorizonSave_HasBadge(JOHTO, 0)
        && HorizonSave_GrantBadge(JOHTO, 0);
}

u16 HorizonM2b_HasZephyrBadge(void)
{
    return HorizonSave_HasBadge(JOHTO, 0);
}

u16 HorizonM2b_GiveTogepiEgg(void)
{
    if (!HorizonSave_GetFlag(JOHTO, HORIZON_M2B_FLAG_PICKUP_CALL)
        || HorizonSave_GetFlag(JOHTO, HORIZON_M2B_FLAG_TOGEPI_EGG)
        || CountPartyMons() >= PARTY_SIZE
        || ScriptGiveEgg(SPECIES_TOGEPI) != MON_GIVEN_TO_PARTY)
        return FALSE;

    return HorizonSave_SetFlag(JOHTO, HORIZON_M2B_FLAG_TOGEPI_EGG, TRUE);
}

u16 HorizonM2b_VisitPier(void)
{
    return HorizonM2b_CheckNewBarkPier();
}

u16 HorizonM2b_AnnounceCompletion(void)
{
    return HorizonM2b_TryAnnounceCompletion();
}
#endif
