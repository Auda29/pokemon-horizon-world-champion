"""Asset-free checks for the Battle Zone script, map bindings and save ABI."""
from itertools import product
import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.ds_to_gba import sinnoh_postgame_m24 as arc, sinnoh_m94b_battlezone as zone
from tools.ds_to_gba.kanto_living_m5 import Dialogue
from tools.ds_to_gba.johto_story_m5 import audit_text

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path(arc.__file__).with_suffix(".inc").read_text()
SAVE = (ROOT / "engine/gba/include/horizon_gba_save.h").read_text()
QUEST = zone.quests(SimpleNamespace(text=lambda *args: None))
HEATRAN = zone.base.battle_script(zone.HEATRAN, SimpleNamespace(text=lambda *args: None))
STONE, MET, RETURNED, CAUGHT, HIDE = (zone.FLAGS[i] for i in (0x3023, 0x3022, 0x3024, 0x3020, 0x3021))


def run_flags(start, flags, received=False):
    """Follow the actual entry and post-arrest branches, including M94's Heatran check."""
    rows = [line.strip() for line in (SCRIPT + "\n" + HEATRAN).splitlines() if line.strip()]
    labels = {row.rstrip(":"): i+1 for i, row in enumerate(rows) if row.endswith(":")}
    pc, stack, spawned = labels[start], [], set()
    flags = set(flags)
    for _ in range(60):
        row = rows[pc]
        pc += 1
        op, _, arg = row.partition(" ")
        if op in ("end", "return") and not stack:
            return flags, spawned
        if op == "return":
            pc = stack.pop()
        elif op in ("setflag", "clearflag"):
            (flags.add if op == "setflag" else flags.discard)(arg)
        elif op in ("goto_if_set", "goto_if_unset"):
            flag, dest = arg.split(", ")
            if (flag in flags) == (op == "goto_if_set"):
                pc = labels[dest]
        elif op == "goto_if_eq":
            result, expected, dest = arg.split(", ")
            assert result == "VAR_RESULT"
            if received == (expected == "TRUE"):
                pc = labels[dest]
        elif op in ("goto", "call"):
            if op == "call":
                stack.append(pc)
            pc = labels[arg]
        elif op == "addobject":
            spawned.add(arg)
        elif not row.endswith(":") and op not in (
                "say", "msgbox", "removeobject", "closemessage", "setvar", "specialvar", "releaseall"):
            raise AssertionError(row)
    raise AssertionError("Entry did not terminate")


class SinnohPostgame(unittest.TestCase):
    def test_only_two_new_receipts_and_no_defeat_slots(self):
        bits = re.findall(r"^    HORIZON_MYTHICAL_(\w+) = (\d+),", SAVE, re.M)
        self.assertEqual([int(v) for _, v in bits], list(range(21)))
        self.assertEqual(bits[-2:], [("FIGHT_AREA_TAG", "19"), ("STARK_EPILOGUE", "20")])
        for key, value in (("BYTES", 1024), ("VERSION", 3), ("MYTHICAL_FLAGS", 479)):
            self.assertIn(f"#define HORIZON_SAVE_{key} {value}\n", SAVE)
        self.assertEqual(SCRIPT.count("special HorizonM5_SetMythicalFlag"), 2)
        self.assertNotRegex(SCRIPT, r"(?i)trainerflag|weekday|dayofweek|checktime")
        header = (ROOT / "engine/gba/include/horizon_gba_trainer_ids.h").read_text()
        ids = dict(re.findall(r"^#define (TRAINER_\w+) (\d+)$", header, re.M))
        self.assertEqual([int(ids[t]) for t in arc.TEAMS], list(range(3156, 3166)))

    def test_tag_selection_and_retry(self):
        for state in (True, False):
            for label, hidden in (("Fight", state), ("Survival", not state)):
                flags, _ = run_flags(f"HorizonM24_{label}Entry", {"FLAG_TEMP_2"}, state)
                self.assertEqual("FLAG_TEMP_2" in flags, hidden)
        self.assertIn("special LoadPlayerParty\n\tsetvar VAR_RESULT, FALSE", SCRIPT)
        self.assertIn("goto_if_lt VAR_RESULT, 3, HorizonM24_TooFew", SCRIPT)
        for tag, bit in (("Barry", "FIGHT_AREA_TAG"), ("Stark", "STARK_EPILOGUE")):
            scene = SCRIPT.split(f"HorizonM24_{tag}::")[1].split("special HorizonM5_SetMythicalFlag")[0]
            self.assertIn("goto_if_eq VAR_RESULT, NO, HorizonM24_End", scene)
            self.assertIn("call HorizonM24_Select\n\tgoto_if_eq VAR_RESULT, FALSE, HorizonM24_End", scene)
            self.assertIn("goto_if_ne VAR_RESULT, B_OUTCOME_WON, HorizonM24_Loss", scene)
            self.assertTrue(scene.rstrip().endswith("HORIZON_MYTHICAL_"+bit))
        for actor in ("Barry", "Flint", "Volkner"):
            self.assertIn("removeobject @"+actor, SCRIPT)

    def test_fresh_and_legacy_chamber(self):
        self.assertIn("goto HorizonM24_Stark", QUEST)
        for met, stone, returned, caught in product((False, True), repeat=4):
            flags = {f for f, active in zip((MET, STONE, RETURNED, CAUGHT), (met, stone, returned, caught)) if active}
            with self.subTest(flags=flags):
                initial, _ = run_flags("HorizonM24_ChamberEntry", flags)
                self.assertIn(HIDE, initial)
                self.assertIn("FLAG_TEMP_3", initial)
                self.assertNotIn("FLAG_TEMP_2", initial)
                after, spawned = run_flags("HorizonM24_Legacy" if stone else "HorizonM24_Fresh", initial)
                self.assertEqual(after & {MET, STONE, RETURNED, CAUGHT}, flags if stone else flags | {MET, STONE})
                self.assertEqual(spawned, {"@Heatran"} if returned and not caught else set())
                reentry, _ = run_flags("HorizonM24_ChamberEntry", after, True)
                self.assertEqual(after, reentry)
                self.assertIn("FLAG_TEMP_2", reentry)
                self.assertEqual(HIDE not in reentry, returned and not caught)

    def test_return_precedes_bucks_repeatable_challenge(self):
        club = QUEST.split("HorizonM94_ClubBuck::")[1].split("HorizonM94_Grandpa::")[0]
        self.assertIn("setflag FLAG_HORIZON_M94_RETURNED\n    goto HorizonM94_Finish", club)
        for key in ("BuckCaught", "BuckAwake"):
            self.assertIn(f"msgbox HorizonM94_{key}Text, MSGBOX_DEFAULT\n    goto HorizonM24_ClubBuck", club)

    def test_rosters_and_local_ids(self):
        self.assertEqual([len(t[2]) for t in arc.TEAMS.values()], [3, 3, 6, 3, 3, 5, 5, 5, 5, 5])
        self.assertEqual([len(t[2]) for t in arc.PARTNERS.values()], [3, 3])
        for symbol, (_, _, party) in (arc.TEAMS | arc.PARTNERS).items():
            self.assertEqual(SCRIPT.count(symbol), 1)
            for _, *moves in party:
                self.assertEqual(len(set(moves)), 4)
        lines = SCRIPT.splitlines()
        for i, line in enumerate(lines):
            if line.strip().startswith(("trainerbattle_", "multi_2_vs_2", "applymovement")):
                actor = lines[i-1].split(", ")[-1]
                self.assertEqual(lines[i-1], "\tsetvar VAR_LAST_TALKED, "+actor)
                if "applymovement" in line:
                    self.assertIn("applymovement "+actor+",", line)
                else:
                    prompt = {"@Barry": "Tag", "@Buck": "Stark"}.get(actor, actor[1:])
                    self.assertIn("ask "+prompt+" ", SCRIPT)

    def test_dialogue_wraps_and_labels_are_unique(self):
        dialogue = Dialogue.__new__(Dialogue)
        dialogue.texts, dialogue.scripts, dialogue.max_width = {}, [], 0
        # Stress the wrapper with a conservative fixed width even without donor fonts.
        dialogue.width = lambda line: 7 * len(line)
        rows = re.findall(r"^(?:say|ask|text) (\w+) (.+)$", SCRIPT, re.M)
        self.assertEqual(len(rows), len(dict(rows)))
        for key, value in rows:
            audit_text(arc.PREFIX+key+"Text", value)
            dialogue.text(key, value)
        self.assertLessEqual(dialogue.max_width, 208)
        self.assertIn("under arrest!", dict(rows)["Arrest"])

    def test_install_checks_tiles_map_limits_and_existing_local_ids(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            (tree / "include").mkdir()
            layouts = []
            for n in (arc.CLUB, arc.CHAMBER, arc.FIGHT, arc.SURVIVAL):
                folder = tree / "data/maps" / arc.header(n)
                folder.mkdir(parents=True)
                (folder / "scripts.inc").write_text(f"{arc.header(n)}_MapScripts::\n\t.byte 0\n")
                scripts = {arc.CLUB: ["Grandpa", "ClubBuck", "Roark", "Gardenia"],
                           arc.CHAMBER: ["Stone", "Heatran", "Boulder", "Rock"]}.get(n, [])
                objects = [arc.object_event(i, 0, "MAN_2", "HorizonM94_"+key) for i, key in enumerate(scripts)]
                room = dict(id=n, layout=n, object_events=objects, warp_events=[], bg_events=[])
                (folder / "map.json").write_text(json.dumps(room))
                layouts.append(dict(id=n, blockdata_filepath=n, width=32, height=32))
                (tree / n).write_bytes(b"\x00\x30"*1024)
            (tree / "data/layouts").mkdir()
            (tree / "data/layouts/layouts.json").write_text(json.dumps(dict(layouts=layouts)))
            with patch.object(arc, "trainers", return_value=[]), patch.object(arc, "graphics", return_value={}), \
                    patch.object(arc, "append_scene", return_value=208):
                report = arc.install(tree, lambda tree, rooms: {n: len(r["object_events"])+6 for n, r in rooms.items()})
            self.assertEqual(report["actors"]["ClubBuck"]["local_id"], 2)
            self.assertEqual(report["actors"]["Heatran"]["local_id"], 2)
            self.assertEqual(report["continue_masks"][arc.CHAMBER], 0xF3)
            self.assertEqual(report["continue_masks"][arc.CLUB], 0xF2)
            self.assertEqual(report["viewport"][arc.CLUB], 10)
            self.assertEqual(report["palettes"][arc.CLUB], 14)
            self.assertLessEqual(max(report["viewport"].values()), 16)
            for n in (arc.FIGHT, arc.SURVIVAL):
                body = (tree / "data/maps" / arc.header(n) / "scripts.inc").read_text()
                self.assertIn("MAP_SCRIPT_ON_LOAD", body)
                self.assertIn("MAP_SCRIPT_ON_TRANSITION", body)
