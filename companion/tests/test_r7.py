"""Targeted regression tests for the adjudicated panels and retrospective checks."""
import json, os, unittest
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
from analysis.synthesis import read, ROOT, member, tier
from analysis.robustness import active_partial, support, GEN, SAT, AERO, DIETER, ANTONY, POLYP, SHEN
from analysis.fresh import output_dir
BASE = output_dir()

class Reassessment(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=read(BASE/'A.csv')
        cls.c=read(BASE/'C.csv')
        cls.s={r['scenario']:r for r in read(BASE/'r7_sensitivity.csv')}
        cls.m=read(BASE/'r7_members.csv')

    def test_distinct_support(self):
        points=[dict(budget='1',real='0',assisted=''),dict(budget='2',real='',assisted='3'),
                dict(budget='5',real='1',assisted='2')]
        self.assertEqual(support(points),(True,False))
        points[0]['real']=''
        self.assertEqual(support(points),(False,False))

    def test_superseded(self):
        a=dict(report_id='x',panel_id='a',coverage='partial')
        b=dict(a,panel_id='b',supersedes='a',coverage='inspected')
        self.assertFalse(active_partial([b,a]))
        self.assertEqual(active_partial([a,b,dict(a,panel_id='c')]),{'x'})
        with self.assertRaises(ValueError):active_partial([dict(a,supersedes='b'),b])

    def test_nested_controls(self):
        for level,expected in [('strict',True),('qualified',True),('practical_only',False),('excluded',False)]:
            self.assertEqual(member(dict(tier=level),'comparable'),expected)
        v=dict.fromkeys('architecture initialization optimization access evaluation exposure'.split(),'matched')
        self.assertEqual(tier([v]),'strict')
        self.assertEqual(tier([dict(v,access='unresolved'),v]),'qualified')
        self.assertEqual(tier([v,dict(v,exposure='different')]),'practical_only')

    def test_one_real_gradient(self):
        a,=[x for x in self.a if x['report_id'] in (GEN,SAT,AERO,SHEN)]
        self.assertEqual((a['report_id'],a['target'],a['real_min'],a['assisted_min'],a['result'],a['tier']),
                         (GEN,'36.52','50','50','same','qualified'))
        self.assertNotEqual(a['archive'],'archival')
        b,=[x for x in read(BASE/'B.csv') if x['report_id']==GEN]
        self.assertEqual((b['lower'],b['upper'],b['structural'],b['result']),('40','50','1','below'))
        self.assertAlmostEqual(float(b['linear']),40+10*.43/1.65,places=10)
        rows=sorted([r for r in self.c if r['report_id']==GEN],key=lambda x:D(x['budget']))
        self.assertEqual([x['budget'] for x in rows],'1 2 5 10 20 30 40 50'.split())
        self.assertEqual([x['real_score'] for x in rows],'11.76 16.07 19.52 25.29 29.32 33.02 34.39 36.52'.split())
        self.assertEqual([x['assisted_score'] for x in rows],'14.84 18.42 22.91 27.62 31.76 34.70 36.09 37.74'.split())
        self.assertTrue(all(x['result']=='gain' for x in rows))
        self.assertEqual([D(rows[i]['delta']) for i in (2,6)],[D('3.39'),D('1.70')])

    def test_fixed_controls(self):
        v=[x for x in self.c if x['report_id']==SAT]
        self.assertEqual(len({x['real_id'] for x in v}),1)
        self.assertEqual({x['real_score'] for x in v},{'46.34'})
        self.assertEqual(sorted(x['assisted_score'] for x in v),'46.56 47.40 47.77 48.36 48.97'.split())
        self.assertTrue(all(x['budget']=='100' and 'LoveDA' in x['benchmark'] for x in v))
        t=[x for x in self.c if x['report_id']==AERO]
        self.assertEqual(Counter(x['tier'] for x in t),{'qualified':50,'practical_only':4})
        self.assertEqual(Counter(x['result'] for x in t),{'gain':47,'decline':4,'tie':3})
        self.assertEqual(len([x for x in t if x['key'].startswith('R7-P037-T7-')]),10)
        self.assertEqual(len([x for x in self.c if x['report_id']==SHEN]),16)

    def test_membership(self):
        a=[x for x in self.a if x['tier'] in ('qualified','strict')]
        c=[x for x in self.c if x['tier'] in ('qualified','strict')]
        self.assertEqual(len(set(x['family'] for x in a)),18)
        self.assertEqual(len([x for x in a if x['report_id']==DIETER]),2)
        self.assertEqual(len([x for x in c if x['report_id']==ANTONY]),216)
        self.assertFalse(any(x['report_id']==POLYP for x in a+c))
        prior={x['retained_report'] for x in read('provenance/r6/candidate_decisions.csv') if x['retained_report']}
        from analysis.r8_policy import prior_rows, LVIS
        historical=[x for x in c if x['report_id'] in prior and x['key'] not in LVIS]+prior_rows()['C']
        self.assertEqual(len(historical),3682)
        self.assertEqual(len(historical)-int(self.s['C_no_disputed']['n']),54)
        self.assertEqual((self.s['C_no_additions']['gain'],self.s['C_no_additions']['n']),('2555','3603'))
        self.assertEqual((self.s['no_gen']['smaller'],self.s['no_gen']['n']),('67','246'))
        self.assertEqual((self.s['uniform']['same_families'],self.s['uniform']['positive_families']),('12','4'))
        self.assertEqual(sum(x['result']=='smaller' and x['access']=='matched' for x in a),0)
        self.assertEqual(len(set(x['anchor'] for x in a)),110)
        self.assertEqual({x['key'] for x in read(BASE/'r7_first_pass.csv')},
                         {x['key'] for x in a+prior_rows()['A']})
        self.assertTrue(any(x['first_cell']!=x['target_cell'] for x in read(BASE/'r7_first_pass.csv')))
        for code,row in self.s.items():
            members=[(r['key'],r['budget']) for r in self.m if r['scenario']==code]
            self.assertEqual(len(set(members)),int(row['n']),code)
            self.assertEqual(len(set(members)),len(members),code)

