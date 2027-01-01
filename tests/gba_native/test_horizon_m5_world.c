#include "global.h"

#ifdef HORIZON_M5_WORLD
#include "agb_flash.h"
#include "clock.h"
#include "rtc.h"
#include "random.h"
#include "constants/region_map_sections.h"
#include "battle.h"
#include "battle_pyramid.h"
#include "battle_setup.h"
#include "constants/battle_ai.h"
#include "constants/battle_partner.h"
#include "constants/battle_frontier.h"
#include "constants/event_objects.h"
#include "constants/heal_locations.h"
#include "constants/hold_effects.h"
#include "constants/layouts.h"
#include "constants/maps.h"
#include "constants/opponents.h"
#include "constants/songs.h"
#include "data.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "fieldmap.h"
#include "horizon_gba_entry.h"
#include "horizon_gba_field_actions.h"
#include "horizon_gba_m2b.h"
#include "horizon_gba_m3.h"
#include "horizon_gba_kanto_story.h"
#include "gba/flash_internal.h"
#include "horizon_gba_m4.h"
#include "horizon_gba_m5.h"
#include "horizon_gba_save.h"
#include "horizon_gba_world.h"
#include "item.h"
#include "load_save.h"
#include "m4a.h"
#include "menu.h"
#include "move.h"
#include "new_game.h"
#include "overworld.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "region_map.h"
#include "save.h"
#include "sprite.h"
#include "string_util.h"
#include "task.h"
#include "test/test.h"
#include "text.h"
#include "window.h"
#include "heal_location.h"
#include "constants/game_stat.h"
#include "constants/flags.h"
#include "constants/vars.h"
#include "constants/metatile_behaviors.h"
#include "constants/pokedex.h"
#include "credits.h"
#include "horizon_gba_sinnoh_story.h"
#include "main.h"
#include "main_menu.h"
#include "pokedex.h"
#include "trainer_card.h"
#include "tv.h"
#include "wild_encounter.h"

void Test_CreateNPCTrainerParty(struct Pokemon *party, u16 trainerNum);

static void StartWorldFixture(void)
{
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    HorizonM5_AbortOrLoseBracket();
}

u16 HorizonM5_PrepareLegendaryBattle(void);

static void JournalBadges(u8 region, u8 count)
{
    for (u8 i = 0; i < count; i++)
        HorizonSave_GrantBadge(region, i);
}

static void JournalStep(u8 landmark, const u8 *next)
{
    struct HorizonJournalHint hint = ResolveJournalHint(landmark);
    EXPECT_EQ(StringCompare(hint.next, next), 0);
    EXPECT(GetStringWidth(FONT_SMALL, hint.next, 0) <= 218);
    EXPECT(GetStringWidth(FONT_SMALL, hint.status, 0)
           + GetStringWidth(FONT_SMALL, COMPOUND_STRING("START: BACK"), 0) + 4 <= 218);
}

TEST("Horizon journal reads the home pass and local pier, including guest returns")
{
    const u8 home = HORIZON_REGION_JOHTO;
    const u8 target = HORIZON_REGION_SINNOH;
    HorizonSave_InitNewGame(home);
    EXPECT(HorizonEntry_InitFresh());
    EXPECT(HorizonEntry_Arrive(HorizonEntry_RegionalDestination(home)));
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_JOHTO_NEW_BARK_TOWN),
                                               .mapNum = MAP_NUM(MAP_JOHTO_NEW_BARK_TOWN)};
    JournalBadges(home, 3);
    JournalStep(target, COMPOUND_STRING("Next: Collect 4 badges."));
    JournalBadges(home, 4);
    HorizonSave_SetFlag(target, HORIZON_ENTRY_PASS, TRUE);
    JournalStep(target, COMPOUND_STRING("Next: See Prof. Elm in New Bark Town."));
    EXPECT(HorizonM3_GrantPass(home));
    JournalStep(target, COMPOUND_STRING("Next: Visit Olivine Harbor."));
    EXPECT(!HorizonEntry_HasDiscoveredPier(home));
    EXPECT(HorizonEntry_DiscoverPier(HORIZON_MAP_JOHTO_OLIVINE_HARBOR));
    JournalStep(target, COMPOUND_STRING("Next: Take the ferry at the port."));
    EXPECT(HorizonEntry_Arrive(HorizonEntry_RegionalDestination(HORIZON_REGION_KANTO)));
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_PALLET_TOWN),
                                               .mapNum = MAP_NUM(MAP_PALLET_TOWN)};
    JournalStep(target, COMPOUND_STRING("Next: Return home via the guest house."));
    JournalStep(home, COMPOUND_STRING("Next: Return home via the guest house."));
    JournalStep(HORIZON_REGION_KANTO, COMPOUND_STRING("Next: Visit Prof. Oak's lab in Pallet Town."));
}

TEST("Horizon journal distinguishes Silver, the Egg, gym gates and the Dragon shrine")
{
    const u8 region = HORIZON_REGION_JOHTO;
    HorizonSave_InitNewGame(region);
    JournalStep(region, COMPOUND_STRING("Next: Choose a partner at Elm's lab."));
    HorizonSave_SetFlag(region, HORIZON_ENTRY_STARTER, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: See Mr. Pokémon on Route 30."));
    FlagSet(FLAG_SYS_POKEDEX_GET);
    HorizonSave_SetFlag(region, HORIZON_M2B_FLAG_MYSTERY_EGG, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Return through Cherrygrove City."));
    HorizonSave_SetTrainerDefeated(region, TRAINER_SILVER, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Take the Egg to Elm."));
    HorizonSave_SetFlag(region, HORIZON_ENTRY_PROLOGUE, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Get Flash atop Sprout Tower."));
    HorizonSave_SetFlag(region, HORIZON_M2B_FLAG_FLASH, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Falkner in Violet City."));
    JournalBadges(region, 3);
    JournalStep(region, COMPOUND_STRING("Next: Get the bottle at the flower shop."));
    JournalBadges(region, 4);
    JournalStep(region, COMPOUND_STRING("Next: Get Surf in the Dance Theater."));
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_AMPHY, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Get Surf in the Dance Theater."));
    HorizonSave_GrantFieldAction(HORIZON_ACTION_SURF);
    JournalStep(region, COMPOUND_STRING("Next: Get medicine in Cianwood City."));
    JournalBadges(region, 6);
    JournalStep(region, COMPOUND_STRING("Next: Investigate the Lake of Rage."));
    for (u8 flag = HORIZON_M4_FLAG_RAGE; flag <= HORIZON_M4_FLAG_ARIANA; flag++)
        HorizonSave_SetFlag(region, flag, TRUE);
    FlagSet(FLAG_HIDE_HORIZON_ELECTRODE_4);
    JournalStep(region, COMPOUND_STRING("Next: Free the remaining Electrode."));
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_SIGNAL, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Pryce in Mahogany Town."));
    JournalBadges(region, 7);
    JournalStep(region, COMPOUND_STRING("Next: Free Goldenrod Radio Tower."));
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_ROCKET_CLIMAX, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Clair in Blackthorn City."));
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_CLAIR, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Visit the shrine in Dragon's Den."));
    JournalBadges(region, 8);
    JournalStep(region, COMPOUND_STRING("Next: Win the Indigo League."));
}

TEST("Horizon journal respects Johto Surf, medicine and Gym progress after visiting Amphy")
{
    const u8 region = HORIZON_REGION_JOHTO;
    HorizonSave_InitNewGame(region);
    JournalBadges(region, 4);
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_AMPHY, TRUE);
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_SURF, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Get medicine in Cianwood City."));
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_SURF, FALSE);
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_POTION, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Take it to Amphy in the lighthouse."));
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_POTION, FALSE);
    JournalBadges(region, 5);
    JournalStep(region, COMPOUND_STRING("Next: Get medicine in Cianwood City."));
    HorizonSave_SetFlag(region, HORIZON_M4_FLAG_JASMINE, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Jasmine in Olivine City."));
}

TEST("Horizon journal handles both Rocket episodes and skips optional travel")
{
    const u8 region = HORIZON_REGION_KANTO;
    StartWorldFixture();
    JournalBadges(region, 2);
    JournalStep(region, COMPOUND_STRING("Next: Get Cut on the S.S. Aqua."));
    HorizonSave_GrantFieldAction(HORIZON_ACTION_CUT);
    JournalStep(region, COMPOUND_STRING("Next: Find both Gym switches."));
    HorizonSave_SetFlag(region, HORIZON_KANTO_SURGE_SWITCH, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Lt. Surge in Vermilion City."));
    JournalBadges(region, 4);
    JournalStep(region, COMPOUND_STRING("Next: Face Janine at Fuchsia Gym."));
    JournalBadges(region, 5);
    JournalStep(region, COMPOUND_STRING("Next: Explore Mt. Moon."));
    HorizonSave_SetFlag(region, HORIZON_KANTO_POSTER, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Find the Lift Key in the hideout."));
    HorizonSave_SetFlag(region, HORIZON_KANTO_THEFT, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Search the Cerulean Gym pool."));
    HorizonSave_SetFlag(region, HORIZON_KANTO_PART, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Return to the Power Plant."));
    HorizonSave_SetFlag(region, HORIZON_KANTO_EXPANSION, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Wake Snorlax on Route 11."));
    HorizonSave_SetFlag(region, HORIZON_KANTO_SNORLAX, TRUE);
    HorizonSave_SetFlag(region, HORIZON_KANTO_CARD_KEY, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Free Silph Co. in Saffron City."));
    HorizonSave_SetFlag(region, HORIZON_KANTO_SILPH, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Sabrina in Saffron City."));
    JournalBadges(region, 6);
    EXPECT_EQ(StringCompare(ResolveJournalHint(region).status, COMPOUND_STRING("Status: Seafoam Islands")), 0);
    JournalStep(region, COMPOUND_STRING("Next: Face Blaine at Seafoam Islands."));
    JournalBadges(region, 8);
    JournalStep(region, COMPOUND_STRING("Next: Win the Indigo League."));
}

TEST("Horizon journal counts local Hoenn badges and follows the Sootopolis crisis")
{
    const u8 region = HORIZON_REGION_HOENN;
    StartWorldFixture();
    JournalStep(region, COMPOUND_STRING("Next: Leave the moving truck."));
    HorizonSave_SetFlag(region, HORIZON_ENTRY_TRUCK_FINISHED, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Help Prof. Birch on Route 101."));
    JournalBadges(region, 1);
    FlagSet(FLAG_RECOVERED_DEVON_GOODS);
    JournalStep(region, COMPOUND_STRING("Next: Return to Devon in Rustboro City."));
    FlagSet(FLAG_DELIVERED_DEVON_GOODS);
    JournalBadges(HORIZON_REGION_KANTO, 4);
    JournalStep(region, COMPOUND_STRING("Next: Face Brawly at Dewford Gym."));
    JournalBadges(region, 4);
    JournalStep(region, COMPOUND_STRING("Next: See Norman in Petalburg City."));
    JournalBadges(region, 7);
    VarSet(VAR_SOOTOPOLIS_CITY_STATE, 0);
    FlagSet(FLAG_DEFEATED_MAGMA_SPACE_CENTER);
    HorizonSave_GrantFieldAction(HORIZON_ACTION_DIVE);
    JournalStep(region, COMPOUND_STRING("Next: Dive on Route 128 to Seafloor Cavern."));
    VarSet(VAR_SOOTOPOLIS_CITY_STATE, 1);
    JournalStep(region, COMPOUND_STRING("Next: Visit the Cave of Origin in Sootopolis."));
    FlagSet(FLAG_WALLACE_GOES_TO_SKY_PILLAR);
    VarSet(VAR_SOOTOPOLIS_CITY_STATE, 4);
    JournalStep(region, COMPOUND_STRING("Next: Climb Sky Pillar on Route 131."));
    VarSet(VAR_SOOTOPOLIS_CITY_STATE, 5);
    JournalStep(region, COMPOUND_STRING("Next: See the leaders in Sootopolis City."));
    VarSet(VAR_SOOTOPOLIS_CITY_STATE, 6);
    JournalStep(region, COMPOUND_STRING("Next: Face Juan in Sootopolis City."));
    JournalBadges(region, 8);
    JournalStep(region, COMPOUND_STRING("Next: Win the League in Ever Grande City."));
}

TEST("Horizon journal follows Sinnoh receipts through the mural, HQ, boulders and Hall")
{
    const u8 region = HORIZON_REGION_SINNOH;
    StartWorldFixture();
    HorizonSave_SetFlag(HORIZON_REGION_HOENN, 233, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Watch TV in Twinleaf Town."));
    JournalBadges(region, 1);
    JournalStep(region, COMPOUND_STRING("Next: Help Rowan in Jubilife City."));
    JournalBadges(region, 5);
    for (u8 i = 138; i <= 144; i++)
        HorizonSave_SetFlag(region, i, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Study the mural in Celestic Town."));
    HorizonSave_SetFlag(region, 146, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Cyrus in the ruins."));
    HorizonSave_SetFlag(region, 145, TRUE);
    JournalBadges(region, 7);
    HorizonSave_SetFlag(region, 150, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Get the key at Veilstone Warehouse."));
    for (u8 i = 151; i <= 159; i++)
        HorizonSave_SetFlag(region, i, TRUE);
    HorizonSave_SetFlag(region, 201, TRUE);
    HorizonSave_SetFlag(region, 174, TRUE);
    HorizonSave_SetFlag(region, 175, TRUE);
    for (u8 mask = 0; mask < 8; mask++)
    {
        for (u8 i = 0; i < 3; i++)
            HorizonSave_SetFlag(region, 192+i, (mask & (1 << i)) != 0);
        if (mask != 7)
            JournalStep(region, COMPOUND_STRING("Next: Move all three boulders."));
    }
    JournalStep(region, COMPOUND_STRING("Next: Face Cyrus in the Distortion World."));
    HorizonSave_SetFlag(region, 197, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: See Cynthia at Sendoff Spring."));
    HorizonSave_SetFlag(region, 198, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: See Rowan in Sandgem Town."));
    HorizonSave_SetFlag(region, 199, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Face Volkner in Sunyshore City."));
    JournalBadges(region, 8);
    VarSet(SINNOH_LEAGUE_VAR, SINNOH_HALL_PENDING);
    JournalStep(region, COMPOUND_STRING("Next: Enter the Hall of Fame."));
    HorizonSave_SetFlag(region, 203, TRUE);
    JournalStep(region, COMPOUND_STRING("Next: Check the World Stadium."));
}

TEST("Horizon journal separates Indigo eligibility from Mt. Silver and World qualification")
{
    const u8 league = HORIZON_M5_LANDMARK_INDIGO;
    const u8 stadium = HORIZON_M5_LANDMARK_STADIUM;
    StartWorldFixture();
    JournalBadges(HORIZON_REGION_JOHTO, 4);
    JournalBadges(HORIZON_REGION_KANTO, 4);
    JournalStep(league, COMPOUND_STRING("Next: Earn 8 badges in Johto or Kanto."));
    JournalBadges(HORIZON_REGION_KANTO, 8);
    JournalStep(league, COMPOUND_STRING("Next: Win the Indigo League."));
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
    JournalStep(league, COMPOUND_STRING("Next: Finish the Johto Gyms."));
    JournalBadges(HORIZON_REGION_JOHTO, 8);
    JournalStep(league, COMPOUND_STRING("Next: Take Route 28 to Mt. Silver."));
    EXPECT_EQ(StringCompare(ResolveJournalHint(stadium).status, COMPOUND_STRING("0 seals · Card: A {RIGHT_ARROW} SELECT")), 0);
    JournalStep(stadium, COMPOUND_STRING("Red on Mt. Silver, Hoenn & Sinnoh Leagues"));
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_RED);
    JournalStep(stadium, COMPOUND_STRING("Next: Hoenn / Sinnoh."));
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_SINNOH);
    JournalStep(stadium, COMPOUND_STRING("Next: Win the Hoenn League."));
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN);
    JournalStep(stadium, COMPOUND_STRING("Next: See a League Envoy at a port."));
    for (u8 round = 1; round <= 4; round++)
    {
        VarSet(VAR_HORIZON_WORLD_STATE, round);
        JournalStep(stadium, COMPOUND_STRING("Next: Battle in the Stadium."));
    }
    VarSet(VAR_HORIZON_WORLD_STATE, HORIZON_M5_HALL_PENDING);
    JournalStep(stadium, COMPOUND_STRING("Next: Enter the Hall of Champions."));
    HorizonM5_AbortOrLoseBracket();
    HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, TRUE);
    JournalStep(stadium, COMPOUND_STRING("Next: Claim your prize at the Stadium."));
    EXPECT(HorizonM5_MarkFirstRewardClaimed());
    JournalStep(stadium, COMPOUND_STRING("Next: Defend your title at the Stadium."));
}

TEST("Horizon journal uses the career guide names for earned seals")
{
    StartWorldFixture();
    JournalBadges(HORIZON_REGION_HOENN, 8);
    JournalBadges(HORIZON_REGION_SINNOH, 8);
    for (u8 seal = 0; seal < HORIZON_QUALIFICATION_COUNT; seal++)
        EXPECT(HorizonSave_GrantQualification(seal));
    EXPECT_EQ(StringCompare(ResolveJournalHint(HORIZON_M5_LANDMARK_INDIGO).status, COMPOUND_STRING("Status: Red Seal")), 0);
    EXPECT_EQ(StringCompare(ResolveJournalHint(HORIZON_REGION_HOENN).status, COMPOUND_STRING("Status: Emerald Seal")), 0);
    EXPECT_EQ(StringCompare(ResolveJournalHint(HORIZON_REGION_SINNOH).status, COMPOUND_STRING("Status: Platinum Seal")), 0);
}

TEST("Horizon journal omits every completed seal and prioritizes active title defenses")
{
    static const u8 *const missing[] =
    {
        NULL,
        COMPOUND_STRING("Next: Beat Red on Mt. Silver."),
        COMPOUND_STRING("Next: Win the Hoenn League."),
        COMPOUND_STRING("Next: Red / Hoenn."),
        COMPOUND_STRING("Next: Win the Sinnoh League."),
        COMPOUND_STRING("Next: Red / Sinnoh."),
        COMPOUND_STRING("Next: Hoenn / Sinnoh."),
        COMPOUND_STRING("Red on Mt. Silver, Hoenn & Sinnoh Leagues"),
    };
    static const u8 *const states[] =
    {
        COMPOUND_STRING("Status: TITLES "),
        COMPOUND_STRING("Status: Round 1"),
        COMPOUND_STRING("Status: Round 2"),
        COMPOUND_STRING("Status: Round 3"),
        COMPOUND_STRING("Status: Final"),
        COMPOUND_STRING("Status: Final won"),
    };
    for (u8 mask = 0; mask <= 7; mask++)
    {
        StartWorldFixture();
        for (u8 i = 0; i < 3; i++)
            if (mask & (1 << i))
                HorizonSave_GrantQualification(i);
        HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, TRUE);
        EXPECT(HorizonM5_MarkFirstRewardClaimed());
        for (u8 i = 0; i < 8; i++)
            HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_TITLE_COUNT_FIRST_BIT + i, TRUE);
        for (u8 state = 0; state < ARRAY_COUNT(states); state++)
        {
            VarSet(VAR_HORIZON_WORLD_STATE, state);
            if (mask == 7)
            {
                struct HorizonJournalHint hint = ResolveJournalHint(HORIZON_M5_LANDMARK_STADIUM);
                EXPECT_EQ(StringCompare(hint.status, states[state]), 0);
                EXPECT_EQ(HorizonM5_GetTitleCount(), 255);
            }
            else
                JournalStep(HORIZON_M5_LANDMARK_STADIUM, missing[7 ^ mask]);
        }
    }
}

TEST("Horizon journal queries leave the entire HZSV, native flags, vars and RNG unchanged")
{
    u8 save[1024], flags[NUM_FLAG_BYTES];
    u16 vars[VARS_COUNT];
    StartWorldFixture();
    EXPECT(HorizonEntry_InitFresh());
    JournalBadges(HORIZON_REGION_KANTO, 5);
    EXPECT(HorizonM3_GrantPass(HORIZON_REGION_KANTO));
    memcpy(save, gSaveBlock1Ptr->horizonSave, sizeof(save));
    memcpy(flags, gSaveBlock1Ptr->flags, sizeof(flags));
    memcpy(vars, gSaveBlock1Ptr->vars, sizeof(vars));
    // Exclude asynchronous draws by the frame interrupt while checking
    // both RNG streams across repeated calls to the pure resolver.
    u16 ime = REG_IME;
    REG_IME = 0;
    rng_value_t first = gRngValue;
    rng_value_t second = gRng2Value;
    for (u8 i = 0; i < 100; i++)
        for (u8 landmark = 0; landmark < HORIZON_M5_LANDMARK_COUNT; landmark++)
        {
            struct HorizonJournalHint hint = ResolveJournalHint(landmark);
            EXPECT(hint.status == ResolveJournalHint(landmark).status);
            EXPECT(hint.next == ResolveJournalHint(landmark).next);
        }
    rng_value_t afterFirst = gRngValue;
    rng_value_t afterSecond = gRng2Value;
    REG_IME = ime;
    EXPECT_EQ(memcmp(save, gSaveBlock1Ptr->horizonSave, sizeof(save)), 0);
    EXPECT_EQ(memcmp(flags, gSaveBlock1Ptr->flags, sizeof(flags)), 0);
    EXPECT_EQ(memcmp(vars, gSaveBlock1Ptr->vars, sizeof(vars)), 0);
    EXPECT_EQ(memcmp(&first, &afterFirst, sizeof(first)), 0);
    EXPECT_EQ(memcmp(&second, &afterSecond, sizeof(second)), 0);
}

TEST("Horizon early Beasts and the Birth Island preview ignore difficulty changes")
{
    static const u16 beasts[] = {SPECIES_ENTEI, SPECIES_RAIKOU, SPECIES_SUICUNE};
    for (u8 mode = 0; mode < 4; mode++)
    {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        EXPECT(HorizonSave_SetDifficulty(mode));
        for (u8 badge = 0; badge < 3; badge++)
            EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, badge));
        gSpecialVar_0x8005 = 28;
        gSpecialVar_0x8006 = 5;
        gSpecialVar_0x8007 = 50;
        for (u8 i = 0; i < ARRAY_COUNT(beasts); i++)
        {
            gSpecialVar_0x8004 = beasts[i];
            EXPECT_EQ(HorizonM5_PrepareLegendaryBattle(), 28);
        }
        for (u8 badge = 3; badge < 8; badge++)
            EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, badge));
        EXPECT_EQ(HorizonM5_PrepareLegendaryBattle(), 42);
        for (u8 badge = 0; badge < 4; badge++)
            EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, badge));
        EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN));
        gSpecialVar_0x8004 = SPECIES_DEOXYS;
        gSpecialVar_0x8005 = 52;
        gSpecialVar_0x8006 = 6;
        gSpecialVar_0x8007 = 70;
        EXPECT_EQ(HorizonM5_MythicalLevel(), 52);
        EXPECT_EQ(HorizonM5_PrepareMythicalBattle(), 52);
        EXPECT_EQ(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_LEVEL), 52);
    }
}

static bool32 BossKnows(struct Pokemon *mon, enum Move move)
{
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
        if (GetMonData(mon, MON_DATA_MOVE1 + i) == move && GetMonData(mon, MON_DATA_PP1 + i))
            return TRUE;
    return FALSE;
}

static void CheckBossParty(u16 id)
{
    struct Pokemon party[PARTY_SIZE] = {0};
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    if (GetTrainerBattleType(id) == TRAINER_BATTLE_TYPE_DOUBLES)
        gBattleTypeFlags |= BATTLE_TYPE_DOUBLE;
    Test_CreateNPCTrainerParty(party, id);
    const struct HorizonTrainerTeam *team = HorizonRules_GetTrainerTeam(id);
    u8 size = team ? team->size : GetTrainerPartySizeFromId(id);
    EXPECT_GT(size, 0);
    for (u8 i = 0; i < size; i++)
    {
        u16 species = GetMonData(&party[i], MON_DATA_SPECIES);
        EXPECT(HorizonRules_IsAllowedSpecies(species));
        bool32 attack = FALSE;
        for (u8 j = 0; j < MAX_MON_MOVES; j++)
        {
            enum Move move = GetMonData(&party[i], MON_DATA_MOVE1 + j);
            if (move == MOVE_NONE)
                continue;
            EXPECT_GT(GetMonData(&party[i], MON_DATA_PP1 + j), 0);
            for (u8 k = 0; k < j; k++)
                EXPECT_NE(GetMonData(&party[i], MON_DATA_MOVE1 + k), move);
            if (GetMovePower(move) > 1 && GetMoveCategory(move) != DAMAGE_CATEGORY_STATUS
                && move != MOVE_EXPLOSION && move != MOVE_SELF_DESTRUCT && move != MOVE_DREAM_EATER
                && move != MOVE_SNORE && move != MOVE_FAKE_OUT && move != MOVE_LAST_RESORT
                && move != MOVE_SPIT_UP && move != MOVE_FLING && move != MOVE_NATURAL_GIFT
                && move != MOVE_FOCUS_PUNCH && move != MOVE_SUCKER_PUNCH)
                attack = TRUE;
        }
        if (!attack)
            Test_ExitWithResult(TEST_RESULT_FAIL, __LINE__, "No attack: trainer %d species %d level %d",
                                id, species, GetMonData(&party[i], MON_DATA_LEVEL));
        if (id == TRAINER_STEVEN)
            for (u8 j = 0; j < MAX_MON_MOVES; j++)
                EXPECT_EQ(GetMonData(&party[i], MON_DATA_MOVE1 + j), GetTrainerStructFromId(id)->party[i].moves[j]);
    }

    struct Pokemon *ace = &party[size - 1];
    u16 species = GetMonData(ace, MON_DATA_SPECIES);
    for (u8 i = 0; i + 1 < size; i++)
        EXPECT_LT(GetMonData(&party[i], MON_DATA_LEVEL), GetMonData(ace, MON_DATA_LEVEL));
    if (id >= TRAINER_HORIZON_KANTO_BROCK_REMATCH && id <= TRAINER_HORIZON_KANTO_BLUE_REMATCH)
        id = TRAINER_HORIZON_KANTO_BROCK + id - TRAINER_HORIZON_KANTO_BROCK_REMATCH;
    if (id >= TRAINER_HORIZON_JOHTO_FALKNER_REMATCH && id <= TRAINER_HORIZON_JOHTO_CLAIR_REMATCH)
        id = id == TRAINER_HORIZON_JOHTO_FALKNER_REMATCH ? TRAINER_FALKNER
            : TRAINER_BUGSY + id - TRAINER_HORIZON_JOHTO_BUGSY_REMATCH;
    if (id >= TRAINER_ROXANNE_2 && id <= TRAINER_JUAN_5)
        id = TRAINER_ROXANNE_1 + (id - TRAINER_ROXANNE_2) / 4;

    switch (id)
    {
    case TRAINER_FALKNER:
        EXPECT(species == SPECIES_PIDGEOTTO || species == SPECIES_PIDGEOT);
        EXPECT(BossKnows(ace, MOVE_ROOST));
        break;
    case TRAINER_BUGSY: EXPECT(BossKnows(ace, MOVE_U_TURN)); break;
    case TRAINER_WHITNEY: EXPECT(BossKnows(ace, MOVE_ROLLOUT)); break;
    case TRAINER_MORTY: EXPECT(species == SPECIES_GENGAR && BossKnows(ace, MOVE_SHADOW_BALL)); break;
    case TRAINER_CHUCK: EXPECT(species == SPECIES_POLIWRATH && BossKnows(ace, MOVE_DYNAMIC_PUNCH)); break;
    case TRAINER_HORIZON_JASMINE: EXPECT(species == SPECIES_STEELIX && BossKnows(ace, MOVE_IRON_TAIL)); break;
    case TRAINER_PRYCE:
        EXPECT(species == SPECIES_PILOSWINE || species == SPECIES_MAMOSWINE);
        EXPECT(BossKnows(ace, MOVE_ICE_BEAM));
        break;
    case TRAINER_CLAIR: EXPECT(species == SPECIES_KINGDRA && BossKnows(ace, MOVE_DRAGON_PULSE)); break;
    case TRAINER_HORIZON_KANTO_BROCK: EXPECT(BossKnows(ace, MOVE_ROCK_TOMB)); break;
    case TRAINER_HORIZON_KANTO_MISTY:
        EXPECT_EQ(species, SPECIES_STARMIE);
        EXPECT(BossKnows(ace, MOVE_WATER_PULSE) || BossKnows(ace, MOVE_SURF));
        break;
    case TRAINER_HORIZON_KANTO_LT_SURGE:
        EXPECT_EQ(species, SPECIES_RAICHU);
        EXPECT(BossKnows(ace, MOVE_SHOCK_WAVE) || BossKnows(ace, MOVE_THUNDERBOLT));
        break;
    case TRAINER_HORIZON_KANTO_ERIKA: EXPECT(species == SPECIES_VILEPLUME && BossKnows(ace, MOVE_GIGA_DRAIN)); break;
    case TRAINER_HORIZON_KANTO_JANINE: EXPECT(BossKnows(ace, MOVE_SLUDGE_BOMB)); break;
    case TRAINER_HORIZON_KANTO_SABRINA: EXPECT(species == SPECIES_ALAKAZAM && BossKnows(ace, MOVE_PSYCHIC)); break;
    case TRAINER_HORIZON_KANTO_BLAINE: EXPECT(species == SPECIES_ARCANINE && BossKnows(ace, MOVE_FLAMETHROWER)); break;
    case TRAINER_HORIZON_KANTO_BLUE:
        EXPECT((species == SPECIES_ARCANINE && BossKnows(ace, MOVE_FLAMETHROWER))
            || (species == SPECIES_PIDGEOT && BossKnows(ace, MOVE_AERIAL_ACE)));
        break;
    case TRAINER_ROXANNE_1: EXPECT(BossKnows(ace, MOVE_ROCK_TOMB)); break;
    case TRAINER_BRAWLY_1: EXPECT(BossKnows(ace, MOVE_BULK_UP)); break;
    case TRAINER_WATTSON_1:
        EXPECT(species == SPECIES_MAGNETON || species == SPECIES_MANECTRIC);
        EXPECT(BossKnows(ace, MOVE_SHOCK_WAVE) || BossKnows(ace, MOVE_THUNDERBOLT));
        break;
    case TRAINER_FLANNERY_1: EXPECT(BossKnows(ace, MOVE_OVERHEAT)); break;
    case TRAINER_NORMAN_1: EXPECT(BossKnows(ace, MOVE_FACADE)); break;
    case TRAINER_WINONA_1: EXPECT(BossKnows(ace, MOVE_AERIAL_ACE)); break;
    case TRAINER_TATE_AND_LIZA_1: EXPECT(BossKnows(ace, MOVE_PSYCHIC)); break;
    case TRAINER_JUAN_1: EXPECT(BossKnows(ace, MOVE_WATER_PULSE) || BossKnows(ace, MOVE_SURF)); break;
    case TRAINER_HORIZON_SINNOH_ROARK: EXPECT(BossKnows(ace, MOVE_ROCK_SLIDE)); break;
    case TRAINER_HORIZON_SINNOH_GARDENIA: EXPECT(BossKnows(ace, MOVE_GRASS_KNOT)); break;
    case TRAINER_HORIZON_SINNOH_FANTINA: EXPECT(BossKnows(ace, MOVE_SHADOW_BALL)); break;
    case TRAINER_HORIZON_SINNOH_MAYLENE: EXPECT(BossKnows(ace, MOVE_DRAIN_PUNCH)); break;
    case TRAINER_HORIZON_SINNOH_WAKE: EXPECT(BossKnows(ace, MOVE_BRINE)); break;
    case TRAINER_HORIZON_SINNOH_BYRON: EXPECT(BossKnows(ace, MOVE_FLASH_CANNON)); break;
    case TRAINER_HORIZON_SINNOH_CANDICE: EXPECT(BossKnows(ace, MOVE_AVALANCHE)); break;
    case TRAINER_HORIZON_SINNOH_VOLKNER: EXPECT(BossKnows(ace, MOVE_THUNDERBOLT)); break;
    case TRAINER_ARCHER: EXPECT_EQ(species, SPECIES_HOUNDOOM); break;
    case TRAINER_KOGA: EXPECT_EQ(species, SPECIES_CROBAT); break;
    case TRAINER_BRUNO: EXPECT_EQ(species, SPECIES_MACHAMP); break;
    case TRAINER_LANCE: EXPECT(species == SPECIES_DRAGONITE && BossKnows(ace, MOVE_OUTRAGE)); break;
    case TRAINER_HORIZON_KANTO_RED:
        EXPECT_EQ(size, 6);
        EXPECT_EQ(species, SPECIES_PIKACHU);
        EXPECT_EQ(GetMonData(ace, MON_DATA_HELD_ITEM), ITEM_LIGHT_BALL);
        EXPECT(BossKnows(ace, MOVE_VOLT_TACKLE) && BossKnows(ace, MOVE_THUNDERBOLT));
        break;
    case TRAINER_HORIZON_SINNOH_CYRUS_DISTORTION:
        EXPECT_EQ(size, 5);
        EXPECT_EQ(species, SPECIES_WEAVILE);
        EXPECT_EQ(GetMonData(&party[3], MON_DATA_SPECIES), SPECIES_CROBAT);
        break;
    case TRAINER_HORIZON_SINNOH_BERTHA: EXPECT_EQ(species, SPECIES_RHYPERIOR); break;
    case TRAINER_HORIZON_SINNOH_FLINT: EXPECT_EQ(species, SPECIES_MAGMORTAR); break;
    case TRAINER_HORIZON_SINNOH_LUCIAN: EXPECT_EQ(species, SPECIES_GALLADE); break;
    case TRAINER_HORIZON_SINNOH_CYNTHIA:
        EXPECT_EQ(species, SPECIES_GARCHOMP);
        EXPECT(BossKnows(ace, MOVE_EARTHQUAKE) && BossKnows(ace, MOVE_DRAGON_CLAW));
        break;
    }
}

TEST("Horizon M16.4: Platinum tutors use the National number of alternate forms")
{
    EXPECT(CanLearnTeachableMove(SPECIES_GIRATINA_ORIGIN, MOVE_AIR_CUTTER));
    EXPECT(CanLearnTeachableMove(SPECIES_SHAYMIN_SKY, MOVE_SYNTHESIS));
    EXPECT(CanLearnTeachableMove(SPECIES_ROTOM_HEAT, MOVE_MUD_SLAP));
    EXPECT(CanLearnTeachableMove(SPECIES_DEOXYS_SPEED, MOVE_MUD_SLAP));
}

TEST("Horizon M16.4: adoption gates preserve the regional starter choice")
{
    StartWorldFixture();
    EXPECT(HorizonEntry_InitFresh());
    FlagClear(FLAG_SYS_GAME_CLEAR);
    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
    {
        gSpecialVar_0x8004 = region;
        HorizonSave_SetFlag(region, HORIZON_ENTRY_CHOICE_HIGH, TRUE);
        EXPECT_EQ(HorizonM5_GraduateChoice(), 0);
        if (region == HORIZON_REGION_KANTO || region == HORIZON_REGION_JOHTO)
        {
            HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, FALSE);
            for (u8 badge = 0; badge < 7; badge++)
                HorizonSave_GrantBadge(region, badge);
            HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
            EXPECT_EQ(HorizonM5_GraduateChoice(), 0);
            HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, FALSE);
            HorizonSave_GrantBadge(region, 7);
            EXPECT_EQ(HorizonM5_GraduateChoice(), 0);
            HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
        }
        else if (region == HORIZON_REGION_HOENN)
            FlagSet(FLAG_SYS_GAME_CLEAR);
        else
            HorizonSave_SetFlag(region, 203, TRUE);
        EXPECT_EQ(HorizonM5_GraduateChoice(), 2);
        EXPECT_EQ(HorizonEntry_GetChoice(region), 2);
    }
}

TEST("Horizon M16.3: unset Sinnoh choice and reliable machine fallback")
{
    struct TrainerMon mon = {0};
    StartWorldFixture();
    EXPECT(HorizonEntry_InitFresh());
    EXPECT_EQ(HorizonEntry_GetChoice(HORIZON_REGION_SINNOH), 0);
    HorizonRules_PreparePartner(&mon, TRAINER_PARTNER(PARTNER_HORIZON_BARRY), 0, 1);
    EXPECT_EQ(mon.species, SPECIES_INFERNAPE);
    HorizonRules_PreparePartner(&mon, TRAINER_PARTNER(PARTNER_HORIZON_ASSISTANT), 0, 1);
    EXPECT_EQ(mon.species, SPECIES_PIPLUP);
    struct Pokemon chansey = {0};
    CreateMon(&chansey, SPECIES_CHANSEY, 25, 1, OTID_STRUCT_PLAYER_ID);
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(&chansey, i ? MOVE_NONE : MOVE_GROWL, i);
    HorizonRules_FinishBossMoves(&chansey, TRAINER_MATT, FALSE);
    EXPECT(BossKnows(&chansey, MOVE_FACADE));
    EXPECT_GT(GetMovePower(MOVE_FACADE), 1);
}

TEST("Horizon M16.2: scaled boss parties retain attacks and signatures at every badge and qualification count")
{
    static const u16 ranges[][2] = {
        {TRAINER_SIDNEY, TRAINER_JUAN_1}, {TRAINER_ROXANNE_2, TRAINER_JUAN_5},
        {TRAINER_SILVER, TRAINER_FALKNER}, {TRAINER_HORIZON_BARRY, TRAINER_HORIZON_KANTO_RED},
        {TRAINER_HORIZON_KANTO_BROCK_REMATCH, TRAINER_HORIZON_KANTO_BLUE_REMATCH},
        {TRAINER_HORIZON_SINNOH_ROARK, TRAINER_HORIZON_SINNOH_JUPITER_SPEAR},
        {TRAINER_HORIZON_JOHTO_SILVER_AZALEA, TRAINER_HORIZON_JOHTO_CLAIR_REMATCH},
        {TRAINER_HORIZON_KANTO_SILVER_CAPE, TRAINER_HORIZON_KANTO_SILVER_ROAD},
        {TRAINER_WALLY_VR_1, TRAINER_MAY_ROUTE_119_TORCHIC}, {TRAINER_WALLY_MAUVILLE, TRAINER_MAY_LILYCOVE_TORCHIC},
        {TRAINER_BRENDAN_RUSTBORO_TREECKO, TRAINER_BRENDAN_RUSTBORO_MUDKIP},
        {TRAINER_BRENDAN_RUSTBORO_TORCHIC, TRAINER_MAXIE_MT_CHIMNEY},
        {TRAINER_MAY_RUSTBORO_TREECKO, TRAINER_MAY_RUSTBORO_TORCHIC},
    };
    static const u16 gyms[][8] = {
        {TRAINER_FALKNER, TRAINER_BUGSY, TRAINER_WHITNEY, TRAINER_MORTY,
         TRAINER_CHUCK, TRAINER_HORIZON_JASMINE, TRAINER_PRYCE, TRAINER_CLAIR},
        {881, 882, 883, 884, 885, 886, 887, 888},
        {265, 266, 267, 268, 269, 270, 271, 272},
        {1904, 1905, 1906, 1907, 1908, 1909, 1910, 1911},
    };
    u8 badges = 0, qualifications = 0;
    for (u8 n = 0; n <= 32; n++)
        for (u8 q = 0; q <= 3; q++)
            PARAMETRIZE_LABEL("%d badges, %d qualifications", n, q) { badges = n; qualifications = q; }
    StartWorldFixture();
    EXPECT(HorizonEntry_InitFresh());
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_ARRIVED, TRUE));
    EXPECT(HorizonEntry_Choose(HORIZON_REGION_KANTO, 1));
    for (u8 b = 0; b < badges; b++)
        HorizonSave_GrantBadge(b / 8, b % 8);
    for (u8 q = 0; q < qualifications; q++)
        HorizonSave_GrantQualification(q);
    EXPECT_EQ(HorizonSave_GetQualificationCount(), qualifications);
    for (u8 range = 0; range < ARRAY_COUNT(ranges); range++)
        for (u16 id = ranges[range][0]; id <= ranges[range][1]; id++)
            CheckBossParty(id);
    CheckBossParty(TRAINER_WALLACE);
    CheckBossParty(TRAINER_STEVEN);
    CheckBossParty(TRAINER_ARCHIE);
    CheckBossParty(TRAINER_MAXIE_MOSSDEEP);
    CheckBossParty(TRAINER_MATT);
    CheckBossParty(TRAINER_SHELLY_WEATHER_INSTITUTE);
    CheckBossParty(TRAINER_SHELLY_SEAFLOOR_CAVERN);
    CheckBossParty(TRAINER_TABITHA_MOSSDEEP);
    CheckBossParty(TRAINER_TABITHA_MT_CHIMNEY);
    CheckBossParty(TRAINER_TABITHA_MAGMA_HIDEOUT);

    // Flip ownership of each local badge without changing the total. The
    // prospective and rematch levels can differ within one composition tier.
    if (badges > 0 && badges < 32)
    {
        for (u8 b = 0; b < 32; b++)
        {
            u8 remove = b < badges ? b : 0;
            u8 grant = b < badges ? 31 : b;
            EXPECT(HorizonSave_ClearBadge(remove / 8, remove % 8));
            EXPECT(HorizonSave_GrantBadge(grant / 8, grant % 8));
            CheckBossParty(gyms[b / 8][b % 8]);
            EXPECT(HorizonSave_ClearBadge(grant / 8, grant % 8));
            EXPECT(HorizonSave_GrantBadge(remove / 8, remove % 8));
        }
    }
}

TEST("Horizon title options without Continue never touch HZSV and apply only once")
{
    static const u8 statuses[] = {SAVE_STATUS_EMPTY, SAVE_STATUS_CORRUPT, SAVE_STATUS_NO_FLASH,
                                  SAVE_STATUS_HORIZON_UNSUPPORTED_VERSION};
    u8 before[sizeof(gSaveBlock1Ptr->horizonSave)];
    NewGameInitData();
    FlagSet(FLAG_RECEIVED_EXP_SHARE);
    HorizonSave_SetDifficulty(HORIZON_DIFFICULTY_HARD);
    memcpy(before, gSaveBlock1Ptr->horizonSave, sizeof(before));
    gMain.savedCallback = CB2_ReinitMainMenu;
    EXPECT(HorizonM5_CanOpenCareerOptions());
    for (u8 i = 0; i < ARRAY_COUNT(statuses); i++)
    {
        gSaveFileStatus = statuses[i];
        HorizonM5_ResetTitleCareerOptions();
        EXPECT_EQ(HorizonM5_GetOptionDifficulty(), HORIZON_DIFFICULTY_NORMAL);
        EXPECT(!HorizonM5_GetOptionFollowerHidden());
        EXPECT(!HorizonM5_CanToggleOptionExpShare());
        HorizonM5_SetOptionExpShare(TRUE);
        HorizonM5_SetOptionDifficulty(HORIZON_DIFFICULTY_EXPERT);
        HorizonM5_SetOptionFollowerHidden(TRUE);
        EXPECT_EQ(HorizonM5_GetOptionDifficulty(), HORIZON_DIFFICULTY_EXPERT);
        EXPECT(HorizonM5_GetOptionFollowerHidden());
        EXPECT_EQ(memcmp(before, gSaveBlock1Ptr->horizonSave, sizeof(before)), 0);
    }
    gSaveFileStatus = SAVE_STATUS_EMPTY;
    NewGameInitData();
    EXPECT_EQ(HorizonSave_GetDifficulty(), HORIZON_DIFFICULTY_EXPERT);
    EXPECT(HorizonSave_GetFollowerHidden());
    EXPECT(!HorizonSave_GetExpShareEnabled());
    EXPECT(!HorizonRules_HasExpShare());
    NewGameInitData();
    EXPECT_EQ(HorizonSave_GetDifficulty(), HORIZON_DIFFICULTY_NORMAL);
    EXPECT(!HorizonSave_GetFollowerHidden());
}

TEST("Horizon title options update Continue and its CRC for either usable slot status")
{
    static const u8 statuses[] = {SAVE_STATUS_OK, SAVE_STATUS_ERROR};
    for (u8 i = 0; i < ARRAY_COUNT(statuses); i++)
    {
        NewGameInitData();
        gMain.savedCallback = CB2_ReinitMainMenu;
        gSaveFileStatus = statuses[i];
        HorizonM5_SetOptionExpShare(TRUE);
        EXPECT(!HorizonSave_GetExpShareEnabled());
        FlagSet(FLAG_RECEIVED_EXP_SHARE);
        EXPECT(HorizonM5_CanToggleOptionExpShare());
        HorizonM5_SetOptionDifficulty(HORIZON_DIFFICULTY_HARD);
        HorizonM5_SetOptionFollowerHidden(TRUE);
        HorizonM5_SetOptionExpShare(TRUE);
        HorizonM5_ResumeCareer();
        EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
        EXPECT_EQ(HorizonSave_GetDifficulty(), HORIZON_DIFFICULTY_HARD);
        EXPECT(HorizonSave_GetFollowerHidden());
        EXPECT(HorizonRules_IsExpShareActive());
        NewGameInitData();
        EXPECT_EQ(HorizonSave_GetDifficulty(), HORIZON_DIFFICULTY_NORMAL);
        EXPECT(!HorizonSave_GetFollowerHidden());
        EXPECT(!HorizonSave_GetExpShareEnabled());
    }
}

TEST("Horizon New Game inherits only individually edited title options and never Exp Share")
{
    gMain.savedCallback = CB2_InitMainMenu;
    EXPECT(HorizonM5_CanOpenCareerOptions());
    gSaveFileStatus = SAVE_STATUS_OK;
    for (u8 edits = 0; edits < 4; edits++)
    {
        NewGameInitData();
        FlagSet(FLAG_RECEIVED_EXP_SHARE);
        HorizonSave_SetDifficulty(HORIZON_DIFFICULTY_HARD);
        HorizonSave_SetFollowerHidden(TRUE);
        EXPECT_EQ(HorizonM5_GetOptionDifficulty(), HORIZON_DIFFICULTY_HARD);
        EXPECT(HorizonM5_GetOptionFollowerHidden());
        if (edits & 1)
            HorizonM5_SetOptionDifficulty(HORIZON_DIFFICULTY_EXPERT);
        if (edits & 2)
        {
            HorizonM5_SetOptionFollowerHidden(FALSE);
            HorizonM5_SetOptionFollowerHidden(TRUE);
        }
        if (edits)
            HorizonM5_SetOptionExpShare(TRUE);
        EXPECT_EQ(HorizonM5_GetOptionExpShare(), edits != 0);
        NewGameInitData();
        EXPECT_EQ(HorizonSave_GetDifficulty(), edits & 1 ? HORIZON_DIFFICULTY_EXPERT : HORIZON_DIFFICULTY_NORMAL);
        EXPECT_EQ(HorizonSave_GetFollowerHidden(), (edits & 2) != 0);
        EXPECT(!HorizonSave_GetExpShareEnabled());
        EXPECT(!HorizonM5_CanToggleOptionExpShare());
    }
}

TEST("Horizon field options work before the first save without staging title edits")
{
    NewGameInitData();
    gMain.savedCallback = NULL;
    EXPECT(!HorizonM5_CanOpenCareerOptions());
    gMain.savedCallback = CB2_ReturnToFieldWithOpenMenu;
    gSaveFileStatus = SAVE_STATUS_EMPTY;
    EXPECT(HorizonM5_CanOpenCareerOptions());
    FlagSet(FLAG_RECEIVED_EXP_SHARE);
    HorizonM5_SetOptionDifficulty(HORIZON_DIFFICULTY_HARD);
    HorizonM5_SetOptionFollowerHidden(TRUE);
    HorizonM5_SetOptionExpShare(TRUE);
    EXPECT_EQ(HorizonM5_GetOptionDifficulty(), HORIZON_DIFFICULTY_HARD);
    EXPECT(HorizonM5_GetOptionFollowerHidden());
    EXPECT(HorizonRules_IsExpShareActive());
    NewGameInitData();
    EXPECT_EQ(HorizonSave_GetDifficulty(), HORIZON_DIFFICULTY_NORMAL);
    EXPECT(!HorizonSave_GetFollowerHidden());
    EXPECT(!HorizonSave_GetExpShareEnabled());
}

TEST("Horizon M16.1: Continue distinguishes a pending shoe handoff from a legacy Johto starter")
{
    NewGameInitData();
    EXPECT(FlagGet(FLAG_SYS_CLOCK_SET));
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    EXPECT(HorizonEntry_InitFresh());
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_ARRIVED, TRUE));
    FlagClear(FLAG_SYS_B_DASH);
    FlagClear(FLAG_SYS_CLOCK_SET);
    VarSet(VAR_DAYS, 0x7FFF);
    HorizonM5_ResumeCareer();
    EXPECT(FlagGet(FLAG_SYS_CLOCK_SET));
    EXPECT_EQ(VarGet(VAR_DAYS), (u16)gLocalTime.days);
    EXPECT(!FlagGet(FLAG_SYS_B_DASH));
    gSpecialVar_0x8004 = 1;
    EXPECT(HorizonM2b_GiveStarter());
    EXPECT_EQ(gSpecialVar_0x8006, MON_GIVEN_TO_PARTY);
    EXPECT(!FlagGet(FLAG_SYS_B_DASH));
    HorizonM5_ResumeCareer();
    EXPECT(!FlagGet(FLAG_SYS_B_DASH));
    EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 0));
    HorizonM5_ResumeCareer();
    EXPECT(!FlagGet(FLAG_SYS_B_DASH));
    EXPECT(HorizonSave_ClearBadge(HORIZON_REGION_JOHTO, 0));
    VarSet(VAR_HORIZON_SHOES_HANDOFF, FALSE); // A pre-handoff Johto save.
    gSaveBlock2Ptr->lastBerryTreeUpdate.days = 123;
    HorizonM5_ResumeCareer();
    EXPECT(FlagGet(FLAG_SYS_B_DASH));
    EXPECT_EQ(gSaveBlock2Ptr->lastBerryTreeUpdate.days, 123);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_ROUTE104), MAP_NUM(MAP_ROUTE104));
    gSaveBlock2Ptr->lastBerryTreeUpdate.days = gLocalTime.days + 2;
    VarSet(VAR_DAYS, gLocalTime.days + 2);
    DoTimeBasedEvents();
    EXPECT_EQ(gSaveBlock2Ptr->lastBerryTreeUpdate.days, gLocalTime.days);
    EXPECT_EQ(VarGet(VAR_DAYS), (u16)gLocalTime.days);
}

TEST("Horizon M16.1: gift receipts survive transfers, held items and optional Exp. Share")
{
    static const u16 gifts[][2] = {
        {ITEM_OLD_ROD, FLAG_RECEIVED_OLD_ROD}, {ITEM_GOOD_ROD, FLAG_RECEIVED_GOOD_ROD},
        {ITEM_SUPER_ROD, FLAG_RECEIVED_SUPER_ROD}, {ITEM_EXP_SHARE, FLAG_RECEIVED_EXP_SHARE},
        {ITEM_AMULET_COIN, FLAG_GIFT_KANTO_AMULET_COIN}, {ITEM_CLEANSE_TAG, FLAG_GIFT_JOHTO_CLEANSE_TAG},
        {ITEM_SOOTHE_BELL, FLAG_GIFT_SINNOH_SOOTHE_BELL},
    };
    NewGameInitData();
    StartWorldFixture();
    HorizonSave_SetExpShareEnabled(TRUE);
    for (u32 i = 0; i < ARRAY_COUNT(gifts); i++)
    {
        u16 item = gSpecialVar_0x8004 = gifts[i][0];
        u16 receipt = gSpecialVar_0x8005 = gifts[i][1];
        EXPECT(!HorizonM5_HasSharedGift());
        FlagSet(receipt);
        EXPECT(HorizonM5_HasSharedGift());
        FlagClear(receipt);
        EXPECT(AddBagItem(item, 1));
        EXPECT(HorizonM5_HasSharedGift());
        EXPECT(RemoveBagItem(item, 1));
        EXPECT(!HorizonM5_HasSharedGift());
        EXPECT(AddPCItem(item, 1));
        EXPECT(HorizonM5_HasSharedGift());
    }
    EXPECT(HorizonSave_GetExpShareEnabled());
    NewGameInitData();
    CreateMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_MARILL, 10, 1, OTID_STRUCT_PLAYER_ID);
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    gSpecialVar_0x8004 = ITEM_EXP_SHARE;
    gSpecialVar_0x8005 = FLAG_RECEIVED_EXP_SHARE;
    SetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HELD_ITEM, &gSpecialVar_0x8004);
    EXPECT(HorizonM5_HasSharedGift());
    EXPECT(!HorizonM5_CanReceiveJohtoShare());
    for (u8 i = 0; i < 4; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
    EXPECT(HorizonM5_CanReceiveJohtoShare());
}

TEST("Horizon M18.4: every regional, department and stadium purchase has a positive half-price resale")
{
    static const u16 stock[] = {
        ITEM_ANTIDOTE, ITEM_AWAKENING, ITEM_BIG_MUSHROOM, ITEM_BIG_PEARL, ITEM_BLACK_SLUDGE, ITEM_BURN_HEAL,
        ITEM_CALCIUM, ITEM_CARBOS, ITEM_CHARCOAL, ITEM_CHERI_BERRY, ITEM_CHOICE_BAND, ITEM_CHOICE_SCARF,
        ITEM_CHOICE_SPECS, ITEM_DAMP_ROCK, ITEM_DAWN_STONE, ITEM_DEEP_SEA_SCALE, ITEM_DEEP_SEA_TOOTH,
        ITEM_DIRE_HIT, ITEM_DIVE_BALL, ITEM_DRAGON_SCALE, ITEM_DUBIOUS_DISC, ITEM_DUSK_BALL, ITEM_DUSK_STONE,
        ITEM_ELECTIRIZER, ITEM_ENERGY_POWDER, ITEM_ENERGY_ROOT, ITEM_ESCAPE_ROPE, ITEM_EXPERT_BELT,
        ITEM_FIRE_STONE, ITEM_FLAME_ORB, ITEM_FLUFFY_TAIL, ITEM_FOCUS_SASH, ITEM_FULL_HEAL, ITEM_FULL_INCENSE,
        ITEM_FULL_RESTORE, ITEM_GREAT_BALL, ITEM_GUARD_SPEC, ITEM_HEAL_POWDER, ITEM_HONEY, ITEM_HP_UP,
        ITEM_HYPER_POTION, ITEM_ICE_HEAL, ITEM_ICE_STONE, ITEM_IRON, ITEM_KINGS_ROCK, ITEM_LAVA_COOKIE,
        ITEM_LAX_INCENSE, ITEM_LEAF_STONE, ITEM_LEFTOVERS, ITEM_LIFE_ORB, ITEM_LIGHT_CLAY, ITEM_LINKING_CORD,
        ITEM_LUCK_INCENSE, ITEM_LUM_BERRY, ITEM_LUXURY_BALL, ITEM_MAGMARIZER, ITEM_MAX_ETHER, ITEM_MAX_POTION,
        ITEM_MAX_REPEL, ITEM_METAL_COAT, ITEM_MOOMOO_MILK, ITEM_MOON_STONE, ITEM_MUSCLE_BAND, ITEM_NET_BALL,
        ITEM_NUGGET, ITEM_ODD_INCENSE, ITEM_ORAN_BERRY, ITEM_OVAL_STONE, ITEM_PARALYZE_HEAL, ITEM_PEARL,
        ITEM_PECHA_BERRY, ITEM_POKE_BALL, ITEM_POKE_DOLL, ITEM_POTION, ITEM_PRISM_SCALE, ITEM_PROTECTOR,
        ITEM_PROTEIN, ITEM_PURE_INCENSE, ITEM_QUICK_BALL, ITEM_RAZOR_CLAW, ITEM_RAZOR_FANG, ITEM_REAPER_CLOTH,
        ITEM_REPEAT_BALL, ITEM_REPEL, ITEM_REVIVAL_HERB, ITEM_REVIVE, ITEM_ROCK_INCENSE, ITEM_ROSE_INCENSE,
        ITEM_SEA_INCENSE, ITEM_SHELL_BELL, ITEM_SHINY_STONE, ITEM_SILK_SCARF, ITEM_SITRUS_BERRY,
        ITEM_SOOTHE_BELL, ITEM_STARDUST, ITEM_STAR_PIECE, ITEM_SUN_STONE, ITEM_SUPER_POTION, ITEM_SUPER_REPEL,
        ITEM_THUNDER_STONE, ITEM_TIMER_BALL, ITEM_TINY_MUSHROOM, ITEM_TM13, ITEM_TM17, ITEM_TM24, ITEM_TM26,
        ITEM_TM29, ITEM_TM30, ITEM_TM31, ITEM_TM35, ITEM_TM40, ITEM_TM44, ITEM_ULTRA_BALL, ITEM_UPGRADE,
        ITEM_WATER_STONE, ITEM_WAVE_INCENSE, ITEM_WHITE_HERB, ITEM_WISE_GLASSES, ITEM_X_ACCURACY, ITEM_X_ATTACK,
        ITEM_X_DEFENSE, ITEM_X_SPEED, ITEM_X_SP_ATK, ITEM_X_SP_DEF, ITEM_YACHE_BERRY, ITEM_ZINC,
    };
    static const struct { u16 item, price; } prices[] = {
        { ITEM_FIRE_STONE, 3000 },
        { ITEM_WATER_STONE, 3000 },
        { ITEM_THUNDER_STONE, 3000 },
        { ITEM_LEAF_STONE, 3000 },
        { ITEM_MOON_STONE, 5000 },
        { ITEM_SUN_STONE, 5000 },
        { ITEM_DAWN_STONE, 5000 },
        { ITEM_DUSK_STONE, 5000 },
        { ITEM_SHINY_STONE, 5000 },
        { ITEM_ICE_STONE, 5000 },
        { ITEM_OVAL_STONE, 5000 },
        { ITEM_LINKING_CORD, 6000 },
        { ITEM_METAL_COAT, 6000 },
        { ITEM_DRAGON_SCALE, 6000 },
        { ITEM_KINGS_ROCK, 6000 },
        { ITEM_UPGRADE, 6000 },
        { ITEM_DEEP_SEA_TOOTH, 6000 },
        { ITEM_DEEP_SEA_SCALE, 6000 },
        { ITEM_PRISM_SCALE, 6000 },
        { ITEM_TM31, 6000 },
        { ITEM_TM17, 6000 },
        { ITEM_TM40, 6000 },
        { ITEM_TM44, 6000 },
        { ITEM_DUBIOUS_DISC, 8000 },
        { ITEM_PROTECTOR, 8000 },
        { ITEM_ELECTIRIZER, 8000 },
        { ITEM_MAGMARIZER, 8000 },
        { ITEM_REAPER_CLOTH, 8000 },
        { ITEM_RAZOR_CLAW, 8000 },
        { ITEM_RAZOR_FANG, 8000 },
        { ITEM_FULL_INCENSE, 9600 },
        { ITEM_LAX_INCENSE, 9600 },
        { ITEM_LUCK_INCENSE, 9600 },
        { ITEM_ODD_INCENSE, 9600 },
        { ITEM_PURE_INCENSE, 9600 },
        { ITEM_ROCK_INCENSE, 9600 },
        { ITEM_ROSE_INCENSE, 9600 },
        { ITEM_SEA_INCENSE, 9600 },
        { ITEM_WAVE_INCENSE, 9600 },
        { ITEM_TM13, 12000 },
        { ITEM_TM24, 12000 },
        { ITEM_TM35, 12000 },
        { ITEM_TM26, 12000 },
        { ITEM_TM29, 12000 },
        { ITEM_TM30, 12000 },
    };
    for (u32 i = 0; i < ARRAY_COUNT(stock); i++)
    {
        u16 item = stock[i];
        u32 buy = GetItemPrice(item);
        EXPECT(buy > 0);
        EXPECT_EQ(GetItemSellPrice(item), buy / 2);
        EXPECT(GetItemSellPrice(item) < buy);
        EXPECT(!HorizonM5_IsQuestItem(item));
        EXPECT(!GetItemImportance(item) || HorizonM5_IsShopTM(item));
    }
    for (u32 i = 0; i < ARRAY_COUNT(prices); i++)
        EXPECT_EQ(GetItemPrice(prices[i].item), prices[i].price);
    EXPECT(!HorizonM5_IsShopTM(ITEM_TM01));
    EXPECT(!HorizonM5_IsShopTM(ITEM_HM01));
}

TEST("Horizon M18.4: last incomplete branch is protected across party, boxes, Eggs and Day Care")
{
    NewGameInitData();
    struct BoxPokemon *target = &gParties[B_TRAINER_PLAYER][0].box;
    struct BoxPokemon *last = GetBoxedMonPtr(TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 1);
    CreateBoxMon(target, SPECIES_HITMONLEE, 25, 1, OTID_STRUCT_PLAYER_ID);
    GetSetPokedexFlag(NATIONAL_DEX_HITMONLEE, FLAG_SET_CAUGHT);
    GetSetPokedexFlag(NATIONAL_DEX_HITMONCHAN, FLAG_SET_CAUGHT);
    GetSetPokedexFlag(NATIONAL_DEX_TYROGUE, FLAG_SET_CAUGHT);
    EXPECT(HorizonM5_IsLastUniqueFamilyMon(target, TRUE, 0, 0, 0));
    CreateBoxMon(last, SPECIES_TYROGUE, 1, 1, OTID_STRUCT_PLAYER_ID);
    u8 egg = TRUE;
    SetBoxMonData(last, MON_DATA_IS_EGG, &egg);
    EXPECT(!HorizonM5_IsLastUniqueFamilyMon(target, TRUE, 0, 0, 0));
    gSaveBlock1Ptr->daycare.mons[1].mon = *last;
    ZeroBoxMonData(last);
    EXPECT(!HorizonM5_IsLastUniqueFamilyMon(target, TRUE, 0, 0, 0));
    ZeroBoxMonData(&gSaveBlock1Ptr->daycare.mons[1].mon);
    *last = *target;
    ZeroBoxMonData(target);
    EXPECT(HorizonM5_IsLastUniqueFamilyMon(last, FALSE, 0, TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 1));
    gParties[B_TRAINER_PLAYER][PARTY_SIZE - 1].box = *last;
    EXPECT(!HorizonM5_IsLastUniqueFamilyMon(last, FALSE, 0, TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 1));
    ZeroBoxMonData(&gParties[B_TRAINER_PLAYER][PARTY_SIZE - 1].box);
    GetSetPokedexFlag(NATIONAL_DEX_HITMONTOP, FLAG_SET_CAUGHT);
    EXPECT(!HorizonM5_IsLastUniqueFamilyMon(last, FALSE, 0, TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 1));
}

TEST("Horizon M17.3: quest items in the last box and either Day Care slot suppress recovery")
{
    static const u16 items[] = {
        ITEM_ROOT_FOSSIL, ITEM_CLAW_FOSSIL, ITEM_HELIX_FOSSIL, ITEM_DOME_FOSSIL,
        ITEM_OLD_AMBER, ITEM_SKULL_FOSSIL, ITEM_ARMOR_FOSSIL, ITEM_ODD_KEYSTONE,
    };
    NewGameInitData();
    EXPECT(!HorizonM5_IsQuestItem(ITEM_POTION));
    EXPECT(!HorizonM5_IsQuestItem(ITEM_COVER_FOSSIL));
    for (u32 i = 0; i < ARRAY_COUNT(items); i++)
    {
        u16 item = gSpecialVar_0x8004 = items[i];
        gSpecialVar_0x8005 = SPECIES_NONE;
        EXPECT(HorizonM5_IsQuestItem(item));
        EXPECT(HorizonM5_NeedsQuestItem());
        struct BoxPokemon *last = GetBoxedMonPtr(TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 1);
        CreateBoxMon(last, SPECIES_MARILL, 10, 1, OTID_STRUCT_PLAYER_ID);
        SetBoxMonData(last, MON_DATA_HELD_ITEM, &item);
        EXPECT(!HorizonM5_NeedsQuestItem());
        ZeroBoxMonData(last);
        for (u8 slot = 0; slot < DAYCARE_MON_COUNT; slot++)
        {
            struct BoxPokemon *mon = &gSaveBlock1Ptr->daycare.mons[slot].mon;
            CreateBoxMon(mon, SPECIES_MARILL, 10, 1, OTID_STRUCT_PLAYER_ID);
            SetBoxMonData(mon, MON_DATA_HELD_ITEM, &item);
            EXPECT(!HorizonM5_NeedsQuestItem());
            ZeroBoxMonData(mon);
            EXPECT(HorizonM5_NeedsQuestItem());
        }
    }
}

TEST("Horizon M17.3: only earned Hoenn fossils outside Devon can be recovered")
{
    NewGameInitData();
    FlagSet(FLAG_HIDE_DESERT_UNDERPASS_FOSSIL);
    EXPECT_EQ(HorizonM5_MissingHoennFossil(), ITEM_NONE);
    for (u8 choice = 1; choice <= 2; choice++)
    {
        u16 flag = choice == 1 ? FLAG_CHOSE_ROOT_FOSSIL : FLAG_CHOSE_CLAW_FOSSIL;
        u16 first = choice == 1 ? ITEM_ROOT_FOSSIL : ITEM_CLAW_FOSSIL;
        u16 other = choice == 1 ? ITEM_CLAW_FOSSIL : ITEM_ROOT_FOSSIL;
        FlagSet(flag);
        FlagClear(FLAG_HIDE_DESERT_UNDERPASS_FOSSIL);
        EXPECT_EQ(HorizonM5_MissingHoennFossil(), first);
        VarSet(VAR_WHICH_FOSSIL_REVIVED, choice);
        for (u8 state = 1; state <= 2; state++)
        {
            VarSet(VAR_FOSSIL_RESURRECTION_STATE, state);
            EXPECT_EQ(HorizonM5_MissingHoennFossil(), ITEM_NONE);
            FlagSet(FLAG_HIDE_DESERT_UNDERPASS_FOSSIL);
            EXPECT_EQ(HorizonM5_MissingHoennFossil(), other);
            FlagClear(FLAG_HIDE_DESERT_UNDERPASS_FOSSIL);
        }
        VarSet(VAR_FOSSIL_RESURRECTION_STATE, 0);
        EXPECT_EQ(HorizonM5_MissingHoennFossil(), first);
        FlagClear(flag);
    }
    FlagSet(FLAG_CHOSE_CLAW_FOSSIL);
    FlagSet(FLAG_HIDE_DESERT_UNDERPASS_FOSSIL);
    GetSetPokedexFlag(SpeciesToNationalPokedexNum(SPECIES_LILEEP), FLAG_SET_CAUGHT);
    EXPECT_EQ(HorizonM5_MissingHoennFossil(), ITEM_CLAW_FOSSIL);
    GetSetPokedexFlag(SpeciesToNationalPokedexNum(SPECIES_ANORITH), FLAG_SET_CAUGHT);
    EXPECT_EQ(HorizonM5_MissingHoennFossil(), ITEM_NONE);
}

TEST("Horizon M17.1: recover only lost quest items before registration")
{
    static const u16 items[][2] = {
        {ITEM_ODD_KEYSTONE, SPECIES_NONE}, {ITEM_HELIX_FOSSIL, SPECIES_OMANYTE},
        {ITEM_DOME_FOSSIL, SPECIES_KABUTO}, {ITEM_OLD_AMBER, SPECIES_AERODACTYL},
        {ITEM_SKULL_FOSSIL, SPECIES_CRANIDOS}, {ITEM_ARMOR_FOSSIL, SPECIES_SHIELDON},
    };
    NewGameInitData();
    CreateMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_MARILL, 10, 1, OTID_STRUCT_PLAYER_ID);
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    for (u32 i = 0; i < ARRAY_COUNT(items); i++)
    {
        u16 item = gSpecialVar_0x8004 = items[i][0];
        u16 species = gSpecialVar_0x8005 = items[i][1];
        u16 empty = ITEM_NONE;
        EXPECT(HorizonM5_NeedsQuestItem());
        EXPECT(AddBagItem(item, 1));
        EXPECT(!HorizonM5_NeedsQuestItem());
        EXPECT(RemoveBagItem(item, 1));
        SetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HELD_ITEM, &item);
        EXPECT(!HorizonM5_NeedsQuestItem());
        SetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_HELD_ITEM, &empty);
        EXPECT(HorizonM5_NeedsQuestItem());
        if (species != SPECIES_NONE)
        {
            GetSetPokedexFlag(SpeciesToNationalPokedexNum(species), FLAG_SET_CAUGHT);
            EXPECT(!HorizonM5_NeedsQuestItem());
            gSpecialVar_0x8005 = SPECIES_NONE;
        }
        EXPECT(AddPCItem(item, 1));
        EXPECT(!HorizonM5_NeedsQuestItem());
    }
}

TEST("Horizon M16.1: all Kanto rematch victories persist in the existing trainer bank")
{
    NewGameInitData();
    StartWorldFixture();
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_PALLET_TOWN), .mapNum = MAP_NUM(MAP_PALLET_TOWN)};
    for (u16 id = 1392; id <= 1399; id++)
        SetTrainerFlag(id);
    HorizonSave_PrepareForCommit();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    HorizonM5_ResumeCareer();
    for (u16 id = 1392; id <= 1399; id++)
        EXPECT(HasTrainerBeenFought(id));
}

TEST("Horizon M16.1: summary copy terminates inside a short buffer")
{
    u8 guarded[6] = {1, 2, 3, 4, 5, 6};
    CopySummaryMapName(&guarded[1], MAPSEC_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_1F, 4);
    EXPECT_EQ(guarded[0], 1);
    EXPECT_EQ(guarded[4], EOS);
    EXPECT_EQ(guarded[5], 6);
}

TEST("HZSV v3 M15 virtual item banks dispatch all bits without native or trainer aliases")
{
    static const u16 sentinels[] = {0x1F4, 0x263, 0x270, 0x500, 0x85F, 0x920, 0x95F, 0x3000, 0x302F, 0x4003};
    static const u16 limits[] = {0x0FFF, 0x14C0};
    static const u16 boundaries[][2] = {
        {0x1000, 181}, {0x10D7, 207}, {0x10D8, 408}, {0x10FF, 412},
        {0x1100, 85}, {0x11D7, 111}, {0x11D8, 413}, {0x123F, 425},
        {0x1240, 373}, {0x1317, 399}, {0x1318, 426}, {0x14BF, 478},
    };
    NewGameInitData();
    StartWorldFixture();
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = 0, .mapNum = 0};
    u8 *record = gSaveBlock1Ptr->horizonSave;
    for (u32 i = 0; i < ARRAY_COUNT(limits); i++)
    {
        u16 id = limits[i];
        EXPECT(!HorizonSave_SetItemFlag(id, TRUE));
        EXPECT(!HorizonSave_GetItemFlag(id));
        EXPECT(GetFlagPointer(id) == NULL);
        FlagSet(id);
        EXPECT(!FlagGet(id));
    }
    for (u32 i = 0; i < ARRAY_COUNT(boundaries); i++)
    {
        u16 id = boundaries[i][0];
        FlagSet(id);
        EXPECT_EQ(record[boundaries[i][1]], 1 << (id & 7));
        EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_BAD_CRC);
        HorizonSave_PrepareForCommit();
        EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
        FlagToggle(id);
        EXPECT(!FlagGet(id));
        FlagToggle(id);
        EXPECT(FlagGet(id));
        FlagClear(id);
        EXPECT_EQ(record[boundaries[i][1]], 0);
    }
    for (u32 i = 0; i < ARRAY_COUNT(sentinels); i++)
        FlagSet(sentinels[i]);
    for (u16 id = 0x1000; id < 0x14C0; id++)
    {
        EXPECT(GetFlagPointer(id) == NULL);
        EXPECT(!FlagGet(id));
        FlagSet(id);
    }
    HorizonSave_PrepareForCommit();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    for (u32 i = 0; i < ARRAY_COUNT(sentinels); i++)
    {
        EXPECT(FlagGet(sentinels[i]));
        FlagClear(sentinels[i]);
    }
    for (u16 id = 0x1000; id < 0x14C0; id++)
    {
        EXPECT(HorizonSave_GetItemFlag(id));
        FlagClear(id);
    }
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_BAD_CRC);
    HorizonSave_PrepareForCommit();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
}

TEST("Horizon M15: all four Itemfinder handoffs recognize historical Bag and PC copies")
{
    NewGameInitData();
    StartWorldFixture();
    EXPECT(!HorizonM5_HasItemfinder());
    EXPECT(AddBagItem(ITEM_ITEMFINDER, 1));
    EXPECT(HorizonM5_HasItemfinder());
    EXPECT(RemoveBagItem(ITEM_ITEMFINDER, 1));
    EXPECT(!HorizonM5_HasItemfinder());
    EXPECT(!FlagGet(0x10FF));
    FlagSet(0x3025);
    FlagSet(0x1318);
    EXPECT(!HorizonM5_HasItemfinder());
    FlagSet(0x10FF);
    EXPECT(HorizonM5_HasItemfinder());
    FlagClear(0x10FF);
    EXPECT(AddPCItem(ITEM_ITEMFINDER, 1));
    EXPECT(HorizonM5_HasItemfinder());
    EXPECT(!FlagGet(0x10FF));
    EXPECT(FlagGet(0x3025));
    EXPECT(FlagGet(0x1318));
}

TEST("Horizon M15: Continue replaces, retires and appends Kanto, Johto and Sinnoh pickup templates")
{
    static const u16 cases[][3] = {
        {MAP_VIRIDIAN_FOREST, 4, 0x272},
        {MAP_VIRIDIAN_FOREST, 9, 0x1000},
        {MAP_ROUTE1, 4, 0x270},
        {MAP_JOHTO_ROUTE29, 4, 0x29D},
        {MAP_JOHTO_ROUTE30, 5, 0x29E},
        {MAP_JOHTO_GOLDENROD_CITY_UNDERGROUND_TUNNEL, 3, 0x4E},
        {MAP_JOHTO_WHIRL_ISLANDS_B1F, 1, 0x8E3},
        {MAP_JOHTO_ECRUTEAK_CITY, 6, 0x1112},
        {MAP_SINNOH_ROUTE_202, 5, 0x8E6},
        {MAP_SINNOH_ROUTE_202, 6, 0x8E7},
        {MAP_SINNOH_ROUTE_207, 9, 0x1302},
        {MAP_SINNOH_ROUTE_207, 13, 0}, // Itemfinder aide
        {MAP_SINNOH_ROUTE224, 2, 0x3025},
        {MAP_SINNOH_ROUTE226, 2, 0x3028},
        {MAP_SINNOH_SNOWPOINT_TEMPLE_B4F, 1, 0x3018},
    };
    NewGameInitData();
    StartWorldFixture();
    for (u8 i = 0; i < ARRAY_COUNT(cases); i++)
    {
        u8 group = MAP_GROUP(cases[i][0]), num = MAP_NUM(cases[i][0]), lid = cases[i][1];
        gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = num};
        gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, num);
        gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
        LoadObjEventTemplatesFromHeader();
        InitMap();
        ResetSpriteData();
        ResetObjectEvents();
        const struct ObjectEventTemplate *rom = &gMapHeader.events->objectEvents[lid-1];
        struct ObjectEventTemplate *saved = &gSaveBlock1Ptr->objectEventTemplates[lid-1];
        EXPECT_EQ(rom->flagId, cases[i][2]);
        *saved = (struct ObjectEventTemplate){.localId = lid, .x = 10, .y = 10, .movementRangeX = 7,
            .trainerRange_berryTreeId = ITEM_MAX_POTION};
        gSaveBlock1Ptr->pos = (struct Coords16){10, 10};
        TrySpawnObjectEvent(lid, num, group);
        EXPECT_LT(GetObjectEventIdByLocalIdAndMap(lid, num, group), OBJECT_EVENTS_COUNT);
        bool8 retired = rom->flagId == 0x270 || rom->flagId == 0x29E
                     || rom->flagId == 0x8E7 || rom->flagId == 0x3028;
        if (!retired)
            gSaveBlock1Ptr->pos = (struct Coords16){rom->x ? rom->x - 1 : 1, rom->y};
        HorizonM5_RestoreContinueObjects();
        EXPECT_EQ(saved->flagId, rom->flagId);
        EXPECT_EQ(saved->graphicsId, rom->graphicsId);
        EXPECT_EQ(saved->script, rom->script);
        EXPECT_EQ((u8)saved->movementRangeX, rom->movementRangeX);
        EXPECT_EQ(saved->trainerRange_berryTreeId, rom->trainerRange_berryTreeId);
        EXPECT_EQ(saved->x, rom->x);
        EXPECT_EQ(saved->y, rom->y);
        if (retired)
        {
            EXPECT(saved->script == NULL);
            EXPECT_EQ(saved->x, -128);
        }
        else
        {
            EXPECT_LT(GetObjectEventIdByLocalIdAndMap(lid, num, group), OBJECT_EVENTS_COUNT);
            if (rom->flagId == 0)
            {
                FlagSet(0x10FF);
                HorizonM5_RestoreContinueObjects();
                EXPECT_LT(GetObjectEventIdByLocalIdAndMap(lid, num, group), OBJECT_EVENTS_COUNT);
                continue;
            }
            FlagSet(rom->flagId);
            HorizonM5_RestoreContinueObjects();
        }
        EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(lid, num, group), OBJECT_EVENTS_COUNT);
    }
}

extern u16 HorizonSinnoh_CanWakeRegigigas(void);

extern int GameClear(void);

TEST("Horizon M9.7: Marts and story opponents follow one career target")
{
    StartWorldFixture();
    EXPECT_EQ(TRAINER_HORIZON_BARRY, 864);
    EXPECT_EQ(TRAINER_HORIZON_KANTO_MENTOR, 889);
    EXPECT_EQ(TRAINER_STEVEN, 804);
    for (u8 count = 0; count <= 8; count++)
    {
        u8 target = 5 + count * 4;
        EXPECT_EQ(HorizonM5_MartTarget(), target);
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(864, 0, 1), target + 2);
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(889, 1, 2), target + 2);
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(804, 5, 6), target + 11);
        if (count < 8)
            EXPECT(HorizonSave_GrantBadge(count % 4, count / 4));
    }
    EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_SINNOH));
    EXPECT_EQ(HorizonM5_MartTarget(), 41);
}

TEST("Horizon M9.7: Indigo earns a regional title without Red qualification")
{
    StartWorldFixture();
    for (u8 badge = 0; badge < 8; badge++)
        EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_KANTO, badge));
    EXPECT(!HorizonM4_RecordIndigoVictory());
    EXPECT_EQ(HorizonM5_CareerTitleTier(), 0);
    for (u16 trainer = 876; trainer <= 880; trainer++)
        EXPECT(HorizonSave_SetTrainerDefeated(HORIZON_REGION_JOHTO, trainer, TRUE));
    EXPECT(HorizonM4_RecordIndigoVictory());
    EXPECT_EQ(HorizonM5_CareerTitleTier(), 1);
    EXPECT_EQ(HorizonSave_GetQualificationMask(), 0);
    EXPECT_EQ(HorizonM5_GetMissingQualificationMask(), 7);
}

TEST("Horizon M9.7: Route 110 Jasmine is independent of Olivine and its rematch")
{
    StartWorldFixture();
    EXPECT_EQ(TRAINER_JASMINE, 359);
    EXPECT_EQ(TRAINER_HORIZON_JASMINE, 869);
    EXPECT_EQ(TRAINER_HORIZON_JOHTO_JASMINE_REMATCH, 2978);
    EXPECT(HorizonRules_GetTrainerTeam(359) == NULL);
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(359, 0, 1),
              HorizonRules_OpponentLevel(0, 0, HORIZON_OPPONENT_REGULAR, FALSE, 0));
    EXPECT(HorizonRules_GetTrainerTeam(869) != NULL);
    EXPECT(HorizonRules_GetTrainerTeam(869) == HorizonRules_GetTrainerTeam(2978));
}

TEST("Horizon M9.7: Sinnoh Hall history survives the first Hoenn GameClear")
{
    NewGameInitData();
    StartWorldFixture();
    for (u8 i = 0; i < 8; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, i);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = 0x51, .mapNum = 0x14};
    VarSet(0x40DC, 0x8105);
    EXPECT(!HorizonM5_HasHallOfFameRecords());
    gSaveBlock2Ptr->playTimeHours = 12;
    gSaveBlock2Ptr->playTimeMinutes = 34;
    gSaveBlock2Ptr->playTimeSeconds = 56;
    EXPECT(HorizonSinnoh_PrepareHall());
    EXPECT_EQ(GetGameStat(GAME_STAT_FIRST_HOF_PLAY_TIME), (12 << 16) | (34 << 8) | 56);
    gSaveBlock2Ptr->playTimeHours = 13;
    EXPECT(!gHasHallOfFameRecords);
    EXPECT(!FlagGet(FLAG_SYS_GAME_CLEAR));
    EXPECT(HorizonM5_HasHallOfFameRecords());
    MainCallback saved = gMain.callback2;
    GameClear();
    SetMainCallback2(saved);
    EXPECT_EQ(GetGameStat(GAME_STAT_FIRST_HOF_PLAY_TIME), (12 << 16) | (34 << 8) | 56);
    EXPECT(gHasHallOfFameRecords);
    EXPECT(FlagGet(FLAG_SYS_GAME_CLEAR));
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 203));
    EXPECT_EQ(HorizonSave_GetQualificationCount(), 2);
}

TEST("Horizon M9.7: Steven delivers Dive with 57 TMs and seven HMs")
{
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    for (u16 item = ITEM_TM01; item <= ITEM_TM57; item++)
        EXPECT(AddBagItem(item, 1));
    for (u16 item = ITEM_HM01; item < ITEM_HM_DIVE; item++)
        EXPECT(AddBagItem(item, 1));
    EXPECT_EQ(GetFreeSpaceForItemInBag(ITEM_HM_DIVE), 0);
    EXPECT(!HorizonSave_HasFieldAction(HORIZON_ACTION_DIVE));
    gSpecialVar_0x8000 = ITEM_HM_DIVE;
    EXPECT_EQ(HorizonM4_HoennGift(), ITEM_HM_DIVE);
    EXPECT(CheckBagHasSpace(ITEM_HM_DIVE, 1));
    gSpecialVar_0x8006 = ITEM_HM_DIVE;
    gSpecialVar_0x8007 = AddBagItem(ITEM_HM_DIVE, 1);
    EXPECT_EQ(gSpecialVar_0x8007, TRUE);
    EXPECT(!HorizonM5_IsFieldActionOnly());
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_DIVE));
    EXPECT(CheckBagHasItem(ITEM_HM_DIVE, 1));
    EXPECT(CheckPCHasItem(ITEM_TM01, 1));
    EXPECT(HorizonM5_CanDeposit(ITEM_TM02));
    EXPECT(!HorizonM5_CanDeposit(ITEM_HM_DIVE));
    EXPECT_EQ(HorizonM4_HoennGift(), ITEM_RARE_CANDY);
}

TEST("Horizon M9.7: full Key Items retire completed keys only and keep registered gear")
{
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    EXPECT(AddBagItem(ITEM_HORIZON_SINNOH_WORKS_KEY, 1));
    EXPECT(AddBagItem(ITEM_OLD_ROD, 1));
    for (u16 item = ITEM_MACH_BIKE; item < ITEM_HORIZON_SINNOH_WORKS_KEY
         && CheckBagHasSpace(ITEM_HORIZON_SINNOH_GALACTIC_KEY, 1); item++)
        if (GetItemPocket(item) == POCKET_KEY_ITEMS && item != ITEM_OLD_ROD)
            EXPECT(AddBagItem(item, 1));
    EXPECT(!CheckBagHasSpace(ITEM_HORIZON_SINNOH_GALACTIC_KEY, 1));
    EXPECT(HorizonM5_CanDeposit(ITEM_OLD_ROD));
    gSaveBlock1Ptr->registeredItem = ITEM_OLD_ROD;
    EXPECT(!HorizonM5_CanDeposit(ITEM_OLD_ROD));
    EXPECT(!HorizonM5_CanDeposit(ITEM_HORIZON_SINNOH_WORKS_KEY));
    HorizonM5_RetireKeys();
    EXPECT(CheckBagHasItem(ITEM_HORIZON_SINNOH_WORKS_KEY, 1));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, 135, TRUE);
    HorizonM5_RetireKeys();
    EXPECT(!CheckBagHasItem(ITEM_HORIZON_SINNOH_WORKS_KEY, 1));
    EXPECT(AddBagItem(ITEM_HORIZON_SINNOH_GALACTIC_KEY, 1));
    EXPECT(CheckBagHasItem(ITEM_OLD_ROD, 1));
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_OLD_ROD);
}

TEST("Horizon M9.7: consuming the last quest item clears SELECT immediately")
{
    static const u16 items[] = {
        ITEM_STORAGE_KEY, ITEM_HORIZON_SECRET_POTION, ITEM_MYSTERY_EGG, ITEM_HORIZON_MACHINE_PART,
        ITEM_HORIZON_SINNOH_SECRET_POTION, ITEM_HORIZON_SINNOH_OLD_CHARM, ITEM_HORIZON_LUNAR_WING,
    };
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    EXPECT(AddBagItem(ITEM_OLD_ROD, 1));
    for (u8 i = 0; i < ARRAY_COUNT(items); i++)
    {
        u16 item = items[i];
        EXPECT(AddBagItem(item, 1));
        gSaveBlock1Ptr->registeredItem = ITEM_OLD_ROD;
        EXPECT(RemoveBagItem(item, 1));
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_OLD_ROD);

        EXPECT(AddBagItem(item, 2));
        gSaveBlock1Ptr->registeredItem = item;
        EXPECT(!RemoveBagItem(item, 3));
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, item);
        EXPECT(RemoveBagItem(item, 1));
        EXPECT(CheckBagHasItem(item, 1));
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, item);
        EXPECT(RemoveBagItem(item, 1));
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_NONE);
        EXPECT(!CheckBagHasItem(item, 1));
    }
}

TEST("Horizon M10.5: retiring one of two quest keys keeps the remaining copy on SELECT")
{
    const u16 item = ITEM_HORIZON_SINNOH_OLD_CHARM;
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    EXPECT(AddBagItem(item, 2));
    gSaveBlock1Ptr->registeredItem = item;
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_SINNOH, 146, TRUE));

    HorizonM5_RetireKeys();
    EXPECT(CheckBagHasItem(item, 1));
    EXPECT(!CheckBagHasItem(item, 2));
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, item);
    HorizonM5_RetireKeys();
    EXPECT(!CheckBagHasItem(item, 1));
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_NONE);
}

TEST("Horizon M9.7: SELECT clears only when the registered quest key retires")
{
    static const struct { u16 item; u8 region, flag; } keys[] = {
        {ITEM_HORIZON_SINNOH_WORKS_KEY, HORIZON_REGION_SINNOH, 135},
        {ITEM_HORIZON_SINNOH_SECRET_POTION, HORIZON_REGION_SINNOH, 142},
        {ITEM_HORIZON_SINNOH_OLD_CHARM, HORIZON_REGION_SINNOH, 146},
        {ITEM_HORIZON_SINNOH_STORAGE_KEY, HORIZON_REGION_SINNOH, 156},
        {ITEM_HORIZON_SINNOH_GALACTIC_KEY, HORIZON_REGION_SINNOH, 157},
        {ITEM_LIFT_KEY, HORIZON_REGION_KANTO, HORIZON_KANTO_HIDEOUT},
        {ITEM_CARD_KEY, HORIZON_REGION_KANTO, HORIZON_KANTO_SILPH},
    };
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    EXPECT(AddBagItem(ITEM_BASEMENT_KEY, 1));
    gSaveBlock1Ptr->registeredItem = ITEM_BASEMENT_KEY;
    VarSet(VAR_NEW_MAUVILLE_STATE, 0);
    HorizonM5_RetireKeys();
    EXPECT(CheckBagHasItem(ITEM_BASEMENT_KEY, 1));
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_BASEMENT_KEY);
    VarSet(VAR_NEW_MAUVILLE_STATE, 2);
    HorizonM5_RetireKeys();
    EXPECT(!CheckBagHasItem(ITEM_BASEMENT_KEY, 1));
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_NONE);

    for (u8 i = 0; i < ARRAY_COUNT(keys); i++)
    {
        u16 item = keys[i].item;
        EXPECT(AddBagItem(item, 1));
        gSaveBlock1Ptr->registeredItem = item;
        HorizonM5_RetireKeys();
        EXPECT(CheckBagHasItem(item, 1));
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, item);
        EXPECT(HorizonSave_SetFlag(keys[i].region, keys[i].flag, TRUE));
        HorizonM5_RetireKeys();
        EXPECT(!CheckBagHasItem(item, 1));
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_NONE);
    }
}

TEST("Horizon M20.1: Continue validates the bounded SaveBlock2 name and gender")
{
    u8 player[] = {0xBB, EOS, 0xF7, 0xFE, 0xFF, 0, 0, 0, 0};
    EXPECT(HorizonM5_ValidPlayer(player));
    player[8] = 1;
    EXPECT(HorizonM5_ValidPlayer(player));
    player[8] = 2;
    EXPECT(!HorizonM5_ValidPlayer(player));
    player[8] = 255;
    EXPECT(!HorizonM5_ValidPlayer(player));
    player[8] = 0;
    player[0] = EOS;
    EXPECT(!HorizonM5_ValidPlayer(player));

    for (u8 i = 0; i < 6; i++)
        player[i] = 0xF1 + i;
    player[6] = 0xBB;
    player[7] = EOS;
    EXPECT(HorizonM5_ValidPlayer(player));
    player[1] = 0;
    EXPECT(HorizonM5_ValidPlayer(player));
    for (u8 ch = 0xF7; ch < EOS; ch++)
    {
        player[6] = ch;
        EXPECT(!HorizonM5_ValidPlayer(player));
    }
    player[6] = player[7] = 0xBB;
    EXPECT(!HorizonM5_ValidPlayer(player));
}

TEST("Horizon M20.1: rival TV show bounds an unterminated name before the HZSV record")
{
    NewGameInitData();
    TVShow *show = &gSaveBlock1Ptr->tvShows[NUM_NORMAL_TVSHOW_SLOTS];
    u8 *record = gSaveBlock1Ptr->horizonSave;
    memset(record, 0xA5, HORIZON_SAVE_BYTES);
    memset(gSaveBlock2Ptr->playerName, 0xBB, sizeof(gSaveBlock2Ptr->playerName));
    // Stop a regressed unbounded copy deterministically after the canary.
    gSaveBlock2Ptr->playerGender = MALE;
    gSaveBlock2Ptr->playerTrainerId[0] = EOS;
    show->common.data[25] = 0x5A; // padding at 0x1B immediately after playerName
    TryPutTodaysRivalTrainerOnAir();
    EXPECT_EQ(show->rivalTrainer.kind, TVSHOW_TODAYS_RIVAL_TRAINER);
    EXPECT_EQ(sizeof(show->rivalTrainer.playerName), 8);
    EXPECT_EQ(memcmp(show->rivalTrainer.playerName, gSaveBlock2Ptr->playerName, 7), 0);
    EXPECT_EQ(show->rivalTrainer.playerName[7], EOS);
    EXPECT_EQ(show->common.data[25], 0x5A);
    for (u32 i = 0; i < HORIZON_SAVE_BYTES; i++)
        EXPECT_EQ(record[i], 0xA5);

    gSaveBlock2Ptr->playerName[1] = EOS;
    gSaveBlock2Ptr->playerName[2] = 0xBC;
    HorizonM5_CopyPlayerName(show->rivalTrainer.playerName);
    EXPECT_EQ(show->rivalTrainer.playerName[1], EOS);
    EXPECT_EQ(show->rivalTrainer.playerName[2], 0xBB);
}

TEST("Horizon M18.2: Continue checks signed player coordinates against the selected layout")
{
    NewGameInitData();
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    const u8 *chunk = (const u8 *)save;
    save->continueGameWarp = save->dynamicWarp = save->escapeWarp = save->lastHealLocation = (struct WarpData){0};
    save->mapView[0] = 0x3001;
    const struct { u8 group, number; u16 layout; s16 width, height; } cases[] = {
        {0, 9, 10, 20, 20}, {77, 11, 827, 20, 20}, {77, 12, 828, 20, 20},
        {77, 11, 958, 14, 9}, {77, 12, 959, 14, 10},
    };
    for (u32 i = 0; i < ARRAY_COUNT(cases); i++)
    {
        save->location = (struct WarpData){.mapGroup = cases[i].group, .mapNum = cases[i].number};
        save->mapLayoutId = cases[i].layout;
        s16 w = cases[i].width, h = cases[i].height;
        save->pos = (struct Coords16){0, 0};
        EXPECT(HorizonM5_ValidContinue(chunk));
        save->pos = (struct Coords16){w-1, h-1};
        EXPECT(HorizonM5_ValidContinue(chunk));
        save->pos.x = w;
        EXPECT(!HorizonM5_ValidContinue(chunk));
        save->pos.x = -1;
        EXPECT(!HorizonM5_ValidContinue(chunk));
        save->pos = (struct Coords16){w-1, h};
        EXPECT(!HorizonM5_ValidContinue(chunk));
        save->pos.y = -1;
        EXPECT(!HorizonM5_ValidContinue(chunk));
    }
    EXPECT_EQ(save->mapView[0], 0x3001);
    NewGameInitData();
}

TEST("Horizon M18.2: retired Pallet tiles are repaired only after slot selection")
{
    NewGameInitData();
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    save->continueGameWarp = save->dynamicWarp = save->escapeWarp = save->lastHealLocation = (struct WarpData){0};
    const struct { u16 map; struct Coords16 old, landing, invalid; } cases[] = {
        {MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F, {6, 10}, {7, 3}, {7, 9}},
        {MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F, {12, 10}, {5, 7}, {12, 13}},
        {MAP_PALLET_TOWN, {10, 20}, {6, 15}, {10, 25}},
    };
    for (u32 i = 0; i < ARRAY_COUNT(cases); i++)
    {
        u8 group = MAP_GROUP(cases[i].map), number = MAP_NUM(cases[i].map);
        save->location = (struct WarpData){.mapGroup = group, .mapNum = number};
        save->mapLayoutId = Overworld_GetMapHeaderByGroupAndId(group, number)->mapLayoutId;
        save->pos = cases[i].invalid;
        EXPECT(!HorizonM5_ValidContinue((const u8 *)save));
        save->pos = cases[i].old;
        EXPECT(HorizonM5_ValidContinue((const u8 *)save));
        EXPECT_EQ(save->pos.x, cases[i].old.x);
        EXPECT_EQ(save->pos.y, cases[i].old.y);
        EXPECT(HorizonM5_RepairPalletPosition());
        EXPECT_EQ(save->pos.x, cases[i].landing.x);
        EXPECT_EQ(save->pos.y, cases[i].landing.y);
        EXPECT(!HorizonM5_RepairPalletPosition());
        save->pos = cases[i].old;
        const u16 badLayouts[] = {0, 451, 0xFFFF};
        for (u32 j = 0; j < ARRAY_COUNT(badLayouts); j++)
        {
            save->mapLayoutId = badLayouts[j];
            EXPECT(!HorizonM5_RepairPalletPosition());
            EXPECT_EQ(save->pos.x, cases[i].old.x);
            EXPECT_EQ(save->pos.y, cases[i].old.y);
        }
    }
    NewGameInitData();
}

TEST("Horizon M18.2: restored music accepts only BGM entries and supported map tokens")
{
    NewGameInitData();
    const u16 valid[] = {0, MUS_NONE, MUS_ROUTE118, MUS_CYCLING, MUS_RG_CYCLING,
                         MUS_FOLLOW_ME, MUS_RG_TEACHY_TV_MENU, 777};
    const u16 invalid[] = {SE_USE_ITEM, 349, MUS_LEVEL_UP, FIRST_PHONEME_SONG, LAST_PHONEME_SONG,
                           778, 0xBEEF, 0xFFFE};
    EXPECT_EQ(HORIZON_SONG_COUNT, 778);
    for (u32 i = 0; i < ARRAY_COUNT(valid); i++)
    {
        gSaveBlock1Ptr->savedMusic = valid[i];
        HorizonM5_ValidateSavedMusic();
        EXPECT_EQ(gSaveBlock1Ptr->savedMusic, valid[i]);
    }
    for (u16 music = 610; music < HORIZON_SONG_COUNT; music++)
    {
        gSaveBlock1Ptr->savedMusic = music;
        HorizonM5_ValidateSavedMusic();
        EXPECT_EQ(gSaveBlock1Ptr->savedMusic, music);
    }
    for (u32 i = 0; i < ARRAY_COUNT(invalid); i++)
    {
        gSaveBlock1Ptr->savedMusic = invalid[i];
        HorizonM5_ValidateSavedMusic();
        EXPECT_EQ(gSaveBlock1Ptr->savedMusic, 0);
    }
    m4aSoundInit();
    m4aSongNumStart(778);
    EXPECT(gMPlayInfo_BGM.songHeader == gSongTable[MUS_DUMMY].header);
    m4aSongNumStart(0xBEEF);
    EXPECT(gMPlayInfo_BGM.songHeader == gSongTable[MUS_DUMMY].header);
}

TEST("Horizon M18.9: retiring the sixth Direct Sound voice detaches a cry and preserves a lower effect")
{
    m4aSoundInit();
    // Pin the owner's chain between mixer ticks so channel allocation
    // cannot vary with the emulator's VBlank timing.
    u16 ime = REG_IME;
    REG_IME = 0;
    struct SoundChannel *upper = &gSoundInfo.chans[5], *lower = &gSoundInfo.chans[4];
    struct MusicPlayerInfo *cry = &gPokemonCryMusicPlayers[0];
    struct MusicPlayerTrack *effect = gMPlayInfo_SE1.tracks;
    m4aSongNumStart(MUS_HORIZON_NEW_BARK);
    EXPECT_EQ(gSoundInfo.maxChans, 6);
    *upper = (struct SoundChannel){.track = cry->tracks, .statusFlags = SOUND_CHANNEL_SF_ENV_SUSTAIN};
    cry->tracks->chan = upper;
    EXPECT(IsPokemonCryPlaying(cry));
    m4aSongNumStart(MUS_ROUTE101);
    EXPECT_EQ(gSoundInfo.maxChans, 5);
    EXPECT_EQ(gSoundInfo.ident, ID_NUMBER);
    EXPECT(!IsPokemonCryPlaying(cry));
    EXPECT(!upper->track && !cry->tracks->chan && !upper->statusFlags);

    m4aSongNumStart(MUS_HORIZON_NEW_BARK);
    *upper = (struct SoundChannel){.track = effect, .statusFlags = SOUND_CHANNEL_SF_ENV_SUSTAIN,
                                   .nextChannelPointer = lower};
    *lower = (struct SoundChannel){.track = effect, .statusFlags = SOUND_CHANNEL_SF_ENV_SUSTAIN,
                                   .prevChannelPointer = upper};
    effect->chan = upper;
    m4aSongNumStart(MUS_ROUTE101);
    EXPECT(!upper->track && !upper->statusFlags);
    EXPECT(effect->chan == lower && lower->track == effect && !lower->prevChannelPointer);
    EXPECT_EQ(lower->statusFlags, SOUND_CHANNEL_SF_ENV_SUSTAIN);
    EXPECT_EQ(gSoundInfo.ident, ID_NUMBER);
    RealClearChain(lower);
    lower->statusFlags = 0;
    REG_IME = ime;
    m4aSoundInit();
}


TEST("Horizon M23: legacy receipts, postgame gates and HZSV v3 persistence")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    const u8 *record = gSaveBlock1Ptr->horizonSave;
    EXPECT_EQ(sizeof(gSaveBlock1Ptr->horizonSave), 1024);
    EXPECT_EQ(HORIZON_SAVE_MYTHICAL_FLAGS, 479);
    EXPECT_EQ(HORIZON_MYTHICAL_DRAGONS_DEN_TAG, 15);
    EXPECT_EQ(HORIZON_MYTHICAL_GIOVANNI_TIME_TRAVEL, 16);
    EXPECT_EQ(HORIZON_MYTHICAL_SINJOH_CREATION, 17);
    EXPECT_EQ(HORIZON_MYTHICAL_SPIKY_EARED_PICHU, 18);
    for (u8 i = 15; i <= 18; i++)
        EXPECT(!HorizonSave_GetMythicalFlag(i));
    EXPECT(!HorizonM5_DenReady());
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 7);
    EXPECT(!HorizonM5_DenReady());
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
    EXPECT(!HorizonM5_DenReady());
    HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, TRAINER_HORIZON_JOHTO_SILVER_VICTORY_ROAD, TRUE);
    EXPECT(HorizonM5_DenReady());
    for (u16 i = 15; i <= 18; i++)
    {
        gSpecialVar_0x8004 = i;
        EXPECT(HorizonM5_SetMythicalFlag());
        HorizonSave_PrepareForCommit();
        EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
        EXPECT(HorizonM5_GetMythicalFlag());
        EXPECT(!HorizonM5_DenReady());
    }
    EXPECT_EQ(record[480], 0x80);
    EXPECT_EQ(record[481], 7);
    EXPECT_EQ(record[482], 0);
    for (u16 i = 483; i < 512; i++)
        EXPECT_EQ(record[i], 0);
    gSpecialVar_0x8004 = 21;
    EXPECT(!HorizonM5_SetMythicalFlag());
    for (u16 id = TRAINER_LANCE_DRAGONS_DEN; id <= TRAINER_GIOVANNI_TOHJO; id++)
        EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, id, TRUE));
}

TEST("Horizon M23: Silver shares his stolen starter and scales alongside both dragons")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    EXPECT(HorizonEntry_InitFresh());
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_CHOICE_LOW, TRUE);
    const u16 id = TRAINER_PARTNER(PARTNER_SILVER);
    const struct Trainer *silver = GetTrainerStructFromId(id);
    EXPECT_EQ((u8)silver->partySize, 3);
    EXPECT_EQ(silver->trainerPic, TRAINER_PIC_HORIZON_SILVER);
    EXPECT(gTrainerPicInfo[silver->trainerPic].backPic != NULL);
    EXPECT_EQ(GetTrainerPicFromId(TRAINER_GIOVANNI_TOHJO), TRAINER_PIC_LEADER_GIOVANNI_FRLG);
    EXPECT_EQ(GetTrainerClassFromId(TRAINER_GIOVANNI_TOHJO), TRAINER_CLASS_EXECUTIVE);
    EXPECT_EQ(GetTrainerPartySizeFromId(TRAINER_GIOVANNI_TOHJO), 5);
    EXPECT_EQ(GetTrainerPartySizeFromId(TRAINER_SILVER_INDIGO_REMATCH), 6);
    for (u8 i = 0; i < 3; i++)
    {
        struct TrainerMon ally = silver->party[i];
        HorizonRules_PreparePartner(&ally, id, i, 3);
        EXPECT_EQ(ally.lvl, 52+i);
        EXPECT_EQ(ally.species, i == 0 ? SPECIES_WEAVILE : i == 1 ? SPECIES_GENGAR : SPECIES_TYPHLOSION);
        for (u16 foe = TRAINER_LANCE_DRAGONS_DEN; foe <= TRAINER_CLAIR_DRAGONS_DEN; foe++)
        {
            EXPECT_EQ(GetTrainerPartySizeFromId(foe), 3);
            EXPECT_EQ(HorizonRules_ScaleTrainerLevel(foe, i, 3), ally.lvl);
        }
    }
    for (u8 i = 0; i < 3; i++)
        HorizonSave_GrantQualification(i);
    struct TrainerMon ace = GetTrainerStructFromId(TRAINER_SILVER_INDIGO_REMATCH)->party[5];
    HorizonRules_PrepareTrainerMon(&ace, TRAINER_SILVER_INDIGO_REMATCH, 5, 6);
    EXPECT_EQ(ace.lvl, 80);
    EXPECT_EQ(ace.species, SPECIES_TYPHLOSION);
    EXPECT_EQ(ace.moves[0], MOVE_FLAMETHROWER);
    EXPECT(HorizonRules_KeepBossMoves(&ace, TRAINER_SILVER_INDIGO_REMATCH));
    EXPECT(HorizonSave_SetDifficulty(HORIZON_DIFFICULTY_HARD));
    EXPECT_EQ(HorizonRules_ScaleTrainerLevel(TRAINER_GIOVANNI_TOHJO, 4, 5), 84);
}

TEST("Horizon M24: two Sinnoh receipts preserve all 61 reserved bytes and defeat flags")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    const u8 *record = gSaveBlock1Ptr->horizonSave;
    // TESTING keeps 132 extra bytes. The release ELF is checked separately.
    EXPECT_EQ(sizeof(*gSaveBlock1Ptr), 14144 + 132);
    EXPECT_EQ(sizeof(gSaveBlock1Ptr->horizonSave), 1024);
    EXPECT_EQ(HORIZON_SAVE_VERSION, 3);
    EXPECT_EQ(HORIZON_MYTHICAL_FIGHT_AREA_TAG, 19);
    EXPECT_EQ(HORIZON_MYTHICAL_STARK_EPILOGUE, 20);
    for (u8 bit = 19; bit <= 20; bit++)
    {
        gSpecialVar_0x8004 = bit;
        EXPECT(!HorizonM5_GetMythicalFlag());
        EXPECT(HorizonM5_SetMythicalFlag());
        HorizonSave_PrepareForCommit();
        EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
        EXPECT(HorizonM5_GetMythicalFlag());
    }
    EXPECT_EQ(record[481], 0x18);
    EXPECT_EQ(record[482], 0);
    for (u8 region = 0; region < 4; region++)
        EXPECT_EQ(record[16 + 96 * region + 1], 0);
    for (u8 i = 69; i < 96; i++)
        EXPECT_EQ(record[16 + 96 * HORIZON_REGION_HOENN + i], 0);
    EXPECT_EQ(record[407], 0);
    for (u16 i = 483; i < 512; i++)
        EXPECT_EQ(record[i], 0);
    for (u16 id = TRAINER_FLINT_FIGHT_AREA; id <= TRAINER_BUCK_BATTLEGROUND; id++)
    {
        EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH, id, TRUE));
        SetTrainerFlag(id);
        EXPECT(!HasTrainerBeenFought(id));
    }
    for (u16 i = 512; i < HORIZON_SAVE_BYTES; i++)
        EXPECT_EQ(record[i], 0);
}

TEST("Horizon M24: Battle Zone parties, AI, music and scaling at every difficulty")
{
    static const s8 adjustments[] = {0, -3, 4, 8};
    static const u16 songs[][2] = {
        {MUS_HORIZON_VS_SINNOH_ELITE, MUS_HORIZON_VICTORY_ELITE},
        {MUS_HORIZON_VS_SINNOH_GYM, MUS_HORIZON_SINNOH_VICTORY_GYM_LEADER},
        {MUS_HORIZON_VS_SINNOH_RIVAL, MUS_HORIZON_SINNOH_VICTORY_TRAINER},
        {MUS_HORIZON_VS_COMMANDER, MUS_HORIZON_VICTORY_GALACTIC},
        {MUS_HORIZON_VS_COMMANDER, MUS_HORIZON_VICTORY_GALACTIC},
        {MUS_HORIZON_VS_SINNOH_TRAINER, MUS_HORIZON_SINNOH_VICTORY_TRAINER},
    };
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    EXPECT_EQ(PARTNER_COUNT, 8);
    EXPECT_EQ(HorizonM5_EncounterMusic(TRAINER_BARRY_SURVIVAL_REMATCH, MUS_NONE), MUS_HORIZON_ENCOUNTER_BARRY);
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    for (u8 difficulty = 0; difficulty < ARRAY_COUNT(adjustments); difficulty++)
    {
        EXPECT(HorizonSave_SetDifficulty(difficulty));
        for (u16 id = TRAINER_FLINT_FIGHT_AREA; id <= TRAINER_BUCK_BATTLEGROUND; id++)
        {
            const struct Trainer *trainer = GetTrainerStructFromId(id);
            bool32 club = id >= TRAINER_CHERYL_BATTLEGROUND;
            bool32 barry = id == TRAINER_BARRY_SURVIVAL_REMATCH;
            u8 size = club ? 5 : barry ? 6 : 3;
            u8 ace = (club ? 58 : barry ? 62 : 56) + adjustments[difficulty];
            u8 index = club ? 5 : id - TRAINER_FLINT_FIGHT_AREA;
            EXPECT_EQ(HorizonM5_TrainerRegion(id), HORIZON_REGION_SINNOH);
            EXPECT_EQ((u8)trainer->partySize, size);
            EXPECT_EQ((u8)trainer->multiTeamSize, size == 3 ? MULTI_TEAM_SIZE_HALF : MULTI_TEAM_SIZE_FULL);
            EXPECT((trainer->aiFlags & AI_FLAG_BASIC_TRAINER) == AI_FLAG_BASIC_TRAINER);
            TRAINER_BATTLE_PARAM.opponentA = id;
            EXPECT_EQ(GetBattleBGM(), songs[index][0]);
            EXPECT_EQ(HorizonM5_TrainerVictoryMusic(GetBattleBGM()), songs[index][1]);
            for (u8 slot = 0; slot < size; slot++)
            {
                struct TrainerMon mon = trainer->party[slot];
                HorizonRules_PrepareTrainerMon(&mon, id, slot, size);
                EXPECT_EQ(mon.lvl, ace - min(3, size - slot - 1));
                EXPECT(HorizonRules_KeepBossMoves(&mon, id));
                for (u8 i = 0; i < MAX_MON_MOVES; i++)
                {
                    EXPECT(mon.moves[i] != MOVE_NONE);
                    EXPECT_EQ(mon.moves[i], trainer->party[slot].moves[i]);
                }
            }
        }
        for (u8 partner = PARTNER_BARRY_POSTGAME; partner <= PARTNER_BUCK_STARK; partner++)
        {
            u16 id = TRAINER_PARTNER(partner);
            const struct Trainer *ally = GetTrainerStructFromId(id);
            EXPECT_EQ((u8)ally->partySize, 3);
            EXPECT_EQ(ally->trainerPic, partner == PARTNER_BARRY_POSTGAME ? TRAINER_PIC_HORIZON_BARRY : TRAINER_PIC_HORIZON_BUCK);
            EXPECT(gTrainerPicInfo[ally->trainerPic].backPic != NULL);
            for (u8 slot = 0; slot < 3; slot++)
            {
                struct TrainerMon mon = ally->party[slot];
                HorizonRules_PreparePartner(&mon, id, slot, 3);
                EXPECT_EQ(mon.lvl, 54 + slot + adjustments[difficulty]);
            }
        }
    }
    EXPECT(HorizonSave_SetDifficulty(HORIZON_DIFFICULTY_NORMAL));
    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        JournalBadges(region, 8);
    EXPECT_EQ(HorizonRules_BaseTarget(HorizonSave_GetTotalBadges(), 0), 66);
    for (u16 id = TRAINER_FLINT_FIGHT_AREA; id <= TRAINER_BUCK_BATTLEGROUND; id++)
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(id, 2, 3), id >= TRAINER_CHERYL_BATTLEGROUND ? 70 : 71);
    for (u8 i = 0; i < 3; i++)
        HorizonSave_GrantQualification(i);
    for (u16 id = TRAINER_FLINT_FIGHT_AREA; id <= TRAINER_BUCK_BATTLEGROUND; id++)
        EXPECT_EQ(HorizonRules_ScaleTrainerLevel(id, 2, 3), 80);
}

TEST("Horizon M24: Continue restores chamber actors without resetting a pushed boulder")
{
    NewGameInitData();
    StartWorldFixture();
    ResetSpriteData();
    ResetObjectEvents();
    u8 group = MAP_GROUP(MAP_SINNOH_STARK_MOUNTAIN_ROOM3), num = MAP_NUM(MAP_SINNOH_STARK_MOUNTAIN_ROOM3);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = num};
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, num);
    gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
    LoadObjEventTemplatesFromHeader();
    InitMap();
    EXPECT_EQ(gMapHeader.events->objectEventCount, 8);
    const struct ObjectEventTemplate *rom = gMapHeader.events->objectEvents;
    struct ObjectEventTemplate *saved = gSaveBlock1Ptr->objectEventTemplates;
    saved[0].flagId = FLAG_HORIZON_M94_STONE;
    saved[2].x = 4;
    memset(saved + 4, 0, 4 * sizeof(*saved));
    FlagSet(FLAG_HORIZON_M94_STONE);
    FlagSet(FLAG_HORIZON_HEATRAN_CAUGHT);
    FlagSet(FLAG_HORIZON_M94_HIDE_HEATRAN);
    FlagSet(FLAG_TEMP_3);
    FlagClear(FLAG_TEMP_2);
    gSaveBlock1Ptr->pos = (struct Coords16){5, 8};
    HorizonM5_RestoreContinueObjects();
    EXPECT_EQ(saved[0].flagId, FLAG_TEMP_2);
    EXPECT_EQ(saved[2].x, 4);
    for (u8 i = 4; i < 8; i++)
        EXPECT_EQ(memcmp(&saved[i], &rom[i], sizeof(*saved)), 0);
    for (u8 lid = 1; lid <= 8; lid++)
    {
        if (lid == 3 || lid == 4)
            continue;
        EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(lid, num, group) == OBJECT_EVENTS_COUNT, lid == 2 || lid == 8);
    }
    ResetObjectEvents();
}

TEST("Horizon M23: Sinjoh Continue checks both linked layouts, bounds and return warps")
{
    NewGameInitData();
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    save->continueGameWarp = save->dynamicWarp = save->lastHealLocation = save->escapeWarp = (struct WarpData){0};
    for (u8 i = 0; i < 2; i++)
    {
        const struct MapHeader *header = Overworld_GetMapHeaderByGroupAndId(78, 90+i);
        EXPECT(HorizonM5_MapExists(78, 90+i));
        EXPECT_EQ(header->mapLayoutId, 1436+i);
        EXPECT_EQ(header->mapLayout->width, i ? 37 : 50);
        EXPECT_EQ(header->mapLayout->height, i ? 35 : 32);
        EXPECT_EQ(header->events->warpCount, 1);
        EXPECT_EQ(header->events->warps[0].mapGroup, 78);
        EXPECT_EQ(header->events->warps[0].mapNum, 91-i);
        EXPECT_EQ(header->events->warps[0].warpId, 0);
        save->location = (struct WarpData){78, 90+i, WARP_ID_NONE, 0, 0};
        save->pos = (struct Coords16){i ? 18 : 14, i ? 25 : 22};
        save->mapLayoutId = 1436+i;
        EXPECT(HorizonM5_ValidContinue((const u8 *)save));
        save->mapLayoutId = 1437-i;
        EXPECT(!HorizonM5_ValidContinue((const u8 *)save));
        save->mapLayoutId = 1436+i;
        save->pos.x = header->mapLayout->width;
        EXPECT(!HorizonM5_ValidContinue((const u8 *)save));
    }
}

TEST("Horizon M23: Spiky-eared Pichu is female, cannot evolve and has follower graphics")
{
    static const u16 moves[] = {MOVE_VOLT_TACKLE, MOVE_HELPING_HAND, MOVE_SWAGGER, MOVE_PAIN_SPLIT};
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    ZeroPlayerPartyMons();
    gSpecialVar_0x8004 = SPECIES_PICHU_SPIKY_EARED;
    EXPECT_EQ(HorizonM5_GiveEventMon(), MON_GIVEN_TO_PARTY);
    EXPECT_EQ(HorizonM5_GiveEventMon(), MON_CANT_GIVE);
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    EXPECT_EQ(GetMonData(mon, MON_DATA_SPECIES), 1023);
    EXPECT_EQ(GetMonData(mon, MON_DATA_LEVEL), 30);
    EXPECT_EQ(GetMonGender(mon), MON_FEMALE);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HELD_ITEM), ITEM_ZAP_PLATE);
    EXPECT(HorizonRules_IsAllowedSpecies(SPECIES_PICHU_SPIKY_EARED));
    const struct SpeciesInfo *info = &gSpeciesInfo[SPECIES_PICHU_SPIKY_EARED];
    EXPECT_EQ((u16)info->natDexNum, NATIONAL_DEX_PICHU);
    EXPECT(info->evolutions == NULL);
    EXPECT(info->overworldData.images != NULL);
    EXPECT(info->overworldData.anims != NULL);
    for (u8 i = 0; i < 4; i++)
        EXPECT_EQ(GetMonData(mon, MON_DATA_MOVE1+i), moves[i]);
    EXPECT(HorizonSave_GetMythicalFlag(HORIZON_MYTHICAL_SPIKY_EARED_PICHU));
}

TEST("Horizon M23: full storage preserves both gifts and every creation choice carries its Orb")
{
    static const u16 species[] = {SPECIES_DIALGA, SPECIES_PALKIA, SPECIES_GIRATINA, SPECIES_PICHU_SPIKY_EARED};
    static const u16 items[] = {ITEM_ADAMANT_ORB, ITEM_LUSTROUS_ORB, ITEM_GRISEOUS_ORB, ITEM_ZAP_PLATE};
    NewGameInitData();
    for (u8 i = 0; i < PARTY_SIZE; i++)
        CreateRandomMon(&gParties[B_TRAINER_PLAYER][i], SPECIES_ARCEUS, 80);
    for (u8 box = 0; box < TOTAL_BOXES_COUNT; box++)
        for (u8 i = 0; i < IN_BOX_COUNT; i++)
            SetBoxMonAt(box, i, &gParties[B_TRAINER_PLAYER][0].box);
    gSpecialVar_0x8004 = SPECIES_ARCEUS;
    EXPECT(HorizonM5_HasEventMon());
    for (u8 i = 0; i < ARRAY_COUNT(species); i++)
    {
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        gSpecialVar_0x8004 = species[i];
        EXPECT_EQ(HorizonM5_GiveEventMon(), MON_CANT_GIVE);
        EXPECT(!HorizonSave_GetMythicalFlag(HORIZON_MYTHICAL_SINJOH_CREATION));
        EXPECT(!HorizonSave_GetMythicalFlag(HORIZON_MYTHICAL_SPIKY_EARED_PICHU));
        ZeroBoxMonData(GetBoxedMonPtr(0, 0));
        EXPECT_EQ(HorizonM5_GiveEventMon(), MON_GIVEN_TO_PC);
        EXPECT_EQ(GetBoxMonDataAt(0, 0, MON_DATA_SPECIES), species[i]);
        EXPECT_EQ(GetBoxMonDataAt(0, 0, MON_DATA_HELD_ITEM), items[i]);
        EXPECT(HorizonSave_GetMythicalFlag(i == 3 ? HORIZON_MYTHICAL_SPIKY_EARED_PICHU : HORIZON_MYTHICAL_SINJOH_CREATION));
    }
}

TEST("Horizon M18.2: Continue only accepts matching layouts, safe warps and bounded parties")
{
    NewGameInitData();
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    const u8 *chunk = (const u8 *)save;
    const struct WarpData unused = {0};
    const struct WarpData erased = {-1, -1, WARP_ID_NONE, -1, -1};
    struct WarpData *targets[] = {&save->continueGameWarp, &save->dynamicWarp,
                                  &save->lastHealLocation, &save->escapeWarp};
    for (u32 i = 0; i < ARRAY_COUNT(targets); i++)
        *targets[i] = unused;
    save->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM),
                                       .mapNum = MAP_NUM(MAP_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM)};
    save->mapLayoutId = LAYOUT_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM;
    save->pos = (struct Coords16){1, 1};
    save->playerPartyCount = 0;
    EXPECT(HorizonM5_ValidContinue(chunk));
    save->mapLayoutId = LAYOUT_SHOAL_CAVE_HIGH_TIDE_ENTRANCE_ROOM;
    save->playerPartyCount = PARTY_SIZE;
    EXPECT(HorizonM5_ValidContinue(chunk));
    save->mapLayoutId = LAYOUT_SHOAL_CAVE_HIGH_TIDE_INNER_ROOM;
    EXPECT(!HorizonM5_ValidContinue(chunk));
    save->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F),
                                       .mapNum = MAP_NUM(MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F)};
    save->mapLayoutId = LAYOUT_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F;
    EXPECT(!HorizonM5_ValidContinue(chunk));
    save->mapLayoutId = LAYOUT_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F;
    EXPECT(HorizonM5_ValidContinue(chunk));
    save->playerPartyCount = 7;
    EXPECT(!HorizonM5_ValidContinue(chunk));
    save->playerPartyCount = 255;
    EXPECT(!HorizonM5_ValidContinue(chunk));
    save->playerPartyCount = 1;
    for (u32 i = 0; i < ARRAY_COUNT(targets); i++)
    {
        struct WarpData *warp = targets[i];
        *warp = (struct WarpData){0, 0, WARP_ID_NONE, 29, 29}; // Petalburg is 30x30.
        EXPECT(HorizonM5_ValidContinue(chunk));
        warp->y = 30;
        EXPECT(!HorizonM5_ValidContinue(chunk));
        *warp = (struct WarpData){0, 0, 5, -1, -1}; // Six warp events.
        EXPECT_EQ(HorizonM5_ValidContinue(chunk), i < 2);
        warp->warpId = 6;
        EXPECT(!HorizonM5_ValidContinue(chunk));
        warp->warpId = -2;
        EXPECT(!HorizonM5_ValidContinue(chunk));
        // Slateport event 9 is off the east edge. Event 10 is still live.
        *warp = (struct WarpData){MAP_GROUP(MAP_SLATEPORT_CITY), MAP_NUM(MAP_SLATEPORT_CITY), 9, 1, 1};
        EXPECT(!HorizonM5_ValidContinue(chunk));
        warp->warpId = 10;
        EXPECT_EQ(HorizonM5_ValidContinue(chunk), i < 2);
        *warp = (struct WarpData){MAP_GROUP(MAP_INDIGO_PLATEAU_EXTERIOR),
                                  MAP_NUM(MAP_INDIGO_PLATEAU_EXTERIOR), WARP_ID_NONE, 1, 1};
        EXPECT(!HorizonM5_ValidContinue(chunk));
        *warp = erased;
        EXPECT_EQ(HorizonM5_ValidContinue(chunk), i >= 2);
        *warp = unused;
    }
    NewGameInitData();
}

TEST("Horizon M5: a stale wireless gift flag cannot expose a client without save storage")
{
    FlagSet(FLAG_SYS_MYSTERY_GIFT_ENABLE);
    EXPECT(FlagGet(FLAG_SYS_MYSTERY_GIFT_ENABLE));
    EXPECT(!IsMysteryGiftEnabled());
    FlagClear(FLAG_SYS_MYSTERY_GIFT_ENABLE);
}

TEST("Horizon M9.7: Route 23 keeps s16 coordinates and repairs the signed south-arrow exit")
{
    NewGameInitData();
    StartWorldFixture();
    u8 group = MAP_GROUP(MAP_ROUTE23), number = MAP_NUM(MAP_ROUTE23);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
    SetEscapeWarp(group, number, WARP_ID_NONE, 8, 154);
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.y, 154);
    SetEscapeWarp(group, number, WARP_ID_NONE, 8, -102);
    HorizonM5_RepairEscapeWarp();
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.y, 152);
    InitMap();
    HorizonM5_SetEscapeApproach(8 + MAP_OFFSET, 153 + MAP_OFFSET, MB_SOUTH_ARROW_WARP);
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.x, 8);
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.y, 152);
    EXPECT(!HorizonM5_MapExists(255, 255));
    EXPECT(!HorizonM5_MapExists(MAP_GROUP(MAP_INDIGO_PLATEAU_EXTERIOR), MAP_NUM(MAP_INDIGO_PLATEAU_EXTERIOR)));
    HorizonSave_RecordHealLocation(HORIZON_REGION_KANTO, HEAL_LOCATION_INDIGO_PLATEAU);
    EXPECT_EQ(HorizonSave_GetHealLocation(HORIZON_REGION_KANTO), HEAL_LOCATION_KANTO_VIRIDIAN_CITY);
}

TEST("Horizon M9.7: every affected south arrow retains its dry approach")
{
    static const u16 maps[] = {
        MAP_ROUTE2, MAP_VIRIDIAN_FOREST, MAP_JOHTO_MT_SILVER_SNOW,
        MAP_SINNOH_OREBURGH_CITY, MAP_SINNOH_FUEGO_IRONWORKS_OUTSIDE,
        MAP_SINNOH_SPEAR_PILLAR, MAP_SINNOH_SPEAR_PILLAR_DISTORTED,
    };
    NewGameInitData();
    StartWorldFixture();
    u8 tested = 0;
    for (u8 i = 0; i < ARRAY_COUNT(maps); i++)
    {
        u8 group = MAP_GROUP(maps[i]), number = MAP_NUM(maps[i]);
        gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
        gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
        InitMap();
        for (u8 j = 0; j < gMapHeader.events->warpCount; j++)
        {
            const struct WarpEvent *event = &gMapHeader.events->warps[j];
            s16 x = event->x + MAP_OFFSET, y = event->y + MAP_OFFSET;
            if (MapGridGetMetatileBehaviorAt(x, y) != MB_SOUTH_ARROW_WARP)
                continue;
            HorizonM5_SetEscapeApproach(x, y, MB_SOUTH_ARROW_WARP);
            EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.mapGroup, group);
            EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.mapNum, number);
            EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.x, event->x);
            EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.y, event->y - 1);
            tested++;
        }
    }
    EXPECT_EQ(tested, 16);
}

TEST("Horizon M9.7: Johto cave entrances set local escape destinations")
{
    static const u16 entrances[] = {
        MAP_JOHTO_AZALEA_TOWN, MAP_JOHTO_ROUTE32, MAP_JOHTO_ROUTE33, MAP_JOHTO_ROUTE42,
        MAP_JOHTO_MT_SILVER_OUTSIDE, MAP_JOHTO_MT_SILVER_MOUNTAIN_SIDE, MAP_JOHTO_MT_SILVER_SNOW,
    };
    NewGameInitData();
    StartWorldFixture();
    u8 tested = 0;
    for (u8 i = 0; i < ARRAY_COUNT(entrances); i++)
    {
        u8 group = MAP_GROUP(entrances[i]), number = MAP_NUM(entrances[i]);
        gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
        gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
        InitMap();
        for (u8 j = 0; j < gMapHeader.events->warpCount; j++)
        {
            const struct WarpEvent *event = &gMapHeader.events->warps[j];
            u16 destination = HorizonWorld_PackMapId(event->mapGroup, event->mapNum);
            if (destination != MAP_JOHTO_UNION_CAVE_1F && destination != MAP_JOHTO_SLOWPOKE_WELL_ENTRANCE
             && destination != MAP_JOHTO_MT_MORTAR_1F && destination != MAP_JOHTO_MT_SILVER_1F_WATERFALL_ROOM
             && destination != MAP_JOHTO_MT_SILVER_2F && destination != MAP_JOHTO_MT_SILVER_3F)
                continue;
            SetEscapeWarp(-1, -1, WARP_ID_NONE, -1, -1);
            SetWarpDestinationToMapWarp(event->mapGroup, event->mapNum, event->warpId);
            UpdateEscapeWarp(event->x + MAP_OFFSET, event->y + MAP_OFFSET);
            const struct WarpData *warp = &gSaveBlock1Ptr->escapeWarp;
            EXPECT_EQ(warp->mapGroup, group);
            EXPECT_EQ(warp->mapNum, number);
            EXPECT_EQ(abs(warp->x - event->x) + abs(warp->y - event->y), 1);
            EXPECT_EQ(MapGridGetCollisionAt(warp->x + MAP_OFFSET, warp->y + MAP_OFFSET), 0);
            tested++;
        }
    }
    EXPECT_EQ(tested, 18);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(
        MAP_GROUP(MAP_JOHTO_MT_SILVER_3F), MAP_NUM(MAP_JOHTO_MT_SILVER_3F));
    SetEscapeWarp(MAP_GROUP(MAP_ROUTE23), MAP_NUM(MAP_ROUTE23), WARP_ID_NONE, 8, 152);
    HorizonM5_RepairEscapeWarp();
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.mapGroup, MAP_GROUP(MAP_JOHTO_MT_SILVER_OUTSIDE));
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.mapNum, MAP_NUM(MAP_JOHTO_MT_SILVER_OUTSIDE));
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.x, 17);
    EXPECT_EQ(gSaveBlock1Ptr->escapeWarp.y, 8);
}

TEST("Horizon M9.7: Magnet Train restores both regional healing locations")
{
    NewGameInitData();
    StartWorldFixture();
    SetLastHealLocationWarp(HEAL_LOCATION_JOHTO_GOLDENROD_CITY);
    SetLastHealLocationWarp(HEAL_LOCATION_KANTO_SAFFRON_CITY);
    gSaveBlock1Ptr->location = (struct WarpData){
        .mapGroup = MAP_GROUP(MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F),
        .mapNum = MAP_NUM(MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F)};
    HorizonM5_TrainDeparture();
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_JOHTO_GOLDENROD_CITY);
    gSaveBlock1Ptr->location = (struct WarpData){
        .mapGroup = MAP_GROUP(MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION),
        .mapNum = MAP_NUM(MAP_JOHTO_GOLDENROD_CITY_MAGNET_TRAIN_STATION)};
    HorizonM5_TrainDeparture();
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_KANTO_SAFFRON_CITY);
}

TEST("Horizon M9.7: battle, Save menu and Trainer Card use career progress")
{
    NewGameInitData();
    StartWorldFixture();
    EXPECT_EQ(HorizonM5_ObedienceLevel(), 10);
    for (u8 i = 0; i < 4; i++)
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
    EXPECT_EQ(HorizonM5_BattleBadgeCount(), 4);
    EXPECT_EQ(HorizonM5_ObedienceLevel(), 50);
    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        for (u8 i = 0; i < 8; i++)
            HorizonSave_GrantBadge(region, i);
    u8 badges[16];
    BufferSaveMenuText(SAVE_MENU_BADGES, badges, 1);
    EXPECT_EQ(StringCompare(badges + 6, COMPOUND_STRING("32")), 0);
    EXPECT_EQ(HorizonM5_BattleBadgeCount(), 8);
    EXPECT_EQ(HorizonM5_ObedienceLevel(), MAX_LEVEL);
    for (u8 i = 0; i < HORIZON_QUALIFICATION_COUNT; i++)
        HorizonSave_GrantQualification(i);
    HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, TRUE);
    EXPECT_EQ(CountPlayerTrainerStars(), 4);
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    static const u16 bosses[] = {
        TRAINER_HORIZON_KANTO_RED, TRAINER_HORIZON_SINNOH_CYNTHIA, TRAINER_LANCE, TRAINER_HORIZON_KANTO_BLUE,
    };
    for (u8 i = 0; i < ARRAY_COUNT(bosses); i++)
    {
        u8 side = i % 2 ? B_TRAINER_OPPONENT_B : B_TRAINER_OPPONENT_A;
        struct Pokemon *party = gParties[side];
        Test_CreateNPCTrainerParty(party, bosses[i]);
        u8 ace = HorizonM5_TrainerAceLevel(side);
        u8 size = HorizonRules_GetTrainerTeam(bosses[i])->size;
        EXPECT_GT(ace, 5);
        EXPECT_EQ(ace, HorizonRules_ScaleTrainerLevel(bosses[i], size - 1, size));
    }
}

TEST("Horizon M9.7: no fishing header and out-of-bank story operands are safe")
{
    NewGameInitData();
    StartWorldFixture();
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = HORIZON_M5_STADIUM_GROUP};
    EXPECT_EQ(GetCurrentMapWildMonHeaderId(), HEADER_NONE);
    EXPECT(!DoesCurrentMapHaveFishingMons());
    gSpecialVar_0x8004 = 256;
    HorizonM2b_SetStoryFlag();
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_JOHTO, 0));
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, 0, TRUE);
    EXPECT(!HorizonM2b_GetStoryFlag());
}

TEST("Horizon M9.7: Rydel's remove, give and swap sequence keeps SELECT in both directions")
{
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    EXPECT(AddBagItem(ITEM_MACH_BIKE, 1));
    gSaveBlock1Ptr->registeredItem = ITEM_MACH_BIKE;
    for (u8 i = 0; i < 2; i++)
    {
        u16 old = i == 0 ? ITEM_MACH_BIKE : ITEM_ACRO_BIKE;
        u16 next = i == 0 ? ITEM_ACRO_BIKE : ITEM_MACH_BIKE;
        EXPECT(RemoveBagItem(old, 1));
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, old);
        EXPECT(AddBagItem(next, 1));
        SwapRegisteredBike();
        EXPECT_EQ(gSaveBlock1Ptr->registeredItem, next);
    }
}

TEST("Horizon M16.5: Flash requires acquisition and the local badge in each region")
{
    static const u16 maps[] = {MAP_JOHTO_DARK_CAVE_SOUTH_SIDE, MAP_ROCK_TUNNEL_1F,
                               MAP_GRANITE_CAVE_B1F, MAP_SINNOH_WAYWARD_CAVE_1F};
    NewGameInitData();
    for (u8 region = 0; region < ARRAY_COUNT(maps); region++)
    {
        StartWorldFixture();
        u8 group = MAP_GROUP(maps[region]), num = MAP_NUM(maps[region]);
        u8 badge = region == HORIZON_REGION_HOENN ? 1 : 0;
        EXPECT(HorizonSave_GrantBadge(region, badge));
        EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_FLASH, group, num));
        HorizonSave_GrantFieldAction(HORIZON_ACTION_FLASH);
        EXPECT(HorizonField_CanUseActionInMap(HORIZON_ACTION_FLASH, group, num));
        EXPECT(HorizonSave_ClearBadge(region, badge));
        EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_FLASH, group, num));
    }
}

TEST("Horizon M16.5: every second switch is in bounds and adjacent, including edge cans")
{
    NewGameInitData();
    StartWorldFixture();
    for (u8 first = 1; first <= 15; first++)
    {
        for (u8 i = 0; i < 16; i++)
        {
            VarSet(VAR_TEMP_C, first);
            VarSet(VAR_TEMP_D, 0);
            gSpecialVar_0x8004 = first;
            EXPECT_EQ(HorizonM5_CheckCan(), 1);
            u16 second = VarGet(VAR_TEMP_D);
            EXPECT(second >= 1 && second <= 15);
            EXPECT(second + 5 == first || first + 5 == second
                || ((first - 1) / 5 == (second - 1) / 5 && (first + 1 == second || second + 1 == first)));
            gSpecialVar_0x8004 = i & 1 ? first : second;
            EXPECT_EQ(HorizonM5_CheckCan(), i & 1 ? 3 : 2);
            EXPECT_EQ(VarGet(VAR_TEMP_C), 0);
            EXPECT_EQ(VarGet(VAR_TEMP_D), 0);
        }
    }
}

TEST("Horizon M16.5: Fly and Teleport clear the cycling restriction")
{
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_ROUTE17);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_ROUTE17);
    EXPECT_EQ(HorizonM5_CyclingArrival(), 0);
    EXPECT(AddBagItem(ITEM_ACRO_BIKE, 1));
    EXPECT_EQ(HorizonM5_CyclingArrival(), PLAYER_AVATAR_FLAG_ACRO_BIKE);
    EXPECT(FlagGet(FLAG_SYS_CYCLING_ROAD));
    Overworld_ResetStateAfterFly();
    EXPECT(!FlagGet(FLAG_SYS_CYCLING_ROAD));
    EXPECT_EQ(HorizonM5_CyclingArrival(), PLAYER_AVATAR_FLAG_ACRO_BIKE);
    Overworld_ResetStateAfterTeleport();
    EXPECT(!FlagGet(FLAG_SYS_CYCLING_ROAD));
}

TEST("Horizon M9.7: bike exchange follows SELECT and preserves dual ownership")
{
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    EXPECT(HorizonM5_ExchangeBike());
    EXPECT(FlagGet(FLAG_RECEIVED_BIKE));
    gSaveBlock1Ptr->registeredItem = ITEM_MACH_BIKE;
    EXPECT(HorizonM5_ExchangeBike());
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_ACRO_BIKE);
    EXPECT_EQ(HorizonM5_BikeOwnership(), 2);
    EXPECT(HorizonM5_ExchangeBike());
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_MACH_BIKE);
    EXPECT_EQ(HorizonM5_BikeOwnership(), 1);
    EXPECT(AddBagItem(ITEM_ACRO_BIKE, 1));
    EXPECT(HorizonM5_ExchangeBike());
    EXPECT_EQ(HorizonM5_BikeOwnership(), 3);
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_MACH_BIKE);
}

TEST("Horizon M9.7: failed exchange restores the bike stack and preserves SELECT")
{
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    // Removing one of two bikes leaves the slot occupied, so the new bike cannot fit.
    EXPECT(AddBagItem(ITEM_MACH_BIKE, 2));
    EXPECT(AddBagItem(ITEM_OLD_ROD, (BAG_KEYITEMS_COUNT - 1) * MAX_BAG_ITEM_CAPACITY));
    gSaveBlock1Ptr->registeredItem = ITEM_MACH_BIKE;
    EXPECT(!CheckBagHasSpace(ITEM_ACRO_BIKE, 1));
    EXPECT(!HorizonM5_ExchangeBike());
    EXPECT(CheckBagHasItem(ITEM_MACH_BIKE, 2));
    EXPECT(!CheckBagHasItem(ITEM_ACRO_BIKE, 1));
    EXPECT_EQ(gSaveBlock1Ptr->registeredItem, ITEM_MACH_BIKE);
    EXPECT_EQ(GetGameStat(GAME_STAT_TRADED_BIKES), 0);
}

TEST("Horizon M9.7: Continue respects empty and short object lists")
{
    static const u8 sentinel[] = {0};
    static const struct ObjectEventTemplate templates[] = {{.localId = 1, .script = sentinel}};
    static const struct MapEvents empty = {0};
    static const struct MapEvents single = {.objectEventCount = 1, .objectEvents = templates};
    gSaveBlock1Ptr->objectEventTemplates[0].script = NULL;
    gSaveBlock1Ptr->objectEventTemplates[1].script = sentinel;
    gMapHeader.events = &empty;
    LoadSaveblockObjEventScripts();
    EXPECT(gSaveBlock1Ptr->objectEventTemplates[0].script == NULL);
    gMapHeader.events = &single;
    LoadSaveblockObjEventScripts();
    EXPECT(gSaveBlock1Ptr->objectEventTemplates[0].script == sentinel);
    EXPECT(gSaveBlock1Ptr->objectEventTemplates[1].script == sentinel);
}

TEST("Horizon M9.7: Oreburgh B1F allows land encounters on both cave floors")
{
    NewGameInitData();
    StartWorldFixture();
    u8 group = MAP_GROUP(MAP_SINNOH_OREBURGH_MINE_B1F), number = MAP_NUM(MAP_SINNOH_OREBURGH_MINE_B1F);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
    InitMap();
    EXPECT_NE(GetCurrentMapWildMonHeaderId(), HEADER_NONE);
    EXPECT(HorizonM4_IsWildEncounterAt(9 + MAP_OFFSET, 2 + MAP_OFFSET, 1, FALSE));
    EXPECT(HorizonM4_IsWildEncounterAt(5 + MAP_OFFSET, 1 + MAP_OFFSET, 1, FALSE));
    EXPECT(!HorizonM4_IsWildEncounterAt(9 + MAP_OFFSET, 2 + MAP_OFFSET, 2, FALSE));
}

TEST("Horizon M9.7: Dive survives a full bag and full PC without losing a TM")
{
    NewGameInitData();
    StartWorldFixture();
    SetBagItemsPointers();
    ClearBag();
    for (u16 i = 0; i < BAG_TMHM_COUNT; i++)
        EXPECT(AddBagItem(ITEM_TM01 + i, 1));
    for (u16 i = 0; i < PC_ITEMS_COUNT; i++)
        gSaveBlock1Ptr->pcItems[i] = (struct ItemSlot){ITEM_POTION, 99};
    gSpecialVar_0x8006 = ITEM_HM_DIVE;
    gSpecialVar_0x8007 = FALSE;
    EXPECT(!HorizonM5_IsFieldActionOnly());
    gSpecialVar_0x8007 = AddBagItem(ITEM_HM_DIVE, 1);
    EXPECT_EQ(gSpecialVar_0x8007, TRUE);
    EXPECT(HorizonM5_IsFieldActionOnly());
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_DIVE));
    EXPECT(!CheckBagHasItem(ITEM_HM_DIVE, 1));
    EXPECT(!CheckPCHasItem(ITEM_HM_DIVE, 1));
    gSpecialVar_0x8006 = ITEM_RARE_CANDY;
    EXPECT(!HorizonM5_IsFieldActionOnly());
    for (u16 i = 0; i < BAG_TMHM_COUNT; i++)
        EXPECT(CheckBagHasItem(ITEM_TM01 + i, 1));
}

TEST("Horizon M9.7: caught Lati and unchanged Continue keep the same checksummed career")
{
    NewGameInitData();
    StartWorldFixture();
    FlagSet(FLAG_LATIOS_OR_LATIAS_ROAMING);
    GetSetPokedexFlag(NATIONAL_DEX_LATIOS, FLAG_SET_CAUGHT);
    struct Roamer *roamer = &gSaveBlock1Ptr->roamer[0];
    roamer->species = SPECIES_LATIOS;
    roamer->active = FALSE;
    HorizonSave_PrepareForCommit();
    HorizonM5_MigrateHoennEncounters();
    EXPECT(!roamer->active);
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_HOENN_RETRIES));
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
}

TEST("Horizon M9.7: old Hoenn KOs retry once while catches stay retired")
{
    NewGameInitData();
    StartWorldFixture();
    FlagSet(FLAG_DEFEATED_RAYQUAZA);
    FlagSet(FLAG_DEFEATED_REGICE);
    GetSetPokedexFlag(NATIONAL_DEX_REGICE, FLAG_SET_CAUGHT);
    FlagSet(FLAG_LATIOS_OR_LATIAS_ROAMING);
    struct Roamer *roamer = &gSaveBlock1Ptr->roamer[0];
    roamer->species = SPECIES_LATIAS;
    roamer->active = FALSE;
    roamer->hp = 0;
    HorizonM5_MigrateHoennEncounters();
    EXPECT(!FlagGet(FLAG_DEFEATED_RAYQUAZA));
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    EXPECT(FlagGet(FLAG_DEFEATED_REGICE));
    EXPECT(roamer->active);
    EXPECT_GT(roamer->hp, 0);
    EXPECT_EQ(roamer->level, HorizonM5_HoennRoamerLevel());
    roamer->active = FALSE;
    FlagSet(FLAG_DEFEATED_RAYQUAZA);
    HorizonM5_MigrateHoennEncounters();
    EXPECT(FlagGet(FLAG_DEFEATED_RAYQUAZA));
    EXPECT(!roamer->active);
}

TEST("Horizon M12.1: Silver, Diglett and Blackthorn gates leave escape routes open")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    EXPECT(HorizonKanto_BlocksTransition(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, MAP_KANTO_ROUTE28_LINK));
    EXPECT(!HorizonKanto_BlocksTransition(MAP_KANTO_ROUTE28_LINK, MAP_JOHTO_VICTORY_ROAD_GATEHOUSE));
    EXPECT(HorizonKanto_BlocksTransition(MAP_KANTO_ROUTE28_LINK, MAP_JOHTO_MT_SILVER_OUTSIDE));
    EXPECT(HorizonKanto_BlocksTransition(MAP_ROUTE2, MAP_DIGLETTS_CAVE_NORTH_ENTRANCE));
    EXPECT(HorizonKanto_BlocksTransition(MAP_ROUTE11, MAP_DIGLETTS_CAVE_SOUTH_ENTRANCE));
    EXPECT(HorizonKanto_BlocksTransition(MAP_DIGLETTS_CAVE_SOUTH_ENTRANCE, MAP_ROUTE11));
    EXPECT(!HorizonKanto_BlocksTransition(MAP_DIGLETTS_CAVE_B1F, MAP_DIGLETTS_CAVE_NORTH_ENTRANCE));
    EXPECT(!HorizonKanto_BlocksTransition(MAP_DIGLETTS_CAVE_NORTH_ENTRANCE, MAP_ROUTE2));
    EXPECT(HorizonM4_BlocksJohtoTransition(MAP_JOHTO_ROUTE45, MAP_JOHTO_BLACKTHORN_CITY));
    EXPECT(!HorizonM4_BlocksJohtoTransition(MAP_JOHTO_BLACKTHORN_CITY, MAP_JOHTO_ROUTE45));
    EXPECT(!HorizonM4_BlocksJohtoTransition(MAP_JOHTO_DARK_CAVE_NORTH_SIDE, MAP_JOHTO_ROUTE45));

    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SNORLAX, TRUE);
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_ROCKET_CLIMAX, TRUE);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_ROUTE2, MAP_DIGLETTS_CAVE_NORTH_ENTRANCE));
    EXPECT(!HorizonKanto_BlocksTransition(MAP_DIGLETTS_CAVE_SOUTH_ENTRANCE, MAP_ROUTE11));
    EXPECT(!HorizonM4_BlocksJohtoTransition(MAP_JOHTO_ROUTE45, MAP_JOHTO_BLACKTHORN_CITY));
    for (u8 i = 0; i < 8; i++)
    {
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i);
        HorizonSave_GrantBadge(HORIZON_REGION_KANTO, i);
    }
    EXPECT(HorizonKanto_BlocksTransition(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, MAP_KANTO_ROUTE28_LINK));
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, MAP_KANTO_ROUTE28_LINK));
}

TEST("Horizon M12.1: Sinnoh campaign locks are directional")
{
    static const struct { u16 from, to, flag; } gates[] = {
        {MAP_SINNOH_ETERNA_FOREST, MAP_SINNOH_ROUTE_205_NORTH, 136},
        {MAP_SINNOH_ETERNA_FOREST_OUTSIDE, MAP_SINNOH_ROUTE_205_NORTH, 136},
        {MAP_SINNOH_MT_CORONET_1F_NORTH_ROOM_1, MAP_SINNOH_ROUTE_211_EAST, 143},
        {MAP_SINNOH_MT_CORONET_1F_NORTH_ROOM_1, MAP_SINNOH_MT_CORONET_1F_TUNNEL_ROOM, 159},
        {MAP_SINNOH_VICTORY_ROAD_1F, MAP_SINNOH_ROUTE224, 203},
        {MAP_SINNOH_TURNBACK_CAVE_ENTRANCE, MAP_SINNOH_TURNBACK_CAVE_PILLAR1, 203},
        {MAP_SINNOH_TURNBACK_CAVE_ENTRANCE, MAP_SINNOH_TURNBACK_CAVE_ROOM1, 203},
    };
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    for (u8 i = 0; i < ARRAY_COUNT(gates); i++)
    {
        HorizonSave_SetFlag(HORIZON_REGION_SINNOH, gates[i].flag, FALSE);
        EXPECT(HorizonM3_BlocksTransition(gates[i].from, gates[i].to));
        EXPECT(!HorizonM3_BlocksTransition(gates[i].to, gates[i].from));
        HorizonSave_SetFlag(HORIZON_REGION_SINNOH, gates[i].flag, TRUE);
        EXPECT(!HorizonM3_BlocksTransition(gates[i].from, gates[i].to));
    }
}

TEST("Horizon M12.1: Route 218 and Coronet require both the field action and the local badge")
{
    static const struct { u16 from, to; u8 action, badge; } gates[] = {
        {MAP_SINNOH_JUBILIFE_CITY, MAP_SINNOH_ROUTE_218, HORIZON_ACTION_SURF, 4},
        {MAP_SINNOH_ROUTE_218_GATE_TO_JUBILIFE_CITY, MAP_SINNOH_ROUTE_218, HORIZON_ACTION_SURF, 4},
        {MAP_SINNOH_MT_CORONET_1F_NORTH_ROOM_1, MAP_SINNOH_MT_CORONET_B1F, HORIZON_ACTION_STRENGTH, 5},
    };
    NewGameInitData();
    for (u8 i = 0; i < ARRAY_COUNT(gates); i++)
    {
        HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
        HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, gates[i].badge);
        EXPECT(HorizonM3_BlocksTransition(gates[i].from, gates[i].to));
        HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
        HorizonSave_GrantFieldAction(gates[i].action);
        HorizonSave_GrantBadge(HORIZON_REGION_KANTO, gates[i].action == HORIZON_ACTION_SURF ? 4 : 3);
        EXPECT(HorizonM3_BlocksTransition(gates[i].from, gates[i].to));
        EXPECT(!HorizonM3_BlocksTransition(gates[i].to, gates[i].from));
        HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, gates[i].badge);
        EXPECT(!HorizonM3_BlocksTransition(gates[i].from, gates[i].to));
    }
}

TEST("Horizon M9.4a: Sinnoh stable IDs, transitions and chart pins")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    EXPECT_EQ(MAP_SINNOH_SNOWPOINT_TEMPLE_1F, 0x5400);
    EXPECT_EQ(MAP_SINNOH_FULLMOON_ISLAND_FOREST, 0x540F);
    EXPECT_EQ(MAP_SINNOH_FIGHT_AREA, 0x5410);
    EXPECT_EQ(MAP_SINNOH_ROUTE224, 0x5437);
    EXPECT_EQ(MAP_SINNOH_MANIAC_TUNNEL, 0x543A);
    EXPECT_EQ(MAP_SINNOH_NEWMOON_ISLAND_FOREST, 0x543B);
    EXPECT_EQ(MAP_SINNOH_FLOWER_PARADISE, 0x543C);
    EXPECT_EQ(MAP_SINNOH_HALL_OF_ORIGIN, 0x543D);
    EXPECT_EQ(HORIZON_M5_SINNOH_COUNT, 62);
    EXPECT(HorizonM3_BlocksTransition(MAP_SINNOH_SNOWPOINT_CITY, 0x5400));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, 203, TRUE);
    for (u8 i = 0; i < HORIZON_M5_SINNOH_COUNT; i++)
    {
        u8 group, number, region, text[64];
        u32 stable = HorizonWorld_GetStableIdForMap(0x54, i);
        EXPECT_EQ(stable, 0x04025400u + i);
        EXPECT_EQ(HorizonWorld_GetRegionForMap(0x54, i), HORIZON_REGION_SINNOH);
        EXPECT(HorizonWorld_ResolveStableId(stable, &group, &number, &region));
        EXPECT_EQ(group, 0x54);
        EXPECT_EQ(number, i);
        EXPECT_EQ(region, HORIZON_REGION_SINNOH);
        EXPECT(HorizonM4_IsSinnohMap(0x5400 + i));
        EXPECT(!HorizonM3_BlocksTransition(MAP_SINNOH_SNOWPOINT_CITY, 0x5400 + i));
        EXPECT(!HorizonM3_BlocksTransition(0x5400 + i, MAP_SINNOH_SNOWPOINT_CITY));
        EXPECT(HorizonM3_BlocksTransition(0x5400 + i, MAP_PALLET_TOWN));
        mapsec_u16_t section = Overworld_GetMapHeaderByGroupAndId(group, number)->regionMapSectionId;
        EXPECT_EQ(GetRegionMapType(section), REGION_MAP_SINNOH);
        if (section == MAPSEC_SINNOH_CANALAVE_CITY)
            EXPECT_EQ(gRegionMapEntries[section].x, 0);
        else
            EXPECT_GT(gRegionMapEntries[section].x, 0);
        EXPECT_LT(gRegionMapEntries[section].y, 15);
        GetMapName(text, section, 0);
        EXPECT_LE(GetStringWidth(GetFontIdToFit(text, FONT_NORMAL, -1, 80), text, 0), 80);
    }
    EXPECT(!HorizonWorld_ResolveStableId(0x0402543Eu, NULL, NULL, NULL));
    EXPECT_EQ(HorizonWorld_GetRegionForMap(0x54, 62), HORIZON_REGION_INVALID);
}

TEST("Horizon M9.4a: Sinnoh virtual event bits survive daily resets without aliasing")
{
    NewGameInitData();
    for (u16 i = 0x3000; i < 0x3030; i++)
    {
        FlagSet(i);
        ClearDailyFlags();
        ClearTempFieldEventData();
        for (u16 j = 0x3000; j < 0x3030; j++)
            EXPECT_EQ(FlagGet(j), i == j);
        FlagClear(i);
    }
}

TEST("Horizon M14: all 700 Sinnoh party members scale independently of the 56 retired victories")
{
    NewGameInitData();
    StartWorldFixture();
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_SINNOH_ROUTE_202),
                                                 .mapNum = MAP_NUM(MAP_SINNOH_ROUTE_202)};
    EXPECT_EQ(MAX_TRAINERS_COUNT, 3166);
    for (u16 id = 1972; id <= 2027; id++)
    {
        EXPECT(GetTrainerPartySizeFromId(id) > 0);
        SetTrainerFlag(id);
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, id - 1903));
    }
    for (u8 tier = 0; tier < 2; tier++)
    {
        u16 total = 0;
        for (u16 id = 1967; id <= 2370; id++)
        {
            if (id == 1972)
                id = 2028;
            u8 size = GetTrainerPartySizeFromId(id);
            total += size;
            EXPECT(size && size <= PARTY_SIZE);
            EXPECT(!HasTrainerBeenFought(id));
            SetTrainerFlag(id);
            EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, id - 1903));
            for (u8 i = 0; i < size; i++)
            {
                struct TrainerMon mon = GetTrainerStructFromId(id)->party[i];
                HorizonRules_PrepareTrainerMon(&mon, id, i, size);
                EXPECT_EQ(mon.lvl, (tier ? 37 : 5) - min(3, size - i - 1));
            }
        }
        EXPECT_EQ(total, 700);
        for (u16 id = 1967; id <= 2370; id++)
        {
            EXPECT(HasTrainerBeenFought(id));
            if (id < 1972 || id > 2027)
                ClearTrainerFlag(id);
        }
        if (!tier)
            for (u8 i = 0; i < 8; i++)
                EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, i));
    }
}

TEST("Horizon M14: Johto scales 377 party members and keeps legacy victories and Barry independent")
{
    NewGameInitData();
    StartWorldFixture();
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_JOHTO_ROUTE30),
                                                 .mapNum = MAP_NUM(MAP_JOHTO_ROUTE30)};
    EXPECT_EQ(MAX_TRAINERS_COUNT, 3166);
    EXPECT_EQ(TRAINER_PARTNER(PARTNER_HORIZON_BARRY), 3169);
    EXPECT(IsPartnerTrainerId(3169));
    EXPECT_EQ(GetPartnerIdFromTrainerId(3169), PARTNER_HORIZON_BARRY);
    for (u16 id = 2933; id <= 2969; id++)
    {
        SetTrainerFlag(id);
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 900 + id - 2933));
    }
    for (u8 tier = 0; tier < 2; tier++)
    {
        u16 total = 0;
        for (u16 id = 858; id <= 3151; id++)
        {
            if (id == 864)
                id = 2982;
            u8 size = GetTrainerPartySizeFromId(id);
            total += size;
            EXPECT(size && size <= PARTY_SIZE);
            EXPECT(!HasTrainerBeenFought(id));
            SetTrainerFlag(id);
            EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO,
                id < 864 ? id : id < 2989 ? 961 + id - 2982 : 512 + id - 2989));
            for (u8 i = 0; i < size; i++)
            {
                struct TrainerMon mon = GetTrainerStructFromId(id)->party[i];
                HorizonRules_PrepareTrainerMon(&mon, id, i, size);
                EXPECT_EQ(mon.lvl, (tier ? 37 : 5) - min(3, size - i - 1));
            }
        }
        EXPECT_EQ(total, 377);
        for (u16 id = 2989; id <= 3151; id++)
            ClearTrainerFlag(id);
        for (u16 id = 858; id <= 2988; id++)
        {
            if (id == 864)
                id = 2982;
            EXPECT(HasTrainerBeenFought(id));
            ClearTrainerFlag(id);
        }
        if (!tier)
            for (u8 i = 0; i < 8; i++)
                EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i));
    }
    for (u16 id = 2933; id <= 2969; id++)
        EXPECT(HasTrainerBeenFought(id));
}

TEST("Horizon M14: all original Kanto opponents scale independently of the retired defeat bits")
{
    NewGameInitData();
    StartWorldFixture();
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = MAP_GROUP(MAP_ROUTE3), .mapNum = MAP_NUM(MAP_ROUTE3)};
    // TESTING keeps 132 extra bytes. The release ELF is checked separately.
    EXPECT_EQ(sizeof(struct SaveBlock1), 14144 + 132);
    EXPECT_EQ(sizeof(gSaveBlock1Ptr->horizonSave), 1024);
    for (u16 id = 940; id <= 976; id++)
    {
        SetTrainerFlag(id);
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, id - 880));
    }
    for (u8 tier = 0; tier < 2; tier++)
    {
        u16 total = 0;
        for (u16 id = 979; id <= 1200; id++)
        {
            u8 size = GetTrainerPartySizeFromId(id);
            total += size;
            EXPECT(size && size <= PARTY_SIZE);
            EXPECT(!HasTrainerBeenFought(id));
            SetTrainerFlag(id);
            EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, id - 880));
            ClearTrainerFlag(id);
            for (u8 i = 0; i < size; i++)
            {
                struct TrainerMon mon = GetTrainerStructFromId(id)->party[i];
                HorizonRules_PrepareTrainerMon(&mon, id, i, size);
                EXPECT_EQ(mon.lvl, (tier ? 37 : 5) - min(3, size - i - 1));
            }
        }
        EXPECT_EQ(total, 543);
        if (!tier)
            for (u8 i = 0; i < 8; i++)
                EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_KANTO, i));
    }
    for (u16 id = 940; id <= 976; id++)
        EXPECT(HasTrainerBeenFought(id));
}

TEST("Horizon M14: Route 3 Continue refreshes residents and keeps the pickup before seven appended trainers")
{
    NewGameInitData();
    StartWorldFixture();
    ResetSpriteData();
    ResetObjectEvents();
    u8 group = MAP_GROUP(MAP_ROUTE3), num = MAP_NUM(MAP_ROUTE3);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = num};
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, num);
    gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
    LoadObjEventTemplatesFromHeader();
    InitMap();
    EXPECT_EQ(gMapHeader.events->objectEventCount, 10);
    const struct ObjectEventTemplate *rom = gMapHeader.events->objectEvents;
    struct ObjectEventTemplate *saved = gSaveBlock1Ptr->objectEventTemplates;
    FlagSet(rom[2].flagId);
    memset(saved, 0, 10 * sizeof(*saved));
    // The pickup must be restored by the original append boundary (index 1),
    // even though its index is outside the donor refresh mask.
    gSaveBlock1Ptr->pos = (struct Coords16){rom[1].x, rom[1].y};
    gPlayerAvatar.objectEventId = 0;
    gObjectEvents[0] = (struct ObjectEvent){
        .active = TRUE, .isPlayer = TRUE, .localId = OBJ_EVENT_ID_PLAYER,
        .currentCoords = {rom[1].x + MAP_OFFSET, rom[1].y + MAP_OFFSET},
    };
    HorizonM5_RestoreContinueObjects();
    for (u8 i = 0; i < 10; i++)
        EXPECT_EQ(memcmp(&saved[i], &rom[i], sizeof(*saved)), 0);
    EXPECT(FlagGet(rom[2].flagId));
    EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(2, num, group), OBJECT_EVENTS_COUNT);
    EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(3, num, group), OBJECT_EVENTS_COUNT);
    FlagClear(rom[2].flagId);
    ResetObjectEvents();
}

TEST("Horizon M9.4b: Battle Zone trainers own independent Sinnoh defeat slots")
{
    static const u16 trainers[] = {
        TRAINER_HORIZON_SINNOH_ROUTE_2020, TRAINER_HORIZON_SINNOH_ROUTE_2021,
        TRAINER_HORIZON_SINNOH_ROUTE_2022, TRAINER_HORIZON_SINNOH_ROUTE_2023,
        TRAINER_HORIZON_SINNOH_ROUTE_2024, TRAINER_HORIZON_SINNOH_ROUTE_2025,
        TRAINER_HORIZON_SINNOH_ROUTE_2026, TRAINER_HORIZON_SINNOH_ROUTE_2027,
    };
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_SINNOH_ROUTE225);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_SINNOH_ROUTE225);
    for (u8 i = 0; i < ARRAY_COUNT(trainers); i++)
    {
        EXPECT_EQ(GetTrainerPartySizeFromId(trainers[i]), 3);
        SetTrainerFlag(trainers[i]);
        EXPECT(HasTrainerBeenFought(trainers[i]));
        for (u8 j = 0; j < ARRAY_COUNT(trainers); j++)
            EXPECT_EQ(HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, 117 + j), i == j);
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_SINNOH_BARRY_LEGACY_SLOT));
        ClearTrainerFlag(trainers[i]);
        EXPECT(!HasTrainerBeenFought(trainers[i]));
    }
}

TEST("Horizon M9.4a: Regigigas accepts mixed party and storage, Ancient Key or world title after Sinnoh")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    ZeroPlayerPartyMons();
    FlagSet(FLAG_HORIZON_M94_ANCIENT_KEY);
    EXPECT(!HorizonSinnoh_CanWakeRegigigas());
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, 203, TRUE);
    EXPECT(HorizonSinnoh_CanWakeRegigigas());
    FlagClear(FLAG_HORIZON_M94_ANCIENT_KEY);
    HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, TRUE);
    EXPECT(HorizonSinnoh_CanWakeRegigigas());
    HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, FALSE);
    CreateMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_REGIROCK, 40, 1, OTID_STRUCT_PLAYER_ID);
    CreateMon(&gParties[B_TRAINER_PLAYER][1], SPECIES_REGICE, 40, 1, OTID_STRUCT_PLAYER_ID);
    EXPECT(!HorizonSinnoh_CanWakeRegigigas());
    CreateMon(&gParties[B_TRAINER_PLAYER][2], SPECIES_REGISTEEL, 40, 1, OTID_STRUCT_PLAYER_ID);
    *GetBoxedMonPtr(0, 0) = gParties[B_TRAINER_PLAYER][2].box;
    ZeroMonData(&gParties[B_TRAINER_PLAYER][2]);
    EXPECT(HorizonSinnoh_CanWakeRegigigas());
}

TEST("Horizon M16.6: Berry storage and cabin crossings preserve M5 limits")
{
    // TESTING has a larger SaveBlock1. The release size probe checks the
    // cartridge ABI, while both builds share the same Berry array.
    EXPECT_EQ(sizeof(gSaveBlock1Ptr->horizonSave), 1024);
    EXPECT_EQ(__builtin_offsetof(struct SaveBlock1, berryTrees), 0x1668);
    EXPECT_EQ(sizeof(struct BerryTree), 8);
    EXPECT_EQ(ARRAY_COUNT(gSaveBlock1Ptr->berryTrees), 128);
    EXPECT_EQ(HORIZON_M5_JOHTO2_COUNT, 92);
    EXPECT_EQ(MAP_JOHTO_SSAQUA_PLAYERS_ROOM, 0x4E4D);
    EXPECT_EQ(MAP_JOHTO_SSAQUA_ROOM_SE, 0x4E52);
    EXPECT_EQ(MAP_SINNOH_OLD_CHATEAU_SIDE_ROOM_2, 0x5438);
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    for (u16 room = MAP_JOHTO_SSAQUA_PLAYERS_ROOM; room <= MAP_JOHTO_SSAQUA_ROOM_SE; room++)
    {
        EXPECT(!HorizonM3_BlocksTransition(MAP_SSANNE_2F_CORRIDOR, room));
        EXPECT(!HorizonM3_BlocksTransition(room, MAP_SSANNE_2F_CORRIDOR));
    }
    EXPECT(HorizonM3_BlocksTransition(MAP_SSANNE_2F_CORRIDOR, MAP_JOHTO_ROUTE39_FARM_HOUSE));
}

TEST("Horizon M9.3: appended dungeon map IDs round trip through the Johto registry")
{
    for (u8 number = 24; number < HORIZON_M5_JOHTO2_COUNT; number++)
    {
        u8 group, map, region;
        EXPECT_EQ(HorizonWorld_GetRegionForMap(0x4E, number), HORIZON_REGION_JOHTO);
        u32 stable = HorizonWorld_GetStableIdForMap(0x4E, number);
        EXPECT(HorizonWorld_ResolveStableId(stable, &group, &map, &region));
        EXPECT_EQ(group, 0x4E);
        EXPECT_EQ(map, number);
        EXPECT_EQ(region, HORIZON_REGION_JOHTO);
    }
    EXPECT_EQ(HorizonWorld_GetRegionForMap(0x4E, 92), HORIZON_REGION_INVALID);
    EXPECT_EQ(HorizonWorld_GetStableIdForMap(0x4E, 92), HORIZON_STABLE_ID_INVALID);
    EXPECT(!HorizonWorld_ResolveStableId(0x01024E5Cu, NULL, NULL, NULL));
}

TEST("Horizon M9.3: every appended dungeon selects Johto with chart coordinates and bounded popup")
{
    u8 name[64];
    for (u8 number = 24; number < HORIZON_M5_JOHTO2_COUNT; number++)
    {
        const struct MapHeader *header = Overworld_GetMapHeaderByGroupAndId(0x4E, number);
        mapsec_u16_t section = header->regionMapSectionId;
        EXPECT_EQ(GetRegionMapType(section), REGION_MAP_JOHTO);
        EXPECT_GT(gRegionMapEntries[section].x, 0);
        if (section == MAPSEC_JOHTO_LAKE_OF_RAGE)
            EXPECT_EQ(gRegionMapEntries[section].y, 0);
        else
            EXPECT_GT(gRegionMapEntries[section].y, 0);
        EXPECT_LT(gRegionMapEntries[section].x, 28);
        EXPECT_LT(gRegionMapEntries[section].y, 15);
        EXPECT_EQ(gRegionMapEntries[section].width, section == MAPSEC_JOHTO_DARK_CAVE ? 2 : 1);
        bool32 tall = section == MAPSEC_JOHTO_RUINS_OF_ALPH || section == MAPSEC_JOHTO_UNION_CAVE
                   || section == MAPSEC_JOHTO_GOLDENROD_CITY || section == MAPSEC_JOHTO_ROUTE_39;
        EXPECT_EQ(gRegionMapEntries[section].height, tall ? 2 : 1);
        GetMapName(name, section, 0);
        EXPECT_LE(GetStringWidth(GetFontIdToFit(name, FONT_NORMAL, -1, 80), name, 0), 80);
    }
    EXPECT_EQ(gRegionMapEntries[MAPSEC_JOHTO_DARK_CAVE].x, 15);
    EXPECT_EQ(gRegionMapEntries[MAPSEC_JOHTO_DARK_CAVE].y, 4);
    EXPECT_EQ(gRegionMapEntries[MAPSEC_JOHTO_RUINS_OF_ALPH].x, 10);
    EXPECT_EQ(gRegionMapEntries[MAPSEC_JOHTO_RUINS_OF_ALPH].y, 5);
}

TEST("Horizon M10: Sinnoh landmarks follow the released section sentinel")
{
    EXPECT_EQ(MAPSEC_NONE, 440);
    EXPECT_EQ(MAPSEC_SINNOH_GREAT_MARSH_GATE, 441);
    EXPECT_EQ(MAPSEC_SINNOH_LOST_TOWER, 442);
    EXPECT_EQ(GetRegionMapType(MAPSEC_SINNOH_GREAT_MARSH_GATE), REGION_MAP_SINNOH);
    EXPECT_EQ(GetRegionMapType(MAPSEC_SINNOH_LOST_TOWER), REGION_MAP_SINNOH);
    EXPECT_EQ(gRegionMapEntries[MAPSEC_SINNOH_STARK_MOUNTAIN].y, 0);
    EXPECT_EQ(gRegionMapEntries[MAPSEC_SINNOH_FULLMOON_ISLAND].x, 2);
    EXPECT_EQ(gRegionMapEntries[MAPSEC_SINNOH_ROUTE_224].x, 22);
}

TEST("Horizon M9.2: grooming skips eggs, probes without mutation and caps friendship safely")
{
    u8 friendship = 70, egg = TRUE;
    NewGameInitData();
    ZeroPlayerPartyMons();
    gPartiesCount[B_TRAINER_PLAYER] = 0;
    gSpecialVar_0x8004 = 1;
    EXPECT_EQ(HorizonM5_GroomPartner(), 0);
    CreateMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_TOGEPI, 5, 1, OTID_STRUCT_PLAYER_ID);
    SetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_IS_EGG, &egg);
    SetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_FRIENDSHIP, &friendship);
    gPartiesCount[B_TRAINER_PLAYER] = 1;
    EXPECT_EQ(HorizonM5_GroomPartner(), 0);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_FRIENDSHIP), 70);
    CreateMon(&gParties[B_TRAINER_PLAYER][1], SPECIES_CHIKORITA, 5, 1, OTID_STRUCT_PLAYER_ID);
    SetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_FRIENDSHIP, &friendship);
    gPartiesCount[B_TRAINER_PLAYER] = 2;
    gSpecialVar_0x8004 = 0;
    EXPECT_EQ(HorizonM5_GroomPartner(), 2);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_FRIENDSHIP), 70);
    gSpecialVar_0x8004 = 1;
    EXPECT_EQ(HorizonM5_GroomPartner(), 2);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0], MON_DATA_FRIENDSHIP), 70);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_FRIENDSHIP), 80);
    friendship = 250;
    SetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_FRIENDSHIP, &friendship);
    EXPECT_EQ(HorizonM5_GroomPartner(), 2);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_FRIENDSHIP), 255);
    EXPECT_EQ(HorizonM5_GroomPartner(), 1);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][1], MON_DATA_FRIENDSHIP), 255);
}

TEST("Horizon M9.3: dungeon transitions open without weakening the Mt Silver gate")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    EXPECT(HorizonM2b_GetApproachScript(MAP_JOHTO_ROUTE31, 48, 9) == NULL);
    for (u8 number = 24; number < HORIZON_M5_JOHTO2_COUNT; number++)
    {
        u16 map = 0x4E00 | number;
        EXPECT(!HorizonM2b_BlocksMap(map));
        EXPECT(!HorizonM3_BlocksTransition(MAP_JOHTO_ROUTE31, map));
        EXPECT(!HorizonM3_BlocksTransition(map, MAP_JOHTO_ROUTE31));
    }
    EXPECT(!HorizonM3_BlocksTransition(MAP_KANTO_ROUTE28_LINK, MAP_JOHTO_MT_SILVER_OUTSIDE));
    EXPECT(!HorizonM3_BlocksTransition(MAP_JOHTO_MT_SILVER_OUTSIDE, MAP_KANTO_ROUTE28_LINK));
    EXPECT(!HorizonM3_BlocksTransition(MAP_JOHTO_MT_SILVER_3F, MAP_JOHTO_MT_SILVER_SUMMIT));
    EXPECT(!HorizonM3_BlocksTransition(MAP_JOHTO_MT_SILVER_SUMMIT, MAP_JOHTO_MT_SILVER_3F));
    EXPECT(HorizonKanto_BlocksTransition(MAP_KANTO_ROUTE28_LINK, MAP_JOHTO_MT_SILVER_OUTSIDE));
    for (u8 region = 0; region < 2; region++)
        for (u8 badge = 0; badge < 8; badge++)
            EXPECT(HorizonSave_GrantBadge(region, badge));
    EXPECT(HorizonKanto_BlocksTransition(MAP_KANTO_ROUTE28_LINK, MAP_JOHTO_MT_SILVER_OUTSIDE));
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_KANTO_ROUTE28_LINK, MAP_JOHTO_MT_SILVER_OUTSIDE));
}

TEST("Horizon M5: World Map reads landmark badges, pier visits, qualifications and titles")
{
    struct HorizonM5WorldMapStatus status;
    StartWorldFixture();
    HorizonM5_FormatWorldMapStatus(HORIZON_M5_LANDMARK_JOHTO, &status);
    EXPECT_EQ(StringCompare(status.title, COMPOUND_STRING("JOHTO  BADGES 0/8")), 0);
    EXPECT_EQ(StringCompare(status.detail, COMPOUND_STRING("HARBOR --")), 0);
    HorizonM5_FormatWorldMapStatus(HORIZON_M5_LANDMARK_STADIUM, &status);
    EXPECT_EQ(StringCompare(status.title, COMPOUND_STRING("WORLD STADIUM  LOCKED")), 0);
    EXPECT_EQ(StringCompare(status.detail, COMPOUND_STRING("QUALS 0/3  TITLES 0")), 0);

    EXPECT(HorizonEntry_InitFresh());
    static const u16 piers[] =
    {
        MAP_JOHTO_OLIVINE_HARBOR, MAP_SSANNE_EXTERIOR, MAP_SLATEPORT_CITY_HARBOR, MAP_SINNOH_CANALAVE_HARBOR
    };
    static const u8 *const titles[] =
    {
        COMPOUND_STRING("JOHTO  BADGES 4/8"), COMPOUND_STRING("KANTO  BADGES 5/8"),
        COMPOUND_STRING("HOENN  BADGES 6/8"), COMPOUND_STRING("SINNOH  BADGES 7/8")
    };
    static const u8 *const details[] =
    {
        COMPOUND_STRING("OLIVINE OK"), COMPOUND_STRING("VERMILION OK"),
        COMPOUND_STRING("SLATEPORT OK  HOENN OK"), COMPOUND_STRING("CANALAVE OK  SINNOH --")
    };
    EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN));
    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
    {
        for (u8 badge = 0; badge < 4 + region; badge++)
            EXPECT(HorizonSave_GrantBadge(region, badge));
        EXPECT(HorizonSave_SetFlag(region, HORIZON_ENTRY_ARRIVED, TRUE));
        EXPECT(HorizonSave_SetFlag(region, HORIZON_ENTRY_PROLOGUE, TRUE));
        EXPECT(HorizonEntry_DiscoverPier(piers[region]));
        HorizonM5_FormatWorldMapStatus(region, &status);
        EXPECT_EQ(StringCompare(status.title, titles[region]), 0);
        EXPECT_EQ(StringCompare(status.detail, details[region]), 0);
    }

    EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_RED));
    EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_SINNOH));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_TITLE_COUNT_FIRST_BIT + 2, TRUE));
    HorizonM5_FormatWorldMapStatus(HORIZON_M5_LANDMARK_INDIGO, &status);
    EXPECT_EQ(StringCompare(status.title, COMPOUND_STRING("INDIGO LEAGUE  J+K 9/16")), 0);
    EXPECT_EQ(StringCompare(status.detail, COMPOUND_STRING("RED OK")), 0);
    HorizonM5_FormatWorldMapStatus(HORIZON_M5_LANDMARK_STADIUM, &status);
    EXPECT_EQ(StringCompare(status.title, COMPOUND_STRING("WORLD STADIUM  OPEN")), 0);
    EXPECT_EQ(StringCompare(status.detail, COMPOUND_STRING("QUALS 3/3  TITLES 4")), 0);
}

TEST("Horizon M5: Long map names are terminated within the regional map buffer")
{
    const mapsec_u16_t section = MAPSEC_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_1F;
    const u8 *name = COMPOUND_STRING("ETERNA GALACTIC 1F");
    u8 guarded[sizeof(((struct RegionMap *)0)->mapSecName) + 2];
    const u8 capacities[] = {0, 1, 6, sizeof(guarded) - 2};

    EXPECT_LT(StringLength(name), sizeof(guarded) - 2);
    for (u8 test = 0; test < ARRAY_COUNT(capacities); test++)
    {
        u8 capacity = capacities[test];
        memset(guarded, 0xA5, sizeof(guarded));
        CopyBoundedMapName(guarded + 1, section, capacity);

        EXPECT_EQ(guarded[0], 0xA5);
        if (capacity > 0)
        {
            u8 length = min(capacity - 1, StringLength(name));
            EXPECT_EQ(memcmp(guarded + 1, name, length), 0);
            EXPECT_EQ(guarded[length + 1], EOS);
        }
        for (u8 i = capacity + 1; i < sizeof(guarded); i++)
            EXPECT_EQ(guarded[i], 0xA5);
    }
}

TEST("Horizon M5: World Map resolves all player landmarks and keeps Fly within the actual region")
{
    static const u16 maps[] =
    {
        [HORIZON_M5_LANDMARK_JOHTO] = MAP_JOHTO_NEW_BARK_TOWN,
        [HORIZON_M5_LANDMARK_KANTO] = MAP_PALLET_TOWN,
        [HORIZON_M5_LANDMARK_HOENN] = MAP_LITTLEROOT_TOWN,
        [HORIZON_M5_LANDMARK_SINNOH] = MAP_SINNOH_TWINLEAF_TOWN,
        [HORIZON_M5_LANDMARK_INDIGO] = MAP_JOHTO_INDIGO_PLATEAU,
        [HORIZON_M5_LANDMARK_STADIUM] = MAP_HORIZON_WORLD_STADIUM_PLAZA,
    };
    for (u8 from = 0; from < ARRAY_COUNT(maps); from++)
    {
        EXPECT_EQ(HorizonM5_WorldPlayerLandmark(MAP_GROUP(maps[from]), MAP_NUM(maps[from])), from);
        u8 region = from == HORIZON_M5_LANDMARK_INDIGO ? HORIZON_REGION_JOHTO : from;
        for (u8 to = 0; to < HORIZON_REGION_COUNT; to++)
            EXPECT_EQ(HorizonM5_IsLocalFlyDestination(maps[from], maps[to]), region == to);
        EXPECT(!HorizonM5_IsLocalFlyDestination(maps[from], maps[HORIZON_M5_LANDMARK_STADIUM]));
    }
    EXPECT_EQ(HorizonM5_WorldPlayerLandmark(MAP_GROUP(MAP_INDIGO_PLATEAU_EXTERIOR),
                                         MAP_NUM(MAP_INDIGO_PLATEAU_EXTERIOR)), HORIZON_M5_LANDMARK_INDIGO);
    EXPECT_EQ(HorizonM5_WorldPlayerLandmark(0xFF, 0xFF), HORIZON_REGION_INVALID);
}

TEST("Horizon M5: Fly refuses a visited remote town and treats regional browsing as read-only")
{
    static EWRAM_DATA struct RegionMap map = {0};
    NewGameInitData();
    StartWorldFixture();
    HorizonSave_GrantFieldAction(HORIZON_ACTION_FLY);
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_FLY));
    EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 5));
    gSaveBlock1Ptr->location = (struct WarpData){
        .mapGroup = MAP_GROUP(MAP_LITTLEROOT_TOWN), .mapNum = MAP_NUM(MAP_LITTLEROOT_TOWN)
    };
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_LITTLEROOT_TOWN), MAP_NUM(MAP_LITTLEROOT_TOWN));
    map.mapSecId = MAPSEC_LITTLEROOT_TOWN;
    map.horizonM5Browse = FALSE;
    FlagClear(FLAG_VISITED_LITTLEROOT_TOWN);
    EXPECT(!CanFlyToRegionMapDestination(&map));
    FlagSet(FLAG_VISITED_LITTLEROOT_TOWN);
    EXPECT(CanFlyToRegionMapDestination(&map));
    map.horizonM5Browse = TRUE;
    EXPECT(!CanFlyToRegionMapDestination(&map));
    map.horizonM5Browse = FALSE;
    map.mapSecId = MAPSEC_PALLET_TOWN;
    FlagSet(FLAG_VISITED_KANTO_PALLET_TOWN);
    EXPECT(!CanFlyToRegionMapDestination(&map));
}

TEST("Horizon M5: an M4 save restores the released residents on all five departure maps")
{
    static const u16 maps[] = {
        MAP_JOHTO_OLIVINE_HARBOR, MAP_KANTO_VERMILION_CITY_HARBOR_GATE, MAP_SLATEPORT_CITY_HARBOR,
        MAP_SINNOH_CANALAVE_HARBOR, MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F,
    };
    NewGameInitData();
    StartWorldFixture();
    for (u32 i = 0; i < ARRAY_COUNT(maps); i++)
    {
        u8 group = MAP_GROUP(maps[i]);
        u8 number = MAP_NUM(maps[i]);
        gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
        gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
        gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
        LoadObjEventTemplatesFromHeader();
        // Keep exercising the same unflagged residents as M16.3. Silver
        // follows the League attendant and is hidden until the tag victory.
        u8 index = gMapHeader.events->objectEventCount - 1;
        if (maps[i] == MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F)
            index--;
        const struct ObjectEventTemplate *resident = &gMapHeader.events->objectEvents[index];
        struct ObjectEventTemplate *saved = &gSaveBlock1Ptr->objectEventTemplates[index];
        InitMap();

        for (u8 scenario = 0; scenario < 4; scenario++)
        {
            bool8 templateRestored = scenario == 3;
            u8 blocker = templateRestored ? 0 : scenario;
            ResetSpriteData();
            ResetObjectEvents();
            // Some regional Continue hooks load the new templates first.
            *saved = templateRestored ? *resident : (struct ObjectEventTemplate){0};
            gSaveBlock1Ptr->pos.x = resident->x - (blocker != 1);
            gSaveBlock1Ptr->pos.y = resident->y;
            gObjectEvents[0].active = TRUE;
            gObjectEvents[0].isPlayer = blocker != 2;
            gObjectEvents[0].localId = blocker == 2 ? resident->localId + 1 : OBJ_EVENT_ID_PLAYER;
            gObjectEvents[0].currentCoords.x = resident->x + MAP_OFFSET - (blocker == 0);
            gObjectEvents[0].currentCoords.y = resident->y + MAP_OFFSET;

            HorizonM5_RestoreContinueObjects();
            EXPECT_EQ(saved->localId, resident->localId);
            EXPECT_EQ(saved->script, resident->script);
            u8 live = GetObjectEventIdByLocalIdAndMap(resident->localId, number, group);
            if (blocker != 0)
            {
                EXPECT_EQ(live, OBJECT_EVENTS_COUNT);
                continue;
            }
            EXPECT_LT(live, OBJECT_EVENTS_COUNT);
            EXPECT_EQ(gObjectEvents[live].currentCoords.x, resident->x + MAP_OFFSET);
            EXPECT_EQ(gObjectEvents[live].currentCoords.y, resident->y + MAP_OFFSET);
            EXPECT(gSprites[gObjectEvents[live].spriteId].inUse);

            *saved = (struct ObjectEventTemplate){0};
            HorizonM5_RestoreContinueObjects();
            EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(resident->localId, number, group), live);
            EXPECT_EQ(saved->localId, resident->localId);
        }
    }
}

TEST("Horizon M5: a retired Canalave attendant does not move onto the saved player")
{
    NewGameInitData();
    StartWorldFixture();
    ResetObjectEvents();
    u8 group = MAP_GROUP(MAP_SINNOH_CANALAVE_HARBOR);
    u8 number = MAP_NUM(MAP_SINNOH_CANALAVE_HARBOR);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
    gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
    gSaveBlock1Ptr->pos = (struct Coords16){9, 10};
    gObjectEvents[0] = (struct ObjectEvent){
        .active = TRUE, .isPlayer = TRUE, .localId = OBJ_EVENT_ID_PLAYER,
        .currentCoords = {9 + MAP_OFFSET, 10 + MAP_OFFSET},
    };
    gObjectEvents[1] = (struct ObjectEvent){
        .active = TRUE, .localId = 2, .mapGroup = group, .mapNum = number,
        .currentCoords = {10 + MAP_OFFSET, 12 + MAP_OFFSET},
    };

    HorizonM4_SyncSinnohMapObjects();

    EXPECT(!gObjectEvents[1].active);
    EXPECT_EQ(GetObjectEventIdByXY(9 + MAP_OFFSET, 10 + MAP_OFFSET), 0);
}

TEST("Horizon M5: Battle Pyramid Rest and Continue preserve generated trainer and item ball templates")
{
    const IntrFunc savedTimer3 = gIntrTable[2];
    const struct MapHeader previousHeader = gMapHeader;
    const struct WarpData previousLocation = gSaveBlock1Ptr->location;
    const u16 previousLayout = gSaveBlock1Ptr->mapLayoutId;
    IntrFunc unused;
    EXPECT(gFlashMemoryPresent);
    EXPECT_EQ(SetFlashTimerIntr(3, &gIntrTable[2]), 0);
    ClearSaveData();
    Save_ResetSaveCounters();
    NewGameInitData();
    StartWorldFixture();
    ResetObjectEvents();
    gSaveFileStatus = SAVE_STATUS_EMPTY;

    u8 group = MAP_GROUP(MAP_BATTLE_FRONTIER_BATTLE_PYRAMID_FLOOR);
    u8 number = MAP_NUM(MAP_BATTLE_FRONTIER_BATTLE_PYRAMID_FLOOR);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
    gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
    const u16 seeds[] = {0x1234, 0x5678, 0x9ABC, 0xDEF0};
    memcpy(gSaveBlock2Ptr->frontier.pyramidRandoms, seeds, sizeof(seeds));
    for (u8 i = 0; i < FRONTIER_PARTY_SIZE; i++)
        gSaveBlock2Ptr->frontier.selectedPartyMons[i] = i + 1;
    LoadBattlePyramidObjectEventTemplates();
    InitBattlePyramidMap(FALSE);

    struct ObjectEventTemplate before[OBJECT_EVENTS_COUNT];
    u8 count = GetNumBattlePyramidObjectEvents();
    EXPECT_LE(count, gMapHeader.events->objectEventCount);
    memcpy(before, gSaveBlock1Ptr->objectEventTemplates, count * sizeof(*before));

    // Rest pauses the challenge and writes a normal save.
    SaveMapView();
    PausePyramidChallenge();
    StringCopy(gSaveBlock2Ptr->playerName, COMPOUND_STRING("A"));
    EXPECT_EQ(TrySavingData(SAVE_NORMAL), SAVE_STATUS_OK);
    ClearSav1();
    ClearSav2();
    Save_ResetSaveCounters();
    EXPECT_EQ(LoadGameSave(SAVE_NORMAL), SAVE_STATUS_OK);
    EXPECT_EQ(gSaveBlock2Ptr->frontier.challengeStatus, CHALLENGE_STATUS_PAUSED);

    LoadBattlePyramidFloorObjectEventScripts();
    HorizonM5_RestoreContinueObjects();
    bool8 sawTrainer = FALSE;
    bool8 sawItemBall = FALSE;
    for (u8 i = 0; i < count; i++)
    {
        const struct ObjectEventTemplate *saved = &gSaveBlock1Ptr->objectEventTemplates[i];
        const struct ObjectEventTemplate *placeholder = &gMapHeader.events->objectEvents[i];
        EXPECT_EQ(before[i].localId, placeholder->localId);
        EXPECT_NE(before[i].script, placeholder->script);
        EXPECT_EQ(saved->graphicsId, before[i].graphicsId);
        EXPECT_EQ(saved->script, before[i].script);
        if (before[i].graphicsId == OBJ_EVENT_GFX_ITEM_BALL)
            sawItemBall = TRUE;
        else if (before[i].graphicsId != placeholder->graphicsId)
            sawTrainer = TRUE;
    }
    EXPECT(sawItemBall);
    EXPECT(sawTrainer);
    SetFlashTimerIntr(2, &unused);
    gIntrTable[2] = savedTimer3;
    gSaveFileStatus = SAVE_STATUS_EMPTY;
    // The test runner reuses the map header within a shard. Leaving the
    // Pyramid layout active redirects subsequent tests to the Pyramid Bag.
    gMapHeader = previousHeader;
    gSaveBlock1Ptr->location = previousLocation;
    gSaveBlock1Ptr->mapLayoutId = previousLayout;
}

TEST("Horizon M5: Canalave tucks the follower even when the Envoy is already spawned")
{
    NewGameInitData();
    StartWorldFixture();
    ResetSpriteData();
    ResetObjectEvents();
    u8 group = MAP_GROUP(MAP_SINNOH_CANALAVE_HARBOR);
    u8 number = MAP_NUM(MAP_SINNOH_CANALAVE_HARBOR);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(group, number);
    gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = group, .mapNum = number};
    LoadObjEventTemplatesFromHeader();
    InitMap();
    const struct ObjectEventTemplate *envoy = &gMapHeader.events->objectEvents[gMapHeader.events->objectEventCount - 1];
    struct Coords16 pier = {envoy->x + MAP_OFFSET, envoy->y + MAP_OFFSET};
    struct Coords16 approach = {pier.x - 1, pier.y};
    gPlayerAvatar.objectEventId = 0;
    gObjectEvents[0] = (struct ObjectEvent){
        .active = TRUE, .isPlayer = TRUE, .localId = OBJ_EVENT_ID_PLAYER,
        .currentCoords = pier, .currentElevation = 3,
    };
    gObjectEvents[1] = (struct ObjectEvent){
        .active = TRUE, .localId = envoy->localId, .mapGroup = group, .mapNum = number,
        .currentCoords = pier,
    };
    struct ObjectEvent *follower = &gObjectEvents[2];
    *follower = (struct ObjectEvent){
        .active = TRUE, .localId = OBJ_EVENT_ID_FOLLOWER, .graphicsId = OBJ_EVENT_GFX_ZIGZAGOON_1,
        .spriteId = 1, .currentCoords = pier, .previousCoords = pier,
    };

    HorizonM5_RestoreContinueObjects();
    EXPECT(!follower->invisible);
    EXPECT_EQ(follower->currentCoords.x, pier.x);
    EXPECT_EQ(follower->currentCoords.y, pier.y);

    gObjectEvents[0].currentCoords = approach;
    HorizonM5_RestoreContinueObjects();
    EXPECT(follower->invisible);
    EXPECT_EQ(follower->currentCoords.x, approach.x);
    EXPECT_EQ(follower->currentCoords.y, approach.y);
    EXPECT_EQ(follower->initialCoords.x, approach.x);
    EXPECT(follower->currentElevation == gObjectEvents[0].currentElevation);
    EXPECT_EQ(GetObjectEventIdByLocalIdAndMap(envoy->localId, number, group), 1);
    EXPECT_EQ(gObjectEvents[1].currentCoords.x, pier.x);
    EXPECT_EQ(gObjectEvents[1].currentCoords.y, pier.y);
}

TEST("Horizon M5: the Exp. Share describes the Bag toggle within the description window")
{
    static const struct WindowTemplate windows[] = {
        {.bg = 0, .width = 14, .height = 6, .baseBlock = 1},
        {.bg = 0, .width = 14, .height = 7, .baseBlock = 85},
        DUMMY_WIN_TEMPLATE
    };
    static const u8 colors[] = {TEXT_COLOR_TRANSPARENT, TEXT_COLOR_WHITE, TEXT_COLOR_LIGHT_GRAY};
    const u8 *description = GetItemDescription(ITEM_EXP_SHARE);
    EXPECT_EQ(StringCompare(description, COMPOUND_STRING("Use from Bag to\ntoggle party Exp.\nsharing ON or OFF.")), 0);
    // The Bag prints at (3, 1) in a 14x6 tile window with normal lettering.
    EXPECT_LE(GetStringWidth(FONT_NORMAL, description, 0), 14 * 8 - 3);
    EXPECT(InitWindows(windows));
    SetDefaultFontsPointer();
    for (u8 id = 0; id < 2; id++)
    {
        FillWindowPixelBuffer(id, PIXEL_FILL(0));
        AddTextPrinterParameterized4(id, FONT_NORMAL, 3, 1, 0, 0, colors, TEXT_SKIP_DRAW, description);
    }
    // The full-size render must match, with no pixels reaching the extra row.
    bool8 matched = memcmp(gWindows[0].tileData, gWindows[1].tileData, 14 * 6 * 32) == 0;
    bool8 lastLineDrawn = FALSE;
    for (u32 i = 14 * 5 * 32; i < 14 * 6 * 32; i++)
        lastLineDrawn |= gWindows[0].tileData[i] != 0;
    bool8 overflow = FALSE;
    for (u32 i = 14 * 6 * 32; i < 14 * 7 * 32; i++)
        overflow |= gWindows[1].tileData[i] != 0;
    FreeAllWindowBuffers();
    EXPECT(matched);
    EXPECT(lastLineDrawn);
    EXPECT(!overflow);
}

TEST("Horizon M5: card sockets and league ribbons follow regional bits independently")
{
    static const u8 masks[] = {0, 0x81, 0xFF};
    static const u8 regions[] = {HORIZON_REGION_JOHTO, HORIZON_REGION_KANTO,
                                 HORIZON_REGION_HOENN, HORIZON_REGION_SINNOH};
    StartWorldFixture();
    FlagClear(FLAG_SYS_GAME_CLEAR);
    for (u8 row = 0; row < ARRAY_COUNT(regions); row++)
    {
        u8 region = regions[row];
        for (u8 i = 0; i < ARRAY_COUNT(masks); i++)
        {
            for (u8 bit = 0; bit < 8; bit++)
            {
                bool8 earned = (masks[i] >> bit) & 1;
                if (earned)
                    HorizonSave_GrantBadge(region, bit);
                struct HorizonCareerIcon pin = HorizonM5_CardBadge(region, bit);
                EXPECT_EQ(pin.tile, earned ? 352 + 32 * row + 4 * bit : 496);
                EXPECT_EQ(pin.palette, earned ? 11 + row : 3);
            }
            EXPECT_EQ(HorizonSave_GetBadges(region), masks[i]);
            EXPECT(!HorizonM5_HasRegionGraduated(region));
            EXPECT_EQ(HorizonM5_CardRibbon(region).tile, 0);
        }
    }
    EXPECT(HorizonSave_ClearBadge(HORIZON_REGION_KANTO, 7));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE));
    EXPECT(HorizonM5_HasRegionGraduated(HORIZON_REGION_JOHTO));
    EXPECT(!HorizonM5_HasRegionGraduated(HORIZON_REGION_KANTO));
    EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_KANTO, 7));
    EXPECT(HorizonSave_ClearBadge(HORIZON_REGION_JOHTO, 0));
    EXPECT(!HorizonM5_HasRegionGraduated(HORIZON_REGION_JOHTO));
    EXPECT(HorizonM5_HasRegionGraduated(HORIZON_REGION_KANTO));
    EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 0));
    FlagSet(FLAG_SYS_GAME_CLEAR);
    EXPECT(!HorizonM5_HasRegionGraduated(HORIZON_REGION_SINNOH));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_SINNOH, 203, TRUE));
    for (u8 row = 0; row < ARRAY_COUNT(regions); row++)
    {
        EXPECT(HorizonM5_HasRegionGraduated(regions[row]));
        EXPECT_EQ(HorizonM5_CardRibbon(regions[row]).tile, 500 + row);
        EXPECT_EQ(HorizonM5_CardRibbon(regions[row]).palette, 11 + row);
    }
    EXPECT(!HorizonM5_HasRegionGraduated(HORIZON_REGION_INVALID));
    FlagClear(FLAG_SYS_GAME_CLEAR);
}

TEST("Horizon M5: card seal palettes and trophy distinguish every qualification and title tier")
{
    static const u8 palettes[] = {11, 13, 14};
    static const u8 titles[] = {0, 1, 2, 255};
    for (u8 mask = 0; mask < 8; mask++)
    {
        StartWorldFixture();
        for (u8 seal = 0; seal < 3; seal++)
            if (mask & (1 << seal))
                EXPECT(HorizonSave_GrantQualification(seal));
        for (u8 seal = 0; seal < 3; seal++)
        {
            struct HorizonCareerIcon pin = HorizonM5_CardSeal(seal);
            struct HorizonCareerIcon preview = HorizonM5_CardSealPreview(seal);
            EXPECT_EQ(preview.tile, 480 + 4 * seal);
            EXPECT_EQ(preview.palette, palettes[seal]);
            EXPECT_EQ(pin.tile, preview.tile);
            EXPECT_EQ(pin.palette, mask & (1 << seal) ? palettes[seal] : 3);
        }
    }
    for (u8 i = 0; i < ARRAY_COUNT(titles); i++)
    {
        StartWorldFixture();
        for (u8 bit = 0; bit < 8; bit++)
            if (titles[i] & (1 << bit))
                EXPECT(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_TITLE_COUNT_FIRST_BIT + bit, TRUE));
        EXPECT_EQ(HorizonM5_GetTitleCount(), titles[i]);
        EXPECT_EQ(HorizonM5_CardTrophy().tile, 492);
        EXPECT_EQ(HorizonM5_CardTrophy().palette, 3);
        if (titles[i])
        {
            EXPECT(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, TRUE));
            EXPECT_EQ(HorizonM5_CardTrophy().tile, titles[i] == 1 ? 492 : 504);
            EXPECT_EQ(HorizonM5_CardTrophy().palette, 11);
        }
    }
}

TEST("Horizon M5: Trainer Card career lines track badges, qualifications, titles and Exp. Share")
{
    SetBagItemsPointers();
    gSaveBlock2Ptr->encryptionKey = 0;
    ClearBag();
    StartWorldFixture();
    u8 lines[HORIZON_M5_CAREER_LINE_COUNT][HORIZON_M5_CAREER_LINE_LENGTH];
    HorizonM5_FormatCareerSummary(lines);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_BADGES], COMPOUND_STRING("BADGES  0/32")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_JOHTO_KANTO], COMPOUND_STRING("JOHTO 0/8   KANTO 0/8")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_HOENN_SINNOH], COMPOUND_STRING("HOENN 0/8   SINNOH 0/8")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_TARGET], COMPOUND_STRING("TARGET LEVEL   T = 5")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_QUALIFICATIONS], COMPOUND_STRING("QUALIFICATIONS  0/3")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_EARNED], COMPOUND_STRING("RED --   HOENN --   SINNOH --")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_WORLD_TITLES], COMPOUND_STRING("WORLD TITLES  0")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_EXP_SHARE], COMPOUND_STRING("EXP. SHARE  LOCKED")), 0);
    EXPECT_EQ(HorizonM5_CareerTitleTier(), 0);

    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        for (u8 badge = 0; badge <= region; badge++)
            EXPECT(HorizonSave_GrantBadge(region, 7 - badge));
    EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN));
    HorizonM5_FormatCareerSummary(lines);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_BADGES], COMPOUND_STRING("BADGES  10/32")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_JOHTO_KANTO], COMPOUND_STRING("JOHTO 1/8   KANTO 2/8")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_HOENN_SINNOH], COMPOUND_STRING("HOENN 3/8   SINNOH 4/8")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_TARGET], COMPOUND_STRING("TARGET LEVEL   T = 43")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_QUALIFICATIONS], COMPOUND_STRING("QUALIFICATIONS  1/3")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_EARNED], COMPOUND_STRING("RED --   HOENN OK   SINNOH --")), 0);
    EXPECT_EQ(HorizonM5_CareerTitleTier(), 1);

    EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_RED));
    HorizonM5_FormatCareerSummary(lines);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_TARGET], COMPOUND_STRING("TARGET LEVEL   T = 47")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_QUALIFICATIONS], COMPOUND_STRING("QUALIFICATIONS  2/3")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_EARNED], COMPOUND_STRING("RED OK   HOENN OK   SINNOH --")), 0);
    EXPECT_EQ(HorizonM5_CareerTitleTier(), 1);

    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        for (u8 badge = 0; badge < 8; badge++)
            EXPECT(HorizonSave_GrantBadge(region, badge));
    EXPECT(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_SINNOH));
    EXPECT_EQ(HorizonM5_CareerTitleTier(), 1);
    EXPECT(AddBagItem(ITEM_EXP_SHARE, 1));
    HorizonSave_SetExpShareEnabled(TRUE);
    HorizonM5_FormatCareerSummary(lines);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_BADGES], COMPOUND_STRING("BADGES  32/32")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_JOHTO_KANTO], COMPOUND_STRING("JOHTO 8/8   KANTO 8/8")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_HOENN_SINNOH], COMPOUND_STRING("HOENN 8/8   SINNOH 8/8")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_TARGET], COMPOUND_STRING("TARGET LEVEL   T = 78")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_QUALIFICATIONS], COMPOUND_STRING("QUALIFICATIONS  3/3")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_EARNED], COMPOUND_STRING("RED OK   HOENN OK   SINNOH OK")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_EXP_SHARE], COMPOUND_STRING("EXP. SHARE  ON")), 0);

    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, TRUE));
    for (u8 bit = 0; bit < HORIZON_M5_TITLE_COUNT_BITS; bit++)
        EXPECT(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_TITLE_COUNT_FIRST_BIT + bit, TRUE));
    HorizonSave_SetExpShareEnabled(FALSE);
    HorizonM5_FormatCareerSummary(lines);
    EXPECT_EQ(HorizonM5_CareerTitleTier(), 2);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_WORLD_TITLES], COMPOUND_STRING("WORLD TITLES  255")), 0);
    EXPECT_EQ(StringCompare(lines[HORIZON_M5_CAREER_EXP_SHARE], COMPOUND_STRING("EXP. SHARE  OFF")), 0);
    for (u8 i = 0; i < ARRAY_COUNT(lines); i++)
        EXPECT_LE(GetStringWidth(FONT_NORMAL, lines[i], 0), 224 - 27);
}

TEST("Horizon M5: all six World contenders retain their authored competitive parties")
{
    static const u8 levels[][PARTY_SIZE] = {
        {80, 80, 81, 81, 82, 82}, {80, 80, 81, 81, 82, 82},
        {83, 83, 84, 84, 85, 85}, {83, 83, 84, 84, 85, 85},
        {86, 86, 87, 87, 87, 88}, {88, 88, 89, 89, 89, 90},
    };
    const u64 ai = AI_FLAG_SMART_TRAINER | AI_FLAG_ACE_POKEMON | AI_FLAG_HP_AWARE | AI_FLAG_TRY_TO_2HKO;
    struct Pokemon party[PARTY_SIZE] = {0};
    StartWorldFixture();
    gSaveBlock1Ptr->location.mapGroup = 0;
    gSaveBlock1Ptr->location.mapNum = 0;
    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    for (u16 id = TRAINER_HORIZON_WORLD_FIRST; id <= TRAINER_HORIZON_WORLD_LAST; id++)
    {
        const struct Trainer *trainer = GetTrainerStructFromId(id);
        EXPECT_EQ(GetTrainerPartySizeFromId(id), PARTY_SIZE);
        EXPECT_EQ(GetTrainerBattleType(id), TRAINER_BATTLE_TYPE_SINGLES);
        EXPECT_EQ(trainer->aiFlags & ai, ai);
        for (u8 i = 0; i < ARRAY_COUNT(trainer->items); i++)
            EXPECT_EQ(trainer->items[i], ITEM_NONE);
        SetTrainerFlag(id);
        EXPECT(!HasTrainerBeenFought(id));
        Test_CreateNPCTrainerParty(party, id);
        for (u8 slot = 0; slot < PARTY_SIZE; slot++)
        {
            const struct TrainerMon *authored = &trainer->party[slot];
            struct Pokemon *mon = &party[slot];
            u16 species = GetMonData(mon, MON_DATA_SPECIES);
            EXPECT_EQ(species, authored->species);
            EXPECT_EQ(species, NationalPokedexNumToSpecies(SpeciesToNationalPokedexNum(species)));
            EXPECT(HorizonRules_IsAllowedSpecies(species));
            EXPECT(!gSpeciesInfo[species].isSubLegendary);
            EXPECT(!gSpeciesInfo[species].isRestrictedLegendary);
            EXPECT(!gSpeciesInfo[species].isMythical);
            EXPECT_EQ(GetMonData(mon, MON_DATA_LEVEL), levels[id - TRAINER_HORIZON_WORLD_FIRST][slot]);
            EXPECT_EQ(authored->lvl, GetMonData(mon, MON_DATA_LEVEL));
            EXPECT_EQ(GetMonData(mon, MON_DATA_FRIENDSHIP), MAX_FRIENDSHIP);
            EXPECT_NE(GetItemHoldEffect(authored->heldItem), HOLD_EFFECT_NONE);
            EXPECT_EQ(GetMonData(mon, MON_DATA_HELD_ITEM), authored->heldItem);
            EXPECT_EQ(GetNature(mon), authored->nature);
            EXPECT_NE(authored->ability, ABILITY_NONE);
            EXPECT_LT(authored->ability, ABILITIES_COUNT_GEN4);
            EXPECT_EQ(GetMonAbility(mon), authored->ability);
            EXPECT(gSpeciesInfo[species].abilities[0] == authored->ability
                || gSpeciesInfo[species].abilities[1] == authored->ability);
            for (u8 move = 0; move < MAX_MON_MOVES; move++)
            {
                EXPECT_GT(authored->moves[move], MOVE_NONE);
                EXPECT_LT(authored->moves[move], MOVES_COUNT_GEN4);
                EXPECT_EQ(GetMonData(mon, MON_DATA_MOVE1 + move), authored->moves[move]);
                EXPECT_EQ(GetMonData(mon, MON_DATA_PP1 + move), GetMovePP(authored->moves[move]));
            }
            static const u8 evFields[] = {
                MON_DATA_HP_EV, MON_DATA_ATK_EV, MON_DATA_DEF_EV, MON_DATA_SPATK_EV, MON_DATA_SPDEF_EV, MON_DATA_SPEED_EV
            };
            u16 totalEvs = 0;
            EXPECT(authored->ev != NULL);
            for (u8 stat = 0; stat < ARRAY_COUNT(evFields); stat++)
            {
                EXPECT_EQ(GetMonData(mon, MON_DATA_HP_IV + stat), 31);
                EXPECT_EQ(GetMonData(mon, evFields[stat]), authored->ev[stat]);
                totalEvs += authored->ev[stat];
            }
            EXPECT_LE(totalEvs, 510);
        }
    }

    // The species guard also covers a malformed native template.
    struct TrainerMon illegal = {
        .species = SPECIES_PIKACHU_STARTER, .heldItem = ITEM_LIGHT_BALL, .moves = {MOVE_VOLT_TACKLE}
    };
    HorizonRules_PrepareTrainerMon(&illegal, TRAINER_HORIZON_WORLD_RED, 5, PARTY_SIZE);
    EXPECT(HorizonRules_IsAllowedSpecies(illegal.species));
    EXPECT_EQ(illegal.lvl, 90);
    EXPECT_EQ(illegal.heldItem, ITEM_LIGHT_BALL);
    EXPECT_EQ(illegal.moves[0], MOVE_VOLT_TACKLE);
}

TEST("Horizon M5: the 13 Hoenn trainers scale parties in all five badge tiers")
{
    static const u16 ids[] = {
        TRAINER_ROXANNE_1, TRAINER_BRAWLY_1, TRAINER_WATTSON_1, TRAINER_FLANNERY_1,
        TRAINER_NORMAN_1, TRAINER_WINONA_1, TRAINER_TATE_AND_LIZA_1, TRAINER_JUAN_1,
        TRAINER_SIDNEY, TRAINER_PHOEBE, TRAINER_GLACIA, TRAINER_DRAKE, TRAINER_WALLACE
    };
    static const u8 tierBadges[] = {0, 4, 8, 16, 24};
    static const u8 regions[] = {HORIZON_REGION_KANTO, HORIZON_REGION_SINNOH, HORIZON_REGION_JOHTO};
    for (u8 tier = 0; tier < ARRAY_COUNT(tierBadges); tier++)
    {
        StartWorldFixture();
        for (u8 badge = 0; badge < tierBadges[tier]; badge++)
            EXPECT(HorizonSave_GrantBadge(regions[badge / 8], badge % 8));
        EXPECT_EQ(HorizonSave_GetTotalBadges(), tierBadges[tier]);
        EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_HOENN), 0);

        for (u8 i = 0; i < ARRAY_COUNT(ids); i++)
        {
            struct Pokemon party[PARTY_SIZE] = {0};
            u16 id = ids[i];
            bool8 doubles = id == TRAINER_TATE_AND_LIZA_1;
            gBattleTypeFlags = BATTLE_TYPE_TRAINER | (doubles ? BATTLE_TYPE_DOUBLE : 0);
            const struct HorizonTrainerRoster *roster = HorizonM5_GetHoennRoster(id);
            EXPECT(roster != NULL);
            const struct HorizonTrainerTeam *team = &roster->teams[tier];
            EXPECT_EQ(team->size, tier + 2);
            Test_CreateNPCTrainerParty(party, id);
            if (doubles)
                EXPECT_EQ(GetTrainerBattleType(id), TRAINER_BATTLE_TYPE_DOUBLES);
            for (u8 slot = 0; slot < team->size; slot++)
            {
                u16 species = GetMonData(&party[slot], MON_DATA_SPECIES);
                EXPECT(HorizonRules_IsAllowedSpecies(species));
                EXPECT_EQ(SpeciesToNationalPokedexNum(species), team->nationalDex[slot]);
                u8 distance = min(3, team->size - slot - 1);
                EXPECT_EQ(GetMonData(&party[slot], MON_DATA_LEVEL),
                          HorizonRules_OpponentLevel(tierBadges[tier], 0, roster->role, i < 8, distance));
            }
            for (u8 slot = team->size; slot < PARTY_SIZE; slot++)
                EXPECT_EQ(GetMonData(&party[slot], MON_DATA_SPECIES), SPECIES_NONE);
        }
    }
}

TEST("Horizon M5: Hoenn gym rematches use the leader rosters and owned badges")
{
    StartWorldFixture();
    for (u8 badge = 0; badge < 8; badge++)
    {
        EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, badge));
        EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, badge));
        EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, badge));
    }

    // At 25 badges, the prospective and non-prospective Gym levels differ.
    for (u8 count = 24; count <= 25; count++)
    {
        EXPECT_EQ(HorizonSave_GetTotalBadges(), count);
        for (u16 id = TRAINER_ROXANNE_2; id <= TRAINER_JUAN_5; id++)
        {
            u16 leader = TRAINER_ROXANNE_1 + (id - TRAINER_ROXANNE_2) / 4;
            EXPECT_EQ(HorizonM5_GetHoennRoster(id), HorizonM5_GetHoennRoster(leader));
            const struct HorizonTrainerTeam *team = HorizonRules_GetTrainerTeam(id);
            EXPECT(team != NULL);
            EXPECT_EQ(team->size, PARTY_SIZE);
            bool8 doubles = GetTrainerBattleType(id) == TRAINER_BATTLE_TYPE_DOUBLES;
            if (leader == TRAINER_TATE_AND_LIZA_1)
                EXPECT(doubles);
            gBattleTypeFlags = BATTLE_TYPE_TRAINER | (doubles ? BATTLE_TYPE_DOUBLE : 0);
            struct Pokemon party[PARTY_SIZE] = {0};
            Test_CreateNPCTrainerParty(party, id);
            for (u8 slot = 0; slot < PARTY_SIZE; slot++)
            {
                u16 species = GetMonData(&party[slot], MON_DATA_SPECIES);
                EXPECT_EQ(SpeciesToNationalPokedexNum(species), team->nationalDex[slot]);
                u8 distance = min(3, PARTY_SIZE - slot - 1);
                EXPECT_EQ(GetMonData(&party[slot], MON_DATA_LEVEL),
                          HorizonRules_OpponentLevel(count, 0, HORIZON_OPPONENT_GYM, FALSE, distance));
            }
        }
        if (count == 24)
            EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_KANTO, 0));
    }
}

TEST("Horizon M5: regional league AI uses Ace Pokemon, HP Aware and Smart Mon Choices and Sidney keeps Force Setup First Turn")
{
    static const u16 ids[] = {
        TRAINER_SIDNEY, TRAINER_PHOEBE, TRAINER_GLACIA, TRAINER_DRAKE, TRAINER_WALLACE,
        TRAINER_WILL, TRAINER_KOGA, TRAINER_BRUNO, TRAINER_KAREN, TRAINER_LANCE,
        TRAINER_HORIZON_SINNOH_AARON, TRAINER_HORIZON_SINNOH_BERTHA, TRAINER_HORIZON_SINNOH_FLINT,
        TRAINER_HORIZON_SINNOH_LUCIAN, TRAINER_HORIZON_SINNOH_CYNTHIA, TRAINER_HORIZON_KANTO_RED
    };
    const u64 expected = AI_FLAG_BASIC_TRAINER | AI_FLAG_ACE_POKEMON | AI_FLAG_HP_AWARE | AI_FLAG_SMART_MON_CHOICES;
    for (u8 i = 0; i < ARRAY_COUNT(ids); i++)
        EXPECT_EQ(GetTrainerAIFlagsFromId(ids[i]) & expected, expected);
    EXPECT(GetTrainerAIFlagsFromId(TRAINER_SIDNEY) & AI_FLAG_FORCE_SETUP_FIRST_TURN);
}

static void FinishRounds(bool8 alternate)
{
    const u16 opponents[] = {
        alternate ? TRAINER_HORIZON_WORLD_BLUE : TRAINER_HORIZON_WORLD_STEVEN,
        alternate ? TRAINER_HORIZON_WORLD_WALLACE : TRAINER_HORIZON_WORLD_LANCE,
        TRAINER_HORIZON_WORLD_CYNTHIA, TRAINER_HORIZON_WORLD_RED
    };
    for (u8 i = 0; i < ARRAY_COUNT(opponents); i++)
    {
        EXPECT_EQ(HorizonM5_GetBracketState(), i + 1);
        EXPECT_EQ(HorizonM5_CurrentOpponent(), opponents[i]);
        EXPECT(!HorizonM5_RecordRoundWin(TRAINER_NONE));
        EXPECT(HorizonM5_RecordRoundWin(opponents[i]));
        EXPECT(!HorizonM5_RecordRoundWin(opponents[i]));
    }
    EXPECT_EQ(HorizonM5_GetBracketState(), HORIZON_M5_HALL_PENDING);
    EXPECT_EQ(HorizonM5_CurrentOpponent(), TRAINER_NONE);
}

TEST("Horizon M5: every qualification order unlocks T 78 and the canonical first bracket")
{
    for (u8 first = 0; first < HORIZON_QUALIFICATION_COUNT; first++)
    {
        for (u8 step = 1; step <= 2; step++)
        {
            StartWorldFixture();
            u8 mask = 0;
            for (u8 i = 0; i < HORIZON_QUALIFICATION_COUNT; i++)
            {
                EXPECT_EQ(HorizonM5_GetMissingQualificationMask(), 7 ^ mask);
                EXPECT(!HorizonM5_HasAllQualifications());
                EXPECT(!HorizonM5_CanEnterChampionship());
                EXPECT(!HorizonM5_BeginBracket(HORIZON_M5_SEED_AUTO));
                EXPECT_NE(HorizonRules_Target(0, i), 78);
                u8 qual = (first + step * i) % HORIZON_QUALIFICATION_COUNT;
                EXPECT(HorizonSave_GrantQualification(qual));
                mask |= 1 << qual;
            }
            EXPECT(HorizonM5_HasAllQualifications());
            EXPECT(HorizonM5_CanEnterChampionship());
            EXPECT_EQ(HorizonM5_GetMissingQualificationMask(), 0);
            EXPECT_EQ(HorizonRules_Target(0, HorizonSave_GetQualificationCount()), 78);
            gSpecialVar_0x8004 = HORIZON_M5_SEED_ALTERNATE;
            EXPECT(HorizonM5_SpecialBeginBracket());
            EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_STATE), HORIZON_M5_ROUND_1);
            EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_SEED), HORIZON_M5_SEED_CANONICAL);
            EXPECT(!HorizonM5_CanEnterChampionship());
            EXPECT(!HorizonM5_CompleteChampionship());
            FinishRounds(FALSE);
            EXPECT(!HorizonM5_IsWorldChampion());
            EXPECT(HorizonM5_CompleteChampionship());
            EXPECT(!HorizonM5_CompleteChampionship());
            EXPECT(HorizonM5_IsWorldChampion());
            EXPECT_EQ(HorizonM5_GetTitleCount(), 1);
        }
    }
}

TEST("Horizon M5: recording a World round win requires the native outcome and opponent")
{
    StartWorldFixture();
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_HORIZON_WORLD_STADIUM_QUARTERFINAL);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_HORIZON_WORLD_STADIUM_QUARTERFINAL);
    for (u8 qual = 0; qual < HORIZON_QUALIFICATION_COUNT; qual++)
        EXPECT(HorizonSave_GrantQualification(qual));
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_CANONICAL));
    u16 opponent = HorizonM5_CurrentOpponent();
    gSpecialVar_0x8004 = opponent;
    TRAINER_BATTLE_PARAM.opponentA = opponent;
    gBattleOutcome = B_OUTCOME_LOST;
    EXPECT(!HorizonM5_SpecialRecordRoundWin());
    EXPECT_EQ(HorizonM5_GetBracketState(), HORIZON_M5_ROUND_1);

    gBattleOutcome = B_OUTCOME_WON;
    TRAINER_BATTLE_PARAM.opponentA = TRAINER_HORIZON_WORLD_BLUE;
    EXPECT(!HorizonM5_SpecialRecordRoundWin());
    EXPECT_EQ(HorizonM5_GetBracketState(), HORIZON_M5_ROUND_1);

    gSpecialVar_0x8004 = TRAINER_NONE;
    TRAINER_BATTLE_PARAM.opponentA = opponent;
    EXPECT(HorizonM5_SpecialRecordRoundWin());
    EXPECT_EQ(HorizonM5_GetBracketState(), HORIZON_M5_ROUND_2);
    EXPECT(!HorizonM5_SpecialRecordRoundWin());
}

TEST("Horizon M5: the Plaza appends at 0x5306 and opens with three qualifications")
{
    NewGameInitData();
    StartWorldFixture();
    EXPECT_EQ(MAP_HORIZON_WORLD_STADIUM_PLAZA, 0x5306);
    EXPECT(HorizonM5_IsStadiumMap(0x53, 6));
    EXPECT(!HorizonM5_IsStadiumMap(0x53, 7));
    EXPECT_EQ(HorizonWorld_GetRegionForMap(0x53, 6), HORIZON_REGION_INVALID);
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = 0x53, .mapNum = 6};
    EXPECT(HorizonM4_ShouldSkipSavedMapView());

    for (u8 qual = 0; qual < HORIZON_QUALIFICATION_COUNT; qual++)
    {
        EXPECT(HorizonM5_BlocksStadiumEntry(MAP_HORIZON_WORLD_STADIUM_PLAZA));
        EXPECT(HorizonM5_BlocksStadiumEntry(MAP_HORIZON_WORLD_STADIUM_LOBBY));
        EXPECT(HorizonSave_GrantQualification(qual));
    }
    EXPECT(!HorizonM5_BlocksStadiumEntry(MAP_HORIZON_WORLD_STADIUM_PLAZA));
    EXPECT(!HorizonM5_BlocksStadiumEntry(MAP_HORIZON_WORLD_STADIUM_LOBBY));
    EXPECT(HorizonM5_BlocksStadiumEntry(MAP_HORIZON_WORLD_STADIUM_QUARTERFINAL));
}

TEST("Horizon M5: both Stadium captains charter back to the recorded departure")
{
    static const u16 maps[] = {MAP_HORIZON_WORLD_STADIUM_LOBBY, MAP_HORIZON_WORLD_STADIUM_PLAZA};
    const u16 departure = MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F;

    for (u32 i = 0; i < ARRAY_COUNT(maps); i++)
    {
        NewGameInitData();
        StartWorldFixture();
        u8 number = MAP_NUM(maps[i]);
        gMapHeader = *Overworld_GetMapHeaderByGroupAndId(HORIZON_M5_STADIUM_GROUP, number);
        gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = HORIZON_M5_STADIUM_GROUP, .mapNum = number};
        VarSet(VAR_HORIZON_WORLD_RETURN, departure);
        gSpecialVar_0x8004 = 4;
        EXPECT(HorizonM5_SpecialCharterReturn());
        EXPECT(GetDestinationWarpMapHeader() == Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(departure), MAP_NUM(departure)));
        // The script-driven release verifier completes the queued warp.
        ResetTasks();
    }
}

TEST("Horizon M5: trainer whiteout resets the bracket and allows immediate re-entry")
{
    NewGameInitData();
    StartWorldFixture();
    for (u8 qual = 0; qual < HORIZON_QUALIFICATION_COUNT; qual++)
        EXPECT(HorizonSave_GrantQualification(qual));
    EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, 0));
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_CANONICAL));
    FinishRounds(FALSE);
    EXPECT(HorizonM5_CompleteChampionship());
    EXPECT(HorizonM5_MarkFirstRewardClaimed());
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_ALTERNATE));
    EXPECT(HorizonM5_RecordRoundWin(TRAINER_HORIZON_WORLD_BLUE));
    EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_STATE), HORIZON_M5_ROUND_2);
    EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_SEED), HORIZON_M5_SEED_ALTERNATE);
    EXPECT(!HorizonM5_CanEnterChampionship());

    gBattleTypeFlags = BATTLE_TYPE_TRAINER;
    TRAINER_BATTLE_PARAM.opponentA = TRAINER_HORIZON_WORLD_WALLACE;
    gBattleOutcome = B_OUTCOME_LOST;
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_HORIZON_WORLD_STADIUM_SEMIFINAL);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_HORIZON_WORLD_STADIUM_SEMIFINAL);
    SetLastHealLocationWarp(HEAL_LOCATION_OLDALE_TOWN);
    DoWhiteOut();

    EXPECT_EQ(gSaveBlock1Ptr->location.mapGroup, MAP_GROUP(MAP_HORIZON_WORLD_STADIUM_LOBBY));
    EXPECT_EQ(gSaveBlock1Ptr->location.mapNum, MAP_NUM(MAP_HORIZON_WORLD_STADIUM_LOBBY));
    EXPECT_EQ(HorizonSave_GetHealLocation(HORIZON_REGION_HOENN), HEAL_LOCATION_OLDALE_TOWN);
    EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_STATE), HORIZON_M5_IDLE);
    EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_SEED), HORIZON_M5_SEED_CANONICAL);
    EXPECT_EQ(HorizonM5_GetTitleCount(), 1);
    EXPECT(HorizonM5_IsWorldChampion());
    EXPECT(HorizonM5_HasClaimedFirstReward());
    EXPECT_EQ(HorizonSave_GetQualificationMask(), 7);
    EXPECT(HorizonSave_HasBadge(HORIZON_REGION_SINNOH, 0));
    EXPECT(HorizonM5_CanEnterChampionship());
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_AUTO));
    EXPECT_EQ(HorizonM5_CurrentOpponent(), TRAINER_HORIZON_WORLD_BLUE);
}

TEST("Horizon M5: forfeiting clears the bracket and preserves earlier titles")
{
    StartWorldFixture();
    for (u8 qual = 0; qual < HORIZON_QUALIFICATION_COUNT; qual++)
        EXPECT(HorizonSave_GrantQualification(qual));
    EXPECT(HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, 0));
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_CANONICAL));
    EXPECT(HorizonM5_RecordRoundWin(TRAINER_HORIZON_WORLD_STEVEN));
    EXPECT(!HorizonM5_BeginBracket(HORIZON_M5_SEED_CANONICAL));
    HorizonM5_AbortOrLoseBracket();
    EXPECT_EQ(HorizonM5_GetBracketState(), HORIZON_M5_IDLE);
    EXPECT_EQ(HorizonM5_GetTitleCount(), 0);
    EXPECT(!HorizonM5_MarkFirstRewardClaimed());

    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_AUTO));
    FinishRounds(FALSE);
    EXPECT(HorizonM5_CompleteChampionship());
    EXPECT(HorizonM5_MarkFirstRewardClaimed());
    EXPECT(!HorizonM5_MarkFirstRewardClaimed());
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_AUTO));
    EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_SEED), HORIZON_M5_SEED_ALTERNATE);
    FinishRounds(TRUE);
    HorizonM5_AbortOrLoseBracket();
    EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_STATE), HORIZON_M5_IDLE);
    EXPECT_EQ(VarGet(VAR_HORIZON_WORLD_SEED), HORIZON_M5_SEED_CANONICAL);
    EXPECT(!HorizonM5_CompleteChampionship());
    EXPECT_EQ(HorizonM5_GetTitleCount(), 1);
    EXPECT(HorizonM5_IsWorldChampion());
    EXPECT(HorizonM5_HasClaimedFirstReward());
    EXPECT_EQ(HorizonSave_GetQualificationMask(), 7);
    EXPECT(HorizonSave_HasBadge(HORIZON_REGION_SINNOH, 0));
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_ALTERNATE));
    FinishRounds(TRUE);
    EXPECT(HorizonM5_CompleteChampionship());
    EXPECT_EQ(HorizonM5_GetTitleCount(), 2);
}

TEST("HZSV v3 FLASH round-trips the World Champion title, reward, and active bracket")
{
    const IntrFunc savedTimer3 = gIntrTable[2];
    IntrFunc unused;
    EXPECT(gFlashMemoryPresent);
    EXPECT_EQ(SetFlashTimerIntr(3, &gIntrTable[2]), 0);
    ClearSaveData();
    Save_ResetSaveCounters();
    NewGameInitData();
    gSaveFileStatus = SAVE_STATUS_EMPTY;
    StartWorldFixture();
    gSaveBlock1Ptr->location = (struct WarpData){.mapGroup = HORIZON_M5_STADIUM_GROUP, .mapNum = 0};
    gSaveBlock1Ptr->mapLayoutId = Overworld_GetMapHeaderByGroupAndId(HORIZON_M5_STADIUM_GROUP, 0)->mapLayoutId;
    EXPECT(HorizonSave_SetDifficulty(HORIZON_DIFFICULTY_EXPERT));
    HorizonSave_SetFollowerHidden(TRUE);
    EXPECT(HorizonSave_SetMythicalFlag(31, TRUE));
    for (u8 qual = 0; qual < HORIZON_QUALIFICATION_COUNT; qual++)
        EXPECT(HorizonSave_GrantQualification(qual));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M5_FLAG_WORLD_CHAMPION, TRUE));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_M5_TITLE_COUNT_FIRST_BIT, TRUE));
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_CANONICAL));
    FinishRounds(FALSE);
    EXPECT(HorizonM5_CompleteChampionship());
    EXPECT(HorizonM5_MarkFirstRewardClaimed());
    EXPECT(HorizonM5_BeginBracket(HORIZON_M5_SEED_AUTO));
    EXPECT(HorizonM5_RecordRoundWin(TRAINER_HORIZON_WORLD_BLUE));
    StringCopy(gSaveBlock2Ptr->playerName, COMPOUND_STRING("A"));
    EXPECT_EQ(TrySavingData(SAVE_NORMAL), SAVE_STATUS_OK);
    ClearSav1();
    Save_ResetSaveCounters();
    EXPECT_EQ(LoadGameSave(SAVE_NORMAL), SAVE_STATUS_OK);
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    EXPECT_EQ(sizeof(gSaveBlock1Ptr->horizonSave), 1024);
    EXPECT_EQ(HorizonSave_GetDifficulty(), HORIZON_DIFFICULTY_EXPERT);
    EXPECT(HorizonSave_GetFollowerHidden());
    EXPECT(HorizonSave_GetMythicalFlag(31));
    EXPECT(HorizonM5_IsWorldChampion());
    EXPECT(HorizonM5_HasClaimedFirstReward());
    EXPECT_EQ(HorizonM5_GetTitleCount(), 1);
    EXPECT_EQ(HorizonM5_CurrentOpponent(), TRAINER_HORIZON_WORLD_WALLACE);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M5_FLAG_WORLD_CHAMPION));
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_M5_TITLE_COUNT_FIRST_BIT));
    SetFlashTimerIntr(2, &unused);
    gIntrTable[2] = savedTimer3;
    gSaveFileStatus = SAVE_STATUS_EMPTY;
}

TEST("Horizon M5 EvolutionRenameMon updates EN and DE default names while preserving custom and foreign nicknames")
{
    static const u8 sDeChikorita[POKEMON_NAME_LENGTH + 1] = _("Endivie");
    static const u8 sCustomBlatt[POKEMON_NAME_LENGTH + 1] = _("Blatt");
    struct Pokemon mon;
    u8 nickname[POKEMON_NAME_LENGTH + 6];
    u8 lang;

    // 1. Native EN default name ("Chikorita") evolves to "Bayleef".
    CreateMon(&mon, SPECIES_CHIKORITA, 16, 1, OTID_STRUCT_PLAYER_ID);
    EvolutionRenameMon(&mon, SPECIES_CHIKORITA, SPECIES_BAYLEEF);
    GetMonData(&mon, MON_DATA_NICKNAME, nickname);
    EXPECT_EQ(StringCompare(nickname, GetSpeciesName(SPECIES_BAYLEEF)), 0);

    // 2. German default name ("Endivie") with GAME_LANGUAGE evolves to EN "Bayleef".
    CreateMon(&mon, SPECIES_CHIKORITA, 16, 1, OTID_STRUCT_PLAYER_ID);
    SetMonData(&mon, MON_DATA_NICKNAME, sDeChikorita);
    EvolutionRenameMon(&mon, SPECIES_CHIKORITA, SPECIES_BAYLEEF);
    GetMonData(&mon, MON_DATA_NICKNAME, nickname);
    EXPECT_EQ(StringCompare(nickname, GetSpeciesName(SPECIES_BAYLEEF)), 0);

    // 3. Distinct custom nickname ("Blatt") is preserved on evolution.
    CreateMon(&mon, SPECIES_CHIKORITA, 16, 1, OTID_STRUCT_PLAYER_ID);
    SetMonData(&mon, MON_DATA_NICKNAME, sCustomBlatt);
    EvolutionRenameMon(&mon, SPECIES_CHIKORITA, SPECIES_BAYLEEF);
    GetMonData(&mon, MON_DATA_NICKNAME, nickname);
    EXPECT_EQ(StringCompare(nickname, sCustomBlatt), 0);

    // 4. Foreign-language mons (LANGUAGE_JAPANESE and LANGUAGE_FRENCH) keep their names unchanged.
    {
        u8 before[POKEMON_NAME_LENGTH + 6];
        CreateMon(&mon, SPECIES_CHIKORITA, 16, 1, OTID_STRUCT_PLAYER_ID);
        lang = LANGUAGE_JAPANESE;
        SetMonData(&mon, MON_DATA_LANGUAGE, &lang);
        SetMonData(&mon, MON_DATA_NICKNAME, sDeChikorita);
        GetMonData(&mon, MON_DATA_NICKNAME, before);
        EvolutionRenameMon(&mon, SPECIES_CHIKORITA, SPECIES_BAYLEEF);
        GetMonData(&mon, MON_DATA_NICKNAME, nickname);
        EXPECT_EQ(StringCompare(nickname, before), 0);
        EXPECT_NE(StringCompare(nickname, GetSpeciesName(SPECIES_BAYLEEF)), 0);

        CreateMon(&mon, SPECIES_CHIKORITA, 16, 1, OTID_STRUCT_PLAYER_ID);
        lang = LANGUAGE_FRENCH;
        SetMonData(&mon, MON_DATA_LANGUAGE, &lang);
        SetMonData(&mon, MON_DATA_NICKNAME, sDeChikorita);
        EvolutionRenameMon(&mon, SPECIES_CHIKORITA, SPECIES_BAYLEEF);
        GetMonData(&mon, MON_DATA_NICKNAME, nickname);
        EXPECT_EQ(StringCompare(nickname, sDeChikorita), 0);
    }
}
#endif
