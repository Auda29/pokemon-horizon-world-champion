"""M5.8 dialogue contracts and an optional linked libmGBA regression."""

from importlib.util import find_spec
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.ds_to_gba import world_championship_m5 as world


ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT / "patches/gba/11_world_championship_m5.patch"
ENGINE = ROOT / "engine/gba"

# Latin glyph advances measured in the linked Phase 1 FONT_NORMAL table.
# Runtime verification also measures the linked release's own font.
WIDTHS = dict.fromkeys("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzé?…", 6)
WIDTHS.update(dict.fromkeys(" .',:", 3))
WIDTHS.update({"i": 4, "j": 5, "l": 4, "r": 5, "!": 4})


class HorizonPolishTests(unittest.TestCase):
    def assert_dialogue_fits(self, text):
        for line in re.split(r"\\[nlp]", text.rstrip("$")):
            with self.subTest(line=line):
                self.assertLessEqual(sum(WIDTHS[char] for char in line), 208)

    def test_villain_parties_have_native_classes_without_renaming_other_trainers(self):
        original_names = {
            "TRAINER_ARCHER": "Archer",
            "TRAINER_ARIANA": "Ariana",
            "TRAINER_PETREL": "Petrel",
            "TRAINER_PROTON": "Proton",
            "TRAINER_HORIZON_KANTO_MOON": "Proton",
            "TRAINER_HORIZON_KANTO_HIDEOUT": "Petrel",
            "TRAINER_HORIZON_KANTO_SILPH": "Ariana",
            "TRAINER_HORIZON_SINNOH_STORY_1936": "Galactic",
            "TRAINER_HORIZON_SINNOH_STORY_1945": "Galactic",
            "TRAINER_HORIZON_SINNOH_MARS_SPEAR": "Mars",
            "TRAINER_HORIZON_SINNOH_JUPITER_SPEAR": "Jupiter",
            "TRAINER_HORIZON_SINNOH_SATURN_HQ": "Saturn",
            "TRAINER_HORIZON_SINNOH_CYRUS_HQ": "Cyrus",
            "TRAINER_HORIZON_SINNOH_CYNTHIA": "Cynthia",
        }
        portraits = {symbol: world.REGIONAL_PORTRAITS[symbol] for symbol in original_names}
        with tempfile.TemporaryDirectory() as work:
            party = Path(work) / "trainers.party"
            party.write_text("".join(
                f"=== {symbol} ===\nName: {name}\nClass: Champion\nPic: Wallace\n\nRattata\nLevel: 5\n\n"
                for symbol, name in original_names.items()
            ))
            world.install_regional_portraits(party, portraits)
            for block in party.read_text().split("=== ")[1:]:
                symbol, _, body = block.partition(" ===\n")
                name = original_names[symbol]
                expected_class = {
                    "Galactic": "Galactic", "Cyrus": "Boss", "Cynthia": "Champion",
                    "Mars": "Commander", "Jupiter": "Commander", "Saturn": "Commander",
                }.get(name, "Executive")
                self.assertIn(f"Class: {expected_class}\n", body)
                self.assertIn(f"Name: {'Grunt' if name == 'Galactic' else name}\n", body)
                self.assertIn("Rattata\nLevel: 5\n", body)
                self.assertLessEqual(len(expected_class), 12)
        patch = PATCH.read_text()
        line = next(line for line in patch.splitlines() if "sText_SpearCommandersChallenge[] =" in line)
        text = line.split('"')[1].replace("{B_TRAINER1_NAME_WITH_CLASS}", "COMMANDER Mars")
        self.assert_dialogue_fits(text.replace("{B_TRAINER2_NAME_WITH_CLASS}", "COMMANDER Jupiter"))

    def test_distortion_overview_shares_the_realm_predicate(self):
        source = (ENGINE / "horizon_gba_m5.c").read_text()
        init = source.split("static void CB2_InitWorldMap(void)\n{", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("&& !HorizonSinnoh_IsDistortionRealm()", init)
        self.assertLess(init.index("CreateSprite(&sWorldMapCursorTemplate"), init.index("HorizonSinnoh_IsDistortionRealm"))
        self.assertIn("DrawWorldMapStatus();", init)

    def test_summit_restore_uses_the_saved_tile_and_m5_collision(self):
        source = (ENGINE / "horizon_gba_kanto_story.c").read_text()
        function = source.split("static void RestoreMtSilverPosition(void)", 1)[1].split("\n}\n", 1)[0]
        m5, m4 = function.split("#ifdef HORIZON_M5_WORLD", 1)[1].split("#else", 1)
        self.assertIn("!UNPACK_COLLISION(currentTile)", m5)
        self.assertIn("savedTile == currentTile", m5)
        self.assertIn("pos->y < HORIZON_KANTO_SILVER_CLIFF_Y && HorizonField_CanUseActionHere", m4)
        self.assertIn("RelocateColdContinuePlayer", m4.split("#endif", 1)[1])

    def test_badge_hint_requires_acquisition_and_names_all_supported_credentials(self):
        source = (ENGINE / "horizon_gba_field_actions.c").read_text()
        body = source.split("bool8 HorizonField_PrepareBadgeHint(u8 actionId)", 1)[1].split("\n}\n", 1)[0]
        self.assertIn("!HorizonSave_HasFieldAction(actionId) || HorizonField_CanUseActionHere(actionId)", body)
        self.assertIn("HorizonWorld_IsJohtoKantoBorder", body)
        self.assertIn("RISING_BADGE", body)
        self.assertIn("EARTH_BADGE", body)
        names = source.split("static const u8 *const sBadgeNames", 1)[1].split("\n};", 1)[0]
        regions = ("Johto", "Kanto", "Hoenn", "Sinnoh")
        groups = re.findall(r'\[HORIZON_REGION_\w+\]\s*=\s*\{([^}]+)\}', names)
        self.assertEqual(len(groups), len(regions))
        for region, group in zip(regions, groups, strict=True):
            badges = re.findall(r'COMPOUND_STRING\("([^"]+)"\)', group)
            self.assertEqual(len(badges), 8)
            for badge in badges:
                self.assert_dialogue_fits(f"You need {region}'s {badge} Badge.")
                self.assert_dialogue_fits(f"or {region}'s {badge} Badge.")
        for text in re.findall(r'COMPOUND_STRING\("([^"]+)"\)', body):
            self.assert_dialogue_fits(text)
        self.assert_dialogue_fits(r"The cliff is steep.\nA Pokémon may be able to climb it.")

    def test_city_inset_legend_depends_on_matching_an_illustration(self):
        patch = PATCH.read_text().split("diff --git a/src/pokenav_region_map.c", 1)[1].split("diff --git", 1)[0]
        self.assertIn("sPokenavCityMaps[i].mapSecId != mapSecId || sPokenavCityMaps[i].index != pos", patch)
        self.assertIn("+    SetCityZoomTextInvisibility(i == NUM_CITY_MAPS);", patch)
        self.assertIn("CopyToBgTilemapBufferRect(1, state->cityZoomPics[i]", patch)

    def test_world_hall_uses_its_own_caption(self):
        patch = PATCH.read_text().split("diff --git a/src/hall_of_fame.c", 1)[1].split("diff --git", 1)[0]
        self.assertIn("+        const u8 *championText = gText_LeagueChamp;", patch)
        self.assertIn("+        if (HorizonM5_IsWorldHallOfFame())", patch)
        title = re.search(r'COMPOUND_STRING\("(WORLD CHAMPION![^"]+)"\)', patch).group(1)
        self.assertEqual(title, r"WORLD CHAMPION!\nCONGRATULATIONS!")
        self.assert_dialogue_fits(title)
        self.assert_dialogue_fits(r"LEAGUE CHAMPION!\nCONGRATULATIONS!")

    def test_petalburg_changed_lines_fit(self):
        patch = PATCH.read_text().split("diff --git a/data/maps/PetalburgCity_Gym/scripts.inc", 1)[1].split("diff --git", 1)[0]
        lines = re.findall(r'^\+\s+\.string "([^"]+)"', patch, re.M)
        self.assertEqual(len(lines), 2)
        for line in lines:
            self.assert_dialogue_fits(line)

    def test_each_stadium_first_challenge_intro_is_distinct_and_fits(self):
        scripts = "".join(world.arena_scripts(i, opponents) for i, (_, *opponents) in enumerate(world.ARENAS, 1))
        first = dict(re.findall(r'HorizonWorld_([A-Z]+)Intro:\n\s+.string "([^"]+)\$"', scripts))
        self.assertEqual(first, world.FIRST_CHALLENGE_INTROS)
        self.assertEqual(set(first), set(world.DEFENSE_INTROS))
        self.assertEqual(len(set(first.values())), 6)
        self.assertEqual(first["RED"], "RED: ...")
        self.assertEqual(world.DEFENSE_INTROS["RED"], r"RED: ...\n...")
        self.assertEqual(world.CONTENDER_DEFEATS["RED"], "... ...")
        self.assertEqual(world.CONTENDER_RESPECT["RED"], "Red nods and steps aside.")
        for contender, intro in first.items():
            self.assertNotEqual(intro, world.DEFENSE_INTROS[contender])
            self.assert_dialogue_fits(intro)


@unittest.skipUnless(os.environ.get("HORIZON_M58_BUNDLE") and find_spec("PIL"),
                     "Set HORIZON_M58_BUNDLE to a linked M5 release and install Pillow for libmGBA coverage")
class LinkedHorizonPolishTests(unittest.TestCase):
    def test_h04_field_input_and_start_menu_badge_hints(self):
        with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]), tempfile.TemporaryDirectory() as work:
            import gba_m5_verify as verify

            rom, receipt = verify.release(Path(os.environ["HORIZON_M58_BUNDLE"]), "m5")
            ids = verify.symbols(rom) | verify.elf_symbols(rom.with_suffix(".elf").read_bytes(),
                                                         verify.EXTRA | verify.ATLAS_SYMBOLS)
            ids.update(receipt["conversion"]["m5_world"]["maps"])
            verify.fresh_process(verify.verify_field_hints_and_petalburg, rom, ids, Path(work))
            for name in ("h04_fly_start_hint", "h04_tomb_flash_hint", "h04_tomb_rocksmash_hint",
                         "h04_rockclimb_unacquired_physical"):
                with self.subTest(capture=name):
                    self.assertTrue((Path(work) / f"{name}.png").is_file())
