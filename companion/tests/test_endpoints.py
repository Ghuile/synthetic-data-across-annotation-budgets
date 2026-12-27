import copy,os,unittest
from pathlib import Path
from collections import Counter
from analysis.synthesis import read,groups,ROOT
from analysis.endpoints import locate,bundle,combined

from analysis.fresh import output_dir
BASE = output_dir()
class Joint(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.G=groups(read('data/grid_observations.csv'),'joint')
  cls.J={x['key']:x for x in read(BASE/'joint.csv')}
  cls.X=read('provenance/r6/sky_crosswalk.csv')
 def sky(self):
  rows=copy.deepcopy(self.G['UAVid-SkyScenes-JT'])
  x=[v for v in self.X if v['joint']=='UAVid-SkyScenes-JT']
  return rows,copy.deepcopy(x)
 def test_order_alias_locator(self):
  rows,x=self.sky()
  locate(rows,x+[x[0]])
  layers=list(groups(rows,'key').values())
  z=bundle('test',layers)
  self.assertEqual(z,bundle('test',[g[::-1] for g in layers[::-1]]+layers[:1]))
  self.assertEqual((z['archive'],z['result'],z['endpoints']),('archival','smaller',8))
  rows,x=self.sky()
  next(e for e in x if e['endpoint']=='Road')['official_locator']=''
  locate(rows,x)
  v=bundle('test',[rows])
  self.assertEqual((v['archive'],v['result']),('mixed','smaller'))
  self.assertEqual(v['classes'],z['classes'])
  self.assertEqual(v['targets'],z['targets'])
 def test_bad_alias_split_policy_score(self):
  rows,x=self.sky()
  with self.assertRaises(ValueError):locate(rows,x+[dict(x[0],split='different')])
  for f in ('split','assisted_selected'):
   rows,x=self.sky()
   x[0][f]='4'
   with self.assertRaises(ValueError):locate(rows,x)
  for f in ('regime','model','cohort','unit'):
   rows,_=self.sky()
   rows[0][f]='unlinked'
   with self.assertRaises(ValueError):bundle('test',[rows])
 def test_nonmonotone_intersection(self):
  rows,_=self.sky()
  g=rows[0]
  def layer(key,v):
   return [dict(g,key=key,budget=str(i),real='3',assisted=str(n),orientation='lower',
      real_id=key+'r'+str(i),assisted_id=key+'s'+str(i)) for i,n in enumerate(v,1)]
  a=layer('a',[3,4,2]);b=layer('b',[4,2,3])
  self.assertEqual(bundle('t',[a,b])['assisted_min'],3)
  a[-1]['assisted']='5'
  self.assertEqual(bundle('t',[a,b])['result'],'shortfall')
  self.assertEqual(bundle('t',[a],2)['result'],'unassessed')
  b[0]['assisted']=''
  self.assertEqual(bundle('t',[a,b])['result'],'unassessed')
 def test_linkage(self):
  claims={(x['design'],x['key']):x for x in read(BASE/'claim_links.csv') if x['design'].startswith('joint')}
  members=groups(read(BASE/'bundle_endpoints.csv'),lambda x:(x['grouping'],x['bundle']))
  for x in read(BASE/'bundle_outcomes.csv'):
   k=x['grouping'],x['bundle']
   link=claims['joint' if k[0]=='original' else 'joint_combined',k[1]]
   self.assertEqual(x['result'],link['outcome'])
   self.assertEqual(set(link['series'].split('|')),{v['key'] for v in members[k]})
   self.assertEqual(link['archive']=='archival',x['result']!='unassessed' and all(v['official_locator'] and v['official'] for v in members[k]))
 def test_linked_scope(self):
  rows=read(BASE/'bundle_outcomes.csv')
  for mode,n,smaller in [('original',50,6),('combined',41,3)]:
   part=[x for x in rows if x['grouping']==mode and x['tier']=='qualified' and x['result']!='unassessed']
   self.assertEqual((len(part),sum(x['result']=='smaller' for x in part),sum(int(x['any_smaller']) for x in part)),(n,smaller,14))
   self.assertEqual(len(set(k for x in part for k in x['keys'].split('|'))),179)
   self.assertEqual(len(set(k for x in part for k in x['smaller_keys'].split('|') if k)),53)

