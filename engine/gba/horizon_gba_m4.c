#ifdef HORIZON_M4_HOENN
#include "horizon_gba_m4.h"
#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m5.h"
#ifdef HORIZON_GBA_NATIVE
#include "constants/metatile_behaviors.h"
#endif
#endif

#ifdef HORIZON_M4_SINNOH_FOUNDATION
bool8 HorizonM4_IsSinnohMap(u16 map)
{
#ifdef HORIZON_M5_WORLD
    if (HORIZON_M5_IS_SINNOH_EXPANSION(map))
        return TRUE;
#endif
    return (map >= 0x4D00 && map <= 0x4D0D)
        || (map >= 0x5000 && map <= 0x507E)
        || (map >= 0x5100 && map <= 0x517E)
        || (map >= 0x5200 && map <= 0x5256);
}

static bool8 HasSinnohLeagueBadges(void)
{
    return HorizonSave_GetBadges(HORIZON_REGION_SINNOH) == 0xFF;
}

bool8 HorizonM4_CanFlySinnoh(u16 map)
{
#ifdef HORIZON_M5_WORLD
    // Fight, Survival and Resort Area are all beyond the Sinnoh Hall.
    if (map == 0x5410 || map == 0x5417 || map == 0x541E)
        return HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 203);
#endif
    return HorizonM4_IsSinnohMap(map) && (map != 0x5105 || HasSinnohLeagueBadges())
        && (map != 0x5070 || HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 199));
}

bool8 HorizonM4_BlocksSinnohTransition(u16 current, u16 destination)
{
    if (!HorizonM4_IsSinnohMap(destination))
        return 0;
#ifdef HORIZON_GBA_NATIVE
    extern bool8 HorizonSinnoh_BlocksCampaignTransition(u16 current,u16 destination);
    if (HorizonSinnoh_BlocksCampaignTransition(current,destination)) return TRUE;
#else
    if (destination >= 0x5109 && destination <= 0x5114) return TRUE;
    if (destination == 0x5255) return TRUE;
#endif
#if defined(HORIZON_M5_WORLD) && defined(HORIZON_GBA_NATIVE)
    // A save already on Route 224 must be able to leave via Victory Road.
    if (current == MAP_SINNOH_ROUTE224 && destination == MAP_SINNOH_VICTORY_ROAD_1F)
        return FALSE;
#endif
    // Both North Center floors are beyond Victory Road.
    if ((destination >= 0x513D && destination <= 0x513F)
     || destination == 0x5105 || destination == 0x5108 || destination == 0x5245)
        return !HasSinnohLeagueBadges();
    (void)current;
    return 0;
}
#endif

#ifdef HORIZON_M4_KANTO_MAPS
#include "horizon_gba_kanto_maps.h"

bool8 HorizonM4_IsChangedKantoMap(u16 map)
{
    switch (map)
    {
#define KANTO_CHANGED(value) case value:
#ifdef HORIZON_M5_WORLD
    case 0x4F05: // Cinnabar mansion research room
#endif
        HORIZON_KANTO_CHANGED_MAPS(KANTO_CHANGED)
#undef KANTO_CHANGED
        return 1;
    default: return 0;
    }
}

bool8 HorizonM4_EncounterEligible(u16 map, u16 attributes, u8 type, bool8 original)
{
    if ((!HorizonM4_IsChangedKantoMap(map)
#ifdef HORIZON_M4_SINNOH_FOUNDATION
      && !HorizonM4_IsSinnohMap(map)
#endif
        ) || !(attributes & 0x800))
        return original;
    return type >= 1 && type <= 2 && ((attributes >> 8) & 3) == type;
}
#endif

u16 HorizonM4_CountHoennBadges(void)
{
    u8 badges = HorizonSave_GetBadges(HORIZON_REGION_HOENN);
    u16 count = 0;

    for (; badges != 0; badges &= badges - 1)
        count++;
    return count;
}

u16 HorizonM4_HasLeagueBadges(void)
{
    return HorizonSave_GetBadges(HORIZON_REGION_HOENN) == 0xFF;
}

#ifdef HORIZON_M4_JOHTO_MAPS
#include "horizon_gba_trainer_ids.h"
#ifdef HORIZON_GBA_NATIVE
#include "constants/opponents.h"
_Static_assert(TRAINER_HORIZON_BARRY == TRAINER_HORIZON_SINNOH_BARRY_LEGACY_SLOT,
    "The legacy Barry ID must continue to resolve to his saved defeat slot");
#endif

_Static_assert(TRAINER_HORIZON_KANTO_LAST - TRAINER_HORIZON_KANTO_FIRST + 1
    == HORIZON_SAVE_TRAINER_SLOTS_PER_REGION - 1, "Kanto defeat slots must fit HZSV");
_Static_assert(TRAINER_HORIZON_SINNOH_FIRST == TRAINER_HORIZON_KANTO_LAST + 1
    && TRAINER_HORIZON_SINNOH_LAST - TRAINER_HORIZON_SINNOH_FIRST + 1
    == HORIZON_SAVE_TRAINER_SLOTS_PER_REGION - 1, "Sinnoh opponent range must fit HZSV");
_Static_assert(TRAINER_HORIZON_SINNOH_RESERVED - TRAINER_HORIZON_SINNOH_FIRST + 1
    == TRAINER_HORIZON_SINNOH_BARRY_LEGACY_SLOT, "Sinnoh must reserve the legacy Barry save slot");

#ifdef HORIZON_M5_WORLD
_Static_assert(TRAINER_HORIZON_JOHTO_M5_FIRST == TRAINER_HORIZON_WORLD_LAST + 1,
    "Johto additions must follow the World Stadium IDs");
_Static_assert(TRAINER_HORIZON_JOHTO_SILVER_AZALEA == TRAINER_HORIZON_JOHTO_M5_LAST + 1,
    "Johto story opponents must follow the Johto route trainers");
_Static_assert(TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST >= TRAINER_HORIZON_KANTO_FIRST
    && TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST + TRAINER_HORIZON_JOHTO_CLAIR_REMATCH - TRAINER_HORIZON_JOHTO_M5_FIRST
        < HORIZON_SAVE_TRAINER_SLOTS_PER_REGION, "Johto additions must fit unused HZSV slots");
_Static_assert(TRAINER_HORIZON_M14_JOHTO_FIRST == TRAINER_HORIZON_M92_LAST + 1
    && HORIZON_M14_JOHTO_SAVE_LAST < 855, "M14 overlaps a legacy Johto opponent");
_Static_assert(TRAINER_HORIZON_M92_FIRST == TRAINER_HORIZON_JOHTO_CLAIR_REMATCH + 1
    && HORIZON_M92_TRAINER_SAVE_FIRST > TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST
        + TRAINER_HORIZON_JOHTO_CLAIR_REMATCH - TRAINER_HORIZON_JOHTO_M5_FIRST
    && HORIZON_M92_TRAINER_SAVE_FIRST + TRAINER_HORIZON_M92_LAST - TRAINER_HORIZON_M92_FIRST
        < HORIZON_SAVE_TRAINER_SLOTS_PER_REGION, "M9.2 must use distinct Johto defeat slots");
#endif

static u16 OpponentDefeatSlot(u8 region, u16 opponent)
{
    if (region == HORIZON_REGION_KANTO)
    {
        if (opponent >= TRAINER_HORIZON_KANTO_FIRST && opponent <= TRAINER_HORIZON_KANTO_LAST)
            return opponent - TRAINER_HORIZON_KANTO_FIRST + 1;
    }
    else if (region == HORIZON_REGION_SINNOH)
    {
        if (opponent == TRAINER_HORIZON_SINNOH_BARRY_LEGACY_SLOT)
            return TRAINER_HORIZON_SINNOH_BARRY_LEGACY_SLOT;
        if (opponent >= TRAINER_HORIZON_SINNOH_FIRST && opponent <= TRAINER_HORIZON_SINNOH_LAST
         && opponent != TRAINER_HORIZON_SINNOH_RESERVED)
            return opponent - TRAINER_HORIZON_SINNOH_FIRST + 1;
    }
#ifdef HORIZON_M5_WORLD
    else if (region == HORIZON_REGION_JOHTO && opponent >= TRAINER_HORIZON_M14_JOHTO_FIRST
             && opponent <= TRAINER_HORIZON_M14_JOHTO_LAST)
    {
        return HORIZON_M14_JOHTO_SAVE_FIRST + opponent - TRAINER_HORIZON_M14_JOHTO_FIRST;
    }
    else if (region == HORIZON_REGION_JOHTO && opponent >= TRAINER_HORIZON_M92_FIRST
             && opponent <= TRAINER_HORIZON_M92_LAST)
    {
        return HORIZON_M92_TRAINER_SAVE_FIRST + opponent - TRAINER_HORIZON_M92_FIRST;
    }
    else if (region == HORIZON_REGION_JOHTO && opponent >= TRAINER_HORIZON_JOHTO_M5_FIRST
             && opponent <= TRAINER_HORIZON_JOHTO_CLAIR_REMATCH)
    {
        return TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST + opponent - TRAINER_HORIZON_JOHTO_M5_FIRST;
    }
#endif
    else if (opponent > 0 && opponent < TRAINER_HORIZON_KANTO_FIRST)
    {
#ifdef HORIZON_M5_WORLD
        if ((region == HORIZON_REGION_JOHTO && (opponent < 855
             || opponent == TRAINER_HORIZON_SINNOH_BARRY_LEGACY_SLOT))
         || (region == HORIZON_REGION_HOENN && opponent >= 855))
            return HORIZON_SAVE_TRAINER_SLOTS_PER_REGION;
#endif
        return opponent;
    }
    return HORIZON_SAVE_TRAINER_SLOTS_PER_REGION;
}

bool8 HorizonM4_GetOpponentDefeated(u8 region, u16 opponent)
{
    return HorizonSave_GetTrainerDefeated(region, OpponentDefeatSlot(region, opponent));
}

bool8 HorizonM4_SetOpponentDefeated(u8 region, u16 opponent, bool8 defeated)
{
    return HorizonSave_SetTrainerDefeated(region, OpponentDefeatSlot(region, opponent), defeated);
}

bool8 HorizonM4_HasIndigoLeagueBadges(void)
{
    return HorizonSave_GetBadges(HORIZON_REGION_JOHTO) == 0xFF
        || HorizonSave_GetBadges(HORIZON_REGION_KANTO) == 0xFF;
}
#ifdef HORIZON_GBA_NATIVE
#include "constants/maps.h"
#else
#include "horizon_johto_maps.h"
#endif
#include "horizon_gba_field_actions.h"

u16 HorizonM4_CountJohtoBadges(void)
{
    u8 badges = HorizonSave_GetBadges(HORIZON_REGION_JOHTO);
    u16 count = 0;
    for (; badges != 0; badges &= badges - 1)
        count++;
    return count;
}

bool8 HorizonM4_RadioTowerOpen(void)
{
    return HorizonM4_CountJohtoBadges() >= 7;
}

bool8 HorizonM4_HasIndigoVictory(void)
{
    return HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN);
}

bool8 HorizonM4_RecordIndigoVictory(void)
{
    /* This is a league victory, not Red's career qualification. */
    if (!HorizonM4_HasIndigoLeagueBadges())
        return 0;
    for (u16 trainer = 876; trainer <= 880; trainer++)
        if (!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, trainer))
            return 0;
    return HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, 1);
}

HorizonGateResult HorizonM4_JohtoGate(u16 current, u16 destination)
{
#define STORY(bit) HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_##bit)
    switch (destination)
    {
    case MAP_JOHTO_AZALEA_TOWN_GYM:
    case MAP_JOHTO_AZALEA_TOWN_GYM_ARENA:
        HORIZON_GATE(!STORY(PROTON), HorizonM84b_BugsyDoor);
    case MAP_JOHTO_ILEX_FOREST_NORTH_GATEHOUSE:
    case MAP_JOHTO_ROUTE34:
        HORIZON_GATE(current == MAP_JOHTO_ILEX_FOREST && !STORY(CUT), HorizonM84b_IlexDoor);
    case MAP_JOHTO_ROUTE37:
        HORIZON_GATE(!STORY(SUDOWOODO), HorizonM84b_TreeDoor);
    case MAP_JOHTO_ECRUTEAK_CITY_GYM:
        HORIZON_GATE(!STORY(BEASTS), HorizonM84b_MortyDoor);
    case MAP_JOHTO_OLIVINE_CITY_GYM:
        HORIZON_GATE(!STORY(JASMINE), HorizonM84b_JasmineDoor);
    case MAP_JOHTO_MAHOGANY_TOWN_GYM:
    case MAP_JOHTO_MAHOGANY_TOWN_GYM_ROOM2:
    case MAP_JOHTO_MAHOGANY_TOWN_GYM_LEADER_ROOM:
        HORIZON_GATE(!STORY(SIGNAL), HorizonM84b_PryceDoor);
    case MAP_JOHTO_ROCKET_HQ_B1F:
        HORIZON_GATE(!STORY(RAGE), HorizonM84b_LakeDoor);
    case MAP_JOHTO_RADIO_TOWER_1F:
    case MAP_JOHTO_RADIO_TOWER_2F:
    case MAP_JOHTO_RADIO_TOWER_3F:
    case MAP_JOHTO_RADIO_TOWER_4F:
    case MAP_JOHTO_RADIO_TOWER_5F:
    case MAP_JOHTO_RADIO_TOWER_OBSERVATION_DECK:
        HORIZON_GATE(!HorizonM4_RadioTowerOpen(), HorizonM84b_RadioDoor);
#ifdef HORIZON_M5_WORLD
    case MAP_JOHTO_BLACKTHORN_CITY:
        HORIZON_GATE(current == MAP_JOHTO_ROUTE45 && !STORY(ROCKET_CLIMAX), HorizonM84b_IceDoor);
#endif
    case MAP_JOHTO_ROUTE44:
    case MAP_JOHTO_ICE_PATH_1F:
        HORIZON_GATE(!STORY(ROCKET_CLIMAX), HorizonM84b_IceDoor);
    case MAP_JOHTO_DRAGONS_DEN_ENTRANCE:
    case MAP_JOHTO_DRAGONS_DEN_1F:
    case MAP_JOHTO_DRAGONS_DEN_SHRINE:
        HORIZON_GATE(!STORY(CLAIR), HorizonM84b_DenDoor);
#if defined(HORIZON_M5_WORLD) && defined(HORIZON_GBA_NATIVE)
    case MAP_JOHTO_VICTORY_ROAD_1F:
        HORIZON_GATE(current == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE && !HorizonM4_HasIndigoLeagueBadges(),
                     HorizonKanto_IndigoDoor);
#endif
    case MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM:
        HORIZON_GATE(!HorizonM4_HasIndigoLeagueBadges(), HorizonKanto_IndigoDoor);
    case MAP_JOHTO_INDIGO_PLATEAU_KOGA_ROOM:
        HORIZON_GATE(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 876), HorizonM84b_WillDoor);
    case MAP_JOHTO_INDIGO_PLATEAU_BRUNO_ROOM:
        HORIZON_GATE(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 877), HorizonM84b_KogaDoor);
    case MAP_JOHTO_INDIGO_PLATEAU_KAREN_ROOM:
        HORIZON_GATE(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 878), HorizonM84b_BrunoDoor);
    case MAP_JOHTO_INDIGO_PLATEAU_LANCE_ROOM:
        HORIZON_GATE(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 879), HorizonM84b_KarenDoor);
    case MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME:
        HORIZON_GATE(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 880), HorizonM84b_LanceDoor);
    default: return 0;
    }
#undef STORY
}

bool8 HorizonM4_BlocksJohtoTransition(u16 current, u16 destination)
{
    return HorizonM4_JohtoGate(current, destination) != 0;
}

#endif

#ifdef HORIZON_GBA_NATIVE
#include "constants/items.h"
#include "constants/opponents.h"
#include "constants/species.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "horizon_gba_field_actions.h"
#include "roamer.h"
#include "pokemon.h"

u16 HorizonM4_HoennGift(void)
{
    static const enum Item hms[] =
    {
        [HORIZON_ACTION_CUT] = ITEM_HM_CUT,
        [HORIZON_ACTION_FLY] = ITEM_HM_FLY,
        [HORIZON_ACTION_SURF] = ITEM_HM_SURF,
        [HORIZON_ACTION_STRENGTH] = ITEM_HM_STRENGTH,
        [HORIZON_ACTION_FLASH] = ITEM_HM_FLASH,
        [HORIZON_ACTION_ROCK_SMASH] = ITEM_HM_ROCK_SMASH,
        [HORIZON_ACTION_WATERFALL] = ITEM_HM_WATERFALL,
        [HORIZON_ACTION_DIVE] = ITEM_HM_DIVE,
    };
    enum Item item = gSpecialVar_0x8000;

    for (u8 action = 0; action < ARRAY_COUNT(hms); action++)
        if (item == hms[action] && HorizonSave_HasFieldAction(action))
            return ITEM_RARE_CANDY;

    return item;
}

#ifdef HORIZON_M4_JOHTO_MAPS
_Static_assert(TRAINER_LANCE + 1 == TRAINER_HORIZON_KANTO_FIRST, "Kanto opponent range overlaps existing opponents");
_Static_assert(TRAINERS_COUNT <= MAX_TRAINERS_COUNT, "opponents and partners overlap");
_Static_assert(TRAINER_HORIZON_KANTO_LAST < MAX_TRAINERS_COUNT, "Kanto opponents and partners overlap");
_Static_assert(TRAINER_FLAGS_END == 0x85F, "native trainer and system flags must keep their IDs");

#include "constants/event_objects.h"
#include "fieldmap.h"

bool8 HorizonM4_ShouldSkipSavedMapView(void)
{
    u8 group = gSaveBlock1Ptr->location.mapGroup;

#ifdef HORIZON_M5_WORLD
    if (group == HORIZON_M5_STADIUM_GROUP)
        return TRUE;
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    extern bool8 HorizonSinnoh_IsGymMap(u16 map);
    if ((group == 0x4D && (u8)gSaveBlock1Ptr->location.mapNum <= 0x0D)
     || HorizonSinnoh_IsGymMap((group << 8) | (u8)gSaveBlock1Ptr->location.mapNum))
        return TRUE;
#endif
#ifdef HORIZON_M4_KANTO_MAPS
    if (HorizonM4_IsChangedKantoMap((group << 8) | gSaveBlock1Ptr->location.mapNum))
        return TRUE;
#endif
    return group == MAP_GROUP(MAP_JOHTO_NEW_BARK_TOWN)
        || group == MAP_GROUP(MAP_JOHTO_GOLDENROD_CITY_FLOWER_SHOP);
}

void HorizonM4_SyncRoute36Templates(void)
{
    u8 mapNum = gSaveBlock1Ptr->location.mapNum;
    u8 mapGroup = gSaveBlock1Ptr->location.mapGroup;

    // Cold Continue can restore positions and hide flags from the old map.
    for (u8 i = 0; i < gMapHeader.events->objectEventCount; i++)
    {
        struct ObjectEventTemplate *object = &gSaveBlock1Ptr->objectEventTemplates[i];
        if (object->localId != LOCALID_JOHTO_ROUTE36_SUDOWOODO
         && object->localId != LOCALID_JOHTO_ROUTE36_ROCK_SMASH)
            continue;

        const struct ObjectEventTemplate *current = &gMapHeader.events->objectEvents[object->localId - 1];
        object->flagId = current->flagId;
        object->script = current->script;
#ifdef HORIZON_M5_WORLD
        if (object->localId == LOCALID_JOHTO_ROUTE36_SUDOWOODO
            && HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SUDOWOODO))
        {
            // The SquirtBottle still works by the verge after the road opens.
            object->x = 38;
            object->y = 18;
        }
        else
#endif
        {
            object->x = current->x;
            object->y = current->y;
        }

        u8 eventId;
        if (!TryGetObjectEventIdByLocalIdAndMap(object->localId, mapNum, mapGroup, &eventId)
         && (gObjectEvents[eventId].currentCoords.x != object->x + MAP_OFFSET
          || gObjectEvents[eventId].currentCoords.y != object->y + MAP_OFFSET))
            TryMoveObjectEventToMapCoords(object->localId, mapNum, mapGroup, object->x, object->y);
    }
}

u16 HorizonM4_HasJohtoBadge(void)
{
    return gSpecialVar_0x8004 < 8 && !!(HorizonSave_GetBadges(HORIZON_REGION_JOHTO) & (1u << gSpecialVar_0x8004));
}

u16 HorizonM4_JohtoGift(void)
{
    u8 action = gSpecialVar_0x8004;
    static const u16 items[] = {ITEM_HM_CUT, ITEM_HM_FLY, ITEM_HM_SURF,
        ITEM_HM_STRENGTH, ITEM_HM_FLASH, ITEM_HM_ROCK_SMASH, ITEM_HM_WATERFALL,
        ITEM_HM_DIVE, ITEM_HORIZON_WHIRLPOOL};
    if (action >= ARRAY_COUNT(items))
        return 0;
    return HorizonSave_HasFieldAction(action) ? ITEM_RARE_CANDY : items[action];
}

u16 HorizonM4_GrantJohtoBadge(void)
{
    u8 badge = gSpecialVar_0x8004;
    u16 trainer = badge == 0 ? TRAINER_FALKNER : 864 + badge;
    return badge < 8 && HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, trainer)
        && (badge != 7 || HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_CLAIR))
        && HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, badge);
}

u16 HorizonM4_IndigoBegin(void)
{
    if (!HorizonM4_HasIndigoLeagueBadges())
        return 0;
    for (u16 trainer = TRAINER_WILL; trainer <= TRAINER_LANCE; trainer++)
        HorizonSave_SetTrainerDefeated(HORIZON_REGION_JOHTO, trainer, FALSE);
    return TRUE;
}

void HorizonM4_RedGyarados(void)
{
    bool32 shiny = TRUE;
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_IS_SHINY, &shiny);
}

u16 HorizonM4_IndigoRecord(void)
{
    return HorizonM4_RecordIndigoVictory();
}
#endif

#ifdef HORIZON_M5_WORLD
u8 HorizonM5_HoennRoamerLevel(void)
{
    u32 level = HorizonRules_LegendaryLevel(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount(),
                                           40, 3, 82);
    return level == HORIZON_RULES_INVALID ? 40 : level;
}
#endif

u16 HorizonM4_StartHoennRoamer(void)
{
    u16 choice = gSpecialVar_0x8004;
    if (!FlagGet(FLAG_SYS_GAME_CLEAR) || FlagGet(FLAG_LATIOS_OR_LATIAS_ROAMING) || choice > 1)
        return 0;
#ifdef HORIZON_M5_WORLD
    u8 level = HorizonM5_HoennRoamerLevel();
#else
    const u8 level = 40;
#endif
    if (!TryAddRoamer(choice == 0 ? SPECIES_LATIAS : SPECIES_LATIOS, level))
        return 0;

    VarSet(VAR_ROAMER_POKEMON, choice);
    FlagSet(FLAG_LATIOS_OR_LATIAS_ROAMING);
    return TRUE;
}
#endif
#endif

#if defined(HORIZON_GBA_NATIVE) && defined(HORIZON_M4_KANTO_MAPS)
#include "field_player_avatar.h"
#include "horizon_gba_kanto_story.h"
#include "overworld.h"

bool8 HorizonM4_IsWildEncounterAt(s16 x, s16 y, u8 type, bool8 original)
{
    u16 map = (gSaveBlock1Ptr->location.mapGroup << 8) | gSaveBlock1Ptr->location.mapNum;
#ifdef HORIZON_M5_WORLD
    // Morti shares these normal and mountain-top floors with indoor maps.
    // Apply cave encounters locally, without changing the shared bank.
    if (map == MAP_SINNOH_OREBURGH_MINE_B1F && type == 1 && !MapGridGetCollisionAt(x, y))
    {
        u8 behavior = MapGridGetMetatileBehaviorAt(x, y);
        return behavior == MB_NORMAL || behavior == MB_MOUNTAIN_TOP || original;
    }
#endif
    return HorizonM4_EncounterEligible(map, MapGridGetMetatileAttributeAt(x, y, METATILE_ATTRIBUTES_ALL), type, original);
}

bool8 HorizonM4_IsPlayerWildEncounter(u8 type, bool8 original)
{
    s16 x, y;
    PlayerGetDestCoords(&x, &y);
    return HorizonM4_IsWildEncounterAt(x, y, type, original);
}

static bool8 IsPalletMap(u16 map)
{
    return map == MAP_PALLET_TOWN || map == MAP_PALLET_TOWN_PLAYERS_HOUSE_1F
        || map == MAP_PALLET_TOWN_PLAYERS_HOUSE_2F || map == MAP_PALLET_TOWN_RIVALS_HOUSE
        || map == MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB
        || map == MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F || map == MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F;
}

void HorizonM4_OnKantoWarpArrival(void)
{
    u16 map = (gSaveBlock1Ptr->location.mapGroup << 8) | gSaveBlock1Ptr->location.mapNum;
    if (IsPalletMap(map))
    {
        /* A fresh warp has loaded ROM geometry, never a legacy viewport. */
        FlagSet(FLAG_VISITED_KANTO_PALLET_TOWN);
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_M4_KANTO_MIGRATED, TRUE);
    }
}

static void RelocateRetiredPierWarp(struct WarpData *warp)
{
    if (warp->mapGroup == MAP_GROUP(MAP_PALLET_TOWN) && warp->mapNum == MAP_NUM(MAP_PALLET_TOWN)
        && ((warp->x >= 10 && warp->x <= 11 && warp->y >= 17) || warp->y >= 20))
    {
        warp->warpId = WARP_ID_NONE;
        warp->x = 6;
        warp->y = 15;
    }
}

void HorizonM4_MigratePalletSave(void)
{
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    u16 map = (save->location.mapGroup << 8) | save->location.mapNum;
    if (HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SHORE_MIGRATED))
        return;

    // Old arrival receipts stay historical and never discover Vermilion.
    if (IsPalletMap(map) || HorizonSave_HasReachedTransfer(HORIZON_REGION_KANTO, 0x02000002u))
        FlagSet(FLAG_VISITED_KANTO_PALLET_TOWN);
    if (map == MAP_PALLET_TOWN)
    {
        if ((save->pos.x >= 10 && save->pos.x <= 11 && save->pos.y >= 17) || save->pos.y >= 20)
        {
            save->pos.x = 6;
            save->pos.y = 15;
        }
        save->mapLayoutId = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(map), MAP_NUM(map))->mapLayoutId;
    }
    RelocateRetiredPierWarp(&save->location);
    RelocateRetiredPierWarp(&save->continueGameWarp);
    RelocateRetiredPierWarp(&save->dynamicWarp);
    RelocateRetiredPierWarp(&save->lastHealLocation);
    RelocateRetiredPierWarp(&save->escapeWarp);
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_M4_KANTO_MIGRATED, TRUE);
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SHORE_MIGRATED, TRUE);
    HorizonSave_PrepareForCommit();
}
#endif

#if defined(HORIZON_GBA_NATIVE) && defined(HORIZON_M4_SINNOH_FOUNDATION)
#include "constants/event_object_movement.h"
#include "constants/event_objects.h"
#include "constants/maps.h"
#include "constants/metatile_behaviors.h"
#include "metatile_behavior.h"
#include "event_object_movement.h"
#include "fieldmap.h"
#include "field_player_avatar.h"
#include "horizon_sinnoh_centers.h"
#include "overworld.h"

enum
{
#ifdef HORIZON_M5_WORLD
    ROUTE219_SHORE_X = 14,
    ROUTE219_SHORE_Y = 13,
#else
    ROUTE219_SHORE_X = 12,
    ROUTE219_SHORE_Y = 14,
#endif
};

static bool8 IsRoute219(const struct WarpData *warp)
{
    return HorizonWorld_PackMapId(warp->mapGroup, warp->mapNum) == MAP_SINNOH_ROUTE219;
}

static bool8 IsRetiredRoute219Pier(s16 x, s16 y)
{
    return x >= 12 && x <= 13 && y >= 14 && y <= 20;
}

static void SetRoute219ShoreWarp(struct WarpData *warp)
{
    warp->warpId = WARP_ID_NONE;
    warp->x = ROUTE219_SHORE_X;
    warp->y = ROUTE219_SHORE_Y;
}

bool8 HorizonM4_MigrateSinnohSave(void)
{
    if (HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_SHORE_MIGRATED))
        return FALSE;

    struct SaveBlock1 *save = gSaveBlock1Ptr;
    struct WarpData *warps[] = {
        &save->location, &save->continueGameWarp, &save->dynamicWarp,
        &save->lastHealLocation, &save->escapeWarp,
    };
    bool8 relocate = FALSE;
    if (IsRoute219(&save->location))
    {
        save->mapLayoutId = Overworld_GetMapHeaderByGroupAndId(
            save->location.mapGroup, save->location.mapNum)->mapLayoutId;
        // Continue has already decoded the saved object graphics IDs into RAM.
        u16 surfGraphics = GetPlayerAvatarGraphicsIdByStateIdAndGender(
            PLAYER_AVATAR_STATE_SURFING, gSaveBlock2Ptr->playerGender);
        bool8 surfing = FALSE;
        for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
        {
            struct ObjectEvent *object = &gObjectEvents[i];
            if (!object->active)
                continue;
            if (object->isPlayer)
                surfing = object->graphicsId == surfGraphics;
            else if (object->localId == 1 && object->graphicsId == OBJ_EVENT_GFX_SAILOR
                  && object->mapGroup == MAP_GROUP(MAP_SINNOH_ROUTE219)
                  && object->mapNum == MAP_NUM(MAP_SINNOH_ROUTE219))
                object->active = FALSE;
        }
        bool8 onShore = save->pos.x == ROUTE219_SHORE_X && save->pos.y == ROUTE219_SHORE_Y;
        relocate = IsRetiredRoute219Pier(save->pos.x, save->pos.y) && (!surfing || onShore);
        if (relocate)
        {
            save->pos.x = ROUTE219_SHORE_X;
            save->pos.y = ROUTE219_SHORE_Y;
            SetRoute219ShoreWarp(&save->location);
        }
    }

    for (u8 i = 0; i < ARRAY_COUNT(warps); i++)
        if (IsRoute219(warps[i]) && (warps[i]->warpId >= 0 || IsRetiredRoute219Pier(warps[i]->x, warps[i]->y)))
            SetRoute219ShoreWarp(warps[i]);

    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_SHORE_MIGRATED, TRUE);
    HorizonSave_PrepareForCommit();
    return relocate;
}

void HorizonM4_SyncSinnohShoreObjects(void)
{
    struct Coords16 tile = {ROUTE219_SHORE_X + MAP_OFFSET, ROUTE219_SHORE_Y + MAP_OFFSET};
    u8 elevation = MapGridGetElevationAt(tile.x, tile.y);
    u8 behavior = MapGridGetMetatileBehaviorAt(tile.x, tile.y);
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        struct ObjectEvent *object = &gObjectEvents[i];
        if (!object->active || (!object->isPlayer && object->localId != OBJ_EVENT_ID_FOLLOWER))
            continue;

        object->initialCoords = tile;
        object->currentCoords = tile;
        object->previousCoords = tile;
        object->currentElevation = elevation;
        object->previousElevation = elevation;
        object->currentMetatileBehavior = behavior;
        object->previousMetatileBehavior = behavior;
        object->facingDirection = DIR_NORTH;
        object->movementDirection = DIR_NORTH;
        object->previousMovementDirection = DIR_NORTH;
        object->movementActionId = MOVEMENT_ACTION_NONE;
        object->playerCopyableMovement = COPY_MOVE_NONE;
        if (object->isPlayer)
            object->graphicsId = GetPlayerAvatarGraphicsIdByStateIdAndGender(
                PLAYER_AVATAR_STATE_NORMAL, gSaveBlock2Ptr->playerGender);
    }
}

void HorizonM4_SyncSinnohMapObjects(void)
{
    extern void HorizonSinnoh_SyncGifts(void);
    HorizonSinnoh_SyncGifts();
    extern void HorizonSinnoh_CampaignSync(void);
    HorizonSinnoh_CampaignSync();
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    struct WarpData *heal = &save->lastHealLocation;
    if (HorizonWorld_PackMapId(heal->mapGroup, heal->mapNum) == MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F
     && heal->x == 8 && heal->y == 9)
    {
        heal->x = 7;
        heal->y = 4;
    }

    u16 map = HorizonWorld_PackMapId(save->location.mapGroup, save->location.mapNum);
    extern bool8 HorizonSinnoh_IsCampaignMap(u16 map);
    if(HorizonSinnoh_IsCampaignMap(map)) LoadObjEventTemplatesFromHeader();
#ifdef HORIZON_M5_WORLD
    // Older lake saves had no hide flag on local ID 1.
    if (map == MAP_SINNOH_VERITY_CAVERN || map == MAP_SINNOH_ACUITY_CAVERN || map == MAP_SINNOH_VALOR_CAVERN)
        save->objectEventTemplates[0] = gMapHeader.events->objectEvents[0];
#endif
    switch (map)
    {
    case 0x5143: // Oreburgh Gate: Rock Smash hiker
    case 0x502D: // Eterna street: Cynthia
    case 0x513A: // Solaceon Ruins room 7: Defog ball
    case 0x506A: // Veilstone Warehouse: Fly ball
    case 0x523F: // Celestic Ruins: elder
    case 0x5149: // Iron Island: Riley
    case 0x5218: // Route 217 house: local pickup acknowledgment
    case 0x5217: // Route 217: dropped Rock Climb guide
    case 0x5070: // Sunyshore beach: Jasmine
    case MAP_SINNOH_CANALAVE_CITY:
    case HORIZON_SINNOH_HARBOR:
#define CENTER_CASE(id) case id:
    HORIZON_SINNOH_REFRESH_CENTERS(CENTER_CASE)
#undef CENTER_CASE
        break;
    default:
        return;
    }

    // Only the two legacy Sandgem floors changed layout IDs.
    bool8 remodeled = ((map == MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F
                    || map == MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F)
                    && save->mapLayoutId != gMapHeader.mapLayoutId);
    if (remodeled)
    {
        save->mapLayoutId = gMapHeader.mapLayoutId;
        gMapHeader.mapLayout = GetMapLayout(save->mapLayoutId);
        save->pos.x = 7;
        save->pos.y = map == MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F ? 4 : 7;
    }
    LoadObjEventTemplatesFromHeader();
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        struct ObjectEvent *object = &gObjectEvents[i];
        if (!object->active)
            continue;
        if (object->isPlayer || object->localId == OBJ_EVENT_ID_FOLLOWER)
        {
            if (remodeled)
            {
                ShiftObjectEventCoords(object, save->pos.x + MAP_OFFSET, save->pos.y + MAP_OFFSET);
                ShiftStillObjectEventCoords(object);
                object->currentElevation = 3;
                object->previousElevation = 3;
                object->currentMetatileBehavior = MB_NORMAL;
                object->previousMetatileBehavior = MB_NORMAL;
            }
        }
        else if (object->mapGroup == save->location.mapGroup && object->mapNum == save->location.mapNum
              && object->localId > 0 && object->localId <= gMapHeader.events->objectEventCount)
        {
            const struct ObjectEventTemplate *actor = &gMapHeader.events->objectEvents[object->localId - 1];
            if (FlagGet(actor->flagId))
            {
                object->active = FALSE;
                continue;
            }
#ifdef HORIZON_M5_WORLD
            // An older Canalave save can still contain the retired boat attendant.
            if (map == HORIZON_SINNOH_HARBOR && object->localId == 2
             && save->pos.x == actor->x && save->pos.y == actor->y)
            {
                object->active = FALSE;
                continue;
            }
#endif
            object->graphicsId = actor->graphicsId;
            ShiftObjectEventCoords(object, actor->x + MAP_OFFSET, actor->y + MAP_OFFSET);
            ShiftStillObjectEventCoords(object);
        }
        else
        {
            object->active = FALSE;
        }
    }
}

/* Continue must inspect the live grid AFTER LoadSavedMapView and GymLoad:
 * the base layout alone cannot describe clock water, flooded terraces or
 * rotated gear walls. All puzzle rooms share the safe south entrance. */
void HorizonM4_EnsureSinnohGymLanding(void)
{
    extern bool8 HorizonSinnoh_IsGymMap(u16 map);
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    u16 map = HorizonWorld_PackMapId(save->location.mapGroup, save->location.mapNum);
    if (!HorizonSinnoh_IsGymMap(map)) return;
    s16 x = save->pos.x + MAP_OFFSET, y = save->pos.y + MAP_OFFSET;
#ifdef HORIZON_M5_WORLD
    const struct MapLayout *layout = gMapHeader.mapLayout;
    bool8 invalid = layout == NULL || save->pos.x < 0 || save->pos.x >= layout->width
        || save->pos.y < 0 || save->pos.y >= layout->height
        || MapGridGetCollisionAt(x,y) != 0 || MapGridGetElevationAt(x,y) == 1
        || MetatileBehavior_IsSurfableWaterOrUnderwater(MapGridGetMetatileBehaviorAt(x,y));
    if (!invalid) return;
    s16 safeX = 6, safeY = 12;
    if (gMapHeader.events != NULL && gMapHeader.events->warpCount > 0)
    {
        const struct WarpEvent *exitWarp = NULL;
        for (u8 wi = 0; wi < gMapHeader.events->warpCount; wi++)
        {
            const struct WarpEvent *w = &gMapHeader.events->warps[wi];
            u16 dest = HorizonWorld_PackMapId(w->mapGroup, w->mapNum);
            if (!HorizonSinnoh_IsGymMap(dest))
            {
                exitWarp = w;
                break;
            }
            if (exitWarp == NULL || w->y > exitWarp->y)
                exitWarp = w;
        }
        safeX = exitWarp->x;
        safeY = (exitWarp->y > 0 && MapGridGetCollisionAt(exitWarp->x + MAP_OFFSET, exitWarp->y - 1 + MAP_OFFSET) == 0)
            ? exitWarp->y - 1 : exitWarp->y;
    }
    save->mapLayoutId = gMapHeader.mapLayoutId;
    save->pos.x = safeX;
    save->pos.y = safeY;
    x = safeX + MAP_OFFSET;
    y = safeY + MAP_OFFSET;
#else
    bool8 invalid = save->pos.x < 2 || save->pos.x > 22 || save->pos.y < 3 || save->pos.y > 22
        || MapGridGetCollisionAt(x,y) != 0 || MapGridGetElevationAt(x,y) == 1
        || MetatileBehavior_IsSurfableWaterOrUnderwater(MapGridGetMetatileBehaviorAt(x,y));
    if (!invalid) return;
    save->mapLayoutId = gMapHeader.mapLayoutId;
    save->pos.x = 12;
    save->pos.y = 21;
    x = 12 + MAP_OFFSET;
    y = 21 + MAP_OFFSET;
#endif
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        struct ObjectEvent *object = &gObjectEvents[i];
        if (!object->active || (!object->isPlayer && object->localId != OBJ_EVENT_ID_FOLLOWER)) continue;
        ShiftObjectEventCoords(object,x,y);
        ShiftStillObjectEventCoords(object);
        object->initialCoords = object->currentCoords;
        object->currentElevation = object->previousElevation = MapGridGetElevationAt(x,y);
        object->currentMetatileBehavior = object->previousMetatileBehavior = MapGridGetMetatileBehaviorAt(x,y);
        object->facingDirection = object->movementDirection = object->previousMovementDirection = DIR_NORTH;
        if (object->isPlayer)
            object->graphicsId = GetPlayerAvatarGraphicsIdByStateIdAndGender(
                PLAYER_AVATAR_STATE_NORMAL, gSaveBlock2Ptr->playerGender);
        object->movementActionId = MOVEMENT_ACTION_NONE;
        object->playerCopyableMovement = COPY_MOVE_NONE;
        object->heldMovementActive = FALSE;
        object->heldMovementFinished = FALSE;
        object->singleMovementActive = FALSE;
        object->frozen = FALSE;
    }
}
#endif
