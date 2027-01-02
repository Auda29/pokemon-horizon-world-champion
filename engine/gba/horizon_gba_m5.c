#include "horizon_gba_m5.h"

#ifdef HORIZON_M5_WORLD

#include "horizon_gba_save.h"
#include "horizon_gba_m5_data.h"

#ifdef HORIZON_GBA_NATIVE
#include "battle.h"
#include "battle_setup.h"
#include "bg.h"
#include "constants/characters.h"
#include "constants/event_objects.h"
#include "constants/metatile_behaviors.h"
#include "constants/region_map_sections.h"
#include "../data/map_group_count.h"
#include "horizon_m5_layout_count.h"
#include <stddef.h>
#include "constants/flags.h"
#include "constants/heal_locations.h"
#include "constants/layouts.h"
#include "constants/maps.h"
#include "constants/opponents.h"
#include "constants/trainer_types.h"
#include "constants/trainers.h"
#include "data.h"
#include "clock.h"
#include "credits.h"
#include "dma3.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "field_camera.h"
#include "field_player_avatar.h"
#include "field_screen_effect.h"
#include "fieldmap.h"
#include "hall_of_fame.h"
#include "horizon_gba_m2b.h"
#include "horizon_gba_m3.h"
#include "horizon_gba_m4.h"
#include "horizon_gba_entry.h"
#include "horizon_gba_field_actions.h"
#include "horizon_gba_m5_windworks.h"
#include "horizon_gba_sinnoh_story.h"
#include "gpu_regs.h"
#include "heal_location.h"
#include "item.h"
#include "horizon_gba_kanto_story.h"
#include "constants/game_stat.h"
#include "constants/pokedex.h"
#include "pokedex.h"
#include "roamer.h"
#include "load_save.h"
#include "main.h"
#include "main_menu.h"
#include "save.h"
#include "m4a.h"
#include "menu.h"
#include "metatile_behavior.h"
#include "overworld.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "palette.h"
#include "script_pokemon_util.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "random.h"
#include "trainer_util.h"
#include "horizon_m165_flags.h"

_Static_assert(TRAINER_HORIZON_WORLD_FIRST == TRAINER_HORIZON_SINNOH_LAST + 1,
               "World trainers must follow the Sinnoh ID range");
_Static_assert(TRAINERS_COUNT == TRAINER_BUCK_BATTLEGROUND + 1 && TRAINERS_COUNT == MAX_TRAINERS_COUNT,
               "M5 trainers must fit before the partner IDs");
_Static_assert(TRAINER_FLAGS_END == 0x85F, "native trainer and system flags must keep their IDs");
_Static_assert(MAP_HORIZON_WORLD_STADIUM_LOBBY == HORIZON_M5_STADIUM_GROUP * 256,
               "World Stadium group moved");
_Static_assert(MAP_HORIZON_WORLD_STADIUM_HALL_OF_CHAMPIONS == MAP_HORIZON_WORLD_STADIUM_LOBBY + HORIZON_M5_HALL_PENDING,
               "World Stadium rooms must follow the bracket state order");
_Static_assert(MAP_HORIZON_WORLD_STADIUM_PLAZA == MAP_HORIZON_WORLD_STADIUM_LOBBY + HORIZON_M5_PLAZA_MAP_NUM,
               "World Stadium Plaza must stay at 0x5306");
#else
enum
{
    TRAINER_ROXANNE_1 = 265,
    TRAINER_ROXANNE_2 = 770,
    TRAINER_JUAN_5 = 801,
};

static u16 sBracketState;
static u16 sBracketSeed;
#endif

#define ALL_QUALIFICATIONS 0x7

static const u16 sBracketOpponents[][HORIZON_M5_ROUND_4] =
{
    [HORIZON_M5_SEED_CANONICAL] = {
        TRAINER_HORIZON_WORLD_STEVEN, TRAINER_HORIZON_WORLD_LANCE,
        TRAINER_HORIZON_WORLD_CYNTHIA, TRAINER_HORIZON_WORLD_RED
    },
    [HORIZON_M5_SEED_ALTERNATE] = {
        TRAINER_HORIZON_WORLD_BLUE, TRAINER_HORIZON_WORLD_WALLACE,
        TRAINER_HORIZON_WORLD_CYNTHIA, TRAINER_HORIZON_WORLD_RED
    },
};

static u16 GetBracketSeed(void)
{
#ifdef HORIZON_GBA_NATIVE
    return VarGet(VAR_HORIZON_WORLD_SEED);
#else
    return sBracketSeed;
#endif
}

static void SetBracketState(u16 state)
{
#ifdef HORIZON_GBA_NATIVE
    VarSet(VAR_HORIZON_WORLD_STATE, state);
#else
    sBracketState = state;
#endif
}

static void SetBracketSeed(u16 seed)
{
#ifdef HORIZON_GBA_NATIVE
    VarSet(VAR_HORIZON_WORLD_SEED, seed);
#else
    sBracketSeed = seed;
#endif
}

bool8 HorizonM5_HasAllQualifications(void)
{
    return HorizonSave_GetQualificationMask() == ALL_QUALIFICATIONS;
}

u8 HorizonM5_GetMissingQualificationMask(void)
{
    return ALL_QUALIFICATIONS & ~HorizonSave_GetQualificationMask();
}

bool8 HorizonM5_CanEnterChampionship(void)
{
    return HorizonM5_HasAllQualifications() && HorizonM5_GetBracketState() == HORIZON_M5_IDLE;
}

bool8 HorizonM5_IsWorldChampion(void)
{
    return HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION);
}

u8 HorizonM5_GetTitleCount(void)
{
    u8 titles = 0;
    for (u8 bit = 0; bit < HORIZON_M5_TITLE_COUNT_BITS; bit++)
        titles |= HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M5_TITLE_COUNT_FIRST_BIT + bit) << bit;
    return titles;
}

u16 HorizonM5_CareerTitleTier(void)
{
    if (HorizonM5_IsWorldChampion())
        return 2;
#ifdef HORIZON_GBA_NATIVE
    if (HorizonM4_HasIndigoVictory())
        return 1;
#endif
    return HorizonSave_GetQualificationCount() != 0;
}

bool8 HorizonM5_HasClaimedFirstReward(void)
{
    return HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_FIRST_REWARD);
}

bool8 HorizonM5_MarkFirstRewardClaimed(void)
{
    return HorizonM5_IsWorldChampion() && !HorizonM5_HasClaimedFirstReward()
        && HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_FIRST_REWARD, 1);
}

u16 HorizonM5_GetBracketState(void)
{
#ifdef HORIZON_GBA_NATIVE
    return VarGet(VAR_HORIZON_WORLD_STATE);
#else
    return sBracketState;
#endif
}

bool8 HorizonM5_BeginBracket(u16 seed)
{
    if (seed > HORIZON_M5_SEED_AUTO || !HorizonM5_CanEnterChampionship())
        return 0;
    if (!HorizonM5_IsWorldChampion())
        seed = HORIZON_M5_SEED_CANONICAL;
    else if (seed == HORIZON_M5_SEED_AUTO)
        seed = (HorizonM5_GetTitleCount() & 1) ^ HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_DEFENSE_PARITY);
    SetBracketSeed(seed);
    SetBracketState(HORIZON_M5_ROUND_1);
    return 1;
}

u16 HorizonM5_CurrentOpponent(void)
{
    u16 round = HorizonM5_GetBracketState();
    u16 seed = GetBracketSeed();
    if (round < HORIZON_M5_ROUND_1 || round > HORIZON_M5_ROUND_4 || seed > HORIZON_M5_SEED_ALTERNATE)
        return 0;
    return sBracketOpponents[seed][round - HORIZON_M5_ROUND_1];
}

bool8 HorizonM5_RecordRoundWin(u16 trainerId)
{
    if (!HorizonM5_IsWorldTrainer(trainerId) || trainerId != HorizonM5_CurrentOpponent())
        return 0;
    SetBracketState(HorizonM5_GetBracketState() + 1);
    return 1;
}

void HorizonM5_AbortOrLoseBracket(void)
{
    SetBracketState(HORIZON_M5_IDLE);
    SetBracketSeed(HORIZON_M5_SEED_CANONICAL);
}

bool8 HorizonM5_CompleteChampionship(void)
{
    if (HorizonM5_GetBracketState() != HORIZON_M5_HALL_PENDING || !HorizonM5_HasAllQualifications())
        return 0;
    u8 titles = HorizonM5_GetTitleCount();
    if (titles < 255)
    {
        titles++;
        for (u8 bit = 0; bit < HORIZON_M5_TITLE_COUNT_BITS; bit++)
            HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_TITLE_COUNT_FIRST_BIT + bit, (titles >> bit) & 1);
    }
    else
    {
        HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_DEFENSE_PARITY,
            !HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_DEFENSE_PARITY));
    }
    HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_WORLD_CHAMPION, 1);
    HorizonM5_AbortOrLoseBracket();
    return 1;
}

bool8 HorizonM5_IsWorldTrainer(u16 trainerId)
{
    return trainerId >= TRAINER_HORIZON_WORLD_FIRST && trainerId <= TRAINER_HORIZON_WORLD_LAST;
}

bool8 HorizonM5_UsesDefenseSet(u16 trainerId)
{
    return HorizonM5_IsWorldChampion() && GetBracketSeed() == HORIZON_M5_SEED_ALTERNATE
        && HorizonM5_CurrentOpponent() == trainerId;
}

u8 HorizonM5_WorldTrainerLevel(u16 trainerId, u8 partyIdx, u8 partySize)
{
    if (!HorizonM5_IsWorldTrainer(trainerId) || partySize != HORIZON_RULES_PARTY_SIZE || partyIdx >= partySize)
        return 0;
    u8 offset = sWorldLevelOffsets[trainerId - TRAINER_HORIZON_WORLD_FIRST][partyIdx];
    u32 level = HorizonRules_OpponentLevel(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount(),
                                         HORIZON_OPPONENT_WORLD, 0, offset);
    return level == HORIZON_RULES_INVALID ? 0 : level;
}

const struct HorizonTrainerRoster *HorizonM5_GetHoennRoster(u16 trainerId)
{
    if (trainerId >= TRAINER_ROXANNE_2 && trainerId <= TRAINER_JUAN_5)
        trainerId = TRAINER_ROXANNE_1 + (trainerId - TRAINER_ROXANNE_2) / 4;

    for (u32 i = 0; i < sizeof(sHoennRosters) / sizeof(sHoennRosters[0]); i++)
        if (sHoennRosters[i].archetype == trainerId)
            return &sHoennRosters[i];
    return 0;
}

#ifdef HORIZON_GBA_NATIVE
/* VAR_0x8004: zero checks eligibility, one grooms, two rates the bond.
 * Return 0 for no non-egg partner, 1 for maximum friendship, 2 for eligible.
 * Payment stays in the script and occurs only after a successful grooming. */
u16 HorizonM5_GroomPartner(void)
{
    for (u8 i = 0; i < min(gPartiesCount[B_TRAINER_PLAYER], PARTY_SIZE); i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];
        if (GetMonData(mon, MON_DATA_SPECIES) == SPECIES_NONE || GetMonData(mon, MON_DATA_IS_EGG))
            continue;
        u8 friendship = GetMonData(mon, MON_DATA_FRIENDSHIP);
        if (gSpecialVar_0x8004 == 2)
            return friendship >= 255 ? 4 : friendship >= 200 ? 3 : friendship >= 100 ? 2 : 1;
        if (friendship == MAX_FRIENDSHIP)
            return 1;
        if (gSpecialVar_0x8004 == 1)
        {
            friendship = min(friendship + 10, MAX_FRIENDSHIP);
            SetMonData(mon, MON_DATA_FRIENDSHIP, &friendship);
        }
        return 2;
    }
    return 0;
}

struct WorldDeparture
{
    u16 map;
    s8 x, y;
    u8 region;
};

static const struct WorldDeparture sWorldDepartures[] =
{
    {MAP_JOHTO_OLIVINE_HARBOR, 27, 23, HORIZON_REGION_JOHTO},
    {MAP_KANTO_VERMILION_CITY_HARBOR_GATE, 5, 6, HORIZON_REGION_KANTO},
    {MAP_SLATEPORT_CITY_HARBOR, 11, 13, HORIZON_REGION_HOENN},
    {MAP_SINNOH_CANALAVE_HARBOR, 10, 10, HORIZON_REGION_SINNOH},
    {MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F, 11, 23, HORIZON_REGION_JOHTO},
};

static bool8 sShowingWorldHall;
enum { PLAZA_PIER_X = 14, PLAZA_PIER_Y = 24, LOBBY_ENTRANCE_WARP = 2 };

static u16 CurrentMap(void)
{
    return HorizonWorld_PackMapId(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum);
}

bool8 HorizonM5_WindworksRotorEnabled(void)
{
    return CurrentMap() == MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE;
}

const u16 *HorizonM5_WindworksRotorFrame(u16 frame, u16 *firstTile)
{
    *firstTile = HORIZON_M5_WINDWORKS_FIRST_TILE;
    return sWindworksRotorFrames[frame % ARRAY_COUNT(sWindworksRotorFrames)];
}

u16 HorizonM5_HasHallOfFameRecords(void)
{
    return FlagGet(FLAG_SYS_GAME_CLEAR) || HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 203)
        || HorizonM5_IsWorldChampion() || HorizonM5_GetTitleCount() || GetGameStat(GAME_STAT_ENTERED_HOF);
}

u8 HorizonM5_GetCareerStars(void)
{
    return HorizonSave_GetQualificationCount() + HorizonM5_IsWorldChampion();
}

u8 HorizonM5_BattleBadgeCount(void)
{
    return min(HorizonSave_GetTotalBadges(), 8);
}

bool8 HorizonM5_HasRegionGraduated(u16 region)
{
    switch (region)
    {
    case HORIZON_REGION_KANTO:
    case HORIZON_REGION_JOHTO:
        if (!HorizonM4_HasIndigoVictory() || HorizonSave_GetBadges(region) != 0xFF)
            return 0;
        break;
    case HORIZON_REGION_HOENN:
        if (!FlagGet(FLAG_SYS_GAME_CLEAR))
            return 0;
        break;
    case HORIZON_REGION_SINNOH:
        if (!HorizonSave_GetFlag(region, 203))
            return 0;
        break;
    default:
        return 0;
    }
    return TRUE;
}

struct HorizonCareerIcon HorizonM5_CardBadge(u8 region, u8 bit)
{
    if (!HorizonSave_HasBadge(region, bit))
        return (struct HorizonCareerIcon){496, 3};
    return (struct HorizonCareerIcon){352 + 32 * region + 4 * bit, 11 + region};
}

struct HorizonCareerIcon HorizonM5_CardSealPreview(u8 qualification)
{
    static const u8 palettes[] = {
        [HORIZON_QUALIFICATION_RED] = 11,
        [HORIZON_QUALIFICATION_HOENN] = 13,
        [HORIZON_QUALIFICATION_SINNOH] = 14,
    };
    if (qualification >= ARRAY_COUNT(palettes))
        return (struct HorizonCareerIcon){0, 0};
    return (struct HorizonCareerIcon){480 + 4 * qualification, palettes[qualification]};
}

struct HorizonCareerIcon HorizonM5_CardSeal(u8 qualification)
{
    struct HorizonCareerIcon pin = HorizonM5_CardSealPreview(qualification);
    if (pin.tile && !(HorizonSave_GetQualificationMask() & (1 << qualification)))
        pin.palette = 3;
    return pin;
}

struct HorizonCareerIcon HorizonM5_CardTrophy(void)
{
    if (!HorizonM5_IsWorldChampion())
        return (struct HorizonCareerIcon){492, 3};
    return (struct HorizonCareerIcon){HorizonM5_GetTitleCount() >= 2 ? 504 : 492, 11};
}

struct HorizonCareerIcon HorizonM5_CardRibbon(u8 region)
{
    if (!HorizonM5_HasRegionGraduated(region))
        return (struct HorizonCareerIcon){0, 0};
    return (struct HorizonCareerIcon){500 + region, 11 + region};
}

// Return the original 1-based choice only after this region's League.
u16 HorizonM5_GraduateChoice(void)
{
    u16 region = gSpecialVar_0x8004;
    return HorizonM5_HasRegionGraduated(region) ? HorizonEntry_GetChoice(region) : 0;
}

u16 HorizonM5_AdoptionLevel(void)
{
    return HorizonRules_StarterLevel(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount(),
                                     gSpecialVar_0x8004 != HorizonSave_GetStartRegion());
}

u16 HorizonM5_MythicalEligible(void)
{
    switch (gSpecialVar_0x8004)
    {
    case HORIZON_MYTHICAL_MEW:
        return HorizonM5_HasRegionGraduated(HORIZON_REGION_KANTO);
    case HORIZON_MYTHICAL_CELEBI:
        return HorizonM5_HasRegionGraduated(HORIZON_REGION_JOHTO);
    case HORIZON_MYTHICAL_JIRACHI:
    case HORIZON_MYTHICAL_DEOXYS:
        return HorizonM5_HasRegionGraduated(HORIZON_REGION_HOENN);
    case HORIZON_MYTHICAL_DARKRAI:
        return HorizonM5_HasRegionGraduated(HORIZON_REGION_SINNOH) && FlagGet(FLAG_HORIZON_M94_AWAKE);
    case HORIZON_MYTHICAL_MANAPHY:
    case HORIZON_MYTHICAL_SHAYMIN:
        return HorizonM5_HasRegionGraduated(HORIZON_REGION_SINNOH);
    case HORIZON_MYTHICAL_ARCEUS:
        return HorizonM5_GetTitleCount() >= 1;
    default:
        return FALSE;
    }
}

u16 HorizonM5_GetMythicalFlag(void)
{
    return gSpecialVar_0x8004 <= HORIZON_MYTHICAL_STARK_EPILOGUE && HorizonSave_GetMythicalFlag(gSpecialVar_0x8004);
}

u16 HorizonM5_SetMythicalFlag(void)
{
    return gSpecialVar_0x8004 <= HORIZON_MYTHICAL_STARK_EPILOGUE && HorizonSave_SetMythicalFlag(gSpecialVar_0x8004, TRUE);
}

u16 HorizonM5_DenReady(void)
{
    return !HorizonSave_GetMythicalFlag(HORIZON_MYTHICAL_DRAGONS_DEN_TAG)
        && HorizonSave_HasBadge(HORIZON_REGION_JOHTO, 7)
        && HorizonM4_HasIndigoVictory()
        && HorizonM4_GetOpponentDefeated(HORIZON_REGION_JOHTO, TRAINER_HORIZON_JOHTO_SILVER_VICTORY_ROAD);
}

u16 HorizonM5_HasEventMon(void)
{
    for (u8 i = 0; i < PARTY_SIZE; i++)
    {
        u16 species = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES_OR_EGG);
        if (species == gSpecialVar_0x8004
         || (gSpecialVar_0x8004 == SPECIES_ARCEUS && SpeciesToNationalPokedexNum(species) == NATIONAL_DEX_ARCEUS))
            return TRUE;
    }
    return FALSE;
}

u16 HorizonM5_GiveEventMon(void)
{
    struct Pokemon mon;
    u16 species = gSpecialVar_0x8004;
    u8 bit = species == SPECIES_PICHU_SPIKY_EARED ? HORIZON_MYTHICAL_SPIKY_EARED_PICHU : HORIZON_MYTHICAL_SINJOH_CREATION;
    u16 item;

    if (HorizonSave_GetMythicalFlag(bit))
        return MON_CANT_GIVE;
    switch (species)
    {
    case SPECIES_DIALGA:
        item = ITEM_ADAMANT_ORB;
        break;
    case SPECIES_PALKIA:
        item = ITEM_LUSTROUS_ORB;
        break;
    case SPECIES_GIRATINA:
        item = ITEM_GRISEOUS_ORB;
        break;
    case SPECIES_PICHU_SPIKY_EARED:
    {
        static const u16 moves[] = {MOVE_VOLT_TACKLE, MOVE_HELPING_HAND, MOVE_SWAGGER, MOVE_PAIN_SPLIT};
        u32 pid = Random32();
        pid = (pid & ~0xFFu) | GeneratePersonalityForGender(MON_FEMALE, species, pid & 0xFF);
        CreateMonWithIVs(&mon, species, 30, pid, OTID_STRUCT_PLAYER_ID, USE_RANDOM_IVS);
        for (u8 i = 0; i < ARRAY_COUNT(moves); i++)
            SetMonMoveSlot(&mon, moves[i], i);
        item = ITEM_ZAP_PLATE;
        break;
    }
    default:
        return MON_CANT_GIVE;
    }
    if (bit == HORIZON_MYTHICAL_SINJOH_CREATION)
        CreateRandomMon(&mon, species, 1);
    SetMonData(&mon, MON_DATA_HELD_ITEM, &item);
    u16 result = GiveScriptedMonToPlayer(&mon, PARTY_SIZE);
    if (result != MON_CANT_GIVE)
        HorizonSave_SetMythicalFlag(bit, TRUE);
    return result;
}

u16 HorizonM5_GiveKenya(void)
{
    struct Pokemon mon;
    CreateRandomMon(&mon, SPECIES_SPEAROW, 20);
    SetMonData(&mon, MON_DATA_NICKNAME, COMPOUND_STRING("KENYA"));
    return GiveScriptedMonToPlayer(&mon, PARTY_SIZE);
}

u16 HorizonM5_NationalComplete(void)
{
    for (u16 dex = NATIONAL_DEX_BULBASAUR; dex <= NATIONAL_DEX_ARCEUS; dex++)
    {
        switch (dex)
        {
        case NATIONAL_DEX_MEW:
        case NATIONAL_DEX_CELEBI:
        case NATIONAL_DEX_JIRACHI:
        case NATIONAL_DEX_DEOXYS:
        case NATIONAL_DEX_PHIONE:
        case NATIONAL_DEX_MANAPHY:
        case NATIONAL_DEX_DARKRAI:
        case NATIONAL_DEX_SHAYMIN:
        case NATIONAL_DEX_ARCEUS:
            if (!gSpecialVar_0x8004)
                continue;
            break;
        }
        if (!GetSetPokedexFlag(dex, FLAG_GET_CAUGHT))
            return FALSE;
    }
    return TRUE;
}

u16 HorizonM5_ShopMap(void)
{
    return CurrentMap();
}

u16 HorizonM5_MartTarget(void)
{
    return HorizonRules_BaseTarget(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount());
}

const u8 *HorizonM5_RegionName(void)
{
    u16 map = CurrentMap();
    if (HorizonM5_IsStadiumMap(MAP_GROUP(map), MAP_NUM(map)))
        return COMPOUND_STRING("WORLD STADIUM");
    switch (HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)))
    {
    case HORIZON_REGION_JOHTO: return COMPOUND_STRING("JOHTO");
    case HORIZON_REGION_KANTO: return COMPOUND_STRING("KANTO");
    case HORIZON_REGION_SINNOH: return COMPOUND_STRING("SINNOH");
    default: return COMPOUND_STRING("HOENN");
    }
}

u16 HorizonM5_AtRoute117DayCare(void)
{
    return CurrentMap() == MAP_ROUTE117_POKEMON_DAY_CARE;
}

// Hide only the current visit's template. The next map load restores its
// coordinates from ROM. Only a catch uses removeobject and its permanent flag.
void HorizonM5_WithdrawStatic(void)
{
    u8 local = gSpecialVar_LastTalked;
    u8 id = GetObjectEventIdByLocalId(local);
    if (id != OBJECT_EVENTS_COUNT)
    {
        SetObjEventTemplateCoords(local, -16, -16);
        RemoveObjectEvent(&gObjectEvents[id]);
    }
}

u8 HorizonM5_ObedienceLevel(void)
{
    u8 badges = HorizonM5_BattleBadgeCount();
    return badges == 8 ? MAX_LEVEL : (badges + 1) * 10;
}

u8 HorizonM5_TrainerAceLevel(u8 trainer)
{
    u8 level = 0;
    for (u8 i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gParties[trainer][i];
        if (GetMonData(mon, MON_DATA_SPECIES) != SPECIES_NONE)
            level = max(level, GetMonData(mon, MON_DATA_LEVEL));
    }
    return level;
}

void HorizonM5_TrainDeparture(void)
{
    u8 destination = CurrentMap() == MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F
                   ? HORIZON_REGION_JOHTO : HORIZON_REGION_KANTO;
    u8 origin = destination == HORIZON_REGION_JOHTO ? HORIZON_REGION_KANTO : HORIZON_REGION_JOHTO;
    HorizonSave_RecordHealLocation(origin, GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation));
    HorizonM3_RestoreRegionHeal(destination);
}

// Item ownership is authoritative, including old saves that own both bikes.
u16 HorizonM5_BikeOwnership(void)
{
    u16 bikes = CheckBagHasItem(ITEM_MACH_BIKE, 1) | (CheckBagHasItem(ITEM_ACRO_BIKE, 1) << 1);
    if (bikes)
        FlagSet(FLAG_RECEIVED_BIKE);
    return bikes;
}

// WarpIntoMap and LoadMapFromWarp both reload the header. gLastUsedWarp
// still identifies the actual source even on the second load.
bool8 HorizonM5_RepeatDungeonSection(void)
{
    if (gMapHeader.mapType != MAP_TYPE_UNDERGROUND && gMapHeader.mapType != MAP_TYPE_INDOOR)
        return FALSE;
    u8 group = gLastUsedWarp.mapGroup, number = gLastUsedWarp.mapNum;
    if (!HorizonM5_MapExists(group, number) || HorizonWorld_GetRegionForMap(group, number) == HORIZON_REGION_HOENN)
        return FALSE;
    const struct MapHeader *source = Overworld_GetMapHeaderByGroupAndId(group, number);
    return source->showMapName && source->mapType == gMapHeader.mapType
        && source->regionMapSectionId == gMapHeader.regionMapSectionId;
}

// Only BGM-player entries can be restored. The count comes from the staged
// song table, including regional tracks after the native phoneme bank.
void HorizonM5_ValidateSavedMusic(void)
{
    u16 music = gSaveBlock1Ptr->savedMusic;
    if (music == MUS_DUMMY || music == MUS_NONE || music == MUS_ROUTE118)
        return;
    if (music < START_MUS || music >= HORIZON_SONG_COUNT
     || (music >= FIRST_PHONEME_SONG && music <= LAST_PHONEME_SONG)
     || gSongTable[music].ms != 0)
        gSaveBlock1Ptr->savedMusic = MUS_DUMMY;
}

// Use the requested destination, even while the player is still on the
// departure map. Scripted and saved overrides bypass this field selection.
u16 HorizonM5_FieldMusic(u16 map, const struct MapHeader *header, bool8 night)
{
    switch (map)
    {
    case MAP_SINNOH_VALLEY_WINDWORKS_BUILDING:
        if (HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 135)) // Mars
            return night ? MUS_HORIZON_ROUTE205_NIGHT : MUS_HORIZON_ROUTE205;
        break;
    case MAP_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_1F:
    case MAP_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_2F:
    case MAP_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_3F:
    case MAP_SINNOH_TEAM_GALACTIC_ETERNA_BUILDING_4F:
        if (HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 137)) // Jupiter
            return night ? MUS_HORIZON_ETERNA_NIGHT : MUS_HORIZON_ETERNA;
        break;
    case MAP_SINNOH_GALACTIC_HQ_1F:
    case MAP_SINNOH_GALACTIC_HQ_2F:
    case MAP_SINNOH_GALACTIC_HQ_3F:
    case MAP_SINNOH_GALACTIC_HQ_4F:
    case MAP_SINNOH_GALACTIC_HQ_B1F:
    case MAP_SINNOH_GALACTIC_HQ_B2F:
    case MAP_SINNOH_GALACTIC_HQ_CONTROL_ROOM:
    case MAP_SINNOH_GALACTIC_HQ_LABORATORY:
        // The assembly hall keeps its own score, as in Platinum.
        if (HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 159)) // Release the trio
            return night ? MUS_HORIZON_VEILSTONE_NIGHT : MUS_HORIZON_VEILSTONE;
        if (map == MAP_SINNOH_GALACTIC_HQ_1F && HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 156))
            return MUS_HORIZON_GALACTIC_HQ;
        break;
    case MAP_SINNOH_LAKE_VALOR_DRAINED:
    case MAP_SINNOH_VALOR_CAVERN:
    case MAP_SINNOH_LAKE_VERITY:
    case MAP_SINNOH_LAKE_VERITY_LOW_WATER:
    case MAP_SINNOH_LAKE_ACUITY:
    case MAP_SINNOH_LAKE_ACUITY_LOW_WATER:
    {
        u8 cleared = (map == MAP_SINNOH_LAKE_VERITY || map == MAP_SINNOH_LAKE_VERITY_LOW_WATER) ? 149
                   : (map == MAP_SINNOH_LAKE_ACUITY || map == MAP_SINNOH_LAKE_ACUITY_LOW_WATER) ? 150 : 148;
        if ((map == MAP_SINNOH_LAKE_VALOR_DRAINED || HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 147))
         && !HorizonSave_GetFlag(HORIZON_REGION_SINNOH, cleared)
         && !HorizonSave_GetFlag(HORIZON_REGION_SINNOH, 159))
            return MUS_HORIZON_GALACTIC_LOBBY;
        return map == MAP_SINNOH_VALOR_CAVERN ? MUS_HORIZON_LAKE_CAVERNS : MUS_HORIZON_LAKE;
    }
    }
    if (night && header->nightMusic != MUS_NONE)
        return header->nightMusic;
    return HorizonM5_RegionalMusic(header->music);
}

// Look up generic field cues at playback time. A saved cycling override
// stays portable across maps and older saves keep their original song IDs.
u16 HorizonM5_RegionalMusic(u16 music)
{
    if (music == MUS_HORIZON_ROCKET_TAKEOVER)
        return HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_ROCKET_CLIMAX)
            ? MUS_HORIZON_GOLDENROD : music;
    if (music != MUS_SURF && music != MUS_RG_SURF && music != MUS_CYCLING && music != MUS_RG_CYCLING
     && music != MUS_VS_WILD && music != MUS_VICTORY_WILD && music != MUS_CAUGHT)
        return music;

    u16 map = CurrentMap();
    u8 region = HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map));
    if (region != HORIZON_REGION_JOHTO && region != HORIZON_REGION_SINNOH)
        return music;
    bool8 johto = region == HORIZON_REGION_JOHTO;
    switch (music)
    {
    case MUS_SURF:
    case MUS_RG_SURF:
        return johto ? MUS_HORIZON_JOHTO_SURF : MUS_HORIZON_SINNOH_SURF;
    case MUS_CYCLING:
    case MUS_RG_CYCLING:
        return johto ? MUS_HORIZON_JOHTO_CYCLING : MUS_HORIZON_SINNOH_CYCLING;
    case MUS_VS_WILD:
        return johto ? MUS_HORIZON_VS_JOHTO_WILD : MUS_HORIZON_VS_SINNOH_WILD;
    case MUS_CAUGHT:
        // Heart & Soul skips the wild victory introduction on a catch.
        // Platinum plays the full wild victory cue for both outcomes.
        return johto ? MUS_HORIZON_JOHTO_CAUGHT : MUS_HORIZON_SINNOH_VICTORY_WILD;
    default:
        return johto ? MUS_HORIZON_JOHTO_VICTORY_WILD : MUS_HORIZON_SINNOH_VICTORY_WILD;
    }
}

// Use opponent identity, even on a rematch outside the trainer's region.
bool8 HorizonM5_IsBarry(u16 id)
{
    return id == TRAINER_HORIZON_BARRY || id == TRAINER_BARRY_SURVIVAL_REMATCH
        || (id >= TRAINER_HORIZON_SINNOH_BARRY_203 && id <= TRAINER_HORIZON_SINNOH_BARRY_LEAGUE);
}

u8 HorizonM5_TrainerRegion(u16 id)
{
    if ((id >= TRAINER_FLINT_FIGHT_AREA && id <= TRAINER_BUCK_BATTLEGROUND)
     || id == TRAINER_HORIZON_BARRY || (id >= TRAINER_HORIZON_SINNOH_FIRST && id <= TRAINER_HORIZON_SINNOH_LAST))
        return HORIZON_REGION_SINNOH;
    if ((id >= TRAINER_SILVER && id <= TRAINER_LANCE)
     || (id >= TRAINER_HORIZON_JOHTO_M5_FIRST && id <= TRAINER_GIOVANNI_TOHJO))
        return HORIZON_REGION_JOHTO;
    return HORIZON_REGION_INVALID;
}

u16 HorizonM5_EncounterMusic(u16 id, u16 fallback)
{
    if (HorizonRules_IsSilver(id))
        return MUS_HORIZON_ENCOUNTER_RIVAL;
    if (HorizonM5_IsBarry(id))
        return MUS_HORIZON_ENCOUNTER_BARRY;
    u8 region = HorizonM5_TrainerRegion(id);
    if (region == HORIZON_REGION_INVALID)
        return fallback;

    const struct Trainer *trainer = GetTrainerStructFromId(id);
    bool8 female = trainer->gender == TRAINER_GENDER_FEMALE;
    if (region == HORIZON_REGION_SINNOH)
    {
        if (id == TRAINER_HORIZON_SINNOH_CYNTHIA)
            return MUS_HORIZON_ENCOUNTER_CHAMPION;
        if (id >= TRAINER_HORIZON_SINNOH_AARON && id <= TRAINER_HORIZON_SINNOH_LUCIAN)
            return MUS_HORIZON_ENCOUNTER_ELITE;
        if (trainer->trainerClass == TRAINER_CLASS_GALACTIC || trainer->trainerClass == TRAINER_CLASS_COMMANDER
         || trainer->trainerClass == TRAINER_CLASS_BOSS)
            return MUS_HORIZON_ENCOUNTER_GALACTIC;
        return female ? MUS_HORIZON_ENCOUNTER_SINNOH_GIRL : MUS_HORIZON_ENCOUNTER_SINNOH_BOY;
    }
    if (id >= TRAINER_HORIZON_ELDER_LI && id <= TRAINER_HORIZON_SAGE_JIN)
        return MUS_HORIZON_ENCOUNTER_SAGE;
    switch (trainer->trainerClass)
    {
    case TRAINER_CLASS_EXECUTIVE:
    case TRAINER_CLASS_TEAM_ROCKET_FRLG:
        return MUS_HORIZON_ENCOUNTER_ROCKET;
    case TRAINER_CLASS_PSYCHIC:
    case TRAINER_CLASS_HEX_MANIAC:
    case TRAINER_CLASS_POKEMANIAC:
        return MUS_HORIZON_ENCOUNTER_SUSPICIOUS_1;
    case TRAINER_CLASS_GUITARIST:
    case TRAINER_CLASS_DRAGON_TAMER:
    case TRAINER_CLASS_BIKER_FRLG:
        return MUS_HORIZON_ENCOUNTER_SUSPICIOUS_2;
    case TRAINER_CLASS_YOUNGSTER:
    case TRAINER_CLASS_LASS:
    case TRAINER_CLASS_SCHOOL_KID:
    case TRAINER_CLASS_BUG_CATCHER:
        return female ? MUS_HORIZON_ENCOUNTER_GIRL_1 : MUS_HORIZON_ENCOUNTER_BOY_1;
    default:
        return female ? MUS_HORIZON_ENCOUNTER_GIRL_2 : MUS_HORIZON_ENCOUNTER_BOY_2;
    }
}

u16 HorizonM5_TrainerVictoryMusic(u16 battleMusic)
{
    switch (battleMusic)
    {
    case MUS_HORIZON_VS_JOHTO_GYM:
    case MUS_HORIZON_VS_LANCE_RED:
        return MUS_HORIZON_JOHTO_VICTORY_GYM_LEADER;
    case MUS_HORIZON_VS_ROCKET:
    case MUS_HORIZON_VS_JOHTO_RIVAL:
    case MUS_HORIZON_VS_JOHTO_TRAINER:
        return MUS_HORIZON_JOHTO_VICTORY_TRAINER;
    case MUS_HORIZON_VS_SINNOH_RIVAL:
    case MUS_HORIZON_VS_SINNOH_TRAINER:
        return MUS_HORIZON_SINNOH_VICTORY_TRAINER;
    case MUS_HORIZON_VS_SINNOH_GYM:
        return MUS_HORIZON_SINNOH_VICTORY_GYM_LEADER;
    case MUS_HORIZON_VS_SINNOH_ELITE:
        return MUS_HORIZON_VICTORY_ELITE;
    case MUS_HORIZON_VS_CYNTHIA:
        return MUS_HORIZON_VICTORY_CHAMPION;
    case MUS_HORIZON_VS_CYRUS:
        return MUS_HORIZON_VICTORY_CYRUS;
    case MUS_HORIZON_VS_COMMANDER:
    case MUS_HORIZON_VS_GALACTIC:
        return MUS_HORIZON_VICTORY_GALACTIC;
    default:
        return MUS_NONE;
    }
}

// The sentinel delegates to Emerald's normal terrain and trainer handling.
u8 HorizonM5_BattleEnvironment(u16 behavior)
{
    if (gMapHeader.regionMapSectionId == MAPSEC_SINNOH_DISTORTION_WORLD)
        return BATTLE_ENVIRONMENT_DISTORTION_WORLD;
    if (gMapHeader.regionMapSectionId == MAPSEC_SINNOH_SPEAR_PILLAR)
        return BATTLE_ENVIRONMENT_SPACE;

    u16 map = CurrentMap();
    if (gMapHeader.mapType == MAP_TYPE_UNDERGROUND || gMapHeader.mapType == MAP_TYPE_INDOOR
     || map == MAP_SINNOH_SENDOFF_SPRING)
    {
        if (HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map)) == HORIZON_REGION_HOENN)
            return BATTLE_ENVIRONMENT_COUNT;
        if (MetatileBehavior_IsSurfableWaterOrUnderwater(behavior)
         || TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING))
            return BATTLE_ENVIRONMENT_WATER;
        // Some converted floors use indoor-encounter tiles for their wild tables.
        if (gMapHeader.mapType == MAP_TYPE_UNDERGROUND)
            return BATTLE_ENVIRONMENT_CAVE;
    }
    if (map == MAP_JOHTO_MT_SILVER_SUMMIT || map == MAP_JOHTO_MT_SILVER_SNOW)
        return BATTLE_ENVIRONMENT_SNOW;
    switch (map)
    {
    case MAP_SINNOH_ROUTE_216:
    case MAP_SINNOH_ROUTE_217:
    case MAP_SINNOH_SNOWPOINT_CITY:
    case MAP_SINNOH_ACUITY_LAKEFRONT:
    case MAP_SINNOH_MT_CORONET_OUTSIDE_NORTH:
    case MAP_SINNOH_MT_CORONET_OUTSIDE_SOUTH:
        return BATTLE_ENVIRONMENT_SNOW;
    }
    return BATTLE_ENVIRONMENT_COUNT;
}

// Mount only at the road-facing exits. Route 206 also has a walking
// path under the bridge, with its own gate and Wayward Cave entrances.
u8 HorizonM5_CyclingArrival(void)
{
    u16 map = CurrentMap();
    s8 warp = gSaveBlock1Ptr->location.warpId;
    if (map == MAP_ROUTE16_NORTH_ENTRANCE_1F || map == MAP_ROUTE18_EAST_ENTRANCE_1F
     || map == MAP_SINNOH_ROUTE_206_CYCLING_ROAD_NORTH_GATE || map == MAP_SINNOH_ROUTE_206_CYCLING_ROAD_SOUTH_GATE)
    {
        FlagClear(FLAG_SYS_CYCLING_ROAD);
        return PLAYER_AVATAR_FLAG_ON_FOOT;
    }
    if ((map == MAP_ROUTE16 && warp == 3) || (map == MAP_ROUTE18 && warp == 0)
     || (map == MAP_SINNOH_ROUTE_206 && warp >= 0 && warp <= 2) || map == MAP_ROUTE17)
    {
        u16 bikes = HorizonM5_BikeOwnership();
        if (bikes)
        {
            FlagSet(FLAG_SYS_CYCLING_ROAD);
            return bikes & 1 ? PLAYER_AVATAR_FLAG_MACH_BIKE : PLAYER_AVATAR_FLAG_ACRO_BIKE;
        }
    }
    return 0;
}

// Zero means uninitialized. Store one-based indices so every can is eligible.
u16 HorizonM5_CheckCan(void)
{
    u16 can = gSpecialVar_0x8004;
    if (HorizonSave_HasBadge(HORIZON_REGION_KANTO, 2))
        HorizonSave_SetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SURGE_SWITCH, TRUE);
    if (HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SURGE_SWITCH))
        return 4;
    if (can < 1 || can > 15)
        return 0;
    u16 first = VarGet(VAR_TEMP_C), next = VarGet(VAR_TEMP_D);
    if (next)
    {
        VarSet(VAR_TEMP_C, 0);
        VarSet(VAR_TEMP_D, 0);
        return can == next ? 2 : 3;
    }
    if (!first)
    {
        first = 1 + Random() % 15;
        VarSet(VAR_TEMP_C, first);
    }
    if (can != first)
        return 0;
    u8 neighbors[4], count = 0;
    if (first > 5) neighbors[count++] = first - 5;
    if (first <= 10) neighbors[count++] = first + 5;
    if (first % 5 != 1) neighbors[count++] = first - 1;
    if (first % 5 != 0) neighbors[count++] = first + 1;
    VarSet(VAR_TEMP_D, neighbors[Random() % count]);
    return 1;
}

bool8 HorizonM5_HasBasementKey(void)
{
    return FlagGet(HZ_BASEMENT_KEY) || HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_ROCKET_CLIMAX);
}

// A boulder can reach a different hole from the nearest one. The removed
// object's own flag and the landing site's flag have independent owners.
bool8 HorizonM5_DropIceBoulder(struct ObjectEvent *object)
{
    if (CurrentMap() != MAP_JOHTO_ICE_PATH_B1F)
        return FALSE;
    for (u8 i = 0; i < 4; i++)
    {
        const struct WarpEvent *hole = &gMapHeader.events->warps[4 + i];
        s16 x = object->currentCoords.x, y = object->currentCoords.y;
        if (x != hole->x + MAP_OFFSET || y != hole->y + MAP_OFFSET)
            continue;
        FlagSet(HZ_ICE_DROP + i);
        PlaySE(SE_FALL);
        RemoveObjectEventByLocalIdAndMap(object->localId, object->mapNum, object->mapGroup);
        MapGridSetMetatileEntryAt(x, y, 0x3281);
        DrawWholeMapView();
        return TRUE;
    }
    return FALSE;
}

u16 HorizonM5_ExchangeBike(void)
{
    u16 bikes = HorizonM5_BikeOwnership();
    if (bikes == 3)
        return TRUE;
    enum Item old = bikes == 1 ? ITEM_MACH_BIKE : ITEM_ACRO_BIKE;
    enum Item next = bikes == 1 ? ITEM_ACRO_BIKE : ITEM_MACH_BIKE;
    if (bikes && !RemoveBagItem(old, 1))
        return FALSE;
    if (!AddBagItem(next, 1))
    {
        if (bikes)
            AddBagItem(old, 1);
        return FALSE;
    }
    if (bikes)
    {
        SwapRegisteredBike();
        IncrementGameStat(GAME_STAT_TRADED_BIKES);
    }
    FlagSet(FLAG_RECEIVED_BIKE);
    return TRUE;
}

bool8 HorizonM5_CanDeposit(u16 item)
{
    // Keep field moves, travel passes and live quest objects on the player.
    if (item >= ITEM_TM01 && item <= ITEM_TM100)
        return TRUE;
    if (gSaveBlock1Ptr->registeredItem == item)
        return FALSE;
    switch (item)
    {
    case ITEM_OLD_ROD:
    case ITEM_GOOD_ROD:
    case ITEM_SUPER_ROD:
    case ITEM_ITEMFINDER:
    case ITEM_WAILMER_PAIL:
    case ITEM_POWDER_JAR:
    case ITEM_COIN_CASE:
    case ITEM_POKEBLOCK_CASE:
        return TRUE;
    }
    return FALSE;
}

u16 HorizonM5_IsFieldActionOnly(void)
{
    // Std_ObtainItem saves the requested item and additem result here before
    // the pocket script reuses the item variable. A failed gift must stay retryable.
    u16 item = gSpecialVar_0x8006;
    return gSpecialVar_0x8007 == TRUE && item >= ITEM_HM01 && item <= ITEM_HM08
        && !CheckBagHasItem(item, 1);
}

static void RetireKey(u16 item)
{
    if (CheckBagHasItem(item, 1))
        RemoveBagItem(item, 1);
}

void HorizonM5_RetireKeys(void)
{
    // Each gate below permanently switches to checking the story receipt.
    // Include old saves which have already passed the corresponding scene.
    static const struct { u8 region, flag; u16 item; } keys[] =
    {
        {HORIZON_REGION_SINNOH, 135, ITEM_HORIZON_SINNOH_WORKS_KEY},
        {HORIZON_REGION_SINNOH, 142, ITEM_HORIZON_SINNOH_SECRET_POTION},
        {HORIZON_REGION_SINNOH, 146, ITEM_HORIZON_SINNOH_OLD_CHARM},
        {HORIZON_REGION_SINNOH, 156, ITEM_HORIZON_SINNOH_STORAGE_KEY},
        {HORIZON_REGION_SINNOH, 157, ITEM_HORIZON_SINNOH_GALACTIC_KEY},
        {HORIZON_REGION_KANTO, HORIZON_KANTO_HIDEOUT, ITEM_LIFT_KEY},
        {HORIZON_REGION_KANTO, HORIZON_KANTO_SILPH, ITEM_CARD_KEY},
    };
    for (u8 i = 0; i < ARRAY_COUNT(keys); i++)
        if (HorizonSave_GetFlag(keys[i].region, keys[i].flag))
            RetireKey(keys[i].item);
    if (VarGet(VAR_NEW_MAUVILLE_STATE))
        RetireKey(ITEM_BASEMENT_KEY);
}

void HorizonM5_MigrateHoennEncounters(void)
{
    static const struct { u16 defeated, hidden, dex; } statics[] =
    {
        {FLAG_DEFEATED_RAYQUAZA, FLAG_HIDE_SKY_PILLAR_TOP_RAYQUAZA_STILL, NATIONAL_DEX_RAYQUAZA},
        {FLAG_DEFEATED_KYOGRE, FLAG_HIDE_MARINE_CAVE_KYOGRE, NATIONAL_DEX_KYOGRE},
        {FLAG_DEFEATED_GROUDON, FLAG_HIDE_TERRA_CAVE_GROUDON, NATIONAL_DEX_GROUDON},
        {FLAG_DEFEATED_REGIROCK, FLAG_HIDE_REGIROCK, NATIONAL_DEX_REGIROCK},
        {FLAG_DEFEATED_REGICE, FLAG_HIDE_REGICE, NATIONAL_DEX_REGICE},
        {FLAG_DEFEATED_REGISTEEL, FLAG_HIDE_REGISTEEL, NATIONAL_DEX_REGISTEEL},
    };
    if (HorizonSave_GetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_HOENN_RETRIES))
        return;
    bool8 repaired = FALSE;
    for (u8 i = 0; i < ARRAY_COUNT(statics); i++)
    {
        if (FlagGet(statics[i].defeated) && !GetSetPokedexFlag(statics[i].dex, FLAG_GET_CAUGHT))
        {
            FlagClear(statics[i].defeated);
            FlagClear(statics[i].hidden);
            repaired = TRUE;
        }
    }
    struct Roamer *roamer = &gSaveBlock1Ptr->roamer[0];
    if (FlagGet(FLAG_LATIOS_OR_LATIAS_ROAMING) && !roamer->active)
    {
        enum Species species = roamer->species;
        if (species != SPECIES_LATIAS && species != SPECIES_LATIOS)
            species = VarGet(VAR_ROAMER_POKEMON) ? SPECIES_LATIOS : SPECIES_LATIAS;
        if (!GetSetPokedexFlag(SpeciesToNationalPokedexNum(species), FLAG_GET_CAUGHT))
        {
            if (roamer->species == species)
            {
                struct Pokemon mon;
                roamer->level = HorizonM5_HoennRoamerLevel();
                CreateMonWithIVsPersonality(&mon, species, roamer->level, roamer->ivs, roamer->personality);
                HorizonM5_RestoreKnockedOutRoamer(0, &mon);
                MoveAllRoamersToOtherLocationSets();
                repaired = TRUE;
            }
            else if (TryAddRoamer(species, HorizonM5_HoennRoamerLevel()))
                repaired = TRUE;
        }
    }
    // An unaffected legacy save must keep its exact HZSV contents and CRC.
    if (repaired)
    {
        HorizonSave_SetFlag(HORIZON_REGION_HOENN, HORIZON_M5_FLAG_HOENN_RETRIES, TRUE);
        HorizonSave_PrepareForCommit();
    }
}

static const struct MapHeader *CheckedMapHeader(u8 group, u8 number)
{
    // mapjson leaves NULL slots for the retired FRLG maps.
    if (group >= MAP_GROUPS_COUNT || number >= MAP_GROUP_COUNT[group])
        return NULL;
    return Overworld_GetMapHeaderByGroupAndId(group, number);
}

bool8 HorizonM5_MapExists(u8 group, u8 number)
{
    return CheckedMapHeader(group, number) != NULL;
}

// Only these live maps can save a non-default layout. The two old Sandgem
// floors are remapped on Continue. All other entries come from setmaplayoutindex.
// The linked table also supplies the browser inspectors via gba_m182_verify.py.
static const struct { u16 map, layout; } sContinueLayoutOverrides[] =
{
    {MAP_SOOTOPOLIS_CITY, LAYOUT_SOOTOPOLIS_CITY_LEGENDS_BATTLE},
    {MAP_ROUTE111, LAYOUT_ROUTE111_NO_MIRAGE_TOWER},
    {MAP_ROUTE130, LAYOUT_ROUTE130_MIRAGE_ISLAND},
    {MAP_ROUTE131, LAYOUT_ROUTE131_SKY_PILLAR},
    {MAP_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB, LAYOUT_LITTLEROOT_TOWN_PROFESSOR_BIRCHS_LAB_WITH_TABLE},
    {MAP_SOOTOPOLIS_CITY_MYSTERY_EVENTS_HOUSE_1F, LAYOUT_SOOTOPOLIS_CITY_MYSTERY_EVENTS_HOUSE_1F_STAIRS_UNBLOCKED},
    {MAP_SHOAL_CAVE_LOW_TIDE_ENTRANCE_ROOM, LAYOUT_SHOAL_CAVE_HIGH_TIDE_ENTRANCE_ROOM},
    {MAP_SHOAL_CAVE_LOW_TIDE_INNER_ROOM, LAYOUT_SHOAL_CAVE_HIGH_TIDE_INNER_ROOM},
    {MAP_SKY_PILLAR_1F, LAYOUT_SKY_PILLAR_1F_CLEAN},
    {MAP_SKY_PILLAR_2F, LAYOUT_SKY_PILLAR_2F_CLEAN},
    {MAP_SKY_PILLAR_3F, LAYOUT_SKY_PILLAR_3F_CLEAN},
    {MAP_SKY_PILLAR_4F, LAYOUT_SKY_PILLAR_4F_CLEAN},
    {MAP_SKY_PILLAR_5F, LAYOUT_SKY_PILLAR_5F_CLEAN},
    {MAP_SKY_PILLAR_TOP, LAYOUT_SKY_PILLAR_TOP_CLEAN},
    {MAP_SEAFOAM_ISLANDS_B3F, LAYOUT_SEAFOAM_ISLANDS_B3F_CURRENT_STOPPED},
    {MAP_SEAFOAM_ISLANDS_B4F, LAYOUT_SEAFOAM_ISLANDS_B4F_CURRENT_STOPPED},
    {MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F, LAYOUT_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F},
    {MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F, LAYOUT_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_2F},
};

static const struct MapLayout *ContinueLayout(u16 id)
{
    return id && id <= HORIZON_M5_LAYOUT_COUNT ? GetMapLayout(id) : NULL;
}

static bool8 InsideLayout(const struct MapLayout *layout, struct Coords16 pos)
{
    return pos.x >= 0 && pos.y >= 0 && pos.x < layout->width && pos.y < layout->height;
}

// These maps reused their layout IDs when they shrank. Accept only the
// retired pier and walkable portions of the old 16x16 Pallet house floors
// outside the new walls. The two Sandgem floors have distinct layout IDs
// and are validated against their original 20x20 layouts instead.
static bool8 LegacyPalletLanding(u16 map, struct Coords16 *pos)
{
    s16 x = pos->x, y = pos->y;
    if (map == MAP_PALLET_TOWN && (x == 10 || x == 11) && y >= 20 && y <= 24)
        *pos = (struct Coords16){6, 15};
    else if (x < 1 || x > 14 || y < 3 || y > 12)
        return FALSE;
    else if (map == MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_1F)
        *pos = (struct Coords16){5, 7};
    else if (map == MAP_KANTO_PALLET_TOWN_HORIZON_HOUSE_2F
          && !(y == 4 && x == 14) && !(y == 9 && (x == 7 || x == 8)))
        *pos = (struct Coords16){HORIZON_M5_PALLET_BEDROOM_X, HORIZON_M5_PALLET_BEDROOM_Y};
    else
        return FALSE;
    return TRUE;
}

// The selector operates on a copy. Apply the same repair only to the
// winning slot, before the saved map view or live object grid is loaded.
bool8 HorizonM5_RepairPalletPosition(void)
{
    struct SaveBlock1 *save = gSaveBlock1Ptr;
    const struct MapLayout *layout = ContinueLayout(save->mapLayoutId);
    return layout && !InsideLayout(layout, save->pos)
        && LegacyPalletLanding(CurrentMap(), &save->pos);
}

static bool8 ValidSecondaryWarp(const u8 *chunk, size_t offset)
{
    struct WarpData warp;
    bool8 escape = offset == offsetof(struct SaveBlock1, escapeWarp);
    bool8 recovery = escape || offset == offsetof(struct SaveBlock1, lastHealLocation);
    memcpy(&warp, chunk + offset, sizeof(warp));
    // New games leave unused fields zeroed. Erased heal and escape targets
    // have an existing repair path. Continue and dynamic warps do not.
    if (!warp.mapGroup && !warp.mapNum && !warp.warpId && !warp.x && !warp.y)
        return TRUE;
    if (recovery && warp.mapGroup == -1 && warp.mapNum == -1 && warp.warpId == WARP_ID_NONE
     && warp.x == -1 && warp.y == -1)
        return TRUE;
    // Preserve the exact old heal points migrated by SyncSinnohMapObjects
    // and RepairEscapeWarp. Neither is safe as a direct warp destination.
    if (offset == offsetof(struct SaveBlock1, lastHealLocation) && warp.warpId == WARP_ID_NONE)
    {
        u16 map = HorizonWorld_PackMapId(warp.mapGroup, warp.mapNum);
        if ((map == MAP_SINNOH_SANDGEM_TOWN_POKEMON_CENTER_1F && warp.x == 8 && warp.y == 9)
         || (map == MAP_INDIGO_PLATEAU_EXTERIOR && warp.x == 11 && warp.y == 7))
            return TRUE;
    }
    const struct MapHeader *header = CheckedMapHeader(warp.mapGroup, warp.mapNum);
    if (!header || !header->mapLayout)
        return FALSE;
    if (warp.warpId != WARP_ID_NONE)
    {
        if (recovery || warp.warpId < 0 || !header->events || !header->events->warps
         || warp.warpId >= header->events->warpCount)
            return FALSE;
        // SetPlayerCoordsFromWarp uses the indexed event directly. Some
        // dormant Hoenn events have real indices but lie outside the layout.
        const struct WarpEvent *event = &header->events->warps[warp.warpId];
        warp.x = event->x;
        warp.y = event->y;
    }
    // Older releases stored sign-extended byte coordinates in escapeWarp.
    if (escape && warp.x >= -128 && warp.x < 0)
        warp.x = (u8)warp.x;
    if (escape && warp.y >= -128 && warp.y < 0)
        warp.y = (u8)warp.y;
    return warp.x >= 0 && warp.y >= 0
        && warp.x < header->mapLayout->width && warp.y < header->mapLayout->height;
}

bool8 HorizonM5_ValidPlayer(const u8 *chunk)
{
    _Static_assert(offsetof(struct SaveBlock2, playerName) == 0
                && sizeof(gSaveBlock2Ptr->playerName) == 8
                && offsetof(struct SaveBlock2, playerGender) == 8, "Continue player ABI");

    for (u32 i = 0; i < sizeof(gSaveBlock2Ptr->playerName); i++)
    {
        u8 ch = chunk[i];
        if (ch == EOS)
            return i != 0 && chunk[offsetof(struct SaveBlock2, playerGender)] < GENDER_COUNT;
        if (ch >= CHAR_DYNAMIC)
            return FALSE;
    }
    return FALSE;
}

void HorizonM5_CopyPlayerName(u8 *dest)
{
    u32 i;
    for (i = 0; i < PLAYER_NAME_LENGTH && gSaveBlock2Ptr->playerName[i] != EOS; i++)
        dest[i] = gSaveBlock2Ptr->playerName[i];
    dest[i] = EOS;
}

// Check only offsets in the first authenticated SaveBlock1 sector. Never
// install a candidate in live state before both slots have been evaluated.
// Keep a callable copy of the exact release predicate for the optional
// linked ARM sweep in gba_m182_verify.py.
__attribute__((noipa)) bool8 HorizonM5_ValidContinue(const u8 *chunk)
{
    const u8 *location = chunk + offsetof(struct SaveBlock1, location);
    const u8 *bytes = chunk + offsetof(struct SaveBlock1, mapLayoutId);
    u16 layout = bytes[0] | (bytes[1] << 8);
    u8 group = location[offsetof(struct WarpData, mapGroup)];
    u8 number = location[offsetof(struct WarpData, mapNum)];
    const struct MapHeader *header = CheckedMapHeader(group, number);
    const struct MapLayout *selected = ContinueLayout(layout);
    struct Coords16 pos;
    u16 map = HorizonWorld_PackMapId(group, number);

    _Static_assert(offsetof(struct SaveBlock1, pos.x) == 0 && offsetof(struct SaveBlock1, pos.y) == 2
                && sizeof(struct Coords16) == 4 && offsetof(struct SaveBlock1, location) == 4
                && offsetof(struct SaveBlock1, continueGameWarp) == 0x0C
                && offsetof(struct SaveBlock1, dynamicWarp) == 0x14
                && offsetof(struct SaveBlock1, lastHealLocation) == 0x1C
                && offsetof(struct SaveBlock1, escapeWarp) == 0x24
                && sizeof(struct WarpData) == 8 && offsetof(struct WarpData, warpId) == 2
                && offsetof(struct WarpData, x) == 4 && offsetof(struct WarpData, y) == 6
                && sizeof(struct WarpEvent) == 8 && offsetof(struct WarpEvent, x) == 0
                && offsetof(struct WarpEvent, y) == 2
                && offsetof(struct SaveBlock1, savedMusic) == 0x2C
                && offsetof(struct SaveBlock1, mapLayoutId) == 0x32
                && offsetof(struct SaveBlock1, mapView) == 0x34
                && offsetof(struct SaveBlock1, playerPartyCount) == 0x234, "Continue inspector ABI");
    if (chunk[offsetof(struct SaveBlock1, playerPartyCount)] > PARTY_SIZE
     || !selected || !header || !header->mapLayout)
        return FALSE;
    if (layout != header->mapLayoutId)
    {
        u32 i;
        for (i = 0; i < ARRAY_COUNT(sContinueLayoutOverrides); i++)
            if (map == sContinueLayoutOverrides[i].map && layout == sContinueLayoutOverrides[i].layout)
                break;
        if (i == ARRAY_COUNT(sContinueLayoutOverrides))
            return FALSE;
    }
    memcpy(&pos, chunk + offsetof(struct SaveBlock1, pos), sizeof(pos));
    if ((!InsideLayout(selected, pos) && !LegacyPalletLanding(map, &pos))
     || !ValidSecondaryWarp(chunk, offsetof(struct SaveBlock1, continueGameWarp))
     || !ValidSecondaryWarp(chunk, offsetof(struct SaveBlock1, dynamicWarp))
     || !ValidSecondaryWarp(chunk, offsetof(struct SaveBlock1, lastHealLocation))
     || !ValidSecondaryWarp(chunk, offsetof(struct SaveBlock1, escapeWarp)))
        return FALSE;
    return TRUE;
}

static bool8 EscapeTile(const struct MapHeader *header, s16 x, s16 y, u8 elevation, bool8 live)
{
    const struct MapLayout *layout = header->mapLayout;
    if (x < 0 || y < 0 || x >= layout->width || y >= layout->height)
        return FALSE;
    u16 block = layout->map[y * layout->width + x];
    if (block == MAPGRID_UNDEFINED || UNPACK_COLLISION(block)
     || !AreElevationsCompatible(elevation, UNPACK_ELEVATION(block)))
        return FALSE;
    u16 tile = UNPACK_METATILE(block);
    u16 primary = GetNumMetatilesInPrimary(layout);
    const struct Tileset *bank = tile < primary ? layout->primaryTileset : layout->secondaryTileset;
    if (tile >= primary)
        tile -= primary;
    u32 attrs = layout->isFrlg ? ((const u32 *)bank->metatileAttributes)[tile]
                               : ((const u16 *)bank->metatileAttributes)[tile];
    u8 behavior = ExtractMetatileAttribute(attrs, METATILE_ATTRIBUTE_BEHAVIOR, layout->isFrlg);
    if (MetatileBehavior_IsSurfableWaterOrUnderwater(behavior) || UNPACK_ELEVATION(block) == ELEVATION_SURF)
        return FALSE;
    const struct MapEvents *events = header->events;
    for (u8 i = 0; i < events->warpCount; i++)
        if (events->warps[i].x == x && events->warps[i].y == y)
            return FALSE;
    for (u8 i = 0; i < events->objectEventCount; i++)
    {
        const struct ObjectEventTemplate *obj = &events->objectEvents[i];
        if (obj->x == x && obj->y == y && (!obj->flagId || !FlagGet(obj->flagId)))
            return FALSE;
    }
    if (live)
    {
        u8 id = GetObjectEventIdByXY(x + MAP_OFFSET, y + MAP_OFFSET);
        if (id != OBJECT_EVENTS_COUNT && !gObjectEvents[id].isPlayer && gObjectEvents[id].localId != OBJ_EVENT_ID_FOLLOWER)
            return FALSE;
    }
    return TRUE;
}

void HorizonM5_SetEscapeApproach(s16 x, s16 y, u8 behavior)
{
    static const s8 approaches[][2] = {{0, 1}, {0, -1}, {-1, 0}, {1, 0}};
    u8 first = behavior == MB_SOUTH_ARROW_WARP ? 1 : behavior == MB_EAST_ARROW_WARP ? 2
             : behavior == MB_WEST_ARROW_WARP ? 3 : 0;
    u8 elevation = MapGridGetElevationAt(x, y);
    const struct WarpData *here = &gSaveBlock1Ptr->location;
    for (u8 i = 0; i < ARRAY_COUNT(approaches); i++)
    {
        u8 dir = (first + i) % ARRAY_COUNT(approaches);
        s16 ax = x - MAP_OFFSET + approaches[dir][0];
        s16 ay = y - MAP_OFFSET + approaches[dir][1];
        if (EscapeTile(&gMapHeader, ax, ay, elevation, TRUE))
        {
            SetEscapeWarp(here->mapGroup, here->mapNum, WARP_ID_NONE, ax, ay);
            return;
        }
    }
    // A water-only Hoenn entrance still needs its native Surf/Dive exit.
    if (GetCurrentMapType() == MAP_TYPE_UNDERWATER || TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING))
        SetEscapeWarp(here->mapGroup, here->mapNum, WARP_ID_NONE, x - MAP_OFFSET, y - MAP_OFFSET + 1);
    else
        gSaveBlock1Ptr->escapeWarp = gSaveBlock1Ptr->lastHealLocation;
}

bool8 HorizonM5_CanFlyToSilver(void)
{
    return HorizonKanto_CanEnterMtSilver();
}

void HorizonM5_DiscoverFlyLocations(bool8 continuing)
{
    static const struct
    {
        u16 outside, flag;
        u8 center, fly, region;
    } sites[] =
    {
#include "horizon_m161_sites.h"
    };
    u32 heal = continuing ? GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation) : 0;
    for (u32 i = 0; i < ARRAY_COUNT(sites); i++)
    {
        const struct HealLocation *center = GetHealLocation(sites[i].center);
        bool8 here = CurrentMap() == sites[i].outside;
        // The shared League exterior also contains the approach south of Victory Road.
        if (here && CurrentMap() == MAP_SINNOH_POKEMON_LEAGUE)
            here = gSaveBlock1Ptr->pos.y >= 0 && gSaveBlock1Ptr->pos.y <= 47;
        u8 saved = continuing ? HorizonSave_GetHealLocation(sites[i].region) : 0;
        if (here || CurrentMap() == HorizonWorld_PackMapId(center->mapGroup, center->mapNum)
         || heal == sites[i].center || saved == sites[i].center || heal == sites[i].fly || saved == sites[i].fly)
            FlagSet(sites[i].flag);
    }
}

// Only deliberate title edits carry over to New Game. Never inherit a loaded
// career's other settings or its Exp. Share unlock.
struct TitleCareerOptions
{
    u8 difficulty;
    bool8 followerHidden;
    bool8 difficultySet;
    bool8 followerSet;
};

static EWRAM_DATA struct TitleCareerOptions sTitleCareerOptions;

static bool8 IsTitleOptions(void)
{
    return gMain.savedCallback == CB2_ReinitMainMenu || gMain.savedCallback == CB2_InitMainMenu;
}

bool8 HorizonM5_CanOpenCareerOptions(void)
{
    return gMain.savedCallback == CB2_ReturnToFieldWithOpenMenu || IsTitleOptions();
}

static bool8 HasOptionCareer(void)
{
    // TryLoadSaveSlot validates HZSV for both Continue statuses, including
    // recovery from a damaged slot. A fresh field game may still report EMPTY.
    return gMain.savedCallback == CB2_ReturnToFieldWithOpenMenu
        || (IsTitleOptions() && (gSaveFileStatus == SAVE_STATUS_OK || gSaveFileStatus == SAVE_STATUS_ERROR));
}

u8 HorizonM5_GetOptionDifficulty(void)
{
    return HasOptionCareer() ? HorizonSave_GetDifficulty() : sTitleCareerOptions.difficulty;
}

void HorizonM5_SetOptionDifficulty(u8 mode)
{
    if (mode > HORIZON_DIFFICULTY_EXPERT)
        return;
    if (HasOptionCareer())
        HorizonSave_SetDifficulty(mode);
    if (IsTitleOptions())
    {
        sTitleCareerOptions.difficulty = mode;
        sTitleCareerOptions.difficultySet = TRUE;
    }
}

bool8 HorizonM5_CanToggleOptionExpShare(void)
{
    return HasOptionCareer() && HorizonRules_HasExpShare();
}

bool8 HorizonM5_GetOptionExpShare(void)
{
    return HorizonM5_CanToggleOptionExpShare() && HorizonSave_GetExpShareEnabled();
}

void HorizonM5_SetOptionExpShare(bool8 enabled)
{
    if (HorizonM5_CanToggleOptionExpShare())
        HorizonSave_SetExpShareEnabled(enabled);
}

bool8 HorizonM5_GetOptionFollowerHidden(void)
{
    return HasOptionCareer() ? HorizonSave_GetFollowerHidden() : sTitleCareerOptions.followerHidden;
}

void HorizonM5_SetOptionFollowerHidden(bool8 hidden)
{
    if (HasOptionCareer())
        HorizonSave_SetFollowerHidden(hidden);
    if (IsTitleOptions())
    {
        sTitleCareerOptions.followerHidden = hidden;
        sTitleCareerOptions.followerSet = TRUE;
    }
}

void HorizonM5_ResetTitleCareerOptions(void)
{
    sTitleCareerOptions = (struct TitleCareerOptions){.difficulty = HORIZON_DIFFICULTY_NORMAL};
}

void HorizonM5_ApplyTitleCareerOptions(void)
{
    if (sTitleCareerOptions.difficultySet)
        HorizonSave_SetDifficulty(sTitleCareerOptions.difficulty);
    if (sTitleCareerOptions.followerSet)
        HorizonSave_SetFollowerHidden(sTitleCareerOptions.followerHidden);
    HorizonM5_ResetTitleCareerOptions();
}

void HorizonM5_ResumeCareer(void)
{
    HorizonM5_ResetTitleCareerOptions();
    HorizonM5_ValidateSavedMusic();
    // Older releases stored level zero on floors that now need Flash.
    if (gMapHeader.cave && !gSaveBlock1Ptr->flashLevel)
        SetDefaultFlashLevel();
    if (!FlagGet(FLAG_SYS_CLOCK_SET))
        InitTimeBasedEvents();
    // Oak completes the prologue on delivery. Only unmarked legacy careers
    // qualify for repair, even if a new trainer skips the handoff for years.
    u8 home = HorizonSave_GetStartRegion();
    if (!VarGet(VAR_HORIZON_SHOES_HANDOFF) && !FlagGet(FLAG_SYS_B_DASH)
     && (HorizonSave_GetFlag(home, HORIZON_ENTRY_STARTER)
      || HorizonSave_GetFlag(home, HORIZON_ENTRY_PROLOGUE) || HorizonSave_GetTotalBadges()))
        FlagSet(FLAG_SYS_B_DASH);
    HorizonM5_DiscoverFlyLocations(TRUE);
    HorizonM5_RepairEscapeWarp();
    // Discovery and recovery can both change HZSV. Leave the live record
    // valid for consumers immediately after Continue, without writing Flash.
    HorizonSave_PrepareForCommit();
}

bool8 HorizonM5_ValidRecovery(u32 id)
{
    const struct HealLocation *loc = GetHealLocation(id);
    if (!loc || !HorizonM5_MapExists(loc->mapGroup, loc->mapNum))
        return FALSE;
    const struct MapLayout *layout = Overworld_GetMapHeaderByGroupAndId(loc->mapGroup, loc->mapNum)->mapLayout;
    return layout && layout->map && loc->x < layout->width && loc->y < layout->height
        && (HorizonM3_IsRecoveryHouse(id) || HorizonM5_ValidHealer(id));
}

void HorizonM5_RepairEscapeWarp(void)
{
    struct WarpData *warp = &gSaveBlock1Ptr->escapeWarp;
    struct WarpData *heal = &gSaveBlock1Ptr->lastHealLocation;
    if (HorizonWorld_PackMapId(heal->mapGroup, heal->mapNum) == MAP_INDIGO_PLATEAU_EXTERIOR)
        SetLastHealLocationWarp(HEAL_LOCATION_KANTO_VIRIDIAN_CITY);
    else if (heal->warpId != WARP_ID_NONE || !HorizonM5_ValidRecovery(GetHealLocationIndexByWarpData(heal)))
    {
        u8 region = HorizonWorld_GetRegionForMap(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum);
        HorizonM3_RestoreRegionHeal(region < HORIZON_REGION_COUNT ? region : HorizonSave_GetStartRegion());
    }
    u16 map = HorizonWorld_PackMapId(warp->mapGroup, warp->mapNum);
    bool8 mountain = gMapHeader.regionMapSectionId == MAPSEC_JOHTO_MT_SILVER && gMapHeader.allowEscaping;
    if (warp->warpId == WARP_ID_NONE && HorizonM5_MapExists(warp->mapGroup, warp->mapNum))
    {
        const struct MapHeader *header = Overworld_GetMapHeaderByGroupAndId(warp->mapGroup, warp->mapNum);
        // Old SetWarpData sign-extended both axes. Restore the original
        // byte only if it resolves to an actual in-bounds approach.
        s16 x = warp->x < 0 ? (u8)warp->x : warp->x;
        s16 y = warp->y < 0 ? (u8)warp->y : warp->y;
        if (header->mapLayout && header->mapLayout->map && header->events
         && (!mountain || header->regionMapSectionId == MAPSEC_JOHTO_MT_SILVER)
         && x < header->mapLayout->width && y < header->mapLayout->height)
        {
            // Some native Hoenn scripts deliberately return to water.
            if ((map < MAP_PALLET_TOWN && !UNPACK_COLLISION(header->mapLayout->map[y * header->mapLayout->width + x]))
             || EscapeTile(header, x, y, ELEVATION_TRANSITION, FALSE))
            {
                warp->x = x;
                warp->y = y;
                return;
            }
            // Legacy south-arrow exits stored one tile south of the warp.
            for (u8 i = 0; i < header->events->warpCount; i++)
            {
                const struct WarpEvent *event = &header->events->warps[i];
                if (event->x == x && event->y == y - 1 && EscapeTile(header, x, y - 2, event->elevation, FALSE))
                {
                    SetEscapeWarp(warp->mapGroup, warp->mapNum, WARP_ID_NONE, x, y - 2);
                    return;
                }
            }
        }
    }
    if (mountain)
        SetEscapeWarp(MAP_GROUP(MAP_JOHTO_MT_SILVER_OUTSIDE), MAP_NUM(MAP_JOHTO_MT_SILVER_OUTSIDE), WARP_ID_NONE, 17, 8);
    else
        *warp = *heal;
}

bool8 HorizonM5_IsStadiumMap(u8 group, u8 number)
{
    return group == HORIZON_M5_STADIUM_GROUP && number <= HORIZON_M5_PLAZA_MAP_NUM;
}

bool8 HorizonM5_BlocksStadiumEntry(u16 destination)
{
    u8 room = MAP_NUM(destination);
    u16 state = HorizonM5_GetBracketState();

    if (!HorizonM5_HasAllQualifications())
        return TRUE;
    if (room == 0 || room == HORIZON_M5_PLAZA_MAP_NUM)
        return FALSE;
    if (room == HORIZON_M5_HALL_PENDING)
        return state != HORIZON_M5_HALL_PENDING;
    return state < room;
}

static bool8 MatchesArrivalWarp(u16 source, s16 x, s16 y)
{
    const struct WarpData *location = &gSaveBlock1Ptr->location;
    const struct WarpEvent *warp;

    if (location->warpId < 0 || location->warpId >= gMapHeader.events->warpCount)
        return FALSE;
    warp = &gMapHeader.events->warps[location->warpId];
    return gLastUsedWarp.mapGroup == MAP_GROUP(source) && gLastUsedWarp.mapNum == MAP_NUM(source)
        && warp->x == x && warp->y == y;
}

static bool8 ArrivedFromWarp(u16 source, s16 x, s16 y)
{
    return gSaveBlock1Ptr->pos.x == x && gSaveBlock1Ptr->pos.y == y
        && MatchesArrivalWarp(source, x, y);
}

u8 HorizonM5_WarpArrivalDirection(void)
{
    const struct WarpData *location = &gSaveBlock1Ptr->location;
    u16 map = CurrentMap();

    switch (map)
    {
    case MAP_SSANNE_EXTERIOR:
        if (ArrivedFromWarp(MAP_SSANNE_1F_CORRIDOR, 32, 14)
            || ArrivedFromWarp(MAP_SSANNE_1F_CORRIDOR, 33, 14))
            return DIR_NORTH;
        break;
    case MAP_SINNOH_CANALAVE_CITY:
        if (gSaveBlock1Ptr->pos.x == 11 && gSaveBlock1Ptr->pos.y == 47
            && MatchesArrivalWarp(MAP_SINNOH_CANALAVE_HARBOR, 11, 46))
            return DIR_WEST;
        break;
    case MAP_SINNOH_CANALAVE_HARBOR:
        if (gSaveBlock1Ptr->pos.x == 10 && gSaveBlock1Ptr->pos.y == 5
            && MatchesArrivalWarp(MAP_SINNOH_CANALAVE_CITY, 10, 4))
            return DIR_EAST;
        break;
    case MAP_HORIZON_WORLD_STADIUM_PLAZA:
        if (location->warpId == WARP_ID_NONE && location->x == PLAZA_PIER_X && location->y == PLAZA_PIER_Y)
            return DIR_NORTH;
        break;
    case MAP_HORIZON_WORLD_STADIUM_LOBBY:
        if (location->warpId == LOBBY_ENTRANCE_WARP
            && gLastUsedWarp.mapGroup == HORIZON_M5_STADIUM_GROUP
            && gLastUsedWarp.mapNum == HORIZON_M5_PLAZA_MAP_NUM)
            return DIR_NORTH;
        break;
    // Both floors have a single west-facing walk-off from the stair.
#define CENTER_STAIRS(town) \
    case MAP_JOHTO_##town##_POKEMON_CENTER_1F: \
        return ArrivedFromWarp(MAP_JOHTO_##town##_POKEMON_CENTER_2F, 14, 17) ? DIR_WEST : DIR_NONE; \
    case MAP_JOHTO_##town##_POKEMON_CENTER_2F: \
        return ArrivedFromWarp(MAP_JOHTO_##town##_POKEMON_CENTER_1F, 14, 10) ? DIR_WEST : DIR_NONE;
    CENTER_STAIRS(CHERRYGROVE_CITY)
    CENTER_STAIRS(VIOLET_CITY)
    CENTER_STAIRS(AZALEA_TOWN)
    CENTER_STAIRS(GOLDENROD_CITY)
    CENTER_STAIRS(ECRUTEAK_CITY)
    CENTER_STAIRS(OLIVINE_CITY)
    CENTER_STAIRS(CIANWOOD_CITY)
    CENTER_STAIRS(MAHOGANY_TOWN)
    CENTER_STAIRS(BLACKTHORN_CITY)
    CENTER_STAIRS(ROUTE32)
#undef CENTER_STAIRS
    case MAP_JOHTO_RADIO_TOWER_2F:
        return ArrivedFromWarp(MAP_JOHTO_RADIO_TOWER_3F, 3, 5) ? DIR_EAST : DIR_NONE;
    case MAP_JOHTO_MAHOGANY_TOWN_MART:
        return ArrivedFromWarp(MAP_JOHTO_ROCKET_HQ_B1F, 6, 4) ? DIR_SOUTH : DIR_NONE;
    case MAP_JOHTO_OLIVINE_LIGHTHOUSE_5F:
        return ArrivedFromWarp(MAP_JOHTO_OLIVINE_LIGHTHOUSE_4F, 4, 4) ? DIR_EAST : DIR_NONE;
    }
    return DIR_NONE;
}

void HorizonM5_FaceAfterNonAnimatedDoor(void)
{
    u16 map = CurrentMap();

    if (map == MAP_SINNOH_CANALAVE_CITY || map == MAP_SINNOH_CANALAVE_HARBOR)
    {
        u8 direction = HorizonM5_WarpArrivalDirection();
        if (direction != DIR_NONE)
            ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], direction);
    }
}

static void WarpToStadiumRoom(u8 room)
{
    u16 map = MAP_HORIZON_WORLD_STADIUM_LOBBY + room;

    SetLastHealLocationWarp(HEAL_LOCATION_HORIZON_WORLD_STADIUM);
    SetWarpDestination(MAP_GROUP(map), MAP_NUM(map), 0, -1, -1);
    DoWarp();
    ResetInitialPlayerAvatarState();
}

void HorizonM5_PrepareWhiteout(void)
{
    if (!HorizonM5_IsStadiumMap(MAP_GROUP(CurrentMap()), MAP_NUM(CurrentMap())))
        return;
    HorizonM5_AbortOrLoseBracket();
    SetLastHealLocationWarp(HEAL_LOCATION_HORIZON_WORLD_STADIUM);
}

void HorizonM5_SyncArenaObjects(void)
{
    static const u16 graphics[] =
    {
        [TRAINER_HORIZON_WORLD_STEVEN - TRAINER_HORIZON_WORLD_FIRST] = OBJ_EVENT_GFX_STEVEN,
        [TRAINER_HORIZON_WORLD_BLUE - TRAINER_HORIZON_WORLD_FIRST] = OBJ_EVENT_GFX_BLUE,
        [TRAINER_HORIZON_WORLD_LANCE - TRAINER_HORIZON_WORLD_FIRST] = OBJ_EVENT_GFX_LANCE,
        [TRAINER_HORIZON_WORLD_WALLACE - TRAINER_HORIZON_WORLD_FIRST] = OBJ_EVENT_GFX_WALLACE,
        [TRAINER_HORIZON_WORLD_CYNTHIA - TRAINER_HORIZON_WORLD_FIRST] = OBJ_EVENT_GFX_HORIZON_CYNTHIA,
        [TRAINER_HORIZON_WORLD_RED - TRAINER_HORIZON_WORLD_FIRST] = OBJ_EVENT_GFX_RED,
    };
    u8 round = MAP_NUM(CurrentMap());
    u16 seed = GetBracketSeed();

    if (round < HORIZON_M5_ROUND_1 || round > HORIZON_M5_ROUND_4)
        return;
    if (seed > HORIZON_M5_SEED_ALTERNATE)
        seed = HORIZON_M5_SEED_CANONICAL;
    u16 opponent = sBracketOpponents[seed][round - HORIZON_M5_ROUND_1];
    VarSet(VAR_OBJ_GFX_ID_F, graphics[opponent - TRAINER_HORIZON_WORLD_FIRST]);
    if (round == HORIZON_M5_ROUND_4 && HorizonM5_GetBracketState() == HORIZON_M5_HALL_PENDING)
        SetObjEventTemplateCoords(1, gSaveBlock1Ptr->pos.x == 8 ? 6 : 8, 5);
}

static const struct WorldDeparture *FindDeparture(u16 map)
{
    for (u32 i = 0; i < ARRAY_COUNT(sWorldDepartures); i++)
        if (sWorldDepartures[i].map == map)
            return &sWorldDepartures[i];
    return NULL;
}

u16 HorizonM5_GetDepartureIndex(void)
{
    const struct WorldDeparture *departure = FindDeparture(CurrentMap());
    return departure == NULL ? ARRAY_COUNT(sWorldDepartures) : departure - sWorldDepartures;
}

void HorizonM5_SpecialQualificationNumbers(void)
{
    u8 badges = HorizonSave_GetTotalBadges();
    ConvertIntToDecimalStringN(gStringVar1, badges, STR_CONV_MODE_LEFT_ALIGN, 2);
    ConvertIntToDecimalStringN(gStringVar2, HorizonRules_Target(badges, HorizonSave_GetQualificationCount()),
                               STR_CONV_MODE_LEFT_ALIGN, 2);
}

static u8 *AppendBadgeCount(u8 *line, u8 count, const u8 *limit)
{
    line = ConvertIntToDecimalStringN(line, count, STR_CONV_MODE_LEFT_ALIGN, 2);
    return StringCopy(line, limit);
}

static const u8 *const sWorldLandmarkNames[] =
{
    [HORIZON_M5_LANDMARK_JOHTO] = COMPOUND_STRING("JOHTO"),
    [HORIZON_M5_LANDMARK_KANTO] = COMPOUND_STRING("KANTO"),
    [HORIZON_M5_LANDMARK_HOENN] = COMPOUND_STRING("HOENN"),
    [HORIZON_M5_LANDMARK_SINNOH] = COMPOUND_STRING("SINNOH"),
    [HORIZON_M5_LANDMARK_INDIGO] = COMPOUND_STRING("INDIGO LEAGUE"),
    [HORIZON_M5_LANDMARK_STADIUM] = COMPOUND_STRING("WORLD STADIUM"),
};

const u8 *HorizonM5_WorldLandmarkName(u8 landmark)
{
    return sWorldLandmarkNames[landmark];
}

u8 HorizonM5_WorldPlayerLandmark(u8 group, u8 number)
{
    if (HorizonM5_IsStadiumMap(group, number))
        return HORIZON_M5_LANDMARK_STADIUM;

    switch (HorizonWorld_PackMapId(group, number))
    {
    case MAP_JOHTO_INDIGO_PLATEAU:
    case MAP_JOHTO_INDIGO_PLATEAU_POKEMON_CENTER_1F:
    case MAP_JOHTO_INDIGO_PLATEAU_WILL_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_KOGA_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_BRUNO_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_KAREN_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_LANCE_ROOM:
    case MAP_JOHTO_INDIGO_PLATEAU_HALL_OF_FAME:
    case MAP_INDIGO_PLATEAU_EXTERIOR:
    case MAP_JOHTO_MT_SILVER_SUMMIT:
        return HORIZON_M5_LANDMARK_INDIGO;
    }

    return HorizonWorld_GetRegionForMap(group, number);
}

bool8 HorizonM5_IsLocalFlyDestination(u16 source, u16 destination)
{
    u8 region = HorizonWorld_GetRegionForMap(MAP_GROUP(destination), MAP_NUM(destination));
    return region < HORIZON_REGION_COUNT
        && region == HorizonWorld_GetRegionForMap(MAP_GROUP(source), MAP_NUM(source));
}

void HorizonM5_FormatWorldMapStatus(u8 landmark, struct HorizonM5WorldMapStatus *status)
{
    static const u8 *const harborNames[] =
    {
        [HORIZON_REGION_JOHTO] = COMPOUND_STRING("OLIVINE"),
        [HORIZON_REGION_KANTO] = COMPOUND_STRING("VERMILION"),
        [HORIZON_REGION_HOENN] = COMPOUND_STRING("SLATEPORT"),
        [HORIZON_REGION_SINNOH] = COMPOUND_STRING("CANALAVE"),
    };
    const u8 *ok = COMPOUND_STRING(" OK");
    const u8 *missing = COMPOUND_STRING(" --");
    u8 qualifications = HorizonSave_GetQualificationMask();
    u8 *title = StringCopy(status->title, HorizonM5_WorldLandmarkName(landmark));
    u8 *detail = status->detail;

    if (landmark == HORIZON_M5_LANDMARK_INDIGO)
    {
        u8 badges = __builtin_popcount(HorizonSave_GetBadges(HORIZON_REGION_JOHTO))
                  + __builtin_popcount(HorizonSave_GetBadges(HORIZON_REGION_KANTO));
        AppendBadgeCount(StringCopy(title, COMPOUND_STRING("  J+K ")), badges, COMPOUND_STRING("/16"));
        StringCopy(StringCopy(detail, COMPOUND_STRING("RED")),
                   qualifications & (1 << HORIZON_QUALIFICATION_RED) ? ok : missing);
    }
    else if (landmark == HORIZON_M5_LANDMARK_STADIUM)
    {
        StringCopy(title, HorizonM5_HasAllQualifications()
                          ? COMPOUND_STRING("  OPEN") : COMPOUND_STRING("  LOCKED"));
        detail = AppendBadgeCount(StringCopy(detail, COMPOUND_STRING("QUALS ")),
                                  HorizonSave_GetQualificationCount(), COMPOUND_STRING("/3  TITLES "));
        ConvertIntToDecimalStringN(detail, HorizonM5_GetTitleCount(), STR_CONV_MODE_LEFT_ALIGN, 3);
    }
    else
    {
        bool8 harbor = HorizonEntry_HasDiscoveredPier(landmark);

        AppendBadgeCount(StringCopy(title, COMPOUND_STRING("  BADGES ")),
                         __builtin_popcount(HorizonSave_GetBadges(landmark)), COMPOUND_STRING("/8"));
        if (landmark == HORIZON_M5_LANDMARK_JOHTO && !harbor)
            detail = StringCopy(detail, COMPOUND_STRING("HARBOR"));
        else
            detail = StringCopy(detail, harborNames[landmark]);
        detail = StringCopy(detail, harbor ? ok : missing);
        if (landmark == HORIZON_M5_LANDMARK_HOENN || landmark == HORIZON_M5_LANDMARK_SINNOH)
        {
            u8 qualification = landmark == HORIZON_M5_LANDMARK_HOENN
                             ? HORIZON_QUALIFICATION_HOENN : HORIZON_QUALIFICATION_SINNOH;
            detail = StringCopy(detail, COMPOUND_STRING("  "));
            detail = StringCopy(detail, HorizonM5_WorldLandmarkName(landmark));
            StringCopy(detail, qualifications & (1 << qualification) ? ok : missing);
        }
    }
}

// The map can inspect a different region from the player's. Read the
// regional receipts directly, never the map-bound script specials.
static const u8 sJournalNextSurf[] = _("Next: Get Surf in the Dance Theater.");
static const u8 sJournalNextElectrode[] = _("Next: Free the remaining Electrode.");
static const u8 sJournalNextAttendTheGalacticHqAssembly[] = _("Next: Attend the Galactic HQ assembly.");
static const u8 sJournalNextBattleBarryAtTheLake[] = _("Next: Battle Barry at the lake.");
static const u8 sJournalNextBattleInTheStadium[] = _("Next: Battle in the Stadium.");
static const u8 sJournalNextBeatProtonInSlowpokeWell[] = _("Next: Beat Proton in Slowpoke Well.");
static const u8 sJournalNextBeatRedOnMtSilver[] = _("Next: Beat Red on Mt. Silver.");
static const u8 sJournalNextChaseTheGruntOnRoute213[] = _("Next: Chase the grunt on Route 213.");
static const u8 sJournalNextCheckTheCaseAtLakeVerity[] = _("Next: Check the case at Lake Verity.");
static const u8 sJournalNextCheckTheCeladonGameCornerPoster[] = _("Next: Check the Celadon Game Corner poster.");
static const u8 sJournalNextCheckTheWorldStadium[] = _("Next: Check the World Stadium.");
static const u8 sJournalNextChooseAPartnerAtElmSLab[] = _("Next: Choose a partner at Elm's lab.");
static const u8 sJournalNextClaimYourPrizeAtTheStadium[] = _("Next: Claim your prize at the Stadium.");
static const u8 sJournalNextClearTheRocketHideout[] = _("Next: Clear the Rocket Hideout.");
static const u8 sJournalNextClimbSkyPillarOnRoute131[] = _("Next: Climb Sky Pillar on Route 131.");
static const u8 sJournalNextCollect4Badges[] = _("Next: Collect 4 badges.");
static const u8 sJournalNextCrossRoute218ToCanalaveGym[] = _("Next: Cross Route 218 to Canalave Gym.");
static const u8 sJournalNextDefendTheRuinsInCelesticTown[] = _("Next: Defend the ruins in Celestic Town.");
static const u8 sJournalNextDefendYourTitleAtTheStadium[] = _("Next: Defend your title at the Stadium.");
static const u8 sJournalNextDeliverTheGoodsInSlateportCity[] = _("Next: Deliver the goods in Slateport City.");
static const u8 sJournalNextDiveOnRoute128ToSeafloorCavern[] = _("Next: Dive on Route 128 to Seafloor Cavern.");
static const u8 sJournalNextEarn8BadgesInJohtoOrKanto[] = _("Next: Earn 8 badges in Johto or Kanto.");
static const u8 sJournalNextEnterTheHallOfChampions[] = _("Next: Enter the Hall of Champions.");
static const u8 sJournalNextEnterTheHallOfFame[] = _("Next: Enter the Hall of Fame.");
static const u8 sJournalNextExploreMtMoon[] = _("Next: Explore Mt. Moon.");
static const u8 sJournalNextExploreTheBurnedTowerCellar[] = _("Next: Explore the Burned Tower cellar.");
static const u8 sJournalNextFaceArianaInTheHideout[] = _("Next: Face Ariana in the hideout.");
static const u8 sJournalNextFaceBlaineAtSeafoamIslands[] = _("Next: Face Blaine at Seafoam Islands.");
static const u8 sJournalNextFaceBlueInViridianCity[] = _("Next: Face Blue in Viridian City.");
static const u8 sJournalNextFaceBrawlyAtDewfordGym[] = _("Next: Face Brawly at Dewford Gym.");
static const u8 sJournalNextFaceBrockInPewterCity[] = _("Next: Face Brock in Pewter City.");
static const u8 sJournalNextFaceBugsyInAzaleaTown[] = _("Next: Face Bugsy in Azalea Town.");
static const u8 sJournalNextFaceCandiceInSnowpointCity[] = _("Next: Face Candice in Snowpoint City.");
static const u8 sJournalNextFaceChuckInCianwoodCity[] = _("Next: Face Chuck in Cianwood City.");
static const u8 sJournalNextFaceClairInBlackthornCity[] = _("Next: Face Clair in Blackthorn City.");
static const u8 sJournalNextFaceCyrusInTheDistortionWorld[] = _("Next: Face Cyrus in the Distortion World.");
static const u8 sJournalNextFaceCyrusInTheRuins[] = _("Next: Face Cyrus in the ruins.");
static const u8 sJournalNextFaceCyrusOnGalacticHq4F[] = _("Next: Face Cyrus on Galactic HQ 4F.");
static const u8 sJournalNextFaceErikaAtCeladonGym[] = _("Next: Face Erika at Celadon Gym.");
static const u8 sJournalNextFaceFalknerInVioletCity[] = _("Next: Face Falkner in Violet City.");
static const u8 sJournalNextFaceFantinaInHearthomeCity[] = _("Next: Face Fantina in Hearthome City.");
static const u8 sJournalNextFaceFlanneryAtLavaridgeGym[] = _("Next: Face Flannery at Lavaridge Gym.");
static const u8 sJournalNextFaceGardeniaInEternaCity[] = _("Next: Face Gardenia in Eterna City.");
static const u8 sJournalNextFaceJanineAtFuchsiaGym[] = _("Next: Face Janine at Fuchsia Gym.");
static const u8 sJournalNextFaceJasmineInOlivineCity[] = _("Next: Face Jasmine in Olivine City.");
static const u8 sJournalNextFaceJuanInSootopolisCity[] = _("Next: Face Juan in Sootopolis City.");
static const u8 sJournalNextFaceJupiterInEternaCity[] = _("Next: Face Jupiter in Eterna City.");
static const u8 sJournalNextFaceLtSurgeInVermilionCity[] = _("Next: Face Lt. Surge in Vermilion City.");
static const u8 sJournalNextFaceMarsAtLakeVerity[] = _("Next: Face Mars at Lake Verity.");
static const u8 sJournalNextFaceMarsAtValleyWindworks[] = _("Next: Face Mars at Valley Windworks.");
static const u8 sJournalNextFaceMayleneInVeilstoneCity[] = _("Next: Face Maylene in Veilstone City.");
static const u8 sJournalNextFaceMistyInCeruleanCity[] = _("Next: Face Misty in Cerulean City.");
static const u8 sJournalNextFaceMortyInEcruteakCity[] = _("Next: Face Morty in Ecruteak City.");
static const u8 sJournalNextFacePryceInMahoganyTown[] = _("Next: Face Pryce in Mahogany Town.");
static const u8 sJournalNextFaceRoarkInOreburghCity[] = _("Next: Face Roark in Oreburgh City.");
static const u8 sJournalNextFaceRoxanneAtRustboroGym[] = _("Next: Face Roxanne at Rustboro Gym.");
static const u8 sJournalNextFaceSabrinaInSaffronCity[] = _("Next: Face Sabrina in Saffron City.");
static const u8 sJournalNextFaceSaturnInTheControlRoom[] = _("Next: Face Saturn in the control room.");
static const u8 sJournalNextFaceSaturnInValorCavern[] = _("Next: Face Saturn in Valor Cavern.");
static const u8 sJournalNextFaceTateAndLizaAtTheGym[] = _("Next: Face Tate and Liza at the Gym.");
static const u8 sJournalNextFaceTheGruntsAtSpearPillar[] = _("Next: Face the grunts at Spear Pillar.");
static const u8 sJournalNextFaceVolknerInSunyshoreCity[] = _("Next: Face Volkner in Sunyshore City.");
static const u8 sJournalNextFaceWakeInPastoriaCity[] = _("Next: Face Wake in Pastoria City.");
static const u8 sJournalNextFaceWattsonAtMauvilleGym[] = _("Next: Face Wattson at Mauville Gym.");
static const u8 sJournalNextFaceWhitneyInGoldenrodCity[] = _("Next: Face Whitney in Goldenrod City.");
static const u8 sJournalNextFaceWinonaInFortreeCity[] = _("Next: Face Winona in Fortree City.");
static const u8 sJournalNextFaceYourRivalInBurnedTower[] = _("Next: Face your rival in Burned Tower.");
static const u8 sJournalNextFindBothGymSwitches[] = _("Next: Find both Gym switches.");
static const u8 sJournalNextFindPetrelInTheRocketHideout[] = _("Next: Find Petrel in the Rocket Hideout.");
static const u8 sJournalNextFindRoarkInOreburghMine[] = _("Next: Find Roark in Oreburgh Mine.");
static const u8 sJournalNextFindRockClimbOnRoute217[] = _("Next: Find Rock Climb on Route 217.");
static const u8 sJournalNextFindTheCardKeyAtSilphCo[] = _("Next: Find the Card Key at Silph Co.");
static const u8 sJournalNextFindTheGalacticKeyDownstairs[] = _("Next: Find the Galactic Key downstairs.");
static const u8 sJournalNextFindTheGruntInPastoriaCity[] = _("Next: Find the grunt in Pastoria City.");
static const u8 sJournalNextFindTheLiftKeyInTheHideout[] = _("Next: Find the Lift Key in the hideout.");
static const u8 sJournalNextFinishTheJohtoGyms[] = _("Next: Finish the Johto Gyms.");
static const u8 sJournalNextFinishTheKantoGyms[] = _("Next: Finish the Kanto Gyms.");
static const u8 sJournalNextFollowTheThiefInRustboroCity[] = _("Next: Follow the thief in Rustboro City.");
static const u8 sJournalNextFreeGoldenrodRadioTower[] = _("Next: Free Goldenrod Radio Tower.");
static const u8 sJournalNextFreeSilphCoInSaffronCity[] = _("Next: Free Silph Co. in Saffron City.");
static const u8 sJournalNextFreeTheTrioAtTheConsole[] = _("Next: Free the trio at the console.");
static const u8 sJournalNextGetCutInIlexForest[] = _("Next: Get Cut in Ilex Forest.");
static const u8 sJournalNextGetCutOnTheSSAqua[] = _("Next: Get Cut on the S.S. Aqua.");
static const u8 sJournalNextGetDiveFromStevenInMossdeep[] = _("Next: Get Dive from Steven in Mossdeep.");
static const u8 sJournalNextGetFlashAtopSproutTower[] = _("Next: Get Flash atop Sprout Tower.");
static const u8 sJournalNextGetMedicineInCianwoodCity[] = _("Next: Get medicine in Cianwood City.");
static const u8 sJournalNextGetSurfFromTheElderInCelestic[] = _("Next: Get Surf from the elder in Celestic.");
static const u8 sJournalNextGetTheBottleAtTheFlowerShop[] = _("Next: Get the bottle at the flower shop.");
static const u8 sJournalNextGetTheKeyAtVeilstoneWarehouse[] = _("Next: Get the key at Veilstone Warehouse.");
static const u8 sJournalNextGetTheOldCharmOnRoute210[] = _("Next: Get the Old Charm on Route 210.");
static const u8 sJournalNextGoToCanalaveLibrary3F[] = _("Next: Go to Canalave Library, 3F.");
static const u8 sJournalNextGoToFloaromaMeadow[] = _("Next: Go to Floaroma Meadow.");
static const u8 sJournalNextGoToMossdeepSpaceCenter[] = _("Next: Go to Mossdeep Space Center.");
static const u8 sJournalNextHelpProfBirchOnRoute101[] = _("Next: Help Prof. Birch on Route 101.");
static const u8 sJournalNextHelpPsyduckOnRoute210[] = _("Next: Help Psyduck on Route 210.");
static const u8 sJournalNextHelpRowanInJubilifeCity[] = _("Next: Help Rowan in Jubilife City.");
static const u8 sJournalNextHitTheCianwoodGymSwitch[] = _("Next: Hit the Cianwood Gym switch.");
static const u8 sJournalNextHoennSinnoh[] = _("Next: Hoenn / Sinnoh.");
static const u8 sJournalNextInvestigateTheLakeOfRage[] = _("Next: Investigate the Lake of Rage.");
static const u8 sJournalNextJoinBarryAtSpearPillar[] = _("Next: Join Barry at Spear Pillar.");
static const u8 sJournalNextLeaveEternaForestTogether[] = _("Next: Leave Eterna Forest together.");
static const u8 sJournalNextLeaveTheMovingTruck[] = _("Next: Leave the moving truck.");
static const u8 sJournalNextMeetCherylInEternaForest[] = _("Next: Meet Cheryl in Eterna Forest.");
static const u8 sJournalNextMeetGiratinaInTheDistortionWorld[] = _("Next: Meet Giratina in the Distortion World.");
static const u8 sJournalNextMoveAllThreeBoulders[] = _("Next: Move all three boulders.");
static const u8 sJournalNextRecoverThePokedexInVeilstone[] = _("Next: Recover the Pokédex in Veilstone.");
static const u8 sJournalNextRedHoenn[] = _("Next: Red / Hoenn.");
static const u8 sJournalNextRedHoennSinnoh[] = _("Red on Mt. Silver, Hoenn & Sinnoh Leagues");
static const u8 sJournalNextRedSinnoh[] = _("Next: Red / Sinnoh.");
static const u8 sJournalNextRegisterInTheStadiumLobby[] = _("Next: Register in the Stadium lobby.");
static const u8 sJournalNextRescueBirchOnRoute101[] = _("Next: Rescue Birch on Route 101.");
static const u8 sJournalNextReturnHomeViaTheGuestHouse[] = _("Next: Return home via the guest house.");
static const u8 sJournalNextReturnThroughCherrygroveCity[] = _("Next: Return through Cherrygrove City.");
static const u8 sJournalNextReturnToDevonInRustboroCity[] = _("Next: Return to Devon in Rustboro City.");
static const u8 sJournalNextReturnToThePowerPlant[] = _("Next: Return to the Power Plant.");
static const u8 sJournalNextSearchRusturfTunnel[] = _("Next: Search Rusturf Tunnel.");
static const u8 sJournalNextSearchTheCeruleanGymPool[] = _("Next: Search the Cerulean Gym pool.");
static const u8 sJournalNextSeeALeagueEnvoyAtAPort[] = _("Next: See a League Envoy at a port.");
static const u8 sJournalNextSeeCynthiaAtSendoffSpring[] = _("Next: See Cynthia at Sendoff Spring.");
static const u8 sJournalNextSeeCynthiaAtValorLakefront[] = _("Next: See Cynthia at Valor Lakefront.");
static const u8 sJournalNextSeeMrPokemonOnRoute30[] = _("Next: See Mr. Pokémon on Route 30.");
static const u8 sJournalNextSeeNormanInPetalburgCity[] = _("Next: See Norman in Petalburg City.");
static const u8 sJournalNextSeeProfElmInNewBarkTown[] = _("Next: See Prof. Elm in New Bark Town.");
static const u8 sJournalNextSeeProfOakInPalletTown[] = _("Next: See Prof. Oak in Pallet Town.");
static const u8 sJournalNextSeeRowanInSandgemTown[] = _("Next: See Rowan in Sandgem Town.");
static const u8 sJournalNextSeeStevenOnRoute120[] = _("Next: See Steven on Route 120.");
static const u8 sJournalNextSeeTheLeadersInSootopolisCity[] = _("Next: See the leaders in Sootopolis City.");
static const u8 sJournalNextSeeYourProfessorBackHome[] = _("Next: See your professor back home.");
static const u8 sJournalNextStopTheSignalInTheHideout[] = _("Next: Stop the signal in the hideout.");
static const u8 sJournalNextStudyTheMuralInCelesticTown[] = _("Next: Study the mural in Celestic Town.");
static const u8 sJournalNextTakeItToAmphyInTheLighthouse[] = _("Next: Take it to Amphy in the lighthouse.");
static const u8 sJournalNextTakeRoute28ToMtSilver[] = _("Next: Take Route 28 to Mt. Silver.");
static const u8 sJournalNextTakeTheEggToElm[] = _("Next: Take the Egg to Elm.");
static const u8 sJournalNextTakeTheFerryAtThePort[] = _("Next: Take the ferry at the port.");
static const u8 sJournalNextTalkToCynthiaInTheDistortionWorld[] = _("Next: Talk to Cynthia in the Distortion World.");
static const u8 sJournalNextTalkToTheLocalFerryStaff[] = _("Next: Talk to the local ferry staff.");
static const u8 sJournalNextTransferListFull[] = _("Next: Transfer list full.");
static const u8 sJournalNextVisitAmphyInTheLighthouse[] = _("Next: Visit Amphy in the lighthouse.");
static const u8 sJournalNextVisitBarryInTwinleafTown[] = _("Next: Visit Barry in Twinleaf Town.");
static const u8 sJournalNextVisitLakeAcuity[] = _("Next: Visit Lake Acuity.");
static const u8 sJournalNextVisitLavenderRadioTower[] = _("Next: Visit Lavender Radio Tower.");
static const u8 sJournalNextVisitOlivineHarbor[] = _("Next: Visit Olivine Harbor.");
static const u8 sJournalNextVisitProfOakSLabInPalletTown[] = _("Next: Visit Prof. Oak's lab in Pallet Town.");
static const u8 sJournalNextVisitTheCaveOfOriginInSootopolis[] = _("Next: Visit the Cave of Origin in Sootopolis.");
static const u8 sJournalNextVisitTheLabInLittlerootTown[] = _("Next: Visit the lab in Littleroot Town.");
static const u8 sJournalNextVisitThePowerPlantManager[] = _("Next: Visit the Power Plant manager.");
static const u8 sJournalNextVisitTheShrineInDragonSDen[] = _("Next: Visit the shrine in Dragon's Den.");
static const u8 sJournalNextVisitVermilionHarbor[] = _("Next: Visit Vermilion Harbor.");
static const u8 sJournalNextWakeSnorlaxOnRoute11[] = _("Next: Wake Snorlax on Route 11.");
static const u8 sJournalNextWatchTvInTwinleafTown[] = _("Next: Watch TV in Twinleaf Town.");
static const u8 sJournalNextWaterSudowoodoOnRoute36[] = _("Next: Water Sudowoodo on Route 36.");
static const u8 sJournalNextWinTheHoennLeague[] = _("Next: Win the Hoenn League.");
static const u8 sJournalNextWinTheIndigoLeague[] = _("Next: Win the Indigo League.");
static const u8 sJournalNextWinTheLeagueInEverGrandeCity[] = _("Next: Win the League in Ever Grande City.");
static const u8 sJournalNextWinTheSinnohLeague[] = _("Next: Win the Sinnoh League.");
static const u8 sJournalNextWinTheWorksKeyInTheMeadow[] = _("Next: Win the Works Key in the meadow.");
static const u8 sJournalStatus16Badges[] = _("Status: 16 badges");
static const u8 sJournalStatusAmphyHealed[] = _("Status: Amphy healed");
static const u8 sJournalStatusAmphyIsIll[] = _("Status: Amphy is ill");
static const u8 sJournalStatusArianaBeaten[] = _("Status: Ariana beaten");
static const u8 sJournalStatusAzaleaGymWon[] = _("Status: Azalea Gym won");
static const u8 sJournalStatusBarryBattled[] = _("Status: Barry battled");
static const u8 sJournalStatusBarryVisited[] = _("Status: Barry visited");
static const u8 sJournalStatusBeastsRoaming[] = _("Status: Beasts roaming");
static const u8 sJournalStatusBirchRescued[] = _("Status: Birch rescued");
static const u8 sJournalStatusBottleReady[] = _("Status: Bottle ready");
static const u8 sJournalStatusBouldersMoved[] = _("Status: Boulders moved");
static const u8 sJournalStatusCanalaveGymWon[] = _("Status: Canalave Gym won");
static const u8 sJournalStatusCardKeyReady[] = _("Status: Card Key ready");
static const u8 sJournalStatusCeladonCity[] = _("Status: Celadon City");
static const u8 sJournalStatusCeruleanGymWon[] = _("Status: Cerulean Gym won");
static const u8 sJournalStatusChaseStarted[] = _("Status: Chase started");
static const u8 sJournalStatusCianwoodGym[] = _("Status: Cianwood Gym");
static const u8 sJournalStatusClairBeaten[] = _("Status: Clair beaten");
static const u8 sJournalStatusClimbReady[] = _("Status: Climb ready");
static const u8 sJournalStatusCrisisOver[] = _("Status: Crisis over");
static const u8 sJournalStatusCutLearned[] = _("Status: Cut learned");
static const u8 sJournalStatusCynthiaVisited[] = _("Status: Cynthia visited");
static const u8 sJournalStatusCyrusBeaten[] = _("Status: Cyrus beaten");
static const u8 sJournalStatusDevonGoods[] = _("Status: Devon Goods");
static const u8 sJournalStatusDevonScopeReady[] = _("Status: Devon Scope ready");
static const u8 sJournalStatusDewfordTown[] = _("Status: Dewford Town");
static const u8 sJournalStatusDistortionWorld[] = _("Status: Distortion World");
static const u8 sJournalStatusDiveReady[] = _("Status: Dive ready");
static const u8 sJournalStatusEcruteakGymWon[] = _("Status: Ecruteak Gym won");
static const u8 sJournalStatusEggDelivered[] = _("Status: Egg delivered");
static const u8 sJournalStatusEggReceived[] = _("Status: Egg received");
static const u8 sJournalStatusEightBadges[] = _("Status: Eight badges");
static const u8 sJournalStatusEternaGymWon[] = _("Status: Eterna Gym won");
static const u8 sJournalStatusFinal[] = _("Status: Final");
static const u8 sJournalStatusFinalWon[] = _("Status: Final won");
static const u8 sJournalStatusFirstGruntBeaten[] = _("Status: First grunt beaten");
static const u8 sJournalStatusFlashLearned[] = _("Status: Flash learned");
static const u8 sJournalStatusForestCrossed[] = _("Status: Forest crossed");
static const u8 sJournalStatusFourBadges[] = _("Status: Four badges");
static const u8 sJournalStatusFuchsiaCity[] = _("Status: Fuchsia City");
static const u8 sJournalStatusGalacticKeyReady[] = _("Status: Galactic Key ready");
static const u8 sJournalStatusGoldenrodGymWon[] = _("Status: Goldenrod Gym won");
static const u8 sJournalStatusGoodsRecovered[] = _("Status: Goods recovered");
static const u8 sJournalStatusGoodsStolen[] = _("Status: Goods stolen");
static const u8 sJournalStatusGruntBeaten[] = _("Status: Grunt beaten");
static const u8 sJournalStatusGruntsBeaten[] = _("Status: Grunts beaten");
static const u8 sJournalStatusGuest[] = _("Status: Guest");
static const u8 sJournalStatusHearthomeGymWon[] = _("Status: Hearthome Gym won");
static const u8 sJournalStatusHideoutCleared[] = _("Status: Hideout cleared");
static const u8 sJournalStatusHideoutOpen[] = _("Status: Hideout open");
static const u8 sJournalStatusEmeraldSeal[] = _("Status: Emerald Seal");
static const u8 sJournalStatusJubilifeSafe[] = _("Status: Jubilife safe");
static const u8 sJournalStatusJupiterBeaten[] = _("Status: Jupiter beaten");
static const u8 sJournalStatusLakeExplored[] = _("Status: Lake explored");
static const u8 sJournalStatusLakeVeritySafe[] = _("Status: Lake Verity safe");
static const u8 sJournalStatusLakeVisited[] = _("Status: Lake visited");
static const u8 sJournalStatusLavaridgeTown[] = _("Status: Lavaridge Town");
static const u8 sJournalStatusLeagueLocked[] = _("Status: League locked");
static const u8 sJournalStatusLeagueOpen[] = _("Status: League open");
static const u8 sJournalStatusLeagueWon[] = _("Status: League won");
static const u8 sJournalStatusLibraryVisited[] = _("Status: Library visited");
static const u8 sJournalStatusLiftKeyReady[] = _("Status: Lift Key ready");
static const u8 sJournalStatusLittlerootTown[] = _("Status: Littleroot Town");
static const u8 sJournalStatusMahoganyTown[] = _("Status: Mahogany Town");
static const u8 sJournalStatusMauvilleCity[] = _("Status: Mauville City");
static const u8 sJournalStatusMedicineReady[] = _("Status: Medicine ready");
static const u8 sJournalStatusMossdeepCity[] = _("Status: Mossdeep City");
static const u8 sJournalStatusMossdeepGymWon[] = _("Status: Mossdeep Gym won");
static const u8 sJournalStatusMovingDay[] = _("Status: Moving day");
static const u8 sJournalStatusMtMoonClear[] = _("Status: Mt. Moon clear");
static const u8 sJournalStatusMuralSeen[] = _("Status: Mural seen");
static const u8 sJournalStatusNewJourney[] = _("Status: New journey");
static const u8 sJournalStatusNoPass[] = _("Status: No pass");
static const u8 sJournalStatusNoSeals[] = _("0 seals · Card: A {RIGHT_ARROW} SELECT");
static const u8 sJournalStatusNormanBeaten[] = _("Status: Norman beaten");
static const u8 sJournalStatusOldCharmReady[] = _("Status: Old Charm ready");
static const u8 sJournalStatusOlivineCity[] = _("Status: Olivine City");
static const u8 sJournalStatusOneSeal[] = _("Status: One seal");
static const u8 sJournalStatusOreburghGymWon[] = _("Status: Oreburgh Gym won");
static const u8 sJournalStatusPartFound[] = _("Status: Part found");
static const u8 sJournalStatusPartStolen[] = _("Status: Part stolen");
static const u8 sJournalStatusPartnerChosen[] = _("Status: Partner chosen");
static const u8 sJournalStatusPassReady[] = _("Status: Pass ready");
static const u8 sJournalStatusPastoriaGymWon[] = _("Status: Pastoria Gym won");
static const u8 sJournalStatusPetrelBeaten[] = _("Status: Petrel beaten");
static const u8 sJournalStatusPewterGymWon[] = _("Status: Pewter Gym won");
static const u8 sJournalStatusPokedexSafe[] = _("Status: Pokédex safe");
static const u8 sJournalStatusPowerOutage[] = _("Status: Power outage");
static const u8 sJournalStatusPowerRestored[] = _("Status: Power restored");
static const u8 sJournalStatusRadioUpgraded[] = _("Status: Radio upgraded");
static const u8 sJournalStatusRedSeal[] = _("Status: Red Seal");
static const u8 sJournalStatusRivalBeaten[] = _("Status: Rival beaten");
static const u8 sJournalStatusRoarkFound[] = _("Status: Roark found");
static const u8 sJournalStatusRound1[] = _("Status: Round 1");
static const u8 sJournalStatusRound2[] = _("Status: Round 2");
static const u8 sJournalStatusRound3[] = _("Status: Round 3");
static const u8 sJournalStatusRoute210Clear[] = _("Status: Route 210 clear");
static const u8 sJournalStatusRoute36Clear[] = _("Status: Route 36 clear");
static const u8 sJournalStatusRoute44Open[] = _("Status: Route 44 open");
static const u8 sJournalStatusRuinsSafe[] = _("Status: Ruins safe");
static const u8 sJournalStatusRustboroCity[] = _("Status: Rustboro City");
static const u8 sJournalStatusRustboroGymWon[] = _("Status: Rustboro Gym won");
static const u8 sJournalStatusSandgemLab[] = _("Status: Sandgem lab");
static const u8 sJournalStatusSaturnBeaten[] = _("Status: Saturn beaten");
static const u8 sJournalStatusSeafoamIslands[] = _("Status: Seafoam Islands");
static const u8 sJournalStatusSevenBadges[] = _("Status: Seven badges");
static const u8 sJournalStatusSignalStopped[] = _("Status: Signal stopped");
static const u8 sJournalStatusSilphCoFree[] = _("Status: Silph Co. free");
static const u8 sJournalStatusPlatinumSeal[] = _("Status: Platinum Seal");
static const u8 sJournalStatusSkyPillarVisited[] = _("Status: Sky Pillar visited");
static const u8 sJournalStatusSnowpointGymWon[] = _("Status: Snowpoint Gym won");
static const u8 sJournalStatusSpaceCenterSafe[] = _("Status: Space Center safe");
static const u8 sJournalStatusSpeechHeard[] = _("Status: Speech heard");
static const u8 sJournalStatusSpringVisited[] = _("Status: Spring visited");
static const u8 sJournalStatusStorageKeyReady[] = _("Status: Storage Key ready");
static const u8 sJournalStatusSunyshoreOpen[] = _("Status: Sunyshore open");
static const u8 sJournalStatusSurfReady[] = _("Status: Surf ready");
static const u8 sJournalStatusSwitchOn[] = _("Status: Switch on");
static const u8 sJournalStatusSwitchesOn[] = _("Status: Switches on");
static const u8 sJournalStatusTeamRocket[] = _("Status: Team Rocket");
static const u8 sJournalStatusThreeSeals[] = _("Status: Three seals");
static const u8 sJournalStatusTitles[] = _("Status: TITLES ");
static const u8 sJournalStatusTravelLocked[] = _("Status: Travel locked");
static const u8 sJournalStatusTrioFreed[] = _("Status: Trio freed");
static const u8 sJournalStatusTvReport[] = _("Status: TV report");
static const u8 sJournalStatusTwoSeals[] = _("Status: Two seals");
static const u8 sJournalStatusVeilstoneGymWon[] = _("Status: Veilstone Gym won");
static const u8 sJournalStatusVermilionGym[] = _("Status: Vermilion Gym");
static const u8 sJournalStatusVioletGymWon[] = _("Status: Violet Gym won");
static const u8 sJournalStatusWeatherCrisis[] = _("Status: Weather crisis");
static const u8 sJournalStatusWellCleared[] = _("Status: Well cleared");
static const u8 sJournalStatusWindworksSafe[] = _("Status: Windworks safe");
static const u8 sJournalStatusWithCheryl[] = _("Status: With Cheryl");
static const u8 sJournalStatusWorksKeyReady[] = _("Status: Works Key ready");
static const u8 sJournalStatusWorldChampion[] = _("Status: World Champion");

static struct HorizonJournalHint JournalIndigo(void)
{
    if (HorizonSave_GetQualificationMask() & (1 << HORIZON_QUALIFICATION_RED))
        return (struct HorizonJournalHint){sJournalStatusRedSeal, sJournalNextCheckTheWorldStadium};
    if (!HorizonM4_HasIndigoLeagueBadges())
        return (struct HorizonJournalHint){sJournalStatusLeagueLocked, sJournalNextEarn8BadgesInJohtoOrKanto};
    if (!HorizonM4_HasIndigoVictory())
        return (struct HorizonJournalHint){sJournalStatusLeagueOpen, sJournalNextWinTheIndigoLeague};
    if (HorizonSave_GetBadges(HORIZON_REGION_JOHTO) != 0xFF)
        return (struct HorizonJournalHint){sJournalStatusLeagueWon, sJournalNextFinishTheJohtoGyms};
    if (HorizonSave_GetBadges(HORIZON_REGION_KANTO) != 0xFF)
        return (struct HorizonJournalHint){sJournalStatusLeagueWon, sJournalNextFinishTheKantoGyms};
    return (struct HorizonJournalHint){sJournalStatus16Badges, sJournalNextTakeRoute28ToMtSilver};
}

static struct HorizonJournalHint JournalStadium(void)
{
    switch (HorizonM5_GetMissingQualificationMask())
    {
    case 7:
        return (struct HorizonJournalHint){sJournalStatusNoSeals, sJournalNextRedHoennSinnoh};
    case 6:
        return (struct HorizonJournalHint){sJournalStatusOneSeal, sJournalNextHoennSinnoh};
    case 5:
        return (struct HorizonJournalHint){sJournalStatusOneSeal, sJournalNextRedSinnoh};
    case 3:
        return (struct HorizonJournalHint){sJournalStatusOneSeal, sJournalNextRedHoenn};
    case 4:
        return (struct HorizonJournalHint){sJournalStatusTwoSeals, sJournalNextWinTheSinnohLeague};
    case 2:
        return (struct HorizonJournalHint){sJournalStatusTwoSeals, sJournalNextWinTheHoennLeague};
    case 1:
        return (struct HorizonJournalHint){sJournalStatusTwoSeals, sJournalNextBeatRedOnMtSilver};
    }
    switch (HorizonM5_GetBracketState())
    {
    case HORIZON_M5_ROUND_1:
        return (struct HorizonJournalHint){sJournalStatusRound1, sJournalNextBattleInTheStadium};
    case HORIZON_M5_ROUND_2:
        return (struct HorizonJournalHint){sJournalStatusRound2, sJournalNextBattleInTheStadium};
    case HORIZON_M5_ROUND_3:
        return (struct HorizonJournalHint){sJournalStatusRound3, sJournalNextBattleInTheStadium};
    case HORIZON_M5_ROUND_4:
        return (struct HorizonJournalHint){sJournalStatusFinal, sJournalNextBattleInTheStadium};
    case HORIZON_M5_HALL_PENDING:
        return (struct HorizonJournalHint){sJournalStatusFinalWon, sJournalNextEnterTheHallOfChampions};
    }
    if (!HorizonM5_IsWorldChampion())
    {
        if (HorizonM5_IsStadiumMap(MAP_GROUP(CurrentMap()), MAP_NUM(CurrentMap())))
            return (struct HorizonJournalHint){sJournalStatusThreeSeals, sJournalNextRegisterInTheStadiumLobby};
        return (struct HorizonJournalHint){sJournalStatusThreeSeals, sJournalNextSeeALeagueEnvoyAtAPort};
    }
    if (!HorizonM5_HasClaimedFirstReward())
        return (struct HorizonJournalHint){sJournalStatusWorldChampion, sJournalNextClaimYourPrizeAtTheStadium};
    return (struct HorizonJournalHint){sJournalStatusTitles, sJournalNextDefendYourTitleAtTheStadium};
}

static struct HorizonJournalHint JournalTravel(u8 from, u8 target, u8 home)
{
    if (HorizonEntry_IsGuest(from) && !HorizonEntry_HasDiscoveredPier(from)
        && HorizonEntry_CheckReturn(HorizonEntry_RegionalDestination(from),
                                    HorizonEntry_RegionalDestination(home)) == HORIZON_ENTRY_OK)
        return (struct HorizonJournalHint){sJournalStatusGuest, sJournalNextReturnHomeViaTheGuestHouse};
    if (HorizonSave_GetTotalBadges() < 4)
        return (struct HorizonJournalHint){sJournalStatusTravelLocked, sJournalNextCollect4Badges};
    if (!HorizonSave_GetFlag(home, HORIZON_ENTRY_PASS))
    {
        if (home == HORIZON_REGION_JOHTO)
            return (struct HorizonJournalHint){sJournalStatusNoPass, sJournalNextSeeProfElmInNewBarkTown};
        return (struct HorizonJournalHint){sJournalStatusNoPass, sJournalNextSeeProfOakInPalletTown};
    }
    if (HorizonEntry_HasDiscoveredPier(from))
    {
        switch (HorizonEntry_Check(HorizonEntry_RegionalDestination(from),
                                   HorizonEntry_RegionalDestination(target)))
        {
        case HORIZON_ENTRY_OK:
            return (struct HorizonJournalHint){sJournalStatusPassReady, sJournalNextTakeTheFerryAtThePort};
        case HORIZON_ENTRY_CAPACITY:
            return (struct HorizonJournalHint){sJournalStatusTravelLocked, sJournalNextTransferListFull};
        case HORIZON_ENTRY_LOCKED:
            return (struct HorizonJournalHint){sJournalStatusTravelLocked, sJournalNextSeeYourProfessorBackHome};
        default:
            break;
        }
    }
    if (from == HORIZON_REGION_JOHTO)
        return (struct HorizonJournalHint){sJournalStatusPassReady, sJournalNextVisitOlivineHarbor};
    if (from == HORIZON_REGION_KANTO)
        return (struct HorizonJournalHint){sJournalStatusPassReady, sJournalNextVisitVermilionHarbor};
    return (struct HorizonJournalHint){sJournalStatusPassReady, sJournalNextTalkToTheLocalFerryStaff};
}

static struct HorizonJournalHint JournalJohto(u8 badges)
{
    const u8 region = HORIZON_REGION_JOHTO;

    if (badges == 0xFF)
        return JournalIndigo();
    if (!(badges & 1))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_PROLOGUE))
        {
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER))
                return (struct HorizonJournalHint){sJournalStatusNewJourney, sJournalNextChooseAPartnerAtElmSLab};
            if (!HorizonSave_GetFlag(region, HORIZON_M2B_FLAG_MYSTERY_EGG) || !FlagGet(FLAG_SYS_POKEDEX_GET))
                return (struct HorizonJournalHint){sJournalStatusPartnerChosen, sJournalNextSeeMrPokemonOnRoute30};
            if (HorizonSave_GetStartRegion() == region && !HorizonSave_GetTrainerDefeated(region, TRAINER_SILVER))
                return (struct HorizonJournalHint){sJournalStatusEggReceived, sJournalNextReturnThroughCherrygroveCity};
            return (struct HorizonJournalHint){sJournalStatusEggReceived, sJournalNextTakeTheEggToElm};
        }
        if (!HorizonSave_GetFlag(region, HORIZON_M2B_FLAG_FLASH))
            return (struct HorizonJournalHint){sJournalStatusEggDelivered, sJournalNextGetFlashAtopSproutTower};
        return (struct HorizonJournalHint){sJournalStatusFlashLearned, sJournalNextFaceFalknerInVioletCity};
    }
    if (!(badges & 2))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_PROTON))
            return (struct HorizonJournalHint){sJournalStatusVioletGymWon, sJournalNextBeatProtonInSlowpokeWell};
        return (struct HorizonJournalHint){sJournalStatusWellCleared, sJournalNextFaceBugsyInAzaleaTown};
    }
    if (!(badges & 4))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_CUT))
            return (struct HorizonJournalHint){sJournalStatusAzaleaGymWon, sJournalNextGetCutInIlexForest};
        return (struct HorizonJournalHint){sJournalStatusCutLearned, sJournalNextFaceWhitneyInGoldenrodCity};
    }
    if (!(badges & 8))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_BOTTLE))
            return (struct HorizonJournalHint){sJournalStatusGoldenrodGymWon, sJournalNextGetTheBottleAtTheFlowerShop};
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_SUDOWOODO))
            return (struct HorizonJournalHint){sJournalStatusBottleReady, sJournalNextWaterSudowoodoOnRoute36};
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_BURNED_RIVAL))
            return (struct HorizonJournalHint){sJournalStatusRoute36Clear, sJournalNextFaceYourRivalInBurnedTower};
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_BEASTS))
            return (struct HorizonJournalHint){sJournalStatusRivalBeaten, sJournalNextExploreTheBurnedTowerCellar};
        return (struct HorizonJournalHint){sJournalStatusBeastsRoaming, sJournalNextFaceMortyInEcruteakCity};
    }
    if (!(badges & 32))
    {
        bool8 amphyHealed = HorizonSave_GetFlag(region, HORIZON_M4_FLAG_JASMINE);

        if (!amphyHealed && HorizonSave_GetFlag(region, HORIZON_M4_FLAG_POTION))
            return (struct HorizonJournalHint){sJournalStatusMedicineReady, sJournalNextTakeItToAmphyInTheLighthouse};
        if (!(badges & 16) && !HorizonSave_HasFieldAction(HORIZON_ACTION_SURF)
            && !HorizonSave_GetFlag(region, HORIZON_M4_FLAG_SURF))
            return (struct HorizonJournalHint){sJournalStatusEcruteakGymWon, sJournalNextSurf};
        if (!amphyHealed && HorizonSave_GetFlag(region, HORIZON_M4_FLAG_AMPHY))
            return (struct HorizonJournalHint){sJournalStatusAmphyIsIll, sJournalNextGetMedicineInCianwoodCity};
    }
    if (!(badges & 16))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_CIANWOOD_SWITCH))
            return (struct HorizonJournalHint){sJournalStatusCianwoodGym, sJournalNextHitTheCianwoodGymSwitch};
        return (struct HorizonJournalHint){sJournalStatusSwitchOn, sJournalNextFaceChuckInCianwoodCity};
    }
    if (!(badges & 32))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_JASMINE))
            return (struct HorizonJournalHint){sJournalStatusOlivineCity, sJournalNextVisitAmphyInTheLighthouse};
        return (struct HorizonJournalHint){sJournalStatusAmphyHealed, sJournalNextFaceJasmineInOlivineCity};
    }
    if (!(badges & 64))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_RAGE))
            return (struct HorizonJournalHint){sJournalStatusMahoganyTown, sJournalNextInvestigateTheLakeOfRage};
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_PETREL))
            return (struct HorizonJournalHint){sJournalStatusLakeExplored, sJournalNextFindPetrelInTheRocketHideout};
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_ARIANA))
            return (struct HorizonJournalHint){sJournalStatusPetrelBeaten, sJournalNextFaceArianaInTheHideout};
        if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_SIGNAL))
        {
            for (u16 flag = FLAG_HIDE_HORIZON_ELECTRODE_1; flag <= FLAG_HIDE_HORIZON_ELECTRODE_6; flag++)
                if (FlagGet(flag))
                    return (struct HorizonJournalHint){sJournalStatusArianaBeaten, sJournalNextElectrode};
            return (struct HorizonJournalHint){sJournalStatusArianaBeaten, sJournalNextStopTheSignalInTheHideout};
        }
        return (struct HorizonJournalHint){sJournalStatusSignalStopped, sJournalNextFacePryceInMahoganyTown};
    }
    if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_ROCKET_CLIMAX))
        return (struct HorizonJournalHint){sJournalStatusSevenBadges, sJournalNextFreeGoldenrodRadioTower};
    if (!HorizonSave_GetFlag(region, HORIZON_M4_FLAG_CLAIR))
        return (struct HorizonJournalHint){sJournalStatusRoute44Open, sJournalNextFaceClairInBlackthornCity};
    return (struct HorizonJournalHint){sJournalStatusClairBeaten, sJournalNextVisitTheShrineInDragonSDen};
}

static struct HorizonJournalHint JournalKanto(u8 badges)
{
    const u8 region = HORIZON_REGION_KANTO;

    if (badges == 0xFF)
        return JournalIndigo();
    if (!(badges & 1))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER) || !HorizonSave_GetFlag(region, HORIZON_ENTRY_PROLOGUE))
            return (struct HorizonJournalHint){sJournalStatusNewJourney, sJournalNextVisitProfOakSLabInPalletTown};
        return (struct HorizonJournalHint){sJournalStatusPartnerChosen, sJournalNextFaceBrockInPewterCity};
    }
    if (!(badges & 2))
        return (struct HorizonJournalHint){sJournalStatusPewterGymWon, sJournalNextFaceMistyInCeruleanCity};
    if (!(badges & 4))
    {
        if (!HorizonField_CanUseActionInMap(HORIZON_ACTION_CUT, MAP_GROUP(MAP_VERMILION_CITY), MAP_NUM(MAP_VERMILION_CITY)))
            return (struct HorizonJournalHint){sJournalStatusCeruleanGymWon, sJournalNextGetCutOnTheSSAqua};
        if (!HorizonSave_GetFlag(region, HORIZON_KANTO_SURGE_SWITCH))
            return (struct HorizonJournalHint){sJournalStatusVermilionGym, sJournalNextFindBothGymSwitches};
        return (struct HorizonJournalHint){sJournalStatusSwitchesOn, sJournalNextFaceLtSurgeInVermilionCity};
    }
    // The energy episode is independent of Silph. Never gate the League
    // on the train or point back to Snorlax after all eight Gym wins.
    if (!HorizonSave_GetFlag(region, HORIZON_KANTO_SNORLAX)
        && (HorizonSave_GetFlag(region, HORIZON_KANTO_THEFT) || (badges & 32)))
    {
        if (HorizonSave_GetFlag(region, HORIZON_KANTO_EXPANSION))
            return (struct HorizonJournalHint){sJournalStatusRadioUpgraded, sJournalNextWakeSnorlaxOnRoute11};
        if (HorizonSave_GetFlag(region, HORIZON_KANTO_POWER))
            return (struct HorizonJournalHint){sJournalStatusPowerRestored, sJournalNextVisitLavenderRadioTower};
        if (HorizonSave_GetFlag(region, HORIZON_KANTO_PART))
            return (struct HorizonJournalHint){sJournalStatusPartFound, sJournalNextReturnToThePowerPlant};
        if (HorizonSave_GetFlag(region, HORIZON_KANTO_THEFT))
            return (struct HorizonJournalHint){sJournalStatusPartStolen, sJournalNextSearchTheCeruleanGymPool};
        return (struct HorizonJournalHint){sJournalStatusPowerOutage, sJournalNextVisitThePowerPlantManager};
    }
    if (!(badges & 32) && ((badges & 24) == 24 || HorizonSave_GetFlag(region, HORIZON_KANTO_POSTER)))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_KANTO_SILPH))
        {
            if (HorizonSave_GetFlag(region, HORIZON_KANTO_CARD_KEY))
                return (struct HorizonJournalHint){sJournalStatusCardKeyReady, sJournalNextFreeSilphCoInSaffronCity};
            if (HorizonSave_GetFlag(region, HORIZON_KANTO_HIDEOUT))
                return (struct HorizonJournalHint){sJournalStatusHideoutCleared, sJournalNextFindTheCardKeyAtSilphCo};
            if (HorizonSave_GetFlag(region, HORIZON_KANTO_LIFT_KEY))
                return (struct HorizonJournalHint){sJournalStatusLiftKeyReady, sJournalNextClearTheRocketHideout};
            if (HorizonSave_GetFlag(region, HORIZON_KANTO_POSTER))
                return (struct HorizonJournalHint){sJournalStatusHideoutOpen, sJournalNextFindTheLiftKeyInTheHideout};
            if (HorizonSave_GetFlag(region, HORIZON_KANTO_MOON))
                return (struct HorizonJournalHint){sJournalStatusMtMoonClear, sJournalNextCheckTheCeladonGameCornerPoster};
            return (struct HorizonJournalHint){sJournalStatusTeamRocket, sJournalNextExploreMtMoon};
        }
        return (struct HorizonJournalHint){sJournalStatusSilphCoFree, sJournalNextFaceSabrinaInSaffronCity};
    }
    if (!(badges & 8))
        return (struct HorizonJournalHint){sJournalStatusCeladonCity, sJournalNextFaceErikaAtCeladonGym};
    if (!(badges & 16))
        return (struct HorizonJournalHint){sJournalStatusFuchsiaCity, sJournalNextFaceJanineAtFuchsiaGym};
    if (!(badges & 64))
        return (struct HorizonJournalHint){sJournalStatusSeafoamIslands, sJournalNextFaceBlaineAtSeafoamIslands};
    return (struct HorizonJournalHint){sJournalStatusSevenBadges, sJournalNextFaceBlueInViridianCity};
}

static struct HorizonJournalHint JournalHoenn(u8 badges)
{
    const u8 region = HORIZON_REGION_HOENN;

    if (HorizonSave_GetQualificationMask() & (1 << HORIZON_QUALIFICATION_HOENN))
        return (struct HorizonJournalHint){sJournalStatusEmeraldSeal, sJournalNextCheckTheWorldStadium};
    if (!(badges & 1))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_PROLOGUE))
        {
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_TRUCK_FINISHED))
                return (struct HorizonJournalHint){sJournalStatusMovingDay, sJournalNextLeaveTheMovingTruck};
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER))
                return (struct HorizonJournalHint){sJournalStatusLittlerootTown, sJournalNextHelpProfBirchOnRoute101};
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_BIRCH_RESCUED))
                return (struct HorizonJournalHint){sJournalStatusPartnerChosen, sJournalNextRescueBirchOnRoute101};
            return (struct HorizonJournalHint){sJournalStatusBirchRescued, sJournalNextVisitTheLabInLittlerootTown};
        }
        return (struct HorizonJournalHint){sJournalStatusRustboroCity, sJournalNextFaceRoxanneAtRustboroGym};
    }
    if (!FlagGet(FLAG_DELIVERED_DEVON_GOODS) && !(badges & 4))
    {
        if (FlagGet(FLAG_RETURNED_DEVON_GOODS))
            return (struct HorizonJournalHint){sJournalStatusDevonGoods, sJournalNextDeliverTheGoodsInSlateportCity};
        if (FlagGet(FLAG_RECOVERED_DEVON_GOODS))
            return (struct HorizonJournalHint){sJournalStatusGoodsRecovered, sJournalNextReturnToDevonInRustboroCity};
        if (FlagGet(FLAG_DEVON_GOODS_STOLEN))
            return (struct HorizonJournalHint){sJournalStatusGoodsStolen, sJournalNextSearchRusturfTunnel};
        return (struct HorizonJournalHint){sJournalStatusRustboroGymWon, sJournalNextFollowTheThiefInRustboroCity};
    }
    if (!(badges & 16) && HorizonM4_CountHoennBadges() >= 4)
        return (struct HorizonJournalHint){sJournalStatusFourBadges, sJournalNextSeeNormanInPetalburgCity};
    if (!(badges & 2))
        return (struct HorizonJournalHint){sJournalStatusDewfordTown, sJournalNextFaceBrawlyAtDewfordGym};
    if (!(badges & 4))
        return (struct HorizonJournalHint){sJournalStatusMauvilleCity, sJournalNextFaceWattsonAtMauvilleGym};
    if (!(badges & 8))
        return (struct HorizonJournalHint){sJournalStatusLavaridgeTown, sJournalNextFaceFlanneryAtLavaridgeGym};
    if (!(badges & 32))
    {
        if (!FlagGet(FLAG_RECEIVED_DEVON_SCOPE))
            return (struct HorizonJournalHint){sJournalStatusNormanBeaten, sJournalNextSeeStevenOnRoute120};
        return (struct HorizonJournalHint){sJournalStatusDevonScopeReady, sJournalNextFaceWinonaInFortreeCity};
    }
    if (!(badges & 64))
        return (struct HorizonJournalHint){sJournalStatusMossdeepCity, sJournalNextFaceTateAndLizaAtTheGym};
    if (!(badges & 128))
    {
        u16 state = VarGet(VAR_SOOTOPOLIS_CITY_STATE);
        if (state == 0)
        {
            if (!FlagGet(FLAG_DEFEATED_MAGMA_SPACE_CENTER))
                return (struct HorizonJournalHint){sJournalStatusMossdeepGymWon, sJournalNextGoToMossdeepSpaceCenter};
            if (!HorizonSave_HasFieldAction(HORIZON_ACTION_DIVE))
                return (struct HorizonJournalHint){sJournalStatusSpaceCenterSafe, sJournalNextGetDiveFromStevenInMossdeep};
            return (struct HorizonJournalHint){sJournalStatusDiveReady, sJournalNextDiveOnRoute128ToSeafloorCavern};
        }
        if (state < 5)
        {
            if (!FlagGet(FLAG_WALLACE_GOES_TO_SKY_PILLAR))
                return (struct HorizonJournalHint){sJournalStatusWeatherCrisis, sJournalNextVisitTheCaveOfOriginInSootopolis};
            return (struct HorizonJournalHint){sJournalStatusWeatherCrisis, sJournalNextClimbSkyPillarOnRoute131};
        }
        if (state == 5)
            return (struct HorizonJournalHint){sJournalStatusSkyPillarVisited, sJournalNextSeeTheLeadersInSootopolisCity};
        return (struct HorizonJournalHint){sJournalStatusCrisisOver, sJournalNextFaceJuanInSootopolisCity};
    }
    return (struct HorizonJournalHint){sJournalStatusEightBadges, sJournalNextWinTheLeagueInEverGrandeCity};
}

// Ordered local receipts from sinnoh_campaign.EVENTS. The mural precedes
// Cyrus and 197 (encounter resolved), not 196 (caught), opens the spring.
static struct HorizonJournalHint JournalSinnoh(u8 badges)
{
    const u8 region = HORIZON_REGION_SINNOH;

    if ((HorizonSave_GetQualificationMask() & (1 << HORIZON_QUALIFICATION_SINNOH))
        || HorizonSave_GetFlag(region, 203))
        return (struct HorizonJournalHint){sJournalStatusPlatinumSeal, sJournalNextCheckTheWorldStadium};
    if (badges == 0xFF)
    {
        if (VarGet(SINNOH_LEAGUE_VAR) == SINNOH_HALL_PENDING)
            return (struct HorizonJournalHint){sJournalStatusLeagueWon, sJournalNextEnterTheHallOfFame};
        return (struct HorizonJournalHint){sJournalStatusEightBadges, sJournalNextWinTheSinnohLeague};
    }
    if (!(badges & 1))
    {
        if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_PROLOGUE))
        {
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_TV_WATCHED))
                return (struct HorizonJournalHint){sJournalStatusNewJourney, sJournalNextWatchTvInTwinleafTown};
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_BARRY_VISITED))
                return (struct HorizonJournalHint){sJournalStatusTvReport, sJournalNextVisitBarryInTwinleafTown};
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_STARTER))
                return (struct HorizonJournalHint){sJournalStatusBarryVisited, sJournalNextCheckTheCaseAtLakeVerity};
            if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_BARRY_BATTLED))
                return (struct HorizonJournalHint){sJournalStatusPartnerChosen, sJournalNextBattleBarryAtTheLake};
            return (struct HorizonJournalHint){sJournalStatusBarryBattled, sJournalNextSeeRowanInSandgemTown};
        }
        if (!HorizonSave_GetFlag(region, 128))
            return (struct HorizonJournalHint){sJournalStatusSandgemLab, sJournalNextFindRoarkInOreburghMine};
        return (struct HorizonJournalHint){sJournalStatusRoarkFound, sJournalNextFaceRoarkInOreburghCity};
    }
    if (!(badges & 2))
    {
        if (!HorizonSave_GetFlag(region, 132))
            return (struct HorizonJournalHint){sJournalStatusOreburghGymWon, sJournalNextHelpRowanInJubilifeCity};
        if (!HorizonSave_GetFlag(region, 133))
            return (struct HorizonJournalHint){sJournalStatusJubilifeSafe, sJournalNextGoToFloaromaMeadow};
        if (!HorizonSave_GetFlag(region, 134))
            return (struct HorizonJournalHint){sJournalStatusFirstGruntBeaten, sJournalNextWinTheWorksKeyInTheMeadow};
        if (!HorizonSave_GetFlag(region, 135))
            return (struct HorizonJournalHint){sJournalStatusWorksKeyReady, sJournalNextFaceMarsAtValleyWindworks};
        if (!HorizonSave_GetFlag(region, 136))
            return (struct HorizonJournalHint){sJournalStatusWindworksSafe, sJournalNextMeetCherylInEternaForest};
        if (!HorizonSave_GetFlag(region, 204))
            return (struct HorizonJournalHint){sJournalStatusWithCheryl, sJournalNextLeaveEternaForestTogether};
        return (struct HorizonJournalHint){sJournalStatusForestCrossed, sJournalNextFaceGardeniaInEternaCity};
    }
    if (!(badges & 4))
    {
        if (!HorizonSave_GetFlag(region, 137))
            return (struct HorizonJournalHint){sJournalStatusEternaGymWon, sJournalNextFaceJupiterInEternaCity};
        return (struct HorizonJournalHint){sJournalStatusJupiterBeaten, sJournalNextFaceFantinaInHearthomeCity};
    }
    if (!(badges & 8))
        return (struct HorizonJournalHint){sJournalStatusHearthomeGymWon, sJournalNextFaceMayleneInVeilstoneCity};
    if (!HorizonSave_GetFlag(region, HORIZON_SINNOH_DEX_RECOVERED))
        return (struct HorizonJournalHint){sJournalStatusVeilstoneGymWon, sJournalNextRecoverThePokedexInVeilstone};
    if (!(badges & 16))
        return (struct HorizonJournalHint){sJournalStatusPokedexSafe, sJournalNextFaceWakeInPastoriaCity};
    if (!(badges & 32) || !HorizonSave_GetFlag(region, HORIZON_SINNOH_CYRUS_CELESTIC))
    {
        if (!HorizonSave_GetFlag(region, 139))
            return (struct HorizonJournalHint){sJournalStatusPastoriaGymWon, sJournalNextFindTheGruntInPastoriaCity};
        if (!HorizonSave_GetFlag(region, 140))
            return (struct HorizonJournalHint){sJournalStatusChaseStarted, sJournalNextChaseTheGruntOnRoute213};
        if (!HorizonSave_GetFlag(region, 141))
            return (struct HorizonJournalHint){sJournalStatusGruntBeaten, sJournalNextSeeCynthiaAtValorLakefront};
        if (!HorizonSave_GetFlag(region, 142))
            return (struct HorizonJournalHint){sJournalStatusMedicineReady, sJournalNextHelpPsyduckOnRoute210};
        if (!HorizonSave_GetFlag(region, 143))
            return (struct HorizonJournalHint){sJournalStatusRoute210Clear, sJournalNextGetTheOldCharmOnRoute210};
        if (!HorizonSave_GetFlag(region, 144))
            return (struct HorizonJournalHint){sJournalStatusOldCharmReady, sJournalNextDefendTheRuinsInCelesticTown};
        if (!HorizonSave_GetFlag(region, 146))
            return (struct HorizonJournalHint){sJournalStatusRuinsSafe, sJournalNextStudyTheMuralInCelesticTown};
        if (!HorizonSave_GetFlag(region, HORIZON_SINNOH_CYRUS_CELESTIC))
            return (struct HorizonJournalHint){sJournalStatusMuralSeen, sJournalNextFaceCyrusInTheRuins};
        if (!HorizonSave_HasFieldAction(HORIZON_ACTION_SURF))
            return (struct HorizonJournalHint){sJournalStatusCyrusBeaten, sJournalNextGetSurfFromTheElderInCelestic};
        return (struct HorizonJournalHint){sJournalStatusSurfReady, sJournalNextCrossRoute218ToCanalaveGym};
    }
    if (!(badges & 64))
    {
        if (!HorizonSave_GetFlag(region, 147))
            return (struct HorizonJournalHint){sJournalStatusCanalaveGymWon, sJournalNextGoToCanalaveLibrary3F};
        if (!HorizonSave_GetFlag(region, 148))
            return (struct HorizonJournalHint){sJournalStatusLibraryVisited, sJournalNextFaceSaturnInValorCavern};
        if (!HorizonSave_GetFlag(region, 149))
            return (struct HorizonJournalHint){sJournalStatusSaturnBeaten, sJournalNextFaceMarsAtLakeVerity};
        return (struct HorizonJournalHint){sJournalStatusLakeVeritySafe, sJournalNextFaceCandiceInSnowpointCity};
    }
    if (!HorizonSave_GetFlag(region, 150) && !HorizonSave_HasFieldAction(HORIZON_ACTION_ROCK_CLIMB))
        return (struct HorizonJournalHint){sJournalStatusSnowpointGymWon, sJournalNextFindRockClimbOnRoute217};
    if (!HorizonSave_GetFlag(region, 150))
        return (struct HorizonJournalHint){sJournalStatusClimbReady, sJournalNextVisitLakeAcuity};
    if (!HorizonSave_GetFlag(region, 151))
        return (struct HorizonJournalHint){sJournalStatusLakeVisited, sJournalNextGetTheKeyAtVeilstoneWarehouse};
    if (!HorizonSave_GetFlag(region, 156))
        return (struct HorizonJournalHint){sJournalStatusStorageKeyReady, sJournalNextFindTheGalacticKeyDownstairs};
    if (!HorizonSave_GetFlag(region, 201))
        return (struct HorizonJournalHint){sJournalStatusGalacticKeyReady, sJournalNextAttendTheGalacticHqAssembly};
    if (!HorizonSave_GetFlag(region, 157))
        return (struct HorizonJournalHint){sJournalStatusSpeechHeard, sJournalNextFaceCyrusOnGalacticHq4F};
    if (!HorizonSave_GetFlag(region, 158))
        return (struct HorizonJournalHint){sJournalStatusCyrusBeaten, sJournalNextFaceSaturnInTheControlRoom};
    if (!HorizonSave_GetFlag(region, 159))
        return (struct HorizonJournalHint){sJournalStatusSaturnBeaten, sJournalNextFreeTheTrioAtTheConsole};
    if (!HorizonSave_GetFlag(region, 174))
        return (struct HorizonJournalHint){sJournalStatusTrioFreed, sJournalNextFaceTheGruntsAtSpearPillar};
    if (!HorizonSave_GetFlag(region, 175))
        return (struct HorizonJournalHint){sJournalStatusGruntsBeaten, sJournalNextJoinBarryAtSpearPillar};
    if (!HorizonSave_GetFlag(region, 197))
    {
        if (!HorizonSave_GetFlag(region, 192) || !HorizonSave_GetFlag(region, 193) || !HorizonSave_GetFlag(region, 194))
            return (struct HorizonJournalHint){sJournalStatusDistortionWorld, sJournalNextMoveAllThreeBoulders};
        if (!HorizonSave_GetFlag(region, 195))
            return (struct HorizonJournalHint){sJournalStatusBouldersMoved, sJournalNextFaceCyrusInTheDistortionWorld};
        if (!HorizonSave_GetFlag(region, 200))
            return (struct HorizonJournalHint){sJournalStatusCyrusBeaten, sJournalNextTalkToCynthiaInTheDistortionWorld};
        return (struct HorizonJournalHint){sJournalStatusCynthiaVisited, sJournalNextMeetGiratinaInTheDistortionWorld};
    }
    if (!HorizonSave_GetFlag(region, 198))
        return (struct HorizonJournalHint){sJournalStatusCrisisOver, sJournalNextSeeCynthiaAtSendoffSpring};
    if (!HorizonSave_GetFlag(region, 199))
        return (struct HorizonJournalHint){sJournalStatusSpringVisited, sJournalNextSeeRowanInSandgemTown};
    return (struct HorizonJournalHint){sJournalStatusSunyshoreOpen, sJournalNextFaceVolknerInSunyshoreCity};
}

struct HorizonJournalHint ResolveJournalHint(u8 landmark)
{
    u8 home = HorizonSave_GetStartRegion();
    u8 from = HorizonWorld_GetRegionForMap(MAP_GROUP(CurrentMap()), MAP_NUM(CurrentMap()));
    u8 badges = HorizonSave_GetBadges(landmark);

    if (landmark == HORIZON_M5_LANDMARK_STADIUM)
        return JournalStadium();
    if (landmark == HORIZON_M5_LANDMARK_INDIGO)
        return JournalIndigo();
    if (landmark != from && HorizonEntry_IsEnabled()
        && ((landmark == home && HorizonEntry_IsGuest(from) && !HorizonEntry_HasDiscoveredPier(from))
            || (landmark != home && !badges && !HorizonSave_GetFlag(landmark, HORIZON_ENTRY_ARRIVED))))
        return JournalTravel(from, landmark, home);

    switch (landmark)
    {
    case HORIZON_REGION_JOHTO:
        return JournalJohto(badges);
    case HORIZON_REGION_KANTO:
        return JournalKanto(badges);
    case HORIZON_REGION_HOENN:
        return JournalHoenn(badges);
    case HORIZON_REGION_SINNOH:
        return JournalSinnoh(badges);
    default:
        return JournalIndigo();
    }
}

struct WorldMapPoint
{
    u8 x, y;
};

struct WorldMapLabel
{
    u8 left, top;
    u32 tiles[6 * 2 * 8];
};

#include "horizon_m5_world_map_points.h"

static const u32 sWorldMapTiles[] = INCBIN_U32("graphics/horizon_world_map/tiles.4bpp");
static const u16 sWorldMapTilemap[] = INCBIN_U16("graphics/horizon_world_map/map.bin");
static const u16 sWorldMapPalette[] = INCBIN_U16("graphics/horizon_world_map/palette.gbapal");
static const u16 sWorldMapTextPalette[16] =
{
    [0] = RGB(2, 5, 8),
    [2] = RGB(31, 30, 26),
    [3] = RGB(5, 13, 16),
    [4] = RGB(19, 25, 23),
    [5] = RGB(30, 24, 13),
};

static const struct BgTemplate sWorldMapBgs[] =
{
    {.bg = 0, .charBaseIndex = 2, .mapBaseIndex = 30, .priority = 0},
    {.bg = 1, .charBaseIndex = 0, .mapBaseIndex = 31, .priority = 3},
};

static const struct WindowTemplate sWorldMapWindows[] =
{
    {.bg = 0, .tilemapLeft = 1, .tilemapTop = 16, .width = 28, .height = 4, .paletteNum = 15, .baseBlock = 1},
    {.bg = 0, .width = 6, .height = 2, .paletteNum = 15, .baseBlock = 1 + 28 * 4},
    DUMMY_WIN_TEMPLATE
};

enum { WORLD_MAP_CURSOR_TAG = 6 };

static const u32 sWorldMapCursorTiles[] =
{
    0x22222200, 0x11111120, 0x22223312, 0x00002312, 0x00000212, 0x00000212, 0x00000212, 0x00000212,
    0x00222222, 0x02111111, 0x21332222, 0x21320000, 0x21200000, 0x21200000, 0x21200000, 0x21200000,
    0x00000212, 0x00000212, 0x00000212, 0x00000212, 0x00002312, 0x22223312, 0x11111120, 0x22222200,
    0x21200000, 0x21200000, 0x21200000, 0x21200000, 0x21320000, 0x21332222, 0x02111111, 0x00222222,
};

static const u16 sWorldMapCursorColors[16] = {0, RGB(31, 26, 4), RGB(2, 4, 8), RGB(31, 31, 27)};
static const struct SpriteSheet sWorldMapCursorSheet =
{
    sWorldMapCursorTiles, sizeof(sWorldMapCursorTiles), WORLD_MAP_CURSOR_TAG
};
static const struct SpritePalette sWorldMapCursorPalette =
{
    sWorldMapCursorColors, WORLD_MAP_CURSOR_TAG
};
static const struct OamData sWorldMapCursorOam =
{
    .shape = SPRITE_SHAPE(16x16),
    .size = SPRITE_SIZE(16x16),
    .priority = 1
};
static const struct SpriteTemplate sWorldMapCursorTemplate =
{
    .tileTag = WORLD_MAP_CURSOR_TAG,
    .paletteTag = WORLD_MAP_CURSOR_TAG,
    .oam = &sWorldMapCursorOam,
    .anims = gDummySpriteAnimTable,
    .affineAnims = gDummySpriteAffineAnimTable,
    .callback = SpriteCallbackDummy
};

static const u8 sWorldMapCycle[] =
{
    HORIZON_M5_LANDMARK_JOHTO, HORIZON_M5_LANDMARK_INDIGO, HORIZON_M5_LANDMARK_KANTO,
    HORIZON_M5_LANDMARK_HOENN, HORIZON_M5_LANDMARK_SINNOH, HORIZON_M5_LANDMARK_STADIUM
};

static MainCallback sWorldMapReturn;
static u8 sWorldMapLandmark;
static u8 sWorldMapPlayerLandmark;
static u8 sWorldMapCursor;
// Preserve the World Map BSS word boundary across LTO partitions.
static ALIGNED(4) u8 sWorldMapAction;
static EWRAM_DATA struct HorizonM5WorldMapStatus sWorldMapStatus;

enum
{
    WORLD_MAP_STAY,
    WORLD_MAP_HELP,
    WORLD_MAP_DETAIL,
    WORLD_MAP_BACK
};

static void DrawWorldMapStatus(void)
{
    const struct WorldMapLabel *label = &sWorldMapLabels[sWorldMapLandmark];
    const struct WorldMapPoint *point = &sWorldMapPoints[sWorldMapLandmark];
    static const u8 gold[] = {0, 5, 3, 0};
    static const u8 cream[] = {0, 2, 3, 0};
    static const u8 mint[] = {0, 4, 3, 0};
    const u8 *cycle = COMPOUND_STRING("L/R   START: HELP");
    const u8 *controls = sWorldMapLandmark == HORIZON_M5_LANDMARK_STADIUM
                       ? COMPOUND_STRING("B: BACK") : COMPOUND_STRING("A: MAP   B: BACK");

    if (sWorldMapCursor < MAX_SPRITES)
    {
        gSprites[sWorldMapCursor].x = point->x;
        gSprites[sWorldMapCursor].y = point->y;
    }
    // Move just the highlighted lettering. The base chart and its white
    // routes, peaks, and unselected labels remain untouched on BG1.
    ClearWindowTilemap(1);
    SetWindowAttribute(1, WINDOW_TILEMAP_LEFT, label->left);
    SetWindowAttribute(1, WINDOW_TILEMAP_TOP, label->top);
    CopyToWindowPixelBuffer(1, label->tiles, sizeof(label->tiles), 0);
    PutWindowTilemap(1);
    CopyWindowToVram(1, COPYWIN_FULL);
    FillWindowPixelBuffer(0, PIXEL_FILL(0));
    if (sWorldMapAction == WORLD_MAP_HELP)
    {
        struct HorizonJournalHint hint = ResolveJournalHint(sWorldMapLandmark);
        const u8 *back = COMPOUND_STRING("START: BACK");

        AddTextPrinterParameterized3(0, FONT_SMALL, 3, 3, gold, TEXT_SKIP_DRAW, hint.status);
        if (hint.status == sJournalStatusTitles)
        {
            u8 count[4];
            ConvertIntToDecimalStringN(count, HorizonM5_GetTitleCount(), STR_CONV_MODE_LEFT_ALIGN, 3);
            AddTextPrinterParameterized3(0, FONT_SMALL, 3 + GetStringWidth(FONT_SMALL, hint.status, 0),
                                         3, gold, TEXT_SKIP_DRAW, count);
        }
        AddTextPrinterParameterized3(0, FONT_SMALL, 221 - GetStringWidth(FONT_SMALL, back, 0),
                                     3, mint, TEXT_SKIP_DRAW, back);
        AddTextPrinterParameterized3(0, FONT_SMALL, 3, 17, cream, TEXT_SKIP_DRAW, hint.next);
        CopyWindowToVram(0, COPYWIN_GFX);
        return;
    }
    HorizonM5_FormatWorldMapStatus(sWorldMapLandmark, &sWorldMapStatus);
    AddTextPrinterParameterized3(0, FONT_NORMAL, 3, 3, gold, TEXT_SKIP_DRAW, sWorldMapStatus.title);
    AddTextPrinterParameterized3(0, FONT_SMALL, 224 - 3 - GetStringWidth(FONT_SMALL, cycle, 0),
                                 4, mint, TEXT_SKIP_DRAW, cycle);
    AddTextPrinterParameterized3(0, FONT_SMALL, 3, 17, cream, TEXT_SKIP_DRAW, sWorldMapStatus.detail);
    AddTextPrinterParameterized3(0, FONT_SMALL, 224 - 3 - GetStringWidth(FONT_SMALL, controls, 0),
                                 17, mint, TEXT_SKIP_DRAW, controls);
    CopyWindowToVram(0, COPYWIN_GFX);
}

static u8 WorldMapCycle(s8 step)
{
    for (u8 i = 0; i < ARRAY_COUNT(sWorldMapCycle); i++)
        if (sWorldMapCycle[i] == sWorldMapLandmark)
            return sWorldMapCycle[(i + ARRAY_COUNT(sWorldMapCycle) + step) % ARRAY_COUNT(sWorldMapCycle)];
    return HORIZON_M5_LANDMARK_JOHTO;
}

static u8 WorldMapNeighbor(s8 dx, s8 dy)
{
    u8 nearest = sWorldMapLandmark;
    u32 best = UINT32_MAX;
    for (u8 i = 0; i < ARRAY_COUNT(sWorldMapPoints); i++)
    {
        s16 x = sWorldMapPoints[i].x - sWorldMapPoints[sWorldMapLandmark].x;
        s16 y = sWorldMapPoints[i].y - sWorldMapPoints[sWorldMapLandmark].y;
        s16 forward = x * dx + y * dy;
        s16 sideways = x * dy + y * dx;
        u32 distance = forward * forward + 4 * sideways * sideways;
        if (forward > 0 && distance < best)
        {
            nearest = i;
            best = distance;
        }
    }
    return nearest;
}

static void VBlankCB_WorldMap(void)
{
    LoadOam();
    ProcessSpriteCopyRequests();
    TransferPlttBuffer();
}

static void CB2_WorldMap(void)
{
    u8 next = sWorldMapLandmark;

    if (!UpdatePaletteFade())
    {
        if (sWorldMapAction == WORLD_MAP_DETAIL || sWorldMapAction == WORLD_MAP_BACK)
        {
            FreeAllWindowBuffers();
            SetVBlankCallback(NULL);
            if (sWorldMapAction == WORLD_MAP_DETAIL)
            {
                bool8 indigo = sWorldMapLandmark == HORIZON_M5_LANDMARK_INDIGO;
                u8 region = sWorldMapLandmark;
                if (indigo)
                    region = HorizonWorld_GetRegionForMap(MAP_GROUP(CurrentMap()), MAP_NUM(CurrentMap()))
                             == HORIZON_REGION_KANTO ? HORIZON_REGION_KANTO : HORIZON_REGION_JOHTO;
                HorizonM5_OpenRegionalMap(region, indigo);
            }
            else
                SetMainCallback2(sWorldMapReturn);
            return;
        }

        if (JOY_NEW(B_BUTTON | SELECT_BUTTON))
            sWorldMapAction = WORLD_MAP_BACK;
        else if (JOY_NEW(START_BUTTON))
        {
            sWorldMapAction = sWorldMapAction == WORLD_MAP_HELP ? WORLD_MAP_STAY : WORLD_MAP_HELP;
            DrawWorldMapStatus();
        }
        else if (gMain.newKeysRaw & L_BUTTON)
            next = WorldMapCycle(-1);
        else if (gMain.newKeysRaw & R_BUTTON)
            next = WorldMapCycle(1);
        else if (JOY_NEW(A_BUTTON) && sWorldMapLandmark != HORIZON_M5_LANDMARK_STADIUM)
            sWorldMapAction = WORLD_MAP_DETAIL;
        else if (JOY_REPEAT(DPAD_LEFT))
            next = WorldMapNeighbor(-1, 0);
        else if (JOY_REPEAT(DPAD_RIGHT))
            next = WorldMapNeighbor(1, 0);
        else if (JOY_REPEAT(DPAD_UP))
            next = WorldMapNeighbor(0, -1);
        else if (JOY_REPEAT(DPAD_DOWN))
            next = WorldMapNeighbor(0, 1);

        if (sWorldMapAction == WORLD_MAP_DETAIL || sWorldMapAction == WORLD_MAP_BACK)
        {
            PlaySE(SE_SELECT);
            BeginNormalPaletteFade(PALETTES_ALL, 0, 0, 16, RGB_BLACK);
        }
        else if (next != sWorldMapLandmark)
        {
            PlaySE(SE_SELECT);
            sWorldMapLandmark = next;
            DrawWorldMapStatus();
        }
    }
    AnimateSprites();
    BuildOamBuffer();
    DoScheduledBgTilemapCopiesToVram();
}

static void CB2_InitWorldMap(void)
{
    SetVBlankCallback(NULL);
    SetGpuReg(REG_OFFSET_DISPCNT, 0);
    SetGpuReg(REG_OFFSET_BLDCNT, 0);
    ClearDma3Requests();
    ClearScheduledBgCopiesToVram();
    ResetBgsAndClearDma3BusyFlags(0);
    ResetSpriteData();
    FreeAllSpritePalettes();
    ResetPaletteFade();
    DeactivateAllTextPrinters();
    InitBgsFromTemplates(0, sWorldMapBgs, ARRAY_COUNT(sWorldMapBgs));
    ChangeBgX(0, 0, BG_COORD_SET);
    ChangeBgY(0, 0, BG_COORD_SET);
    ChangeBgX(1, 0, BG_COORD_SET);
    ChangeBgY(1, 0, BG_COORD_SET);
    // The affine Fly map uses this block for opaque tiles. BG0's empty
    // window entries need a transparent tile when it becomes a text layer.
    CpuFill16(0, (void *)BG_CHAR_ADDR(2), 32);
    CpuCopy16(sWorldMapTiles, (void *)BG_CHAR_ADDR(0), sizeof(sWorldMapTiles));
    CpuCopy16(sWorldMapTilemap, (void *)BG_SCREEN_ADDR(31), sizeof(sWorldMapTilemap));
    LoadPalette(sWorldMapPalette, BG_PLTT_ID(0), sizeof(sWorldMapPalette));
    LoadPalette(sWorldMapTextPalette, BG_PLTT_ID(15), sizeof(sWorldMapTextPalette));
    InitWindows(sWorldMapWindows);
    PutWindowTilemap(0);

    LoadSpriteSheet(&sWorldMapCursorSheet);
    LoadSpritePalette(&sWorldMapCursorPalette);
    sWorldMapCursor = CreateSprite(&sWorldMapCursorTemplate, 0, 0, 0);
    if (sWorldMapPlayerLandmark < HORIZON_M5_LANDMARK_COUNT && !HorizonSinnoh_IsDistortionRealm())
    {
        const struct WorldMapPoint *point = &sWorldMapPoints[sWorldMapPlayerLandmark];
        HorizonM5_CreateWorldPlayerIcon(point->x, max(point->y - 15, 8));
    }

    sWorldMapAction = WORLD_MAP_STAY;
    DrawWorldMapStatus();
    CopyWindowToVram(0, COPYWIN_MAP);
    SetGpuRegBits(REG_OFFSET_DISPCNT, DISPCNT_OBJ_1D_MAP | DISPCNT_OBJ_ON);
    ShowBg(0);
    ShowBg(1);
    BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_BLACK);
    SetVBlankCallback(VBlankCB_WorldMap);
    SetMainCallback2(CB2_WorldMap);
}

void HorizonM5_ResumeWorldMap(void)
{
    SetMainCallback2(CB2_InitWorldMap);
}

void HorizonM5_OpenWorldMap(MainCallback returnTo)
{
    sWorldMapReturn = returnTo;
    sWorldMapPlayerLandmark = HorizonM5_WorldPlayerLandmark(MAP_GROUP(CurrentMap()), MAP_NUM(CurrentMap()));
    sWorldMapLandmark = sWorldMapPlayerLandmark < HORIZON_M5_LANDMARK_COUNT
                     ? sWorldMapPlayerLandmark : HORIZON_M5_LANDMARK_JOHTO;
    HorizonM5_ResumeWorldMap();
}

const u8 *HorizonM5_DifficultyName(u8 mode)
{
    static const u8 *const names[] = {
        [HORIZON_DIFFICULTY_NORMAL] = COMPOUND_STRING("NORMAL"),
        [HORIZON_DIFFICULTY_STORY] = COMPOUND_STRING("STORY"),
        [HORIZON_DIFFICULTY_HARD] = COMPOUND_STRING("HARD"),
        [HORIZON_DIFFICULTY_EXPERT] = COMPOUND_STRING("EXPERT"),
    };
    return names[mode];
}

void HorizonM5_FormatCareerBadges(u8 *line)
{
    AppendBadgeCount(StringCopy(line, COMPOUND_STRING("BADGES  ")), HorizonSave_GetTotalBadges(),
                     COMPOUND_STRING("/32"));
}

void HorizonM5_FormatCareerSummary(u8 lines[HORIZON_M5_CAREER_LINE_COUNT][HORIZON_M5_CAREER_LINE_LENGTH])
{
    const u8 *regionLimit = COMPOUND_STRING("/8");
    const u8 *earned = COMPOUND_STRING("OK");
    const u8 *missing = COMPOUND_STRING("--");
    u8 qualifications = HorizonSave_GetQualificationCount();
    u8 mask = HorizonSave_GetQualificationMask();
    u8 *line;

    HorizonM5_FormatCareerBadges(lines[HORIZON_M5_CAREER_BADGES]);
    line = StringCopy(lines[HORIZON_M5_CAREER_JOHTO_KANTO], COMPOUND_STRING("JOHTO "));
    line = AppendBadgeCount(line, __builtin_popcount(HorizonSave_GetBadges(HORIZON_REGION_JOHTO)), regionLimit);
    line = StringCopy(line, COMPOUND_STRING("   KANTO "));
    AppendBadgeCount(line, __builtin_popcount(HorizonSave_GetBadges(HORIZON_REGION_KANTO)), regionLimit);
    line = StringCopy(lines[HORIZON_M5_CAREER_HOENN_SINNOH], COMPOUND_STRING("HOENN "));
    line = AppendBadgeCount(line, __builtin_popcount(HorizonSave_GetBadges(HORIZON_REGION_HOENN)), regionLimit);
    line = StringCopy(line, COMPOUND_STRING("   SINNOH "));
    AppendBadgeCount(line, __builtin_popcount(HorizonSave_GetBadges(HORIZON_REGION_SINNOH)), regionLimit);

    line = StringCopy(lines[HORIZON_M5_CAREER_TARGET], COMPOUND_STRING("TARGET LEVEL   T = "));
    ConvertIntToDecimalStringN(line, HorizonRules_Target(HorizonSave_GetTotalBadges(), qualifications),
                               STR_CONV_MODE_LEFT_ALIGN, 2);
    line = StringCopy(lines[HORIZON_M5_CAREER_QUALIFICATIONS], COMPOUND_STRING("QUALIFICATIONS  "));
    line = ConvertIntToDecimalStringN(line, qualifications, STR_CONV_MODE_LEFT_ALIGN, 1);
    StringCopy(line, COMPOUND_STRING("/3"));
    line = StringCopy(lines[HORIZON_M5_CAREER_EARNED], COMPOUND_STRING("RED "));
    line = StringCopy(line, mask & (1 << HORIZON_QUALIFICATION_RED) ? earned : missing);
    line = StringCopy(line, COMPOUND_STRING("   HOENN "));
    line = StringCopy(line, mask & (1 << HORIZON_QUALIFICATION_HOENN) ? earned : missing);
    line = StringCopy(line, COMPOUND_STRING("   SINNOH "));
    StringCopy(line, mask & (1 << HORIZON_QUALIFICATION_SINNOH) ? earned : missing);

    line = StringCopy(lines[HORIZON_M5_CAREER_WORLD_TITLES], COMPOUND_STRING("WORLD TITLES  "));
    ConvertIntToDecimalStringN(line, HorizonM5_GetTitleCount(), STR_CONV_MODE_LEFT_ALIGN, 3);
    line = StringCopy(lines[HORIZON_M5_CAREER_EXP_SHARE], COMPOUND_STRING("EXP. SHARE  "));
    StringCopy(line, !HorizonRules_HasExpShare() ? COMPOUND_STRING("LOCKED")
                     : HorizonSave_GetExpShareEnabled() ? COMPOUND_STRING("ON") : COMPOUND_STRING("OFF"));
}

u16 HorizonM5_ProfessorTitleTier(void)
{
    u16 map = CurrentMap();
    u8 region = HorizonWorld_GetRegionForMap(MAP_GROUP(map), MAP_NUM(map));
    if (!HorizonSave_GetFlag(region, HORIZON_ENTRY_PROLOGUE))
        return 0;
    // Elm and Oak issue the home Travel Pass before recognizing a title.
    if (region == HorizonSave_GetStartRegion() && (region == HORIZON_REGION_JOHTO || region == HORIZON_REGION_KANTO)
        && !HorizonSave_GetFlag(region, HORIZON_ENTRY_PASS))
        return 0;
    return HorizonM5_CareerTitleTier();
}

void HorizonM5_SpecialQualificationStatus(void)
{
    static const u8 earned[] = _("earned");
    static const u8 missing[] = _("missing");
    u8 mask = HorizonM5_GetMissingQualificationMask();

    StringCopy(gStringVar1, mask & (1 << HORIZON_QUALIFICATION_RED) ? missing : earned);
    StringCopy(gStringVar2, mask & (1 << HORIZON_QUALIFICATION_HOENN) ? missing : earned);
    StringCopy(gStringVar3, mask & (1 << HORIZON_QUALIFICATION_SINNOH) ? missing : earned);
}

u16 HorizonM5_SpecialBoard(void)
{
    if (!HorizonM5_HasAllQualifications() || FindDeparture(CurrentMap()) == NULL)
        return FALSE;
    HorizonM3_RememberLastHealLocation();
    VarSet(VAR_HORIZON_WORLD_RETURN, CurrentMap());
    SetLastHealLocationWarp(HEAL_LOCATION_HORIZON_WORLD_STADIUM);
    SetWarpDestination(HORIZON_M5_STADIUM_GROUP, HORIZON_M5_PLAZA_MAP_NUM, WARP_ID_NONE, PLAZA_PIER_X, PLAZA_PIER_Y);
    DoWarp();
    ResetInitialPlayerAvatarState();
    return TRUE;
}

static bool8 ClimbLandingFree(s16 x, s16 y)
{
    // HideFollowerForFieldEffect can leave the invisible follower on
    // the takeoff square until the player takes their next normal step.
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        const struct ObjectEvent *object = &gObjectEvents[i];
        if (object->active && object->localId != OBJ_EVENT_ID_FOLLOWER
         && object->currentCoords.x == x + MAP_OFFSET && object->currentCoords.y == y + MAP_OFFSET)
            return FALSE;
    }
    return TRUE;
}

bool8 HorizonM5_CanStartClimb(void)
{
    static const struct { u16 map; u8 x, y, endX, endY; } faces[] =
    {
#include "horizon_m123_climbs.h"
    };
    u16 map = CurrentMap();
    if (HorizonWorld_GetRegionForMap(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum)
        != HORIZON_REGION_SINNOH)
        return TRUE;

    s16 x = gSaveBlock1Ptr->pos.x, y = gSaveBlock1Ptr->pos.y;
    u8 dir = GetPlayerFacingDirection();
    for (u32 i = 0; i < ARRAY_COUNT(faces); i++)
    {
        if (faces[i].map != map)
            continue;
        bool8 vertical = faces[i].x == faces[i].endX;
        if (x == faces[i].x && y == faces[i].y && dir == (vertical ? DIR_SOUTH : DIR_EAST))
            return ClimbLandingFree(faces[i].endX, faces[i].endY);
        if (x == faces[i].endX && y == faces[i].endY && dir == (vertical ? DIR_NORTH : DIR_WEST))
            return ClimbLandingFree(faces[i].x, faces[i].y);
    }
    return FALSE;
}

// A bit per changed template, including old IDs whose coordinates changed.
// Never treat intervening story objects or the entire map as newly appended.
static u32 RestoredFieldObjects(u16 map)
{
    switch (map)
    {
#include "horizon_m123_objects.h"
#include "horizon_m24_objects.h"
    }
    return 0;
}

// Local IDs selected by the final M5 projection. This is separate from the
// append boundary: an in-place replacement may be anywhere in the prefix.
static u64 DonorObjects(u16 map)
{
    // A three-region switch exceeds the Thumb-1 branch range with GCC 13.
    static const struct
    {
        u16 map;
        u64 mask;
    } changes[] =
    {
#include "horizon_m14_objects.h"
    };
    for (u32 i = 0; i < ARRAY_COUNT(changes); i++)
        if (changes[i].map == map)
            return changes[i].mask;
    return 0;
}

static u64 ItemObjects(u16 map)
{
    static const struct
    {
        u16 map;
        u64 mask;
    } changes[] =
    {
#include "horizon_m15_objects.h"
    };
    for (u32 i = 0; i < ARRAY_COUNT(changes); i++)
        if (changes[i].map == map)
            return changes[i].mask;
    return 0;
}

#include "horizon_m15_flags.h"

// Only repeatable purchases may bypass the reusable TM sale restriction.
bool8 HorizonM5_IsShopTM(u16 item)
{
    switch (item)
    {
    case ITEM_TM13:
    case ITEM_TM17:
    case ITEM_TM24:
    case ITEM_TM26:
    case ITEM_TM29:
    case ITEM_TM30:
    case ITEM_TM31:
    case ITEM_TM35:
    case ITEM_TM40:
    case ITEM_TM44:
        return TRUE;
    default:
        return FALSE;
    }
}

// 26 finite families plus Manaphy until Phione is registered. Eevee fills
// all eight slots, so iteration is bounded even when there is no terminator.
static const u16 sUniqueFamilies[][8] =
{
    { SPECIES_BULBASAUR, SPECIES_IVYSAUR, SPECIES_VENUSAUR },
    { SPECIES_CHARMANDER, SPECIES_CHARMELEON, SPECIES_CHARIZARD },
    { SPECIES_SQUIRTLE, SPECIES_WARTORTLE, SPECIES_BLASTOISE },
    { SPECIES_CHIKORITA, SPECIES_BAYLEEF, SPECIES_MEGANIUM },
    { SPECIES_CYNDAQUIL, SPECIES_QUILAVA, SPECIES_TYPHLOSION },
    { SPECIES_TOTODILE, SPECIES_CROCONAW, SPECIES_FERALIGATR },
    { SPECIES_TREECKO, SPECIES_GROVYLE, SPECIES_SCEPTILE },
    { SPECIES_TORCHIC, SPECIES_COMBUSKEN, SPECIES_BLAZIKEN },
    { SPECIES_MUDKIP, SPECIES_MARSHTOMP, SPECIES_SWAMPERT },
    { SPECIES_TURTWIG, SPECIES_GROTLE, SPECIES_TORTERRA },
    { SPECIES_CHIMCHAR, SPECIES_MONFERNO, SPECIES_INFERNAPE },
    { SPECIES_PIPLUP, SPECIES_PRINPLUP, SPECIES_EMPOLEON },
    { SPECIES_OMANYTE, SPECIES_OMASTAR },
    { SPECIES_KABUTO, SPECIES_KABUTOPS },
    { SPECIES_AERODACTYL },
    { SPECIES_LILEEP, SPECIES_CRADILY },
    { SPECIES_ANORITH, SPECIES_ARMALDO },
    { SPECIES_CRANIDOS, SPECIES_RAMPARDOS },
    { SPECIES_SHIELDON, SPECIES_BASTIODON },
    { SPECIES_PORYGON, SPECIES_PORYGON2, SPECIES_PORYGON_Z },
    { SPECIES_BELDUM, SPECIES_METANG, SPECIES_METAGROSS },
    { SPECIES_DRIFLOON, SPECIES_DRIFBLIM },
    { SPECIES_EEVEE, SPECIES_VAPOREON, SPECIES_JOLTEON, SPECIES_FLAREON,
      SPECIES_ESPEON, SPECIES_UMBREON, SPECIES_LEAFEON, SPECIES_GLACEON },
    { SPECIES_MANAPHY, SPECIES_PHIONE },
    { SPECIES_RIOLU, SPECIES_LUCARIO },
    { SPECIES_TOGEPI, SPECIES_TOGETIC, SPECIES_TOGEKISS },
    { SPECIES_TYROGUE, SPECIES_HITMONLEE, SPECIES_HITMONCHAN, SPECIES_HITMONTOP },
};

static bool8 InFamily(const u16 *family, u16 species)
{
    for (u32 i = 0; i < ARRAY_COUNT(sUniqueFamilies[0]) && family[i]; i++)
        if (family[i] == species)
            return TRUE;
    return FALSE;
}

static bool8 HasFamilyMon(struct BoxPokemon *mon, const u16 *family)
{
    // A Phione Egg cannot replace Manaphy as a parent.
    if (family[0] == SPECIES_MANAPHY)
        return GetBoxMonData(mon, MON_DATA_SPECIES) == SPECIES_MANAPHY;
    // SPECIES, unlike SPECIES_OR_EGG, identifies the hatchling too.
    return GetBoxMonData(mon, MON_DATA_SANITY_HAS_SPECIES)
        && InFamily(family, GetBoxMonData(mon, MON_DATA_SPECIES));
}

bool8 HorizonM5_IsLastUniqueFamilyMon(struct BoxPokemon *target, bool8 isParty, u8 partySlot, u8 boxId, u8 boxPos)
{
    if (!GetBoxMonData(target, MON_DATA_SANITY_HAS_SPECIES))
        return FALSE;
    u16 species = GetBoxMonData(target, MON_DATA_SPECIES);
    for (u32 f = 0; f < ARRAY_COUNT(sUniqueFamilies); f++)
    {
        const u16 *family = sUniqueFamilies[f];
        if (!InFamily(family, species))
            continue;

        u32 i;
        for (i = 0; i < ARRAY_COUNT(sUniqueFamilies[0]) && family[i]; i++)
            if (!GetSetPokedexFlag(SpeciesToNationalPokedexNum(family[i]), FLAG_GET_CAUGHT))
                break;
        if (i == ARRAY_COUNT(sUniqueFamilies[0]) || !family[i])
            return FALSE;

        // Party slots can be sparse while the PC is open.
        for (i = 0; i < PARTY_SIZE; i++)
            if ((!isParty || i != partySlot) && HasFamilyMon(&gParties[B_TRAINER_PLAYER][i].box, family))
                return FALSE;
        for (u8 box = 0; box < TOTAL_BOXES_COUNT; box++)
            for (u8 pos = 0; pos < IN_BOX_COUNT; pos++)
                if ((isParty || box != boxId || pos != boxPos) && HasFamilyMon(GetBoxedMonPtr(box, pos), family))
                    return FALSE;
        for (i = 0; i < DAYCARE_MON_COUNT; i++)
            if (HasFamilyMon(&gSaveBlock1Ptr->daycare.mons[i].mon, family))
                return FALSE;
        return TRUE;
    }
    return FALSE;
}

bool8 HorizonM5_IsQuestItem(u16 item)
{
    switch (item)
    {
    case ITEM_ROOT_FOSSIL:
    case ITEM_CLAW_FOSSIL:
    case ITEM_HELIX_FOSSIL:
    case ITEM_DOME_FOSSIL:
    case ITEM_OLD_AMBER:
    case ITEM_SKULL_FOSSIL:
    case ITEM_ARMOR_FOSSIL:
    case ITEM_ODD_KEYSTONE:
        return TRUE;
    default:
        return FALSE;
    }
}

static bool8 HasItemAnywhere(u16 item)
{
    if (CheckBagHasItem(item, 1) || CheckPCHasItem(item, 1))
        return TRUE;
    for (u8 i = 0; i < min(gPartiesCount[B_TRAINER_PLAYER], PARTY_SIZE); i++)
        if (GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_HELD_ITEM) == item)
            return TRUE;
    for (u8 box = 0; box < TOTAL_BOXES_COUNT; box++)
        for (u8 slot = 0; slot < IN_BOX_COUNT; slot++)
            if (GetBoxMonDataAt(box, slot, MON_DATA_SANITY_HAS_SPECIES)
                && GetBoxMonDataAt(box, slot, MON_DATA_HELD_ITEM) == item)
                return TRUE;
    for (u8 i = 0; i < DAYCARE_MON_COUNT; i++)
    {
        struct BoxPokemon *mon = &gSaveBlock1Ptr->daycare.mons[i].mon;
        if (GetBoxMonData(mon, MON_DATA_SPECIES) != SPECIES_NONE
            && GetBoxMonData(mon, MON_DATA_HELD_ITEM) == item)
            return TRUE;
    }
    return FALSE;
}

u16 HorizonM5_HasSharedGift(void)
{
    return FlagGet(gSpecialVar_0x8005) || HasItemAnywhere(gSpecialVar_0x8004);
}

// Fossils use the permanent caught bit. The tower script checks its own
// completion flag before passing SPECIES_NONE for the Keystone.
static bool8 NeedsQuestItem(u16 item, u16 species)
{
    return (species == SPECIES_NONE || !GetSetPokedexFlag(SpeciesToNationalPokedexNum(species), FLAG_GET_CAUGHT))
        && !HasItemAnywhere(item);
}

u16 HorizonM5_NeedsQuestItem(void)
{
    return NeedsQuestItem(gSpecialVar_0x8004, gSpecialVar_0x8005);
}

u16 HorizonM5_MissingHoennFossil(void)
{
    bool8 root = FlagGet(FLAG_CHOSE_ROOT_FOSSIL);
    bool8 claw = FlagGet(FLAG_CHOSE_CLAW_FOSSIL);
    // Hidden even on a new save. Route 111 clears it after the tower falls.
    bool8 underpass = FlagGet(FLAG_HIDE_DESERT_UNDERPASS_FOSSIL);
    // Devon uses 1 for Root and 2 for Claw, both in progress and ready.
    u16 pending = VarGet(VAR_FOSSIL_RESURRECTION_STATE) ? VarGet(VAR_WHICH_FOSSIL_REVIVED) : 0;

    if ((root || (claw && underpass)) && pending != 1 && NeedsQuestItem(ITEM_ROOT_FOSSIL, SPECIES_LILEEP))
        return ITEM_ROOT_FOSSIL;
    if ((claw || (root && underpass)) && pending != 2 && NeedsQuestItem(ITEM_CLAW_FOSSIL, SPECIES_ANORITH))
        return ITEM_CLAW_FOSSIL;
    return ITEM_NONE;
}

u16 HorizonM5_CanReceiveJohtoShare(void)
{
    return HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_RAGE)
        || __builtin_popcount(HorizonSave_GetBadges(HORIZON_REGION_JOHTO)) >= 4;
}

u16 HorizonM5_HasItemfinder(void)
{
    return FlagGet(HORIZON_M15_ITEMFINDER) || CheckBagHasItem(ITEM_ITEMFINDER, 1)
        || CheckPCHasItem(ITEM_ITEMFINDER, 1);
}

// Both the inspection and the two Itemfinder search paths use these gates.
// Locked treasures are not collected bits and never modify the save.
bool8 HorizonM5_HiddenItemUnavailable(u16 flagId)
{
    if (flagId == HORIZON_M15_ROUTE12 || flagId == HORIZON_M15_ROUTE16)
    {
        if (!HorizonSave_GetFlag(HORIZON_REGION_KANTO, HORIZON_KANTO_SNORLAX))
            return TRUE;
    }
    if (flagId == HORIZON_M15_VIRIDIAN && !HorizonSave_HasBadge(HORIZON_REGION_KANTO, 7))
        return TRUE;
    return FlagGet(flagId);
}

static u8 FirstAppendedObject(u8 count)
{
    u16 map = CurrentMap();
    switch (map)
    {
#include "horizon_m83_kanto_objects.h"
#include "horizon_m84_johto_objects.h"
#include "horizon_m85_sinnoh_objects.h"
    }
    if (map == MAP_HORIZON_WORLD_STADIUM_HALL_OF_CHAMPIONS)
        return 1; // Slot one belongs to the original attendant.
    // Freeze the first released extension, independent of later appends.
    if (map == MAP_SINNOH_SPEAR_PILLAR)
        return 10;
    if (map == MAP_SLATEPORT_CITY_HARBOR)
        return 9;
    if (FindDeparture(map) != NULL)
        return 1;
    return count;
}

// VAR_0x8004..7 are species, canonical floor, tier offset, and cap.
static u16 PrepareLegendaryBattle(enum Item item)
{
    u16 species = gSpecialVar_0x8004;
    u8 badges = HorizonSave_GetTotalBadges();
    u8 seals = HorizonSave_GetQualificationCount();
    // Keep early permanent catches independent of the difficulty setting.
    bool8 early = species == SPECIES_LUGIA || species == SPECIES_MEWTWO
               || species == SPECIES_ENTEI || species == SPECIES_RAIKOU || species == SPECIES_SUICUNE;
    u32 target = early
               ? HorizonRules_BaseTarget(badges, seals) : HorizonRules_Target(badges, seals);
    u32 level = HorizonRules_BoundedLevel(target, gSpecialVar_0x8005, gSpecialVar_0x8006, gSpecialVar_0x8007);
    if (level == HORIZON_RULES_INVALID || !HorizonRules_IsAllowedSpecies(species))
        return 0;

    CreateScriptedWildMon(species, level, item);
    return level;
}

u16 HorizonM5_MythicalLevel(void)
{
    u32 level = HorizonRules_MythicalLevel(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount(),
                                         gSpecialVar_0x8005, gSpecialVar_0x8006, gSpecialVar_0x8007);
    return level == HORIZON_RULES_INVALID ? 0 : level;
}

u16 HorizonM5_PrepareMythicalBattle(void)
{
    u16 level = HorizonM5_MythicalLevel();
    if (!level || !HorizonRules_IsAllowedSpecies(gSpecialVar_0x8004))
        return 0;
    CreateScriptedWildMon(gSpecialVar_0x8004, level, ITEM_NONE);
    return level;
}

u16 HorizonM5_PrepareLegendaryBattle(void)
{
    return PrepareLegendaryBattle(ITEM_NONE);
}

u16 HorizonM5_PrepareSouthernIslandBattle(void)
{
    u16 level = PrepareLegendaryBattle(ITEM_SOUL_DEW);
    if (level != 0)
    {
        u8 fateful = TRUE;
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_MODERN_FATEFUL_ENCOUNTER, &fateful);
    }
    return level;
}

u16 HorizonM5_GetSinnohStoryFlag(void)
{
    return gSpecialVar_0x8004 <= 0xFF
        && HorizonSave_GetFlag(HORIZON_REGION_SINNOH, gSpecialVar_0x8004);
}

static bool8 CoordsMatchTemplate(struct Coords16 coords, const struct ObjectEventTemplate *template)
{
    return coords.x == template->x + MAP_OFFSET && coords.y == template->y + MAP_OFFSET;
}

struct Coords16 HorizonM5_LargeFollowerOffset(const struct Sprite *sprite)
{
    if (sprite->callback != MovementType_FollowPlayer || sprite->centerToCornerVecY != -32
     || (sprite->oam.affineMode & ST_OAM_AFFINE_ON_MASK) || gPlayerAvatar.spriteId >= MAX_SPRITES)
        return (struct Coords16){0, 0};

    // Measure between feet. The 64px canvas is anchored nearer the top of
    // the screen than the player's 32px canvas, even on the same square.
    const struct Sprite *player = &gSprites[gPlayerAvatar.spriteId];
    s32 dx = sprite->x - player->x;
    s32 dy = sprite->y - sprite->centerToCornerVecY - (player->y - player->centerToCornerVecY);
    dx = max(-16, min(16, dx));
    dy = max(-16, min(16, dy));

    // Ease around corners with the walking sprites. Facing north, the lead
    // draws in front and needs room for its head below the trainer's shoes.
    return (struct Coords16){dx * 3 / 4, dy > 0 ? dy * 3 / 2 : dy / 2};
}

static void TuckFollower(struct ObjectEvent *follower)
{
    const struct ObjectEvent *player = &gObjectEvents[gPlayerAvatar.objectEventId];
    MoveObjectEventToMapCoords(follower, player->currentCoords.x, player->currentCoords.y);
    follower->initialCoords = player->currentCoords;
    follower->currentElevation = follower->previousElevation = player->currentElevation;
    follower->currentMetatileBehavior = follower->previousMetatileBehavior = player->currentMetatileBehavior;
    follower->invisible = TRUE;
}

bool8 HorizonM5_TuckFollowerForRestoredObject(struct ObjectEvent *follower)
{
    const struct ObjectEvent *player = &gObjectEvents[gPlayerAvatar.objectEventId];
    if (gMapHeader.events == NULL
     || (player->previousCoords.x == player->currentCoords.x && player->previousCoords.y == player->currentCoords.y))
        return FALSE;

    u8 count = gMapHeader.events->objectEventCount;
    u64 restored = RestoredFieldObjects(CurrentMap()) | DonorObjects(CurrentMap()) | ItemObjects(CurrentMap());
    u8 first = FirstAppendedObject(count);
    for (u8 i = 0; i < count; i++)
    {
        if (i < first && !(i < 64 && (restored & (1ULL << i))))
            continue;
        const struct ObjectEventTemplate *template = &gMapHeader.events->objectEvents[i];
        if (CoordsMatchTemplate(player->previousCoords, template) && !FlagGet(template->flagId))
        {
            // Camera updates spawn the restored actor as the player leaves.
            TuckFollower(follower);
            return TRUE;
        }
    }
    return FALSE;
}

static void SpawnAppendedObject(const struct ObjectEventTemplate *template, u8 mapNum, u8 mapGroup)
{
    if (FlagGet(template->flagId))
        return;

    u8 spawned = GetObjectEventIdByLocalIdAndMap(template->localId, mapNum, mapGroup);
    struct ObjectEvent *follower = NULL;
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        struct ObjectEvent *object = &gObjectEvents[i];
        if (!object->active || !CoordsMatchTemplate(object->currentCoords, template))
            continue;
        if (object->isPlayer)
            return;
        if (object->localId == OBJ_EVENT_ID_FOLLOWER)
            follower = object;
        else if (spawned == OBJECT_EVENTS_COUNT)
            return;
    }

    if (follower != NULL)
        TuckFollower(follower);
    if (spawned == OBJECT_EVENTS_COUNT)
        TrySpawnObjectEvent(template->localId, mapNum, mapGroup);
}

bool8 HorizonM5_ShouldSkipSavedMapView(void)
{
    u8 region = HorizonWorld_GetRegionForMap(gSaveBlock1Ptr->location.mapGroup,
                                             gSaveBlock1Ptr->location.mapNum);

    // Regional map scripts rebuild mutable tiles from their saved story state.
    // The native Hoenn facilities still use the saved viewport as map state.
    return !gMapHeader.mapLayout || !InsideLayout(gMapHeader.mapLayout, gSaveBlock1Ptr->pos)
        || region == HORIZON_REGION_SINNOH || region == HORIZON_REGION_KANTO
        || region == HORIZON_REGION_JOHTO || HorizonM4_ShouldSkipSavedMapView();
}

static bool8 SavedPlayerIsSurfing(void)
{
    u16 surfGfx = GetPlayerAvatarGraphicsIdByStateIdAndGender(
        PLAYER_AVATAR_STATE_SURFING, gSaveBlock2Ptr->playerGender);
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        if (gObjectEvents[i].active && gObjectEvents[i].isPlayer)
            return gObjectEvents[i].graphicsId == surfGfx;
    }
    return FALSE;
}

static u8 SelectSinnohGymExitWarp(void)
{
    extern bool8 HorizonSinnoh_IsGymMap(u16 map);
    u8 best = 0;
    s16 bestY = -1;
    for (u8 wi = 0; wi < gMapHeader.events->warpCount; wi++)
    {
        const struct WarpEvent *w = &gMapHeader.events->warps[wi];
        u16 dest = HorizonWorld_PackMapId(w->mapGroup, w->mapNum);
        if (!HorizonSinnoh_IsGymMap(dest))
            return wi;
        if (bestY < 0 || w->y > bestY)
        {
            best = wi;
            bestY = w->y;
        }
    }
    return best;
}

bool8 HorizonM5_TryRelocateLegacyJohtoContinue(void)
{
    extern bool8 HorizonSinnoh_IsGymMap(u16 map);
    u8 mapGroup = gSaveBlock1Ptr->location.mapGroup;
    u8 mapNum = gSaveBlock1Ptr->location.mapNum;
    u16 packed = HorizonWorld_PackMapId(mapGroup, mapNum);
    u8 region = HorizonWorld_GetRegionForMap(mapGroup, mapNum);
    s16 x = gSaveBlock1Ptr->pos.x;
    s16 y = gSaveBlock1Ptr->pos.y;
    const struct MapLayout *layout = gMapHeader.mapLayout;

    if ((region != HORIZON_REGION_JOHTO
         && region != HORIZON_REGION_SINNOH
         && packed != MAP_KANTO_ROUTE28_LINK)
        || layout == NULL)
        return FALSE;

    if (x >= 0 && y >= 0 && x < layout->width && y < layout->height
        && MapGridGetCollisionAt(x + MAP_OFFSET, y + MAP_OFFSET) == 0)
    {
        u8 elev = MapGridGetElevationAt(x + MAP_OFFSET, y + MAP_OFFSET);
        u16 beh = MapGridGetMetatileBehaviorAt(x + MAP_OFFSET, y + MAP_OFFSET);
        bool8 isWater = elev == 1 || MetatileBehavior_IsSurfableWaterOrUnderwater(beh);
        bool8 surfing = SavedPlayerIsSurfing();
        bool8 trappedPocket = packed == MAP_SINNOH_ROUTE219 && x <= 3
            && !HorizonField_CanUseActionHere(HORIZON_ACTION_SURF);
        if (isWater == surfing && !trappedPocket)
            return FALSE;
    }

    if (gMapHeader.events != NULL && gMapHeader.events->warpCount > 0)
    {
        u8 warpId = (region == HORIZON_REGION_SINNOH && HorizonSinnoh_IsGymMap(packed))
            ? SelectSinnohGymExitWarp() : 0;
        SetWarpDestination(mapGroup, mapNum, warpId, -1, -1);
        WarpIntoMap();
        ResetInitialPlayerAvatarState();
        return TRUE;
    }

    if (region == HORIZON_REGION_SINNOH)
    {
        switch (packed)
        {
        case MAP_SINNOH_ROUTE201:
            SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 32, 11);
            break;
        case MAP_SINNOH_ROUTE_202:
            SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 14, 17);
            break;
        case MAP_SINNOH_ROUTE219:
            SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 14, 13);
            break;
        case MAP_SINNOH_ROUTE_220:
            SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 31, 23);
            break;
        case MAP_SINNOH_ETERNA_FOREST_OUTSIDE:
            SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 34, 30);
            break;
        case MAP_SINNOH_ROUTE_223:
            SetWarpDestination(MAP_GROUP(MAP_SINNOH_SUNYSHORE_CITY), MAP_NUM(MAP_SINNOH_SUNYSHORE_CITY), 0, -1, -1);
            break;
        default:
            SetWarpDestination(MAP_GROUP(MAP_SINNOH_TWINLEAF_TOWN), MAP_NUM(MAP_SINNOH_TWINLEAF_TOWN), 0, -1, -1);
            break;
        }
        WarpIntoMap();
        ResetInitialPlayerAvatarState();
        return TRUE;
    }

    switch (packed)
    {
    case MAP_JOHTO_LAKE_OF_RAGE:
        SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 30, 38);
        break;
    case MAP_JOHTO_ROUTE39:
        SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 20, 27);
        break;
    case MAP_JOHTO_ROUTE45:
        SetWarpDestination(mapGroup, mapNum, WARP_ID_NONE, 20, 20);
        break;
    default:
        SetWarpDestination(MAP_GROUP(MAP_JOHTO_NEW_BARK_TOWN), MAP_NUM(MAP_JOHTO_NEW_BARK_TOWN), 0, -1, -1);
        break;
    }
    WarpIntoMap();
    ResetInitialPlayerAvatarState();
    return TRUE;
}

static bool8 SyncJohtoExecutiveFlag(u16 flag)
{
    u16 storyFlag;
    switch (flag)
    {
    case FLAG_HIDE_HORIZON_JOHTO_PROTON: storyFlag = HORIZON_M4_FLAG_PROTON; break;
    case FLAG_HIDE_HORIZON_JOHTO_PETREL: storyFlag = HORIZON_M4_FLAG_PETREL; break;
    case FLAG_HIDE_HORIZON_JOHTO_ARIANA: storyFlag = HORIZON_M4_FLAG_ARIANA; break;
    case FLAG_HIDE_HORIZON_JOHTO_ARCHER: storyFlag = HORIZON_M4_FLAG_ROCKET_CLIMAX; break;
    default: return FALSE;
    }

    if (HorizonSave_GetFlag(HORIZON_REGION_JOHTO, storyFlag))
        FlagSet(flag);
    else
        FlagClear(flag);
    return TRUE;
}

// A walk-up has no A-button selection. Trainer battle snippets still need
// both the script local ID and its live object slot (including temporary cast).
u16 HorizonM5_SelectInterceptActor(void)
{
    u8 id = GetObjectEventIdByLocalId(gSpecialVar_LastTalked);
    if (id == OBJECT_EVENTS_COUNT)
        return FALSE;
    gSelectedObjectEvent = id;
    return TRUE;
}

static bool8 BarryWaiting(u16 index)
{
    u16 saved = gSpecialVar_0x8004;
    gSpecialVar_0x8004 = index;
    bool8 ready = HorizonSinnoh_BarryReady();
    gSpecialVar_0x8004 = saved;
    return ready && !HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_SINNOH_BARRY_203 + index);
}

// Only called for completed player steps. Loading or resuming on a line is
// deliberately inert. Keep the incoming direction even after the player turns.
const u8 *HorizonM5_StepIntercept(u16 map, s16 x, s16 y, u8 dir)
{
#define SCENE(name) do { extern const u8 HorizonM122_##name[]; gSpecialVar_0x8008 = dir; return HorizonM122_##name; } while (0)
#define J(bit) HorizonSave_GetFlag(HORIZON_REGION_JOHTO, HORIZON_M4_FLAG_##bit)
#define S(bit) HorizonSave_GetFlag(HORIZON_REGION_SINNOH, bit)
#define SILVER_WON(place) HorizonM4_GetOpponentDefeated(HORIZON_REGION_JOHTO, TRAINER_HORIZON_JOHTO_SILVER_##place)
    switch (map)
    {
    case MAP_JOHTO_VICTORY_ROAD_GATEHOUSE:
    {
        bool8 east = !HorizonKanto_TransitionGate(map, MAP_ROUTE22);
        bool8 north = HorizonM4_HasIndigoLeagueBadges();
        if (x == 11 && y == 14)
        {
            if (dir == DIR_NORTH && !north && !east)
                SCENE(BadgesSouth);
            if (dir == DIR_SOUTH && HorizonKanto_TransitionGate(map, MAP_JOHTO_ROUTE26))
                SCENE(Johto);
        }
        if (dir == DIR_NORTH && (x == 10 || x == 11) && y == 6 && !north)
            SCENE(BadgesNorth);
        if (dir == DIR_WEST && x == 7 && y == 7 && !HorizonKanto_CanEnterMtSilver())
            SCENE(Silver);
        if (dir == DIR_EAST && x == 14 && y == 7 && !east && !north)
            SCENE(East);
        // Include the sideways step from the adjacent open mat.
        if (y == 8 && dir != DIR_NORTH)
        {
            if (x == 20 && !east)
                SCENE(Route22);
            if (x == 21 && !north)
                SCENE(Route23);
        }
        break;
    }
    case MAP_JOHTO_MAHOGANY_TOWN:
        if (dir == DIR_EAST && x == 30 && y >= 12 && y <= 14 && !J(ROCKET_CLIMAX))
            SCENE(Merchant);
        break;
    case MAP_JOHTO_BLACKTHORN_CITY:
        if (x == 26 && y == 13 && dir != DIR_SOUTH && !J(CLAIR))
            SCENE(Sage);
        break;
    case MAP_JOHTO_TIN_TOWER_1F:
        if (((x == 9 && y == 5 && dir != DIR_SOUTH) || (x == 9 && y == 4))
         && !FlagGet(FLAG_HORIZON_M93_RAINBOW_WING))
            SCENE(Monk);
        break;
    case MAP_JOHTO_ROCKET_HQ_B2F:
        if (dir == DIR_NORTH && y == 19 && x >= 14 && x <= 16 && !J(ARIANA))
        {
            if (!J(PETREL))
                SCENE(Petrel);
            SCENE(Ariana);
        }
        break;
    case MAP_JOHTO_AZALEA_TOWN:
        if (x == 11 && ((y == 17 && dir == DIR_WEST) || (y == 16 && dir == DIR_NORTH))
         && J(PROTON) && !SILVER_WON(AZALEA))
            SCENE(AzaleaSilver);
        break;
    case MAP_JOHTO_BURNED_TOWER_1F:
        if (!J(BURNED_RIVAL) && !SILVER_WON(BURNED_TOWER))
        {
            if (y == 12 && x >= 15 && x <= 17 && dir != DIR_SOUTH)
                SCENE(BurnedSilver);
            if (x == 24 && y == 10)
                SCENE(StairSilver);
        }
        break;
    case MAP_JOHTO_VICTORY_ROAD_3F:
        if (dir == DIR_NORTH && y == 7 && x >= 27 && x <= 29 && !SILVER_WON(VICTORY_ROAD))
            SCENE(RoadSilver);
        break;
    case MAP_SINNOH_SPEAR_PILLAR:
        if (dir == DIR_NORTH && x == 14 && y == 32 && !S(174))
        {
            if (!S(159))
                SCENE(SummitLocked);
            SCENE(SummitGrunts);
        }
        if (dir == DIR_NORTH && y == 30 && x >= 13 && x <= 15 && S(174) && !S(175))
            SCENE(SpearTag);
        break;
    case MAP_SINNOH_POKEMON_LEAGUE_NORTH_POKECENTER_1F:
        if (y == 2 && ((x == 9 && (dir == DIR_NORTH || dir == DIR_EAST)) || (x == 10 && dir == DIR_WEST)))
        {
            if (!HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_SINNOH_BARRY_LEAGUE))
            {
                if (!BarryWaiting(4))
                    SCENE(BarryLocked);
                SCENE(BarryLeague);
            }
            if (HorizonSinnoh_CampaignGate(map, MAP_SINNOH_POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM))
                SCENE(Registrar);
        }
        break;
    case MAP_SINNOH_SNOWPOINT_CITY:
        if (dir != DIR_SOUTH && y == 8 && (x == 16 || x == 17) && !S(203))
            SCENE(Temple);
        break;
    case MAP_SINNOH_ROUTE_205_SOUTH:
        if (dir == DIR_NORTH && y == 66 && x >= 14 && x <= 16 && !S(135))
            SCENE(Bridge);
        break;
    case MAP_SINNOH_VALOR_LAKEFRONT:
        if (dir == DIR_EAST && x == 52 && !S(199))
        {
            if (y == 39)
                SCENE(ValorNorth);
            if (y >= 57 && y <= 61)
                SCENE(ValorSouth);
        }
        break;
    case MAP_SINNOH_JUBILIFE_CITY:
        if (dir == DIR_NORTH && y == 4 && x >= 47 && x <= 52 && !S(132))
            SCENE(Jubilife);
        break;
    case MAP_SINNOH_ETERNA_FOREST:
        if (dir == DIR_NORTH && y == 79 && (x == 16 || x == 17) && S(135) && !S(136))
            SCENE(Cheryl);
        if (dir == DIR_EAST && x == 69 && (y == 26 || y == 27) && !S(136))
            SCENE(Forest);
        break;
    case MAP_SINNOH_GALACTIC_HQ_4F:
        if (dir == DIR_NORTH && y == 12 && (x == 9 || x == 10) && S(201) && !S(157))
            SCENE(HQCyrus);
        break;
    case MAP_SINNOH_GALACTIC_HQ_CONTROL_ROOM:
        if (dir == DIR_NORTH && y == 11 && (x == 9 || x == 10) && S(157) && !S(158))
            SCENE(HQSaturn);
        break;
    case MAP_SINNOH_FLOAROMA_MEADOW:
        if (dir == DIR_NORTH && y == 48 && (x == 10 || x == 11) && S(132) && !S(134))
        {
            if (!S(133))
                SCENE(MeadowGrunt);
            SCENE(WorksKey);
        }
        break;
    case MAP_SINNOH_ROUTE_206_CYCLING_ROAD_NORTH_GATE:
        if (dir == DIR_SOUTH && x == 4 && y == 7 && !HorizonM5_BikeOwnership())
            SCENE(Bike);
        break;
    case MAP_SINNOH_ROUTE_206_CYCLING_ROAD_SOUTH_GATE:
        if (dir == DIR_NORTH && (x == 4 || x == 5) && y == 3 && !HorizonM5_BikeOwnership())
            SCENE(Bike);
        break;
    case MAP_SINNOH_ROUTE_203:
        if (dir == DIR_EAST && x == 2 && y >= 19 && y <= 22 && S(235) && S(228) && BarryWaiting(0))
            SCENE(Barry203);
        break;
    case MAP_SINNOH_HEARTHOME_CITY:
        if (dir == DIR_EAST && x == 52 && y >= 43 && y <= 46 && BarryWaiting(1))
        {
            if (y <= 44)
                SCENE(BarryHearthomeSouth);
            SCENE(BarryHearthome);
        }
        break;
    case MAP_SINNOH_PASTORIA_CITY:
        // Include the short approach beside the Gym door from the east.
        if (y == 27 && x == 15 && dir == DIR_WEST && BarryWaiting(2))
            SCENE(BarryPastoriaDoor);
        if (y == 28 && x >= 14 && x <= 16 && dir != DIR_SOUTH && BarryWaiting(2))
            SCENE(BarryPastoria);
        break;
    case MAP_SINNOH_CANALAVE_CITY:
        if (dir == DIR_WEST && x == 14 && y >= 24 && y <= 26 && BarryWaiting(3))
            SCENE(BarryCanalave);
        break;
    }
    return NULL;
#undef SILVER_WON
#undef S
#undef J
#undef SCENE
}

static bool8 RefreshResident(u16 map, u8 localId)
{
    switch (map)
    {
    case MAP_JOHTO_GOLDENROD_CITY: return localId == 2 || localId == 7;
    case MAP_JOHTO_BURNED_TOWER_1F:
    case MAP_SSANNE_EXTERIOR:
    case MAP_SINNOH_VALLEY_WINDWORKS_OUTSIDE: return localId == 1;
    case MAP_SINNOH_PASTORIA_CITY: return localId == 13;
    case MAP_SINNOH_FLOAROMA_TOWN: return localId == 1 || localId == 2;
    case MAP_JOHTO_VICTORY_ROAD_GATEHOUSE: return localId == 2 || localId == 3;
    case MAP_SINNOH_ROUTE_206_CYCLING_ROAD_NORTH_GATE: return localId == 2 || localId == 3;
    case MAP_SINNOH_ROUTE_206_CYCLING_ROAD_SOUTH_GATE: return localId == 2;
    case MAP_SINNOH_SNOWPOINT_CITY: return localId == 5;
    }
    return FALSE;
}

void HorizonM5_RestoreContinueObjects(void)
{
    extern const u8 HorizonSinnoh_OldCharm[];

    if (gMapHeader.events == NULL || gMapHeader.events->objectEvents == NULL || gMapHeader.events->objectEventCount == 0)
        return;

    u8 mapNum = gSaveBlock1Ptr->location.mapNum;
    u8 mapGroup = gSaveBlock1Ptr->location.mapGroup;
    u8 region = HorizonWorld_GetRegionForMap(mapGroup, mapNum);
    u16 map = HorizonWorld_PackMapId(mapGroup, mapNum);
    if (map == MAP_SINNOH_SANDGEM_TOWN_ROWANS_LAB)
    {
        // Continue refreshes the templates before respawning the saved objects.
        // Local ID 2 was the retired debrief Rowan and has no current template.
        u8 id = GetObjectEventIdByLocalIdAndMap(2, mapNum, mapGroup);
        if (id != OBJECT_EVENTS_COUNT)
            RemoveObjectEvent(&gObjectEvents[id]);
    }
    // Older saves kept Red on the carpet even after the door opened.
    if (map == MAP_HORIZON_WORLD_STADIUM_GRAND_FINAL && HorizonM5_GetBracketState() == HORIZON_M5_HALL_PENDING)
    {
        u8 id = GetObjectEventIdByLocalIdAndMap(1, mapNum, mapGroup);
        s16 x = gSaveBlock1Ptr->pos.x == 8 ? 6 : 8;
        if (id != OBJECT_EVENTS_COUNT && gObjectEvents[id].currentCoords.x != MAP_OFFSET + 7)
            x = gObjectEvents[id].currentCoords.x - MAP_OFFSET;
        SetObjEventTemplateCoords(1, x, 5);
        if (id != OBJECT_EVENTS_COUNT && gObjectEvents[id].currentCoords.x != MAP_OFFSET + x)
        {
            struct ObjectEvent *follower = GetFollowerObject();
            if (follower != NULL && follower->currentCoords.x == x + MAP_OFFSET
             && follower->currentCoords.y == 5 + MAP_OFFSET)
                TuckFollower(follower);
            MoveObjectEventToMapCoords(&gObjectEvents[id], x + MAP_OFFSET, 5 + MAP_OFFSET);
        }
    }
    // Hoenn facilities can generate their own saved object templates.
    bool8 refreshExisting = region != HORIZON_REGION_HOENN && !HorizonM5_IsStadiumMap(mapGroup, mapNum);
    u8 count = min(gMapHeader.events->objectEventCount, OBJECT_EVENT_TEMPLATES_COUNT);
    u8 firstAppended = FirstAppendedObject(count);
    u64 items = ItemObjects(map);
    u64 donor = DonorObjects(map) | items;
    // Older saves have no templates for appended Sinnoh Berry trees.
    for (u8 i = 0; i < count; i++)
        if (region == HORIZON_REGION_SINNOH && gMapHeader.events->objectEvents[i].movementType == MOVEMENT_TYPE_BERRY_TREE_GROWTH)
            donor |= 1ULL << i;
    switch (map)
    {
#include "horizon_m161_objects.h"
#include "horizon_m163_objects.h"
#include "horizon_m164_objects.h"
    case MAP_JOHTO_ICE_PATH_B1F: donor |= 0x78; break; // appended local IDs 4..7
    }
    u64 restored = RestoredFieldObjects(map) | donor;
    // Vacate all old positions before filling any of them. Several donor
    // rocks exchange positions with another rock or with a resident.
    for (u8 i = 0; i < count && i < 64 && (restored >> i) != 0; i++)
    {
        if (!(restored & (1ULL << i)))
            continue;
        const struct ObjectEventTemplate *template = &gMapHeader.events->objectEvents[i];
        struct ObjectEventTemplate *saved = &gSaveBlock1Ptr->objectEventTemplates[i];
        u8 id = GetObjectEventIdByLocalIdAndMap(template->localId, mapNum, mapGroup);
        if (id != OBJECT_EVENTS_COUNT)
        {
            struct ObjectEvent *live = &gObjectEvents[id];
            // Map resume scripts can already have copied the ROM templates.
            // Compare the independent live state, including trainer metadata.
            if (!CoordsMatchTemplate(live->initialCoords, template) || FlagGet(template->flagId)
             || ((items & (1ULL << i)) && (template->x == -128 || !CoordsMatchTemplate(live->currentCoords, template)
                 || saved->flagId != template->flagId || saved->script != template->script))
             || ((donor & (1ULL << i))
              && (live->graphicsId != template->graphicsId || live->movementType != template->movementType
               || live->previousElevation != template->elevation
               || live->trainerType != template->trainerType
               || live->trainerRange_berryTreeId != template->trainerRange_berryTreeId
               || live->range.rangeX != template->movementRangeX || live->range.rangeY != template->movementRangeY)))
                RemoveObjectEvent(live);
        }
        *saved = *template;
    }
    for (u8 i = 0; i < count; i++)
    {
        const struct ObjectEventTemplate *template = &gMapHeader.events->objectEvents[i];
        struct ObjectEventTemplate *saved = &gSaveBlock1Ptr->objectEventTemplates[i];

        if (i < 64 && (restored & (1ULL << i)))
        {
            // Match TrySpawnObjectEvents. Offscreen objects must not take
            // scarce live slots on Continue (Ravaged Path has 27 templates).
            s16 dx = template->x - gSaveBlock1Ptr->pos.x;
            s16 dy = template->y - gSaveBlock1Ptr->pos.y;
            if (dx >= -MAP_OFFSET - 2 && dx <= MAP_OFFSET + 3 && dy >= -MAP_OFFSET && dy <= MAP_OFFSET + 2)
                SpawnAppendedObject(template, mapNum, mapGroup);
            continue;
        }

        if (refreshExisting && saved->localId == template->localId && template->kind == OBJ_KIND_NORMAL)
        {
            // Campaign sync can already have replaced the saved template.
            // Compare the restored live actor separately so it cannot block a door.
            u8 id = GetObjectEventIdByLocalIdAndMap(template->localId, mapNum, mapGroup);
            if (RefreshResident(map, template->localId)
             && (saved->x != template->x || saved->y != template->y || saved->movementType != template->movementType
              || (id != OBJECT_EVENTS_COUNT && (!CoordsMatchTemplate(gObjectEvents[id].currentCoords, template)
                                              || gObjectEvents[id].movementType != template->movementType))))
            {
                *saved = *template;
                if (id != OBJECT_EVENTS_COUNT)
                    RemoveObjectEvent(&gObjectEvents[id]);
                SpawnAppendedObject(template, mapNum, mapGroup);
                continue;
            }
            saved->graphicsId = template->graphicsId;
            saved->script = template->script;
            // Older saves stored flag 0 for these executives. Camera updates
            // use the saved template even after the resume script removes them.
            if (template->flagId == FLAG_TEMP_1
             && (map == MAP_MT_MOON_B2F || map == MAP_ROCKET_HIDEOUT_B4F || map == MAP_SILPH_CO_11F))
                saved->flagId = template->flagId;
            bool8 johtoExecutive = region == HORIZON_REGION_JOHTO && SyncJohtoExecutiveFlag(template->flagId);
            if (johtoExecutive)
                saved->flagId = template->flagId;
            u16 graphics = template->graphicsId;
            if (graphics >= OBJ_EVENT_GFX_VARS && graphics <= OBJ_EVENT_GFX_VAR_F)
                graphics = VarGetObjectEventGraphicsId(graphics - OBJ_EVENT_GFX_VARS);
            if (id != OBJECT_EVENTS_COUNT)
            {
                struct ObjectEvent *object = &gObjectEvents[id];
                // An older Route 210 save may still have Cynthia standing in the grass.
                if (map == MAP_SINNOH_ROUTE_210_SOUTH && template->script == HorizonSinnoh_OldCharm
                    && !CoordsMatchTemplate(object->currentCoords, template))
                {
                    RemoveObjectEvent(object);
                    SpawnAppendedObject(template, mapNum, mapGroup);
                    continue;
                }
                if (johtoExecutive && FlagGet(template->flagId))
                {
                    RemoveObjectEvent(object);
                    continue;
                }
                // Berries and wild encounters derive their graphics from live state.
                if (object->graphicsId != graphics && object->spriteId < MAX_SPRITES
                 && gSprites[object->spriteId].inUse
                 && object->movementType != MOVEMENT_TYPE_BERRY_TREE_GROWTH
                 && object->trainerType != TRAINER_TYPE_OW_WILD_ENCOUNTER)
                {
                    ObjectEventSetGraphicsId(object, graphics);
                    ObjectEventTurn(object, object->facingDirection);
                }
            }
        }

        if (i >= firstAppended)
        {
            // Keep the hide flag available to the camera spawner even after victory.
            if (saved->localId != template->localId)
                *saved = *template;
            SpawnAppendedObject(template, mapNum, mapGroup);
        }
    }
}

u16 HorizonM5_SpecialHasCharterPort(void)
{
    u16 region = gSpecialVar_0x8004;
    return region < HORIZON_REGION_COUNT && HorizonEntry_HasDiscoveredPier(region);
}

u16 HorizonM5_SpecialCharterReturn(void)
{
    u16 selected = gSpecialVar_0x8004;
    u16 current = CurrentMap();
    if (current != MAP_HORIZON_WORLD_STADIUM_LOBBY && current != MAP_HORIZON_WORLD_STADIUM_PLAZA)
        return FALSE;

    if (selected < HORIZON_REGION_COUNT && HorizonEntry_HasDiscoveredPier(selected))
    {
        HorizonM3_WarpToHarbor(selected);
        return TRUE;
    }

    const struct WorldDeparture *point = FindDeparture(VarGet(VAR_HORIZON_WORLD_RETURN));
    if (point == NULL)
    {
        u8 home = HorizonSave_GetStartRegion();
        HorizonM3_WarpToHarbor(home < HORIZON_REGION_COUNT ? home : HORIZON_REGION_JOHTO);
        return TRUE;
    }

    HorizonM3_RestoreRegionHeal(point->region);
    SetWarpDestination(MAP_GROUP(point->map), MAP_NUM(point->map), WARP_ID_NONE, point->x, point->y);
    DoWarp();
    ResetInitialPlayerAvatarState();
    return TRUE;
}

u16 HorizonM5_SpecialBeginBracket(void)
{
    return HorizonM5_BeginBracket(gSpecialVar_0x8004);
}

u16 HorizonM5_SpecialResumeBracket(void)
{
    u16 round = HorizonM5_GetBracketState();
    if (round < HORIZON_M5_ROUND_1 || round > HORIZON_M5_HALL_PENDING || !HorizonM5_HasAllQualifications())
        return FALSE;
    WarpToStadiumRoom(round);
    return TRUE;
}

u16 HorizonM5_SpecialArenaOpponent(void)
{
    u16 map = CurrentMap();
    return MAP_GROUP(map) == HORIZON_M5_STADIUM_GROUP
        && MAP_NUM(map) == HorizonM5_GetBracketState() ? HorizonM5_CurrentOpponent() : 0;
}

u16 HorizonM5_SpecialDoorOpen(void)
{
    return HorizonM5_GetBracketState() > MAP_NUM(CurrentMap());
}

u16 HorizonM5_SpecialRecordRoundWin(void)
{
    if (gBattleOutcome != B_OUTCOME_WON || TRAINER_BATTLE_PARAM.opponentA != HorizonM5_SpecialArenaOpponent())
        return FALSE;
    return HorizonM5_RecordRoundWin(TRAINER_BATTLE_PARAM.opponentA);
}

u16 HorizonM5_SpecialHomeProfessor(void)
{
    u8 home = HorizonSave_GetStartRegion();
    u16 species = HorizonEntry_StarterSpecies(home);
    // Early careers may predate the recorded starter choice.
    StringCopy(gStringVar1, species ? GetSpeciesName(species) : COMPOUND_STRING("your partner"));
    return home;
}

u16 HorizonM5_SpecialLabRegion(void)
{
    return HorizonWorld_GetRegionForMap(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum);
}

// Keep the pair atomic so the original HZSV receipt also covers delayed claims.
u16 HorizonM5_SpecialClaimGifts(void)
{
    if (!HorizonM5_IsWorldChampion() || HorizonM5_HasClaimedFirstReward())
        return 0;
    if (!CheckBagHasSpace(ITEM_MASTER_BALL, 1) || !CheckBagHasSpace(ITEM_SACRED_ASH, 1)
        || !AddBagItem(ITEM_MASTER_BALL, 1))
        return 3;
    if (!AddBagItem(ITEM_SACRED_ASH, 1))
    {
        RemoveBagItem(ITEM_MASTER_BALL, 1);
        return 3;
    }
    HorizonM5_MarkFirstRewardClaimed();
    return 1;
}

u16 HorizonM5_SpecialPrepareHall(void)
{
    bool8 defense = HorizonM5_IsWorldChampion();
    if (CurrentMap() != MAP_HORIZON_WORLD_STADIUM_HALL_OF_CHAMPIONS
        || !HorizonM5_CompleteChampionship())
        return 0;

    HealPlayerParty();
    SetLastHealLocationWarp(HEAL_LOCATION_HORIZON_WORLD_STADIUM);
    SetContinueGameWarpStatus();
    SetContinueGameWarpToHealLocation(HEAL_LOCATION_HORIZON_WORLD_STADIUM);
    return defense ? 2 : 1;
}

void HorizonM5_SpecialPlayHall(void)
{
    // The native Hall loader verifies the saved sectors before appending.
    gHasHallOfFameRecords = TRUE;
    sShowingWorldHall = TRUE;
    SetMainCallback2(CB2_DoHallOfFameScreen);
}

bool8 HorizonM5_ReturnFromHallOfFame(void)
{
    if (!sShowingWorldHall)
        return FALSE;
    sShowingWorldHall = FALSE;
    ClearContinueGameWarpStatus();
    SetWarpDestinationToHealLocation(HEAL_LOCATION_HORIZON_WORLD_STADIUM);
    ResetInitialPlayerAvatarState();
    WarpIntoMap();
    SetMainCallback2(CB2_LoadMap);
    return TRUE;
}

bool8 HorizonM5_IsWorldHallOfFame(void)
{
    return sShowingWorldHall;
}
#endif

#endif
