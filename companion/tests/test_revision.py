"""Independent table frames and exact arithmetic, no result-table inputs to synthesis."""
import json
import math
import os
import unittest
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import product
from pathlib import Path

from analysis.synthesis import ROOT, read, joint_case
from analysis.resource_audit import FIELDS, flag, resolve

from analysis.fresh import output_dir
BASE = output_dir()


def load(name):
    return read(BASE/(name+'.csv'))


def direction(R,S):
    if S is None:return 'shortfall'
    return 'smaller' if S<R else 'larger' if S>R else 'same'


class Revision(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.G=defaultdict(list)
        cls.observations=read('data/grid_observations.csv')
        for x in cls.observations:cls.G[x['key']].append(x)
        cls.A={x['key']:x for x in load('A')}
        cls.B={x['key']:x for x in load('B')}
        cls.J={x['key']:x for x in load('joint')}
        cls.inv=read('provenance/r3/sky_inventory.csv')
        cls.points={(x['key'],x['budget']):x for x in cls.observations}

    def test_endpoint_and_joint_claims(self):
        stats=json.loads((BASE/'claims.json').read_text(encoding='utf8'))
        for pop in ('practical','comparable','qualified','strict'):
            rows=[r for r in self.A.values() if pop=='practical' or r['tier']==pop
                  or (pop=='comparable' and r['tier'] in ('strict','qualified'))]
            group=stats[pop]['A']
            self.assertEqual(group['no_reduction'],sum(r['result']!='smaller' for r in rows))
            self.assertEqual(group['sky_nowruzi'],sum(r['result']=='smaller' and r['report_id']
                in {'RPT-S-feeb289d4590d1957af1','nowruzi2019'} for r in rows))
        a=stats['comparable']['A']
        self.assertEqual((a['n'],a['no_reduction'],a['smaller'],a['sky_nowruzi']),(244,179,65,53))
        js=[x for x in self.J.values() if x['tier']=='qualified']
        self.assertEqual(Counter(x['result'] for x in js),dict(smaller=6,same=12,shortfall=32,unassessed=4))
        self.assertEqual(Counter(x['report_id'] for x in js if x['result']=='smaller'),
                         {'RPT-S-feeb289d4590d1957af1':3,'nowruzi2019':3})
        key='DAFormer-AeroScapes-SynDrone-JT-'
        m=self.A[key+'Average']
        self.assertEqual((m['target'],m['real_min'],m['assisted_min']),('77.80','100','25'))
        veg=self.G[key+'Vegetation']
        self.assertEqual(max((float(r['assisted']),int(r['budget'])) for r in veg),(94.38,50))
        self.assertEqual(self.A[key+'Vegetation']['target'],'94.48')
        self.assertEqual(self.J[m['joint']]['result'],'shortfall')

    def test_table_frame(self):
        # Design encoded directly from Tables 15–19, independent of the harvest.
        expected=set()
        for t,m,d in [(15,'DeepLabv2','UAVid'),(16,'DeepLabv2','AeroScapes'),(17,'DAFormer','UAVid'),
                    (18,'DAFormer','AeroScapes'),(19,'Rein','UAVid')]:
            endpoints=('Clutter Building Road Tree Low-vegetation Human Vehicle Average'
                if d=='UAVid' else 'Background Bicycle Person Vehicle Vegetation Building Road Sky Average')
            for g,p,e,f in product(['SkyScenes'] if t==19 else ['SkyScenes','SynDrone'],
                                 ['JT','FT'],endpoints.split(),['5','10','25','50','100']):
                expected.add((t,m,d,g,p,e,f))
        observed={(int(z['table']),z['model'].split()[0],z['dataset'],z['generator'],z['policy'],
                  z['endpoint'],z['fraction_pct']) for z in self.inv}
        self.assertEqual(observed,expected)
        self.assertEqual(len(self.inv),len(expected))
        self.assertEqual(Counter(x['table'] for x in self.inv if x['checkpoint']=='new'),
                         {'17':150,'18':180,'19':70})
        self.assertEqual(len(set(x['assisted_id'] for x in self.inv)),760)
        self.assertEqual(len({x['key'] for x in self.inv}),152)
        self.assertEqual({x['key']for x in self.inv},{x['key']for x in self.observations
                         if x['report_id']=='RPT-S-feeb289d4590d1957af1'})
        for z in self.inv:
            self.assertEqual(int(z['budget']),int(z['fraction_pct'])*(2 if z['dataset']=='UAVid' else 1))
            x=self.points[z['key'],z['budget']]
            self.assertEqual(x['variant'],z['generator']+' '+z['policy'])
            self.assertEqual(x['model'],z['model'])
            self.assertEqual(x['benchmark'],z['dataset'])
            self.assertEqual(x['classes'] if x['metric']=='class IoU' else 'Average',z['endpoint'])
            for b in ['real','assisted']:
                v=z['table4_'+('target' if b=='real' else b)] or z[b+'_v2']
                self.assertEqual((x[b],x[b+'_id'],int(x['digits_'+b])),(v,z[b+'_id'],len(v.partition('.')[2])))
            self.assertEqual(self.A[z['key']]['tier'],'qualified' if z['policy']=='JT' else 'practical_only')

    def test_archival_disagreements(self):
        self.assertEqual({(x['key'],x['budget'],x['table4_assisted'],x['assisted_v2']) for x in self.inv
             if x['table4_assisted'] and Q(x['table4_assisted'])!=Q(x['assisted_v2'])},
             {('SkyScenes-3-2','10','70.07','70.7'),('SkyScenes-3-1','50','75.07','75.08')})
        t=load('alternate_scores')
        for k in {x['key']for x in t}:
            self.assertEqual(len({(x['result'],x['assisted_min'],x['B'],x['C']) for x in t if x['key']==k}),1)

    def test_both_diagnostic_readings(self):
        for k,r,s,m,n,l,h,res in [
             ('DAFormer-AeroScapes-SynDrone-JT-Average','67.42 72.23 75.45 77.02 77.80',
             '70.99 76.47 77.94 79.42 75.27','100','25','10','25','smaller'),
             ('DAFormer-UAVid-SynDrone-JT-Human','34.50 35.50 41.03 42.36 41.25',
             '29.86 35.58 40.85 40.65 45.34','100','200','100','200','larger')]:
            a=self.A[k]
            self.assertEqual((a['target'],a['real_min'],a['assisted_min'],a['result']),(r.split()[-1],m,n,res))
            gg=sorted(self.G[k],key=lambda x:Q(x['budget']))
            self.assertEqual([x['real'] for x in gg],r.split())
            self.assertEqual([x['assisted'] for x in gg],s.split())
            self.assertEqual((self.B[k]['lower'],self.B[k]['upper']),(l,h))
            self.assertEqual(self.J[a['joint']]['result'],'shortfall')

    def test_control_and_companion_identity(self):
        used=defaultdict(set)
        for z in self.inv:
            used[z['model'],z['dataset'],z['endpoint'],z['budget']].add(z['real_id'])
            g=self.J[z['joint']]
            self.assertIn(z['key'],g['keys'].split('|'))
            self.assertEqual(int(g['endpoints']),8 if z['dataset']=='UAVid' else 9)
        self.assertEqual(len(used),210)
        self.assertTrue(all(len(v)==1 for v in used.values()))
        self.assertEqual(len(set.union(*used.values())),210)
        name='DAFormer-AeroScapes-SynDrone-JT'
        layers=[[dict(y) for y in self.G[k]] for k in self.J[name]['keys'].split('|')]
        layers[0][0]['assisted']=''
        self.assertEqual(joint_case(name,layers)['result'],'unassessed')

    def test_principal_panel_fixtures(self):
        fixtures=read('provenance/r3/principal_fixtures.csv')
        rid={f['report_id'] for f in fixtures}
        removed=read('provenance/r8/excluded_grid.csv')
        points=dict(self.points)
        for row in removed:
            key=row['key'],row['budget']
            self.assertNotIn(key,points)
            points[key]=row
        self.assertEqual(len(rid),12)
        self.assertEqual({(x['key'],x['budget'])for x in fixtures},
            {(x['key'],x['budget'])for x in points.values() if x['report_id'] in rid})
        for x in fixtures:
            v=points[x['key'],x['budget']]
            for b in ('real','assisted'):
                self.assertEqual(v[b+'_id'],'' if x[b+'_id']=='-' else x[b+'_id'])
                if x[b] not in ('-',''):
                    self.assertEqual(Q(v[b]),Q(x[b]))
                    self.assertEqual(int(v['digits_'+b]),len(x[b].partition('.')[2]))
                else:self.assertFalse(v[b])

    def test_rational_first_entry_and_brackets(self):
        found=set()
        for k,x in self.A.items():
            g=self.G[k]
            sign=1 if x['orientation']=='higher' else -1
            R,S=[sorted((Q(v['budget']),Q(v[b]) if v[b] else None) for v in g if v[b+'_id']) for b in ('real','assisted')]
            target=R[-1][1]
            self.assertEqual(Q(x['target']),target)
            m,n=(min((i for i,j in w if j is not None and sign*(j-target)>=0),default=None) for w in (R,S))
            self.assertEqual((Q(x['real_min']),Q(x['assisted_min']) if x['assisted_min'] else None),(m,n))
            self.assertEqual(x['result'],direction(m,n))
            if n is None:continue
            j=[p for p,s in S].index(n)
            if j==0 or S[j-1][1] is None or S[j][1]==target:continue
            found.add(k)
            lo,before=S[j-1]
            t=(target-before)/(S[j][1]-before)
            self.assertTrue(0<t<1)
            v=self.B[k]
            self.assertEqual((Q(v['lower']),Q(v['upper'])),(lo,n))
            self.assertTrue(math.isclose(float(v['linear']),float(lo+t*(n-lo)),rel_tol=1e-11))
            self.assertTrue(math.isclose(float(v['log']),float(lo)*float(n/lo)**float(t),rel_tol=1e-11))
        self.assertEqual(found,set(self.B))

    def test_local_pair_directions(self):
        seen=set()
        for x in load('C'):
            y=self.points[x['key'],x['budget']]
            self.assertEqual((x['real_id'],x['assisted_id']),(y['real_id'],y['assisted_id']))
            z=(Q(y['assisted'])-Q(y['real']))*(1 if y['orientation']=='higher' else -1)
            self.assertEqual(x['result'],'tie' if not z else 'gain' if z>0 else 'decline')
            self.assertNotIn((y['real_id'],y['assisted_id']),seen)
            seen.add((y['real_id'],y['assisted_id']))

    def test_joint_intersection(self):
        for jid,x in self.J.items():
            if x['result']=='unassessed':continue
            keys=x['keys'].split('|')
            self.assertTrue(all(k in self.A for k in keys))
            minima=[]
            for b in ('real','assisted'):
                sets=[]
                for k in keys:
                    gg=self.G[k]
                    test=Q(self.A[k]['target'])
                    sign=1 if self.A[k]['orientation']=='higher' else -1
                    sets.append({Q(v['budget'])for v in gg if v[b] and sign*(Q(v[b])-test)>=0})
                minima.append(min(set.intersection(*sets),default=None))
            self.assertEqual(direction(*minima),x['result'],jid)

    def test_resource_release_gate(self):
        old=read('provenance/r3/previous_links.csv')
        self.assertEqual(Counter(x['status'] for x in old),{'missing':79,'partial':4,'linked':45})
        self.assertTrue(all(x['states']=='not_yet_coded'for x in old if x['status']=='linked'))
        points=load('resource_points')
        self.assertEqual({(x['key'],x['budget'],x['assisted_id']) for x in points},
              {(x['key'],x['budget'],x['assisted_id']) for x in self.observations if x['assisted_id']})
        for state in ['linkage_missing','not_yet_coded']:
            self.assertEqual(sum(x[f]==state for x in points for f in FIELDS),0,state)
        pest=next(x for x in points if x['key']=='Karam-GAN-R50')
        self.assertEqual((pest['extra_annotation_state'],pest['labelled_target_generator_state']),('present','present'))
        self.assertTrue(flag('present|unresolved'))
        self.assertFalse(flag('absent'))
        self.assertEqual(set(resolve(self.observations[0],{},{}).values()),{'linkage_missing'})

    def test_coverage_and_dispositions(self):
        panels=read('provenance/r6/panels.csv')
        self.assertTrue(all(x['locator'] and x['rationale'] and x['disposition'] and x['source'] for x in panels))
        self.assertEqual(len(set(x['panel_id']for x in panels)),len(panels))
        self.assertTrue({x['report_id']for x in self.observations}<={x['report_id']for x in panels})
        self.assertEqual({x['report_id']for x in load('source_coverage')},{x['report_id']for x in read('data/reports.csv')})
        restored={f'XPaste-{i}-Copy-Paste-{s}' for i in (1,2) for s in ('all','rare')}
        old={x['key']:x for x in read('provenance/r3/selection_scenarios.csv')}
        self.assertEqual(set(old)&self.G.keys(),restored)
        for k in restored:
            row,=self.G[k]
            for f in ('report_id','family','real','assisted','real_id','assisted_id','budget','metric'):
                self.assertEqual(old[k][f],row[f])
        self.assertTrue(any(x['disposition']=='excluded' for x in panels))
        self.assertEqual(self.A['MPAD-COCO-synthesis-nAP']['tier'],'practical_only')
        self.assertEqual(self.A['MPAD-COCO-synthesis-nAP50']['tier'],'qualified')


    def test_reopened_sources(self):
        for split,anchor in enumerate(['66.5','52.8','60.8'],1):
            a=self.A[f'MPAD-VOC-Set-{split}-synthesis-nAP50']
            self.assertEqual((a['target'],a['real_min'],a['assisted_min']),(anchor,'10','1'))
            self.assertEqual(a['archive'],'archival')
        self.assertEqual(self.J['R3-d6e7183fbe7407d4e99c']['result'],'unassessed')
        self.assertEqual(self.A['Kearney-001']['target'],'42.9')
        for k in ('cowpea-r3-4-2','cowpea-r3-4-5'):
            x=self.A[k]
            self.assertEqual((x['anchor_budget'],x['target'],x['real_min'],x['assisted_min']),('10','14.9','10','5'))
        self.assertNotIn('cowpea-r3-4-2',self.B)
        self.assertIn('cowpea-r3-4-5',self.B)
        self.assertEqual(self.A['HandsOff-1-HandsOff-mIoU']['target'],'0.6197')

    def test_update_flow(self):
        base=json.loads((ROOT/'provenance/coverage/flow.json').read_text())
        now=json.loads((ROOT/'provenance/r3/flow.json').read_text())
        records=read('provenance/r3/screening.csv')
        queries=read('provenance/r3/queries.csv')
        self.assertEqual(len(records),sum(int(x['captured'])for x in queries))
        self.assertEqual(len(records),int(queries[0]['reported']))
        self.assertEqual(now['updated_candidates'],base['updated_candidates']+sum(not x['join']for x in records))
        self.assertEqual(now['updated_discovery_records'],base['updated_discovery_records']+len(records))
        self.assertEqual(now['updated_candidates'],sum(now['updated_screening'].values()))
        self.assertEqual(now['full_text_assessed'],base['full_text_assessed']+1)
        self.assertEqual(now['updated_screening']['full_text_excluded'],sum(now['full_text_primary_exclusion_crosswalk'].values()))
        self.assertTrue({x['join'] for x in records if x['join']}<={x['record_id']for x in read('provenance/coverage/screening.csv')})
