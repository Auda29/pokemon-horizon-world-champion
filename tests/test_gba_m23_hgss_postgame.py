"""Asset-free checks of the HGSS epilogue script, roster and save ABI."""
from itertools import product
import json
from pathlib import Path
import re
import unittest

from tools.ds_to_gba import hgss_postgame_m23 as arc
from tools.ds_to_gba.interiors_m166 import IDS as PREVIOUS
from tools.ds_to_gba.johto_story_m5 import audit_text

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(arc.__file__).with_suffix(".inc").read_text()


def shrine_destination(party, flags):
    """Follow the actual shrine dispatch until it yields to an event."""
    rows = [s.strip() for s in SCRIPT.splitlines() if s.strip()]
    pc = rows.index("HorizonM23_Shrine::") + 1
    for _ in range(32):
        row = rows[pc]
        pc += 1
        if row.startswith("setvar VAR_0x8004, "):
            key = row.split(", ")[1]
        elif row == "specialvar VAR_RESULT, HorizonM5_GetMythicalFlag":
            result = key.removeprefix("HORIZON_MYTHICAL_") in flags
        elif row == "specialvar VAR_RESULT, HorizonM5_HasEventMon":
            result = key.removeprefix("SPECIES_") in party
        elif row.startswith("goto_if_eq VAR_RESULT, "):
            _, expected, dest = row.split(", ")
            if result == (expected == "TRUE"):
                if dest in {"HorizonM186_CelebiCall", "HorizonM23_Travel"}:
                    return dest
                pc = rows.index(dest + ":") + 1
        elif row == "lockall":
            return rows[pc]
        elif not row.endswith(":"):
            raise AssertionError(row)
    raise AssertionError("Shrine script loop")


class Postgame(unittest.TestCase):
    def test_ilex_dispatch_before_and_after_each_claim(self):
        for state in product((False, True), repeat=5):
            with self.subTest(state=state):
                celebi, pichu, caught, past, claimed = state
                party = {name for name, have in zip(("CELEBI", "PICHU"), state) if have}
                flags = {name for name, have in zip(("CELEBI", "GIOVANNI_TIME_TRAVEL", "SPIKY_EARED_PICHU"),
                                                    state[2:]) if have}
                actual = shrine_destination(party, flags)
                if celebi and not past:
                    self.assertEqual(actual, "HorizonM23_Travel")
                elif (past or pichu) and not claimed:
                    self.assertIn("SPECIES_PICHU_SPIKY_EARED", actual)
                elif caught and claimed and not past:
                    self.assertIn("say TimeHint Bring Celebi", actual)
                elif caught and not claimed:
                    self.assertIn("say Hint", actual)
                else:
                    self.assertEqual(actual, "HorizonM186_CelebiCall")

    def test_flashback_reveals_father_even_after_a_background_event(self):
        scene = SCRIPT.split("HorizonM23_Past::")[1].split("HorizonM23_Return:")[0]
        self.assertIn("addobject @Father", scene)
        self.assertIn("setvar VAR_LAST_TALKED, @Father\n\ttrainerbattle_earlyrival TRAINER_GIOVANNI_TOHJO,", scene)

    def test_flashback_is_the_only_new_giovanni_context(self):
        dialogue = re.findall(r"^(?:say|ask|text) (\w+) (.+)$", SCRIPT, re.M)
        self.assertEqual(len(dialogue), len(dict(dialogue)))
        for key, text in dialogue:
            audit_text(f"HorizonM23_{key}Text", text)
            if "giovanni" in text.lower():
                self.assertTrue(key.startswith("Past"))
        for key in ("Silver", "PastImpostor", "Researcher"):
            with self.assertRaisesRegex(ValueError, "Giovanni"):
                audit_text(f"HorizonM23_{key}Text", "GIOVANNI: I'm back!")

    def test_battle_loss_and_cancel_do_not_set_receipts(self):
        self.assertEqual(SCRIPT.count("special HorizonM5_SetMythicalFlag"), 2)
        for start, branch, flag in (("Silver", "Loss", "DRAGONS_DEN_TAG"), ("Past", "Return", "GIOVANNI_TIME_TRAVEL")):
            scene = SCRIPT.split(f"HorizonM23_{start}::")[1].split(f"HorizonM23_{branch}:")[0]
            self.assertLess(scene.index(f"goto_if_ne VAR_RESULT, B_OUTCOME_WON, HorizonM23_{branch}"),
                            scene.index(f"HORIZON_MYTHICAL_{flag}\n\tspecial HorizonM5_SetMythicalFlag"))
        self.assertIn("HorizonM23_Cancel:\n\tspecial LoadPlayerParty", SCRIPT)
        self.assertIn("HorizonM23_Return:", SCRIPT.split("HorizonM23_Past::")[1].split("warpwhitefade MAP_JOHTO_ILEX_FOREST")[0])
        self.assertNotRegex(SCRIPT, r"(?i)weekday|checktime|dayofweek")

    def test_trainers_and_partner(self):
        self.assertEqual([len(t[3]) for t in arc.TEAMS.values()], [3, 3, 6, 5])
        self.assertIn("multi_2_vs_2 TRAINER_LANCE_DRAGONS_DEN, HorizonM23_LanceLossText, "
                      "TRAINER_CLAIR_DRAGONS_DEN, HorizonM23_ClairLossText, PARTNER_SILVER", SCRIPT)
        self.assertEqual([row[0] for row in arc.SILVER], ["Weavile", "Gengar", "Feraligatr"])
        self.assertEqual([row[0] for row in arc.TEAMS["TRAINER_SILVER_INDIGO_REMATCH"][3]],
                         ["Weavile", "Gengar", "Magnezone", "Alakazam", "Crobat", "Feraligatr"])
        self.assertEqual(arc.TEAMS["TRAINER_GIOVANNI_TOHJO"][1:3], ("Executive", "Leader Giovanni Frlg"))
        for *_, team in arc.TEAMS.values():
            for _, *moves in team:
                self.assertEqual(len(set(moves)), 4)

    def test_creation_and_pichu_share_retry_and_storage_handling(self):
        self.assertEqual(SCRIPT.count("specialvar VAR_RESULT, HorizonM5_GiveEventMon\n"
                                      "\tgoto_if_eq VAR_RESULT, MON_CANT_GIVE, HorizonM23_Full"), 2)
        self.assertEqual(SCRIPT.count("call HorizonM23_Pc"), 2)
        for i, name in enumerate(("Dialga", "Palkia", "Giratina")):
            self.assertIn(f"goto_if_eq VAR_RESULT, {i}, HorizonM23_{name}", SCRIPT)
            self.assertIn(f"HorizonM23_{name}:\n\tsetvar VAR_0x8004, SPECIES_{name.upper()}", SCRIPT)
        trip = SCRIPT.split("HorizonM23_Researcher::")[1].split("HorizonM23_Guide::")[0]
        self.assertIn("SPECIES_ARCEUS", trip)
        self.assertIn("HorizonM92_Researcher", trip)
        self.assertNotIn("SINJOH_CREATION", trip)

    def test_sinjoh_is_the_johto_suffix_in_both_inspectors(self):
        self.assertEqual(max(v for v in PREVIOUS.values() if v >> 8 == 78) + 1, min(arc.IDS.values()))
        self.assertEqual(arc.IDS, {"MAP_JOHTO_SINJOH_RUINS_EXTERIOR": 0x4E5A,
                                  "MAP_JOHTO_SINJOH_RUINS_MYSTRI_STAGE": 0x4E5B})
        for path in ("docs/patcher-app.js", "patcher/horizon-patcher.html"):
            literal, = re.findall(r"const continueMaps = (\[.*?\]);", (ROOT / path).read_text(), re.S)
            self.assertEqual(json.loads(literal)[78][90:], [[1436, 1, 50, 32], [1437, 1, 37, 35]])
