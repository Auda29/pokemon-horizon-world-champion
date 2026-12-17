"""Asset-free contracts for the append-only Sinnoh postgame."""

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from tools import gba_m9_verify as verify
from tools.ds_to_gba import johto_m92_expansion as m92, johto_m93_legendaries as m93, sinnoh_m94_expansion as m94


def roster(module):
    return {module.map_id(n): module.FIRST_MAP+i for i, n in enumerate(module.MAPS)}


class SinnohExpansion(unittest.TestCase):
    def test_append_only_group_and_next_slot(self):
        groups = {"group_order": [str(i) for i in range(83)] + ["gMapGroup_WorldChampionship"]}
        m94.append_group(groups, m94.MAPS, 0x5400)
        self.assertEqual(groups["group_order"][84], "gMapGroup_SinnohExpansion")
        self.assertEqual(groups[m94.GROUP], ["Sinnoh_" + n for n in (
            "SnowpointTemple_1F", *(f"SnowpointTemple_B{i}F" for i in range(1, 6)),
            "TurnbackCave_Entrance", "TurnbackCave_Pillar1", "TurnbackCave_Pillar2", "TurnbackCave_Pillar3",
            "TurnbackCave_Room1", "TurnbackCave_Room2", "TurnbackCave_Room3", "TurnbackCave_GiratinaRoom",
            "FullmoonIsland", "FullmoonIsland_Forest")])
        with self.assertRaises(ValueError):
            m94.append_group(groups, ("TooEarly",), 0x540F)
        m94.append_group(groups, ("Next",), 0x5410)
        self.assertEqual(groups[m94.GROUP][16], "Sinnoh_Next")
        with self.assertRaises(ValueError):
            m94.append_group({"group_order": ["wrong"]*84}, m94.MAPS, 0x5400)

    def test_reject_incomplete_or_reassigned_suffix(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
        from gba_m5_verify import linked_roster_totals, linked_world_totals
        old, middle, new = map(roster, (m92, m93, m94))
        world = dict(johto_m92=dict(map_count=27, maps=old), johto_m93=dict(map_count=19, maps=middle, warp_count=84),
                     sinnoh_m94a=dict(map_count=16, maps=new, warp_count=50))
        self.assertEqual(linked_world_totals(world), (1291, 3715))
        self.assertEqual(linked_roster_totals(old | middle | new), (1291, 3715))
        for bad in (old | new, middle | new, old | middle | new | {"MAP_UNKNOWN": 0x5410},
                    old | middle | new | {next(iter(new)): 0x5402}):
            with self.assertRaises(ValueError):
                linked_roster_totals(bad)
        new.popitem()
        with self.assertRaises(ValueError):
            linked_world_totals(world)

    def test_model_b_levels_and_permanent_state(self):
        self.assertEqual([e.name for e in m94.ENCOUNTERS],
                         "Uxie Mesprit Azelf Dialga Palkia Rotom Regigigas Cresselia Giratina".split())
        for e in m94.ENCOUNTERS:
            with self.subTest(encounter=e.name):
                expected = {"Rotom": (20, 65, 65), "Giratina": (47, 84, 85)}.get(
                    e.name, (70, 84, 85) if e.name in ("Dialga", "Palkia", "Regigigas") else (50, 81, 82))
                self.assertEqual(tuple(verify.expect_level(e.tier, t) for t in (1, 78, 100)), expected)
                script = m94.battle_script(e, SimpleNamespace(text=lambda *args: None))
                self.assertIn(f"horizon_static_battle SPECIES_{e.species}, ", script)
                self.assertIn(f"{e.script}_Caught:\n\tsetflag {e.permanent_flag}", script)
                self.assertNotIn(e.permanent_flag, script.split(e.script+"_Withdraw:")[1])
                self.assertIn(f"clearflag {e.object_flag}", script)
                self.assertNotIn("FLAG_TEMP_7", script)
                if e.name in ("Dialga", "Palkia"):
                    self.assertIn("FLAG_HORIZON_M94_ADAMANT", script)
                    self.assertIn("FLAG_HORIZON_M94_LUSTROUS", script)
                    self.assertIn(m94.story(199), script)
                if e in m94.ENCOUNTERS[:3]:
                    self.assertIn(m94.story(197), script)

    def test_saved_words_do_not_alias(self):
        self.assertEqual(len(set(m94.FLAGS.values())), 28)
        for flag in m94.FLAGS:
            self.assertIn(flag, range(0x3000, 0x3020))
            game = SimpleNamespace(save_variable=lambda v: 1 << (flag%16) if v == 0x40FD+(flag-0x3000)//16 else 0)
            self.assertEqual([n for n in m94.FLAGS if verify.event_flag(game, n)], [flag])

    def test_both_entry_hooks_chain_existing_scripts(self):
        with TemporaryDirectory() as work:
            path = Path(work)/"scripts.inc"
            path.write_text("Lake_MapScripts::\n\tmap_script MAP_SCRIPT_ON_LOAD, OldLoad\n"
                            "\tmap_script MAP_SCRIPT_ON_TRANSITION, OldTransition\n\t.byte 0\n")
            m94.add_transition(path, "Lake", ["Reset"], milestone="M94")
            script = path.read_text()
            for suffix in ("Load", "Transition"):
                self.assertIn(f"Lake_M94{suffix}::\n\tcall Reset\n\tgoto Old{suffix}", script)

    def test_every_chart_section_registers_its_donor_cell(self):
        with TemporaryDirectory() as work:
            tree = Path(work)
            folder = tree/"src/data/region_map"
            folder.mkdir(parents=True)
            (tree/"include").mkdir()
            (folder/"region_map_sections.json").write_text('{"map_sections":[]}')
            selector = tree/"include/regions.h"
            selector.write_text("    case MAPSEC_SINNOH_TWINLEAF_TOWN:\n        return REGION_SINNOH;\n")
            m94.install_chart(tree)
            sections = json.loads((folder/"region_map_sections.json").read_text())["map_sections"]
            self.assertEqual(len(sections), 3)
            for entry in sections:
                self.assertIn("case " + entry["id"] + ":", selector.read_text())
                self.assertEqual(entry["region"], "REGION_SINNOH")
                x, y = entry["x"], entry["y"]
                self.assertTrue(0 < x < 28 and 0 < y < 15)
            self.assertEqual({(r["x"], r["y"]) for r in sections}, {(10, 1), (18, 8), (2, 2)})

    def test_turnback_directions_and_external_anchors(self):
        rooms = {n: dict(warp_events=[]) for n in (*m94.MAPS, m94.CITY, m94.SPRING)}
        rooms[m94.TEMPLE[0]]["warp_events"] = [dict(dest_map="MAP_SNOWPOINT_CITY")]
        rooms[m94.SPRING]["warp_events"] = [{}, {}, dict(x=23, y=11, dest_map="MAP_SINNOH_DISTORTION_WORLD_GIRATINA_ROOM")]
        for n in m94.CAVE:
            rooms[n]["warp_events"] = [dict(dest_map="MAP_OLD") for _ in range(4)]
        m94.connect(rooms)
        self.assertEqual(rooms[m94.SPRING]["warp_events"][2]["dest_map"], m94.map_id(m94.PATH[0]))
        self.assertEqual([r["x"] for r in rooms[m94.CITY]["warp_events"]], [16, 17])
        self.assertEqual(set(m94.PATH), set(m94.CAVE))
        for a, b in zip(m94.PATH, m94.PATH[1:]):
            for slot in (0, 1):
                out = rooms[a]["warp_events"][slot]
                self.assertEqual(out["dest_map"], m94.map_id(b))
                self.assertEqual(rooms[b]["warp_events"][int(out["dest_warp_id"])]["dest_map"], m94.map_id(a))


if __name__ == "__main__":
    unittest.main()
