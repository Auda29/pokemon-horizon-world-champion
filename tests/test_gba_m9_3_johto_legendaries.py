"""M9.3 staging contracts that run without private assets or mGBA."""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from tools import gba_m9_verify as verify
from tools.ds_to_gba import johto_m93_legendaries as content


class BeastArc(unittest.TestCase):
    def test_existing_map_roster_and_model_b_tiers(self):
        self.assertEqual([(enc.species, enc.header) for enc in content.ENCOUNTERS], [
            ("SUICUNE", "Johto_CianwoodCity"), ("RAIKOU", "Johto_Route42"), ("ENTEI", "Johto_Route37"),
        ])
        self.assertEqual(content.AWAKENING, "HORIZON_M4_FLAG_BEASTS")
        self.assertEqual(len({enc.position for enc in content.ENCOUNTERS} | {content.GUIDE_POSITION}), 4)
        for enc in content.ENCOUNTERS:
            with self.subTest(beast=enc.name):
                self.assertEqual(enc.graphics, f"SPECIES({enc.species})")
                self.assertEqual(enc.tier, (28, 5, 50))
                self.assertEqual([verify.expect_level(enc.tier, t) for t in (17, 37, 46, 78)], [28, 42, 50, 50])
                self.assertIn("returning", enc.withdrawal)

    def test_receipt_and_visibility_slots_are_distinct(self):
        flags = [content.GUIDE_FLAG]
        for enc in content.ENCOUNTERS:
            flags.extend((enc.receipt, enc.hide))
            self.assertGreaterEqual(enc.receipt, 0x20)
            self.assertLess(enc.receipt, 0x920)
            self.assertNotEqual(enc.permanent_flag, enc.object_flag)
        self.assertEqual(len(flags), len(set(flags)))
        self.assertIn("Cianwood", content.TRACKS)
        self.assertIn("Route 42", content.TRACKS)
        self.assertIn("Route 37", content.TRACKS)

    def test_transition_appends_to_legacy_table_and_preserves_legacy_script(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "scripts.inc"
            original = "\tsetflag FLAG_VISITED_JOHTO_CIANWOOD_CITY\n\tend\n"
            path.write_text("Room_MapScripts::\n\tmap_script MAP_SCRIPT_ON_TRANSITION, MarkVisited\n"
                            "\tmap_script MAP_SCRIPT_ON_RESUME, Resume\n\t.byte 0\n\nMarkVisited:\n" + original)
            content.add_transition(path, "Room", ("ShowBeast", "ShowGuide"))
            result = path.read_text()
            self.assertIn("\tmap_script MAP_SCRIPT_ON_TRANSITION, Room_M93Transition\n", result)
            self.assertIn("\tmap_script MAP_SCRIPT_ON_RESUME, Resume\n\tmap_script MAP_SCRIPT_ON_LOAD, Room_M93Load\n\t.byte 0", result)
            self.assertIn("Room_M93Load::\n\tcall ShowBeast\n\tcall ShowGuide\n\tend", result)
            self.assertIn("MarkVisited:\n" + original, result)
            self.assertTrue(result.endswith("Room_M93Transition::\n\tcall ShowBeast\n\tcall ShowGuide\n\tgoto MarkVisited\n"))

    def test_continue_load_hook_preserves_existing_load_script(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "scripts.inc"
            path.write_text("Room_MapScripts::\n\tmap_script MAP_SCRIPT_ON_LOAD, Load\n\t.byte 0\n\nLoad::\n\tend\n")
            content.add_transition(path, "Room", ("ShowBeast",))
            result = path.read_text()
            self.assertIn("map_script MAP_SCRIPT_ON_LOAD, Room_M93Load", result)
            self.assertIn("Room_M93Load::\n\tcall ShowBeast\n\tgoto Load", result)
            self.assertIn("Load::\n\tend", result)

    def test_flag_allocation_rejects_an_engine_config_reference(self):
        with TemporaryDirectory() as work:
            tree = Path(work)
            flags = tree / "include/constants/flags.h"
            flags.parent.mkdir(parents=True)
            flags.write_text("#define FLAG_UNUSED_0x264 0x264\n")
            config = tree / "include/config/item.h"
            config.parent.mkdir()
            config.write_text("#define I_EXP_SHARE_FLAG FLAG_UNUSED_0x264 // Native configuration\n")
            with self.assertRaisesRegex(ValueError, "already referenced by item.h"):
                content.register_flags(tree, (0x264,), names={0x264: "FLAG_TEST"}, milestone="M9.3")

    def test_transition_on_map_without_hooks_ends_natively(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "scripts.inc"
            path.write_text("Room_MapScripts::\n\t.byte 0\n")
            content.add_transition(path, "Room", ("ShowBeast",))
            self.assertEqual(path.read_text(), "Room_MapScripts::\n\tmap_script MAP_SCRIPT_ON_TRANSITION, Room_M93Transition\n"
                             "\tmap_script MAP_SCRIPT_ON_LOAD, Room_M93Load\n\t.byte 0\n\nRoom_M93Load::\n\tcall ShowBeast\n\tend\n\nRoom_M93Transition::\n\tcall ShowBeast\n\tend\n")

    def test_m93_phase_keeps_existing_verifiers(self):
        self.assertEqual(verify.OUTPUTS["m93"].name, "m9_3")
        self.assertIs(verify.PHASES["m91"], verify.verify_m91)
        self.assertIs(verify.PHASES["m92"], verify.verify_m92)


class TowerAndIslands(unittest.TestCase):
    def test_exact_append_only_roster_after_m92(self):
        from tools.ds_to_gba import johto_m92_expansion as m92
        self.assertEqual(content.FIRST_MAP, m92.FIRST_MAP+len(m92.MAPS))
        self.assertEqual(content.FIRST_MAP, 0x4E33)
        self.assertEqual(len(content.MAPS), 19)
        self.assertEqual(len(set(content.MAPS)), 19)
        self.assertEqual(content.MAPS[:2], ("EcruteakCity_SageOffice2", "BellchimeTrail"))
        self.assertEqual(content.MAPS[2:11], tuple(f"TinTower_{i}F" for i in range(1,10)))
        self.assertEqual(content.MAPS[11], "TinTower_RoofDay")
        self.assertEqual(content.MAPS[-1], "WhirlIslands_LugiaChamber")

    def test_box_species_model_b_and_independent_receipts(self):
        self.assertEqual([e.species for e in content.BOX_ENCOUNTERS], ["HO_OH", "LUGIA"])
        all_flags = [content.GUIDE_FLAG, *content.WINGS.values(), *(n for _,_,_,n in content.PICKUPS)]
        for e in (*content.ENCOUNTERS,*content.BOX_ENCOUNTERS):
            all_flags.extend((e.receipt,e.hide))
        self.assertEqual(len(all_flags),len(set(all_flags)))
        for e, tier, levels in zip(content.BOX_ENCOUNTERS, ((45,6,80), (45,5,70)),
                                   ([45,80,80], [45,70,70]), strict=True):
            self.assertEqual(e.tier, tier)
            self.assertEqual([verify.expect_level(e.tier,t) for t in (17,78,100)], levels)
            self.assertIn("Return",e.withdrawal)
        self.assertEqual(content.BOX_GATE,"HORIZON_M4_FLAG_ROCKET_CLIMAX")

    def test_all_dungeon_wild_tables_and_surf_roster(self):
        with TemporaryDirectory() as work:
            path=Path(work)/"src/data/wild_encounters.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({"wild_encounter_groups":[{"encounters":[]}]}))
            content.install_wild(Path(work))
            rows=json.loads(path.read_text())["wild_encounter_groups"][0]["encounters"]
            self.assertEqual(len(rows),4*16)
            for name in content.WILD_MAPS:
                tables=[r for r in rows if r["map"]==content.map_id(name)]
                self.assertEqual([r["base_label"].rsplit("_",1)[-1] for r in tables],["Morning","Day","Evening","Night"])
                self.assertTrue(all(len(r["land_mons"]["mons"])==12 for r in tables))
                if name.startswith("Whirl"):
                    self.assertTrue(all(len(r["water_mons"]["mons"])==5 for r in tables))
                    self.assertEqual({m["species"] for m in tables[0]["water_mons"]["mons"]},
                                     {"SPECIES_"+n for n in ("HORSEA","SEADRA","TENTACOOL","TENTACRUEL","SEEL")})

    def test_chart_registers_canonical_section_coordinates_and_region(self):
        with TemporaryDirectory() as work:
            tree=Path(work)
            files={"src/data/region_map/region_map_sections.json":json.dumps({"map_sections":[]}),
                   "include/regions.h":"    switch (sectionId)\n    {\n    }",
                   "src/region_map.c":"    if (mapSecId == MAPSEC_JOHTO_MT_SILVER) return REGION_MAP_JOHTO;"}
            for n,body in files.items():
                p=tree/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(body)
            content.install_chart(tree)
            sections=json.loads((tree/"src/data/region_map/region_map_sections.json").read_text())["map_sections"]
            self.assertEqual(len(sections),3)
            for row in sections:
                self.assertGreater(row["x"],0);self.assertGreater(row["y"],0)
                self.assertEqual(row["region"],"REGION_JOHTO")
                self.assertIn(f"if (mapSecId == {row['id']}) return REGION_MAP_JOHTO;",(tree/"src/region_map.c").read_text())
                self.assertIn(f"case {row['id']}: return REGION_JOHTO;",(tree/"include/regions.h").read_text())
            self.assertEqual([(r["x"], r["y"]) for r in sections], [(10, 1), (11, 1), (6, 11)])

    def test_exact_world_counts_accept_each_milestone_and_reject_partial_suffix(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
        from tools.ds_to_gba import johto_m92_expansion as m92
        from gba_m5_verify import linked_roster_totals, linked_world_totals
        old={m92.map_id(n):m92.FIRST_MAP+i for i,n in enumerate(m92.MAPS)}
        new={content.map_id(n):content.FIRST_MAP+i for i,n in enumerate(content.MAPS)}
        self.assertEqual(linked_world_totals({}),(1229,3480))
        self.assertEqual(linked_world_totals({"title":{}}),(1229,3481))
        self.assertEqual(linked_world_totals({"kanto_living":{}}),(1229,3481))
        self.assertEqual(linked_roster_totals({}),(1229,3481))
        self.assertEqual(linked_roster_totals(old),(1256,3581))
        self.assertEqual(linked_roster_totals(old|new),(1275,3665))
        with self.assertRaisesRegex(ValueError,"Incomplete or moved"):
            linked_roster_totals(old|{next(iter(new)):content.FIRST_MAP})
        world={"johto_m92":dict(map_count=27,maps=old),"johto_m93":dict(map_count=19,maps=new,warp_count=84)}
        self.assertEqual(linked_world_totals(world),(1275,3665))
        with self.assertRaisesRegex(ValueError,"exact 19"):
            linked_world_totals(world|{"johto_m93":dict(map_count=19,maps=new,warp_count=83)})

    def test_three_arg_warp_audit_and_elf_roster_cover_published_releases(self):
        import json, sys
        root = Path(__file__).resolve().parents[1]
        rosters_path = root / ".local/artifacts/m9_3/milestone-rosters.json"
        if not rosters_path.is_file():
            self.skipTest("local published release bundles not staged")
        sys.path.insert(0, str(root / "tools"))
        from gba_m5_verify import linked_roster_totals, verify_gold_master_warp_collision
        from gba_m56_playtest import _elf_symbols, parse_all_elf_map_symbols
        expected = {"v1.0.0": (1229, 3480), "v1.1.0": (1229, 3481), "M9.2": (1256, 3581), "M9.3": (1275, 3665)}
        rosters = json.loads(rosters_path.read_text())
        for label, want in expected.items():
            bundle = Path(rosters[label]["bundle"])
            rom = bundle / "pokeemerald-release.gba"
            elf_path = bundle / "pokeemerald-release.elf"
            if not (rom.is_file() and elf_path.is_file()):
                continue
            elf = elf_path.read_bytes()
            self.assertEqual(linked_roster_totals(parse_all_elf_map_symbols(elf), elf), want, label)
            map_groups = next(addr for name, addr, *_ in _elf_symbols(elf) if name == "gMapGroups")
            checks = verify_gold_master_warp_collision(rom, elf, map_groups)
            self.assertEqual((checks[0]["maps"], checks[0]["warp_records"], checks[0]["solid_warps"]), (*want, 0), label)


if __name__ == "__main__":
    unittest.main()
