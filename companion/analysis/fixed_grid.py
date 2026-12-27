"""Retrospective target changes with comparable, complete series held fixed."""
from collections import Counter
from statistics import mean
from decimal import Decimal
from analysis.synthesis import csvout, read, member
from analysis.robustness import SKY

# Target values and both first passes are recomputed in synthesis, never by
# shifting a budget or holding the original real minimum fixed.
SCENARIOS = (('reference', '0'), ('half', '0.5'), ('one', '1'))
OUTCOMES = ('same', 'smaller', 'larger', 'shortfall')


def publish(out):
    observed = {r['key']: r for r in read(out/'A.csv') if member(r, 'comparable')}
    matched = read(out/'matched_series.csv')
    assert len(matched) == len(observed) and {x['key'] for x in matched} == set(observed)
    relaxed = {}
    for x in read(out/'target_sensitivity.csv'):
        if x['key'] in observed and x['scenario'].startswith('relax_'):
            key = (x['key'], x['scenario'][6:])
            assert key not in relaxed
            relaxed[key] = x
    rows = []
    for match in matched:
        if match['identical'] != '1':
            continue
        key = match['key']
        a = observed[key]
        levels, uniform = int(match['common']), int(match['uniform'])
        assert levels >= 2 and not match['missing'] and match['real_support'] == match['assisted_support']
        assert match['result'] == a['result']
        for scenario, margin in SCENARIOS:
            z = a if scenario == 'reference' else relaxed[key, margin]
            assert z['report_id'] == a['report_id'] and z['family'] == a['family']
            sign = {'higher': 1, 'lower': -1}[a['orientation']]
            expected = Decimal(a['target']) - sign * Decimal(a['scale']) * Decimal(margin) / 100
            assert expected == Decimal(z['target'])
            if uniform:
                assert z['result'] in ('smaller', 'same')
            rows.append(dict(key=key, report_id=a['report_id'], family=a['family'], anchor=a['anchor'],
                             task=a['task'], archive=a['archive'], levels=levels, uniform=uniform,
                             scenario=scenario, relaxation_pp=margin, scale=a['scale'], orientation=a['orientation'],
                             target=z['target'], real_min=z['real_min'], assisted_min=z['assisted_min'],
                             original=a['result'], result=z['result']))
    csvout(out, 'fixed_grid', rows)
    # These overlapping restrictions describe composition. None selects on
    # which budget passed at the alternative target.
    subsets = {
        'complete': lambda x: True,
        'other': lambda x: not x['uniform'],
        'uniform': lambda x: x['uniform'],
        'two_three': lambda x: x['uniform'] and x['levels'] <= 3,
        'four_plus': lambda x: x['uniform'] and x['levels'] >= 4,
        'archival': lambda x: x['uniform'] and x['archive'] == 'archival',
        'archival_no_sky': lambda x: x['uniform'] and x['archive'] == 'archival' and x['report_id'] != SKY,
    }
    summary, table = {}, []
    for subset, keep in subsets.items():
        summary[subset] = {}
        for scenario, margin in SCENARIOS:
            g = [x for x in rows if x['scenario'] == scenario and keep(x)]
            freq = Counter(x['result'] for x in g)
            assert set(freq) <= set(OUTCOMES) and len(g) == len({x['key'] for x in g})
            counts = dict(n=len(g), families=len({x['family'] for x in g}), anchors=len({x['anchor'] for x in g}),
                          **{label: freq[label] for label in OUTCOMES},
                          same_to_smaller=sum(x['original']=='same' and x['result']=='smaller' for x in g),
                          smaller_to_same=sum(x['original']=='smaller' and x['result']=='same' for x in g))
            if g:
                families = Counter(x['family'] for x in g)
                ties = Counter(x['family'] for x in g if x['result']=='same')
                counts['equal_family_same'] = mean(ties[k]/n for k,n in families.items())
            table.append(dict(subset=subset, scenario=scenario, relaxation_pp=margin, **counts))
            summary[subset][scenario] = counts
    csvout(out, 'fixed_grid_summary', table)
    return summary

