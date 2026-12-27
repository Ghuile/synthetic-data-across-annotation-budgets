"""Historical identity checks apply to the 24 December population only."""
from collections import Counter
from unittest.mock import patch
import hashlib
import json
import os
import unittest

from analysis.fresh import output_dir
from analysis.history import active_partial
from analysis.synthesis import read

BASE = output_dir()
IDENTITIES = {'A': 'd2f0ce52106404280ca6234f83ed198d6a4f4aa390728c7b9ba5ae10d01ff355', 'B': '717a0e6e8b983fc41f00a81b374a43c0d196be1c34f1a4e4238a667d6e947ae3', 'C': 'cc5a537c21fdd953370dec065c7a5d8ef062e956c093321d073e792a18245d4d'}
HISTORICAL = {'sensitivity': '29298c4dea4052faacf164a8559741616e7e38eeeeb04b277a7f07bd01b0472b', 'members': 'a733083b689991bc96bf6ed3ea9b9ad08fa1faba977dc2d3ccf804b8bd0b7c41', 'partial': '6884d00635312a92566b871a927e511cb4196cf1b38117f37cb35b37e9c8ca40', 'first_pass': 'e1663c5a4667fa51ad94577d7ccc1178492f7f677ba5a8b9293f0045bc747902'}


def signature(rows):
    fields = 'key report_id family budget tier anchor real_id assisted_id result lower_id upper_id'.split()
    identities = sorted([[x.get(f, '') for f in fields] for x in rows])
    return hashlib.sha256(json.dumps(identities, separators=(',', ':')).encode()).hexdigest()


class HistoricalTests(unittest.TestCase):
    def test_parent_identity_order_fork_cycle(self):
        a = dict(panel_id='a', report_id='r', coverage='partial', checked='2026-12-12')
        b = dict(a, panel_id='b', supersedes='a', coverage='checked', checked='2026-12-22')
        c = dict(b, panel_id='c', supersedes='b', checked='2026-12-23')
        self.assertEqual(active_partial([a,b,c]), set())
        self.assertEqual(active_partial([a,b,c,dict(a,panel_id='d')]), {'r'})
        for invalid, reason in (
                ([a,c],'Missing panel'), ([a,dict(b,report_id='s')],'Cross-report'),
                ([a,b,dict(c,supersedes='a')],'Fork'), ([dict(a,supersedes='c'),b,c],'Circular'),
                ([a,dict(b,checked=a['checked'])],'Non-increasing'), ([a,b,a],'duplicate')):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError,reason):
                active_partial(invalid)

    def test_panel_identities(self):
        states = read(BASE/'panel_states.csv')
        earlier = read('provenance/r8/panel_history.csv')
        for version in ('R3','R6','R7','R8'):
            rows = [x for x in states if x['revision']==version]
            by_id = {x['panel_id']:x for x in rows}
            self.assertEqual(len(by_id),len(rows))
            inactive = {x['supersedes'] for x in rows if x['supersedes']}
            self.assertTrue(inactive <= by_id.keys())
            active = {x['panel_id'] for x in rows if x['active']=='1'}
            self.assertEqual(active, by_id.keys()-inactive)
            if version!='R8':
                self.assertEqual(active, {x['panel_id'] for x in earlier if x['active_'+version]=='1'})
            if version in ('R7','R8'):
                prefix = 'current' if version=='R8' else 'r7'
                reports = read(BASE/(prefix+'_partial.csv'))
                self.assertEqual({x['report_id'] for x in rows}, {x['report_id'] for x in reports})
                self.assertEqual({by_id[k]['report_id'] for k in active if by_id[k]['coverage']=='partial'},
                                 {x['report_id'] for x in reports if x['active_partial']=='1'})
        self.assertEqual({x['supersedes'] for x in rows if x['introduced']=='R8' and x['supersedes']},
                         {'R3-0027', 'R3-0028', 'R3-0390', 'R3-0398'})

    def test_historical_outcome_frames(self):
        prior = {x['retained_report'] for x in read('provenance/r6/candidate_decisions.csv') if x['retained_report']}
        from analysis.r8_policy import prior_rows, LVIS
        restored = prior_rows()
        for d, expected in IDENTITIES.items():
            rows = [x for x in read(BASE/(d+'.csv')) if x['report_id'] in prior and x['key'] not in LVIS]
            rows.extend(restored.get(d, []))
            self.assertEqual(signature(rows),expected,d)
            other = next(x for x in rows if x['tier']!=rows[0]['tier'])
            rows[0]['tier'],other['tier'] = other['tier'],rows[0]['tier']
            self.assertNotEqual(signature(rows),expected,d)
        for name,expected in HISTORICAL.items():
            path = BASE/('r7_'+name+'.csv')
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),expected,name)

    def test_current_memberships(self):
        members = read(BASE/'current_members.csv')
        summary = read(BASE/'current_sensitivity.csv')
        c = {(x['key'],x['budget']):x['report_id'] for x in read(BASE/'C.csv') if x['tier'] in ('strict','qualified')}
        newly_added = {x['retained'] for x in read('provenance/r8/screen.csv') if x['retained']}
        four = {'RPT-548bde7d6ddbc206b6b6','RPT-S-df2117484c88d587cc62','DET-TANG2025','RPT-1fa5bbf754dd95b42e34'}
        for x in summary:
            subset = [(z['key'],z['budget']) for z in members if z['scenario']==x['scenario']]
            self.assertEqual(len(subset),int(x['n']))
            self.assertEqual(len(set(subset)),len(subset))
        for code,drop in [('C_all',set()),('C_no_additions',newly_added),('C_without_r7_four',four)]:
            identities = {(x['key'],x['budget']) for x in members if x['scenario']==code}
            self.assertEqual(identities,{k for k,r in c.items() if r not in drop})

    def test_author_decision_identities(self):
        # Sorted identifiers and tiers in the approved A and C frames and the unchanged B frame.
        expected = {
            'A': '6ee65fb8163b0cc15e59362e68bf25021c1fa53bf95d610ebd7778cd70cd97bb',
            'B': '717a0e6e8b983fc41f00a81b374a43c0d196be1c34f1a4e4238a667d6e947ae3',
            'C': 'f8e32c92dfca9085202f108dc9494b86d724d6f19f45773415a1c287fbda103a'}
        for design,digest in expected.items():
            rows = read(BASE/(design+'.csv'))
            self.assertEqual(signature(rows),digest,design)
            other = next(x for x in rows if x['tier']!=rows[0]['tier'])
            rows[0]['tier'],other['tier'] = other['tier'],rows[0]['tier']
            self.assertNotEqual(signature(rows),digest,design)

    def test_approved_sets(self):
        a = [x for x in read(BASE/'A.csv') if x['tier'] in ('strict','qualified')]
        earlier = {x['key'] for x in a if x['result']=='smaller'}
        ties = {x['key'] for x in read(BASE/'matched_series.csv')
                if x['uniform']=='1' and x['result']=='same'}
        self.assertEqual((len(earlier),len(ties),len(earlier|ties)),(65,69,134))
        self.assertEqual(len({x['family'] for x in a if x['key'] in earlier|ties}),17)
        self.assertEqual({key for key in ties if key.startswith('lin-')},
                         {'lin-COCO-1100','lin-COCO-1110'})
        self.assertEqual(len({x['anchor'] for x in a}),110)
        b = [x for x in read(BASE/'B.csv') if x['tier'] in ('strict','qualified')]
        self.assertEqual((len(b),sum(x['result']=='above' for x in b)),(130,1))
        c = read(BASE/'C.csv')
        self.assertEqual(Counter(x['result'] for x in c),{'gain':5844,'decline':1695,'tie':159})
        self.assertEqual(Counter(x['result'] for x in c if x['tier'] in ('strict','qualified')),
                         {'gain':2647,'decline':953,'tie':101})

    def test_fresh_binding(self):
        for variable in ('R1_TEST_OUTPUT', 'ICLAMP_FRESH_OUTPUT'):
            with patch.dict(os.environ, {variable:''}):
                with self.assertRaises(ValueError):
                    output_dir()
