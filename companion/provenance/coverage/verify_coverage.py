"""Check the packaged identification counts and E8 draw without queries or live sources."""
from collections import Counter
from pathlib import Path
import csv
import hashlib
import json


HERE = Path(__file__).resolve().parent


def table(name):
    with (HERE / (name + ".csv")).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def obj(name):
    return json.loads((HERE / (name + ".json")).read_text(encoding="utf-8"))


def check():
    flow = obj("flow")
    queries = {r["query_id"]: r for r in table("queries")}
    records, reports = table("discovery"), table("screening")
    assert len({r["record_id"] for r in records}) == len(records)
    assert all(r["query_id"] in queries for r in records)
    assert len({r["report_id"] for r in reports}) == len(reports)
    assert {r["report_id"] for r in records if r["report_id"]} == {r["report_id"] for r in reports}
    assert all(r["record_id"] in {x["record_id"] for x in records} for r in reports)
    hits = Counter(r["query_id"] for r in records)
    assert all(hits[k] == int(q["captured"]) for k, q in queries.items()
               if q["route"] in ("ranked discovery", "targeted ranked lookup",
                                 "targeted segmentation search", "official proceedings titles")
               or q["route"] == "ranked main search" and q["status"] == "returned")
    counted = [r for r in records if r["in_discovery"] == "1"]
    assert len(counted) == flow["updated_discovery_records"]
    assert sum(r["date"] != flow["update_date"] for r in counted) == flow["original_discovery_records"]
    assert sum(r["record_type"] == "retrospective link only" for r in records) == flow["unlinked_exact_title_retrievals"]
    assert len(reports) == flow["updated_candidates"]
    assert Counter(r["decision"] for r in reports) == flow["updated_screening"]
    assert Counter(r["historical_decision"] for r in reports if r["historical_decision"]) == flow["original_screening"]
    assert Counter(r["full_text_category"] for r in reports if r["decision"] == "full_text_excluded") == flow["full_text_primary_exclusion_crosswalk"]
    assert Counter(r["preparation_status"] for r in reports if r["decision"] == "included") == flow["preparation"]
    assert sum(r["decision"] in ("included", "full_text_excluded") for r in reports) == flow["full_text_assessed"]
    assert len({r["retained_report"] for r in reports if r["retained_report"]}) == flow["reports"]
    assert len({r["family"] for r in reports if r["family"]}) == flow["families"]
    assert {r["report_id"]:r["decision"] for r in table("recovery")} == {
        r["report_id"]: r["decision"] for r in reports if r["historical_decision"] == "report_not_retrieved"}
    for venue, n in (("CVPR 2024", 2885), ("ECCV archive", 48699)):
        windows = [r for r in table("archive_windows") if r["platform"] == venue]
        assert {i for r in windows for i in range(int(r["first"]), int(r["last"]) + 1)} == set(range(n))

    trial = obj("sample_replay")
    eligible = {r["family_id"]: sorted(r["ordered_outcome_ids"].split("|"))
                for r in table("historical_sample_frame") if r["disposition"] == "eligible"}
    counter = trial["initial_state"]["counter"]
    seed = trial["initial_state"]["seed_utf8"].encode()

    def draw(n):
        nonlocal counter
        while True:
            digest = hashlib.sha256(seed + b"\0" + counter.to_bytes(8, "big")).digest()
            counter += 1
            h = int.from_bytes(digest, "big")
            if h < (2**256 // n) * n:
                return h % n

    sample = table("sample_checks")
    parent = sorted(eligible)
    families = [parent.pop(draw(len(parent))) for _ in sample]
    outcomes = [eligible[f][draw(len(eligible[f]))] for f in families]
    assert counter == trial["terminal_counter"]
    assert families == trial["sampled_family_sequence"] == [r["family_id"] for r in sample]
    assert outcomes == trial["sampled_outcome_sequence"] == [r["outcome_id"] for r in sample]
    edits = table("metadata_corrections")
    assert {r["correction_id"] for r in edits} == {r["correction_ids"] for r in sample if r["correction_ids"]}
    assert all(r["verified_matches"] == r["expected_matches"] and "score" not in r["field"] for r in edits)
    assert sum(int(r["verified_matches"]) for r in edits) == trial["projected_field_edits"]
    assert sum(bool(r["correction_ids"]) for r in sample) == trial["distinct_corrected_sample_outcomes"]
    print("Coverage flow, venue windows, historical sample draw and metadata totals agree.")


if __name__ == "__main__":
    check()
