"""Independent membership and boundary checks for the retrospective summaries."""
import json
import os
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from analysis.synthesis import ROOT, read

from analysis.fresh import output_dir
BASE = output_dir()


class Intersections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = {r['key']:r for r in read(BASE/'A.csv') if r['tier'] in ('strict', 'qualified')}
        cls.members = read(BASE/'a_memberships.csv')
        cls.summary = {r['subset']:r for r in read(BASE/'a_intersections.csv')}
        cls.claims = json.loads((BASE/'claims.json').read_text(encoding='utf8'))
        cls.mapping = {r['id']:r for r in read(BASE/'claim_map.csv')}

    def check_group(self, name, keys, expected):
        counts = Counter(self.a[k]['result'] for k in keys)
        self.assertEqual(tuple(counts[k] for k in ('smaller','same','larger','shortfall')), expected)
        record = self.summary[name]
        for field, value in self.claims['intersection'][name].items():
            if field == 'n':
                observed = len(keys)
            elif field in ('families', 'reports'):
                observed = len({self.a[k]['family' if field=='families' else 'report_id'] for k in keys})
            else:
                observed = counts[field]
            self.assertEqual(value, observed)
            self.assertEqual(int(record[field]), observed)
            link = self.mapping['intersection.'+name+'.'+field]
            self.assertIn('results/a_memberships.csv', link['basis'])
            self.assertEqual(int(link['printed']), observed)

    def test_training_access_partition(self):
        self.assertEqual(len(self.members), len(self.a))
        self.assertEqual({x['key'] for x in self.members}, set(self.a))
        absent = {'MatchMask-1-1','MatchMask-2-1'}
        absent.update(f'ODG-Underwater-{model}-{policy}-5000-{metric}'
                      for model in ('YOLOv5s','YOLOv7') for policy in ('ReCo','GeoDiffusion','ODGENunfiltered')
                      for metric in ('5095','50') if policy != 'ODGENunfiltered' or metric == '5095')
        states = defaultdict(set)
        field = 'unlabelled_target_training_state'
        for point in read(BASE/'resource_points.csv'):
            states[point['key']].add(point[field])
        evidence = {x['key']:x for x in read(BASE/'claim_links.csv') if x['design']=='A'}
        for x in self.members:
            k = x['key']
            self.assertEqual(x[field], 'absent' if k in absent else 'unresolved')
            self.assertEqual(states[k], {x[field]})
            self.assertEqual(x['result'], self.a[k]['result'])
            for col in ('report_id','target_cell','real_cell','assisted_cell','source','locator'):
                self.assertEqual(x[col], evidence[k][col])
        self.check_group('primary', set(self.a), (65,93,1,85))
        self.check_group('access_absent', absent, (0,8,0,4))
        self.check_group('access_unresolved', set(self.a)-absent, (65,85,1,81))

    def test_archival_without_mpad(self):
        dropped = {f'MPAD-VOC-Set-{i}-synthesis-nAP50' for i in (1,2,3)}
        dropped.update({'MPAD-COCO-synthesis-nAP50','MPAD-COCO-synthesis-nAP75'})
        original = read('data/grid_observations.csv')
        archival = {x['key'] for x in original if x['archive']=='archival'} & self.a.keys()
        self.assertEqual({x['key'] for x in original if x['report_id']=='RPT-S-134267e137ced775126a'}
                         & self.a.keys(), dropped)
        self.assertEqual((len(archival), sum(self.a[k]['result']=='smaller' for k in archival)),(86,9))
        self.assertTrue(dropped <= archival)
        original_archival=archival.copy()
        archival.update(x['key'] for x in read('provenance/r6/sky_crosswalk.csv') if x['key'] in self.a and x['matched']=='yes' and x['official_locator'])
        self.assertNotIn('MPAD-COCO-synthesis-nAP', self.a)
        controls = {x['key'] for x in read(BASE/'control_decisions.csv')
                    if 'Historical baseline' in x['reason'] and x['series_tier']=='qualified'}
        self.assertEqual(controls & self.a.keys(), dropped)
        for column, keys, total, smaller in (
                ('historical_mpad', dropped, 5, 5), ('without_mpad', self.a.keys()-dropped, 239, 60),
                ('archival', archival, 159, 52), ('archival_without_mpad', archival-dropped, 154, 47)):
            self.assertEqual({x['key'] for x in self.members if x[column]=='1'}, keys)
            self.assertEqual(len(keys), total)
            counts = Counter(self.a[k]['result'] for k in keys)
            self.assertEqual(counts['smaller'], smaller)
            self.check_group(column, keys, (smaller,counts['same'],counts['larger'],counts['shortfall']))
        self.assertEqual({k for k in original_archival-dropped if self.a[k]['result']=='smaller'},
                         {'SkyScenes-1-1','P129-R4-MM-mAP50','P129-R4-MM-FNR','P267-RareMask-AP-4plus4'})

    def test_coverage_titles_by_identifier(self):
        reports = {x['report_id']:x['title'] for x in read('data/reports.csv')}
        current = read(BASE/'source_coverage.csv')
        self.assertEqual(len(current), len(reports))
        self.assertEqual({x['report_id']:x['title'] for x in current}, reports)
        self.assertEqual(reports['RPT-S-4bdb86c2f96d3604e860'],
                         'Addressing Data Scarcity in Materials Science Research with Deep Generative Models')
        self.assertEqual(reports['RPT-S-54e02e65a3ad18a72f4c'],
                         'ReCon: Region-Controllable Data Augmentation with Rectification and Alignment for Object Detection')

    def test_selection_on_reported_outcome(self):
        cases = read('provenance/r3/selection_scenarios.csv')
        self.assertEqual(Counter(x['report_id'] for x in cases),
                         {'SEG-ROE2026':120,'RPT-8bd1e5b8be3d68ef41c1':46})
        self.assertEqual(self.claims['selection'], {'roe':120,'xpaste':42})
        initial = {x['key'] for x in cases}
        restored = {f'XPaste-{i}-Copy-Paste-{s}' for i in (1,2) for s in ('all','rare')}
        for name in ('A','B','C'):
            self.assertEqual(initial & {r['key'] for r in read(BASE/(name+'.csv'))},
                             restored if name=='C' else set())
        key = 'ODG-Underwater-YOLOv5s-ODGENunfiltered-5000-5095'
        self.assertIn('Test n=1520', self.a[key]['split'])
        self.assertIn('validation n=760', self.a[key]['split'])
