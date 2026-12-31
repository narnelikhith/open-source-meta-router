"""Synthetic fixtures for cache integrity and review ordering, not inference."""
import copy
from pathlib import Path
import json
import numpy as np
import pytest
from src import triage_embeddings as t
from src import audit_embeddings as a
from src.consolidate_dataset import canonical_digest

@pytest.fixture
def cache_fixture(tmp_path):
    cfg,_,_=a.load_plan()
    views={"full":[dict(id="a",text="one"),dict(id="b",text="two")]}
    identity={k:cfg[k] for k in ("dataset_sha256","model_id","model_revision","dimension","max_length","prefix","pooling","device","batch_size","threads")}
    identity["runtime_versions"]=dict(a.PINNED)
    identity["model_file_sha256"]={k:cfg["weights_sha256"] for k in cfg["model_files"]}
    v=np.zeros((2,cfg["dimension"]),dtype=np.float32)
    v[0,0]=v[1,1]=1
    lengths=np.array([2,3],dtype=np.int64)
    key=a.cache_key("full",views["full"],identity)
    sha=a.matrix_digest(v,lengths)
    report={k:cfg[k] for k in ("dataset_sha256","concept_report_sha256","source_commit_owner_confirmed")}
    report.update(encoder=identity,configuration_sha256=canonical_digest(cfg),cache={"full":dict(key=key,count=2,matrix_sha256=sha,truncated_ids=[])})
    file=tmp_path/f"full-{key}.npz"
    np.savez(file,key=key,ids=["a","b"],vectors=v,lengths=lengths,matrix_sha256=sha)
    return cfg,views,report,tmp_path,file

def test_bound_cache(cache_fixture):
    cfg,views,report,directory,_=cache_fixture
    matrices,lengths=t.load_bound_cache(cfg,views,report,directory)
    assert matrices["full"].shape==(2,cfg["dimension"])
    assert lengths["full"].tolist()==[2,3]

@pytest.mark.parametrize("failure",["digest","ids","key","snapshot","missing"])
def test_cache_rejects_mutations(cache_fixture,failure):
    cfg,views,report,directory,file=cache_fixture
    if failure=="snapshot":
        report["dataset_sha256"]="wrong"
    elif failure=="missing":
        file.unlink()
    else:
        with np.load(file,allow_pickle=False) as f:
            data={k:f[k] for k in f.files}
        if failure=="ids": data["ids"]=np.array(["b","a"])
        if failure=="key": data["key"]=np.array("wrong")
        if failure=="digest": data["matrix_sha256"]=np.array("wrong")
        np.savez(file,**data)
    with pytest.raises((ValueError,OSError)):
        t.load_bound_cache(cfg,views,report,directory)

def toy():
    items=[dict(id=f"{i}-{lang}-{form}",intent_id=i,language=lang,form=form,
                split=split,task="chat",text=i) for i,split in
           [("A","train"),("B","val"),("C","val")] for lang,form in t.MATCHED]
    scores=np.eye(30)
    scores[:10,10:20]=scores[10:20,:10]=.5
    scores[:10,20:]=scores[20:,:10]=.2
    return items,scores,np.ones(30,dtype=int)

def test_matched_views():
    items,scores,lengths=toy()
    rows=t.matched_pairs(items,scores,lengths,512)
    assert [x["intents"] for x in rows]==[["A","B"],["A","C"]]
    assert len(rows[0]["matched_scores"])==10
    assert set(rows[0]["views"].values())=={.5}
    assert not rows[0]["any_matched_truncated"]
    with pytest.raises(ValueError,match="Incomplete"):
        t.matched_pairs(items[:-1],scores[:-1,:-1],lengths[:-1],512)

def test_priorities_retain_concept_and_original():
    def row(a,b,value):
        return dict(intents=[a,b],views={k:value for k in t.VIEWS})
    rows=[row("A","B",.9),row("A","C",.1),row("A","D",.2),
          row("A","E",.3),row("A","F",.4)]
    q,n=t.prioritize(rows,{("A","D")},{("A","C")},{("A","E")},.88)
    assert n==1
    assert {tuple(x["intents"]):x["priority"] for x in q}=={
        ("A","B"):"P1",("A","C"):"P1",("A","D"):"P3",("A","E"):"P1",("A","F"):"P4"}
    assert all(x["status"]=="unadjudicated" for x in q)
    with pytest.raises(ValueError,match="universe"):
        t.prioritize(rows,{("X","Y")},set(),set(),.88)

def test_candidate_verification():
    items=[dict(id=id,intent_id=i,split=s,form="english",language="en",task="chat",text=id)
           for id,i,s in [("a","A","train"),("b","A","train"),("c","B","val"),("d","C","val")]]
    scores=a.score_matrix(np.array([[1,0],[.8,.6],[0,1],[1,0]],dtype=np.float32))
    lengths=np.array([2]*4,dtype=np.int64)
    anchors=[dict(ids=["a","b"],label="positive",rationale="synthetic"),
             dict(ids=["a","c"],label="negative",rationale="synthetic")]
    cfg=dict(calibration={"full":anchors},max_length=512,priority_margin=.03)
    cal=a.calibrate(items,scores,anchors,lengths,512)
    screen,_=a.cross_split(items,scores,lengths,512,cal["selected"]["threshold"],.03)
    source=dict(calibration=cal,cross_split=screen)
    orig,_,_,ties=t.verify_candidates(items,scores,lengths,cfg,source,"full")
    assert ("A","C") in orig and ties==0
    bad=copy.deepcopy(source)
    bad["cross_split"]["candidate_pairs"][0]["witness"]["cosine"]-=.1
    with pytest.raises(ValueError,match="witness"):
        t.verify_candidates(items,scores,lengths,cfg,bad,"full")

def test_public_evidence_bound_to_dataset():
    root=Path(__file__).resolve().parents[1]
    summary=json.loads((root/"data/reviews/embedding_triage_summary.json").read_text(encoding="utf-8"))
    review=json.loads((root/"data/reviews/embedding_control_review.json").read_text(encoding="utf-8"))
    assert summary["dataset_sha256"]==a.load_plan()[0]["dataset_sha256"]==review["dataset_sha256"]
    assert review["source_report_sha256"]==summary["source_report_sha256"]
    assert sum(summary["priority_counts"].values())==summary["intent_pairs"]==6408
    assert summary["all_original_candidates_retained"]
    assert summary["confirmed_leakage_count"] is None
    assert review["independent_human_verification"] is False
    controls={r["intent_id"]:r for r in map(json.loads,a.DATASET.read_text(encoding="utf-8").splitlines()) if r["language"]=="en"}
    records=review["reviews"]
    assert review["review_count"]==len(records)==60
    assert len({(tuple(r["intents"]),r["scope"]) for r in records})==len(records)
    for r in records:
        assert r["reason"]
        if r["scope"]=="english_control_comparison":
            assert r["control_sha256"]==[canonical_digest(controls[i]) for i in r["intents"]]
