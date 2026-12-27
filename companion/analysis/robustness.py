"""Retrospective sensitivity analyses at series, pair and study-family level."""
from collections import Counter
from decimal import Decimal as D
from fractions import Fraction as F
from analysis.history import active_partial
from analysis.synthesis import count, csvout, groups, member, read

SKY = 'RPT-S-feeb289d4590d1957af1'
DIETER = 'RPT-8ca925f3c4d955053ec9'
HUANG = 'RPT-cb0dfbea173c3e844fe3'
ANTONY = 'RPT-S-0e824d981f427bbdafe3'
POLYP = 'RPT-d6489fd4af9f38ecc853'
GEN = 'RPT-548bde7d6ddbc206b6b6'
SAT = 'RPT-S-df2117484c88d587cc62'
AERO = 'DET-TANG2025'
SHEN = 'RPT-1fa5bbf754dd95b42e34'


def support(grid):
    r,s = [{D(x['budget']) for x in grid if x[f] and D(x['budget'])>0}
           for f in ('real','assisted')]
    return min(len(r),len(s))>=2, len(r & s)>=2


def summarize(rows, design):
    result = 'gain' if design=='C' else 'smaller'
    per = groups(rows,'family')
    nums = count(rows,design)
    signals = {f:sum(x['result']==result for x in v) for f,v in per.items()}
    n,k = len(rows),sum(signals.values())
    prop = [F(signals[f],len(v)) for f,v in per.items()]
    loo = [F(k-signals[f],n-len(v)) for f,v in per.items() if n>len(v)]
    return dict(**nums, positive_families=sum(a>0 for a in prop),
                same_families=len({x['family'] for x in rows if x['result']=='same'}),
                row_share=float(F(k,n)) if n else None,
                equal_family=float(sum(prop)/len(prop)) if prop else None,
                loo_min=float(min(loo)) if loo else None,loo_max=float(max(loo)) if loo else None)


def publish(out, sets, grids):
    prior = {x['retained_report'] for x in read('provenance/r6/candidate_decisions.csv') if x['retained_report']}
    reports = {x['report_id'] for x in read('data/reports.csv')}
    added = {x['retained'] for x in read('provenance/r8/screen.csv') if x['retained']}
    if prior & added or reports != prior | added:
        raise ValueError('Ambiguous report population')
    if any(x['report_id'] in added for d in ('A','B') for x in sets[d]):
        raise ValueError('Reconstruct historical trajectories separately')
    states = read(out/'panel_states.csv')
    def partial(revision):
        return {x['report_id'] for x in states if x['revision']==revision and x['active_partial_report']=='1'}
    from analysis.r8_policy import prior_rows, excluded_grids, VOC, LVIS
    retired = prior_rows()
    originals = {k:g for k,g in excluded_grids().items() if k in VOC}
    assert set(originals) == VOC and not VOC.intersection(grids)
    original = {d:[x for x in v if x['report_id'] in prior and x['key'] not in LVIS]
                for d,v in sets.items()}
    # R7 listed the three VOC variants immediately before its two COCO series.
    for design, rows in retired.items():
        pos = next(i for i,x in enumerate(original[design]) if x['key']=='lin-COCO-1100')
        original[design][pos:pos] = sorted(rows,key=lambda x:(x['key'],D(x.get('budget','0'))))
    historical_grids = {**grids,**originals}
    return (_summaries(out, original, historical_grids, 'r7', prior, partial('R7'), {GEN,SAT,AERO,SHEN}),
            _summaries(out, sets, grids, 'current', reports, partial('R8'), added))


def _summaries(out, sets, grids, label_id, reports, partial, additions):
    a,c=([x for x in sets[d] if member(x,'comparable')] for d in ('A','C'))
    matched={x['key']:x for x in read(out/'matched_series.csv')}
    if label_id == 'r7':
        from analysis.r8_policy import prior_rows
        matched.update({x['key']:x for x in prior_rows()['A']})
    assert set(matched)=={x['key'] for x in a}
    ar=[x for x in a if x['archive']=='archival']
    uniform=[x for x in a if matched[x['key']]['uniform']=='1']
    assert all(x['result'] in ('smaller','same') for x in uniform)
    checks=[]
    summary={}
    members=[]
    def add(name,design,rows,rule):
        record=summarize(rows,design)
        summary[name]=record
        checks.append(dict(scenario=name,design=design,predicate=rule,**record))
        members.extend(dict(scenario=name,design=design,key=x['key'],budget=x.get('budget',''),
                            report_id=x['report_id'],family=x['family'],result=x['result'])
                       for x in rows)
    for tag,v,rule in [
            ('all',a,'comparable A'),
            ('official',ar,'all measurements archival'),
            ('equal',[x for x in a if matched[x['key']]['identical']=='1'],'identical fully scored grids'),
            ('uniform',uniform,'identical complete with strict gains throughout'),
            ('uniform_no_sky',[x for x in uniform if x['report_id']!=SKY],'uniform excluding SkyScenes'),
            ('dense',[x for x in a if support(grids[x['key']])[0]],'at least two scores per arm'),
            ('common',[x for x in a if support(grids[x['key']])[1]],'at least two jointly scored levels'),
            ('no_partial',[x for x in a if x['report_id'] not in partial],'omit active partial reports'),
            ('official_no_partial',[x for x in ar if x['report_id'] not in partial],'archival excluding active partial reports')]:
        add(tag,'A',v,rule)
    for name,drop in [('no_dieter',{DIETER}),('no_huang',{HUANG}),('no_sparse_pair',{DIETER,HUANG}),
                      ('no_sky',{SKY}),('no_nowruzi',{'nowruzi2019'}),('no_gen',{GEN}),
                      ('no_driving_aerial',{SKY,'nowruzi2019'})]:
        for prefix,v in [('',a),('official_',ar)]:
            add(prefix+name,'A',[x for x in v if x['report_id'] not in drop],
                ('archival ' if prefix else '')+'omit '+'|'.join(sorted(drop)))
    for field,label in [('access','parity'),('unlabelled_target_training_state','use')]:
        for status,rows in sorted(groups(a,field).items()):
            add(label+'_'+(status or 'unknown'),'A',rows,field+' = '+(status or 'missing'))
    for name,keep,rule in [
            ('all',lambda x:True,'comparable C'),
            ('no_partial',lambda x:x['report_id'] not in partial,'omit active partial reports'),
            ('no_antony',lambda x:x['report_id']!=ANTONY,'omit Antony'),
            ('no_disputed',lambda x:x['report_id']!=ANTONY or x['metric'] not in
             ('COCO mAP as reported','AP50'),'omit Antony mAP and AP50'),
            ('no_gen',lambda x:x['report_id']!=GEN,'omit Gen2Det'),
            ('no_sat',lambda x:x['report_id']!=SAT,'omit SatSynth'),
            ('no_aero',lambda x:x['report_id']!=AERO,'omit AeroGen'),
            ('no_t7',lambda x:not x['key'].startswith('R7-P037-T7-'),'omit implicit Table 7 links'),
            ('no_shen',lambda x:x['report_id']!=SHEN,'omit HR-InsDet'),
            ('no_additions',lambda x:x['report_id'] not in additions,'omit newly contributing reports' if label_id=='r7' else 'omit reports added in R8')]:
        add('C_'+name,'C',[x for x in c if keep(x)],rule)
    if label_id == 'current':
        add('C_without_r7_four','C',[x for x in c if x['report_id'] not in {GEN,SAT,AERO,SHEN}],
            'omit Gen2Det, SatSynth, AeroGen and HR-InsDet from the current population')
    for d in ('A','C'):
        rows=[x for x in sets[d] if x['report_id']!=POLYP]
        add('practical_'+d+'_no_polyp',d,rows,'practical excluding Saragih')
        if d=='A':
            add('practical_official_no_polyp',d,[x for x in rows if x['archive']=='archival'],
                'practical archival excluding Saragih')
    assert not any(x['report_id']==POLYP for x in a+c)
    csvout(out,label_id+'_sensitivity',checks)
    csvout(out,label_id+'_members',members)
    csvout(out,label_id+'_partial',[dict(report_id=rid,active_partial=int(rid in partial),
           A=sum(x['report_id']==rid for x in a),C=sum(x['report_id']==rid for x in c))
           for rid in sorted(reports)])
    evidence=[x for x in read('provenance/r6/score_evidence.csv') if x['score_status']=='scored' and x['report_id'] in reports]
    if label_id=='r7':
        from analysis.r8_policy import VOC,LVIS
        evidence=[x for x in evidence if x['key'] not in LVIS]
        evidence.extend(x for x in read('provenance/r8/excluded_scores.csv') if x['key'] in VOC and x['score_status']=='scored')
    missing=[x for x in evidence if not x['source_digest'].strip()]
    hit={x['key'] for x in a if x['result']=='smaller'}
    summary['digests']=dict(scored=len(evidence),missing=len(missing),
         reports=len({x['report_id'] for x in missing}),
         earlier=len(hit.intersection(x['key'] for x in missing)))
    summary['partial']=dict(reports=len(partial),a_reports=len(partial & {x['report_id'] for x in a}),
         c_reports=len(partial & {x['report_id'] for x in c}))
    summary['composition']=dict(sky_earlier=sum(x['report_id']==SKY and x['result']=='smaller' for x in uniform),
         two_ties=sum((x['report_id'].startswith('RPT-S-e187') or x['report_id']=='fang2024')
                      and x['result']=='same' for x in uniform))
    cells=Counter(x['real_id'] for x in a)
    csvout(out,label_id+'_first_pass',[dict(key=x['key'],report_id=x['report_id'],family=x['family'],
           target_cell=x['anchor'],first_cell=x['real_id'],real_min=x['real_min'],
           uses=cells[x['real_id']],result=x['result']) for x in a])
    summary['first_pass']=dict(unique=len(cells),repeated=sum(n>1 for n in cells.values()),
          earlier=len({x['real_id'] for x in a if x['result']=='smaller'}))
    return summary
