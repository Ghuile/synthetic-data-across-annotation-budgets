"""Recalculate the coverage check from 35 paired scores and the primary results."""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from decimal import Decimal as D
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as fp:
        return list(csv.DictReader(fp))


def require(test, message):
    if not test:
        raise ValueError(message)


def classify(rows):
    groups = defaultdict(dict)
    for row in rows:
        key = row["key"]
        b = int(row["budget"])
        r, a = D(row["real"]), D(row["assisted"])
        require(b > 0 and b not in groups[key], f"Duplicate or invalid level in {key}")
        require(0 <= r <= 100 and 0 <= a <= 100, f"Scale error in {key}")
        require(a - r == D(row["change"]), f"Check difference in {key}")
        label = "gain" if a > r else "decline" if a < r else "tie"
        require(label == row["C"], f"Check sign in {key}")
        groups[key][b] = (r, a)
    out = []
    for key, points in sorted(groups.items()):
        target = points[max(points)][0]
        first = [min((b for b, pair in points.items() if pair[j] >= target),
                     default=None) for j in (0, 1)]
        real, assisted = first
        result = ("shortfall" if assisted is None else "smaller" if assisted < real
                  else "larger" if assisted > real else "same")
        out.append(dict(key=key, levels=len(points), target=target, real_min=real,
                        assisted_min=assisted, result=result,
                        uniform=int(all(a > r for r, a in points.values()))))
    return out


def counts(series):
    return Counter(x["result"] for x in series)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE.parent / "companion/results",
                        help="Primary results directory (stored or regenerated).")
    args = parser.parse_args()
    data = read(HERE / "external_grid.csv")
    require(len(data) == 35, "Expected 35 paired budgets")
    for item in data:
        if item["key"] == "L-NWPU-N-0":
            require(item["scope"] == "transductive" and item["study"] == "Liu", "Check NWPU")
        else:
            require(item["study"] == "CropCraft" and item["scope"] == "single_domain",
                    "Exclude pooled domains and rounded duplicate means")
    got = classify(data)
    # Compare every reported target, first pass and direction before pooling.
    expected = read(HERE / "first_passes.csv")
    full = [{k: "" if v is None else str(v) for k, v in row.items()} for row in got]
    require(full == expected, "Individual first passes differ from the reference file")
    crop = [x for x in got if x["key"].startswith("C-")]
    liu, = (x for x in got if x["key"] == "L-NWPU-N-0")
    require(len(crop) == 16 and all(x["levels"] == 2 for x in crop), "Incomplete domain grid")
    added = [x for x in crop if x["uniform"]]
    primary = [x for x in read(args.results / "current_members.csv")
               if x["scenario"] == "all" and x["design"] == "A"]
    grids = [x for x in read(args.results / "fixed_grid.csv") if x["scenario"] == "reference"]
    uniform = [x for x in grids if int(x["uniform"])]
    short = [x for x in uniform if int(x["levels"]) in (2, 3)]
    require(len({x["key"] for x in primary}) == len(primary), "Duplicate primary key")
    require(len({x["key"] for x in grids}) == len(grids), "Duplicate grid key")
    require({x["key"] for x in grids} <= {x["key"] for x in primary}, "Unknown grid")
    require((len(primary), len(grids), len(uniform), len(short)) == (244, 188, 112, 48),
            "Wrong reference sample")
    require((liu["real_min"], liu["assisted_min"], liu["target"]) == (50, 20, D("64.10")),
            "Check the NWPU example")
    faster = [x["key"] for x in added if x["result"] == "smaller"]
    require(len(added) == 10 and len(faster) == 3 and all(k.startswith("C-M-S-") for k in faster),
            "Check transfer outcomes")
    print("Liu, reported NWPU budgets (%), real / assisted:", liu["real_min"], liu["assisted_min"])
    print("CropCraft, uniformly improving series with earlier passes:", ", ".join(faster))
    print("Measure                                      Retrieved     Equal updates")
    for label, base, extra, outcome, pair in [
        ("Earlier passes, all series", primary, crop, "smaller", (65, 68)),
        ("Ties, uniform gains", uniform, added, "same", (69, 76)),
        ("Ties, uniform gains at 2 or 3 budgets", short, added, "same", (48, 55)),
    ]:
        a, b = counts(base)[outcome], counts(base + extra)[outcome]
        require((a, b) == pair, f"Unexpected total for {label}")
        before, after = f"{a}/{len(base)}", f"{b}/{len(base) + len(extra)}"
        print(f"{label:<43} {before:>9} {after:>17}")
    print("Sensitivity check passed. The 300-report sample is unchanged.")


if __name__ == "__main__":
    main()
