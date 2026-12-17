#include "horizon_gba_m2a.h"
#include "horizon_gba_save.h"

bool8 HorizonM2a_IsFrontierActive(void)
{
    return HorizonSave_GetStartRegion() == HORIZON_REGION_HOENN;
}

bool8 HorizonM2a_TryAnnounceCompletion(bool8 rockTombAwarded)
{
    if (!HorizonM2a_IsFrontierActive() || !rockTombAwarded
        || !HorizonSave_HasBadge(HORIZON_REGION_HOENN, 0)
        || HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED))
        return 0;

    return HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED, 1);
}

#ifdef HORIZON_GBA_NATIVE
#include "event_data.h"
#include "constants/maps.h"

#ifdef HORIZON_M3_HUB
bool8 HorizonM2a_IsOutsideOpening(u16 destination)
#else
bool8 HorizonM2a_BlocksMap(u16 destination)
#endif
{
#ifndef HORIZON_M3_HUB
    if (!HorizonM2a_IsFrontierActive())
        return FALSE;
#endif

    switch (destination)
    {
    case MAP_INSIDE_OF_TRUCK:
    case MAP_LITTLEROOT_TOWN:
    case MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F:
    case MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_2F:
    case MAP_LITTLEROOT_TOWN_MAYS_HOUSE_1F:
    case MAP_LITTLEROOT_TOWN_MAYS_HOUSE_2F:
    case MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB:
    case MAP_ROUTE101:
    case MAP_OLDALE_TOWN:
    case MAP_OLDALE_TOWN_HOUSE1:
    case MAP_OLDALE_TOWN_HOUSE2:
    case MAP_OLDALE_TOWN_MART:
    case MAP_OLDALE_TOWN_POKEMON_CENTER_1F:
    case MAP_OLDALE_TOWN_POKEMON_CENTER_2F:
    case MAP_ROUTE103:
    case MAP_ROUTE102:
    case MAP_PETALBURG_CITY:
    case MAP_PETALBURG_CITY_HOUSE1:
    case MAP_PETALBURG_CITY_HOUSE2:
    case MAP_PETALBURG_CITY_WALLYS_HOUSE:
    case MAP_PETALBURG_CITY_MART:
    case MAP_PETALBURG_CITY_POKEMON_CENTER_1F:
    case MAP_PETALBURG_CITY_POKEMON_CENTER_2F:
    case MAP_PETALBURG_CITY_GYM:
    case MAP_ROUTE104:
    case MAP_ROUTE104_PRETTY_PETAL_FLOWER_SHOP:
    case MAP_ROUTE104_MR_BRINEYS_HOUSE:
    case MAP_PETALBURG_WOODS:
    case MAP_RUSTBORO_CITY:
    case MAP_RUSTBORO_CITY_POKEMON_CENTER_1F:
    case MAP_RUSTBORO_CITY_POKEMON_CENTER_2F:
    case MAP_RUSTBORO_CITY_MART:
    case MAP_RUSTBORO_CITY_POKEMON_SCHOOL:
    case MAP_RUSTBORO_CITY_CUTTERS_HOUSE:
    case MAP_RUSTBORO_CITY_HOUSE1:
    case MAP_RUSTBORO_CITY_HOUSE2:
    case MAP_RUSTBORO_CITY_HOUSE3:
    case MAP_RUSTBORO_CITY_FLAT1_1F:
    case MAP_RUSTBORO_CITY_FLAT1_2F:
    case MAP_RUSTBORO_CITY_FLAT2_1F:
    case MAP_RUSTBORO_CITY_FLAT2_2F:
    case MAP_RUSTBORO_CITY_FLAT2_3F:
    case MAP_RUSTBORO_CITY_DEVON_CORP_1F:
    case MAP_RUSTBORO_CITY_GYM:
        return FALSE;
    default:
        return TRUE;
    }
}

#ifdef HORIZON_M3_HUB
bool8 HorizonM2a_BlocksMap(u16 destination)
{
    return HorizonM2a_IsFrontierActive() && HorizonM2a_IsOutsideOpening(destination);
}
#endif

bool8 HorizonM2a_IsLinkReceptionClosed(void)
{
    const struct WarpData *location = &gSaveBlock1Ptr->location;
    u16 map = (location->mapGroup << 8) | (u8)location->mapNum;

    return HorizonM2a_IsFrontierActive()
        && (map == MAP_OLDALE_TOWN_POKEMON_CENTER_2F || map == MAP_PETALBURG_CITY_POKEMON_CENTER_2F
            || map == MAP_RUSTBORO_CITY_POKEMON_CENTER_2F);
}

u16 HorizonM2a_CheckFrontier(void)
{
#ifdef HORIZON_M3_HUB
    return TRUE;
#else
    return HorizonM2a_IsFrontierActive();
#endif
}

u16 HorizonM2a_CheckLinkReception(void)
{
    return HorizonM2a_IsLinkReceptionClosed();
}

u16 HorizonM2a_AnnounceCompletion(void)
{
    return HorizonM2a_TryAnnounceCompletion(FlagGet(FLAG_RECEIVED_TM_ROCK_TOMB));
}
#endif
