#include "horizon_rules.h"

static const u8 sTarget[33] = {
    5,9,13,17,21,25,29,33,37,38,39,40,42,43,44,45,47,
    47,48,49,50,50,51,52,53,53,54,54,55,55,56,56,57
};

u32 HorizonRules_Target(u32 badges, u32 qualifications) {
    if (badges > 32 || qualifications > 3) return HORIZON_RULES_INVALID;
    return qualifications == 3 ? 78 : sTarget[badges] + qualifications * 2;
}

u32 HorizonRules_OpponentLevel(u32 badges, u32 qualifications, u32 role, BOOL prospective, u32 distanceFromAce) {
    u32 level, cap = 100;
    if (badges > 32 || qualifications > 3 || role > HORIZON_OPPONENT_WORLD || distanceFromAce > (role == HORIZON_OPPONENT_WORLD ? 10 : 3)) return HORIZON_RULES_INVALID;
    if (role == HORIZON_OPPONENT_GYM && prospective && badges < 32) badges++;
    level = HorizonRules_Target(badges, qualifications);
    switch (role) {
    case HORIZON_OPPONENT_REGULAR: break;
    case HORIZON_OPPONENT_GYM: level += 3; cap = 60; break;
    case HORIZON_OPPONENT_ELITE: level += 7; break;
    case HORIZON_OPPONENT_CHAMPION: level += 11; break;
    case HORIZON_OPPONENT_RED: level += 15; cap = 80; break;
    case HORIZON_OPPONENT_BOSS: level += 2; break;
    case HORIZON_OPPONENT_WORLD: level = 90; break;
    }
    if (level > cap) level = cap;
    return level > distanceFromAce ? level - distanceFromAce : 1;
}

u32 HorizonRules_ExpQuarters(u32 level, u32 target) {
    if (!level || level > 100 || !target || target > 100) return 0;
    if (level < target) {
        u32 gap = target - level;
        return gap >= 15 ? 12 : gap >= 5 ? 8 : 6;
    }
    return level - target >= 8 ? 1 : level - target >= 4 ? 2 : 4;
}

u32 HorizonRules_BaseExp(u32 base, BOOL participated, BOOL share, BOOL luckyEgg, BOOL trainer, u32 tradeBonus) {
    if (base > HORIZON_RULES_MAX_EXP || tradeBonus > 2 || (!participated && !share)) return 0;
    if (!participated) base /= 2;
    if (luckyEgg) base = base * 150 / 100;
    if (trainer) base = base * 150 / 100;
    if (tradeBonus) base = base * (tradeBonus == 2 ? 170 : 150) / 100;
    return base;
}

static BOOL ValidCurve(u32 exp, u32 level, const u32 *growth) {
    u32 i;
    if (!growth || !level || level > 100 || exp < growth[level] || (level < 100 && exp >= growth[level + 1])) return FALSE;
    for (i = 2; i <= 100; i++) if (growth[i] <= growth[i - 1] || growth[i] > HORIZON_RULES_MAX_EXP) return FALSE;
    return TRUE;
}

u32 HorizonRules_BattleGain(u32 exp, u32 level, u32 target, u32 base, const u32 *growth, BOOL alive, BOOL egg) {
    u32 budget, start = exp, cost, needed, gain;
    if (!alive || egg || level == 100 || !base || base > 12000000 || !HorizonRules_ExpQuarters(level, target) || !ValidCurve(exp, level, growth)) return 0;
    /* 1 raw EXP = 12 units. Costs 4/6/8/12/24/48 represent all six exact multipliers. */
    budget = base * 12;
    while (level < 100 && budget) {
        cost = 48 / HorizonRules_ExpQuarters(level, target);
        needed = growth[level + 1] - exp;
        gain = budget / cost;
        if (gain < needed) { exp += gain; break; }
        exp += needed;
        budget -= needed * cost;
        level++;
    }
    /* A positive award remains trainable at every non-max level. */
    return exp == start ? 1 : exp - start;
}

u32 HorizonRules_DaycarePeriod(u32 badges, BOOL leagueWon) {
    if (badges > 32) return HORIZON_RULES_INVALID;
    if (badges >= 32) return 50;
    if (badges >= 24) return 80;
    if (badges >= 16) return 120;
    return leagueWon ? 200 : 0;
}

u32 HorizonRules_DaycareGain(u32 exp, u32 level, u32 target, u32 period, u32 *credit, const u32 *growth) {
    if (!credit || !HorizonRules_ExpQuarters(level, target) || !ValidCurve(exp, level, growth) ||
        (period != 0 && period != 50 && period != 80 && period != 120 && period != 200)) return 0;
    if (level == 100) { *credit = 0; return 0; }
    if (!period || level >= target) { *credit = 0; return 1; }
    if (*credit >= 200) return 0;
    (*credit)++;
    if (*credit < period) return 0;
    *credit = 0;
    return growth[level + 1] - exp;
}

u32 HorizonRules_LevelEvolution(u32 level, const u16 *triples, u32 count) {
    u32 i, result = 0, eligible = 0;
    if (!level || level > 100 || !triples || count > 7) return 0;
    /* EVO_LEVEL is 4 in the pinned Gen IV ABI. Branches are deliberately not guessed. */
    for (i = 0; i < count; i++) {
        if (triples[i * 3 + 2]) {
            eligible++;
            if (triples[i * 3] == 4 && triples[i * 3 + 1] <= level && triples[i * 3 + 2] <= 493)
                result = triples[i * 3 + 2];
        }
    }
    return eligible == 1 ? result : 0;
}

BOOL HorizonRules_ConsumeMachine(u32 item) {
    /* TM01..TM92 and HM01..HM08; all other item consumption is unchanged. */
    return item < 328 || item > 427;
}

u32 HorizonRules_PickupMask(const HorizonPickupKey *queued, u32 count, const HorizonPickupKey *party, u32 size) {
    u32 i, j, chosen, mask = 0;
    if (!queued || !party || count > 6 || size > 6) return 0;
    for (i = 0; i < count; i++) {
        for (j = 0; j < i; j++) if (queued[j].slot == queued[i].slot && queued[j].personality == queued[i].personality && queued[j].digest == queued[i].digest) break;
        if (j < i) continue;
        chosen = size;
        j = queued[i].slot;
        if (j < size && !(mask & (1u << j)) && queued[i].personality == party[j].personality && queued[i].digest == party[j].digest) chosen = j;
        else for (j = 0; j < size; j++) {
            if (!(mask & (1u << j)) && queued[i].personality == party[j].personality && queued[i].digest == party[j].digest) { chosen = j; break; }
        }
        if (chosen < size) mask |= 1u << chosen;
    }
    return mask;
}
