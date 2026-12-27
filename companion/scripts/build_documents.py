"""Export the paper's generated tables and figure from a verified numerical run."""
from pathlib import Path
import argparse
import csv
import re
import sys

from snapshot import ROOT, results
from release import safe_path


def export(work, source):
    with (source / "claim_map.csv").open(encoding="utf8", newline="") as stream:
        ranked = {item["id"]: item["printed"] for item in csv.DictReader(stream)
                  if item["id"].startswith("ranked.")}
    with (ROOT / "provenance/coverage/queries.csv").open(encoding="utf-8-sig", newline="") as stream:
        selected = [r for r in csv.DictReader(stream)
                    if r["route"] == "ranked main search" and r["status"] == "returned"]
    fields = ("executed", "exact_request", "requested_limit", "captured")
    expected = {f"ranked.{r['query_id']}.{k}": r[k] for r in selected for k in fields}
    if len(expected) != 20 or ranked != expected:
        sys.exit("Ranked search claims disagree with the query record")
    rows = []
    for row in selected:
        scope = "CVF" if row["query_id"].startswith("R-CVF") else "arXiv"
        text = row["exact_request"]
        if re.search(r'[^a-zA-Z0-9 \-"]', text):
            sys.exit("Check TeX escaping for " + row["query_id"])
        text = re.sub(r'"(.*?)"', r'\\textquotedblleft{}\1\\textquotedblright{}', text)
        rows.append(scope + " & " + text + " & " + row["captured"] + r" \\")
    work = safe_path(work)
    work.mkdir(parents=True, exist_ok=True)
    displays = [f for f in source.iterdir() if f.suffix in {".tex", ".svg"}]
    out = {f.name: f.read_bytes() for f in displays}
    out["ranked.tex"] = ("\n".join(rows) + "\n").encode("utf8")
    for dest in work.iterdir():
        if dest.is_symlink() or not dest.is_file() or dest.name not in out or dest.read_bytes() != out[dest.name]:
            sys.exit("Use an empty display directory")
    for name, data in out.items():
        if not (work / name).exists():
            with (work / name).open('xb') as stream:
                stream.write(data)
    print(f"Verified {len(ranked)} search entries and exported {len(out)} display files to {work}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=ROOT / "build/reproduction")
    args = parser.parse_args()
    if safe_path(args.results) == ROOT / 'results':
        sys.exit('Use a fresh numerical replay.')
    results(args.results)
    export(ROOT / "build/displays", args.results)

