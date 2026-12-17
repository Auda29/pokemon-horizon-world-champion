"""Asset-free contracts for the M5 Kanto campaign scenes."""

import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
import tempfile
import unittest

from tools.ds_to_gba import kanto_story as m4
from tools.ds_to_gba import kanto_story_m5 as story
from tools.ds_to_gba.kanto_living_m5 import Dialogue
from tools.ds_to_gba.kanto_m83b_dialogue import GIFT_DIALOGUE, GYM_DIALOGUE, REMATCH_DEFEATS, STORY_DIALOGUE

from test_gba_m83a_kanto_world import plain_text_assets


class ScriptOnlyCampaign(m4.Campaign):
    def __init__(self):
        self.scripts = []

    def actor(self, *args, **kwargs):
        pass

    def sign(self, *args, **kwargs):
        pass


def base_campaign(tree):
    corner = tree / "data/maps/CeladonCity_GameCorner"
    corner.mkdir(parents=True)
    (corner / "map.json").write_text(json.dumps({
        "bg_events": [{"x": 11, "y": 1, "script": "GameCorner_Poster"}],
    }))
    campaign = ScriptOnlyCampaign()
    names = {name: name for name in (
        "VermilionCity_Gym", "PowerPlant", "CeruleanCity_Gym", "Route11",
        "CeladonCity_DepartmentStore_4F", "SaffronCity_CopycatsHouse_2F",
        "MtMoon_B2F", "CeladonCity_GameCorner", "RocketHideout_B4F",
        "RocketHideout_Elevator", "SilphCo_5F", "SilphCo_11F", "Route22",
        "PalletTown_ProfessorOaksLab",
        *(gym[2] for gym in m4.GYMS), *(gift[2] for gift in m4.GIFTS if gift[2]),
    )}
    campaign.main(names, SimpleNamespace(tree=tree))
    return story.Campaign("\n".join(campaign.scripts))


class KantoStoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tree = Path(directory.name)

    def test_every_authored_line_is_canon_checked_and_wrapped(self):
        plain_text_assets(self.tree)
        dialogue = Dialogue(self.tree)
        groups = [STORY_DIALOGUE.values(), REMATCH_DEFEATS.values()]
        groups.extend(GYM_DIALOGUE.values())
        groups.extend(GIFT_DIALOGUE.values())
        for group in groups:
            for value in group:
                with self.subTest(value=value):
                    story.audit_text("test", value)
                    dialogue.text("test", value)
        self.assertLessEqual(dialogue.max_width, 208)
        for value in (
            r"Ready for a GYM\nbattle?", "Well fought!",
            r"The way is closed for\nnow.", "Would you like a rematch?",
            r"Use it here once you earn the\nmatching KANTO BADGE.", "Safe travels!",
            "S.S. ANNE", "GIOVANNI returns to Silph", r"KOGA is the\nFUCHSIA leader.",
            "Teach Rock Climb to your partner", "Norman is your dad", "Barry is your childhood friend",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                story.audit_text("test", value)

    def test_gyms_keep_battles_badge_indices_and_tm_receipts(self):
        campaign = base_campaign(self.tree)
        story.gyms(campaign)
        self.assertEqual(set(GYM_DIALOGUE), {row[0] for row in m4.GYMS})
        self.assertEqual(set(REMATCH_DEFEATS), set(GYM_DIALOGUE))
        for index, (name, code, _, _, _, tm, _) in enumerate(m4.GYMS):
            with self.subTest(leader=name):
                intro = campaign.blocks["SurgeReady" if name == "Surge" else name]
                self.assertIn(f"trainerbattle_no_intro TRAINER_HORIZON_KANTO_{code},", intro)
                self.assertIn(f"setvar VAR_0x8004, {index}\n\tspecial HorizonKanto_GrantBadge", intro)
                self.assertLess(intro.index("playfanfare MUS_OBTAIN_BADGE"), intro.index("waitfanfare"))
                self.assertLess(intro.index("waitfanfare"), intro.index("waitbuttonpress"))
                reward = campaign.blocks[name + "Reward"]
                self.assertIn(f"giveitem ITEM_TM_{tm}", reward)
                self.assertLess(reward.index("goto_if_eq VAR_RESULT, FALSE"), reward.index("SetStoryFlag"))
                rematch = campaign.blocks[name + "Rematch"]
                self.assertIn(f"TRAINER_HORIZON_KANTO_{code}_REMATCH", rematch)
                self.assertIn(name + "AfterRematch", rematch)
                self.assertNotIn("GrantBadge", rematch)
        self.assertIn("7, HorizonKanto_BlueLocked", campaign.blocks["Blue"])
        self.assertIn("HorizonKanto_SurgeDoors", campaign.blocks["SurgeSwitch"])

    def test_rocket_prerequisites_and_first_climax_are_preserved(self):
        campaign = base_campaign(self.tree)
        story.rockets(campaign)
        for bit in ("MOON", "POSTER", "LIFT_KEY"):
            self.assertIn(story.check(bit, "HideoutLocked", present=False), campaign.blocks["HideoutBoss"])
        self.assertIn(story.check("MOON", "PosterLocked", present=False), campaign.blocks["Poster"])
        for bit in ("HIDEOUT", "CARD_KEY"):
            self.assertIn(story.check(bit, "SilphLocked", present=False), campaign.blocks["SilphBoss"])
        self.assertIn("HorizonKanto_FirstClimax", campaign.blocks["SilphBoss"])
        self.assertIn("HorizonKanto_RecordSilph", campaign.blocks["SilphWon"])
        self.assertIn("VAR_RESULT, 2, HorizonKanto_SilphEnd", campaign.blocks["SilphWon"])
        self.assertIn("GOLDENROD", STORY_DIALOGUE["SilphRetreat"])
        self.assertIn("operation is over", STORY_DIALOGUE["SilphEnd"])
        self.assertIn("setflag FLAG_TEMP_1\n\tremoveobject", campaign.blocks["Retreat"])
        self.assertIn("LIFT KEY", STORY_DIALOGUE["LiftPanelLocked"])
        for name, flag in (("LiftKey", "LIFT_KEY"), ("CardKey", "CARD_KEY")):
            block = campaign.blocks[name]
            self.assertLess(block.index(f"giveitem ITEM_{flag}"), block.index("SetStoryFlag"))
        for name in ("MoonRocket", "HideoutBoss"):
            self.assertIn(story.RETREAT, campaign.blocks[name + "Won"])
            self.assertNotIn("GOLDENROD", STORY_DIALOGUE[name + "Retreat"])
            self.assertNotIn(name + "Done", STORY_DIALOGUE)

    def test_power_and_travel_preserve_retry_and_gift_semantics(self):
        campaign = base_campaign(self.tree)
        story.power_and_travel(campaign)
        self.assertEqual(set(GIFT_DIALOGUE), {row[0] for row in m4.GIFTS})
        self.assertIn("removeitem ITEM_HORIZON_MACHINE_PART", campaign.blocks["Repair"])
        self.assertIn(story.check("POWER", "RadioLocked", present=False), campaign.blocks["Radio"])
        self.assertIn(story.check("POWER", "CopycatLocked", present=False), campaign.blocks["Copycat"])
        after = campaign.blocks["SnorlaxAfterBattle"]
        self.assertIn("B_OUTCOME_WON, HorizonKanto_SnorlaxClear", after)
        self.assertIn("B_OUTCOME_CAUGHT, HorizonKanto_SnorlaxClear", after)
        self.assertIn("HorizonKanto_Text_SnorlaxRetry", after)
        self.assertNotIn("SetStoryFlag", after)
        self.assertIn("setwildbattle SPECIES_SNORLAX, 50", campaign.blocks["Snorlax"])

    def test_guest_route_cannot_start_the_home_mentor_battle(self):
        campaign = base_campaign(self.tree)
        story.mentor_and_summit(campaign)
        mentor = campaign.blocks["Mentor"]
        self.assertLess(mentor.index("HorizonKanto_MentorGuest"), mentor.index("trainerbattle_no_intro"))
        self.assertNotIn("trainerbattle", campaign.blocks["MentorGuest"])
        for phrase in ("former INDIGO Champion", "VIRIDIAN GYM", "Seven KANTO Badges", "practice battle?"):
            self.assertIn(phrase, STORY_DIALOGUE["Mentor"])
        self.assertIn("JOHTO", STORY_DIALOGUE["MentorGuest"])
        for gate in ("HorizonM3_StarterState", "8, HorizonKanto_MentorEarth", "7, HorizonKanto_MentorGym"):
            self.assertLess(mentor.index(gate), mentor.index("HorizonKanto_MentorGuest"))
        self.assertLess(mentor.index("MSGBOX_YESNO"), mentor.index("HorizonKanto_MentorLater"))
        self.assertLess(mentor.index("HorizonKanto_MentorLater"), mentor.index("trainerbattle_no_intro"))
        self.assertIn("all eight KANTO Badges", STORY_DIALOGUE["MentorEarth"])
        self.assertIn("HorizonKanto_RecordRed", campaign.blocks["RedWon"])
        self.assertIn("HorizonM5_HasAllQualifications", campaign.blocks["RedWon"])
        self.assertNotIn("trainerbattle", campaign.blocks["RedDone"])

    def test_mentor_advice_checks_boulder_after_recording_the_win(self):
        campaign = base_campaign(self.tree)
        story.mentor_and_summit(campaign)
        mentor = campaign.blocks["Mentor"]
        self.assertLess(mentor.index("HorizonKanto_SetStoryFlag"), mentor.index("goto HorizonKanto_MentorAdvice"))
        advice = campaign.blocks["MentorAdvice"]
        self.assertLess(advice.index("HorizonKanto_HasBoulderBadge"), advice.index("Text_MentorAdvice"))
        self.assertIn("goto_if_eq VAR_RESULT, TRUE, HorizonKanto_MentorAfterBoulder", advice)
        self.assertIn("Text_MentorAfterBoulder", campaign.blocks["MentorAfterBoulder"])
        self.assertIn("BROCK in PEWTER is your next test", STORY_DIALOGUE["MentorAdvice"])
        self.assertIn("already cleared PEWTER GYM", STORY_DIALOGUE["MentorAfterBoulder"])

    def test_silver_encounters_reserve_distinct_trainer_slots_and_a_counterstarter_slot(self):
        campaign = base_campaign(self.tree)
        include = self.tree / "include"
        (include / "constants").mkdir(parents=True)
        (include / "horizon_gba_trainer_ids.h").touch()
        (include / "constants/species.h").write_text(
            "SPECIES_CHARMANDER = 4,\n"
            "SPECIES_ALAKAZAM = 65,\nSPECIES_GOLBAT = 42,\nSPECIES_CROBAT = 169,\n"
            "SPECIES_HAUNTER = 93,\nSPECIES_GENGAR = 94,\nSPECIES_SNEASEL = 215,\n"
            "SPECIES_WEAVILE = 461,\nSPECIES_MAGNETON = 82,\nSPECIES_MAGNEZONE = 462,\n"
        )
        teams = self.tree / "src/data/trainers.party"
        teams.parent.mkdir(parents=True)
        teams.touch()
        encounters = story.silver_battles(self.tree, campaign)
        for name, trainer_id, size in (("SilverCape", 977, 5), ("SilverRoad", 978, 6)):
            with self.subTest(encounter=name):
                entry = encounters[name]
                self.assertEqual(entry["trainer_id"], trainer_id)
                self.assertEqual(len(entry["team"]), size)
                self.assertEqual(entry["team"][-1], 4)
                self.assertIn(f"trainerbattle_no_intro {entry['trainer']},", campaign.blocks[name + "Battle"])
                self.assertIn(f"goto_if_defeated {entry['trainer']},", campaign.blocks[name])
        self.assertIn("goto_if_defeated TRAINER_HORIZON_KANTO_SILVER_CAPE, HorizonKanto_SilverRoadIntro",
                      campaign.blocks["SilverRoad"])

    def test_rival_ace_is_level_7_then_39(self):
        engine = Path(__file__).resolve().parents[1] / "engine/gba"
        program = self.tree / "rival-level"
        subprocess.run(
            [os.environ.get("CC", "cc"), "-I", engine / "include", engine / "horizon_gba_rules.c",
             "-x", "c", "-", "-o", program],
            input="""#include "horizon_gba_rules.h"
int main(void)
{
    const struct HorizonTrainerRoster *silver = HorizonRules_GetTrainerRoster(23);
    return silver == 0
        || HorizonRules_OpponentLevel(0, 0, silver->role, 0, 0) != 7
        || HorizonRules_OpponentLevel(8, 0, silver->role, 0, 0) != 39;
}
""",
            text=True,
            check=True,
        )
        subprocess.run([program], check=True)
