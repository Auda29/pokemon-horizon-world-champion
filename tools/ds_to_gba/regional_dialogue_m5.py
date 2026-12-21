"""Career-aware M5 dialogue on the existing regional script paths."""

import re
from .kanto_living_m5 import Dialogue
from .kanto_story import GIFTS
from .regional_services_m5 import replace

BIRCH = "LittlerootTown_ProfessorBirchsLab"
HOENN = {
    "LittlerootTown": {
        "PlayersHouse": "LITTLEROOT GUEST HOUSE",
        "BirchSomethingToShowYouAtLab": "BIRCH: Those sightings you registered for our Hoenn survey have turned up something curious! Bring your Pokédex over to the lab.",
    },
    "AbandonedShip_Corridors_B1F": {
        "DoorIsLocked": "The storage room is locked. You'll need the Ship Key.",
        "InsertedStorageKey": "You turned the Ship Key. It stuck in the lock, but the door opened.",
    },
    "Route101": {
        "YouSavedMe": "BIRCH: Whew! I went looking for wild Pokémon and one came looking for me!\n"
                      "Thanks for the rescue. Let's head straight back to my lab together.",
    },
    "PetalburgCity_Gym": {
        "NormanYoureHereWithYourPokemon": "NORMAN: Welcome to Petalburg Gym. I'm Norman, the Leader. "
                                         "I can see you've traveled a long way with that team.",
        "NormanGoCollectBadges": "NORMAN: Thanks for helping Wally. Head to Rustboro City and challenge Roxanne. "
                                 "Bring me four Hoenn Badges and we'll battle here.",
        "NormanGoToRustboro": "NORMAN: Your team has experience. My Gym still requires four Hoenn Badges. "
                              "Start with Roxanne in Rustboro City.",
        "NormanChallengeAfterFourBadges": "NORMAN: Well done against Roxanne! Come back with four Hoenn Badges for our match.",
        "YouHaveGottenStronger": "NORMAN: I can see the work you've put in. Show me four Hoenn Badges and we can battle.",
        "NormanIntro": "NORMAN: Four Hoenn Badges! You've earned a match with the Leader of Petalburg Gym. "
                       "Let's see what your team can do!",
    },
    "MauvilleCity_GameCorner": {
        "ExchangeCoinsForPrizes": "Welcome to the doll counter! Trade coins for a Secret Base doll.",
    },
    BIRCH: {
        "BirchAwayOnFieldwork": "Professor Birch is on Route 101, just north of Littleroot Town!",
        "BirchIsntOneForDeskWork": "Look for Birch's bag in the tall grass on Route 101, north of town.",
        "MightBeGoodIdeaToGoSeeRival": "BIRCH: Will you join our survey on Route 103, just north of Oldale Town?",
        "DontBeThatWay": "BIRCH: You can take your time getting there. Can we count on you for the survey?",
        "BirchRivalGoneHome": "BIRCH: Head north through Oldale Town to Route 103. My kid is counting wild Pokémon there.",
        "GetRivalToTeachYou": "BIRCH: Head north through Oldale Town to Route 103 and compare notes with my team.",
        "HeardYouBeatRivalTakePokedex": "BIRCH: I heard about your battle on Route 103! May I link your Pokédex to our Hoenn survey?",
        "ReceivedPokedex": "Hoenn field research registered in your Pokédex!",
        "ExplainPokedex": "BIRCH: Your entries tell us where each Pokémon lives. A single sighting can change our whole map of a habitat.",
        "MayGotPokedexTooTakeThese": "MAY: We're working on the same survey now! Take these for the road.",
        "BrendanGotPokedexTooTakeThese": "BRENDAN: So you're on the survey too! Here, I've got a few spares.",
        "OtherRegionsUpgradeToNational": "BIRCH: Our Hoenn field report is complete! Your Pokédex let us compare sightings across regions. Look how far some of these Pokémon travel!",
        "MayUpgradeSoCool": "MAY: Look! The same Pokémon we saw on Route 103 lives overseas too!",
        "BrendanYouCanThankMe": "BRENDAN: See those tracks on the coast? I spent three days following them for that report!",
        "PokedexUpgradedToNational": "The Hoenn survey results were added to your Pokédex!",
    },
    "Route103": {
        "MayTimeToHeadBack": "MAY: Look at how your partner trusts you! Let's take our notes back to Dad's lab in Littleroot.",
        "BrendanTimeToHeadBack": "BRENDAN: Now that's teamwork! Let's head back to Dad's lab in Littleroot with our notes.",
        "MayLetsBattle": "MAY: Dad told me you'd be here. Let's see how you and your new partner battle together!",
        "BrendanLetsBattle": "BRENDAN: So that's your partner from Dad's lab! Ready for a battle here on Route 103?",
    },
    "RustboroCity": {
        "MayImNotGoingToLose": "MAY: All that training in the woods paid off. I'm ready for you!",
        "BrendanIWontGoEasy": "BRENDAN: Show me what you've picked up on the road! I won't go easy!",
        "MayMrBrineyHint": "MAY: Need a boat? Mr. Briney lives in a cottage by the water on Route 104. He's a sailor who knows every wave.",
        "BrendanMrBrineyHint": "BRENDAN: If you're headed out to sea, talk to Mr. Briney in the cottage on Route 104. He used to sail the world.",
    },
    "RustboroCity_PokemonSchool": {
        "ScottMetAlreadyCut": "SCOTT: We met in Petalburg! I'm scouting talented Trainers. The Cutter in town can show you Cut. With the Stone Badge you can clear thin trees here.",
    },
    "Route118": {
        "CanCrossRiversWithSurf": "Once you've learned Surf, the Balance Badge lets you cross Hoenn's rivers. Just face the water.",
    },
    "SlateportCity_Harbor": {
        "TeamAquaLeftNeedDive": "STERN: Team Aqua slipped away in the sub! To follow them, you'll need Dive and the Mind Badge. Ask in Mossdeep.",
        "NeedDiveToCatchSub": "STERN: Look for dark water. With Dive and the Mind Badge, you can follow the sub beneath the waves.",
    },
    "MeteorFalls_StevensCave": {
        "ShouldKnowHowGoodIAmExpectWorst": "STEVEN: A rare find! A challenger all the way out here in Meteor Falls.\n"
                                          "I'm a former Hoenn Champion. Wallace holds the League title now.\n"
                                          "I've found a few gems since we last battled side by side. Care to see them?",
    },
    "EverGrandeCity_ChampionsRoom": {
        "IntroSpeech": "WALLACE: Welcome! I am Wallace, the reigning Hoenn League Champion.\n"
                       "Every tide brings a fresh challenge. Shall we begin?",
        "RegionalChampion": "WALLACE: A Regional Champion! As Hoenn League Champion, I accept your challenge. "
                            "Show me how your team moves!",
        "WorldChampion": "WALLACE: Welcome, World Champion. Tonight I defend my Hoenn League title. Shall we dance?",
        "WallaceComeWithMe": "WALLACE: Come with me, Champion. The Hall of Fame awaits your team.",
    },
}
CONTEST = {
    "ExplainLinkContest": "For a Link Contest, agree on the same mode and category with the other entrants before you register.",
    "ExplainEMode": "E-Mode accepts two to four linked entrants. Local Trainers fill any open places in the lineup.",
    "ExplainGMode": "G-Mode is for four linked entrants. All four must select the same Contest category.",
}


def install_hoenn(tree, replace_dialogue):
    maps = tree / "data/maps"
    lab = maps / BIRCH / "scripts.inc"
    survey = "\tmsgbox LittlerootTown_ProfessorBirchsLab_Text_MightBeGoodIdeaToGoSeeRival, MSGBOX_YESNO\n"
    source = lab.read_text()
    event = BIRCH + "_EventScript_"
    # Go straight from the optional nickname to the survey assignment.
    replace(lab, source[source.index(survey):source.index(event + "AgreeToSeeRival::")],
            "\tcheckplayergender\n\tcall_if_eq VAR_RESULT, MALE, HorizonM8_BirchMay\n"
            "\tcall_if_eq VAR_RESULT, FEMALE, HorizonM8_BirchBrendan\n")
    replace(lab, source[source.index(event + "DeclineSeeingRival::"):source.index(event + "GivePokedexEvent::")], "")
    slot = "\tspecialvar VAR_0x8004, HorizonEntry_FindHoennStarterPartySlot\n"
    replace(lab, slot, "\tcall_if_eq VAR_HORIZON_HOENN_STARTER_STATUS, 2, HorizonM8_Stored\n" + slot)
    for rival, full in (("May", "OhYourBagsFull"), ("Brendan", "HeyYourBagsFull")):
        replace(lab, f"\tmsgbox {BIRCH}_Text_{full}, MSGBOX_DEFAULT\n",
                "\tsetvar VAR_HORIZON_BIRCH_PENDING, TRUE\n\tmsgbox HorizonM8_Text_BirchPending, MSGBOX_DEFAULT\n")
    greeting = "\tcall HorizonM5_ProfessorGreeting\n"
    replace(lab, greeting, greeting + """	goto_if_eq VAR_HORIZON_BIRCH_PENDING, TRUE, HorizonM8_BirchRetry
	goto_if_eq VAR_BIRCH_LAB_STATE, 3, HorizonM8_BirchSurvey
	goto_if_set FLAG_BADGE01_GET, HorizonM8_BirchContinue
	call_if_eq VAR_BIRCH_LAB_STATE, 5, HorizonM8_BirchRoad
HorizonM8_BirchContinue:
""")
    for rival in ("May", "Brendan"):
        for room, suffix in (("Route103", "LetsBattle"), ("RustboroCity", "HiLetsRegister")):
            anchor = f"\tmsgbox {room}_Text_{rival}{suffix}, MSGBOX_DEFAULT\n"
            replace(maps / room / "scripts.inc", anchor,
                    f"\tcall_if_lt VAR_LITTLEROOT_RIVAL_STATE, 3, HorizonM8_Meet{rival}\n" + anchor)
    gym = maps / "PetalburgCity_Gym/scripts.inc"
    for text in ("NormanYoureHereWithYourPokemon", "NormanGoToRustboro"):
        anchor = f"\tmsgbox PetalburgCity_Gym_Text_{text}, MSGBOX_DEFAULT\n"
        replace(gym, anchor, "\tcall HorizonM8_NormanWelcome\n" + anchor)

    dialogue = Dialogue(tree)
    tables = {f"maps/{room}/scripts.inc": (room + "_Text_", rows) for room, rows in HOENN.items()}
    for floor in (1, 2):
        rows = {"BrendanWhoAreYou": "BRENDAN: Oh, you're the guest Dad mentioned! I'd love to hear about your team, but I promised to help him in the field. See you there!"}
        if floor == 1:
            rows["DoYouHavePokemon"] = "How do your Pokémon like Hoenn so far?"
        else:
            rows["MayWhoAreYou"] = "MAY: You're staying next door! Dad said a visiting Trainer was coming. Oh, I'm late for our survey! See you out there!"
        tables[f"maps/LittlerootTown_MaysHouse_{floor}F/scripts.inc"] = (f"RivalsHouse_{floor}F_Text_", rows)
    tables["scripts/safari_zone.inc"] = ("SafariZone_South_Text_", {
        "AreaOffLimits1": "I'm setting fence posts. Please stay on this side until we're done.",
        "AreaOffLimits2": "This path is closed. I'm checking for nests before we lay the stones.",
    })
    # Split the greeting only. Each counter still checks for the Coin Case
    # and dispatches to its own native menu, prices and exchange routines.
    corner = maps / "MauvilleCity_GameCorner/scripts.inc"
    start = "MauvilleCity_GameCorner_EventScript_PrizeCornerTMs::\n\tlock\n\tfaceplayer\n\tmsgbox "
    replace(corner, start + "MauvilleCity_GameCorner_Text_ExchangeCoinsForPrizes", start + "HorizonM104_TMText")
    dialogue.text("HorizonM104_TMText", "I exchange coins for TMs. Looking for a new move for your team?")
    with corner.open("a") as out:
        out.write("\n\t.ifdef HorizonM5Enabled\n" + dialogue.scripts[-1] + "\n\t.endif\n")
    tables["scripts/contest_hall.inc"] = ("LilycoveCity_ContestLobby_Text_", CONTEST)
    for name, (prefix, rows) in tables.items():
        path = tree / "data" / name
        source = path.read_text()
        for suffix, value in rows.items():
            label = prefix + suffix
            dialogue.text(label, value)
            source = replace_dialogue(source, label, dialogue.texts[label])
        path.write_text(source)
    replace(tree / "src/data/credits.h", '_("POKéMON EMERALD VERSION")', '_("POKéMON HORIZON")')
    items = tree / "src/data/items.h"
    text = items.read_text()
    for item, name in (("STORAGE_KEY", "Ship Key"), ("HORIZON_SINNOH_STORAGE_KEY", "Depot Key"),
                       ("HORIZON_SECRET_POTION", "Amphy Remedy"), ("HORIZON_SINNOH_SECRET_POTION", "Duck Remedy")):
        pattern = rf'(\[ITEM_{item}\] =\s+{{\s+\.name = ITEM_NAME\(")(?:SecretPotion|Storage Key)'
        text, count = re.subn(pattern, rf'\g<1>{name}', text)
        if count != 1:
            raise ValueError(f"{item}: expected one shared item name")
    items.write_text(text)
    return dialogue.max_width


KANTO_CANDY = {
    "RockSmash": "HIKER: You know Rock Smash already! Take a Rare Candy for the climb.",
    "Cut": "CAPTAIN: A steady hand with Cut, eh? Take this Rare Candy for your crew.",
    "Fly": "You already know Fly! Take a Rare Candy instead. The Thunder Badge clears you to fly in Kanto.",
    "Strength": "WARDEN: You know Strength? Then the boulders can wait. Here's a Rare Candy.",
    "Surf": "FISHERMAN: You can Surf already? Here, I keep a Rare Candy in my tackle box.",
    "Waterfall": "SAILOR: You can ride a Waterfall? Take this Rare Candy for the trip upstream!",
    "RockClimb": "OAK: You know Rock Climb already! Take a Rare Candy instead. The Earth Badge lets you climb here.",
}


def install(tree):
    scripts = tree / "data/scripts"
    dialogue = Dialogue(tree)
    branches = []

    def before(file, anchor, code):
        replace(scripts / ("horizon_" + file + ".inc"), anchor, code + anchor)

    def branch(name, value, end="end", kind="NPC"):
        label = "HorizonM97_" + name
        dialogue.text(label + "Text", value)
        branches.append(f"{label}::\n\tmsgbox {label}Text, MSGBOX_{kind}\n\t{end}\n")

    def sinnoh(bit, target):
        return (f"\tsetvar VAR_0x8004, {bit}\n\tspecialvar VAR_RESULT, HorizonM5_GetSinnohStoryFlag\n"
                f"\tgoto_if_eq VAR_RESULT, TRUE, HorizonM97_{target}\n")

    # Preserve the home professor's Travel Pass offer and the first handoff.
    leave = "goto HorizonM2b_Release"
    before("johto_alpha", "\tmsgbox HorizonM2b_Text_ElmViolet, MSGBOX_DEFAULT\n",
           "\tjohto_if_flag HORIZON_M2B_FLAG_TOGEPI_EGG, HorizonM97_ElmTogepi\n"
           "\tjohto_if_flag HORIZON_M2B_FLAG_PICKUP_CALL, HorizonM97_ElmBadge\n"
           "\tspecialvar VAR_RESULT, HorizonM2b_HasZephyrBadge\n"
           "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM97_ElmRoost\n")
    branch("ElmRoost", "ELM: Make room in your Bag and see Falkner for the Roost TM.", leave, "DEFAULT")
    branch("ElmTogepi", "ELM: How is the Egg my aide gave you? Togepi will know your voice by the time it hatches!", leave, "DEFAULT")
    branch("ElmBadge", "ELM: A Zephyr Badge already! My aide has an Egg for you at Violet City's Poké Mart.", leave, "DEFAULT")
    before("johto_alpha", "\tsetvar VAR_0x8004, HORIZON_M2B_FLAG_MYSTERY_EGG\n"
           "\tspecialvar VAR_RESULT, HorizonM2b_GetStoryFlag\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_OakWait\n",
           "\tjohto_if_flag HORIZON_M2B_FLAG_TOGEPI_EGG, HorizonM97_OakTogepi\n"
           "\tjohto_if_flag HORIZON_ENTRY_PROLOGUE, HorizonM97_OakDelivered\n")
    branch("OakDelivered", "OAK: Elm has the Mystery Egg now. I can't wait to read his notes on that shell.", "return", "DEFAULT")
    branch("OakTogepi", "OAK: Elm tells me his aide trusted you with Togepi's Egg. You've given us quite a story to tell!", "return", "DEFAULT")
    before("johto_story", "\tjohto_if_flag HORIZON_M4_FLAG_RAGE, HorizonM4_RageDone\n",
           "\tjohto_if_flag HORIZON_M4_FLAG_SIGNAL, HorizonM97_QuietLake\n")
    branch("QuietLake", "LANCE: Listen. Just the waves. The transmitter is silent and Mahogany Gym is open again.", leave, "DEFAULT")
    before("m84b_johto", "\tmsgbox HorizonM4_Text_BeastsDone, MSGBOX_DEFAULT\n",
           "\tgoto_if_set FLAG_HORIZON_SUICUNE_CAUGHT, HorizonM97_Suicune\n")
    branches.append("""HorizonM97_Suicune:
	goto_if_unset FLAG_HORIZON_RAIKOU_CAUGHT, HorizonM97_StillSearching
	goto_if_set FLAG_HORIZON_ENTEI_CAUGHT, HorizonM97_ThreeBeasts
""")
    branch("StillSearching", "EUSINE: Suicune chose you! Let's see whose tracks are still out there.",
           "call HorizonM93_TrackingRemaining\n\t" + leave, "DEFAULT")
    branch("ThreeBeasts", "EUSINE: All three chose to travel with you. I used to wonder where they ran. Now I wonder what they saw in you.", leave, "DEFAULT")
    before("m83_kanto", "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM83_POWER_PLANT_Resident2_Repaired\n",
           "\tgoto_if_set FLAG_HORIZON_ZAPDOS_CAUGHT, HorizonM97_Zapdos\n")
    branch("Zapdos", "That last flash was Zapdos leaving with you! My meter finally stopped jumping.")
    for gift, *_ in GIFTS:
        dialogue.text(f"HorizonM97_{gift}CandyText", KANTO_CANDY[gift])
    before("opening_m8", "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM8_HoennHostAfterRescue\n",
           "\tgoto_if_set FLAG_BADGE01_GET, HorizonM97_HostStone\n")
    branch("HostStone", "HOST: I still remember when you brought that Stone Badge home. Let your team rest a while.",
           "goto HorizonM5_FinishGuestGreeting", "DEFAULT")
    before("m3", "\tmsgbox HorizonM3_Text_BarryAfterBattle, MSGBOX_DEFAULT\n", sinnoh(228, "Barry"))
    branch("Barry", "BARRY: Remember our first match at the lake? Next time, I'm setting the pace! Last one to the League owes me lunch.",
           "goto HorizonM3_EndInteraction", "DEFAULT")
    case = "HorizonM3_LakeStarter::\n\tlock\n\tfaceplayer\n\tspecialvar VAR_RESULT, HorizonM3_StarterState\n"
    replace(scripts / "horizon_m3.inc", case + "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM3_EndInteraction\n",
            case + "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM97_Briefcase\n")
    branch("Briefcase", "The lining still bears the round mark of your partner's Poké Ball.", "goto HorizonM3_EndInteraction", "DEFAULT")
    before("sinnoh_campaign", "\tmsgbox HorizonSinnoh_RowanDebriefDoneText, MSGBOX_DEFAULT\n",
           sinnoh(203, "RowanLeague") + "\tsetvar VAR_0x8004, 7\n\tspecialvar VAR_RESULT, HorizonSinnoh_HasLocalBadge\n"
           "\tgoto_if_eq VAR_RESULT, TRUE, HorizonM97_RowanBeacon\n")
    for name, text in (("League", "ROWAN: Sinnoh Champion! I still have your very first report from Lake Verity."),
                       ("Beacon", "ROWAN: The Beacon Badge! Head north from Sunyshore for Victory Road and the Pokémon League.")):
        branch("Rowan" + name, text, "call HorizonM94_Orbs\n\treleaseall\n\tend", "DEFAULT")
    for i, words in ((1, "The summit is quiet. Ask Professor Rowan in Sandgem Town about the two Orbs."),
                     (4, "For Turnback Cave, follow Spring Path off Route 214 to Sendoff Spring.")):
        label = f"HorizonM85_SPEAR_PILLAR_Resident{i}::\n"
        replace(scripts / "horizon_m85_sinnoh.inc", label, label + sinnoh(199, f"Peak{i}"))
        branch(f"Peak{i}", words)
    before("m94_sinnoh", "\tmsgbox HorizonM94_SageText, MSGBOX_NPC\n", """	goto_if_unset FLAG_HORIZON_M94_ADAMANT, HorizonM97_AskRowan
	goto_if_unset FLAG_HORIZON_M94_LUSTROUS, HorizonM97_AskRowan
	goto_if_unset FLAG_HORIZON_DIALGA_CAUGHT, HorizonM97_West
	goto_if_unset FLAG_HORIZON_PALKIA_CAUGHT, HorizonM97_East
	goto HorizonM97_Still
HorizonM97_AskRowan:
""")
    branch("West", "Your Orbs are shining. Dialga waits at the western rift.")
    branch("East", "Dialga travels with you. Palkia waits at the eastern rift.")
    branch("Still", "Time and space are still. Both Dialga and Palkia have answered you.")
    with (scripts / "horizon_world_championship.inc").open("a") as out:
        out.write("\n\t.ifdef HorizonM5Enabled\n" + "".join(branches) + "\n".join(dialogue.scripts) + "\n\t.endif\n")
    return dialogue.max_width
