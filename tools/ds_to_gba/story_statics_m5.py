"""Model B overlays for the staged M5 story scripts."""

import re
from .regional_services_m5 import replace

# These are Johto HZSV bank bits, below the TM receipts at 176. Object flags
# remain the capture receipts. A KO disables a generator even across a reload.
GENERATOR_BITS = tuple(range(160, 166))


def scale(path, species, old, floor, count=1, *, cry=False):
    intro = f"\tplaymoncry SPECIES_{species}, CRY_MODE_ENCOUNTER\n\twaitmoncry\n" if cry else ""
    replace(path, f"\tsetwildbattle SPECIES_{species}, {old}\n",
            intro + f"\thorizon_prepare_story SPECIES_{species}, {floor}\n", count)


def install(tree):
    scripts = tree / "data/scripts"
    maps = tree / "data/maps"
    johto = scripts / "horizon_johto_story.inc"
    kanto = scripts / "horizon_kanto_campaign.inc"
    scale(johto, "SUDOWOODO", 20, 20, cry=True)
    scale(johto, "GYARADOS", 30, 30, cry=True)
    scale(johto, "ELECTRODE", 23, 30, 6, cry=True)
    scale(kanto, "SNORLAX", 50, 50, cry=True)
    # The current map's saved templates are discarded on entry. Reposition
    # repeat encounters away from the single-tile road and cave approach.
    replace(johto, "\tjohto_if_flag HORIZON_M4_FLAG_SUDOWOODO, HorizonM4_SudowoodoSetHidden\n",
            "\tspecial HorizonM4_SyncRoute36Templates\n")
    replace(johto, "\tjohto_if_flag HORIZON_M4_FLAG_SUDOWOODO, HorizonM4_SudowoodoRemoveOnResume\n", "")
    replace(johto, "\tjohto_if_flag HORIZON_M4_FLAG_SUDOWOODO, HorizonM4_SudowoodoDone\n", "")
    replace(johto, "\tjohto_if_flag HORIZON_M4_FLAG_RAGE, HorizonM4_SyncRAGEHide\n", "")
    replace(johto, "HorizonM4_Rage::\n\tlock\n\tfaceplayer\n"
            "\tjohto_if_flag HORIZON_M4_FLAG_RAGE, HorizonM4_RageDone\n",
            "HorizonM4_Rage::\n\tlock\n\tfaceplayer\n"
            "\tjohto_if_flag HORIZON_M4_FLAG_RAGE, HorizonM5_RageAgain\n")
    replace(johto, "\tmsgbox HorizonM4_Text_Rage, MSGBOX_DEFAULT\n",
            "\tmsgbox HorizonM4_Text_Rage, MSGBOX_DEFAULT\n\tgoto HorizonM5_RageBattle\n"
            "HorizonM5_RageAgain:\n\tmsgbox HorizonM5_RageAgainText, MSGBOX_DEFAULT\nHorizonM5_RageBattle:\n")
    replace(maps / "Route11_Frlg/scripts.inc", "Route11_Frlg_MapScripts::\n\t.byte 0\n",
            """Route11_Frlg_MapScripts::
	map_script MAP_SCRIPT_ON_TRANSITION, HorizonM5_SnorlaxEntry
	.byte 0
HorizonM5_SnorlaxEntry:
	setvar VAR_0x8004, HORIZON_KANTO_SNORLAX
	specialvar VAR_RESULT, HorizonKanto_GetStoryFlag
	goto_if_eq VAR_RESULT, FALSE, HorizonM5_SnorlaxEnd
	setobjectxyperm LOCALID_HORIZON_KANTO_SNORLAX, 4, 10
HorizonM5_SnorlaxEnd:
	end
""")
    for path, flag, local, count in (
        (johto, "ROUTE36_SUDOWOODO", "JOHTO_ROUTE36_SUDOWOODO", 2),
        (johto, "RAGE", "HORIZON_RAGE", 1),
        (kanto, "KANTO_SNORLAX", "HORIZON_KANTO_SNORLAX", 1),
    ):
        replace(path, f"\tsetflag FLAG_HIDE_HORIZON_{flag}\n\tremoveobject LOCALID_{local}\n",
                "\tcall HorizonM5_FinishStatic\n", count)
    for i, bit in enumerate(GENERATOR_BITS, 1):
        replace(johto, f"\tsetflag FLAG_HIDE_HORIZON_ELECTRODE_{i}\n\tremoveobject LOCALID_HORIZON_ELECTRODE_{i}\n",
                f"\tcall HorizonM5_FinishStatic\n\tjohto_set_flag {bit}\n")
        # Previous saves only have the individual hide flags. Credit those too.
        replace(johto, f"\tgoto_if_unset FLAG_HIDE_HORIZON_ELECTRODE_{i}, HorizonM2b_Release\n",
                f"\tjohto_if_flag {bit}, HorizonM5_Generator{i}Off\n"
                f"\tgoto_if_unset FLAG_HIDE_HORIZON_ELECTRODE_{i}, HorizonM2b_Release\n"
                f"HorizonM5_Generator{i}Off:\n")
    replace(johto, "HorizonM4_CheckSignal::\n", "HorizonM4_CheckSignal::\n"
            "\tjohto_if_flag HORIZON_M4_FLAG_SIGNAL, HorizonM2b_Release\n")

    # Native Hoenn's on-resume callbacks already remove caught objects. The
    # bridge demonstration must still hand out the Scope and clear the bridge.
    scale(maps / "Route120/scripts.inc", "KECLEON", 30, 30)
    for header, species, floor, count in (
        ("AquaHideout_B1F", "ELECTRODE", 30, 2), ("NewMauville_Inside", "VOLTORB", 25, 3),
        ("BattleFrontier_OutsideEast", "SUDOWOODO", 40, 1), (None, "KECLEON", 30, 1),
    ):
        path = maps / header / "scripts.inc" if header else scripts / "kecleon.inc"
        scale(path, species, floor, floor, count)
        src, changed = re.subn(r"(\thorizon_prepare_story .*?\tspecialvar VAR_RESULT, GetBattleOutcome\n)"
                               r"(?:\tgoto_if_eq VAR_RESULT, B_OUTCOME_\w+, \w+\n){3}",
                               r"\1" + "\t" + r"goto_if_ne VAR_RESULT, B_OUTCOME_CAUGHT, HorizonM5_Withdraw" + "\n",
                               path.read_text(), flags=re.S)
        if changed != count:
            raise ValueError(f"{path}: expected {count} battle returns")
        path.write_text(src)
