#ifndef HORIZON_GBA_SINNOH_STORY_H
#define HORIZON_GBA_SINNOH_STORY_H

#include "horizon_gba_m4.h"

/* Canonical Sinnoh-local receipts. Native flags are never story truth. */
#define SINNOH_LEAGUE_VAR 0x40DC
#define SINNOH_HALL_PENDING 0x8105
#define HORIZON_SINNOH_DEX_RECOVERED 138
#define HORIZON_SINNOH_CYRUS_CELESTIC 145
#define HORIZON_SINNOH_TM_BASE 176
#define HORIZON_SINNOH_GIFT_BASE 184

enum HorizonSinnohGiftResult
{
    HORIZON_SINNOH_GIFT_FULL,
    HORIZON_SINNOH_GIFT_SKILL,
    HORIZON_SINNOH_GIFT_CANDY,
    HORIZON_SINNOH_GIFT_DONE,
    HORIZON_SINNOH_GIFT_LOCKED,
};

#ifdef HORIZON_GBA_NATIVE
u16 HorizonSinnoh_DeliverGift(void);
u16 HorizonSinnoh_HasGift(void);
void HorizonSinnoh_SyncGifts(void);
bool8 HorizonSinnoh_IsGymMap(u16 map);
void HorizonSinnoh_GymEnter(void);
void HorizonSinnoh_GymLoad(void);
u16 HorizonSinnoh_GymReady(void);
u16 HorizonSinnoh_GymReward(void);
u16 HorizonSinnoh_GymSwitch(void);
u16 HorizonSinnoh_ClockWin(void);
u16 HorizonSinnoh_MeetLeader(void);
u16 HorizonSinnoh_BarryReady(void);
void HorizonSinnoh_IceStep(u8 direction);
bool8 HorizonSinnoh_IsDistortionRealm(void);
void HorizonSinnoh_CampaignSync(void);
bool8 HorizonSinnoh_IsCampaignMap(u16 map);
void HorizonSinnoh_ForestStep(void);
void HorizonSinnoh_CampaignEnter(void);
void HorizonSinnoh_CampaignLoad(void);
HorizonGateResult HorizonSinnoh_CampaignGate(u16 current, u16 destination);
bool8 HorizonSinnoh_BlocksCampaignTransition(u16 current, u16 destination);
u16 HorizonSinnoh_StoryReady(void);
u16 HorizonSinnoh_StoryComplete(void);
u16 HorizonSinnoh_DistortionPush(void);
u16 HorizonSinnoh_DistortionReset(void);
u16 HorizonSinnoh_GiratinaReady(void);
void HorizonSinnoh_ResolveGiratina(u8 outcome);
void HorizonSinnoh_GiratinaResult(void);
void HorizonSinnoh_NormalizeGiratina(void);
void HorizonSinnoh_Blackout(void);
u16 HorizonSinnoh_LeagueBegin(void);
u16 HorizonSinnoh_LeagueReady(void);
u16 HorizonSinnoh_LeagueWin(void);
u16 HorizonSinnoh_PrepareHall(void);
u16 HorizonSinnoh_CommitHall(void);
struct WarpEvent;
const struct WarpEvent *HorizonSinnoh_GymWarp(const struct WarpEvent *warp, u8 index);
#endif
#endif
