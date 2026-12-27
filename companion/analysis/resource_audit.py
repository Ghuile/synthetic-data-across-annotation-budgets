"""Identity-checked resource linkage, evidence coverage and re-appraisals."""
from collections import Counter, defaultdict
from decimal import Decimal as D
from analysis.synthesis import read, groups, join, csvout, count, tier, member, POPS, series, branch

CHANNELS = 'unlabelled_target_training generator_fitting conditioning retrieval filtering adaptation validation_selection evaluation_only historical_pretraining labelled_target_generator extra_annotation'.split()
FIELDS = [dict(validation_selection='labelled_target_validation', evaluation_only='evaluation_set_exposure',
               historical_pretraining='historical_pretraining_exposure').get(k,k)+'_state' for k in CHANNELS]
STATES = ('present','absent','unresolved','conflicting','not_yet_coded','linkage_missing')
IDENTITY = 'assisted_id unit benchmark model variant metric classes locator'.split()


def point(x):
    return x['report_id'],x['key'],str(x['budget'])


def resolve(x,links,rules):
    link=links.get(point(x))
    rule=rules.get((x['report_id'],link['rule_key'])) if link else None
    if not link or not rule:
        return dict.fromkeys(FIELDS,'linkage_missing')
    assert all(link[f]==x[f] for f in IDENTITY),point(x)
    assert link['rule_key'] in ('*',x['key'])
    assert link['rule_key']==(x['key'] if (x['report_id'],x['key']) in rules else '*')
    assert all(rule[f] for f in ['source','locator','notes'])
    assert all(rule[c] in STATES[:-1] for c in CHANNELS)
    return dict(zip(FIELDS,(rule[c] for c in CHANNELS)))


def flag(x):
    return any(s in x.lower() for s in ('unknown','unresolved','not_yet_coded','not_reported',
               'unclear','not_established','linkage_missing','conflicting','partial'))


def assign(out,sets,grids):
    raw=read('data/resource_links.csv')
    links={point(x):x for x in raw}
    assert len(raw)==len(links)
    rules=read('data/resource_rules.csv')
    lookup={(x['report_id'],x['key']):x for x in rules}
    assert len(rules)==len(lookup)
    points={};ledger=[]
    for gg in grids.values():
        for x in gg:
            if not x['assisted_id']:continue
            p=point(x)
            labels=points[p]=resolve(x,links,lookup)
            link=links.get(p,{})
            rule=lookup.get((x['report_id'],link.get('rule_key')),{})
            ledger.append(dict(report_id=p[0],key=p[1],budget=p[2],assisted_id=x['assisted_id'],
                        family=x['family'],unit=x['unit'],variant=x['variant'],model=x['model'],
                        downstream='positive' if x['assisted'] else 'unscored',previous=link.get('previous_state'),
                        **labels,source=rule.get('source'),locator=rule.get('locator'),notes=rule.get('notes')))
    assert not (links.keys()-points.keys())
    csvout(out,'resource_points',ledger)
    groups_out=[]
    for design,rows in sets.items():
        for x in rows:
            ids=[point(v) for v in grids[x['key']] if v['assisted_id']] if design!='C' else [point(x)]
            assert ids
            for f in FIELDS:
                x[f]=join(points[i][f] for i in ids)
            x['resource_open']=int(any(flag(x[f]) for f in FIELDS))
        for pop in POPS:
            u=[x for x in rows if member(x,pop)]
            for f in FIELDS:
                names=STATES+('mixed',)
                for name in names:
                    part=[x for x in u if (x[f] if '|' not in x[f] else 'mixed')==name]
                    groups_out.append(dict(population=pop,design=design,channel=f,state=name,
                        denominator=len(u),any_unresolved=sum('unresolved' in x[f] for x in part),
                        any_unfinished=sum('not_yet_coded' in x[f] for x in part),
                        any_link_failure=sum('linkage_missing' in x[f] for x in part),**count(part,design)))
    csvout(out,'resource_states',groups_out)
    return dict(points=len(points),unmapped=sum('linkage_missing' in v.values() for v in points.values()),
                unfinished=sum('not_yet_coded' in v.values() for v in points.values()),
                conflicting=sum('conflicting' in v.values() for v in points.values()),
                unresolved=sum('unresolved' in v.values() for v in points.values()))


def intersections(out, stats, series, observations):
    """Retrospective restrictions on intact comparable A series."""
    mpad = 'RPT-S-134267e137ced775126a'
    controls = {r['key'] for r in observations if r['report_id'] == mpad
                and 'Historical baseline' in r['reason']}
    cohort = [r for r in series if member(r, 'comparable')]
    field = 'unlabelled_target_training_state'
    details = []
    for r in cohort:
        historical = r['key'] in controls
        if historical and r['report_id'] != mpad:
            raise ValueError('Conflicting historical control identity')
        archival = r['archive'] == 'archival'
        details.append(dict(key=r['key'], report_id=r['report_id'], family=r['family'],
                            result=r['result'], unlabelled_target_training_state=r[field],
                            score_edition=r['extraction'],availability=r['archive'], historical_mpad=int(historical),
                            without_mpad=int(not historical), archival=int(archival),
                            archival_without_mpad=int(archival and not historical),
                            target_cell=r['anchor'], real_cell=r['real_id'], assisted_cell=r['assisted_id'],
                            source=r['source'], locator=r['locator'], control_basis=r['reason']))
    csvout(out, 'a_memberships', details)
    subsets = {'primary': details}
    for state, part in sorted(groups(details, field).items()):
        subsets['access_' + state] = part
    for rule in ('historical_mpad','without_mpad','archival','archival_without_mpad'):
        subsets[rule] = [r for r in details if r[rule]]
    summary = {rule:count(part, 'A') for rule,part in subsets.items()}
    stats['intersection'] = summary
    csvout(out, 'a_intersections',
           [dict(population='comparable', design='A', subset=k, **v) for k,v in summary.items()])


def audit(out,stats,sets,joints,L):
    reports=L['reports']; A=sets['A']; lookup={v['key']:v for v in A}
    panels=read('provenance/r6/panels.csv')
    coverage=read('provenance/r6/coverage.csv')
    pan=groups(panels,'report_id')
    rows=[];meta={};obs=L['observations']
    intersections(out, stats, A, obs)
    from analysis.r8_policy import LVIS
    original = read('provenance/r3/selection_scenarios.csv')
    assert {x['key'] for x in original} & set(L['grids']) == LVIS
    scenarios = Counter(x['report_id'] for x in original if x['key'] not in LVIS)
    stats['selection'] = dict(roe=scenarios['SEG-ROE2026'], xpaste=scenarios['RPT-8bd1e5b8be3d68ef41c1'])
    assert len(coverage) == len(reports) and {x['report_id'] for x in coverage} == set(reports)
    for x in coverage:
        rid=x['report_id']
        details=[v for v in obs if v['report_id']==rid]
        current = dict(x, title=reports[rid]['title'])
        rows.append(dict(**current,budgets=join(sorted({v['budget'] for v in details},key=D)),
          units=join(v['unit'] for v in details),panels=len(pan[rid]),observations=len(details),
          **{k:sum(z['report_id']==rid for z in items)for k,items in sets.items()}))
    csvout(out,'source_coverage',rows)
    csvout(out,'point_inventory',[dict(report_id=x['report_id'],key=x['key'],joint=x['joint'],
        family=x['family'],model=x['model'],benchmark=x['benchmark'],classes=x['classes'],metric=x['metric'],
        policy=x['variant'],unit=x['unit'],budget=x['budget'],real_id=x['real_id'],assisted_id=x['assisted_id'],
        score_status='unscored' if any(x[b+'_id'] and not x[b] for b in ('real','assisted')) else 'extracted',
        source=x['url'],locator=x['locator'],A=lookup.get(x['key'],{}).get('result','excluded or fixed only'),
        local_tier=tier([x]),assessment=x['reason']) for x in obs])
    data=read('provenance/r3/sky_inventory.csv')
    alts={x['assisted_id']:x for x in data if x['table4_assisted'] and D(x['table4_assisted'])!=D(x['assisted_v2'])}
    comparison=[]
    for k,gg in L['grids'].items():
        if not any(x['assisted_id'] in alts for x in gg):continue
        alt=[dict(x,assisted=alts[x['assisted_id']]['assisted_v2']) if x['assisted_id'] in alts else x for x in gg]
        for version,y in [('archival',gg),('appendix',alt)]:
            real=branch(y,'real');seq=branch(y,'assisted')
            calc,br=series(real,seq,real[-1].score,1)
            sel=next(x for x in y if x['assisted_id'] in alts)
            comparison.append(dict(key=k,version=version,budget=sel['budget'],value=sel['assisted'],**calc,
                B=bool(br),C='gain' if D(sel['assisted'])>D(sel['real']) else 'decline' if D(sel['assisted'])<D(sel['real']) else 'tie'))
    csvout(out,'alternate_scores',comparison)
    choices=[]
    for design,items in sets.items():
        for pop in ('comparable','practical'):
            for rid,rows in groups([x for x in items if member(x,pop)],'report_id').items():
                h=reports[rid]
                for edition,group in groups(rows,'archive').items():
                    choices.append(dict(population=pop,design=design,report_id=rid,study_family=group[0]['family'],title=h['title'],
                              publication=h['publication_status'],availability=edition,score_edition=join(sorted(set(x['extraction'] for x in group))),source=join(x['source'] for x in group),
                              archival_subset='retained' if edition=='archival' else 'omitted',**count(group,design)))
    csvout(out,'archive_studies',choices)
    detail=[]
    notes=groups(read(out/'resource_points.csv'),'key')
    for x in A:
        v=notes[x['key']][0]
        detail.append(dict(**{k:x[k]for k in 'report_id family task domain benchmark model regime variant key joint classes metric tier real_grid assisted_grid starting unit target real_min assisted_min result dose_policy dose differences unresolved source locator'.split()},resources=v['notes'],resource_source=v['source'],resource_locator=v['locator']))
    csvout(out,'family_examples',detail)
    status=stats['inventory']=dict(panels=len(panels),reports=len(pan),context_rechecks=sum(x['review']=='contextual reassessment' for x in coverage),
        sky_series=len({x['key']for x in data}),sky_new=len({x['key']for x in data if x['checkpoint']=='new'}),
        sky_cells=len(data),sky_differences=len(alts),selection_points=sum(scenarios.values()))
    for pop in ('practical','comparable'):
        u=[x for x in A if member(x,pop)]
        stats[pop]['without_attributed_control']=count([x for x in u if x['report_id']!='RPT-S-134267e137ced775126a'],'A')
        stats[pop]['conditional_sky']=count([x for x in u if x['report_id'].startswith('RPT-S-feeb') and x['metric']=='mIoU'],'A')
        stats[pop]['common_start']=count([x for x in u if x['real_grid'].split('=')[0]==x['assisted_grid'].split('=')[0]],'A')
