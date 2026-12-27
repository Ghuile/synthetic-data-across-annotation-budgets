"""Recheck source-cell, whole-series and joint identities before R8 summaries."""
from collections import Counter
from decimal import Decimal as D
from fractions import Fraction as F
from math import isclose
from analysis.synthesis import check_grid, groups, join, read, tier, member, csvout
from analysis.endpoints import bundle, combined

SIDES = ('real', 'assisted')


def directed(row, a, b):
    return {'higher': 1, 'lower': -1}[row['orientation']] * (D(a) - D(b))


def points(row, delta):
    return D(delta) * 100 / D(row['scale'])


def compare(m, s):
    if m is None:
        return 'unassessed'
    return 'shortfall' if s is None else 'smaller' if s < m else 'larger' if s > m else 'same'


def passes(grid, target):
    return tuple(min((D(x['budget']) for x in grid if x[side] and
                      directed(x, x[side], target) >= 0), default=None) for side in SIDES)


def spacing(m, lower):
    b = max((q for q in lower if 0 < q < m), default=None)
    if b is None:
        return dict(b='', ratio='', minimum_pct='', spacing='absent')
    return dict(b=b, ratio=b/m, minimum_pct=100*(m-b)/m,
                spacing='half' if b*2 <= m else 'above')


def bracket(grid, m, s, target):
    ordered = sorted((x for x in grid if x['assisted_id']), key=lambda x: D(x['budget']))
    if s is None:
        return {}
    j = next(i for i, x in enumerate(ordered) if D(x['budget']) == s)
    if not j or not ordered[j-1]['assisted']:
        return {}
    lo, hi = ordered[j-1:j+1]
    l = directed(lo, lo['assisted'], target)
    h = directed(hi, hi['assisted'], target)
    if not l < 0 < h:
        return {}
    v = D(lo['budget'])
    w = -l/(h-l)
    linear = v + w*(s-v)
    log = ((1-w)*v.ln() + w*s.ln()).exp()
    assert 0 < v < linear < s and v < log < s
    def position(x):
        return 'below' if x < m else 'above' if x > m else 'equal'
    return dict(lower=v, upper=s, lower_id=lo['assisted_id'], upper_id=hi['assisted_id'],
                lower_score=lo['assisted'], upper_score=hi['assisted'], linear=linear, log=log,
                linear_pct=100*(m-linear)/m, log_pct=100*(m-log)/m,
                structural=int(s == m), B=position(linear), B_log=position(log))


def trajectory(grid):
    check_grid(grid)
    assert len(grid) >= 2
    by_budget = {D(x['budget']): x for x in grid}
    levels = [{b for b,x in by_budget.items() if x[side+'_id']} for side in SIDES]
    scores = [{b for b,x in by_budget.items() if x[side]} for side in SIDES]
    anchor = by_budget[max(levels[0])] if levels[0] else {}
    if not anchor.get('real') or not scores[1]:
        return dict(result='unassessed')
    t = D(anchor['real'])
    m, s = passes(grid, t)
    hidden = [[by_budget[b][side+'_id'] for b in sorted(all_b-scored)
               if first is None or b < first]
              for side, all_b, scored, first in zip(SIDES, levels, scores, [m,s], strict=True)]
    if s is None and hidden[1]:
        return dict(result='unassessed')
    complete = scores[0] == scores[1] == levels[0] == levels[1]
    gains = [directed(x,x['assisted'],x['real']) for x in grid if x['assisted'] and x['real']]
    return dict(target=t, anchor=anchor['real_id'], real_min=m, assisted_min=s,
                real_id=by_budget[m]['real_id'], assisted_id=by_budget[s]['assisted_id'] if s else '',
                result=compare(m,s), real_hidden=join(hidden[0]), assisted_hidden=join(hidden[1]),
                identical=int(complete), uniform=int(complete and min(gains)>0),
                saving_pct=100*(m-s)/m if s else '', **bracket(grid,m,s,t))


def pair_result(x):
    d = directed(x, x['assisted'], x['real'])
    return 'gain' if d>0 else 'decline' if d<0 else 'tie'


def identity(rows, keys, fields):
    mapped = {tuple(x[k] for k in keys):tuple(x[k] for k in fields) for x in rows}
    if len(mapped) != len(rows):
        raise ValueError('Duplicate identity in '+str(keys))
    return mapped


def check_ids(left, right, keys, fields):
    a, b = (identity(t,keys,fields) for t in [left,right])
    if a != b:
        sample = next(k for k in sorted(a.keys() | b.keys()) if a.get(k)!=b.get(k))
        raise ValueError(('Identity mismatch',sample,a.get(sample),b.get(sample)))


def reconstruct(out):
    def table(name):
        return read(out/(name+'.csv'))
    a,b,c,j = (table(n) for n in ['A','B','C','bundle_outcomes'])
    raw = read('data/grid_observations.csv')
    grids = groups(raw,'key')
    for grid in grids.values():
        grid.sort(key=lambda x:D(x['budget']))
        check_grid(grid)
    # Gate C locally and retain a repeated underlying scored pair only once.
    pairs, cells = {}, {}
    for x in raw:
        for side in SIDES:
            if x[side+'_id']:
                spec = (D(x[side]) if x[side] else None),x['scale'],x['unit'],D(x['budget'])
                assert cells.setdefault(x[side+'_id'],spec) == spec
        if not (x['real'] and x['assisted']) or tier([x]) == 'excluded':
            continue
        pair = x['real_id'],x['assisted_id']
        rec = {k:x[k] for k in 'key report_id family real_id assisted_id budget orientation scale unit'.split()}
        rec.update(tier=tier([x]), result=pair_result(x), real_score=x['real'], assisted_score=x['assisted'])
        if pair in pairs:
            assert pairs[pair]['result'] == rec['result']
        else:
            pairs[pair] = rec
    check_ids(list(pairs.values()),c,('real_id','assisted_id'),tuple(rec))
    candidates, trajectories, crossings, status = table('candidates'), {}, {}, []
    planned = {x['key'] for x in read('data/residual_candidates.csv')
               if not (x['report_id']=='RPT-S-eefa4be0c4418cf725e7' and x['key'].startswith('scan-'))}
    multi = {k for k,g in grids.items() if len(g)>=2}
    assert not multi & planned and {x['key'] for x in candidates} == multi | planned
    assert len(candidates) == len(multi | planned)
    for x in candidates:
        k = x['key']
        z = {}
        if k in planned:
            state = 'residual_excluded'
        else:
            g = grids[k]
            z = trajectory(g)
            state = ('unassessed' if z['result']=='unassessed' else
                     'control_excluded' if tier(g)=='excluded' else 'eligible')
            if state=='eligible':
                z.update(key=k, tier=tier(g), report_id=g[0]['report_id'], family=g[0]['family'])
                trajectories[k] = z
                if z.get('B'):
                    crossings[k] = z
        assert x['tier'] == (z['tier'] if state=='eligible' else 'excluded')
        status.append(dict(key=k, report_id=x['report_id'], family=x['family'], state=state,
                           tier=x['tier'], result=z.get('result','') if state=='eligible' else '',
                           real_hidden=z.get('real_hidden',''), assisted_hidden=z.get('assisted_hidden',''),
                           reason=x['reason'], source=x['source'] or x['url'], locator=x['locator']))
    fields = 'tier report_id family anchor real_id assisted_id result'.split()
    check_ids(list(trajectories.values()),a,['key'],fields)
    for x in a:
        z = trajectories[x['key']]
        for f in ['target','real_min','assisted_min']:
            assert z[f] == (D(x[f]) if x[f] else None)
    check_ids([dict(t,result=t['B']) for t in crossings.values()],b,['key'],fields+['lower_id','upper_id'])
    for x in b:
        z = crossings[x['key']]
        assert all(isclose(float(z[f]),float(x[f]),rel_tol=1e-12) for f in ['linear','log'])
        assert all(D(x[f])==D(z[f]) for f in ['lower','upper','structural','lower_score','upper_score'])
    # Rebuild both class groupings. Verify budget intersections separately from
    # the production joint routine, including the original required companions.
    sizes = {(x['report_id'],x['benchmark']):int(x['minimum_endpoints'])
             for x in read('data/joint_requirements.csv')}
    selected = {x['key'] for x in status if x['state'] in ('eligible','unassessed')}
    original = []
    for jid,rows in groups([x for x in raw if x['joint']], 'joint').items():
        layers = groups(rows,'key')
        if len(layers)<2 or not layers.keys() & selected:
            continue
        need = sizes.get((rows[0]['report_id'],rows[0]['benchmark']),len(layers))
        original.append(bundle(jid,list(layers.values()),need,layers.keys()<=selected))
    verified = []
    for name,data in [('original',original),('combined',combined(original,grids))]:
        for q in data:
            endpoints = q['keys'].split('|')
            if q['result']!='unassessed':
                assert len(endpoints)>=int(q['required']) and all(k in trajectories for k in endpoints)
                for side in SIDES:
                    support = [{D(r['budget']) for r in grids[k] if r[side]} for k in endpoints]
                    assert set.intersection(*support)==set.union(*support)
                    good = [{D(r['budget']) for r in grids[k] if r[side] and
                             directed(r,r[side],trajectories[k]['target'])>=0} for k in endpoints]
                    assert min(set.intersection(*good),default='')==q[side+'_min']
            verified.append(dict(q,grouping=name,bundle=q['key']))
    jf = 'tier keys family report_id result required endpoints real_support assisted_support real_passing assisted_passing real_min assisted_min missing_coordinates'.split()
    check_ids([{k:str(v) for k,v in x.items()} for x in verified],j,['grouping','bundle'],jf)
    csvout(out,'r8_candidates',status)
    population=[]
    for pop in ('practical','practical_only','comparable','qualified','strict'):
        for task in ('all','detection','segmentation'):
            for design,rows in [('A',a),('B',b),('C',c),('original',j),('combined',j)]:
                eligible = [x for x in rows if member(x,pop) and (task=='all' or grids[x.get('key') or x['keys'].split('|')[0]][0]['task']==task)
                            and x.get('grouping',design)==design]
                v=[x for x in eligible if x['result']!='unassessed']
                outcomes=Counter(x['result'] for x in v)
                population.append(dict(population=pop,task=task,design=design,n=len(v),
                    families=len({x['family'] for x in v}), reports=len({x['report_id'] for x in v}),
                    unassessed=len(eligible)-len(v) if rows is j else '',
                    endpoints=len({k for x in v for k in x['keys'].split('|')}) if rows is j else '',
                    **{f:outcomes[f] for f in {'B':['below','equal','above'],'C':['gain','decline','tie']}.get(
                        design,['smaller','same','larger','shortfall'])}))
    csvout(out,'r8_population',population)
    return grids, trajectories, a,b,c,j

