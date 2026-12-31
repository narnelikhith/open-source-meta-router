"""Validate the published control descriptions and review snapshot, not inference."""
import copy
import json
from collections import Counter
import pytest

from src import review_priority_pairs as r
from src.consolidate_dataset import ROOT, read_json, canonical_digest
from src.reconcile_dataset import PARENT, NAME

@pytest.fixture(scope="module")
def evidence():
    parent = ROOT/"data/prompts"/(PARENT+".jsonl")
    controls={row["intent_id"]:row for row in map(json.loads,parent.read_text(encoding="utf-8").splitlines())
              if row["language"]=="en"}
    return read_json(r.TARGET), read_json(r.CONFIG), read_json(r.SUMMARY), controls

def test_review_snapshot(evidence):
    report, cfg, summary, controls=evidence
    revised=read_json(ROOT/"data/prompts"/(NAME+".manifest.json"))
    assert report["dataset_sha256"]==summary["dataset_sha256"]==cfg["dataset_sha256"]
    assert report["matrix_sha256"]==summary["matrix_sha256"]
    assert report["source_report_sha256"]==summary["source_report_sha256"]
    assert report["requirement_config_sha256"]==canonical_digest(cfg)
    assert report["revised_candidate_sha256"]==revised["dataset_sha256"]
    assert report["confirmed_leakage_count"] is None
    assert not report["independent_human_verification"] and not report["variant_level_adjudication_complete"]
    pairs=report["pairs"]
    assert len(pairs)==len({tuple(p["intents"]) for p in pairs})==414
    assert report["priority_counts"]==dict(Counter(x["priority"] for x in pairs))=={"P1":189,"P2":225}
    assert report["control_relation_counts"]==dict(Counter(x["control_relation"] for x in pairs))
    assert report["pairs_with_changed_context"]==13
    assert {i for p in pairs for i in p["intents"]}==set(cfg["controls"])
    assert len(cfg["controls"])==125
    for pair in pairs:
        ids=pair["intents"]
        assert pair["splits"]==[controls[i]["split"] for i in ids]
        assert pair["splits"][0]!=pair["splits"][1]
        assert pair["control_sha256"]==[canonical_digest(controls[i]) for i in ids]
        assert pair["control_requirements"]==[cfg["controls"][i]["requirement"] for i in ids]
        assert pair["context_changed_in_revised_candidate"]==bool(set(ids)&set(revised["changed_intent_ids"]))
        assert pair["leakage_verdict"]=="unadjudicated" and pair["variant_level_verdict"]=="pending"

@pytest.mark.parametrize("kind",["score","missing","verdict","control"])
def test_stored_report_mismatch(evidence,kind):
    report=evidence[0]
    changed=copy.deepcopy(report)
    p=changed["pairs"][0]
    if kind=="score": p["english_cosine"]+=.01
    elif kind=="missing": changed["pairs"].pop()
    elif kind=="verdict": p["leakage_verdict"]="cleared"
    else: p["control_requirements"][0]="different"
    with pytest.raises(ValueError):
        r.compare(changed,report)

def test_roundoff_tolerance(evidence):
    report=evidence[0]
    other=copy.deepcopy(report)
    other["pairs"][0]["english_cosine"]+=1e-12
    r.compare(other,report)

def test_reject_inconsistent_queue_snapshot(evidence):
    report,cfg,summary,controls=evidence
    q={"summary":{**summary,"dataset_sha256":"wrong"},"pairs":[]}
    with pytest.raises(ValueError,match="Queue snapshot"):
        r.screen(q,cfg,summary,controls,{},[])
