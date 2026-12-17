"""Asset-free tests for permanent M5 item identity, ABI, and placement."""

from collections import Counter
import json
import unittest

from tools.ds_to_gba import johto_items_m5 as johto, sinnoh_items_m5 as sinnoh
from tools.ds_to_gba.donor_items_m5 import BANKS, ITEMFINDER, M161_FLAGS, assignments, check_positions, hidden_word
from tools.ds_to_gba.donor_parity_m5 import PINS, digest
from tools.ds_to_gba.kanto_items_m5 import MANIFEST, OVERRIDES, PUSHES, TREASURES
from tools.ds_to_gba.kanto_living_m5 import PICKUP_SLOTS
from tools.ds_to_gba.m3 import object_event


class DonorItems(unittest.TestCase):
    def test_script_only_flags_cannot_be_picked_up(self):
        for key, value in M161_FLAGS.items():
            region = key.split("_")[0].lower()
            with self.subTest(key=key), self.assertRaises(ValueError):
                list(assignments(region, [("map", "v", 1, hex(value))], {("map", "v", 1): None}, set()))

    def test_permanent_ids(self):
        self.assertEqual(PINS["kanto"][1], "ce6406d8c2eaf46d543c8a2606de0c3cb1951982")
        self.assertEqual(digest(MANIFEST.read_bytes()), "d933700204b5606894d9c3325cca9a1db338fab21fb18cae52c9e0202ef3567c")
        rows = json.loads(MANIFEST.read_text())
        donor = {tuple(r[:3]): None for r in reversed(rows)}
        flags = dict(assignments("kanto", rows, donor, PICKUP_SLOTS))
        self.assertEqual(flags, dict(assignments("kanto", reversed(rows), donor, PICKUP_SLOTS)))
        self.assertEqual(Counter(k for _, k, _ in flags), {"v": 77, "h": 99})
        self.assertEqual(set(flags.values()) & set(PICKUP_SLOTS), {0x272, 0x274, 0x27E, 0x28C, 0x296})
        self.assertEqual(sum(f in BANKS["kanto"] for f in flags.values()), 171)
        self.assertNotIn(ITEMFINDER, flags.values())
        self.assertEqual(len(OVERRIDES), 9)
        self.assertEqual(len(TREASURES), 3)
        self.assertEqual(PUSHES["MAP_FUCHSIA_CITY_WARDENS_HOUSE"], (2, (10, 6), (12, 6)))

    def test_johto_permanent_ids(self):
        self.assertEqual(PINS["johto_gba"][1], "167aa6d537b109bb229c231ddce4616974c4da71")
        self.assertEqual(digest(johto.MANIFEST.read_bytes()),
                         "21a1be10d2e6b380599dec3247059d215ed08194b17eae193c2df124b07011db")
        rows = json.loads(johto.MANIFEST.read_text())
        donor = {tuple(r[:3]): None for r in reversed(rows)}
        reused = {int(r[3], 16) for r in rows if int(r[3], 16) < 0x1000}
        flags = dict(assignments("johto", rows, donor, reused))
        self.assertEqual(Counter(k for _, k, _ in flags), {"v": 150, "h": 66})
        self.assertEqual(len(reused), 54)
        self.assertEqual(set(flags.values()) - reused, set(range(0x1100, 0x11A2)))
        self.assertEqual(flags["WhirlIslands_B1F", "v", 2], 0x8E3)
        self.assertEqual(flags["GoldenrodCity_UndergroundTunnel", "v", 10], 0x4E)
        self.assertEqual(len(johto.OVERRIDES), 4)
        self.assertFalse(any(n.endswith("_PokemonCenter_2F") or n in johto.LEGACY_FALLBACK_MAPS
                             or n in ("SlowpokeWell_B1F", "RadioTower_ObservationDeck") for n, _, _ in flags))
        with self.assertRaises(ValueError):
            list(assignments("johto", rows, donor, reused - {0x8E3}))

    def test_sinnoh_permanent_ids(self):
        self.assertEqual(PINS["sinnoh_gba"][1], "762efac5eda195c59af3962cb39043c899720dc3")
        self.assertEqual(digest(sinnoh.MANIFEST.read_bytes()),
                         "25a0a7b0225ae5f218855820f1424a5a7c4fb550d0cd72809b547ebe57beec61")
        self.assertEqual(len(set(sinnoh.SOURCES.values())), 374)
        rows = json.loads(sinnoh.MANIFEST.read_text())
        donor = {tuple(r[:3]): None for r in reversed(rows)}
        released = set(range(0x8E5, 0x917)) | sinnoh.TEMPLE | set(range(0x3025, 0x3030))
        flags = dict(assignments("sinnoh", rows, donor, released))
        self.assertEqual(Counter(k for _, k, _ in flags), {"v": 265, "h": 221})
        self.assertTrue(set(sinnoh.OVERRIDES) | set(sinnoh.ELEVATIONS) <= flags.keys())
        self.assertEqual(set(flags.values()) - released, set(range(0x1240, 0x140D)))
        self.assertEqual(len(released - set(flags.values())), 38)
        self.assertEqual(flags["Route224", "v", 15], 0x3025)
        self.assertEqual(flags["Route202", "v", 6], 0x8E6)
        self.assertEqual(flags["Route207", "v", 9], 0x1302)
        self.assertTrue(sinnoh.TEMPLE <= set(flags.values()))
        self.assertTrue((sinnoh.TURNBACK | {ITEMFINDER, 0x3028, 0x302F}).isdisjoint(flags.values()))
        self.assertEqual(len([k for k in sinnoh.ELEVATIONS if k[1] == "v"]), 7)
        with self.assertRaises(ValueError):
            list(assignments("sinnoh", rows, donor, released - {0x3025}))

    def test_sinnoh_migration_rejects_unrelated_or_renumbered_rewards(self):
        released = set(range(0x8E5, 0x917)) | sinnoh.TEMPLE | sinnoh.TURNBACK | set(range(0x3025, 0x3030))
        legacy = [dict(flag_id=f, map=str(f), local_id=1, x=1, y=1, item="first") for f in sorted(released)]
        flags = {int(r[3], 16) for r in json.loads(sinnoh.MANIFEST.read_text()) if r[1] == "v"}
        active = [dict(r, item="second") if r["flag_id"] >= 0x3025 else dict(r, x=2)
                  for r in legacy if r["flag_id"] in flags]
        active.extend(dict(flag_id=f) for f in sorted(flags - released))
        result = dict(visible=active, retired=sorted(released - flags - sinnoh.TURNBACK))
        self.assertEqual(sinnoh.migration(legacy, result),
                         dict(replaced=9, same_map=16, appended=240, retained=3, retired=38))
        for change in (dict(map="other"), dict(local_id=2), dict(item="unrelated")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                sinnoh.migration(legacy, dict(result, visible=[dict(active[0], **change), *active[1:]]))
        with self.assertRaises(ValueError):
            sinnoh.migration(legacy, dict(result, retired=sorted(released - flags)))

    def test_three_region_owners(self):
        all_rows = [r for manifest in (MANIFEST, johto.MANIFEST, sinnoh.MANIFEST)
                    for r in json.loads(manifest.read_text())]
        self.assertEqual(Counter(r[1] for r in all_rows), {"v": 492, "h": 386})
        flags = {int(r[3], 16) for r in all_rows}
        self.assertEqual(len(flags), 878)
        self.assertEqual(len(flags & set(range(0x1000, 0x14C0))), 794)
        self.assertTrue(flags.isdisjoint({ITEMFINDER, *range(0x1F4, 0x264)}))

    def test_virtual_event_flag_boundaries(self):
        from types import SimpleNamespace
        from tools.gba_m9_verify import event_flag

        record = bytearray(1024)
        game = SimpleNamespace(record=lambda: record)
        boundaries = {0x1000: 181, 0x10D7: 207, 0x10D8: 408, 0x10FF: 412,
                      0x1100: 85, 0x11D7: 111, 0x11D8: 413, 0x123F: 425,
                      0x1240: 373, 0x1317: 399, 0x1318: 426, 0x14BF: 478}
        for flag, offset in boundaries.items():
            record[offset] = 1 << (flag & 7)
            self.assertEqual([f for f in range(0x1000, 0x14C0) if event_flag(game, f)], [flag])
            record[offset] = 0

    def test_reject_silent_reassignment(self):
        sample = {("A", "v", 1): {}, ("B", "h", 2): {}}
        a, b = ["A", "v", 1, "0x1000"], ["B", "h", 2, "0x1001"]
        for rows in ([a], [b, b], [a, b, b], [a, [*b[:3], "0x270"]], [a, [*b[:3], "0x1100"]],
                     [a, [*b[:3], "0x1000"]], [a, [*b[:3], hex(ITEMFINDER)]]):
            with self.assertRaises(ValueError):
                list(assignments("kanto", rows, sample, PICKUP_SLOTS))

    def test_hidden_encoding(self):
        flags = [i for bank in BANKS.values() for i in bank]
        self.assertEqual(flags, list(range(0x1000, 0x14C0)))
        self.assertEqual([len(bank) for bank in BANKS.values()], [256, 320, 640])
        for flag in flags:
            word = hidden_word(2047, 2048, flag, 127, False)
            self.assertEqual((word & 2047, 0x1F4 + ((word >> 11) & 8191), word >> 24), (2047, flag, 127))
        for item, count, flag, qty, foot in ((0, 10, 4096, 1, False), (10, 10, 4096, 1, False),
                                             (2048, 2050, 4096, 1, False), (1, 10, 499, 1, False),
                                             (1, 10, 8692, 1, False), (1, 10, 4096, 0, False),
                                             (1, 10, 4096, 128, False), (1, 10, 4096, 1, True)):
            with self.assertRaises(ValueError):
                hidden_word(item, count, flag, qty, foot)

    def test_approaches(self):
        grid = (5, 1, [0x3000] * 4 + [0x3C00], [0], [], 512)
        room = dict(id="MAP_TEST", object_events=[], warp_events=[dict(x=0, y=0)], bg_events=[], coord_events=[])
        item = dict(kind="h", x=4, y=0, elevation=3)
        check_positions(grid, [], room, [item], set())
        self.assertEqual(item["approach"], (3, 0))
        for rows, blocked in (([item, item], set()), ([dict(item, kind="v")], set()),
                              ([dict(item, elevation=4)], set()), ([item], {(3, 0)})):
            with self.assertRaises(ValueError):
                check_positions(grid, [], room, rows, blocked)
        room["object_events"] = [dict(object_event(2, 0, "MAN_1", "Talk"), movement_range_x=2,
                                      movement_type="MOVEMENT_TYPE_WALK_LEFT_AND_RIGHT")]
        with self.assertRaises(ValueError):
            check_positions(grid, [], room, [item], set())
        room.update(object_events=[], bg_events=[dict(type="sign", x=4, y=0)])
        with self.assertRaises(ValueError):
            check_positions(grid, [], room, [dict(item, x=3, kind="v")], set())
