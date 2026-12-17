"""Asset-free regression cases for the M5 playtest dialogue overlays."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from tools.ds_to_gba import intercepts_m5, johto_story_m5 as johto, kanto_story_m5 as kanto
from tools.ds_to_gba.kanto_living_m5 import COUNTER_STAFF
from tools.ds_to_gba import regional_services_m5 as services, sinnoh_story_m5 as sinnoh
from test_gba_m83b_kanto_story import base_campaign


class PlaytestDialogue(unittest.TestCase):
    def test_kanto_counter_staff_exemptions_are_local(self):
        # Chatter and wandering remain available to customers in the same room.
        for room in ("SilphCo_1F", "PewterCity_Museum_1F", "CeladonCity_DepartmentStore_1F",
                     "CeladonCity_Restaurant", "CeladonCity_Hotel", "CeruleanCity_BikeShop"):
            self.assertEqual(COUNTER_STAFF[room], (1,))
        for room in ("FuchsiaCity_SafariZone_Entrance", "CeladonCity_GameCorner"):
            self.assertEqual(COUNTER_STAFF[room], (1, 2))
        self.assertEqual(COUNTER_STAFF["CeladonCity_GameCorner_PrizeRoom"], (3, 4, 5))

    def test_kanto_every_grant_has_a_retry_and_breaker_precedes_switch(self):
        with tempfile.TemporaryDirectory() as work:
            campaign = base_campaign(Path(work))
        kanto.gyms(campaign)
        kanto.power_and_travel(campaign)
        kanto.rewards(campaign)
        grants = [body for body in campaign.blocks.values() if "\tgiveitem " in body]
        self.assertEqual(len(grants), 20)
        for body in grants:
            self.assertRegex(body, r"giveitem \w+\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonKanto_BagFull")
        self.assertIn("FLAG_HIDE_HORIZON_KANTO_SNORLAX", campaign.blocks["RadioDone"])
        switch = campaign.blocks["SurgeSwitch"]
        order = ["Text_Breaker", "closemessage", "SE_SWITCH", "SE_SLIDING_DOOR", "SetStoryFlag",
                 "SurgeDoors", "DrawWholeMapView", "Text_SurgeSwitch"]
        offsets = [switch.index(word) for word in order]
        self.assertEqual(offsets, sorted(offsets))

    def test_johto_offers_keep_single_delivery_and_failure_edge(self):
        for name, action in [("Flash", 4), *((row[0], row[2]) for row in johto.PICKUPS)]:
            with self.subTest(name=name):
                c = johto.Campaign.__new__(johto.Campaign)
                c.text = Mock()
                path = Path("gift.inc")
                legacy = (f"\tsetvar VAR_0x8004, {action}\n\tspecialvar VAR_0x8000, HorizonM4_JohtoGift\n"
                          "\tgiveitem VAR_0x8000\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM2b_Release\n")
                c.sources = {path: legacy}
                johto.field_offer(c, path, name, action, johto.message(name + "Gift"), "Rare Candy")
                body, original = c.sources[path].split("\t.else\n")
                self.assertEqual(original, legacy + "\t.endif\n")
                self.assertEqual(body.count("HorizonM4_JohtoGift"), 1)
                self.assertEqual(body.count("giveitem"), 1)
                for offer in ("Gift", "Candy"):
                    self.assertLess(body.index(johto.message(name + offer)), body.index("giveitem"))
                self.assertTrue(body.endswith(johto.result("FALSE", "HorizonM2b_BagFull")))

    def test_all_johto_tm_offers_name_the_reward(self):
        for name, _, tm, *_ in johto.GYMS:
            offer = johto.TM_OFFERS[name]
            self.assertIn(tm.replace("_", " "), offer.upper().replace("-", " "))
            self.assertIn("TM", offer)

    def test_interceptions_call_returning_advice_before_retreat(self):
        scenes = intercepts_m5.scenes()
        for name, helper in (("Merchant", "HorizonM84b_IceAdvice"), ("ValorNorth", "HorizonSinnoh_ValorAdvice"),
                             ("ValorSouth", "HorizonSinnoh_ValorAdvice")):
            body = scenes.split("HorizonM122_" + name + "::\n")[1].split("\tend\n")[0]
            self.assertIn(f"call {helper}\n\tclosemessage\n\tcall HorizonM122_Retreat", body)
        self.assertEqual(sinnoh.VALOR_ADVICE[0], (198, "GateRowan"))
        self.assertNotIn("GateRowan", dict(sinnoh.VALOR_ADVICE[1:]).values())

    def test_eterna_fallback_only_after_both_attempts(self):
        story = sinnoh.Story.__new__(sinnoh.Story)
        story.cast_by_map = {"TEAM_GALACTIC_ETERNA_BUILDING_4F": set()}
        story.support = lambda name: f"\tmsgbox {name}, MSGBOX_DEFAULT\n"
        script = story.completion_scene("EternaJupiter", "")
        self.assertEqual(script.count("StageActor"), 2)
        self.assertLess(script.rindex("StageActor"), script.index("msgbox EternaBikeNote"))
        self.assertLess(script.index("msgbox EternaBikeNote"), script.index("EternaBikeOwnerVisible:"))
        self.assertIn("goto HorizonSinnoh_EternaBikeOwnerExit", script)

    def test_hoenn_retry_edges_and_duplicate_notice(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            scripts = tree / "data/scripts"
            scripts.mkdir(parents=True)
            gift = scripts / "horizon_m4.inc"
            gift.write_text("\tspecialvar VAR_0x8000, HorizonM4_HoennGift\n\tgiveitem VAR_0x8000\n")
            paths = []
            for name, hook in (
                ("MossdeepCity_StevensHouse", "MossdeepCity_StevensHouse_EventScript_RetryDive::"),
                ("PetalburgCity_WallysHouse", "\tgoto_if_set FLAG_RECEIVED_HM_SURF, "
                                             "PetalburgCity_WallysHouse_EventScript_WallysDadDialogue"),
            ):
                path = tree / "data/maps" / name / "scripts.inc"
                path.parent.mkdir(parents=True)
                path.write_text(hook + "\n\tcall TryGive\n")
                paths.append(path)
            services.hoenn_gifts(tree)
            for path in paths:
                self.assertLess(path.read_text().index("msgbox HorizonM5_RetryHM"), path.read_text().index("call TryGive"))
            script = gift.read_text()
            self.assertLess(script.index("ITEM_RARE_CANDY"), script.index("msgbox HorizonM5_HoennCandy"))
            self.assertLess(script.index("msgbox HorizonM5_HoennCandy"), script.index("giveitem"))
