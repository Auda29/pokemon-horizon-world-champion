#ifndef HORIZON_GBA_RULES_H
#define HORIZON_GBA_RULES_H

#ifdef HORIZON_GBA_NATIVE
#include "global.h"
#else
#include <stdbool.h>
#include <stdint.h>

typedef uint8_t u8;
typedef uint16_t u16;
typedef uint32_t u32;
typedef uint8_t bool8;
#endif

#define HORIZON_RULES_INVALID 0xFFFFFFFFu
#define HORIZON_RULES_PARTY_SIZE 6
#define HORIZON_RULES_TIER_COUNT 5

enum HorizonOpponentRole
{
    HORIZON_OPPONENT_REGULAR,
    HORIZON_OPPONENT_GYM,
    HORIZON_OPPONENT_ELITE,
    HORIZON_OPPONENT_CHAMPION,
    HORIZON_OPPONENT_RED,
    HORIZON_OPPONENT_BOSS,
    HORIZON_OPPONENT_WORLD
};

struct HorizonTrainerTeam
{
    u8 size;
    u16 nationalDex[HORIZON_RULES_PARTY_SIZE];
};

struct HorizonTrainerRoster
{
    u16 archetype;
    u8 role;
    u8 region;
    u8 badge;
    bool8 aceRoost;
    struct HorizonTrainerTeam teams[HORIZON_RULES_TIER_COUNT];
};

struct HorizonPickupKey
{
    u32 slot;
    u32 personality;
    u32 digest;
};

/* Permanent rewards and services use career progress, independent of difficulty. */
u32 HorizonRules_BaseTarget(u32 badges, u32 qualifications);
u32 HorizonRules_Target(u32 badges, u32 qualifications);
#ifdef HORIZON_M5_WORLD
u8 HorizonRules_StarterLevel(u32 badges, u32 qualifications, bool8 guest);
u32 HorizonRules_BoundedLevel(u32 target, u32 floor, u32 offset, u32 cap);
u32 HorizonRules_MythicalLevel(u32 badges, u32 qualifications, u8 floor, u8 offset, u8 cap);
u32 HorizonRules_LegendaryLevel(u32 badges, u32 qualifications, u32 canonicalFloor, u32 tierOffset, u32 cap);
#endif
u32 HorizonRules_OpponentLevel(u32 badges, u32 qualifications, u32 role, bool8 prospective, u32 distanceFromAce);
u8 HorizonRules_TrainerTier(u8 badges);
const struct HorizonTrainerRoster *HorizonRules_GetTrainerRoster(u16 archetype);
u32 HorizonRules_ExpQuarters(u32 level, u32 target);
u32 HorizonRules_BaseExp(u32 base, bool8 participated, bool8 share, bool8 luckyEgg, bool8 trainer, u32 tradeBonus);
/* Growth is the native cumulative EXP curve indexed by level, through level 100. */
u32 HorizonRules_BattleGain(u32 exp, u32 level, u32 target, u32 base, const u32 *growth, bool8 alive, bool8 egg);
u32 HorizonRules_DaycarePeriod(u32 badges, bool8 leagueWon);
u32 HorizonRules_DaycareGain(u32 exp, u32 level, u32 target, u32 period, u32 *credit, const u32 *growth);
bool8 HorizonRules_NextBreedingPhase(u8 *phase);
#ifdef HORIZON_M5_WORLD
bool8 HorizonRules_ValidPickupSlot(u32 slot, u32 count);
#endif
u32 HorizonRules_PickupMask(const struct HorizonPickupKey *queued, u32 count, const struct HorizonPickupKey *party, u32 size);

#if defined(HORIZON_GBA_NATIVE) || defined(HORIZON_GBA_TEST_SPECIES)
bool8 HorizonRules_IsAllowedSpecies(u16 species);
#endif

#ifdef HORIZON_GBA_NATIVE
struct Pokemon;
struct BoxPokemon;
struct TrainerMon;

const struct HorizonTrainerTeam *HorizonRules_GetTrainerTeam(u16 trainerId);
u8 HorizonRules_ScaleTrainerLevel(u16 trainerId, u8 partyIdx, u8 partySize);
u16 HorizonRules_ResolveRegularEvolution(u16 species, u8 targetLevel);
void HorizonRules_PrepareTrainerMon(struct TrainerMon *mon, u16 trainerId, u8 partyIdx, u8 partySize);
void HorizonRules_ResetTrainerMovesForLevel(struct Pokemon *mon);
void HorizonRules_SetTrainerAceMove(struct Pokemon *mon, u16 trainerId);
#ifdef HORIZON_M5_WORLD
bool8 HorizonRules_IsSilver(u16 trainerId);
bool8 HorizonRules_KeepBossMoves(struct TrainerMon *mon, u16 trainerId);
bool8 HorizonRules_HasExpShare(void);
void HorizonRules_FinishBossMoves(struct Pokemon *mon, u16 trainerId, bool8 ace);
void HorizonRules_PreparePartner(struct TrainerMon *mon, u16 partner, u8 slot, u8 size);
#endif
bool8 HorizonRules_IsExpShareActive(void);
u32 HorizonRules_ComputeBattleExpGain(struct Pokemon *mon, u32 base, bool8 participated, bool8 sharing, bool8 trainer);
u32 HorizonRules_ComputeDaycareStepExp(u8 slot, struct BoxPokemon *mon);
bool8 HorizonRules_AdvanceBreedingPhase(void);
void HorizonRules_QueueDaycarePickup(u8 slot);
void HorizonRules_CommitDaycareEvolution(struct Pokemon *mon);
#endif

#endif
