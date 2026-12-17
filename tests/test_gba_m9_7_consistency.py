"""Asset-free M5 tests for the linked-world audit and M9.7 staging rules."""

import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools import gba_gen_trainers as trainers
from tools.ds_to_gba import kanto_story, kanto_story_m5, regional_dialogue_m5 as dialogue
from tools.ds_to_gba import regional_services_m5 as services, story_statics_m5 as statics
from tools.ds_to_gba import world_consistency_m5 as staging

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
try:
    import gba_m97_verify as verify
finally:
    sys.path.pop(0)


class Consistency(unittest.TestCase):
    def test_rematch_follows_reward_before_completed_quest_or_badge_dialogue(self):
        reward = "\tgoto_if_unset FLAG_RECEIVED_TM_SHOCK_WAVE, GiveShockWave\n"
        completed = "\tgoto_if_eq VAR_NEW_MAUVILLE_STATE, 2, CompletedNewMauville\n"
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            for gym in services.GYMS:
                path = tree / "data/maps" / gym / "scripts.inc"
                path.parent.mkdir(parents=True)
                target = gym + "_EventScript_NormanRematch" if gym == "PetalburgCity_Gym" else gym + "Rematch"
                roll = (f"\tcase 8, {target}\n" if gym == "PetalburgCity_Gym" else
                        f"\tspecialvar VAR_RESULT, ShouldTryRematchBattle\n\tgoto_if_eq VAR_RESULT, TRUE, {target}\n")
                after = completed if gym == "MauvilleCity_Gym" else "\tgoto_if_unset FLAG_BADGE06_GET, Hint\n"
                path.write_text(roll + reward + after + f"\tend\n{target}::\n"
                                f"\ttrainerbattle_rematch_double TRAINER, Intro, Lose, {target}NeedTwoMons\n")
            services.rematches(tree)
            self.assertEqual(len(services.GYMS), 8)
            for gym in services.GYMS:
                with self.subTest(gym=gym):
                    script = (tree / "data/maps" / gym / "scripts.inc").read_text()
                    target = gym + "_EventScript_NormanRematch" if gym == "PetalburgCity_Gym" else gym + "Rematch"
                    after = completed if gym == "MauvilleCity_Gym" else "\tgoto_if_unset FLAG_BADGE06_GET, Hint\n"
                    retry = gym + "_HorizonRetryTM"
                    self.assertIn(reward.replace("GiveShockWave", retry)
                                  + "\tmsgbox HorizonM5_RematchPrompt, MSGBOX_YESNO\n"
                                  + f"\tgoto_if_eq VAR_RESULT, YES, {target}\n\t.else\n" + reward + "\t.endif\n" + after, script)
                    self.assertIn(f"{retry}::\n\tmsgbox HorizonM5_RetryTM, MSGBOX_DEFAULT\n\tgoto GiveShockWave", script)
                    self.assertIn(f"{target}::\n\t.ifdef HorizonM5Enabled\n\tspecial HasEnoughMonsForDoubleBattle\n"
                                  f"\tgoto_if_eq VAR_RESULT, PLAYER_HAS_TWO_USABLE_MONS, {target}Ready\n"
                                  f"\tmsgbox {target}NeedTwoMons, MSGBOX_DEFAULT\n\trelease\n\tend\n", script)
                    if gym == "PetalburgCity_Gym":
                        self.assertIn("\tcase 8, PetalburgCity_Gym_EventScript_NormanPostBattle\n", script)

    def test_kanto_duplicate_gifts_choose_offer_before_delivery_and_mark_only_success(self):
        with patch.object(kanto_story, "register", return_value=({}, {})):
            campaign = kanto_story.Campaign(None, {}, [])
        for gift, action, *_ in kanto_story.GIFTS:
            campaign.gift(gift, action)
        staged = kanto_story_m5.Campaign("\n".join(campaign.scripts))
        kanto_story_m5.rewards(staged)
        self.assertEqual(len(dialogue.KANTO_CANDY), 7)
        for gift, action, *_ in kanto_story.GIFTS:
            with self.subTest(gift=gift):
                body = staged.blocks[gift + "Gift"]
                self.assertEqual(body.count("HorizonKanto_Gift"), 1)
                self.assertNotIn("VAR_TEMP_F", body)
                self.assertIn("Rare Candy", dialogue.KANTO_CANDY[gift])
                self.assertIn(f"\tgoto_if_eq VAR_0x8000, ITEM_RARE_CANDY, HorizonKanto_{gift}Candy\n"
                              f"\tmsgbox HorizonKanto_Text_{gift}, MSGBOX_DEFAULT\n"
                              f"\tgoto HorizonKanto_{gift}Deliver\nHorizonKanto_{gift}Candy:\n"
                              "\tcheckitemspace ITEM_RARE_CANDY, 1\n"
                              "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_BagFull\n"
                              f"\tmsgbox HorizonM97_{gift}CandyText, MSGBOX_DEFAULT\n"
                              f"HorizonKanto_{gift}Deliver:\n\tgiveitem VAR_0x8000\n"
                              "\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_BagFull\n"
                              f"\tsetvar VAR_0x8004, HORIZON_KANTO_GIFT_BASE + {min(action, 7)}\n"
                              "\tspecial HorizonKanto_SetStoryFlag\n", body)

    def test_ordinary_stock_is_cumulative_and_excludes_specialties(self):
        mart = services.mart()
        self.assertEqual(list(services.MART_TIERS), [5, 9, 13, 21, 29, 37])
        stock = []
        for target, count in zip(services.MART_TIERS, (5, 9, 11, 17, 23, 27)):
            stock.extend(services.MART_TIERS[target])
            self.assertEqual(len(set(stock)), count)
            self.assertEqual("LINKING_CORD" in stock, target >= 21)
            self.assertEqual("FULL_RESTORE" in stock, target >= 37)
            self.assertIn(f"HorizonM5_Stock{target}::\n\t.2byte " + ", ".join("ITEM_" + k for k in stock)
                          + "\n\tpokemartlistend", mart)
        self.assertFalse({"POKE_DOLL", "HEAL_POWDER", "RARE_CANDY"} & set(stock))
        self.assertLess(mart.index("goto_if_ge VAR_RESULT, 37"), mart.index("goto_if_ge VAR_RESULT, 9"))

    def test_service_dispatch_preserves_the_original_profile(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "scripts.inc"
            path.write_text("Clerk::\n\tend\n")
            services.dispatch(path, "Clerk", "\tgoto Shared\n")
            self.assertEqual(path.read_text(), "Clerk::\n\t.ifdef HorizonM5Enabled\n\tgoto Shared\n\t.endif\n\tend\n")
            with self.assertRaises(ValueError):
                services.dispatch(path, "Missing", "")

    def test_static_conversion_checks_counts_before_replacing(self):
        self.assertEqual(statics.GENERATOR_BITS, tuple(range(160, 166)))
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / "statics.inc"
            original = "\tsetwildbattle SPECIES_ELECTRODE, 23\n" * 6
            path.write_text(original)
            with self.assertRaises(ValueError):
                statics.scale(path, "ELECTRODE", 23, 30, 5)
            self.assertEqual(path.read_text(), original)
            statics.scale(path, "ELECTRODE", 23, 30, 6)
            self.assertEqual(path.read_text(), "\thorizon_prepare_story SPECIES_ELECTRODE, 30\n" * 6)

    def test_jasmine_binding_is_exclusive_within_m5(self):
        data = trainers.render(json.loads(trainers.SOURCE.read_text()))
        self.assertEqual(data, trainers.OUTPUT.read_text())
        self.assertIn("#if defined(TRAINER_JASMINE) && !defined(HORIZON_M5_WORLD)\n"
                      "    case TRAINER_JASMINE: return 74;", data)
        self.assertIn("#ifdef TRAINER_HORIZON_JASMINE\n    case TRAINER_HORIZON_JASMINE: return 74;", data)

    def test_full_camera_includes_row_89_and_both_column_limits(self):
        cells = [1] * (32 * 94)
        for y in (88, 89):
            for x in (9, 10, 17, 24, 25):
                cells[32*y+x] = 514
        target = 32, 94, cells, (), (), 512
        self.assertEqual(list(verify.visible_cells((32, 24), target, (0, -94), {(17, 0)})),
                         [(10, 89, 2), (17, 89, 2), (24, 89, 2)])
        self.assertFalse(list(verify.visible_cells((32, 24), target, (0, -94), {(17, 1)})))

    def test_camera_distinguishes_frlg_and_emerald_secondary_limits(self):
        target = 2, 1, (0x327F, 0x3280), (), (), 640
        self.assertEqual(list(verify.visible_cells((3, 5), target, (3, 1), {(2, 1)})), [(1, 0, 0)])

    def test_permanent_actor_closes_a_one_tile_corridor(self):
        grid = 4, 3, [0x400] * 4 + [0x3001] * 4 + [0x400] * 4
        for occupied, expected in (({(1, 1)}, False), ({(1, 0)}, True)):
            reached = set()
            verify.flood(grid, [(0, 1)], reached, occupied)
            self.assertEqual((3, 1) in reached, expected)
        self.assertEqual(len(verify.PASSAGES), 6)
        self.assertEqual(len(verify.PASSAGES["MAP_JOHTO_VICTORY_ROAD_GATEHOUSE"]), 6)

    def test_staged_seams_keep_elevation_and_collision_bits(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            layouts = []
            (tree/"data/layouts").mkdir(parents=True)
            for name in staging.SEAMS:
                room = tree/"data/maps"/name
                room.mkdir(parents=True)
                (room/"map.json").write_text(json.dumps({"layout": name}))
                layouts.append(dict(id=name, width=100, blockdata_filepath=name+".bin"))
                (tree/(name+".bin")).write_bytes(struct.pack("<H", 0x3E00)*10000)
            (tree/"data/layouts/layouts.json").write_text(json.dumps({"layouts": layouts}))
            staging.fix_seams(tree)
            changed = 0
            for name, changes in staging.SEAMS.items():
                values = struct.unpack("<10000H", (tree/(name+".bin")).read_bytes())
                changed += sum(value != 0x3E00 for value in values)
                for (x, y), tile in changes.items():
                    self.assertLess(tile, 512)
                    self.assertEqual(values[y*100+x], 0x3C00 | tile)
            self.assertEqual(changed, 14)
            self.assertEqual(staging.SEAMS["Sinnoh_ROUTE_222"][89, 23], 0x5E)

    def test_wild_tables_remove_dry_surf_and_preserve_unrelated_maps(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            path = tree/"src/data/wild_encounters.json"
            path.parent.mkdir(parents=True)
            original = {"map": "MAP_ROUTE104", "water_mons": {}, "base_label": "gRoute104"}
            rows = [{"map": name, "water_mons": {}, "base_label": "gM92Dry"} for name in staging.DRY]
            rows.extend([original, {"map": "MAP_ROUTE18", "base_label": "gKantosRoute18"},
                         {"map": "MAP_JOHTO_VICTORY_ROAD_2F", "base_label": "gVictory"},
                         {"map": "MAP_JOHTO_UNION_CAVE_B1F", "water_mons": {}, "base_label": "gM92Union"}])
            path.write_text(json.dumps({"wild_encounter_groups": [{"encounters": rows}]}))
            fishing = staging.install_wild(tree)
            rows = json.loads(path.read_text())["wild_encounter_groups"][0]["encounters"]
            self.assertIn(original, rows)
            self.assertEqual(set(fishing), staging.LAND.keys() | {
                "MAP_ROUTE18", "MAP_JOHTO_VICTORY_ROAD_2F", "MAP_JOHTO_UNION_CAVE_B1F"})
            self.assertEqual(len(staging.DRY), 6)
            for row in rows:
                if row["map"] in staging.DRY:
                    self.assertFalse({"water_mons", "fishing_mons"} & row.keys())
                if row["map"] in fishing:
                    rods = row["fishing_mons"]["mons"]
                    self.assertEqual([slot["min_level"] for slot in rods], [5]*2 + [10]*3 + [25]*5)
            route = [row for row in rows if row["map"] == "MAP_KANTO_ROUTE28_LINK"]
            self.assertEqual(len(route), 4)
            for table in route:
                self.assertEqual(len(table["land_mons"]["mons"]), 12)
                self.assertTrue(all((s["min_level"], s["max_level"]) == (40, 46)
                                    for s in table["land_mons"]["mons"]))

    def test_m5_gift_branches_check_delivery_before_advancing(self):
        patch = (ROOT/"patches/gba/11_world_championship_m5.patch").read_text()
        for item, occurrences in (("POWDER_JAR", 1), ("DEVON_SCOPE", 1), ("MAGMA_EMBLEM", 1), ("GO_GOGGLES", 2)):
            guard = f"\tgiveitem ITEM_{item}\n+\t.ifdef HorizonM5Enabled\n+\tgoto_if_eq VAR_RESULT, FALSE,"
            self.assertEqual(patch.count(guard), occurrences, item)

    def test_continue_and_battle_use_the_shared_career(self):
        patch = (ROOT/"patches/gba/11_world_championship_m5.patch").read_text()
        self.assertIn("ConvertIntToDecimalStringN(str, badgeCount, STR_CONV_MODE_LEFT_ALIGN, 2)", patch)
        self.assertIn("ConvertIntToDecimalStringN(string, HorizonSave_GetTotalBadges(), STR_CONV_MODE_LEFT_ALIGN, 2)", patch)
        self.assertIn("count = HorizonM5_BattleBadgeCount()", patch)
        self.assertIn("lastMonLevel = HorizonM5_TrainerAceLevel(", patch)
        self.assertIn("obedienceLevel = HorizonM5_ObedienceLevel()", patch)
        self.assertIn("specialvar VAR_RESULT, HorizonM5_HasHallOfFameRecords", patch)
        self.assertIn("gHasHallOfFameRecords = HorizonM5_HasHallOfFameRecords()", patch)
        self.assertIn("bool8 hasHall = HorizonM5_HasHallOfFameRecords()", patch)
        self.assertIn("return HorizonM5_GetCareerStars()", patch)
