"""Retrospective grid spacing, fixed cohorts, conditional estimates and bounds."""
from collections import Counter
from statistics import median, quantiles
from decimal import Decimal as D
from fractions import Fraction as F
from analysis.synthesis import csvout, groups, join, member, read
from analysis.robustness import SKY
from analysis.r8_core import passes, compare, spacing, directed, points

THIN = {'edges':'First and last', 'middle':'Plus middle', 'penultimate':'Plus penultimate',
        'full':'Full grid'}
SPACING = {'comparable':'Comparable A', 'complete':'Identical complete', 'earlier':'Earlier',
           'uniform_ties':'Uniform gains, equal minima'}


def thin(g, mode):
    n = len(g)
    keep = {0,n-1}
    if mode == 'middle':
        keep.add(n//2)
    elif mode == 'penultimate':
        keep.add(n-2)
    elif mode == 'full':
        keep.update(range(n))
    elif mode != 'edges':
        raise ValueError(mode)
    return [g[i] for i in sorted(keep)]


def robust(gain, radius):
    return gain > 2*radius


def deficit(g, m, t):
    vals = {D(x['budget']):x for x in g if x['assisted']}
    if m not in vals:
        return dict(support='below' if max(vals)<m else 'gap', native='', deficit_pp='', near='')
    x = vals[m]
    d = directed(x,t,x['assisted'])
    assert d>0
    pp = points(x,d)
    return dict(support='at', native=d, deficit_pp=pp, near=int(pp<=D('0.5')))


def as_decimal(f):
    return D(f.numerator)/f.denominator


def outcomes(x):
    return dict(n=len(x), families=len({z['family'] for z in x}),
                **{f:sum(z['result']==f for z in x) for f in ('smaller','same','larger','shortfall')})


def diagnostics(out, grids, trajectory, a, radii, report):
    matched = {x['key']:x for x in read(out/'matched_series.csv')}
    stability = {(x['id'],x['scenario']):x for x in read(out/'stability.csv')
                 if x['scenario'] in radii and x['id'] in matched}
    boxes, detail, changes, misses, brackets = [], [], [], [], []
    for x in a:
        k,g = x['key'],grids[x['key']]
        z = trajectory[k]
        m,s,t = (z[f] for f in ['real_min','assisted_min','target'])
        data = {f:x[f] for f in ['key','family','report_id','tier','result','real_min','assisted_min','target',
                                  'anchor','scale','orientation','unit','archive','access']}
        if 'B' in z:
            brackets.append(dict(data,uniform=z['uniform'],**{f:z[f] for f in
                'lower upper lower_id upper_id lower_score upper_score linear log linear_pct log_pct structural B B_log'.split()}))
        if not member(x,'comparable'):
            continue
        assert all(str(z[f])==matched[k][f] for f in ('identical','uniform','result'))
        gains = [points(y,directed(y,y['assisted'],y['real'])) for y in g if y['real'] and y['assisted']]
        levels = [D(y['budget']) for y in g if y['assisted']]
        record = dict(data,levels=len(g),identical=z['identical'],uniform=z['uniform'],
                      min_gain_pp=min(gains) if z['identical'] else '', saving_pct=z['saving_pct'],
                      **spacing(m,levels))
        detail.append(record)
        if x['result']=='shortfall':
            misses.append(dict(data,last=max(levels),**deficit(g,m,t)))
        if z['uniform']:
            for mode in [*THIN,'reference','half','one']:
                sub = thin(g,mode) if mode in THIN else g
                relaxation = {'half':D('.5'),'one':D(1)}.get(mode,D(0))
                target = t-directed(x,relaxation,0)*D(x['scale'])/100
                r,u = passes(sub,target)
                assert r and u and u<=r
                changes.append(dict(key=k,family=x['family'],report_id=x['report_id'],mode=mode,
                    experiment='thin' if mode in THIN else 'relax', budgets=join(y['budget'] for y in sub),
                    levels=len(sub), target=target, relaxation_pp=relaxation,
                    original=x['result'], real_min=r, assisted_min=u, result=compare(r,u)))
        # The fresh exact solver uses one rational variable per cell, shared
        # with the anchor. Preserve every feasible pair, including missing timing.
        for rad in radii:
            row = stability[k,rad]
            possible = set(row['outcomes'].split('|'))
            assert possible and possible <= {'same','smaller','larger','tested_shortfall','unresolved'}
            assert int(row['stable_smaller']) == (possible=={'smaller'})
            boxes.append(dict(key=k,family=x['family'],report_id=x['report_id'],radius=rad,
                original=x['result'],uniform=z['uniform'],robust=int(z['uniform'] and robust(min(gains),D(rad))),
                minima=row['minima'],outcomes=row['outcomes'], can_earlier=int('smaller' in possible),
                always_earlier=int(possible=={'smaller'}), always_equal=int(possible=={'same'}),
                either=int(possible=={'same','smaller'}), unresolved=int('unresolved' in possible)))
    assert len(boxes)==len(detail)*len(radii)==len(stability)
    for name,rows in [('resolution',detail),('thinning',changes),('deficits',misses),
                      ('brackets',brackets),('feasible',boxes)]:
        csvout(out,'r8_'+name,rows)
    cohorts = dict(comparable=detail, complete=[x for x in detail if x['identical']],
                   earlier=[x for x in detail if x['result']=='smaller'],
                   uniform_ties=[x for x in detail if x['uniform'] and x['result']=='same'],
                   uniform=[x for x in detail if x['uniform']])
    uniform = cohorts['uniform']
    cohorts.update(sparse=[x for x in uniform if x['levels']<=3], dense=[x for x in uniform if x['levels']>=4])
    both = {x['family'] for x in cohorts['sparse']} & {x['family'] for x in cohorts['dense']}
    cohorts['overlap'] = [x for x in uniform if x['family'] in both]
    for which in ['uniform','sparse','dense']:
        cohorts[which+'_no_sky'] = [x for x in cohorts[which] if x['report_id']!=SKY]
    strata, families, display = [], [], []
    for scope,part in cohorts.items():
        vals = outcomes(part)
        by_family = groups(part,'family')
        count = Counter(x['spacing'] for x in part)
        early = Counter(x['family'] for x in part if x['result']=='smaller')
        equal = Counter(x['family'] for x in part if x['result']=='same')
        for family,rows in sorted(by_family.items()):
            families.append(dict(cohort=scope,family=family,**outcomes(rows),keys=join(x['key'] for x in rows),
                overlap=int(family in both), omit_n=len(part)-len(rows),
                omit_smaller=vals['smaller']-early[family],omit_same=vals['same']-equal[family]))
        def weighted(totals):
            if not by_family:
                return ''
            return as_decimal(sum(F(totals[f],len(v)) for f,v in by_family.items())/len(by_family))
        vals.update(half=count['half'],above=count['above'],absent=count['absent'],
                    family_smaller=weighted(early),family_same=weighted(equal),
                    parity_unresolved=sum('unresolved' in x['access'] for x in part))
        strata.append(dict(cohort=scope,**vals))
        report.add(scope,'strata',dict(cohort=scope),vals)
        if scope in SPACING:
            display.append([SPACING[scope],*[vals[f] for f in ('n','half','above','absent')]])
    csvout(out,'r8_strata',strata)
    csvout(out,'r8_families',families)
    report.table('spacing',display)
    # Rational frequencies avoid splitting equivalent percentages by precision.
    magnitudes = groups(cohorts['earlier'],lambda x:100*(1-F(x['assisted_min'])/F(x['real_min'])))
    freq = [dict(exact_pct=str(v),saving_pct=as_decimal(v),n=len(rows),
                 parity_unresolved=sum('unresolved' in x['access'] for x in rows),
                 keys=join(x['key'] for x in rows)) for v,rows in sorted(magnitudes.items())]
    csvout(out,'r8_magnitude',freq)
    values = [p for p,g in magnitudes.items() for x in g]
    q = quantiles(values,n=4,method='inclusive') if len(values)>1 else values*3
    report.add('earlier','magnitude',{'statistic':'inclusive quartiles weighted by n'},
               {f:as_decimal(v) for f,v in zip(['q1','median','q3'],q)})
    transitions,display = [],[]
    for mode,rows in groups(changes,'mode').items():
        lose = [x for x in rows if x['original']=='smaller' and x['result']=='same']
        vals = dict(**outcomes(rows),lost=len(lose),
            gained=sum(x['original']=='same' and x['result']=='smaller' for x in rows),
            lost_sky=sum(x['report_id']==SKY for x in lose),
            lost_anysynth=sum(x['report_id'].startswith('RPT-S-e187') for x in lose))
        transitions.append(dict(mode=mode,**vals))
        report.add(mode,'transitions',dict(mode=mode),vals)
        if mode in THIN:
            display.append([THIN[mode],*[vals[f] for f in ('n','smaller','same','lost','gained')]])
    csvout(out,'r8_transitions',transitions)
    report.table('thinning',display)
    comp = [x for x in brackets if member(x,'comparable')]
    for name,rows in [('comparable',comp),('structural',[x for x in comp if x['structural']]),
                      ('uniform_ties',[x for x in comp if x['uniform'] and x['structural']])]:
        if name=='uniform_ties':
            assert {x['key'] for x in rows} == {x['key'] for x in cohorts[name]}
        vals = dict(n=len(rows),structural=sum(x['structural'] for x in rows),
            measured=sum(x['result']=='smaller' for x in rows),
            below=sum(x['B']=='below' for x in rows),log_below=sum(x['B_log']=='below' for x in rows))
        if rows:
            vals.update({f:median(x[f+'_pct'] for x in rows).quantize(D('0.1')) for f in ['linear','log']})
        report.add('bracket.'+name,'brackets',{'scope':name},vals)
    support = Counter(x['support'] for x in misses)
    report.add('deficit','deficits',{'scope':'comparable shortfalls'},
        dict(n=len(misses),near=sum(x['near']==1 for x in misses),**{k:support[k] for k in ['at','below','gap']}))
    limits,display=[],[]
    for radius,rows in groups(boxes,'radius').items():
        early = [x for x in rows if x['original']=='smaller']
        gains = [x for x in rows if x['robust']]
        vals = dict(n=len(rows),earlier=len(early),always=sum(x['always_earlier'] for x in early),
            switchable=sum(x['can_earlier'] and not x['always_earlier'] for x in early),
            unresolved=sum(x['unresolved'] for x in early),
            **{label:sum(x['can_earlier'] for x in rows if x['original']==label) for label in ['same','shortfall','larger']},
            uniform_ties=sum(x['can_earlier'] for x in rows if x['original']=='same' and x['uniform']),
            robust=len(gains), robust_equal=sum(x['always_equal'] for x in gains),
            robust_earlier=sum(x['always_earlier'] for x in gains),robust_either=sum(x['either'] for x in gains))
        assert vals['always']+vals['switchable']+vals['unresolved']==len(early)
        assert vals['robust_equal']+vals['robust_earlier']+vals['robust_either']==len(gains)
        limits.append(dict(radius=radius,**vals))
        report.add('bounds.'+format(D(radius)*100,'03.0f'),'bounds',dict(radius=radius),vals)
        display.append([radius,*[vals[f] for f in ('always','switchable','unresolved','same','uniform_ties','shortfall')]])
    csvout(out,'r8_bounds',limits)
    report.table('bounds',display)

