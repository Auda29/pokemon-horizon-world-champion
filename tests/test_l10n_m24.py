"""Asset-free checks for Sinnoh's German Battle Zone epilogue."""
import json
from pathlib import Path
import re
import unittest

from tools import l10n_lint
from tools.ds_to_gba import sinnoh_postgame_m24 as arc, sinnoh_m94b_battlezone as zone

DE = Path(__file__).resolve().parents[1] / "l10n/de"
NAMES = dict(Barry="Barry", Flint="Ignaz", Volkner="Volkner", Mars="Mars", Jupiter="Jupiter",
             Charon="Charon", Looker="LeBelle", Buck="Avenaro", Cheryl="Raissa", Riley="Urs",
             Mira="Orisa", Marley="Charlie")


def catalog(name):
    data = json.loads((DE / f"{name}.json").read_text())
    if data["count"] != len(data["entries"]):
        raise AssertionError(f"Stale {name} count")
    return {entry["symbol"]: entry for entry in data["entries"].values()}


class GermanPostgame(unittest.TestCase):
    def test_complete_source_and_rendering(self):
        env = l10n_lint.default_font_env()
        glossary = l10n_lint.load_glossary_terms(DE / "glossary.json")
        script = Path(arc.__file__).with_suffix(".inc").read_text()
        source = {f"HorizonM24_{key}Text": line for key, line in
                  re.findall(r"^(?:ask|say|text) (\w+) (.+)$", script, re.M)}
        entries = {k: v for k, v in catalog("campaign_inc").items() if k.startswith("HorizonM24_")}
        self.assertEqual(len(source), 45)
        self.assertEqual(source.keys(), entries.keys())
        buck = "HorizonM94_BuckText"
        source[buck] = zone.QUEST_TEXT["Buck"]
        entries[buck] = catalog("campaign_py_1")[buck]
        for key, line in source.items():
            with self.subTest(key=key):
                row = entries[key]
                text = row["tr"]
                self.assertEqual(re.sub(r"\\[np]", " ", row["en"]), line + "$")
                self.assertNotEqual(row["en"], text)
                self.assertRegex(text, r"^[^$]+\$$")
                self.assertNotRegex(text, r"\\(?![np])|[{}]")
                for page in text[:-1].split(r"\p"):
                    self.assertLessEqual(page.count(r"\n"), 1)
                    self.assertTrue(all(page.split(r"\n")))
                self.assertEqual(l10n_lint.lint_entry(key, row, env, glossary=glossary), [])
                self.assertLessEqual(l10n_lint.measure_max_line_px(text, "FONT_NORMAL", env)[0], 208)
                if ": " in line:
                    speaker = line.split(": ")[0].title()
                    self.assertTrue(text.startswith(NAMES[speaker].upper() + ": "))
        for term in ("Team Galaktik", "Magmastein", "Ignaz"):
            self.assertIn(term, entries[buck]["tr"])
        for key, term in (("Mars", "Zyrus"), ("Grandpa", "Duellareal"), ("Challenge", "Überlebensareal"),
                          ("Arrest", "Internationalen Polizei"), ("Cheryl", "Ewigwald"), ("Rest", "Heiteira"),
                          ("Mira", "Orisa hat"), ("Marley", "...Arkani"), ("Late", "Bumm!")):
            self.assertIn(term, entries[f"HorizonM24_{key}Text"]["tr"])

    def test_opponents_partners_and_classes(self):
        names = catalog("hoenn_trainers")
        self.assertEqual((len(arc.TEAMS), len(arc.PARTNERS)), (10, 2))
        for symbol, (name, _, _) in (arc.TEAMS | arc.PARTNERS).items():
            with self.subTest(symbol=symbol):
                row = names[symbol]
                file = "battle_partners" if symbol in arc.PARTNERS else "trainers"
                self.assertEqual(row["file"], f"src/data/{file}.party")
                self.assertEqual((row["en"], row["tr"]), (name, NAMES[name]))
        classes = catalog("trainer_classes")
        for key, name in (("ELITE_FOUR", "Top Vier"), ("LEADER", "Arenaleiter"), ("COMMANDER", "Commander"),
                          ("PKMN_TRAINER_1", "{PKMN} Trainer"), ("RIVAL", "{PKMN} Trainer")):
            self.assertEqual(classes["TRAINER_CLASS_" + key]["tr"], name)
