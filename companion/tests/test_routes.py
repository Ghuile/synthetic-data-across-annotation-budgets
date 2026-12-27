"""Index identity, source URL and family consistency checks."""
from pathlib import Path
from collections import Counter
import os, unittest
from analysis.synthesis import ROOT, read
from analysis.exhibits import clean, href, verify_appraisals

from analysis.fresh import output_dir
BASE = output_dir()


class Routes(unittest.TestCase):
    def test_encoding(self):
        self.assertEqual(clean("Fréchet R&D"), r"Fréchet R\&D")
        for url in ("https://example.org/s_n.pdf#page=33", "http://example.org/v#Tab9",
                    "https://example.org/doc%2Fv_2?q=a&k=b#fig", "https://a.b:443/~user"):
            self.assertEqual(href(url, 'text'), r'\href{'+url.replace('%',r'\%').replace('#',r'\#')+'}{text}')
        for url in ("javascript:alert(1)", "file:///here", "https:///v", "http://aa bad.com",
                    "https://u:p@a.b/v", "https://a.b/%0A", "https://a.b/%", "https://a.b/{x}",
                    "https://a.b/a\\input", "https://a.b/x\ny", "https://a.b/%XY", "https://a.b#x#y",
                    "https://a..b/s", "https://a.b:99999/f", "https://a.b/a^c"):
            with self.assertRaises(ValueError):
                href(url, 'text')

    def test_index(self):
        rows = read(BASE / 'study_index.csv')
        ledger = read('data/reports.csv')
        self.assertCountEqual([(x['report_id'],x['family'],x['title']) for x in rows],
                              [(x['report_id'],x['selection_study_id'],x['title']) for x in ledger])
        self.assertEqual([x['number'] for x in rows], [str(n+1) for n in range(len(ledger))])
        self.assertEqual(rows, sorted(rows,key=lambda x:(x['title'].casefold(), x['report_id'])))
        for design in 'ABC':
            counts = Counter(x['report_id'] for x in read(BASE / (design+'.csv')))
            self.assertTrue(all(int(x[design])==counts[x['report_id']] for x in rows))
            self.assertEqual(sum(counts.values()),sum(int(x[design]) for x in rows))
        tex = (BASE / 'study_index.tex').read_text(encoding='utf8')
        for x in rows:
            self.assertEqual(x['record_url'],x['source'])
            self.assertIn(x['evidence_url'],x['sources_read_or_recorded'].split('|'))
            self.assertIn(href(x['record_url'],clean(x['title'])),tex)
        self.assertEqual(tex.count(r'\href{'),2*len(rows))
        expected = {x['report_id']:x for x in read('provenance/r7/title_aliases.csv')}
        self.assertEqual({x['report_id']:x['title'] for x in rows if x['report_id'] in expected},
                         {key:r['title'] for key,r in expected.items()})

    def test_appraisals(self):
        a = read(BASE / 'A.csv')
        app = read('provenance/r6/family_appraisal.csv')
        verify_appraisals(app,a)
        for invalid in (app[:-1], app+[app[0]], [dict(app[0],series='0')]+app[1:]):
            with self.assertRaises(ValueError):
                verify_appraisals(invalid,a)
