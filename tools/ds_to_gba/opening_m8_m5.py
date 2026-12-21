"""Stage M8.2's opening maps and dialogue after the M5 layout conversions."""

import json
from pathlib import Path
import re
from struct import unpack_from

from .kanto_story import replace_text
from .m3 import object_event
from .pilot import append, write_json

OAK_TABLE = (("Bulbasaur", 8), ("Charmander", 10), ("Squirtle", 9))
ELM_TABLE = (("Chikorita", 8), ("Cyndaquil", 9), ("Totodile", 10))
TABLE_FLAGS = ("FLAG_TEMP_18", "FLAG_TEMP_19", "FLAG_TEMP_1A")
JOHTO_THEFT = 219

NEW_BARK_SIGNS = (
    (10, 14, "NewBarkSign"),
    (9, 9, "ElmLabSign"),
    (17, 11, "NewBarkHouseSign"),
    (12, 21, "ElmHouseSign"),
)


def read(path):
    return json.loads(path.read_text())


def set_dialogue(path, label, *lines):
    source = path.read_text()
    pattern = rf"(?m)^{label}::?[^\n]*\n(?:[\t ].*\n)+"
    start = re.search(pattern, source)
    if start is None or ".string " not in start[0]:
        raise ValueError(f"{path.name} is missing the dialogue {label}")
    text = "".join(f'\t.string "{line}"\n' for line in lines)
    path.write_text(source[:start.start()] + f"{label}::\n" + text + source[start.end():])


def sign(x, y, label):
    return dict(type="sign", x=x, y=y, elevation=0,
                player_facing_dir="BG_EVENT_PLAYER_FACING_ANY", script="HorizonM8_" + label)


def change_map(tree, name, edit):
    path = tree / "data/maps" / name / "map.json"
    room = read(path)
    edit(room)
    write_json(path, room)


def set_actor_script(room, original, script):
    actor = next(actor for actor in room["object_events"] if actor["script"] == original)
    actor["script"] = script


def validate_elm_table(tree, room):
    layouts = read(tree / "data/layouts/layouts.json")["layouts"]
    layout = next(layout for layout in layouts if layout["id"] == room["layout"])
    blocks = (tree / layout["blockdata_filepath"]).read_bytes()
    width = layout["width"]
    for index, (_, x) in enumerate(ELM_TABLE):
        machine = unpack_from("<H", blocks, 2 * (width * 4 + x))[0]
        approach = unpack_from("<H", blocks, 2 * (width * 5 + x))[0]
        if machine & 0x3FF != 0x2A8 + index or approach & 0xC00:
            raise ValueError(f"Elm's native starter slot at ({x}, 4) has moved")


def install_maps(tree):
    variables = tree / "include/constants/vars.h"
    for slot, receipt in (("4083", "SHOES_HANDOFF"), ("408B", "OAK_BALLS"), ("4091", "BIRCH_PENDING")):
        replace_text(variables, f"VAR_UNUSED_0x{slot}", f"VAR_HORIZON_{receipt}")

    def departure(room, professor):
        for warp in room["warp_events"]:
            room["coord_events"].append(dict(type="trigger", x=warp["x"], y=warp["y"] - 1, elevation=0,
                                             var="VAR_TEMP_F", var_value="1", script=f"HorizonM8_{professor}Exit"))

    def oak_lab(room):
        departure(room, "Oak")
        for species, x in OAK_TABLE:
            ball = next(obj for obj in room["object_events"] if obj.get("local_id") == f"LOCALID_{species.upper()}_BALL")
            if (ball["x"], ball["y"]) != (x, 4):
                raise ValueError(f"Oak's {species} slot has moved")
            ball["script"] = f"HorizonM8_{species}Ball"
            ball["flag"] = f"FLAG_HIDE_HORIZON_{species.upper()}"
        silver = next(obj for obj in room["object_events"] if obj.get("local_id") == "LOCALID_HORIZON_KANTO_SILVER")
        silver.update(x=7, y=12, graphics_id="OBJ_EVENT_GFX_HORIZON_SILVER",
                      movement_type="MOVEMENT_TYPE_FACE_UP")

    def mentor(room):
        blue = next(obj for obj in room["object_events"] if obj["script"] == "HorizonKanto_Mentor")
        blue["local_id"] = "LOCALID_HORIZON_MENTOR"

    def elm_lab(room):
        departure(room, "Elm")
        validate_elm_table(tree, room)
        for species, x in ELM_TABLE:
            name = species.upper()
            ball = object_event(x, 4, "ITEM_BALL", f"HorizonM8_{species}Ball")
            ball.update(local_id=f"LOCALID_HORIZON_{name}", flag=f"FLAG_HIDE_HORIZON_{name}", elevation=0)
            room["object_events"].append(ball)

    def pallet(room):
        gardener = object_event(8, 15, "WOMAN_2", "HorizonM8_PalletGardener")
        gardener.update(movement_type="MOVEMENT_TYPE_LOOK_AROUND")
        walker = object_event(12, 13, "BOY_2", "HorizonM8_PalletWalker")
        walker.update(movement_type="MOVEMENT_TYPE_WANDER_UP_AND_DOWN", movement_range_y=1)
        room["object_events"].extend((gardener, walker))
        for entry in room["bg_events"]:
            entry["script"] = {
                "PalletTown_EventScript_OaksLabSign": "HorizonM8_OakLabSign",
                "PalletTown_EventScript_RivalsHouseSign": "HorizonM8_BlueHouseSign",
            }.get(entry["script"], entry["script"])

    def johto_resident(room, script, graphics, movement, radius_x, radius_y):
        actor = next(obj for obj in room["object_events"] if obj["script"] == f"HorizonM2b_{script}")
        actor.update(graphics_id=f"OBJ_EVENT_GFX_{graphics}", movement_type=f"MOVEMENT_TYPE_{movement}",
                     movement_range_x=radius_x, movement_range_y=radius_y)

    def new_bark(room):
        johto_resident(room, "NewBarkAdvice", "CAMPER", "WANDER_LEFT_AND_RIGHT", 1, 0)
        room["bg_events"].extend(sign(*entry) for entry in NEW_BARK_SIGNS)

    change_map(tree, "PalletTown_ProfessorOaksLab_Frlg", oak_lab)
    change_map(tree, "PalletTown_Frlg", pallet)
    change_map(tree, "Route22_Frlg", mentor)
    replace_text(tree / "data/maps/Route22_Frlg/scripts.inc", "Route22_Frlg_MapScripts::\n\t.byte 0",
                 "Route22_Frlg_MapScripts::\n"
                 "\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonM8_SyncMentor\n"
                 "\tmap_script MAP_SCRIPT_ON_RESUME, HorizonM8_SyncMentor\n\t.byte 0")
    change_map(tree, "Kanto_PalletTown_HorizonHouse_1F",
               lambda room: set_actor_script(room, "HorizonM3_Host", "HorizonM8_KantoHost"))
    change_map(tree, "Johto_NewBarkTown_ElmsLab", elm_lab)
    change_map(tree, "Johto_NewBarkTown", new_bark)
    change_map(tree, "Johto_NewBarkTown_ElmsHouse",
               lambda room: johto_resident(room, "ElmFamily", "WOMAN_3", "LOOK_AROUND", 0, 0))
    change_map(tree, "Johto_NewBarkTown_NeighborsHouse",
               lambda room: johto_resident(room, "Neighbor", "OLD_MAN", "WANDER_UP_AND_DOWN", 0, 1))
    change_map(tree, "Sinnoh_TwinleafTown_GuestHouse_1F",
               lambda room: set_actor_script(room, "HorizonM3_Host", "HorizonM8_TwinleafHost"))

    def lake_case(room):
        case = next(obj for obj in room["object_events"] if obj["script"] == "HorizonM3_LakeStarter")
        case["graphics_id"] = "OBJ_EVENT_GFX_BIRCHS_BAG"
        barry = next(obj for obj in room["object_events"] if obj["script"] == "HorizonM3_LakeBarry")
        barry["local_id"] = "LOCALID_HORIZON_LAKE_BARRY"

    change_map(tree, "Sinnoh_LakeVerity", lake_case)

    # Reuse the pre-step connection check, including a held direction at the edge.
    field = tree / "src/field_control_avatar.c"
    anchor = "    if (!HorizonM3_BlocksTransition(currentMap, destination))\n        return FALSE;\n"
    replace_text(field, anchor, anchor + """#ifdef HORIZON_M5_WORLD
    extern const u8 HorizonM8_PalletGuard[], HorizonM8_SinnohRedirect[];
    if (currentMap == MAP_PALLET_TOWN && destination == MAP_ROUTE1)
    {
        ScriptContext_SetupScript(HorizonM8_PalletGuard);
        return TRUE;
    }
    if (HorizonM5_IsOpeningExit(currentMap, destination))
    {
        ScriptContext_SetupScript(HorizonM8_SinnohRedirect);
        return TRUE;
    }
#endif
""")

    # Two independent maps may reuse the same temporary flags. They are cleared
    # on transition by the engine before the table scripts reconstruct them.
    flags = "\n".join(f"#define FLAG_HIDE_HORIZON_{species.upper()} {flag}"
                      for table in (OAK_TABLE, ELM_TABLE)
                      for (species, _), flag in zip(table, TABLE_FLAGS, strict=True))
    append(tree / "include/constants/flags.h", flags)
    path = tree / "data/scripts/horizon_m3_pallet.inc"
    replace_text(path, "MAP_SCRIPT_ON_TRANSITION, HorizonKanto_HideSilver",
                 "MAP_SCRIPT_ON_TRANSITION, HorizonM8_OakTableOnTransition")
    path = tree / "data/maps/Johto_NewBarkTown_ElmsLab/scripts.inc"
    replace_text(path, "\t.byte 0", "\tmap_script MAP_SCRIPT_ON_TRANSITION, HorizonM8_ElmTableOnTransition\n\t.byte 0")


def replace_selection(path, start, end, commands):
    source = path.read_text()
    first = source.index(start)
    last = source.index(end, first)
    if source[first:last].count("multichoice ") != 1:
        raise ValueError(f"Unexpected starter selection in {path.name}")
    path.write_text(source[:first] + commands + source[last:])


def install_indigo_dialogue(tree, path):
    replace_selection(path, "\tmessage HorizonM3_Text_OakChoose", "HorizonM3_DeliverOakStarter:",
                      "\tcall HorizonM8_OakCeremony\n\tmsgbox HorizonM3_Text_OakChoose, MSGBOX_DEFAULT\n"
                      "\tgoto HorizonM3_EndInteraction\n")
    award = "\tmsgbox HorizonM3_Text_ReceivedPass, MSGBOX_DEFAULT\n"
    replace_text(path, award, "\tplayfanfare MUS_OBTAIN_ITEM\n" + award + "\twaitfanfare\n")
    set_dialogue(path, "HorizonM3_Text_ReceivedPass",
                 r"Your Travel Pass is registered!\n", "All four ferry ports recognize it.$")
    replace_text(path, "\tmsgbox HorizonM3_Text_OakReceived, MSGBOX_DEFAULT\n\tgoto HorizonKanto_OakSilver",
                 "\tgoto HorizonM8_OakHandoff")
    replace_text(path, "\tmsgbox HorizonM3_Text_ReturnOffer, MSGBOX_YESNO",
                 "HorizonM8_GuestReturnOffer::\n\tmsgbox HorizonM3_Text_ReturnOffer, MSGBOX_YESNO")
    set_dialogue(path, "HorizonM3_Text_OakChoose",
                 r"OAK: See those three Poké Balls?\n",
                 "Choose one from the table.$")
    set_dialogue(path, "HorizonM3_Text_OakReceived",
                 r"The POKé BALL clicked open.\n",
                 "You received {STR_VAR_1}!$")
    set_dialogue(path, "HorizonM3_Text_GuestRest",
                 r"HOST: Welcome, traveling trainer.\n",
                 "Your team can rest here.$")

    campaign = tree / "data/scripts/horizon_kanto_campaign.inc"
    source = campaign.read_text()
    start = source.index("HorizonKanto_Text_OakSilver::")
    end = source.index("HorizonKanto_Text_RedVictory::", start)
    campaign.write_text(source[:start] + source[end:])
    set_dialogue(campaign, "HorizonKanto_Text_OakRevisit",
                 r"OAK: Your Travel Pass is valid.\n",
                 "Sail from VERMILION HARBOR.$")

    johto = tree / "data/scripts/horizon_johto_alpha.inc"
    replace_text(johto, "HorizonM2b_Mom::\n", "HorizonM2b_Mom::\n\tgoto HorizonM8_JohtoHost\n")
    replace_selection(johto, "\tmessage HorizonM2b_Text_Choose", "HorizonM2b_ElmDeliver:",
                      "\tcall HorizonM8_ElmCeremony\n\tmsgbox HorizonM2b_Text_Choose, MSGBOX_DEFAULT\n"
                      "\tgoto HorizonM2b_Release\n")
    for gift in ("MysteryEgg", "Pokedex", "AssistantEgg"):
        award = f"\tmsgbox HorizonM2b_Text_{gift}, MSGBOX_DEFAULT\n"
        replace_text(johto, award, "\tplayfanfare MUS_OBTAIN_ITEM\n" + award + "\twaitfanfare\n")
    replace_text(johto, "HorizonM2b_MrPokemonOak:\n",
                 "\tapplymovement 2, Common_Movement_FacePlayer\n\twaitmovement 2\n"
                 "\tcall HorizonM2b_AwardPokedex\n\tmsgbox HorizonM8_Text_Rest, MSGBOX_YESNO\n"
                 "\tcall_if_eq VAR_RESULT, YES, HorizonM8_HealParty\n\tgoto HorizonM2b_Release\n"
                 "HorizonM2b_MrPokemonOak:\n")
    replace_text(johto, "\tmsgbox HorizonM2b_Text_ReceivedStarter, MSGBOX_DEFAULT\n",
                 "\tcall HorizonM8_ElmHandoff\n")
    replace_text(johto, "HorizonM2b_Silver::\n",
                 f".set HORIZON_M8_JOHTO_SILVER_THEFT, {JOHTO_THEFT}\nHorizonM2b_Silver::\n")
    replace_text(johto, "\tgiveitem ITEM_POKE_BALL, 5\n",
                 "\tmsgbox HorizonM8_Text_AidePack, MSGBOX_DEFAULT\n\tgiveitem ITEM_POKE_BALL, 5\n")
    for label, pending in (("AideBalls", 1), ("AideDirections", 0)):
        anchor = f"HorizonM2b_{label}:\n"
        replace_text(johto, anchor, anchor + f"\tsetvar VAR_TEMP_F, {pending}\n")
    replace_text(johto, "\tmsgbox HorizonM2b_Text_Aide, MSGBOX_DEFAULT\n",
                 "\tjohto_if_flag HORIZON_ENTRY_PROLOGUE, HorizonM8_AideViolet\n"
                 "\tjohto_if_flag HORIZON_M2B_FLAG_MYSTERY_EGG, HorizonM8_AideEgg\n"
                 "\tspecialvar VAR_RESULT, HorizonM3_IsGuestHere\n"
                 "\tcall_if_eq VAR_RESULT, FALSE, HorizonM8_AideShoes\n"
                 "\tmsgbox HorizonM2b_Text_Aide, MSGBOX_DEFAULT\n")
    # Fall through to the Potions check on the first handoff. Only a
    # partial pickup should play the reminder on the next visit.
    replace_text(johto, "\tjohto_if_flag HORIZON_M2B_FLAG_SUPPLIES_BALLS, HorizonM2b_AidePotions\n",
                 "\tjohto_if_flag HORIZON_M2B_FLAG_SUPPLIES_BALLS, HorizonM8_AideRetry\n")
    for item in ("POKE_BALL, 5", "POTION, 3"):
        grant = f"\tgiveitem ITEM_{item}\n"
        replace_text(johto, grant + "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n",
                     grant + "\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_BagFull\n")
    set_dialogue(johto, "HorizonM2b_Text_Choose",
                 r"ELM: See those three Poké Balls?\n",
                 "Choose one from the table.$")
    set_dialogue(johto, "HorizonM2b_Text_ReceivedStarter",
                 r"You received {STR_VAR_1}!\p",
                 r"ELM: Look at that! Already eager\n",
                 "to get out of the lab together.$")
    set_dialogue(johto, "HorizonM2b_Text_Errand",
                 r"ELM: MR. POKéMON found a strange\n",
                 r"Egg. Will you bring it back here?\p",
                 r"Take ROUTE 29 west to CHERRYGROVE.\n",
                 r"Then turn north onto ROUTE 30.\p",
                 r"His house is up there. Ask my aide\n",
                 "for supplies before you leave.$")
    set_dialogue(johto, "HorizonM2b_Text_ReturnedEgg",
                 r"ELM: Look at the shell markings!\n",
                 r"I'll keep the egg warm in the lab.\p",
                 r"Visit SPROUT TOWER in VIOLET.\n",
                 "The monks will get you Gym-ready.$")
    set_dialogue(johto, "HorizonM2b_Text_ElmViolet",
                 r"ELM: Try SPROUT TOWER before\n",
                 r"you take on VIOLET GYM.\p",
                 r"Write down what your partner does\n",
                 "when it meets a stronger team.$")
    set_dialogue(johto, "HorizonM2b_Text_Aide",
                 r"AIDE: ROUTE 29 leads west to\n",
                 r"CHERRYGROVE. Stock up there.\p",
                 r"Then head north on ROUTE 30 for\n",
                 "MR. POKéMON's house.$")
    set_dialogue(johto, "HorizonM2b_Text_NewBarkAdvice",
                 r"The wind tells you where you are.\n",
                 r"Here it always smells of the sea.\p",
                 r"Head west and the grass gets tall.\n",
                 "I let my partner lead the way.$")
    set_dialogue(johto, "HorizonM2b_Text_ElmFamily",
                 r"ELM took his notes to breakfast.\n",
                 r"Again. I sent him off with toast.\p",
                 r"If you need him, try the lab on\n",
                 "the north side of town.$")
    set_dialogue(johto, "HorizonM2b_Text_Room",
                 r"A game is paused on the console.\n", "One more turn to hatch an Egg!$")
    replace_text(johto, "msgbox HorizonM2b_Text_Room, MSGBOX_NPC", "msgbox HorizonM2b_Text_Room, MSGBOX_SIGN")
    set_dialogue(johto, "HorizonM2b_Text_Neighbor",
                 r"I walk down to the shore to see\n",
                 r"who's headed out with the tide.\p",
                 r"Young trainers always walk faster\n",
                 "on the way out than on the way in.$")


def install_guest_dialogue(tree, path):
    # Johto, Littleroot and Twinleaf share the guest return menu in M3.
    replace_text(path, "\tspecial HealPlayerParty\n\tgoto HorizonM3_EndInteraction",
                 "\tcall HorizonM8_HealParty\n\tgoto HorizonM3_EndInteraction")
    guest = "HorizonM5_FinishGuestGreeting:\n\t.endif\n"
    replace_text(path, guest + "\tspecial HealPlayerParty", guest + "\tcall HorizonM8_HealParty")
    set_dialogue(path, "HorizonM3_Text_Report",
                 r"JUBILIFE TV: FIELD REPORT\n",
                 r"Prof. Rowan returns to Sinnoh.\p",
                 r"The professor will study how\n",
                 "Pokémon change as they grow.$")
    set_dialogue(path, "HorizonM3_Text_BarryVisit",
                 r"BARRY: Hey, our guest trainer!\n",
                 r"Did you catch that report?\p",
                 r"Rowan was at Lake Verity today.\n",
                 "Come on! I'll race you there!$")
    set_dialogue(path, "HorizonM3_Text_BarryNeedsTV",
                 r"BARRY: You missed the TV report!\n",
                 r"Go back to Twinleaf Town.\p",
                 r"Watch the TV upstairs in the\n",
                 "guest house. I'll race you back!$")
    # The existing choice can also be present on a legacy interrupted delivery.
    replace_text(path, "HorizonM3_DeliverLakeStarter:\n", """HorizonM3_DeliverLakeStarter:
	copyvar VAR_0x8007, VAR_RESULT
	setvar VAR_0x8008, SPECIES_TURTWIG
	goto_if_eq VAR_0x8007, 1, HorizonM8_LakePreview
	setvar VAR_0x8008, SPECIES_CHIMCHAR
	goto_if_eq VAR_0x8007, 2, HorizonM8_LakePreview
	setvar VAR_0x8008, SPECIES_PIPLUP
HorizonM8_LakePreview:
	bufferspeciesname STR_VAR_1, VAR_0x8008
	showmonpic VAR_0x8008, 10, 3
	playmoncry VAR_0x8008, CRY_MODE_NORMAL
	msgbox HorizonM8_Text_LakeConfirm, MSGBOX_YESNO
	hidemonpic
	goto_if_ne VAR_RESULT, YES, HorizonM3_EndInteraction
	copyvar VAR_RESULT, VAR_0x8007
""")
    receipt = "\tmsgbox HorizonM3_Text_LakeReceived, MSGBOX_DEFAULT\n"
    replace_text(path, receipt, "\tbufferspeciesname STR_VAR_1, VAR_0x8008\n\tplayfanfare MUS_OBTAIN_ITEM\n"
                 + receipt + "\twaitfanfare\n\tcall HorizonM8_CheckStorage\n")
    set_dialogue(path, "HorizonM3_Text_LakeChoose",
                 r"Rowan's case holds three balls.\n",
                 "Which partner will you choose?$")
    set_dialogue(path, "HorizonM3_Text_LakeReceived",
                 r"The ball rocks in your hand.\n",
                 "You received {STR_VAR_1}!$")
    set_dialogue(path, "HorizonM3_Text_BarryChallenge",
                 r"BARRY: You came all this way.\n",
                 r"Show me how you battle!\p",
                 r"Ready, partner? A race is one\n",
                 "thing. This time we battle!$")
    set_dialogue(path, "HorizonM3_Text_BarryDefeat",
                 r"Whoa! You already battle like\n",
                 "you've been partners for years!$")
    set_dialogue(path, "HorizonM3_Text_BarryAfterBattle",
                 r"BARRY: We'll call that practice.\n",
                 r"There's always a next time.\p",
                 r"First we'd better tell Rowan.\n",
                 "His lab's in Sandgem Town.$")
    set_dialogue(path, "HorizonM3_Text_BarryWaiting",
                 r"BARRY: That's Rowan's case.\n",
                 "Go on, take a look inside.$")
    set_dialogue(path, "HorizonM3_Text_RowanWaiting",
                 r"ROWAN: A visiting trainer. Good.\n",
                 r"My field case is at Lake Verity.\p",
                 r"Find Barry and bring your new\n",
                 "partner back here afterward.$")
    debrief = "\tmsgbox HorizonM3_Text_RowanDone, MSGBOX_DEFAULT\n"
    replace_text(path, debrief, debrief + "\tcall HorizonM172_RowanShare\n")
    set_dialogue(path, "HorizonM3_Text_RowanDone",
                 r"ROWAN: Barry told me about your\n",
                 r"battle. Keep your new partner.\p",
                 r"Record how it grows as you take\n",
                 r"on Sinnoh's eight Gyms.\p",
                 r"Follow Route 202 to Jubilife City.\n",
                 r"Then head east on Route 203.\p",
                 r"Look for Roark in Oreburgh Mine.\n",
                 "He's your first Gym Leader.$")
    set_dialogue(path, "HorizonM3_Text_HoennWelcome",
                 r"HOST: Made it to LITTLEROOT!\n",
                 r"Let's get your bags inside.\p",
                 r"Word travels about trainers on\n",
                 "the World Championship trail.$")
    house = tree / "data/scripts/players_house.inc"
    replace_text(house, "\tgoto HorizonM3_Host\n", "\tgoto HorizonM8_HoennHost\n")
    # Keep the original registration fanfare and resume the host interaction.
    flag = "\tsetflag FLAG_ENABLE_MOM_MATCH_CALL\n"
    replace_text(house, flag, flag + "\t.ifdef HorizonM5Enabled\n\tgoto HorizonM8_HoennHostGreeting\n\t.endif\n")
    birch = tree / "data/maps/LittlerootTown_ProfessorBirchsLab/scripts.inc"
    advice = "\tmsgbox LittlerootTown_ProfessorBirchsLab_Text_GetRivalToTeachYou, MSGBOX_DEFAULT\n"
    replace_text(birch, advice, advice + "\tcall HorizonM172_BirchShare\n")
    set_dialogue(birch, "LittlerootTown_ProfessorBirchsLab_Text_LikeYouToHavePokemon",
                 r"BIRCH: That {STR_VAR_1} trusted you.\n",
                 r"It's your partner now!\p",
                 r"Take it on your HOENN Badge run.\n",
                 "I'd love to hear what you find!$")


def install(tree):
    install_maps(tree)
    path = tree / "data/scripts/horizon_m3.inc"
    install_indigo_dialogue(tree, path)
    install_guest_dialogue(tree, path)
    script = "data/scripts/horizon_opening_m8.inc"
    (tree / script).write_text(Path(__file__).with_suffix(".inc").read_text())
    append(tree / "data/event_scripts.s", f'\t.include "{script}"')
