"""Frozen M5.5d audit coordinates; no source artwork is used."""

from .m3 import write_json
from .sinnoh_polish_m5 import read


def convert(tree):
    findings = {}
    for finding, name, positions in POKEMON_ACTORS:
        path = tree / "data/maps" / ("Sinnoh_" + name) / "map.json"
        data = read(path)
        replaced = []
        for x, y, species in positions:
            matches = [(index, event) for index, event in enumerate(data["object_events"], 1)
                       if (event["x"], event["y"]) == (x, y)]
            if len(matches) != 1 or matches[0][1]["graphics_id"] != "OBJ_EVENT_GFX_MAN_1":
                raise ValueError(f"{finding}: expected one generic actor at {(x, y)}")
            local_id, event = matches[0]
            event["graphics_id"] = f"OBJ_EVENT_GFX_SPECIES({species})"
            replaced.append(dict(local_id=local_id, **event))
        write_json(path, data)
        findings[finding] = dict(map=name, category="Pokémon rendered as a human", actors=replaced)
    return findings

POKEMON_ACTORS = (
    ('SIN-P1-001', 'ACUITY_CAVERN', ((14, 10, 'UXIE'),)),
    ('SIN-P1-039', 'HEARTHOME_CITY_POKEMON_FAN_CLUB', ((9, 5, 'PSYDUCK'), (7, 13, 'BUNEARY'), (3, 11, 'CLEFAIRY'))),
    ('SIN-P1-045', 'LAKE_VALOR_DRAINED', ((17, 15, 'MAGIKARP'), (27, 36, 'MAGIKARP'), (12, 13, 'MAGIKARP'), (13, 11, 'MAGIKARP'), (11, 12, 'MAGIKARP'), (19, 34, 'MAGIKARP'), (38, 44, 'MAGIKARP'), (44, 33, 'MAGIKARP'), (12, 11, 'MAGIKARP'))),
    ('SIN-P1-070', 'ROUTE_210_SOUTH', ((17, 43, 'PSYDUCK'), (17, 41, 'PSYDUCK'))),
    ('SIN-P1-071', 'ROUTE_222_WEST_HOUSE', ((8, 5, 'PIKACHU'), (2, 7, 'PIKACHU'), (1, 4, 'PIKACHU'), (7, 7, 'PIKACHU'), (7, 5, 'PIKACHU'))),
    ('SIN-P1-077', 'SPEAR_PILLAR_DISTORTED', ((31, 28, 'MESPRIT'),)),
    ('SIN-P1-091', 'VALLEY_WINDWORKS_OUTSIDE', ((17, 20, 'DRIFLOON'),)),
    ('SIN-P1-093', 'VALOR_CAVERN', ((16, 14, 'AZELF'),)),
    ('SIN-P1-103', 'VERITY_CAVERN', ((12, 13, 'MESPRIT'),)),
    ('SIN-P2-019', 'CELESTIC_TOWN_SOUTHWEST_HOUSE', ((2, 5, 'HAPPINY'),)),
    ('SIN-P2-023', 'CYCLE_SHOP', ((2, 10, 'CLEFAIRY'),)),
    ('SIN-P2-038', 'FLOAROMA_TOWN_MIDDLE_HOUSE', ((3, 3, 'CLEFAIRY'),)),
    ('SIN-P2-061', 'HEARTHOME_CITY_NORTHEAST_HOUSE_1F', ((4, 11, 'PIKACHU'),)),
    ('SIN-P2-071', 'HEARTHOME_CITY_SOUTHEAST_HOUSE_1F', ((20, 7, 'SHROOMISH'),)),
    ('SIN-P2-075', 'HEARTHOME_CITY_SOUTHEAST_HOUSE_2F', ((10, 7, 'CLEFAIRY'),)),
    ('SIN-P2-083', 'JUBILIFE_CITY_SOUTHWEST_HOUSE_1F', ((9, 6, 'PIKACHU'),)),
    ('SIN-P2-087', 'JUBILIFE_CITY_SOUTH_HOUSE_1F', ((11, 7, 'PACHIRISU'),)),
    ('SIN-P2-096', 'LAKE_VERITY_LOW_WATER', ((48, 51, 'STARLY'),)),
    ('SIN-P2-112', 'OREBURGH_CITY_NORTHWEST_HOUSE_2F', ((11, 8, 'PSYDUCK'),)),
    ('SIN-P2-119', 'OREBURGH_CITY_WEST_HOUSE', ((8, 6, 'PIKACHU'),)),
    ('SIN-P2-123', 'OREBURGH_MINE_B2F', ((12, 28, 'MACHOP'), (20, 15, 'MACHOP'), (27, 15, 'MACHOP'))),
    ('SIN-P2-125', 'PASTORIA_CITY', ((21, 40, 'CLEFAIRY'),)),
    ('SIN-P2-130', 'PASTORIA_CITY_NORTHEAST_HOUSE', ((3, 3, 'PACHIRISU'),)),
    ('SIN-P2-133', 'PASTORIA_CITY_NORTH_HOUSE', ((4, 4, 'PSYDUCK'),)),
    ('SIN-P2-147', 'POKETCH_CO_2F', ((3, 10, 'CLEFAIRY'), (4, 11, 'PACHIRISU'))),
    ('SIN-P2-156', 'ROUTE_208_GATE_TO_HEARTHOME_CITY', ((4, 6, 'CLEFAIRY'),)),
    ('SIN-P2-180', 'ROUTE_218', ((8, 19, 'CLEFAIRY'), (9, 20, 'PIKACHU'), (7, 20, 'PIKACHU'))),
    ('SIN-P2-199', 'SOLACEON_TOWN', ((5, 19, 'BUNEARY'), (8, 12, 'BUNEARY'), (9, 15, 'PACHIRISU'))),
    ('SIN-P2-219', 'TEAM_GALACTIC_ETERNA_BUILDING_4F', ((15, 5, 'BUNEARY'),)),
    ('SIN-P2-233', 'VEILSTONE_CITY_NORTHWEST_HOUSE', ((3, 5, 'BUNEARY'),)),
    ('SIN-P2-238', 'VEILSTONE_CITY_SOUTHWEST_HOUSE', ((7, 6, 'PACHIRISU'),)),
)
