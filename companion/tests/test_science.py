"""R1 anchor tests. Expected budgets below use separate table arithmetic."""
import csv
import json
import os
import re
import unittest
from collections import Counter,defaultdict
from decimal import Decimal as D
from fractions import Fraction as Q
from itertools import product
from pathlib import Path
from analysis.synthesis import (ROOT, read, brackets, crossed, observed_at, BudgetPoint as Pt, member,
                                tier, check_grid, DOMAINS)
from analysis.e7_solver import Arm, Requirement, Interval, solve, evaluate

from analysis.fresh import output_dir
BASE = output_dir()


def load(name):
    return read(BASE/(name+'.csv'))


class Rules(unittest.TestCase):
    def test_missing_point_and_first_pass(self):
        p=[Pt(str(i),D(i),D(v)if v else None)for i,v in enumerate(['9','1',None,'6','3','9'])]
        self.assertEqual(observed_at(p,D(5),1),p[3])
        self.assertIsNone(crossed(p,p[-1],p[3],D(5),1))
        self.assertEqual([(x.lower.budget,x.entry)for x in brackets(p,D(5),1)],[(3,False),(4,True)])
        self.assertIsNone(observed_at(p[:3],D(5),1))
        self.assertFalse(brackets(p[3:5],D(6),1))
        self.assertEqual(observed_at(p,D(1),-1),p[1])

    def test_unresolved_is_distinct_from_difference(self):
        row=dict.fromkeys(DOMAINS,'matched')
        self.assertEqual(tier([row]),'strict')
        self.assertEqual(tier([row,dict(row,exposure='unresolved')]),'qualified')
        self.assertEqual(tier([row,dict(row,exposure='different')]),'practical_only')
        self.assertEqual(tier([dict(row,evaluation='different')]),'excluded')

    def test_incompatible_grid(self):
        x=read('data/grid_observations.csv')[0]
        for k in ('unit','cohort','model','metric','classes','scale','split','variant','orientation'):
            with self.assertRaises(ValueError):
                check_grid([x,dict(x,budget='876',**{k:'other'})])
        with self.assertRaises(ValueError):check_grid([x,x.copy()])

    def test_order_solver_against_exhaustive_small_grid(self):
        # All weak orders on four variables in [0,1] occur on these four levels.
        def f(n,a,b):return Arm(str(n),n,(Requirement(a,'t'),Requirement(b,'u')))
        R=[f(1,'b','u'),f(2,'t','u')]
        S=[f(1,'a','b'),f(2,'t','u')]
        box={x:Interval(0,1)for x in 'abtu'}
        brute={evaluate(R,S,dict(zip('abtu',z))) for z in product([Q(i,3)for i in range(4)],repeat=4)}
        self.assertEqual(set(solve(R,S,box)),brute)
        self.assertTrue(all(x.real.budget in (1,2)for x in brute))


class SourceCases(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a={x['key']:x for x in load('A')}
        cls.b={x['key']:x for x in load('B')}
        cls.c=load('C')
        cls.j={x['key']:x for x in load('joint')}
        cls.g=read('data/grid_observations.csv')
        cls.stats=json.loads((BASE/'claims.json').read_text(encoding='utf8'))

    def test_deepfish_across_comparison_ids(self):
        k='DomainRAG-DeepFish-main'
        r=self.a[k]
        # Table 1, supports 1,5,10. 41.6 and 43.8 exceed 38.5. Both one-shot scores miss.
        self.assertEqual((r['target'],r['real_min'],r['assisted_min']),('38.5','5','5'))
        self.assertIn('access',r['differences'])
        self.assertEqual(sum(n.startswith('DomainRAG-')for n in self.a),7)
        ids={x['arm_id']:x['comparison_id']for x in read('data/extracted_arms.csv')}
        self.assertGreater(len({ids[x['real_id']]for x in self.g if x['key']==k and x['real_id']in ids}),1)

    def test_pestnet_and_masks(self):
        q=self.a['Karam-GAN-R50']
        self.assertEqual((q['target'],q['real_min'],q['assisted_min']),('0.943','560','140'))
        self.assertEqual(D(q['saving_pct']),75)
        self.assertIn('images',q['unit'])
        self.assertEqual(q['tier'],'practical_only')
        self.assertEqual(self.j['Karam-GAN']['assisted_min'],'560')
        self.assertEqual(sum(k.startswith('pos-seg-')for k in self.a),8)
        self.assertEqual(sum(x['result']=='shortfall'for k,x in self.a.items()if k.startswith('pos-seg-')),5)

    def test_kupyn_and_instagen(self):
        # 75 + (44.1 - 42.5)/(45.7 - 42.5) * 25 = 87.5.
        k='kupyn-YOLOv5m-sweep-AP'
        self.assertEqual(self.a[k]['result'],'same')
        self.assertAlmostEqual(float(self.b[k]['linear']),87.5,places=8)
        self.assertAlmostEqual(float(self.b[k]['log']),7500**.5,places=8)
        q=next(x for x in self.b.values()if x['report_id']=='feng2024')
        self.assertEqual(q['observed'],'same')
        self.assertAlmostEqual(float(q['linear']),75+25/6,places=8)
        self.assertAlmostEqual(float(q['log']),75*(100/75)**(1/6),places=8)
        self.assertEqual(q['structural'],'1')

    def test_component_and_target(self):
        k='lin-VOC-1000'
        self.assertEqual({n for n in self.a if n.startswith('lin-')},{'lin-COCO-1100','lin-COCO-1110'})
        from analysis.synthesis import branch, series
        from analysis.r8_policy import prior_rows
        old=read('provenance/r8/excluded_grid.csv')
        alts={}
        past={x['key']:x for x in prior_rows()['A']}
        self.assertEqual(set(past),{'lin-VOC-'+s for s in ('1000','1100','1110')})
        for key in past:
            points=sorted([x for x in old if x['key']==key],key=lambda x:D(x['budget']))
            r,s=(branch(points,b) for b in ('real','assisted'))
            self.assertEqual([p.budget for p in r],[1,3,5,10])
            self.assertEqual([str(p.score) for p in r],['52.5','60.8','62.7','61.9'])
            ref=series(r,s,r[-1].score,1)[0]
            for col in ('target','real_min','assisted_min','result'):
                self.assertEqual(str(ref[col]),past[key][col])
            alts[key]={f:str(value) for f,value in series(r,s,max(p.score for p in r),1)[0].items()}
        self.assertEqual([past[k][j]for j in ('target','real_min','assisted_min')],['61.9','5','5'])
        self.assertEqual((alts[k]['target'],alts[k]['result'],alts[k]['assisted_min']),('62.7','larger','10'))
        self.assertEqual(alts['lin-VOC-1100']['assisted_min'],'3')
        self.assertEqual(alts['lin-VOC-1110']['assisted_min'],'1')

    def test_linked_endpoints_and_corrections(self):
        s=[x for x in load('nowruzi')if x['regime']=='mixed']
        self.assertEqual((len(s),sum(bool(x['precision'])for x in s),sum(bool(x['joint_min'])for x in s)),(18,6,3))
        self.assertFalse(any(x['precision']or x['recall']for x in s if 'car'in x['joint']))
        self.assertEqual(self.j['nowruzi-BDD-7D-mixed-person']['assisted_min'],'10')
        self.assertEqual(self.j['fang-coco-yolox']['result'],'unassessed')
        ids={x['arm_id']:x for x in read('data/extracted_arms.csv')}
        corrections=read('provenance/PRIORITY_1_SCORE_CORRECTIONS.csv')
        self.assertEqual(len(corrections),8)
        for x in corrections:self.assertEqual(D(ids[x['arm_id']]['score']),D(x['verified_score']))
        self.assertEqual(len({x['current_grid']for x in load('prior_joint_crosswalk')}),8)

    def test_sky_and_workbook(self):
        k='SkyScenes-1-1'
        self.assertEqual([self.a[k][j]for j in ('target','real_min','assisted_min')],['68.53','200','100'])
        self.assertEqual(self.a['UAVid-SynDrone-JT-Average']['result'],'smaller')
        self.assertEqual(self.j['UAVid-SynDrone-JT']['result'],'shortfall')
        r=next(x for x in self.a.values() if x['report_id']=='Zhang2025GenSeg'and 'JSRT'in x['benchmark'])
        self.assertEqual((r['real_min'],r['assisted_min']),('175','175'))
        self.assertLess(abs(D(r['target'])-D(2800)/3000),D('1e-20'))

    def test_experiment_specific_access(self):
        rf=[x for x in self.c if x['report_id'].startswith('RPT-S-ed356')]
        self.assertEqual({(x['benchmark']=='COCO-2014',x['tier'])for x in rf},{(True,'practical_only'),(False,'qualified')})
        for code,expected in [('RPT-84a','practical_only'),('RPT-S-a66','qualified')]:
            self.assertEqual({x['tier'] for x in self.c if x['report_id'].startswith(code)},{expected})

    def test_duplicates_and_sign(self):
        self.assertEqual(len(self.c),len({(x['real_id'],x['assisted_id'])for x in self.c}))
        self.assertTrue(load('duplicate_pairs'))
        self.assertFalse(any(k.startswith('lin-VOC-') for k in self.a))
        self.assertEqual(len({x['anchor']for k,x in self.a.items()if k.startswith('lin-COCO-')}),1)
        for x in self.c:
            delta=(D(x['assisted_score'])-D(x['real_score']))*(-1 if x['orientation']=='lower' else 1)
            self.assertEqual(x['result'],'decline' if delta<0 else 'gain'if delta>0 else 'tie')

    def test_flow_links_and_claims(self):
        reports=read('data/reports.csv')
        flow=self.stats['flow']
        self.assertEqual((flow['reports'],flow['families']),(len(reports),len({x['selection_study_id']for x in reports})))
        self.assertEqual(flow['reports'],self.stats['search']['reports'])
        self.assertEqual(flow['candidate']['n'],len(self.a)+flow['excluded']['n'])
        self.assertEqual(flow['context']+flow['contributes']['reports'],flow['reports'])
        self.assertEqual({x['old_contrast']for x in load('reconciliation')if x['old_contrast']},{x['contrast_id']for x in read('data/E10_candidates.csv')})
        candidates={x['key']for x in load('candidates')}
        self.assertTrue(candidates<={x['new_key']for x in load('reconciliation')})
        controls={(x['key'],x['budget'])for x in load('control_decisions')}
        self.assertTrue(all((x['key'],x['budget'])in controls for x in load('cells')))
        for d,T in [('A',list(self.a.values())),('B',list(self.b.values())),('C',self.c)]:
            for pop in ('practical','comparable','qualified','strict'):
                z=self.stats[pop][d]
                v=[x for x in T if member(x,pop)]
                self.assertEqual((len(v),len({x['family']for x in v})),(z['n'],z['families']))
                self.assertEqual(sum(x['n']for x in self.stats[pop][d+'_task'].values()),len(v))
                for k,n in Counter(x['result'] for x in v).items():self.assertEqual(z[k],n)
        raw={x['id']:x for x in load('claim_map')}
        self.assertEqual(len(raw),len(load('claim_map')))
        for row in read('provenance/display_claims.csv'):
            self.assertIn(row['id'],raw)
        definitions=[r'\expandafter\def\csname rOne.'+key+r'\endcsname{'+row['printed']+'}'
                     for key,row in raw.items() if not key.startswith(('ranked.','application.'))]
        additional=load('r8_claims')
        for row in additional:
            for field in ('printed','basis','selector'):
                self.assertEqual(row[field],raw[row['id']][field])
        self.assertEqual(set(x['id'] for x in additional),{k for k in raw if k.startswith('r8.')})
        self.assertEqual(len(additional),len(set(x['id'] for x in additional)))
        for row in read('provenance/r8/display_claims.csv'):
            self.assertIn(row['id'],raw)
        self.assertEqual(definitions,[line for f in ('values.tex','r8_values.tex')
                                      for line in (BASE/f).read_text(encoding='utf8').splitlines()])
        for x in raw.values():
            for path in x['basis'].split(' + '):
                fn=BASE/Path(path).name if path.startswith('results/') else ROOT/path
                self.assertTrue(fn.is_file(),path)
        linked={k for k,b in controls}
        for x in load('claim_links'):
            self.assertTrue(x['source'].startswith('https://') and x['locator'])
            self.assertTrue(set(x['series'].split('|')) <= linked)
        self.assertTrue(self.b.keys()<=self.a.keys())
        self.assertTrue(all(x['source'] and x['locator'] for x in load('cells')))

