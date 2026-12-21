#include "horizon_gba_field_actions.h"

#ifdef HORIZON_GBA_NATIVE
#include "braille_puzzles.h"
#include "field_effect.h"
#include "constants/field_effects.h"
#include "constants/field_move.h"
#include "horizon_gba_save.h"
#include "horizon_gba_world.h"
#ifdef HORIZON_M5_WORLD
#include "event_data.h"
#include "script.h"
#include "string_util.h"
#endif
#else
enum HorizonRegion
{
    HORIZON_REGION_JOHTO,
    HORIZON_REGION_KANTO,
    HORIZON_REGION_HOENN,
    HORIZON_REGION_SINNOH,
    HORIZON_REGION_COUNT
};

extern bool8 HorizonSave_HasBadge(u8 region, u8 badgeIdx);
extern bool8 HorizonSave_HasFieldAction(u8 actionId);
extern u8 HorizonWorld_GetRegionForMap(u8 mapGroup, u8 mapNum);
extern bool8 HorizonWorld_IsJohtoKantoBorder(u8 mapGroup, u8 mapNum);
#endif

#define UNUSED_ACTION 0xFF
#ifdef HORIZON_M5_WORLD
// Zephyr, Boulder and Coal. Hoenn retains its native Knuckle Badge.
#define REGIONAL_FLASH 0
#else
#define REGIONAL_FLASH UNUSED_ACTION
#endif
#define EARTH_BADGE 7
#define RISING_BADGE 7

static const u8 sRequiredBadge[HORIZON_REGION_COUNT][HORIZON_ACTION_COUNT] =
{
    //                          Cut Fly Surf Str Flash          Smash Falls Dive           Whirlpool       Climb          Defog
    [HORIZON_REGION_JOHTO]  = { 1,  4,  3,   2,  REGIONAL_FLASH, 0,    7,    UNUSED_ACTION, 6,              UNUSED_ACTION, UNUSED_ACTION },
    [HORIZON_REGION_KANTO]  = { 1,  2,  4,   3,  REGIONAL_FLASH, 0,    6,    UNUSED_ACTION, 5,              7,             UNUSED_ACTION },
    [HORIZON_REGION_HOENN]  = { 0,  5,  4,   3,  1,             2,    7,    6,             UNUSED_ACTION, UNUSED_ACTION, UNUSED_ACTION },
    [HORIZON_REGION_SINNOH] = { 1,  3,  4,   5,  REGIONAL_FLASH, 0,    7,    UNUSED_ACTION, UNUSED_ACTION, 6,             2 },
};

static bool8 CanClimbInJohto(void)
{
    // Earth authorizes Rock Climb. The Oak pickup is global acquisition.
    // Mt. Silver's sixteen-badge entry rule is a separate story gate.
    return HorizonSave_HasBadge(HORIZON_REGION_KANTO, EARTH_BADGE);
}

static bool8 HasRegionalAuthorization(u8 region, u8 actionId)
{
    if (region >= HORIZON_REGION_COUNT)
        return 0;
    if (region == HORIZON_REGION_JOHTO && actionId == HORIZON_ACTION_ROCK_CLIMB)
        return CanClimbInJohto();

    u8 badge = sRequiredBadge[region][actionId];
    return badge != UNUSED_ACTION && HorizonSave_HasBadge(region, badge);
}

bool8 HorizonField_CanUseActionInMap(u8 actionId, u8 mapGroup, u8 mapNum)
{
    if (actionId >= HORIZON_ACTION_COUNT || !HorizonSave_HasFieldAction(actionId))
        return 0;

    if (HorizonWorld_IsJohtoKantoBorder(mapGroup, mapNum))
    {
#ifdef HORIZON_M4_KANTO_MAPS
        if (actionId == HORIZON_ACTION_ROCK_CLIMB && HorizonSave_HasBadge(HORIZON_REGION_JOHTO, RISING_BADGE))
            return TRUE;
#endif
        return HasRegionalAuthorization(HORIZON_REGION_JOHTO, actionId)
            || HasRegionalAuthorization(HORIZON_REGION_KANTO, actionId);
    }

    return HasRegionalAuthorization(HorizonWorld_GetRegionForMap(mapGroup, mapNum), actionId);
}

#ifdef HORIZON_GBA_NATIVE
bool8 HorizonField_CanUseActionHere(u8 actionId)
{
    if (gSaveBlock1Ptr == NULL)
        return FALSE;

    return HorizonField_CanUseActionInMap(actionId,
                                         gSaveBlock1Ptr->location.mapGroup,
                                         gSaveBlock1Ptr->location.mapNum);
}

#ifdef HORIZON_M5_WORLD
static const u8 *const sRegionNames[HORIZON_REGION_COUNT] =
{
    [HORIZON_REGION_JOHTO] = COMPOUND_STRING("Johto"),
    [HORIZON_REGION_KANTO] = COMPOUND_STRING("Kanto"),
    [HORIZON_REGION_HOENN] = COMPOUND_STRING("Hoenn"),
    [HORIZON_REGION_SINNOH] = COMPOUND_STRING("Sinnoh"),
};

#ifndef HORIZON_LANG_DE
static const u8 *const sBadgeNames[HORIZON_REGION_COUNT][8] =
{
    [HORIZON_REGION_JOHTO] = {
        COMPOUND_STRING("Zephyr"), COMPOUND_STRING("Hive"), COMPOUND_STRING("Plain"), COMPOUND_STRING("Fog"),
        COMPOUND_STRING("Storm"), COMPOUND_STRING("Mineral"), COMPOUND_STRING("Glacier"), COMPOUND_STRING("Rising"),
    },
    [HORIZON_REGION_KANTO] = {
        COMPOUND_STRING("Boulder"), COMPOUND_STRING("Cascade"), COMPOUND_STRING("Thunder"), COMPOUND_STRING("Rainbow"),
        COMPOUND_STRING("Soul"), COMPOUND_STRING("Marsh"), COMPOUND_STRING("Volcano"), COMPOUND_STRING("Earth"),
    },
    [HORIZON_REGION_HOENN] = {
        COMPOUND_STRING("Stone"), COMPOUND_STRING("Knuckle"), COMPOUND_STRING("Dynamo"), COMPOUND_STRING("Heat"),
        COMPOUND_STRING("Balance"), COMPOUND_STRING("Feather"), COMPOUND_STRING("Mind"), COMPOUND_STRING("Rain"),
    },
    [HORIZON_REGION_SINNOH] = {
        COMPOUND_STRING("Coal"), COMPOUND_STRING("Forest"), COMPOUND_STRING("Relic"), COMPOUND_STRING("Cobble"),
        COMPOUND_STRING("Fen"), COMPOUND_STRING("Mine"), COMPOUND_STRING("Icicle"), COMPOUND_STRING("Beacon"),
    },
};

static u8 *AppendBadgeName(u8 *text, u8 region, u8 badge)
{
    text = StringCopy(text, sRegionNames[region]);
    text = StringCopy(text, COMPOUND_STRING("'s "));
    text = StringCopy(text, sBadgeNames[region][badge]);
    return StringCopy(text, COMPOUND_STRING(" Badge"));
}

static void HorizonField_FormatMissingBadge(u8 *dst, u8 region, u8 badge, u8 alternative)
{
    if (badge == UNUSED_ACTION)
    {
        StringCopy(dst, COMPOUND_STRING("This action isn't authorized here."));
        return;
    }

    u8 *text = StringCopy(dst, COMPOUND_STRING("You need "));
    text = AppendBadgeName(text, region, badge);
    if (alternative != UNUSED_ACTION)
        text = AppendBadgeName(StringCopy(text, COMPOUND_STRING("\nor ")), HORIZON_REGION_KANTO, alternative);
    StringCopy(text, COMPOUND_STRING("."));
}
#else
static const u8 *const sBadgeNames[HORIZON_REGION_COUNT][8] =
{
    [HORIZON_REGION_JOHTO] = {
        COMPOUND_STRING("Flügel"), COMPOUND_STRING("Insekt"), COMPOUND_STRING("Basis"), COMPOUND_STRING("Phantom"),
        COMPOUND_STRING("Faust"), COMPOUND_STRING("Stahl"), COMPOUND_STRING("Eis"), COMPOUND_STRING("Drachen"),
    },
    [HORIZON_REGION_KANTO] = {
        COMPOUND_STRING("Fels"), COMPOUND_STRING("Quell"), COMPOUND_STRING("Donner"), COMPOUND_STRING("Farb"),
        COMPOUND_STRING("Seelen"), COMPOUND_STRING("Sumpf"), COMPOUND_STRING("Vulkan"), COMPOUND_STRING("Erd"),
    },
    [HORIZON_REGION_HOENN] = {
        COMPOUND_STRING("Stein"), COMPOUND_STRING("Knöchel"), COMPOUND_STRING("Dynamo"), COMPOUND_STRING("Hitze"),
        COMPOUND_STRING("Balance"), COMPOUND_STRING("Feder"), COMPOUND_STRING("Mental"), COMPOUND_STRING("Schauer"),
    },
    [HORIZON_REGION_SINNOH] = {
        COMPOUND_STRING("Kohle"), COMPOUND_STRING("Wald"), COMPOUND_STRING("Relikt"), COMPOUND_STRING("Berg"),
        COMPOUND_STRING("Fenn"), COMPOUND_STRING("Minen"), COMPOUND_STRING("Firn"), COMPOUND_STRING("Licht"),
    },
};

static u8 *AppendGermanBadgeCompound(u8 *text, u8 region, u8 badge)
{
    text = StringCopy(text, sBadgeNames[region][badge]);
    return StringCopy(text, COMPOUND_STRING("orden"));
}

static void HorizonField_FormatMissingBadge(u8 *dst, u8 region, u8 badge, u8 alternative)
{
    if (badge == UNUSED_ACTION)
    {
        StringCopy(dst, COMPOUND_STRING("Diese Aktion ist hier nicht erlaubt."));
        return;
    }

    u8 *text = StringCopy(dst, COMPOUND_STRING("Du brauchst den "));
    text = AppendGermanBadgeCompound(text, region, badge);
    if (alternative != UNUSED_ACTION)
    {
        text = StringCopy(text, COMPOUND_STRING(" ("));
        text = StringCopy(text, sRegionNames[region]);
        text = StringCopy(text, COMPOUND_STRING(")\noder den "));
        text = AppendGermanBadgeCompound(text, HORIZON_REGION_KANTO, alternative);
        text = StringCopy(text, COMPOUND_STRING(" ("));
        text = StringCopy(text, sRegionNames[HORIZON_REGION_KANTO]);
        StringCopy(text, COMPOUND_STRING(")."));
        return;
    }

    // Wrap stems of 7+ glyphs before "aus <Region>." so every badge stays <= 208 px.
    text = StringCopy(text, StringLength(sBadgeNames[region][badge]) >= 7
                            ? COMPOUND_STRING("\naus ") : COMPOUND_STRING(" aus "));
    text = StringCopy(text, sRegionNames[region]);
    StringCopy(text, COMPOUND_STRING("."));
}
#endif

bool8 HorizonField_PrepareBadgeHint(u8 actionId)
{
    if (gSaveBlock1Ptr == NULL || actionId >= HORIZON_ACTION_COUNT
     || !HorizonSave_HasFieldAction(actionId) || HorizonField_CanUseActionHere(actionId))
        return FALSE;

    const struct WarpData *map = &gSaveBlock1Ptr->location;
    u8 region = HorizonWorld_GetRegionForMap(map->mapGroup, map->mapNum);
    u8 badge = region < HORIZON_REGION_COUNT ? sRequiredBadge[region][actionId] : UNUSED_ACTION;
    u8 alternative = UNUSED_ACTION;

    if (HorizonWorld_IsJohtoKantoBorder(map->mapGroup, map->mapNum))
    {
        region = HORIZON_REGION_JOHTO;
        badge = actionId == HORIZON_ACTION_ROCK_CLIMB ? RISING_BADGE : sRequiredBadge[region][actionId];
        alternative = sRequiredBadge[HORIZON_REGION_KANTO][actionId];
        if (badge == UNUSED_ACTION)
        {
            region = HORIZON_REGION_KANTO;
            badge = alternative;
            alternative = UNUSED_ACTION;
        }
    }
    else if (region == HORIZON_REGION_JOHTO && actionId == HORIZON_ACTION_ROCK_CLIMB)
    {
        region = HORIZON_REGION_KANTO;
        badge = EARTH_BADGE;
    }

    HorizonField_FormatMissingBadge(gStringVar1, region, badge, alternative);
    return TRUE;
}

u16 HorizonField_SpecialPrepareBadgeHint(void)
{
    return HorizonField_PrepareBadgeHint(HorizonField_ActionForMove(gSpecialVar_0x8004));
}
#endif

u8 HorizonField_ActionForMove(u8 fieldMove)
{
    switch (fieldMove)
    {
    case FIELD_MOVE_CUT:        return HORIZON_ACTION_CUT;
    case FIELD_MOVE_FLY:        return HORIZON_ACTION_FLY;
    case FIELD_MOVE_SURF:       return HORIZON_ACTION_SURF;
    case FIELD_MOVE_STRENGTH:   return HORIZON_ACTION_STRENGTH;
    case FIELD_MOVE_FLASH:      return HORIZON_ACTION_FLASH;
    case FIELD_MOVE_ROCK_SMASH: return HORIZON_ACTION_ROCK_SMASH;
    case FIELD_MOVE_WATERFALL:  return HORIZON_ACTION_WATERFALL;
    case FIELD_MOVE_DIVE:       return HORIZON_ACTION_DIVE;
    case FIELD_MOVE_WHIRLPOOL:  return HORIZON_ACTION_WHIRLPOOL;
    case FIELD_MOVE_ROCK_CLIMB: return HORIZON_ACTION_ROCK_CLIMB;
    case FIELD_MOVE_DEFOG:      return HORIZON_ACTION_DEFOG;
    default:                    return HORIZON_ACTION_COUNT;
    }
}

void HorizonField_OnItemReceived(enum Item item)
{
    u8 action;

    switch (item)
    {
    case ITEM_HM_CUT:        action = HORIZON_ACTION_CUT; break;
    case ITEM_HM_FLY:        action = HORIZON_ACTION_FLY; break;
    case ITEM_HM_SURF:       action = HORIZON_ACTION_SURF; break;
    case ITEM_HM_STRENGTH:   action = HORIZON_ACTION_STRENGTH; break;
    case ITEM_HM_FLASH:      action = HORIZON_ACTION_FLASH; break;
    case ITEM_HM_ROCK_SMASH: action = HORIZON_ACTION_ROCK_SMASH; break;
    case ITEM_HM_WATERFALL:  action = HORIZON_ACTION_WATERFALL; break;
#ifdef HORIZON_M4_JOHTO_MAPS
    case ITEM_HORIZON_WHIRLPOOL: action = HORIZON_ACTION_WHIRLPOOL; break;
#endif
#ifdef HORIZON_M4_KANTO_MAPS
    case ITEM_HORIZON_ROCK_CLIMB: action = HORIZON_ACTION_ROCK_CLIMB; break;
#endif
#ifdef HORIZON_M4_SINNOH_FOUNDATION
    case ITEM_HORIZON_DEFOG: action = HORIZON_ACTION_DEFOG; break;
#endif
    case ITEM_HM_DIVE:       action = HORIZON_ACTION_DIVE; break;
    default: return;
    }

    HorizonSave_GrantFieldAction(action);
}

bool8 HorizonField_TryUseTombAction(void)
{
    // These predicates select the matching tomb effect and enforce its original position.
    if (!(HorizonField_CanUseActionHere(HORIZON_ACTION_FLASH) && ShouldDoBrailleRegisteelEffect())
     && !(HorizonField_CanUseActionHere(HORIZON_ACTION_ROCK_SMASH) && ShouldDoBrailleRegirockEffect()))
    {
#ifdef HORIZON_M5_WORLD
        if ((ShouldDoBrailleRegisteelEffect() && HorizonField_PrepareBadgeHint(HORIZON_ACTION_FLASH))
         || (ShouldDoBrailleRegirockEffect() && HorizonField_PrepareBadgeHint(HORIZON_ACTION_ROCK_SMASH)))
        {
            ScriptContext_SetupScript(HorizonField_ShowBadgeHint);
            return TRUE;
        }
#endif
        return FALSE;
    }

    gFieldEffectArguments[0] = PARTY_SIZE;
    gFieldEffectArguments[3] = 0;
    FieldEffectStart(FLDEFF_USE_TOMB_PUZZLE_EFFECT);
    return TRUE;
}
#endif
