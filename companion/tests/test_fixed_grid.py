"""Regression checks of both minima from raw values and edition-aware metadata."""
import os
from pathlib import Path
from decimal import Decimal as D
from collections import Counter, defaultdict
import unittest
from analysis.synthesis import ROOT, read

from analysis.fresh import output_dir
BASE = output_dir()


class FixedGrid(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.panel = read(BASE/'fixed_grid.csv')
        cls.rows = {(r['subset'], r['scenario']): r for r in read(BASE/'fixed_grid_summary.csv')}

    def test_both_minima_from_values(self):
        eligible = {a['key'] for a in read(BASE/'A.csv') if a['tier'] in ('strict','qualified')}
        points = defaultdict(list)
        for x in read('data/grid_observations.csv'):
            if x['key'] in eligible:
                points[x['key']].append(x)
        keys = {k for k,g in points.items() if len(g)>=2 and all(x['real'] and x['assisted'] for x in g)}
        self.assertEqual(len(keys), 188)
        self.assertCountEqual([(x['key'], x['relaxation_pp']) for x in self.panel],
                              [(key, delta) for key in keys for delta in ('0','0.5','1')])
        for r in self.panel:
            g = sorted(points[r['key']], key=lambda x: D(x['budget']))
            sign = {'higher':1, 'lower':-1}[g[-1]['orientation']]
            t = sign*D(g[-1]['real']) - D(r['relaxation_pp'])*D(g[-1]['scale'])/100
            self.assertEqual(D(r['target']), sign*t)
            self.assertEqual(int(r['uniform']), int(all(sign*D(x['assisted'])>sign*D(x['real']) for x in g)))
            b,c = (next((D(x['budget']) for x in g if sign*D(x[arm])>=t),None)
                   for arm in ('real','assisted'))
            self.assertEqual((D(r['real_min']),D(r['assisted_min']) if r['assisted_min'] else None), (b,c))
            outcome = 'shortfall' if c is None else 'same' if c==b else 'smaller' if c<b else 'larger'
            self.assertEqual(r['result'],outcome)

    def test_lower_is_better_on_unit_scale(self):
        # Both arms strictly improve over the grid. Equality at the first
        # assisted point and later at the first real point reverses the tie.
        from tempfile import TemporaryDirectory
        from analysis.synthesis import csvout, series
        from analysis.revision_budget import BudgetPoint
        from analysis.fixed_grid import publish
        def points(name, scores):
            return [BudgetPoint(name+str(i), D(i), D(s)) for i,s in enumerate(scores,1)]
        real = points('r', ['0.21','0.20'])
        assisted = points('s', ['0.205','0.19'])
        meta = dict(key='k', tier='qualified', report_id='id', family='f', anchor='r2',
                    task='test', archive='archival', scale='1', orientation='lower')
        def at(t):
            return dict(meta, **series(real, assisted, D(t), -1)[0])
        with TemporaryDirectory() as td:
            out = Path(td)
            csvout(out,'A',[at('0.20')])
            csvout(out,'matched_series',[dict(key='k', identical='1',common='2',uniform='1',missing='',
                  real_support='1|2',assisted_support='1|2',result='same')])
            csvout(out,'target_sensitivity',[dict(at('0.205'),scenario='relax_0.5'),
                                              dict(at('0.21'),scenario='relax_1')])
            publish(out)
            panel = read(out/'fixed_grid.csv')
            self.assertEqual([(r['real_min'], r['assisted_min'], r['result']) for r in panel],
                             [('2','2','same'),('2','1','smaller'),('1','1','same')])

    def test_switches(self):
        for scenario, counts in [('reference',(69,43,0,0)),('half',(65,47,7,3)),('one',(54,58,17,2))]:
            z = self.rows['uniform',scenario]
            self.assertEqual(tuple(int(z[k]) for k in ('n','families','anchors','same','smaller',
                'same_to_smaller','smaller_to_same')), (112,13,58,*counts))
            group = [r for r in self.panel if r['scenario']==scenario and r['uniform']=='1']
            self.assertEqual(Counter(r['result'] for r in group), Counter(same=counts[0],smaller=counts[1]))
            self.assertEqual(len({r['anchor'] for r in group}), 58)
            self.assertEqual(sum(r['original']=='same' and r['result']=='smaller' for r in group),counts[2])
            self.assertEqual(sum(r['original']=='smaller' and r['result']=='same' for r in group),counts[3])

    def test_composition(self):
        for name, expected in [('other',(76,19,8)), ('two_three',(48,48,0)), ('four_plus',(64,21,43)),
                               ('archival',(77,36,41)), ('archival_no_sky',(35,30,5))]:
            z=self.rows[name,'reference']
            self.assertEqual(tuple(int(z[k]) for k in ('n','same','smaller')),expected)
        self.assertEqual(len(self.rows),21)

    def test_equal_family_summary(self):
        for code, pct in [('reference','85.1'), ('half','69.3'), ('one','64.7')]:
            group = [r for r in self.panel if r['scenario']==code and r['uniform']=='1']
            weights = Counter(x['family'] for x in group)
            share = sum(1/weights[x['family']] for x in group if x['result']=='same') / len(weights)
            self.assertAlmostEqual(share,float(self.rows['uniform',code]['equal_family_same']))
            self.assertEqual(f'{100*share:.1f}',pct)

    def test_exclusions_and_history(self):
        import json
        exclude = [x for x in read(BASE/'candidates.csv') if x['tier']=='excluded']
        self.assertEqual(Counter(x['result'] for x in exclude), {'':195,'unassessed':16,'smaller':1})
        self.assertEqual([x['key'] for x in exclude if x['result']=='smaller'], ['lin-VOC-1111'])
        self.assertEqual(json.loads((BASE/'claims.json').read_bytes())['exclusions'],
                         {'residual':195, 'missing':16, 'threshold':1})
        original=[r for r in read('provenance/coverage/discovery.csv') if r['in_discovery']=='1']
        detection=read('provenance/r3/screening.csv')
        flow=json.loads((ROOT/'provenance/r3/flow.json').read_bytes())
        self.assertEqual(len(original)+len(detection),flow['updated_discovery_records'])
        self.assertEqual(sum(not x['join'] for x in detection),1)
        prior={x['family'] for x in read('provenance/r6/candidate_decisions.csv') if x['retained_report']}
        self.assertEqual(len(prior),290)
        later={x['family'] for x in read('provenance/r8/screen.csv') if x['retained']}
        self.assertEqual({x['selection_study_id'] for x in read('data/reports.csv')},prior|later)

    def test_edition_notes(self):
        study = {x['report_id']:x for x in read(BASE/'study_index.csv')}
        edits = read('provenance/r7/index_notes.csv')
        self.assertEqual(len(edits),7)
        for x in edits:
            y=study[x['report_id']]
            self.assertEqual(y['issue'],x['note'])
            self.assertEqual(y['record_url'],x['record_url'])
        self.assertFalse(any('publication_lookup.csv' in y['issue'] for y in study.values()))
        campus = study['RPT-84a439a1daf0751cad52']
        self.assertEqual(campus['evidence_url'],'https://arxiv.org/pdf/2607.19535v3')
        self.assertEqual(campus['authors'].split('; '),['Ali Behbahani','Newsha Javanmardi','Shahriar Ahmed','Phouvadeth Vathana'])
        self.assertIn('Ling Chen', campus['issue'])
        tex = (BASE/'study_index.tex').read_text(encoding='utf8')
        for rid in study:
            self.assertEqual(tex.count(r'\hypertarget{study-'+rid+'}'), 1)

