#ifdef HORIZON_M4_KANTO_MAPS
#include "horizon_gba_kanto_story.h"

#include "battle.h"
#include "constants/maps.h"
#include "constants/flags.h"
#include "constants/metatile_behaviors.h"
#include "constants/opponents.h"
#include "constants/species.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "fieldmap.h"
#include "constants/event_objects.h"
#include "horizon_gba_field_actions.h"
#include "horizon_johto_maps.h"
#include "overworld.h"
#include "pokemon.h"
#include "string_util.h"
#include "horizon_kanto_campaign_maps.h"

#define STORY(name) HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_##name)

u8 HorizonKanto_CountBadges(void)
{
    u8 count = 0;
    for (u8 badges = HorizonSave_GetBadges(HORIZON_REGION_KANTO); badges; badges &= badges - 1)
        count++;
    return count;
}

enum HorizonKantoClimax HorizonKanto_FirstClimax(void)
{
    if (STORY(SILPH_FIRST))
        return HORIZON_KANTO_CLIMAX_SILPH;
    // Supports imported saves from before the ordering receipt existed.
    if (STORY(RADIO_FIRST) || HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_ROCKET_CLIMAX))
        return HORIZON_KANTO_CLIMAX_RADIO;
    return HORIZON_KANTO_CLIMAX_NONE;
}

void HorizonKanto_RecordRadioClimax(void)
{
    if (!STORY(SILPH_FIRST) && !STORY(RADIO_FIRST) && HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_ROCKET_CLIMAX))
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_RADIO_FIRST, TRUE);
}

bool8 HorizonKanto_CanRideTrain(void)
{
    return STORY(POWER) && STORY(TRAIN_PASS)
        && HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_ARRIVED)
        && HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_ARRIVED);
}

bool8 HorizonKanto_CanEnterMtSilver(void)
{
    return HorizonSave_GetBadges(HORIZON_REGION_JOHTO) == 0xFF
        && HorizonSave_GetBadges(HORIZON_REGION_KANTO) == 0xFF
        && HorizonM4_HasIndigoVictory();
}

u16 HorizonKanto_CaveOpen(void)
{
    return HorizonSave_GetTotalBadges() >= 16;
}

HorizonGateResult HorizonKanto_TransitionGate(u16 from, u16 to)
{
    switch (to)
    {
    case MAP_ROUTE22:
        HORIZON_GATE(from == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE
            && HorizonSave_GetStartRegion() != HORIZON_REGION_KANTO
            && !HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_ARRIVED), HorizonKanto_KantoEntry);
    case MAP_JOHTO_ROUTE26:
        HORIZON_GATE(from == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE
            && HorizonSave_GetStartRegion() != HORIZON_REGION_JOHTO
            && !HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_ARRIVED), HorizonKanto_JohtoEntry);
    case MAP_VIRIDIAN_CITY_GYM:
        HORIZON_GATE(HorizonKanto_CountBadges() < 7, HorizonKanto_BlueDoor);
    case MAP_VERMILION_CITY_GYM:
        HORIZON_GATE(!HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, MAP_GROUP(from), MAP_NUM(from)), HorizonKanto_CutDoor);
    case MAP_ROCKET_HIDEOUT_B1F:
    case MAP_ROCKET_HIDEOUT_B2F:
    case MAP_ROCKET_HIDEOUT_B3F:
    case MAP_ROCKET_HIDEOUT_B4F:
    case MAP_ROCKET_HIDEOUT_ELEVATOR:
        HORIZON_GATE(!STORY(POSTER), HorizonKanto_PosterDoor);
    case MAP_SILPH_CO_1F:
    case MAP_SILPH_CO_2F:
    case MAP_SILPH_CO_3F:
    case MAP_SILPH_CO_4F:
    case MAP_SILPH_CO_5F:
    case MAP_SILPH_CO_6F:
    case MAP_SILPH_CO_7F:
    case MAP_SILPH_CO_8F:
    case MAP_SILPH_CO_9F:
    case MAP_SILPH_CO_10F:
    case MAP_SILPH_CO_11F:
    case MAP_SILPH_CO_ELEVATOR:
        HORIZON_GATE(!STORY(HIDEOUT), HorizonKanto_SilphDoor);
    case MAP_SAFFRON_CITY_GYM:
        HORIZON_GATE(!STORY(SILPH), HorizonKanto_SaffronDoor);
    case MAP_DIGLETTS_CAVE_SOUTH_ENTRANCE:
        HORIZON_GATE(from == MAP_ROUTE11 && !STORY(SNORLAX), HorizonKanto_SnorlaxDoor);
    case MAP_CERULEAN_CAVE_1F:
        if (from == MAP_CERULEAN_CITY)
            HORIZON_GATE(!HorizonKanto_CaveOpen(), HorizonKanto_CaveDoor);
        // Fall through
    case MAP_CERULEAN_CAVE_2F:
    case MAP_CERULEAN_CAVE_B1F:
        HORIZON_GATE(!HorizonKanto_CaveOpen(), HorizonKanto_CaveNotice);
    case MAP_ROUTE23:
    case MAP_JOHTO_INDIGO_PLATEAU:
        HORIZON_GATE(!HorizonM4_HasIndigoLeagueBadges(), HorizonKanto_IndigoDoor);
    case HORIZON_MAP_JOHTO_MT_SILVER:
        HORIZON_GATE(!HorizonKanto_CanEnterMtSilver(), HorizonKanto_SilverDoor);
#ifdef HORIZON_M5_WORLD
    case HORIZON_MAP_KANTO_ROUTE28:
        HORIZON_GATE(from == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE && !HorizonKanto_CanEnterMtSilver(), HorizonKanto_SilverDoor);
    case MAP_DIGLETTS_CAVE_NORTH_ENTRANCE:
        HORIZON_GATE(from == MAP_ROUTE2 && !STORY(SNORLAX), HorizonKanto_SnorlaxDoor);
    case MAP_ROUTE11:
        HORIZON_GATE(from == MAP_DIGLETTS_CAVE_SOUTH_ENTRANCE && !STORY(SNORLAX), HorizonKanto_SnorlaxDoor);
    case MAP_JOHTO_MT_SILVER_OUTSIDE:
        HORIZON_GATE(from == HORIZON_MAP_KANTO_ROUTE28 && !HorizonKanto_CanEnterMtSilver(), HorizonKanto_SilverDoor);
#endif
    default:
        return FALSE;
    }
}

bool8 HorizonKanto_BlocksTransition(u16 from, u16 to)
{
    return HorizonKanto_TransitionGate(from, to) != 0;
}

u16 HorizonKanto_GetStoryFlag(void)
{
    return gSpecialVar_0x8004 <= HORIZON_KANTO_SHORE_MIGRATED
        && HorizonSave_GetFlag(HORIZON_REGION_KANTO, gSpecialVar_0x8004);
}

void HorizonKanto_SetStoryFlag(void)
{
    if (gSpecialVar_0x8004 >= HORIZON_KANTO_TM_BASE && gSpecialVar_0x8004 <= HORIZON_KANTO_SURGE_SWITCH)
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, gSpecialVar_0x8004, TRUE);
}

u16 HorizonKanto_RecordSilph(void)
{
    if (STORY(HIDEOUT) && HorizonM4_GetOpponentDefeated(HORIZON_REGION_KANTO, TRAINER_HORIZON_KANTO_SILPH))
    {
        enum HorizonKantoClimax first = HorizonKanto_FirstClimax();
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SILPH, TRUE);
        if (first == HORIZON_KANTO_CLIMAX_NONE)
            HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SILPH_FIRST, TRUE);
        else if (first == HORIZON_KANTO_CLIMAX_RADIO)
            HorizonKanto_RecordRadioClimax();
    }
    return HorizonKanto_FirstClimax();
}

u16 HorizonKanto_GrantBadge(void)
{
    u16 badge = gSpecialVar_0x8004;
    if (badge >= 8 || (badge == 7 && HorizonKanto_CountBadges() < 7))
        return FALSE;
    if (!HorizonM4_GetOpponentDefeated(HORIZON_REGION_KANTO, TRAINER_HORIZON_KANTO_BROCK + badge))
        return FALSE;
    return HorizonSave_GrantBadge(HORIZON_REGION_KANTO, badge);
}

u16 HorizonKanto_Gift(void)
{
    static const u16 items[] = {
        [HORIZON_ACTION_CUT] = ITEM_HM_CUT,
        [HORIZON_ACTION_FLY] = ITEM_HM_FLY,
        [HORIZON_ACTION_SURF] = ITEM_HM_SURF,
        [HORIZON_ACTION_STRENGTH] = ITEM_HM_STRENGTH,
        [HORIZON_ACTION_ROCK_SMASH] = ITEM_HM_ROCK_SMASH,
        [HORIZON_ACTION_WATERFALL] = ITEM_HM_WATERFALL,
        [HORIZON_ACTION_ROCK_CLIMB] = ITEM_HORIZON_ROCK_CLIMB,
    };
    u16 action = gSpecialVar_0x8004;
    if (action >= ARRAY_COUNT(items) || items[action] == ITEM_NONE)
        return ITEM_NONE;
    return HorizonSave_HasFieldAction(action) ? ITEM_RARE_CANDY : items[action];
}

#ifdef HORIZON_M5_WORLD
u16 HorizonKanto_SilverCounterstarter(void)
{
    static const u16 counters[] = {SPECIES_NONE, SPECIES_CHARMANDER, SPECIES_SQUIRTLE, SPECIES_BULBASAUR};
    return counters[HorizonEntry_GetChoice(HORIZON_REGION_KANTO)];
}

u16 HorizonKanto_HasBoulderBadge(void)
{
    return HorizonSave_HasBadge(HORIZON_REGION_KANTO, 0);
}
#endif

u16 HorizonKanto_StartSilverTheft(void)
{
#ifdef HORIZON_M5_WORLD
    u16 counterstarter = HorizonKanto_SilverCounterstarter();
    if (counterstarter == SPECIES_NONE || STORY(SILVER_THEFT) || HorizonSave_GetStartRegion() != HORIZON_REGION_KANTO)
        return FALSE;
    StringCopy(gStringVar1, GetSpeciesName(counterstarter));
#else
    static const u16 counters[] = {SPECIES_NONE, SPECIES_CHARMANDER, SPECIES_SQUIRTLE, SPECIES_BULBASAUR};
    u8 choice = HorizonEntry_GetChoice(HORIZON_REGION_KANTO);
    if (choice == 0 || STORY(SILVER_THEFT) || HorizonSave_GetStartRegion() != HORIZON_REGION_KANTO)
        return FALSE;
    StringCopy(gStringVar1, GetSpeciesName(counters[choice]));
#endif
    return HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SILVER_THEFT, TRUE);
}

u16 HorizonKanto_RecordRed(void)
{
    return HorizonKanto_CanEnterMtSilver()
        && HorizonM4_GetOpponentDefeated(HORIZON_REGION_KANTO, TRAINER_HORIZON_KANTO_RED)
        && HorizonSave_GrantQualification(HORIZON_QUALIFICATION_RED);
}

static void RelocateColdContinuePlayer(s16 x, s16 y)
{
    const struct MapLayout *layout = gMapHeader.mapLayout;
    u8 elevation = UNPACK_ELEVATION(layout->map[y * layout->width + x]);
    struct Coords16 *pos = &gSaveBlock1Ptr->pos;
    pos->x = x;
    pos->y = y;
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        struct ObjectEvent *object = &gObjectEvents[i];
        if (object->active && (object->isPlayer || object->localId == OBJ_EVENT_ID_FOLLOWER))
        {
            ShiftObjectEventCoords(object, x + MAP_OFFSET, y + MAP_OFFSET);
            ShiftStillObjectEventCoords(object);
            object->currentElevation = elevation;
            object->previousElevation = elevation;
            object->currentMetatileBehavior = MB_NORMAL;
            object->previousMetatileBehavior = MB_NORMAL;
        }
    }
}

static void RestoreMtSilverPosition(void)
{
    const struct Coords16 *pos = &gSaveBlock1Ptr->pos;
#ifdef HORIZON_M5_WORLD
    // Continue has loaded the layout header, but not the live map grid.
    const struct MapLayout *layout = gMapHeader.mapLayout;
    if (pos->y > HORIZON_KANTO_SILVER_CLIFF_Y)
        return;
    if (pos->x >= 0 && pos->x < layout->width && pos->y >= 0 && pos->y < layout->height)
    {
        u16 currentTile = layout->map[pos->y * layout->width + pos->x];
        u16 savedTile = gSaveBlock1Ptr->mapView[MAP_OFFSET * MAP_OFFSET_W + MAP_OFFSET];

        // A current save on the summit trail has the same tile underfoot.
        // An old save on the M4 climb face has the former cliff tile there.
        if (!UNPACK_COLLISION(currentTile)
         && (savedTile == currentTile
          || (pos->y < HORIZON_KANTO_SILVER_CLIFF_Y && HorizonField_CanUseActionHere(HORIZON_ACTION_ROCK_CLIMB))))
            return;
    }
#else
    if (pos->y > HORIZON_KANTO_SILVER_CLIFF_Y
     || (pos->y < HORIZON_KANTO_SILVER_CLIFF_Y && HorizonField_CanUseActionHere(HORIZON_ACTION_ROCK_CLIMB)))
        return;
#endif

    // Old saves above the cliff without Rock Climb resume at its foot.
    RelocateColdContinuePlayer(HORIZON_KANTO_SILVER_CLIMB_X, HORIZON_KANTO_SILVER_CLIFF_Y + 1);
}

static void RestorePalletShoreObjects(void)
{
    const struct Coords16 *pos = &gSaveBlock1Ptr->pos;
    if (pos->x != 6 || pos->y != 15)
        return;

    // The Pallet migration has moved the saved camera position. Older saves
    // can still carry the player and follower ObjectEvents from the old pier.
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        const struct ObjectEvent *object = &gObjectEvents[i];
        if (object->active && object->isPlayer
         && (object->currentCoords.x != pos->x + MAP_OFFSET || object->currentCoords.y != pos->y + MAP_OFFSET))
        {
            RelocateColdContinuePlayer(pos->x, pos->y);
            return;
        }
    }
}

void HorizonKanto_SyncColdContinue(void)
{
    const struct WarpData *location = &gSaveBlock1Ptr->location;
    u16 map = HorizonWorld_PackMapId(location->mapGroup, location->mapNum);
    if (map == MAP_PALLET_TOWN)
        RestorePalletShoreObjects();
    if (map == MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB)
        FlagSet(FLAG_HIDE_HORIZON_KANTO_SILVER);
#ifndef HORIZON_M5_WORLD
    if (map == MAP_ROUTE11 && STORY(SNORLAX))
        FlagSet(FLAG_HIDE_HORIZON_KANTO_SNORLAX);
#endif
    if (map == HORIZON_MAP_JOHTO_MT_SILVER)
        RestoreMtSilverPosition();
    // Keep moved Seafoam boulders when refreshing templates across versions.
    if (map == MAP_SEAFOAM_ISLANDS_1F || map == MAP_SEAFOAM_ISLANDS_B4F)
    {
        const struct ObjectEventTemplate *actors = gMapHeader.events->objectEvents;
        for (u8 i = 0; i < gMapHeader.events->objectEventCount; i++)
            if (gSaveBlock1Ptr->objectEventTemplates[i].localId != actors[i].localId)
                gSaveBlock1Ptr->objectEventTemplates[i] = actors[i];
        return;
    }
    switch (map)
    {
    case MAP_CINNABAR_ISLAND: // Discard the former Waterfall actor in older saves.
#define CAMPAIGN_MAP(id) case id:
        HORIZON_KANTO_CAMPAIGN_MAPS(CAMPAIGN_MAP)
#undef CAMPAIGN_MAP
        LoadObjEventTemplatesFromHeader();
        for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
        {
            struct ObjectEvent *object = &gObjectEvents[i];
            if (!object->active || object->isPlayer || object->localId == OBJ_EVENT_ID_FOLLOWER)
                continue;
            const struct ObjectEventTemplate *actor = GetObjectEventTemplateByLocalIdAndMap(
                object->localId, location->mapNum, location->mapGroup);
            if (actor == NULL || FlagGet(actor->flagId))
                object->active = FALSE;
        }
        break;
    }
}
#endif
