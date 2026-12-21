import re
import unittest
from pathlib import Path

from tools.ds_to_gba.johto_m84b_dialogue import ELITE_DIALOGUE, GIFT_DIALOGUE, GYM_DIALOGUE, GYM_LOCKED, OPENING
from tools.ds_to_gba.johto_story import ELITE, GYMS, PICKUPS
from tools.ds_to_gba.johto_story_m5 import ROCKETS, SILVER, audit_text, guarded, opponent


ROOT = Path(__file__).resolve().parents[1]


class JohtoStoryTests(unittest.TestCase):
    def test_every_leader_and_field_action_has_distinct_scene_text(self):
        self.assertEqual(list(GYM_DIALOGUE), [row[0] for row in GYMS])
        self.assertEqual(list(GIFT_DIALOGUE), [row[0] for row in PICKUPS])
        self.assertEqual(list(ELITE_DIALOGUE), list(ELITE))
        self.assertEqual(set(GYM_LOCKED), set(GYM_DIALOGUE) - {"Whitney"})
        for rows in (GYM_DIALOGUE, GIFT_DIALOGUE, ELITE_DIALOGUE):
            text = [line for scene in rows.values() for line in scene]
            self.assertEqual(len(text), len(set(text)))
            for line in text:
                audit_text("campaign", line)

    def test_prologue_and_endings_keep_local_story_context(self):
        self.assertIn("Elm", OPENING["SilverChallenge"])
        self.assertIn("Pokédex", OPENING["Pokedex"])
        self.assertNotIn("Pokégear", " ".join(OPENING.values()))
        for stop in ("Route 32", "Union Cave", "Azalea Town"):
            self.assertIn(stop, OPENING["Complete"])
        self.assertIn("Janine", ELITE_DIALOGUE["Koga"][0])

    def test_story_ids_follow_route_trainers_and_fit_save_bank(self):
        header = (ROOT / "engine/gba/include/horizon_gba_trainer_ids.h").read_text()
        ids = {key: int(val) for key, val in re.findall(r"^#define (TRAINER_\w+) (\d+)$", header, re.M)}
        symbols = [opponent(value[0]) for value in SILVER.values()]
        symbols += [opponent(name.upper() + "_REMATCH") for name in GYM_DIALOGUE]
        first = ids["TRAINER_HORIZON_JOHTO_M5_LAST"] + 1
        self.assertEqual([ids[symbol] for symbol in symbols], list(range(first, first + len(symbols))))
        slots = {900 + ids[symbol] - ids["TRAINER_HORIZON_JOHTO_M5_FIRST"] for symbol in symbols}
        self.assertEqual(slots, set(range(937, 948)))
        self.assertEqual(len({entry[2] for entry in ROCKETS.values()}), 4)

    def test_assembly_overrides_are_m5_gated(self):
        self.assertEqual(guarded("legacy\n", "new\n"),
                         "\t.ifdef HorizonM5Enabled\nnew\n\t.else\nlegacy\n\t.endif\n")

    def test_rejects_retired_dialogue_and_move_slot_instructions(self):
        for text in ("Violet City chapter complete!", "Well fought! The next door is open.",
                     "A field skill for your travels!", "Teach Cut to a Pokémon."):
            with self.subTest(text=text), self.assertRaises(ValueError):
                audit_text("legacy", text)
