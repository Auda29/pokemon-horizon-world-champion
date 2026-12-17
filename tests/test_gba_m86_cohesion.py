"""Asset-free contracts for the M5 dialogue changes and linked audit."""

from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from tools.ds_to_gba import world_championship_m5 as stadium


class CohesionTests(unittest.TestCase):
    def test_six_contenders_have_four_distinct_dialogue_phases(self):
        tables = (stadium.FIRST_CHALLENGE_INTROS, stadium.DEFENSE_INTROS,
                  stadium.CONTENDER_DEFEATS, stadium.CONTENDER_RESPECT)
        self.assertEqual(set.union(*(set(table) for table in tables)),
                         {"BLUE", "LANCE", "STEVEN", "WALLACE", "CYNTHIA", "RED"})
        for index, (_, *names) in enumerate(stadium.ARENAS, 1):
            script = stadium.arena_scripts(index, names)
            for name in names:
                self.assertEqual(len({table[name] for table in tables}), 4)
                self.assertIn(f"trainerbattle_no_intro TRAINER_HORIZON_WORLD_{name}, HorizonWorld_{name}Defeat", script)
                self.assertIn(f"msgbox HorizonWorld_{name}Respect", script)
            self.assertIn(f'HorizonWorldStadium_{stadium.ROOMS[index]}_CompletedText', script)

    def test_each_local_envoy_preserves_shared_qualification_and_boarding(self):
        script = stadium.stadium_common_scripts()
        self.assertEqual(len(stadium.ENVOY_GREETINGS), len(stadium.ENVOYS))
        self.assertEqual(len(set(stadium.ENVOY_GREETINGS)), len(stadium.ENVOYS))
        shared = script.split("HorizonWorld_Envoy::", 1)[1].split("HorizonWorld_Registrar::", 1)[0]
        self.assertIn("call HorizonWorld_BufferEnvoyGreeting", shared)
        for index in range(len(stadium.ENVOYS)):
            self.assertIn(f"case {index}, HorizonWorld_BufferEnvoyGreeting{index}", script)
            self.assertIn(f"HorizonWorld_BufferEnvoyGreeting{index}:\n"
                          f"    bufferstring STR_VAR_3, HorizonWorld_Envoy{index}Text\n"
                          "    return", script)
            self.assertNotIn(f"HorizonWorld_Envoy{index}::", script)
        self.assertIn(r"{STR_VAR_3}\nBoard for the WORLD STADIUM?", script)

    @unittest.skipUnless(find_spec("PIL"), "Pillow unavailable for live verifier imports")
    def test_hoenn_family_filter_preserves_characters_own_family(self):
        from gba_m86_verify import HOENN_FAMILY_LEAK

        for text in ("NORMAN: Welcome to PETALBURG GYM!", "My dad, PROF. BIRCH.",
                     "It made me, his father, happy too.", "My daughter's boyfriend helped."):
            with self.subTest(text=text):
                self.assertIsNone(HOENN_FAMILY_LEAK.search(text))
        for text in ("DAD: Hm?", "You defeated your father.", "That dad of yours…",
                     "How about registering your mom?", "MOM: Come inside."):
            with self.subTest(text=text):
                self.assertIsNotNone(HOENN_FAMILY_LEAK.search(text))

    @unittest.skipUnless(find_spec("PIL"), "Pillow unavailable for live verifier imports")
    def test_rom_wide_audit_rejects_placeholder_even_without_referencing_map(self):
        from gba_m5_verify import dialogue_bytes
        from gba_m86_verify import RETIRED_SCRIPTS, RETIRED_TEXT, audit_placeholders

        for text in RETIRED_TEXT:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "ROM retains"):
                audit_placeholders(dialogue_bytes(text) + b"\xff", b"", {}, [])
        for label in RETIRED_SCRIPTS:
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "ELF/ROM retains"):
                audit_placeholders(b"", label.encode() + b"\0", {}, [])


if __name__ == "__main__":
    unittest.main()
