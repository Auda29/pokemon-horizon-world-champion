#include "global.h"

#ifdef HORIZON_JOHTO_MAPS
#include "battle.h"
#include "battle_setup.h"
#include "constants/heal_locations.h"
#include "constants/map_event_ids.h"
#include "constants/maps.h"
#include "constants/opponents.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_message_box.h"
#include "field_player_avatar.h"
#include "heal_location.h"
#include "horizon_gba_field_actions.h"
#include "horizon_gba_m2b.h"
#include "horizon_gba_rules.h"
#include "item.h"
#include "load_save.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "palette.h"
#include "play_time.h"
#include "pokedex.h"
#include "pokedex_common.h"
#include "pokemon_storage_system.h"
#include "save.h"
#include "script.h"
#include "script_pokemon_util.h"
#include "sound.h"
#include "string_util.h"
#include "task.h"
#include "test/battle.h"

extern const u8 HorizonM2b_Text_Complete[];
#ifdef HORIZON_M5_WORLD
extern const u8 HorizonM84_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F_Desk1_Text[];
extern const u8 HorizonM84_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F_Desk2_Text[];
extern const u8 HorizonM84_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F_Desk3_Text[];
extern const u8 HorizonM84_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F_Desk1_Text[];
extern const u8 HorizonM84_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F_Desk2_Text[];
extern const u8 HorizonM84_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F_Desk3_Text[];
#else
extern const u8 HorizonM2b_Text_Frontier[];
#endif
extern const u8 HorizonM2b_Text_PickupCall[];
extern const u8 HorizonM2b_Text_PierLocked[];
#ifdef HORIZON_M3_HUB
extern const u8 HorizonM3_Text_TravelLocked[];
#endif
extern const u8 HorizonM2b_VioletArrival[];
extern const u8 gText_HadQuiteAnExperienceTakeRest[];
extern const u8 gText_MomExplainHPGetPotions[];
extern struct PokedexView *sPokedexView;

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

static bool8 FinishSceneWithKey(const u8 *message, u16 key)
{
    bool8 sawMessage = FALSE;
    for (u32 frame = 0; frame < 9000 && !Ready(); frame++)
    {
        if (message != NULL && !IsFieldMessageBoxHidden()
            && StringCompareN(gStringVar4, message, StringLength(message)) == 0)
            sawMessage = TRUE;
        Frame(frame % 8 == 0 ? key : 0);
    }
    EXPECT(Ready());
    return sawMessage;
}

static bool8 FinishScene(const u8 *message)
{
    return FinishSceneWithKey(message, A_BUTTON);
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

static bool8 RunVioletArrival(const u8 *message)
{
    // The release verifier reaches this script by walking out of the Gym and Mart.
    ScriptContext_SetupScript(HorizonM2b_VioletArrival);
    return FinishScene(message);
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

static void NewJohtoGame(void)
{
    Sav2_ClearSetDefault();
    StringCopy(gSaveBlock2Ptr->playerName, COMPOUND_STRING("A"));
    NewGameInitData();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    gSaveBlock2Ptr->optionsBattleSceneOff = TRUE;
    gSaveBlock2Ptr->optionsBattleStyle = OPTIONS_BATTLE_STYLE_SET;
    EXPECT_EQ(CurrentMap(), MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F);
    EXPECT_EQ(HorizonSave_GetStartRegion(), HORIZON_REGION_JOHTO);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_ARRIVED));
}

static void Interact(void)
{
    Frame(A_BUTTON);
    EXPECT(!Ready());
    FinishScene(NULL);
}

static void SelectJohtoStarter(u8 selection)
{
#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 6, 4, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 6, 6, DIR_NORTH);
#endif
#ifdef HORIZON_M5_WORLD
    extern const u8 HorizonM8_Text_ElmPartners[];
    bool8 sawPartners = FALSE;
    gSpecialVar_Result = 0;
    Frame(A_BUTTON);
    // ScriptMenu_Multichoice publishes 0xFF while awaiting a selection.
    for (u32 i = 0; i < 3600 && gSpecialVar_Result != 0xFF; i++)
    {
        sawPartners |= !IsFieldMessageBoxHidden() && StringCompareN(gStringVar4, HorizonM8_Text_ElmPartners, 16) == 0;
        Frame(i % 12 == 0 ? A_BUTTON : 0);
    }
    EXPECT(sawPartners);
    EXPECT_EQ(gSpecialVar_Result, 0xFF);
    for (u32 i = 0; i < 18; i++)
        Frame(0);
#else
    Frame(A_BUTTON);
    for (u32 i = 0; i < 160; i++)
        Frame(0);
#endif
    for (u8 i = 0; i < selection; i++)
    {
        Frame(DPAD_DOWN);
        Frame(0);
    }
    Frame(A_BUTTON);
    FinishScene(NULL);
    EXPECT_EQ(HorizonEntry_GetChoice(HORIZON_REGION_JOHTO), selection + 1);
    EXPECT_EQ(CountPartyMons(), 1);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_LEVEL), 5);
    EXPECT(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HP) > 0);
    EXPECT(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_MOVE1) != MOVE_NONE);
    EXPECT(GetFollowerObject() != NULL);
}

static void CheckStarterDexEntry(enum NationalDexOrder dexNum)
{
    EXPECT(GetSetPokedexFlag(dexNum, FLAG_GET_SEEN));
    EXPECT(GetSetPokedexFlag(dexNum, FLAG_GET_CAUGHT));
    EXPECT(GetNationalPokedexCount(FLAG_GET_CAUGHT) >= 1);
}

static void OpenAndCloseNationalDex(enum NationalDexOrder dexNum)
{
    Frame(START_BUTTON);
    for (u32 frame = 0; frame < 30; frame++)
        Frame(0);
    Frame(A_BUTTON);
    for (u32 frame = 0; frame < 300 && sPokedexView == NULL; frame++)
        Frame(0);
    EXPECT(sPokedexView != NULL);
    // Wait for the production list to finish building and fade in.
    for (u32 frame = 0; frame < 90; frame++)
        Frame(0);
    EXPECT_EQ(sPokedexView->dexMode, DEX_MODE_NATIONAL);
    bool32 seenAndCaught = FALSE;
    for (u32 i = 0; i < sPokedexView->pokemonListCount; i++)
    {
        const struct PokedexListItem *entry = &sPokedexView->pokedexList[i];
        if (entry->dexNum == dexNum)
            seenAndCaught = entry->seen && entry->owned;
    }
    EXPECT(seenAndCaught);
    for (u32 frame = 0; frame < 600 && !Ready(); frame++)
        Frame(frame % 8 == 0 ? B_BUTTON : 0);
    EXPECT(sPokedexView == NULL);
    EXPECT(Ready());
    EXPECT_EQ(CurrentMap(), MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE);
}

static struct Pokemon *StartBattle(u16 button, u16 trainer)
{
    InitTrainerBattleParameter();
    ZeroEnemyPartyMons();
    gBattleTypeFlags = 0;
    Frame(button);
    EXPECT(!Ready());
    for (u32 frame = 0; frame < 1800 && !(gBattleTypeFlags & BATTLE_TYPE_TRAINER); frame++)
        Frame(frame % 8 == 0 ? A_BUTTON : 0);
    for (u32 frame = 0; frame < 120 && GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_SPECIES) == SPECIES_NONE; frame++)
        Frame(0);
    EXPECT(gBattleTypeFlags & BATTLE_TYPE_TRAINER);
    EXPECT_EQ(TRAINER_BATTLE_PARAM.opponentA, trainer);
    return gParties[B_TRAINER_OPPONENT_A];
}

static void FinishBattle(u16 trainer)
{
    FinishScene(NULL);
    EXPECT_EQ(gBattleOutcome, B_OUTCOME_WON);
    EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, trainer));
    EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, trainer));
    HealPlayerParty();
}

TEST("Horizon M2b: all starters complete the production Johto story with persistent one-time rewards")
{
    u8 selection;
    enum Species species, counter;
    PARAMETRIZE_LABEL("%s", "Chikorita")
    {
        selection = 0;
        species = SPECIES_CHIKORITA;
        counter = SPECIES_CYNDAQUIL;
    }
    PARAMETRIZE_LABEL("%s", "Cyndaquil")
    {
        selection = 1;
        species = SPECIES_CYNDAQUIL;
        counter = SPECIES_TOTODILE;
    }
    PARAMETRIZE_LABEL("%s", "Totodile")
    {
        selection = 2;
        species = SPECIES_TOTODILE;
        counter = SPECIES_CHIKORITA;
    }

#ifdef HORIZON_M5_WORLD
    gTestRunnerState.timeoutSeconds = 240;
#else
    gTestRunnerState.timeoutSeconds = 180;
#endif
    NewJohtoGame();
    SelectJohtoStarter(selection);
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    EXPECT_EQ(GetMonData(&party[0], MON_DATA_SPECIES), species);
    enum NationalDexOrder dexNum = SpeciesToNationalPokedexNum(species);
    CheckStarterDexEntry(dexNum);
    // Skip grinding while keeping the chosen starter and the real opposing parties.
    u32 experience = gExperienceTables[gSpeciesInfo[species].growthRate][45];
    SetMonData(&party[0], MON_DATA_EXP, &experience);
    CalculateMonStats(&party[0]);
    SetMonMoveSlot(&party[0], MOVE_STRENGTH, 0);
    HealPlayerParty();

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 3, 11, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 9, 13, DIR_NORTH);
#endif
    Interact();
    Interact();
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_POKE_BALL), 5);
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_POTION), 3);

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE, 5, 5, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_ROUTE30_MR_POKEMONS_HOUSE, 9, 8, DIR_NORTH);
#endif
    Interact();
    EXPECT(FlagGet(FLAG_SYS_POKEDEX_GET));
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_MYSTERY_EGG), 1);
    EXPECT(IsNationalPokedexEnabled());
    CheckStarterDexEntry(dexNum);
    OpenAndCloseNationalDex(dexNum);

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_CHERRYGROVE_CITY, 64, 9, DIR_EAST);
#else
    LoadField(MAP_JOHTO_CHERRYGROVE_CITY, 63, 14, DIR_EAST);
#endif
    struct Pokemon *enemy = StartBattle(DPAD_RIGHT, TRAINER_SILVER);
    EXPECT_EQ(GetMonData(&enemy[0], MON_DATA_SPECIES), counter);
    EXPECT_EQ(GetMonData(&enemy[0], MON_DATA_LEVEL), 7);
    FinishBattle(TRAINER_SILVER);

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 6, 4, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 6, 6, DIR_NORTH);
#endif
    Interact();
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_PROLOGUE));
    EXPECT(!CheckBagHasItem(ITEM_MYSTERY_EGG, 1));

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_VIOLET_CITY_GYM, 9, 5, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_VIOLET_CITY_GYM, 15, 5, DIR_NORTH);
#endif
    Interact();
    EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_FALKNER));

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_SPROUT_TOWER_3F, 11, 7, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_SPROUT_TOWER_3F, 12, 13, DIR_NORTH);
#endif
    Interact();
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_TOWER_SCENE));
#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_SPROUT_TOWER_3F, 11, 4, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_SPROUT_TOWER_3F, 12, 10, DIR_NORTH);
#endif
    StartBattle(A_BUTTON, TRAINER_HORIZON_ELDER_LI);
    FinishBattle(TRAINER_HORIZON_ELDER_LI);
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_HM_FLASH), 1);
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_FLASH));

#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_VIOLET_CITY_GYM, 9, 5, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_VIOLET_CITY_GYM, 15, 5, DIR_NORTH);
#endif
    enemy = StartBattle(A_BUTTON, TRAINER_FALKNER);
    EXPECT_EQ(GetMonData(&enemy[0], MON_DATA_SPECIES), SPECIES_PIDGEY);
    EXPECT_EQ(GetMonData(&enemy[0], MON_DATA_LEVEL), 11);
    EXPECT_EQ(GetMonData(&enemy[1], MON_DATA_SPECIES), SPECIES_PIDGEOTTO);
    EXPECT_EQ(GetMonData(&enemy[1], MON_DATA_LEVEL), 12);
    bool8 roost = FALSE;
    for (u32 i = 0; i < MAX_MON_MOVES; i++)
        roost |= GetMonData(&enemy[1], MON_DATA_MOVE1 + i) == MOVE_ROOST;
    EXPECT(roost);
    FinishBattle(TRAINER_FALKNER);
    EXPECT(HorizonSave_HasBadge(HORIZON_REGION_JOHTO, 0));
    EXPECT_EQ(HorizonSave_GetTotalBadges(), 1);
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_TM_ROOST), 1);
    EXPECT(GetItemImportance(ITEM_TM_ROOST));
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_COMPLETION_ANNOUNCED));

    EXPECT(RunVioletArrival(HorizonM2b_Text_PickupCall));
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_PICKUP_CALL));
    for (u32 i = 1; i < PARTY_SIZE; i++)
        CreateRandomMon(&party[i], SPECIES_SENTRET, 3);
    CalculatePlayerPartyCount();
#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_VIOLET_CITY_MART, 6, 3, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_VIOLET_CITY_MART, 6, 9, DIR_NORTH);
#endif
    Interact();
    EXPECT_EQ(CountPartyMons(), PARTY_SIZE);
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_TOGEPI_EGG));
    for (u32 i = 1; i < PARTY_SIZE; i++)
        ZeroMonData(&party[i]);
    CalculatePlayerPartyCount();
    Interact();
    Interact();
    EXPECT_EQ(CountPartyMons(), 2);
    EXPECT_EQ(GetMonData(&party[1], MON_DATA_SPECIES), SPECIES_TOGEPI);
    EXPECT(GetMonData(&party[1], MON_DATA_IS_EGG));

    u32 saveCounter = gSaveCounter;
    EXPECT(RunVioletArrival(HorizonM2b_Text_Complete));
    EXPECT_EQ(gSaveCounter, saveCounter);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M2B_FLAG_COMPLETION_ANNOUNCED));
    EXPECT(!RunVioletArrival(HorizonM2b_Text_Complete));
#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_VIOLET_CITY_GYM, 9, 5, DIR_NORTH);
    // Falkner offers a rematch after the first badge. Decline it before
    // checking the badge and TM receipts.
    Frame(A_BUTTON);
    FinishSceneWithKey(NULL, B_BUTTON);
#else
    LoadField(MAP_JOHTO_VIOLET_CITY_GYM, 15, 5, DIR_NORTH);
    Interact();
#endif
    EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_TM_ROOST), 1);
    EXPECT_EQ(CountPartyMons(), 2);

#ifdef HORIZON_M4_JOHTO_MAPS
    EXPECT(!HorizonEntry_DiscoverPier(HORIZON_MAP_JOHTO_NEW_BARK));
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_JOHTO), HORIZON_MAP_JOHTO_NEW_BARK_ROOM);
#else
    LoadField(MAP_JOHTO_NEW_BARK_TOWN, 26, 17, DIR_NORTH);
    Frame(A_BUTTON);
#ifdef HORIZON_M3_HUB
    EXPECT(FinishScene(HorizonM3_Text_TravelLocked));
#else
    EXPECT(FinishScene(HorizonM2b_Text_PierLocked));
#endif
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_JOHTO), HORIZON_MAP_JOHTO_NEW_BARK);
#endif
    CloseField();
}

TEST("Horizon M2b: frontier refusals preserve the current tile and link floors never initiate a save")
{
#ifdef HORIZON_M5_WORLD
    static const u8 *const desks[] = {
        HorizonM84_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F_Desk1_Text,
        HorizonM84_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F_Desk2_Text,
        HorizonM84_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F_Desk3_Text,
        HorizonM84_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F_Desk1_Text,
        HorizonM84_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F_Desk2_Text,
        HorizonM84_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F_Desk3_Text,
    };
#endif
    static const struct { u16 map; u8 x, y, direction; u16 key; } cases[] = {
#ifndef HORIZON_M4_JOHTO_MAPS
        {MAP_JOHTO_ROUTE29, 50, 6, DIR_NORTH, DPAD_UP},
        {MAP_JOHTO_ROUTE29, 51, 6, DIR_NORTH, DPAD_UP},
#endif
#ifndef HORIZON_M5_WORLD
        {MAP_JOHTO_ROUTE31, 53, 14, DIR_NORTH, DPAD_UP},
#endif
#ifndef HORIZON_M4_JOHTO_MAPS
        {MAP_JOHTO_VIOLET_CITY, 7, 22, DIR_WEST, DPAD_LEFT},
        {MAP_JOHTO_VIOLET_CITY, 7, 23, DIR_WEST, DPAD_LEFT},
        {MAP_JOHTO_VIOLET_CITY, 23, 63, DIR_SOUTH, DPAD_DOWN},
        {MAP_JOHTO_NEW_BARK_TOWN, 28, 14, DIR_EAST, DPAD_RIGHT},
        {MAP_JOHTO_NEW_BARK_TOWN, 31, 17, DIR_EAST, DPAD_RIGHT},
#endif
#ifdef HORIZON_M5_WORLD
        {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F, 4, 8, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F, 8, 8, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F, 12, 8, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F, 4, 8, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F, 8, 8, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F, 12, 8, DIR_NORTH, A_BUTTON},
#else
        {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F, 4, 7, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F, 8, 7, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_2F, 12, 7, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F, 4, 7, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F, 8, 7, DIR_NORTH, A_BUTTON},
        {MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_2F, 12, 7, DIR_NORTH, A_BUTTON},
#endif
    };

    NewJohtoGame();
    u32 saveCounter = gSaveCounter;
    EXPECT(HorizonM2b_BlocksTransition(MAP_JOHTO_NEW_BARK_TOWN, MAP_ROUTE101));
    EXPECT(!HorizonM2b_BlocksTransition(MAP_ROUTE101, MAP_LITTLEROOT_TOWN));
    EXPECT(!HorizonM2b_BlocksTransition(MAP_ROUTE101, MAP_JOHTO_NEW_BARK_TOWN));
    EXPECT(!HorizonM2b_BlocksTransition(MAP_JOHTO_NEW_BARK_TOWN, MAP_JOHTO_ROUTE29));
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(ARRAY_COUNT(cases), ARRAY_COUNT(desks));
#endif
    for (u32 i = 0; i < ARRAY_COUNT(cases); i++)
    {
        LoadField(cases[i].map, cases[i].x, cases[i].y, cases[i].direction);
        Frame(cases[i].key);
#ifdef HORIZON_M5_WORLD
        EXPECT(FinishScene(desks[i]));
#else
        EXPECT(FinishScene(HorizonM2b_Text_Frontier));
#endif
        EXPECT_EQ(CurrentMap(), cases[i].map);
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, cases[i].x);
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, cases[i].y);
        EXPECT_EQ(gSaveCounter, saveCounter);
    }
    CloseField();
}

TEST("Horizon M2b: Mom and the Center heal, and the initial blackout returns to Mom")
{
    // This controller-driven test covers three blackouts and four shops/clinics.
    if (gTestRunnerState.timeoutSeconds < 120)
        gTestRunnerState.timeoutSeconds = 120;
    NewJohtoGame();
    SelectJohtoStarter(1);
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    u16 hp = 0;
    SetMonData(mon, MON_DATA_HP, &hp);
    EXPECT(IsLastHealLocationPlayerHouse());
    gBattleOutcome = B_OUTCOME_LOST;
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_WhiteOut);
    bool32 sawWelcome = FALSE, sawAdvice = FALSE;
    for (u32 frame = 0; frame < 1600 && !Ready(); frame++)
    {
        if (!IsFieldMessageBoxHidden())
        {
            // The welcome contains the player's name, and the advice contains the professor's.
            sawWelcome |= StringCompareN(gStringVar4, gText_HadQuiteAnExperienceTakeRest, 5) == 0;
            if (StringCompareN(gStringVar4, gText_MomExplainHPGetPotions, 16) == 0)
            {
                EXPECT_EQ(StringCompare(gStringVar1, COMPOUND_STRING("PROF. ELM")), 0);
                sawAdvice = TRUE;
            }
        }
        Frame(frame % 8 == 0 ? A_BUTTON : 0);
    }
    EXPECT(sawWelcome);
    EXPECT(sawAdvice);
    EXPECT(Ready());
    EXPECT_EQ(CurrentMap(), MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F);
    u8 mom = GetObjectEventIdByLocalIdAndMap(LOCALID_JOHTO_NEW_BARK_MOM,
        MAP_NUM(MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F), MAP_GROUP(MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F));
    EXPECT(mom < OBJECT_EVENTS_COUNT);
    EXPECT(gObjectEvents[mom].facingDirection == DIR_SOUTH);
    EXPECT(gObjectEvents[gPlayerAvatar.objectEventId].facingDirection == DIR_NORTH);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
    hp = 1;
    SetMonData(mon, MON_DATA_HP, &hp);
#ifdef HORIZON_M5_WORLD
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F, 2, 3, DIR_NORTH);
#else
    LoadField(MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F, 6, 8, DIR_NORTH);
#endif
    Interact();
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));

    static const u16 centers[] = {MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_1F,
                                  MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_1F};
    for (u32 i = 0; i < ARRAY_COUNT(centers); i++)
    {
        hp = 1;
        SetMonData(mon, MON_DATA_HP, &hp);
#ifdef HORIZON_M5_WORLD
        LoadField(centers[i], 7, 4, DIR_NORTH);
#else
        LoadField(centers[i], 8, 13, DIR_NORTH);
#endif
        Interact();
        EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
        EXPECT(GetFollowerObject() != NULL);

        hp = 0;
        SetMonData(mon, MON_DATA_HP, &hp);
        gBattleOutcome = B_OUTCOME_LOST;
        SetMainCallback1(NULL);
        SetMainCallback2(CB2_WhiteOut);
        for (u32 frame = 0; frame < 1600 && !Ready(); frame++)
            Frame(frame % 8 == 0 ? A_BUTTON : 0);
        EXPECT(Ready());
        EXPECT_EQ(CurrentMap(), centers[i]);
#ifdef HORIZON_M5_WORLD
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, 7);
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, 4);
#else
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, 8);
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, 13);
#endif
        EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
        EXPECT(GetFollowerObject() != NULL);

#ifdef HORIZON_M5_WORLD
        // Walk along the HnS Center 1F public aisle toward the east stair approach.
        static const u16 steps[] = {DPAD_DOWN, DPAD_RIGHT, DPAD_RIGHT, DPAD_RIGHT, DPAD_RIGHT};
        const s16 approachX = 11, approachY = 5;
#else
#ifdef HORIZON_M4_JOHTO_MAPS
        // Follow the new service room's public aisle up to the Cable Club stairs.
        static const u16 steps[] = {DPAD_DOWN, DPAD_DOWN, DPAD_DOWN, DPAD_DOWN,
                                   DPAD_RIGHT, DPAD_RIGHT, DPAD_RIGHT, DPAD_RIGHT, DPAD_RIGHT};
        const s16 approachY = 17;
#else
        // Follow the donor's actual route through the upper service corridor.
        static const u16 steps[] = {DPAD_RIGHT, DPAD_RIGHT, DPAD_RIGHT, DPAD_RIGHT,
                                   DPAD_UP, DPAD_UP, DPAD_RIGHT, DPAD_UP, DPAD_UP, DPAD_UP};
        const s16 approachY = 8;
#endif
#endif
        for (u32 step = 0; step < ARRAY_COUNT(steps); step++)
        {
            s16 x = gSaveBlock1Ptr->pos.x;
            s16 y = gSaveBlock1Ptr->pos.y;
            for (u32 frame = 0; frame < 32 && gSaveBlock1Ptr->pos.x == x && gSaveBlock1Ptr->pos.y == y; frame++)
                Frame(steps[step]);
            EXPECT_EQ(gSaveBlock1Ptr->pos.x, x + (steps[step] == DPAD_RIGHT));
            EXPECT_EQ(gSaveBlock1Ptr->pos.y, y + (steps[step] == DPAD_DOWN) - (steps[step] == DPAD_UP));
            for (u32 frame = 0; frame < 24; frame++)
                Frame(0);
        }
#ifdef HORIZON_M5_WORLD
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, approachX);
#else
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, 13);
#endif
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, approachY);

#ifdef HORIZON_M5_WORLD
        LoadField(centers[i], 11, 2, DIR_NORTH);
#else
        LoadField(centers[i], 12, 11, DIR_NORTH);
#endif
        Frame(A_BUTTON);
        for (u32 frame = 0; frame < 30; frame++)
            Frame(0);
        EXPECT(!Ready());
        for (u32 frame = 0; frame < 300 && !Ready(); frame++)
            Frame(frame % 8 == 0 ? B_BUTTON : 0);
        EXPECT(Ready());
    }

    static const u16 marts[] = {MAP_JOHTO_CHERRYGROVE_CITY_MART, MAP_JOHTO_VIOLET_CITY_MART};
    for (u32 i = 0; i < ARRAY_COUNT(marts); i++)
    {
#ifdef HORIZON_M5_WORLD
        LoadField(marts[i], 4, 3, DIR_WEST);
#else
#ifdef HORIZON_M4_JOHTO_MAPS
        LoadField(marts[i], 3, 8, DIR_NORTH);
#else
        LoadField(marts[i], 3, 9, DIR_NORTH);
#endif
#endif
        u8 clerk = GetObjectEventIdByLocalIdAndMap(1, MAP_NUM(marts[i]), MAP_GROUP(marts[i]));
        EXPECT(clerk < OBJECT_EVENTS_COUNT);
        EXPECT(!gObjectEvents[clerk].invisible);
        Frame(A_BUTTON);
        EXPECT(!Ready());
        CloseField();
    }
}

WILD_BATTLE_TEST("Horizon M2b: catch and store a Route 29 Sentret")
{
    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        PLAYER(SPECIES_CHIKORITA) { Level(5); }
        OPPONENT(SPECIES_SENTRET) { Level(3); HP(1); }
    } WHEN {
        TURN { USE_ITEM(player, ITEM_POKE_BALL, WITH_RNG(RNG_BALLTHROW_SHAKE, 0)); }
    } THEN {
        struct Pokemon *caught = &gParties[B_TRAINER_PLAYER][1];
        EXPECT_EQ(GetMonData(caught, MON_DATA_SPECIES), SPECIES_SENTRET);
        u32 personality = GetMonData(caught, MON_DATA_PERSONALITY);
        ResetPokemonStorageSystem();
        EXPECT_EQ(CopyMonToPC(caught), MON_GIVEN_TO_PC);
        ZeroMonData(caught);
        CompactPartySlots();
        EXPECT_EQ(CountPartyMons(), 1);
        BoxMonAtToMon(0, 0, caught);
        ZeroBoxMonAt(0, 0);
        EXPECT_EQ(GetMonData(caught, MON_DATA_PERSONALITY), personality);
        EXPECT_EQ(CountPartyMons(), 2);
    }
}

WILD_BATTLE_TEST("Horizon M2b: a Route 29 Sentret can use its attack in battle")
{
    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        PLAYER(SPECIES_SENTRET) { Level(6); Moves(MOVE_SCRATCH); }
        OPPONENT(SPECIES_RATTATA) { Level(3); HP(1); }
    } WHEN {
        TURN { MOVE(player, MOVE_SCRATCH); }
    } SCENE {
        ANIMATION(ANIM_TYPE_MOVE, MOVE_SCRATCH, player);
    } THEN {
        EXPECT_EQ(gBattleOutcome, B_OUTCOME_WON);
    }
}
#endif
