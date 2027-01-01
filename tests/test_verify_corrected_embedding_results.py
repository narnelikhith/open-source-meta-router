import json

import numpy as np
import pytest

from src.verify_corrected_embedding_results import (
    EVIDENCE, equal_report, verify_reuse,
)
from src import audit_corrected_embeddings as c
from src.consolidate_dataset import canonical_digest, read_json


def test_report_comparison_tolerates_only_roundoff():
    equal_report({"rows": [{"score": .9, "id": "a"}]},
                 {"rows": [{"score": .9 + 1e-12, "id": "a"}]})


@pytest.mark.parametrize("actual, expected", [
    ({"score": .9}, {"score": .8}),
    ({"id": "a"}, {"id": "b"}),
    ({"ids": [1, 2]}, {"ids": [1]}),
    ({"verdict": None}, {"verdict": False}),
    ({"n": 1}, {"n": True}),
    ({"a": .9}, {"a": .9, "b": 1}),
])
def test_report_comparison_rejects_changes(actual, expected):
    with pytest.raises(ValueError):
        equal_report(actual, expected)


def test_exact_vector_reuse():
    old = np.eye(3, dtype=np.float32)
    new = old.copy()
    new[1] = [1, 0, 0]
    counts = np.array([3, 3, 4])
    assert verify_reuse(old, new, counts, counts, [1]) == 2
    with pytest.raises(ValueError):
        verify_reuse(old, new, counts, counts, [2])
    changed_lengths = counts.copy()
    changed_lengths[0] += 1
    with pytest.raises(ValueError):
        verify_reuse(old, new, counts, changed_lengths, [1])


def test_published_evidence_snapshot_and_scope():
    e = read_json(EVIDENCE)
    assert e["dataset_sha256"] == c.EXPECTED_SHA
    assert e["parent_dataset_sha256"] == c.PARENT_SHA
    assert e["vectors_verified"] == sum(e["view_counts"].values()) == 1740
    assert e["exact_parent_reuse"] + e["changed_vectors"] == 1740
    assert sum(e["priority_counts"].values()) == 6408
    assert e["priority_pairs_same_ids_and_priorities"] == 414
    assert e["confirmed_leakage_count"] is None
    assert not e["dataset_frozen"] and not e["independent_human_verification"]
    controls = {x["intent_id"]: x for x in map(json.loads, c.DATASET.read_text(
        encoding="utf-8").splitlines()) if x["language"] == "en"}
    notes = e["targeted_payload_assessments"] + e["revised_control_assessments"]
    assert len(notes) == 16 and len({tuple(x["intents"]) for x in notes}) == 16
    for x in notes:
        assert x["control_sha256"] == [canonical_digest(controls[i]) for i in x["intents"]]
        assert x["leakage_verdict"] == "unadjudicated"
