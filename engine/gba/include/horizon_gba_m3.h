#ifndef HORIZON_GBA_M3_H
#define HORIZON_GBA_M3_H

#ifdef HORIZON_M3_HUB
#include "horizon_gba_entry.h"

bool8 HorizonM3_GrantPass(u8 region);
u8 HorizonM3_MenuDestination(u8 local, u16 choice);

#ifdef HORIZON_M4_HOENN
u16 HorizonM4_IsLocalPierDiscovered(void);
#endif

#ifdef HORIZON_GBA_NATIVE
void HorizonM3_SelectStartRegion(u8 region);
u8 HorizonM3_GetStartRegionChoice(void);
void HorizonM3_OnWarpArrival(void);
bool8 HorizonM3_IsRecoveryHouse(u32 healLocation);
#ifdef HORIZON_M5_WORLD
bool8 HorizonM5_IsOpeningExit(u16 current, u16 destination);
#endif
bool8 HorizonM3_BlocksTransition(u16 current, u16 destination);
#ifdef HORIZON_M5_WORLD
void HorizonM3_RememberLastHealLocation(void);
void HorizonM3_RestoreRegionHeal(u8 region);
void HorizonM3_WarpToHarbor(u8 region);
#endif
u32 HorizonM3_PalletWarpBehavior(s32 x, s32 y, u32 originalBehavior);

u16 HorizonM3_DiscoverPier(void);
u16 HorizonM3_IsGuestHere(void);
void HorizonM3_ShowDestinations(void);
u16 HorizonM3_CheckCrossing(void);
void HorizonM3_Cross(void);
u16 HorizonM3_ProfessorPass(void);
u16 HorizonM3_StarterState(void);
u16 HorizonM3_GetStarterChoice(void);
u16 HorizonM3_GiveStarter(void);
u16 HorizonM3_WatchReport(void);
u16 HorizonM3_VisitBarry(void);
u16 HorizonM3_HasVisitedBarry(void);
u16 HorizonM3_BarryBattleState(void);
void HorizonM3_BarryWon(void);
u16 HorizonM3_CompleteSinnoh(void);
#endif
#endif
#endif
