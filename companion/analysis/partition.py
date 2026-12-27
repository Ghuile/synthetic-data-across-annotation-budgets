"""Audit follow-up. Partition every qualified series by its original linkage."""
from analysis.synthesis import member, csvout, groups, join
from collections import Counter
from decimal import Decimal as D
def audit_paths(out,A,J,stats):
    by_key={k:j for j in J for k in j['keys'].split('|')}
    series={x['key']:x for x in A if member(x,'comparable')}
    ledger=[]
    for k,x in sorted(series.items()):
        j=by_key.get(k)
        if j is None:
            status='singleton' if x['joint'] else 'no_requirement'
        elif not member(j,'comparable'):status='practical_bundle'
        else:status='unassessed' if j['result']=='unassessed' else 'assessed'
        ledger.append(dict(key=k,report_id=x['report_id'],family=x['family'],endpoint=x['metric'],
                         result=x['result'],original=x['joint'],status=status,bundle_result=j['result'] if j else ''))
    csvout(out,'joint_partition',ledger)
    stats['partition']=dict(Counter(v['status'] for v in ledger))
    alternatives=[]
    specs=[]
    for name in ('off','50','20','10'):
        stem='fang-coco-yolox-filter-'+name
        specs.append((stem,[series[stem+'-'+part] for part in ('map','ap50')],'mAP and AP50','Fang Table 3 p. 1261'))
    mpad = ['MPAD-COCO-synthesis-nAP'+part for part in ('50','75')]
    if all(k in series for k in mpad):
        specs.append(('MPAD-COCO',[series[k] for k in mpad],'AP50 and AP75','Nguyen Vu Table 2'))
    for stem,group,scope,source in specs:
        for f in ('report_id','benchmark','model','split','cohort','variant','unit','regime'):
            assert len({x[f] for x in group})==1
        def passing(x,arm):
            g=[v.split('=') for v in x[arm+'_grid'].split('|')]
            assert x['orientation']=='higher' and all(v for b,v in g)
            return {D(b)for b,v in g if D(v)>=D(x['target'])}
        r,s=[min(set.intersection(*(passing(x,side)for x in group)),default=None) for side in ('real','assisted')]
        assert r
        alternatives.append(dict(policy=stem,keys=join(x['key']for x in group),target_cells=join(x['anchor'] for x in group),
            real_min=r,assisted_min=s or '',result='shortfall' if not s else 'smaller' if s<r else 'same' if s==r else 'larger',
            scope='retrospective '+scope,source=source))
    csvout(out,'two_metric_cases',alternatives)
    size=[]
    candidates={x['key']:x for x in A}
    for j in J:
        if j['report_id']!='fang2024' or not member(j,'comparable'):continue
        k=j['key']
        extra=[candidates[k+'-'+s] for s in ('small','medium','large')]
        assert all((v['variant'],v['cohort'],v['model'])==(j['variant'],j['cohort'],j['model']) for v in extra)
        if j['result']=='unassessed' or any(x['key'] not in series for x in extra):
            size.append(dict(bundle=k,keys=j['keys']+'|'+join(v['key'] for v in extra),original=j['result'],
                six_endpoint='unassessed',real_min='',assisted_min=''))
            continue
        fields={}
        for side in ('real','assisted'):
            original={D(z) for z in j[side+'_passing'].split('|') if z}
            fields[side+'_min']=min(original.intersection(*(passing(x,side) for x in extra)),default=None)
        r0,s0=fields.values()
        outcome='unassessed' if j['result']=='unassessed' else 'shortfall' if not s0 else 'smaller' if s0<r0 else 'same' if r0==s0 else 'larger'
        size.append(dict(bundle=k,keys=j['keys']+'|'+join(v['key'] for v in extra),original=j['result'],
            six_endpoint=outcome,real_min=r0 if outcome!='unassessed' else '',assisted_min=s0 or ''))
    assert Counter(z['six_endpoint'] for z in size)=={'shortfall':6,'unassessed':1}
    csvout(out,'fang_size_requirements',size)
    stats['fang_pair']=dict(Counter(x['result'] for x in alternatives if x['policy'].startswith('fang')))

