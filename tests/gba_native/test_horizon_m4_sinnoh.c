#include "global.h"
#ifdef HORIZON_M4_SINNOH_FOUNDATION
#include "battle.h"
#include "battle_setup.h"
#include "constants/battle_special.h"
#include "constants/flags.h"
#include "constants/maps.h"
#include "constants/region_map_sections.h"
#include "constants/opponents.h"
#include "data.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_player_avatar.h"
#include "fieldmap.h"
#include "constants/event_objects.h"
#include "horizon_gba_field_actions.h"
#include "horizon_gba_m4.h"
#include "horizon_gba_rules.h"
#include "horizon_gba_sinnoh_story.h"
#include "constants/pokedex.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "horizon_gba_m3.h"
#include "item.h"
#include "new_game.h"
#include "overworld.h"
#include "pokedex.h"
#include "wild_encounter.h"
#include "region_map.h"
#include "horizon_sinnoh_fly.h"
#include "script.h"
#include "task.h"
#include "test/test.h"

void SetMultiTrainerBattle(struct ScriptContext *ctx);
void BattleSetup_StartMultiBattle(void);

static void SetTrainerTestMap(u16 map)
{
    gSaveBlock1Ptr->location.mapGroup = map >> 8;
    gSaveBlock1Ptr->location.mapNum = map & 0xFF;
}

static EWRAM_DATA struct RegionMap sSinnohFly = {0};

TEST("Horizon M4 Sinnoh: all Fly points require visits and local badges")
{
    u16 section, visited, destination;
#define SINNOH_FLY_CASE(sec, flag, map, heal) \
    PARAMETRIZE_LABEL("%s", #sec) { section = sec; visited = flag; destination = map; }
    HORIZON_SINNOH_FLY_POINTS(SINNOH_FLY_CASE)
#undef SINNOH_FLY_CASE
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    SetTrainerTestMap(0x5000);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(0x50, 0);
    sSinnohFly.mapSecId = section;
    FlagClear(visited);
    EXPECT(!CanFlyToRegionMapDestination(&sSinnohFly));
    FlagSet(visited);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,199,TRUE);
    EXPECT(!CanFlyToRegionMapDestination(&sSinnohFly));
    HorizonSave_GrantFieldAction(HORIZON_ACTION_FLY);
    EXPECT(!CanFlyToRegionMapDestination(&sSinnohFly));
    HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, 3);
#ifdef HORIZON_M5_WORLD
    if (destination >= 0x5400)
    {
        EXPECT(!CanFlyToRegionMapDestination(&sSinnohFly));
        HorizonSave_SetFlag(HORIZON_REGION_SINNOH, 203, TRUE);
    }
#endif
    EXPECT_EQ(CanFlyToRegionMapDestination(&sSinnohFly), destination != 0x5105);
    for (u8 badge = 0; badge < 8; badge++)
        HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, badge);
    EXPECT(CanFlyToRegionMapDestination(&sSinnohFly));
    SetFlyDestination(&sSinnohFly);
    EXPECT(GetDestinationWarpMapHeader() == Overworld_GetMapHeaderByGroupAndId(destination >> 8, destination & 255));
    SetTrainerTestMap(MAP_ROUTE104);
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 5);
    EXPECT(!CanFlyToRegionMapDestination(&sSinnohFly));
}

TEST("Horizon M4 Sinnoh: native wild headers retain timed land Surf and three rod tables")
{
    struct { u16 headers, land, water; } counts[2] = {0};
    for (u32 i = 0; gWildMonHeaders[i].mapGroup != 0xFF; i++)
    {
        const struct WildPokemonHeader *header = &gWildMonHeaders[i];
        if (!HorizonM4_IsSinnohMap((header->mapGroup << 8) | header->mapNum))
            continue;
        u8 bank = 0;
#ifdef HORIZON_M5_WORLD
        bank = header->mapGroup == MAP_GROUP(MAP_SINNOH_SNOWPOINT_TEMPLE_1F);
#endif
        counts[bank].headers++;
        counts[bank].land += header->encounterTypes[0].landMonsInfo != NULL;
        counts[bank].water += header->encounterTypes[0].waterMonsInfo != NULL;
        for (u8 time = 0; time < TIMES_OF_DAY_COUNT; time++)
        {
            const struct WildEncounterTypes *types = &header->encounterTypes[time];
            const struct WildPokemonInfo *methods[] = {types->landMonsInfo, types->waterMonsInfo, types->fishingMonsInfo};
            static const u8 slots[] = {12, 5, 10};
            for (u8 method = 0; method < ARRAY_COUNT(methods); method++)
            {
                if (methods[method] == NULL)
                    continue;
                EXPECT(methods[method]->encounterRate > 0);
                for (u8 slot = 0; slot < slots[method]; slot++)
                {
                    const struct WildPokemon *mon = &methods[method]->wildPokemon[slot];
                    u16 dex = SpeciesToNationalPokedexNum(mon->species);
                    EXPECT(dex >= 1 && dex <= 493);
                    EXPECT(mon->minLevel >= 1 && mon->minLevel <= mon->maxLevel && mon->maxLevel <= 100);
                }
            }
        }
    }
    EXPECT_EQ(counts[0].headers, 107);
    EXPECT_EQ(counts[0].land, 96);
    EXPECT_EQ(counts[0].water, 39);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(counts[1].headers, 29);
    EXPECT_EQ(counts[1].land, 27);
    EXPECT_EQ(counts[1].water, 9);
#endif
}

TEST("Horizon M4 Sinnoh: exactly fourteen legacy layouts discard the saved viewport")
{
    NewGameInitData();
    for (u16 i = 0; i < 256; i++)
    {
        SetTrainerTestMap(0x4D00 | i);
        EXPECT_EQ(HorizonM4_ShouldSkipSavedMapView(), i < 14);
        SetTrainerTestMap(0x5200 | i);
        EXPECT(!HorizonM4_ShouldSkipSavedMapView());
    }
}

TEST("Horizon M4 Sinnoh: every frozen header and stable identity resolves in both directions")
{
    static const struct { u16 map; u32 stable; } bindings[] = {
        {0x4D00, 0x04000001}, {0x4D01, 0x04000002},
        {0x4D02, 0x04000102}, {0x4D03, 0x04000103},
        {0x4D04, 0x04000104}, {0x4D05, 0x04000105},
        {0x4D06, 0x04000106}, {0x4D07, 0x04000107},
        {0x4D08, 0x04000108}, {0x4D09, 0x04000109},
        {0x4D0A, 0x0400010A}, {0x4D0B, 0x0400010B},
        {0x4D0C, 0x0400010C}, {0x4D0D, 0x0400010D},
#define SINNOH_TEST_BINDING(map, stable) {map, stable},
        HORIZON_SINNOH_NEW_BINDINGS(SINNOH_TEST_BINDING)
#undef SINNOH_TEST_BINDING
    };
    EXPECT_EQ(ARRAY_COUNT(bindings), 355);
    for (u32 i = 0; i < ARRAY_COUNT(bindings); i++)
    {
        u8 group, number, region;
        u16 map = bindings[i].map;
        EXPECT(HorizonM4_IsSinnohMap(map));
        EXPECT_EQ(HorizonWorld_GetRegionForMap(map >> 8, map & 255), HORIZON_REGION_SINNOH);
        EXPECT_EQ(HorizonWorld_GetStableIdForMap(map >> 8, map & 255), bindings[i].stable);
        EXPECT(HorizonWorld_ResolveStableId(bindings[i].stable, &group, &number, &region));
        EXPECT_EQ((group << 8) | number, map);
        EXPECT_EQ(region, HORIZON_REGION_SINNOH);
        const struct MapHeader *header = Overworld_GetMapHeaderByGroupAndId(group, number);
        EXPECT(header != NULL);
        EXPECT(header->mapLayout != NULL);
        EXPECT((header->mapLayout->width + 15) * (header->mapLayout->height + 14) <= 10240);
    }
    EXPECT(!HorizonM4_IsSinnohMap(0x4D0E));
    EXPECT(!HorizonM4_IsSinnohMap(0x507F));
    EXPECT(!HorizonM4_IsSinnohMap(0x517F));
    EXPECT(!HorizonM4_IsSinnohMap(0x5257));
    EXPECT_EQ(HorizonWorld_GetRegionForMap(0x52, 0x57), HORIZON_REGION_INVALID);
#ifndef HORIZON_M5_WORLD
    const struct MapLayout *lake = Overworld_GetMapHeaderByGroupAndId(0x4D, 8)->mapLayout;
    const struct MapLayout *front = Overworld_GetMapHeaderByGroupAndId(0x4D, 7)->mapLayout;
    for (u8 x = 0; x < 2; x++)
    {
        EXPECT_EQ(lake->map[(lake->height - 1) * lake->width + 46 + x] & 0xFC00, 0x3000);
        EXPECT_EQ(front->map[48 + x] & 0xFC00, 0x3000);
    }
#endif
}

TEST("Horizon M4 Sinnoh: city visits and historical pier receipts never discover Canalave Harbor")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonEntry_InitFresh();
    EXPECT(HorizonSave_AddReachedTransfer(HORIZON_REGION_SINNOH, 0x04000002));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_ARRIVED, TRUE));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_PROLOGUE, TRUE));
    EXPECT(!HorizonEntry_DiscoverPier(0x5013));
    EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_SINNOH));
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_SINNOH), 0x4D00);
    EXPECT(HorizonEntry_DiscoverPier(0x5256));
    EXPECT(HorizonEntry_HasDiscoveredPier(HORIZON_REGION_SINNOH));
    EXPECT(HorizonSave_HasReachedTransfer(HORIZON_REGION_SINNOH, 0x04015256));
    EXPECT(HorizonSave_HasReachedTransfer(HORIZON_REGION_SINNOH, 0x04000002));
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_SINNOH), 0x5256);
}

TEST("Horizon M4 Sinnoh: Continue replaces the former harbor boat with the city service")
{
    extern const u8 HorizonSinnoh_IronBoat[];
    NewGameInitData();

    SetTrainerTestMap(HORIZON_SINNOH_HARBOR);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(0x52, 0x56);
    gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
    gSaveBlock1Ptr->pos = (struct Coords16) {10, 11};
    memset(gObjectEvents, 0, sizeof(gObjectEvents));
    gObjectEvents[0] = (struct ObjectEvent) {
        .active = TRUE, .localId = 2, .mapGroup = 0x52, .mapNum = 0x56,
    };
    gSaveBlock1Ptr->objectEventTemplates[1].script = HorizonSinnoh_IronBoat;
    HorizonM4_SyncSinnohMapObjects();
#ifdef HORIZON_M5_WORLD
    extern const u8 HorizonWorld_Envoy[];
    EXPECT(gObjectEvents[0].active);
    EXPECT_EQ(gObjectEvents[0].graphicsId, OBJ_EVENT_GFX_MAN_3);
    EXPECT_EQ(gObjectEvents[0].currentCoords.x, 9 + MAP_OFFSET);
    EXPECT_EQ(gObjectEvents[0].currentCoords.y, 10 + MAP_OFFSET);
    EXPECT(gSaveBlock1Ptr->objectEventTemplates[1].script == HorizonWorld_Envoy);
#else
    EXPECT(!gObjectEvents[0].active);
    EXPECT(gSaveBlock1Ptr->objectEventTemplates[1].script == NULL);
#endif
    EXPECT_EQ(gSaveBlock1Ptr->pos.x, 10);
    EXPECT_EQ(gSaveBlock1Ptr->pos.y, 11);

    SetTrainerTestMap(MAP_SINNOH_CANALAVE_CITY);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(0x50, 0x13);
    gSaveBlock1Ptr->mapLayoutId = gMapHeader.mapLayoutId;
    gSaveBlock1Ptr->pos = (struct Coords16) {10, 47};
    HorizonM4_SyncSinnohMapObjects();
    u8 attendants = 0;
    for (u8 i = 0; i < gMapHeader.events->objectEventCount; i++)
    {
        const struct ObjectEventTemplate *actor = &gSaveBlock1Ptr->objectEventTemplates[i];
        if (actor->script == HorizonSinnoh_IronBoat)
        {
#ifdef HORIZON_M5_WORLD
            EXPECT_EQ(actor->x, 13);
            EXPECT_EQ(actor->y, 46);
#else
            EXPECT_EQ(actor->x, 10);
            EXPECT_EQ(actor->y, 48);
#endif
            attendants++;
        }
    }
    EXPECT_EQ(attendants, 1);
    EXPECT_EQ(gSaveBlock1Ptr->pos.x, 10);
    EXPECT_EQ(gSaveBlock1Ptr->pos.y, 47);
}

TEST("Horizon M4 Sinnoh: League and final campaign gates cannot be bypassed")
{
    static const u16 badgeGates[] = {
        0x5105, 0x5108, 0x5245, 0x513D, 0x513E, 0x513F,
    };
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    for (u8 badge = 0; badge < 4; badge++)
    {
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, badge);
        HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, badge);
    }
    EXPECT_EQ(HorizonSave_GetTotalBadges(), 8);
    HorizonSave_GrantFieldAction(HORIZON_ACTION_FLY);
    SetTrainerTestMap(0x5000);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(0x50, 0);
    sSinnohFly.mapSecId = MAPSEC_SINNOH_POKEMON_LEAGUE;
    FlagSet(FLAG_VISITED_SINNOH_POKEMON_LEAGUE);
    EXPECT(!HorizonM4_CanFlySinnoh(0x5105));
    EXPECT(!CanFlyToRegionMapDestination(&sSinnohFly));
    for (u32 i = 0; i < ARRAY_COUNT(badgeGates); i++)
        EXPECT(HorizonM3_BlocksTransition(0x5241, badgeGates[i]));
    EXPECT(HorizonM3_BlocksTransition(0x5108, 0x5109));
    EXPECT(HorizonM3_BlocksTransition(0x5254, 0x5255));
#ifdef HORIZON_M5_WORLD
    EXPECT(HorizonM3_BlocksTransition(MAP_SINNOH_ROUTE201, MAP_SINNOH_SANDGEM_TOWN));
    EXPECT(HorizonM3_BlocksTransition(MAP_SINNOH_SANDGEM_TOWN, MAP_SINNOH_ROUTE_202));
    EXPECT(!HorizonM3_BlocksTransition(MAP_SINNOH_SANDGEM_TOWN, MAP_SINNOH_ROUTE201));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_BATTLED, TRUE);
    EXPECT(!HorizonM3_BlocksTransition(MAP_SINNOH_ROUTE201, MAP_SINNOH_SANDGEM_TOWN));
    EXPECT(HorizonM3_BlocksTransition(MAP_SINNOH_SANDGEM_TOWN, MAP_SINNOH_ROUTE_202));
    EXPECT(HorizonM3_BlocksTransition(MAP_SINNOH_ROUTE_202, MAP_SINNOH_JUBILIFE_CITY));
    EXPECT(HorizonM3_BlocksTransition(MAP_SINNOH_JUBILIFE_CITY, MAP_SINNOH_ROUTE_203));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_PROLOGUE, TRUE);
    EXPECT(!HorizonM3_BlocksTransition(MAP_SINNOH_JUBILIFE_CITY, MAP_SINNOH_ROUTE_203));
#endif
    EXPECT(!HorizonM3_BlocksTransition(0x4D09, 0x516D));
    for (u8 badge = 4; badge < 8; badge++)
        HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, badge);
    EXPECT(HorizonM4_CanFlySinnoh(0x5105));
    EXPECT(CanFlyToRegionMapDestination(&sSinnohFly));
    for (u32 i = 0; i < ARRAY_COUNT(badgeGates); i++)
        EXPECT(!HorizonM3_BlocksTransition(0x5241, badgeGates[i]));
    EXPECT(HorizonM3_BlocksTransition(0x5108, 0x5109));
    EXPECT(HorizonM3_BlocksTransition(0x5254, 0x5255));
    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_DISTORTED_SUMMIT, TRUE));
    EXPECT(HorizonM3_BlocksTransition(0x5254, 0x5255));
    for(u8 bit=192;bit<=195;bit++) HorizonSave_SetFlag(HORIZON_REGION_SINNOH,bit,TRUE);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,175,TRUE);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,200,TRUE);
    EXPECT(!HorizonM3_BlocksTransition(0x5254,0x5255));
}

TEST("Horizon M4 Sinnoh: legacy pier migration preserves Surf, return warps and career receipts")
{
    bool8 surfing, onRoute;
    PARAMETRIZE_LABEL("%s", "on foot at the pier") { surfing = FALSE; onRoute = TRUE; }
    PARAMETRIZE_LABEL("%s", "surfing") { surfing = TRUE; onRoute = TRUE; }
    PARAMETRIZE_LABEL("%s", "in the guest house") { surfing = FALSE; onRoute = FALSE; }

    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonEntry_InitFresh();
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_SHORE_MIGRATED));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_SHORE_MIGRATED, FALSE);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_BATTLED, TRUE);
    HorizonSave_SetTrainerDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_BARRY, TRUE);
    EXPECT(HorizonSave_AddReachedTransfer(HORIZON_REGION_SINNOH, 0x04000002u));
    HorizonSave_PrepareForCommit();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);

    struct SaveBlock1 *save = gSaveBlock1Ptr;
    struct WarpData retired = {
        .mapGroup = MAP_GROUP(MAP_SINNOH_ROUTE219), .mapNum = MAP_NUM(MAP_SINNOH_ROUTE219),
        .warpId = WARP_ID_NONE, .x = 13, .y = 19,
    };
    save->location = retired;
    SetTrainerTestMap(onRoute ? MAP_SINNOH_ROUTE219 : HORIZON_MAP_SINNOH_TWINLEAF_ROOM);
    save->continueGameWarp = retired;
    save->dynamicWarp = retired;
    save->escapeWarp = retired;
    save->lastHealLocation = (struct WarpData) { .mapGroup = 0x4D, .mapNum = 0x0B, .x = 8, .y = 9 };
    save->pos = (struct Coords16) {13, 19};
    memset(gObjectEvents, 0, sizeof(gObjectEvents));
    gObjectEvents[0].active = TRUE;
    gObjectEvents[0].isPlayer = TRUE;
    gObjectEvents[0].graphicsId = GetPlayerAvatarGraphicsIdByStateIdAndGender(
        surfing ? PLAYER_AVATAR_STATE_SURFING : PLAYER_AVATAR_STATE_NORMAL, gSaveBlock2Ptr->playerGender);

    bool8 moved = onRoute && !surfing;
    EXPECT_EQ(HorizonM4_MigrateSinnohSave(), moved);
#ifdef HORIZON_M5_WORLD
    const s16 safeX = 14, safeY = 13;
    EXPECT_EQ(save->pos.x, moved ? safeX : 13);
    EXPECT_EQ(save->pos.y, moved ? safeY : 19);
    EXPECT_EQ(save->location.x, onRoute ? safeX : 13);
    EXPECT_EQ(save->continueGameWarp.x, safeX);
    EXPECT_EQ(save->dynamicWarp.y, safeY);
    EXPECT_EQ(save->escapeWarp.y, safeY);
#else
    EXPECT_EQ(save->pos.x, moved ? 12 : 13);
    EXPECT_EQ(save->pos.y, moved ? 14 : 19);
    EXPECT_EQ(save->location.x, onRoute ? 12 : 13);
    EXPECT_EQ(save->continueGameWarp.x, 12);
    EXPECT_EQ(save->dynamicWarp.y, 14);
    EXPECT_EQ(save->escapeWarp.y, 14);
#endif
    EXPECT_EQ(save->lastHealLocation.mapNum, 0x0B);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_SHORE_MIGRATED));
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_BATTLED));
    EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_BARRY));
    EXPECT(HorizonSave_HasReachedTransfer(HORIZON_REGION_SINNOH, 0x04000002u));
    EXPECT(!HorizonEntry_DiscoverPier(MAP_SINNOH_ROUTE219));
    EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_SINNOH));
    EXPECT_EQ(HorizonEntry_RegionalDestination(HORIZON_REGION_SINNOH), HORIZON_MAP_SINNOH_TWINLEAF_ROOM);
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    EXPECT(!HorizonM4_MigrateSinnohSave());
}

TEST("Horizon M4 Sinnoh: opponent bounds preserve Barry, native flags and the other banks")
{
    static const struct { u16 opponent; u16 slot; } valid[] = {
        {864, 864}, {1904, 1}, {2926, 1023},
    };
    static const u16 invalid[] = {0, 880, 881, 1903, 2767, 2927, 2928, 0xFFFF};
    u8 nativeFlags[sizeof(gSaveBlock1Ptr->flags)];

    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    SetTrainerTestMap(HORIZON_MAP_SINNOH_TWINLEAF_ROOM);
    EXPECT_EQ(HORIZON_ENTRY_BARRY_BATTLED, 235);
    EXPECT_EQ(TRAINER_FLAGS_START, 0x500);
    EXPECT_EQ(TRAINER_FLAGS_END, 0x85F);
    EXPECT_EQ(SYSTEM_FLAGS, 0x860);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(TRAINERS_COUNT, TRAINER_HORIZON_M14_JOHTO_LAST + 1);
    EXPECT_EQ(MAX_TRAINERS_COUNT, TRAINERS_COUNT);
    EXPECT_EQ(TRAINER_PARTNER(PARTNER_NONE), TRAINERS_COUNT);
    EXPECT_EQ(TRAINER_PARTNER(PARTNER_STEVEN), TRAINERS_COUNT + 1);
#else
    EXPECT_EQ(TRAINERS_COUNT, 2927);
    EXPECT_EQ(MAX_TRAINERS_COUNT, 2927);
    EXPECT_EQ(TRAINER_PARTNER(PARTNER_NONE), 2927);
    EXPECT_EQ(TRAINER_PARTNER(PARTNER_STEVEN), 2928);
#endif

    EXPECT(HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_BATTLED, TRUE));
    memcpy(nativeFlags, gSaveBlock1Ptr->flags, sizeof(nativeFlags));
    for (u32 i = 0; i < ARRAY_COUNT(valid); i++)
    {
        SetTrainerFlag(valid[i].opponent);
        EXPECT(HasTrainerBeenFought(valid[i].opponent));
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, valid[i].slot));
        for (u8 region = 0; region < HORIZON_REGION_SINNOH; region++)
            EXPECT(!HorizonSave_GetTrainerDefeated(region, valid[i].slot));
    }

    for (u32 i = 0; i < ARRAY_COUNT(invalid); i++)
    {
        EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH, invalid[i], TRUE));
        SetTrainerFlag(invalid[i]);
        EXPECT(!HasTrainerBeenFought(invalid[i]));
        ClearTrainerFlag(invalid[i]);
    }
    // Neither raw trainer flags nor the reserved global alias may touch these bits.
    FlagSet(TRAINER_FLAGS_START + 2);
    EXPECT(!FlagGet(TRAINER_FLAGS_START + 1));
    FlagClear(TRAINER_FLAGS_START + 1);
    EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, 2));
    EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, 1));
    EXPECT(HasTrainerBeenFought(TRAINER_HORIZON_BARRY));
    EXPECT_EQ(memcmp(nativeFlags, gSaveBlock1Ptr->flags, sizeof(nativeFlags)), 0);

    for (u32 i = 0; i < ARRAY_COUNT(valid); i++)
    {
        ClearTrainerFlag(valid[i].opponent);
        EXPECT(!HasTrainerBeenFought(valid[i].opponent));
        EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, valid[i].slot));
    }
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_BATTLED));
}

#ifdef HORIZON_M5_WORLD
TEST("Horizon M14: global opponents reject wrong regions and native aliases")
{
    static const struct { u16 id, slot; u8 region; } edges[] = {
        {854, 854, HORIZON_REGION_HOENN}, {855, 855, HORIZON_REGION_JOHTO},
        {864, 864, HORIZON_REGION_SINNOH}, {880, 880, HORIZON_REGION_JOHTO},
        {881, 1, HORIZON_REGION_KANTO}, {1903, 1023, HORIZON_REGION_KANTO},
        {1904, 1, HORIZON_REGION_SINNOH}, {2767, 0, HORIZON_REGION_INVALID},
        {2926, 1023, HORIZON_REGION_SINNOH}, {2927, 0, HORIZON_REGION_INVALID},
        {2932, 0, HORIZON_REGION_INVALID}, {2933, 900, HORIZON_REGION_JOHTO},
        {2988, 967, HORIZON_REGION_JOHTO}, {2989, 512, HORIZON_REGION_JOHTO},
        {3151, 674, HORIZON_REGION_JOHTO}, {3152, 0, HORIZON_REGION_INVALID},
    };
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    for (u32 i = 0; i < ARRAY_COUNT(edges); i++)
        for (u8 r = 0; r < HORIZON_REGION_COUNT; r++)
        {
            bool8 valid = r == edges[i].region;
            EXPECT_EQ(HorizonM4_SetOpponentDefeated(r, edges[i].id, TRUE), valid);
            EXPECT_EQ(HorizonSave_GetTrainerDefeated(r, edges[i].slot), valid);
            EXPECT_EQ(HorizonM4_SetOpponentDefeated(r, edges[i].id, FALSE), valid);
        }
    for (u16 id = 2989; id <= 3151; id++)
    {
        u16 slot = 512 + id - 2989;
        SetTrainerTestMap(HORIZON_MAP_JOHTO_NEW_BARK);
        FlagToggle(TRAINER_FLAGS_START + slot);
        SetTrainerFlag(slot);
        EXPECT(!HasTrainerBeenFought(id));
        SetTrainerFlag(id);
        FlagClear(TRAINER_FLAGS_START + slot);
        ClearTrainerFlag(slot);
        EXPECT(HasTrainerBeenFought(id));
        EXPECT(!FlagGet(TRAINER_FLAGS_START + slot));
        for (u8 r = 0; r < HORIZON_REGION_COUNT; r++)
        {
            EXPECT_EQ(HorizonSave_GetTrainerDefeated(r, slot), r == HORIZON_REGION_JOHTO);
            if (r != HORIZON_REGION_JOHTO)
                EXPECT(!HorizonM4_SetOpponentDefeated(r, id, TRUE));
        }
        SetTrainerTestMap(HORIZON_MAP_HOENN_ROUTE104);
        FlagSet(TRAINER_FLAGS_START + slot);
        EXPECT(HasTrainerBeenFought(slot));
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, id, FALSE));
        EXPECT(FlagGet(TRAINER_FLAGS_START + slot));
        ClearTrainerFlag(slot);
    }
}

TEST("Horizon M5: Johto route trainer IDs use only their own legacy save bank slots")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    u16 first = TRAINER_HORIZON_JOHTO_M5_FIRST;
    u16 last = TRAINER_HORIZON_JOHTO_M5_LAST;
    u16 firstSlot = TRAINER_HORIZON_JOHTO_M5_SAVE_FIRST;
    for (u16 id = first; id <= last; id++)
    {
        u16 slot = firstSlot + id - first;
        EXPECT(!HorizonM4_GetOpponentDefeated(HORIZON_REGION_JOHTO, id));
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, id, TRUE));
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, slot));
        for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        {
            if (region != HORIZON_REGION_JOHTO)
            {
                EXPECT(!HorizonM4_SetOpponentDefeated(region, id, TRUE));
                EXPECT(!HorizonSave_GetTrainerDefeated(region, slot));
            }
        }
    }
    EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, first - 1, TRUE));
    EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, TRAINER_HORIZON_M14_JOHTO_LAST + 1, TRUE));
    EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 880));
    HorizonSave_PrepareForCommit();
    EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
}
#endif

TEST("Horizon M4 Sinnoh: matching local opponent slots are independent in all four regions")
{
    static const u16 maps[] = {
        [HORIZON_REGION_JOHTO] = HORIZON_MAP_JOHTO_NEW_BARK,
        [HORIZON_REGION_KANTO] = HORIZON_MAP_KANTO_PALLET,
        [HORIZON_REGION_HOENN] = HORIZON_MAP_HOENN_ROUTE104,
        [HORIZON_REGION_SINNOH] = HORIZON_MAP_SINNOH_TWINLEAF_ROOM,
    };
#ifdef HORIZON_M5_WORLD
    static const u16 opponents[] = {2989, 1392, 512, 2415};
    const u16 slot = 512;
#else
    static const u16 opponents[] = {1, 881, 1, 1904};
    const u16 slot = 1;
#endif

    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
    {
        SetTrainerTestMap(maps[region]);
        SetTrainerFlag(opponents[region]);
        EXPECT(HasTrainerBeenFought(opponents[region]));
        for (u8 bank = 0; bank < HORIZON_REGION_COUNT; bank++)
            EXPECT_EQ(HorizonSave_GetTrainerDefeated(bank, slot), bank == region);
        ClearTrainerFlag(opponents[region]);
        EXPECT(!HasTrainerBeenFought(opponents[region]));
        if (region != HORIZON_REGION_SINNOH)
        {
            EXPECT(!HorizonM4_SetOpponentDefeated(region, 1904, TRUE));
            EXPECT(!HorizonM4_SetOpponentDefeated(region, 2926, TRUE));
        }
    }
#ifdef HORIZON_M5_WORLD
    EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_HOENN, 880, TRUE));
#else
    EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_HOENN, 880, TRUE));
#endif
    EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, 880, TRUE));
#ifdef HORIZON_M5_WORLD
    EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, 880));
#else
    EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, 880));
#endif
    EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 880));
    EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, 1903, TRUE));
    EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, 1023));
    EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, 1023));
}

TEST("Horizon M4 Sinnoh: native multi-battle setup resolves symbolic Steven after the new opponent range")
{
    static const u8 args[] = {
        TRAINER_HORIZON_BARRY & 0xFF, TRAINER_HORIZON_BARRY >> 8, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0,
        PARTNER_STEVEN, 0,
    };
    struct ScriptContext ctx = {.scriptPtr = args};
    const u16 map = HORIZON_MAP_SINNOH_TWINLEAF_ROOM;

    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_SINNOH);
    SetTrainerTestMap(map);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(map >> 8, map & 0xFF);
    SetMultiTrainerBattle(&ctx);
    EXPECT_EQ(TRAINER_BATTLE_PARAM.opponentA, TRAINER_HORIZON_BARRY);
#ifdef HORIZON_M5_WORLD
    EXPECT_EQ(gPartnerTrainerId, TRAINER_PARTNER(PARTNER_STEVEN));
    EXPECT(!IsPartnerTrainerId(TRAINERS_COUNT - 1));
    EXPECT(!IsPartnerTrainerId(TRAINERS_COUNT));
#else
    EXPECT_EQ(gPartnerTrainerId, 2928);
    EXPECT(!IsPartnerTrainerId(2926));
    EXPECT(!IsPartnerTrainerId(2927));
#endif
    EXPECT(IsPartnerTrainerId(gPartnerTrainerId));
    EXPECT_EQ(GetPartnerIdFromTrainerId(gPartnerTrainerId), PARTNER_STEVEN);
    gSpecialVar_0x8005 = MULTI_BATTLE_2_VS_1;
    BattleSetup_StartMultiBattle();
    ResetTasks();
    EXPECT(gBattleTypeFlags & BATTLE_TYPE_INGAME_PARTNER);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PARTNER][0], MON_DATA_SPECIES), SPECIES_METANG);
    EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH, gPartnerTrainerId, TRUE));
    EXPECT(!HasTrainerBeenFought(TRAINER_HORIZON_BARRY));
}

TEST("Horizon M4 Sinnoh: Defog is acquired globally and needs the local Relic Badge")
{
    const u16 sinnoh = HORIZON_MAP_SINNOH_TWINLEAF_ROOM;
    const u16 hoenn = HORIZON_MAP_HOENN_ROUTE104;
    const u16 johto = HORIZON_MAP_JOHTO_NEW_BARK;
    const u16 kanto = HORIZON_MAP_KANTO_PALLET;

    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    SetTrainerTestMap(hoenn);
    EXPECT(AddBagItem(ITEM_HM_FLASH, 1));
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_FLASH));
    EXPECT(!HorizonSave_HasFieldAction(HORIZON_ACTION_DEFOG));

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    EXPECT(AddBagItem(ITEM_HORIZON_DEFOG, 1));
    EXPECT(RemoveBagItem(ITEM_HORIZON_DEFOG, 1));
    EXPECT(HorizonSave_HasFieldAction(HORIZON_ACTION_DEFOG));
    EXPECT(!HorizonSave_HasFieldAction(HORIZON_ACTION_FLASH));
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_DEFOG, sinnoh >> 8, sinnoh & 0xFF));

    for (u8 region = 0; region < HORIZON_REGION_COUNT; region++)
        EXPECT(HorizonSave_GrantBadge(region, 2));
    EXPECT(HorizonField_CanUseActionInMap(HORIZON_ACTION_DEFOG, sinnoh >> 8, sinnoh & 0xFF));
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_DEFOG, hoenn >> 8, hoenn & 0xFF));
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_DEFOG, johto >> 8, johto & 0xFF));
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_DEFOG, kanto >> 8, kanto & 0xFF));
}

void Test_CreateNPCTrainerParty(struct Pokemon *party, u16 trainerNum);

TEST("Horizon M4 Sinnoh: all named encounters use total badge tiers and role offsets")
{
    u8 home;
    PARAMETRIZE { home = HORIZON_REGION_JOHTO; }
    PARAMETRIZE { home = HORIZON_REGION_KANTO; }
    static const u8 thresholds[] = {0, 3, 4, 7, 8, 15, 16, 23, 24, 32};
    static const u8 tiers[] = {0, 0, 1, 1, 2, 2, 3, 3, 4, 4};
    for (u8 sample = 0; sample < ARRAY_COUNT(thresholds); sample++)
    {
        NewGameInitData();
        HorizonSave_InitNewGame(home);
        SetTrainerTestMap(HORIZON_MAP_SINNOH_TWINLEAF_ROOM);
        for (u8 b = 0; b < thresholds[sample]; b++)
            HorizonSave_GrantBadge(b / 8, b % 8);
        for (u8 q = 0; q <= 3; q++)
        {
            if (q) HorizonSave_GrantQualification(q - 1);
            EXPECT_EQ(HorizonSave_GetQualificationCount(), q);
            for (u8 encounter = 0; encounter < 28; encounter++)
            {
                u16 trainer = TRAINER_HORIZON_SINNOH_FIRST + encounter;
                const struct HorizonTrainerRoster *roster = HorizonRules_GetTrainerRoster(500 + encounter);
                const struct HorizonTrainerTeam *team = HorizonRules_GetTrainerTeam(trainer);
                EXPECT(roster != NULL);
                EXPECT(team != NULL);
                if (team == NULL || roster == NULL) continue;
                EXPECT(team == &roster->teams[tiers[sample]]);
                EXPECT(!IsPartnerTrainerId(trainer));
                u8 role = encounter < 8 ? HORIZON_OPPONENT_GYM : encounter < 12 ? HORIZON_OPPONENT_ELITE
                        : encounter == 12 ? HORIZON_OPPONENT_CHAMPION : HORIZON_OPPONENT_BOSS;
                EXPECT_EQ(roster->role, role);
                EXPECT_EQ(roster->region, HORIZON_REGION_SINNOH);
                EXPECT_EQ(HorizonRules_ScaleTrainerLevel(trainer, team->size - 1, team->size),
                    HorizonRules_OpponentLevel(thresholds[sample], q, role,
                        encounter < 8 && !HorizonSave_HasBadge(HORIZON_REGION_SINNOH, encounter), 0));
                if (encounter == 12) EXPECT_EQ(team->nationalDex[team->size - 1], NATIONAL_DEX_GARCHOMP);
                EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH, trainer, TRUE));
                EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, encounter + 1));
                EXPECT(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, 864));
                for (u8 r = 0; r < HORIZON_REGION_SINNOH; r++)
                    EXPECT(!HorizonSave_GetTrainerDefeated(r, encounter + 1));
            }
        }
        HorizonSave_PrepareForCommit();
        EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
    }
}

TEST("Horizon M4 Sinnoh: all five Barry factories counter the saved starter choice")
{
    u8 choice;
    PARAMETRIZE { choice = 1; }
    PARAMETRIZE { choice = 2; }
    PARAMETRIZE { choice = 3; }
    static const u16 base[] = {SPECIES_NONE, SPECIES_CHIMCHAR, SPECIES_PIPLUP, SPECIES_TURTWIG};
    static const u8 counts[] = {0, 4, 8, 16, 24};
    struct Pokemon party[PARTY_SIZE] = {0};
    for (u8 tier = 0; tier < ARRAY_COUNT(counts); tier++)
    {
        NewGameInitData();
        HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        HorizonEntry_InitFresh();
        HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_ARRIVED, TRUE);
        HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_INTRO, TRUE);
        HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_TV_WATCHED, TRUE);
        HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_ENTRY_BARRY_VISITED, TRUE);
        EXPECT(HorizonEntry_Choose(HORIZON_REGION_SINNOH, choice));
        for (u8 b = 0; b < counts[tier]; b++) HorizonSave_GrantBadge(b / 8, b % 8);
        SetTrainerTestMap(HORIZON_MAP_SINNOH_TWINLEAF_ROOM);
        gBattleTypeFlags = BATTLE_TYPE_TRAINER;
        for (u16 trainer = TRAINER_HORIZON_SINNOH_BARRY_203; trainer <= TRAINER_HORIZON_SINNOH_BARRY_LEAGUE; trainer++)
        {
            memset(party, 0, sizeof(party));
            Test_CreateNPCTrainerParty(party, trainer);
            const struct HorizonTrainerTeam *team = HorizonRules_GetTrainerTeam(trainer);
            u8 ace = team->size - 1;
            u8 level = HorizonRules_ScaleTrainerLevel(trainer, ace, team->size);
            EXPECT_EQ(GetMonData(&party[ace], MON_DATA_SPECIES), HorizonRules_ResolveRegularEvolution(base[choice], level));
            EXPECT_EQ(GetMonData(&party[ace], MON_DATA_LEVEL), level);
            EXPECT_NE(GetMonData(&party[ace], MON_DATA_MOVE1), MOVE_NONE);
            for (u8 slot = 0; slot < ace; slot++)
            {
                u16 dex = team->nationalDex[slot];
                if (choice == 2 && (dex == 418 || dex == 419)) dex = dex == 418 ? 77 : 78;
                if (choice == 3 && (dex == 315 || dex == 407)) dex = dex == 315 ? 77 : 78;
                EXPECT_EQ(GetMonData(&party[slot], MON_DATA_SPECIES), NationalPokedexNumToSpecies(dex));
            }
            if (team->size < PARTY_SIZE) EXPECT_EQ(GetMonData(&party[team->size], MON_DATA_SPECIES), SPECIES_NONE);
            EXPECT(!HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH, trainer));
        }
        EXPECT_EQ(TRAINER_HORIZON_BARRY, 864);
        EXPECT(!HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_BARRY));
    }
}

static void SetSinnohGiftPrerequisites(void)
{
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_DEX_RECOVERED, TRUE);
    HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_SINNOH_CYRUS_CELESTIC, TRUE);
    HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, 7);
}

TEST("Horizon M4 Sinnoh: eight pickups commit only after delivery and never mint twice")
{
    bool8 duplicate;
    PARAMETRIZE { duplicate = FALSE; }
    PARAMETRIZE { duplicate = TRUE; }
    static const u16 maps[] = {0x5143, 0x502D, 0x513A, 0x506A, 0x523F, 0x5149, 0x5217, 0x5070};
    static const u16 items[] = {ITEM_HM_ROCK_SMASH, ITEM_HM_CUT, ITEM_HORIZON_DEFOG, ITEM_HM_FLY,
        ITEM_HM_SURF, ITEM_HM_STRENGTH, ITEM_HORIZON_ROCK_CLIMB, ITEM_HM_WATERFALL};
    static const u8 actions[] = {HORIZON_ACTION_ROCK_SMASH, HORIZON_ACTION_CUT, HORIZON_ACTION_DEFOG,
        HORIZON_ACTION_FLY, HORIZON_ACTION_SURF, HORIZON_ACTION_STRENGTH, HORIZON_ACTION_ROCK_CLIMB, HORIZON_ACTION_WATERFALL};
    for (u8 gift = 0; gift < ARRAY_COUNT(maps); gift++)
    {
        NewGameInitData();
        HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
        SetTrainerTestMap(maps[gift]);
        SetSinnohGiftPrerequisites();
        if (duplicate) HorizonSave_GrantFieldAction(actions[gift]);
        u16 item = duplicate ? ITEM_RARE_CANDY : items[gift];
        struct BagPocket *pocket = &gBagPockets[GetItemPocket(item)];
        gSpecialVar_0x8004 = gift;
#ifdef HORIZON_M5_WORLD
        if (item >= ITEM_HM01 && item <= ITEM_HM08)
        {
            for (u16 i = 0; i < pocket->capacity; i++)
                BagPocket_SetSlotItemIdAndCount(pocket, i, ITEM_TM01 + i, 1);
            EXPECT_EQ(GetFreeSpaceForItemInBag(item), 0);
            EXPECT(CheckBagHasSpace(item, 1));
        }
        else
#endif
        {
            for (u16 i = 0; i < pocket->capacity; i++)
                BagPocket_SetSlotItemIdAndCount(pocket, i, item, MAX_BAG_ITEM_CAPACITY);
            EXPECT(!CheckBagHasSpace(item, 1));
            EXPECT_EQ(HorizonSinnoh_DeliverGift(), HORIZON_SINNOH_GIFT_FULL);
            EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_GIFT_BASE + gift));
            EXPECT(!HorizonSinnoh_HasGift());
            EXPECT_EQ(HorizonSave_HasFieldAction(actions[gift]), duplicate);
            for (u16 i = 0; i < pocket->capacity; i++)
                BagPocket_SetSlotItemIdAndCount(pocket, i, ITEM_NONE, 0);
        }
        EXPECT_EQ(HorizonSinnoh_DeliverGift(), duplicate ? HORIZON_SINNOH_GIFT_CANDY : HORIZON_SINNOH_GIFT_SKILL);
        EXPECT_EQ(CountTotalItemQuantityInBag(item), 1);
        EXPECT(HorizonSave_HasFieldAction(actions[gift]));
        EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_GIFT_BASE + gift));
        EXPECT(HorizonSinnoh_HasGift());
        static const u16 mirrors[] = {0, 0, FLAG_HIDE_HORIZON_SINNOH_GIFT_DEFOG,
            FLAG_HIDE_HORIZON_SINNOH_GIFT_FLY, 0, 0, FLAG_HIDE_HORIZON_SINNOH_GIFT_ROCKCLIMB, 0};
        if (mirrors[gift])
        {
            FlagClear(mirrors[gift]);
            HorizonSinnoh_SyncGifts();
            EXPECT(FlagGet(mirrors[gift]));
        }
        HorizonSave_PrepareForCommit();
        EXPECT_EQ(HorizonSave_ValidateLoaded(), HORIZON_SAVE_OK);
        SetTrainerTestMap(MAP_ROUTE104);
        EXPECT_EQ(HorizonSinnoh_DeliverGift(), HORIZON_SINNOH_GIFT_LOCKED);
        SetTrainerTestMap(maps[gift]);
        EXPECT_EQ(HorizonSinnoh_DeliverGift(), HORIZON_SINNOH_GIFT_DONE);
        EXPECT_EQ(CountTotalItemQuantityInBag(item), 1);
        EXPECT_EQ(gPartiesCount[B_TRAINER_PLAYER], 0);
        if (!duplicate) EXPECT_EQ(CountTotalItemQuantityInBag(ITEM_RARE_CANDY), 0);
    }
}

TEST("Horizon M4 Sinnoh: late pickups require local story and badge, early guides do not")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    static const u16 lateMaps[] = {0x506A, 0x523F, 0x5070};
    static const u8 gifts[] = {3, 4, 7};
    for (u8 i = 0; i < ARRAY_COUNT(gifts); i++)
    {
        SetTrainerTestMap(lateMaps[i]);
        gSpecialVar_0x8004 = gifts[i];
        HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 7);
        EXPECT_EQ(HorizonSinnoh_DeliverGift(), HORIZON_SINNOH_GIFT_LOCKED);
        EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_GIFT_BASE + gifts[i]));
    }
    SetTrainerTestMap(0x5149);
    gSpecialVar_0x8004 = 5;
    EXPECT_EQ(HorizonSinnoh_DeliverGift(), HORIZON_SINNOH_GIFT_SKILL);
    EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_SINNOH));
    EXPECT(!HorizonField_CanUseActionHere(HORIZON_ACTION_STRENGTH));
    HorizonSave_GrantBadge(HORIZON_REGION_SINNOH, 5);
    EXPECT(HorizonField_CanUseActionHere(HORIZON_ACTION_STRENGTH));
}

TEST("Horizon M4 Sinnoh: ordered Gym badges survive full TM pockets and never mint twice")
{
    static const u16 maps[]={0x5020,0x502F,0x5044,0x5061,0x5056,0x5015,0x5100,0x5076};
    static const u16 items[]={ITEM_TM_STEALTH_ROCK,ITEM_TM_GRASS_KNOT,ITEM_TM_SHADOW_CLAW,
        ITEM_TM_DRAIN_PUNCH,ITEM_TM_BRINE,ITEM_TM_FLASH_CANNON,ITEM_TM_AVALANCHE,ITEM_TM_CHARGE_BEAM};
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    for(u8 badge=0;badge<8;badge++)
    {
        SetTrainerTestMap(maps[badge]);
        gSpecialVar_0x8004=badge;
        EXPECT_EQ(HorizonSinnoh_GymReward(),4);
        EXPECT(!HorizonSave_HasBadge(HORIZON_REGION_SINNOH,badge));
        HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,1904+badge,TRUE);
        struct BagPocket *pocket=&gBagPockets[GetItemPocket(items[badge])];
        for(u16 i=0;i<pocket->capacity;i++) BagPocket_SetSlotItemIdAndCount(pocket,i,items[badge],MAX_BAG_ITEM_CAPACITY);
        EXPECT_EQ(HorizonSinnoh_GymReward(),0);
        EXPECT(HorizonSave_HasBadge(HORIZON_REGION_SINNOH,badge));
        EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_SINNOH,176+badge));
        for(u16 i=0;i<pocket->capacity;i++) BagPocket_SetSlotItemIdAndCount(pocket,i,ITEM_NONE,0);
        EXPECT_EQ(HorizonSinnoh_GymReward(),1);
        EXPECT_EQ(CountTotalItemQuantityInBag(items[badge]),1);
        EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,176+badge));
        EXPECT_EQ(HorizonSinnoh_GymReward(),3);
        EXPECT_EQ(CountTotalItemQuantityInBag(items[badge]),1);
        for(u8 region=0;region<3;region++)
        {
            EXPECT_EQ(HorizonSave_GetBadges(region),0);
            EXPECT(!HorizonSave_GetFlag(region,176+badge));
        }
    }
}

TEST("Horizon M4 Sinnoh: Gym order and Barry gates use only the Sinnoh badge bank")
{
    static const u16 maps[]={0x516E,0x503F,0x5054,0x5013,0x5108};
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    for(u8 r=0;r<3;r++) for(u8 b=0;b<8;b++) HorizonSave_GrantBadge(r,b);
    for(u8 i=0;i<5;i++)
    {
        SetTrainerTestMap(maps[i]); gSpecialVar_0x8004=i;
        EXPECT_EQ(HorizonSinnoh_BarryReady(),i==0);
    }
    SetTrainerTestMap(0x5076); gSpecialVar_0x8004=7;
    HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,1911,TRUE);
    EXPECT_EQ(HorizonSinnoh_GymReward(),4);
    EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_SINNOH),0);
    for(u8 b=0;b<8;b++) HorizonSave_GrantBadge(HORIZON_REGION_SINNOH,b);
    for(u8 i=0;i<5;i++)
    {
        SetTrainerTestMap(maps[i]); gSpecialVar_0x8004=i;
        EXPECT(HorizonSinnoh_BarryReady());
        EXPECT(!HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,1917+i));
    }
    EXPECT(!HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,864));
}

TEST("Horizon M4 Sinnoh: all eight leader factories instantiate five scaled legal rosters")
{
    static const u8 counts[]={0,4,8,16,24};
    struct Pokemon party[PARTY_SIZE]={0};
    for(u8 tier=0;tier<5;tier++)
    {
        NewGameInitData(); HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
        for(u8 b=0;b<counts[tier];b++) HorizonSave_GrantBadge(b/8,b%8);
        SetTrainerTestMap(0x5020); gBattleTypeFlags=BATTLE_TYPE_TRAINER;
        for(u8 gym=0;gym<8;gym++)
        {
            u16 trainer=1904+gym;
            const struct HorizonTrainerTeam *team=HorizonRules_GetTrainerTeam(trainer);
            memset(party,0,sizeof(party)); Test_CreateNPCTrainerParty(party,trainer);
            for(u8 i=0;i<team->size;i++)
            {
                u8 level=HorizonRules_ScaleTrainerLevel(trainer,i,team->size);
                EXPECT_EQ(GetMonData(&party[i],MON_DATA_LEVEL),level);
                EXPECT(HorizonRules_IsAllowedSpecies(GetMonData(&party[i],MON_DATA_SPECIES)));
                EXPECT_NE(GetMonData(&party[i],MON_DATA_MOVE1),MOVE_NONE);
            }
            if(team->size<PARTY_SIZE) EXPECT_EQ(GetMonData(&party[team->size],MON_DATA_SPECIES),SPECIES_NONE);
            EXPECT(!HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,trainer));
        }
    }
}


struct SinnohStoryEvent { u16 map; u8 receipt, prerequisite, badge; u16 mirror, opponentA, opponentB; };
#include "horizon_sinnoh_campaign_events.h"

TEST("Horizon M4 Sinnoh: all Galactic receipts require local scenes and both tag opponents")
{
    u8 home;
    PARAMETRIZE { home=HORIZON_REGION_JOHTO; }
    PARAMETRIZE { home=HORIZON_REGION_KANTO; }
    NewGameInitData(); HorizonSave_InitNewGame(home);gBattleOutcome=B_OUTCOME_LOST;
    for(u8 b=0;b<8;b++) HorizonSave_GrantBadge(HORIZON_REGION_SINNOH,b);
    HorizonSave_GrantFieldAction(HORIZON_ACTION_ROCK_CLIMB);
    for(u8 i=0;i<ARRAY_COUNT(sSinnohStoryEvents);i++)
    {
        const struct SinnohStoryEvent *e=&sSinnohStoryEvents[i];
        SetTrainerTestMap(e->map);gSpecialVar_0x8004=e->receipt;
        if(e->prerequisite!=255) HorizonSave_SetFlag(HORIZON_REGION_SINNOH,e->prerequisite,FALSE);
        if(e->prerequisite!=255) EXPECT_EQ(HorizonSinnoh_StoryReady(),0);
        if(e->prerequisite!=255) HorizonSave_SetFlag(HORIZON_REGION_SINNOH,e->prerequisite,TRUE);
        if(e->receipt==195) for(u8 b=192;b<195;b++) HorizonSave_SetFlag(HORIZON_REGION_SINNOH,b,TRUE);
        EXPECT_EQ(HorizonSinnoh_StoryReady(),1);
        if(e->opponentA)
        {
            EXPECT_EQ(HorizonSinnoh_StoryComplete(),0);
            HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,e->opponentA,TRUE);
            if(e->opponentB) { EXPECT_EQ(HorizonSinnoh_StoryComplete(),0); HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,e->opponentB,TRUE); }
        }
        EXPECT_EQ(HorizonSinnoh_StoryComplete(),1);
        EXPECT_EQ(HorizonSinnoh_StoryReady(),2);
        EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,e->receipt));
        EXPECT_EQ(HorizonSinnoh_StoryComplete(),2);
    }
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,151));
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,156));
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_SINNOH,HORIZON_SINNOH_ACUITY_CRISIS));
    EXPECT_EQ(HorizonSave_GetQualificationMask(),0);
    EXPECT_EQ(HorizonSave_GetBadges(home),0);
}

TEST("Horizon M4 Sinnoh: lake states restore and Rowan gates Sunyshore including Fly")
{
    NewGameInitData();HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    SetTrainerTestMap(0x5167);
    EXPECT(HorizonM3_BlocksTransition(0x5167,0x521F));
    EXPECT(!HorizonM4_CanFlySinnoh(0x5070));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,147,TRUE);HorizonSinnoh_CampaignSync();
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,218));
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,219));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,159,TRUE);HorizonSinnoh_CampaignSync();
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_SINNOH,218));
    EXPECT(!HorizonSave_GetFlag(HORIZON_REGION_SINNOH,219));
    // Giratina resolution and the Cynthia conversation alone never open 222.
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,197,TRUE);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,198,TRUE);
    EXPECT(HorizonM3_BlocksTransition(0x5167,0x521F));
    SetTrainerTestMap(0x4D0A);gSpecialVar_0x8004=199;
    EXPECT_EQ(HorizonSinnoh_StoryComplete(),1);
    EXPECT(!HorizonM3_BlocksTransition(0x5167,0x521F));
    EXPECT(HorizonM4_CanFlySinnoh(0x5070));
    // Lower Route 206 stays a foot route before the Bicycle rescue.
    EXPECT(!HorizonM3_BlocksTransition(0x5173,0x5174));
#ifdef HORIZON_M5_WORLD
    EXPECT(!HorizonM3_BlocksTransition(0x502D,0x503A));
    EXPECT(!HorizonM3_BlocksTransition(0x5174,0x5175));
#else
    EXPECT(HorizonM3_BlocksTransition(0x502D,0x503A));
#endif
}

TEST("Horizon M4 Sinnoh: Giratina capture KO flee and loss have distinct durable outcomes")
{
    u8 outcome;
    PARAMETRIZE { outcome=B_OUTCOME_CAUGHT; }
    PARAMETRIZE { outcome=B_OUTCOME_WON; }
    PARAMETRIZE { outcome=B_OUTCOME_RAN; }
    PARAMETRIZE { outcome=B_OUTCOME_LOST; }
    PARAMETRIZE { outcome=B_OUTCOME_DREW; }
#ifdef HORIZON_M5_WORLD
    PARAMETRIZE { outcome=B_OUTCOME_PLAYER_TELEPORTED; }
    PARAMETRIZE { outcome=B_OUTCOME_MON_TELEPORTED; }
#endif
    NewGameInitData();HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    SetTrainerTestMap(0x5255);
    EXPECT(!HorizonSinnoh_GiratinaReady());
    static const u8 bits[]={175,192,193,194,195,200};
    for(u8 i=0;i<ARRAY_COUNT(bits);i++) HorizonSave_SetFlag(HORIZON_REGION_SINNOH,bits[i],TRUE);
    EXPECT(HorizonSinnoh_GiratinaReady());
    HorizonSinnoh_ResolveGiratina(outcome);
    bool8 resolved=outcome==B_OUTCOME_CAUGHT||outcome==B_OUTCOME_WON||outcome==B_OUTCOME_RAN;
#ifdef HORIZON_M5_WORLD
    resolved |= outcome==B_OUTCOME_PLAYER_TELEPORTED||outcome==B_OUTCOME_MON_TELEPORTED;
#endif
    EXPECT_EQ(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,197),resolved);
    EXPECT_EQ(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,196),outcome==B_OUTCOME_CAUGHT);
    HorizonSinnoh_Blackout();
    EXPECT_EQ(HorizonSinnoh_GiratinaReady(),!resolved);
    for(u8 i=0;i<3;i++) EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,192+i));
    HorizonSave_PrepareForCommit();EXPECT_EQ(HorizonSave_ValidateLoaded(),HORIZON_SAVE_OK);
}

TEST("Horizon M4 Sinnoh: captured Origin normalizes in both party and PC on realm exit")
{
    NewGameInitData();HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    SetTrainerTestMap(0x5255);
    CreateMon(&gParties[B_TRAINER_PLAYER][0],SPECIES_GIRATINA_ORIGIN,47,1,OTID_STRUCT_PLAYER_ID);
    CreateBoxMon(GetBoxedMonPtr(0,0),SPECIES_GIRATINA_ORIGIN,47,1,OTID_STRUCT_PLAYER_ID);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0],MON_DATA_SPECIES),SPECIES_GIRATINA_ORIGIN);
    EXPECT_EQ(GetBoxMonData(GetBoxedMonPtr(0,0),MON_DATA_SPECIES),SPECIES_GIRATINA_ORIGIN);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0],MON_DATA_HELD_ITEM),ITEM_NONE);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,196,TRUE);
    SetTrainerTestMap(0x5145);HorizonSinnoh_CampaignSync();
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0],MON_DATA_SPECIES),SPECIES_GIRATINA_ALTERED);
    EXPECT_EQ(GetBoxMonData(GetBoxedMonPtr(0,0),MON_DATA_SPECIES),SPECIES_GIRATINA_ALTERED);
    EXPECT_EQ(GetMonData(&gParties[B_TRAINER_PLAYER][0],MON_DATA_LEVEL),47);
}

TEST("Horizon M4 Sinnoh: League predecessors and blackout never reuse career wins")
{
    NewGameInitData();HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    for(u8 b=0;b<8;b++) HorizonSave_GrantBadge(HORIZON_REGION_SINNOH,b);
    for(u8 i=0;i<5;i++) HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,1912+i,TRUE);
    HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,1921,TRUE);
    SetTrainerTestMap(0x5108);EXPECT(HorizonSinnoh_LeagueBegin());
    for(u8 i=0;i<5;i++)
    {
        for(u8 j=0;j<5;j++)
        {
            EXPECT_EQ(HorizonM3_BlocksTransition(0x5108,0x5109+2*j),i!=j);
            EXPECT_EQ(HorizonM3_BlocksTransition(0x5108,0x510A+2*j),i!=j);
        }
        SetTrainerTestMap(0x510A+2*i);gSpecialVar_0x8004=i;
        EXPECT(HorizonSinnoh_LeagueReady());
        TRAINER_BATTLE_PARAM.opponentA=1912+i;gBattleOutcome=B_OUTCOME_LOST;
        EXPECT(!HorizonSinnoh_LeagueWin());
        gBattleOutcome=B_OUTCOME_WON;TRAINER_BATTLE_PARAM.opponentA=1912+(i+1)%5;
        EXPECT(!HorizonSinnoh_LeagueWin());
        TRAINER_BATTLE_PARAM.opponentA=1912+i;EXPECT(HorizonSinnoh_LeagueWin());
        EXPECT(!HorizonSinnoh_LeagueWin());
        HorizonSave_PrepareForCommit();EXPECT_EQ(HorizonSave_ValidateLoaded(),HORIZON_SAVE_OK);
    }
    EXPECT(!HorizonM3_BlocksTransition(0x5112,0x5114));
    HorizonSinnoh_Blackout();EXPECT(HorizonM3_BlocksTransition(0x5112,0x5114));
    EXPECT_EQ(VarGet(0x40DC),0);EXPECT_EQ(HorizonSave_GetQualificationMask(),0);
    for(u8 i=0;i<5;i++) EXPECT(HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,1912+i));
    EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_SINNOH),255);
}


TEST("Horizon M4 Sinnoh: only a complete pending Hall run grants the Sinnoh career bit")
{
    NewGameInitData();HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_HOENN);
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_RED);
    for(u8 b=0;b<8;b++) HorizonSave_GrantBadge(HORIZON_REGION_SINNOH,b);
    SetTrainerTestMap(0x5114);VarSet(0x40DC,0);
    EXPECT(!HorizonSinnoh_PrepareHall());EXPECT_EQ(HorizonSave_GetQualificationMask(),3);
    VarSet(0x40DC,0x8105);SetTrainerTestMap(0x5112);
    EXPECT(!HorizonSinnoh_PrepareHall());EXPECT_EQ(HorizonSave_GetQualificationMask(),3);
    SetTrainerTestMap(0x5114);bool8 clear=FlagGet(FLAG_SYS_GAME_CLEAR);
    EXPECT(HorizonSinnoh_PrepareHall());
    EXPECT_EQ(HorizonSave_GetQualificationMask(),7);
    EXPECT_EQ(HorizonSave_GetQualificationCount(),3);
    EXPECT_EQ(FlagGet(FLAG_SYS_GAME_CLEAR),clear);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,203));
    EXPECT(HorizonSinnoh_PrepareHall());EXPECT_EQ(HorizonSave_GetQualificationCount(),3);
    HorizonSave_PrepareForCommit();EXPECT_EQ(HorizonSave_ValidateLoaded(),HORIZON_SAVE_OK);
}

TEST("Horizon M4 Sinnoh: Works Key opens the Windworks approach before Mars")
{
    NewGameInitData();HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    EXPECT(HorizonSinnoh_BlocksCampaignTransition(0x5117,0x5118));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,134,TRUE);
    EXPECT(!HorizonSinnoh_BlocksCampaignTransition(0x5228,0x5171));
    EXPECT(!HorizonSinnoh_BlocksCampaignTransition(0x5171,0x5117));
    EXPECT(!HorizonSinnoh_BlocksCampaignTransition(0x5117,0x5118));
    EXPECT(HorizonSinnoh_BlocksCampaignTransition(0x5171,0x511A));
    EXPECT(HorizonSinnoh_BlocksCampaignTransition(0x5171,0x5119));
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,135,TRUE);
    EXPECT(!HorizonSinnoh_BlocksCampaignTransition(0x5171,0x511A));
    EXPECT(!HorizonSinnoh_BlocksCampaignTransition(0x5171,0x5119));
}

TEST("Horizon M4 Sinnoh: rebuilt Gym recovery moves player and follower after live puzzle load")
{
    static const u16 maps[]={0x5020,0x502F,0x5041,0x5042,0x5043,0x5044,0x5061,
                             0x5056,0x5015,0x5100,0x5074,0x5075,0x5076};
    NewGameInitData();HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    HorizonSave_GrantBadge(HORIZON_REGION_SINNOH,0);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH,134,TRUE);
    for(u8 i=0;i<ARRAY_COUNT(maps);i++)
    {
        SetTrainerTestMap(maps[i]);
        gMapHeader=*Overworld_GetMapHeaderByGroupAndId(maps[i]>>8,maps[i]&255);
        gSaveBlock1Ptr->mapLayoutId=gMapHeader.mapLayoutId;
        memset(gObjectEvents,0,sizeof(gObjectEvents));
        InitMap();
#ifndef HORIZON_M5_WORLD
        MapGridSetMetatileEntryAt(12+MAP_OFFSET,21+MAP_OFFSET,0x3400);
#endif
        HorizonSinnoh_GymLoad();
#ifndef HORIZON_M5_WORLD
        EXPECT_EQ(MapGridGetCollisionAt(12+MAP_OFFSET,21+MAP_OFFSET),0);
#endif
#ifdef HORIZON_M5_WORLD
        gSaveBlock1Ptr->pos.x = -1;
        gSaveBlock1Ptr->pos.y = -1;
#else
        gSaveBlock1Ptr->pos.x=maps[i]==0x502F?9:0;
        gSaveBlock1Ptr->pos.y=maps[i]==0x502F?10:0;
#endif
        for(u8 j=0;j<2;j++)
        {
            struct ObjectEvent *o=&gObjectEvents[j];
            o->active=TRUE;o->isPlayer=j==0;o->localId=j?OBJ_EVENT_ID_FOLLOWER:OBJ_EVENT_ID_PLAYER;
            if(j==0)o->graphicsId=GetPlayerAvatarGraphicsIdByStateIdAndGender(PLAYER_AVATAR_STATE_SURFING,gSaveBlock2Ptr->playerGender);
            o->currentCoords.x=gSaveBlock1Ptr->pos.x+MAP_OFFSET;
            o->currentCoords.y=gSaveBlock1Ptr->pos.y+MAP_OFFSET;
            o->heldMovementActive=TRUE;o->frozen=TRUE;
        }
        HorizonM4_EnsureSinnohGymLanding();
#ifdef HORIZON_M5_WORLD
        EXPECT(gSaveBlock1Ptr->pos.x >= 0 && gSaveBlock1Ptr->pos.x < gMapHeader.mapLayout->width);
        EXPECT(gSaveBlock1Ptr->pos.y >= 0 && gSaveBlock1Ptr->pos.y < gMapHeader.mapLayout->height);
        EXPECT_EQ(MapGridGetCollisionAt(gSaveBlock1Ptr->pos.x + MAP_OFFSET, gSaveBlock1Ptr->pos.y + MAP_OFFSET), 0);
        const s16 expX = gSaveBlock1Ptr->pos.x + MAP_OFFSET;
        const s16 expY = gSaveBlock1Ptr->pos.y + MAP_OFFSET;
        for(u8 j=0;j<2;j++)
        {
            const struct ObjectEvent *o=&gObjectEvents[j];
            EXPECT_EQ(o->initialCoords.x,expX);EXPECT_EQ(o->initialCoords.y,expY);
            EXPECT_EQ(o->currentCoords.x,expX);EXPECT_EQ(o->currentCoords.y,expY);
            EXPECT_EQ(o->previousCoords.x,expX);EXPECT_EQ(o->previousCoords.y,expY);
#else
        EXPECT_EQ(gSaveBlock1Ptr->pos.x,12);EXPECT_EQ(gSaveBlock1Ptr->pos.y,21);
        for(u8 j=0;j<2;j++)
        {
            const struct ObjectEvent *o=&gObjectEvents[j];
            EXPECT_EQ(o->initialCoords.x,19);EXPECT_EQ(o->initialCoords.y,28);
            EXPECT_EQ(o->currentCoords.x,19);EXPECT_EQ(o->currentCoords.y,28);
            EXPECT_EQ(o->previousCoords.x,19);EXPECT_EQ(o->previousCoords.y,28);
#endif
#ifdef HORIZON_M5_WORLD
            EXPECT_EQ((u8)o->currentElevation, MapGridGetElevationAt(expX, expY));
            EXPECT(!o->heldMovementActive);EXPECT(!o->frozen);
#else
            EXPECT_EQ((u8)o->currentElevation,3);EXPECT(!o->heldMovementActive);EXPECT(!o->frozen);
#endif
            if(j==0)EXPECT_EQ(o->graphicsId,GetPlayerAvatarGraphicsIdByStateIdAndGender(PLAYER_AVATAR_STATE_NORMAL,gSaveBlock2Ptr->playerGender));
        }
        HorizonM4_EnsureSinnohGymLanding();
#ifdef HORIZON_M5_WORLD
        EXPECT_EQ(gSaveBlock1Ptr->pos.x, expX - MAP_OFFSET);
        EXPECT_EQ(gSaveBlock1Ptr->pos.y, expY - MAP_OFFSET);
#else
        EXPECT_EQ(gSaveBlock1Ptr->pos.x,12);EXPECT_EQ(gSaveBlock1Ptr->pos.y,21);
#endif
        EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_SINNOH),1);
        EXPECT(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,134));
    }
}

#endif
