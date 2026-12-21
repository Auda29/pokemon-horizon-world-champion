"""Comprehensive unit tests for M19.1 localization pipeline and shared engine prep."""

from __future__ import annotations

from importlib.util import find_spec
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from tools import gba_build, l10n_apply, l10n_extract, l10n_lint
from tools.ds_to_gba import kanto_living_m5, l10n_fonts_m5, title_m8_m5

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / ".local/pokeemerald-expansion"
HAS_PIL = find_spec("PIL") is not None


def _make_mini_tree(root: Path) -> Path:
    """Create a minimal synthetic M5 build tree with charmap, fonts, C files, JSON, party, and .inc."""
    tree = root / "tree"
    (tree / "include/constants").mkdir(parents=True)
    (tree / "src/data/pokemon/species_info").mkdir(parents=True)
    (tree / "src/data/region_map").mkdir(parents=True)
    (tree / "src/data/decoration").mkdir(parents=True)
    (tree / "src/data/text").mkdir(parents=True)
    (tree / "src/horizon").mkdir(parents=True)
    (tree / "data/scripts").mkdir(parents=True)
    (tree / "data/text").mkdir(parents=True)
    (tree / "data/maps/LittlerootTown").mkdir(parents=True)
    (tree / "data/maps/Kanto_PalletTown").mkdir(parents=True)
    (tree / "graphics/fonts").mkdir(parents=True)

    # Copy real charmap.txt and src/fonts.c if available, else synthesize minimal versions.
    if (UPSTREAM / "charmap.txt").is_file() and (UPSTREAM / "src/fonts.c").is_file():
        shutil.copyfile(UPSTREAM / "charmap.txt", tree / "charmap.txt")
        shutil.copyfile(UPSTREAM / "src/fonts.c", tree / "src/fonts.c")
    else:
        raise RuntimeError("Upstream checkout required for font table fixture")

    if HAS_PIL and (UPSTREAM / "graphics/fonts/latin_normal.png").is_file():
        for name in l10n_fonts_m5.LATIN_FONT_PNGS:
            shutil.copyfile(UPSTREAM / "graphics/fonts" / name, tree / "graphics/fonts" / name)
        l10n_fonts_m5.install_german_quote(tree)
    else:
        l10n_fonts_m5.patch_charmap(tree / "charmap.txt")
        l10n_fonts_m5.patch_font_widths(tree / "src/fonts.c")

    (tree / "include/constants/moves.h").write_text(
        "enum Move { MOVE_NONE, MOVE_POUND, MOVES_COUNT_GEN4, MOVE_HONE_CLAWS = MOVES_COUNT_GEN4 };\n"
    )
    (tree / "include/constants/abilities.h").write_text(
        "enum Ability { ABILITY_NONE, ABILITY_STENCH, ABILITIES_COUNT_GEN4, ABILITY_PICKPOCKET = ABILITIES_COUNT_GEN4 };\n"
    )
    (tree / "src/data/pokemon/species_info/gen_1_families.h").write_text(
        '    [SPECIES_BULBASAUR] = {\n'
        '        .speciesName = _("Bulbasaur"),\n'
        '        .categoryName = _("Seed"),\n'
        '        .description = COMPOUND_STRING("A strange seed was\\nplanted on its back."),\n'
        '    },\n'
        '#if P_MEGA_EVOLUTIONS\n'
        '    [SPECIES_VENUSAUR_MEGA] = {\n'
        '        .speciesName = _("Venusaur"),\n'
        '    },\n'
        '#endif\n'
    )
    (tree / "src/data/moves_info.h").write_text(
        'const struct MoveInfo gMovesInfo[] = {\n'
        '    [MOVE_POUND] = {\n'
        '        .name = COMPOUND_STRING("Pound"),\n'
        '        .description = COMPOUND_STRING("Pounds the foe for "BINDING_TURNS" turns."),\n'
        '    },\n'
        '    [MOVE_HONE_CLAWS] = {\n'
        '        .name = COMPOUND_STRING("Hone Claws"),\n'
        '    },\n'
        '};\n'
    )
    (tree / "src/data/abilities.h").write_text(
        'const struct AbilityInfo gAbilitiesInfo[] = {\n'
        '    [ABILITY_STENCH] = {\n'
        '        .name = _("Stench"),\n'
        '        .description = COMPOUND_STRING("May cause flinching."),\n'
        '    },\n'
        '};\n'
    )
    (tree / "src/data/items.h").write_text(
        'const struct ItemInfo gItemsInfo[] = {\n'
        '    [ITEM_POKE_BALL] = {\n'
        '        .name = ITEM_NAME("Poké Ball"),\n'
        '        .description = COMPOUND_STRING("Catches wild Pokémon."),\n'
        '    },\n'
        '};\n'
    )
    (tree / "src/data/types_info.h").write_text(
        'const struct TypeInfo gTypesInfo[] = {\n'
        '    [TYPE_FIRE] = { .name = _("Fire") },\n'
        '};\n'
    )
    (tree / "src/pokemon.c").write_text(
        'const struct NatureInfo gNaturesInfo[] = {\n'
        '    [NATURE_HARDY] = { .name = COMPOUND_STRING("Hardy") },\n'
        '};\n'
    )
    (tree / "src/battle_main.c").write_text(
        'const struct TrainerClass gTrainerClasses[] = {\n'
        '    [TRAINER_CLASS_HIKER] = { _("HIKER"), 10 },\n'
        '};\n'
    )
    (tree / "src/data/region_map/region_map_sections.json").write_text(json.dumps({
        "map_sections": [
            {"id": "MAPSEC_LITTLEROOT_TOWN", "name": "LITTLEROOT TOWN", "x": 4, "y": 11},
        ]
    }) + "\n")
    (tree / "src/berry.c").write_text('static const u8 sBerryName_Cheri[] = _("CHERI");\n')
    (tree / "src/data/decoration/header.h").write_text(
        'const struct Decoration gDecorations[] = {\n'
        '    [DECOR_SMALL_DESK] = { .name = _("SMALL DESK"), .description = COMPOUND_STRING("A small desk.") },\n'
        '};\n'
    )
    (tree / "src/data/trainers.party").write_text(
        "=== TRAINER_SAWYER_1 ===\nName: SAWYER\nClass: Hiker\n\nGeodude\nLevel: 10\n"
    )
    (tree / "src/strings.c").write_text('const u8 gText_MenuSave[] = _("SAVE");\n')
    (tree / "src/battle_message.c").write_text('const u8 gText_BattleYesNo[] = _("YES\\nNO");\n')
    (tree / "src/data/text/ribbon_descriptions.h").write_text('const u8 gRibbonDesc[] = _("Champion Ribbon");\n')
    (tree / "src/main_menu.c").write_text(
        'const u8 gHorizonM3Text_OakWelcome[] = _("Ah, hello there! I\'m PROFESSOR OAK.\\n"\n'
        '                                         "Welcome to the world of POKéMON!\\p");\n'
    )
    (tree / "data/scripts/horizon_opening_m8.inc").write_text(
        'HorizonM8_Text_Test::\n\t.string "Good luck, {PLAYER}!$"\n'
    )
    (tree / "data/scripts/horizon_m83_kanto.inc").write_text(
        'HorizonM83_Text_Sign::\n\t.string "PALLET TOWN$"\n'
    )
    (tree / "data/scripts/horizon_m14.inc").write_text(
        'HorizonM14_Test_Intro::\n\t.string "Let us battle!$"\n'
    )
    (tree / "data/maps/LittlerootTown/scripts.inc").write_text(
        'LittlerootTown_Text_Sign::\n\t.string "LITTLEROOT TOWN\\nA town that can\'t be shaded any hue.$"\n'
    )
    (tree / "data/text/birch_speech.inc").write_text(
        'gText_Birch_Welcome::\n\t.string "Hi! Sorry to keep you waiting!$"\n'
    )
    (tree / "data/scripts/berry_tree.inc").write_text(
        'BerryTree_Text_Soil::\n\t.string "It\'s soft, loamy soil.$"\n'
    )
    return tree


class L10nExtractionAndApplyTests(unittest.TestCase):
    def test_extract_all_19_buckets_and_apply_incremental_and_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tree = _make_mini_tree(root)
            out_dir = root / "extracted"
            manifest = l10n_extract.write_catalogs(tree, out_dir)

            # All 19 buckets exist and every bucket got populated cleanly.
            self.assertEqual(len(manifest["buckets"]), 19)
            for bucket, _group in l10n_extract.BUCKETS:
                self.assertGreater(manifest["buckets"][bucket], 0, f"Empty bucket: {bucket}")
                self.assertTrue((out_dir / f"{bucket}.json").is_file())

            # Disabled Gen5 move & Mega species must be excluded!
            moves_cat = json.loads((out_dir / "moves.json").read_text())
            self.assertIn("move:MOVE_POUND:name", moves_cat["entries"])
            self.assertNotIn("move:MOVE_HONE_CLAWS:name", moves_cat["entries"])
            self.assertIn("2 to 5", moves_cat["entries"]["move:MOVE_POUND:description"]["en"])

            species_cat = json.loads((out_dir / "species.json").read_text())
            self.assertIn("species:SPECIES_BULBASAUR:speciesName", species_cat["entries"])
            self.assertNotIn("species:SPECIES_VENUSAUR_MEGA:speciesName", species_cat["entries"])

            # Create a partial DE overlay + graphics overlay
            l10n_root = root / "l10n"
            de_dir = l10n_root / "de"
            (de_dir / "graphics/types").mkdir(parents=True)
            (de_dir / "graphics/types/fire.png").write_bytes(b"PNG-DE-SMOKE")
            (de_dir / "smoke.json").write_text(json.dumps({
                "schema_version": 1,
                "lang": "de",
                "entries": {
                    "species:SPECIES_BULBASAUR:speciesName": {"tr": "Bisasam"},
                    "mapsec:MAPSEC_LITTLEROOT_TOWN": {"tr": "WURZELHEIM"},
                    "trainer:TRAINER_SAWYER_1:name": {"tr": "BERND"},
                    "c_sym:src/main_menu.c:gHorizonM3Text_OakWelcome": {
                        "tr": "Ah, hallo! Ich bin PROF. EICH.\\nGrüße aus der „POKéMON“-Welt!\\p"
                    },
                    "inc:data/scripts/horizon_m14.inc:HorizonM14_Test_Intro": {
                        "tr": "Lass uns kämpfen!$"
                    },
                },
            }), encoding="utf-8")

            # --strict must fail when active keys remain untranslated
            with self.assertRaisesRegex(l10n_apply.L10nApplyError, "Strict l10n check failed"):
                l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root, strict=True)

            # Default incremental mode applies all provided keys + graphics cleanly
            receipt = l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root, strict=False)
            self.assertEqual(receipt["applied"], 5)
            self.assertEqual(receipt["graphics"], ["types/fire.png"])
            self.assertIn('"Bisasam"', (tree / "src/data/pokemon/species_info/gen_1_families.h").read_text())
            self.assertIn('"WURZELHEIM"', (tree / "src/data/region_map/region_map_sections.json").read_text())
            self.assertIn("Name: BERND", (tree / "src/data/trainers.party").read_text())
            self.assertIn("„POKéMON“", (tree / "src/main_menu.c").read_text())
            self.assertIn('.string "Lass uns kämpfen!$"', (tree / "data/scripts/horizon_m14.inc").read_text())
            self.assertEqual((tree / "graphics/types/fire.png").read_bytes(), b"PNG-DE-SMOKE")

    def test_apply_rejects_unknown_overlay_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tree = _make_mini_tree(root)
            l10n_root = root / "l10n"
            (l10n_root / "de").mkdir(parents=True)
            (l10n_root / "de/bad.json").write_text(json.dumps({
                "entries": {"c_sym:src/nope.c:Nonexistent": {"tr": "Hallo"}}
            }))
            with self.assertRaisesRegex(l10n_apply.L10nApplyError, "unknown key"):
                l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root)


class L10nLinterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tree = _make_mini_tree(Path(cls._tmp.name))
        cls.env = l10n_lint.load_font_env(cls.tree)

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_charmap_accepts_german_quote_and_umlauts_and_rejects_unmapped(self):
        self.assertEqual(self.env.charmap["„"], 0x18)
        self.assertEqual(self.env.glyph_width("FONT_NORMAL", "„"), 6)
        self.assertEqual(l10n_lint.validate_charmap("„ÄÖÜäöüß Éé“", self.env), [])
        self.assertEqual(l10n_lint.validate_charmap("Preis: 5 € – gratis", self.env), ["€", "–"])

    def test_multi_font_pixel_limits_and_world_map_rows(self):
        # Dialogue <= 208 px
        ok = l10n_lint.lint_entry("d1", {"container": "dialogue", "tr": "Willkommen in Alabastia!"}, self.env)
        self.assertEqual(ok, [])
        too_wide = l10n_lint.lint_entry("d2", {"container": "dialogue", "tr": "W" * 36}, self.env)
        self.assertTrue(any(i.code == "pixel_overflow" for i in too_wide))

        # MAPSEC <= 104 px in FONT_SHORT_NARROW
        self.assertEqual(l10n_lint.lint_entry("m1", {"container": "mapsec", "tr": "PRISMANIA-DACH"}, self.env), [])
        bad_mapsec = l10n_lint.lint_entry("m2", {"container": "mapsec", "tr": "PRISMANIA-KAUFHAUS DACH"}, self.env)
        self.assertTrue(any(i.code == "pixel_overflow" for i in bad_mapsec))

        # Regional banner <= 54 px in FONT_SHORT_NARROW
        self.assertEqual(l10n_lint.lint_entry("b1", {"container": "regional_banner", "tr": "JOHTO"}, self.env), [])
        bad_banner = l10n_lint.lint_entry("b2", {"container": "regional_banner", "tr": "SINNOH-KARTE"}, self.env)
        self.assertTrue(any(i.code == "pixel_overflow" for i in bad_banner))

        # Career Options labels <= 96 px, values <= 60 px, header <= 111 px
        self.assertEqual(l10n_lint.lint_entry("c1", {"container": "career_label", "tr": "SCHWIERIGKEIT"}, self.env), [])
        bad_lbl = l10n_lint.lint_entry("c2", {"container": "career_label", "tr": "SCHWIERIGKEITSGRAD"}, self.env)
        self.assertTrue(any(i.code == "pixel_overflow" for i in bad_lbl))
        self.assertEqual(l10n_lint.lint_entry("c3", {"container": "career_value", "tr": "GESPERRT"}, self.env), [])
        self.assertEqual(l10n_lint.lint_entry("c4", {"container": "career_header", "tr": "SELECT: KARRIERE"}, self.env), [])

        # Combined World Map rows <= 218 px
        self.assertEqual(l10n_lint.lint_world_map_pairs([("ok", "OLIVIANA OK", "A: KARTE  B: ZURÜCK")], self.env), [])
        bad_wm = l10n_lint.lint_world_map_pairs(
            [("overflow", "GRAPHITPORT OK  HOENN OK", "A: KARTE  B: ZURÜCK")], self.env
        )
        self.assertTrue(any(i.code == "world_map_row_overflow" for i in bad_wm))

    def test_struct_byte_caps_and_placeholder_parity(self):
        for container, good, bad in (
            ("species_name", "Bisasam", "BisasamMegaX"),
            ("species_category", "Samen", "ÜberlangesKat"),
            ("move_name", "Donnerschock", "DonnerschockAttacke"),
            ("ability_name", "Notdünger", "SuperNotdüngerKraft"),
            ("item_name", "Hypertrank", "SuperHyperMegaTrank99"),
            ("type_name", "Unlicht", "SuperTypX"),
            ("trainer_name", "Siegfried", "MeisterSiegfried"),
            ("world_map_line", "WELTMEISTERSCHAFT", "X" * 32),
        ):
            with self.subTest(container=container):
                self.assertEqual(l10n_lint.lint_entry("ok", {"container": container, "tr": good}, self.env), [])
                res = l10n_lint.lint_entry("bad", {"container": container, "tr": bad}, self.env)
                self.assertTrue(any(i.code == "byte_overflow" for i in res))

        # Placeholder multiset parity (reordering allowed, missing/extra caught)
        ok_ph = l10n_lint.lint_entry(
            "p1",
            {"en": "{PLAYER} gave {STR_VAR_1} a gift!$", "tr": "Ein Geschenk von {PLAYER} für {STR_VAR_1}!$"},
            self.env,
        )
        self.assertEqual(ok_ph, [])
        bad_ph = l10n_lint.lint_entry(
            "p2",
            {"en": "{PLAYER} won {COLOR RED}100{COLOR DARK_GRAY}!$", "tr": "{PLAYER} gewann 100!"},
            self.env,
        )
        self.assertTrue(any(i.code == "placeholder_mismatch" for i in bad_ph))

    def test_real_de_smoke_catalog_and_glossary_pass_lint(self):
        checked, issues = l10n_lint.lint_directory(ROOT / "l10n/de", self.env, strict_glossary=True)
        self.assertGreaterEqual(checked, 15)
        self.assertEqual(issues, [], f"Unexpected l10n/de lint issues: {issues}")


class SharedPrepTests(unittest.TestCase):
    @unittest.skipUnless(HAS_PIL, "Pillow required for glyph and title tests")
    def test_german_quote_glyph_synthesis_matches_palette_and_baseline(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmp:
            tree = _make_mini_tree(Path(tmp))
            for filename in l10n_fonts_m5.LATIN_FONT_PNGS:
                with Image.open(tree / "graphics/fonts" / filename) as im:
                    self.assertEqual(im.mode, "P")
                    qx, qy = (0x18 % 16) * 16, (0x18 // 16) * 16
                    cx, cy = (0xB8 % 16) * 16, (0xB8 // 16) * 16
                    quote_ink = [y for y in range(16) if any(im.getpixel((qx + x, qy + y)) in (1, 2) for x in range(16))]
                    comma_ink = [y for y in range(16) if any(im.getpixel((cx + x, cy + y)) in (1, 2) for x in range(16))]
                    self.assertTrue(quote_ink, f"{filename}: synthesized 0x18 glyph is empty")
                    self.assertEqual(max(quote_ink), max(comma_ink), f"{filename}: baseline mismatch with comma")
                    vals = {im.getpixel((qx + x, qy + y)) for y in range(16) for x in range(16)}
                    self.assertTrue({1, 2, 3}.issubset(vals), f"{filename}: missing fg/shadow/bg indices: {vals}")

    def test_dialogue_supports_german_quote_and_placeholder_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = _make_mini_tree(Path(tmp))
            dlg = kanto_living_m5.Dialogue(tree)
            self.assertIn("„", dlg.glyph)
            self.assertEqual(dlg.width("{PKMN}"), 11)
            self.assertEqual(dlg.width("{STR_VAR_2}"), 60)
            self.assertEqual(dlg.width("{STR_VAR_3}"), 60)
            self.assertEqual(dlg.width("{RIVAL}"), 42)
            self.assertEqual(dlg.width("{REGION}"), 36)
            self.assertEqual(dlg.width("„Hallo“"), dlg.width("“Hallo”"))

    @unittest.skipUnless(HAS_PIL, "Pillow required for title screen tests")
    def test_title_screen_german_caption_and_vram_budget(self):
        for char in ("K", "U", "Ü"):
            self.assertIn(char, title_m8_m5.CAPTIONS)
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "graphics").mkdir()
            en_counts = title_m8_m5.install(tree, lang="en")
            en_logo = (tree / "graphics/horizon_title/logo.4bpp").read_bytes()
            de_counts = title_m8_m5.install(tree, lang="de")
            de_logo = (tree / "graphics/horizon_title/logo.4bpp").read_bytes()
            self.assertLessEqual(max(en_counts.values()), 512)
            self.assertLessEqual(max(de_counts.values()), 512)
            self.assertNotEqual(en_logo, de_logo)

    def test_german_field_action_badge_grammar_fits_208px(self):
        source = (ROOT / "engine/gba/horizon_gba_field_actions.c").read_text(encoding="utf-8")
        self.assertIn("#ifndef HORIZON_LANG_DE", source)
        self.assertIn("HorizonField_FormatMissingBadge", source)
        self.assertIn("Du brauchst den ", source)
        self.assertIn("orden", source)

        de_block = source.split("#ifndef HORIZON_LANG_DE", 1)[1].split("#else", 1)[1].split("#endif", 1)[0]
        names = de_block.split("static const u8 *const sBadgeNames", 1)[1].split("\n};", 1)[0]
        groups = re.findall(r"\[HORIZON_REGION_\w+\]\s*=\s*\{([^}]+)\}", names)
        self.assertEqual(len(groups), 4)

        with tempfile.TemporaryDirectory() as tmp:
            env = l10n_lint.load_font_env(_make_mini_tree(Path(tmp)))
            regions = ("Johto", "Kanto", "Hoenn", "Sinnoh")
            region_badges: dict[str, list[str]] = {}
            for region, group in zip(regions, groups, strict=True):
                badges = re.findall(r'COMPOUND_STRING\("([^"]+)"\)', group)
                self.assertEqual(len(badges), 8)
                region_badges[region] = badges
                for badge in badges:
                    sep = "\n" if len(badge) >= 7 else " "
                    msg = f"Du brauchst den {badge}orden{sep}aus {region}."
                    px, _ = l10n_lint.measure_max_line_px(msg, "FONT_NORMAL", env)
                    self.assertLessEqual(px, 208, f"Single badge overflow ({px} px): {msg}")
            for jb in region_badges["Johto"]:
                for kb in region_badges["Kanto"]:
                    msg = f"Du brauchst den {jb}orden (Johto)\noder den {kb}orden (Kanto)."
                    px, _ = l10n_lint.measure_max_line_px(msg, "FONT_NORMAL", env)
                    self.assertLessEqual(px, 208, f"Dual badge overflow ({px} px): {msg}")

    def test_build_l10n_fingerprints_are_distinct_for_en_and_de(self):
        en_hashes = gba_build.l10n_inputs(ROOT, "en")
        de_hashes = gba_build.l10n_inputs(ROOT, "de")
        self.assertTrue(any(k.startswith("tools/l10n_") for k in en_hashes))
        self.assertFalse(any(k.startswith("l10n/de/") for k in en_hashes))
        self.assertTrue(any(k.startswith("l10n/de/") for k in de_hashes))
        self.assertNotEqual(en_hashes, de_hashes)


if __name__ == "__main__":
    unittest.main()
