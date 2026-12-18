"""M9.5 generation contracts, independent of Pillow and mGBA."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.ds_to_gba import hoenn_legendaries_m5 as legends, regional_bgm_m5 as bgm
from tools.gba_m9_verify import MON_TELEPORTED, PHASES, ROM_START, expect_level, linked_withdrawals, outcome_branch


class RegionalBgmTests(unittest.TestCase):
    def test_facilities_override_area_and_route_themes(self):
        for region, name, track in (
            ("Johto", "VioletCity_Gym", "MUS_RG_GYM"),
            ("Johto", "Route32_PokemonCenter_2F", "MUS_POKE_CENTER"),
            ("Johto", "MtSilver_PokemonCenter", "MUS_POKE_CENTER"),
            ("Johto", "IndigoPlateau_PokemonCenter_1F", "MUS_POKE_CENTER"),
            ("Sinnoh", "HEARTHOME_CITY_GYM_LEADER_ROOM", "MUS_GYM"),
            ("Sinnoh", "POKEMON_LEAGUE_NORTH_POKECENTER_2F", "MUS_RG_POKE_CENTER"),
            ("Sinnoh", "FightArea_Mart", "MUS_POKE_MART"),
            ("Sinnoh", "VEILSTONE_STORE_ELEVATOR", "MUS_POKE_MART"),
            ("Sinnoh", "ROUTE_209_LOST_TOWER_5F", "MUS_RG_POKE_TOWER"),
            ("Sinnoh", "ROUTE_218_GATE_TO_JUBILIFE_CITY", "MUS_ROUTE110"),
            ("Sinnoh", "ROUTE_218_GATE_TO_CANALAVE_CITY", "MUS_SLATEPORT"),
            ("Sinnoh", "ROUTE_221_HOUSE", "MUS_DEWFORD"),
            ("Sinnoh", "VEILSTONE_CITY_GALACTIC_WAREHOUSE", "MUS_RG_ROCKET_HIDEOUT"),
        ):
            with self.subTest(name=name):
                self.assertEqual(bgm.track_for(region, name), track)

    def test_area_families_use_varied_non_default_songs(self):
        johto = ("NewBarkTown", "GoldenrodCity", "OlivineHarbor", "BlackthornCity", "Route29", "Route40",
                 "Route26", "IlexForest", "DarkCave_NorthSide", "RuinsOfAlph_B1F", "SproutTower_2F",
                 "TinTower_RoofDay", "WhirlIslands_LugiaChamber", "RocketHQ_B1F", "IndigoPlateau_LanceRoom",
                 "MtSilver_2F")
        sinnoh = ("TwinleafTown", "FLOAROMA_TOWN", "JUBILIFE_CITY", "CANALAVE_CITY", "SNOWPOINT_CITY",
                  "ROUTE_202", "ROUTE_216", "ROUTE_220", "Route224", "ETERNA_FOREST", "OREBURGH_MINE_B1F",
                  "SNOWPOINT_TEMPLE_B4F", "OLD_CHATEAU_BACK_EAST_ROOM", "GALACTIC_HQ_HALL",
                  "VICTORY_ROAD_1F", "POKEMON_LEAGUE", "SPEAR_PILLAR", "DISTORTION_WORLD_1F")
        for region, names in (("Johto", johto), ("Sinnoh", sinnoh)):
            tracks = {bgm.track_for(region, name) for name in names}
            self.assertEqual(len(tracks), len(names))
            self.assertFalse(tracks & bgm.DEFAULTS)
            self.assertTrue(any(track.startswith("MUS_RG_") for track in tracks))

    def test_staging_changes_music_only(self):
        rows = {
            "Johto_Route29": ("MAP_JOHTO_ROUTE29", "MUS_HORIZON_ROUTE29", 616),
            "Sinnoh_Route224": ("MAP_SINNOH_ROUTE224", "MUS_RG_SEVII_ROUTE", 545),
            "Kanto_Route28_Link": ("MAP_KANTO_ROUTE28_LINK", "MUS_RG_ROUTE3", 505),
            "Kanto_SaffronCity_MagnetTrainStation_1F": (
                "MAP_KANTO_SAFFRON_CITY_MAGNET_TRAIN_STATION_1F", "MUS_RG_SILPH", 519),
            "Kanto_VermilionCity_HarborGate": ("MAP_KANTO_VERMILION_CITY_HARBOR_GATE", "MUS_RG_VERMILLION", 525),
            "Kanto_LavenderTown_RadioTower_1F": ("MAP_KANTO_LAVENDER_TOWN_RADIO_TOWER_1F", "MUS_RG_LAVENDER", 492),
        }
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            maps = tree / "data/maps"
            constants = tree / "include/constants"
            constants.mkdir(parents=True)
            (constants/"songs.h").write_text("".join(f"#define {track} {number}\n" for _, track, number in rows.values()))
            originals = {}
            for name, (map_id, _, _) in rows.items():
                target = maps / name / "map.json"
                target.parent.mkdir(parents=True)
                originals[name] = dict(id=map_id, music="MUS_ROUTE101", warp_events=[{"x": 1, "y": 2}])
                target.write_text(json.dumps(originals[name]))
            groups = maps/"map_groups.json"
            groups.write_text(json.dumps({"group_order": ["test"], "test": list(rows)}))
            with patch.dict(bgm.REGIONAL_TOTALS, {"Johto": 1, "Sinnoh": 1}):
                report = bgm.install(tree)
            for name, (_, track, _) in rows.items():
                value = json.loads((maps/name/"map.json").read_text())
                self.assertEqual(value, originals[name] | {"music": track})
            self.assertEqual(report["Sinnoh"]["tracks"], {"MUS_RG_SEVII_ROUTE": 1})
            for invalid in (558, 559, 609, 617, 641, 0x7FFF, 0xFFFF):
                (constants/"songs.h").write_text(f"#define MUS_HORIZON_ROUTE29 {invalid}\n")
                with patch.dict(bgm.REGIONAL_TOTALS, {"Johto": 1, "Sinnoh": 1}):
                    self.assertRaisesRegex(ValueError, "MUS_HORIZON_ROUTE29", bgm.install, tree)

    def test_unknown_maps_cannot_fall_back_to_generic_music(self):
        self.assertRaisesRegex(ValueError, "No Sinnoh BGM", bgm.track_for, "Sinnoh", "UNCLASSIFIED_ROOM")
        self.assertIn("m95", PHASES)


class HoennLegendaryTests(unittest.TestCase):
    def test_model_b_floors_and_upper_levels(self):
        expected = {
            "Rayquaza": (70, 84), "Kyogre": (70, 84), "Groudon": (70, 84),
            "Regirock": (40, 81), "Regice": (40, 81), "Registeel": (40, 81), "Lati": (50, 81),
        }
        self.assertEqual({e.native: (expect_level(e.tier, 5), expect_level(e.tier, 78)) for e in legends.ENCOUNTERS},
                         expected)
        self.assertEqual(tuple(expect_level(legends.GIRATINA_TIER, t) for t in (5, 78, 100)), (47, 84, 85))

    def test_battle_outcomes_and_native_side_effects(self):
        for enc in legends.ENCOUNTERS:
            with self.subTest(encounter=enc.native):
                script = legends.battle(enc)
                for outcome in ("WON", "RAN", "PLAYER_TELEPORTED", "MON_TELEPORTED"):
                    self.assertIn(f"B_OUTCOME_{outcome}, {enc.label}_Withdraw", script)
                self.assertEqual(script.count(f"setflag {enc.caught}"), 1)
                self.assertIn(f"B_OUTCOME_CAUGHT, {enc.label}_Caught", script)
                self.assertIn(f"{enc.label}_Caught::\n\tsetflag {enc.caught}", script)
                self.assertIn(f"{enc.label}_Withdraw::\n\tremoveobject VAR_LAST_TALKED", script)
                if enc.weather:
                    self.assertIn(f"setflag {enc.caught}\n\tsetvar VAR_SHOULD_END_ABNORMAL_WEATHER, 1", script)
                if enc.native == "Lati":
                    self.assertIn("copyvar VAR_0x8004, VAR_TEMP_4", script)
                    self.assertIn("HorizonM5_PrepareSouthernIslandBattle", script)

    def test_overlay_leaves_the_original_code_under_the_profile_guard(self):
        ray = legends.ENCOUNTERS[0]
        original = (f"{ray.script}::\n\tlockall\n\tplaymoncry SPECIES_RAYQUAZA, CRY_MODE_ENCOUNTER\n"
                    "\tsetwildbattle SPECIES_RAYQUAZA, 70\n\tend\n\nNextLabel::\n\tend\n")
        result = legends.overlay(ray, original)
        self.assertIn("\t.ifdef HorizonM5Enabled\n\tgoto HorizonM95_Rayquaza\n\t.else\n"
                      "\tsetwildbattle SPECIES_RAYQUAZA, 70\n\tend\n\t.endif", result)
        self.assertTrue(result.endswith("NextLabel::\n\tend\n"))
        self.assertRaisesRegex(ValueError, "battle anchor changed", legends.overlay, ray, result.replace("70", "71"))

    def test_linked_scripts_withdraw_for_monster_teleport(self):
        import os
        import sys

        bundle = os.environ.get("HORIZON_M95_BUNDLE")
        if not bundle:
            self.skipTest("HORIZON_M95_BUNDLE selects a linked M5 cartridge")
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        from gba_m5_verify import release
        from gba_m56_playtest import _elf_symbols

        rom, receipt = release(Path(bundle), "m5")
        data = rom.read_bytes()
        ids = {name: address for name, address, _, section in _elf_symbols(rom.with_suffix(".elf").read_bytes())
               if section}
        scripts = linked_withdrawals(receipt["conversion"]["m5_world"])
        self.assertGreater(len(scripts), len(legends.ENCOUNTERS) + 1)
        for start, end, withdraw in scripts:
            with self.subTest(script=start):
                code = data[ids[start] - ROM_START:ids[end] - ROM_START]
                self.assertIn(outcome_branch(ids, MON_TELEPORTED, withdraw), code)
