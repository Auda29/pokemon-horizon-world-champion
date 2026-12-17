#include "global.h"
#ifdef HORIZON_M3_HUB
#include "test/test.h"
#include "constants/maps.h"
#include "constants/event_objects.h"
#include "constants/heal_locations.h"
#include "constants/metatile_behaviors.h"
#include "horizon_gba_world.h"
#include "horizon_m3_maps.h"
#include "horizon_gba_save.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_message_box.h"
#include "field_player_avatar.h"
#include "fieldmap.h"
#include "heal_location.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "palette.h"
#include "play_time.h"
#include "pokemon.h"
#include "script.h"
#include "sound.h"
#include "string_util.h"
#include "task.h"
#include "battle.h"

#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m5.h"

TEST("Horizon M16.1: Continue preserves cross-border heals and repairs invalid recovery warps")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_ROUTE23), .mapNum = MAP_NUM(MAP_ROUTE23)};
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_ROUTE23), MAP_NUM(MAP_ROUTE23));
    SetLastHealLocationWarp(HEAL_LOCATION_KANTO_VIRIDIAN_CITY);
    SetLastHealLocationWarp(HEAL_LOCATION_HORIZON_M92_MT_SILVER);
    SetEscapeWarp(-1, -1, WARP_ID_NONE, -1, -1);
    HorizonM5_ResumeCareer();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    EXPECT(FlagGet(FLAG_VISITED_JOHTO_MT_SILVER));
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), 124);
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->escapeWarp), 124);
    gSaveBlock1Ptr->lastHealLocation.x = 30000;
    gSaveBlock1Ptr->escapeWarp.mapGroup = -1;
    HorizonM5_ResumeCareer();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_KANTO_VIRIDIAN_CITY);
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->escapeWarp), HEAL_LOCATION_KANTO_VIRIDIAN_CITY);
    for (u32 id = 128; id <= 132; id++)
        EXPECT(HorizonM5_ValidRecovery(id));
}

extern const u8 HorizonM104_SandgemTown_PokemonCenter_2F_Desk1_Text[];
extern const u8 HorizonM104_SandgemTown_PokemonCenter_2F_Desk2_Text[];
extern const u8 HorizonM104_SandgemTown_PokemonCenter_2F_Desk3_Text[];
#endif

#define MAP_ENTRY(map, stable) map,
static const u16 sMaps[] = {
    MAP_PALLET_TOWN, MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F,
    MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F, MAP_SINNOH_ROUTE219,
    HORIZON_M3_KANTO_MAP_LIST(MAP_ENTRY)
    HORIZON_M3_SINNOH_MAP_LIST(MAP_ENTRY)
};
#undef MAP_ENTRY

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


TEST("Horizon M3: four-region bindings and every imported compiled warp round-trip")
{
    static const u16 examples[] = {MAP_ROUTE104, MAP_JOHTO_NEW_BARK_TOWN, MAP_PALLET_TOWN, MAP_SINNOH_ROUTE219};
    static const u8 regions[] = {HORIZON_REGION_HOENN,HORIZON_REGION_JOHTO,HORIZON_REGION_KANTO,HORIZON_REGION_SINNOH};
    for (u32 i = 0; i < ARRAY_COUNT(examples); i++)
    {
        u8 group, number, region;
        u16 map = examples[i];
        EXPECT_EQ(HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)), regions[i]);
        u32 stable = HorizonWorld_GetStableIdForMap(MAP_GROUP(map), MAP_NUM(map));
        EXPECT(stable != HORIZON_STABLE_ID_INVALID);
        EXPECT(HorizonWorld_ResolveStableId(stable, &group, &number, &region));
        EXPECT_EQ(HorizonWorld_PackMapId(group, number), map);
        EXPECT_EQ(region, regions[i]);
    }
    for (u32 i = 0; i < ARRAY_COUNT(sMaps); i++)
    {
        u16 map = sMaps[i];
        u8 group, number, region;
        u32 stable = HorizonWorld_GetStableIdForMap(MAP_GROUP(map), MAP_NUM(map));
        EXPECT(stable != HORIZON_STABLE_ID_INVALID);
        EXPECT(HorizonWorld_ResolveStableId(stable, &group, &number, &region));
        EXPECT_EQ(HorizonWorld_PackMapId(group, number), map);
        EXPECT_EQ(region, HorizonWorld_GetRegionForMap(group, number));
        const struct MapHeader *header = Overworld_GetMapHeaderByGroupAndId(group, number);
        EXPECT(header->mapLayout != NULL);
        for (u32 j = 0; j < header->events->warpCount; j++)
        {
            const struct WarpEvent *warp = &header->events->warps[j];
            EXPECT(warp->mapGroup < 127 && warp->mapNum < 127);
            const struct MapHeader *target = Overworld_GetMapHeaderByGroupAndId(warp->mapGroup, warp->mapNum);
            EXPECT(warp->warpId < target->events->warpCount);
#ifdef HORIZON_M4_SINNOH_FOUNDATION
            if (HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)) == HORIZON_REGION_SINNOH)
            {
                // Platinum includes 86 genuine shared/asymmetric landings.
                // The M4 importer audits their source indices before filtering.
                EXPECT_EQ(HorizonWorld_GetRegionForMap(warp->mapGroup, warp->mapNum), HORIZON_REGION_SINNOH);
                EXPECT(target->mapLayout != NULL);
                continue;
            }
#endif
            const struct WarpEvent *reverse = &target->events->warps[warp->warpId];
            EXPECT_EQ(HorizonWorld_PackMapId(reverse->mapGroup, reverse->mapNum), map);
            u32 returnSlot = j;
#ifdef HORIZON_M5_WORLD
            // Both native doormat tiles exit through the same Pallet door.
            if (map == MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F && j == 1)
            {
                EXPECT_EQ(HorizonWorld_PackMapId(warp->mapGroup, warp->mapNum), MAP_PALLET_TOWN);
                EXPECT_EQ(warp->warpId, 3);
                returnSlot = 0;
            }
#endif
            if (MAP_GROUP(map) >= 76)
                EXPECT_EQ(reverse->warpId, returnSlot);
        }
    }
}

static void StartM3(void)
{
    Sav2_ClearSetDefault();
    StringCopy(gSaveBlock2Ptr->playerName, COMPOUND_STRING("A"));
    NewGameInitData();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    CreateRandomMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_PIPLUP, 8);
    CalculatePlayerPartyCount();
}

#ifdef HORIZON_M4_KANTO_MAPS
TEST("Horizon M4: Pallet house and Vermilion pier load on reachable solid ground")
#else
TEST("Horizon M3: Pallet house and wooden pier load on reachable solid ground")
#endif
{
    StartM3();
    LoadField(MAP_PALLET_TOWN, 6, 15, DIR_NORTH);
    EXPECT_EQ(MapGridGetCollisionAt(6 + 7, 15 + 7), 0);
    for (u32 frame = 0; frame < 120; frame++)
        Frame(DPAD_UP);
    FinishScene(NULL);
    EXPECT_EQ(CurrentMap(), MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F);
#ifdef HORIZON_M4_KANTO_MAPS
    LoadField(MAP_SSANNE_EXTERIOR, 32, 10, DIR_NORTH);
    EXPECT_EQ(MapGridGetCollisionAt(32 + 7, 10 + 7), 0);
    EXPECT_EQ(MapGridGetElevationAt(32 + 7, 10 + 7), 3);
#else
    LoadField(MAP_PALLET_TOWN, 10, 23, DIR_SOUTH);
    EXPECT_EQ(MapGridGetCollisionAt(10 + 7, 23 + 7), 0);
    EXPECT_EQ(MapGridGetElevationAt(10 + 7, 23 + 7), 3);
#endif
#ifdef HORIZON_M5_WORLD
    LoadField(MAP_SINNOH_ROUTE219, 14, 13, DIR_NORTH);
    EXPECT_EQ(gMapHeader.events->objectEventCount, 4);
    EXPECT_EQ(gMapHeader.events->objectEvents[0].graphicsId, OBJ_EVENT_GFX_TUBER_M);
    EXPECT_EQ(gMapHeader.events->objectEvents[0].trainerRange_berryTreeId, 3);
    EXPECT_EQ(gMapHeader.events->objectEvents[1].localId, 2);
    EXPECT_EQ(gMapHeader.events->objectEvents[1].graphicsId, OBJ_EVENT_GFX_ITEM_BALL);
    EXPECT_EQ(gMapHeader.events->objectEvents[1].flagId, 0x900);
    EXPECT_EQ(gMapHeader.events->objectEvents[1].x, -128);
    EXPECT_EQ(gMapHeader.events->objectEvents[1].y, -128);
    EXPECT(gMapHeader.events->objectEvents[1].script == NULL);
    EXPECT_EQ(gMapHeader.events->objectEvents[2].graphicsId, OBJ_EVENT_GFX_TUBER_F);
    EXPECT_EQ(gMapHeader.events->objectEvents[2].trainerRange_berryTreeId, 3);
    EXPECT_EQ(gMapHeader.events->objectEvents[3].localId, 4);
    EXPECT_EQ(gMapHeader.events->objectEvents[3].graphicsId, OBJ_EVENT_GFX_ITEM_BALL);
    EXPECT_EQ(gMapHeader.events->objectEvents[3].flagId, 0x1374);
    EXPECT(gMapHeader.events->objectEvents[3].script != NULL);
    EXPECT_EQ(MapGridGetCollisionAt(14 + MAP_OFFSET, 13 + MAP_OFFSET), 0);
    EXPECT_EQ(MapGridGetElevationAt(14 + MAP_OFFSET, 13 + MAP_OFFSET), 3);
    EXPECT_EQ(MapGridGetElevationAt(16 + MAP_OFFSET, 10 + MAP_OFFSET), 1);
#else
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    LoadField(MAP_SINNOH_ROUTE219, 12, 14, DIR_NORTH);
    EXPECT_EQ(gMapHeader.events->objectEventCount, 0);
    EXPECT_EQ(MapGridGetCollisionAt(12 + MAP_OFFSET, 14 + MAP_OFFSET), 0);
    EXPECT_EQ(MapGridGetElevationAt(12 + MAP_OFFSET, 14 + MAP_OFFSET), 3);
    EXPECT_EQ(MapGridGetElevationAt(13 + MAP_OFFSET, 18 + MAP_OFFSET), 1);
#else
    LoadField(MAP_SINNOH_ROUTE219, 13, 18, DIR_SOUTH);
    EXPECT_EQ(MapGridGetCollisionAt(13 + 7, 18 + 7), 0);
    EXPECT_EQ(MapGridGetElevationAt(13 + 7, 18 + 7), 3);
#endif
#endif
    CloseField();
}

TEST("Horizon M3: Pallet's original resident and lab graphics are linked in Emerald")
{
    static const u16 graphics[] = {
        OBJ_EVENT_GFX_MOM_FRLG, OBJ_EVENT_GFX_DAISY, OBJ_EVENT_GFX_PROF_OAK,
        OBJ_EVENT_GFX_SCIENTIST, OBJ_EVENT_GFX_WORKER_F, OBJ_EVENT_GFX_TOWN_MAP,
    };
    for (u8 i = 0; i < ARRAY_COUNT(graphics); i++)
    {
        const struct ObjectEventGraphicsInfo *info = GetObjectEventGraphicsInfo(graphics[i]);
        EXPECT(info != NULL);
        EXPECT(info->images != NULL);
        EXPECT(info->width != 0);
    }
}

TEST("Horizon M3: FireRed Pallet exit mats and stairs use Emerald warp behavior")
{
    StartM3();
    static const struct { u16 map; s8 x, y; u16 keys, destination; } exits[] = {
        { MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB, 6, 11, DPAD_DOWN, MAP_PALLET_TOWN },
        { MAP_PALLET_TOWN_RIVALS_HOUSE, 4, 7, DPAD_DOWN, MAP_PALLET_TOWN },
        { MAP_PALLET_TOWN_PLAYERS_HOUSE_1F, 4, 7, DPAD_DOWN, MAP_PALLET_TOWN },
#ifdef HORIZON_M5_WORLD
        { MAP_PALLET_TOWN_PLAYERS_HOUSE_1F, 10, 2, DPAD_RIGHT, MAP_PALLET_TOWN_PLAYERS_HOUSE_2F },
        { MAP_PALLET_TOWN_PLAYERS_HOUSE_2F, 10, 2, DPAD_LEFT, MAP_PALLET_TOWN_PLAYERS_HOUSE_1F },
#else
        { MAP_PALLET_TOWN_PLAYERS_HOUSE_1F, 10, 3, DPAD_UP, MAP_PALLET_TOWN_PLAYERS_HOUSE_2F },
#endif
    };
    for (u8 i = 0; i < ARRAY_COUNT(exits); i++)
    {
        LoadField(exits[i].map, exits[i].x, exits[i].y, exits[i].keys == DPAD_DOWN ? DIR_SOUTH : DIR_NORTH);
        for (u16 frame = 0; frame < 120 && CurrentMap() == exits[i].map; frame++)
            Frame(exits[i].keys);
        FinishScene(NULL);
        EXPECT_EQ(CurrentMap(), exits[i].destination);
    }
    CloseField();
}

TEST("Horizon M3: Sandgem nurse across counter heals, PC opens, blackout returns to clinic")
{
    gTestRunnerState.timeoutSeconds = 120;
    StartM3();
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    u16 hp = 1;
    SetMonData(mon, MON_DATA_HP, &hp);
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    const u8 nurseX = 7, nurseY = 4, pcX = 10, pcY = 2;
#else
    const u8 nurseX = 8, nurseY = 9, pcX = 14, pcY = 7;
#endif
    LoadField(MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F, nurseX, nurseY, DIR_NORTH);
    EXPECT_EQ(MapGridGetMetatileBehaviorAt(nurseX + 7, nurseY - 1 + 7), MB_COUNTER);
    Frame(A_BUTTON);
    EXPECT(!Ready());
    FinishScene(NULL);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_SINNOH_SANDGEM);
    LoadField(MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F, pcX, pcY, DIR_NORTH);
    EXPECT(MapGridGetCollisionAt(pcX + 7, pcY - 1 + 7) != 0);
    Frame(A_BUTTON);
    for (u32 i = 0; i < 60; i++)
        Frame(0);
    EXPECT(!Ready());
    for (u32 i = 0; i < 600 && !Ready(); i++)
        Frame(i % 8 == 0 ? B_BUTTON : 0);
    EXPECT(Ready());
    hp = 0;
    SetMonData(mon, MON_DATA_HP, &hp);
    gBattleOutcome = B_OUTCOME_LOST;
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_WhiteOut);
    for (u32 i = 0; i < 1600 && !Ready(); i++)
        Frame(i % 8 == 0 ? A_BUTTON : 0);
    EXPECT(Ready());
    EXPECT_EQ(CurrentMap(), MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F);
    EXPECT_EQ(gSaveBlock1Ptr->pos.x, nurseX);
    EXPECT_EQ(gSaveBlock1Ptr->pos.y, nurseY);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
    CloseField();
}

TEST("Horizon M3: Sandgem Mart clerk across counter opens and closes the shop")
{
    StartM3();
#ifdef HORIZON_M5_WORLD
    LoadField(MAP_SINNOH_SANDGEM_TOWN_MART, 3, 3, DIR_WEST);
    EXPECT_EQ(MapGridGetMetatileBehaviorAt(2 + 7, 3 + 7), MB_COUNTER);
#else
    LoadField(MAP_SINNOH_SANDGEM_TOWN_MART, 3, 7, DIR_NORTH);
    EXPECT_EQ(MapGridGetMetatileBehaviorAt(3 + 7, 6 + 7), MB_COUNTER);
#endif
    Frame(A_BUTTON);
    EXPECT(!Ready());
    for (u32 frame = 0; frame < 300 && ScriptContext_IsEnabled(); frame++)
        Frame(frame % 8 == 0 ? A_BUTTON : 0);
    EXPECT(!Ready());
    EXPECT(!ScriptContext_IsEnabled()); // The shop has paused the clerk's script.
    Frame(B_BUTTON);
    Frame(0);
#ifdef HORIZON_M5_WORLD
    // The shared Mart returns directly to the field when the menu closes.
    EXPECT(IsFieldMessageBoxHidden());
#else
    EXPECT(!IsFieldMessageBoxHidden());
    EXPECT_EQ(StringCompare(gStringVar4, COMPOUND_STRING("Please come again!")), 0);
#endif
    for (u32 frame = 0; frame < 300 && (ScriptContext_IsEnabled() || !Ready()); frame++)
        Frame(frame % 8 == 0 ? A_BUTTON : 0);
    EXPECT(Ready());
    EXPECT(!ScriptContext_IsEnabled());
    EXPECT(IsFieldMessageBoxHidden());
    CloseField();
}

TEST("Horizon M3: all three Sandgem Center 2F receptionists respond across their counters")
{
#ifdef HORIZON_M5_WORLD
    static const u8 booths[] = {2, 6, 10};
    static const u8 *const desks[] = {
        HorizonM104_SandgemTown_PokemonCenter_2F_Desk1_Text,
        HorizonM104_SandgemTown_PokemonCenter_2F_Desk2_Text,
        HorizonM104_SandgemTown_PokemonCenter_2F_Desk3_Text,
    };
    const u8 publicY = 4;
    EXPECT_EQ(ARRAY_COUNT(booths), ARRAY_COUNT(desks));
#else
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    static const u8 booths[] = {1, 7, 11};
    const u8 publicY = 4;
#else
    static const u8 booths[] = {4, 8, 12};
    const u8 publicY = 8;
#endif
#endif
    StartM3();
    for (u32 i = 0; i < ARRAY_COUNT(booths); i++)
    {
        u8 x = booths[i];
        LoadField(MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F, x, publicY, DIR_NORTH);
        EXPECT_EQ(MapGridGetMetatileBehaviorAt(x + 7, publicY - 1 + 7), MB_COUNTER);
        Frame(A_BUTTON);
        EXPECT(!Ready());
#ifdef HORIZON_M5_WORLD
        EXPECT(FinishScene(desks[i]));
#elif defined(HORIZON_M4_SINNOH_FOUNDATION)
        EXPECT(FinishScene(COMPOUND_STRING("The link facilities are closed.")));
#else
        EXPECT(FinishScene(COMPOUND_STRING("Welcome to the Cable Club.")));
#endif
        EXPECT(IsFieldMessageBoxHidden());
    }
    CloseField();
}
#endif
