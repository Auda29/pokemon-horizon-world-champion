#ifndef HORIZON_GBA_M5_H
#define HORIZON_GBA_M5_H

#include "horizon_gba_rules.h"
#include "horizon_gba_trainer_ids.h"

#ifdef HORIZON_M5_WORLD

#define HORIZON_M5_JOHTO2_COUNT 92
#define HORIZON_M5_SINNOH_GROUP 0x54
#define HORIZON_M5_SINNOH_COUNT 62
#define HORIZON_M5_IS_SINNOH_EXPANSION(map) \
    ((map) >= 0x5400 && (map) < 0x5400 + HORIZON_M5_SINNOH_COUNT)

#define HORIZON_M5_STADIUM_GROUP 0x53
#define HORIZON_M5_PLAZA_MAP_NUM 6

/* All of these story flags are in Hoenn's HZSV v3 regional bank. */
#define HORIZON_M5_FLAG_WORLD_CHAMPION 200
#define HORIZON_M5_FLAG_FIRST_REWARD 201
#define HORIZON_M5_FLAG_HOENN_RETRIES 202
#define HORIZON_M5_FLAG_DEFENSE_PARITY 203
#define HORIZON_M5_TITLE_COUNT_FIRST_BIT 208
#define HORIZON_M5_TITLE_COUNT_BITS 8

enum HorizonM5BracketState
{
    HORIZON_M5_IDLE,
    HORIZON_M5_ROUND_1,
    HORIZON_M5_ROUND_2,
    HORIZON_M5_ROUND_3,
    HORIZON_M5_ROUND_4,
    HORIZON_M5_HALL_PENDING
};

enum HorizonM5BracketSeed
{
    HORIZON_M5_SEED_CANONICAL,
    HORIZON_M5_SEED_ALTERNATE,
    HORIZON_M5_SEED_AUTO
};

bool8 HorizonM5_HasAllQualifications(void);
u8 HorizonM5_GetMissingQualificationMask(void);
bool8 HorizonM5_CanEnterChampionship(void);
bool8 HorizonM5_IsWorldChampion(void);
u8 HorizonM5_GetTitleCount(void);
u16 HorizonM5_CareerTitleTier(void);
bool8 HorizonM5_HasClaimedFirstReward(void);
/* Call after delivering the reward. A second claim returns false. */
bool8 HorizonM5_MarkFirstRewardClaimed(void);

u16 HorizonM5_GetBracketState(void);
/* The first run always uses the canonical seed. AUTO uses title-count parity after that. */
bool8 HorizonM5_BeginBracket(u16 seed);
/* Returns 0 unless there is an active round with a valid seed. */
u16 HorizonM5_CurrentOpponent(void);
bool8 HorizonM5_RecordRoundWin(u16 trainerId);
void HorizonM5_AbortOrLoseBracket(void);
bool8 HorizonM5_CompleteChampionship(void);

bool8 HorizonM5_IsWorldTrainer(u16 trainerId);
bool8 HorizonM5_UsesDefenseSet(u16 trainerId);
u8 HorizonM5_WorldTrainerLevel(u16 trainerId, u8 partyIdx, u8 partySize);
const struct HorizonTrainerRoster *HorizonM5_GetHoennRoster(u16 trainerId);

/* Native script specials that take an argument use VAR_0x8004. */
#ifdef HORIZON_GBA_NATIVE
#include "horizon_gba_world.h"
u16 HorizonM5_GroomPartner(void);
#include "main.h"

#define HORIZON_M5_COMPACT_MENU_ROWS 9
#define HORIZON_M5_COMPACT_MENU_ROW_HEIGHT 12
#define HORIZON_M5_COMPACT_MENU_TOP 3

enum HorizonM5WorldLandmark
{
    HORIZON_M5_LANDMARK_JOHTO = HORIZON_REGION_JOHTO,
    HORIZON_M5_LANDMARK_KANTO = HORIZON_REGION_KANTO,
    HORIZON_M5_LANDMARK_HOENN = HORIZON_REGION_HOENN,
    HORIZON_M5_LANDMARK_SINNOH = HORIZON_REGION_SINNOH,
    HORIZON_M5_LANDMARK_INDIGO,
    HORIZON_M5_LANDMARK_STADIUM,
    HORIZON_M5_LANDMARK_COUNT
};

struct HorizonJournalHint
{
    const u8 *status;
    const u8 *next;
};

struct HorizonJournalHint ResolveJournalHint(u8 landmark);

struct HorizonM5WorldMapStatus
{
    u8 title[32];
    u8 detail[32];
};

const u8 *HorizonM5_WorldLandmarkName(u8 landmark);
u8 HorizonM5_WorldPlayerLandmark(u8 group, u8 number);
void HorizonM5_FormatWorldMapStatus(u8 landmark, struct HorizonM5WorldMapStatus *status);
bool8 HorizonM5_IsLocalFlyDestination(u16 source, u16 destination);
void HorizonM5_OpenWorldMap(MainCallback returnTo);
void HorizonM5_ResumeWorldMap(void);
void HorizonM5_OpenRegionalMap(u8 region, bool8 focusIndigo);
void HorizonM5_CreateWorldPlayerIcon(s16 x, s16 y);

enum HorizonM5CareerLine
{
    HORIZON_M5_CAREER_BADGES,
    HORIZON_M5_CAREER_JOHTO_KANTO,
    HORIZON_M5_CAREER_HOENN_SINNOH,
    HORIZON_M5_CAREER_TARGET,
    HORIZON_M5_CAREER_QUALIFICATIONS,
    HORIZON_M5_CAREER_EARNED,
    HORIZON_M5_CAREER_WORLD_TITLES,
    HORIZON_M5_CAREER_EXP_SHARE,
    HORIZON_M5_CAREER_LINE_COUNT
};

#define HORIZON_M5_CAREER_LINE_LENGTH 32

u16 HorizonM5_HasHallOfFameRecords(void);
u8 HorizonM5_GetCareerStars(void);
bool8 HorizonM5_HasRegionGraduated(u16 region);

// Physical BG3 tile IDs. The atlas is packed in save region and badge bit order.
struct HorizonCareerIcon
{
    u16 tile;
    u8 palette;
};

struct HorizonCareerIcon HorizonM5_CardBadge(u8 region, u8 bit);
struct HorizonCareerIcon HorizonM5_CardSealPreview(u8 qualification);
struct HorizonCareerIcon HorizonM5_CardSeal(u8 qualification);
struct HorizonCareerIcon HorizonM5_CardTrophy(void);
struct HorizonCareerIcon HorizonM5_CardRibbon(u8 region);
u8 HorizonM5_BattleBadgeCount(void);
u8 HorizonM5_ObedienceLevel(void);
u8 HorizonM5_TrainerAceLevel(u8 trainer);
void HorizonM5_TrainDeparture(void);
u16 HorizonM5_MartTarget(void);
u16 HorizonM5_GraduateChoice(void);
u16 HorizonM5_AdoptionLevel(void);
u16 HorizonM5_GiveKenya(void);
u16 HorizonM5_DenReady(void);
u16 HorizonM5_HasEventMon(void);
u16 HorizonM5_GiveEventMon(void);
u16 HorizonM5_NationalComplete(void);
u16 HorizonM5_MythicalEligible(void);
u16 HorizonM5_GetMythicalFlag(void);
u16 HorizonM5_SetMythicalFlag(void);
u16 HorizonM5_PrepareMythicalBattle(void);
u16 HorizonM5_MythicalLevel(void);
u16 HorizonM5_ShopMap(void);
const u8 *HorizonM5_RegionName(void);
u16 HorizonM5_AtRoute117DayCare(void);
void HorizonM5_WithdrawStatic(void);
u16 HorizonM5_RegionalMusic(u16 music);
struct MapHeader;
u16 HorizonM5_FieldMusic(u16 map, const struct MapHeader *header, bool8 night);
void HorizonM5_ValidateSavedMusic(void);
bool8 HorizonM5_IsBarry(u16 id);
u8 HorizonM5_TrainerRegion(u16 id);
u16 HorizonM5_EncounterMusic(u16 id, u16 fallback);
u16 HorizonM5_TrainerVictoryMusic(u16 battleMusic);
u8 HorizonM5_BattleEnvironment(u16 behavior);
bool8 HorizonM5_RepeatDungeonSection(void);
u8 HorizonM5_CyclingArrival(void);
u16 HorizonM5_CheckCan(void);
bool8 HorizonM5_HasBasementKey(void);
u16 HorizonM5_BikeOwnership(void);
u16 HorizonM5_ExchangeBike(void);
bool8 HorizonM5_CanDeposit(u16 item);
u16 HorizonM5_IsFieldActionOnly(void);
u16 HorizonM5_HasItemfinder(void);
u16 HorizonM5_HasSharedGift(void);
struct BoxPokemon;
bool8 HorizonM5_IsLastUniqueFamilyMon(struct BoxPokemon *target, bool8 isParty, u8 partySlot, u8 boxId, u8 boxPos);
bool8 HorizonM5_IsShopTM(u16 item);
bool8 HorizonM5_IsQuestItem(u16 item);
u16 HorizonM5_NeedsQuestItem(void);
u16 HorizonM5_MissingHoennFossil(void);
u16 HorizonM5_CanReceiveJohtoShare(void);
bool8 HorizonM5_CanFlyToSilver(void);
void HorizonM5_DiscoverFlyLocations(bool8 continuing);
void HorizonM5_ResumeCareer(void);
bool8 HorizonM5_ValidHealer(u32 id);
bool8 HorizonM5_ValidRecovery(u32 id);
bool8 HorizonM5_HiddenItemUnavailable(u16 flagId);
void HorizonM5_RetireKeys(void);
void HorizonM5_MigrateHoennEncounters(void);
bool8 HorizonM5_ValidPlayer(const u8 *chunk);
void HorizonM5_CopyPlayerName(u8 *dest);
bool8 HorizonM5_ValidContinue(const u8 *chunk);
bool8 HorizonM5_RepairPalletPosition(void);
bool8 HorizonM5_MapExists(u8 group, u8 number);
void HorizonM5_SetEscapeApproach(s16 x, s16 y, u8 behavior);
void HorizonM5_RepairEscapeWarp(void);
bool8 HorizonM5_CanOpenCareerOptions(void);
u8 HorizonM5_GetOptionDifficulty(void);
void HorizonM5_SetOptionDifficulty(u8 mode);
bool8 HorizonM5_CanToggleOptionExpShare(void);
bool8 HorizonM5_GetOptionExpShare(void);
void HorizonM5_SetOptionExpShare(bool8 enabled);
bool8 HorizonM5_GetOptionFollowerHidden(void);
void HorizonM5_SetOptionFollowerHidden(bool8 hidden);
void HorizonM5_ResetTitleCareerOptions(void);
void HorizonM5_ApplyTitleCareerOptions(void);
const u8 *HorizonM5_DifficultyName(u8 mode);
void HorizonM5_FormatCareerBadges(u8 *line);
void HorizonM5_FormatCareerSummary(u8 lines[HORIZON_M5_CAREER_LINE_COUNT][HORIZON_M5_CAREER_LINE_LENGTH]);
u16 HorizonM5_ProfessorTitleTier(void);
u16 HorizonM5_SpecialBeginBracket(void);
u16 HorizonM5_SpecialRecordRoundWin(void);
u16 HorizonM5_SpecialCharterReturn(void);
bool8 HorizonM5_IsStadiumMap(u8 group, u8 number);
bool8 HorizonM5_BlocksStadiumEntry(u16 destination);
u8 HorizonM5_WarpArrivalDirection(void);
void HorizonM5_FaceAfterNonAnimatedDoor(void);
bool8 HorizonM5_WindworksRotorEnabled(void);
const u16 *HorizonM5_WindworksRotorFrame(u16 frame, u16 *firstTile);
bool8 HorizonM5_CanStartClimb(void);
u16 HorizonM5_SelectInterceptActor(void);
const u8 *HorizonM5_StepIntercept(u16 map, s16 x, s16 y, u8 dir);
struct Sprite;
struct Coords16 HorizonM5_LargeFollowerOffset(const struct Sprite *sprite);
void HorizonM5_PrepareWhiteout(void);
bool8 HorizonM5_ShouldSkipSavedMapView(void);
struct ObjectEvent;
void HorizonM5_RestoreContinueObjects(void);
bool8 HorizonM5_TryRelocateLegacyJohtoContinue(void);
bool8 HorizonM5_TuckFollowerForRestoredObject(struct ObjectEvent *follower);
void HorizonM5_SyncArenaObjects(void);
bool8 HorizonM5_ReturnFromHallOfFame(void);
bool8 HorizonM5_DropIceBoulder(struct ObjectEvent *object);
bool8 HorizonM5_IsWorldHallOfFame(void);
#endif

#endif
#endif
