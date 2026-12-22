#include <stddef.h>
#include "horizon_gba_entry.h"

#ifdef HORIZON_GBA_NATIVE
#include "agb_flash.h"
#include "battle_setup.h"
#include "event_data.h"
#include "gba/flash_internal.h"
#include "gym_leader_rematch.h"
#ifdef HORIZON_M4_JOHTO_MAPS
#include "horizon_gba_trainer_ids.h"
#endif
#include "item.h"
#include "load_save.h"
#include "new_game.h"
#include "pokemon_storage_system.h"
#include "random.h"
#include "save.h"
#include "test/test.h"
#include "util.h"
#define CHECK(condition) EXPECT(condition)
#else
#include <assert.h>
#define CHECK(condition) assert(condition)
#endif

static u32 StableId(u16 map)
{
    return HorizonWorld_GetStableIdForMap(map >> 8, (u8)map);
}

static void CheckWorld(void)
{
    u8 group, number, region;
    u32 id;

    CHECK(HorizonWorld_PackMapId(0x19, 0x28) == HORIZON_MAP_HOENN_TRUCK);
    CHECK(HorizonWorld_GetRegionForMap(0, 0) == HORIZON_REGION_HOENN);
    CHECK(HorizonWorld_GetRegionForMap(0x7F, 0x7F) == HORIZON_REGION_INVALID);
    CHECK(HorizonWorld_GetRegionForMap(0xFF, 0) == HORIZON_REGION_INVALID);
    CHECK(HorizonWorld_GetRegionForMap(0, 0xFF) == HORIZON_REGION_INVALID);
    CHECK(HorizonWorld_GetRegionForMap(0, 57) == HORIZON_REGION_INVALID);

    id = StableId(HORIZON_MAP_KANTO_ROUTE27);
    CHECK(HorizonWorld_ResolveStableId(id, &group, &number, &region));
    CHECK(HorizonWorld_PackMapId(group, number) == HORIZON_MAP_KANTO_ROUTE27);
    CHECK(region == HORIZON_REGION_KANTO);
    CHECK(HorizonWorld_IsJohtoKantoBorder(group, number));
    CHECK(HorizonWorld_IsJohtoKantoBorder(HORIZON_MAP_JOHTO_MT_SILVER >> 8, (u8)HORIZON_MAP_JOHTO_MT_SILVER));
    CHECK(!HorizonWorld_IsJohtoKantoBorder(0, 19));
    CHECK(!HorizonWorld_ResolveStableId(HORIZON_STABLE_ID_INVALID, NULL, NULL, &region));
    CHECK(region == HORIZON_REGION_KANTO);
    CHECK(HorizonWorld_ResolveStableId(StableId(0), &group, &number, &region));
    CHECK(group == 0 && number == 0 && region == HORIZON_REGION_HOENN);
}

#ifdef HORIZON_M5_WORLD
#include "horizon_gba_rules.h"
#include <string.h>
#ifndef HORIZON_GBA_NATIVE
// The host bridge exposes the same serialized bytes as SaveBlock1.horizonSave.
u8 *TestSaveBytes(void);
#else
#include "overworld.h"
#include "string_util.h"

// Synthetic FLASH fixtures bypass player naming and the normal map load.
static void SetFixtureMap(u16 map)
{
    StringCopy(gSaveBlock2Ptr->playerName, COMPOUND_STRING("A"));
    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(map);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(map);
    gSaveBlock1Ptr->mapLayoutId = Overworld_GetMapHeaderByGroupAndId(MAP_GROUP(map), MAP_NUM(map))->mapLayoutId;
}
#endif

static void CheckM5Safety(void)
{
#ifdef HORIZON_GBA_NATIVE
    u8 *record = gSaveBlock1Ptr->horizonSave;
    static EWRAM_DATA u8 image[HORIZON_SAVE_BYTES] = {0};
#else
    u8 *record = TestSaveBytes();
    static u8 image[HORIZON_SAVE_BYTES];
#endif
    const u8 counts[] = {0, 6, 7, 255};
    struct HorizonPickupKey party[6] = {{0}};
    for (unsigned i = 0; i < sizeof(counts); i++)
    {
        u8 count = counts[i];
        CHECK(HorizonRules_ValidPickupSlot(0, count) == (count == 6));
        CHECK(HorizonRules_ValidPickupSlot(5, count) == (count == 6));
        CHECK(!HorizonRules_ValidPickupSlot(6, count));
        CHECK(!HorizonRules_ValidPickupSlot(255, count));
        CHECK(HorizonRules_PickupMask(party, 1, party, count) == (count == 6));
    }
    CHECK(!HorizonRules_ValidPickupSlot(4, 4));
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
    CHECK(HorizonSave_GetDifficulty() == HORIZON_DIFFICULTY_NORMAL);
    CHECK(!HorizonSave_GetFollowerHidden());
    for (u8 bit = 0; bit < 32; bit++)
        CHECK(!HorizonSave_GetMythicalFlag(bit));
    for (u8 i = 0; i < 32; i++)
    {
        CHECK(HorizonSave_SetDifficulty(i & 3));
        HorizonSave_SetFollowerHidden((i >> 2) & 1);
        CHECK(HorizonSave_SetMythicalFlag(i, 1));
        CHECK(!HorizonSave_SetDifficulty(4));
        CHECK(!HorizonSave_SetMythicalFlag(32, 1));
        CHECK(!HorizonSave_GetMythicalFlag(255));
        HorizonSave_PrepareForCommit();
        memcpy(image, record, sizeof(image));
        CHECK(image[406] == (i & 7));
        CHECK(image[479 + i / 8] == (1u << (i % 8)));
        HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
        memcpy(record, image, sizeof(image));
        CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
        CHECK(HorizonSave_GetDifficulty() == (i & 3));
        CHECK(HorizonSave_GetFollowerHidden() == ((i >> 2) & 1));
        for (u8 bit = 0; bit < 32; bit++)
            CHECK(HorizonSave_GetMythicalFlag(bit) == (bit == i));
        CHECK(HorizonSave_SetMythicalFlag(i, 0));
    }
    for (u8 bit = 3; bit < 8; bit++)
    {
        record[406] = 1u << bit;
        HorizonSave_UpdateCrc(record);
        CHECK(HorizonSave_ValidateBuffer(record) == HORIZON_SAVE_BAD_FIELDS);
    }
    record[406] = 0;
    u8 reserved = 0;
    for (u16 i = 0; i < 512; i++)
    {
        if ((i >= 277 && i < 304) || i == 407 || i >= 483
         || (i >= 17 && i < 400 && (i - 17) % 96 == 0))
        {
            reserved++;
            record[i] = 1;
            HorizonSave_UpdateCrc(record);
            CHECK(HorizonSave_ValidateBuffer(record) == HORIZON_SAVE_BAD_FIELDS);
            record[i] = 0;
        }
    }
    CHECK(reserved == 61);
    HorizonSave_UpdateCrc(record);
    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
}
#endif

static void CheckLiveSave(void)
{
    u8 region;
    u16 slot;

    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
    CHECK(HorizonSave_GetStartRegion() == HORIZON_REGION_JOHTO);

    for (region = 0; region < HORIZON_REGION_COUNT; region++)
    {
        CHECK(HorizonSave_GrantBadge(region, region));
        CHECK(HorizonSave_HasBadge(region, region));
        CHECK(HorizonSave_GetBadges(region) == 1u << region);
        CHECK(HorizonSave_SetStoryStage(region, 0xFEDCu + region));
        CHECK(HorizonSave_GetStoryStage(region) == 0xFEDCu + region);
        CHECK(HorizonSave_SetFlag(region, 255, 1));
        CHECK(HorizonSave_GetFlag(region, 255));

        for (slot = 0; slot < HORIZON_SAVE_TRAINER_SLOTS_PER_REGION; slot++)
        {
            CHECK(!HorizonSave_GetTrainerDefeated(region, slot));
            CHECK(HorizonSave_SetTrainerDefeated(region, slot, 1));
            CHECK(HorizonSave_GetTrainerDefeated(region, slot));
        }
        CHECK(!HorizonSave_SetTrainerDefeated(region, HORIZON_SAVE_TRAINER_SLOTS_PER_REGION, 1));
    }
    CHECK(HorizonSave_SetTrainerDefeated(HORIZON_REGION_SINNOH, 1023, 0));
    CHECK(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_SINNOH, 1023));
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, 1023));
    CHECK(!HorizonSave_SetTrainerDefeated(HORIZON_REGION_INVALID, 0, 1));
    CHECK(!HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 8));
    CHECK(HorizonSave_GetTotalBadges() == 4);

    CHECK(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_RED));
    CHECK(HorizonSave_GrantQualification(HORIZON_QUALIFICATION_SINNOH));
    CHECK(!HorizonSave_GrantQualification(HORIZON_QUALIFICATION_COUNT));
    CHECK(HorizonSave_GetQualificationCount() == 2);
    CHECK(HorizonSave_GetQualificationMask() == 5);

    CHECK(!HorizonSave_GetExpShareEnabled());
    HorizonSave_SetExpShareEnabled(2);
    HorizonSave_SetDaycareCredit(0, 255);
    HorizonSave_SetDaycareCredit(1, 187);
    HorizonSave_SetDaycareCredit(2, 17);
    HorizonSave_SetBreedingPhase(247);
    HorizonSave_GrantFieldAction(0);
    HorizonSave_GrantFieldAction(10);
    HorizonSave_GrantFieldAction(11);
    CHECK(HorizonSave_GetExpShareEnabled());
    CHECK(HorizonSave_GetDaycareCredit(0) == 255);
    CHECK(HorizonSave_GetDaycareCredit(1) == 187);
    CHECK(HorizonSave_GetDaycareCredit(2) == 0);
    CHECK(HorizonSave_GetBreedingPhase() == 247);
    CHECK(HorizonSave_GetFieldActionMask() == 0x401);
    CHECK(HorizonSave_HasFieldAction(10));
    CHECK(!HorizonSave_HasFieldAction(11));

    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_BAD_CRC);
    HorizonSave_PrepareForCommit();
    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
    CHECK(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 0)); /* No actual change. */
    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
}

struct StarterStorage
{
    bool8 full;
    unsigned int attempts;
};

static bool8 DeliverStarter(u16 species, void *context)
{
    struct StarterStorage *storage = context;
    CHECK(species == 255);
    CHECK(!HorizonEntry_ReceiveStarter(HORIZON_REGION_HOENN, DeliverStarter, context));
    CHECK(!HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_STARTER));
    storage->attempts++;
    return !storage->full;
}

static void CheckEntry(void)
{
    const u16 home = HORIZON_MAP_JOHTO_NEW_BARK_ROOM;
#ifdef HORIZON_M4_HOENN
    const u16 homePier = HORIZON_MAP_JOHTO_OLIVINE_HARBOR;
    const u16 departure = homePier;
    const u16 pier = HORIZON_MAP_HOENN_SLATEPORT_HARBOR;
#else
    const u16 homePier = HORIZON_MAP_JOHTO_NEW_BARK;
    const u16 departure = home;
    const u16 pier = HORIZON_MAP_HOENN_ROUTE104;
#endif
    const u16 guest = HORIZON_MAP_HOENN_TRUCK;
    const u16 otherGuest = HORIZON_MAP_KANTO_PALLET_GUEST_HOUSE;
    struct StarterStorage storage = {1, 0};
    u8 i;

    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    CHECK(HorizonEntry_InitFresh());
    CHECK(!HorizonEntry_InitFresh());
    CHECK(HorizonEntry_Arrive(home));
#ifdef HORIZON_M4_HOENN
    CHECK(HorizonEntry_Check(home, guest) == HORIZON_ENTRY_INVALID);
    CHECK(HorizonEntry_DiscoverPier(homePier));
#endif
    CHECK(!HorizonEntry_Arrive(guest));
    CHECK(!HorizonEntry_DiscoverPier(pier));
    CHECK(HorizonEntry_Check(departure, guest) == HORIZON_ENTRY_LOCKED);
    for (i = 0; i < 3; i++)
        CHECK(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i));
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_PASS, 1));
    CHECK(HorizonEntry_Check(departure, guest) == HORIZON_ENTRY_LOCKED);
    CHECK(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 3));
    CHECK(HorizonEntry_Check(departure, guest) == HORIZON_ENTRY_LOCKED);
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_AUTHORIZED, 1));
    CHECK(HorizonEntry_Check(departure, pier) == HORIZON_ENTRY_UNREACHED);
    CHECK(HorizonEntry_Check(departure, guest) == HORIZON_ENTRY_OK);
    CHECK(!HorizonSave_HasReachedTransfer(HORIZON_REGION_HOENN, StableId(guest)));
    CHECK(HorizonEntry_Arrive(guest));
    CHECK(HorizonSave_HasReachedTransfer(HORIZON_REGION_HOENN, StableId(guest)));
    CHECK(!HorizonSave_HasReachedTransfer(HORIZON_REGION_HOENN, StableId(pier)));
    CHECK(!HorizonEntry_DiscoverPier(pier));

    CHECK(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_PASS, 0));
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_AUTHORIZED, 0));
    CHECK(HorizonSave_ClearBadge(HORIZON_REGION_JOHTO, 3));
    CHECK(HorizonEntry_CheckReturn(guest, departure) == HORIZON_ENTRY_OK);
    CHECK(HorizonEntry_CheckReturn(pier, departure) == HORIZON_ENTRY_UNREACHED);
#ifdef HORIZON_M4_HOENN
    CHECK(HorizonEntry_CheckReturn(guest, HORIZON_MAP_KANTO_PALLET) == HORIZON_ENTRY_INVALID);
#else
    CHECK(HorizonEntry_CheckReturn(guest, HORIZON_MAP_KANTO_PALLET) == HORIZON_ENTRY_UNREACHED);
#endif
    CHECK(HorizonEntry_Check(departure, guest) == HORIZON_ENTRY_LOCKED);
    CHECK(HorizonEntry_Arrive(guest)); /* Revisit with authorization revoked. */

    CHECK(HorizonEntry_FinishTruck());
    CHECK(!HorizonEntry_Choose(HORIZON_REGION_HOENN, 2));
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_INTRO, 1));
    CHECK(HorizonEntry_Choose(HORIZON_REGION_HOENN, 2));
    CHECK(!HorizonEntry_Choose(HORIZON_REGION_HOENN, 1));
    CHECK(!HorizonEntry_ReceiveStarter(HORIZON_REGION_HOENN, DeliverStarter, &storage));
    CHECK(storage.attempts == 1 && HorizonEntry_GetChoice(HORIZON_REGION_HOENN) == 2);
    HorizonSave_PrepareForCommit();
    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
    CHECK(!HorizonEntry_CompletePrologue(HORIZON_REGION_HOENN));
    storage.full = 0;
    CHECK(HorizonEntry_ReceiveStarter(HORIZON_REGION_HOENN, DeliverStarter, &storage));
    CHECK(!HorizonEntry_ReceiveStarter(HORIZON_REGION_HOENN, DeliverStarter, &storage));
    CHECK(storage.attempts == 2);
    CHECK(HorizonEntry_RescueBirch());
    CHECK(HorizonEntry_CompletePrologue(HORIZON_REGION_HOENN));
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_ENTRY_AUTHORIZED, 1));
    CHECK(HorizonEntry_Arrive(otherGuest));
#ifdef HORIZON_M4_HOENN
    CHECK(HorizonEntry_CheckReturn(otherGuest, guest) == HORIZON_ENTRY_INVALID);
#else
    CHECK(HorizonEntry_CheckReturn(otherGuest, guest) == HORIZON_ENTRY_OK);
#endif
    CHECK(HorizonEntry_DiscoverPier(pier));
    CHECK(HorizonEntry_RegionalDestination(HORIZON_REGION_HOENN) == pier);
#ifdef HORIZON_M4_HOENN
    CHECK(HorizonEntry_CheckReturn(guest, departure) == HORIZON_ENTRY_INVALID);
    CHECK(HorizonEntry_Check(pier, home) == HORIZON_ENTRY_UNREACHED);
    CHECK(HorizonEntry_Check(pier, homePier) == HORIZON_ENTRY_OK);
#else
    CHECK(HorizonEntry_CheckReturn(otherGuest, guest) == HORIZON_ENTRY_UNREACHED);
    CHECK(HorizonEntry_CheckReturn(otherGuest, pier) == HORIZON_ENTRY_OK);
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_PASS, 1));
    CHECK(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, 3));
    CHECK(HorizonEntry_CheckReturn(home, guest) == HORIZON_ENTRY_UNREACHED);
    CHECK(HorizonEntry_CheckReturn(home, pier) == HORIZON_ENTRY_OK);
    CHECK(HorizonEntry_CheckReturn(pier, home) == HORIZON_ENTRY_OK);
    CHECK(HorizonEntry_DiscoverPier(homePier));
    CHECK(HorizonEntry_Check(pier, home) == HORIZON_ENTRY_UNREACHED);
    CHECK(HorizonEntry_CheckReturn(pier, home) == HORIZON_ENTRY_UNREACHED);
    CHECK(HorizonEntry_CheckReturn(pier, homePier) == HORIZON_ENTRY_OK);
#endif
}

static void CheckTransferCapacity(void)
{
#ifdef HORIZON_M4_HOENN
    const u16 departure = HORIZON_MAP_JOHTO_OLIVINE_HARBOR;
#else
    const u16 departure = HORIZON_MAP_JOHTO_NEW_BARK_ROOM;
#endif
    u8 i;
    HorizonSave_InitNewGame(HORIZON_REGION_JOHTO);
    CHECK(HorizonEntry_InitFresh());
    CHECK(HorizonEntry_Arrive(HORIZON_MAP_JOHTO_NEW_BARK_ROOM));
#ifdef HORIZON_M4_HOENN
    CHECK(HorizonEntry_DiscoverPier(departure));
#endif
    for (i = 0; i < HORIZON_SAVE_TRANSFER_COUNT; i++)
        CHECK(HorizonSave_AddReachedTransfer(HORIZON_REGION_HOENN, StableId(i)));
    CHECK(HorizonSave_AddReachedTransfer(HORIZON_REGION_HOENN, StableId(0)));
    CHECK(!HorizonSave_AddReachedTransfer(HORIZON_REGION_HOENN, StableId(8)));
    CHECK(!HorizonSave_AddReachedTransfer(HORIZON_REGION_JOHTO, StableId(8)));
    CHECK(!HorizonSave_AddReachedTransfer(HORIZON_REGION_HOENN, HORIZON_STABLE_ID_INVALID));

    for (i = 0; i < 4; i++)
        CHECK(HorizonSave_GrantBadge(HORIZON_REGION_JOHTO, i));
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_JOHTO, HORIZON_ENTRY_PASS, 1));
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_AUTHORIZED, 1));
    CHECK(HorizonEntry_Check(departure, HORIZON_MAP_HOENN_TRUCK) == HORIZON_ENTRY_CAPACITY);
    CHECK(!HorizonEntry_Arrive(HORIZON_MAP_HOENN_TRUCK));
    CHECK(!HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_ARRIVED));
}

#ifdef HORIZON_GBA_NATIVE
#ifdef HORIZON_M5_WORLD
TEST("HZSV v3 M18.2 validates party bounds, options, Mythical flags and every reserved byte")
{
    CheckM5Safety();
}
#endif

TEST("HZSV v3 validates live mutations and all four trainer banks")
{
    CheckLiveSave();
    CHECK(gSaveBlock1Ptr->horizonSave[512] == 0xFF);
    CHECK(gSaveBlock1Ptr->horizonSave[1023] == 0x7F);
}

TEST("HZSV v3 entry gates, atomic starter delivery and transfer capacity")
{
    CheckWorld();
    CheckEntry();
    CheckTransferCapacity();
}

TEST("HZSV v3 routes native badge, trainer and ordinary flags")
{
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    gSaveBlock1Ptr->location.mapGroup = 0;
    gSaveBlock1Ptr->location.mapNum = 19;

    FlagSet(FLAG_BADGE08_GET);
    CHECK(HorizonSave_HasBadge(HORIZON_REGION_HOENN, 7));
    FlagClear(FLAG_BADGE08_GET);
    CHECK(!FlagGet(FLAG_BADGE08_GET));

    FlagSet(TRAINER_FLAGS_END);
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, TRAINER_FLAGS_END - TRAINER_FLAGS_START));
    gSaveBlock1Ptr->location.mapGroup = HORIZON_MAP_JOHTO_NEW_BARK >> 8;
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(HORIZON_MAP_JOHTO_NEW_BARK);
    CHECK(!FlagGet(TRAINER_FLAGS_END));
    FlagToggle(TRAINER_FLAGS_END);
    CHECK(FlagGet(TRAINER_FLAGS_END));
    FlagClear(TRAINER_FLAGS_END);
    CHECK(!FlagGet(TRAINER_FLAGS_END));

    FlagSet(FLAG_SYS_POKEDEX_GET);
    CHECK(FlagGet(FLAG_SYS_POKEDEX_GET));
    FlagClear(FLAG_SYS_POKEDEX_GET);
    CHECK(!FlagGet(FLAG_SYS_POKEDEX_GET));
}

TEST("HZSV v3 counts rematch trainers in their map region and rejects invalid trainer IDs")
{
    const struct RematchTrainer *rose = &gRematchTable[REMATCH_ROSE];
    const u16 trainerId = rose->trainerIds[0];
    const u16 systemFlagId = FLAG_SYS_POKEDEX_GET - TRAINER_FLAGS_START;

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    gSaveBlock1Ptr->location.mapGroup = rose->mapGroup;
    gSaveBlock1Ptr->location.mapNum = rose->mapNum;
    SetTrainerFlag(trainerId);
    CHECK(HasTrainerBeenFought(trainerId));
    CHECK(CountBattledRematchTeams(REMATCH_ROSE) == 1);

    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(HORIZON_MAP_JOHTO_NEW_BARK);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(HORIZON_MAP_JOHTO_NEW_BARK);
    CHECK(!HasTrainerBeenFought(trainerId));
    CHECK(HasRematchTrainerBeenFought(rose, 0));
    CHECK(CountBattledRematchTeams(REMATCH_ROSE) == 1);

    FlagClear(FLAG_SYS_POKEDEX_GET);
    SetTrainerFlag(systemFlagId);
    CHECK(!FlagGet(FLAG_SYS_POKEDEX_GET));
    FlagSet(FLAG_SYS_POKEDEX_GET);
#ifdef HORIZON_M4_JOHTO_MAPS
    // This numeric trainer slot now belongs to Bugsy. Its HZSV bit is
    // independent of the native system flag with the old arithmetic offset.
    CHECK(HasTrainerBeenFought(systemFlagId));
#else
    CHECK(!HasTrainerBeenFought(systemFlagId));
#endif
    ClearTrainerFlag(systemFlagId);
    CHECK(FlagGet(FLAG_SYS_POKEDEX_GET));
    FlagClear(FLAG_SYS_POKEDEX_GET);

    SetTrainerFlag(TRAINERS_COUNT);
    SetTrainerFlag(TRAINER_NONE);
    SetTrainerFlag(0xFFFF);
    CHECK(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINERS_COUNT));
    CHECK(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_NONE));
    CHECK(!HasTrainerBeenFought(0xFFFF));
}

#if FREE_MATCH_CALL == FALSE
TEST("Horizon save schedules Roxanne's rematch while the player is in Johto")
{
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    CHECK(HorizonSave_SetTrainerDefeated(HORIZON_REGION_HOENN, TRAINER_ROXANNE_1, TRUE));

    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(HORIZON_MAP_JOHTO_NEW_BARK);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(HORIZON_MAP_JOHTO_NEW_BARK);
    CHECK(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_ROXANNE_1));
    CHECK(!HasTrainerBeenFought(TRAINER_ROXANNE_1));

    FlagSet(FLAG_SYS_GAME_CLEAR);
    FlagSet(FLAG_WATTSON_REMATCH_AVAILABLE);
    gSaveBlock1Ptr->trainerRematches[REMATCH_ROXANNE] = 0;
    /* Keep Roxanne as the only leader without a pending rematch. */
    for (u32 leader = REMATCH_BRAWLY; leader <= REMATCH_JUAN; leader++)
        gSaveBlock1Ptr->trainerRematches[leader] = 1;

    SeedRng(2); /* The first roll is 27, within the scheduling threshold. */
    UpdateGymLeaderRematch();
    CHECK(gSaveBlock1Ptr->trainerRematches[REMATCH_ROXANNE] == 1);
}
#endif

TEST("HZSV v3 starter delivery retries when both party and PC are full")
{
    struct Pokemon filler;
    struct BoxPokemon *available;
    u8 box, slot;

    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    CHECK(HorizonEntry_InitFresh());
    CHECK(HorizonEntry_Arrive(HORIZON_MAP_HOENN_TRUCK));
    CHECK(HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_INTRO, 1));
    CHECK(HorizonEntry_Choose(HORIZON_REGION_HOENN, 2));

    CreateMon(&filler, SPECIES_POOCHYENA, 5, Random32(), OTID_STRUCT_PLAYER_ID);
    for (slot = 0; slot < PARTY_SIZE; slot++)
        gParties[B_TRAINER_PLAYER][slot] = filler;
    ResetPokemonStorageSystem();
    for (box = 0; box < TOTAL_BOXES_COUNT; box++)
        for (slot = 0; slot < IN_BOX_COUNT; slot++)
            *GetBoxedMonPtr(box, slot) = filler.box;

    CHECK(!HorizonEntry_GiveStarter(HORIZON_REGION_HOENN, 5));
    CHECK(!HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_STARTER));
    available = GetBoxedMonPtr(0, 0);
    memset(available, 0, sizeof(*available));
    CHECK(HorizonEntry_GiveStarter(HORIZON_REGION_HOENN, 5));
#ifdef HORIZON_M5_WORLD
    CHECK(gSpecialVar_0x8006 == MON_GIVEN_TO_PC);
#endif
    CHECK(GetBoxMonData(available, MON_DATA_SPECIES) == SPECIES_TORCHIC);
    CHECK(HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_ENTRY_STARTER));
    CHECK(!HorizonEntry_GiveStarter(HORIZON_REGION_HOENN, 5));
    ZeroPlayerPartyMons();
    ResetPokemonStorageSystem();
}

static void WriteSectorWithChecksum(u16 sector, u16 bytes)
{
    u32 sum = 0;
    u16 i;

    for (i = 0; i + 4 <= bytes; i += 4)
    {
        const u8 *word = gSaveDataBuffer.data + i;
        sum += (u32)word[0] | ((u32)word[1] << 8) | ((u32)word[2] << 16) | ((u32)word[3] << 24);
    }
    gSaveDataBuffer.checksum = (u16)((sum >> 16) + sum);
    CHECK(ProgramFlashSectorAndVerify(sector, (u8 *)&gSaveDataBuffer) == 0);
}

struct PlayerStateChecksums
{
    u16 party;
    u16 pc;
    u16 bag;
};

static struct PlayerStateChecksums GetPlayerStateChecksums(void)
{
    const struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    return (struct PlayerStateChecksums){
        CalcCRC16WithTable((const u8 *)party, sizeof(gParties[B_TRAINER_PLAYER])),
        CalcCRC16WithTable((const u8 *)gPokemonStoragePtr, sizeof(*gPokemonStoragePtr)),
        CalcCRC16WithTable((const u8 *)&gSaveBlock1Ptr->bag, sizeof(gSaveBlock1Ptr->bag)),
    };
}

static void SeedPlayerState(u16 partySpecies, u16 pcSpecies, enum Item item, u16 quantity)
{
    struct Pokemon boxed;

    ZeroPlayerPartyMons();
    CreateMon(&gParties[B_TRAINER_PLAYER][0], partySpecies, 5, Random32(), OTID_STRUCT_PLAYER_ID);
    CalculatePlayerPartyCount();
    ResetPokemonStorageSystem();
    CreateMon(&boxed, pcSpecies, 10, Random32(), OTID_STRUCT_PLAYER_ID);
    *GetBoxedMonPtr(0, 0) = boxed.box;
    ClearBag();
    CHECK(AddBagItem(item, quantity));
}

static void CheckPlayerState(struct PlayerStateChecksums expected)
{
    struct PlayerStateChecksums actual = GetPlayerStateChecksums();
    CHECK(gPartiesCount[B_TRAINER_PLAYER] == 1);
    CHECK(actual.party == expected.party);
    CHECK(actual.pc == expected.pc);
    CHECK(actual.bag == expected.bag);
}

#ifdef HORIZON_M4_JOHTO_MAPS
TEST("HZSV v3 round-trips Kanto opponent IDs above the legacy flag limit")
{
    const struct RematchTrainer kanto = {
        .trainerIds = {1023, 1024, TRAINER_HORIZON_KANTO_LAST},
        .mapGroup = MAP_GROUP(HORIZON_MAP_KANTO_PALLET),
        .mapNum = MAP_NUM(HORIZON_MAP_KANTO_PALLET),
    };
    const struct RematchTrainer *hoenn = &gRematchTable[REMATCH_ROSE];
    const IntrFunc savedTimer3 = gIntrTable[2];
    IntrFunc unused;
    u8 nativeFlags[sizeof(gSaveBlock1Ptr->flags)];

    CHECK(gFlashMemoryPresent);
    CHECK(SetFlashTimerIntr(3, &gIntrTable[2]) == 0);
    // Both FLASH1M cases can share the same emulator worker.
    ClearSaveData();
    Save_ResetSaveCounters();
    gSaveFileStatus = SAVE_STATUS_EMPTY;
#ifdef HORIZON_M5_WORLD
    SetFixtureMap(HORIZON_MAP_KANTO_PALLET);
#endif
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);
    FlagClear(FLAG_SYS_POKEDEX_GET);
    memcpy(nativeFlags, gSaveBlock1Ptr->flags, sizeof(nativeFlags));

    gSaveBlock1Ptr->location.mapGroup = MAP_GROUP(HORIZON_MAP_JOHTO_NEW_BARK);
    gSaveBlock1Ptr->location.mapNum = MAP_NUM(HORIZON_MAP_JOHTO_NEW_BARK);
    SetTrainerFlag(TRAINER_BUGSY);
    SetTrainerFlag(1023);
    SetTrainerFlag(1024);
    CHECK(!HasTrainerBeenFought(1023));
    CHECK(!HasTrainerBeenFought(1024));

    gSaveBlock1Ptr->location.mapGroup = hoenn->mapGroup;
    gSaveBlock1Ptr->location.mapNum = hoenn->mapNum;
    SetTrainerFlag(hoenn->trainerIds[0]);
    SetTrainerFlag(1024);
    CHECK(!HasTrainerBeenFought(1024));
    CHECK(!HasRematchTrainerBeenFought(&kanto, 0));

    gSaveBlock1Ptr->location.mapGroup = kanto.mapGroup;
    gSaveBlock1Ptr->location.mapNum = kanto.mapNum;
    SetTrainerFlag(1023);
    SetTrainerFlag(1024);
    SetTrainerFlag(TRAINER_HORIZON_KANTO_LAST);
    SetTrainerFlag(TRAINER_HORIZON_KANTO_LAST + 1);
    CHECK(!HasTrainerBeenFought(TRAINER_HORIZON_KANTO_LAST + 1));
    CHECK(HasTrainerBeenFought(1023));
    CHECK(HasTrainerBeenFought(1024));
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, 143));
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, 144));
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_KANTO, 1023));
    FlagClear(TRAINER_FLAGS_START + 143);
    FlagToggle(TRAINER_FLAGS_START + 144);
    CHECK(HasTrainerBeenFought(1023));
    CHECK(HasTrainerBeenFought(1024));
    CHECK(!FlagGet(TRAINER_FLAGS_START + 143));
    CHECK(memcmp(nativeFlags, gSaveBlock1Ptr->flags, sizeof(nativeFlags)) == 0);

    CHECK(TrySavingData(SAVE_NORMAL) == SAVE_STATUS_OK);
    ClearSav1();
    Save_ResetSaveCounters();
    CHECK(LoadGameSave(SAVE_NORMAL) == SAVE_STATUS_OK);
    CHECK(HorizonSave_ValidateLoaded() == HORIZON_SAVE_OK);
    CHECK(HasRematchTrainerBeenFought(&kanto, 0));
    CHECK(HasRematchTrainerBeenFought(&kanto, 1));
    CHECK(HasRematchTrainerBeenFought(&kanto, 2));
    CHECK(!HasRematchTrainerBeenFought(&kanto, 3));
    CHECK(HasRematchTrainerBeenFought(hoenn, 0));
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_BUGSY));
    CHECK(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, 1023));
    CHECK(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, 1023));
    CHECK(memcmp(nativeFlags, gSaveBlock1Ptr->flags, sizeof(nativeFlags)) == 0);

    ClearTrainerFlag(1023);
    CHECK(!HasRematchTrainerBeenFought(&kanto, 0));
    CHECK(HasRematchTrainerBeenFought(&kanto, 1));
    CHECK(HasRematchTrainerBeenFought(hoenn, 0));
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_JOHTO, TRAINER_BUGSY));
    SetFlashTimerIntr(2, &unused);
    gIntrTable[2] = savedTimer3;
    gSaveFileStatus = SAVE_STATUS_EMPTY;
}
#endif

/* HZSV v2 new Hoenn save, sealed with IEEE CRC32 over the 512-byte envelope. */
static const u8 sLegacyV2Save[512] =
{
    'H', 'Z', 'S', 'V', 2, 0, 0, 2, 0x69, 0x7F, 0x13, 0x39, HORIZON_REGION_HOENN,
    [52 ... 83] = 0xFF,
    [148 ... 179] = 0xFF,
    [244 ... 275] = 0xFF,
    [340 ... 371] = 0xFF,
};

/* The mGBA runner provides disposable flash for this test. */
TEST("HZSV v3 flash slots fall back on corrupt CRC and protect unsupported versions")
{
    const u16 recordOffset = offsetof(struct SaveBlock1, horizonSave);
    const u16 chunk = recordOffset / SECTOR_DATA_SIZE;
    const u16 inChunk = recordOffset % SECTOR_DATA_SIZE;
    const u16 chunkBytes = min(sizeof(struct SaveBlock1) - chunk * SECTOR_DATA_SIZE, SECTOR_DATA_SIZE);
    u8 *record = gSaveDataBuffer.data + inChunk;
    struct PlayerStateChecksums older, newer;
    u16 latestSector;
    IntrFunc savedTimer3 = gIntrTable[2];
    IntrFunc unused;

    CHECK(inChunk + HORIZON_SAVE_BYTES <= chunkBytes);
    CHECK(gFlashMemoryPresent);
    /* Timer2 belongs to the test runner's timeout. */
    CHECK(SetFlashTimerIntr(3, &gIntrTable[2]) == 0);
    ClearSaveData();
    Save_ResetSaveCounters();
    gSaveFileStatus = SAVE_STATUS_EMPTY;
    HorizonSave_InitNewGame(HORIZON_REGION_HOENN);
    SetBagItemsPointers();
#ifdef HORIZON_M5_WORLD
    SetFixtureMap(MAP_PETALBURG_CITY);
#endif
    SeedPlayerState(SPECIES_TREECKO, SPECIES_ZIGZAGOON, ITEM_POTION, 3);
    older = GetPlayerStateChecksums();
    CHECK(HorizonSave_GrantBadge(HORIZON_REGION_HOENN, 0));
    CHECK(HorizonSave_SetTrainerDefeated(HORIZON_REGION_HOENN, 1022, 1));
    CHECK(TrySavingData(SAVE_NORMAL) == SAVE_STATUS_OK);
    SeedPlayerState(SPECIES_TORCHIC, SPECIES_WURMPLE, ITEM_ANTIDOTE, 7);
    newer = GetPlayerStateChecksums();
    CHECK(older.party != newer.party && older.pc != newer.pc && older.bag != newer.bag);
    CHECK(HorizonSave_SetTrainerDefeated(HORIZON_REGION_HOENN, 1022, 0));
    CHECK(HorizonSave_SetTrainerDefeated(HORIZON_REGION_HOENN, 1023, 1));
    CHECK(TrySavingData(SAVE_NORMAL) == SAVE_STATUS_OK);
    latestSector = (gLastWrittenSector + SECTOR_ID_SAVEBLOCK1_START + chunk) % NUM_SECTORS_PER_SLOT;
    latestSector += NUM_SECTORS_PER_SLOT * (gSaveCounter % NUM_SAVE_SLOTS);

    ClearSav1();
    ZeroPlayerPartyMons();
    ResetPokemonStorageSystem();
    Save_ResetSaveCounters();
    CHECK(LoadGameSave(SAVE_NORMAL) == SAVE_STATUS_OK);
    CheckPlayerState(newer);
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, 1023));

    ReadFlash(latestSector, 0, (u8 *)&gSaveDataBuffer, SECTOR_SIZE);
    record[1023] ^= 0x80;
    WriteSectorWithChecksum(latestSector, chunkBytes);
    Save_ResetSaveCounters();
    CHECK(LoadGameSave(SAVE_NORMAL) == SAVE_STATUS_ERROR);
    CHECK(gSaveCounter == 1);
    CheckPlayerState(older);
    CHECK(HorizonSave_HasBadge(HORIZON_REGION_HOENN, 0));
    CHECK(HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, 1022));
    CHECK(!HorizonSave_GetTrainerDefeated(HORIZON_REGION_HOENN, 1023));

    ReadFlash(latestSector, 0, (u8 *)&gSaveDataBuffer, SECTOR_SIZE);
    memcpy(record, sLegacyV2Save, sizeof(sLegacyV2Save));
    CHECK(HorizonSave_ValidateBuffer(record) == HORIZON_SAVE_UNSUPPORTED_VERSION);
    WriteSectorWithChecksum(latestSector, chunkBytes);
    ClearSav1();
    Save_ResetSaveCounters();
    CHECK(LoadGameSave(SAVE_NORMAL) == SAVE_STATUS_HORIZON_UNSUPPORTED_VERSION);
    CHECK(gSaveFileStatus == SAVE_STATUS_HORIZON_UNSUPPORTED_VERSION);
    CHECK(gSaveCounter == 2);
    CHECK(HorizonSave_GetStartRegion() == HORIZON_REGION_INVALID);
    CHECK(TrySavingData(SAVE_HALL_OF_FAME) == SAVE_STATUS_HORIZON_UNSUPPORTED_VERSION);
    CHECK(TrySavingData(SAVE_OVERWRITE_DIFFERENT_FILE) == SAVE_STATUS_HORIZON_UNSUPPORTED_VERSION);
    ReadFlash(latestSector, 0, (u8 *)&gSaveDataBuffer, SECTOR_SIZE);
    CHECK(HorizonSave_ValidateBuffer(record) == HORIZON_SAVE_UNSUPPORTED_VERSION);
    CHECK(memcmp(record, sLegacyV2Save, sizeof(sLegacyV2Save)) == 0);
    SetFlashTimerIntr(2, &unused);
    gIntrTable[2] = savedTimer3;
    gSaveFileStatus = SAVE_STATUS_EMPTY;
}
#ifdef HORIZON_M4_SINNOH_FOUNDATION
TEST("HZSV v3 FLASH preserves Sinnoh keys boulders resolution and current League run")
{
    const IntrFunc savedTimer3=gIntrTable[2];IntrFunc unused;
    CHECK(gFlashMemoryPresent);CHECK(SetFlashTimerIntr(3,&gIntrTable[2])==0);
    ClearSaveData();Save_ResetSaveCounters();NewGameInitData();gSaveFileStatus=SAVE_STATUS_EMPTY;
#ifdef HORIZON_M5_WORLD
    SetFixtureMap(HORIZON_MAP_KANTO_PALLET);
#endif
    HorizonSave_InitNewGame(HORIZON_REGION_KANTO);SetBagItemsPointers();
    for(u8 r=0;r<4;r++)
    {
        HorizonSave_GrantBadge(r,r);
        HorizonSave_SetTrainerDefeated(r,1000,TRUE);
        HorizonSave_SetFlag(r,204,TRUE);
    }
    static const u8 receipts[]={132,134,138,145,147,148,149,150,151,156,157,158,159,175,192,193,194,195,197,198,199,200,203};
    for(u8 i=0;i<ARRAY_COUNT(receipts);i++) HorizonSave_SetFlag(HORIZON_REGION_SINNOH,receipts[i],TRUE);
    for(u8 q=0;q<3;q++) HorizonSave_GrantQualification(q);
    CHECK(AddBagItem(ITEM_HORIZON_SINNOH_STORAGE_KEY,1));CHECK(AddBagItem(ITEM_HORIZON_SINNOH_GALACTIC_KEY,1));
    VarSet(0x40DC,0x103);FlagSet(0x4F0);
    CHECK(TrySavingData(SAVE_NORMAL)==SAVE_STATUS_OK);
    ClearSav1();Save_ResetSaveCounters();CHECK(LoadGameSave(SAVE_NORMAL)==SAVE_STATUS_OK);
    CHECK(VarGet(0x40DC)==0x103);CHECK(FlagGet(0x4F0));
    CHECK(CheckBagHasItem(ITEM_HORIZON_SINNOH_STORAGE_KEY,1));CHECK(CheckBagHasItem(ITEM_HORIZON_SINNOH_GALACTIC_KEY,1));
    for(u8 i=0;i<ARRAY_COUNT(receipts);i++) CHECK(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,receipts[i]));
    CHECK(!HorizonSave_GetFlag(HORIZON_REGION_SINNOH,196));CHECK(HorizonSave_GetQualificationMask()==7);
    for(u8 r=0;r<4;r++)
    {
        CHECK(HorizonSave_HasBadge(r,r));CHECK(HorizonSave_GetTrainerDefeated(r,1000));CHECK(HorizonSave_GetFlag(r,204));
    }
    CHECK(sizeof(gSaveBlock1Ptr->horizonSave)==1024);
    // TESTING=1 retains the baseline 132 extra bytes. Release layout is
    // independently audited at 14144 bytes / 1728 bytes headroom.
    CHECK(sizeof(*gSaveBlock1Ptr)==14276);
    SetFlashTimerIntr(2,&unused);gIntrTable[2]=savedTimer3;gSaveFileStatus=SAVE_STATUS_EMPTY;
}
#endif

#else
int main(void)
{
    CheckWorld();
#ifdef HORIZON_M5_WORLD
    CheckM5Safety();
#endif
    CheckLiveSave();
    CheckEntry();
    CheckTransferCapacity();
    return 0;
}
#endif
