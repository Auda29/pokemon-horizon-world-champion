#if defined(HORIZON_GBA_NATIVE) && defined(HORIZON_M4_SINNOH_FOUNDATION)
#include "horizon_gba_sinnoh_story.h"
#include "horizon_gba_field_actions.h"
#include "constants/items.h"
#include "constants/flags.h"
#include "horizon_gba_trainer_ids.h"
#include "event_data.h"
#include "item.h"
#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m5.h"
#endif

struct SinnohGift
{
    u16 map;
    u16 item;
    u8 action;
};

/* Badge order, not the native HM numbering (HM05 is Flash in Emerald). */
static const struct SinnohGift sSinnohGifts[] = {
    {0x5143, ITEM_HM_ROCK_SMASH, HORIZON_ACTION_ROCK_SMASH},
    {0x502D, ITEM_HM_CUT, HORIZON_ACTION_CUT},
    {0x513A, ITEM_HORIZON_DEFOG, HORIZON_ACTION_DEFOG},
    {0x506A, ITEM_HM_FLY, HORIZON_ACTION_FLY},
    {0x523F, ITEM_HM_SURF, HORIZON_ACTION_SURF},
    {0x5149, ITEM_HM_STRENGTH, HORIZON_ACTION_STRENGTH},
    {0x5217, ITEM_HORIZON_ROCK_CLIMB, HORIZON_ACTION_ROCK_CLIMB},
    {0x5070, ITEM_HM_WATERFALL, HORIZON_ACTION_WATERFALL},
};

void HorizonSinnoh_SyncGifts(void)
{
    u16 map=((u8)gSaveBlock1Ptr->location.mapGroup<<8)|(u8)gSaveBlock1Ptr->location.mapNum;
    static const u16 introMaps[]={0x5116,0x5052,0x507C,0x5116};
    static const u8 introBits[]={128,129,131,128};
    for(u8 i=0;i<4;i++) if(map==introMaps[i])
    {
        if(HorizonSave_GetFlag(HORIZON_REGION_SINNOH,introBits[i])) FlagSet(0x4E5+i);
        else FlagClear(0x4E5+i);
    }

    static const u16 flags[] = {FLAG_HIDE_HORIZON_SINNOH_GIFT_DEFOG, FLAG_HIDE_HORIZON_SINNOH_GIFT_FLY, FLAG_HIDE_HORIZON_SINNOH_GIFT_ROCKCLIMB};
    static const u8 gifts[] = {2, 3, 6};
    for (u8 i = 0; i < ARRAY_COUNT(flags); i++)
        if (HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_GIFT_BASE + gifts[i]))
            FlagSet(flags[i]);
        else
            FlagClear(flags[i]);
}

u16 HorizonSinnoh_HasGift(void)
{
    return gSpecialVar_0x8004 < ARRAY_COUNT(sSinnohGifts)
        && HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_GIFT_BASE + gSpecialVar_0x8004);
}

u16 HorizonSinnoh_DeliverGift(void)
{
    u16 index = gSpecialVar_0x8004;
    u16 map = (gSaveBlock1Ptr->location.mapGroup << 8) | (u8)gSaveBlock1Ptr->location.mapNum;
    if (index >= ARRAY_COUNT(sSinnohGifts) || map != sSinnohGifts[index].map)
        return HORIZON_SINNOH_GIFT_LOCKED;
    if (HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_GIFT_BASE + index))
        return HORIZON_SINNOH_GIFT_DONE;
    if ((index == 3 && !HorizonSave_GetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_DEX_RECOVERED))
     || (index == 4 && !HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH, TRAINER_HORIZON_SINNOH_CYRUS_CELESTIC))
     || (index == 7 && !HorizonSave_HasBadge(HORIZON_REGION_SINNOH, 7)))
        return HORIZON_SINNOH_GIFT_LOCKED;

    const struct SinnohGift *gift = &sSinnohGifts[index];
    bool8 duplicate = HorizonSave_HasFieldAction(gift->action);
    u16 item = duplicate ? ITEM_RARE_CANDY : gift->item;
    if (!CheckBagHasSpace(item, 1) || !AddBagItem(item, 1))
        return HORIZON_SINNOH_GIFT_FULL;
    // AddBagItem and its acquisition hook are synchronous. Nothing before
    // this point consumes the local giver or advances a story prerequisite.
    HorizonSave_GrantFieldAction(gift->action);
    HorizonSave_SetFlag(HORIZON_REGION_SINNOH, HORIZON_SINNOH_GIFT_BASE + index, TRUE);
    HorizonSinnoh_SyncGifts();
    gSpecialVar_0x8005 = item;
    return duplicate ? HORIZON_SINNOH_GIFT_CANDY : HORIZON_SINNOH_GIFT_SKILL;
}
#endif

#if defined(HORIZON_GBA_NATIVE) && defined(HORIZON_M4_SINNOH_FOUNDATION)
#include "fieldmap.h"
#include "field_camera.h"
#include "field_player_avatar.h"
#include "event_object_movement.h"
#include "overworld.h"
#include "constants/event_objects.h"
#include "constants/event_object_movement.h"
#include "constants/metatile_behaviors.h"
#include "constants/songs.h"
#include "sound.h"

#define SINNOH_PUZZLE_VAR 0x40DB
#define SFLAG(n) HorizonSave_GetFlag(HORIZON_REGION_SINNOH, (n))
#define SET_SFLAG(n,v) HorizonSave_SetFlag(HORIZON_REGION_SINNOH, (n), (v))
struct SinnohGym { u16 map; u8 gym, part; u16 tiles[16]; };
#include "horizon_sinnoh_gym_tiles.h"
enum { G_FLOOR, G_WALL, G_ARM, G_WATER, G_BRIDGE, G_ICE, G_SNOW, G_BALL,
       G_TIRE, G_BAG, G_NODE, G_YELLOW, G_GREEN, G_BLUE, G_LAMP, G_SYMBOL };

static u16 GymMap(void)
{
    return ((u8)gSaveBlock1Ptr->location.mapGroup << 8) | (u8)gSaveBlock1Ptr->location.mapNum;
}
bool8 HorizonSinnoh_IsGymMap(u16 map)
{
    for(u8 i=0;i<ARRAY_COUNT(sSinnohGyms);i++) if(sSinnohGyms[i].map==map) return TRUE;
    return FALSE;
}
static const struct SinnohGym *CurrentGym(void)
{
    u16 map = GymMap();
    for (u8 i = 0; i < ARRAY_COUNT(sSinnohGyms); i++)
        if (sSinnohGyms[i].map == map) return &sSinnohGyms[i];
    return NULL;
}
static u8 ClockStage(void)
{
    u8 stage = 0;
    for (u8 i = 0; i < 3; i++)
        if (HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH, 1967 + i)) stage++;
    return stage;
}
static u8 StateBits(u8 base, u8 count)
{
    u8 value = 0;
    for (u8 i = 0; i < count; i++) if (SFLAG(base+i)) value |= 1 << i;
    return value;
}
static void SetStateBits(u8 base, u8 count, u8 value)
{
    for (u8 i = 0; i < count; i++) SET_SFLAG(base+i, (value >> i) & 1);
}
static void GymCell(const struct SinnohGym *gym, s16 x, s16 y, u8 tile, bool8 solid, u8 elevation)
{
    MapGridSetMetatileEntryAt(x + MAP_OFFSET, y + MAP_OFFSET,
                             gym->tiles[tile] | (solid ? 0x400 : 0) | (elevation << 12));
}
#ifndef HORIZON_M5_WORLD
static void GymRow(const struct SinnohGym *gym, s16 y, u8 tile, bool8 solid)
{
    for (s16 x = 2; x <= 22; x++) GymCell(gym,x,y,tile,solid,3);
}
#endif

/* The word is a scoped cache, never durable puzzle truth. A room load rebuilds
 * it from career receipts. Elevator maps may freely reuse the same word. */
void HorizonSinnoh_GymLoad(void)
{
    const struct SinnohGym *g = CurrentGym();
    if (!g) return;
    // A legacy saved viewport can contain walls at the rebuilt entrance.
    // Puzzle receipts own all mutable geometry here, so rebuild the current
    // base before applying them rather than retaining any old map words.
    const struct MapLayout *layout = gMapHeader.mapLayout;
    for (s16 y = 0; y < layout->height; y++)
        for (s16 x = 0; x < layout->width; x++)
            MapGridSetMetatileEntryAt(x + MAP_OFFSET, y + MAP_OFFSET, layout->map[y * layout->width + x]);
    u16 state = 0;
#ifdef HORIZON_M5_WORLD
    switch (g->gym)
    {
    case 1:
    {
        state = ClockStage();
        // Morti EternaCity_Gym (13x20): floral clock hub at (6,12) and north sanctuary gate at (6,8).
        GymCell(g, 6, 12, G_NODE, TRUE, 3);
        for (u8 d = 0; d < 4; d++)
        {
            s16 x = 6, y = 12;
            if (d == 0) x += 1; else if (d == 1) y += 1; else if (d == 2) x -= 1; else y -= 1;
            GymCell(g, x, y, d == state ? G_ARM : G_FLOOR, FALSE, 3);
        }
        GymCell(g, 6, 8, state == 3 ? G_ARM : G_TIRE, state != 3, 3);
        break;
    }
    case 2:
        state = StateBits(152 + g->part, 1);
        // Morti HearthomeCity_Gym rooms (11x9): lit/dark lamp pool across x=2..8, y=3..6, lamp at (5,5).
        // Warp 1 is the matching door in all three passage rooms.
        if (state && g->part < 3)
        {
            const struct WarpEvent *door = &gMapHeader.events->warps[1];
            MapGridSetMetatileEntryAt(door->x + MAP_OFFSET, door->y + MAP_OFFSET, 0x322A);
        }
        for (s16 y = 3; y <= 6; y++)
            for (s16 x = 2; x <= 8; x++)
                GymCell(g, x, y, state ? G_FLOOR : G_WALL, FALSE, 3);
        GymCell(g, 5, 5, G_LAMP, TRUE, 3);
        break;
    case 3:
        state = StateBits(170, 4);
        // Morti VeilstoneCity_Gym (18x28): two punching-bag rails at x=8 and x=11, y=10..16 -> tire at y=8.
        for (u8 i = 0; i < 2; i++)
        {
            s16 x = i ? 11 : 8;
            bool8 cleared = StateBits(170 + 2 * i, 2) == 3;
            GymCell(g, x, 8, cleared ? G_FLOOR : G_TIRE, !cleared, 3);
            for (s16 rail = 10; rail <= 16; rail++) GymCell(g, x, rail, G_ARM, FALSE, 3);
            u8 id;
            u8 position = StateBits(170 + 2 * i, 2);
            s16 y = 16 - 2 * position;
            if (!TryGetObjectEventIdByLocalIdAndMap(i + 1, (u8)gSaveBlock1Ptr->location.mapNum,
                                                    (u8)gSaveBlock1Ptr->location.mapGroup, &id))
                MoveObjectEventToMapCoords(&gObjectEvents[id], x + MAP_OFFSET, y + MAP_OFFSET);
            for (u8 j = 0; j < OBJECT_EVENT_TEMPLATES_COUNT; j++)
                if (gSaveBlock1Ptr->objectEventTemplates[j].localId == i + 1)
                    gSaveBlock1Ptr->objectEventTemplates[j].y = y;
        }
        break;
    case 4:
    {
        state = StateBits(168, 2);
        if (state > 2) state = 0;
        // Morti PastoriaCity_Gym (17x20): flood/drain terraces x=1..15, y=8..14, dry walkway y=15.
        s16 shore = state == 0 ? 12 : state == 1 ? 10 : 8;
        for (s16 y = 8; y <= 14; y++)
            for (s16 x = 1; x <= 15; x++)
                GymCell(g, x, y, y < shore ? G_FLOOR : G_WATER, y >= shore, y < shore ? 3 : 1);
        for (s16 y = shore; y <= 14; y++)
        {
            s16 x = state == 0 ? 3 : state == 1 ? 8 : 13;
            GymCell(g, x, y, (y == shore || y == 14) ? G_NODE : G_BRIDGE, FALSE, 3);
        }
        for (s16 x = 1; x <= 15; x++) GymCell(g, x, 15, G_FLOOR, FALSE, 3);
        GymCell(g, 3, 16, G_YELLOW, TRUE, 3);
        GymCell(g, 9, 11, G_GREEN, TRUE, 3);
        GymCell(g, 14, 9, G_BLUE, TRUE, 3);
        GymCell(g, 8, 11, G_NODE, FALSE, 3);
        GymCell(g, 13, 9, G_NODE, FALSE, 3);
        break;
    }
    case 5: break;
    case 6:
        state = StateBits(160, 2);
        // Morti SnowpointCity_Gym_1F (17x26): two MB_ICE lanes at x=6 and x=10, y=9..19 -> snowballs at y=8.
        for (u8 i = 0; i < 2; i++)
        {
            s16 x = i ? 10 : 6;
            GymCell(g, x, 8, SFLAG(160 + i) ? G_SNOW : G_BALL, !SFLAG(160 + i), 3);
            for (s16 y = 9; y <= 19; y++) GymCell(g, x, y, G_ICE, FALSE, 3);
        }
        break;
    case 7:
    {
        state = StateBits(162 + 2 * g->part, 2);
        // Morti SunyshoreCity_Gym (10x21 x 3 rooms): electric moat x=1..8, y=8..14, gear hub (4,11).
        for (s16 y = 8; y <= 14; y++)
            for (s16 x = 1; x <= 8; x++)
                GymCell(g, x, y, G_WATER, TRUE, 1);
        for (s16 y = 10; y <= 12; y++)
            for (s16 x = 3; x <= 5; x++)
                GymCell(g, x, y, G_TIRE, FALSE, 3);
        for (s16 y = 13; y <= 15; y++) GymCell(g, 5, y, G_BRIDGE, FALSE, 15);
        s16 exit = g->part == 0 ? 4 : g->part == 1 ? 7 : 1;
        if (g->part)
            for (s16 y = 8; y <= 10; y++) GymCell(g, exit, y, G_ARM, FALSE, 15);
        for (u8 radius = 2; radius <= 3; radius++)
        {
            s16 x = 4, y = 11;
            if (state == 0) y += radius; else if (state == 1) y -= radius;
            else if (state == 2) x += radius; else x -= radius;
            GymCell(g, x, y, state >= 2 ? G_BRIDGE : G_ARM, FALSE, 15);
        }
        for (s16 x = 1; x <= 8; x++) GymCell(g, x, 7, G_WALL, TRUE, 3);
        GymCell(g, exit, 7, state == g->part + 1 ? G_BRIDGE : G_TIRE, state != g->part + 1, 15);
        break;
    }
    }
#else
    switch (g->gym)
    {
    case 1:
    {
        state = ClockStage();
        for (s16 y = 9; y <= 17; y++)
            for (s16 x = 8; x <= 16; x++)
                GymCell(g,x,y,G_WATER,TRUE,3);
        for (s16 y = 12; y <= 14; y++)
            for (s16 x = 11; x <= 13; x++) GymCell(g,x,y,G_NODE,FALSE,3);
        // A narrow service walkway returns to the entrance independently of
        // the clock hand, so every orientation remains escapable.
        for (s16 y = 15; y <= 17; y++) GymCell(g,11,y,G_BRIDGE,FALSE,3);
        for (u8 d = 0; d < 4; d++)
            for (u8 r = 2; r <= 4; r++)
            {
                s16 x=12, y=13;
                if (d==0) x+=r; else if (d==1) y+=r; else if (d==2) x-=r; else y-=r;
                bool8 open=d==state;
                GymCell(g,x,y,open?G_ARM:r==4?G_TIRE:G_WATER,!open,3);
            }
        GymCell(g,12,8,state==3?G_ARM:G_TIRE,state!=3,3);
        break;
    }
    case 2:
        state = StateBits(152 + g->part,1);
        // The visible lamp pool uses ordinary lit floor with a dark rim.
        for (s16 y=11;y<=19;y++) for(s16 x=8;x<=16;x++)
            GymCell(g,x,y,state ? G_FLOOR : G_WALL,FALSE,3);
        GymCell(g,12,15,G_LAMP,TRUE,3);
        break;
    case 3:
        state = StateBits(170,4);
        for (u8 i=0;i<2;i++)
        {
            s16 x=i?16:8;
            bool8 cleared=StateBits(170+2*i,2)==3;
            GymCell(g,x,8,cleared?G_FLOOR:G_TIRE,!cleared,3);
            for(s16 rail=10;rail<=16;rail++) GymCell(g,x,rail,G_ARM,FALSE,3);
            // Objects carry the collision footprint; restore their templates
            // as well, so cold Continue and respawn agree with the metatiles.
            u8 id;
            u8 position=StateBits(170+2*i,2);
            s16 y=16-2*position;
            if (!TryGetObjectEventIdByLocalIdAndMap(i+1, (u8)gSaveBlock1Ptr->location.mapNum,
                                                  (u8)gSaveBlock1Ptr->location.mapGroup,&id))
                MoveObjectEventToMapCoords(&gObjectEvents[id],x+MAP_OFFSET,y+MAP_OFFSET);
            for(u8 j=0;j<OBJECT_EVENT_TEMPLATES_COUNT;j++)
                if(gSaveBlock1Ptr->objectEventTemplates[j].localId==i+1)
                    gSaveBlock1Ptr->objectEventTemplates[j].y=y;
        }
        break;
    case 4:
        state = StateBits(168,2);
        if(state>2) state=0;
        // A dry south walkway receives every returning raft. Each state has a different
        // stair/raft crossing; no cell ever requires the Surf field action.
        s16 shore=state==0?12:state==1?10:8;
        // Low/mid/high really drain or flood the northern terraces. Rebuild
        // the exposed shore before placing the selected stairs and raft.
        for(s16 y=8;y<=16;y++) for(s16 x=2;x<=22;x++)
            GymCell(g,x,y,y<shore?G_FLOOR:G_WATER,y>=shore,y<shore?3:1);
        for(s16 y=shore;y<=16;y++)
        {
            s16 x=state==0?5:state==1?12:19;
            GymCell(g,x,y,(y==shore||y==16)?G_NODE:G_BRIDGE,FALSE,3);
        }
        for(s16 x=2;x<=22;x++) GymCell(g,x,17,G_FLOOR,FALSE,3);
        // Controls stay above water; their marked approaches coincide with
        // the next raft, so changing level never strands the operator.
        GymCell(g,5,19,G_YELLOW,TRUE,3);
        GymCell(g,13,11,G_GREEN,TRUE,3);
        GymCell(g,20,9,G_BLUE,TRUE,3);
        GymCell(g,12,11,G_NODE,FALSE,3);
        GymCell(g,19,9,G_NODE,FALSE,3);
        break;
    case 5: break;
    case 6:
        state = StateBits(160,2);
        for(u8 i=0;i<2;i++)
        {
            s16 x=i?16:8;
            GymCell(g,x,8,SFLAG(160+i)?G_SNOW:G_BALL,!SFLAG(160+i),3);
            for(s16 y=9;y<=19;y++) GymCell(g,x,y,G_ICE,FALSE,3);
        }
        break;
    case 7:
    {
        state=StateBits(162+2*g->part,2);
        // Rotate a real arm south/north/east/west around the gear hub. Each
        // room's fixed north landing meets a different target orientation.
        for(s16 y=8;y<=14;y++) for(s16 x=2;x<=22;x++)
            GymCell(g,x,y,G_WATER,TRUE,1);
        for(s16 y=10;y<=12;y++) for(s16 x=11;x<=13;x++)
            GymCell(g,x,y,G_TIRE,FALSE,3);
        // Independent return support keeps every rotation escapable on foot.
        for(s16 y=13;y<=15;y++) GymCell(g,13,y,G_BRIDGE,FALSE,15);
        s16 exit=g->part==0?12:g->part==1?16:8;
        if(g->part)
            for(s16 y=8;y<=10;y++) GymCell(g,exit,y,G_ARM,FALSE,15);
        for(u8 radius=2;radius<=4;radius++)
        {
            s16 x=12,y=11;
            if(state==0)y+=radius;else if(state==1)y-=radius;
            else if(state==2)x+=radius;else x-=radius;
            GymCell(g,x,y,state>=2?G_BRIDGE:G_ARM,FALSE,15);
        }
        GymRow(g,7,G_WALL,TRUE);
        GymCell(g,exit,7,state==g->part+1?G_BRIDGE:G_TIRE,state!=g->part+1,15);
        break;
    }
    }
#endif
    for(u8 i=0;i<11;i++)
    {
        bool8 value= i<3 ? HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,1967+i)
            : i<7 ? SFLAG(152+i-3) : i<9 ? StateBits(170+2*(i-7),2)==3 : SFLAG(160+i-9);
        if(value) FlagSet(0x4E5+i); else FlagClear(0x4E5+i);
    }
    VarSet(SINNOH_PUZZLE_VAR,0x8000 | (g->gym<<8) | (g->part<<4) | state);
}

void HorizonSinnoh_GymEnter(void)
{
    const struct SinnohGym *g=CurrentGym();
    if (!g) return;
    if(g->gym==3) SetStateBits(170,4,0);
    if(g->gym==6) { SetStateBits(160,2,0); HorizonSinnoh_IceStep(0); }
    // Native mirrors 4E5..4EF are derived caches, never regional receipts.
    for(u16 f=0x4E5;f<=0x4EF;f++) FlagClear(f);
    // MapGrid still belongs to the previous room during ON_TRANSITION.
}

u16 HorizonSinnoh_MeetLeader(void)
{
    u16 flag=gSpecialVar_0x8004, map=GymMap();
    if ((flag==128 && map==0x5116) || (flag==129 && map==0x5052)
     || (flag==130 && map==0x5070)
     || (flag==131 && map==0x507C && SFLAG(130)))
    {
        SET_SFLAG(flag,TRUE);
        if(flag==128)
        {
            for(u8 i=0;i<OBJECT_EVENT_TEMPLATES_COUNT;i++)
                if(gSaveBlock1Ptr->objectEventTemplates[i].flagId==0x4E8)
                    RemoveObjectEventByLocalIdAndMap(gSaveBlock1Ptr->objectEventTemplates[i].localId,
                        (u8)gSaveBlock1Ptr->location.mapNum,(u8)gSaveBlock1Ptr->location.mapGroup);
            PlaySE(SE_M_ROCK_THROW);
        }
        return TRUE;
    }
    return FALSE;
}

u16 HorizonSinnoh_GymReady(void)
{
    const struct SinnohGym *g=CurrentGym();
    u16 badge=gSpecialVar_0x8004;
    if(!g || badge!=g->gym || badge>=8) return FALSE;
    u8 previous=(1<<badge)-1;
    if((HorizonSave_GetBadges(HORIZON_REGION_SINNOH)&previous)!=previous) return FALSE;
    if(HorizonSave_HasBadge(HORIZON_REGION_SINNOH,badge)) return TRUE;
    switch(badge)
    {
    case 0: return SFLAG(128);
    case 1: return ClockStage()==3;
    case 2: return SFLAG(129) && StateBits(152,3)==7;
    case 3: return StateBits(170,4)==15;
    case 4: return StateBits(168,2)==2;
    case 6: return StateBits(160,2)==3;
    case 7: return SFLAG(130) && SFLAG(131)
                   && StateBits(162,2)==1 && StateBits(164,2)==2 && StateBits(166,2)==3;
    default: return TRUE;
    }
}

static const u16 sSinnohGymTMs[]={ITEM_TM_STEALTH_ROCK, ITEM_TM_GRASS_KNOT, ITEM_TM_SHADOW_CLAW,
        ITEM_TM_DRAIN_PUNCH, ITEM_TM_BRINE, ITEM_TM_FLASH_CANNON, ITEM_TM_AVALANCHE, ITEM_TM_CHARGE_BEAM};

u16 HorizonSinnoh_GymReward(void)
{
    u16 badge=gSpecialVar_0x8004;
    const struct SinnohGym *g=CurrentGym();
    if(badge>=8 || !g || g->gym!=badge
     || !HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,1904+badge)) return 4;
    u8 previous=(1<<badge)-1;
    if((HorizonSave_GetBadges(HORIZON_REGION_SINNOH)&previous)!=previous) return 4;
    HorizonSave_GrantBadge(HORIZON_REGION_SINNOH,badge);
    if(SFLAG(HORIZON_SINNOH_TM_BASE+badge)) return 3;
    if(!CheckBagHasSpace(sSinnohGymTMs[badge],1) || !AddBagItem(sSinnohGymTMs[badge],1)) return 0;
    SET_SFLAG(HORIZON_SINNOH_TM_BASE+badge,TRUE);
    return 1;
}

u16 HorizonSinnoh_BarryReady(void)
{
    static const u16 maps[]={0x516E,0x503F,0x5054,0x5013,0x5108};
    static const u8 masks[]={0,7,15,31,255};
    u16 i=gSpecialVar_0x8004;
    return i<5 && GymMap()==maps[i]
        && (HorizonSave_GetBadges(HORIZON_REGION_SINNOH)&masks[i])==masks[i];
}

u16 HorizonSinnoh_ClockWin(void)
{
    const struct SinnohGym *g=CurrentGym();
    if(!g || g->gym!=1) return FALSE;
    HorizonSinnoh_GymLoad();
    return TRUE;
}

u16 HorizonSinnoh_GymSwitch(void)
{
    const struct SinnohGym *g=CurrentGym();
    u16 op=gSpecialVar_0x8004;
    if(!g) return FALSE;
    s16 x,y; PlayerGetDestCoords(&x,&y); x-=MAP_OFFSET; y-=MAP_OFFSET;
    u8 direction=GetPlayerFacingDirection();
#ifdef HORIZON_M5_WORLD
    if (g->gym == 2 && op == 40 + g->part && x >= 2 && x <= 8 && y >= 2 && y <= 6)
        SET_SFLAG(152 + g->part, TRUE);
    else if (g->gym == 3 && (op == 30 || op == 31))
    {
        u8 i = op - 30;
        u8 position = StateBits(170 + 2 * i, 2);
        s16 bagY = 16 - 2 * position;
        if (position == 3 || x != (i ? 11 : 8) || y != bagY + 1 || direction != DIR_NORTH) return FALSE;
        for (s16 stop = bagY - 2; stop < bagY; stop++)
        {
            if (MapGridGetCollisionAt(x + MAP_OFFSET, stop + MAP_OFFSET)) return FALSE;
            u8 id = GetObjectEventIdByPosition(x + MAP_OFFSET, stop + MAP_OFFSET, 3);
            if (id != OBJECT_EVENTS_COUNT) return FALSE;
        }
        SetStateBits(170 + 2 * i, 2, position + 1);
        PlaySE(SE_M_ROCK_THROW);
    }
    else if (g->gym == 4 && op >= 50 && op <= 52)
    {
        bool8 approach = (op == 50 && x == 3 && y == 17 && direction == DIR_NORTH)
            || (op == 51 && x == 8 && y == 11 && direction == DIR_EAST)
            || (op == 52 && x == 13 && y == 9 && direction == DIR_EAST);
        if (!approach || (op == 52 && StateBits(168, 2) != 1)) return FALSE;
        SetStateBits(168, 2, op - 50);
    }
    else if (g->gym == 7 && op == 70 + g->part && y >= 16)
        SetStateBits(162 + 2 * g->part, 2, (StateBits(162 + 2 * g->part, 2) + 1) & 3);
    else return FALSE;
#else
    if(g->gym==2 && op==40+g->part && x>=8 && x<=16 && y>=11 && y<=19)
        SET_SFLAG(152+g->part,TRUE);
    else if(g->gym==3 && (op==30 || op==31))
    {
        u8 i=op-30;
        // Only a northward push from the south approach can move the bag.
        // Rail stops and the destination footprint are checked before moving.
        u8 position=StateBits(170+2*i,2);
        s16 bagY=16-2*position;
        if(position==3 || x!=(i?16:8) || y!=bagY+1 || direction!=DIR_NORTH) return FALSE;
        for(s16 stop=bagY-2;stop<bagY;stop++)
        {
            if(MapGridGetCollisionAt(x+MAP_OFFSET,stop+MAP_OFFSET)) return FALSE;
            u8 id=GetObjectEventIdByPosition(x+MAP_OFFSET,stop+MAP_OFFSET,3);
            if(id!=OBJECT_EVENTS_COUNT) return FALSE;
        }
        // The last rail stop leaves a two-tile swing into the tire bank.
        SetStateBits(170+2*i,2,position+1);
        PlaySE(SE_M_ROCK_THROW);
    }
    else if(g->gym==4 && op>=50 && op<=52)
    {
        bool8 approach=(op==50 && x==5 && y==20 && direction==DIR_NORTH)
            || (op==51 && x==12 && y==11 && direction==DIR_EAST)
            || (op==52 && x==19 && y==9 && direction==DIR_EAST);
        if(!approach || (op==52 && StateBits(168,2)!=1)) return FALSE;
        SetStateBits(168,2,op-50);
    }
    else if(g->gym==7 && op==70+g->part && y>=16)
        SetStateBits(162+2*g->part,2,(StateBits(162+2*g->part,2)+1)&3);
    else return FALSE;
#endif
    HorizonSinnoh_GymLoad();
    return TRUE;
}

/* Called at each native forced movement collision probe, including the final
 * blocked probe. Standing/manual movement never calls this function. */
void HorizonSinnoh_IceStep(u8 direction)
{
    static s16 lastX,lastY;
    static u8 momentum;
    const struct SinnohGym *g=CurrentGym();
    s16 x,y; PlayerGetDestCoords(&x,&y);
    if(!g || g->gym!=6 || direction!=DIR_NORTH
     || MapGridGetMetatileBehaviorAt(x,y)!=MB_ICE)
    { momentum=0;lastX=lastY=-1;return; }
    if(x!=lastX || y!=lastY)
    {
        momentum=(lastX==x && lastY==y+1)?momentum+1:1;
        lastX=x;lastY=y;
    }
    if(momentum<3 || y!=9+MAP_OFFSET) return;
#ifdef HORIZON_M5_WORLD
    for(u8 i=0;i<2;i++) if(x==(i?10:6)+MAP_OFFSET && !SFLAG(160+i))
#else
    for(u8 i=0;i<2;i++) if(x==(i?16:8)+MAP_OFFSET && !SFLAG(160+i))
#endif
    {
        SET_SFLAG(160+i,TRUE);
        GymCell(g,x-MAP_OFFSET,8,G_SNOW,FALSE,3);
        DrawWholeMapView();
        PlaySE(SE_M_ROCK_THROW);
    }
}

const struct WarpEvent *HorizonSinnoh_GymWarp(const struct WarpEvent *warp, u8 index)
{
    static struct WarpEvent safe;
    const struct SinnohGym *g=CurrentGym();
    if(!g || g->gym!=2) return warp;
    // Only the symbol-matching door goes forward, and only after lighting the
    // local lamp. Every wrong choice returns to the previous safe landing.
    if(index==1 && g->part<3 && SFLAG(152+g->part)) return warp;
    if((g->part==0 && index==3) || (g->part>0 && index==0)) return warp;
    safe=*warp;
    safe.mapGroup=0x50;
    safe.mapNum=0x41+(g->part?g->part-1:0);
    safe.warpId=g->part>1?0:3;
    return &safe;
}
#endif

#if defined(HORIZON_GBA_NATIVE) && defined(HORIZON_M4_SINNOH_FOUNDATION)
#include "battle.h"
#include "battle_setup.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "constants/battle.h"
#include "constants/species.h"
#include "constants/heal_locations.h"
#include "hall_of_fame.h"
#ifdef HORIZON_M5_WORLD
#include "constants/game_stat.h"
#endif
#include "credits.h"
#include "load_save.h"
#include "main.h"
#include "script.h"
#include "script_pokemon_util.h"

#define SINNOH_LEAGUE_VAR 0x40DC
#define SINNOH_RUN 0x100
#define SINNOH_HALL_PENDING 0x8105
struct SinnohStoryEvent { u16 map; u8 receipt, prerequisite, badge; u16 mirror, opponentA, opponentB; };
#include "horizon_sinnoh_campaign_events.h"
struct SinnohDistortion { u16 map; u16 tiles[6]; };
#include "horizon_sinnoh_distortion_tiles.h"

static bool8 StoryMapMatches(const struct SinnohStoryEvent *e)
{
    return GymMap()==e->map || (e->receipt==149 && GymMap()==0x515F);
}
static const struct SinnohStoryEvent *StoryEvent(u16 receipt)
{
    for(u8 i=0;i<ARRAY_COUNT(sSinnohStoryEvents);i++)
        if(sSinnohStoryEvents[i].receipt==receipt && StoryMapMatches(&sSinnohStoryEvents[i])) return &sSinnohStoryEvents[i];
    return NULL;
}

bool8 HorizonSinnoh_IsDistortionRealm(void)
{
    return gSaveBlock1Ptr!=NULL && GymMap()>=0x524D && GymMap()<=0x5255;
}
bool8 HorizonSinnoh_IsCampaignMap(u16 map)
{
    if(map>=0x524D && map<=0x5255) return TRUE;
    if(map>=0x5108 && map<=0x5114) return TRUE;
    if(map==0x515F) return TRUE;
    for(u8 i=0;i<ARRAY_COUNT(sSinnohStoryEvents);i++) if(sSinnohStoryEvents[i].map==map) return TRUE;
    return FALSE;
}
u16 HorizonSinnoh_StoryReady(void)
{
    const struct SinnohStoryEvent *e=StoryEvent(gSpecialVar_0x8004);
    if(!e) return 0;
    if(SFLAG(e->receipt)) return 2;
    if(e->prerequisite!=255 && !SFLAG(e->prerequisite)) return 0;
    if(e->badge!=255 && !HorizonSave_HasBadge(HORIZON_REGION_SINNOH,e->badge)) return 0;
    if(e->receipt==150 && !HorizonField_CanUseActionHere(HORIZON_ACTION_ROCK_CLIMB)) return 0;
    if(e->receipt==195 && !(SFLAG(192)&&SFLAG(193)&&SFLAG(194))) return 0;
    return 1;
}

u16 HorizonSinnoh_StoryComplete(void)
{
#ifdef HORIZON_M5_WORLD
    gSpecialVar_0x8005 = ITEM_NONE;
#endif
    const struct SinnohStoryEvent *e=StoryEvent(gSpecialVar_0x8004);
    if(!e || !HorizonSinnoh_StoryReady()) return 0;
    if(SFLAG(e->receipt)) return 2;
    if(e->opponentB && gBattleOutcome==B_OUTCOME_WON
     && TRAINER_BATTLE_PARAM.opponentA==e->opponentA && TRAINER_BATTLE_PARAM.opponentB==e->opponentB)
    {
        HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,e->opponentA,TRUE);
        HorizonM4_SetOpponentDefeated(HORIZON_REGION_SINNOH,e->opponentB,TRUE);
    }
    if(e->opponentA && !HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,e->opponentA)) return 0;
    if(e->opponentB && !HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,e->opponentB)) return 0;
    static const struct {u8 receipt;u16 item;} keys[]={
        {134,ITEM_HORIZON_SINNOH_WORKS_KEY},{141,ITEM_HORIZON_SINNOH_SECRET_POTION},
        {143,ITEM_HORIZON_SINNOH_OLD_CHARM},{151,ITEM_HORIZON_SINNOH_STORAGE_KEY},{156,ITEM_HORIZON_SINNOH_GALACTIC_KEY}};
    for(u8 i=0;i<ARRAY_COUNT(keys);i++) if(e->receipt==keys[i].receipt)
    {
        if(!CheckBagHasSpace(keys[i].item,1) || !AddBagItem(keys[i].item,1)) return 3;
#ifdef HORIZON_M5_WORLD
        gSpecialVar_0x8005 = keys[i].item;
#endif
    }
    if(e->receipt==142) RemoveBagItem(ITEM_HORIZON_SINNOH_SECRET_POTION,1);
    if(e->receipt==146) RemoveBagItem(ITEM_HORIZON_SINNOH_OLD_CHARM,1);
#ifdef HORIZON_M5_WORLD
    if (e->receipt == 137 && !HorizonM5_BikeOwnership())
    {
        if (!HorizonM5_ExchangeBike())
            return 3;
        gSpecialVar_0x8005 = ITEM_MACH_BIKE;
    }
#else
    if(e->receipt==137 && !CheckBagHasItem(ITEM_MACH_BIKE,1))
        if(!CheckBagHasSpace(ITEM_MACH_BIKE,1) || !AddBagItem(ITEM_MACH_BIKE,1)) return 3;
#endif
#ifdef HORIZON_M5_WORLD
    // The battle return can restore the occupation theme before the
    // winning script commits its story flag. Refresh only that field cue.
    u16 before = GetCurrLocationDefaultMusic();
#endif
    SET_SFLAG(e->receipt,TRUE);
    HorizonSinnoh_CampaignSync();
#ifdef HORIZON_M5_WORLD
    if (GetCurrentMapMusic() == before && before != GetCurrLocationDefaultMusic())
        Overworld_PlaySpecialMapMusic();
#endif
    return 1;
}

/* State alternates are derived on every arrival and Continue. The original
 * 217..220 portal selectors predate this slice; no new high flags are claimed. */
void HorizonSinnoh_CampaignSync(void)
{
#ifdef HORIZON_M5_WORLD
    HorizonM5_RetireKeys();
#endif
    for(u8 i=0;i<ARRAY_COUNT(sSinnohStoryEvents);i++)
        if(StoryMapMatches(&sSinnohStoryEvents[i]))
        {
            if(SFLAG(sSinnohStoryEvents[i].receipt==136?204:sSinnohStoryEvents[i].receipt)) FlagSet(sSinnohStoryEvents[i].mirror);
            else FlagClear(sSinnohStoryEvents[i].mirror);
        }
    bool8 crisis=SFLAG(147)&&!SFLAG(159);
    SET_SFLAG(HORIZON_SINNOH_VERITY_CRISIS,crisis);
    SET_SFLAG(HORIZON_SINNOH_VALOR_CRISIS,crisis);
    SET_SFLAG(HORIZON_SINNOH_ACUITY_CRISIS,crisis);
    SET_SFLAG(HORIZON_SINNOH_DISTORTED_SUMMIT,SFLAG(175));
    if(GymMap()>=0x524D && GymMap()<=0x5255)
    {
        for(u8 i=0;i<3;i++)
            if(SFLAG(192+i)) FlagSet(0x4E5+i); else FlagClear(0x4E5+i);
#ifdef HORIZON_M5_WORLD
        // Story resolution opens Sendoff Spring. Only capture retires Giratina.
        if(SFLAG(196)) FlagSet(0x4E8); else FlagClear(0x4E8);
#else
        if(SFLAG(197)) FlagSet(0x4E8); else FlagClear(0x4E8);
#endif
    }
    else HorizonSinnoh_NormalizeGiratina();
}

HorizonGateResult HorizonSinnoh_CampaignGate(u16 current, u16 destination)
{
    if (!HorizonM4_IsSinnohMap(destination))
        return FALSE;
    if (destination >= 0x5109 && destination <= 0x5112)
    {
        u8 stage = (destination - 0x5109) / 2;
        if (HorizonSave_GetBadges(HORIZON_REGION_SINNOH) != 0xFF)
            HORIZON_GATE(TRUE, HorizonSinnoh_GateRefusal);
        HORIZON_GATE(VarGet(SINNOH_LEAGUE_VAR) != (SINNOH_RUN | stage), HorizonSinnoh_GateLeagueRun);
    }
    if (destination == 0x5113 || destination == 0x5114)
        HORIZON_GATE(VarGet(SINNOH_LEAGUE_VAR) != SINNOH_HALL_PENDING, HorizonSinnoh_GateHall);
    if (destination >= 0x524D && destination <= 0x5255)
    {
        if (!SFLAG(175))
            HORIZON_GATE(TRUE, HorizonSinnoh_GateSummit);
        if (destination == 0x5255)
        {
            if (!(SFLAG(192) && SFLAG(193) && SFLAG(194)))
                HORIZON_GATE(TRUE, HorizonSinnoh_GateBoulders);
            if (!SFLAG(195))
                HORIZON_GATE(TRUE, HorizonSinnoh_GateCyrus);
            HORIZON_GATE(!SFLAG(200), HorizonSinnoh_GateCynthia);
        }
    }
    if (current == 0x5255 && destination == 0x5145)
        HORIZON_GATE(!SFLAG(197), HorizonSinnoh_GateGiratina);
    if (destination == 0x516C)
        HORIZON_GATE(!SFLAG(198), HorizonSinnoh_GateSpring);
    if (destination == 0x521F || destination == 0x5222 || destination == 0x5070)
        HORIZON_GATE(!SFLAG(199), HorizonSinnoh_GateRowan);
    if (current == 0x5000 && destination == 0x516F)
        HORIZON_GATE(!SFLAG(132), HorizonSinnoh_GateJubilife);
#ifdef HORIZON_M5_WORLD
    if ((current == MAP_SINNOH_ROUTE_218_GATE_TO_JUBILIFE_CITY || current == MAP_SINNOH_JUBILIFE_CITY)
        && destination == MAP_SINNOH_ROUTE_218)
        HORIZON_GATE(!HorizonField_CanUseActionInMap(HORIZON_ACTION_SURF, MAP_GROUP(current), MAP_NUM(current)),
                     HorizonSinnoh_GateSurf);
    if (current == MAP_SINNOH_MT_CORONET_1F_NORTH_ROOM_1)
    {
        if (destination == MAP_SINNOH_ROUTE_211_EAST)
            HORIZON_GATE(!SFLAG(143), HorizonSinnoh_GateCharm);
        if (destination == MAP_SINNOH_MT_CORONET_B1F)
            HORIZON_GATE(!HorizonField_CanUseActionInMap(HORIZON_ACTION_STRENGTH, MAP_GROUP(current), MAP_NUM(current)),
                         HorizonSinnoh_GateStrength);
        if (destination == MAP_SINNOH_MT_CORONET_1F_TUNNEL_ROOM)
            HORIZON_GATE(!SFLAG(159), HorizonSinnoh_GateTrio);
    }
    // The four entrance warps target Room1 (0x540A). Pillar1 is 0x5407.
    if ((current == MAP_SINNOH_VICTORY_ROAD_1F && destination == MAP_SINNOH_ROUTE224)
        || (current == MAP_SINNOH_TURNBACK_CAVE_ENTRANCE
            && (destination == MAP_SINNOH_TURNBACK_CAVE_ROOM1 || destination == MAP_SINNOH_TURNBACK_CAVE_PILLAR1)))
        HORIZON_GATE(!SFLAG(203), HorizonSinnoh_GateChampion);
    if ((current == MAP_SINNOH_ETERNA_FOREST || current == MAP_SINNOH_ETERNA_FOREST_OUTSIDE)
        && destination == MAP_SINNOH_ROUTE_205_NORTH)
#else
    if (current == 0x511A && destination == 0x5173)
#endif
        HORIZON_GATE(!SFLAG(136), HorizonSinnoh_GateCheryl);
    // Keep Floaroma's approach to the rescue open.
    if (current == 0x5171 && (destination == 0x511A || destination == 0x5119))
        HORIZON_GATE(!SFLAG(135), HorizonSinnoh_GateMars);
    if (destination == 0x5201)
        HORIZON_GATE(!SFLAG(143), HorizonSinnoh_GateCharm);
#ifndef HORIZON_M5_WORLD
    // M5 checks the road-facing warp inside each gatehouse instead.
    if (destination == 0x503A || destination == 0x5175)
        HORIZON_GATE(!SFLAG(137), HorizonSinnoh_GateBike);
#endif
    if (destination == 0x5118)
        HORIZON_GATE(!SFLAG(134), HorizonSinnoh_GateWorks);
    if (destination >= 0x5033 && destination <= 0x5036)
        HORIZON_GATE(!SFLAG(136), HorizonSinnoh_GateCheryl);
    if (destination == 0x515D || destination == 0x515E)
        HORIZON_GATE(!SFLAG(151), HorizonSinnoh_GateDepot);
    if (destination == 0x515A || destination == 0x515B || destination == 0x515C
        || destination == 0x524C || destination == 0x5246)
        HORIZON_GATE(!SFLAG(156), HorizonSinnoh_GateGalactic);
    if (destination == 0x5244)
        HORIZON_GATE(!SFLAG(157), HorizonSinnoh_GateControl);
    if ((destination == 0x512A || destination == 0x512B) && !SFLAG(159))
        HORIZON_GATE(TRUE, HorizonSinnoh_GateTrio);
    if (destination == 0x512B)
        HORIZON_GATE(!SFLAG(175), HorizonSinnoh_GateSummit);
    return FALSE;
}

bool8 HorizonSinnoh_BlocksCampaignTransition(u16 current, u16 destination)
{
    return HorizonSinnoh_CampaignGate(current, destination) != 0;
}

static const struct SinnohDistortion *DistortionRoom(void)
{
    u16 map=GymMap();
    for(u8 i=0;i<ARRAY_COUNT(sSinnohDistortion);i++) if(sSinnohDistortion[i].map==map) return &sSinnohDistortion[i];
    return NULL;
}
static void DistortionCell(const struct SinnohDistortion *r,s16 x,s16 y,u8 tile)
{
    MapGridSetMetatileEntryAt(x+MAP_OFFSET,y+MAP_OFFSET,r->tiles[tile]|0x3000);
}
static const u8 sBoulderStartX[]={8,12,16};
static const u8 sBoulderPitX[]={6,12,18};
static u16 BoulderWord(u8 i,s16 x,s16 y) { return 0x8000|(i<<10)|(x<<5)|y; }
static void BoulderCoords(u8 i,s16 *x,s16 *y)
{
    u16 word=VarGet(SINNOH_PUZZLE_VAR);
    if((word&0xFC00)!=(0x8000|(i<<10))) { *x=sBoulderStartX[i];*y=14; }
    else { *x=(word>>5)&31;*y=word&31; }
}
void HorizonSinnoh_CampaignEnter(void)
{
    u16 map=GymMap();
    if(map==0x5173 && SFLAG(136) && !SFLAG(204))
    { SET_SFLAG(204,TRUE);HealPlayerParty(); }
    if(map==0x5108 && SFLAG(203) && VarGet(SINNOH_LEAGUE_VAR)==SINNOH_HALL_PENDING) VarSet(SINNOH_LEAGUE_VAR,0);
    HorizonSinnoh_CampaignSync();
    if(map>=0x5250 && map<=0x5252) VarSet(SINNOH_PUZZLE_VAR,BoulderWord(map-0x5250,sBoulderStartX[map-0x5250],14));
}
void HorizonSinnoh_CampaignLoad(void)
{
    HorizonSinnoh_CampaignSync();
    const struct SinnohDistortion *r=DistortionRoom();
    HorizonSinnoh_ForestStep();
    if(!r) return;
    if(r->map>=0x5250 && r->map<=0x5252)
    {
        u8 i=r->map-0x5250; s16 x,y;BoulderCoords(i,&x,&y);
        if(x<3||x>21||y<5||y>20) { x=sBoulderStartX[i];y=14; }
        if(SFLAG(192+i)) DistortionCell(r,sBoulderPitX[i],10,5);
        else
        {
            for(u8 j=0;j<OBJECT_EVENT_TEMPLATES_COUNT;j++)
                if(gSaveBlock1Ptr->objectEventTemplates[j].localId==1)
                { gSaveBlock1Ptr->objectEventTemplates[j].x=x;gSaveBlock1Ptr->objectEventTemplates[j].y=y; }
            u8 id;
            if(!TryGetObjectEventIdByLocalIdAndMap(1,(u8)r->map,r->map>>8,&id))
                MoveObjectEventToMapCoords(&gObjectEvents[id],x+MAP_OFFSET,y+MAP_OFFSET);
        }
    }
    if(r->map==0x5253)
        for(u8 i=0;i<3;i++) DistortionCell(r,6+6*i,10,SFLAG(192+i)?3:4);
}
/* Cheryl follows the player's previous safe forest cell. The native object
 * template already persists across Continue; no follower SaveBlock is enabled. */
void HorizonSinnoh_ForestStep(void)
{
    if(GymMap()!=0x511A || !SFLAG(136) || SFLAG(204)) return;
    struct ObjectEvent *player=&gObjectEvents[gPlayerAvatar.objectEventId];
    if(!player->active) return;
    s16 x=player->previousCoords.x,y=player->previousCoords.y;
    for(u8 j=0;j<OBJECT_EVENT_TEMPLATES_COUNT;j++)
    {
        struct ObjectEventTemplate *t=&gSaveBlock1Ptr->objectEventTemplates[j];
        if(t->flagId!=0x4E9) continue;
        t->x=x-MAP_OFFSET;t->y=y-MAP_OFFSET;
        u8 id;
        if(!TryGetObjectEventIdByLocalIdAndMap(t->localId,0x1A,0x51,&id))
            MoveObjectEventToMapCoords(&gObjectEvents[id],x,y);
    }
    HealPlayerParty();
}
u16 HorizonSinnoh_DistortionPush(void)
{
    u16 i=gSpecialVar_0x8004;
    const struct SinnohDistortion *r=DistortionRoom();
    if(i>2 || !r || r->map!=0x5250+i || SFLAG(192+i)
     || !HorizonField_CanUseActionHere(HORIZON_ACTION_STRENGTH)) return FALSE;
    s16 x,y,px,py; BoulderCoords(i,&x,&y);PlayerGetDestCoords(&px,&py);px-=MAP_OFFSET;py-=MAP_OFFSET;
    s16 dx=x-px,dy=y-py;
    u8 dir=GetPlayerFacingDirection();
    if((dx==1&&dy==0&&dir==DIR_EAST)||(dx==-1&&dy==0&&dir==DIR_WEST)
     ||(dx==0&&dy==1&&dir==DIR_SOUTH)||(dx==0&&dy==-1&&dir==DIR_NORTH))
    {
        s16 nx=x+dx,ny=y+dy;
        if(nx<4||nx>20||ny<6||ny>19 || MapGridGetCollisionAt(nx+MAP_OFFSET,ny+MAP_OFFSET)) return FALSE;
        if(nx==sBoulderPitX[i] && ny==10)
        {
            SET_SFLAG(192+i,TRUE);
            FlagSet(0x4E5+i);
            RemoveObjectEventByLocalIdAndMap(1,(u8)r->map,r->map>>8);
        }
        else
        {
            if(GetObjectEventIdByPosition(nx+MAP_OFFSET,ny+MAP_OFFSET,3)!=OBJECT_EVENTS_COUNT) return FALSE;
            VarSet(SINNOH_PUZZLE_VAR,BoulderWord(i,nx,ny));
        }
        HorizonSinnoh_CampaignLoad();PlaySE(SE_M_ROCK_THROW);return TRUE;
    }
    return FALSE;
}
u16 HorizonSinnoh_DistortionReset(void)
{
    u16 i=gSpecialVar_0x8004;
    if(i>2 || GymMap()!=0x5250+i) return FALSE;
    // Only the attempted upper-floor position resets. Accepted pits never do.
    VarSet(SINNOH_PUZZLE_VAR,BoulderWord(i,sBoulderStartX[i],14));
    HorizonSinnoh_CampaignLoad();return TRUE;
}
u16 HorizonSinnoh_GiratinaReady(void)
{
#ifdef HORIZON_M5_WORLD
    // The mirror also hides it for the rest of the current visit after KO/flee.
    bool8 available = !SFLAG(196) && !FlagGet(0x4E8);
    return GymMap()==0x5255 && SFLAG(175)&&SFLAG(192)&&SFLAG(193)&&SFLAG(194)&&SFLAG(195)&&SFLAG(200)&&available;
#else
    return GymMap()==0x5255 && SFLAG(175)&&SFLAG(192)&&SFLAG(193)&&SFLAG(194)&&SFLAG(195)&&SFLAG(200)&&!SFLAG(197);
#endif
}
void HorizonSinnoh_ResolveGiratina(u8 outcome)
{
    if(!HorizonSinnoh_GiratinaReady()) return;
    if(outcome==B_OUTCOME_WON || outcome==B_OUTCOME_CAUGHT || outcome==B_OUTCOME_RAN
     || outcome==B_OUTCOME_PLAYER_TELEPORTED
#ifdef HORIZON_M5_WORLD
     || outcome==B_OUTCOME_MON_TELEPORTED
#endif
    )
    {
        if(outcome==B_OUTCOME_CAUGHT) SET_SFLAG(196,TRUE);
        SET_SFLAG(197,TRUE);
        FlagSet(0x4E8);
        RemoveObjectEventByLocalIdAndMap(1,0x55,0x52);
    }
}
void HorizonSinnoh_GiratinaResult(void) { HorizonSinnoh_ResolveGiratina(gBattleOutcome); }
void HorizonSinnoh_NormalizeGiratina(void)
{
    if(!SFLAG(196) || SFLAG(202)) return;
    u16 species=SPECIES_GIRATINA_ALTERED;
    for(u8 i=0;i<PARTY_SIZE;i++)
        if(GetMonData(&gParties[B_TRAINER_PLAYER][i],MON_DATA_SPECIES)==SPECIES_GIRATINA_ORIGIN)
        { SetMonData(&gParties[B_TRAINER_PLAYER][i],MON_DATA_SPECIES,&species);CalculateMonStats(&gParties[B_TRAINER_PLAYER][i]); }
    // Native capture handles the party/PC allocation, including a full box.
    for(u8 b=0;b<TOTAL_BOXES_COUNT;b++) for(u8 i=0;i<IN_BOX_COUNT;i++)
    {
        struct BoxPokemon *mon=GetBoxedMonPtr(b,i);
        if(GetBoxMonData(mon,MON_DATA_SPECIES)==SPECIES_GIRATINA_ORIGIN) SetBoxMonData(mon,MON_DATA_SPECIES,&species);
    }
    SET_SFLAG(202,TRUE);
}
void HorizonSinnoh_Blackout(void)
{
    // Current-run state is native and reset even if a defeat abandons a script.
    // Preserve badges, career wins, rewards and accepted Distortion deliveries.
    VarSet(SINNOH_LEAGUE_VAR,0);
}
u16 HorizonSinnoh_LeagueBegin(void)
{
    if(GymMap()!=0x5108 || HorizonSave_GetBadges(HORIZON_REGION_SINNOH)!=255
     || !HorizonM4_GetOpponentDefeated(HORIZON_REGION_SINNOH,1921)) return FALSE;
    VarSet(SINNOH_LEAGUE_VAR,SINNOH_RUN);return TRUE;
}
u16 HorizonSinnoh_LeagueReady(void)
{
    u16 i=gSpecialVar_0x8004;
    return i<5 && GymMap()==0x510A+2*i && HorizonSave_GetBadges(HORIZON_REGION_SINNOH)==255
        && VarGet(SINNOH_LEAGUE_VAR)==(SINNOH_RUN|i);
}
u16 HorizonSinnoh_LeagueWin(void)
{
    u16 i=gSpecialVar_0x8004;
    if(!HorizonSinnoh_LeagueReady() || gBattleOutcome!=B_OUTCOME_WON
     || TRAINER_BATTLE_PARAM.opponentA!=1912+i) return FALSE;
    VarSet(SINNOH_LEAGUE_VAR,i==4?SINNOH_HALL_PENDING:SINNOH_RUN|(i+1));return TRUE;
}
u16 HorizonSinnoh_PrepareHall(void)
{
    if(GymMap()!=0x5114 || HorizonSave_GetBadges(HORIZON_REGION_SINNOH)!=255
     || VarGet(SINNOH_LEAGUE_VAR)!=SINNOH_HALL_PENDING) return FALSE;
    // Idempotent career bit; native Hall code writes the team and all FLASH
    // blocks together. Its existing save-error path remains authoritative.
#ifdef HORIZON_M5_WORLD
    gHasHallOfFameRecords = HorizonM5_HasHallOfFameRecords();
    if (GetGameStat(GAME_STAT_FIRST_HOF_PLAY_TIME) == 0)
        SetGameStat(GAME_STAT_FIRST_HOF_PLAY_TIME, (gSaveBlock2Ptr->playTimeHours << 16)
                  | (gSaveBlock2Ptr->playTimeMinutes << 8) | gSaveBlock2Ptr->playTimeSeconds);
#else
    gHasHallOfFameRecords=SFLAG(203) || FlagGet(FLAG_SYS_GAME_CLEAR);
#endif
    SET_SFLAG(203,TRUE);
    HorizonSave_GrantQualification(HORIZON_QUALIFICATION_SINNOH);
    HealPlayerParty();
    SetLastHealLocationWarp(HEAL_LOCATION_SINNOH_POKEMON_LEAGUE_NORTH);
    SetContinueGameWarpStatus();
    SetContinueGameWarpToHealLocation(HEAL_LOCATION_SINNOH_POKEMON_LEAGUE_NORTH);
    return TRUE;
}
u16 HorizonSinnoh_CommitHall(void)
{
    if(!HorizonSinnoh_PrepareHall()) return FALSE;
    SetMainCallback2(CB2_DoHallOfFameScreen);
    return TRUE;
}

#ifdef HORIZON_M5_WORLD
#include "horizon_gba_m5.h"

u16 HorizonSinnoh_CanWakeRegigigas(void)
{
    if (!SFLAG(203))
        return FALSE;
    if (HorizonM5_IsWorldChampion() || FlagGet(FLAG_HORIZON_M94_ANCIENT_KEY))
        return TRUE;

    u8 found = 0;
    for (u16 i = 0; i < PARTY_SIZE + TOTAL_BOXES_COUNT * IN_BOX_COUNT && found != 7; i++)
    {
        u16 slot = i - PARTY_SIZE;
        struct BoxPokemon *mon = i < PARTY_SIZE ? &gParties[B_TRAINER_PLAYER][i].box
            : GetBoxedMonPtr(slot / IN_BOX_COUNT, slot % IN_BOX_COUNT);
        switch (GetBoxMonData(mon, MON_DATA_SPECIES_OR_EGG))
        {
        case SPECIES_REGIROCK: found |= 1; break;
        case SPECIES_REGICE: found |= 2; break;
        case SPECIES_REGISTEEL: found |= 4; break;
        }
    }
    return found == 7;
}

void HorizonSinnoh_TurnbackCaught(void)
{
    if (GymMap() == MAP_SINNOH_TURNBACK_CAVE_GIRATINA_ROOM && gBattleOutcome == B_OUTCOME_CAUGHT)
        SET_SFLAG(196, TRUE);
}

#define SINNOH_SCENE_LOCAL_ID 224
#define SINNOH_SCENE_ACTORS 4

void HorizonSinnoh_SyncSpearLegendaries(void)
{
    if (GymMap() != MAP_SINNOH_SPEAR_PILLAR)
        return;

    bool8 released = SFLAG(175);

    // Both altar actors share a map-local hide flag derived from the story
    // receipt. Repair the saved templates too, before a Continue spawns them.
    for (u8 i = 0; i < gMapHeader.events->objectEventCount; i++)
    {
        struct ObjectEventTemplate *actor = &gSaveBlock1Ptr->objectEventTemplates[i];

        // Only the two original, unflagged templates belong to the cutscene.
        if (gMapHeader.events->objectEvents[i].flagId != 0)
            continue;
        if (actor->graphicsId != OBJ_EVENT_GFX_SPECIES(DIALGA)
            && actor->graphicsId != OBJ_EVENT_GFX_SPECIES(PALKIA))
            continue;
        actor->flagId = FLAG_TEMP_7;
        if (released)
            RemoveObjectEventByLocalIdAndMap(actor->localId, MAP_NUM(MAP_SINNOH_SPEAR_PILLAR),
                                             MAP_GROUP(MAP_SINNOH_SPEAR_PILLAR));
    }

    if (released)
        FlagSet(FLAG_TEMP_7);
    else
        FlagClear(FLAG_TEMP_7);
}

u16 HorizonSinnoh_HasLocalBadge(void)
{
    return gSpecialVar_0x8004 < 8
        && HorizonSave_HasBadge(HORIZON_REGION_SINNOH, gSpecialVar_0x8004);
}

u16 HorizonSinnoh_StageActor(void)
{
    u16 slot = gSpecialVar_0x8005;
    s16 x = gSpecialVar_0x8006 + MAP_OFFSET;
    s16 y = gSpecialVar_0x8007 + MAP_OFFSET;
    u8 elevation = MapGridGetElevationAt(x, y);

    if (slot >= SINNOH_SCENE_ACTORS || MapGridGetCollisionAt(x, y)
        || GetObjectEventIdByPosition(x, y, elevation) != OBJECT_EVENTS_COUNT)
        return FALSE;

    // Scene actors have no map template or hide flag. Scripts remove them
    // before battle or release, so entrances and Continue keep their layouts.
    return SpawnSpecialObjectEventParameterized(gSpecialVar_0x8004,
        MOVEMENT_TYPE_FACE_DOWN, SINNOH_SCENE_LOCAL_ID + slot, x, y, elevation) != OBJECT_EVENTS_COUNT;
}

void HorizonSinnoh_ClearStagedActors(void)
{
    for (u8 i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        struct ObjectEvent *object = &gObjectEvents[i];
        if (object->active && object->localId >= SINNOH_SCENE_LOCAL_ID
            && object->localId < SINNOH_SCENE_LOCAL_ID + SINNOH_SCENE_ACTORS)
            RemoveObjectEvent(object);
    }
}
#endif
#endif
