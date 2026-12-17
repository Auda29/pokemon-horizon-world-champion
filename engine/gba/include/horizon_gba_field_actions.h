#ifndef HORIZON_GBA_FIELD_ACTIONS_H
#define HORIZON_GBA_FIELD_ACTIONS_H

#if defined(HORIZON_GBA_NATIVE) || defined(__GBA__) || defined(__arm__)
#include "global.h"
#else
#include <stdint.h>
typedef uint8_t u8;
typedef uint16_t u16;
typedef uint8_t bool8;
#endif

enum HorizonFieldAction
{
    HORIZON_ACTION_CUT = 0,
    HORIZON_ACTION_FLY,
    HORIZON_ACTION_SURF,
    HORIZON_ACTION_STRENGTH,
    HORIZON_ACTION_FLASH,
    HORIZON_ACTION_ROCK_SMASH,
    HORIZON_ACTION_WATERFALL,
    HORIZON_ACTION_DIVE,
    HORIZON_ACTION_WHIRLPOOL,
    HORIZON_ACTION_ROCK_CLIMB,
    HORIZON_ACTION_DEFOG,
    HORIZON_ACTION_COUNT
};

bool8 HorizonField_CanUseActionInMap(u8 actionId, u8 mapGroup, u8 mapNum);

#ifdef HORIZON_GBA_NATIVE
#include "constants/items.h"

bool8 HorizonField_CanUseActionHere(u8 actionId);
u8 HorizonField_ActionForMove(u8 fieldMove);
void HorizonField_OnItemReceived(enum Item item);
bool8 HorizonField_TryUseTombAction(void);
#ifdef HORIZON_M5_WORLD
extern const u8 HorizonField_ShowBadgeHint[];

bool8 HorizonField_PrepareBadgeHint(u8 actionId);
u16 HorizonField_SpecialPrepareBadgeHint(void);
#endif
#endif

#endif
