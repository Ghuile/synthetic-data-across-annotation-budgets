"""The exploratory option changes only hash comparison."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from analysis.synthesis import ROOT
from scripts.release import config, output_path


class ReleaseGuards(unittest.TestCase):
    def test_unsafe_destination(self):
        for path in [ROOT, ROOT.parent, ROOT/'results', ROOT/'data/new', ROOT/'build/../data/overlap']:
            with self.subTest(path=path), self.assertRaises(SystemExit):
                output_path(path)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'out'
            path.with_name('out.run.json').write_bytes(b'reserve')
            with self.assertRaises(SystemExit):
                output_path(path)

    def test_exploratory_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'invalid.json'
            cfg = json.loads((ROOT/'config/release.yaml').read_bytes())
            for extra in [dict(edition='1.0.0-rc.8'), dict(edition='1.0.0-rc.9'),
                          dict(release='ICLAMP-R8-20261227'), dict(cutoff='2026-12-27'),dict(input='results/A.csv'),
                          dict(new_rule=True), dict(stress_pp=[1])]:
                path.write_text(json.dumps({**cfg,**extra}),encoding='utf8')
                with self.assertRaises(SystemExit):
                    config(path)
            proc = subprocess.run([sys.executable,'-B','scripts/reproduce.py','--exploratory',
                   '--config',str(path),'--output',str(path.parent/'run')],cwd=ROOT,capture_output=True)
            self.assertNotEqual(proc.returncode,0)
            self.assertIn(b'Wrong release.', proc.stderr)
            self.assertFalse((path.parent/'run').exists())
