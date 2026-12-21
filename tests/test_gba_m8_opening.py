"""Regression tests for M5-only opening layouts and dialogue."""

import json
from pathlib import Path
from struct import pack, unpack
from tempfile import TemporaryDirectory
import unittest

try:
    from PIL import Image
except ModuleNotFoundError:
    Image = None

from tools.ds_to_gba import kanto_home_m5 as home
from tools.ds_to_gba import opening_m8_m5 as opening
from tools.ds_to_gba import title_m8_m5 as title
from tools.ds_to_gba.johto import constant


class LabReminders(unittest.TestCase):
    script = Path(opening.__file__).with_suffix(".inc").read_text()

    def test_continue_rearms_only_home_labs_with_supplies_pending(self):
        for lab, flags in (("Oak", ["VAR_HORIZON_OAK_BALLS"]),
                           ("Elm", ["HORIZON_M2B_FLAG_SUPPLIES_BALLS", "HORIZON_M2B_FLAG_SUPPLIES_POTIONS"])):
            transition = self.script.split(f"HorizonM8_{lab}TableOnTransition::")[1].split("\tend")[0]
            steps = ["setvar VAR_TEMP_F, 0", "HorizonM3_StarterState", "FALSE, HorizonM8_TableReady",
                     "HorizonM3_IsGuestHere", "TRUE, HorizonM8_TableReady", *flags, "setvar VAR_TEMP_F, 1"]
            positions = [transition.index(step) for step in steps]
            self.assertEqual(positions, sorted(positions))
            self.assertIn(f"HorizonM8_{lab}Exit::\n\tsetvar VAR_TEMP_F, 0", self.script)

    def test_shoe_hints_and_egg_directions(self):
        oak = self.script.split("HorizonKanto_Text_OakAfterSilver::")[1].split("$")[0]
        self.assertIn("Shoes Mom", oak)
        self.assertLess(oak.index("Running"), oak.index("ROUTE 1"))
        aide = self.script.split("HorizonM8_Text_AideShoes::")[1].split("$")[0]
        for hint in ("old guide", "CHERRYGROVE CITY", "Running Shoes"):
            self.assertIn(hint, aide)
        source = Path(opening.__file__).read_text()
        self.assertLess(source.index("HORIZON_ENTRY_PROLOGUE, HorizonM8_AideViolet"),
                        source.index("HORIZON_M2B_FLAG_MYSTERY_EGG, HorizonM8_AideEgg"))


class HorizonTitleTest(unittest.TestCase):
    @unittest.skipIf(Image is None, "Pillow is required to stage title artwork")
    def test_title_tiles_roundtrip_and_fit_in_vram(self):
        for slot, layer in enumerate(title.title_layers()):
            with self.subTest(slot=slot):
                self.assertEqual(layer.size, (240, 160))
                self.assertLessEqual(max(layer.getdata()), 15)
                chars, tilemap = title.pack_layer(layer, slot)
                self.assertEqual(title.pack_layer(layer, slot), (chars, tilemap))
                self.assertLessEqual(len(chars), 16 * 1024)
                self.assertEqual(chars[:32], bytes(32))
                self.assertEqual(len(tilemap), 2 * 1024)
                entries = unpack("<1024H", tilemap)
                for y in range(160):
                    for x in range(240):
                        entry = entries[y // 8 * 32 + x // 8]
                        self.assertEqual(entry >> 12, slot)
                        index = (entry & 1023) * 32 + (y % 8) * 4 + (x % 8) // 2
                        pixel = (chars[index] >> (4 * (x % 2))) & 15
                        self.assertEqual(pixel, layer.getpixel((x, y)))
                self.assertFalse(any(entries[20 * 32:]))

    @unittest.skipIf(Image is None, "Pillow is required to stage title artwork")
    def test_title_palette_uses_two_rgb555_banks(self):
        with TemporaryDirectory() as directory:
            tree = Path(directory)
            (tree / "graphics").mkdir()
            counts = title.install(tree)
            assets = tree / "graphics/horizon_title"
            self.assertEqual((assets / "colors.gbapal").stat().st_size, 64)
            self.assertEqual(unpack("<32H", (assets / "colors.gbapal").read_bytes()),
                             tuple(title.encode_color(rgb) for rgb in title.SKY + title.INK))
            self.assertLessEqual(max(counts.values()), 512)


class PalletHouseTest(unittest.TestCase):
    def test_preserves_saved_ids_and_remaps_reciprocal_native_warps(self):
        lower, upper = reversed(home.KANTO_NAMES)
        lower_id, upper_id = (f"MAP_{constant(name)}" for name in (lower, upper))

        def warp(x, y, dest, slot):
            return dict(x=x, y=y, elevation=3, dest_map=dest, dest_warp_id=str(slot))

        with TemporaryDirectory() as directory:
            tree = Path(directory)

            def write(path, data):
                path = tree / path
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(data))
                return path

            layouts = []
            for name, w, h in ((lower, 16, 16), (upper, 16, 16),
                               ("Native1F", 13, 10), ("Native2F", 12, 9)):
                room_dir = tree / "data/layouts" / name
                room_dir.mkdir(parents=True, exist_ok=True)
                for filename, count in (("map.bin", w * h), ("border.bin", 4)):
                    (room_dir / filename).write_bytes(pack("<H", 0x3008 if name.startswith("Native") else 0) * count)
                layouts.append(dict(id=f"LAYOUT_{name.upper()}", name=name, width=w, height=h,
                                    primary_tileset=f"{name}Primary", secondary_tileset=f"{name}Secondary",
                                    layout_version="emerald", blockdata_filepath=f"data/layouts/{name}/map.bin",
                                    border_filepath=f"data/layouts/{name}/border.bin"))

            donor_path = tree / layouts[2]["blockdata_filepath"]
            native = [0x3008] * (13 * 10)
            native[8*13+3:8*13+7] = [0x3009, 0x300A, 0x300B, 0x3000]
            native[9*13+3:9*13+7] = [0x040F, 0x0410, 0x0411, 0x0404]
            donor_path.write_bytes(pack("<130H", *native))
            layout_path = write("data/layouts/layouts.json", dict(layouts=layouts))
            pal = write("data/maps/PalletTown_Frlg/map.json", dict(warp_events=[
                warp(6, 7, "MAP_PALLET_TOWN_PLAYERS_HOUSE_1F", 0), warp(6, 14, lower_id, 0)
            ]))
            lower_path = write(f"data/maps/{lower}/map.json", dict(
                id=lower_id, layout=layouts[0]["id"], object_events=[dict(x=5, y=7, script="HorizonM3_Host")]))
            upper_path = write(f"data/maps/{upper}/map.json", dict(
                id=upper_id, layout=layouts[1]["id"], object_events=[]))
            write("data/maps/PalletTown_PlayersHouse_1F_Frlg/map.json", dict(layout=layouts[2]["id"], music="MUS_PALLET", warp_events=[
                warp(5, 8, "MAP_PALLET_TOWN", 0), warp(4, 8, "MAP_PALLET_TOWN", 0),
                warp(10, 2, "MAP_PALLET_TOWN_PLAYERS_HOUSE_2F", 0), warp(4, 8, "MAP_PALLET_TOWN", 0),
            ]))
            write("data/maps/PalletTown_PlayersHouse_2F_Frlg/map.json", dict(layout=layouts[3]["id"], music="MUS_PALLET", warp_events=[
                warp(10, 2, "MAP_PALLET_TOWN_PLAYERS_HOUSE_1F", 2),
            ]))
            heal = dict(id="HEAL_LOCATION_KANTO_PALLET_HORIZON", x=5, y=8, respawn_x=5, respawn_y=8)
            heals_path = write("src/data/heal_locations.json", dict(heal_locations=[heal]))
            pal_before = pal.read_bytes()

            home.install(tree)

            lower_room, upper_room = map(home.read_json, (lower_path, upper_path))
            after = home.read_json(layout_path)["layouts"]
            self.assertEqual([row["id"] for row in after], [row["id"] for row in layouts])
            self.assertEqual((lower_room["id"], upper_room["id"]), (lower_id, upper_id))
            self.assertEqual((lower_room["layout"], upper_room["layout"]), (after[0]["id"], after[1]["id"]))
            for installed, donor in zip(after[:2], layouts[2:], strict=True):
                for key in ("width", "height", "primary_tileset", "secondary_tileset"):
                    self.assertEqual(installed[key], donor[key])
                for key in ("blockdata_filepath", "border_filepath"):
                    expected = (tree / donor[key]).read_bytes()
                    if tree / donor[key] == donor_path:
                        self.assertEqual(expected, pack("<130H", *native))
                        aligned = native.copy()
                        aligned[8*13+5:8*13+7] = [0x300A, 0x300B]
                        aligned[9*13+5:9*13+7] = [0x0410, 0x0411]
                        expected = pack("<130H", *aligned)
                    self.assertEqual((tree / installed[key]).read_bytes(), expected)
            self.assertEqual(lower_room["warp_events"], [
                warp(5, 8, "MAP_PALLET_TOWN", 1), warp(4, 8, "MAP_PALLET_TOWN", 1), warp(10, 2, upper_id, 0)
            ])
            self.assertEqual(upper_room["warp_events"], [warp(10, 2, lower_id, 2)])
            self.assertEqual(pal_before, pal.read_bytes())
            self.assertEqual(lower_room["object_events"][0]["script"], "HorizonM3_Host")
            self.assertEqual(home.read_json(heals_path)["heal_locations"], [dict(heal, respawn_x=8, respawn_y=3)])


class StarterTableTest(unittest.TestCase):
    def test_elm_machine_requires_all_three_native_slots_and_a_south_approach(self):
        with TemporaryDirectory() as directory:
            tree = Path(directory)
            layout = "LAYOUT_JOHTO_NEW_BARK_TOWN_ELMS_LAB"
            cells = tree / "lab.bin"
            layouts = tree / "data/layouts/layouts.json"
            layouts.parent.mkdir(parents=True)
            layouts.write_text(json.dumps(dict(layouts=[
                dict(id=layout, width=13, height=14, blockdata_filepath=cells.name),
            ])))
            words = [0x3289] * (13 * 14)
            for index, (_, x) in enumerate(opening.ELM_TABLE):
                words[4 * 13 + x] = 0x36A8 + index
            cells.write_bytes(pack("<182H", *words))
            opening.validate_elm_table(tree, {"layout": layout})

            for row, value in ((4, 0x36A7), (5, 0x3689)):
                with self.subTest(row=row):
                    broken = list(words)
                    broken[row * 13 + 9] = value
                    cells.write_bytes(pack("<182H", *broken))
                    with self.assertRaisesRegex(ValueError, r"slot at \(9, 4\) has moved"):
                        opening.validate_elm_table(tree, {"layout": layout})

    def test_physical_ball_positions_preserve_saved_choice_ids(self):
        self.assertEqual(opening.OAK_TABLE, (("Bulbasaur", 8), ("Charmander", 10), ("Squirtle", 9)))
        self.assertEqual(opening.ELM_TABLE, (("Chikorita", 8), ("Cyndaquil", 9), ("Totodile", 10)))
        source = Path(opening.__file__).with_suffix(".inc").read_text()
        for region, deliver, table in (
            ("Oak", "HorizonM3_DeliverOakStarter", opening.OAK_TABLE),
            ("Elm", "HorizonM2b_ElmDeliver", opening.ELM_TABLE),
        ):
            for choice, (name, _) in enumerate(table, 1):
                self.assertIn(f"horizon_starter_ball {name}, {choice}, {deliver}, HorizonM8_{region}Remaining", source)
                self.assertIn(f"call_if_eq VAR_RESULT, {choice}, HorizonM8_Take{name}", source)
                self.assertIn(f"call_if_eq VAR_RESULT, {choice}, HorizonM8_Hide{name}", source)

    def test_dialogue_replacement_leaves_neighboring_scripts_intact(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "dialogue.inc"
            path.write_text('Opening:\n\t.ifdef Variant\n\t.string "First.$"\n\t.else\n'
                            '\t.string "Second.$"\n\t.endif\n\nNext::\n\tend\n')
            opening.set_dialogue(path, "Opening", r"A new page.\n", "With a second line.$")
            self.assertEqual(path.read_text(),
                             'Opening::\n\t.string "A new page.\\n"\n\t.string "With a second line.$"\n\nNext::\n\tend\n')
