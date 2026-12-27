"""Run the published calculations from this repository, with no package installs."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "companion"


def stop(reason):
    raise SystemExit(reason)


def check_files():
    manifest = ROOT / "SHA256SUMS.txt"
    if not manifest.is_file() or manifest.is_symlink():
        stop("Missing regular SHA256SUMS.txt. Extract the whole repository again.")
    seen = set()
    for line in manifest.read_text(encoding="utf-8").splitlines():
        digest, _, name = line.partition("  ")
        parts = name.split("/")
        if (not re.fullmatch("[0-9a-f]{64}", digest)
                or not re.fullmatch(r"[\w./-]+", name)
                or name.casefold() in seen or set(parts) & {"", ".", ".."}):
            stop("Unexpected entry in SHA256SUMS.txt.")
        seen.add(name.casefold())
        path = ROOT
        for part in parts:
            path = path / part
            if path.is_symlink() or path.is_junction():
                stop("Use a regular extracted folder. Link found in " + name)
        if not path.is_file():
            stop("Missing file: " + name + ". Extract the full download again.")
        with path.open("rb") as fp:
            actual = hashlib.file_digest(fp, "sha256").hexdigest()
        if actual != digest:
            stop("Changed file: " + name + ". Use an unmodified download.")
    if len(seen) != 297:
        stop("Incomplete checksum list. Extract the whole repository again.")
    print(f"Verified {len(seen)} files including the supplement.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="Check the download and stored results without a new calculation.")
    args = parser.parse_args()
    if platform.python_implementation() != "CPython" or sys.version_info[:3] != (3, 13, 0):
        stop("Use CPython 3.13.0. See docs/replay.md for version checks.")
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        stop("Use standard Python without -O and unset PYTHONOPTIMIZE.")
    env = dict(os.environ, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    for name in ("PYTHONPATH", "R1_TEST_OUTPUT", "ICLAMP_FRESH_OUTPUT"):
        env.pop(name, None)

    def run(script, *options):
        command = [sys.executable, "-B", "scripts/" + script + ".py", *options]
        result = subprocess.run(command, cwd=DATA, env=env)
        if result.returncode:
            stop("Stopped at " + script + ". See the message above and docs/replay.md.")

    check_files()
    run("snapshot")
    if args.check:
        print("Check complete. No results were recalculated.")
        return
    build = DATA / "build"
    if build.exists() or build.is_symlink() or build.is_junction():
        stop("Existing companion/build found. Keep your work and use a new extraction.")
    print("Recalculating the review. This may take a few minutes.", flush=True)
    run("reproduce", "--config", "config/release.yaml", "--output", "build/reproduction")
    run("crosscheck")
    run("build_documents")
    sensitivity = [sys.executable, "-B", "sensitivity/check.py",
                   "--results", "companion/build/reproduction"]
    if subprocess.run(sensitivity, cwd=ROOT, env=env).returncode:
        stop("Sensitivity check failed. See sensitivity/README.md.")
    run("snapshot")
    check_files()
    print("Replay complete. All 114 outputs match. See companion/build/reproduction/.")


if __name__ == "__main__":
    main()
