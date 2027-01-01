#include "horizon_gba_rules.h"
#ifdef HORIZON_M5_WORLD
#include "horizon_gba_kanto_story.h"
#include "horizon_gba_m5.h"
#include "horizon_gba_save.h"
#endif
#ifdef HORIZON_M4_JOHTO_MAPS
#include "horizon_gba_m4.h"
#endif
#ifdef HORIZON_JOHTO_MAPS
#include "horizon_gba_m2b.h"
#endif
#ifdef HORIZON_GBA_NATIVE
#include "battle.h"
#ifdef HORIZON_M5_WORLD
#include "constants/battle_partner.h"
#include "move.h"
#endif
#include "constants/flags.h"
#include "constants/hold_effects.h"
#include "constants/items.h"
#include "constants/opponents.h"
#include "constants/trainers.h"
#include "data.h"
#include "event_data.h"
#include "evolution_scene.h"
#include "field_message_box.h"
#include "field_screen_effect.h"
#include "horizon_gba_save.h"
#include "horizon_gba_world.h"
#include "item.h"
#include "main.h"
#include "move_relearner.h"
#include "overworld.h"
#include "palette.h"
#include "pokemon.h"
#include "pokemon_summary_screen.h"
#include "random.h"
#include "script.h"
#include "task.h"
#endif
#include "horizon_gba_trainers_data.h"

#define HORIZON_RULES_MAX_EXP 2000000u

static const u8 sTarget[33] =
{
    5, 9, 13, 17, 21, 25, 29, 33, 37, 38, 39, 40, 42, 43, 44, 45, 47,
#ifdef HORIZON_M5_WORLD
    48, 49, 50, 51, 52, 54, 55, 56, 57, 58, 59, 60, 62, 63, 64, 66
#else
    47, 48, 49, 50, 50, 51, 52, 53, 53, 54, 54, 55, 55, 56, 56, 57
#endif
};

#ifdef HORIZON_M5_WORLD
// The standalone balance probe links just this file, without a live save.
#ifdef HORIZON_HOST_TEST
__attribute__((weak)) u8 HorizonSave_GetDifficulty(void)
{
    return HORIZON_DIFFICULTY_NORMAL;
}
#endif

static u32 AdjustLevel(u32 level, bool8 isCap)
{
    switch (HorizonSave_GetDifficulty())
    {
    case HORIZON_DIFFICULTY_STORY:
        return isCap ? level : level > 8 ? level - 3 : 5;
    case HORIZON_DIFFICULTY_HARD:
        return level > 96 ? 100 : level + 4;
    case HORIZON_DIFFICULTY_EXPERT:
        return level > 92 ? 100 : level + 8;
    default:
        return level;
    }
}
#endif

u32 HorizonRules_BaseTarget(u32 badges, u32 qualifications)
{
    if (badges > 32 || qualifications > 3)
        return HORIZON_RULES_INVALID;
#ifdef HORIZON_M5_WORLD
    return qualifications == 3 ? 78 : sTarget[badges] + qualifications * 4;
#else
    return qualifications == 3 ? 78 : sTarget[badges] + qualifications * 2;
#endif
}

u32 HorizonRules_Target(u32 badges, u32 qualifications)
{
    u32 target = HorizonRules_BaseTarget(badges, qualifications);
#ifdef HORIZON_M5_WORLD
    if (target != HORIZON_RULES_INVALID)
        return AdjustLevel(target, 0);
#endif
    return target;
}

#ifdef HORIZON_M5_WORLD
u8 HorizonRules_StarterLevel(u32 badges, u32 qualifications, bool8 guest)
{
    u32 target = HorizonRules_BaseTarget(badges, qualifications);
    // Keep the unevolved partner and leave room for both level-up evolutions.
    if (!guest || target == HORIZON_RULES_INVALID || target <= 25)
        return 5;
    return target >= 50 ? 30 : target - 20;
}

// A wild quest reward keeps its level when the player changes difficulty.
u32 HorizonRules_MythicalLevel(u32 badges, u32 qualifications, u8 floor, u8 offset, u8 cap)
{
    u32 target = HorizonRules_BaseTarget(badges, qualifications);
    if (target == HORIZON_RULES_INVALID || !floor || floor > cap || cap > 100)
        return HORIZON_RULES_INVALID;
    return HorizonRules_BoundedLevel(target, floor, offset, cap);
}

u32 HorizonRules_LegendaryLevel(u32 badges, u32 qualifications, u32 canonicalFloor, u32 tierOffset, u32 cap)
{
    return HorizonRules_BoundedLevel(HorizonRules_Target(badges, qualifications), canonicalFloor, tierOffset, cap);
}

u32 HorizonRules_BoundedLevel(u32 target, u32 canonicalFloor, u32 tierOffset, u32 cap)
{
    if (target == 0 || target > 100)
        return HORIZON_RULES_INVALID;

    // Saturate before adding so even the full u32 offset range is safe.
    u32 scaled = tierOffset > 100 - target ? 100 : target + tierOffset;
    u32 level = scaled < canonicalFloor ? canonicalFloor : scaled;
    if (cap > 100)
        cap = 100;
    if (cap == 0)
        cap = 1;
    return level < cap ? level : cap;
}
#endif

u32 HorizonRules_OpponentLevel(u32 badges, u32 qualifications, u32 role, bool8 prospective, u32 distanceFromAce)
{
    if (badges > 32 || qualifications > 3 || role > HORIZON_OPPONENT_WORLD
     || distanceFromAce > (role == HORIZON_OPPONENT_WORLD ? 10 : 3))
        return HORIZON_RULES_INVALID;
#ifdef HORIZON_M5_WORLD
    // Use badges already earned, before previewing the next target. Ease
    // the first-clear ceiling up by three per badge from 20 through 23.
    u32 gymCap = badges < 20 ? 60 : badges >= 23 ? 72 : 60 + (badges - 19) * 3;
    bool8 lateGym = badges >= 24;
    if (role == HORIZON_OPPONENT_GYM && prospective && !lateGym)
#else
    if (role == HORIZON_OPPONENT_GYM && prospective && badges < 32)
#endif
        badges++;

    u32 level = HorizonRules_Target(badges, qualifications);
    switch (role)
    {
    case HORIZON_OPPONENT_GYM:
#ifdef HORIZON_M5_WORLD
        {
            u32 cap = AdjustLevel(prospective ? gymCap : 76, 1);
            // Preview only one level across late two-level badge jumps.
            if (prospective && lateGym && badges < 32)
                level++;
            level = level + 3 > cap ? cap : level + 3;
        }
#else
        level = level + 3 > 60 ? 60 : level + 3;
#endif
        break;
    case HORIZON_OPPONENT_ELITE:
        level += 7;
        break;
    case HORIZON_OPPONENT_CHAMPION:
        level += 11;
#ifdef HORIZON_M5_WORLD
        {
            u32 cap = AdjustLevel(85, 1);
            if (level > cap)
                level = cap;
        }
#endif
        break;
    case HORIZON_OPPONENT_RED:
#ifdef HORIZON_M5_WORLD
        {
            u32 cap = AdjustLevel(80, 1);
            level = level + 15 > cap ? cap : level + 15;
        }
#else
        level = level + 15 > 80 ? 80 : level + 15;
#endif
        break;
    case HORIZON_OPPONENT_BOSS:
        level += 2;
        break;
    case HORIZON_OPPONENT_WORLD:
#ifdef HORIZON_M5_WORLD
        level = AdjustLevel(90, 0);
#else
        level = 90;
#endif
        break;
    }
    return level > distanceFromAce ? level - distanceFromAce : 1;
}

u32 HorizonRules_ExpQuarters(u32 level, u32 target)
{
    if (level == 0 || level > 100 || target == 0 || target > 100)
        return 0;
    if (level < target)
    {
        u32 gap = target - level;
        return gap >= 15 ? 12 : gap >= 5 ? 8 : 6;
    }
    return level - target >= 8 ? 1 : level - target >= 4 ? 2 : 4;
}

u32 HorizonRules_BaseExp(u32 base, bool8 participated, bool8 share, bool8 luckyEgg, bool8 trainer, u32 tradeBonus)
{
    if (base > HORIZON_RULES_MAX_EXP || tradeBonus > 2 || (!participated && !share))
        return 0;
    if (!participated)
        base /= 2;
    if (luckyEgg)
        base = base * 3 / 2;
    if (trainer)
        base = base * 3 / 2;
    if (tradeBonus)
        base = base * (tradeBonus == 2 ? 17 : 15) / 10;
    return base;
}

static bool8 IsExpInLevel(u32 exp, u32 level, const u32 *growth)
{
    return growth && level > 0 && level <= 100 && growth[100] <= HORIZON_RULES_MAX_EXP
        && exp >= growth[level] && (level == 100 || exp < growth[level + 1]);
}

u32 HorizonRules_BattleGain(u32 exp, u32 level, u32 target, u32 base, const u32 *growth, bool8 alive, bool8 egg)
{
    if (!alive || egg || level == 100 || base == 0 || base > 12000000
     || !HorizonRules_ExpQuarters(level, target) || !IsExpInLevel(exp, level, growth))
        return 0;

    // One raw EXP is 12 units. Costs 4/6/8/12/24/48 represent the six multipliers.
    u32 budget = base * 12;
    u32 start = exp;
    while (level < 100 && budget)
    {
        u32 cost = 48 / HorizonRules_ExpQuarters(level, target);
        u32 next = growth[level + 1];
        if (next <= exp || next > growth[100])
            return 0;
        u32 needed = next - exp;
        u32 gain = budget / cost;
        if (gain < needed)
        {
            exp += gain;
            break;
        }
        exp = next;
        budget -= needed * cost;
        level++;
    }
    return exp == start ? 1 : exp - start;
}

u32 HorizonRules_DaycarePeriod(u32 badges, bool8 leagueWon)
{
    if (badges > 32)
        return HORIZON_RULES_INVALID;
    if (badges >= 32)
        return 50;
    if (badges >= 24)
        return 80;
    if (badges >= 16)
        return 120;
    return leagueWon ? 200 : 0;
}

u32 HorizonRules_DaycareGain(u32 exp, u32 level, u32 target, u32 period, u32 *credit, const u32 *growth)
{
    if (!credit || !HorizonRules_ExpQuarters(level, target) || !IsExpInLevel(exp, level, growth)
     || (period != 0 && period != 50 && period != 80 && period != 120 && period != 200))
        return 0;
    if (level == 100)
    {
        *credit = 0;
        return 0;
    }
    if (period == 0 || level >= target)
    {
        *credit = 0;
        return 1;
    }
    if (*credit < period - 1)
    {
        (*credit)++;
        return 0;
    }
    *credit = 0;
    return growth[level + 1] - exp;
}

#ifdef HORIZON_M5_WORLD
bool8 HorizonRules_ValidPickupSlot(u32 slot, u32 count)
{
    return count <= HORIZON_RULES_PARTY_SIZE && slot < HORIZON_RULES_PARTY_SIZE && slot < count;
}
#endif

static bool8 IsSamePickup(const struct HorizonPickupKey *a, const struct HorizonPickupKey *b)
{
    return a->personality == b->personality && a->digest == b->digest;
}

u32 HorizonRules_PickupMask(const struct HorizonPickupKey *queued, u32 count, const struct HorizonPickupKey *party, u32 size)
{
    u32 mask = 0;
    if (!queued || !party || count > HORIZON_RULES_PARTY_SIZE || size > HORIZON_RULES_PARTY_SIZE)
        return 0;

    for (u32 i = 0; i < count; i++)
    {
        const struct HorizonPickupKey *key = &queued[i];
        u32 j;
        for (j = 0; j < i; j++)
        {
            if (key->slot == queued[j].slot && IsSamePickup(key, &queued[j]))
                break;
        }
        if (j < i)
            continue;

        j = key->slot;
        if (j < size && !(mask & (1u << j)) && IsSamePickup(key, &party[j]))
        {
            mask |= 1u << j;
            continue;
        }
        for (j = 0; j < size; j++)
        {
            if (!(mask & (1u << j)) && IsSamePickup(key, &party[j]))
            {
                mask |= 1u << j;
                break;
            }
        }
    }
    return mask;
}

u8 HorizonRules_TrainerTier(u8 badges)
{
    u8 tier = 0;
    while (tier + 1 < HORIZON_RULES_TIER_COUNT && badges >= sTrainerTierBadges[tier + 1])
        tier++;
    return tier;
}

const struct HorizonTrainerRoster *HorizonRules_GetTrainerRoster(u16 archetype)
{
    for (u32 i = 0; i < sizeof(sTrainerRosters) / sizeof(sTrainerRosters[0]); i++)
    {
        if (sTrainerRosters[i].archetype == archetype)
            return &sTrainerRosters[i];
    }
    return 0;
}

bool8 HorizonRules_NextBreedingPhase(u8 *phase)
{
    ++*phase;
    return *phase == 0;
}

#ifdef HORIZON_GBA_NATIVE
static u16 GetNationalDexForGate(u16 species)
{
    // Avoid SanitizeSpeciesId's diagnostic when auditing disabled species.
    return species < NUM_SPECIES ? gSpeciesInfo[species].natDexNum : NATIONAL_DEX_NONE;
}
#endif

#if defined(HORIZON_GBA_NATIVE) || defined(HORIZON_GBA_TEST_SPECIES)
bool8 HorizonRules_IsAllowedSpecies(u16 species)
{
    switch (species)
    {
    case SPECIES_NONE:
    case SPECIES_PIKACHU_STARTER:
    case SPECIES_EEVEE_STARTER:
    case SPECIES_DIALGA_ORIGIN:
    case SPECIES_PALKIA_ORIGIN:
    case SPECIES_ARCEUS_FAIRY:
        return 0;
    }

    u16 dex = GetNationalDexForGate(species);
    if (dex == 0 || dex > 493)
        return 0;
#ifdef HORIZON_GBA_NATIVE
    const struct SpeciesInfo *info = &gSpeciesInfo[species];
    if (info->isMegaEvolution || info->isPrimalReversion || info->isUltraBurst || info->isGigantamax)
        return FALSE;
#endif
    return 1;
}
#endif

#ifdef HORIZON_GBA_NATIVE
static const struct HorizonTrainerRoster *GetRosterForTrainer(u16 trainerId)
{
#ifdef HORIZON_M5_WORLD
    const struct HorizonTrainerRoster *hoenn = HorizonM5_GetHoennRoster(trainerId);
    if (hoenn != NULL)
        return hoenn;
    if (trainerId >= TRAINER_HORIZON_JOHTO_FALKNER_REMATCH && trainerId <= TRAINER_HORIZON_JOHTO_CLAIR_REMATCH)
    {
        static const u16 leaders[] = {
            TRAINER_FALKNER, TRAINER_BUGSY, TRAINER_WHITNEY, TRAINER_MORTY,
            TRAINER_CHUCK, TRAINER_HORIZON_JASMINE, TRAINER_PRYCE, TRAINER_CLAIR,
        };
        trainerId = leaders[trainerId - TRAINER_HORIZON_JOHTO_FALKNER_REMATCH];
    }
#endif
    const struct HorizonTrainerRoster *roster = HorizonRules_GetTrainerRoster(GetTrainerArchetype(trainerId));
    if (roster == NULL)
        roster = HorizonRules_GetTrainerRoster(GetTrainerArchetype(GetTrainerStructFromId(trainerId)->overrideTrainer));
    return roster;
}

const struct HorizonTrainerTeam *HorizonRules_GetTrainerTeam(u16 trainerId)
{
    const struct HorizonTrainerRoster *roster = GetRosterForTrainer(trainerId);
    if (roster == NULL)
        return NULL;
    return &roster->teams[HorizonRules_TrainerTier(HorizonSave_GetTotalBadges())];
}

#ifdef HORIZON_M5_WORLD
struct HorizonLeagueSet
{
    u16 trainer;
    enum Species species;
    enum Item item;
    enum Move moves[MAX_MON_MOVES];
};

#include "horizon_m5_league_sets.h"

static bool8 ApplyLeagueSet(struct TrainerMon *mon, u16 trainerId, const struct HorizonLeagueSet *sets, u32 count)
{
    for (u32 i = 0; i < count; i++)
    {
        const struct HorizonLeagueSet *set = &sets[i];
        if (set->trainer == trainerId && set->species == mon->species)
        {
            mon->heldItem = set->item;
            memcpy(mon->moves, set->moves, sizeof(mon->moves));
            return TRUE;
        }
    }
    return FALSE;
}

bool8 HorizonRules_KeepBossMoves(struct TrainerMon *mon, u16 trainerId)
{
    if (HorizonM5_IsWorldTrainer(trainerId))
    {
        // The Blue/Wallace defense changes the final two trainers' tactics
        // as well. Unchanged slots keep their full tournament sets.
        if (HorizonM5_UsesDefenseSet(trainerId))
            ApplyLeagueSet(mon, trainerId, sDefenseSets, ARRAY_COUNT(sDefenseSets));
        return TRUE;
    }
    if (trainerId == TRAINER_STEVEN
     || (trainerId >= TRAINER_LANCE_DRAGONS_DEN && trainerId <= TRAINER_BUCK_BATTLEGROUND))
        return TRUE;

    // The first complete regional circuit has eight badges. Apply these
    // sets after the scaled roster has replaced the template species.
    return HorizonSave_GetTotalBadges() >= 8
        && ApplyLeagueSet(mon, trainerId, sLeagueSets, ARRAY_COUNT(sLeagueSets));
}

bool8 HorizonRules_IsSilver(u16 trainerId)
{
    return trainerId == TRAINER_SILVER
        || trainerId == TRAINER_SILVER_INDIGO_REMATCH
        || trainerId == TRAINER_HORIZON_KANTO_SILVER_CAPE
        || trainerId == TRAINER_HORIZON_KANTO_SILVER_ROAD
        || (trainerId >= TRAINER_HORIZON_JOHTO_SILVER_AZALEA
         && trainerId <= TRAINER_HORIZON_JOHTO_SILVER_VICTORY_ROAD);
}

static bool8 IsHoennRival(u16 trainerId)
{
    return (trainerId >= TRAINER_WALLY_VR_1 && trainerId <= TRAINER_MAY_ROUTE_119_TORCHIC)
         || (trainerId >= TRAINER_WALLY_MAUVILLE && trainerId <= TRAINER_MAY_LILYCOVE_TORCHIC)
         || trainerId == TRAINER_BRENDAN_RUSTBORO_TREECKO || trainerId == TRAINER_BRENDAN_RUSTBORO_MUDKIP
         || trainerId == TRAINER_BRENDAN_RUSTBORO_TORCHIC || trainerId == TRAINER_MAY_RUSTBORO_MUDKIP
         || trainerId == TRAINER_MAY_RUSTBORO_TREECKO || trainerId == TRAINER_MAY_RUSTBORO_TORCHIC;
}
#endif

u8 HorizonRules_ScaleTrainerLevel(u16 trainerId, u8 partyIdx, u8 partySize)
{
#ifdef HORIZON_M5_WORLD
    if (HorizonM5_IsWorldTrainer(trainerId))
        return HorizonM5_WorldTrainerLevel(trainerId, partyIdx, partySize);
#endif
    u8 distance;
    u32 role = HORIZON_OPPONENT_REGULAR;
    bool8 prospective = FALSE;
    const struct HorizonTrainerRoster *roster = GetRosterForTrainer(trainerId);

    if (partyIdx >= partySize || partySize > PARTY_SIZE)
        return 0;
    distance = min(3, partySize - partyIdx - 1);
#ifdef HORIZON_M5_WORLD
    if (trainerId >= TRAINER_LANCE_DRAGONS_DEN && trainerId <= TRAINER_BUCK_BATTLEGROUND)
    {
        u32 target = HorizonRules_BaseTarget(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount());
        bool32 club = trainerId >= TRAINER_CHERYL_BATTLEGROUND;
        u32 floor = trainerId >= TRAINER_FLINT_FIGHT_AREA ? 56 : 54;
        if (trainerId == TRAINER_SILVER_INDIGO_REMATCH || trainerId == TRAINER_BARRY_SURVIVAL_REMATCH)
            floor = 62;
        else if (club)
            floor = 58;
        u32 ace = HorizonRules_BoundedLevel(target, floor, club ? 4 : 5, 80);
        return AdjustLevel(ace - distance, FALSE);
    }
#endif

    if (roster != NULL)
    {
        role = roster->role;
        if (role == HORIZON_OPPONENT_GYM)
            prospective = !HorizonSave_HasBadge(roster->region, roster->badge);
    }
#ifdef HORIZON_M5_WORLD
    else if (trainerId == TRAINER_STEVEN)
    {
        role = HORIZON_OPPONENT_CHAMPION;
    }
    else if (HorizonRules_IsSilver(trainerId) || IsHoennRival(trainerId)
          || trainerId == TRAINER_HORIZON_BARRY || trainerId == TRAINER_HORIZON_KANTO_MENTOR)
    {
        role = HORIZON_OPPONENT_BOSS;
    }
#endif
    else if (trainerId >= TRAINER_ROXANNE_1 && trainerId <= TRAINER_JUAN_1)
    {
        role = HORIZON_OPPONENT_GYM;
        prospective = !HorizonSave_HasBadge(HORIZON_REGION_HOENN, trainerId - TRAINER_ROXANNE_1);
    }
    else if (trainerId >= TRAINER_ROXANNE_2 && trainerId <= TRAINER_JUAN_5)
    {
        role = HORIZON_OPPONENT_GYM;
        prospective = !HorizonSave_HasBadge(HORIZON_REGION_HOENN, (trainerId - TRAINER_ROXANNE_2) / 4);
    }
    else
    {
        switch (GetTrainerStructFromId(trainerId)->trainerClass)
        {
        case TRAINER_CLASS_ELITE_FOUR:
            role = HORIZON_OPPONENT_ELITE;
            break;
        case TRAINER_CLASS_CHAMPION:
            role = HORIZON_OPPONENT_CHAMPION;
            break;
        case TRAINER_CLASS_AQUA_LEADER:
        case TRAINER_CLASS_AQUA_ADMIN:
        case TRAINER_CLASS_MAGMA_LEADER:
        case TRAINER_CLASS_MAGMA_ADMIN:
            role = HORIZON_OPPONENT_BOSS;
            break;
        }
#ifndef HORIZON_M5_WORLD
        if ((trainerId >= TRAINER_WALLY_VR_1 && trainerId <= TRAINER_MAY_ROUTE_119_TORCHIC)
         || (trainerId >= TRAINER_WALLY_MAUVILLE && trainerId <= TRAINER_MAY_LILYCOVE_TORCHIC)
         || trainerId == TRAINER_BRENDAN_RUSTBORO_TREECKO || trainerId == TRAINER_BRENDAN_RUSTBORO_MUDKIP
         || trainerId == TRAINER_BRENDAN_RUSTBORO_TORCHIC || trainerId == TRAINER_MAY_RUSTBORO_MUDKIP
         || trainerId == TRAINER_MAY_RUSTBORO_TREECKO || trainerId == TRAINER_MAY_RUSTBORO_TORCHIC)
            role = HORIZON_OPPONENT_BOSS;
#endif
    }

    u32 level = HorizonRules_OpponentLevel(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount(),
                                          role, prospective, distance);
    return level == HORIZON_RULES_INVALID ? 0 : level;
}

u16 HorizonRules_ResolveRegularEvolution(u16 species, u8 targetLevel)
{
    if (targetLevel == 0 || targetLevel > MAX_LEVEL)
        return species;

    for (u8 step = 0; step < 3 && HorizonRules_IsAllowedSpecies(species); step++)
    {
        const struct Evolution *evo = gSpeciesInfo[species].evolutions;
        const struct Evolution *branch = NULL;

        if (evo == NULL)
            break;
        for (; evo->method != EVOLUTIONS_END; evo++)
        {
            if (evo->method == EVO_NONE || evo->targetSpecies == SPECIES_NONE)
                continue;
            if (branch != NULL)
                return species;
            branch = evo;
        }
        if (branch == NULL || branch->method != EVO_LEVEL || branch->param > targetLevel
         || (branch->params != NULL && branch->params->condition != CONDITIONS_END)
         || !HorizonRules_IsAllowedSpecies(branch->targetSpecies))
            break;
        species = branch->targetSpecies;
    }
    return species;
}

#ifdef HORIZON_M5_WORLD
// Keep the same stolen starter on both sides of the field. A guest without
// a recorded theft gets Silver's signature Feraligatr.
static void PrepareSilverAce(struct TrainerMon *mon)
{
    static const struct {
        u16 starter, species;
        enum Move moves[MAX_MON_MOVES];
    } aces[] = {
        {SPECIES_TOTODILE, SPECIES_FERALIGATR, {MOVE_WATERFALL, MOVE_ICE_FANG, MOVE_CRUNCH, MOVE_DRAGON_DANCE}},
        {SPECIES_CYNDAQUIL, SPECIES_TYPHLOSION, {MOVE_FLAMETHROWER, MOVE_FOCUS_BLAST, MOVE_SWIFT, MOVE_PROTECT}},
        {SPECIES_CHIKORITA, SPECIES_MEGANIUM, {MOVE_ENERGY_BALL, MOVE_LIGHT_SCREEN, MOVE_BODY_SLAM, MOVE_SYNTHESIS}},
        {SPECIES_CHARMANDER, SPECIES_CHARIZARD, {MOVE_FLAMETHROWER, MOVE_AIR_SLASH, MOVE_DRAGON_PULSE, MOVE_PROTECT}},
        {SPECIES_SQUIRTLE, SPECIES_BLASTOISE, {MOVE_WATER_PULSE, MOVE_ICE_BEAM, MOVE_FLASH_CANNON, MOVE_PROTECT}},
        {SPECIES_BULBASAUR, SPECIES_VENUSAUR, {MOVE_ENERGY_BALL, MOVE_SLUDGE_BOMB, MOVE_SLEEP_POWDER, MOVE_SYNTHESIS}},
    };
    u16 starter = HorizonSave_GetStartRegion() == HORIZON_REGION_JOHTO
        ? HorizonM2b_Counterstarter() : HorizonKanto_SilverCounterstarter();
    // Branching regional evolutions must not change the stolen starter.
    u8 index = 0;
    for (u8 i = 1; i < ARRAY_COUNT(aces); i++)
        if (starter == aces[i].starter)
            index = i;
    mon->species = aces[index].species;
    memcpy(mon->moves, aces[index].moves, sizeof(mon->moves));
}
#endif

void HorizonRules_PrepareTrainerMon(struct TrainerMon *mon, u16 trainerId, u8 partyIdx, u8 partySize)
{
    u8 level = HorizonRules_ScaleTrainerLevel(trainerId, partyIdx, partySize);
    if (level != 0)
        mon->lvl = level;

#ifdef HORIZON_M5_WORLD
    if (trainerId >= TRAINER_LANCE_DRAGONS_DEN && trainerId <= TRAINER_BUCK_BATTLEGROUND)
    {
        if (trainerId == TRAINER_SILVER_INDIGO_REMATCH && partyIdx + 1 == partySize)
            PrepareSilverAce(mon);
        return;
    }
    if (HorizonM5_IsWorldTrainer(trainerId))
    {
        if (!HorizonRules_IsAllowedSpecies(mon->species))
            mon->species = SPECIES_RATTATA;
        return;
    }
#endif
    const struct HorizonTrainerTeam *team = HorizonRules_GetTrainerTeam(trainerId);
    u16 dex = 0;
    if (team != NULL)
    {
        u8 rosterIdx = partyIdx + 1 == partySize ? team->size - 1 : partyIdx;
        dex = team->nationalDex[rosterIdx];
        mon->heldItem = ITEM_NONE;
    }
#ifdef HORIZON_M5_WORLD
    if (trainerId == TRAINER_HORIZON_BARRY)
    {
        static const u16 counters[] = {390, 390, 393, 387};
        u8 choice = HorizonEntry_GetChoice(HORIZON_REGION_SINNOH);
        mon->species = NationalPokedexNumToSpecies(counters[choice < ARRAY_COUNT(counters) ? choice : 0]);
        mon->nickname = NULL;
        mon->gender = TRAINER_MON_RANDOM_GENDER;
        dex = 0; // Use the same scaled level evolution as Silver below.
    }
    if (HorizonRules_IsSilver(trainerId) && partyIdx + 1 == partySize)
    {
        u16 starter = HorizonSave_GetStartRegion() == HORIZON_REGION_JOHTO
            ? HorizonM2b_Counterstarter() : HorizonKanto_SilverCounterstarter();
        if (starter != SPECIES_NONE)
        {
            mon->species = starter;
            dex = 0; // Evolve the stolen species at the scaled level.
        }
    }
#elif defined(HORIZON_JOHTO_MAPS)
    if (trainerId == TRAINER_SILVER && team != NULL && dex == 0)
        dex = HorizonM2b_Counterstarter();
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    if (team != NULL && trainerId >= TRAINER_HORIZON_SINNOH_BARRY_203
        && trainerId <= TRAINER_HORIZON_SINNOH_BARRY_LEAGUE)
    {
        static const u16 counters[] = {390, 390, 393, 387};
        u8 choice = HorizonEntry_GetChoice(HORIZON_REGION_SINNOH);
        // Barry's complementary pair changes with his starter as in Platinum.
        if (choice == 2 && (dex == 418 || dex == 419))
            dex = dex == 418 ? 77 : 78;
        if (choice == 3 && (dex == 315 || dex == 407))
            dex = dex == 315 ? 77 : 78;
        if (dex == 0)
            mon->species = HorizonRules_ResolveRegularEvolution(
                NationalPokedexNumToSpecies(counters[choice < ARRAY_COUNT(counters) ? choice : 0]), mon->lvl);
    }
#endif
    if (dex != 0)
    {
        mon->species = NationalPokedexNumToSpecies(dex);
        mon->nickname = NULL;
        mon->gender = TRAINER_MON_RANDOM_GENDER;
    }

    if (!HorizonRules_IsAllowedSpecies(mon->species))
    {
        mon->species = NationalPokedexNumToSpecies(GetNationalDexForGate(mon->species));
        mon->gender = TRAINER_MON_RANDOM_GENDER;
        mon->nickname = NULL;
        // An out-of-profile template with no legal base species still needs a valid opponent.
        if (!HorizonRules_IsAllowedSpecies(mon->species))
            mon->species = SPECIES_RATTATA;
    }
    if (dex == 0)
        mon->species = HorizonRules_ResolveRegularEvolution(mon->species, mon->lvl);

    mon->ability = ABILITY_NONE;
    if (team != NULL && partyIdx + 1 == partySize && HorizonRules_TrainerTier(HorizonSave_GetTotalBadges()) >= 2)
        mon->heldItem = ITEM_SITRUS_BERRY;
#ifdef HORIZON_M5_WORLD
    if (trainerId == TRAINER_HORIZON_KANTO_RED && mon->species == SPECIES_PIKACHU)
        mon->heldItem = ITEM_LIGHT_BALL;
#endif
}

void HorizonRules_ResetTrainerMovesForLevel(struct Pokemon *mon)
{
    u8 ppBonuses = 0;
    SetMonData(mon, MON_DATA_PP_BONUSES, &ppBonuses);
    GiveMonInitialMoveset(mon);
}

void HorizonRules_SetTrainerAceMove(struct Pokemon *mon, u16 trainerId)
{
    const struct HorizonTrainerRoster *roster = GetRosterForTrainer(trainerId);
    if (roster != NULL && roster->aceRoost && GiveMoveToMon(mon, MOVE_ROOST) == MON_HAS_MAX_MOVES)
        DeleteFirstMoveAndGiveMoveToMon(mon, MOVE_ROOST);
}

#ifdef HORIZON_M5_WORLD
static bool32 ReliableAttack(enum Move move)
{
    // Do not count moves that require an incoming hit, sleep, or fainting.
    switch (move)
    {
    case MOVE_NONE:
    case MOVE_EXPLOSION:
    case MOVE_SELF_DESTRUCT:
    case MOVE_SNORE:
    case MOVE_DREAM_EATER:
    case MOVE_SUCKER_PUNCH:
    case MOVE_FOCUS_PUNCH:
    case MOVE_LAST_RESORT:
    case MOVE_FAKE_OUT:
    case MOVE_SPIT_UP:
    case MOVE_NATURAL_GIFT:
    case MOVE_FLING:
        return FALSE;
    default:
        return GetMoveCategory(move) != DAMAGE_CATEGORY_STATUS && GetMovePower(move) > 1;
    }
}

static bool32 MatchesType(u16 species, enum Move move)
{
    return GetMoveType(move) == GetSpeciesType(species, 0) || GetMoveType(move) == GetSpeciesType(species, 1);
}

static enum Move BossAttack(u16 species, u8 level)
{
    // Prefer a same-type attack already available at this level. Use a
    // compatible Gen IV machine for stone evolutions and thin learnsets.
    static const enum Move machines[] = {
        MOVE_WATER_PULSE, MOVE_SHOCK_WAVE, MOVE_AERIAL_ACE, MOVE_ROCK_TOMB, MOVE_GIGA_DRAIN,
        MOVE_THIEF, MOVE_STEEL_WING, MOVE_BRICK_BREAK, MOVE_DIG, MOVE_SHADOW_CLAW, MOVE_U_TURN,
        MOVE_X_SCISSOR, MOVE_SHADOW_BALL, MOVE_DRAGON_CLAW, MOVE_FLASH_CANNON, MOVE_PSYCHIC,
        MOVE_POISON_JAB, MOVE_DARK_PULSE, MOVE_FLAMETHROWER, MOVE_ICE_BEAM, MOVE_THUNDERBOLT,
        MOVE_ENERGY_BALL, MOVE_ROCK_SLIDE, MOVE_EARTHQUAKE, MOVE_SURF, MOVE_FACADE,
    };
    enum Move best = MOVE_NONE;
    u32 score = 0;
    for (const struct LevelUpMove *p = GetSpeciesLevelUpLearnset(species); p->move != LEVEL_UP_MOVE_END; p++)
    {
        if (p->level > level || !ReliableAttack(p->move))
            continue;
        u32 value = GetMovePower(p->move) + (MatchesType(species, p->move) ? 256 : 0);
        if (value > score)
        {
            best = p->move;
            score = value;
        }
    }
    for (u32 i = 0; i < ARRAY_COUNT(machines); i++)
    {
        enum Move move = machines[i];
        if (!MatchesType(species, move))
            continue;
        u32 power = GetMovePower(move);
        u32 value = 256 + power;
        if (power > (level < 25 ? 65 : 100))
            value = 257;
        if (value > score && CanLearnTeachableMove(species, move))
        {
            best = move;
            score = value;
        }
    }
    // Cocoon stages retain their pre-evolution's attack. Very early
    // Magikarp and Ralts may only have Splash or Growl at their level.
    if (species == SPECIES_KAKUNA)
        return MOVE_POISON_STING;
    if (species == SPECIES_RALTS && best == MOVE_NONE)
        return MOVE_CONFUSION;
    return best == MOVE_NONE ? MOVE_TACKLE : best;
}

static void AddBossMove(struct Pokemon *mon, enum Move move, u8 *protectedSlots)
{
    if (move == MOVE_NONE)
        return;
    u8 slot = 0;
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
    {
        enum Move known = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (known == move)
        {
            *protectedSlots |= 1 << i;
            return;
        }
        if (known == MOVE_NONE)
        {
            slot = i;
            break;
        }
        if (!(*protectedSlots & (1 << i))
            && ((*protectedSlots & (1 << slot)) || !ReliableAttack(known)))
            slot = i;
    }
    SetMonMoveSlot(mon, move, slot);
    *protectedSlots |= 1 << slot;
}

void HorizonRules_FinishBossMoves(struct Pokemon *mon, u16 trainerId, bool8 ace)
{
    const struct HorizonTrainerRoster *roster = GetRosterForTrainer(trainerId);
    if (!roster && !HorizonRules_IsSilver(trainerId) && trainerId != TRAINER_HORIZON_BARRY
        && trainerId != TRAINER_HORIZON_KANTO_MENTOR && !IsHoennRival(trainerId))
    {
        switch (GetTrainerClassFromId(trainerId))
        {
        case TRAINER_CLASS_AQUA_LEADER:
        case TRAINER_CLASS_MAGMA_LEADER:
        case TRAINER_CLASS_AQUA_ADMIN:
        case TRAINER_CLASS_MAGMA_ADMIN:
            break;
        default:
            return;
        }
    }

    u16 species = GetMonData(mon, MON_DATA_SPECIES);
    u8 level = GetMonData(mon, MON_DATA_LEVEL);
    u8 keep = 0;
    if (ace && roster != NULL)
    {
        if (roster->role == HORIZON_OPPONENT_GYM)
        {
            static const enum Move signatures[][8] = {
                [HORIZON_REGION_JOHTO] = {MOVE_ROOST, MOVE_U_TURN, MOVE_ROLLOUT, MOVE_SHADOW_BALL,
                    MOVE_DYNAMIC_PUNCH, MOVE_IRON_TAIL, MOVE_ICE_BEAM, MOVE_DRAGON_PULSE},
                [HORIZON_REGION_KANTO] = {MOVE_ROCK_TOMB, MOVE_WATER_PULSE, MOVE_SHOCK_WAVE, MOVE_GIGA_DRAIN,
                    MOVE_SLUDGE_BOMB, MOVE_PSYCHIC, MOVE_FLAMETHROWER, MOVE_AERIAL_ACE},
                [HORIZON_REGION_HOENN] = {MOVE_ROCK_TOMB, MOVE_BULK_UP, MOVE_SHOCK_WAVE, MOVE_OVERHEAT,
                    MOVE_FACADE, MOVE_AERIAL_ACE, MOVE_PSYCHIC, MOVE_WATER_PULSE},
                [HORIZON_REGION_SINNOH] = {MOVE_ROCK_SLIDE, MOVE_GRASS_KNOT, MOVE_SHADOW_BALL, MOVE_DRAIN_PUNCH,
                    MOVE_BRINE, MOVE_FLASH_CANNON, MOVE_AVALANCHE, MOVE_THUNDERBOLT},
            };
            enum Move move = signatures[roster->region][roster->badge];
            if (species == SPECIES_ARCANINE)
                move = MOVE_FLAMETHROWER;
            if (move == MOVE_WATER_PULSE && level >= 35)
                move = MOVE_SURF;
            if (move == MOVE_SHOCK_WAVE && level >= 35)
                move = MOVE_THUNDERBOLT;
            AddBossMove(mon, move, &keep);
        }
        else if (roster->role == HORIZON_OPPONENT_RED)
        {
            AddBossMove(mon, MOVE_VOLT_TACKLE, &keep);
            AddBossMove(mon, MOVE_THUNDERBOLT, &keep);
        }
        else if (trainerId == TRAINER_LANCE)
            AddBossMove(mon, MOVE_OUTRAGE, &keep);
        else if (trainerId == TRAINER_HORIZON_SINNOH_CYNTHIA)
        {
            AddBossMove(mon, MOVE_EARTHQUAKE, &keep);
            AddBossMove(mon, MOVE_DRAGON_CLAW, &keep);
        }
    }
    bool32 attack = FALSE;
    for (u8 i = 0; i < MAX_MON_MOVES; i++)
    {
        enum Move move = GetMonData(mon, MON_DATA_MOVE1 + i);
        if (!ReliableAttack(move))
            continue;
        if (MatchesType(species, move))
            return;
        attack = TRUE;
    }
    enum Move move = BossAttack(species, level);
    if (!attack || MatchesType(species, move))
        AddBossMove(mon, move, &keep);
}

void HorizonRules_PreparePartner(struct TrainerMon *mon, u16 partner, u8 slot, u8 size)
{
    if (partner == TRAINER_PARTNER(PARTNER_BARRY_POSTGAME) || partner == TRAINER_PARTNER(PARTNER_BUCK_STARK))
    {
        u16 foe = partner == TRAINER_PARTNER(PARTNER_BARRY_POSTGAME) ? TRAINER_FLINT_FIGHT_AREA : TRAINER_MARS_STARK;
        mon->lvl = HorizonRules_ScaleTrainerLevel(foe, slot, size);
        return;
    }
    if (partner == TRAINER_PARTNER(PARTNER_SILVER))
    {
        mon->lvl = HorizonRules_ScaleTrainerLevel(TRAINER_LANCE_DRAGONS_DEN, slot, size);
        if (slot + 1 == size)
            PrepareSilverAce(mon);
        return;
    }
    if (partner != TRAINER_PARTNER(PARTNER_HORIZON_ASSISTANT) && partner != TRAINER_PARTNER(PARTNER_HORIZON_BARRY))
        return;
    bool32 barry = partner == TRAINER_PARTNER(PARTNER_HORIZON_BARRY);
    u8 level = HorizonRules_Target(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount());
    mon->lvl = max(level, barry ? 36 : 10) + slot;
    if (slot + 1 != size)
        return;
    // Barry takes the counter, Rowan's assistant takes the remaining starter.
    static const struct {
        u16 species;
        enum Move moves[MAX_MON_MOVES];
    } starters[] = {
        {SPECIES_TURTWIG, {MOVE_TACKLE, MOVE_WITHDRAW, MOVE_ABSORB, MOVE_NONE}},
        {SPECIES_CHIMCHAR, {MOVE_SCRATCH, MOVE_LEER, MOVE_EMBER, MOVE_TAUNT}},
        {SPECIES_PIPLUP, {MOVE_POUND, MOVE_GROWL, MOVE_BUBBLE, MOVE_NONE}},
        {SPECIES_TORTERRA, {MOVE_RAZOR_LEAF, MOVE_CRUNCH, MOVE_EARTHQUAKE, MOVE_LEECH_SEED}},
        {SPECIES_INFERNAPE, {MOVE_FLAME_WHEEL, MOVE_CLOSE_COMBAT, MOVE_MACH_PUNCH, MOVE_AERIAL_ACE}},
        {SPECIES_EMPOLEON, {MOVE_BUBBLE_BEAM, MOVE_METAL_CLAW, MOVE_AQUA_JET, MOVE_PECK}},
    };
    u8 choice = HorizonEntry_GetChoice(HORIZON_REGION_SINNOH);
    choice = (choice >= 1 && choice <= 3) ? choice : 1;
    u8 index = (choice + !barry) % 3 + (mon->lvl >= 36 ? 3 : 0);
    mon->species = HorizonRules_ResolveRegularEvolution(starters[index].species, mon->lvl);
    memcpy(mon->moves, starters[index].moves, sizeof(mon->moves));
}
#endif

bool8 HorizonRules_IsExpShareActive(void)
{
#ifdef HORIZON_M5_WORLD
    return HorizonSave_GetExpShareEnabled() && HorizonRules_HasExpShare();
}

bool8 HorizonRules_HasExpShare(void)
{
    if (FlagGet(FLAG_RECEIVED_EXP_SHARE))
        return TRUE;
#else
    if (!HorizonSave_GetExpShareEnabled())
        return FALSE;
#endif
    if (CheckBagHasItem(ITEM_EXP_SHARE, 1))
        return TRUE;
    for (u8 i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];
        if (GetMonData(mon, MON_DATA_SPECIES_OR_EGG) != SPECIES_NONE
         && GetMonData(mon, MON_DATA_HELD_ITEM) == ITEM_EXP_SHARE)
            return TRUE;
    }
    return FALSE;
}

u32 HorizonRules_ComputeBattleExpGain(struct Pokemon *mon, u32 base, bool8 participated, bool8 sharing, bool8 trainer)
{
    u16 species = GetMonData(mon, MON_DATA_SPECIES_OR_EGG);
    if (species == SPECIES_NONE || species == SPECIES_EGG || GetMonData(mon, MON_DATA_HP) == 0)
        return 0;

    bool8 luckyEgg = GetItemHoldEffect(GetMonData(mon, MON_DATA_HELD_ITEM)) == HOLD_EFFECT_LUCKY_EGG;
    u32 trade = 0;
    if (IsTradedMon(mon))
        trade = GetMonData(mon, MON_DATA_LANGUAGE) == gGameLanguage ? 1 : 2;

    u32 raw = HorizonRules_BaseExp(base, participated, sharing, luckyEgg, trainer, trade);
    u32 target = HorizonRules_Target(HorizonSave_GetTotalBadges(), HorizonSave_GetQualificationCount());
    const u32 *growth = gExperienceTables[gSpeciesInfo[species].growthRate];
    return HorizonRules_BattleGain(GetMonData(mon, MON_DATA_EXP), GetMonData(mon, MON_DATA_LEVEL),
                                  target, raw, growth, TRUE, FALSE);
}

u32 HorizonRules_ComputeDaycareStepExp(u8 slot, struct BoxPokemon *mon)
{
    u16 species = GetBoxMonData(mon, MON_DATA_SPECIES_OR_EGG);
    if (slot >= DAYCARE_MON_COUNT || species == SPECIES_NONE || species == SPECIES_EGG)
        return 0;

    const u32 *growth = gExperienceTables[gSpeciesInfo[species].growthRate];
    u32 exp = GetBoxMonData(mon, MON_DATA_EXP);
    u32 earned = gSaveBlock1Ptr->daycare.mons[slot].steps;
    u32 credit = HorizonSave_GetDaycareCredit(slot);
    u32 oldCredit = credit;
    u8 badges = HorizonSave_GetTotalBadges();
    u8 qualifications = HorizonSave_GetQualificationCount();
    u8 level = 1;
    u8 high = MAX_LEVEL;

    if (exp >= growth[MAX_LEVEL] || earned >= growth[MAX_LEVEL] - exp)
        exp = growth[MAX_LEVEL];
    else
        exp += earned;
    while (level < high)
    {
        u8 mid = (level + high + 1) / 2;
        if (exp >= growth[mid])
            level = mid;
        else
            high = mid - 1;
    }

#ifdef HORIZON_M4_JOHTO_MAPS
    bool8 firstLeague = FlagGet(FLAG_SYS_GAME_CLEAR) || qualifications > 0;
    firstLeague |= HorizonM4_HasIndigoVictory();
#endif
    u32 gain = HorizonRules_DaycareGain(exp, level, HorizonRules_BaseTarget(badges, qualifications),
                                      HorizonRules_DaycarePeriod(badges,
#ifdef HORIZON_M4_JOHTO_MAPS
                                      firstLeague
#else
                                      FlagGet(FLAG_SYS_GAME_CLEAR) || qualifications > 0
#endif
                                      ),
                                      &credit, growth);
    if (credit != oldCredit)
        HorizonSave_SetDaycareCredit(slot, credit);
    return gain;
}

bool8 HorizonRules_AdvanceBreedingPhase(void)
{
    u8 phase = HorizonSave_GetBreedingPhase();
    bool8 due = HorizonRules_NextBreedingPhase(&phase);
    HorizonSave_SetBreedingPhase(phase);
    return due;
}

enum PickupStage
{
    PICKUP_EVOLUTION,
    PICKUP_LEVEL_MOVES,
    PICKUP_EGG_MOVES,
    PICKUP_FINISHED,
};

static EWRAM_DATA struct HorizonPickupKey sPickupQueue[PARTY_SIZE] = {0};
static EWRAM_DATA u8 sPickupCount = 0;
static EWRAM_DATA u32 sPickupMask = 0;
static EWRAM_DATA u8 sPickupStage = PICKUP_EVOLUTION;
static EWRAM_DATA const struct EvolutionParam *sPickupEvolutionParams = NULL;

static void Task_DaycarePickup(u8 taskId);

static void CB2_ReturnFromDaycareEvolution(void)
{
    sPickupEvolutionParams = NULL;
    CB2_ReturnToField();
}

static const struct EvolutionParam *GetPickupEvolutionParams(struct Pokemon *mon, enum Species target)
{
    const struct Evolution *evo = GetSpeciesEvolutions(GetMonData(mon, MON_DATA_SPECIES));
    u8 level = GetMonData(mon, MON_DATA_LEVEL);

    for (; evo->method != EVOLUTIONS_END; evo++)
    {
        if (evo->method == EVO_LEVEL && evo->param <= level && evo->targetSpecies == target
         && DoesMonMeetAdditionalConditions(mon, evo->params, NULL, PARTY_SIZE, NULL, CHECK_EVO))
            return evo->params;
    }
    return NULL;
}

void HorizonRules_CommitDaycareEvolution(struct Pokemon *mon)
{
    if (gCB2_AfterEvolution != CB2_ReturnFromDaycareEvolution)
        return;

    // Eligibility was checked before the scene. Conditions such as time of day
    // can change during the animation, so only apply the selected entry's costs.
    for (const struct EvolutionParam *param = sPickupEvolutionParams;
         param != NULL && param->condition != CONDITIONS_END; param++)
    {
        if (param->condition == IF_HOLD_ITEM)
        {
            enum Item item = ITEM_NONE;
            SetMonData(mon, MON_DATA_HELD_ITEM, &item);
        }
        else if (param->condition == IF_BAG_ITEM_COUNT)
        {
            RemoveBagItem(param->arg1, param->arg2);
        }
    }
    sPickupEvolutionParams = NULL;
}

static bool8 FieldCB_ReturnFromDaycarePickup(void)
{
    FieldCB_WarpExitFadeFromBlack();
    CreateTask(Task_DaycarePickup, 10);
    return TRUE;
}

static struct HorizonPickupKey MakePickupKey(u8 slot)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][slot];
    return (struct HorizonPickupKey)
    {
        .slot = slot,
        .personality = GetMonData(mon, MON_DATA_PERSONALITY),
        .digest = Crc32B((const u8 *)&mon->box, sizeof(mon->box)),
    };
}

static void OpenDaycareReminder(u8 taskId, u8 slot, enum MoveRelearnerStates mode)
{
    gSpecialVar_0x8004 = slot;
    gMoveRelearnerState = mode;
    gInitialSummaryScreenCallback = NULL;
    gFieldCallback2 = FieldCB_ReturnFromDaycarePickup;
    DestroyTask(taskId);
    TeachMoveRelearnerMove();
}

#ifdef HORIZON_M5_WORLD
_Static_assert(PARTY_SIZE == HORIZON_RULES_PARTY_SIZE, "Pickup party capacity");

static void ClearPendingPickup(void)
{
    sPickupCount = 0;
    sPickupMask = 0;
    sPickupStage = PICKUP_EVOLUTION;
    sPickupEvolutionParams = NULL;
}
#endif

static void Task_DaycarePickup(u8 taskId)
{
#ifdef HORIZON_M5_WORLD
    u8 count = gPartiesCount[B_TRAINER_PLAYER];
    if (count > PARTY_SIZE || !count || sPickupCount > PARTY_SIZE || (sPickupMask >> count))
    {
        ClearPendingPickup();
        DestroyTask(taskId);
        return;
    }
#endif
    if (ScriptContext_IsEnabled() || ArePlayerFieldControlsLocked()
     || !IsFieldMessageBoxHidden() || gPaletteFade.active)
        return;

    if (sPickupCount != 0)
    {
        struct HorizonPickupKey party[PARTY_SIZE];
#ifndef HORIZON_M5_WORLD
        u8 count = gPartiesCount[B_TRAINER_PLAYER];
#endif
        for (u8 i = 0; i < count; i++)
            party[i] = MakePickupKey(i);
        sPickupMask = HorizonRules_PickupMask(sPickupQueue, sPickupCount, party, count);
        sPickupCount = 0;
    }

    while (sPickupMask != 0)
    {
        u8 slot = __builtin_ctz(sPickupMask);
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][slot];
        if (sPickupStage == PICKUP_EVOLUTION)
        {
            bool32 canStop = TRUE;
            enum Species species = GetEvolutionTargetSpecies(mon, EVO_MODE_NORMAL, ITEM_NONE, NULL, &canStop, CHECK_EVO);
            sPickupStage = PICKUP_LEVEL_MOVES;
            if (HorizonRules_IsAllowedSpecies(species))
            {
                sPickupEvolutionParams = GetPickupEvolutionParams(mon, species);
                LockPlayerFieldControls();
                gFieldCallback2 = FieldCB_ReturnFromDaycarePickup;
                gCB2_AfterEvolution = CB2_ReturnFromDaycareEvolution;
                DestroyTask(taskId);
                BeginEvolutionScene(mon, species, canStop, slot);
                return;
            }
        }

        struct BoxPokemon *box = &mon->box;
        if (sPickupStage == PICKUP_LEVEL_MOVES)
        {
            sPickupStage = PICKUP_EGG_MOVES;
            if (HasMoveToRelearn(box, MOVE_RELEARNER_LEVEL_UP_MOVES))
            {
                OpenDaycareReminder(taskId, slot, MOVE_RELEARNER_LEVEL_UP_MOVES);
                return;
            }
        }
        if (sPickupStage == PICKUP_EGG_MOVES)
        {
            sPickupStage = PICKUP_FINISHED;
            if (HasMoveToRelearn(box, MOVE_RELEARNER_DAYCARE_EGG_MOVES))
            {
                OpenDaycareReminder(taskId, slot, MOVE_RELEARNER_DAYCARE_EGG_MOVES);
                return;
            }
        }

        sPickupMask &= ~(1u << slot);
        sPickupStage = PICKUP_EVOLUTION;
    }
    DestroyTask(taskId);
}

void HorizonRules_QueueDaycarePickup(u8 slot)
{
#ifdef HORIZON_M5_WORLD
    if (!HorizonRules_ValidPickupSlot(slot, gPartiesCount[B_TRAINER_PLAYER]))
    {
        ClearPendingPickup();
        return;
    }
#endif
    if (FindTaskIdByFunc(Task_DaycarePickup) == TASK_NONE)
    {
        sPickupCount = 0;
        sPickupMask = 0;
        sPickupStage = PICKUP_EVOLUTION;
        CreateTask(Task_DaycarePickup, 10);
    }
    if (slot < gPartiesCount[B_TRAINER_PLAYER] && sPickupCount < PARTY_SIZE)
        sPickupQueue[sPickupCount++] = MakePickupKey(slot);
}
#endif
