"""Asset-free checks for the M5 regional fixture pass."""

from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from tools.ds_to_gba import props_m5 as props


class FixtureTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        tree = Path(work.name)
        (tree / "data/layouts").mkdir(parents=True)
        (tree / "data/layouts/layouts.json").write_text(json.dumps({"layouts": []}))
        (tree / "src").mkdir()
        (tree / "src/fonts.c").write_text("gFontNormalLatinGlyphWidths[] = {" + "6," * 256 + "};")
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz 0123456789.!?'é:,-"
        glyphs = (c.replace("'", "\\'") for c in alphabet)
        (tree / "charmap.txt").write_text("\n".join(f"'{c}' = {i:02X}" for i, c in enumerate(glyphs)))
        self.fixtures = props.Fixtures(tree)

    def room(self, name):
        return self.fixtures.rooms.setdefault(name, dict(id="MAP_" + name, object_events=[], bg_events=[],
                                                        coord_events=[], warp_events=[]))

    def test_conflicts_are_fatal_even_for_non_script_events(self):
        for kind in ("object_events", "warp_events", "coord_events", "bg_events"):
            with self.subTest(kind=kind):
                event = dict(x=1, y=4, type="hidden_item", flag="FLAG_HIDDEN_ITEM")
                self.room(kind)[kind].append(event.copy())
                with self.assertRaisesRegex(ValueError, "mask an existing event"):
                    self.fixtures.bind(kind, (1, 4), "Readable")
                self.assertEqual(self.room(kind)[kind], [event])

    def test_binding_an_actor_preserves_local_id_and_hide_flag(self):
        actor = dict(x=6, y=4, script="Map", flag="FLAG_HIDE_TOWN_MAP", local_id="LOCALID_TOWN_MAP")
        self.room("RivalsHouse")["object_events"].append(actor.copy())
        self.fixtures.bind("RivalsHouse", (6, 4), "Inspect", previous="Map", actor=True)
        self.assertEqual(self.room("RivalsHouse")["object_events"], [dict(actor, script="Inspect")])
        with self.assertRaisesRegex(ValueError, "unexpected binding"):
            self.fixtures.bind("RivalsHouse", (6, 4), "Duplicate", previous="Map", actor=True)

    def test_stateful_fixtures_read_only_and_share_a_script(self):
        self.room("Gym")
        self.fixtures.add("Gym", [(1, 10), (3, 10)], "Bin", "Empty!", state=props.SURGE, after="Open.")
        self.assertEqual(len(self.fixtures.events), 2)
        text = "\n".join(self.fixtures.dialogue.scripts)
        self.assertEqual(text.count("HorizonM102_Bin::"), 1)
        self.assertIn("HorizonKanto_GetStoryFlag", text)
        self.assertNotIn("SetStoryFlag", text)
        self.assertIn("goto_if_eq VAR_RESULT, 1, HorizonM102_BinDone", text)
        with self.assertRaisesRegex(ValueError, "Inconsistent fixture"):
            self.fixtures.add("Gym", [(7, 10)], "Bin", "Different.")

    def test_donor_interiors_are_distinct_and_keep_native_pc_scripts(self):
        # Empty event tables let this exercise the complete authoring tables
        # without requiring the private donors or a compiled cartridge.
        self.fixtures.room = self.room
        self.fixtures.stamp = lambda *args: None
        props.johto(self.fixtures)
        props.sinnoh(self.fixtures)
        events = self.fixtures.events
        counts = Counter(e["room"] for e in events)
        self.assertEqual([counts[f"Sinnoh_CANALAVE_LIBRARY_{i}F"] for i in (1, 2, 3)], [22, 36, 22])
        volumes = [book for floor in props.LIBRARY.values() for book in floor]
        self.assertEqual(len(set(volumes)), 40)
        self.assertEqual(counts["Sinnoh_MINING_MUSEUM"], 18)
        for room in ("Johto_NewBarkTown_ElmsLab", "Sinnoh_SandgemTown_RowansLab"):
            pc, = (e for e in events if e["room"] == room and (e["x"], e["y"]) == (3, 1))
            self.assertEqual(pc["script"], "EventScript_PC")
        for room in ("Sinnoh_GALACTIC_HQ_2F", "Sinnoh_GALACTIC_HQ_LABORATORY"):
            for e in (e for e in events if e["room"] == room):
                body, = (s for s in self.fixtures.dialogue.scripts if s.startswith(e["script"] + "::"))
                self.assertIn("HorizonM5_GetSinnohStoryFlag", body)
                self.assertIn("goto_if_eq VAR_RESULT, 1,", body)
                self.assertNotIn("StoryComplete", body)
