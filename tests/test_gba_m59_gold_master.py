"""Asset-free regressions for the M5.9 Sinnoh traversal defects."""

import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from tools.ds_to_gba import sinnoh_morti_m5 as morti


START = "TwinleafTown_GuestHouse_2F"
MAP_CASES = (
    ("GM01", "ROUTE_204_NORTH", 0, (19, 24)),
    ("GM02", "GALACTIC_HQ_1F", 4, (21, 13)),
    ("GM02", "GALACTIC_HQ_2F", 2, (10, 10)),
    ("GM03", "GALACTIC_HQ_B1F", 0, (13, 2)),
)
BEHAVIORS = {
    "MB_NORMAL": 0x00,
    "MB_NON_ANIMATED_DOOR": 0x60,
    "MB_LADDER": 0x61,
    "MB_ANIMATED_DOOR": 0x69,
    "MB_UP_ESCALATOR": 0x6A,
    "MB_SHOAL_CAVE_ENTRANCE": 0x1C,
    "MB_COUNTER": 0x80,
}
TILESET = "gTileset_SinnohMortiFixture"


class GoldMasterWarpTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.tree = Path(tmp)
        self.write("include/constants/metatile_behaviors.h", "enum {\n" + "".join(
            f"  {name} = {value:#04x},\n" for name, value in BEHAVIORS.items()
        ) + "  NUM_METATILE_BEHAVIORS\n};\n")
        for header in ("metatiles.h", "headers.h"):
            self.write(f"src/data/tilesets/{header}", "")
        # Primary metatile N has behavior N in the fixture's u16 attribute table.
        self.write("fixture/metatile_attributes.bin", struct.pack("<256H", *range(256)))
        self.enterContext(patch.object(morti, "_BUILDING_ELEVATORS", {}))

    def write(self, rel, data):
        path = self.tree / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(data, bytes):
            path.write_bytes(data)
        else:
            path.write_text(data, encoding="utf-8")

    def validate_warp(self, target, slot, point, collision, behavior, *, repair=False):
        width, height = 32, 32
        start_id, target_id = f"MAP_{START.upper()}", f"MAP_{target}"
        dirs = [morti.sinnoh_horizon_dir_name(name) for name in (START, target)]
        self.write("data/maps/map_groups.json", json.dumps({"group_order": ["test"], "test": dirs}))
        layouts = []
        warps = [dict(x=i, y=0, dest_map=target_id, dest_warp_id=i) for i in range(slot)]
        warps.append(dict(x=point[0], y=point[1], dest_map=start_id, dest_warp_id=0))
        for name, map_id, events in (
            (dirs[0], start_id, [dict(x=6, y=7, dest_map=target_id, dest_warp_id=slot)]),
            (dirs[1], target_id, warps),
        ):
            layout = f"data/layouts/{name}/map.bin"
            cells = [0x3000] * (width * height)
            for warp in events:
                cells[warp["y"] * width + warp["x"]] |= BEHAVIORS["MB_NON_ANIMATED_DOOR"]
            if map_id == target_id:
                tile = point[1] * width + point[0]
                native = 0x7000 | (collision << 10) | BEHAVIORS[behavior]
                cells[tile] = native
                if repair:
                    before = cells.copy()
                    morti._fix_morti_warp_collision(target, cells, width)
                    before[tile] = native & ~0x0C00
                    self.assertEqual(cells, before)
            self.write(layout, struct.pack(f"<{len(cells)}H", *cells))
            layouts.append(dict(id=name, width=width, height=height, primary_tileset=TILESET,
                                secondary_tileset=TILESET, blockdata_filepath=layout))
            self.write(f"data/maps/{name}/map.json", json.dumps(dict(id=map_id, layout=name, warp_events=events)))
        self.write("data/layouts/layouts.json", json.dumps(dict(layouts=layouts)))
        with patch.object(morti, "EXPECTED_HORIZON_SINNOH_MAPS", (START, target)):
            return morti.validate_sinnoh_morti_conversion(
                self.tree, expected_map_ids={START: start_id, target: target_id},
                staged_dir_by_symbol={TILESET: "fixture"},
            )

    def test_gold_master_warps_require_the_collision_fix(self):
        for defect, map_name, slot, (x, y) in MAP_CASES:
            with self.subTest(defect=defect, map=map_name, slot=slot):
                behavior = "MB_NON_ANIMATED_DOOR"
                with self.assertRaisesRegex(
                    ValueError, rf"{map_name} warp\[{slot}\] \({x},{y}\) has collision 1.*{behavior}",
                ):
                    self.validate_warp(map_name, slot, (x, y), 1, behavior)
                receipt = self.validate_warp(map_name, slot, (x, y), 1, behavior, repair=True)
                self.assertEqual(receipt["warps_verified"], slot + 2)

    def test_other_step_on_warps_require_an_open_trigger(self):
        for behavior in ("MB_LADDER", "MB_UP_ESCALATOR", "MB_SHOAL_CAVE_ENTRANCE"):
            with self.subTest(behavior=behavior):
                with self.assertRaisesRegex(ValueError, f"step-on warp.*{behavior}"):
                    self.validate_warp("FIXTURE", 0, (6, 6), 1, behavior)
                self.assertEqual(self.validate_warp("FIXTURE", 0, (6, 6), 0, behavior)["warps_verified"], 2)

    def test_animated_door_can_keep_its_collision(self):
        receipt = self.validate_warp("FIXTURE", 0, (6, 6), 1, "MB_ANIMATED_DOOR")
        self.assertEqual(receipt["warps_verified"], 2)


if __name__ == "__main__":
    unittest.main()
