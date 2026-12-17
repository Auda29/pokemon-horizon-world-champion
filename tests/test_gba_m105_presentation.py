"""Asset-free checks for late story actors and the M5 dialogue variants."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.ds_to_gba import sinnoh_m85b_dialogue as sinnoh
from tools.ds_to_gba import world_championship_m5 as stadium


class PresentationTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tree = Path(work.name)
        self.constants = self.tree / "include/constants/event_objects.h"
        self.constants.parent.mkdir(parents=True)
        self.constants.write_text("    OBJ_EVENT_GFX_HORIZON_SPACE_RIFT,\n    NUM_OBJ_EVENT_GFX,\n")
        self.report = dict(overworld={}, overworld_actors=[], overworld_palette_budget={})
        for name, placements in stadium.STORY_SPRITES.items():
            gfx = "OBJ_EVENT_GFX_HORIZON_" + name.upper()
            self.report["overworld"][name] = dict(graphics_id=gfx)
            for room, script in placements:
                path = self.tree / "data/maps" / room / "map.json"
                path.parent.mkdir(parents=True)
                actor = dict(script=script, graphics_id=gfx, x=4, y=8, flag="FLAG_HIDE")
                path.write_text(json.dumps(dict(id=room, object_events=[dict(script="Other"), actor])))

    def test_graphics_append_after_released_ids_and_preserve_local_slots(self):
        self.assertIn(stadium.HEARTGOLD_OVERWORLD_PATH.format(187), stadium.HEARTGOLD_DONOR_PATHS)
        self.assertIn(stadium.PLATINUM_OVERWORLD_PATH.format("buck"), stadium.DONOR_PATHS)
        with patch.object(stadium, "overworld_palette_budget", return_value={"Test": 14}):
            stadium.register_story_sprites(self.tree, self.report)
        header = self.constants.read_text()
        self.assertLess(header.index("SPACE_RIFT"), header.index("EUSINE"))
        self.assertLess(header.index("BUCK"), header.index("NUM_OBJ_EVENT_GFX"))
        actors = self.report["overworld_actors"]
        self.assertEqual({row["script"] for row in actors}, {
            "HorizonM84b_Eusine", "HorizonM93_Eusine", "HorizonM94_Buck", "HorizonM94_Stone", "HorizonM94_ClubBuck",
        })
        for row in actors:
            self.assertEqual((row["local_id"], row["flag"]), (2, "FLAG_HIDE"))
            name = "EUSINE" if row["script"].endswith("Eusine") else "BUCK"
            self.assertEqual(row["graphics_id"], "OBJ_EVENT_GFX_HORIZON_" + name)

    def test_reject_camper_even_when_the_other_two_buck_scenes_are_correct(self):
        path = self.tree / "data/maps/Sinnoh_StarkMountain_Room3/map.json"
        path.write_text(path.read_text().replace("HORIZON_BUCK", "CAMPER"))
        with self.assertRaisesRegex(ValueError, "wrong sprite for HorizonM94_Stone"):
            stadium.register_story_sprites(self.tree, self.report)

    def test_reject_palette_overflow_on_one_map(self):
        with patch.object(stadium, "overworld_palette_budget", return_value={"Tower": 10, "Cianwood": 15}):
            with self.assertRaisesRegex(ValueError, "Cianwood"):
                stadium.register_story_sprites(self.tree, self.report)

    def test_cynthia_introduces_herself_even_if_cut_was_learned_abroad(self):
        for text in sinnoh.GIFTS["Cut"][:2]:
            self.assertIn("Sinnoh's Champion", text)
            self.assertIn("myths", text)
            self.assertIn("Forest Badge", text)
        self.assertIn("Cynthia", sinnoh.CAMPAIGN["Mural"][0])
        self.assertIn("International Police", sinnoh.SUPPORT["VeilstoneLooker"])
