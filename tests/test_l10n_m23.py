"""Check the German epilogue directly against the source script."""
import json
from pathlib import Path
import re
import unittest

from tools import l10n_lint


ROOT = Path(__file__).resolve().parents[1]
DE = ROOT / "l10n/de"


def catalog(name):
    entries = json.loads((DE / f"{name}.json").read_text())["entries"]
    return {entry["symbol"]: entry for entry in entries.values()}


class GermanPostgame(unittest.TestCase):
    def test_dialogue_is_current_translated_and_fits(self):
        env = l10n_lint.default_font_env()
        glossary = l10n_lint.load_glossary_terms(DE / "glossary.json")
        script = (ROOT / "tools/ds_to_gba/hgss_postgame_m23.inc").read_text()
        entries = catalog("campaign_inc")
        for key, source in re.findall(r"^(?:say|ask|text) (\w+) (.+)$", script, re.M):
            with self.subTest(key=key):
                row = entries[f"HorizonM23_{key}Text"]
                self.assertEqual(re.sub(r"\\[np]", " ", row["en"][:-1]), source)
                if key not in ("Dialga", "Palkia", "Giratina"):
                    self.assertNotEqual(row["tr"], row["en"])
                self.assertTrue(row["tr"].endswith("$"))
                self.assertTrue(all(page.count(r"\n") <= 1 for page in row["tr"].split(r"\p")))
                self.assertEqual(l10n_lint.lint_entry(key, row, env, glossary=glossary), [])
        self.assertIn("Pichu", entries["HorizonM186_KurtText"]["tr"])
        self.assertIn("Celebi", entries["HorizonM23_TimeHintText"]["tr"])

    def test_map_and_trainer_names(self):
        maps = catalog("mapsec")
        self.assertEqual(maps["MAPSEC_JOHTO_SINJOH_RUINS"]["tr"], "Sinjoh-Ruinen")
        self.assertEqual(maps["MAPSEC_JOHTO_MYSTRI_STAGE"]["tr"], "Trysteriumaltar")
        names = catalog("hoenn_trainers")
        for symbol, expected in (("TRAINER_LANCE_DRAGONS_DEN", "Siegfried"),
                                 ("TRAINER_CLAIR_DRAGONS_DEN", "Sandra"),
                                 ("TRAINER_SILVER_INDIGO_REMATCH", "Silber"),
                                 ("TRAINER_GIOVANNI_TOHJO", "Giovanni"),
                                 ("PARTNER_SILVER", "Silber")):
            self.assertEqual(names[symbol]["tr"], expected)
