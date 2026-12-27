"""Endpoint provenance, compatible bundles and common tested support."""
from collections import defaultdict, Counter
from decimal import Decimal as D
from analysis.synthesis import common, join, groups, csvout, member, count

def locate(observations, evidence):
    """Keep the edition used for extraction. Apply alternative official locations separately."""
    by_id = {}
    for e in evidence:
        key = e['key'], D(e['budget'])
        if key in by_id and e != by_id[key]:
            raise ValueError(('conflicting source records', key))
        by_id[key] = e
    used = set()
    for x in observations:
        k = x['key'], D(x['budget'])
        x['extraction'] = x['archive']
        x['official'] = x['official_locator'] = ''
        if x['archive']=='archival':
            if not x['url'] or not x['locator']:
                x['archive']='unresolved'
            else:
                x['official'], x['official_locator'] = x['url'], x['locator']
        if k not in by_id:
            continue
        e=by_id[k]
        used.add(k)
        for f in ('report_id','model','split','real_id','assisted_id'):
            if x[f]!=e[f]: raise ValueError((k,f))
        for side in ('real','assisted'):
            if D(e[side+'_selected'])!=D(x[side]): raise ValueError((k,side))
        if e['matched']=='yes' and e['official_url'] and e['official_locator'] and all(
                D(e[b+'_ecva'])==D(x[b]) for b in ('real','assisted')):
            x['archive']='archival'
            x['official']=join([x['official'],e['official_url']])
            x['official_locator']=join([x['official_locator'],e['official_locator']])
    if used!=by_id.keys():raise ValueError('Unlinked official records')

def provenance(rows):
    arch={x['archive'] for x in rows}
    return dict(archive=next(iter(arch)) if len(arch)==1 else 'mixed',
                extraction=join(sorted({x.get('extraction',x['archive']) for x in rows})),
                official=join(x.get('official') for x in rows),
                official_locator=join(x.get('official_locator') for x in rows))

def coalesce(layers):
    cells={}
    for layer in layers:
        for x in layer:
            k=(x['key'],D(x['budget']))
            if k in cells and cells[k]!=x:raise ValueError(('Duplicate disagreement',k))
            cells[k]=x
    rows=[cells[k] for k in sorted(cells)]
    for f in 'report_id family task benchmark split model variant regime unit'.split():
        if len({x[f] for x in rows})!=1:raise ValueError(('Incompatible arms',f))
    cohorts={x['cohort'] for x in rows}
    exceptions=[{'synsur2026-bsdata-yolov26-ap50','synsur2026-bsdata-yolov26-ap'},
        {'quattrocchi2023-ppe-nohelmet-map','quattrocchi2023-ppe-novest-map','quattrocchi2023-ppe-all-map'}]
    if len(cohorts)>1 and cohorts not in exceptions:raise ValueError(('Unlinked cohorts',cohorts))
    return rows

def simultaneous(rows,required,eligible=True):
    layers=groups(rows,'key')
    refs={k:max((x for x in g if x['real_id']),key=lambda x:D(x['budget']),default=None) for k,g in layers.items()}
    valid=eligible and len(layers)>=required and all(t and t['real'] for t in refs.values())
    if valid and len({D(t['budget']) for t in refs.values()})!=1:raise ValueError('Unmatched real denominator')
    z=dict(targets=join(t['real_id']+'='+(t['real'] or '?') for t in refs.values() if t))
    missing=[]
    for side in ('real','assisted'):
        support=[];passed=[]
        for n,g in sorted(groups([x for x in rows if x[side+'_id']],lambda x:D(x['budget'])).items()):
            if len(g)<required or len(g)!=len(layers) or not all(x[side] for x in g):
                missing.append(side+'@'+str(n))
                continue
            support.append(n)
            if valid and all((D(x[side])-D(refs[x['key']]['real']))*(1 if x['orientation']=='higher' else -1)>=0 for x in g):
                passed.append(n)
        z[side+'_support']=join(support)
        z[side+'_passing']=join(passed)
        z[side+'_min']=min(passed,default='')
    r,s=z['real_min'],z['assisted_min']
    z['missing_coordinates']=join(missing)
    z['result']=('unassessed' if missing or not r or not valid else 'shortfall' if not s else
                 'smaller' if s<r else 'larger' if s>r else 'same')
    if z['result']=='unassessed':z.update(real_min='',assisted_min='')
    return z

def bundle(jid,layers,need=None,eligible=True):
    rows=coalesce(layers)
    keys=join(x['key'] for x in rows)
    n=len(set(x['key'] for x in rows))
    need=need or n
    z=common(rows)
    for f in ('classes','orientation','cohort','scale','generator','domain'):
        z[f]=join(sorted({x[f] for x in rows}))
    z.update(key=jid,joint=jid,keys=keys,endpoints=n,required=need,
        metric=join(x['metric']+' '+x['classes'] for x in rows),**provenance(rows),
        **simultaneous(rows,need,eligible))
    if z['result']=='unassessed':
        z['archive']='unassessed'
        z['reason']='Required companion unavailable. '+z['reason']
    return z

def combined(js,grids):
    out=[];merge=defaultdict(list)
    for j in js:
        if j['report_id']=='nowruzi2019':
            merge[j['key'].rsplit('-',1)[0]+'-both'].append(j)
        else:out.append(j)
    for name,pair in sorted(merge.items()):
        layers=[grids[k] for item in pair for k in item['keys'].split('|')]
        if len(pair)!=2 or {(g[0]['classes'],g[0]['metric']) for g in layers}!={
              (c,'Threshold-averaged '+m) for c in ('person','car') for m in ('precision','recall')}:
            raise ValueError('Missing class or metric '+name)
        out.append(bundle(name,layers,4))
    return out

def support(r,s,n,missing):
    return dict(identical=int(not missing and r==s and len(r)>=2),
      lower=int(any(b<n for b in s)),at=int(n in s),above=int(any(b>n for b in s)),
      no_at_or_above=int(not any(b>=n for b in s)))

def publish(out,js,grids,A,stats):
    index={x['key']:x for x in A}
    details=[];summary=[];rules=[];changes=[]
    both=combined(js,grids)
    for scheme,items in [('original',js),('combined',both)]:
        assert {k for x in js for k in x['keys'].split('|')}=={k for x in items for k in x['keys'].split('|')}
        for j in sorted(items,key=lambda x:x['key']):
            ids=j['keys'].split('|')
            d=dict(grouping=scheme,bundle=j['key'],family=j['family'],tier=j['tier'])
            for k in ids:
                gg=grids[k]
                ref=max((x for x in gg if x['real_id']),key=lambda x:D(x['budget']),default={})
                for x in sorted(gg,key=lambda x:D(x['budget'])):
                    details.append(dict(**d,target_id=ref.get('real_id',''),target=ref.get('real',''),
                        **{f:x[f] for f in 'report_id key benchmark split cohort variant model regime metric classes orientation unit budget real_id real assisted_id assisted extraction archive url locator official official_locator'.split()}))
            sets=[{D(s) for s in j[f+'_support'].split('|') if s} for f in ('real','assisted')]
            flags=support(*sets,j['real_min'],j['missing_coordinates']) if j['real_min'] else {}
            hits=[k for k in ids if index.get(k,{}).get('result')=='smaller']
            summary.append(dict(**d,**{k:j[k] for k in ('report_id','keys','endpoints','required','result','archive','extraction','real_support','assisted_support','real_min','assisted_min','real_passing','assisted_passing','missing_coordinates')},
                any_smaller=int(bool(hits)),smaller_keys=join(hits),**flags))
            if scheme=='combined':
                for k in ids:changes.append(dict(key=k,original=grids[k][0]['joint'],combined=j['key'],combined_result=j['result']))
        comparable=[x for x in summary if x['grouping']==scheme and member(x,'comparable')]
        assessed=[x for x in comparable if x['result']!='unassessed']
        for f,g in sorted(groups(comparable,'family').items()):
            rules.append(dict(grouping=scheme,family=f,bundles=len(g),unassessed=sum(x['result']=='unassessed' for x in g),
                rule=('precision and recall across both classes' if scheme=='combined' else 'precision and recall per class') if g[0]['report_id']=='nowruzi2019' else 'all specified endpoints within each linked policy',keys=join(x['bundle'] for x in g)))
        for suffix,pred in [('all',lambda x:True),('any',lambda x:x['any_smaller']),('equal',lambda x:x['identical']),
              ('official',lambda x:x['archive']=='archival'),('gap',lambda x:x['no_at_or_above'] and x['result']=='shortfall')]:
            stats[scheme+'_'+suffix]=count([x for x in assessed if pred(x)],'A')
    csvout(out,'bundle_endpoints',details)
    csvout(out,'bundle_outcomes',summary)
    csvout(out,'bundle_support',[{k:v for k,v in x.items() if k not in ('smaller_keys','keys')} for x in summary])
    csvout(out,'joint_changes',changes)
    csvout(out,'grouping_rules',rules)
    return both


def other_editions(observations, updates):
    index={(x['key'],D(x['budget'])):x for x in observations}
    seen=set()
    for e in updates:
        k=e['key'],D(e['budget'])
        if k in seen:raise ValueError(('Repeated edition decision', k))
        seen.add(k)
        x=index[k]
        for f in ('report_id','real_id','assisted_id'):
            if x[f]!=e[f]:raise ValueError((k,f))
        for f in ('real','assisted'):
            if D(x[f])!=D(e[f]):raise ValueError((k,f))
        if e['availability']=='archival' and e['official_url'] and e['official_locator']:
            x.update(archive='archival',official=e['official_url'],official_locator=e['official_locator'])
