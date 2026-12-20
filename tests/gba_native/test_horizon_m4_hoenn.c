#include "global.h"

#ifdef HORIZON_M4_HOENN
#include "test/test.h"
#include "battle.h"
#include "constants/heal_locations.h"
#include "constants/items.h"
#include "constants/maps.h"
#include "constants/opponents.h"
#include "constants/region_map_sections.h"
#include "data.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_message_box.h"
#include "field_player_avatar.h"
#include "heal_location.h"
#include "horizon_gba_field_actions.h"
#include "horizon_gba_m3.h"
#include "horizon_gba_m4.h"
#include "horizon_gba_rules.h"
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
#include "roamer.h"
#include "script.h"
#include "sound.h"
#include "string_util.h"
#include "task.h"

extern const u8 RustboroCity_Gym_EventScript_RoxanneDefeated[];
extern const u8 DewfordTown_Gym_EventScript_BrawlyDefeated[];
extern const u8 MauvilleCity_Gym_EventScript_WattsonDefeated[];
extern const u8 LavaridgeTown_Gym_1F_EventScript_FlanneryDefeated[];
extern const u8 PetalburgCity_Gym_EventScript_NormanBattle[];
extern const u8 HorizonM4_NormanDefeated[];
extern const u8 FortreeCity_Gym_EventScript_WinonaDefeated[];
extern const u8 MossdeepCity_Gym_EventScript_TateAndLizaDefeated[];
extern const u8 SootopolisCity_Gym_1F_EventScript_JuanDefeated[];
extern const u8 RustboroCity_CuttersHouse_EventScript_Cutter[];
extern const u8 HorizonM4_Text_NormanNeedsHoennBadges[];
extern const u8 HorizonM4_Text_LeagueFrontier[];
extern const u8 Route104_MrBrineysHouse_EventScript_Briney[];
extern const u8 DewfordTown_EventScript_Briney[];
extern const u8 SlateportCity_PokemonFanClub_EventScript_SwaggerTutor[];
extern const u8 SlateportCity_Harbor_EventScript_FerryAttendant[];

// A RegionMap contains graphics buffers too large for the native test stack.
static EWRAM_DATA struct RegionMap sFlyDestination = {0};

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

TEST("Horizon M4 Hoenn: native maps and advanced Hoenn paths are open without opening the other regions")
{
    Start();
    // Native map counts in pinned map_groups.json order.
    static const u8 counts[] = {
        57, 5, 5, 6, 7, 8, 9, 7, 7, 14, 8, 17, 10, 23, 13, 15, 15,
        2, 2, 2, 3, 1, 1, 1, 108, 61, 89, 2, 1, 13, 1, 1, 3, 1
    };
    for (u8 group = 0; group < ARRAY_COUNT(counts); group++)
    {
        for (u8 map = 0; map < counts[group]; map++)
        {
            EXPECT_EQ(HorizonWorld_GetRegionForMap(group, map), HORIZON_REGION_HOENN);
            u8 resolvedGroup, resolvedMap, region;
            EXPECT(HorizonWorld_ResolveStableId(HorizonWorld_GetStableIdForMap(group, map),
                                                &resolvedGroup, &resolvedMap, &region));
            EXPECT_EQ(resolvedGroup, group);
            EXPECT_EQ(resolvedMap, map);
            EXPECT_EQ(region, HORIZON_REGION_HOENN);
            EXPECT(!HorizonM3_BlocksTransition(MAP_ROUTE104, HorizonWorld_PackMapId(group, map)));
        }
    }
    EXPECT(HorizonM3_BlocksTransition(MAP_JOHTO_NEW_BARK_TOWN, MAP_SLATEPORT_CITY));
#ifdef HORIZON_M4_KANTO_MAPS
#ifdef HORIZON_M5_WORLD
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    EXPECT(HorizonM3_BlocksTransition(MAP_PALLET_TOWN, MAP_ROUTE1));
    EXPECT(!HorizonM3_BlocksTransition(MAP_ROUTE1, MAP_PALLET_TOWN));
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_STARTER, TRUE);
#endif
    EXPECT(!HorizonM3_BlocksTransition(MAP_PALLET_TOWN, MAP_ROUTE1));
#else
    EXPECT(HorizonM3_BlocksTransition(MAP_PALLET_TOWN, MAP_ROUTE1));
#endif
    EXPECT(HorizonM3_BlocksTransition(MAP_SINNOH_ROUTE219, MAP_SLATEPORT_CITY));
}

#define GYM_CASE(name, gymMap, trainerId, rewardScript, item, spawnX, spawnY) \
    PARAMETRIZE_LABEL("%s", name) \
    { \
        map = gymMap; trainer = trainerId; reward = rewardScript; tm = item; x = spawnX; y = spawnY; \
    }

TEST("Horizon M4 Hoenn: each production Gym reward grants its badge and TM with prospective scaling")
{
    u16 map, trainer;
    const u8 *reward;
    enum Item tm;
    s8 x, y;

    GYM_CASE("Roxanne", MAP_RUSTBORO_CITY_GYM, TRAINER_ROXANNE_1,
             RustboroCity_Gym_EventScript_RoxanneDefeated, ITEM_TM_ROCK_TOMB, 5, 3)
    GYM_CASE("Brawly", MAP_DEWFORD_TOWN_GYM, TRAINER_BRAWLY_1,
             DewfordTown_Gym_EventScript_BrawlyDefeated, ITEM_TM_BULK_UP, 8, 13)
    GYM_CASE("Wattson", MAP_MAUVILLE_CITY_GYM, TRAINER_WATTSON_1,
             MauvilleCity_Gym_EventScript_WattsonDefeated, ITEM_TM_SHOCK_WAVE, 4, 3)
    GYM_CASE("Flannery", MAP_LAVARIDGE_TOWN_GYM_1F, TRAINER_FLANNERY_1,
             LavaridgeTown_Gym_1F_EventScript_FlanneryDefeated, ITEM_TM_OVERHEAT, 2, 6)
    GYM_CASE("Norman", MAP_PETALBURG_CITY_GYM, TRAINER_NORMAN_1,
             HorizonM4_NormanDefeated, ITEM_TM_FACADE, 4, 3)
    GYM_CASE("Winona", MAP_FORTREE_CITY_GYM, TRAINER_WINONA_1,
             FortreeCity_Gym_EventScript_WinonaDefeated, ITEM_TM_AERIAL_ACE, 8, 3)
    GYM_CASE("Tate and Liza", MAP_MOSSDEEP_CITY_GYM, TRAINER_TATE_AND_LIZA_1,
             MossdeepCity_Gym_EventScript_TateAndLizaDefeated, ITEM_TM_CALM_MIND, 7, 4)
    GYM_CASE("Juan", MAP_SOOTOPOLIS_CITY_GYM_1F, TRAINER_JUAN_1,
             SootopolisCity_Gym_1F_EventScript_JuanDefeated, ITEM_TM_WATER_PULSE, 7, 3)

    Start();
    u8 badge = trainer - TRAINER_ROXANNE_1;
    for (u8 i = 0; i < badge; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_HOENN, i);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 0);
    VarSet(VAR_PETALBURG_GYM_STATE, 2 + min(4, badge));
    Load(map, x, y, DIR_NORTH);
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainer, 2, 3), HorizonRules_Target(badge + 2, 0) + 3);
    ScriptContext_SetupScript(reward);
    Finish(NULL);
    EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_HOENN), (1u << (badge + 1)) - 1);
    EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_JOHTO), 1);
    EXPECT_EQ(CountTotalItemQuantityInBag(tm), 1);

    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        for (u8 i = 0; i < 8; i++)
            if (region != HORIZON_REGION_HOENN || i != badge)
                HorizonSave_GrantBadge(region, i);
    HorizonSave_ClearBadge(HORIZON_REGION_HOENN, badge);
    EXPECT_EQ(HorizonSave_GetTotalBadges(), 31);
    EXPECT_EQ(HorizonSave_GetQualificationCount(), 0);
#ifdef HORIZON_M5_WORLD
    // At 31 badges with no seals the Normal first-clear ace is 64 + 1 preview + 3.
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainer, 2, 3), 68);
#else
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainer, 2, 3), 60);
#endif
    Close();
}

TEST("Horizon M4 Hoenn: Norman and the League use only Hoenn badges")
{
    Start();
    for (u8 i = 0; i < 8; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
    VarSet(VAR_PETALBURG_GYM_STATE, 6);
    Load(MAP_PETALBURG_CITY_GYM, 4, 108, DIR_NORTH);
    EXPECT_EQ(VarGet(VAR_PETALBURG_GYM_STATE), 2);
    ScriptContext_SetupScript(PetalburgCity_Gym_EventScript_NormanBattle);
    EXPECT(Finish(HorizonM4_Text_NormanNeedsHoennBadges));
    for (u8 i = 0; i < 4; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_HOENN, i);
    Load(MAP_PETALBURG_CITY_GYM, 4, 3, DIR_NORTH);
    EXPECT_EQ(VarGet(VAR_PETALBURG_GYM_STATE), 6);

    Load(MAP_EVER_GRANDE_CITY, 18, 42, DIR_NORTH);
    Frame(DPAD_UP);
    EXPECT(Finish(HorizonM4_Text_LeagueFrontier));
    EXPECT_EQ(CurrentMap(), MAP_EVER_GRANDE_CITY);
    for (u8 i = 4; i < 8; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_HOENN, i);
    EXPECT(HorizonM4_HasLeagueBadges());
    for (u32 frame = 0; frame < 200 && CurrentMap() == MAP_EVER_GRANDE_CITY; frame++)
        Frame(DPAD_UP);
    EXPECT_EQ(CurrentMap(), MAP_VICTORY_ROAD_1F);
    Finish(NULL);
    Close();
}

TEST("Horizon M4 Hoenn: global Cut pickup becomes a single gift and completes the local flag")
{
    Start();
    HorizonSave_GrantFieldAction(HORIZON_ACTION_CUT);
    Load(MAP_RUSTBORO_CITY_CUTTERS_HOUSE, 7, 6, DIR_NORTH);
    ScriptContext_SetupScript(RustboroCity_CuttersHouse_EventScript_Cutter);
    Finish(NULL);
    EXPECT(FlagGet(FLAG_RECEIVED_HM_CUT));
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_RARE_CANDY), 1);
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_HM_CUT), 0);
    ScriptContext_SetupScript(RustboroCity_CuttersHouse_EventScript_Cutter);
    Finish(NULL);
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_RARE_CANDY), 1);
    Close();
}

TEST("Horizon M4 Hoenn: an M3 Stone Badge starts the Devon chase, and recovery survives reentry")
{
    Start();
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0);
    FlagSet(FLAG_DEFEATED_RUSTBORO_GYM);
    EXPECT_EQ(VarGet(VAR_RUSTBORO_CITY_STATE), 0);
    Load(MAP_RUSTBORO_CITY, 22, 20, DIR_EAST);
    EXPECT_EQ(VarGet(VAR_RUSTBORO_CITY_STATE), 1);
    Frame(DPAD_RIGHT);
    for (u8 frame = 0; frame < 32; frame++)
        Frame(0);
    Finish(NULL);
    EXPECT(FlagGet(FLAG_DEVON_GOODS_STOLEN));
    EXPECT_EQ(VarGet(VAR_RUSTURF_TUNNEL_STATE), 2);

    // Rusturf Tunnel sets these values after the rescue battle.
    FlagClear(FLAG_DEVON_GOODS_STOLEN);
    FlagSet(FLAG_RECOVERED_DEVON_GOODS);
    VarSet(VAR_RUSTBORO_CITY_STATE, 4);
    Load(MAP_RUSTBORO_CITY, 30, 8, DIR_SOUTH);
    EXPECT_EQ(VarGet(VAR_RUSTBORO_CITY_STATE), 4);
    Frame(DPAD_DOWN);
    for (u8 frame = 0; frame < 32; frame++)
        Frame(0);
    FinishOnMap(NULL, MAP_RUSTBORO_CITY_DEVON_CORP_3F);
    EXPECT_EQ(CurrentMap(), MAP_RUSTBORO_CITY_DEVON_CORP_3F);
    EXPECT(FlagGet(FLAG_RETURNED_DEVON_GOODS));
    Close();
}

TEST("Horizon M4 Hoenn: eight slot-free actions require their Hoenn badge")
{
    Start();
    static const u8 badges[] = {0, 5, 4, 3, 1, 2, 7, 6};
    for (u8 i = 0; i < 8; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);

    for (u8 action = HORIZON_ACTION_CUT; action <= HORIZON_ACTION_DIVE; action++)
    {
        HorizonSave_GrantFieldAction(action);
        EXPECT(!HorizonField_CanUseActionInMap(action, MAP_GROUP(MAP_ROUTE104), MAP_NUM(MAP_ROUTE104)));
        HorizonSave_GrantBadge(HORIZON_REGION_HOENN, badges[action]);
        EXPECT(HorizonField_CanUseActionInMap(action, MAP_GROUP(MAP_ROUTE104), MAP_NUM(MAP_ROUTE104)));
    }
}

TEST("Horizon M4 Hoenn: Fly accepts visited Hoenn towns and rejects a crossing from Kanto")
{
    Start();
    CreateRandomMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_MUDKIP, 5);
    CalculatePlayerPartyCount();
    HorizonSave_GrantFieldAction(HORIZON_ACTION_FLY);
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 5);
    HorizonSave_GrantBadge(HORIZON_REGION_KANTO, 2);
    Load(MAP_ROUTE104, 13, 46, DIR_NORTH);
    EXPECT(!BoxMonKnowsMove(&gParties[B_TRAINER_PLAYER][0].box, MOVE_FLY));
    sFlyDestination.mapSecId = MAPSEC_FORTREE_CITY;
    EXPECT(!CanFlyToRegionMapDestination(&sFlyDestination));
    FlagSet(FLAG_VISITED_FORTREE_CITY);
    EXPECT(CanFlyToRegionMapDestination(&sFlyDestination));
    SetFlyDestination(&sFlyDestination);
    EXPECT_EQ(GetDestinationWarpMapHeader()->regionMapSectionId, MAPSEC_FORTREE_CITY);
    sFlyDestination.mapSecId = MAPSEC_LILYCOVE_CITY;
    EXPECT(!CanFlyToRegionMapDestination(&sFlyDestination));
    FlagSet(FLAG_VISITED_LILYCOVE_CITY);
    EXPECT(CanFlyToRegionMapDestination(&sFlyDestination));
    SetFlyDestination(&sFlyDestination);
    EXPECT_EQ(GetDestinationWarpMapHeader()->regionMapSectionId, MAPSEC_LILYCOVE_CITY);
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_AUTHORIZED, TRUE));
    EXPECT(HorizonEntry_Arrive(MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_PROLOGUE, TRUE));
    Load(MAP_PALLET_TOWN, 10, 19, DIR_EAST);
    EXPECT(HorizonField_CanUseActionHere(HORIZON_ACTION_FLY));
    EXPECT(!CanFlyToRegionMapDestination(&sFlyDestination));
    Close();
}

TEST("Horizon M4 Hoenn: Elite Four and Wallace use their native battle classes")
{
    Start();
    for (u8 i = 0; i < 8; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_HOENN, i);
    u8 target = HorizonRules_Target(8, 0);
    for (u16 trainer = TRAINER_SIDNEY; trainer <= TRAINER_DRAKE; trainer++)
    {
        EXPECT_EQ(GetTrainerClassFromId(trainer), TRAINER_CLASS_ELITE_FOUR);
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainer, 4, 5), target + 7);
    }
    EXPECT_EQ(GetTrainerClassFromId(TRAINER_WALLACE), TRAINER_CLASS_CHAMPION);
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(TRAINER_WALLACE, 5, 6), target + 11);
}

TEST("Horizon M4 Hoenn: Briney still sails from Route 104 via Dewford to Slateport")
{
    Start();
    FlagSet(FLAG_RECEIVED_POKENAV);
    FlagSet(FLAG_SYS_POKENAV_GET);
    FlagSet(FLAG_RETURNED_DEVON_GOODS);
    FlagClear(FLAG_HIDE_ROUTE_104_MR_BRINEY_BOAT);
    FlagClear(FLAG_HIDE_BRINEYS_HOUSE_MR_BRINEY);
    FlagClear(FLAG_HIDE_BRINEYS_HOUSE_PEEKO);
    EXPECT(!FlagGet(FLAG_ENABLE_NORMAN_MATCH_CALL));
    Load(MAP_ROUTE104_MR_BRINEYS_HOUSE, 5, 4, DIR_NORTH);
    ScriptContext_SetupScript(Route104_MrBrineysHouse_EventScript_Briney);
    FinishOnMap(NULL, MAP_DEWFORD_TOWN);
    EXPECT_EQ(CurrentMap(), MAP_DEWFORD_TOWN);
    EXPECT(FlagGet(FLAG_ENABLE_NORMAN_MATCH_CALL));
    EXPECT(!FlagGet(FLAG_HIDE_MR_BRINEY_DEWFORD_TOWN));

    // This is the story checkpoint immediately after handing Steven his letter.
    FlagSet(FLAG_DELIVERED_STEVEN_LETTER);
    gSpecialVar_Result = 0;
    ScriptContext_SetupScript(DewfordTown_EventScript_Briney);
    for (u32 frame = 0; frame < 900 && gSpecialVar_Result != 0xFF; frame++)
        Frame(frame % 10 == 0 ? A_BUTTON : 0);
    EXPECT_EQ(gSpecialVar_Result, 0xFF);
    for (u8 frame = 0; frame < 24; frame++)
        Frame(0);
    Frame(DPAD_UP); // Slateport is one row above the default Cancel.
    Frame(0);
    Frame(A_BUTTON);
    FinishOnMap(NULL, MAP_ROUTE109);
    EXPECT_EQ(CurrentMap(), MAP_ROUTE109);
    Close();
}

static void PressStorageKey(u16 key)
{
    Frame(key);
    for (u8 frame = 0; frame < 48; frame++)
        Frame(0);
}

TEST("Horizon M4 Hoenn: the same tutor teaches twice and charges only for successful lessons")
{
    Start();
    SetMoney(&gSaveBlock1Ptr->money, 9000);
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    CreateRandomMon(&party[0], SPECIES_MUDKIP, 5);
    CreateRandomMon(&party[1], SPECIES_MUDKIP, 5);
    CalculatePlayerPartyCount();
    Load(MAP_SLATEPORT_CITY_POKEMON_FAN_CLUB, 10, 8, DIR_EAST);
    for (u8 lesson = 0; lesson < 3; lesson++)
    {
        ScriptContext_SetupScript(SlateportCity_PokemonFanClub_EventScript_SwaggerTutor);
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
    ScriptContext_SetupScript(SlateportCity_PokemonFanClub_EventScript_SwaggerTutor);
    Finish(NULL);
    EXPECT_EQ(GetMoney(&gSaveBlock1Ptr->money), 1000);
    Close();
}

TEST("Horizon M4 Hoenn: D023 harbor discovery and regional healing survive crossings")
{
    Start();
    for (u8 i = 0; i < 4; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
    EXPECT(HorizonM3_GrantPass(HORIZON_REGION_JOHTO));
    Load(MAP_JOHTO_OLIVINE_HARBOR, 27, 23, DIR_NORTH);
    EXPECT(HorizonEntry_Arrive(MAP_INSIDE_OF_TRUCK));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_PROLOGUE, TRUE));
    EXPECT(!HorizonEntry_DiscoverPier(MAP_ROUTE104));
    EXPECT_EQ(HorizonEntry_Check(MAP_JOHTO_OLIVINE_HARBOR, MAP_SLATEPORT_CITY_HARBOR), HORIZON_ENTRY_UNREACHED);

    static const u16 centers[] = {MAP_SLATEPORT_CITY_POKEMON_CENTER_1F, MAP_EVER_GRANDE_CITY_POKEMON_CENTER_1F};
    static const u16 heals[] = {HEAL_LOCATION_SLATEPORT_CITY, HEAL_LOCATION_EVER_GRANDE_CITY};
    for (u8 i = 0; i < ARRAY_COUNT(centers); i++)
    {
        Load(centers[i], 8, 6, DIR_NORTH);
        EXPECT_EQ(HorizonSave_GetHealLocation(HORIZON_REGION_HOENN), heals[i]);
        Load(MAP_SLATEPORT_CITY_HARBOR, 11, 13, DIR_NORTH);
        EXPECT_EQ(HorizonEntry_Check(MAP_JOHTO_OLIVINE_HARBOR, MAP_SLATEPORT_CITY_HARBOR), HORIZON_ENTRY_OK);
        gSpecialVar_0x8004 = 0;
        gSpecialVar_0x8005 = 0;
        HorizonM3_Cross();
        Finish(NULL);
        EXPECT_EQ(CurrentMap(), MAP_JOHTO_OLIVINE_HARBOR);
        gSpecialVar_0x8005 = 1;
        HorizonM3_Cross();
        Finish(NULL);
        EXPECT_EQ(CurrentMap(), MAP_SLATEPORT_CITY_HARBOR);
        EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), heals[i]);
    }
    Close();
}

TEST("Horizon M4 Hoenn: the Harbor roamer choice is independent of the ticket and cannot repeat")
{
    Start();
    Load(MAP_SLATEPORT_CITY_HARBOR, 8, 6, DIR_NORTH);
    EXPECT(!HorizonM4_StartHoennRoamer());
    FlagSet(FLAG_SYS_GAME_CLEAR);
    FlagSet(FLAG_RECEIVED_SS_TICKET);
    ScriptContext_SetupScript(SlateportCity_Harbor_EventScript_FerryAttendant);
    Finish(NULL);
    EXPECT(FlagGet(FLAG_LATIOS_OR_LATIAS_ROAMING));
    EXPECT_EQ(VarGet(VAR_ROAMER_POKEMON), 0);
    EXPECT(gSaveBlock1Ptr->roamer[0].active);
    EXPECT_EQ(gSaveBlock1Ptr->roamer[0].species, SPECIES_LATIAS);

    // A caught roamer leaves an empty slot. The choice is still final.
    gSaveBlock1Ptr->roamer[0].active = FALSE;
    ScriptContext_SetupScript(SlateportCity_Harbor_EventScript_FerryAttendant);
    Finish(NULL);
    EXPECT(!gSaveBlock1Ptr->roamer[0].active);
    Close();
}

#ifdef HORIZON_M5_WORLD
static void SetLateRoamerProgress(void)
{
    for (u8 region = 0; region < 4; region++)
        for (u8 badge = 0; badge < 8; badge++)
            HorizonSave_GrantBadge(region, badge);
    for (u8 qualification = 0; qualification < HORIZON_QUALIFICATION_COUNT; qualification++)
        HorizonSave_GrantQualification(qualification);
}

TEST("Horizon M9.5 Hoenn: both native roamer initializers use Model B")
{
    Start();
    FlagSet(FLAG_SYS_GAME_CLEAR);
    gSpecialVar_0x8004 = 0;
    EXPECT(HorizonM4_StartHoennRoamer());
    EXPECT_EQ(gSaveBlock1Ptr->roamer[0].species, SPECIES_LATIAS);
    EXPECT_EQ(gSaveBlock1Ptr->roamer[0].level, 40);

    DeactivateAllRoamers();
    SetLateRoamerProgress();
    gSpecialVar_0x8004 = 1;
    InitRoamer();
    EXPECT_EQ(gSaveBlock1Ptr->roamer[0].species, SPECIES_LATIOS);
    EXPECT_EQ(gSaveBlock1Ptr->roamer[0].level, 81);

    DeactivateAllRoamers();
    FlagClear(FLAG_LATIOS_OR_LATIAS_ROAMING);
    gSpecialVar_0x8004 = 1;
    EXPECT(HorizonM4_StartHoennRoamer());
    EXPECT_EQ(gSaveBlock1Ptr->roamer[0].level, 81);
    Close();
}

TEST("Horizon M9.5 Hoenn: legacy roaming HP scales and KO restores the relocated roamer")
{
    Start();
    EXPECT(TryAddRoamer(SPECIES_LATIOS, 40));
    struct Roamer *roamer = &gSaveBlock1Ptr->roamer[0];
    struct Roamer legacy = *roamer;
    struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][0];
    SetLateRoamerProgress();
    CreateRoamerMonInstance(0);
    u16 maxHP = GetMonData(mon, MON_DATA_MAX_HP);
    EXPECT_EQ(roamer->level, 81);
    EXPECT_EQ(roamer->hp, maxHP);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), maxHP);

    *roamer = legacy;
    roamer->hp /= 2;
    roamer->statusA = STATUS1_PARALYSIS;
    roamer->statusB = STATUS1_FROSTBITE >> 8;
    u16 expectedHP = (u32)roamer->hp * maxHP / legacy.hp;
    CreateRoamerMonInstance(0);
    EXPECT_EQ(roamer->hp, expectedHP);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), expectedHP);
    EXPECT_EQ(GetMonData(mon, MON_DATA_STATUS), STATUS1_PARALYSIS | STATUS1_FROSTBITE);

    *roamer = legacy;
    roamer->hp = 0;
    CreateRoamerMonInstance(0);
    EXPECT_EQ(roamer->hp, 1);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), 1);

    u8 beforeGroup, beforeMap, afterGroup, afterMap;
    GetRoamerLocation(0, &beforeGroup, &beforeMap);
    gEncounteredRoamerIndex = 0;
    u16 fainted = 0;
    u32 status = STATUS1_PARALYSIS | STATUS1_FROSTBITE;
    SetMonData(mon, MON_DATA_HP, &fainted);
    SetMonData(mon, MON_DATA_STATUS, &status);
    UpdateRoamerHPStatus(mon);
    EXPECT_EQ(roamer->hp, 0);
    HorizonM5_RestoreKnockedOutRoamer(0, mon);
    GetRoamerLocation(0, &afterGroup, &afterMap);
    EXPECT(afterGroup != beforeGroup || afterMap != beforeMap);
    EXPECT(roamer->active);
    EXPECT_EQ(roamer->hp, maxHP);
    EXPECT_EQ(roamer->statusA, 0);
    EXPECT_EQ(roamer->statusB, 0);
    Close();
}
#endif

#endif
