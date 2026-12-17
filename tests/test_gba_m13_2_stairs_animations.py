"""Public M13.2 conversion tests. The linked cartridge checks live in gba_m132_verify."""

from importlib.util import find_spec
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from tools.ds_to_gba import field_animations_m5 as fx, story_statics_m5


class FieldAnimations(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tree = Path(work.name)

    def test_stair_inventory_and_directions(self):
        pairs = list(fx.stairs())
        self.assertEqual(len(pairs), 38)
        self.assertEqual(len({end[:3] for pair in pairs for end in pair}), 76)
        self.assertEqual(sum(a[0].startswith("Johto_") for a, _ in pairs), 29)
        for a, b in pairs:
            self.assertNotEqual(a[3] < fx.DR, b[3] < fx.DR)
        self.assertEqual([(a[3], b[3]) for a, b in pairs if a[0].startswith(fx.STORE)],
                         [(fx.UL, fx.DL), (fx.UR, fx.DR)]*2)
        self.assertEqual([(a[3], b[3]) for a, b in pairs if a[0].startswith(fx.LIGHT)],
                         [(fx.UR, fx.DL), (fx.UL, fx.DR)]*2 + [(fx.UR, fx.DL), (fx.UR, fx.DR), (fx.UR, fx.DL)])
        self.assertIn(((fx.RADIO+"5F", 29, 5, fx.UR), (fx.RADIO+"ObservationDeck", 22, 5, fx.DL)), pairs)
        self.assertFalse(any("Center" in end[0] for pair in pairs for end in pair))
        self.assertEqual([end for pair in pairs for end in pair if "Mart" in end[0]],
                         [("Johto_GoldenrodCity_Mart", 22, 5, fx.UR)])

    def test_stair_generation_rejects_misdirected_warps_and_open_floor(self):
        pair = (("Lower", 2, 1, fx.UR), ("Upper", 1, 1, fx.DL))
        (self.tree / "include").mkdir()
        layouts = self.tree / "data/layouts"
        layouts.mkdir(parents=True)
        entries = []
        for i, (name, x, y, _) in enumerate(pair):
            folder = self.tree / "data/maps" / name
            folder.mkdir(parents=True)
            mid = "MAP_" + name.upper()
            warp = dict(x=x, y=y, dest_map="MAP_" + pair[1-i][0].upper(), dest_warp_id=0)
            room = dict(id=mid, layout=name, warp_events=[warp])
            (folder / "map.json").write_text(json.dumps(room))
            entries.append(dict(id=name, width=4, blockdata_filepath=name))
            cells = [0] * 12
            cells[4 if i else 7] = 0x400
            (self.tree / name).write_bytes(struct.pack("<12H", *cells))
        (layouts / "layouts.json").write_text(json.dumps(dict(layouts=entries)))
        with patch.object(fx, "stairs", return_value=[pair]):
            fx.install_stairs(self.tree)
            table = (self.tree / "include/horizon_m5_stairs.inc").read_text()
            self.assertIn("x == 2 && y == 1) return MB_UP_RIGHT_STAIR_WARP", table)
            self.assertIn("x == 1 && y == 1) return MB_DOWN_LEFT_STAIR_WARP", table)
            warp["dest_map"] = "MAP_WRONG"
            (folder / "map.json").write_text(json.dumps(room))
            with self.assertRaisesRegex(ValueError, "Stair geometry changed"):
                fx.install_stairs(self.tree)
            warp["dest_map"] = "MAP_LOWER"
            (folder / "map.json").write_text(json.dumps(room))
            (self.tree / "Lower").write_bytes(bytes(24))
            with self.assertRaisesRegex(ValueError, "Stair geometry changed"):
                fx.install_stairs(self.tree)

    @unittest.skipUnless(find_spec("PIL"), "Pillow required for tile packing")
    def test_pc_clone_keeps_original_metatiles_and_tags(self):
        from PIL import Image
        for kind in ("primary", "secondary"):
            bank = self.tree / "data/tilesets" / kind / "example"
            bank.mkdir(parents=True)
            image = Image.new("P", (128, 256))
            # Slot 8 holds art even though no metatile references it.
            image.paste(1, (0, 0, 72, 8))
            image.putpalette([c for v in range(16) for c in (v*16,)*3])
            image.save(bank / "tiles.png", bits=4)
            tile = 512 if kind == "secondary" else 0
            refs = struct.pack("<8H", *[0x7000 | tile | i for i in range(8)])
            (bank / "metatiles.bin").write_bytes(refs)
            (bank / "metatile_attributes.bin").write_bytes(b"\x83\x30")
        self.assertEqual(fx.add_screen(self.tree, "example", "example", 512), 513)
        self.assertEqual((bank / "metatile_attributes.bin").read_bytes(), b"\x83\x30"*2)
        data = (bank / "metatiles.bin").read_bytes()
        self.assertEqual(data[:24], refs + refs[:8])
        self.assertEqual(struct.unpack_from("<4H", data, 24), tuple(range(0x7209, 0x720D)))
        with Image.open(bank / "tiles.png") as screen:
            self.assertEqual(screen.getpixel((8*9+3, 4)), 4)
            self.assertEqual(screen.getpixel((8*8+3, 4)), 1)
            self.assertEqual(screen.getpixel((8*4+3, 4)), 1)
        (bank / "metatile_attributes.bin").write_bytes(bytes(4))
        with self.assertRaisesRegex(ValueError, "Invalid PC bank"):
            fx.add_screen(self.tree, "example", "example", 512)

    @unittest.skipUnless(find_spec("PIL"), "Pillow required for tile packing")
    def test_pc_install_includes_sinnoh_morti_and_respects_sheet_height(self):
        from PIL import Image
        (self.tree / "include").mkdir()
        # Short secondary tileset sheet (128x16 = 32 tiles) must not IndexError.
        for kind in ("primary", "secondary"):
            bank = self.tree / "data/tilesets" / kind / "short_bank"
            bank.mkdir(parents=True)
            image = Image.new("P", (128, 16))
            image.paste(1, (0, 0, 128, 16))
            image.putpalette([c for v in range(16) for c in (v*16,)*3])
            image.save(bank / "tiles.png", bits=4)
            tile = 512 if kind == "secondary" else 0
            (bank / "metatiles.bin").write_bytes(struct.pack("<8H", *[tile | i for i in range(8)]))
            (bank / "metatile_attributes.bin").write_bytes(b"\x83\x30")
        with self.assertRaisesRegex(ValueError, "No free PC tiles"):
            fx.add_screen(self.tree, "short_bank", "short_bank", 512)
        hns = self.tree / "data/tilesets/primary/hns_johto_building"
        hns.mkdir(parents=True)
        hns_attrs = bytearray(0x64 * 4)
        hns_attrs[0x62 * 4] = 0x83
        hns_attrs[0x63 * 4] = 0x83
        (hns / "metatile_attributes.bin").write_bytes(hns_attrs)
        sinnoh = self.tree / "data/tilesets/primary/morti_building"
        sinnoh.mkdir(parents=True)
        sinnoh_attrs = bytearray(0x6 * 2)
        sinnoh_attrs[0x4 * 2] = 0x83
        sinnoh_attrs[0x5 * 2] = 0x83
        (sinnoh / "metatile_attributes.bin").write_bytes(sinnoh_attrs)
        with patch.object(fx, "add_screen", return_value=0x250):
            fx.install_pcs(self.tree)
        inc = (self.tree / "include/horizon_m5_pc.inc").read_text()
        self.assertIn("{ &gTileset_HnsJohto_Building, NULL, 0x62, 0x63 },", inc)
        self.assertIn("{ &gTileset_SinnohMortiBuilding, NULL, 0x4, 0x5 },", inc)
        (sinnoh / "metatile_attributes.bin").write_bytes(bytes(12))
        with patch.object(fx, "add_screen", return_value=0x250):
            with self.assertRaisesRegex(ValueError, "Sinnoh Morti PC pair changed"):
                fx.install_pcs(self.tree)

    def test_all_floor_choices_run_before_dynamic_warp(self):
        self.assertEqual(len(fx.ELEVATORS), 9)
        self.assertEqual(sum(fx.ELEVATORS.values()), 42)
        for room, count in fx.ELEVATORS.items():
            path = self.tree / "data/maps" / room / "scripts.inc"
            path.parent.mkdir(parents=True)
            path.write_text("".join(f"\tsetdynamicwarp MAP_TEST_{i}, 255, 1, 2\n" for i in range(count)))
        fx.install_elevators(self.tree)
        for room, count in fx.ELEVATORS.items():
            text = (self.tree / "data/maps" / room / "scripts.inc").read_text()
            self.assertEqual(text.count("specialvar VAR_RESULT, HorizonM5_MoveElevator"), count)
            for i in range(count):
                self.assertIn(f"FALSE, {room}_Arrived{i}\n\twaitstate\n{room}_Arrived{i}:\n"
                              f"\tsetdynamicwarp MAP_TEST_{i}, 255, 1, 2", text)

    def test_nine_story_cries_wait_before_preparation(self):
        path = self.tree / "story.inc"
        for species, old, floor, count in (("SUDOWOODO", 20, 20, 1), ("GYARADOS", 30, 30, 1),
                                            ("ELECTRODE", 23, 30, 6), ("SNORLAX", 50, 50, 1)):
            path.write_text(f"\tsetwildbattle SPECIES_{species}, {old}\n"*count)
            story_statics_m5.scale(path, species, old, floor, count, cry=True)
            self.assertEqual(path.read_text(), (f"\tplaymoncry SPECIES_{species}, CRY_MODE_ENCOUNTER\n"
                                                f"\twaitmoncry\n\thorizon_prepare_story SPECIES_{species}, {floor}\n")*count)

    def test_both_train_and_all_six_island_departures(self):
        for file, ports in (("sinnoh", ("IRON_ISLAND", "CANALAVE_CITY")),
                            ("m94_sinnoh", ("FULLMOON_ISLAND", "CANALAVE_CITY")),
                            ("m94b", ("FIGHT_AREA", "SNOWPOINT_CITY"))):
            (self.tree / f"horizon_{file}.inc").write_text("".join(f"\twarp MAP_SINNOH_{p}, 1, 2\n" for p in ports))
        (self.tree / "horizon_m3.inc").write_text("\tspecial HorizonM3_Cross\n")
        (self.tree / "horizon_kanto_campaign.inc").write_text("\tspecial HorizonM5_TrainDeparture\n"*2)
        fx.install_travel(self.tree)
        scripts = "".join(path.read_text() for path in self.tree.glob("*.inc"))
        self.assertEqual(scripts.count("call HorizonM5_Sail"), 7)
        self.assertEqual(scripts.count("playse SE_TRUCK_MOVE"), 2)
        self.assertEqual(scripts.count("playse SE_SHIP"), 1)

    def test_puzzle_reload_follows_completed_movement(self):
        gyms = self.tree / "horizon_sinnoh_gyms.inc"
        campaign = self.tree / "horizon_sinnoh_campaign.inc"
        gyms.write_text("".join(f"\tsetvar VAR_0x8004, {op}\n\tspecialvar VAR_RESULT, HorizonSinnoh_GymSwitch\n"
                                "\tspecial DrawWholeMapView\n" for op in (30, 31, 70, 71, 72)) +
                        "\tgoto_if_eq VAR_RESULT, FALSE, HorizonSinnoh_WaterHint\n\tspecial DrawWholeMapView\n"*3)
        campaign.write_text("\tspecialvar VAR_RESULT, HorizonSinnoh_DistortionPush\n"*3)
        fx.install_puzzles(self.tree)
        self.assertEqual(gyms.read_text().count("waitmovement 0\n\tspecial HorizonSinnoh_GymLoad"), 2)
        self.assertEqual(gyms.read_text().count("special HorizonM5_Rumble"), 6)
        self.assertEqual(campaign.read_text().count("call HorizonM5_Push\n\tspecial HorizonSinnoh_CampaignLoad"), 3)
        self.assertLess(campaign.read_text().index("waitmovement 0"), campaign.read_text().index("removeobject 1"))
