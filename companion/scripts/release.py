"""Fixed protocol and filesystem boundaries for numerical replay."""
from pathlib import Path
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[1]
CONFIG = {
    'release': 'ICLAMP-R8-20261227-B', 'edition': '1.0.0-rc.10',
    'updated': '2026-12-27', 'cutoff': '2026-12-09',
    'target': 'largest_positive_real_budget', 'relax_pp': ['0.5', '1'],
    'stress_pp': ['0', '0.05', '0.10', '0.15', '0.25', '0.50', '1.00'],
    'filter_scenario': 'lin-VOC-1111', 'input': 'data/grid_observations.csv',
    'repository': 'https://github.com/Ghuile/synthetic-data-and-real-annotation-budgets',
    'title': 'Synthetic Data Across Annotation Budgets'
}


def json_object(path):
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError('Duplicate JSON key in ' + str(path))
        return result
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def config(path):
    if json_object(path) != CONFIG:
        raise SystemExit('Wrong release. Use the exact configuration and schema.')
    return CONFIG.copy()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def link(path):
    return path.is_symlink() or path.is_junction()


def safe_path(path):
    # Check original path components before resolving through possible links.
    if '..' in path.parts or str(path).startswith(('\\\\', '//')):
        raise SystemExit('Unsafe directory path')
    absolute = path.absolute()
    for p in (*absolute.parents, absolute):
        if link(p) or p.name.endswith((' ', '.')) or ':' in p.name:
            raise SystemExit('Unsafe directory component')
    return absolute.resolve()


def output_path(path):
    path = safe_path(path)
    if path == ROOT or path in ROOT.parents or (ROOT in path.parents and ROOT/'build' not in path.parents):
        raise SystemExit('Use build/<run> or a new directory outside the repository.')
    log = path.with_name(path.name + '.run.json')
    if path.exists() or log.exists() or link(log):
        raise SystemExit('Choose a new directory and run log.')
    return path


def hashes(folder):
    found = {}
    for path in sorted(folder.iterdir()):
        if not path.is_file() or link(path) or not re.fullmatch(r'[\w.-]+\.(?:csv|json|svg|tex)', path.name):
            raise SystemExit('Expected flat numerical output files')
        found[path.name] = digest(path)
    if not found:
        raise SystemExit('Empty output inventory')
    return found
