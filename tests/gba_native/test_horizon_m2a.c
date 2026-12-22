#include "global.h"
#include "agb_flash.h"
#include "battle.h"
#include "battle_setup.h"
#include "gba/flash_internal.h"
#include "constants/flags.h"
#include "constants/maps.h"
#include "constants/opponents.h"
#include "constants/vars.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_control_avatar.h"
#include "field_message_box.h"
#include "field_player_avatar.h"
#include "fieldmap.h"
#include "constants/heal_locations.h"
#include "horizon_gba_entry.h"
#include "horizon_gba_m2a.h"
#include "item.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "palette.h"
#include "play_time.h"
#include "pokemon_storage_system.h"
#include "save.h"
#include "script.h"
#include "script_pokemon_util.h"
#include "sound.h"
#include "string_util.h"
#include "task.h"
#include "test/battle.h"
#include "window.h"

extern const u8 PetalburgCity_Gym_EventScript_Norman[];
extern const u8 CableClub_EventScript_MysteryGiftMan[];
extern const u8 Route104_MrBrineysHouse_EventScript_Briney[];
extern const u8 RustboroCity_Gym_EventScript_Roxanne[];
extern const u8 Common_EventScript_UnionRoomAttendant[];
extern const u8 Common_EventScript_WirelessClubAttendant[];
extern const u8 Common_EventScript_DirectCornerAttendant[];

static const u8 *const sCompletion = COMPOUND_STRING("HORIZON HOENN ALPHA complete!");
#ifndef HORIZON_M4_HOENN
static const u8 *const sFrontier = COMPOUND_STRING("That area is closed in the");
static const u8 *const sLinkClosed = COMPOUND_STRING("Link services are closed in the");
static const u8 *const sDewfordClosed = COMPOUND_STRING("MR. BRINEY: I can't sail to DEWFORD");
#endif
#ifdef HORIZON_M5_WORLD
static const u8 *const sFourBadges = COMPOUND_STRING("NORMAN: Your team has experience. My\nGym still requires four Hoenn Badges.");
#else
static const u8 *const sFourBadges = COMPOUND_STRING("NORMAN: Hm? Aren't you going to the");
#endif
#ifndef HORIZON_M4_HOENN
static const u8 *const sDockLocked = COMPOUND_STRING("TRANSFER ATTENDANT: You'll need four");
#endif

static u16 CurrentMap(void)
{
    return (gSaveBlock1Ptr->location.mapGroup << 8) | (u8)gSaveBlock1Ptr->location.mapNum;
}

static void RunFieldFrame(u16 keys)
{
    VBlankIntrWait();
    gMain.newKeys = gMain.newKeysRaw = keys;
    gMain.newAndRepeatedKeys = keys;
    gMain.heldKeys = gMain.heldKeysRaw = keys;
    if (gMain.callback1)
        gMain.callback1();
    gMain.callback2();
    PlayTimeCounter_Update();
    MapMusicMain();
}

static bool8 FieldReady(void)
{
    return gMain.callback2 == CB2_Overworld && !ArePlayerFieldControlsLocked() && !gPaletteFade.active;
}

static void LoadField(u16 map, s8 x, s8 y, enum Direction direction)
{
    if (gMain.callback2 == CB2_Overworld)
        CleanupOverworldWindowsAndTilemaps();
    SetWarpDestination(MAP_GROUP(map), MAP_NUM(map), WARP_ID_NONE, x, y);
    WarpIntoMap();
    ResetInitialPlayerAvatarState();
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_LoadMap);
    for (u32 frame = 0; frame < 300 && !FieldReady(); frame++)
        RunFieldFrame(0);
    EXPECT(FieldReady());
    ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], direction);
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

static bool8 RunDialogue(const u8 *expected)
{
    bool8 seen = FALSE;
    for (u32 frame = 0; frame < 5400 && !FieldReady(); frame++)
    {
        if (expected != NULL && !IsFieldMessageBoxHidden()
            && StringCompareN(gStringVar4, expected, StringLength(expected)) == 0)
            seen = TRUE;
        RunFieldFrame(frame % 4 == 0 ? A_BUTTON : 0);
    }
    EXPECT(FieldReady());
    return seen;
}

static void StartHoennRescue(u16 selection)
{
    Sav2_ClearSetDefault();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    NewGameInitData();
#ifdef HORIZON_JOHTO_MAPS
    // Exercise the Hoenn scripts in the Johto build using a Hoenn save.
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    EXPECT(HorizonEntry_InitFresh());
    EXPECT(HorizonEntry_Arrive(HORIZON_MAP_HOENN_TRUCK));
#else
    EXPECT_EQ(HorizonSave_GetStartRegion(), HORIZON_REGION_HOENN);
    EXPECT_EQ(CurrentMap(), MAP_INSIDE_OF_TRUCK);
#endif
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_ARRIVED));
    EXPECT(HorizonEntry_FinishHoennTruck());
    EXPECT(HorizonEntry_GiveHoennRescueStarter(selection));
    EXPECT(!HorizonEntry_GiveHoennRescueStarter(selection));
    EXPECT_EQ(CountPartyMons(), 1);
    EXPECT(HorizonEntry_CompleteHoennRescue());
    EXPECT(HorizonEntry_CompleteHoennPrologue());
}

TEST("Horizon M2a: each starter defeats production Roxanne and earns the reward once")
{
    u16 selection;
    enum Species species;
    enum Move attack;
    u8 level;
    PARAMETRIZE_LABEL("%s", "Treecko")
    {
        selection = 0;
        species = SPECIES_TREECKO;
        attack = MOVE_MEGA_DRAIN;
        level = 26;
    }
    PARAMETRIZE_LABEL("%s", "Torchic")
    {
        selection = 1;
        species = SPECIES_TORCHIC;
        attack = MOVE_FLAMETHROWER;
        level = 43;
    }
    PARAMETRIZE_LABEL("%s", "Mudkip")
    {
        selection = 2;
        species = SPECIES_MUDKIP;
        attack = MOVE_WATER_GUN;
        level = 22;
    }

    StartHoennRescue(selection);
    gTestRunnerState.timeoutSeconds = 150; // Allow the live battle and its field scripts to finish.
    struct Pokemon *starter = &gParties[B_TRAINER_PLAYER][0];
    EXPECT_EQ(GetMonData(starter, MON_DATA_SPECIES), species);
    EXPECT_EQ(GetMonData(starter, MON_DATA_LEVEL), 5);

    // Skip training time. The starter uses an attack from its own level-up learnset.
    u32 experience = gExperienceTables[gSpeciesInfo[species].growthRate][level];
    SetMonData(starter, MON_DATA_EXP, &experience);
    CalculateMonStats(starter);
    SetMonMoveSlot(starter, attack, 0);
    HealPlayerParty();
    gSaveBlock2Ptr->optionsBattleSceneOff = TRUE;
    gSaveBlock2Ptr->optionsBattleStyle = OPTIONS_BATTLE_STYLE_SET;
    VarSet(VAR_PETALBURG_GYM_STATE, 2);
    LoadField(MAP_RUSTBORO_CITY_GYM, 5, 3, DIR_NORTH);
    InitTrainerBattleParameter();
    gBattleTypeFlags = 0;
    RunFieldFrame(A_BUTTON);
    EXPECT(ScriptContext_IsEnabled());
    for (u32 frame = 0; frame < 1000 && ScriptContext_IsEnabled(); frame++)
        RunFieldFrame(frame % 4 == 0 ? A_BUTTON : 0);
    EXPECT(!ScriptContext_IsEnabled());
    EXPECT_EQ(TRAINER_BATTLE_PARAM.opponentA, TRAINER_ROXANNE_1);
    EXPECT(gBattleTypeFlags & BATTLE_TYPE_TRAINER);
    struct Pokemon *opponents = gParties[B_TRAINER_OPPONENT_A];
    EXPECT_EQ(GetMonData(&opponents[0], MON_DATA_SPECIES), SPECIES_GEODUDE);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(GetMonData(&opponents[1], MON_DATA_SPECIES), SPECIES_NOSEPASS);
    EXPECT_EQ(GetMonData(&opponents[1], MON_DATA_LEVEL), 12);
    EXPECT_EQ(GetMonData(&opponents[1], MON_DATA_MOVE2), MOVE_HARDEN);
    EXPECT_EQ(GetMonData(&opponents[2], MON_DATA_SPECIES), SPECIES_NONE);
#else
    EXPECT_EQ(GetMonData(&opponents[1], MON_DATA_SPECIES), SPECIES_GEODUDE);
    EXPECT_EQ(GetMonData(&opponents[2], MON_DATA_SPECIES), SPECIES_NOSEPASS);
    EXPECT_EQ(GetMonData(&opponents[2], MON_DATA_LEVEL), 12);
    EXPECT_EQ(GetMonData(&opponents[2], MON_DATA_MOVE2), MOVE_HARDEN);
#endif

    EXPECT(!FlagGet(FLAG_BADGE01_GET));
#ifdef HORIZON_M4_HOENN
    EXPECT(!RunDialogue(sCompletion));
#else
    EXPECT(RunDialogue(sCompletion));
#endif
    EXPECT_EQ(gBattleOutcome, B_OUTCOME_WON);
    EXPECT(FlagGet(FLAG_BADGE01_GET));
    EXPECT(HorizonSave_HasBadge(HORIZON_REGION_HOENN, 0));
    EXPECT_EQ(HorizonSave_GetTotalBadges(), 1);
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_TM_ROCK_TOMB), 1);
    EXPECT(GetItemImportance(ITEM_TM_ROCK_TOMB));
#ifdef HORIZON_M4_HOENN
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED));
#else
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED));
#endif

    IntrFunc savedTimer3 = gIntrTable[2];
    IntrFunc unused;
    EXPECT(gFlashMemoryPresent);
    EXPECT_EQ(SetFlashTimerIntr(3, &gIntrTable[2]), 0);
    Save_ResetSaveCounters();
    gSaveFileStatus = SAVE_STATUS_EMPTY;
    StringCopy(gSaveBlock2Ptr->playerName, COMPOUND_STRING("A"));
    EXPECT_EQ(TrySavingData(SAVE_NORMAL), SAVE_STATUS_OK);
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    ClearBag();
    Save_ResetSaveCounters();
    EXPECT_EQ(LoadGameSave(SAVE_NORMAL), SAVE_STATUS_OK);
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    EXPECT(HorizonSave_HasBadge(HORIZON_REGION_HOENN, 0));
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_TM_ROCK_TOMB), 1);
#ifdef HORIZON_M4_HOENN
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED));
#else
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED));
#endif
    SetFlashTimerIntr(2, &unused);
    gIntrTable[2] = savedTimer3;
    gSaveFileStatus = SAVE_STATUS_EMPTY;

    LoadField(MAP_RUSTBORO_CITY, 27, 20, DIR_NORTH);
    LoadField(MAP_RUSTBORO_CITY_GYM, 5, 3, DIR_NORTH);
    ScriptContext_SetupScript(RustboroCity_Gym_EventScript_Roxanne);
    EXPECT(!RunDialogue(sCompletion));
    EXPECT_EQ(HorizonSave_GetTotalBadges(), 1);
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_TM_ROCK_TOMB), 1);
    EXPECT_EQ(VarGet(VAR_PETALBURG_GYM_STATE), 3);
#ifdef HORIZON_M4_HOENN
    EXPECT_EQ(VarGet(VAR_RUSTBORO_CITY_STATE), 1);
#else
    EXPECT_EQ(VarGet(VAR_RUSTBORO_CITY_STATE), 0);
#endif
    EXPECT(!FlagGet(FLAG_DEVON_GOODS_STOLEN));
    CloseField();
}

TEST("Horizon M2a: Route 104 uses the profile's dock policy")
{
    StartHoennRescue(0);
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN), HORIZON_MAP_HOENN_TRUCK);
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0);
    LoadField(MAP_ROUTE104, 13, 51, DIR_SOUTH);
    RunFieldFrame(A_BUTTON);
#ifdef HORIZON_M4_HOENN
    EXPECT(!ScriptContext_IsEnabled());
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN), HORIZON_MAP_HOENN_TRUCK);
    EXPECT_EQ(HorizonEntry_CheckHoennDock(), HORIZON_ENTRY_INVALID);
#else
    EXPECT(ScriptContext_IsEnabled());
    EXPECT(RunDialogue(sDockLocked));
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN), HORIZON_MAP_HOENN_ROUTE104);
    EXPECT_EQ(HorizonEntry_CheckHoennDock(), HORIZON_ENTRY_LOCKED);
#endif
    EXPECT_EQ(CurrentMap(), MAP_ROUTE104);
    CloseField();
}

TEST("Horizon M2a: Norman keeps the four badge challenge and Wally tutorial")
{
    StartHoennRescue(1);
    gTestRunnerState.timeoutSeconds = 150; // Wally walks from the Gym to Route 102 before catching Ralts.
    EXPECT_EQ(VarGet(VAR_PETALBURG_GYM_STATE), 0);
    LoadField(MAP_PETALBURG_CITY_GYM, 4, 108, DIR_NORTH);
    gBattleTypeFlags = 0;
    RunFieldFrame(A_BUTTON);
    EXPECT(ScriptContext_IsEnabled());
    for (u32 frame = 0; frame < 3600 && gBattleTypeFlags != BATTLE_TYPE_CATCH_TUTORIAL; frame++)
        RunFieldFrame(frame % 4 == 0 ? A_BUTTON : 0);
    EXPECT_EQ(CurrentMap(), MAP_ROUTE102);
    EXPECT_EQ(VarGet(VAR_PETALBURG_GYM_STATE), 1);
    EXPECT_EQ(gBattleTypeFlags, BATTLE_TYPE_CATCH_TUTORIAL);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_SPECIES), SPECIES_RALTS);
    RunDialogue(NULL);
    EXPECT_EQ(CurrentMap(), MAP_PETALBURG_CITY_GYM);
    // Field input can briefly return before the Gym's on-frame reunion script.
    for (u32 frame = 0; frame < 1600 && (VarGet(VAR_PETALBURG_GYM_STATE) != 2 || !FieldReady()); frame++)
        RunFieldFrame(frame % 4 == 0 ? A_BUTTON : 0);
    EXPECT_EQ(VarGet(VAR_PETALBURG_GYM_STATE), 2);
    EXPECT(FieldReady());
    ScriptContext_SetupScript(PetalburgCity_Gym_EventScript_Norman);
    EXPECT(RunDialogue(sFourBadges));
    EXPECT_EQ(VarGet(VAR_PETALBURG_GYM_STATE), 2);
    CloseField();
}

#ifndef HORIZON_M4_HOENN
TEST("Horizon M2a: unfinished exits refuse before movement, boarding or link tasks")
{
    StartHoennRescue(2);
    static const struct
    {
        u16 source, target, keys;
        s8 x, y;
        enum Direction direction;
    } exits[] =
    {
        {MAP_RUSTBORO_CITY, MAP_ROUTE115, DPAD_UP, 20, 0, DIR_NORTH},
        {MAP_RUSTBORO_CITY, MAP_ROUTE116, DPAD_RIGHT, 39, 10, DIR_EAST},
        {MAP_RUSTBORO_CITY_DEVON_CORP_1F, MAP_RUSTBORO_CITY_DEVON_CORP_2F, DPAD_UP, 14, 2, DIR_NORTH},
        {MAP_ROUTE103, MAP_ROUTE110, DPAD_RIGHT, 79, 9, DIR_EAST},
        {MAP_ROUTE104, MAP_ROUTE105, DPAD_DOWN, 12, 79, DIR_SOUTH},
    };

    // Place the player at each edge, including the water edges normally unreachable without Surf.
    FlagSet(FLAG_RETURNED_DEVON_GOODS);
    for (u32 i = 0; i < ARRAY_COUNT(exits); i++)
    {
        EXPECT(HorizonM2a_BlocksMap(exits[i].target));
        EXPECT(!HorizonM2a_BlocksMap(exits[i].source));
        LoadField(exits[i].source, exits[i].x, exits[i].y, exits[i].direction);
        RunFieldFrame(exits[i].keys);
        EXPECT(ScriptContext_IsEnabled());
        EXPECT(RunDialogue(sFrontier));
        EXPECT_EQ(CurrentMap(), exits[i].source);
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, exits[i].x);
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, exits[i].y);
    }

    LoadField(MAP_ROUTE104_MR_BRINEYS_HOUSE, 5, 6, DIR_NORTH);
    EXPECT(!FlagGet(FLAG_HIDE_BRINEYS_HOUSE_MR_BRINEY));
    ScriptContext_SetupScript(Route104_MrBrineysHouse_EventScript_Briney);
    EXPECT(RunDialogue(sDewfordClosed));
    EXPECT_EQ(VarGet(VAR_BOARD_BRINEY_BOAT_STATE), 0);
    EXPECT_EQ(CurrentMap(), MAP_ROUTE104_MR_BRINEYS_HOUSE);

    static const u16 centers[] = {MAP_OLDALE_TOWN_POKEMON_CENTER_2F,
        MAP_PETALBURG_CITY_POKEMON_CENTER_2F, MAP_RUSTBORO_CITY_POKEMON_CENTER_2F};
    static const u8 *const receptions[] = {Common_EventScript_UnionRoomAttendant,
        Common_EventScript_WirelessClubAttendant, Common_EventScript_DirectCornerAttendant};
    FlagSet(FLAG_SYS_POKEDEX_GET);
    for (u32 i = 0; i < ARRAY_COUNT(centers); i++)
    {
        VarSet(VAR_CABLE_CLUB_TUTORIAL_STATE, 0);
        LoadField(centers[i], 2, 4, DIR_NORTH);
        u32 saveCounter = gSaveCounter;
        ScriptContext_SetupScript(CableClub_EventScript_MysteryGiftMan);
        EXPECT(RunDialogue(sLinkClosed));
        EXPECT_EQ(VarGet(VAR_CABLE_CLUB_TUTORIAL_STATE), 0);

        // Birch sets state 1 when awarding the Pokédex, which triggers the 2F OnFrame tutorial.
        VarSet(VAR_CABLE_CLUB_TUTORIAL_STATE, 1);
        EXPECT(TryRunOnFrameMapScript());
        RunFieldFrame(0);
        EXPECT_EQ(VarGet(VAR_CABLE_CLUB_TUTORIAL_STATE), 2);
        EXPECT_EQ(gSaveCounter, saveCounter);
        EXPECT(!ScriptContext_IsEnabled());
        EXPECT(FieldReady());
        EXPECT(IsFieldMessageBoxHidden());
        for (u32 j = 0; j < ARRAY_COUNT(receptions); j++)
        {
            ScriptContext_SetupScript(receptions[j]);
            EXPECT(RunDialogue(sLinkClosed));
            EXPECT_EQ(VarGet(VAR_CABLE_CLUB_STATE), 0);
            EXPECT_EQ(VarGet(VAR_FRONTIER_FACILITY), 0);
            EXPECT_EQ(CurrentMap(), centers[i]);
        }
    }

    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    EXPECT(!HorizonM2a_IsLinkReceptionClosed());
    EXPECT(!HorizonM2a_BlocksMap(MAP_ROUTE115));
    CloseField();
}

TEST("Horizon M2a: legacy saves can traverse closed maps to reach the frontier")
{
    StartHoennRescue(0);
    FlagSet(FLAG_RETURNED_DEVON_GOODS);
    EXPECT(HorizonM2a_BlocksMap(MAP_RUSTBORO_CITY_DEVON_CORP_3F));
    LoadField(MAP_RUSTBORO_CITY_DEVON_CORP_2F, 2, 2, DIR_NORTH);
    for (u32 frame = 0; frame < 200 && CurrentMap() == MAP_RUSTBORO_CITY_DEVON_CORP_2F; frame++)
        RunFieldFrame(DPAD_UP);
    EXPECT_EQ(CurrentMap(), MAP_RUSTBORO_CITY_DEVON_CORP_3F);
    RunDialogue(NULL);

    LoadField(MAP_RUSTBORO_CITY_DEVON_CORP_2F, 14, 2, DIR_NORTH);
    for (u32 frame = 0; frame < 200 && CurrentMap() == MAP_RUSTBORO_CITY_DEVON_CORP_2F; frame++)
        RunFieldFrame(DPAD_UP);
    EXPECT_EQ(CurrentMap(), MAP_RUSTBORO_CITY_DEVON_CORP_1F);
    RunDialogue(NULL);
    CloseField();
}

TEST("Horizon M2a: Rustboro homes are open and the legacy Devon chase trigger is quiet")
{
    StartHoennRescue(0);
    static const u16 homes[] = {
        MAP_RUSTBORO_CITY_HOUSE1, MAP_RUSTBORO_CITY_HOUSE2, MAP_RUSTBORO_CITY_HOUSE3,
        MAP_RUSTBORO_CITY_FLAT1_1F, MAP_RUSTBORO_CITY_FLAT1_2F,
        MAP_RUSTBORO_CITY_FLAT2_1F, MAP_RUSTBORO_CITY_FLAT2_2F, MAP_RUSTBORO_CITY_FLAT2_3F,
    };
    for (u32 home = 0; home < ARRAY_COUNT(homes); home++)
        EXPECT(!HorizonM2a_BlocksMap(homes[home]));

    VarSet(VAR_RUSTBORO_CITY_STATE, 1);
    LoadField(MAP_RUSTBORO_CITY, 22, 21, DIR_EAST);
    for (u32 frame = 0; frame < 100 && gSaveBlock1Ptr->pos.x < 24; frame++)
        RunFieldFrame(DPAD_RIGHT);
    EXPECT_EQ(gSaveBlock1Ptr->pos.x, 24);
    EXPECT(FieldReady());
    EXPECT_EQ(VarGet(VAR_RUSTBORO_CITY_STATE), 1);
    EXPECT(!FlagGet(FLAG_DEVON_GOODS_STOLEN));
    CloseField();
}

#endif

TEST("Horizon M2a: Birch's Lab finds the delivered Hoenn starter for a Johto guest")
{
    u8 partyCount;
    PARAMETRIZE_LABEL("%s", "Party slot 1") { partyCount = 1; }
    PARAMETRIZE_LABEL("%s", "PC storage") { partyCount = PARTY_SIZE; }

    Sav2_ClearSetDefault();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    EXPECT(HorizonEntry_InitFresh());
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_AUTHORIZED, TRUE));
    EXPECT(HorizonEntry_Arrive(HORIZON_MAP_HOENN_TRUCK));
    ResetPokemonStorageSystem();

    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    for (u8 slot = 0; slot < partyCount; slot++)
        CreateRandomMon(&party[slot], SPECIES_CYNDAQUIL, 5);
    if (partyCount == PARTY_SIZE)
        CreateRandomMon(&party[1], SPECIES_MUDKIP, 5);
    CalculatePlayerPartyCount();
    struct Pokemon lead = party[0];
    EXPECT(HorizonEntry_GiveHoennRescueStarter(2));
    EXPECT(HorizonEntry_CompleteHoennRescue());
    VarSet(VAR_BIRCH_LAB_STATE, 2);
    LoadField(MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB, 6, 5, DIR_NORTH);
    bool8 nicknamePrompt = FALSE;
    const u8 *const prompt = COMPOUND_STRING("PROF. BIRCH: While you're at it");
    for (u32 frame = 0; frame < 1800 && VarGet(VAR_BIRCH_LAB_STATE) == 2; frame++)
    {
        if (!IsFieldMessageBoxHidden() && StringCompareN(gStringVar4, prompt, StringLength(prompt)) == 0)
        {
            nicknamePrompt = TRUE;
            EXPECT_EQ(gSpecialVar_0x8004, 1);
        }
        if (gMain.callback2 != CB2_Overworld)
            break;
        RunFieldFrame(frame % 4 == 0 ? A_BUTTON : 0);
    }
    EXPECT_EQ(StringCompare(gStringVar1, GetSpeciesName(SPECIES_MUDKIP)), 0);
    EXPECT_EQ(memcmp(&party[0], &lead, sizeof(lead)), 0);
    if (partyCount == 1)
    {
        EXPECT(nicknamePrompt);
        EXPECT(gMain.callback2 != CB2_Overworld);
        EXPECT_EQ(GetMonData(&party[1], MON_DATA_SPECIES), SPECIES_MUDKIP);
        for (u32 frame = 0; frame < 900 && gMain.callback2 != CB2_Overworld; frame++)
            RunFieldFrame(frame == 100 ? A_BUTTON : frame == 120 ? START_BUTTON : frame == 130 ? A_BUTTON : 0);
        RunDialogue(NULL);
    }
    else
    {
        EXPECT(!nicknamePrompt);
        EXPECT_EQ(GetBoxMonDataAt(0, 0, MON_DATA_SPECIES), SPECIES_MUDKIP);
        RunDialogue(NULL);
    }
    EXPECT_EQ(VarGet(VAR_BIRCH_LAB_STATE), 3);
    EXPECT_EQ(memcmp(&party[0], &lead, sizeof(lead)), 0);
    CloseField();
}

WILD_BATTLE_TEST("Horizon M2a: a Route 101 catch joins the party, uses PC storage and is healed")
{
    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
        PLAYER(SPECIES_TREECKO) { Level(5); Moves(MOVE_POUND); }
        OPPONENT(SPECIES_ZIGZAGOON) { Level(2); HP(1); }
    } WHEN {
        TURN { USE_ITEM(player, ITEM_POKE_BALL, WITH_RNG(RNG_BALLTHROW_SHAKE, 0)); }
    } THEN {
        struct Pokemon *caught = &gParties[B_TRAINER_PLAYER][1];
        EXPECT_EQ(GetMonData(caught, MON_DATA_SPECIES), SPECIES_ZIGZAGOON);
        u32 personality = GetMonData(caught, MON_DATA_PERSONALITY);

        ResetPokemonStorageSystem();
        EXPECT_EQ(CopyMonToPC(caught), MON_GIVEN_TO_PC);
        ZeroMonData(caught);
        CompactPartySlots();
        EXPECT_EQ(CountPartyMons(), 1);
        EXPECT_EQ(GetBoxMonDataAt(0, 0, MON_DATA_PERSONALITY), personality);
        BoxMonAtToMon(0, 0, caught);
        ZeroBoxMonAt(0, 0);
        EXPECT_EQ(CountPartyMons(), 2);
        EXPECT_EQ(GetMonData(caught, MON_DATA_PERSONALITY), personality);
        EXPECT_EQ(CountMonsInBox(0), 0);

        u16 hp = 1;
        SetMonData(caught, MON_DATA_HP, &hp);
        CalculatePlayerPartyCount();
        HealPlayerParty();
        EXPECT_EQ(GetMonData(caught, MON_DATA_HP), GetMonData(caught, MON_DATA_MAX_HP));
    }
}

WILD_BATTLE_TEST("Horizon M2a: a Route 101 species can battle and whiteout restores the party")
{
    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
        PLAYER(SPECIES_ZIGZAGOON) { Level(4); HP(1); Moves(MOVE_TACKLE); }
        OPPONENT(SPECIES_POOCHYENA) { Level(10); Moves(MOVE_TACKLE); }
    } WHEN {
        TURN { MOVE(player, MOVE_TACKLE); MOVE(opponent, MOVE_TACKLE); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_TACKLE, player);
    } THEN {
        EXPECT_EQ(gBattleOutcome, B_OUTCOME_LOST);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HP), 0);
        SetLastHealLocationWarp(HEAL_LOCATION_OLDALE_TOWN);
        DoWhiteOut();
        EXPECT_EQ(CurrentMap(), MAP_OLDALE_TOWN_POKEMON_CENTER_1F);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HP), GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_MAX_HP));
    }
}
