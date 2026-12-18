"""Asset-free contracts for the M5 Stadium scripts and optional linked release."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

from tools.ds_to_gba import interiors_m166 as interiors, world_championship_m5 as stadium

ROOT = Path(__file__).resolve().parents[1]


def block(source, begin, end):
    return source.split("HorizonWorld_" + begin + ":", 1)[1].split("HorizonWorld_" + end + ":", 1)[0]


class Finale(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.common = stadium.stadium_common_scripts()
        cls.arenas = [stadium.arena_scripts(i, row[1:]) for i, row in enumerate(stadium.ARENAS, 1)]

    def test_labels_and_messages(self):
        source = self.common + "".join(self.arenas) + stadium.tutor_scripts()
        labels = re.findall(r"^(HorizonWorld\w+)::?$", source, re.M)
        self.assertEqual(len(labels), len(set(labels)))
        refs = set(re.findall(r"\bHorizonWorld\w+", source))
        self.assertEqual(refs - set(labels), {"HorizonWorld_MartStock"})  # Appended with the stock table.
        for line in source.splitlines():
            if ".string" in line:
                self.assertRegex(line, r'^\s*\.string "[^"]+"$')
        with self.assertRaises(ValueError):
            stadium.stadium_widths(Mock(width=lambda line: 209), source)

    def test_envoy_and_registrar(self):
        self.assertNotIn("Target Level", block(self.common, "BoardText", "ChampionBoardText"))
        self.assertIn("Badges: {STR_VAR_1}/32", self.common)
        self.assertEqual(block(self.common, "QualificationStatusText", "RulesText").count("{STR_VAR_"), 3)
        opening = block(self.common, "StartBracket", "ActiveBracket")
        self.assertLess(opening.index("SpecialBeginBracket"), opening.index("applymovement 3"))
        self.assertLess(opening.index("AnnouncementText"), opening.index("playfanfare"))
        self.assertIn("special HealPlayerParty", block(self.common, "Forfeit", "RoundFinished"))

    def test_contender_branches(self):
        for i, ((_, *names), arena) in enumerate(zip(stadium.ARENAS, self.arenas), 1):
            self.assertIn("HorizonM5_SyncArenaObjects", arena)
            for name in names:
                branch = block(arena, name+"Battle", name+"Defended")
                for command in ("hidefollower", "playse SE_PIN", "waitmovement 1", "special HealPlayerParty",
                                "call HorizonWorld_Gate", "HorizonM5_SpecialRecordRoundWin"):
                    self.assertIn(command, branch)
                self.assertLess(branch.index("SpecialRecordRoundWin"), branch.index("call HorizonWorld_Gate"))
                self.assertNotEqual(stadium.CONTENDER_RESPECT[name], stadium.DEFENSE_RESPECT[name])
                self.assertIn(f"msgbox HorizonWorld_{name}DefenseRespect", arena)
                self.assertIn("HorizonWorld_Triumph" if i == 4 else "HorizonWorld_RoundFinished", branch)
        self.assertNotIn("HorizonWorld_RoundFinished", self.arenas[3])
        self.assertIn("call HorizonWorld_RedAside", self.arenas[3])
        aside = block(self.common, "RedAside", "Gate")
        for command in ("walk_left", "walk_right", "copyobjectxytoperm 1", "face_player"):
            self.assertIn(command, aside)

    def test_coronation_and_tribute(self):
        ceremony = block(self.common, "Ceremony", "Gifts")
        self.assertLess(ceremony.index("hidefollower"), ceremony.index("applymovement"))
        self.assertEqual([p[0] for p in stadium.PROFESSORS], ["Oak", "Elm", "Birch", "Rowan"])
        for lid, (prof, _, x, y, *_) in enumerate(stadium.PROFESSORS, 2):
            self.assertIn(f"applymovement {lid}, HorizonWorld_Cheer", ceremony)
            self.assertIn(f"waitmovement {lid}", ceremony)
            self.assertIn(f"msgbox HorizonWorld_{prof}Speech", ceremony)
            self.assertGreaterEqual(abs(7-x), 3)
            tribute = block(self.common, prof+"Tribute", prof+"Lab")
            self.assertEqual(tribute.count(f"applymovement {lid}"), 2)
            self.assertIn("{STR_VAR_1}", tribute)
        for region, name in enumerate(("Elm", "Oak", "Birch", "Rowan")):
            self.assertIn(f"case {region}, HorizonWorld_{name}Tribute", ceremony)
            self.assertIn(f"case {region}, HorizonWorld_{name}Lab", self.common)

    def test_reward_order_and_deferral(self):
        body = block(self.common, "Gifts", "ReturnFromHall")
        self.assertLess(body.index("msgbox HorizonWorld_GiftsText"), body.index("SpecialPrepareHall"))
        self.assertLess(body.index("3, HorizonWorld_RewardFull"), body.index("HorizonWorld_FirstReward"))
        self.assertIn("call_if_eq VAR_RESULT, 1, HorizonWorld_ClaimGifts", body)
        self.assertIn("call HorizonWorld_ClaimGifts", block(self.common, "LobbyGifts", "TitleDefense"))
        self.assertIn("goto HorizonWorld_Record", block(body, "DefenseCeremony", "FirstReward"))
        self.assertIn("return", block(body, "RewardFull", "CheerRight"))
        self.assertNotIn("goto HorizonWorld_Close", block(body, "RewardFull", "CheerRight"))
        self.assertNotIn("AbortOrLoseBracket", body)
        self.assertIn("Titles won: {STR_VAR_1}", body)

    def test_post_title(self):
        for _, _, _, script in stadium.PLAZA_ACTORS[1:]:
            self.assertIn(f"loadword 0, HorizonWorld_{script}ChampionText", self.common)
        for prof, *_ in stadium.PROFESSORS:
            self.assertIn(f"HorizonWorld_{prof}LabText:", self.common)
            self.assertIn(f"HorizonWorld_{prof}Greeting:", self.common)

    def test_puzzle_cancel_and_milk_cleanup(self):
        data = dict(name="Johto_"+interiors.ALPH, id=interiors.map_id(interiors.ALPH), warp_events=[], bg_events=[])
        chambers = "\n".join(interiors.chambers(data, Mock()))
        self.assertEqual(chambers.count("MULTI_B_PRESSED, HorizonM166_Release\n\tgoto_if_ne"), 4)
        src = Path(interiors.__file__).with_suffix(".inc").read_text()
        sale = src.split("HorizonM166_Sale:")[1].split("HorizonM166_Power::")[0]
        self.assertLess(sale.index("showmoneybox"), sale.index("dynmultistack"))
        self.assertLess(sale.rindex("removemoney"), sale.index("updatemoneybox"))
        self.assertEqual(sale.count("HorizonM166_End"), 1)
        self.assertIn("hidemoneybox\n\tgoto HorizonM166_End", sale)

    def test_linked_finale(self):
        base = Path(os.environ.get("HORIZON_GBA_WORK_ROOT", ROOT / ".local")) / "artifacts/gba"
        bundle = os.environ.get("HORIZON_M167_BUNDLE")
        if not bundle and (base / "latest.json").is_file():
            bundle = base / json.loads((base / "latest.json").read_text())["path"]
            if "stadium_widths" not in json.loads((bundle/"receipt.json").read_text())["conversion"].get("m5_world", {}):
                self.skipTest("Latest release predates M16.7")
        if not bundle:
            self.skipTest("No M5 release")
        with tempfile.TemporaryDirectory() as out:
            subprocess.run([sys.executable, ROOT/"tools/gba_m167_verify.py", "--bundle", bundle,
                            "--case", "audit", "--out", out], check=True, cwd=ROOT)
