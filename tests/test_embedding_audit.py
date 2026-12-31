"""Tests use synthetic vectors only. No model downloads or fabricated audit outputs."""
import copy
import json
import numpy as np
import pytest

from src import audit_embeddings as audit


@pytest.fixture(scope="module")
def plan():
    return audit.load_plan()


def test_real_snapshot_plan(plan):
    cfg,views,concepts = plan
    assert {k:len(v) for k,v in views.items()} == {"full":1500,"instruction":200,"payload":40}
    assert len(concepts)==136
    assert len(cfg["model_revision"])==40
    assert len(cfg["weights_sha256"])==64
    assert cfg["prefix"]=="query: "
    assert len(cfg["calibration"]["full"])==81
    assert len(cfg["calibration"]["payload"])==19


def test_translation_views(plan):
    _,views,_ = plan
    full = {r["id"]:r for r in views["full"]}
    payload = {r["id"]:r for r in views["payload"]}
    for item in views["instruction"]:
        assert full[item["id"]]["text"] == item["text"]+"\n\n"+payload[item["intent_id"]+".source_text"]["text"]


def test_inconsistent_translation_rejected():
    rows = [json.loads(line) for line in audit.DATASET.read_text(encoding="utf-8").splitlines()]
    row = next(r for r in rows if r["task"]=="translate")
    row["reference"] += " changed"
    with pytest.raises(ValueError,match="conflicting translation"):
        audit.build_views(rows)


def test_anchors_reject_test_use(plan):
    cfg,views,_ = plan
    anchors = copy.deepcopy(cfg["calibration"]["full"])
    anchors[0]["ids"][0] = next(x["id"] for x in views["full"] if x["split"]=="test")
    with pytest.raises(ValueError,match="Test data"):
        audit.validate_anchors(views["full"],anchors)


def test_duplicate_anchors_rejected(plan):
    cfg,views,_ = plan
    anchors = cfg["calibration"]["full"]
    with pytest.raises(ValueError,match="Duplicate"):
        audit.validate_anchors(views["full"],anchors+[anchors[0]])


def item(id,iid,split="train",form="english",lang="en"):
    return dict(id=id,intent_id=iid,split=split,form=form,language=lang,task="chat",text=id)


def toy():
    items = [item("a","I1"),item("b","I1",form="native",lang="te"),item("c","I2","val"),
             item("d","I3","test"),item("e","I3","test",form="romanized",lang="te")]
    v=np.array([[1,0],[.8,.6],[0,1],[1,0],[0,1]],dtype=np.float32)
    return items,audit.score_matrix(v),np.array([2]*5,dtype=np.int64)


def test_calibration_reproducible_and_recall():
    items,scores,lengths=toy()
    anchors=[dict(ids=["a","b"],label="positive",rationale="synthetic"),
             dict(ids=["a","c"],label="negative",rationale="synthetic")]
    cal=audit.calibrate(items,scores,anchors,lengths,512)
    assert cal["selected"]["balanced_accuracy"]==1
    assert cal["selected"]["recall"]==1
    assert 0<cal["selected"]["threshold"]<=.8000001
    assert cal==audit.calibrate(items,scores,anchors,lengths,512)
    lengths[1]=513
    with pytest.raises(ValueError,match="No usable"):
        audit.calibrate(items,scores,anchors,lengths,512)


def test_cross_split_dedup_rank_and_truncation():
    items,scores,lengths=toy()
    lengths[3]=600
    report,best=audit.cross_split(items,scores,lengths,512,.75,.03)
    assert report["prompt_or_payload_pairs_compared"]==8
    assert report["intent_pairs_compared"]==3
    assert report["confirmed_leakage_count"] is None
    assert best[("I1","I3")][0]==1
    found=next(p for p in report["candidate_pairs"] if p["intents"]==["I1","I3"])
    assert found["witness"]["ids"]==["a","d"]
    assert found["witness"]["truncated"] is True
    assert found["priority"]=="review"
    assert all(p["status"]=="requires_semantic_adjudication" for p in report["candidate_pairs"])


@pytest.mark.parametrize("bad",["nan","zero","shape","nonunit","lengths"])
def test_invalid_vectors_rejected(bad):
    v=np.eye(2,dtype=np.float32)
    l=np.array([2,2],dtype=np.int64)
    if bad=="nan": v[0,0]=np.nan
    if bad=="zero": v[0]=0
    if bad=="shape": v=v[:1]
    if bad=="nonunit": v[0]*=2
    if bad=="lengths": l[0]=0
    with pytest.raises(ValueError):
        audit.validate_vectors(v,l,2,2)


def test_cache_binding_and_corruption(tmp_path):
    items=[item("a","I1"),item("b","I2")]
    identity={"dimension":2,"model_revision":"fixture","prefix":"query: "}
    calls=[]
    def encode(texts):
        calls.append(texts)
        return np.eye(2,dtype=np.float32),np.array([2,3],dtype=np.int64)
    v,l,key,hit=audit.cached_encode(tmp_path,"full",items,identity,encode)
    assert not hit
    v2,l2,key2,hit2=audit.cached_encode(tmp_path,"full",items,identity,encode)
    assert hit2 and key==key2 and len(calls)==1
    assert np.array_equal(v,v2) and np.array_equal(l,l2)
    assert audit.cache_key("payload",items,identity)!=key
    assert audit.cache_key("full",list(reversed(items)),identity)!=key
    assert audit.cache_key("full",items,{**identity,"prefix":"x"})!=key
    assert audit.cache_key("full",[{**items[0],"text":"changed"},items[1]],identity)!=key
    path=tmp_path/f"full-{key}.npz"
    np.savez_compressed(path,key=key,ids=["b","a"],vectors=v,lengths=l,matrix_sha256=audit.matrix_digest(v,l))
    with pytest.raises(ValueError,match="ID mismatch"):
        audit.cached_encode(tmp_path,"full",items,identity,encode)


def test_full_analysis_with_synthetic_vectors_only(plan):
    cfg,views,concepts=plan
    rng=np.random.default_rng(123)
    matrices={}
    lengths={}
    for name,items in views.items():
        v=rng.normal(size=(len(items),8))
        matrices[name]=(v/np.linalg.norm(v,axis=1,keepdims=True)).astype(np.float32)
        lengths[name]=np.full(len(items),20,dtype=np.int64)
    report=audit.analyse(cfg,views,concepts,matrices,lengths)
    full=report["views"]["full"]
    payload=report["views"]["payload"]
    assert full["cross_split"]["prompt_or_payload_pairs_compared"]==640800
    assert full["cross_split"]["intent_pairs_compared"]==6408
    assert full["within_intent"]["pairs_compared"]==6750
    assert len(full["within_intent"]["intents"])==150
    assert payload["cross_split"]["prompt_or_payload_pairs_compared"]==432
    assert payload["within_intent"]["pairs_compared"]==20
    assert report["views"]["instruction"]["within_intent"]["pairs_compared"]==900
    assert report["confirmed_leakage_count"] is None
    assert report["independent_human_verification"] is False
    cmp=report["concept_comparison"]
    assert cmp["overlap_count"]+cmp["concept_only_count"]==136
    assert cmp["overlap_count"]+cmp["new_count"]==cmp["embedding_union_count"]
    assert len(report["ranked_new_pairs"])==cmp["new_count"]
    assert json.dumps(report,allow_nan=False)
