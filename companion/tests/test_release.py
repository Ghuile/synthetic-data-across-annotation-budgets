"""Check the test input and release ID even when the stored results are present."""
from pathlib import Path
import json, os, subprocess, sys, tempfile, unittest

ROOT = Path(__file__).resolve().parents[1]
from analysis.fresh import output_dir
BASE = output_dir()


class Release(unittest.TestCase):
    def test_wrong_release(self):
        with tempfile.TemporaryDirectory() as temp:
            config = json.loads((ROOT / 'config/release.yaml').read_bytes())
            config['release'] = 'wrong'
            path = Path(temp) / 'wrong.json'
            path.write_text(json.dumps(config), encoding='utf8')
            result = subprocess.run(
                [sys.executable, '-B', 'scripts/reproduce.py', '--config', str(path),
                 '--output', str(Path(temp) / 'out')], cwd=ROOT, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b'Wrong release.', result.stderr)
            self.assertFalse((Path(temp) / 'out').exists())

    def test_release_and_output_selection(self):
        if 'ICLAMP_FRESH_OUTPUT' in os.environ:
            expected = Path(os.environ['ICLAMP_FRESH_OUTPUT']).resolve()
            self.assertNotEqual(expected, (ROOT / 'results').resolve())
            self.assertEqual(BASE.resolve(), expected)
            for name, module in tuple(sys.modules.items()):
                if name.split('.')[-1].startswith('test_') and hasattr(module, 'BASE'):
                    self.assertEqual(Path(module.BASE).resolve(), expected, name)
        config = json.loads((ROOT / 'config/release.yaml').read_bytes())
        self.assertEqual(json.loads((BASE / 'claims.json').read_bytes())['release'], config['release'])
