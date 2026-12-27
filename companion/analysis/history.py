"""Reconstruct the active state of each panel from its dated history."""
import datetime
from analysis.synthesis import read, csvout

DATES = {'R3': '2026-12-12', 'R6': '2026-12-22', 'R7': '2026-12-23', 'R8': '2026-12-27'}


def index(rows):
    table = {x['panel_id']: x for x in rows}
    if len(table) != len(rows) or '' in table:
        raise ValueError('Missing or duplicate panel ID')
    return table


def successors(table):
    edges = {}
    for child, x in table.items():
        parent = x.get('supersedes', '')
        if parent in ('', 'none'):
            continue
        if parent not in table:
            raise ValueError('Missing panel ' + parent)
        if table[parent]['report_id'] != x['report_id']:
            raise ValueError('Cross-report supersession ' + child)
        if parent in edges:
            raise ValueError('Fork at ' + parent)
        edges[parent] = child
    for start in edges:
        visited = set()
        current = start
        while current in edges:
            if current in visited:
                raise ValueError('Circular supersession at ' + current)
            visited.add(current)
            current = edges[current]
    for parent, child in edges.items():
        before, after = (table[x].get('checked') for x in (parent, child))
        if before or after:
            if not before or not after or datetime.date.fromisoformat(before) >= datetime.date.fromisoformat(after):
                raise ValueError('Non-increasing revision date ' + child)
    return edges


def active_partial(panels):
    table = index(panels)
    retired = successors(table)
    return {x['report_id'] for k, x in table.items()
            if k not in retired and x['coverage'].strip().lower() == 'partial'}


def reconstruct(panels, original, frozen, reports):
    # Six R6 replacements refer to originals preserved only in the R3 ledger.
    table = index(panels)
    older = index(original)
    fixed = index(frozen)
    expected = {k for k, x in fixed.items() if x['ledger'] == 'r6/panels.csv'}
    if {k for k in table if not k.startswith('R8-')} != expected:
        raise ValueError('Changed historical membership')
    if set(older) != {k for k, x in fixed.items() if x['introduced'] == 'R3'}:
        raise ValueError('Changed R3 membership')
    for k, x in older.items():
        if k in table and any(table[k].get(f) != v for f, v in x.items()):
            raise ValueError('Conflicting R3 copy ' + k)
        table.setdefault(k, x)
    revision = {}
    for k, x in table.items():
        v = revision[k] = k.partition('-')[0]
        if v not in DATES or x['checked'] != DATES[v]:
            raise ValueError('Invalid panel edition ' + k)
        if x['report_id'] not in reports:
            raise ValueError('Unknown report ' + k)
        if k in fixed and any(x.get(field, '') != fixed[k][field]
                              for field in ('supersedes', 'report_id', 'coverage', 'checked')):
            raise ValueError('Changed historical record ' + k)
        if not all(x[field].strip() for field in ('coverage','source','locator','disposition','rationale')):
            raise ValueError('Untraced panel ' + k)
    edges = successors(table)
    states = []
    partial = {}
    for rev, date in DATES.items():
        included = {k for k in table if DATES[revision[k]] <= date}
        active = {k for k in included if edges.get(k) not in included}
        roots = included - set(edges.values())
        if len(roots) != len(active):
            raise ValueError('Ambiguous active panel state')
        if rev != 'R8' and active != {k for k, x in fixed.items() if x['active_' + rev] == '1'}:
            raise ValueError('Changed historical terminals ' + rev)
        partial[rev] = {table[k]['report_id'] for k in active if table[k]['coverage'].lower() == 'partial'}
        for k in sorted(included):
            row = table[k]
            replacement = edges.get(k, '')
            states.append(dict(revision=rev, panel_id=k, report_id=row['report_id'],
                               introduced=revision[k], supersedes=row.get('supersedes',''),
                               replaced_by=replacement if replacement in included else '',
                               active=int(k in active), coverage=row['coverage'],
                               active_partial_report=int(row['report_id'] in partial[rev])))
    if {table[k]['report_id'] for k in active} != reports:
        raise ValueError('Missing active coverage')
    return states, partial


def publish_history(out, panels):
    states, partial = reconstruct(panels, read('provenance/r3/panels.csv'),
        read('provenance/r8/panel_history.csv'), {x['report_id'] for x in read('data/reports.csv')})
    prior = read('provenance/r6/partial_coverage.csv')
    recorded = {x['report_id'] for x in prior
                if x['revision']=='R6' and x['report_has_active_partial']=='True'}
    if partial['R6'] != recorded:
        raise ValueError('R6 partial report discrepancy')
    csvout(out, 'panel_states', states)
    return partial
