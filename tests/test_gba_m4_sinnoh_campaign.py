"""Identity and source guards for authored M4-only Sinnoh campaign data."""
import json
from pathlib import Path
import re
import tempfile
import unittest

from tools import gba_gen_trainers
from tools.ds_to_gba import sinnoh_story, sinnoh_runtime_maps, sinnoh_campaign, sinnoh_m4

ROOT = Path(__file__).resolve().parents[1]


class SinnohEncounterTests(unittest.TestCase):
    def test_named_opponents_have_five_tiers_and_one_regional_identity(self):
        data = json.loads((ROOT / 'content/rules/trainers.json').read_text())
        rows = sinnoh_story.named_encounters()
        self.assertEqual(len(data['trainers']), 28)
        self.assertEqual([r['global_id'] for r in rows], list(range(1904, 1932)))
        self.assertEqual([r['role'] for r in rows].count('gym'), 8)
        self.assertEqual([r['role'] for r in rows].count('elite'), 4)
        self.assertEqual([r['role'] for r in rows].count('champion'), 1)
        self.assertEqual(len({r['trainer_class'] for r in data['trainers'] + rows}), 56)
        for row in rows:
            self.assertEqual(row['region'], 3)
            self.assertNotEqual(row['global_id'] - 1903, 864)
            self.assertEqual(len(row['teams']), 5)
            for team in row['teams']:
                self.assertTrue(1 <= len(team) <= 6)
                self.assertTrue(all(0 <= dex <= 493 for dex in team))
                self.assertEqual(team.count(0), int(row['name'] == 'Barry'))
                if row['name'] == 'Cynthia':
                    self.assertEqual(team[-1], 445)
        self.assertEqual(len([r for r in rows if r['name'] == 'Barry']), 5)
        self.assertNotIn('JUPITER_ACUITY', {r['encounter'] for r in rows})

    def test_registration_matches_declared_global_ids_and_does_not_allocate_tier_ids(self):
        with tempfile.TemporaryDirectory() as work:
            tree = Path(work)
            (tree / 'include').mkdir()
            (tree / 'src/data').mkdir(parents=True)
            (tree / 'test/battle').mkdir(parents=True)
            header = (ROOT / 'engine/gba/include/horizon_gba_trainer_ids.h').read_text()
            (tree / 'include/horizon_gba_trainer_ids.h').write_text(header)
            for name in ('src/data/trainers.party', 'test/battle/trainer_control.party'):
                (tree / name).write_text('')
            registry = sinnoh_story.register_trainers(tree)
            self.assertEqual(len(registry), 28)
            for name in ('src/data/trainers.party', 'test/battle/trainer_control.party'):
                symbols = re.findall(r'=== (\w+) ===', (tree / name).read_text())
                self.assertEqual(set(symbols), set(registry))
                self.assertEqual(len(symbols), len(registry))
            self.assertEqual({r['slot'] for r in registry.values()}, set(range(1, 29)))
            (tree / 'include/horizon_gba_trainer_ids.h').write_text(header.replace('ROARK 1904', 'ROARK 1905'))
            with self.assertRaisesRegex(ValueError, 'mismatched native trainer ID'):
                sinnoh_story.register_trainers(tree)

    def test_old_profile_rosters_remain_preprocessor_isolated(self):
        body = gba_gen_trainers.render(json.loads((ROOT / 'content/rules/trainers.json').read_text()))
        start = body.index('#ifdef HORIZON_M4_SINNOH_FOUNDATION')
        stop = body.index('#endif', start)
        self.assertEqual(body[start:stop].count('.archetype ='), 28)
        self.assertNotIn('TRAINER_BARRY', body)

    def test_d022_locked_anchors_are_on_foot_and_distinct_from_the_harbor(self):
        donor = ROOT / '.local/pokeplatinum'
        if not donor.is_dir():
            self.skipTest('Private Platinum donor unavailable')
        by = {m['header']: m for m in sinnoh_runtime_maps.read_maps(donor)}
        self.assertEqual(len(sinnoh_story.GIFTS), 8)
        for name, header, (x, y), _, mirror in sinnoh_story.GIFTS:
            m = by[header]
            self.assertFalse(m['raw'][y * m['width'] + x] & 0x8000, name)
            self.assertNotEqual(m['packed'], 0x5256)
            if mirror:
                self.assertTrue(0x4E2 <= mirror <= 0x4EF)
        self.assertEqual(sinnoh_story.GIFTS[2][1:3], ('SOLACEON_RUINS_ROOM_7', (6, 7)))
        self.assertEqual(sinnoh_story.GIFTS[5][1], 'IRON_ISLAND')
        self.assertEqual(sinnoh_story.GIFTS[6][2], (8, 49))


class SinnohFinalCampaignTests(unittest.TestCase):
    def test_story_ledger_claims_only_reviewed_receipts(self):
        data=sinnoh_m4.ledger()
        receipts=[e[4] for e in sinnoh_campaign.EVENTS]
        self.assertEqual(len(receipts),len(set(receipts)))
        self.assertEqual(data['campaign_allocations']['receipts'],{str(e[4]):e[0] for e in sinnoh_campaign.EVENTS})
        claimed=set(receipts)|{int(n) for n in data['campaign_allocations']['distortion']}|{204}
        self.assertTrue(claimed<=set(range(128,176))|set(range(192,216)))
        self.assertFalse(claimed & (set(range(152,156))|set(range(160,174))))
        self.assertEqual(sinnoh_campaign.DW[-1],'DISTORTION_WORLD_GIRATINA_ROOM')
        self.assertEqual(len(sinnoh_campaign.DW),9)

    def test_platinum_acuity_is_a_witness_and_storage_keys_are_distinct(self):
        by={e[0]:e for e in sinnoh_campaign.EVENTS}
        self.assertEqual(by['AcuityWitness'][7:9],(0,0))
        self.assertEqual(by['StorageKey'][4],151)
        self.assertEqual(by['GalacticKey'][4:6],(156,151))
        self.assertEqual(by['ReleaseTrio'][4:6],(159,158))
        self.assertEqual(by['SpearTag'][7:10],(1930,1931,'BARRY'))
        self.assertEqual(by['RowanDebrief'][4:6],(199,198))
