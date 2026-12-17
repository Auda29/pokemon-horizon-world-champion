"""M9.2 release map ID contracts that run without private inputs."""

import unittest
import tempfile
import json
from pathlib import Path
import sys

from tools import gba_m9_verify as verify
from tools.ds_to_gba import johto_m92_expansion as content
from tools.ds_to_gba.sinnoh_reach_m5 import TravelGraph
from types import SimpleNamespace


class JohtoMapIds(unittest.TestCase):
    def setUp(self):
        self.legacy = {0x4B2E: "Johto_GoldenrodCity", 0x4B7E: "Johto_MtSilverSummit"}
        self.legacy.update({packed: f"Johto_Existing{packed:#x}" for packed in range(0x4E00, 0x4E18)})
        self.constants = {
            verify.GOLDENROD: 0x4B2E,
            verify.SUMMIT: 0x4B7E,
            "MAP_EXISTING_RESERVED": 0x4F05,
        }

    def audit(self, current, constants=None):
        return verify.audit_map_ids(current, self.legacy, self.constants if constants is None else constants,
                                    self.constants)

    def test_accepts_existing_release_and_consecutive_new_slots(self):
        self.assertEqual(self.audit(self.legacy), {})
        new = {0x4E18: "Johto_NewCave", 0x4E19: "Johto_NewTownInterior"}
        constants = self.constants | {"MAP_JOHTO_NEW_CAVE": 0x4E18, "MAP_JOHTO_NEW_TOWN_INTERIOR": 0x4E19}
        self.assertEqual(self.audit(self.legacy | new, constants), new)

    def test_rejects_replaced_or_unlinked_legacy_map_header(self):
        with self.assertRaisesRegex(ValueError, "0x4b7e no longer links Johto_MtSilverSummit"):
            self.audit(self.legacy | {0x4B7E: "Johto_Replacement"})
        with self.assertRaisesRegex(ValueError, "0x4b2e no longer links Johto_GoldenrodCity"):
            self.audit({packed: header for packed, header in self.legacy.items() if packed != 0x4B2E})

    def test_rejects_moved_legacy_constants_including_reserved_slots(self):
        for name in self.constants:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, f"Legacy constant {name}"):
                self.audit(self.legacy, self.constants | {name: 0x4E18})

    def test_rejects_gap_wrong_group_or_activated_reserved_slot(self):
        for packed in (0x4E19, 0x4F05, 0x4F18):
            with self.subTest(packed=hex(packed)), self.assertRaisesRegex(ValueError, "consecutive Johto2 slots"):
                self.audit(self.legacy | {packed: "Johto_NewCave"})

    def test_rejects_new_header_without_matching_map_constant(self):
        with self.assertRaisesRegex(ValueError, "New map constants disagree"):
            self.audit(self.legacy | {0x4E18: "Johto_NewCave"})


class JohtoExpansion(unittest.TestCase):
    def test_complete_ordered_append_only_roster(self):
        self.assertEqual(len(content.MAPS), 27)
        self.assertEqual(len(set(content.MAPS)),27)
        self.assertEqual(content.FIRST_MAP,0x4E18)
        self.assertEqual(content.MAPS[:8],("DarkCave_NorthSide","DarkCave_SouthSide","MtMortar_1F_North",
                                          "MtMortar_2F","MtMortar_B1F","SlowpokeWell_B2F","UnionCave_B1F","UnionCave_B2F"))
        self.assertNotIn("MtSilverSummit",content.MAPS)
        self.assertNotIn("MtMortar_1F",content.MAPS)
        self.assertNotIn("GoldenrodCity",content.MAPS)
        self.assertTrue(all(content.map_id(n).startswith("MAP_JOHTO_") for n in content.MAPS))
        self.assertEqual(content.map_id("Route28_Link"),"MAP_KANTO_ROUTE28_LINK")

    def test_dungeon_wild_coverage_and_regional_species(self):
        self.assertEqual(set(content.WILD_MAPS),{n for n in content.MAPS if n.startswith(
            ("DarkCave","MtMortar","SlowpokeWell","UnionCave","MtSilver")) and n!="MtSilver_PokemonCenter"}
                         | {"RuinsOfAlph_B1F"})
        self.assertEqual(content.WILD["RuinsOfAlph_B1F"][2],("UNOWN",))
        self.assertTrue({"SLOWPOKE","SLOWBRO","ZUBAT","GOLBAT"}<=set(content.WILD["SlowpokeWell"][2]))
        self.assertTrue({"DUNSPARCE","WOBBUFFET","TEDDIURSA","GLIGAR"}<=set(content.WILD["DarkCave"][2]))

    def test_wild_labels_use_the_native_time_of_day_grouping_suffix(self):
        with tempfile.TemporaryDirectory() as work:
            tree=Path(work)
            path=tree/"src/data/wild_encounters.json";path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"wild_encounter_groups":[{"encounters":[]}]}))
            content.install_wild(tree)
            rows=json.loads(path.read_text())["wild_encounter_groups"][0]["encounters"]
            self.assertEqual(len(rows),4*len(content.WILD_MAPS))
            for name in content.WILD_MAPS:
                tables=[r for r in rows if r["map"]==content.map_id(name)]
                self.assertEqual([r["base_label"].rsplit("_",1)[-1] for r in tables],
                                 ["Morning","Day","Evening","Night"])
                self.assertTrue(all(len(r["land_mons"]["mons"])==12 for r in tables))

    def test_kiyo_and_route_slots_are_decoupled_from_release_trainers(self):
        self.assertEqual((content.TRAINER_FIRST,content.TRAINER_LAST,content.TRAINER_SAVE_FIRST),(2981,2988,960))
        self.assertEqual(content.TRAINERS[0][0],"Kiyo")
        self.assertEqual(content.TRAINERS[0][-1],("Hitmonlee","Hitmonchan"))
        self.assertTrue(set(range(900,948)).isdisjoint(range(content.TRAINER_SAVE_FIRST,content.TRAINER_SAVE_FIRST+len(content.TRAINERS))))

    def test_lapras_model_b_floor_cap_and_respawn_flags(self):
        enc=content.LAPRAS
        self.assertEqual((enc.position,enc.graphics,enc.tier,enc.script),((15,38),"SPECIES(LAPRAS)",(25,0,65),"HorizonM92_Lapras"))
        self.assertEqual([verify.expect_level(enc.tier,t) for t in (5,40,78)],[25,40,65])
        self.assertEqual((enc.receipt,enc.hide),(0x21,0xD))
        self.assertNotIn(enc.hide,content.FLAG_SLOTS)
        self.assertEqual(len(content.FLAG_SLOTS),len(set(content.FLAG_SLOTS)))
        self.assertTrue(all(0x20<=f<0x500 for f in content.FLAG_SLOTS))

    def test_rock_removal_uses_distinct_existing_native_flag_bits(self):
        self.assertEqual(len(content.ROCK_FLAGS),11)
        self.assertEqual(len(set(content.ROCK_FLAGS)),11)
        self.assertTrue(set(content.ROCK_FLAGS).isdisjoint(content.FLAG_SLOTS))
        self.assertTrue(all(0x20<=f<0x920 for f in content.ROCK_FLAGS))
        self.assertNotIn(0x91F,content.ROCK_FLAGS)  # Native DAILY_FLAGS_START boundary.

    def test_exact_whole_rom_totals_require_declared_expansion(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
        from gba_m5_verify import linked_world_totals
        expansion = dict(map_count=27, maps={content.map_id(n):content.FIRST_MAP+i for i,n in enumerate(content.MAPS)})
        self.assertEqual(linked_world_totals({}), (1229,3480))
        self.assertEqual(linked_world_totals({"title":{}}), (1229,3481))
        for key in ("johto_m92", "johto_m92_expansion"):
            self.assertEqual(linked_world_totals({key:expansion}), (1256,3581))
            with self.assertRaisesRegex(ValueError, "exact 27 append-only maps"):
                linked_world_totals({key:dict(expansion, map_count=26)})
            with self.assertRaisesRegex(ValueError, "exact 27 append-only maps"):
                linked_world_totals({key:dict(expansion, maps={})})

    def test_native_gift_receipt_follows_success_and_full_pc_can_retry(self):
        script=content.gift_script("Kiyo","FLAG_RECEIPT")
        self.assertIn("givemon SPECIES_TYROGUE, 10, ITEM_NONE",script)
        self.assertLess(script.index("MON_CANT_GIVE, Kiyo_Full"),script.index("setflag FLAG_RECEIPT"))
        self.assertNotIn("setflag",script.split("Kiyo_Full:")[1])
        self.assertIn("goto_if_defeated TRAINER_HORIZON_M92_KIYO",script)
        self.assertLess(script.index("goto_if_set FLAG_RECEIPT"),script.index("givemon"))
        item=content.gift_script("Rock","FLAG_RECEIPT","KINGS_ROCK")
        self.assertIn("giveitem ITEM_KINGS_ROCK",item)
        self.assertLess(item.index("VAR_RESULT, FALSE, Rock_Full"),item.index("setflag FLAG_RECEIPT"))

    def test_flag_allocation_rejects_named_raw_and_hidden_item_collisions(self):
        with tempfile.TemporaryDirectory() as work:
            tree=Path(work)
            flags=tree/"include/constants/flags.h";flags.parent.mkdir(parents=True)
            baseline="#define FLAG_UNUSED_0x021 0x21\n#define FLAG_TEMP_D 0xD\n"
            flags.write_text(baseline+"#define FLAG_ALIAS (0x20 + 1)\n")
            with self.assertRaisesRegex(ValueError,"conflicting owners"):
                content.register_flags(tree,(0x21,0xD))
            flags.write_text(baseline)
            path=tree/"data/maps/Other/map.json";path.parent.mkdir(parents=True)
            for value in ('{"flag": "FLAG_UNUSED_0x021"}', '{"type":"hidden_item", "flag":"33"}'):
                path.write_text(value)
                with self.assertRaisesRegex(ValueError,"already referenced"):
                    content.register_flags(tree,(0x21,0xD))
            path.unlink()
            content.register_flags(tree,(0x21,0xD))
            self.assertIn("#ifdef HORIZON_M5_WORLD\n#define FLAG_HORIZON_M92_021 0x21",flags.read_text())

    def test_flag_allocation_rejects_an_unused_named_save_boundary(self):
        with tempfile.TemporaryDirectory() as work:
            tree=Path(work)
            path=tree/"include/constants/flags.h";path.parent.mkdir(parents=True)
            path.write_text("#define FLAG_UNUSED_0x91F 0x91F\n#define DAILY_FLAGS_START (FLAG_UNUSED_0x91F + 1)\n")
            with self.assertRaisesRegex(ValueError,"structural boundary"):
                content.register_flags(tree,(0x91F,))

    def test_directed_surf_requires_elevation_three_shore(self):
        terrain=SimpleNamespace(tiles={(0,0):(0x3000,0),(1,0):(0x1000,0x15),(2,0):(0x3000,0)},warp_points=set())
        self.assertNotIn((2,0),TravelGraph(terrain,set(),False).reached((0,0)))
        self.assertIn((2,0),TravelGraph(terrain,set(),True).reached((0,0)))
        terrain.tiles[0,0]=(0x4000,0)
        self.assertNotIn((2,0),TravelGraph(terrain,set(),True).reached((0,0)))

    def test_rock_climb_and_occupied_corridor_do_not_silently_pass(self):
        terrain=SimpleNamespace(tiles={(0,0):(0x3000,0),(1,0):(0x3400,0xEF),(2,0):(0x3000,0)},warp_points=set())
        self.assertNotIn((2,0),TravelGraph(terrain,set(),False).reached((0,0)))
        self.assertIn((2,0),TravelGraph(terrain,set(),True).reached((0,0)))
        self.assertNotIn((2,0),TravelGraph(terrain,{(1,0)},True).reached((0,0)))

    def test_m92_phase_keeps_compatibility_and_m91_modes(self):
        self.assertEqual(set(verify.PHASES), {"m91", "m92-compat", "m92", "m93", "m94a", "m94b", "m95", "m96"})
        self.assertEqual(verify.OUTPUTS["m92"].name,"m9_2")

    def test_strength_solver_requires_a_legal_reachable_sideways_push(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
        from gba_m92_verify import directed_map
        cells=[0x3400]*25
        for x,y in ((1,1),(2,1),(3,1),(1,2),(2,2),(3,2)):
            cells[y*5+x]=0x3000
        for x,y in ((2,3),(2,4)):
            cells[y*5+x]=0x1001
        grid=(5,5,cells,(0,0x15),(),512)
        self.assertNotIn((2,4),directed_map(grid,[(1,1)],{1:{(2,2)}})[True,0])
        self.assertIn((2,4),directed_map(grid,[(1,1)],{1:{(2,2)}},boulders={1})[True,0])
        cells[2*5+1]=cells[2*5+3]=0x3400
        self.assertNotIn((2,4),directed_map(grid,[(1,1)],{1:{(2,2)}},boulders={1})[True,0])

    def test_native_sideways_stairs_guard_edges_and_use_diagonal_landing(self):
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
        from gba_m92_verify import DungeonGraph
        terrain=SimpleNamespace(tiles={(x,y):(0x3000,0) for y in range(3) for x in range(3)},warp_points=set())
        terrain.tiles[1,1]=(0x3000,0x4D)
        graph=DungeonGraph(terrain,set(),True)
        self.assertNotIn((1,1),graph.outgoing[0,1])
        self.assertIn((2,2),graph.outgoing[1,1])
        self.assertEqual(graph.controls[(1,1),(2,2)],(1,0))
        self.assertNotIn((2,1),graph.outgoing[1,1])
        self.assertIn((1,0),graph.outgoing[2,1])
        self.assertEqual(graph.controls[(2,1),(1,0)],(-1,0))
        terrain.tiles[1,1]=(0x3000,0x49)
        graph=DungeonGraph(terrain,set(),True)
        self.assertIn((1,0),graph.outgoing[2,1])
        self.assertEqual(graph.controls[(2,1),(1,0)],(-1,0))


if __name__ == "__main__":
    unittest.main()
