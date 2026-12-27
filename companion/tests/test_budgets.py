import unittest,os
from pathlib import Path
from decimal import Decimal as D
from analysis.synthesis import ROOT,read,check_grid,groups,branch,series
from analysis.revision_budget import BudgetPoint,observed_at,brackets
from analysis.fresh import output_dir
BASE = output_dir()
def observed(g):
 r,s=[branch(sorted(g,key=lambda x:D(x['budget'])),side) for side in ('real','assisted')]
 if not r or r[-1].score is None:return None
 return series(r,s,r[-1].score,1 if g[0]['orientation']=='higher' else -1)[0]
class Budget(unittest.TestCase):
 def test_gaps_equal_zero(self):
  pts=[BudgetPoint(str(n),D(n),None if v is None else D(v)) for n,v in enumerate([4,5,None,2])]
  self.assertEqual(observed_at(pts,D(4),-1).budget,3)
  self.assertFalse(brackets(pts,D(4),-1))
  self.assertFalse(brackets(pts,D(2),-1))
  self.assertEqual(len(brackets([pts[1],pts[3]],D(4),-1)),1)
 def test_key_boundaries(self):
  g=[x for x in read('data/grid_observations.csv') if x['key']=='UAVid-SkyScenes-JT-Road']
  check_grid(g)
  with self.assertRaises(ValueError):check_grid(g+g[:1])
  with self.assertRaises(ValueError):check_grid(g[:-1]+[dict(g[-1],unit='shots')])
  g.sort(key=lambda x:D(x['budget']))
  g[-1]['real']=''
  self.assertIsNone(observed(g))
 def test_reused_reference(self):
  ids={x['key'] for x in read(BASE/'A.csv')}
  G={k:g for k,g in groups(read('data/grid_observations.csv'),'key').items() if k in ids}
  before={k:observed(g) for k,g in G.items()}
  i='UAVid-target-100%-Road'
  expected={k for k,g in G.items() if max((x for x in g if x['real_id']),key=lambda x:D(x['budget']))['real_id']==i}
  self.assertGreater(len(expected),1)
  for g in G.values():
   for x in g:
    if x['real_id']==i:x['real']='74.42'
  after={k:observed(g) for k,g in G.items()}
  self.assertEqual({k for k in G if before[k]['target']!=after[k]['target']},expected)
  self.assertTrue(any(before[k]['result']==after[k]['result'] for k in expected))
  self.assertTrue(all(after[k]==before[k] for k in G.keys()-expected))
 def test_intersection_vs_complete(self):
  m=read(BASE/'matched_series.csv')
  self.assertEqual(sum(int(x['uniform_common']) for x in m),132)
  self.assertEqual({x['key'] for x in m if x['lower']=='0' and x['result']=='same'},{'cowpea-r3-3-3','cowpea-r3-4-3'})
  for x in m:
   r,s=map(lambda f:set(x[f].split('|')),('real_support','assisted_support'))
   eq=r==s and len(r)>=2 and not x['missing']
   self.assertEqual(eq,x['identical']=='1')
   if eq:self.assertEqual(all(D(y.split('=')[1])>0 for y in x['differences'].split('|')),x['uniform']=='1')
  self.assertEqual(sum(int(x['uniform']) for x in m),112)
 def test_adverse(self):
  x=next(x for x in read(BASE/'B.csv') if x['key']=='DAFormer-UAVid-SynDrone-JT-Human')
  self.assertEqual(tuple(D(x[k]) for k in ('target','real_min','assisted_min')),(D('41.25'),100,200))
  self.assertTrue(all(D(x[k])>100 for k in ('linear','log')))
 def test_no_unearned_diet_control(self):
  rows=[v for v in read(BASE/'A.csv') if v['key'].startswith('P129-R4-MM-')]
  self.assertEqual({x['metric'] for x in rows},{'mAP50','FNR'})
  self.assertTrue(all(x['real_at_pass']=='no' and x['missing'] and D(x['assisted_min'])==D('.002') for x in rows))

