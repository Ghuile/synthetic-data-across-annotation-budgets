"""Control and source scenarios, evaluated as set operations on canonical records."""
from collections import defaultdict, Counter
from decimal import Decimal as D
from analysis.endpoints import simultaneous
from analysis.synthesis import read, groups, join, csvout, member, tier
from analysis.r8_core import trajectory, pair_result

LIN='RPT-66257fc7e933f22bd951'
MPAD='RPT-S-134267e137ced775126a'


def pair(x):
    return x['real_id'], x['assisted_id']


def distinct(rows):
    known = {}
    for x in rows:
        p = pair(x)
        if p in known:
            if x['result']!=known[p]['result'] or x['tier']!=known[p]['tier']:
                raise ValueError('Inconsistent duplicate pair')
        else:
            known[p] = x
    return list(known.values())


def merge(groups_by_name, names):
    return set().union(*(groups_by_name[k] for k in names))


VOC = frozenset({'lin-VOC-1000','lin-VOC-1100','lin-VOC-1110'})
LVIS = frozenset(f'XPaste-{backbone}-Copy-Paste-{group}'
                 for backbone in ('1','2') for group in ('all','rare'))


def excluded_grids():
    """Archived measurements, kept out of the primary populations by V-A4 and V-A5."""
    from analysis.synthesis import check_grid
    grids = groups(read('provenance/r8/excluded_grid.csv'),'key')
    assert VOC.issubset(grids)
    for k,g in grids.items():
        g.sort(key=lambda x:D(x['budget']))
        check_grid(g)
        if k in VOC:
            assert g[0]['report_id']==LIN and tier(g)=='qualified' and len(g)>1
        else:
            assert g[0]['report_id']=='R8-TMI' and tier(g)=='practical_only' and len(g)==1
    return dict(grids)


def prior_rows():
    """Recalculate the retired R7 Lin series and pairs for historical comparisons."""
    from analysis.synthesis import common
    from analysis.resource_audit import CHANNELS,FIELDS,flag
    rules=[x for x in read('data/resource_rules.csv') if x['report_id']==LIN]
    assert all(x['key'] not in VOC for x in rules)
    wildcard,=[x for x in rules if x['key']=='*']
    states={f:wildcard[field] for f,field in zip(FIELDS,CHANNELS,strict=True)}
    states['resource_open']=str(int(any(flag(v) for v in states.values())))
    out={'A':[],'C':[]}
    for k,g in excluded_grids().items():
        if k not in VOC:
            continue
        # The archived series were taken from the proceedings version.
        assert all(x['archive']=='archival' and x['url'] and x['locator'] for x in g)
        g=[dict(x,official=x['url'],official_locator=x['locator']) for x in g]
        z=trajectory(g)
        assert not z.get('B')
        out['A'].append(dict(common(g),design='A',**states,**{f:str(z[f]) for f in
            'target anchor real_min assisted_min real_id assisted_id result uniform identical saving_pct'.split()}))
        for x in g:
            assert x['real'] and x['assisted']
            out['C'].append(dict(common([x]),design='C',real_id=x['real_id'],
                assisted_id=x['assisted_id'],budget=x['budget'],real_score=x['real'],
                assisted_score=x['assisted'],delta=str(D(x['assisted'])-D(x['real'])),
                result=pair_result(x),**states))
    return out


def prepare(grids, primary, filtered, historical=False):
    from analysis.synthesis import check_grid
    additions = groups(read('provenance/r8/conditional_grid.csv'),'key')
    if not historical:
        retired=excluded_grids()
        assert not retired.keys() & additions.keys()
        additions.update(retired)
    aliases = read('provenance/r8/alias_cells.csv')
    assert not grids.keys() & additions.keys() and filtered not in primary
    additions[filtered] = [dict(x,evaluation='matched') for x in grids[filtered]]
    all_grids={**grids,**additions}
    conditional = set()
    changes = {}
    scored = {x['assisted_id'] for g in grids.values() for x in g if x['assisted']}
    refs={D(x['budget']):x for x in all_grids['lin-VOC-1110']}
    controls={x['real_id']:x for g in grids.values() for x in g if x['report_id']=='R8-TMI'}
    for key,grid in additions.items():
        grid.sort(key=lambda x:D(x['budget']))
        check_grid(grid)
        is_tmi=grid[0]['report_id']=='R8-TMI'
        assert tier(grid)==('practical_only' if is_tmi else 'qualified')
        for row in grid:
            if key!=filtered:
                link = controls[row['real_id']] if is_tmi else refs[D(row['budget'])]
                assert all(link[f]==row[f] for f in ('real_id','real','unit','split','orientation',
                                                      'scale','model','budget','metric','classes','report_id'))
                if row['assisted_id'] in scored | conditional:
                    raise ValueError('Repeated conditional run')
                conditional.add(row['assisted_id'])
    for x in aliases:
        assert x['canonical_id'] in scored | conditional
    for e in read('provenance/r8/rein_alternatives.csv'):
        orig = [x for x in grids[e['key']] if D(x['budget'])==D(e['budget'])]
        assert len(orig)==1 and orig[0]['assisted_id']==e['cell_id'] and orig[0]['assisted']==e['main']
        assert e['cell_id'] not in changes
        changes[e['cell_id']] = e['alternative']
    substitute = {k:[dict(x,assisted=changes.get(x['assisted_id'],x['assisted'])) for x in g]
                  for k,g in grids.items() if any(x['assisted_id'] in changes for x in g)}
    return additions,substitute


def policy(out, grids, trajectories, a,b,c,j, filtered, report, historical=False):
    from analysis.robustness import SKY
    extra,substitute = prepare(grids, trajectories, filtered, historical)
    by_report = groups([g[0] for g in grids.values()],'report_id')
    def keys(report_id):
        return {x['key'] for x in by_report[report_id]}
    mpad = keys(MPAD)
    lin = keys(LIN) & trajectories.keys()
    aero = {k for k in grids if k.startswith('R7-P037-T7-')}
    sky, now = keys(SKY),keys('nowruzi2019')
    seven = {k for k in extra if '-T6-' in k}
    glide = {k for k in extra if '-T9-' in k}
    six = seven-{'r8-lin-VOC-T6-Random'}
    flags = [] if historical else read('provenance/r8/sensitivity_flags.csv')
    new = {x['key'] for x in flags}
    assert len(new)==len(flags)
    risks = defaultdict(set)
    new_rows = {x['key']:x for x in c if x['key'] in new}
    assert len(new_rows)==len(new)==sum(x['key'] in new for x in c)
    for flag in flags:
        k = flag['key']
        assert pair(flag)==pair(new_rows[k]) and len(grids[k])==1 and k not in trajectories
        for reason in filter(None,flag['sensitivity'].split('|')):
            risks[reason].add(k)
    # Only operational membership is read from the risk ledger. Its historical
    # direction and tier columns are never used to populate a result.
    scenarios=[]
    def case(name, omit=(), add=(), change=None, restriction='all'):
        active = change or {}
        assert not set(omit) & (set(add)|set(active)) and not set(add)&set(active)
        scenarios.append((name,set(omit),set(add),active,restriction))
    case('primary')
    if not historical:
        tmi={k for k,v in extra.items() if v[0]['report_id']=='R8-TMI'}
        assert VOC <= extra.keys() and LVIS <= grids.keys() and tmi
        assert not new & (VOC | LVIS | tmi)
        case('lin_original',add=VOC)
        case('add_tmi_ablation_backbone',add=tmi)
        case('omit_lvis_copy_paste',omit=LVIS)
        case('preapproval',omit=LVIS,add=VOC|tmi)
        for suffix,add in [('6',six),('7',seven),('8',seven|glide)]:
            case('lin_original'+suffix,add=VOC|add)
    for name,omit in [('mpad',mpad),('lin',lin),('mpad_lin',mpad|lin),
                      ('mpad_set1',{k for k in mpad if 'Set-1' in k}),('aero_t7',aero),
                      ('sky',sky),('nowruzi',now),('sky_nowruzi',sky|now),
                      ('sky_mpad_lin',sky|mpad|lin),('sky_nowruzi_mpad_lin',sky|now|mpad|lin),
                      ('mpad_lin_aero',mpad|lin|aero)]:
        case('omit_'+name,omit)
    for name,add in [('lin6',six),('lin7',seven),('lin8',seven|glide),('lin_glide',glide),
                     ('lin_filter',{filtered})]:
        case(name,add=add)
    case('lin7_no_mpad',mpad,seven)
    case('lin8_no_mpad',mpad,seven|glide)
    case('rein_appendix',change=substitute)
    for restriction in ['archival','access','exposure','access_exposure']:
        case(restriction,restriction=restriction)
        case(restriction+'_no_sky',sky,restriction=restriction)
        case(restriction+'_no_sky_mpad_lin',sky|mpad|lin,restriction=restriction)
    if new:
        case('omit_additions',new)
        case('additions_only',grids.keys()-new)
        for rid in sorted({x['report_id'] for x in flags}):
            case('omit_'+rid.split('-',1)[1].lower(),new & keys(rid))
        for name,v in sorted(risks.items()):
            case('omit_'+name,v)
        for name,reasons in [('stopping_sweep',['ghiasi_lvis_stopping','mosaic_lvis_sweep']),
                             ('selection',['ghiasi_lvis_stopping','mosaic_lvis_sweep','tmi_vrain']),
                             ('uncertain_links',['insmix_historical','tmi_checkpoint','duration_unclear']),
                             ('flagged',sorted(risks))]:
            drop=merge(risks,reasons)
            case('omit_'+name,drop)
            case('omit_'+name+'_mpad_lin_aero',drop|mpad|lin|aero)
    ids = {x['key']:x for x in a}
    exposure = {k:all(x['exposure']=='matched' for x in g) for k,g in {**grids,**extra}.items()}
    decision = {(x['key'],D(x['budget'])):x for x in read(out/'control_decisions.csv')}
    changes,details,summary=[],[],[]
    relevant = mpad | lin | aero | extra.keys() | substitute.keys() | new | (LVIS & grids.keys())
    for name,omit,add,updated,test in scenarios:
        selection = {k:extra[k] for k in add}
        edited = {**selection,**updated}
        scope = {**grids,**extra,**updated}
        # Single-budget TMI alternatives affect only C.
        series = {k:trajectory(g) for k,g in edited.items() if len(g)>1}
        retained = (trajectories.keys()-omit)|(add & series.keys())
        rows = {}
        for k in sorted(retained):
            if k in edited:
                g = scope[k]
                z = series[k]
                rows[k] = dict(z,key=k,family=g[0]['family'],report_id=g[0]['report_id'],
                    tier=tier(g),archive=ids[k]['archive'] if k in ids else g[0]['archive'],
                    access=join(x['access'] for x in g))
            else:
                rows[k] = ids[k] | {'uniform':trajectories[k]['uniform'],'B':trajectories[k].get('B','')}
        for k in sorted(relevant | (omit if name!='additions_only' else set())):
            op = ('exclude' if k in omit else 'add' if k in add else 'substitute' if k in updated
                  else 'inactive' if k in extra else 'retain')
            g = scope[k]
            changes.append(dict(scenario=name,key=k,operation=op,restriction=test,report_id=g[0]['report_id'],
                family=g[0]['family'],real_ids='|'.join(x['real_id'] for x in g),
                assisted_ids='|'.join(x['assisted_id'] for x in g)))
            if k in edited or (name=='primary' and k in trajectories):
                z = series.get(k,trajectories.get(k,{}))
                details.append(dict(scenario=name,key=k,report_id=g[0]['report_id'],family=g[0]['family'],
                    A=z.get('result',''), **{f:z.get(f,'') for f in
                    'target real_min assisted_min saving_pct lower upper linear log B uniform'.split()},
                    C='|'.join(pair_result(x) for x in g if x['assisted'] and x['real']),
                    source=g[0]['url'],locator=join(x['locator'] for x in g)))
        cc = [x for x in c if x['key'] not in omit and x['key'] not in updated]
        for k in sorted(edited):
            for x in scope[k]:
                if x['real'] and x['assisted'] and tier([x])!='excluded':
                    cc.append(dict(x,tier=tier([x]),result=pair_result(x)))
        cc = distinct(cc)
        def accept(x,local=False):
            if test=='all':
                return True
            if test=='archival':
                return x['archive']=='archival'
            match = (decision[x['key'],D(x['budget'])]['exposure']=='matched'
                     if local else exposure[x['key']])
            return (('access' not in test or x['access']=='matched')
                    and ('exposure' not in test or match))
        aa = [v for v in rows.values() if accept(v)]
        cc = [x for x in cc if accept(x,True)]
        jj = []
        for q in j:
            members = q['keys'].split('|')
            if omit.intersection(members):
                continue
            if test!='all' and any(k not in rows or not accept(rows[k]) for k in members):
                continue
            if updated.keys() & set(members):
                outcome=simultaneous([x for k in members for x in scope[k]],int(q['required']))
                q=dict(q,result=outcome['result'])
            jj.append(q)
        for pop in ('practical','comparable','practical_only'):
            av = [x for x in aa if member(x,pop)]
            bv = [x for x in av if x.get('B')]
            cv = [x for x in cc if member(x,pop)]
            uniform = [x for x in av if x['uniform']]
            def nf(rows):
                return len({x['family'] for x in rows})
            vals={}
            for label,data,field,labels in [('A',av,'result',['smaller','same','larger','shortfall']),
                                ('B',bv,'B',['below','equal','above']),('C',cv,'result',['gain','decline','tie']),
                                ('uniform',uniform,'result',['smaller','same'])]:
                freq = Counter(x[field] for x in data)
                assert sum(freq[s] for s in labels)==len(data)
                vals[label]=len(data)
                vals[label+'_families']=nf(data)
                vals.update({label+'_'+s:freq[s] for s in labels})
            vals.update(A_earlier_families=nf([x for x in av if x['result']=='smaller']),
                A_earlier_access_unknown=sum(x['result']=='smaller' and 'unresolved' in x['access'] for x in av),
                uniform_matched_exposure=sum(exposure[x['key']] for x in uniform),
                uniform_matched_access=sum(x['access']=='matched' for x in uniform))
            for group in ['original','combined']:
                subset=[x for x in jj if x['grouping']==group and member(x,pop)]
                assessed=[x for x in subset if x['result']!='unassessed']
                vals[group+'_assessed']=len(assessed)
                vals[group+'_families']=nf(assessed)
                vals[group+'_unassessed']=len(subset)-len(assessed)
                for label in ['smaller','same','larger','shortfall']:
                    vals[group+'_'+label]=sum(x['result']==label for x in assessed)
            summary.append(dict(scenario=name,population=pop,restriction=test,**vals))
            # All policy counts remain in the typed table. Publish manuscript selectors
            # for each headline, including the practical-only incremental contribution.
            fields = ['A','A_smaller','A_same','uniform','uniform_smaller','uniform_same','B','B_below',
                      'C','C_gain','C_decline','C_tie','original_assessed','original_smaller',
                      'combined_assessed','combined_smaller']
            if name=='primary' or name=='additions_only':
                fields = vals
            report.add('policy.'+name+'.'+pop,'policy',dict(scenario=name,population=pop),
                       {f:vals[f] for f in fields})
    csvout(out,'r8_policy',summary)
    csvout(out,'r8_operations',changes)
    csvout(out,'r8_alternatives',details)
    return new

