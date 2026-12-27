"""Reconcile the retrospective screen with historical identifiers, prior to any display."""
from collections import Counter
from pathlib import Path
import json
from analysis.synthesis import read, csvout, ROOT, save

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def unique(rows, k):
    out = {x[k]: x for x in rows}
    require(len(out) == len(rows) and '' not in out, k + ' missing or duplicated')
    return out

def screen(out, reports, sets):
    raw = read('provenance/coverage/discovery.csv')
    initial = [x['report_id'] for x in raw if x['in_discovery']=='1' and x['date']!='2026-12-12']
    retro = [x['report_id'] for x in raw if x['record_type']=='retrospective link only']
    historical = unique(read('provenance/r6/candidate_decisions.csv'), 'report_id')
    links = read('provenance/r6/candidate_links.csv')
    update = [x['report_id'] for x in links if x['date']=='2026-12-12']
    require(len(update)==4 and set(initial+retro+update)==set(historical), 'candidate IDs')
    old = json.loads((ROOT/'provenance/r3/flow.json').read_bytes())
    require(Counter(x['decision'] for x in historical.values()) == old['updated_screening'], 'prior screen')
    require(len(initial)==1260 and len(set(initial))==1058 and len(retro)==15 and len(set(initial+retro))==1071, 'return bridge')
    targeted = unique(read('provenance/r8/screen.csv'), 'candidate')
    require(len(targeted)==12 and len({x['arxiv'] for x in targeted.values()})==12,'wrong worklist')
    additions = targeted.keys() - historical.keys()
    require(len(additions)==3 and len(historical)==1074,'repeated discovery')
    leads = unique(read('provenance/r8/leads.csv'),'report_id')
    require(leads.keys()==additions and all(leads[k]['record_id']==targeted[k]['records'] for k in additions), 'new lead aliases')
    change = Counter(x['prior'] for x in targeted.values())
    require(change=={'new':3,'title_abstract_excluded':8,'full_text_excluded':1}, 'transfers')
    active = []
    contributors={x['report_id'] for d in ('A','C') for x in sets[d]}
    for key in sorted(historical.keys() | additions):
        y=historical.get(key,{})
        before=y.get('decision','new')
        x=targeted.get(key)
        if x:
            require(x['prior']==before and x['source'] and x['locator'] and x['reason'], 'untraced '+key)
            decision=x['decision']
            require(decision in ('included','full_text_excluded','report_not_retrieved'), 'status')
            rid=x['retained']
            family=x['family']
            prep=('extracted' if rid in contributors else 'descriptive_only') if rid else ''
            reason,category,source,location=x['reason'],x['category'],x['source'],x['locator']
        else:
            decision=y['decision']
            rid,family,prep=y['retained_report'],y['family'],y['preparation_status']
            reason=y['new_reason'] or y['historical_reason']
            category=y['full_text_category']
            source=y['new_source'] or y['historical_decision_source'] or y['url']
            location='provenance/r6/candidate_decisions.csv'
        require(bool(category)==(decision=='full_text_excluded'), 'exclusion reason '+key)
        require(bool(rid)==(decision=='included' and prep!='duplicate_version'), 'retention '+key)
        if rid:
            require(reports[rid]['selection_study_id']==family,'family '+key)
        active.append(dict(candidate=key,prior=before,decision=decision,revision='R8' if x else 'retained',
            report_id=rid,family=family,preparation=prep,category=category,reason=reason,source=source,
            locator=location,canonical=y.get('canonical_link',''),contributes=int(rid in contributors)))
    retained=unique([x for x in active if x['report_id']],'report_id')
    require(retained.keys()==reports.keys() and contributors<=reports.keys(), 'orphan report')
    status=Counter(x['decision'] for x in active)
    prep=Counter(x['preparation'] for x in active if x['preparation'])
    reasons=Counter(x['category'] for x in active if x['category'])
    sought=len(active)-status['duplicate_version']-status['title_abstract_excluded']
    assessed=sought-status['report_not_retrieved']
    require(assessed==status['included']+sum(reasons.values()), 'assessment')
    require(status['included']==sum(prep.values())==len(retained)+prep['duplicate_version'],'version counts')
    family={x['family'] for x in retained.values()}
    new={x['retained'] for x in targeted.values() if x['retained']}
    subset=[x for x in sets['C'] if x['report_id'] in new]
    coded=unique(read('provenance/r8/controls.csv'),'key')
    require(len(coded)==len(subset) and coded.keys()=={x['key'] for x in subset}, 'panel list')
    for x in subset:
        row=coded[x['key']]
        require((row['C'],row['direction'])==(x['tier'],x['result']), 'tier or sign '+x['key'])
        require(all(row[k]==x[k] for k in ('report_id','family') if k in row), 'report '+x['key'])
        require(all(row[k]==str(x[k]) for k in ('real_id','assisted_id','unit','metric','budget')), 'identity '+x['key'])
    denied={x['candidate'] for x in active if x['revision']=='R8' and not x['report_id']}
    require(not denied & set(reports), 'excluded R8 candidate leaked')
    require({x['report_id'] for x in subset}==new & contributors,'unaccounted addition')
    csvout(out,'active_screen',active)
    bridge=dict(initial=len(initial),initial_ids=len(set(initial)),repeats=len(initial)-len(set(initial)),
        retro=len(retro),retro_added=len(set(retro)-set(initial)),update_hits=old['updated_discovery_records']-len(initial),
        update_added=len(historical)-len(set(initial+retro)),prior_candidates=len(historical),
        new_candidates=len(additions),reopened=len(targeted)-len(additions),sought=sought,
        new_reports=len(new),new_contributors=len(new & contributors),new_C=len(subset),
        new_comparable_C=sum(x['tier'] in ('strict','qualified') for x in subset))
    result=dict(old,updated_candidates=len(active),updated_screening=dict(status),full_text_assessed=assessed,
        full_text_primary_exclusion_crosswalk=dict(reasons),preparation=dict(prep),reports=len(reports),
        families=len(family),bridge=bridge,screen_date='2026-12-27')
    # The historical discovery count continues to refer only to the logged searches.
    save(out,'flow_r8.json',result)
    return result
