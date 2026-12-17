#ifndef HORIZON_RULES_H
#define HORIZON_RULES_H

#include "global.h"

#define HORIZON_RULES_INVALID 0xFFFFFFFFu
#define HORIZON_RULES_MAX_EXP 2000000u

typedef enum HorizonOpponentRole {
    HORIZON_OPPONENT_REGULAR,
    HORIZON_OPPONENT_GYM,
    HORIZON_OPPONENT_ELITE,
    HORIZON_OPPONENT_CHAMPION,
    HORIZON_OPPONENT_RED,
    HORIZON_OPPONENT_BOSS,
    HORIZON_OPPONENT_WORLD
} HorizonOpponentRole;

u32 HorizonRules_Target(u32 badges, u32 qualifications);
u32 HorizonRules_OpponentLevel(u32 badges, u32 qualifications, u32 role, BOOL prospective, u32 distanceFromAce);
u32 HorizonRules_ExpQuarters(u32 level, u32 target);
u32 HorizonRules_BaseExp(u32 base, BOOL participated, BOOL share, BOOL luckyEgg, BOOL trainer, u32 tradeBonus);
/* growth[1..100] is the species' native cumulative EXP curve. */
u32 HorizonRules_BattleGain(u32 exp, u32 level, u32 target, u32 base, const u32 *growth, BOOL alive, BOOL egg);
u32 HorizonRules_DaycarePeriod(u32 badges, BOOL leagueWon);
u32 HorizonRules_DaycareGain(u32 exp, u32 level, u32 target, u32 period, u32 *credit, const u32 *growth);
/* Only unconditional level evolutions are automatic; all other cases need authored teams. */
u32 HorizonRules_LevelEvolution(u32 level, const u16 *triples, u32 count);
BOOL HorizonRules_ConsumeMachine(u32 item);

typedef struct HorizonPickupKey {
    u32 slot, personality, digest;
} HorizonPickupKey;
/* Resolve only still-present retrieved Pokémon after the whole script finishes. */
u32 HorizonRules_PickupMask(const HorizonPickupKey *queued, u32 count, const HorizonPickupKey *party, u32 size);

#endif
