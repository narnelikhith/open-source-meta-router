import copy
import json
import math
from pathlib import Path

import pytest

from src.audit_quality import (
    DATASET, EXPECTED_SHA, CONCEPTS, FINDINGS, PAIR_REVIEW, REVIEW, V3, V4, V5,
    context_fingerprints, correction_manifest, embedding_candidates, groups,
    history_state, index, main, public_history, reconcile_annotations, screen,
    semantic_candidates,
)
from src.consolidate_dataset import canonical_digest, digest, read_json
from src.review_dataset import _json_hash, _source_row, load_dataset


@pytest.fixture(scope="module")
def rows():
    return load_dataset(DATASET)[0]


def test_public_reports_reproduce_read_only():
    before = DATASET.read_bytes()
    assert digest(before) == EXPECTED_SHA
    assert main(["--check"]) == 0
    assert DATASET.read_bytes() == before


def test_full_group_screen_coverage(rows):
    concepts = read_json(CONCEPTS)
    report = screen(rows, concepts)
    assert len(report) == 150
    variants = [v for g in report for v in g["variants"]]
    assert len(variants) == len({v["prompt_id"] for v in variants}) == 1500
    assert all(len(g["variants"]) == 10 for g in report)
    assert {v["prompt_id"]:v["record_sha256"] for v in variants} == {
        r["prompt_id"]:canonical_digest(r) for r in rows}
    assert all(v["automated_schema_valid"] for v in variants)
    assert all(v["grammar_naturalness"] == "not_fully_assessed" for v in variants)
    flags = [v for v in variants if v["flags"]]
    assert len(flags) == 6
    assert all(v["prompt_id"].startswith("INT044_") for v in flags)


def test_public_history_preserves_version_bound_coverage(rows):
    report = public_history(rows)
    v3,v4,v5 = report["history"]
    assert v3["identity_counts"] == {"identical_record_and_context":430,
                                     "changed_record":63,"changed_intent_context":107}
    assert v4["identity_counts"] == {"identical_record_and_context":580,
                                     "changed_record":2,"changed_intent_context":18}
    assert v5["identity_counts"] == {"identical_record_and_context":600}
    assert len(v3["unchanged_accepted_ledger_ids"]) == 130
    assert report["current_fingerprint_bound_independent_human_reviews"] == 0
    assert report["current_fingerprint_bound_ai_assisted_reviews_in_public_evidence"] == 0


def test_concept_candidates_are_cross_split_not_just_text_overlap(rows):
    report = semantic_candidates(rows,read_json(CONCEPTS),read_json(PAIR_REVIEW))
    assert report["cross_split_intent_pairs"] == 6408
    assert report["candidate_count"] == 136
    assert report["targeted_ai_assisted_pair_assessments"] == 15
    assert report["confirmed_leakage_count"] is None
    for pair in report["candidate_pairs"]:
        assert pair["splits"][0] != pair["splits"][1]
        assert pair["shared_concepts"]
    assert any(p["intents"] == ["INT061","INT150"] for p in report["candidate_pairs"])


def test_concept_missing_or_invalid_pair_rejected(rows):
    c = read_json(CONCEPTS)
    with pytest.raises(ValueError,match="coverage"):
        semantic_candidates(rows,c[:-1])
    with pytest.raises(ValueError,match="not in cross-split"):
        semantic_candidates(rows,c,[{"intents":["INT006","INT006"]}])


def test_proposals_do_not_change_dataset(rows):
    before = DATASET.read_bytes()
    findings = read_json(FINDINGS)
    manifest = correction_manifest(rows,findings)
    assert manifest["status"] == "proposals_only_not_applied"
    assert len(manifest["findings"]) == 9
    assert sum(len(f["proposals"]) for f in manifest["findings"]) == 17
    assert DATASET.read_bytes() == before
    findings[0]["edits"][0]["before"] = "tampered"
    with pytest.raises(ValueError,match="Stale"):
        correction_manifest(rows,findings)


def test_celsius_boundary_demonstrates_ambiguity(rows):
    source = index(rows)["INT142_en_english"]["reference"]
    # The exact pinned reference, not arbitrary model-generated code.
    assert source == "def celsius_to_fahrenheit(c):\n    return 9 * c / 5 + 32\n"
    proposed = read_json(FINDINGS)[0]["edits"][0]["after"]
    assert proposed == "def celsius_to_fahrenheit(c):\n    return c / 5 * 9 + 32\n"
    old, new = {},{}
    exec(source,old)
    exec(proposed,new)
    for c in (5e307,-5e307):
        assert math.isinf(old["celsius_to_fahrenheit"](c))
        assert math.isclose(new["celsius_to_fahrenheit"](c),c*1.8)
    for c in (-40,0,100):
        assert math.isclose(new["celsius_to_fahrenheit"](c),old["celsius_to_fahrenheit"](c))


@pytest.mark.parametrize("field", ["text","reference","split","difficulty","provenance"])
def test_context_invalidates_even_unchanged_sibling(rows,field):
    old = rows[:10]
    new = copy.deepcopy(old)
    new[1][field] = "different"
    a,b = index(old),index(new)
    assert history_state(a,b,context_fingerprints(old),context_fingerprints(new),old[0]["prompt_id"]) == "changed_intent_context"
    assert history_state(a,b,context_fingerprints(old),context_fingerprints(new),old[1]["prompt_id"]) == "changed_record"


def make_annotation(path,pid,**overrides):
    source,sha=load_dataset(path)
    old=index(source)
    row=old[pid]
    ann=dict(annotation_id="test_annotation",prompt_id=pid,intent_id=row["intent_id"],
             dataset_fingerprint=sha,dataset_version=path.stem,schema_version=2,
             reviewer_id="REV_999",review_type="ai_assisted",timestamp="2026-12-31T00:00:00+00:00",
             source_row_fingerprint=_json_hash(_source_row(row,old)),
             grammar_quality="pass",naturalness_quality="pass",script_correctness="pass",
             semantic_equivalence="not_applicable" if row["language"]=="en" else "pass",
             english_control_id=row["source_prompt_id"],
             reference_correctness="not_applicable" if row["reference"] is None else "pass",
             overall_assessment="accept")
    ann.update(overrides)
    return ann


def review_file(tmp_path,annotations):
    path=tmp_path/"annotations.jsonl"
    path.write_text("".join(json.dumps(a)+"\n" for a in annotations),encoding="utf-8")
    return path


def test_unchanged_historical_is_never_current_coverage(rows,tmp_path):
    a=make_annotation(V4,"INT006_en_english")
    report=reconcile_annotations(rows,[V4,DATASET],[review_file(tmp_path,[a])])
    assert report["historical_or_current_unchanged_accept_candidates"] == {"ai_assisted":1}
    assert report["current_snapshot_accepted_record_bound_labels"] == {}


@pytest.mark.parametrize("pid,state",[("INT022_te_romanized","changed_record"),
                                      ("INT022_en_english","changed_intent_context")])
def test_historical_changes_not_carried(rows,tmp_path,pid,state):
    a=make_annotation(V4,pid)
    report=reconcile_annotations(rows,[V4],[review_file(tmp_path,[a])])
    assert report["classification_counts"] == {"ai_assisted:"+state:1}
    assert not report["historical_or_current_unchanged_accept_candidates"]


def test_direct_current_bound_label_separate(rows,tmp_path):
    a=make_annotation(DATASET,"INT155_en_english")
    report=reconcile_annotations(rows,[DATASET],[review_file(tmp_path,[a])])
    assert report["current_snapshot_accepted_record_bound_labels"] == {"ai_assisted":1}
    assert report["human_independence_not_established_by_label"]


@pytest.mark.parametrize("override,match",[
    ({"dataset_fingerprint":"bad"},"Unknown source"),
    ({"source_row_fingerprint":"0"*64},"fingerprint mismatch"),
    ({"intent_id":"INT155"},"identity mismatch"),
])
def test_private_invalid_binding_rejected(rows,tmp_path,override,match):
    a=make_annotation(V4,"INT006_en_english",**override)
    with pytest.raises(ValueError,match=match):
        reconcile_annotations(rows,[V4],[review_file(tmp_path,[a])])


def test_unbound_and_dissent_not_promoted(rows,tmp_path):
    a=make_annotation(V4,"INT006_en_english")
    b={**a,"annotation_id":"other","reviewer_id":"REV_998","source_row_fingerprint":None}
    report=reconcile_annotations(rows,[V4],[review_file(tmp_path,[a,b])])
    assert report["historical_or_current_unchanged_accept_candidates"] == {"ai_assisted":0}
    assert report["contested_or_incomplete_prompt_count"] == 1


def test_embedding_similarity_with_synthetic_vectors_only():
    pytest.importorskip("numpy")
    rows=[{"prompt_id":"p1","intent_id":"a","split":"train"},
          {"prompt_id":"p2","intent_id":"b","split":"test"},
          {"prompt_id":"p3","intent_id":"c","split":"train"}]
    v={"dataset_sha256":EXPECTED_SHA,"model_id":"synthetic_test",
       "model_revision":"synthetic","vectors":{"p1":[1,0],"p2":[.99,.01],"p3":[-1,0]}}
    report=embedding_candidates(rows,v,.9)
    assert len(report["candidate_pairs"])==1
    assert report["candidate_pairs"][0]["intents"]==["a","b"]
    assert report["confirmed_leakage_count"] is None
    v["vectors"]["p2"]=[0,0]
    with pytest.raises(ValueError,match="norm"):
        embedding_candidates(rows,v,.9)
