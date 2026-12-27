import unittest, os
from pathlib import Path
from analysis.synthesis import read, ROOT
from analysis.r6_checks import bind, validate_links
from analysis.fresh import output_dir
BASE = output_dir()

class LinkTests(unittest.TestCase):
    def test_broken_outcome(self):
        v=dict(key='a',archive='archival',report_id='r',family='f',result='smaller')
        x=dict(v,design='A',series='a',target_cell='',source='s',locator='l',outcome='smaller')
        validate_links([x],{'A':[v]})
        for field in ('family','outcome','target_cell','series'):
            with self.assertRaises(ValueError):
                validate_links([dict(x,**{field:'wrong'})],{'A':[v]})
    def test_source_loss(self):
        x=dict(key='a',budget='1',family='f',report_id='r',real_id='cell',real='2',assisted_id='',archive='archival')
        v=dict(x,arm='real',cell_id='cell',value='2',source_id='s',official=1,availability='archival',url='u',locator='table')
        s=dict(source_id='s',report_id='r',url='u')
        bind([x],[v],[s])
        bind([x],[dict(v,locator='')],[s])
        self.assertEqual(x['archive'],'unresolved')
        with self.assertRaises(AssertionError):bind([x],[dict(v,value='3')],[s])
    def test_gennval(self):
        a=[x for x in read(BASE/'A.csv') if x['key']=='P267-RareMask-AP-4plus4']
        self.assertEqual(len(a),1)
        x=a[0]
        self.assertEqual((x['target'],x['real_min'],x['assisted_min'],x['archive'],x['tier']),('5.06','8000','4000','archival','qualified'))
        self.assertFalse([v for v in read(BASE/'B.csv') if v['key']==x['key']])
    def test_alternative_pairs(self):
        from collections import Counter
        rows=read(BASE/'two_metric_cases.csv')
        self.assertEqual(Counter(x['result'] for x in rows),Counter(same=3,shortfall=1,smaller=1))
        self.assertEqual([(x['real_min'],x['assisted_min'])for x in rows if x['policy']=='MPAD-COCO'],[('5','1')])
        self.assertEqual([x['policy']for x in rows if x['result']=='shortfall'],['fang-coco-yolox-filter-off'])
    def test_linkage_partition(self):
        from collections import Counter
        rows=read(BASE/'joint_partition.csv')
        self.assertEqual(len({x['key']for x in rows}),244)
        self.assertEqual(Counter(x['status'] for x in rows),Counter(assessed=179,unassessed=6,practical_bundle=2,singleton=2,no_requirement=55))
        rows=read(BASE/'matched_series.csv')
        self.assertEqual(sum(int(x['common'])>=2 for x in rows),229)
        self.assertTrue(all(int(x['lower']) for x in rows if int(x['uniform']) and x['result']=='same'))
    def test_reporting_frame(self):
        reports=read('data/reports.csv')
        index=read(BASE/'study_index.csv')
        old={x['retained_report'] for x in read('provenance/r6/candidate_decisions.csv') if x['retained_report']}
        added={x['retained'] for x in read('provenance/r8/screen.csv') if x['retained']}
        self.assertEqual(len(old),292)
        self.assertFalse(old & added)
        self.assertEqual({x['report_id'] for x in index},old|added)
        self.assertEqual(len(index),len(old)+len(added))
        self.assertEqual({(x['report_id'],x['family']) for x in index},{(x['report_id'],x['selection_study_id']) for x in reports})

