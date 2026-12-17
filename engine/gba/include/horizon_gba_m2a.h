#ifndef HORIZON_GBA_M2A_H
#define HORIZON_GBA_M2A_H

#include "horizon_gba_world.h"

/* Hoenn regional flag bank, reserved for the first M2a completion message. */
#define HORIZON_M2A_FLAG_COMPLETION_ANNOUNCED 193

bool8 HorizonM2a_IsFrontierActive(void);
bool8 HorizonM2a_TryAnnounceCompletion(bool8 rockTombAwarded);

#ifdef HORIZON_GBA_NATIVE
bool8 HorizonM2a_BlocksMap(u16 destination);
#ifdef HORIZON_M3_HUB
bool8 HorizonM2a_IsOutsideOpening(u16 destination);
#endif
bool8 HorizonM2a_IsLinkReceptionClosed(void);
u16 HorizonM2a_CheckFrontier(void);
u16 HorizonM2a_CheckLinkReception(void);
u16 HorizonM2a_AnnounceCompletion(void);
#endif

#endif
