"""M5 living-world staging contracts exercised without private game assets."""

from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from tools.ds_to_gba import kanto_living_m5 as living
from tools.ds_to_gba import kanto_m83a_content as content
from tools.ds_to_gba.m3 import object_event
from tools.ds_to_gba.pilot import write_json


def room(name="Route1_Frlg", map_id="MAP_ROUTE1", objects=(), signs=(), warps=()):
    return dict(name=name, id=map_id, layout="LAYOUT_ROUTE1", object_events=list(objects), bg_events=list(signs),
                coord_events=[], warp_events=list(warps))


def layout(width, height, open_tiles):
    words = tuple(0x3000 if (x, y) in open_tiles else 0x3400
                  for y in range(height) for x in range(width))
    return SimpleNamespace(width=width, height=height, blocks=words, metatile=lambda n: SimpleNamespace(behavior=0))


def plain_text_assets(tree):
    # Synthetic mono-width font to test box wrapping even with no engine donor.
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz 0123456789.!?'é:,-+"
    values = (c.replace("'", "\\'") for c in alphabet)
    (tree / "charmap.txt").write_text("\n".join(f"'{c}' = {i:02X}" for i, c in enumerate(values)))
    (tree / "src").mkdir(exist_ok=True)
    (tree / "src/fonts.c").write_text("gFontNormalLatinGlyphWidths[] = {" + ",".join("8" for _ in alphabet) + "};")


class KantoLivingWorld(unittest.TestCase):
    def test_short_final_page_rebalances_only_automatic_breaks(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            plain_text_assets(tree)
            dialogue = living.Dialogue(tree)
            dialogue.text("route", "ROUTE 1\nPallet south. Viridian north.")
            dialogue.text("pause", "First.\nSecond.\nWait!")
            self.assertEqual(dialogue.texts["route"], r"ROUTE 1\nPallet south.\pViridian north.")
            self.assertEqual(dialogue.texts["pause"], r"First.\nSecond.\pWait!")

    def test_permanent_ids_and_flags_are_explicit_and_unique(self):
        ids = [row[0] for row in content.TRAINERS]
        flags = [row[0] for row in content.PICKUPS]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(flags), len(set(flags)))
        self.assertTrue(all(881 <= slot <= 1903 for slot in ids))
        self.assertEqual(set(flags), set(range(0x270, 0x29D)))
        self.assertEqual(len({row[1] for row in content.TRAINERS}), len(ids))
        self.assertEqual(set(ids), content.TRAINER_LINES.keys())
        self.assertTrue({f"Route{route}" for route in range(1, 26) if route != 21}
                        <= {entry[1] for entry in content.TRAINERS})

    def test_canon_filter_rejects_retired_text_even_when_wrapped(self):
        for variant in (living.NEUTRAL, "Welcome to KANTO!", living.LEGACY_TEXT,
                        r"KOGA is the\nFUCHSIA leader.", "S.S. ANNE docks here", "HM01", "OAK'S PARCEL",
                        "SAFARI ZONE is open", "GIOVANNI leads VIRIDIAN", "LAVENDER POKéMON TOWER"):
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                living.reject_text("test", variant)
        for valid in ("Janine leads Fuchsia Gym.", "S.S. AQUA boards here.", "Tune to the Poké Flute station.",
                      "Field actions work without changing a partner's moves."):
            living.reject_text("test", valid)

    def test_build_rejects_flag_aliases_and_raw_map_and_script_references(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            constants = tree / "include/constants"
            constants.mkdir(parents=True)
            (tree / "include/horizon_gba_trainer_ids.h").touch()
            (constants / "species.h").touch()
            flags = constants / "flags.h"
            baseline = ("#define FLAG_UNUSED_0x270 0x270\n#define SYSTEM_FLAGS 0x860\n"
                        "#define FLAG_VISITED_LITTLEROOT_TOWN (SYSTEM_FLAGS + 0xF)\n"
                        "#define FLAG_VISITED_JOHTO_NEW_BARK_TOWN 0x493\n")
            with patch.object(content, "TRAINERS", ()), patch.object(content, "PICKUPS", content.PICKUPS[:1]):
                flags.write_text(baseline)
                self.assertEqual(living.validate_allocations(tree), {
                    "FLAG_VISITED_LITTLEROOT_TOWN": 0x86F,
                    "FLAG_VISITED_JOHTO_NEW_BARK_TOWN": 0x493,
                })
                for alias in ("FLAG_VISITED_SINNOH_TEST 0x270", "FLAG_HIDE_TEST 624",
                              "FLAG_ITEM_TEST (0x26F + 1)", "FLAG_RECEIVED_TEST FLAG_UNUSED_0x270"):
                    flags.write_text(baseline + f"#define {alias}\n")
                    with self.subTest(alias=alias), self.assertRaisesRegex(ValueError, "occupied by"):
                        living.validate_allocations(tree)
                flags.write_text(baseline)
                data = tree / "data/maps/UnrelatedMap"
                data.mkdir(parents=True)
                for filename, reference in (("map.json", '{"flag": "624"}'),
                                            ("scripts.inc", "\tsetflag 0x270\n"),
                                            ("scripts.inc", "\tcall_if_set FLAG_UNUSED_0x270, EventScript_Test\n")):
                    path = data / filename
                    path.write_text(reference)
                    with self.subTest(reference=reference), self.assertRaisesRegex(ValueError, "already referenced"):
                        living.validate_allocations(tree)
                    path.unlink()

    def test_fixtures_use_their_own_voice_and_residents_vary_by_building(self):
        obj = object_event(4, 4, "MAN_1", living.NEUTRAL)
        rooms = set(content.INDOOR_RESIDENTS)
        rooms.update(f"SilphCo_{floor}" for floor in content.SILPH_FLOORS)
        rooms.update(f"CeladonCity_DepartmentStore_{floor}" for floor in content.DEPARTMENT_FLOORS)
        rooms.update({"FuchsiaCity_WardensHouse", "CeladonCity_GameCorner", "Route12_FishingHouse"})
        first_person = r"\b(?:I(?:\s|')|My\s)"
        residents_by_text = Counter()
        for name in sorted(rooms):
            kind = living.facility(name)
            lines = living.indoor_lines(name, kind)
            residents_by_text.update(set(living.civilian(name, obj, i)[0] for i in range(len(lines))))
            title, fixtures = content.FACILITY_SIGNS.get(kind, ("Directory", (None,) * 12))
            for index in range(len(fixtures)):
                text = living.sign_text(name, obj, index)
                with self.subTest(name=name, index=index):
                    self.assertNotRegex(text, first_person)
                    self.assertNotIn(text.split("\n", 1)[-1], lines)
        self.assertLessEqual(max(residents_by_text.values()), 2)
        self.assertIn("Day Care", living.civilian("Route5_PokemonDayCare", obj, 0)[0])
        self.assertIn("wrench", living.civilian("SilphCo_4F", obj, 0)[0])
        self.assertNotIn("wrench", living.sign_text("SilphCo_4F", obj, 4))

    def test_font_wraps_at_native_width_and_preserves_page_types(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            plain_text_assets(tree)
            dialogue = living.Dialogue(tree)
            value = " ".join(["abcdefgh"] * 8)
            dialogue.text("resident", value)
            dialogue.text("trainer", value, scroll=True)
            self.assertIn(r"\p", dialogue.texts["resident"])
            self.assertIn(r"\l", dialogue.texts["trainer"])
            self.assertLessEqual(dialogue.max_width, 208)
            with self.assertRaisesRegex(ValueError, "cannot fit"):
                dialogue.text("word", "a" * 27)

    def test_placements_cannot_block_a_corridor_or_sole_warp_approach(self):
        corridor = {(4, y) for y in range(1, 8)}
        floor = living.Floor(room(warps=[dict(x=4, y=8)]), layout(9, 9, corridor | {(4, 8)}))
        self.assertFalse(floor.bypass((4, 4), {(4, 4)}, floor.land))
        with self.assertRaisesRegex(ValueError, "no safe trainer"):
            floor.place(trainer=True)
        self.assertEqual(floor.place()[0], (4, 1))  # A dead end is a valid pickup alcove.
        self.assertIn((4, 7), floor.reserved)

    def test_wandering_reserves_its_entire_range_and_avoids_counters(self):
        actor = object_event(5, 5, "MAN_1", living.NEUTRAL)
        nurse = object_event(5, 2, "NURSE", "HorizonKanto_Nurse")
        ground = {(x, y) for y in range(10) for x in range(10)}
        floor = living.Floor(room(objects=[actor, nurse], warps=[dict(x=5, y=9)]), layout(10, 10, ground))
        floor.movement(actor, 0)
        self.assertEqual(actor["movement_type"], "MOVEMENT_TYPE_WANDER_AROUND")
        position, _, _, _ = floor.place(anchor=(5, 5))
        self.assertGreater(living.distance(position, (5, 5)), 2)

    def test_install_rebinds_only_living_events_and_removes_compiled_stubs(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            plain_text_assets(tree)
            data = tree / "data"
            maps = data / "maps"
            name = "Route1_Frlg"
            pallet = "PalletTown_Frlg"
            # Exercise the entire 15-map suffix, including rooms without living events.
            extra = [f"Kanto_Test{i}" for i in range(14)]
            for i, key in enumerate(extra):
                write_json(maps / key / "map.json", room(key, f"MAP_TEST_{i}"))
            trees = {key: [dict(object_event(x, 1, "CUTTABLE_TREE", "EventScript_CutTree"),
                                flag=f"FLAG_TEMP_1{x}") for x in range(1, 5 if key == name else 3)]
                     for key in [name, *extra]}
            write_json(tree / "m5-kanto-cut-trees.json", trees)
            write_json(maps / "map_groups.json", {"group_order": ["Kanto"], "Kanto": [name, pallet, *extra]})
            write_json(tree / "m4-kanto-runtime-budget.json", {"maps": {"MAP_ROUTE1": {}, "MAP_PALLET_TOWN": {}}})
            active = object_event(7, 5, "BOY_1", living.NEUTRAL)
            boulder = object_event(1, 2, "PUSHABLE_BOULDER_FRLG", "EventScript_StrengthBoulder")
            protected = object_event(2, 3, "WOMAN_2", "HorizonM8_PalletGardener")
            sign = dict(x=8, y=9, script=living.NEUTRAL)
            write_json(maps / name / "map.json", room(objects=[active, boulder], signs=[sign]))
            write_json(maps / pallet / "map.json", room(pallet, "MAP_PALLET_TOWN", objects=[protected]))
            (maps / name / "scripts.inc").write_text(f'OldText:\n\t.string "{living.LEGACY_TEXT}$"\n')
            (data / "event_scripts.s").write_text(f'.include "data/maps/{name}/scripts.inc"\n')
            (data / "scripts").mkdir()
            (data / "scripts/horizon_kanto.inc").write_text(
                f'{living.NEUTRAL}::\n\t.string "Welcome to KANTO!$"\nHorizonKanto_Nurse::\n\tend\n')
            (tree / "include/constants").mkdir(parents=True)
            (tree / "include/horizon_gba_trainer_ids.h").write_text("#define TRAINER_HORIZON_KANTO_BROCK 881\n")
            (tree / "include/constants/flags.h").write_text("#define FLAG_UNUSED_0x270 0x270\n")
            (tree / "include/constants/species.h").write_text("SPECIES_SENTRET = 161,\n")
            (tree / "src/data").mkdir()
            (tree / "src/data/trainers.party").touch()
            surface = layout(16, 16, {(x, y) for x in range(16) for y in range(16)})
            with patch.object(content, "TRAINERS", content.TRAINERS[:1]), patch.object(content, "PICKUPS", content.PICKUPS[:1]), \
                    patch.object(living.NativeLayout, "read", return_value=surface):
                result = living.install(tree, lambda _, rooms: {m["id"]: 8 for m in rooms.values()})
            self.assertEqual([len(result[key]) for key in ("actors", "signs", "trainers", "pickups")], [1, 1, 1, 1])
            self.assertTrue(result["actors"][0]["script"].startswith(living.PREFIX))
            self.assertEqual(living.read(maps / name / "map.json")["object_events"][1],
                             dict(boulder, graphics_id="OBJ_EVENT_GFX_PUSHABLE_BOULDER"))
            self.assertEqual(living.read(maps / pallet / "map.json")["object_events"], [protected])
            self.assertEqual(result["pickups"][0]["script"], "Common_EventScript_FindItem")
            objects = living.read(maps / name / "map.json")["object_events"]
            self.assertEqual(objects[2]["script"], result["trainers"][0]["script"])
            self.assertEqual(objects[3]["script"], result["pickups"][0]["script"])
            self.assertEqual(objects[4:], trees[name])
            header = (tree / "include/horizon_m83_kanto_objects.h").read_text()
            self.assertIn("case MAP_ROUTE1: return count - 6;", header)
            self.assertIn("case MAP_TEST_0: return count - 2;", header)
            self.assertNotIn(living.LEGACY_TEXT, (maps / name / "scripts.inc").read_text())
            self.assertNotIn(living.NEUTRAL, (data / "scripts/horizon_kanto.inc").read_text())


if __name__ == "__main__":
    unittest.main()
