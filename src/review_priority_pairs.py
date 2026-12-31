"""Build a first-pass English-control (translation-content for translate) screen.

Evidence is from the verified *parent* embedding queue. Descriptions are
AI-authored control requirements, not individual multilingual pair approvals.
Use --check with the locally generated queue to verify the public snapshot.
"""
import argparse
from collections import Counter
from itertools import combinations
import math
import json
from pathlib import Path
import sys

from src.consolidate_dataset import ROOT, canonical_digest, digest, read_json, require, json_bytes, materialize
from src.reconcile_dataset import PARENT, PARENT_SHA, NAME

CONFIG = ROOT/"configs/priority_control_requirements.json"
SUMMARY = ROOT/"data/reviews/embedding_triage_summary.json"
TARGET = ROOT/"data/reviews/priority_control_screen.json"
QUEUE = ROOT/"runs/embedding_audit/triage/review_queue.json"
# Related algorithms/templates previously identified are retained as separate notes.
PREVIOUS = ROOT/"configs/semantic_pair_review.json"


def screen(queue, requirements, summary, controls, revised, previous):
    qsummary=queue["summary"]
    for k in ("dataset_sha256","source_report_sha256","matrix_sha256","configuration_sha256","priority_counts","intent_pairs"):
        require(qsummary[k]==summary[k], "Queue snapshot mismatch: "+k)
    require(requirements["dataset_sha256"]==summary["dataset_sha256"]==PARENT_SHA, "Requirement snapshot mismatch")
    require(requirements["assessment_type"]=="ai_assisted_control_requirements", "Invalid assessment basis")
    req=requirements["controls"]
    all_pairs=queue["pairs"]
    keys=[tuple(x["intents"]) for x in all_pairs]
    require(len(keys)==len(set(keys))==summary["intent_pairs"], "Duplicate or missing parent pair")
    universe={pair for pair in combinations(sorted(controls),2) if controls[pair[0]]["split"]!=controls[pair[1]]["split"]}
    require(set(keys)==universe, "Parent cross-split universe mismatch")
    require(dict(Counter(x["priority"] for x in all_pairs))==summary["priority_counts"], "Priority counts mismatch")
    selected=[p for p in all_pairs if p["priority"] in ("P1","P2")]
    require(len(selected)==414, "Unexpected P1/P2 count")
    require(set(req)=={i for p in selected for i in p["intents"]}, "Incomplete control descriptions")
    for iid, description in req.items():
        require(description["control_sha256"]==canonical_digest(controls[iid]) and description["requirement"].strip()
                and description["families"], "Stale or empty control description")
    earlier={tuple(p["intents"]):p for p in previous}
    records=[]
    for p in sorted(selected,key=lambda x:(x["priority"],x["intents"])):
        a,b=p["intents"]
        x,y=controls[a],controls[b]
        require(a<b and [x["split"],y["split"]]==p["splits"] and x["split"]!=y["split"]
                and [x["task"],y["task"]]==p["tasks"], "Inconsistent pair metadata")
        require(all(isinstance(v,(int,float)) and math.isfinite(v) and -1.000001<=v<=1.000001
                    for v in (p["views"]["english"],p["max_full_score"])), "Invalid pair score")
        ra,rb=req[a],req[b]
        shared=sorted(set(ra["families"])&set(rb["families"]))
        earlier_note=earlier.get((a,b))
        # Same-task templates are retained even when the described content differs.
        # These labels describe the review scope, not a leakage verdict.
        relation=("shared_concept_or_algorithm" if shared or earlier_note
                  else "same_task_different_described_requirements" if x["task"]==y["task"]
                  else "different_tasks_and_described_requirements")
        records.append({
            "intents":[a,b], "priority":p["priority"], "splits":p["splits"], "tasks":p["tasks"],
            "english_cosine":p["views"]["english"],"max_full_cosine":p["max_full_score"],
            "max_payload_cosine":p["max_payload_score"],"concept_candidate":p["concept"],
            "translation_payload_candidate":p["translation_payload"],
            "control_requirements":[ra["requirement"],rb["requirement"]],
            "control_sha256":[ra["control_sha256"],rb["control_sha256"]],
            "shared_requirement_families":shared,"control_relation":relation,
            "prior_targeted_note":earlier_note,
            "context_changed_in_revised_candidate":bool({a,b}&set(revised["changed_intent_ids"])),
            "variant_level_verdict":"pending","leakage_verdict":"unadjudicated",
        })
    return {"dataset_sha256":PARENT_SHA,"source_report_sha256":summary["source_report_sha256"],
            "matrix_sha256":summary["matrix_sha256"],"requirement_config_sha256":canonical_digest(requirements),
            "revised_candidate_sha256":revised["dataset_sha256"],
            "scope":"AI-authored 125 control requirement descriptions, joined with 414 P1/P2 pairs. Translation descriptions include source/target payload meaning. Shared family labels are review aids, not independently validated leakage decisions.",
            "review_type":"ai_assisted","independent_human_verification":False,
            "control_count":len(req),"pair_count":len(records),
            "priority_counts":dict(Counter(p["priority"] for p in records)),
            "control_relation_counts":dict(Counter(p["control_relation"] for p in records)),
            "pairs_with_changed_context":sum(p["context_changed_in_revised_candidate"] for p in records),
            "confirmed_leakage_count":None,"variant_level_adjudication_complete":False,"pairs":records}


def compare(actual, expected):
    """Accept only roundoff on scores, not evidence/ID/decision differences."""
    require(len(actual["pairs"])==len(expected["pairs"]), "Stored screen size mismatch")
    for a,b in zip(actual["pairs"],expected["pairs"]):
        for k in ("english_cosine","max_full_cosine","max_payload_cosine"):
            v,w=a[k],b[k]
            require((v is None and w is None) or (v is not None and w is not None and abs(v-w)<=1e-9),
                    "Stored similarity mismatch")
            a[k]=w
    require(actual==expected,"Stored priority review differs")


def build(queue_path):
    parent=ROOT/"data/prompts"/(PARENT+".jsonl")
    require(digest(parent.read_bytes())==PARENT_SHA,"Parent changed")
    controls={x["intent_id"]:x for x in map(json.loads,parent.read_text(encoding="utf-8").splitlines()) if x["language"]=="en"}
    revised=read_json(ROOT/"data/prompts"/(NAME+".manifest.json"))
    require(revised["dataset_sha256"]==digest((ROOT/"data/prompts"/(NAME+".jsonl")).read_bytes()),"Revised candidate mismatch")
    return screen(read_json(queue_path),read_json(CONFIG),read_json(SUMMARY),controls,revised,read_json(PREVIOUS))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--queue",type=Path,default=QUEUE)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    try:
        report=build(args.queue)
        if TARGET.exists(): compare(report,read_json(TARGET))
        elif args.check: raise FileNotFoundError(TARGET)
        else: materialize({TARGET:json_bytes(report)})
        print(f"OK: {report['pair_count']} priority pairs, {report['control_count']} controls; "
              f"{report['pairs_with_changed_context']} pairs touch revised contexts.")
        print(json.dumps(report["control_relation_counts"],indent=2))
        print("Control-level screen only; final leakage verdicts remain unadjudicated.")
        return 0
    except (OSError,ValueError,KeyError,TypeError) as e:
        print(f"Priority review failed: {e}",file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
