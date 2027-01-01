"""Regression tests for evidence scope; no private cache or runtime required."""
import copy
import json

import pytest
from src import adjudicate_semantic_pairs as a
from src.consolidate_dataset import canonical_digest, digest, read_json


def fake_queue():
    rows = []
    for tier, offset in (("P3", 100), ("P4", 200)):
        for i in range(32):
            rows.append({"intents": [f"INT{offset+i}", f"INT{offset+i+1}"],
                         "priority": tier, "tasks": ["math", "math" if i % 2 else "chat"],
                         "views": {"english": i/100}})
    return rows


def test_sample_is_stable_and_stratified():
    rows = fake_queue()
    x = a.sample_lower(rows)
    assert x == a.sample_lower(list(reversed(rows)))
    assert len(x) == 40
    for tier in ("P3", "P4"):
        subset = [x[tuple(r["intents"])] for r in rows
                  if r["priority"] == tier and tuple(r["intents"]) in x]
        assert subset.count("highest_english_score") == 8
        assert subset.count("hash_same_task") == 6
        assert subset.count("hash_different_task") == 6


def test_inadequate_sample_fails_closed():
    with pytest.raises(ValueError):
        a.sample_lower(fake_queue()[:10])


def fixture():
    controls = {"A": {"text": "Find x"}, "B": {"text": "Find y"}}
    selected = {("A", "B")}
    config = {"control_requirements": {
        k: {"control_sha256": canonical_digest(v), "requirement": v["text"]}
        for k, v in controls.items()},
        "reviewed_pairs": [{"intents": ["A", "B"], "relationship": "distinct_requirements"}]}
    return config, selected, controls


def test_complete_bound_roster():
    c, selected, controls = fixture()
    pairs, req = a.validate_decisions(c, selected, controls)
    assert set(pairs) == selected and set(req) == {"A", "B"}


@pytest.mark.parametrize("change", ["missing", "duplicate", "unknown", "stale", "blank", "missing_control"])
def test_invalid_roster_rejected(change):
    c, selected, controls = fixture()
    if change == "missing":
        c["reviewed_pairs"].clear()
    elif change == "duplicate":
        c["reviewed_pairs"].append(copy.deepcopy(c["reviewed_pairs"][0]))
    elif change == "unknown":
        c["reviewed_pairs"][0]["intents"] = ["A", "C"]
    elif change == "stale":
        controls["A"]["text"] = "Different task"
    elif change == "blank":
        c["control_requirements"]["A"]["requirement"] = " "
    else:
        del c["control_requirements"]["B"]
    with pytest.raises(ValueError):
        a.validate_decisions(c, selected, controls)


def test_published_scope_and_fingerprints():
    config = read_json(a.CONFIG)
    e = read_json(a.VERIFICATION)
    r = read_json(a.OUTPUT)
    assert r["dataset_sha256"] == e["dataset_sha256"] == digest(a.DATASET.read_bytes())
    assert r["queue_file_sha256"] == e["corrected_report_file_sha256"]["review_queue"]
    assert r["adjudication_config_sha256"] == canonical_digest(config)
    assert r["priority_pair_count"] == 414 and r["lower_priority_sample_count"] == 40
    assert len(r["pairs"]) == len({tuple(p["intents"]) for p in r["pairs"]}) == 454
    assert sum(r["priority_relationship_counts"].values()) == 414
    assert sum(r["lower_sample_relationship_counts"].values()) == 40
    assert r["priority_pairs_with_targeted_variant_observation"] == 13
    assert r["priority_pairs_without_new_variant_observation"] == 401
    assert r["targeted_variant_record_count"] == 210
    assert r["unreviewed_cross_split_control_pairs"] == 5954
    assert r["confirmed_leakage_count"] is None
    assert not r["dataset_frozen"] and not r["independent_human_verification"]
    groups = {}
    for row in map(json.loads, a.DATASET.read_text(encoding="utf-8").splitlines()):
        groups.setdefault(row["intent_id"], []).append(row)
    controls = {k: next(x for x in v if x["language"] == "en") for k,v in groups.items()}
    contexts = {k: canonical_digest(sorted(v,key=lambda x:x["prompt_id"])) for k,v in groups.items()}
    for p in r["pairs"]:
        assert p["leakage_verdict"] == "unadjudicated"
        assert p["intent_context_sha256"] == [contexts[i] for i in p["intents"]]
        assert p["control_sha256"] == [canonical_digest(controls[i]) for i in p["intents"]]
        assert p["control_reference_sha256"] == [canonical_digest(controls[i]["reference"]) for i in p["intents"]]
    sample = {k: sum(x["priority"]==k for x in r["pairs"]) for k in ("P1","P2","P3","P4")}
    assert sample == {"P1":189,"P2":225,"P3":20,"P4":20}
    assert all(x["status"]=="deferred_no_edit" for x in r["deferred_linguistic_followup"])


def test_strong_skill_overlap_is_not_duplicate_clearance():
    e = read_json(a.OUTPUT)
    p = {tuple(x["intents"]):x for x in e["pairs"]}
    for k in [("INT061","INT150"),("INT125","INT131"),("INT064","INT118")]:
        x = p[k]
        assert x["skill_family_risk"] is True
        assert x["control_disposition"] == "related_distinct_controls"
        assert x["variant_scope"] == "targeted_all_ten_forms_per_intent"
        assert x["leakage_verdict"] == "unadjudicated"
    for k in [("INT030","INT102"),("INT035","INT107"),("INT102","INT105")]:
        x = p[k]
        assert x["screening_evidence"]["payload_candidate"]
        assert x["variant_scope"] == "targeted_all_ten_forms_per_intent"
        assert x["leakage_verdict"] == "unadjudicated"
