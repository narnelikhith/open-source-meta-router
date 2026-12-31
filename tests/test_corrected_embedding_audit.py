"""No model downloads or real inference in these regression tests."""
import copy
import numpy as np
import pytest
from src import audit_corrected_embeddings as c
from src import audit_embeddings as a


def test_corrected_plan_is_deterministic():
    parent, old, revised, new, concepts, changes, manifest = c.plan()
    assert parent["dataset_sha256"] == c.PARENT_SHA
    assert revised["dataset_sha256"] == c.EXPECTED_SHA
    assert {k: len(v) for k, v in changes.items()} == c.EXPECTED_CHANGED
    assert {new["full"][i]["intent_id"] for i in changes["full"]} == {"INT142"}
    assert set(manifest["changed_intent_ids"]) == {"INT023", "INT142"}
    assert old["instruction"] == new["instruction"]
    assert old["payload"] == new["payload"]
    assert len(concepts) == 136


def test_only_revised_text_encoded():
    old = [{"id": "a", "text": "one"}, {"id": "b", "text": "two"}]
    new = copy.deepcopy(old)
    new[1]["text"] = "three"
    v = np.eye(2, dtype=np.float32)
    n = np.array([2, 3], dtype=np.int64)
    calls = []
    def fake_encode(texts):
        calls.extend(texts)
        return np.array([[1, 0]], dtype=np.float32), np.array([4], dtype=np.int64)
    w, lengths, changed = c.update_view(old, new, v, n, 2, fake_encode)
    assert calls == ["three"] and changed == [1]
    assert np.array_equal(w[0], v[0])
    assert np.array_equal(w[1], [1, 0]) and lengths.tolist() == [2, 4]
    assert np.array_equal(v, np.eye(2)) and n.tolist() == [2, 3]
    w, lengths, changed = c.update_view(old, old, v, n, 2, fake_encode)
    assert changed == [] and calls == ["three"]
    assert not np.shares_memory(w, v) and not np.shares_memory(lengths, n)


@pytest.mark.parametrize("new", [
    [{"id": "b", "text": "two"}, {"id": "a", "text": "one"}],
    [{"id": "a", "text": "one"}],
    [{"id": "a", "text": "one", "split": "test"}, {"id": "b", "text": "two"}],
])
def test_view_metadata_must_match(new):
    with pytest.raises(ValueError):
        c.changed_indices([{"id": "a", "text": "one"}, {"id": "b", "text": "two"}], new)


@pytest.mark.parametrize("field", ["runtime_versions", "model_file_sha256", "python", "platform"])
def test_runtime_binding(field):
    identity = dict(runtime_versions={"numpy": "2"}, model_file_sha256={"model": "x"},
                    python="3", platform="Windows")
    c.compatible_runtime(identity, {"numpy": "2"}, {"model": "x"}, "3", "Windows")
    bad = dict(identity)
    bad[field] = "different"
    with pytest.raises(ValueError):
        c.compatible_runtime(bad, {"numpy": "2"}, {"model": "x"}, "3", "Windows")


def toy_pair(i, j, score, priority, candidate):
    return dict(intents=[i,j], splits=["train","val"], tasks=["chat","chat"],
                max_full_score=score, matched_scores={"en":score},
                views={"english":score}, max_payload_score=None,
                translation_payload=False, concept=False, priority=priority,
                original_full=candidate)


def test_comparison_preserves_reference_only_context_and_historical_priority():
    old = [toy_pair("INT023","INT099",.9,"P1",True),
           toy_pair("INT099","INT142",.9,"P2",True)]
    new = copy.deepcopy(old)
    new[1].update(max_full_score=.4, matched_scores={"en":.4},
                  views={"english":.4}, priority="P4", original_full=False)
    s = dict(original_threshold_diagnostic_only=.8, priority_counts={"P1":1,"P2":1})
    r = c.compare_queues(s, old, dict(s,priority_counts={"P1":1,"P4":1}), new,
                         {"changed_intent_ids":["INT023","INT142"],"dataset_sha256":c.EXPECTED_SHA})
    assert r["confirmed_leakage_count"] is None
    assert r["parent_priority_context_count"] == 2
    assert r["fixed_parent_threshold_changes"]["removed"] == [["INT099","INT142"]]
    assert not r["all_pairs"][0]["encoded_text_changed"]
    assert all(x["parent_priority_retained_for_review"] for x in r["all_pairs"])
    new[0]["max_full_score"] = .1
    with pytest.raises(ValueError, match="unchanged input"):
        c.compare_queues(s, old, s, new,
                         {"changed_intent_ids":["INT023","INT142"],"dataset_sha256":c.EXPECTED_SHA})


def test_bad_new_vector_rejected():
    old=[{"id":"a","text":"one"}]
    with pytest.raises(ValueError,match="normalization"):
        c.update_view(old,[{"id":"a","text":"two"}],
                      np.array([[1,0]],dtype=np.float32),np.array([2],dtype=np.int64),2,
                      lambda _: (np.zeros((1,2),dtype=np.float32),np.array([2],dtype=np.int64)))
