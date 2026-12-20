#include "global.h"

#ifdef HORIZON_M4_JOHTO_MAPS
#include "test/test.h"
#include "battle.h"
#include "battle_setup.h"
#include "constants/heal_locations.h"
#include "constants/event_objects.h"
#include "constants/items.h"
#include "constants/maps.h"
#include "constants/metatile_behaviors.h"
#include "constants/opponents.h"
#include "constants/region_map_sections.h"
#include "constants/vars.h"
#include "data.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_message_box.h"
#include "fieldmap.h"
#include "field_player_avatar.h"
#include "heal_location.h"
#include "horizon_gba_field_actions.h"
#include "horizon_gba_m3.h"
#include "horizon_gba_m4.h"
#include "horizon_gba_rules.h"
#include "horizon_gba_trainer_ids.h"
#include "item.h"
#include "main.h"
#include "money.h"
#include "new_game.h"
#include "overworld.h"
#include "palette.h"
#include "party_menu.h"
#include "play_time.h"
#include "pokemon.h"
#include "region_map.h"
#include "save.h"
#include "script.h"
#include "sound.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"


static u16 CurrentMap(void)
{
    return HorizonWorld_PackMapId(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum);
}

static void Frame(u16 keys)
{
    VBlankIntrWait();
    gMain.newKeys = gMain.newKeysRaw = keys;
    gMain.heldKeys = gMain.heldKeysRaw = keys;
    gMain.newAndRepeatedKeys = keys;
    if (gMain.callback1 != NULL)
        gMain.callback1();
    gMain.callback2();
    PlayTimeCounter_Update();
    MapMusicMain();
}

static bool8 Ready(void)
{
    return gMain.callback2 == CB2_Overworld && !ArePlayerFieldControlsLocked()
        && !gPaletteFade.active && !ScriptContext_IsEnabled();
}

static bool8 FinishOnMap(const u8 *text, u16 map)
{
    bool8 seen = FALSE;

    for (u32 frame = 0; frame < 4500 && (!Ready() || (map != UINT16_MAX && CurrentMap() != map)); frame++)
    {
        if (text != NULL && !IsFieldMessageBoxHidden())
            seen |= StringCompareN(gStringVar4, text, StringLength(text)) == 0;
        Frame(frame % 10 == 0 ? A_BUTTON : 0);
    }
    EXPECT(Ready());
    return seen;
}

static bool8 Finish(const u8 *text)
{
    return FinishOnMap(text, UINT16_MAX);
}

static void Start(void)
{
    HorizonM3_SelectStartRegion(HORIZON_REGION_JOHTO);
    Sav2_ClearSetDefault();
    NewGameInitData();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gTestRunnerState.timeoutSeconds = 150;
}

static void Load(u16 map, s8 x, s8 y, enum Direction facing)
{
    if (gMain.callback2 == CB2_Overworld)
        CleanupOverworldWindowsAndTilemaps();
    SetWarpDestination(MAP_GROUP(map), MAP_NUM(map), WARP_ID_NONE, x, y);
    WarpIntoMap();
    ResetInitialPlayerAvatarState();
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_LoadMap);
    for (u8 frame = 0; frame < 45; frame++)
        Frame(0);
    Finish(NULL);
    ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], facing);
}

static void Close(void)
{
    ScriptContext_Init();
    UnlockPlayerFieldControls();
    ResetTasks();
    SetVBlankCallback(NULL);
    SetHBlankCallback(NULL);
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_TestRunner);
    CleanupOverworldWindowsAndTilemaps();
}

static void SaveStaleMapView(s16 x, s16 y, u16 stale)
{
    MapGridSetMetatileEntryAt(x + MAP_OFFSET, y + MAP_OFFSET, stale);
    SaveMapView();
    u16 index = (y + MAP_OFFSET - gSaveBlock1Ptr->pos.y) * MAP_OFFSET_W
              + (x + MAP_OFFSET - gSaveBlock1Ptr->pos.x);
    EXPECT_EQ(gSaveBlock1Ptr->mapView[index], stale);
}

static void ExpectClearedMapView(void)
{
    for (u16 i = 0; i < ARRAY_COUNT(gSaveBlock1Ptr->mapView); i++)
        EXPECT_EQ(gSaveBlock1Ptr->mapView[i], 0);
}

TEST("Horizon M4 Johto: saved viewport guard covers both Johto map groups")
{
    static const u16 johto[] =
    {
        MAP_JOHTO_MAHOGANY_TOWN_GYM, MAP_JOHTO_OLIVINE_HARBOR, MAP_JOHTO_CIANWOOD_CITY_GYM,
        MAP_JOHTO_GOLDENROD_CITY, MAP_JOHTO_GOLDENROD_CITY_FLOWER_SHOP,
    };
    static const u16 hoenn[] =
    {
        MAP_LITTLEROOT_TOWN, MAP_SOOTOPOLIS_CITY_GYM_1F, MAP_SKY_PILLAR_2F,
    };

    Start();
    for (u8 i = 0; i < ARRAY_COUNT(johto); i++)
    {
        gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(johto[i]);
        gSaveBlock1Ptr->location.mapNum = MAP_NUM(johto[i]);
        EXPECT(HorizonM4_ShouldSkipSavedMapView());
    }
    for (u8 i = 0; i < ARRAY_COUNT(hoenn); i++)
    {
        gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(hoenn[i]);
        gSaveBlock1Ptr->location.mapNum = MAP_NUM(hoenn[i]);
        EXPECT(!HorizonM4_ShouldSkipSavedMapView());
    }
}

TEST("Horizon M4 Johto: Continue restores ice over saved Mahogany floor")
{
    Start();
#ifdef HORIZON_M5_WORLD
    const s16 px = 10, py = 4, iy = 3;
    Load(MAP_JOHTO_MAHOGANY_TOWN_GYM, px, py, DIR_NORTH);
    u16 dryFloor = MapGridGetMetatileIdAt(px + MAP_OFFSET, py + MAP_OFFSET);
    SaveStaleMapView(px, iy, 0x3000 | dryFloor);
    EXPECT_NE(MapGridGetMetatileBehaviorAt(px + MAP_OFFSET, iy + MAP_OFFSET), MB_ICE);
    InitMapFromSavedGame();
    EXPECT_EQ(MapGridGetMetatileBehaviorAt(px + MAP_OFFSET, iy + MAP_OFFSET), MB_ICE);
    EXPECT_EQ(MapGridGetCollisionAt(px + MAP_OFFSET, iy + MAP_OFFSET), 0);
#else
    Load(MAP_JOHTO_MAHOGANY_TOWN_GYM, 5, 19, DIR_NORTH);
    u16 dryFloor = MapGridGetMetatileIdAt(5 + MAP_OFFSET, 19 + MAP_OFFSET);
    SaveStaleMapView(5, 18, 0x3000 | dryFloor);
    EXPECT_NE(MapGridGetMetatileBehaviorAt(5 + MAP_OFFSET, 18 + MAP_OFFSET), MB_ICE);
    InitMapFromSavedGame();
    EXPECT_EQ(MapGridGetMetatileBehaviorAt(5 + MAP_OFFSET, 18 + MAP_OFFSET), MB_ICE);
    EXPECT_EQ(MapGridGetCollisionAt(5 + MAP_OFFSET, 18 + MAP_OFFSET), 0);
#endif
    ExpectClearedMapView();
    Close();
}

TEST("Horizon M4 Johto: Continue restores Aqua hull over saved Olivine water")
{
    Start();
#ifdef HORIZON_M5_WORLD
    const s16 wx = 5, wy = 0, hx = 6;
    Load(MAP_JOHTO_OLIVINE_HARBOR, wx, wy, DIR_EAST);
    u16 hull = MapGridGetMetatileIdAt(hx + MAP_OFFSET, wy + MAP_OFFSET);
    u16 water = MapGridGetMetatileIdAt(wx + MAP_OFFSET, wy + MAP_OFFSET);
    EXPECT_NE(hull, water);
    SaveStaleMapView(hx, wy, 0x1000 | water);
    EXPECT_EQ(MapGridGetCollisionAt(hx + MAP_OFFSET, wy + MAP_OFFSET), 0);
    InitMapFromSavedGame();
    EXPECT_EQ(MapGridGetMetatileIdAt(hx + MAP_OFFSET, wy + MAP_OFFSET), hull);
    EXPECT_NE(MapGridGetCollisionAt(hx + MAP_OFFSET, wy + MAP_OFFSET), 0);
#else
    Load(MAP_JOHTO_OLIVINE_HARBOR, 30, 24, DIR_EAST);
    u16 hull = MapGridGetMetatileIdAt(31 + MAP_OFFSET, 24 + MAP_OFFSET);
    u16 water = MapGridGetMetatileIdAt(30 + MAP_OFFSET, 24 + MAP_OFFSET);
    EXPECT_NE(hull, water);
    SaveStaleMapView(31, 24, 0x1000 | water);
    EXPECT_EQ(MapGridGetCollisionAt(31 + MAP_OFFSET, 24 + MAP_OFFSET), 0);
    InitMapFromSavedGame();
    EXPECT_EQ(MapGridGetMetatileIdAt(31 + MAP_OFFSET, 24 + MAP_OFFSET), hull);
    EXPECT_NE(MapGridGetCollisionAt(31 + MAP_OFFSET, 24 + MAP_OFFSET), 0);
#endif
    ExpectClearedMapView();
    Close();
}

TEST("Horizon M4 Johto: Mahogany ice carries one press to the stopping pad")
{
    Start();
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SIGNAL, TRUE);
#ifdef HORIZON_M5_WORLD
    Load(MAP_JOHTO_MAHOGANY_TOWN_GYM, 10, 4, DIR_NORTH);
#else
    Load(MAP_JOHTO_MAHOGANY_TOWN_GYM, 5, 19, DIR_NORTH);
#endif
    struct ObjectEvent *player = &gObjectEvents[gPlayerAvatar.objectEventId];
    Frame(DPAD_UP);
    for (u8 frame = 0; frame < 90; frame++)
        Frame(0);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(player->currentCoords.x, 10 + MAP_OFFSET);
    EXPECT_EQ(player->currentCoords.y, 2 + MAP_OFFSET);
#else
    EXPECT_EQ(player->currentCoords.x, 5 + MAP_OFFSET);
    EXPECT_EQ(player->currentCoords.y, 16 + MAP_OFFSET);
#endif
    EXPECT(Ready());
    Close();
}

TEST("Horizon M4 Johto: Cianwood restores the stopped waterfall on map load")
{
    extern const u8 HorizonM4_Text_ChuckWaterfall[];
    const u16 gym = MAP_JOHTO_CIANWOOD_CITY_GYM;
    Start();
#ifdef HORIZON_M5_WORLD
    Load(gym, 10, 3, DIR_NORTH);
    Frame(A_BUTTON);
    EXPECT(Finish(HorizonM4_Text_ChuckWaterfall));
    EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_JOHTO), 0);

    Load(gym, 9, 4, DIR_NORTH);
    s16 stairX = 10 + MAP_OFFSET, stairY = 3 + MAP_OFFSET;
    u16 stairs = MapGridGetMetatileIdAt(stairX, stairY);
    u16 floor = MapGridGetMetatileIdAt(9 + MAP_OFFSET, 4 + MAP_OFFSET);
    EXPECT_NE(stairs, floor);
    EXPECT_EQ(MapGridGetMetatileBehaviorAt(stairX, stairY), MB_ROCK_STAIRS);
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_CIANWOOD_SWITCH));
    Frame(A_BUTTON);
    Finish(NULL);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_CIANWOOD_SWITCH));

    // HnS keeps the stairs beside the switch in the compiled layout. The switch
    // persists as story state, and a stale viewport must not replace those stairs.
    Load(MAP_JOHTO_CIANWOOD_CITY, 13, 19, DIR_NORTH);
    Load(gym, 9, 4, DIR_NORTH);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_CIANWOOD_SWITCH));
    EXPECT_EQ(MapGridGetMetatileIdAt(stairX, stairY), stairs);
    SaveStaleMapView(10, 3, 0x4000 | floor);
    EXPECT_EQ(MapGridGetMetatileIdAt(stairX, stairY), floor);
    InitMapFromSavedGame();
    EXPECT_EQ(gSaveBlock1Ptr->pos.x, 9);
    EXPECT_EQ(gSaveBlock1Ptr->pos.y, 4);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_CIANWOOD_SWITCH));
    EXPECT_EQ(MapGridGetMetatileIdAt(stairX, stairY), stairs);
    EXPECT_EQ(MapGridGetCollisionAt(stairX, stairY), 0);
    ExpectClearedMapView();
#else
    Load(gym, 13, 11, DIR_NORTH);
    u16 rushing = MapGridGetMetatileIdAt(13 + MAP_OFFSET, 9 + MAP_OFFSET);
    Frame(A_BUTTON);
    EXPECT(Finish(HorizonM4_Text_ChuckWaterfall));
    EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_JOHTO), 0);

    Load(gym, 12, 5, DIR_NORTH);
    Frame(A_BUTTON);
    Finish(NULL);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_CIANWOOD_SWITCH));
    u16 stopped = MapGridGetMetatileIdAt(13 + MAP_OFFSET, 9 + MAP_OFFSET);
    EXPECT_NE(rushing, stopped);
    Load(MAP_JOHTO_CIANWOOD_CITY, 13, 19, DIR_NORTH);
    Load(gym, 13, 11, DIR_NORTH);
    EXPECT_EQ(MapGridGetMetatileIdAt(13 + MAP_OFFSET, 9 + MAP_OFFSET), stopped);
    SaveStaleMapView(13, 9, 0x3000 | rushing);
    InitMapFromSavedGame();
    EXPECT_EQ(MapGridGetMetatileIdAt(13 + MAP_OFFSET, 9 + MAP_OFFSET), stopped);
    ExpectClearedMapView();
#endif
    Close();
}

TEST("Horizon M4 Johto: Route 36 resumes with both legacy templates and live actors migrated")
{
    bool8 cleared;
    PARAMETRIZE_LABEL("%s", "uncleared") { cleared = FALSE; }
    PARAMETRIZE_LABEL("%s", "cleared") { cleared = TRUE; }
    const u16 route = MAP_JOHTO_ROUTE36;
    const u8 ids[] = {LOCALID_JOHTO_ROUTE36_ROCK_SMASH, LOCALID_JOHTO_ROUTE36_SUDOWOODO};
#ifdef HORIZON_M5_WORLD
    const s16 newX[] = {46, cleared ? 38 : 39};
    const s16 newY[] = {20, cleared ? 18 : 19};
    Start();
    Load(route, 42, 20, DIR_NORTH);
#else
    const s16 newX[] = {74, 63};
    Start();
    Load(route, 68, 22, DIR_NORTH);
#endif
    for (u8 i = 0; i < ARRAY_COUNT(ids); i++)
    {
        struct ObjectEventTemplate *saved = &gSaveBlock1Ptr->objectEventTemplates[ids[i] - 1];
        saved->flagId = 0;
        saved->x = 48 - i;
        saved->y = 12;
        TryMoveObjectEventToMapCoords(ids[i], MAP_NUM(route), MAP_GROUP(route), saved->x, saved->y);
    }
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SUDOWOODO, cleared);
    RunOnResumeMapScript();
    for (u8 i = 0; i < ARRAY_COUNT(ids); i++)
    {
        struct ObjectEventTemplate *saved = &gSaveBlock1Ptr->objectEventTemplates[ids[i] - 1];
        u8 id = GetObjectEventIdByLocalIdAndMap(ids[i], MAP_NUM(route), MAP_GROUP(route));
        EXPECT_EQ(saved->x, newX[i]);
#ifdef HORIZON_M5_WORLD
        EXPECT_EQ(saved->y, newY[i]);
#else
        EXPECT_EQ(saved->y, 22);
#endif
        EXPECT_EQ(saved->flagId, i == 0 ? 0 : FLAG_HIDE_HORIZON_ROUTE36_SUDOWOODO);
#ifndef HORIZON_M5_WORLD
        if (i == 1 && cleared)
            EXPECT_EQ(id, OBJECT_EVENTS_COUNT);
        else
#endif
        {
            EXPECT_LT(id, OBJECT_EVENTS_COUNT);
            if (id < OBJECT_EVENTS_COUNT)
            {
                EXPECT_EQ(gObjectEvents[id].currentCoords.x, newX[i] + MAP_OFFSET);
#ifdef HORIZON_M5_WORLD
                EXPECT_EQ(gObjectEvents[id].currentCoords.y, newY[i] + MAP_OFFSET);
#else
                EXPECT_EQ(gObjectEvents[id].currentCoords.y, 22 + MAP_OFFSET);
#endif
            }
        }
    }
    Close();
}


TEST("Horizon M4 Johto: only Olivine and Slateport bind a regional ferry in their regions")
{
    static const struct { u16 map; u8 ferries; } maps[] = {
        {MAP_JOHTO_NEW_BARK_TOWN, 0},
        {MAP_ROUTE104, 0},
        {MAP_JOHTO_OLIVINE_HARBOR, 1},
        {MAP_SLATEPORT_CITY_HARBOR, 1},
    };
    extern const u8 HorizonM3_Pier[], HorizonM2b_Pier[], Route104_EventScript_HorizonDock[];

    for (u8 i = 0; i < ARRAY_COUNT(maps); i++)
    {
        const struct MapHeader *map = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(maps[i].map), MAP_NUM(maps[i].map));
        u8 ferries = 0;
        for (u8 object = 0; object < map->events->objectEventCount; object++)
        {
            const u8 *script = map->events->objectEvents[object].script;
            EXPECT(script != HorizonM2b_Pier && script != Route104_EventScript_HorizonDock);
            ferries += script == HorizonM3_Pier;
        }
        EXPECT_EQ(ferries, maps[i].ferries);
    }
}

TEST("Horizon M4 Johto: border maps authorize field actions using either Indigo badge bank")
{
    static const u16 maps[] = {
        MAP_JOHTO_ROUTE27,
        MAP_JOHTO_TOHJO_FALLS,
        MAP_JOHTO_ROUTE26,
        MAP_JOHTO_VICTORY_ROAD_GATEHOUSE,
        MAP_JOHTO_VICTORY_ROAD_1F,
        MAP_JOHTO_VICTORY_ROAD_2F,
        MAP_JOHTO_VICTORY_ROAD_3F,
        MAP_JOHTO_INDIGO_PLATEAU,
        MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F,
    };
    u8 region, badge;
    bool8 allowed;
    PARAMETRIZE_LABEL("%s", "Fog Badge") { region = HORIZON_REGION_JOHTO; badge = 3; allowed = TRUE; }
    PARAMETRIZE_LABEL("%s", "Soul Badge") { region = HORIZON_REGION_KANTO; badge = 4; allowed = TRUE; }
    PARAMETRIZE_LABEL("%s", "Balance Badge") { region = HORIZON_REGION_HOENN; badge = 4; allowed = FALSE; }
    PARAMETRIZE_LABEL("%s", "Wrong Kanto badge") { region = HORIZON_REGION_KANTO; badge = 3; allowed = FALSE; }

    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    EXPECT(HorizonSave_GrantBadge(region, badge));
    for (u8 i = 0; i < ARRAY_COUNT(maps); i++)
        EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, MAP_GROUP(maps[i]), MAP_NUM(maps[i])));

    HorizonSave_GrantFieldAction(HORIZON_ACTION_SURF);
    for (u8 i = 0; i < ARRAY_COUNT(maps); i++)
        EXPECT_EQ(HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, MAP_GROUP(maps[i]), MAP_NUM(maps[i])), allowed);
}

TEST("Horizon M4 Johto: mixed badges cannot trigger the Radio Tower takeover")
{
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    for (u8 i = 0; i < 4; i++) HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
    for (u8 i = 0; i < 3; i++) HorizonSave_GrantBadge(HORIZON_REGION_HOENN, i);
    EXPECT_EQ(HorizonSave_GetTotalBadges(), 7);
    EXPECT(!HorizonM4_RadioTowerOpen());
    EXPECT(HorizonM4_BlocksJohtoTransition(MAP_JOHTO_GOLDENROD_CITY, MAP_JOHTO_RADIO_TOWER_1F));
    for (u8 i = 4; i < 7; i++) HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
    EXPECT(HorizonM4_RadioTowerOpen());
}

TEST("Horizon M4 Johto: scripted wild encounters complete only on victory or capture")
{
    u8 outcome;
    PARAMETRIZE_LABEL("%s", "win") { outcome = B_OUTCOME_WON; }
    PARAMETRIZE_LABEL("%s", "capture") { outcome = B_OUTCOME_CAUGHT; }
    PARAMETRIZE_LABEL("%s", "flee") { outcome = B_OUTCOME_RAN; }
    PARAMETRIZE_LABEL("%s", "loss") { outcome = B_OUTCOME_LOST; }
    extern const u8 HorizonM4_Sudowoodo[], HorizonM4_SudowoodoAfterBattle[], HorizonM4_RageAfterBattle[];
    const u16 route = MAP_JOHTO_ROUTE36;
    const struct MapHeader *header = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(route), MAP_NUM(route));
    const struct ObjectEventTemplate *tree = NULL;
    for (u8 i = 0; i < header->events->objectEventCount; i++)
        if (header->events->objectEvents[i].script == HorizonM4_Sudowoodo)
            tree = &header->events->objectEvents[i];
    EXPECT(tree != NULL);
    if (tree == NULL)
        return;

    Start();
    Load(route, tree->x, tree->y + 1, DIR_NORTH);
    EXPECT(GetObjectEventIdByLocalIdAndMap(tree->localId, MAP_NUM(route), MAP_GROUP(route)) < OBJECT_EVENTS_COUNT);
    EXPECT(!FlagGet(tree->flagId));
    EXPECT(HorizonM4_BlocksJohtoTransition(route, MAP_JOHTO_ROUTE37));

    // Run the native event continuation with each possible battle result.
    // Normal blackouts skip this continuation, but even a loss delivered here must leave the road closed.
    bool8 complete = outcome == B_OUTCOME_WON || outcome == B_OUTCOME_CAUGHT;
    gBattleOutcome = outcome;
    gSpecialVar_LastTalked = tree->localId;
    ScriptContext_SetupScript(HorizonM4_SudowoodoAfterBattle);
    Finish(NULL);
    EXPECT_EQ(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SUDOWOODO), complete);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(FlagGet(tree->flagId), outcome == B_OUTCOME_CAUGHT);
#else
    EXPECT_EQ(FlagGet(tree->flagId), complete);
#endif
    EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(tree->localId, MAP_NUM(route), MAP_GROUP(route)) == OBJECT_EVENTS_COUNT, complete);
    EXPECT_EQ(HorizonM4_BlocksJohtoTransition(route, MAP_JOHTO_ROUTE37), !complete);

    // An old save can have the receipt without the native hide flag, including
    // an active tree object in a saved Route 36 field.
    if (!complete)
    {
        struct ObjectEventTemplate *savedTree = &gSaveBlock1Ptr->objectEventTemplates[tree - header->events->objectEvents];
        savedTree->flagId = 0;
        HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SUDOWOODO, TRUE);
        RunOnResumeMapScript();
        EXPECT_EQ(savedTree->flagId, tree->flagId);
#ifdef HORIZON_M5_WORLD
        EXPECT_EQ(savedTree->x, 38);
        EXPECT_EQ(savedTree->y, 18);
        EXPECT(!FlagGet(tree->flagId));
#else
        EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(tree->localId, MAP_NUM(route), MAP_GROUP(route)), OBJECT_EVENTS_COUNT);
        EXPECT(FlagGet(tree->flagId));
#endif
        FlagClear(tree->flagId);
    }
    Load(MAP_JOHTO_NEW_BARK_TOWN, 26, 17, DIR_NORTH);
    Load(route, tree->x, tree->y + 1, DIR_NORTH);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(FlagGet(tree->flagId), outcome == B_OUTCOME_CAUGHT);
    EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(tree->localId, MAP_NUM(route), MAP_GROUP(route)) == OBJECT_EVENTS_COUNT,
              outcome == B_OUTCOME_CAUGHT);
    EXPECT(!HorizonM4_BlocksJohtoTransition(route, MAP_JOHTO_ROUTE37));
    Load(MAP_JOHTO_LAKE_OF_RAGE, 32, 29, DIR_NORTH);
    gSpecialVar_LastTalked = LOCALID_HORIZON_RAGE;
#else
    EXPECT(FlagGet(tree->flagId));
    EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(tree->localId, MAP_NUM(route), MAP_GROUP(route)), OBJECT_EVENTS_COUNT);
#endif
    gBattleOutcome = outcome;
    ScriptContext_SetupScript(HorizonM4_RageAfterBattle);
    Finish(NULL);
    EXPECT_EQ(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_RAGE), complete);
    EXPECT_EQ(HorizonM4_BlocksJohtoTransition(MAP_JOHTO_MAHOGANY_TOWN, MAP_JOHTO_ROCKET_HQ_B1F), !complete);

#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(FlagGet(FLAG_HIDE_HORIZON_RAGE), outcome == B_OUTCOME_CAUGHT);
#endif
    Close();
}

extern const u8 HorizonM2b_FalknerReward[];
extern const u8 HorizonM4_BugsyReward[];
extern const u8 HorizonM4_WhitneyReward[];
extern const u8 HorizonM4_MortyReward[];
extern const u8 HorizonM4_ChuckReward[];
extern const u8 HorizonM4_JasmineReward[];
extern const u8 HorizonM4_PryceReward[];
extern const u8 HorizonM4_Elder[];

TEST("Horizon M4 Johto: all eight production Gym rewards persist and repeat safely")
{
    u8 badge;
    PARAMETRIZE_LABEL("%s", "Falkner") { badge = 0; }
    PARAMETRIZE_LABEL("%s", "Bugsy") { badge = 1; }
    PARAMETRIZE_LABEL("%s", "Whitney") { badge = 2; }
    PARAMETRIZE_LABEL("%s", "Morty") { badge = 3; }
    PARAMETRIZE_LABEL("%s", "Chuck") { badge = 4; }
    PARAMETRIZE_LABEL("%s", "Jasmine") { badge = 5; }
    PARAMETRIZE_LABEL("%s", "Pryce") { badge = 6; }
    PARAMETRIZE_LABEL("%s", "Clair") { badge = 7; }
    static const u16 trainers[] = {TRAINER_FALKNER, TRAINER_BUGSY, TRAINER_WHITNEY, TRAINER_MORTY, TRAINER_CHUCK, TRAINER_HORIZON_JASMINE, TRAINER_PRYCE, TRAINER_CLAIR};
    static const u16 maps[] = {MAP_JOHTO_VIOLET_CITY_GYM, MAP_JOHTO_AZALEA_TOWN_GYM_ARENA, MAP_JOHTO_GOLDENROD_CITY_GYM, MAP_JOHTO_ECRUTEAK_CITY_GYM, MAP_JOHTO_CIANWOOD_CITY_GYM, MAP_JOHTO_OLIVINE_CITY_GYM, MAP_JOHTO_MAHOGANY_TOWN_GYM_LEADER_ROOM, MAP_JOHTO_BLACKTHORN_CITY_GYM};
    static const u8 *const rewards[] = {HorizonM2b_FalknerReward, HorizonM4_BugsyReward, HorizonM4_WhitneyReward, HorizonM4_MortyReward, HorizonM4_ChuckReward, HorizonM4_JasmineReward, HorizonM4_PryceReward, HorizonM4_Elder};
    static const enum Item tms[] = {ITEM_TM_ROOST, ITEM_TM_U_TURN, ITEM_TM_ATTRACT, ITEM_TM_SHADOW_BALL, ITEM_TM_FOCUS_PUNCH, ITEM_TM_IRON_TAIL, ITEM_TM_ICE_BEAM, ITEM_TM_DRAGON_CLAW};
    Start();
    for (u8 i = 0; i < badge; i++) HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainers[badge], 2, 3), HorizonRules_Target(badge + 1, 0) + 3);
    HorizonSave_SetTrainerDefeated(HORIZON_REGION_JOHTO, trainers[badge], TRUE);
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_CLAIR, TRUE);
    Load(maps[badge], 6, 6, DIR_NORTH);
    for (u8 visit = 0; visit < 2; visit++)
    {
        ScriptContext_SetupScript(rewards[badge]);
        Finish(NULL);
        EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_JOHTO), (1u << (badge + 1)) - 1);
        EXPECT_EQ(CountTotalItemQuantityInBag(tms[badge]), 1);
    }
    for (u8 r = 0; r < 4; r++) for (u8 i = 0; i < 8; i++) HorizonSave_GrantBadge(r, i);
    HorizonSave_ClearBadge(HORIZON_REGION_JOHTO, badge);
    EXPECT_EQ(HorizonSave_GetTotalBadges(), 31);
    EXPECT_EQ(HorizonSave_GetQualificationCount(), 0);
#ifdef HORIZON_M5_WORLD
    // At 31 badges with no seals the Normal first-clear ace is 64 + 1 preview + 3.
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainers[badge], 2, 3), 68);
#else
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainers[badge], 2, 3), 60);
#endif
    Close();
}
extern const u8 HorizonM4_Cut[];
extern const u8 HorizonM4_Surf[];
extern const u8 HorizonM4_Fly[];
extern const u8 HorizonM4_Strength[];
extern const u8 HorizonM4_RockSmash[];
extern const u8 HorizonM4_Whirlpool[];
extern const u8 HorizonM4_Waterfall[];
extern const u8 HorizonM2b_ElderReward[];
TEST("Horizon M4 Johto: all eight duplicate field pickups give one candy and local receipt")
{
    u8 pickup;
    PARAMETRIZE_LABEL("%s", "Cut") { pickup = 0; }
    PARAMETRIZE_LABEL("%s", "Surf") { pickup = 1; }
    PARAMETRIZE_LABEL("%s", "Fly") { pickup = 2; }
    PARAMETRIZE_LABEL("%s", "Strength") { pickup = 3; }
    PARAMETRIZE_LABEL("%s", "RockSmash") { pickup = 4; }
    PARAMETRIZE_LABEL("%s", "Whirlpool") { pickup = 5; }
    PARAMETRIZE_LABEL("%s", "Waterfall") { pickup = 6; }
    PARAMETRIZE_LABEL("%s", "Flash") { pickup = 7; }
    static const u8 actions[] = {0, 2, 1, 3, 5, 8, 6, 4};
    static const u8 flags[] = {HORIZON_M4_FLAG_CUT, HORIZON_M4_FLAG_SURF, HORIZON_M4_FLAG_FLY, HORIZON_M4_FLAG_STRENGTH, HORIZON_M4_FLAG_SMASH, HORIZON_M4_FLAG_WHIRLPOOL, HORIZON_M4_FLAG_WATERFALL, 195};
    static const u8 *const scripts[] = {HorizonM4_Cut, HorizonM4_Surf, HorizonM4_Fly, HorizonM4_Strength, HorizonM4_RockSmash, HorizonM4_Whirlpool, HorizonM4_Waterfall, HorizonM2b_ElderReward};
    Start();
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SIGNAL, TRUE);
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_TM_BASE + 4, TRUE);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 4);
    HorizonSave_GrantFieldAction(actions[pickup]);
    Load(MAP_JOHTO_BLACKTHORN_CITY_MOVE_REMINDER_HOUSE, 6, 6, DIR_NORTH);
    for (u8 visit = 0; visit < 2; visit++)
    {
        ScriptContext_SetupScript(scripts[pickup]);
        Finish(NULL);
        EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, flags[pickup]));
        EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_RARE_CANDY), 1);
    }
    Close();
}

TEST("Horizon M4 Johto: the Flower Shop requires the Plain Badge and preserves its receipt")
{
    extern const u8 HorizonM4_Florist[];
    Start();
    Load(MAP_JOHTO_GOLDENROD_CITY_FLOWER_SHOP, 3, 6, DIR_NORTH);
    ScriptContext_SetupScript(HorizonM4_Florist);
    Finish(NULL);
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_BOTTLE));
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_HORIZON_SQUIRT_BOTTLE), 0);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 2);
    for (u8 repeat = 0; repeat < 2; repeat++)
    {
        ScriptContext_SetupScript(HorizonM4_Florist);
        Finish(NULL);
        EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_BOTTLE));
        EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_HORIZON_SQUIRT_BOTTLE), 1);
    }
    Close();
}

TEST("Horizon M4 Johto: all six generators require a win or capture before shutdown")
{
    extern const u8 HorizonM4_Electrode1AfterBattle[], HorizonM4_Electrode2AfterBattle[],
        HorizonM4_Electrode3AfterBattle[], HorizonM4_Electrode4AfterBattle[],
        HorizonM4_Electrode5AfterBattle[], HorizonM4_Electrode6AfterBattle[];
    static const u8 *const scripts[] = {HorizonM4_Electrode1AfterBattle, HorizonM4_Electrode2AfterBattle,
        HorizonM4_Electrode3AfterBattle, HorizonM4_Electrode4AfterBattle,
        HorizonM4_Electrode5AfterBattle, HorizonM4_Electrode6AfterBattle};
    Start();
    Load(MAP_JOHTO_ROCKET_HQ_B2F, 16, 12, DIR_EAST);
    for (u8 i = 0; i < 6; i++)
    {
        gSpecialVar_LastTalked = LOCALID_HORIZON_ELECTRODE_1 + i;
        gBattleOutcome = B_OUTCOME_RAN;
        ScriptContext_SetupScript(scripts[i]);
        Finish(NULL);
        EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SIGNAL));
        gBattleOutcome = i % 2 ? B_OUTCOME_CAUGHT : B_OUTCOME_WON;
        ScriptContext_SetupScript(scripts[i]);
        Finish(NULL);
        EXPECT_EQ(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_SIGNAL), i == 5);
#ifdef HORIZON_M5_WORLD
        EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, 160 + i));
        EXPECT_EQ(FlagGet(FLAG_HIDE_HORIZON_ELECTRODE_1 + i), i % 2);
#endif
    }
#ifdef HORIZON_M5_WORLD
    Load(MAP_JOHTO_NEW_BARK_TOWN, 26, 17, DIR_NORTH);
    Load(MAP_JOHTO_ROCKET_HQ_B2F, 16, 12, DIR_EAST);
    for (u8 i = 0; i < 6; i++)
        EXPECT_EQ(GetObjectEventIdByLocalId(LOCALID_HORIZON_ELECTRODE_1 + i) == OBJECT_EVENTS_COUNT, i % 2);
#endif
    Close();
}

TEST("Horizon M4 Johto: beast and generator species sprites stay on screen")
{
    Start();
#ifdef HORIZON_M5_WORLD
    Load(MAP_JOHTO_BURNED_TOWER_B1F, 16, 10, DIR_NORTH);
#else
    Load(MAP_JOHTO_BURNED_TOWER_B1F, 15, 15, DIR_SOUTH);
#endif
    u8 visible = 0;
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        const struct ObjectEvent *object = &gObjectEvents[i];
        if (object->active && (object->graphicsId == OBJ_EVENT_GFX_SPECIES(SUICUNE)
            || object->graphicsId == OBJ_EVENT_GFX_SPECIES(RAIKOU)
            || object->graphicsId == OBJ_EVENT_GFX_SPECIES(ENTEI)))
        {
            EXPECT(!object->offScreen);
            EXPECT(!object->invisible);
            visible++;
        }
    }
    EXPECT_EQ(visible, 3);
#ifdef HORIZON_M5_WORLD
    Load(MAP_JOHTO_ROCKET_HQ_B2F, 18, 12, DIR_EAST);
    const s16 genX = 20 + MAP_OFFSET;
#else
    Load(MAP_JOHTO_ROCKET_HQ_B2F, 20, 14, DIR_EAST);
#endif
    visible = 0;
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        const struct ObjectEvent *object = &gObjectEvents[i];
        if (object->active && object->graphicsId == OBJ_EVENT_GFX_SPECIES(ELECTRODE)
#ifdef HORIZON_M5_WORLD
            && object->initialCoords.x == genX)
#else
            && object->initialCoords.x == 21 + MAP_OFFSET)
#endif
        {
            EXPECT(!object->offScreen);
            EXPECT(!object->invisible);
            visible++;
        }
    }
    EXPECT_EQ(visible, 3);
    Close();
}

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedFalkner[5][7] = {{2, 16, 17}, {3, 163, 84, 17}, {3, 164, 85, 18}, {4, 227, 164, 85, 18}, {5, 227, 468, 164, 85, 18}};
#else
static const u16 sExpectedFalkner[5][7] = {{2, 16, 17}, {3, 163, 17, 84}, {3, 164, 85, 18}, {4, 227, 164, 85, 18}, {5, 227, 468, 164, 85, 18}};
#endif

static const u16 sExpectedBugsy[5][7] = {{2, 14, 123}, {3, 193, 127, 123}, {3, 193, 214, 123}, {4, 469, 127, 214, 212}, {5, 469, 416, 127, 214, 212}};

static const u16 sExpectedWhitney[5][7] = {{2, 35, 241}, {3, 203, 36, 241}, {3, 203, 210, 241}, {4, 203, 210, 242, 241}, {5, 203, 210, 242, 143, 241}};

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedMorty[5][7] = {{2, 92, 94}, {3, 92, 200, 94}, {3, 200, 93, 94}, {3, 429, 354, 94}, {5, 429, 354, 442, 477, 94}};
#else
static const u16 sExpectedMorty[5][7] = {{2, 92, 93}, {3, 92, 200, 93}, {3, 200, 93, 94}, {3, 429, 354, 94}, {5, 429, 354, 442, 477, 94}};
#endif

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedChuck[5][7] = {{2, 56, 62}, {3, 57, 66, 62}, {3, 57, 67, 62}, {4, 57, 106, 107, 62}, {5, 237, 106, 107, 68, 62}};
#else
static const u16 sExpectedChuck[5][7] = {{2, 56, 61}, {3, 57, 66, 61}, {3, 57, 67, 62}, {4, 57, 106, 107, 62}, {5, 237, 106, 107, 68, 62}};
#endif

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedJasmine[5][7] = {{2, 81, 208}, {3, 81, 205, 208}, {3, 82, 205, 208}, {4, 462, 227, 205, 208}, {5, 462, 227, 205, 376, 208}};
#else
static const u16 sExpectedJasmine[5][7] = {{2, 81, 95}, {3, 81, 205, 208}, {3, 82, 205, 208}, {4, 462, 227, 205, 208}, {5, 462, 227, 205, 376, 208}};
#endif

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedPryce[5][7] = {{2, 86, 221}, {3, 86, 87, 221}, {3, 87, 215, 221}, {4, 87, 461, 362, 473}, {5, 87, 461, 362, 478, 473}};
#else
static const u16 sExpectedPryce[5][7] = {{2, 86, 220}, {3, 86, 221, 87}, {3, 87, 215, 221}, {4, 87, 461, 362, 473}, {5, 87, 461, 362, 478, 473}};
#endif

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedClair[5][7] = {{2, 147, 230}, {3, 148, 130, 230}, {3, 148, 130, 230}, {4, 334, 130, 148, 230}, {5, 334, 130, 330, 149, 230}};
#else
static const u16 sExpectedClair[5][7] = {{2, 147, 116}, {3, 148, 130, 117}, {3, 148, 130, 230}, {4, 334, 130, 148, 230}, {5, 334, 130, 330, 149, 230}};
#endif

static const u16 sExpectedProton[5][7] = {{2, 109, 41}, {2, 109, 42}, {3, 110, 42, 24}, {4, 110, 169, 24, 89}, {5, 110, 169, 24, 89, 454}};

static const u16 sExpectedPetrel[5][7] = {{2, 109, 19}, {2, 110, 20}, {3, 110, 20, 42}, {4, 110, 20, 169, 89}, {5, 110, 20, 169, 89, 435}};

static const u16 sExpectedAriana[5][7] = {{2, 23, 43}, {3, 24, 44, 198}, {3, 24, 45, 198}, {4, 24, 45, 430, 110}, {5, 24, 45, 430, 110, 169}};

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedArcher[5][7] = {{2, 109, 229}, {3, 110, 42, 229}, {3, 110, 42, 229}, {4, 110, 169, 198, 229}, {5, 110, 169, 430, 452, 229}};
#else
static const u16 sExpectedArcher[5][7] = {{2, 109, 228}, {3, 110, 42, 228}, {3, 110, 42, 229}, {4, 110, 169, 198, 229}, {5, 110, 169, 430, 452, 229}};
#endif

static const u16 sExpectedWill[5][7] = {{2, 177, 96}, {3, 178, 124, 97}, {4, 178, 124, 103, 80}, {5, 178, 124, 103, 80, 437}, {6, 178, 124, 103, 80, 437, 282}};

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedKoga[5][7] = {{2, 109, 169}, {3, 110, 168, 169}, {4, 110, 168, 49, 169}, {5, 110, 205, 89, 49, 169}, {6, 110, 205, 89, 49, 454, 169}};
#else
static const u16 sExpectedKoga[5][7] = {{2, 109, 48}, {3, 110, 168, 49}, {4, 110, 168, 49, 89}, {5, 110, 205, 89, 49, 169}, {6, 110, 205, 89, 49, 454, 169}};
#endif

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedBruno[5][7] = {{2, 66, 68}, {3, 67, 106, 68}, {4, 67, 106, 107, 68}, {5, 237, 106, 107, 95, 68}, {6, 237, 106, 107, 208, 448, 68}};
#else
static const u16 sExpectedBruno[5][7] = {{2, 66, 95}, {3, 67, 106, 95}, {4, 67, 106, 107, 95}, {5, 237, 106, 107, 95, 68}, {6, 237, 106, 107, 208, 448, 68}};
#endif

static const u16 sExpectedKaren[5][7] = {{2, 198, 215}, {3, 198, 197, 215}, {4, 198, 197, 94, 229}, {5, 430, 197, 94, 461, 229}, {6, 430, 197, 94, 461, 452, 229}};

#ifdef HORIZON_M5_WORLD
static const u16 sExpectedLance[5][7] = {{2, 147, 149}, {3, 148, 130, 149}, {4, 148, 130, 142, 149}, {5, 130, 142, 230, 6, 149}, {6, 130, 142, 230, 6, 373, 149}};
#else
static const u16 sExpectedLance[5][7] = {{2, 147, 116}, {3, 148, 130, 117}, {4, 148, 130, 142, 230}, {5, 149, 130, 142, 230, 6}, {6, 149, 130, 142, 230, 6, 373}};
#endif

static const u16 sExpectedSilver[5][7] = {{1, 0}, {3, 92, 41, 0}, {4, 93, 42, 81, 0}, {5, 94, 169, 82, 215, 0}, {6, 94, 169, 462, 461, 65, 0}};

TEST("Horizon M4 Johto: every leader rival executive and Indigo opponent binds all five authored tiers")
{
    u16 trainer;
    const u16 (*expected)[7];
    u8 role, badge;
    PARAMETRIZE_LABEL("%s", "Falkner") { trainer = TRAINER_FALKNER; expected = sExpectedFalkner; role = HORIZON_OPPONENT_GYM; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Bugsy") { trainer = TRAINER_BUGSY; expected = sExpectedBugsy; role = HORIZON_OPPONENT_GYM; badge = 1; }
    PARAMETRIZE_LABEL("%s", "Whitney") { trainer = TRAINER_WHITNEY; expected = sExpectedWhitney; role = HORIZON_OPPONENT_GYM; badge = 2; }
    PARAMETRIZE_LABEL("%s", "Morty") { trainer = TRAINER_MORTY; expected = sExpectedMorty; role = HORIZON_OPPONENT_GYM; badge = 3; }
    PARAMETRIZE_LABEL("%s", "Chuck") { trainer = TRAINER_CHUCK; expected = sExpectedChuck; role = HORIZON_OPPONENT_GYM; badge = 4; }
    PARAMETRIZE_LABEL("%s", "Jasmine") { trainer = TRAINER_HORIZON_JASMINE; expected = sExpectedJasmine; role = HORIZON_OPPONENT_GYM; badge = 5; }
    PARAMETRIZE_LABEL("%s", "Pryce") { trainer = TRAINER_PRYCE; expected = sExpectedPryce; role = HORIZON_OPPONENT_GYM; badge = 6; }
    PARAMETRIZE_LABEL("%s", "Clair") { trainer = TRAINER_CLAIR; expected = sExpectedClair; role = HORIZON_OPPONENT_GYM; badge = 7; }
    PARAMETRIZE_LABEL("%s", "Proton") { trainer = TRAINER_PROTON; expected = sExpectedProton; role = HORIZON_OPPONENT_BOSS; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Petrel") { trainer = TRAINER_PETREL; expected = sExpectedPetrel; role = HORIZON_OPPONENT_BOSS; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Ariana") { trainer = TRAINER_ARIANA; expected = sExpectedAriana; role = HORIZON_OPPONENT_BOSS; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Archer") { trainer = TRAINER_ARCHER; expected = sExpectedArcher; role = HORIZON_OPPONENT_BOSS; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Will") { trainer = TRAINER_WILL; expected = sExpectedWill; role = HORIZON_OPPONENT_ELITE; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Koga") { trainer = TRAINER_KOGA; expected = sExpectedKoga; role = HORIZON_OPPONENT_ELITE; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Bruno") { trainer = TRAINER_BRUNO; expected = sExpectedBruno; role = HORIZON_OPPONENT_ELITE; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Karen") { trainer = TRAINER_KAREN; expected = sExpectedKaren; role = HORIZON_OPPONENT_ELITE; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Lance") { trainer = TRAINER_LANCE; expected = sExpectedLance; role = HORIZON_OPPONENT_CHAMPION; badge = 0; }
    PARAMETRIZE_LABEL("%s", "Silver") { trainer = TRAINER_SILVER; expected = sExpectedSilver; role = HORIZON_OPPONENT_BOSS; badge = 0; }
    static const u8 counts[] = {0, 4, 8, 16, 24};
    for (u8 tier = 0; tier < 5; tier++)
    {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        for (u8 i = 0; i < counts[tier]; i++) HorizonSave_GrantBadge(i / 8, i % 8);
        const struct HorizonTrainerTeam *team = HorizonRules_GetTrainerTeam(trainer);
        EXPECT(!IsPartnerTrainerId(trainer));
        if (role == HORIZON_OPPONENT_GYM) EXPECT_EQ(GetTrainerClassFromId(trainer), TRAINER_CLASS_LEADER);
        if (role == HORIZON_OPPONENT_ELITE) EXPECT_EQ(GetTrainerClassFromId(trainer), TRAINER_CLASS_ELITE_FOUR);
        if (role == HORIZON_OPPONENT_CHAMPION) EXPECT_EQ(GetTrainerClassFromId(trainer), TRAINER_CLASS_CHAMPION);
        EXPECT(team != NULL);
        if (team == NULL) continue;
        EXPECT_EQ(team->size, expected[tier][0]);
        for (u8 slot = 0; slot < team->size; slot++) EXPECT_EQ(team->nationalDex[slot], expected[tier][slot + 1]);
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainer, team->size - 1, team->size),
            HorizonRules_OpponentLevel(counts[tier], 0, role, role == HORIZON_OPPONENT_GYM && !HorizonSave_HasBadge(HORIZON_REGION_JOHTO, badge), 0));
    }
}

#ifdef HORIZON_M5_WORLD
TEST("Horizon M5 Johto: all four Silver duels use the home counterstarter at T plus two")
{
    static const u16 rivals[] = {
        TRAINER_SILVER, TRAINER_HORIZON_JOHTO_SILVER_AZALEA,
        TRAINER_HORIZON_JOHTO_SILVER_BURNED_TOWER, TRAINER_HORIZON_JOHTO_SILVER_VICTORY_ROAD,
    };
    static const u16 base[][3] = {
        [HORIZON_REGION_JOHTO] = {SPECIES_CYNDAQUIL, SPECIES_TOTODILE, SPECIES_CHIKORITA},
        [HORIZON_REGION_KANTO] = {SPECIES_CHARMANDER, SPECIES_SQUIRTLE, SPECIES_BULBASAUR},
    };
    static const u16 evolved[][3] = {
        [HORIZON_REGION_JOHTO] = {SPECIES_QUILAVA, SPECIES_FERALIGATR, SPECIES_MEGANIUM},
        [HORIZON_REGION_KANTO] = {SPECIES_CHARIZARD, SPECIES_BLASTOISE, SPECIES_VENUSAUR},
    };
    u8 home, choice;
    PARAMETRIZE_LABEL("%s", "Johto") { home = HORIZON_REGION_JOHTO; }
    PARAMETRIZE_LABEL("%s", "Kanto") { home = HORIZON_REGION_KANTO; }
    PARAMETRIZE_LABEL("%s", "starter 1") { choice = 1; }
    PARAMETRIZE_LABEL("%s", "starter 2") { choice = 2; }
    PARAMETRIZE_LABEL("%s", "starter 3") { choice = 3; }

    NewGameInitData();
    HorizonSave_InitNewGame(home);
    EXPECT(HorizonEntry_InitFresh());
    EXPECT(HorizonSave_SetFlag(home, HORIZON_ENTRY_ARRIVED, TRUE));
    EXPECT(HorizonEntry_Choose(home, choice));
    u8 guest = home == HORIZON_REGION_JOHTO ? HORIZON_REGION_KANTO : HORIZON_REGION_JOHTO;
    EXPECT(HorizonSave_SetFlag(guest, HORIZON_ENTRY_ARRIVED, TRUE));
    EXPECT(HorizonEntry_Choose(guest, choice % 3 + 1));

    for (u8 i = 0; i < ARRAY_COUNT(rivals); i++)
    {
        struct TrainerMon ace = {.species = SPECIES_CHIKORITA, .lvl = 5};
        HorizonRules_PrepareTrainerMon(&ace, rivals[i], 0, 1);
        EXPECT_EQ(ace.lvl, 7);
        EXPECT_EQ(ace.species, base[home][choice - 1]);
    }
    for (u8 i = 0; i < 8; i++)
        EXPECT(HorizonSave_GrantBadge(home, i));
    for (u8 i = 0; i < ARRAY_COUNT(rivals); i++)
    {
        struct TrainerMon ace = {.species = SPECIES_CHIKORITA, .lvl = 5};
        HorizonRules_PrepareTrainerMon(&ace, rivals[i], 0, 1);
        EXPECT_EQ(ace.lvl, 39);
        EXPECT_EQ(ace.species, evolved[home][choice - 1]);
    }
}

TEST("Horizon M5 Johto: Silver and Gym rematches have independent defeat slots")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    const u16 first = TRAINER_HORIZON_JOHTO_SILVER_AZALEA;
    const u16 last = TRAINER_HORIZON_JOHTO_CLAIR_REMATCH;
    for (u16 id = first; id <= last; id++)
    {
        u16 slot = 937 + id - first;
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, id, TRUE));
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, slot));
        EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, id, TRUE));
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 936));
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_SILVER));
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_FALKNER));
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, id, FALSE));
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, slot));
    }
    EXPECT(HorizonRules_GetTrainerTeam(TRAINER_HORIZON_JOHTO_CLAIR_REMATCH)
           == HorizonRules_GetTrainerTeam(TRAINER_CLAIR));
}

TEST("Horizon M9.2: Johto dungeon trainers never alias existing defeat slots")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    for (u16 id = TRAINER_HORIZON_M92_FIRST; id <= TRAINER_HORIZON_M92_LAST; id++)
    {
        u16 slot = HORIZON_M92_TRAINER_SAVE_FIRST + id - TRAINER_HORIZON_M92_FIRST;
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, id, TRUE));
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, slot));
        EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, id, TRUE));
        for (u16 old = 900; old <= 947; old++)
            EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, old));
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, id, FALSE));
    }
    struct TrainerMon ace = {.species = SPECIES_HITMONCHAN, .lvl = 5};
    HorizonRules_PrepareTrainerMon(&ace, TRAINER_HORIZON_M92_KIYO, 1, 2);
    EXPECT_EQ(ace.species, SPECIES_HITMONCHAN);
    EXPECT_EQ(ace.lvl, HorizonRules_OpponentLevel(0, 0, HORIZON_OPPONENT_REGULAR, FALSE, 0));
    for (u8 region = 0; region < 4; region++)
        for (u8 badge = 0; badge < 8; badge++)
            EXPECT(HorizonSave_GrantBadge(region, badge));
    HorizonRules_PrepareTrainerMon(&ace, TRAINER_HORIZON_M92_KIYO, 1, 2);
    EXPECT_EQ(ace.species, SPECIES_HITMONCHAN);
    EXPECT_EQ(ace.lvl, HorizonRules_OpponentLevel(32, 0, HORIZON_OPPONENT_REGULAR, FALSE, 0));
    EXPECT(ace.lvl > 5);
}
#endif

TEST("Horizon M4 Johto: Indigo doors require consecutive victories without Red or career reset")
{
    Start();
    Load(MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM, 6, 7, DIR_NORTH);
    FlagClear(FLAG_SYS_POKEMON_GET);
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN);
    for (u8 r = 0; r < 4; r++) for (u8 b = 0; b < 8; b++) HorizonSave_GrantBadge(r, b);
    static const u16 rooms[] = {MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM, MAP_JOHTO_INDIGO_PLATEAU_KOGA_ROOM,
        MAP_JOHTO_INDIGO_PLATEAU_BRUNO_ROOM, MAP_JOHTO_INDIGO_PLATEAU_KAREN_ROOM, MAP_JOHTO_INDIGO_PLATEAU_LANCE_ROOM,
        MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME};
    EXPECT(!HorizonM4_RecordIndigoVictory());
    for (u16 trainer = TRAINER_BUGSY; trainer <= TRAINER_LANCE; trainer++)
    {
        SetTrainerFlag(trainer);
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, trainer));
        EXPECT(!FlagGet(FLAG_SYS_POKEMON_GET));
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, trainer));
        ClearTrainerFlag(trainer);
        EXPECT(!HasTrainerBeenFought(trainer));
    }
    for (u16 trainer = TRAINER_WILL; trainer <= TRAINER_LANCE; trainer++)
    {
        EXPECT(trainer < HORIZON_SAVE_TRAINER_SLOTS_PER_REGION);
        u8 room = trainer - TRAINER_WILL;
        EXPECT(HorizonM4_BlocksJohtoTransition(rooms[room], rooms[room+1]));
        SetTrainerFlag(trainer);
        EXPECT(HasTrainerBeenFought(trainer));
        EXPECT(!FlagGet(FLAG_SYS_POKEMON_GET));
        EXPECT(!HorizonM4_BlocksJohtoTransition(rooms[room], rooms[room+1]));
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, trainer));
    }
    EXPECT(HorizonM4_RecordIndigoVictory());
    EXPECT(HorizonM4_RecordIndigoVictory());
    EXPECT(HorizonM4_HasIndigoVictory());
    EXPECT_EQ(HorizonSave_GetQualificationMask(), 2);
    EXPECT_EQ(HorizonSave_GetStartRegion(), HORIZON_REGION_JOHTO);
    for (u8 r = 0; r < 4; r++) EXPECT_EQ(HorizonSave_GetBadges(r), 255);
    Close();
}

TEST("Horizon M4 Johto: Indigo Center consumes the arrival save trigger before confirmation")
{
    Start();
    u32 counter = gSaveCounter;
    const u16 center = MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F;
    Load(center, 8, 13, DIR_NORTH);
    EXPECT_EQ(VarGet(VAR_HORIZON_INDIGO_SAVE_PENDING), FALSE);

    VarSet(VAR_HORIZON_INDIGO_SAVE_PENDING, TRUE);
    for (u16 frame = 0; frame < 240; frame++)
        Frame(0);
    EXPECT_EQ(StringCompare(gStringVar4, gText_ConfirmSave), 0);
    EXPECT_EQ(VarGet(VAR_HORIZON_INDIGO_SAVE_PENDING), FALSE);
    EXPECT(ArePlayerFieldControlsLocked());
    EXPECT_EQ(gSaveCounter, counter);

    for (u8 frame = 0; frame < 30; frame++)
        Frame(frame % 10 == 0 ? B_BUTTON : 0);
    EXPECT(Ready());
    EXPECT_EQ(gSaveCounter, counter);
    Load(MAP_JOHTO_INDIGO_PLATEAU, 16, 9, DIR_NORTH);
    Load(center, 8, 13, DIR_NORTH);
    EXPECT(Ready());
    EXPECT_EQ(gSaveCounter, counter);
    // A field load shuts down the Center's background wireless search.
    Load(MAP_JOHTO_INDIGO_PLATEAU, 16, 9, DIR_NORTH);
    Close();
}

TEST("Horizon M4 Johto: distinct challenge and defeat dialogue fits the native text box")
{
#define DUEL_TEXT(name) HorizonM4_Text_##name, HorizonM4_Text_##name##Defeat
#define DECLARE_DUEL_TEXT(name) extern const u8 HorizonM4_Text_##name[], HorizonM4_Text_##name##Defeat[]
    DECLARE_DUEL_TEXT(Will);
    DECLARE_DUEL_TEXT(Koga);
    DECLARE_DUEL_TEXT(Bruno);
    DECLARE_DUEL_TEXT(Karen);
    DECLARE_DUEL_TEXT(Lance);
    DECLARE_DUEL_TEXT(Clair);
    DECLARE_DUEL_TEXT(Archer);
    extern const u8 HorizonM4_Text_ArcherAfter[], HorizonM4_Text_BeastsDone[], HorizonM4_Text_Sudowoodo[];
    static const u8 *const lines[] = {
        DUEL_TEXT(Will), DUEL_TEXT(Koga), DUEL_TEXT(Bruno), DUEL_TEXT(Karen),
        DUEL_TEXT(Lance), DUEL_TEXT(Clair), DUEL_TEXT(Archer),
        HorizonM4_Text_ArcherAfter, HorizonM4_Text_BeastsDone, HorizonM4_Text_Sudowoodo,
    };
#undef DECLARE_DUEL_TEXT
#undef DUEL_TEXT
    for (u8 i = 0; i < ARRAY_COUNT(lines); i++)
    {
#ifdef HORIZON_M5_WORLD
        const u8 *text = lines[i];
        u8 row[209];
        do
        {
            u16 length = 0;
            while (*text != EOS && *text != CHAR_NEWLINE && *text != CHAR_PROMPT_CLEAR && *text != CHAR_PROMPT_SCROLL)
            {
                EXPECT(length < sizeof(row) - 1);
                row[length++] = *text++;
            }
            row[length] = EOS;
            s32 width = GetStringWidth(FONT_NORMAL, row, -1);
            EXPECT(width > 0 && width <= 208);
        } while (*text++ != EOS);
#else
        s32 width = GetStringWidth(FONT_NORMAL, lines[i], -1);
        EXPECT(width > 0 && width < 212);
#endif
    }
}

extern const u8 HorizonM4_Tutor[];
static void PressStorageKey(u16 key)
{
    Frame(key);
    for (u8 frame = 0; frame < 48; frame++)
        Frame(0);
}

TEST("Horizon M4 Johto: the same tutor teaches twice and charges only for successful lessons")
{
    Start();
    SetMoney(&gSaveBlock1Ptr->money, 9000);
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    CreateRandomMon(&party[0], SPECIES_MUDKIP, 5);
    CreateRandomMon(&party[1], SPECIES_MUDKIP, 5);
    CalculatePlayerPartyCount();
    Load(MAP_JOHTO_BLACKTHORN_CITY_MOVE_REMINDER_HOUSE, 6, 6, DIR_NORTH);
    for (u8 lesson = 0; lesson < 3; lesson++)
    {
        ScriptContext_SetupScript(HorizonM4_Tutor);
        for (u32 frame = 0; frame < 1800 && gMain.callback2 == CB2_Overworld; frame++)
            Frame(frame % 10 == 0 ? A_BUTTON : 0);
        EXPECT_NE(gMain.callback2, CB2_Overworld);
        for (u8 frame = 0; frame < 90; frame++)
            Frame(0);

        if (lesson == 0)
        {
            PressStorageKey(B_BUTTON);
            PressStorageKey(B_BUTTON);
            Finish(NULL);
            EXPECT_EQ(GetMoney(&gSaveBlock1Ptr->money), 9000);
            EXPECT(!BoxMonKnowsMove(&party[0].box, MOVE_SWAGGER));
            continue;
        }

        // The native box picker starts on the first box slot. Its bottom
        // left button opens the party, where Select teaches the chosen mon.
        for (u8 row = 0; row < 5; row++)
            PressStorageKey(DPAD_DOWN);
        PressStorageKey(A_BUTTON);
        if (lesson == 2)
            PressStorageKey(DPAD_RIGHT);
        PressStorageKey(A_BUTTON);
        PressStorageKey(A_BUTTON);
        Finish(NULL);
        EXPECT(BoxMonKnowsMove(&party[lesson - 1].box, MOVE_SWAGGER));
        EXPECT_EQ(GetMoney(&gSaveBlock1Ptr->money), 9000 - lesson * 4000);
    }
    ScriptContext_SetupScript(HorizonM4_Tutor);
    Finish(NULL);
    EXPECT_EQ(GetMoney(&gSaveBlock1Ptr->money), 1000);
    Close();
}


TEST("Horizon M4 Johto: Blackthorn binds the native base-family egg move reminder")
{
#ifdef HORIZON_M5_WORLD
    extern const u8 HorizonM5_MoveReminder[], HorizonWorld_Reminder[];
    const u8 *reminder = HorizonM5_MoveReminder;
    EXPECT(reminder == &HorizonWorld_Reminder[0]);
#else
    extern const u8 Common_EventScript_MoveRelearner[];
    const u8 *reminder = Common_EventScript_MoveRelearner;
#endif
    const struct MapHeader *map = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_JOHTO_BLACKTHORN_CITY_MOVE_REMINDER_HOUSE), MAP_NUM(MAP_JOHTO_BLACKTHORN_CITY_MOVE_REMINDER_HOUSE));
    u8 count = 0;
    for (u8 i = 0; i < map->events->objectEventCount; i++)
        count += map->events->objectEvents[i].script == reminder;
    EXPECT_EQ(count, 1);
}

TEST("Horizon M4 Johto: an Indigo win alone accelerates Daycare to 200 steps")
{
    Start();
    struct Pokemon mon;
    CreateRandomMon(&mon, SPECIES_MUDKIP, 5);
    FlagClear(FLAG_SYS_GAME_CLEAR);
    EXPECT_EQ(HorizonSave_GetQualificationMask(), 0);
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 0);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 1);
    u32 total = 0;
    for (u16 step = 0; step < 199; step++) total += HorizonRules_ComputeDaycareStepExp(0, &mon.box);
    EXPECT_EQ(total, 0);
    EXPECT(HorizonRules_ComputeDaycareStepExp(0, &mon.box) > 0);
    EXPECT_EQ(HorizonSave_GetDaycareCredit(0), 0);
}
#endif
