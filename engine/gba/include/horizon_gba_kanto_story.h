#ifndef HORIZON_GBA_KANTO_STORY_H
#define HORIZON_GBA_KANTO_STORY_H

#include "horizon_gba_m4.h"

#define HORIZON_KANTO_TM_BASE 176
#define HORIZON_KANTO_GIFT_BASE 184
#define HORIZON_KANTO_MENTOR 196
#define HORIZON_KANTO_MOON 197
#define HORIZON_KANTO_HIDEOUT 198
#define HORIZON_KANTO_SILPH 199
#define HORIZON_KANTO_SILPH_FIRST 200
#define HORIZON_KANTO_RADIO_FIRST 201
#define HORIZON_KANTO_THEFT 202
#define HORIZON_KANTO_PART 203
#define HORIZON_KANTO_POWER 204
#define HORIZON_KANTO_EXPANSION 205
#define HORIZON_KANTO_SNORLAX 206
#define HORIZON_KANTO_TRAIN_PASS 207
#define HORIZON_KANTO_SILVER_THEFT 208
#define HORIZON_KANTO_LIFT_KEY 209
#define HORIZON_KANTO_CARD_KEY 210
#define HORIZON_KANTO_POSTER 211
#define HORIZON_KANTO_SURGE_SWITCH 212
#define HORIZON_KANTO_SHORE_MIGRATED 220

enum HorizonKantoClimax
{
    HORIZON_KANTO_CLIMAX_NONE,
    HORIZON_KANTO_CLIMAX_SILPH,
    HORIZON_KANTO_CLIMAX_RADIO,
};

u8 HorizonKanto_CountBadges(void);
bool8 HorizonKanto_CanRideTrain(void);
bool8 HorizonKanto_CanEnterMtSilver(void);
HorizonGateResult HorizonKanto_TransitionGate(u16 from, u16 to);
bool8 HorizonKanto_BlocksTransition(u16 from, u16 to);
enum HorizonKantoClimax HorizonKanto_FirstClimax(void);
void HorizonKanto_RecordRadioClimax(void);
void HorizonKanto_SyncColdContinue(void);

#ifdef HORIZON_M5_WORLD
u16 HorizonKanto_SilverCounterstarter(void);
u16 HorizonKanto_HasBoulderBadge(void);
#endif

#endif
