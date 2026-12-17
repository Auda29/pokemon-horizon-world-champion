"""Strict translation of the observed Platinum terrain vocabulary.

Metatile behavior, collision and elevation are independent. Rules with an
adaptation retain their movement or script requirement alongside the closest
native behavior. The native behavior alone is insufficient for those rules.
"""

from dataclasses import dataclass
import re
from types import MappingProxyType

from .frlg_runtime import emerald_behaviors

DONOR_COMMIT = '1dc13dcea40c04ab53f1f607de46023dc409ef20'
MAP_HEADERS = 'generated/map_headers.txt'
TILE_BEHAVIORS = 'include/constants/field/map_tile_behaviors.h'


@dataclass(frozen=True)
class TerrainRule:
    platinum: str
    emerald: str
    adaptation: str | None = None


TERRAIN = MappingProxyType({
    0x00: TerrainRule('NONE', 'MB_NORMAL'),
    0x02: TerrainRule('TALL_GRASS', 'MB_TALL_GRASS'),
    0x03: TerrainRule('VERY_TALL_GRASS', 'MB_LONG_GRASS'),
    0x08: TerrainRule('CAVE_FLOOR', 'MB_CAVE'),
    0x0B: TerrainRule('OLD_CHATEAU_FLOOR', 'MB_INDOOR_ENCOUNTER'),
    0x0C: TerrainRule('MOUNTAIN_FLOOR', 'MB_MOUNTAIN_TOP'),
    0x10: TerrainRule('WATER_RIVER', 'MB_POND_WATER'),
    0x13: TerrainRule('WATERFALL', 'MB_WATERFALL'),
    0x15: TerrainRule('WATER_SEA', 'MB_OCEAN_WATER'),
    0x16: TerrainRule('PUDDLE', 'MB_PUDDLE'),
    0x17: TerrainRule('SHALLOW_WATER', 'MB_SHALLOW_WATER'),
    0x1D: TerrainRule('PUDDLE_NO_SPLASHING', 'MB_PUDDLE', 'suppress_splash'),
    0x20: TerrainRule('ICE', 'MB_ICE'),
    0x21: TerrainRule('SAND', 'MB_SAND'),
    0x2C: TerrainRule('REFLECTIVE', 'MB_REFLECTION_UNDER_BRIDGE'),
    0x2D: TerrainRule('FORBIDS_EXPLORATION_KIT', 'MB_NORMAL', 'exploration_kit_excluded'),
    0x30: TerrainRule('BLOCK_EASTWARD', 'MB_IMPASSABLE_EAST'),
    0x31: TerrainRule('BLOCK_WESTWARD', 'MB_IMPASSABLE_WEST'),
    0x38: TerrainRule('JUMP_EAST', 'MB_JUMP_EAST'),
    0x39: TerrainRule('JUMP_WEST', 'MB_JUMP_WEST'),
    0x3B: TerrainRule('JUMP_SOUTH', 'MB_JUMP_SOUTH'),
    0x3E: TerrainRule('UNKNOWN_x3E', 'MB_NORMAL', 'review_unknown_surface'),
    0x3F: TerrainRule('UNKNOWN_x3F', 'MB_NORMAL', 'review_unknown_surface'),
    0x40: TerrainRule('SLIDE_EASTWARD', 'MB_SLIDE_EAST'),
    0x41: TerrainRule('SLIDE_WESTWARD', 'MB_SLIDE_WEST'),
    0x42: TerrainRule('SLIDE_NORTHWARD', 'MB_SLIDE_NORTH'),
    0x43: TerrainRule('SLIDE_SOUTHWARD', 'MB_SLIDE_SOUTH'),
    0x49: TerrainRule('BLOCK_NORTH_AND_SOUTH', 'MB_IMPASSABLE_SOUTH_AND_NORTH'),
    0x4A: TerrainRule('BLOCK_EAST_AND_WEST', 'MB_IMPASSABLE_WEST_AND_EAST'),
    0x4B: TerrainRule('ROCK_CLIMB_N_S', 'MB_ROCK_CLIMB', 'climb_north_south'),
    0x4C: TerrainRule('ROCK_CLIMB_E_W', 'MB_ROCK_CLIMB', 'climb_east_west'),
    0x56: TerrainRule('PASTORIA_GYM_H_GROUND', 'MB_NORMAL', 'gym_water_high'),
    0x57: TerrainRule('PASTORIA_GYM_M_GROUND', 'MB_NORMAL', 'gym_water_middle'),
    0x58: TerrainRule('PASTORIA_GYM_L_GROUND', 'MB_NORMAL', 'gym_water_low'),
    0x59: TerrainRule('DYNAMIC_HEIGHT_COLLISION', 'MB_NORMAL', 'dynamic_height'),
    0x5A: TerrainRule('JUMP_NORTH_TWICE', 'MB_JUMP_NORTH', 'jump_twice'),
    0x5B: TerrainRule('JUMP_SOUTH_TWICE', 'MB_JUMP_SOUTH', 'jump_twice'),
    0x5C: TerrainRule('JUMP_WEST_TWICE', 'MB_JUMP_WEST', 'jump_twice'),
    0x5D: TerrainRule('JUMP_EAST_TWICE', 'MB_JUMP_EAST', 'jump_twice'),
    0x5E: TerrainRule('WARP_STAIRS_EAST', 'MB_UP_RIGHT_STAIR_WARP', 'match_stair_direction'),
    0x5F: TerrainRule('WARP_STAIRS_WEST', 'MB_UP_LEFT_STAIR_WARP', 'match_stair_direction'),
    0x62: TerrainRule('WARP_ENTRANCE_EAST', 'MB_EAST_ARROW_WARP', 'bind_warp'),
    0x63: TerrainRule('WARP_ENTRANCE_WEST', 'MB_WEST_ARROW_WARP', 'bind_warp'),
    0x64: TerrainRule('WARP_ENTRANCE_NORTH', 'MB_NORTH_ARROW_WARP', 'bind_warp'),
    0x65: TerrainRule('WARP_ENTRANCE_SOUTH', 'MB_SOUTH_ARROW_WARP', 'bind_warp'),
    0x67: TerrainRule('WARP_PANEL', 'MB_MOSSDEEP_GYM_WARP', 'bind_warp_panel'),
    0x69: TerrainRule('DOOR', 'MB_ANIMATED_DOOR', 'bind_door'),
    0x6A: TerrainRule('ESCALATOR_FLIP_FACE', 'MB_UP_ESCALATOR', 'escalator_reverse_facing'),
    0x6B: TerrainRule('ESCALATOR', 'MB_DOWN_ESCALATOR', 'match_escalator_direction'),
    0x6C: TerrainRule('WARP_EAST', 'MB_EAST_ARROW_WARP', 'bind_warp'),
    0x6D: TerrainRule('WARP_WEST', 'MB_WEST_ARROW_WARP', 'bind_warp'),
    0x6E: TerrainRule('WARP_NORTH', 'MB_NORTH_ARROW_WARP', 'bind_warp'),
    0x6F: TerrainRule('WARP_SOUTH', 'MB_SOUTH_ARROW_WARP', 'bind_warp'),
    0x70: TerrainRule('BRIDGE_START', 'MB_FORTREE_BRIDGE', 'bridge_approach'),
    0x71: TerrainRule('BRIDGE', 'MB_FORTREE_BRIDGE', 'bridge_pass_under'),
    0x72: TerrainRule('BRIDGE_OVER_CAVE', 'MB_FORTREE_BRIDGE', 'bridge_over_cave'),
    0x73: TerrainRule('BRIDGE_OVER_WATER', 'MB_BRIDGE_OVER_OCEAN', 'bridge_over_water'),
    0x75: TerrainRule('BRIDGE_OVER_SNOW', 'MB_FORTREE_BRIDGE', 'bridge_over_snow'),
    0x76: TerrainRule('BIKE_BRIDGE_N_S', 'MB_VERTICAL_RAIL', 'cycling_bridge_north_south'),
    0x7A: TerrainRule('BIKE_BRIDGE_E_W', 'MB_HORIZONTAL_RAIL', 'cycling_bridge_east_west'),
    0x7B: TerrainRule('BIKE_BRIDGE_E_W_OVER_ENCS', 'MB_HORIZONTAL_RAIL', 'cycling_bridge_under_encounters'),
    0x7C: TerrainRule('BIKE_BRIDGE_E_W_OVER_WATER', 'MB_BIKE_BRIDGE_OVER_BARRIER', 'cycling_bridge_under_water'),
    0x80: TerrainRule('TABLE', 'MB_COUNTER'),
    0x83: TerrainRule('PC', 'MB_PC'),
    0x85: TerrainRule('TOWN_MAP', 'MB_REGION_MAP'),
    0x86: TerrainRule('TV', 'MB_TELEVISION'),
    0x88: TerrainRule('UNKNOWN_x88', 'MB_NORMAL', 'review_unknown_surface'),
    0x8E: TerrainRule('UNKNOWN_x8E', 'MB_NORMAL', 'review_unknown_surface'),
    0x8F: TerrainRule('UNKNOWN_x8F', 'MB_NORMAL', 'review_unknown_surface'),
    0xA0: TerrainRule('BERRY_PATCH', 'MB_BERRY_TREE_SOIL'),
    0xA1: TerrainRule('SNOW_DEEP', 'MB_DEEP_SAND', 'snow_deep'),
    0xA2: TerrainRule('SNOW_DEEPER', 'MB_DEEP_SAND', 'snow_deeper'),
    0xA3: TerrainRule('SNOW_DEEPEST', 'MB_DEEP_SAND', 'snow_deepest'),
    0xA4: TerrainRule('MUD', 'MB_FOOTPRINTS', 'marsh_mud'),
    0xA5: TerrainRule('MUD_DEEP', 'MB_DEEP_SAND', 'marsh_deep_mud'),
    0xA8: TerrainRule('SNOW_SHALLOW', 'MB_FOOTPRINTS', 'snow_shallow'),
    0xA9: TerrainRule('SNOW_WITH_SHADOWS', 'MB_FOOTPRINTS', 'snow_shadows'),
    0xD7: TerrainRule('BIKE_RAMP_EASTWARD', 'MB_BUMPY_SLOPE', 'cycling_ramp_east'),
    0xD8: TerrainRule('BIKE_RAMP_WESTWARD', 'MB_BUMPY_SLOPE', 'cycling_ramp_west'),
    0xD9: TerrainRule('BIKE_SLOPE_TOP', 'MB_BUMPY_SLOPE', 'cycling_slope_top'),
    0xDA: TerrainRule('BIKE_SLOPE_BOTTOM', 'MB_BUMPY_SLOPE', 'cycling_slope_bottom'),
    0xDB: TerrainRule('BIKE_PARKING', 'MB_BIKE_BRIDGE_OVER_BARRIER', 'bicycle_parking'),
    0xE0: TerrainRule('SMALL_BOOKSHELF_1', 'MB_PICTURE_BOOK_SHELF'),
    0xE1: TerrainRule('BOOKSHELF_1', 'MB_BOOKSHELF'),
    0xE2: TerrainRule('BOOKSHELF_2', 'MB_BOOKSHELF'),
    0xE4: TerrainRule('TRASH_CAN', 'MB_TRASH_CAN'),
    0xE5: TerrainRule('MART_SHELF_1', 'MB_SHOP_SHELF'),
})


def translate_behavior(behavior_id, *, ladder_warp=False):
    if type(behavior_id) is not int or behavior_id not in TERRAIN:
        raise ValueError(f'Unknown Platinum terrain behavior {behavior_id!r}')
    rule = TERRAIN[behavior_id]
    # A ladder is identified by its warp and art, with no distinct Platinum
    # behavior ID in the inventory.
    if ladder_warp:
        if behavior_id not in (0x00, 0x08, 0x69):
            raise ValueError(f'{rule.platinum} cannot host a ladder warp')
        return TerrainRule(rule.platinum, 'MB_LADDER', 'bind_ladder')
    return rule


def validate_behavior_tables(donor_header, engine_header):
    platinum = re.findall(r'^    TILE_BEHAVIOR_(\w+)(?: = 0)?,', donor_header, re.M)
    emerald = emerald_behaviors(engine_header)
    if 'MB_LADDER' not in emerald:
        raise ValueError('Missing native Emerald behavior MB_LADDER')
    for value, rule in TERRAIN.items():
        if value >= len(platinum) or platinum[value] != rule.platinum:
            raise ValueError(f'Platinum behavior 0x{value:02X} no longer matches {rule.platinum}')
        if rule.emerald not in emerald:
            raise ValueError(f'Missing native Emerald behavior {rule.emerald}')
