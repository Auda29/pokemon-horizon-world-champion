#ifdef HORIZON_GBA_NATIVE
#include "global.h"
#include "battle.h"
#include "battle_anim.h"
#include "battle_controllers.h"
#include "battle_gimmick.h"
#include "battle_setup.h"
#include "constants/opponents.h"
#include "daycare.h"
#include "event_data.h"
#include "evolution_scene.h"
#include "horizon_gba_rules.h"
#include "horizon_gba_save.h"
#include "item.h"
#include "item_menu.h"
#include "main.h"
#include "move_relearner.h"
#include "overworld.h"
#include "palette.h"
#include "party_menu.h"
#include "rtc.h"
#include "script.h"
#include "task.h"
#include "test/battle.h"

void Test_CreateNPCTrainerParty(struct Pokemon *party, u16 trainerNum);
u32 Test_GetRelearnerMoves(struct BoxPokemon *mon, enum MoveRelearnerStates state, u16 *moves);
void Test_OpenPartyMenuForTM(MainCallback callback);
bool32 Test_IsTMReplacementPrompt(void);
void TryItemHoldFormChange(struct Pokemon *mon, s8 slotId, enum BattleTrainer trainer);
extern const u8 Route103_EventScript_StartBrendanBattleMudkip[];

TEST("Horizon rules: progression anchors and prospective Hoenn Gym")
{
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    EXPECT_EQ(HorizonRules_Target(0, 0), 5);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(HorizonRules_Target(16, 1), 51);
#else
    EXPECT_EQ(HorizonRules_Target(16, 1), 49);
#endif
    EXPECT_EQ(HorizonRules_Target(32, 3), 78);
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(TRAINER_ROXANNE_1, 1, 2), 12);

    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0);
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(TRAINER_ROXANNE_2, 1, 2), 12);
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(TRAINER_BRAWLY_1, 1, 2), 16);
}

#ifdef HORIZON_M5_WORLD
TEST("Horizon rules: difficulty follows the saved career without changing follower or sharing")
{
    static const s8 delta[] = {0, -3, 4, 8};
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    EXPECT_EQ(HorizonSave_GetDifficulty(), HORIZON_DIFFICULTY_NORMAL);
    EXPECT(!HorizonSave_GetFollowerHidden());
    HorizonSave_SetFollowerHidden(TRUE);
    for (u8 mode = 0; mode < ARRAY_COUNT(delta); mode++)
    {
        EXPECT(HorizonSave_SetDifficulty(mode));
        EXPECT(HorizonSave_GetFollowerHidden());
        EXPECT(!HorizonSave_GetExpShareEnabled());
        for (u8 b = 0; b <= 32; b++)
        {
            for (u8 q = 0; q <= 3; q++)
            {
                EXPECT(HorizonSave_SetDifficulty(HORIZON_DIFFICULTY_NORMAL));
                s32 base = HorizonRules_Target(b, q);
                EXPECT(HorizonSave_SetDifficulty(mode));
                u32 target = max(5, base + delta[mode]);
                u32 bonus = max(0, delta[mode]);
                EXPECT_EQ(HorizonRules_Target(b, q), target);
                EXPECT_EQ(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_GYM, FALSE, 0),
                          min(76 + bonus, target + 3));
                EXPECT_EQ(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_CHAMPION, FALSE, 0),
                          min(85 + bonus, target + 11));
            }
        }
        EXPECT_EQ(HorizonRules_LegendaryLevel(32, 3, 1, 100, 120), MAX_LEVEL);
        for (u8 offset = 0; offset <= 10; offset++)
            EXPECT_EQ(HorizonRules_OpponentLevel(32, 3, HORIZON_OPPONENT_WORLD, FALSE, offset),
                      90 + delta[mode] - offset);
    }
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
}

TEST("Horizon rules: M5 regional tiers, badge previews and rematches")
{
    static const u8 base[] = {
        5, 9, 13, 17, 21, 25, 29, 33, 37, 38, 39, 40, 42, 43, 44, 45, 47,
        48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 62, 63, 64, 66,
    };
    for (u32 b = 0; b < ARRAY_COUNT(base); b++)
    {
        for (u32 q = 0; q <= 3; q++)
        {
            u32 t = q == 3 ? 78 : base[b] + q * 4;
            u32 next = q == 3 ? 78 : base[min(b + 1, 32)] + q * 4;
            if (b >= 24)
                next = min(next, t + 1);
            EXPECT_EQ(HorizonRules_Target(b, q), t);
            static const u8 caps[] = {60, 63, 66, 69, 72};
            u32 cap = caps[b <= 19 ? 0 : min(b - 19, 4)];
            EXPECT_EQ(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_GYM, TRUE, 0), min(cap, next + 3));
            EXPECT_EQ(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_GYM, FALSE, 0), min(76, t + 3));
            EXPECT_EQ(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_ELITE, FALSE, 0), t + 7);
            EXPECT_EQ(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_CHAMPION, FALSE, 0), min(85, t + 11));
            EXPECT_EQ(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_RED, FALSE, 0), min(80, t + 15));
        }
    }
}

TEST("Horizon rules: Model B legendary levels preserve floors and caps")
{
    const u8 tiers[][3] = {{30, 0, 65}, {50, 3, 82}, {47, 6, 85}, {70, 10, 88}};
    const u8 regions[][6] = {
        // Badges, qualifications, static, sub-legendary, high tier, apex.
        {0,  0, 30, 50, 47, 70},
        {8,  0, 37, 50, 47, 70},
        {16, 1, 51, 54, 57, 70},
        {24, 2, 64, 67, 70, 74},
        {32, 3, 65, 81, 84, 88},
    };

    for (u32 badges = 0; badges <= 8; badges++)
    {
        EXPECT_EQ(HorizonRules_LegendaryLevel(badges, 0, 50, 3, 82), 50);
        EXPECT_EQ(HorizonRules_LegendaryLevel(badges, 0, 70, 10, 88), 70);
    }
    for (u32 i = 0; i < ARRAY_COUNT(regions); i++)
        for (u32 tier = 0; tier < ARRAY_COUNT(tiers); tier++)
            EXPECT_EQ(HorizonRules_LegendaryLevel(regions[i][0], regions[i][1],
                      tiers[tier][0], tiers[tier][1], tiers[tier][2]), regions[i][tier + 2]);

    EXPECT_EQ(HorizonRules_LegendaryLevel(32, 3, 50, 100, 82), 82);
    EXPECT_EQ(HorizonRules_LegendaryLevel(32, 3, 70, 100, 85), 85);
    EXPECT_EQ(HorizonRules_LegendaryLevel(0, 0, 0, 0, 0), 1);
    EXPECT_EQ(HorizonRules_LegendaryLevel(0, 0, 70, 0xFFFFFFFF, 0xFFFFFFFF), 100);
    EXPECT_EQ(HorizonRules_LegendaryLevel(33, 3, 70, 10, 88), HORIZON_RULES_INVALID);
    EXPECT_EQ(HorizonRules_LegendaryLevel(32, 4, 70, 10, 88), HORIZON_RULES_INVALID);
}
#endif

TEST("Horizon rules: Aqua and Magma admins use story boss levels")
{
    const u16 admins[] = {TRAINER_MATT, TRAINER_SHELLY_WEATHER_INSTITUTE, TRAINER_TABITHA_MAGMA_HIDEOUT};

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0);
    for (u8 i = 0; i < ARRAY_COUNT(admins); i++)
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(admins[i], 1, 2), 11);
}

static void PrepareTrainerSetupTest(void)
{
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_ROUTE103), MAP_NUM(MAP_ROUTE103));
    ZeroPlayerPartyMons();
    ZeroEnemyPartyMons();
    CreateMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_PIKACHU, 35, 1, OTID_STRUCT_RANDOM_NO_SHINY);
    CalculatePlayerPartyCount();
    InitTrainerBattleParameter();
}

TEST("Horizon rules: early rival setup applies the tutorial scaling exemption")
{
    bool8 earlyRival;
    PARAMETRIZE_LABEL("%s", "tutorial") { earlyRival = TRUE; }
    PARAMETRIZE_LABEL("%s", "ordinary trainer with the same rival flags") { earlyRival = FALSE; }

    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    HorizonSave_GrantBadge(HORIZON_REGION_KANTO, 0);
    PrepareTrainerSetupTest();
    // The Emerald test ROM uses a native trainer fixture for Oak's Lab.
    TRAINER_BATTLE_PARAM.opponentA = TRAINER_RIVAL_OAKS_LAB_SQUIRTLE;
    TRAINER_BATTLE_PARAM.earlyRival = earlyRival;
    TRAINER_BATTLE_PARAM.rivalBattleFlags = RIVAL_BATTLE_TUTORIAL;
    BattleSetup_StartTrainerBattle();
    ResetTasks(); // Party generation is synchronous. Discard the queued transition.

    EXPECT_EQ((gBattleTypeFlags & BATTLE_TYPE_FIRST_BATTLE) != 0, earlyRival);
    EXPECT_EQ(gBattleTypeFlags & BATTLE_TYPE_CATCH_TUTORIAL, 0);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_SPECIES), SPECIES_SQUIRTLE);
    u32 scaledLevel = HorizonRules_ScaleTrainerLevel(TRAINER_RIVAL_OAKS_LAB_SQUIRTLE, 0, 1);
    EXPECT_NE(scaledLevel, 5);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_LEVEL), earlyRival ? 5 : scaledLevel);
}

#ifdef HORIZON_M5_WORLD
TEST("Horizon M23: Giovanni heals on loss without starting Birch's tutorial")
{
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonSave_SetDifficulty(HORIZON_DIFFICULTY_HARD);
    PrepareTrainerSetupTest();
    TRAINER_BATTLE_PARAM.opponentA = TRAINER_GIOVANNI_TOHJO;
    TRAINER_BATTLE_PARAM.earlyRival = TRUE;
    TRAINER_BATTLE_PARAM.rivalBattleFlags = RIVAL_BATTLE_HEAL_AFTER;
    BattleSetup_StartTrainerBattle();
    ResetTasks();
    EXPECT_EQ(gBattleTypeFlags & BATTLE_TYPE_FIRST_BATTLE, 0);
    static const u16 team[] = {SPECIES_NIDOKING, SPECIES_NIDOQUEEN, SPECIES_HONCHKROW, SPECIES_KANGASKHAN, SPECIES_RHYPERIOR};
    for (u8 i = 0; i < ARRAY_COUNT(team); i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][i];
        EXPECT_EQ(GetMonData(mon, MON_DATA_SPECIES), team[i]);
        EXPECT_EQ(GetMonData(mon, MON_DATA_LEVEL), HorizonRules_ScaleTrainerLevel(TRAINER_GIOVANNI_TOHJO, i, 5));
    }
}
#endif

TEST("Horizon rules: Wally's catch tutorial independently skips trainer scaling")
{
    struct Pokemon party[PARTY_SIZE] = {0};

    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 0);
    StartWallyTutorialBattle();
    ResetTasks();
    UnlockPlayerFieldControls();

    EXPECT_EQ(gBattleTypeFlags, BATTLE_TYPE_CATCH_TUTORIAL);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_SPECIES), SPECIES_RALTS);
    EXPECT_NE(HorizonRules_ScaleTrainerLevel(TRAINER_RIVAL_OAKS_LAB_SQUIRTLE, 0, 1), 5);
    // Wally's setup creates a wild Pokémon. Probe the trainer factory with its flags.
    Test_CreateNPCTrainerParty(party, TRAINER_RIVAL_OAKS_LAB_SQUIRTLE);
    EXPECT_EQ(GetMonData(&party[0], MON_DATA_SPECIES), SPECIES_SQUIRTLE);
    EXPECT_EQ(GetMonData(&party[0], MON_DATA_LEVEL), 5);
}

TEST("Horizon rules: Route 103 rival scales to T+2 for a visiting trainer")
{
    u32 badges;
    PARAMETRIZE_LABEL("%d badges", 8) { badges = 8; }
    PARAMETRIZE_LABEL("%d badges", 16) { badges = 16; }
    PARAMETRIZE_LABEL("%d badges", 24) { badges = 24; }
    const u8 regions[] = {HORIZON_REGION_JOHTO, HORIZON_REGION_KANTO, HORIZON_REGION_SINNOH};

    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    for (u32 i = 0; i < badges; i++)
        HorizonSave_GrantBadge(regions[i / 8], i % 8);
    PrepareTrainerSetupTest();
    TrainerBattleLoadArgs(Route103_EventScript_StartBrendanBattleMudkip + TRAINERBATTLE_OPCODE_OFFSET);
    BattleSetup_StartTrainerBattle();
    ResetTasks();

    EXPECT_EQ(gBattleTypeFlags, BATTLE_TYPE_TRAINER);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_SPECIES), SPECIES_SCEPTILE);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_LEVEL), HorizonRules_Target(badges, 0) + 2);
}

TEST("Horizon rules: EXP crosses multiple boundaries on a native curve")
{
    const u32 *growth = gExperienceTables[GROWTH_MEDIUM_FAST];
    // Levels 4 to 6 cost 152 EXP at 8 units each. The remaining
    // 944 units give 78 EXP at level 6, where EXP costs 12 units.
    EXPECT_EQ(HorizonRules_BattleGain(growth[4], 4, 6, 180, growth, TRUE, FALSE), 230);
    EXPECT_EQ(HorizonRules_BattleGain(growth[100] - 1, 99, 6, 180, growth, TRUE, FALSE), 1);
}

TEST("Horizon rules: the Gen-IV species and form allowlist")
{
    EXPECT(HorizonRules_IsAllowedSpecies(SPECIES_PIKACHU));
    EXPECT(HorizonRules_IsAllowedSpecies(SPECIES_ROTOM_HEAT));
    EXPECT(HorizonRules_IsAllowedSpecies(SPECIES_ARCEUS));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_NONE));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_VICTINI));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_GROUDON_PRIMAL));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_VENUSAUR_MEGA));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_PIKACHU_STARTER));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_EEVEE_STARTER));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_DIALGA_ORIGIN));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_PALKIA_ORIGIN));
    EXPECT(!HorizonRules_IsAllowedSpecies(SPECIES_ARCEUS_FAIRY));
    EXPECT(!HorizonRules_IsAllowedSpecies(0xFFFF));
    EXPECT_EQ(HorizonRules_ResolveRegularEvolution(SPECIES_CATERPIE, 10), SPECIES_BUTTERFREE);
    EXPECT_EQ(HorizonRules_ResolveRegularEvolution(SPECIES_WURMPLE, 100), SPECIES_WURMPLE);
    EXPECT_EQ(HorizonRules_ResolveRegularEvolution(SPECIES_ZUBAT, 100), SPECIES_GOLBAT);
}

TEST("Horizon rules: giving a held item cannot enter a post-Gen-IV form")
{
    enum Species species;
    enum Item item;
    PARAMETRIZE_LABEL("%s", "Dialga") { species = SPECIES_DIALGA; item = ITEM_ADAMANT_CRYSTAL; }
    PARAMETRIZE_LABEL("%s", "Palkia") { species = SPECIES_PALKIA; item = ITEM_LUSTROUS_GLOBE; }
    PARAMETRIZE_LABEL("%s", "Arceus") { species = SPECIES_ARCEUS; item = ITEM_PIXIE_PLATE; }

    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    CreateMon(mon, species, 50, 1, OTID_STRUCT_RANDOM_NO_SHINY);
    SetMonData(mon, MON_DATA_HELD_ITEM, &item);
    TryItemHoldFormChange(mon, 0, B_TRAINER_PLAYER);
    EXPECT_EQ(GetMonData(mon, MON_DATA_SPECIES), species);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HELD_ITEM), item);
    EXPECT(!TryFormChange(mon, FORM_CHANGE_ITEM_HOLD, B_TRAINER_PLAYER));
}

TEST("Horizon rules: Day Care withdrawal preserves moves and carries credit")
{
    struct DayCare *daycare = &gSaveBlock1Ptr->daycare;
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    const u32 *growth = gExperienceTables[gSpeciesInfo[SPECIES_CATERPIE].growthRate];
    const enum Move moves[MAX_MON_MOVES] = {MOVE_TACKLE, MOVE_STRING_SHOT, MOVE_PROTECT, MOVE_TOXIC};
    const u8 depletedPP = 0;

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    memset(daycare, 0, sizeof(*daycare));
    ZeroPlayerPartyMons();
    CreateMon(&party[0], SPECIES_CATERPIE, 5, 1, OTID_STRUCT_RANDOM_NO_SHINY);
    CreateMon(&party[1], SPECIES_PIKACHU, 5, 2, OTID_STRUCT_RANDOM_NO_SHINY);
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(&party[0], moves[i], i);
    SetMonData(&party[0], MON_DATA_PP3, &depletedPP);
    HorizonSave_SetDaycareCredit(0, 77);
    StorePokemonInDaycare(&party[0], &daycare->mons[0]);
    EXPECT_EQ(HorizonSave_GetDaycareCredit(0), 0);
    StorePokemonInDaycare(&party[0], &daycare->mons[1]);

    daycare->mons[0].steps = growth[15] - growth[5];
    HorizonSave_SetDaycareCredit(1, 31);
    gSpecialVar_0x8004 = 0;
    EXPECT_EQ(TakePokemonFromDaycare(), SPECIES_CATERPIE);
    EXPECT_EQ(GetMonData(&party[0], MON_DATA_LEVEL), 15);
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
    {
        EXPECT_EQ(GetMonData(&party[0], MON_DATA_MOVE1 + i), moves[i]);
        EXPECT_EQ(GetMonData(&party[0], MON_DATA_PP1 + i), i == 2 ? depletedPP : GetMovePP(moves[i]));
    }
    EXPECT_EQ(HorizonSave_GetDaycareCredit(0), 31);
    EXPECT_EQ(HorizonSave_GetDaycareCredit(1), 0);
    EXPECT_EQ(GetBoxMonData(&daycare->mons[0].mon, MON_DATA_SPECIES), SPECIES_PIKACHU);
    // The overworld task normally runs after the withdrawal conversation closes.
    ResetTasks();
}

static void RunMenuFrame(u16 newKeys, u16 heldKeys)
{
    VBlankIntrWait();
    gMain.newKeys = gMain.newKeysRaw = newKeys;
    gMain.heldKeys = gMain.heldKeysRaw = heldKeys;
    gMain.callback2();
}

TEST("Horizon rules: queued Day Care evolution consumes its item only on success")
{
    bool8 cancel;
    PARAMETRIZE_LABEL("%s", "cancel") { cancel = TRUE; }
    PARAMETRIZE_LABEL("%s", "evolve") { cancel = FALSE; }

    struct DayCare *daycare = &gSaveBlock1Ptr->daycare;
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    const enum Item item = ITEM_OVAL_STONE;
    const enum Move moves[MAX_MON_MOVES] = {MOVE_POUND, MOVE_COPYCAT, MOVE_TAIL_WHIP, MOVE_PROTECT};

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    ResetPaletteFade();
    RtcInitLocalTimeOffset(12, 0);
    ZeroPlayerPartyMons();
    CreateMon(mon, SPECIES_HAPPINY, 5, 1, OTID_STRUCT_RANDOM_NO_SHINY);
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(mon, moves[i], i);
    SetMonData(mon, MON_DATA_HELD_ITEM, &item);
    memset(daycare, 0, sizeof(*daycare));
    StorePokemonInDaycare(mon, &daycare->mons[0]);
    ScriptContext_Stop();
    LockPlayerFieldControls();
    gSpecialVar_0x8004 = 0;
    EXPECT_EQ(TakePokemonFromDaycare(), SPECIES_HAPPINY);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HELD_ITEM), item);

    RunTasks();
    EXPECT_EQ(gMain.callback2, CB2_TestRunner);
    UnlockPlayerFieldControls();
    SetVBlankCallback(TransferPlttBuffer);
    gSpecialVar_Result = EVO_EVENT_IMPOSSIBLE;
    RunTasks();
    EXPECT(gMain.callback2 != CB2_TestRunner);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HELD_ITEM), item);

    for (u32 frame = 0; frame < 1800 && gMain.callback2 != gCB2_AfterEvolution; frame++)
        RunMenuFrame(B_BUTTON, cancel ? B_BUTTON : 0);
    EXPECT_EQ(gMain.callback2, gCB2_AfterEvolution);
    EXPECT_EQ(gSpecialVar_Result == EVO_EVENT_INTERRUPTED, cancel);
    EXPECT_EQ(GetMonData(mon, MON_DATA_SPECIES), cancel ? SPECIES_HAPPINY : SPECIES_CHANSEY);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HELD_ITEM), cancel ? item : ITEM_NONE);
    if (cancel)
    {
        for (u8 i = 0; i < MAX_MON_MOVES; i++)
            EXPECT_EQ(GetMonData(mon, MON_DATA_MOVE1 + i), moves[i]);
    }
    SetMainCallback2(CB2_TestRunner);
    SetVBlankCallback(NULL);
    SetHBlankCallback(NULL);
    UnlockPlayerFieldControls();
    gFieldCallback2 = NULL;
}

static bool8 RelearnerOffersMove(struct Pokemon *mon, enum MoveRelearnerStates state, enum Move move)
{
    u16 moves[MAX_RELEARNER_MOVES];
    u32 count = Test_GetRelearnerMoves(&mon->box, state, moves);
    for (u32 i = 0; i < count; i++)
    {
        if (moves[i] == move)
            return TRUE;
    }
    return FALSE;
}

TEST("Horizon rules: Day Care egg reminder skips moves from the level-up list")
{
    struct Pokemon mon;
    CreateMon(&mon, SPECIES_SANDSHREW, 13, 1, OTID_STRUCT_RANDOM_NO_SHINY);
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
    {
        if (GetMonData(&mon, MON_DATA_MOVE1 + i) == MOVE_RAPID_SPIN)
            SetMonMoveSlot(&mon, MOVE_NONE, i);
    }
    EXPECT(RelearnerOffersMove(&mon, MOVE_RELEARNER_LEVEL_UP_MOVES, MOVE_RAPID_SPIN));
    EXPECT(RelearnerOffersMove(&mon, MOVE_RELEARNER_EGG_MOVES, MOVE_RAPID_SPIN));
    EXPECT(!RelearnerOffersMove(&mon, MOVE_RELEARNER_DAYCARE_EGG_MOVES, MOVE_RAPID_SPIN));
    EXPECT(RelearnerOffersMove(&mon, MOVE_RELEARNER_DAYCARE_EGG_MOVES, MOVE_FLAIL));
}

TEST("Horizon rules: party sharing requires the saved toggle and item ownership")
{
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    ZeroPlayerPartyMons();
    ClearBag();
    EXPECT(!HorizonRules_IsExpShareActive());
    EXPECT(AddBagItem(ITEM_EXP_SHARE, 1));
    EXPECT(!HorizonRules_IsExpShareActive());
    HorizonSave_SetExpShareEnabled(TRUE);
    EXPECT(HorizonRules_IsExpShareActive());
    EXPECT(RemoveBagItem(ITEM_EXP_SHARE, 1));
    EXPECT(!HorizonRules_IsExpShareActive());
    EXPECT(HorizonSave_GetExpShareEnabled());
}

WILD_BATTLE_TEST("Horizon rules: battle EXP gives full credit and half to the rest of the party")
{
    bool8 sharing;
    PARAMETRIZE { sharing = FALSE; }
    PARAMETRIZE { sharing = TRUE; }

    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
        HorizonSave_SetExpShareEnabled(TRUE);
        PLAYER(SPECIES_PIKACHU) { Level(6); }
        PLAYER(SPECIES_PIKACHU) { Level(6); Item(sharing ? ITEM_EXP_SHARE : ITEM_NONE); }
        OPPONENT(SPECIES_CATERPIE) { Level(6); HP(1); }
    } WHEN {
        TURN { MOVE(player, MOVE_SCRATCH); }
    } THEN {
        u32 start = gExperienceTables[gSpeciesInfo[SPECIES_PIKACHU].growthRate][6];
        u32 base = gSpeciesInfo[SPECIES_CATERPIE].expYield * 6 / 7;
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_EXP), start + base);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_EXP), start + (sharing ? base / 2 : 0));
    }
}

AI_MULTI_BATTLE_TEST("Horizon rules: only the player's switches earn full participant EXP")
{
    bool8 sharing;
    PARAMETRIZE { sharing = FALSE; }
    PARAMETRIZE { sharing = TRUE; }

    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
        GIVE_PLAYER_ITEM(ITEM_EXP_SHARE, 1);
        HorizonSave_SetExpShareEnabled(sharing);
        PLAYER(SPECIES_PIKACHU) { Level(6); }
        PLAYER(SPECIES_PIKACHU) { Level(6); } // Slot 1 belongs to the partner's switch, not this Pikachu.
        PLAYER(SPECIES_PIKACHU) { Level(6); }
        PARTNER(SPECIES_WOBBUFFET);
        PARTNER(SPECIES_WOBBUFFET);
        OPPONENT_A(SPECIES_CATERPIE) { Level(6); HP(1); }
        OPPONENT_B(SPECIES_CATERPIE) { Level(6); }
    } WHEN {
        TURN { SWITCH(playerLeft, 2); SWITCH(playerRight, 1); }
        TURN { MOVE(playerLeft, MOVE_SCRATCH, target: opponentLeft); }
    } THEN {
        u32 start = gExperienceTables[gSpeciesInfo[SPECIES_PIKACHU].growthRate][6];
        u32 base = gSpeciesInfo[SPECIES_CATERPIE].expYield * 6 / 7;
        EXPECT_EQ(gBattlerPartyIndexes[B_BATTLER_2], 1);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_EXP), start + base * 3 / 2);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][2], MON_DATA_EXP), start + base * 3 / 2);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_EXP), start + (sharing ? (base / 2) * 3 / 2 : 0));
    }
}

static void SetPikachuOneExpFromLevelFive(struct Pokemon *mon)
{
    u32 exp = gExperienceTables[gSpeciesInfo[SPECIES_PIKACHU].growthRate][5] - 1;
    SetMonData(mon, MON_DATA_EXP, &exp);
}

AI_MULTI_BATTLE_TEST("Horizon rules: level-up leaves the AI partner at the same party index untouched")
{
    bool8 switched;
    PARAMETRIZE_LABEL("%s", "active player") { switched = FALSE; }
    PARAMETRIZE_LABEL("%s", "benched player") { switched = TRUE; }

    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        PLAYER(SPECIES_PIKACHU) { Level(4); Moves(MOVE_SCRATCH, MOVE_SPLASH); }
        SetPikachuOneExpFromLevelFive(&PLAYER_PARTY[0]);
        PLAYER(SPECIES_PICHU) { Level(6); Moves(MOVE_SCRATCH); }
        PARTNER(SPECIES_WOBBUFFET) { Level(30); HP(37); Item(ITEM_CHOICE_BAND); Moves(MOVE_SPLASH); }
        OPPONENT_A(SPECIES_CATERPIE) { Level(6); HP(1); Moves(MOVE_SPLASH); }
        OPPONENT_B(SPECIES_CATERPIE) { Level(6); Moves(MOVE_SPLASH); }
    } WHEN {
        TURN {
            MOVE(playerRight, MOVE_SPLASH);
            if (switched)
                SWITCH(playerLeft, 1);
            else
                MOVE(playerLeft, MOVE_SPLASH);
        }
        TURN {
            MOVE(playerRight, MOVE_SPLASH);
            MOVE(playerLeft, MOVE_SCRATCH, target: opponentLeft);
        }
    } SCENE {
        if (switched)
        {
            NOT ANIMATION(ANIM_TYPE_SPECIAL, B_ANIM_LVL_UP);
        }
        else
        {
            NOT ANIMATION(ANIM_TYPE_SPECIAL, B_ANIM_LVL_UP, playerRight);
            ANIMATION(ANIM_TYPE_SPECIAL, B_ANIM_LVL_UP, playerLeft);
        }
    } THEN {
        const struct BattlePokemon *partner = &gBattleMons[B_BATTLER_2];
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
        EXPECT_EQ(gBattleTypeFlags & (BATTLE_TYPE_INGAME_PARTNER | BATTLE_TYPE_MULTI),
                  BATTLE_TYPE_INGAME_PARTNER | BATTLE_TYPE_MULTI);
        EXPECT_EQ(GetBattlerTrainer(B_BATTLER_2), B_TRAINER_PARTNER);
        EXPECT_EQ(gBattlerPartyIndexes[B_BATTLER_2], 0);
        EXPECT_EQ(gBattlerPartyIndexes[B_BATTLER_0], switched ? 1 : 0);
        EXPECT_EQ(GetMonData(mon, MON_DATA_LEVEL), 5);
        EXPECT_EQ(GetMonData(mon, MON_DATA_MOVE3), MOVE_TAIL_WHIP);
        if (!switched)
        {
            EXPECT_EQ(playerLeft->level, 5);
            EXPECT_EQ(playerLeft->moves[2], MOVE_TAIL_WHIP);
            EXPECT_EQ(playerLeft->pp[2], GetMovePP(MOVE_TAIL_WHIP));
            EXPECT_EQ(gBattleSpritesDataPtr->battleBars[B_BATTLER_0].maxValue, playerLeft->maxHP);
        }
        EXPECT_EQ(partner->species, SPECIES_WOBBUFFET);
        EXPECT_EQ(partner->level, 30);
        EXPECT_EQ(partner->hp, 37);
        EXPECT_EQ(gBattleSpritesDataPtr->battleBars[B_BATTLER_2].oldValue, 37);
        EXPECT_EQ(gBattleSpritesDataPtr->battleBars[B_BATTLER_2].maxValue, partner->maxHP);
        EXPECT_EQ(gBattleStruct->choicedMove[B_BATTLER_2], MOVE_SPLASH);
        for (u32 i = 0; i < MAX_MON_MOVES; i++)
        {
            EXPECT_EQ(partner->moves[i], GetMonData(&PARTNER_PARTY[0], MON_DATA_MOVE1 + i));
            // Splash is used once each turn. Level-up must leave all other PP alone.
            EXPECT_EQ(partner->pp[i], GetMonData(&PARTNER_PARTY[0], MON_DATA_PP1 + i) - (i == 0 ? 2 : 0));
        }
    }
}

AI_DOUBLE_BATTLE_TEST("Horizon rules: the right player battler levels up and learns a move")
{
    GIVEN {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        PLAYER(SPECIES_PICHU) { Level(6); Moves(MOVE_SPLASH); }
        PLAYER(SPECIES_PIKACHU) { Level(4); Moves(MOVE_SCRATCH); }
        SetPikachuOneExpFromLevelFive(&PLAYER_PARTY[1]);
        OPPONENT(SPECIES_CATERPIE) { Level(6); HP(1); Moves(MOVE_SPLASH); }
        OPPONENT(SPECIES_CATERPIE) { Level(6); Moves(MOVE_SPLASH); }
    } WHEN {
        TURN { MOVE(playerLeft, MOVE_SPLASH); MOVE(playerRight, MOVE_SCRATCH, target: opponentLeft); }
    } SCENE {
        ANIMATION(ANIM_TYPE_SPECIAL, B_ANIM_LVL_UP, playerRight);
    } THEN {
        EXPECT_EQ(GetBattlerTrainer(B_BATTLER_2), B_TRAINER_PLAYER);
        EXPECT_EQ(gBattlerPartyIndexes[B_BATTLER_2], 1);
        EXPECT_EQ(playerRight->level, 5);
        EXPECT_EQ(playerRight->moves[1], MOVE_TAIL_WHIP);
        EXPECT_EQ(playerRight->pp[1], GetMovePP(MOVE_TAIL_WHIP));
        EXPECT_EQ(gBattleSpritesDataPtr->battleBars[B_BATTLER_2].maxValue, playerRight->maxHP);
    }
}

TEST("Horizon rules: an owned TM survives two teachings and a cancellation")
{
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    const enum Move moves[MAX_MON_MOVES] = {MOVE_TACKLE, MOVE_GROWL, MOVE_THUNDER_WAVE, MOVE_QUICK_ATTACK};

    ZeroPlayerPartyMons();
    ClearBag();
    gSpecialVar_ItemId = ITEM_TM_PROTECT;
    gItemUseCB = ItemUseCB_TMHM;
    EXPECT(AddBagItem(ITEM_TM_PROTECT, 1));

    for (u8 i = 0; i < 3; i++)
    {
        bool8 cancel = i == 2;
        bool8 sawReplacementPrompt = FALSE;
        CreateMon(&party[0], SPECIES_PIKACHU, 5, i, OTID_STRUCT_RANDOM_NO_SHINY);
        for (u8 j = 0; j < MAX_MON_MOVES; j++)
            SetMonMoveSlot(&party[0], cancel ? moves[j] : MOVE_NONE, j);
        CalculatePlayerPartyCount();

        Test_OpenPartyMenuForTM(CB2_TestRunner);
        for (u32 frame = 0; frame < 900 && gMain.callback2 != CB2_TestRunner; frame++)
        {
            bool32 replacementPrompt = Test_IsTMReplacementPrompt();
            sawReplacementPrompt |= replacementPrompt;
            RunMenuFrame(cancel && replacementPrompt ? B_BUTTON : A_BUTTON, 0);
        }
        EXPECT_EQ(gMain.callback2, CB2_TestRunner);
        EXPECT_EQ(sawReplacementPrompt, cancel);
        EXPECT_EQ(MonKnowsMove(&party[0], MOVE_PROTECT), !cancel);
        EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_TM_PROTECT), 1);
    }
}

TEST("Horizon rules: profile removes gimmick activation")
{
    // Expansion's config/test.h enables Primal forms for its own fixtures.
    for (u8 gimmick = GIMMICK_NONE + 1; gimmick < GIMMICKS_COUNT; gimmick++)
    {
        EXPECT(!CanActivateGimmick(B_BATTLER_0, gimmick));
        EXPECT(!CanActivateGimmick(B_BATTLER_1, gimmick));
        EXPECT(gGimmicksInfo[gimmick].ActivateGimmick == NULL);
    }
}

SINGLE_BATTLE_TEST("Horizon rules: Gen-IV Steel resists Ghost and Dark")
{
    enum Move move;

    PARAMETRIZE { move = MOVE_SHADOW_BALL; }
    PARAMETRIZE { move = MOVE_DARK_PULSE; }

    GIVEN {
        PLAYER(SPECIES_PIKACHU);
        OPPONENT(SPECIES_REGISTEEL);
    } WHEN {
        TURN { MOVE(player, move); }
    } SCENE {
        MESSAGE("It's not very effective…");
    }
}

#else
// The host fixture gives the shared gate the pinned species IDs and a mock Dex lookup.
#include <assert.h>
#define HORIZON_GBA_TEST_SPECIES
#include "horizon_gba_rules.h"

enum
{
    SPECIES_NONE = 0,
    SPECIES_PIKACHU = 25,
    SPECIES_DIALGA_ORIGIN = 1069,
    SPECIES_PALKIA_ORIGIN = 1070,
    SPECIES_ARCEUS_FAIRY = 1089,
    SPECIES_PIKACHU_STARTER = 1487,
    SPECIES_EEVEE_STARTER = 1488,
};

static u16 GetNationalDexForGate(u16 species)
{
    switch (species)
    {
    case SPECIES_PIKACHU_STARTER: return 25;
    case SPECIES_EEVEE_STARTER: return 133;
    case SPECIES_DIALGA_ORIGIN: return 483;
    case SPECIES_PALKIA_ORIGIN: return 484;
    case SPECIES_ARCEUS_FAIRY: return 493;
    default: return species;
    }
}

#include "../../engine/gba/horizon_gba_rules.c"

#ifdef NDEBUG
#error Host assertions must be enabled
#endif

static void TestTargets(void)
{
    const u8 badges[] = {0, 1, 8, 16, 24, 32};
    const u8 targets[] = {5, 9, 37, 47, 53, 57};
    for (u32 b = 0; b <= 32; b++)
    {
        u32 i = 1;
        while (b > badges[i])
            i++;
        u32 earned = targets[i - 1] + (targets[i] - targets[i - 1])
                   * (b - badges[i - 1]) / (badges[i] - badges[i - 1]);
        for (u32 q = 0; q <= 3; q++)
        {
            u32 target = q == 3 ? 78 : earned + q * 2;
            assert(HorizonRules_Target(b, q) == target);
            assert(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_REGULAR, 0, 3) == target - 3);
            for (bool8 prospective = 0; prospective <= 1; prospective++)
            {
                u32 gymBadges = b + (prospective && b < 32);
                u32 ace = HorizonRules_Target(gymBadges, q) + 3;
                if (ace > 60)
                    ace = 60;
                assert(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_GYM, prospective, 0) == ace);
                assert(HorizonRules_OpponentLevel(b, q, HORIZON_OPPONENT_GYM, prospective, 3) == ace - 3);
            }
        }
    }
    assert(HorizonRules_Target(33, 0) == HORIZON_RULES_INVALID);
    assert(HorizonRules_Target(0, 4) == HORIZON_RULES_INVALID);
    assert(HorizonRules_OpponentLevel(32, 3, HORIZON_OPPONENT_RED, 0, 0) == 80);
    assert(HorizonRules_OpponentLevel(32, 3, HORIZON_OPPONENT_ELITE, 0, 0) == 85);
    assert(HorizonRules_OpponentLevel(32, 3, HORIZON_OPPONENT_CHAMPION, 0, 0) == 89);
    assert(HorizonRules_OpponentLevel(32, 3, HORIZON_OPPONENT_BOSS, 0, 0) == 80);
    for (u32 offset = 0; offset <= 10; offset++)
        assert(HorizonRules_OpponentLevel(32, 3, HORIZON_OPPONENT_WORLD, 0, offset) == 90 - offset);
}

static void TestExp(const u32 *growth)
{
    assert(HorizonRules_BaseExp(25, 1, 1, 1, 1, 2) == 93);
    assert(HorizonRules_BaseExp(25, 0, 1, 1, 1, 2) == 45);
    assert(HorizonRules_BaseExp(25, 0, 0, 1, 1, 2) == 0);
    for (u32 level = 20; level <= 52; level++)
    {
        u32 exp = growth[level + 1] - 1;
        for (u32 raw = 1; raw < 2600; raw += 37)
        {
            u32 budget = raw * 12;
            u32 award = 0;
            u32 at = level;
            while (at < 100)
            {
                int gap = (int)at - 40;
                u32 cost = gap <= -15 ? 4 : gap <= -5 ? 6 : gap < 0 ? 8
                         : gap < 4 ? 12 : gap < 8 ? 24 : 48;
                if (budget < cost)
                    break;
                budget -= cost;
                award++;
                if (exp + award == growth[at + 1])
                    at++;
            }
            assert(HorizonRules_BattleGain(exp, level, 40, raw, growth, 1, 0) == (award ? award : 1));
        }
    }
    assert(HorizonRules_BattleGain(growth[100] - 20, 99, 78, 1234, growth, 1, 0) == 20);
    assert(HorizonRules_BattleGain(growth[100], 100, 78, 1234, growth, 1, 0) == 0);
    assert(HorizonRules_BattleGain(growth[20], 20, 78, 1234, growth, 0, 0) == 0);
    assert(HorizonRules_BattleGain(growth[20], 20, 78, 1234, growth, 1, 1) == 0);
}

static void TestDaycare(const u32 *growth)
{
    const u8 badges[] = {0, 0, 16, 24, 32};
    const u8 periods[] = {0, 200, 120, 80, 50};
    for (u8 i = 0; i < sizeof(badges); i++)
    {
        u32 credit = 0;
        u32 period = HorizonRules_DaycarePeriod(badges[i], i == 1);
        assert(period == periods[i]);
        u32 exp = growth[4] + 3;
        if (period)
        {
            for (u32 step = 1; step < period; step++)
                assert(HorizonRules_DaycareGain(exp, 4, 5, period, &credit, growth) == 0);
            assert(HorizonRules_DaycareGain(exp, 4, 5, period, &credit, growth) == growth[5] - exp);
        }
        else
        {
            assert(HorizonRules_DaycareGain(exp, 4, 5, period, &credit, growth) == 1);
        }
        assert(credit == 0);
        credit = 7;
        assert(HorizonRules_DaycareGain(growth[5], 5, 5, period, &credit, growth) == 1);
        assert(credit == 0);
    }
    u32 credit = 110;
    assert(HorizonRules_DaycareGain(growth[4], 4, 5, 80, &credit, growth) == growth[5] - growth[4]);
    assert(credit == 0);

    u8 phase = 0;
    for (u32 step = 1; step <= 768; step++)
        assert(HorizonRules_NextBreedingPhase(&phase) == (step % 256 == 0));

    const struct HorizonPickupKey queued[] = {{3, 1, 17}, {1, 4, 6}, {1, 4, 6}, {0, 7, 11}};
    const struct HorizonPickupKey party[] = {{0, 1, 17}, {1, 4, 6}, {2, 7, 12}, {3, 4, 6}};
    assert(HorizonRules_PickupMask(queued, 4, party, 4) == 3);
}

int main(void)
{
    u32 growth[101];
    for (u32 level = 0; level <= 100; level++)
        growth[level] = level * 100;
    TestTargets();
    TestExp(growth);
    TestDaycare(growth);

    assert(HorizonRules_GetTrainerRoster(66)->aceRoost);
    assert(HorizonRules_GetTrainerRoster(66)->teams[4].nationalDex[4] == 18);
    assert(HorizonRules_GetTrainerRoster(23)->teams[2].nationalDex[3] == 0);
    assert(!HorizonRules_GetTrainerRoster(1));
    for (u8 b = 0; b <= 32; b++)
        assert(HorizonRules_TrainerTier(b) == (b >= 4) + (b >= 8) + (b >= 16) + (b >= 24));

    assert(HorizonRules_IsAllowedSpecies(1));
    assert(HorizonRules_IsAllowedSpecies(493));
    assert(!HorizonRules_IsAllowedSpecies(494));
    assert(!HorizonRules_IsAllowedSpecies(SPECIES_NONE));
    assert(!HorizonRules_IsAllowedSpecies(SPECIES_PIKACHU_STARTER));
    assert(!HorizonRules_IsAllowedSpecies(SPECIES_EEVEE_STARTER));
    assert(!HorizonRules_IsAllowedSpecies(SPECIES_DIALGA_ORIGIN));
    assert(!HorizonRules_IsAllowedSpecies(SPECIES_PALKIA_ORIGIN));
    assert(!HorizonRules_IsAllowedSpecies(SPECIES_ARCEUS_FAIRY));
    return 0;
}
#endif
