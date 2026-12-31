"""Regression tests for the revised candidate; original reference tests remain."""
from fractions import Fraction
from decimal import Decimal, localcontext
from pathlib import Path
import copy
import json
import math
import random
import sys
import pytest

from src import reconcile_dataset as r
from src.consolidate_dataset import ROOT, read_json, canonical_digest, digest
from src.validate_data import validate

PARENT = ROOT/"data/prompts"/(r.PARENT+".jsonl")
TARGET = ROOT/"data/prompts"/(r.NAME+".jsonl")

@pytest.fixture(scope="module")
def inputs():
    return PARENT.read_bytes(), read_json(ROOT/r.PROPOSALS), read_json(ROOT/r.DECISIONS)

@pytest.fixture(scope="module")
def rebuilt():
    return r.build()

def test_rebuild_and_manifest(rebuilt):
    raw, rows, m = rebuilt
    assert raw == TARGET.read_bytes()
    assert m == read_json(TARGET.with_suffix(".manifest.json"))
    assert m["dataset_sha256"] == digest(raw)
    assert m["parent_dataset_sha256"] == digest(PARENT.read_bytes()) == r.PARENT_SHA
    assert validate(TARGET, full_matrix=True) == (1500, [])
    assert m["status"] == "candidate_unfrozen"
    assert not m["final_quality_audit_complete"] and not m["independent_human_verification"]
    assert m["original_proposals_applied_or_refined"] == 11
    assert m["original_proposals_deferred"] == 6
    assert m["changed_field_counts"] == {"reference":11,"text":10}
    assert m["changed_intent_ids"] == ["INT023","INT142"]
    assert len(m["changed_record_ids"]) == 11
    assert len(m["changed_intent_context_record_ids"]) == 20
    assert m["unchanged_record_and_context_count"] == 1480

def test_field_and_byte_preservation(rebuilt):
    raw, rows, m = rebuilt
    before = PARENT.read_bytes().splitlines()
    after = raw.splitlines()
    for a,b in zip(before,after):
        x,y = json.loads(a),json.loads(b)
        if x["prompt_id"] not in m["changed_record_ids"]:
            assert a==b
        else:
            assert {k:v for k,v in x.items() if k not in ("text","reference")} == {k:v for k,v in y.items() if k not in ("text","reference")}
            assert m["record_fingerprints"][x["prompt_id"]] == {"before":canonical_digest(x),"after":canonical_digest(y)}
    assert m["new_embedding_screen_required"] and m["current_review_approval_not_inherited"]

@pytest.mark.parametrize("mutation",["missing","duplicate","source","field","stale","proposal","deferred","false_human","no_op"])
def test_invalid_decisions_rejected(inputs,mutation):
    raw, proposals, ledger = copy.deepcopy(inputs)
    change = ledger["decisions"][0]["changes"][0]
    if mutation=="missing": ledger["decisions"].pop()
    elif mutation=="duplicate": ledger["decisions"].append(ledger["decisions"][0])
    elif mutation=="source": change["source_record_sha256"]="wrong"
    elif mutation=="field": change["field"]="split"
    elif mutation=="stale": change["before"]="wrong"
    elif mutation=="proposal": change["proposal_after"]="wrong"
    elif mutation=="deferred": ledger["decisions"][2]["changes"]=[change]
    elif mutation=="false_human": ledger["independent_human_verification"]=True
    elif mutation=="no_op": change["after"]=change["before"]
    with pytest.raises(ValueError):
        r.reconcile(raw,proposals,ledger)

def test_original_parent_hash_guard(inputs):
    raw, p, ledger = inputs
    with pytest.raises(ValueError,match="Parent snapshot"):
        r.reconcile(raw+b"\n",p,ledger)

def test_lexical_audit(rebuilt):
    _,rows,m = rebuilt
    result=r.build_audit(rows,m)
    assert result==read_json(ROOT/r.AUDIT)
    assert result["cross_split_pairs"]==640800
    assert result["translation_content_audit"]["cross_split_pairs"]==432
    assert not result["semantic_leakage_adjudication_complete"]

@pytest.mark.parametrize("form",["en_english","hi_native","hi_romanized","hi_codemixed",
                                  "ta_native","ta_romanized","ta_codemixed","te_native","te_romanized","te_codemixed"])
def test_celsius_reference_all_forms(rebuilt,form):
    _,rows,_ = rebuilt
    row=next(x for x in rows if x["prompt_id"]=="INT142_"+form)
    assert "9*c/5+32" in row["text"] and "celsius_to_fahrenheit(c)" in row["text"]
    ns={}
    # Execute only the hash-bound, authored reference, never external model outputs.
    exec(row["reference"],ns)
    f=ns["celsius_to_fahrenheit"]
    # Independent exact-decimal calculation (enough precision for binary64 including subnormals).
    rng=random.Random(142)
    finite=Decimal.from_float(sys.float_info.max)
    with localcontext() as ctx:
        ctx.prec=2000
        boundary=float((finite-32)*5/9)
        vals=[0,-40,100,0.125,5e307,-5e307,10**307,-10**307,
              math.nextafter(boundary,0),-math.nextafter(boundary,0),boundary,-boundary,
              math.nextafter(0,1),math.nextafter(0,-1)]
        vals += [rng.randrange(-100000,100000)/37 for _ in range(80)]
        for c in vals:
            expected=Decimal(c)*9/5+32
            if abs(expected)<=finite:
                assert type(f(c)) is float and math.isfinite(f(c))
                assert f(c)==float(expected)
    assert math.isinf(9*5e307/5+32)
    assert f(5e307)==9e307
    assert f(boundary) == sys.float_info.max
    assert boundary/5*9+32 != f(boundary)

def test_summary_preserves_modality(rebuilt):
    _,rows,_=rebuilt
    row=next(x for x in rows if x["prompt_id"]=="INT023_en_english")
    assert "can reduce household electricity bills and dependence on fossil fuels" in row["reference"]
    assert row["reference"].count(".")==1
