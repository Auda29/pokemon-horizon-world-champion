#ifndef HORIZON_GBA_M4_H
#define HORIZON_GBA_M4_H

#include "horizon_gba_entry.h"

// Keep each access check and its notice together. Older profiles and host
// tests use the same predicates without linking M5 event scripts.
#if defined(HORIZON_M5_WORLD) && defined(HORIZON_GBA_NATIVE)
typedef const u8 *HorizonGateResult;
#define HORIZON_GATE(condition, script) do { \
    extern const u8 script[]; \
    return (condition) ? script : NULL; \
} while (0)
#else
typedef bool8 HorizonGateResult;
#define HORIZON_GATE(condition, script) return (condition)
#endif

#ifdef HORIZON_M4_SINNOH_FOUNDATION
#include "horizon_gba_sinnoh_maps.h"
#define HORIZON_SINNOH_SHORE_MIGRATED 216
#define HORIZON_SINNOH_VERITY_CRISIS 217
#define HORIZON_SINNOH_VALOR_CRISIS 218
#define HORIZON_SINNOH_ACUITY_CRISIS 219
#define HORIZON_SINNOH_DISTORTED_SUMMIT 220
bool8 HorizonM4_IsSinnohMap(u16 map);
bool8 HorizonM4_BlocksSinnohTransition(u16 current, u16 destination);
bool8 HorizonM4_CanFlySinnoh(u16 map);
#ifdef HORIZON_GBA_NATIVE
bool8 HorizonM4_MigrateSinnohSave(void);
void HorizonM4_SyncSinnohShoreObjects(void);
void HorizonM4_SyncSinnohMapObjects(void);
void HorizonM4_EnsureSinnohGymLanding(void);
#endif
#endif

#ifdef HORIZON_M4_KANTO_MAPS
bool8 HorizonM4_IsChangedKantoMap(u16 map);
bool8 HorizonM4_EncounterEligible(u16 map, u16 attributes, u8 type, bool8 original);
#define HORIZON_M4_KANTO_MIGRATED 219
#ifdef HORIZON_GBA_NATIVE
bool8 HorizonM4_IsWildEncounterAt(s16 x, s16 y, u8 type, bool8 original);
bool8 HorizonM4_IsPlayerWildEncounter(u8 type, bool8 original);
void HorizonM4_MigratePalletSave(void);
void HorizonM4_OnKantoWarpArrival(void);
#endif
#endif
u16 HorizonM4_CountHoennBadges(void);
u16 HorizonM4_HasLeagueBadges(void);
#ifdef HORIZON_M4_JOHTO_MAPS
bool8 HorizonM4_GetOpponentDefeated(u8 region, u16 opponent);
bool8 HorizonM4_SetOpponentDefeated(u8 region, u16 opponent, bool8 defeated);
bool8 HorizonM4_HasIndigoLeagueBadges(void);
#define HORIZON_M4_FLAG_PROTON 196
#define HORIZON_M4_FLAG_CUT 197
#define HORIZON_M4_FLAG_BOTTLE 198
#define HORIZON_M4_FLAG_SUDOWOODO 199
#define HORIZON_M4_FLAG_BURNED_RIVAL 200
#define HORIZON_M4_FLAG_BEASTS 201
#define HORIZON_M4_FLAG_SURF 202
#define HORIZON_M4_FLAG_AMPHY 203
#define HORIZON_M4_FLAG_POTION 204
#define HORIZON_M4_FLAG_JASMINE 205
#define HORIZON_M4_FLAG_RAGE 206
#define HORIZON_M4_FLAG_PETREL 207
#define HORIZON_M4_FLAG_ARIANA 208
#define HORIZON_M4_FLAG_SIGNAL 209
#define HORIZON_M4_FLAG_ROCKET_CLIMAX 210
#define HORIZON_M4_FLAG_CLAIR 211
#define HORIZON_M4_FLAG_INDIGO_WIN 212
#define HORIZON_M4_FLAG_FLY 213
#define HORIZON_M4_FLAG_STRENGTH 214
#define HORIZON_M4_FLAG_SMASH 215
#define HORIZON_M4_FLAG_WHIRLPOOL 216
#define HORIZON_M4_FLAG_WATERFALL 217
#define HORIZON_M4_FLAG_CIANWOOD_SWITCH 218
#define HORIZON_M4_FLAG_TM_BASE 176
u16 HorizonM4_CountJohtoBadges(void);
bool8 HorizonM4_RadioTowerOpen(void);
bool8 HorizonM4_HasIndigoVictory(void);
bool8 HorizonM4_RecordIndigoVictory(void);
HorizonGateResult HorizonM4_JohtoGate(u16 current, u16 destination);
bool8 HorizonM4_BlocksJohtoTransition(u16 current, u16 destination);
#ifdef HORIZON_GBA_NATIVE
u16 HorizonM4_HasJohtoBadge(void);
u16 HorizonM4_JohtoGift(void);
u16 HorizonM4_GrantJohtoBadge(void);
u16 HorizonM4_IndigoBegin(void);
u16 HorizonM4_IndigoRecord(void);
void HorizonM4_RedGyarados(void);
bool8 HorizonM4_ShouldSkipSavedMapView(void);
void HorizonM4_SyncRoute36Templates(void);
#endif
#endif

#ifdef HORIZON_GBA_NATIVE
u16 HorizonM4_HoennGift(void);
u16 HorizonM4_StartHoennRoamer(void);
#ifdef HORIZON_M5_WORLD
u8 HorizonM5_HoennRoamerLevel(void);
#endif
#endif

#endif
