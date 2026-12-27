"""Require explicit fresh test inputs, even during direct unittest discovery."""
from pathlib import Path
import os


def output_dir():
    paths = [os.environ.get(key) for key in ('R1_TEST_OUTPUT', 'ICLAMP_FRESH_OUTPUT')]
    if not all(paths):
        raise ValueError('Use scripts/reproduce.py to supply both fresh output paths')
    if any(Path(p).is_symlink() or Path(p).is_junction() for p in paths):
        raise ValueError('Linked test folder')
    a, b = (Path(p).resolve() for p in paths)
    stored = Path(__file__).resolve().parents[1] / 'results'
    if a != b or a == stored.resolve() or not a.is_dir():
        raise ValueError('Expected one fresh output directory')
    for name in ('A.csv', 'B.csv', 'C.csv', 'claims.json', 'claim_map.csv'):
        path = a / name
        if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
            raise ValueError('Required fresh file missing or invalid ' + name)
    return a
