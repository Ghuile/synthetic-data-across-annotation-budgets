"""Retrospective A/C join, support, dependence and influence."""
from collections import Counter
from decimal import Decimal as D
from statistics import mean
from analysis.synthesis import join, groups, csvout, member, count, check_grid
from analysis.endpoints import support

def measure(a,grid,C):
    check_grid(grid)
    sets=[{D(x['budget']) for x in grid if x[side]} for side in ('real','assisted')]
    missing=[x[side+'_id'] for x in grid for side in ('real','assisted') if x[side+'_id'] and not x[side]]
    z=dict(key=a['key'],family=a['family'],report_id=a['report_id'],tier=a['tier'],result=a['result'],real_min=a['real_min'],
        real_support=join(sorted(sets[0])),assisted_support=join(sorted(sets[1])),missing=join(missing),
        **support(*sets,D(a['real_min']),missing))
    delta=[]
    for x in sorted(grid,key=lambda x:D(x['budget'])):
        if x['real'] and x['assisted']:
            c=C[x['real_id'],x['assisted_id']]
            d=(D(x['assisted'])-D(x['real']))*(1 if x['orientation']=='higher' else -1)
            assert D(c['budget'])==D(x['budget']) and c['result']==('gain' if d>0 else 'decline' if d<0 else 'tie')
            assert all(c[f]==x[f] for f in ('unit','model','report_id'))
            if member(a,'comparable'):assert member(c,'comparable') and c['key']==a['key']
            delta.append((x['budget'],d))
    common=len(delta)>=2 and all(d>0 for _,d in delta)
    z.update(common=len(delta),differences=join(b+'='+str(d) for b,d in delta),uniform_common=int(common),
             uniform=int(common and z['identical']))
    if z['uniform']:assert z['result'] in ('smaller','same')
    return z

def publish(out,grids,sets,stats):
    A=sets['A']
    pairs={(x['real_id'],x['assisted_id']):x for x in sets['C']}
    assert len(pairs)==len(sets['C'])
    results=[measure(x,grids[x['key']],pairs) for x in sorted(A,key=lambda x:x['key'])]
    matched=[x for x in results if member(x,'comparable')]
    csvout(out,'budget_support',results)
    csvout(out,'matched_series',matched)
    flows=[];scenarios=[];selectors=[]
    def add(dest,name,rows,design='A'):
        z=count(rows,design)
        signal={'A':'smaller','B':'below','C':'gain'}[design]
        fam=groups(rows,'family')
        if rows:z['equal_family']=round(mean(sum(x['result']==signal for x in g)/len(g) for g in fam.values()),9)
        z['signal_families']=len({x['family'] for x in rows if x['result']==signal})
        stats[name]=z
        dest.append(dict(scenario=name,design=design,**z,composition=join(k+'='+str(len(v)) for k,v in sorted(fam.items()))))
        selectors.extend(dict(scenario=name,design=design,key=x['key'],budget=x.get('budget',''),family=x['family'],result=x['result']) for x in rows)
    for name,pred in [('all',lambda x:True),('equal',lambda x:x['identical']),
          ('common_base',lambda x:x['common']>=2),('uniform_tie_lower',lambda x:x['uniform'] and x['lower'] and x['result']=='same'),
          ('common_only',lambda x:x['uniform_common']),('uniform',lambda x:x['uniform']),
          ('uniform_without_sky',lambda x:x['uniform'] and not x['report_id'].startswith('RPT-S-feeb')),
          ('no_lower_tie',lambda x:x['result']=='same' and not x['lower']),
          ('supported_shortfall',lambda x:x['result']=='shortfall' and x['at']),
          ('gap_shortfall',lambda x:x['result']=='shortfall' and x['no_at_or_above'])]:
        add(flows,name,[x for x in matched if pred(x)])
    csvout(out,'matched_flow',flows)
    details=[];mixed=[]
    comparable=[a for a in A if member(a,'comparable')]
    for ref,items in sorted(groups(comparable,'anchor').items()):
        items=sorted(items,key=lambda x:x['key'])
        assert len({(a['target'],a['anchor_budget'],a['family'],a['unit']) for a in items})==1
        hits=sum(x['result']=='smaller' for x in items)
        flags=dict(target_id=ref,n=len(items),smaller=hits,mixed=int(0<hits<len(items)))
        for a in items:
            details.append(dict(**flags,**{k:a[k] for k in 'key report_id family benchmark split model classes metric variant regime dose unit anchor_budget target real_min assisted_min real_grid assisted_grid result source locator'.split()}))
        if flags['mixed']:
            mixed.append(dict(**flags,family=items[0]['family'],target=items[0]['target'],budget=items[0]['anchor_budget'],
                **{k:join(x[k] for x in items) for k in ['model','classes','variant','regime','dose','metric','benchmark']},
                changed=join(k for k in 'model classes variant regime dose metric benchmark real_grid assisted_grid generator'.split() if len({x[k] for x in items})>1),
                outcomes=join(x['key']+'='+x['result'] for x in items)))
    csvout(out,'shared_targets',details)
    csvout(out,'mixed_target_cases',mixed)
    stats['references']=dict(unique=len({x['target_id'] for x in details}),repeated=len({x['target_id'] for x in details if x['n']>1}),
        positives=len({x['target_id'] for x in details if x['smaller']}),mixed=len(mixed))
    m=[x['assisted_id'] for g in grids.values() for x in g if x['assisted_id']]
    scored={x['assisted_id'] for g in grids.values() for x in g if x['assisted']}
    stats['assisted']=dict(memberships=len(m),unique=len(set(m)),scored=len(scored),unscored=len(set(m)-scored))
    for pop in ('practical','comparable','strict'):
        for d,universe in sets.items():
            for omit in ('none','mpad','sky','both'):
                sub=[x for x in universe if member(x,pop) and x['archive']=='archival'
                  and not (omit in ('mpad','both') and x['report_id'].startswith('RPT-S-1342'))
                  and not (omit in ('sky','both') and x['report_id'].startswith('RPT-S-feeb'))]
                add(scenarios,'official_'+pop+'_'+d+'_'+omit,sub,d)
    csvout(out,'sensitivity_summary',scenarios)
    csvout(out,'scenario_members',selectors)

