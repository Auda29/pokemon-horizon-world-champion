#include "global.h"
#ifdef HORIZON_M4_JOHTO_MAPS
#include "test/test.h"
#include "constants/characters.h"
#include "constants/maps.h"
#include "constants/event_objects.h"
#include "constants/heal_locations.h"
#include "constants/metatile_behaviors.h"
#include "constants/region_map_sections.h"
#include "horizon_gba_world.h"
#include "horizon_johto_maps.h"
#include "horizon_gba_save.h"
#include "horizon_gba_field_actions.h"
#include "horizon_johto_fly.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_message_box.h"
#include "field_player_avatar.h"
#include "field_screen_effect.h"
#include "fieldmap.h"
#include "heal_location.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "palette.h"
#include "play_time.h"
#include "pokemon.h"
#include "region_map.h"
#include "script.h"
#include "sound.h"
#include "string_util.h"
#include "task.h"
#include "tilesets.h"
#include "battle.h"
#include "save.h"

#define MAP_ENTRY(map, stable) map,
static const u16 sMaps[] = {
    MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F, MAP_JOHTO_NEW_BARK_TOWN,
    HORIZON_JOHTO_MAP_LIST(MAP_ENTRY)
};
#undef MAP_ENTRY

void TestRunner_ResetUnionRoomPlayerName(void);
u8 TestRunner_GetUnionRoomNameFirstByte(void);

static EWRAM_DATA struct RegionMap sFlyDestination = {0};

static u16 CurrentMap(void)
{
    return (gSaveBlock1Ptr->location.mapGroup << 8) | (u8)gSaveBlock1Ptr->location.mapNum;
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
    return gMain.callback2 == CB2_Overworld && !ArePlayerFieldControlsLocked() && !gPaletteFade.active;
}

static bool8 FinishScene(const u8 *message)
{
    bool8 sawMessage = FALSE;
    for (u32 frame = 0; frame < 9000 && !Ready(); frame++)
    {
        if (message != NULL && !IsFieldMessageBoxHidden()
            && StringCompareN(gStringVar4, message, StringLength(message)) == 0)
            sawMessage = TRUE;
        Frame(frame % 8 == 0 ? A_BUTTON : 0);
    }
    EXPECT(Ready());
    return sawMessage;
}

static void LoadField(u16 map, s8 x, s8 y, enum Direction facing)
{
    if (gMain.callback2 == CB2_Overworld)
        CleanupOverworldWindowsAndTilemaps();
    SetWarpDestination(MAP_GROUP(map), MAP_NUM(map), WARP_ID_NONE, x, y);
    WarpIntoMap();
    ResetInitialPlayerAvatarState();
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_LoadMap);
    // Let on-entry scenes start before checking for free field control.
    for (u32 frame = 0; frame < 45; frame++)
        Frame(0);
    FinishScene(NULL);
    ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], facing);
}

static void CloseField(void)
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


#ifdef HORIZON_M5_WORLD
#include "constants/opponents.h"
#include "metatile_behavior.h"

// Shared exits, fall tiles and split-route gates can have a different return warp.
// Pin both legs of each such route, including the canonical exit of a multi-tile doorway.
static const struct
{
    u16 source;
    u8 first, last;
    u16 destination;
    u8 entry;
    u16 returnMap;
    u8 returnWarp;
} sHnsWarpExceptions[] = {
    {MAP_JOHTO_ROUTE29, 1, 1,
     MAP_JOHTO_ROUTE29_NORTH_GATEHOUSE, 1, MAP_JOHTO_ROUTE29, 0},
    {MAP_JOHTO_ROUTE34, 1, 3,
     MAP_JOHTO_ILEX_FOREST_NORTH_GATEHOUSE, 1, MAP_JOHTO_ROUTE34, 0},
    {MAP_JOHTO_ROUTE35, 1, 1,
     MAP_JOHTO_ROUTE35_GATEHOUSE, 1, MAP_JOHTO_ROUTE35, 0},
    {MAP_JOHTO_ROUTE35, 3, 3,
     MAP_JOHTO_NATIONAL_PARK_SOUTH_GATEHOUSE, 0, MAP_JOHTO_ROUTE35, 2},
    {MAP_JOHTO_ROUTE36, 2, 3,
     MAP_JOHTO_GATE_RUINS_OF_ALPH_ROUTE36, 0, MAP_JOHTO_ROUTE36, 1},
    {MAP_JOHTO_ROUTE43, 1, 1,
     MAP_JOHTO_ROUTE43_SOUTH_GATEHOUSE, 1, MAP_JOHTO_ROUTE43, 0},
    {MAP_JOHTO_ROUTE43, 4, 4,
     MAP_JOHTO_ROUTE43_NORTH_GATEHOUSE, 1, MAP_JOHTO_ROUTE43, 3},
    {MAP_JOHTO_ROUTE46, 1, 1,
     MAP_JOHTO_ROUTE29_NORTH_GATEHOUSE, 0, MAP_JOHTO_ROUTE46, 0},
    {MAP_JOHTO_ROUTE26, 0, 0,
     MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, 0, MAP_JOHTO_ROUTE26, 1},
    {MAP_JOHTO_ROUTE26, 2, 2,
     MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, 0, MAP_JOHTO_ROUTE26, 1},
    {MAP_JOHTO_GOLDENROD_CITY, 1, 1,
     MAP_JOHTO_ROUTE35_GATEHOUSE, 0, MAP_JOHTO_GOLDENROD_CITY, 0},
    {MAP_JOHTO_INDIGO_PLATEAU, 2, 2,
     MAP_JOHTO_VICTORY_ROAD_3F, 0, MAP_JOHTO_INDIGO_PLATEAU, 1},
    {MAP_JOHTO_ECRUTEAK_CITY_GYM, 2, 106,
     MAP_JOHTO_ECRUTEAK_CITY_GYM, 1, MAP_JOHTO_ECRUTEAK_CITY_GYM, 1},
    {MAP_JOHTO_AZALEA_TOWN_GYM_ARENA, 0, 0,
     MAP_JOHTO_AZALEA_TOWN, 5, MAP_JOHTO_AZALEA_TOWN_GYM, 0},
    {MAP_JOHTO_ILEX_FOREST, 2, 2,
     MAP_JOHTO_ILEX_FOREST_NORTH_GATEHOUSE, 0, MAP_JOHTO_ILEX_FOREST, 1},
    {MAP_JOHTO_NATIONAL_PARK, 1, 1,
     MAP_JOHTO_NATIONAL_PARK_SOUTH_GATEHOUSE, 1, MAP_JOHTO_NATIONAL_PARK, 0},
    {MAP_JOHTO_NATIONAL_PARK, 3, 4,
     MAP_JOHTO_NATIONAL_PARK_SOUTH_GATEHOUSE, 1, MAP_JOHTO_NATIONAL_PARK, 0},
    {MAP_JOHTO_VIOLET_CITY_WEST_GATEHOUSE, 0, 0,
     MAP_JOHTO_VIOLET_CITY, 0, MAP_JOHTO_ROUTE31_GATEHOUSE, 1},
    {MAP_JOHTO_VIOLET_CITY_WEST_GATEHOUSE, 1, 1,
     MAP_JOHTO_ROUTE36, 0, MAP_JOHTO_NATIONAL_PARK_EAST_GATEHOUSE, 1},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_EXTERIOR, 0, 0,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_5F, 2, MAP_JOHTO_OLIVINE_LIGHTHOUSE_6F, 0},
    {MAP_JOHTO_MAHOGANY_TOWN_GYM_ROOM2, 0, 0,
     MAP_JOHTO_MAHOGANY_TOWN, 2, MAP_JOHTO_MAHOGANY_TOWN_GYM, 0},
    {MAP_JOHTO_MAHOGANY_TOWN_GYM_LEADER_ROOM, 0, 0,
     MAP_JOHTO_MAHOGANY_TOWN, 2, MAP_JOHTO_MAHOGANY_TOWN_GYM, 0},
    {MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, 1, 1,
     MAP_JOHTO_VICTORY_ROAD_1F, 0, MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, 2},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 2, 3,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0, MAP_JOHTO_OLIVINE_CITY, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_2F, 2, 3,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0, MAP_JOHTO_OLIVINE_CITY, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_2F, 4, 4,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 2, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_2F, 5, 5,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 3, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 3, 4,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0, MAP_JOHTO_OLIVINE_CITY, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 5, 5,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_2F, 2, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 6, 6,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_2F, 3, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 7, 8,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0, MAP_JOHTO_OLIVINE_CITY, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 4, 5,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0, MAP_JOHTO_OLIVINE_CITY, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 6, 6,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 3, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 7, 7,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 4, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 8, 8,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 7, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 9, 9,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_3F, 8, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_5F, 3, 3,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 4, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_OLIVINE_LIGHTHOUSE_5F, 4, 4,
     MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 5, MAP_JOHTO_OLIVINE_LIGHTHOUSE_1F, 0},
    {MAP_JOHTO_ROCKET_HQ_B1F, 2, 2,
     MAP_JOHTO_ROCKET_HQ_B1F, 0, MAP_JOHTO_MAHOGANY_TOWN_MART, 1},
    {MAP_JOHTO_VICTORY_ROAD_2F, 5, 9,
     MAP_JOHTO_VICTORY_ROAD_3F, 3, MAP_JOHTO_VICTORY_ROAD_2F, 3},
    {MAP_JOHTO_VICTORY_ROAD_3F, 5, 5,
     MAP_JOHTO_VICTORY_ROAD_2F, 5, MAP_JOHTO_VICTORY_ROAD_3F, 3},
    {MAP_JOHTO_VICTORY_ROAD_3F, 6, 6,
     MAP_JOHTO_VICTORY_ROAD_2F, 6, MAP_JOHTO_VICTORY_ROAD_3F, 3},
    {MAP_JOHTO_VICTORY_ROAD_3F, 7, 7,
     MAP_JOHTO_VICTORY_ROAD_2F, 7, MAP_JOHTO_VICTORY_ROAD_3F, 3},
    {MAP_JOHTO_VICTORY_ROAD_3F, 8, 8,
     MAP_JOHTO_VICTORY_ROAD_2F, 8, MAP_JOHTO_VICTORY_ROAD_3F, 3},
    {MAP_JOHTO_VICTORY_ROAD_3F, 9, 9,
     MAP_JOHTO_VICTORY_ROAD_2F, 9, MAP_JOHTO_VICTORY_ROAD_3F, 3},
    {MAP_JOHTO_BELLCHIME_TRAIL, 2, 3,
     MAP_JOHTO_ECRUTEAK_CITY_SAGE_OFFICE2, 0, MAP_JOHTO_BELLCHIME_TRAIL, 0},
};
#endif
TEST("Horizon M4 Johto: every compiled binding and warp is reciprocal in Johto")
{
    EXPECT_EQ(MAP_JOHTO_NEW_BARK_TOWN, 0x4B01);
    EXPECT_EQ(HORIZON_MAP_JOHTO_MT_SILVER, 0x4B7E);
    for (u32 i = 0; i < ARRAY_COUNT(sMaps); i++)
    {
        u16 map = sMaps[i];
        EXPECT_EQ(HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)), HORIZON_REGION_JOHTO);
        EXPECT(HorizonWorld_GetStableIdForMap(MAP_GROUP(map), MAP_NUM(map)) != HORIZON_STABLE_ID_INVALID);
        const struct MapHeader *h = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(map), MAP_NUM(map));
        EXPECT(h->mapLayout != NULL);
        EXPECT((h->mapLayout->width + MAP_OFFSET_W) * (h->mapLayout->height + MAP_OFFSET_H) <= MAX_MAP_DATA_SIZE);
        for (u32 j = 0; j < h->events->warpCount; j++)
        {
            const struct WarpEvent *w = &h->events->warps[j];
#ifdef HORIZON_M5_WORLD
            // The panel stores a return warp in SaveBlock1. Never index
            // the physical map table with MAP_DYNAMIC (0x7F7F).
            u16 destination = HorizonWorld_PackMapId(w->mapGroup, w->mapNum);
            if (map == MAP_JOHTO_GOLDENROD_CITY_DEPARTMENT_STORE_ELEVATOR)
            {
                EXPECT_EQ(h->events->warpCount, 1);
                EXPECT_EQ(destination, MAP_DYNAMIC);
                EXPECT_EQ(w->warpId, 255);
                EXPECT_EQ(w->x, 2);
                EXPECT_EQ(w->y, 5);
                continue;
            }
#endif
            const struct MapHeader *t = Overworld_GetMapHeaderByGroupAndId(w->mapGroup, w->mapNum);
            EXPECT(w->warpId < t->events->warpCount);
            const struct WarpEvent *r = &t->events->warps[w->warpId];
#ifdef HORIZON_M5_WORLD
            if (destination == MAP_JOHTO_GOLDENROD_CITY_DEPARTMENT_STORE_ELEVATOR)
            {
                EXPECT(map == MAP_JOHTO_GOLDENROD_CITY_MART
                    || (map >= MAP_JOHTO_GOLDENROD_CITY_DEPARTMENT_STORE_2F
                        && map <= MAP_JOHTO_GOLDENROD_CITY_DEPARTMENT_STORE_B1F));
                EXPECT_EQ(w->warpId, 0);
                EXPECT_EQ(HorizonWorld_PackMapId(r->mapGroup, r->mapNum), MAP_DYNAMIC);
                EXPECT_EQ(r->warpId, 255);
                continue;
            }
            u16 returnMap = map;
            u8 returnWarp = j;
            for (u32 k = 0; k < ARRAY_COUNT(sHnsWarpExceptions); k++)
            {
                if (map != sHnsWarpExceptions[k].source
                    || j < sHnsWarpExceptions[k].first || j > sHnsWarpExceptions[k].last)
                    continue;
                EXPECT_EQ(HorizonWorld_PackMapId(w->mapGroup, w->mapNum), sHnsWarpExceptions[k].destination);
                EXPECT_EQ(w->warpId, sHnsWarpExceptions[k].entry);
                returnMap = sHnsWarpExceptions[k].returnMap;
                returnWarp = sHnsWarpExceptions[k].returnWarp;
                break;
            }
            EXPECT_EQ(HorizonWorld_PackMapId(r->mapGroup, r->mapNum), returnMap);
            EXPECT_EQ(r->warpId, returnWarp);
#else
            EXPECT_EQ(HorizonWorld_PackMapId(r->mapGroup, r->mapNum), map);
            EXPECT_EQ(r->warpId, j);
#endif
        }
    }
}

TEST("Horizon M4 Johto: linked tile banks and themed room fixtures fit native limits")
{
    for (u32 i = 0; i < ARRAY_COUNT(sMaps); i++)
    {
        u16 map = sMaps[i];
        const struct MapLayout *layout = Overworld_GetMapHeaderByGroupAndId(
            MAP_GROUP(map), MAP_NUM(map))->mapLayout;
        const struct Tileset *primary = layout->primaryTileset;
        const struct Tileset *secondary = layout->secondaryTileset;
        EXPECT(!primary->isSecondary);
        EXPECT(secondary->isSecondary);
#ifdef HORIZON_M5_WORLD
        EXPECT(primary->tiles != NULL);
        EXPECT(secondary->tiles != NULL);
        u32 priMax = (layout->isFrlg ? 640u : 512u) * 32u;
        u32 secMax = (layout->isFrlg ? 384u : 512u) * 32u;
        if (primary->isCompressed && (primary->tiles[0] & 0xFF) == 0x10)
            EXPECT_LE(primary->tiles[0] >> 8, priMax);
        if (secondary->isCompressed && (secondary->tiles[0] & 0xFF) == 0x10)
            EXPECT_LE(secondary->tiles[0] >> 8, secMax);
#else
        EXPECT(primary->isCompressed);
        EXPECT(secondary->isCompressed);
        // The LZ77 header stores the decompressed byte count in the upper 24 bits.
        EXPECT_EQ(primary->tiles[0] >> 8, 512 * 32);
        EXPECT_EQ(secondary->tiles[0] >> 8, 512 * 32);
#endif
    }

#ifndef HORIZON_M5_WORLD
    const struct MapLayout *shrine = Overworld_GetMapHeaderByGroupAndId(
        MAP_GROUP(MAP_JOHTO_DRAGONS_DEN_SHRINE), MAP_NUM(MAP_JOHTO_DRAGONS_DEN_SHRINE))->mapLayout;
    const struct MapLayout *den = Overworld_GetMapHeaderByGroupAndId(
        MAP_GROUP(MAP_JOHTO_DRAGONS_DEN_1F), MAP_NUM(MAP_JOHTO_DRAGONS_DEN_1F))->mapLayout;
    EXPECT(shrine->secondaryTileset == &gTileset_JohtoM4NativeDragonsDen_ShrineSecondary);
    EXPECT(den->secondaryTileset == &gTileset_JohtoM4CaveSecondary);
    u16 altarWall = shrine->map[8 * shrine->width + 6];
    u16 aisle = shrine->map[10 * shrine->width + 6];
    EXPECT(UNPACK_COLLISION(altarWall));
    EXPECT_EQ(UNPACK_COLLISION(aisle), 0);
    EXPECT(UNPACK_METATILE(altarWall) >= 512);
    EXPECT(UNPACK_METATILE(altarWall) != UNPACK_METATILE(aisle));

    const struct MapLayout *city = Overworld_GetMapHeaderByGroupAndId(
        MAP_GROUP(MAP_JOHTO_GOLDENROD_CITY), MAP_NUM(MAP_JOHTO_GOLDENROD_CITY))->mapLayout;
    for (s32 y = 6; y < 60; y++)
    {
        for (s32 x = 49; x < 91; x++)
        {
            u16 block = city->map[y * city->width + x];
            if (UNPACK_COLLISION(block))
                continue;
            u16 cell = UNPACK_METATILE(block);
            const struct Tileset *bank = cell < 512 ? city->primaryTileset : city->secondaryTileset;
            u16 behavior = UNPACK_BEHAVIOR(bank->metatileAttributes[cell & 511]);
            EXPECT(behavior != MB_TALL_GRASS && behavior != MB_LONG_GRASS);
        }
    }
#endif
}

static void StartJohto(void)
{
    Sav2_ClearSetDefault();
    StringCopy(gSaveBlock2Ptr->playerName, COMPOUND_STRING("A"));
    NewGameInitData();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    CreateRandomMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_CHIKORITA, 15);
    CalculatePlayerPartyCount();
}

static void EnterCenter(u16 town, u16 center)
{
    const struct MapHeader *outside = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(town), MAP_NUM(town));
    for (u32 i = 0; i < outside->events->warpCount; i++)
    {
        const struct WarpEvent *door = &outside->events->warps[i];
        if (HorizonWorld_PackMapId(door->mapGroup, door->mapNum) != center)
            continue;
        LoadField(town, door->x, door->y + 1, DIR_NORTH);
        SetWarpDestination(door->mapGroup, door->mapNum, door->warpId, -1, -1);
        DoWarp();
        FinishScene(NULL);
        EXPECT_EQ(CurrentMap(), center);
        return;
    }
    EXPECT(FALSE);
}

static void WalkToCounter(void)
{
#ifdef HORIZON_M5_WORLD
    const struct ObjectEventTemplate *nurse = &gMapHeader.events->objectEvents[0];
    const s16 targetX = nurse->x + MAP_OFFSET;
    const s16 targetY = nurse->y + 2 + MAP_OFFSET;
    for (u32 f = 0; f < 600; f++)
    {
        s16 x, y;
        PlayerGetDestCoords(&x, &y);
        if (y > targetY)
            Frame(DPAD_UP);
        else if (x > targetX)
            Frame(DPAD_LEFT);
        else if (x < targetX)
            Frame(DPAD_RIGHT);
        else
            break;
    }
    for (u32 f = 0; f < 32; f++)
        Frame(0);
    s16 x, y;
    PlayerGetDestCoords(&x, &y);
    EXPECT_EQ(x, targetX);
    EXPECT_EQ(y, targetY);
#else
    for (u32 f = 0; f < 600; f++)
    {
        s16 x, y;
        PlayerGetDestCoords(&x, &y);
        if (y > 20)
            Frame(DPAD_UP);
        else if (x > 15)
            Frame(DPAD_LEFT);
        else if (x < 15)
            Frame(DPAD_RIGHT);
        else
            break;
    }
    for (u32 f = 0; f < 32; f++)
        Frame(0);
    s16 x, y;
    PlayerGetDestCoords(&x, &y);
    EXPECT_EQ(x, 15);
    EXPECT_EQ(y, 20);
#endif
    ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], DIR_NORTH);
}

static void LeaveCenter(void)
{
    // Complete an overworld load to tear down the Center's background RFU
    // search before the test runner checks for leaked allocations.
    LoadField(MAP_JOHTO_ROUTE29, 18, 8, DIR_EAST);
}

TEST("Horizon M4 Johto: four Centers finish fresh-game heals after an exterior warp")
{
    static const u16 stops[][2] = {
        {MAP_JOHTO_CHERRYGROVE_CITY, MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_1F},
        {MAP_JOHTO_AZALEA_TOWN, MAP_JOHTO_AZALEA_TOWN_POKEMON_CENTER_1F},
        {MAP_JOHTO_GOLDENROD_CITY, MAP_JOHTO_GOLDENROD_CITY_POKEMON_CENTER_1F},
        {MAP_JOHTO_INDIGO_PLATEAU, MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F},
    };
    gTestRunnerState.timeoutSeconds = 120;
    for (u32 i = 0; i < ARRAY_COUNT(stops); i++)
    {
        StartJohto();
        // The test runner reuses EWRAM, so restore its cold-boot contents.
        TestRunner_ResetUnionRoomPlayerName();
        EXPECT_EQ(TestRunner_GetUnionRoomNameFirstByte(), 0);
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
        u16 hp = 1;
        SetMonData(mon, MON_DATA_HP, &hp);
        EnterCenter(stops[i][0], stops[i][1]);
        EXPECT_EQ(TestRunner_GetUnionRoomNameFirstByte(), EOS);
        WalkToCounter();
        Frame(A_BUTTON);
        EXPECT(!Ready());
        FinishScene(NULL);
        EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
        EXPECT(Ready());
        LeaveCenter();
        CloseField();
    }
}

TEST("Horizon M4 Johto: visiting unlocks local Fly landings without crossing regions")
{
    StartJohto();
    HorizonSave_GrantFieldAction(HORIZON_ACTION_FLY);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 4);
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 5);
    LoadField(MAP_JOHTO_ROUTE29, 18, 8, DIR_EAST);

    #define FLY_POINT(section, flag, map, heal) {section, flag},
    static const u16 points[][2] = {HORIZON_JOHTO_FLY_POINTS(FLY_POINT)};
    #undef FLY_POINT
    for (u32 i = 0; i < ARRAY_COUNT(points); i++)
    {
        sFlyDestination.mapSecId = points[i][0];
        EXPECT(!FlagGet(points[i][1]));
        EXPECT(!CanFlyToRegionMapDestination(&sFlyDestination));
        EXPECT_EQ(GetRegionMapType(points[i][0]), REGION_MAP_JOHTO);
    }

    LoadField(MAP_JOHTO_GOLDENROD_CITY, 64, 49, DIR_NORTH);
    EXPECT(FlagGet(FLAG_VISITED_JOHTO_GOLDENROD_CITY));
    // Enter the Plateau Center independently of its exterior visit flag.
    LoadField(MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, 8, 13, DIR_NORTH);
    EXPECT(FlagGet(FLAG_VISITED_JOHTO_INDIGO_PLATEAU));
    LoadField(MAP_JOHTO_ROUTE29, 18, 8, DIR_EAST);

    const u16 sections[] = {MAPSEC_JOHTO_GOLDENROD_CITY, MAPSEC_JOHTO_INDIGO_PLATEAU};
    for (u32 i = 0; i < ARRAY_COUNT(sections); i++)
    {
        const struct RegionMapLocation *point = &gRegionMapEntries[sections[i]];
        EXPECT_EQ(GetRegionMapSecIdAt(point->x + 1, point->y + 2), sections[i]);
        sFlyDestination.mapSecId = sections[i];
        EXPECT(CanFlyToRegionMapDestination(&sFlyDestination));
        SetFlyDestination(&sFlyDestination);
        EXPECT_EQ(GetDestinationWarpMapHeader()->regionMapSectionId, sections[i]);
    }
    FlagSet(FLAG_VISITED_FORTREE_CITY);
    sFlyDestination.mapSecId = MAPSEC_FORTREE_CITY;
    EXPECT(!CanFlyToRegionMapDestination(&sFlyDestination));
    LoadField(MAP_ROUTE104, 13, 46, DIR_NORTH);
    EXPECT(CanFlyToRegionMapDestination(&sFlyDestination));
    for (u32 i = 0; i < ARRAY_COUNT(sections); i++)
    {
        sFlyDestination.mapSecId = sections[i];
        EXPECT(!CanFlyToRegionMapDestination(&sFlyDestination));
    }
    CloseField();
}

TEST("Horizon M4 Johto: all nine new Centers heal across solid counters and recover blackouts")
{
    static const u16 centers[] = {
        MAP_JOHTO_AZALEA_TOWN_POKEMON_CENTER_1F,
        MAP_JOHTO_GOLDENROD_CITY_POKEMON_CENTER_1F,
        MAP_JOHTO_ECRUTEAK_CITY_POKEMON_CENTER_1F,
        MAP_JOHTO_OLIVINE_CITY_POKEMON_CENTER_1F,
        MAP_JOHTO_CIANWOOD_CITY_POKEMON_CENTER_1F,
        MAP_JOHTO_MAHOGANY_TOWN_POKEMON_CENTER_1F,
        MAP_JOHTO_BLACKTHORN_CITY_POKEMON_CENTER_1F,
        MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F,
        MAP_JOHTO_ROUTE32_POKEMON_CENTER_1F
    };
#ifdef HORIZON_M5_WORLD
    // Include the nine PC boot messages, screen flickers and shutdowns.
    gTestRunnerState.timeoutSeconds = 300;
#else
    gTestRunnerState.timeoutSeconds = 240;
#endif
    StartJohto();
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    for (u32 i = 0; i < ARRAY_COUNT(centers); i++)
    {
        u16 hp = 1;
        SetMonData(mon, MON_DATA_HP, &hp);
#ifdef HORIZON_M5_WORLD
        const struct MapHeader *chdr = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(centers[i]), MAP_NUM(centers[i]));
        const struct ObjectEventTemplate *nurse = &chdr->events->objectEvents[0];
        const struct BgEvent *pc = &chdr->events->bgEvents[0];
        const s16 nx = nurse->x, ny = nurse->y + 2;
        const s16 pcX = pc->x, pcY = pc->y + 1;
        LoadField(centers[i], nx, ny, DIR_NORTH);
        EXPECT_EQ(MapGridGetMetatileBehaviorAt(nx + MAP_OFFSET, ny - 1 + MAP_OFFSET), MB_COUNTER);
        EXPECT(MapGridGetCollisionAt(nx + MAP_OFFSET, ny - 1 + MAP_OFFSET) != 0);
        EXPECT(MapGridGetCollisionAt(pcX + MAP_OFFSET, pcY - 1 + MAP_OFFSET) != 0);
#else
        LoadField(centers[i], 8, 13, DIR_NORTH);
        EXPECT_EQ(MapGridGetMetatileBehaviorAt(15, 19), MB_COUNTER);
        EXPECT(MapGridGetCollisionAt(15, 19) != 0);
        EXPECT(MapGridGetCollisionAt(19, 17) != 0);
#endif
        Frame(A_BUTTON);
        EXPECT(!Ready());
        FinishScene(NULL);
        EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
        u8 heal = GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation);
        EXPECT(heal != HEAL_LOCATION_NONE);
        EXPECT_EQ(HorizonSave_GetHealLocation(HORIZON_REGION_JOHTO), heal);
        hp = 0;
        SetMonData(mon, MON_DATA_HP, &hp);
        gBattleOutcome = B_OUTCOME_LOST;
        SetMainCallback1(NULL);
        SetMainCallback2(CB2_WhiteOut);
        for (u32 f = 0; f < 1600 && !Ready(); f++) Frame(f % 8 == 0 ? A_BUTTON : 0);
        EXPECT(Ready());
        EXPECT_EQ(CurrentMap(), centers[i]);
#ifdef HORIZON_M5_WORLD
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, nx);
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, ny);
#else
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, 8);
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, 13);
#endif
        EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
#ifdef HORIZON_M5_WORLD
        LoadField(centers[i], pcX, pcY, DIR_NORTH);
        const u16 off = MapGridGetMetatileIdAt(pcX + MAP_OFFSET, pcY - 1 + MAP_OFFSET);
#else
        LoadField(centers[i], 12, 11, DIR_NORTH);
#endif
        Frame(A_BUTTON);
        for (u32 f = 0; f < 60; f++) Frame(0);
        EXPECT(!Ready());
#ifdef HORIZON_M5_WORLD
        EXPECT(MapGridGetMetatileIdAt(pcX + MAP_OFFSET, pcY - 1 + MAP_OFFSET) != off);
        EXPECT_EQ(MapGridGetMetatileBehaviorAt(pcX + MAP_OFFSET, pcY - 1 + MAP_OFFSET), MB_PC);
#endif
        for (u32 f = 0; f < 600 && !Ready(); f++) Frame(f % 8 == 0 ? B_BUTTON : 0);
        EXPECT(Ready());
#ifdef HORIZON_M5_WORLD
        EXPECT_EQ(MapGridGetMetatileIdAt(pcX + MAP_OFFSET, pcY - 1 + MAP_OFFSET), off);
#endif
    }
    LeaveCenter();
    CloseField();
}

TEST("Horizon M4 Johto: every new Mart has a working solid service counter")
{
#ifdef HORIZON_M5_WORLD
    static const struct { u16 map; s16 px, py, cx, cy; u8 dir; } marts[] = {
        {MAP_JOHTO_AZALEA_TOWN_MART, 4, 3, 3, 3, DIR_WEST},
        {MAP_JOHTO_ECRUTEAK_CITY_MART, 4, 3, 3, 3, DIR_WEST},
        {MAP_JOHTO_OLIVINE_CITY_MART, 4, 3, 3, 3, DIR_WEST},
        {MAP_JOHTO_BLACKTHORN_CITY_MART, 4, 3, 3, 3, DIR_WEST},
        {MAP_JOHTO_GOLDENROD_CITY_MART, 15, 7, 15, 6, DIR_NORTH},
        {MAP_JOHTO_CIANWOOD_CITY_MART, 7, 9, 7, 8, DIR_NORTH},
        {MAP_JOHTO_MAHOGANY_TOWN_MART, 4, 5, 3, 5, DIR_WEST},
    };
    StartJohto();
    for (u32 i = 0; i < ARRAY_COUNT(marts); i++)
    {
        LoadField(marts[i].map, marts[i].px, marts[i].py, marts[i].dir);
        EXPECT_EQ(MapGridGetMetatileBehaviorAt(marts[i].cx + MAP_OFFSET, marts[i].cy + MAP_OFFSET), MB_COUNTER);
        EXPECT(MapGridGetCollisionAt(marts[i].cx + MAP_OFFSET, marts[i].cy + MAP_OFFSET) != 0);
        Frame(A_BUTTON);
        EXPECT(!Ready());
        for (u32 f = 0; f < 300 && ScriptContext_IsEnabled(); f++) Frame(f % 8 == 0 ? A_BUTTON : 0);
        EXPECT(!ScriptContext_IsEnabled());
        Frame(B_BUTTON);
        for (u32 f = 0; f < 600 && !Ready(); f++) Frame(f % 8 == 0 ? A_BUTTON : 0);
        EXPECT(Ready());
    }
    CloseField();
#else
    static const u16 marts[] = {
        MAP_JOHTO_AZALEA_TOWN_MART,
        MAP_JOHTO_ECRUTEAK_CITY_MART,
        MAP_JOHTO_OLIVINE_CITY_MART,
        MAP_JOHTO_BLACKTHORN_CITY_MART,
        MAP_JOHTO_GOLDENROD_CITY_MART,
        MAP_JOHTO_CIANWOOD_CITY_MART,
        MAP_JOHTO_MAHOGANY_TOWN_MART
    };
    StartJohto();
    for (u32 i = 0; i < ARRAY_COUNT(marts); i++)
    {
        LoadField(marts[i], 3, 8, DIR_NORTH);
        EXPECT_EQ(MapGridGetMetatileBehaviorAt(10, 14), MB_COUNTER);
        EXPECT(MapGridGetCollisionAt(10, 14) != 0);
        Frame(A_BUTTON);
        EXPECT(!Ready());
        for (u32 f = 0; f < 300 && ScriptContext_IsEnabled(); f++) Frame(f % 8 == 0 ? A_BUTTON : 0);
        EXPECT(!ScriptContext_IsEnabled());
        Frame(B_BUTTON);
        for (u32 f = 0; f < 600 && !Ready(); f++) Frame(f % 8 == 0 ? A_BUTTON : 0);
        EXPECT(Ready());
    }
    CloseField();
#endif
}

TEST("Horizon M4 Johto: every new Cable Club responds across counters without saving")
{
    static const u16 clubs[] = {
        MAP_JOHTO_AZALEA_TOWN_POKEMON_CENTER_2F,
        MAP_JOHTO_GOLDENROD_CITY_POKEMON_CENTER_2F,
        MAP_JOHTO_ECRUTEAK_CITY_POKEMON_CENTER_2F,
        MAP_JOHTO_OLIVINE_CITY_POKEMON_CENTER_2F,
        MAP_JOHTO_CIANWOOD_CITY_POKEMON_CENTER_2F,
        MAP_JOHTO_MAHOGANY_TOWN_POKEMON_CENTER_2F,
        MAP_JOHTO_BLACKTHORN_CITY_POKEMON_CENTER_2F,
        MAP_JOHTO_ROUTE32_POKEMON_CENTER_2F
    };
    StartJohto();
    u32 saveCounter = gSaveCounter;
    for (u32 i = 0; i < ARRAY_COUNT(clubs); i++)
    {
        for (u32 x = 4; x <= 12; x += 4)
        {
            LoadField(clubs[i], x, 8, DIR_NORTH);
            EXPECT_EQ(MapGridGetMetatileBehaviorAt(x + 7, 14), MB_COUNTER);
            EXPECT(MapGridGetCollisionAt(x + 7, 14) != 0);
            Frame(A_BUTTON);
            EXPECT(!Ready());
            FinishScene(NULL);
            EXPECT_EQ(gSaveCounter, saveCounter);
        }
    }
    CloseField();
}

TEST("Horizon M4 Johto: Olivine Harbor and Indigo Plateau entrances load and round trip")
{
#ifdef HORIZON_M5_WORLD
    static const struct { u16 from, to; s16 x, y; bool8 door; } entrances[] = {
        {MAP_JOHTO_OLIVINE_HARBOR, MAP_JOHTO_OLIVINE_HARBOR_GATEHOUSE, 15, 10, FALSE},
        {MAP_JOHTO_INDIGO_PLATEAU, MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, 11, 6, TRUE},
        {MAP_JOHTO_INDIGO_PLATEAU_LANCE_ROOM, MAP_JOHTO_INDIGO_PLATEAU_KAREN_ROOM, 6, 19, FALSE},
        {MAP_JOHTO_NATIONAL_PARK, MAP_JOHTO_NATIONAL_PARK_SOUTH_GATEHOUSE, 12, 49, FALSE},
    };
    StartJohto();
    // Traversing Lance's exit must satisfy Karen's normal League-room gate.
    EXPECT(HorizonSave_SetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_BRUNO, TRUE));
    for (u32 i = 0; i < ARRAY_COUNT(entrances); i++)
    {
        const s16 x = entrances[i].x, y = entrances[i].y;
        const bool8 door = entrances[i].door;
        s16 approachY = y + (door ? 1 : -1);
        LoadField(entrances[i].from, x, approachY, door ? DIR_NORTH : DIR_SOUTH);
        EXPECT_EQ(CurrentMap(), entrances[i].from);
        EXPECT_EQ(MapGridGetCollisionAt(x + MAP_OFFSET, approachY + MAP_OFFSET), 0);
        EXPECT_EQ(MapGridGetCollisionAt(x + MAP_OFFSET, y + MAP_OFFSET), door);
        u8 behavior = MapGridGetMetatileBehaviorAt(x + MAP_OFFSET, y + MAP_OFFSET);
        EXPECT(door ? MetatileBehavior_IsWarpDoor(behavior) : MetatileBehavior_IsSouthArrowWarp(behavior));
        for (u16 f = 0; f < 45 && CurrentMap() == entrances[i].from; f++)
            Frame(door ? DPAD_UP : DPAD_DOWN);
        FinishScene(NULL);
        EXPECT_EQ(CurrentMap(), entrances[i].to);
    }
#else
    static const u16 maps[] = {MAP_JOHTO_OLIVINE_HARBOR, MAP_JOHTO_INDIGO_PLATEAU, MAP_JOHTO_INDIGO_PLATEAU_LANCE_ROOM, MAP_JOHTO_NATIONAL_PARK};
    StartJohto();
    for (u32 i = 0; i < ARRAY_COUNT(maps); i++)
    {
        const struct MapHeader *h = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(maps[i]), MAP_NUM(maps[i]));
        const struct WarpEvent *w = &h->events->warps[0];
        LoadField(maps[i], w->x, w->y, DIR_NORTH);
        EXPECT_EQ(CurrentMap(), maps[i]);
        EXPECT_EQ(MapGridGetCollisionAt(w->x + 7, w->y + 7), 0);
        SetWarpDestination(w->mapGroup, w->mapNum, w->warpId, -1, -1);
        WarpIntoMap();
        EXPECT_EQ(CurrentMap(), HorizonWorld_PackMapId(w->mapGroup, w->mapNum));
    }
#endif
    CloseField();
}

TEST("Horizon M4 Johto: the gate opens only with a complete Johto or Kanto badge set")
{
    bool8 allowed;
    u8 johto, kanto, hoenn;
    PARAMETRIZE_LABEL("%s", "Hoenn") { johto = 0; kanto = 0; hoenn = 8; allowed = FALSE; }
    PARAMETRIZE_LABEL("%s", "mixed") { johto = 4; kanto = 4; hoenn = 0; allowed = FALSE; }
    PARAMETRIZE_LABEL("%s", "Johto") { johto = 8; kanto = 0; hoenn = 0; allowed = TRUE; }
    PARAMETRIZE_LABEL("%s", "Kanto") { johto = 0; kanto = 8; hoenn = 0; allowed = TRUE; }
#ifdef HORIZON_M5_WORLD
    extern const u8 HorizonKanto_Text_BorderRefusal[];
#else
    extern const u8 HorizonM4_Text_IndigoGateRefusal[];
#endif

    StartJohto();
    const u8 totals[] = {johto, kanto, hoenn};
    for (u8 region = 0; region < ARRAY_COUNT(totals); region++)
        for (u8 badge = 0; badge < totals[region]; badge++)
            EXPECT(HorizonSave_GrantBadge(region, badge));

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, 11, 2, allowed ? DIR_NORTH : DIR_EAST);
#else
    LoadField(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, 11, 3, DIR_NORTH);
#endif
    for (u8 frame = 0; frame < 32 && Ready() && CurrentMap() == MAP_JOHTO_VICTORY_ROAD_GATEHOUSE; frame++)
        Frame(DPAD_UP);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(FinishScene(HorizonKanto_Text_BorderRefusal), !allowed);
    if (!allowed)
    {
        s16 x, y;
        PlayerGetDestCoords(&x, &y);
        EXPECT_EQ(x, 11 + MAP_OFFSET);
        EXPECT_EQ(y, 2 + MAP_OFFSET);
        EXPECT_EQ(GetPlayerFacingDirection(), DIR_NORTH);
    }
#else
    EXPECT_EQ(FinishScene(HorizonM4_Text_IndigoGateRefusal), !allowed);
#endif
    EXPECT_EQ(CurrentMap(), allowed ? MAP_JOHTO_VICTORY_ROAD_1F : MAP_JOHTO_VICTORY_ROAD_GATEHOUSE);
    CloseField();
}
#endif
