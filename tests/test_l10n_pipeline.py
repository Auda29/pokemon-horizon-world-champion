"""Comprehensive, 100% asset-free unit tests for M19.1 localization pipeline and shared engine prep."""

from __future__ import annotations

import argparse
from importlib.util import find_spec
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

from tools import gba_build, l10n_apply, l10n_extract, l10n_lint
from tools.ds_to_gba import kanto_living_m5, l10n_fonts_m5, l10n_species_m5, title_m8_m5

ROOT = Path(__file__).resolve().parents[1]
HAS_PIL = find_spec("PIL") is not None


def _write_synthetic_charmap_and_fonts(tree: Path, *, include_german_quote: bool = False) -> None:
    """Create 100% synthetic charmap.txt, src/fonts.c, and indexed 256x256 font PNGs (no .local/)."""
    # Build charmap.txt from l10n_lint's compact Latin spec table (omitting 0x18 unless requested).
    cm_lines = []
    for code, ch in l10n_lint._BUILTIN_EXTRA_CHARMAP:
        cm_lines.append(f"'{ch}'         = {code:02X}\n")
    for code, ch, _wn, _ws, _wsn in l10n_lint._BUILTIN_LATIN_SPECS:
        if code == l10n_fonts_m5.GERMAN_OPEN_QUOTE_CODE and not include_german_quote:
            continue
        escaped = "\\'" if ch == "'" else ch
        cm_lines.append(f"'{escaped}'         = {code:02X}\n")
    cm_lines.append("'\\l' = FA @ scroll up window text\n")
    cm_lines.append("'\\p' = FB @ new paragraph\n")
    cm_lines.append("'\\n' = FE @ new line\n")
    for tok in sorted(l10n_lint._BUILTIN_NAMED_TOKENS):
        cm_lines.append(f"{tok} = FD 01\n")
    (tree / "charmap.txt").write_text("".join(cm_lines), encoding="utf-8")

    # Build src/fonts.c with all 9 Latin glyph width arrays (256 slots; 0x18 starts at upstream 3).
    env = l10n_lint.default_font_env()
    font_lines = []
    for font_name, symbol in l10n_lint.FONT_TABLES.items():
        table = list(env.widths[font_name])
        if not include_german_quote:
            table[l10n_fonts_m5.GERMAN_OPEN_QUOTE_CODE] = 3
        vals = ", ".join(str(v) for v in table)
        font_lines.append(f"const u8 {symbol}[] = {{{vals}}};\n")
    (tree / "src/fonts.c").write_text("".join(font_lines), encoding="utf-8")

    if HAS_PIL:
        from PIL import Image

        # 4-entry palette: 0=transparent, 1=fg, 2=shadow, 3=opaque tile bg
        palette = [0, 0, 0, 20, 20, 20, 140, 140, 140, 255, 255, 255] + [0] * (256 - 4) * 3
        for filename in l10n_fonts_m5.LATIN_FONT_PNGS:
            im = Image.new("P", (256, 256), 0)
            im.putpalette(palette)
            px = im.load()
            # Draw 0xB2 ('”') in upper rows (y=2..5) with fg=1, shadow=2 over opaque bg=3
            qx, qy = (0xB2 % 16) * 16, (0xB2 // 16) * 16
            for y in range(1, 14):
                for x in range(1, 7):
                    px[qx + x, qy + y] = 3
            for x in (2, 4):
                for y in (2, 3, 4):
                    px[qx + x, qy + y] = 1
                px[qx + x + 1, qy + 3] = 2
                px[qx + x + 1, qy + 4] = 2
            # Draw 0xB8 (',') on baseline y=11 with fg=1, shadow=2 over opaque bg=3
            cx, cy = (0xB8 % 16) * 16, (0xB8 // 16) * 16
            for y in range(1, 14):
                for x in range(1, 6):
                    px[cx + x, cy + y] = 3
            px[cx + 2, cy + 9] = 1
            px[cx + 2, cy + 10] = 1
            px[cx + 2, cy + 11] = 2
            im.save(tree / "graphics/fonts" / filename, format="PNG")


def _make_mini_tree(root: Path, *, install_quote: bool = True) -> Path:
    """Create a 100% synthetic M5 build tree with zero dependency on .local/."""
    tree = root / "tree"
    (tree / "include/constants").mkdir(parents=True)
    (tree / "include/config").mkdir(parents=True)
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

    _write_synthetic_charmap_and_fonts(tree, include_german_quote=False)
    if install_quote:
        if HAS_PIL:
            l10n_fonts_m5.install_german_quote(tree)
        else:
            l10n_fonts_m5.patch_charmap(tree / "charmap.txt")
            l10n_fonts_m5.patch_font_widths(tree / "src/fonts.c")

    # Synthetic M5 config headers (including test.h to verify test.h is ignored!)
    (tree / "include/config/general.h").write_text(
        "#define GEN_1 0\n#define GEN_2 1\n#define GEN_3 2\n#define GEN_4 3\n"
        "#define GEN_5 4\n#define GEN_6 5\n#define GEN_7 6\n#define GEN_8 7\n#define GEN_9 8\n"
        "#define GEN_LATEST GEN_4\n"
    )
    (tree / "include/config/species_enabled.h").write_text(
        "#define P_GEN_1_POKEMON TRUE\n"
        "#define P_MEGA_EVOLUTIONS FALSE\n"
        "#define P_GEN_9_MEGA_EVOLUTIONS P_MEGA_EVOLUTIONS\n"
        "#define P_PIKACHU_EXTRA_FORMS FALSE\n"
        "#define P_COSPLAY_PIKACHU_FORMS P_PIKACHU_EXTRA_FORMS\n"
        "#define P_CAP_PIKACHU_FORMS P_PIKACHU_EXTRA_FORMS\n"
        "#define P_REGIONAL_FORMS FALSE\n"
        "#define P_ALOLAN_FORMS P_REGIONAL_FORMS\n"
    )
    (tree / "include/config/test.h").write_text(
        "#undef P_MEGA_EVOLUTIONS\n#define P_MEGA_EVOLUTIONS TRUE\n"
    )
    (tree / "include/config/battle.h").write_text(
        "#define B_UPDATED_MOVE_DATA GEN_LATEST\n"
        "#define B_OBLIVIOUS_TAUNT GEN_LATEST\n"
        "#define B_ILLUMINATE_EFFECT GEN_LATEST\n"
        "#define B_DISABLE_TURNS GEN_LATEST\n"
        "#define B_BINDING_TURNS GEN_LATEST\n"
    )
    (tree / "include/config/item.h").write_text(
        "#define I_HEALTH_RECOVERY GEN_LATEST\n"
    )

    (tree / "include/constants/moves.h").write_text(
        "enum Move { MOVE_NONE, MOVE_POUND, MOVE_SURF, MOVE_DISABLE, MOVES_COUNT_GEN4, MOVE_HONE_CLAWS = MOVES_COUNT_GEN4 };\n"
    )
    (tree / "include/constants/abilities.h").write_text(
        "enum Ability { ABILITY_NONE, ABILITY_STENCH, ABILITY_OBLIVIOUS, ABILITY_ILLUMINATE, ABILITIES_COUNT_GEN4, ABILITY_PICKPOCKET = ABILITIES_COUNT_GEN4 };\n"
    )
    (tree / "src/data/pokemon/species_info/gen_1_families.h").write_text(
        '    [SPECIES_BULBASAUR] = {\n'
        '        .speciesName = _("Bulbasaur"),\n'
        '        .categoryName = _("Seed"),\n'
        '        .description = COMPOUND_STRING("A strange seed was\\nplanted on its back."),\n'
        '    },\n'
        '#if P_MEGA_EVOLUTIONS\n'
        '    [SPECIES_VENUSAUR_MEGA] = { .speciesName = _("Venusaur") },\n'
        '#endif\n'
        '#if P_GEN_9_MEGA_EVOLUTIONS\n'
        '    [SPECIES_RAICHU_MEGA_X] = { .speciesName = _("Raichu") },\n'
        '#endif\n'
        '#if P_COSPLAY_PIKACHU_FORMS\n'
        '    [SPECIES_PIKACHU_COSPLAY] = { .speciesName = _("Pikachu") },\n'
        '#endif\n'
        '#if P_CAP_PIKACHU_FORMS\n'
        '    [SPECIES_PIKACHU_ORIGINAL] = { .speciesName = _("Pikachu") },\n'
        '#endif\n'
    )
    (tree / "src/data/pokemon/species_info/gen_2_families.h").write_text(
        '#define UNOWN_MISC_INFO(letter, _noFlip) \\\n'
        '    { \\\n'
        '        .speciesName = _("Unown"), \\\n'
        '        .categoryName = _("Symbol"), \\\n'
        '        .description = gUnownPokedexText, \\\n'
        '    }\n'
        '    [SPECIES_UNOWN] = UNOWN_MISC_INFO(A, TRUE),\n'
    )
    (tree / "src/data/pokemon/species_info/gen_4_families.h").write_text(
        '#define MOTHIM_SPECIES_INFO \\\n'
        '    { \\\n'
        '        .speciesName = _("Mothim"), \\\n'
        '        .categoryName = _("Moth"), \\\n'
        '        .description = gMothimPokedexText, \\\n'
        '    }\n'
        '    [SPECIES_MOTHIM_PLANT] = MOTHIM_SPECIES_INFO,\n'
        '#define ARCEUS_SPECIES_INFO(type, typeName, iconPal) \\\n'
        '    { \\\n'
        '        .speciesName = _("Arceus"), \\\n'
        '        .categoryName = _("Alpha"), \\\n'
        '        .description = gArceusPokedexText, \\\n'
        '    }\n'
        '    [SPECIES_ARCEUS_NORMAL] = ARCEUS_SPECIES_INFO(TYPE_NORMAL, Normal, 1),\n'
    )
    (tree / "src/data/moves_info.h").write_text(
        'const struct MoveInfo gMovesInfo[] = {\n'
        '    [MOVE_POUND] = {\n'
        '        .name = COMPOUND_STRING("Pound"),\n'
        '        .description = COMPOUND_STRING("Pounds the foe for "BINDING_TURNS" turns."),\n'
        '    },\n'
        '    [MOVE_SURF] = {\n'
        '        .name = COMPOUND_STRING("Surf"),\n'
        '        .description = COMPOUND_STRING(\n'
        '            "Creates a huge wave, then\\n"\n'
        '        #if B_UPDATED_MOVE_DATA >= GEN_4\n'
        '            "crashes it on all others."),\n'
        '        #else\n'
        '            "crashes it down on the foes."),\n'
        '        #endif\n'
        '    },\n'
        '    [MOVE_DISABLE] = {\n'
        '        .name = COMPOUND_STRING("Disable"),\n'
        '        .description = COMPOUND_STRING(\n'
        '        #if B_DISABLE_TURNS >= GEN_5\n'
        '            "For 4 turns, prevents foe\\n"\n'
        '        #elif B_DISABLE_TURNS == GEN_4\n'
        '            "For 4-7 turns, prevents foe\\n"\n'
        '        #else\n'
        '            "For 2-5 turns, prevents foe\\n"\n'
        '        #endif\n'
        '            "from using its last move."),\n'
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
        '        .description = COMPOUND_STRING("May cause " /* keep comment */ "flinching."),\n'
        '    },\n'
        '    [ABILITY_OBLIVIOUS] = {\n'
        '        .name = _("Oblivious"),\n'
        '        .description = COMPOUND_STRING(\n'
        '        #if B_OBLIVIOUS_TAUNT >= GEN_6\n'
        '            "Blocks Attract and Taunt."),\n'
        '        #else\n'
        '            "Prevents attraction."),\n'
        '        #endif\n'
        '    },\n'
        '    [ABILITY_ILLUMINATE] = {\n'
        '        .name = _("Illuminate"),\n'
        '        .description =\n'
        '        #if B_ILLUMINATE_EFFECT >= GEN_9\n'
        '            COMPOUND_STRING("Accuracy cannot be lowered."),\n'
        '        #else\n'
        '            COMPOUND_STRING("Encounter rate increases."),\n'
        '        #endif\n'
        '    },\n'
        '};\n'
    )
    (tree / "src/data/items.h").write_text(
        'const struct ItemInfo gItemsInfo[] = {\n'
        '    [ITEM_POKE_BALL] = {\n'
        '        .name = ITEM_NAME("Poké Ball"),\n'
        '        .description = COMPOUND_STRING("Catches wild Pokémon."),\n'
        '    },\n'
        '    [ITEM_TWICE_SPICED_RADISH] = {\n'
        '        .name = ITEM_NAME("Twice-Spiced Radish"),\n'
        '        .pluralName = ITEM_PLURAL_NAME("Twice-Spiced Radishes"),\n'
        '        .description = COMPOUND_STRING("A spicy dish."),\n'
        '    },\n'
        '    [ITEM_SUPER_POTION] = {\n'
        '        .name = ITEM_NAME("Super Potion"),\n'
        '        .description = COMPOUND_STRING(\n'
        '            "Restores the HP of\\n"\n'
        '            "a Pokémon by\\n"\n'
        '        #if I_HEALTH_RECOVERY >= GEN_7\n'
        '            "60 points."),\n'
        '        #else\n'
        '            "50 points."),\n'
        '        #endif\n'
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
    (tree / "src/berry.c").write_text(
        'const struct Berry gBerries[] = {\n'
        '    [BERRY_CHERI] = { .name = _("Cheri") },\n'
        '};\n'
    )
    (tree / "src/data/decoration/header.h").write_text(
        'const struct Decoration gDecorations[] = {\n'
        '    [DECOR_SMALL_DESK] = { .name = _("SMALL DESK"), .description = COMPOUND_STRING("A small desk.") },\n'
        '};\n'
    )
    (tree / "src/data/trainers.party").write_text(
        "=== TRAINER_SAWYER_1 ===\nName: SAWYER\nClass: Hiker\n\nGeodude\nLevel: 10\n"
    )
    (tree / "src/data/battle_partners.party").write_text(
        "=== PARTNER_NONE ===\nName:\nClass: Pkmn Trainer 1\n\n"
        "=== PARTNER_STEVEN ===\nName: STEVEN\nClass: Rival\n\nMetang\nLevel: 42\n"
    )
    (tree / "src/strings.c").write_text('const u8 gText_MenuSave[] = _("SAVE");\n')
    (tree / "src/battle_message.c").write_text('const u8 gText_BattleYesNo[] = _("YES\\nNO");\n')
    (tree / "src/data/text/ribbon_descriptions.h").write_text('const u8 gRibbonDesc[] = _("Champion Ribbon");\n')
    (tree / "src/pokenav_main_menu.c").write_text(
        'static void DrawM5RegionMapHeader(u8 *tiles) {\n'
        '    static const u8 johto[] = _("JOHTO MAP");\n'
        '    static const u8 kanto[] = _("KANTO MAP");\n'
        '    static const u8 sinnoh[] = _("SINNOH MAP");\n'
        '}\n'
    )
    (tree / "src/option_menu.c").write_text(
        'static void DrawCareerOptions(u8 row) {\n'
        '    static const u8 *const labels[] = { COMPOUND_STRING("DIFFICULTY"), COMPOUND_STRING("DONE") };\n'
        '    static const u8 red[] = {1, 2, 3};\n'
        '    const u8 *on = COMPOUND_STRING("ON");\n'
        '    const u8 *off = COMPOUND_STRING("OFF");\n'
        '}\n'
    )
    (tree / "src/horizon/horizon_gba_field_actions.c").write_text(
        '#ifndef HORIZON_LANG_DE\n'
        'static const u8 *const sBadgeNames[1] = { COMPOUND_STRING("Zephyr") };\n'
        'static void FormatMissing(u8 *dst) { StringCopy(dst, COMPOUND_STRING("You need ")); }\n'
        '#else\n'
        'static const u8 *const sBadgeNames[1] = { COMPOUND_STRING("Flügel") };\n'
        'static void FormatMissing(u8 *dst) { StringCopy(dst, COMPOUND_STRING("Du brauchst den ")); }\n'
        '#endif\n'
    )
    (tree / "src/horizon/horizon_gba_m5.c").write_text(
        'static const u8 *const sWorldLandmarkNames[] = {\n'
        '    [HORIZON_M5_LANDMARK_JOHTO] = COMPOUND_STRING("JOHTO"),\n'
        '    [HORIZON_M5_LANDMARK_KANTO] = COMPOUND_STRING("KANTO"),\n'
        '    [HORIZON_M5_LANDMARK_HOENN] = COMPOUND_STRING("HOENN"),\n'
        '    [HORIZON_M5_LANDMARK_SINNOH] = COMPOUND_STRING("SINNOH"),\n'
        '    [HORIZON_M5_LANDMARK_INDIGO] = COMPOUND_STRING("INDIGO LEAGUE"),\n'
        '    [HORIZON_M5_LANDMARK_STADIUM] = COMPOUND_STRING("WORLD STADIUM"),\n'
        '};\n'
        'void HorizonM5_FormatWorldMapStatus(u8 landmark, struct HorizonM5WorldMapStatus *status) {\n'
        '    static const u8 *const harborNames[] = {\n'
        '        [HORIZON_REGION_JOHTO] = COMPOUND_STRING("OLIVINE"),\n'
        '        [HORIZON_REGION_KANTO] = COMPOUND_STRING("VERMILION"),\n'
        '        [HORIZON_REGION_HOENN] = COMPOUND_STRING("SLATEPORT"),\n'
        '        [HORIZON_REGION_SINNOH] = COMPOUND_STRING("CANALAVE"),\n'
        '    };\n'
        '    const u8 *ok = COMPOUND_STRING(" OK");\n'
        '    const u8 *missing = COMPOUND_STRING(" --");\n'
        '    const u8 *jk = COMPOUND_STRING("  J+K ");\n'
        '    const u8 *s16 = COMPOUND_STRING("/16");\n'
        '    const u8 *red = COMPOUND_STRING("RED");\n'
        '    const u8 *open = COMPOUND_STRING("  OPEN");\n'
        '    const u8 *locked = COMPOUND_STRING("  LOCKED");\n'
        '    const u8 *quals = COMPOUND_STRING("QUALS ");\n'
        '    const u8 *titles = COMPOUND_STRING("/3  TITLES ");\n'
        '    const u8 *badges = COMPOUND_STRING("  BADGES ");\n'
        '    const u8 *s8 = COMPOUND_STRING("/8");\n'
        '    const u8 *harbor = COMPOUND_STRING("HARBOR");\n'
        '    const u8 *sep = COMPOUND_STRING("  ");\n'
        '}\n'
        'static void DrawWorldMapStatus(void) {\n'
        '    const u8 *cycle = COMPOUND_STRING("L/R   START: HELP");\n'
        '    const u8 *back = COMPOUND_STRING("B: BACK");\n'
        '    const u8 *controls = COMPOUND_STRING("A: MAP   B: BACK");\n'
        '}\n'
        'void HorizonM5_FormatCareerBadges(u8 *line) {\n'
        '    const u8 *b = COMPOUND_STRING("BADGES  ");\n'
        '    const u8 *l = COMPOUND_STRING("/32");\n'
        '}\n'
        'void HorizonM5_FormatCareerSummary(u8 lines[8][32]) {\n'
        '    const u8 *regionLimit = COMPOUND_STRING("/8");\n'
        '    const u8 *earned = COMPOUND_STRING("OK");\n'
        '    const u8 *missing = COMPOUND_STRING("--");\n'
        '    const u8 *l0 = COMPOUND_STRING("JOHTO ");\n'
        '    const u8 *l1 = COMPOUND_STRING("   KANTO ");\n'
        '    const u8 *l2 = COMPOUND_STRING("HOENN ");\n'
        '    const u8 *l3 = COMPOUND_STRING("   SINNOH ");\n'
        '    const u8 *t = COMPOUND_STRING("TARGET LEVEL   T = ");\n'
        '    const u8 *q = COMPOUND_STRING("QUALIFICATIONS  ");\n'
        '    const u8 *q3 = COMPOUND_STRING("/3");\n'
        '    const u8 *r = COMPOUND_STRING("RED ");\n'
        '    const u8 *h2 = COMPOUND_STRING("   HOENN ");\n'
        '    const u8 *s2 = COMPOUND_STRING("   SINNOH ");\n'
        '    const u8 *wt = COMPOUND_STRING("WORLD TITLES  ");\n'
        '    const u8 *es = COMPOUND_STRING("EXP. SHARE  ");\n'
        '    const u8 *lk = COMPOUND_STRING("LOCKED");\n'
        '    const u8 *on = COMPOUND_STRING("ON");\n'
        '    const u8 *off = COMPOUND_STRING("OFF");\n'
        '}\n'
    )
    (tree / "src/main_menu.c").write_text(
        'const u8 gHorizonM3Text_OakWelcome[] = _("Ah, hello there! I\'m PROFESSOR OAK.\\n"\n'
        '                                         "Welcome to the world of POKéMON!\\p");\n'
    )
    (tree / "data/scripts/horizon_opening_m8.inc").write_text(
        'HorizonM8_Text_Test::\n\t.string "Good luck, {PLAYER}!$" @ opening comment\n'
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
    (tree / "data/text/match_call.inc").write_text(
        'MatchCall_Text_Norman1:\n'
        '\t.ifdef HorizonM4Enabled\n'
        '\t.string "NORMAN: In RUSTBORO, there\'s a man\\n"\n'
        '\t.else\n'
        '\t.string "DAD: In RUSTBORO, there\'s a man\\n"\n'
        '\t.endif\n'
        '\t.string "named MR. BRINEY.$"\n'
        'MatchCall_Text_Bugfix:\n'
        '#ifdef BUGFIX @ color fix\n'
        '\t.string "{COLOR RED}DAISY: All done.\\n"\n'
        '#else\n'
        '\t.string "{FONT_FEMALE}DAISY: All done.\\n"\n'
        '#endif\n'
        '\t.string "Cute POKéMON.$"\n'
    )
    (tree / "data/scripts/berry_tree.inc").write_text(
        'BerryTree_Text_Soil::\n\t.string "It\'s soft, loamy soil.$"\n'
    )
    return tree


class L10nExtractionAndApplyTests(unittest.TestCase):
    def test_extract_all_19_buckets_pp_conditionals_and_apply_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tree = _make_mini_tree(root)
            out_dir = root / "extracted"
            manifest = l10n_extract.write_catalogs(tree, out_dir, lang="de")

            # All 19 buckets exist and every bucket got populated cleanly.
            self.assertEqual(len(manifest["buckets"]), 19)
            for bucket, _group in l10n_extract.BUCKETS:
                self.assertGreater(manifest["buckets"][bucket], 0, f"Empty bucket: {bucket}")
                self.assertTrue((out_dir / f"{bucket}.json").is_file())

            # M2: Active descriptions inside #if/#elif/#else MUST be extracted accurately!
            moves_cat = json.loads((out_dir / "moves.json").read_text())["entries"]
            self.assertIn("move:MOVE_POUND:name", moves_cat)
            self.assertNotIn("move:MOVE_HONE_CLAWS:name", moves_cat)
            self.assertIn("2 to 5", moves_cat["move:MOVE_POUND:description"]["en"])
            self.assertEqual(
                moves_cat["move:MOVE_SURF:description"]["en"],
                "Creates a huge wave, then\\ncrashes it on all others.",
            )
            self.assertEqual(
                moves_cat["move:MOVE_DISABLE:description"]["en"],
                "For 4-7 turns, prevents foe\\nfrom using its last move.",
            )

            abilities_cat = json.loads((out_dir / "abilities.json").read_text())["entries"]
            self.assertEqual(abilities_cat["ability:ABILITY_OBLIVIOUS:description"]["en"], "Prevents attraction.")
            self.assertEqual(abilities_cat["ability:ABILITY_ILLUMINATE:description"]["en"], "Encounter rate increases.")

            items_cat = json.loads((out_dir / "items.json").read_text())["entries"]
            self.assertEqual(
                items_cat["item:ITEM_SUPER_POTION:description"]["en"],
                "Restores the HP of\\na Pokémon by\\n50 points.",
            )

            # M3: Disabled species/forms MUST be excluded (even when test.h redefines P_MEGA_EVOLUTIONS)!
            species_cat = json.loads((out_dir / "species.json").read_text())["entries"]
            self.assertIn("species:SPECIES_BULBASAUR:speciesName", species_cat)
            for forbidden in (
                "species:SPECIES_VENUSAUR_MEGA:speciesName",
                "species:SPECIES_RAICHU_MEGA_X:speciesName",
                "species:SPECIES_PIKACHU_COSPLAY:speciesName",
                "species:SPECIES_PIKACHU_ORIGINAL:speciesName",
            ):
                self.assertNotIn(forbidden, species_cat)

            # R2 Major 4: Macro-defined shared species strings (Unown, Mothim, Arceus) MUST be extracted
            self.assertEqual(species_cat["species:UNOWN_MISC_INFO:speciesName"]["en"], "Unown")
            self.assertEqual(species_cat["species:UNOWN_MISC_INFO:categoryName"]["en"], "Symbol")
            self.assertEqual(species_cat["species:MOTHIM_SPECIES_INFO:speciesName"]["en"], "Mothim")
            self.assertEqual(species_cat["species:MOTHIM_SPECIES_INFO:categoryName"]["en"], "Moth")
            self.assertEqual(species_cat["species:ARCEUS_SPECIES_INFO:speciesName"]["en"], "Arceus")
            self.assertEqual(species_cat["species:ARCEUS_SPECIES_INFO:categoryName"]["en"], "Alpha")

            # R2 Minor 6: item_plural_name container distinct from item_name
            self.assertEqual(items_cat["item:ITEM_TWICE_SPICED_RADISH:pluralName"]["container"], "item_plural_name")

            # R2 Major 3: Conditional ASM .string sequences stay intact (0 unterminated fragments)
            hoenn_text_cat = json.loads((out_dir / "hoenn_text.json").read_text())["entries"]
            for k, e in hoenn_text_cat.items():
                self.assertTrue(e["en"].endswith("$"), f"Unterminated ASM string {k}: {e['en']!r}")
            self.assertEqual(
                hoenn_text_cat["inc:data/text/match_call.inc:MatchCall_Text_Norman1"]["en"],
                "NORMAN: In RUSTBORO, there's a man\\nnamed MR. BRINEY.$",
            )
            self.assertEqual(
                hoenn_text_cat["inc:data/text/match_call.inc:MatchCall_Text_Bugfix"]["en"],
                "{COLOR RED}DAISY: All done.\\nCute POKéMON.$",
            )

            # M3: Target-language preprocessor branch selection (DE vs EN)
            ui_de = json.loads((out_dir / "ui_horizon.json").read_text())
            # R2 Major 1: Multi-parameter function keeps true scope (zero :file: fallback keys)
            self.assertFalse(any(":file:" in k for k in ui_de["entries"]))
            self.assertEqual(
                ui_de["entries"]["c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatWorldMapStatus:9"]["en"],
                "  BADGES ",
            )
            # R2 Major 2: career.HOENN_SINNOH uses ordinal 6, career.EARNED uses ordinal 12
            rules_by_name = {r["name"]: r for r in ui_de["assembled_buffers"]}
            hoenn_sinnoh_keys = [p.get("key") for p in rules_by_name["career.HOENN_SINNOH"]["parts"] if "key" in p]
            earned_keys = [p.get("key") for p in rules_by_name["career.EARNED"]["parts"] if "key" in p]
            self.assertIn("c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatCareerSummary:6", hoenn_sinnoh_keys)
            self.assertIn("c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatCareerSummary:12", earned_keys)
            self.assertNotIn("c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatCareerSummary:6", earned_keys)
            de_field_vals = [
                v["en"] for v in ui_de["entries"].values() if v["file"] == "src/horizon/horizon_gba_field_actions.c"
            ]
            self.assertIn("Flügel", de_field_vals)
            self.assertNotIn("Zephyr", de_field_vals)

            out_en = root / "extracted_en"
            l10n_extract.write_catalogs(tree, out_en, lang="en")
            ui_en = json.loads((out_en / "ui_horizon.json").read_text())
            en_field_vals = [
                v["en"] for v in ui_en["entries"].values() if v["file"] == "src/horizon/horizon_gba_field_actions.c"
            ]
            self.assertIn("Zephyr", en_field_vals)
            self.assertNotIn("Flügel", en_field_vals)

            # m1: battle_partners.party Steven extracted, empty PARTNER_NONE skipped
            trainers_cat = json.loads((out_dir / "hoenn_trainers.json").read_text())["entries"]
            self.assertIn("partner:PARTNER_STEVEN:name", trainers_cat)
            self.assertNotIn("partner:PARTNER_NONE:name", trainers_cat)

            # M5: exact containers assigned
            bd_cat = json.loads((out_dir / "berries_decor.json").read_text())["entries"]
            self.assertEqual(bd_cat["berry:BERRY_CHERI:name"]["container"], "berry_name")
            self.assertEqual(bd_cat["decor:DECOR_SMALL_DESK:name"]["container"], "decor_name")
            tc_cat = json.loads((out_dir / "trainer_classes.json").read_text())["entries"]
            self.assertEqual(tc_cat["trainer_class:TRAINER_CLASS_HIKER"]["container"], "trainer_class")

            # m3: regional_banner container + assembled_buffers + world_map_rows metadata emitted
            self.assertEqual(
                ui_de["entries"]["c_inline:src/pokenav_main_menu.c:DrawM5RegionMapHeader:0"]["container"],
                "regional_banner",
            )
            self.assertGreaterEqual(len(ui_de.get("assembled_buffers", [])), 10)
            self.assertGreaterEqual(len(ui_de.get("world_map_rows", [])), 10)

            # M6: inline keys use stable structural ordinals (and no stale 'red' symbol leak)
            self.assertIn("c_inline:src/option_menu.c:DrawCareerOptions:2", ui_de["entries"])
            self.assertEqual(ui_de["entries"]["c_inline:src/option_menu.c:DrawCareerOptions:2"]["en"], "ON")
            self.assertEqual(ui_de["entries"]["c_inline:src/option_menu.c:DrawCareerOptions:2"]["symbol"], "DrawCareerOptions")

            # Create partial DE overlay covering #if branches, comments, BINDING_TURNS, inline, ASM @ comment, partner
            l10n_root = root / "l10n"
            de_dir = l10n_root / "de"
            (de_dir / "graphics/types").mkdir(parents=True)
            (de_dir / "graphics/types/fire.png").write_bytes(b"PNG-DE-SMOKE")
            (de_dir / "smoke.json").write_text(json.dumps({
                "schema_version": 1,
                "lang": "de",
                "entries": {
                    "species:SPECIES_BULBASAUR:speciesName": {"en": "Bulbasaur", "tr": "Bisasam"},
                    "species:UNOWN_MISC_INFO:speciesName": {"en": "Unown", "tr": "Icognito"},
                    "species:UNOWN_MISC_INFO:categoryName": {"en": "Symbol", "tr": "Symbol"},
                    "species:MOTHIM_SPECIES_INFO:speciesName": {"en": "Mothim", "tr": "Moterpel"},
                    "species:MOTHIM_SPECIES_INFO:categoryName": {"en": "Moth", "tr": "Motte"},
                    "species:ARCEUS_SPECIES_INFO:speciesName": {"en": "Arceus", "tr": "Arceus"},
                    "species:ARCEUS_SPECIES_INFO:categoryName": {"en": "Alpha", "tr": "Alpha"},
                    "move:MOVE_SURF:description": {
                        "en": "Creates a huge wave, then\\ncrashes it on all others.",
                        "tr": "Erzeugt eine riesige Welle,\\ndie alle trifft.",
                    },
                    "move:MOVE_POUND:description": {
                        "en": "Pounds the foe for 2 to 5 turns.",
                        "tr": "Hits the foe for 2 to 5 turns.",
                    },
                    "ability:ABILITY_STENCH:description": {
                        "en": "May cause flinching.",
                        "tr": "Lässt Gegner zurückschrecken.",
                    },
                    "ability:ABILITY_OBLIVIOUS:description": {
                        "en": "Prevents attraction.",
                        "tr": "Verhindert Anziehung.",
                    },
                    "item:ITEM_SUPER_POTION:description": {
                        "en": "Restores the HP of\\na Pokémon by\\n50 points.",
                        "tr": "Füllt die KP eines\\nPokémon um\\n50 Punkte auf.",
                    },
                    "mapsec:MAPSEC_LITTLEROOT_TOWN": {"en": "LITTLEROOT TOWN", "tr": "WURZELHEIM"},
                    "trainer:TRAINER_SAWYER_1:name": {"en": "SAWYER", "tr": "BERND"},
                    "partner:PARTNER_STEVEN:name": {"en": "STEVEN", "tr": "TROY"},
                    "c_sym:src/main_menu.c:gHorizonM3Text_OakWelcome": {
                        "en": "Ah, hello there! I'm PROFESSOR OAK.\\nWelcome to the world of POKéMON!\\p",
                        "tr": "Ah, hallo! Ich bin PROF. EICH.\\nGrüße aus der „POKéMON“-Welt!\\p",
                    },
                    "c_inline:src/option_menu.c:DrawCareerOptions:0": {"en": "DIFFICULTY", "tr": "SCHWIERIGKEIT"},
                    "c_inline:src/option_menu.c:DrawCareerOptions:2": {"en": "ON", "tr": "AN"},
                    "inc:data/scripts/horizon_opening_m8.inc:HorizonM8_Text_Test": {
                        "en": "Good luck, {PLAYER}!$",
                        "tr": "Viel Glück, {PLAYER}!$",
                    },
                    "inc:data/text/match_call.inc:MatchCall_Text_Norman1": {
                        "en": "NORMAN: In RUSTBORO, there's a man\\nnamed MR. BRINEY.$",
                        "tr": "NORMAN: In METAROST gibt es einen Mann\\nnamens MR. BRACK.$",
                    },
                    "inc:data/text/match_call.inc:MatchCall_Text_Bugfix": {
                        "en": "{COLOR RED}DAISY: All done.\\nCute POKéMON.$",
                        "tr": "{COLOR RED}SARAH: Fertig!\\nSüßes POKéMON.$",
                    },
                },
            }), encoding="utf-8")

            # --strict must fail when active keys remain untranslated
            with self.assertRaisesRegex(l10n_apply.L10nApplyError, "Strict l10n check failed"):
                l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root, strict=True)

            # First apply succeeds cleanly
            receipt1 = l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root, strict=False)
            self.assertEqual(receipt1["applied"], 21)
            self.assertEqual(receipt1["graphics"], ["types/fire.png"])

            # R2 Major 4: Shared species #define macros updated cleanly without breaking line continuations
            gen2_after = (tree / "src/data/pokemon/species_info/gen_2_families.h").read_text()
            self.assertIn('.speciesName = _("Icognito"), \\', gen2_after)
            gen4_after = (tree / "src/data/pokemon/species_info/gen_4_families.h").read_text()
            self.assertIn('.speciesName = _("Moterpel"), \\', gen4_after)
            self.assertIn('.categoryName = _("Motte"), \\', gen4_after)
            self.assertIn('.speciesName = _("Arceus"), \\', gen4_after)

            # R2 Major 3: Conditional ASM .string replaces ONLY active branch; inactive branch stays untouched!
            mc_after = (tree / "data/text/match_call.inc").read_text()
            self.assertIn('.ifdef HorizonM4Enabled', mc_after)
            self.assertIn('.string "NORMAN: In METAROST gibt es einen Mann\\nnamens MR. BRACK.$"', mc_after)
            self.assertIn('.string "DAD: In RUSTBORO, there\'s a man\\n"', mc_after)
            self.assertIn('#ifdef BUGFIX @ color fix', mc_after)
            self.assertIn('.string "{COLOR RED}SARAH: Fertig!\\nSüßes POKéMON.$"', mc_after)
            self.assertIn('.string "{FONT_FEMALE}DAISY: All done.\\n"', mc_after)

            # M2: Active branches replaced cleanly; inactive branches & #if/#else/#endif preserved!
            moves_after = (tree / "src/data/moves_info.h").read_text()
            self.assertIn('"Erzeugt eine riesige Welle,\\ndie alle trifft."', moves_after)
            self.assertIn("#if B_UPDATED_MOVE_DATA >= GEN_4", moves_after)
            self.assertIn('"crashes it down on the foes."', moves_after)
            # m5: BINDING_TURNS preserved when its expansion stays present
            self.assertIn('BINDING_TURNS', moves_after)

            abilities_after = (tree / "src/data/abilities.h").read_text()
            # m5: Interleaved C comment preserved!
            self.assertIn("/* keep comment */", abilities_after)
            self.assertIn('"Verhindert Anziehung."', abilities_after)
            self.assertIn('"Blocks Attract and Taunt."', abilities_after)

            items_after = (tree / "src/data/items.h").read_text()
            self.assertIn('"60 points."', items_after)
            self.assertIn('"Füllt die KP eines\\nPokémon um\\n50 Punkte auf."', items_after)

            # m1: Steven partner updated
            self.assertIn("Name: TROY", (tree / "src/data/battle_partners.party").read_text())
            # m5: Trailing ASM '@' comment preserved!
            inc_after = (tree / "data/scripts/horizon_opening_m8.inc").read_text()
            self.assertIn('.string "Viel Glück, {PLAYER}!$" @ opening comment', inc_after)

            # M6: Idempotent re-application — applying a second time succeeds & produces identical files!
            snap1 = {
                rel: (tree / rel).read_bytes()
                for rel in (
                    "src/data/pokemon/species_info/gen_2_families.h",
                    "src/data/pokemon/species_info/gen_4_families.h",
                    "src/data/moves_info.h",
                    "src/data/abilities.h",
                    "src/data/items.h",
                    "src/option_menu.c",
                    "src/main_menu.c",
                    "src/data/battle_partners.party",
                    "data/scripts/horizon_opening_m8.inc",
                    "data/text/match_call.inc",
                )
            }
            receipt2 = l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root, strict=False)
            self.assertEqual(receipt2["applied"], 21)
            for rel, expected_bytes in snap1.items():
                self.assertEqual((tree / rel).read_bytes(), expected_bytes, f"Non-idempotent file: {rel}")

    def test_b1_event_scripts_double_and_single_colon_extraction_apply_and_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tree = _make_mini_tree(root)
            (tree / "data/event_scripts.s").write_text(
                'gText_SelectWithoutRegisteredItem::\n'
                '\t.string "An item in the BAG can be\\n"\n'
                '\t.string "registered to SELECT for easy use.$"\n\n'
                'HorizonM4Johto_FrontierText:\n'
                '\t.string "The route ahead is being prepared.\\nPlease return another day.$"\n\n'
                'HorizonM4_Text_IndigoGateRefusal::\n'
                '\t.string "Show all eight JOHTO BADGES or\\n"\n'
                '\t.string "all eight KANTO BADGES to pass.$"\n',
                encoding="utf-8",
            )
            out_dir = root / "extracted"
            l10n_extract.write_catalogs(tree, out_dir, lang="de")

            hs = json.loads((out_dir / "hoenn_scripts.json").read_text())["entries"]
            cp = json.loads((out_dir / "campaign_py.json").read_text())["entries"]
            self.assertIn("inc:data/event_scripts.s:gText_SelectWithoutRegisteredItem", hs)
            self.assertIn("inc:data/event_scripts.s:HorizonM4Johto_FrontierText", cp)
            self.assertIn("inc:data/event_scripts.s:HorizonM4_Text_IndigoGateRefusal", cp)

            # Build full strict overlay for the synthetic tree, then verify omitting any event_scripts.s key fails strict!
            all_spans = l10n_extract.extract_all(tree, lang="de")
            full_entries = {sp.key: {"en": sp.en, "tr": sp.en} for sp in all_spans}
            full_entries["inc:data/event_scripts.s:gText_SelectWithoutRegisteredItem"]["tr"] = (
                "Ein Item im BEUTEL kann auf\\nSELECT gelegt werden.$"
            )
            full_entries["inc:data/event_scripts.s:HorizonM4Johto_FrontierText"]["tr"] = (
                "Die Route voraus wird noch\\nvorbereitet.$"
            )
            full_entries["inc:data/event_scripts.s:HorizonM4_Text_IndigoGateRefusal"]["tr"] = (
                "Zeige alle acht JOHTO-ORDEN.$"
            )
            l10n_root = root / "l10n"
            (l10n_root / "de").mkdir(parents=True)

            # Omitting single-colon HorizonM4Johto_FrontierText MUST fail strict mode
            partial = dict(full_entries)
            partial.pop("inc:data/event_scripts.s:HorizonM4Johto_FrontierText")
            (l10n_root / "de/all.json").write_text(json.dumps({"entries": partial}), encoding="utf-8")
            with self.assertRaisesRegex(l10n_apply.L10nApplyError, "Strict l10n check failed"):
                l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root, strict=True)

            # Full strict overlay succeeds and preserves BOTH '::' and ':' label styles verbatim!
            (l10n_root / "de/all.json").write_text(json.dumps({"entries": full_entries}), encoding="utf-8")
            receipt = l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root, strict=True)
            self.assertEqual(receipt["applied"], len(full_entries))
            after = (tree / "data/event_scripts.s").read_text(encoding="utf-8")
            self.assertIn("gText_SelectWithoutRegisteredItem::\n", after)
            self.assertIn("HorizonM4Johto_FrontierText:\n", after)
            self.assertNotIn("HorizonM4Johto_FrontierText::", after)
            self.assertIn("HorizonM4_Text_IndigoGateRefusal::\n", after)
            self.assertIn('Ein Item im BEUTEL kann auf\\nSELECT gelegt werden.$', after)
            self.assertIn('Die Route voraus wird noch\\nvorbereitet.$', after)
            self.assertIn('Zeige alle acht JOHTO-ORDEN.$', after)

    def test_m1_german_pokedex_alphabetical_order_and_alt_species_header(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp) / "tree"
            (tree / "include/constants").mkdir(parents=True)
            (tree / "src/data/pokemon").mkdir(parents=True)
            (tree / "graphics/fonts").mkdir(parents=True)
            _write_synthetic_charmap_and_fonts(tree, include_german_quote=True)

            (tree / "include/constants/pokedex.h").write_text(
                "enum NationalDexOrder {\n"
                "    NATIONAL_DEX_NONE,\n"
                "    NATIONAL_DEX_NIDORAN_F,\n"
                "    NATIONAL_DEX_NIDORAN_M,\n"
                "    NATIONAL_DEX_ABRA,\n"
                "    NATIONAL_DEX_CHIKORITA,\n"
                "    NATIONAL_DEX_AIPOM,\n"
                "    NATIONAL_DEX_UNOWN,\n"
                "    NATIONAL_DEX_ABOMASNOW,\n"
                "    NATIONAL_DEX_ARCEUS,\n"
                "};\n",
                encoding="utf-8",
            )
            weight_and_height = (
                "\nconst u16 gPokedexOrder_Weight[] =\n{\n"
                "    NATIONAL_DEX_ABRA,\n"
                "    NATIONAL_DEX_ABOMASNOW,\n"
                "};\n\n"
                "const u16 gPokedexOrder_Height[] =\n{\n"
                "    NATIONAL_DEX_ABRA,\n"
                "    NATIONAL_DEX_ABOMASNOW,\n"
                "};\n"
            )
            (tree / "src/data/pokemon/pokedex_orders.h").write_text(
                "// Only list base species here.\n"
                "const u16 gPokedexOrder_Alphabetical[] =\n{\n"
                "    NATIONAL_DEX_ABOMASNOW,\n"
                "    NATIONAL_DEX_ABRA,\n"
                "    NATIONAL_DEX_AIPOM,\n"
                "    NATIONAL_DEX_ARCEUS,\n"
                "    NATIONAL_DEX_CHIKORITA,\n"
                "    NATIONAL_DEX_NIDORAN_M,\n"
                "    NATIONAL_DEX_NIDORAN_F,\n"
                "    NATIONAL_DEX_UNOWN,\n"
                "#if 0\n"
                "    NATIONAL_DEX_INACTIVE_PLACEHOLDER,\n"
                "#endif\n"
                "};\n" + weight_and_height,
                encoding="utf-8",
            )
            overlays = {
                "species:SPECIES_ABOMASNOW:speciesName": l10n_apply.OverlayEntry("Rexblisar", "Abomasnow", "species.json"),
                "species:SPECIES_ABRA:speciesName": l10n_apply.OverlayEntry("Abra", "Abra", "species.json"),
                "species:SPECIES_AIPOM:speciesName": l10n_apply.OverlayEntry("Griffel", "Aipom", "species.json"),
                "species:SPECIES_CHIKORITA:speciesName": l10n_apply.OverlayEntry("Endivie", "Chikorita", "species.json"),
                "species:SPECIES_NIDORAN_F:speciesName": l10n_apply.OverlayEntry("Nidoran♀", "Nidoran♀", "species.json"),
                "species:SPECIES_NIDORAN_M:speciesName": l10n_apply.OverlayEntry("Nidoran♂", "Nidoran♂", "species.json"),
                "species:UNOWN_MISC_INFO:speciesName": l10n_apply.OverlayEntry("Icognito", "Unown", "species.json"),
                "species:ARCEUS_SPECIES_INFO:speciesName": l10n_apply.OverlayEntry("Arceus", "Arceus", "species.json"),
            }

            # Verify German DIN 5007-1 collation rules directly
            self.assertEqual(l10n_apply.german_din5007_1_sort_key("Äpfel-Öl Übung ß"), "APFELOLUBUNGSS")

            count = l10n_apply.apply_pokedex_alphabetical_order(tree, overlays)
            self.assertEqual(count, 8)
            after = (tree / "src/data/pokemon/pokedex_orders.h").read_text(encoding="utf-8")
            alpha_body = re.search(
                r"const u16 gPokedexOrder_Alphabetical\[\]\s*=\s*\{(.*?)\};", after, re.S
            ).group(1)
            # Active entries sorted strictly by German name + National Dex tie-breaker!
            active_only = re.sub(r"#if 0.*?#endif", "", alpha_body, flags=re.S)
            order = re.findall(r"\bNATIONAL_DEX_[A-Z0-9_]+\b", active_only)
            self.assertEqual(order, [
                "NATIONAL_DEX_ABRA",
                "NATIONAL_DEX_ARCEUS",
                "NATIONAL_DEX_CHIKORITA",
                "NATIONAL_DEX_AIPOM",
                "NATIONAL_DEX_UNOWN",
                "NATIONAL_DEX_NIDORAN_F",
                "NATIONAL_DEX_NIDORAN_M",
                "NATIONAL_DEX_ABOMASNOW",
            ])
            # Inactive #if block and Weight/Height tables preserved verbatim!
            self.assertIn("#if 0\n    NATIONAL_DEX_INACTIVE_PLACEHOLDER,\n#endif", after)
            self.assertTrue(after.endswith(weight_and_height))

            # M2: Verify ROM-only alt species header emits DE names on EN and EN names on DE (omitting identical Abra/Arceus)
            en_meta = l10n_species_m5.install(tree, lang="en")
            en_hdr = (tree / "include/horizon_alt_species_names.h").read_text(encoding="utf-8")
            self.assertEqual(en_meta["alt_lang"], "de")
            self.assertIn("[NATIONAL_DEX_CHIKORITA]", en_hdr)
            self.assertNotIn("[NATIONAL_DEX_ABRA]", en_hdr)
            de_meta = l10n_species_m5.install(tree, lang="de")
            de_hdr = (tree / "include/horizon_alt_species_names.h").read_text(encoding="utf-8")
            self.assertEqual(de_meta["alt_lang"], "en")
            self.assertIn("[NATIONAL_DEX_CHIKORITA]", de_hdr)
            self.assertNotEqual(en_hdr, de_hdr)

    def test_apply_rejects_unknown_keys_source_drift_and_invalid_compiled_strings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tree = _make_mini_tree(root)
            l10n_root = root / "l10n"
            (l10n_root / "de").mkdir(parents=True)

            # Unknown key rejected
            (l10n_root / "de/bad.json").write_text(json.dumps({
                "entries": {"c_sym:src/nope.c:Nonexistent": {"tr": "Hallo"}}
            }))
            with self.assertRaisesRegex(l10n_apply.L10nApplyError, "unknown key"):
                l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root)

            # m6: Source drift rejected loudly
            (l10n_root / "de/bad.json").write_text(json.dumps({
                "entries": {
                    "c_sym:src/strings.c:gText_MenuSave": {"en": "DIFFERENT EN TEXT", "tr": "SPEICHERN"}
                }
            }))
            with self.assertRaisesRegex(l10n_apply.L10nApplyError, "Source drift"):
                l10n_apply.apply_localization(tree, "de", l10n_root=l10n_root)

            # M7: Invalid compiled representations rejected in l10n_apply
            for label, key, en_val, bad_tr, pattern in (
                ("internal $ in inc", "inc:data/scripts/horizon_m14.inc:HorizonM14_Test_Intro", "Let us battle!$", "A$B$", "internal '\\$'"),
                ("missing trailing $ in inc", "inc:data/scripts/horizon_m14.inc:HorizonM14_Test_Intro", "Let us battle!$", "A$B", "must end with '\\$'"),
                ("stray $ in C", "c_sym:src/strings.c:gText_MenuSave", "SAVE", "SPEICHERN$", "stray '\\$'"),
                ("escaped quote", "c_sym:src/strings.c:gText_MenuSave", "SAVE", r"\"SAVE\"", "double quote"),
                ("escaped backslash", "c_sym:src/strings.c:gText_MenuSave", "SAVE", r"A\\B", "unmapped backslash"),
                ("raw newline", "c_sym:src/strings.c:gText_MenuSave", "SAVE", "LINE1\nLINE2", "raw newline"),
            ):
                with self.subTest(label=label):
                    (l10n_root / "de/bad.json").write_text(json.dumps({
                        "entries": {key: {"en": en_val, "tr": bad_tr}}
                    }))
                    with self.assertRaisesRegex(l10n_apply.L10nApplyError, pattern):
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

    def test_charmap_accepts_german_quote_and_umlauts_and_unpatched_tree_fallback(self):
        self.assertEqual(self.env.charmap["„"], 0x18)
        self.assertEqual(self.env.glyph_width("FONT_NORMAL", "„"), 6)
        self.assertEqual(l10n_lint.validate_charmap("„ÄÖÜäöüß Éé“", self.env), [])
        self.assertEqual(l10n_lint.validate_charmap("Preis: 5 € – gratis", self.env), ["€", "–"])

        # m2: Unpatched tree without '„' in charmap.txt still resolves '„' at 0x18 with width[0xB2]
        with tempfile.TemporaryDirectory() as tmp:
            unpatched = _make_mini_tree(Path(tmp), install_quote=False)
            self.assertNotIn("'„'", (unpatched / "charmap.txt").read_text())
            env_unpatched = l10n_lint.load_font_env(unpatched)
            self.assertEqual(env_unpatched.charmap["„"], 0x18)
            self.assertEqual(env_unpatched.glyph_width("FONT_NORMAL", "„"), 6)
            self.assertEqual(env_unpatched.glyph_width("FONT_SMALL", "„"), 5)

        # m2: Built-in asset-free default_font_env() also knows '„'
        default_env = l10n_lint.default_font_env()
        self.assertEqual(default_env.charmap["„"], 0x18)
        self.assertEqual(default_env.glyph_width("FONT_NORMAL", "„"), 6)

    def test_m7_strict_terminators_escapes_and_raw_newlines(self):
        # A$B$ and A$B MUST fail for ASM .string
        for bad in ("A$B$", "A$B", "AB"):
            issues = l10n_lint.lint_entry(
                "inc1", {"kind": "inc_string", "en": "Hello$", "tr": bad}, self.env
            )
            self.assertTrue(any(i.code == "terminator_error" for i in issues), f"Expected terminator_error for {bad!r}: {issues}")

        # Stray $ in C string MUST fail
        c_stray = l10n_lint.lint_entry("c1", {"kind": "c_symbol", "en": "Hello", "tr": "Hallo$"}, self.env)
        self.assertTrue(any(i.code == "terminator_error" for i in c_stray))

        # Unmapped escapes (\", \\) and raw newlines MUST fail
        for bad in (r'\"Hallo\"', r"Foo\\Bar", "Zeile 1\nZeile 2"):
            issues = l10n_lint.lint_entry("esc", {"kind": "c_symbol", "en": "Hi", "tr": bad}, self.env)
            self.assertTrue(any(i.code == "unmapped_char" for i in issues), f"Expected unmapped_char for {bad!r}: {issues}")

    def test_m5_exact_struct_byte_cap_boundaries(self):
        # Exact boundary test: limit = PASS, limit + 1 = FAIL for every fixed-size container
        expected_caps = {
            "species_name": 10,
            "species_category": 12,
            "move_name": 16,
            "ability_name": 16,
            "item_name": 20,
            "item_plural_name": 22,
            "berry_name": 6,
            "decor_name": 15,
            "type_name": 8,
            "trainer_class": 12,
            "trainer_name": 10,
            "world_map_line": 31,
            "career_line": 31,
        }
        for container, cap in expected_caps.items():
            with self.subTest(container=container, cap=cap):
                self.assertEqual(l10n_lint.CONTAINER_BYTE_CAPS[container], cap)
                at_limit = l10n_lint.lint_entry("ok", {"container": container, "tr": "A" * cap}, self.env)
                self.assertEqual(at_limit, [], f"Expected PASS at {cap} B for {container}: {at_limit}")
                over_limit = l10n_lint.lint_entry("bad", {"container": container, "tr": "A" * (cap + 1)}, self.env)
                self.assertTrue(
                    any(i.code == "byte_overflow" for i in over_limit),
                    f"Expected byte_overflow at {cap + 1} B for {container}",
                )

        # R2 Minor 6: "Twice-Spiced Radishes" (21 B) passes item_plural_name (22 B) while failing item_name (20 B)
        self.assertEqual(
            l10n_lint.lint_entry("pl_ok", {"container": "item_plural_name", "tr": "Twice-Spiced Radishes"}, self.env),
            [],
        )
        item_singular_fail = l10n_lint.lint_entry("sg_bad", {"container": "item_name", "tr": "Twice-Spiced Radishes"}, self.env)
        self.assertTrue(any(i.code == "byte_overflow" for i in item_singular_fail))

    def test_m4_assembled_buffer_validation_catches_world_map_and_career_overflow(self):
        # Extract full ui_horizon catalog from synthetic tree and verify:
        # 1) Missing required rule keys FAIL loudly (never silently substitute English literals!)
        # 2) Astra's Major 1 probe: translating "  BADGES " to 25 ASCII chars MUST fail assembled_byte_overflow!
        # 3) Astra's Major 2 probe: translating HorizonM5_FormatCareerSummary:12 ("   SINNOH ") to 13 ASCII chars
        #    MUST fail career.EARNED with assembled_byte_overflow (without touching ordinal 6 / HOENN_SINNOH)!
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "extracted"
            l10n_extract.write_catalogs(self.tree, out_dir, lang="en")
            ui_path = out_dir / "ui_horizon.json"
            base_data = json.loads(ui_path.read_text(encoding="utf-8"))

            # Baseline EN catalog passes cleanly
            _checked, base_issues = l10n_lint.lint_catalog_file(ui_path, self.env)
            self.assertEqual(base_issues, [])

            # Missing key in assembled_buffers / build_ui_horizon_metadata MUST fail loudly!
            incomplete = dict(base_data["entries"])
            incomplete.pop("c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatWorldMapStatus:9")
            with self.assertRaisesRegex(ValueError, "Unresolved ui_horizon"):
                l10n_extract.build_ui_horizon_metadata(incomplete)

            bad_ref_path = Path(tmp) / "missing_key.json"
            bad_ref_data = json.loads(json.dumps(base_data))
            bad_ref_data["entries"].pop("c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatWorldMapStatus:9")
            bad_ref_path.write_text(json.dumps(bad_ref_data), encoding="utf-8")
            _, missing_issues = l10n_lint.lint_catalog_file(bad_ref_path, self.env)
            self.assertTrue(
                any(i.code == "unresolved_rule_key" for i in missing_issues),
                f"Expected unresolved_rule_key, got {missing_issues}",
            )

            # Major 1 probe: translating "  BADGES " (HorizonM5_FormatWorldMapStatus:9) to 25 ASCII chars MUST fail!
            m1_path = Path(tmp) / "m1_badges_overflow.json"
            m1_data = json.loads(json.dumps(base_data))
            m1_data["entries"]["c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatWorldMapStatus:9"]["tr"] = "B" * 25
            m1_path.write_text(json.dumps(m1_data), encoding="utf-8")
            _, m1_issues = l10n_lint.lint_catalog_file(m1_path, self.env)
            m1_codes = {(i.code, i.key) for i in m1_issues}
            self.assertIn(("assembled_byte_overflow", "world_map.title.JOHTO"), m1_codes)
            self.assertIn(("assembled_byte_overflow", "world_map.title.SINNOH"), m1_codes)

            # Major 2 probe: translating HorizonM5_FormatCareerSummary:12 to 13 ASCII chars MUST fail career.EARNED!
            m2_path = Path(tmp) / "m2_sinnoh_ord12_overflow.json"
            m2_data = json.loads(json.dumps(base_data))
            m2_data["entries"]["c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatCareerSummary:12"]["tr"] = "S" * 13
            m2_path.write_text(json.dumps(m2_data), encoding="utf-8")
            _, m2_issues = l10n_lint.lint_catalog_file(m2_path, self.env)
            m2_codes = {(i.code, i.key) for i in m2_issues}
            self.assertIn(("assembled_byte_overflow", "career.EARNED"), m2_codes)
            self.assertNotIn(("assembled_byte_overflow", "career.HOENN_SINNOH"), m2_codes)

            # INDIGO landmark 31 B & TARGET 30 B still overflow assembled buffers
            m4_path = Path(tmp) / "m4_indigo_target.json"
            m4_data = json.loads(json.dumps(base_data))
            m4_data["entries"]["c_enum:src/horizon/horizon_gba_m5.c:HORIZON_M5_LANDMARK_INDIGO"]["tr"] = "A" * 31
            m4_data["entries"]["c_inline:src/horizon/horizon_gba_m5.c:HorizonM5_FormatCareerSummary:7"]["tr"] = "B" * 30
            m4_path.write_text(json.dumps(m4_data), encoding="utf-8")
            _, m4_issues = l10n_lint.lint_catalog_file(m4_path, self.env)
            m4_codes = {(i.code, i.key) for i in m4_issues}
            self.assertIn(("assembled_byte_overflow", "world_map.title.INDIGO"), m4_codes)
            self.assertIn(("assembled_byte_overflow", "career.TARGET"), m4_codes)

    def test_journal_widths_include_back_key_gap_and_three_digit_title_count(self):
        catalog = json.loads((ROOT / "l10n/de/ui_horizon.json").read_text())
        rows = {e["symbol"]: e for e in catalog["entries"].values() if e["symbol"].startswith("sJournal")}
        self.assertTrue(rows)
        self.assertTrue(all(e["container"] == ("journal_status" if name.startswith("sJournalStatus")
                                               else "journal_next") for name, e in rows.items()))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "journal.json"
            for symbol, field, width in (("sJournalStatusTitles", "tr", 146),
                                         ("sJournalStatusLeagueWon", "en", 184),
                                         ("sJournalNextCollect4Badges", "tr", 225)):
                with self.subTest(symbol=symbol):
                    old = rows[symbol][field]
                    rows[symbol][field] = "W" * (width // self.env.glyph_width("FONT_SMALL", "W"))
                    path.write_text(json.dumps(catalog))
                    _, issues = l10n_lint.lint_catalog_file(path, self.env)
                    self.assertTrue(any(i.code == "world_map_row_overflow" and symbol in i.key for i in issues))
                    rows[symbol][field] = old

    def test_multi_font_pixel_limits_placeholder_bounds_and_world_map_rows(self):
        # R2 Minor 5: Conservative placeholder bounds match real engine maxima
        self.assertEqual(l10n_lint.measure_line_px("{REGION}", "FONT_NORMAL", self.env), 78)
        self.assertEqual(l10n_lint.measure_line_px("{B_CURRENT_MOVE}", "FONT_NORMAL", self.env), 96)
        self.assertGreaterEqual(l10n_lint.measure_line_px("{B_LAST_ITEM}", "FONT_NORMAL", self.env), 112)
        self.assertGreaterEqual(l10n_lint.measure_line_px("{B_LAST_ABILITY}", "FONT_NORMAL", self.env), 84)
        self.assertGreaterEqual(l10n_lint.measure_line_px("{B_TRAINER1_NAME_WITH_CLASS}", "FONT_NORMAL", self.env), 138)
        self.assertGreaterEqual(l10n_lint.measure_line_px("{B_TRAINER2_NAME_WITH_CLASS}", "FONT_NORMAL", self.env), 138)
        self.assertGreaterEqual(l10n_lint.measure_line_px("{STR_VAR_1}", "FONT_NORMAL", self.env), 112)

        # R2 Minor 5 regression: 215 px battle-message probe (107 px "Unremarkable Teacup" + 108 px suffix = 215 px > 208 px)
        # MUST fail battle_message pixel_overflow (previously passed at 96 + 108 = 204 px!).
        probe_item = l10n_lint.lint_entry(
            "bm_item_215",
            {"container": "battle_message", "tr": "{B_LAST_ITEM} " + "A" * 17 + "   "},  # 107 + 3 + 102 + 9 = 221/215 px
            self.env,
        )
        self.assertTrue(any(i.code == "pixel_overflow" for i in probe_item), f"Expected overflow: {probe_item}")
        # Exact 108 px suffix (" " + 17*'A' + " " = 3 + 102 + 3 = 108 px; actual "Unremarkable Teacup" 107 + 108 = 215 px)
        probe_215 = l10n_lint.lint_entry(
            "bm_exact_215",
            {"container": "battle_message", "tr": "{B_LAST_ITEM} " + "A" * 17 + " "},
            self.env,
        )
        self.assertTrue(any(i.code == "pixel_overflow" for i in probe_215), f"Expected 215 px probe overflow: {probe_215}")
        # Ability & trainer-with-class overflow probes
        probe_ability = l10n_lint.lint_entry(
            "bm_ability",
            {"container": "battle_message", "tr": "{B_LAST_ABILITY} " + "A" * 21},
            self.env,
        )
        self.assertTrue(any(i.code == "pixel_overflow" for i in probe_ability))
        probe_trainer = l10n_lint.lint_entry(
            "bm_trainer",
            {"container": "battle_message", "tr": "{B_TRAINER1_NAME_WITH_CLASS} " + "A" * 14},
            self.env,
        )
        self.assertTrue(any(i.code == "pixel_overflow" for i in probe_trainer))
        # R3 Minor: 12-char Pokémon nickname (72 px unprefixed, 144 px prefixed)
        probe_nick = l10n_lint.lint_entry(
            "bm_nick_12",
            {"container": "battle_message", "tr": "Zeig ihnen, was du kannst, {B_PLAYER_MON1_NAME}!"},
            self.env,
        )
        self.assertTrue(any(i.code == "pixel_overflow" for i in probe_nick), f"Expected 12-char nickname overflow: {probe_nick}")
        probe_prefixed_nick = l10n_lint.lint_entry(
            "bm_prefixed_nick_12",
            {"container": "battle_message", "tr": "{B_ATK_NAME_WITH_PREFIX} " + "A" * 12},
            self.env,
        )
        self.assertTrue(any(i.code == "pixel_overflow" for i in probe_prefixed_nick))

        # m1 regression: move_desc enforces exact 154 px drawing area (160 - x=6)
        self.assertEqual(l10n_lint.CONTAINER_PIXEL_LIMITS["move_desc"], ("FONT_NORMAL", 154))
        move_ok_154 = l10n_lint.lint_entry(
            "move:MOVE_TEST:description",
            {"container": "move_desc", "tr": "senkt aber stark den Sp.-Ang."},  # exact 154 px
            self.env,
        )
        self.assertEqual(move_ok_154, [])
        move_over_155 = l10n_lint.lint_entry(
            "move:MOVE_TEST:description",
            {"container": "move_desc", "tr": "Entfacht Blättersturm, senkt"},  # 155 px > 154 px
            self.env,
        )
        self.assertTrue(
            any(i.code == "pixel_overflow" for i in move_over_155),
            f"Expected 155 px move_desc to fail 154 px cap: {move_over_155}",
        )

        # m5 regression: {PP} -> AP substitution is scoped strictly to sMovesPPLayout
        pp_key = "c_sym:src/pokemon_summary_screen.c:sMovesPPLayout"
        self.assertEqual(
            l10n_lint.lint_entry(
                pp_key,
                {"en": "{PP}{DYNAMIC 0}/{DYNAMIC 1}", "tr": "AP{DYNAMIC 0}/{DYNAMIC 1}"},
                self.env,
            ),
            [],
        )
        # Deleting {PP} without replacing by AP MUST fail!
        pp_deleted = l10n_lint.lint_entry(
            pp_key,
            {"en": "{PP}{DYNAMIC 0}/{DYNAMIC 1}", "tr": "{DYNAMIC 0}/{DYNAMIC 1}"},
            self.env,
        )
        self.assertTrue(any(i.code == "placeholder_mismatch" for i in pp_deleted))
        # Duplicating {PP} MUST fail!
        pp_dup = l10n_lint.lint_entry(
            pp_key,
            {"en": "{PP}{DYNAMIC 0}/{DYNAMIC 1}", "tr": "{PP}{PP}{DYNAMIC 0}/{DYNAMIC 1}"},
            self.env,
        )
        self.assertTrue(any(i.code == "placeholder_mismatch" for i in pp_dup))
        # Unrelated key with extra or missing {PP} MUST fail!
        pp_unrelated_extra = l10n_lint.lint_entry(
            "c_sym:src/strings.c:gText_Other",
            {"en": "Hello", "tr": "{PP}Hallo"},
            self.env,
        )
        self.assertTrue(any(i.code == "placeholder_mismatch" for i in pp_unrelated_extra))
        pp_unrelated_missing = l10n_lint.lint_entry(
            "c_sym:src/strings.c:gText_Other",
            {"en": "{PP} 10", "tr": "AP 10"},
            self.env,
        )
        self.assertTrue(any(i.code == "placeholder_mismatch" for i in pp_unrelated_missing))
        # R2-3 regression: duplicated, trailing, or mixed AP+{PP} MUST fail!
        for bad_ap in (
            "APAP{DYNAMIC 0}/{DYNAMIC 1}",
            "{DYNAMIC 0}/{DYNAMIC 1}AP",
            "AP{PP}{DYNAMIC 0}/{DYNAMIC 1}",
        ):
            with self.subTest(bad_ap=bad_ap):
                bad_res = l10n_lint.lint_entry(
                    pp_key,
                    {"en": "{PP}{DYNAMIC 0}/{DYNAMIC 1}", "tr": bad_ap},
                    self.env,
                )
                self.assertTrue(any(i.code == "placeholder_mismatch" for i in bad_res), bad_res)

        # R2-1 regression: Wish ({B_BUFF1} carries B_BUFF_MON_NICK_WITH_PREFIX = 144 px)
        wish_key = "c_inline:src/battle_message.c:STRINGID_COUNT:135"
        wish_over = l10n_lint.lint_entry(
            wish_key,
            {
                "container": "battle_message",
                "en": "{B_BUFF1}'s wish came true!",
                "tr": "Der Wunsch von {B_BUFF1}\\ngeht in Erfüllung!",
            },
            self.env,
        )
        self.assertTrue(any(i.code == "pixel_overflow" for i in wish_over), wish_over)
        wish_ok = l10n_lint.lint_entry(
            wish_key,
            {
                "container": "battle_message",
                "en": "{B_BUFF1}'s wish came true!",
                "tr": "Der Wunsch von\\n{B_BUFF1}\\lgeht in Erfüllung!",
            },
            self.env,
        )
        self.assertEqual(wish_ok, [])

        # Dialogue <= 208 px
        self.assertEqual(l10n_lint.lint_entry("d1", {"container": "dialogue", "tr": "Willkommen in Alabastia!"}, self.env), [])
        too_wide = l10n_lint.lint_entry("d2", {"container": "dialogue", "tr": "W" * 36}, self.env)
        self.assertTrue(any(i.code == "pixel_overflow" for i in too_wide))

        # Regional banner <= 54 px in FONT_SHORT_NARROW
        self.assertEqual(l10n_lint.lint_entry("b1", {"container": "regional_banner", "tr": "JOHTO"}, self.env), [])
        bad_banner = l10n_lint.lint_entry("b2", {"container": "regional_banner", "tr": "SINNOH-KARTE"}, self.env)
        self.assertTrue(any(i.code == "pixel_overflow" for i in bad_banner))

        # Combined World Map rows <= 218 px
        self.assertEqual(l10n_lint.lint_world_map_pairs([("ok", "OLIVIANA OK", "A: KARTE  B: ZURÜCK")], self.env), [])
        bad_wm = l10n_lint.lint_world_map_pairs(
            [("overflow", "GRAPHITPORT OK  HOENN OK", "A: KARTE  B: ZURÜCK")], self.env
        )
        self.assertTrue(any(i.code == "world_map_row_overflow" for i in bad_wm))

    def test_n2_strict_glossary_enforced_in_single_file_and_directory_modes(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "glossary.json").write_text(json.dumps({
                "schema_version": 1,
                "terms": {"Difficulty": "Schwierigkeit"},
            }), encoding="utf-8")
            cat = d / "sample.json"
            cat.write_text(json.dumps({
                "schema_version": 1,
                "entries": {
                    "k1": {"en": "Choose Difficulty", "tr": "Wähle Difficulty"}
                },
            }), encoding="utf-8")

            # Single-file mode WITHOUT --strict-glossary -> warning only (exit 0)
            rc_warn = l10n_lint.main([str(cat), "--tree", str(self.tree)])
            self.assertEqual(rc_warn, 0)
            # Single-file mode WITH --strict-glossary -> promoted to error (exit 1)!
            rc_strict_file = l10n_lint.main([str(cat), "--tree", str(self.tree), "--strict-glossary"])
            self.assertEqual(rc_strict_file, 1)
            # Directory mode WITH --strict-glossary -> error (exit 1)!
            rc_strict_dir = l10n_lint.main([str(d), "--tree", str(self.tree), "--strict-glossary"])
            self.assertEqual(rc_strict_dir, 1)

    def test_real_de_smoke_catalog_and_glossary_pass_lint_both_modes(self):
        checked, issues = l10n_lint.lint_directory(ROOT / "l10n/de", self.env, strict_glossary=True)
        self.assertGreaterEqual(checked, 15)
        self.assertEqual(issues, [], f"Unexpected l10n/de lint issues: {issues}")
        # Also passes with built-in asset-free default_font_env()!
        checked_def, issues_def = l10n_lint.lint_directory(
            ROOT / "l10n/de", l10n_lint.default_font_env(), strict_glossary=True
        )
        self.assertEqual(checked_def, checked)
        self.assertEqual(issues_def, [])


class SharedPrepAndBuildSafetyTests(unittest.TestCase):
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

    def test_dialogue_supports_german_quote_and_raised_placeholder_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = _make_mini_tree(Path(tmp))
            dlg = kanto_living_m5.Dialogue(tree)
            self.assertIn("„", dlg.glyph)
            self.assertEqual(dlg.width("{PKMN}"), 11)
            self.assertEqual(dlg.width("{STR_VAR_1}"), 84)
            self.assertEqual(dlg.width("{STR_VAR_2}"), 84)
            self.assertEqual(dlg.width("{STR_VAR_3}"), 84)
            self.assertEqual(dlg.width("{PLAYER}"), 42)
            self.assertEqual(dlg.width("{RIVAL}"), 42)
            self.assertEqual(dlg.width("{REGION}"), 78)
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
            self.assertLessEqual(en_counts["coast"], 448)
            self.assertEqual(en_counts["coast"], de_counts["coast"])
            self.assertEqual((tree / "graphics/horizon_title/coast.bin").stat().st_size, 2048)
            self.assertLessEqual(max(en_counts.values()), 512)
            self.assertLessEqual(max(de_counts.values()), 512)
            self.assertNotEqual(en_logo, de_logo)

    @unittest.skipUnless(HAS_PIL, "Pillow required for the card atlas")
    def test_career_card_atlas_and_text_widths(self):
        from tools.ds_to_gba import career_card_m5

        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp)
            (tree / "graphics").mkdir()
            career_card_m5.install(tree)
            atlas = tree / "graphics/horizon_career/pins.4bpp"
            data = atlas.read_bytes()
            self.assertEqual(len(data), 156 * 32)
            self.assertEqual(atlas.with_suffix(".gbapal").stat().st_size, 160)
            self.assertEqual(len({data[i:i+128] for i in range(0, 4096, 128)}), 32)
            seals = [data[i:i+128] for i in range(4096, 4480, 128)]
            self.assertEqual(len(set(seals)), 3)
            for seal, required in zip(seals, ("1345ab", "1234567", "134589ef"), strict=True):
                pixels = {byte >> shift & 15 for byte in seal for shift in (0, 4)}
                self.assertTrue({int(c, 16) for c in required} <= pixels)
            # The front places seals in adjacent 2×2 tiles with no gutter.
            for left, right in zip(career_card_m5.SEALS, career_card_m5.SEALS[1:]):
                for a, b in zip(left, right, strict=True):
                    self.assertTrue(a[-1] == "." or b[0] == ".")
            career_card_m5.install(tree)
            self.assertEqual(atlas.read_bytes(), data)

        env = l10n_lint.default_font_env()
        entries = json.loads((ROOT / "l10n/de/ui_horizon.json").read_text())["entries"]
        widths = {"T=": (40, "99"), "TITLES ": (69, "255"), "/32": (40, "32"),
                  "/8": (23, "8"), "/3": (29, "3"), "SELECT: HELP": (82, "")}
        for entry in entries.values():
            en = entry["en"]
            if entry.get("symbol", "").startswith("HORIZON_DIFFICULTY_"):
                limit, suffix = 64, ""
            elif entry.get("file") == "src/trainer_card.c":
                if en.startswith("EXP "):
                    limit, suffix = 104, ""
                elif en in ("JOHTO", "KANTO", "HOENN", "SINNOH"):
                    limit, suffix = 48, ""
                else:
                    limit, suffix = widths.get(en, (204, ""))
            else:
                continue
            for lang in ("en", "tr"):
                text = entry[lang] + suffix
                self.assertLessEqual(l10n_lint.measure_line_px(text, "FONT_SMALL", env), limit, text)

    def test_career_guide_checks_each_fixed_slot_in_both_languages(self):
        env = l10n_lint.default_font_env()
        entries = json.loads((ROOT / "l10n/de/ui_horizon.json").read_text())["entries"]
        guide = {k: v for k, v in entries.items() if v["container"].startswith("guide_")}
        self.assertEqual(len(guide), 11)
        for key, entry in guide.items():
            font, limit = l10n_lint.CONTAINER_PIXEL_LIMITS[entry["container"]]
            too_long = "W" * (limit // env.glyph_width(font, "W") + 1)
            for field in ("en", "tr"):
                for value, code in ((too_long, "pixel_overflow"), (r"A\nB", "guide_line_break")):
                    with self.subTest(key=key, field=field, code=code):
                        issues = l10n_lint.lint_entry(key, {**entry, field: value}, env)
                        self.assertIn(code, {issue.code for issue in issues})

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

    def test_m8_prepare_force_rejects_protected_and_non_staging_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_root = base / "repo"
            fake_local = fake_root / ".local"
            fake_upstream = fake_local / "pokeemerald-expansion"
            fake_upstream.mkdir(parents=True)
            (fake_root / ".git").mkdir()

            # Protected targets MUST be rejected even with force=True
            for protected in (
                Path("/"),
                Path.home(),
                Path(tempfile.gettempdir()),
                fake_root,
                fake_local,
                fake_upstream,
            ):
                with self.subTest(protected=str(protected)):
                    with self.assertRaisesRegex(gba_build.BuildError, "Refusing protected"):
                        gba_build.validate_prepare_target(
                            protected, root=fake_root, local=fake_local, upstream=fake_upstream, force=True
                        )

            # Arbitrary non-empty directory without sentinel MUST be rejected with force=True
            random_dir = base / "user-files"
            random_dir.mkdir()
            (random_dir / "important.txt").write_text("keep")
            with self.assertRaisesRegex(gba_build.BuildError, gba_build.STAGING_SENTINEL):
                gba_build.validate_prepare_target(
                    random_dir, root=fake_root, local=fake_local, upstream=fake_upstream, force=True
                )

            # Directory containing .git MUST be rejected even if it somehow had a sentinel
            git_dir = base / "other-repo"
            (git_dir / ".git").mkdir(parents=True)
            (git_dir / gba_build.STAGING_SENTINEL).write_text("x")
            with self.assertRaisesRegex(gba_build.BuildError, "Refusing protected"):
                gba_build.validate_prepare_target(
                    git_dir, root=fake_root, local=fake_local, upstream=fake_upstream, force=True
                )

            # Directory with staging sentinel IS accepted with force=True
            staged = base / "staged-tree"
            staged.mkdir()
            (staged / gba_build.STAGING_SENTINEL).write_text("pokemon-horizon-staging\n")
            gba_build.validate_prepare_target(
                staged, root=fake_root, local=fake_local, upstream=fake_upstream, force=True
            )

    def test_m1_reuse_never_satisfies_strict_l10n(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            fake_local = base / "local"
            fake_upstream = fake_local / "pokeemerald-expansion"
            fake_upstream.mkdir(parents=True)
            l10n_root = base / "l10n"
            (l10n_root / "de").mkdir(parents=True)
            # Partial overlay (only 1 key translated out of many -> passes incremental, MUST fail --strict-l10n)
            (l10n_root / "de/partial.json").write_text(json.dumps({
                "entries": {"c_sym:src/strings.c:gText_MenuSave": {"en": "SAVE", "tr": "SPEICHERN"}}
            }))

            def fake_prepare_tree(tree: Path, *_args, **_kwargs) -> None:
                mini = _make_mini_tree(tree.parent / f"src_{tree.name}")
                tree.mkdir(parents=True, exist_ok=True)
                for item in mini.rglob("*"):
                    rel = item.relative_to(mini)
                    dst = tree / rel
                    if item.is_dir():
                        dst.mkdir(parents=True, exist_ok=True)
                    else:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        dst.write_bytes(item.read_bytes())

            def fake_apply_overlay(tree: Path, _root: Path, lang: str, *, strict: bool = False):
                return l10n_apply.apply_localization(tree, lang, l10n_root=l10n_root, strict=strict)

            def fake_verify_strict(tree: Path, _root: Path, lang: str):
                # Use the real verify_lang_strict logic pointed at our temporary l10n_root
                receipt_path = tree / "l10n-apply-receipt.json"
                receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
                if not receipt.get("strict"):
                    raise gba_build.BuildError("cached tree was prepared without --strict-l10n")
                l10n_apply.verify_strict_coverage(tree, lang, l10n_root=l10n_root)

            with (
                mock.patch.object(gba_build, "private_paths", return_value=(fake_upstream, fake_local)),
                mock.patch.object(gba_build, "verify_upstream"),
                mock.patch.object(gba_build, "capture", return_value="arm-none-eabi-gcc 13.0"),
                mock.patch.object(gba_build, "prepare_tree", side_effect=fake_prepare_tree),
                mock.patch.object(gba_build, "apply_lang_overlay", side_effect=fake_apply_overlay),
                mock.patch.object(gba_build, "verify_lang_strict", side_effect=fake_verify_strict),
                mock.patch.object(gba_build, "run_make"),
                mock.patch.object(gba_build, "publish"),
            ):
                # 1. Incremental --reuse DE build succeeds and populates cache
                args_inc = argparse.Namespace(
                    command="build", profile="m2a", lang="de", reuse=True, clean=False,
                    check_patches=False, strict_l10n=False,
                )
                gba_build.build(ROOT, args_inc)
                stamp = fake_local / "gba-build-cache-de/inputs.json"
                self.assertTrue(stamp.is_file())
                self.assertFalse(json.loads(stamp.read_text())["strict_l10n"])

                # 2. Subsequent --reuse --strict-l10n MUST fail (never satisfied by incremental cache!)
                args_strict = argparse.Namespace(
                    command="build", profile="m2a", lang="de", reuse=True, clean=False,
                    check_patches=False, strict_l10n=True,
                )
                with self.assertRaisesRegex(l10n_apply.L10nApplyError, "Strict l10n check failed"):
                    gba_build.build(ROOT, args_strict)

                # 3. Even if someone forged inputs.json with strict_l10n=True on a non-strict cache,
                #    verify_lang_strict still blocks it!
                gba_build.build(ROOT, args_inc)
                forged = json.loads(stamp.read_text())
                forged["strict_l10n"] = True
                stamp.write_text(json.dumps(forged, sort_keys=True))
                with self.assertRaisesRegex(gba_build.BuildError, "without --strict-l10n"):
                    gba_build.build(ROOT, args_strict)

    def test_n1_run_make_plumbs_game_language(self):
        recorded: list[list[str]] = []

        def fake_run(cmd, **_kwargs):
            recorded.append(list(cmd))

        with mock.patch.object(gba_build.subprocess, "run", side_effect=fake_run):
            args_m5 = argparse.Namespace(command="build", profile="m5", lang="de", filter=None)
            gba_build.run_make(Path("/tmp"), args_m5)
            self.assertIn("GAME_LANGUAGE=LANGUAGE_ENGLISH", recorded[-1])
            cpp_arg = [a for a in recorded[-1] if a.startswith("CPP=")][0]
            self.assertIn("-DGAME_LANGUAGE=LANGUAGE_ENGLISH", cpp_arg)
            self.assertIn("-DHORIZON_LANG_DE=1", cpp_arg)

            # Future --lang ja configuration switches GAME_LANGUAGE to LANGUAGE_JAPANESE
            with mock.patch.dict(
                gba_build.LANGUAGE_CONFIG,
                {"ja": {"cpp_defines": ("-DHORIZON_LANG_JA=1",), "game_language": "LANGUAGE_JAPANESE"}},
            ):
                args_ja = argparse.Namespace(command="build", profile="m5", lang="ja", filter=None)
                gba_build.run_make(Path("/tmp"), args_ja)
                self.assertIn("GAME_LANGUAGE=LANGUAGE_JAPANESE", recorded[-1])
                cpp_ja = [a for a in recorded[-1] if a.startswith("CPP=")][0]
                self.assertIn("-DGAME_LANGUAGE=LANGUAGE_JAPANESE", cpp_ja)

    def test_build_l10n_fingerprints_are_distinct_for_en_and_de(self):
        en_hashes = gba_build.l10n_inputs(ROOT, "en")
        de_hashes = gba_build.l10n_inputs(ROOT, "de")
        self.assertTrue(any(k.startswith("tools/l10n_") for k in en_hashes))
        # EN embeds l10n/de/species.json for cross-language EvolutionRenameMon, but no other DE catalogs/graphics.
        en_de_keys = [k for k in en_hashes if k.startswith("l10n/de/")]
        self.assertEqual(en_de_keys, ["l10n/de/species.json"])
        self.assertTrue(any(k.startswith("l10n/de/graphics/") for k in de_hashes))
        self.assertNotEqual(en_hashes, de_hashes)


if __name__ == "__main__":
    unittest.main()
