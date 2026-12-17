"""Runtime contracts independent of source-pair packing probes."""
from pathlib import Path
import os
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from ds_to_gba.kanto_m4 import ledger
from ds_to_gba.kanto_runtime_maps import validate_graph


class RuntimePolicyTest(unittest.TestCase):
    def test_tagged_encounter_consumer_and_exact_changed_map_allowlist(self):
        engine = ROOT / 'engine/gba'
        code = r'''
#include <assert.h>
#include "horizon_gba_m4.h"
#include "horizon_gba_kanto_maps.h"
#define CHECK_MAP(map) assert(HorizonM4_IsChangedKantoMap(map));
int main(void) {
    HORIZON_KANTO_CHANGED_MAPS(CHECK_MAP)
    for (unsigned map = 0; map < 0x2200; map++) {
        assert(!HorizonM4_IsChangedKantoMap(map));
        assert(HorizonM4_EncounterEligible(map, 0x800, 1, 1));
        assert(!HorizonM4_EncounterEligible(map, 0x900, 1, 0));
    }
    for (unsigned type = 1; type <= 2; type++)
        for (unsigned terrain = 0; terrain <= 2; terrain++)
            for (unsigned original = 0; original <= 1; original++)
                assert(HorizonM4_EncounterEligible(0x2301, 0x800 | (terrain << 8), type, original) == (type == terrain));
    assert(HorizonM4_EncounterEligible(0x2301, 8, 1, 1));
    assert(!HorizonM4_EncounterEligible(0x2301, 8, 1, 0));
    assert(!HorizonM4_IsChangedKantoMap(0x233B));
    assert(!HorizonM4_IsChangedKantoMap(0x4D01));
    assert(!HorizonM4_IsChangedKantoMap(0x4F01));
    assert(HorizonWorld_GetStableIdForMap(0x23, 4) == HORIZON_KANTO_HARBOR_STABLE);
    assert(HorizonWorld_GetRegionForMap(0x4F, 3) == HORIZON_REGION_KANTO);
}
'''
        with TemporaryDirectory() as tmp:
            binary = Path(tmp) / 'contract'
            subprocess.run([os.environ.get('CC', 'cc'), '-std=c11', '-Wall', '-Wextra', '-Werror',
                            '-DHORIZON_M4_HOENN', '-DHORIZON_M4_KANTO_MAPS', '-DHORIZON_HOST_TEST',
                            '-I', str(engine / 'include'),
                            *(str(engine / f'horizon_gba_{n}.c') for n in ('m4', 'world', 'save', 'entry')),
                            '-x', 'c', '-', '-o', str(binary)], input=code, text=True, check=True)
            subprocess.run([str(binary)], check=True)

    def test_graph_rejects_closed_scope_and_dangling_indices(self):
        room = dict(id='MAP_ROOM', name='Room', warp_events=[dict(dest_map='MAP_TOWN', dest_warp_id='0')], connections=None)
        town = dict(id='MAP_TOWN', name='Town', warp_events=[dict(dest_map='MAP_ROOM', dest_warp_id='0')], connections=None)
        validate_graph([room, town], {})
        room['warp_events'][0]['dest_warp_id'] = '1'
        with self.assertRaisesRegex(ValueError, 'dangling warp'):
            validate_graph([room, town], {})
        room['warp_events'][0].update(dest_map='MAP_SAFARI_ZONE_CENTER', dest_warp_id='0')
        with self.assertRaisesRegex(ValueError, 'excluded destination'):
            validate_graph([room, town], {})

    def test_runtime_registry_matches_frozen_ledger_without_archived_maps(self):
        import re
        header = (ROOT / 'engine/gba/include/horizon_gba_kanto_maps.h').read_text()
        active = header.split('#define HORIZON_KANTO_NEW_BINDINGS')[0]
        changed = {int(n, 16) for n in re.findall(r'X\((0x\w+)\)', active)}
        rows = ledger()['maps']
        expected = {int(r['base_hex'], 16) for r in rows if r['disposition'] in ('import', 'retain_m3')}
        self.assertEqual(changed, expected | {0x4C00, 0x4C01, 0x4F00, 0x4F02, 0x4F03, 0x4F04})
        self.assertTrue(changed.isdisjoint(int(r['base_hex'], 16) for r in rows if r['disposition'] == 'archive'))
