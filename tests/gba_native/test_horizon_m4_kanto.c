#include "global.h"
#ifdef HORIZON_M4_KANTO_MAPS
#include "test/test.h"
#include "constants/maps.h"
#include "constants/flags.h"
#include "horizon_gba_kanto_story.h"
#include "horizon_gba_kanto_maps.h"
#include "horizon_gba_save.h"
#include "horizon_gba_entry.h"
#include "event_data.h"
#include "fieldmap.h"
#include "new_game.h"
#include "overworld.h"
#include "wild_encounter.h"
#include "constants/heal_locations.h"
#include "constants/region_map_sections.h"
#include "horizon_gba_field_actions.h"
#include "horizon_kanto_fly.h"
#include "region_map.h"
#ifdef HORIZON_M5_WORLD
#include "constants/opponents.h"
#include "data.h"
#include "horizon_gba_rules.h"
#include "metatile_behavior.h"
#endif

#define MAP_VALUE(map) map,
static const u16 sChanged[] = { HORIZON_KANTO_CHANGED_MAPS(MAP_VALUE) };
#undef MAP_VALUE

static EWRAM_DATA struct RegionMap sKantoFly = {0};

#ifdef HORIZON_M5_WORLD
TEST("Horizon M5 Kanto: both Silver encounters scale and evolve each home counterstarter")
{
    u8 home;
    PARAMETRIZE_LABEL("%s", "Kanto start") { home = HORIZON_REGION_KANTO; }
    PARAMETRIZE_LABEL("%s", "Johto start") { home = HORIZON_REGION_JOHTO; }
    static const u16 base[][3] = {
        [HORIZON_REGION_JOHTO] = {SPECIES_CYNDAQUIL, SPECIES_TOTODILE, SPECIES_CHIKORITA},
        [HORIZON_REGION_KANTO] = {SPECIES_CHARMANDER, SPECIES_SQUIRTLE, SPECIES_BULBASAUR},
    };
    static const u16 evolved[][3] = {
        // Quilava's next evolution is conditional on the region.
        [HORIZON_REGION_JOHTO] = {SPECIES_QUILAVA, SPECIES_FERALIGATR, SPECIES_MEGANIUM},
        [HORIZON_REGION_KANTO] = {SPECIES_CHARIZARD, SPECIES_BLASTOISE, SPECIES_VENUSAUR},
    };
    static const u16 opponents[] = {TRAINER_HORIZON_KANTO_SILVER_CAPE, TRAINER_HORIZON_KANTO_SILVER_ROAD};

    for (u8 choice = 1; choice <= 3; choice++)
    {
        NewGameInitData();
        HorizonSave_InitNewGame(home);
        EXPECT(HorizonEntry_InitFresh());
        EXPECT(HorizonSave_SetFlag(home, HORIZON_ENTRY_ARRIVED, TRUE));
        EXPECT(HorizonEntry_Choose(home, choice));
        for (u8 i = 0; i < ARRAY_COUNT(opponents); i++)
        {
            u8 partySize = 5 + i;
            struct TrainerMon ace = { .species = SPECIES_CHARMANDER, .lvl = 5 };
            HorizonRules_PrepareTrainerMon(&ace, opponents[i], partySize - 1, partySize);
            EXPECT_EQ(ace.lvl, 7);
            EXPECT_EQ(ace.species, base[home][choice - 1]);
        }

        for (u8 i = 0; i < 8; i++)
            HorizonSave_GrantBadge(home, i);
        for (u8 i = 0; i < ARRAY_COUNT(opponents); i++)
        {
            u8 partySize = 5 + i;
            struct TrainerMon ace = { .species = SPECIES_CHARMANDER, .lvl = 5 };
            HorizonRules_PrepareTrainerMon(&ace, opponents[i], partySize - 1, partySize);
            EXPECT_EQ(ace.lvl, 39);
            EXPECT_EQ(ace.species, evolved[home][choice - 1]);
        }
    }
}
#endif

TEST("Horizon M4 Kanto: every Fly point requires visit authority and current region")
{
    u16 section, visited, map;
#define FLY_CASE(sec, flag, destination, heal) \
    PARAMETRIZE_LABEL("%s", #sec) { section = sec; visited = flag; map = destination; }
    HORIZON_KANTO_FLY_POINTS(FLY_CASE)
#undef FLY_CASE
    /* Native Fly UI uses separate Center markers on Routes 4 and 10. */
    if (section == MAPSEC_ROUTE_4) section = MAPSEC_ROUTE_4_POKECENTER;
    if (section == MAPSEC_ROUTE_10) section = MAPSEC_ROUTE_10_POKECENTER;
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_PALLET_TOWN);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_PALLET_TOWN);
    gMapHeader = *Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(MAP_PALLET_TOWN), MAP_NUM(MAP_PALLET_TOWN));
    sKantoFly.mapSecId = section;
    FlagClear(visited);
    EXPECT(!CanFlyToRegionMapDestination(&sKantoFly));
    FlagSet(visited);
    EXPECT(!CanFlyToRegionMapDestination(&sKantoFly));
    HorizonSave_GrantFieldAction(HORIZON_ACTION_FLY);
    EXPECT(!CanFlyToRegionMapDestination(&sKantoFly));
    HorizonSave_GrantBadge(HORIZON_REGION_KANTO, 2);
    EXPECT(CanFlyToRegionMapDestination(&sKantoFly));
    SetFlyDestination(&sKantoFly);
    EXPECT(GetDestinationWarpMapHeader() == Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(map), MAP_NUM(map)));
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_ROUTE104);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_ROUTE104);
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 5);
    EXPECT(!CanFlyToRegionMapDestination(&sKantoFly));
}

TEST("Horizon M4 Kanto: tagged encounters preserve native Hoenn and Johto predicates")
{
    const u16 terrain[] = {0x0800, 0x0900, 0x0A00};
    for (u32 i = 0; i < ARRAY_COUNT(sChanged); i++)
        for (u8 type = 1; type <= 2; type++)
            for (u8 encounter = 0; encounter <= 2; encounter++)
            {
                EXPECT_EQ(HorizonM4_EncounterEligible(sChanged[i], terrain[encounter], type, FALSE), type == encounter);
                EXPECT_EQ(HorizonM4_EncounterEligible(sChanged[i], terrain[encounter], type, TRUE), type == encounter);
            }
    for (u16 group = 0; group < 34; group++)
        for (u16 number = 0; number < 128; number++)
        {
            EXPECT(!HorizonM4_IsChangedKantoMap((group << 8) | number));
            EXPECT(HorizonM4_EncounterEligible((group << 8) | number, 0x800, 1, TRUE));
            EXPECT(!HorizonM4_EncounterEligible((group << 8) | number, 0x900, 1, FALSE));
        }
    EXPECT(HorizonM4_EncounterEligible(MAP_JOHTO_ROUTE29, 0x800, 1, TRUE));
    EXPECT(!HorizonM4_EncounterEligible(MAP_JOHTO_ROUTE29, 0x900, 1, FALSE));
}

TEST("Horizon M4 Kanto: filtered wild tables survive Emerald version guards")
{
    NewGameInitData();
    const u16 maps[] = {MAP_ROUTE1, MAP_ROUTE21_NORTH, MAP_ROCK_TUNNEL_1F, MAP_SEAFOAM_ISLANDS_B3F};
    for (u32 i = 0; i < ARRAY_COUNT(maps); i++)
    {
        gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(maps[i]);
        gSaveBlock1Ptr->location.mapNum = MAP_NUM(maps[i]);
        u16 index = GetCurrentMapWildMonHeaderId();
        EXPECT(index != 0xFFFF);
        if (index != 0xFFFF)
        {
            const struct WildPokemonHeader *header = &gWildMonHeaders[index];
            EXPECT(header->encounterTypes[0].landMonsInfo != NULL || header->encounterTypes[0].waterMonsInfo != NULL);
        }
    }
}

TEST("Horizon M4 Kanto: compiled mainland maps have real layouts and contained warps")
{
    for (u32 i = 0; i < ARRAY_COUNT(sChanged); i++)
    {
        u16 map = sChanged[i];
        EXPECT(HorizonWorld_GetStableIdForMap(MAP_GROUP(map), MAP_NUM(map)) != HORIZON_STABLE_ID_INVALID);
        EXPECT_EQ(HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)), HORIZON_REGION_KANTO);
        const struct MapHeader *h = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(map), MAP_NUM(map));
        EXPECT(h->mapLayout != NULL);
        EXPECT(h->mapLayout->width > 0);
        EXPECT(h->mapLayout->height > 0);
#ifdef HORIZON_M5_WORLD
        if (map == MAP_KANTO_ROUTE28_LINK)
            EXPECT(h->mapLayout->isFrlg);
        else
            EXPECT(!h->mapLayout->isFrlg);
        EXPECT(h->cave == (map == MAP_ROCK_TUNNEL_1F || map == MAP_ROCK_TUNNEL_B1F));
#else
        EXPECT(!h->mapLayout->isFrlg);
        EXPECT(!h->cave);
#endif
        for (u32 w = 0; w < h->events->warpCount; w++)
        {
            const struct WarpEvent *warp = &h->events->warps[w];
            if (warp->mapGroup == MAP_GROUP(MAP_DYNAMIC) && warp->mapNum == MAP_NUM(MAP_DYNAMIC))
                continue;
            const struct MapHeader *dest = Overworld_GetMapHeaderByGroupAndId(warp->mapGroup, warp->mapNum);
            EXPECT(dest->mapLayout != NULL);
            EXPECT(warp->warpId >= 0 && warp->warpId < dest->events->warpCount);
            u16 target = (warp->mapGroup << 8) | warp->mapNum;
            EXPECT(HorizonM4_IsChangedKantoMap(target) || MAP_GROUP(target) == 0x4B || MAP_GROUP(target) == 0x4E);
            u16 block = h->mapLayout->map[warp->y * h->mapLayout->width + warp->x];
#ifdef HORIZON_M5_WORLD
            if (map == MAP_SSANNE_2F_CORRIDOR && target >= MAP_JOHTO_SSAQUA_PLAYERS_ROOM
                && target <= MAP_JOHTO_SSAQUA_ROOM_SE)
            {
                EXPECT_EQ(warp->x, 6 + 4 * (target - MAP_JOHTO_SSAQUA_PLAYERS_ROOM));
                EXPECT_EQ(warp->y, 10);
                EXPECT_EQ(block, 0x0627);
                u16 metatile = (block & 0x3FF) - NUM_METATILES_IN_PRIMARY;
                u16 attrs = ((const u16 *)h->mapLayout->secondaryTileset->metatileAttributes)[metatile];
                EXPECT(MetatileBehavior_IsWarpDoor(attrs & 0xFF));
            }
            else if (map == MAP_KANTO_ROUTE28_LINK && warp->x == 53 && warp->y == 12)
            {
                EXPECT_EQ(block & 0xC00, 0x400);
                u16 metatile = block & 0x3FF;
                EXPECT_LT(metatile, 640);
                u32 attrs = ((const u32 *)h->mapLayout->primaryTileset->metatileAttributes)[metatile];
                EXPECT(MetatileBehavior_IsWarpDoor(attrs & 0x1FF));
            }
            else
            {
                EXPECT_EQ(block & 0xC00, 0);
                if (map == MAP_KANTO_ROUTE28_LINK && warp->x == 0 && warp->y >= 21 && warp->y <= 23)
                {
                    u16 metatile = block & 0x3FF;
                    EXPECT_GE(metatile, 640);
                    u32 attrs = ((const u32 *)h->mapLayout->secondaryTileset->metatileAttributes)[metatile - 640];
                    EXPECT(MetatileBehavior_IsWestArrowWarp(attrs & 0x1FF));
                }
            }
#else
            EXPECT_EQ(block & 0xC00, 0);
#endif
        }
    }
}

TEST("Horizon M4 Kanto: viewport allowlist is exact and preserves other regions")
{
    NewGameInitData();
    for (u32 i = 0; i < ARRAY_COUNT(sChanged); i++)
    {
        gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(sChanged[i]);
        gSaveBlock1Ptr->location.mapNum = MAP_NUM(sChanged[i]);
        EXPECT(HorizonM4_ShouldSkipSavedMapView());
    }
    for (u16 group = 0; group < 34; group++)
        for (u16 number = 0; number < 128; number++)
        {
            gSaveBlock1Ptr->location.mapGroup = group;
            gSaveBlock1Ptr->location.mapNum = number;
            EXPECT(!HorizonM4_ShouldSkipSavedMapView());
        }
    gSaveBlock1Ptr->location.mapGroup = 0x4D;
    gSaveBlock1Ptr->location.mapNum = 0x0B;
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    EXPECT(HorizonM4_ShouldSkipSavedMapView());
#else
    EXPECT(!HorizonM4_ShouldSkipSavedMapView());
#endif
    EXPECT(!HorizonM4_IsChangedKantoMap(0x233B)); /* archived Mansion */
    EXPECT(!HorizonM4_IsChangedKantoMap(0x250C)); /* excluded Sevii */
    EXPECT(!HorizonM4_IsChangedKantoMap(0x4F01)); /* reserved platform */
}

TEST("Horizon M4 Kanto: legacy Pallet migration is idempotent and never discovers Harbor")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonEntry_InitFresh();
    HorizonSave_GrantBadge(HORIZON_REGION_KANTO, 3);
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_STARTER, TRUE);
    HorizonSave_AddReachedTransfer(HORIZON_REGION_KANTO, 0x02000002u);
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SHORE_MIGRATED, FALSE);
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_PALLET_TOWN);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_PALLET_TOWN);
    gSaveBlock1Ptr->pos.x = 10;
    gSaveBlock1Ptr->pos.y = 20;
    HorizonM4_MigratePalletSave();
    EXPECT_EQ(gSaveBlock1Ptr->pos.x, 6);
    EXPECT_EQ(gSaveBlock1Ptr->pos.y, 15);
    EXPECT(FlagGet(FLAG_VISITED_KANTO_PALLET_TOWN));
    EXPECT(HorizonSave_HasReachedTransfer(HORIZON_REGION_KANTO, 0x02000002u));
    EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_KANTO));
    EXPECT_EQ(HorizonSave_GetBadges(HORIZON_REGION_KANTO), 8);
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_STARTER));
    HorizonM4_MigratePalletSave();
    EXPECT_EQ(gSaveBlock1Ptr->pos.x, 6);
    EXPECT_EQ(gSaveBlock1Ptr->pos.y, 15);
    EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_KANTO));
}
#endif

#ifdef HORIZON_M4_KANTO_MAPS
#include "constants/metatile_behaviors.h"
#include "constants/layouts.h"
#include "constants/event_objects.h"
#include "constants/map_scripts.h"
#include "metatile_behavior.h"
extern const u8 CableClub_OnResume[];
TEST("Horizon M4 Kanto: linked Centers use each floor layout, reciprocal stairs, and Cable Club resume")
{
    const u16 groups[] = {0x27, 0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x30, 0x32, 0x37};
    const u16 centers[] = {4, 5, 3, 0, 1, 12, 5, 5, 6, 0, 0};
    for (u32 i = 0; i < ARRAY_COUNT(groups); i++)
        for (u32 floor = 0; floor < 2; floor++)
        {
            const struct MapHeader *h = Overworld_GetMapHeaderByGroupAndId(groups[i], centers[i] + floor);
            EXPECT(h->mapLayout == GetMapLayout(floor ? LAYOUT_POKEMON_CENTER_2F_FRLG : LAYOUT_POKEMON_CENTER_1F_FRLG));
            const struct MapLayout *layout = h->mapLayout;
            const struct WarpEvent *stairs = &h->events->warps[floor ? 0 : 3];
            EXPECT_EQ(stairs->x, 1);
            EXPECT_EQ(stairs->y, 6);
            EXPECT_EQ(stairs->elevation, 4);
            EXPECT_EQ(stairs->mapGroup, groups[i]);
            EXPECT_EQ(stairs->mapNum, centers[i] + (1 - floor));
            EXPECT_EQ(stairs->warpId, floor ? 3 : 0);
            u16 stairBlock = layout->map[6 * layout->width + 1];
            EXPECT_EQ(UNPACK_COLLISION(stairBlock), 0);
            EXPECT_EQ(UNPACK_ELEVATION(stairBlock), 4);
            u16 tile = UNPACK_METATILE(stairBlock);
            EXPECT(tile >= 512);
            EXPECT_EQ(UNPACK_BEHAVIOR(layout->secondaryTileset->metatileAttributes[tile - 512]),
                      floor ? MB_DOWN_ESCALATOR : MB_UP_ESCALATOR);

            if (floor)
            {
                u32 attendants = 0;
                for (u32 j = 0; j < h->events->objectEventCount; j++)
                {
                    const struct ObjectEventTemplate *object = &h->events->objectEvents[j];
                    if (object->graphicsId != OBJ_EVENT_GFX_LINK_RECEPTIONIST)
                        continue;
                    EXPECT(object->x == 2 || object->x == 6 || object->x == 10);
                    EXPECT_EQ(object->y, 2);
                    EXPECT_EQ(object->elevation, 3);
                    u32 at = 2 * layout->width + object->x;
                    EXPECT_EQ(UNPACK_COLLISION(layout->map[at]), 0);
                    EXPECT(UNPACK_COLLISION(layout->map[at + layout->width]));
                    u16 counter = UNPACK_METATILE(layout->map[at + layout->width]);
                    EXPECT(counter >= 512);
                    EXPECT_EQ(UNPACK_BEHAVIOR(layout->secondaryTileset->metatileAttributes[counter - 512]), MB_COUNTER);
                    attendants++;
                }
                EXPECT_EQ(attendants, 3);
            }

            const u8 *script = h->mapScripts;
            bool8 found = FALSE;
            while (*script)
            {
                u32 address = script[1] | (script[2] << 8) | (script[3] << 16) | (script[4] << 24);
                if (*script == MAP_SCRIPT_ON_RESUME)
                {
                    EXPECT_EQ(address, (u32)CableClub_OnResume);
                    found = TRUE;
                }
                script += 5;
            }
            EXPECT(found);
        }
}

TEST("Horizon M4 Kanto: cycling reflection adapter preserves Hoenn")
{
    NewGameInitData();
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_ROUTE17);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_ROUTE17);
    EXPECT(MetatileBehavior_IsReflective(MB_CYCLING_ROAD_WATER));
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(MAP_ROUTE104);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(MAP_ROUTE104);
    EXPECT(!MetatileBehavior_IsReflective(MB_CYCLING_ROAD_WATER));
    EXPECT(MetatileBehavior_IsReflective(MB_POND_WATER));
}
#endif

#ifdef HORIZON_M4_KANTO_MAPS
TEST("Horizon M4 Kanto: old Pallet discovery retains emergency guest return until Harbor")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonEntry_InitFresh();
    HorizonEntry_Arrive(HORIZON_MAP_JOHTO_NEW_BARK_ROOM);
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_PROLOGUE, TRUE);
    EXPECT(HorizonEntry_DiscoverPier(HORIZON_MAP_JOHTO_OLIVINE_HARBOR));
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_AUTHORIZED, TRUE);
    EXPECT(HorizonEntry_Arrive(HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE));
    HorizonSave_AddReachedTransfer(HORIZON_REGION_KANTO, 0x02000002u);
    EXPECT_EQ(HorizonEntry_CheckReturn(HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE, HORIZON_MAP_JOHTO_OLIVINE_HARBOR), HORIZON_ENTRY_OK);
    EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_KANTO));
    EXPECT(HorizonEntry_DiscoverPier(HORIZON_KANTO_HARBOR));
    EXPECT_EQ(HorizonEntry_CheckReturn(HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE, HORIZON_MAP_JOHTO_OLIVINE_HARBOR), HORIZON_ENTRY_INVALID);
}
#endif

#ifdef HORIZON_M4_KANTO_MAPS
#include "constants/opponents.h"
#include "horizon_gba_rules.h"

u16 HorizonKanto_GrantBadge(void);
u16 HorizonKanto_RecordSilph(void);
u16 HorizonKanto_RecordRed(void);
u16 HorizonKanto_Gift(void);

static void GrantBadgeCount(u8 region, u8 count)
{
    for (u8 i = 0; i < count; i++)
        HorizonSave_GrantBadge(region, i);
}

TEST("Horizon M4 Kanto: local gym slots, roster tiers and badge award")
{
    u8 badges;
    PARAMETRIZE { badges = 0; }
    PARAMETRIZE { badges = 4; }
    PARAMETRIZE { badges = 8; }
    PARAMETRIZE { badges = 16; }
    PARAMETRIZE { badges = 24; }

    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    GrantBadgeCount(HORIZON_REGION_HOENN, min(badges, 8));
    GrantBadgeCount(HORIZON_REGION_JOHTO, badges > 8 ? min(badges - 8, 8) : 0);
    GrantBadgeCount(HORIZON_REGION_SINNOH, badges > 16 ? badges - 16 : 0);
    const u8 archetypes[] = {98, 103, 104, 105, 106, 107, 108, 110};
    EXPECT_EQ(HorizonSave_GetTotalBadges(), badges);
    for (u8 i = 0; i < ARRAY_COUNT(archetypes); i++)
    {
        u16 gym = TRAINER_HORIZON_KANTO_BROCK + i;
        u16 rematch = TRAINER_HORIZON_KANTO_BROCK_REMATCH + i;
        const struct HorizonTrainerRoster *roster = HorizonRules_GetTrainerRoster(archetypes[i]);
        EXPECT(HorizonRules_GetTrainerTeam(gym) == &roster->teams[HorizonRules_TrainerTier(badges)]);
        EXPECT(HorizonRules_GetTrainerTeam(rematch) == HorizonRules_GetTrainerTeam(gym));
    }
    for (u8 i = 0; i < ARRAY_COUNT(archetypes); i++)
    {
        u16 gym = TRAINER_HORIZON_KANTO_BROCK + i;
        u16 rematch = TRAINER_HORIZON_KANTO_BROCK_REMATCH + i;
        EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_HOENN, gym, TRUE));
        EXPECT(!HorizonM4_SetOpponentDefeated(HORIZON_REGION_JOHTO, gym, TRUE));
        gSpecialVar_0x8004 = i;
        EXPECT(!HorizonKanto_GrantBadge());
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, gym, TRUE));
        EXPECT(HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, gym - 880));
        EXPECT(HorizonKanto_GrantBadge());
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, rematch, TRUE));
        EXPECT(HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, rematch, FALSE));
        EXPECT(HorizonM4_GetOpponentDefeated(HORIZON_REGION_KANTO, gym));
        EXPECT_EQ(HorizonKanto_CountBadges(), i + 1);
    }
}

TEST("Horizon M4 Kanto: mixed badges fail local Blue and shared Indigo gates")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    GrantBadgeCount(HORIZON_REGION_JOHTO, 4);
    GrantBadgeCount(HORIZON_REGION_KANTO, 4);
    EXPECT(HorizonKanto_BlocksTransition(MAP_VIRIDIAN_CITY, MAP_VIRIDIAN_CITY_GYM));
    EXPECT(HorizonKanto_BlocksTransition(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, MAP_ROUTE23));
    GrantBadgeCount(HORIZON_REGION_KANTO, 6);
    EXPECT(HorizonKanto_BlocksTransition(MAP_VIRIDIAN_CITY, MAP_VIRIDIAN_CITY_GYM));
    GrantBadgeCount(HORIZON_REGION_KANTO, 7);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_VIRIDIAN_CITY, MAP_VIRIDIAN_CITY_GYM));
    EXPECT(HorizonKanto_BlocksTransition(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, MAP_ROUTE23));
    GrantBadgeCount(HORIZON_REGION_KANTO, 8);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_JOHTO_VICTORY_ROAD_GATEHOUSE, MAP_ROUTE23));
}

TEST("Horizon M4 Kanto: Rocket first climax survives the other victory")
{
    bool8 johtoFirst;
    PARAMETRIZE { johtoFirst = FALSE; }
    PARAMETRIZE { johtoFirst = TRUE; }
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    EXPECT_EQ(HorizonKanto_FirstClimax(), HORIZON_KANTO_CLIMAX_NONE);
    EXPECT(HorizonKanto_BlocksTransition(MAP_CELADON_CITY_GAME_CORNER, MAP_ROCKET_HIDEOUT_B1F));
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_POSTER, TRUE);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_CELADON_CITY_GAME_CORNER, MAP_ROCKET_HIDEOUT_B1F));
    EXPECT(HorizonKanto_BlocksTransition(MAP_SAFFRON_CITY, MAP_SILPH_CO_1F));
    HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_HIDEOUT, TRUE);
    EXPECT_EQ(HorizonKanto_RecordSilph(), HORIZON_KANTO_CLIMAX_NONE);
    if (johtoFirst)
    {
        HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_ROCKET_CLIMAX, TRUE);
        HorizonKanto_RecordRadioClimax();
    }
    HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, TRAINER_HORIZON_KANTO_SILPH, TRUE);
    enum HorizonKantoClimax first = johtoFirst ? HORIZON_KANTO_CLIMAX_RADIO : HORIZON_KANTO_CLIMAX_SILPH;
    EXPECT_EQ(HorizonKanto_RecordSilph(), first);
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_ROCKET_CLIMAX, TRUE);
    HorizonKanto_RecordRadioClimax();
    EXPECT_EQ(HorizonKanto_FirstClimax(), first);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_SAFFRON_CITY, MAP_SAFFRON_CITY_GYM));
    EXPECT(HorizonSave_GetFlag(HORIZON_REGION_KANTO,
                               johtoFirst ? HORIZON_KANTO_RADIO_FIRST : HORIZON_KANTO_SILPH_FIRST));
}

TEST("Horizon M4 Kanto: train requires all four independent prerequisites")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonEntry_InitFresh();
    for (u8 mask = 0; mask < 16; mask++)
    {
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_POWER, !!(mask & 1));
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_TRAIN_PASS, !!(mask & 2));
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_ARRIVED, !!(mask & 4));
        HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_ARRIVED, !!(mask & 8));
        EXPECT_EQ(HorizonKanto_CanRideTrain(), mask == 15);
        EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_JOHTO));
        EXPECT(!HorizonEntry_HasDiscoveredPier(HORIZON_REGION_KANTO));
    }
}

TEST("Horizon M4 Kanto: Cerulean Cave total and Mt Silver Indigo badges remain separate")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    GrantBadgeCount(HORIZON_REGION_KANTO, 8);
    GrantBadgeCount(HORIZON_REGION_JOHTO, 7);
    EXPECT(HorizonKanto_BlocksTransition(MAP_CERULEAN_CITY, MAP_CERULEAN_CAVE_1F));
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
    EXPECT(!HorizonKanto_CanEnterMtSilver());
    HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0);
    EXPECT(!HorizonKanto_BlocksTransition(MAP_CERULEAN_CITY, MAP_CERULEAN_CAVE_1F));
    EXPECT(!HorizonKanto_CanEnterMtSilver());
    GrantBadgeCount(HORIZON_REGION_JOHTO, 8);
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, FALSE);
    EXPECT(!HorizonKanto_CanEnterMtSilver());
    HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_INDIGO_WIN, TRUE);
    EXPECT(HorizonKanto_CanEnterMtSilver());
    EXPECT(!HorizonKanto_RecordRed());
    HorizonM4_SetOpponentDefeated(HORIZON_REGION_KANTO, TRAINER_HORIZON_KANTO_RED, TRUE);
    EXPECT(HorizonKanto_RecordRed());
    EXPECT_EQ(HorizonSave_GetQualificationMask(), 1 << HORIZON_QUALIFICATION_RED);
}

TEST("Horizon M4 Kanto: Cape uses local field authority and border accepts either bank")
{
    NewGameInitData();
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    HorizonSave_GrantFieldAction(HORIZON_ACTION_CUT);
    HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 1);
    u16 maps[] = {MAP_ROUTE22, MAP_ROUTE23, MAP_JOHTO_ROUTE26, MAP_JOHTO_ROUTE27,
                  HORIZON_MAP_KANTO_ROUTE28, HORIZON_MAP_JOHTO_MT_SILVER};
    for (u8 i = 0; i < ARRAY_COUNT(maps); i++)
        EXPECT(HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, MAP_GROUP(maps[i]), MAP_NUM(maps[i])));
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, MAP_GROUP(MAP_ROUTE24), MAP_NUM(MAP_ROUTE24)));
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, MAP_GROUP(MAP_ROUTE25), MAP_NUM(MAP_ROUTE25)));
    HorizonSave_GrantBadge(HORIZON_REGION_KANTO, 1);
    EXPECT(HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, MAP_GROUP(MAP_ROUTE25), MAP_NUM(MAP_ROUTE25)));
    gSpecialVar_0x8004 = HORIZON_ACTION_CUT;
    EXPECT_EQ(HorizonKanto_Gift(), ITEM_RARE_CANDY);
    gSpecialVar_0x8004 = HORIZON_ACTION_ROCK_CLIMB;
    EXPECT_EQ(HorizonKanto_Gift(), ITEM_HORIZON_ROCK_CLIMB);
}

TEST("Horizon M4 Kanto: Mt Silver Rock Climb requires acquisition and either border badge")
{
    u8 region;
    PARAMETRIZE { region = HORIZON_REGION_JOHTO; }
    PARAMETRIZE { region = HORIZON_REGION_KANTO; }
    NewGameInitData();
    HorizonSave_InitNewGame(region);
    u16 map = HORIZON_MAP_JOHTO_MT_SILVER;
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_ROCK_CLIMB, MAP_GROUP(map), MAP_NUM(map)));
    HorizonSave_GrantBadge(region, 7);
    EXPECT(!HorizonField_CanUseActionInMap(HORIZON_ACTION_ROCK_CLIMB, MAP_GROUP(map), MAP_NUM(map)));
    HorizonSave_GrantFieldAction(HORIZON_ACTION_ROCK_CLIMB);
    EXPECT(HorizonField_CanUseActionInMap(HORIZON_ACTION_ROCK_CLIMB, MAP_GROUP(map), MAP_NUM(map)));
}
#endif
