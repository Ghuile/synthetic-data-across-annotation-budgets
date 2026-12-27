"""Compare actual disk contents, including hidden and untracked entries."""
from pathlib import Path
import re

from release import ROOT, config, digest, hashes, json_object, link, safe_path


def verify(base, expected):
    required = set(expected)
    folders = {p.as_posix() for name in required for p in Path(name).parents if p.parts}
    seen = set()
    for folder, dirs, files in base.walk(on_error=raise_error):
        for name in dirs.copy() + files:
            path = folder / name
            key = path.relative_to(base).as_posix()
            if link(path):
                raise SystemExit('Link in inventory ' + key)
            if key in ('build', '.git') and name in dirs:
                dirs.remove(name)
                continue
            if name in dirs:
                if key not in folders:
                    raise SystemExit('Unexpected directory ' + key)
                continue
            if not path.is_file() or key not in required or digest(path) != expected[key]:
                raise SystemExit('Unexpected or changed file ' + key)
            seen.add(key)
    if seen != required:
        raise SystemExit('Missing files ' + str(sorted(required - seen)))


def raise_error(error):
    raise error


def results(folder):
    expected = json_object(ROOT / 'provenance/expected.json')
    if hashes(safe_path(folder)) != expected:
        raise SystemExit('Unexpected numerical output inventory')
    print(f'Verified {len(expected)} numerical outputs in {folder}')


def main():
    manifest = 'SOURCE_SNAPSHOT.json'
    record = json_object(ROOT / manifest)
    cfg = config(ROOT / 'config/release.yaml')
    if (set(record) != {'release', 'edition', 'excluded_self', 'sha256'}
            or record['excluded_self'] != manifest
            or any(record[k] != cfg[k] for k in ('release', 'edition'))):
        raise SystemExit('Snapshot identity mismatch')
    expected = record['sha256']
    if (manifest in expected or len({s.casefold() for s in expected}) != len(expected)
            or any(not re.fullmatch('[0-9a-f]{64}', h) for h in expected.values())):
        raise SystemExit('Invalid snapshot inventory')
    verify(ROOT, {**expected, manifest: digest(ROOT / manifest)})
    print(f'Verified {len(expected)} files against {manifest}')
    results(ROOT / 'results')


if __name__ == '__main__':
    main()
