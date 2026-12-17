#ifndef HORIZON_GBA_M2B_H
#define HORIZON_GBA_M2B_H

/* HZSV v3 Johto regional flag bank. Also used by the field scripts. */
#define HORIZON_M2B_FLAG_SUPPLIES_BALLS 184
#define HORIZON_M2B_FLAG_SUPPLIES_POTIONS 185
#define HORIZON_M2B_FLAG_BERRY 186
#define HORIZON_M2B_FLAG_TOWER_SCENE 187
#define HORIZON_M2B_FLAG_MYSTERY_EGG 188
#define HORIZON_M2B_FLAG_TM51 189
#define HORIZON_M2B_FLAG_PICKUP_CALL 190
#define HORIZON_M2B_FLAG_TOGEPI_EGG 191
#define HORIZON_M2B_FLAG_COMPLETION_ANNOUNCED 193
#define HORIZON_M2B_FLAG_POST_HANDOFF 194
#define HORIZON_M2B_FLAG_FLASH 195

#include "horizon_gba_entry.h"

#ifndef HORIZON_M2B_SCRIPT_CONSTANTS_ONLY

bool8 HorizonM2b_IsFrontierActive(void);
bool8 HorizonM2b_TryAnnounceCompletion(void);
enum HorizonEntryResult HorizonM2b_CheckNewBarkPier(void);
u16 HorizonM2b_Counterstarter(void);

#ifdef HORIZON_JOHTO_MAPS
bool8 HorizonM2b_BlocksMap(u16 destination);
bool8 HorizonM2b_BlocksTransition(u16 current, u16 destination);
const u8 *HorizonM2b_GetApproachScript(u16 map, s16 x, s16 y);
u16 HorizonM2b_GetStoryFlag(void);
void HorizonM2b_SetStoryFlag(void);
u16 HorizonM2b_GetStarterChoice(void);
u16 HorizonM2b_GiveStarter(void);
u16 HorizonM2b_ReceiveMysteryEgg(void);
u16 HorizonM2b_CompletePrologue(void);
u16 HorizonM2b_GrantZephyrBadge(void);
u16 HorizonM2b_HasZephyrBadge(void);
u16 HorizonM2b_GiveTogepiEgg(void);
u16 HorizonM2b_VisitPier(void);
u16 HorizonM2b_AnnounceCompletion(void);
#endif
#endif

#endif
