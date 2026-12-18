"""M5 regional counters, rest stops, friendship and paid lessons."""

from collections import defaultdict
from pathlib import Path
import json
import re

from . import department_stores_m5 as stores
from .career_m5 import check_tile
from .donor_parity_m5 import archive
from .donor_placement_m5 import viewport
from .kanto_living_m5 import Dialogue
from .m3 import object_event
from .pilot import append, write_json
from .regional_services_m5 import dispatch, replace

SHOPS = {
    "League": "FULL_RESTORE MAX_POTION ULTRA_BALL REVIVE FULL_HEAL MAX_REPEL ESCAPE_ROPE LINKING_CORD",
    "Supplies": ("GREAT_BALL ULTRA_BALL POTION SUPER_POTION HYPER_POTION MAX_POTION FULL_RESTORE REVIVE "
                 "ANTIDOTE PARALYZE_HEAL BURN_HEAL ICE_HEAL AWAKENING FULL_HEAL REPEL SUPER_REPEL MAX_REPEL "
                 "ESCAPE_ROPE LINKING_CORD"),
    "Machines": "TM13 TM24 TM35 TM30 TM31 TM17 TM26 TM29 TM40 TM44",
    "Stones": ("FIRE_STONE WATER_STONE THUNDER_STONE LEAF_STONE POKE_DOLL SILK_SCARF CHARCOAL LINKING_CORD "
               "MOON_STONE SUN_STONE DAWN_STONE DUSK_STONE SHINY_STONE OVAL_STONE DEEP_SEA_TOOTH DEEP_SEA_SCALE "
               "DRAGON_SCALE METAL_COAT KINGS_ROCK UPGRADE DUBIOUS_DISC RAZOR_CLAW RAZOR_FANG PROTECTOR "
               "MAGMARIZER ELECTIRIZER REAPER_CLOTH PRISM_SCALE ICE_STONE "
               "LUCK_INCENSE ODD_INCENSE ROCK_INCENSE SEA_INCENSE LAX_INCENSE ROSE_INCENSE "
               "PURE_INCENSE FULL_INCENSE WAVE_INCENSE"),
    "Vitamins": "HP_UP PROTEIN IRON CALCIUM ZINC CARBOS",
    "Battle": "X_ATTACK X_DEFENSE X_SPEED X_SP_ATK X_SP_DEF X_ACCURACY DIRE_HIT GUARD_SPEC",
    "Balls": "QUICK_BALL DUSK_BALL TIMER_BALL REPEAT_BALL NET_BALL DIVE_BALL LUXURY_BALL",
    "Goods": "POKE_DOLL FLUFFY_TAIL SILK_SCARF SHELL_BELL SOOTHE_BELL",
    "Food": "LAVA_COOKIE MOOMOO_MILK HONEY ORAN_BERRY SITRUS_BERRY PECHA_BERRY CHERI_BERRY LUM_BERRY",
    "Herbs": "ENERGY_POWDER ENERGY_ROOT HEAL_POWDER REVIVAL_HERB",
    "Bargains": "TINY_MUSHROOM BIG_MUSHROOM PEARL BIG_PEARL STARDUST STAR_PIECE NUGGET",
}
# Keep the released shared clerk script pointers intact. Dispatch by map
# and local ID only after entering the common Mart script.
COUNTERS = {
    "MAP_CELADON_CITY_DEPARTMENT_STORE_2F": {2: "Supplies", 3: "Machines"},
    "MAP_CELADON_CITY_DEPARTMENT_STORE_3F": {1: "Balls"},
    "MAP_CELADON_CITY_DEPARTMENT_STORE_5F": {3: "Vitamins", 4: "Battle"},
    "MAP_SINNOH_VEILSTONE_STORE_1F": {5: "Supplies", 6: "Balls"},
    "MAP_SINNOH_VEILSTONE_STORE_2F": {5: "Battle", 6: "Vitamins"},
    "MAP_SINNOH_VEILSTONE_STORE_3F": {4: "Machines", 5: "Stones"},
}
NEW_ACTORS = (
    ("Johto_IndigoPlateau_PokemonCenter_1F", 10, 10, "League", "DOWN"),
    ("Sinnoh_POKEMON_LEAGUE_NORTH_POKECENTER_1F", 16, 2, "League", "DOWN"),
    ("Johto_GoldenrodCity_UndergroundTunnel", 6, 16, "Bargains", "LEFT"),
    ("Sinnoh_VEILSTONE_STORE_4F", 1, 5, "Goods", "DOWN"),
    ("Sinnoh_VEILSTONE_STORE_5F", 1, 5, "Food", "RIGHT"),
    ("Sinnoh_VEILSTONE_STORE_B1F", 1, 5, "Food", "DOWN"),
)
RESIDENTS = (
    ("FuchsiaCity_House3_Frlg", 1, "Delete"),
    ("Johto_BlackthornCity_MoveReminderHouse", 3, "Delete"),
    ("Sinnoh_CANALAVE_CITY_EAST_HOUSE", 1, "Delete"),
    ("Sinnoh_ETERNA_CITY_HERB_SHOP", 1, "Herbs"),
    ("Sinnoh_CELESTIC_TOWN_NORTHWEST_HOUSE", 1, "Balls"),
    ("Sinnoh_CELESTIC_TOWN_NORTHWEST_HOUSE", 2, "Stones"),
    ("Sinnoh_ROUTE_205_HOUSE", 1, "Rest"),
    ("Sinnoh_GRAND_LAKE_ROUTE_213_LOBBY", 2, "Rest"),
    ("Sinnoh_ROUTE_216_HOUSE", 1, "Rest"),
    ("Sinnoh_Route227_House", 1, "Rest"),
    ("Sinnoh_POKEMON_MANSION_MAIDS_ROOM", 3, "Rest"),
    ("SilphCo_9F_Frlg", 1, "Rest"),
    ("PalletTown_RivalsHouse_Frlg", 1, "Daisy"),
    ("Johto_GoldenrodCity", 6, "Rate"),
    ("Sinnoh_HEARTHOME_CITY_POKEMON_FAN_CLUB", 5, "Rate"),
    ("Sinnoh_VEILSTONE_CITY_SOUTHWEST_HOUSE", 1, "Massage"),
    ("Sinnoh_ResortArea_RibbonSyndicate_F2", 1, "Massage"),
    ("Sinnoh_ROUTE_212_HOUSE", 2, "ROUTE_212"),
    ("Sinnoh_SNOWPOINT_CITY_EAST_HOUSE", 2, "SNOWPOINT_CITY"),
    ("Sinnoh_SurvivalArea_House2", 1, "SURVIVAL_AREA"),
    ("Sinnoh_Route228_House1", 1, "Starters"),
    ("Sinnoh_ROUTE_210_GRANDMA_WILMA_HOUSE", 1, "Wilma"),
)


# Use the actual ItemInfo keys (TM move aliases), so the listing, checkout
# and native half-price resale all read the same ROM value.
PRICE_TIERS = {
    3000: "FIRE_STONE WATER_STONE THUNDER_STONE LEAF_STONE",
    5000: "MOON_STONE SUN_STONE DAWN_STONE DUSK_STONE SHINY_STONE ICE_STONE OVAL_STONE",
    6000: ("LINKING_CORD METAL_COAT DRAGON_SCALE KINGS_ROCK UPGRADE DEEP_SEA_TOOTH DEEP_SEA_SCALE PRISM_SCALE "
           "TM_BRICK_BREAK TM_PROTECT TM_AERIAL_ACE TM_REST"),
    8000: "DUBIOUS_DISC PROTECTOR ELECTIRIZER MAGMARIZER REAPER_CLOTH RAZOR_CLAW RAZOR_FANG",
    12000: "TM_ICE_BEAM TM_THUNDERBOLT TM_FLAMETHROWER TM_EARTHQUAKE TM_PSYCHIC TM_SHADOW_BALL",
}


def shop_prices(tree):
    path = tree / "src/data/items.h"
    source = path.read_text()
    for price, names in PRICE_TIERS.items():
        for name in names.split():
            start = source.index(f"    [ITEM_{name}] =")
            end = source.index("\n    },", start)
            entry = source[start:end]
            # Some vanilla items have a generation-dependent price block.
            match = re.search(r"^    #if I_PRICE [^\n]+\n(?:.*\n)*?    #endif|^        \.price = .+,$", entry, re.M)
            if not match or ".price =" not in match[0] or entry.count(".price =") != match[0].count(".price ="):
                raise ValueError(f"Unexpected price for {name}")
            override = f"    #ifdef HORIZON_M5_WORLD\n        .price = {price},\n    #else\n{match[0]}\n    #endif"
            source = source[:start + match.start()] + override + source[start + match.end():]
    path.write_text(source)


def shops(tree):
    shop_prices(tree)
    append(tree / "data/specials.inc", ".ifdef HorizonM5Enabled\n\tdef_special HorizonM5_ShopMap\n.endif")
    dispatch(tree / "data/scripts/horizon_kanto_campaign.inc", "HorizonKanto_DollMart", "\tgoto HorizonM163_Stones\n")
    dispatch(tree / "data/maps/IndigoPlateau_PokemonCenter_1F_Frlg/scripts.inc",
             "IndigoPlateau_PokemonCenter_1F_EventScript_Clerk", "\tgoto HorizonM163_League\n")
    route = ["\tspecialvar VAR_RESULT, HorizonM5_ShopMap"]
    body = []
    for room, clerks in COUNTERS.items():
        branch = "HorizonM163_" + room
        route.append(f"\tgoto_if_eq VAR_RESULT, {room}, {branch}")
        body.append(branch + ":")
        for lid, stock in clerks.items():
            body.append(f"\tgoto_if_eq VAR_LAST_TALKED, {lid}, HorizonM163_Open{stock}")
        body.append("\tgoto HorizonM163_Ordinary")
    anchor = "\tspecialvar VAR_RESULT, HorizonM5_MartTarget"
    replace(tree / "data/scripts/horizon_world_championship.inc", anchor,
            "\n".join(route) + "\nHorizonM163_Ordinary:\n" + anchor)
    for name, items in SHOPS.items():
        body.extend([f"HorizonM163_{name}::", "\tlock", "\tfaceplayer", f"HorizonM163_Open{name}:",
                     f"\tpokemart HorizonM163_Stock{name}", "\trelease", "\tend", "\t.align 2",
                     f"HorizonM163_Stock{name}::", "\t.2byte " + ", ".join("ITEM_" + i for i in items.split()),
                     "\tpokemartlistend"])
    return body


def lessons(tree, dialogue):
    # The expansion's generated list covers only its configured TMs and
    # tutors. Supplement eligibility using Platinum's species-specific lists.
    menus = defaultdict(list)
    paths = ["res/pokemon/move_tutors.json", "generated/species.txt", "res/pokemon/*/data.json"]
    with archive("sinnoh", paths) as (source, _):
        root = source / "res/pokemon"
        for row in json.loads((root / "move_tutors.json").read_text()):
            menus[row["location"].removeprefix("TUTOR_LOCATION_")].append(row["move"])
        shard_moves = {m for moves in menus.values() for m in moves}
        if len(shard_moves) != 38:
            raise ValueError("Unexpected Platinum tutor list")
        finals = {"MOVE_FRENZY_PLANT": (3, 154, 254, 389), "MOVE_BLAST_BURN": (6, 157, 257, 392),
                  "MOVE_HYDRO_CANNON": (9, 160, 260, 395)}
        menus["Starters"] = list(finals)
        menus["Wilma"] = ["MOVE_DRACO_METEOR"]
        masks = []
        order = sorted(shard_moves) + list(finals) + menus["Wilma"]
        for dex, symbol in enumerate((source / "generated/species.txt").read_text().splitlines()[1:494], 1):
            mon = json.loads((root / symbol[8:].lower() / "data.json").read_text())
            eligible = set(mon["learnset"].get("by_tutor", [])) & shard_moves
            eligible.update(m for m, group in finals.items() if dex in group)
            if "TYPE_DRAGON" in mon["types"]:
                eligible.add("MOVE_DRACO_METEOR")
            masks.append(sum(1 << order.index(m) for m in eligible))
    if len(masks) != 493 or any(not any(mask & (1 << i) for mask in masks) for i in range(len(order))):
        raise ValueError("Incomplete Platinum tutor compatibility")
    path = tree / "src/pokemon.c"
    anchor = "bool32 CanLearnTeachableMove(enum Species species, enum Move move)\n{"
    replace(path, anchor, anchor + """
#ifdef HORIZON_M5_WORLD
    static const u16 lessons[] = { """ + ", ".join(order) + """ };
    static const u64 compatible[] = { 0, """ + ",\n        ".join(hex(mask) + "ULL" for mask in masks) + """ };
    u16 dex = species == SPECIES_EGG ? 0 : SpeciesToNationalPokedexNum(species);
    if (dex && dex < ARRAY_COUNT(compatible))
        for (u32 i = 0; i < ARRAY_COUNT(lessons); i++)
            if (move == lessons[i] && (compatible[dex] & (1ULL << i)))
                return TRUE;
#endif""")
    scripts = []
    for location, moves in menus.items():
        scripts.extend([f"HorizonM163_{location}::", "\tlock", "\tfaceplayer",
                        "\tmessage HorizonM163_Price", "\twaitmessage"])
        for move in moves:
            label = dialogue.text("HorizonM163_" + move, "MUD-SLAP" if move == "MOVE_MUD_SLAP" else move[5:].replace("_", " "))
            scripts.append(f"\tdynmultipush {label}, {move}")
        scripts.extend(["\tdynmultipush HorizonWorld_CancelText, 0",
                        "\tdynmultistack 0, 0, FALSE, 6, 0, 0, DYN_MULTICHOICE_CB_NONE",
                        "\tgoto HorizonWorld_Teach"])
    return scripts, menus


def admin_fixtures(tree):
    # The test runner substitutes trainer_control.party for the game data.
    # Three admin encounters already have fixtures in the frozen rules patch.
    source = (tree / "src/data/trainers.party").read_text()
    control = tree / "test/battle/trainer_control.party"
    for trainer in ("SHELLY_SEAFLOOR_CAVERN", "TABITHA_MOSSDEEP", "TABITHA_MT_CHIMNEY"):
        start = f"=== TRAINER_{trainer} ==="
        if source.count(start) != 1 or start in control.read_text():
            raise ValueError(f"Unexpected admin fixture {trainer}")
        party = source.split(start, 1)[1].split("\n===", 1)[0].strip()
        append(control, start + "\n" + party + "\n")


def install(tree, budget):
    if (tree / "test/horizon").is_dir():
        admin_fixtures(tree)
    scripts = tree / "data/scripts"
    dialogue = Dialogue(tree)
    rooms, commit = stores.install(tree, dialogue)
    body = shops(tree)
    tutors, menus = lessons(tree, dialogue)
    body.extend(tutors)
    files = [scripts / ("horizon_" + name + ".inc") for name in
             ("m14", "m83_kanto", "m84_johto", "m85_sinnoh", "m3_pallet", "m94b")]
    for name, lid, service in RESIDENTS:
        room = json.loads((tree / f"data/maps/{name}/map.json").read_text())
        label = room["object_events"][lid-1]["script"]
        anchor = f"\n{label}::\n"
        path, = [f for f in files if anchor in f.read_text()]
        if label.startswith("HorizonM14_"):
            anchor += f"\tmsgbox {label}_Text, MSGBOX_NPC\n"
        elif service == "Rest":
            service = "RestNPC"
        replace(path, anchor, anchor + f"\t.ifdef HorizonM5Enabled\n\tgoto HorizonM163_{service}\n\t.endif\n")
    # Keep both lodge fixtures under their released script name.
    dispatch(scripts / "horizon_m102.inc", "HorizonM102_Lodge", "\tgoto HorizonM163_Rest\n")
    for name, x, y, script in (("Sinnoh_GALACTIC_HQ_2F", 40, 4, "HorizonM163_Rest"),
                               ("Sinnoh_GALACTIC_HQ_2F", 40, 5, "HorizonM163_Rest"),
                               ("Sinnoh_GALACTIC_HQ_2F", 41, 4, "HorizonM163_Rest"),
                               ("Sinnoh_GALACTIC_HQ_2F", 41, 5, "HorizonM163_Rest"),
                               ("Sinnoh_VEILSTONE_STORE_5F", 10, 5, stores.VENDING),
                               ("Sinnoh_VEILSTONE_STORE_5F", 11, 5, stores.VENDING)):
        if name not in rooms:
            rooms[name] = json.loads((tree / f"data/maps/{name}/map.json").read_text())
        room = rooms[name]
        room["bg_events"].append(stores.sign(x, y, script))
    changes, actors = [], []
    for name, x, y, stock, face in NEW_ACTORS:
        if name not in rooms:
            rooms[name] = json.loads((tree / f"data/maps/{name}/map.json").read_text())
        room = rooms[name]
        obj = object_event(x, y, "MART_EMPLOYEE", "HorizonM163_" + stock)
        obj.update(elevation=check_tile(tree, room, x, y), movement_type="MOVEMENT_TYPE_FACE_" + face)
        room["object_events"].append(obj)
        lid = len(room["object_events"])
        changes.append(f'    case {room["id"]}: donor |= 1ULL << {lid-1}; break;')
        actors.append(dict(map=room["id"], local_id=lid, script=obj["script"], x=x, y=y))
    (tree / "include/horizon_m163_objects.h").write_text("\n".join(changes) + "\n")
    for name, room in rooms.items():
        if len(room["object_events"]) > 64 or viewport(room["object_events"]) > 16:
            raise ValueError(name)
        write_json(tree / f"data/maps/{name}/map.json", room)
    palettes = budget(tree, rooms)
    if max(palettes.values()) > 14:
        raise ValueError("Department store OBJ palette overflow")
    for key, text in {
        "Price": "Which move should I teach?\nEach lesson costs ¥4,000.",
        "Healed": "Your whole team is rested and ready!",
        "None": "Bring a Pokémon along with you.",
        "Wary": "Give your partner time to get to know you.",
        "Warm": "Your partner feels at home with you.",
        "Close": "Your partner really trusts you!",
        "Max": "You two are as close as can be!",
        "Offer": "Would your partner like a massage?",
        "Done": "There! Your partner looks happier.",
    }.items():
        dialogue.text("HorizonM163_" + key, text)
    body.append(Path(__file__).with_suffix(".inc").read_text())
    append(scripts / "horizon_world_championship.inc", ".ifdef HorizonM5Enabled\n" +
           "\n".join(body + dialogue.scripts) + "\n.endif")
    return dict(actors=actors, menus=menus, hns_commit=commit, palettes=palettes, max_px=dialogue.max_width,
                maps={stores.map_id(n): 0x4E46 + i for i, n in enumerate(stores.NEW)}, warp_count=20)
