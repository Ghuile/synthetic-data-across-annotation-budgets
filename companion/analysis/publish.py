"""Generate release selectors, dependence links, decision tables and typesetting data."""
from analysis.synthesis import (count, member, groups, join, read, csvout, save, outcome_count, D, SIGNS)
from collections import Counter
import re


def extend(out,stats,sets,js,L,obs):
    def local(name):return read(out/(name+'.csv'))
    A,B,C=sets.values()
    T=[x for x in A if member(x,'comparable')]
    O=stats['audit']={}
    old=read('provenance/prior_joint.csv')
    map_old={x['outcome_id']:x['new_key'] for x in local('reconciliation')if x['outcome_id']}
    bykey={x['key']:x for x in A}
    J={x['key']:x for x in js}
    prev=[]
    for x in old:
        key=map_old[x['outcome_id']]
        jid=bykey[key]['joint']
        prev.append(dict(prior_outcome=x['outcome_id'],old_grid=x['grid_id'],current_key=key,current_grid=jid,
                         result=J[jid]['result'],current_components=J[jid]['keys']))
    csvout(out,'prior_joint_crosswalk',prev)
    O.update(old_joint_records=len(prev),old_joint_grids=len(set(x['old_grid']for x in prev)),
             current_linked_grids=len(set(x['current_grid']for x in prev)),shared=len(local('shared_cells')),
             repeated_external=len(read('provenance/repeated_comparators.csv')),
             historical_candidates=len(read('data/E10_candidates.csv')),
             source_rules=len(read('provenance/coverage/metadata_corrections.csv')),
             matched_cells=sum(x['join_state']=='source_score_agrees' for x in read('provenance/e8_principal_checked_cells.csv')))
    for k in ['comparable','practical']:
        u=[x for x in A if member(x,k)]
        stats[k]['early']=sum(x['real_min']!=x['anchor_budget']for x in u)
        stats[k]['dense_smaller_unmatched']=sum(x['result']=='smaller' and x['density']=='both 2+' and x['real_at_pass']=='no' for x in u)
        stats[k]['sweep']=dict(grids=len({x['joint']or x['key']for x in u}),
                 any_smaller=len({x['joint']or x['key']for x in u if x['result']=='smaller'}))
    # A training policy is counted once only for verified same-arm links.
    blocks=[]
    for name,z in groups(A,lambda x:x['joint']or x['key']).items():
        blocks.append(dict(block=name,series=join(x['key']for x in z),tier=join(x['tier']for x in z),
           **count(z,'A'),intersection=J[name]['result'] if name in J else 'unassessed'))
    csvout(out,'linked_blocks',blocks)
    # Historical dose families, restricted to fixed budget and a common comparator.
    sweeps=[]
    for (control,model,endpoint,benchmark),rows in groups(C,lambda v:(v['real_id'],v['model'],v['metric'],v['benchmark'])).items():
        r=rows[0]['report_id'];part=[]
        if r.startswith('RPT-S-ed35'):
            part=[x for x in rows if x['variant']in ('ODGEN dose series','ODGEN filtered')]
        if r.startswith('RPT-S-4bdb'):part=rows
        if r.startswith('RPT-S-0a34'):part=[x for x in rows if x['dose']!='unknown']
        if r=='synsur2026':part=[x for x in rows if ' union ' in x['variant']]
        if r=='RPT-S-df2117484c88d587cc62':part=rows
        if r=='DET-TANG2025':part=[x for x in rows if x['key'].startswith('R7-P037-T3-')]
        if len(part)<2:continue
        assert len({(x['budget'],x['model'],x['metric'],x['benchmark'])for x in part})==1
        part.sort(key=lambda x:int(x['dose'].split()[0].replace('k','000')))
        for x in part:sweeps.append(dict(sweep=control+' / '+model,**x))
    csvout(out,'dose_sweeps',sweeps)
    O['dose_sweeps']=len(set(x['sweep'] for x in sweeps))
    # One row per comparable detection source and evaluation domain.
    mat=[]
    for item in js:
        if item['report_id']=='nowruzi2019':
            pr,rc=sorted((bykey[n]for n in item['keys'].split('|')),key=lambda x:x['metric'])
            mat.append(dict(joint=item['key'],regime=item['regime'],benchmark=item['benchmark'],source=item['variant'],
                classes=item['classes'],precision=pr['assisted_min'],recall=rc['assisted_min'],joint_min=item['assisted_min'],
                joint_result=item['result'],tier=item['tier'],url=item['source'],locator=item['locator']))
    csvout(out,'nowruzi',mat)
    cohort_rows=[]
    selectors={
        'mixed':lambda x:x['report_id']=='nowruzi2019'and x['regime']=='mixed',
        'transfer':lambda x:x['report_id']=='nowruzi2019'and x['regime']!='mixed',
        'sky':lambda x:x['report_id'].startswith('RPT-S-feeb') and member(x,'comparable'),
        'skymean':lambda x:x['report_id'].startswith('RPT-S-feeb')and x['metric']=='mIoU'and member(x,'comparable'),
        'skyclass':lambda x:x['report_id'].startswith('RPT-S-feeb')and x['metric']=='class IoU'and member(x,'comparable'),
        'rag':lambda x:x['key'].startswith('DomainRAG-'),
        'pos':lambda x:x['key'].startswith('pos-seg-'),
        'pest':lambda x:x['key'].startswith('Karam-'),
        'lin':lambda x:x['key'].startswith('lin-'),
        'leads':lambda x:x['key'].startswith(('DomainRAG-','pos-seg-ControlNet','Karam-','kupyn-YOLOv5m-sweep-')),
    }
    stats['cases']={}
    for k,sel in selectors.items():
        rows=[x for x in A if sel(x)]
        stats['cases'][k]=outcome_count(rows,'A')
        cohort_rows.extend(dict(selector=k,key=x['key'],result=x['result']) for x in rows)
    csvout(out,'case_links',cohort_rows)
    # An observed score interval is counted as supporting a decision only
    # when every tested decision boundary and every open interval agrees.
    changes=[]
    for key,rows in groups(L['ranges'],'key').items():
        x=bykey[key]
        changes.append(dict(key=key,tier=x['tier'],nominal=x['result'],states=join(v['result']for v in rows),
            both_minima=join(str(v['real_min'])+'/'+str(v['assisted_min']) for v in rows),
            any_smaller=int(any(v['result']=='smaller' for v in rows)),complete=int(not x['missing']),
            all_smaller=int(all(v['result']=='smaller' for v in rows)),point_targets=sum(v['boundary']=='point' for v in rows)))
    csvout(out,'range_states',changes)
    for pop in ('comparable','practical'):
        sel=[v for v in changes if member(v,pop)]
        stats[pop]['range']={k:sum(v[k]for v in sel)for k in ('complete','any_smaller','all_smaller')}
    for name in ('control_bottlenecks','missingness'):
        stats[name]={}
        for x in local(name):
            level=x['domain']+'_'+x['state'] if name=='control_bottlenecks' else x['moderator']
            stats[name]['_'.join([x['population'],x['design'],level])]=int(x['n' if name=='control_bottlenecks'else 'unknown'])
    ts=local('stability')
    for pop in ('practical','comparable'):
        positive={'joint/'+x['key']for x in js if member(x,pop)and x['result']=='smaller'}
        stats[pop]['joint_stress']={name:dict(assessed=sum(x['stable_smaller']!=''for x in s),
             stable=sum(x['stable_smaller']=='1'for x in s)) for name,s in groups([x for x in ts if x['id']in positive],'scenario').items()}
    stats['archive_flow']=dict(Counter(x['archive'] for x in T))
    stats['exposure']={name:count([x for x in C if member(x,'comparable') and x['basis']==name],'C')
         for name in sorted({x['basis']for x in C if member(x,'comparable')})}
    oldstrict=[x for x in read('data/E10_memberships.csv') if x['population']=='strict' and x['design']=='C']
    oldodg=[x for x in oldstrict if x['report_id'].startswith('RPT-S-ed35')]
    stats['odgen_prior']=dict(pairs=len(oldodg),declines=sum(x['result']=='decline'for x in oldodg),
        remaining_gains=sum(x['result']=='gain' for x in oldstrict if x not in oldodg),remaining=len(oldstrict)-len(oldodg))
    assert len({x['key']for x in A})==len(A)
    alias_rows=read('data/aliases.csv')
    history=local('C_reconciliation')
    old_ids=groups(read('data/E10_memberships.csv'),'outcome_id')
    oldbykey=groups([(k,x['old'])for x in history for k in x['new_keys'].split('|')if k],lambda v:v[0])
    csvout(out,'current_C_crosswalk',[dict(key=x['key'],budget=x['budget'],assisted_id=x['assisted_id'],
        prior=join(h for _,h in oldbykey[x['key']] if next(iter(old_ids[h]))['assisted_arm_id']==x['assisted_id'] or
             any(a['extracted_id']==next(iter(old_ids[h]))['assisted_arm_id'] and a['canonical_id']==x['assisted_id'] for a in alias_rows)),
        tier=x['tier'],result=x['result'],reason=x['reason'])for x in C])
    O['excluded_old']=sum(x['key'].startswith('old-')for x in L['candidates'])
    O['excluded_scan']=sum(x['key'].startswith('scan-')for x in L['candidates'])
    O['mixed_precision']=sum(x['regime']=='mixed' and bool(x['precision']) for x in mat)
    O['mixed_joint']=sum(x['regime']=='mixed' and x['joint_result']=='smaller' for x in mat)
    O['mixed_grids']=sum(x['regime']=='mixed' for x in mat)
    named=[('He','RPT-3812'),('ODGEN','RPT-S-ed356'),('Qiu','RPT-S-4d8'),('SkyScenes','RPT-S-feeb')]
    stats['major']={label:outcome_count([x for x in C if member(x,'comparable') and x['report_id'].startswith(pref)],'C')for label,pref in named}
    sources={'SkyScenes':'RPT-S-feeb','Nowruzi':'nowruzi','AnySynth':'RPT-S-e187','Lin':'RPT-66257',
             'PestNet':'RPT-S-c79','Fang':'fang2024','InstaGen':'feng2024','Dwibedi':'dwibedi','Pos4CHD':'RPT-9fd10',
             'Kupyn':'RPT-S-c25','DomainRAG':'RPT-S-2b0','RD':'RPT-S-279','GenSeg':'Zhang2025','PPE':'quattrocchi',
             'Campus':'RPT-84a','Ozeren':'RPT-S-a66','ODGEN':'RPT-S-ed35','Cowpea':'RPT-S-eefa','MPAD':'RPT-S-1342','HandsOff':'RPT-S-a06d','He':'RPT-3812','Qiu':'RPT-S-4d8'}
    csvout(out,'example_index',[dict(source_name=nm,design=kind,key=x['key'],budget=x.get('budget',''),report_id=x['report_id'],
        result=x['result'],source=x['source'],locator=x['locator'])for nm,prefix in sources.items()for kind,listing in {**sets,'joint':js}.items()
        for x in listing if x['report_id'].startswith(prefix)])
    # Source inventory and release linkage.
    inventory=[]
    for path,field in [('primary','label'),('sky_source','locator'),('exposure/exposure_sources','source_key'),('variants/sources','version')]:
        for x in read('provenance/'+path+'.csv'):
            if x.get('sha256'):inventory.append(dict(report_id=x['report_id'],url=x['url'],sha256=x['sha256'],version=x[field],ledger='provenance/'+path+'.csv'))
    wb=read('provenance/e8_conflict_uncertainty_provenance.csv')[0]
    inventory.append(dict(report_id='Zhang2025GenSeg',url=wb['auxiliary_url'],sha256=wb['auxiliary_sha256'],version='Source Data workbook',ledger='provenance/e8_conflict_uncertainty_provenance.csv'))
    seen=set()
    for x in read('provenance/r6/panels.csv'):
        i=(x['report_id'],x['source'],x['sha256'])
        if i in seen:continue
        seen.add(i)
        inventory.append(dict(report_id=i[0],url=i[1],sha256=i[2],version=x['locator'],ledger='provenance/r6/panels.csv'))
    csvout(out,'sources',inventory)
    links=[]
    for k,v in {**sets,'joint':js,'joint_combined':L['combined']}.items():
        for x in v:
            members=join(pop for pop in ['practical','comparable','qualified','strict'] if member(x,pop))
            links.append(dict(design=k,key=x['key'],budget=x.get('budget',''),populations=members,task=x['task'],report_id=x['report_id'],
                family=x['family'],series=x.get('keys',x['key']),target_cell=x.get('anchor',x.get('targets','')),
                real_cell=x.get('real_id',''),assisted_cell=x.get('assisted_id',''),outcome=x['result'],archive=x['archive'],extraction=x['extraction'],official=x['official'],official_locator=x['official_locator'],
                source=x['source'],locator=x['locator']))
    from analysis.r6_checks import validate_links, sensitivities
    validate_links(links,dict(**sets,joint=js,joint_combined=L['combined']))
    sensitivities(out,sets,stats['r6'])
    from analysis.partition import audit_paths
    audit_paths(out,L['candidates'],js,stats['r6'])
    from analysis.exhibits import generate
    csvout(out,'claim_links',links)
    from analysis.robustness import publish
    stats['r7'],stats['current']=publish(out,sets,L['grids'])
    from analysis.fixed_grid import publish as fixed_grid
    stats['fixed'] = fixed_grid(out)
    # Three disjoint exclusion routes. Historical residuals have no A decision.
    excluded = [x for x in read(out/'candidates.csv') if x['tier']=='excluded']
    residual = {x['key'] for x in read('data/residual_candidates.csv')}
    earlier = [x for x in excluded if x['key'] in residual]
    gaps = [x for x in excluded if x['result']=='unassessed']
    threshold_keys = {x['key'] for x in L['filter_rows']}
    filtered = [x for x in excluded if x['key'] in threshold_keys]
    assert all(not x['design'] and x['reason'] for x in earlier)
    assert all(x['reason'].startswith('No observed pass and missing assisted score.') for x in gaps)
    assert len(earlier+gaps+filtered)==len({x['key'] for x in earlier+gaps+filtered})==len(excluded)
    stats['exclusions'] = dict(residual=len(earlier), missing=len(gaps), threshold=len(filtered))
    generate(out,stats)
    from analysis.r8 import publish as publish_r8
    publish_r8(out)
    render(out,stats,sets,js)


def render(out,stats,sets,js):
    """Use the same numeric dictionary for the supplement, evidence tables and figure."""
    def leaves(z,prefix=''):
        for k,v in z.items():
            name=prefix+str(k)
            if isinstance(v,dict):yield from leaves(v,name+'.')
            elif type(v)in (float,int):yield name,v
    def write(name,s):
        (out/name).write_bytes((s+'\n').encode('utf8'))
    lines=[];links=[]
    def entry(k,v,table,query):
        assert re.fullmatch('[a-zA-Z0-9_., -]+',k),k
        val=f'{100*v:.1f}'if isinstance(v,float)else str(v)
        lines.append(r'\expandafter\def\csname rOne.'+k+r'\endcsname{'+val+'}')
        links.append(dict(id=k,value=v,printed=val,analysis='analysis/synthesis.py + analysis/publish.py',config='config/release.yaml',
                  basis=table,selector=query))
    for k,v in leaves(stats):
        a=k.split('.');head=a[0];kind=a[1] if len(a)>1 else ''
        tab='results/A.csv';test=head+' / '+kind
        if head=='flow':tab='results/report_dispositions.csv + results/candidates.csv + results/cells.csv + data/comparisons.csv + data/extracted_arms.csv';test=k
        elif head=='search':tab='results/active_screen.csv + results/flow_r8.json + provenance/r8/screen.csv + provenance/r6/candidate_links.csv + provenance/r3/flow.json + provenance/r3/queries.csv + provenance/r3/screening.csv + provenance/coverage/screening.csv + provenance/coverage/discovery.csv';test=k
        elif head=='audit':tab='results/shared_cells.csv + results/prior_joint_crosswalk.csv + results/dose_sweeps.csv + provenance/repeated_comparators.csv + provenance/e8_principal_checked_cells.csv + provenance/coverage/metadata_corrections.csv + data/E10_candidates.csv';test=k
        elif head=='resources':tab='results/resource_points.csv + results/resource_states.csv';test=k
        elif head=='inventory':tab='provenance/r6/panels.csv + provenance/r3/sky_inventory.csv + provenance/r3/selection_scenarios.csv + results/source_coverage.csv';test=k
        elif head=='odgen_prior':tab='data/E10_memberships.csv';test='strict / C / ODGEN vs others'
        elif head=='exposure':tab='results/moderators.csv';test='comparable / C / basis / '+kind
        elif head=='major':tab='results/family_influence.csv + results/example_index.csv';test='comparable / C / '+kind
        elif head=='cases':tab='results/case_links.csv';test='selector='+kind
        elif head=='archive_flow':test='comparable by archive'
        elif head=='filter_scenario':tab='results/filter_scenario.csv';test='design='+kind
        elif head in ('control_bottlenecks','missingness'):tab='results/'+head+'.csv';test=kind
        elif kind=='E10':tab='data/E10_memberships.csv';test=head+' / '+a[2]
        elif kind in ('stress','joint_stress'):tab='results/stability.csv + results/'+('joint' if kind=='joint_stress'else 'A')+'.csv';test=k+' / nominal smaller'
        elif kind=='joint':tab='results/joint.csv'
        elif kind=='sweep':tab='results/linked_blocks.csv'
        elif kind=='sensitivity':tab='results/target_sensitivity.csv';test=k
        elif kind=='range':tab='results/range_states.csv + results/target_intervals.csv'
        elif kind[0]in 'ABC':
            tab='results/'+kind[0]+'.csv'
            if 'task' in kind:test+=' / '+a[2]
            if 'loo_' in k or 'equal_family' in k:tab='results/family_influence.csv'
        if head=='audit' and kind.startswith('mixed'):tab='results/nowruzi.csv';test=kind
        if head=='audit' and kind.startswith('excluded'):tab='data/residual_candidates.csv';test=kind
        if k.endswith('.A.no_reduction'):test+=' / same + larger + shortfall'
        if k.endswith('.A.sky_nowruzi'):test+=' / smaller in SkyScenes and Nowruzi'
        if head=='intersection':
            tab=('results/a_intersections.csv + results/a_memberships.csv + results/A.csv + '
                 'results/resource_points.csv + results/control_decisions.csv')
            test='comparable / A / subset='+kind+' / '+a[2]
        if head=='selection':
            tab='provenance/r3/selection_scenarios.csv'
            test='report_id='+{'roe':'SEG-ROE2026','xpaste':'RPT-8bd1e5b8be3d68ef41c1'}[kind]
            tab+=' + data/grid_observations.csv'
            test+=' / key absent from active grid'
        if k=='inventory.selection_points':
            tab='provenance/r3/selection_scenarios.csv + data/grid_observations.csv'
            test='all historical selection records with key absent from active grid'
        if k=='inventory.context_rechecks':
            tab='provenance/r6/coverage.csv'
            test='review=contextual reassessment (historical)'
        if head=='r6':
            test=k
            tab='results/matched_flow.csv + results/matched_series.csv + results/budget_support.csv'
            if kind.startswith(('original_', 'combined_')):tab='results/bundle_outcomes.csv + results/bundle_endpoints.csv'
            if kind.startswith('official_'):tab='results/sensitivity_summary.csv + results/scenario_members.csv'
            if kind=='references':tab='results/shared_targets.csv + results/mixed_target_cases.csv'
            if kind in ('partition','fang_pair'):tab='results/joint_partition.csv + results/two_metric_cases.csv'
            if kind.startswith(('all_partial','no_deng','historic_partial','no_overlap')):tab='results/coverage_scenarios.csv + results/coverage_members.csv'
            if kind=='assisted':tab='results/resource_points.csv'
        if head in ('r7','current'):
            test='scenario='+kind+' / '+a[-1]
            tab=f'results/{head}_sensitivity.csv + results/{head}_members.csv'
            if kind=='digests':tab='provenance/r6/score_evidence.csv + results/A.csv';test=k
            if kind=='composition':tab='results/matched_series.csv';test=k
            if kind=='partial':tab=f'results/{head}_partial.csv + results/panel_states.csv + provenance/r6/panels.csv + provenance/r3/panels.csv + provenance/r8/panel_history.csv';test=k
            if kind=='first_pass':tab=f'results/{head}_first_pass.csv';test=k
            if head=='r7' and kind in ('digests','composition'):
                tab+=' + provenance/r8/excluded_scores.csv + provenance/r8/excluded_grid.csv + provenance/r6/candidate_decisions.csv + data/grid_observations.csv'
                test+=' / R7 reports, restore Lin VOC and exclude four standalone LVIS Copy-Paste rows'
        if head=='exclusions':
            tab='results/candidates.csv + data/residual_candidates.csv'
            test='tier=excluded / '+dict(residual='in residual_candidates',missing='result=unassessed',threshold='key in filter_scenario.csv')[kind]
        if head=='fixed':
            tab='results/fixed_grid_summary.csv + results/fixed_grid.csv + results/target_sensitivity.csv + results/matched_series.csv + results/A.csv'
            test='subset='+kind+' / scenario='+a[2]+' / '+a[3]
        entry(k,v,tab,test)
        if head=='fixed':links[-1]['analysis']='analysis/fixed_grid.py + analysis/synthesis.py + analysis/budgets.py'
        if head in ('r7','current'):links[-1]['analysis']='analysis/robustness.py'
        if head=='r6':links[-1]['analysis']='analysis/endpoints.py + analysis/budgets.py + analysis/r6_checks.py + analysis/partition.py'
        if head in ('intersection','selection','inventory'):
            links[-1]['analysis']='analysis/resource_audit.py + analysis/publish.py'
    def source_value(k,design,prefix,field,digits=None):
        row=next(x for x in sets[design] if x['key'].startswith(prefix))
        v=row[field];entry(k,str(round(v,digits)) if digits is not None else str(v),'results/'+design+'.csv',row['key']+' / '+field)
    for label,pref in [('insta','P2-O-47eb'),('kupyn','kupyn-YOLOv5m-sweep')]:
        for f in ['linear','log']:source_value(label+'.'+f,'B',pref,f,2)
    for key,pref in [('dwibedi','P2-O-f3ca7c'),('sky','SkyScenes-1-1'),('lin','lin-COCO-1100'),('karam','Karam-GAN-R50'),('deepfish','DomainRAG-DeepFish-main')]:
        for f in ['target','real_min','assisted_min']:source_value(key+'.'+f,'A',pref,f)
    # The in-paper domain and query tables have distinct populations and sources.
    for x in read(out/'moderators.csv'):
        if (x['population'],x['design'],x['moderator'])!=('comparable','A','domain'):continue
        for field in ('n','families','smaller','same','larger','shortfall'):
            links.append(dict(id='application.'+x['level']+'.'+field,value=x[field],printed=x[field],
                analysis='analysis/synthesis.py + analysis/publish.py',config='config/release.yaml',
                basis='results/moderators.csv + results/A.csv',selector='comparable / A / domain / '+x['level']+' / '+field))
    for x in read('provenance/coverage/queries.csv'):
        if x['route']!='ranked main search' or x['status']!='returned':continue
        for field in ('executed','exact_request','requested_limit','captured'):
            links.append(dict(id='ranked.'+x['query_id']+'.'+field,value=x[field],printed=x[field],
                analysis='scripts/build_documents.py',config='config/release.yaml',
                basis='provenance/coverage/queries.csv',selector=x['query_id']+' / '+field))
    for row in read(out/'r8_claims.csv'):
        links.append(dict(id=row['id'],value=row.get('value',row['printed']),printed=row['printed'],
            analysis='analysis/r8.py',config='config/release.yaml',basis=row['basis'],selector=row['selector']))
    assert len(links)==len({r['id'] for r in links})
    csvout(out,'claim_map',links)
    write('values.tex','\n'.join(lines))
    def table(name,rs):write(name+'.tex','\n'.join(' & '.join(map(str,row))+r' \\' for row in rs))
    def sequence(z,fields):return [z[k] for k in fields.split()]
    tr=[]
    for code,pop in [('Comparable','comparable'),('Practical','practical')]:
        z=stats[pop]
        for title,task in [('Detection','detection'),('Segmentation','segmentation'),('Combined','')]:
            tr.append([code if task=='detection' else '',title]+sequence(z['A_task'][task]if task else z['A'],'n families smaller same larger shortfall signal_families'))
    table('tasks',tr)
    def pair(x):
        return str(x['real_min'])+'/'+str(x['assisted_min'])
    nom={x['key']:x for x in sets['A']}
    best={x['key']:x for x in read(out/'target_sensitivity.csv') if x['scenario']=='best'}
    joint={x['key']:x for x in js}
    from analysis.r8_policy import VOC, excluded_grids
    from analysis.synthesis import branch, series
    for code,g in excluded_grids().items():
        if code in VOC:
            real,assisted=branch(g,'real'),branch(g,'assisted')
            nom[code]=series(real,assisted,real[-1].score,1)[0]
            best[code]=series(real,assisted,max(x.score for x in real),1)[0]
    cc='lin-VOC-1000'
    steps=[[r'Lin, VOC sensitivity \cite{lin2023fsod}',nom[cc]['target'],str(best[cc]['target'])+', best real score']]
    for code,title in [('1000','Add'),('1100','Add and crop'),('1110','Also select')]:
        k='lin-VOC-'+code
        steps.append([r'\quad '+title,pair(nom[k]),pair(best[k])])
    steps.append([r'PestNet, composite with GAN \cite{pest}','Recall, '+pair(nom['Karam-GAN-R50']),'Also mean IoU, '+pair(joint['Karam-GAN'])])
    n='nowruzi-BDD-7D-mixed-person'
    steps.append([r'BDD, Synscapes \cite{nowruzi2019}','Precision, '+pair(nom[n+'-precision']),'Also recall, '+pair(joint[n])])
    table('choices',steps)
    tr=[]
    for code,pop in [('Comparable','comparable'),('Practical','practical')]:
        z=stats[pop]
        for title,task in [('Detection','detection'),('Segmentation','segmentation'),('Combined','')]:
            tr.append([code if task=='detection' else '',title]+sequence(z['B_task'][task]if task else z['B'],'n families')+
                   sequence(z['C_task'][task]if task else z['C'],'n families gain decline tie'))
    table('bc',tr)
    table('exposure',[[k.capitalize()]+sequence(v,'n families gain decline tie')for k,v in stats['exposure'].items()])
    table('controls',[[name]+[stats['control_bottlenecks'][pop+'_'+kind+'_'+dom+'_'+s]for pop,s in
                [('comparable','unresolved'),('practical','differences')] for kind in 'ABC']
         for dom,name in [('architecture','Architecture'),('initialization','Initialisation'),('optimization','Optimisation recipe'),
                          ('exposure','Effective exposure'),('access','Additional real access'),('evaluation','Evaluation')]])
    summaries=[]
    for name,level in [('Primary','A'),('Archival scores','A_archival'),('Both arms have two or more scores','dense'),('Sparse','sparse'),
       ('Real score at assisted pass','support'),('No real score there','unsupported'),('Best real score','best'),
       ('Relax by 0.5 points','relax_0.5'),('Relax by 1 point','relax_1'),('Complete scores','complete'),('Joint requirements','joint')]:
        chunk=[name]
        for pop in ('comparable','practical'):
            z=stats[pop]
            chunk+=sequence(z.get(level)or z['sensitivity'][level],'n families smaller')
        summaries.append(chunk)
    table('checks',summaries)
    tr=[]
    for scenario in ['rounding','0','0.05','0.10','0.15','0.25','0.50','1.00']:
        l=['Rounding' if scenario=='rounding'else scenario]
        for pop in ['comparable','practical']:
            for run in ['stress','joint_stress']:
                s=stats[pop][run][scenario]
                l.append(str(s['stable'])+'/'+str(s['assessed']))
        tr.append(l)
    table('stress',tr)
    table('domains',[[{'indoor_general_objects':'Indoor/general objects','aerial_remote_sensing':'Aerial/remote sensing','industrial_inspection':'Industrial inspection','medical_biological_imaging':'Medical/biological'}.get(x['level'],x['level'].capitalize()),x['n'],x['families'],x['smaller'],x['same'],x['larger'],x['shortfall']]
         for x in read(out/'moderators.csv') if x['design']=='A' and x['population']=='comparable' and x['moderator']=='domain'])
    table('mixed',[[v['benchmark'],v['source'].split()[0],v['classes'],v['precision']or'--',v['recall']or'--',v['joint_min']or'--']
        for v in read(out/'nowruzi.csv') if v['regime']=='mixed'and 'person' in v['joint']])
    # Text labels and a common denominator make concentration visible in print.
    vals=stats['comparable']
    s=[r'\begin{tabular}{@{}lrl@{}}'];bars=[]
    for i,(label,k) in enumerate([('All series','A'),('Excluding class IoU','without_class_IoU'),('Excluding SkyScenes','without_SkyScenes'),
                ('Excluding Nowruzi','without_Nowruzi'),('Excluding both','both_omitted')]):
        m,n=vals[k]['smaller'],vals[k]['n'];ratio=m/n
        s.append(label+' & '+str(m)+'/'+str(n)+r' & {\color{ink}\rule{'+f'{ratio*105:.4f}'+r'mm}{5pt}} \\')
        y=64+i*37
        bars.append(f'<text x="18" y="{y}">{label}</text><text x="220" y="{y}">{m}/{n}</text><rect x="305" y="{y-12}" width="{780*ratio:.2f}" height="12" fill="#17566b"/><text x="{315+780*ratio:.2f}" y="{y}">{100*ratio:.1f}%</text>')
    write('concentration.tex','\n'.join(s+[r'\end{tabular}']))
    write('concentration.svg','<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 244" font-family="sans-serif" font-size="15" fill="#142d3e"><rect width="680" height="244" fill="white"/><text x="18" y="26" font-size="17" font-weight="bold">Smaller observed budgets among comparable series</text>'+''.join(bars)+'</svg>')
