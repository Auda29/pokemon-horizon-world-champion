"""Asset-free roster and PNG checks for the M9.6 capture matrix."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools import gba_m96_visual_audit as audit
from tools.ds_to_gba import johto_m92_expansion as m92, johto_m93_legendaries as m93
from tools.ds_to_gba import sinnoh_m94_expansion as m94a, sinnoh_m94b_battlezone as m94b


def receipt_world():
    """Model the linked receipt's map lists using the independent expansion registries."""
    world = {
        section: {
            "maps": {module.map_id(name): module.FIRST_MAP + i for i, name in enumerate(module.MAPS)},
            "touched": [module.map_id(name) for name in module.TOUCHED],
        }
        for section, module in (
            ("johto_m92", m92), ("johto_m93", m93), ("sinnoh_m94a", m94a), ("sinnoh_m94b", m94b),
        )
    }
    world["kanto_legendaries"] = {"encounters": {
        "Mewtwo": {"map": "MAP_CERULEAN_CAVE_B1F"},
        "Articuno": {"map": "MAP_SEAFOAM_ISLANDS_B4F"},
        "Zapdos": {"map": "MAP_POWER_PLANT"},
        "Moltres": {"map": "MAP_JOHTO_VICTORY_ROAD_2F"},
    }}
    world["johto_m93"]["encounters"] = {
        enc.name: {"map": m93.map_id(enc.header.removeprefix("Johto_"))} for enc in m93.ENCOUNTERS
    }
    return world


class VisualAudit(unittest.TestCase):
    def test_roster_accounts_for_every_receipt_map_and_extra_chamber(self):
        world = receipt_world()
        rows = audit.roster(world)
        added = {row.name for row in rows if row.category == "added"}
        touched = {row.name for row in rows if row.category == "touched"}
        expected_added = set().union(*(set(d.get("maps", {})) for d in world.values()))
        expected_touched = set().union(*(set(d.get("touched", ())) for d in world.values()))
        expected_touched.update(enc["map"] for d in world.values() for enc in d.get("encounters", {}).values())
        expected_touched.update({
            "MAP_LILYCOVE_CITY_HARBOR", "MAP_SOUTHERN_ISLAND_EXTERIOR", "MAP_SOUTHERN_ISLAND_INTERIOR",
            "MAP_SKY_PILLAR_TOP", "MAP_MARINE_CAVE_END", "MAP_TERRA_CAVE_END", "MAP_DESERT_RUINS",
            "MAP_ISLAND_CAVE", "MAP_ANCIENT_TOMB", "MAP_SINNOH_DISTORTION_WORLD_GIRATINA_ROOM",
        })
        self.assertEqual(len(added), 102)
        self.assertEqual(len(touched), 42)
        self.assertEqual(added, expected_added)
        self.assertEqual(touched, expected_touched)
        self.assertEqual({row.name for row in rows if row.phase == "m93" and row.category == "touched"}, {
                             *world["johto_m93"]["touched"],
                             *(enc["map"] for enc in world["johto_m93"]["encounters"].values()),
                         })
        self.assertEqual({row.batch for row in rows if row.name == "MAP_JOHTO_ROUTE42"}, {"batch_a", "batch_b"})
        self.assertEqual({row.batch for row in rows if row.name == "MAP_SINNOH_SNOWPOINT_CITY"}, {"batch_b", "batch_c"})

    def test_missing_receipt_entry_fails_instead_of_silently_shrinking_roster(self):
        world = receipt_world()
        world["johto_m92"]["maps"].popitem()
        with self.assertRaisesRegex(ValueError, "expected 27 added maps"):
            audit.roster(world)
        world = receipt_world()
        world["sinnoh_m94b"]["touched"][0] = world["sinnoh_m94b"]["touched"][1]
        with self.assertRaisesRegex(ValueError, "expected 2 distinct touched maps"):
            audit.roster(world)

    def test_batches_partition_every_view_and_reject_duplicate_ids(self):
        rows = audit.roster(receipt_world())
        entry = next(row for row in rows if row.phase == "m94b" and row.category == "added")
        key = entry.phase, entry.name
        views = (audit.View("entry"), audit.View("exit"))
        partition = audit.partition(rows, {key: views})
        self.assertEqual(tuple(partition), ("batch_a", "batch_b", "batch_c"))
        self.assertEqual({batch: len({row for row, _ in items}) for batch, items in partition.items()},
                         {"batch_a": 52, "batch_b": 52, "batch_c": 42})
        captures = [(row, view) for items in partition.values() for row, view in items]
        unique = {audit.capture_id(row, view) for row, view in captures}
        self.assertEqual(len(unique), len(captures))
        self.assertEqual({row for row, _ in captures}, set(rows))
        self.assertEqual([view for row, view in partition["batch_c"] if row == entry], list(views))
        with self.assertRaisesRegex(ValueError, "Duplicate capture ID"):
            audit.partition(rows, {key: (views[0], views[0])})

    def test_review_frames_keep_entrances_and_supplemental_views(self):
        def target(group, name, scene):
            view = next(v for v in group[name] if v.name == scene)
            return view.targets[0]

        self.assertEqual(target(audit.JOHTO_VIEWS, "ECRUTEAK_CITY", "dance-theater-plaza"), audit.point(39, 41))
        self.assertEqual(target(audit.JOHTO_VIEWS, "DARK_CAVE_SOUTH_SIDE", "west-shelf"), audit.point(27, 21))
        for scene, x, y in (("frontier-gate", 50, 9), ("route225-access", 22, 6)):
            self.assertEqual(target(audit.SINNOH_VIEWS, "FIGHT_AREA", scene), audit.point(x, y))
        self.assertEqual(target(audit.SINNOH_VIEWS, "ROUTE224", "seabreak-north-edge"), audit.point(39, 0))
        self.assertEqual(target(audit.SINNOH_VIEWS, "RESORT_AREA", "pokemon-center-plaza"),
                         audit.door("SINNOH_RESORT_AREA_POKEMON_CENTER_1F", 9, 10))
        self.assertEqual(target(audit.SINNOH_VIEWS, "RESORT_AREA", "house-door"),
                         audit.door("SINNOH_RESORT_AREA_HOUSE", 4, 17))

    def test_image_sanity_decodes_rgb_and_rejects_bad_frames(self):
        width, height = audit.PNG_SIZE
        stride = width * height
        with TemporaryDirectory() as work:
            path = Path(work) / "frame.png"
            colors = bytes(component for shade in range(100, 110) for component in (shade, shade, shade))
            audit.write_rgb_png(path, audit.PNG_SIZE, colors * (stride // 10))
            stats = audit.image_sanity(path)
            self.assertEqual((stats["width"], stats["height"], stats["unique_colors"]), (720, 480, 10))
            self.assertAlmostEqual(stats["mean_luminance"], 104.5)
            data = path.read_bytes()
            path.write_bytes(data[:-1])
            with self.assertRaisesRegex(ValueError, "truncated PNG chunk|incomplete PNG"):
                audit.image_sanity(path)
            audit.write_rgb_png(path, audit.PNG_SIZE, bytes(3 * stride))
            with self.assertRaisesRegex(ValueError, "blank or faded"):
                audit.image_sanity(path)
            audit.write_rgb_png(path, (240, 160), bytes(240 * 160 * 3))
            with self.assertRaisesRegex(ValueError, "expected 720×480"):
                audit.image_sanity(path)
