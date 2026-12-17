"""Dress staged Sinnoh layouts for M5 while retaining the M4 runtime IDs."""

from collections import Counter, defaultdict
from functools import cache, cached_property
import json

from .johto_polish_m5 import Bank, palette_match, words, write_words
from .m55e_convergence_m5 import (
    CARDINAL, clipped_canopies, edge_mask, incomplete_canopies, shrub, snow_shrub, stone_edge,
)
from .native_assembly import GENERAL_ANIMATION_RANGES, NativeLayout, _tile_variants, replace_metatile_id
from .tilesets import BLANK_PALETTE, BLANK_TILE, TILES_PER_BANK

MASK = 0x3FF
COLLISION = 0xC00
COVERED = 0x1000
PUDDLE = 0x16
LADDER = 0x61
OUTDOOR_DOOR = 0x60
SOUTH_ARROW = 0x65

# One entry per finding in docs/gba-m5-5-sinnoh-kanto-audit.md. Coordinates
# omitted from the audit's short display come from the full warp lists.
PROTOTYPE_STRIPS = (
    ("SIN-P0-003", "CANALAVE_CITY_GYM"),
    ("SIN-P0-006", "DISTORTION_WORLD_1F"),
    ("SIN-P0-007", "DISTORTION_WORLD_B1F"),
    ("SIN-P0-008", "DISTORTION_WORLD_B2F"),
    ("SIN-P0-009", "DISTORTION_WORLD_B3F"),
    ("SIN-P0-010", "DISTORTION_WORLD_B4F"),
    ("SIN-P0-011", "DISTORTION_WORLD_B5F"),
    ("SIN-P0-012", "DISTORTION_WORLD_B6F"),
    ("SIN-P0-013", "DISTORTION_WORLD_B7F"),
    ("SIN-P0-014", "DISTORTION_WORLD_GIRATINA_ROOM"),
    ("SIN-P0-017", "ETERNA_CITY_GYM"),
    ("SIN-P0-025", "HEARTHOME_CITY_GYM_ENTRANCE_ROOM"),
    ("SIN-P0-027", "HEARTHOME_CITY_GYM_LEADER_ROOM"),
    ("SIN-P0-029", "HEARTHOME_CITY_GYM_TRAINER_ROOM_1"),
    ("SIN-P0-031", "HEARTHOME_CITY_GYM_TRAINER_ROOM_2"),
    ("SIN-P0-047", "OREBURGH_CITY_GYM"),
    ("SIN-P0-051", "PASTORIA_CITY_GYM"),
    ("SIN-P0-104", "SNOWPOINT_CITY_GYM"),
    ("SIN-P0-113", "SUNYSHORE_CITY_GYM_ROOM_1"),
    ("SIN-P0-115", "SUNYSHORE_CITY_GYM_ROOM_2"),
    ("SIN-P0-117", "SUNYSHORE_CITY_GYM_ROOM_3"),
    ("SIN-P0-126", "VEILSTONE_CITY_GYM"),
)

UNMARKED_PORTALS = (
    ("SIN-P0-001", "CANALAVE_CITY", ((21, 36), (5, 14), (22, 44), (7, 44), (21, 28), (6, 36))),
    ("SIN-P0-002", "CANALAVE_CITY_GYM", ((12, 22),)),
    ("SIN-P0-004", "CELESTIC_TOWN", ((25, 3), (6, 26), (15, 9))),
    ("SIN-P0-015", "ETERNA_CITY", ((21, 36), (39, 25), (28, 9), (16, 57), (17, 57), (22, 18))),
    ("SIN-P0-016", "ETERNA_CITY_GYM", ((12, 22),)),
    ("SIN-P0-019", "ETERNA_FOREST", ((64, 8),)),
    ("SIN-P0-020", "FLOAROMA_TOWN", ((24, 49), (20, 43), (24, 58), (11, 46))),
    ("SIN-P0-022", "FUEGO_IRONWORKS_OUTSIDE", ((9, 11), (8, 11), (10, 11))),
    ("SIN-P0-023", "HEARTHOME_CITY", ((40, 38), (6, 54), (10, 57), (11, 57), (57, 55), (6, 55), (57, 54))),
    ("SIN-P0-024", "HEARTHOME_CITY_GYM_ENTRANCE_ROOM", ((4, 3), (12, 3), (10, 3), (12, 22), (16, 3))),
    ("SIN-P0-026", "HEARTHOME_CITY_GYM_LEADER_ROOM", ((12, 22), (7, 3))),
    ("SIN-P0-028", "HEARTHOME_CITY_GYM_TRAINER_ROOM_1", ((12, 22), (6, 3), (10, 3), (13, 3))),
    ("SIN-P0-030", "HEARTHOME_CITY_GYM_TRAINER_ROOM_2", ((12, 22), (12, 3), (10, 3), (13, 3), (16, 3), (19, 3))),
    ("SIN-P0-033", "JUBILIFE_CITY", ((36, 15), (51, 30))),
    ("SIN-P0-035", "LAKE_ACUITY", ((32, 32),)),
    ("SIN-P0-036", "LAKE_VALOR", ((32, 32),)),
    ("SIN-P0-038", "LAKE_VALOR_DRAINED", ((32, 32),)),
    ("SIN-P0-041", "LAKE_VERITY", ((32, 32),)),
    ("SIN-P0-043", "MT_CORONET_OUTSIDE_NORTH", ((42, 40), (13, 19), (45, 28))),
    ("SIN-P0-044", "MT_CORONET_OUTSIDE_SOUTH", ((12, 35), (11, 17), (39, 18))),
    ("SIN-P0-045", "OREBURGH_CITY", ((17, 20), (37, 16), (49, 11), (2, 13), (44, 59), (45, 59), (46, 59), (47, 59), (48, 59))),
    ("SIN-P0-046", "OREBURGH_CITY_GYM", ((12, 22),)),
    ("SIN-P0-048", "PASTORIA_CITY", ((25, 44), (24, 24), (35, 35), (48, 19), (34, 9), (35, 9))),
    ("SIN-P0-050", "PASTORIA_CITY_GYM", ((12, 22),)),
    ("SIN-P0-052", "POKEMON_LEAGUE", ((19, 53), (21, 38), (18, 53), (20, 53), (21, 37), (21, 39))),
    ("SIN-P0-054", "POKEMON_LEAGUE_ELEVATOR_TO_AARON_ROOM", ((4, 2), (4, 15))),
    ("SIN-P0-055", "POKEMON_LEAGUE_ELEVATOR_TO_BERTHA_ROOM", ((4, 2), (4, 15))),
    ("SIN-P0-056", "POKEMON_LEAGUE_ELEVATOR_TO_CHAMPION_ROOM", ((4, 2), (4, 23))),
    ("SIN-P0-057", "POKEMON_LEAGUE_ELEVATOR_TO_FLINT_ROOM", ((4, 2), (4, 15))),
    ("SIN-P0-058", "POKEMON_LEAGUE_ELEVATOR_TO_LUCIAN_ROOM", ((4, 2), (4, 15))),
    ("SIN-P0-060", "ROUTE_203", ((54, 13),)),
    ("SIN-P0-062", "ROUTE_204_NORTH", ((20, 26),)),
    ("SIN-P0-064", "ROUTE_204_SOUTH", ((11, 1),)),
    ("SIN-P0-067", "ROUTE_205_SOUTH", ((22, 18),)),
    ("SIN-P0-069", "ROUTE_206", ((14, 112), (15, 112), (14, 105), (15, 105), (16, 0), (17, 0), (12, 105), (13, 105), (16, 105), (17, 105), (13, 112), (16, 112), (11, 35), (22, 31))),
    ("SIN-P0-071", "ROUTE_207", ((53, 8), (60, 13))),
    ("SIN-P0-073", "ROUTE_208", ((57, 12), (8, 20))),
    ("SIN-P0-076", "ROUTE_210_NORTH", ((84, 4),)),
    ("SIN-P0-078", "ROUTE_211_EAST", ((3, 15),)),
    ("SIN-P0-080", "ROUTE_211_WEST", ((28, 20),)),
    ("SIN-P0-081", "ROUTE_212_NORTH", ((22, 36),)),
    ("SIN-P0-083", "ROUTE_212_SOUTH", ((69, 14),)),
    ("SIN-P0-086", "ROUTE_213", ((6, 12), (6, 13), (23, 34), (66, 18), (66, 13), (69, 10))),
    ("SIN-P0-088", "ROUTE_214", ((14, 5), (15, 5))),
    ("SIN-P0-090", "ROUTE_216", ((87, 19), (15, 14))),
    ("SIN-P0-091", "ROUTE_217", ((5, 55), (28, 29))),
    ("SIN-P0-093", "ROUTE_218", ((6, 18), (6, 19), (57, 22), (57, 23))),
    ("SIN-P0-099", "ROUTE_222", ((89, 22), (89, 23), (65, 16), (59, 16))),
    ("SIN-P0-101", "SNOWPOINT_CITY", ((1, 16), (27, 16))),
    ("SIN-P0-103", "SNOWPOINT_CITY_GYM", ((12, 22),)),
    ("SIN-P0-105", "SOLACEON_TOWN", ((9, 5), (35, 8), (27, 16), (21, 6), (37, 16), (27, 25), (51, 15))),
    ("SIN-P0-108", "SPEAR_PILLAR", ((31, 53),)),
    ("SIN-P0-109", "SPEAR_PILLAR_DISTORTED", ((31, 53), (32, 32))),
    ("SIN-P0-110", "SUNYSHORE_CITY", ((17, 26), (13, 32), (21, 32), (18, 26))),
    ("SIN-P0-112", "SUNYSHORE_CITY_GYM_ROOM_1", ((12, 22), (12, 3))),
    ("SIN-P0-114", "SUNYSHORE_CITY_GYM_ROOM_2", ((12, 22), (12, 3))),
    ("SIN-P0-116", "SUNYSHORE_CITY_GYM_ROOM_3", ((12, 22),)),
    ("SIN-P0-119", "TROPHY_GARDEN", ((14, 25), (15, 25))),
    ("SIN-P0-120", "TWINLEAF_TOWN", ((20, 11), (10, 21))),
    ("SIN-P0-122", "VALOR_LAKEFRONT", ((34, 54), (18, 55))),
    ("SIN-P0-124", "VEILSTONE_CITY", ((6, 22), (6, 23), (18, 47), (24, 47), (39, 26), (45, 26), (46, 62), (47, 62), (45, 13))),
    ("SIN-P0-125", "VEILSTONE_CITY_GYM", ((12, 22),)),
)

SOLID_GROUND = (
    ("SIN-P0-018", "ETERNA_FOREST", ((4, 56),)),
    ("SIN-P0-021", "FUEGO_IRONWORKS_OUTSIDE", ((26, 17),)),
    ("SIN-P0-037", "LAKE_VALOR_DRAINED", ((38, 51),)),
    ("SIN-P0-059", "ROUTE_203", ((35, 8),)),
    ("SIN-P0-061", "ROUTE_204_NORTH", ((9, 5),)),
    ("SIN-P0-063", "ROUTE_204_SOUTH", ((2, 14),)),
    ("SIN-P0-065", "ROUTE_205_NORTH", ((8, 4),)),
    ("SIN-P0-066", "ROUTE_205_SOUTH", ((14, 32),)),
    ("SIN-P0-068", "ROUTE_206", ((4, 54),)),
    ("SIN-P0-070", "ROUTE_207", ((2, 9),)),
    ("SIN-P0-072", "ROUTE_208", ((41, 15),)),
    ("SIN-P0-074", "ROUTE_209", ((43, 21),)),
    ("SIN-P0-075", "ROUTE_210_NORTH", ((2, 13),)),
    ("SIN-P0-077", "ROUTE_211_EAST", ((12, 18),)),
    ("SIN-P0-079", "ROUTE_211_WEST", ((2, 6),)),
    ("SIN-P0-082", "ROUTE_212_SOUTH", ((76, 24),)),
    ("SIN-P0-085", "ROUTE_213", ((48, 26), (22, 31))),
    ("SIN-P0-087", "ROUTE_214", ((12, 75),)),
    ("SIN-P0-089", "ROUTE_215", ((27, 9),)),
    ("SIN-P0-096", "ROUTE_221", ((34, 5),)),
    ("SIN-P0-098", "ROUTE_222", ((3, 4),)),
    ("SIN-P0-118", "TROPHY_GARDEN", ((10, 7),)),
    ("SIN-P0-121", "VALLEY_WINDWORKS_OUTSIDE", ((4, 17),)),
)

PERIMETERS = (
    ("SIN-P0-005", "CELESTIC_TOWN", ((19, 0), (16, 31))),
    ("SIN-P0-032", "IRON_ISLAND", ((4, 31), (0, 16))),
    ("SIN-P0-034", "JUBILIFE_CITY", ((0, 27),)),
    ("SIN-P0-039", "LAKE_VALOR_DRAINED", ((36, 0), (0, 25))),
    ("SIN-P0-053", "POKEMON_LEAGUE", ((0, 24),)),
    ("SIN-P0-092", "ROUTE_217", ((0, 64), (31, 64))),
    ("SIN-P0-094", "ROUTE_219", ((0, 16), (31, 16))),
    ("SIN-P0-095", "ROUTE_220", ((32, 0), (23, 31), (0, 15))),
    ("SIN-P0-097", "ROUTE_221", ((27, 31),)),
    ("SIN-P0-100", "ROUTE_223", ((0, 64), (31, 61))),
    ("SIN-P0-102", "SNOWPOINT_CITY", ((16, 63),)),
    ("SIN-P0-106", "SOLACEON_TOWN", ((32, 0), (36, 31), (0, 16))),
    ("SIN-P0-111", "SUNYSHORE_CITY", ((32, 63), (63, 32))),
)

PUDDLE_PATCHES = (
    ("SIN-P0-040", "LAKE_VALOR_DRAINED", ((13, 12),)),
    ("SIN-P0-042", "LAKE_VERITY_LOW_WATER", ((17, 28),)),
    ("SIN-P0-049", "PASTORIA_CITY", ((14, 52),)),
    ("SIN-P0-084", "ROUTE_212_SOUTH", ((19, 16),)),
    ("SIN-P0-107", "SOLACEON_TOWN", ((3, 16),)),
    ("SIN-P0-123", "VALOR_LAKEFRONT", ((27, 29),)),
)

TELEPORT_PADS = (
    ("SIN-P1-024", "GALACTIC_HQ_1F", ((52, 21), (41, 3), (39, 3), (32, 3), (36, 8), (1, 8), (41, 14))),
    ("SIN-P1-026", "GALACTIC_HQ_2F", ((1, 3), (17, 5), (1, 14), (45, 12), (52, 6), (29, 13), (52, 12), (18, 20), (1, 22), (45, 22))),
    ("SIN-P1-028", "GALACTIC_HQ_3F", ((6, 14), (15, 13), (17, 11), (52, 12), (19, 11), (32, 22))),
    ("SIN-P1-030", "GALACTIC_HQ_4F", ((22, 3), (21, 17), (8, 3))),
    ("SIN-P1-035", "GALACTIC_HQ_HALL", ((24, 6), (1, 12), (17, 3))),
    ("SIN-P1-037", "GALACTIC_HQ_LABORATORY", ((1, 11),)),
)

EXIT_MATS = (
    ("SIN-P2-003", "CAFE", ((5, 8),)),
    ("SIN-P2-005", "CANALAVE_CITY_EAST_HOUSE", ((4, 8),)),
    ("SIN-P2-007", "CANALAVE_CITY_SAILOR_ELDRITCH_HOUSE", ((4, 8),)),
    ("SIN-P2-009", "CANALAVE_CITY_SOUTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-011", "CANALAVE_CITY_WEST_HOUSE", ((4, 8),)),
    ("SIN-P2-012", "CANALAVE_LIBRARY_1F", ((11, 11),)),
    ("SIN-P2-014", "CELESTIC_TOWN_NORTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-016", "CELESTIC_TOWN_NORTHWEST_HOUSE", ((4, 8),)),
    ("SIN-P2-018", "CELESTIC_TOWN_NORTH_HOUSE", ((5, 8),)),
    ("SIN-P2-021", "CELESTIC_TOWN_SOUTHWEST_HOUSE", ((4, 8),)),
    ("SIN-P2-022", "CONTEST_HALL_LOBBY", ((16, 13),)),
    ("SIN-P2-024", "CYCLE_SHOP", ((7, 11),)),
    ("SIN-P2-026", "ETERNA_CITY_CONDOMINIUMS_1F", ((11, 12),)),
    ("SIN-P2-030", "ETERNA_CITY_EAST_HOUSE", ((4, 8),)),
    ("SIN-P2-032", "ETERNA_CITY_HERB_SHOP", ((4, 8),)),
    ("SIN-P2-034", "ETERNA_CITY_SOUTH_HOUSE", ((4, 8),)),
    ("SIN-P2-036", "ETERNA_CITY_UNDERGROUND_MAN_HOUSE", ((4, 8),)),
    ("SIN-P2-040", "FLOAROMA_TOWN_MIDDLE_HOUSE", ((4, 8),)),
    ("SIN-P2-042", "FLOAROMA_TOWN_SOUTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-043", "FLOWER_SHOP", ((8, 11),)),
    ("SIN-P2-045", "FOOTSTEP_HOUSE", ((4, 8),)),
    ("SIN-P2-046", "FOREIGN_BUILDING", ((8, 20),)),
    ("SIN-P2-047", "FUEGO_IRONWORKS_BUILDING", ((26, 26),)),
    ("SIN-P2-048", "GALACTIC_HQ_1F", ((8, 22), (29, 22), (42, 22))),
    ("SIN-P2-050", "GRAND_LAKE_ROUTE_213_EAST_HOUSE", ((6, 8),)),
    ("SIN-P2-052", "GRAND_LAKE_ROUTE_213_LOBBY", ((8, 11),)),
    ("SIN-P2-054", "GRAND_LAKE_ROUTE_213_NORTHEAST_HOUSE", ((6, 8),)),
    ("SIN-P2-056", "GRAND_LAKE_ROUTE_213_NORTHWEST_HOUSE", ((6, 8),)),
    ("SIN-P2-058", "GRAND_LAKE_VALOR_LAKEFRONT_EAST_HOUSE", ((6, 8),)),
    ("SIN-P2-060", "GRAND_LAKE_VALOR_LAKEFRONT_WEST_HOUSE", ((6, 8),)),
    ("SIN-P2-064", "HEARTHOME_CITY_NORTHEAST_HOUSE_1F", ((10, 12),)),
    ("SIN-P2-068", "HEARTHOME_CITY_NORTHWEST_HOUSE", ((5, 8),)),
    ("SIN-P2-070", "HEARTHOME_CITY_POKEMON_FAN_CLUB", ((6, 17),)),
    ("SIN-P2-074", "HEARTHOME_CITY_SOUTHEAST_HOUSE_1F", ((10, 12),)),
    ("SIN-P2-079", "IRON_ISLAND_HOUSE", ((4, 8),)),
    ("SIN-P2-081", "JUBILIFE_CITY_CONDOMINIUMS_1F", ((11, 12),)),
    ("SIN-P2-085", "JUBILIFE_CITY_SOUTHWEST_HOUSE_1F", ((11, 12),)),
    ("SIN-P2-089", "JUBILIFE_CITY_SOUTH_HOUSE_1F", ((11, 12),)),
    ("SIN-P2-092", "JUBILIFE_TV_1F", ((9, 18),)),
    ("SIN-P2-097", "MINING_MUSEUM", ((5, 13),)),
    ("SIN-P2-098", "OLD_CHATEAU", ((9, 15),)),
    ("SIN-P2-106", "OREBURGH_CITY_EAST_HOUSE_1F", ((11, 12),)),
    ("SIN-P2-109", "OREBURGH_CITY_MIDDLE_HOUSE", ((4, 8),)),
    ("SIN-P2-111", "OREBURGH_CITY_NORTHWEST_HOUSE_1F", ((11, 12),)),
    ("SIN-P2-115", "OREBURGH_CITY_NORTH_HOUSE_1F", ((11, 12),)),
    ("SIN-P2-118", "OREBURGH_CITY_SOUTH_HOUSE", ((4, 8),)),
    ("SIN-P2-121", "OREBURGH_CITY_WEST_HOUSE", ((4, 8),)),
    ("SIN-P2-127", "PASTORIA_CITY_EAST_HOUSE", ((4, 8),)),
    ("SIN-P2-129", "PASTORIA_CITY_MIDDLE_HOUSE", ((4, 8),)),
    ("SIN-P2-132", "PASTORIA_CITY_NORTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-135", "PASTORIA_CITY_NORTH_HOUSE", ((4, 8),)),
    ("SIN-P2-137", "PASTORIA_CITY_OBSERVATORY_GATE_1F", ((5, 11),)),
    ("SIN-P2-140", "PASTORIA_CITY_SOUTHWEST_HOUSE", ((4, 8),)),
    ("SIN-P2-141", "POKEMON_DAY_CARE", ((9, 11),)),
    ("SIN-P2-143", "POKEMON_MANSION", ((33, 16),)),
    ("SIN-P2-146", "POKETCH_CO_1F", ((3, 12), (16, 12))),
    ("SIN-P2-149", "RESTAURANT", ((9, 12),)),
    ("SIN-P2-152", "ROUTE_205_HOUSE", ((4, 8),)),
    ("SIN-P2-159", "ROUTE_208_HOUSE", ((4, 8),)),
    ("SIN-P2-162", "ROUTE_209_LOST_TOWER_1F", ((7, 14),)),
    ("SIN-P2-164", "ROUTE_210_GRANDMA_WILMA_HOUSE", ((4, 8),)),
    ("SIN-P2-168", "ROUTE_212_HOUSE", ((4, 8),)),
    ("SIN-P2-175", "ROUTE_216_HOUSE", ((4, 8),)),
    ("SIN-P2-177", "ROUTE_217_NORTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-179", "ROUTE_217_WEST_HOUSE", ((4, 8),)),
    ("SIN-P2-184", "ROUTE_221_HOUSE", ((4, 8),)),
    ("SIN-P2-186", "ROUTE_222_EAST_HOUSE", ((4, 8),)),
    ("SIN-P2-189", "ROUTE_222_WEST_HOUSE", ((4, 8),)),
    ("SIN-P2-191", "SANDGEM_TOWN_COUNTERPART_HOUSE_1F", ((6, 10),)),
    ("SIN-P2-194", "SANDGEM_TOWN_HOUSE", ((4, 8),)),
    ("SIN-P2-196", "SNOWPOINT_CITY_EAST_HOUSE", ((4, 8),)),
    ("SIN-P2-198", "SNOWPOINT_CITY_WEST_HOUSE", ((4, 8),)),
    ("SIN-P2-201", "SOLACEON_TOWN_EAST_HOUSE", ((4, 8),)),
    ("SIN-P2-203", "SOLACEON_TOWN_NORTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-205", "SOLACEON_TOWN_NORTH_HOUSE", ((4, 8),)),
    ("SIN-P2-207", "SOLACEON_TOWN_POKEMON_NEWS_PRESS", ((4, 8),)),
    ("SIN-P2-209", "SUNYSHORE_CITY_EAST_HOUSE", ((4, 8),)),
    ("SIN-P2-211", "SUNYSHORE_CITY_NORTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-213", "SUNYSHORE_CITY_NORTHWEST_HOUSE", ((4, 8),)),
    ("SIN-P2-215", "SUNYSHORE_CITY_WEST_HOUSE", ((4, 8),)),
    ("SIN-P2-217", "SUNYSHORE_MARKET", ((5, 12),)),
    ("SIN-P2-218", "TEAM_GALACTIC_ETERNA_BUILDING_1F", ((11, 15),)),
    ("SIN-P2-220", "TRAINERS_SCHOOL", ((7, 11),)),
    ("SIN-P2-222", "TWINLEAF_TOWN_NORTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-228", "TWINLEAF_TOWN_SOUTHWEST_HOUSE", ((4, 8),)),
    ("SIN-P2-229", "VALLEY_WINDWORKS_BUILDING", ((12, 16),)),
    ("SIN-P2-230", "VEILSTONE_CITY_GALACTIC_WAREHOUSE", ((8, 11),)),
    ("SIN-P2-232", "VEILSTONE_CITY_NORTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-235", "VEILSTONE_CITY_NORTHWEST_HOUSE", ((4, 8),)),
    ("SIN-P2-237", "VEILSTONE_CITY_SOUTHEAST_HOUSE", ((4, 8),)),
    ("SIN-P2-240", "VEILSTONE_CITY_SOUTHWEST_HOUSE", ((4, 8),)),
    ("SIN-P2-242", "VEILSTONE_STORE_1F", ((10, 12),)),
)

ELEVATOR_DOORS = (
    ("SIN-P2-063", "HEARTHOME_CITY_NORTHEAST_HOUSE_1F", ((18, 2),)),
    ("SIN-P2-066", "HEARTHOME_CITY_NORTHEAST_HOUSE_2F", ((18, 2),)),
    ("SIN-P2-073", "HEARTHOME_CITY_SOUTHEAST_HOUSE_1F", ((18, 2),)),
    ("SIN-P2-077", "HEARTHOME_CITY_SOUTHEAST_HOUSE_2F", ((18, 2),)),
    ("SIN-P2-091", "JUBILIFE_TV_1F", ((18, 3),)),
    ("SIN-P2-093", "JUBILIFE_TV_2F", ((18, 2),)),
    ("SIN-P2-094", "JUBILIFE_TV_3F", ((18, 2),)),
    ("SIN-P2-095", "JUBILIFE_TV_4F", ((18, 2),)),
    ("SIN-P2-241", "VEILSTONE_STORE_1F", ((15, 2),)),
    ("SIN-P2-243", "VEILSTONE_STORE_2F", ((15, 2),)),
    ("SIN-P2-244", "VEILSTONE_STORE_3F", ((15, 2),)),
    ("SIN-P2-245", "VEILSTONE_STORE_4F", ((15, 2),)),
    ("SIN-P2-246", "VEILSTONE_STORE_5F", ((15, 2),)),
    ("SIN-P2-247", "VEILSTONE_STORE_B1F", ((14, 2),)),
    ("SIN-P2-248", "VISTA_LIGHTHOUSE", ((6, 9),)),
)


# These native Emerald courses have the same indices throughout Sinnoh's
# outdoor primary banks. The snowy pair uses its own secondary tree graphics.
FOREST = (0x0F, 0x10, 0x12, 0x13)
SNOW_FOREST = (0x200, 0x201, 0x202, 0x203)
OCEAN = (0x02,) * 4
WATER = frozenset((*range(0x0A), 0x0D, 0x0E))
SHINGLE = (116, 121, 145)
INK = (41, 47, 68)
STEEL = (124, 149, 173)
SILVER = (201, 221, 227)
CYAN = (84, 232, 230)
CREAM = (246, 232, 182)
AMBER = (220, 174, 89)
TIMBER = (133, 77, 65)
RUSSET = (170, 66, 64)
RUST = (101, 54, 59)
PLUM = (91, 67, 117)
ACCENTS = ((0, 0, 0), INK, SHINGLE, STEEL, SILVER, CYAN, CREAM, AMBER,
           TIMBER, RUSSET, RUST, PLUM, (142, 183, 197), (103, 180, 118),
           (170, 139, 195), (222, 245, 249))

NEIGHBORS = ((0, -1), (-1, 0), (1, 0), (0, 1))


class StagedMap:
    def __init__(self, tree, entry, events, row, primary, secondary):
        self.entry = entry
        self.id = events["id"]
        self.header = row["header"]
        self.theme = row["theme"]
        self.outside = row["outside"]
        self.width, self.height = entry["width"], entry["height"]
        self.path = tree / entry["blockdata_filepath"]
        self.border_path = tree / entry["border_filepath"]
        self.original = words(self.path)
        self.blocks = list(self.original)
        self.border = words(self.border_path)
        self.warps = {(w["x"], w["y"]): w for w in events["warp_events"]}
        self.occupied = {(e["x"], e["y"]) for key in ("object_events", "bg_events", "coord_events")
                         for e in events[key]} | self.warps.keys()
        self.connections = events["connections"] or []
        self.events = events
        self.new_solids = set()
        self.prototype_length = 0
        self.primary, self.art = primary, secondary
        if len(self.blocks) != self.width * self.height or len(self.border) != 4:
            raise ValueError(f"{self.header}: unexpected staged layout size")
        if len(self.warps) != len(events["warp_events"]):
            raise ValueError(f"{self.header}: competing warp coordinates")

    def index(self, point):
        x, y = point
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError(f"{self.header}: point {point} is outside the layout")
        return y * self.width + x

    def inside(self, point):
        x, y = point
        return 0 <= x < self.width and 0 <= y < self.height

    def block(self, point):
        return self.blocks[self.index(point)]

    def attribute(self, number):
        bank = self.art.bank if number >= TILES_PER_BANK else self.primary
        return bank.attributes[number % TILES_PER_BANK]

    def put(self, point, number):
        index = self.index(point)
        self.blocks[index] = replace_metatile_id(self.blocks[index], number)

    def supports_fixture(self, point):
        return self.inside(point) and point not in self.occupied and self.block(point) & COLLISION

    @cached_property
    def tree_footprints(self):
        if not self.outside:
            return ()
        patterns = (FOREST, SNOW_FOREST) if self.theme == "Snow" else (FOREST,)
        offsets = ((0, 0), (1, 0), (0, 1), (1, 1))
        trees = []
        for y in range(self.height - 1):
            for x in range(self.width - 1):
                points = tuple((x + dx, y + dy) for dx, dy in offsets)
                if tuple(self.original[self.index(point)] & MASK for point in points) in patterns:
                    trees.append(frozenset(points))
        return tuple(trees)

    def picture(self, point, image):
        attr = self.attribute(self.block(point) & MASK)
        self.put(point, self.art.picture(image, attr))


class PrimaryOverflow:
    """Share spare primary tile slots without changing any existing reference."""

    def __init__(self, primaries, users):
        self.banks = tuple(dict.fromkeys(primaries))
        used = {ref & MASK for bank in users for cell in bank.cells for ref in cell}
        used.update(i for span in GENERAL_ANIMATION_RANGES
                    for i in range(span.first_tile, span.first_tile + span.tile_count))
        self.free = iter(i for i in range(1, TILES_PER_BANK) if i not in used
                         and all(bank.tiles[i] == BLANK_TILE for bank in self.banks))
        self.pixels = {}

    def reserve(self, bits):
        slot = next(self.free, None)
        if slot is None:
            raise ValueError("M5 shared primary artwork budget exhausted")
        for bank in self.banks:
            bank.tiles[slot] = bits
            bank.dirty = True
        return slot

    def tile(self, bits):
        if bits not in self.pixels:
            slot = self.reserve(bits)
            for variant, hflip, vflip in _tile_variants(bits):
                self.pixels.setdefault(variant, slot | hflip << 10 | vflip << 11)
        return self.pixels[bits]


class SecondaryArt:
    """Append art to a generated bank without moving any existing metatile or tile."""

    def __init__(self, bank, primaries, overflow=None):
        self.bank = bank
        self.overflow = overflow
        self.primaries = primaries
        self.cells = {(refs, attr): i + TILES_PER_BANK
                      for i, (refs, attr) in enumerate(zip(bank.cells, bank.attributes))}
        self.pixels = {}
        for i, tile in enumerate(bank.tiles):
            if tile != BLANK_TILE:
                self.index_tile(tile, i + TILES_PER_BANK)
        used = {ref & MASK for refs in bank.cells for ref in refs}
        self.free = iter(i for i, tile in enumerate(bank.tiles)
                         if tile == BLANK_TILE and i + TILES_PER_BANK not in used)
        # Native FRLG-adapted banks retain all sixteen palette files. Emerald
        # loads only 0..5 from the primary and 6..12 from the secondary bank.
        self.palettes = {i: palette for i, palette in bank.palettes.items() if 6 <= i < 13}
        # Primary palettes can only be used when they are identical for every
        # layout sharing this bank. Secondary cells may share existing colors.
        common = primaries[0].palettes
        self.palettes.update({i: palette for i, palette in common.items() if i < 6
                              if all(primary.palettes[i] == palette for primary in primaries)})
        self.palettes = {i: p for i, p in self.palettes.items() if p != BLANK_PALETTE}
        used = {ref >> 12 for source in (bank, *primaries) for cell in source.cells for ref in cell}
        self.accent_slot = next((i for i in sorted(bank.palettes) if 6 <= i < 13
                                 and bank.palettes[i] == BLANK_PALETTE and i not in used), None)
        self.spare_palettes = tuple(i for i in range(6, 13) if i in bank.palettes
                                    and i not in used and i != self.accent_slot
                                    and bank.palettes[i] == BLANK_PALETTE)
        self.generated_palettes = {}
        if self.accent_slot is not None:
            self.palettes[self.accent_slot] = ACCENTS

    def add_palette(self, colors):
        slot = next((i for i in self.spare_palettes if i not in self.generated_palettes), None)
        if slot is None:
            raise ValueError(f"{self.bank.source}: no spare Sinnoh palette slot")
        self.palettes[slot] = self.bank.palettes[slot] = tuple(colors)
        self.generated_palettes[slot] = self.palettes[slot]

    def index_tile(self, pixels, slot):
        for variant, hflip, vflip in _tile_variants(pixels):
            self.pixels.setdefault(variant, slot | (hflip << 10) | (vflip << 11))

    @cache
    def tile(self, pixels):
        if not any(pixel[3] for pixel in pixels):
            return 0
        palette, bits = palette_match(pixels, self.palettes)
        if bits not in self.pixels:
            i = next(self.free, None)
            if i is None:
                if self.overflow is None:
                    raise ValueError(f"{self.bank.source}: Sinnoh polish tile budget exhausted")
                self.pixels[bits] = self.overflow.tile(bits)
            else:
                self.bank.tiles[i] = bits
                self.index_tile(bits, i + TILES_PER_BANK)
        if palette == self.accent_slot:
            self.bank.palettes[palette] = ACCENTS
        return self.pixels[bits] | (palette << 12)

    @cache
    def encode(self, pixels, attribute):
        refs = tuple(self.tile(tuple(pixels[(y + vy) * 16 + x + vx]
                                    for vy in range(8) for vx in range(8)))
                     for x, y in ((0, 0), (8, 0), (0, 8), (8, 8))) + (0,) * 4
        return self.metatile(refs, (attribute & 0xFFF) | COVERED)

    def metatile(self, refs, attribute):
        key = refs, attribute
        if key not in self.cells:
            i = len(self.bank.cells)
            if i >= TILES_PER_BANK:
                raise ValueError(f"{self.bank.source}: Sinnoh polish metatile budget exhausted")
            self.cells[key] = i + TILES_PER_BANK
            self.bank.cells.append(refs)
            self.bank.attributes.append(key[1])
            self.bank.dirty = True
        return self.cells[key]

    def picture(self, image, attribute):
        return self.encode(tuple(image.getdata()), attribute)

    def save(self):
        self.bank.save()
        if self.accent_slot is not None and self.bank.palettes[self.accent_slot] == ACCENTS:
            self.generated_palettes[self.accent_slot] = ACCENTS
        for slot, pixels in self.generated_palettes.items():
            colors = (" ".join(map(str, color)) for color in pixels)
            palette = self.bank.source.parent / "palettes" / f"{slot:02}.pal"
            palette.write_bytes(("\r\n".join(("JASC-PAL", "0100", "16", *colors)) + "\r\n").encode("ascii"))


class Artwork:
    def __init__(self):
        from PIL import Image, ImageDraw

        self.image = Image
        self.draw = ImageDraw.Draw

    @cache
    def render(self, primary, secondary, number):
        image = self.image.new("RGBA", (16, 16))
        bank = secondary if number >= TILES_PER_BANK else primary
        for i, ref in enumerate(bank.cells[number % TILES_PER_BANK]):
            tile, palette = ref & MASK, ref >> 12
            bits = (secondary if tile >= TILES_PER_BANK else primary).tiles[tile % TILES_PER_BANK]
            colors = (secondary if palette >= 6 else primary).palettes[palette]
            for y in range(8):
                for x in range(8):
                    ink = bits[(7 - y if ref & 0x800 else y) * 8 + (7 - x if ref & 0x400 else x)]
                    if ink:
                        image.putpixel((x + i % 2 * 8, y + i % 4 // 2 * 8), (*colors[ink], 255))
        return image

    def ground(self, map_, point):
        """Use the existing approach's floor, skipping other warp cells."""
        x, y = point
        for dx, dy in ((0, 1), (0, -1), (-1, 0), (1, 0)):
            p = x + dx, y + dy
            if (map_.inside(p) and p not in map_.warps and not map_.block(p) & COLLISION
                    and map_.block(p) >> 12 == map_.block(point) >> 12):
                return self.render(map_.primary, map_.art.bank, map_.block(p) & MASK).copy()
        return self.render(map_.primary, map_.art.bank, map_.block(point) & MASK).copy()

    def fixture(self, map_, point, kind, *, end=(True, True)):
        image = self.ground(map_, point)
        d = self.draw(image)
        if kind in ("pad", "rift"):
            cyan, shade = (CYAN, STEEL) if kind == "pad" else ((203, 143, 240), PLUM)
            d.polygon(((2, 4), (5, 2), (10, 2), (13, 4), (15, 9), (12, 13), (3, 13), (0, 9)), INK)
            d.polygon(((2, 5), (5, 3), (10, 3), (13, 5), (13, 9), (10, 11), (5, 11), (2, 9)), shade)
            d.polygon(((4, 5), (11, 5), (13, 7), (11, 9), (4, 9), (2, 7)), cyan)
            d.polygon(((6, 6), (9, 6), (11, 7), (9, 8), (6, 8), (4, 7)), SILVER)
            d.point(((3, 11), (12, 11)), cyan)
        elif kind == "mat":
            d.rounded_rectangle((0, 4, 15, 14), radius=2, fill=RUST, outline=INK)
            d.rectangle((2, 6, 13, 12), fill=RUSSET, outline=AMBER)
            d.line((4, 11, 11, 11), fill=RUST)
            d.polygon(((5, 8), (10, 8), (7, 10)), CREAM)
        elif kind == "stair":
            d.polygon(((3, 1), (12, 1), (15, 14), (0, 14)), INK)
            for y, start in ((3, 4), (6, 3), (9, 2), (12, 1)):
                d.line((start, y, 15 - start, y), fill=SILVER)
                d.line((start, y + 1, 15 - start, y + 1), fill=STEEL)
        elif kind == "lift":
            d.rectangle((1, 0, 14, 14), fill=INK)
            d.rectangle((2, 0, 13, 10), fill=STEEL)
            d.rectangle((3, 1, 7, 9), fill=SILVER)
            d.rectangle((9, 1, 12, 9), fill=SHINGLE)
            d.line((8, 1, 8, 10), fill=INK)
            d.line((2, 11, 13, 11), fill=SILVER, width=2)
            d.point((14, 5), CYAN)
        elif kind == "lift_sill":
            d.rectangle((0, 7, 15, 12), fill=INK)
            d.line((0, 7, 15, 7), fill=SILVER, width=2)
            d.line((2, 10, 13, 10), fill=STEEL)
            d.point(((2, 8), (13, 8)), CYAN)
        elif kind == "gate_sill":
            d.rectangle((0, 3, 15, 6), fill=INK)
            d.line((0, 3, 15, 3), fill=STEEL)
            d.line((0, 5, 15, 5), fill=SILVER)
            d.rectangle((0, 11, 15, 13), fill=SHINGLE)
            d.line((0, 11, 15, 11), fill=CREAM)
            for edge, x in zip(end, (1, 14)):
                if edge:
                    d.rectangle((x - 1, 4, x + 1, 12), fill=SHINGLE, outline=INK)
                    d.line((x, 5, x, 10), fill=SILVER)
        else:
            raise ValueError(f"Unknown Sinnoh warp artwork {kind}")
        return image

    def lintel(self, map_, point, lift):
        image = self.render(map_.primary, map_.art.bank, map_.block(point) & MASK).copy()
        d = self.draw(image)
        d.rectangle((1, 8, 14, 15), fill=INK)
        d.rectangle((2, 9, 13, 12), fill=STEEL)
        d.line((2, 12, 13, 12), fill=SILVER)
        if lift:
            d.rectangle((5, 7, 10, 10), fill=INK)
            d.point(((7, 8), (8, 8)), CYAN)
        return image

    def rock(self, ground, *, reef=False):
        image = ground.copy()
        d = self.draw(image)
        if reef:
            d.line((0, 12, 15, 12), fill=(137, 183, 221))
            d.line((1, 14, 5, 14), fill=(196, 224, 240))
            d.line((10, 14, 14, 14), fill=(196, 224, 240))
        bottom = 11 if reef else 13
        d.polygon(((1, bottom - 2), (2, 6), (5, 3), (10, 3), (13, 6), (15, bottom - 1),
                   (13, bottom), (4, bottom)), INK if reef else (67, 66, 62))
        d.polygon(((2, bottom - 2), (4, 6), (6, 4), (10, 4), (12, 6), (12, bottom - 2),
                   (7, bottom - 1)), SHINGLE if reef else (121, 109, 91))
        d.polygon(((3, 8), (5, 5), (9, 4), (12, 6), (9, 8), (6, 7)), STEEL if reef else (182, 164, 125))
        d.line((5, 6, 8, 5), fill=SILVER if reef else (219, 204, 153))
        return image

    @cache
    def puddle(self, ground, edges, snow=False):
        # Extend only towards neighboring puddle cells. The blue pool therefore
        # reads as a single shallow surface at an arbitrarily shaped shoreline.
        image = self.image.frombytes("RGBA", (16, 16), ground)
        d = self.draw(image)
        north, west, east, south = edges[:4]
        left, top, right, bottom = (0 if west else 2, 0 if north else 3,
                                    15 if east else 13, 15 if south else 13)
        rim = (96, 129, 158) if snow else (153, 143, 100)
        water = (104, 162, 194) if snow else (131, 175, 198)
        d.rounded_rectangle((left, top, right, bottom), radius=3, fill=rim)
        d.rounded_rectangle((left + 1, top + 1, right - 1, bottom - 1), radius=2, fill=water)
        if north:
            d.rectangle((left + 1, 0, right - 1, 3), fill=water)
        if south:
            d.rectangle((left + 1, 12, right - 1, 15), fill=water)
        if west:
            d.rectangle((0, top + 1, 3, bottom - 1), fill=water)
        if east:
            d.rectangle((12, top + 1, 15, bottom - 1), fill=water)
        for corner, (x, y) in zip(edges[4:], ((0, 0), (13, 0), (0, 13), (13, 13))):
            if corner:
                d.rectangle((x, y, x + 2, y + 2), fill=water)
        if not north or not west:
            d.line((max(2, left + 2), top + 2, min(right - 2, 8), top + 2), fill=SILVER)
        if not south or not east:
            d.line((9, bottom - 3, min(right - 1, 13), bottom - 3), fill=STEEL)
        return image

    def frontage(self, width, height, doors, style):
        """Draw a low roof, lit frontage, and recessed entries in one assembly."""
        image = self.image.new("RGBA", (width, height))
        d = self.draw(image)
        metal = style in ("studio", "works", "galactic", "gatehouse")
        roof = {"studio": STEEL, "works": SHINGLE, "galactic": PLUM, "mart": STEEL,
                "snow": SILVER, "civic": TIMBER, "gatehouse": (96, 142, 131)}.get(style, RUSSET)
        wall = (170, 182, 191) if metal else (222, 211, 171)
        eaves = max(6, height - 23)
        trim = 3 if style != "studio" else 7
        d.rectangle((1, eaves, width - 2, height - 2), fill=INK)
        d.rectangle((3, eaves + 2, width - 4, height - 4), fill=wall)
        for y in range(eaves + 7, height - 4, 5):
            d.line((4, y, width - 5, y), fill=STEEL if metal else AMBER)
        left = 2 if width > 16 else 1
        d.polygon(((left, eaves), (trim, 2), (width - 1 - trim, 2),
                   (width - 1 - left, eaves), (width - 1 - left, eaves + 3),
                   (left, eaves + 3)), INK)
        d.polygon(((left + 1, eaves - 1), (trim + 1, 3), (width - 2 - trim, 3),
                   (width - 2 - left, eaves - 1)), roof)
        for x in range(trim + 3, width - trim, 5):
            d.line((x, 4, x, eaves - 2), fill=SHINGLE if metal else TIMBER)
        d.line((left + 2, eaves, width - 3 - left, eaves), fill=SILVER if metal else CREAM)

        for x in range(8, width - 4, 16):
            if all(abs(x - door) >= 13 for door in doors) and height >= 32:
                d.rectangle((x - 4, height - 15, x + 3, height - 7), fill=INK)
                d.rectangle((x - 3, height - 14, x + 2, height - 8), fill=STEEL)
                d.line((x - 3, height - 13, x + 2, height - 13), fill=SILVER)
                d.line((x, height - 14, x, height - 8), fill=SHINGLE)
        if style == "gatehouse":
            start, end = doors[0] - 6, doors[-1] + 5
            d.rectangle((start, height - 15, end, height - 3), fill=INK)
            d.line((start, height - 13, end, height - 13), fill=STEEL, width=2)
            d.line((start, height - 5, end, height - 5), fill=SHINGLE)
            d.line((start, height - 3, end, height - 3), fill=SILVER, width=2)
            doors = ()
        for x in doors:
            d.rectangle((x - 6, height - 15, x + 5, height - 2), fill=INK)
            d.rectangle((x - 5, height - 14, x + 4, height - 4), fill=STEEL if metal else TIMBER)
            d.rectangle((x - 4, height - 13, x + 3, height - 4), fill=INK)
            d.line((x - 3, height - 12, x + 2, height - 12), fill=SHINGLE)
            d.point((x + 2, height - 7), CREAM)
            d.line((x - 6, height - 3, x + 5, height - 3), fill=SILVER)
            d.line((x - 7, height - 2, x + 6, height - 2), fill=STEEL)

        if style == "studio" and width >= 32 and height >= 48:
            center = width // 2
            d.line((center - 10, 9, center, 18, center + 10, 9), fill=INK, width=2)
            d.point(((center - 10, 9), (center + 10, 9)), SILVER)
            d.rectangle((center - 11, height - 30, center + 10, height - 22), fill=INK, outline=STEEL)
            # Bold 3×5 TV lettering on the entrance marquee.
            y = height - 28
            d.line((center - 5, y, center - 1, y), fill=CREAM)
            d.line((center - 3, y, center - 3, y + 4), fill=CREAM)
            d.line((center + 1, y, center + 2, y + 4, center + 3, y + 4, center + 5, y), fill=CREAM)
        return image

    def cavern(self, width, height, first, last, snow):
        image = self.image.new("RGBA", (width, height))
        d = self.draw(image)
        tall = height >= 32
        shadow = (57, 55, 69) if snow else (76, 57, 59)
        dark = (29, 34, 51) if snow else (36, 27, 38)
        rock = (119, 147, 161) if snow else (149, 115, 93)
        ledge = (202, 222, 224) if snow else (198, 155, 110)
        top = 2 if tall else 1
        base = height - 2
        d.polygon(((1, base - 4), (3, top + 8 if tall else 5), (max(4, first - 2), top),
                   (min(width - 5, last + 2), top), (width - 4, top + 7 if tall else 5),
                   (width - 2, base - 4), (width - 5, base), (4, base)), shadow)
        d.polygon(((3, base - 5), (5, top + 9 if tall else 6), (first, top + 2),
                   (last, top + 2), (width - 6, top + 8 if tall else 6),
                   (width - 4, base - 4), (width - 7, base - 1), (5, base - 1)), rock)
        d.line((5, top + 7 if tall else 5, first, top + 2, last, top + 2,
                width - 6, top + 7 if tall else 5), fill=ledge, width=2)
        d.line((5, base - 6, 8, base - 8), fill=shadow)
        d.line((width - 8, base - 8, width - 5, base - 6), fill=shadow)
        neck = base - (12 if tall else 7)
        left, right = max(2, first - 5), min(width - 3, last + 5)
        d.polygon(((left, base), (left, neck + 4), (left + 3, neck),
                   (right - 3, neck), (right, neck + 4), (right, base)), dark)
        d.line((left + 1, base, right - 1, base), fill=ledge)
        return image


def read(path):
    return json.loads(path.read_text())


def load_maps(tree):
    registry = read(tree / "m4-sinnoh-runtime-budget.json")["maps"]
    groups = read(tree / "data/maps/map_groups.json")
    entries = {entry["id"]: entry for entry in read(tree / "data/layouts/layouts.json")["layouts"]}
    paths, banks, paired = {}, {}, defaultdict(list)
    metadata = []
    for key, row in registry.items():
        group, index = divmod(row["packed_id"], 256)
        name = groups[groups["group_order"][group]][index]
        events = read(tree / "data/maps" / name / "map.json")
        entry = entries[events["layout"]]
        primary, secondary = (entry[f"{role}_tileset"] for role in ("primary", "secondary"))
        if primary not in paths or secondary not in paths:
            native = NativeLayout.read(tree, entry["id"])
            paths.update({primary: native.primary.source, secondary: native.secondary.source})
        for symbol in (primary, secondary):
            if symbol not in banks:
                banks[symbol] = Bank(paths[symbol])
        if banks[primary] not in paired[secondary]:
            paired[secondary].append(banks[primary])
        if events["id"] != key:
            raise ValueError(f"{name}: staged Sinnoh map order changed")
        metadata.append((entry, events, row, primary, secondary))
    overflow = PrimaryOverflow([bank for ps in paired.values() for bank in ps], banks.values())
    art = {symbol: SecondaryArt(banks[symbol], primaries, overflow) for symbol, primaries in paired.items()}
    maps = {row["header"]: StagedMap(tree, entry, events, row, banks[primary], art[secondary])
            for entry, events, row, primary, secondary in metadata}
    if len(maps) != 355 or sum(len(m.warps) for m in maps.values()) != 830:
        raise ValueError("The Sinnoh polish ledger requires 355 staged maps and 830 warps")
    return maps, banks, art


def clean_prototypes(map_):
    distortion = map_.theme == "Distortion"
    length = 6 if distortion else 16
    if not distortion and not map_.theme.startswith("Gym"):
        raise ValueError(f"{map_.header}: unexpected puzzle tileset")
    wall = map_.block((length, 0)) & MASK
    if (map_.width <= length or any(
            not block & COLLISION or block & MASK != wall
            for block in map_.blocks[length:map_.width] + map_.blocks[map_.width:2 * map_.width])):
        raise ValueError(f"{map_.header}: prototype strip is no longer beside a continuous wall")
    map_.prototype_length = length
    for x in range(length):
        point = x, 0
        if not map_.supports_fixture(point):
            raise ValueError(f"{map_.header}: prototype strip overlaps a playable cell")
        map_.put(point, wall)
    return length


def warp_style(map_, point, dest):
    x, y = point
    if map_.theme.startswith("Gym"):
        return "mat" if y == 22 else "gym_door"
    if map_.theme == "Elevator":
        return "lift" if y == 2 else "lift_sill"
    if map_.header.startswith("SPEAR_PILLAR"):
        return "rift" if dest == "DISTORTION_WORLD_1F" else "stair"
    if "GATE_TO" in dest or "CYCLING_ROAD" in dest or "OBSERVATORY_GATE" in dest or map_.header == "TROPHY_GARDEN":
        return "gate"
    if any(part in dest for part in ("CAVE", "CAVERN", "CORONET", "RUINS", "RAVAGED_PATH",
                                      "OREBURGH_GATE", "OREBURGH_MINE", "VICTORY_ROAD")):
        return "cave"
    if dest == "JUBILIFE_TV_1F":
        return "studio"
    if dest == "GALACTIC_HQ_1F":
        return "galactic"
    if dest == "FUEGO_IRONWORKS_BUILDING":
        return "works"
    if dest.endswith("_MART"):
        return "mart"
    if map_.theme == "Snow":
        return "snow"
    if any(part in dest for part in ("MUSEUM", "LIBRARY", "SCHOOL", "CHATEAU", "MANSION", "MARKET", "LOBBY")):
        return "civic"
    return "house"


def portal_runs(points, warp_styles):
    """Build continuous thresholds for contiguous warps with the same destination."""
    remaining = set(points)
    for first in points:
        if first not in remaining:
            continue
        remaining.remove(first)
        run = [first]
        pending = [first]
        while pending:
            x, y = pending.pop()
            for dx, dy in NEIGHBORS:
                point = x + dx, y + dy
                if point in remaining and warp_styles[point] == warp_styles[first]:
                    remaining.remove(point)
                    run.append(point)
                    pending.append(point)
        yield sorted(run, key=lambda p: (p[1], p[0])), warp_styles[first][0]


def frontage_cells(map_, points, style, east):
    along, edge = (1, 0) if east else (0, 1)
    first, last = min(p[along] for p in points), max(p[along] for p in points)
    front = points[0][edge]
    depth_limit = 3 if style in ("studio", "works", "galactic") else 2 if style != "cave" else 1
    flanks = 2 if style == "studio" else 1

    def rectangle(left, right, depth):
        return tuple(tuple((front + d, pos) if east else (pos, front - d)
                           for pos in range(first - left, last + right + 1))
                     for d in range(depth, -1, -1))

    # One extra flank cell may close a 2×2 canopy at the edge of a facade.
    # A shorter facade is preferable when the full footprint cannot fit.
    candidates = ((left, right, depth) for left in range(flanks + 2)
                  for right in range(flanks + 2) for depth in range(depth_limit + 1))
    for left, right, depth in sorted(candidates, reverse=True, key=lambda span: (
            (last - first + 1 + min(span[0], flanks) + min(span[1], flanks)) * (span[2] + 1),
            -sum(flank > flanks for flank in span[:2]), -abs(span[0] - span[1]))):
        rows = rectangle(left, right, depth)
        used = {point for row in rows for point in row}
        if any(point not in points and not map_.supports_fixture(point) for point in used):
            continue
        if all(tree.isdisjoint(used) or tree <= used for tree in map_.tree_footprints):
            return rows, [(pos - first + left) * 16 + 8 for pos in range(first, last + 1)]
    raise ValueError(f"{map_.header}: no safe frontage for {points}")


def decorate_frontage(map_, art, points, style, *, east=False):
    rows, doors = frontage_cells(map_, points, style, east)
    width, height = len(rows[0]) * 16, len(rows) * 16
    if style == "cave":
        exterior = art.cavern(width, height, doors[0], doors[-1], map_.theme in ("Snow", "Summit"))
    else:
        exterior = art.frontage(width, height, doors, style)
    ground = art.ground(map_, points[0])
    for y, row in enumerate(rows):
        for x, point in enumerate(row):
            bx, by = x * 16, y * 16
            front = exterior.crop((bx, by, bx + 16, by + 16))
            if front.getbbox():
                if east:
                    front = front.transpose(art.image.Transpose.ROTATE_270)
                tile = ground.copy()
                tile.alpha_composite(front)
                map_.picture(point, tile)
    return len(points)


def decorate_run(map_, art, points, style):
    horizontal = all(y == points[0][1] for _, y in points)
    if style in ("studio", "works", "galactic", "mart", "snow", "civic", "house", "cave"):
        if horizontal:
            return decorate_frontage(map_, art, points, style)
        if (style == "cave" and all(x == points[0][0] for x, _ in points)
                and len({map_.warps[point]["dest_warp_id"] for point in points}) == 1
                and all(map_.supports_fixture((x + 1, y)) for x, y in points)):
            return decorate_frontage(map_, art, points, style, east=True)
        return sum(decorate_frontage(map_, art, (point,), style) for point in points)

    for i, point in enumerate(points):
        x, y = point
        if i == 0 and style == "gate" and horizontal and all(
                map_.supports_fixture((px, y - 1)) for px, _ in points):
            return decorate_frontage(map_, art, points, "gatehouse")
        if style in ("lift", "gym_door"):
            cap = x, y - 1
            if map_.supports_fixture(cap) and all(cap not in tree for tree in map_.tree_footprints):
                map_.picture(cap, art.lintel(map_, cap, style == "lift"))
        if style == "gym_door":
            picture = art.frontage(16, 16, [8], "civic")
            floor = art.ground(map_, point)
            floor.alpha_composite(picture)
            map_.picture(point, floor)
        else:
            kind = "gate_sill" if style == "gate" else style
            rotated = style == "gate" and not horizontal
            ends = (i == 0, i == len(points) - 1)
            image = art.fixture(map_, point, kind, end=ends[::-1] if rotated else ends)
            if rotated:
                image = image.transpose(art.image.Transpose.ROTATE_90)
            map_.picture(point, image)
    return len(points)


def decorate_warps(map_, art, points, style=None):
    styles = {}
    for point in points:
        if point not in map_.warps or map_.block(point) & COLLISION:
            raise ValueError(f"{map_.header}: expected an open warp at {point}")
        behavior = map_.attribute(map_.block(point) & MASK) & 0xFF
        if behavior not in (OUTDOOR_DOOR, LADDER, SOUTH_ARROW):
            raise ValueError(f"{map_.header}: unexpected warp behavior {behavior:#x} at {point}")
        dest = map_.warps[point]["dest_map"].removeprefix("MAP_SINNOH_")
        styles[point] = (style or warp_style(map_, point, dest), dest)
    return sum(decorate_run(map_, art, run, kind) for run, kind in portal_runs(points, styles))


def dress_solids(map_, art, points):
    original = {map_.original[map_.index(point)] & MASK for point in points}
    if any(not map_.block(point) & COLLISION or point in map_.occupied for point in points):
        raise ValueError(f"{map_.header}: expected a solid tile with no event")
    count = 0
    # The same converted grass/cliff placeholder can appear on other blocked
    # cells in the audited map. Leave every open instance as its original ground.
    for index, block in enumerate(map_.original):
        number = block & MASK
        if block & COLLISION and number in original:
            y, x = divmod(index, map_.width)
            point = x, y
            if not map_.supports_fixture(point) or map_.block(point) != block:
                continue
            adjacent_floor = any(map_.inside((x + dx, y + dy))
                                 and not map_.original[map_.index((x + dx, y + dy))] & COLLISION
                                 for dx, dy in NEIGHBORS)
            if point not in points and not adjacent_floor:
                continue
            ground = 0x11 if number == 0x11 else 0x14
            image = art.render(map_.primary, map_.art.bank, ground)
            map_.picture(point, art.rock(image))
            count += 1
    return count


def dress_puddles(map_, art, points):
    wet = {divmod(i, map_.width)[::-1] for i, block in enumerate(map_.original)
           if not block & COLLISION and map_.attribute(block & MASK) & 0xFF == PUDDLE}
    if not set(points) <= wet:
        raise ValueError(f"{map_.header}: expected walkable puddles at {points}")
    # Reuse the surrounding ground's native pixels even in the middle of
    # a large patch. Solid source PUDDLE cells can occur in cliff or tree walls.
    snow = map_.theme == "Snow"
    dry = 0x44 if snow else 0x2F if map_.theme == "City" else 0x14
    ground = art.render(map_.primary, map_.art.bank, dry).tobytes()
    for x, y in sorted(wet):
        edges = tuple((x + dx, y + dy) in wet for dx, dy in NEIGHBORS)
        north, west, east, south = edges
        corners = (north and west and (x - 1, y - 1) in wet,
                   north and east and (x + 1, y - 1) in wet,
                   south and west and (x - 1, y + 1) in wet,
                   south and east and (x + 1, y + 1) in wet)
        map_.picture((x, y), art.puddle(ground, edges + corners, snow))
    return len(wet)


def border_pattern(map_, ocean):
    if ocean:
        return OCEAN
    if map_.theme == "Snow":
        return SNOW_FOREST
    return FOREST


def border_samples(map_, axis, high):
    """Return one sample per cell along an edge, from the edge inwards."""
    length = map_.width if axis == 1 else map_.height
    depth = map_.height if axis == 1 else map_.width
    for along in range(length):
        edge = depth - 1 if high else 0
        points = [(along, edge) if axis == 1 else (edge, along)]
        for step in (1, 2):
            pos = edge + (-step if high else step)
            points.append((along, pos) if axis == 1 else (pos, along))
        yield points


def border_sea(map_, samples):
    if map_.header == "ROUTE_217":
        return False
    for p in samples:
        word = map_.original[map_.index(p)]
        if (word & MASK) in WATER:
            return True
        if not word & COLLISION:
            return False
    return map_.header in ("IRON_ISLAND", "ROUTE_220", "ROUTE_223") and (
        map_.original[map_.index(samples[0])] & MASK) == 0x16


def shoreline_courses(map_, samples, sea, axis):
    """Continue the beach between whole tree pairs and the open-water course."""
    course = {}
    for index, ocean in enumerate(sea):
        if not ocean:
            continue
        for land, next_water, shore in ((index - 1, index + 1, 0x01 if axis == 1 else 0x00),
                                        (index + 1, index - 1, 0x03 if axis == 1 else 0x04)):
            if not (0 <= land < len(sea) and not sea[land]):
                continue
            if (0 <= next_water < len(sea) and sea[next_water]
                    and any(map_.original[map_.index(point)] & MASK == shore
                            for point in samples[next_water][1:])):
                course[index] = 0x14
                course[next_water] = shore
            else:
                course[index] = shore
    return course


def build_border(map_, art, points):
    """Choose matching off-map courses and make sealed strips visibly solid."""
    if map_.width % 2 or map_.height % 2:
        raise ValueError(f"{map_.header}: tree borders require even map dimensions")
    for point in points:
        x, y = point
        if x not in (0, map_.width - 1) and y not in (0, map_.height - 1):
            raise ValueError(f"{map_.header}: border sample {point} is interior")

    # Four native alternating fallback cells followed by north/south, west/east
    # edge courses. Out-of-map corners continue both tree parities in C.
    default = border_pattern(map_, map_.header in ("IRON_ISLAND", "ROUTE_220", "ROUTE_223"))
    border = [0x3400 | cell for cell in default]
    count = 0
    replaced = set()
    for axis, high in ((1, False), (1, True), (0, False), (0, True)):
        samples = list(border_samples(map_, axis, high))
        sea = [border_sea(map_, p) for p in samples]
        # Keep each forest block two cells wide along the edge; the margin
        # never starts with only one half of a native two-column canopy.
        for along in range(0, len(sea), 2):
            sea[along:along + 2] = [sea[along] or sea[along + 1]] * 2
        shore = (shoreline_courses(map_, samples, sea, axis)
                 if map_.header in ("ROUTE_219", "ROUTE_221") else {})
        for along, (sample, ocean) in enumerate(zip(samples, sea)):
            pattern = border_pattern(map_, ocean)
            pair = (along & 1, (along & 1) + 2) if axis == 1 else ((along & 1) * 2, (along & 1) * 2 + 1)
            border.extend(0x3400 | shore.get(along, pattern[i]) for i in pair)
            point = sample[0]
            number = map_.block(point) & MASK
            # The M4 excluded neighbors are marked with cliff faces even
            # across open ocean or snow. Dress those sealed cells only.
            if number in (0x16, 0x20E) and map_.supports_fixture(point) and point not in replaced:
                floor = shore.get(along, 0x02 if ocean else 0x44 if map_.theme == "Snow" else 0x14)
                image = art.render(map_.primary, map_.art.bank, floor)
                map_.picture(point, art.rock(image, reef=floor == 0x02))
                replaced.add(point)
                count += 1
    map_.border = tuple(border)
    return count


def install_border_rendering(tree, layout_ids):
    path = tree / "src/fieldmap.c"
    body = path.read_text()
    anchor = "u32 MapGridGetMetatileIdAt(s32 x, s32 y)\n"
    johto_fallback = "return GetJohtoCoastalBorder(x, y, GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK);"
    plain_fallback = "return GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK;"
    if body.count(anchor) != 1:
        raise ValueError("Sinnoh border hook no longer matches fieldmap.c")
    if body.count(johto_fallback) == 1:
        fallback = johto_fallback
        replacement = (
            "return GetSinnohPolishedBorder(x, y,\n"
            "                                       GetJohtoCoastalBorder(x, y, GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK));"
        )
    elif body.count(plain_fallback) == 1:
        fallback = plain_fallback
        replacement = (
            "#ifdef HORIZON_M5_WORLD\n"
            "        return GetSinnohPolishedBorder(x, y, GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK);\n"
            "#else\n"
            "        return GetBorderBlockAt(x, y) & MAPGRID_METATILE_ID_MASK;\n"
            "#endif"
        )
    else:
        raise ValueError("Sinnoh border hook no longer matches fieldmap.c")
    cases = "".join(f"    case {layout_id}:\n" for layout_id in sorted(layout_ids))
    hook = """#ifdef HORIZON_M5_WORLD
static u16 GetSinnohPolishedBorder(s32 x, s32 y, u16 fallback)
{
    const struct MapLayout *layout = gMapHeader.mapLayout;
    const u16 *courses = layout->border + 4;
    s32 width = layout->width;
    s32 height = layout->height;

    switch (gMapHeader.mapLayoutId)
    {
""" + cases + """        break;
    default:
        return fallback;
    }

    x -= MAP_OFFSET;
    y -= MAP_OFFSET;
    if (y < 0 || y >= height)
    {
        // Keep the correct half of each tree, even when sampling a corner.
        s32 column = min(max(x, 0), width - 1);
        column = (column & ~1) | (x & 1);
        return courses[2 * ((y < 0 ? 0 : width) + column) + (y & 1)] & MAPGRID_METATILE_ID_MASK;
    }
    else
    {
        return courses[2 * (2 * width + (x < 0 ? 0 : height) + y) + (x & 1)] & MAPGRID_METATILE_ID_MASK;
    }
}
#endif

"""
    path.write_text(body.replace(anchor, hook + anchor).replace(fallback, replacement))


def cave_jump_image(surface, draw, side):
    """The bright cap sits on the approach side of a one-way rock face."""
    ridge = surface.copy()
    d = draw(ridge)
    d.polygon(((0, 0), (15, 0), (15, 7), (12, 8), (9, 7), (5, 9), (0, 8)),
              fill='#63433a')
    d.polygon(((0, 0), (15, 0), (15, 3), (10, 4), (7, 3), (4, 5), (0, 4)),
              fill='#a77957')
    d.line((0, 1, 4, 2, 8, 1, 11, 2, 15, 1), fill='#e7c68b')
    d.line((3, 5, 3, 7), fill='#49363a')
    d.line((12, 4, 12, 6), fill='#49363a')
    return ridge.rotate(-90 * side)


def cave_stairway(map_, art, points):
    """Draw shared stone treads across the full width of a cave warp run."""
    horizontal = points[0][1] == points[-1][1]
    approaches = (0, 2) if horizontal else (1, 3)

    def open_approaches(side):
        dx, dy = CARDINAL[side]
        steps = [(x + dx, y + dy) for x, y in points]
        return sum(map_.inside(p) and p not in map_.warps and not map_.block(p) & COLLISION
                   for p in steps)

    side = max(reversed(approaches), key=open_approaches)
    width = 16 * len(points)
    image = art.image.new('RGBA', (width, 16))
    d = art.draw(image)
    d.polygon(((6, 0), (width - 7, 0), (width - 1, 15), (0, 15)), fill='#51363a')
    d.polygon(((8, 1), (width - 9, 1), (width - 4, 15), (3, 15)), fill='#352b33')
    for y, inset in ((3, 8), (6, 7), (9, 6), (12, 5)):
        d.rectangle((inset, y, width - inset - 1, y + 2), fill='#9a7660')
        d.line((inset, y, width - inset - 1, y), fill='#d9b786')
        d.line((inset, y + 2, width - inset - 1, y + 2), fill='#63433a')
    d.line((6, 0, 0, 15), fill='#d1a575', width=2)
    d.line((width - 7, 0, width - 1, 15), fill='#d1a575', width=2)
    d.line((2, 15, width - 3, 15), fill='#594039')
    image = image.rotate((side - 2) * -90, expand=True)
    for i, point in enumerate(points):
        x, y = (16 * i, 0) if horizontal else (0, 16 * i)
        floor = art.ground(map_, point)
        floor.alpha_composite(image.crop((x, y, x + 16, y + 16)))
        map_.picture(point, floor)


def merge_cave_ladders(map_, art):
    ladders = {p: ('stair', w['dest_map']) for p, w in map_.warps.items()
               if map_.block(p) & MASK == 0x202 and not map_.block(p) & COLLISION
               and map_.attribute(0x202) & 0xFF == LADDER}
    runs = 0
    for points, _ in portal_runs(sorted(ladders), ladders):
        if 2 <= len(points) <= 3 and any(len(set(axis)) == 1 for axis in zip(*points)):
            cave_stairway(map_, art, points)
            runs += 1
    return runs


def converge_terrain(maps, art):
    from .sinnoh_interiors_m5 import chateau_scenery

    counts = Counter()

    @cache
    def hedge(primary, secondary):
        return shrub(art.render(primary, secondary, 0x14).copy(), art.draw)

    @cache
    def snow_hedge(primary, secondary):
        return snow_shrub(art.render(primary, secondary, 0x56).copy(), art.draw)

    @cache
    def rim(primary, secondary, number, exposed):
        surface = art.render(primary, secondary, number).copy()
        return stone_edge(surface, art.draw, exposed, ((83, 55, 53), (144, 104, 76), (213, 178, 127)))

    @cache
    def jump(primary, secondary, number, side):
        return cave_jump_image(art.render(primary, secondary, number), art.draw, side)

    for m in maps.values():
        if m.header == "OLD_CHATEAU" or m.header.startswith("OLD_CHATEAU_"):
            counts.update(chateau_scenery(m, art))
            continue
        if m.outside:
            if len(m.border) == 4:
                pattern = border_pattern(m, False)
                numbers = {word & MASK for word in m.border}
                if len(numbers) == 1 and numbers <= set(pattern):
                    m.border = [replace_metatile_id(word, cell) for word, cell in zip(m.border, pattern)]
                    counts["canopy_borders"] += 1

            secondary = m.art.bank
            tall_grass = art.render(m.primary, secondary, 0x15).tobytes()
            used = {word & MASK for word in m.blocks if word & COLLISION}
            grass = {number for number in used
                     if art.render(m.primary, secondary, number).tobytes() == tall_grass}
            for i, word in enumerate(m.blocks):
                if word & COLLISION and word & MASK in grass:
                    point = divmod(i, m.width)[::-1]
                    m.picture(point, hedge(m.primary, secondary))
                    counts["solid_grass"] += 1

            patterns = [(FOREST, hedge)]
            if m.theme == "Snow":
                patterns.append((SNOW_FOREST, snow_hedge))
            for pattern, replacement in patterns:
                clipped = tuple(incomplete_canopies(m.width, m.height, tuple(m.blocks), pattern))
                for point in clipped:
                    if m.supports_fixture(point):
                        m.picture(point, replacement(m.primary, secondary))
                        counts["clipped_trees"] += 1

        plateau = 0x200 if m.theme == "Cave" else 0x20E if m.header == "IRON_ISLAND" else None
        if plateau is None:
            continue
        if m.theme == "Cave":
            counts["wide_cave_stairs"] += merge_cave_ladders(m, art)
        secondary = m.art.bank
        dirt = art.render(m.primary, secondary, plateau).tobytes()
        solid_numbers = {word & MASK for word in m.blocks if word & COLLISION}
        flat = {number for number in solid_numbers
                if art.render(m.primary, secondary, number).tobytes() == dirt}
        for i, word in enumerate(tuple(m.blocks)):
            point = divmod(i, m.width)[::-1]
            number = word & MASK
            if not (word & COLLISION and number in flat and point not in m.warps):
                continue
            exposed = edge_mask(point, lambda p: m.inside(p) and not m.block(p) & COLLISION)
            if not exposed:
                continue
            behavior = m.attribute(number) & 0xFF
            if behavior in (0x38, 0x39):
                # Players approach a westward hop from the east and vice versa.
                side = 1 if behavior == 0x39 else 3
                m.picture(point, jump(m.primary, secondary, number, side))
                counts["cave_jump_ridges"] += 1
            else:
                m.picture(point, rim(m.primary, secondary, number, exposed))
                counts["cave_rims"] += 1
    return dict(counts)


def validate(maps, banks):
    """Check all staged map/bank pairs, including unaffected Sinnoh layouts."""
    pairs = {(m.primary, m.art.bank) for m in maps.values()}
    for primary, secondary in pairs:
        for bank in (primary, secondary):
            if not (1 <= len(bank.cells) <= TILES_PER_BANK and 1 <= len(bank.tiles) <= TILES_PER_BANK):
                raise ValueError(f"{bank.source}: hardware bank limit exceeded")
            for refs in bank.cells:
                for ref in refs:
                    tile, palette = ref & MASK, ref >> 12
                    tiles = primary if tile < TILES_PER_BANK else secondary
                    palettes = primary if palette < 6 else secondary
                    if tile % TILES_PER_BANK >= len(tiles.tiles) or palette >= 13 or palette not in palettes.palettes:
                        raise ValueError(f"{bank.source}: invalid tile or palette reference {ref:#06x}")

    by_id = {map_.id: map_ for map_ in maps.values()}
    connections = 0
    for map_ in maps.values():
        for tree in map_.tree_footprints:
            changes = sum(map_.block(point) != map_.original[map_.index(point)] for point in tree)
            if 0 < changes < len(tree):
                raise ValueError(f"{map_.header}: polish split the tree at {min(tree)}")
        if map_.outside:
            patterns = (FOREST, SNOW_FOREST) if map_.theme == "Snow" else (FOREST,)
            for pattern in patterns:
                broken = list(incomplete_canopies(map_.width, map_.height, map_.blocks, pattern))
                if broken:
                    raise ValueError(f"{map_.header}: incomplete 2x2 canopy remains at {broken[0]}")
        for i, (old, new) in enumerate(zip(map_.original, map_.blocks)):
            point = divmod(i, map_.width)[::-1]
            allowed = 0x400 if point in map_.new_solids else 0
            if old & ~MASK | allowed != new & ~MASK:
                raise ValueError(f"{map_.header}: polish changed collision or elevation")
            if i >= map_.prototype_length and old != new:
                if map_.attribute(old & MASK) & 0xFFF != map_.attribute(new & MASK) & 0xFFF:
                    raise ValueError(f"{map_.header}: polish changed metatile behavior")
        for number in {word & MASK for word in (*map_.blocks, *map_.border)}:
            map_.attribute(number)
        for connection in map_.connections:
            other = by_id[connection["map"]]
            if (map_.primary, map_.art.bank) != (other.primary, other.art.bank):
                raise ValueError(f"{map_.header}: tileset mismatch at seam to {other.header}")
            connections += 1
    if connections != 82:
        raise ValueError(f"Expected 82 directed Sinnoh outdoor connections, found {connections}")

    return {
        "directed_connections": connections,
        "banks": {symbol: dict(stored_tiles=len(bank.tiles),
                               nonblank_tiles=sum(tile != BLANK_TILE for tile in bank.tiles),
                               metatiles=len(bank.cells),
                               palettes=sum(palette != BLANK_PALETTE for palette in bank.palettes.values()))
                  for symbol, bank in banks.items()},
    }


def convert(tree, *, landmarks, platinum):
    from .sinnoh_fidelity_m5 import convert as fidelity
    from .sinnoh_interiors_m5 import solid_mart_shelves

    maps, banks, editors = load_maps(tree)
    art = Artwork()
    findings = {}

    def record(id_, name, category, cells, points=()):
        if id_ in findings or cells <= 0:
            raise ValueError(f"{id_}: duplicate or empty Sinnoh polish finding")
        findings[id_] = dict(map=name, category=category, cells=cells, coordinates=points)

    for id_, name in PROTOTYPE_STRIPS:
        record(id_, name, "visible prototype tile strip", clean_prototypes(maps[name]))

    for entries, category, style in (
        (UNMARKED_PORTALS, "unmarked functioning warp", None),
        (TELEPORT_PADS, "stairs used for teleport pad", "pad"),
        (EXIT_MATS, "stairs used for exit mat", "mat"),
        (ELEVATOR_DOORS, "stairs used for elevator door", "lift"),
    ):
        for id_, name, points in entries:
            record(id_, name, category, decorate_warps(maps[name], art, points, style), points)

    for id_, name, points in SOLID_GROUND:
        record(id_, name, "open-looking solid tile", dress_solids(maps[name], art, points), points)
    for id_, name, points in PUDDLE_PATCHES:
        record(id_, name, "walkable puddles drawn as vertical cliffs", dress_puddles(maps[name], art, points), points)
    for id_, name, points in PERIMETERS:
        count = build_border(maps[name], art, points)
        record(id_, name, "visible map border", len(points), points)
        findings[id_]["sealed_edge_cells"] = count

    totals = Counter(id_.split("-")[1] for id_ in findings)
    if totals != {"P0": 126, "P1": 6, "P2": 107}:
        raise ValueError(f"Sinnoh polish finding counts changed: {totals}")

    details = landmarks(maps, art)
    terrain = details.pop("terrain")
    for category in ("landmarks", "interiors"):
        findings.update(details[category])
    for finding, evidence in terrain.items():
        findings[finding] = dict(category="terrain", **evidence)
    convergence = converge_terrain(maps, art)
    convergence["solid_mart_shelves"] = sum(solid_mart_shelves(m, art) for m in maps.values()
                                            if m.theme == "Mart")
    signature = fidelity(tree, maps, art, platinum, details["landmarks"])
    budget = validate(maps, banks)
    install_border_rendering(tree, [maps[name].entry["id"] for _, name, _ in PERIMETERS])
    for editor in editors.values():
        editor.save()
    for bank in banks.values():
        bank.save()
    for map_ in maps.values():
        if map_.blocks != list(map_.original):
            write_words(map_.path, map_.blocks)
        if list(map_.border) != words(map_.border_path):
            write_words(map_.border_path, map_.border)
    return dict(map_count=len(maps), warp_count=sum(len(m.warps) for m in maps.values()),
                findings=findings, terrain=terrain, convergence=convergence,
                fidelity=signature, **details, **budget)
