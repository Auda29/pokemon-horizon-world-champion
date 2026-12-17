"""Asset-free M2b registry and deterministic terrain and encounter projection.

DS terrain semantics are independent of the artwork chosen in staging.
Unknown behaviors are conservatively blocked and counted for later refinement.
"""
import re

# Append only: ordering defines persistent map and stable IDs.
# Save bindings require the player's room and town at group 75, indices 0 and 1.
MAPS = (
    ('NewBarkTown_PlayersHouse_2F', 'NEW_BARK_PLAYER_HOUSE_2F', 'NEW_BARK_TOWN'),
    ('NewBarkTown', 'NEW_BARK', 'NEW_BARK_TOWN'),
    ('Route29', 'ROUTE_29', 'ROUTE_29'),
    ('CherrygroveCity', 'CHERRYGROVE', 'CHERRYGROVE_CITY'),
    ('Route30', 'ROUTE_30', 'ROUTE_30'),
    ('Route31', 'ROUTE_31', 'ROUTE_31'),
    ('VioletCity', 'VIOLET', 'VIOLET_CITY'),
    ('NewBarkTown_PlayersHouse_1F', 'NEW_BARK_PLAYER_HOUSE_1F', 'NEW_BARK_TOWN'),
    ('NewBarkTown_ElmsLab', 'NEW_BARK_ELMS_LAB_1F', 'NEW_BARK_TOWN'),
    ('NewBarkTown_ElmsHouse', 'NEW_BARK_ELMS_LAB_2F', 'NEW_BARK_TOWN'),
    ('NewBarkTown_NeighborsHouse', 'NEW_BARK_SOUTHWEST_HOUSE', 'NEW_BARK_TOWN'),
    ('CherrygroveCity_PokemonCenter_1F', 'CHERRYGROVE_POKECENTER_1F', 'CHERRYGROVE_CITY'),
    ('CherrygroveCity_PokemonCenter_2F', 'CHERRYGROVE_POKECENTER_B1F', 'CHERRYGROVE_CITY'),
    ('CherrygroveCity_Mart', 'CHERRYGROVE_POKEMART', 'CHERRYGROVE_CITY'),
    ('CherrygroveCity_House1', 'CHERRYGROVE_SOUTHWEST_HOUSE', 'CHERRYGROVE_CITY'),
    ('CherrygroveCity_House2', 'CHERRYGROVE_SOUTHEAST_HOUSE', 'CHERRYGROVE_CITY'),
    ('Route30_MrPokemonsHouse', 'ROUTE_30_MR_POKEMON_HOUSE', 'ROUTE_30'),
    ('Route30_BerryHouse', 'ROUTE_30_APRICORN_HOUSE', 'ROUTE_30'),
    ('Route31_Gatehouse', 'ROUTE_31_VIOLET_GATEHOUSE', 'ROUTE_31'),
    ('VioletCity_PokemonCenter_1F', 'VIOLET_POKECENTER_1F', 'VIOLET_CITY'),
    ('VioletCity_PokemonCenter_2F', 'VIOLET_POKECENTER_B1F', 'VIOLET_CITY'),
    ('VioletCity_Mart', 'VIOLET_POKEMART', 'VIOLET_CITY'),
    ('VioletCity_School', 'VIOLET_POKEMON_SCHOOL', 'VIOLET_CITY'),
    ('VioletCity_House1', 'VIOLET_BELLSPROUT_ONYX_TRADE_HOUSE', 'VIOLET_CITY'),
    ('VioletCity_Gym', 'VIOLET_GYM', 'VIOLET_CITY'),
    ('SproutTower_1F', 'SPROUT_TOWER_1F', 'SPROUT_TOWER'),
    ('SproutTower_2F', 'SPROUT_TOWER_2F', 'SPROUT_TOWER'),
    ('SproutTower_3F', 'SPROUT_TOWER_3F', 'SPROUT_TOWER'),
)
EXTERIORS = {'NewBarkTown', 'Route29', 'CherrygroveCity', 'Route30', 'Route31', 'VioletCity'}


def constant(name: str) -> str:
    # Match mapjson's CamelCase -> SNAKE_CASE, including floor suffixes.
    return re.sub(r'([a-z])([A-Z])', r'\1_\2', name).upper()


def map_id(name: str) -> str:
    return 'MAP_JOHTO_' + constant(name)


# Semantic tile IDs are resolved to render metatiles with these Emerald MB_* values.
# Both door and stair tiles dispatch a step warp and land in place. Emerald's
# non-animated door behavior forces a south step even into a solid wall.
BEHAVIORS = (0, 2, 3, 0x10, 0x15, 0x21, 8, 0, 0x61, 0x61, 0x38, 0x39, 0x3B, 0)
# 0 ground, 1 grass, 2 long grass, 3 river, 4 sea, 5 sand, 6 cave,
# 7 solid, 8 door, 9 ladder, 10/11/12 ledges E/W/S, 13 Horizon pier.
DS_TERRAIN = {0: 0, 2: 1, 3: 2, 8: 6, 0x10: 3, 0x15: 4, 0x21: 5,
              0x38: 10, 0x39: 11, 0x3B: 12, 0x60: 8, 0x61: 9,
              0x69: 8, 0x6A: 9, 0x6B: 9, 0x6D: 8}


CENTER_NURSE = (8, 11)
CENTER_PC = (12, 10)
CENTER_COUNTER = (8, 12)
CENTER_RESPAWN = (8, 13)
MB_COUNTER = 0x80


def interior_behavior(name, point, semantic):
    if name.endswith('_PokemonCenter_1F') and point == CENTER_COUNTER:
        if semantic != 7:
            raise ValueError(f"Expected a solid nurse counter in {name}")
        return MB_COUNTER
    return BEHAVIORS[semantic]


def project_terrain(attribute: int) -> int:
    behavior = attribute & 255
    blocked = bool(attribute & 0x8000)
    # Emerald overrides solid ledge collision only in the allowed jump direction.
    tile = DS_TERRAIN.get(behavior, 7 if behavior else 0)
    if blocked and tile not in (8, 9, 10, 11, 12):
        tile = 7
    collision = 1 if tile in (7, 10, 11, 12) else 0
    elevation = 1 if tile in (3, 4) else 3
    return tile | (collision << 10) | (elevation << 12)


def choose(value, time: str):
    while isinstance(value, dict) and "min" not in value:
        value = value['SOULSILVER'] if 'SOULSILVER' in value else value[time]
    return value


def encounter_table(entry: dict, allowed: set[str], time: str) -> dict:
    """Project normal SS slots; retain levels, reject unsupported species, use GBA rod weights."""
    result = {}
    for source, target in (('land', 'land_mons'), ('surf', 'water_mons'), ('rock_smash', 'rock_smash_mons')):
        table = entry[source]
        if not table['rate']:
            continue
        mons = []
        for mon in table['mons']:
            species = choose(mon['species'], time)
            level = choose(mon['level'], time)
            low, high = (level['min'], level['max']) if isinstance(level, dict) else (level, level)
            if species not in allowed or not 1 <= low <= high <= 100:
                raise ValueError(f'Unsupported encounter: {species} {low}-{high}')
            mons.append({'species': species, 'min_level': low, 'max_level': high})
        result[target] = {'encounter_rate': table['rate'], 'mons': mons}
    # DS uses five slots per rod; Emerald uses 2/3/5. Fixed source-slot projection
    # preserves common/rare endpoints without mixing rod level ranges.
    fishing = []
    for rod, indices in (('old_rod', (0, 4)), ('good_rod', (0, 2, 4)), ('super_rod', (0, 1, 2, 3, 4))):
        table = entry['fishing'][rod]
        if table['rate']:
            for i in indices:
                mon = table['mons'][i]
                species, level = choose(mon['species'], time), mon['level']
                if species not in allowed or not 1 <= level['min'] <= level['max'] <= 100:
                    raise ValueError(f'Unsupported fishing encounter: {species}')
                fishing.append({'species': species, 'min_level': level['min'], 'max_level': level['max']})
    if fishing:
        if len(fishing) != 10:
            raise ValueError('Partial rod tables cannot be projected')
        result['fishing_mons'] = {'encounter_rate': 25, 'mons': fishing}
    return result
