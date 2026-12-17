"""Asset-free checks for shared movement templates and M5 script references."""
import re
import unittest

from tools.ds_to_gba.intercepts_m5 import PREFIX, scenes


class InterceptScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = scenes()
        cls.blocks = dict(re.findall(r"^HorizonM122_(\w+)::\n((?:\t.*\n)+)", cls.script, re.MULTILINE))

    def test_unique_local_targets(self):
        names = re.findall(r"^HorizonM122_(\w+)::", self.script, re.MULTILINE)
        self.assertEqual(len(names), len(self.blocks))
        self.assertEqual(set(re.findall(PREFIX + r"(\w+)", self.script)), set(names))

    def test_every_movement_waits_for_the_same_actor(self):
        for name, body in self.blocks.items():
            commands = body.splitlines()
            for index, command in enumerate(commands):
                if command.startswith("\tapplymovement "):
                    actor = command.split()[1].rstrip(",")
                    self.assertEqual(commands[index + 1], "\twaitmovement " + actor, name)

    def test_all_lanes_reach_the_same_interaction_tile(self):
        for name, row, columns, landing in (
            ("SpearTag", 30, (13, 14, 15), (14, 23)),
            ("HQCyrus", 12, (9, 10), (10, 7)),
            ("HQSaturn", 11, (9, 10), (11, 8)),
        ):
            for x in columns:
                with self.subTest(scene=name, lane=x):
                    steps = self.blocks[name + str(x)].split()
                    self.assertEqual(steps.pop(), "step_end")
                    self.assertEqual((x + steps.count("walk_right") - steps.count("walk_left"),
                                      row - steps.count("walk_up")), landing)
                    self.assertEqual(len(steps), abs(x - landing[0]) + row - landing[1])

    def test_indigo_refusals_do_not_end_before_retreat(self):
        for name in ("BadgesSouth", "BadgesNorth", "Johto", "Silver", "East", "Route22", "Route23"):
            body = self.blocks[name]
            order = ["lockall", "playse SE_PIN", "Common_Movement_ExclamationMark", "closemessage",
                     "Common_Movement_WalkUp" if name.startswith("Route") else "call HorizonM122_Retreat",
                     "ClearStagedActors" if name.startswith("Route") else "FaceOriginalDirection",
                     "releaseall", "\tend"]
            offsets = [body.index(command) for command in order]
            self.assertEqual(offsets, sorted(offsets), name)
