"""Asset-free M14 policy, text, placement and Continue regressions."""

from collections import Counter
import json
from pathlib import Path
import tempfile
import unittest

from tools.ds_to_gba.donor_parity_m5 import DonorDialogue, Labels, PINS
from tools.ds_to_gba.donor_placement_m5 import extent, freeze_prefix, scene_cells, viewport
from tools.ds_to_gba.kanto_parity_m5 import MANIFEST, canon


class DonorParity(unittest.TestCase):
    def test_inventory(self):
        rows = json.loads(MANIFEST.read_text())
        self.assertEqual(len({(m, j) for m, j, *_ in rows}), 400)
        self.assertEqual(len({(m, lid) for m, _, lid, *_ in rows}), 400)
        trainers = [r for r in rows if r[3].isdigit()]
        ids = Counter(int(r[3]) for r in trainers)
        self.assertEqual(set(ids), set(range(979, 1201)))
        self.assertEqual(Counter(ids.values()), {1: 215, 2: 7})
        by_map = Counter(row[0] for row in trainers)
        self.assertEqual(sum(v for k, v in by_map.items() if k.startswith("Route")), 164)
        self.assertEqual(sum(v for k, v in by_map.items() if k.endswith(("_Gym", "_Dojo"))), 38)
        self.assertEqual((by_map["Route1"], by_map["SaffronCity_Dojo"], by_map["VermilionCity_Gym"]), (0, 4, 3))
        self.assertTrue(any(r[0] == "Route21_North" and r[-1].endswith("_Ronald") for r in rows))
        self.assertFalse(any("Koichi" in r[-1] or "Rocket" in r[-1] for r in trainers))
        civilians = [r for r in rows if not r[3].isdigit()]
        self.assertEqual(len(civilians), 171)
        self.assertEqual(sum(r[3].startswith("pure") for r in civilians), 148)
        self.assertFalse(any("Pallet" in r[0] or r[0] in ("Route25", "PowerPlant", "Route23") for r in civilians))
        self.assertEqual(sum(not r[3].endswith("-fallback") for r in civilians), 138)

    def test_pins(self):
        lock = json.loads((Path(__file__).parents[1] / "config/gba-engine.lock.json").read_text())
        for region, (_, commit) in PINS.items():
            self.assertEqual(lock["donors"][region]["commit"], commit)

    def test_text_and_controls(self):
        labels = Labels(['A::\n .string "a\\n"\n .string "b\\lc\\p{PLAYER}$"\n',
                         'B::\n .string "a$"\nB::\n .string "a$"\n'])
        self.assertEqual(labels.text("A"), r"a\nb\lc\p{PLAYER}")
        for key in ("B", "Missing"):
            with self.assertRaises(ValueError):
                labels.text(key)
        for value in ("{RIVAL}$", "{STR_VAR_1}$", "{COLOR RED}$", r"\v$", "a"):
            with self.assertRaises(ValueError):
                Labels([f'A::\n .string "{value}"']).text("A")
        writer = DonorDialogue.__new__(DonorDialogue)
        writer.glyph = {"a": 1, " ": 0}
        writer.widths = [8] * 256
        writer.scripts, writer.max_width = [], 0
        writer.render("A", "a" * 19 + r" {PLAYER}\pa\la")
        self.assertIn(r"\n{PLAYER}\pa a", writer.scripts[0])
        self.assertEqual(writer.width("a" * 19 + "{PLAYER}"), 208)
        with self.assertRaises(ValueError):
            writer.render("B", "a" * 27)

    def test_reject_effects_in_unselected_branch_and_cycles(self):
        for op in ("giveitem ITEM_TEST", "setflag FLAG_TEST", "warp MAP_TEST", "special Test",
                   "goto_if_set FLAG_TEST, A", "pokemart Test", "setvar VAR_TEST, 1", "trainerbattle_single A, B, C"):
            labels = Labels([f"A::\n goto_if_set FLAG_TEST, B\n msgbox X\n end\nB::\n {op}\n end"])
            with self.assertRaises(ValueError):
                labels.civilian("A")

    def test_canon_checks_across_line_breaks(self):
        for text in ("TEA", "SEVII", "S.S.\\lANNE", "CINNABAR\\nGYM", "POKéMON\\pTOWER", "KOGA", "GIOVANNI"):
            with self.assertRaises(ValueError):
                canon("test", text)

    def test_stable_prefix(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            (tree / "include").mkdir()
            header = tree / "include/horizon_m83_kanto_objects.h"
            header.write_text("case MAP_A: return count - 2;\ncase MAP_B: return 1;\n")
            before = {"MAP_A": [None] * 5, "MAP_B": [None], "MAP_C": [None]}
            starts = freeze_prefix(tree, before, {"MAP_A": {7}, "MAP_C": {2}})
            self.assertEqual(starts, {"MAP_A": 3, "MAP_B": 1, "MAP_C": 1})
            self.assertNotIn("count", header.read_text())
            for source in ("case MAP_A: return count - 6;", "case MAP_A: return count;",
                           "case MAP_A: return 1;\ncase MAP_A: return 2;"):
                header.write_text(source)
                with self.assertRaises(ValueError):
                    freeze_prefix(tree, before, {})

    def test_temporary_cast_retreat_and_player_walk_are_protected(self):
        reserved = scene_cells()
        self.assertIn((18, 8), reserved["MAP_JOHTO_VICTORY_ROAD_GATEHOUSE"])
        self.assertIn((11, 24), reserved["MAP_SINNOH_CANALAVE_CITY"])
        self.assertIn((14, 23), reserved["MAP_SINNOH_SPEAR_PILLAR"])
        self.assertIn((16, 80), reserved["MAP_SINNOH_ETERNA_FOREST"])
        self.assertIn((11, 8), reserved["MAP_SINNOH_GALACTIC_HQ_CONTROL_ROOM"])

    def test_viewport_counts_each_patrol_once(self):
        obj = dict(x=0, y=0, movement_range_x=2, movement_range_y=1, script="A",
                   movement_type="MOVEMENT_TYPE_FACE_DOWN")
        self.assertEqual(extent(obj), {(0, 0)})
        outside = dict(obj, x=21, movement_type="MOVEMENT_TYPE_WANDER_LEFT_AND_RIGHT")
        self.assertEqual(viewport([obj] * 13 + [outside]), 16)
        self.assertEqual(viewport([obj] * 14 + [outside]), 17)
        self.assertEqual(viewport([dict(obj, script="NULL"), dict(obj, x=-128, y=-128)]), 3)

    def test_johto_inventory_and_banks(self):
        from tools.ds_to_gba import johto_parity_m5 as j
        rows = json.loads(j.MANIFEST.read_text())
        self.assertEqual(len({(room, index) for room, index, *_ in rows}), 179 + 183)
        placed = [r for r in rows if r[2]]
        self.assertEqual(len({(room, lid) for room, _, lid, *_ in placed}), len(placed))
        trainers = [r for r in rows if r[3].isdigit()]
        self.assertEqual(len(trainers), 179)
        groups = Counter("route" if n.startswith("Route") else "gym" if n.endswith("_Gym") else "other"
                         for n, *_ in trainers)
        self.assertEqual(groups, {"route": 97, "gym": 29, "other": 53})
        ids = Counter(int(r[3]) for r in trainers)
        self.assertEqual(Counter(ids.values()), {1: 173, 2: 3})
        self.assertEqual(set(ids), {*range(858, 864), *range(2982, 3152)})
        self.assertEqual({j.slot(i) for i in ids}, {*range(858, 864), *range(961, 968), *range(512, 675)})
        self.assertEqual(j.slot(2988), 967)
        self.assertEqual([r[0] for r in trainers if r[3] == "2988"], ["GoldenrodCity_UndergroundSwitches"])
        self.assertTrue(any(r[4].endswith("_Tully") for r in trainers))
        self.assertFalse(any(r[0] in j.LEGACY_FALLBACK_MAPS or r[0].endswith("_PokemonCenter_2F")
                             or r[0].startswith(("RocketHQ", "NewBarkTown", "RadioTower_Observation")) for r in placed))
        self.assertEqual(sum(r[0] == "MahoganyTown_Gym" for r in trainers), 5)
        self.assertEqual(len(placed)-len(trainers), 128)
        for tid in (854, 855, 864, 881, 2933, 2969, 2981, 3152):
            with self.assertRaises(ValueError):
                j.slot(tid)
        for value in ("TEAM\\nROCKET", "POKéGEAR", "HM01", "{RIVAL}", "{STR_VAR_2}", "POKéATHLON", "CONTEST"):
            with self.assertRaises(ValueError):
                j.canon("test", value)

    def test_johto_policy_selects_only_validated_dialogue(self):
        from tools.ds_to_gba import johto_parity_m5 as j
        labels = Labels(["A::\n goto_if_set FLAG_TEST, B\n msgbox First\n end\n"
                         "B::\n msgbox Second\n end\n"
                         'First::\n .string "one$"\nSecond::\n .string "two$"'])
        writer = DonorDialogue.__new__(DonorDialogue)
        writer.glyph = {c: i for i, c in enumerate("onetw")}
        writer.widths, writer.scripts, writer.max_width = [8] * 256, [], 0
        self.assertEqual(j.dialogue(writer, labels, "A", "deny", "Unused"), {})
        self.assertFalse(writer.scripts)
        j.dialogue(writer, labels, "A", "default", "A1")
        self.assertIn('"one$"', writer.scripts[0])
        j.dialogue(writer, labels, "A", "alternate", "A2")
        self.assertIn('"two$"', writer.scripts[2])
        self.assertEqual(set(j.dialogue(writer, labels, "A", "PROTON", "A3")), {"Cleared", "Text"})
        self.assertIn("HORIZON_M4_FLAG_PROTON", writer.scripts[-1])
        for policy in ("choice", "pure", "unknown"):
            with self.assertRaises(ValueError):
                j.dialogue(writer, labels, "A", policy, "Bad")

    def test_merge_masks_and_high_bits(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            (tree / "include").mkdir()
            for room, lid in (("MAP_A", 33), ("MAP_B", 64)):
                (tree / "include" / room).write_text("")
                freeze_prefix(tree, {room: []}, {room: {lid}}, room)
            masks = tree / "include/horizon_m14_objects.h"
            self.assertEqual(masks.read_text().splitlines(), [
                "    {MAP_A, 0x100000000ULL},", "    {MAP_B, 0x8000000000000000ULL},"])
            for room, lid in (("MAP_A", 1), ("MAP_C", 65)):
                with self.assertRaises(ValueError):
                    freeze_prefix(tree, {"MAP_B": [], room: []}, {room: {lid}}, "MAP_B")

    def test_battle_callbacks_are_opt_in(self):
        labels = Labels(["A::\n trainerbattle_single T, Intro, Lost, Callback\n msgbox Post, MSGBOX_NPC\n end"])
        with self.assertRaises(ValueError):
            labels.battle("A")
        self.assertEqual(labels.battle("A", ("Callback",)), ("T", ["Intro", "Lost", "Post"]))

    def test_sinnoh_census_and_preserved_slots(self):
        from tools.ds_to_gba import sinnoh_parity_m5 as s
        rows = json.loads(s.MANIFEST.read_text())
        self.assertEqual(len({(s.SOURCES[n], i) for n, i, *_ in rows}), 359 + 493 + 29 + 6)
        placed = [r for r in rows if r[2]]
        self.assertEqual(len({(n, lid) for n, _, lid, *_ in placed}), len(placed))
        self.assertNotIn(("Sinnoh_ROUTE_211_EAST", 8), {(n, lid) for n, _, lid, *_ in placed})
        ids = Counter(int(r[3]) for r in placed if r[3].isdigit())
        self.assertEqual(set(ids), {*range(1967, 1972), *range(2028, 2371)})
        self.assertEqual(Counter(ids.values()), {1: 337, 2: 11})
        regular = [s.SOURCES[n] for n, _, _, p, *_ in placed if p.isdigit() and 2028 <= int(p) <= 2364]
        self.assertEqual(Counter("gym" if "Gym" in n else "route" if n.startswith("Route") else "other"
                                 for n in regular), dict(gym=25, route=243, other=80))
        self.assertEqual(regular.count("StarkMountain_Room2_East"), 10)
        self.assertEqual(Counter(p for _, _, _, p, *_ in rows if not p.isdigit()),
                         dict(pure=273, alternate=1, default=6, choice=2, deny=184, protected=3, story=53, mart=6))
        self.assertEqual({(s.SOURCES[n], i) for n, i, _, p, *_ in rows if p == "mart"}, set(s.STORES))
        for city, counts in (("SUNYSHORE", [2, 3, 3]), ("HEARTHOME", [3, 3])):
            rooms = Counter(n for n, _, _, p, *_ in placed if city+"_CITY_GYM" in n and p.isdigit())
            self.assertEqual([rooms[n] for n in sorted(rooms)], counts)

    def test_sinnoh_adapters_fail_closed(self):
        from tools.ds_to_gba import sinnoh_parity_m5 as s
        for word in ("Great Marsh", "Pokétch", "Underground", "Super Contest", "Honey", "HM08", "Nintendo WFC",
                     "Galactic", "{RIVAL}", "{STR_VAR_2}", "Wi-Fi"):
            with self.assertRaises(ValueError):
                s.canon("fixture", word)
        s.canon("fixture", "Hello, {PLAYER}!")
        party = ("Name: Test\nClass: Youngster\nPic: Youngster\nGender: Male\nAI: Basic Trainer\n"
                 "Double Battle: No\n\nPidgey @ ITEM_ORAN_BERRY\nLevel: 8\n- Gust")
        record, mons = s.trainer_party(party, 2028, False)
        self.assertIn("TRAINER_HORIZON_SINNOH_2028", record)
        self.assertEqual(mons, [("SPECIES_PIDGEY", 8, "ITEM_ORAN_BERRY", ["MOVE_GUST"])])
        for invalid in (party.replace("No", "Yes"), party+"\nUnexpected: 1"):
            with self.assertRaises(ValueError):
                s.trainer_party(invalid, 2028, False)
