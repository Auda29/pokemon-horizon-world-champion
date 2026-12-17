"""Asset-free checks for the M5 northeast Sinnoh adapter."""

import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest

from tools import gba_m9_verify as verify
from tools.ds_to_gba import johto_m92_expansion as m92, johto_m93_legendaries as m93
from tools.ds_to_gba import sinnoh_m94_expansion as base, sinnoh_m94b_battlezone as zone


def roster(module):
    return {module.map_id(n): module.FIRST_MAP+i for i, n in enumerate(module.MAPS)}


class BattleZone(unittest.TestCase):
    def test_append_only(self):
        groups = {"group_order": [str(i) for i in range(83)] + ["gMapGroup_WorldChampionship"]}
        base.append_group(groups, base.MAPS, 0x5400)
        prefix = groups[base.GROUP][:]
        base.append_group(groups, zone.MAPS, zone.FIRST_MAP)
        self.assertEqual(groups[base.GROUP][:16], prefix)
        self.assertEqual(len(groups[base.GROUP]), 56)
        self.assertEqual(tuple(roster(zone).values()), tuple(range(0x5410, 0x5438)))
        self.assertEqual(zone.MAPS[::7][:3], zone.TOWNS)
        self.assertEqual(zone.MAPS[-6:], (*zone.MOUNTAIN, "Route224"))
        with self.assertRaises(ValueError):
            base.append_group(groups, zone.MAPS, zone.FIRST_MAP)

    def test_complete_roster_only(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
        self.addCleanup(sys.path.pop, 0)
        from gba_m5_verify import linked_roster_totals, linked_world_totals
        world, ids = {}, {}
        for module, name, delta in ((m92, "johto_m92", 100), (m93, "johto_m93", 84),
                                    (base, "sinnoh_m94a", 50), (zone, "sinnoh_m94b", 92)):
            maps = roster(module)
            ids.update(maps)
            world[name] = dict(map_count=len(maps), maps=maps, warp_count=delta)
        self.assertEqual(linked_roster_totals(ids, None, world), (1331, 3807))
        for bad in (ids | {"MAP_UNKNOWN": 0x5438}, ids | {zone.map_id(zone.FIGHT): 0x5411},
                    {n: v for n, v in ids.items() if v != 0x5415}):
            with self.assertRaises(ValueError):
                linked_roster_totals(bad)
        del world["sinnoh_m94a"]
        with self.assertRaises(ValueError):
            linked_world_totals(world)

    def test_route_225_bridge_does_not_join_different_elevations(self):
        tiles = {p: (level << 12, 0) for p, level in enumerate((3, 15, 15, 3, 4, 4, 0))}
        edges = {0: {1}, 1: {0, 2, 4}, 2: {1, 3, 5}, 3: {2}, 4: {1}, 5: {2}}
        self.assertEqual(verify.bridge_walk(edges, tiles, 0), {0, 1, 2, 3})
        self.assertEqual(verify.bridge_walk(edges, tiles, 4), {4, 1, 2, 5})
        self.assertIsNone(verify.bridge_walk(edges, tiles, 0, {5}))
        edges.update({3: {2, 6}, 6: {5}})
        self.assertEqual(verify.bridge_walk(edges, tiles, 0, {5}), [1, 2, 3, 6, 5])

    def test_gate_and_victory_road(self):
        def warp(i):
            return dict(x=i, y=24, dest_map="MAP_FIGHT_AREA", dest_warp_id="0")
        rooms = {n: dict(warp_events=[warp(i) for i in range(6)], connections=None) for n in zone.MAPS}
        rooms[zone.RESORT]["warp_events"] = [warp(i) for i in range(4)]
        counts = {n: len(room["warp_events"]) for n, room in rooms.items()}
        original = [warp(i) for i in range(12)]
        rooms[zone.VICTORY] = dict(warp_events=original.copy())
        sources = {n: dict(connections=None) for n in zone.MAPS}
        sources["Route224"]["connections"] = [dict(map="MAP_SEABREAK_PATH_SOUTH")]
        rooms[zone.GATE]["warp_events"][1]["dest_map"] = "MAP_BATTLE_FRONTIER_OUTSIDE_WEST"
        zone.connect(rooms, sources)
        resort = rooms[zone.RESORT]["warp_events"]
        self.assertEqual([(resort[i]["dest_map"], resort[i]["dest_warp_id"]) for i in (0, 2, 4)], [
            (zone.map_id(zone.CENTERS[2]), "0"), (zone.map_id("ResortArea_House"), "0"),
            (zone.map_id("ResortArea_House"), "1")])
        self.assertEqual([w["dest_warp_id"] for w in rooms[zone.CENTERS[2]]["warp_events"][:2]], ["0", "0"])
        self.assertEqual([w["dest_warp_id"] for w in rooms["ResortArea_House"]["warp_events"][:2]], ["2", "4"])
        self.assertIsNone(rooms["Route224"]["connections"])
        self.assertEqual(len(rooms[zone.GATE]["warp_events"]), 1)
        self.assertEqual(rooms[zone.VICTORY]["warp_events"][:12], original)
        self.assertEqual(rooms[zone.VICTORY]["warp_events"][12],
                         dict(x=43, y=32, elevation=0, dest_map=zone.map_id("Route224"), dest_warp_id="0"))
        back = rooms["Route224"]["warp_events"][0]
        self.assertEqual((back["dest_map"], back["dest_warp_id"]), (zone.map_id(zone.VICTORY), "12"))
        self.assertEqual(sum(len(rooms[n]["warp_events"])-counts[n] for n in zone.MAPS
                             if n != zone.GATE and not n.endswith("_2F")), 9)

    def test_route_224_has_a_closed_perimeter_to_the_north_and_west(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)/"data/layouts"/zone.header("Route224")
            folder.mkdir(parents=True)
            (folder/"map.bin").write_bytes(b"\x70\x11"*12)
            tile = zone.adapt_floor(Path(work), "Route224", dict(width=4, height=3))
            for y in range(3):
                for x in range(4):
                    self.assertEqual(tile(x, y), 0x1570 if not x or not y else 0x1170)

    def test_saved_flags_and_training_slots(self):
        self.assertEqual(set(zone.FLAGS), {0x301C, *range(0x3020, 0x3030)})
        self.assertFalse(set(zone.FLAGS.values()) & set(base.FLAGS.values()))
        for bit in zone.FLAGS:
            game = SimpleNamespace(save_variable=lambda v: 1 << (bit%16) if v == 0x40FD+(bit-0x3000)//16 else 0)
            self.assertEqual([k for k in base.FLAGS | zone.FLAGS if verify.event_flag(game, k)], [bit])
        slots = {tid-1903 for tid, *_ in zone.TRAINERS}
        self.assertEqual(len(slots), 8)
        self.assertTrue(slots <= set(range(117, 1024)) - {864})
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            path = tree / "include/constants/vars.h"
            path.parent.mkdir(parents=True)
            path.write_text("#define VAR_UNUSED_0x40FF 0x40FF\n#define VARS_END 0x40FF\n")
            zone.check_saved_word(tree)
            (tree/"data").mkdir()
            (tree/"data/check.inc").write_text("setvar 0x40FF, 1\n")
            with self.assertRaises(ValueError):
                zone.check_saved_word(tree)

    def test_heatran_and_sailor(self):
        enc = zone.HEATRAN
        self.assertEqual(enc.tier, (70, 6, 85))
        self.assertEqual([verify.expect_level(enc.tier, t) for t in (1, 78, 100)], [70, 84, 85])
        d = SimpleNamespace(text=lambda *args: None)
        script = base.battle_script(enc, d)
        self.assertIn("goto_if_unset FLAG_HORIZON_M94_RETURNED, HorizonM94_Heatran_Hide", script)
        self.assertIn("horizon_static_battle SPECIES_HEATRAN, 70, 6, 85", script)
        self.assertEqual(script.count("setflag "+enc.permanent_flag), 1)
        self.assertIn(enc.script+"_Caught:\n\tsetflag "+enc.permanent_flag, script)
        self.assertNotIn(enc.permanent_flag, script.split(enc.script+"_Withdraw:")[1])
        for outcome in ("WON", "RAN", "PLAYER_TELEPORTED"):
            self.assertIn("B_OUTCOME_"+outcome+", "+enc.script+"_Withdraw", script)
        quest = zone.quests(d)
        self.assertIn(base.story(203), quest)
        self.assertIn("warp MAP_SINNOH_FIGHT_AREA", quest)
        self.assertIn("warp MAP_SINNOH_SNOWPOINT_CITY", quest)
        entry, speakers = quest.split("HorizonM94_ClubBuck::")
        buck, grandpa = speakers.split("HorizonM94_Grandpa::")
        self.assertIn("goto_if_unset FLAG_HORIZON_M94_STONE, HorizonM94_ClubReady", entry)
        self.assertIn("setflag FLAG_HORIZON_M94_RETURNED", buck)
        self.assertNotIn("setflag FLAG_HORIZON_M94_RETURNED", grandpa)
        for key in ("ReturnStone", "BuckAwake", "BuckCaught"):
            self.assertIn(f"msgbox HorizonM94_{key}Text", buck)
            self.assertTrue(zone.QUEST_TEXT[key].startswith("BUCK:"))
        for key in ("Hint", "AskBuck", "AwakeHeatran", "QuietMountain"):
            self.assertIn(f"msgbox HorizonM94_{key}Text", grandpa)
            self.assertNotIn("BUCK:", zone.QUEST_TEXT[key])

    def test_chart_and_wild_tables(self):
        self.assertEqual({zone.section(n) for n in zone.MAPS}, zone.CHART.keys())
        cells = {(x, y) for x, y, _ in zone.CHART.values()}
        self.assertEqual(len(cells), 11)
        self.assertTrue(cells.isdisjoint(pos[:2] for pos in base.CHART.values()))
        self.assertEqual(cells, {(15, 3), (16, 1), (20, 4), (18, 0), (22, 6), (15, 1),
                                 (17, 1), (18, 1), (19, 1), (19, 3), (16, 3)})
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"src/data/wild_encounters.json"
            path.parent.mkdir(parents=True)
            path.write_text('{"wild_encounter_groups":[{"encounters":[]}]}')
            zone.wild(Path(work))
            rows = json.loads(path.read_text())["wild_encounter_groups"][0]["encounters"]
            self.assertEqual(len(rows), 4*14)
            self.assertEqual(len({r["base_label"] for r in rows}), len(rows))
            for row in rows:
                for kind, count in (("land_mons", 12), ("water_mons", 5), ("fishing_mons", 10)):
                    if kind in row:
                        slots = row[kind]["mons"]
                        self.assertEqual(len(slots), count)
                        self.assertTrue(all(50 <= s["min_level"] <= s["max_level"] <= 65 for s in slots))


if __name__ == "__main__":
    unittest.main()
