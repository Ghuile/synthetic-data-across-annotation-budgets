"""Publish the R8 appendix from the same fresh synthesis as the main results."""
from collections import Counter
from decimal import Decimal as D
import json
from analysis.synthesis import ROOT, read, csvout, save, join
from analysis.r8_core import reconstruct
from analysis.r8_diagnostics import diagnostics
from analysis.r8_policy import policy, prior_rows, VOC, LVIS


class Report:
    def __init__(self,out):
        self.out = out
        self.values = {}
        self.links = []
        self.lines = []

    def add(self,scope,table,selector,fields):
        for field,value in fields.items():
            if value=='':
                continue
            k = 'r8.'+scope+'.'+field
            assert k not in self.values
            if isinstance(value,D):
                if field.startswith('family_'):
                    value = value.quantize(D('0.000000001'))
                text = format(value,'f')
                number = int(value) if value==value.to_integral_value() else float(value)
            else:
                text = str(value)
                number = value
            self.values[k]=number
            rule = ', '.join(f'{f}={v}' for f,v in selector.items())+' / '+field
            self.links.append(dict(id=k, printed=text, selector=rule, basis='results/r8_'+table+'.csv'))
            self.lines.append(r'\expandafter\def\csname rOne.'+k+r'\endcsname{'+text+'}')

    def table(self,name,rows):
        self.write(name,[' & '.join(map(str,row))+r' \\' for row in rows])

    def write(self,name,lines):
        (self.out/('r8_'+name+'.tex')).write_bytes(('\n'.join(lines)+'\n').encode('utf8'))

    def finish(self):
        self.write('values',self.lines)
        csvout(self.out,'r8_claims',self.links)
        save(self.out,'numbers.json',self.values)
        dictionary(self.out)


def delta(out,a,b,c,j,new):
    # Disentangle additions to the report inventory from restorations in a prior
    # report. Reconstruct the R7 rows now excluded from primary A and C.
    prior={x['retained_report'] for x in read('provenance/r6/candidate_decisions.csv') if x['retained_report']}
    assert {x['key'] for x in c if x['report_id'] not in prior}==new
    assert LVIS <= {x['key'] for x in c if x['report_id'] in prior}
    flags={x['key']:x for x in read('provenance/r8/sensitivity_flags.csv')}
    changes=[]
    def record(design,x,status):
        k=x.get('key') or x['bundle']
        reason=x.get('reason') or 'Simultaneous endpoint set and required support retained.'
        if status=='removed':
            reason='Lin Section 4.4.2 links design choice to VOC evaluation. Retain only in the lin_original sensitivity.'
        sensitivity={'removed':'lin_original','restored':'lvis_copy_paste'}.get(status,'')
        changes.append(dict(design=x.get('grouping',design),key=k,report_id=x['report_id'],family=x['family'],
            change=status,prior_tier=x['tier'] if status in ('retained','removed') else '',
            tier='' if status=='removed' else x['tier'],
            prior_result=x['result'] if status in ('retained','removed') else '',
            result='' if status=='removed' else x['result'],
            **{f:x.get(f,'') for f in 'real_id assisted_id anchor lower_id upper_id keys budget'.split()},
            sensitivity=flags[k]['sensitivity'] if status=='added' else sensitivity,reason=reason))
    for design,rows in [('A',a),('B',b),('C',c),('joint',j)]:
        for x in rows:
            k=x.get('key') or x['bundle']
            status='added' if x['report_id'] not in prior else 'restored' if k in LVIS else 'retained'
            assert k not in VOC and (status=='retained' or design=='C' and k in (new|LVIS))
            record(design,x,status)
    for design,rows in prior_rows().items():
        for x in rows:
            record(design,x,'removed')
    csvout(out,'delta_by_id',changes)


# Row grain and non-obvious conventions, alongside typed per-column metadata.
GRAINS = {
    'delta_by_id':'Design and key, plus real_id and assisted_id for C. Added denotes a new contributing report, restored a newly eligible pair in an existing report. Removed rows carry prior values only.',
    'population':'Design by nested population and task. n counts assessed members only.',
    'candidates':'One proposal. Unassessed is distinct from residual and control exclusions.',
    'resolution':'Comparable A. b is the greatest scored assisted level below real_min, whether or not passing.',
    'magnitude':'One exact nominal percentage among earlier comparable A, frequency n. Inclusive quartiles.',
    'strata':'One overlapping cohort of comparable A. Sparse and dense require uniform gains.',
    'families':'Cohort and family. Omission counts retain the other families in this cohort.',
    'thinning':'One fixed uniform series by experiment and mode, both minima recomputed.',
    'transitions':'Mode within the fixed uniform cohort, compared with the full nominal grid.',
    'brackets':'Practical B. Strict adjacent assisted bracket ending at first measured pass.',
    'deficits':'Comparable shortfall. Scored at real_min, missing there with higher support, or stops below.',
    'bounds':'Radius in points per 100, comparable A. Possibilities are marginal, never added across series.',
    'feasible':'One comparable A key by radius. Use the exact joint cell assignment per series in witnesses.json.',
    'policy':'Scenario by population, applied to the primary cohort once. Practical includes comparable.',
    'operations':'Affected key by scenario. Other primary members persist subject to restriction. For additions_only retain only the new keys.',
    'alternatives':'Changed path or primary counterpart. A is blank for fixed-budget alternatives. Join by scenario and key, preserve repeated directions.',
    'claims':'One scalar by selector. Keys match numbers.json and the rOne namespace in r8_values.tex.'
}
NOTES = {
    'spacing':'half if 2b <= real_min, above if 2b > real_min, absent if no such scored b.',
    'minimum_pct':'100(1-b/real_min). Resolution only, no implied target pass.',
    'ratio':'b divided by real_min. Compare exact budgets before rounding.',
    'saving_pct':'100(1-assisted_min/real_min). Measured downstream budgets only.',
    'b':'Greatest positive scored assisted budget strictly below real_min.',
    'support':'at, gap or below. Gap requires a higher scored assisted level.',
    'near':'Positive directed deficit at real_min at most 0.5 per 100.',
    'native':'Positive directed deficit in the native score scale.',
    'deficit_pp':'Native deficit rescaled to points per 100.',
    'lost':'Earlier to same at the reference target or after the stated relaxation.',
    'gained':'Same to earlier relative to nominal.',
    'levels':'Distinct positive budgets across arms, after selection where applicable.',
    'uniform':'Strict gain at every positive level of an identical fully scored grid.',
    'identical':'Both arms fully scored on the same positive grid, at least two distinct budgets.',
    'mode':'Edges retain first and last. Middle adds zero-based floor(n/2), penultimate adds n-2. Reference, half and one use full grids.',
    'relaxation_pp':'Target moved towards worse performance by points per 100.',
    'family_smaller':'Unweighted arithmetic mean of within-family earlier proportions.',
    'family_same':'Unweighted arithmetic mean of within-family same proportions.',
    'overlap':'This family occurs in both uniform grid-size strata.',
    'robust':'Uniform cohort with every directed gain strictly above twice this radius.',
    'switchable':'Nominal earlier with at least one other possible classification.',
    'always':'Nominal earlier with only earlier feasible.',
    'either':'Exactly same and earlier feasible.',
    'unresolved':'Timing unresolved for a missing score at a potentially earlier level.',
    'structural':'Upper measured endpoint equals the real minimum, forcing the strict interpolation below it.',
    'linear_pct':'Unmeasured percentage below real minimum assuming local linearity in budget.',
    'log_pct':'Unmeasured percentage below real minimum assuming local linearity in log budget.',
    'real_hidden':'Unscored real cells before the observed pass, if any.',
    'assisted_hidden':'Unscored assisted cells before the observed pass, if any.',
    'can_earlier':'At least one local joint score assignment allows an earlier assisted pass.',
    'always_earlier':'All local joint score assignments yield an earlier pass.',
    'always_equal':'All local joint score assignments yield equal minima.',
    'parity_unresolved':'Number with additional real access unresolved.',
    'access':'Whole-trajectory additional real access judgement.',
    'restriction':'All levels for A and B, local comparisons for C. Joint comparisons require all members.',
    'sensitivity':'Overlapping sensitivity labels. Omit risks by set union. lin_original reinstates the three VOC series.'
}
TEXT = set(('key report_id family result anchor task unit orientation tier archive access keys real_hidden assisted_hidden '
    'state source locator reason real_id assisted_id grouping scenario mode experiment cohort design population '
    'original restriction prior_result prior_tier change sensitivity operation real_ids assisted_ids spacing '
    'minima outcomes lower_id upper_id scale support id printed selector basis exact_pct budgets').split())
DECIMAL = set(('target real_min assisted_min ratio b minimum_pct min_gain_pp saving_pct budget '
    'family_smaller family_same lower upper lower_score upper_score linear log linear_pct log_pct '
    'relaxation_pp radius deficit_pp native last').split())
FLAG = set(('identical uniform overlap structural near can_earlier always_earlier always_equal either robust unresolved').split())


def dictionary(out):
    fields=[]
    for name,grain in GRAINS.items():
        filename = ('' if name=='delta_by_id' else 'r8_')+name+'.csv'
        records=read(out/filename)
        for f in records[0]:
            label=NOTES.get(f,f.replace('_',' ').capitalize())
            if name=='bounds' and f in ('same','shortfall','larger','uniform_ties'):
                label='Possible earlier among nominal '+f.replace('_',' ')+'.'
            if name=='bounds' and f=='unresolved':
                label='Unresolved timing among nominal earlier.'
            if f in TEXT or name in ('alternatives','brackets') and f in ('A','B','B_log','C'):
                kind='string'
            elif f in DECIMAL:
                kind='decimal'
            elif f in FLAG and name not in ('bounds','policy'):
                kind='binary'
            else:
                kind='integer'
            empty=any(x[f]=='' for x in records)
            if kind!='string':
                for row in records:
                    if row[f]:
                        value=D(row[f])
                        assert value.is_finite() and (kind=='decimal' or value==int(value)),(filename,f)
                        if kind=='binary':
                            assert value in (0,1)
            fields.append(dict(file=filename,field=f,type=kind,description=label,grain=grain,
                missing='Empty means unavailable or inapplicable, never zero.' if empty else 'No blanks.',
                precision='Decimal, up to 28 significant digits. Classification precedes display rounding.' if kind=='decimal' else ''))
    csvout(out,'r8_dictionary',fields)


def publish(out):
    """Run after the main fresh calculations, before final claim-map rendering."""
    cfg=json.loads((ROOT/'config/release.yaml').read_bytes())
    out=out.resolve()
    if out==(ROOT/'results').resolve():
        raise ValueError('R8 diagnostics require a fresh output directory')
    report=Report(out)
    grids,paths,a,b,c,j=reconstruct(out)
    diagnostics(out,grids,paths,a,cfg['stress_pp'],report)
    new=policy(out,grids,paths,a,b,c,j,cfg['filter_scenario'],report)
    delta(out,a,b,c,j,new)
    report.finish()

