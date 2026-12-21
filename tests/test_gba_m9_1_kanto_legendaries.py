"""M9.1 contracts that run without private assets or third-party packages."""

import json
from pathlib import Path
import struct
import tempfile
import unittest

from tools import gba_m9_verify as verify
from tools.ds_to_gba import kanto_legendaries_m5 as content


class KantoLegendaries(unittest.TestCase):
    def test_encounters_have_explicit_locations_tiers_and_distinct_flags(self):
        expected = {
            "Mewtwo": ("CeruleanCave_B1F_Frlg", (7, 12), 52, 70),
            "Articuno": ("SeafoamIslands_B4F_Frlg", (9, 2), 50, 81),
            "Zapdos": ("PowerPlant_Frlg", (5, 11), 50, 81),
            "Moltres": ("Johto_VictoryRoad_2F", (6, 10), 50, 81),
            "Electrode1": ("PowerPlant_Frlg", (36, 5), 30, 65),
            "Electrode2": ("PowerPlant_Frlg", (30, 38), 30, 65),
        }
        self.assertEqual(len(content.ENCOUNTERS), len(expected))
        flags = []
        for encounter in content.ENCOUNTERS:
            self.assertEqual((encounter.header, encounter.position, verify.expect_level(encounter.tier, 5),
                              verify.expect_level(encounter.tier, 78)), expected[encounter.name])
            flags.append(encounter.receipt)
            if encounter.hide:
                self.assertIn("next visit", encounter.withdrawal)
                self.assertLess(encounter.hide, 0x20)
                self.assertEqual(encounter.graphics, f"SPECIES({encounter.species})")
                self.assertEqual(verify.object_graphics(encounter, {"SPECIES_" + encounter.species: 150}), 0x4096)
                flags.append(encounter.hide)
            else:
                self.assertEqual(encounter.graphics, "ITEM_BALL")
        self.assertEqual(len(set(flags)), len(flags))

    def test_allocation_rejects_macro_and_map_collisions(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            flags = tree / "include/constants/flags.h"
            flags.parent.mkdir(parents=True)
            baseline = "\n".join(f"#define FLAG_UNUSED_0x{enc.receipt:X} 0x{enc.receipt:X}" for enc in content.ENCOUNTERS)
            baseline += "\n" + "\n".join(f"#define {enc.object_flag} {enc.hide}" for enc in content.ENCOUNTERS if enc.hide)
            flags.write_text(baseline + "\n#define FLAG_VISITED_EXAMPLE (0x4BB + 1)\n")
            with self.assertRaisesRegex(ValueError, "conflicting owners"):
                content.register_flags(tree)
            flags.write_text(baseline + "\n")
            script = tree / "data/maps/unrelated/scripts.inc"
            script.parent.mkdir(parents=True)
            for collision in ("call_if_set FLAG_TEMP_C, Example", "setflag 0x4BC", "goto_if_set 1212, Example"):
                script.write_text("\t" + collision + "\n")
                with self.subTest(collision=collision), self.assertRaisesRegex(ValueError, "already referenced"):
                    content.register_flags(tree)
            script.unlink()
            content.register_flags(tree)
            self.assertIn("#ifdef HORIZON_M5_WORLD\n#define FLAG_HORIZON_MEWTWO_CAUGHT 0x4BC", flags.read_text())

    def test_cave_enrichment_preserves_slots_levels_and_other_tables(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "src/data/wild_encounters.json"
            path.parent.mkdir(parents=True)
            original = [{"species": "SPECIES_DITTO", "min_level": n, "max_level": n} for n in range(50, 62)]
            maps = list(content.CERULEAN_WILD) + ["MAP_POWER_PLANT"]
            rows = [{"map": name, "land_mons": {"encounter_rate": 7, "mons": original}} for name in maps]
            path.write_text(json.dumps({"wild_encounter_groups": [{"encounters": rows}]}))
            content.enrich_cerulean_encounters(Path(work))
            staged = json.loads(path.read_text())["wild_encounter_groups"][0]["encounters"]
            for row in staged[:-1]:
                slots = row["land_mons"]["mons"]
                self.assertEqual([slot["min_level"] for slot in slots], list(range(50, 62)))
                self.assertEqual([slots[i]["species"] for i in (5, 10)],
                                 ["SPECIES_" + species for species in content.CERULEAN_WILD[row["map"]]])
                self.assertEqual(row["land_mons"]["encounter_rate"], 7)
            self.assertEqual(rows[-1], staged[-1])

    def test_linked_flag_scan_checks_object_templates_and_hidden_items(self):
        base = verify.ROM_START
        data = bytearray(256)
        struct.pack_into("<I", data, 4, base + 40)
        struct.pack_into("<BBBBIIII", data, 40, 1, 0, 0, 1, base + 80, 0, 0, base + 104)
        struct.pack_into("<B", data, 80, 2)
        struct.pack_into("<H", data, 100, 0x4BC)
        struct.pack_into("<hhxB2xI", data, 104, 0, 0, 7, (0x4BC - 0x1F4) << 11)
        self.assertEqual(verify.flag_uses(data, {0x231A: base}, {0x4BC}),
                         {0x4BC: [(0x231A, 2), (0x231A, "hidden item")]})

    def test_route_solver_respects_directed_edges_and_detects_no_path(self):
        start, first, last = (0, 0), (0, 1), (0, 2)
        graph = {start: {first}, first: {last}, last: set()}
        self.assertEqual(verify.shortest_path(graph, start, {last}), [first, last])
        self.assertIsNone(verify.shortest_path(graph, last, {start}))


if __name__ == "__main__":
    unittest.main()
