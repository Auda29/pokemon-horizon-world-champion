"""Public-entry actor reachability, including real converted Sinnoh inventory."""
import argparse
from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools import gba_build
from tools.ds_to_gba import sinnoh_runtime_maps as runtime

ROOT=Path(__file__).resolve().parents[1]


def room(name, floor, *, warps=(), objects=()):
    return dict(id=name,header=name,width=9,height=7,blocks=[0x3000 if (x,y) in floor else 0x3400
                for y in range(7) for x in range(9)],art={(x,y):SimpleNamespace(behavior=0)
                for y in range(7) for x in range(9)},warps=list(warps),connections=[],objects=list(objects))


def actor(x,y,label='HorizonSinnoh_SecretPotion'):
    return dict(x=x,y=y,script=label,flag='FLAG_HORIZON_SINNOH_MIRROR_4E9')


def audit_rooms(maps, **kwargs):
    return runtime.audit_actor_reachability(maps, public_entries={'outside': [(2, 4)]}, **kwargs)


class ActorAccessTests(unittest.TestCase):
    def maps(self):
        main={(x,y) for y in range(1,6) for x in range(1,4)}
        pocket={(x,y) for y in range(2,5) for x in (6,7)}
        a=room('path',main|pocket,warps=[dict(x=2,y=5,dest_map='outside',dest_warp_id=0)],objects=[actor(2,2)])
        b=room('outside',main,warps=[dict(x=2,y=5,dest_map='path',dest_warp_id='0')])
        return [a,b]

    def test_hidden_story_actor_must_have_a_public_interaction_cell(self):
        maps=self.maps();audit=audit_rooms(maps)
        self.assertEqual((audit['map_count'],audit['actor_count']),(2,1))
        maps[0]['objects'][0].update(x=6,y=3)
        with self.assertRaisesRegex(ValueError,'unreachable actor.*SecretPotion'):
            audit_rooms(maps)
        maps[0]['objects'][0]['script']='CustomCampaignScene'
        with self.assertRaisesRegex(ValueError,'unreachable actor.*CustomCampaignScene'):
            audit_rooms(maps,required_scripts={'CustomCampaignScene'})

    def test_door_uses_its_actual_south_landing(self):
        floor={(x,y) for x in range(1,4) for y in (1,2,4,5)}|{(2,3)}
        m=room('path',floor,warps=[dict(x=2,y=3,dest_map='outside',dest_warp_id=0)],objects=[actor(2,1)])
        m['art'][2,3]=SimpleNamespace(behavior=runtime.DOOR)
        outside=self.maps()[1]
        with self.assertRaisesRegex(ValueError,'unreachable actor'):
            audit_rooms([m,outside])

    def test_isolated_self_portal_cannot_seed_a_public_entrance(self):
        maps=self.maps();m=maps[0];m['objects']=[actor(7,3)]
        m['warps'].append(dict(x=6,y=2,dest_map='path',dest_warp_id=1))
        with self.assertRaisesRegex(ValueError,'unreachable actor'):
            audit_rooms(maps)
        # A usable local lift from the public path opens that same pocket.
        m['warps'].append(dict(x=3,y=4,dest_map='path',dest_warp_id=1))
        self.assertEqual(audit_rooms(maps)['actor_count'],1)

    def test_other_active_actors_cannot_block_the_only_interaction_cell(self):
        maps=self.maps();m=maps[0]
        m['objects']=[actor(2,1),*(actor(x,y,'HorizonSinnoh_Barry') for x,y in ((1,1),(3,1),(2,2)))]
        with self.assertRaisesRegex(ValueError,'unreachable actor'):
            audit_rooms(maps)

    def test_solid_and_water_cells_cannot_join_a_public_actor_pocket(self):
        maps=self.maps();m=maps[0]
        for barrier in (0x3400,0x1000):
            for x in range(1,4):m['blocks'][3*9+x]=barrier
            with self.assertRaisesRegex(ValueError,'unreachable actor'):
                audit_rooms(maps)
        m['blocks'][3*9+2]=0x3000
        self.assertEqual(audit_rooms(maps)['actor_count'],1)

    def test_dynamic_clock_water_and_flooded_terraces_are_not_base_floor(self):
        for gym,point in ((1,(9,10)),(4,(14,15)),(7,(5,11))):
            m=dict(id='gym',header='gym',gym=gym,gym_part=0,width=25,height=25,
                   blocks=[0x3000]*625,art={(x,y):SimpleNamespace(behavior=0) for y in range(25) for x in range(25)},
                   warps=[dict(x=12,y=22,dest_map='outside',dest_warp_id=0)],connections=[],objects=[actor(*point)])
            outside=room('outside',{(x,y) for y in range(1,6) for x in range(1,4)},
                         warps=[dict(x=2,y=5,dest_map='gym',dest_warp_id=0)])
            with self.assertRaisesRegex(ValueError,'unreachable actor'):
                audit_rooms([m,outside])
            m['objects']=[actor(12,5,'HorizonSinnoh_Leader')]
            self.assertEqual(audit_rooms([m,outside])['actor_count'],1)

    @unittest.skipUnless(find_spec('PIL'), 'Pillow is required to compile private M4 art')
    def test_355_map_audit_rejects_three_library_actors_when_second_floor_is_partitioned(self):
        lock=json.loads((ROOT/'config/gba-engine.lock.json').read_text())
        upstream,local=gba_build.private_paths(ROOT,lock['base_engine'])
        if not (local/'pokeplatinum').is_dir():self.skipTest('Private Platinum donor unavailable')
        audit = runtime.audit_actor_reachability

        def verify_partition(maps, **kwargs):
            result = audit(maps, **kwargs)
            by_id = {m['id']: m for m in maps}
            for name, start, end in (
                ('ACUITY_LAKEFRONT', (23, 63), (20, 38)),
                ('ROUTE_213', (75, 0), (72, 6)),
            ):
                route = by_id['MAP_SINNOH_' + name]
                occupied = {runtime.warp_point(o) for o in runtime.active_objects(route)}
                floor = runtime.portal_floor(route, occupied, surf=False)
                self.assertIn(start, floor.regions)
                self.assertIn(end, floor.regions)
                self.assertEqual(floor.regions[start], floor.regions[end])
            library = by_id['MAP_SINNOH_CANALAVE_LIBRARY_2F']
            blocks = library['blocks'].copy()
            cells = [(8, 6), (8, 7), (8, 8), (8, 10), (8, 11)]
            actual_floor = [(8, y) for y in range(library['height'])
                            if not blocks[y * library['width'] + 8] & 0xC00]
            self.assertEqual(actual_floor, cells)
            for x, y in cells:
                blocks[y * library['width'] + x] |= 0x400
            partitioned = dict(library, blocks=blocks)
            by_id[library['id']] = partitioned
            # Both stairs still have usable local approaches.
            runtime.actor_access(partitioned, by_id)
            with self.assertRaises(ValueError) as rejected:
                audit(list(by_id.values()), **kwargs)
            self.assertEqual(str(rejected.exception).splitlines(), [
                'CANALAVE_LIBRARY_3F: unreachable actor HorizonSinnoh_Library at (10, 6) from public entrance',
                'CANALAVE_LIBRARY_3F: unreachable actor HorizonSinnoh_LibraryBarry at (12, 6) from public entrance',
                'CANALAVE_LIBRARY_3F: unreachable actor HorizonSinnoh_LibraryAssistant at (8, 6) from public entrance',
            ])
            return result

        with tempfile.TemporaryDirectory(prefix='sinnoh-actor-audit-') as tmp:
            tree=Path(tmp)
            gba_build.prepare_tree(tree,upstream,lock['base_engine']['commit'],
                sorted(patch for patch in (ROOT/'patches/gba').glob('*.patch')
                       if patch.name != '11_world_championship_m5.patch'),
                gba_build.build_inputs(ROOT,argparse.Namespace(profile='m4',command='build')))
            with patch.object(runtime, 'audit_actor_reachability', side_effect=verify_partition) as check:
                report=gba_build.convert_profile(tree,local,lock,'m4')['m4_sinnoh_runtime']
            check.assert_called_once()
            audit=report['actor_audit']
            self.assertEqual((audit['map_count'], audit['actor_count']), (355, 98))
            climbs=report['rock_climb_audit']
            self.assertEqual((len(climbs), sum(len(run['cells']) for run in climbs)), (39, 134))
            route216=next(run for run in climbs if run['map']=='MAP_SINNOH_ROUTE_216')
            self.assertEqual(route216['cells'], [[35,y] for y in range(10,17)])
            self.assertEqual(route216['endpoints'], [[35,9],[35,17]])
            expected=sum(runtime.campaign_actor(o) for m in report['maps'].values() for o in m['object_events'])
            self.assertEqual(audit['actor_count'],expected)
            scripts={row['script'] for row in audit['actors']}
            registered={a['script'] for registry in (report['gift_registry'],report['gym_registry']['actors'],
                        report['campaign_registry']['actors']) for a in registry.values()}
            active={o['script'] for m in report['maps'].values() for o in m['object_events']}
            self.assertTrue(registered & active <= scripts)
            for label in ('SecretPotion','SpearTag','SpearBarry','GiftSurf','LeaderGardenia'):
                self.assertIn('HorizonSinnoh_'+label,scripts)
