"""Bind official locators, selection gates, resource channels and publication claims."""
from decimal import Decimal as D
from analysis.synthesis import read, csvout, member, count, join, groups
from collections import Counter

def bind(rows,ledger,locations):
    indexed={(v['key'],D(v['budget']),v['arm']):v for v in ledger}
    assert len(indexed)==len(ledger)
    sources={x['source_id']:x for x in locations}
    for x in rows:
        urls=[];locs=[];official=[];required=0
        for side in ('real','assisted'):
            if not x[side+'_id']: continue
            v=indexed.pop((x['key'],D(x['budget']),side))
            assert (v['cell_id'],v['value'],v['report_id'],v['family'])==(x[side+'_id'],x[side],x['report_id'],x['family'])
            s=sources[v['source_id']]
            assert s['report_id']==x['report_id'] and s['url']==v['url'].split('#')[0]
            if not x[side]:
                assert not int(v['official'])
                continue
            required+=1
            if int(v['official']) and v['url'] and v['locator']:
                assert v['availability']=='archival'
                urls.append(v['url']);locs.append(v['locator'])
                official.append(v['cell_id'])
        if required and len(official)==required:
            # A separate crosswalk establishes all migrated extractions.
            if x['archive']!='archival':raise ValueError(('Missing official crosswalk',x['key']))
            x.update(official=join(urls),official_locator=join(locs))
        elif required:
            if x['archive']=='archival':x['archive']='unresolved'
            x.update(official='',official_locator='')
        else:
            x['official']=x['official_locator']=''
    if indexed:raise ValueError('Orphan source links')

def sensitivities(out,sets,stats):
    a=[x for x in sets['C'] if member(x,'comparable')]
    panel=read('provenance/r6/panels.csv')
    from analysis.history import publish_history
    ids=publish_history(out,panel)['R8']
    legacy={x['report_id'] for x in read('provenance/r3/panels.csv') if x['coverage']=='partial'}
    deng={'RPT-S-4a39ab81230cefac01b0'}
    all_s=[];pairs=[]
    overlap={v['key'] for v in read('provenance/r6/P242_overlap.csv')}
    assert len(overlap)==15
    for name,drop in [('all_partial',ids),('no_deng',deng),('historic_partial',legacy),('no_overlap',set()),('no_overlap_practical',set())]:
        a=sets['C'] if name=='no_overlap_practical' else [x for x in sets['C'] if member(x,'comparable')]
        def omit(x):
            return x['key'] in overlap if name.startswith('no_overlap') else x['report_id'] in drop
        keep=[x for x in a if not omit(x)]
        removed=[x for x in a if omit(x)]
        for state,part in [('keep',keep),('drop',removed)]:
            key=name+'_'+state
            r=count(part,'C')
            stats[key]=r
            all_s.append(dict(scenario=key,**r,report_ids=join(sorted({x['report_id'] for x in part}))))
            pairs.extend(dict(scenario=key,key=x['key'],budget=x['budget'],report_id=x['report_id'],result=x['result']) for x in part)
        assert len(removed)+len(keep)==len(a)
    csvout(out,'coverage_scenarios',all_s);csvout(out,'coverage_members',pairs)

def validate_links(links,sets):
    uid=lambda d,x:(d,x['key'],str(x.get('budget','')))
    actual={uid(v['design'],v):v for v in links}
    assert len(actual)==len(links)
    for d,ls in sets.items():
        for v in ls:
            x=actual.pop(uid(d,v))
            if not (x['outcome']==v['result'] and x['archive']==v['archive'] and x['series']==v.get('keys',v['key'])
                and x['source'] and x['locator'] and x['report_id']==v['report_id'] and x['family']==v['family']
                and x['target_cell']==v.get('anchor',v.get('targets',''))):
                raise ValueError(('Broken claim link',uid(d,v)))
    if actual:raise ValueError('Orphan outcome links')

