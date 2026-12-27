"""Compute from input observations only. Compare files AFTER reconstruction."""
from fractions import Fraction as Q
from collections import defaultdict, Counter
from pathlib import Path
import csv, math, sys
def load(p):
 with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def level(g):
 fields='architecture initialization optimization access evaluation exposure'.split()
 s={x[f] for x in g for f in fields}
 assert s <= {'matched','different','unresolved'},s
 if any('different' in (x['architecture'],x['evaluation']) for x in g):return None
 if 'different' in s or any(x['conflict'] for x in g):return 'practical_only'
 return 'qualified' if 'unresolved' in s else 'strict'
def grade(real,aug):
 return 'shortfall' if aug is None else 'smaller' if aug<real else 'same' if aug==real else 'larger'
"""Independent checks of the 27 December study decisions on the active grid."""
def check_edition(root, rows):
 held=load(root/'provenance/r8/excluded_grid.csv')
 lin={'lin-VOC-'+s for s in ('1000','1100','1110')}
 tmi={f'R8-TMI-{model}-{variant}-{subset}-box-AP'
      for model,keys in [('R50','1b 1c'),('SwinL','3c 3d 4b 4c 4d 6b Ad Bb Cb Cc')]
      for variant in keys.split() for subset in ('all','rare')}
 assert len(held)==36 and {x['key'] for x in held}==lin|tmi
 assert not (lin|tmi)&{x['key'] for x in rows}
 assert {(x['key'],x['budget']) for x in held if x['key'] in lin}=={(k,b) for k in lin for b in ('1','3','5','10')}
 assert all(level([x])==('qualified' if x['key'] in lin else 'practical_only') for x in held)
 scores=load(root/'provenance/r8/excluded_scores.csv')
 idx={(s['key'],s['budget'],s['arm']):s for s in scores}
 assert len(idx)==len(scores)==2*len(held)
 for x in held:
  for arm in ('real','assisted'):
   s=idx[x['key'],x['budget'],arm]
   assert (s['cell_id'],Q(s['value']),s['report_id'],s['family'])==(x[arm+'_id'],Q(x[arm]),x['report_id'],x['family'])
   assert s['url'] and s['locator']
 expected={f'XPaste-{i}-Copy-Paste-{subset}' for i in (1,2) for subset in ('all','rare')}
 historical={x['key']:x for x in load(root/'provenance/r3/selection_scenarios.csv')}
 restored=[x for x in rows if x['key'] in historical]
 assert len(restored)==4 and {x['key'] for x in restored}==expected
 for x in restored:
  assert level([x])=='qualified'
  assert all(x[f]==historical[x['key']][f] for f in ('budget','report_id','family','model','classes','real_id','assisted_id','real','assisted'))
 added=[x for x in rows if x['report_id'].startswith('R8-')]
 assert Counter((x['report_id'],level([x])) for x in added)=={
    ('R8-TMI','practical_only'):12,('R8-FreeSeg','practical_only'):11,('R8-Ghiasi','practical_only'):1,
    ('R8-Ghiasi','qualified'):7,('R8-MosaicFusion','qualified'):10,('R8-InsMix','qualified'):10}
 for token,value in [('all','22.5'),('rare','9.1')]:
  shared='P267-LVIS-MaskR-CNN-'+token+'-real'
  mosaic=[x for x in added if x['real_id']==shared]
  assert len(mosaic)==1 and mosaic[0]['report_id']=='R8-MosaicFusion' and Q(mosaic[0]['real'])==Q(value)
  assert any(x['report_id']=='RPT-cb0dfbea173c3e844fe3' and x['real_id']==shared for x in rows)
 print('Active decisions verified. Held rows, restored pairs, new report pairs',len(held),len(restored),len(added))

def reconstruct(root):
 rows=load(root/'data/grid_observations.csv')
 check_edition(root,rows)
 G=defaultdict(list);J=defaultdict(set);parts=defaultdict(set);A={};B={};C={};P=set();joints={};gap={};same={};cells={}
 for x in rows:
  k=x['key'];G[k].append(x)
  if x['joint']:J[x['joint']].add(k)
  for side in ('real','assisted'):
   if x[side+'_id']:
    origin=x['family']
    if side=='real' and x['real_id'] in ('P267-LVIS-MaskR-CNN-all-real','P267-LVIS-MaskR-CNN-rare-real'):
     assert x['report_id'] in ('RPT-cb0dfbea173c3e844fe3','R8-MosaicFusion')
     origin=next(q['family'] for q in rows if q['report_id']=='RPT-cb0dfbea173c3e844fe3' and q['real_id']==x['real_id'])
    v=(origin,x['unit'],Q(x['budget']),Q(x[side]) if x[side] else None)
    assert cells.setdefault(x[side+'_id'],v)==v
 for k,g in G.items():
  g.sort(key=lambda x:Q(x['budget']))
  assert min(Q(x['budget']) for x in g)>0 and len(set(Q(x['budget']) for x in g))==len(g)
  sgn={'higher':1,'lower':-1}[g[0]['orientation']]
  for x in g:
   pair=x['real_id'],x['assisted_id']
   if not level([x]) or not x['real'] or not x['assisted'] or pair in P:continue
   P.add(pair)
   c=(Q(x['assisted'])-Q(x['real']))*sgn
   C[k,x['budget']]=(level([x]),*pair,'tie' if c==0 else 'gain' if c>0 else 'decline')
  if len(g)<2:continue
  R,S=[{Q(x['budget']):(Q(x[b])*sgn if x[b] else None,x[b+'_id']) for x in g if x[b+'_id']} for b in ['real','assisted']]
  if not R or R[max(R)][0] is None or not any(v is not None for v,i in S.values()):continue
  t,anchor=R[max(R)]
  ok=[{n for n,(v,i) in side.items() if v is not None and v>=t} for side in (R,S)]
  r,s=[min(v,default=None) for v in ok]
  missing={i for n,(v,i) in list(R.items())+list(S.items()) if v is None}
  if g[0]['joint'] and (level(g) or s is None and missing):parts[g[0]['joint']].add(k)
  gap[k]=missing
  same[k]=(ok,R,S)
  if not level(g) or (s is None and any(v is None for v,i in S.values())):continue
  A[k]=(level(g),anchor,sgn*t,r,s,grade(r,s),R[r][1],S[s][1] if s else '',missing)
  if s:
   lo=max((b for b in S if b<s),default=None)
   if lo and S[lo][0] is not None and S[lo][0]<t<S[s][0]:
    f=(t-S[lo][0])/(S[s][0]-S[lo][0])
    B[k]=(lo,s,S[lo][1],S[s][1],float(lo+f*(s-lo)),float(lo)*float(s/lo)**float(f))
 req={(x['report_id'],x['benchmark']):int(x['minimum_endpoints']) for x in load(root/'data/joint_requirements.csv')}
 for j,m in J.items():
  if not parts[j] or len(m)<2:continue
  u=[x for k in m for x in G[k]];x=u[0]
  valid=len(m)>=req.get((x['report_id'],x['benchmark']),2) and m<=A.keys() and all(not gap[k] for k in m)
  if valid:
   valid=all(len({frozenset(same[k][i]) for k in m})==1 for i in (1,2))
  res='unassessed'
  if valid:
   r,s=[min(set.intersection(*(same[k][0][i] for k in m)),default=None) for i in [0,1]]
   res=grade(r,s)
  joints[j]=(level(u),m,res)
 bundles={}
 for scheme in ('original','combined'):
  by_bundle=defaultdict(set)
  for j,(_,members,_) in joints.items():
   x=G[min(members)][0]
   name=j
   if scheme=='combined' and x['report_id']=='nowruzi2019':
    assert x['classes'] in ('person','car') and j.endswith('-'+x['classes'])
    name=j.removesuffix('-'+x['classes'])+'-both'
   assert not by_bundle[name] & members
   by_bundle[name].update(members)
  for name,members in by_bundle.items():
   u=[x for k in members for x in G[k]]
   x=u[0]
   assert len({(r['report_id'],r['benchmark'],r['variant'],r['model'],r['regime'],r['unit'],r['split']) for r in u})==1
   required=req.get((x['report_id'],x['benchmark']),len(members))
   if x['report_id']=='nowruzi2019':
    classes={'person','car'} if scheme=='combined' else {x['classes']}
    axes={(c,'Threshold-averaged '+metric) for c in classes for metric in ('precision','recall')}
    assert {(r['classes'],r['metric']) for r in u}==axes and len(members)==len(axes)
    required=len(axes)
   valid=len(members)>=required and members<=A.keys() and not any(gap[k] for k in members)
   if valid:
    valid=all(len({frozenset(same[k][i]) for k in members})==1 for i in (1,2))
   r=s=None
   if valid:
    r,s=[min(set.intersection(*(same[k][0][i] for k in members)),default=None) for i in (0,1)]
   result=grade(r,s) if r is not None else 'unassessed'
   bundles[scheme,name]=(x['report_id'],x['family'],level(u),members,required,result,r,s)
 return A,B,C,joints,bundles,G
def compare(root,out):
 A,B,C,J,bundles,G=reconstruct(root)
 num=lambda s:Q(s) if s else None
 def indexed(t,key=lambda x:x['key']):
  a=load(out/(t+'.csv'));b={key(x):x for x in a}
  assert len(a)==len(b)
  return b
 V=indexed('A');W=indexed('B');X=indexed('C',lambda x:(x['key'],x['budget']));Y=indexed('joint')
 for d,e in [(A,V),(B,W),(C,X),(J,Y)]:assert d.keys()==e.keys(),list(d.keys()^e.keys())[:10]
 for k,x in V.items():
  v=(x['tier'],x['anchor'],num(x['target']),num(x['real_min']),num(x['assisted_min']),x['result'],x['real_id'],x['assisted_id'],set(filter(None,x['missing'].split('|'))))
  assert v==A[k],(k,v,A[k])
  assert set(x['access'].split('|'))=={u['access'] for u in G[k]},k
 for k,x in W.items():
  v=(num(x['lower']),num(x['upper']),x['lower_id'],x['upper_id'])
  assert v==B[k][:4] and all(math.isclose(float(x[f]),u,rel_tol=1e-11) for f,u in zip(('linear','log'),B[k][4:])),k
 for k,x in X.items():
  assert (x['tier'],x['real_id'],x['assisted_id'],x['result'])==C[k],k
  u=next(v for v in G[k[0]] if v['budget']==k[1])
  assert u['access']==x['access'] and all(Q(u[arm])==Q(x[arm+'_score']) for arm in ('real','assisted')),k
 for k,x in Y.items():assert (x['tier'],set(x['keys'].split('|')),x['result'])==J[k],(k,J[k],x['result'])
 T=indexed('bundle_outcomes',lambda x:(x['grouping'],x['bundle']))
 assert T.keys()==bundles.keys(),sorted(T.keys()^bundles.keys())[:5]
 for k,x in T.items():
  members=x['keys'].split('|')
  assert len(members)==len(set(members))==int(x['endpoints']),k
  v=(x['report_id'],x['family'],x['tier'],set(members),int(x['required']),x['result'],num(x['real_min']),num(x['assisted_min']))
  assert v==bundles[k],(k,v,bundles[k])
 print('Reconstructed original and combined bundles:',len(T))
 print('PASS. Raw row IDs, full trajectory and pair gates, targets, minima, gaps, brackets, oriented C, joint keys, members and outcomes',len(A),len(B),len(C),len(J))

if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run without -O to check the results.')
    root = Path(__file__).resolve().parents[1]
    compare(root, root/'build/reproduction')
