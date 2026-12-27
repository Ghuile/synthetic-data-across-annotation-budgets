"""Calculate from supplied evidence, then compare outputs and run tests."""
from pathlib import Path
from time import perf_counter
import argparse
import datetime
import os
import platform
import subprocess
import sys
import tempfile

from release import ROOT, config, digest, hashes, json_object, link, output_path

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT))
from analysis.synthesis import analysis, save


def input_hashes():
    roots = ('config','data','analysis','scripts','tests','provenance')
    files = {}
    for name in roots:
        for path in sorted((ROOT / name).rglob('*')):
            if link(path):
                sys.exit('Unexpected link in inputs')
            if path.is_file() and path.suffix != '.pyc' and path != ROOT/'provenance/expected.json':
                files[path.relative_to(ROOT).as_posix()] = digest(path)
    return files


def main():
    if not __debug__:
        sys.exit('Run without -O or PYTHONOPTIMIZE.')
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--exploratory', action='store_true', help='Skip release hash comparison.')
    args = parser.parse_args()
    start = perf_counter()
    cfg = config(args.config)
    if not args.exploratory and args.config.resolve() != ROOT/'config/release.yaml':
        sys.exit('Use the release configuration.')
    out = output_path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    inputs = input_hashes()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    for key in ('PYTHONPATH', 'PYTHONOPTIMIZE', 'R1_TEST_OUTPUT', 'ICLAMP_FRESH_OUTPUT'):
        env.pop(key, None)

    def run(*arguments):
        subprocess.run([sys.executable, '-B', *arguments], cwd=ROOT, env=env, check=True)

    print('Checking historical coverage and sample frame', flush=True)
    run('provenance/coverage/verify_coverage.py')
    with tempfile.TemporaryDirectory(dir=out.parent, prefix='review-') as tmpdir:
        tmp = Path(tmpdir)
        print('Reconstructing trajectories, pairs, bundles and sensitivities', flush=True)
        stats = analysis(cfg, tmp)
        actual = hashes(tmp)
        if args.exploratory:
            print('Exploratory outputs. No release hash comparison.', flush=True)
            changes = None
        else:
            expected = json_object(ROOT/'provenance/expected.json')
            changes = sorted(k for k in set(actual) | set(expected) if actual.get(k) != expected.get(k))
            if changes:
                sys.exit('Unexpected output hashes ' + str(changes))
        env.update(R1_TEST_OUTPUT=str(tmp), ICLAMP_FRESH_OUTPUT=str(tmp))
        print('Testing newly computed files in', tmp, flush=True)
        run('-m', 'unittest', 'discover', '-s', 'tests', '-v')
        if hashes(tmp) != actual or input_hashes() != inputs:
            sys.exit('Input or output changed during verification.')
        output_path(out)
        out.mkdir()
        for file in tmp.iterdir():
            file.replace(out/file.name)
    for pop in ('practical','comparable','strict'):
        print(pop, ', '.join(k+' '+str(stats[pop][k]['n'])+'/'+str(stats[pop][k]['families']) for k in 'ABC'))
    elapsed = round(perf_counter()-start, 3)
    save(out.parent, out.name+'.run.json', dict(
        release=cfg['release'], edition=cfg['edition'], platform=platform.platform(),
        python=platform.python_version(), command=[sys.executable,'-B','scripts/reproduce.py',*sys.argv[1:]],
        config_sha256=digest(args.config), seconds=elapsed, analysis_input_sha256=inputs,
        output_sha256=actual, changes=changes, status='exploratory' if args.exploratory else 'strict checks passed',
        clock_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
    print(len(actual), 'outputs.', 'Exploratory.' if args.exploratory else '0 changes.', elapsed, 'seconds.')


if __name__ == '__main__':
    main()
