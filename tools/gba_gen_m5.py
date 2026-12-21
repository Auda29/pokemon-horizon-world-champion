#!/usr/bin/env python3
"""Validate and compile M5's World Championship and Hoenn trainer data."""

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORLD = Path("content/rules/world_championship.json")
HOENN = Path("content/rules/hoenn_trainers.json")
CAMPAIGN = Path("content/rules/trainers.json")
OUTPUT = Path("engine/gba/include/horizon_gba_m5_data.h")
TRAINER_IDS = Path("engine/gba/include/horizon_gba_trainer_ids.h")
TIERS = [0, 4, 8, 16, 24]
STATS = ["HP", "Atk", "Def", "SpA", "SpD", "Spe"]
WORLD_AI = ["Smart Trainer", "Ace Pokemon", "HP Aware", "Try To 2HKO"]
LEAGUE_AI = ("Basic Trainer", "Ace Pokemon", "HP Aware", "Smart Mon Choices")
WORLD_ROUNDS = {"Steven": 1, "Blue": 1, "Lance": 2, "Wallace": 2, "Cynthia": 3, "Red": 4}
# Curated Gen I–IV competitive options for the World Championship.
WORLD_ITEMS = frozenset("""
    BLACK_SLUDGE CHOICE_BAND CHOICE_SCARF CHOICE_SPECS DAMP_ROCK EXPERT_BELT
    FLAME_ORB FOCUS_SASH LEFTOVERS LIFE_ORB LIGHT_BALL LIGHT_CLAY LUM_BERRY YACHE_BERRY
""".split())
WORLD_ABILITIES = frozenset("""
    BATTLE_ARMOR BLAZE CHLOROPHYLL CLEAR_BODY INNER_FOCUS INTIMIDATE LEVITATE
    LIQUID_OOZE MARVEL_SCALE NATURAL_CURE NO_GUARD OVERGROW PRESSURE ROCK_HEAD
    SAND_VEIL SERENE_GRACE STATIC STURDY SUCTION_CUPS SWIFT_SWIM THICK_FAT
    TORRENT VOLT_ABSORB WATER_ABSORB
""".split())
WORLD_MOVES = frozenset("""
    AGILITY AIR_SLASH AQUA_TAIL AURA_SPHERE BATON_PASS BODY_SLAM BRAVE_BIRD BRICK_BREAK
    BULLET_PUNCH CLOSE_COMBAT CRUNCH CURSE DRACO_METEOR DRAGON_CLAW DRAGON_DANCE
    DRAGON_PULSE DYNAMIC_PUNCH EARTHQUAKE EARTH_POWER ENERGY_BALL EXPLOSION EXTREME_SPEED
    FIRE_BLAST FIRE_FANG FLARE_BLITZ FOCUS_BLAST GRASS_KNOT HAZE HEAD_SMASH HYDRO_PUMP
    ICE_BEAM ICE_SHARD IRON_HEAD KNOCK_OFF LEAF_STORM LEECH_SEED LIGHT_SCREEN METEOR_MASH
    MORNING_SUN OUTRAGE PAIN_SPLIT PAYBACK PSYCHIC PURSUIT QUICK_ATTACK RAIN_DANCE
    RAPID_SPIN RECOVER REFLECT REST RETURN ROAR ROCK_SLIDE ROOST SEED_BOMB SHADOW_BALL
    SHADOW_SNEAK SIGNAL_BEAM SLEEP_POWDER SLUDGE_BOMB SPIKES STEALTH_ROCK STONE_EDGE
    SUBSTITUTE SUPERPOWER SURF SWORDS_DANCE TAUNT THUNDER THUNDERBOLT THUNDER_FANG
    THUNDER_PUNCH THUNDER_WAVE TOXIC TOXIC_SPIKES U_TURN VOLT_TACKLE WATERFALL
    WHIRLWIND WILL_O_WISP X_SCISSOR YAWN
""".split())
LEGENDARY_DEX = {
    144, 145, 146, 150, 151, 243, 244, 245, 249, 250, 251,
    *range(377, 387), *range(480, 494),
}
# Only Gen III cartridges can transfer a Pokémon into Gen IV. The game
# snapshots include moves obtainable before evolution in PreEvoMoves.
GEN4_LEARNSET_GAMES = ("rse", "frlg", "xd", "dp", "pt", "hgss")
ROUND_OFFSETS = [
    [10, 10, 9, 9, 8, 8],
    [7, 7, 6, 6, 5, 5],
    [4, 4, 3, 3, 3, 2],
    [2, 2, 1, 1, 1, 0],
]
HOENN_IDS = {
    "ROXANNE_1": 265, "BRAWLY_1": 266, "WATTSON_1": 267, "FLANNERY_1": 268,
    "NORMAN_1": 269, "WINONA_1": 270, "TATE_AND_LIZA_1": 271, "JUAN_1": 272,
    "SIDNEY": 261, "PHOEBE": 262, "GLACIA": 263, "DRAKE": 264, "WALLACE": 335,
}
LEAGUE = (
    "SIDNEY", "PHOEBE", "GLACIA", "DRAKE", "WALLACE",
    "WILL", "KOGA", "BRUNO", "KAREN", "LANCE",
    "HORIZON_SINNOH_AARON", "HORIZON_SINNOH_BERTHA", "HORIZON_SINNOH_FLINT",
    "HORIZON_SINNOH_LUCIAN", "HORIZON_SINNOH_CYNTHIA", "HORIZON_KANTO_RED",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(data, keys, label):
    require(isinstance(data, dict) and data.keys() == set(keys.split()), f"{label}: invalid fields")


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def identifier(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9]+(?: [A-Za-z0-9]+)*", value)


def world_symbol(trainer):
    return "TRAINER_HORIZON_WORLD_" + trainer["name"].upper()


def constant_name(value):
    return value.upper().replace(" ", "_")


def validate_world_set(mon, label):
    require(identifier(mon["item"]) and constant_name(mon["item"]) in WORLD_ITEMS,
            f"{label}: disallowed Gen IV held item {mon['item']!r}")
    moves = mon["moves"]
    require(isinstance(moves, list) and len(moves) == 4 and all(map(identifier, moves))
            and len(set(map(constant_name, moves))) == 4, f"{label}: expected four distinct moves")
    for move in moves:
        require(constant_name(move) in WORLD_MOVES, f"{label}: disallowed Gen IV move {move!r}")


def validate(world, hoenn):
    fields(world, "schema_version stat_order trainers", "World Championship")
    fields(hoenn, "schema_version tier_badges trainers", "Hoenn")
    require(integer(world["schema_version"], 1, 1) and world["stat_order"] == STATS,
            "World Championship: unexpected schema version or stat order")
    require(integer(hoenn["schema_version"], 1, 1) and hoenn["tier_badges"] == TIERS,
            "Hoenn: unexpected schema version or badge thresholds")
    require(isinstance(world["trainers"], list) and len(world["trainers"]) == len(WORLD_ROUNDS),
            "World Championship: expected six trainers")
    require(isinstance(hoenn["trainers"], list) and len(hoenn["trainers"]) == len(HOENN_IDS),
            "Hoenn: expected thirteen trainers")
    seen = set()
    for trainer in world["trainers"]:
        extra = " defense_sets" if trainer.get("name") in ("Cynthia", "Red") else ""
        fields(trainer, "name trainer_id round role pic gender ai_flags bag_items team" + extra, "World trainer")
        name, trainer_id, round_number = trainer["name"], trainer["trainer_id"], trainer["round"]
        require(identifier(name) and name in WORLD_ROUNDS, f"Unknown World trainer {name!r}")
        expected_id = 2927 + list(WORLD_ROUNDS).index(name)
        require(integer(trainer_id, expected_id, expected_id) and trainer_id not in seen,
                f"{name}: invalid or duplicate trainer ID")
        seen.add(trainer_id)
        require(integer(round_number, 1, 4) and round_number == WORLD_ROUNDS[name]
                and trainer["role"] == "world", f"{name}: invalid round or role")
        require(identifier(trainer["pic"]) and trainer["gender"] in ("Male", "Female")
                and trainer["ai_flags"] == WORLD_AI and trainer["bag_items"] == [],
                f"{name}: invalid battle metadata")
        team = trainer["team"]
        require(isinstance(team, list) and len(team) == 6, f"{name}: expected six Pokémon")
        for i, mon in enumerate(team):
            label = f"{name}, party slot {i + 1}"
            fields(mon, "dex level_offset item ability nature evs ivs moves", label)
            require(integer(mon["dex"], 1, 493), f"{label}: invalid National Dex number")
            require(mon["dex"] not in LEGENDARY_DEX, f"{label}: legendary or mythical species")
            require(integer(mon["level_offset"], 0, 10)
                    and mon["level_offset"] == ROUND_OFFSETS[round_number - 1][i],
                    f"{label}: invalid level offset")
            validate_world_set(mon, label)
            require(identifier(mon["ability"]) and constant_name(mon["ability"]) in WORLD_ABILITIES,
                    f"{label}: disallowed Gen IV ability {mon['ability']!r}")
            require(identifier(mon["nature"]), f"{label}: invalid nature")
            evs, ivs = mon["evs"], mon["ivs"]
            require(isinstance(evs, list) and len(evs) == 6
                    and all(integer(ev, 0, 252) for ev in evs) and sum(evs) <= 510,
                    f"{label}: invalid EV spread")
            require(isinstance(ivs, list) and len(ivs) == 6 and all(integer(iv, 0, 31) for iv in ivs),
                    f"{label}: invalid IV spread")
        original = {mon["dex"]: mon for mon in team}
        require(len(original) == 6, f"{name}: duplicate species")
        if extra:
            variants = trainer["defense_sets"]
            require(isinstance(variants, list) and variants, f"{name}: missing title defense sets")
            for row in variants:
                fields(row, "dex item moves", name)
                dex = row["dex"]
                require(integer(dex, 1, 493) and dex in original, f"{name}: unexpected defense species {dex}")
                validate_world_set(row, name)
                require(row["moves"] != original.pop(dex)["moves"], f"{name}: unchanged defense moves")

    for trainer in hoenn["trainers"]:
        extra = " league_sets" if trainer.get("role") in ("elite", "champion") else ""
        fields(trainer, "name trainer trainer_id role region badge teams" + extra, "Hoenn trainer")
        name, symbol, trainer_id = trainer["name"], trainer["trainer"], trainer["trainer_id"]
        require(isinstance(symbol, str) and symbol.startswith("TRAINER_")
                and symbol[8:] in HOENN_IDS, f"Unknown Hoenn trainer {symbol!r}")
        require(integer(trainer_id, HOENN_IDS[symbol[8:]], HOENN_IDS[symbol[8:]]) and trainer_id not in seen,
                f"{name}: invalid or duplicate trainer ID")
        seen.add(trainer_id)
        role = "gym" if 265 <= trainer_id <= 272 else "champion" if trainer_id == 335 else "elite"
        badge = trainer_id - 265 if role == "gym" else 0
        require(isinstance(name, str) and re.fullmatch(r"[A-Za-z]+(?: & [A-Za-z]+)?", name)
                and trainer["role"] == role and integer(trainer["region"], 2, 2)
                and integer(trainer["badge"], badge, badge), f"{symbol}: invalid Hoenn roster metadata")
        teams = trainer["teams"]
        require(isinstance(teams, list) and len(teams) == len(TIERS), f"{name}: expected five teams")
        for team in teams:
            min_size = 2 if symbol == "TRAINER_TATE_AND_LIZA_1" else 1
            require(isinstance(team, list) and min_size <= len(team) <= 6
                    and all(integer(dex, 1, 493) for dex in team), f"{name}: invalid National Dex team")
            require(LEGENDARY_DEX.isdisjoint(team), f"{name}: legendary or mythical species")
        sizes = list(map(len, teams))
        require(sizes == sorted(sizes) and sizes[0] < sizes[-1], f"{name}: team sizes must grow with badges")


def read_data(root):
    world, hoenn = (json.loads((root / path).read_text(encoding="utf-8")) for path in (WORLD, HOENN))
    validate(world, hoenn)
    league_rosters(campaign_rosters(root), hoenn)
    declared = (root / TRAINER_IDS).read_text(encoding="utf-8")
    for trainer in world["trainers"]:
        require(re.search(rf"^#define {world_symbol(trainer)} {trainer['trainer_id']}$", declared, re.M),
                f"{trainer['name']}: mismatch with the engine trainer ID")
    return world, hoenn


def render(world, hoenn):
    lines = [
        "/* Generated by tools/gba_gen_m5.py from the M5 trainer data. */",
        "#ifndef HORIZON_GBA_M5_DATA_H",
        "#define HORIZON_GBA_M5_DATA_H",
        "",
        "static const u8 sWorldLevelOffsets[][HORIZON_RULES_PARTY_SIZE] =",
        "{",
    ]
    for trainer in sorted(world["trainers"], key=lambda row: row["trainer_id"]):
        offsets = ", ".join(str(mon["level_offset"]) for mon in trainer["team"])
        lines.append(f"    [{world_symbol(trainer)} - TRAINER_HORIZON_WORLD_FIRST] = {{{offsets}}},")
    lines += ["};", "", "static const struct HorizonTrainerRoster sHoennRosters[] =", "{"]
    for trainer in sorted(hoenn["trainers"], key=lambda row: row["trainer_id"]):
        lines += [
            f"    {{ // {trainer['name']}",
            f"        .archetype = {trainer['trainer_id']}, .role = HORIZON_OPPONENT_{trainer['role'].upper()},",
            f"        .region = HORIZON_REGION_HOENN, .badge = {trainer['badge']},",
            "        .teams =",
            "        {",
        ]
        for team in trainer["teams"]:
            lines.append(f"            {{{len(team)}, {{{', '.join(map(str, team))}}}}},")
        lines += ["        },", "    },"]
    return "\n".join(lines + ["};", "", "#endif", ""])


def stats_line(values):
    return " / ".join(f"{value} {stat}" for stat, value in zip(STATS, values))


def render_party(world, species):
    lines = []
    for trainer in sorted(world["trainers"], key=lambda row: row["trainer_id"]):
        lines += [
            f"=== {world_symbol(trainer)} ===",
            f"Name: {trainer['name'].upper()}",
            "Class: Champion",
            f"Pic: {trainer['pic']}",
            f"Gender: {trainer['gender']}",
            "Music: Elite Four",
            "Battle Type: Singles",
            "AI: " + " / ".join(trainer["ai_flags"]),
            "",
        ]
        for mon in trainer["team"]:
            lines += [
                f"{species[mon['dex']]} @ {mon['item']}",
                f"{mon['nature']} Nature",
                f"Level: {90 - mon['level_offset']}",
                "Happiness: 255",
                f"Ability: {mon['ability']}",
                f"EVs: {stats_line(mon['evs'])}",
                f"IVs: {stats_line(mon['ivs'])}",
            ]
            for move in mon["moves"]:
                lines.append(f"- {move}")
            lines.append("")
    return "\n".join(lines)


def split_parties(body):
    return dict(re.findall(r"^=== (\w+) ===\n(.*?)(?=^=== |\Z)", body, re.M | re.S))


def validate_engine_parties(tree, world, league=None):
    constants = tree / "include/constants"
    species = {int(dex): species for species, dex in
               re.findall(r"^\s+(SPECIES_\w+) = (\d+),", (constants / "species.h").read_text(), re.M)
               if 1 <= int(dex) <= 493}
    items = set(re.findall(r"^\s+(ITEM_\w+)\s*=", (constants / "items.h").read_text(), re.M))
    abilities = (constants / "abilities.h").read_text().split("ABILITIES_COUNT_GEN4", 1)[0]
    gen4_abilities = set(re.findall(r"^\s+(ABILITY_\w+)\s*=", abilities, re.M)) - {"ABILITY_NONE"}
    moves = (constants / "moves.h").read_text().split("MOVES_COUNT_GEN4", 1)[0]
    gen4_moves = set(re.findall(r"^\s+(MOVE_\w+)\s*=", moves, re.M)) - {"MOVE_NONE"}

    pokemon = tree / "src/data/pokemon"
    species_info = {}
    for path in sorted((pokemon / "species_info").glob("gen_[1-4]_families.h")):
        species_info.update(re.findall(r"^    \[(SPECIES_\w+)\] =\n    \{\n(.*?)^    \},",
                                       path.read_text(), re.M | re.S))
    learnsets = {}
    source = tree / "tools/learnset_helpers/porymoves_files"
    for game in GEN4_LEARNSET_GAMES:
        for name, methods in json.loads((source / f"{game}.json").read_text()).items():
            learnable = learnsets.setdefault(name, set())
            learnable.update(entry["Move"] for entry in methods["LevelMoves"])
            for method in ("PreEvoMoves", "TMMoves", "EggMoves", "TutorMoves"):
                learnable.update(methods[method])

    for trainer in [*world["trainers"], *(league or {}).values()]:
        team = trainer["league_sets"] if "league_sets" in trainer else trainer["team"]
        for i, mon in enumerate([*team, *trainer.get("defense_sets", ())], 1):
            label = f"{trainer['name']}, party slot {i}"
            symbol = species.get(mon["dex"])
            require(symbol in species_info, f"{label}: species {mon['dex']} is missing in engine")
            info = species_info[symbol]
            require(not re.search(r"\.is(?:SubLegendary|RestrictedLegendary|Mythical)\s*=\s*TRUE", info),
                    f"{label}: {symbol} is legendary or mythical")
            item = "ITEM_" + constant_name(mon["item"])
            require(item in items, f"{label}: unknown engine held item {item}")
            if "ability" in mon:
                ability = "ABILITY_" + constant_name(mon["ability"])
                slots = re.search(r"\.abilities\s*=\s*\{([^}]+)\}", info)
                require(ability in gen4_abilities and slots is not None
                        and ability in [slot.strip() for slot in slots[1].split(",")[:2]],
                        f"{label}: {symbol} cannot have {ability} in Gen IV")
            learnable = learnsets.get(symbol.removeprefix("SPECIES_"), ())
            for name in mon["moves"]:
                move = "MOVE_" + constant_name(name)
                require(move in gen4_moves, f"{label}: unknown engine Gen IV move {move}")
                require(move in learnable, f"{label}: {symbol} cannot learn {move} by Gen IV")
    return species


def campaign_rosters(root=ROOT):
    """Apply M5 team changes to a fresh copy. The final slot is the scaled ace."""
    data = json.loads((root / CAMPAIGN).read_text())
    leaders = {t["name"]: t["teams"] for t in data["trainers"]}
    sinnoh = {t["encounter"]: t["teams"] for t in data["sinnoh_trainers"]}
    leaders["Falkner"][1] = [163, 84, 17]
    leaders["Pryce"][:2] = [[86, 221], [86, 87, 221]]
    leaders["Sabrina"][1] = [97, 122, 65]
    leaders["Blue"][:] = [[103, 18], [103, 112, 59], [103, 112, 130, 59],
                          [103, 112, 130, 59, 18], [103, 112, 130, 59, 68, 18]]
    for name, ace in (("Morty", 94), ("Chuck", 62), ("Jasmine", 208), ("Clair", 230),
                      ("Misty", 121), ("Surge", 26), ("Erika", 45), ("Sabrina", 65),
                      ("Blaine", 59), ("Archer", 229), ("Koga", 169), ("Bruno", 68)):
        for team in leaders[name]:
            team[-1] = ace
    for team in leaders["Lance"]:
        if 149 in team:
            team.remove(149)
            team.append(149)
        else:
            team[-1] = 149
    for team in leaders["Red"]:
        team[:] = [131, 143, 3, 6, 9, 25]
    # Keep the frozen M4 teams intact. Each commander has one signature ace.
    sinnoh["MARS_WINDWORKS"][2:] = [[42, 436, 432], [42, 437, 432], [169, 437, 469, 432]]
    sinnoh["JUPITER_ETERNA"][2:] = [[42, 436, 435], [42, 430, 435], [169, 437, 430, 435]]
    for team in sinnoh["CYRUS_DISTORTION"]:
        team[:] = [229, 430, 130, 169, 461]
    for name, ace, companion in (("BERTHA", 464, 450), ("FLINT", 467, 392), ("LUCIAN", 475, 437)):
        for team in sinnoh[name]:
            if ace in team:
                team.remove(ace)
            team[-1:] = [companion, ace]
    return data


def league_rosters(campaign, hoenn):
    """Cover every species in every obtainable League tier, including Mt. Silver."""
    league = {}
    for trainer in campaign["trainers"] + campaign["sinnoh_trainers"] + hoenn["trainers"]:
        if trainer["role"] not in ("elite", "champion", "red"):
            continue
        name = trainer["name"]
        symbol = ("HORIZON_SINNOH_" + trainer["encounter"] if "encounter" in trainer
                  else "HORIZON_KANTO_RED" if name == "Red" else name.upper())
        require(symbol in LEAGUE and symbol not in league, f"{name}: invalid League binding")
        league[symbol] = trainer
        expected = {dex for team in trainer["teams"][2:] for dex in team}
        seen = set()
        for row in trainer.get("league_sets", []):
            fields(row, "dex item moves", name)
            dex, moves = row["dex"], row["moves"]
            require(integer(dex, 1, 493) and dex in expected - seen, f"{name}: unexpected League species {dex}")
            seen.add(dex)
            require(identifier(row["item"]) and row["item"].upper() != "NONE", f"{name}: missing held item")
            require(isinstance(moves, list) and len(moves) == 4 and all(map(identifier, moves))
                    and len(set(map(constant_name, moves))) == 4, f"{name}: expected four distinct League moves")
        require(seen == expected, f"{name}: missing League sets for {sorted(expected - seen)}")
    require(set(league) == set(LEAGUE), "Incomplete regional League roster")
    return league


def render_league_sets(league, species, world):
    # A species can change slots across tiers, or play different roles for
    # two bosses. Key on the trainer and the resolved species, never the slot.
    lines = []
    for name, entries in (
        ("League", (("TRAINER_" + s, row) for s in LEAGUE for row in league[s]["league_sets"])),
        ("Defense", ((world_symbol(t), row) for t in sorted(world["trainers"], key=world_symbol)
                     for row in t.get("defense_sets", ()))),
    ):
        lines += [f"static const struct HorizonLeagueSet s{name}Sets[] =", "{"]
        for symbol, row in entries:
            moves = ", ".join("MOVE_" + constant_name(m) for m in row["moves"])
            lines.append(f"    {{{symbol}, {species[row['dex']]}, ITEM_{constant_name(row['item'])},")
            lines.append(f"     {{{moves}}}}},")
        lines += ["};", ""]
    return "\n".join(lines)


def install_campaign_teams(tree, root):
    if __package__:
        from . import gba_gen_trainers
    else:
        import gba_gen_trainers
    (tree / "include/horizon_gba_trainers_data.h").write_text(gba_gen_trainers.render(campaign_rosters(root)))
    # Keep the partner IDs and portraits. The partner factory scales the levels
    # and assigns the last slot from the player's saved Sinnoh starter choice.
    path = tree / "src/data/battle_partners.party"
    body = path.read_text()
    for symbol, party in (
        ("ASSISTANT", """Clefairy
Level: 10
- Pound
- Encore
- Sing
- Double Slap

Turtwig
Level: 10
- Tackle
- Withdraw
- Absorb"""),
        ("BARRY", """Munchlax
Level: 40
- Body Slam
- Bite
- Screech
- Stockpile

Staraptor
Level: 41
- Fly
- Close Combat
- Quick Attack
- U-turn

Infernape
Level: 42
- Flame Wheel
- Close Combat
- Mach Punch
- Aerial Ace"""),
    ):
        pattern = rf"(^=== PARTNER_HORIZON_{symbol} ===\n.*?^AI: [^\n]+\n\n).*?(?=^=== |\Z)"
        body, count = re.subn(pattern, r"\1" + party + "\n\n", body, flags=re.M | re.S)
        require(count == 1, f"Missing or duplicate {symbol} partner")
    path.write_text(body)


def emit_world_trainers_party(tree, root=ROOT):
    install_campaign_teams(tree, root)
    world, hoenn = read_data(root)
    league = league_rosters(campaign_rosters(root), hoenn)
    species = validate_engine_parties(tree, world, league)
    (tree / "include/horizon_m5_league_sets.h").write_text(render_league_sets(league, species, world))
    tournament = render_party(world, species)
    release = tree / "src/data/trainers.party"
    control = tree / "test/battle/trainer_control.party"
    release_body, control_body = release.read_text(), control.read_text()
    release_parties, control_parties = split_parties(release_body), split_parties(control_body)
    gym_rematches = [f"{trainer['trainer'][:-1]}{tier}"
                    for trainer in hoenn["trainers"] if trainer["role"] == "gym" for tier in range(2, 6)]
    # Exercise the actual endgame and rival templates in native party tests.
    bosses = [name for name in release_parties if name in {"TRAINER_STEVEN", "TRAINER_ARCHIE"}
              or name.startswith(("TRAINER_MAXIE_", "TRAINER_WALLY_", "TRAINER_MAY_ROUTE_",
                                  "TRAINER_BRENDAN_ROUTE_", "TRAINER_MAY_RUSTBORO_", "TRAINER_BRENDAN_RUSTBORO_",
                                  "TRAINER_MAY_LILYCOVE_", "TRAINER_BRENDAN_LILYCOVE_"))]
    for symbol in [trainer["trainer"] for trainer in hoenn["trainers"]] + gym_rematches + bosses:
        require(symbol in release_parties, f"Missing Hoenn trainer {symbol} in engine")
        if symbol not in control_parties:
            control_body += f"\n=== {symbol} ===\n{release_parties[symbol]}"

    outputs = {}
    for path, body in ((release, release_body), (control, control_body)):
        parties = split_parties(body)
        require(not any(world_symbol(trainer) in parties for trainer in world["trainers"]),
                f"{path.name}: World Championship parties already present")
        for name in LEAGUE:
            symbol = "TRAINER_" + name
            require(symbol in parties, f"{path.name}: missing regional league trainer {symbol}")
            header = f"=== {symbol} ===\n"
            original = parties[symbol]
            updated, count = re.subn(
                r"^AI: ([^\n]*)$",
                lambda line: "AI: " + " / ".join(dict.fromkeys((*LEAGUE_AI, *line[1].split(" / ")))),
                original, flags=re.M,
            )
            require(count == 1, f"{path.name}: expected an AI definition for {symbol}")
            if name == "HORIZON_SINNOH_CYNTHIA":
                updated, count = re.subn(r"^Pic: [^\n]+$", "Pic: Horizon Cynthia", updated, flags=re.M)
                require(count == 1, f"{path.name}: expected Cynthia's regional trainer picture")
            body = body.replace(header + original, header + updated, 1)
        outputs[path] = body.rstrip() + "\n\n" + tournament
    for path, body in outputs.items():
        path.write_text(body, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the committed header")
    args = parser.parse_args()
    try:
        generated = render(*read_data(ROOT)).encode("utf-8")
        output = ROOT / OUTPUT
        if args.check:
            require(output.is_file() and output.read_bytes() == generated,
                    f"{OUTPUT} is stale. Run {Path(__file__).name}.")
        else:
            output.write_bytes(generated)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"M5 trainer data: {exc}\n")


if __name__ == "__main__":
    main()
