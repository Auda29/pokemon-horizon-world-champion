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
            ("Johto", "VioletCity_Gym", "JOHTO_GYM"),
            ("Johto", "Route32_PokemonCenter_2F", "POKE_CENTER"),
            ("Johto", "MtSilver_PokemonCenter", "POKE_CENTER"),
            ("Johto", "IndigoPlateau_PokemonCenter_1F", "POKEMON_LEAGUE"),
            ("Johto", "CianwoodCity_Mart", "CIANWOOD"),
            ("Johto", "MahoganyTown_Mart", "CHERRYGROVE"),
            ("Johto", "NationalPark_East_Gatehouse", "ROUTE34"),
            ("Johto", "VioletCity_West_Gatehouse", "ROUTE34"),
            ("Johto", "VictoryRoad_Gatehouse", "ROUTE26"),
            ("Johto", "RuinsOfAlph_Outside", "UNION_CAVE"),
            ("Johto", "RuinsOfAlph_B1F", "RUINS_OF_ALPH"),
            ("Johto", "OlivineHarbor", "VIOLET"),
            ("Johto", "GoldenrodCity_DepartmentStore_B1F", "GOLDENROD"),
            ("Johto", "SSAqua_RoomNE", "SS_AQUA"),
            ("Sinnoh", "HEARTHOME_CITY_GYM_LEADER_ROOM", "SINNOH_GYM"),
            ("Sinnoh", "POKEMON_LEAGUE_NORTH_POKECENTER_2F", "POKECENTER"),
            ("Sinnoh", "FightArea_Mart", "SINNOH_MART"),
            ("Sinnoh", "VEILSTONE_STORE_ELEVATOR", "SINNOH_MART"),
            ("Sinnoh", "ROUTE_209_LOST_TOWER_5F", "ETERNA_FOREST"),
            ("Sinnoh", "ROUTE_218_GATE_TO_JUBILIFE_CITY", "ROUTE203"),
            ("Sinnoh", "ROUTE_218_GATE_TO_CANALAVE_CITY", "ROUTE203"),
            ("Sinnoh", "ROUTE_221_HOUSE", "ROUTE206"),
            ("Sinnoh", "VEILSTONE_CITY_GALACTIC_WAREHOUSE", "VEILSTONE"),
            ("Sinnoh", "FlowerParadise", "FLOAROMA"),
            ("Sinnoh", "HallOfOrigin", "HALL_OF_ORIGIN"),
            ("Sinnoh", "NewmoonIsland_Forest", "OLD_CHATEAU"),
            ("Sinnoh", "ManiacTunnel", "ETERNA_FOREST"),
            ("Sinnoh", "CanalaveCity_HarborInn", "OLD_CHATEAU"),
        ):
            with self.subTest(name=name):
                self.assertEqual(bgm.track_for(region, name), "MUS_HORIZON_" + track)

    def test_landmark_day_night_pairs_and_intentional_silence(self):
        for region, name, day, night in (
            ("Johto", "GoldenrodCity_DepartmentStore_B1F", 614, None),
            ("Johto", "MtSilver_Outside", 661, None),
            ("Johto", "MtSilverSummit", 0xFFFF, None),
            ("Sinnoh", "VEILSTONE_CITY_GALACTIC_WAREHOUSE", 689, 758),
            ("Sinnoh", "ManiacTunnel", 693, None),
            ("Sinnoh", "SurvivalArea_Battleground", 737, 738),
            ("Sinnoh", "FOREIGN_BUILDING", 0xFFFF, None),
            ("Sinnoh", "FlowerParadise", 686, 742),
        ):
            with self.subTest(name=name):
                cue = bgm.track_for(region, name)
                self.assertEqual((bgm.SONGS | {"MUS_NONE": 0xFFFF})[cue], day)
                self.assertEqual(bgm.SONGS.get(cue + "_NIGHT"), night)

    def test_area_families_use_only_regional_music(self):
        for region in ("Johto", "Sinnoh"):
            for theme, areas in (bgm.JOHTO if region == "Johto" else bgm.SINNOH).items():
                for area in areas.split():
                    with self.subTest(region=region, area=area):
                        song = bgm.track_for(region, area + "_Annex")
                        self.assertEqual(song, "MUS_HORIZON_" + theme.upper())
                        self.assertIn(song, bgm.SONGS)
        for region, routes in (("Johto", range(26, 47)), ("Sinnoh", range(201, 231))):
            for route in routes:
                song = bgm.track_for(region, f"Route{route}")
                self.assertIn(song, bgm.SONGS)
                self.assertEqual(song+"_NIGHT" in bgm.SONGS, region == "Sinnoh")
        for area, theme in (("POKEMON_LEAGUE", "LEAGUE_OUTSIDE"), ("ROUTE_211_WEST", "ROUTE205"),
                            ("ROUTE_211_EAST", "ROUTE210"), ("MT_CORONET_2F", "CAVE"),
                            ("MT_CORONET_5F", "MT_CORONET"), ("IRON_ISLAND", "ROUTE203")):
            self.assertEqual(bgm.track_for("Sinnoh", area), "MUS_HORIZON_" + theme)

    def test_staging_changes_music_only(self):
        rows = {
            "Johto_Route29": ("MAP_JOHTO_ROUTE29", "MUS_HORIZON_ROUTE29", 616),
            "Sinnoh_Route224": ("MAP_SINNOH_ROUTE224", "MUS_HORIZON_ROUTE210", 704),
            "Kanto_Route28_Link": ("MAP_KANTO_ROUTE28_LINK", "MUS_HORIZON_ROUTE26", 644),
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
            definitions = "".join(f"#define {track} {number}\n" for _, track, number in rows.values())
            (constants/"songs.h").write_text(definitions + "#define MUS_HORIZON_ROUTE210_NIGHT 750\n")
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
                expected = originals[name] | {"music": track}
                if name.startswith("Sinnoh"):
                    expected["night_music"] = track + "_NIGHT"
                self.assertEqual(value, expected)
            self.assertEqual(report["Sinnoh"]["tracks"], {"MUS_HORIZON_ROUTE210": 1})
            self.assertEqual(report["Sinnoh"]["maps"]["Sinnoh_Route224"]["night_song_id"], 750)
            (constants/"songs.h").write_text(definitions + "#define MUS_HORIZON_ROUTE210_NIGHT 704\n")
            with patch.dict(bgm.REGIONAL_TOTALS, {"Johto": 1, "Sinnoh": 1}):
                self.assertRaisesRegex(ValueError, "ROUTE210_NIGHT", bgm.install, tree)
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
