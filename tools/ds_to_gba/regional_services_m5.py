"""Bind M5 services to existing actors without renumbering map objects."""

import re

# The first target at each tier corresponds to 0, 1, 2, 4, 6 and 8 badges.
MART_TIERS = {
    5: ("POKE_BALL", "POTION", "ANTIDOTE", "PARALYZE_HEAL", "AWAKENING"),
    9: ("BURN_HEAL", "ICE_HEAL", "ESCAPE_ROPE", "REPEL"),
    13: ("GREAT_BALL", "SUPER_POTION"),
    21: ("HYPER_POTION", "REVIVE", "SUPER_REPEL", "LINKING_CORD", "NET_BALL", "DIVE_BALL"),
    29: ("ULTRA_BALL", "FULL_HEAL", "MAX_REPEL", "DUSK_BALL", "QUICK_BALL", "TIMER_BALL"),
    37: ("MAX_POTION", "FULL_RESTORE", "REPEAT_BALL", "LUXURY_BALL"),
}

DAY_CARE = "HorizonM5_DayCare"
NAME_RATER = "SlateportCity_NameRatersHouse_EventScript_NameRater"
REMINDER = "HorizonM5_MoveReminder"
BIKE = "HorizonM92_BikeClerk"
SERVICES = {
    "horizon_m83_kanto": {
        "HorizonM83_CERULEAN_CITY_HOUSE4_Resident1": REMINDER,
        "HorizonM83_CERULEAN_CITY_BIKE_SHOP_Resident1": BIKE,
        "HorizonM83_LAVENDER_TOWN_HOUSE2_Resident1": NAME_RATER,
        "HorizonM83_ROUTE5_POKEMON_DAY_CARE_Resident1": DAY_CARE,
    },
    "horizon_m84_johto": {
        "HorizonM84_JOHTO_GOLDENROD_CITY_Resident3": NAME_RATER,
        "HorizonM84_JOHTO_ROUTE34_DAY_CARE_Resident1": DAY_CARE,
        "HorizonM84_JOHTO_ROUTE34_DAY_CARE_Resident2": DAY_CARE,
    },
    "horizon_m85_sinnoh": {
        "HorizonM85_CYCLE_SHOP_Resident1": BIKE,
        "HorizonM85_ETERNA_CITY_CONDOMINIUMS_1F_Resident1": NAME_RATER,
        "HorizonM85_POKEMON_DAY_CARE_Resident1": DAY_CARE,
        "HorizonM85_POKEMON_DAY_CARE_Resident2": DAY_CARE,
        "HorizonM85_PASTORIA_CITY_EAST_HOUSE_Resident1": REMINDER,
    },
    "horizon_johto_alpha": {"HorizonM2b_Clerk": "HorizonM5_Mart"},
    "horizon_kanto": {"HorizonKanto_Mart": "HorizonM5_Mart"},
    "horizon_sinnoh": {"HorizonSinnoh_Mart": "HorizonM5_Mart"},
}


def replace(path, old, new, count=1):
    text = path.read_text()
    if text.count(old) != count:
        raise ValueError(f"{path}: expected {count} occurrence(s) of {old!r}")
    path.write_text(text.replace(old, new))


def dispatch(path, label, commands):
    anchor = label + "::\n"
    replace(path, anchor, anchor + "\t.ifdef HorizonM5Enabled\n" + commands + "\t.endif\n")


def mart():
    result = ["HorizonM5_Mart::", "\tlock", "\tfaceplayer", "\tspecialvar VAR_RESULT, HorizonM5_MartTarget"]
    for target in reversed(list(MART_TIERS)[1:]):
        result.append(f"\tgoto_if_ge VAR_RESULT, {target}, HorizonM5_Shop{target}")
    items = []
    for target, added in MART_TIERS.items():
        items.extend(added)
        result.extend([f"HorizonM5_Shop{target}:", f"\tpokemart HorizonM5_Stock{target}", "\trelease", "\tend",
                       "\t.align 2", f"HorizonM5_Stock{target}::", "\t.2byte " + ", ".join("ITEM_" + i for i in items),
                       "\tpokemartlistend"])
    return "\n".join(result)


GYMS = ("RustboroCity_Gym", "DewfordTown_Gym", "MauvilleCity_Gym", "LavaridgeTown_Gym_1F",
        "PetalburgCity_Gym", "FortreeCity_Gym", "MossdeepCity_Gym", "SootopolisCity_Gym_1F")


def rematches(tree):
    # Ask immediately after the unclaimed TM check. Wattson gives Thunderbolt
    # outside the Gym. His completed quest line belongs on the decline path.
    for gym in GYMS:
        path = tree / "data/maps" / gym / "scripts.inc"
        src = path.read_text()
        if gym == "PetalburgCity_Gym":
            old = "\tcase 8, PetalburgCity_Gym_EventScript_NormanRematch\n"
            if src.count(old) != 1:
                raise ValueError(f"{gym}: missing Norman rematch case")
            src = src.replace(old, "\t.ifdef HorizonM5Enabled\n" + old.replace("Rematch", "PostBattle")
                              + "\t.else\n" + old + "\t.endif\n")
            target = "PetalburgCity_Gym_EventScript_NormanRematch"
        else:
            branch = re.search(r"\tspecialvar VAR_RESULT, ShouldTryRematchBattle\n"
                               r"\tgoto_if_eq VAR_RESULT, TRUE, (\w+Rematch)\n"
                               r"(?=\tgoto_if_unset FLAG_RECEIVED_TM_)", src)
            if not branch:
                raise ValueError(f"{gym}: expected a TM check immediately after the rematch roll")
            target = branch[1]
            src = src.replace(branch[0], "\t.ifndef HorizonM5Enabled\n" + branch[0] + "\t.endif\n")
        reward = re.search(r"\tgoto_if_unset FLAG_RECEIVED_TM_\w+, (\w+)\n", src)
        if not reward or target + "::" not in src:
            raise ValueError(f"{gym}: missing post-victory branch")
        # The victory path shares Roxanne's GiveRockTomb label. Put the
        # reminder on the retry edge only, before jumping to the native prize.
        retry = gym + "_HorizonRetryTM"
        src = (src[:reward.start()] + "\t.ifdef HorizonM5Enabled\n" + reward[0].replace(reward[1], retry)
               + "\tmsgbox HorizonM5_RematchPrompt, MSGBOX_YESNO\n"
               + f"\tgoto_if_eq VAR_RESULT, YES, {target}\n\t.else\n" + reward[0] + "\t.endif\n" + src[reward.end():])
        path.write_text(src + f"\n\t.ifdef HorizonM5Enabled\n{retry}::\n"
                        "\tmsgbox HorizonM5_RetryTM, MSGBOX_DEFAULT\n"
                        f"\tgoto {reward[1]}\n\t.endif\n")
        need = re.search(rf"{target}::\n\ttrainerbattle_rematch_double [^\n]+, (\w+RematchNeedTwoMons)\n", src)
        if not need:
            raise ValueError(f"{gym}: missing double rematch dialogue")
        dispatch(path, target, "\tspecial HasEnoughMonsForDoubleBattle\n"
                 f"\tgoto_if_eq VAR_RESULT, PLAYER_HAS_TWO_USABLE_MONS, {target}Ready\n"
                 f"\tmsgbox {need[1]}, MSGBOX_DEFAULT\n\trelease\n\tend\n{target}Ready:\n")


def hoenn_gifts(tree):
    select = "\tspecialvar VAR_0x8000, HorizonM4_HoennGift\n"
    replace(tree / "data/scripts/horizon_m4.inc", select, select + "\t.ifdef HorizonM5Enabled\n"
            "\tgoto_if_ne VAR_0x8000, ITEM_RARE_CANDY, HorizonM5_DeliverHM\n"
            "\tmsgbox HorizonM5_HoennCandy, MSGBOX_DEFAULT\nHorizonM5_DeliverHM:\n\t.endif\n")
    for room, anchor in (
        ("MossdeepCity_StevensHouse", "MossdeepCity_StevensHouse_EventScript_RetryDive::\n"),
        ("PetalburgCity_WallysHouse", "\tgoto_if_set FLAG_RECEIVED_HM_SURF, PetalburgCity_WallysHouse_EventScript_WallysDadDialogue\n"),
    ):
        replace(tree / "data/maps" / room / "scripts.inc", anchor,
                anchor + "\t.ifdef HorizonM5Enabled\n\tmsgbox HorizonM5_RetryHM, MSGBOX_DEFAULT\n\t.endif\n")


def install(tree):
    scripts = tree / "data/scripts"
    for filename, services in SERVICES.items():
        for label, target in services.items():
            dispatch(scripts / (filename + ".inc"), label, f"\tgoto {target}\n")
    replace(tree / "data/maps/Johto_BlackthornCity_MoveReminderHouse/map.json",
            '"Common_EventScript_MoveRelearner"', f'"{REMINDER}"')
    dispatch(tree / "data/maps/FallarborTown_MoveRelearnersHouse/scripts.inc",
             "FallarborTown_MoveRelearnersHouse_EventScript_MoveRelearner", f"\tgoto {REMINDER}\n")
    rematches(tree)
    hoenn_gifts(tree)
    # No regional copy of daycare.c, its payment logic or its Egg state.
    with (scripts / "horizon_world_championship.inc").open("a") as out:
        out.write(r"""
	.ifdef HorizonM5Enabled
HorizonM5_DayCare::
	specialvar VAR_RESULT, GetDaycareState
	goto_if_eq VAR_RESULT, DAYCARE_EGG_WAITING, Route117_EventScript_DaycareMan
	goto Route117_PokemonDayCare_EventScript_DaycareWoman
HorizonM5_HoennCandy::
	.string "You know this field skill already!\nTake a Rare Candy instead.$"
HorizonM5_RetryTM::
	.string "I still have your TM here.$"
HorizonM5_RetryHM::
	.string "I still have your HM here.$"
HorizonM5_RematchPrompt::
	.string "Ready for a rematch?\nBring two Pokémon for a Double Battle.$"
""" + mart() + "\n\t.endif\n")
