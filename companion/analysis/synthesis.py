"""Source decisions are inputs. Classification, thresholds and summaries are derived."""
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal as D
from fractions import Fraction as F
from itertools import pairwise
from pathlib import Path
from statistics import mean

from analysis.revision_budget import BudgetPoint, brackets, observed_at
from analysis.e7_solver import Arm, Requirement, Interval, solve

ROOT = Path(__file__).resolve().parents[1]
DOMAINS = 'architecture initialization optimization access evaluation exposure'.split()
POPS = ['practical', 'comparable', 'qualified', 'strict']
SIGNS = dict(A=['smaller','same','larger','shortfall'], B=['below','equal','above'], C=['gain','decline','tie'])
SHARED = 'key joint report_id family task benchmark split classes metric model cohort variant regime unit scale orientation domain generator archive'.split()


def read(file):
    with (ROOT/file).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def groups(rows, by):
    out = defaultdict(list)
    for x in rows:
        out[by(x) if callable(by) else x[by]].append(x)
    return out


def csvout(out, name, rows, fields=None):
    rows = list(rows)
    if not fields:
        fields = list(dict.fromkeys(k for row in rows for k in row))
    with (out/(name+'.csv')).open('w', encoding='utf8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def save(out, name, payload):
    (out/name).write_bytes((json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False, default=str)+'\n').encode())


def join(seq):
    return '|'.join(dict.fromkeys(str(s) for s in seq if s not in (None,'')))


def tier(rows):
    # No subsetting or retargeting inside a grid
    states = {x[k] for x in rows for k in DOMAINS}
    if not states <= {'different','matched','unresolved'}:
        raise ValueError(states)
    if any(x['architecture']=='different' or x['evaluation']=='different' for x in rows):
        return 'excluded'
    if 'different' in states or any(x.get('conflict') for x in rows):
        return 'practical_only'
    return 'qualified' if 'unresolved' in states else 'strict'


def member(x, pop):
    return x['tier']!='excluded' and (pop=='practical' or x['tier']==pop or
             pop=='comparable' and x['tier'] in ('qualified','strict'))


def check_grid(gg):
    for field in ('report_id','family','benchmark','task','split','classes','metric','scale','unit','orientation','model','variant','cohort','regime'):
        if len({r[field] for r in gg}) != 1 or not gg[0][field]:
            raise ValueError((gg[0]['key'],field))
    if len(set(D(x['budget']) for x in gg)) != len(gg):
        raise ValueError('Duplicate source budgets in '+gg[0]['key'])
    for x in gg:
        if D(x['budget'])<=0:
            raise ValueError('Nonpositive budget')
        for b in ('real','assisted'):
            if x[b]:
                assert x[b+'_id'] and (x['scale']=='composite' or 0<=D(x[b])<=D(x['scale'])),(x['key'],x[b])


def branch(gg,b):
    return [BudgetPoint(x[b+'_id'],D(x['budget']),D(x[b]) if x[b] else None)
            for x in gg if x[b+'_id']]


def label(r,s):
    if not r:return 'unassessed'
    if not s:return 'shortfall'
    return 'smaller' if s.budget<r.budget else 'larger' if s.budget>r.budget else 'same'


def crossed(S,r,s,target,direction):
    if not r or not s:return None
    return next((t for t in brackets(S,target,direction) if t.entry and t.upper.id==s.id),None)


def series(R,S,t,direction):
    r,s=(observed_at(g,t,direction) for g in (R,S))
    result=label(r,s)
    return dict(target=t,real_min=r.budget if r else '',assisted_min=s.budget if s else '',
                real_id=r.id if r else '',assisted_id=s.id if s else '',result=result,
                saving_pct=100*(1-s.budget/r.budget) if r and s else '',
                real_at_pass=('yes' if any(p.budget==s.budget and p.score is not None for p in R) else 'no') if s else 'no pass'), crossed(S,r,s,t,direction)


def curve(G):
    return join(f"{p.budget}={p.score if p.score is not None else '?'}" for p in G)


def interval(score,scale,radius,digits):
    v=F(score)
    if radius=='rounding':
        if digits=='':return None
        h=F(1,2*10**int(digits))
        return Interval(max(0,v-h),min(int(scale),v+h),True,v+h>int(scale))
    eps=F(radius)*int(scale)/100
    return Interval(max(0,v-eps),min(int(scale),v+eps))


def stability(layers,code,radii):
    # Each layer represents one endpoint. No independent variable for the anchor.
    arms=defaultdict(list)
    values={}
    for layer in layers:
        anchor=max((x for x in layer if x['real_id']),key=lambda x:D(x['budget']))
        for x in layer:
            for b in ('real','assisted'):
                if not x[b+'_id']:continue
                key=x[b+'_id'] if x[b] else None
                if key:
                    spec=(x[b],x['scale'],x['digits_'+b])
                    if key in values:assert values[key]==spec
                    values[key]=spec
                arms[b,x['budget']].append(Requirement(key,anchor['real_id'],x['orientation']))
    ar,ass=([Arm(b+n,n,tuple(rr)) for (side,n),rr in arms.items() if side==b] for b in ('real','assisted'))
    for radius in ['rounding']+radii:
        bounds={i:interval(sc,sz,radius,dp) for i,(sc,sz,dp) in values.items()}
        if None in bounds.values():
            yield dict(id=code,scenario=radius,outcomes='precision unavailable',stable_smaller='',minima=''),{}
            continue
        sol=solve(ar,ass,bounds)
        labels=sorted({x.result for x in sol})
        def state(x):
            return str(x.budget) if x.budget is not None else x.state
        w={state(x.real)+'/'+state(x.assisted):{k:str(v) for k,v in a.items()} for x,a in sol.items()}
        yield dict(id=code,scenario=radius,outcomes=join(labels),stable_smaller=int(labels==['smaller']),minima=join(sorted(w))),w


def count(rows,design):
    nums=Counter(x['result'] for x in rows)
    d=dict(n=len(rows),reports=len({x['report_id']for x in rows}),families=len({x['family']for x in rows}))
    d.update({s:nums[s] for s in SIGNS[design]})
    assert sum(d[s]for s in SIGNS[design])==len(rows),nums
    return d


def dose_group(vals):
    vals=[x['dose']for x in vals if x['assisted_id']]
    if all(v in ('unknown','','unresolved')for v in vals):return 'unknown'
    if 'unknown'in vals:return 'partial'
    return 'one stated dose or rule' if len(set(vals))==1 else 'varies by budget'


def common(rows):
    from analysis.endpoints import provenance
    z={k:rows[0][k]for k in SHARED}
    z.update(provenance(rows))
    z.update(tier=tier(rows),conflict=join(x.get('conflict','') for x in rows),basis=join(x['exposure_basis']for x in rows),dose_policy=dose_group(rows),
        dose=join(x['dose'] for x in rows if x['assisted_id']),access=join(x['access'] for x in rows),
        differences=join(k for k in DOMAINS if any(x[k]=='different'for x in rows)),
        unresolved=join(k for k in DOMAINS if any(x[k]=='unresolved'for x in rows)),
        source=join(x['url']for x in rows),locator=join(x['locator']for x in rows),reason=join(x['reason']for x in rows))
    return z


def analysis(cfg,out):
    if cfg['target']!='largest_positive_real_budget':
        raise ValueError('This release contains no separate source target.')
    observations=read(cfg['input'])
    from analysis.endpoints import locate
    locate(observations,read('provenance/r6/sky_crosswalk.csv'))
    from analysis.endpoints import other_editions
    other_editions(observations,read('provenance/r6/official_patch.csv'))
    from analysis.r6_checks import bind
    bind(observations,read('provenance/r6/score_evidence.csv'),read('provenance/r6/edition_locations.csv'))
    reports={x['report_id']:x for x in read('data/reports.csv')}
    decisions=read('data/source_decisions.csv')
    extracted=read('data/extracted_arms.csv')
    assert {x['arm_id']for x in decisions}=={x['arm_id'] for x in extracted}
    grids=groups(observations,'key')
    # A source cell can be cited by a later report without creating a new run.
    reuse=read('provenance/r8/shared_controls.csv')
    origins={(x['report_id'],x['cell_id']):x['origin_family'] for x in reuse}
    assert len(origins)==len(reuse)
    assert set(origins)=={(x['report_id'],x['real_id']) for x in observations
        if x['report_id']!='RPT-cb0dfbea173c3e844fe3' and x['real_id'] in
        {'P267-LVIS-MaskR-CNN-all-real','P267-LVIS-MaskR-CNN-rare-real'}}
    ids={};cells=[];alias=[];uses=defaultdict(list);controls=[]
    A=[];B=[];C=[];alts=[];ranges=[];candidates=[];joint=defaultdict(list)
    filter_rows=[];usedpairs={};adj=[];stresses=[];witness={};unassessed=[]
    def perturb(ls,k):
        for item,w in stability(ls,k,cfg['stress_pp']):
            stresses.append(item)
            if w:witness[k+'@'+item['scenario']]=w
    for key,gg in grids.items():
        gg.sort(key=lambda x:D(x['budget']))
        check_grid(gg)
        base=common(gg);direction=1 if base['orientation']=='higher'else -1
        assert reports[base['report_id']]['selection_study_id']==base['family']
        for x in gg:
            c=common([x])
            controls.append(dict(key=key,budget=x['budget'],tier=c['tier'],series_tier=base['tier'],
                **{k:x[k]for k in DOMAINS+['reason','url','locator','detail','conflict','exposure_basis','real_id','assisted_id']}))
            for side in ('real','assisted'):
                i=x[side+'_id']
                if not i:continue
                spec=(D(x[side]) if x[side] else None,D(x['budget']),x['scale'],x['unit'],origins.get((x['report_id'],i),x['family']))
                if i in ids and ids[i]!=spec:raise ValueError((key,i,ids[i],spec))
                ids[i]=spec
                uses[i].append(key)
                cells.append(dict(id=i,key=key,branch=side,budget=x['budget'],value=x[side],precision=x['digits_'+side],report=x['report_id'],metric=x['metric'],scale=x['scale'],unit=x['unit'],archive=x['archive'],extraction=x['extraction'],official=x['official'],official_locator=x['official_locator'],source=x['url'],locator=x['locator']))
            if x['real'] and x['assisted']:
                pair=(x['real_id'],x['assisted_id'])
                if pair in usedpairs:
                    alias.append(dict(key=key,duplicate_of=usedpairs[pair],real_id=pair[0],assisted_id=pair[1]))
                    continue
                delta=D(x['assisted'])-D(x['real'])
                z=dict(c,design='C',real_id=pair[0],assisted_id=pair[1],budget=x['budget'],real_score=x['real'],assisted_score=x['assisted'],delta=delta,
                    result='tie' if delta==0 else 'gain' if direction*delta>0 else 'decline')
                if c['tier']!='excluded':
                    C.append(z);usedpairs[pair]=key
                elif key==cfg['filter_scenario']:filter_rows.append(z)
        if len(gg)<2:continue
        R,S=branch(gg,'real'),branch(gg,'assisted')
        anchor=R[-1]if R else None
        record=dict(base,real_grid=curve(R),assisted_grid=curve(S),anchor=anchor.id if anchor else '',anchor_budget=anchor.budget if anchor else '',
            scored_real=sum(p.score is not None for p in R),scored_assisted=sum(p.score is not None for p in S),
            missing=join(p.id for p in R+S if p.score is None),starting=min((p.budget for p in S),default=''))
        record['density']='both 2+' if min(record['scored_real'],record['scored_assisted'])>=2 else 'sparse'
        if not anchor or anchor.score is None or not record['scored_assisted']:
            candidates.append(dict(record,tier='excluded',reason='Missing anchor or no scored assisted point. '+base['reason']))
            continue
        nom,t=series(R,S,anchor.score,direction)
        record.update(nom,design='A')
        if record['result']=='shortfall' and any(s.score is None for s in S):
            record.update(tier='excluded',result='unassessed',reason='No observed pass and missing assisted score. '+base['reason'])
        candidates.append(record)
        if record['tier']=='excluded':
            if key==cfg['filter_scenario']:filter_rows.append(record)
            continue
        A.append(record)
        if record['joint']:joint[record['joint']].append(gg)
        if t:
            B.append(dict(record,design='B',observed=record['result'],lower=t.lower.budget,upper=t.upper.budget,lower_id=t.lower.id,upper_id=t.upper.id,
                lower_score=t.lower.score,upper_score=t.upper.score,linear=t.linear,log=t.log,
                structural=int(t.upper.budget==record['real_min']),linear_saving_pct=100*(1-t.linear/float(record['real_min'])),
                log_saving_pct=100*(1-t.log/float(record['real_min'])),
                result='below' if t.linear<float(record['real_min']) else 'above' if t.linear>float(record['real_min']) else 'equal'))
        for q in brackets(S,anchor.score,direction):
            adj.append(dict(key=key,lower=q.lower.id,upper=q.upper.id,entry=int(q.entry),selected=int(t==q),linear=q.linear,log=q.log))
        vals=[p.score for p in R if p.score is not None]
        best=max(vals,key=lambda s:direction*s)
        for alt,tg in [('best',best)]+[('relax_'+v,anchor.score-direction*D(v)*D(record['scale'])/100)for v in cfg['relax_pp']]:
            res,bb=series(R,S,tg,direction)
            alts.append(dict(base,scenario=alt,nominal=record['result'],**res,bracket=int(bb is not None),linear=bb.linear if bb else '',log=bb.log if bb else ''))
        # Exact observed range partition, including the transition points
        cuts=sorted(set(p.score for p in R+S if p.score is not None and min(vals)<=p.score<=max(vals)))
        for l,h in [(l,l)for l in cuts]+list(pairwise(cuts)):
            r1,b1=series(R,S,(l+h)/2,direction)
            ranges.append(dict(key=key,lower=l,upper=h,boundary='point' if l==h else 'open interval',**r1))
        if member(record,'comparable') or record['result']=='smaller':
            perturb([gg],key)
    return finalize(cfg,out,locals())


def joint_case(jid,layers):
    from analysis.endpoints import bundle
    return bundle(jid,layers)


def outcome_count(rows,kind):
    z=count(rows,kind)
    sig=SIGNS[kind][0]
    z['signal_families']=len({x['family']for x in rows if x['result']==sig})
    if kind=='B':
        z['structural']=sum(x['structural'] for x in rows)
        z['log_below']=sum(x['log']<float(x['real_min']) for x in rows)
        z['observed_smaller']=sum(x['observed']=='smaller' for x in rows)
    return z


def fraction(n,d):
    return round(n/d,9) if d else None


def summarize(out,sets,alts,js,stresses):
    from analysis.resource_audit import FIELDS, flag
    stats={};mods=[];influence=[];gates=[];mflag=[];hist=[]
    for pop in POPS:
        P=stats[pop]={}
        for design,universe in sets.items():
            T=[x for x in universe if member(x,pop)]
            headline=P[design]=outcome_count(T,design)
            sig=SIGNS[design][0]
            fam=groups(T,'family')
            shares={f:sum(x['result']==sig for x in v)/len(v)for f,v in fam.items()}
            headline['row_share']=fraction(headline[sig],len(T))
            headline['equal_family']=round(mean(shares.values()),9) if shares else None
            P[design+'_task']={k:outcome_count([v for v in T if v['task']==k],design) for k in ('detection','segmentation')}
            P[design+'_archival']=outcome_count([x for x in T if x['archive']=='archival'],design)
            oms=[]
            for f,v in fam.items():
                z=count(v,design)
                omit=fraction(headline[sig]-z[sig],len(T)-len(v))
                if omit is not None:oms.append(omit)
                influence.append(dict(population=pop,design=design,family=f,report_ids=join(x['report_id'] for x in v),
                    **z,share=shares[f],weight=fraction(len(v),len(T)),omit_n=len(T)-len(v),
                    omit_signal=headline[sig]-z[sig],omit_share=omit,
                    omit_equal_family=fraction(sum(shares.values())-shares[f],len(fam)-1)))
            headline['loo_min']=min(oms,default=None);headline['loo_max']=max(oms,default=None)
            for k in DOMAINS:
                for status in ('unresolved','differences'):
                    rows=[x for x in T if k in x[status].split('|')]
                    gates.append(dict(population=pop,design=design,domain=k,state=status,n=len(rows),
                        families=len({x['family'] for x in rows}),denominator=len(T)))
            fields=['task','domain','basis','dose_policy','access','generator','regime','archive','unit','tier',
                    'dose','benchmark','metric','model'] + FIELDS
            if design!='C':fields+=['density','real_at_pass']
            for k in fields+['budget_within_cohort']:
                def value(x):
                    if k=='budget_within_cohort':
                        return ' / '.join([x['family'],x['benchmark'],x['cohort'],x['unit'],str(x['budget'] if design=='C'else x['starting'])])
                    return x[k] or 'unknown'
                miss=0
                for level,v in groups(T,value).items():
                    unknown=flag(level)
                    if unknown:miss+=len(v)
                    mods.append(dict(population=pop,design=design,moderator=k,level=level,denominator=len(T),unknown=int(unknown),incomplete_dose=sum(flag(x["dose_policy"]) for x in v),any_resource_open=sum(x["resource_open"] for x in v),unresolved_controls=sum(bool(x["unresolved"])for x in v),**outcome_count(v,design)))
                mflag.append(dict(population=pop,design=design,moderator=k,n=len(T),unknown=miss,other=len(T)-miss))
            if design=='A':
                P['sensitivity']={k:outcome_count([x for x in alts if member(x,pop) and x['scenario']==k],design)
                                  for k in sorted({x['scenario']for x in alts})}
                for k,ls in {
                    'dense':[x for x in T if x['density']=='both 2+'],
                    'sparse':[x for x in T if x['density']=='sparse'],
                    'support':[x for x in T if x['real_at_pass']=='yes'],
                    'unsupported':[x for x in T if x['real_at_pass']=='no'],
                    'without_class_IoU':[x for x in T if x['metric']!='class IoU'],
                    'without_SkyScenes':[x for x in T if not x['report_id'].startswith('RPT-S-feeb')],
                    'without_Nowruzi':[x for x in T if x['report_id']!='nowruzi2019'],
                    'both_omitted':[x for x in T if x['report_id']!='nowruzi2019' and not x['report_id'].startswith('RPT-S-feeb')],
                    'complete':[x for x in T if not x['missing']]
                }.items():P[k]=outcome_count(ls,'A')
                # Same minima, larger minima and shortfalls have different meanings.
                # The combined total answers only whether an earlier pass was observed.
                headline['no_reduction']=sum(headline[k] for k in ('same','larger','shortfall'))
                headline['sky_nowruzi']=headline['smaller']-P['both_omitted']['smaller']
                jf=[x for x in js if member(x,pop)]
                selected={k for x in jf if x['result']!='unassessed' for k in x['keys'].split('|')}
                P['joint']=dict(grids=len(jf),unassessed=sum(x['result']=='unassessed' for x in jf),
                    assessed_endpoints=sum(x['key'] in selected for x in T),
                    covered_smaller=sum(x['key']in selected and x['result']=='smaller' for x in T),
                    covered_grids=len({x['joint']for x in T if x['key']in selected and x['result']=='smaller'}),
                    **outcome_count([x for x in jf if x['result']!='unassessed'],'A'))
                small={x['key']for x in T if x['result']=='smaller'}
                P['stress']={}
                for scenario,ss in groups(stresses,'scenario').items():
                    vv=[z for z in ss if z['id']in small and z['stable_smaller']!='']
                    P['stress'][scenario]=dict(assessed=len(vv),stable=sum(x['stable_smaller']for x in vv),missing=len(small)-len(vv))
    for nm,rows in [('moderators',mods),('family_influence',influence),('control_bottlenecks',gates),('missingness',mflag)]:
        csvout(out,nm,rows)
    return stats


def finalize(cfg,out,L):
    A,B,C=(L[x] for x in 'ABC')
    observations=L['observations'];grids=L['grids'];jobs=L['joint']
    # Also retain an unassessed vector when a companion is unscored
    for c in L['candidates']:
        if c.get('result')=='unassessed' and c.get('joint'):
            jobs[c['joint']].append(grids[c['key']])
    # A missing or rejected planned companion must never shrink an intersection.
    expected=groups([x for x in observations if x['joint']],'joint')
    sizes={(x['report_id'],x['benchmark']):int(x['minimum_endpoints']) for x in read('data/joint_requirements.csv')}
    js=[]
    for jid,layers in jobs.items():
        required=groups(expected[jid],'key')
        if len(required)<2:continue
        start=layers[0][0]
        need=sizes.get((start['report_id'],start['benchmark']),len(required))
        from analysis.endpoints import bundle
        j=bundle(jid,list(required.values()),need,eligible=len(layers)==len(required))
        js.append(j)
        if j['result']!='unassessed' and (member(j,'comparable') or j['result']=='smaller' or jid.startswith('Karam')):
            L['perturb'](layers,'joint/'+jid)
    candidates=L['candidates']
    for t in read('data/residual_candidates.csv'):
        if t['report_id']=='RPT-S-eefa4be0c4418cf725e7' and t['key'].startswith('scan-'):continue
        candidates.append(dict(t,tier='excluded',family=L['reports'][t['report_id']]['selection_study_id']))
    sets=dict(A=A,B=B,C=C)
    from analysis.resource_audit import assign, audit
    coding=assign(out,sets,grids)
    stats=summarize(out,sets,L['alts'],js,L['stresses'])
    stats['resources']=coding
    from analysis import budgets, endpoints
    stats['r6']={}
    L['combined']=endpoints.publish(out,js,grids,A,stats['r6'])
    budgets.publish(out,grids,sets,stats['r6'])
    audit(out,stats,sets,js,L)
    activity=[]
    for row in read('data/report_screen.csv'):
        rid=row['report_id'];z=dict(row,family=L['reports'][rid]['selection_study_id'])
        z['scope']='See active_screen.csv, source_coverage.csv and provenance/r6/panels.csv for current assessment. '+z['scope']
        z['candidates']=sum(x['report_id']==rid for x in candidates)
        for k,v in sets.items():z[k]=sum(x['report_id']==rid for x in v)
        z['status']='contributes'if z['A']or z['C']else 'context'
        activity.append(z)
    def tally(rows):
        return dict(n=len(rows),families=len({x['family']for x in rows}),reports=len({x['report_id']for x in rows}))
    stats['flow']=dict(reports=len(activity),families=len({x['family']for x in activity}),arms=len(L['extracted']),
        groups=len(read('data/comparisons.csv')),cells=len(L['ids']),candidate=tally(candidates),
        excluded=tally([x for x in candidates if x['tier']=='excluded']),practical_only=tally([x for x in A if x['tier']=='practical_only']),
        contributes=tally([x for x in sets['A']+sets['C']]),context=sum(z['status']=='context'for z in activity))
    from analysis.screen import screen
    stats['search']=screen(out,L['reports'],sets)
    stats['release']=cfg['release']
    hist=read('data/E10_memberships.csv')
    old={x['outcome_id']:x for x in read('data/E10_reference.csv')}
    prior=read('data/E10_candidates.csv')
    cross={v['contrast_id']:v for v in read('data/crosswalk.csv')}
    now={v['key']:v for v in candidates}
    bs={v['key']:str(v['lower'])+'|'+str(v['upper']) for v in B}
    mapping=[];linked=set()
    def link(h,keys):
        for k in keys:
            cur=now.get(k,{})
            if not k and h:
                fallback=next((u for u in candidates if u['key'].startswith('old-') and u['report_id']==h['report_id']
                        and u['source_rows']=='|'.join(v for b in ['real_grid_arm_ids','assisted_grid_arm_ids']for v in h[b].split('|')if v)),None)
                if fallback:k=fallback['key'];cur=fallback
            if k:linked.add(k)
            entry=dict(old_contrast=h.get('contrast_id',''),old_tier=h.get('candidate_stratum','new'),
                       **old.get(h.get('outcome_id'),{}),new_key=k,new_tier=cur.get('tier','excluded'),new_bracket=bs.get(k,''))
            for f in ['real_grid','assisted_grid','anchor','anchor_budget','target','real_min','assisted_min','result']:
                entry['new_'+f]=cur.get(f,'')
            entry.update(reason=cur.get('reason') or cross[h['contrast_id']]['reason'],source=cur.get('source')or h.get('source_url',''),locator=cur.get('locator')or h.get('source_locator',''))
            entry['report_id']=cur.get('report_id',h.get('report_id',''))
            if not cur and k in grids:
                v=grids[k];entry.update(reason='Only one distinct real-label level across branches. Retain C only.',new_real_grid=curve(branch(v,'real')),new_assisted_grid=curve(branch(v,'assisted')))
            elif cur.get('report_id')=='Zhang2025GenSeg':
                entry['reason']='Expanded both arms using three-run means from the source workbook across the panel.'
            elif h.get('report_id','').startswith('RPT-66257'):
                entry['reason']=('VOC evaluation informed training policy selection. Sensitivity only.'
                    if k in {'lin-VOC-1000','lin-VOC-1100','lin-VOC-1110'} else
                    'Lin Table 4 component and inference recheck. '+entry['reason'])
            mapping.append(entry)
    for h in prior:link(h,cross[h['contrast_id']]['keys'].split('|'))
    for k in sorted(now.keys()-linked):link({},[k])
    mapping.sort(key=lambda m:(m['old_contrast'],m['new_key']))
    for pop in POPS:
        p=stats[pop]
        p['E10']={}
        for design in 'ABC':
            v=[t for t in hist if t['population']==pop and t['design']==design]
            p['E10'][design]=dict(n=len(v),families=len({q['study_family_id'] for q in v}),results=dict(Counter(q['result'] for q in v)))
    paired=defaultdict(list)
    for q in C:paired[q['assisted_id']].append(q)
    aliases={x['extracted_id']:x['canonical_id'] for x in read('data/aliases.csv')}
    cmap=[]
    for h in hist:
        if h['population']!='practical'or h['design']!='C':continue
        i=h['assisted_arm_id'];neighbors=paired[aliases.get(i,i)]
        cmap.append(dict(old=h['outcome_id'],report_id=h['report_id'],old_real=h['real_arm_id'],old_assisted=i,old_direction=h['result'],
                     new_keys=join(x['key']for x in neighbors),new_tiers=join(x['tier']for x in neighbors),
                     new_directions=join(x['result']for x in neighbors),status='linked' if neighbors else 'superseded or excluded, see source_decisions and audit'))
    stats['filter_scenario']=dict(A=count([x for x in L['filter_rows'] if x['design']=='A'],'A'),C=count([x for x in L['filter_rows'] if x['design']=='C'],'C'))
    for k,rows in dict(**sets,candidates=candidates,report_dispositions=activity,control_decisions=L['controls'],
            cells=L['cells'],target_sensitivity=L['alts'],target_intervals=L['ranges'],brackets=L['adj'],joint=js,
            filter_scenario=L['filter_rows'],reconciliation=mapping,C_reconciliation=cmap,stability=L['stresses'],
            shared_cells=[dict(id=k,uses=len(v),keys=join(v))for k,v in L['uses'].items() if len(v)>1]).items():
        csvout(out,k,rows)
    csvout(out,'duplicate_pairs',L['alias'],['key','duplicate_of','real_id','assisted_id'])
    for d,ls in sets.items():
        assert len({(x['key'],x.get('budget','')) for x in ls})==len(ls)
    assert len({x['key']for x in candidates})==len(candidates)
    assert set(now)<={l['new_key']for l in mapping}
    save(out,'witnesses.json',L['witness'])
    from analysis.publish import extend
    extend(out,stats,sets,js,L,obs=observations)
    save(out,'claims.json',stats)
    return stats
