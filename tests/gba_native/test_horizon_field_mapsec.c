#include "global.h"
#include "test/test.h"
#include "test/overworld_script.h"
#include "bg.h"
#include "dma3.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_effect.h"
#include "field_message_box.h"
#include "field_player_avatar.h"
#include "item.h"
#include "main.h"
#include "menu.h"
#include "script.h"
#include "string_util.h"
#include "task.h"
#include "pokemon.h"
#include "horizon_gba_field_actions.h"
#include "horizon_gba_mapsec.h"
#include "horizon_gba_save.h"
#include "horizon_gba_world.h"
#include "constants/field_effects.h"
#include "constants/field_move.h"
#include "constants/maps.h"
#include "constants/region_map_sections.h"
#include "constants/songs.h"
#include "constants/weather.h"
#include "overworld.h"

extern const u8 GraniteCave_1F_EventScript_Hiker[];
extern const u8 PetalburgCity_WallysHouse_EventScript_WallysDad[];
extern const u8 gText_TooBadBagIsFull[];

TEST("Horizon field/mapsec keeps native boxed Pokemon at 80 bytes")
{
    EXPECT_EQ(sizeof(struct BoxPokemon), 80);
    EXPECT_EQ(sizeof(((struct MapHeader *)0)->regionMapSectionId), 2);
    const struct MapHeader *route = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_ROUTE104),
                                                                     MAP_NUM(MAP_ROUTE104));
    EXPECT_EQ(route->regionMapSectionId, MAPSEC_ROUTE_104);
    EXPECT_EQ(route->music, MUS_ROUTE104);
    EXPECT_EQ(route->weather, WEATHER_SUNNY);
    EXPECT_EQ(route->mapType, MAP_TYPE_ROUTE);
    EXPECT(route->allowCycling);
    EXPECT(!route->allowEscaping);
}

TEST("Horizon field/mapsec preserves extended and special met locations in encrypted boxes")
{
    static const u16 locations[] = {
        0, 252, 256, 0x1FD, 0x1FE, 0x1FF, HORIZON_MAPSEC_MAX,
        METLOC_SPECIAL_EGG, METLOC_IN_GAME_TRADE, METLOC_FATEFUL_ENCOUNTER,
    };
    struct BoxPokemon box;
    CreateBoxMon(&box, SPECIES_TREECKO, 5, 0x12345678, OTID_STRUCT_PRESET(0x9ABCDEF0));

    for (u32 i = 0; i < ARRAY_COUNT(locations); i++)
    {
        SetBoxMonData(&box, MON_DATA_MET_LOCATION, &locations[i]);
        EXPECT_EQ(GetBoxMonData(&box, MON_DATA_MET_LOCATION), locations[i]);
        EXPECT_EQ(GetBoxMonData(&box, MON_DATA_SANITY_IS_BAD_EGG), FALSE);
        EXPECT_EQ(GetBoxMonData(&box, MON_DATA_SPECIES), SPECIES_TREECKO);
    }

    EXPECT(HorizonMapsec_IsNamedLocation(MAPSEC_ROUTE_104));
    for (u16 sentinel = METLOC_SPECIAL_EGG; sentinel <= METLOC_FATEFUL_ENCOUNTER; sentinel++)
        EXPECT(!HorizonMapsec_IsNamedLocation(sentinel));
    EXPECT_EQ(HorizonMapsec_IsNamedLocation(0x100), 0x100 < MAPSEC_NONE);
    EXPECT_EQ(HorizonMapsec_IsNamedLocation(0x1FF), 0x1FF < MAPSEC_NONE);
    EXPECT(!HorizonMapsec_IsNamedLocation(MAPSEC_NONE));
    EXPECT(!HorizonMapsec_IsNamedLocationBelow(METLOC_SPECIAL_EGG, 0x200));
    EXPECT(!HorizonMapsec_IsNamedLocationBelow(METLOC_IN_GAME_TRADE, 0x200));
    EXPECT(!HorizonMapsec_IsNamedLocationBelow(METLOC_FATEFUL_ENCOUNTER, 0x200));
    EXPECT(HorizonMapsec_IsNamedLocationBelow(0x100, 0x200));
    EXPECT(HorizonMapsec_IsNamedLocationBelow(0x1FF, 0x200));
}

TEST("Horizon field/mapsec grants Surf from the bag without changing story flags")
{
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_ROUTE104), MAP_NUM(MAP_ROUTE104));
    SetBagItemsPointers();
    ClearBag();
    FlagClear(FLAG_STORING_ITEMS_IN_PYRAMID_BAG);
    FlagClear(FLAG_RECEIVED_HM_SURF);

    EXPECT(AddBagItem(ITEM_HM_SURF, 0));
    EXPECT(!AddBagItem(ITEM_HM_SURF, MAX_BAG_ITEM_CAPACITY + 1));
    EXPECT(!HorizonSave_HasFieldAction(HORIZON_ACTION_SURF));

    EXPECT(AddBagItem(ITEM_HM_SURF, 1));
    EXPECT(AddBagItem(ITEM_HM_SURF, 1));
    EXPECT_EQ(HorizonSave_GetFieldActionMask(), 1 << HORIZON_ACTION_SURF);
    EXPECT(!FlagGet(FLAG_RECEIVED_HM_SURF));
}

static void SetUpFullTmHmPocket(u16 map)
{
    static const struct BgTemplate dialogueBg = {.bg = 0, .charBaseIndex = 2, .mapBaseIndex = 31};

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(map);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(map);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(map), MAP_NUM(map));
    SetBagItemsPointers();
    ClearBag();
    FlagClear(FLAG_STORING_ITEMS_IN_PYRAMID_BAG);

    for (u32 i = 0; i < BAG_TMHM_COUNT; i++)
    {
        EXPECT_EQ(GetItemPocket(ITEM_TM01 + i), POCKET_TM_HM);
        EXPECT(AddBagItem(ITEM_TM01 + i, 1));
    }

    // The script lock and release commands need a stationary player object.
    for (u32 i = 0; i < OBJECT_EVENTS_COUNT; i++)
        ClearObjectEvent(&gObjectEvents[i]);
    ClearPlayerAvatarInfo();
    gObjectEvents[0].active = TRUE;
    gObjectEvents[0].isPlayer = TRUE;
    gObjectEvents[0].mapGroup = 0;
    gObjectEvents[0].mapNum = 0;
    gObjectEvents[0].facingDirection = DIR_NORTH;
    gSelectedObjectEvent = 1;

    ResetBgsAndClearDma3BusyFlags(FALSE);
    InitBgsFromTemplates(0, &dialogueBg, 1);
    InitStandardTextBoxWindows();
    InitTextBoxGfxAndPrinters();
    InitFieldMessageBox();
    ScriptContext_Init();
}

static void FinishGiftScript(void)
{
    // Advance the ordinary script, dialogue, and fanfare tasks until the NPC releases the player.
    for (u32 frame = 0; frame < 2048 && ArePlayerFieldControlsLocked(); frame++)
    {
        gMain.newKeys = A_BUTTON;
        gMain.heldKeys = A_BUTTON;
        ScriptContext_RunScript();
        RunTasks();
        DoScheduledBgTilemapCopiesToVram();
        ProcessDma3Requests();
    }
    gMain.newKeys = 0;
    gMain.heldKeys = 0;
    EXPECT(!ArePlayerFieldControlsLocked());
}

TEST("Horizon field/mapsec handles Granite Cave Flash with a full TM/HM pocket")
{
    SetUpFullTmHmPocket(MAP_GRANITE_CAVE_1F);
    FlagClear(FLAG_RECEIVED_HM_FLASH);
#ifdef HORIZON_M5_WORLD
    EXPECT(CheckBagHasSpace(ITEM_HM_FLASH, 1));
    ScriptContext_SetupScript(GraniteCave_1F_EventScript_Hiker);
    FinishGiftScript();
    EXPECT(!CheckBagHasItem(ITEM_TM01, 1));
    EXPECT(CheckPCHasItem(ITEM_TM01, 1));
#else
    EXPECT(!CheckBagHasSpace(ITEM_HM_FLASH, 1));

    ScriptContext_SetupScript(GraniteCave_1F_EventScript_Hiker);
    FinishGiftScript();
    EXPECT_EQ(StringCompare(gStringVar4, gText_TooBadBagIsFull), 0);
    EXPECT(!CheckBagHasItem(ITEM_HM_FLASH, 1));
    EXPECT(!FlagGet(FLAG_RECEIVED_HM_FLASH));
    EXPECT(!HorizonSave_HasFieldAction(HORIZON_ACTION_FLASH));

    EXPECT(RemoveBagItem(ITEM_TM01, 1));
    ScriptContext_SetupScript(GraniteCave_1F_EventScript_Hiker);
    FinishGiftScript();
#endif
    EXPECT(CheckBagHasItem(ITEM_HM_FLASH, 1));
    EXPECT(FlagGet(FLAG_RECEIVED_HM_FLASH));
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_FLASH));
    FreeAllOverworldWindowBuffers();
}

TEST("Horizon field/mapsec ends the Surf cutscene with a full TM/HM pocket")
{
    SetUpFullTmHmPocket(MAP_PETALBURG_CITY_WALLYS_HOUSE);
    FlagClear(FLAG_RECEIVED_HM_SURF);
    VarSet(VAR_PETALBURG_CITY_STATE, 4);
#ifdef HORIZON_M5_WORLD
    EXPECT(CheckBagHasSpace(ITEM_HM_SURF, 1));
    EXPECT(TryRunOnFrameMapScript());
    FinishGiftScript();
    EXPECT_EQ(VarGet(VAR_PETALBURG_CITY_STATE), 5);
    EXPECT(!CheckBagHasItem(ITEM_TM01, 1));
    EXPECT(CheckPCHasItem(ITEM_TM01, 1));
#else
    EXPECT(!CheckBagHasSpace(ITEM_HM_SURF, 1));

    EXPECT(TryRunOnFrameMapScript());
    FinishGiftScript();
    EXPECT_EQ(StringCompare(gStringVar4, gText_TooBadBagIsFull), 0);
    EXPECT_EQ(VarGet(VAR_PETALBURG_CITY_STATE), 5);
    EXPECT(!TryRunOnFrameMapScript());
    EXPECT(!CheckBagHasItem(ITEM_HM_SURF, 1));
    EXPECT(!FlagGet(FLAG_RECEIVED_HM_SURF));
    EXPECT(!HorizonSave_HasFieldAction(HORIZON_ACTION_SURF));

    EXPECT(RemoveBagItem(ITEM_TM01, 1));
    ScriptContext_SetupScript(PetalburgCity_WallysHouse_EventScript_WallysDad);
    FinishGiftScript();
#endif
    EXPECT(CheckBagHasItem(ITEM_HM_SURF, 1));
    EXPECT(FlagGet(FLAG_RECEIVED_HM_SURF));
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_SURF));
    EXPECT(!TryRunOnFrameMapScript());
    FreeAllOverworldWindowBuffers();
}

TEST("Horizon field/mapsec authorizes Cut without any party moves")
{
    u8 group = MAP_GROUP(MAP_ROUTE104);
    u8 map = MAP_NUM(MAP_ROUTE104);
    const u8 *checkCut = OVERWORLD_SCRIPT(
        checkfieldmove 0, TRUE; // FIELD_MOVE_CUT in the assembly test helper.
        end;
    );
    _Static_assert(FIELD_MOVE_CUT == 0, "Update the test script's field move ID");
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    gSaveBlock1Ptr->location.mapGroup = group;
    gSaveBlock1Ptr->location.mapNum = map;
    ZeroPlayerPartyMons();

    EXPECT_EQ(HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, group, map), FALSE);
    HorizonSave_GrantFieldAction(HORIZON_ACTION_CUT);
    EXPECT_EQ(HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, group, map), FALSE);
    RunScriptImmediately(checkCut);
    EXPECT_EQ(gSpecialVar_Result, PARTY_SIZE);

    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0);
    EXPECT_EQ(HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, group, map), TRUE);
    EXPECT_EQ(HorizonField_CanUseActionHere(HORIZON_ACTION_CUT), TRUE);
    EXPECT_EQ(HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, group, map), FALSE);

    RunScriptImmediately(checkCut);
    EXPECT_EQ(gSpecialVar_Result, 0);

    FieldEffectActiveListClear();
    gFieldEffectArguments[0] = gSpecialVar_Result;
    FieldEffectStart(FLDEFF_FIELD_MOVE_SHOW_MON_INIT);
    EXPECT(!FieldEffectActiveListContains(FLDEFF_FIELD_MOVE_SHOW_MON_INIT));
    EXPECT(!FieldEffectActiveListContains(FLDEFF_FIELD_MOVE_SHOW_MON));

    gFieldEffectArguments[0] = PARTY_SIZE;
    FieldEffectStart(FLDEFF_FIELD_MOVE_SHOW_MON_INIT);
    EXPECT_EQ(gFieldEffectArguments[0], PARTY_SIZE);
    EXPECT(!FieldEffectActiveListContains(FLDEFF_FIELD_MOVE_SHOW_MON_INIT));
    EXPECT(!FieldEffectActiveListContains(FLDEFF_FIELD_MOVE_SHOW_MON));
}

TEST("Horizon field/mapsec dispatches Whirlpool scripts with acquisition and Glacier Badge")
{
    const u8 *checkWhirlpool = OVERWORLD_SCRIPT(
        checkfieldmove 16;
        end;
    );
    _Static_assert(FIELD_MOVE_WHIRLPOOL == 16, "Update the test script's field move ID");
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    gSaveBlock1Ptr->location.mapGroup = HORIZON_MAP_JOHTO_NEW_BARK >> 8;
    gSaveBlock1Ptr->location.mapNum = (u8)HORIZON_MAP_JOHTO_NEW_BARK;
    ZeroPlayerPartyMons();

    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 6);
    RunScriptImmediately(checkWhirlpool);
    EXPECT_EQ(gSpecialVar_Result, PARTY_SIZE);
    HorizonSave_GrantFieldAction(HORIZON_ACTION_WHIRLPOOL);
    RunScriptImmediately(checkWhirlpool);
    EXPECT_EQ(gSpecialVar_Result, 0);
    HorizonSave_ClearBadge(HORIZON_REGION_JOHTO, 6);
    RunScriptImmediately(checkWhirlpool);
    EXPECT_EQ(gSpecialVar_Result, PARTY_SIZE);
}

TEST("Horizon field/mapsec starts Regi tomb effects without a party move")
{
    static const struct
    {
        u16 map;
        u16 completionFlag;
        u8 x, y, action, badge;
    } puzzles[] = {
        {MAP_ANCIENT_TOMB, FLAG_SYS_REGISTEEL_PUZZLE_COMPLETED, 8, 25, HORIZON_ACTION_FLASH, 1},
        {MAP_DESERT_RUINS, FLAG_SYS_REGIROCK_PUZZLE_COMPLETED, 6, 23, HORIZON_ACTION_ROCK_SMASH, 2},
    };

    ZeroPlayerPartyMons();
    for (u32 i = 0; i < ARRAY_COUNT(puzzles); i++)
    {
        HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
        FieldEffectActiveListClear();
        FlagClear(puzzles[i].completionFlag);
        gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(puzzles[i].map);
        gSaveBlock1Ptr->location.mapNum = MAP_NUM(puzzles[i].map);
        gSaveBlock1Ptr->pos.x = puzzles[i].x;
        gSaveBlock1Ptr->pos.y = puzzles[i].y;

        EXPECT(!HorizonField_TryUseTombAction());
        HorizonSave_GrantFieldAction(puzzles[i].action);
#ifdef HORIZON_M5_WORLD
        gSaveBlock1Ptr->pos.y++;
        EXPECT(!HorizonField_TryUseTombAction());
        gSaveBlock1Ptr->pos.y--;
        EXPECT(HorizonField_TryUseTombAction());
        EXPECT(ScriptContext_IsEnabled());
        EXPECT(!FieldEffectActiveListContains(FLDEFF_USE_TOMB_PUZZLE_EFFECT));
        ScriptContext_Init();
        UnlockPlayerFieldControls();
#else
        EXPECT(!HorizonField_TryUseTombAction());
#endif
        HorizonSave_GrantBadge(HORIZON_REGION_HOENN, puzzles[i].badge);

        gSaveBlock1Ptr->pos.y++;
        EXPECT(!HorizonField_TryUseTombAction());
        gSaveBlock1Ptr->pos.y--;
        FlagSet(puzzles[i].completionFlag);
        EXPECT(!HorizonField_TryUseTombAction());
        FlagClear(puzzles[i].completionFlag);
        EXPECT(!FieldEffectActiveListContains(FLDEFF_USE_TOMB_PUZZLE_EFFECT));

        EXPECT(HorizonField_TryUseTombAction());
        EXPECT(FieldEffectActiveListContains(FLDEFF_USE_TOMB_PUZZLE_EFFECT));
        EXPECT_EQ(gFieldEffectArguments[0], PARTY_SIZE);
        FieldEffectActiveListClear();
        ResetTasks();
    }
}
