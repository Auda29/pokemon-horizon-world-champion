"""Contracts for the M5-only Sinnoh story and its linked receipt."""

from collections import Counter
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.ds_to_gba import sinnoh_m85b_dialogue as content
from tools.ds_to_gba.sinnoh_campaign import EVENTS, LEAGUE
from tools.ds_to_gba.sinnoh_gyms import BARRY, GYMS
from tools.ds_to_gba.sinnoh_gyms_m5 import LEADERS, RIVAL, SIDE_TRAINERS
from tools.ds_to_gba.sinnoh_living_m5 import BLOCKED_TEXT
from tools.ds_to_gba.sinnoh_story import GIFTS
from tools.ds_to_gba.sinnoh_story_m5 import CYNTHIA_TITLES, LEAGUE_DIALOGUE, MULTI_DEFEAT, Story, retired_counts

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = os.environ.get("HORIZON_M85_BUNDLE")


class SinnohStoryTests(unittest.TestCase):
    def test_campaign_covers_each_persistent_event_and_battle(self):
        self.assertEqual(len(content.CAMPAIGN), 31)
        self.assertEqual(set(content.CAMPAIGN), {row[0] for row in EVENTS})
        for name, _, _, _, _, _, _, a, b, _, _ in EVENTS:
            with self.subTest(event=name):
                intro, defeat, complete, locked, done = content.CAMPAIGN[name]
                self.assertEqual(bool(defeat), bool(a))
                self.assertEqual(name in MULTI_DEFEAT, bool(b))
                self.assertEqual(len({intro, complete, locked, done} - {""}), 4)
                if b:
                    self.assertNotEqual(defeat, content.SUPPORT[MULTI_DEFEAT[name]])

    def test_live_speakers_and_puzzle_cues_have_their_own_dialogue(self):
        cues = {f"{name}{i}" for name in ("LakeCue", "BoulderReset") for i in range(3)}
        self.assertLessEqual(cues | {"GravityCynthia", "GravityWaterfall", "LibraryBarry", "LibraryAssistant",
                                    "AcuityBarry", "WindworksFather", "SpearCyrus", "SpearRift", "AssemblyCyrus"},
                             content.SUPPORT.keys())
        for i, species in enumerate(("Uxie", "Mesprit", "Azelf")):
            self.assertIn(species, content.SUPPORT[f"LakeCue{i}"])
            self.assertIn(species, content.SUPPORT[f"BoulderReset{i}"])

    def test_field_guides_have_skill_specific_rare_candy_dialogue(self):
        actions = ("Rock Smash", "Cut", "Defog", "Fly", "Surf", "Strength", "Rock Climb", "Waterfall")
        self.assertEqual(set(content.GIFTS), {row[0] for row in GIFTS})
        for row, action in zip(GIFTS, actions, strict=True):
            with self.subTest(guide=row[0]):
                first, candy, locked, done, full = content.GIFTS[row[0]]
                self.assertIn(action, first)
                self.assertIn(action, candy)
                self.assertIn("Rare Candy", candy)
                self.assertNotIn("Rare Candy", first)
                self.assertEqual(len({first, candy, locked, done, full} - {""}), 5)

    def test_every_gift_branches_on_delivered_item_after_failure_cases(self):
        story = Story.__new__(Story)
        with patch.object(story, "say", side_effect=lambda name, _: name + "\n"), \
             patch.object(story, "block") as emit, patch.object(story, "write"):
            story.gifts()
        entries = dict(call.args for call in emit.call_args_list)
        for name, *_ in GIFTS:
            label = "Gift" + name
            body = entries[label]
            self.assertLess(body.index("HorizonSinnoh_DeliverGift"), body.index("VAR_RESULT, 4"))
            self.assertLess(body.index("VAR_RESULT, 4"), body.index("VAR_0x8005, ITEM_RARE_CANDY"))
            self.assertIn(f"HorizonSinnoh_{label}Candy", body)
            self.assertIn(label + "First", body)

    def test_gym_rival_and_league_rosters_remain_complete(self):
        self.assertEqual(set(LEADERS), {row[0] for row in GYMS})
        self.assertEqual(set(RIVAL), {row[0] for row in BARRY})
        self.assertEqual(set(SIDE_TRAINERS), {*(f"TerraceTrainer{i}" for i in range(2)),
                                              *(f"ClockTrainer{i}" for i in range(3))})
        self.assertEqual(set(LEAGUE_DIALOGUE), set(LEAGUE))
        self.assertEqual(set(CYNTHIA_TITLES), {"Regional", "World"})
        self.assertEqual({tier for tier, value in CYNTHIA_TITLES.items() if f"{tier} Champion" in value},
                         {"Regional", "World"})

    def test_leader_tm_explanations_name_their_moves(self):
        moves = ("Stealth Rock", "Grass Knot", "Shadow Claw", "Drain Punch", "Brine", "Flash Cannon",
                 "Avalanche", "Charge Beam")
        for row, move in zip(GYMS, moves, strict=True):
            self.assertIn(move, LEADERS[row[0]].tm)

    def test_story_dialogue_retains_guest_canon_and_field_action_wording(self):
        authored = [*content.SUPPORT.values(), *CYNTHIA_TITLES.values()]
        for bank in (content.CAMPAIGN, content.GIFTS, LEAGUE_DIALOGUE):
            authored.extend(line for scene in bank.values() for line in scene if line)
        for line in authored:
            self.assertIsNone(BLOCKED_TEXT.search(line), line)
            self.assertNotIn("grew up next door", line.casefold())
        self.assertIn("Olivine", content.GIFTS["Waterfall"][0])
        self.assertIn("traveler", RIVAL["203"].intro.casefold())

    def test_stubs_are_counted_across_gba_line_controls(self):
        source = ('HorizonSinnoh_Old::\n\t.string "BARRY: Let us see\\nwho is stronger!$"\n'
                  'HorizonSinnoh_Other::\n\t.string "Your resolve is powerful!$"\n')
        self.assertEqual(retired_counts((source,)), Counter({"BARRY: Let us see who is stronger!": 1,
                                                             "Your resolve is powerful!": 1}))

    def test_m5_hook_follows_openings_and_living_world(self):
        source = (ROOT / "tools/ds_to_gba/world_championship_m5.py").read_text()
        self.assertLess(source.index("    install_opening(tree)"), source.index('    report["sinnoh_story"]'))
        self.assertLess(source.index('    report["sinnoh_living"]'), source.index('    report["sinnoh_story"]'))
        native = (ROOT / "engine/gba/horizon_gba_sinnoh_story.c").read_text().rsplit("#ifdef HORIZON_M5_WORLD", 1)[1]
        for name in ("HasLocalBadge", "StageActor", "ClearStagedActors"):
            self.assertIn("HorizonSinnoh_" + name, native)

    @unittest.skipUnless(BUNDLE, "set HORIZON_M85_BUNDLE to audit the built M5 receipt")
    def test_linked_receipt_preserves_map_and_hardware_budgets(self):
        receipt = json.loads((Path(BUNDLE) / "receipt.json").read_text())
        world = receipt["conversion"]["m5_world"]
        story, living = world["sinnoh_story"], world["sinnoh_living"]
        self.assertEqual((len(story["events"]), len(story["gifts"]), len(story["league"])), (31, 8, 5))
        self.assertGreater(sum(story["retired"].values()), 0)
        self.assertLessEqual(max(story["scene_obj_palettes"].values()), 14)
        self.assertLessEqual(max(living["obj_palettes"].values()), 14)
        self.assertLessEqual(story["max_line_px"], 208)
        self.assertEqual(len(living["reach"]), 355)
        self.assertEqual(world["sinnoh_polish"]["retained_horizon_maps"], 21)
        self.assertEqual(receipt["measured"]["save_block1_headroom_after_hzsv_bytes"], 1728)
        self.assertLess(receipt["measured"]["rom_used_bytes"], 30 * 1024**2)


if __name__ == "__main__":
    unittest.main()
