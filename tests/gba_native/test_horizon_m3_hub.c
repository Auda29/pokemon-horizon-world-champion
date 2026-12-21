#include "global.h"

#ifdef HORIZON_M3_HUB
#include "test/test.h"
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
#include "horizon_gba_m4.h"
#include "horizon_gba_m3.h"
#include "main.h"
#include "new_game.h"
#include "overworld.h"
#include "palette.h"
#include "play_time.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "script.h"
#include "sound.h"
#ifdef HORIZON_M5_WORLD
#include "m4a.h"
#endif
#include "string_util.h"
#include "task.h"
#include "battle.h"
#include "battle_setup.h"

enum
{
    JOHTO = HORIZON_REGION_JOHTO,
    KANTO = HORIZON_REGION_KANTO,
    HOENN = HORIZON_REGION_HOENN,
    SINNOH = HORIZON_REGION_SINNOH,
};

struct FieldSpot
{
    u16 map;
    s8 x, y;
    enum Direction facing;
};

static const u16 sArrivals[] = {
    MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_2F,
    MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F,
    MAP_INSIDE_OF_TRUCK,
    MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_2F,
};

static const struct FieldSpot sPiers[] = {
#ifdef HORIZON_M5_WORLD
    [JOHTO] = {MAP_JOHTO_OLIVINE_HARBOR, 18, 6, DIR_NORTH},
#else
#ifdef HORIZON_M4_JOHTO_MAPS
    [JOHTO] = {MAP_JOHTO_OLIVINE_HARBOR, 27, 23, DIR_NORTH},
#else
    [JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN, 26, 17, DIR_NORTH},
#endif
#endif
#ifdef HORIZON_M5_WORLD
    [KANTO] = {MAP_SSANNE_EXTERIOR, 32, 9, DIR_WEST},
#elif defined(HORIZON_M4_KANTO_MAPS)
    [KANTO] = {MAP_SSANNE_EXTERIOR, 32, 10, DIR_NORTH},
#else
    [KANTO] = {MAP_PALLET_TOWN, 10, 19, DIR_EAST},
#endif
#ifdef HORIZON_M4_HOENN
    [HOENN] = {MAP_SLATEPORT_CITY_HARBOR, 11, 13, DIR_NORTH},
#else
    [HOENN] = {MAP_ROUTE104, 13, 51, DIR_SOUTH},
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    [SINNOH] = {HORIZON_SINNOH_HARBOR, 10, 10, DIR_NORTH},
#else
    [SINNOH] = {MAP_SINNOH_ROUTE219, 13, 19, DIR_WEST},
#endif
};

static const struct FieldSpot sHouses[] = {
#ifdef HORIZON_M5_WORLD
    [JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F, 2, 3, DIR_NORTH},
    [KANTO] = {MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F, 8, 3, DIR_SOUTH},
#else
    [JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN_PLAYERS_HOUSE_1F, 6, 8, DIR_NORTH},
    [KANTO] = {MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F, 5, 8, DIR_NORTH},
#endif
    [HOENN] = {MAP_LITTLEROOT_TOWN_BRENDANS_HOUSE_1F, 2, 7, DIR_NORTH},
#ifdef HORIZON_M5_WORLD
    [SINNOH] = {MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F, 2, 4, DIR_NORTH},
#else
    [SINNOH] = {MAP_SINNOH_TWINLEAF_TOWN_GUEST_HOUSE_1F, 5, 8, DIR_NORTH},
#endif
};

static const struct FieldSpot sProfessors[] = {
#ifdef HORIZON_M5_WORLD
    [JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 6, 4, DIR_NORTH},
#else
    [JOHTO] = {MAP_JOHTO_NEW_BARK_TOWN_ELMS_LAB, 6, 6, DIR_NORTH},
#endif
    [KANTO] = {MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB, 6, 4, DIR_NORTH},
};

extern const u8 HorizonM3_Text_TravelLocked[];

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

static void Finish(void)
{
    for (u32 frame = 0; frame < 2400 && !Ready(); frame++)
        Frame(frame % 12 == 0 ? A_BUTTON : 0);
    EXPECT(Ready());
}

static bool8 FinishWatching(const u8 *text)
{
    bool8 saw = FALSE;
    for (u32 frame = 0; frame < 2400 && !Ready(); frame++)
    {
        saw |= !IsFieldMessageBoxHidden()
            && StringCompareN(gStringVar4, text, StringLength(text)) == 0;
        Frame(frame % 12 == 0 ? A_BUTTON : 0);
    }
    EXPECT(Ready());
    return saw;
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

static void Start(u8 home)
{
#ifdef HORIZON_M5_WORLD
    // Headless scenarios share a sound driver. Reset it before simulating a
    // new game so stale BGM state cannot hold the next ferry's fade-out.
    m4aSoundInit();
    InitMapMusic();
#endif
    HorizonM3_SelectStartRegion(home);
    Sav2_ClearSetDefault();
    NewGameInitData();
    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_FAST;
    HorizonM3_SelectStartRegion(JOHTO);
    EXPECT_EQ(HorizonSave_GetStartRegion(), home);
    EXPECT_EQ(CurrentMap(), sArrivals[home]);
    EXPECT(HorizonSave_GetFlag(home, HORIZON_ENTRY_ARRIVED));
}

static void Load(struct FieldSpot spot)
{
    if (gMain.callback2 == CB2_Overworld)
        CleanupOverworldWindowsAndTilemaps();
    SetWarpDestination(MAP_GROUP(spot.map), MAP_NUM(spot.map), WARP_ID_NONE, spot.x, spot.y);
    WarpIntoMap();
    ResetInitialPlayerAvatarState();
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_LoadMap);
    for (u32 frame = 0; frame < 45; frame++)
        Frame(0);
    Finish();
    ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], spot.facing);
}

static void WaitForMenu(void)
{
    for (u32 frame = 0; frame < 1000 && gSpecialVar_Result != 0xFF; frame++)
        Frame(frame % 12 == 0 ? A_BUTTON : 0);
    EXPECT_EQ(gSpecialVar_Result, 0xFF);
    for (u32 frame = 0; frame < 18; frame++)
        Frame(0);
}

static void Select(u8 index)
{
    for (u8 i = 0; i < index; i++)
    {
        Frame(DPAD_DOWN);
        Frame(0);
    }
    Frame(A_BUTTON);
    Frame(0);
}

static void To(u8 source, u8 target)
{
    WaitForMenu();
    Select(target - (target > source));
}

static void AcceptGuestReturn(void)
{
    WaitForMenu();
#ifdef HORIZON_M5_WORLD
    // Headless Task_Fanfare skips the normal BGM resume. Let the ferry
    // fade the music as it would on the cartridge.
    m4aMPlayContinue(&gMPlayInfo_BGM);
#endif
    Select(0);
}

static void StartInteraction(void)
{
    gSpecialVar_Result = 0;
    Frame(A_BUTTON);
    EXPECT(!Ready());
}

static void SeedRegion(u8 region)
{
    EXPECT(HorizonEntry_Arrive(sArrivals[region]));
    EXPECT(HorizonSave_SetFlag(region, HORIZON_ENTRY_PROLOGUE, TRUE));
}

TEST("Horizon M3 hub: every directed pair reaches its prologue and later docks at the physical pier")
{
    u8 from, to;
    PARAMETRIZE_LABEL("%s", "New Bark to Pallet") { from = JOHTO; to = KANTO; }
    PARAMETRIZE_LABEL("%s", "New Bark to Route 104") { from = JOHTO; to = HOENN; }
    PARAMETRIZE_LABEL("%s", "Johto to Sinnoh") { from = JOHTO; to = SINNOH; }
    PARAMETRIZE_LABEL("%s", "Pallet to New Bark") { from = KANTO; to = JOHTO; }
    PARAMETRIZE_LABEL("%s", "Pallet to Route 104") { from = KANTO; to = HOENN; }
    PARAMETRIZE_LABEL("%s", "Kanto to Sinnoh") { from = KANTO; to = SINNOH; }
    PARAMETRIZE_LABEL("%s", "Route 104 to New Bark") { from = HOENN; to = JOHTO; }
    PARAMETRIZE_LABEL("%s", "Route 104 to Pallet") { from = HOENN; to = KANTO; }
    PARAMETRIZE_LABEL("%s", "Hoenn to Sinnoh") { from = HOENN; to = SINNOH; }
    PARAMETRIZE_LABEL("%s", "Sinnoh to Johto") { from = SINNOH; to = JOHTO; }
    PARAMETRIZE_LABEL("%s", "Sinnoh to Kanto") { from = SINNOH; to = KANTO; }
    PARAMETRIZE_LABEL("%s", "Sinnoh to Hoenn") { from = SINNOH; to = HOENN; }
    u8 home = to == JOHTO ? KANTO : JOHTO;
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    if (to == SINNOH && from == KANTO)
        home = KANTO;
#endif

    Start(home);
    for (u8 badge = 0; badge < 4; badge++)
        EXPECT(HorizonSave_GrantBadge(home, badge));
    EXPECT(HorizonM3_GrantPass(home));
    SeedRegion(from);
    Load(sPiers[from]);
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    if (to == SINNOH)
    {
        EXPECT(HorizonSave_SetFlag(to, HORIZON_ENTRY_AUTHORIZED, FALSE));
        StartInteraction();
        To(from, to);
        EXPECT(FinishWatching(HorizonM3_Text_TravelLocked));
        EXPECT_EQ(CurrentMap(), sPiers[from].map);
        EXPECT(!HorizonSave_GetFlag(to, HORIZON_ENTRY_ARRIVED));
        EXPECT(HorizonSave_SetFlag(to, HORIZON_ENTRY_AUTHORIZED, TRUE));
    }
#endif
    StartInteraction();
    To(from, to);
    Finish();
    EXPECT_EQ(CurrentMap(), sArrivals[to]);
    EXPECT(HorizonSave_GetFlag(to, HORIZON_ENTRY_ARRIVED));
    EXPECT_EQ(HorizonEntry_RegionalDestination(to), sArrivals[to]);
    EXPECT_EQ(HorizonEntry_RegionalDestination(from), sPiers[from].map);

    EXPECT(HorizonSave_SetFlag(to, HORIZON_ENTRY_PROLOGUE, TRUE));
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    if (to == SINNOH)
    {
        EXPECT(!HorizonEntry_DiscoverPier(MAP_SINNOH_ROUTE219));
        EXPECT(!HorizonEntry_HasDiscoveredPier(SINNOH));
        EXPECT_EQ(HorizonEntry_RegionalDestination(to), sArrivals[to]);
    }
#endif
    Load(sPiers[to]);
    StartInteraction();
    To(to, from);
    Finish();
    EXPECT_EQ(CurrentMap(), sPiers[from].map);
    EXPECT_EQ(HorizonEntry_RegionalDestination(to), sPiers[to].map);

    Load(sPiers[from]);
    StartInteraction();
    To(from, to);
    Finish();
    EXPECT_EQ(CurrentMap(), sPiers[to].map);
    CloseField();
}

TEST("Horizon M3 hub: three badges and four without pass refuse; the home professor unlocks travel")
{
    u8 home;
    PARAMETRIZE_LABEL("%s", "Elm") { home = JOHTO; }
    PARAMETRIZE_LABEL("%s", "Oak") { home = KANTO; }
    u8 guest = home == JOHTO ? KANTO : JOHTO;
    Start(home);
    EXPECT(!HorizonEntry_IsGuest(home));
    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        EXPECT_EQ(HorizonEntry_IsGuest(region), region != home);
    EXPECT(HorizonSave_SetFlag(home, HORIZON_ENTRY_STARTER, TRUE));
    SeedRegion(home);
    for (u8 badge = 0; badge < 3; badge++)
        EXPECT(HorizonSave_GrantBadge(home, badge));

    Load(sProfessors[home]);
    StartInteraction();
    Finish();
    EXPECT(!HorizonSave_GetFlag(home, HORIZON_ENTRY_PASS));
    Load(sPiers[home]);
    for (u8 badges = 3; badges <= 4; badges++)
    {
        StartInteraction();
        To(home, guest);
        EXPECT(FinishWatching(HorizonM3_Text_TravelLocked));
        EXPECT_EQ(CurrentMap(), sPiers[home].map);
        EXPECT(!HorizonSave_GetFlag(guest, HORIZON_ENTRY_ARRIVED));
        if (badges == 3)
            EXPECT(HorizonSave_GrantBadge(home, 3));
    }
    Load(sProfessors[home]);
    StartInteraction();
    Finish();
    EXPECT(HorizonSave_GetFlag(home, HORIZON_ENTRY_PASS));
    for (u8 i = 0; i < HORIZON_REGION_COUNT; i++)
        EXPECT(HorizonSave_GetFlag(i, HORIZON_ENTRY_AUTHORIZED));
    Load(sPiers[home]);
    StartInteraction();
    To(home, guest);
    Finish();
    EXPECT_EQ(CurrentMap(), sArrivals[guest]);
    CloseField();
}

TEST("Horizon M3 hub: Mom heals and each guest host can return before the pier with no authorization")
{
    u8 guest, home = JOHTO;
#ifdef HORIZON_M4_HOENN
    bool8 homePier = TRUE;
    PARAMETRIZE_LABEL("%s", "Littleroot with no discovered home harbor") { guest = HOENN; homePier = FALSE; }
#endif
    PARAMETRIZE_LABEL("%s", "New Bark") { guest = JOHTO; home = KANTO; }
    PARAMETRIZE_LABEL("%s", "Pallet") { guest = KANTO; }
    PARAMETRIZE_LABEL("%s", "Littleroot") { guest = HOENN; }
    PARAMETRIZE_LABEL("%s", "Twinleaf to Johto") { guest = SINNOH; }
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    PARAMETRIZE_LABEL("%s", "Twinleaf to Kanto") { guest = SINNOH; home = KANTO; }
#endif
    Start(home);
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    CreateRandomMon(mon, SPECIES_PIDGEY, 8);
    CalculatePlayerPartyCount();
#ifdef HORIZON_M5_WORLD
    // The opening mother heals after the home lab has handed out a starter.
    EXPECT(HorizonSave_SetFlag(home, HORIZON_ENTRY_STARTER, TRUE));
#endif
    u16 hp = 1;
    SetMonData(mon, MON_DATA_HP, &hp);

    Load(sHouses[home]);
    StartInteraction();
    Finish();
    EXPECT_EQ(CurrentMap(), sHouses[home].map);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
#ifdef HORIZON_M5_WORLD
    // Resume after the headless home heal as in AcceptGuestReturn.
    m4aMPlayContinue(&gMPlayInfo_BGM);
#endif
#ifdef HORIZON_M4_HOENN
    if (homePier)
#endif
        EXPECT(HorizonEntry_DiscoverPier(sPiers[home].map));

    EXPECT(HorizonSave_SetFlag(guest, HORIZON_ENTRY_AUTHORIZED, TRUE));
    EXPECT(HorizonEntry_Arrive(sArrivals[guest]));
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    if (guest == SINNOH)
        EXPECT(HorizonSave_AddReachedTransfer(guest, 0x04000002u));
#endif
    EXPECT(HorizonSave_SetFlag(guest, HORIZON_ENTRY_AUTHORIZED, FALSE));
    EXPECT(!HorizonSave_GetFlag(home, HORIZON_ENTRY_PASS));
    if (guest == HOENN)
        VarSet(VAR_LITTLEROOT_INTRO_STATE, 7);
    SetMonData(mon, MON_DATA_HP, &hp);
    Load(sHouses[guest]);
    StartInteraction();
    AcceptGuestReturn();
#ifndef HORIZON_M4_HOENN
    To(guest, home);
#endif
    Finish();
#ifdef HORIZON_M4_HOENN
    if (!homePier)
    {
        EXPECT_EQ(CurrentMap(), MAP_JOHTO_NEW_BARK_TOWN);
        EXPECT(!HorizonEntry_HasDiscoveredPier(home));
    }
    else
#endif
        EXPECT_EQ(CurrentMap(), sPiers[home].map);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
    EXPECT_EQ(HorizonEntry_RegionalDestination(guest), sArrivals[guest]);
#ifdef HORIZON_M4_HOENN
    EXPECT(HorizonSave_SetFlag(guest, HORIZON_ENTRY_PROLOGUE, TRUE));
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    if (guest == SINNOH)
    {
        EXPECT(HorizonSave_HasReachedTransfer(guest, 0x04000002u));
        EXPECT(!HorizonEntry_HasDiscoveredPier(guest));
        Load(sPiers[guest]);
        EXPECT(HorizonEntry_HasDiscoveredPier(guest));
        EXPECT(HorizonSave_HasReachedTransfer(guest, 0x04015256u));
    }
#endif
    EXPECT(HorizonEntry_DiscoverPier(sPiers[guest].map));
    EXPECT_EQ(HorizonEntry_CheckReturn(sArrivals[guest], HorizonEntry_RegionalDestination(home)), HORIZON_ENTRY_INVALID);
    SetMonData(mon, MON_DATA_HP, &hp);
    Load(sHouses[guest]);
    StartInteraction();
    extern const u8 HorizonM4_Text_GuestUseHarbor[];
    const u8 *harborDirections = HorizonM4_Text_GuestUseHarbor;
#ifdef HORIZON_M5_WORLD
    extern const u8 HorizonM8_Text_KantoHarbor[];
    if (guest == KANTO)
        harborDirections = HorizonM8_Text_KantoHarbor;
#endif
    EXPECT(FinishWatching(harborDirections));
    EXPECT_EQ(CurrentMap(), sHouses[guest].map);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
#endif
    CloseField();
}

static void TryStarterHandoff(u8 region, u8 selection, bool8 expected)
{
    if (region == HOENN)
    {
        // Birch's native chooser calls this before starting the rescue battle.
        EXPECT_EQ(HorizonEntry_GiveHoennRescueStarter(selection), expected);
    }
    else
    {
#ifdef HORIZON_M5_WORLD
        if (region == JOHTO || region == KANTO)
        {
            // Oak's physical order is Bulbasaur, Squirtle, Charmander.
            static const u8 oakX[] = {8, 10, 9};
            struct FieldSpot ball = sProfessors[region];
            ball.x = region == JOHTO ? 8 + selection : oakX[selection];
            ball.y = 5;
            Load(ball);
            StartInteraction();
            Finish();
            return;
        }
#endif
        StartInteraction();
        WaitForMenu();
        Select(selection);
#ifdef HORIZON_M5_WORLD
        if (region == SINNOH && expected)
        {
            // The case hands straight into Barry's battle, even when the partner went to the PC.
            for (u32 frame = 0; frame < 8000 && !Ready(); frame++)
                Frame(frame % 8 == 0 ? A_BUTTON : 0);
            EXPECT(Ready());
            EXPECT_EQ(gBattleOutcome, B_OUTCOME_WON);
            EXPECT(HorizonSave_GetFlag(SINNOH, HORIZON_ENTRY_BARRY_BATTLED));
            EXPECT(HorizonSave_GetTrainerDefeated(SINNOH, TRAINER_HORIZON_BARRY));
            ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], DIR_NORTH);
            return;
        }
#endif
        Finish();
    }
}

TEST("Horizon M3 hub: full party and PC reject each regional starter atomically, then retry once")
{
    u8 region;
    PARAMETRIZE_LABEL("%s", "Elm") { region = JOHTO; }
    PARAMETRIZE_LABEL("%s", "Oak") { region = KANTO; }
    PARAMETRIZE_LABEL("%s", "Birch") { region = HOENN; }
    PARAMETRIZE_LABEL("%s", "Lake Verity") { region = SINNOH; }
    static const u16 retrySpecies[] = {
        [JOHTO] = SPECIES_TOTODILE,
        [KANTO] = SPECIES_SQUIRTLE,
        [HOENN] = SPECIES_MUDKIP,
        [SINNOH] = SPECIES_PIPLUP,
    };
    u8 home = region == JOHTO ? KANTO : JOHTO;
    Start(home);
    EXPECT(HorizonSave_SetFlag(region, HORIZON_ENTRY_AUTHORIZED, TRUE));
    EXPECT(HorizonEntry_Arrive(sArrivals[region]));
    for (u8 i = 0; i < PARTY_SIZE; i++)
        CreateRandomMon(&gParties[B_TRAINER_PLAYER][i], SPECIES_PIDGEY, 8);
    CalculatePlayerPartyCount();
    for (u8 box = 0; box < TOTAL_BOXES_COUNT; box++)
        for (u8 slot = 0; slot < IN_BOX_COUNT; slot++)
            *GetBoxedMonPtr(box, slot) = gParties[B_TRAINER_PLAYER][0].box;
    EXPECT_EQ(TOTAL_BOXES_COUNT * IN_BOX_COUNT, 420);
    if (region == SINNOH)
    {
        EXPECT(HorizonEntry_AdvanceSinnoh(HORIZON_ENTRY_TV_WATCHED));
        EXPECT(HorizonEntry_AdvanceSinnoh(HORIZON_ENTRY_BARRY_VISITED));
        EXPECT(HorizonSave_SetFlag(SINNOH, HORIZON_ENTRY_INTRO, TRUE));
#ifdef HORIZON_M5_WORLD
        Load((struct FieldSpot){ MAP_SINNOH_LAKE_VERITY, 38, 37, DIR_NORTH });
#else
        Load((struct FieldSpot){ MAP_SINNOH_LAKE_VERITY, 45, 48, DIR_NORTH });
#endif
    }
    else if (region != HOENN)
    {
        Load(sProfessors[region]);
    }

    u8 before[HORIZON_SAVE_BYTES];
    memcpy(before, gSaveBlock1Ptr->horizonSave, sizeof(before));
    TryStarterHandoff(region, 1, FALSE);
    EXPECT_EQ(memcmp(before, gSaveBlock1Ptr->horizonSave, sizeof(before)), 0);
    EXPECT_EQ(HorizonEntry_GetChoice(region), 0);
    EXPECT(!HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER));
    EXPECT_EQ(CountPartyMons(), PARTY_SIZE);
    for (u8 box = 0; box < TOTAL_BOXES_COUNT; box++)
        EXPECT_EQ(CountMonsInBox(box), IN_BOX_COUNT);

#ifdef HORIZON_M5_WORLD
    if (region == SINNOH)
    {
        EXPECT(!HorizonSave_GetFlag(SINNOH, HORIZON_ENTRY_BARRY_BATTLED));
        EXPECT(!HasTrainerBeenFought(TRAINER_HORIZON_BARRY));
        CreateRandomMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_RAYQUAZA, 50);
        SetMonMoveSlot(&gParties[B_TRAINER_PLAYER][0], MOVE_THUNDERBOLT, 0);
        InitTrainerBattleParameter();
        gBattleOutcome = 0;
    }
#endif
    ZeroBoxMonAt(TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 1);
    TryStarterHandoff(region, 2, TRUE);
    EXPECT_EQ(GetBoxMonDataAt(TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 1, MON_DATA_SPECIES), retrySpecies[region]);
    EXPECT_EQ(HorizonEntry_GetChoice(region), 3);
    EXPECT(HorizonSave_GetFlag(region, HORIZON_ENTRY_INTRO));
    EXPECT(HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER));
    if (region == KANTO)
    {
        EXPECT(HorizonSave_GetFlag(KANTO, HORIZON_ENTRY_PROLOGUE));
        EXPECT(IsNationalPokedexEnabled());
    }

    ZeroBoxMonAt(TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 2);
    if (region == HOENN)
    {
        EXPECT(!HorizonEntry_GiveHoennRescueStarter(2));
    }
    else
    {
#ifdef HORIZON_M5_WORLD
        if (region == JOHTO || region == KANTO)
            Load(sProfessors[region]);
#endif
        StartInteraction();
        Finish();
        CloseField();
    }
    EXPECT_EQ(GetBoxMonDataAt(TOTAL_BOXES_COUNT - 1, IN_BOX_COUNT - 2, MON_DATA_SPECIES), SPECIES_NONE);
    EXPECT_EQ(CountPartyMons(), PARTY_SIZE);
}

TEST("Horizon M3 hub: beating Barry uses the Sinnoh trainer bank and leaves Pokemon Get alone")
{
    Start(JOHTO);
    EXPECT(HorizonSave_SetFlag(SINNOH, HORIZON_ENTRY_AUTHORIZED, TRUE));
    EXPECT(HorizonEntry_Arrive(sArrivals[SINNOH]));
#ifdef HORIZON_M5_WORLD
    EXPECT(HorizonEntry_AdvanceSinnoh(HORIZON_ENTRY_TV_WATCHED));
    EXPECT(HorizonEntry_AdvanceSinnoh(HORIZON_ENTRY_BARRY_VISITED));
    EXPECT(HorizonSave_SetFlag(SINNOH, HORIZON_ENTRY_INTRO, TRUE));
#endif
    EXPECT(HorizonSave_SetFlag(SINNOH, HORIZON_ENTRY_STARTER, TRUE));
    CreateRandomMon(&gParties[B_TRAINER_PLAYER][0], SPECIES_RAYQUAZA, 50);
    SetMonMoveSlot(&gParties[B_TRAINER_PLAYER][0], MOVE_THUNDERBOLT, 0);
    CalculatePlayerPartyCount();

#ifdef HORIZON_M5_WORLD
    Load((struct FieldSpot){ MAP_SINNOH_LAKE_VERITY, 39, 39, DIR_NORTH });
#else
    Load((struct FieldSpot){ MAP_SINNOH_LAKE_VERITY, 47, 49, DIR_NORTH });
#endif
    InitTrainerBattleParameter();
    gBattleOutcome = 0;
    FlagClear(FLAG_SYS_POKEMON_GET);
    EXPECT(!HasTrainerBeenFought(TRAINER_HORIZON_BARRY));
    StartInteraction();
    for (u32 frame = 0; frame < 7000 && !Ready(); frame++)
        Frame(frame % 8 == 0 ? A_BUTTON : 0);
    EXPECT(Ready());
    EXPECT_EQ(gBattleOutcome, B_OUTCOME_WON);
    EXPECT(HorizonSave_GetFlag(SINNOH, HORIZON_ENTRY_BARRY_BATTLED));
    EXPECT(HorizonSave_GetTrainerDefeated(SINNOH, TRAINER_HORIZON_BARRY));
    EXPECT(!FlagGet(FLAG_SYS_POKEMON_GET));
    EXPECT(HasTrainerBeenFought(TRAINER_HORIZON_BARRY));

    FlagSet(FLAG_SYS_POKEMON_GET);
    ClearTrainerFlag(TRAINER_HORIZON_BARRY);
    EXPECT(!HasTrainerBeenFought(TRAINER_HORIZON_BARRY));
    EXPECT(FlagGet(FLAG_SYS_POKEMON_GET));
    FlagClear(FLAG_SYS_POKEMON_GET);
    SetTrainerFlag(TRAINER_HORIZON_BARRY);
    EXPECT(HasTrainerBeenFought(TRAINER_HORIZON_BARRY));
    EXPECT(!FlagGet(FLAG_SYS_POKEMON_GET));
    EXPECT(!HorizonSave_GetTrainerDefeated(JOHTO, TRAINER_HORIZON_BARRY));
    CloseField();
}

TEST("Horizon M3 hub: Sinnoh recovers locally on first arrival and keeps Sandgem across repeat crossings")
{
    Start(JOHTO);
    for (u8 badge = 0; badge < 4; badge++)
        EXPECT(HorizonSave_GrantBadge(JOHTO, badge));
    EXPECT(HorizonM3_GrantPass(JOHTO));
    SeedRegion(JOHTO);
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    CreateRandomMon(mon, SPECIES_PIDGEY, 8);
    CalculatePlayerPartyCount();

    Load(sPiers[JOHTO]);
    StartInteraction();
    To(JOHTO, SINNOH);
    Finish();
    EXPECT_EQ(CurrentMap(), sArrivals[SINNOH]);
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_SINNOH_TWINLEAF);

    u16 hp = 0;
    SetMonData(mon, MON_DATA_HP, &hp);
    gBattleOutcome = B_OUTCOME_LOST;
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_WhiteOut);
    Finish();
    EXPECT_EQ(CurrentMap(), sHouses[SINNOH].map);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));

    hp = 1;
    SetMonData(mon, MON_DATA_HP, &hp);
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    Load((struct FieldSpot){ MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F, 7, 4, DIR_NORTH });
#else
    Load((struct FieldSpot){ MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F, 8, 9, DIR_NORTH });
#endif
    StartInteraction();
    Finish();
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
    EXPECT_EQ(HorizonSave_GetHealLocation(SINNOH), HEAL_LOCATION_SINNOH_SANDGEM);
    HorizonSave_PrepareForCommit();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);

    EXPECT(HorizonSave_SetFlag(SINNOH, HORIZON_ENTRY_PROLOGUE, TRUE));
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    EXPECT(HorizonSave_AddReachedTransfer(SINNOH, 0x04000002u));
    Load(sHouses[SINNOH]);
    StartInteraction();
    AcceptGuestReturn();
#else
    Load(sPiers[SINNOH]);
    StartInteraction();
    To(SINNOH, JOHTO);
#endif
    Finish();
    EXPECT_EQ(CurrentMap(), sPiers[JOHTO].map);
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_JOHTO_NEW_BARK_TOWN);

    Load(sPiers[JOHTO]);
    StartInteraction();
    To(JOHTO, SINNOH);
    Finish();
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    EXPECT_EQ(CurrentMap(), sArrivals[SINNOH]);
#else
    EXPECT_EQ(CurrentMap(), sPiers[SINNOH].map);
#endif
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_SINNOH_SANDGEM);

    Load(sHouses[SINNOH]);
    Load((struct FieldSpot){ sArrivals[SINNOH], 6, 7, DIR_NORTH });
    EXPECT_EQ(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation), HEAL_LOCATION_SINNOH_SANDGEM);
    CloseField();
}

TEST("Horizon M3 hub: a Twinleaf room save from before the TV scene can still meet Barry")
{
    Start(JOHTO);
    EXPECT(HorizonSave_SetFlag(SINNOH, HORIZON_ENTRY_AUTHORIZED, TRUE));
#ifdef HORIZON_M5_WORLD
    Load((struct FieldSpot){ sArrivals[SINNOH], 4, 2, DIR_NORTH });
#else
    Load((struct FieldSpot){ sArrivals[SINNOH], 7, 4, DIR_NORTH });
#endif
    memset(&gSaveBlock1Ptr->objectEventTemplates[0], 0, sizeof(gSaveBlock1Ptr->objectEventTemplates[0]));
    FlagClear(FLAG_HIDE_HORIZON_GUEST_BARRY);

    LoadSaveblockObjEventScripts();
    EXPECT_EQ(gSaveBlock1Ptr->objectEventTemplates[0].localId, LOCALID_HORIZON_GUEST_BARRY);
    EXPECT(FlagGet(FLAG_HIDE_HORIZON_GUEST_BARRY));
    StartInteraction();
    Finish();
    EXPECT(HorizonSave_GetFlag(SINNOH, HORIZON_ENTRY_TV_WATCHED));
    EXPECT(HorizonSave_GetFlag(SINNOH, HORIZON_ENTRY_BARRY_VISITED));
    EXPECT(HorizonSave_GetFlag(SINNOH, HORIZON_ENTRY_INTRO));
    EXPECT(FlagGet(FLAG_HIDE_HORIZON_GUEST_BARRY));
    CloseField();
}

TEST("Horizon M3 hub: global Cut requires the matching badge on each compiled region's maps")
{
    static const struct { u16 map; u8 region; } maps[] = {
        { MAP_JOHTO_NEW_BARK_TOWN, JOHTO },
        { MAP_PALLET_TOWN, KANTO }, { MAP_PALLET_TOWN_PROFESSOR_OAKS_LAB, KANTO },
        { MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F, KANTO },
        { MAP_ROUTE104, HOENN }, { MAP_SINNOH_ROUTE219, SINNOH },
    };

    Start(JOHTO);
    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
    {
        u8 badge = region == HOENN ? 0 : 1;
        HorizonSave_InitNewGame(JOHTO);
        EXPECT(HorizonSave_GrantBadge(region, badge));
        EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, MAP_GROUP(sPiers[region].map), MAP_NUM(sPiers[region].map)));
        HorizonSave_GrantFieldAction(HORIZON_ACTION_CUT);
        for (u8 i = 0; i < ARRAY_COUNT(maps); i++)
        {
            gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(maps[i].map);
            gSaveBlock1Ptr->location.mapNum = MAP_NUM(maps[i].map);
            EXPECT_EQ(HorizonField_CanUseActionHere(HORIZON_ACTION_CUT), maps[i].region == region);
        }
    }
}

TEST("Horizon M3 hub: whiteout finishes at the correct Mom, host, or Center with healed party")
{
    u16 heal, map;
    bool8 house;
    PARAMETRIZE_LABEL("%s", "New Bark") { heal = HEAL_LOCATION_JOHTO_NEW_BARK_TOWN; map = sHouses[JOHTO].map; house = TRUE; }
    PARAMETRIZE_LABEL("%s", "Pallet") { heal = HEAL_LOCATION_KANTO_PALLET_HORIZON; map = sHouses[KANTO].map; house = TRUE; }
    PARAMETRIZE_LABEL("%s", "Littleroot") { heal = HEAL_LOCATION_LITTLEROOT_TOWN_BRENDANS_HOUSE; map = sHouses[HOENN].map; house = TRUE; }
    PARAMETRIZE_LABEL("%s", "Twinleaf") { heal = HEAL_LOCATION_SINNOH_TWINLEAF; map = sHouses[SINNOH].map; house = TRUE; }
    PARAMETRIZE_LABEL("%s", "Cherrygrove") { heal = HEAL_LOCATION_JOHTO_CHERRYGROVE_CITY; map = MAP_JOHTO_CHERRYGROVE_CITY_POKEMON_CENTER_1F; house = FALSE; }
    PARAMETRIZE_LABEL("%s", "Violet") { heal = HEAL_LOCATION_JOHTO_VIOLET_CITY; map = MAP_JOHTO_VIOLET_CITY_POKEMON_CENTER_1F; house = FALSE; }
    PARAMETRIZE_LABEL("%s", "Oldale") { heal = HEAL_LOCATION_OLDALE_TOWN; map = MAP_OLDALE_TOWN_POKEMON_CENTER_1F; house = FALSE; }
    PARAMETRIZE_LABEL("%s", "Sandgem") { heal = HEAL_LOCATION_SINNOH_SANDGEM; map = MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F; house = FALSE; }

    Start(KANTO);
    VarSet(VAR_LITTLEROOT_INTRO_STATE, 7);
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][0];
    CreateRandomMon(mon, SPECIES_PIDGEY, 8);
    CalculatePlayerPartyCount();
    Load(sPiers[KANTO]);
    u16 hp = 0;
    SetMonData(mon, MON_DATA_HP, &hp);
    SetLastHealLocationWarp(heal);
    EXPECT_EQ(IsLastHealLocationPlayerHouse(), house);
    gBattleOutcome = B_OUTCOME_LOST;
    SetMainCallback1(NULL);
    SetMainCallback2(CB2_WhiteOut);
    Finish();
    EXPECT_EQ(CurrentMap(), map);
    EXPECT_EQ(GetMonData(mon, MON_DATA_HP), GetMonData(mon, MON_DATA_MAX_HP));
    CloseField();
}
#endif
